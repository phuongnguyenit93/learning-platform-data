# Classic Shared-File-System and JDBC Master/Slave with Locking Mechanisms

> **Chapter:** High Availability  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — exploring ActiveMQ Classic/Artemis in asynchronous Java/JMS communication.  
> **Direct Scope:** Two **shared-persistence-store master/slave HA models of ActiveMQ Classic**: **KahaDB on a shared file system** and **pure JDBC persistence on a shared database**, with **shared file lock, database lock, and database lease** mechanisms. All configurations in this lesson belong to **Classic `activemq.xml`**, **not Artemis `broker.xml`**.

## 1. The Problem: ActiveMQ Classic A Dies, B Must Take Over the Same Backlog

An order service sends the command `ShipOrder(orderId=ORD-100)` to the `ha.demo.orders` queue. Broker A is active; broker B is already started in standby. After the producer sends a persistent message and commits successfully, but before the consumer ACKs, host A dies.

The system needs:

1. **At most one active broker** permitted to write to the same message store at any given time.
2. Broker B to take over and read the **exact queue data already committed by A** without requiring producers to replay the entire backlog.
3. Java clients to try connecting to both endpoints A/B, rather than a single fixed IP.
4. After failover, if broker A comes back, it **waits for the lock** rather than automatically seizing the active role from B.
5. If a network partition/storage issue occurs, locking and **fencing** prevent both brokers from modifying data simultaneously.

Both models solve this via **a single shared data source**:

~~~mermaid
flowchart TD
    P["OpenWire Java clients: failover:(A,B)"] --> A["Classic broker A"]
    P --> B["Classic broker B"]
    A --> L{"Lock owner?"}
    B --> L
    L -->|Shared KahaDB| FS[("Shared filesystem + file lock")]
    L -->|Pure JDBC| DB[("Shared database + lock/lease")]
    L --> AC["One ACTIVE: accepts connections, send, ACK"]
    L --> ST["STANDBYs: wait for permission to use store"]
~~~

**Not active/active:** Multiple broker processes may be running, but **only one broker** holds the master role and serves clients; adding standby nodes **does not increase throughput** of a single queue or message store.

**Not automatic data replication between two disks:** Both KahaDB shared FS and pure JDBC rely on **a single shared backing store**. If that SAN/database goes completely down, both A and B may become unavailable. Broker availability does not replace HA/backup for the storage layer.

### Objectives

Learners will be able to configure two brokers, understand *acquire lock → active → keepalive → lock loss → takeover*, use Failover Transport in a Classic OpenWire client, verify message survival across failover, and evaluate split-brain, stale lock, lease, and DB downtime failures.

## 2. Common Mechanism: Whoever Holds the Storage Lock Becomes Active

### 2.1. Master/Slave Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> ACTIVE: Acquire lock succeeds
    STARTING --> WAITING: Lock is held
    WAITING --> ACTIVE: Acquire lock after old owner leaves
    ACTIVE --> STOPPING: Shutdown or lock loss detected
    WAITING --> STOPPING: Operator stops standby
    STOPPING --> [*]
~~~

A broker only becomes **active** when the storage mechanism grants it ownership. Other brokers wait in a loop retrying lock acquisition; when the active shuts down cleanly and releases the lock, a standby acquires the lock, recovers the store, and opens its transport connector. When the active crashes unexpectedly, the time until the lock is released or the lease expires depends on the OS, FS/DB, network, and failure detection time.

| State | Permission on Shared Store | What the OpenWire Client Sees |
|---|---|---|
| **ACTIVE/master** | Valid read/write and commit permission | Listener/transport connector is active |
| **STANDBY/slave** | Not yet allowed to act as writer | Does not serve JMS connections as an active |
| **FAILOVER** | Old owner loses permission, standby competes for lock | Client experiences interruption and tries other endpoint |
| **STORAGE OUTAGE** | No broker guaranteed safe read/write | There may be **no active at all**, even while processes remain running |

Since **ActiveMQ Classic 5.7**, persistence adapters feature **pluggable storage lockers**. Typically **KahaDB** uses `shared-file-locker` and **pure JDBC** uses `database-locker`; `lease-database-locker` can be chosen when requirements warrant it. The *locker* determines writer ownership; the *persistence adapter* stores the messages. Changing the locker **does not automatically move messages to a different backend**.

### 2.2. Do Not Confuse a Storage Lock with a JMS Consumer Lock

- **File lock/DB lease** protects **the entire broker's ownership over the message store**.
- **Exclusive consumer** protects **delivery ownership from a queue to a consumer**.
- **JMS commit/ACK** marks the state of a sent/received message.
- **Application DB transaction/idempotency** protects the business effect.

A proper storage lock does **not** mean a consumer will never receive a message twice. If A stops between a DB commit and a JMS ACK, B may redeliver a message whose side effect the application already executed. Broker HA does not create exactly-once semantics at the DB/API layer.

