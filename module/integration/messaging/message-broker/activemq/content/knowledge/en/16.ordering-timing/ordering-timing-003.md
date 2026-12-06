# Message Groups with JMSXGroupID and Distribution by Business Key

> **Chapter:** Ordering and Timing  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — ActiveMQ Classic and Artemis in asynchronous messaging via queues/topics and JMS, with acknowledgments, transactions, redelivery, DLQ, and reliable operations.  
> **Lesson Focus:** How to bind messages with the **same business key** to a **message group** via `JMSXGroupID`, how the broker assigns group ownership to consumers, the role of `JMSXGroupSeq`, and how to verify ordering boundaries, load balancing, failover, and rebalancing on Artemis.

## 1. Problem: Wanting Parallelism Across Orders but Sequential Processing Within Each Order

Suppose the Order service emits events for multiple orders:

```text
ORD-101: Created(1) -> Paid(2) -> Shipped(3)
ORD-202: Created(1) -> Paid(2) -> Cancelled(3)
ORD-303: Created(1) -> Paid(2) -> Shipped(3)
```

Having three consumers read `orders.lifecycle` increases throughput, but without grouping, the `Paid` message could reach worker B and complete before worker A finishes processing `Created` for the **same ORD-101**.

Set **`JMSXGroupID = "tenant-A:ORD-101"`** on all events of order ORD-101. The broker binds this group to a single consumer so its events are processed **sequentially within that consumer's Session**, while other orders can go to other consumers:

```mermaid
flowchart LR
    P["Producer: Order Service"] --> Q["Single queue: orders.lifecycle"]
    Q --> G1["Group tenant-A:ORD-101"]
    Q --> G2["Group tenant-A:ORD-202"]
    Q --> G3["Group tenant-A:ORD-303"]
    G1 --> A["Consumer A / JVM A"]
    G2 --> B["Consumer B / JVM B"]
    G3 --> A
```

The diagram shows **one possible outcome**, not a promise that the broker always splits groups in that exact layout. The most important property is *sticky assignment*: whichever consumer currently owns a group, subsequent messages in that group prefer that consumer **until ownership is released or reset**.

**Distinguish three goals:**

| Goal | Appropriate Tool | How Far Does Message Grouping Guarantee? |
|---|---|---|
| Split work across multiple processes | Multiple consumers on one queue | **Different groups** can run in parallel |
| Keep per-key affinity and ordering | `JMSXGroupID` + sequential Session processing | Same group generally goes to the **same consumer** while assignment is stable |
| Exactly-once business effect, strict DB ordering | Idempotency, business version checks, DB transactions | **Not** guaranteed by the broker through `JMSXGroupID` alone |

**There is no need to create one queue per orderId.** A single queue with multiple groups suffices for straightforward cases, reducing the number of destinations to administer.

## 2. Ownership Mechanism When the Broker Dispatches Messages

### 2.1. Grouping Steps

When the broker prepares to dispatch a message from a queue, it inspects the **String property `JMSXGroupID`**:

1. If there is no group ID, the message follows the queue's normal dispatch rules.
2. If the group ID has no owning consumer yet, the broker selects an eligible consumer and records the **group → owner** mapping.
3. Subsequent messages in the same group are routed to that owner rather than round-robining across consumers per message.
4. When the owner closes its consumer or loses connection, the broker can reassign the group to another consumer.
5. The producer can explicitly **close the group** by sending a message with the same `JMSXGroupID` and a negative `JMSXGroupSeq`; future messages for that group can be reassigned.

```mermaid
stateDiagram-v2
    [*] --> Unowned: groupId not yet seen
    Unowned --> OwnedByA: Dispatch first message to A
    OwnedByA --> OwnedByA: Next messages in same group
    OwnedByA --> Unowned: A closes/disconnects or closes group
    Unowned --> OwnedByB: Select B for new message
    OwnedByB --> OwnedByB: Continue affinity
```

This is a **relationship between a queue and a consumer**, not a version of order data. If a producer publishes to **two different queues** (multicast, virtual topic), each queue has its **own** set of consumers and group ownership; `JMSXGroupID` does not make two queues share one owner.

### 2.2. `JMSXGroupID` Is a String Property, Not a JMS Destination

How to send using Jakarta Messaging:

```java
TextMessage event = context.createTextMessage(json);
event.setStringProperty("JMSXGroupID", tenantId + ":" + orderId);
context.createProducer().send(context.createQueue("orders.lifecycle"), event);
```

- The property name must be exactly **`JMSXGroupID`** with uppercase `ID`.
- The value must be a string representing the **same business key** across the entire message sequence.
- Set the property **before sending**. Do not generate a different random UUID for each message of the same order.
- A JMS `Message` also has `JMSXGroupSeq`, but omitting this property **does not prevent grouping**. The group ID is what acts as the ownership key.

