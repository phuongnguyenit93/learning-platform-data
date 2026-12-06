# What ActiveMQ Is and the Role of a Broker in Application Integration

> **Chapter:** ActiveMQ Overview  
> **Scope:** Apache ActiveMQ Classic and Apache ActiveMQ Artemis, asynchronous communication, queue/topic, routing, and JMS in Java applications.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain ActiveMQ, *message broker*, producer, consumer, destination, and why a broker is needed when integrating multiple applications.
- Distinguish a **queue (point-to-point)** from a **topic (publish/subscribe)**; read the routing flow of a message.
- Recognize the differences between **ActiveMQ Classic** and **ActiveMQ Artemis**, especially the destination and address models.
- Write a simple Java program to send and receive messages via **JMS**.
- Analyze the impact of persistence, acknowledgment, transactions, redelivery, dead-letter queues (DLQ), security, and monitoring on system reliability.
- Choose when to use a broker and recognize the limits of asynchronous communication.

## 2. The Integration Problem: Why Do We Need a Message Broker?

Suppose an e-commerce system has **Order**, **Inventory**, **Payment**, and **Notification** services. When an order is created, Order needs to notify the other services. If Order calls HTTP directly to each service, the source code must know the addresses of multiple recipients, must handle timeouts/network errors for each recipient, and can slow down when one service is overloaded.

With a broker, Order sends a **message** representing the event, such as `OrderCreated`, to ActiveMQ. Interested services receive and process it at their own pace. The broker sits in the middle, receiving, storing according to configuration, routing, and delivering messages.

```mermaid
flowchart LR
    O["Order Service<br/>Producer"] -->|"OrderCreated"| B[("ActiveMQ broker")]
    B --> Q["Queue: inventory.jobs"]
    Q --> I1["Inventory Worker 1"]
    Q --> I2["Inventory Worker 2"]
    B --> T["Topic: order.events"]
    T --> N["Notification Subscriber"]
    T --> A["Analytics Subscriber"]
```

The diagram illustrates **two independent usage patterns**: a queue distributes work to a group of workers, while a topic broadcasts events to multiple interested groups. An application can actively send to both destinations; the broker does not automatically replicate a message from a queue to a topic without appropriate routing configuration.

### 2.1 What Work Does a Broker Perform?

| Role | Meaning in the System |
|---|---|
| Ingestion | Producers send messages over a protocol supported by the broker; the broker authenticates and checks send permissions. |
| Routing | Moves messages to a queue/topic or queues bound to an address according to the routing type. |
| Load buffering | Holds messages when consumers are not yet ready, absorbing differences between send rate and processing rate. |
| Durable storage | Can persist messages so they survive a broker failure, depending on delivery mode and storage configuration. |
| Distribution | Delivers messages to consumers, managing subscriptions, acknowledgments, and redelivery when needed. |
| Operational control | Enforces access policies, resource limits, TTL, retries, DLQs, and provides monitoring metrics. |

**Asynchronous** means the producer usually does not need to wait for the consumer to finish business processing before continuing. However, the producer may still have to wait for a connection, a broker send confirmation, or buffer space to become available. A broker helps **reduce temporal coupling (operating-time dependency)**, but does not automatically eliminate **data contract coupling**: both sides must still agree on schema, event semantics, and how versions evolve.

### 2.2 Compared to Direct HTTP Calls

| Criterion | Direct Synchronous HTTP | Message Broker |
|---|---|---|
| Immediate result | Suitable when a response is needed within the same request. | Usually suitable for background processing and events; obtaining a reply requires designing a separate flow. |
| When the recipient is paused | The caller easily times out or must retry. | Messages can wait in a queue/subscription if the retention policy allows. |
| Load throttling | Must build custom queues/request limits. | A queue can absorb traffic spikes, though backlog and capacity still have limits. |
| Multiple interested parties | The caller usually knows the endpoints. | A topic lets multiple subscribers receive the same event. |
| Complexity | Flow is easy to trace within request/response. | Requires managing duplicate messages, ordering, retries, latency, and distributed flow observability. |

**Pragmatic rule:** use HTTP/gRPC for requests needing an immediate response; consider a broker for background jobs, loose coupling between services, and events with multiple consumers. Both models often coexist.

## 3. What Is Apache ActiveMQ? How Does Classic Differ from Artemis?

**Apache ActiveMQ** is an open-source message broker ecosystem under Apache that provides mechanisms for exchanging messages between applications. Two broker lines need to be distinguished:

| Aspect | ActiveMQ Classic | ActiveMQ Artemis |
|---|---|---|
| Product line | Traditional broker with Classic-architecture APIs and configuration. | Broker with its own architecture, designed for modern performance and scalability. |
| Destination concept | **Queue** and **Topic** as the familiar JMS model. | **Address** receives messages; **queues** bind to an address; routing type is usually **ANYCAST** or **MULTICAST**. |
| JMS | Supports Java applications using JMS. | Also supports JMS; requires selecting the right client/API matching the version and namespace. |
| Storage and operations | Commonly uses KahaDB and Classic administration mechanisms. | Uses Artemis's own journal/HA/routing architecture and configuration style. |
| Migration | Existing applications may depend on Classic features, headers, destinations, and configuration. | Cannot assume swapping brokers is a one-to-one drop-in: must verify protocol, destination, persistence, security, redelivery, and HA. |

**Classic and Artemis are two different brokers**, not two names for the same process. For a new project, evaluate protocol requirements, load, administration, compatibility, and organizationally supported versions; for a running system, prioritize verifying existing integration constraints.

### 3.1 Components Along the Message Path

- **Producer:** application that creates and sends messages.
- **Consumer:** application that receives and processes messages.
- **Connection / Session:** client-side objects managing connections and send/receive contexts; in JMS, Session also relates to acknowledgment/transactions.
- **Destination:** logical address where producers send and consumers receive; in JMS usually a Queue or Topic.
- **Broker:** process that ingests, routes, manages subscriptions, stores, and redelivers messages.
- **Persistence store:** disk/journal storage holding messages and metadata according to configuration.
- **DLQ:** destination for messages that cannot be processed after exceeding the redelivery policy.

**Note on Artemis:** an address with routing type **ANYCAST** typically routes a message to a suitable queue to be processed by one consumer in the group; **MULTICAST** delivers copies to the subscription queues bound to the address. How many queues exist and whether they are auto-created or pre-created depends on address-setting and client configuration. Therefore, do not equate every address with a single JMS queue.

## 4. Queue, Topic, and Routing

### 4.1 Queue: Sharing Work Among Consumers

A queue fits tasks where **each successful delivery needs only one consumer to process it**, such as generating PDF invoices, updating inventory, or sending emails from a job queue.

```mermaid
flowchart LR
    P["Producer"] --> Q[("Queue: invoice.generate")]
    Q --> C1["Worker A"]
    Q --> C2["Worker B"]
    Q --> C3["Worker C"]
```

The three workers are *competing consumers*: each message is distributed by the broker to one consumer at a time. If a worker fails before acknowledging success, the same message may be **redelivered** to that worker or another worker. Thus "one consumer processes it" **does not mean business code is guaranteed to run exactly once**.

### 4.2 Topic: Broadcasting Events to Multiple Subscription Groups

A topic fits events that **multiple systems need to know about**, such as `CustomerRegistered` so CRM, Email Service, and Analytics can each update their own state.

```mermaid
flowchart LR
    P["Customer Service"] --> T[("Topic: customer.events")]
    T --> S1["CRM subscription"]
    T --> S2["Email subscription"]
    T --> S3["Analytics subscription"]
```

In JMS, a **non-durable** subscriber usually receives messages only while the subscription is active. A **durable** subscriber can retain matching messages when the client temporarily disconnects, provided the subscription was created properly and the message/broker satisfies retention policies. Durable subscriptions require a stable identity, lifecycle management, and backlog monitoring; they are not enabled by default for every topic consumer.

### 4.3 Choosing by Business Problem

| Problem | Typical Choice | Explanation |
|---|---|---|
| 10,000 images need resizing by 8 workers | Queue | Each image needs one worker to process it; scale workers to share load. |
| When an order is created, Inventory, Email, and BI must all be notified | Topic | Each system needs a copy of the event to process independently. |
| A payment request needs an immediate result on the checkout screen | HTTP/gRPC or a coordinated flow with timeout | A broker does not provide a synchronous HTTP-like response by default. |
| Enqueue a background job while ensuring a customer is not charged twice | Queue + idempotent processing | Retries/redeliveries can cause duplicates if business logic lacks deduplication. |

### 4.4 Data Typically Included in a Message

Example business message:

```json
{
  "eventId": "evt-2026-000123",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "ORD-101",
  "occurredAt": "2026-11-17T07:00:00Z",
  "totalVnd": 125000
}
```

The **body** contains the payload (JSON, text, or bytes), while **headers/properties** control message delivery. In JMS, common fields include `JMSMessageID` (provider-assigned message ID), `JMSCorrelationID` (linking request/reply), `JMSReplyTo`, `JMSExpiration`, `JMSDeliveryMode`, `JMSPriority`, and `JMSRedelivered`. Applications should assign a stable `eventId` when retrying the same event; do not treat `JMSMessageID` as a global business key across multiple publications.

