# Distinguishing HA, Load Balancing, Network of Brokers, and Cluster

> **Chapter:** High Availability  
> **Scope:** Apache ActiveMQ **Classic** and **Artemis**. This lesson distinguishes four concepts often lumped together as "running multiple brokers": **high availability (HA)**, **load balancing**, Classic's **network of brokers**, and Artemis's **cluster**. The focus is *where messages live, what happens when a node dies, and how clients reconnect*, without repeating introductory queue/topic or JMS producer/consumer basics.

An architecture with two brokers, two machines, and a `failover:(...)` URL can still **lose the ability to read messages** when one broker dies. Reason: a client being able to switch its TCP connection to the second broker **does not mean** the second broker holds the messages accepted by the first broker. Similarly, an Artemis cluster that knows its peer nodes and can distribute load **does not automatically become a system with standby replicas for every queue**.

To design correctly, separate **three questions**:

1. **Connectivity:** When the current broker is lost, can the client find another endpoint?
2. **Data:** Can the new endpoint recover **unfinished message/queue/transaction state** from the old endpoint?
3. **Load distribution:** When all nodes are healthy, by what rules are producers/consumers and messages divided across nodes?

An HA solution must answer at least the first two questions for the **committed failure model**. Load balancing primarily answers the third. Networks/clusters create inter-broker links to move or distribute messages; **they do not inherently answer the data question when a node is lost**.

## 1. A Short Distinction Table Sufficient for Decisions

| Concept | Direct Goal | Typical Mechanism | Auto-Replicates Messages for Takeover? | Common Misconception |
|---|---|---|---|---|
| **High availability (HA)** | Service continues operating when a broker/host fails; protects state per HA mechanism. | Primary–backup with shared store, replication, fencing/quorum, and failover client. | **Protects state per designed model**, though sync/recovery and failure modes must be verified. | Having two TCP endpoints equals HA. |
| **Load balancing** | Distribute traffic/work among running resources. | Competing consumers, client connection distribution, broker-to-broker forwarding. | **No**, without a separate state-persistence mechanism. | Round-robin sending equals durable replication. |
| **Classic network of brokers** | Connect Classic brokers and **forward messages based on subscription demand** via network connectors. | Network bridge, subscription advertisement, forwarding, `networkTTL`. | **Not HA replication of a KahaDB store.** | A message entering broker A is guaranteed to exist on B. |
| **Artemis cluster** | Let brokers exchange topology/queue bindings and distribute messages across nodes. | `cluster-connection`, routing/forwarding, `message-load-balancing`, client topology discovery. | **Not by default**; requires separate HA primary–backup configuration. | Adding `cluster-connection` alone creates a backup. |

**Architectural takeaway:** You may need **both HA and load balancing**. For example: two active Artemis primaries sharing load, each primary having **its own backup**; cluster connections link the primaries to route messages on demand. With only two primaries and no backup/shared store, the system has scaled throughput without protecting the local state of a lost node.

### 1.1. The Word "Failover" Has Two Meanings to Separate

- **Client failover/reconnect:** The JMS client switches endpoints or reconnects. This solves the **connection** path; it may still require recreating sessions/consumers or handling `UNKNOWN` transaction outcomes depending on the provider.
- **Broker HA failover:** A backup is permitted to **activate** in place of the primary and serve protected state. This transfers **data ownership and serving authority**, potentially requiring locks/shared storage, replication, and quorum to prevent two primaries from writing simultaneously.

Having `failover` in a client URL **does not create the second mechanism**.

## 2. Two Topologies That Look Similar Yet Fail Very Differently

### 2.1. Two Active Brokers Only Sharing Load

```mermaid
flowchart LR
    P["Producers"] --> LB{"Select endpoint<br/>A or B"}
    LB --> A["Broker A ACTIVE<br/>Store A"]
    LB --> B["Broker B ACTIVE<br/>Store B"]
    A --> CA["Consumers A"]
    B --> CB["Consumers B"]
    A <-.->|"Bridge/cluster routing<br/>if configured"| B
```

If broker A dies while M1 remains unforwarded in **Store A**, a new consumer connecting to B **cannot automatically read M1**. B continues serving its own traffic; **part of the system remaining alive** does not mean all messages remain accessible. To know where M1 is, track **which node enqueued it, whether bridge forwarding/ACK occurred, and whether a valid backup exists for node A**.

### 2.2. One Primary with a Backup to Take Over

```mermaid
flowchart LR
    P["Producer / consumer"] --> X["Primary A<br/>ACTIVE"]
    X --> S[("Shared store<br/>or replicated state")]
    S -.-> Y["Backup A<br/>PASSIVE"]
    X -.->|"Primary fails + valid takeover conditions"| Y
    P -.->|"Reconnect / failover"| Y
```

A backup is normally **not** a competing consumer alongside the primary during normal operation. Its job is to restore serving authority over data **protected by the HA mechanism**, not to process half the messages for higher throughput. A primary/backup pair prioritizes continuity/durability and **does not double active queue-processing capacity** while the backup stays standby.

### 2.3. Two HA Pairs, Clustered Between Primaries

```mermaid
flowchart LR
    C["Clients<br/>topology/failover aware"] --> A["Primary A<br/>ACTIVE"]
    C --> B["Primary B<br/>ACTIVE"]
    A <-.->|"Cluster connection<br/>message distribution"| B
    A --> BA["Backup A<br/>PASSIVE"]
    B --> BB["Backup B<br/>PASSIVE"]
    BA -.->|"Takeover A when valid"| A
    BB -.->|"Takeover B when valid"| B
```

This is a **conceptual model**, not a full cabling/replication diagram. Each backup must have its **own HA mechanism** paired with its respective primary and suitable fencing/quorum conditions. The cluster connection between primaries does not replace the HA state-sync path.

## 3. Analyze the Failure Model Before Claiming "HA"

A "zero message loss" system must define *zero loss under which circumstances*. Different incidents produce different consequences:

| Incident | Does Client Reconnect Help? | Is State HA Needed? | What Must Be Checked |
|---|---|---|---|
| Producer drops TCP while broker stays up | Possibly. | Not necessarily. | `send/commit` may have completed with lost response; idempotency. |
| Broker JVM crash, local disk intact | Can connect to another node. | Yes, if another node must read dead node's pending **immediately**. | Backup synced store / holds shared lock, activation time. |
| Host loses power, local disk unreachable | Reconnect solves transport only. | Need off-host data protection, not just local KahaDB. | Shared-store availability or replication and fencing. |
| Entire volume/storage lost | No. | Single replica HA in same failure domain may not suffice. | Replicas in separate failure domains, backups, disaster recovery. |
| Network partition between brokers | Client may pick the wrong node. | **Quorum/fencing is critical.** | Prevent split-brain: never let two primaries write the same logical store. |
| Consumer business/poison message error | Not solved by switching brokers. | Not primarily an HA issue. | Rollback, redelivery delay, DLQ, idempotency. |
| One node overloaded, another idle | May relieve load if topology/routing fits. | HA is insufficient. | Connection/message balancing, prefetch, queue bindings, and consumer demand. |

**RTO** is the recovery time objective for resuming service; **RPO** is the tolerated data loss upon recovery. Adding a backup does not imply `RPO=0` or `RTO=0` by default: whether replication has caught up, how sessions/transactions behave, whether topology is rediscovered, and whether election delays exist must all be verified.

### 3.1. The Data Window When a Client Has Sent Yet Received No Response

```text
T0  Producer sends M1 (PERSISTENT)
T1  Broker receives/writes M1
T2  Broker fails or response path drops
T3  Client sees JMSException / failover / transaction rolled back
T4  Client retries M1 with same businessRequestId
```

At T2, **you cannot infer from an exception that M1 is absent from the broker/backup**. A retry can create an additional JMS message with the same business request. In both Classic and Artemis, HA does not replace **business idempotency**, and broker replication does not automatically guarantee database/HTTP side effects happen once.

## 4. Load Balancing: Three Distinct Layers

| Balancing Layer | What Is Distributed? | Example | Limitation |
|---|---|---|---|
| **Client connection** | Which broker new producers/consumers connect to. | L4 load balancer, connector/URL list with node selection. | Does not move pending messages from store A to B. |
| **Consumers on same queue** | Queue deliveries split across competing consumers. | Three JMS consumers on `orders.in`. | Does not copy each message to all three; completion order can vary. |
| **Broker-to-broker message forwarding** | Messages/requests moved between nodes by demand or policy. | Classic network bridge; Artemis cluster `ON_DEMAND`. | Moves only routed/forwarded messages; not a full-store backup. |

Adding more brokers may not raise throughput if the downstream database caps connections at 20, consumer CPU is saturated, brokers lack consumer demand on the right queues, or pending messages are "pinned" on one node. Every load-balancing plan must account for **queue placement**, **consumer placement**, **routing policy**, and **end-of-chain capacity**.

### 4.1. Load Balancing Does Not Guarantee Fair Ordering

When multiple consumers/primaries work concurrently, **completion order** can differ from send order. If business logic requires all events for an `accountId` to be processed sequentially, consider message grouping/keyed partitioning or business-level version checks. Do not assume two brokers in the same cluster preserve **global total ordering** across all messages.

## 5. ActiveMQ Classic: What Does `network of brokers` Actually Do?

Classic uses **network connectors** to establish broker-to-broker bridges. Bridges advertise subscription demand and can **forward messages** from a broker holding messages to a broker with demand per configuration. This is a way to extend distribution reach, especially useful when producers and consumers connect to different brokers.

```mermaid
sequenceDiagram
    participant P as Producer on broker A
    participant A as Classic A + KahaDB A
    participant N as Network bridge A→B
    participant B as Classic B + KahaDB B
    participant C as Consumer on broker B
    C->>B: Subscribe queue orders.work
    B-->>N: Demand advertisement
    N-->>A: Demand at broker B
    P->>A: Send M1
    A->>N: Forward M1 per demand/policy
    N->>B: Transfer M1
    B->>C: Deliver M1
    C-->>B: Ack/commit
    Note over A,B: Not the same store<br/>and does not create a full replica of A
```

**What a network bridge can do:** route messages across brokers with matching subscriptions, eliminate the requirement that producers and consumers connect to the same broker, and support certain network distribution policies. **What it does not automatically do:** mirror every queue, message, and transaction from A to B so B can act as an instant takeover backup when A dies.

### 5.1. Two Classic Brokers with Independent Stores

Suppose there are two Classic instances:

| Node | Broker Name | OpenWire Endpoint | KahaDB |
|---|---|---|---|
| A | `classic-a` | `tcp://broker-a:61616` | `/srv/classic-a/kahadb` |
| B | `classic-b` | `tcp://broker-b:61616` | `/srv/classic-b/kahadb` |

Each node has its **own data directory**. In a multi-broker Classic environment with network bridges, brokers should have **unique `brokerName` values** to distinguish topology and avoid false loop detection. Never copy A's entire `activemq.xml` to launch B with the same store directory across two machines.

In **A's `activemq.xml`**, illustrative child fragments inside the existing `<broker>`:

```xml
<!-- Broker A: part of <broker> only, not a complete file -->
<networkConnectors>
    <networkConnector
        name="A-to-B"
        uri="static:(tcp://broker-b:61616)"
        networkTTL="2"
        conduitSubscriptions="true"/>
</networkConnectors>
```

If **bidirectional** bridging is needed, configure a separate connector in **B's `activemq.xml`**:

```xml
<!-- Broker B -->
<networkConnectors>
    <networkConnector
        name="B-to-A"
        uri="static:(tcp://broker-a:61616)"
        networkTTL="2"
        conduitSubscriptions="true"/>
</networkConnectors>
```

**Reading the attributes accurately:**

- `uri="static:(...)"` uses **static discovery** to the specified broker. Lab DNS names/ports must resolve and be reachable from the broker host.
- `networkTTL` limits the hop count across network bridges so messages/consumer demand do not propagate through too many brokers; it does **not** mean message TTL/`JMSExpiration`.
- `conduitSubscriptions` coalesces equivalent subscription demand so the bridge avoids duplicating subscription paths unnecessarily; evaluate separately when using durable topics/selectors or custom distribution.
- Each node still **stores messages via its own persistence adapter**; the bridge has no "replicate complete KahaDB store" configuration in these snippets.

These are **illustrative configuration snippets**: in practice you must verify transport connectors, broker names, inter-broker authentication/TLS, destination rules, queue inclusion/exclusion, network duplex mode, topology loops, and release compatibility. If `<networkConnectors>` already exists, merge into the existing block rather than adding a duplicate block of unclear precedence.

