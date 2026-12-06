# QueueBrowser for Inspecting a Queue Without Consuming Messages

> **Chapter:** Consumer  
> **Scope:** Java/JMS with Apache ActiveMQ Artemis and ActiveMQ Classic.  
> **Objective:** Use `QueueBrowser` to inspect messages waiting in a **queue** without consuming/acknowledging them; understand observation limits when competing consumers exist and know when to switch to broker management tools.

## 1. The Problem: Needing to View Messages Without Stealing Worker Jobs

The `orders.tasks` queue has a backlog. The operations team wants to check whether there are messages with `tenant=vn` and `eventType=OrderCreated`, inspect `JMSMessageID`, business `eventId`, timestamp, and payload type, **without removing messages from the queue**. Opening a `MessageConsumer` and calling `receive()` just to peek could acknowledge the message under `AUTO_ACKNOWLEDGE` or require a rollback to return it to the queue; both cause unnecessary disruption.

JMS provides **`QueueBrowser`** for this use case:

```java
QueueBrowser browser = session.createBrowser(queue);
Enumeration<?> messages = browser.getEnumeration();

while (messages.hasMoreElements()) {
    Message message = (Message) messages.nextElement();
    System.out.println(message.getJMSMessageID());
}
browser.close();
```

`QueueBrowser` provides an **enumeration to view messages** according to the provider's capabilities. Iterating via a browser **does not dequeue messages for processing and does not generate acknowledgments for them**. An actual consumer can still receive those messages afterward.

The boundaries of this behavior are critical:

- A browser **does not lock** the queue or hold messages still for investigation.
- The enumeration **is not guaranteed** to be a consistent point-in-time snapshot.
- If other workers are receiving, acking, rolling back, or messages are expiring, traversal results **can change while reading**.
- A browser is a **selective inspection** tool, not an exact instant counter, full exporter, or business processor.

## 2. Mechanism: How Does a Browser Differ from a Consumer?

```mermaid
flowchart TD
    P[Producer] --> Q[(Queue orders.tasks)]
    Q -->|Browse: view metadata/body, no ack| B[QueueBrowser]
    Q -->|Delivery for processing| C[MessageConsumer]
    C --> H[Business handler]
    H -->|ACK / commit success| Q
    H -->|Rollback / connection lost| R[Redelivery per policy]
    R --> Q
```

The diagram illustrates **two logical access paths** to a queue; the ACK arrow indicates the broker recording delivery outcomes, not ACK generating new messages. When the broker delivers a message to a `MessageConsumer`, it is governed by acknowledgment/transaction rules. With `QueueBrowser`, the application only iterates over visible information and is not responsible for ACKing viewed messages.

| Aspect | `QueueBrowser` | `MessageConsumer` |
| --- | --- | --- |
| Creation | `session.createBrowser(queue)` | `session.createConsumer(queue)` |
| Fetching data | `getEnumeration()` → `Enumeration` | `receive()`, `receive(timeout)`, `MessageListener` |
| Is the message consumed by this call? | **No** | **Yes**: delivered to the consumer for processing |
| Auto-ACKed by viewing? | **No** | Depends on acknowledgment mode/transaction |
| Filtering via JMS selector | Yes: `createBrowser(queue, selector)` | Yes: `createConsumer(queue, selector)` |
| Usable on topics with this API? | **No**: takes a `Queue` | Consumer supports queues or topics |
| Used to build message-processing workers? | No | Yes |
| Is it a consistent queue snapshot? | Not guaranteed by JMS standard | Not applicable; this is a delivery stream |

A browser can retrieve message copies containing JMS headers, properties, and bodies. In production environments, however, **reading metadata only** is usually safer and lighter than opening large bodies or sensitive data.

### 2.1. Key Methods

