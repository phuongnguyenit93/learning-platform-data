# Artemis Primary/Backup with Shared Store

> **Chapter:** High Availability  
> **Product:** Apache ActiveMQ **Artemis** (not ActiveMQ Classic/KahaDB).  
> **Objective:** Precisely understand a **primary/backup pair using the same shared store**, the role of journal locking, `ha-policy` and directory configuration, how clients discover the backup, failover/failback, limits when storage fails, and a Java/JMS test proving **persistent messages remain receivable after the active broker changes**.

## 1. Scenario: One Broker Node Fails, Yet the Queue Must Not Vanish

A system has producers sending `OrderPlaced` to queue `ha.orders`. One Artemis broker is **active**, holding client connections and writing persistent messages. The other broker is **passive**, waiting for permission to become active. The two processes run on different hosts/VMs, yet use the **exact same Artemis data area**.

```mermaid
flowchart TB
    P["Java/JMS producer"] --> A["Primary (active)\nnode A:61616"]
    C["Java/JMS consumer"] --> A
    A --> L[["Exclusive store lock"]]
    L --> S[("Shared store\njournal • bindings • paging\nlarge messages")]
    B["Backup (passive)\nnode B:61617"] -. "Waits for lock, does not serve clients yet" .-> L
    S -. "After failover: backup opens and reads same data" .-> B
```

When the primary process/host fails:

1. Primary no longer holds a valid lock on the shared journal.
2. Backup acquires **exclusive** ownership over the shared store.
3. Backup loads the journal, bindings, page store, and required state.
4. Backup becomes **active** and opens connections for clients.
5. HA-configured Core JMS clients can locate and connect to the backup; business processing continues from durably persisted messages.

**Core point:** the backup **does not continuously replicate messages** from the primary. Both brokers look at the **same physical data**, and role transition relies on lock ownership. This is **shared-store HA**, fundamentally different from HA via **replication** between two separate journals.

If both brokers lose access to shared storage, the system still stops operating. Shared store removes dependence on **a single broker process**, but can turn storage into a **common point of failure**.

## 2. Terms to Distinguish When Reading Logs and Designing HA

| Term | Exact Meaning in Artemis | Common Misconception |
| --- | --- | --- |
| `primary` | **Configured** main broker role in an HA pair | Primary is always the active node even after an outage |
| `backup` | **Configured** standby role | Backup is always passive |
| `active` | **Runtime state**: the broker currently accepting clients | Only a broker configured as `primary` can be active |
| `passive` | **Runtime state**: waiting for activation | Process is not running |
| `failover` | Serving authority transfers from primary to backup upon failure/stop per policy | Data is automatically copied to a new disk |
| `failback` | Old primary returns and can reclaim active role per policy | Restarting primary immediately makes it active |
| `shared store` | **One set of data** accessed by two nodes on a shared filesystem | Two local directories "with the same name" |

A possible sequence:

```text
Before failure: node A = configured primary, active
                node B = configured backup, passive

After A fails:  node A = down
                node B = configured backup, active

After A returns:
                node B may stay active while A awaits failback
                (depends on policy; two actives must never open the same store)
```

Artemis documentation uses "primary/backup" for the **configured role**, and "active/passive" for the **current runtime state**. Do not use the formula "primary = active" when building health checks or failback automation.

## 3. Store Locking Mechanism: Why Only One Broker Is Permitted to Write

### 3.1. Two Processes, One Set of Files

In shared-store mode, **both** broker configurations must point to the **same storage area**:

```text
/shared/artemis-ha/
  ├── journal/        # Message journal, transaction state
  ├── bindings/       # Queue/address bindings, sequence metadata
  ├── paging/         # Page stores and related cursor state
  └── largemessages/  # Payloads of large messages
```

Depending on configuration, there is also a **node manager lock directory**. By default, `node-manager-lock-directory` matches `journal-directory`; if separated, nodes in the same pair **must use the same valid lock domain**, never separate local locks.

**Do not** share only `journal/` while keeping `bindings/`, `paging/`, or `largemessages/` on each node's local disk. When the backup activates, bindings mismatched with the journal or missing page files/payloads will prevent consistent message recovery.

### 3.2. Role-Transition Milestones

```mermaid
sequenceDiagram
    participant A as Primary A
    participant F as Shared filesystem
    participant B as Backup B
    participant C as Core JMS client

    A->>F: Hold journal/node manager lock
    A->>F: Write persistent M1, commit
    B->>F: Wait for lock, stay passive
    A--xF: A crashes / lock ownership ends
    B->>F: Acquire exclusive lock
    F-->>B: Grant new owner
    B->>F: Read journal, bindings, paging
    B-->>C: B active, opens acceptor
    C->>B: Reconnect / recreate session
    B-->>C: M1 still receivable if un-ACKed
```

The ability to prevent **two actives from modifying the same journal** depends on **proper locking and a compliant shared filesystem**. Artemis docs describe shared-store as naturally protected against split-brain via locks on shared data; that does **not** permit using storage with unreliable locking or mounting two independent copies while claiming safety.

### 3.3. When Primary Loses Network Yet Still Sees the Disk

Separate two types of failures:

- **Loss of client/cluster connectivity while primary still holds the store lock:** backup must not open the same store to write; failover may not occur even though clients cannot connect.
- **Primary process dies and lock is validly released:** backup can activate.
- **Primary hangs on I/O/NFS, lock does not release, or filesystem is out of sync:** backup may block for a long time, or if storage violates exclusivity, data corruption may occur.
- **Nodes A and B both "have `/shared`" which are actually two separate disks:** not a shared store; both can open different data, creating **two separate broker instances** and breaking the HA assumption.

**Fencing/leases and storage lock correctness** must be accepted against the actual SAN/NAS platform. Never fix a hang by **manually deleting lock files** while a broker might still be writing.

