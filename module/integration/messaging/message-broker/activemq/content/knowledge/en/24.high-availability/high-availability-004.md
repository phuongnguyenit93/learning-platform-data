# Artemis Primary/Backup with Replication

> **Chapter:** High Availability  
> **Scope:** Apache ActiveMQ **Artemis**, `<ha-policy><replication>` configuration on the broker; JMS clients using Artemis Core/JMS for failover. This lesson does not substitute ActiveMQ Classic master/slave syntax or shared-store for replication.  
> **Objective:** Configure two storage-independent brokers into a primary/backup pair, explain initial synchronization and takeover, implement split-brain protection, configure client failover, analyze commit outcomes, and test failover/failback with concrete metrics.

## 1. A Queue Must Keep Serving When the Primary Stops

Suppose `Order API` sends `OrderCreated` commands to queue `orders.commands`. The primary broker holds the journal and messages not yet confirmed by consumers. If the machine running the primary suddenly loses power, the system needs **another broker with a copy of the data** to resume serving without losing durably recorded work.

Artemis **replication HA** creates a pair:

- **Primary:** normally the active broker, accepting clients, writing to its journal, and transmitting required storage state to the backup.
- **Backup:** initially **passive**, has its **own** data directory, receives replication, and waits for permission to become active.
- **Failover:** a ready backup is permitted to **activate** after primary failure; HA-capable Core/JMS clients reconnect.
- **Failback:** when the old primary recovers, a coordinated procedure can hand responsibility back from the active backup to the old primary, **after data has been synchronized back**.

```mermaid
flowchart LR
    P["Order API / JMS producer"] -->|"send/commit"| A["Primary broker<br/>ACTIVE"]
    A -->|"replication: journal,<br/>bindings, paging, large data"| B["Backup broker<br/>PASSIVE"]
    A -->|"dispatch"| C["Order Worker / JMS consumer"]
    B -. "activate if eligible" .-> ACT["New active broker<br/>after failover"]
    P -. "client reconnect" .-> ACT
    ACT -. "dispatch after recovery" .-> C
```

**Three concepts that must not be mixed:**

1. **Replicated**: the necessary data has been synced to the backup per protocol and storage policy.
2. **Ready for takeover**: the backup has completed initial synchronization and meets coordination requirements to activate.
3. **Client recovered**: the application has reconnected and in-flight JMS/transaction operations have been resolved or safely retried.

A running backup process **does not mean** the backup has finished syncing; an activated backup **does not mean** all producer/consumer in-flight operations were committed.

## 2. How Replication Differs from Shared-Store, Clustering, and Load Balancing

| Artemis Mechanism | Where Does Data Live? | When a Broker Fails | Points to Note |
|---|---|---|---|
| **Replication primary/backup** | Each broker has its **own data directory**; data is transmitted over the network | Eligible backup can activate with synced data | Requires cluster discovery and split-brain protection; backup needs initial sync |
| **Shared-store primary/backup** | Both brokers access a single shared storage | Backup acquires lock and reads same journal when primary loses ownership | Depends on storage/lock infrastructure; does not use `replication` |
| **Multi-active broker cluster** | Each active broker manages its own queues/data | Can balance/redistribute per cluster policy | **Cluster connection does not automatically create HA replicas for every queue** |
| **JMS client failover** | Creates no broker replicas | Client switches endpoints when active broker changes | Does not automatically recover all in-progress transactions |

In a replication environment, **cluster configuration is required** so primary and backup discover each other and update topology. However, **having a cluster connection does not mean HA is configured**: you must have `<ha-policy><replication><primary/>` and `<backup/>`, plus an appropriate coordination mechanism.

### 2.1. Terminology in Older Docs

Older Artemis docs sometimes use `live/backup` or `master/slave`; modern docs use **`primary/backup`**, and modern XML config uses `<primary>`, `<backup>`. Do not copy `<master>`/`<slave>` from old releases or ActiveMQ Classic configs into modern Artemis without checking the version-specific schema.

### 2.2. Only Properly Persisted Data Has Recovery Guarantees

Not all JVM state on the primary is received by the backup:

- **PERSISTENT** messages that have committed and been properly journaled/replicated fall under durable recovery goals.
- `NON_PERSISTENT` messages, unreceived requests, unconfirmed buffers, and incomplete Session states do **not** have the same guarantee.
- Connection state, in-flight sends/acks, and consumer thread state are **not cloned identically** to resume an interrupted transaction as if nothing happened.
- Deployment configuration (`broker.xml`, users/roles, TLS certificates, plugin JARs, acceptors, cluster credentials) must be synchronized via **deployment management**; do not expect replication to copy configuration files.

**The goal of replication HA is restoring service and durable data**, not enforcing business-level exactly-once execution.

## 3. Prerequisites Before Starting Both Nodes

The lab example uses two Artemis **broker instances** and two ports:

| Property | Primary | Backup |
|---|---|---|
| Logical instance | `orders-primary` | `orders-backup` |
| Local broker endpoint | `127.0.0.1:61616` | `127.0.0.1:61617` |
| Connector name | `orders-p` | `orders-b` |
| Cluster connection name | `orders-ha-cluster` | `orders-ha-cluster` |
| Replication `group-name` | `orders-ha-group` | `orders-ha-group` |
| Data directory | `/lab/artemis-primary/data` | `/lab/artemis-backup/data` |
| HA policy | `replication/primary` | `replication/backup` |
| Steady state | **active** | **passive and in-sync** |

**This is a single-host lab, not a production HA architecture:** shared power, OS, NIC, and disk can take down both nodes simultaneously. Production must separate failure domains; endpoints in `<connectors>` must be addresses **actually reachable by peers and clients**, never defaulting to `127.0.0.1`.

### 3.1. Do Not Share the Data Directory

Replication uses **shared-nothing storage**:

```text
orders-primary/
    etc/broker.xml
    data/             <-- used only by primary

orders-backup/
    etc/broker.xml
    data/             <-- used only by backup
```

Do not mount the same journal/pages/large-messages/bindings path onto both nodes; that would be a broken shared-store setup. Also do not manually copy a journal from another instance into an active backup: let Artemis perform initial sync/recovery to preserve node identity consistency.

