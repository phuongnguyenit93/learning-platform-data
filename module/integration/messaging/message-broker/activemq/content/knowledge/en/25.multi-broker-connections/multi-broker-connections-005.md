# Artemis Cluster Connections, Node Discovery, and Load Distribution

> **Chapter:** Multi-Broker Connections  
> **Scope:** Apache ActiveMQ **Artemis**, Core cluster connections, static connectors, broadcast/discovery groups, message load balancing, and message redistribution; hands-on with Java/Jakarta Messaging.  
> **Learning outcomes:** Configure a multi-node cluster with independent data directories; explain how topology propagates; choose correctly among `ON_DEMAND`, `STRICT`, `OFF`, and `OFF_WITH_REDISTRIBUTION`; distinguish message distribution from client connection distribution and HA replication; verify missing-consumer, topology-change, and node-failure scenarios.

## 1. Problem: Producer Connects to Broker A, Consumer Runs on Broker B

Suppose three Artemis brokers are running independently:

- **Broker A:** `broker-a:61616` — `Order API` sends commands to `orders.work`.
- **Broker B:** `broker-b:61616` — a group of `Order Worker`s consumes queue `orders.work`.
- **Broker C:** `broker-c:61616` — another worker group that scales up/down with load.

If they **have no cluster connection**, configuring the same queue name `orders.work` on all three brokers **does not cause messages to move from A to B**. Messages are stored and delivered on broker A's address/queue; consumers on B only see data belonging to broker B.

```mermaid
flowchart LR
    API["Order API"] --> A["Broker A<br/>orders.work"]
    A -. "no cluster connection" .- B["Broker B<br/>orders.work"]
    B --> W["Order Worker"]
    A --> Q["Messages pending on A"]
```

An Artemis cluster connection lets brokers exchange **topology information, queue bindings, and consumer demand**, then create **internal Core bridges** to forward messages between nodes when policy permits.

```mermaid
flowchart LR
    API["Order API"] --> A["Broker A"]
    A <-->|"Core cluster links<br/>bindings + topology"| B["Broker B"]
    A <-->|"Core cluster links"| C["Broker C"]
    B <-->|"Core cluster links"| C
    A -->|"forward on demand"| QB["orders.work on B"]
    QB --> W["Order Worker"]
    C --> QC["orders.work on C"]
    QC --> WC["Order Worker C"]
```

**Three mechanisms must be separated:**

1. **Broker-side message load balancing:** messages that enter **one broker** can be routed onward to **another broker** via a cluster connection.
2. **Client-side connection load balancing:** the Java client picks **which broker to open a connection/session to**. Choosing a connection does not move already stored messages.
3. **HA replication:** primary/backup keep a **copy of durable state** to take over if a broker dies. Cluster connections **do not replicate the entire journal** or merge three active brokers into shared storage.

A multi-active-node cluster helps split load; if node A dies while holding messages stored only on A, nodes B/C **do not inherently have copies of them**. Data HA for A requires a **dedicated HA policy** or recovery strategy meeting requirements.

## 2. Artemis Cluster Model: Each Node Remains an Independent Broker

A node has:

- **Core acceptor:** port accepting client and inter-broker Core connections.
- **Connector:** outbound/public address the broker advertises to peers and clients.
- **Cluster connection:** rules for linking with other nodes, selecting the address range, forwarding policy, and hop limit.
- **Local addresses/queues:** real queues with their own journal, pending/in-flight messages, and consumers on that node.
- **Cluster topology:** list of active/backup endpoints and bindings exchanged among nodes.

```text
Artemis node A
  broker.xml
    acceptor :61616       <- accepts client/cluster traffic
    connector broker-a     -> address advertised to peers
    cluster-connection     -> address scope + peer discovery
    address orders.work
       queue orders.work   -> local queue, local storage

Artemis node B
  broker.xml
    acceptor :61616
    connector broker-b
    cluster-connection
    address orders.work
       queue orders.work   -> different queue same name, different local storage
```

When a message travels from A to B, Artemis uses internal **store-and-forward** links; messages can temporarily remain on the source node if connectivity to B fails. `use-duplicate-detection` on cluster bridges helps avoid duplicate forwarding in certain bridge-resend cases, but **does not replace** business consumer idempotency.

### 2.1. Difference Between Topology and Destination

- Node discovery reveals **which brokers exist**, without creating business queues.
- Cluster connections share **which queues/bindings exist on each node**, without granting permission to send everywhere.
- Address `orders.work` and queue `orders.work` must be **properly provisioned** on participating nodes. Do not assume two same-named queues are one shared physical queue.
- A cluster can route messages across multiple hops; `max-hops` limits propagation/distribution candidates in the topology, not DNS path length or client retry counts.

### 2.2. Why Must Node IDs Differ?

Each Artemis instance writes a **node ID** into its data directory/journal. If you clone A's **entire data directory** to B to form a cluster, both brokers may share the same node ID, preventing topology from forming properly or causing dangerous behavior.

**Copy only reviewed configuration**, never copy `journal`, `bindings`, `paging`, and `large-messages` directories from an active instance to spawn a new node. Each node owns independent storage.

## 3. Three-Broker Lab with Static Connectors

To verify message distribution reproducibly, start with **static connectors**. Avoid multicast in the first lab because many Docker/Kubernetes/VPC networks do not forward UDP multicast.

### 3.1. Test Topology

| Node | Single-Host Lab Host/Port | Connector Name | Data Directory |
|---|---|---|---|
| A | `127.0.0.1:61616` | `node-a` | `/lab/artemis-a/data` |
| B | `127.0.0.1:61617` | `node-b` | `/lab/artemis-b/data` |
| C | `127.0.0.1:61618` | `node-c` | `/lab/artemis-c/data` |

