# Distinguishing Client-Side Publish Success from Broker Acceptance

An order API calls `channel.basicPublish(...)` and logs **"Message published successfully"**. Seconds later, the user has not received a confirmation email. Upon inspection, RabbitMQ has no message in the queue. What went wrong? Either the code threw no exception because the data was only handed off to the client library or network socket; or the broker accepted the message, yet the exchange found no matching binding. **"The client finished calling publish" does not mean "the broker confirmed receipt," let alone "the consumer processed it."**

This lesson belongs to the **Message Publishing** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module. The goal is to understand the responsibility boundaries among the publisher, RabbitMQ, and consumers in an asynchronous flow; and to use **publisher confirms**, **`mandatory`/publisher returns**, the **Java Client**, and **Spring AMQP** to model send outcomes accurately. These concepts connect directly to exchanges, queues, bindings, routing, retries, dead-lettering, quorum queues, security, and broker operations.

## 1. There are at least four different levels of "success"

Break down the phrase "published successfully" into verifiable statements:

| Level | What happened | Common evidence | **Not yet proven** |
| --- | --- | --- | --- |
| **A. Client finished calling publish** | Send API reported no synchronous error | `basicPublish` returned; app log | Broker received, stored, or routed the message |
| **B. Broker confirmed publish** | RabbitMQ sent publisher confirm `basic.ack` for the publish on a confirm-enabled channel | Confirm listener or `waitForConfirmsOrDie`; `CorrelationData` in Spring | Intended business queue received it; consumer processed it |
| **C. Message routed to queue** | Exchange found destination queue(s) via bindings (or via alternate exchange) | Topology inspection, returns, queue metrics, destination logs | Consumer finished the work |
| **D. Consumer processed and acked** | Consumer reported processing the delivery per app policy | Consumer logs, business/DB state, `basicAck` or container ack | Downstream business effects are guaranteed duplicate-free without idempotency |

In particular, **publisher confirm ACK** and **consumer acknowledgement ACK** share the word "ack" yet are emitted from **opposite sides, at different times, and for different purposes**.

~~~mermaid
sequenceDiagram
    participant P as Publisher (Java / Spring)
    participant B as RabbitMQ broker
    participant Q as Queue
    participant C as Consumer
    P->>B: basic.publish(exchange, routingKey, properties, body)
    Note over P: basicPublish() may return<br/>before the broker responds
    B->>Q: Route / accept message per topology
    B-->>P: Publisher confirm basic.ack (if enabled)
    Q->>C: basic.deliver
    C->>C: Process business logic
    C-->>B: Consumer basic.ack
~~~

This is an *illustrative* sequence of a happy path. In practice, delivery and publisher confirm may interleave differently depending on queue, system load, handling, and network scheduling. **Do not assume a strict ordering between confirm and when the consumer starts running.**

## 2. Why is `basicPublish()` returning not enough?

With the **RabbitMQ Java Client**, a publisher usually calls:

~~~java
channel.basicPublish(
    "orders.events",
    "order.created",
    properties,
    bodyBytes
);
System.out.println("Published"); // Not broker confirmation yet
~~~

`basicPublish` is a client-side operation to emit an AMQP command. It may write data into library, socket, and network buffers; **a call returning without throwing an exception is not proof that RabbitMQ successfully processed and accepted responsibility for the message**. If the connection drops at a sensitive moment, the client cannot tell whether the message reached the broker.

### Example timeline that causes confusion

~~~text
10:00:00.000 App creates order.created
10:00:00.002 basicPublish(...) returns, logs "success"
10:00:00.003 Connection is dropped
10:00:00.010 Publisher detects connection error

? Uncertain whether the broker received the full message.
? Uncertain whether the message entered the queue.
~~~

Even an OS-level **TCP ACK** or a socket still appearing healthy does not replace a **RabbitMQ protocol-level publisher confirm**.

**Design consequence:** do not update an `event_sent=true` column or delete an unsent event from a transactional outbox **simply because `basicPublish` returned normally** if business requirements demand proof of broker acceptance.

## 3. Publisher confirms: broker-side confirmation mechanism

