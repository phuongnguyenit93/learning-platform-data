# Ordering and Data Availability Limits in a Network of Brokers

> **Chapter:** Multi-Broker Connections  
> **Scope:** **Apache ActiveMQ Classic — Network of Brokers** (store-and-forward between independent brokers, typically using OpenWire). Not equivalent to **Artemis HA replication/shared-store** or Artemis cluster connections.  
> **Goal:** Explain why demand-based broker message forwarding **does not guarantee global FIFO**, why **clients that have failed over** may still be unable to read messages stored on a failed broker, and how to design/test limits on ordering, persistence, consumer migration, partitions, duplicates, and recovery.

## 1. "Two Brokers Connected Together" Does Not Mean One Queue Has Two Copies

Consider two ActiveMQ Classic brokers:

- **Broker A:** producer sends 100 messages to queue `orders.work`.
- **Broker B:** a consumer for the same queue `orders.work` is active.
- A `networkConnector` from A to B learns about the consumer on B and forwards messages on demand.

```mermaid
flowchart LR
    P["Producer\nconnects to A"] --> A[("Broker A\nSeparate KahaDB")]
    A -->|"network bridge\nstore-and-forward"| B[("Broker B\nSeparate KahaDB")]
    B --> C["Consumer\nconnects to B"]
    A -. "A and B do not automatically replicate the entire journal" .- B
```

**Network of Brokers is a message-transfer mechanism between brokers with separate storage, not HA replication.** According to Classic documentation, a queue message is owned by one broker at any logical point in store-and-forward, and then transferred to the broker where a consumer resides. Broker B does not inherently hold a backup copy of every message sitting on A.

Two questions must be separated:

1. **Ordering:** Will `M1`, `M2`, `M3` be completed by the application in send order when they may traverse different network bridges, consumers, and queues?
2. **Availability:** If `M1` is still on A's disk and A dies, can a consumer whose connection failed over to B read `M1` immediately?

In this topology, the default answer to **both** is **not guaranteed**.

**Do not confuse three goals:**

| Goal | What Network of Brokers Provides | Limitation |
| --- | --- | --- |
| Distribute a queue across multiple brokers | Forwards messages per remote consumer **demand** | Not one synchronized physical queue across all brokers |
| Clients switch connection targets | Combined with `failover:` so clients find another broker | New broker does not automatically hold messages still in failed broker's store |
| Retain persistent messages | Store-and-forward preserves durability **if source is durable** and broker/store are healthy | Does not replace backups, replicated storage, HA pairs, or disaster recovery |
| Preserve global processing order | No such contract | Network bridges, multiple consumers, prefetch, replays, and broker moves can change order |

## 2. Demand Forwarding Changes Where Messages Live

### 2.1. A Remote Consumer Creates a **Network Subscription**

Minimal sequence A → B:

```mermaid
sequenceDiagram
    participant P as Producer on A
    participant A as Broker A
    participant N as Network bridge A -> B
    participant B as Broker B
    participant C as Consumer on B

    C->>B: createConsumer(orders.work)
    B-->>N: Advisory: B has consumer for queue
    N->>A: Register network consumer / demand
    P->>A: send M1 persistent
    A->>N: Dispatch M1 to network consumer
    N->>B: Forward/producer.send(M1)
    B->>B: Enqueue into B's queue/store
    B->>C: Dispatch M1
    C->>B: ACK or JMS commit
```

Classic documentation notes that `networkConnector` uses **advisory messages** to learn consumer demand on peer brokers. This is why `advisorySupport=false` can break a **dynamic** network model; if advisories are disabled, you must design a matching static network config instead of expecting brokers to discover new consumers automatically.

**Consequence:** messages may already be **dispatched to A's network consumer** even though consumer B has not yet completed business work. Part of the backlog may have been forwarded and sit on B, while another part remains on A or in-flight.

### 2.2. Why Can a Message Get "Stranded on a Broker Without Consumers"?

Example:

```text
t0: Consumer C connects to B -> A detects demand, forwards M1...M50 to B.
t1: Consumer C stops or moves to A.
t2: M1...M50 remain pending/in-flight on B.
t3: A new consumer runs on A, yet A does not own messages already moved to B.
t4: If the network does not re-route that backlog back, they stay on B.
```

Changing where a consumer subscribes **does not automatically pull data back**. Even with a bidirectional bridge, replaying back is constrained by demand, routing filters, hop-based TTL, and loop-prevention mechanisms.

Therefore, you must **observe queues on each broker**, not just total consumer counts or service logs. Broker B may hold 50 messages while the new consumer on A receives nothing.

### 2.3. Queues and Topics Differ

- **Queue:** one message is delivered to one consumer of the logical workload; network forwarding changes which broker owns the message.
- **Topic:** the broker delivers copies to interested subscriptions. With multiple subscriptions, the network must handle **conduit subscriptions** and avoid unintended duplicate copies.
- **Durable topic subscriptions:** metadata/backlog is tied to the subscription on a specific broker; a subscriber moving to another broker can leave messages behind on the old broker. This is a classic example of **stuck messages**.

Classic documentation explicitly notes the case where a durable subscriber on B disconnects and re-subscribes on A: backlog already forwarded to B **does not automatically appear on A**. Virtual Topics/queue-based subscribers are a strategy worth considering, though they **do not completely eliminate queue backlog migration issues**.

## 3. Different Ordering Scopes — Do Not Blanket-Call Everything "FIFO"

"In-order" must be tied to **a set of messages, a boundary, and an observation point**.

| Scope | Minimum Assumptions | What Can Be Expected? |
| --- | --- | --- |
| One producer, one queue, one consumer, **one broker** | No selectors altering paths, no complex failover/redelivery | Dispatch/receive order from one producer is usually preserved |
| Multiple producers, same broker/topic | Concurrent sending | No single total order across all producers from timestamps alone |
| One queue with **multiple consumers** | Varying prefetch and processing times | **Business completion** order can differ from receive order |
| One queue across a **network bridge** | Network bridge is itself a consumer and forwarding producer | **No network-wide total ordering guarantee** |
| Consumer moves between brokers | Backlog spread across multiple stores | Older messages may be processed **after** newer messages |
| Redelivery/failover | ACK/commit incomplete before failure | Older messages may reappear, duplicate, or arrive late |
| Using `JMSXGroupID` | Group owner resides on the dispatching broker/consumer | Useful for group ordering **within a controlled dispatch domain**, does not solve multi-broker total order |

