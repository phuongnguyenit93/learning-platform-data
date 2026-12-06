# Handling Mandatory Returns and Asynchronous Publisher Confirms

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish between an **unroutable message** (`mandatory return`) and **the broker not yet confirming receipt of a publish** (`publisher confirm`).
- Use the RabbitMQ Java Client to register a `ReturnCallback` and a `ConfirmCallback` pair for asynchronous ACK/NACKs.
- Correlate the sequence number of each publish with its corresponding message, handle `multiple=true`, and combine return outcomes with confirms.
- Design retries, timeouts, backpressure, and recovery when a connection/channel closes without creating infinite resend loops.
- Test successful publishes, unroutable-yet-ACKed messages, NACKs, and indeterminate results after connection loss.

In the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module, asynchronous systems use exchanges, queues, bindings, and routing to deliver events from Java/Spring to other services. To make a publisher reliable, the application must answer **two distinct questions**:

1. Did the exchange route the message to **at least one matching queue**?
2. Did RabbitMQ **confirm handling the publish** according to the target queue type's semantics?

These two questions require `mandatory`/`basic.return` and `publisher confirms`, respectively. Handling only publisher ACKs can cause an application to report "sent successfully" even when the message was dropped due to a missing binding.

## 1. The Two-Signal Mechanism

### 1.1. Mandatory Return

In AMQP 0-9-1, when calling:

~~~java
channel.basicPublish(exchange, routingKey, true, properties, body);
//                                      ^^^^ mandatory
~~~

`mandatory=true` instructs the broker to return the message if routing finds no queue to receive it. In the RabbitMQ Java Client, register `channel.addReturnListener(...)` to receive `basic.return`, which contains:

- `replyCode` and `replyText` (typically `312 NO_ROUTE` when no target queue exists).
- The published `exchange` and `routingKey`.
- `properties` and `body` of the returned message.

If `mandatory=false` (the default in overloads without the flag), unroutable messages are dropped or handled by an **alternate exchange**, if configured. **A return does not occur merely because a queue has no consumers**: a properly bound queue still stores messages waiting for consumers.

Other important conditions:

- Publishing to a **non-existent exchange** is a protocol error that **closes the channel**, not a normal `basic.return`. Declare exchanges beforehand and monitor channel shutdowns.
- An alternate exchange can route the message to a fallback queue. Concluding "no return" must be interpreted in the context of **the entire routing path**, not necessarily the intended business queue.
- `mandatory` is a **parameter of `basicPublish`**, not a `BasicProperties` field or a queue attribute.

### 1.2. Asynchronous Publisher Confirms

Publisher confirms are broker acknowledgements for publishes on **a channel with confirm mode enabled**:

~~~java
channel.confirmSelect();
channel.addConfirmListener(
    (deliveryTag, multiple) -> { /* publisher ACK */ },
    (deliveryTag, multiple) -> { /* publisher NACK */ }
);
~~~

After `confirmSelect()`, the publisher calls `channel.getNextPublishSeqNo()` **before** each `basicPublish`. That is the publish sequence number on **this channel**, starting at 1 once confirms are enabled. Broker ACK/NACKs contain the corresponding `deliveryTag` along with the `multiple` flag:

| Reply | Meaning |
| --- | --- |
| `basic.ack(tag, false)` | The publish with sequence number `tag` has been confirmed by the broker. |
| `basic.ack(tag, true)` | Confirms **all pending publishes** with sequence numbers up to and including `tag`. |
| `basic.nack(tag, false)` | The broker could not successfully process that publish; error handling is required. |
| `basic.nack(tag, true)` | All **pending** publishes up to `tag` are NACKed. |

Do not confuse a publisher confirm `deliveryTag` with a **consumer delivery tag** passed to `channel.basicAck(...)` when consuming messages. Both are per-channel numbers, but they belong to two independent workflows.

The broker does not guarantee ACKs arrive in exact publish order or with fixed latency. For persistent messages to durable queues, confirmation typically arrives once the broker meets durability requirements; for quorum queues, it depends on quorum confirmation. **An ACK does not prove a consumer has received or processed** the message.

