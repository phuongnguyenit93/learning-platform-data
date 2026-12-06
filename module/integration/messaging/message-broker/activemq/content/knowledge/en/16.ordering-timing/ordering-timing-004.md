# Closing Groups, Rebalancing Groups, and Limits When One Group Overloads

> **Chapter:** Ordering and Timing  
> **Course Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic and Artemis in asynchronous messaging with queues/topics, routing, Java/JMS, acknowledgments, transactions, redelivery, DLQ, security, and reliable broker operations.  
> **Focus:** Closing a **JMS message group**, reassigning ownership when a group ends or consumers change, and handling a **hot group** when one group key accounts for most of the traffic. Java examples use ActiveMQ Artemis 2.40.0 with `jakarta.jms`; ActiveMQ Classic differences are called out separately.

## 1. Problem: Four Consumers Yet One Group Still Bottlenecks

Queue `lab.order.groups` receives order-update messages. Each message sets `JMSXGroupID = orderId` so changes for the **same order** stay on the same consumer while the group is owned. There are four workers, but one high-volume order or tenant generates most of the messages.

~~~text
ANYCAST queue lab.order.groups
│
├── order-hot: H1,H2,H3,H4,H5,H6,... -> Consumer W1 (holds group)
├── order-021: A1,A2,A3           -> Consumer W2
├── order-022: B1,B2              -> Consumer W3
└── order-023: C1,C2              -> Consumer W4

W1 is constantly busy, while W2..W4 may sit idle.
Adding W5 does not automatically turn H1..H6 into parallel work.
~~~

Because messages of **one group** must be processed in one logical sequence, message grouping creates **affinity** between a group and a consumer. That is precisely why this mechanism helps correctness yet can create bottlenecks.

Three distinct concepts:

1. **Closing a group:** sending the special message `JMSXGroupSeq=-1` to signal the boundary ending a logical sequence and allow the broker to release the group association.
2. **Reassigning/rebalancing groups:** the broker can choose another consumer when a group is no longer held, when a consumer drops, or when an appropriate rebalance mechanism triggers.
3. **Resolving group overload:** changing the group key, reducing processing time, or throttling traffic when business invariants permit; **closing or rebalancing does not automatically increase the number of concurrent consumers processing a single group**.

This lesson dives deep into these three areas rather than repeating the queue/topic overview.

## 2. How Does Group Ownership Actually Work?

A JMS producer sets at least the `JMSXGroupID` property:

~~~java
TextMessage message = session.createTextMessage("order updated");
message.setStringProperty("JMSXGroupID", "order-1029");
message.setIntProperty("JMSXGroupSeq", 7);
producer.send(message);
~~~

| Field | Role | Limitation |
|---|---|---|
| `JMSXGroupID` | Sequence key for the group; used by the broker to maintain affinity for messages in the same group on one queue | Not an idempotency key; not a system-wide mutex |
| `JMSXGroupSeq > 0` | Producer-supplied index for a logical sequence | Does not force the broker to reorder messages the producer sent out of order |
| `JMSXGroupSeq = -1` | Group-closing marker | Does not purge the queue, discard data, or automatically move the entire backlog to another worker |
| `JMSXGroupFirstForConsumer` | First-for-consumer indicator provided by certain providers/configs | Must not be assumed to exist by default or to mean “seq=1” |
| `eventId`, `aggregateVersion` | Business fields for deduplication and DB update ordering checks | Do not replace the broker's group ownership mechanism |

An often-overlooked detail is **group ID normalization**. `tenant-1` and `Tenant-1` are different strings; accidentally creating two groups lets the same aggregate be processed in parallel. If multiple producers emit for one aggregate, all must use the **same key-generation rule**.

### 2.1. Group Ownership State Map

~~~mermaid
stateDiagram-v2
    [*] --> Free: No consumer owns the group yet
    Free --> W1: Broker assigns on dispatch
    W1 --> W1: Subsequent messages with same JMSXGroupID
    W1 --> Free: Group closed / consumer leaves / rebalance
    Free --> W2: May pick another consumer
    Free --> W1: May also pick the same consumer again
    W2 --> Free: Close / leave / rebalance
~~~

- The broker attempts to keep deliveries of the same group on **one owner at a time** per group policy.
- Ownership can change when a release condition occurs.
- **There is no guarantee** that a group after closing will go to a different consumer.
- A newly joining consumer **does not by default** cause the broker to redistribute all active groups.
- Behavior must be evaluated alongside backlog, in-flight deliveries, ACKs, routing, and the broker version's policies.

