# Practicing Message Groups to Preserve Per-Order Ordering

> **Chapter:** Hands-on Exercises  
> **Objective:** Use message grouping so multiple consumers can process different orders in parallel while events for **the same order** are still delivered to the same consumer in sequence. The lab uses the JMS property `JMSXGroupID`, one queue, and two consumers; the example runs directly on ActiveMQ Classic 5.x (`javax.jms`). The final section highlights what to verify when running Artemis (`jakarta.jms`) and when the broker is clustered.

## 1. Problem Statement and Ordering Contract

An order system emits multiple events per order:

- `OrderCreated`
- `PaymentAuthorized`
- `InventoryReserved`
- `OrderPacked`
- `OrderShipped`

Different orders can be processed in parallel. However, for the same order, `OrderShipped` must not be processed before `PaymentAuthorized`, and `InventoryReserved` must not be recorded after `OrderPacked`.

For example, given three orders A, B, and C, the producer sends interleaved events:

| Global Queue Enqueue Order | Order | Sequence | Event |
|---:|---|---:|---|
| 1 | A | 1 | OrderCreated |
| 2 | B | 1 | OrderCreated |
| 3 | C | 1 | OrderCreated |
| 4 | A | 2 | PaymentAuthorized |
| 5 | B | 2 | PaymentAuthorized |
| 6 | C | 2 | PaymentAuthorized |
| 7 | A | 3 | InventoryReserved |
| 8 | B | 3 | InventoryReserved |
| 9 | C | 3 | InventoryReserved |

The broker may distribute A to consumer-1, B to consumer-2, and C to either one. The invariants to preserve are:

1. Each order's sequence strictly increases `1, 2, 3, ...`.
2. At any given time, messages belonging to the same group are assigned to the same consumer currently owning that group.
3. Different groups can still run concurrently across multiple consumers.
4. When a consumer disconnects, un-ACKed messages may be redelivered; the group may be reassigned to a surviving consumer.

**Message groups do not provide global FIFO across orders.** They provide per-group affinity and ordering. Ordering between A and B is not a business contract in this exercise.

## 2. How Does JMSXGroupID Work?

The producer attaches a stable property to each message:

```java
message.setStringProperty("JMSXGroupID", orderId);
```

The broker uses the `JMSXGroupID` value to select the consumer that owns the group. Subsequent messages with the same group ID are sent to that consumer, while different group IDs may be distributed to other consumers. The property name is `JMSXGroupID`; do not rename it to `groupId`, `orderId`, or an arbitrary header if you want the broker to recognize the message group.

Example:

| Message | `JMSXGroupID` | `orderSequence` |
|---|---|---:|
| `OrderCreated(A)` | `order-A` | 1 |
| `PaymentAuthorized(A)` | `order-A` | 2 |
| `InventoryReserved(A)` | `order-A` | 3 |
| `OrderCreated(B)` | `order-B` | 1 |
| `PaymentAuthorized(B)` | `order-B` | 2 |

`orderSequence` in this example is an application-defined business property. It helps consumers detect gaps or out-of-order deliveries; the broker does not auto-increment this value. `JMSXGroupID` identifies the group, while the sequence number defines business order within the group.

### 2.1 Group ID Must Be Stable and Have Reasonable Cardinality

- Use the order ID or a stable partition key; do not generate a new random UUID per event.
- All producers must normalize formatting identically: `order-123` and `ORDER-123` are two different groups if the broker compares strings case-sensitively.
- Do not use customer ID if the goal is independent per-order processing; doing so groups all orders for a customer into one group and reduces parallelism.
- Avoid empty/null group IDs; messages without a group ID have no per-order affinity.
- Do not use sensitive data directly as the group ID if broker consoles/logs may display it; use an opaque key.

An overly hot group can become a bottleneck. If one order emits thousands of events per second, increasing the consumer count will not parallelize events for that order while preserving order. To scale throughput for a hot entity, change the partitioning/ordering model or split aggregates by a suitable business key.

### 2.2 Broker Affinity Alone Does Not Guarantee Business Completion Order

The broker may deliver a group's messages to the same consumer in order. Yet the application can still break ordering if its message callback dispatches each message onto a thread pool without per-group serialization:

```text
JMS listener receives sequence 1 -> submits worker A
JMS listener receives sequence 2 -> submits worker B
worker B finishes before worker A
```

Therefore:

- Synchronous processing inside the callback/consumer loop is the simplest approach for the lab.
- If async processing is required, use a keyed serial executor: messages with the same `JMSXGroupID` go into the same sequential lane; different groups get different lanes.
- Only commit/ACK after the message's business processing finishes.
- If DB updates must be ordered, use transactions/locking or optimistic version checks in the DB.

## 3. Lab Design

```mermaid
flowchart LR
    P["Producer<br/>interleaves orders"] --> Q[("orders.grouped")]
    Q --> C1["Consumer 1"]
    Q --> C2["Consumer 2"]
    C1 --> L1["Log group → consumer"]
    C2 --> L2["Log group → consumer"]
```

**Lab Configuration**

| Component | Value |
|---|---|
| Broker | Local ActiveMQ Classic 5.x |
| Protocol | OpenWire TCP |
| Java | 17 |
| JMS API | `javax.jms` |
| Queue | `lab.orders.grouped` |
| Group key | `JMSXGroupID = orderId` |
| Sequence property | `orderSequence` |
| Producer | One transacted session, interleaving messages from multiple orders |
| Consumers | Two independent processes, each with a transacted session |

Run on a dedicated lab broker. Create the queue or allow auto-creation per lab policy; do not use production queues. Start with an empty queue so sequence assertions have a clean baseline.

## 4. Creating the Java Project

### 4.1 Directory Structure

```text
message-group-lab/
├── settings.gradle
├── build.gradle
└── src/
    └── main/
        └── java/
            └── lab/
                └── MessageGroupLab.java
```

`settings.gradle`:

```groovy
rootProject.name = 'message-group-lab'
```

`build.gradle`:

```groovy
plugins {
    id 'java'
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'org.apache.activemq:activemq-client:5.18.3'
    runtimeOnly 'org.slf4j:slf4j-simple:1.7.36'
}

application {
    mainClass = 'lab.MessageGroupLab'
}
```

The `activemq-client` dependency here is the Classic OpenWire client using `javax.jms`. This is a pinned reference version for the lab, not a claim of the latest version or a production recommendation.

## 5. Producer Sending Interleaved Messages for Multiple Orders

Create `src/main/java/lab/MessageGroupLab.java`:

```java
package lab;

import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class MessageGroupLab {
    private static final String QUEUE = "lab.orders.grouped";
    private static final List<String> ORDERS =
            Arrays.asList("order-A", "order-B", "order-C", "order-D");
    private static final int EVENTS_PER_ORDER = 6;

    private MessageGroupLab() { }

    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            usage();
            return;
        }

        switch (args[0]) {
            case "produce":
                produce();
                break;
            case "consume":
                if (args.length != 2) {
                    usage();
                    return;
                }
                consume(args[1]);
                break;
            default:
                usage();
        }
    }

    private static ActiveMQConnectionFactory connectionFactory() {
        String url = env("BROKER_URL", "tcp://127.0.0.1:61616");
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        // Keep prefetch small to observe dispatch and failover in the lab.
        factory.getPrefetchPolicy().setQueuePrefetch(1);
        return factory;
    }

    private static Connection connect() throws JMSException {
        ActiveMQConnectionFactory factory = connectionFactory();
        String username = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        return username == null || username.isBlank()
                ? factory.createConnection()
                : factory.createConnection(username, password);
    }

    private static void produce() throws Exception {
        Connection connection = connect();
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue(QUEUE);
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    // Send interleaved: sequence 1 of every order, then sequence 2...
                    for (int sequence = 1;
                         sequence <= EVENTS_PER_ORDER; sequence++) {
                        for (String orderId : ORDERS) {
                            String eventType = eventType(sequence);
                            TextMessage message = session.createTextMessage(
                                    eventType + ":" + orderId
                                    + ":sequence-" + sequence);
                            message.setStringProperty(
                                    "JMSXGroupID", orderId);
                            message.setStringProperty("orderId", orderId);
                            message.setIntProperty(
                                    "orderSequence", sequence);
                            message.setStringProperty(
                                    "eventType", eventType);
                            producer.send(message);
                            System.out.printf(
                                    "ENQUEUED order=%s sequence=%d%n",
                                    orderId, sequence);
                        }
                    }

                    session.commit();
                    System.out.printf(
                            "PRODUCER_COMMITTED orders=%d eventsPerOrder=%d"
                            + " total=%d%n",
                            ORDERS.size(), EVENTS_PER_ORDER,
                            ORDERS.size() * EVENTS_PER_ORDER);
                } catch (Exception failure) {
                    session.rollback();
                    throw failure;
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

    private static void consume(String consumerId) throws Exception {
        Connection connection = connect();
        try {
            connection.setClientID("group-lab-" + consumerId);
            connection.start();
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue(QUEUE);
                MessageConsumer consumer = session.createConsumer(queue);
                Map<String, Integer> lastSequenceByOrder = new HashMap<>();
                int received = 0;
                System.out.printf("CONSUMER_READY id=%s%n", consumerId);
                try {
                    while (true) {
                        // Start both consumers first, then run the producer.
                        Message message = consumer.receive(30000);
                        if (message == null) {
                            break;
                        }

                        String groupId = message.getStringProperty(
                                "JMSXGroupID");
                        String orderId = message.getStringProperty("orderId");
                        int sequence = message.getIntProperty(
                                "orderSequence");
                        String eventType = message.getStringProperty(
                                "eventType");

                        if (groupId == null || !groupId.equals(orderId)) {
                            session.rollback();
                            throw new IllegalStateException(
                                    "Missing/mismatched JMSXGroupID");
                        }

                        Integer previous = lastSequenceByOrder.get(orderId);
                        if (previous != null && sequence != previous + 1) {
                            session.rollback();
                            throw new IllegalStateException(
                                    "Out-of-order group=" + orderId
                                    + " previous=" + previous
                                    + " current=" + sequence);
                        }

                        // Process synchronously: do not dispatch messages in
                        // the same group to a parallel thread pool.
                        try {
                            processOrderEvent(
                                    consumerId, orderId, sequence, eventType);
                            session.commit();
                            lastSequenceByOrder.put(orderId, sequence);
                        } catch (Exception failure) {
                            session.rollback();
                            throw failure;
                        }
                        received++;
                    }
                } finally {
                    consumer.close();
                }
                System.out.printf(
                        "CONSUMER_IDLE id=%s received=%d%n",
                        consumerId, received);
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void processOrderEvent(
            String consumerId, String orderId,
            int sequence, String eventType) throws Exception {
        if (sequence < 1 || sequence > EVENTS_PER_ORDER) {
            throw new IllegalArgumentException(
                    "Invalid sequence " + sequence);
        }
        System.out.printf(
                "PROCESSED consumer=%s group=%s sequence=%d event=%s%n",
                consumerId, orderId, sequence, eventType);

        // Simulate timed work; each consumer still processes sequentially.
        Thread.sleep(100);
    }

    private static String eventType(int sequence) {
        switch (sequence) {
            case 1: return "OrderCreated";
            case 2: return "PaymentAuthorized";
            case 3: return "InventoryReserved";
            case 4: return "OrderPacked";
            case 5: return "OrderShipped";
            default: return "OrderStatusRecorded";
        }
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static void usage() {
        System.out.println("produce");
        System.out.println("consume <consumer-id>");
    }
}
```

The producer uses a single transacted session so the send order within each order is deterministic. The outer loop is sequence and the inner loop is order, so the queue receives interleaved messages across orders while the sequence within each order still increases monotonically. Each message sets the same `JMSXGroupID` per order.

The consumer processes synchronously and commits each message. Here, `connection.setClientID()` only helps identify the connection in logs/management; it does **not** create a message group and is not a durable subscription.

## 6. Running the Lab with Two Consumers

### 6.1 Build and Prepare the Queue

In the project directory:

```bash
gradle wrapper --gradle-version 8.10.2
./gradlew clean installDist
```

On Windows PowerShell:

```powershell
.\gradlew.bat clean installDist
```

Confirm that the Classic broker is running at `tcp://127.0.0.1:61616`. Queue `lab.orders.grouped` must be empty before each baseline run. If the broker requires authentication, set `BROKER_USER` and `BROKER_PASSWORD` in the environment; do not put passwords in source code.