For the event contract, clearly specify data types, schema version, timezone, behavior for missing fields, and backward-compatibility rules. Do not send secrets, tokens, or unnecessary sensitive data in the payload.

## 5. What Role Does JMS Play?

**Java Message Service (JMS)** is a Java API standardizing message operations: creating connections/sessions, producers/consumers, queues/topics, sending, receiving, and acknowledging. **JMS is not the broker itself**: ActiveMQ provides client and server implementations; another broker may also provide its own JMS client.

Common processing flow:

1. Select the client implementation matching the broker and API version.
2. Create a `ConnectionFactory`, open a `Connection`, and create a `Session`.
3. The producer creates a `Message` and sends it to a destination.
4. The broker receives, routes, optionally persists, and distributes it.
5. The consumer receives the message, runs business logic, and acknowledges or rolls back/recovers on error.

**Namespace note:** older JMS applications usually import `javax.jms.*`, while newer Jakarta Messaging uses `jakarta.jms.*`. The two namespaces are not automatically interchangeable; dependencies and source code must match the client you choose. The example below intentionally uses **ActiveMQ Classic 5.x + `javax.jms`-style JMS** for illustration, not a configuration for Artemis.

## 6. Java Hands-On: Producer and Consumer with ActiveMQ Classic

**Prerequisites:** JDK 17, Maven, and a running **ActiveMQ Classic 5.x** broker accepting TCP connections at `tcp://localhost:61616`. You can use a local test broker; in environments with authentication, set the `BROKER_USER` and `BROKER_PASSWORD` environment variables. Address, port, and queue auto-creation policies must follow the actual broker configuration.

Create a Maven project with the structure `src/main/java/demo/ActiveMqIntro.java`.

**Example `pom.xml`:**

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>activemq-intro</artifactId>
    <version>1.0-SNAPSHOT</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>activemq-client</artifactId>
            <version>5.18.3</version>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.3.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

**Example `ActiveMqIntro.java`:**

```java
package demo;

import java.util.UUID;
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class ActiveMqIntro {
    public static void main(String[] args) throws Exception {
        if (args.length != 1 ||
                (!"produce".equals(args[0]) && !"consume".equals(args[0]))) {
            System.err.println("Usage: produce | consume");
            return;
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://localhost:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        ActiveMQConnectionFactory factory = new ActiveMQConnectionFactory(url);

        Connection connection = user == null || user.isBlank()
                ? factory.createConnection()
                : factory.createConnection(user, password);
        try {
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                Queue queue = session.createQueue("orders.created.demo");
                if ("produce".equals(args[0])) {
                    MessageProducer producer = session.createProducer(queue);
                    try {
                        producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                        TextMessage event = session.createTextMessage(
                                "OrderCreated: ORD-101");
                        event.setStringProperty("eventId",
                                UUID.randomUUID().toString());
                        producer.send(event);
                        System.out.println("Sent: " + event.getText());
                    } finally {
                        producer.close();
                    }
                } else {
                    MessageConsumer consumer = session.createConsumer(queue);
                    try {
                        connection.start(); // Start message delivery.
                        Message message = consumer.receive(10_000);
                        if (message == null) {
                            System.out.println("No message in 10 seconds.");
                        } else if (message instanceof TextMessage) {
                            System.out.println("Received: "
                                    + ((TextMessage) message).getText());
                        } else {
                            System.out.println("Received non-text message.");
                        }
                    } finally {
                        consumer.close();
                    }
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

Run sequentially in the directory containing `pom.xml`:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.ActiveMqIntro -Dexec.args=produce
mvn -q compile exec:java -Dexec.mainClass=demo.ActiveMqIntro -Dexec.args=consume
```

**Expected result:** the first command writes a text message to the `orders.created.demo` queue; the second receives and prints `OrderCreated: ORD-101`. Running the consumer again when the queue is empty reports no message received within 10 seconds. If the broker does not allow auto-creating destinations, an administrator must create the queue beforehand.

**Limitation of the demo:** `AUTO_ACKNOWLEDGE` is convenient for learning the API, but if the consumer receives a message and then writes to a database and crashes halfway through, the system may treat the message as completed while the business action was not completed. For business workflows requiring accurate recovery, read the acknowledgment, transaction, and idempotency sections below.

## 7. What Determines Message Delivery Reliability?

### 7.1 Persistence vs. Acknowledgment

