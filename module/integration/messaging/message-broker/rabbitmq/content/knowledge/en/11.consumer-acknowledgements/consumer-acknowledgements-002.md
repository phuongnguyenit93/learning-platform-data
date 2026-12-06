# Automatic Acknowledgement and the Risk of Losing Work When an Application Stops

An application receiving a message from RabbitMQ does not mean the corresponding **work is complete**. The consumer might have just received an invoice creation command, be parsing JSON, waiting on the database, or not yet called the payment service. If the application stops right then, RabbitMQ needs to know whether to **redeliver** the message to another consumer. The **consumer acknowledgements (ACK)** mechanism largely determines that answer.

In AMQP 0-9-1, **automatic acknowledgement** is commonly referred to as **automatic acknowledgement / auto-ack mode**, corresponding to the `autoAck=true` parameter when registering a consumer with the RabbitMQ Java Client. The broker considers the delivery complete as soon as it sends it, **without waiting for the application to finish processing and without waiting for a separate `basic.ack`**. This is fast and simple, but if the consumer stops after the broker considers the message delivered, that work can be **lost from the queue**, even though the database has not been updated.

This lesson belongs to the **Consumer Acknowledgements** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. The focus is on understanding the exact point when RabbitMQ drops responsibility for delivering a message, comparing auto-ack with manual ACK and Spring AMQP's `AUTO` mode, and connecting this to exchanges/routing, publisher confirms, retries, dead-lettering, quorum queues, load limiting, and system operations.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the difference between a **message delivered by the broker**, a **message processed by the application**, and a **message whose ACK was received by the broker**.
- Distinguish AMQP `autoAck=true` from `autoAck=false` and from `AcknowledgeMode.AUTO`/`NONE`/`MANUAL` in Spring AMQP.
- Predict the outcome when a consumer **crashes**, is killed, loses its channel/connection, or throws an exception in each mode.
- Choose an acknowledgement mode suited to requirements for data loss tolerance, duplication, throughput, and back-pressure.
- Write Java Client/Spring AMQP code, configure prefetch, handle redeliveries, and design idempotent consumers.
- Observe queue metrics, test failures safely, and resolve retry/poison-message loops.

## 2. Placing ACK in the Right Spot Along a Message's Path

The publisher sends `basic.publish` to an **exchange** with a routing key, body, and properties. The exchange relies on bindings to route the message to one or more queues. A consumer subscribes to a **queue**, and RabbitMQ sends the delivery via `basic.deliver`. From here arises the question: **when is the message considered processed on the queue side?**

```mermaid
flowchart LR
    P["Order Service / publisher"] -->|"basic.publish"| E["orders.events / topic"]
    E -->|"binding orders.created"| Q["billing.orders / queue"]
    Q -->|"basic.deliver"| C["Billing consumer"]
    C -->|"Invoice / DB processing"| DB[("Billing DB")]
    C -.->|"basic.ack when manual"| Q
    P -.->|"publisher confirm from broker"| E
```

In the diagram there are **two independent types of confirmation**:

1. **Publisher confirm:** the broker responds to the publisher about the publish attempt under confirm mechanics; **it does not guarantee the consumer has finished processing**.
2. **Consumer acknowledgement:** the consumer/container confirms to the broker that the delivery on the corresponding queue/channel has completed according to the processing policy.

The two signals do not replace each other. `deliveryMode=2` and durable/quorum queues can help messages survive while unprocessed, but **cannot save a job that the broker already marked as delivered via auto-ack**.

### What States Can a Message Be In?

| Observed state | With manual acknowledgement | With AMQP auto-ack |
| --- | --- | --- |
| `messages_ready` | Message waiting to be delivered | Message waiting to be delivered |
| Delivery sent to consumer | Moves to `unacknowledged` while awaiting ACK/NACK | Broker considers it delivered; does not hold delivery in `unacknowledged` waiting |
| Application processing DB | Message typically remains unacked | Broker is no longer waiting for application confirmation |
| Connection lost before processing finishes | Unacked delivery can be requeued/redelivered | No unacked delivery for the broker to redeliver automatically |
| Application finishes processing | Sends `basic.ack` so the broker releases delivery responsibility | No separate ACK sent; the broker released responsibility earlier |

States depend on queue type, TTL, policies, and system conditions. With manual ACK, requeue does not mean every message is guaranteed to survive forever: non-durable queues, TTL, delivery limits, deleted queues, or quorum loss still affect whether processing can continue.

## 3. How Does AMQP Auto-Ack Work?