| Method | Purpose | Points to know |
| --- | --- | --- |
| `Session.createBrowser(Queue)` | Creates a browser for a queue | Queue may need to exist or be auto-created per broker |
| `Session.createBrowser(Queue, String)` | Creates a browser with a JMS selector | Selector filters headers/properties, does not query JSON bodies |
| `QueueBrowser.getEnumeration()` | Obtains an `Enumeration` of viewable messages | Not by default a snapshot or exact count |
| `QueueBrowser.getQueue()` | Gets the queue object being browsed | Useful for verifying the right destination is inspected |
| `QueueBrowser.getMessageSelector()` | Reads back the configured selector | May be `null` if no selector is used |
| `QueueBrowser.close()` | Releases browser resources | Does not ack or delete viewed messages |

Core example:

```java
Queue queue = session.createQueue("orders.tasks");

QueueBrowser browser = session.createBrowser(
        queue,
        "eventType = 'OrderCreated' AND region = 'VN'");

try {
    System.out.println("Queue: " + browser.getQueue().getQueueName());
    System.out.println("Selector: " + browser.getMessageSelector());

    Enumeration<?> enumeration = browser.getEnumeration();
    int displayed = 0;

    while (enumeration.hasMoreElements() && displayed < 20) {
        Message message = (Message) enumeration.nextElement();
        System.out.printf("id=%s, eventId=%s%n",
                message.getJMSMessageID(),
                message.getStringProperty("eventId"));
        displayed++;
    }
} finally {
    browser.close();
}
```

Here, capping **20 displayed messages** only limits the volume the application prints; it does not guarantee the broker filter scans no further or that `hasMoreElements()` always returns immediately. If you need pagination, global timeouts, or exact statistics on large queues, use appropriate management APIs/consoles instead of treating `Enumeration` like a database query.

## 3. What Is Visible When the Queue Is Changing?

Suppose there are four messages at the start:

```text
Time t0:            Queue = [M1, M2, M3, M4]
                    Browser opens enumeration
Time t1:            Worker A receives M1; M2 expires
Time t2:            Producer sends M5
Time t3:            Browser continues nextElement()
```

No JMS rule forces the enumeration to return **exactly** `[M1, M2, M3, M4]` from `t0` or `[M3, M4, M5]` from `t3`. The provider may or may not see changing messages during traversal, depending on dispatch, paging, and fetch timing.

Key things to remember:

1. **The browser holds no business locks.** Other workers continue processing while you inspect.
2. Messages **delivered to a consumer but not yet ACKed** may or may not appear, depending on how the broker/provider structures queues and enumerations; never take absence as proof a message is finished.
3. New messages arriving after `getEnumeration()` may or may not appear. `hasMoreElements() == false` **does not** mean the queue is permanently empty.
4. Expired messages, DLQ moves, ACKs by other consumers, or active redeliveries cause results to fluctuate.
5. Queues may contain messages with priorities, scheduled delivery times, or message groups; the browser's listing order **is not a guarantee of business processing order** across multiple consumers.

Hence, "I browsed 50 messages" should be understood as **"I observed 50 messages in this traversal"**, not as `messageCount = 50` on the broker.

### 3.1. Relation to Prefetch and Delivering

ActiveMQ Classic uses **prefetch**; Artemis uses **consumer window/credits** and **delivering/in-flight** message tracking. The broker may already have issued messages to a consumer before handler code finishes processing; a browser will not necessarily see all messages in that state.

When diagnosing a backlog, cross-check:

- **Waiting/pending** message count on the queue via broker metrics.
- **Delivering/in-flight** message count and consumer count.
- **Scheduled**, expired, or DLQ messages.
- Enqueue rate, dequeue/ack rate, and oldest message age if provided by the broker.

An empty enumeration does not prove the producer didn't send; messages could sit in a consumer's buffer, already be ACKed, expired, or fail to match the selector.

## 4. Selectors to Inspect the Right Message Group

`QueueBrowser` supports the same **JMS message selector** concept as consumers:

```java
QueueBrowser browser = session.createBrowser(
        queue,
        "eventType = 'OrderCreated' AND region = 'VN' AND retryCount >= 2");
```

