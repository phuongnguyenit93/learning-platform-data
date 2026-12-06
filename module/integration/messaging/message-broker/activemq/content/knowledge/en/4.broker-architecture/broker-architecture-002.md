# Processing Flow from Transport to Storage and Send Confirmation

> **Chapter:** Broker Architecture  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic and ActiveMQ Artemis in asynchronous messaging with queues, topics, routing, and JMS.  
> **Objective:** Trace a message from the producer through the network connection, protocol layer, authorization check, routing, memory, and storage until the producer receives send confirmation; and distinguish producer confirmation from consumer acknowledgment/transaction. Apply this knowledge to handle retries, redelivery, DLQs, security, and reliable broker operations.

## 1. Why Understand the Pipeline Inside the Broker?

Suppose an order service generates an event:

```json
{
  "eventId": "evt-1001",
  "orderId": "ORD-1001",
  "type": "OrderCreated",
  "occurredAt": "2026-11-17T07:00:00Z"
}
```

The producer sends the event to the **queue** `orders.created` for payment workers to process, or publishes it to a **topic** so multiple subscriber groups receive it. When `send()` returns, we need accurate answers to these questions:

- Has the message reached the broker's **socket** yet?
- Has the broker decoded, authenticated, and accepted the message?
- Which **queue/subscription** did the message enter?
- Is the message held **in RAM**, in the **on-disk journal**, or both?
- What does a successful `send()` or `commit()` call guarantee? If a timeout occurs mid-flight, is resending safe?
- Has the consumer **received**, **processed the business logic**, or merely **acknowledged**?

These states are distinct. The most common mistake is treating a successful `send()` as proof that the consumer's business work is finished.

In this lesson, both **ActiveMQ Classic** and **ActiveMQ Artemis** are treated as message brokers, but **their specific transport, routing, and storage mechanisms differ**. The diagrams present the general model first, then name the components and limits of each product line.

## 2. Overall Map: Which Layers Does a Message Pass Through?

```mermaid
flowchart TD
    P["Producer / JMS client"] --> T["TCP/TLS/VM transport (broker-dependent)"]
    T --> D["Protocol decoding, session, authentication"]
    D --> A{"SEND permission? Valid address?"}
    A -->|No| E["Reject / return error to producer"]
    A -->|Yes| R["Route destination or address"]
    R --> Q["Queue / subscription"]
    Q --> M{"Durability & transaction"}
    M -->|Persistent| S["Journal / message store"]
    M -->|Non-persistent| H["Memory / temporary mechanism"]
    S --> V["Confirm per sync/commit policy"]
    H --> V
    V --> PR["Provider returns send/commit result"]
    Q --> C["Dispatch to eligible consumer"]
    C --> AC["Consumer ACK or COMMIT"]
    AC --> U["Update queue state / storage"]
```

**Reading the diagram accurately:** These represent *logical relationships*, not a guarantee of execution order at the CPU-thread level. A broker may batch, pipeline, route concurrently, or dispatch while storage writes are in progress. **When the response is sent to the producer depends on the protocol, delivery mode, transactions, and write-sync configuration.** Do not infer from the diagram that every `send()` waits for `fsync()`.

The path can be divided into eight steps:

1. **Accept connection:** Producer establishes TCP/TLS or an internal transport supported by the broker.
2. **Decode:** Broker reads frames/packets per OpenWire, Artemis Core, AMQP, STOMP, etc., and maps them to a message-send operation.
3. **Authenticate/authorize:** Broker verifies principal, roles, and permission to send to the destination/address.
4. **Route:** Broker determines the queue/topic/subscription; Artemis uses the address + routing type + queue model.
5. **Throttle resources:** Broker checks memory limits, paging, producer flow control, quotas, and consumer status.
6. **Persist message state:** For persistent messages, the broker writes to the corresponding storage; non-persistent messages may be held only temporarily depending on policy.
7. **Confirm producer:** Client receives the send/commit outcome according to the configured mechanism, which may be synchronous or asynchronous.
8. **Dispatch and consumer acknowledgment:** Broker sends the message to a consumer, receives ACK/COMMIT, and updates state so a validly processed message is not redelivered.

**Core question:** `send accepted` is a different milestone from `consumer acknowledged`. To understand durability under process/power/network failures, you must also examine storage and transaction policies.

## 3. Deep Dive into the First Steps: Transport, Protocol, and Session

### 3.1. Transport Is Not the Same as Messaging Protocol

**Transport** is how bytes travel from producer to broker: TCP, TLS over TCP, or intra-JVM communication. **Messaging protocol** defines frame structure, send commands, sessions, acknowledgments, and connection states.

