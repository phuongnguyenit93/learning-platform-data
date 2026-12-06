# Composite destinations and sending one message to multiple targets

> **Chapter:** Classic Routing  
> **Scope:** Apache ActiveMQ **Classic**, using composite destinations to fan out a single JMS send operation to multiple queues/topics. Illustrated in Java with the Classic 5.18.x client; analyzes broker configuration, durability, transactions, and verification.  
> **Scenario:** Order Service emits `OrderCreated`. The system needs to deliver the same event to an order processing queue, an audit queue, and a notification topic without having the producer call `send()` separately for each destination.

## 1. The one-to-many routing problem

Suppose the business message has the payload:

```json
{
  "eventId": "evt-1001",
  "orderId": "ORD-1001",
  "eventType": "OrderCreated",
  "region": "HN"
}
```

Three processing groups need to receive the event:

| Target | JMS type | Purpose | How it is received |
| --- | --- | --- | --- |
| `orders.processing` | Queue | Execute order workflow | One consumer in the worker group processes each enqueued copy |
| `orders.audit` | Queue | Record audit logs independently | One consumer in the audit group processes each enqueued copy |
| `orders.notifications` | Topic | Push notifications to interested subscribers | Each eligible subscription receives a corresponding copy |

If you write three separate send calls, the producer must know all three targets and handle each result. **ActiveMQ Classic composite destinations** allow representing multiple physical destinations with **one logical destination**, or having the broker transparently route to multiple destinations.

```mermaid
flowchart LR
    P["Order Service"] -->|"1 send operation"| L["Composite destination"]
    L --> Q1["Queue: orders.processing"]
    L --> Q2["Queue: orders.audit"]
    L --> T["Topic: orders.notifications"]
    Q1 --> C1["Order workers"]
    Q2 --> C2["Audit workers"]
    T --> S1["Subscriber A"]
    T --> S2["Subscriber B"]
```

**Core principle:** “One message to multiple targets” means **one logical send operation fanned out by the broker to multiple destinations**. It is **not** a single JMS queue with three consumers, nor does it mean all consumers have ACKed once the producer calls `send()`.

In ActiveMQ Classic, there are **two related mechanisms that differ in where configuration lives**:

1. **Client-side composite destination:** The producer creates a destination name containing a comma-separated list, such as `orders.processing,orders.audit,topic://orders.notifications`. The application explicitly knows the physical targets.
2. **Broker-side composite destination:** The producer sends to one stable name, such as `orders.incoming`; the broker uses `virtualDestinationInterceptor` and `compositeQueue` to forward to the configured target list. The application does not need to know the fan-out list.

Both are **ActiveMQ Classic extensions**, not standard syntax defined by the JMS specification. When switching brokers/providers, routing must be redesigned accordingly.

## 2. Client-side composite: target list directly inside the JMS Destination name

### 2.1. Commas and destination type prefixes

Syntax supported by ActiveMQ Classic:

```text
orders.processing,orders.audit
orders.processing,orders.audit,topic://orders.notifications
queue://orders.processing,queue://orders.audit,topic://orders.notifications
```

Reading rules:

- **`,`** separates member destinations.
- If created with `ActiveMQQueue("A,B")`, unprefixed entries are treated as **queues**; if using `ActiveMQTopic(...)`, unprefixed entries are treated as **topics**.
- When mixing types, prefix members requiring a specific type with **`queue://`** or **`topic://`**.
- The dot `.` in `orders.processing` is merely a hierarchical naming character; it **does not** create fan-out. Commas are the composite delimiter.
- Putting a comma inside a business name can accidentally turn it into multiple destinations. Therefore, enforce a naming convention without commas.

**Correct** example with the Classic client using `javax.jms`:

```java
import javax.jms.Destination;
import org.apache.activemq.command.ActiveMQQueue;

Destination targets = new ActiveMQQueue(
        "orders.processing,orders.audit,topic://orders.notifications");

// One send call, ActiveMQ Classic fans out to the member targets:
producer.send(targets, textMessage);
```

An equivalent way via `Session`'s factory with the Classic provider:

```java
Queue compositeQueue = session.createQueue(
        "orders.processing,orders.audit,topic://orders.notifications");
```

**Do not mix types without `topic://`:**

```java
// All three are interpreted as queues when created via ActiveMQQueue:
new ActiveMQQueue(
    "orders.processing,orders.audit,orders.notifications");
```

In that case `orders.notifications` becomes a **queue**, not a topic, breaking the pub/sub contract.

### 2.2. How does this differ from calling `send()` three times?

```java
// Approach 1: producer sends three times explicitly:
producer.send(processing, msg1);
producer.send(audit, msg2);
producer.send(notifications, msg3);

// Approach 2: one logical send operation with ActiveMQ Classic:
producer.send(new ActiveMQQueue(
        "orders.processing,orders.audit,topic://orders.notifications"), msg);
```

Approach 2 reduces repetitive operations in business code and leverages provider-level fan-out, but **it creates no “exactly once” magic**. Each destination still has its **own** queue/subscriptions, consumer throughput, ACK, TTL, and DLQ. Inside a producer transaction, you still must commit; after fan-out succeeds, each consumer executes its own independent processing transaction.

Delivery order across queues/topics is not a global contract. Never design a flow where the Audit service must receive **before** the Processing service simply because the audit queue name appears first in the composite string.

### 2.3. When should you use client-side composite?

Appropriate when the target list is short, fixed to the application, the producer owns the event publishing contract, and direct coupling to queue/topic names is acceptable. Not suitable if operations teams frequently add/remove recipients without redeploying the application; in that case, broker-side mapping or virtual topics are usually better.

## 3. Complete Java example: two queues and one topic

This example uses **Apache ActiveMQ Classic 5.18.x**, the **`javax.jms`** API, and a broker running as an **independent process**. The goal is to observe fan-out: one producer send delivers one message to each of two queues and one message to an active topic subscriber.

### 3.1. Environment setup

Prerequisites:

- JDK 17, Maven, and an **ActiveMQ Classic 5.18.x broker** listening on `tcp://127.0.0.1:61616`.
- Permission to send/receive on `orders.processing`, `orders.audit`, and `orders.notifications`. On a dev broker with auto-create destinations enabled, destinations are created on first use; production should restrict destination creation permissions.
- Because the example uses a **non-durable topic subscription**, the program registers the consumer and starts the connection **before sending**. If the subscriber does not exist when sent, it does not receive historical messages like a queue.
- If the broker requires authentication, set `BROKER_USER` and `BROKER_PASSWORD` in the environment.

File `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>example.activemq</groupId>
  <artifactId>classic-composite-demo</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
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

`5.18.3` is a **concrete version for the example**, not implying it is the latest release or the default recommendation for production. For Classic 6.x, the JMS namespace and artifact/version must match the Jakarta stack of the 6.x line; do not mix `javax.jms` and `jakarta.jms`.

### 3.2. Illustrative producer and three consumers

Create `src/main/java/example/activemq/CompositeClientDemo.java`:

```java
package example.activemq;

import java.util.UUID;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.Destination;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import javax.jms.Topic;

import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.command.ActiveMQQueue;

public final class CompositeClientDemo {
    private CompositeClientDemo() {}

