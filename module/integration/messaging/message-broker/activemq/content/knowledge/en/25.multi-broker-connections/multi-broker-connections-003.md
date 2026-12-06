# Consumer Demand, Advisories, and Messages Stranded on Intermediate Brokers

> **Chapter:** Multi-Broker Connections  
> **Scope:** Apache ActiveMQ **Classic 5.x**, **Network of Brokers** model with *demand forwarding*. This lesson focuses on how subscriptions/advisories create message forwarding demand, why messages can stop on an intermediate broker, and how to diagnose/remediate them. Artemis uses addresses, queues, and federation/clustering differently; **do not apply Classic `networkConnector` attributes directly to Artemis**.

## 1. Symptom: Consumer Exists, Yet Messages Remain on Another Broker

Suppose there are three independent ActiveMQ Classic brokers:

```mermaid
flowchart LR
    P["Producer"] --> A["Broker A<br/>orders.work"]
    A -->|"Network connector A → B"| B["Broker B<br/>orders.work"]
    B -->|"Network connector B → C"| C["Broker C<br/>orders.work"]
    C --> W["Order worker"]
```

An application sends message `M-42` to queue `orders.work` on **A**. A consumer runs on **C**. If demand propagates across the network bridges and all conditions permit, the message can travel **A → B → C** and be delivered to the consumer.

A problem arises when topology changes:

- `M-42` has already moved from A to B.
- The consumer or bridge path leading to C disappears, or a message is dispatched/prefetched to a broker and then consumption demand changes.
- A new consumer connecting directly to A sees an empty queue and **does not receive `M-42`**, even though `M-42` is still on B.

This can be a **message stranded/stuck on an intermediate broker**, not necessarily a lost message. Brokers in a Network of Brokers **do not form a single physical queue from which every node can pull messages**.

**Key point:** *consumer demand* governs **upcoming forwarding decisions**. It does not guarantee a broker automatically recalls or reverses every message **already forwarded successfully** earlier.

### 1.1. Three States That Must Be Separated

| State | Where? | Meaning |
|---|---|---|
| `Pending/QueueSize` on A | A's store | Message still managed by A, eligible for consumer A or a matching network consumer |
| `InFlightCount` on A | Being delivered from A to consumer/bridge | Message dispatched but not yet ACKed within A's measurement scope |
| `Pending/QueueSize` on B | B's store | Message accepted by B and awaiting processing/forwarding; consumer A **cannot automatically read it** |

A single message can traverse multiple brokers, so summing `EnqueueCount`/`DequeueCount` across A, B, and C **is not** a unique business message count. Use an application `eventId` to trace lineage across nodes.

## 2. What Is Consumer Demand in a Network of Brokers?

Classic implements network connectors as broker-to-broker bridges supporting **store-and-forward**. A core mechanism is **demand forwarding**: the bridge inspects subscriptions/consumers on the remote broker to decide whether to pull messages from the source broker.

For a queue, an actual consumer on B can cause A to see a **network consumer** representing B's demand. A can dispatch messages to that network consumer; the bridge then sends them to B.

```mermaid
sequenceDiagram
    participant W as Consumer on B
    participant B as Broker B
    participant AB as Network bridge A→B
    participant A as Broker A
    W->>B: subscribe orders.work
    B-->>AB: Consumer advisory / subscription demand
    AB-->>A: Create network demand for orders.work
    A->>AB: Dispatch M1 per demand
    AB->>B: Forward M1
    B-->>AB: Protocol acceptance result
    AB-->>A: Complete source delivery when valid
    B->>W: Dispatch M1
```

The diagram illustrates **causal relationships**, not a promise that every step always corresponds to exactly one wire frame or SQL transaction. How the bridge confirms source delivery and protects in-flight messages during network faults depends on broker/client versions, message persistence, and bridge configuration.

### 2.1. Demand Lifecycle

1. A real consumer creates a subscription for `orders.work` on B.
2. Broker B emits an advisory/subscription change event.
3. Network bridge A→B observes B's information and maintains corresponding demand on A.
4. When deliverable messages exist, A treats the network bridge as a **valid consumption path** and forwards per dispatch policy.
5. Consumer on B closes its connection: B reports the change; the bridge updates or removes demand. This transition is **not strictly instantaneous**.
6. Messages already in B's store do not automatically "return" to A merely because demand disappeared.

**Do not misunderstand:** consumer demand **is not** a promise that the consumer will succeed in processing. A consumer may be slow, stalled downstream, holding prefetch, or dead after messages reach B.

### 2.2. "Real Consumer" vs. "Network Consumer"

Broker A may have no Java process directly subscribing to the queue, yet JMX still shows a non-zero consumer count because a subscription was created by the **network bridge** to represent remote demand.

This explains two easily misinterpreted symptoms:

- **A shows a consumer, but no local application exists:** check whether it is a `network consumer`.
- **Consumer count on A drops to 0 after consumer B shuts down, yet A also has no messages left:** messages may have already moved to B's store before demand was removed.

Do not rely solely on `ConsumerCount` to conclude a real local business consumer is present.

## 3. Advisories: Control-Plane Signals, Not Business Confirmation

ActiveMQ Classic uses **advisory messages** to announce broker events such as consumers/subscriptions appearing, disappearing, and related changes. In demand-forwarding setups, **consumer advisories** inform the network bridge of remote demand.