**Publisher confirms** are an AMQP 0-9-1 extension used by RabbitMQ to notify a publisher of the outcome of a publish. When confirm mode is enabled on a **channel** via `confirmSelect()`, RabbitMQ sends **`basic.ack`** or **`basic.nack`** frames for that channel's publish sequence numbers.

~~~mermaid
flowchart TD
    P["Publisher calls basicPublish"] --> F{"Confirm mode enabled on channel?"}
    F -->|"No"| U["No publisher-confirm ACK/NACK<br/>for the publish"]
    F -->|"Yes"| B["Broker processes the publish"]
    B -->|"basic.ack"| A["Confirm ACK"]
    B -->|"basic.nack"| N["Confirm NACK"]
    B -->|"Connection lost / past deadline"| T["Outcome unknown"]
    A --> C["Check routing and<br/>consumer business logic if needed"]
    N --> R["Record and handle failure<br/>per bounded policy"]
    T --> I["Handle uncertain state<br/>with eventId + idempotency"]
~~~

### What exactly does Confirm ACK mean?

Confirm ACK indicates the broker **accepted responsibility for the publish under RabbitMQ's confirmation semantics**. The guarantee level relates to **queue type, message persistence, actual routing, and broker configuration**:

- For **persistent** messages routed to **durable queues**, RabbitMQ confirms per the corresponding queue's durable write semantics.
- For **quorum queues**, confirm for an accepted publish is tied to replication/commit across the replica group by quorum; this is part of fault tolerance, not an absolute guarantee against every catastrophe.
- For messages not routed to any queue, the broker **can still send a confirm ACK**. Therefore, ACK is not a certificate that it "entered a business queue."
- **ACK is not confirmation from a consumer**; sending emails, creating invoices, or updating a database happens later and can still fail.

Avoid vague logs like **"Order processed"** right upon receiving a publisher confirm. A more accurate log is **"Broker confirmed publish attempt"** while retaining the publish ID.

### Confirm NACK is not the same as unroutable

A publisher confirm **NACK** reflects that the broker could not complete publish handling under confirm semantics, such as an internal error. **Unroutable** simply means the exchange found no destination queue. An unroutable message can receive a **confirm ACK**, rather than automatically triggering a confirm NACK.

### Confirm sequence number differs from `messageId`

- **Publish sequence number** is managed by the confirm mechanism and has meaning only on a **specific publishing channel**.
- **`messageId`** is an application-set property on the AMQP message; the broker is not required to generate it for every message.
- **`eventId`** can be an immutable business event ID used for retries and duplicate prevention.

Never use a publish sequence number as a business idempotency key or expect it to persist across a reopened channel.

## 4. Confirm ACK does not guarantee the message reached any queue

RabbitMQ lets publishers send to an **exchange** with a routing key. The exchange matches **bindings** and forwards the message to **0, 1, or more queues**.

~~~mermaid
flowchart LR
    P["Publisher<br/>order.refunded"] --> E{"orders.events<br/>Direct exchange"}
    E -->|"Only has binding order.created"| Q[("orders.created.q")]
    E -.->|"No destination queue found"| X["Unroutable"]
    E -.->|"Can still confirm ACK"| P
~~~

For example, exchange `orders.events` exists, but only has binding `order.created → orders.created.q`. When the publisher sends routing key `order.refunded`, the exchange finds no queue. With `mandatory=false` and no alternate exchange, the message **may be dropped by the broker**, even though the publisher still receives a confirm ACK.

**To detect unroutable publishes**, use **`mandatory` and publisher returns**, or design an **alternate exchange** with a fallback queue. You cannot read only the confirm outcome and conclude routing to a business queue succeeded.

## 5. `mandatory=true` and publisher returns help distinguish routing errors

When publishing with **`mandatory=true`**, RabbitMQ can return **`basic.return`** if the message cannot be routed to any queue via supported routing paths.

~~~java
channel.basicPublish(
    "orders.events",
    "order.refunded",
    true,               // mandatory
    properties,
    bodyBytes
);
~~~