### 3.2. Infrastructure Prerequisites

- Both nodes run **compatible** Artemis versions with matching destination/routing, persistence/security, and cluster credentials.
- Each broker has a **unique** advertised connector and an acceptor listening on the right port/host.
- Firewalls permit node-to-node and client-to-active paths, with valid TLS/credentials on cluster connections if enabled.
- Disk has sufficient space for journal, bindings, paging, large messages, and initial replication data.
- Clocks are synchronized; logs/metrics include node name, node ID, role, and state transition timestamps.
- A **reliably operated** quorum/lock manager is present if automatic failover across failure domains is planned.

**Activation authority** must be explicitly decided. Configuring two brokers with replication without a split-brain resolution mechanism is a **mechanism test**, not an acceptable production design.

## 4. Minimal `broker.xml` Lab Configuration: Primary

These are **fragments belonging inside `<core>`** of the primary instance, not a complete `broker.xml`. Preserve namespaces, broker settings, security, management, and other instance sections. Connector names and HA group names must match exactly between both nodes.

```xml
<!-- PRIMARY: etc/broker.xml, inside <core> -->
<persistence-enabled>true</persistence-enabled>

<!-- Both nodes persist durable state on separate storage. -->
<journal-sync-transactional>true</journal-sync-transactional>
<journal-sync-non-transactional>true</journal-sync-non-transactional>

<connectors>
    <connector name="orders-p">tcp://127.0.0.1:61616</connector>
    <connector name="orders-b">tcp://127.0.0.1:61617</connector>
</connectors>

<acceptors>
    <acceptor name="orders-acceptor">tcp://127.0.0.1:61616?protocols=CORE</acceptor>
</acceptors>

<cluster-user>orders-ha-cluster-user</cluster-user>
<cluster-password>REPLACE_WITH_SAME_CLUSTER_SECRET</cluster-password>

<cluster-connections>
    <cluster-connection name="orders-ha-cluster">
        <address/>
        <connector-ref>orders-p</connector-ref>
        <retry-interval>500</retry-interval>
        <reconnect-attempts>-1</reconnect-attempts>
        <static-connectors>
            <connector-ref>orders-b</connector-ref>
        </static-connectors>
    </cluster-connection>
</cluster-connections>

<ha-policy>
    <replication>
        <primary>
            <group-name>orders-ha-group</group-name>
            <cluster-name>orders-ha-cluster</cluster-name>
            <check-for-active-server>true</check-for-active-server>
        </primary>
    </replication>
</ha-policy>

<addresses>
    <address name="orders.commands">
        <anycast>
            <queue name="orders.commands" durable="true"/>
        </anycast>
    </address>
</addresses>
```

**Explanation of key settings:**

- `persistence-enabled=true` and journal sync: required for durability goals, yet **do not replace replication/quorum**.
- `orders-p`: the primary address **advertised via cluster topology**; must be reachable by both clients and peers.
- `cluster-connection name="orders-ha-cluster"`: topology for locating backup/primary; `cluster-name` references this exact cluster connection name.
- `group-name="orders-ha-group"`: restricts backup pairing to primaries in the same group; not a queue address or permission.
- `check-for-active-server=true`: **critical with quorum voting replication when an old primary restarts**; checks for an active node with its own node ID before deciding to operate, preventing serving stale data concurrently.
- `orders.commands`: example durable queue. Message data must also be persistent/committed to expect crash survival.

**Security note:** `REPLACE_WITH_SAME_CLUSTER_SECRET` is a placeholder, **not an automatic secret-lookup syntax**. Inject via secret management/instance provisioning; never commit real passwords to Git. In production, use TLS transport and proper security roles.

## 5. Minimal `broker.xml` Lab Configuration: Backup

On the backup instance, use its own connector as `connector-ref`, while both brokers share the same `group-name` and `cluster-name`:

```xml
<!-- BACKUP: etc/broker.xml, inside <core> -->
<persistence-enabled>true</persistence-enabled>
<journal-sync-transactional>true</journal-sync-transactional>
<journal-sync-non-transactional>true</journal-sync-non-transactional>

<connectors>
    <connector name="orders-b">tcp://127.0.0.1:61617</connector>
    <connector name="orders-p">tcp://127.0.0.1:61616</connector>
</connectors>

<acceptors>
    <acceptor name="orders-acceptor">tcp://127.0.0.1:61617?protocols=CORE</acceptor>
</acceptors>

<cluster-user>orders-ha-cluster-user</cluster-user>
<cluster-password>REPLACE_WITH_SAME_CLUSTER_SECRET</cluster-password>

<cluster-connections>
    <cluster-connection name="orders-ha-cluster">
        <address/>
        <connector-ref>orders-b</connector-ref>
        <retry-interval>500</retry-interval>
        <reconnect-attempts>-1</reconnect-attempts>
        <static-connectors>
            <connector-ref>orders-p</connector-ref>
        </static-connectors>
    </cluster-connection>
</cluster-connections>

<ha-policy>
    <replication>
        <backup>
            <group-name>orders-ha-group</group-name>
            <cluster-name>orders-ha-cluster</cluster-name>
            <allow-failback>true</allow-failback>
        </backup>
    </replication>
</ha-policy>

<addresses>
    <address name="orders.commands">
        <anycast>
            <queue name="orders.commands" durable="true"/>
        </anycast>
    </address>
</addresses>
```

**Upon successful startup:**

1. Primary is active and accepts JMS clients.
2. Backup pairs via `group-name` and topology; it is **not active** during this stage.
3. Backup synchronizes data from primary and becomes **eligible for takeover**.
4. While primary remains active, backup does not concurrently accept clients as an independent active for the same logical broker.
5. If primary dies and the coordination mechanism allows it, backup can activate.

`allow-failback=true` expresses the intent that an activated backup will step down when the old primary recovers and is synchronized. It is **not** an instruction to kill the backup as soon as the primary process starts up. Failback has multiple phases and requires exact state confirmation.

### 5.1. Values That Must Match vs. Must Differ