The same `JMSXGroupID` across **two different queues** does not create a shared cross-queue owner. With topics/multicast, subscriptions have separate consumption queues. If there are multiple brokers/clusters, grouping configuration across nodes must be evaluated separately; do not assume identical property strings automatically create a cluster-wide lock.

### 2.2. Grouping Is Not a Sequence-Number Reorderer

For example, producer P1 sends `seq=3`, producer P2 sends `seq=2`, and then P1 sends `seq=1` from different connections. The broker **does not inherently hold messages 3 and 2 waiting for 1** like a reorder buffer. `JMSXGroupSeq` does not replace actual enqueue order or an application versioning protocol.

If **business commit** ordering per aggregate is required, design a reliable `aggregateVersion` source (such as DB versioning/outbox), ensure appropriately sequenced emission, and enforce a version guard on the consumer. Group affinity is only **one link in the chain**.

## 3. Closing a Group with a `JMSXGroupSeq=-1` Message

The producer sends a message with the **same `JMSXGroupID`** and sequence number **-1**. This message is still delivered to the consumer like a normal message; the consumer must process and ACK/commit it according to the chosen contract.

~~~text
                  Broker queue                   Consumer holding G
send(G,seq=1)  ------------------------------->  process G1 -> ACK
send(G,seq=2)  ------------------------------->  process G2 -> ACK
send(G,seq=3)  ------------------------------->  process G3 -> ACK
send(G,seq=-1) ------------------------------->  receive CLOSE -> ACK/commit
                                                        |
                                             group eligible for release
                                                        |
send(G,epoch2) ------> broker picks new or old owner --> receive next
~~~

**The -1 marker is not a data-deletion administrative operation.** It carries meaning for **group assignment**. The closing message must pass through normal routing and delivery; once the producer sends/commits the marker, **you cannot conclude** the consumer has already ACKed it.

### 3.1. When Can the Old Batch Be Considered Safely Closed?

If the business requirement is “do not process events of the new epoch before the old epoch completes,” the application must enforce a **processing barrier**:

1. The producer (or producer coordinator) confirms no older messages are still being emitted for the group.
2. Send the `JMSXGroupSeq=-1` marker **after** the old-epoch events in guaranteed send order.
3. The consumer processes prior messages, receives the marker, and ACKs/commits the marker only once the epoch-end condition is genuinely satisfied.
4. A **reliable application completion signal** (e.g., DB status/completion event) authorizes the producer to start the new epoch when invariants demand a strict barrier.

The fourth condition is especially critical when multiple producers or services publish to the same group. **A JMS producer committing the marker is not a business ACK from the consumer.**

If a consumer rolls back the marker message, it can be redelivered; do not declare the group closed as intended solely from a “close sent” log. Exact ownership-release timing should be verified per broker/version and ACK state.

### 3.2. Closing a Group Does Not Necessarily Move It to Another Worker

Suppose W1 owns `order-42` and W2 is idle. After the -1 marker is processed, the broker is permitted to form the next association. Depending on dispatch, consumer availability, and the group map, it may **assign it back to W1**.

Therefore, a test may only conclude:

- The **close marker** was received and committed.
- Events after the marker were processed under the group's subsequent association.
- If the group moves to W2, that is a **possible outcome**, not a mandatory pass criterion.

If you want to demonstrate an easily visible **reassignment**, you can have the owning worker close its connection after finishing, then send a new event and observe the surviving worker. However, note explicitly that **consumer leave** is also a cause of association release; do not attribute all results solely to the close marker.

## 4. Close, Rebalance, and Failover Are Different Events

| Event | Scope | Verification Note |
|---|---|---|
| `JMSXGroupSeq=-1` | Actively ends a **group** | Wait for marker processing/ACK; does not mean deleting the queue |
| Consumer `close()` | Consumer leaves the queue; groups it held can be reassigned | Check unACKed messages, reconnect, and timing |
| Connection loss/process crash | Broker detects worker is gone, may redeliver | Idempotency mandatory if DB committed before ACK |
| New consumer added | Changes available consumer count | Existing groups may stay pinned to current owners without rebalancing |
| Group rebalance | Broker adjusts associations across groups | Does not split a single group across multiple parallel owners |
| Broker restart/HA failover | Topology/ownership changes | Can change assignments; test replay and business order |