For example, with queue `orders.work`, the related advisory destination looks like:

```text
ActiveMQ.Advisory.Consumer.Queue.orders.work
```

In a Classic Java client, construct advisory topics using the provider API rather than concatenating names arbitrarily:

```java
import org.apache.activemq.advisory.AdvisorySupport;
import org.apache.activemq.command.ActiveMQQueue;
import javax.jms.Topic; // activemq-client 5.x uses javax.jms.

Topic topic = AdvisorySupport.getConsumerAdvisoryTopic(
    new ActiveMQQueue("orders.work"));
```

This snippet illustrates the API and namespace distinction only; **do not mix `jakarta.jms.Topic` and `javax.jms.ConnectionFactory` in the same program**. The complete Java program in section 7 consistently uses `javax.jms.*`.

### 3.1. What Are the Limits of Advisories?

| Information | What Advisories Help With | What Advisories Do **Not** Prove |
|---|---|---|
| Consumer appeared/disappeared | Knowing demand topology is changing | Consumer processed/committed business work |
| Network consumer created | Indicates remote demand reached source broker | Messages will definitely move immediately or reach the right consumer |
| Consumer closed | Knowing demand should be updated | Older messages will automatically return to the source broker |
| Bridge/network reconnect | Observing topology changes | No duplicates, no message loss, or no partition occurred |
| Advisory consumer topic | Debugging activity and subscriptions | Not a complete historical source replacing JMX/store |

Advisories are **control-plane signals**. They can arrive late during bridge/network disruptions; late-joining observers may miss earlier event history. With Network of Brokers, brokers also maintain internal subscription state, so a single advisory message seen by a monitoring tool should not be treated as the entire routing truth.

**Security:** advisory destinations require proper access policies. Do not grant read access to all advisories to business accounts if consumer/topology metadata is sensitive. If configuration blocks information the bridge needs to learn remote demand, dynamic forwarding may stop working as expected; verify exact permissions and policies.

### 3.2. Distinguish Three Events

```text
1. Consumer advisory appears     = subscription demand exists
2. Network bridge forwards M42   = message moved to another broker
3. Consumer ACKs M42             = one delivery acknowledged
```

The three events have distinct timestamps, purposes, and states. Event 1 does not prove event 2; event 2 does not prove event 3.

## 4. Scenario A → B → C: Demand Propagating Across Multiple Hops

When C has a consumer, bridge B→C can see demand from C. B can then advertise that demand upstream to A via bridge A→B, **provided topology and forwarding limits allow it**.

```mermaid
sequenceDiagram
    participant C as Consumer on C
    participant BC as Bridge B→C
    participant B as Broker B
    participant AB as Bridge A→B
    participant A as Broker A
    C->>BC: Subscribe orders.work on C
    BC->>B: Network consumer / demand
    B->>AB: Advisory / demand seen from A
    AB->>A: Network demand to C via B
    A->>AB: M42
    AB->>B: Forward M42
    B->>BC: Forward M42 if demand still valid
    BC->>C: Deliver M42
```

Critical conditions:

- Directional bridges **A → B** and **B → C** exist; demand flows along the bridge's control path, while **messages** follow the configured forwarding direction.
- Subscriptions/demand may need to traverse **two network hops**; network TTL parameters must allow it.
- The destination must be permitted in dynamic/static includes and not blocked by exclusions.
- The real consumer on C remains available; brokers and bridges have not failed.
- The message has not expired, been filtered by a selector, or been held by dispatch to another consumer.
- For messages already residing on B, deciding to forward B→C depends on demand and B→C bridge capability—**there is no central queue manager automatically rebalancing the cluster**.

### 4.1. `networkTTL` Is Hop Count, Not Message Expiration

In ActiveMQ Classic, `networkTTL` bounds network forwarding scope to prevent brokers from forwarding subscriptions/messages in infinite loops. For an A→B→C topology, choose a value large enough for at least two bridge steps; for instance, `networkTTL="3"` in the lab provides headroom.

**Do not confuse with:**

- JMS `timeToLive`: how long a message is allowed to live before expiring.
- `consumerTTL` and `messageTTL` (where supported by version/config): separate hop limits for consumer metadata and messages.
- `redeliveryDelay`: delay before redelivering an un-ACKed message.

A network TTL that is too low can prevent C's demand from being visible to A or stop messages from traversing enough hops, producing the "C online yet A does not forward" symptom. An excessively high TTL in cyclic topologies increases control/data traffic and creates unintended forwarding paths.

### 4.2. `conduitSubscriptions` and Merged Subscriptions

`conduitSubscriptions` is a network connector mechanism that can **merge subscriptions sharing the same destination** when propagating demand across a bridge, especially useful in fan-out/topic topologies to avoid sending redundant copies over the same link.

For queues across multiple brokers, do **not** infer that enabling `conduitSubscriptions` guarantees fair distribution, preserves message position, or eliminates every duplicate network subscription. Actual behavior also depends on network topology, selectors, broker version, and other queue subscription attributes.

### 4.3. Advisory Propagation May Lag Immediately After Reconnect

Do not assume "C creates a consumer and A sees it in the same millisecond." The network bridge must establish connections, synchronize subscription metadata, and update state. Briefly, A may not yet see demand even though C is online.