Selectors filter **JMS headers and typed properties** set by the producer. They **do not** search inside a JSON body:

```json
{
  "eventType": "OrderCreated",
  "region": "VN",
  "retryCount": 3
}
```

Having only a JSON body like above is insufficient for a selector to work. The producer must set properties:

```java
TextMessage message =
        session.createTextMessage("{\"eventType\":\"OrderCreated\"}");

message.setStringProperty("eventType", "OrderCreated");
message.setStringProperty("region", "VN");
message.setIntProperty("retryCount", 3);

producer.send(message);
```

Then selector `retryCount >= 2` performs a **numeric** comparison without parsing JSON. If the producer uses `setStringProperty("retryCount", "3")`, the numeric comparison above does not have an equivalent contract; standardize property types across producers.

### 4.1. Useful Selector Patterns

| Need | Selector | Note |
| --- | --- | --- |
| View one event type | `eventType = 'OrderCreated'` | `eventType` must be a message property |
| Isolate a tenant | `tenant = 'vn-retail'` | Does not replace broker ACLs |
| View messages with retry ≥ 2 | `retryCount >= 2` | App-set retry count differs from broker delivery count |
| Read messages by priority | `JMSPriority >= 7` | `JMSPriority` is a standard header |
| View messages having a property | `eventId IS NOT NULL` | Checks property presence/value only, does not read JSON |
| Combined conditions | `eventType = 'OrderCreated' AND region = 'VN'` | Supports `OR`, `IN`, `LIKE` per selector syntax |

JMS selectors are a SQL-92 expression subset using **three-valued logic**. A missing property is not implicitly treated as an empty string: many expressions evaluate to `UNKNOWN` and fail the filter. Test messages with missing properties, null properties (if permitted), and mismatched types separately.

**Do not** use selectors as tenant security boundaries. A user with broad browse permission on a queue can change the selector to view other messages. Access must be restricted via broker security/destination permissions.

## 5. Hands-On: Proving Browse Does Not Remove Messages from the Queue

This test uses the **Artemis JMS client** speaking **Core protocol** to an Apache ActiveMQ Artemis broker. We will:

1. Create a `TemporaryQueue` scoped only to the test connection, without touching business queues.
2. Send **three** messages with distinct business `eventId` values.
3. Traverse using `QueueBrowser` with a selector, expecting **two** messages.
4. Close the browser and create a **MessageConsumer without a selector**.
5. Receive all **three** messages. If browsing had actually removed messages, this step would come up short.

This lab has no competing workers and no concurrent publishers during the browse, allowing strict ID set checks. These conditions **do not apply** to live queues in production.

### 5.1. Maven Dependency

The example uses Java 17 and Artemis **2.50.0** with `javax.jms`:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.artemis</groupId>
        <artifactId>artemis-jms-client</artifactId>
        <version>2.50.0</version>
    </dependency>
</dependencies>
```

Starting from Artemis 2.50.0, Artemis's Maven groupId moved to `org.apache.artemis`; for older releases, verify the dependency for your version. The example uses `javax.jms`; if your application uses `jakarta.jms`, pick the corresponding Artemis `artemis-jakarta-client` and update all imports. For ActiveMQ Classic 5.x, use `org.apache.activemq:activemq-client` and `org.apache.activemq.ActiveMQConnectionFactory`; JMS `QueueBrowser` semantics remain the same, while protocol/broker implementations differ.

The lab Artemis broker needs a Core listener at `tcp://localhost:61616`. If authentication is enabled, provide an account via `ARTEMIS_USER` and `ARTEMIS_PASSWORD` environment variables with necessary create/browse/consume permissions in the lab. Never hard-code passwords in source code.

### 5.2. Complete Java Code