| Scenario | Publisher confirm | `basic.return` when `mandatory=true` | Conclusion |
| --- | --- | --- | --- |
| Exchange routes to business queue | Normally ACK if processed successfully | No return for unroutable | Route exists |
| Exchange has no matching binding, no AE | **Can still ACK** | Can receive `NO_ROUTE` return | Did not reach a queue |
| Primary exchange unrouted, but **alternate exchange** routes to fallback queue | Can ACK | No return for unroutable | Entered **fallback**, not necessarily desired queue |
| Both primary exchange and AE yield no final queue | Can ACK | Can receive return | Neither primary nor fallback had a queue |
| Exchange **does not exist** | Channel may close with `NOT_FOUND` | Not treated as a normal return case | Exchange name/topology error |

**Return and confirm are two separate signals**. With RabbitMQ, `basic.return` for an unroutable mandatory message is emitted **before** the corresponding publisher confirm, though the client may dispatch callbacks asynchronously. When tracking business state, manage callback ordering and link returns to publish IDs instead of relying on which log line prints first.

### AE is not proof the business queue received the message

When an **alternate exchange (AE)** catches a message in a fallback queue, the broker routed it to **a queue**, so it generally **does not send `basic.return`** even though the original business binding did not match. If the system requires the message in `billing.q`, landing in `unroutable.q` does not mean the business goal succeeded.

**Monitoring approach:** measure publisher confirms/returns, messages entering the fallback queue, business queues, and consumer status together.

## 6. Matrix: when can you claim "sent successfully"?

| Observed event | Safe to claim | Do NOT claim |
| --- | --- | --- |
| `basicPublish` returned normally | Publish API was called without synchronous error | Broker accepted it |
| Confirm ACK, returns not observed | Broker confirmed publish per its semantics | Business queue definitely received it |
| Confirm ACK + no return on a route without AE, `mandatory=true`, and properly synchronized callback state | No unroutable signal observed under current mechanism | Consumer processed successfully |
| Message is present in queue | Routing into the queue occurred | Broker received consumer ack |
| Consumer received message but has not acked yet | Delivery is in progress | Business work is complete |
| Consumer processed and acked | Consumer reported processing the delivery | Duplicate side effects can never occur |
| Confirm not received before timeout | **Status is uncertain** | Message was definitely lost |

An API contract should define explicit states:

~~~text
ACCEPTED_BY_APPLICATION  - Request data received and saved by the app
PUBLISH_PENDING          - Waiting to send / awaiting publisher confirm
BROKER_CONFIRMED         - Publisher confirm ACK received
UNROUTABLE               - Publisher return observed / no destination queue
PUBLISH_NACK             - Broker reported confirm NACK
PUBLISH_UNKNOWN          - Timeout / connection lost, outcome undetermined
BUSINESS_PROCESSED       - Consumer business work verified at app level
~~~

These are **sample application states**, not statuses RabbitMQ stores for each message in a table. In particular, `BROKER_CONFIRMED` does not imply `BUSINESS_PROCESSED`.

## 7. Java Client: small example of confirm + mandatory return

Example using **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) with a **direct exchange** and a **durable queue**. Assumes the lab RabbitMQ already has vhost `orders-dev`, a user with declare and publish permissions, and the broker listening at `localhost:5672`. Uses Java 11 or later.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

public final class PublishResultDemo {
    private static final String EXCHANGE = "orders.events.demo";
    private static final String QUEUE = "orders.created.demo.q";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("orders-dev");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "order.created");

            // Register to observe unroutable mandatory messages.
            channel.addReturnListener(returned -> {
                System.err.printf(
                    "RETURN reason=%s exchange=%s routingKey=%s messageId=%s%n",
                    returned.getReplyText(),
                    returned.getExchange(),
                    returned.getRoutingKey(),
                    returned.getProperties().getMessageId()
                );
                // Production: persist return outcome durably.
            });

            channel.confirmSelect(); // Enable publisher confirms on the channel.

            publish(channel, "order.created", "evt-1001");
            publish(channel, "order.unknown", "evt-1002");

            // Wait for broker confirms on unconfirmed publishes.
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Broker confirmed both publish attempts");
            // Does not mean evt-1002 entered QUEUE.
        }
    }

    private static void publish(
            Channel channel, String key, String eventId) throws Exception {
        String json = "{\"eventId\":\"" + eventId + "\","
            + "\"eventType\":\"" + key + "\"}";

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
            .messageId(UUID.randomUUID().toString())
            .contentType("application/json")
            .deliveryMode(2)
            .build();

        channel.basicPublish(
            EXCHANGE,
            key,
            true,  // mandatory=true
            props,
            json.getBytes(StandardCharsets.UTF_8)
        );
        System.out.println("basicPublish returned for " + eventId);
    }
}
~~~

