# Decoupling Systems, Asynchronous Processing, and Absorbing Traffic Spikes

> **Chapter:** ActiveMQ Overview  
> **Scope:** Apache ActiveMQ Classic, ActiveMQ Artemis, queues, topics, and JMS in asynchronous inter-service communication.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain why chains of synchronous calls make services dependent on each other's response times and availability.
2. Design a **producer → broker → consumer** flow to decouple when work is generated from when work is processed.
3. Distinguish a **queue** for work distribution from a **topic** for broadcasting events to multiple interested parties; relate how ActiveMQ Classic and Artemis route messages.
4. Estimate the message backlog when input load exceeds processing capacity, thereby identifying the limits of using a broker as a buffer.
5. Identify requirements for acknowledgment, transactions, redelivery, dead-letter queues (DLQ), idempotency, security, and operational observability.

**Core mindset:** A broker does not make a 500 ms task magically run in 5 ms. A broker lets an intake service **reliably record work**, respond early when appropriate, and then let consumers process the work according to actual capacity. The latency of the *entire business process* must still be measured and managed.

## 2. The Problem: One Request Triggers Too Many Calls

Suppose an e-commerce system has an order creation API. After saving the order to the database, the system must do three things:

- Send a confirmation email via an external provider.
- Update a search index or analytics data.
- Prepare a task to dispatch the order to the warehouse.

If the API calls every component synchronously, the typical flow looks like this:

```mermaid
sequenceDiagram
    autonumber
    participant C as Customer
    participant A as Order API
    participant D as Order DB
    participant E as Email Service
    participant W as Warehouse Service
    C->>A: POST /orders
    A->>D: Save order
    D-->>A: OK
    A->>E: Send email
    E-->>A: OK or timeout
    A->>W: Prepare warehouse task
    W-->>A: OK or timeout
    A-->>C: HTTP response
```

This design is simple when the system is small, but it introduces three forms of coupling:

| Coupling | Symptom | Consequence |
|---|---|---|
| **Temporal** | The API must wait for email/warehouse replies. | Response time grows with downstream tasks. |
| **Availability** | Email Service slows down or disconnects. | The API can time out even though the order was already saved successfully. |
| **Load capacity** | A flash promotion generates thousands of orders per second. | Connections, threads, and retries pile up onto downstream systems. |

For example, saving an order takes 40 ms while sending an email occasionally takes 3 seconds. If the API waits on email, the buyer waits too. Worse, after the database saves the order, the API might time out and the customer retries the request: without a deduplication key, the system may create two orders. Increasing timeouts only stretches wait time; it does not eliminate the dependency.

Not every step belongs in a queue. For instance, if business rules allow confirming an order **only after checking inventory or authorizing payment**, you must pinpoint the exact consistency boundary that must be reached before returning success. Sending emails and updating analytics can usually happen later; whether charging money or reserving stock runs upfront depends on business rules.

## 3. The Solution: Place a Broker Between Work Origin and Work Execution

In a messaging architecture, roles can be separated as follows:

- **Producer** creates and sends a message describing work to do or an event that occurred.
- **Message broker** ingests, stores/routes, and forwards messages to the right destinations per configuration.
- **Consumer** receives messages, executes business logic, and acknowledges completion.
- **Destination** is the logical target, typically a queue or topic in the JMS API.

```mermaid
flowchart LR
    U[Customer] --> A[Order API]
    A --> D[(Order DB)]
    D --> O[(Transactional outbox)]
    O --> P[Outbox publisher]
    P --> B[(ActiveMQ broker)]
    B --> T[Topic: orders.events]
    T --> F[Subscription: Fulfillment]
    T --> E[Subscription: Email]
    F --> W[Warehouse event handler]
    E --> M[Email event handler]
```

The diagram uses a **transactional outbox** to illustrate emitting a message tied to saving the order, while a topic distributes copies of the event to matching subscriptions. If multiple workers need to share work from one queue, use the queue model in section 4; do not assume the broker automatically clones a queue message into multiple other queues. A small system may send straight from producer to broker to learn how JMS works; when you must guarantee that a saved order eventually produces its corresponding event, an outbox closes a critical failure gap (section 8).

The new processing flow:

1. Order API validates input, enforces synchronous business conditions, and saves the order.
2. The system records the intent to emit `OrderCreated` and then forwards it to the broker.
3. The API can return `201 Created` once the order exists and the API contract allows post-processing tasks to run later. The order status should clearly reflect the next stage, such as `PENDING_FULFILLMENT`.
4. Consumers receive the message, process it, and acknowledge. If workers are temporarily down, the broker holds eligible messages/redelivers according to policy.

**Decoupling does not mean zero constraints.** Producers and consumers must still agree on message schema, business semantics, event identity, access permissions, and error-handling policy. They simply do not need to be online at the same instant or deployed in lockstep.

### Command vs. Event: Don't Name Them Arbitrarily

Two common message kinds carry different semantics:

| Kind | Example | Meaning |
|---|---|---|
| **Command** | `PrepareShipment { orderId }` | Requests a component to perform a specific action; usually has one responsible worker group. |
| **Event** | `OrderCreated { eventId, orderId, occurredAt }` | Announces a fact that has happened; multiple systems can react independently. |

Avoid stuffing serialized Java objects into messages as a long-term integration contract. JSON/Avro/Protobuf with a `schemaVersion` and compatibility rules are easier to coordinate across languages, though data types and schema evolution still require discipline.

## 4. Queue, Topic, and Routing in ActiveMQ

### Queue: One Job Processed by One Consumer per Delivery

With the `orders.fulfillment` queue, multiple consumers can compete for work. Within a single successful delivery, each message goes to **one** consumer on that queue; if the consumer fails before acknowledging, the message can be redelivered.

```mermaid
flowchart LR
    P[Producer] --> Q[(Queue)]
    Q --> C1[Consumer A]
    Q --> C2[Consumer B]
    Q --> C3[Consumer C]
```

Queues fit shipment generation, file conversion, job-based email sending, and payment processing under proper controls. Adding consumers can increase throughput when tasks are independent enough and downstream systems have headroom. **Global ordering is not guaranteed by default** when there are multiple consumers or redeliveries; workflows requiring strict per-`orderId` sequencing need partitioning/message-group design and verification of broker and consumer behavior.

### Topic: One Event, Multiple Subscribers

With the `orders.events` topic, each matching subscription can receive a copy of the same event. For example, one updates reporting, one sends email, and one updates the CRM system.

```mermaid
flowchart LR
    P[Order Event Publisher] --> T[(Topic: orders.events)]
    T --> S1[Subscription: Email]
    T --> S2[Subscription: Analytics]
    T --> S3[Subscription: CRM]
```

In JMS, a **non-durable subscription** usually misses messages published while the subscriber is absent; a **durable subscription** lets the broker retain eligible messages while the subscriber is temporarily offline, within configured retention, resource, and policy limits. Do not infer that every topic subscriber automatically receives past events.

### ActiveMQ Classic and Artemis Do Not Share the Same Internal Model

| Aspect | ActiveMQ Classic | ActiveMQ Artemis |
|---|---|---|
| JMS user-facing view | `Queue` and `Topic`. | Still supports `Queue` and `Topic` via JMS. |
| Notable routing concept | Queue/topic destinations; includes configurable features such as virtual destinations. | **Address** with one or more queues; **anycast** or **multicast** routing type. |
| Common distribution | Queues share work among consumers; topics broadcast to subscriptions. | Anycast typically delivers a message to one queue; multicast broadcasts to multiple matching queues/subscriptions. |
| Java client | Pick the ActiveMQ Classic JMS client matching the broker/API version. | Pick the Artemis JMS client matching the broker/API version. |

In other words, queue/topic is an intuitive application-layer model; when deploying Artemis, check the actual **address, queue, routing type, and auto-create settings**. Using the same destination name does not prove messages route identically between the two products. Do not assume both brokers share the same storage mechanism, retry configuration, or HA mechanism.

## 5. Why Can a Broker Absorb Traffic Spikes?

If the arrival rate temporarily exceeds the consumer service rate, the broker can hold queued messages. Once load drops, consumers drain the backlog.

Notation:

- `λ` (*lambda*): new messages arriving per second.
- `μ` (*mu*): total messages successfully processed per second across consumers.
- `T`: duration of the high-load burst, in seconds.
- `B`: number of messages building up in the queue.

If `λ > μ`, ignoring complicating factors and assuming an initially empty queue, the accumulated messages are approximately:

\[
B \approx (\lambda - \mu)\,T
\]

### Capacity Calculation Example for a Flash Sale

Suppose:

- Normal load: `λ_base = 500 messages/second`.
- During a 60-second peak: `λ_peak = 6,000 messages/second`.
- All workers combined sustain `μ = 2,000 messages/second`.
- Average payload per message is `2 KB` (for estimation only).

Backlog at the end of the peak:

\[
B = (6,000 - 2,000) \times 60 = 240,000\ \text{messages}
\]

The **raw payload** size is roughly `240,000 × 2 KB = 480 MB`. Actual broker disk usage can be significantly higher due to headers, indexes, journals, metadata, persistence overhead, HA replicas, and other settings. Never use 480 MB as the sole disk allocation figure.

After the spike, arrivals return to 500/second. The net backlog drain rate is `2,000 - 500 = 1,500 messages/second`; the time required to clear the backlog is approximately:

\[
T_{drain} = \frac{240,000}{1,500} = 160\ \text{seconds}
\]

At the end of the peak, a new message entering a FIFO queue behind 240,000 messages may wait around `240,000 / 2,000 = 120 seconds` before being processed, excluding variance and real-world overhead. Therefore, **a faster API does not mean faster end-to-end business completion**.

### When Does Load Buffering Fail?

A broker helps only when overload is **bounded** and followed by a period where `μ > λ` to drain the backlog. If inflow stays at 2,500/second while workers max out at 2,000/second, the backlog grows indefinitely until hitting disk/memory/broker policy limits.

To build a safe system, combine:

1. **Bounded capacity:** set resource limits, quotas, message size caps, and queue-full policies; know whether producers will block, error, or hit flow control.
2. **Backpressure/rate limiting:** throttle intake, apply admission control, or deliberately reject overload when needed; do not push unbounded traffic into the broker.
3. **Controlled consumer scaling:** add workers only if CPU, databases, and downstream APIs have spare capacity; overscaling workers can crash the DB before the broker.
4. **Track message age:** besides queue depth, measure time from `createdAt/enqueuedAt` to completion; even a short queue can breach SLAs if each job takes minutes.
5. **Prioritization and workload isolation:** separate short/long jobs and urgent/non-urgent work with appropriate queues or structures so one job class does not starve everything else.

Never treat a single benchmark throughput number as an operational guarantee. Message size, persistent vs. non-persistent delivery, transactions, network, disk, subscriber count, and acknowledgment mode all affect real results.

## 6. Java Producer/Consumer with JMS: Minimal Example

**Example scope:** The code uses the **ActiveMQ Classic JMS client compatible with the `javax.jms` API** for illustration. You need a Classic broker running at `tcp://localhost:61616`, the `org.apache.activemq:activemq-client` dependency from a branch supporting `javax.jms`, and authentication configured for your local environment. Artemis uses its own client factory/package (such as `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory`); choose a dependency matching the JMS namespace of your broker/client version. Applications using newer Jakarta JMS can import `jakarta.jms` instead of `javax.jms`; do not mix the two namespaces in the same example.

### 6.1. Producer Sending a Job to a Queue

```java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;
import java.util.UUID;

public final class OrderProducer {
    public static void main(String[] args) throws Exception {
        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory("tcp://localhost:61616");
        Connection connection = factory.createConnection();

        try {
            Session session = connection.createSession(
                false, Session.AUTO_ACKNOWLEDGE);
            try {
                Queue queue = session.createQueue("orders.fulfillment");
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    TextMessage message = session.createTextMessage(
                        "{\"orderId\":\"ORD-1001\",\"schemaVersion\":1}");
                    message.setStringProperty("eventId",
                        UUID.randomUUID().toString());
                    message.setStringProperty("eventType", "PrepareShipment");

                    producer.send(message);
                    System.out.println("Sent messageId="
                        + message.getJMSMessageID());
                } finally {
                    producer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
```