When debugging, measure separately:

```text
t0 C consumer connected
t1 B shows remote/network demand
t2 A shows propagated demand
t3 A dequeues/forwards M42
t4 C receives M42
```

Large `t1-t0` or `t2-t1` suggests a control-plane issue; large `t3-t2` suggests dispatch/flow-control issues; large `t4-t3` suggests downstream bridge/consumer handling delays.

## 5. Illustrative XML: Two Unidirectional Network Connectors

In the lab, three Classic brokers have **distinct `brokerName`s**, different transport endpoints, and **independent** persistent stores. This is a Network of Brokers, **not an HA shared-store primary/backup**.

### 5.1. Broker A Connects to B

Inside the existing `<broker>` element of `activemq.xml` on broker A, place:

```xml
<networkConnectors>
  <networkConnector
      name="A-to-B"
      uri="static:(tcp://broker-b:61616)"
      dynamicOnly="true"
      conduitSubscriptions="true"
      networkTTL="3"
      decreaseNetworkConsumerPriority="true">
    <dynamicallyIncludedDestinations>
      <queue physicalName="orders.work"/>
    </dynamicallyIncludedDestinations>
  </networkConnector>
</networkConnectors>
```

### 5.2. Broker B Connects to C

Inside the existing `<broker>` element on broker B:

```xml
<networkConnectors>
  <networkConnector
      name="B-to-C"
      uri="static:(tcp://broker-c:61616)"
      dynamicOnly="true"
      conduitSubscriptions="true"
      networkTTL="3"
      decreaseNetworkConsumerPriority="true">
    <dynamicallyIncludedDestinations>
      <queue physicalName="orders.work"/>
    </dynamicallyIncludedDestinations>
  </networkConnector>
</networkConnectors>
```

Broker C in this lab needs no connector pointing back to B; the Java consumer connects directly to C.

**How to interpret each attribute:**

| Attribute | Effect in the Lab |
|---|---|
| `uri="static:(...)"` | Specifies the network connector's remote endpoint; `static` here refers to the endpoint set, **not** forcing every queue to be forwarded |
| `dynamicOnly="true"` | Favors demand-driven forwarding, avoiding intentional static flows for queues without demand |
| `dynamicallyIncludedDestinations` | Limits destinations the bridge considers, does **not** generate consumers on its own |
| `networkTTL="3"` | Sets hop limit high enough for the A→B→C lab; verify per version |
| `conduitSubscriptions="true"` | Controls merging of demand subscriptions, not data balancing across brokers |
| `decreaseNetworkConsumerPriority="true"` | Helps prioritize local consumers over network consumers in applicable cases; does **not** recall already forwarded messages |

**Configuration note:** the snippets above are fragments for **two different broker configuration files** in the lab, not two standalone `<networkConnectors>` blocks to paste into one `activemq.xml`. If a broker already has `<networkConnectors>`, merge them in place and avoid duplicate connectors pointing to the same endpoint causing loops/multiplied demand. Hostnames, ports, and security policies must match your environment.

**Do not enable bidirectional bridges or `duplex=true` out of habit** before mapping actual demand/data paths. Cyclic network topologies can make observing network consumers and subscriptions significantly harder.

### 5.3. Dynamic and Static Subscriptions Are Different

Two configuration forms must be distinguished:

- **Dynamic inclusion:** allows selected destinations to participate **only when demand exists**. This is the main model in this lesson.
- **Static inclusion/forced subscription:** can create forwarding demand for listed destinations even without a real remote consumer, depending on connector settings. For queues, this can cause messages to **leave the source broker and accumulate on another broker**.

Therefore, when messages should stay on A until a valid remote consumer actually exists, do not accidentally add `staticallyIncludedDestinations` or unnecessary force-forward settings. Always test on the actual Classic version, as network connectors have additional parameters and policy interactions.

## 6. Why Do Messages Get Stranded on an Intermediate Broker?

### 6.1. Case A: Demand Existed and Disappeared After Forwarding

```text
t0: Consumer B subscribes orders.work
t1: A receives demand, forwards M42 to B
t2: B accepts M42 into its store
t3: Consumer B disconnects or crashes
t4: A new consumer starts on A
```

At t4, `M42` **may still be on B**. The consumer on A does not see `M42` just by subscribing to a queue with the same name. The message has crossed a **store boundary**.

In topology A→B→C, B is still an intermediate broker connectivity-wise, but at this moment it has no downstream demand and therefore holds the message in B's own queue.

**Consequence:** If operations only inspect queue A and ignore B/C, they may falsely report "message lost."

### 6.2. Case B: Demand from C Drops Before B Finishes Forwarding

```text
C has consumer -> B sees demand -> A forwards M42 to B
                              |
                   B→C bridge down / C loses consumer
                              |
                        M42 stays on B
```

Forwarding A→B and B→C are **two separate network legs**, not a single atomic commit spanning all three brokers. When B cannot forward onward, it retains the pending message to forward once valid demand returns.

Do not assume every mid-flight failure leaves the message specifically on B: it may still be on A, in-flight, or already on C. You must **cross-check the actual state of all three nodes** and when bridge ACKs took effect.

