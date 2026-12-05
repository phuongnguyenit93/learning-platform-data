# Batch Acknowledgment, Partial Failures, and Multi-Message Redelivery Risk

In a **Spring AMQP** system using `RabbitTemplate` to publish events and `@RabbitListener` to process them, grouping multiple messages into a batch can reduce listener invocation overhead, cut broker round trips, and increase throughput. However, when the 8th message in a 20-message batch fails, the system must answer accurately: **have the preceding 7 messages been acknowledged yet, have the trailing 12 messages been processed yet, and which messages will the broker redeliver?**

Choosing the wrong **acknowledgement (ack)** strategy can cause messages already written successfully to the database to be reprocessed—or worse, cause failing messages to be mistakenly acknowledged and vanish from the queue. This is especially critical in invoice creation, inventory updates, transaction reconciliation, and data synchronization flows.

This lesson belongs to the **Batch Processing** chapter of the `SPRING_AMQP` module. Its focus is **batch acks, partial failures, and multi-message redelivery risks**, combining RabbitMQ queues, exchanges, bindings, retries, and dead-lettering to design reliable asynchronous processing.

After this lesson, you will be able to:

- Distinguish **consumer batches**, **producer-created batches**, and **batched acks**; know which one actually contains multiple independent AMQP deliveries.
- Understand `basicAck(deliveryTag, multiple)`, `basicNack(deliveryTag, multiple, requeue)`, and `basicReject` accurately.
- Predict which messages are acked, redelivered, or dead-lettered when a batch fails partially.
- Configure `@RabbitListener` to receive batches and acknowledge each delivery using `MANUAL` ack.
- Combine idempotency, transactions, bounded retries, and monitoring to contain redelivery impact.

## 1. Ack Confirms a Delivery to the Broker, Not a Line of Code

RabbitMQ sends each **AMQP delivery** to the consumer. Every delivery carries a monotonically increasing `deliveryTag`, valid **within the scope of the channel** on which it was delivered. The consumer is responsible for confirming the outcome using one of these operations:

| Operation | Meaning on the channel | Consequence |
| --- | --- | --- |
| `basicAck(tag, false)` | Acknowledges one exact delivery | Broker removes that delivery from the unacked set |
| `basicAck(tag, true)` | Acknowledges **all pending deliveries** with tag `≤ tag` on the same channel | Faster when a sequence of deliveries all succeeded, but easy to mis-ack |
| `basicNack(tag, false, true)` | Rejects **one** delivery, requesting requeue | Broker may redeliver the message; processing order is not guaranteed |
| `basicNack(tag, true, true)` | Rejects **all pending deliveries** with tag `≤ tag`, requesting requeue | Can redeliver a large part of the batch, including already-completed business messages |
| `basicNack(tag, false, false)` | Rejects one delivery without requeue | Dead-letters if the queue has a DLX; otherwise, message is dropped |
| `basicReject(tag, false)` | Rejects one exact delivery without requeue | Equivalent single-message rejection branch for dead-letter/discard |

`multiple=true` is a flag that **selects a range of deliveries by tag**, not a parameter meaning "number of messages in the batch." For example, `basicAck(107, true)` means acking all **unacknowledged** deliveries up to tag 107 **on that channel**, not acking 107 messages and not scoped solely to the current `List<Message>`.

**Two protocol rules to remember:**

1. Never use a tag obtained from one channel to ack on another channel. RabbitMQ may close the channel with `PRECONDITION_FAILED - unknown delivery tag`.
2. Never ack the same delivery twice. If using `multiple=true` after already acking earlier deliveries individually, know exactly which deliveries remain pending on the channel to avoid duplicate or out-of-scope acks.

Ack does not create an atomic transaction between RabbitMQ and the database. If data updates succeed and the process dies **before the ack reaches the broker**, the message may be redelivered. If you ack **before committing the database**, a database error can lose work that needed processing.

## 2. "Batch" Has Multiple Meanings in Spring AMQP

Do not assume every element in `List<Message>` can be acked individually before knowing how the batch was created.