In the RabbitMQ Java Client, calling:

```java
channel.basicConsume("billing.orders", true, deliverCallback, cancelCallback);
```

sets `autoAck=true`. The broker delivers the message without requiring a subsequent `basic.ack`. RabbitMQ treats the delivery as complete **once it has sent the delivery to the consumer at the protocol level**, without waiting for the Java callback to return or the database transaction to commit.

### Timeline That Causes Work Loss

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant N as AMQP connection
    participant C as Billing consumer
    participant DB as Billing database
    Q->>N: basic.deliver(M1) with autoAck=true
    Note over Q: M1 is no longer awaiting consumer ACK
    N->>C: Delivery reaches callback
    C->>C: Parse JSON, start creating invoice
    Note over C: Process crash / kill / power loss
    C--xDB: Invoice not yet committed
    Note over Q,DB: Broker does not automatically redeliver M1 from queue
```

The danger lies in the **gap between "delivered" and "business committed."** During that gap, if the process dies, there is no `unacknowledged` delivery for RabbitMQ to recover. Even if the message was published persistent and the queue is durable, the broker ended its delivery responsibility earlier.

Consequently, in this scenario the system may observe:

- The publisher **received a confirm ACK** because the publish was accepted by the broker.
- `messages_ready=0` and `messages_unacknowledged=0` on the queue.
- The consumer **has not created the invoice** in the DB.
- **No automatic redelivery** for M1 just because the process crashed after auto-ack.

**A zero queue count does not prove the work completed.** This is a common operational mistake when using auto-ack.

### Why Does This Mode Exist?

Auto-ack cuts out the exchange of ACK frames and tracking of unacked messages; it can be suitable for **droppable data**, such as non-critical telemetry events or real-time signals where the system does not require compensating processing. However, this mode increases the risk of overwhelming the consumer when the broker sends continuously without throttling from unreceived ACKs.

**Do not use auto-ack for work that must complete**, such as payments, invoice creation, inventory updates, transactional emails without a compensating mechanism, or critical events that must be processed when the service recovers.

## 4. How Does Manual Acknowledgement Protect That Gap?

With `autoAck=false`, RabbitMQ delivers the message but **keeps the delivery in an unacknowledged state** until the consumer sends `basic.ack`, `basic.nack`, or `basic.reject`, or until the channel/connection ceases to exist.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant C as Billing consumer A
    participant DB as Billing database
    participant B as Billing consumer B
    Q->>C: basic.deliver(M1, autoAck=false)
    Note over Q: M1 = unacknowledged
    C->>DB: Begin transaction
    Note over C: Process A crashes before commit and before ACK
    Q--xC: Connection A closed/lost
    Note over Q: Unacked M1 -> can be requeued
    Q->>B: Redeliver M1
    B->>DB: Process/commit M1
    DB-->>B: COMMIT OK
    B-->>Q: basic.ack(M1 delivery tag of channel B)
```

When a connection/channel closes with unacked deliveries remaining, RabbitMQ can **requeue** the message and redeliver it to another consumer or to the old consumer after reconnecting. This mechanism helps recover unacknowledged work.

However, if consumer A **committed to the DB successfully** and then crashed **before the ACK reached the broker**, M1 can still be redelivered to B. Thus manual ACK provides the foundation for **at-least-once delivery under properly protected queue conditions**, but **does not automatically guarantee exactly-once side effects**. Consumers still need **idempotency**.

### Two Opposing Risk Windows

| Failure timing | AMQP auto-ack | Manual ACK after commit |
| --- | --- | --- |
| Before delivery reaches application | Broker may already treat it as delivered → risk of losing work | Not yet ACKed → can be redelivered |
| While parsing payload or processing DB | Risk of losing work | Not yet ACKed → can be redelivered |
| DB committed but ACK not sent yet | Broker already treats it as delivered; no ACK needed | Possible redelivery → **risk of duplicate business execution** |
| Broker recorded ACK | No separate ACK | Message treated as complete on the corresponding queue |
| Publisher retries same event | Can receive duplicate new message (due to republish) | Can also receive duplicate; needs idempotency |

Auto-ack should not be described as "exactly-once because messages do not redeliver": it can **lose work**, and duplicates from **publisher retries/republishes or other flows** can still occur.

## 5. Spring AMQP: `AUTO` Is Not AMQP Auto-Ack