### 6.3. Case C: Prefetch/Dispatch Makes a Broker Look "Empty" Before Business Completion

A network bridge acts as a consumer on the source side and a producer on the target side. On broker A, a message may already be dispatched into the bridge or in-flight; on B it may be in the store/buffer; on C it may already sit in the real consumer's prefetch.

Therefore:

- `QueueSize=0` on A **does not prove** the application processed `M42`.
- `ConsumerCount>0` on B **does not prove** a business process is running on B.
- `QueueSize=0` on B **does not prove** C committed business work.
- A consumer with large prefetch that stops ACKing while keeping its connection open can prevent even distribution and skew queue metrics.

**Prefetch is not the only cause** of stuck messages. It is one factor that delays reclamation/in-flight recovery and distorts perceptions of message location.

### 6.4. Case D: Demand Never Reaches A

Causes:

- `networkTTL`/`consumerTTL` insufficient for the hop count.
- Bridge A→B or B→C not established, failing to reconnect, or network-partitioned.
- Misconfigured `dynamicallyIncludedDestinations`/`excludedDestinations`.
- Advisory/subscription control traffic blocked by configuration or permissions.
- Selector or consumer destination mismatch.
- Actual consumer on C not yet active/ready.

In that case, `M42` **may still sit on A** rather than on an intermediate broker. This is **missing demand/forwarding**, distinct from "`M42` moved and then got stranded."

### 6.5. Case E: Multi-Path Topologies and Duplicate Network Subscriptions

When connecting A↔B↔C or running multiple connectors for the same destination, brokers can see multiple network consumers representing different paths. Loop prevention, message paths, `networkTTL`, subscription suppression, and priority influence path selection.

**Do not try to fix errors by setting TTL to infinity or enabling every bidirectional network connector.** Doing so makes traffic and demand state harder to measure and can send messages to unintended brokers.

## 7. Java JMS: Probe for Sending, Receiving, and Watching Consumer Advisories

The following example uses **ActiveMQ Classic `activemq-client:5.18.5`**, the **`javax.jms`** API, and OpenWire. Do not mix with Spring Boot 3.x `jakarta.jms`. You can run the program separately against broker A, B, or C to observe **which node actually delivers the message**.

### 7.1. Maven Dependency

```xml
<dependency>
  <groupId>org.apache.activemq</groupId>
  <artifactId>activemq-client</artifactId>
  <version>5.18.5</version>
</dependency>
```

The version is illustrative; use a compatible client approved for your project. Brokers must provision queue `orders.work` and grant send/consume permissions. `watch` also requires permission to subscribe to advisory destinations if security policies are restrictive.

### 7.2. Program `NetworkDemandProbe.java`