With the **Artemis Core API** (not using JMS), the corresponding property name is **`_AMQ_GROUP_ID`**. Do not copy the Core property name straight into a JMS example and expect the broker to treat it like `JMSXGroupID`.

### 2.3. What `JMSXGroupSeq` Does — and Does Not Do

```java
message.setStringProperty("JMSXGroupID", "tenant-A:ORD-101");
message.setIntProperty("JMSXGroupSeq", 2);
```

`JMSXGroupSeq` is a sequence value **set by the producer** if you wish to describe an event sequence; it is **not a message reorderer**. The broker does not wait for seq=1 to arrive before accepting seq=2 just because it sees the number 2.

The use with special grouping semantics is a **negative value**, for example:

```java
TextMessage closing = context.createTextMessage("GROUP_END");
closing.setStringProperty("JMSXGroupID", "tenant-A:ORD-101");
closing.setIntProperty("JMSXGroupSeq", -1);
producer.send(queue, closing);
```

This message closes the group; messages arriving **after the group actually closes** with that ID may be assigned to a new consumer. **There is no guarantee it will switch to a different consumer**—the broker can pick the old owner again if it is still available.

**Avoid confusion:** `JMSXGroupSeq=3` does not prove messages seq=1/2 were committed by the consumer. To detect gaps, duplicates, or out-of-order business events, add a field like `aggregateVersion` to the contract and verify it in the database.

### 2.4. Notifying the Consumer of the First Message

In ActiveMQ **Classic**, the broker provides the boolean property `JMSXGroupFirstForConsumer` to indicate the first message of a group arriving at a consumer after ownership is created or transferred.

With **Artemis**, to receive this notification you must **enable `group-first-key`** on the queue (or as a default in address settings). When enabled, the broker attaches a boolean property under the chosen key, e.g. `JMSXGroupFirstForConsumer=true`.

Application reads it as:

```java
boolean firstForThisConsumer =
        message.propertyExists("JMSXGroupFirstForConsumer")
        && message.getBooleanProperty("JMSXGroupFirstForConsumer");

if (firstForThisConsumer) {
    // If an in-memory cache is tied to the group: refresh/reload from DB.
}
```

This flag is **not** `JMSXGroupSeq == 1`, nor is it evidence that this is the first business event of an order. It is a marker for the **assignment of the group to a consumer**. After a disconnect/reconnect or rebalance, the flag can appear again for the same group on another consumer.

## 3. Designing Group Keys by Business Entity

### 3.1. Choose a Key Narrow Enough for Parallelism, Broad Enough for Ordering

| `JMSXGroupID` Choice | Result | Assessment |
|---|---|---|
| `orderId`, e.g. `ORD-101` | Events of the same order enter one group | Good when orderId is globally unique across the system |
| `tenantId + ":" + orderId` | Prevents key collisions between tenants with the same orderId | Good for multi-tenant systems |
| `customerId` | All orders for the same customer are forced into one group | Can cause a **hot group** if per-customer ordering is unnecessary |
| `eventId` (different ID per event) | Every message gets a new group, losing per-order affinity | **Wrong** if per-orderId ordering is wanted |
| `"ALL_ORDERS"` | Every message is funneled into one group | Virtually eliminates horizontal scaling |
| Random hash on each send | Messages for the same order can land in different groups | Breaks stability |

In this example, the convention is `groupId = "tenant-demo:ORDER-" + orderNo` and the producer **reuses that exact string** for every event of the same order.

Do not use `JMSMessageID` as a group ID: that is a physical message ID generated by the provider, differing across sends. `JMSXGroupID` must be formed from a **business entity or partition key**, not a per-delivery ID.

### 3.2. Per-Key Ordering Does Not Mean System-Wide Ordering

Producer A emits `Created` and producer B emits `Paid` for the same order on two connections without coordination. If `Paid` reaches the broker first, grouping preserves the order **the queue sees**, without knowing on its own that business logic expects `Created` first.

Similarly:

- A grouped queue does **not** synchronize transactions across different producers.
- Priority, scheduled delivery, redelivery, expiry, network bridges, and failover can alter the observed order.
- `JMSXGroupID` does not eliminate duplicates during retries.
- Queue **dispatch/receive** order differs from **DB commit** timing if a worker offloads work to another thread and ACKs early.
- Services receiving **different copies on different queues** can complete in different orders.

**Proper design:** Producers manage emission order per aggregate and version number; consumers process each group sequentially, ACK after completion, and the database verifies `aggregateVersion`.

### 3.3. Version Checks to Prevent State Regression

Example projection table:

```sql
CREATE TABLE order_projection (
    tenant_id VARCHAR(80) NOT NULL,
    order_id VARCHAR(80) NOT NULL,
    last_version BIGINT NOT NULL,
    state VARCHAR(30) NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);

-- For an order currently at last_version = 1, accept only the next version:
UPDATE order_projection
   SET state = :next_state, last_version = :incoming_version
 WHERE tenant_id = :tenant_id AND order_id = :order_id
   AND last_version = :incoming_version - 1;
```

