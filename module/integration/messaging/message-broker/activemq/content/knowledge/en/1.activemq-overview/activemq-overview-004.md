# The Journey of a Message from Send to Completion

## 1. Context: Why Look at the Full Message Lifecycle?

In an asynchronous system, one service may emit an **OrderPlaced** event when a customer places an order, while the inventory service processes that event a few milliseconds, minutes, or longer later if overloaded. The two services do not need to hold open the same HTTP connection throughout the process. **Apache ActiveMQ** acts as the message broker: ingesting messages, storing or routing them according to configuration, and delivering them to consuming applications.

This lesson traces **one specific message** from the moment the producer creates it until the consumer finishes processing it, including failure paths. Concepts are illustrated using **JMS (Java Message Service / Jakarta Messaging)**, **ActiveMQ Classic**, and **ActiveMQ Artemis**. In both brokers, distinguish three milestones:

- **Producer send succeeded:** the sender finished the send call or send transaction under the client/broker contract.
- **Broker accepted and optionally stored the message:** the message entered the broker's persistence, routing, and dispatch pipeline.
- **Consumer processing succeeded:** business logic ran successfully **and** the consumer confirmed the result to the broker.

These three milestones are not equivalent. A successful send call **does not prove** that the receiving business task has completed.

### End-to-End Scenario

Suppose the Order service sends the following message to the **orders.in** queue:

~~~json
{
  "eventId": "a2bc9e7e-c338-43c2-a515-64db0af03eb5",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "orderId": "ORD-2401",
  "customerId": "CUS-18",
  "occurredAt": "2026-11-17T07:00:00Z"
}
~~~

The Inventory service consumes the message and reserves stock. The **eventId** key is a stable business identifier used to prevent duplicate processing; it differs from the **JMSMessageID** header assigned by the JMS provider. The sample data is for learning only and does not imply the broker understands JSON structure or validates orders on its own.

~~~mermaid
sequenceDiagram
    autonumber
    participant P as Order Service / Producer
    participant B as ActiveMQ broker
    participant Q as Queue orders.in
    participant C as Inventory / Consumer
    participant D as Inventory DB

    P->>B: send(OrderPlaced, PERSISTENT)
    B->>B: Check permissions, routing, store per config
    B->>Q: Place message into queue
    B-->>P: Complete send/commit
    B->>C: Dispatch message
    C->>D: Process + record eventId in DB transaction
    D-->>C: COMMIT succeeds
    C->>B: JMS acknowledgment / session commit
    B->>Q: Mark message as consumed
~~~

The diagram shows the **happy path**. When errors happen between steps, the broker and application must coordinate redelivery, retries, dead-letter queues (DLQ), and idempotency.

## 2. Step 1 — Producer Creates an Identifiable and Processable Message

Before sending, the producer must decide **where to send**, **what the content is**, **what durability is required**, and **how the consumer identifies the business operation**.

| Element | Role in the Journey | Design Notes |
| --- | --- | --- |
| Destination | Queue or topic where the producer sends | Logical name must match broker routing configuration |
| Body | Payload: TextMessage, BytesMessage, etc. | Prefer formats with explicit schema and version |
| eventId | Application-generated event identifier | Keep unchanged when the application retries or resends the same event |
| JMSMessageID | ID assigned by the JMS provider on send | Useful for broker tracing; does not replace eventId across systems |
| JMSCorrelationID | Links messages to a request/workflow | Especially useful for request–reply |
| Properties | Metadata for filtering/routing, such as eventType | Avoid putting confidential data in metadata unnecessarily |
| Delivery mode | PERSISTENT or NON_PERSISTENT | Specifies desired durability policy |
| TTL / expiration | Duration while the message remains meaningful | Expiration differs from processing error and may go to an expiry queue |
| Priority | Dispatch priority hint | Do not treat as an absolute ordering guarantee |

**Event contract design:** consumers need to know how to validate **eventType**, **schemaVersion**, required fields, and how to reject incompatible versions. The broker only transports bytes/messages; it does not enforce the business semantics of JSON.