| Must Match / Relate | Must Differ |
|---|---|
| `group-name` of the HA pair | Broker instance/data directories |
| `cluster-name` referencing the cluster connection | Acceptor ports/hosts on the same machine |
| Matching cluster user/password | Local `connector-ref` (`orders-p` vs. `orders-b`) |
| Compatible destination/routing/security policies | Connector address advertised for each node |
| Compatible versions/protocols | Logging/monitoring instance identity |

Never manually edit node IDs in the journal to make a backup "look like the primary". **Artemis manages logical broker identity** across pairing and failover; preserve data properly across restarts and failback.

### 5.2. Sample XML Snippets Are Not Enough for Split-Brain Safety

The blocks in sections 4–5 illustrate **replication/cluster topology**, not a production fencing mechanism. If node-to-node networking partitions, the primary may continue serving clients while the backup assumes the primary died. Choose an appropriate quorum or distributed lock manager before allowing **automatic activation** in environments with real data.

## 6. Initial Synchronization: Backup Online Does Not Mean Backup Ready

Unlike shared-store, a replication backup has **its own data directory** and must fetch a snapshot and ongoing changes from the primary.

```mermaid
sequenceDiagram
    participant P as Primary ACTIVE
    participant B as Backup PASSIVE
    participant S as Backup storage
    P->>B: Cluster discovery / HA pairing
    P->>B: Initial replication data transfer
    B->>S: Journal, bindings, page, large-message state
    loop While producer keeps sending
        P->>B: Replicate additional durable changes
        B->>S: Persist new state
    end
    P->>B: Final synchronization handshake
    B-->>P: Sync complete
    Note over P,B: Backup is now eligible for takeover
```

**Stages to monitor:**

| Stage | Can Backup Immediately Replace Primary? | Reason |
|---|---|---|
| Not yet connected to primary | **No** | Unknown whether copy is up to date |
| Copying initial journal/page/large data | **Unsafe** | State may be incomplete |
| Final sync handshake | **Wait for completion** | Must ensure backup received trailing data |
| In-sync and HA pair healthy | **Potentially**, depending on coordination/fencing | Backup has full data and activation eligibility |
| Replication link lost while primary is active | **Never arbitrarily** | Split-brain risk |

During initial sync, most operations can run concurrently with live traffic. However, the **final synchronization handshake** has a brief phase that can block journal operations. `initial-replication-sync-timeout` bounds how long to wait for this step; modern Artemis docs list a default around **30,000 ms**. Tune after measuring snapshot size, replication bandwidth, and journal latency—do not set an arbitrarily huge value to mask network issues.

### 6.1. Sizing Initial Sync

Key factors:

- Volume of journal + bindings + paging + large messages to recover.
- Effective bandwidth, RTT, and congestion between the two brokers.
- Volume of new writes generated **during** the initial copy.
- Disk throughput and latency on both primary and backup.
- Tail duration of final sync and standby readiness window.

If 50 GiB of data must copy over a 100 MiB/s effective link, raw copy alone takes **several minutes**, excluding metadata, live journal churn, disk I/O, and the final handshake. Do not use "backup process started" as readiness; monitor **in-sync/pairing status**.

### 6.2. Why Might a Backup Wait Forever If It Cannot Find the Primary?

A replication backup **lacks a shared storage lock** to prove it holds the latest data. Unlike a shared-store backup, it **must not unilaterally activate solely because it cannot reach the primary** when no safe pairing history exists. In some manual recovery cases, administrators must verify which node has the newest data before changing roles/config per runbook.

Never hurriedly edit XML to boot an old backup as primary in production: you risk serving stale data or causing lost/duplicate message processing.

## 7. Split-Brain: Why Two Brokers Alone Are Insufficient for Safe Quorum Voting

**Split-brain** occurs when two brokers simultaneously serve **the same logical broker identity/dataset** when only one must be active.

```mermaid
flowchart TB
    A["Primary ACTIVE<br/>network partition"] -. "Replication link broken" .- B["Backup PASSIVE"]
    A --> C1["Client group A<br/>keeps sending/receiving"]
    B --> Q{"Assumes primary died?"}
    Q -->|"Activates without fencing"| B2["Backup becomes ACTIVE"]
    B2 --> C2["Client group B<br/>sends/receives divergent data"]
    C1 --> R["Two concurrent writers<br/>duplicate / missing events"]
    C2 --> R
```

On the same queue `orders.commands`, each active can deliver the same durable message to different consumers. Both sides also accept **different new messages**, causing journal divergence. This is a **correctness** failure, not just failover latency.

### 7.1. Quorum Voting and Node Count

Artemis quorum voting relies on **other active brokers in the cluster** to act as witnesses when a replication link is lost. Per Artemis network-isolation documentation:

- **A single HA pair (two brokers)** lacks enough witnesses for quorum voting to function as production split-brain protection.
- **Two HA pairs** are also insufficient in the documented quorum-voting topology.
- **At least three HA pairs** are required in the documented quorum-voting cluster design for meaningful voting.

Do not treat `quorum-size=-1`, `vote-retries`, or `vote-on-replication-failure` as magic settings that allow **two independent brokers** to distinguish a crash from a network partition. With only one pair, you need an **independent coordinator/fencing mechanism** for a single source of active decision-making.

### 7.2. Quorum Voting and Primary Restart

In quorum voting, primary configures:

```xml
<ha-policy>
  <replication>
    <primary>
      <group-name>orders-ha-group</group-name>
      <cluster-name>orders-ha-cluster</cluster-name>
      <check-for-active-server>true</check-for-active-server>
    </primary>
  </replication>
</ha-policy>
```

`check-for-active-server=true` is **essential to consider when expecting failback from an active backup**. When the old primary restarts, it searches the topology for an active node holding its own node ID. Finding that the backup has taken over, it must not immediately open listeners and serve from its old journal; it coordinates sync for failback.

**Limitation:** under a partition where nodes cannot see each other, a check over cluster topology alone may still fail to prove no active exists on the other side. Hence quorum/fencing is an additional requirement, not replaced by a single Boolean.

### 7.3. Why Not Always Let the Backup Activate "for Higher Uptime"?

There is a trade-off between:

- **Availability:** keeping service up when the replication/network path breaks.
- **Consistency/safety:** never having two actives for the same logical broker.