## 3. Classic Shared-File-System Master/Slave with KahaDB

### 3.1. The Shared Directory Must Truly Be a Single Backing Store

Both brokers must access the **same KahaDB directory** on a SAN or distributed/shared filesystem:

~~~text
broker-a:/srv/activemq-ha/kahadb ──┐
                                   ├── SAME physical filesystem
broker-b:/srv/activemq-ha/kahadb ──┘
~~~

Two local disks on two hosts with the same path string are **not shared storage**. In that case, each broker can acquire its own private lock and become two active brokers with diverging data.

Critical requirements:

1. Distributed file locking properly supports the lock mechanism used by Java/Classic across **two different hosts**.
2. The filesystem maintains metadata/data consistency without caching that causes two hosts to misread lock state.
3. The active node's lock is released or has an appropriate timeout when the process/host dies.
4. Storage and the orchestrator can **fence the old active** when it loses its lock or accesses storage unsafely.
5. Consistent snapshots/backups and HA of the shared filesystem itself are tested.

Apache documentation warns: some **OCFS2** implementations do not support the flock/POSIX locks Java expects; with **NFSv3**, locks can hang after a client crash, preventing the standby from taking over. **NFSv4** has a lease mechanism, yet does not automatically guarantee safety across every server/mount/version. Always test on the exact OS, JVM, FS driver, and storage.

### 3.2. KahaDB + `shared-file-locker` Configuration

In ActiveMQ Classic `conf/activemq.xml`, the persistence configuration **inside `<broker xmlns="http://activemq.apache.org/schema/core">`**:

~~~xml
<persistenceAdapter>
    <kahaDB directory="/srv/activemq-ha/kahadb"
            lockKeepAlivePeriod="10000">
        <locker>
            <shared-file-locker lockAcquireSleepInterval="5000"/>
        </locker>
    </kahaDB>
</persistenceAdapter>

<transportConnectors>
    <transportConnector name="openwire"
        uri="tcp://0.0.0.0:61616"/>
</transportConnectors>
~~~

On **broker A**, the surrounding element has attributes:

~~~xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="classic-fs-a"
        persistent="true"
        schedulerSupport="false"
        deleteAllMessagesOnStartup="false">
    <!-- Place persistenceAdapter/transportConnectors here -->
</broker>
~~~

These are **XML fragments to insert into an existing XBean/Spring configuration**, not two broker elements to copy verbatim into the same file. The root `<beans>`, security, namespaces, management, and other components must remain intact. Classic enforces element ordering for some child elements per XSD; verify against the sample file for your exact version.

Meaning:

- `directory` is the **path to the same shared backing FS** used by both nodes.
- `lockAcquireSleepInterval="5000"`: standby waits ~5 seconds between lock acquisition attempts. Not a guarantee of RTO = 5 seconds.
- `lockKeepAlivePeriod="10000"`: active verifies the validity of the shared-file lock. **Do not set to 0**; Classic documentation warns that modifying/deleting the lock file while keepalive is off can result in **two masters and KahaDB corruption**.
- `persistent="true"` combined with sending `DeliveryMode.PERSISTENT` messages makes messages durable when the store is reliable.
- `deleteAllMessagesOnStartup="false"` is critical: setting true can wipe data that the standby needs to recover on takeover.

### 3.3. Broker B and Limitations of Single-Host Testing

B has the **same** KahaDB directory and locker, but its own node name:

~~~xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="classic-fs-b"
        persistent="true"
        schedulerSupport="false"
        deleteAllMessagesOnStartup="false">
    <!-- Same KahaDB /srv/activemq-ha/kahadb -->
    <!-- OpenWire on host broker-b -->
</broker>
~~~

If A/B are on **two hosts**, both can use port 61616. If testing two instances on **one host**, you must separate ports (e.g., 61616 and 61617), JMX/management ports, and auxiliary process data, while still pointing to **one shared store**. Two processes on the same host only let you observe locking; they **do not** verify host-level HA.

**Scheduler:** With ActiveMQ Classic, scheduled-job state does not necessarily live inside the persistence adapter itself. If using `schedulerSupport="true"`, configure an appropriate `dataDirectory`/scheduler store path on shared storage and verify scheduled messages survive takeover. The lab example **disables the scheduler** to avoid nodes A/B using two independent scheduler data directories.

### 3.4. File Lock Failure Matrix

| Incident | Correct Behavior | Risk / What to Verify |
|---|---|---|
| Master stops cleanly | Releases lock, standby acquires lock and recovers KahaDB | Store intact, one OpenWire connector active |
| Master process is killed | OS/FS must validly release lock | Stale lock increases RTO |
| Manually modifying/deleting lock file | **Not permitted** in normal operations | Both brokers can become active simultaneously and corrupt store |
| NFS locks not properly supported | Failover is unsafe | Split-brain, corruption, or standby waits forever |
| Shared filesystem dies | Neither broker can safely access data | Shared storage is a common failure domain |
| Master loses storage connectivity but retains client connections | Master must stop/fence properly | Old side effects continue while new standby operates |