| Mechanism | What is grouped | AMQP deliveries at the broker | Actual ack scope |
| --- | --- | --- | --- |
| **Consumer batch** (`consumerBatchEnabled=true`) | Container aggregates received deliveries into one listener call | **Multiple independent deliveries**, each with its own tag | Can ack/nack each delivery when using MANUAL |
| **Producer-created batch** (e.g., `BatchingRabbitTemplate`) | Producer packs multiple logical records into **one AMQP message** | May be just **one delivery** containing many records | Ack/nack affects **the whole delivery**; cannot ack individual records inside the payload |
| **Container batched acks** (e.g., `messagesPerAck` in AUTO mode) | Container defers/batches sending acks to the broker | Multiple independent deliveries | Container decides ack timing; application does not call `basicAck` directly |
| **Prefetch** | Broker allows multiple unacked deliveries at the consumer | Multiple unacked deliveries | Does not create a business batch; only increases deliveries subject to redelivery on disconnect |

**Consumer batch** does not require the producer to emit a multi-record message: the producer can still send individual events via `RabbitTemplate`, the broker assigns separate delivery tags, and the listener container assembles a `List<Message>` for processing.

**Producer-created batch** has a very different boundary. For instance, a producer packs 10 invoices into one AMQP message; even if Spring AMQP unpacks and presents 10 logical records to the listener, the broker may still have only **one shared delivery tag**. When the third invoice fails, `basicNack` on that tag can redeliver **all 10 invoices**. Never call `basicAck` 10 times just because the listener sees 10 elements.

In the manual ack examples below, we **assume each event is published as a separate AMQP message**, without `BatchingRabbitTemplate` or custom-packed batch payloads. That is the precondition for each element in a consumer batch to be handled via an independent delivery tag.

## 3. Example: How One Error Can Cause the Entire Batch to Redeliver

Suppose RabbitMQ delivers five events over one channel:

| Delivery tag | Event | Initial business outcome |
| --- | --- | --- |
| 201 | `invoice-A` | Database update succeeded |
| 202 | `invoice-B` | Database update succeeded |
| 203 | `invoice-C` | Transient error calling another service |
| 204 | `invoice-D` | Not processed yet |
| 205 | `invoice-E` | Not processed yet |

### 3.1. When nothing has been acked yet and all are returned

```java
// Dangerous if 201 and 202 already committed business logic:
channel.basicNack(205L, true, true);
```

The broker is asked to requeue **every unacked delivery up to tag 205 on the channel**, which here means 201–205. `invoice-A` and `invoice-B` will be redelivered even though the database was already updated; if business logic is not idempotent, balances, inventory, or state could be altered twice.

```mermaid
flowchart LR
    Q["RabbitMQ queue"] -->|"Deliver 201–205"| B["Consumer batch"]
    B --> S["201, 202: DB commit succeeded"]
    B --> F["203: transient error"]
    B --> U["204, 205: not yet run"]
    F --> N["basicNack(205, true, true)"]
    N --> Q
    N -.->|"May also redeliver 201, 202"| S
```

`requeue=true` means messages can be redelivered, **with no guarantee about exact queue position or ordering relative to other consumers**. With multiple consumers or high prefetch, redelivered records may interleave with new ones.

### 3.2. When succeeded deliveries are acked first

If 201 and 202 have **committed**, then you send:

```java
channel.basicAck(201L, false);
channel.basicAck(202L, false);
channel.basicNack(203L, false, true);
// 204 and 205 still must be processed or explicitly handled.
```

In this hypothetical scenario, only 203 is requested for requeue; 201–202 have been acked to the broker. Deliveries 204–205 remain unacked and **do not disappear on their own**. The listener can continue processing them (if independent) or intentionally nack/requeue them.

This shrinks the **redelivery blast radius**, though it does not eliminate duplicates completely: if the database committed 202 and the app died right **before the broker received ack 202**, that record can still be redelivered.

### 3.3. When mistakenly bulk-acking unprocessed messages

The following example is a critical bug:

```java
// Only finished 201 and 202, yet acking with the LAST tag of the batch:
channel.basicAck(205L, true); // WRONG: 203, 204, and 205 are all acked
```

After this operation, RabbitMQ considers all pending deliveries up to 205 handled. Even though 203 failed and 204–205 never ran, they may be removed from the queue. **This is processing-level data loss**, not merely redelivery.

To bulk-ack a succeeded range, only use `multiple=true` when **every unacked delivery up to that tag** has been processed and is safe to confirm. For instance, `basicAck(202, true)` might be valid after 201–202 succeed, provided no unprocessed delivery prior to 202 remains on that same channel.

## 4. Mid-Batch Errors: AUTO, MANUAL, and Who Decides?

