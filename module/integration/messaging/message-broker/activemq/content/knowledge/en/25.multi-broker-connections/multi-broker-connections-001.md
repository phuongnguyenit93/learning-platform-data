# Classic Network of Brokers and the Store-and-Forward Mechanism

> **Chapter:** Multi-Broker Connections  
> **Scope:** Apache ActiveMQ **Classic**, network connectors, demand forwarding, persistent storage (KahaDB), Java/JMS, and verification when broker links fail or recover. This is not the cluster/federation mechanism of Artemis or an HA broker using shared store.

A system has a producer placed near broker **A**, while processing workers are placed near broker **B**. The producer only sends messages to A and the workers only receive from B. ActiveMQ Classic's **Network of Brokers** allows A to establish a network bridge to B; when B has matching consumer demand, A can forward messages to B. If the network link is interrupted, **committed persistent messages that have not yet been consumed can be retained on A**, waiting for the link and remote consumer demand to be restored.

The key keyword is **demand**. Network of brokers **does not automatically replicate all queues**, does not guarantee that the same message always exists on two KahaDB stores, and does not turn A/B into a single logical broker. Mistaking store-and-forward for replication easily leads to flawed HA designs, miscalculated disk sizing, and duplicate-processing bugs at consumers.

## 1. Distinguishing Message Forwarding, Load Distribution, and HA

| Requirement | What Classic Network of Brokers Can Do | What Must Not Be Inferred |
|---|---|---|
| Consumer B processes messages sent by producer to A | A can forward over a network bridge based on demand from B | B automatically owns A's entire backlog |
| Retain messages when A–B disconnects | A can hold **persistent** backlog in its own store | Non-persistent messages always survive a crash |
| Workers on A and B both consume from the queue | Network consumers can compete with local consumers | There is a shared physical queue or global FIFO |
| One broker is completely lost | Network bridges can connect remaining healthy brokers according to topology | B is automatically a standby backup of A with a complete copy |
| Guarantee business logic executes only once | Not satisfied by itself | JMS ACK, forwarding, and DB commit form one atomic transaction |
| Connect a Classic broker with Artemis | Requires compatible mechanisms/protocols designed specifically | Copying Classic XML `networkConnector` into Artemis `broker.xml` |

### 1.1. Basic Diagram

~~~mermaid
flowchart LR
    P["Java/JMS Producer"] --> A["Classic Broker A<br/>Separate KahaDB"]
    A == "Network bridge<br/>by demand" ==> B["Classic Broker B<br/>Separate KahaDB"]
    B --> C["Java/JMS Consumer"]
    L["Link A-B lost"] -. "Pending persistent<br/>can still remain on A" .-> A
~~~

Having the same queue name **LAB.NOB.JOBS** on A and B **does not mean the same data structure**. A can store the message locally, then dispatch it to a network consumer and forward it to B. Each broker manages its own storage, client connections, and transaction state.

### 1.2. Business Message Example

~~~text
Destination: LAB.NOB.JOBS
DeliveryMode: PERSISTENT
commandId: cmd-4001
Body: {"type":"ReserveStock","orderId":"OD-1042"}

Producer connects to A.
Fulfillment consumer connects to B.
~~~

Consumer B can receive **cmd-4001** when the network bridge establishes an appropriate forwarding path. Conversely, if B does not yet have remote consumer demand and the bridge operates purely by demand, **A can hold the message**, even while the A–B socket remains connected.

**Bridge connected differs from message forwarded; forwarded differs from business completed.** Four states must be observed separately: producer commit on A, pending/demand on A, message arrival/dispatch on B, and consumer B business commit/JMS ACK.

## 2. Network Connector vs. Transport Connector

ActiveMQ Classic has two configuration groups:

- **transportConnector:** an endpoint that the broker opens for clients or other brokers to connect to, such as OpenWire TCP.
- **networkConnector:** configures a broker to proactively establish a network bridge to another broker and handle demand subscriptions/destination forwarding.

~~~text
Producer → Broker A :61616       (transportConnector of A)