### 5.2. Subscription-Driven Nature, Not Uniform Replication of All Messages

**A critical scenario:**

```text
T0  A and B online, Network of Brokers operational.
T1  Producer sends persistent M1 to queue Q on A.
T2  No matching demand on B, or bridge has not forwarded M1 yet.
T3  KahaDB A holds unconsumed M1.
T4  Broker A / host A dies; B stays active.
T5  Consumer reconnects to B.
```

At T5, B can serve messages **that already reached B**, yet **you cannot assume B has M1**. M1 remains inside unreachable store A (unless a separate HA mechanism protects store A). When A recovers, M1 may be processed/forwarded depending on conditions and policy; while A is down, work tied to M1 may be unavailable.

If the message **had already been forwarded by the network bridge and received by broker B** before A died, that is a different case: inspect bridge acks/transactions, source, and destination to determine where the message sits and whether duplicates exist. Never use normal-time message counts in queue B to claim "the network holds a durable replica of every message on A".

### 5.3. `networkTTL` Is Not a Replica Count

Setting `networkTTL="2"` does not create two copies; it sets a hop limit across the network. Nor does it mean the number of brokers each message must traverse or delivery attempts. A demand-driven network bridge may forward zero messages if no matching subscription exists, even with a high TTL.

With multiple brokers wired in a loop, check message path/duplicate suppression, selectors, conduit subscriptions, and topology cycles. **Increasing TTL to "get more HA" is the wrong direction**: it widens routing scope and complexity without backing up KahaDB.

## 6. Classic Client `failover:(...)`: Switching Connections Does Not Replicate Data

ActiveMQ Classic JMS clients provide a **failover transport URI**, for example:

```text
failover:(tcp://broker-a:61616,tcp://broker-b:61616)?randomize=false&initialReconnectDelay=1000
```

The client can reconnect to another endpoint in the list when the current transport drops. For two **independent** brokers (connected only by a network bridge), this URL provides an **alternate connection path**, without turning broker B into the owner of all of broker A's state.

| System Type Listed in URI | After A Dies, Client Connects to B | Pending M1 on A |
|---|---|---|
| Two standalone Classic brokers | Can reconnect. | Stays on A; does not automatically appear on B. |
| Two Classic brokers joined via `network of brokers` | Can reconnect. | Present on B only if validly forwarded earlier; network is not an HA store. |
| Classic master–slave/primary–backup using **appropriate shared store/HA mechanism** | Client can reconnect to activated node. | Backup can serve protected state of the same logical broker, depending on failover and store durability. |

### 6.1. Portable Java Example with Classic `javax.jms`

In Classic 5.x branches using the JMS 1.1-style `javax.jms` API, do not assume `Connection` implements `AutoCloseable`. The example below uses `try/finally` to close JMS objects cleanly without relying on Jakarta `JMSContext`'s `try-with-resources`.

```java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class ClassicFailoverProducer {
    private ClassicFailoverProducer() {}

    public static void main(String[] args) throws JMSException {
        String uri =
            "failover:(tcp://broker-a:61616,tcp://broker-b:61616)"
                + "?randomize=false&initialReconnectDelay=1000";
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(uri);
        Connection connection = factory.createConnection();
        Session session = null;
        MessageProducer producer = null;
        try {
            session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            Queue destination = session.createQueue("orders.work");
            producer = session.createProducer(destination);
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);

            TextMessage message =
                    session.createTextMessage("ORDER|A-101");
            message.setStringProperty("businessId", "A-101");
            producer.send(message);
            session.commit();
            System.out.println("JMS_TX_COMMITTED id="
                    + message.getJMSMessageID());
        } catch (JMSException failure) {
            System.err.println("JMS_TX_RESULT_UNKNOWN_OR_FAILED: "
                    + failure.getMessage());
            // When commit loses response, do not assert broker did not commit.
            throw failure;
        } finally {
            if (producer != null) {
                try { producer.close(); } catch (JMSException ignore) {}
            }
            if (session != null) {
                try { session.close(); } catch (JMSException ignore) {}
            }
            connection.close();
        }
    }
}
```

To run the example, use Maven `org.apache.activemq:activemq-client:5.18.4` as an illustrative version and replace hostnames for your lab. **Do not use `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory` with a Classic failover URI.** When a commit fails during failover, the outcome may be **UNKNOWN** or the transaction rolled back depending on timing/provider; the client must never assume each request ran exactly once.

**Practical takeaway:** a failover URI should point to **endpoints sharing the same data contract** if the client expects to continue processing the same logical queue. If B is merely an independent broker with a same-named queue, failover transport does not verify that B owns A's backlog.

## 7. Classic HA: Backup Must Access the Same State, Not Just Share a URI

A well-known Classic HA model is **shared file system master/slave**: two broker processes are configured to use the **same persistent store on a shared filesystem**, with locking so only one active broker writes to the store at a time. The standby node waits to acquire the lock; once the primary genuinely no longer holds write ownership, the backup can open the store and resume serving.

```mermaid
flowchart LR
    C["JMS clients<br/>failover URI"] --> P["Classic A<br/>ACTIVE, holds store lock"]
    C -.->|"Upon valid takeover"| S["Classic B<br/>STANDBY"]
    P --> L[("Shared KahaDB store<br/>journal + index + lock")]
    S -.->|"Opens store only after permission"| L
```

**This is not a network of brokers**: the goal is transferring ownership of the **same logical store**, not forwarding messages on demand between two independent stores. Some Classic deployments also use shared JDBC persistence/locking to achieve similar behavior; evaluate storage/database locks and broker versions accordingly.

### 7.1. Minimum Prerequisites

- Both instances point to the **exact same KahaDB directory** on a supported shared filesystem, not two identical path strings pointing to separate local disks.
- Storage and filesystem must support **proper file locking**; during a network partition, two JVMs must never both believe they are the active writer.
- Only one active node serves connections/writes to the store at a time; standby must wait for the lock and never be "switched to active" by custom scripts bypassing fencing.
- Clients are configured with both reachable endpoints post-takeover and a retry/reconnect policy matching takeover duration.
- The shared store itself is a **single point of failure** unless protected at the storage layer; shared-volume corruption can break both primary and backup.

Configuration snippet **illustrating one storage attribute**, insufficient for safe HA deployment:

```xml
<!-- On both Classic instances, if shared-store HA is properly designed -->
<persistenceAdapter>
    <kahaDB directory="/shared/classic-orders/kahadb"/>
</persistenceAdapter>
```

`<persistenceAdapter>` goes inside `<broker>` of the actual `activemq.xml`, and only one persistence adapter is used. **Do not copy this snippet onto two machines and start both simultaneously without verifying locking/fencing.** Storage HA, cluster credentials, mount permissions, data recovery, broker names/client endpoints, and failover procedures must be fully designed.

### 7.2. Why One Shared Store Differs from Two KahaDB Stores

| Model | Where Is M1 Before Failure? | How Does B Read M1 After A Crashes? |
|---|---|---|
| **Network of brokers**, separate A/B stores | M1 may only be on A. | Only if bridged to B before the crash; no full replica exists. |
| **Shared-store HA** | M1 is in the shared store persisted per policy. | B validly acquires permission to open **that same store** and recovers messages. |
| **Replication HA** (conceptual model) | Primary and backup have synced state per replication protocol. | Backup activates replicated data per quorum/consistency rules. |

When a shared-store primary has uncommitted transactions or a producer/consumer awaiting a response at crash time, you must still handle `JMSException`, rollback/unknown outcomes, and redelivery. The backup reading the queue **does not mean every business side effect is already exactly-once**.

## 8. Artemis Cluster: `cluster-connection` Is a Distribution Mesh, Not a Backup

Artemis has its own **cluster** concept: brokers exchange topology/bindings information to forward messages between suitable nodes. `cluster-connection` governs relationships and routing, yet **each active broker still owns its own journal/message state** unless HA replication/shared-store is configured separately.

### 8.1. Two-Active-Node Cluster with `ON_DEMAND`

Suppose:

| Node | Broker ID | Connector | Queue |
|---|---|---|---|
| Artemis A | Broker A's own ID | `tcp://node-a:61616` | `orders.work`, ANYCAST |
| Artemis B | Broker B's own ID | `tcp://node-b:61616` | `orders.work`, ANYCAST |

The queue can exist on both nodes, yet those are **two distinct queue bindings and two separate stores**, not an auto-synced journal table. Through the cluster, Artemis can forward messages between queues per balancing and demand configuration.

Fragments **on broker A**, inserted into existing `<connectors>` and `<cluster-connections>` in `broker.xml`:

```xml
<!-- Fragment inside <connectors> -->
<connector name="node-a">tcp://node-a:61616</connector>
<connector name="node-b">tcp://node-b:61616</connector>
```

```xml
<!-- Fragment inside <cluster-connections> -->
<cluster-connection name="orders-cluster">
    <address>orders.</address>
    <connector-ref>node-a</connector-ref>
    <retry-interval>500</retry-interval>
    <message-load-balancing>ON_DEMAND</message-load-balancing>
    <max-hops>1</max-hops>
    <static-connectors>
        <connector-ref>node-b</connector-ref>
    </static-connectors>
</cluster-connection>
```

On broker B, switch local `<connector-ref>` to `node-b` and static remote to `node-a`, while configuring reachable connectors/acceptors. `orders.` is the **address prefix** considered by the cluster connection, not the cluster's queue name; address `orders.work` falls under this prefix.

An **`<addresses>` fragment** can appear on each broker:

```xml
<address name="orders.work">
    <anycast>
        <queue name="orders.work" durable="true"/>
    </anycast>
</address>
```

**This is a topology sketch, not two complete `broker.xml` files.** Add acceptors, cluster credentials/authorization, discovery/static connectors, and version-appropriate address-settings; verify distinct node IDs, network reachability, and cluster formation in console/logs before use. Do not duplicate existing XML blocks.

### 8.2. How Does `message-load-balancing` Control Forwarding?

| Common Value | General Meaning | Consequence for Messages |
|---|---|---|
| **`ON_DEMAND`** | Forwards to another node when matching **remote consumer demand** exists per topology. | Avoids pushing messages to nodes without matching demand in typical scenarios. |
| **`STRICT`** | Distributes across cluster bindings under stricter balancing rules, potentially forwarding even if the target node lacks a direct matching consumer. | Can build up backlog on remote nodes; measure queue placement and consumer readiness. |
| **`OFF`** | Does not perform normal message distribution across the cluster connection in the ways above. | Do not expect remote consumers to be served automatically merely because nodes know topology. |

Choose the policy based on consumer demand, capacity, and where messages belong; verify exact behavior on your Artemis release. **No value means "replicate 1 copy to every node for HA".** In fact, `STRICT` can **scatter** pending messages across multiple stores; when a node dies, messages remaining on that node are still impacted without an HA pair.

### 8.3. Difference Between Forwarding and Redistribution

Artemis has **redistribution** policies to move waiting messages from a queue on one node—when it no longer has suitable consumers—to another node with demand (involving `redistribution-delay` in `address-setting` and specific conditions).

This is still **conditional message movement**, not maintaining a permanent synced backup replica. Redistributing pending messages off node A **can help balance load** when consumers only remain on B, yet cannot rescue messages still sitting on A after a failure renders A and its local store unreachable.

### 8.4. Client Topology Awareness Alone Is Not Enough to Protect the Journal

Artemis clients can learn cluster topology and connect to another node when the current node becomes unavailable, depending on connection factory/HA/reconnect settings. That improves client availability, **without magically making queues left on a powered-down node appear on the new node**. Setting `ha=true` on the Artemis client also **does not replace** a broker HA policy.

**Cluster items to monitor:** consumer counts per node/queue, pending/delivering messages per node, cluster bridges, forwarded/redistributed messages, queue bindings, and network partitions. Never inspect total queue depth from one broker alone and infer the state of all nodes.

## 9. Artemis HA: `ha-policy` Adds Data Protection for a Broker

Artemis supports HA modes such as **shared store** and **replication**, configured under `<ha-policy>`. This is a separate mechanism from `<cluster-connections>`:

- **Shared store:** Primary and backup are configured to access the **same journal/bindings/paging/large-message state** on shared storage; lock/activation rules prevent two concurrent active writers.
- **Replication:** Primary streams necessary data/state to a **backup with separate storage** per Artemis replication protocol. The backup must catch up to a valid state and activate only when failover/quorum conditions hold.
- **Cluster:** Helps **active brokers** route/redistribute messages and share topology; **does not back up** another active broker's entire journal.