### 4.1. Classic and Artemis Differ at the Configuration Layer

**ActiveMQ Classic 5.x** uses `JMSXGroupID`, supports the `JMSXGroupSeq=-1` marker, and provides group map strategies such as buckets/hashing and caching. When multiple groups map into the same bucket, they can bind to the same consumer, losing concurrency between otherwise independent groups. The provider can set `JMSXGroupFirstForConsumer` so the application knows when a group's first message is delivered to a consumer.

**ActiveMQ Artemis** provides `group-buckets`, `group-rebalance`, `group-rebalance-pause-dispatch`, and `group-first-key` in queue/address settings on supported versions. Those options govern mapping and redistribution **across groups**, without relaxing the sequential requirement of **a single group**.

Pure Artemis Core API has its own native group ID representation (e.g., header `_AMQ_GROUP_ID`). The Java examples in this lesson use **JMS**, so `JMSXGroupID` and `JMSXGroupSeq` are set on the JMS message.

Do not copy Artemis `broker.xml` XML into Classic's `activemq.xml`, or pick the Classic client merely because both brokers listen on port 61616. To compare behaviors, keep the experiment goal clear and pick the **matching broker/client/config version**.

## 5. Configuring Artemis to Observe Group Lifecycle

For Artemis with a dedicated ANYCAST lab queue, the snippet below is placed **inside the existing `<addresses>`** of `broker.xml`:

~~~xml
<address name="lab.order.groups">
    <anycast>
        <queue name="lab.order.groups"/>
    </anycast>
</address>
~~~

If the queue already exists or the test environment has auto-create enabled, do not create duplicate addresses/queues. Lab data should run on a queue isolated from production.

### 5.1. Address Settings for Rebalance/Buckets

Snippet **inside `<address-settings>`** of Artemis:

~~~xml
<address-setting match="lab.order.groups">
    <group-buckets>128</group-buckets>
    <group-rebalance>true</group-rebalance>
    <group-rebalance-pause-dispatch>true</group-rebalance-pause-dispatch>
    <group-first-key>JMSXGroupFirstForConsumer</group-first-key>
</address-setting>
~~~

If `<address-setting match="lab.order.groups">` already exists, **merge the attributes** into the same rule instead of adding duplicate/conflicting configuration. This example targets an Artemis version supporting these elements; verify against the running broker before applying and restart/reload per the configuration procedure.

| Attribute | Purpose | Trade-off |
|---|---|---|
| `group-buckets` | Limits bucket count for broker group-mapping management | Bucket collisions can put multiple groups on the same consumer; 128 is for lab use only |
| `group-rebalance` | Allows rebalancing associations when the consumer set changes per supported mechanism | Group ownership can shift and add coordination overhead |
| `group-rebalance-pause-dispatch` | Coordinates pausing dispatch during rebalance per broker support to drain affected deliveries | Can increase latency during membership changes |
| `group-first-key` | Property name set by the broker to identify a group's first message to a consumer | Assignment signal only; does not mean `seq=1` or processed history |

**Note:** explicit close can be used **without enabling group rebalance**. Rebalancing serves to redistribute groups when the consumer set changes; it does not replace logical boundaries created by the producer.

Do not assume increasing `group-buckets` automatically fixes a hot group: collision among **multiple groups** and one overly hot group are **two different causes**.

## 6. Java Lab: Two Competing Consumers and the Group-Closing Marker

Examples use **JDK 17**, **Artemis 2.40.0**, and Jakarta JMS 3.1. Assume an Artemis broker is running at `tcp://127.0.0.1:61616` with an acceptor suitable for the native client and a user permitted to send/consume queue `lab.order.groups`.

### 6.1. Maven

Structure:

~~~text
group-lifecycle-lab/
├── pom.xml
└── src/main/java/lab/GroupLifecycleLab.java
~~~

`pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab</groupId>
  <artifactId>group-lifecycle-lab</artifactId>
  <version>1.0.0</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.apache.activemq</groupId>
      <artifactId>artemis-jakarta-client</artifactId>
      <version>2.40.0</version>
    </dependency>
    <dependency>
      <groupId>jakarta.jms</groupId>
      <artifactId>jakarta.jms-api</artifactId>
      <version>3.1.0</version>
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
~~~

### 6.2. Producer and Worker Runnable in Separate Terminals

Create `src/main/java/lab/GroupLifecycleLab.java`:

~~~java
package lab;

import java.util.concurrent.TimeUnit;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class GroupLifecycleLab {
    private static final String QUEUE_NAME = "lab.order.groups";
    private static final String HOT = "order-hot";
    private static final String COLD = "order-cold";

    private GroupLifecycleLab() {}

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            throw new IllegalArgumentException(
                "Modes: worker <name> | seed | close | next | stress");
        }

        String url = System.getenv().getOrDefault(
            "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = requiredEnv("BROKER_USER");
        String password = requiredEnv("BROKER_PASSWORD");
        ConnectionFactory factory = new ActiveMQConnectionFactory(url);

        if ("worker".equals(args[0])) {
            if (args.length != 2) {
                throw new IllegalArgumentException("worker requires a name");
            }
            runWorker(factory, user, password, args[1]);
            return;
        }

        try (JMSContext ctx = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue queue = ctx.createQueue(QUEUE_NAME);
            switch (args[0]) {
                case "seed" -> {
                    for (int i = 1; i <= 5; i++) {
                        publish(ctx, queue, HOT, "e1", i,
                                "hot-" + i);
                        if (i <= 3) {
                            publish(ctx, queue, COLD, "e1", i,
                                    "cold-" + i);
                        }
                    }
                }
                case "close" -> publish(ctx, queue,
                        HOT, "e1", -1, "END_EPOCH_1");
                case "next" -> {
                    for (int i = 1; i <= 3; i++) {
                        publish(ctx, queue, HOT, "e2", i,
                                "new-" + i);
                    }
                }
                case "stress" -> {
                    for (int i = 1; i <= 60; i++) {
                        publish(ctx, queue, HOT, "stress", i,
                                "hot-stress-" + i);
                        if (i % 3 == 0) {
                            String otherGroup = "order-cold-" + (i / 3);
                            publish(ctx, queue, otherGroup, "stress", 1,
                                    "cold-stress-" + (i / 3));
                        }
                    }
                }
                default -> throw new IllegalArgumentException(
                        "Invalid mode: " + args[0]);
            }
        }
    }

    private static void publish(
            JMSContext ctx, Queue queue,
            String group, String epoch, int seq, String body)
            throws Exception {
        TextMessage m = ctx.createTextMessage(body);
        m.setStringProperty("JMSXGroupID", group);
        m.setIntProperty("JMSXGroupSeq", seq);
        m.setStringProperty("eventId", group + ":" + epoch + ":" + seq);

        ctx.createProducer()
            .setDeliveryMode(DeliveryMode.PERSISTENT)
            .send(queue, m);
        ctx.commit(); // Commit the producer-side JMS transaction.

        System.out.println("PUBLISHED group=" + group
                + " seq=" + seq + " epoch=" + epoch);
    }

    private static void runWorker(ConnectionFactory factory,
            String user, String password, String name) throws Exception {

        // Each process uses one transacted Session/Consumer.
        try (JMSContext ctx = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            JMSConsumer consumer = ctx.createConsumer(
                    ctx.createQueue(QUEUE_NAME));
            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(120);

            System.out.println("WORKER_START " + name);
            while (System.nanoTime() < deadline) {
                Message m = consumer.receive(1000);
                if (m == null) {
                    continue;
                }
                try {
                    String group = m.getStringProperty("JMSXGroupID");
                    int seq = m.getIntProperty("JMSXGroupSeq");
                    String eventId = m.getStringProperty("eventId");
                    String body = m.getBody(String.class);

                    boolean first = m.propertyExists(
                            "JMSXGroupFirstForConsumer")
                            && m.getBooleanProperty(
                                    "JMSXGroupFirstForConsumer");

                    System.out.println("RECEIVED worker=" + name
                            + " group=" + group
                            + " seq=" + seq
                            + " firstForConsumer=" + first
                            + " eventId=" + eventId
                            + " body=" + body);

                    if (HOT.equals(group) && seq != -1) {
                        Thread.sleep(300); // Simulate hot group.
                    }

                    // Production: DB transaction + idempotency before ACK.
                    ctx.commit(); // ACK delivery via JMS transaction.
                    System.out.println((seq == -1
                            ? "CLOSE_MARKER_COMMITTED"
                            : "MESSAGE_COMMITTED")
                            + " worker=" + name
                            + " group=" + group
                            + " seq=" + seq);
                } catch (Exception e) {
                    System.err.println("WORKER_FAILED " + e.getMessage());
                    ctx.rollback();
                    throw e; // Do not loop a poison message infinitely in the lab.
                }
            }
            System.out.println("WORKER_STOP " + name);
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + name);
        }
        return value;
    }
}
~~~

**Important design choices:**

- `publish` uses **`JMSXGroupID`**, `JMSXGroupSeq`, and `ctx.commit()`; producer commit does **not** mean the consumer has ACKed.
- Each worker has its **own Session**; therefore, two workers can receive different groups. Callbacks/workers never share a single JMS Session.
- Consumer ACKs via `ctx.commit()` **after** simulated processing; logging success is not a real DB transaction. Production requires a business commit and deduplication by `eventId` before JMS commit.
- `CLOSE_MARKER_COMMITTED` is printed once the consumer commits the marker. It is a convenient observation point for phasing the lab; production should use a real completion/status protocol.
- `firstForConsumer` may be absent if the broker does not attach the property; `false` does not guarantee the group was never reassigned.
- `eventId` here is illustrative from group/epoch/seq. Never use `JMSXGroupSeq` as a system-wide idempotency key.

### 6.3. Running Two Workers to Observe Affinity

Set the lab broker environment variables (PowerShell):

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61616"
$env:BROKER_USER = "lab"
$env:BROKER_PASSWORD = "lab-broker-password"
mvn -q -DskipTests package
~~~

Open two worker terminals, in the same Maven directory, with the same set of environment variables:

~~~powershell
# Terminal W1
mvn -q exec:java "-Dexec.mainClass=lab.GroupLifecycleLab" "-Dexec.args=worker W1"
~~~

~~~powershell
# Terminal W2
mvn -q exec:java "-Dexec.mainClass=lab.GroupLifecycleLab" "-Dexec.args=worker W2"
~~~

Each worker runs for about **120 seconds**. In a third terminal, send the initial batch:

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.GroupLifecycleLab" "-Dexec.args=seed"
~~~

Example output (**exact assignment is not mandatory**):

~~~text
RECEIVED worker=W1 group=order-hot seq=1 ...
MESSAGE_COMMITTED worker=W1 group=order-hot seq=1
RECEIVED worker=W1 group=order-hot seq=2 ...
MESSAGE_COMMITTED worker=W1 group=order-hot seq=2
RECEIVED worker=W2 group=order-cold seq=1 ...
MESSAGE_COMMITTED worker=W2 group=order-cold seq=1
~~~

Both `order-hot` and `order-cold` may be assigned by the broker to the same worker; that is not a test failure. Verify the owner and processing sequence **per individual group**.

Wait until logs show all **5 hot messages and 3 cold messages** committed. Send the close marker:

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.GroupLifecycleLab" "-Dexec.args=close"
~~~

Wait for a worker to print:

~~~text
RECEIVED ... group=order-hot seq=-1 ... END_EPOCH_1
CLOSE_MARKER_COMMITTED worker=... group=order-hot seq=-1
~~~

Once the marker is processed, send the next epoch:

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.GroupLifecycleLab" "-Dexec.args=next"
~~~

Observe which worker owns `order-hot` in the new epoch. **W1 may still continue receiving it**; the test does not require switching to W2. To demonstrate reassignment more visibly, you can have the owning worker leave gracefully and observe the remaining worker, though that combines **consumer leave** with closing.

### 6.4. Testing a Hot Group

In an isolated test queue with old messages already drained, run:

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.GroupLifecycleLab" "-Dexec.args=stress"
~~~

The producer publishes **60 messages** into a single group `order-hot` and **20 messages** across 20 cold groups. The worker simulates **300 ms** per hot message, so 60 hot messages require roughly **18 seconds of sequential processing**, excluding overhead.

Increasing workers from 2 to 4 helps distribute cold groups faster, but **does not make two consumers process a single hot group concurrently**. If messages remain from a previous run or other consumers are active, reconcile message IDs/event IDs before diagnosing a bottleneck.

## 7. Formula Explaining Why a Hot Group Does Not Scale Linearly

Let:

- \(\lambda\): message arrival rate to the queue, in messages/second.
- \(p\): fraction of messages belonging to one hot group `G`.
- \(\lambda_G=p\lambda\): arrival rate of the hot group.
- \(s_G\): average processing time for one message in the group.
- \(\mu_G\approx 1/s_G\): ideal service rate of **one sequential processing stream** for the group.

The condition for not accumulating unbounded backlog for that group (in a simple model) is:

\[
\lambda_G<\mu_G.
\]

**Example:** the queue receives **120 msg/s**; one tenant accounts for **60%**, so \(\lambda_G=72\) msg/s. A worker needs **100 ms** per message of that tenant, so \(\mu_G\approx 10\) msg/s. The group's arrival rate exceeds capacity by about **62 msg/s**, and that group's backlog grows continuously. Adding more consumers **does not change** this inequality while that group must stay sequential.

Hence, ask **at what level ordering is actually required**, rather than scaling consumer count solely by total message rate.

### 7.1. A Truly Hot Group Differs from Bucket Collisions

| Phenomenon | Nature | Mitigation |
|---|---|---|
| **Truly hot group** | A single `JMSXGroupID` dominates traffic | Reduce service time, rate limit, split keys if invariants allow |
| **Bucket collision** | Independent groups hash to the same bucket and get pinned to one consumer | Tune group map/buckets and inspect actual distribution |
| **Slow worker** | Prolonged DB/API/GC/locks on current owner | Profile/timeouts/downstream capacity |
| **Overly wide prefetch** | Client holds many deliveries, skewing distribution | Tune prefetch/consumer window, measure latency |
| **Out-of-order producer** | Multiple producers per aggregate lack a reliable sequence source | Aggregate versioning, serialize sends, or DB state checks |

You cannot conclude a collision merely from “two groups landed on the same worker”: the broker can legitimately choose the same worker **even without any collision**. Measure many groups/buckets and compare policies.

### 7.2. Why Closing Groups Repeatedly Does Not Solve Throughput

Splitting a strictly ordered 100-message sequence into 10 epochs and sending a -1 marker after each epoch still keeps all 100 messages serialized in time if a new epoch **starts only after the previous epoch finishes**. Switching workers between epochs does not turn them into 100 parallel jobs.

If you allow epochs to **overlap** for speed, you have **relaxed the business ordering invariant**. That may be valid if operations are independent or commutative, but requires version guards and dedicated verification—not a free feature of the -1 marker.

## 8. Strategies for Handling an Overloaded Group

### 8.1. Choose the Narrowest Key That Still Protects Business Correctness

If the requirement is **updates of the same order in sequence**, yet `JMSXGroupID=tenantId`, one large tenant accidentally serializes **all of its orders**.

You can switch to `JMSXGroupID=orderId`:

~~~text
Before:
tenant-1 -> [order A, B, C, D ...] -> One consumer

After:
order-A -> [A1,A2,A3] -> Consumer X
order-B -> [B1,B2]    -> Consumer Y
order-C -> [C1,C2]    -> Consumer Z
~~~

Do this only if orders are independent. If the problem is an **account balance** requiring ordering across the whole account, do not arbitrarily replace `accountId` with `transactionId` just to boost throughput.

### 8.2. Split Workstreams While Keeping Invariants Explicit

Some workloads can split keys by subtask type, e.g., `orderId:notification` and `orderId:invoice`, **if** those two streams can genuinely run independently. If both mutate the same state, versioning/CAS/optimistic locking is required.

Adding a **random suffix** on the same aggregate merely to spread load is dangerous: it destroys affinity and causes dependent operations to execute concurrently.

### 8.3. Reduce Service Time

If you must keep a single group:

- Optimize DB queries/indexes/transactions; avoid holding transactions open across slow API calls.
- Configure timeouts and concurrency limits to downstream services, with appropriately sized connection pools.
- Offload deferrable side effects to another pipeline **if handoff is durable**; never ACK the original message after merely pushing a task to an in-memory queue.
- Leverage business batching/coalescing **when ordering and atomicity remain preserved**.
- Use idempotency and aggregate versioning for safe redelivery handling.

If an external API rate-limits requests, adding workers usually just creates more 429 errors; rate limiting/backpressure is needed rather than more connections.

### 8.4. Separate Lanes for Hot Groups

You can route a hot group to a dedicated queue/lane so it does not slow down other groups. However, migration requires a **barrier/drain**: avoid processing the same aggregate concurrently on both the old and new queues. Message grouping maintains affinity only **within a queue**, and does not enforce cross-queue ordering.

## 9. Incidents That Clarify Ordering Boundaries

### 9.1. Consumer Crashes After DB Commit, Before JMS ACK

~~~text
G: m1 -> m2 -> m3 ...
Consumer A receives m1, writes DB successfully.
A crashes before JMS ACK/commit.
Broker detects A is gone; m1 may be redelivered.
Group is reassigned; consumer B may reprocess m1.
~~~

This is **at-least-once delivery**, not a message grouping bug. Consumer B must deduplicate by `eventId`, check `aggregateVersion`, and apply the business effect only if not already done. `JMSXGroupSeq` is **not enough** as a dedup key: sequence numbers can repeat in new epochs, or producers may not guarantee uniqueness.

### 9.2. Early ACK Breaks the Closing Boundary

Suppose A receives `m3`, hands processing of `m3` off to a thread pool, and ACKs immediately. A then receives the -1 marker, ACKs it, and the broker releases the group. Consumer B starts the new epoch while A's thread pool is still writing `m3` to the DB.

This is an application bug—**ACKing before business commit**—not a failure of the grouping guarantee. Fix: ACK only after processing truly finishes; when DB and JMS transactions are separate, idempotency is still required.

### 9.3. Poison Messages and DLQ Do Not Completely Protect Business Order

If `m5` rolls back repeatedly and moves to the DLQ after max attempts, the broker can proceed to dispatch `m6` per policy. Yet the business state is **missing step m5**; moving to DLQ does not restore the application invariant.

Define clear policies: which messages can be skipped, which must halt the group, how DLQ re-drives verify versions, and when close markers may be sent. Do not assume the broker automatically rejects `JMSXGroupSeq=6` because `seq=5` went to the DLQ.

### 9.4. Concurrent Producers and DB Commit Order

A single producer session sending `seq=1,2,3` back-to-back is a simplified condition for observation. Two producers for the same group, a retried message, or a delayed outbox relay can make **enqueue order** differ from business order. Group affinity does not sort messages by `JMSXGroupSeq`.

Design a reliable `aggregateVersion` source and verify it on the consumer, or serialize publication per aggregate. Never skip version guards just because “grouping should keep things in order.”

## 10. Operational Verification: What to Look For on the Broker and in Logs

A useful log line:

~~~text
timestamp, brokerId, queue, workerId,
groupId, eventId, aggregateVersion, groupSeq,
JMSMessageID, JMSRedelivered, JMSXDeliveryCount,
receivedAt, businessCommittedAt, jmsCommittedAt
~~~

Do not emit raw `groupId` into metric labels if cardinality is high or customer IDs are sensitive. Use buckets/cohorts, controlled hashing in logs, and sampling.

| Metric | Question Answered |
|---|---|
| Queue depth, oldest-message age | Is backlog breaching SLA? |
| Enqueue/dequeue rate | Total queue load and overall processing capacity? |
| Delivering/in-flight | Are many messages dispatched yet unACKed? |
| Consumer count | Are workers still subscribed? |
| Per-group processing duration | Is one group/key cohort taking abnormally long? |
| Redelivery/DLQ count | Are poison messages or retries clogging the stream? |
| Group association/group-map statistics (if available) | Are many groups pinned to one owner or colliding? |
| Rebalance count/first-group marker (if available) | Is ownership flapping continuously after deploys? |

### 10.1. Test Matrix

| Test | Action | Reasonable Evidence |
|---|---|---|
| Affinity | Two workers, multiple messages in same group | Stable single owner under fault-free conditions |
| Close group | Send `seq=-1`, wait for consumer ACK | Marker processed; group eligible for next association |
| Post-close | Send new epoch with same group ID | New messages received; owner **may stay the same or change** |
| Worker leaves | Close worker holding a group while backlog exists | Broker reassigns; unacked deliveries may redeliver |
| Add consumer | Add a worker while existing groups are active | Check whether policy rebalances or not; do not assume |
| Hot key | 60 hot / 20 cold, increase worker count | Hot stays sequential, cold gains scaling opportunity |
| Bucket collision | Compare grouping with different bucket counts in lab broker | Measure many groups/assignments; avoid single-run conclusions |
| Failure/rollback | Simulate consumer failure mid-group | Idempotency, DLQ, and aggregate version protect business state |

Never test by purging an unauthorized production queue. Use dedicated queues, clearly identified seeds, and inspect state after each phase. When results differ across Classic/Artemis or broker releases, inspect **version, config, and in-flight state** rather than relying on hardcoded count expectations.

## 11. Misconceptions to Eliminate

| Misconception | Rebuttal |
|---|---|
| “Adding workers splits a hot group evenly.” | Group affinity intentionally keeps the same group on one owner during stable operation |
| “Closing a group deletes the last message.” | The -1 marker is still a message that must be processed/ACKed |
| “After close, the broker must pick a different consumer.” | It may pick the previous consumer again |
| “`JMSXGroupSeq` is used by the broker to auto-sort messages.” | Producer declares sequence; business order must be enforced separately |
| “Enabling rebalance solves hot keys.” | Rebalancing redistributes across groups, not splitting one group into N lanes |
| “First-for-consumer means the first message of the epoch.” | It describes assignment/dispatch, not proof of producer sequence |
| “Identical group IDs guarantee order across all queues and brokers.” | Association is scoped per queue/topology, not a global lock |
| “JMS ACK means the business DB succeeded.” | True only if the application committed the DB in order and handled errors |
| “The -1 marker can be sent anytime.” | If other producers or old business effects are in-flight, closing early can break ordering |

## 12. Reasoning Exercises

**Question 1 — A close marker was sent and immediately followed by a new epoch. Are you sure the old consumer finished processing?**  
No. Producer commit only marks send success; if business logic requires a barrier, wait for proof that the marker/old sequence was **processed and ACKed**, or use a separate completion protocol.

**Question 2 — The close marker was ACKed, yet W1 still receives the new epoch even though W2 is idle. Is the broker buggy?**  
No. Closing makes the group eligible for reassignment; it does not force a different consumer.

**Question 3 — One tenant accounts for 90% of the queue and group ID is `tenantId`. Will 16 workers instead of 4 help?**  
It will not solve that tenant's sequential bottleneck. Check whether invariants allow `orderId` or more independent lanes; if not, reduce service time and apply rate limiting.

**Question 4 — A worker committed the DB and crashed before JMS ACK; after reassignment, the message is redelivered. What is the right behavior?**  
Deduplicate by event ID and check aggregate version; the redelivery produces no second side effect yet is ACKed after confirming business state.

**Question 5 — Why can increasing bucket count help many groups but not a single hot group?**  
Bucket collisions force **independent groups** onto the same consumer; reducing collisions improves distribution across many groups. A single hot group still must be processed sequentially regardless of bucket count.

**Question 6 — When should `JMSXGroupSeq=-1` be used?**  
When a **logical sequence-ending boundary** exists that the producer can guarantee and the consumer can confirm—not arbitrarily every N messages to “speed up” a group that still requires ordering.

## 13. Implementation Checklist

- [ ] Group ID is normalized and scoped to invariants, avoiding overly broad serialization.
- [ ] Producers for the same aggregate have a sequence/version source and coordinate sending closing markers.
- [ ] Close marker uses the exact group ID, `JMSXGroupSeq=-1`, and is ACKed/committed as a real message.
- [ ] New epoch starts only after a safe boundary if business effects must not overlap.
- [ ] Distinguished **close group**, **rebalance**, **consumer leave**, and **broker failover**.
- [ ] Does not promise the post-close owner will differ from the previous owner.
- [ ] Group map/bucket policy measured against actual cardinality and skew.
- [ ] No early ACKs; idempotency + aggregate version guards handle redeliveries.
- [ ] DLQ/re-drive has explicit rules on impact to business ordering.
- [ ] Artemis and Classic XML configurations are not mixed.
- [ ] Metrics cover backlog, processing latency, distribution/group ownership, and consumer health.
- [ ] Tested at least one hot group, consumer crash, and group close/next cycle.

## 14. Technical Conclusion

**`JMSXGroupSeq=-1` closes a message group sequence so the broker can release the association; it does not purge the queue, remove the ACK requirement, or guarantee the next consumer will be different.** Rebalancing adjusts mappings **across multiple groups** when broker conditions change, but creates no parallel capacity within **a single group** that still must preserve order.

When a group overloads, solve the true **serialization constraint**: choose the narrowest group key that still preserves invariants, shorten processing time, throttle incoming load, or split tasks into independent streams when business rules allow. Whether on ActiveMQ Classic or Artemis, you must still combine **ACK after business commit, idempotency, version checks, controlled redelivery/DLQ, and per-group monitoring** to guarantee meaningful ordering at the business layer.