The official **Networks of Brokers** documentation states clearly:

- A network bridge creates **an additional consumer**.
- The bridge consumes messages from the **head of the source queue** and calls `producer.send(...)`, placing them at the **tail of the target queue**.
- Therefore, **total message ordering is not preserved** across a broker network.

This does not contradict a quiet lab run receiving `M1, M2, M3` in order. **One in-order observation does not establish a general guarantee**.

### 3.1. Example Where Re-Enqueuing Reorders Messages

Suppose broker B already holds message `B-old`; A has `A-1`, `A-2` to forward to B:

```text
A: [A-1, A-2]
B: [B-old]

Bridge A -> B forwards A-1, A-2:
B: [B-old, A-1, A-2]

Everything is in order **per path**, yet there is no
global order "A-1 is guaranteed to be processed before B-old".
```

An even subtler scenario with the **same producer**:

```text
t0: Producer sends M1, M2 to A; consumer is on B;
    M1, M2 may have been forwarded to B.
t1: Consumer B stops; producer keeps sending M3 to A.
t2: Consumer moves to A and receives M3 on A.
t3: B resumes or backlog on B is re-routed, processing M1/M2.
Business outcome may see M3 before M1/M2.
```

This is **one possible execution**, not a fixed schedule for every broker or every prefetch setting.

### 3.2. **Receive**, **Commit**, and **Side Effect** Order Are Three Different Measurements

```text
Broker dispatch: M1 -> consumer C1
                 M2 -> consumer C2

Consumer C1:    calls DB 900ms -> commits M1
Consumer C2:    calls DB  20ms -> commits M2
```

Even if the broker dispatches in order, **M2 can finish before M1**. To guarantee update order for an account/order, control **concurrency and business data locking** at the receiving side, rather than just tweaking `networkTTL`.

### 3.3. If Order Is Required, Specify **By Which Key**

Usually you do not need every message in the system in a single global order. You need:

- Events for the same `orderId`: `Created → Paid → Shipped`.
- Events for the same `accountId`: balance updates by version.
- Events for the same `aggregateId`: sequential versions, never letting an older version overwrite a newer one.

Include in payload/properties:

```java
message.setStringProperty("eventId", "order-42:3");
message.setStringProperty("aggregateId", "order-42");
message.setLongProperty("aggregateVersion", 3L);
message.setStringProperty("JMSXGroupID", "order-42");
```

`JMSXGroupID` is ActiveMQ Classic's Message Groups feature: the broker attempts to dispatch messages in the same group to the consumer owning that group. It does **not** create a network-wide lock across multiple brokers with separate stores and does not recover data stranded elsewhere. Pair it with `aggregateVersion`, idempotency, and rules for handling **gaps/duplicates/out-of-order** arrivals.

## 4. "Data Availability" Is the Question of **Where Messages Sit**

### 4.1. Two Separate Stores, Two Failure Domains

```mermaid
flowchart TB
    subgraph Host_A
      BA["Broker A"] --> SA[("KahaDB A\nM1, M2")]
    end
    subgraph Host_B
      BB["Broker B"] --> SB[("KahaDB B\nM3, M4")]
    end
    CL["Client failover:(A,B)"] --> BA
    CL -. "Can switch connection" .-> BB
    SA -. "Does not auto-replicate to B" .- SB
```

Suppose `M1`, `M2` have not forwarded off A yet, and A suffers a disk/process failure:

- Clients can connect to B via `failover:`.
- **B does not automatically have `M1`/`M2`**; it cannot deliver messages residing solely in A's store.
- If A only crashed its process and disk is intact, restarting A can make the backlog available again.
- If A's disk is permanently lost without replicas/backups/source replay, **Network of Brokers cannot rescue `M1`/`M2`**.

Classic clearly distinguishes a **store-and-forward network** from a **master/slave replicated/shared message store**. For an SLA stating "lose one broker yet immediately access every committed message," a network connector alone **is insufficient**.

### 4.2. State Matrix

| Incident | Unforwarded Messages on A | Already Forwarded Messages on B | Can Clients Connect to B? |
| --- | --- | --- | --- |
| A and B healthy, bridge healthy | Can move on demand; or remain on A | Can be consumed on B | Yes |
| **A down**, B healthy | **Inaccessible** until A/A's store recovers | Still processable on B | Yes, if URL/network are valid |
| **B down**, A healthy | Messages still on A can be processed on A if a consumer exists | Messages stored on B **inaccessible** while B is down | No for B; can reach A |
| **Link A–B down**, both healthy | A backlog may grow; B consumer receives nothing from A | B backlog still processed by B | Clients can reach each broker independently |
| A/B healthy, **bridge misconfigured TTL/filter** | Messages may remain on A even with consumer on B | No expected forwarding | Yes; routing fault, not client TCP |
| A loses disk permanently | Risk of losing A-only messages | B still keeps data that already reached B | Yes |
| Both brokers down | No active broker | No active broker | No |

**The "Can Clients Connect to B?" column does not mean "the full backlog is available on B."** That is why you must monitor **data availability by owner broker** alongside connection availability.

### 4.3. Separate RPO and RTO Metrics

- **Data-level RPO:** how many messages confirmed sent by the application are lost when a broker/store fails?
- **Processing-level RTO:** how long until the workload receives all remaining valid messages and resumes processing, including broker/store recovery, bridge reconnect, and backlog drain?
- **Connection failover time:** how fast does the client switch TCP connections?
- **Message reachability time:** when does a specific `eventId` become consumable again on a live broker?

A fast `failover:` configuration **does not automatically yield a few-second backlog RTO**. Messages on a downed broker may have to wait for that broker to recover, or rely on a separate HA/store replication mechanism.

## 5. Why a Network Bridge Changes Availability Even Without Failures

A `networkConnector` typically acts on **consumer demand**:

1. B has no consumer for `lab.net.orders` → A may retain the entire persistent queue backlog.
2. B gets a consumer → advisory creates a network consumer on A; the bridge can forward messages.
3. Consumer B receives/ACKs messages or broker B holds the un-ACKed portion.
4. Consumer B disappears → demand shifts; messages already on B **do not automatically return to A**.
5. A new consumer on A can see messages remaining on A, but not the portion already forwarded to B.

