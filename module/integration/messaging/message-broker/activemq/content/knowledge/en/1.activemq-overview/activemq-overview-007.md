# When to Use ActiveMQ; When to Consider HTTP, RabbitMQ, or Kafka

> **Chapter:** ActiveMQ Overview  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ — asynchronous communication with Apache ActiveMQ Classic and Artemis, queues, topics, routing, JMS; building Java producers/consumers and operating reliable brokers.

## 1. Objectives and Questions to Answer

After this lesson, you will be able to:

1. Distinguish synchronous HTTP calls from asynchronous messaging, understanding their impact on latency, failures, and consistency.
2. Choose ActiveMQ, RabbitMQ, or Kafka based on **required system behavior**: work queues, routing, event distribution, retaining history for replay, or JMS integration.
3. Know when ActiveMQ Classic fits and when to evaluate ActiveMQ Artemis.
4. Design Java producer/consumer flows with persistence, acknowledgment, transactions, retry/redelivery, dead-letter queues (DLQ), and duplicate handling.
5. Identify real-world operational requirements: security, redundancy, monitoring, load limits, and failure recovery.

No single broker is best for every situation. The deciding question is: **does the caller need an immediate result, need to hand off work for later execution, or need to record an event stream so multiple systems can read at their own pace?**

## 2. Three Communication Styles Often Confused

### 2.1. HTTP: Request and Response

Example: an app calls **POST /orders**, the API validates data, saves the order, and returns the order ID.

~~~text
Browser --HTTP POST--> Order API --returns HTTP 201 + orderId--> Browser
~~~

HTTP is usually the first choice when the caller needs the **business result immediately in that call**: login, price check, reading a profile, confirming an order was recorded. HTTP does not imply slow or strictly synchronous processing: an API can return **202 Accepted** and run work in the background; HTTP also supports streaming and callback patterns. The distinction here is the **communication contract**: whether the caller depends on an immediate answer from the callee.

In a synchronous call chain A → B → C, if C fails, both A's response time and availability can suffer. Timeouts and retries must be carefully designed because the caller may not know whether the previous request already executed.

### 2.2. Message Queue: Hand Off a Job and Process Later

Example: after placing an order, the system must create a shipping label, send an email, and sync inventory without making the customer wait for all of them to finish.

~~~text
Order API --writes message--> Broker queue --dispatches to consumer--> Shipping worker
                  |                                    |
            durable ingestion                   process + acknowledge (ack)
~~~

Producers and consumers are decoupled in **operating time**: if a consumer pauses temporarily, the broker can hold waiting messages depending on persistence mode, capacity, TTL, and configuration. This is the class of problems ActiveMQ and RabbitMQ handle well. Enqueuing a message **does not automatically guarantee** the job completes exactly once.

### 2.3. Event Stream: Retain an Event Log for Multiple Reader Groups

Example: every order state change must be read independently by analytics, fraud detection, search, and a data warehouse; a new team needs to replay events from several days ago.

~~~text
Order Service --> order-events (log retained per retention policy)
                          |--> Consumer group: Analytics
                          |--> Consumer group: Fraud
                          |--> Consumer group: Search
                       each group tracks its own read progress
~~~

Kafka is built around a **partitioned log, policy-based retention, and offset-based replay**. ActiveMQ topics can also deliver an event to many subscribers, yet **a JMS topic is not by default a historical store allowing arbitrary rewind**. Durable subscriptions hold matching messages while subscribers are temporarily offline per contract and configuration; they are not equivalent to Kafka's offset-based replay.

## 3. What Is ActiveMQ, and How Does Classic Differ from Artemis?

**Apache ActiveMQ** is an open-source message broker ecosystem. Two branches must be distinguished when making decisions:

| Criterion | ActiveMQ Classic | ActiveMQ Artemis |
|---|---|---|
| Positioning | Long-standing broker, common in existing JMS systems | Next-generation broker with its own storage, routing, and HA architecture |
| Java integration | JMS and existing apps using Classic clients/protocols | JMS plus clients/protocols supported by Artemis |
| Key model | Queues, topics, selectors, durable subscriptions, durable storage, and redelivery | Addresses, queues, **anycast**, and **multicast**; can present as JMS queues/topics |
| When to prioritize evaluating | Stable running apps relying on specific Classic compatibility | New projects or upgrades evaluating performance, HA, scalability, and operations |
| Migration notes | Tied to Classic version/client, OpenWire, broker config, and existing app behavior | Never treat swapping brokers as a pure config swap; test protocols, JMS API, durability, transactions, and routing |

