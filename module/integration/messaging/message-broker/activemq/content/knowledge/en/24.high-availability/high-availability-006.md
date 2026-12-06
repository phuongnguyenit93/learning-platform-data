# Split-Brain, Network Partitions, and Coordination Mechanisms During Failover Activation

> **Chapter:** High Availability  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — ActiveMQ Classic and Artemis for asynchronous communication with queues/topics, routing, Java/JMS, acknowledgment, transactions, redelivery, DLQs, security, and reliable broker operations.  
> **Focus:** Why loss of connectivity does not mean a broker is dead; how to prevent primary and backup from being active simultaneously using **quorum, distributed locks, or exclusive storage locks**; how to handle restart/failback, choose the right configuration, and prove safety with fault injection in a test environment.

## 1. Defining Split-Brain in an HA Group

In a typical **HA pair**, two brokers have configured roles of **primary** and **backup**. During normal operation, the primary is in the **active** state accepting clients, and the backup is in the **passive** state preparing to take over. In Artemis, primary/backup are **configured** roles; active/passive are **runtime states**: after failover, the broker configured as backup may itself be the active broker.

**Split-brain** is the state where two brokers both believe they own the **same dataset/message identity** and both serve clients. It is not merely having two broker processes running; multiple active brokers owning separate shards/queues is a different architecture.

```mermaid
flowchart TB
    subgraph normal["Normal: single owner"]
        PA["P: primary ACTIVE"] -->|"Replicate journal / heartbeat"| BP["B: backup PASSIVE"]
        CL["All clients"] --> PA
    end
    subgraph broken["Link loss and improper activation"]
        P2["P still ACTIVE\nserves zone A"]
        B2["B also ACTIVE\nserves zone B"]
        CA["Zone A clients"] --> P2
        CB["Zone B clients"] --> B2
        P2 <-.->|"NETWORK PARTITION"| B2
    end
    normal --> broken
```

Direct consequences:

- **Queue:** P and B both hold a copy of message M1 from before the partition. Two consumers in the two regions can both consume M1 → invoicing/charging **twice**.
- **Topic:** A producer in zone A publishes an event only to P while a subscriber in zone B is connected to B → **missing event** in zone B.
- **Divergent journals:** After the split, P has new messages/ACKs while B has different messages/ACKs. When the network recovers, you cannot merge the two journals by overwriting directories.
- **Faulty recovery:** The old primary restarts with a stale journal after the backup already activated and committed new messages, and the old primary accepts clients again → a second split-brain.

A verifiable design invariant is:

```text
For the same HA identity and the same logical journal:
    activeOwnerCount(t) <= 1 at all times t
```

That is the **safety invariant**. It is stronger than checking "at least one broker is online".

## 2. Real Crash, Missed Heartbeat, and Network Partition Are Different

Backup B stops receiving replication packets from primary P. From B's perspective, all of the following look identical:

| Actual Reality | Is P Still Processing Messages? | Can B Know for Sure from Timeout Alone? | Is It Safe for B to Self-Activate Immediately? |
| --- | --- | --- | --- |
| P stopped due to power loss | No | No | Only with valid coordination conditions |
| P ↔ B link broke, but P ↔ clients A works fine | **Yes** | No | **No**: split-brain |
| P paused long due to GC or I/O yet is not dead | Possibly | No | Risk of false failover |
| B is isolated from P and the rest of the cluster | P may still be healthy | No | **No**, if lacking quorum/lock |
| Storage lock failed while both hosts still run | Possibly | No | **No**, must investigate fencing |

**A timeout is not proof of failure.** Lowering `connection-ttl` very aggressively only triggers suspicion faster and can increase false positives during GC pauses, jitter, or packet loss.

### 2.1. Safety vs. Availability

- **Safety:** Only one valid owner writes/serves the same data, preventing duplicates/loss from two active brokers.
- **Availability/liveness:** Service eventually makes progress when a node genuinely fails.
- **During a partition:** Sometimes you must choose **not to activate the backup** if you cannot prove the old primary lost authority. A temporary pause can be better than corrupting financial data.

A distributed lock or quorum does not "eliminate downtime"; they **gate** serving authority. This is why safe failover can be slower than naive failover that "promotes immediately upon missing a heartbeat".

### 2.2. Canonical Timeline

```mermaid
sequenceDiagram
    participant P as Primary P
    participant B as Backup B
    participant Q as Quorum/Distributed Lock
    participant C as JMS Client
    C->>P: SEND eventId=evt-17
    P->>B: Replicate journal
    B-->>P: Synced (per HA policy)
    P-->>C: Commit response
    Note over P,B: Until here replication link is healthy
    P-xB: Replication link severed
    B->>Q: Am I permitted to activate?
    alt Permitted and P no longer holds write authority
        Q-->>B: Valid grant / lock
        B->>B: ACTIVE, acceptor serves clients
        C->>B: Reconnect via HA topology
    else Lacks quorum/lock
        Q-->>B: Permission denied
        B->>B: Remain passive / retry
    end
```