For example, **OrderPlaced** is an event that happened; **ReserveInventory** is a command requesting work. When using event names, consumers should be resilient to duplicate events. When using commands, clearly define who is authorized to execute, when timeouts apply, and how results are returned.

### When to Emit Events Relative to the Database

If the Order service saves an order to the database and then sends via JMS, there are two symmetric failure modes:

1. Database commits, but the app crashes before sending: the order exists, yet the event was never emitted.
2. The event is sent, but the database transaction fails: the consumer may process a non-existent order.

**Transactional outbox** closes this common gap: write the order record and the outbox record in the **same database transaction**; another process reads the outbox, sends via JMS, and marks it published. That process can send duplicates if it crashes between broker acceptance and marking the outbox; therefore a **stable eventId** and **idempotent consumers** remain mandatory. A local JMS transaction by itself does not make a database transaction atomic with the broker.

## 3. Step 2 — Producer Sends and Broker Ingests

The typical sequence is:

1. The JMS client opens a connection to the broker and authenticates if security is enabled.
2. The client creates the destination and message, choosing delivery mode/TTL/priority.
3. The client calls **send**; if using a transacted session, it also calls **commit** to finish the JMS transaction.
4. The broker checks send permissions, acceptance rules, routing, and resource policies.
5. For messages requiring durable storage, the broker uses persistence per configuration; once the broker completes send/commit under its contract, the producer gets the result.

**PERSISTENT** asks the JMS provider to persist messages across broker restarts according to provider guarantees and actual configuration. It **does not** mean every copy of the data has been replicated to another machine, nor does it make end-to-end processing exactly-once. Surviving total node loss requires inspecting HA topology, storage, replication or shared store, and testing failover.

**NON_PERSISTENT** can reduce storage overhead at the cost of higher message-loss risk on failure. Choose mode based on business impact: order placement, payments, and stock changes typically need high durability; ephemeral status updates can accept the tradeoff.

### When Send Fails or the Outcome Is Ambiguous

If the producer times out after the broker already accepted the message, the client cannot tell whether the message was received. Sending again can create **two deliveries with identical business intent**. Therefore:

- Producer retries should keep the same **eventId**, with bounded timeouts/backoff.
- Consumers must deduplicate at the boundary where side effects occur.
- Log **eventId**, **JMSMessageID**, destination, send/commit outcome, and timestamp for reconciliation.
- Never report that inventory has been reserved solely because the send call returned success.

### What Scope Does a JMS Transaction Have?

A **transacted** JMS session groups sends and receives on that session into a JMS transaction. **commit** confirms those operations; **rollback** aborts uncommitted operations and makes received messages eligible for redelivery. It **does not automatically cover** JDBC transactions, HTTP calls, emails, or external payments. Coordinating multiple systems requires dedicated designs such as outbox, inbox/idempotency, or a properly supported and operated distributed transaction mechanism.

## 4. Step 3 — Broker Decides the Path: Queue, Topic, and Routing

### Queue: Assigning One Job to One Consumer

With a **point-to-point queue**, each message in the queue is typically delivered to **one** consumer in the group reading from that queue. If three Inventory instances read **orders.in**, a single event is not processed by all three; the broker distributes to share load.

~~~mermaid
flowchart LR
    P[Order Producer] --> Q[(orders.in)]
    Q --> C1[Inventory instance A]
    Q --> C2[Inventory instance B]
    Q --> C3[Inventory instance C]
~~~

This is the **competing consumers** pattern. Unacknowledged messages may still require redelivery when a consumer disconnects or rolls back. Consumer count affects throughput, while also increasing concurrency and ordering complexity.

### Topic: Broadcasting Events to Multiple Interested Groups

With a **publish/subscribe topic**, a message can be delivered to multiple subscriptions, such as Inventory, Notification, and Analytics. Each subscription has its own delivery progress and acknowledgments; one subscriber finishing does not prove the other two have finished.

~~~mermaid
flowchart LR
    P[Order Producer] --> T((orders.events))
    T --> I[Inventory subscription]
    T --> N[Notification subscription]
    T --> A[Analytics subscription]
~~~