| Aspect | ActiveMQ Classic | ActiveMQ Artemis |
| --- | --- | --- |
| Network entry point | `TransportConnector` | `Acceptor` (remoting) |
| Common protocols | OpenWire; also connectors for AMQP, STOMP, MQTT depending on configuration | Artemis Core, AMQP, OpenWire, STOMP, MQTT depending on broker configuration |
| Example client URI | `tcp://broker.example:61616` with OpenWire client | `tcp://broker.example:61616` with Artemis Core client |
| In-process transport | Classic has `vm://` in the same JVM, requiring the right library/broker combination | Artemis has its own in-VM mechanism for embedded use; **do not apply Classic syntax verbatim** |
| Protocol layer output | Send/message/transaction commands pass into the broker chain | Packets/commands become server session and routing operations |

Two URIs both written `tcp://...:61616` **do not automatically guarantee the same wire protocol**. They can only communicate when the broker's acceptor/connector actually supports the protocol the client emits. For instance, Artemis can be configured to accept multiple protocols on the same acceptor; a Classic OpenWire client does not become an Artemis Core client just by using the same URL.

### 3.2. Walkthrough of an Actual Connection Cycle

1. Client creates a `ConnectionFactory` and connects to the broker.
2. Transport may negotiate TLS and validate the server certificate; plain TCP skips this transport-security step.
3. Client and broker perform protocol handshake/negotiation.
4. Client creates a session/context and receives from or sends messages to declared addresses.
5. Broker checks credentials, SEND/CREATE/CONSUME permissions, resource limits, and destination type depending on configuration.
6. The message's headers/properties/body are decoded; the broker validates necessary metadata (e.g., TTL, routing) and routes it.

An OS-level TCP ACK only proves the packet was received by the network stack at the TCP layer; **it does not prove the broker persisted the message**. Likewise, opening a connection does not mean that principal has permission to send to every queue.

### 3.3. How Do Network and Embedded Differ?

```text
Remote broker:
JVM producer --TCP/TLS--> JVM broker --journal/storage--> disk

Embedded broker:
JVM (application + broker) --in-process transport--> broker store
```

The embedded model reduces some network overhead, but ties the broker's lifecycle to the application and requires a compatible library set in the **same JVM**. Choosing a transport path must be based on client/broker versions, not latency alone. For example, the transitional Jakarta client `activemq-client-jakarta` from Classic 5.18.x is designed for a broker **in a separate JVM** and does not support embedding a Classic 5.18 broker or `vm://` with that client. Check the respective compatibility matrix for other Jakarta generations.

## 4. Routing: How Does the Broker Decide Which Queue or Topic a Message Belongs To?

### 4.1. ActiveMQ Classic: Destinations and Subscriptions

In Classic, a producer sends to a **destination** that is a `Queue` or `Topic`.

- **Queue:** Messages are stored/dispatched to one eligible consumer in the queue's consumer group. Multiple consumers can compete to process; dispatch/prefetch mechanisms mean an in-flight message is not yet considered complete.
- **Topic:** The broker delivers messages to eligible subscriptions. A **durable topic subscription** must be identified and managed to retain messages for a temporarily disconnected subscriber; a non-durable subscription normally receives messages only while active.
- **Selectors:** The broker may deliver only messages whose properties match the subscription/consumer's condition.

```java
// JMS API: the destination type expresses the producer's intent.
Queue queue = context.createQueue("orders.created");
Topic topic = context.createTopic("orders.events");
```

`createQueue()` and `createTopic()` on a JMS context first create a **JMS Destination object** on the client side. Whether the broker automatically creates the physical queue/topic depends on the broker, permissions, and auto-create configuration.

### 4.2. ActiveMQ Artemis: Address, Routing Type, Queue

Artemis distinguishes:

- **Address:** The logical target to which messages are sent.
- **Routing type `ANYCAST`:** Directs the message to one suitable queue for competing consumption. When multiple queues are bound to an address in anycast mode, queue selection follows routing rules and does not mean every queue receives a copy.
- **Routing type `MULTICAST`:** Routes one copy to each matching queue/subscription, suitable for pub/sub.
- **Queue:** Where state is maintained for messages awaiting dispatch, in-flight messages, ACKs, and per-subscription counters.

Logical example:

```text
Address: orders.events  [MULTICAST]
    ├── Queue: billing.subscription  -> Billing consumer group
    └── Queue: analytics.subscription -> Analytics consumer group

Address: orders.created [ANYCAST]
    └── Queue: orders.created        -> Order processing worker group
```

If a message enters `orders.events` with the appropriate routing type, the broker can store references/messages for both subscription queues. One subscriber acknowledging **does not automatically acknowledge for** the other subscriber. Therefore, distinguish *sent to address* from *completed across all subscriptions*.

### 4.3. Routing Questions to Answer Before Debugging Storage

- Does the address/destination exist; does the broker have auto-create enabled?
- Does the sender have SEND permission, and does the receiver have CONSUME permission?
- Is the message queue/anycast or topic/multicast?
- Is there a selector, filter, or durable subscription preventing delivery to the consumer?
- Did the message expire (TTL) before the consumer read it?
- Does the queue have an active consumer, or are messages simply pending?

**A message not appearing at the consumer is not enough to prove the broker failed to receive or store it.** Check queue depth, routing, subscriptions, and in-flight state first.