Spring AMQP supports several acknowledgment modes on the listener container:

| Ack mode | Who sends ack/nack? | On partial batch failure |
| --- | --- | --- |
| `AUTO` | Listener container auto-acks on success; on error, container applies its reject/requeue policy | One exception can cause multiple **unacked** deliveries to be reprocessed, depending on batch type, container, error handler, and config |
| `MANUAL` | Application explicitly calls `Channel.basicAck/basicNack/basicReject` | Can confirm each succeeded delivery and handle each error individually, but must carefully avoid misses or duplicate acks |
| `NONE` | Broker treats delivery as acknowledged as soon as it is sent to consumer (protocol auto-ack) | No ack-based redelivery on listener failure; risk of lost work if process dies |

**AUTO does not mean RabbitMQ knows which rows in the list succeeded.** If a listener receives `List<Message>`, writes 12 records, and throws an exception on the 13th, the container cannot infer exactly which 12 records committed to the database unless the application provides appropriate signals. Remaining unacked deliveries may be redelivered according to the listener's error policy.

Spring AMQP has mechanisms such as `BatchListenerFailedException` to indicate the failing message position in certain batch listener styles. However, the scope of confirmation before/after the failing item depends on version, batch mode, and container. For workflows requiring **per-delivery decisions**, the next section uses `MANUAL` for **consumer batches** of independent deliveries.

Do not manually call `basicAck` while the listener container still runs under AUTO ack, unless using a special pattern explicitly supported by the framework. The container may send a second ack and break the channel.

## 5. Configuring Spring AMQP for Consumer Batches with MANUAL Ack

Example processing invoice creation events. The producer publishes each message to `invoice.events` with routing key `invoice.created`. The broker routes them into `invoice.jobs`; when an event is permanently invalid, the consumer can reject it so it routes through `invoice.dlx` to `invoice.dead`.

```mermaid
flowchart LR
    P["RabbitTemplate"] --> E["invoice.events"]
    E -->|"invoice.created"| Q["invoice.jobs"]
    Q -->|"Consumer batch: multiple deliveries"| L["@RabbitListener<br/>List<Message>"]
    L -->|"Individual ack"| A["Complete each event"]
    L -->|"Nack requeue=true"| Q
    L -->|"Reject requeue=false"| X["invoice.dlx"]
    X --> D["invoice.dead"]
```

### 5.1. Declaring Topology and Listener Container

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InvoiceBatchConfig {

    @Bean
    DirectExchange invoiceEvents() {
        return new DirectExchange("invoice.events", true, false);
    }

    @Bean
    DirectExchange invoiceDlx() {
        return new DirectExchange("invoice.dlx", true, false);
    }

    @Bean
    Queue invoiceJobs() {
        return QueueBuilder.durable("invoice.jobs").build();
    }

    @Bean
    Queue invoiceDead() {
        return QueueBuilder.durable("invoice.dead").build();
    }

    @Bean
    Binding invoiceJobsBinding(Queue invoiceJobs,
                               DirectExchange invoiceEvents) {
        return BindingBuilder.bind(invoiceJobs)
                .to(invoiceEvents)
                .with("invoice.created");
    }

    @Bean
    Binding invoiceDeadBinding(Queue invoiceDead,
                               DirectExchange invoiceDlx) {
        return BindingBuilder.bind(invoiceDead)
                .to(invoiceDlx)
                .with("invoice.dead");
    }

    @Bean("invoiceBatchFactory")
    SimpleRabbitListenerContainerFactory invoiceBatchFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setBatchListener(true);
        factory.setConsumerBatchEnabled(true);
        factory.setBatchSize(20);
        factory.setPrefetchCount(40);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        return factory;
    }
}
```

Configuration meaning:

- `setConsumerBatchEnabled(true)` lets the container aggregate **consumer deliveries** to invoke the listener once with `List<Message>`; `setBatchListener(true)` states the listener is designed to receive batches.
- `setBatchSize(20)` sets the target/max size for collected batches; the listener **may receive fewer than 20 messages** on wait timeout or when the broker has not delivered enough.
- `setPrefetchCount(40)` allows the broker to pre-deliver multiple unacked deliveries; **prefetch is not batch size**. When multiple consumers run concurrently, total unacked deliveries can be much higher.
- `AcknowledgeMode.MANUAL` requires the listener to confirm or reject each delivery.

To send unprocessable messages to a dead-letter queue, you can set a RabbitMQ policy instead of hardcoding `x-dead-letter-*` arguments at queue declaration time. Example management command (adjust vhost/permissions for your environment):

```bash
rabbitmqctl set_policy invoice-jobs-dlx '^invoice\.jobs$' \
  '{"dead-letter-exchange":"invoice.dlx",
    "dead-letter-routing-key":"invoice.dead"}' \
  --apply-to queues