**JMS (Java Message Service)** is the standard API for Java applications to send and receive messages. JMS is not the name of a network wire protocol. For example, whether an app uses **jakarta.jms** or **javax.jms** depends on the API version and client library selected; never mix both package families in the same code without verified support. Wire protocols like OpenWire, AMQP, MQTT, STOMP, or Core depend on the broker line, version, and acceptor/client configuration. **AMQP 1.0 is not the same as AMQP 0-9-1**, so noting “both support AMQP” is insufficient to conclude two clients are interchangeable.

In Artemis, an **address** can route to queues in two primary modes:

- **Anycast:** a message goes to one matching queue; multiple consumers on that queue compete for work.
- **Multicast:** a message can be copied to matching subscription queues so multiple consumer groups each get their own copy.

Address/queue configuration, JMS queues/topics, and routing rules must align. When an application needs one group to process each job, use a queue; when multiple independent groups all need notification, use a topic/durable subscription or an appropriate multicast configuration.

## 4. Comparison Table for Technology Selection

| Design Question | HTTP | ActiveMQ (Classic/Artemis) | RabbitMQ | Kafka |
|---|---|---|---|---|
| Primary interaction | Request/response between services | Work queues and pub/sub via broker, especially in Java/JMS systems | Flexible queuing and message routing via exchanges/bindings | Distributed event log, partitioned topics, and consumer groups |
| Must consumer be up when producer sends? | For synchronous reply: usually yes | No, if the broker accepts and stores messages per configuration | No, if the queue exists and messages are persisted properly | No; records stay per configured retention |
| Fan-out to multiple groups | Caller must call multiple targets or use an intermediary | Topic/subscriptions or multi-queue routing | Fanout/topic/direct exchanges and bindings | Multiple independent consumer groups |
| Multi-day history replay | Requires a separate store | Not a default property of JMS queues/topics | Traditional queues remove after ack; RabbitMQ Streams is an exception to evaluate separately | Core design goal: offset replay within retention |
| Prominent API/protocol | HTTP/REST/gRPC over HTTP/2, etc. | JMS for Java; wire protocol depends on broker | AMQP 0-9-1 ecosystem and exchange model; other protocols vary by version | Kafka client protocol and event streaming ecosystem |
| Ordering caveat | Individual call order does not yield global order | Dispatch, priority, redelivery, and multiple consumers can alter processing order | Multiple consumers, retries, and requeues affect observed order | Record order **within each partition**, no total order across an entire topic |
| Operational concepts needed | Timeouts, retries, rate limits, circuit breakers | Ack/transactions, DLQ, store, paging/flow control, HA | Publisher confirms, consumer acks, prefetch, DLX, queue types | Partitions, replication, offsets, consumer lag, retention |
| Typical strengths | Simple, immediate reply, broad client support | JMS, durable background jobs, producer/consumer decoupling | Exchange/binding routing, polyglot work queues | Replay, stream processing, multi-group history reading |
| Costs to weigh | Direct availability coupling to callee | Needs broker and message lifecycle management | Needs broker and routing/queue management | Needs partition, retention, consumer group, and cluster design |

**Do not choose based on slogans like “Kafka is fastest” or “queues guarantee exactly once”.** Latency, throughput, and cost depend on message size, persistence, replication, batching, consumer count, hardware, topology, and measurement methodology. Always load-test with realistic data.

### Initial Decision Flowchart

~~~mermaid
flowchart TD
    A["Communication need?"] --> B{"Does caller need business result immediately?"}
    B -->|Yes| H["HTTP API / RPC"]
    B -->|No| C{"Need history retention and offset replay?"}
    C -->|Yes| K["Evaluate Kafka"]
    C -->|No| D{"Using JMS or Java/JMS contracts?"}
    D -->|Yes| M["Evaluate ActiveMQ Classic or Artemis"]
    D -->|No| E{"Need flexible exchange/binding routing?"}
    E -->|Yes| R["Evaluate RabbitMQ"]
    E -->|No| F["Compare ActiveMQ and RabbitMQ by ecosystem and operations"]
~~~

The diagram is a **first-pass filter**, not an absolute decision tree. A single system can use HTTP for external APIs, ActiveMQ for background tasks, and Kafka for analytics streams. RabbitMQ also offers streams in specific setups; ActiveMQ also supports rich routing depending on the branch. Verify mandatory requirements before finalizing.