- **Persistent delivery:** the producer requests the broker to store messages durably; power-loss resilience also depends on journal/store configuration, write synchronization, and HA. Not every sent message is automatically durable if non-persistent mode is set.
- **Acknowledgment:** the consumer confirms receipt/processing of a message according to API rules. An ACK is a messaging-layer signal; it does not by itself prove an external database transaction has committed.
- **Transaction:** groups sends/receives within a session transaction context; commit confirms them, while rollback can cause messages to be redelivered.

For example, if the broker delivered a message but the worker crashed before ACK, the message may be redelivered. Conversely, if the worker wrote to the database but crashed before ACK, the broker may also redeliver, creating **duplicate processing**. Therefore, reliable system design usually rests on **at-least-once delivery + idempotent consumers**, rather than assuming *exactly-once end-to-end*.

### 7.2 Common Receive and Acknowledgment Modes in JMS

| Mode | Mechanism | When to Use / Notes |
|---|---|---|
| `AUTO_ACKNOWLEDGE` | Session automatically acknowledges per JMS rules when receive/listener completes. | Simple for demos and low-risk work; avoid mistaking ACK for business commit. |
| `CLIENT_ACKNOWLEDGE` | Application calls `message.acknowledge()`. | When you want explicit ACK after processing; **ACK can apply to all delivered messages in the same session**, not just a single message. |
| `DUPS_OK_ACKNOWLEDGE` | Allows lazy acknowledgment, accepting higher chance of duplicate delivery. | Use only when consumers tolerate duplicates and policies permit. |
| Transacted session | Call `session.commit()` on success, `session.rollback()` on failure. | Groups ACKs and sends in the JMS session; external databases are not automatically part of that transaction. |

Sketch of receiving with a transacted session:

```java
Session session = connection.createSession(true, Session.SESSION_TRANSACTED);
MessageConsumer consumer = session.createConsumer(queue);
connection.start();
Message message = consumer.receive(10_000);
if (message != null) {
    try {
        processBusiness(message); // Application-implemented business logic.
        session.commit();        // ACK received message within the JMS transaction.
    } catch (Exception failure) {
        session.rollback();      // Allow the broker to redeliver per policy.
        throw failure;
    }
}
```

The snippet only illustrates the mechanism; in production you must close resources, cap processing attempts, set timeouts, and decide the commit order between the database and JMS. If you need to synchronize events with database writes, study the **transactional outbox**; if the consumer writes data, use a business key/`eventId` to deduplicate. Consider XA/distributed transactions only when truly necessary and when operational cost is understood.

### 7.3 Redelivery, Poison Messages, and DLQ

```mermaid
flowchart TD
    Q[("Queue")] --> C["Consumer processes"]
    C -->|Success + ACK/commit| D["Completed"]
    C -->|Failure + rollback/recover| R{"Retries remaining?"}
    R -->|Yes| Q
    R -->|No| L[("Dead-letter queue")]
    L --> O["Investigate, fix, controlled replay"]
```

**Redelivery** is resending a message that was not successfully processed. Configure attempt limits, wait/backoff intervals, and differentiated error handling:

- **Transient errors:** timeouts to another service, exhausted database connections; retry with limits and backoff.
- **Unprocessable data errors:** invalid schema, non-existent business code; route to DLQ early to avoid blocking the queue.
- **Poison message:** a message that consistently causes the consumer to fail; never allow infinite retries that cause congestion or spike costs.

In **ActiveMQ Classic**, default dead-letter handling typically involves the `ActiveMQ.DLQ` queue and `redeliveryPolicy` / `deadLetterStrategy` settings. In **Artemis**, admins configure `dead-letter-address` and `max-delivery-attempts` in address settings. DLQ names, retry counts, and when messages move to the DLQ **should not be assumed identical** across brokers or environments.

When replaying from a DLQ, record the failure reason, check for duplicates, rate-limit replay, and log replayed events; do not automatically push all unclassified messages back.

### 7.4 Ordering and Duplicate Delivery

A queue generally preserves send order under simple conditions, but **multiple producers, multiple consumers, redelivery, priority, selectors, and prefetch** can change the order observed during processing. Do not build correctness on global ordering without mechanisms such as per-aggregate locking, a single consumer per partition/group, or version checking.

A good consumer should be **idempotent**: receiving the same `eventId` twice produces exactly one business effect. For example, insert processed `eventId` values into a table with a unique constraint in the same transaction that updates order state; duplicate executions are skipped cleanly.

## 8. Broker Security and Operations

### 8.1 Minimum Security for Production Environments