`DeliveryMode.PERSISTENT` requests durable delivery per JMS semantics, though power-loss safety still depends on the broker's persistence policy and write confirmations. The producer must handle `send()` failures and never assume the message reached the broker without an appropriate send result. With orders in a DB, a successful send still does not automatically form an atomic transaction between the DB and the broker.

### 6.2. Consumer Receiving and Acknowledging Inside a JMS Transaction

```java
import javax.jms.Connection;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class OrderConsumer {
    public static void main(String[] args) throws Exception {
        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory("tcp://localhost:61616");
        Connection connection = factory.createConnection();

        try {
            Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("orders.fulfillment");
                MessageConsumer consumer = session.createConsumer(queue);
                try {
                    connection.start();
                    while (!Thread.currentThread().isInterrupted()) {
                        Message message = consumer.receive(1000);
                        if (message == null) {
                            continue;
                        }
                        try {
                            if (!(message instanceof TextMessage)) {
                                throw new IllegalArgumentException(
                                    "Only TextMessage is supported");
                            }
                            TextMessage text = (TextMessage) message;
                            String eventId = text.getStringProperty("eventId");

                            // Illustrates processing; production systems need
                            // business logic and duplicate protection.
                            process(eventId, text.getText());
                            session.commit(); // Confirm message processed.
                        } catch (Exception exception) {
                            session.rollback(); // Message may be redelivered.
                            System.err.println("Processing error: "
                                + exception.getMessage());
                        }
                    }
                } finally {
                    consumer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void process(String eventId, String payload) {
        System.out.println("Processing event=" + eventId
            + ", payload=" + payload);
    }
}
```

In this consumer, `commit()` marks the **JMS** transaction successful; `rollback()` allows redelivery according to broker/client policy. The `process()` method only prints logs for demo purposes and is **not equivalent to safe business processing**. With real DB updates, the DB transaction and the JMS transaction are two separate boundaries unless a designed coordination mechanism is in place. Idempotency is needed to survive cases where the DB commits but the JVM crashes before JMS commit.

In real applications, configure graceful consumer shutdown, timeouts, retry/redelivery with backoff intervals, resource pooling, error observability, and manage secrets via environment variables or a secret manager. Never hardcode production usernames/passwords or leave management ports publicly exposed.

## 7. Why Receiving a Message Does Not Mean Processing Succeeded

Common failure points sit **between** message delivery and business completion:

```mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant D as Business DB
    B->>C: Deliver message E-42
    C->>D: Write business result
    D-->>C: COMMIT succeeds
    Note over C: Process dies before JMS commit
    B->>C: Redeliver E-42
    C->>D: Same operation may run a 2nd time
```

In practice, redelivery can occur after disconnects, timeouts, rollbacks, crashes, or broker failovers. Therefore, distinguish:

| Semantics | Practical Meaning | Things to Watch |
|---|---|---|
| **At-most-once** | Messages may be lost at some failure points, without intentional redelivery. | Fits low-value telemetry; never use blindly for critical tasks. |
| **At-least-once** | The system may redeliver until acknowledged or retries are exhausted. | Can cause duplicate processing; this is the practical baseline for many critical workflows. |
| **Business-level exactly-once** | The business effect happens only once for a given identifier. | Requires idempotency/transactional constraints where effects are stored; cannot be inferred solely from a broker config flag. |

**Acknowledgment:** `AUTO_ACKNOWLEDGE` lets the JMS library acknowledge automatically per session semantics; `CLIENT_ACKNOWLEDGE` lets the application acknowledge explicitly, though one `acknowledge()` call can acknowledge **every** message consumed in the same session, not just the current message. A **transacted session** is often clearer when you need to `commit()` or `rollback()` a JMS unit of work.

**Idempotency:** every message should carry an `eventId`/`commandId` that stays stable across redeliveries. For instance, the consumer inserts into `processed_messages(event_id)` with a `UNIQUE` constraint while updating business state in the **same DB transaction**. If `eventId` was already processed, the consumer skips the second side effect and still acknowledges the message. Running a separate `SELECT` then `INSERT` non-atomically invites race conditions when two workers run concurrently; use a unique constraint or an atomic upsert.