This means **the message count on broker A changes with consumer topology**, not solely with where producers send.

**Prefetch note:** network consumers and local consumers have prefetch/priorities, so the number of transferred messages can exceed what consumer B is actively processing at the moment of inspection. Do not infer `B.QueueSize=0` means A never sent messages to B: some may be **in-flight**, already ACKed, or metrics may lag slightly.

## 6. ActiveMQ Classic Lab Configuration: Two Brokers, One Bridge A → B

Basic setup:

```text
ActiveMQ Classic A       ActiveMQ Classic B
tcp://127.0.0.1:61616    tcp://127.0.0.1:61617
KahaDB A (separate)      KahaDB B (separate)
        |
        +--- networkConnector A-to-B (duplex=false) ---> B
```

**Scope:** The fragments below belong to **ActiveMQ Classic 5.18.x `activemq.xml`** (XBean). They illustrate the `<broker>` element and may need placement inside each instance's existing Spring `<beans>` file; they are not complete standalone files to boot ActiveMQ from scratch. Both instances must use **separate directories** for KahaDB and logs, never sharing a store in an unsupported way.

### 6.1. Broker A: Producer to A, Bridge to B

```xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="brokerA"
        persistent="true"
        useJmx="true"
        advisorySupport="true">

    <persistenceAdapter>
        <kahaDB directory="data/brokerA-kahadb"/>
    </persistenceAdapter>

    <transportConnectors>
        <transportConnector name="openwire-A"
                            uri="tcp://127.0.0.1:61616"/>
    </transportConnectors>

    <networkConnectors>
        <networkConnector name="A-to-B"
                          uri="static:(tcp://127.0.0.1:61617)"
                          duplex="false"
                          networkTTL="1"
                          conduitSubscriptions="true"
                          decreaseNetworkConsumerPriority="true">
            <dynamicallyIncludedDestinations>
                <queue physicalName="lab.net.orders"/>
            </dynamicallyIncludedDestinations>
        </networkConnector>
    </networkConnectors>
</broker>
```

### 6.2. Broker B: OpenWire Acceptor Only, No B → A Bridge

```xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="brokerB"
        persistent="true"
        useJmx="true"
        advisorySupport="true">

    <persistenceAdapter>
        <kahaDB directory="data/brokerB-kahadb"/>
    </persistenceAdapter>

    <transportConnectors>
        <transportConnector name="openwire-B"
                            uri="tcp://127.0.0.1:61617"/>
    </transportConnectors>

    <!-- Unidirectional lab: no networkConnector B-to-A declared. -->
</broker>
```

**Why intentionally choose unidirectional?** To easily pinpoint **the origin** (A), **where demand exists** (B), and that messages cannot automatically reverse when consumers move to A. Bidirectional/`duplex` adds extra forwarding paths, advisories, and loop/stuck possibilities to the lab; expand step by step after mastering the baseline.

### 6.3. Choices That Sound Reasonable Yet Miss the Goal

- `networkTTL="1"`: one hop suffices for A → B; do not set 3 just because you want "3-broker HA."
- `duplex="false"`: bridge only sets up A → B; **not** a replicated queue.
- `dynamicallyIncludedDestinations`: limits **destinations eligible for forwarding**, still subject to consumer demand; does not mean A unconditionally pushes every received message to B.
- `conduitSubscriptions="true"`: merges demand from multiple remote consumers/subscriptions; especially important to understand for topics.
- `decreaseNetworkConsumerPriority="true"`: prefers nearby/local consumers in applicable cases, reducing unnecessary network hops; does **not** create global FIFO.
- `advisorySupport="true"`: enables dynamic propagation of subscription demand; disabling it can stop the bridge from learning about new consumers.

**Version default warning:** since ActiveMQ Classic 5.18.0, `decreaseNetworkConsumerPriority` defaults to `true`; earlier releases may default to `false`. Set it explicitly in the lab so behavior does not silently shift across upgrades.

### 6.4. Do Not Confuse Bridge URI with Client Failover URI

```text
Broker A:
networkConnector uri="static:(tcp://127.0.0.1:61617)"

Java client:
failover:(tcp://127.0.0.1:61616,tcp://127.0.0.1:61617)
```

`static:` on the broker creates a **network bridge**; `failover:` on the client provides **connection switching** when an endpoint is unreachable. They serve two different purposes. Listing A/B in `failover:` **does not** create a queue message forwarding path A → B.

## 7. Network Connector Options Affect Where Messages Go, Not Global FIFO

| Classic Option | Primary Effect | What **Not** to Infer |
| --- | --- | --- |
| `networkTTL` | Broker hop count for messages and consumer subscriptions (default 1) | Larger TTL always means "better HA" |
| `messageTTL` / `consumerTTL` | Separate hop limits starting in certain Classic versions | These are JMS expiration/time-to-live |
| `decreaseNetworkConsumerPriority` | Favors local/nearby queue consumers | Guarantees messages for one order always share an owner network-wide |
| `conduitSubscriptions` | Merges multiple remote subscriptions into one network demand | Every consumer receives an equal share of messages |
| `prefetchSize` | Messages a network consumer can buffer ahead | No messages sit on another broker |
| `dynamicOnly` | Limits network durable subscription activation to active consumers | Can be raised to preserve offline topic durable backlog |
| `staticallyIncludedDestinations` | Creates network demand/bridge for named destinations even without registered consumers | Automatically builds full HA replicas of all queues |
| `duplex` | Uses one network connection for bidirectional forwarding | Eliminates all loop/duplicate/stuck scenarios |
| `suppressDuplicateQueueSubscriptions` | Reduces duplicate demand/routes in meshes under conditions | Automatically guarantees exactly-once delivery |
| `bridgeTempDestinations` | Shares temporary advisories for request/reply | Temporary destinations become durable across crashes |

### 7.1. `conduitSubscriptions` and Queue Path Selection Issues

Classic documentation gives this example:

- A has 1 consumer on queue Q.
- B has 2 consumers on queue Q.
- Network A sees **both consumers on B as one remote demand** when `conduitSubscriptions=true`.
- With equal priorities and balanced dispatch, messages may be split roughly **1/2 on A, 1/2 on B**, rather than **1/3 per consumer**.