This diagram illustrates the **safety condition to satisfy**, not an assertion that every HA policy uses the exact same voting RPC. On shared-store, authority is decided by a **file lock**; in replication quorum, by **cluster voters**; with a pluggable lock manager, by an **external coordinator**.

## 3. Three Coordination Approaches in ActiveMQ Artemis

| Approach | "Arbiter" | Typical Scale | Key Limitation |
| --- | --- | --- | --- |
| **Shared-store HA** | Exclusive file lock on the same shared filesystem | One primary/backup pair plus SAN/NAS with reliable locking | A bad mount/broken lock can allow two writers |
| **Replication + quorum voting** | Majority votes from **other active brokers** | Artemis cluster with **at least three HA pairs** | One or two HA pairs lack quorum under this mechanism |
| **Replication + pluggable lock manager** | Distributed lock/lease in an external system (e.g., ZooKeeper) | Works even for a single HA pair | Lock infrastructure must maintain majority, fencing, and proper lifecycle |

A **single replication broker pair** does not form a quorum merely with `P + B = 2 processes`. In Artemis, quorum voting relies on other **active brokers** in the cluster, and official docs explicitly specify at least **three HA pairs** to establish a valid quorum.

### 3.1. Shared-Store: The Storage Lock Is the Arbiter

```text
               Shared storage
     +----------------------------------+
     | journal / bindings / paging      |
     | large-messages / exclusive lock  |
     +----------------------------------+
          ^                       ^
          |                       |
       Primary P                Backup B
       ACTIVE/lock owner        PASSIVE/wait
```

P and B do not maintain two stores synced over TCP in this mode. Both point to a single storage set, and only the broker holding a **genuinely exclusive lock** may become active.

**Example policy on primary P, placed inside `<core>` of `broker.xml`:**

```xml
<ha-policy>
    <shared-store>
        <primary/>
    </shared-store>
</ha-policy>
```

**Corresponding policy on backup B:**

```xml
<ha-policy>
    <shared-store>
        <backup/>
    </shared-store>
</ha-policy>
```

**Both instances must point to the exact same shared directories:**

```xml
<!-- Example: same storage mounted at the same path on both hosts -->
<journal-directory>/mnt/ha-shared/journal</journal-directory>
<bindings-directory>/mnt/ha-shared/bindings</bindings-directory>
<paging-directory>/mnt/ha-shared/paging</paging-directory>
<large-messages-directory>/mnt/ha-shared/large-messages</large-messages-directory>
```

These are **excerpts**, not a complete `broker.xml`: instance acceptors, connectors, cluster configuration, security, and persistence still require full setup. Two directories with identical names on **two separate local disks** do not create shared-store HA.

**Do not judge locking merely by a successful mount.** Test it: one host dies, the lock releases/lease expires, the backup acquires the lock; at no point do both hosts write. Misconfigured NFS/distributed filesystems or stale locks can break safety or inflate RTO excessively.

### 3.2. Replication + Quorum Voting: Whoever Wins Majority Takes Over

Replication uses separate journals on P and B; the backup needs **initial sync complete** before it is eligible for failover. When the replication link drops, B can run a vote to decide whether to activate; P can also vote on whether to stay active when the corresponding option is enabled.

**Example cluster with three HA pairs:** `(P1,B1)`, `(P2,B2)`, `(P3,B3)`. The three active primaries participate in topology voting. Majority of three votes is **two**. Never treat three passive backups as "three active voters" to satisfy this requirement.

**HA policy for P1:**

```xml
<ha-policy>
    <replication>
        <primary>
            <group-name>orders-pair-1</group-name>
            <vote-on-replication-failure>true</vote-on-replication-failure>
            <check-for-active-server>true</check-for-active-server>
            <quorum-size>-1</quorum-size>
        </primary>
    </replication>
</ha-policy>
```

**HA policy for B1:**

```xml
<ha-policy>
    <replication>
        <backup>
            <group-name>orders-pair-1</group-name>
            <quorum-size>-1</quorum-size>
            <vote-retries>12</vote-retries>
            <vote-retry-wait>5000</vote-retry-wait>
            <quorum-vote-wait>30</quorum-vote-wait>
        </backup>
    </replication>
</ha-policy>
```

Meaning:

- `group-name` pairs P1/B1 together. Other pairs should use distinct names like `orders-pair-2` and `orders-pair-3` within the **same appropriate cluster**.
- `vote-on-replication-failure=true` lets P1 participate in deciding whether to stay active upon replication loss; the default `false` allows the primary to keep running when replication drops.
- `check-for-active-server=true` is a critical safeguard **when the old primary restarts** after B1 took over; prevents the primary from serving with a stale journal in quorum-voting mode.
- `quorum-size=-1` uses the current cluster size per Artemis mechanics; `-1` **does not disable quorum**.
- `vote-retry-wait` is in milliseconds, `quorum-vote-wait` is in seconds: never swap units.
- These HA snippets **do not create a cluster by themselves**; you still need connectors, `cluster-connection`, trust/auth, and networking for enough active voters.

**Limitation:** if B1 cannot obtain quorum, it must wait/retain its passive role rather than assuming P1 died. That can interrupt service when voters are unreachable, which is an intentional safety trade-off.

### 3.3. Replication + Pluggable Lock Manager: Even a Single HA Pair Can Be Safe

Artemis provides the `DistributedLockManager` interface, with a reference implementation built on **Apache ZooKeeper/Curator**. Owner election is delegated to an **external distributed lock** rather than relying solely on P and B observing each other's heartbeats.

Example using a **three-voting-node ZooKeeper ensemble** (illustrative hostnames, not live endpoints). The ensemble must maintain quorum, security configuration, and durable storage.

**Primary P — policy excerpt:**

```xml
<ha-policy>
    <replication>
        <primary>
            <group-name>orders-pair-1</group-name>
            <manager>
                <class-name>org.apache.activemq.artemis.lockmanager.zookeeper.CuratorDistributedLockManager</class-name>
                <properties>
                    <property key="connect-string"
                              value="zk1.internal.example:2181,zk2.internal.example:2181,zk3.internal.example:2181"/>
                    <property key="session-ms" value="18000"/>
                </properties>
            </manager>
        </primary>
    </replication>
</ha-policy>
```

**Backup B — policy excerpt:**

```xml
<ha-policy>
    <replication>
        <backup>
            <group-name>orders-pair-1</group-name>
            <manager>
                <class-name>org.apache.activemq.artemis.lockmanager.zookeeper.CuratorDistributedLockManager</class-name>
                <properties>
                    <property key="connect-string"
                              value="zk1.internal.example:2181,zk2.internal.example:2181,zk3.internal.example:2181"/>
                    <property key="session-ms" value="18000"/>
                </properties>
            </manager>
        </backup>
    </replication>
</ha-policy>
```

**Notes:**

- This is the **HA policy** configuration; it does not replace connectors/cluster-discovery, ports, ACLs/TLS, data directories, or plugin dependencies. Deploy the ZooKeeper plugin on the classpath matching your running Artemis version.
- `session-ms` is the ZooKeeper session timeout; too short risks expiration from jitter/GC pauses, too long increases RTO. Never use it as a JMS message processing timeout.
- Both brokers must use the **same ensemble** and matching coordination settings. If each broker talks to a separate ZooKeeper, their locks are not mutually exclusive.
- `coordination-id` is a setting **specifically for competing primary brokers** with a lock manager; not automatically required in a normal P/B pair.
- When ZooKeeper loses majority, never force a new backup active without a valid lock/authority. Pausing failover can be the exact safe behavior.

### 3.4. Fencing: Electing B Is Not Enough If P Keeps Writing

```text
t0: P holds active authority.
t1: P loses coordinator contact, yet still reaches zone A clients.
t2: B acquires new owner authority after P's lock/lease expires.
t3: P MUST NOT continue accepting writes under old authority.
t4: Only B is permitted to serve that logical journal/message identity.
```

**Fencing** means a broker that previously held authority **cannot continue causing side effects** after its authority is revoked. A design that only "elects a new leader" without controlling the **old owner** can still split-brain.

Four questions when reviewing HA:

1. Who grants and revokes active authority?
2. When P loses coordinator connectivity, does P self-stop, lose its lock, or get fenced by what mechanism?
3. How does the backup verify it holds the newest/synced data before activation?
4. When P returns, what prevents it from starting with a **stale journal** before syncing?

The concept of **epoch/fencing tokens** is useful in distributed system design, though it is not a JMS header that Artemis automatically supplies across all HA modes. Do not invent an epoch number on messages and treat it as sufficient journal protection.

## 4. Network Health Checks Do Not Replace Quorum/Locks

Artemis can ping target addresses to assess whether a broker still reaches network infrastructure.

```xml
<!-- Placed under <core> of an existing Artemis broker.xml -->
<network-check-period>10000</network-check-period>
<network-check-timeout>1000</network-check-timeout>
<network-check-list>10.10.0.1,10.10.0.2</network-check-list>
```

When the health check fails, the broker can stop its service and restart when network conditions recover. Per docs, **only one reachable IP** in the list is needed for the network check to succeed.