For **non-durable** subscribers, messages arriving while the subscriber is offline are usually not retained individually for it. For a **durable subscription**, the broker can hold messages for the subscription even while the client temporarily disconnects, provided the subscription already exists and storage configuration permits. Durable subscriptions are not infinite history: retention, TTL, quotas, and subscription lifecycle still matter.

### ActiveMQ Classic and Artemis: Same Concepts, Different Internals

| Perspective | ActiveMQ Classic | ActiveMQ Artemis |
| --- | --- | --- |
| Application interface | Supports JMS queues/topics | Supports JMS queues/topics along with other protocols depending on configuration |
| Destination organization | Queues and topics are standard destinations | **Address** routes to **queues** bound by routing type |
| Point-to-point | JMS queue | Typically mapped to **ANYCAST** routing |
| Publish/subscribe | JMS topic and subscriptions | Typically mapped to **MULTICAST** routing, with a receiving queue per subscription |
| Retry/DLQ configuration | Combines client/broker redelivery policies and dead-letter strategy | Typically uses **address-settings** such as redelivery-delay, max-delivery-attempts, dead-letter-address |
| Operational details | Depends on Classic version and configuration | Depends on Artemis version, protocol, and configuration |

In Artemis, an **address** is where messages are routed; a **queue** is where messages wait for consumers. ANYCAST routes a single delivery to an eligible queue; MULTICAST delivers copies to matching subscription queues. An address can support multiple routing types, so when creating destinations or using non-JMS protocols, declare intent explicitly to avoid unintended routing.

Never copy Classic configurations verbatim to Artemis. The two products share similar application APIs at the JMS layer, but property names, routing models, subscription management, and per-version behavior differ.

### Is Message Receive Order Preserved?

A broker can preserve order under certain conditions, yet **you should not base business correctness on strict FIFO** when multiple producers/consumers, priorities, prefetch, retries, redelivery, or failover are present. Two consecutive messages for one order can complete business logic out of order when processed concurrently. If per-**orderId** ordering matters, use a per-key serialization strategy, grouping/partitioning, database version checks, or reject backward state transitions.

## 5. Step 4 — Broker Dispatches, Consumer Receives and Begins Processing

After routing, the message is **ready for delivery** or waiting because no consumer is present, the broker hit resource limits, or consumers cannot accept more. Depending on configuration, the broker can pre-send a batch of messages into the consumer's buffer (**prefetch/consumer window**). That creates a distinction between:

- **Dispatched by broker:** the broker sent the message to the client or placed it in the client-side buffer.
- **Processed by application:** business logic validated and committed side effects.
- **Acknowledged to broker:** the broker has grounds to end the delivery lifecycle of that message for the queue/subscription.

Prefetch boosts throughput but reduces fairness when a slow consumer hoards messages; it also makes monitoring “in-flight” message counts essential. **Queue depth = 0** does not prove all work is done if messages are still in-flight.

A consumer should implement a clear sequence:

1. Receive the message and read headers/properties.
2. Validate message type, schemaVersion, eventId, and required fields.
3. Check whether the event has already been processed using durable **idempotency**.
4. Apply business changes inside a database transaction.
5. Commit the database transaction.
6. Only after business state is durable, **acknowledge** or **commit the JMS session**.

When using an asynchronous listener, callbacks must honor the same logical order. Never launch background work and return immediately under automatic acknowledgment, because the broker may consider the message finished before the background task completes.

## 6. Step 5 — Acknowledgment and Transaction Define What “Done” Means

JMS provides common acknowledgment modes:

| Mode | When Is the Message Acknowledged? | Cases to Watch |
| --- | --- | --- |
| **AUTO_ACKNOWLEDGE** | Provider auto-acknowledges per synchronous receive rules or when the listener returns normally | Do not return from the callback early while side effects run on another thread |
| **CLIENT_ACKNOWLEDGE** | Application calls **acknowledge()** | Per JMS, calling on one message can acknowledge **all consumed messages in the same session**, not only that single message |
| **DUPS_OK_ACKNOWLEDGE** | Provider may acknowledge lazily in batches | Increases chance of duplicates; unsuitable when tight ack boundaries are expected |
| **SESSION_TRANSACTED** | **commit()** confirms receives/sends in the JMS transaction; **rollback()** aborts uncommitted operations | Must explicitly commit/rollback; manual ack as in non-transacted sessions does not apply |