Spring's mode names are very easy to misunderstand. Spring AMQP uses `AcknowledgeMode` with values such as `NONE`, `AUTO`, and `MANUAL`. **Spring's `AcknowledgeMode.AUTO` typically uses AMQP manual acknowledgements at the broker layer**, while the listener container itself sends the ACK on behalf of the business code when the listener finishes.

| Application-side mode | How it interacts with the broker | When does the broker consider the delivery complete? | Risk level on listener crash |
| --- | --- | --- | --- |
| RabbitMQ Java Client `basicConsume(..., true, ...)` | AMQP automatic ACK / no explicit `basic.ack` | When the broker sends the delivery, without waiting for callback completion | **Can lose work** |
| Spring `AcknowledgeMode.NONE` | Uses AMQP auto-ack/no-ack | When the broker sends the delivery, without waiting for method return | **Can lose work** |
| Spring `AcknowledgeMode.AUTO` | Container ACKs/NACKs based on listener result | Usually ACKs after method completes successfully; on error, handled by container/error handler | Unacked deliveries can usually be redelivered on channel loss |
| Spring `AcknowledgeMode.MANUAL` | Listener code sends `basicAck/basicNack` | After the broker receives the ACK sent by code | Depends on ACK timing and exception handling |
| RabbitMQ Java Client `basicConsume(..., false, ...)` | AMQP manual ACK | After the broker receives ACK/NACK on the right channel | Redelivery mechanism exists when unacked |

**Quick reminder:**

```text
Java Client basicConsume(autoAck=true)  ≈ Spring acknowledge-mode=NONE
Java Client basicConsume(autoAck=false) ≈ Spring AUTO or MANUAL at broker layer

Spring AUTO   = container is responsible for ACK after listener processes.
Spring MANUAL = application is responsible for calling basicAck/basicNack.
```

Behavior when a listener throws an exception in Spring `AUTO` depends on the version, error handler, `defaultRequeueRejected`, exception type, and retry configuration. Do not infer that "AUTO always retries three times" or "AUTO always sends errors to DLQ": retry/DLX are mechanisms that must be designed explicitly.

### Corresponding Spring Boot Configuration

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
```

This is an example for **SimpleRabbitListenerContainerFactory** in common Spring Boot configurations; property names and mechanics may differ when using the Direct Listener Container or other Spring AMQP releases. `acknowledge-mode: auto` here **does not** mean the broker is allowed to delete the message upon delivery before the method returns. Switching to `none` is what corresponds to AMQP no-ack and introduces the work-loss window analyzed above.

## 6. Java Client: Experiment Demonstrating Message Loss with Auto-Ack

The example below is intended for a **test broker/vhost**. It creates a lab-named queue, sends a test message, and runs a consumer receiving with `autoAck=true`. Inside the callback, we deliberately wait to provide an opportunity to observe the process stopping while "processing."

### 6.1. Create the Queue and Publish a Synthetic Message

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;

public class AckLabPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.queueDeclare(
                    "ack.lab.jobs", true, false, false, null);

            String json = "{\"eventId\":\"lab-001\","
                    + "\"task\":\"write-synthetic-invoice\"}";

            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                    .contentType("application/json")
                    .contentEncoding("UTF-8")
                    .deliveryMode(2)
                    .messageId("lab-001")
                    .build();

            channel.confirmSelect();
            channel.basicPublish(
                    "",             // Default exchange
                    "ack.lab.jobs",  // Routing key equals queue name
                    false,          // Lab: do not check mandatory returns
                    props,
                    json.getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000L);
        }
    }
}
```

The demo publisher uses `basic.publish` to the default exchange. To avoid routing surprises, the queue is declared beforehand; for production, configure `mandatory=true` and handle returned messages. Publisher confirm ACK **does not** prove the invoice handler finished.