```java
import java.time.Instant;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import javax.jms.Topic;

import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.advisory.AdvisorySupport;
import org.apache.activemq.command.ActiveMQQueue;

public final class NetworkDemandProbe {
    private static final String QUEUE = "orders.work";

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            usage();
            return;
        }

        String mode = args[0];
        String url = args[1];

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        Connection connection =
                user == null || user.isEmpty()
                    ? factory.createConnection()
                    : factory.createConnection(user, password);

        try {
            switch (mode) {
                case "send":
                    if (args.length != 3) {
                        usage();
                        return;
                    }
                    send(connection, args[2], url);
                    break;

                case "consume":
                    if (args.length != 3) {
                        usage();
                        return;
                    }
                    consume(connection, Integer.parseInt(args[2]), url);
                    break;

                case "hold":
                    if (args.length != 3) {
                        usage();
                        return;
                    }
                    holdAndRollback(
                            connection, Integer.parseInt(args[2]), url);
                    break;

                case "watch":
                    if (args.length != 3) {
                        usage();
                        return;
                    }
                    watchAdvisories(
                            connection, Integer.parseInt(args[2]), url);
                    break;

                default:
                    usage();
            }
        } finally {
            connection.close();
        }
    }

    private static void send(
            Connection connection, String eventId, String url)
            throws JMSException {

        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        try {
            Queue queue = session.createQueue(QUEUE);
            MessageProducer producer = session.createProducer(queue);
            try {
                TextMessage message =
                        session.createTextMessage("event:" + eventId);
                message.setStringProperty("eventId", eventId);

                producer.send(
                        message, DeliveryMode.PERSISTENT, 4, 0L);
                session.commit();

                System.out.printf(
                        "%s SEND_COMMITTED broker=%s eventId=%s%n",
                        Instant.now(), url, eventId);
            } catch (JMSException | RuntimeException failure) {
                try {
                    session.rollback();
                } catch (JMSException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            } finally {
                producer.close();
            }
        } finally {
            session.close();
        }
    }

    private static void consume(
            Connection connection, int max, String url)
            throws JMSException {

        if (max <= 0) {
            throw new IllegalArgumentException("max must be positive");
        }
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        try {
            Queue queue = session.createQueue(QUEUE);
            MessageConsumer consumer = session.createConsumer(queue);
            try {
                connection.start();
                for (int i = 0; i < max; i++) {
                    Message msg = consumer.receive(5000L);
                    if (msg == null) {
                        System.out.printf(
                            "%s TIMEOUT broker=%s%n", Instant.now(), url);
                        break;
                    }
                    try {
                        String eventId =
                                msg.getStringProperty("eventId");
                        System.out.printf(
                            "%s RECEIVE broker=%s eventId=%s redelivered=%s%n",
                            Instant.now(), url, eventId,
                            msg.getJMSRedelivered());
                        session.commit(); // ACK the received message.
                    } catch (JMSException | RuntimeException failure) {
                        session.rollback();
                        throw failure;
                    }
                }
            } finally {
                consumer.close();
            }
        } finally {
            session.close();
        }
    }

    private static void holdAndRollback(
            Connection connection, int seconds, String url)
            throws Exception {

        if (seconds <= 0) {
            throw new IllegalArgumentException(
                    "seconds must be positive");
        }
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        try {
            MessageConsumer consumer =
                    session.createConsumer(session.createQueue(QUEUE));
            try {
                connection.start();
                Message msg = consumer.receive(10000L);
                if (msg == null) {
                    System.out.println("NO_MESSAGE_TO_HOLD");
                    return;
                }

                System.out.printf(
                    "%s HELD broker=%s eventId=%s%n",
                    Instant.now(), url,
                    msg.getStringProperty("eventId"));

                // Intentionally un-ACKed; simulates a slow/disconnected consumer.
                Thread.sleep(seconds * 1000L);
                session.rollback(); // Return delivery to local broker.
                System.out.println("ROLLED_BACK_LOCAL_DELIVERY");
            } finally {
                consumer.close();
            }
        } finally {
            session.close();
        }
    }

    private static void watchAdvisories(
            Connection connection, int seconds, String url)
            throws JMSException {

        if (seconds <= 0) {
            throw new IllegalArgumentException(
                    "seconds must be positive");
        }
        Session session = connection.createSession(
                false, Session.AUTO_ACKNOWLEDGE);
        try {
            ActiveMQQueue physical =
                    new ActiveMQQueue(QUEUE);
            Topic advisory = AdvisorySupport
                    .getConsumerAdvisoryTopic(physical);
            MessageConsumer watcher =
                    session.createConsumer(advisory);
            try {
                connection.start();
                long deadline =
                        System.nanoTime() + seconds * 1_000_000_000L;

                while (System.nanoTime() < deadline) {
                    Message advisoryMessage =
                            watcher.receive(1000L);
                    if (advisoryMessage != null) {
                        // Advisory body contains Classic-specific metadata.
                        // Print class/type first; do not treat as business ACK.
                        System.out.printf(
                            "%s ADVISORY broker=%s type=%s bodyClass=%s%n",
                            Instant.now(), url,
                            advisoryMessage.getJMSType(),
                            advisoryMessage.getClass().getSimpleName());
                    }
                }
            } finally {
                watcher.close();
            }
        } finally {
            session.close();
        }
    }

    private static void usage() {
        System.out.println(
            "Usage: NetworkDemandProbe send <broker-url> <eventId>");
        System.out.println(
            "       NetworkDemandProbe consume <broker-url> <max>");
        System.out.println(
            "       NetworkDemandProbe hold <broker-url> <seconds>");
        System.out.println(
            "       NetworkDemandProbe watch <broker-url> <seconds>");
    }
}
```

**Probe limitations:**

- Takes only one broker URL per process. It does **not** create the Network of Brokers; XML must be configured on the brokers.
- `send` prints `SEND_COMMITTED` only after JMS transaction commit succeeds. If commit fails/disconnects, do not treat prior output as proof the broker accepted the message.
- `consume` receives and commits immediately, so it only verifies **delivery from one broker**, without simulating long business work.
- `hold` intentionally receives and then calls `rollback()` to return the delivery to **the serving session/broker**; it does not return the message across earlier network hops.
- `watch` only indicates whether a consumer advisory event was seen by the client during the watch window; it does **not** verify network demand traversed A→B→C. Cross-check JMX and connection/bridge logs as well.
- Do not run `hold` or fault injection on a real business queue; repeated rollbacks can trigger redelivery policies/DLQ.

### 7.3. Lab Scenario 1: C's Demand Propagates Through B to A

1. Start Classic A, B, C with the XML from section 5, confirming both network connectors are established.
2. Open advisory watchers on **A and B** before adding consumer C.
3. Send M1 to **A**; with `dynamicOnly=true` and no consumers on B/C yet, M1 usually waits in queue A.
4. Start consumer on C; demand can propagate C→B→A. A forwards M1 to B, and B to C.
5. Consumer C prints `RECEIVE broker=C eventId=M1`, then commits.
6. Cross-check JMX queues on A/B/C; do not treat cumulative Enqueue counts on individual nodes as logical message counts.

Illustrative commands (with classpath built):

```bash
# Terminal A: watch advisories on A
java -cp "target/classes:target/dependency/*" \
  NetworkDemandProbe watch tcp://broker-a:61616 45

# Terminal B: watch advisories on B
java -cp "target/classes:target/dependency/*" \
  NetworkDemandProbe watch tcp://broker-b:61616 45

# Terminal producer: send to A
java -cp "target/classes:target/dependency/*" \
  NetworkDemandProbe send tcp://broker-a:61616 M1

# Terminal worker: receive from C
java -cp "target/classes:target/dependency/*" \
  NetworkDemandProbe consume tcp://broker-c:61616 1
```