You cannot guarantee both with only two nodes and no independent arbiter across arbitrary network partitions. In payment, order, and ledger systems, **preventing two sources of truth** usually takes precedence; an alerted outage is preferable to double-processing transactions.

## 8. Production: Using a Pluggable Lock Manager for a Single HA Pair

Artemis supports a **pluggable distributed lock manager** to decide which broker may be active. Documentation provides an implementation using **Apache ZooKeeper/Curator**. Unlike quorum voting that depends on other active brokers, the lock manager delegates coordination to an **independent authority**.

Conceptual deployment:

```mermaid
flowchart LR
    P["orders-primary"] --> Z["ZooKeeper ensemble<br/>quorum 3/5 members"]
    B["orders-backup"] --> Z
    Z --> L["Exclusive active lease/lock<br/>for logical broker"]
    L --> A["Only authorized broker<br/>becomes ACTIVE"]
```

### 8.1. Primary `ha-policy` Using ZooKeeper Manager

Under `<core>` of **primary `broker.xml`**, replace the lab `<ha-policy>` (never declare two policies):

```xml
<ha-policy>
  <replication>
    <primary>
      <group-name>orders-ha-group</group-name>
      <cluster-name>orders-ha-cluster</cluster-name>
      <manager>
        <class-name>org.apache.activemq.artemis.lockmanager.zookeeper.CuratorDistributedLockManager</class-name>
        <properties>
          <property key="connect-string"
                    value="zk1.internal:2181,zk2.internal:2181,zk3.internal:2181"/>
        </properties>
      </manager>
    </primary>
  </replication>
</ha-policy>
```

### 8.2. Backup Uses the **Same** Coordination Source

```xml
<ha-policy>
  <replication>
    <backup>
      <group-name>orders-ha-group</group-name>
      <cluster-name>orders-ha-cluster</cluster-name>
      <allow-failback>true</allow-failback>
      <manager>
        <class-name>org.apache.activemq.artemis.lockmanager.zookeeper.CuratorDistributedLockManager</class-name>
        <properties>
          <property key="connect-string"
                    value="zk1.internal:2181,zk2.internal:2181,zk3.internal:2181"/>
        </properties>
      </manager>
    </backup>
  </replication>
</ha-policy>
```

**Requirements for this example to be practical:**

1. ZooKeeper cluster is deployed with healthy quorum, broker-to-ZK connectivity, and proper ACLs/TLS/secrets.
2. Artemis broker has the **implementation plugin/required dependencies on its classpath** per version docs; do not assume every distribution bundles all Curator/ZK artifacts.
3. Both brokers share the **same lock/coordination domain** and compatible HA config; verify namespace/chroot, ZooKeeper ACLs, and broker identity.
4. Tune session/heartbeat/timeout values for real latency and JVM GC pause bounds; never set timeouts so low that brief GC causes lock loss.
5. Test network partitions **between brokers**, **broker-to-ZooKeeper**, and **ZooKeeper quorum loss**; do not only kill the primary process.
6. Only one broker is ACTIVE at any time; upon losing coordination rights, the broker must behave safely rather than continuing to serve stale data.

**Do not mix mechanisms:** `manager` is a different coordinator from `quorum-size`/`vote-on-replication-failure` used by quorum voting. Pick one documented, verified split-brain prevention approach for your topology.

### 8.3. Failover Behavior When ZooKeeper Quorum Is Lost

A distributed lock manager prioritizes valid active ownership. If ZooKeeper quorum is lost, brokers may be prohibited from activating even while the backup is alive. This is a **safety-over-availability** trade-off and must be documented in SLAs/RTOs: the coordinator is a critical component of the HA system that needs monitoring and independent failure domains.

Do not try to "fix downtime" by disabling the lock manager during a partition. If manual recovery is required, determine **which node is genuinely active, which journal is newest, and whether fencing has revoked the old owner**.

## 9. Failover, Failback, and Primary Restart: Do Not Swap the Concepts

Illustrative timeline:

```text
T0: primary ACTIVE, backup PASSIVE and in-sync

T1: primary crashes
    -> replication link lost
    -> quorum/lock manager confirms takeover permitted

T2: backup ACTIVE
    -> JMS clients reconnect
    -> durable queues/messages served from backup

T3: old primary restarts
    -> checks node ID / active owner
    -> does not activate from stale journal
    -> old primary syncs new data from ACTIVE backup

T4: if allow-failback and conditions met
    -> coordinated handover of active role
    -> clients reconnect once more
```

### 9.1. Failover Is Not Failback

- **Failover:** active moves from old primary to backup after failure.
- **Failback:** active moves back to old primary after recovery, ensuring **new data on the backup is synced back**.
- **Backup restart:** restores only a passive instance; may require initial resynchronization.
- **Rolling maintenance:** may require scheduled service interruption and controlled switching, not treated as automatic crash failover.

`allow-failback=true` on the backup permits stepping down when the old primary seeks to take over. Many financial applications choose **no automatic failback** or restrict failback to maintenance windows to limit client reconnects; decide based on version and architecture.

### 9.2. Why Not Restart Both Brokers Simultaneously After an Outage?

After backup takeover, the old primary holds an **older** journal because the active backup may have processed additional messages. If both stop and restart in arbitrary order:

- You risk picking the wrong newest dataset.
- Messages already ACKed on the backup may reappear.
- Broken coordination may split the system into two actives.
- A runbook is needed to establish ownership and the **authoritative dataset**.

Never delete the losing node's data directory or force it active without reconciliation. Sometimes an instance must start passive and let Artemis resynchronize per administrative procedure.

### 9.3. Graceful Shutdown Differs from Crash

`failover-on-shutdown` in Artemis HA documentation is primarily described for **shared-store** or specific policies. **Do not copy a shared-store flag** into replication and assume the backup will take over upon a clean stop of the primary.

To test replication failover, simulate a controlled **process failure** on the test broker rather than simply running `artemis stop` and expecting the backup to activate. For production maintenance, follow the controlled failover/failback runbook for your specific implementation.

## 10. Artemis JMS Client: HA URL and Reconnection Behavior

Broker replication configuration is **half** of the HA flow. JMS clients must be able to identify the new active. For Artemis Core/JMS clients, a documented connection URI form is:

```text
(tcp://127.0.0.1:61616?name=orders-p,tcp://127.0.0.1:61617?name=orders-b)?ha=true&reconnectAttempts=-1
```

Meaning:

- Two initial connectors let the client locate a broker if the first endpoint fails.
- `name=orders-p` and `name=orders-b` **match the connector names** advertised by the broker cluster connection, helping the client map topology as needed.
- `ha=true` enables Artemis Core client HA/failover using broker-supplied topology.
- `reconnectAttempts=-1` requests unlimited reconnect attempts per provider capability; it **does not mean individual requests have bounded timeouts** or that downtime disappears.
- This URI only applies to **compatible Artemis clients/protocols**; AMQP/third-party clients need their own failover settings.

Production must use client-reachable hostnames/service addresses. If a broker advertises `127.0.0.1` from another VM, the client may receive the topology only to reconnect **to its own localhost** and fail.

### 10.1. Java Producer: Sending in a Transaction with a Stable Business ID

Example using the Artemis **Jakarta** JMS client (`jakarta.jms` API). Older Artemis/Spring stacks using `javax.jms` must choose the matching client artifact and imports—never mix namespaces.

```java
import jakarta.jms.Connection;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSException;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class HaOrderProducer {

    private static final String HA_URL =
        "(tcp://127.0.0.1:61616?name=orders-p," +
        "tcp://127.0.0.1:61617?name=orders-b)" +
        "?ha=true&reconnectAttempts=-1";

    public static void send(String eventId, String orderId)
            throws JMSException {

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(HA_URL);

        Connection connection = factory.createConnection();
        try {
            connection.setExceptionListener(error ->
                System.err.println("JMS connection event: " + error));

            Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("orders.commands");
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    TextMessage message =
                        session.createTextMessage(orderId);
                    message.setStringProperty("eventId", eventId);
                    message.setStringProperty("eventType", "OrderCreated");

                    // Artemis per-address duplicate detection cache.
                    // Keep the same ID when retrying the same business event.
                    message.setStringProperty("_AMQ_DUPL_ID", eventId);

                    producer.send(message);

                    // This is the JMS transaction boundary.
                    // If it fails during commit, outcome may be UNKNOWN.
                    session.commit();
                } catch (JMSException | RuntimeException failure) {
                    // Best-effort local cleanup only; rollback here does NOT
                    // prove broker did not commit if the reply was lost.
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
        } finally {
            connection.close();
        }
    }
}
```

This example focuses on **a single logical send**. It omits secrets/TLS, deadlines, pooling, and outbox. In production, manage `ConnectionFactory` as a singleton and Connections/Sessions per framework lifecycle rather than opening a socket per event. A single `Session` must never be shared concurrently across threads.

**Do not treat `Connection.setExceptionListener` as a signal that "the message was lost".** The listener receives transport/failover notifications even when the client successfully reconnects. At the commit boundary, record an `UNKNOWN` outcome if no explicit confirmation was received.

### 10.2. Consumer: Commit After Idempotent Business Effect

```java
import jakarta.jms.Connection;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.Queue;
import jakarta.jms.Session;

public final class HaOrderConsumer {

    // processOnce must enforce a DB unique constraint on eventId;
    // body implemented by the business application.
    public static void receiveOnce(
            org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory factory,
            java.util.function.BiConsumer<String, String> processOnce)
            throws JMSException {

        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("orders.commands");
                MessageConsumer consumer = session.createConsumer(queue);
                try {
                    connection.start();

                    Message m = consumer.receive(5_000L);
                    if (m == null) {
                        return;
                    }

                    try {
                        String eventId = m.getStringProperty("eventId");
                        String orderId = m.getBody(String.class);

                        // Idempotent DB transaction before JMS ACK.
                        processOnce.accept(eventId, orderId);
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
        } finally {
            connection.close();
        }
    }
}
```

The `processOnce` callback is a **business contract**: it must write the `eventId` key and side effect inside the **same DB transaction** so duplicate/redelivery never creates an order twice. Replication does not combine a JMS commit with a PostgreSQL commit.

In Spring applications, `@JmsListener` and listener containers manage Sessions/consumers/recovery automatically. Never pull the raw `Session` out of a listener container to ACK from another thread or mix two transaction ownership models.

## 11. Unknown Outcome on Failover: Replication Does Not Automatically Give Exactly-Once

A producer sends, and the primary crashes right at commit time:

```mermaid
sequenceDiagram
    participant C as JMS producer
    participant P as Primary
    participant B as Backup
    C->>P: send(evt-42), commit
    P->>B: replicate durable transaction records
    B-->>P: replication acknowledged
    Note over P: Commit may have already succeeded
    P--xC: Response lost due to primary crash
    C->>B: reconnect once backup is active
    Note over C: Uncertain whether evt-42 committed
    C->>B: retry evt-42 with same ID
    B-->>C: Duplicate detection / business dedupe
```

Both scenarios are plausible from the client's viewpoint:

- Broker **did not commit** before crash → must retry.
- Broker **did commit** but reply was lost → retry may create a **duplicate** without dedup safeguards.

This is the **uncertain commit outcome** problem, unsolvable by merely setting `reconnectAttempts` to `-1`.

### 11.1. Artemis Duplicate Detection Cache

Artemis provides a special property:

```java
message.setStringProperty("_AMQ_DUPL_ID", eventId);
```

The broker checks duplicate IDs per **address** within a **circular cache**. If the event was already accepted and its duplicate ID remains in the cache, the resent message can be dropped without re-routing. The cache is persisted by default per Artemis configuration, yet has **bounded size** and older IDs are overwritten as the cache wraps around.

Therefore:

- Keep `eventId` unchanged across every retry of the same business event.
- Treat `_AMQ_DUPL_ID` as a **broker-side protection layer**, not a permanent unique constraint.
- Consumers **still** need durable DB idempotency.
- If sending multiple messages in **one JMS transaction**, duplicate detection has transaction-level semantics; design batch/transaction IDs deliberately.
- Never infer from `JMSMessageID` that it represents a unique business event across republishes.

### 11.2. In-Flight Transactions When the Client Reconnects