```java
import javax.jms.Connection;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.QueueBrowser;
import javax.jms.Session;
import javax.jms.TemporaryQueue;
import javax.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.Enumeration;
import java.util.HashSet;
import java.util.Set;

public final class QueueBrowserProbe {
    private static final String SELECTOR =
            "eventType = 'OrderCreated' AND region = 'VN'";

    private static void require(boolean ok, String message) {
        if (!ok) throw new IllegalStateException(message);
    }

    private static void publish(Session session,
                                MessageProducer producer,
                                String eventId,
                                String region,
                                String eventType) throws JMSException {
        TextMessage message = session.createTextMessage(
                "{\"eventId\":\"" + eventId + "\"}");
        message.setStringProperty("eventId", eventId);
        message.setStringProperty("region", region);
        message.setStringProperty("eventType", eventType);
        producer.send(message);
    }

    public static void main(String[] args) throws Exception {
        String brokerUrl = args.length == 0
                ? "tcp://localhost:61616"
                : args[0];

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        String user = System.getenv("ARTEMIS_USER");
        String password = System.getenv("ARTEMIS_PASSWORD");
        Connection connection = user == null
                ? factory.createConnection()
                : factory.createConnection(user, password);

        try {
            // One Session used sequentially on the main thread.
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            TemporaryQueue queue = session.createTemporaryQueue();
            MessageProducer producer = session.createProducer(queue);

            publish(session, producer,
                    "evt-vn-1", "VN", "OrderCreated");
            publish(session, producer,
                    "evt-us-1", "US", "OrderCreated");
            publish(session, producer,
                    "evt-vn-2", "VN", "OrderCreated");

            // Connection ready for actual consumption after browsing.
            connection.start();

            QueueBrowser browser =
                    session.createBrowser(queue, SELECTOR);

            Set<String> browsedIds = new HashSet<>();
            try {
                System.out.println(
                        "Browser selector: " + browser.getMessageSelector());

                Enumeration<?> enumeration = browser.getEnumeration();
                while (enumeration.hasMoreElements()) {
                    Message message = (Message) enumeration.nextElement();

                    String id = message.getStringProperty("eventId");
                    require(id != null, "Message missing eventId");
                    require(browsedIds.add(id),
                            "Duplicate ID during browse: " + id);

                    System.out.printf(
                            "BROWSE: eventId=%s, JMSMessageID=%s%n",
                            id, message.getJMSMessageID());
                }
            } finally {
                browser.close();  // Closes browser only, does not ACK messages.
            }

            require(browsedIds.equals(
                    Set.of("evt-vn-1", "evt-vn-2")),
                    "Unexpected browsed message set: " + browsedIds);

            // Use a real consumer without selector to prove queue is intact.
            MessageConsumer consumer = session.createConsumer(queue);
            Set<String> consumedIds = new HashSet<>();

            try {
                for (int i = 0; i < 3; i++) {
                    Message received = consumer.receive(5_000);
                    require(received != null, "Missing message #" + (i + 1));

                    String id = received.getStringProperty("eventId");
                    require(consumedIds.add(id),
                            "Consumer received duplicate ID: " + id);
                    System.out.println("CONSUME: " + id);
                }
            } finally {
                consumer.close();
            }

            require(consumedIds.equals(
                    Set.of("evt-vn-1", "evt-us-1", "evt-vn-2")),
                    "Messages missing after browse: " + consumedIds);

            System.out.println("PASS: browse 2, consume 3");
            producer.close();
        } finally {
            connection.close();  // Closes session and deletes temporary queue.
        }
    }
}
```

The test data uses fixed IDs so it does not depend on dispatch ordering; `Set` is used to compare sets. The producer sends to a queue with only one test connection and **no active real consumer** while browsing. The browser selector must match `evt-vn-1` and `evt-vn-2`; the selectorless consumer must receive `evt-us-1` as well.

Logically expected output (line order may vary):

```text
Browser selector: eventType = 'OrderCreated' AND region = 'VN'
BROWSE: eventId=evt-vn-1, JMSMessageID=ID:...
BROWSE: eventId=evt-vn-2, JMSMessageID=ID:...
CONSUME: evt-vn-1
CONSUME: evt-us-1
CONSUME: evt-vn-2
PASS: browse 2, consume 3
```