Switching to `conduitSubscriptions=false` in a **queue-only** topology lets broker A see demand from each remote consumer individually, changing distribution. However, for **topics**, disabling conduit can cause **duplicate copies** across the network. Therefore, never flip this parameter just to "boost throughput" without testing the exact destination type.

### 7.2. Selectors Can Create "Stuck Messages" When Remote Demand Is Conduited

In conduit mode, relaying remote subscriptions may ignore selectors at the source broker and let the target broker filter. If B and C have consumers with different selectors, source A can forward messages to a broker **lacking a matching consumer**, leaving non-matching messages stranded in an unintended place.

Do **not** assume "selectors are automatically evaluated before A decides routing" in every network topology. If routing by tenant/region is required, consider **explicitly partitioned queues/destinations** or tested conduit/selector settings; raising `networkTTL` does not fix selector mismatches.

### 7.3. Multiple Hops and Loops

```text
A --> B --> C
A --> C
C --> A   (mesh/ring)
```

With `networkTTL=1`, subscriptions/messages normally cross only one hop; a consumer on C may fail to create demand visible to A via B. Raising TTL enables multi-hop traversal but risks **multiple forwarding paths, loops, and stuck messages**. Meshes require careful design of `consumerTTL`/`messageTTL`, duplicate demand suppression, bridge filters, and consumer migration testing.

A simple **hub-and-spoke** topology is easier to control than a full mesh when ordering/availability matters. Even so, the hub becomes an operational point of failure and needs its own HA if the SLA requires it.

## 8. Java/JMS Lab: Proving Delivery, Storage Location, and Observed Order

This lab uses **ActiveMQ Classic 5.18.x** (`javax.jms` API) with the two brokers configured in section 6. The code has four modes and operates solely on queue `lab.net.orders`:

- `send`: producer connects to one broker, sends `N` persistent messages with `runId` and `sequence`, and **commits** the transaction.
- `drain`: consumer connects to one broker, receives `N` messages, validates payloads, and ACKs via JMS commit. **Records observed order only; never assumes FIFO.**
- `hold`: opens a consumer on B for a duration **without ACKing**; generates remote demand to observe messages transferring/in-flight on B.
- `browse`: inspects messages currently visible on a broker **without ACKing**. Use for reconciliation only when no concurrent traffic is moving.

### 8.1. Maven Dependency

Java 17 example, using strictly one Classic 5.x client branch:

```xml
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
```

`ActiveMQConnectionFactory` here is **Classic**'s `org.apache.activemq.ActiveMQConnectionFactory`, not `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory`. The Classic 5.x branch uses `javax.jms`; when moving to Classic 6.x/Jakarta, choose the version-matched API/dependency and do not mix namespaces.

### 8.2. Complete Java Code

```java
import org.apache.activemq.ActiveMQConnectionFactory;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.QueueBrowser;
import javax.jms.Session;
import javax.jms.TextMessage;

import java.util.Enumeration;
import java.util.HashSet;
import java.util.Set;

public final class BrokerNetworkProbe {
    private static final String DESTINATION = "lab.net.orders";

    private static void check(boolean ok, String reason) {
        if (!ok) throw new IllegalStateException(reason);
    }

    private static Connection connect(String brokerUrl)
            throws Exception {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);
        String user = System.getenv("ACTIVEMQ_USER");
        String pass = System.getenv("ACTIVEMQ_PASSWORD");

        if (user != null) {
            check(pass != null, "Missing ACTIVEMQ_PASSWORD");
            return factory.createConnection(user, pass);
        }
        return factory.createConnection();
    }

    private static void send(Connection connection,
                             String runId, int count)
            throws Exception {
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        MessageProducer producer = null;
        try {
            Queue queue = session.createQueue(DESTINATION);
            producer = session.createProducer(queue);
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);

            for (int seq = 0; seq < count; seq++) {
                TextMessage message =
                        session.createTextMessage("payload-" + seq);
                message.setStringProperty("runId", runId);
                message.setIntProperty("sequence", seq);
                message.setStringProperty(
                        "eventId", runId + ":" + seq);

                producer.send(message);
            }
            session.commit();
            System.out.println(
                    "SEND COMMITTED " + count + " messages");
        } catch (Exception failure) {
            try { session.rollback(); }
            catch (Exception suppressed) {
                failure.addSuppressed(suppressed);
            }
            throw failure;
        } finally {
            if (producer != null) producer.close();
            session.close();
        }
    }

    private static void drain(Connection connection,
                              String runId, int expected)
            throws Exception {
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        MessageConsumer consumer = null;
        try {
            Queue queue = session.createQueue(DESTINATION);
            consumer = session.createConsumer(
                    queue, "runId = '" + runId + "'");
            connection.start();

            Set<Integer> seen = new HashSet<>();
            int lastSeq = -1;
            int backwards = 0;

            for (int n = 0; n < expected; n++) {
                Message message = consumer.receive(10_000);
                check(message instanceof TextMessage,
                        "Timed out or unexpected JMS type");

                String eventId =
                        message.getStringProperty("eventId");
                int seq = message.getIntProperty("sequence");
                String body = ((TextMessage) message).getText();

                check(seq >= 0 && seq < expected,
                        "sequence out of range: " + seq);
                check((runId + ":" + seq).equals(eventId),
                        "eventId mismatch");
                check(("payload-" + seq).equals(body),
                        "body mismatch");
                check(seen.add(seq),
                        "duplicate sequence in this lab run: " + seq);

                if (seq < lastSeq) backwards++;
                lastSeq = seq;

                System.out.println("RECEIVED " + eventId +
                        " JMSRedelivered=" + message.getJMSRedelivered());
                session.commit(); // ACK this exact received message.
            }

            check(seen.size() == expected, "Missing messages");
            System.out.println("DRAIN PASS " + seen.size()
                    + " / observed backwards steps=" + backwards);

        } catch (Exception failure) {
            try { session.rollback(); }
            catch (Exception suppressed) {
                failure.addSuppressed(suppressed);
            }
            throw failure;
        } finally {
            if (consumer != null) consumer.close();
            session.close();
        }
    }

    private static void hold(Connection connection,
                             String runId, int seconds)
            throws Exception {
        Session session = connection.createSession(
                false, Session.CLIENT_ACKNOWLEDGE);
        MessageConsumer consumer = null;
        try {
            Queue queue = session.createQueue(DESTINATION);
            consumer = session.createConsumer(
                    queue, "runId = '" + runId + "'");
            connection.start();

            // Consumer exists so broker B advertises demand,
            // but never calls receive()/acknowledge().
            // Lab use only: messages may be prefetched.
            System.out.println("HOLD consumer for " + seconds + "s");
            Thread.sleep(seconds * 1000L);
        } finally {
            if (consumer != null) consumer.close();
            session.close();
        }
    }

    private static void browse(Connection connection, String runId)
            throws Exception {
        Session session = connection.createSession(
                false, Session.AUTO_ACKNOWLEDGE);
        QueueBrowser browser = null;
        try {
            Queue queue = session.createQueue(DESTINATION);
            browser = session.createBrowser(
                    queue, "runId = '" + runId + "'");
            connection.start();

            int count = 0;
            Enumeration<?> items = browser.getEnumeration();
            while (items.hasMoreElements()) {
                Message m = (Message) items.nextElement();
                count++;
                System.out.println("BROKER HAS " +
                        m.getStringProperty("eventId"));
            }
            System.out.println("BROWSE " + count);
        } finally {
            if (browser != null) browser.close();
            session.close();
        }
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4,
                "Usage: <send|drain|hold|browse> "
                + "<brokerUrl> <runId> <countOrSeconds>");

        String mode = args[0];
        String brokerUrl = args[1];
        String runId = args[2];
        check(runId.matches("[A-Za-z0-9_-]{1,32}"),
                "Only safe ASCII runId is supported");

        int n = Integer.parseInt(args[3]);
        check(n >= 0 && n <= 1000, "countOrSeconds out of range");

        Connection connection = connect(brokerUrl);
        try {
            switch (mode) {
                case "send":
                    check(n > 0, "count must be positive");
                    send(connection, runId, n);
                    break;
                case "drain":
                    check(n > 0, "count must be positive");
                    drain(connection, runId, n);
                    break;
                case "hold":
                    check(n > 0 && n <= 300, "invalid hold seconds");
                    hold(connection, runId, n);
                    break;
                case "browse":
                    browse(connection, runId);
                    break;
                default:
                    throw new IllegalArgumentException(
                            "Unknown mode: " + mode);
            }
        } finally {
            connection.close();
        }
    }
}
```