On the happy path, the broker marks the queue/subscription message acknowledged and can release storage via housekeeping. **“Done”** therefore has two halves: **side effects committed** and **broker received ack/commit**.

### The Most Critical Failure Point

~~~mermaid
flowchart TD
    R[Consumer receives message] --> D{DB write succeeded?}
    D -- No --> RB[JMS rollback]
    RB --> RE[Redelivery after delay]
    D -- Yes --> A{JMS commit succeeded?}
    A -- Yes --> DONE[Broker marks complete]
    A -- Unknown --> DUP[May receive message again]
    DUP --> I[Check eventId for idempotent handling]
    I --> A
~~~

Suppose the consumer **committed the DB**, then lost connection right before JMS commit. The broker does not know the side effect succeeded and may redeliver the message. If the consumer reserves stock a second time, inventory becomes inaccurate. Hence **at-least-once delivery** must pair with **idempotent processing**. “Exactly once” in business outcomes must be engineered at the application/database boundary; never infer it from JMS acknowledgment alone.

## 7. Step 6 — On Failure: Redelivery, Backoff, DLQ, and Expiry

A message can fail due to transient errors (DB busy, network drop), permanent data errors (bad schema, invalid orderId), or consumer bugs. Do not treat all three alike.

| Failure Point | What Can the Broker/Consumer Do? | What Must the Application Do? |
| --- | --- | --- |
| Producer timeout after send | Message may or may not have reached the broker | Controlled retry using the same eventId |
| Consumer crashes before processing | Unacknowledged message is redelivered per policy | Restart, process idempotently |
| DB rollback or downstream outage | Consumer rolls back JMS, broker schedules redelivery | Exponential backoff or appropriate delay; cap attempts |
| DB committed but JMS commit failed | Message may reappear | Detect already-processed eventId, acknowledge without repeating side effect |
| Repeated invalid schema message | Repeatedly rolls back, risking queue blockage | Route to DLQ/quarantine or let broker move it after retry threshold |
| No consumers available | Message waits until a consumer becomes ready | Monitor backlog, age, quotas, and TTL |
| Message exceeds TTL | Broker handles expiration; may route to expiry destination | Define clear business handling for expired events |

**Redelivery** is the broker/client delivering an unacknowledged message again, typically after rollback, connection failure, or session recovery. Distinguish **delivery count** from how many times business logic succeeded. The **JMSRedelivered** header and **JMSXDeliveryCount** property (when supported/provided by the provider) aid diagnostics but do not replace eventId in an idempotency store.

**Backoff** prevents tight, continuous error loops. For instance, delays of 1s, 5s, 30s, then 2 minutes; actual counts depend on SLAs and broker policy. If a message repeatedly fails, the broker can route it to a **dead-letter queue (DLQ)** upon reaching a threshold; configuration and target names differ between Classic and Artemis.

**A DLQ is not a trash bin for failing data.** Monitor it, classify causes, retain enough metadata for tracing, decide whether to fix data/consumers and replay, and maintain safeguards against infinite replay. During replay, preserve the original event's eventId so deduplication remains effective.

**Expiry differs from DLQ:** messages expiring because their useful lifetime passed can go to an **expiry address/queue** depending on configuration. A message whose TTL expired may never have been read by a consumer or thrown an exception.

### Logical State Flow of a Message

| Observed State | Meaning | Next Step |
| --- | --- | --- |
| CREATED | Producer constructed the message object | SEND |
| ACCEPTED / ENQUEUED | Broker ingested and routed to queue/subscription | AVAILABLE |
| AVAILABLE | Waiting for an eligible consumer | DISPATCHED |
| DISPATCHED / IN-FLIGHT | Sent to consumer, awaiting final ack | ACKED or REDELIVERED |
| ACKED | JMS commit/ack completed | Logically complete on that queue/subscription |
| REDELIVERED | Delivered again after error or rollback | Reprocess with idempotency |
| DEAD-LETTERED | Moved to DLQ per policy | Investigate, fix, and replay if needed |
| EXPIRED | Exceeded validity lifetime | Handle expiry per policy |