## 4. How Shared-Store HA Differs from Replication and Clustering

| Aspect | Shared-Store Primary/Backup | Replication Primary/Backup | Multi-Active Cluster |
| --- | --- | --- | --- |
| Number of data stores | **One** set of journal/bindings/page | Each broker has its **own data copy**, synced over network | Each active node typically has its own state |
| Active protection mechanism | Shared lock on shared storage | Quorum/lock manager/replication HA mechanism | Multiple actives designed to operate concurrently |
| How backup gets data | Reads same filesystem directly when active | Receives replicated data; must consider latest copy | No default concept of full backup |
| Runtime network I/O | Client + shared-storage I/O, **no message duplication via broker replication** | Replication traffic between nodes | Cluster bridge/load-balancing traffic |
| Strengths | Easy to prevent dual writes to journal if locks work; failover needs no full store copy | No dependence on a single shared journal filesystem | Scales throughput horizontally across multiple active brokers |
| Key risks | **Shared storage** becomes common dependency, latency/journal scan | Sync lag/quorum/split-brain; complex recovery | Message distribution does not inherently protect against single-node loss |
| Works as a backup tool? | No | Does not replace independent backups | No |

An **HA pair** normally has only **one** active broker for that dataset at a time; it improves **availability**, and **does not automatically double queue throughput**. Artemis requires proper cluster topology/configuration so nodes advertise information to each other and Core clients learn the backup address. Do not interpret `<cluster-connections>` as "two brokers consuming the same queue like competing consumers".

## 5. Infrastructure Prerequisites Before Editing `broker.xml`

A configuration that looks right on paper with broken storage is more dangerous than no HA at all. Before deploying:

1. **Two independent runtimes:** nodes A and B on **different hosts/VMs** to survive host failures; running on the same host is only for process-failover labs.
2. **One verified shared filesystem:** e.g., SAN/shared block volume with a filesystem/lock manager supporting the proper access mode, or proven NAS/NFS. Do not use two PVCs that are not actually shared.
3. **Same effective paths:** e.g., `/srv/artemis-ha/journal` on **both nodes** must resolve to the same underlying files; matching path strings are not enough.
4. **Cross-node journal locking works:** test lock exclusivity and dead/hung host scenarios to avoid simultaneous actives.
5. **Consistent file permissions:** UID/GID, mode, SELinux/AppArmor, mount options across both processes.
6. **Durability and `fsync`:** storage must genuinely honor journal sync/ordering/flush calls. Avoid file caching that creates the illusion of a successful commit before it is durable.
7. **Sufficiently low read/write latency:** journal sync latency, throughput, and I/O tail under real shared-store load.
8. **Two client-reachable endpoints:** DNS, routing, TLS, and broker-advertised connectors; do not use `localhost` across two hosts.
9. **Cluster security:** consistent intra-cluster account/secret across nodes; do not use default credentials.
10. **Capacity and backups:** shared store needs consistent snapshots/backups; having a standby process **does not create a data copy**.

### 5.1. NFS: "Mountable" Does Not Mean "Safe"

Artemis docs mention NFS recommendations such as `sync`, `noac`, `lookupcache=none`, and tuning `timeo`/`retrans` to shorten failure detection. Depending on the environment, `soft` is sometimes considered, but you must carefully evaluate NFS failure semantics and filesystem applications; mount flags are **not** a universal safety recipe across every Linux/NFS/SAN setup. Choose a supported platform and run real fault tests.

Do not mount NFS on a dev machine and claim split-brain prevention and RPO guarantees for production infrastructure. Test cutting storage networking, rebooting the storage server, I/O hangs, and lock recovery.

### 5.2. Do Not Turn Two Brokers into One Single Point of Failure

If A and B are independent yet both rely on **a single non-HA NAS head**, a NAS failure causes both brokers to lose data access. Evaluate the dependency chain:

```text
Client network -> broker process -> shared-storage network
                                      -> SAN/NAS controller
                                      -> disk/RAID
                                      -> filesystem/lock manager
```

An HA design is only as strong as the weakest link in this chain. For surviving **loss of an entire storage site**, consider replication to an independent failure domain, separate backups, and disaster recovery.

## 6. Artemis Configuration: Two `broker.xml` Files, Same Data, Different Roles

The lab has **two Artemis broker instances**, each keeping its own `broker.xml`, logs, management/UI ports, and lifecycle. Both instances share one **data** volume:

```text
node-A: Artemis instance /opt/artemis-primary/
  etc/broker.xml        # primary-specific config
  log/                  # separate logs
  <shared data mounted at /srv/artemis-ha>

node-B: Artemis instance /opt/artemis-backup/
  etc/broker.xml        # backup-specific config
  log/                  # separate logs
  <same shared data mounted at /srv/artemis-ha>
```

The XML snippets below are **fragments placed inside `<core>` in Artemis `broker.xml`**, not complete XML files to initialize an instance from scratch. If running the broker pair on the same host in a lab, choose distinct ports. If running on two different hosts, use reachable DNS/IPs instead of `127.0.0.1`.

### 6.1. Data Directories Must Be Identical

**Same fragment** on **both primary and backup**:

```xml
<!-- Inside <core> of broker.xml, identical on both nodes -->
<persistence-enabled>true</persistence-enabled>

<journal-directory>/srv/artemis-ha/journal</journal-directory>
<bindings-directory>/srv/artemis-ha/bindings</bindings-directory>
<paging-directory>/srv/artemis-ha/paging</paging-directory>
<large-messages-directory>/srv/artemis-ha/largemessages</large-messages-directory>

<!-- If customizing lock dir, it must also point to the same storage
     and the same HA pair lock domain. Defaults to journal-directory. -->
<!-- <node-manager-lock-directory>/srv/artemis-ha/journal</node-manager-lock-directory> -->
```