If `UPDATE` affects 0 rows, do not blindly ACK as success: you must distinguish **duplicate** (`incoming_version <= last_version`), **gap** (`incoming_version > last_version+1`), or missing initial record. For the initial state, insert a row with a unique key and `last_version=1` in a DB transaction. Handle gaps via retry/quarantine or a data-backfill workflow rather than ignoring order arbitrarily.

This is a **complementary** layer of protection alongside message groups when consumers restart, multiple producers exist, or ownership resets.

## 4. Configuring Apache ActiveMQ Artemis: Queue with Group Affinity

### 4.1. `broker.xml` for the Lab

An Artemis broker runs separately at `tcp://127.0.0.1:61616`, with an acceptor accepting the Artemis Core protocol; the client account is granted SEND/CONSUME on queue `orders.lifecycle`.

In `<ARTEMIS_INSTANCE>/etc/broker.xml`, place the following elements inside the **existing `<addresses>`** under `<core>`; if this section already exists, only add `<address>`, **do not create a second section**:

```xml
<addresses>
    <address name="orders.lifecycle">
        <anycast>
            <queue name="orders.lifecycle"
                   group-first-key="JMSXGroupFirstForConsumer"
                   group-rebalance="false"
                   group-buckets="-1">
                <durable>true</durable>
            </queue>
        </anycast>
    </address>
    <address name="orders.lifecycle.DLQ">
        <anycast>
            <queue name="orders.lifecycle.DLQ"/>
        </anycast>
    </address>
</addresses>
```

Inside the existing `<address-settings>`, add the corresponding rule:

```xml
<address-settings>
    <address-setting match="orders.lifecycle">
        <redelivery-delay>1000</redelivery-delay>
        <max-delivery-attempts>5</max-delivery-attempts>
        <dead-letter-address>orders.lifecycle.DLQ</dead-letter-address>
    </address-setting>
</address-settings>
```

Meanings directly relevant to message groups:

- **`anycast` + single queue:** All workers **compete on the same queue**; each group belongs to one consumer at a time per broker logic.
- **`group-first-key`:** Enables the `JMSXGroupFirstForConsumer` flag when the broker first assigns a group to a consumer.
- **`group-rebalance="false"`:** Does not automatically reset ownership whenever a new worker connects; convenient for observing initial sticky assignment.
- **`group-buckets="-1"`:** Artemis tracks the owner per individual group, **without hash buckets**; simple for learning, but can consume significant RAM if the number of groups is very large.
- **`durable=true` + JMS persistent send:** Supports queue/message recovery via broker persistence, **without** turning group ownership into permanent business state.
- **`redelivery-delay` and DLQ:** Intended for failed messages; **not** a setting that reorders groups automatically.

These are **snippets** that must be merged into an actual Artemis configuration, checked against the version/schema and ACL/TLS policies; do not test on a production queue with live data. After changing the config, restart/reload per the version's supported procedure and confirm in the Console that the queue has the right routing type and group options.

### 4.2. Group Buckets: Balancing Memory Against Affinity Granularity

| `group-buckets` | Mechanism | Consequence |
|---|---|---|
| `-1` (Artemis default as currently documented) | Broker tracks each group ID individually | Preserves granular mapping; high group counts consume more RAM |
| `1024` (example) | Hashes many group IDs into 1,024 buckets | Caps memory, but **two different groups can share a bucket/owner**, reducing parallelism |
| `0` | Disables grouping on the queue | Unsuitable for problems requiring per-orderId affinity |

For production with many short-lived orders, consider `group-buckets="1024"` and measure hot buckets, active group counts, and throughput. **A hash collision does not mean two orders have their payloads mixed**; it means groups in the same bucket may be routed to the same consumer, leading to uneven distribution. `group-buckets=-1` has no bucket collisions, but still requires memory planning when millions of groups exist.

### 4.3. Adding Workers and Rebalancing: Pay Strict Attention to In-Flight Messages

When A and B already own all active groups, adding consumer C **does not automatically make C receive existing groups immediately**. Artemis supports:

- **Manual reset:** Invoke the `resetAllGroups` operation on the queue via management API/Console.
- **Auto rebalance:** Set `group-rebalance="true"` to reset when new consumers join.
- **Pause dispatch during rebalance:** `group-rebalance-pause-dispatch="true"` so the broker waits for in-flight messages to settle before resuming dispatch under the new ownership.

Example **for use only once you decide to enable rebalancing**, replacing the queue attributes above:

```xml
<queue name="orders.lifecycle"
       group-first-key="JMSXGroupFirstForConsumer"
       group-rebalance="true"
       group-rebalance-pause-dispatch="true"
       group-buckets="-1">
    <durable>true</durable>
</queue>
```