Each row is a separate **Artemis broker instance** with its own `etc/broker.xml` and data directory. Running on one host suffices to demonstrate **routing and load distribution**, not host-failure HA.

**Production:** replace localhost with hostnames/IPs **reachable by both peers and JMS clients**; never advertise `127.0.0.1` from containers/VMs to other machines, or they will connect to their own loopback.

### 3.2. Shared Configuration: Connectors, Credentials, Queue

Inside `<core>` of **all three** `broker.xml` files, each broker can define the connector set referenced by name:

```xml
<!-- Shared fragment: <core> / broker.xml, Artemis -->
<connectors>
    <connector name="node-a">tcp://127.0.0.1:61616</connector>
    <connector name="node-b">tcp://127.0.0.1:61617</connector>
    <connector name="node-c">tcp://127.0.0.1:61618</connector>
</connectors>

<cluster-user>cluster-orders-user</cluster-user>
<cluster-password>REPLACE_WITH_SHARED_CLUSTER_SECRET</cluster-password>

<addresses>
    <address name="orders.work">
        <anycast>
            <queue name="orders.work" durable="true"/>
        </anycast>
    </address>
</addresses>
```

Inside each broker's existing `<acceptors>`, ensure the Core acceptor listens on the right **local port**:

```xml
<!-- A: 61616; B: change to 61617; C: change to 61618 -->
<acceptors>
    <acceptor name="core">tcp://127.0.0.1:61616?protocols=CORE</acceptor>
</acceptors>
```

Do not overwrite existing `<acceptors>` or `<addresses>` used by applications; these are **fragments to merge carefully**. Keep a single configuration block per schema element. Brokers share the **same cluster credentials** in the lab and must be permitted inter-broker connections.

**Security note:** `REPLACE_WITH_SHARED_CLUSTER_SECRET` is a placeholder, not an auto-fetch secret syntax. In production, inject secrets from a secret manager, protect files, enable TLS, and restrict network access for cluster traffic; do not reuse JMS client admin passwords as the cluster password.

### 3.3. Cluster Connection on Node A

```xml
<!-- Node A: place in <core> / <cluster-connections> -->
<cluster-connections>
    <cluster-connection name="orders-cluster">
        <address>orders.</address>
        <connector-ref>node-a</connector-ref>
        <retry-interval>500</retry-interval>
        <initial-connect-attempts>-1</initial-connect-attempts>
        <reconnect-attempts>-1</reconnect-attempts>
        <use-duplicate-detection>true</use-duplicate-detection>
        <message-load-balancing>ON_DEMAND</message-load-balancing>
        <max-hops>1</max-hops>
        <static-connectors>
            <connector-ref>node-b</connector-ref>
            <connector-ref>node-c</connector-ref>
        </static-connectors>
    </cluster-connection>
</cluster-connections>
```

### 3.4. Cluster Connections on B and C

Keep `<address>`, retry, duplicate detection, balancing, and max-hops as above; update local `connector-ref` and the static peer list **exactly** as follows:

| Broker | `connector-ref` on Root Cluster Connection | `static-connectors` |
|---|---|---|
| A | `node-a` | `node-b`, `node-c` |
| B | `node-b` | `node-a`, `node-c` |
| C | `node-c` | `node-a`, `node-b` |

Snippet for B:

```xml
<cluster-connections>
    <cluster-connection name="orders-cluster">
        <address>orders.</address>
        <connector-ref>node-b</connector-ref>
        <retry-interval>500</retry-interval>
        <initial-connect-attempts>-1</initial-connect-attempts>
        <reconnect-attempts>-1</reconnect-attempts>
        <use-duplicate-detection>true</use-duplicate-detection>
        <message-load-balancing>ON_DEMAND</message-load-balancing>
        <max-hops>1</max-hops>
        <static-connectors>
            <connector-ref>node-a</connector-ref>
            <connector-ref>node-c</connector-ref>
        </static-connectors>
    </cluster-connection>
</cluster-connections>
```

On C, change local `node-b` to `node-c`; in the static list change `node-c` to `node-b`. Each broker must have its **own accurately advertised connector**. When all three nodes connect directly to one another, this is a **symmetric/full-mesh cluster**, so `max-hops=1` suffices for all nodes to see each other.

### 3.5. Why `<address>orders.</address>`?

In a cluster connection, `address` is a **prefix filter**, not an Artemis wildcard:

- `orders.` matches `orders.work`, and `orders.events` if present.
- `orders.` **does not** mean the `orders.#` expression used in `address-settings`.
- An empty `<address/>` balances **all addresses** considered by the cluster connection, broader than the lab's intent.
- Prefix lists/exclusions can follow cluster-connection syntax, but do not put `orders.#` here expecting security/address-settings wildcard behavior.
- If two cluster connections have overlapping prefixes, the same message risks forwarding across multiple cluster connections. Design non-overlapping address ranges or test thoroughly.

In the example only queue `orders.work` exists; if the system has `billing.#` or management/expiry addresses outside the cluster, **do not** place them under the `orders.` prefix.

## 4. How Do Brokers Learn About Other Nodes?

Separate **bootstrap discovery** from **post-connect topology updates**.

1. Broker A needs the **initial address** of at least one peer (via static connector list or dynamic discovery).
2. Core cluster links are established and brokers exchange topology, queue bindings, and consumer state needed for routing.
3. As peers join/leave, links drop, or consumers scale, updates propagate across cluster connections.
4. `message-load-balancing` determines how incoming messages are distributed from the receiving node.

```text
Initial contact
    +-- static-connectors  -> try one or more known peers
    |
    +-- discovery-group-ref -> listen to broadcast / JGroups

Established Core cluster links
    -> topology advertisements
    -> queue binding/consumer demand updates
    -> message routing via internal bridges
```

**Discovery is not replication.** Seeing node C in the topology does not prove C has a copy of A's journal. Nor does it prove a consumer exists on C.