### 1.3. Why Can Both RETURN and ACK Be Received?

Suppose a publisher sends to direct exchange `orders.x` with routing key `orders.unknown` while no queue has a matching binding. With `mandatory=true` and publisher confirms enabled:

~~~mermaid
sequenceDiagram
    participant P as Java Publisher
    participant E as RabbitMQ Exchange
    P->>E: basic.publish(mandatory=true, key=orders.unknown)
    E-->>P: basic.return(312 NO_ROUTE, message)
    E-->>P: basic.ack(publishSeqNo)
    Note over P: RETURN = no destination queue
    Note over P: ACK = broker handled the publish
~~~

According to RabbitMQ, when a message is unroutable and `mandatory=true`, the broker **sends `basic.return` before `basic.ack`** (or `basic.nack` if confirmation fails). Therefore, RETURN and ACK **do not contradict each other**.

| Routing | Confirm | Publisher-Side Conclusion |
| --- | --- | --- |
| No RETURN | ACK | Broker confirmed the publish; no unroutable signal was observed. |
| RETURN (`NO_ROUTE`) | ACK | Broker processed the publish, **but the message did not enter the intended queue**. |
| With or without RETURN | NACK | Publish failed on the broker side; evaluate retry. |
| No confirm before deadline / channel died | Unknown | **Indeterminate state**; the message may have reached the broker even without a response to the publisher. |

No RETURN does **not** replace ACK. Conversely, ACK does **not** replace checking for RETURN.

## 2. Java Example Setup

This lab runs RabbitMQ on `localhost:5672` with `guest/guest` for local environments only. A Java 17+ project declares the `com.rabbitmq:amqp-client` 5.x dependency compatible with the broker, for example:

~~~xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.28.0</version>
</dependency>
~~~

The example creates a **direct exchange** `orders.demo.x` and a **durable queue** `orders.demo.q` bound only to routing key `orders.created`. The program deliberately publishes:

1. `orders.created`: bound, so it routes into the queue.
2. `orders.missing`: unbound, so it is RETURNed yet can still receive a publisher ACK.

Each message carries a unique `messageId`. Because `basic.return` **does not carry a publish sequence number**, we correlate the two feedback streams using:

- `pendingBySeqNo`: sequence number → `messageId` to match publisher ACK/NACKs.
- `returnedByMessageId`: `messageId` → RETURN reason to mark unroutable messages.
- `confirmedByMessageId`: `messageId` → ACK or NACK.

## 3. Complete Java Example: Mandatory + Asynchronous Confirms