This is a **mental model** for learning and operations, not a mandatory set of state names emitted identically by both Classic and Artemis.

## 8. Java JMS Hands-On with ActiveMQ Artemis

The following example uses the **Jakarta Messaging API** and a compatible Artemis JMS client. Core JMS classes are conceptually portable; creating the connection factory is provider-specific.

**Prerequisites before running:**

- An Artemis broker listening at **tcp://localhost:61616**, with valid user/password and the **orders.in** queue destination. If the broker disables auto-creation of addresses/queues, an admin must pre-declare the queue with routing type **ANYCAST**.
- A Java project with compatible **jakarta.jms-api** and **artemis-jakarta-client** dependencies matching the broker. Pick versions from the BOM/docs of your running Artemis release; do not mix **jakarta.jms** and **javax.jms** packages in the same code.
- Set **BROKER_USER** and **BROKER_PASSWORD** environment variables; optionally set **BROKER_URL** to override the local address. Production needs TLS and a secret manager.

### 8.1. Producer Sending OrderPlaced in a JMS Transaction

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.Objects;
import java.util.UUID;

public class OrderProducer {
    public static void main(String[] args) {
        String brokerUrl = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://localhost:61616");
        String user = Objects.requireNonNull(
                System.getenv("BROKER_USER"), "Missing BROKER_USER");
        String password = Objects.requireNonNull(
                System.getenv("BROKER_PASSWORD"), "Missing BROKER_PASSWORD");

        String eventId = UUID.randomUUID().toString();
        String payload = "{"
                + "\"eventId\":\"" + eventId + "\","
                + "\"eventType\":\"OrderPlaced\","
                + "\"schemaVersion\":1,"
                + "\"orderId\":\"ORD-2401\""
                + "}";

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue queue = context.createQueue("orders.in");
            TextMessage message = context.createTextMessage(payload);
            message.setStringProperty("eventId", eventId);
            message.setStringProperty("eventType", "OrderPlaced");
            message.setIntProperty("schemaVersion", 1);
            message.setJMSCorrelationID("order:ORD-2401");

            JMSProducer producer = context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .setTimeToLive(0); // 0 = no expiration per JMS TTL

            producer.send(queue, message);
            context.commit(); // send is committed in the JMS session

            System.out.println("Sent eventId=" + eventId
                    + ", JMSMessageID=" + message.getJMSMessageID());
        }
    }
}
~~~

**Note:** the producer generates a new eventId on each run of the demo program. In production, when retrying **the same event**, retrieve the stored eventId rather than generating a fresh UUID on every attempt. This transaction protects the send within JMS scope; it does not replace a transactional outbox if the order is stored in a separate database.

### 8.2. Consumer Processing, Committing, or Rolling Back

~~~java
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.Objects;

public class OrderConsumer {
    public static void main(String[] args) throws Exception {
        String brokerUrl = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://localhost:61616");
        String user = Objects.requireNonNull(
                System.getenv("BROKER_USER"), "Missing BROKER_USER");
        String password = Objects.requireNonNull(
                System.getenv("BROKER_PASSWORD"), "Missing BROKER_PASSWORD");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue queue = context.createQueue("orders.in");
            JMSConsumer consumer = context.createConsumer(queue);

            while (!Thread.currentThread().isInterrupted()) {
                Message message = consumer.receive(1000);
                if (message == null) {
                    continue;
                }

                try {
                    if (!(message instanceof TextMessage)) {
                        throw new IllegalArgumentException("Expected TextMessage");
                    }
                    String eventId = message.getStringProperty("eventId");
                    if (eventId == null || eventId.isBlank()) {
                        throw new IllegalArgumentException("Missing eventId");
                    }

                    TextMessage text = (TextMessage) message;
                    processForDemo(eventId, text.getText());

                    context.commit(); // acknowledge only after processing succeeds
                    System.out.println("Committed eventId=" + eventId);
                } catch (Exception processingError) {
                    context.rollback(); // message can be redelivered
                    System.err.println("Rolled back: "
                            + processingError.getMessage());
                }
            }
        }
    }

    private static void processForDemo(String eventId, String json) {
        if (!json.contains("\"orderId\"")) {
            throw new IllegalArgumentException("Missing orderId in payload");
        }
        System.out.println("Processing eventId=" + eventId + ": " + json);
        // In production: DB transaction + idempotency, see section 9.
    }
}
~~~