## 5. When Is ActiveMQ a Sensible Choice?

### Case A — Existing Java/JMS Systems

An ERP application already uses **ConnectionFactory**, **Queue**, **MessageListener**, **Session**, and JMS transactions. Many components have already been tested against acknowledgment/redelivery policies. Staying on or modernizing with ActiveMQ typically saves integration effort compared to rewriting all APIs and consumer behavior solely to swap brokers.

**Direction:** evaluate Classic if preserving specific legacy compatibility is essential; evaluate Artemis if upgrading and a migration path has been tested. Never pick just by the name “ActiveMQ”: explicitly specify **Classic vs. Artemis**, version, client, protocol, and durable storage.

### Case B — Retryable Background Tasks

An ordering app saves orders to a database and then needs to generate shipping labels. A **shipping.create** queue lets workers process at their own pace; when workers pause, jobs wait in the broker. Worker pools can scale consumer counts to increase capacity.

Key conditions:

- Producers send **persistent** messages and the broker configures appropriate storage/replication; send confirmations must match the client/broker durability contract.
- Consumers **ack/commit only after successful processing**; on failure, roll back or let redelivery trigger.
- Jobs must be **idempotent** because the same message may be redelivered.
- Enforce attempt caps and a DLQ so permanent errors do not loop forever.

### Case C — Multiple Java Services Must Receive the Same Notification

When an order is placed, both billing and notification need to know. A JMS topic with **properly created and configured durable subscriptions** per group can preserve notifications across temporary offline windows per broker policy. Using only non-durable subscribers risks missing messages published during downtime.

**Check:** does each group need its own copy, or should only one worker in a group process it? Do you need to replay data from weeks ago? If time-based replay is a core requirement, Kafka may fit better.

### Case D — Decoupling Deployment Cadences Across Services

One service emits internal events under a stable schema; consumers can be deployed, paused, and scaled independently. A broker reduces temporal coupling, yet **does not eliminate data coupling**: payload changes require versioning, compatibility rules, and rollout plans.

**Do not push every operation onto a message queue**: checking a current balance or validating permissions before rendering a screen usually needs an immediate clear response; HTTP/RPC and direct queries fit better.

## 6. When Should You Consider Other Technologies?

### Favor HTTP When...

- Callers need errors/values immediately within the same interactive transaction; one request targets a specific callee with few consumers.
- Traffic and complexity are low, inter-service connectivity is stable, and retries/timeouts are well managed.
- Adding a broker would significantly raise operational overhead without solving a real problem.

Example: validating a discount code before checkout. The API needs to know immediately whether the code is valid to display it. A queue returning results seconds later breaks that experience.

### Favor Evaluating RabbitMQ When...

- Polyglot apps use AMQP 0-9-1 and need an **exchange → binding → queue** model with routing keys, fanout, topic, or direct exchanges.
- Work queues need configurable prefetch, consumer acknowledgments, publisher confirms, DLX, and fault-tolerant queue types (e.g., quorum queues).
- The team already has RabbitMQ operational expertise, observability tooling, and matching routing needs.

Example: an image-processing pipeline routing jobs by file type and priority; Python/Go/Java workers consume from queues bound to exchanges. RabbitMQ is often a natural candidate to prototype. ActiveMQ can handle many similar cases too; compare routing complexity, operations, and real client support.

### Favor Evaluating Kafka When...

- You need **long-term event retention**, rewinding to older offsets, rebuilding materialized views, or backfilling new consumers.
- Multiple independent systems must read the same event stream at different speeds.
- Data is keyed (e.g., orderId) and needs ordering **within a partition**; throughput and scaling rely on partition design.
- You need stream processing, CDC, or data-platform ecosystem integrations.

Example: every order status transition enters **orders.events**; fraud reads in real time while reporting replays last week to fix a pipeline. Kafka fits better than a queue whose messages disappear once acknowledged.

Kafka **does not replace every work queue**. Consumer groups distribute work across instances, yet per-message retries, independent backoff delays, and DLQs must be designed around partitions/offsets; do not assume JMS queue mechanics. Likewise, Kafka provides transactions and exactly-once semantics within supported scopes, yet **does not automatically make transactions with external databases exactly-once end-to-end**.

## 7. Architecture Example: Ordering Without Blocking Customers on Background Work

Suppose the requirements are:

- The API persists the order to the database and returns **201 Created** with the orderId.
- Send a shipment-creation request through ActiveMQ to shipping workers.
- If workers stop for 15 minutes, messages accepted by the broker remain queued until workers recover, within persistence, retention, and storage limits.
- Never create two shipments if a consumer restarts right as it finishes processing.

A reliable design uses a **transactional outbox** on the producer side:

~~~mermaid
flowchart LR
    U["Client"] -->|HTTP POST /orders| API["Order API"]
    API -->|Single DB transaction| DB[("orders + outbox")]
    DB -->|Read committed outbox rows| Relay["Outbox relay"]
    Relay -->|JMS persistent message| Q[["ActiveMQ queue: shipping.create"]]
    Q -->|deliver / redeliver| W["Shipping worker"]
    W -->|txn: check eventId + create shipment| S[("Shipping DB")]
    W -->|JMS commit after processing| Q
~~~

**Why use an outbox?** If the API commits the database and crashes before sending the message, shipping work is lost. If it sends first and the database rolls back, workers may process a non-existent order. Writing **orders** and **outbox** in the same DB transaction closes this gap. A relay reads the outbox, sends messages, and marks them published; the relay itself can emit duplicates on crash, so consumers must still be idempotent.

Typical workflow:

1. API starts a DB transaction, inserts the order and an outbox row with a unique **eventId**, commits, and returns 201.
2. Relay sends a persistent message carrying eventId, orderId, and schema version, checks send confirmation, and updates outbox status on completion.
3. Broker dispatches to a shipping worker. The worker processes **eventId** inside a database transaction: if already processed, skip; otherwise write the business change and record processed state.
4. Worker commits JMS after the business transaction succeeds. If it dies after DB commit but before JMS commit, the broker can redeliver; checking eventId prevents duplicate shipment creation.
5. Messages hitting transient errors redeliver with backoff. Permanently failing or threshold-exceeded messages move to a DLQ per config with a workflow for inspection, data repair, and controlled replay.

**Explicit limitation:** if the shipping worker calls a carrier's API to generate a label, checking duplicates only in the local DB is insufficient if a prior request reached the carrier and timed out. Pass an idempotency key to the partner API if supported; otherwise reconcile state before retrying.

## 8. Hands-On Java JMS: Transacted Producer and Consumer

The example below uses **Jakarta Messaging (jakarta.jms)** and a **ConnectionFactory** configured by the application with a client compatible with your running ActiveMQ Classic/Artemis version. Do not assume class names or URLs from one broker apply to the other.

The target is the **shipping.create** queue. The code processes one message per call to keep transactions clear; production apps usually run a consumer loop or listener with graceful shutdown.

~~~java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import java.util.UUID;

public final class ShippingMessaging {
    private static final String QUEUE_NAME = "shipping.create";

    private ShippingMessaging() {}

    // Illustrates JMS send only. If the order is already written to a DB,
    // use a transactional outbox to coordinate DB -> JMS.
    public static String publish(ConnectionFactory factory, String orderId) {
        String eventId = UUID.randomUUID().toString();

        try (JMSContext context =
                     factory.createContext(JMSContext.SESSION_TRANSACTED)) {
            Queue queue = context.createQueue(QUEUE_NAME);

            TextMessage message = context.createTextMessage(orderId);
            message.setStringProperty("eventId", eventId);
            message.setStringProperty("schemaVersion", "1");

            context.createProducer()
                   .setDeliveryMode(DeliveryMode.PERSISTENT)
                   .send(queue, message);

            context.commit(); // Commit producer-side JMS transaction
            return eventId;
        }
    }

    // OrderHandler must ensure eventId executes at most once in business terms;
    // persist eventId and business changes within the same DB txn.
    @FunctionalInterface
    public interface OrderHandler {
        void handle(String eventId, String orderId) throws Exception;
    }

    // Returns false if no message arrives within the wait timeout.
    public static boolean consumeOnce(ConnectionFactory factory,
                                      OrderHandler handler) {
        try (JMSContext context =
                     factory.createContext(JMSContext.SESSION_TRANSACTED)) {
            JMSConsumer consumer =
                    context.createConsumer(context.createQueue(QUEUE_NAME));

            Message message = consumer.receive(3000);
            if (message == null) {
                return false;
            }

            try {
                String eventId = message.getStringProperty("eventId");
                String orderId = message.getBody(String.class);

                handler.handle(eventId, orderId); // Finish DB txn first
                context.commit();                 // Then acknowledge JMS
                return true;
            } catch (Exception failure) {
                context.rollback(); // Allow redelivery per broker policy
                throw new IllegalStateException(
                        "Failed to process shipping event", failure);
            }
        }
    }
}
~~~