## 5. Storage: RAM, Persistent Store, Journal, and Paging

### 5.1. `PERSISTENT` Is an Intent About Durability, Not Just a Label

In JMS, a producer can set the delivery mode:

```java
context.createProducer()
       .setDeliveryMode(DeliveryMode.PERSISTENT)
       .send(context.createQueue("orders.created"), payload);
```

For persistent messages, the provider/broker implements mechanisms to ensure survival across the failures required by the JMS model, consistent with broker configuration and transactions. This typically involves **writing to a journal or persistent store**, though from a single line of code you cannot conclude exactly when the kernel flushed the data or whether it was replicated to an HA node.

With `NON_PERSISTENT`, the broker can optimize performance by keeping messages temporarily in RAM and bypassing durable writes; messages may be lost after a crash/restart. Conversely, `PERSISTENT` should not be taken as “never lost under any failure”: disk corruption, unsafe sync configuration, simultaneous loss of replicas, full quotas, or operational mistakes must still be accounted for.

**Distinguish four operations:**

| Operation | Meaning | Not automatically guaranteed |
| --- | --- | --- |
| Broker receives send packet | Transport/protocol layer accepted the command | Message has been routed and durably written |
| Broker accepts and routes | Message passed routing condition checks | Consumer has processed it |
| Broker writes durable state per configuration | Necessary state exists to recover after restart per applicable guarantees | External DB/email side effects have completed |
| Consumer ACK or COMMIT | Broker can release or mark processed for that subscription/queue | Business logic outside JMS is always correct or idempotent |

### 5.2. Classic: From BrokerService to KahaDB

A typical **Classic** flow:

```mermaid
flowchart LR
    T["TransportConnector"] --> BF["Broker chain / broker filters"]
    BF --> D["Destination: Queue / Topic"]
    D --> CUR["Pending/in-flight cursors"]
    D --> PS["PersistenceAdapter"]
    PS --> J["KahaDB journal"]
    PS --> IDX["KahaDB indexes"]
    CUR --> CON["Consumer dispatch / ACK"]
```

Key roles:

- `BrokerService` manages the broker lifecycle, connectors, destinations, persistence adapter, and many policies.
- `TransportConnector` accepts client connections; through transport, wire format, and broker filter layers, operations reach the destination.
- **Destination** manages queue/topic state, enqueuing, dispatching, and ACKs.
- **Pending message cursor** tracks messages waiting for dispatch/in-flight and balances RAM against the store.
- **KahaDB** is a common persistence adapter for Classic: the journal records changes sequentially, and indexes support state lookups. For persistent messages, storage records messages and the ACK/transaction changes needed for recovery.
- Classic also supports other persistence configurations, such as JDBC; do not describe every Classic deployment as running KahaDB.

**Watch latency:** When memory pressure rises or the disk store slows down, producers may be blocked, time out, or experience producer flow control. Consumer-side **prefetch** affects how many messages sit in-flight and how fast messages become visible, and does not mean the broker has ACKed business processing.

An **illustrative** Classic configuration (an excerpt within an appropriate broker config, not an entire XML file):

```xml
<broker persistent="true" xmlns="http://activemq.apache.org/schema/core">
    <persistenceAdapter>
        <kahaDB directory="data/kahadb"/>
    </persistenceAdapter>
    <transportConnectors>
        <transportConnector name="openwire" uri="tcp://0.0.0.0:61616"/>
    </transportConnectors>
</broker>
```

Using `0.0.0.0` opens the port on all interfaces of the machine; real environments require firewalls, TLS/authentication, and access restrictions. In production, the complete configuration also depends on the XML/Spring schema context, storage policies, and broker version.

### 5.3. Artemis: Remoting, PostOffice, Queue, Journal

A typical **Artemis** flow:

```mermaid
flowchart LR
    A["Remoting Acceptor"] --> PM["Protocol manager / ServerSession"]
    PM --> PO["PostOffice / routing"]
    PO --> ADR["Address ANYCAST / MULTICAST"]
    ADR --> Q1["Queue A"]
    ADR --> Q2["Queue B"]
    Q1 --> ST["Journal / paging / large-message storage"]
    Q2 --> ST
    Q1 --> DISP["Consumer dispatch / ACK"]
    Q2 --> DISP
```

Key components to know:

- **Acceptor and protocol manager** receive connections/packets from Artemis Core, AMQP, or other enabled protocols.
- **Server session** binds message operations to session state, permissions, and transactions.
- **PostOffice/routing** determines which address and queues a message goes to and creates the required references.
- **Journal** records durable state: messages, queue/reference bindings, ACKs, and transactions depending on mechanism. Artemis offers platform-dependent journal I/O options such as NIO or AIO; configuration and support vary by environment.
- **Paging** handles cases where message volume exceeds the configured memory limit for an address; the broker moves messages to page files to prevent unbounded RAM growth. Paging **is not** a reason to skip disk quota management.
- **Large message** uses appropriate storage for large payloads, distinct from keeping small bodies in memory/journal; size thresholds and disk capacity must be balanced.