**Do not** set the backup's `journal-directory` to `/srv/artemis-backup/journal` on a separate local disk; that is a different model. Do not set `persistence-enabled=false` and expect the backup to preserve durable messages across failover.

### 6.2. Primary HA Policy

In node **A**'s `broker.xml`:

```xml
<ha-policy>
    <shared-store>
        <primary>
            <!-- Enable only in labs wanting to test failover via clean stop. -->
            <failover-on-shutdown>true</failover-on-shutdown>
        </primary>
    </shared-store>
</ha-policy>
```

- `<shared-store><primary>`: declares this broker as the primary of the shared-store pair.
- `failover-on-shutdown=true`: when primary stops **gracefully**, allows the backup to activate. Useful for testing controlled role switchover.
- **Default** `failover-on-shutdown=false`: a clean shutdown **does not automatically activate** the standby in the same way. If testing with a normal stop command without enabling this option, do not conclude HA is broken just because the backup stays passive.
- When the primary **crashes**, failover still depends on lock release/recovery and healthy storage.

**Unconditionally enabling `failover-on-shutdown=true` in production is not recommended**: a maintenance stop of the primary will cause the backup to take over as active, affecting clients and potentially impacting rolling upgrade workflows. Define the desired behavior explicitly.

### 6.3. Backup HA Policy

In node **B**'s `broker.xml`:

```xml
<ha-policy>
    <shared-store>
        <backup>
            <allow-failback>true</allow-failback>
        </backup>
    </shared-store>
</ha-policy>
```

- Backup starts and **waits for the lock** if primary is active.
- If primary dies, backup can acquire the lock and become active.
- `allow-failback=true`: when primary returns and requests its role back, an active backup can step down.
- **Default** of `allow-failback` is `true`; for an operator-controlled failback workflow, you may set `false` after understanding operational policy.
- `allow-failback` does **not** mean "backup automatically sends the latest journal back to primary over the network": in shared-store, both read the **same data**.

Options like `group-name`, `check-for-active-server`, and quorum voting often seen in replication docs **should not be copied verbatim into `shared-store`**. Shared-store pairing relies on common storage and locks, not matching replication journal groups.

### 6.4. Connectors/Acceptors: Different Endpoints, Consistent Names

**Example with two instances on the same lab host** (ports 61616, 61617; client runs outside both processes). On **primary**:

```xml
<connectors>
    <connector name="node-primary">tcp://127.0.0.1:61616</connector>
    <connector name="node-backup">tcp://127.0.0.1:61617</connector>
</connectors>

<acceptors>
    <acceptor name="core-primary">tcp://127.0.0.1:61616?protocols=CORE</acceptor>
</acceptors>

<cluster-connections>
    <cluster-connection name="ha-topology">
        <address/>
        <connector-ref>node-primary</connector-ref>
        <static-connectors>
            <connector-ref>node-backup</connector-ref>
        </static-connectors>
    </cluster-connection>
</cluster-connections>
```

On **backup**:

```xml
<connectors>
    <connector name="node-primary">tcp://127.0.0.1:61616</connector>
    <connector name="node-backup">tcp://127.0.0.1:61617</connector>
</connectors>

<acceptors>
    <acceptor name="core-backup">tcp://127.0.0.1:61617?protocols=CORE</acceptor>
</acceptors>

<cluster-connections>
    <cluster-connection name="ha-topology">
        <address/>
        <connector-ref>node-backup</connector-ref>
        <static-connectors>
            <connector-ref>node-primary</connector-ref>
        </static-connectors>
    </cluster-connection>
</cluster-connections>
```

Explanation:

- `connector` describes the **advertised address** in the topology, not the listening server socket.
- `acceptor` describes the port/interface on which an **active** broker accepts clients; a passive backup does not yet serve clients like an active one.
- `connector-ref` in each node's cluster connection points to **its own connector**; `static-connectors` points to the peer node for discovery.
- Artemis docs require **appropriate cluster configuration** for HA; the example uses static connectors, needing no UDP discovery.
- When cluster transport requires authentication, configure **consistent `cluster-user` and `cluster-password`** on both nodes using non-default broker secrets.
- On **two real hosts**, `127.0.0.1` will be wrong: both advertised URLs and acceptor binds must be changed to reachable hostnames/addresses. `localhost` is only valid in a single-host lab topology.

Both `<connectors>`/`<acceptors>` examples are **replacement snippets** inside an existing `broker.xml`; do not insert duplicate blocks with conflicting names/ports alongside existing configuration. Web console/JMX/management ports for the two instances must also be separated.

### 6.5. Address/Queue Used for Verification

You can declare them on primary and backup with the **same contract**, while actual bindings data lives in the shared store. Fragment inside `<addresses>`:

```xml
<address name="ha.orders">
    <anycast>
        <queue name="ha.orders" durable="true"/>
    </anycast>
</address>
```

This is a **durable queue** for sending/receiving persistent messages as the active node switches. Do not put conflicting static queue definitions on the two brokers and expect "the backup to fix it for you".

Calling `Session.createQueue("ha.orders")` in Java **only creates a destination object**. For a reliable lab, provision the queue and verify it in Artemis Console/management before sending.

## 7. Client Failover: Know **Both Connectors**, Not Just the Primary

Core JMS clients can learn the primary/backup topology from the broker and automatically recreate connections/sessions/consumers under supported conditions. However, advertised URLs/connectors must be accurate and reachable; if a broker advertises `127.0.0.1` in a multi-host cluster, remote clients will try connecting to **their own machine**.

### 7.1. Illustrative HA URL for Artemis Native JMS Client

```text
(tcp://127.0.0.1:61616?name=node-primary,tcp://127.0.0.1:61617?name=node-backup)?ha=true&reconnectAttempts=-1
```