Broker A:
    networkConnector → static:(tcp://127.0.0.1:61617)
                                    |
                                    v
                             Broker B :61617
                             (transportConnector of B)

Consumer → Broker B :61617
~~~

A **TCP dial A → B** must not be mechanically interpreted as meaning all traffic and all destinations only ever flow A → B. The bridge type, remote consumer demand, duplex setting, destination filters, and broker routing determine how messages are allowed to move.

### 2.1. How Does Demand Forwarding Work?

~~~mermaid
sequenceDiagram
    participant C as Consumer B
    participant B as Broker B
    participant N as Network bridge A-B
    participant A as Broker A
    C->>B: Subscribe LAB.NOB.JOBS
    B->>N: Consumer demand via advisory
    N->>A: Create matching network consumer
    Note over A: Queue has pending message
    A->>N: Dispatch message per demand
    N->>B: Forward to remote destination
    B->>C: Deliver message
    C->>B: ACK / commit receive
~~~

This is a **logical** sequence, not an exact description of every frame, message journal record, or internal transaction of every Classic version. In practice, the broker may prefetch/dispatch, manage network consumer acknowledgments, and use persistence according to its implementation.

Network bridges rely on **consumer advisories** to learn about remote subscriptions. Arbitrarily disabling advisory support or breaking required advisory permissions/paths can prevent the bridge from detecting demand from B.

### 2.2. Why Does Demand Differ from Replication?

- **Demand-driven forwarding:** only when there is a matching remote consumer/subscription does A have a reason to transfer messages over the bridge.
- **Replication:** copies state/records to recover when a node is lost, regardless of whether consumer B is online.

A Network of Brokers defaults closer to the first model. Static demand/forced forwarding forms can be explicitly configured depending on version, but that changes routing policy—**it does not automatically turn two brokers into HA replication**.

## 3. Two ActiveMQ Classic Brokers Lab Configuration

Run **two separate Classic processes**, with these test values:

| Broker | brokerName | OpenWire TCP | KahaDB |
|---|---|---|---|
| A | **nob-a** | **127.0.0.1:61616** | **data/nob-a/kahadb** |
| B | **nob-b** | **127.0.0.1:61617** | **data/nob-b/kahadb** |

The two brokers must have **independent data directories**. Do not let two processes share the same KahaDB concurrently. Because A and B are on the same lab host, the URIs use loopback; when running on two hosts, private DNS/IP and appropriate firewall/TLS must be used.

### 3.1. Broker A: Connecting to B

The following fragments must be inserted **inside the corresponding broker element of Classic `activemq.xml`**:

~~~xml
<!-- Broker A, Classic activemq.xml -->
<persistenceAdapter>
    <kahaDB directory="data/nob-a/kahadb"/>
</persistenceAdapter>

<transportConnectors>
    <transportConnector name="openwire-a"
                        uri="tcp://127.0.0.1:61616"/>
</transportConnectors>

<networkConnectors>
    <networkConnector
            name="a-to-b"
            uri="static:(tcp://127.0.0.1:61617)"
            networkTTL="1"
            duplex="false"
            dynamicOnly="true"
            conduitSubscriptions="true"
            decreaseNetworkConsumerPriority="true">
        <dynamicallyIncludedDestinations>
            <queue physicalName="LAB.NOB.JOBS"/>
        </dynamicallyIncludedDestinations>
    </networkConnector>
</networkConnectors>
~~~

Explanation:

- **static:(...)** is an explicit list of remote endpoints, not multicast discovery.
- **networkTTL=1** fits a single network hop topology A → B. **It is not a JMS message time-to-live in seconds.**
- **duplex=false** keeps the lab simple: one connector initiated by A instead of configuring unverified symmetric paths.
- **dynamicOnly=true** requires remote dynamic demand; if B has no consumer on this queue, A **is not forced to forward** the backlog.
- **conduitSubscriptions=true** allows merging compatible network subscriptions, reducing redundant forwarding in applicable cases.
- **decreaseNetworkConsumerPriority=true** helps prioritize local consumers over network consumers when the configuration takes effect, though it does not create an absolute local-first guarantee.
- **dynamicallyIncludedDestinations** restricts the bridge to the assigned queue. Avoid wildcarding all production queues.

**Note:** the word **static** in the URI only refers to how the remote broker is located; the word **dynamic** in **dynamicOnly** refers to consumer demand. The two concepts do not contradict each other.

### 3.2. Broker B: Listener, No Reverse networkConnector Needed Yet

~~~xml
<!-- Broker B, Classic activemq.xml -->
<persistenceAdapter>
    <kahaDB directory="data/nob-b/kahadb"/>
</persistenceAdapter>

<transportConnectors>
    <transportConnector name="openwire-b"
                        uri="tcp://127.0.0.1:61617"/>
</transportConnectors>
~~~

B must set **brokerName=nob-b** in its broker configuration, and A **nob-a**; do not share `brokerName` or data directory. For a unidirectional demand-driven lab, **B does not need an additional networkConnector to A**. Adding symmetric bridges without a proper design can create duplicate network demand, loops, or hard-to-observe forwarding paths.

**These fragments are not complete `activemq.xml` files.** If the file already has **persistenceAdapter**, **transportConnectors**, or **networkConnectors**, add/edit the entries in the right place; do not duplicate the root elements. Check the Classic XML namespace and **server startup logs** to verify the broker parsed the config and the bridge connected successfully.

### 3.3. Authorization and Real Connections

The lab example omits credentials/TLS. In production you must:

1. Use a transport with appropriate TLS (e.g., Classic SSL/OpenWire transport configured with the proper keystore/truststore).
2. Provision a dedicated bridge principal/credentials; do not use an admin wildcard.
3. Restrict TCP source Broker A → Broker B via private network/firewall.
4. Permit only bridge subscriptions/destinations matching the contract, including required advisory permissions.
5. Protect JMX/web console separately; opening the OpenWire port must not expose the console.

If the bridge reports an authentication failure, **do not disable broker security** to fix it. Identify the principal, destination authorization, and advisory state, then retest with narrow permissions.

## 4. Store-and-Forward: Exact Conditions

### 4.1. What Steps Does a Persistent Message Go Through?

~~~text
1. JMS producer sends a PERSISTENT message to A, queue LAB.NOB.JOBS.
2. Producer completes the send transaction on A.
3. A persists the message/reference in the persistent store according to broker state.
4. A consumer appears on B; advisory/demand reaches the network bridge.
5. The network consumer on A can dispatch the pending message.
6. The bridge forwards to B along the permitted path and policy.
7. Consumer B receives and ACKs/commits within B's session.
~~~

The producer **commit on A** milestone does not mean the message is already on B. The bridge **forward** milestone does not mean consumer B has updated its database. Nor is there a single atomic transaction spanning **KahaDB A, KahaDB B, and the application DB**.

### 4.2. Link A–B Down: Broker A Can Still Receive Messages

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant A as Broker A + KahaDB
    participant N as Network link
    participant B as Broker B
    participant C as Consumer B
    Note over N: Link DOWN
    P->>A: Send PERSISTENT cmd-4001
    A->>A: Commit / store on A
    A-->>P: Send OK
    Note over A: Message is pending on A
    Note over N: Link UP
    C->>B: Subscribe queue
    B->>N: Demand propagated while bridge active
    N->>A: Create network consumer
    A->>N: Forward cmd-4001
    N->>B: Route message
    B->>C: Deliver message
~~~

For a message to remain intact and be transferable after the link recovers, at minimum you need:

- **DeliveryMode.PERSISTENT**, with the producer transaction committed.
- Persistence enabled and **KahaDB A intact**; volume not lost on restart.
- The message has not expired, been administratively deleted, or been ACKed by another consumer.
- A/B reconnect, with credentials and destination filters still valid.
- Remote consumer/subscription demand appears when the bridge uses `dynamicOnly=true`.
- The broker does not hit disk/store limits causing send or recovery to fail.

**If B has no consumer demand, A can continue holding the backlog even while the network bridge is connected.** This is not evidence that the bridge is broken.

### 4.3. Common Misconceptions

| Misconception | Correct Explanation |
|---|---|
| “If A send OK, then B already has the message.” | Only proves the send result on A per transaction/transport. |
| “If the bridge is connected, it automatically drains all of A.” | Requires remote demand and matching destination if demand-driven. |
| “Persistent message means B definitely has a copy if A loses its disk.” | Unforwarded persistent messages may exist only in KahaDB A. |
| “Store-and-forward guarantees exactly-once.” | Producer retries, bridge ACK ambiguity, and consumer redelivery still cause duplicates. |
| “Network TTL=1 means the message expires after one second.” | That is the network hop limit, not JMS TTL. |
| “A and B are one global queue.” | Each broker owns independent queue/message state; there is no global FIFO. |

## 5. `networkConnector` Attributes to Understand

| Option | Effect | Risk of Misinterpretation |
|---|---|---|
| **uri** | How to locate the remote endpoint (static, discovery, or other suitable transport) | Passing an Artemis Core URI into a Classic connector without checking protocol |
| **networkTTL** | Network hop limit for messages/subscriptions | Confusing with JMS message lifetime |
| **duplex** | Mechanism to establish a bidirectional bridge over a single connection when supported | Creating duplicate symmetric connectors |
| **dynamicOnly** | Restricts forwarding to dynamic demand | Expecting B to store everything when consumers are offline |
| **conduitSubscriptions** | Combines compatible subscriptions per bridge policy | Treating it as business deduplication |
| **decreaseNetworkConsumerPriority** | Biases priority toward local consumers | Assuming absolute local-first behavior |
| **suppressDuplicateQueueSubscriptions** | Suppresses duplicate remote queue demand in multi-path topologies | Treating it as exactly-once delivery |
| **dynamicallyIncludedDestinations** | Allowlist of destinations eligible for demand-based forwarding | Using overly broad wildcards across trust boundaries |
| **excludedDestinations** | Excludes destinations from forwarding | Forgetting to exclude DLQ/admin queues |
| **prefetchSize** (when supported) | Controls dispatch/in-flight count of network consumer | Assuming `prefetch=1` eliminates all duplicates |

### 5.1. Network Hop Limit vs. Time TTL

~~~text
networkTTL=1:
    A → B                  One network hop
    A → B → C              Must not traverse two hops

JMS time-to-live=15 minutes:
    A message can expire by time even when
    networkTTL=10 and the network bridge link is up.
~~~

Increasing `networkTTL` only expands the allowed hop count; **it does not create remote consumers**, fix destination filters, or disable JMS expiration. With a three-broker topology, test both **demand propagation** and message forwarding across the exact number of hops.

### 5.2. Do Not Confuse Static Discovery with Static Forwarding

~~~xml
<networkConnector name="a-to-b"
                  uri="static:(tcp://127.0.0.1:61617)"
                  dynamicOnly="true"
                  networkTTL="1"/>
~~~

A **static URI** tells A where B is located. **dynamicOnly=true** still means forwarding is based on dynamic demand. If business requirements demand transferring messages to B before consumer B comes online, design **static subscriptions/statically included destinations** appropriate for the Classic version and test storage behavior on B, rather than just seeing the word `static` in the URI.

### 5.3. Local Consumers and Remote Network Consumers

When A has local consumers and B also has consumers, the network consumer can compete for messages on A. **decreaseNetworkConsumerPriority** is a tool that influences dispatch priority, not an active/passive HA contract. Actual order is also affected by prefetch, timing, message priorities, selectors, and available consumers.

If every message must be processed on A while A is healthy and only moved to B when A fails, there must be an **explicit consumer/route orchestration mechanism**. Do not rely solely on network consumer priority.

### 5.4. Conduit Subscriptions Are Especially Important for Topics

Multiple remote topic subscribers on B do not necessarily require A to forward identical copies for every network subscription. **conduitSubscriptions** allows merging eligible network subscriptions under supported conditions, reducing unnecessary traffic across the bridge.

However, topic subscribers still receive events according to their own subscription semantics. Conduit **does not prove business exactly-once**, and selectors, durable subscribers, broker paths, version, and multi-path topologies must still be considered.


## 6. Queues, Topics, and Remote Subscriptions Do Not Share the Same Semantics

### 6.1. Queue: Competing Processing, Not Replicating Every Message

For queue **LAB.NOB.JOBS**, a consumer on A and a consumer on B can both create demand to process messages sent by a producer to A.

~~~text
Producer → Broker A / LAB.NOB.JOBS
                    |
                    +-- Local Consumer A
                    |
                    +-- Network Consumer A→B
                                  |
                                  v
                           Broker B / LAB.NOB.JOBS
                                  |
                           Consumer B
~~~

A message is dispatched along one consumption path under normal conditions, though redelivery can still occur if ACK/transaction does not complete. Do not use Network of Brokers to claim A and B have **a single queue with global ordering**.

**Tricky case:** if A already has a very fast local consumer, many messages may be processed on A even if B has demand. If A has no consumer, messages may go to B while the bridge is active. If both A and B have producers on the same-named queue, **network-wide business ordering** has even less guarantee from JMS queue semantics alone.

### 6.2. Topic: Valid Fan-Out and Messages May Not Be Retained Offline

~~~mermaid
flowchart LR
    PA["Topic producer A"] --> TA["Topic A<br/>LAB.NOB.EVENTS"]
    TA --> SA["Subscriber A"]
    TA --> NB["Network bridge<br/>remote demand"]
    NB --> TB["Topic B<br/>LAB.NOB.EVENTS"]
    TB --> SB1["Subscriber B1"]
    TB --> SB2["Subscriber B2"]
~~~

A valid topic event can be delivered to multiple subscribers. That is **fan-out**, not duplicate queue processing. **conduitSubscriptions** can merge demand across the bridge link to limit redundant transfers; B still distributes to local subscribers according to its subscription semantics.

With a **non-durable topic subscriber**, when client B is offline it has no guarantee of receiving events published prior to re-subscribing. If the bridge only forwards on demand and B has no subscriber, A may have no reason to retain the event for later transfer.

With a **durable subscription**, separate design and testing are required: client ID, subscription name, subscriber lifecycle, bridge demand propagation, `networkTTL`, and Classic version policies. Do not assume that merely creating a durable subscriber on B guarantees all events published from A while the link was down are stored for it.

### 6.3. Temporary Destinations and Request–Reply

**JMSReplyTo** may contain a `TemporaryQueue`. A temporary destination depends on the connection that created it; routing over a broker network does not automatically guarantee the reply arrives after the requester disconnects. For cross-broker request–reply:

1. Verify whether the bridge supports and is configured to forward temporary destinations in the topology.
2. Ensure the reply direction has a valid route and send permissions.
3. Do not use `TemporaryQueue` to hold late responses after a requester restart.
4. Use stable **requestId/correlationId** and a reply queue with an appropriate lifecycle if recovery is needed.

### 6.4. DLQ and Advisory Destinations

Do not forward **DLQ** like a business queue just because a wildcard matches all destinations. A DLQ belongs to an investigation/replay workflow with a clear owner; forwarding DLQ messages to another broker can obscure the root cause.

Advisory topics help the bridge receive consumer demand and necessary broker metadata, which does not mean every application user should have permission to read every advisory. When authentication/authorization is enabled, verify the **bridge principal**'s permissions according to the corresponding Classic configuration.

## 7. Java/JMS Lab: Send on A, Receive on B

This lab uses the **Classic JMS client** of the **`javax.jms`** generation and **OpenWire TCP**. The example API is JMS 1.1 compatible; with Spring Boot 3/Jakarta Messaging, use the version-matched Jakarta client and update imports consistently.

### 7.1. Lab Prerequisites

- Two independent Classic brokers running: A **127.0.0.1:61616**, B **127.0.0.1:61617**.
- A's network connector **a-to-b** is connected to B.
- Queue **LAB.NOB.JOBS** is used in the lab; no production data.
- Two separate KahaDB data directories and persistence enabled.
- If authentication is enabled, provide **MQ_USER/MQ_PASSWORD** with proper lab permissions. If the bridge uses a different user, grant forwarding permissions separately.
- Management console or JMX available to inspect queue metrics and bridge state.

### 7.2. Sender and Receiver Program

File **ClassicNetworkBridgeLab.java**:

~~~java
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

public final class ClassicNetworkBridgeLab {
    private static final String QUEUE = "LAB.NOB.JOBS";
    private static final String A = "tcp://127.0.0.1:61616";
    private static final String B = "tcp://127.0.0.1:61617";

    public static void main(String[] args) throws Exception {
        if (args.length == 2 && "send".equals(args[0])) {
            sendToA(args[1]);
        } else if (args.length == 1
                && "consume-b".equals(args[0])) {
            receiveFrom(B);
        } else if (args.length == 1
                && "consume-a".equals(args[0])) {
            receiveFrom(A);
        } else {
            System.out.println(
                "Usage: send <commandId> | consume-b | consume-a");
        }
    }

    private static void sendToA(String commandId)
            throws Exception {
        Connection conn = connect(A);
        try {
            Session session = conn.createSession(
                true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue(QUEUE);
                MessageProducer producer =
                    session.createProducer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    TextMessage message = session.createTextMessage(
                        "{\"type\":\"ReserveStock\","
                        + "\"orderId\":\"OD-1042\"}");
                    message.setStringProperty(
                        "commandId", commandId);

                    producer.send(message);
                    session.commit();

                    System.out.println(
                        "Committed on A, commandId=" + commandId
                        + ", JMSMessageID="
                        + message.getJMSMessageID());
                } catch (Exception error) {
                    session.rollback();
                    throw error;
                } finally {
                    producer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            conn.close();
        }
    }

    private static void receiveFrom(String brokerUrl)
            throws Exception {
        Connection conn = connect(brokerUrl);
        try {
            Session session = conn.createSession(
                true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue(QUEUE);
                MessageConsumer consumer =
                    session.createConsumer(queue);
                try {
                    conn.start();
                    Message received = consumer.receive(15000);

                    if (received == null) {
                        System.out.println(
                            "No message at " + brokerUrl);
                        return;
                    }

                    try {
                        if (!(received instanceof TextMessage)) {
                            throw new IllegalStateException(
                                "Expected TextMessage");
                        }
                        TextMessage msg = (TextMessage) received;
                        System.out.println(
                            "Received at " + brokerUrl
                            + ", commandId="
                            + msg.getStringProperty("commandId")
                            + ", JMSMessageID="
                            + msg.getJMSMessageID()
                            + ", redelivered="
                            + msg.getJMSRedelivered()
                            + ", body=" + msg.getText());

                        // LAB ONLY: do not call DB or business APIs.
                        session.commit();
                    } catch (Exception error) {
                        session.rollback();
                        throw error;
                    }
                } finally {
                    consumer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            conn.close();
        }
    }

    private static Connection connect(String url)
            throws JMSException {
        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(url);

        String user = System.getenv("MQ_USER");
        String pass = System.getenv("MQ_PASSWORD");

        if (user != null && !user.trim().isEmpty()) {
            return factory.createConnection(user, pass);
        }
        return factory.createConnection();
    }
}
~~~

**Notes:**

- The client needs the **org.apache.activemq:activemq-client** dependency matching the **javax.jms** generation and Classic version. Do not compile plain Java without the library.
- `sendToA` takes **commandId** as an argument. When retrying the same logical operation, you must **reuse `commandId`**, rather than generating a new ID for each send attempt.
- **SESSION_TRANSACTED** makes the JMS commit on A and B explicit in the example, but does not create cross-broker XA or guarantee once-only DB processing.
- When **receive(15000)** returns null, the consumer has no message to commit; the cause could be missing remote demand, an inactive bridge, or a different queue, not just producer failure.
- Printed output reflects only the lab, **and does not prove a business side effect succeeded**.

### 7.3. Lab A — Demand Appears Before Sending

Run in the sandbox:

~~~text
Terminal 1: java ClassicNetworkBridgeLab consume-b
Terminal 2: java ClassicNetworkBridgeLab send cmd-4001
~~~

Expected result: the consumer on B receives the message with **commandId=cmd-4001** even though the producer connected directly to A. Verify via bridge state and queue metrics on A/B; do not rely solely on application logs.

**Pass:** able to explain the role of remote consumer demand and the network consumer on A.

### 7.4. Lab B — Healthy Link, but B Has No Consumer Yet

1. Stop all consumers on A and B.
2. Ensure bridge A–B is connected.
3. Send **cmd-4002** to A.
4. Observe the message pending on A; wait long enough so as not to confuse with reconnect delay.
5. Start **consume-b**, observe demand appearing and the message arriving at B.
6. Verify B receives the right `commandId`, then commit the receive.

**Pass:** observes that **dynamicOnly=true** does not automatically forward the entire backlog when there is no remote demand.

### 7.5. Lab C — B Offline While Producer Continues Sending on A

1. Stop broker B, keep A running.
2. Send **cmd-4003** and **cmd-4004** to A with persistent send/commit.
3. Check that queue A still has pending messages and KahaDB A remains valid.
4. Start broker B, wait for the network bridge to reconnect.
5. Start **consume-b** the required number of times; verify both command IDs.
6. Measure backlog drain time and queue counts on A/B.

**Pass:** able to describe **A's store-and-forward** while the link is down; does not conclude B had a copy before the link recovered.

### 7.6. Lab D — Consumers on Both A and B

1. Start **consume-a** and **consume-b** at the same time.
2. Send 20 different commandIds to A.
3. Observe which consumer receives which message.
4. Test **decreaseNetworkConsumerPriority** in the broker lab, restarting/reloading per version.
5. Record results by `messageId`/`commandId` and timestamp.

**Pass:** recognizes that local/remote consumers are competing consumption paths and **there is no guarantee of an even 50/50 split or absolute local-first**.

## 8. Failure Windows That Cause Duplicate Sends or Duplicate Processing

### 8.1. Producer Unsure Whether A Committed

~~~text
t1: Producer sends commandId=cmd-4001 to broker A.
t2: A may have committed the persistent message.
t3: Producer–A network drops before the response arrives.
t4: Producer retries with the same commandId=cmd-4001.
t5: A may accept another message for the same logical operation.
~~~

Network of Brokers does not automatically recognize two **send attempts** as the same business operation merely because their bodies match. Use a stable **commandId/eventId** and an idempotent consumer mechanism. Do not rely on a provider-assigned **JMSMessageID** per new send attempt for deduplication.

### 8.2. Bridge Forwards, but Local ACK Is Unclear

~~~mermaid
sequenceDiagram
    participant A as Broker A
    participant N as Network Bridge
    participant B as Broker B
    A->>N: Dispatch cmd-4001
    N->>B: Forward message
    B-->>N: Forward result
    Note over A,N: Link drops before A finishes ACK
    A->>N: May re-dispatch upon recovery
    N->>B: May produce a second forwarded copy
~~~

The bridge has its own network dispatch/ACK handling, but **there is no shared business transaction between the two stores**. When a forward outcome is uncertain, the possibility of network redelivery must be accounted for. Observed behavior depends on Classic version, topology, prefetch, and bridge policy.

### 8.3. Consumer B Finishes DB Work Before JMS Commit

~~~text
t1: Consumer B receives cmd-4001.
t2: Database commits business side effect.
t3: Process crashes before JMS session commit.
t4: Broker B may redeliver cmd-4001.
t5: Consumer must detect that cmd-4001 was already processed.
~~~

This is **consumer redelivery**, which cannot be fixed by increasing `networkTTL` or changing the network connector direction.

### 8.4. Inbox and Business Idempotency

Illustrative deduplication table on PostgreSQL:

~~~sql
CREATE TABLE processed_commands (
    consumer_name TEXT NOT NULL,
    command_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, command_id)
);
~~~

Consumer receives `commandId` and executes:

~~~text
BEGIN DATABASE TRANSACTION
  INSERT processed_commands(consumer_name, command_id)
  ON CONFLICT DO NOTHING

  If insert succeeds:
      apply business update in the same transaction
  If commandId already exists:
      do not execute the side effect a second time
COMMIT DATABASE TRANSACTION

COMMIT JMS RECEIVE
~~~

The deduplication marker and business mutation in the same database must be in the **same transaction**; rolling back the business work must roll back the marker. If external APIs (payments/email) are involved, SQL transactions do not span the API, requiring a **downstream idempotency key** and reconciliation mechanism.

The **JMSMessageID** of a message crossing a bridge may be preserved or changed depending on provider/forwarding path; do not use it as the key for a payment attempt. A contract-level **commandId/paymentAttemptId** remains stable across retries and replays.

## 9. Multi-Hop Topologies and Loops

### 9.1. A → B → C

~~~mermaid
flowchart LR
    A["Broker A"] == "Bridge A-B" ==> B["Broker B"]
    B == "Bridge B-C" ==> C["Broker C"]
    C --> CC["Consumer C"]
~~~

For a message from A to reach consumer C through B, you need **networkTTL sufficient for the hop count**, every bridge connected, destination filters permitting it, and **remote demand propagated back to A**. If A only uses `networkTTL=1`, do not expect messages to travel a second hop as though TTL were infinite.

Increasing TTL does not create consumer demand or fix ACLs. When C does not receive:

- Does C have an actual consumer/subscription?
- Does B have a bridge to C?
- Did A receive demand via B?
- Is the destination included on A/B or excluded?
- Is TTL enough hops along the required route?
- Did the message expire by time?
- Did a local consumer on A/B consume the message first?

### 9.2. Full Mesh and Redundant Paths

~~~text
A ↔ B
↕   ↕
C ↔ ...  (multiple network paths)
~~~

Multiple connection paths between brokers do not automatically make the system safer. Duplicate network demand, message bouncing, or unintended routing during failover can occur. **networkTTL**, **conduitSubscriptions**, and **suppressDuplicateQueueSubscriptions** can mitigate applicable cases, but **do not replace idempotency**.

### 9.3. Duplex and Reverse Connectors

A network connector with **duplex=true** can allow a bridge to use one link for bidirectional information/demand. Simultaneously configuring A→B and B→A without checking semantics can create unnecessary bridges/demand.

**Proper approach:** start with the smallest topology, measure active bridges and message paths; only add duplex or symmetric links when clearly required, then test loop suppression and negative cases. Do not build a full mesh merely so one consumer on B can receive from queue A.

### 9.4. Selectors and Filtering

When remote consumers use **selectors**, the broker network can propagate selector-tagged demand per Classic mechanisms. However, mapping selectors, network consumers, priority, and subscription forwarding is where messages can easily end up on an unintended broker.

**You must test** with at least one matching message and one non-matching message, with/without local consumers, then measure queue counts on A/B. Do not just look at wildcard queue name matching and conclude selectors are enforced correctly at every hop.


## 10. Observing the Network Bridge and Proving Store-and-Forward

A single metric is easily misleading. **Bridge connected** only means there is an eligible network link; **QueueSize on A** only reflects queue A state at measurement time; **consumer log on B** does not yet prove the business side effect committed.

| Observation | Question to Answer | Signs to Investigate |
|---|---|---|
| **Broker A/B startup logs** | Did the connector connect/reconnect? | Authentication, TLS, DNS, and transport failures |
| **NetworkConnector / NetworkBridge MBeans** | Which bridge is active, which remote broker, is there traffic/demand? | Connector configured but no active bridge |
| **A QueueSize / EnqueueCount / DequeueCount** | Are messages accumulating on A, or dispatched/ACKed from A? | Backlog growing while B receives nothing |
| **B QueueSize / InFlightCount / EnqueueCount** | Did forwarded messages reach B, and did the consumer receive them? | Messages on B but not ACKed |
| **ConsumerCount on B** | Is there an actual consumer generating remote demand? | Queue exists without subscribers |
| **KahaDB usage on A/B** | Will growing outage backlog exceed disk limits? | Store growth, high I/O latency |
| **DLQ/expiry metrics** | Where are expired/quarantined messages? | Origin queue empty because messages expired or went to DLQ |
| **Business ID logs** | How many times has `commandId` appeared? | Duplicates from resend/bridge/consumer redelivery |
| **Effective destination filters** | Is the queue within the network connector scope? | Healthy link, but destination not forwarded |

Classic MBean names and structures depend on **brokerName, version, and JMX configuration**; inspect the right resource on each broker. Do not hardcode an MBean name from another environment and treat an empty query as bridge down.

### 10.1. Scenario: Bridge Connected but B Receives Nothing

Check in order:

1. **Does B have an active consumer on the actual queue?** Without a consumer, dynamic demand may not exist.
2. **Does the network bridge see remote demand?** Are advisory support or bridge credentials failing?
3. **Do the destination name and queue/topic type match?** `LAB.NOB.JOBS` differs from `LAB.NOB.JOB`.
4. **Does `dynamicallyIncludedDestinations` allow this destination?**
5. **Is `networkTTL` sufficient when multiple brokers exist?**
6. **Did a local consumer on A consume first**, or did the message expire or get moved administratively?
7. **Does the bridge have routing/authorization errors** on B?

Do not blindly increase `networkTTL` or enable `duplex` when the real cause is simply that consumer B has not connected.

### 10.2. Scenario: A Backlog Drops, but B Consumer Remains Silent

Messages may be **pending on B**, **in-flight on B**, taken by **another consumer**, or moved to **DLQ**. Check B's `QueueSize`/`InFlightCount`/`DequeueCount`, network traffic, subscriptions, and ACLs. Some queue metrics are snapshots rather than exact simultaneous views across two brokers.

### 10.3. Scenario: Same Command Processed Multiple Times After Reconnect

Do not count only **JMSMessageID**. Use **commandId** logs across producer, broker network, and consumer; classify:

- Producer resent due to uncertain commit on A.
- Bridge forwarded, but local ACK outcome was unclear.
- Consumer B rolled back/crashed after DB commit.
- Message was manually replayed from DLQ or an outbox source.

Each cause has different retry mechanics, but **the same business idempotency key** can protect business side effects at the consumer.

### 10.4. Avoid Inspecting Queues with an AUTO_ACKNOWLEDGE Consumer

A consumer opened solely to read messages to "check if it's in the queue" can **ACK and remove the message**. For non-destructive inspection, prefer **QueueBrowser**, management browse, or tools with a read-only contract; do not send a new message and let a test consumer accidentally affect production queues.

## 11. Security and Limiting the Bridge Blast Radius

`NetworkConnector` creates a broker-to-broker path capable of reading and forwarding messages across systems. This is an authorization surface, not an "internal so implicitly trusted" socket.

### 11.1. Minimum Permission Matrix

| Path | Rule |
|---|---|
| Application Producer → Broker A | Approved source clients only, appropriate JMS credentials |
| Broker A → Broker B | Private broker endpoints only, TLS/mTLS if required, narrowly scoped bridge user |
| Application Consumer → Broker B | Valid consumer sources and queue consume permissions only |
| Application → web console/JMX | **DENY**, except authorized administrative workloads |
| Bridge → queue/DLQ outside integration contract | Exclude via destination filters and ACLs |
| Internet → OpenWire/JMX/console | **DENY** unless a dedicated, vetted gateway design exists |

Simply opening OpenWire between A and B is not enough if the broker principal has permission to read all queues. Use **allowlist `dynamicallyIncludedDestinations`**, **`excludedDestinations`**, Classic security policies, and proper authentication mechanisms.

### 11.2. Advisory Permissions

The bridge receives consumer demand information from the remote broker. When brokers enforce strict authorization, ensure the bridge user has the required permissions to receive/create network subscription metadata and forward queues. Otherwise, the network connector may be TCP-connected yet fail to forward properly.

**Do not grant admin wildcard as a temporary fix and leave it in production.** Create a dedicated principal, inspect authorization logs, and test solely with queue `LAB.NOB.JOBS` in a sandbox.

### 11.3. Avoid Misconnecting Environments

Do not connect **development → production** with a wildcard network connector just because both brokers speak OpenWire. Demand-forwarded messages could contain sensitive data or trigger real side effects. Each environment's broker name, credentials, TLS truststore, destination namespace, and network policies must remain independent.

**`networkTTL`** limits hop count, **not** security boundaries. A message can still be forwarded to an unauthorized broker if topology and access control are misconfigured.

## 12. Store-and-Forward Has Resource Limits

When B is offline, A can continue accepting persistent messages. However, the backlog cannot grow indefinitely: **KahaDB disk**, store usage policies, I/O, message expiration, and producer flow control eventually determine whether the system can continue accepting writes.

### 12.1. Backlog Estimation

Suppose A receives **600 messages/second**, consumer B is down for **20 minutes**, and each message averages **4 KiB payload**:

~~~text
Backlog ≈ 600 msg/s × 1,200 s = 720,000 messages

Raw payload ≈ 720,000 × 4 KiB
            ≈ 2.75 GiB
~~~

This is **payload only**, excluding message headers, journal overhead, indexes, KahaDB file reuse, DLQ, transaction state, and other queues. In practice, **substantial disk headroom** and disk growth monitoring are required. If backlog grows across multiple brokers, size each KahaDB separately because there is no shared storage pool.

If after the outage consumer B processes a net **900 messages/second** while producer A continues sending **600 messages/second**, the ideal backlog drain rate is:

~~~text
Net drain ≈ 900 - 600 = 300 messages/second

Ideal drain time ≈ 720,000 / 300
                 = 2,400 seconds ≈ 40 minutes
~~~

Actual results may take longer due to network bridge overhead, ACK batches, disk I/O, redelivery, prefetch, retries, and consumer business latency. **Do not treat this formula as a guaranteed SLO** without benchmarking.

### 12.2. Network Throughput and Store I/O

During recovery, broker A simultaneously ingests new messages and forwards backlog; B simultaneously receives forwarded messages and dispatches/ACKs for consumers. Monitor:

- **Enqueue/dequeue rate** on A and B.
- **Broker-to-broker throughput**, reconnect/retry rate.
- **StoreUsage and free disk** on both A/B.
- **Oldest message age** and message expiration.
- **KahaDB write/flush latency**, JVM GC, and client prefetch.
- **Consumer business throughput** and DLQ rate.

Increasing network prefetch excessively can boost throughput but raises in-flight message counts and complicates failure inspection. Setting prefetch too low can leave the link idle waiting for dispatch round-trips. Choose based on measurements, not one fixed value across all queues.

### 12.3. When Disk Approaches Capacity

**Do not manually delete KahaDB files** to free space. Controlled mitigations include throttling producers, expanding disk capacity, restoring consumers/bridges, handling expired messages per policy, or executing an approved load-shedding plan.

If A suffers storage loss before forwarding messages, B **is not an HA replica** to recover them. You need backups/replication/an independent outbox source designed for acceptable data-loss requirements.

## 13. Link Outage and Misrouting Runbook

### 13.1. When A–B Disconnects

1. **Confirm bridge down** via broker logs and `NetworkBridge`/`NetworkConnector` state.
2. **Check whether producer send/commit to A** still works; confirm persistent backlog is accumulating on A.
3. **Measure disk/KahaDB headroom and oldest pending age** before the outage drags on.
4. **Check transport/TLS/auth/DNS/firewall** and any recent connector config changes.
5. **Do not purge queue A**, and do not manually move the entire backlog without reconciliation.
6. Restore connectivity and **confirm remote consumer B demand exists**.
7. Observe **network forwarding, queue A draining, B receiving/ACKing**, and compare `commandId`s.
8. Account for expired, DLQ, or uncertain-outcome messages; run separate reconciliation.

### 13.2. When Messages Stay on A Despite B Being Healthy

Check in sequence: **consumer B?** → **queue name/routing?** → **bridge A–B active?** → **advisory/remote demand?** → **dynamicOnly and includes?** → **networkTTL?** → **local consumer A?** → **expiry/DLQ?**

A TCP probe to B's port only proves the port is reachable, **not demand forwarding**. When verifying, use a real JMS consumer and a test message with a unique `commandId`.

### 13.3. When Observing a Forwarding Loop or Duplicates

1. Diagram all **networkConnectors**, duplex modes, and link counts between every broker pair.
2. Inspect **networkTTL**, `conduitSubscriptions`, queue subscription suppression, and destination filters.
3. Check for **producer resends**, message rollbacks, network ACK ambiguity, and consumer B redelivery.
4. Compare **commandId**, not just `JMSMessageID`.
5. If TTL/topology changes are needed, roll out first with a destination allowlist and canary.
6. Keep consumer idempotency intact throughout remediation.

Do not enable a full mesh to fix a single link failure without explicit routing requirements.

## 14. Advanced Labs with Pass Criteria

### Lab E — Restart A Before Forwarding

1. Shut down B; send several persistent messages to A and commit.
2. Restart A alone with the same KahaDB data directory.
3. Verify pending messages on A remain.
4. Start B, create consumer demand, then consume/commit.
5. Reconcile all `commandId`s.

**Pass:** demonstrates recovery via **persistence on A**, without confusing it with replication to B.

### Lab F — Three Brokers A → B → C

1. Stand up three lab Classic brokers, each with its own network listener and KahaDB.
2. Configure A → B and B → C, with the consumer only on C.
3. Test one-hop `networkTTL`; observe forwarding limits.
4. Raise TTL appropriately, verify demand propagation/filters, and trace the message path.
5. Simulate losing link B–C and observe where backlog accumulates.

**Pass:** distinguishes **hop limit** from `JMSExpiration`; recognizes high TTL does not replace demand.

### Lab G — Topic Subscribers

1. Allow test topic **LAB.NOB.EVENTS** in the network bridge destination filter in the sandbox.
2. Create two non-durable subscribers on B, send an event from A.
3. Observe forwarding and local fan-out.
4. Stop both subscribers on B and send another event.
5. Compare with a separately verified durable subscription config if needed.

**Pass:** explains **valid fan-out**, `conduitSubscriptions`, and non-durable subscriber limits when offline.

### Lab H — Duplicates on Producer Retry and Consumer Crash

1. Send two new messages with the same **commandId** from producer to A.
2. Let consumer B receive both if routed.
3. Use a unique inbox `(consumer_name, command_id)` and update the DB only inside a single transaction.
4. Repeat when the consumer crashes after DB commit and before JMS commit.
5. Record the number of message deliveries versus actual business updates.

**Pass:** multiple deliveries yield **one business side effect**; does not deduplicate by provider message ID.

### Lab I — Bridge Security Boundaries

1. Enable authentication on A/B in the lab environment.
2. Grant the bridge principal required permissions on the queue and advisories, without admin wildcard.
3. Intentionally block network A→B; inspect disconnect/reconnect logs.
4. Try a destination outside the allowlist, confirm it is not forwarded.
5. Restore permissions, observe demand-driven backlog flowing again.

**Pass:** defines source, target, credentials, and permitted destinations.

### Lab J — Capacity Testing While B Is Offline

1. Use a rate-limited producer sending persistent messages to A.
2. Shut down B during a controlled sandbox window.
3. Measure backlog age, KahaDB disk growth, and time-to-full.
4. Restore B and measure the net drain rate.
5. Propose producer/consumer capacity limits based on measurements.

**Pass:** produces a capacity plan; does not assume store-and-forward has infinite capacity.

## 15. Pre-Deployment Checklist for Network of Brokers

- [ ] Confirmed the goal is **demand forwarding/load distribution**, not broker HA replication.
- [ ] Each broker has its **own `brokerName`, `transportConnector`, and KahaDB directory**.
- [ ] Diagrammed `networkConnector`, direction, duplex, and message paths.
- [ ] `static:(...)` URI targets the right remote Classic endpoint with appropriate TLS/auth/firewall.
- [ ] **`dynamicOnly`** chosen intentionally; tested both with and without consumer demand.
- [ ] **`dynamicallyIncludedDestinations`/`excludedDestinations`** restrict strictly to the integration contract.
- [ ] **`networkTTL`** covers required hops without being overly broad; distinguished from JMS message TTL.
- [ ] Reviewed the impact of **`conduitSubscriptions`** and suppression in multi-link topologies.
- [ ] Not relying on local consumer priority to simulate active/passive HA.
- [ ] Separate policies for queues, topics, durable subscribers, and temporary reply destinations.
- [ ] Messages needing to survive restarts use **PERSISTENT**, committed transactions, and protected broker stores.
- [ ] Capacity plan exists for **KahaDB/disk, backlog age, expiry, and drain throughput** during link outages.
- [ ] Producer retries preserve a stable **commandId/eventId**; consumers implement inbox/business idempotency.
- [ ] Tested link loss, broker restarts, offline consumers, local+remote consumers, network hops, and ACK ambiguity.
- [ ] Monitoring covers network bridge state, A/B queue metrics, DLQ/expiry, and business outcomes.
- [ ] Bridge credentials/permissions follow least privilege; console/JMX not open to every application user.
- [ ] Not copying Classic `networkConnector` into Artemis; multi-broker mechanism chosen per actual product.

**Conclusion:** **ActiveMQ Classic Network of Brokers** uses **network bridges** and **remote consumer demand** information to transfer messages between brokers. When link A–B is interrupted, a **persistent message committed on A** can be **stored** in KahaDB A and then **forwarded** when the link and consumer demand recover. However, it **does not automatically create a shared queue, broker replication/HA, or exactly-once business effects**. Reliable operation requires restricting destinations and network hops, securing the bridge, monitoring backlog/disk during link loss, and enforcing stable business IDs with idempotent consumers at the processing tier.