An **Artemis `broker.xml`** configuration excerpt showing the relationship between routing and persistence:

```xml
<!-- Illustrative excerpt: place in the corresponding sections of broker.xml -->
<journal-sync-transactional>true</journal-sync-transactional>
<journal-sync-non-transactional>true</journal-sync-non-transactional>

<addresses>
    <address name="orders.created">
        <anycast>
            <queue name="orders.created"/>
        </anycast>
    </address>
</addresses>

<address-settings>
    <address-setting match="#">
        <max-size-bytes>104857600</max-size-bytes>
        <address-full-policy>PAGE</address-full-policy>
    </address-setting>
</address-settings>
```

The journal sync attributes highlight the difference between transactional and non-transactional writes; in deployment, verify **version, I/O environment, policies, and defaults**. `PAGE` is one policy for handling a full address; policies like `BLOCK`/`FAIL`/`DROP` carry different trade-offs and should only be chosen when data-loss/backpressure requirements are understood.

### 5.4. Comparing Storage Decisions

| Comparison axis | Classic | Artemis |
| --- | --- | --- |
| Common durable path | KahaDB journal + indexes (or another adapter) | Artemis journal, bindings, and references; paging/large-message storage |
| Routing unit | JMS queue/topic and subscription | Address + ANYCAST/MULTICAST + queue |
| RAM limits | Usage limits, cursors, producer flow control | Address size/paging, address-full-policy, and consumer credits |
| Impact on producer | May block/time out when store or resources fill | May page/block/fail/drop per policy |
| True confirmation | Depends on send mode, transaction, and sync behavior | Depends on client protocol, transaction, block-on-send/confirmation, journal sync |
| Practical diagnosis | Destination pending/inflight, KahaDB health, disk usage | Address/queue metrics, journal/page state, disk usage |

**Two points must be kept separate:** (1) writing to the OS page cache does not mean data is safe against all power failures, and (2) replication/HA is not automatically enabled just because a message uses `PERSISTENT`. Final durability depends on the filesystem, storage, replication/failover, and the broker's own sync choices.

## 6. Which Confirmation Is “Send Confirmation”?

This is the core of the lesson. In applications, the word **ACK** often refers to at least three different events:

1. **Protocol/producer confirmation:** The broker or messaging provider returns the result of a send operation. Examples include OpenWire responses, Artemis Core send acknowledgments, or AMQP dispositions with protocol-specific semantics.
2. **Producer API outcome:** `MessageProducer.send()` / `JMSProducer.send()` returns or an asynchronous callback reports success. With a **transacted session**, a successful `send()` **is not yet** a transaction commit.
3. **Consumer acknowledgment:** The consumer sends an ACK or commit after receiving/processing the message. It governs broker redelivery and cleaning up queue/subscription state, **not** telling the producer the send succeeded.

### 6.1. Timeline When Sending a Persistent Message

```mermaid
sequenceDiagram
    autonumber
    participant P as Producer
    participant X as Transport/Protocol
    participant B as Broker routing
    participant S as Journal/Store
    participant C as Consumer
    P->>X: send(PERSISTENT, eventId)
    X->>B: decode + authorize + route
    B->>S: persist record / tx state
    Note over B,S: Flush timing depends on sync policy
    S-->>B: storage operation done
    B-->>X: protocol confirmation (per mode)
    X-->>P: send()/commit() complete
    B->>C: dispatch message
    C->>C: process business logic
    C-->>B: ACK or tx COMMIT
    B->>S: record / update ACK state
    Note over B,S: Recording ACK and reclaiming storage may be separate phases
```

**Important:** The diagram illustrates the case where the producer receives confirmation **after appropriate storage conditions**. If asynchronous sends, batching optimizations, or different sync configurations are enabled, observed timing can differ. Do not assume that `send()` returning means every physical disk block has been flushed without verifying broker/client settings.

### 6.2. When Using a Non-Transacted Session

The producer calls `send()`; a successful result means the messaging provider completed the send operation according to the applicable guarantees and configuration. Some clients use **asynchronous send** or buffering/pipelining to boost throughput; changing settings can alter when results are actually confirmed. Read the exact client version and transport documentation.

In Jakarta Messaging, `JMSProducer.setAsync(CompletionListener)` or the `MessageProducer.send(..., CompletionListener)` overload provides callback notification when an asynchronous send finishes. A successful callback does not mean the consumer has ACKed or the business DB has committed. If the callback reports an error, the application must handle the failure path.

### 6.3. When Using a Transacted Session

For a local JMS transaction:

```text
session.begin (implicit in a transacted session)
    -> send(message A)
    -> send(message B)
    -> commit()
    -> broker commits transaction
```

`send()` only places the send operation into the **current transaction**. **`commit()` is the boundary** at which the transaction's messages are confirmed as committed and become eligible for dispatch under transaction semantics. `rollback()` discards uncommitted sends; for consumers, rollback allows received messages to be redelivered per policy.