**Intentional lab details:**

- Java JMS 1.1/Classic 5.x: explicitly closes `Connection`, `Session`, `Producer`, and `Consumer` rather than relying on newer Jakarta JMS `try-with-resources`.
- Queue uses selector `runId` to isolate traffic between test runs. Never run against production queues.
- `send` uses **PERSISTENT + transaction commit**; if commit encounters a connection error with uncertain outcome, check event IDs before retrying.
- `drain` logs `backwards steps` in the received sequence. `0` **does not prove network-wide FIFO**, only that no inversion was observed in that run.
- `hold` opens a consumer to trigger demand without calling `receive()`; some messages may be **prefetched** by the broker/connection without ACK. Hence `QueueSize` and `InFlightCount` must be inspected together.
- `browse` is a point-in-time observation; while the bridge/consumer is active, enumeration is not a consistent snapshot. For accurate reconciliation, pause producer/bridge movement and inspect both brokers via management.

### 8.3. Sequential Run Commands

Here the commands are shown as **arguments passed to Java main** after compiling via IDE/Maven:

```text
BrokerNetworkProbe send   tcp://127.0.0.1:61616 runA 20
BrokerNetworkProbe browse tcp://127.0.0.1:61616 runA 0
BrokerNetworkProbe drain  tcp://127.0.0.1:61617 runA 20
BrokerNetworkProbe browse tcp://127.0.0.1:61616 runA 0
BrokerNetworkProbe browse tcp://127.0.0.1:61617 runA 0
```

**Prerequisites:** broker B is running, dynamic network bridge A → B is connected, queue A holds data, and no outside consumers interfere.

When `drain` creates a consumer on B, the advisory creates demand on A. Messages forward across the network and are received by consumer B. Expect **all 20 messages received** in a healthy test, without claiming exact 0..19 order under every race/retry.

Do not treat `BROWSE(A) + BROWSE(B)` while `drain` is running as a strict conservation law: during forwarding there are in-flight states, ACKs, prefetch, and differing per-broker consistency snapshots.

### 8.4. Testing "Where Is the Data?" Using a Non-ACKing Consumer

In a **new test run** `runB`:

1. Start B and run `hold tcp://127.0.0.1:61617 runB 60`.
2. Once B registers the consumer, run `send tcp://127.0.0.1:61616 runB 20`.
3. Inspect JMX/Console of **both A and B**: queue size, in-flight count, enqueue/dequeue counters, network consumer.
4. After `hold` expires, consumer B closes **without ACKing**. Observe messages remaining on broker B (assuming the bridge actually forwarded).
5. Shut down B per lab procedure, preserving KahaDB B.
6. Create a consumer on A and observe it can **receive only what remained on A**; data stored on B does not automatically appear on A because this bridge is A → B only.
7. Restart B with **the same KahaDB B**, open consumer B, and verify B's backlog is processed.

**Do not demand exactly "all 20 messages moved to B"** without checking JMX: dispatch/prefetch behavior and timing affect counts. The test passes when you prove **a set of `eventId`s already forwarded to B** cannot be accessed by a client on A when B goes down, and recovers once B/B's store returns.

## 9. Deliberate Tests for Ordering Limits

### 9.1. Baseline Test Without Faults

1. A/B healthy, one consumer on B, one producer on A.
2. Send sequentially `seq=0..19` in one transaction.
3. `drain` on B, recording received order.
4. Receiving `0..19` in order is a **happy-path control**, not a guarantee for every topology.

### 9.2. Multi-Consumer and Consumer Migration Test

1. Add a local consumer on A alongside consumer B.
2. Producer A sends multiple messages with the same `runId`.
3. Observe some messages dispatched on A and some via bridge B (ratio not guaranteed).
4. Stop consumer B, open a new consumer on A; leave un-ACKed messages on B.
5. Compare the `seq` sequence **committed at the application** against pending messages in each store.
6. Record IDs arriving late, redelivered, or delayed due to storage location.

**Do not design the test so it only PASSes if an inversion occurs.** Schedulers and networks can happen to preserve order. PASS means you measured the boundaries and hold no false assumptions; reliably reproducing inversions requires fault injection/controlled steps.

### 9.3. Test Where B Already Has Backlog Before A Forwards