**Expectations in a topology with only the `order.created` binding:**

- `evt-1001` routes to `orders.created.demo.q`.
- `evt-1002` matches no binding and may receive a **`basic.return`** callback for `order.unknown`.
- The broker can still confirm ACK **both** publishes, so `waitForConfirmsOrDie` still succeeds.

**Important regarding asynchrony:** the return callback executes on the client's callback dispatch path. The sample logs for observation rather than building a transaction guaranteeing return results persist before program exit. In real applications, use state/outbox structures keyed by ID and await callback completion appropriately. Never use `waitForConfirmsOrDie` *alone* as a routing conclusion.

### Why is `deliveryMode(2)` not enough?

`deliveryMode=2` requests a persistent message, yet data retention also depends on **durable queues, queue type, broker storage, and having received a publisher confirm**. Losing a volume, a node outage without proper replicas, or a missing binding cannot be solved merely by the persistent attribute.

## 8. Java Client: asynchronous confirms at high throughput

Waiting with `waitForConfirmsOrDie` **after every message** hurts throughput due to waiting a network round-trip per message. For high publish volumes, the RabbitMQ Java Client supports **asynchronous confirms**: register ACK/NACK callbacks and track the channel's publish sequence numbers.

~~~java
import com.rabbitmq.client.Channel;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;

// Each channel needs its own confirm state map.
ConcurrentNavigableMap<Long, String> outstanding =
    new ConcurrentSkipListMap<>();

channel.confirmSelect();
channel.addConfirmListener(
    (deliveryTag, multiple) -> {
        if (multiple) {
            var affected = outstanding.headMap(deliveryTag, true);
            for (String eventId : affected.values()) {
                System.out.println("CONFIRMED eventId=" + eventId);
            }
            affected.clear();
        } else {
            String eventId = outstanding.remove(deliveryTag);
            System.out.println("CONFIRMED eventId=" + eventId);
        }
        // Production: persist ACK by eventId before deleting from outbox.
    },
    (deliveryTag, multiple) -> {
        if (multiple) {
            var affected = outstanding.headMap(deliveryTag, true);
            for (String eventId : affected.values()) {
                System.err.println("NACK eventId=" + eventId);
            }
            affected.clear();
        } else {
            String eventId = outstanding.remove(deliveryTag);
            System.err.println("NACK eventId=" + eventId);
        }
        // Production: schedule bounded retry via another workflow.
    }
);

String eventId = "evt-1003";
long sequence = channel.getNextPublishSeqNo();
outstanding.put(sequence, eventId);
channel.basicPublish("orders.events.demo", "order.created",
    true, properties, bodyBytes);
~~~

This is an **illustrative technical snippet**, not a complete production publisher. The `println` calls only illustrate correlating ACK/NACK with `eventId` and do not replace durable state persistence. Real applications must handle publish exceptions, return callbacks, durable state locking/updating, callback ordering, channel close/reopen, timeouts, and memory growth of the `outstanding` map. Do not republish directly from callbacks on the same channel without designing thread/channel safety.

**`multiple=true`** means the confirm applies simultaneously to all unconfirmed sequence numbers **up to and including `deliveryTag`** on that channel. Do not confuse `deliveryTag` in a publisher confirm callback with a consumer's delivery tag: they share the protocol field name yet have **different channel scopes and meanings**.

## 9. Spring Boot: enabling correlated publisher confirms and returns

With **Spring AMQP**, `RabbitTemplate` supports publisher confirms and publisher returns. Example Spring Boot configuration:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: orders-dev
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

Keep credentials in environment variables or a secret manager; never store real passwords in the repository.

**Meaning of settings:**

| Setting | Role |
| --- | --- |
| `publisher-confirm-type: correlated` | Enables publisher confirms correlatable per publish via `CorrelationData` |
| `publisher-returns: true` | Enables handling returned messages |
| `template.mandatory: true` | When sending, requests return if the message has no final routing destination |