**Never delete the KahaDB lock file to "force failover".** If the standby waits too long, investigate the lock owner, mount status, broker logs, and whether the old master has truly been fenced.

## 4. Classic JDBC Master/Slave: Pure JDBC Persistence and Database Lock

### 4.1. The JDBC Store Holds Messages, Not Just Locks

In the **pure JDBC master/slave** model, both A/B use the **same JDBC persistence adapter** pointing to the **same DB schema/tables** holding message/queue state. Only the broker holding the database lock/lease becomes active. Compared to shared-FS KahaDB, JDBC traverses driver/SQL transactions, the database server, WAL/redo logs, and sometimes network round trips.

**Do not confuse this with KahaDB + database lease locker:** you can use a DB *only to elect the master* while still storing messages in KahaDB; that is a different hybrid model. This section uses **`jdbcPersistenceAdapter`** to actually store messages in the RDBMS.

### 4.2. Preparing a Dedicated Database for an HA Group

PostgreSQL lab example:

~~~sql
-- Run on an admin connection; do not create a DB inside a SQL transaction.
CREATE ROLE amq_ha LOGIN PASSWORD 'lab-only-password';
CREATE DATABASE amq_ha OWNER amq_ha;
~~~

Use literal passwords only in the lab; production requires TLS, secret injection, least-privilege permissions, database backups, and HA. Both Classic brokers in the **same HA group** point to that exact **database/table set**; do not point independent active brokers from another system at the same tables.

On **both A and B**, you need:

- JDBC driver `org.postgresql.Driver` on the **broker classpath**, not just in the Java client's Maven classpath.
- If using a pool such as `org.apache.commons.dbcp2.BasicDataSource`, a compatible DBCP2 library on the broker classpath.
- Database user privileges to create/read/write ActiveMQ tables according to your organization's DDL/pre-provisioning policy.
- Same JDBC persistence schema, logical DB endpoint, compatible broker versions; appropriate connection/transaction timeouts and DB monitoring.

### 4.3. XBean: DataSource Bean Outside `<broker>`, Adapter Inside `<broker>`

In the Spring `<beans>` root of `conf/activemq.xml`, define the DataSource:

~~~xml
<!-- Spring namespace, outside the <broker> element. -->
<bean id="ha-ds"
      class="org.apache.commons.dbcp2.BasicDataSource"
      destroy-method="close">
    <property name="driverClassName"
              value="org.postgresql.Driver"/>
    <property name="url"
              value="jdbc:postgresql://db-ha.internal:5432/amq_ha?sslmode=require"/>
    <property name="username" value="${ha.db.user}"/>
    <property name="password" value="${ha.db.password}"/>
    <property name="maxTotal" value="20"/>
</bean>
~~~

This configuration requires a Spring `PropertyPlaceholderConfigurer` or equivalent mechanism reading `ha.db.user`/`ha.db.password` from the broker's secrets/credentials file. Do not copy an XML fragment as a standalone file without root Spring namespaces and placeholder resolvers.

Inside `<broker>` on each node:

~~~xml
<persistenceAdapter>
    <jdbcPersistenceAdapter dataSource="#ha-ds"
            lockKeepAlivePeriod="5000">
        <locker>
            <lease-database-locker
                lockAcquireSleepInterval="10000"/>
        </locker>
    </jdbcPersistenceAdapter>
</persistenceAdapter>

<transportConnectors>
    <transportConnector name="openwire"
        uri="tcp://0.0.0.0:61616"/>
</transportConnectors>
~~~

Node A should have attributes:

~~~xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="classic-jdbc-a"
        persistent="true"
        schedulerSupport="false"
        deleteAllMessagesOnStartup="false">
    <!-- JDBC persistenceAdapter + transportConnectors -->
</broker>
~~~

Node B uses `brokerName="classic-jdbc-b"`, the same DB/tables/locker, and its own endpoint. **The lease database locker requires distinct broker identifiers** (or separate `leaseHolderId` configuration) to distinguish owners. You cannot start two independent active brokers both writing to the same set of tables and call it a "cluster".

### 4.4. Default Database Locker vs. Lease Database Locker

| Mechanism | `database-locker` | `lease-database-locker` |
|---|---|---|
| How the store is protected | Holds a long-lived JDBC/DB table lock transaction | Writes an expiring lease and renews it periodically |
| Master crash | DB must detect dead TCP/session to release lock | Standby waits for lease expiration before claiming |
| DB failover | Old transaction may roll back/be lost | Lease can survive DB failover if backend preserves state |
| Resources | Long-lived lock-holding transaction/connection | Renew/poll/clock consistency |
| Primary risk | Half-open socket holds lock, slow takeover | Clock skew, GC pauses, false lease expiration |
| Pure JDBC adapter default | **Database locker** per Classic docs | Must be explicitly selected if lease is desired |