**Processing order:** when an order transitions `Created → Paid → Shipped`, messages can arrive out of expected order if emitted from multiple sources or retried. Design a state machine and check state `version` so a late `Created` cannot overwrite `Shipped`. If strict per-key sequencing is needed, consider partitioning/message grouping and verify actual broker behavior.

## 8. The Dual-Write Problem: Saved to DB but Failed to Send Message

Suppose Order API does:

```text
1. INSERT INTO orders ...     -> COMMIT succeeds
2. producer.send(OrderCreated) -> broker connection drops
```

The order is in the DB, yet downstream systems never learn about it. Swapping the order does not solve it either: sending the message first and then rolling back the DB makes consumers process an event that never actually committed.

**Transactional outbox** solves this by writing the order and the pending event record within the **same DB transaction**:

```sql
BEGIN;

INSERT INTO orders (order_id, status)
VALUES ('ORD-1001', 'PENDING_FULFILLMENT');

INSERT INTO outbox (event_id, event_type, aggregate_id, payload, published_at)
VALUES ('E-1001', 'OrderCreated', 'ORD-1001',
        '{"orderId":"ORD-1001","schemaVersion":1}', NULL);

COMMIT;
```

An **outbox publisher** reads unpublished records, sends them to the broker, and marks them published. If the publisher crashes right after `send()` succeeds but before updating the DB mark, it may send again. Thus outbox pairs with **idempotent consumers**; outbox does not mean duplicate messages can never occur.

Publisher implementation options include polling with proper locking/claiming and change data capture (CDC). Monitor outbox lag, unpublished row counts, and cleanup of published rows. For complex multi-service workflows, sagas can manage state, timeouts, and compensation; sagas do not remove the need for idempotency.

## 9. Retry, Redelivery, and DLQ: Which Errors Should Be Retried?

Not every error should loop forever:

| Error Type | Example | Recommended Handling |
|---|---|---|
| **Transient** | Brief DB timeout, HTTP 503 from partner service. | Bounded retries with delay/backoff and monitoring. |
| **Invalid data** | Malformed JSON, unsupported `schemaVersion`. | Record error details, move to quarantine/DLQ per policy. |
| **Business conflict** | Order already canceled when shipment command arrives. | Handle via state machine or record an explicit rejection; avoid pointless retries. |
| **Sustained outage** | DB disconnected for several minutes. | Downstream circuit breaker, throttle retry rate, alert, and control backlog. |

Desired flow:

```mermaid
flowchart LR
    Q[(Queue)] --> C[Consumer]
    C -->|Success| A[Commit/Ack]
    C -->|Retryable error| R[Delayed redelivery]
    R --> Q
    C -->|Max attempts or unrecoverable error| D[(DLQ)]
    D --> I[Investigate, fix data/config]
    I --> M[Controlled replay]
```

A DLQ (dead-letter queue) holds messages that could not be processed under the applied policy. DLQ names, redelivery counts, delays, exponential backoff, TTL, and poison-message handling **vary across Classic/Artemis and broker/client configurations**. Do not assume every `rollback()` leads to a DLQ after a fixed universal number. With Classic clients, redelivery policy and poison acknowledgment behavior must be verified; with Artemis, check address settings such as `max-delivery-attempts`, `redelivery-delay`, and `dead-letter-address` for your running version.

When replaying a DLQ, always preserve the message identifier or map back to the original ID, log the failure cause, prevent replay floods, and rely on idempotency. Avoid creating an infinite `DLQ → main queue → DLQ` loop without human visibility.

## 10. Operating a Reliable Broker

### Signals to Monitor

| Signal | Question to Answer |
|---|---|
| **Queue depth / message count** | Is backlog growing or shrinking? Is it approaching resource limits? |
| **Oldest message age / end-to-end latency** | Are any jobs waiting past SLA? |
| **Enqueue/dequeue/ack rate** | Are publish and processing rates balanced? |
| **Redelivery count and DLQ growth** | Are errors repeating or unprocessable messages piling up? |
| **Consumer count, busy time, processing duration** | Are workers alive and is more capacity needed? |
| **Disk/journal/memory usage, connections** | Is the broker at risk of hitting storage or connection limits? |
| **Outbox pending and publish lag** | Are messages failing to reach the broker due to producer/outbox issues? |