- The two endpoints in parentheses form the bootstrap/reconnect list.
- `name=node-primary`/`name=node-backup` match the **connector names advertised by the brokers**.
- `ha=true` enables client HA behavior.
- `reconnectAttempts=-1` permits unlimited retries in the **lab**; production should have appropriate timeouts, circuit breakers, deadlines, and shutdown behavior.
- You may need to tune `failoverAttempts`, `retryInterval`, `retryIntervalMultiplier`, and reconnect behavior according to the **exact Artemis client version**.

This is a **Core Artemis URI**, not a URI for Classic OpenWire, Qpid JMS AMQP, STOMP, or MQTT. If using AMQP 1.0/another JMS provider, failover URIs and settlement semantics must follow **that provider**.

### 7.2. Client Connection Recovery Does Not Replay All In-Flight Operations

After failover:

- Core clients can recreate sessions/consumers, yet **in-flight sends, ACKs, and transactions** not durably recorded may be lost or have uncertain outcomes.
- A blocked `commit()` may throw `TransactionRolledBackException` or `JMSException`; do not treat every exception as "broker definitely did not commit" when timeouts or network partitions occur.
- Monitor `ExceptionListener`, clarify retry policies, and rely on a **business event ID** to deduplicate when producers resend.
- If a consumer already committed an external DB before the broker recorded the JMS ACK, the message may redeliver after failover.
- **HA does not provide end-to-end exactly-once** with DB/payment services.

In Java/JMS, use a **JMS transacted session** for workflows requiring ACK after processing. A local JMS transaction **does not include the database**. External side effects still require inbox/outbox/idempotency or coordinated transactions.

## 8. Java/Jakarta JMS Lab: Send Persistent → Failover → Receive and Commit ACK

The lab cleanly separates **verifying stored data** from **verifying live-session reconnection**:

1. `seed` sends 20 PERSISTENT messages in one JMS transaction, commits, and closes the client.
2. Switch the active broker (gracefully via `failover-on-shutdown=true` or process crash in an isolated environment).
3. `drain` opens a **new connection**, receives all 20 messages from the new active node, and commits ACK.
4. `empty` opens a new connection and observes the queue is empty after ACK.
5. Test failback separately, without mixing it into the persistence check.

**Why open a new connection for `drain`?** To conclude precisely that **the shared store retains data across an active broker change**, independent of the complexity of session auto-recreation. Only after the storage test PASSes should you run fault injection on a continuously running client.

### 8.1. Maven Dependency and API

Java 17 example, Artemis 2.50.0 using the `jakarta.jms` namespace:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.artemis</groupId>
        <artifactId>artemis-jakarta-client</artifactId>
        <version>2.50.0</version>
    </dependency>
</dependencies>
```

Artemis 2.50.0 moved its Maven groupId to `org.apache.artemis`. For older versions, check the exact groupId/artifact/JMS namespace. Do not mix `javax.jms` and `jakarta.jms` in the same build example. A Spring Boot 3.x application also needs a Jakarta client compatible with its active BOM.

The lab brokers have Core acceptors on two endpoints. If authentication is enabled, the code reads `ARTEMIS_USER` and `ARTEMIS_PASSWORD`; restrict permissions to the test queue.

### 8.2. Complete Java Code

```java
import jakarta.jms.Connection;
import jakarta.jms.DeliveryMode;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.QueueBrowser;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.Enumeration;
import java.util.HashSet;
import java.util.Set;

public final class SharedStoreHaProbe {
    private static final String QUEUE = "ha.orders";
    private static final int COUNT = 20;

    private static void require(boolean ok, String reason) {
        if (!ok) throw new IllegalStateException(reason);
    }

    private static Connection open(ActiveMQConnectionFactory factory)
            throws Exception {
        String user = System.getenv("ARTEMIS_USER");
        String password = System.getenv("ARTEMIS_PASSWORD");
        if (user == null) return factory.createConnection();
        require(password != null, "ARTEMIS_PASSWORD missing");
        return factory.createConnection(user, password);
    }