### 4.1. Static Connectors: The Easiest Option to Control

Advantages:

- Requires no multicast and generally runs smoothly on VMs/Kubernetes with stable DNS.
- Peer endpoints are explicit in deployment/config reviews.
- Only a subset of bootstrap connectors need to be reachable to learn wider topology from connected brokers.

Limitations:

- Advertising a wrong host/port causes peer/client reconnects to fail.
- Completely replacing topology requires updating DNS, config, or bootstrap mechanisms.
- The cluster, not DNS, exchanges bindings/consumer topology after connection.
- A static list **does not automatically restrict topology strictly to listed names** unless a specific topology option is used. To **connect directly only to peers in the list**, Artemis offers `allow-direct-connections-only="true"` for `static-connectors`, which must be configured and tested separately.

### 4.2. Dynamic Discovery via UDP: Broadcast and Discovery Groups

Artemis can broadcast each broker's connector and listen for peer broadcasts:

```xml
<!-- Inside <core> of broker.xml, illustrating broker A -->
<broadcast-groups>
    <broadcast-group name="orders-broadcast">
        <group-address>231.7.7.7</group-address>
        <group-port>9876</group-port>
        <broadcast-period>2000</broadcast-period>
        <connector-ref>node-a</connector-ref>
    </broadcast-group>
</broadcast-groups>

<discovery-groups>
    <discovery-group name="orders-discovery">
        <group-address>231.7.7.7</group-address>
        <group-port>9876</group-port>
        <refresh-timeout>10000</refresh-timeout>
    </discovery-group>
</discovery-groups>
```

In the cluster connection, **replace** `<static-connectors>` with:

```xml
<discovery-group-ref discovery-group-name="orders-discovery"/>
```

On B/C, declare the same multicast group/port, while each `broadcast-group` advertises **that node's own connector** (`node-b` or `node-c`). The discovery group collects connector advertisements to obtain initial peers; once connected, brokers exchange topology over regular links.

**Security requirement in modern Artemis:** server discovery may be **disabled by default** due to spoofed broadcast risks. When intentionally choosing discovery, set `-Dartemis.discovery.enabled=true` or `ARTEMIS_DISCOVERY_ENABLED=true` on **relevant broker/client JVMs**, per your version's documentation. If creating instances via CLI, check instance creation/profile flags for discovery. Never enable in production without securing the trust boundary.

### 4.3. UDP or JGroups?

| Criterion | Static Connectors | UDP Broadcast/Discovery | JGroups Discovery |
|---|---|---|---|
| Bootstrap | Connector list | Multicast address/port | JGroups channel/stack |
| Requires multicast network? | No | Yes | Depends on JGroups stack |
| Adding nodes | Discoverable via topology once joined | Dynamic via broadcast | Per JGroups stack/discovery |
| Peer source control | Endpoint/DNS configuration | UDP **does not inherently authenticate senders** | Can use JGroups `AUTH`/TLS with proper stack |
| VPC/Kubernetes fit | Usually easiest to control | Often blocked or hard to operate | Requires platform-aware stack and security |
| Risk | Stale peers/bad DNS | Spoofed discovery/topology injection | Misconfigured stack/loose join permissions |

Do not use **unauthenticated UDP multicast** across a multi-tenant/untrusted network. Production requires TLS, cluster ACL credentials, network policies, and admission of only authorized nodes.

## 5. How Do the Four `message-load-balancing` Modes Differ?

This option lives in `<cluster-connection>`, **not** on a JMS `MessageProducer`:

```xml
<message-load-balancing>ON_DEMAND</message-load-balancing>
```

| Value | Initial Routing When Message Enters a Node | If Target Node Lacks Consumers | When Suitable |
|---|---|---|---|
| **`OFF`** | **Does not forward** messages to other brokers | Message stays on local broker | Intentionally isolating processing per node |
| **`ON_DEMAND`** | Forwards only to queues on nodes with **matching consumers** (respecting selectors) | Does not forward to queues lacking matching consumers | Avoids stranding backlog on nodes without workers; usually a sensible starting choice |
| **`STRICT`** | Round-robins across **matching queues** on nodes, even without consumers | May forward and create backlog on workerless nodes | Want pre-distribution with plans for always-ready workers or proper redistribution |
| **`OFF_WITH_REDISTRIBUTION`** | Prefers keeping new messages on the local node, no initial distribution | If redistribution is enabled and no local matching consumer exists, messages can move later | Prefer local consumers, move stranded backlog only when needed |

**Key nuance:** `STRICT` does **not** forward messages to a broker **lacking a queue with the matching name**, even if that node is in the cluster. `ON_DEMAND` requires both the queue **and** a matching consumer; if selectors exist, they must match. Supported modes depend on Artemis version, so set the mode **explicitly** rather than relying on defaults from old blogs/configs.

### 5.1. Example with Consumers Only on B and C

```text
Node A: Queue orders.work has 0 consumers
Node B: Queue orders.work has 3 consumers
Node C: Queue orders.work has 1 consumer

Producer connects to Node A, sends 12 messages.
```

- `ON_DEMAND`: A can forward to B/C based on bindings/demand; **does not guarantee a 3:1 split** merely because consumer counts differ.
- `STRICT`: A can still be a local target even with 0 consumers; messages may sit in queue A until a consumer arrives or redistribution runs.
- `OFF`: all 12 messages remain on A; B/C do not receive them merely by cluster membership.
- `OFF_WITH_REDISTRIBUTION`: messages start on A; if redistribution is enabled on the address and A has no consumers, Artemis can move messages to nodes with demand.

**Do not treat ratios in examples as quantitative benchmark guarantees.** Round-robin and routing depend on node order, matching queues, consumers/selectors, queue filters, group handling, and link states.