**Important warning:** Resetting ownership **does not inherently wait** for messages already dispatched to the old consumer. When pause-dispatch is **off**, an old message may still be processing on A while a new message of the same group moves to C → **violating the real-time exclusive processing assumption**. `group-rebalance-pause-dispatch=true` reduces this risk by waiting for in-flight work, at the cost of pausing dispatch for the entire queue while waiting on a slow or disconnected consumer. Test against real workloads and failure-handling mechanisms.

Do not run `resetAllGroups` frequently as a throughput-balancing measure unless the application already has idempotency/version checks. For systems requiring strict ordering, rebalancing should have a coordinated procedure and in-flight monitoring.

### 4.4. Consumer Window and Load-Balancing Limits

The Artemis Core/JMS client can buffer messages before `receive()` is called. For slow tasks, this lesson uses:

```text
tcp://127.0.0.1:61616?consumerWindowSize=0
```

`consumerWindowSize=0` curbs client-side prebuffering, making group assignment easier to observe and preventing a slow worker from holding messages belonging to other groups. However, it **does not redistribute already-pinned groups**; worker A holding several heavy groups can still be overloaded while worker B is idle. A single group with very many messages can still cause **head-of-line blocking** and delay other groups waiting in the queue.

`consumerWindowSize` is an **Artemis** setting (window in bytes when positive), different from Classic's `consumer.prefetchSize` (message count). Do not copy a parameter from one broker to the other.

## 5. Java Practice: Assigning Groups and Observing Two JVM Consumers

### 5.1. Environment and Maven

This demo uses **Java 17**, a standalone **Artemis broker**, the Artemis Jakarta JMS client, and the queue configured in Section 4. Set `BROKER_USER`, `BROKER_PASSWORD` per your provisioned account (do not hardcode), and optionally `BROKER_URL`. If production uses TLS, adjust the URL/connection options and truststore per organizational policy.

Create `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example.messaging</groupId>
    <artifactId>artemis-message-groups</artifactId>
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

The versions are **pinned values for illustration**, with no claim that they are the latest releases. Because `jakarta.jms` is used, do not swap in Classic 5.x's `javax.jms` library while keeping the same imports. `group-first-key` has been enabled so the demo can observe ownership.

### 5.2. Program `MessageGroupDemo.java`

Create `src/main/java/example/messaging/MessageGroupDemo.java`:

```java
package example.messaging;