```

If the source queue has no DLX, `basicReject(tag, false)` or `basicNack(tag, false, false)` drops the message rather than routing it to `invoice.dead`. The policy only configures the **dead-letter path after rejection**; it does not determine retry strategy.

### 5.2. Producer Emitting Independent Messages with Stable Business IDs

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class InvoicePublisher {
    private final RabbitTemplate rabbitTemplate;

    public InvoicePublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String eventId, String payload) {
        rabbitTemplate.convertAndSend(
                "invoice.events",
                "invoice.created",
                payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties()
                           .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                });
    }
}
```

In this example, **each `convertAndSend` creates a separate AMQP message**. `eventId` must represent the **business event**, staying identical when retrying/republishing the same event. Do not use `deliveryTag` as a business key: tags change per channel and per delivery attempt.

Note that `convertAndSend` returning does not guarantee the broker received the message. For reliable delivery on the producer → queue leg, add **publisher confirms/returns** and, when tying to database transactions, the **outbox** pattern.

## 6. Manual Ack Listener: Per-Delivery Partial Error Handling

This example classifies outcomes as:

- **Success**: `InvoiceHandler` processed idempotently and committed its transaction before acking.
- **Permanent data error**: invalid message, rejected with `requeue=false` to send to DLQ.
- **Transient error**: only that message is rejected with `requeue=true`. This illustrates the mechanism; production requires bounded retries and backoff.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.List;

import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.stereotype.Component;

@Component
public class InvoiceBatchListener {
    private final InvoiceHandler handler;

    public InvoiceBatchListener(InvoiceHandler handler) {
        this.handler = handler;
    }

    @RabbitListener(
            queues = "invoice.jobs",
            containerFactory = "invoiceBatchFactory")
    public void handle(List<Message> batch, Channel channel)
            throws IOException {
        for (Message message : batch) {
            long tag = message.getMessageProperties().getDeliveryTag();
            String eventId = message.getMessageProperties().getMessageId();
            String payload = new String(
                    message.getBody(), StandardCharsets.UTF_8);

            try {
                if (eventId == null || eventId.isBlank()
                        || !payload.startsWith("invoice:")) {
                    channel.basicReject(tag, false); // DLQ if DLX is configured
                    continue;
                }

                handler.processOnce(eventId, payload); // Commit before returning
                channel.basicAck(tag, false);           // ACK only this event

            } catch (TransientDataAccessException ex) {
                channel.basicNack(tag, false, true);    // Requeue only this event

            } catch (IllegalArgumentException ex) {
                channel.basicReject(tag, false);       // Permanent data error
            }
        }
    }
}
```

`InvoiceHandler.processOnce` is a business API **that must be implemented** in the application: it must perform duplicate checking and data updates inside **a single database transaction**, returning normally only after the transaction commits. Example:

```java
public interface InvoiceHandler {
    void processOnce(String eventId, String payload);
}
```

The pattern above **does not run in production by itself** with just two classes; you must implement `InvoiceHandler` and clearly define transient/permanent exceptions for your domain. `TransientDataAccessException` is an example of a retryable technical error; not all system errors belong to this exception class.

**Why not use `basicAck(tag, true)` in the loop?** Because `multiple=true` can confirm other unacked deliveries on the same channel. The example prioritizes accuracy and control using `false` per event; ack protocol overhead increases, but each failure's blast radius is explicit.

**Why keep processing subsequent elements after an error?** The example assumes events are **independent** of one another. If ordering dependencies exist (sequential balance updates on the same account, aggregate versions, etc.), do not continue processing 204 after 203 fails. In that case, design key-based partitioning, ordering, stop the batch, and explicitly dispose of unacked deliveries.

If `channel.basicAck/basicNack/basicReject` throws `IOException` or the connection drops, you cannot know for sure which operations the broker received. Let the exception propagate so the container resets the channel/deliveries per protocol; idempotency is the mandatory safeguard during this window of uncertainty.

## 7. Why Does Idempotency Matter More Than Batch Size?

Even when acking per message, there is always a gap between **database commit** and **broker receiving the ack**:

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as @RabbitListener
    participant D as Database
    B->>C: Deliver eventId=E-123
    C->>D: Transaction updating invoice
    D-->>C: COMMIT succeeded
    Note over C,B: Consumer crashes before ACK reaches broker
    B->>C: Redelivery eventId=E-123
    C->>D: Check if eventId already processed
    D-->>C: Already exists, skip side effect
    C->>B: basicAck
```