Create the file `MandatoryAsyncConfirmDemo.java`:

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class MandatoryAsyncConfirmDemo {
    private static final String EXCHANGE = "orders.demo.x";
    private static final String QUEUE = "orders.demo.q";

    // ACK/NACK callbacks may report a single publish or a range of publishes.
    private static void settle(
            ConcurrentNavigableMap<Long, String> pending,
            ConcurrentMap<String, Boolean> confirms,
            CountDownLatch latch,
            long sequenceNumber,
            boolean multiple,
            boolean ack) {

        if (multiple) {
            pending.headMap(sequenceNumber, true).forEach((seq, id) -> {
                // remove(key, value) ensures each publish settles only once.
                if (pending.remove(seq, id)) {
                    confirms.put(id, ack);
                    latch.countDown();
                }
            });
        } else {
            String id = pending.remove(sequenceNumber);
            if (id != null) {
                confirms.put(id, ack);
                latch.countDown();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(EXCHANGE, "direct", true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "orders.created");

            // Confirm mode belongs to the channel and must be enabled before publishing.
            channel.confirmSelect();

            ConcurrentNavigableMap<Long, String> pendingBySeqNo =
                new ConcurrentSkipListMap<>();
            ConcurrentMap<String, String> returnedByMessageId =
                new ConcurrentHashMap<>();
            ConcurrentMap<String, Boolean> confirmedByMessageId =
                new ConcurrentHashMap<>();
            CountDownLatch confirmations = new CountDownLatch(2);

            // Register return listener BEFORE sending any messages.
            channel.addReturnListener(returned -> {
                String id = returned.getProperties().getMessageId();
                if (id != null) {
                    returnedByMessageId.put(
                        id,
                        returned.getReplyCode() + " " + returned.getReplyText()
                    );
                }
            });

            channel.addConfirmListener(
                (tag, multiple) -> settle(
                    pendingBySeqNo, confirmedByMessageId,
                    confirmations, tag, multiple, true),
                (tag, multiple) -> settle(
                    pendingBySeqNo, confirmedByMessageId,
                    confirmations, tag, multiple, false)
            );

            // This map is read/written only on the main thread.
            Map<String, String> routingKeyByMessageId = new LinkedHashMap<>();

            for (String key : new String[]{
                    "orders.created", "orders.missing"}) {

                String messageId = UUID.randomUUID().toString();
                byte[] body = ("OrderCreated:" + messageId)
                    .getBytes(StandardCharsets.UTF_8);

                AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                    .messageId(messageId)
                    .contentType("text/plain")
                    .deliveryMode(2) // persistent message
                    .build();

                // A single publishing thread owns this channel.
                long seqNo = channel.getNextPublishSeqNo();
                pendingBySeqNo.put(seqNo, messageId);
                routingKeyByMessageId.put(messageId, key);

                try {
                    channel.basicPublish(
                        EXCHANGE, key, true, props, body);
                } catch (Exception ex) {
                    pendingBySeqNo.remove(seqNo, messageId);
                    // State after an I/O error may be indeterminate.
                    throw ex;
                }
            }

            if (!confirmations.await(15, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Timeout: did not receive all publisher confirms; "
                    + "retain and reconcile remaining pending messages");
            }

            for (Map.Entry<String, String> entry :
                    routingKeyByMessageId.entrySet()) {

                String id = entry.getKey();
                String key = entry.getValue();
                Boolean ack = confirmedByMessageId.get(id);
                String returned = returnedByMessageId.get(id);

                String result;
                if (Boolean.FALSE.equals(ack)) {
                    result = "NACK: broker did not confirm publish";
                } else if (returned != null) {
                    result = "RETURNED + ACK: " + returned;
                } else if (Boolean.TRUE.equals(ack)) {
                    result = "ACK, no RETURN";
                } else {
                    result = "UNKNOWN";
                }
                System.out.printf("key=%s id=%s -> %s%n",
                    key, id, result);
            }
        }
    }
}
~~~

Expected output when exchange, queue, and binding are properly declared and RabbitMQ is healthy:

~~~text
key=orders.created id=<UUID-1> -> ACK, no RETURN
key=orders.missing id=<UUID-2> -> RETURNED + ACK: 312 NO_ROUTE
~~~

Line order in the output is determined by `LinkedHashMap`; the **actual callback arrival order** may differ. `UUID` changes on each run. If an alternate exchange is pre-declared on `orders.demo.x` or another topology exists in the environment, routing results may differ; use a clean lab vhost and fresh exchange names.

### Why Does the Sample Code Use Three Maps?

**The pending map by sequence number** handles ACK/NACK: the broker returns `deliveryTag` as the **per-channel publish sequence number**, not `messageId`. Because callbacks run asynchronously, record the mapping **before** `basicPublish` to avoid a confirm arriving before an entry exists. `ConcurrentSkipListMap` provides `headMap(seqNo, true)` to settle a range when `multiple=true`.

**The returned map by messageId** handles `basic.return`: RETURN packets do not include the publish sequence number; when multiple messages are in flight simultaneously, RETURN cannot be matched to ACK using only the routing key (multiple messages may share the same key). Assigning a unique `messageId` per message allows reading that property back on RETURN.

**The confirmed map by messageId** keeps confirmation results separate from routing. The code prints conclusions only after receiving the publisher confirms. RabbitMQ sends RETURN before the corresponding confirm on the same channel, so under standard callback sequencing, the RETURN marker is already present when aggregating the outcome. In production, encapsulate per-message state and synchronize/serialize callback events appropriately for your client setup.

**Limitations of the example:** to keep the mechanism clear, the program sends only two messages, waits up to 15 seconds, and closes the connection. If an exception, channel shutdown, or timeout occurs, a production application must **persist** the state of unsettled publishes, provide a recovery mechanism, and not lose data simply because the process exits. This example is not a complete outbox implementation.

## 4. Tracking the Publish Lifecycle Properly

~~~mermaid
flowchart TD
    A["Generate unique eventId/messageId"] --> B["Store pending by publish sequence number"]
    B --> C["basicPublish(mandatory=true)"]
    C --> D{"RETURN received?"}
    D -->|Yes| E["Mark UNROUTABLE by messageId"]
    D -->|No| F["Wait for publisher confirm"]
    E --> F
    F --> G{"Confirm outcome"}
    G -->|ACK + RETURN| H["Fix routing/topology, move to error handling channel"]
    G -->|ACK, no RETURN| I["Record broker acceptance"]
    G -->|NACK| J["Enqueue for controlled retry"]
    G -->|Timeout or disconnect| K["UNKNOWN, reconcile/inspect, idempotent retry"]
~~~

A minimal state machine for an application:

| State | Trigger Signal | Typical Action |
| --- | --- | --- |
| `PENDING` | Called `basicPublish`, no confirm yet | Retain body, properties, destination, timestamp, and event ID. |
| `UNROUTABLE_PENDING_CONFIRM` | Received `basic.return` | Record reason; do not treat publish as a business success. |
| `CONFIRMED_ROUTED` | ACK, no RETURN | Complete publisher's responsibility; monitor consumer separately. |
| `CONFIRMED_UNROUTABLE` | Both RETURN and ACK | Send to misrouted/parking channel; do not retry infinitely with the same routing key. |
| `NACKED` | NACK | Retry with backoff and limits; do not leave pending forever. |
| `UNKNOWN` | Timeout, channel/connection lost before confirm | Message may have reached the broker; retries must prevent duplicates. |

### Characteristics of Publisher ACK

For a message routed to **multiple queues**, a publisher ACK indicates the broker has satisfied confirmation requirements across those queues. If at least one queue receives the message, `mandatory` does not trigger a return. If a queue later expires TTL, gets purged, or its consumer fails processing, that lies **outside** the scope of publisher confirms.

A publisher ACK also does not substitute for consumer ack. Consumers must still process and explicitly `basicAck` or `basicNack` under their own policy; these are two distinct signal directions.

## 5. Retries, Timeouts, and Backpressure in Production

### 5.1. Do Not Republish Immediately Inside a Callback

The RabbitMQ Java Client invokes confirm callbacks on threads managed by the client. Avoid calling `basicPublish` or performing long blocking operations inside callbacks. Common approach:

~~~java
// Conceptual example, not a complete class
ConcurrentLinkedQueue<RetryCommand> retryQueue =
    new ConcurrentLinkedQueue<>();

channel.addConfirmListener(
    (tag, multiple) -> markConfirmed(tag, multiple),
    (tag, multiple) -> {
        // Detach NACKed messages from pending.
        // Enqueue only data needed for resending.
        retryQueue.addAll(markNacked(tag, multiple));
    }
);

// A separate publishing thread:
// pulls RetryCommand, waits for backoff, then calls basicPublish on its own channel.
~~~

`RetryCommand`, `markConfirmed`, and `markNacked` are placeholder names illustrating the architecture; the **fully compilable** example is in section 3. In real implementations, persist payload/headers/routing key and event ID to reconstruct the publish.

With RETURN, **routing errors usually do not heal by themselves**. If a binding is wrong, retrying immediately with the same routing key simply generates more RETURNs. Record destination and reply code, and apply one of: fixing topology, fixing the routing key, moving to a parking queue, or reporting failure upstream. If having no destination queue is intentional (for instance, pub/sub with zero subscribers), publish intentionally with `mandatory=false` per business requirements.

### 5.2. Indeterminate State on Connection Loss

Example:

1. Producer sends event `evt-123` to a quorum queue.
2. Broker receives and durably records it, but TCP breaks **before the ACK reaches the producer**.
3. Producer sees a timeout; it cannot know whether the broker received it.
4. Retrying may put a **second copy** of `evt-123` into the queue.

Therefore, `retry` requires:

- **Stable event ID** across all retries (never generate a new ID when retrying the same event).
- **Consumer idempotency**: use a unique key on `eventId` or record outcomes in a deduplicated transaction.
- **Durable outbox** when lost publishes are unacceptable: write the event in the same database transaction as the business mutation, then have a worker publish and mark it after confirm/reconciliation.
- **Bounded retries**, exponential backoff with jitter, and durable failure storage. Do not tight-loop resends on NACKs or unknown channel errors.

Do not use an old channel's `deliveryTag` to track messages after reconnect: confirm sequence numbers are **channel-local** and may restart when a channel is recreated. After recovery, rebuild pending state and sequence mappings on the active channel while keeping the original event ID.

### 5.3. Limiting Unconfirmed Publishes

Async confirms improve throughput because the publisher does not wait for each ACK individually, yet unbounded sending buffers excessive payloads in RAM when the broker slows down or raises a resource alarm.

~~~java
// Concept: the publisher thread acquires a permit before each publish.
Semaphore inFlight = new Semaphore(1000);

inFlight.acquire();
// Inside the publishing thread's critical section:
//   seq = channel.getNextPublishSeqNo();
//   pending.put(seq, message);
//   channel.basicPublish(...);
//
// On ACK/NACK: for each entry actually removed from pending,
// the callback calls release() for exactly one permit.
// On publish error: roll back the entry and release the permit.
~~~

The key point is that **each pending entry returns exactly one permit**; with `multiple=true`, release permits equal to the number of entries actually settled, not a single permit for the entire range. A semaphore bounds in-flight memory, but does not replace persisting pending events across process crashes.

### 5.4. Thread Safety and Shutdown

- **Never share a `Channel` for concurrent publishing across threads.** Give each publishing thread its own channel, or execute `getNextPublishSeqNo() + pending.put() + basicPublish()` sequentially on a single thread. Synchronizing only around `basicPublish` without guarding sequence retrieval can misalign confirms.
- Callbacks may execute concurrently with the publisher: use concurrent collections and atomic removals. Avoid slow I/O inside callbacks, especially when settling a large `multiple=true` ACK.
- Listen for channel/connection shutdowns. When a connection drops, unsettled pending entries become **unknown** and must move into recovery/reconciliation; never let a latch or Future hang forever.
- During controlled application shutdown: stop accepting new publishes, allow pending ones a bounded window to settle, persist unconfirmed events, and then close the channel and connection.

## 6. Testing Key Scenarios

| Test Case | How to Simulate | Expected Behavior |
| --- | --- | --- |
| Valid route | Queue bound to `orders.created` | No RETURN; publisher ACK arrives when broker is healthy. |
| Invalid route | Send `orders.missing` with `mandatory=true` | `basic.return(312 NO_ROUTE)` followed by ACK; record `CONFIRMED_UNROUTABLE`. |
| Mandatory disabled | Send `orders.missing` with `mandatory=false` | No RETURN; may still ACK even though the message was dropped. |
| Non-existent exchange | Publish to an undeclared exchange | Channel closes with protocol error; not handled as `NO_ROUTE`. |
| Batch confirms | Send multiple messages consecutively | Verify `multiple=true` removes all pending entries up to the returned sequence number. |
| NACK | Simulate via unit test calling `settle(..., ack=false)` | Each NACKed message goes to the retry flow, not recorded as success. |
| Connection drop | Cut network in lab before confirms arrive | Pending moves to `UNKNOWN`; retries can introduce duplicates. |
| Alternate exchange | Configure alternate exchange with a receiving queue | Message may route to fallback queue without RETURN; verify actual route. |

Do not try to force a production broker to emit NACKs or kill nodes for testing. Unit-test callback logic with simulated inputs, and use a dedicated test RabbitMQ instance to test timing and connection resilience.

### Self-Check Questions

1. Why can a message with `RETURN 312 NO_ROUTE` still receive `basic.ack`?
2. How does `multiple=true` in publisher confirms differ from `multiple=true` in consumer acknowledgements?
3. Why can't you use routing key to match each RETURN to each ACK when multiple messages share the same routing key?
4. After a timeout, can you conclude for certain that the broker did not store the message? Why or why not?
5. If a message was routed to a durable queue and the publisher received an ACK, can you conclude the consumer successfully wrote to the database?
6. If a queue is bound but has no consumers, does `mandatory=true` cause the message to be returned?

## 7. Observability and Troubleshooting

| Symptom | What to Check |
| --- | --- |
| Never receive RETURN despite wrong routing key | Was `mandatory=true` passed? Is an alternate exchange or another binding routing the message? Was the return listener registered before publishing? |
| RETURN received yet application still logs "SUCCESS" | Logic only checks publisher ACK; also classify RETURN state by `messageId`. |
| ACK received yet queue is empty | Exchange did not route; message may have gone to alternate exchange, been consumed already, expired via TTL/purged, or dropped with `mandatory=false`. |
| Pending map grows indefinitely | Check confirm mode, callbacks, `multiple` handling, channel close errors, broker resource alarms, and timeouts. |
| Confirm arrives but sequence is missing | Are multiple threads publishing on the same channel, mapping added after `basicPublish`, or channel reset after recovery? |
| RETURN cannot be matched to a message | Forgot `messageId`, reused duplicate message IDs, or deleted state before the return callback ran. |
| Message processed twice after retry | Confirm was lost on the way back to the publisher; require stable event IDs and idempotent consumers. |
| App fails to send to exchange | Exchange does not exist, missing `write` permission, or channel closed; inspect shutdown cause. |

Track in metrics/logs:

- `returned / published` rate by exchange, routing key, and reply code.
- `nacked / published` rate and `confirm timeout` count.
- `outstanding confirms` count and publish-to-ACK latency (p50/p95/p99).
- Reconnect/channel shutdown counts, retry counts, and events moved to parking.
- End-to-end correlation IDs: `eventId`/`messageId`, exchange, routing key, publish sequence number **paired with channel identifier**.

Do not log bodies containing sensitive data; for order data, log event IDs and necessary metadata.

## 8. Summary and References

A sufficiently reliable publisher must observe **both routing and confirms**. `basic.return` indicates the message reached no matching queue, whereas publisher `basic.ack` indicates the broker handled the publish. A `RETURN + ACK` outcome is completely valid and must be classified as **unroutable**, not as a successful publish for workflows requiring a target queue.

Asynchronous confirms provide higher throughput than waiting for each message individually, but require sequence-number maps, cumulative ACK/NACK handling, in-flight limits, and idempotent retries when outcomes are unknown. In production, pair these mechanisms with a durable outbox and monitoring to prevent lost or duplicated event side effects.

Official documentation:

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirm mode, ACK/NACK, ordering of RETURN and confirms, and message confirmation criteria.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): `mandatory`, alternate exchanges, asynchronous confirms, and reliability.
- [RabbitMQ — Java Tutorial 7: Publisher Confirms](https://www.rabbitmq.com/tutorials/tutorial-seven-java): `ConfirmCallback`, `getNextPublishSeqNo`, `ConcurrentSkipListMap`, `multiple`.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicPublish`, channel concurrency, threading, and lifecycle.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): pending confirms during connection loss, republishing, and potential duplicates.

> **Key takeaway:** `mandatory=true` protects **routing**, while publisher confirms protect **the broker's responsibility for the publish**. Handle both signals, because an ACK does not mean a target queue was found, nor does it mean a consumer has finished processing.