On Windows, the classpath separator is `;` instead of `:`. The example assumes dependency JARs are in `target/dependency`; this article does not execute an actual Maven build.

**If C TIMES OUT:** check in turn `ConsumerCount` on C, demand on B, demand on A, bridge connections/TTL, selectors/filters, and queue states on each broker. Do not jump to the conclusion that the message was lost.

### 7.4. Lab Scenario 2: Proving a Message Moved to B Does Not Automatically Return to A

Keep the **unidirectional topology A→B→C**, with no consumer on C and no reverse bridge B→A. Use a new message M2 and a temporary consumer on B:

```bash
# 1. Send message on A before B has a real consumer.
java -cp "target/classes:target/dependency/*" \
  NetworkDemandProbe send tcp://broker-a:61616 M2

# 2. Create demand on B; wait for bridge to forward M2 from A to B.
#    Once received, hold 3 seconds then rollback on B.
java -cp "target/classes:target/dependency/*" \
  NetworkDemandProbe hold tcp://broker-b:61616 3

# 3. After B receives/rolls back and there is no consumer C,
#    try receiving on A: do not expect to see M2.
java -cp "target/classes:target/dependency/*" \
  NetworkDemandProbe consume tcp://broker-a:61616 1

# 4. Check on B: M2 may still reside on B.
java -cp "target/classes:target/dependency/*" \
  NetworkDemandProbe consume tcp://broker-b:61616 1
```

**Lab acceptance criteria:** Only evaluate steps 3/4 after step 2 prints `HELD eventId=M2` and JMX confirms A→B forwarding finished. If `HELD` never occurred, demand/bridge did not work; stuck messages cannot be concluded. If another consumer is reading the same queue, results are indeterminate. If B has a consumer on C or another forwarding path, M2 may have already moved onward.

In step 3, opening a consumer on A **could create new demand in a bidirectional bridge topology** and pull the message back; the lab intentionally omits the reverse path to keep the unidirectional proof clean. In production, do **not** add a reverse bridge solely to pull messages back without analyzing loops/duplicates/ordering.

### 7.5. Lab Scenario 3: Downstream Bridge Failure After Forwarding

To match the case where B is an intermediate broker for C:

1. Consumer C runs, creating demand C→B→A.
2. Observe a message from A already forwarded to B.
3. In a **test environment**, break connector B→C or stop C at a controlled point; capture queue/in-flight states on A, B, and C.
4. Determine where the message actually sits, without guessing from a single log.
5. Restore the connector and consumer C; verify whether the backlog drains or remains on B, and analyze why.

This scenario has a **race window**, so it is not guaranteed to leave "M42 stuck on B" every single run. For a reliably repeatable test, use **broker JMX metrics and controlled network fault gates** to prove location before/after each step; never report PASS by guesswork.

## 8. Diagnosing Along Both the Data Path and Demand Path

The best support workflow always answers **two separate questions**:

1. **Has consumer demand traveled from C through B to A?**
2. **Is the message data currently on A, B, or C?**

### 8.1. Signal Table per Broker

| Broker | Control-Plane / Demand Checks | Data-Plane Checks |
|---|---|---|
| **A** | Is network bridge A→B connected? Is there a network consumer for `orders.work`? | `QueueSize`, `InFlightCount`, `EnqueueCount`, `DequeueCount` of queue A |
| **B** | Is bridge B→C connected? Is demand from C visible? Does network demand to A still exist? | Pending/in-flight messages on B? Forwarding onward to bridge C? |
| **C** | Is a real Java consumer connected with the right selector? | Pending/in-flight on C; has the consumer ACKed/committed? |

Use Classic Web Console/JMX, noting that MBean names, `QueueSize` calculation, and network consumer visibility vary by version. **Do not sum the three `QueueSize` values as an exact count of one logical message** while in-flight transfers/duplicates occur during bridge failover; also use `eventId` and point-in-time snapshots.

### 8.2. Decision Tree

```mermaid
flowchart TD
    S["M42 has not reached consumer C"] --> A{"Is M42 still pending on A?"}
    A -->|"Yes"| D{"Does A see remote demand via bridge?"}
    D -->|"No"| CTL["Check advisories, subscriptions,<br/>TTL, includes, bridge connection"]
    D -->|"Yes"| FLOW["Check dispatch, selector,<br/>prefetch, flow control, network latency"]
    A -->|"No"| B{"Is M42 pending/in-flight on B?"}
    B -->|"Yes"| BD["Check B→C demand and bridge,<br/>consumer C, retries, queue state"]
    B -->|"No"| C{"Is M42 on C or already ACKed?"}
    C -->|"On C"| HC["Check consumer/prefetch,<br/>listener, ACK, and DLQ"]
    C -->|"Unclear"| AUD["Reconcile eventId, bridge logs,<br/>destination metrics, expiry/DLQ"]
```

The decision tree assumes a method to locate `M42` by `eventId`: use controlled, volume-bounded **JMS browsing or test probes**, rather than scanning millions of messages on an overloaded broker just to find one ID. Aggregate JMX counters do **not** identify specific message IDs on their own.

### 8.3. Misleading Configuration Checklist