When `commit()` loses its response due to a network issue, the producer may not know whether the broker committed:

```text
Producer      Broker
   |--COMMIT---->|
   |             |  commit succeeds
   |             X  connection drops before sending reply
   |<-- ? ------ |
```

**An ambiguous error (“in-doubt outcome”)** is more dangerous than an explicit broker rejection. Unconditional retry can create another message for the same event. You must attach a **stable business event ID** across attempts and use idempotency/duplicate detection or outbox/inbox to prevent applying business effects twice. Do not rely solely on `JMSMessageID`, because resending can generate a new ID.

### 6.4. Three Confirmation Layers Often Conflated

| Questioner | Observed milestone | What can be concluded | What cannot yet be concluded |
| --- | --- | --- | --- |
| Producer | `send()` returns success | Provider completed send operation per current mode | Consumer has read/processed it |
| Producer in transaction | `commit()` succeeds | JMS transaction accepted/committed by broker per config | Consumer's DB transaction committed |
| Consumer | ACK or `commit()` succeeds | Broker has basis to mark message processed on that queue/subscription | An external system outside JMS was definitely not double-processed |
| Operations | Broker metrics show pending dropping | Fewer pending messages at measurement time | All messages were processed correctly by business logic |

**In systems requiring auditing**, log separately: `eventId`, producer send/commit outcome, enqueue timestamp, delivery attempt count, consumer transaction outcome, and business status. A single “sent=true” flag is insufficient to reconcile the entire journey.

## 7. Java Practice: Persistent Send + Commit Then Receive + Commit

The following example uses **ActiveMQ Artemis** with the `jakarta.jms` API; Classic follows the same JMS principles, though you must choose artifacts/namespaces compatible with your Classic version. To focus on the send-to-broker and ACK paths, the example runs in two independent invocations: one producer, one consumer.

### 7.1. Lab Prerequisites

- An Artemis broker running in a **separate process**, with an acceptor supporting Artemis Core at `tcp://127.0.0.1:61616`.
- Queue `orders.created` bound to address `orders.created` as `ANYCAST`, or suitable queue/address auto-create enabled **in the learning environment**.
- Persistence enabled on the broker with sufficient journal/disk space.
- Client account with SEND and CONSUME permissions on the queue, with credentials supplied via environment variables.
- Java 17 and Maven; the dependency version below is illustrative and must align with your broker and version-update policy in real usage.

```xml
<!-- Key sections in pom.xml of a Java 17 Maven project -->
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example.messaging</groupId>
    <artifactId>artemis-message-flow</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.38.0</version>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

### 7.2. Producer: Confirmation After JMS Commit

Create `src/main/java/example/messaging/FlowDemo.java`:

```java
package example.messaging;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.UUID;

public final class FlowDemo {
    private FlowDemo() {}

    public static void main(String[] args) throws JMSException {
        if (args.length != 1 ||
                (!"send".equals(args[0]) && !"receive".equals(args[0]))) {
            throw new IllegalArgumentException(
                    "Usage: FlowDemo send|receive");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = requiredEnv("BROKER_USER");
        String password = requiredEnv("BROKER_PASSWORD");

        ConnectionFactory factory = new ActiveMQConnectionFactory(url);
        if ("send".equals(args[0])) {
            send(factory, user, password);
        } else {
            receive(factory, user, password);
        }
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env: " + key);
        }
        return value;
    }

    private static void send(ConnectionFactory factory,
                             String user, String password) throws JMSException {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue queue = context.createQueue("orders.created");
            String eventId = UUID.randomUUID().toString();

            TextMessage event = context.createTextMessage(
                    "{\"eventId\":\"" + eventId
                    + "\",\"orderId\":\"ORD-1001\",\"type\":\"OrderCreated\"}");
            event.setStringProperty("eventId", eventId);
            event.setStringProperty("eventType", "OrderCreated");

            // Request persistent JMS delivery mode.
            context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .send(queue, event);

            // Success of send() does not mean the transaction has committed yet.
            context.commit();
            System.out.println("JMS transaction committed, eventId=" + eventId);
            System.out.println("JMSMessageID=" + event.getJMSMessageID());
        }
    }

    private static void receive(ConnectionFactory factory,
                                String user, String password) throws JMSException {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue queue = context.createQueue("orders.created");
            JMSConsumer consumer = context.createConsumer(queue);
            Message message = consumer.receive(10_000);

            if (message == null) {
                System.out.println("No message in 10 seconds");
                return;
            }

            try {
                if (!(message instanceof TextMessage)) {
                    throw new IllegalStateException("Expected TextMessage");
                }
                TextMessage textMessage = (TextMessage) message;

                System.out.println("Event: " + textMessage.getText());
                System.out.println("eventId="
                        + message.getStringProperty("eventId"));
                System.out.println("redelivered=" + message.getJMSRedelivered());

                // In a real application, business processing happens here.
                // Commit JMS only after processing succeeds.
                context.commit();
                System.out.println("Consumer JMS commit completed");
            } catch (JMSException | RuntimeException failure) {
                context.rollback(); // allows broker to redeliver per policy
                throw failure;
            }
        }
    }
}
```

Run both modes with Maven; set `BROKER_USER` and `BROKER_PASSWORD` in your **shell environment** beforehand:

```bash
mvn -q compile exec:java -Dexec.mainClass=example.messaging.FlowDemo -Dexec.args=send
mvn -q compile exec:java -Dexec.mainClass=example.messaging.FlowDemo -Dexec.args=receive
```

Typical output when the broker, queue, and permissions are properly configured:

```text
JMS transaction committed, eventId=...
JMSMessageID=ID:...