**Four limitations to test in practice:**

- P can ping its own gateway while **unable to see B/quorum**. The health check can still PASS.
- P and B each ping a different address. **Both** can believe the network is healthy even though replication is severed.
- Pinging an unstable external Internet endpoint can cause the broker to stop erroneously while the internal cluster is healthy.
- Ping does not tell you **which journal is newest** or **who holds ownership**; it is not a consensus protocol.

Use network checks as a **supplementary signal**, never as a replacement for **shared locks, quorum voting, or an external lock manager**.

## 5. Failback and Primary Restart: A High-Risk Moment for Re-Creating Split-Brain

A common failure sequence:

```text
1. P active, B passive and synchronized.
2. P loses power.
3. B becomes active, processes 100 new messages and ACKs 90.
4. P restarts with its old journal containing only pre-step-2 data.
5. If P activates without checking B, both P and B serve the same identity.
```

With replication quorum voting, `check-for-active-server=true` on the **primary** causes it to check for an active server with the same node ID at startup and execute the appropriate failback workflow. Artemis docs warn that a primary restarting after failover without this safeguard can serve stale messages causing duplicates.

With replication + lock manager, the **coordinator** decides which broker holds active authority; the primary cannot self-activate merely because it cannot reach a peer. With shared-store, the returning broker must **acquire the exclusive lock** before using the journal.

**Never do this:** restart both nodes and pick whichever comes up first. Compare active state, journal freshness, replication sync, locks/quorum, committed data, and uncertain transactions.

## 6. Client Failover Recovers Connections, Not Active Broker Election

### 6.1. Artemis Core/Jakarta JMS

An Artemis client can use HA topology, for example:

```text
(tcp://broker-a.internal.example:61616?name=orders-primary,tcp://broker-b.internal.example:61616?name=orders-backup)?ha=true&reconnectAttempts=20&retryInterval=1000&initialConnectAttempts=20
```

Connector names `orders-primary`/`orders-backup` must match the **connector names advertised by the brokers** in topology. If brokers advertise unroutable internal IPs (e.g., NAT/Kubernetes), reconnect may fail even after B becomes active.

| Client Parameter | Meaning | Must Not Be Inferred |
|---|---|---|
| `ha=true` | Automatically attempts reconnect to backup in topology | Does not create quorum or prevent split-brain |
| `reconnectAttempts=20` | Number of reconnect retries; `-1` is infinite | Does not guarantee broker will become active |
| `retryInterval=1000` | Retry interval in ms | Not a quorum timeout |
| `initialConnectAttempts=20` | Attempts before first successful connection | Client does not yet know full topology before connecting |
| `confirmationWindowSize` | Buffer for Core session reattach when possible | Does not guarantee exactly-once business side effects |

After failover, the client can rebuild `Session` and `MessageConsumer`, yet cannot recreate **all in-progress transaction state** on the new broker. When a call awaiting response loses connectivity, it may be unblocked by an exception. For transacted JMS, Artemis can mark the transaction rollback-only and throw `TransactionRolledBackException`/`TransactionRolledBackRuntimeException` respectively.

**Never infer "commit timeout ⇒ broker definitely did not commit".** Handle uncertain outcomes via a stable business `eventId`, controlled retries, and consumer idempotency.

### 6.2. ActiveMQ Classic Failover Transport

Classic OpenWire URL example:

```text
failover:(tcp://classic-a.internal.example:61616,tcp://classic-b.internal.example:61616)?randomize=false&maxReconnectAttempts=20
```

It only decides **which endpoint the client tries on disconnect**. A Classic network of brokers has separate message stores and store-and-forward; it does not give two active brokers **a single HA journal**.

**Never measure safety by "client reconnected successfully".** If both P and B are active, client reconnect can still succeed **against the wrong broker**.

## 7. Java/JMS: Failover Probe with `eventId` and Transactions

The goal is recording messages before/after failover and observing `JMSMessageID`, `JMSRedelivered`, and commit errors. This is a **lab probe**, not a production-deployable exactly-once solution.

### 7.1. Test Queue

Inside the **existing** `<addresses>` block of both Artemis instances, add a dedicated address (never create two competing `<addresses>` blocks):

```xml
<addresses>
    <address name="ha.probe.jobs">
        <anycast>
            <queue name="ha.probe.jobs">
                <durable>true</durable>
            </queue>
        </anycast>
    </address>
</addresses>
```

The actual queue must exist on the active broker and be protected with SEND/CONSUME permissions for the lab user. Brokers must have verified persistence/HA pairing; creating a queue on an arbitrary broker does not prove data is replicated.

### 7.2. Maven Java 17/Jakarta JMS

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example.messaging</groupId>
    <artifactId>artemis-ha-probe</artifactId>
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