### 6.2 Start Two Consumers Before the Producer

Open two independent terminals and run:

```powershell
.\build\install\message-group-lab\bin\message-group-lab.bat consume consumer-1
```

```powershell
.\build\install\message-group-lab\bin\message-group-lab.bat consume consumer-2
```

Wait for both terminals to print `CONSUMER_READY`. Consumers wait at most 30 seconds for the first message; therefore run the producer immediately after both consumers are ready. Once the queue is idle for 30 seconds, the consumers exit.

Then run the producer in a third terminal:

```powershell
.\build\install\message-group-lab\bin\message-group-lab.bat produce
```

The producer sends 4 orders × 6 events = 24 messages in one JMS transaction. Consumers receive, process synchronously, and commit each message.

### 6.3 Results to Observe

Logs look like:

```text
PROCESSED consumer=consumer-1 group=order-A sequence=1 event=OrderCreated
PROCESSED consumer=consumer-2 group=order-B sequence=1 event=OrderCreated
PROCESSED consumer=consumer-1 group=order-A sequence=2 event=PaymentAuthorized
PROCESSED consumer=consumer-2 group=order-B sequence=2 event=PaymentAuthorized
```

Actual assignment may differ: the broker may assign A/B/C/D to different consumers depending on consumer registration timing and dispatch. What to verify:

- All messages of `order-A` in a single run are processed by the same consumer.
- All messages of `order-B` in a single run are processed by the same consumer.
- For each order, the observed sequence is 1 → 2 → 3 → 4 → 5 → 6.
- At least two consumers actually receive messages when group count and load allow distribution; an exact 50/50 split is not required.
- The queue ends with no pending messages.

The consumer keeps `lastSequenceByOrder` in memory to detect backwards or skipped sequences within a single run. This is a lab assertion, **not a durable idempotency mechanism**: the map is lost on process restart. Production must store applied versions/sequences in a DB or state store.

### 6.4 Inspecting Logs by Grouping by Group

Copy the `PROCESSED` logs from both consumers into one file and group by `group`:

```text
group=order-A:
  consumer-1: 1, 2, 3, 4, 5, 6

group=order-B:
  consumer-2: 1, 2, 3, 4, 5, 6

group=order-C:
  consumer-1: 1, 2, 3, 4, 5, 6
```

Do not evaluate by line order when merging logs from two terminals: process clocks/flushing can skew line ordering. Use timestamp, event ID, order ID, and sequence to reconstruct the order within each group.

## 7. Control Experiments: Removing Group ID and Collapsing All Orders into One Group

The goal is to understand exactly what message grouping provides.

### 7.1 Control A — Not Setting JMSXGroupID

On a separate lab branch, remove the line:

```java
message.setStringProperty("JMSXGroupID", orderId);
```

Send the same interleaved event stream and run two consumers. The broker may distribute messages according to standard dispatch/prefetch; an order might be delivered to consumer-1 at sequence 1 and then consumer-2 at sequence 2. Outcomes depend on speed and prefetch, so run multiple times to observe.

**Takeaway:** without a group ID, the broker has no information to maintain per-order affinity. Do not require a single run to produce an out-of-order case; observe enough runs or add processing load to expose the distribution behavior.

### 7.2 Control B — Using the Same Group ID for All Orders

Replace:

```java
message.setStringProperty("JMSXGroupID", orderId);
```

with:

```java
message.setStringProperty("JMSXGroupID", "all-orders");
```

All messages are collapsed into a single group. The broker maintains affinity to one consumer, so throughput approaches that of a single consumer processing sequentially. This is a common partition-key mistake: an insufficiently granular group ID eliminates parallelism across orders.

### 7.3 Comparison Table

| Configuration | Per-Order Affinity | Parallelism Across Orders | Per-Order Sequence |
|---|---|---|---|
| No group ID | No | Potentially high | Not guaranteed by grouping |
| `JMSXGroupID = orderId` | Yes | Yes, by group and consumer count | Broker preserves dispatch order within group |
| Same group ID for all orders | Yes, but too coarse | Effectively one lane | Ordered within the lane, throughput is limited |