import java.util.UUID;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSException;
import jakarta.jms.JMSProducer;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class MessageGroupDemo {
    private static final String QUEUE = "orders.lifecycle";

    private MessageGroupDemo() {}

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            throw new IllegalArgumentException(
                "Usage: seed <numOrders> <steps> | "
                + "worker <name> <delayMs> [fail-first] | "
                + "append <orderNo> <step> | close <orderNo>");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL",
                "tcp://127.0.0.1:61616?consumerWindowSize=0");
        String user = requiredEnv("BROKER_USER");
        String password = requiredEnv("BROKER_PASSWORD");
        ConnectionFactory factory = new ActiveMQConnectionFactory(url);

        switch (args[0]) {
            case "seed" -> {
                if (args.length != 3) {
                    throw new IllegalArgumentException(
                        "Usage: seed <numOrders> <steps>");
                }
                int orders = Integer.parseInt(args[1]);
                int steps = Integer.parseInt(args[2]);
                if (orders < 1 || orders > 1000 ||
                    steps < 1 || steps > 100) {
                    throw new IllegalArgumentException(
                        "numOrders in [1,1000], steps in [1,100]");
                }
                seed(factory, user, password, orders, steps);
            }
            case "worker" -> {
                boolean failFirst = args.length == 4
                        && "fail-first".equals(args[3]);
                if (args.length != 3 && !failFirst) {
                    throw new IllegalArgumentException(
                        "Usage: worker <name> <delayMs> [fail-first]");
                }
                String name = args[1];
                long delay = Long.parseLong(args[2]);
                if (name.isBlank() || delay < 0 || delay > 60000) {
                    throw new IllegalArgumentException("Invalid worker args");
                }
                worker(factory, user, password, name, delay, failFirst);
            }
            case "append" -> {
                if (args.length != 3) {
                    throw new IllegalArgumentException(
                        "Usage: append <orderNo> <step>");
                }
                int orderNo = positive(args[1]);
                int step = positive(args[2]);
                sendOne(factory, user, password, orderNo, step, false);
            }
            case "close" -> {
                if (args.length != 2) {
                    throw new IllegalArgumentException(
                        "Usage: close <orderNo>");
                }
                sendOne(factory, user, password, positive(args[1]), -1, true);
            }
            default -> throw new IllegalArgumentException(
                "Unknown command: " + args[0]);
        }
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env: " + key);
        }
        return value;
    }

    private static int positive(String value) {
        int parsed = Integer.parseInt(value);
        if (parsed <= 0) {
            throw new IllegalArgumentException("Expected a positive integer");
        }
        return parsed;
    }

    private static String groupKey(int orderNo) {
        return "tenant-demo:ORDER-" + orderNo;
    }

    private static TextMessage event(JMSContext context, int orderNo,
                                     int seq, String eventId) throws JMSException {
        TextMessage message = context.createTextMessage(
                "OrderEvent order=ORDER-" + orderNo + " seq=" + seq);
        message.setStringProperty("eventId", eventId);
        message.setStringProperty("orderId", "ORDER-" + orderNo);
        message.setStringProperty("JMSXGroupID", groupKey(orderNo));
        message.setIntProperty("JMSXGroupSeq", seq);
        message.setIntProperty("aggregateVersion", seq);
        message.setStringProperty("eventType",
                seq < 0 ? "GROUP_END" : "ORDER_EVENT");
        return message;
    }

    private static void seed(ConnectionFactory factory, String user,
                             String password, int orders, int steps)
            throws JMSException {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue queue = context.createQueue(QUEUE);
            JMSProducer producer = context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT);
            String batchId = UUID.randomUUID().toString();

            // Interleave groups, while incrementing seq within each group.
            for (int step = 1; step <= steps; step++) {
                for (int orderNo = 1; orderNo <= orders; orderNo++) {
                    String eventId = batchId + "-" + orderNo + "-" + step;
                    producer.send(queue, event(context, orderNo, step, eventId));
                }
            }
            context.commit();
            System.out.printf("SEED COMMIT orders=%d steps=%d total=%d%n",
                    orders, steps, orders * steps);
        }
    }

    private static void sendOne(ConnectionFactory factory, String user,
                                String password, int orderNo,
                                int seq, boolean close) throws JMSException {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            TextMessage message = event(context, orderNo, seq,
                    UUID.randomUUID().toString());
            context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .send(context.createQueue(QUEUE), message);
            context.commit();
            System.out.printf("%s group=%s seq=%d%n",
                    close ? "CLOSE" : "APPEND", groupKey(orderNo), seq);
        }
    }

    private static void worker(ConnectionFactory factory, String user,
                               String password, String name,
                               long delayMs, boolean failFirst) {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            JMSConsumer consumer = context.createConsumer(
                    context.createQueue(QUEUE));
            System.out.printf("[%s] READY; delay=%d ms%n", name, delayMs);

            while (!Thread.currentThread().isInterrupted()) {
                Message message = consumer.receive(2000);
                if (message == null) {
                    continue;
                }

                try {
                    String groupId =
                            message.getStringProperty("JMSXGroupID");
                    int seq = message.getIntProperty("JMSXGroupSeq");
                    String eventId = message.getStringProperty("eventId");
                    boolean first = message.propertyExists(
                            "JMSXGroupFirstForConsumer")
                            && message.getBooleanProperty(
                            "JMSXGroupFirstForConsumer");
                    boolean redelivered = message.getJMSRedelivered();
                    String type = message.getStringProperty("eventType");

                    // Simulation only: no real side effect is executed.
                    Thread.sleep(delayMs);

                    if (failFirst && seq == 2 && !redelivered) {
                        throw new IllegalStateException(
                                "Simulated failure before JMS commit");
                    }

                    // GROUP_END is an operational marker; must still be validly ACKed.
                    context.commit();
                    System.out.printf(
                        "[%s] COMMIT group=%s seq=%d eventId=%s "
                        + "type=%s firstForConsumer=%s redelivered=%s%n",
                        name, groupId, seq, eventId, type, first, redelivered);
                } catch (InterruptedException stop) {
                    context.rollback();
                    Thread.currentThread().interrupt();
                    break;
                } catch (JMSException | RuntimeException error) {
                    context.rollback();
                    System.err.printf("[%s] ROLLBACK: %s%n",
                            name, error.getMessage());
                }
            }
        }
    }
}
```

**What the example guarantees and does not guarantee:**

- `seed 8 4` sends **32 messages** (8 groups, each with seq 1..4), interleaving the groups in one producer/session and **committing the JMS transaction** after the batch. Because one producer emits in order, each group's sequence is easy to observe.
- `worker` creates its **own consumer + transacted JMSContext**. Running in two different terminals means two separate JVMs/connections/sessions reading the **same queue**.
- `firstForConsumer` is accurate only when the queue has `group-first-key` enabled and the broker marks a new assignment. Do not use it in place of `aggregateVersion`.
- `fail-first` simulates a single failure at seq=2, followed by rollback; the message can be redelivered after `redelivery-delay`. Do not expect linear sequence logs in this failure test.
- `close` sends the marker `JMSXGroupSeq=-1`. If you want to observe a new assignment, **wait for the marker to be consumed/ACKed** before publishing the next message for the group; even then, you cannot force the broker to choose a different consumer.
- `aggregateVersion` in the demo is illustrative only; the worker only prints/logs it and has **no DB version check yet**. Production applications must apply the logic from Section 3.3.
- `UUID.randomUUID()` in the demo generates IDs for new test events; when **retrying the same real event**, you must use the durable `eventId` stored in the outbox instead of generating a new UUID.

### 5.3. Running the Producer and Two Workers in Three Terminals

Set the environment variables `BROKER_USER` and `BROKER_PASSWORD` in **each terminal**, along with the appropriate URL if not using the default.

**Terminal A:**

```bash
mvn -q compile exec:java -Dexec.mainClass=example.messaging.MessageGroupDemo -Dexec.args="worker A 600"
```

**Terminal B:**

```bash
mvn -q compile exec:java -Dexec.mainClass=example.messaging.MessageGroupDemo -Dexec.args="worker B 250"
```

Once both A and B print `READY`, open **terminal C**:

```bash
mvn -q compile exec:java -Dexec.mainClass=example.messaging.MessageGroupDemo -Dexec.args="seed 8 4"
```

Observe the logs (illustrative, not a fixed assignment):

```text
[A] COMMIT group=tenant-demo:ORDER-1 seq=1 ... firstForConsumer=true
[B] COMMIT group=tenant-demo:ORDER-2 seq=1 ... firstForConsumer=true
[A] COMMIT group=tenant-demo:ORDER-1 seq=2 ... firstForConsumer=false
[B] COMMIT group=tenant-demo:ORDER-2 seq=2 ... firstForConsumer=false
...
```

**The best verification** is not “A processed 16, B processed 16.” Build a `groupId → workerName` table, verify whether messages of **an active group share the same owner**, and verify whether, without rollback/rebalance, each group's logged `seq` increases monotonically. The number of groups on A vs. B can differ substantially depending on subscription timing and broker algorithms.

### 5.4. Group Closing and Reassignment Exercise

Ensure the queue has no remaining in-flight messages for `tenant-demo:ORDER-1`; if needed, stop the producer and verify in the Console first.

```bash
mvn -q compile exec:java -Dexec.mainClass=example.messaging.MessageGroupDemo -Dexec.args="close 1"
```

Wait for a worker to log `type=GROUP_END seq=-1` and commit, then send:

```bash
mvn -q compile exec:java -Dexec.mainClass=example.messaging.MessageGroupDemo -Dexec.args="append 1 5"
```

Expected result: the group has ended and the next message gets an owner chosen anew by the broker; **it may remain A or switch to B**. If the owner changes and the queue has `group-first-key` enabled, the first message of the new assignment may have `firstForConsumer=true`.

**Business note:** Do not send `GROUP_END` before all messages of the group have truly finished. Ending ownership while work is still in-flight can assign the group to another consumer while the old worker is still processing. This is a **group-lifecycle signal**, not an arbitrary order-status message to mix mid-stream.

### 5.5. Failover and Redelivery Exercise

- Run two workers A/B and then `seed 4 3`; stop **one worker** before it commits the message it is processing. The broker can redeliver the unACKed message to the surviving consumer; observe `JMSRedelivered` and the owner change.
- Try `worker A 200 fail-first` to intentionally roll back seq=2. You may need to wait for the 1-second redelivery delay; watch `max-delivery-attempts` and DLQ if failures repeat.
- After restarting A, **do not assume A reclaims its old groups**. The broker may have already assigned them to B.
- If you want to reproduce reset upon adding consumer C, enable rebalancing in a **separate demo environment** and compare with the non-rebalancing config; enable pause-dispatch to test in-flight safety.

**Do not test failover by killing a broker/worker serving real transactions.** Cases requiring strict ordered messaging must still include deduplication logic, DB version checks, and recovery mechanisms when commit outcomes are uncertain.

## 6. Classic vs. Artemis: Same JMS API, Different Group Policies

| Aspect | ActiveMQ Classic | ActiveMQ Artemis |
|---|---|---|
| JMS-side property | `JMSXGroupID` (String), `JMSXGroupSeq` (int) | `JMSXGroupID` (String), `JMSXGroupSeq` (int) |
| Group dispatch | Sticky group → consumer within a queue | Sticky group → consumer within a queue |
| Closing a group | Negative `JMSXGroupSeq` | Negative `JMSXGroupSeq` |
| First-owner flag | `JMSXGroupFirstForConsumer` supported by Classic broker | Enable `group-first-key="JMSXGroupFirstForConsumer"` on the queue |
| Late-joining consumer | Already-owned groups may stay on the old owner | Already-owned groups do not auto-balance unless reset/rebalanced |
| Reset mechanism | JMX operation `removeAllMessageGroups` on the queue | Management operation `resetAllGroups` on the queue |
| Managing group counts | Classic `CachedMessageGroupMap` defaults to **1,024 groups** via LRU; configure other maps/hashes for larger counts | `group-buckets=-1` tracks each group; positive bucket counts bound memory but introduce collisions |
| Client-side buffer throttling | OpenWire `consumer.prefetchSize` by message count | Artemis Core `consumerWindowSize` by byte count |
| Cluster | Network of brokers requires testing routing/ownership per topology | Cluster grouping uses grouping handlers, is complex, and is **not generally recommended in Artemis docs** |

### 6.1. Classic Warning When Group Count Exceeds Default Cache

According to Classic documentation, `CachedMessageGroupMap` defaults to tracking at most **1,024 groups**; with LRU, when active groups exceed the limit, older groups can be evicted from the map. If you rely on ownership for ordering, **losing the mapping can unexpectedly move a group to another consumer**. Alternative map implementations exist, such as `SimpleMessageGroupMap` and hash-bucket-based mappings, with trade-offs in memory and parallelism.

This is a **major difference** from Artemis `group-buckets=-1`. Therefore, do not interpret “`JMSXGroupID` is standard” as “every broker tracks unlimited groups identically.” Monitor active group counts and check the specific Classic version when configuring destination policies.

### 6.2. Grouping in an Artemis Cluster Is Not as Simple as Multiple JVMs on One Broker

The hands-on exercise uses **multiple JVM consumers on a single broker**. Moving to multiple broker nodes requires **cluster-wide** group routing involving `LOCAL/REMOTE grouping handlers`, cluster connections, queue presence, and failover. Artemis documentation emphasizes that **clustered grouping often conflicts with horizontal scaling goals and is not the default recommended choice**. Do not extrapolate single-broker demo results to conclude end-to-end ordering guarantees in a cluster.

If you need strict per-key ordering across multiple brokers, consider intentional key-based partitioning/queues, or a DB version-managed pipeline; evaluate feasibility and failover paths before choosing clustered grouping.

## 7. Conditions Required for “Keeping Order” to Truly Hold

### 7.1. Checklist of Assumptions That Must Be Stated Explicitly

A valid `JMSXGroupID` test should start with:

1. Messages of the same group go through the **same queue**, not split across two independent queues.
2. Producers emit the sequence in defined business order, ideally from **one sequential publisher per aggregate** or a sequenced outbox.
3. Workers use sequential Sessions, without offloading work to multiple threads and committing/ACKing early.
4. No group rebalance/reset occurs while messages are in-flight, or pause-dispatch and failure controls are in place.
5. Client prefetch/window and queue backlog do not cause misinterpretation of received vs. processed message status.
6. Retries/redeliveries/duplicates are handled with a stable `eventId`, idempotency, and `aggregateVersion`.
7. Producers and consumers use the exact same group-key convention (including tenant when needed).
8. Accepting that different groups have **interleaved completion orders**, with no global ordering.

### 7.2. Multiple Consumers Can Still Bottleneck Because of One Hot Group

```text
Queue messages:
  A1 A2 A3 A4 A5 A6 A7 A8 A9 B1 C1 D1 ...