Relying solely on a `redelivered` flag is also insufficient: that flag tells you the broker marked it as redelivered, not whether business logic **already committed**. With parallel consumers, two deliveries of the same event could reach two different processes. The right approach is a durable idempotency key:

1. Pick a stable event key, e.g., `eventId` generated when the event is created; you can combine `consumerName + eventId` if distinct consumer groups process the same event independently.
2. Create a `processed_events(consumer_name, event_id, processed_at)` table with a **unique constraint** on `(consumer_name, event_id)`.
3. Within the **same database transaction**, attempt to insert the key if absent and then perform the business mutation. If the key already exists, return success without repeating the side effect.
4. Send the ack only after the transaction commits. If the transaction rolls back, the dedup marker must roll back with it.

PostgreSQL example illustrating concurrency-safe conditional insertion (this is one step inside a transaction, not a complete repository implementation):

```sql
INSERT INTO processed_events (consumer_name, event_id, processed_at)
VALUES ('invoice-consumer', :eventId, NOW())
ON CONFLICT (consumer_name, event_id) DO NOTHING
RETURNING event_id;
```

If the statement returns no rows, the event was already recorded previously; skip the business mutation **within that same consumer scope**. If it inserts a row, proceed to update the invoice in that transaction and commit both together. Never just call `existsById` followed by `insert` in two unprotected steps without a unique constraint, because race conditions can occur across concurrent consumers.

**When calling external APIs:** a database transaction does not automatically cover sending an email, charging via another service, or publishing a new event. Use the target API's idempotency key, a transactional outbox, or a recoverable state model; otherwise, message retries can duplicate external side effects even though your database has a dedup table.

## 8. Retries, Dead-Lettering, and Limiting Requeue Loops

Calling `basicNack(tag, false, true)` for a transiently failing event typically causes the broker to **redeliver rapidly**. During a 5-minute database outage, the consumer can receive the same event continuously, burning CPU and flooding logs/network. Therefore, apply **bounded, backed-off retries**, for example:

| Error type | Appropriate action | Batching note |
| --- | --- | --- |
| Payload missing required fields | `basicReject(tag, false)` → DLQ | Affects only the bad event, if each event is a separate AMQP delivery |
| Transient database timeout | Retry with backoff; after threshold route to DLQ/reprocessing | Avoid immediate infinite requeuing |
| External dependency returns throttling | Limit concurrency, back off to match downstream rate | Do not leave hundreds of deliveries pending due to high prefetch |
| Message depends on prior message | Preserve per-key ordering; stop and handle remainder deliberately | Continuing to later events can corrupt state |
| Committed but ack lost | Broker may redeliver | Business dedup must prevent double side effects |

For classic/quorum queues, you can combine a **dead-letter exchange (DLX)** with a TTL retry queue routing back to the main queue, or use delay/retry mechanisms suited to your RabbitMQ and Spring AMQP versions. Ensure **bounded retry counts**, failure tracking, and a final DLQ for investigation.

`x-death` reflects **dead-letter** history through queues; it **does not simply increment on every `basicNack(..., requeue=true)`**. Quorum queues have a `delivery-limit` mechanism and failed-delivery counters, though `basic.reject`/`basic.nack` semantics and limits depend on the RabbitMQ version. Test on your exact deployed broker version instead of treating `x-death.count` as a generic retry counter.

**A DLQ does not replace idempotency.** A message can be replayed manually from a DLQ, from a retry queue, or after a consumer crash. You must still use the same `eventId` to decide whether the business operation already ran.

## 9. Prefetch, Concurrency, and Mass Redelivery Risk

Suppose the configuration is:

- `batchSize=20`: listener typically receives up to 20 deliveries per collection cycle.
- `prefetchCount=40`: a single consumer can hold many unacked deliveries.
- `concurrentConsumers=4` (if concurrency is raised): there can be up to roughly **160 outstanding deliveries** across four consumers when prefetch is full.