### 6.2. Unsafe Consumer — AMQP `autoAck=true`

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public class AutoAckUnsafeWorker {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            DeliverCallback callback = (consumerTag, delivery) -> {
                String payload = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);
                System.out.println("RECEIVED (not processed yet): " + payload);
                try {
                    // Simulate time-consuming work.
                    Thread.sleep(10_000L);
                    System.out.println("SIMULATED WORK DONE");
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    System.out.println("Interrupted before finishing");
                }
                // NO basicAck: broker already considers delivery complete.
            };

            channel.basicConsume(
                    "ack.lab.jobs",
                    true,            // autoAck=true: NO-ACK MODE
                    callback,
                    consumerTag -> {});

            new CountDownLatch(1).await(); // Keep lab worker alive.
        }
    }
}
```

**Controlled experiment:**

1. On the lab vhost, run `AckLabPublisher` so the queue holds one synthetic message.
2. Run `AutoAckUnsafeWorker` and wait for the `RECEIVED` line.
3. While the worker is in `sleep`, stop the **lab process** before it prints `SIMULATED WORK DONE`.
4. Check the message count in the queue, then start the worker again.
5. Because the message was already considered delivered by the broker in auto-ack mode, it **does not automatically reappear** just because the process stopped; to reproduce again, publish a new test message.

Practice only with synthetic data. **Never kill a production consumer** or use a real queue with sensitive transactions to "prove" a bug.

### 6.3. Consumer with Manual ACK After Processing

Switch the worker to `autoAck=false` and ACK **after** the simulated processing time:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public class ManualAckLabWorker {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.basicQos(1); // Limit to one unacked delivery.

            DeliverCallback callback = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                String text = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);
                System.out.println("RECEIVED, still unacked: " + text);

                try {
                    Thread.sleep(10_000L); // Simulate processing/commit.
                    System.out.println("SIMULATED WORK DONE");
                    channel.basicAck(tag, false);  // ACK after processing.
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    // Demo: no ACK; channel/connection closed on exit.
                    // In production, classify errors and NACK/DLX safely.
                }
            };

            channel.basicConsume(
                    "ack.lab.jobs", false, callback, consumerTag -> {});
            new CountDownLatch(1).await();
        }
    }
}
```

To compare the two modes, **publish a new synthetic message** after each lab run. When the manual ACK process is stopped before the broker records the ACK, the message stays `unacknowledged` until the broker detects that the channel/connection closed, and then it **can** be redelivered. The delay in detecting a lost connection depends on the network, TCP, and heartbeat.

The lab code **does not interact with a DB yet**, so "work done" is just a simulated point. Production must use transactions or business mechanisms ensuring data is durably committed before sending the ACK. Only one thread/callback uses the channel in this example; do not share a `Channel` to ACK from uncoordinated threads.

## 7. Spring AMQP: Risky Examples and How to Fix Them