- Is `dynamicOnly` enabled? Is `staticallyIncludedDestinations` forcing forwarding despite missing consumers?
- Do `dynamicallyIncludedDestinations`/`excludedDestinations` cover the right queue?
- Is network TTL large enough for the hop count without being excessive in cyclic topologies?
- Are network connector pairs duplicated, reversed, or unexpectedly `duplex`?
- Is consumer C active, yet using a queue selector that mismatches?
- Are advisory/demand control messages blocked by ACLs or broker policies?
- Is the network bridge reconnecting repeatedly (auth, TLS, transport timeout)?
- Did another local or network consumer take `M42` earlier?
- Is queue B hitting memory/store limits or producer/consumer flow control?
- Did expiration, redelivery, or DLQ policies move the message out of the expected queue?

## 9. Remediation Options: Choose by Root Cause, Not "Increase TTL Everywhere"

### 9.1. Message Already Resides on Broker B

**Immediate, safer fix:** restore a valid consumer **on B** or restore downstream demand **B→C** to drain pending messages. If messages must be moved back to A, use a purpose-built administrative/bridge/consumer-republish procedure with `eventId` protection and loss/duplicate controls.

Do not delete queue B or manually edit internal stores just because A shows no messages. If republishing via an application:

- ACK source messages only after the target confirms durable receipt per policy.
- Accept the possibility of replay/duplicates across the commit boundary of two independent brokers.
- Use business `eventId` and inbox/idempotency at the destination consumer.
- Audit `eventId, sourceBroker, targetBroker`; rate-limit to avoid overload.
- For financial messages, run reconciliation before bulk migration.

### 9.2. Message Still on A, No Demand

Fix the **control plane**:

- Verify C actually subscribes to the right queue and selector.
- Verify B→C and A→B are established.
- Check `networkTTL`/`consumerTTL`, destination inclusions/exclusions, and advisory permissions.
- Once demand appears on A, inspect dispatch and bridge flow control next.

Changing broker configuration without verifying demand afterward can turn a "not forwarding" bug into a "forwarding to the wrong broker" bug.

### 9.3. Prioritizing Local Consumers Over Network Consumers

`decreaseNetworkConsumerPriority="true"` can help when local consumers should be preferred while both local and network demand exist. However, test with your exact broker version and dispatch policy:

- It does **not** force messages already stored on B back to A.
- It does **not** clear prior prefetch/in-flight deliveries.
- It does **not** automatically create cluster-wide load balancing or a global FIFO contract.

If the workload requires strict ordering or locality by `orderId`, consider **key-based partitioning/ownership design** from the start instead of treating Network of Brokers as a single-order distributed queue.

### 9.4. Which Topologies Avoid Multi-Hop Forwarding?

Options to consider:

| Requirement | Architecture to Consider | Trade-Off |
|---|---|---|
| Consumers concentrated on C | Producers connect directly to C or a suitable broker | Fewer hops, but depends on C's endpoint |
| Need HA rather than multi-site linking | Use HA primary/backup with proper store/replication | Completely different from network forwarding |
| Need to send events to many parties | Topics with durable subscriptions or suitable federation model | Fan-out differs from competing queue consumers |
| Need cross-region job handoff | Unidirectional bridge with clear ownership and replay mechanism | May raise latency; requires reconciliation |
| Need processing pinned per partition | Key-based partitioning/routing without automatic reverse moves | Adds ownership assignment logic |
| Consumer location changes frequently | Explicit destination routing design and per-broker pending monitoring | More complex routing management |

**Do not equate Network of Brokers with shared-store HA:** networked brokers usually have **separate stores**, so once a message moves to B, A cannot see into B's store.

## 10. Failure Case Testing

| Case | Setup | Expected Verification |
|---|---|---|
| **No demand** | Send M1 to A with no consumer on B/C | With dynamic forwarding, M1 usually stays on A |
| **One hop** | Consumer B appears | A creates network demand; M1 can be delivered via B |
| **Two hops** | Consumer C, connectors A→B→C | Demand propagates across hops; M1 can reach C |
| **TTL too low** | C invisible from A | M1 may remain on A; do not mistake for "lost" |
| **Bridge A→B down** | Consumers B/C present, bridge broken | A holds backlog; check reconnect |
| **Bridge B→C down** | M already reached B | B can hold backlog; recovery when C demand returns |
| **Consumer B disappears** | B received M2 but did not commit | M2 may redeliver and remain on B; A does not pull it back |
| **Large bridge prefetch** | Downstream consumer slow/lost | Observe in-flight vs. pending; avoid misreading metrics |
| **Unintended static forwarding** | Forced subscription without consumer | Messages can pile up on remote broker |
| **Multiple network paths** | Bidirectional/mesh connectors enabled | Watch duplicate network subs, TTL/paths; verify loop suppression |
| **Local consumer A appears late** | M already on B, A has no reverse link | A does not get old M merely by starting a new consumer |
| **JMS client reconnect** | Kill consumer C and restart | Redelivery/ACK and message location after restart |
| **Persistent message and broker restart** | Message on B, restart B on existing store | Un-ACKed messages survive per store/policy |
| **Message expiry/DLQ** | TTL/delivery attempts differ from lab | Distinguish policy-handled messages from stuck on B |
| **Multiple consumers** | Consumers on A, B, C active concurrently | Do not assume global FIFO business completion |