The client may automatically recreate logical Sessions/Consumers after failover, yet **does not rebuild the full server Session state** of the old primary. When failover coincides with send/receive/commit:

- Blocking calls may unblock with a JMS exception.
- Uncommitted JMS transactions may roll back when the Session recovers.
- A transaction commit whose response is interrupted may be **UNKNOWN**.
- Acknowledgments not durably written can cause redelivery.
- Consumer side effects committed to DB prior to JMS ACK may re-execute if not idempotent.

Never use `Thread.sleep` and then "try committing again" on a Session whose state is unclear. Follow provider semantics, handle exceptions, and build a **retry unit** with a stable business ID.

## 12. Failover Should Not Alter Message or Destination Identity

If queue `orders.commands` is created/durable on the primary, the active replication backup must recover the required message state. When deploying, verify:

- The queue is actually an **ANYCAST** point-to-point command queue, not a MULTICAST Topic.
- `DeliveryMode.PERSISTENT` and producer commit succeeded through the Artemis client path.
- Journal/page/large-message state replicated cleanly; messages were not validly expired/acked/cleared.
- Users, roles, ACLs, TLS certs, and destination/security policies are **compatibly configured on both brokers**, since replication does not automatically sync non-storage configs.
- Broker connectors advertise names/hosts/ports matching the JMS URI `name=...` and reachability.
- Duplicate detection, DLQ/expiry addresses, and address settings are verified after takeover.

### 12.1. Messages ACKed Before Failover Will Not Remain in the Queue

If a consumer processed and JMS-committed/acked a message on the primary, that message **should** disappear from the pending queue. Seeing an empty queue after failover can be completely correct.

To test durability of sent messages, **stop consumers until failover finishes**, then read. To test redelivery/ack, use a separate test. Mixing both leads to the false conclusion that "replication lost messages".

### 12.2. Queue Topology After Failover

Artemis can auto-create addresses/queues per policy, yet in HA testing you should **provision queues via `broker.xml`/deployment** and inspect actual resources on both nodes. Never create arbitrary ad-hoc test queues and assume replication protects all broker resources.

If both brokers have inconsistent security/destination configurations, failover may succeed at the HA layer while **applications fail authorization/routing**.

## 13. Monitoring: Active, Passive, In-Sync, Failover, and Split-Brain

A useful monitoring table does not stop at `broker process up`:

| Layer | Signals to Watch | Alert Conditions |
|---|---|---|
| **HA role** | Broker active/passive, node ID, HA pair membership | Two actives for the same logical broker, or zero actives |
| **Replication** | Backup pairing, initial sync progress/completion, replication link health | Backup alive but not in-sync for too long |
| **Coordination** | Quorum vote/manager lock, ZooKeeper session and quorum | Lock lost, session churn, no-quorum |
| **Storage** | Journal write/sync latency, disk free, paging/large files, I/O errors | Backup falling behind, disk exhaustion risk |
| **Client** | Connections, reconnect/failover counters, `JMSException`/UNKNOWN commits | Reconnect storms, spikes in uncertain transactions |
| **Destination** | Pending/delivering messages, DLQ, expiry, oldest message age | Backlog growing after failover |
| **Business** | `eventId` dedupe, side effects, lag, SLO latency | Double processing or lost work from commit gaps |
| **Topology** | Connector reachability, cluster links, certificates/credentials | Unable to discover backup, stale topology |

Exact MBean and metric names vary by version/exporter; do not invent a metric like `replicationLagMs` assuming every environment provides it. Instrument via broker management APIs/logs and liveness/readiness probes.

### 13.1. Readiness Differs from Liveness

- **Liveness:** broker process is running.
- **Client readiness:** broker is **ACTIVE** and able to accept connections/serve requests.
- **Backup readiness:** passive process has **completed initial sync** and coordination permits takeover when needed.
- **Healthy HA pair:** primary active + backup in-sync + quorum/manager healthy.

Never put a load balancer sending client traffic to all "HTTP healthy" processes if that pool includes a passive backup. If using DNS/service discovery/Kubernetes, design an active-only endpoint or configure Artemis client HA topology knowing both connectors properly.

### 13.2. RTO and RPO Must Be Measured from Real Events

- **RTO (Recovery Time Objective):** from when the primary stops serving until clients can publish/consume successfully on the new active. Includes detection, voting/lock transfer, broker activation, client reconnect, and app recovery.
- **RPO (Recovery Point Objective):** maximum durable work lost after a defined failure. Depends on committed/synced/replicated data, HA storage, partition policy, and the business source of truth.

Never report "RPO=0" simply because a replication pair exists. Specify the failure type (single process crash, host failure, disk loss, network split, simultaneous node loss), sender guarantees, and data verification tests.

### 13.3. Proposed Event Log

```text
haGroup=orders-ha-group
logicalNodeId=<from-broker-management>
brokerInstance=orders-backup
haRole=BACKUP
runtimeState=PASSIVE
replicationState=IN_SYNC
coordination=LOCK_MANAGER_HEALTHY
lastFailoverAt=<timestamp-if-any>
clientReconnects=<count-from-client-metrics>
oldestPendingMessageAgeMs=<measured>
```

These are **fields to instrument**, not a default JSON log automatically emitted by the broker. Never put cluster/ZooKeeper secrets or sensitive message payloads into logs.

## 14. Replication Performance and Sizing

Replication incurs **network and storage costs on both ends**:

```text
Producer persistent commit
    -> primary routing + journal/write
    -> replication records sent over network
    -> backup receives/writes state
    -> confirmation per protocol and persistence policy
```

Do not assume every `send()` waits for all steps if the client is non-blocking or the Session is inside an uncommitted transaction. To evaluate durability, measure at the actual **commit/confirmation boundary** alongside `journal-sync-*` settings.

### 14.1. Influencing Variables

| Variable | When It Increases/Changes | Observable Impact |
|---|---|---|
| RTT between primary and backup | Higher | Commit/write latency rises, slower detection |
| Replication bandwidth | Lower | Longer initial sync, backup lag |
| Backup journal write/sync IOPS | Slower | Backup cannot keep up, higher latency |
| Large messages/page files | More | Initial copy and recovery require time/disk |
| Producer transaction batch size | Larger | Higher throughput, potentially higher commit latency/in-flight data |
| Broker `journal-sync` flags | Disabled/enabled | Alters **durability level**, not just throughput |