### What Happens in the Code?

- **PERSISTENT** requests durable delivery under JMS, though actual fault tolerance depends on store setup, write sync, replication, broker, and confirmation mechanisms.
- **SESSION_TRANSACTED** places JMS operations in a session transaction; consumer **commit** acknowledges the message after processing, while **rollback** makes the message eligible for redelivery.
- **A JMS transaction is not a DB transaction.** The two commits belong to independent systems, so outbox and idempotency remain necessary to cover failures between them.
- Messages can be redelivered on disconnects, client timeouts, or consumer crashes. **eventId** is an application-managed key, not synonymous with JMSMessageID; deduplication should rely on a stably persisted business/event identifier.
- If using **CLIENT_ACKNOWLEDGE** instead of a transacted session, remember that a single acknowledge call in JMS can acknowledge **every message received in that same session** up to that point. Never assume acknowledge applies only to one individual message.
- The snippet handles errors by rolling back and throwing so the caller knows the attempt failed. Bounded retries, attempt caps, and DLQ routing come from **product-specific broker/client configuration**, not automatically in every installation.

**Compatibility:** The example compiles against the **jakarta.jms** API and a matching Jakarta provider. Legacy projects using **javax.jms** need clients/APIs from that family; do not just swap imports and assume behavior and wire protocols match. Before deploying, check broker version, client artifact, acceptor/protocol, and destination permissions.

## 9. Acknowledgment, Redelivery, DLQ, and Transactions: Understanding Guarantees

| Scenario | Risk | Recommended Design |
|---|---|---|
| Producer sends non-persistent message, broker dies | Messages may be lost | Choose persistent and verify store/HA for required RPO |
| Consumer acks before DB commit | DB fails while message disappears from queue | Finish business processing before ack/JMS commit |
| DB commits, consumer dies before JMS ack | Message redelivered, risking duplicate side effects | Record eventId dedup inside business transaction; use external idempotency keys when needed |
| Message always errors (poison message) | Infinite retry loop, rising backlog | Delay/backoff, redelivery cap, DLQ, alerts, and re-drive process |
| Very slow consumer | Queue swells, filling disk/memory or starving other flows | Monitor queue depth/age, flow control, prefetch/credits, scale workers, rate-limit producers |
| Multiple consumers on one queue | Completion order differs from send order | Design independent tasks, lock per aggregate, or choose suitable partitioning/ordering |
| Topic subscriber offline | Can miss messages | Properly configure durable subscriptions or pick an event log if arbitrary replay is needed |

**At-most-once, at-least-once, and exactly-once** must be scoped precisely. Early acking risks losing work (near at-most-once). Processing before ack with redelivery yields **at-least-once**: duplicates can arrive. Achieving single business execution requires combining idempotency, unique constraints, data transactions, and reconciling external side effects. Never promise “exactly-once end-to-end” simply from toggling a broker option.

**Delivery count** and the redelivered flag (e.g., `JMSXDeliveryCount` when supported) help with logging and failure analysis. Redelivery limits, delays, and DLQs are deployment policies: Classic and Artemis have **different mechanisms, configuration scopes, and defaults**; consult docs for your exact broker line and version.

**Processing order** is also not identical to enqueue order. Multiple consumers, priorities, redelivery, delayed delivery, transaction rollbacks, and dispatch rules can alter business outcome order. If all changes to an order must run sequentially, enforce per-**orderId** serialization or suitable partitioning/consumer design; never rely solely on a “FIFO” label.

## 10. System Assessment Before Committing to ActiveMQ

Use this checklist in design reviews:

1. **Interaction:** Does the caller need an immediate reply? If yes, which parts belong on HTTP and which can move to background processing?
2. **Distribution:** Single worker, competing worker pool, or multiple groups needing copies? Which queue, topic, and durable subscriptions fit?
3. **History:** Should messages remain only until processed, or must consumers rewind days back? If offset replay is needed, evaluate Kafka.
4. **Integration:** Are there existing JMS contracts, Spring JMS, Classic/Artemis clients, OpenWire, or specific AMQP needs? Verify **protocol versions** and compatibility rather than protocol names alone.
5. **Reliability:** Are target RPO/RTO, persistent store, HA, replication, DLQ, timeouts, retries, dedup, and DB coordination defined?
6. **Throughput:** What are payload sizes, peak rates, max queue backlog, message age, processing times, consumer counts, and hardware limits?
7. **Operations and security:** Are broker ops ownership, authorization, TLS, credential management, backups, alerting, and DLQ handling in place?