## 8. Testing Consumer Failure and Group Reassignment

A message group is not a permanent business lease. When a consumer disconnects, the broker may release ownership and assign the group to another consumer. Delivered but uncommitted messages may be redelivered.

Perform in the lab:

1. Increase `EVENTS_PER_ORDER` to 100 and increase order count to 20.
2. Start two consumers, then run the producer.
3. While one consumer is processing, terminate that process abruptly (kill the process rather than shutting down gracefully).
4. Observe the surviving consumer continuing to receive the reassigned groups; un-ACKed messages may be redelivered.
5. Check the sequence and business state of the affected orders.

Expectations:

- Groups owned by the killed consumer can transfer to the surviving consumer.
- Uncommitted messages may reappear; consumers must be idempotent.
- Never assume an order's `consumerId` is immutable across the entire system lifecycle.
- After reconnect, group ownership may change; re-verify logs and per-order ordering.

**Limitation of the in-memory lab map:** `lastSequenceByOrder` is stored only in-process. When a group transfers to another consumer, the new consumer does not know the previous sequence. For rigorous failover testing, add a state table:

```sql
CREATE TABLE order_consumer_state (
    order_id VARCHAR(100) PRIMARY KEY,
    last_applied_sequence BIGINT NOT NULL
);
```

Within a DB transaction, the consumer verifies that the next sequence equals `last_applied_sequence + 1`, applies the business update, and updates the sequence. Unique constraints/row locks or optimistic versioning protect against overlapping processing between the old and new consumer during the failure-detection window.

## 9. Producer Ordering Limits and Multiple Producers

Message grouping can only preserve the order in which messages are received/dispatched by the broker within a group. It does not automatically sort by business timestamp.

For example, two producers send concurrently for the same order:

```text
Producer A: OrderSequence=10
Producer B: OrderSequence=11

Network scheduling:
  broker receives sequence 11 first
  broker receives sequence 10 second
```

The broker cannot know that sequence 10 should arrive first from `JMSXGroupID` alone. If the same order has multiple producers:

- Serialize publishing per order via a single producer partition or an outbox relay with an ordering key.
- Keep `orderSequence` monotonically increasing and unique within the aggregate.
- Have consumers check for gaps/duplicates/out-of-order sequences against durable state.
- If sequence 11 arrives while waiting for 10, hold/retry per workflow rather than applying out of order.
- Do not use `JMSPriority` as a substitute for sequence ordering.

A queue with message groups also does not guarantee that business transactions complete in order if the consumer offloads work to different threads, or if DB/API side effects have varying completion times.

## 10. Classic and Artemis: Similarities and Differences

### 10.1 ActiveMQ Classic

Classic uses the `JMSXGroupID` property to assign messages to a group. The broker maintains group affinity to one consumer and can set the `JMSXGroupFirstForConsumer` property on the first message of a group delivered to a consumer, allowing the application to detect when a group has just been assigned to it.

Classic also supports closing a group using a message with the same `JMSXGroupID` and `JMSXGroupSeq = -1`:

```java
TextMessage closeGroup = session.createTextMessage("close order group");
closeGroup.setStringProperty("JMSXGroupID", "order-A");
closeGroup.setIntProperty("JMSXGroupSeq", -1);
producer.send(closeGroup);
```

This is a provider-specific operation that must be tested on the exact Classic version and client. Only send a close marker when the producer is certain no further valid events remain for the group; if sent prematurely, subsequent messages may be assigned to a different consumer.

### 10.2 ActiveMQ Artemis

Artemis supports message grouping via `JMSXGroupID`. When running a single broker, use the same group ID for an order's messages and verify they are dispatched to the same consumer in order.

When deploying an Artemis cluster, you must verify **cross-node group ownership**. Messages may be load-balanced to other nodes/consumers; configuring the cluster connection's grouping handler is the mechanism for nodes to agree on the group owner. Testing only a single node when a cluster has multiple brokers does not prove ordering in the production topology.

JMS client namespace depends on client type:

- Classic 5.x clients typically use `javax.jms`.
- Artemis Jakarta clients use `jakarta.jms`.

Keep the `JMSXGroupID` property unchanged when switching API namespaces. However, you must test message groups, reconnect, consumer failover, and cluster grouping on the exact Artemis version/client; do not infer behavior merely because code compiles.