Event: {"eventId":"...","orderId":"ORD-1001","type":"OrderCreated"}
eventId=...
redelivered=false
Consumer JMS commit completed
```

**Why use `SESSION_TRANSACTED`?** For the producer, `commit()` gives an explicit confirmation boundary for the JMS transaction. For the consumer, `commit()` tells the broker to confirm message reception/processing in the JMS session. If business code throws before commit, `rollback()` allows the message to be redelivered per policy. **This JMS transaction does not automatically include external database commits**.

**Why can duplicates still occur?** If the broker committed the send but the reply to the producer was lost, the producer may retry the old eventId. In the demo code, `eventId` is generated on each `send` run, so retrying by re-running generates a new ID. In real applications, **generate eventId from a durable outbox/event-source record and reuse the same ID on retry**; the consumer deduplicates eventId via an inbox/unique constraint.

### 7.3. What Changes When Switching to Classic?

- With **Classic 6.x** using the Jakarta API, choose the corresponding Classic artifact `org.apache.activemq:activemq-client` and `org.apache.activemq.ActiveMQConnectionFactory`.
- With **Classic 5.x** applications on `javax.jms`, use `javax.jms.*` imports and the matching 5.x artifact. Do not mix `javax.jms` and `jakarta.jms` namespaces in the same code layer.
- With the **transitional Jakarta client of Classic 5.18.x**, `activemq-client-jakarta` is only for brokers running in **another JVM**, not an embedded broker/`vm://` in the same JVM.
- Artemis and Classic differ in address/queue models and client-specific options: do not copy routing, producer sync, or failover configurations from one broker to the other without verification.

## 8. Failures in Each Time Window: When Should You Retry?

A single send can pass through multiple observable states. The following table helps decide when to retry:

| When failure occurs | Could broker already have the message? | What should the producer assume? | Recovery approach |
| --- | --- | --- | --- |
| Before client sends packet | Usually no, though verify whether the operation actually started | Send incomplete | Retry with **same eventId** |
| Broker received, not yet persisted/accepted | Uncertain if connection drops | Status unknown | Retry with idempotency |
| Broker persisted/committed, reply lost | **Possibly yes** | Timeout does not mean send failed | Retry with stable eventId; deduplicate |
| Broker confirmed send, consumer has not received | May still be pending or already in-flight | Producer fulfilled send obligation per chosen mode | Check queue depth/consumers |
| Consumer received and updated DB, not yet JMS ACKed | Likely to redeliver | Risk of double business processing | Inbox/idempotency or transaction coordination |
| Consumer ACK recorded, storage not yet reclaimed | Message not necessarily dispatchable anymore | Counters/disk may drop with lag | Monitor reclaim/compaction per broker |
| Broker crashes with unsuitable persistence/sync config | Risk of data loss per config | Do not assume data is always durable | Audit durability, run crash/recovery tests |

### 8.1. Why Do Retries Often Lead to At-Least-Once?

To avoid dropping data, producers can retry when no response arrives. Because you cannot always know whether the broker received/committed before the connection dropped, retries can create logical duplicates of the same event. This is the basis for **at-least-once delivery** in many real-world messaging systems.