### 7.1. No-Ack Listener: `ackMode="NONE"`

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RiskyInvoiceListener {
    private final InvoiceService invoiceService;

    public RiskyInvoiceListener(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @RabbitListener(queues = "billing.orders", ackMode = "NONE")
    public void receive(String json) {
        // When this method runs, the broker is no longer waiting for an explicit ACK.
        invoiceService.createInvoice(json);
    }
}
```

This configuration is **unsuitable for invoice creation work that must complete** unless there is an independent recovery mechanism: the broker already treats the message as delivered, even if `createInvoice` fails, the process crashes, or the DB times out. Catching and logging an exception inside the listener **does not cause the broker to requeue** an auto-acked delivery.

### 7.2. Using Spring `AUTO` When the Container Can Manage the Outcome

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InvoiceListener {
    private final InvoiceService invoiceService;

    public InvoiceListener(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @RabbitListener(queues = "billing.orders", ackMode = "AUTO")
    public void receive(String json) {
        // Must validate schema and perform idempotent business logic.
        // This method only returns after the transaction has completed.
        invoiceService.createInvoiceIdempotently(json);
        // When the method succeeds, the container normally sends basic.ack.
    }
}
```

Here `InvoiceService` is a business component **implemented by the application**. The listener must not swallow all exceptions and return normally: if the transaction fails yet the code returns cleanly, the container may send an ACK and the message is lost from the queue even though the work did not finish.

**When the listener throws an exception**, the Spring container/error handler decides NACK/requeue/reject according to configuration. Do not let permanent exceptions such as invalid schema be requeued infinitely; classify them with `AmqpRejectAndDontRequeueException` or an appropriate retry/DLX policy.

### 7.3. When Is `MANUAL` Needed?

Choose Spring `MANUAL` when the application needs to decide the exact timing of ACK or NACK itself, such as multi-step processing, certain asynchronous flows, or transactional logic needing specific control.

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualInvoiceListener {
    private final InvoiceService invoiceService;

    public ManualInvoiceListener(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @RabbitListener(queues = "billing.orders", ackMode = "MANUAL")
    public void receive(Message message, Channel channel) throws IOException {
        long deliveryTag = message.getMessageProperties().getDeliveryTag();

        try {
            invoiceService.createInvoiceIdempotently(message.getBody());
            channel.basicAck(deliveryTag, false);
        } catch (InvalidInvoiceEventException invalid) {
            // Safe only when an appropriate DLQ/quarantine policy exists.
            channel.basicNack(deliveryTag, false, false);
        } catch (TransientInvoiceException transientFailure) {
            // Illustrates requeue choice; must avoid hot loops.
            channel.basicNack(deliveryTag, false, true);
        }
    }
}
```

`InvalidInvoiceEventException`, `TransientInvoiceException`, and `InvoiceService` in the example are **application-defined business classes/types** that must be added when integrating the code. In production, add handling for unexpected exceptions, avoid **double ACK/NACK**, and have a procedure for when `basicAck/basicNack` cannot be sent because the channel is closed. Never call `basicAck` after `basicNack` for the same delivery tag.

If the callback sends ACK/NACK **before the transaction truly commits**, MANUAL mode can still lose work. The mode name does not substitute for placing the **acknowledgement timing** correctly.

## 8. Prefetch and Back-Pressure: Why Can Auto-Ack Cause Overload?

With manual acknowledgements, the broker knows how many deliveries have been sent but **not yet ACKed**. `basic.qos`/`prefetch` limits the number of outstanding messages per RabbitMQ semantics, helping producers and consumers avoid pushing too much work into worker memory.

Example:

```java
channel.basicQos(10);
channel.basicConsume("billing.orders", false, callback, cancelCallback);
```

A consumer holding 10 unacked deliveries normally will not receive more from the broker until credit frees up. With multiple consumers, each consumer has an appropriate prefetch limit per configuration.

With **AMQP auto-ack**, the broker **does not track deliveries awaiting ACK**. Therefore, prefetch limits based on `unacknowledged` message counts **do not provide the same protective role**; the consumer can receive messages much faster than it can process them, putting pressure on callback buffers, thread pools, or memory.

| Scenario | Auto-ack | Manual ACK + prefetch |
| --- | --- | --- |
| 1,000 messages arrive, app only processes 10 messages/sec | Broker can continuously push to consumer side; other limits needed | Prefetch limits deliveries awaiting ACK per configuration |
| Consumer is killed mid-batch | Already-sent deliveries may not be redelivered by broker | Unacked deliveries can be redelivered |
| `messages_unacknowledged` on queue | Typically does not reflect workload being processed by auto-ack consumer | Reflects deliveries broker is still waiting to be ACKed |
| Broker receives ACK frames | No explicit consumer ACK | Has `basic.ack`/`basic.nack` |
| Application-side memory pressure | Easily occurs without admission/concurrency limits | Better controlled via prefetch |

**Do not infer "prefetch=1 guarantees one item at a time" when running auto-ack.** To genuinely limit processing, choose manual acknowledgements, configure appropriate prefetch, and also bound thread pools, message size, and downstream rate.

## 9. Queue Durability, Publisher Confirms, and Redelivery Capability

RabbitMQ reliability has multiple layers:

| Mechanism | What does it protect? | What does it not protect? |
| --- | --- | --- |
| **Durable queue** | Survival of queue definition across broker restarts per corresponding semantics | Does not prove the consumer finished the task |
| **Persistent message** | Requests storing the message under broker/queue persistence mechanics | Does not stop the message from being marked done by auto-ack |
| **Publisher confirm** | Broker confirms the publish attempt under confirm mechanics | Does not confirm the consumer processed/committed DB |
| **Manual consumer ACK** | Retains delivery responsibility until acknowledged | Does not automatically guarantee exactly-once when ACK is lost |
| **Quorum queue** | Replication/consensus to improve queue fault tolerance | Does not recover a message whose delivery completed under auto-ack |
| **Idempotent consumer** | Prevents duplicate side effects when the same event is processed again | Does not recover an event lost due to auto-ack |

**Counter-intuitive example:** use a three-member quorum queue, persistent messages, and successful publisher confirms. Then register a consumer with `autoAck=true`; the broker delivers the message and the consumer crashes before saving the invoice. Even though the queue has replicas, the work can still be **lost from the queue** because the broker considered the delivery finished. Replication has no feature to "restore a message already acknowledged in auto-ack mode."

### When Multiple Queues Receive One Event

An exchange can route a single publish to both `billing.orders` and `audit.orders`. Each queue has its own delivery/ACK lifecycle. If Billing uses auto-ack and crashes, Billing may lose work while Audit with manual ACK still processes successfully. Audit completing **does not mean Billing completed**; if business requirements mandate both finish, track separate business outcomes.

## 10. If You Want Zero Lost Work, What Else Is Needed Beyond Manual ACK?

**Manual ACK reduces the risk of losing work due to consumer shutdown**, but does not solve every system failure. A solid design typically needs:

1. **Stable message ID/event ID:** so the consumer recognizes the same event after publisher retry or redelivery.
2. **Idempotency:** record processed events in the same DB transaction as the side effect, or use an idempotency key at the downstream API.
3. **ACK after commit:** do not ACK when data is only in memory or an asynchronous request has not finished.
4. **Error classification:** malformed schema, invalid permissions, invalid data → handle without requeue; transient DB/API errors → retry with backoff/limits.
5. **DLX/DLQ/quarantine:** retain failed messages for investigation/replay when queues are properly configured; pay attention to retention and access control.
6. **Prefetch and concurrency limits:** prevent workers from taking too many unacked messages, reducing large redelivery bursts on failover.
7. **Liveness/consumer timeout:** detect hung consumers; never ACK on behalf of a still-running consumer.
8. **Monitoring:** observe delivery/ACK/redelivery and business state, not just queue depth.

### Transactional Deduplication Example

Billing Service processes event `evt-1001`. A common pattern is storing a `processed_events` marker and invoice data **in the same database transaction**:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(100) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

-- Pseudocode for one transaction:
BEGIN;
-- 1. Attempt INSERT (billing, evt-1001) into processed_events.
-- 2. If new INSERT succeeds, perform invoice changes.
-- 3. If event already exists, skip duplicate side effects.
COMMIT;
-- 4. Only after COMMIT succeeds, send basic.ack to RabbitMQ.
```

The SQL above illustrates the structure and processing order, not a runnable standalone script: you need insert/upsert/unique-constraint handling suited to your DBMS, locking, and transactions. If business changes have side effects outside the DB transaction, separate idempotency/reconciliation mechanisms must be used. If ACK is lost after commit, the event can redeliver, yet **a second invoice will not be created**.

## 11. Retry, NACK, Dead-Letter, and Consumer Timeout

### Options for an Unacked Delivery

| Manual option | Primary behavior | Suitable when |
| --- | --- | --- |
| `basicAck(tag, false)` | Confirms delivery is processed | Transaction succeeded or duplicate event verified |
| `basicNack(tag, false, true)` | Rejects and requests requeue | Transient error, while avoiding a hot retry loop |
| `basicNack(tag, false, false)` | Rejects and does not requeue directly | Permanent error or retry orchestrated by DLX |
| `basicReject(tag, false)` | Rejects a single delivery without requeue | Similar to single-message NACK case |
| Closing channel/connection while unacked | Broker can requeue outstanding deliveries | Worker crashed or cannot continue safely |

**Dead-lettering does not happen automatically on NACK `requeue=false`**: a DLX, routing/bindings, and destination queue must be configured; otherwise, the message may be discarded. Queues with TTL, max length, or delivery limits can also dead-letter under their respective conditions.

With **quorum queues**, the delivery limit mechanism can help cap poison-message redeliveries in supporting versions/configurations; however, this does not replace distinguishing permanent vs transient errors. Excessive redeliveries can lead to dead-lettering or dropping per configured topology/policy.

### Why Is Continuous `basicNack(requeue=true)` a Problem?

When a consumer hits a DB error and NACK-requeues immediately, the broker can redeliver the exact same message rapidly. Multiple consumers failing together create a **deliver–NACK–deliver loop**, spiking CPU/network and delaying valid messages in the backlog. The solution is a retry queue with delay, backoff, and attempt limits, or another suitable retry orchestrator.

### Consumer Acknowledgement Timeout Is Not Like Auto-Ack

RabbitMQ has a mechanism to monitor how long a consumer holds an unacked message, depending on configuration/version. If a consumer holds a delivery too long, the broker may close the channel with a timeout-related error; unacked deliveries can be redelivered after the channel closes. This mechanism **cannot rescue auto-ack deliveries**, because the broker is not waiting for an ACK.

Timeout also does not prove business code has stopped: a worker losing its AMQP channel may still have its DB/HTTP processing thread running for a while. Consumers need **idempotency**, and when a single writer is required, business-layer transactions/fencing may be needed.

## 12. Preserving Processing Order and Single Active Consumer

**Single Active Consumer (SAC)** allows multiple consumers to subscribe to a queue while the broker selects only one active consumer to receive new deliveries at a time. SAC can reduce concurrent processing across consumers on the **same queue**, yet does not make auto-ack safer:

- SAC + `autoAck=true`: active consumer receives message and crashes before processing → broker already considers delivery complete; standby does not automatically receive that message again.
- SAC + manual ACK: active consumer crashes before ACK → unacked message can redeliver to the new active consumer when the queue is available.
- SAC + large prefetch and internal parallel processing: **commit** order can still differ from delivery order.

SAC is also **not a distributed lock** that stops an old process from performing side effects after losing connection. If ordering by account/orderId is a strict requirement, sequence/version checks at the database, idempotency, and proper concurrency/partitioning controls are needed.

## 13. Operations and Diagnostics: Why Is the Queue Empty When Work Isn't Done?

The following CLI commands only inspect topology and state without reading payloads:

```bash
# How many messages are waiting in the queue and how many deliveries are unacked?
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers

# List consumers to see ACK required and prefetch (varies by version).
rabbitmqctl list_consumers -p /

# When a consumer disconnects, view live connections/channels.
rabbitmqctl list_connections name state channels

# Node/cluster state during failover or memory/disk alarms.
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Column names and detailed options may vary by RabbitMQ version. In the Management UI or metrics, look at **deliver rate**, **ack rate**, **redeliver rate**, `messages_ready`, `messages_unacknowledged`, consumer count, and application error logs. If consumers use no-ack, **a low or zero ack rate is not necessarily a bug** since the broker does not receive separate ACKs.

### Runbook When Work Loss Is Suspected

1. **Identify the actual mode:** Does Java Client use `basicConsume(..., true, ...)`? Is the Spring listener `NONE`, `AUTO`, or `MANUAL`? Never guess from the word "auto."
2. **Check crash timing:** Did the consumer stop before the callback ran, mid-processing, or after DB commit? Is there a business transaction trace?
3. **Verify the broker:** `messages_ready`/`messages_unacknowledged` and delivery/ack/redelivery rates. An empty queue does not prove business completion.
4. **Check the producer:** publisher confirms/mandatory returns, routing key/binding, message ID; avoid confusing an event that never entered the queue with one lost after auto-ack.
5. **Inspect application logs safely:** error codes, sanitized event IDs, processing duration; never dump bodies containing PII/tokens.
6. **Inspect downstream state:** Does the DB already have the invoice/event record? If not, determine whether the event can be recovered from an outbox/upstream or another source of truth.
7. **Decide on data compensation:** only replay events after verifying idempotency; avoid bulk replays that cause duplicates.
8. **Fix configuration and test:** move critical business flows to manual/container-managed ACK, add prefetch, retry/DLQ, and monitor in a lab environment.

### Warning: Ack Metrics Alone Are Not Enough

| Metric/observation | With auto-ack | With manual ACK |
| --- | --- | --- |
| Queue `ready=0` | All messages might already be considered delivered even if unprocessed | May be delivered and unacked, or already ACKed |
| Queue `unacked=0` | Normal, no ACK to wait for | Could be healthy if committed/ACKed, but must cross-check |
| High consumer count | Does not guarantee data processed successfully | Also does not guarantee data processed successfully |
| Redelivery near 0 | May be due to auto-ack preventing broker redelivery | May be processing smoothly, or no failure has occurred yet |
| Business success count | Must be obtained from business system | Must be obtained from business system |

Add **processed_success**, **processed_failure**, **business_commit_latency**, and SLA-breach event metrics. Looking only at RabbitMQ broker metrics can be insufficient to know whether processing completed.

## 14. When to Use Auto-Ack and When Not To?

| Workload | Usually suitable mode | Reason |
| --- | --- | --- |
| Payments, ledger entries, invoice creation | **Manual ACK or Spring AUTO** after commit | Cannot tolerate lost work on worker crash |
| Inventory updates requiring accuracy | **Manual/managed ACK + idempotency** | Redelivery is safer than losing an event |
| Transactional emails requiring retry | **Manual/managed ACK + retry/DLX** | Mail service/API can fail transiently |
| Non-critical telemetry sampling, droppable | Consider **auto-ack** after SLA evaluation | Accepts partial data loss to reduce complexity |
| Real-time UI feed needing only latest value | Can consider auto-ack or a more suitable architecture | Older values may no longer be useful |
| Long batches consuming high RAM when prefetched | Manual ACK + measured prefetch | Limits outstanding work |
| Multiple workers processing independent jobs | Manual/managed ACK + competing consumers | Redelivers on worker failure, increases throughput |
| One active worker, multiple standbys | SAC + manual/managed ACK | Handoff and redelivery when active worker drops |

**Selection rule:** only consider AMQP auto-ack when **losing some messages after delivery but before processing is acceptable**, data can be regenerated/reconciled from another source if needed, and load pressure on the consumer has been accounted for. For business operations that must complete, the safer choice is typically **ACK after the business outcome is committed**.

## 15. Hands-On Labs

### Lab A — Auto-Ack and Process Crash

1. Create queue `ack.lab.jobs` in an isolated vhost and send a synthetic message with an event ID.
2. Run `AutoAckUnsafeWorker` with `autoAck=true`; wait for `RECEIVED`.
3. Stop the process before `SIMULATED WORK DONE`.
4. Observe queue metrics and restart the worker.
5. Explain why RabbitMQ has no unacked delivery to redeliver.

### Lab B — Manual ACK and Redelivery

1. Publish a **new** synthetic message to the lab queue.
2. Run `ManualAckLabWorker` with `autoAck=false` and `basicQos(1)`.
3. Check `messages_unacknowledged` while the worker is processing.
4. Stop the process before `SIMULATED WORK DONE` and `basicAck`.
5. After the broker detects the lost connection/channel, run another worker and observe redelivery.
6. Replace `Thread.sleep` with a transaction using a processed-event table to ensure only one side effect occurs when the message is received again.

### Lab C — Comparing Spring `NONE` and `AUTO`

1. Create two listeners running on different lab queues, one with `ackMode="NONE"` and one with `ackMode="AUTO"`.
2. Make both process slowly and observe `ready`/`unacknowledged`.
3. Stop the listeners before completion and compare redelivered messages.
4. Throw a permanent schema exception in Spring AUTO; configure retry/DLX to avoid a requeue loop.

### Lab D — Checking Prefetch

1. Publish a batch of 100 synthetic messages.
2. With manual ACK and prefetch 1, measure unacked count and processing rate.
3. Increase prefetch to 10 and measure throughput, memory, and ACK wait time.
4. Try AMQP auto-ack on an isolated vhost, comparing how prefetch no longer limits outstanding ACKs in the same way.
5. Record test conditions; never claim "prefetch 10 is always faster" without numbers.

## 16. Self-Check Questions

1. With `basicConsume(autoAck=true)`, does RabbitMQ wait for the Java callback to return cleanly before considering the message processed?
2. If a worker receives a message and crashes before committing to the DB in auto-ack mode, why can the queue be empty without an invoice existing?
3. How does Spring's `AcknowledgeMode.AUTO` differ from `autoAck=true` at the AMQP layer? Which Spring mode is equivalent to no-ack?
4. With manual ACK, why can an unacked message redeliver when the channel or connection closes?
5. Why does manual ACK not eliminate duplicate side effects when a worker crashes right after DB commit?
6. Do `deliveryMode=2`, durable queues, quorum queues, and publisher confirms rescue work already lost after auto-ack?
7. Why does `prefetch=1` not provide the same level of back-pressure when running AMQP auto-ack?
8. What bug can a Spring listener with `ackMode=AUTO` cause if it swallows an exception and returns normally?
9. What happens to a message rejected with `basicNack(tag, false, false)` if no appropriate DLX is configured?
10. Why can a continuous `basicNack(requeue=true)` loop congest a queue?
11. Does Single Active Consumer make auto-ack safer when the active consumer crashes? Why or why not?
12. When a queue is empty and has no unacked messages, what additional evidence is needed to conclude business work is finished?
13. What does consumer acknowledgement timeout help with in manual ACK? Why can it not recover no-ack deliveries?
14. Two queues Billing and Audit both receive the same event; does ACK or auto-ack in Billing affect Audit's message?

## 17. Key Takeaway

**AMQP auto-ack (`autoAck=true`) treats a message as delivered as soon as the broker sends the delivery, without waiting for the consumer to finish processing.** If the application stops before committing business work, the message can be lost from the queue without RabbitMQ automatically redelivering it. **Spring `AcknowledgeMode.AUTO` is not this mode**: the container normally sends ACK after the listener finishes successfully; Spring `NONE` is what corresponds to the broker's no-ack mechanism.

For critical work, use **manual ACK or container-managed ACK after commit**, tune prefetch to control outstanding deliveries, classify retry/DLX, and design **idempotent consumers** to handle redelivery when ACK is lost. Publisher confirms, durable/quorum queues, and clustering protect other stages of the delivery path, but do not replace the consumer's acknowledgement timing. Understanding precisely **when RabbitMQ stops being responsible for delivering a message** is foundational to avoiding lost work when an application stops unexpectedly.