### 10.3 What Message Groups Do Not Solve

- Do not provide exactly-once delivery; un-ACKed messages can still be redelivered.
- Do not automatically deduplicate event IDs.
- Do not sort messages arriving from multiple producers by business sequence.
- Do not keep ownership fixed across consumer/broker failover.
- Do not protect ordering if the application executes parallel processing within the same group.
- Do not balance a single hot group across multiple consumers while staying sequential.

## 11. Lab Extension: Adding Sequence Verification and Idempotency in the Database

In the advanced exercise, move `lastSequenceByOrder` from memory to a database. Suggested tables:

```sql
CREATE TABLE order_events (
    event_id VARCHAR(120) PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL,
    sequence_no BIGINT NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (order_id, sequence_no)
);

CREATE TABLE orders (
    order_id VARCHAR(100) PRIMARY KEY,
    last_sequence BIGINT NOT NULL,
    status VARCHAR(40) NOT NULL
);
```

Consumer transaction:

1. Start a DB transaction and lock the order row (`SELECT ... FOR UPDATE`) or use an optimistic version.
2. Check whether `event_id` already exists; if so, verify the payload and skip the duplicate.
3. Require `sequence_no = last_sequence + 1`.
4. Insert the event and update the order status in the same transaction.
5. Commit the DB, then commit the JMS session.

If there is a sequence gap, roll back JMS to retry after the earlier event arrives or route to an investigation workflow. Do not ACK sequence 12 and skip sequence 11; doing so destroys the ability to recover correct order. For prolonged retries, add delay/backoff and a DLQ to prevent a poison event from blocking the queue indefinitely.

## 12. Acceptance Checklist

- [ ] Lab queue is empty before running the baseline.
- [ ] Producer sets `JMSXGroupID` to a stable order ID on every event.
- [ ] Each message has an increasing `orderSequence` per order.
- [ ] Producer sends interleaved orders using one session with deterministic ordering.
- [ ] Both consumers are ready before the producer sends.
- [ ] The same group is processed by the same consumer within an ownership period.
- [ ] Each order's sequence neither decreases nor skips in the baseline.
- [ ] Different orders are distributed in parallel when enough consumers/groups exist.
- [ ] Processing inside each consumer is sequential; ACK/commit occurs after processing completes.
- [ ] Consumer failure produces redelivery/reassignment that is observed and reconciled.
- [ ] Duplicate events do not create duplicate business effects.
- [ ] Multiple producers for the same order are serialized or sequence-checked at the consumer.
- [ ] If using an Artemis cluster, cross-node grouping handler is tested.
- [ ] Message groups are not treated as exactly-once or global FIFO.

## 13. Self-Assessment Exercises

1. If 100 orders are sent with 2 consumers and `JMSXGroupID=orderId`, how many orders can the broker process in parallel?
2. If all messages use `JMSXGroupID=customerId`, what happens to throughput when one customer has many orders?
3. Why is `orderSequence` still needed even with `JMSXGroupID`?
4. If producer A sends sequence 5 and producer B sends sequence 6 concurrently, how can the broker ensure sequence 5 arrives first?
5. What happens to uncommitted messages when the consumer owning a group is killed?
6. Why is the local `lastSequenceByOrder` map insufficient for production failover?
7. When must async workers be serialized per group even though the broker dispatches the group to the same consumer?
8. What is Classic `JMSXGroupSeq=-1` used for and why must it be used cautiously?
9. Why does an Artemis cluster need to test the grouping handler even when a single-broker lab works correctly?
10. How does message grouping differ from durable subscriptions and consumer priority?

**Conclusion:** To preserve per-order ordering, the producer must attach **the same `JMSXGroupID` to every event of an order**, while emitting events in a stable business sequence. The broker uses the group ID to maintain affinity and dispatch sequentially within the group, allowing different orders to still execute in parallel. Applications must process synchronously per group, commit after business processing, prevent duplicates on redelivery, and check durable sequence state on consumer failover. With multiple producers or an Artemis cluster, additional serialization/grouping coordination and testing on the real topology are required; `JMSXGroupID` does not by itself provide global ordering or exactly-once delivery.