**Idempotency:** The consumer ensures the same `eventId` is applied once, for example via a database table:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
```

Upon receiving an event, the consumer opens a DB transaction, inserts the `processed_events` record with a unique `event_id`, updates business state in the **same DB transaction**, commits, and only then ACKs JMS. If eventId already exists, the consumer treats the message as previously processed and safely ACKs per business design. Handle the right unique-constraint error type; do not swallow arbitrary DB errors and ACK.

On Artemis, broker-side **duplicate detection** is available via a client-supplied duplicate ID (commonly using the special `_AMQ_DUPL_ID` property with compatible Artemis Core/JMS). This mechanism is helpful, but **does not replace** idempotency at boundaries with databases, HTTP, or external services.

### 8.2. Consumer ACK and Redelivery

- **`AUTO_ACKNOWLEDGE`:** Provider automatically acknowledges per API rules; suited for simple examples, requires care around boundaries when executing business logic.
- **`CLIENT_ACKNOWLEDGE`:** Application calls `message.acknowledge()`; under JMS semantics, this can ACK **all messages consumed so far in the session**, not just the current one.
- **`SESSION_TRANSACTED`:** Messages are confirmed on `commit()`; `rollback()` allows redelivery. In a transacted session, the passed ACK mode does not govern acknowledgment behavior as in non-transacted sessions.
- **Redelivery policy:** Defines attempt counts and delay/backoff. Once the threshold is exceeded, the message may move to a **dead-letter queue (DLQ)** if configured on the broker. Never loop infinitely on a message that always fails due to bad data.
- **Metadata:** `JMSRedelivered` indicates a redelivery sign; `JMSXDeliveryCount`, if supported and published with accurate semantics by the provider, helps observe attempt counts. Do not rely on a single property alone to charge money or make irreversible business decisions.

### 8.3. Which Resources Does a Transaction Cover?

`JMSContext.commit()` manages the **JMS session**; calling a payment API, writing to a DB, or sending an email sits outside this transaction unless separately coordinated. Thus the following sequence still fails:

```text
1. Consumer receives order-created
2. Database COMMIT succeeds
3. JVM dies before JMS COMMIT
4. Broker redelivers
5. Consumer updates DB a second time if not idempotent
```

This can be addressed with a **transactional inbox**, **outbox**, unique business key, or suitable distributed coordination. For XA transactions, evaluate real limits and overhead; do not assume enabling transacted JMS creates a distributed transaction.

## 9. Resource Pressure and Impact on Send Confirmation

Many “producer hung” incidents actually happen because the broker **tries to honor storage commitments** while resources run out.

### 9.1. Classic: Producer Flow Control

When destination/store/memory exceeds limits, Classic can throttle producers. Applications see `send()` slow down, hang waiting for resources, or time out depending on client and broker policies. The right response is to inspect:

- `enqueue` versus `dequeue`; queue depth, consumer count, inflight, and prefetch.
- KahaDB capacity, disk I/O speed, RAM/disk usage levels.
- Producer flow control, TTL, persistent vs. non-persistent, and compaction/cleanup schedules.
- Slow consumers caused by long business transactions, delayed ACKs, or continuous retry loops.

Increasing timeouts without relieving storage pressure usually only prolongs the wait.

### 9.2. Artemis: Paging and address-full-policy

In Artemis, when an address exceeds its configured memory threshold, the broker can:

- **PAGE:** Spill messages to page files to curb RAM usage; requires sufficient disk and backlog monitoring.
- **BLOCK:** Block/throttle producers until resources free up, visibly increasing `send()` latency.
- **FAIL:** Fail send operations when limits are hit, forcing the application to handle retries/throttling.
- **DROP:** Discard messages per policy; **not** suitable for flows requiring zero data loss unless intentionally chosen.

Check **address-specific** size, journal, and page store metrics; a broker with free host RAM can still block producers because an address's quota is full.

### 9.3. How Does Consumer Throughput Affect Producers?

If messages arrive faster than they are processed, backlog grows:

```text
producer 1000 msg/s
      |
      v
   broker queue ----> consumer 300 msg/s
      |
      +-- backlog grows by ~700 msg/s
```

This is a simple arithmetic illustration, not a product benchmark. The queue progressively consumes memory/disk, leading to paging or flow control. Solutions may include scaling effective consumers, reducing processing time, throttling producers, or partitioning workloads; always verify ordering/idempotency when increasing concurrency.

## 10. Securing and Operating the Data Path

### 10.1. Protecting Ingress Before Routing

- Enable **TLS** when the network is not fully trusted; verify certificates, hostnames, and certificate management.
- Use separate **authentication and authorization** for SEND, CONSUME, CREATE/DELETE queue/address, and admin privileges. Avoid letting producers auto-create arbitrary unintended destinations.
- Never hardcode credentials in source code or `pom.xml`; use runtime environment variables, a secret manager, or equivalent.
- Enforce message size limits, quotas, TTLs, and client connection/producer rate limits to prevent resource exhaustion.
- Do not include bodies containing personal data or secrets in debug logs; log only eventId, correlationId, and necessary observability metadata.

### 10.2. Metrics to Combine for End-to-End Visibility

| Layer | Signals to monitor | Question answered |
| --- | --- | --- |
| Transport | Connections, auth failures, TLS handshake failures, reconnects | Can clients reach the broker? |
| Producer/protocol | Send latency, send/commit errors, timeouts | Has confirmation arrived per mode? |
| Routing | Address/queue existence, enqueue, filter/no-route | Did the message land in the right place? |
| Storage | Journal/DB I/O latency, disk space, paging/store usage | Can the broker still hold messages? |
| Queue | Pending, in-flight, delivering, aging | Where are messages accumulating? |
| Consumer | Delivery rate, ACK/commit rate, rollback, redelivery | Is the consumer processing or looping? |
| Reliability | DLQ size, expired, duplicate count, failover | Are messages stuck, dropped, or losing semantics? |

Exact metric names and units differ between Classic and Artemis. If `enqueue` rises while `dequeue` does not, inspect consumers/ACKs; if producer latency climbs alongside disk usage, check store/paging; if errors spike after a network flap, reconcile `eventId` to catch duplicates.

### 10.3. Checklist When `send()` Is Slow or Timing Out

1. **Right version/client/protocol?** OpenWire and Artemis Core clients differ despite sharing a `tcp://` URL.
2. **Is the connection truly secure and authorized?** Verify TLS, principal, and SEND ACL.
3. **Where did the message route?** Destination/address, routing type, selector, and durable subscription.
4. **Does the broker still have room?** Disk, KahaDB/journal/page files, address limits, flow control.
5. **Is send sync or async, with or without transaction?** Identify whether `send()`, callback, or `commit()` is the primary observation point.
6. **Is failure explicit or in-doubt?** On timeout after broker receipt, retry with a stable eventId.
7. **Is the consumer ACKing/committing?** Check redelivery, DLQ, and DB writes outside JMS.