Across different Artemis releases, you may encounter **master/slave** naming in older versions and **primary/backup** in newer versions. The snippets below illustrate **elements for releases using primary/backup syntax**; before deploying, verify the `broker.xml` schema/version of your actual instance rather than copying into an unsupported older release.

### 9.1. Replication Primary/Backup: Configured on Two Separate Brokers

Example **`<ha-policy>` section of primary broker A**:

```xml
<ha-policy>
    <replication>
        <primary>
            <group-name>orders-ha-a</group-name>
        </primary>
    </replication>
</ha-policy>
```

Example **`<ha-policy>` section of backup broker A**:

```xml
<ha-policy>
    <replication>
        <backup>
            <group-name>orders-ha-a</group-name>
            <allow-failback>true</allow-failback>
        </backup>
    </replication>
</ha-policy>
```

These are **conceptual illustrations**, strictly **not standalone working HA configs**: primary and backup also need replication-related connectors/cluster connections/discovery, network reachability, separate storage directories, credentials, quorum/fencing, and release-appropriate node ID settings. `group-name` scopes the corresponding HA pair, yet **matching names alone do not guarantee safe replication sync**.

Do not launch two brokers as two independent primaries, add `group-name`, and expect an HA pair to form automatically. On a primary/backup pair, verify the backup is **genuinely standby and synchronized**, not an independent active broker serving a same-named queue.

### 9.2. Shared-Store Primary/Backup: Preventing Two Writers on the Same Journal

On releases supporting this syntax, **primary** config can contain:

```xml
<ha-policy>
    <shared-store>
        <primary/>
    </shared-store>
</ha-policy>
```

And **backup**:

```xml
<ha-policy>
    <shared-store>
        <backup>
            <allow-failback>true</allow-failback>
        </backup>
    </shared-store>
</ha-policy>
```

With shared store, not just the journal but **all related state directories** (bindings, journal, paging, large messages) must be consistently defined on shared storage. If two hosts mount the same path string backed by different volumes, **that is not a shared store**. Storage locking/fencing must remain reliable under partitions; never allow two active brokers to write the same journal.

**Immediate distinction:**

| Property | Artemis Shared Store | Artemis Replication |
|---|---|---|
| Where state is stored | HA nodes access an appropriate shared store. | Primary and backup have separate storage areas; state is transmitted via replication. |
| When primary dies | Backup may open the shared store once lock/ownership is valid. | Backup activates replicated state per quorum/activation policy. |
| Prominent risks | Shared volume can become SPOF; filesystem locking, mounts, and storage HA. | Replication link/quorum/synchronization, split-brain, lag, backup readiness. |
| Distributes active/active workload? | No, backup is passive in a normal pair. | No, backup is passive in a normal pair. |
| Needs cluster message balancing for HA? | Not equivalent; the two solve different goals. | Replication typically relies on suitable connection/topology info yet **differs** from message balancing between active primaries. |

### 9.3. Why Quorum/Fencing Is Not an Optional Detail

Consider a network partition:

```text
           network between two hosts severed
       Primary A                  Backup A
   may still serve            cannot see primary
    some clients              wants to activate
            \                  /
             \  SPLIT BRAIN?  /
              -> two writers <-
```

If both believe they are primary for the same logical queue/store, they can make conflicting receive/ack decisions and corrupt consistency. Thus **ownership rules** are required: locking/fencing for shared store; quorum/voting/replication-failure policy and isolation of failed primaries for replication.

A pair consisting of **only two machines** encountering a partition may lack a third party to distinguish "peer dead" from "network path broken". Select quorum/witness/isolation suited to your exact architecture. **Do not disable split-brain controls just to demo faster failover and then carry that config into production.**

### 9.4. Combining HA Pairs with Clustering

A system needing both scaling and HA can use:

```text
Artemis A primary ---- cluster forwarding ---- Artemis B primary
      |                                          |
  replication                                replication
      |                                          |
Artemis A backup                          Artemis B backup

Each primary/backup pair: protects the state of one logical broker.
Cluster A ↔ B: routes and balances load between two active logical brokers.
```

When A primary fails, **backup A** takes over logical broker A's state. This is not moving all pending messages on A to logical broker B via `ON_DEMAND`. If only B stays active and **backup A is missing**, the cluster can keep serving messages already on B, yet messages still in A's journal **do not automatically appear**.

## 10. Artemis Client: Discovery, Reconnect, and HA Activation

Java example using Artemis Jakarta client:

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.38.0</version>
</dependency>
```

With a matching broker release/client, the Artemis JMS connection factory supports a URI containing connectors and HA/reconnect parameters. **Illustrative configuration example**; verify exact URI syntax/options for your Artemis version:

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

String endpoints =
    "(tcp://node-a:61616,tcp://node-a-backup:61616)"
        + "?ha=true&reconnectAttempts=-1";
ConnectionFactory connectionFactory =
        new ActiveMQConnectionFactory(endpoints);

try (JMSContext context =
             connectionFactory.createContext(
                     System.getenv("ARTEMIS_USER"),
                     System.getenv("ARTEMIS_PASSWORD"))) {
    context.createProducer()
            .setDeliveryMode(DeliveryMode.PERSISTENT)
            .send(context.createQueue("orders.work"),
                    "ORDER|A-101");
}
```

This Java snippet assumes valid env credentials and a running broker cluster/HA setup; place inside an appropriate method using a compatible JDK/client. Jakarta API's `JMSContext` supports `AutoCloseable`; this **differs** from the Classic JMS 1.1 example using `Connection`/`Session` and `try/finally`.

**Do not over-infer from the URI:**

- Listing two connectors only tells the client **addresses to try**; it does not create replication.
- `ha=true` is a **client-side/topology-aware** setting per provider capability; it does not create `<ha-policy>` on the broker.
- `reconnectAttempts=-1` expresses long-lived retry intent in the provider, yet you still need monitoring and application timeout/shutdown policies; never use it as your sole health check.
- If the primary dies **mid-send or mid-commit**, the operation may have completed on the broker while the response was lost. Safe retry needs `businessRequestId`/idempotency and clear understanding of transaction recovery.