**Verification value:** after browsing and `browser.close()`, we still read all three messages with the consumer. The browser performed no acknowledgment/commit to "delete on our behalf". When the real consumer calls `receive()` under `AUTO_ACKNOWLEDGE`, acknowledgment belongs to the **consumer**, not the browser.

**Lab limitation:** `TemporaryQueue` is automatically deleted when the connection closes, so it is unsuitable for testing persistence or recovery across restarts. Do not extrapolate an enumeration returning exactly two IDs in an isolated environment into a snapshot guarantee when a queue has concurrent producers/consumers.

## 6. When Inspecting a Persistent Queue on an Artemis Broker

To inspect a fixed queue instead of a temporary queue, pre-configure an ANYCAST queue:

```xml
<!-- Fragment inside <addresses> of Artemis broker.xml -->
<address name="lab.inspect.orders">
    <anycast>
        <queue name="lab.inspect.orders" durable="true"/>
    </anycast>
</address>
```

Replace `TemporaryQueue` in the application with:

```java
javax.jms.Queue queue = session.createQueue("lab.inspect.orders");
QueueBrowser browser = session.createBrowser(queue);
```

`session.createQueue(name)` first creates a **JMS Queue handle object**; the physical queue must already exist or be auto-created by the broker per configuration and permissions. This code **is not** a promise that the broker created a durable queue.

In Artemis, a queue resides under an **address** with a routing type; use the actual queue name when browsing. Do not take a MULTICAST topic name, create a `Queue` with that string, and assume you are viewing all topic subscribers. Each topic subscription may bind to its own queue, and inspecting subscriptions requires identifying the exact queue/management capability of the broker.

### 6.1. Browse Permissions in Artemis

Artemis supports destination-related permissions such as `browse`, `consume`, `send`, and queue create/delete permissions. In RBAC environments, an inspection account should only have **view permission** on the exact queue to inspect, without granting broad processing or create/delete permissions unnecessarily.

Illustrative configuration fragment:

```xml
<!-- Fragment inside <security-settings> of broker.xml -->
<security-setting match="lab.inspect.orders">
    <permission type="browse" roles="queue-auditors"/>
</security-setting>
```

This is **not a complete security configuration**: replacing an existing security setting while omitting other permissions can disrupt business producers/consumers. In real usage, integrate this permission into the active policy for the address, create the corresponding role/user, and verify on **the exact Artemis version** that the browser account can read without consuming/deleting messages.

Do not reuse business service credentials for inspection tools if separation of duties is desired. When personal data is present, body browse permissions must be governed as strictly as raw data read access.

## 7. Which Fields Should You Inspect? Avoid Accidentally Exposing Data

A browser is most useful when printing only the metadata needed for investigation:

```java
Message m = (Message) enumeration.nextElement();

System.out.println("messageId = " + m.getJMSMessageID());
System.out.println("correlationId = " + m.getJMSCorrelationID());
System.out.println("businessEventId = " + m.getStringProperty("eventId"));
System.out.println("type = " + m.getJMSType());
System.out.println("timestamp = " + m.getJMSTimestamp());
System.out.println("priority = " + m.getJMSPriority());
System.out.println("redelivered = " + m.getJMSRedelivered());
```

| Field | Question it helps answer | Limitation |
| --- | --- | --- |
| `JMSMessageID` | Which message at the provider level? | Does not replace business event ID for cross-retry dedup |
| `JMSCorrelationID` | Which request/trace is it tied to? | Present only if set appropriately by producer |
| `JMSTimestamp` | What send time did the provider record? | Not synonymous with when the business event occurred |
| `JMSExpiration` | Is the message still valid? | Can change during browse; does not pin the message |
| `JMSPriority` | Does it have an unusual priority? | Does not guarantee global order across queues/consumers |
| `JMSRedelivered` | Any indication the message was redelivered? | Does not describe full retry history |
| `JMSXDeliveryCount` if supported by provider | Hints at delivery attempt count | May not accurately reflect business history; requires provider understanding |
| `eventId`/`tenant`/`eventType` | Verifies application contract | Must be set as properties by producer |