When a queue spikes sharply, inspect **both producers and consumers**: sometimes the fault is in a downstream DB while the broker simply reflects the backlog. Alerts should combine backlog size, growth rate, message age, and recovery capacity. A queue with 100,000 messages draining at 50,000/second is very different from a queue with 1,000 messages whose consumers are dead.

### Data Safety, Security, and Deployment

- **Persistence and HA:** persistent messages require durable storage enabled on the broker, appropriate replication/backup/failover policies, and recovery testing. Having a broker replica does not replace backups or power-loss tests.
- **Transport security:** use TLS on links needing protection; never expose broker connectors or admin consoles publicly without controls.
- **Authentication and authorization:** issue accounts/roles for producers, consumers, and operators per required queue/topic; separate publish, consume, and admin privileges.
- **Resources:** enforce disk, memory, connection, and message-size limits; verify flow control, paging, and address/queue settings for your specific product.
- **Message contracts:** avoid placing passwords, tokens, or excess sensitive data in payloads/logs; use correlation IDs, event IDs, schema versions, and suitable retention policies.
- **Upgrades and migration:** ActiveMQ Classic and Artemis have different architectures; verify client protocols, destination mapping, transactions, and operational config before switching brokers.

## 11. Hands-On: Observing Load Buffering

**Setup:** a local ActiveMQ Classic broker, an `orders.fulfillment` queue, the Java producer/consumer programs from section 6, and visibility into message counts via the management tool. This is a local lab; never send test messages to production queues.

1. **Measure baseline:** run one consumer, send one message via `OrderProducer`, verify the consumer receives it and the queue returns to empty. Record `JMSMessageID` and `eventId`.
2. **Simulate a slow consumer:** modify `process()` in the demo code to sleep 200 ms per message using `Thread.sleep(200)` with proper `InterruptedException` handling. One consumer then caps out at about 5 messages/second, excluding overhead.
3. **Create a burst:** change the demo producer into a loop sending 100 messages with distinct `eventId`s. While the producer sends faster than the consumer, observe message count climbing and then draining after the producer stops.
4. **Test competing consumers:** start two more consumers on the same queue. Observe messages distributed across workers and how backlog drain time changes; check downstream limits before extrapolating to production.
5. **Test failure:** make `process()` throw an intentional exception for one `eventId`. Observe `rollback()`, redelivery, retry limits, and DLQ under **your actual config**. Stop the test if a hot retry loop appears; configure delay and finite retry limits.
6. **Recover after failure:** fix the processing code or root cause, verify safe replay, and observe duplicates. State how you would ensure an email/shipment is never created twice in production.

### Self-Check Questions

1. If workers process 300 messages/second while producers continuously emit 450 messages/second, what happens to the queue? What must change for long-term stability?
2. Why does returning HTTP `201` right after `producer.send()` not prove an order was saved to the DB?
3. Why does `DeliveryMode.PERSISTENT` not by itself solve the “DB commit succeeded but broker send failed” error?
4. When three consumers share one queue, is each message automatically delivered to all three? When do you need a topic/durable subscription?
5. If a consumer already sent an email but crashed before `session.commit()`, how do you prevent sending duplicate emails?

Hint for question 1: backlog grows by roughly `150 messages/second`; long-term, you must reduce ingress or sustainably increase processing capacity above ingress, while configuring limits and alerts.

## 12. Conclusion and Design Principles

ActiveMQ enables services to communicate asynchronously through a broker, letting systems regulate when work gets executed. **Queues** fit distributing a job among workers; **topics** fit broadcasting events to multiple subscribers. **ActiveMQ Classic** and **Artemis** both address common messaging needs but have distinct routing models and configuration styles, especially Artemis's addresses and anycast/multicast routing.

When designing for traffic spikes, always answer four questions: *Is the work recorded reliably? Can processing capacity keep up with total arrivals over the long run? If a consumer processes duplicates, is the business outcome safe? If a downstream dependency stays down, who gets alerted and how is recovery performed?* A broker only shines when paired with capacity bounds, retry/DLQ policies, idempotency, and operational observability. This forms the foundation for building Java producer/consumer applications resilient to heavy load and real-world failures.