If your target is 50 ms p99 commit within a single data center, benchmark with the exact RTT, disks, message sizes, and protocol. Never set `journal-sync-transactional=false` just for better benchmark numbers while still claiming zero data loss.

### 14.2. Separate Steady-State Workload from Initial Sync

When a new backup joins, the primary serves live traffic while copying historical journals. Measure separately:

- Producer throughput/latency in **steady-state in-sync** mode.
- Throughput/latency during **initial synchronization**.
- Duration of the **final sync handshake** that can block the journal.
- Failover activation time and client reconnect duration.
- Impact of broker restart/failback on p95/p99.

These metrics determine bandwidth, CPU, disk, and maintenance window choices.

## 15. Hands-On Verification by State

**Test context:** isolated staging Artemis brokers, two distinct instances/data directories; Artemis Core/JMS client, durable `orders.commands` queue, and persistent messages. Before active takeover tests, configure real coordination/fencing or appropriate lab bounds; **never drill split-brain in production**.

### Exercise A — Pairing and Confirming Initial Sync

1. Start primary with `replication/primary`, then backup with `replication/backup`.
2. Inspect broker logs/topology: `orders-ha-group` and cluster connection `orders-ha-cluster` must match.
3. Send 50 persistent messages with unique `eventId`s, **without consumer ack**.
4. Confirm the backup completes initial sync; record size/state and in-sync timestamp.
5. Verify the backup is not an independent active.

**PASS:** one active, one passive **in-sync**, test data properly accepted/committed by the broker.

### Exercise B — Primary Crash After Backup Is In-Sync

1. Wait for A/B to reach in-sync.
2. On a cluster with a valid arbitration mechanism, simulate a primary process crash.
3. Measure failover detection + activation time; confirm **only one active**.
4. Let the HA client reconnect and receive un-acked messages.
5. Reconcile the 50 producer `eventId`s against consumer inventory.

**PASS:** takeover occurs after eligibility is met, client resumes operating, and confirmed durable test data is intact within the fault model.

**If using only two nodes with quorum voting and no external coordinator:** do not assert that auto-failover must happen; record the lack of quorum as the **intended safe behavior**, never fixing it by removing fencing.

### Exercise C — Primary Dies Mid-Transaction Commit

1. Producer sends one message in a transacted Session with `eventId=evt-crash-commit`.
2. Inject a crash/disconnect right at the `session.commit()` boundary.
3. Record `SUCCESS`/`FAILED`/`UNKNOWN` outcome on the client; never label UNKNOWN as "unsent".
4. After takeover, inspect the queue/duplicate ID cache.
5. Retry with the same `eventId` and idempotent consumer; verify only one business side effect.

**PASS:** handles the case where commit succeeded yet the reply was lost.

### Exercise D — Consumer DB Commit Before JMS Ack

1. Send `evt-42` to the queue.
2. Consumer commits the DB side effect with unique `eventId`.
3. Kill the consumer **before JMS commit/ack**, keeping primary/backup brokers healthy.
4. Wait for redelivery on the same or a new consumer.
5. Verify the DB holds **only one side effect** even though the message may be received multiple times.

**PASS:** replication protects durable messages, while idempotency protects business state from duplicates.

### Exercise E — Safe Failback

1. Let the activated backup from Exercise B process more messages, creating **new data known only to the active backup**.
2. Restart the old primary with `check-for-active-server=true` and proper coordination manager/quorum.
3. Verify the old primary **does not immediately become active** from its stale journal.
4. Observe resynchronization from active backup back to old primary.
5. Once failback conditions allow, measure reconnect counts, verify single active, and confirm complete event ID survival.

**PASS:** never two actives and never reverting to old data, not merely "primary process started".

### Exercise F — Network Partition, Not Process Crash

1. In a lab with a valid lock manager or quorum, sever the replication path between primary and backup.
2. Keep client traffic hitting the primary side to simulate split conditions.
3. Observe active/lock ownership, lease expiration, and backup behavior.
4. Check the invariant **never two active brokers** for one logical broker.
5. Restore network; verify sync/recovery does not cause journal divergence.

**PASS:** fail-closed behavior or properly fenced handover; reject any two-active outcome, even if throughput/message counts appear normal.

### Exercise G — Backup Not Yet Done Syncing

1. Create a large test dataset containing journal/page/large messages.
2. Start backup, observe initial copy.
3. Before it reports in-sync, simulate connection loss or primary crash **in a lab with a safe runbook**.
4. Verify the backup **does not claim sufficient data** to take over while unsynced.
5. Restart the flow, measure resync time and final handshake.

**PASS:** backup readiness is evaluated by replication completion, not merely PID/network port.

### Exercise H — Graceful Stop and Coordinator Outage

1. Try stopping primary cleanly; record that this is **not** a crash.
2. Compare behavior with Exercise B; do not assume every clean stop triggers failover under replication.
3. Shut down one ZooKeeper endpoint in an ensemble that retains quorum; observe service.
4. Lose ZooKeeper quorum in the lab; verify brokers avoid unauthorized activation.
5. Restore ZooKeeper, check lock ownership and client reconnection.

**PASS:** accurately distinguishes planned maintenance, crash, replication link loss, and coordinator outage.

### Evidence Recording Table

| Case | Primary | Backup | Sync State | Coordination | Active Count | Messages/Side Effects | Conclusion |
|---|---|---|---|---|---:|---|---|
| A | Running | Running | In-sync | Healthy | 1 | 50 persistent | |
| B | Crashed | Activated | In-sync pre-crash | Valid takeover | 1 | 50 IDs | |
| C | Commit uncertain | Activated | Paired | Valid takeover | 1 | Dedupe by `eventId` | |
| D | Running | Passive | In-sync | Healthy | 1 | One DB effect | |
| E | Restarting | Active pre-failback | Re-sync | Controlled | 1 | No loss/duplicate | |
| F | Network isolated | Candidate | Link broken | Lock/quorum | ≤1 | No divergence | |
| G | Lost during copy | Not ready | Incomplete | No unsafe takeover | ≤1 | No stale promote | |
| H | Clean stop / coordinator outage | Per policy | Depends on timing | Quorum state | ≤1 | Reconciled | |