**Note:** Reading `TextMessage.getText()` or `BytesMessage` bodies can consume memory and network bandwidth, leak PII into logs, and trigger loading large payloads from disk/paging. By default, inspect only headers/properties and cap message count, access duration, and authorized users. If reading bodies is necessary, mask sensitive fields, limit size, and do not log verbatim to centralized logging.

### 7.1. A Browser Cannot Edit or Replay Messages

Although `Enumeration` returns `Message` objects, modifying properties/headers on an object **is not** a command to update the message stored in the broker. Messages received from a broker are typically read-only per JMS; there is also no "browse then commit to delete viewed items" API.

To process a message: use `MessageConsumer`; to move queues or reprocess messages independently: apply controlled **broker management/move/replay mechanisms**, do not treat `QueueBrowser` as a mutation API.

## 8. When Is QueueBrowser Unsuitable?

### 8.1. Do Not Use to Count Queues Accurately

Error-prone pattern:

```java
int count = 0;
Enumeration<?> e = browser.getEnumeration();
while (e.hasMoreElements()) {
    e.nextElement();
    count++;
}
System.out.println("Queue depth = " + count);  // Not guaranteed accurate.
```

The `count` is only the number of elements returned during that enumeration pass. With active producers/consumers, it does not replace broker queue-depth metrics. Even a seemingly empty queue can still have messages in-flight/prefetched, scheduled, or in other states.

To monitor queue depth, use Artemis Console/JMX/management APIs or Classic JMX/console; review definitions of **message count**, **delivering count**, **scheduled count**, and metric scopes for each product/version.

### 8.2. Do Not Use as a Polling Loop to Detect New Work

Do not write:

```java
while (true) {
    Enumeration<?> e = browser.getEnumeration();
    if (e.hasMoreElements()) {
        // Saw message, now do business work...
    }
}
```

This is not a real consumer, lacks proper ACK, flow control/transactions, and easily generates heavy polling load. If the goal is processing messages, use `MessageConsumer.receive(timeout)` or `MessageListener`; if diagnostics are needed, run bounded conditional browses in short, managed tasks.

### 8.3. Do Not Use to Export Entire Large Queues

A browser can force the broker to read many messages from journal/page stores and stream payloads over the network. Risks when queues are large or paging:

- Increased disk I/O and network traffic, impacting real producers/consumers.
- Long-running enumeration while data mutates produces an inconsistent export.
- Client retains many `Message` objects, causing heap pressure/GC.
- Large messages or sensitive binary payloads are inappropriate for logging.
- No standard JMS pagination/snapshot guarantee to resume scans via a durable cursor.

If you need to export data for backup, forensics, or migration, choose broker-supported **export/backup/management** mechanisms with proper permissions and snapshots. `QueueBrowser` is for **sample inspection**, not backup.

### 8.4. Do Not Browse Topics with `QueueBrowser`

`QueueBrowser` only accepts a `Queue`. A topic can have multiple subscriptions, each with its own storage state; there is no "single list of topic messages" in standard JMS `QueueBrowser` semantics. To investigate a durable subscription on Artemis, identify the underlying subscription queue and use authorized management capabilities; on Classic, follow its specific subscription/persistence model.

### 8.5. Does Not Replace DLQ and Redelivery Policies

Viewing a failed payload does not mean the error is fixed. Poison messages require handler error classification, bounded retries, DLQ/quarantine, and controlled reprocessing. A browser helps **spot symptoms** on queues/DLQs, but it does not automatically move, ACK, or fix messages.

## 9. Procedure for Investigating a Growing Queue Backlog

Suppose `orders.tasks` grows from 5,000 to 80,000 messages, yet the consumer team claims there are no errors.