### 5.2. Selectors Affect `ON_DEMAND`

Suppose the consumer on B sets a selector:

```java
MessageConsumer consumer = session.createConsumer(
    session.createQueue("orders.work"), "region = 'VN'");
```

When a producer sends `region="SG"`, that consumer does not match. With `ON_DEMAND`, Artemis does not treat B's consumer as **matching demand** for this message just because "B has a consumer." If C has a matching consumer, C is eligible; if no node matches, the message may stay at the source.

Use selectors for delivery filtering, **not** as a security wall between tenants. Queue access still requires independent broker authorization.

### 5.3. `use-duplicate-detection` Is Not Business Exactly-Once

```xml
<use-duplicate-detection>true</use-duplicate-detection>
```

Artemis uses duplicate detection on internal cluster bridges to reduce duplicates when a source node resends after losing target confirmation. This is a **store-and-forward** property, not a guarantee that a consumer will never see duplicate events.

- Producers can retry after `session.commit()` returns an uncertain outcome.
- Consumers can commit DB work and crash before JMS ACK.
- Messages can redeliver after rollback/broker restart.
- Duplicate detection uses a cache/ID semantics and does not replace durable DB unique constraints.

Critical business flows need a stable `eventId` and idempotency where business state is written.

## 6. Redistribution: Rescuing Backlog Stuck on the Wrong Node

**Initial distribution** runs when a new message is routed to a queue. **Redistribution** acts on **messages already in a queue** when that queue no longer has matching consumers while another node has demand.

```mermaid
sequenceDiagram
    participant P as Producer
    participant A as Broker A
    participant B as Broker B
    participant C as Consumer on B
    P->>A: send M1 when no matching consumer exists
    A->>A: M1 is pending locally
    Note over A,B: Consumer later subscribes on B
    B->>C: Consumer active
    A->>A: redistribution-delay expires
    A->>B: Internal bridge moves M1
    B->>C: Dispatch M1
```

Not every cluster redistributes automatically: Artemis commonly defaults to `redistribution-delay=-1` (disabled). To enable it on an address range, configure **`address-settings`**:

```xml
<!-- Inside <core> / <address-settings> of broker.xml -->
<address-settings>
    <address-setting match="orders.#">
        <redistribution-delay>1000</redistribution-delay>
    </address-setting>
</address-settings>
```

- `1000`: wait about 1 second after detecting redistribution need.
- `0`: try moving immediately, which can increase churn when consumers cycle rapidly.
- `-1`: disable redistribution.
- `match="orders.#"` is an **address-settings wildcard**, distinct from `<cluster-connection><address>orders.</address>` prefix.
- For redistribution to work, `message-load-balancing` must be **`ON_DEMAND` or `OFF_WITH_REDISTRIBUTION`** per Artemis cluster policy, with a matching consumer/queue on another node.

### 6.1. When Should Delay Be Non-Zero?

A rolling consumer restart may disconnect for a few hundred milliseconds and return to the same node. With `redistribution-delay=0`, Artemis may immediately move messages to another node, adding network I/O and reordering.

With `1000–5000 ms` (a **range to experiment with**, not a universal constant), local queues get a chance for replacement consumers to attach before redistribution fires. Choose based on real restart/rebalance times, latency SLOs, and reorder tolerance.

### 6.2. When Can Redistribution Not Rescue Backlog?

- No queue with the same name/matching routing on the target node.
- No matching consumer, or selector rejects the messages.
- `redistribution-delay=-1` or balancing mode forbids redistribution.
- Cluster links down/bad cluster credentials/incomplete node topology.
- Messages reside on a **dead broker** lacking an HA backup; surviving nodes **have no copy** to redistribute.
- Messages expired, were validly ACKed, or belong to another workflow/destination.

**Common mistake:** seeing a consumer on B not receiving old messages on A, and raising `max-hops`. Check **`redistribution-delay`, demand, and matching queues** first; `max-hops` does not turn on redistribution.

## 7. Client-Side Connection Load Balancing: Who Picks the Broker?

An Artemis client can pick nodes from initial connectors or topology received from the cluster. This is **completely different** from server-side message routing in section 5.

```mermaid
flowchart TB
    CF["Artemis JMS ConnectionFactory"] --> LB["Client connection load balancing policy"]
    LB --> A["Connection to A"]
    LB --> B["Connection to B"]
    LB --> C["Connection to C"]
    A --> R["Each broker routes messages<br/>per cluster connection policy"]
    B --> R
    C --> R
```

Typical policies in Artemis Core/JMS:

| Policy | Goal | Note |
|---|---|---|
| `RoundRobinConnectionLoadBalancingPolicy` | Spread connection/session choices round-robin | First selection may be random; does not imply exact CPU balancing |
| `RandomConnectionLoadBalancingPolicy` | Pick randomly across nodes | Short-term skew possible |
| `RandomStickyConnectionLoadBalancingPolicy` | Pick randomly, then stick to one node | Cuts churn, does not continuously balance |
| `FirstElementConnectionLoadBalancingPolicy` | Prefer the first element | Can concentrate load on one node |

This is a **client policy**. Meanwhile `message-load-balancing=ON_DEMAND` is a **broker policy** for message forwarding. Both can be active simultaneously and must be measured independently.

### 7.1. Artemis URL for a List of Initial Nodes

Example URL valid for compatible Artemis JMS clients:

```text
(tcp://127.0.0.1:61616,tcp://127.0.0.1:61617,tcp://127.0.0.1:61618)?ha=false&useTopologyForLoadBalancing=false
```

Meaning:

- The three TCP endpoints are **initial connectors**; not three HA replicas of one journal.
- `useTopologyForLoadBalancing=false` restricts client load balancing to the static list rather than expanding choices from cluster topology.
- `ha=false` in the lab emphasizes an **active/active cluster without backups**; no automatic state takeover guarantee for failed brokers.
- When intending to use cluster-provided topology, omit `useTopologyForLoadBalancing=false` and verify all broker-advertised connectors are reachable.