Do not inspect a “Connected” log line alone and conclude the entire messaging send path is safe.

## 11. Architecture Exercises and Investigation Scenarios

### Exercise 1 — Redraw the Timeline of a Message

For event `OrderCreated(eventId=evt-1001)`, describe each step from TCP accept to producer commit, journal, dispatch, and consumer ACK. Explicitly mark three milestones: **producer receives response**, **message is persisted**, **consumer acknowledges**. When can each milestone occur under synchronous vs. asynchronous configurations?

### Exercise 2 — Lost Response After Broker Commit

A producer sends a persistent message, the broker finishes committing, but the reply is lost on the network. The producer times out and retries.

**Requirement:** Explain why both “send failed” and “send succeeded” can be wrong based on timeout alone. Propose eventId, outbox, and consumer inbox or duplicate detection to handle it.

### Exercise 3 — Queue Backlog Exists While Broker Still Has RAM

Artemis queue `orders.created` has 500,000 pending messages; CPU is normal and host RAM has free space, yet `send()` begins slowing down. The address has `PAGE` policy enabled.

**Requirement:** Distinguish address memory quota from host RAM; look for rising page files, slow consumers/ACKs, and disk I/O. Propose monitoring and reasonable backlog limits.

### Exercise 4 — Comparing Topic Subscriptions

Classic has a topic with two durable subscribers; Artemis has a multicast address with two durable queues. One subscriber processes/ACKs quickly while the other is offline.

**Requirement:** Explain why messages may still need to be retained for the offline subscriber even though the other group finished, and why one consumer's ACK should not be treated as a topic-wide ACK.

### Exercise 5 — Choosing a Solution for Payment Processing

A consumer receives an order event, inserts a payment record, and commits the DB; JMS commit fails due to a flaky broker connection.

**Requirement:** Point out the double-payment risk, design a unique `orderId`/`eventId`, acknowledge JMS after idempotent processing, and explain how to monitor the DLQ.

**Guided answers:** (1) receive, route, journal, producer confirmation, dispatch, and consumer ACK are independent milestones; (2) timeout yields an in-doubt state, requiring deduplication with an unchanging eventId; (3) quota/paging and ACK rate govern backlog; (4) each durable subscription maintains its own state; (5) a JMS transaction does not cover DB transactions, so idempotency and reconciliation are required.

## 12. Reference Documentation

- **ActiveMQ Classic** — [KahaDB](https://activemq.apache.org/components/classic/documentation/kahadb): persistence adapter, journal, and index mechanisms.
- **ActiveMQ Classic** — [Producer Flow Control](https://activemq.apache.org/components/classic/documentation/producer-flow-control): how the broker throttles producers when resources exceed limits.
- **ActiveMQ Classic** — [Prefetch Limit](https://activemq.apache.org/components/classic/documentation/what-is-the-prefetch-limit-for): meaning of in-flight messages and consumer performance.
- **ActiveMQ Artemis** — [Architecture](https://activemq.apache.org/components/artemis/documentation/latest/architecture.html): server architecture, remoting/routing.
- **ActiveMQ Artemis** — [Address Model](https://activemq.apache.org/components/artemis/documentation/latest/address-model.html): address, ANYCAST, MULTICAST, queue model.
- **ActiveMQ Artemis** — [Persistence](https://activemq.apache.org/components/artemis/documentation/latest/persistence.html): journal, sync, and message storage.
- **ActiveMQ Artemis** — [Paging](https://activemq.apache.org/components/artemis/documentation/latest/paging.html): address-full-policy and paging.
- **Jakarta Messaging** — [Specification 3.1](https://jakarta.ee/specifications/messaging/3.1/): delivery mode, session transactions, and acknowledgment.

> **Design takeaway:** Producer confirmation only reports the completion level of the send operation **according to protocol/client, delivery mode, transaction, and storage configuration**. Consumer ACK is a separate matter. To run reliably on Classic or Artemis, observe the **entire pipeline**, test crashes/retries, manage disk/backpressure, and handle duplicates using a durable business ID.