1. **Read metrics first:** enqueue/dequeue/ack rates, consumer count, delivering/in-flight, queue depth, and oldest message age. If the queue changes rapidly, record snapshot timestamps.
2. **Use a narrow selector:** browse up to a bounded number of messages matching the `eventType`/`tenant` of interest, printing `JMSMessageID` and `eventId`. Avoid reading full bodies immediately.
3. **Compare timestamps:** compare `JMSTimestamp` (when provider recorded send) with business `occurredAt` (if set as a property) to tell upstream delay from broker/consumer delay.
4. **Verify states:** are messages near expiration, redelivered, scheduled, delivering to another consumer, or in DLQ?
5. **Trace to handler:** use `eventId` to correlate producer/consumer logs; do not substitute `JMSMessageID` for business ID when retries can create new messages.
6. **Stop inspecting:** call `browser.close()` and release resources; if messages need moving or handling, use dedicated authorized tooling and documented operational procedures.

Do not place a `QueueBrowser` directly into a cron job scanning an entire queue every few seconds. Use metrics/JMX for **continuous monitoring**, and bounded browsing for **detailed diagnostics of a subset of messages**.

## 10. Comparing ActiveMQ Classic and Artemis When Browsing

Both brokers provide JMS `QueueBrowser`, though **internal implementations differ**:

| Checkpoint | ActiveMQ Classic | ActiveMQ Artemis |
| --- | --- | --- |
| Standard Java API | `javax.jms.Session.createBrowser` in Classic 5.x; choose matching API in Classic 6.x | `javax.jms` with `artemis-jms-client`; `jakarta.jms` with `artemis-jakarta-client` |
| Typical factory class | `org.apache.activemq.ActiveMQConnectionFactory` | `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory` |
| Native wire protocol | OpenWire | Artemis Core |
| Internal coordination | Dispatch/prefetch, KahaDB/JDBC store per config | Address/queue, consumer window/credits, journal/paging |
| Management observability | Classic Web Console/JMX (`QueueViewMBean`) | Artemis Console/JMX/management queue controls |
| What to verify | What does the browser see alongside prefetch/consumers and selectors? | What does the browser see alongside delivering/paging messages and selectors? |

Do not use browsed message counts to benchmark queue depth between the two products. Every test needs identical load and broker-level metric cross-checks.

If an application relies purely on standard JMS APIs, the client/provider can be swapped by version. Even so, a working browse test on Classic **does not prove** timing, paging, ACL, and statistics behavior will be identical on Artemis.

## 11. Acceptance Test Matrix

| Case | Setup | Expected |
| --- | --- | --- |
| B1: non-destructive browse | Send 3 messages, browse 2 with selector, then consume all | Browse sees 2; consumer still receives all 3 |
| B2: selector ignores body | Put `eventType` only in JSON body, no property set | Selector does not match as hoped |
| B3: typed selector | `retryCount` as integer property, query `>= 2` | Matches only messages with valid property |
| B4: multiple browsers | Two browsers inspect same lab queue with no consumer | No message removed, no ACK; observation per provider |
| B5: competing consumer | Worker receives/ACKs while browser iterates | Enumeration may be inconsistent with open-time state |
| B6: close browser | Close browser before consuming | Messages stay in queue if unconsumed |
| B7: unauthorized queue | User lacks browse permission | Broker rejects per policy without implicit consume rights |
| B8: large queue | Enable paging/simulate load | Cap query, record latency and I/O impact |
| B9: expiring message | Send message with very short TTL | May not appear during browse; do not infer successful processing |

**Best PASS evidence for B1:** cross-check **sets of business IDs** sent, browsed, and consumed on a lab queue isolated from all other workers. In production, you cannot assert a fixed result set if traffic continuously mutates.

### 11.1. Common Errors