`2.38.0` is pinned as an illustrative combination, not asserted to be the latest release. The client uses `jakarta.jms`, distinct from Classic 5.x's `javax.jms`.

### 7.3. `src/main/java/example/messaging/HaProbe.java`

```java
package example.messaging;

import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSRuntimeException;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import jakarta.jms.TransactionRolledBackRuntimeException;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class HaProbe {
    private static final String QUEUE_NAME = "ha.probe.jobs";

    private HaProbe() {}

    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            throw new IllegalArgumentException(
                    "Usage: send <eventId> | receive <maxMessages>");
        }
        String url = required("BROKER_URL");
        String user = required("BROKER_USER");
        String password = required("BROKER_PASSWORD");
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        switch (args[0]) {
            case "send" -> {
                if (args.length != 2) {
                    throw new IllegalArgumentException("send <eventId>");
                }
                send(factory, user, password, validId(args[1]));
            }
            case "receive" -> {
                if (args.length != 2) {
                    throw new IllegalArgumentException(
                            "receive <maxMessages>");
                }
                int max = Integer.parseInt(args[1]);
                if (max < 1 || max > 10_000) {
                    throw new IllegalArgumentException(
                            "maxMessages must be in [1,10000]");
                }
                receive(factory, user, password, max);
            }
            default -> throw new IllegalArgumentException(
                    "Unknown mode: " + args[0]);
        }
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env: " + key);
        }
        return value;
    }

    private static String validId(String id) {
        if (!id.matches("[A-Za-z0-9_-]{1,128}")) {
            throw new IllegalArgumentException("Invalid business eventId");
        }
        return id;
    }

    private static void send(ActiveMQConnectionFactory factory,
                             String user, String password, String eventId) {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue queue = context.createQueue(QUEUE_NAME);
            TextMessage message = context.createTextMessage(
                    "HA_TEST:" + eventId);
            message.setStringProperty("eventId", eventId);
            message.setLongProperty(
                    "createdAtEpochMs", System.currentTimeMillis());

            try {
                context.createProducer()
                        .setDeliveryMode(DeliveryMode.PERSISTENT)
                        .send(queue, message);
                context.commit();
                System.out.println("COMMIT_RETURNED eventId=" + eventId);
            } catch (TransactionRolledBackRuntimeException failure) {
                System.err.println(
                    "TRANSACTION_ROLLED_BACK eventId=" + eventId);
                throw failure;
            } catch (JMSRuntimeException uncertain) {
                System.err.println(
                    "UNKNOWN_COMMIT_RESULT eventId=" + eventId
                    + "; keep the same ID when retrying");
                throw uncertain;
            }
        }
    }

    private static void receive(ActiveMQConnectionFactory factory,
                                String user, String password, int max)
            throws Exception {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED);
             JMSConsumer consumer =
                context.createConsumer(context.createQueue(QUEUE_NAME))) {
            for (int i = 0; i < max; i++) {
                Message m = consumer.receive(3000);
                if (m == null) {
                    System.out.println("No message in 3 seconds");
                    break;
                }

                try {
                    String eventId = m.getStringProperty("eventId");
                    int deliveryCount = m.propertyExists("JMSXDeliveryCount")
                            ? m.getIntProperty("JMSXDeliveryCount")
                            : -1;

                    // Demo logs only: no business side effect performed.
                    System.out.printf(
                        "RECEIVED id=%s jmsId=%s redelivered=%s count=%d%n",
                        eventId, m.getJMSMessageID(),
                        m.getJMSRedelivered(), deliveryCount);

                    // Production: commit DB inbox+business before JMS.
                    context.commit();
                } catch (Exception failure) {
                    try {
                        context.rollback();
                    } catch (JMSRuntimeException rollbackError) {
                        failure.addSuppressed(rollbackError);
                    }
                    throw failure;
                }
            }
        }
    }
}
```

**Boundaries of the probe:**

- `JMSContext.SESSION_TRANSACTED` covers only JMS operations; it does not automatically synchronize with external DBs/APIs.
- `COMMIT_RETURNED` means the client received a successful commit result on that call; it does not guarantee the DB business effect occurs once.
- `UNKNOWN_COMMIT_RESULT` does not prove the message was lost. When retrying **the same event**, keep `eventId` unchanged.
- `JMSMessageID` is the physical message ID; resending can assign a new physical ID even with the same `eventId`.
- The demo consumer only prints logs and **does not deduplicate**. When testing, compare logs with `eventId` and application business tables if any.
- To test failover while a client is actively receiving, generate load **long enough**; a consumer running for a couple seconds on an empty queue does not prove safety.

### 7.4. Run Commands

Each terminal needs `BROKER_URL`, `BROKER_USER`, `BROKER_PASSWORD`. Reference URL:

```text
(tcp://broker-a.internal.example:61616?name=orders-primary,tcp://broker-b.internal.example:61616?name=orders-backup)?ha=true&reconnectAttempts=20&retryInterval=1000&initialConnectAttempts=20
```

Send messages with two business IDs:

```bash
mvn -q compile exec:java -Dexec.mainClass=example.messaging.HaProbe -Dexec.args="send evt-001"
mvn -q compile exec:java -Dexec.mainClass=example.messaging.HaProbe -Dexec.args="send evt-002"
```

Receive from another terminal:

```bash
mvn -q compile exec:java -Dexec.mainClass=example.messaging.HaProbe -Dexec.args="receive 10"
```

To simulate an uncertain commit result, sever the connection **in the lab** right during send and then **retry with the same `eventId`**. Never generate a new ID to "avoid duplicates"; doing so prevents consumers from recognizing two messages representing the same event.

## 8. Business Duplicates After Failover Even Without Split-Brain

An HA setup that prevents split-brain can still **redeliver** messages after a crash or uncertain commit:

```text
Worker 1 receives eventId=evt-55
    -> INSERT invoice succeeds, DB COMMIT
    -> network drops before JMS COMMIT/ACK
Valid backup takes over
    -> redelivers evt-55 to Worker 2
    -> without dedup protection: creates invoice a second time
```

Solution: durable inbox + DB transaction, and JMS ACK **after** the DB transaction commits.

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

-- Logic inside the same DB transaction as the business update:
BEGIN;

INSERT INTO processed_events (consumer_name, event_id)
VALUES ('invoice-worker', :event_id)
ON CONFLICT (consumer_name, event_id) DO NOTHING;

-- Only if INSERT affected 1 row:
--   write invoice/payment in the same transaction.
-- If duplicate: verify signature/payload, write no extra effect.

COMMIT;

-- Only after that, JMS Session COMMIT/ACK.
```

If the external side effect is an HTTP payment gateway or email, a DB inbox does **not** bring the HTTP call inside the DB transaction. You need an idempotency key at the target system, an outbox, or a saga/reconciliation workflow. Broker HA protects active ownership and durable messages; it does not solve all of **exactly-once business processing**.

## 9. Runbook When Split-Brain Is Suspected

**Never allow two brokers to keep serving clients while ownership is unknown.**

1. **Isolate traffic:** Per change/incident runbook, pause producers and consumers targeting the suspected split-brain HA identity; disable auto-reconnect if it keeps writing to both sides.
2. **Preserve evidence:** Collect logs, node IDs, active/passive states, cluster membership, quorum results, distributed lock owner, connection IDs, link-loss timestamp, and `eventId`s.
3. **Fencing:** Stop/isolate the **unauthorized active broker** via approved operational procedures. Changing DNS alone is insufficient if existing clients remain connected.
4. **Freeze journals:** Back up **each** data directory separately via offline procedures; never merge or overwrite P's journal onto B once diverged.
5. **Reconcile:** Compare enqueued/ACKed messages, producer outboxes, consumer DB inboxes, business ledgers, DLQs, and external side effects. Never compare only journal file sizes.
6. **Choose authoritative source:** Pick based on consistency, freshness, and business state. If both sides processed valid divergent transactions, audited reconciliation/compensation is required.
7. **Resynchronize:** Rebuild the backup from the confirmed source, verify quorum/locks, and wait for initial sync; re-open client traffic only once the safety invariant holds.
8. **Root-cause review:** Heartbeat/TTL, lock semantics, quorum sizing, network routes, failback config, false GC timeouts, journal/disk health, and change processes.

**There is no "restart both so the brokers merge data automatically" step.** If both accepted writes during a partition, recovery requires dedicated business reconciliation and expert investigation.

## 10. Controlled Fault Testing in a Lab Environment

Partition scenarios should only be run on **network-isolated VMs/containers** with out-of-band control channels and **non-production data**. Never inject firewall/`iptables` rules onto real brokers just to "watch failover".

### 10.1. Preparation

- Broker P active, B passive; HA policy genuinely effective; replication **initial sync finished** or shared-store lock valid.
- Sufficient voters if testing quorum, or ZooKeeper ensemble with majority if using a pluggable lock manager.
- Queue `ha.probe.jobs` holds persistent messages with fixed business IDs; queue count/ACK count/DB effects recorded pre-test.
- Client topology advertised connectors have reachable addresses, valid TLS and ACLs; do not rely on a two-URL list without checking server HA.
- Plan exists to stop/fence each broker, restore networking, back up both data stores separately, and roll back config.

### 10.2. Fault Matrix

| Test | Intentional Fault | What Must Be Proven |
| --- | --- | --- |
| T1 | Genuine primary P crash | B activates only per valid policy; clients reconnect; persistent backlog recovers |
| T2 | Replication link lost only, P still has clients | B does **not** activate alongside P without quorum/lock |
| T3 | P loses external lock/quorum while still seeing zone A clients | P must stop or be fenced from the write path |
| T4 | B isolated, P healthy | B does not assume P died and activate |
| T5 | Post-failover, old P restarts | P does not activate with stale journal before sync/failback |
| T6 | Client disconnect mid-`commit()` | Handles unknown outcome, retries with same `eventId`, idempotent |
| T7 | One of three ZooKeeper voters stopped | Majority intact, still only **one** owner |
| T8 | ZooKeeper loses majority | No new lock granted without quorum; trades availability per lease/session |
| T9 | Shared filesystem stale lock / mount lost | Never two writers; if unprovable, design FAILS |
| T10 | Induce long GC pause / network jitter | No false activations beyond accepted bounds |

**The most important PASS criterion:** at every inspection point, **active owner count ≤ 1** for the same HA identity, even under asymmetric partitions. "Client reconnected successfully" or "queue count readable" is **insufficient** to evaluate safety.

### 10.3. Metrics to Capture Before/During/After

| Observation | Why Needed |
| --- | --- |
| Primary/backup active state + node ID + uptime | Detect simultaneous actives and improper restarts |
| Quorum votes, lock owner, lease expiry, ZooKeeper ensemble health | Prove coordination mechanism functions |
| Replication sync state/lag, journal/disk health | Whether backup holds valid data to take over |
| Enqueue/ACK, queue count, redelivery, DLQ | Reconcile redelivered/lost/DLQ messages |
| Client reconnect attempts, commit exceptions, timeouts | Bound unknown outcome window |
| Unique `eventId`s in DB and business effect count | Detect duplicate effects beyond JMS |
| Measured actual RTO, RPO | Compare against SLO rather than inferring from one timeout parameter |

**RTO estimate** = detection time + quorum/lock confirmation time + activation/journal recovery time + client reconnect/processing resume time. It is not a fixed SLA formula.

**RPO = 0** also cannot be claimed merely because replication is enabled. Verify persistent delivery, broker/storage sync, pre-failover sync state, and transaction outcomes at the failure instant.

## 11. ActiveMQ Classic: KahaDB File Locks and Limitations

Classic provides a **shared filesystem master/slave** mechanism. One broker holds an **exclusive lock** on the message store while remaining instances wait for the lock; failover clients use OpenWire `failover:` transport.

```xml
<!-- Classic: placed inside existing <broker>, two nodes sharing storage -->
<persistenceAdapter>
    <kahaDB directory="/mnt/classic-shared/kahadb"
            lockKeepAlivePeriod="10000"/>