Group A -> slow worker 1
Groups B/C/D -> worker 2 or worker 3
```

A burst of group A messages at the head of the queue can temporarily delay dispatch of trailing groups depending on FIFO semantics and buffering, even while other workers are idle. **Message groups trade parallelism for per-key ordering.**

Strategies:

- Pick a sufficiently granular key; do not group by entire tenant if only order-level ordering is required.
- Shorten transaction processing time; avoid slow external API calls while holding a Session unACKed for long periods.
- Isolate hot and cold workloads into separate queues if cross-impact is too severe.
- Measure oldest-message age, queue depth, delivering count, ACK rate, and group → consumer skew.
- Use group buckets thoughtfully when group counts are large, understanding that hash collisions reduce scaling efficiency.

## 8. Debugging by Specific Symptom

| Symptom | Possible Cause | Verification and Remediation |
|---|---|---|
| `ORD-101` appears on A then B while A is still running | Group was closed/reset; Classic evicted mapping; hidden reconnect under client failover | Check negative `JMSXGroupSeq`, rebalance, broker logs, group count, and connection state |
| New consumer C receives no work | Active groups are already pinned to A/B | Wait for new groups or consider rebalance with pause-dispatch |
| One worker holds almost all groups | First worker received messages before other workers subscribed | Start workers before producer; check dispatch delay and ownership |
| `seq=3` processed before `seq=2` | Out-of-order producer send, priority/delay/redelivery, ownership reset | Use `aggregateVersion`, log producer sequence, inspect broker routing and retries |
| `firstForConsumer` always absent on Artemis | `group-first-key` not enabled | Configure the queue and re-verify on the broker |
| Very large group count causes memory pressure | `group-buckets=-1`, excessive group ID cardinality | Measure group count, consider buckets/cleanup, refine key choice |
| Classic shifts groups when many groups are active | Default LRU group map has a cap | Adjust message-group map per version/capacity |
| Redelivery charges money twice | DB committed before JMS ACK, no idempotency | Inbox/unique constraint, transactions, and stable `eventId` |
| Same group still processed concurrently outside broker | Worker hands message to async thread, ACKs early, or rebalances mid-flight | Keep work sequential within Session, check version in DB |
| Many groups yet throughput stays low | A hot group, head-of-line blocking, DB/API limits | Reduce hot-key impact, split queues, measure bandwidth/ACKs, don't just add workers |

**Minimum logs:** `eventId`, `JMSXGroupID`, `JMSXGroupSeq`, `aggregateVersion`, `consumerInstanceId`, `JMSMessageID`, `JMSRedelivered`, `JMSXGroupFirstForConsumer` flag, and processing/commit timestamps. Do not log secrets in keys or payloads. If the number of groups is large, avoid using `groupId` as a metric label with unbounded cardinality.

## 9. Hands-On Exercises

### Exercise A — Choosing a Group Key and Justifying the Decision

A tenant has 100,000 orders and 500 buyers. Business rules require ordering **within each order**, not across orders.

**Task:** Compare `eventId`, `orderId`, `customerId`, and `tenantId` as `JMSXGroupID`; choose the suitable key. If orderId is unique only within a tenant, fix the key.

*Solution guide:* `tenantId + ":" + orderId`; `eventId` breaks affinity, while `customerId`/`tenantId` groups too broadly and creates hot groups.

### Exercise B — Observing Ownership Across Two JVMs

Run `worker A 500`, `worker B 100`, then `seed 8 4`. Group logs by group ID and tabulate group → list of receiving workers and sequences.

**Task:** Must messages be split evenly 16/16? Without close/rebalance, do seq 1..4 move to another worker?

*Solution guide:* A 16/16 split is not promised. Group ownership stays stable until close, consumer disconnect, or mapping reset; different groups can experience uneven load distribution.

### Exercise C — Meaning of `JMSXGroupSeq=-1`

Wait until group ORDER-1 has no in-flight messages, send `close 1`, wait for the marker ACK, then `append 1 5`.

**Task:** Why might `firstForConsumer=true` appear again? Must message seq=5 move to the other worker?

*Solution guide:* Closing releases ownership; the new message receives a fresh assignment so the first flag appears if enabled. Switching workers is not mandatory.

### Exercise D — Safe Rebalancing

Enable `group-rebalance=true`, start with A/B, then add C while A is processing a slow message.

**Task:** Describe the risk when `group-rebalance-pause-dispatch=false`; test again with `true` and measure latency/throughput.

*Solution guide:* When resetting without waiting for in-flight work, A may still be processing an old message when C receives a new message for the same group. Pause-dispatch waits for in-flight messages to settle to reduce overlap, at the expense of stalling dispatch during the rebalance window.

### Exercise E — Ordering When Producers Are Not Sequential

Two independent producers send `Paid(version=2)` and `Created(version=1)` for the same group; `Paid` reaches the broker first.

**Task:** Does `JMSXGroupID` reorder 2 then 1 into 1 then 2? What check should be designed on the consumer?

*Solution guide:* No. Group ID routes affinity; it does not fix upstream order. The consumer checks versions and handles gaps/out-of-order events rather than updating state blindly.

### Exercise F — Comparing Classic/Artemis with Many Groups

A queue has 10,000 active groups. Based on Classic and Artemis documentation, explain why group mapping can consume memory or suffer evictions; choose a policy trading off ordering versus throughput.

*Solution guide:* Classic's default LRU map limits tracked groups, causing old mappings to be evicted; Artemis `group-buckets=-1` tracks each group individually at higher RAM cost; positive bucket counts cap memory but collisions reduce parallel distribution. Benchmark and test ownership with the exact broker/version.

## 10. References

1. Apache ActiveMQ Classic — [Message Groups](https://activemq.apache.org/components/classic/documentation/message-groups): `JMSXGroupID`, negative `JMSXGroupSeq`, `JMSXGroupFirstForConsumer`, LRU cache limit, adding consumers, and JMX reset.
2. Apache ActiveMQ Artemis — [Message Grouping](https://artemis.apache.org/components/artemis/documentation/latest/message-grouping.html): group owner, `group-first-key`, `group-rebalance`, `group-rebalance-pause-dispatch`, `group-buckets`, and cluster grouping.
3. Apache ActiveMQ Artemis — [Consumer Flow Control](https://artemis.apache.org/components/artemis/documentation/latest/flow-control.html): `consumerWindowSize` and client buffering.
4. Apache ActiveMQ Artemis — [Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): queues, ANYCAST/MULTICAST, and routing.
5. Jakarta EE — [Jakarta Messaging 3.1 Specification](https://jakarta.ee/specifications/messaging/3.1/): message properties, Session, acknowledgment, and transactions.
6. Apache ActiveMQ Artemis — [Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html): redelivery and DLQ when a message in a group fails repeatedly.

> **Remember:** `JMSXGroupID` is **a key binding message-group ownership to a single consumer within the same queue**; it helps preserve per-entity sequentiality while allowing other entities to run in parallel. Negative `JMSXGroupSeq` closes a group; it does not reorder messages by sequence number. When consumers die, groups reset/rebalance, retries occur, or multiple producers exist, you must protect correctness with **durable `eventId`s, DB transactions, idempotency, and business version checks**—not broker affinity alone.