    private static void seed(ActiveMQConnectionFactory factory,
                             String runId) throws Exception {
        try (Connection connection = open(factory)) {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            Queue queue = session.createQueue(QUEUE);

            MessageProducer producer = session.createProducer(queue);
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);
            try {
                for (int i = 0; i < COUNT; i++) {
                    String eventId = runId + ":" + i;
                    TextMessage message =
                            session.createTextMessage("payload-" + i);
                    message.setStringProperty("runId", runId);
                    message.setStringProperty("eventId", eventId);
                    message.setIntProperty("sequence", i);
                    producer.send(message);
                }
                session.commit();
                System.out.println("SEED COMMITTED " + COUNT);
            } catch (Exception failure) {
                session.rollback();
                throw failure;
            } finally {
                producer.close();
            }
        }
    }

    private static void drain(ActiveMQConnectionFactory factory,
                              String runId) throws Exception {
        try (Connection connection = open(factory)) {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            Queue queue = session.createQueue(QUEUE);

            // Lab: runId is restricted to ASCII before selector concatenation.
            MessageConsumer consumer = session.createConsumer(
                    queue, "runId = '" + runId + "'");
            Set<String> seen = new HashSet<>();

            connection.start();

            try {
                for (int i = 0; i < COUNT; i++) {
                    Message message = consumer.receive(10_000);
                    require(message instanceof TextMessage,
                            "Timeout or wrong type");

                    String eventId =
                            message.getStringProperty("eventId");
                    int seq = message.getIntProperty("sequence");
                    String body = ((TextMessage) message).getText();

                    require((runId + ":" + seq).equals(eventId),
                            "eventId mismatch");
                    require(("payload-" + seq).equals(body),
                            "Body altered");
                    require(seq >= 0 && seq < COUNT
                            && seen.add(eventId),
                            "Missing/duplicate message " + eventId);

                    System.out.println("RECEIVED " + eventId);
                }

                // ACK 20 messages once JMS commit succeeds.
                session.commit();
                System.out.println("DRAIN COMMITTED " + seen.size());
            } catch (Exception failure) {
                session.rollback();
                throw failure;
            } finally {
                consumer.close();
            }
        }
    }

    private static void empty(ActiveMQConnectionFactory factory,
                              String runId) throws Exception {
        try (Connection connection = open(factory)) {
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            Queue queue = session.createQueue(QUEUE);
            QueueBrowser browser = session.createBrowser(
                    queue, "runId = '" + runId + "'");

            connection.start();
            try {
                Enumeration<?> e = browser.getEnumeration();
                require(!e.hasMoreElements(),
                        "Un-ACKed messages remain for runId " + runId);
                System.out.println("EMPTY PASS");
            } finally {
                browser.close();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        require(args.length >= 2 && args.length <= 3,
                "Usage: <seed|drain|empty> <runId> [brokerURL]");
        String mode = args[0];
        String runId = args[1];
        require(runId.matches("[A-Za-z0-9_-]{1,32}"),
                "runId must be safe ASCII, max 32 chars");

        String url = args.length == 3
                ? args[2]
                : "(tcp://127.0.0.1:61616?name=node-primary,"
                  + "tcp://127.0.0.1:61617?name=node-backup)"
                  + "?ha=true&reconnectAttempts=-1";

        try (ActiveMQConnectionFactory factory =
                     new ActiveMQConnectionFactory(url)) {

            switch (mode) {
                case "seed" -> seed(factory, runId);
                case "drain" -> drain(factory, runId);
                case "empty" -> empty(factory, runId);
                default -> throw new IllegalArgumentException(
                        "Unknown mode: " + mode);
            }
        }
    }
}
```

**What is verified:**

- Producer uses `DeliveryMode.PERSISTENT` and **transaction commit** before failover.
- Messages carry a stable `eventId`, `sequence`, and body for data comparison, without using `JMSMessageID` as business identity.
- Consumer after failover uses a **new connection** to the current active endpoint; if the backup is not yet active, the client can retry depending on the URI.
- `drain` verifies **all 20** before committing ACK. On exception, the uncommitted receive transaction can redeliver.
- `empty` uses `QueueBrowser` to inspect a lab queue **with no other consumers/producers**; do not use enumeration as a substitute for queue depth metrics in production.

**Intentional limitations:** The lab does not inject failures between DB commit and JMS commit; it proves shared-store durability and ACK state in isolation. With different `runId` values, the same queue may hold old test data; clean the lab queue properly before running.

### 8.3. Lab Execution Sequence

| Step | Action | Evidence |
| --- | --- | --- |
| 1 | Mount same shared filesystem on both Artemis instances; configure distinct ports and roles | Path resolves to same underlying files, locking works |
| 2 | Start **primary A first**, wait for active log | A accepts clients on `61616` |
| 3 | Start **backup B**, wait for passive state | B does not become active while A holds lock |
| 4 | Run Java `SharedStoreHaProbe seed run42` | `SEED COMMITTED 20` |
| 5 | Verify queue `ha.orders` has 20 persistent messages | Broker metrics, `eventId` set |
| 6 | Cleanly stop A with `failover-on-shutdown=true` | B is permitted to activate |
| 7 | Confirm B is active and accepting clients on `61617` | Broker log/management + real connection |
| 8 | Run `drain run42` | `DRAIN COMMITTED 20`, all IDs/bodies intact |
| 9 | Run `empty run42` | `EMPTY PASS` on lab queue |
| 10 | Restart A and check failback per policy | Never two actives holding the journal |
| 11 | After failback, re-run `empty run42` | ACK state still reflects an empty queue |

At step 6, if `failover-on-shutdown=false` (default), **clean stop does not necessarily switch roles**. To test automatic backup activation on **crash**, try an ungraceful stop of process A in a **dedicated lab environment**, without cutting or breaking storage locks. That is a separate test from intentional shutdown.

**Do not reuse the same `runId` to seed a second time if the previous run's data was not cleared.** Running with 40 messages instead of 20 will fail the test without proving an HA defect.

### 8.4. If the Java Client Is Still Running When Primary Vanishes

A harder test:

```text
Client connected to A
  -> A crashes
  -> client detects connection failure
  -> backup B acquires lock + recovers store
  -> client reconnects / reattaches session (if provider supports)
  -> code catches errors on interrupted operations
  -> determines whether business eventId was already processed
  -> retries idempotently
```

Separate this into an integration test with producers/consumers running **continuously during switchover**, with fault injection before/after `send`, `session.commit`, and DB commit. Any `TransactionRolledBackException` or timeout must be classified; do not wrap everything in a `while(true)` loop resending without an event ID.

## 9. Failover and Failback: Two Transitions with Different Semantics

### 9.1. Failover When Primary Fails

```mermaid
stateDiagram-v2
    [*] --> PrimaryActive
    PrimaryActive: A active / B passive
    PrimaryActive --> BackupActivating: A crashes, lock released
    BackupActivating: B acquires lock, reads journal
    BackupActivating --> BackupActive: B opens client acceptor
    BackupActive: A down / B active
```

Conditions for the backup to genuinely become active:

- Broker B process is healthy, with proper file permissions and storage access.
- A's lock has expired/released and B has acquired exclusive ownership.
- Journal/bindings/paging/large-message data is consistent and readable.
- A no longer has write permission on the same store.
- B's network/acceptor/certs/ACLs are functional for clients.

**Critical scenario:** storage disconnects while A still holds the lock; B cannot read the shared store either. In that case the broker pair cannot recover via failover, even though process B is still running.

### 9.2. Failback When Primary A Restarts

Once B is active and A returns:

```text
B is active, holding shared lock
A restarts with role <primary>
    |
    +-- allow-failback=true on B:
    |      B can step down upon failback request
    |      A acquires lock and recovers same shared data
    |
    +-- allow-failback=false on B:
           Restricts automatic failback;
           requires controlled operational procedure
```

Because both use the same store, there is no step to **replicate the journal from B back to A** as in replication HA. However, **clients can experience a second interruption** when active moves from B back to A. Do not enable automatic failback if applications are sensitive to multiple reconnections without runbooks and testing.

Settings such as `restart-backup` can affect backup lifecycle after failback; use them only after verifying your version and operator workflow. Do not simply assume "once failback completes, B always returns to passive right when expected" if process B stopped and has not been restarted by a supervisor.

### 9.3. Clean Shutdown Is Not a Crash

| Case | Primary Policy | Expectation |
| --- | --- | --- |
| A killed / process crashes | Store lock released, B eligible to activate | B takes over once shared store is recovered |
| A clean shutdown, `failover-on-shutdown=false` | Default | Backup does not auto-activate solely on clean stop |
| A clean shutdown, `failover-on-shutdown=true` | Deliberate switchover selected | B can take over after shutdown |
| A restarts while B active and `allow-failback=true` | Automatic failback | B can step down for A |
| A restarts while B active and `allow-failback=false` | Controlled failback | B stays active until operator performs switchover |
| Shared filesystem corrupt/disconnected | No consistent storage | No guarantee B can become active |

**Do not automatically restart A right after B becomes active without understanding failback.** One crash of A can trigger an extra failback interruption as soon as the supervisor restarts A, increasing reconnect churn for all clients.

## 10. What Is Protected Across Failover and What Is Not

### 10.1. Persistent Messages with Committed Transactions

Data **durably written** by the broker into the shared store is what the backup can recover. For example:

```text
M1: producer sends PERSISTENT + commit succeeds -> pending
M2: consumer receives + JMS commit ACK succeeds -> not pending
M3: producer sends but commit awaiting response -> outcome uncertain
M4: NON_PERSISTENT in RAM -> no guarantee of surviving crash
```

After failover:

- **M1:** must remain receivable if un-ACKed and data was durable.
- **M2:** must not "resurrect" if ACK/transaction was durably persisted, per journal policy.
- **M3:** must be handled as an **unknown transaction outcome**, not guessed from a timeout.
- **M4:** may be lost; HA does not turn non-persistent into persistent.

### 10.2. In-Flight Sessions and Transactions

The backup does not copy **all RAM/in-flight state** of the primary. Core clients can recreate sessions/consumers, but cannot guarantee exact replay of incomplete operations.

| Failure Window | Possible Outcome | Application Strategy |
| --- | --- | --- |
| Producer sends before commit | Transaction may roll back | Catch exception, retry with ID/duplicate detection |
| Producer sends commit, response lost | Uncertain whether broker committed | Reconcile by `eventId`, dedup |
| Consumer received, un-ACKed | Message may redeliver | Idempotent handler |
| DB committed, JMS ACK uncommitted | Side effect may repeat on redelivery | Inbox/unique business key |
| Client loses connection during request/reply | Reply may be lost or sent to non-existent `reply-to` | Correlation ID + bounded timeout/retry |
| Prepared/XA transaction | Must use standard transaction manager recovery | Never manually delete in-doubt transactions |

**Never** just set `ha=true` and declare exactly-once. HA solves **broker availability**, whereas business-level exactly-once requires transactions/idempotency and testing real crash windows.

### 10.3. Persistent Queues vs. Durable Consumer Backlogs

For an ANYCAST queue, un-ACKed persistent messages must be recovered. For a MULTICAST topic durable subscription, both **subscription metadata and pending references** must exist on the shared store. Therefore the backup needs the same `bindings-directory` and `paging-directory`, not just the journal; an offline subscriber may hold a paged backlog.

When testing durable subscriptions, create the subscription **before** publishing so a backlog exists to preserve, then verify the subscription survives failover.

## 11. Performance and Capacity of Shared-Store HA

### 11.1. Why Broker Throughput Does Not Double

Only one broker is active on the store, so the passive backup's CPU **does not directly share queue load**. When A fails, B must have enough CPU/RAM/IOPS to carry **100%** of the workload; never provision B with "half resources" just because it mostly sits idle.

### 11.2. Journal I/O Can Be the Bottleneck

Compared to a journal on local SSD, shared SAN/NFS can add:

- Synchronous write latency at producer commit time.
- Journal read throughput overhead during backup takeover.
- Metadata/lock latency when opening the store.
- Network storage jitter impacting p99 send/commit.
- Long recovery times if the journal is large and read speed is low.

Artemis docs note that the **shared-store journal can be heavily read at broker startup**, so RTO depends heavily on storage read performance. Do not declare "instantaneous" failover just because the backup process was already running. Measure `primary failure detected → lock acquired → journal loaded → acceptor ready → client healthy`.

### 11.3. Estimating RTO Correctly

```text
Actual RTO ~ failure detection time
           + lock release/acquisition time
           + store load/recovery time
           + acceptor/cluster availability time
           + client reconnect/recreation time
           + business stabilization time
```

This is an **additive component model**, not a default SLA from Artemis. An NFS mount waiting on a long timeout can push lock release time far beyond expectations.

### 11.4. Storage Capacity Does Not Double

A shared store does not hold a "copy B" of messages. Therefore:

- The shared disk risks filling up from backlogs, paging, DLQ, and large messages.
- Volume failure can lose **both primary and backup** simultaneously.
- A passive broker cannot act as a historical backup when an operator accidentally deletes a queue — the deletion was written to the **same store**.
- Consistent snapshots/backups and recovery procedures independent of HA failover are required.

## 12. Observability: Determining Who Is Active and Why Takeover Fails

### 12.1. Metrics to Monitor

| Layer | Signal | Question |
| --- | --- | --- |
| Broker A/B | Runtime state **active/passive**, uptime, restart count | Is only one node active, or are both passive? |
| HA | Failover/failback events, transition duration | What is the actual RTO? |
| Storage | Lock wait/acquire, journal recovery time | Is backup waiting for lock or stuck on I/O? |
| Filesystem | Mount health, read/write latency, free space, `fsync` time | Is the shared volume a common root cause? |
| Topology | Core connector advertised addresses, cluster connection status | Do clients learn B's endpoint properly? |
| Client | Reconnect attempts, exception listener, send/commit errors | Is the app recovering or failing persistently? |
| Queue | Pending/delivering count, redelivery, DLQ, paging | Are message counts intact before/after failover? |
| Business | Unique event IDs, DB inbox, duplicate count | Did failover cause duplicate side effects or lost events? |

### 12.2. Runbook When Backup Fails to Become Active

1. Verify A is genuinely down rather than only unreachable from the client side.
2. Check whether process B is running and **passive waiting for lock** or has exited.
3. Verify **same underlying filesystem**; avoid mistaken local mount paths.
4. Confirm filesystem health, write permissions, disk not full, and node manager lock not stuck.
5. Inspect journal recovery logs for corruption or missing files.
6. Check that B's acceptor opened **after** activation, plus TLS/ACL and advertised connectors.
7. Check Core client HA URL and retry budget; do not hardcode only endpoint A.
8. If the lock is stuck, **do not immediately delete the lock file**. Investigate fencing/leases and A's state per storage/broker guidance.

If B is already active yet clients still fail, the issue likely lies in **client topology, DNS, certificates, or provider failover** rather than the HA store.

### 12.3. Health Checks Must Not Mistake Passive for Active

For Kubernetes/VM supervisors:

- Liveness of a passive process only verifies **the process is healthy**, without requiring it to open the client port.
- Readiness to **accept JMS traffic** should only report healthy when the broker is **active** and ready to serve.
- Do not infinitely restart the backup just because port 61617 is closed while it is passive; doing so can prevent the backup from ever stabilizing enough to take over.
- A TCP connect to A does not prove the volume is safe or that B can take over.
- After failover, verify queue/message state and business IDs, not just listening ports.

## 13. Mandatory Testing: Do Not Just Stop One Process and Watch a Port

| Case | Scenario | Expectation |
| --- | --- | --- |
| H1 | Start A first, start B second | A active, B passive, **single store owner** |
| H2 | Seed 20 persistent messages, commit | Messages present in queue `ha.orders` |
| H3 | Clean stop A, `failover-on-shutdown=true` | B takes over, `drain` receives all 20 |
| H4 | Clean stop A, `failover-on-shutdown=false` | Do not expect automatic failover from clean shutdown alone |
| H5 | Crash A after commit (dedicated lab) | B takes over on lock release, no durable messages lost |
| H6 | Consumer commits DB, crash A before ACK | Redelivery may occur; inbox prevents duplicate side effect |
| H7 | Producer commit response lost | Dedup/reconciliation by event ID |
| H8 | A restarts while B active, `allow-failback=true` | Failback per policy; never two actives |
| H9 | A restarts while B active, `allow-failback=false` | B can stay active, runbook exists for role switch |
| H10 | Sever mount/storage network in lab | Measure failure duration and HA limits; never claim low RTO if lock/storage hangs |
| H11 | Wrong connector advertised address | Broker may be active, yet clients fail to reconnect properly |
| H12 | Shared disk full | Alerts and broker policy behavior, no silent file deletion |
| H13 | Durable subscription backlog, failover | Queue/subscription bindings and pending data remain |
| H14 | Both brokers down, then start B first | Verify B can activate from shared store with data intact |
| H15 | Long-lived consumer during failover | Session/transaction errors handled, no blind side-effect retry |

### 13.1. Criteria to Declare "PASS"

Each test records:

- Artemis broker/client version, `shared-store` mode, topology, mount addresses.
- Which node was configured `primary/backup` and which was **active/passive** at each timestamp.
- Values of `failover-on-shutdown`/`allow-failback`.
- Timestamps when A stopped, B acquired lock, B accepted clients, and client succeeded.
- Set of producer-committed `eventId` values, pending messages, ACKed messages, and DLQ moves if any.
- Journal/paging/bindings recovery logs and storage metrics.
- Retry outcomes when commit/ACK were interrupted; whether business side effects duplicated.

**Use lab queues only**; never run stress, process kills, shared volume unmounts, or file deletions in production.

## 14. Configuration Mistakes That Can Cause Severe Consequences

### 14.1. Two Directories That Look Alike but Are Not the Same Storage

`/srv/artemis-ha/journal` on A and B can end up as two directories on separate local SSDs if a mount fails. That is not a shared store; verify mount sources, file identity, and cross-node locking before startup.

### 14.2. Sharing Only Journal, Not Bindings/Paging

The message journal may contain records while queue bindings, page cursors, or large-message payloads do not exist on the other node. Recovery will be incomplete; **the entire data domain** of the HA broker pair must be shared.

### 14.3. Backup Has a Client Acceptor Defined, Yet Is Not Active

Do not build routing assuming the backup will accept and process messages as soon as the process starts. A passive broker **does not serve JMS as active**. Never pin an app directly to the backup while bypassing an HA URL/topology.

### 14.4. Using Both Brokers as an Active-Active Cluster

Two brokers on the same shared journal are not two consumers on a queue. Never try to run both active to boost throughput: that breaks exclusive ownership and risks journal corruption.

### 14.5. Forgetting `failover-on-shutdown` During Clean-Stop Tests

With the default `false`, a clean stop does not trigger automatic promotion testing. Enable `true` **for deliberate switchover scenarios**, or run crash tests in an isolated environment.

### 14.6. Forgetting `allow-failback` When A Returns

The default `true` can trigger a second role transition, causing clients to reconnect again. If controlled failback timing is needed, pick the right policy and operate by runbook; do not call automatic failback "broker flapping" when you enabled the policy yourself.

### 14.7. Misdiagnosing Storage Failure as Broker Failure

If the shared SAN/NAS fails, neither A nor B can recover messages; repeated restarts can make things worse. Inspect the filesystem, journal I/O, and lock semantics before tweaking client retries.

### 14.8. Believing HA Replaces Backups

HA protects **service continuity** when a broker node fails; it does not protect against accidental deletion, ransomware, shared-storage corruption, or journal bugs. Snapshots/backups/restore drills are an **independent** requirement.

## 15. Production Configuration Review Checklist

- [ ] Both nodes run on sufficiently independent failure domains, yet **truly share one shared filesystem**.
- [ ] Filesystem/lock manager verified for exclusivity, sync, and crash release semantics.
- [ ] `journal-directory`, `bindings-directory`, `paging-directory`, `large-messages-directory` resolve to the same underlying data on both nodes.
- [ ] If `node-manager-lock-directory` is customized, it uses the **same lock domain**, not two local directories.
- [ ] Configured roles: primary uses `<shared-store><primary>`, backup uses `<shared-store><backup>`.
- [ ] Explicit decision made for `failover-on-shutdown` and `allow-failback`.
- [ ] Connectors/acceptors have accurate names/hosts/ports reachable from **clients**.
- [ ] Cluster configuration and credentials follow HA requirements, using non-default passwords.
- [ ] Broker `persistent=true`; producers requiring durability use `PERSISTENT` and transaction commits.
- [ ] Backup capacity is sufficient for **100%** of workload when primary fails.
- [ ] Shared storage has sufficient IOPS, read latency, space, alerts, and measured RTO.
- [ ] Passive process is not infinitely restarted by health checks just because its acceptor is closed.
- [ ] Core client HA URL/reconnect policy tested on the exact version; other protocols tested separately.
- [ ] Consumers/producers handle blocked calls, rollbacks, retries, and idempotency via business event IDs.
- [ ] **Consistent** backups/snapshots and restore drills exist; shared-store HA has no independent data replica.
- [ ] Tested clean stop vs. crash, storage outage, failback, ACK after DB commit, and duplicates.
- [ ] Fencing/storage lock runbook exists; **never manually delete journal/lock files** without certainty the old node has stopped writing.

## 16. Self-Check Questions

1. Why should a shared-store HA pair have only **one active broker**?
2. Does the backup continuously copy messages from the primary over the network like replication?
3. Why must `bindings`, `paging`, and `large messages` be shared alongside the journal?
4. How do `primary`/`backup` differ from `active`/`passive` after failover?
5. Why isn't both hosts having `/srv/artemis-ha` proof of a shared store?
6. If the primary loses network connectivity while still holding the journal lock, is the backup guaranteed to become active immediately?
7. How does default `failover-on-shutdown=false` affect a clean-stop test?
8. Why can `allow-failback=true` cause a **second** client interruption?
9. Why might a Core JMS client with `ha=true` still require idempotency after failover?
10. When the shared SAN/NAS dies completely, can the shared-store pair recover via the backup broker?
11. If a consumer commits to the DB but fails to ACK JMS before a crash, can the message reappear on the backup?
12. Why isn't a healthy running backup broker process enough to report HA "ready"?
13. Which test proves **storage recovery** separately, and which proves **client reconnect**?
14. Does shared-store HA replace backups and disaster recovery?

**Hints:** (1) exclusive lock/store ownership; (2) no; (3) preserves queues/cursors/payloads; (4) configured role vs. runtime state; (5) mount sources could differ; (6) no; (7) clean stop does not auto-takeover; (8) B steps down for A; (9) in-flight/ACK/transaction state is not completely in persistent store; (10) no; (11) yes, inbox needed; (12) still passive/does not hold lock; (13) seed→failover→drain with new client vs. keeping client alive across crash; (14) no.

## 17. Official Documentation and Further Reading

- [Apache ActiveMQ Artemis — High Availability and Failover](https://artemis.apache.org/components/artemis/documentation/latest/ha.html): terminology primary/backup/active/passive, `shared-store`, locking, `failover-on-shutdown`, `allow-failback`, and client failover.
- [Apache ActiveMQ Artemis — Persistence](https://artemis.apache.org/components/artemis/documentation/latest/persistence.html): `journal-directory`, `bindings-directory`, `node-manager-lock-directory`, journal sync, and shared storage.
- [Apache ActiveMQ Artemis — Clusters](https://artemis.apache.org/components/artemis/documentation/latest/clusters.html): `cluster-connections`, static connectors, topology, and broker cluster credentials.
- [Apache ActiveMQ Artemis — Core Client Failover](https://artemis.apache.org/components/artemis/documentation/latest/client-failover.html): Core client `ha`, reconnect attempts, failover attempts, and error listeners.
- [Apache ActiveMQ Artemis — Command Line Interface](https://artemis.apache.org/components/artemis/documentation/latest/using-cli.html): creating broker instances, HA options, and process operations.
- [Apache ActiveMQ Artemis — Examples](https://artemis.apache.org/components/artemis/documentation/latest/examples.html): official HA, shared-store, and client reconnect examples.
- [Apache ActiveMQ Artemis — Configuration Reference](https://artemis.apache.org/components/artemis/documentation/latest/configuration-index.html): verifying properties and schema for your exact Artemis version.

> **Conclusion:** **Artemis shared-store HA = two independent brokers + one shared storage set + exclusive ownership lock + role-transition policy.** The backup takes over the **same journal/bindings/paging/large messages**, without replicating messages over the network like replication HA. Correct configuration must go hand in hand with reliable storage locking, client HA topology, ACK/transaction/idempotency handling, and tests for clean stop, crash, failback, and storage outages; **a backup broker cannot rescue corrupted or failed shared storage**.