**Acceptance should rely on `eventId` and per-broker state over time.** A single Java consumer `TIMEOUT` only proves that client received nothing during the wait window; it does not verify whether the message was lost or which node holds it.

## 11. Ongoing Operations and Observability

### 11.1. Recommended Metric Set

| Group | Metric/Signal | Question |
|---|---|---|
| Destination per node | `QueueSize`, `InFlightCount`, enqueue/dequeue rate | Is backlog accumulating on an intermediate broker? |
| Network connectors | Connected/disconnected, reconnect count, bridge throughput | Is the forwarding link still working? |
| Consumer subscriptions | Local vs. network consumers, destination, selector | Where did demand originate and which nodes did it reach? |
| Advisory control plane | Consumer start/stop, consumer advisory topic | Are subscription changes reaching recipients? |
| Persistent store | Store usage, memory, disk, cursor pressure | Are messages held due to storage/flow control? |
| Application | `eventId`, delivery count, processing/ACK latency | Was the message truly processed/committed or only forwarded? |
| Topology | Broker path, network hops, primary endpoint | Did routes/TTL change after deploy? |

Automate alerts **per broker**: queue `orders.work` on A may be empty while B holds a large backlog. A dashboard querying only A will miss this condition.

### 11.2. Event Investigation Procedure

1. Obtain `eventId=M42` and where the producer confirmed `send/commit`.
2. Identify which broker the final real consumer is expected on.
3. Capture snapshots of **A, B, C**: pending queue, in-flight, bridge status, and network consumers.
4. Trace advisories/demand from the consumer back toward the source.
5. Check network forwarding logs along the message path.
6. Verify whether `M42` was ACKed by any consumer, moved to DLQ, expired, or deleted by an admin.
7. Only after knowing where `M42` sits should you restore consumers/bridges or perform controlled migration.
8. After remediation, verify **business side effects** and duplicates, not just queue size returning to 0.

### 11.3. Promises You Must Never Make

Do not promise:

- "Any consumer on any broker can always immediately read any message."
- "Removing demand automatically returns messages to the producer's broker."
- "Consumer advisory appearing means the message is processed."
- "`networkTTL=3` guarantees every broker cycle is free of bugs/races."
- "Enabling bidirectional network connectors automatically fixes stuck messages."
- "Two networked brokers equal a shared-data HA pair."

These claims ignore broker-local queue custody, forwarding timing, subscription timing, and persistent store boundaries.

## 12. Practice Questions

1. A message is committed by a producer on A, then forwarded to B. A new consumer appears on A but does not receive it. Why is this insufficient to conclude the message was lost?
2. Distinguish a **real consumer on B** from a **network consumer on A** representing B's demand. Why can A's consumer count be non-zero without any local Java process?
3. Consumer C is running, yet A sees no remote demand. Which two network bridges and parameters would you inspect first?
4. How does `networkTTL` differ from `JMS timeToLive`? Why can too low a TTL break two-hop forwarding?
5. A message forwards A→B and then consumer B closes. Why does broker A not automatically pull the message back from B?
6. Are `conduitSubscriptions` and `decreaseNetworkConsumerPriority` mechanisms for moving messages back from B to A? Explain their true scope.
7. Using `NetworkDemandProbe`, design a test proving **demand reached A** while **messages are sitting on B**. Which JMX evidence should you record?
8. Why does a queue with three competing consumers on A/B/C not guarantee global FIFO or exactly-once business processing?
9. If `staticallyIncludedDestinations` is configured for a queue with no remote consumer, what is the risk of backlog accumulating on another broker?
10. When messages must be moved from B back to A, what should be done to reduce loss/duplicate risk across the boundary of two independent broker transactions?

## 13. References

- [ActiveMQ Classic — Networks of Brokers](https://activemq.apache.org/components/classic/documentation/networks-of-brokers): broker connection model and demand forwarding.
- [ActiveMQ Classic — Network Connector](https://activemq.apache.org/components/classic/documentation/network-connector): connector attributes such as dynamic subscriptions, TTL, and forwarding.
- [ActiveMQ Classic — ActiveMQ Advisory Messages](https://activemq.apache.org/components/classic/documentation/advisory-message): consumer advisories and observation via Classic API.
- [ActiveMQ Classic — How Do I Use JMS to Connect to a Network of Brokers?](https://activemq.apache.org/components/classic/documentation/how-do-i-use-jms-to-connect-to-a-network-of-brokers): how clients interact with a network.
- [ActiveMQ Classic — Why Do I Have Messages Stuck in a Queue?](https://activemq.apache.org/components/classic/documentation/why-do-i-have-messages-stuck-in-a-queue): factors preventing messages from reaching consumers as expected.
- [ActiveMQ Classic — Prefetch Policy](https://activemq.apache.org/components/classic/documentation/what-is-the-prefetch-limit-for): distinguishing pending from dispatched/in-flight.

**Key takeaway:** With ActiveMQ Classic Network of Brokers, **consumer demand** is propagated across network bridges via **advisory/subscription metadata**; it governs **forwarding of new messages**, without creating a global queue or automatically returning transferred messages to the source broker. When a message "disappears" from A yet consumer C does not receive it, inspect the **demand path C→B→A** and **data path A→B→C** independently, verify queue/in-flight metrics on **each broker**, and only recover/migrate once you know where the message is actually stored.