Enabling `publisher-confirm-type` alone **does not make `convertAndSend` automatically wait for confirms**. You must inspect callbacks or futures and handle outcomes.

### Example receiving ACK/NACK together with returned message

~~~java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SpringOrderPublisher {
    private final RabbitTemplate template;

    public SpringOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void sendAndCheck(String eventId, String routingKey, String json)
            throws Exception {
        CorrelationData correlation = new CorrelationData(
            UUID.randomUUID().toString()); // ID of the publish attempt

        template.convertAndSend(
            "orders.events.demo",
            routingKey,
            json,
            message -> {
                var p = message.getMessageProperties();
                p.setMessageId(UUID.randomUUID().toString());
                p.setContentType("application/json");
                p.setHeader("eventId", eventId);
                return message;
            },
            correlation
        );

        // Lab/synchronous example: wait for confirm with timeout.
        CorrelationData.Confirm confirm =
            correlation.getFuture().get(5, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Broker NACK: " + confirm.getReason());
        }

        if (correlation.getReturned() != null) {
            var returned = correlation.getReturned();
            throw new IllegalStateException(
                "Unroutable: " + returned.getReplyText()
                + ", key=" + returned.getRoutingKey());
        }

        System.out.println("Confirm ACK without returned message");
        // Does not prove the consumer has processed it yet.
    }
}
~~~

In Spring AMQP versions supporting `CorrelationData.getFuture()` and `getReturned()`, any returned message associated with the publish is recorded for the app to check alongside confirm status. Use an appropriate Spring Boot/Spring AMQP version and verify the API in your specific project.

**Notes:**

1. `CorrelationData` is **Spring client-side** publisher confirm/return tracking data; it is not inherently the AMQP `correlationId` property used for request/reply.
2. The example awaits synchronously for clarity; high-throughput publishers should use non-blocking callbacks/futures or an outbox worker.
3. If `future.get` times out or the connection drops, the publish outcome is **unknown**, and you cannot claim the message was lost; apply a retry policy with a stable `eventId`.
4. If using an **alternate exchange** and the message enters the fallback queue, `getReturned()` usually remains `null`. Monitor the fallback queue instead of concluding it reached the intended business queue.
5. If using a converter to serialize objects to JSON, configure the converter and schema explicitly; do not assume every `String` or object automatically becomes domain-compliant JSON.

### What status should a producer API return?

For asynchronous tasks, an HTTP endpoint can return **202 Accepted** after persisting the request/outbox per contract, **not claiming the consumer processed it**. If the API must await broker confirm, define a deadline and error behavior for uncertain outcomes; even then, avoid calling that state "order completed."

## 10. Connection loss or timeout: the *unknown* state is the biggest issue

Suppose a publisher sends `eventId=E1`, RabbitMQ persists the message and sends a confirm, yet the confirm is lost due to a connection drop.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Durable Queue
    P->>B: Publish eventId=E1
    B->>Q: Accept E1
    B--xP: Confirm ACK lost due to connection drop
    Note over P: No confirm received<br/>state UNKNOWN
    P->>B: Retry E1 (new publish)
    B->>Q: May receive E1 again
    Note over Q: Consumer must handle duplicates safely
~~~

**Conclusion:** a timeout does not prove failure; conversely, retrying after a timeout can create **business duplicates**. That is why RabbitMQ-based systems are typically designed around **at-least-once processing with idempotency**, rather than relying on an exactly-once assumption from a single publish call.

### Do not reuse publish sequence numbers across recovery

When a new channel is created or a connection recovers, confirm sequence numbers belong to the **new channel context**. Applications should correlate retries via a stable **`eventId` / outbox record**, not old confirm sequence numbers.

### Why is auto-recovery not business retry?

The RabbitMQ Java Client can recover connections/topologies under certain conditions, yet **it does not automatically guarantee replaying every message published during a connection interruption**. The application must handle uncertain-outcome publishes using durable storage, deadlines, and proper retry policies.

## 11. Transactional outbox and idempotency after confirm timeout

Suppose `Order Service` saves an order successfully in the database and then publishes an event. If committing to the database and publishing to RabbitMQ are two independent operations, a failure between them can leave **the order saved without emitting the event**.