You can set the policy via the URI parameter `connectionLoadBalancingPolicyClassName`. Single-endpoint example showing the class name:

```text
tcp://127.0.0.1:61616?connectionLoadBalancingPolicyClassName=org.apache.activemq.artemis.api.core.client.loadbalance.RoundRobinConnectionLoadBalancingPolicy
```

**Do not mix Artemis Core/JMS client URLs with ActiveMQ Classic `failover:(...)`.** Syntax and failover/topology handling differ.

### 7.2. Client Broker Switching Does Not Move Pending Messages

If a producer sends to A and A crashes, reconnecting the client to B only allows **new commands** to proceed (if configured). Persistent messages still sitting in A's journal **do not appear on B** merely because the client changed endpoints.

Distinguish three operations:

1. **Reconnection:** switching the socket/session endpoint.
2. **Message load balancing:** forwarding a message between active brokers while the source node is alive and a cluster bridge exists.
3. **HA failover:** a backup holding a copy of a primary's state taking over when the primary dies.

When `send`/`commit` drops mid-call, the application must handle **unknown outcomes**, retrying with the same `eventId` and idempotent consumers. Never collapse these into "the client auto-recovers so no duplicates or losses occur."

## 8. Java JMS Example: Send to A, Receive from B

To prove **broker-side forwarding** rather than client-side balancing, the first test uses **two factories pinned to two brokers**. Using a multi-endpoint URL upfront would obscure whether B received the message via direct client connection or cluster bridge.

### 8.1. Producer Pinned to A

Example using **Jakarta Messaging** (`jakarta.jms`) and the Artemis JMS client suitable for Spring Boot 3/Jakarta. For legacy `javax.jms` clients, swap both artifact and imports without mixing.

```java
import jakarta.jms.Connection;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSException;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ClusterOrderPublisher {

    public static void sendToA(String eventId, String orderId)
            throws JMSException {

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

        try (Connection conn = factory.createConnection()) {
            Session session = conn.createSession(
                true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("orders.work");
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    TextMessage msg = session.createTextMessage(orderId);
                    msg.setStringProperty("eventId", eventId);
                    msg.setStringProperty("region", "VN");

                    producer.send(msg);
                    session.commit();
                    System.out.println("Committed to broker A: " + eventId);
                } catch (JMSException | RuntimeException failure) {
                    try {
                        session.rollback();
                    } catch (JMSException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                    throw failure;
                } finally {
                    producer.close();
                }
            } finally {
                session.close();
            }
        }
    }
}
```

`JMS MessageProducer.send`/`Session.commit` does not guarantee the consumer finished business work. When broker A has `ON_DEMAND` and node B has a matching consumer, the cluster can forward messages from A to B.

### 8.2. Consumer Pinned to B

```java
import jakarta.jms.Connection;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ClusterOrderWorker {

    public static void receiveFromB() throws JMSException {
        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory("tcp://127.0.0.1:61617");

        try (Connection conn = factory.createConnection()) {
            Session session = conn.createSession(
                true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("orders.work");
                MessageConsumer consumer = session.createConsumer(queue);
                try {
                    conn.start();

                    Message msg = consumer.receive(15_000L);
                    if (msg == null) {
                        System.out.println("No matching message on B");
                        return;
                    }

                    try {
                        String eventId =
                            msg.getStringProperty("eventId");
                        String orderId =
                            ((TextMessage) msg).getText();

                        System.out.printf(
                            "Received on B: eventId=%s orderId=%s%n",
                            eventId, orderId);

                        // Production: run idempotent DB work before JMS commit.
                        session.commit();
                    } catch (JMSException | RuntimeException failure) {
                        try {
                            session.rollback();
                        } catch (JMSException rollbackFailure) {
                            failure.addSuppressed(rollbackFailure);
                        }
                        throw failure;
                    }
                } finally {
                    consumer.close();
                }
            } finally {
                session.close();
            }
        }
    }
}
```

**Execution order:**

1. Start A/B/C and verify Core cluster topology is stable.
2. Provision queue `orders.work` on all three nodes per section 3.
3. Run `ClusterOrderWorker.receiveFromB()` first so consumer B registers demand.
4. Call `ClusterOrderPublisher.sendToA("evt-42","ORD-42")`.
5. Observe B receiving the message while the producer **only connected via TCP to A**.
6. If B does not receive, check topology, matching queue, consumer demand, selector, cluster-covered addresses, and inter-broker credentials.

Verify A→B with fixed-endpoint clients first, then compare against the multi-endpoint factory in section 7.

## 9. Ordering, Message Groups, Backpressure, and Rate Limits

Clustering boosts load-sharing capacity but adds network hops and concurrency:

- **Send order** from one producer does not mean **business completion order** across three brokers.
- `ON_DEMAND` can shift routing between B/C as demand changes.
- `STRICT` can place messages on nodes lacking consumers and create backlogs.
- Redistributor can move waiting messages to another node after a delay.
- Prefetch/consumer windows, multiple consumers, and rollback/redelivery can yield non-FIFO cluster-wide completion.

### 9.1. Message Grouping

If all updates for an `orderId` must be processed sequentially, examine `JMSXGroupID` and the grouping/handler mechanisms Artemis supports for clusters; verify group ownership, failover, and consumer disconnects.

```java
msg.setStringProperty("JMSXGroupID", "ORDER-" + orderId);
```

However, **setting `JMSXGroupID` alone is not enough to assert every message in a group preserves exact order across multiple nodes under every failover scenario**. Configure a cluster grouping handler if centralized grouping is required, and test explicitly. At the DB, use `aggregateVersion`/optimistic locking to reject stale updates.