Example using the **traditional database-locker** replacing the `<locker>`/adapter above:

~~~xml
<persistenceAdapter>
    <jdbcPersistenceAdapter dataSource="#ha-ds"
            lockKeepAlivePeriod="10000">
        <locker>
            <database-locker
                lockAcquireSleepInterval="5000"/>
        </locker>
    </jdbcPersistenceAdapter>
</persistenceAdapter>
~~~

These are **mutually exclusive configurations**; do not declare both `database-locker` and `lease-database-locker` in the same persistence adapter.

With `database-locker`, a lock transaction is held long-term on the lock table. If the broker crashes, the DB may not notice the dead connection until TCP timeout; the standby therefore waits a long time.

With `lease-database-locker`:

- The active broker renews the lease before expiration; the standby polls to claim it once the old lease expires.
- Per Classic documentation, **`lockAcquireSleepInterval > lockKeepAlivePeriod`** is required. For example, `10000 ms > 5000 ms` as configured above.
- Broker name/lease holder must be unique. Clocks of brokers and the database must be synchronized, or drift compensated via features like `maxAllowableDiffFromDBTime` where supported.
- Do not set the lease too short merely to lower RTO: GC pauses, DB/network stalls, or clock skew can cause the old owner's lease to expire before it has actually stopped working.

**Do not use SQL UPDATE/DELETE on the lock table to force master election** unless you have proven the old owner has stopped/been fenced. DB lock tables are an internal broker synchronization mechanism, not a queue manipulation API.

## 5. Lock Parameters, Fencing, and Split-Brain

### 5.1. Settings You Must Understand Before Tuning

| Parameter | Location | Meaning |
|---|---|---|
| `useLock` | Persistence adapter | Enables/disables locking; **never set to false** in shared-store HA |
| `failIfLocked` | Locker | True causes standby to fail startup if lock is not immediately available; normally standby must wait |
| `lockAcquireSleepInterval` | Locker | Interval between lock acquisition attempts; not total RTO |
| `lockKeepAlivePeriod` | Persistence adapter | Interval at which active checks/renews ownership |
| `leaseHolderId` | Lease locker (version-dependent) | Owner identifier, overriding `brokerName` when configured properly |
| `maxAllowableDiffFromDBTime` | Lease locker | Adjusts for clock drift against the database when needed |

Specifically for `shared-file-locker`, Classic docs warn that keeping `lockKeepAlivePeriod=0` can prevent detecting that the lock file was deleted/modified; the standby acquires the lock and both become active → **KahaDB corruption**.

### 5.2. Split-Brain Failure Mode

~~~text
t0  A is active and holds lock/lease; B is standby.
t1  A loses connectivity to storage but keeps TCP client connections open.
t2  Storage considers A's lock/lease expired; B takes active ownership.
t3  A is not fenced and can continue serving or causing side effects.
~~~

The safety condition is that **the old master must lose write permission / be fenced** when the new master is permitted to take over. Supporting mechanisms include host power fencing, storage fencing, exclusive volume attach, lock/lease correctness, or strict orchestration. **Failover Transport does not solve split-brain**; it simply switches client connections to an available endpoint.

Do not simulate split-brain by deleting lock files or breaking DB sync in production. Storage/network fault tests should only be run in disposable labs with snapshots/backups.

### 5.3. KahaDB + Lease Database Locker Is a Different Variant

Classic 5.9+ can use `lease-database-locker` **with KahaDB**, meaning:

~~~text
Message persistence: KahaDB files
Master ownership:    database lease
~~~

This case is **not pure JDBC master/slave**, because messages still reside in KahaDB. Both nodes must still use the same KahaDB store or a separate supported replication mechanism. Classic documentation requires certain `dataSource`/`statements` settings on the locker and a compatible exception handler when combining them; do not simply change XML tag names and assume messages are stored in the DB.

## 6. Classic Client Failover Transport: Reconnecting Does Not Guarantee Commit

In both master/slave models, only the master holding the lock is allowed to open the transport connector for clients. A Java OpenWire client should know **both candidate endpoints**, for example:

~~~text
failover:(tcp://broker-a:61616,tcp://broker-b:61616)?randomize=false&maxReconnectDelay=2000&timeout=10000
~~~

Options:

- `failover:(A,B)`: ActiveMQ Classic **OpenWire client** attempts to connect to the listed brokers. When A disconnects, the client retries B or A per policy.
- `randomize=false`: tries the list in order; **does not force A to be master**. If B holds the lock, A is standby and the client can only connect to B.
- `maxReconnectDelay=2000`: caps the delay between reconnect attempts; does not guarantee a 2-second total takeover time.
- `timeout=10000`: bounds how long a **send operation** blocks during failover. **Not** a hard timeout for the entire JMS transaction or application request.
- No endpoint active because storage is unavailable: the client may keep reconnecting; retry/deadline policy is managed by the application.

**This URI is not portable to the Artemis Core client.** Artemis has its own connector/HA topology; native AMQP/STOMP clients also do not understand all Classic `failover:` options. Each protocol has its own reconnection mechanics.

### 6.1. Hard-to-Observe Failure Windows

| Moment A Fails | What the Client Can Know | Action |
|---|---|---|
| Before `send()` | Message not sent | Send once connection is ready |
| After `send()`, before JMS `commit()` | Transaction not confirmed | Controlled rollback/retry |
| Broker committed, response to client lost | **Uncertain whether commit succeeded** | Keep same `eventId` on retry, idempotent consumer |
| Consumer wrote DB, before JMS ACK/commit | Broker may redeliver | Use unique business key/dedup |
| Consumer transacted session undergoes failover | Client may replay in-flight transaction or throw rollback exception | Handle `TransactionRolledBackException`/reconnect and verify state |

Per Classic documentation, Failover Transport can replay transactions and track redeliveries; however, when safe conditions cannot be re-established, it may throw `javax.jms.TransactionRolledBackException`. Do not assume "client reconnect succeeded" means "all old transactions automatically committed exactly once".

**Trust boundary:** persistent queue messages + durable store + confirmed JMS commit reduce data loss across broker restarts, but do not mean a message is processed only once by the business system. Either producer resends due to lost responses or consumer redeliveries can create duplicate business effects.

## 7. Java/JMS Lab with ActiveMQ Classic

### 7.1. Choosing a Client with Matching JMS Namespace

The example uses **ActiveMQ Classic 5.19.x** (the branch using `javax.jms.*`) and Java 17. Minimal POM for a standalone Maven project:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <activemq.version>5.19.12</activemq.version>
</properties>
<dependencies>
    <dependency>
        <groupId>org.apache.activemq</groupId>
        <artifactId>activemq-client</artifactId>
        <version>${activemq.version}</version>
    </dependency>
</dependencies>
~~~

`5.19.12` is a pinned client example in the Classic 5.19 branch matching release status docs as of November 2026; verify actual broker/JDK compatibility and dependencies before running. **Classic 5.x uses `javax.jms.*`**; for Classic 6.x, switch to Jakarta Messaging with the appropriate client. **Do not** mix Artemis client's `jakarta.jms.*` and Classic 5.x's `javax.jms.*` in the same Java code.

Use environment variables `AMQ_USER`/`AMQ_PASSWORD` and `send`/`consume` permissions on queue `ha.demo.orders`. Both brokers must share the same security policy; otherwise failover may switch to the new broker only to fail with `JMSSecurityException`.

### 7.2. Complete Java 17 Program

Modes:

- `send E100`: publishes one persistent `TextMessage` and commits JMS.
- `receive`: receives one message, prints `JMSMessageID`, `JMSRedelivered`, and commits (ACK).
- `hold`: receives a message and **holds it uncommitted for 90 seconds**. Used to observe what happens if client/broker loses connectivity; after timeout, rolls back.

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

public final class ClassicHaLab {
    private static final String URL =
        "failover:(tcp://broker-a:61616,tcp://broker-b:61616)"
        + "?randomize=false&maxReconnectDelay=2000&timeout=10000";

    private static final String QUEUE = "ha.demo.orders";

    public static void main(String[] args) throws Exception {
        if (!validArgs(args)) {
            System.out.println("ClassicHaLab send <eventId>");
            System.out.println("ClassicHaLab receive");
            System.out.println("ClassicHaLab hold");
            return;
        }

        String user = requiredEnv("AMQ_USER");
        String password = requiredEnv("AMQ_PASSWORD");

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(URL);
        Connection connection = factory.createConnection(user, password);

        try {
            Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue(QUEUE);

                switch (args[0]) {
                    case "send" -> send(session, queue, args[1]);
                    case "receive" -> consume(
                        connection, session, queue, false);
                    case "hold" -> consume(
                        connection, session, queue, true);
                    default -> throw new AssertionError();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void send(
            Session session, Queue queue, String eventId)
            throws Exception {

        MessageProducer producer = session.createProducer(queue);
        try {
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);
            TextMessage message = session.createTextMessage(
                "{\"eventId\":\"" + eventId
                + "\",\"operation\":\"ShipOrder\"}");
            message.setStringProperty("eventId", eventId);

            try {
                producer.send(message);
                session.commit();

                System.out.printf(
                    "SEND_COMMITTED eventId=%s JMSMessageID=%s%n",
                    eventId, message.getJMSMessageID());
            } catch (Exception failure) {
                attemptRollback(session, failure);
                throw failure;
            }
        } finally {
            producer.close();
        }
    }

    private static void consume(
            Connection connection, Session session, Queue queue,
            boolean hold) throws Exception {

        MessageConsumer consumer = session.createConsumer(queue);
        try {
            connection.start(); // Required for synchronous receive.
            Message message = consumer.receive(15000);

            if (message == null) {
                System.out.println("RECEIVE_TIMEOUT");
                return;
            }

            try {
                if (!(message instanceof TextMessage text)) {
                    throw new IllegalArgumentException(
                        "Expected TextMessage");
                }

                System.out.printf(
                    "RECEIVED eventId=%s JMSMessageID=%s "
                    + "redelivered=%s%n",
                    text.getStringProperty("eventId"),
                    text.getJMSMessageID(),
                    text.getJMSRedelivered());

                if (hold) {
                    System.out.println(
                        "HOLD_UNCOMMITTED; you can test lab failover");
                    Thread.sleep(90_000);
                    session.rollback();
                    return;
                }

                // Production: process side effect idempotently by eventId
                // before committing JMS delivery.
                session.commit();
                System.out.println("RECEIVE_COMMITTED");
            } catch (Exception failure) {
                attemptRollback(session, failure);
                throw failure;
            }
        } finally {
            consumer.close();
        }
    }

    private static void attemptRollback(
            Session session, Exception original) {
        try {
            session.rollback();
        } catch (JMSException rollbackFailure) {
            original.addSuppressed(rollbackFailure);
        }
    }

    private static boolean validArgs(String[] args) {
        if (args.length == 2 && "send".equals(args[0])) {
            return args[1].matches("[A-Za-z0-9_-]{1,60}");
        }
        return args.length == 1 &&
            ("receive".equals(args[0]) || "hold".equals(args[0]));
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Missing environment variable " + name);
        }
        return value;
    }
}
~~~

**Accurate observations:**

- When **sending**, `connection.start()` is not needed; `Session.commit()` confirms the JMS transaction.
- When **receiving**, the connection must be started before synchronous receive; `commit()` on a transacted session performs the ACK.
- `hold` is only for **isolated labs** to create an in-flight message. If broker failover occurs between receive and rollback, behavior depends on client reconnect/session recovery and policy, not a deterministic test.
- Do not use `JMSMessageID` as the deduplication key if the producer resends a new message copy. Use a business-assigned `eventId` preserved across retries.
- A JMS `Session` must not be used concurrently from multiple threads; separate test processes use separate contexts/sessions.

### 7.3. Running the Java Lab

Replace `broker-a` and `broker-b` with real hostnames/IPs in `URL`. If two instances run on the same machine with ports 61616/61617, update the URL accordingly. Run from your IDE or build your **lab application's** Maven project per your setup; no broker source modification is needed.

Example sequence:

~~~text
1. ClassicHaLab send E100
2. Stop active broker A, wait for broker B takeover
3. ClassicHaLab receive
4. ClassicHaLab send E101
5. ClassicHaLab receive
~~~

Expect E100 and E101 to be received/committed across the two independent checks. If the queue has leftover messages, results may skew; clean **lab data only**, never purge production queues.

## 8. Lab A — Shared KahaDB: Takeover via File Lock

### 8.1. Mandatory Preflight

1. Prepare two Classic broker instances of **compatible versions**, separate `activemq.xml` files, and separate hosts/ports.
2. Both point to the same KahaDB directory via a **shared filesystem with verified file locking**.
3. Enable locking, `lockKeepAlivePeriod>0`, `deleteAllMessagesOnStartup=false`; both have compatible persistence/security configurations.
4. Start A then B. Observe logs: A acquires the file lock and opens the OpenWire connector; B **waits for the lock**.
5. Verify **only one endpoint serves OpenWire**. Process B running does not prove B is active.

### 8.2. Clean Failover Verification Test

1. Confirm `ha.demo.orders` is empty with no external consumers outside the lab.
2. Run `ClassicHaLab send E100`, wait for `SEND_COMMITTED E100`.
3. Measure queue depth and record the ID.
4. **Cleanly stop broker A** using the management service/script for that exact instance; do not delete/edit KahaDB files.
5. B acquires the file lock, recovers the journal, and opens its transport connector.
6. Run `ClassicHaLab receive`, read E100 and `RECEIVE_COMMITTED`; queue returns to 0.
7. Start A back up. A must wait as standby while B remains active.

### 8.3. Controlled Crash Test

Repeat with `send E102`, but replace the clean stop with forcefully killing **broker A's process** in a test environment with snapshots/backups. Target only the exact PID of the lab process; **do not** kill the shared filesystem or storage service. Wait for B to take over and then receive E102.

Observations:

- Only one broker holds the file lock/active connector at a time.
- Persistent messages **committed before the crash** remain readable from B if storage preserves durability.
- Messages **in-flight and un-ACKed** may be redelivered. If DB side effects already occurred before JMS ACK, idempotency is required.
- Actual takeover time includes crash detection, lock release, storage recovery, and client reconnect; never equate it with `lockAcquireSleepInterval`.

**Do not try to trigger real split-brain** by deleting lock files, breaking mounts, or disabling fencing in production.

## 9. Lab B — Pure JDBC Master/Slave and Database Lease

### 9.1. Preflight

1. Both brokers share **one database and message tables** for the HA group, with compatible versions/DDL.
2. JDBC driver/pool and security properties are properly loaded on both.
3. Choose **one** locker: `database-locker` or `lease-database-locker`, never both.
4. For lease: distinct `brokerName`/`leaseHolderId`; `lockAcquireSleepInterval > lockKeepAlivePeriod`; synchronized clocks and DB endpoints with suitable timeouts/HA.
5. Start A then B; verify A acquires the DB lock/lease, B waits, and only A serves OpenWire.

### 9.2. Verification

1. Send `E200` via `ClassicHaLab`, wait for JMS commit to succeed.
2. Cleanly stop A; observe B acquiring the lock/lease, loading the same database store, and opening its listener.
3. Receive E200 on B and commit; confirm the message is no longer in the queue.
4. Restart A: node A must wait, without deleting data or seizing B's lock.
5. In another lab run, crash active A and measure how long it takes the DB locker to release the transaction or the lease to expire. Do not infer total RTO solely from the polling interval.

### 9.3. Database Outage Differs from Broker Outage

If PostgreSQL/the database becomes unavailable:

- A may lose its lock and have to stop to protect the store.
- B also cannot acquire the lock **or** read messages until the DB recovers.
- Client Failover Transport keeps trying endpoints, but there may be no valid active broker.
- Database replication/failover can help, but you must verify **WAL durability, lock state consistency, transaction replay, and endpoint switching**.

**Broker HA cannot mask a single point of failure in a shared database.** If a DB replica is not sufficiently synchronized before the primary dies, you cannot claim RPO=0 just because B promotes to active.

## 10. Failure Matrix: Which Scenarios Does HA Handle?

| Scenario | Shared KahaDB FS | Pure JDBC | Verification |
|---|---|---|---|
| Master clean stop | Releases file lock | Releases DB lock/lease | New single active, queue continuity |
| Master process crash | FS must release or safely reclaim lock | DB session/lease must release/expire | Actual time, recovery logs |
| Client → A network lost, A keeps lock | B **remains standby** | B **remains standby** | No takeover just because client timed out |
| Shared storage dies | Neither has a safe store | DB down, neither has a store | Storage HA/backups |
| Bad lock or unfenced old master | KahaDB corruption/split-brain | Old lease owner still causes side effects | Fencing, single writer only |
| Stale NFS lock | Standby may fail to take over | Not applicable to file locker | FS mount/lock semantics |
| DB half-open connection | Not applicable | Transaction locker may wait long | DB TCP timeout/lease |
| Long GC pause / clock drift | Slow keepalive | Risk of false lease expiration | Headroom, clock sync |
| Producer commit response lost | Uncertain outcome | Uncertain outcome | Stable `eventId`/outbox |
| Old snapshot restore | ACKed messages may reappear | DB PITR may reintroduce messages | RPO + dedup |

### 10.1. Metrics and Runbook

**Broker:**

- Active broker name, locker state, acquire/release duration, standby count.
- Only one OpenWire listener active per HA group; client reconnect failures.
- Queue ready/delivering, consumer count, enqueue/dequeue, redelivery/DLQ.
- Startup/recovery duration, send/commit latency, uncertain outcomes.

**KahaDB/shared FS:**

- File lock errors, mount availability, disk latency/fsync, KahaDB journal growth.
- Count of NFS/SAN timeouts and lock release time upon crash.
- Snapshot age, restore drills, signs of split-brain/fencing failures.

**JDBC:**

- DB connections/lock waits, lease renewal failures, pool exhaustion.
- DB availability, transaction latency, WAL flush/replication lag, backup/PITR status.
- Long-lived locking transactions if using traditional `database-locker`.

**Application:** `eventId`, `JMSMessageID`, `JMSRedelivered`, transaction outcome, duplicate-detected count, idempotent business commit result. Do not log sensitive payloads or credentials.

### 10.2. "Two Processes Running" Is Not Healthy HA

A standby process that is alive and waiting for a lock is the **correct state**. Conversely, two OpenWire ports both accepting JMS traffic and two brokers both modifying one shared store is a **dangerous condition requiring immediate halt and investigation**, not active/active.

## 11. Choosing Shared Filesystem or Pure JDBC?

| Criterion | KahaDB Shared-File-System | Pure JDBC Master/Slave |
|---|---|---|
| Where is message data? | KahaDB journal on shared volume | RDBMS message tables / WAL |
| Common lock | Shared file lock | Transaction database locker or lease locker |
| Infrastructure dependencies | SAN/distributed FS with reliable locking | Shared DB, driver/pool, DB HA |
| Performance | KahaDB fits append-heavy broker workloads | SQL/DB/network overhead; requires benchmarking |
| Shared failure domain | Shared filesystem | Shared database |
| Takeover can be slow due to | Stale file lock, mount recovery, journal recovery | DB transaction/lease release, DB failover |
| Backup | Consistent snapshots of KahaDB and related data | Consistent DB backup/PITR |
| Split-brain prevention | FS lock + fencing | DB lock/lease correctness + clocks/fencing |
| Suitable when | SAN/FS supports locking and KahaDB performance is needed | Strong DBA team, DB governance needs, load fits SLO |

If the goal is to **increase throughput**, adding standbys to a shared store will not help. You need a cluster/partition design where **each active broker has its own store** and appropriate routing; that is not the single-writer HA model covered here.

**Difference from ActiveMQ Artemis:** Artemis has `broker.xml`, journal/JDBC stores, node manager, and replication/shared-store HA that differ from Classic. Do not copy `<kahaDB>`, `<jdbcPersistenceAdapter>`, or `failover:(...)` from Classic into Artemis expecting the same behavior.

## 12. Exercises and Self-Check Questions

1. A/B have the same path string `/var/lib/activemq/data` but on **two local disks**. Can B read messages A committed? **No**, that is not a shared store.
2. B waits forever after A crashes on NFSv3. Should you delete the lock file? **No**, investigate stale locking, verify A is fenced, and fix the FS backend.
3. A lease locker has `lockKeepAlivePeriod=10000` and `lockAcquireSleepInterval=5000`. Why is this wrong? Per Classic docs, lease requires **acquire sleep interval greater than keepalive period**.
4. The primary database dies with no replica. Can B read messages from local disk? **No**, pure JDBC requires the shared DB to operate.
5. A still has client connections but lost its storage lease, and B becomes active. Why is this risky? **The old master is not fenced**, creating split-brain or external side-effect risks.
6. A consumer successfully sent an email, then died before JMS ACK. After B takes over, can the email be sent twice? **Yes**, an idempotency key/outbox is needed.
7. Does adding three standbys to an HA group quadruple active throughput? **No**, there is still only one lock owner.
8. Why doesn't `randomize=false` force A to be master while B still holds the lock? Because it only sets the order **the client tries endpoints**, not lock ownership.
9. Does `schedulerSupport` require checking storage outside KahaDB? **Yes**, because the scheduler store can be separate from the persistence adapter.
10. Why is `JMSMessageID` unsuitable as a business idempotency key when a producer resends after failover? Each new publish may get a different `JMSMessageID`; use a stable `eventId`.

## 13. Official Documentation

- [ActiveMQ Classic — MasterSlave](https://activemq.apache.org/components/classic/documentation/masterslave): shared store HA types.
- [ActiveMQ Classic — Shared File System Master Slave](https://activemq.apache.org/components/classic/documentation/shared-file-system-master-slave): shared KahaDB, file lock, NFS/OCFS2, and scheduler.
- [ActiveMQ Classic — JDBC Master Slave](https://activemq.apache.org/components/classic/documentation/jdbc-master-slave): startup locking, takeover, and JDBC persistence.
- [ActiveMQ Classic — Pluggable Storage Lockers](https://activemq.apache.org/components/classic/documentation/pluggable-storage-lockers): `shared-file-locker`, `database-locker`, `lease-database-locker`, keepalive, and clock skew.
- [ActiveMQ Classic — Failover Transport Reference](https://activemq.apache.org/components/classic/documentation/failover-transport-reference): reconnect, timeout, and in-flight JMS transactions.
- [ActiveMQ Classic — JDBC Support](https://activemq.apache.org/components/classic/documentation/jdbc-support): adapters and RDBMS configuration.
- [ActiveMQ Classic — XML Configuration](https://activemq.apache.org/components/classic/documentation/xml-configuration): XBean/Spring namespaces and `activemq.xml`.
- [ActiveMQ Classic — Release Status](https://activemq.apache.org/components/classic/download/): Classic branches, JMS APIs, and JDK requirements.

**Conclusion:** Shared-file-system master/slave uses a **file lock** on **one KahaDB store**; JDBC master/slave uses a **DB lock or DB lease** on **one relational message store**. Both require a **single writer**, client reconnection via **Classic OpenWire Failover Transport**, a reliable storage backend, and fencing against split-brain. A good test proves **single active → committed messages remain readable after takeover → un-ACKed messages can redeliver → `eventId`/idempotency protects side effects**; never equate broker failover with business-level exactly-once processing.