The **transactional outbox** persists both the order data and the event record to emit **within the same database transaction**:

~~~mermaid
flowchart LR
    A["Order API"] --> DB[("Orders + Outbox<br/>same DB transaction")]
    DB --> R["Outbox relay"]
    R -->|"basic.publish eventId=E1"| E{"RabbitMQ Exchange"}
    E --> Q[("orders.created.q")]
    E -.->|"publisher confirm"| R
    Q --> C["Idempotent consumer"]
~~~

Example outbox record:

~~~json
{
  "eventId": "evt-2026-001",
  "eventType": "order.created",
  "aggregateId": "ORD-1001",
  "payload": {"orderId": "ORD-1001"},
  "state": "PENDING",
  "attemptCount": 0
}
~~~

The outbox relay can:

1. Read `PENDING` events carrying an immutable `eventId`.
2. Publish the message (with correlating ID/headers) via RabbitMQ.
3. Await publisher confirm or handle asynchronous callbacks.
4. Mark `BROKER_CONFIRMED` when confirmed per contract **and** return status satisfies routing requirements.
5. On NACK or `UNKNOWN`, keep the record for inspection and retry with bounded backoff; never generate a new `eventId` for the same event.

If the relay crashes **after broker confirm yet before updating outbox status**, the next run may republish. Consumers need **idempotency** (e.g., a unique key `(consumer_name, eventId)` in the business transaction) to prevent executing side effects twice.

**Outbox alone does not guarantee exactly-once.** It closes the transactional gap between DB and broker, yet still requires retries, idempotency, monitoring, and handling for stuck events.

## 12. Once the message is in the queue: consumer acknowledgement is a separate layer

After the publisher receives a confirm and the message is in a queue, the consumer can still:

- Be offline: message sits in backlog per queue traits and retention policy.
- Be processing without having ACKed yet: broker tracks delivery as unacknowledged.
- Succeed and ACK: broker can remove the message from the queue.
- NACK/reject with `requeue=true`: message can return to the queue and be redelivered.
- NACK/reject with `requeue=false`: message can move to DLX/DLQ if configured, or be dropped.
- Lose connection before ACK: unacked messages can be redelivered once the broker detects the connection/channel ended.

| Mechanism | Signal origin | Identifier for correlation | Meaning |
| --- | --- | --- | --- |
| Publisher confirm | **Broker → Publisher** | Publish sequence number on channel; `CorrelationData` in Spring | Publish handling outcome |
| Publisher return | **Broker → Publisher** | Message properties/headers and return callback | No routing path to final queue |
| Consumer acknowledgement | **Consumer → Broker** | `deliveryTag` on consuming channel | Delivery confirmed as processed per policy |
| Event idempotency | **Application/DB** | `eventId` or business key | Prevents duplicate business side effects on redelivery/retry |

**Dead-letter exchange (DLX)** typically handles messages already in a queue that are evicted under conditions such as reject/nack without requeue, TTL, or queue length limit. **Alternate exchange (AE)** handles messages the exchange could not route to any queue initially. Both mechanisms share the goal of preserving/monitoring error flows at **different stages**.

## 13. Lab: reproducing "client succeeded yet broker/queue unproven"

Run on the **lab vhost** `orders-dev`. Do not use production queues. Requires a RabbitMQ broker, topology declaration permissions, and Java Client, Spring AMQP, or Management UI equivalents.

### 13.1. Prepare topology

Create:

| Resource | Declaration |
| --- | --- |
| Exchange | `orders.events.demo`, `direct`, durable |
| Queue | `orders.created.demo.q`, durable, non-exclusive, non-auto-delete |
| Binding | `orders.events.demo` → `orders.created.demo.q`, key `order.created` |

Do not create an `order.unknown` binding. Do not configure an alternate exchange for the first part of the lab; distinguish it from a valid fallback in real setups.

### 13.2. Test four cases

| Test | Publish call | Observed expectation |
| --- | --- | --- |
| **A** | `order.created`, confirms disabled, `mandatory=false` | Client call returns, yet **no confirm proof** from broker |
| **B** | `order.created`, confirms enabled, `mandatory=true` | Confirm ACK arrives on broker success; queue has message if no consumer |
| **C** | `order.unknown`, confirms enabled, `mandatory=false` | Can receive confirm ACK **even though message did not enter queue** |
| **D** | `order.unknown`, confirms enabled, `mandatory=true` and return listener | Can receive **`basic.return`** alongside **confirm ACK** |