Also record **Artemis version, HA policy XML, client URI, node IDs, data directories, broker logs, cluster/ZK state, commit results, timestamps, and `eventId` inventory**. Never report "failover PASS" merely because a TCP port is open.

## 16. Troubleshooting Common Failures

| Symptom | Likely Cause | Verification |
|---|---|---|
| Backup process runs but never becomes in-sync | Mismatched `group-name`, cluster-name/connection, credentials, firewall, or disk full | Broker pairing logs, topology, journal sync progress |
| Backup activates too early in lab | Missing quorum/fencing or wrong role config | Inspect HA policy and coordination ownership |
| Both brokers active after partition | **Split-brain** due to faulty arbitration/loss of fencing | Stop new writes per runbook, identify authoritative journal; do not merge blindly |
| Failover never triggers for a single HA pair | Quorum voting lacks enough witnesses | Use a lock manager with independent quorum or design multi-HA-pair cluster |
| Primary restart causes duplicate messages | `check-for-active-server` disabled or faulty failback procedure | Node ID, active owner, HA policy, data recency |
| Backup in-sync yet clients fail to reconnect | URI lacks `ha=true`, wrong endpoint/name, broker connector advertises unreachable localhost | Client URL, topology advertised connector, network traces |
| Client reconnects yet JMS transaction fails | In-flight/commit outcome not recreated | Classify UNKNOWN, retry with same `eventId` and dedupe |
| Queue empty after failover | Consumer already acked? Expiry? Different destination? Wrong data dir? | Journal/queue state, consumer acks, expiry/DLQ |
| Replication slow with large backlog | Disk/RTT/bandwidth, paging/large files | Initial copy duration, I/O, and final sync |
| Authentication fails after failover | Backup missing users/roles/TLS/ACLs or different secret | Deployment config diff, security logs |
| Backup does not activate when ZooKeeper is down | Lock manager cannot reach quorum | ZK ensemble/session, coordination policy |
| Both nodes use the same journal volume | Confused replication with shared-store | Verify mount paths and storage ownership |
| Restarted both nodes unsure which is newest | Lost tracking of active/last commit, wrong recovery order | Runbook to select authoritative data, do not blindly force start |
| Retry creates duplicate DB side effect | JMS commit/ack unclear after failover | Business ID, unique constraint, outbox/inbox |
| Backup has state but lacks large-message payload | Incomplete storage/replication or restore missed files | Checksums, page/large-message directories, recovery logs |

## 17. Production Checklist and Reference Sources

### Checklist

- [ ] Each HA pair has **primary + backup** with **independent storage** under proper replication policy.
- [ ] Cluster topology/`connector-ref`/`group-name`/`cluster-name` properly configured and pairing verified.
- [ ] Backup is only considered takeover-ready after initial sync completes.
- [ ] Quorum has **enough nodes** or a pluggable lock manager/fencing tested for network partitions.
- [ ] Two-broker quorum voting is not used as production split-brain protection.
- [ ] Restarting old primary has `check-for-active-server` aligned with quorum voting/failback; never activates from a stale journal.
- [ ] `allow-failback` is chosen deliberately, with an active-handover and data-sync runbook.
- [ ] Artemis client HA URI/topology includes both valid connectors; brokers do not advertise localhost across networks.
- [ ] Messages needing durability use persistent delivery, proper commits, and compliant journal sync/storage policies.
- [ ] Application handles `UNKNOWN` commit outcomes, retries with a durable `eventId`, and enforces consumer idempotency.
- [ ] Both nodes have compatible destination, security, TLS, secrets, DLQ, and client protocol configs.
- [ ] Monitoring separates liveness, active readiness, backup in-sync readiness, coordinator health, and application SLOs.
- [ ] Tested crashes, network partitions, quorum loss, client reconnect, failback, and incomplete backup initial sync.
- [ ] Alerts exist for zero actives, **two actives**, backup lag, and disk/replication errors.
- [ ] RTO/RPO defined per failure model, with no unconditional zero-loss claims.
- [ ] Recovery guide exists when **both primary and backup stop** or newest data is ambiguous.

### Official Documentation

1. [Apache ActiveMQ Artemis — High Availability and Failover](https://artemis.apache.org/components/artemis/documentation/latest/ha.html): `replication/primary` and `replication/backup` policies, initial sync, HA pairing, `check-for-active-server`, failback, distributed lock manager.
2. [Apache ActiveMQ Artemis — Network Isolation (Split Brain)](https://artemis.apache.org/components/artemis/documentation/latest/network-isolation.html): quorum voting, safety upon losing replication link, and number of HA pairs needed for quorum.
3. [Apache ActiveMQ Artemis — Clusters](https://artemis.apache.org/components/artemis/documentation/latest/clusters.html): `cluster-connection`, `connector-ref`, static connectors, and topology discovery.
4. [Apache ActiveMQ Artemis — Client Failover](https://artemis.apache.org/components/artemis/documentation/latest/ha.html#client-failover): client reconnect, in-flight calls, and transaction exceptions.
5. [Apache ActiveMQ Artemis — Duplicate Message Detection](https://artemis.apache.org/components/artemis/documentation/latest/duplicate-detection.html): `_AMQ_DUPL_ID`, circular ID cache, persistent cache, and retry commit semantics.
6. [Apache ActiveMQ Artemis — Persistence](https://artemis.apache.org/components/artemis/documentation/latest/persistence.html): journal/page/large messages and durable recovery.

> **Remember:** Artemis `<ha-policy><replication>` replicates durable state from an **active primary** to a **passive backup on separate storage**. The backup can only replace the primary after **initial synchronization** and when **coordination/fencing allows**; two running broker processes are not enough to prove HA. Clients must enable failover, applications must still handle `UNKNOWN` commits and idempotency, and recovery/failback must prevent **split-brain** as well as serving stale data. A trustworthy design proves **a single active, an in-sync backup, and accurate business data after failure**, not merely that brokers restart.