### 9.2. Store-and-Forward Has Overhead

An A→B message incurs:

```text
Producer -> A (routing + local handling)
               -> internal cluster bridge
               -> B (remote queue, consumer)
               -> consumer ack / transaction
```

Extra cost can include network RTT, broker journal I/O, internal store-and-forward queues, and flow control. When producer and matching consumer are on the **same node**, local routing usually costs less than forcing messages to another broker.

Do not pick `STRICT` merely because "round-robin sounds more balanced"; optimize **throughput, broker disk usage, backlog age, and end-to-end latency**, not just message count symmetry.

### 9.3. Cluster-Wide Capacity Is Not Simple Addition

Three brokers each handling 10,000 messages/s in isolation **does not guarantee** the cluster handles 30,000 messages/s:

- Producers connect only to A, forcing A to forward heavily over the network.
- Consumers concentrate on B/C, skewing demand or selectors.
- Internal bridge/window limits and link bandwidth bottlenecks.
- Storage/journal fsync on target nodes.
- Excessive cluster topology notifications/redistribution.
- A business queue demanding strict ordering that prevents parallelism.

Measure end-to-end, and balance client connections before relying on cluster bridges to fix skewed producer/consumer nodes.

## 10. Technical Knobs to Understand Before Tuning

| Option | Location | Purpose | Warning |
|---|---|---|---|
| `<address>` | `cluster-connection` | Address prefix filter routed by cluster | Do not use `address-settings` wildcards |
| `<connector-ref>` | `cluster-connection` | Advertised **local** connector | Wrong hostname makes topology unreachable |
| `<static-connectors>` | Cluster connection | Bootstrap peers | Does not restrict topology unless explicitly configured |
| `<discovery-group-ref>` | Cluster connection | Bootstrap via discovery | UDP/JGroups must be secured |
| `message-load-balancing` | Cluster connection | Initial forwarding mode | `ON_DEMAND` ≠ `STRICT` |
| `max-hops` | Cluster connection | Bounds nodes reachable via topology hops | Does not enable redistribution |
| `use-duplicate-detection` | Cluster connection | Internal bridge resend protection | Does not replace DB idempotency |
| `initial-connect-attempts` | Cluster connection | Initial peer discovery retries | `-1` does not fix missing permissions/connectivity |
| `reconnect-attempts` | Cluster connection | Retries when inter-broker link drops | Does not replicate messages when a node dies |
| `redistribution-delay` | `address-setting` | Delay before moving locally queued messages lacking matching consumers | `-1` disables; requires compatible mode |
| `useTopologyForLoadBalancing` | **Client URI** | Choose dynamic topology vs. static list for client | Does not replace server message routing |
| `connectionLoadBalancingPolicyClassName` | **Client URI** | Policy choosing broker for connection/session | Does not imply HA takeover |
| `cluster-user/password` | Broker | Inter-broker authentication | Separate from service JMS user/password |

### 10.1. `max-hops` in a Ring/Chain

In an A–B–C topology where A **does not connect directly** to C, `max-hops=1` on A will not extend candidates to nodes beyond one hop. If forwarding to C is required, configure topology and `max-hops` appropriately on relevant cluster connections.

In the full-mesh lab A/B/C already has direct links, so `max-hops=1` suffices. Raising it to 2 is rarely the right fix for **missing consumer demand**, **nonexistent queues**, or **disabled redistribution**.

### 10.2. Overlapping Configuration Pitfall

Avoid letting two cluster connections route the same `orders.` prefix unless you deliberately intend messages to traverse two bridge sets. When multiple clusters are needed, use disjoint prefixes and Artemis-supported exclusions, then test duplicates/redistribution under load.

## 11. Observing the Cluster: Seeing a Node Differs from Having Queue Demand

A clustering dashboard should separate at least four layers:

| Layer | Observation | Meaning When Failing |
|---|---|---|
| **Broker discovery** | Node IDs, advertised connectors, topology members | Missing node or wrong advertised address |
| **Cluster link** | Cluster connection / bridge state, auth errors, reconnects | Cannot forward despite seeing peer |
| **Binding/demand** | Same-named queue per node, consumer counts, selectors | No matching destination to route to |
| **Routing/redistribution** | Local vs. forwarded enqueues, internal SF queues, redistribution events | Messages stuck locally or network congested |
| **Business** | `eventId`, processing/ack, DB side effects, latency | Business logic duplicated or slow despite healthy cluster |

**Do not conclude "all three nodes are connected" means messages are evenly balanced.** Matching queues and consumer selectors govern many forwarding paths.

### 11.1. Per-Message Log Checklist

```text
eventId=evt-42
producerConnectedBroker=A
sourceAddress=orders.work
sourceQueue=orders.work
matchingConsumersOnA=0
matchingConsumersOnB=1
matchingConsumersOnC=0
messageLoadBalancing=ON_DEMAND
clusterBridge=A->B
consumerBroker=B
businessOutcome=COMMITTED
```

These are **custom-designed observation fields**, not a single default log automatically emitted by Artemis. You can gather pieces from broker management/JMX, application tracing, and broker logs depending on version.

### 11.2. How to Measure "Load Balancing" Properly

Run 3 independent test suites:

1. **Server message distribution:** producer **pinned to A**, consumers on B/C; measure per-node queue/message counts.
2. **Client connection distribution:** many JMS connections from one multi-endpoint factory; measure socket/connection counts per node, **never using message counts as proof**.
3. **HA recovery:** kill a node holding pending messages; verify **whether real backup/state replication exists**. Never count this as a load-balancing test.

Separate measurements prevent mistaking "client connected to B" for broker A forwarding messages across the cluster.

## 12. Controlled Hands-On Lab Suite