**Queue count:** running A–D in order with no consumer, no old messages, and normal A/B broker handling, the queue is expected to hold messages from **A and B**, not C/D. Test A lacking a confirm does not prove the message missed the broker; it simply lacks confirmation proof. Understand this distinction when interpreting results.

### 13.3. Verify with Management UI/CLI

In the RabbitMQ administration environment:

~~~bash
rabbitmqctl list_exchanges -p orders-dev name type durable
rabbitmqctl list_queues -p orders-dev name messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p orders-dev
~~~

The Management UI displays exchanges, bindings, and queues. If a consumer is running, `messages_ready=0` does not prove routing failed; the message might have been delivered and acked very quickly. Cross-check consumer logs and appropriate counters.

### 13.4. Controlled timeout or connection fault test

In the lab, inject network delay/fault or stop the client mid-publish to study **missing confirms**. Never run against a production broker, and never assume from specific timing that a frame was definitely lost. Afterward, check `eventId` in queues, broker logs, and outbox to verify **"unknown outcome" does not equal "broker definitely never received it."**

If you republish the same `eventId`, check your idempotent consumer to ensure business side effects run only once.

### 13.5. Test alternate exchange

Add a **fanout AE + fallback queue** and declare the AE on a separate test exchange or via proper migration/policy. Publish `order.unknown` with `mandatory=true`:

- If the AE routed the message to the fallback queue, the publisher **receives no unroutable return**.
- Confirm ACK still does not prove the business queue `orders.created.demo.q` received it.
- Inspect counts and metadata in the fallback queue to classify events missing bindings.

**Do not change arguments of an existing exchange via incompatible redeclaration**; RabbitMQ may close the channel with `PRECONDITION_FAILED`.

## 14. Observing and logging publish milestones accurately

Use structured logging that separates **send request**, **publish result**, and **consumer result**. Example:

~~~json
{
  "service": "order-service",
  "eventId": "evt-2026-001",
  "messageId": "msg-625a",
  "publishAttemptId": "pub-17",
  "exchange": "orders.events",
  "routingKey": "order.created",
  "vhost": "orders-prod",
  "publishState": "BROKER_CONFIRMED",
  "confirmation": "ACK",
  "routeState": "NOT_INDEPENDENTLY_VERIFIED",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

This is an **application log sample**, not JSON auto-generated by RabbitMQ. `routeState` has no default broker value; the system determines it from returns/AE/topology and queue verification where required.

Key metrics to collect:

| Metric | Detects |
| --- | --- |
| Publish attempts and confirm ACK/NACK counts | Rate of broker acceptance confirmation |
| Pending publishes / confirm timeouts | Slow connections, broker overload, uncertain-state events |
| Publisher returns | Routing with no final queue when `mandatory` is used |
| Messages entering fallback queue | Messages missing intended business route even without returns |
| Queue `ready`, `unacknowledged`, consumer count, deliver/ack rates | Backlog, unprocessed messages, bottlenecks |
| TTL/DLX/DLQ, retry rates | Messages that entered queues yet failed normal processing |
| Disk/memory alarms and flow control | Resource pressure affecting publish and confirm speed |

Do not use **`messageId` or `eventId` as per-message Prometheus labels** because cardinality is far too high. Keep IDs in logs/traces, and aggregate metrics by service, exchange, queue, outcome type, and environment.

## 15. Common misconceptions

**"No exception from `basicPublish` means the broker persisted the message."** False. You need publisher confirms for a broker signal, alongside proper queue/persistence configuration.

**"Publisher confirm ACK means every consumer finished its work."** False. It is a publisher-side confirmation, not a consumer acknowledgement.

**"Publisher confirm ACK means the message must be in the business queue."** Not always true. Unroutable messages can still ACK; an AE can divert them to another queue.

**"A message with no matching binding generates a publisher confirm NACK."** Not inherently. Unroutable and broker confirm NACK are two different phenomena.

**"Using `mandatory=true` and seeing no return is conclusive enough."** Incomplete: callbacks must be synchronized properly and alternate exchanges must be checked.

**"A timeout means the publish failed—generate a new `eventId` and resend."** False. The broker may have already received the message; generating a new `eventId` stops consumers from recognizing duplicates.

**"Having durable queues and persistent messages makes data loss impossible."** False. Publisher confirms, queue type/storage, policies, replicas, and incident controls are also needed.

**"Connection auto-recovery will automatically replay in-flight publishes accurately."** Do not assume so. You need an outbox, retries, and consumer idempotency.

**"An HTTP 200 from the publisher proves the work is done."** Not if the endpoint only enqueues work onto a message broker. API contracts must state clearly what state is confirmed.

## 16. Reliable publisher operations checklist

- [ ] Distinguished `CLIENT_SENT`, `BROKER_CONFIRMED`, `UNROUTABLE`, `UNKNOWN`, and `BUSINESS_PROCESSED`.
- [ ] Publisher uses confirm mode or Spring correlated publisher confirms appropriately.
- [ ] Deadlines and handling exist for ACK/NACK/timeout/connection loss; never mark success from `basicPublish` alone.
- [ ] `mandatory`/returns or AE used where missing bindings must be caught, distinguishing **fallback queue** from **business queue**.
- [ ] Messages needing durability configure persistence, durable queues, queue type, and storage protection properly.
- [ ] Immutable event IDs, outbox/durable event source, and idempotent consumers exist for retries.
- [ ] Consumer acknowledgements and retry/DLX/DLQ exist for **post-routing** failures.
- [ ] Logs/traces capture `eventId`, `publishAttemptId`, exchange, routing key, vhost, and confirm/return results.
- [ ] Metrics exist for confirm latency, publish returns, backlog, DLQ, and memory/disk alarms.
- [ ] Least-privilege vhost/user permissions, TLS as required, secret manager, and minimized sensitive metadata.
- [ ] Smoke tests cover matching key, unmatched key, confirm timeout, and consumer redelivery in test environments.

## 17. Self-assessment questions

1. Why is `basicPublish` returning insufficient proof that the broker accepted responsibility for the message?
2. What does a publisher confirm ACK confirm, and what does it **not** confirm? How does it differ from a consumer ACK?
3. An `order.unknown` message matches no binding, yet the publisher receives a confirm ACK. Is this abnormal?
4. What scenario do `mandatory=true` and `basic.return` address? Do they replace publisher confirms?
5. When the primary exchange fails to route yet an alternate exchange puts the message into a fallback queue, will the publisher necessarily receive `basic.return`?
6. If no confirm arrives before timeout, why must you not conclude the message was definitely lost?
7. Why should a retry preserve the old `eventId`, even if generating a new `messageId` for the publish attempt?
8. A consumer updated its database and then lost connection before acking. How does this relate to "the broker already confirmed the publish"?
9. Distinguish DLX/DLQ and AE by activation stage. When can a message already in a queue move to DLX?
10. Design an asynchronous order-intake API: what status do you return after saving to outbox, after publisher confirm, and after consumer confirms business completion?

## 18. References

- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): both ACK mechanisms, scope, and reliability.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publishing, `mandatory`, returns, and error handling.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): routing keys, bindings, and unroutable messages.
- [RabbitMQ — Alternate Exchanges](https://www.rabbitmq.com/docs/ae): fallback path for unroutable messages.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): connections, recovery, and uncertainty boundaries.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): durability and quorum replication.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `Channel`, confirm/return callbacks, and `BasicProperties`.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): check publisher confirms/returns and `RabbitTemplate` to verify APIs/settings for your Spring AMQP version.

### Remember

**A publish call finishing on the client does not prove the broker accepted the message.** To get a signal from the broker, use **publisher confirms**, yet **confirm ACK only confirms the publish under broker semantics—it does not prove the message reached the intended queue or was processed by a consumer**. Use **`mandatory`/publisher returns** and monitor alternate exchanges to detect unroutable publishes; use **consumer acknowledgements** to manage deliveries. When confirms time out or connections drop, the outcome is **uncertain** and retries can duplicate: keep `eventId` stable, consider a transactional outbox, handle idempotently, and monitor the entire path from publisher to queue and consumer.