</persistenceAdapter>
```

Mistakes to guard against specifically:

- **The lock must genuinely be a cluster-wide exclusive lock.** Some filesystem/NFS versions or settings fail this; if two nodes believe they both hold the lock, the journal can **corrupt**.
- KahaDB `shared-file-locker` supports `lockKeepAlivePeriod`. Classic docs warn that with `lockKeepAlivePeriod=0`, accidental modification/deletion of the lock file may go undetected by the master, resulting in **two masters**.
- NFS stale locks can block the backup from taking over long after the master dies; evaluate timeouts and test on the exact deployment storage/OS.
- **Networks of brokers** use store-and-forward across brokers with separate data stores; they do not provide exclusive ownership of one journal.
- Classic `authorizationPlugin`, KahaDB locking, and client `failover:` are three separate layers: security, ownership, and reconnection.

**Do not copy Artemis `<ha-policy>`/`<replication>` into Classic `activemq.xml`.** The two brokers use different schemas/configs and HA mechanisms.

## 12. Exercises and Verification Questions

### Exercise A — Identifying Split-Brain

P and B both log ACTIVE after losing their replication link. P keeps serving zone A clients while B accepts zone B clients.

**Question:** Why is this split-brain? Name two consequences for queues/topics. Can it be fixed solely by client reconnect?

*Guidance:* Two owners exist for the same logical message identity; queues suffer duplicate delivery, topics miss events, and journals diverge. Client reconnect neither elects an owner nor fences a broker.

### Exercise B — Does One Artemis Pair Have Quorum?

One replicated P/B pair turns on `vote-on-replication-failure` and assumes it has quorum.

**Question:** What condition is missing? What should be chosen if there are only two brokers?

*Guidance:* Artemis quorum voting requires **at least three active HA pairs** to vote. With a single pair, choose shared-store locking or a replication pluggable lock manager with an external coordinator majority.

### Exercise C — Old Primary Restarts After Failover

B became active and committed many new messages. Old P restarts with its pre-failover journal; `check-for-active-server=false` in quorum-voting mode.

**Question:** What can happen and how do you fix it?

*Guidance:* P can self-activate with stale journal data causing duplicates/split-brain. Enable `check-for-active-server` where applicable, verify node ID and sync/failback, and never pick the stale journal by arbitrary restarts.

### Exercise D — Fencing with ZooKeeper

P loses ZooKeeper quorum yet clients can still send to P; B can acquire ownership once P's lease expires.

**Question:** Why is B acquiring the lock alone insufficient? How must P be controlled?

*Guidance:* P must not continue writing after losing authority; it must self-stop or be reliably fenced, granting new ownership only when mutual exclusion is guaranteed.

### Exercise E — Ping Is Not Consensus

`network-check-list` has two IPs; P can ping IP1, B can ping IP2, yet P/B cannot reach each other.

**Question:** What can the health check report? Does it prevent split-brain?

*Guidance:* Each broker can report health PASS with at least one reachable IP; it neither identifies the journal owner nor replaces quorum/locks.

### Exercise F — Unknown Commit and Business Logic

Consumer writes an invoice to the DB, then JMS commit times out. Valid backup activates and redelivers the message.

**Question:** Why did a duplicate business effect still occur without split-brain? What transaction design fixes it?

*Guidance:* Local JMS transactions and DB transactions are separate. Use a stable `eventId`, a unique DB inbox + business update in the same DB transaction, commit DB before JMS ACK/commit; external APIs need separate idempotency keys.

### Exercise G — Classic Shared-File Lock

Two Classic brokers point to the same KahaDB on a filesystem with unverified locking; `lockKeepAlivePeriod=0`.

**Question:** What happens if the lock file is tampered with or the mount partitions?

*Guidance:* Two masters can write concurrently and corrupt the journal. Use verified cluster-wide locking, positive keepalive, and real stale-lock/failover tests.

### Exercise H — Designing a Fault-Injection Matrix

Design tests for an Artemis replication + ZooKeeper lock manager pair: P crashes, B isolated, P loses ZooKeeper, ZooKeeper loses majority, P restarts, and client commit timeout.

**Requirement:** For each case, record expected active owner count, lock owner, redelivery, RTO, and business effect count per `eventId`.

*Guidance:* Active owner count never exceeds 1; only the broker holding the lock/authority serves, pausing when coordination is lost; duplicate deliveries may occur, yet unique business effects remain protected.

## 13. References

1. Apache ActiveMQ Artemis — [Network Isolation (Split Brain)](https://artemis.apache.org/components/artemis/documentation/latest/network-isolation.html): partition issues, shared locks, quorum voting, pluggable lock managers, and network checks.
2. Apache ActiveMQ Artemis — [High Availability and Failover](https://artemis.apache.org/components/artemis/documentation/latest/ha.html): `shared-store`/`replication`, voting, ZooKeeper, failback, `check-for-active-server`, client transactions.
3. Apache ActiveMQ Artemis — [Core Client Failover](https://artemis.apache.org/components/artemis/documentation/latest/client-failover.html): `ha`, `reconnectAttempts`, `initialConnectAttempts`, reattach/reconnect, and exceptions.
4. Apache ActiveMQ Artemis — [Detecting Dead Connections](https://artemis.apache.org/components/artemis/documentation/latest/connection-ttl.html): `connection-ttl` and heartbeats.
5. Apache ActiveMQ Artemis — [Persistence](https://artemis.apache.org/components/artemis/documentation/latest/persistence.html): journals and durable data in HA.
6. Apache ActiveMQ Classic — [Shared File System Master/Slave](https://activemq.apache.org/components/classic/documentation/shared-file-system-master-slave): exclusive locking, failover, and filesystem caveats.
7. Apache ActiveMQ Classic — [Pluggable Storage Lockers](https://activemq.apache.org/components/classic/documentation/pluggable-storage-lockers): `lockKeepAlivePeriod` and `shared-file-locker`.
8. Apache ActiveMQ Classic — [Networks of Brokers](https://activemq.apache.org/components/classic/documentation/clustering): store-and-forward does not replace HA ownership.
9. Jakarta Messaging — [Jakarta Messaging 3.1](https://jakarta.ee/specifications/messaging/3.1/): Session transactions, persistent sends, acknowledgments, and redelivery.

> **Conclusion:** Losing a replication link does **not** prove the primary is dead. Preventing split-brain requires **a reliable coordination mechanism** (shared-store file locks, quorum with enough HA pairs, or an external distributed lock) **plus revoking write authority from the old owner**. Client failover only restores connectivity; applications must still tolerate uncertain commit outcomes and redelivery via stable `eventId`s, idempotency, and data reconciliation.