### Metrics to Watch

- **Queue depth** and **oldest message age**: far more informative than raw message count alone.
- **Enqueue/dequeue rates**, consumer count, error rates, redeliveries, and DLQ inflow.
- **Disk/journal usage**, paging/flow control, connections, heap/GC, and publish/consume latency.
- **Consumer lag/offset** when using Kafka; technology-appropriate metrics for each component.
- **Broker availability**, failover duration, and application-side timeout rates.

Do not conflate queue depth (ActiveMQ/RabbitMQ) with consumer lag (Kafka) under one definition; they reflect different storage and consumption models.

### Security and Deployment

A broker is data infrastructure—never expose management or messaging ports publicly on the Internet. At minimum, enforce producer/consumer authentication, per-queue/topic/address authorization, TLS for connections needing protection, per-application credentials, least privilege, and access/error logging. For sensitive data, consider payload encryption, minimizing PII in messages, and suitable retention/DLQ rules. Test broker restarts, failovers, and journal/store recovery with synthetic data before production rollout.

## 11. Four Quick-Selection Scenarios

| Scenario | First Choice to Trial | Explanation |
|---|---|---|
| Frontend needs immediate coupon validation and payable total | HTTP | Clear synchronous response requirement |
| Java app using JMS needs durable queues for emails/shipments | ActiveMQ Classic or Artemis | Matches JMS queue model, transactions, and redelivery |
| Polyglot system needs exchanges with multiple routing keys and specialized workers | RabbitMQ | Exchanges/bindings and AMQP 0-9-1 ecosystem are common strengths |
| Data platform needs multiple consumer groups replaying events from 7–30 days ago | Kafka | Log retention, partitions, and offset replay are core requirements |

**Combined scenario:** an HTTP endpoint writes orders and an outbox; ActiveMQ handles shipping/email; Kafka feeds analytics and data rebuilding. Mixing technologies works fine as long as operational cost and data paths stay controlled—never add multiple brokers just to follow trends.

## 12. Thought Exercise and Failure Testing

Suppose a **shipping.create** message has eventId **evt-123** and orderId **o-987**. A consumer receives it, saves the shipment request to the DB, and loses connection before JMS commit.

**Question 1:** When the broker redelivers the message, what must the system do?  
**Hint:** The processing transaction checks whether **evt-123** already appears in `processed_events`. If present, do not create another shipment; still finish the JMS commit so the message leaves the queue. A unique constraint on eventId prevents two concurrent workers from creating duplicate results.

**Question 2:** If the message carries a non-existent orderId due to bad data, how should it be handled?  
**Hint:** Distinguish transient errors (brief DB disconnect) from permanent errors (invalid schema or bad ID). Configure finite redelivery and a DLQ, record the cause, and alert. Replay only after identifying and fixing the root cause.

**Question 3:** What minimal tests should run before production launch?  
**Hint:** Send persistent messages and restart the broker; stop consumers mid-run; kill a consumer after DB commit and before JMS commit; inject a poison message to confirm DLQ routing; build a backlog and measure drain speed; test failover; test an unauthorized user attempting publish/consume. Compare results against RPO/RTO targets and actual business side-effect counts.

**Question 4:** If a new analytics team needs all events from last month, is a JMS topic sufficient?  
**Hint:** Never assume a topic is a log retaining all historical messages. Verify whether subscriptions/retention already existed beforehand; if historical offset replay is mandatory, evaluate Kafka or an explicitly designed event store.

## 13. Design-Oriented Conclusion

Use **HTTP** when the contract requires an immediate reply. Choose **ActiveMQ Classic/Artemis** when the primary problem is durable asynchronous processing, Java producers/consumers, and **JMS** integration; distinguish the two brokers before picking clients, protocols, and operational policies. Consider **RabbitMQ** when exchange/binding routing and the AMQP 0-9-1 ecosystem fit better. Consider **Kafka** when you need an event log, multiple independent consumer groups, and offset replay.

Regardless of technology choice, a reliable design must answer: **if the producer, broker, or consumer dies at any point, where is the data, who retries, can messages duplicate, and how do we verify work completed?**