This is a **transport and commit/rollback demo**. The **processForDemo** function only prints to the console, without writing to a database or deduplicating; never use it as-is for stock reservation or payment. To test redelivery, you can make this method throw a temporary exception, while enabling delay/retry limits on the broker to avoid a tight error loop.

If using **ActiveMQ Classic**, keep the JMS logic while switching to the **connection factory/client artifact matching your Classic version**. Older Classic versions commonly use **javax.jms**; newer lines and Artemis have different client artifacts. Check the API package and broker version before copying code rather than assuming one dependency runs on every ActiveMQ line.

### 8.3. Without JMS Transactions: CLIENT_ACKNOWLEDGE

In non-transacted mode, the application can acknowledge explicitly:

~~~java
try (JMSContext context = factory.createContext(
        user, password, JMSContext.CLIENT_ACKNOWLEDGE)) {
    Queue queue = context.createQueue("orders.in");
    Message message = context.createConsumer(queue).receive(5000);

    if (message != null) {
        // Validate + process business logic successfully first
        handleSuccessfully(message);
        message.acknowledge();
    }
}
~~~

This snippet uses **factory**, **user**, **password**, and the application-provided **handleSuccessfully** method. Remember: **message.acknowledge()** in CLIENT_ACKNOWLEDGE can acknowledge all messages consumed in the same session. If clear per-message boundaries are required, use a dedicated session for controlled processing or a JMS transaction. With auto-acking listeners, never trigger fire-and-forget async work and return early.

## 9. Making Side Effects Truly Idempotent

Suppose Inventory decrements stock in the DB, then loses connection before JMS commit. When the message is redelivered, the consumer must recognize that **eventId has already completed** and skip the side effect, while still committing JMS so the broker retires the message.

A common approach is recording eventId per business consumer in the **same database transaction** as the stock update:

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

PostgreSQL pseudocode:

~~~text
BEGIN DATABASE TRANSACTION

  inserted = INSERT INTO processed_messages(consumer_name, event_id)
             VALUES ('inventory-reserver', :eventId)
             ON CONFLICT DO NOTHING

  IF inserted == 1:
      validate order and available inventory
      update inventory reservation / stock
  ELSE:
      event already processed -> skip side effect

COMMIT DATABASE TRANSACTION

COMMIT JMS SESSION
~~~

Both writing **processed_messages** and updating inventory must sit inside the **same database transaction**. If the database rolls back, both roll back; the unacknowledged JMS message can be retried. If the database commits yet JMS commit fails, redelivery hits the duplicate record and will not deduct stock again. Scope the identifier by **consumer_name** because a single event can be handled independently by multiple consumer types.

Note for operations calling external services such as charging cards, sending emails, or calling HTTP APIs: a local DB transaction **does not automatically make external effects idempotent**. Use an **idempotency key** on the target service, an outbox for the outgoing call, or a workflow capable of reconciliation/compensation.

**Never rely solely on in-memory RAM for deduplication.** Consumer restarts, autoscaling, or node moves lose that state; multiple replicas cannot share it accurately either.

## 10. Operations: Knowing Where a Message Is Stuck

To determine which stage a message reached, trace the same **eventId** across producer, broker, and consumer:

| Signal | Question to Answer |
| --- | --- |
| Producer send/commit failures and latency | Is the broker accepting messages reliably? |
| Queue depth / message count | How many messages are waiting to be processed? |
| Oldest-message age | How long has the oldest job been waiting? |
| Delivering/in-flight count | How many messages are sitting at consumers unacknowledged? |
| Consumer count / processing rate | Are consumers healthy and sufficiently provisioned? |
| Redelivery count, rollback rate | Are consumers repeatedly failing on the same payload? |
| DLQ/expiry count and age | Are messages failing permanently or expiring? |
| Memory/paging, disk journal, connection health | Is the broker hitting resource bottlenecks, disk exhaustion, or disconnects? |
| End-to-end processing latency | How long from occurredAt until business processing finishes? |