Run everything on **isolated Artemis staging**, three brokers with separate data directories. Create queue `orders.work` on every node, use persistent messages with unique `eventId`, and enable metrics/management to count queue depths, consumers, and cluster links. Never run stress or network-partition tests in production.

### Exercise A — Prove Cluster Connection Enables A→B Movement

1. Disable/remove cluster connections on lab A/B (keep matching queue names).
2. Producer sends `evt-A1` to A; consumer connects only to B.
3. Verify message remains pending on A, and B receives nothing.
4. Enable `ON_DEMAND` cluster connections and restart the lab per procedure.
5. Send a **new message** `evt-A2` to A while B already has a consumer.

**PASS:** `evt-A2` reaches B, proving Core cluster forwarding. Moving pre-existing `evt-A1` requires redistribution; enabling a cluster connection alone does not automatically drain prior backlog off A.

### Exercise B — `ON_DEMAND` with Matching/Non-Matching Consumers

1. A has no consumer, B has consumer selector `region='VN'`, C has no consumer.
2. Send one `region='VN'` message and one `region='SG'` message to A.
3. Watch queue pending and routing across A/B/C.
4. Add a consumer with selector `region='SG'` on C.
5. Enable `redistribution-delay=0` specifically in a backlog test; observe waiting messages moving.

**PASS:** understands `ON_DEMAND` relies on **selector matches**, not mere consumer counts.

### Exercise C — Comparing `STRICT` and `ON_DEMAND`

1. Matching queues exist on A/B/C; only B has a consumer.
2. Send a batch of 30 messages under `ON_DEMAND`, committing per message or in an explicit transaction.
3. Reset the test queue per runbook; switch to `STRICT` and run another batch.
4. Count queue depths per node and messages sitting without consumers.
5. Enable redistribution in a separate test if needed; check if backlog drains.

**PASS:** under `STRICT`, messages can sit on A/C despite B having consumers; `ON_DEMAND` favors nodes with matching demand. Exact round-robin ratios are not required.

### Exercise D — Distinguishing `OFF` and `OFF_WITH_REDISTRIBUTION`

1. Producer pinned to A, consumer only on B; configure `redistribution-delay=1000` ms.
2. Under `OFF`, send 10 messages and confirm A keeps them locally.
3. Reset test; under `OFF_WITH_REDISTRIBUTION`, send 10 messages to A.
4. Observe messages initially landing on A and then moving to B after the delay.
5. If results differ from expected, check matching queues/demand, delay, inter-broker links, and version.

**PASS:** neither mode initial-forwards, yet **only one permits redistribution** when conditions match.

### Exercise E — Learning Topology via Static Connectors

1. A knows only B in its bootstrap list; B links to C.
2. Observe the node topology A learns after connecting to B.
3. Test `max-hops=1` and then `max-hops=2` in a controlled chain/ring.
4. Set `allow-direct-connections-only=true` on static connectors in a separate test if link restriction is needed.
5. Check which nodes become eligible to receive forwarded messages per hop limit.

**PASS:** does not confuse the number of **initial connectors** with the number of discoverable cluster nodes or eligible balancing hops.

### Exercise F — Dynamic Discovery: Blocking and Reopening UDP

1. On a trusted lab network, enable permitted discovery and configure broadcast/discovery groups.
2. Block the UDP multicast group/port in the test environment.
3. Observe cluster bootstrap failing or incomplete topology.
4. Reopen multicast and verify peers are discovered.
5. Compare against static connectors to choose a production approach.

**PASS:** understands UDP discovery requires network path and security controls; never uses blind auto-discovery in untrusted networks.

### Exercise G — Client Balancing vs. Broker Balancing

1. Use fixed-A producer and fixed-B consumer: confirm message forwarding A→B.
2. Use a multi-endpoint factory with `useTopologyForLoadBalancing=false`, opening multiple connections/sessions.
3. Count connections per node and compare against forwarded message counts.
4. Switch broker `message-load-balancing=OFF` while keeping the client factory unchanged.
5. Compare outcomes: connections may still distribute across nodes, yet the broker stops initial-forwarding.

**PASS:** proves client connection policy and server message routing operate independently.

### Exercise H — Dead Node with Messages Remaining in Local Journal

1. Enable cluster routing **without** HA replication.
2. Send persistent messages kept in node A's queue, unconsumed/un-ACKed.
3. Crash node A in staging; let clients reconnect to B/C.
4. Check whether B/C automatically hold A's pending messages.
5. Recover A from **its exact data directory**, then read the messages.

**PASS:** recognizes cluster membership does not replicate journals; messages residing only on A do not transfer to other nodes after A dies. Never claim `RPO=0` for an active/active cluster solely via cluster connections.

### Report Template

| Case | Message Mode | Consumers | Redistribution | Expected Observation | Result |
|---|---|---|---|---|---|
| A1 | No cluster | B | Off | A holds pending | |
| A2 | ON_DEMAND | B | Off | A can forward to B | |
| B | ON_DEMAND | B filter VN | 0 after test | Only matching VN moves per demand | |
| C | STRICT | Only B | Off | Some messages may wait on A/C | |
| D1 | OFF | Only B | 1000ms | No forwarding | |
| D2 | OFF_WITH_REDISTRIBUTION | Only B | 1000ms | Local first, moves when needed | |
| F | UDP Discovery | Varies | Varies | Depends on multicast reachability | |
| G | Multi-endpoint client | B/C | Off | Connections and message routing measured separately | |
| H | Cluster without HA | B/C | Off | No automatic recovery of A's journal on B/C | |

Record **Artemis version, client artifact, broker node IDs, connector URLs, cluster config, queue/binding info, selectors, timestamps, `eventId` inventory, and broker logs**. Never conclude solely from `JMS receive(3000)==null`: the queue might be empty, messages awaiting forwarding, or consumers mismatching.

## 13. Troubleshooting by Real Symptoms