    public static void main(String[] args) throws JMSException {
        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        Connection connection = (user == null || user.isBlank())
                ? factory.createConnection()
                : factory.createConnection(user, password);

        try {
            // Producer uses a JMS transaction to commit the send operation.
            Session sendSession = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            // Consumers use a separate session for synchronous receive demo.
            Session receiveSession = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                Queue processing =
                        receiveSession.createQueue("orders.processing");
                Queue audit =
                        receiveSession.createQueue("orders.audit");
                Topic notifications =
                        receiveSession.createTopic("orders.notifications");

                MessageConsumer processingConsumer =
                        receiveSession.createConsumer(processing);
                MessageConsumer auditConsumer =
                        receiveSession.createConsumer(audit);
                MessageConsumer topicSubscriber =
                        receiveSession.createConsumer(notifications);

                // Register topic subscription and start before sending.
                connection.start();

                Destination composite = new ActiveMQQueue(
                        "orders.processing,orders.audit,"
                        + "topic://orders.notifications");

                MessageProducer producer = sendSession.createProducer(null);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    String eventId = UUID.randomUUID().toString();
                    TextMessage message = sendSession.createTextMessage(
                            "{\"eventId\":\"" + eventId
                            + "\",\"orderId\":\"ORD-1001\""
                            + ",\"eventType\":\"OrderCreated\"}");
                    message.setStringProperty("eventId", eventId);
                    message.setStringProperty("region", "HN");

                    // ONE send operation to the composite destination.
                    producer.send(composite, message);
                    sendSession.commit();

                    System.out.println("Committed eventId=" + eventId);
                } catch (JMSException ex) {
                    sendSession.rollback();
                    throw ex;
                } finally {
                    producer.close();
                }

                printReceived("processing",
                        processingConsumer.receive(5000));
                printReceived("audit",
                        auditConsumer.receive(5000));
                printReceived("notifications",
                        topicSubscriber.receive(5000));
            } finally {
                receiveSession.close();
                sendSession.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void printReceived(String label, Message received)
            throws JMSException {
        if (received == null) {
            System.out.println(label + ": TIMEOUT");
            return;
        }
        if (!(received instanceof TextMessage)) {
            throw new JMSException(
                    label + ": unexpected message type "
                    + received.getClass().getName());
        }
        TextMessage text = (TextMessage) received;
        System.out.println(label + ": "
                + text.getStringProperty("eventId")
                + " => " + text.getText());
    }
}
```

Run once the broker is ready:

```bash
mvn -q compile exec:java -Dexec.mainClass=example.activemq.CompositeClientDemo
```

Typical output:

```text
Committed eventId=...
processing: ... => {"eventId":"...","orderId":"ORD-1001","eventType":"OrderCreated"}
audit: ... => {"eventId":"...","orderId":"ORD-1001","eventType":"OrderCreated"}
notifications: ... => {"eventId":"...","orderId":"ORD-1001","eventType":"OrderCreated"}
```

**Assumptions in the example to understand accurately:**

- All three consumers are created before sending; queues without consumers can still retain messages, whereas a **non-durable topic** generally delivers only to active subscribers.
- Each queue receives **one logical copy** of the event; if you add two consumers reading `orders.processing`, they **compete** for queue messages rather than both receiving a copy.
- If you add two independent subscribers on `orders.notifications` and both subscribe in time, the topic can deliver to **both subscriptions**.
- `send()` runs inside a transacted session; **`sendSession.commit()`** marks completion of the producer's JMS transaction. Even after commit succeeds, it **does not mean** the three consumers have finished business processing.
- `eventId` is the business-level event identifier; forwarded copies can carry the same property value. Use it for reconciliation and idempotency; do not rely on whether `JMSMessageID` is identical across copies.

### 3.3. Verifying via broker metrics

You can open the ActiveMQ Classic Web Console/JMX where permitted and inspect:

- `orders.processing` and `orders.audit`: **Enqueue Count** increments per send; **Dequeue Count** increments when consumers acknowledge successfully.
- **Queue Size** can drop to 0 after consumers read; exact observation depends on dispatch, ACK, and metrics refresh timing.
- Topic `orders.notifications`: monitor topic statistics and subscription state; a non-durable subscriber not present during send will not retroactively receive the missed event.
- Do not use cumulative broker counters to conclude “each send delivered exactly 1 copy” if destinations already had a backlog or other producers. Use a unique `eventId` per test run to reconcile.

To verify “queues retain messages without consumers”, omit creating queue consumers, send, and start a separate consumer afterward. To verify “non-durable topics deliver only while active”, create the subscriber **after** the producer commits and observe it does not receive past events. These tests require no broker-side config changes.

## 4. Broker-side composite: producer sends only one logical name

If the producer should not know the target list, configuring a **virtual destination on the broker** is the right choice.

```mermaid
flowchart LR
    P["Producer"] -->|"send: orders.incoming"| B["ActiveMQ Classic broker"]
    B --> I["compositeQueue: orders.incoming"]
    I --> Q1["orders.processing"]
    I --> Q2["orders.audit"]
    I --> T["orders.notifications (topic)"]
```

The producer knows only `orders.incoming`. The broker applies a one-to-many mapping to physical targets. When adding/removing a recipient destination, operations updates the broker rule instead of modifying every producer.

### 4.1. Configuring `compositeQueue` with `forwardOnly=true`

In `conf/activemq.xml` of a Classic distribution using XBean configuration, place **the following snippet inside the existing `<broker>` element**, alongside other broker configuration blocks:

```xml
<destinationInterceptors>
  <virtualDestinationInterceptor>
    <virtualDestinations>
      <compositeQueue name="orders.incoming" forwardOnly="true">
        <forwardTo>
          <queue physicalName="orders.processing"/>
          <queue physicalName="orders.audit"/>
          <topic physicalName="orders.notifications"/>
        </forwardTo>
      </compositeQueue>
    </virtualDestinations>
  </virtualDestinationInterceptor>
</destinationInterceptors>
```

`forwardOnly="true"` is the default behavior of composite destinations. With the configuration above:

1. The producer sends **one** message to `orders.incoming`.
2. The broker routes copies of the event to the two queues and one topic in `<forwardTo>`.
3. **There is no pending message waiting in a physical `orders.incoming` queue** merely because the producer sent to that name; it is a logical source name used solely for forwarding.
4. Consumers must read `orders.processing`, `orders.audit`, or subscribe to `orders.notifications` depending on their role; do not consume `orders.incoming` to receive messages in forward-only mode.

The XML snippet is a valid ActiveMQ Classic configuration fragment; **do not** create a second `<broker>`. If the file already contains `<destinationInterceptors>` or `<virtualDestinationInterceptor>`, merge into the existing structure instead of duplicating it blindly. Restart the broker after configuration changes and inspect logs to confirm the interceptor loaded.

### 4.2. The producer is now simpler

With the broker-side configuration above, Classic producer code can simply be:

```java
Queue incoming = sendSession.createQueue("orders.incoming");
TextMessage message = sendSession.createTextMessage("OrderCreated");
message.setStringProperty("eventId", "evt-1001");

producer.send(incoming, message);
sendSession.commit();
```

There are no commas or `topic://` prefixes in `orders.incoming`. This is the clearest difference between broker-side and client-side composite destinations.

### 4.3. Setting `forwardOnly="false"` to also retain on the original queue

Another requirement: the `orders.incoming` queue itself needs workers processing it, while every message must also be sent to an audit queue or notification topic. This is commonly called the **wire tap** pattern.

```xml
<destinationInterceptors>
  <virtualDestinationInterceptor>
    <virtualDestinations>
      <compositeQueue name="orders.incoming" forwardOnly="false">
        <forwardTo>
          <queue physicalName="orders.audit"/>
          <topic physicalName="orders.notifications"/>
        </forwardTo>
      </compositeQueue>
    </virtualDestinations>
  </virtualDestinationInterceptor>
</destinationInterceptors>
```

When a producer sends a message to `orders.incoming`, the broker executes this logic:

```text
orders.incoming (physical queue)  -> order processing workers
    + orders.audit (queue)        -> audit worker
    + orders.notifications (topic)-> active subscribers
```

**Crucial distinction:**

| Configuration | Does `orders.incoming` hold a physical copy for consumers? | Do targets in `forwardTo` receive copies? |
| --- | --- | --- |
| `forwardOnly="true"` or attribute omitted | No | Yes |
| `forwardOnly="false"` with `compositeQueue` | Yes | Yes |

Therefore, when you intend to **both process at the source queue and send to audit**, you must set `forwardOnly="false"`. If you omit the attribute, consumers of `orders.incoming` can wait forever even while forwarded targets receive properly.

Classic documentation also includes `compositeTopic`. When `forwardOnly="true"`, it acts similarly to `compositeQueue` as a logical alias; when `forwardOnly="false"`, choosing **composite queue** vs **composite topic** determines the corresponding physical destination type at the source.

### 4.4. `copyMessage` and original headers

The `copyMessage` attribute on `compositeQueue`/`compositeTopic` defaults to `true`. When forwarding, the broker can create/update message copies so receiving targets see destination headers matching their physical destination.

This means a consumer on `orders.audit` may see `JMSDestination` as `orders.audit`, rather than the logical name `orders.incoming`. If business logic needs to know “which rule produced this message”, attach an explicit property such as `sourceEvent` or `eventId` at the producer. **Do not rely on an internal header field or `JMSMessageID` as a substitute for a business event ID**.

Changing `copyMessage` to `false` can affect storage/sharing and message headers; do so only when you understand the exact broker version, have tested it, and have a measured performance reason. Examples in this lesson keep the default.

## 5. Filtered destinations: forwarding only to targets matching properties

Broker-side composite destinations support per-branch filtering using `filteredDestination` and a JMS **selector**. This is useful when sharing a single `orders.incoming` entry point while routing northern orders only to the northern processing team, and always sending to audit.

### 5.1. Conditional XML

```xml
<destinationInterceptors>
  <virtualDestinationInterceptor>
    <virtualDestinations>
      <compositeQueue name="orders.incoming" forwardOnly="true">
        <forwardTo>
          <queue physicalName="orders.audit"/>
          <filteredDestination
              selector="region = 'HN'"
              queue="orders.processing.hn"/>
          <filteredDestination
              selector="region = 'HCM'"
              queue="orders.processing.hcm"/>
        </forwardTo>
      </compositeQueue>
    </virtualDestinations>
  </virtualDestinationInterceptor>
</destinationInterceptors>
```

Producer sends:

```java
Queue incoming = session.createQueue("orders.incoming");
TextMessage message = session.createTextMessage(
        "{\"orderId\":\"ORD-1001\",\"region\":\"HN\"}");

// Selector matches against JMS properties, not by parsing the JSON body:
message.setStringProperty("region", "HN");

producer.send(incoming, message);
```

Expected outcome for an event with `region=HN`:

- `orders.audit` receives a copy (unconditional forward branch).
- `orders.processing.hn` receives a copy (selector matches).
- `orders.processing.hcm` **does not** receive this copy (selector does not match).
- `orders.incoming` keeps no physical copy, because `forwardOnly="true"`.

**Selector note:** `selector="region = 'HN'"` evaluates the **JMS message property** named `region`. If `"region":"HN"` appears only inside the JSON body without calling `setStringProperty("region","HN")`, the HN branch will not match. `null`/missing properties, mismatched types, or invalid selector syntax can prevent matching or prevent startup; test with sample messages.

### 5.2. Avoid confusing router filtering with consumer filtering

- **Filtered destination:** The broker **decides whether to forward into that target destination at all**. If it does not match, the target queue receives no copy.
- **Consumer selector:** Messages may still be stored on the queue, while a consumer picks only messages matching its properties. Non-matching messages remain waiting for other consumers.
- **TTL/expiration:** An expiration mechanism applied after a message has been sent/routed, not a substitute for selector routing.

Choosing where to filter affects queue capacity, retry behavior, and your ability to explain “why the queue has no messages”.

## 6. Common mistakes that cause routing failures

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `new ActiveMQQueue("A,B,C")` when C is actually meant to be a topic | C is sent as a queue | Write `"A,B,topic://C"` |
| Sending to `orders.incoming` and consuming that same queue while `forwardOnly=true` | No physical copy exists on the source queue | Consume targets in `forwardTo` or set `forwardOnly=false` |
| Configuring broker-side mapping while the producer also sends a composite containing both the alias and a forwarded target | A target can receive multiple logical copies | Define a single entry-point contract |
| Creating a topic subscriber after the producer sends | Non-durable subscriber misses prior events | Create subscriber beforehand or use durable subscription/queue |
| Using `filteredDestination` while placing the condition only in the JSON body | Selectors do not read message bodies | Set JMS properties with exact names and types |
| Assuming one `send()` means all consumers have ACKed | Misjudging reliability | Measure producer commit, queue depth, and consumer ACK separately |
| Assuming composite destinations automatically span multiple brokers | Mapping applies to destinations per current broker mechanisms | Configure a network of brokers separately for cross-broker routing |
| Immediately retrying on connection timeout | Can send duplicates if the broker already committed | Reuse `eventId` + idempotent consumers |
| Delivering copies to two queues that both execute non-idempotent side effects | An action can run twice across two services | Clearly separate destination responsibilities; guard side effects by `eventId` |

**Beware of double configuration:** if the broker defines `orders.incoming -> orders.audit` and the client sends `"orders.incoming,orders.audit"`, the audit branch can receive **one copy directly from the client and one copy from the forwarded alias**. Verify fan-out topology and avoid duplicate forwarding paths. Likewise, never create composite loops like `A -> B -> A`.

## 7. Transactions, delivery guarantees, and ACKs during fan-out

### 7.1. Producer transactions and fan-out

A `send()` to a composite destination **does not** equal a “distributed business transaction”. With a transacted JMS session, the producer must do:

```java
Session tx = connection.createSession(true, Session.SESSION_TRANSACTED);
try {
    Destination many = new ActiveMQQueue(
            "orders.processing,orders.audit,topic://orders.notifications");
    MessageProducer producer = tx.createProducer(null);
    try {
        TextMessage message = tx.createTextMessage("OrderCreated");
        message.setStringProperty("eventId", "evt-1001");
        producer.send(many, message);
        tx.commit();
    } catch (JMSException error) {
        tx.rollback();
        throw error;
    } finally {
        producer.close();
    }
} finally {
    tx.close();
}
```

This JMS transaction governs send operations within the session against **one broker** according to client/broker semantics and configuration. It **does not** automatically guarantee that database commits in two consumers, forwarding across a network connector to another broker, or external HTTP/email calls succeed atomically.

**Technical note:** Classic has options for concurrent fan-out sends and broker optimizations; mid-operation failure reporting, forwarding order, and restart behavior must be verified on **your exact version and configuration**. Do not describe a bare `send()` call as a guarantee that all targets are durable under every failure mode. When business logic demands strict atomicity, combine transactions with failure-injection testing and reconciliation rather than relying solely on a composite API parameter.

### 7.2. Consumers ACK independently

Suppose the producer committed and both queues hold event `evt-1001`:

```text
orders.processing --Worker A--> DB write succeeds --> ACK
orders.audit      --Worker B--> DB error          --> rollback/redelivery
```

Worker A's ACK **does not acknowledge** the event in `orders.audit`. Worker B can receive the message again after a rollback or disconnect, governed by destination redelivery policies and DLQs. If a message exceeds the retry limit, the copy in one queue can move to the **DLQ** while the other queue has already completed processing.

For topics, subscriptions also maintain independent state: one subscriber ACKing successfully does not mean other subscribers have finished.

### 7.3. Message persistence and topics

Using `DeliveryMode.PERSISTENT` instructs the broker to use durable storage per configuration. However:

- **Queues:** can hold messages waiting for consumers even when no consumer is online.
- **Non-durable topics:** do not retain history for subscribers that appear after the message was published.
- **Durable topics:** retain needed messages for already-registered durable subscriptions, per semantics, retention, and configuration.

Composite destinations **do not turn a non-durable topic into a durable topic**. If every team needs an independent backlog with multiple competing workers per team, consider fanning out to **separate queues**, or using **virtual topics** when the consumer set changes dynamically.

### 7.4. Retries and deduplication

Common failure window:

```text
producer -> broker: send + commit
broker:       wrote/committed composite branches
network:      response lost before reaching producer
producer:     times out, uncertain whether commit succeeded
producer:     retries => event may appear again
```

Safer design:

1. Generate `eventId` from a stable event/outbox record; **keep the same ID across retries**.
2. Consumers of each queue use `eventId` to deduplicate within their own business logic (for example via a unique constraint).
3. Do not rely solely on `JMSMessageID` for business duplicate detection on resends, as a resent message can carry a new JMS ID.
4. For persistent failures, configure redelivery and DLQs per consumer group, capturing failure context for controlled replay.

Composite destinations simplify fan-out, **without replacing** outbox/inbox patterns, transactional acknowledgments, or recovery strategies.

## 8. Composite destinations vs virtual topics

Both are ActiveMQ Classic routing tools, suited to different topology dynamics.

| Criterion | Composite destination | Virtual topic |
| --- | --- | --- |
| Target list | Client lists in composite name or broker configures static `forwardTo` | Consumer queues can join dynamically via `Consumer.*.VirtualTopic.>` naming |
| Producer sends to | Multi-member composite name or broker-side alias | Logical topic name, typically `VirtualTopic.Orders` |
| Receivers | Queues/topics in the target list | Consumer queues following naming convention |
| Mixing queues and topics | Can mix in the same mapping | Focuses on fan-out from a topic to consumer queues |
| Changing recipient groups | Often requires editing producer code or broker config | Can create a convention-compliant consumer queue without editing mappings |
| Best suited for | Audit taps, wire taps, sending to a small fixed set of targets | Many independent consumer groups changing over time |

**Decision example:** The system always needs one copy for `orders.processing` and one for `orders.audit` ⇒ broker-side composite queue is straightforward. The system has dozens of business teams adding their own subscriber queues, each with multiple workers ⇒ virtual topics are usually a better fit. Avoid stacking both fan-out mechanisms on the same message unless copy counts and network bridges are carefully controlled.

## 9. Security, performance, and observability

### 9.1. Authorization

The producer sends to alias `orders.incoming`, while the broker forwards to `orders.processing`, `orders.audit`, and `orders.notifications`. During deployment:

- Test the principal's **actual SEND permission** on the alias and its effect on forwarded targets, as authorization details across virtual destinations depend on the security plugin and broker version.
- Grant CONSUME permissions separately per group; the order processing service does not need read access to the audit queue.
- Restrict automatic destination creation; prevent typos or arbitrary composites from spawning uncontrolled queues.
- Use TLS, credentials, and audit logging; do not publish sensitive payloads to notification topics simply because fan-out is convenient.

### 9.2. Performance

One send to many targets can multiply **the copies stored/dispatched by the target count**. For instance, fanning out a 32 KB message to 5 persistent queues increases storage pressure and ACK/consumer-state overhead substantially compared to a single queue, even though the broker may optimize payload/reference storage depending on adapter and version.

Metrics to track: **send and receive throughput, `commit()` latency, journal/disk I/O, pending/inflight per queue, per-subscriber backlog, memory/store usage, redeliveries, and DLQs**. If one receiving queue is slow, it can hold back messages and raise disk usage even while other groups keep ACKing.

Depending on version, Classic supports concurrent fan-out options (`concurrentSend`) and resource policies. Those are optimizations with trade-offs in ordering, execution threads, and I/O pressure; benchmark with realistic workloads before enabling.

### 9.3. Post-routing-change test checklist

| Step | Check | Expected |
| --- | --- | --- |
| 1 | Broker loads XML and starts cleanly | No parse/XBean/virtual-destination errors |
| 2 | Producer sends an event with a unique `eventId` | Send/commit behaves as configured |
| 3 | Check enqueue count on each target queue | Each intended queue gets one logical message |
| 4 | Register topic subscriber **before** sending | Subscriber receives the test run's event |
| 5 | With `forwardOnly=true`, inspect source alias queue | No physical copy left to consume on the alias |
| 6 | With `forwardOnly=false`, inspect source alias | Copy is consumable on the original queue |
| 7 | With `filteredDestination`, vary the `region` property | Only the matching branch receives forwarded copies |
| 8 | Intentionally make one consumer roll back | Only that destination/subscription redelivers per policy |
| 9 | Restart broker with un-ACKed persistent messages | Observe recovery behavior per configuration |
| 10 | Simulate producer timeout and retry with the same `eventId` | Consumers do not perform duplicate side effects |

Checks should use a unique `eventId` per test run rather than relying solely on aggregate console totals. If multiple producers run concurrently, record timestamps and destinations to avoid misinterpretation.

## 10. Hands-on exercises

### Exercise 1 — Client-side: distinguishing queues and topics

Construct an `ActiveMQQueue` containing three targets: `billing.queue`, `audit.queue`, and topic `orders.notify`. Create one consumer on each queue and **two** subscribers on the topic.

**Question:** If the producer sends one event while all consumers/subscribers are connected, how many copies does each receive?

**Guided answer:** Use `"billing.queue,audit.queue,topic://orders.notify"`. Each queue receives one logical copy for one consumer in its group to handle; both eligible topic subscriptions can each receive one copy.

### Exercise 2 — Broker-side: wire tap

The producer currently sends only to `orders.incoming`. You need to keep messages on that queue for workers while also copying them to `orders.audit` and topic `orders.events` without changing the producer.

**Requirement:** Configure `compositeQueue` with the appropriate name, list `forwardTo`, and which attribute lets consumers still read `orders.incoming`?

**Guided answer:** `forwardOnly="false"`; declare the audit queue and events topic inside `<forwardTo>`.

### Exercise 3 — Regional filtering

Forward only orders with JMS property `region = 'HN'` to `orders.hn`, while `orders.audit` receives every message. Send two messages: one with `region="HN"`, one with `region="HCM"`.

**Expected:** Audit receives two copies; HN receives only one; HCM does not enter the HN queue. If you only change the JSON body without setting the JMS property, HN receives nothing.

### Exercise 4 — Debugging duplicates

The broker defines alias `orders.incoming` forwarding to `orders.audit`. The client sends to composite `"orders.incoming,orders.audit"` and sees audit receiving two messages with the same `eventId`.

**Question:** Is this a broker storage bug? Where do you fix it?

**Guided answer:** One branch goes directly from client to audit, and the other comes from the broker-side alias. This is a dual fan-out configuration. Either send only to `orders.incoming` or remove the redundant alias/target from the composite string.

### Exercise 5 — ACKs and DLQs

After the producer commits fan-out to processing and audit, the processing consumer commits successfully; the audit consumer rolls back repeatedly until the message moves to the DLQ.

**Question:** Should processing's ACK delete the audit message? Must the producer resend the entire event?

**Guided answer:** No. Consumption/ACK state for each queue is independent. Handle audit/DLQ via controlled retry mechanisms; resending the entire composite unnecessarily can duplicate processing. Use `eventId` for reconciliation and targeted replay.

## 11. References

1. Apache ActiveMQ Classic — [Composite Destinations](https://activemq.apache.org/components/classic/documentation/composite-destinations): commas, `ActiveMQQueue`, combining `queue://` and `topic://`, client-side composites.
2. Apache ActiveMQ Classic — [Virtual Destinations](https://activemq.apache.org/components/classic/documentation/virtual-destinations): `compositeQueue`/`compositeTopic`, `forwardTo`, `forwardOnly`, `filteredDestination`, and XML examples.
3. Apache ActiveMQ Classic — [What is the difference between a Virtual Topic and a Composite Destination?](https://activemq.apache.org/components/classic/documentation/what-is-the-difference-between-a-virtual-topic-and-a-composite-destination): static target-list topologies vs dynamic virtual topics.
4. Apache ActiveMQ Classic — [XBean XML Reference](https://activemq.apache.org/components/classic/documentation/xbean-xml-reference-50): `copyMessage`, `forwardOnly`, and `forwardTo` attributes on composites.
5. Apache ActiveMQ Classic — [How do I create new destinations?](https://activemq.apache.org/components/classic/documentation/how-do-i-create-new-destinations): distinguishing client Destination names from physical broker destinations and auto-create permissions.

> **Remember:** In **ActiveMQ Classic**, client-side composites route using **comma-separated lists**; broker-side composites route using **`virtualDestinationInterceptor` and `forwardTo`**. `forwardOnly` determines whether a copy stays at the source; `filteredDestination` selects forwarding branches by properties. Fan-out lets **one send operation** feed **multiple destinations**, yet producer transactions, per-consumer ACKs, and deduplication still require independent design and testing.