Several core operational principles:

- **Security:** TLS for appropriate connections, broker authentication, destination-level send/consume/manage authorization, no hardcoded passwords, secret rotation, and restricted admin/JMX/console access.
- **Load limits:** tune prefetch/consumer window, concurrency, producer flow control, address/queue limits, and paging based on measurements. Slow consumers must not fill disks indefinitely.
- **Durability and HA:** choose suitable persistence, monitor journal/disk, understand failover topology, test restarts/failover with in-flight messages; ensure backup/restore stay consistent with broker and subscription data.
- **Owned DLQ:** restrict payload viewing permissions, configure alerts, establish an investigation process, set retention limits, and enable controlled replay.
- **Correlated observability:** logs should include **eventId**, **JMSMessageID**, **orderId** (if data policy permits), queue/subscription name, delivery count, and DB/JMS commit outcome; avoid logging credentials or payloads with sensitive personal data.
- **Optimize for SLOs:** high throughput does not mean low latency; track backlog age, success rate, and true end-to-end processing time.

### Procedure for Investigating a “Missing” Message

1. Search **eventId** in the outbox or producer logs: was the event created, sent, and committed?
2. Check destination/routing: queue or topic, ANYCAST/MULTICAST, did the subscription exist at publish time?
3. Inspect queue depth, delivering/in-flight, consumer count, expiry, and DLQ; verify whether TTL expired.
4. Search consumer logs by eventId: how far did validation, DB commit, and JMS ack/commit get?
5. If DB processing already happened while the message reappeared, check **processed_messages** before replaying.
6. If replay is needed, fix the root cause, select an explicit subset of messages, preserve the original event, and monitor results afterward.

## 11. Hands-On Lab: Verifying Each Breakpoint

Use an isolated test environment with an Artemis broker, the **orders.in** queue, and the producer and consumer from section 8. Enable eventId logging and watch queue depth, in-flight, and DLQ.

| Experiment | How to Execute | Expected Result |
| --- | --- | --- |
| Normal flow | Run consumer, send a valid message | Consumer processes, JMS commits; message no longer waits on queue |
| Consumer offline | Stop consumer, then send to a queue with proper persistence | Message waits; delivered once consumer restarts |
| Error before processing | Intentionally throw before DB commit and roll back JMS | Message is redelivered per policy |
| Error after DB commit | In a version with DB/idempotency, simulate disconnect before JMS commit | Message may redeliver, without repeating side effects |
| Poison message | Send invalid schema payload, configure retry limit + DLQ | After allowed attempts, message moves to DLQ for investigation |
| Short TTL | Send a short-TTL message while no consumer is running | Message can expire and be handled per expiry policy |
| Multiple consumers | Run two consumers reading the same queue | Each message goes to one consumer at a time; distribution need not be strictly even |
| Two subscriptions | Publish to a topic with two registered durable subscriptions | Each subscription receives and acknowledges independently |

When testing **disconnect after DB commit**, never use the console-only demo from section 8 to claim exactly-once behavior: add the DB transaction + dedup table from section 9 and verify the actual number of stock mutations.

## 12. Remembering a Message's Path

A business message crosses reliability boundaries:

**Event creation → JMS send → Broker ingestion/storage → Route to queue/subscription → Dispatch → Consumer processing and business commit → JMS ack/commit → Complete.**

Every boundary can fail. The producer needs a stable event identifier and retry strategy. The broker needs purpose-fit persistence/routing and resource limits. The consumer must validate payloads, durably commit side effects, and deduplicate. Redelivery and DLQs enable controlled recovery when processing strays off the happy path.

Across both **ActiveMQ Classic** and **Artemis**, JMS offers a common language for sending, receiving, and acknowledging messages; however, routing, subscriptions, redelivery/DLQ configuration, storage, and operations must be verified on the **exact product and version** you deploy.