| Symptom | Possible Causes | Checks |
|---|---|---|
| A/B/C all running, no cluster formed | Wrong `cluster-user/password`, `connector-ref`, firewall, Core acceptor, duplicate node IDs | Cluster logs, peer connections, journal directories |
| Broker sees peer, does not forward messages | `<address>` prefix mismatch, `OFF`, missing same-named queue, selector mismatch | Cluster connection policy, bindings, consumer counts |
| `STRICT` still does not send to C | C lacks a **same-named** queue or invalid link/topology | Queue definitions, hops, bridge status |
| `ON_DEMAND` with consumer on B receives nothing | Consumer selector mismatch; message local with redistributor disabled | Selectors, message properties, `redistribution-delay` |
| A still has pending after consumer moved to B | Messages routed earlier, redistribution not enabled | `redistribution-delay`, `ON_DEMAND`/`OFF_WITH_REDISTRIBUTION` |
| Redistributor does not run even with `delay=0` | Balancing mode `OFF`/`STRICT` or no matching consumer | Mode, demand, `address-setting` match |
| Broadcasts received from unknown node | Unauthenticated UDP discovery | Disable unprotected discovery; use static/JGroups `AUTH`/TLS |
| Discovery inactive despite XML groups | Discovery feature disabled, UDP multicast blocked | System property, group addr/port, firewall |
| Client connects to "wrong node" | Client round-robin policy, dynamic topology, or static URI config | Client factory URI, policy, topology, broker conn counts |
| Client reconnects, queue messages on A missing | Cluster lacks replication/HA | Check A's data dir/HA policy; do not assume lost due to client switch |
| Internal store-and-forward backlog grows | Remote broker/bridge error, target slow/disk full | SF queues, flow control, bridge reconnect metrics |
| Throughput lower than single broker | Network forwarding hops, skewed consumer demand, storage bottleneck | Benchmark client balance vs. message balance, disk/network |
| Client sends duplicates after network timeout | Unknown commit outcome; producer retries new event | Keep `eventId`, duplicate detection, and DB idempotency |
| Clustered consumers get wrong order | Multi-node routing, selectors, prefetch, redistributor, rollbacks | DB sequence/version, grouping policy |
| Nodes B/C share identical node ID | Cloned journal/data directories | Provision fresh instances with separate storage; never copy active data |

## 14. Production Checklist and References

### Checklist

- [ ] Each Artemis node uses **its own data directory/node ID**; never clone an active broker's journal.
- [ ] Cluster connectors advertise hostnames/ports **reachable by peers and clients**.
- [ ] `cluster-user/password`, TLS, and inter-broker ACLs/firewalls are protected independently.
- [ ] `<address>` in cluster connections is treated as a **prefix**, not confused with `address-settings` wildcards.
- [ ] Every broker has matching queues/routing types for messages to be distributed.
- [ ] Selected and tested `ON_DEMAND`/`STRICT`/`OFF`/`OFF_WITH_REDISTRIBUTION` per consumer needs.
- [ ] If rescuing backlog from consumerless nodes, enable `redistribution-delay` explicitly with a compatible mode.
- [ ] Static connectors or discovery groups chosen for network constraints; UDP/JGroups discovery security-controlled.
- [ ] Monitoring covers broker topology, inter-broker link health, matching bindings, and consumer demand.
- [ ] Client connection load balancing and broker message load balancing configured/measured **separately**.
- [ ] Do not confuse cluster forwarding with HA replication or surviving a dead node's journal.
- [ ] Choose `max-hops` to fit actual topology, rather than raising it blindly to fix selector/queue issues.
- [ ] `use-duplicate-detection` and business `eventId` applied intentionally; consumers remain idempotent.
- [ ] Per-aggregate ordering tested across multiple nodes, redistribution, and worker restarts.
- [ ] Tested link drops, node restarts, backlog/consumer migration, forwarding delays, and connection reconnects.
- [ ] Runbooks exist for stuck internal SF queues, duplicate node IDs, discovery injection, or data stranded on a down broker.

### Official Sources

1. [Apache ActiveMQ Artemis — Clusters](https://artemis.apache.org/components/artemis/documentation/latest/clusters.html): cluster connections, Core bridges, static/dynamic discovery, four message balancing modes, client policies, redistribution, and topology.
2. [Apache ActiveMQ Artemis — Configuring Transports](https://artemis.apache.org/components/artemis/documentation/latest/configuring-transports.html): Core acceptors/connectors, advertised endpoints, and transport options.
3. [Apache ActiveMQ Artemis — Configuration Reference](https://artemis.apache.org/components/artemis/documentation/latest/configuration-index.html): `cluster-connection` options, retries, and hop counts.
4. [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): ANYCAST/MULTICAST and how addresses/queues affect routing.
5. [Apache ActiveMQ Artemis — Duplicate Detection](https://artemis.apache.org/components/artemis/documentation/latest/duplicate-detection.html): duplicate IDs in brokers/bridges.
6. [Apache ActiveMQ Artemis — High Availability and Failover](https://artemis.apache.org/components/artemis/documentation/latest/ha.html): replication/shared-store as a capability **distinct from** cluster connections.
7. [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/3.1/): JMS send/receive, acknowledgment, and transactions.

> **Key takeaway:** `<cluster-connection>` joins **active Artemis brokers** and enables **message load balancing** across local queues when matching addresses/queues/consumer demand satisfy policy. `static-connectors` or `discovery-group-ref` only handle **initial peer discovery**; `message-load-balancing` governs **initial forwarding**; `redistribution-delay` moves **messages sitting on a node that no longer has matching consumers**. JMS client broker selection is a separate decision, and data needing to survive node death requires **dedicated HA replication/shared-store**. Never treat a multi-node cluster as a single physical queue or automatic journal replica.