When a connection/channel closes, the broker can requeue **every unacked delivery on that channel**, including events whose database updates succeeded while the listener had not yet sent—or the broker had not yet received—the ack. If all four consumers crash before acking, the redelivery spike can be huge. A batch size of 20 **does not by itself cap** how many deliveries may be redelivered at 20.

| Parameter | When increased | Risk to measure |
| --- | --- | --- |
| `batchSize` | Reduces listener call count, helpful for batched DB ops | Latency before processing starts; one exception can involve multiple messages |
| `prefetchCount` | Utilizes bandwidth, cuts broker wait time | More outstanding deliveries, higher memory and redelivery blast radius on consumer crash |
| Concurrency | Increases throughput for independent data | Lock contention, cross-consumer out-of-order execution, more in-flight messages |
| Per-delivery ack | Clear state and bounded redelivery scope | Higher ack/protocol operation count |
| Controlled bulk ack | Reduces ack operations | Must prove **every delivery up to tag** succeeded; error-prone on partial failures |

Tune parameters based on **p95/p99 processing time**, database capacity, producer rate, queue depth, and business tolerance for redeliveries. Large batches run faster under ideal conditions, yet can make recovery after failure much costlier.

## 10. Distinguishing Manual Bulk Ack from Batched Transactions

There are three independent boundaries:

```text
RabbitTemplate publish -> RabbitMQ stores message
                           |
                           v
@RabbitListener processes batch -> Database commit
                           |
                           v
Consumer ACK -> RabbitMQ removes acknowledged delivery
```

**Database transaction:** can commit per event or commit the whole batch. If committing the whole batch before acking, one error can roll back the batch; if committing partially before failing, you must know exactly which portion committed to ack accurately.

**AMQP channel transaction:** Spring AMQP can use channel transactions, yet AMQP transactions **do not automatically form an atomic distributed transaction** with the database. Never assume "database commit + RabbitMQ ack" is exactly-once just because `channelTransacted` is enabled.

**Publisher confirm:** confirms message delivery from producer to broker. This is separate from **consumer ack** in a batch listener, and also separate from publisher confirms when the application emits a new downstream event after processing.

For many independent tasks, a pragmatic pattern is **per-event transaction + idempotency + manual per-delivery ack**. If business rules demand all-or-nothing across the entire batch, define the transactional unit clearly: rolling back the batch and letting the broker redeliver may work, provided you accept the cost and ensure no side effects happen outside the transaction.

## 11. Common Incident Analysis

| Incident | Possible broker state | Risk | Remediation |
| --- | --- | --- | --- |
| AUTO batch listener throws exception after committing a few records | Multiple unacked deliveries may be rejected/requeued per config | Duplicate processing of committed records | Use transactions and idempotency; test exception handling strategy |
| Calling `basicAck(lastTag, true)` despite unprocessed records | Unacked deliveries up to that tag are confirmed | **Loss of unprocessed messages** | Only ack a fully succeeded range or ack each tag individually |
| Calling `basicNack(lastTag, true, true)` | Requeues all unacked deliveries up to lastTag | Wide redelivery blast | Identify exact scope; choose `multiple=false` when only one event failed |
| Database commits, process dies before ack | Unacked deliveries are requeued when channel closes | Business duplicates | Idempotency key in database |
| Acked first, then database rolls back | Delivery already removed from broker queue | **Lost task** | Only ack after transaction commits |
| Permanent error with continuous `requeue=true` | Message cycles back to queue | Hot loop / poison message | DLX, bounded retries, alerting |
| Producer-created batch contains one bad record | Ack/nack happens at a single AMQP delivery level | Entire batch payload may redeliver | Shrink batches, track per-record progress, or emit sub-messages |
| High prefetch and consumer disconnects | All unacked deliveries on channel may be requeued | Mass event redelivery, overload on recovery | Tune prefetch, concurrency, and idempotency |

## 12. Hands-On Verification Scenarios

Test on a **development environment** RabbitMQ and database with queue `invoice.jobs` and DLQ `invoice.dead` properly configured. Log `eventId`, `deliveryTag`, `redelivered`, commit timestamps, and ack/nack calls.