1. Send several messages directly on B before A starts forwarding (using `send` with B's URL and a distinct `runId`).
2. Send additional messages from A with a different run ID.
3. Start consumer B to receive both streams; log `originBroker` and `sequence`.
4. Observe the bridge appending forwarded messages to queue B, interleaved with existing messages.
5. Do not assert total order across both producers/brokers.

If a contract requires comparing order **for an aggregate**, use the **same business key/`aggregateVersion`** on related events and evaluate order **at DB commit**, not merely console print order.

## 10. During Link Partition or Broker Death: What Must Be Measured?

### 10.1. Link A–B Down While Both Brokers Stay Alive

```text
Producer A ---> Broker A [persist M1, M2]
                       -X- network bridge to B
Broker B <--- consumer B waiting
```

- Clients can still connect successfully to both A and B.
- `send` on A can succeed, because **A** stores the message.
- Consumer B receives neither M1 nor M2 while the bridge path is down.
- Only after the link recovers can advisories/demand/forwarding drain the backlog; total latency depends on bridge reconnect, store, and drain speed.
- Do not measure RPO as "producer.send on A succeeded" and assume B already holds the message.

### 10.2. A Down After Successful `send`, Before Forwarding

- M1/M2 may still sit in **KahaDB A**.
- B is alive and clients fail over to B, yet **B lacks M1/M2**.
- When A restarts with its intact store, A's backlog can resume forwarding if consumer B still has demand.
- If A loses its disk without backup/replication/outbox re-drive, messages can be lost.

### 10.3. B Down After Partial Forwarding

- Messages still on A can be processed by a consumer on A.
- Messages already transferred into B's store but un-ACKed must wait for B/B's store to recover.
- Messages in-flight over the bridge at disconnect time may be retried/redelivered under store-and-forward semantics; never guess exact state from a single queue depth read.
- Clients reconnecting to A do not pull data off B's disk via TCP failover.

### 10.4. Client Failover with Open Transactions

For Classic `failover:`, documentation notes the transport can track/replay transactions, yet redelivering un-ACKed messages in a fixed order **is not always guaranteed** with multiple consumers. Commits may roll back or throw exceptions if in-flight state cannot be fully restored.

Therefore:

- Catch `JMSException` and `TransactionRolledBackException`; do not assume a failed commit means no DB side effect occurred.
- Use `eventId` and **inbox/idempotency** in the business handler.
- Do not retry indefinitely when the destination is unreachable; enforce alerts and deadlines.
- If producer `send/commit` times out, treat the outcome as **unknown** and reconcile by business ID.

## 11. Why `failover:` Is Not a Replication Mechanism

Illustrative URI for a **Classic JMS client**:

```text
failover:(tcp://127.0.0.1:61616,tcp://127.0.0.1:61617)?randomize=false&timeout=3000&maxReconnectAttempts=20
```

- `randomize=false`: client tries A before falling back to B in list order.
- `timeout=3000`: wait timeout for a **send operation** while disconnected (not a broker/data recovery deadline).
- `maxReconnectAttempts=20`: limit on reconnect attempts after an earlier connection succeeded; check `startupMaxReconnectAttempts` separately to bound startup retries.
- `backup=true` can maintain a standby connection to shorten TCP switchover time; **it does not replicate queue backlog**.

**Dangerous trap:** an application treats "JMS client reconnected in 1 second" as having recovered all messages. Yet messages in A's store still reside solely on A. Define health in two layers:

1. **Connection health:** is any broker accepting JMS connections?
2. **Workload/data health:** can all upstream-committed `eventId`s be processed by consumers within SLA?

### 11.1. When True Data HA Is Needed

If the system requires "if a broker process or entire host fails, **every committed message** remains immediately available on another node," you need a dedicated architecture:

- **Broker HA pair** with a shared/replicated message store per supported Classic version/mechanism.
- **Broker persistence + upstream outbox/event log** capable of replay.
- **Partitioning with clear owners** and backup/DR per owner.
- Or a streaming/log system when the contract demands partitioned ordering and long-term replay.

Network connectors remain useful for **distributing workload across owner brokers**, but do not replace durable redundant storage.

## 12. Practical Ways to Limit Reordering and Stuck Messages

### 12.1. Design "One Owner" per Business Key

If per-`orderId` ordering is needed:

```text
Producer:
  orderId -> hash/partition -> stable owner broker/queue

Owner broker:
  queue partition X -> sequential consumer group or
  pinned message group within owner scope

Consumer:
  update DB only when next valid aggregateVersion arrives
```

Do not send the same `orderId` sometimes to A and sometimes to B merely to "load balance," and then expect end-to-end FIFO. When changing owners, execute a **handoff protocol**: stop producers sending via the old path, drain known backlog, record a watermark/version, then open the new route.

If reordering must be tolerated, the handler needs to:

- Deduplicate `eventId`.
- Check `aggregateVersion`: if older/already processed → ignore idempotently.
- If a prior version is missing → hold or retry with a deadline; do not ACK and apply out of order.
- Alert on prolonged gaps; quarantine/repair with a clear runbook.

### 12.2. Use `JMSXGroupID`, Understanding Its Scope

In Classic, Message Groups pin messages of the same group to one consumer on a queue broker. This helps **if messages with the same key already route to the same owner/dispatch domain**.

Example:

```java
TextMessage event = session.createTextMessage(json);
event.setStringProperty("JMSXGroupID", orderId);
event.setLongProperty("aggregateVersion", version);
producer.send(event);
```

Do not expect `JMSXGroupID` to act as a **distributed lock across A/B**. If a group is split across two brokers and consumers move, local group ownership cannot prevent version 4 from processing before version 3. Also account for `maxPageSize` and group map behavior under large backlogs.

### 12.3. Exclusive Consumer Is a Local Choice Only

`Exclusive Consumer` ensures a queue on **one broker** has only one active consumer at a time. In a Network of Brokers, however, **network consumers** remain dispatch targets and each broker has its own queue/backlog. An exclusive consumer on A does not force messages already forwarded to B back to A or establish global ordering.

### 12.4. Reducing "Stuck" Messages When Consumers Relocate

Interventions **must be tested per version**:

| Measure | Effect | Risk/Limitation |
| --- | --- | --- |
| Consumer **stickiness** to owner broker | Fewer subscription/backlog shifts across brokers | Owner downtime delays access to messages |
| Local consumer priority higher than network consumer | Reduces unnecessary hops | Does not solve messages already forwarded |
| Appropriate `conduitSubscriptions`/`suppressDuplicateQueueSubscriptions` | Reduces duplicate remote demand/paths | Can affect selectors/topic copies |
| `conditionalNetworkBridgeFilterFactory` with `replayWhenNoConsumers=true` | Allows re-routing messages when the local broker loses consumers in supported cases | Must prevent loops; verify TTL, duplicate auditing, and version |
| Virtual Topics + durable queue subscribers | Simplifies subscription management as queues, reducing some "orphan" durable topic cases | Queue backlog still belongs to a specific broker; not replication |
| Owner/partition + explicit recovery runbook | Controls where messages must be processed | Adds orchestration/rebalancing overhead |

### 12.5. `replayWhenNoConsumers` Must Be Used Carefully

Classic supports queue-level filters, such as this fragment inside `destinationPolicy`:

```xml
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue="lab.net.orders">
                <networkBridgeFilterFactory>
                    <conditionalNetworkBridgeFilterFactory
                        replayWhenNoConsumers="true"/>
                </networkBridgeFilterFactory>
            </policyEntry>
        </policyEntries>
    </policyMap>
</destinationPolicy>
```

**Conditions:** This is not a switch to enable "global FIFO." It affects the **replay/forwarding** path when a broker holds messages without local consumers; you must verify bridge directions, network TTL, duplicate detection, and latency. For some Classic versions **prior to 5.9**, documentation notes `enableAudit=false` might be needed to keep the cursor from flagging replayed messages as duplicates. Do not apply that workaround in modern production without verifying duplicate/loop risks.

Equivalent configuration must be applied to the exact brokers/destinations needing re-routing. If the A/B pair is **A→B only**, with B having no reverse path to A, a filter on B will not conjure up a reverse bridge.

## 13. Topic Availability and Durable Subscriptions Are a Separate Problem

Network of Brokers for topics is not simply "broadcast every message to every broker." It depends on:

- Subscription demand/advisories.
- Whether the durable subscriber has already been created.
- `conduitSubscriptions`, `dynamicOnly`, and bridge name/broker name.
- Which broker the consumer/subscriber was on when going offline and reconnecting.
- Which **broker's durable subscription store** holds persistent messages.

A common scenario:

```text
t0: Durable subscription S is active on B.
t1: P sends topic T via A -> bridge forwards to S's backlog on B.
t2: Subscriber S disconnects.
t3: S reconnects on A (same logical name, different broker).
t4: Messages on B do not automatically move into the new backlog on A.
```

**Do not treat identical `clientID`/`subscriptionName` as a "global durable subscription" spanning independent Classic brokers.** If multiple recipients need logical subscriptions with stable backlogs, consider Virtual Topics/queue-based semantics, or broker HA with a stable data owner. Moving a durable subscriber between A and B requires a **drain/migration plan** and per-message ID verification.

## 14. Monitoring: Distinguish **Forwarded**, **Stored**, **ACKed**, and **Business-Processed**

### 14.1. Four Minimum Telemetry Layers

| Layer | Metric/Evidence | Why Needed |
| --- | --- | --- |
| Broker A and B | `QueueSize`, `InFlightCount`, `EnqueueCount`, `DequeueCount` | Where is the message, is it dispatched or ACKed? |
| Network bridge | Connected/active, network consumers, subscriptions/demand, forwards | Is the bridge still learning remote consumers? |
| JMS client | Connection URL, reconnects, transaction rollbacks, receive latency | Did it switch brokers and read the right backlog? |
| Business | `eventId`, `aggregateVersion`, DB inbox, time-to-process | Are updates lost, duplicated, or out of order? |

Classic JMX exposes MBeans for `Broker`, `Destination`, `NetworkConnector`, and connections. When measuring, read from **both brokers**; queue depth of 0 on one broker **does not mean** the entire logical workload is done.

### 14.2. Event Timeline for a Disconnection Incident

```text
12:00:00  P sends eventId=order-42:1 to A, commits OK.
12:00:01  B has consumer, network demand appears.
12:00:02  A forwards event to B (per broker metrics).
12:00:03  B goes down before consumer ACK.
12:00:04  Client fails over to A, TCP CONNECTED.
12:00:05  A does not see eventId=order-42:1 in its local queue.
12:00:30  B restarts from B's store, event is redelivered.
12:00:31  Consumer B commits; business state updates.
```

This is an **illustrative possible timeline**, not timings guaranteed by Artemis/Classic. To validate SLAs, measure actual broker, network, DB, and consumer timings.

### 14.3. Alert by **Operational Root Cause**

- **A backlog grows, B consumer online:** bridge may have lost connectivity, advisories disabled, or TTL/filter mismatch.
- **B backlog grows, B consumer offline:** messages reached B but are unprocessed; recover consumer/B.
- **B offline while A client connected:** check `eventId`s residing on B; do not claim backlog is empty.
- **Reordering/gaps by `aggregateVersion`:** check migration, multi-consumer, redelivery, producer duplication.
- **Abnormal remote subscriber demand:** check conduit, selectors, bridge topology, duplicate subscriptions.
- **Disk full on one broker:** store-and-forward cannot solve this by connecting to another broker; throttle ingress, drain backlog, or expand storage properly.

## 15. Acceptance Test Matrix

| Code | Action | Expected Verification |
| --- | --- | --- |
| N1 | A/B healthy, consumer B, producer A | B receives all messages from A via bridge |
| N2 | B has no consumer, persistent producer A | A retains backlog without matching remote demand |
| N3 | B consumer appears after A stored messages | Bridge learns demand, queue forwards/dispatches |
| N4 | Consumer B disappears after A forwarded | Messages already on B do not automatically return to A |
| N5 | Link A–B drops while A/B remain healthy | Send on A succeeds; consume on B stalls/misses until link recovers |
| N6 | A dies while messages remain in A's store | Client can connect to B but cannot read A-only backlog |
| N7 | B dies after messages forwarded to B | A does not auto-hold a replica; restarting B recovers pending ones |
| N8 | Consumers A and B active simultaneously | Messages may split; do not demand total FIFO |
| N9 | Consumer switches brokers mid-backlog | Record message locations/gaps/reorders by `eventId` |
| N10 | Fixed `JMSXGroupID`, multi-broker routing | Do not assume global group order; verify version at DB |
| N11 | Vary `networkTTL`/conduit in mesh lab | Compare routes, duplicate demand, stuck messages |
| N12 | Topic durable subscriber moves B to A | Verify backlog left on B and migration plan |
| N13 | Client `failover:` A→B when A down | Verify both connection health **and** data reachability |
| N14 | Consumer DB commit then ACK failure | Redelivery/idempotency, no double side effect |
| N15 | Independent A/B storage restarts | Each broker recovers messages from **its own store** |
| N16 | Fault-inject bridge reconnect/tx timeout | Never report committed when outcome is unknown |

### 15.1. Evidence Considered PASS

- Two-broker topology, unique broker names, network connector direction, mode, and Classic version.
- Readings from **both KahaDB-backed queues** via JMX and by business `eventId`.
- Total unique `eventId`s **committed** by producer, forwarded, and ACKed/committed by consumer.
- Backlog locations when stopping B and when moving consumers to A.
- Bridge error, reconnect, and transaction logs, `InFlightCount` counters, and DLQ.
- Proof that **DB side effects** did not duplicate upon message redelivery.
- Explicit note that **observing no reordering in one run** is not proof of an ordering guarantee.

Never test failover on production queues or delete KahaDB to "relocate messages." Test using dedicated queue namespaces and reproducible backups/stores.

## 16. Architecture Decision Table

| Requirement | Approach |
| --- | --- |
| Producers/consumers across brokers, delay acceptable if owner broker down | Network of Brokers with store-and-forward, per-broker monitoring |
| One broker down yet **every** committed message must stay immediately readable | HA shared/replicated store for owner broker; network connector **is not enough** |
| Per-`aggregateId` FIFO and worker scaling | Fixed owner/partition per key + matching group/consumer + version check |
| One global order across **all** network-wide messages | Accept a sequential bottleneck or use a log/partitioned system with explicit semantics; network bridge makes no guarantee |
| Consumers frequently relocate across brokers | Enforce affinity/owner, design migration/replay/backlog plans, consider Virtual Topics |
| Extended WAN partition, zero business event loss | Persistent broker + upstream outbox/replay + idempotent consumer + backlog SLA |
| Many topic subscribers needing one copy per logical subscriber | Manage durable subscription identity, conduit/Virtual Topics, test client moves |
| Increase connection/consumer scale | Network of Brokers helps, but does not become data HA or exactly-once |

## 17. Self-Check Questions

1. Why is a network bridge considered a consumer on the source broker and a producer on the target broker?
2. Where in queue B does a message from the head of queue A land after forwarding?
3. Why does Network of Brokers not preserve **total ordering** even when producer A sends sequentially?
4. When A dies and clients fail over to B, can B read messages remaining solely in KahaDB A?
5. What happens to backlog already forwarded to B when the consumer moves from B to A?
6. How do `networkTTL` and `JMSExpiration` differ?
7. How does `conduitSubscriptions=true` affect load balancing across multiple remote consumers?
8. Why is `decreaseNetworkConsumerPriority=true` not a FIFO guarantee?
9. Can `JMSXGroupID` provide a distributed lock across all brokers in a network?
10. Why must both `QueueSize` and `InFlightCount` be measured on A/B?
11. When link A–B is down, does a successful persistent send on producer A prove consumer B can immediately read the message?
12. What architecture is needed if an owner broker going down cannot be allowed to make data temporarily unreachable?
13. Why are business-level duplicate IDs and `aggregateVersion` still needed despite JMS transactions?
14. Why must `replayWhenNoConsumers` have TTL, topology, and duplicate audits checked before production?

**Answer guide:** (1) bridge consumes then re-sends; (2) tail of queue B; (3) multiple dispatch/re-enqueue paths and consumers; (4) no; (5) stays pending on B; (6) hop count vs. JMS expiration time; (7) merges remote demand; (8) only alters priority; (9) no; (10) prefetch/in-flight differs from pending; (11) no; (12) HA data store/replay/owner recovery; (13) duplicates/redelivery/unknown commits; (14) prevent loops, stuck messages, and bad dedup.

## 18. Official Documentation

- [ActiveMQ Classic — Networks of Brokers](https://activemq.apache.org/components/classic/documentation/networks-of-brokers): network bridge, demand, advisories, `networkTTL`, `conduitSubscriptions`, priority, reliability, ordering, and stuck messages.
- [ActiveMQ Classic — Clustering](https://activemq.apache.org/components/classic/documentation/clustering): distinguishing network distribution, client failover, and HA stores.
- [ActiveMQ Classic — How do Distributed Queues Work?](https://activemq.apache.org/components/classic/documentation/how-do-distributed-queues-work): per-broker message ownership and store-and-forward paths.
- [ActiveMQ Classic — Failover Transport Reference](https://activemq.apache.org/components/classic/documentation/failover-transport-reference): `failover:` URI, timeout, transaction replay, and commit errors.
- [ActiveMQ Classic — How do I Preserve Order of Messages?](https://activemq.apache.org/components/classic/documentation/how-do-i-preserve-order-of-messages): single consumer, multiple consumers, exclusive consumers, and message groups.
- [ActiveMQ Classic — Message Groups](https://activemq.apache.org/components/classic/documentation/message-groups): `JMSXGroupID`, sticky ownership, and constraints.
- [ActiveMQ Classic — Durable Subscribers in a Network of Brokers](https://activemq.apache.org/components/classic/documentation/how-do-i-use-durable-subscribers-in-a-network-of-brokers): durable subscriber broker moves and stuck backlogs.
- [ActiveMQ Classic — JMX](https://activemq.apache.org/components/classic/documentation/jmx): Broker, Queue, and NetworkConnector MBeans for reconciling message locations.

> **Conclusion:** ActiveMQ Classic's Network of Brokers provides **demand-driven store-and-forward**, not **message store replication**. A bridge can move messages from the head of queue A to the tail of queue B, and consumers can relocate across brokers while messages sit in separate stores: **there is no global ordering**, and **successful client failover does not guarantee every message is immediately available**. To solve the problem properly, choose per-key owners/partitions, validate `eventId` and `aggregateVersion`, monitor **each broker and bridge**, and deploy dedicated HA/backup/replay when SLAs require data accessibility after an owner broker fails.