| Symptom | Check first |
| --- | --- |
| `getEnumeration()` is empty | Queue name, selector/property types, browse permission, actual queue, in-flight/prefetch, TTL |
| Browser sees fewer than console metric | Enumeration is not a snapshot; messages may be delivering/scheduled/paged; metrics have different scopes |
| Access denied | Artemis `browse` permission, authentication, destination permissions, and auto-create policy |
| Browse works but reading body fails | Message type is not `TextMessage`; large/binary body; client/protocol mapping |
| Browser scans too slowly | Journal/paging, huge backlog, broad selector, broker/client bandwidth |
| Browser cannot "delete broken message" | Not a browser function; use a consumer or authorized management operation |
| Real producers/consumers slow down during audit | Scanning too many messages, large payloads, disk/network/heap contention |

## 12. Checklist When Adding QueueBrowser to Internal Tooling

- [ ] Use only for `Queue`; confirm exact **physical queue** name on the broker.
- [ ] Document that browser is read-only; never ACKs/commits/deletes viewed messages.
- [ ] Target selectors on **JMS headers/properties**; do not expect JSON body filtering.
- [ ] Cap displayed message count, logged fields, and body read permissions.
- [ ] Never use enumeration as a queue count, snapshot/export, or message-processing loop.
- [ ] Use a dedicated browse role on the broker; do not grant unnecessary consume/manage rights.
- [ ] Wrap `browser.close()` in `try/finally` and close connections per lifecycle owner.
- [ ] Never use a single `Session`/`JMSContext` concurrently from multiple threads.
- [ ] When investigating backlogs, compare with broker metrics: waiting, delivering, scheduled, redelivery/DLQ.
- [ ] Test against actual broker/client/versions, especially prefetch, paging, and concurrent traffic.
- [ ] If inspecting a live business queue, remember other workers can still receive/delete messages mid-browse.

## 13. Self-Check Questions

1. Why is `QueueBrowser.getEnumeration()` not equivalent to `MessageConsumer.receive()`?
2. If a browser sees 100 messages, can you report "the queue currently has exactly 100 messages"?
3. Why does selector `eventType = 'OrderCreated'` fail to match when `eventType` is only inside the JSON body?
4. Do two browsers opened on the same queue "split work" like two competing consumers?
5. After `browser.close()`, are viewed messages ACKed or deleted?
6. Why might a browser not see messages that are still being processed by another consumer?
7. When a queue holds millions of messages and is paging, what are the risks of using `QueueBrowser` to export the whole queue?
8. When separating a read-only audit role on Artemis, which permission should you check?
9. Can `QueueBrowser` directly inspect all messages in topic `orders.events`?

**Hints:** (1) browse is inspection, receive is delivery for processing; (2) no, no consistent snapshot; (3) selectors filter headers/properties only; (4) no; (5) no; (6) dispatch/prefetch/delivering and timing; (7) I/O, memory, unstable results; (8) `browse`; (9) not via the JMS QueueBrowser API—must inspect subscription queues/management.

## 14. Reference Documentation

- [Java EE 7 JMS API — `QueueBrowser`](https://docs.oracle.com/javaee/7/api/javax/jms/QueueBrowser.html): contract for `getEnumeration()`, `getMessageSelector()`, `getQueue()`, and `close()`.
- [Java EE 7 JMS API — `Session`](https://docs.oracle.com/javaee/7/api/javax/jms/Session.html): `createBrowser`, selectors, and session management.
- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/): queue browsing rules, acknowledgment, and selector specification.
- [Apache ActiveMQ Artemis — Security](https://artemis.apache.org/components/artemis/documentation/latest/security.html): destination permissions, including `browse`.
- [Apache ActiveMQ Artemis — Management](https://artemis.apache.org/components/artemis/documentation/latest/management.html): means to observe message counts, consumers, and queues at the broker layer.
- [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): address/queue and routing types, helping identify the right queue to browse.

> **Remember:** `QueueBrowser` solves one exact problem: **viewing currently observable messages in a queue without consuming/acking them**. Enumeration **is not a consistent snapshot**. Use selectors and scope limits to inspect subsets of messages; use broker metrics/management for operational figures, and use `MessageConsumer` when messages actually need to be processed.