1. **Successful batch:** publish 5 distinct events. Listener processes and acks each delivery; queue becomes empty, database holds exactly 5 results.
2. **Permanent error in the middle:** the third event is missing data, the other four are valid. Expect 4 events processed/acked, the bad event routed to DLQ (if DLX exists), and no infinite loop.
3. **Transient error on the third event:** inject a transient database failure. Expect only the delivery nacked with `multiple=false` to be requeued; succeeded events are not intentionally requeued by that nack.
4. **Crash after commit before ack:** place a breakpoint/stop between commit and `basicAck`, abruptly terminate the consumer, then restart. The message may redeliver, yet the idempotency table must block applying business logic twice.
5. **Compare `multiple=true`:** on a separate test queue, fail a mid-batch message and observe `basicNack(lastTag, true, true)`. Verify that **every unacked delivery up to that tag** falls within the affected scope.
6. **Raise prefetch and concurrency:** measure `messages_unacknowledged`, throughput, processing time, and redelivered count when stopping one consumer. Compare with a lower prefetch setup.
7. **Test producer-created batches:** send multiple records packed into one AMQP message and inspect delivery tags. Verify ack operates at the AMQP delivery level rather than splitting into separate acks per logical record.

Indicators to watch:

- `messages_ready`, `messages_unacknowledged`, deliver/ack/redeliver rates, DLQ depth.
- Count of succeeded, transiently failed, and permanently failed events; duplicates blocked by idempotency.
- Per-event processing time, batch processing time, delay between commit and ack, channel/connection errors.
- Retry rate, time spent in retry queue/DLQ, manual replay counts.

**Interpreting metrics:** steadily rising `messages_unacknowledged` may indicate slow processing, excessive prefetch, missing acks, or a stalled channel. Never jump to a conclusion from a single metric; correlate logs by `eventId` and delivery tag to investigate.

## 13. Checklist When Designing a Batch Listener

| Question to answer | Expected decision |
| --- | --- |
| Does one element in `List<Message>` map to one separate AMQP delivery? | Distinguish consumer batch from producer-created batch before manual ack |
| Are records in the batch independent? | If order-dependent, do not blindly continue after an error |
| Does transaction commit at record level or batch level? | Define ack point after commit and rollback behavior |
| When is `multiple=true` acceptable? | Only when every unacked delivery up to that tag qualifies for confirmation |
| When a message fails partially, what is the nack scope? | Prefer `multiple=false` when only one delivery needs handling |
| What is the deduplication identifier? | Stable business event ID + unique constraint + transaction |
| Can retries trigger a hot loop? | Require backoff, retry limit, DLQ, and alerting |
| How do prefetch/concurrency affect redelivery volume? | Measure outstanding deliveries and test crash recovery |
| What if producer disconnects or consumer crashes between commit and ack? | Publisher confirms/outbox on sender; idempotency on receiver |

A practical rule of thumb: **only ack an AMQP delivery after all required side effects of that delivery have been safely recorded**. Before optimizing with bulk acks, prove that **no unprocessed delivery falls within the `multiple=true` range**; before raising batch size, establish how the system will handle **partial failures, requeues, and duplicates**.

## 14. Self-Check Questions

1. The container delivers a batch with tags 301–310. After processing 301–304 successfully, event 305 fails. What happens if you call `basicAck(310, true)`?
2. Distinguish the effect of `basicNack(305, false, true)` vs. `basicNack(310, true, true)` when tags 301–310 are all unacked.
3. Why can an event still be redelivered even though the application already committed the database and was about to send the ack?
4. Why does a `List<Message>` of 10 records not necessarily correspond to 10 distinct delivery tags?
5. With `batchSize=20`, `prefetchCount=40`, and 4 consumers: how can the number of unacked deliveries exceed batch size?
6. When does `basicReject(tag, false)` send a message to the DLQ, and when does it discard the message completely?
7. If you want to retry a failed event after 30 seconds, why is calling `basicNack(tag, false, true)` alone usually insufficient?

## References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, `basic.ack`, `basic.nack`, `multiple`, consumer acknowledgement scope.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): effects of prefetch and unacked delivery count.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): reject/nack with `requeue=false`, DLX, and routing failed messages.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limits and policy/version-dependent redelivery behavior.
- [Spring AMQP — Receiving Messages, Batch Listeners](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/batch.html): consumer batches, producer-created batches, and `List<Message>` listeners.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): acknowledgement modes, batch size, prefetch, exception handling, and container properties.