For production, configure the connection factory via Spring/DI with proper authentication and TLS; never embed credentials in code. After failover, check consumer subscriptions/selectors, transaction state, and exception callbacks; **connection restored does not mean the prior task definitely did or did not complete**.

## 11. Failure Matrix: Same Two Brokers, Very Different Outcomes

Suppose a producer sends a persistent message M1 to queue `orders.work` on broker A; the message **was accepted** yet not ACKed by a consumer and not forwarded to another node. Then A abruptly fails.

| Architecture | Can Broker B Accept New Clients? | Can B Retrieve That Exact M1? | Conditions to Recover M1 |
|---|---|---|---|
| A and B independent, same queue name | Yes if B is still running. | **No**, not merely from matching queue names. | Restart A or use separate A data recovery. |
| Classic `network of brokers` with separate KahaDB | Yes if B is still running. | **Not by default**; M1 was unforwarded. | A recovers so bridge forwards; or protect A's state with separate HA. |
| Artemis cluster, two active nodes, no backup | Yes, per client/topology. | **Not by default**; M1 remains in A's store. | A recovers or an HA mechanism protects A. |
| Properly configured Classic shared-store HA | B after valid takeover. | **Potentially**, if store was durable and B holds permission to open same store. | Store/locking/recovery and client failover all function. |
| Properly configured Artemis replication HA | A's backup after valid activation. | **Potentially**, if M1 is in replicated state and backup is takeover-eligible. | Replication synchronization, quorum/fencing, and journal recovery. |
| Properly configured Artemis shared-store HA | Backup after valid takeover. | **Potentially**, if shared store contains M1 and ownership transfers safely. | Shared storage stays usable and locking/activation are accurate. |

The word "potentially" is **conditional**: if M1's TTL expired, it was purged/expired before the incident, producer never committed, or sync was incomplete, the conclusion changes. Similarly, if B already received M1 via a network bridge before A died, the case is no longer "M1 only on store A". Verify **message placement at the failure point**, rather than guessing from a high-level diagram.

### 11.1. Four Outcomes That Can Appear After Failover

1. **M1 remains pending:** backup recovers the queue and a new consumer processes M1. Expected outcome when persistent state is protected.
2. **M1 was processed by a consumer yet redelivered:** ack/transaction had not committed or outcome was uncertain. Business logic must be idempotent.
3. **M1 is absent on target node:** that node may not own the state (cluster/network-only) or a storage fault occurred; do not assume the broker silently dropped it.
4. **Two JMS messages share the same business ID:** producer retried after lost response or routing/network forwarding/rollbacks occurred at different points. Use correlation and dedupe, not just `QueueSize`.

### 11.2. "Broker Still Healthy" Does Not Mean Users Can Still Work

If broker B is healthy yet producers only point to A, **client endpoint discovery** is missing. If clients know B yet the route lacks queue bindings/demand or valid ACLs, **routing/readiness** is missing. If the queue exists on B yet data stays on A, **state availability** is missing. If the backup activates yet consumer business side effects duplicate, **application idempotency** is missing.

These are four separate verification layers; adding brokers does not automatically fix all of them.

## 12. Hands-On Comparison Without Confusing Networking with HA

Each test below must run on **isolated lab broker instances**, dedicated queue `orders.work`, administrative access, and zero production data. Record exact broker/client versions and retain logs where authorized. Never assume two brokers are fully configured merely because article XML snippets are valid.

### 12.1. Preparing Maven for the Classic Producer

To compile `ClassicFailoverProducer` from section 6.1, create a `pom.xml` in a separate lab Maven folder:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.activemq</groupId>
    <artifactId>classic-failover-probe</artifactId>
    <version>1.0-SNAPSHOT</version>
    <properties>
        <maven.compiler.release>11</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>activemq-client</artifactId>
            <version>5.18.4</version>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.11.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.2.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Place the class in `src/main/java/ClassicFailoverProducer.java` (as the example uses the **default package**), update the two hostnames, and run:

```bash
mvn -q compile exec:java "-Dexec.mainClass=ClassicFailoverProducer"
```

This is a **JMS connection/send probe**, not a store-sync evaluator. In networks without `broker-a`/`broker-b` DNS, replace with real lab hostnames/IPs, and ensure brokers have valid OpenWire endpoints/ACLs.

### 12.2. Test A — Competing Consumers Are Not HA

1. Run a single Classic or Artemis broker and create queue `orders.work`.
2. Start **two independent consumers** reading from that queue.
3. Send multiple messages with distinct `businessId` values.
4. Observe consumers splitting eligible messages; total completed count equals business jobs under error-free conditions.
5. Stop one consumer; watch the remaining consumer continue receiving.

**Right conclusion:** Load balancing and fault tolerance at the **consumer layer**. **Unverified:** whether pending messages remain accessible if the broker/host dies.

### 12.3. Test B — Classic Network of Brokers Does Not Auto-Backup KahaDB

1. Start **active** Classic A and Classic B with separate KahaDB stores and demand-based network connectors as in section 5.
2. Connect the consumer only to B and producer only to A; confirm bridge formation and that messages reach consumer B when demand exists.
3. In another run, stop B/consumer so messages **remain pending on A**; verify placement before triggering failure.
4. Stop **lab broker A** per an authorized test scenario, connect consumer to B; confirm messages on A **do not automatically become messages in B's store**.
5. Restart A and observe forwarding/recovery per topology and demand.

**Right conclusion:** Network bridges move messages across brokers when operational and demand matches, **without mirroring the whole store for backup**. Never run step 4 in production, and do not use a clean shutdown to verify durability under power loss.

### 12.4. Test C — Artemis Cluster of Two Active Nodes Without HA

1. Configure bidirectional cluster connections as in section 8, with queue `orders.work` on both A and B.
2. Create consumer demand on B, send to A; observe message forwarding and per-node metrics.
3. Stop consumer B and send messages to A; confirm messages sit in **queue A** before the incident.
4. Stop A in the lab; clients connecting to B can continue serving **store B**, yet cannot expect to immediately read the backlog stranded on A.

**Right conclusion:** Clustering shares topology and distributes work, yet does not automatically create a **backup data state** for each primary.

### 12.5. Test D — A Fully Configured HA Pair