1. **Authentication:** issue dedicated accounts per application, manage secrets outside source code, and rotate credentials.
2. **Authorization:** grant send/receive permissions per destination/address, applying the principle of least privilege.
3. **Transport security:** use TLS for client-broker connections, verify certificates, and encrypt traffic over untrusted networks.
4. **Network isolation:** restrict broker ports, management ports, and the web console; avoid exposing them to the public Internet.
5. **Payload hygiene:** minimize sensitive data, control logging, and standardize schemas; never let message data trigger uncontrolled code execution.

Usernames, passwords, or ports in development are only example settings; production must follow organizational policies and the deployed broker configuration.

### 8.2 Metrics to Monitor

| Metric | Why Monitor It |
|---|---|
| Queue depth / backlog | Shows pending work; steady growth usually signals slow or stopped consumers. |
| Enqueue / dequeue rate | Compares inflow vs. outflow rates, detecting load buildup. |
| Consumer count | Detects disconnected consumer groups or insufficient scaling. |
| Redelivery count and DLQ depth | Reveals business errors, schema issues, external dependencies, or misconfigured retries. |
| Message age / processing latency | Measures time from send to processing; a small backlog does not guarantee low latency. |
| Disk, journal/store, memory, connection count | Prevents the broker from running out of resources, filling disks, or exhausting connections. |

Accompanying metrics are **logs with correlation IDs**, SLO-based alerts, dashboards, broker recovery tests, backups, and HA/failover plans. Testing should cover: sudden consumer shutdown, broker restarts, poison messages, large backlogs, and duplicate handling after reconnect.

### 8.3 Operational Scenario: Slow Workers

Suppose producers send 500 messages/minute while workers only process 300 messages/minute. The backlog grows by roughly **200 messages/minute** as long as rates remain constant. A queue frees producers and consumers from running at the exact same instant, yet it does not erase a capacity mismatch. You must scale consumers appropriately, optimize work, limit ingress, partition workloads, and check store capacity. If adding workers overloads the downstream database, apply **backpressure** and concurrency limits instead of scaling indefinitely.

## 9. Common Design Mistakes

| Misconception | Correct Understanding |
|---|---|
| “Send succeeded means the business task is complete.” | The producer only knows the broker/client accepted the message per send confirmation semantics; business processing happens afterward. |
| “Queues guarantee exactly-once processing.” | Redelivery can trigger reprocessing; business-layer idempotency/deduplication is required. |
| “Topics always store events for future subscribers.” | Depends on durable subscriptions, creation timing, retention, and storage policies. |
| “Using persistent messages prevents data loss in every scenario.” | Also depends on durability, journal, disk sync settings, topology, and failure modes. |
| “More consumers always mean faster processing.” | Consumers can contend for resources and overload downstream dependencies. |
| “Classic and Artemis are interchangeable without testing.” | They differ in architecture, configuration, clients, routing, DLQ, and HA. |

## 10. Checklist for Designing an ActiveMQ Integration Flow

Before putting a message flow into production, answer:

1. Is this a **work command** (queue) or a **multi-party event** (topic)? Who owns the contract?
2. Does the message include `eventId`, `schemaVersion`, timestamp, and business keys sufficient for tracing/deduplication?
3. If consumers stop for 30 minutes, must the broker retain messages? What are the allowed backlog and TTL limits?
4. Where does ACK/commit occur? Are database operations safe to repeat?
5. When do retries occur, what is the backoff, when does it move to the DLQ, and who is authorized to replay?
6. Is the broker/client **Classic or Artemis**, which protocol, which JMS namespace, and what are the security and resource limits?
7. Are dashboards, alerts, restart tests, and incident runbooks in place?

## 11. Self-Check Questions

1. A producer wants to broadcast `PaymentCompleted` to both the invoicing system and the analytics system. Do you choose a queue or a topic, and why?
2. A queue has two consumers; consumer A wrote to the database but crashed before ACK. What can happen, and how do you handle it?
3. If a Java project uses `jakarta.jms`, can you directly substitute the Classic `javax.jms` example above? Which components must be checked?
4. Backlog grows continuously when the producer rate exceeds the consumer rate. Which metrics will you inspect and what actions will you take?
5. When a message repeatedly fails schema validation, what are the risks of infinite retries and bulk DLQ replays?

**Conclusion:** ActiveMQ provides an intermediary layer for applications to exchange messages asynchronously. **Queues** handle work distribution, **topics** handle event broadcasting, and the broker handles ingestion, routing, storage, and delivery according to policy. Practical reliability comes only from combining the right JMS client, persistence, acknowledgment, transactions, idempotency, DLQ, security, and operations; a broker does not replace application-level data consistency design.