1. Prepare an Artemis **primary/backup pair** or Classic shared-store pair per **exact release** docs, with proper store/replication/fencing.
2. Verify primary is active and backup is genuinely standby and synchronized/takeover-eligible per HA mechanism, rather than a second active broker.
3. Send persistent M1 and confirm producer commit; no consumer ACKs M1 yet.
4. Inject a **controlled failure on the lab broker**; wait for valid backup activation.
5. Connect consumer post-failover, verify M1 is recovered and processed per store semantics.
6. Repeat with an in-flight message and lost commit response; observe redelivery/duplicates without forcing an exactly-once assumption.

**Right conclusion:** HA mechanisms can protect the same **logical queue state** across node takeover under the tested fault model. **Still unverified** whether every host/storage/network partition is handled safely or whether duplicates can never occur.

### 12.6. Test E — Split-Brain/Quorum Must Be Tested Separately

Severing the network between primary and backup differs from killing the primary outright. **Only run network fault injection in an isolated infrastructure environment with a rollback/fencing plan**; never run random firewall blocks or storage cuts in production.

**Passing criterion:** Never two brokers simultaneously holding write permission for the **same logical store**; replication/quorum state reports accurately, clients are not routed to two conflicting owners, and post-recovery has a verified reconcile/failback procedure. If both brokers report active after a partition, that is a **critical alert**, not HA success because "both are running".

### 12.7. Minimum Results Recording Table

| Test | Failed Component | Client Reconnect | Messages Recovered | Duplicate Business Effect | Recovery Time |
|---|---|---|---|---|---|
| Competing consumers | One consumer | No broker failover needed | Queue stays on running broker | Measured by business ID | Measured actual |
| Classic NoB | One broker | Can switch endpoints | Only messages already forwarded / accessible stores | Measured actual | Measured actual |
| Artemis cluster | One active node | Can switch nodes | Only messages on surviving accessible nodes, absent separate HA | Measured actual | Measured actual |
| HA pair | Primary broker | Backup takeover + reconnect | Per shared/replicated state and fault model | Measured actual | Measured actual |

Do not fill these cells with assumed RTO/RPO numbers. Results depend on journal/persistence, replication sync, quorum, endpoint discovery, OS/storage, TLS/ACLs, and failover timing. Report only measured numbers alongside test conditions.

## 13. Operations: Diagnosing the Right Layer When a Node Fails

### 13.1. Metrics Table Aligned to Three Core Questions

| Question | Signals/States to Observe | Appropriate Source |
|---|---|---|
| **Can clients still connect?** | Current endpoint, reconnect attempts, failover latency, `JMSException` count, session/container readiness. | JMS client/connection factory, Spring listener container logs, application health. |
| **Does the logical broker have a valid owner?** | Primary/backup state, activation, store lock ownership, replication synchronization, quorum/fencing, failback state. | Artemis/Classic broker logs, management/JMX, storage/quorum monitoring. |
| **Where do the messages live?** | Queue pending, delivering/in-flight, DLQ, age, per-node enqueue/dequeue, journal recovery. | Broker management **per node and per queue**, not just cluster totals. |
| **Is load balancing working?** | Consumer count per broker/queue, traffic sent/forwarded, network bridges/cluster connections, processing rate, and backlog skew. | Classic network bridge stats or Artemis cluster/queue management. |
| **Did business processing complete?** | Business request ID, idempotency insert/duplicate count, downstream commits, success/failure counts. | Application logs, database/outbox/inbox, downstream service metrics. |

**Never use "TCP port 61616 open" as the sole HA health check.** An open port only proves a process accepts connections—not that the node is a valid primary, replication/backup is ready, the queue holds data, or sends/commits operate safely.

### 13.2. Reading Signs Correctly When Clients Report "Failover Succeeded"

```text
Client log: connected to broker-b
Broker-b log: ACTIVE
Queue orders.work on broker-b: pending = 0
Broker-a: offline, KahaDB-a not accessible
```

This situation can mean:

- **Success in client connectivity:** the application connected to B.
- **Failure in state availability:** M1 from earlier may still sit on A.
- **No proof of business completion:** reconcile `businessId`, logs, and consumer state.

Do not rush to conclude broker B "lost" M1; nor report the HA SLO met just because clients reconnected in 2 seconds. Record **which queue/data SLOs passed or failed**.

### 13.3. Factors That Slow Failover Even When Backup Is Ready

- **Failure detection:** transport timeout, heartbeats, storage locks/quorum votes, time to conclude primary lost write rights.
- **Backup activation:** journal/index recovery, lock acquisition, replication reconciliation, binding activation.
- **Client reconnect:** accuracy of endpoint/topology list, DNS/TLS/credentials, retry delays and timeouts.
- **Application restoration:** consumer/session recreation or recovery, transaction rollback, listener container reconnect, checking message selectors/subscriptions.
- **Downstream warm-up:** DB pools, caches, HTTP dependencies, burst workload post-failover.

Measure RTO **from when the service truly loses processing capability until work succeeds again**, not just how long it took the backup status to flip to ACTIVE.

### 13.4. Runbook for an Actual Incident

1. **Scope the failure:** dead node, network partition, shared storage failure, or only producer/consumer connectivity loss?
2. **Inspect HA state:** which primary is active, has any backup activated, and is ownership valid? Any split-brain suspicion?
3. **Pause harmful actions:** do not hurriedly restart the old primary once the backup holds ownership, do not force-start two writers on a shared store, do not delete journals to "unlock".
4. **Verify data placement:** which queue and node holds M1, and what is its pending/delivering/ack state? Do not rely on identical queue names.
5. **Check client path:** are reconnects reaching the state-owning node, and are routes/ACLs/TLS and listener readiness valid?
6. **Reconcile business state:** `send/commit` at failure time may be UNKNOWN; use business IDs to check completed work and avoid duplicate retries.
7. **Controlled recovery:** follow version-specific failback/rejoin steps, ensure store/replication synchronized, and check broker cluster health before restoring full traffic.
8. **Record RTO/RPO:** using verified message IDs/business IDs, not estimates from node `running` timestamps.

**Especially during partitions:** one broker losing peer connectivity does not prove the peer is dead. Concluding prematurely and activating the backup while the old primary still writes risks split-brain. Resolve ownership/quorum before addressing load balancing.

## 14. Choose Topology by Requirements Rather Than Node Count

| Real Requirement | Architectural Direction to Consider | What Remains Insufficient |
|---|---|---|
| Multiple workers reading one queue on one broker to raise throughput | **Competing consumers** with suitable concurrency. | Does not survive broker/host failure. |
| Producers/consumers on multiple Classic brokers needing demand-based transfer | **Classic network of brokers** with network connectors, policies, and destination matching. | Does not create a full-store backup or RPO=0. |
| Multiple active Artemis brokers needing message distribution toward consumers | **Artemis cluster connections** and appropriate `message-load-balancing`. | Does not save a dead node's state without an HA pair. |
| One logical broker requiring takeover on machine death | **Primary–backup HA** with shared store or replication, plus client failover. | One passive backup does not raise active throughput. |
| Need both load sharing and node takeover | **Multiple HA pairs + cluster/network distribution** per chosen broker. | Still needs idempotency, quorum, N+1 capacity, and failure tests. |
| Survive loss of an entire datacenter/region | **Disaster recovery/multi-site architecture** with clear RPO/RTO and independent recovery procedures. | One HA pair in the same failure domain is insufficient. |
| Payment/order commands must never double-process | **Business idempotency** and reconciliation, beyond broker HA. | HA/replication and persistent messages do not create exactly-once by themselves. |

### 14.1. N+1 Capacity Does Not Come Automatically from HA

With **two active primaries**, if each runs at 80% utilization, losing one shifts remaining traffic onto the other; merely being reachable does not ensure sufficient processing capacity. HA capacity planning must reserve **headroom** for failure workloads:

```text
Normal state:
  Active A: 60% system load
  Active B: 40% system load

A stops and backup A is not ready:
  B can accept new incoming requests,
  yet messages still in store A do not move to B automatically.

Backup A takes over:
  Workload recovers on logical broker A;
  capacity depends on backup CPU/IO and client connection distribution.
```

**Having a backup ≠ having enough capacity.** Under-provisioned backup hardware or shared disk/network can bottleneck after failover; benchmark in degraded mode, not just steady state.

### 14.2. Trade-Off Between Routing Locality and Availability

For geographic/tenant processing, keeping messages on a node near consumers lowers latency. Yet when that node fails, you may need a nearby backup or traffic-rerouting plan. Cluster `ON_DEMAND` routes by demand; **it does not select a disaster recovery policy**. Designs must balance:

- Locality to minimize network hops.
- Clear data ownership to avoid lost/stranded backlogs.
- HA pairs in suitable failure domains.
- Quorum/fencing during partitions.
- Bounded retries, idempotency, and transaction recovery.

## 15. Scenario Questions with Answers

**Q1.** Two Classic brokers A/B have bidirectional `networkConnector`s, each with its own KahaDB. A holds 1,000 unforwarded messages. A dies, and producers reconnect to B. Can you claim the 1,000 messages are still online?

**No.** Network connectors do not create a shared/replicated store. B continues operating, yet the backlog left on A is unreachable; A must recover or an HA mechanism must protect store A.

**Q2.** Configured Classic `failover:(tcp://A:61616,tcp://B:61616)` and observed clients always reconnect. Is that HA?

**Insufficient.** That is client failover. You must prove B or backup activation owns the exact state of the logical broker prior to the failure, and that consumer SLOs post-failover are met.

**Q3.** Artemis has `cluster-connection` and `message-load-balancing=STRICT`. Is every message automatically replicated into two copies against node loss?

**No.** `STRICT` is a cluster distribution/forwarding policy, not a replicated HA store. When a node dies, messages remaining in that node's local journal can become unreachable without a backup.

**Q4.** An Artemis cluster has three active nodes, each with queue `payments.work`. Node A dies. Consumers reconnect to B and do not see 10 old messages from A. Did the broker silently lose data?

**Cannot conclude that.** Check placement: the 10 messages may remain on A's unreachable store. Identical queue names across nodes do not prove state was replicated.

**Q5.** Primary and backup use a shared store, yet after a network partition both become active and write to the journal. Is this fast failover?

**No.** This is **split-brain/data-corruption risk**. Isolate, enforce fencing/locking/quorum, and perform controlled recovery; never optimize RTO by bypassing ownership rules.

**Q6.** Primary has a synchronized replication backup; a consumer commits DB work successfully and crashes before JMS commit. After failover the message is redelivered. Did HA fail?

**Not necessarily.** HA may have properly protected the uncommitted message, while the duplicate business effect stems from the independent DB–JMS boundary. Idempotency is needed.

**Q7.** A queue has four consumers on one broker. One dies and the remaining three continue processing. Is this load balancing or broker HA?

**Consumer-level load balancing/fault tolerance**, not broker HA. If the entire broker dies, all four consumers lose their message source until the broker/store recovers.

**Q8.** Artemis `message-load-balancing=ON_DEMAND` is set; producers send to A while consumers exist only on B. What is the purpose of this policy?

**Forwarding per matching remote demand**, provided cluster connections and queue bindings work. It distributes work toward consumers without automatically mirroring all messages as a backup copy.

**Q9.** Why must a JVM-kill test and a total shared-storage loss test be reported separately?

Because primary/backup can take over after a JVM crash **while the store remains intact**, yet cannot recover data if the sole shared storage is lost; the two failures have different failure domains and RPOs.

**Q10.** A producer sees `session.commit()` throw an exception right during HA failover. Can it retry with a new business ID to ensure processing succeeds?

**No.** The commit may have completed with a lost response; issuing a new business ID breaks deduplication. Keep the idempotency key stable and reconcile state before deciding to retry.

## 16. Summary in One Single Question

Whenever you see "two brokers running together", ask: **"If broker A dies right now, who has authority to read *A's exact un-ACKed messages*?"**

- If the answer is merely "clients will connect to B" → you have only demonstrated **connection failover**.
- If the answer is "a network bridge/cluster can forward messages **while A is still alive**" → you only have **message distribution**, not automatic HA.
- If the answer is "a backup is authorized to activate **A's exact protected store/state**, with verified quorum/fencing and client recovery" → that is **HA for a logical broker** within the tested failure model.

With **ActiveMQ Classic**, `network of brokers` mainly connects brokers and forwards messages by subscription demand; HA requires a dedicated shared-store/HA mechanism. With **Artemis**, `cluster-connection` handles topology/routing/load balancing; `ha-policy` with shared store or replication enables primary–backup state protection. Both still require **idempotency**, monitoring, and RTO/RPO tests at exact failure boundaries so business workflows neither drop nor unintentionally double-execute.
