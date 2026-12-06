# JDBC Persistence and Database Dependencies in ActiveMQ Classic

> **Chapter:** Classic Storage  
> **Scope:** Apache ActiveMQ **Classic 5.x**, Java JMS, and an RDBMS used as the broker store. Examples use PostgreSQL, Spring XML in `activemq.xml`, and an OpenWire client. These configuration tags do not apply to ActiveMQ Artemis.

## 1. When to use the JDBC Persistence Adapter?

An operations team wants **persistent** messages on queue `billing.requests` to survive broker restarts, while using a centrally managed SQL database instead of local file storage. ActiveMQ Classic supports the **JDBC Persistence Adapter** to persist state into a database via JDBC.

Main flow diagram:

```mermaid
flowchart LR
    P["Java producer<br/>PERSISTENT message"] --> B["ActiveMQ Classic<br/>JDBC Persistence Adapter"]
    B <-->|"JDBC transactions"| D[("PostgreSQL<br/>message store")]
    B --> C["JMS consumer"]
    C -->|"ACK / session.commit"| B
```

**Critical trade-off:** Choosing JDBC places the database **directly on the broker's message processing path**. The broker does not merely need the DB at startup; it depends on DB connections, transactions, disk, locks, and recovery throughout message storage and removal.

A JDBC store is useful when an organization has suitable SQL infrastructure, wants centralized operational control, or needs Classic's **shared-database active/standby** model. However, **do not assume JDBC is better than KahaDB**: going through SQL typically adds round trips, contention, and database administration requirements. Evaluate based on actual throughput, latency, capacity, HA requirements, and recovery scenarios.

### Expected takeaways

- Which messages are persisted via JDBC and which are not.
- What the broker stores in SQL tables and the role of transactions/locking.
- How to configure `jdbcPersistenceAdapter` with a PostgreSQL `DataSource`.
- How to verify message survival across restarts using Java JMS.
- Failure modes caused by DB outages, connection pools, lock contention, and HA.
- Data guarantee boundaries: **a JDBC broker store does not automatically merge a consumer's database transaction with a JMS transaction**.

## 2. Storage mechanism: from JMS PERSISTENT to JDBC transaction

### 2.1. Conditions for a message to follow a durable path

A producer sends a message:

```java
producer.setDeliveryMode(DeliveryMode.PERSISTENT);
producer.send(session.createTextMessage("InvoiceRequested: INV-100"));
```

For the message to be stored as expected, all of the following must hold simultaneously:

1. The broker is configured with `persistent="true"`.
2. The active persistence adapter is genuinely **JDBC**, pointing to the correct database.
3. The message is sent with `DeliveryMode.PERSISTENT`, and the send transaction (if using a JMS transacted session) is **successfully committed**.
4. The RDBMS has sufficiently durable storage/transaction logs and does not suffer a failure that loses committed data per its guarantees.
5. The queue or durable topic subscription exists and is eligible to retain the message; a disconnected non-durable topic subscriber is not guaranteed to retain a backlog just because the message is persistent.

**There is no absolute "zero message loss" guarantee from a single `jdbcPersistenceAdapter` line.** End-to-end durability also depends on producer confirmation, transactions, RDBMS durability configuration, physical storage, backup/replication, and recovery procedures.

Conversely, `DeliveryMode.NON_PERSISTENT` **does not promise** survival across a broker restart. Do not expect the broker to automatically upgrade every message to persistent just because the JDBC store is enabled.

### 2.2. Write and confirmation path on producer send

```mermaid
sequenceDiagram
    participant P as JMS producer
    participant B as Classic broker
    participant DB as JDBC database
    P->>B: send persistent M1
    Note over B: Route to destination
    B->>DB: Write state/message per store transaction
    DB-->>B: Commit / database outcome
    B-->>P: Confirm send operation per JMS/protocol
    Note over DB: Message remains available for consumer when needed
```

The diagram illustrates **dependencies**, not that every frame or SQL statement executes in a single fixed step across all versions. How the broker batches writes, responds to sends, and executes transactions depends on JMS mode, transport, configuration, and version.

With a **JMS transacted session**, `send()` succeeding is not enough: the producer must also call `session.commit()`. If `commit()` fails or has an uncertain outcome due to network loss, the application cannot automatically assert whether the message was definitely received. Use a stable `eventId` on retries to reconcile duplicates.

### 2.3. Receive and acknowledgment path

When a consumer receives a persisted message:

```text
Persistent message in database
       |
Broker dispatches -> consumer receives -> processes
       |
       +-- ACK / JMS commit succeeds
       |      -> broker updates storage state
       |      -> no need to redeliver from that queue
       |
       +-- Un-ACKed / rollback / connection lost
              -> message may be redelivered per policy
```

**Dispatched does not mean deleted from durable storage.** While the consumer has not confirmed, the broker must retain enough state to decide on redelivery. Upon a valid ACK/commit, the broker updates message/subscription state via the persistence adapter. Whether physical rows/bytes vanish immediately or are reused internally should not be inferred from a single ACK metric alone.

## 3. What does the database actually store?

In the ActiveMQ Classic JDBC store, tables are typically created with names such as:

| Common table | Conceptual role | Do not misunderstand |
|---|---|---|
| `ACTIVEMQ_MSGS` | Stores messages or reference data/columns needed to recover persistent messages | One row does not necessarily equal one unique business order |
| `ACTIVEMQ_ACKS` | Acknowledgment-related state, especially for durable topic subscriptions | Not a table saying "every consumer has succeeded in business processing" |
| `ACTIVEMQ_LOCK` | Supports database locking when brokers use a shared JDBC store | Not an application business lock and should not be edited manually |

**Note:** Table names, schemas, columns, indexes, and SQL adapters may vary by version/dialect configuration. PostgreSQL typically folds **unquoted** identifiers to lowercase in the catalog. Do not write manual DML to modify `ACTIVEMQ_MSGS`/`ACKS`/`LOCK` or add triggers to these tables: the broker owns the store/schema logic.

A message sent to a queue differs from a multicast message with multiple durable topic subscriptions: stored state and acknowledgments must reflect the respective queue/subscription. Therefore, **SQL row counts do not equal the number of ready or in-flight messages** on the console. For operations, prefer JMX/Web Console for queue metrics and use SQL for database health.

### 3.1. Why do database transactions matter?

The JDBC adapter must keep store changes consistent across sends, ACKs, transactions, or broker crashes. The RDBMS is responsible for atomicity and durability per its configuration.

Simple example:

```text
T1: Broker accepts persistent M1
    -> database writes data
    -> DB COMMIT succeeds
    -> broker restarts
    -> M1 must remain if un-ACKed and store recovers properly

T2: Broker writes ACK state for M1
    -> DB COMMIT succeeds
    -> broker restarts
    -> must not redeliver M1 solely due to normal restart
```

This is the logical goal of persistence; the scenario "DB committed, but broker or client has not yet seen the outcome" still requires analyzing **uncertain outcomes**. If the client retries, it may create a **new physical message**, even though the store lost no data.

## 4. Configuring JDBC persistence in `activemq.xml`

Concrete example for a **Classic broker** using PostgreSQL. Both the Spring `DataSource` and the broker `persistenceAdapter` must be placed in the right sections of the active `activemq.xml`. Do not read or modify real environment configurations in this lesson.

### 4.1. Preparing the DB and driver

The DBA prepares a dedicated database, e.g., `activemq_store`, along with account `amq_store_user`. The account needs privileges to create tables/indexes during **bootstrap** if the broker creates the schema automatically, after which runtime DML/locking privileges should follow organizational policy.

Prepare for the **broker process**, not just the producer machine:

- PostgreSQL JDBC driver compatible with the Java runtime, e.g., class `org.postgresql.Driver`.
- DataSource pooling library `org.apache.commons.dbcp2.BasicDataSource` if using the configuration below.
- The driver/pool JARs must be on the **Classic broker's classpath** (not just the Java consumer's classpath).
- Database URL, DNS, firewall, TLS, credentials/secret rotation, and connection limits configured.

If the broker fails on startup with `ClassNotFoundException: org.postgresql.Driver` or `CannotLoadJdbcDriverClassException`, check the **broker classpath** first. Adding the dependency to the JMS application's Maven POM **does not** help the broker load the JDBC driver.

### 4.2. Defining the Spring DataSource

In the Spring `<beans>` section of `activemq.xml`, define a bean like:

```xml
<bean id="pgDataSource"
      class="org.apache.commons.dbcp2.BasicDataSource"
      destroy-method="close">
  <property name="driverClassName" value="org.postgresql.Driver"/>
  <property name="url"
            value="jdbc:postgresql://db.internal:5432/activemq_store"/>
  <property name="username" value="${broker.db.user}"/>
  <property name="password" value="${broker.db.password}"/>

  <property name="initialSize" value="2"/>
  <property name="maxTotal" value="20"/>
  <property name="maxIdle" value="10"/>
  <property name="maxWaitMillis" value="30000"/>
  <property name="testOnBorrow" value="true"/>
  <property name="validationQuery" value="SELECT 1"/>
</bean>
```

Here `${broker.db.user}` and `${broker.db.password}` are **placeholders** for the broker's established Spring configuration. For instance, you can declare a property source at the same Spring beans level:

```xml
<bean class="org.springframework.beans.factory.config.PropertyPlaceholderConfigurer">
  <property name="location"
            value="file:/etc/activemq/jdbc-store.properties"/>
</bean>
```

The properties file must be provisioned outside the repository or via an appropriate secret management mechanism; do not embed real credentials in documentation/code. Conceptual content example:

```properties
broker.db.user=amq_store_user
broker.db.password=REPLACE_WITH_SECRET
```

Do not create configuration files outside the scope of the lesson. In production, use an organization-supported secret store/credential provisioning process, restrict file read permissions, and consider appropriate JDBC/TLS. `maxTotal=20` is only a **lab parameter**; size it according to broker/session counts, SQL activity, monitoring, and actual `max_connections` limits.

### 4.3. Declaring the JDBC Persistence Adapter

Inside **one** Classic broker element (do not declare duplicate brokers), replace the current persistence adapter with:

```xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="classic-jdbc"
        persistent="true"
        useJmx="true">

  <persistenceAdapter>
    <jdbcPersistenceAdapter
        dataSource="#pgDataSource"
        createTablesOnStartup="true"
        useDatabaseLock="true"/>
  </persistenceAdapter>

  <transportConnectors>
    <transportConnector
        name="openwire"
        uri="tcp://0.0.0.0:61616"/>
  </transportConnectors>
</broker>
```

**This is a standalone Classic broker configuration example.** When applying it to an existing `activemq.xml`, keep the system's required `plugins`, `destinationPolicy`, `systemUsage`, security, and transport connectors. Do not add a second `<broker>` if one already exists.

Explanation of each part:

- `persistent="true"` enables broker persistence.
- `jdbcPersistenceAdapter` selects JDBC as the persistence store, distinct from `kahaDB`.
- `dataSource="#pgDataSource"` references the defined Spring bean.
- `createTablesOnStartup="true"` lets the adapter check/create required schema on startup per version rules. In strict schema-governance environments, pre-bootstrap the schema and set `false` **after confirming the schema is complete**, avoiding broad runtime DDL privileges.
- `useDatabaseLock="true"` enables the JDBC store's DB lock mechanism, critical when multiple brokers share a store in active/standby.
- `transportConnector` is the OpenWire client port, **not a JDBC connection**. The broker separately uses the JDBC URL to talk to PostgreSQL.

If port `61616` already has a listener, do not add a second connector on that port. Test broker startup and version before deployment.

### 4.4. Verifying the adapter uses the intended database

After configuring, verify in order:

1. Broker startup logs show it initialized the **JDBC persistence adapter**, not a KahaDB fallback.
2. The database sees connections from the expected broker account/host.
3. The schema has the store tables for the running version.
4. Committed `PERSISTENT` messages survive a broker restart while un-ACKed.
5. Consumer ACK/commit prevents the message from being redelivered after a normal restart.
6. Test disconnecting the DB in staging to observe how the application/broker behave; do not wait for a real outage.

Do not take "the broker returned `Connected`" alone as proof that persistence is configured properly.

## 5. Database dependency: a new broker failure domain

### 5.1. If PostgreSQL is slow or runs out of connections

A JDBC store brings DB costs directly into broker latency:

```text
Producer -> Broker -> connection pool -> SQL transaction -> DB WAL/disk
                                                |
                                                +-- contention / lock
                                                +-- slow checkpoint / I/O
                                                +-- max_connections exhausted
                                                +-- DB network timeout
```

Symptoms may include:

- `send()` or `Session.commit()` takes longer, fails, or produces uncertain outcomes.
- Consumer acknowledgment/commit may block or error if the broker cannot write store state.
- Queue backlog grows due to slow writes/removals; producers experience backpressure.
- Broker startup slows down, stalls, or fails to acquire the DB lock.
- Broker CPU usage is low, yet throughput still drops while waiting on the DB.

Therefore, **monitoring the broker without monitoring the DB is insufficient** when using a JDBC store.

### 5.2. If the database becomes unavailable

Do not assume the broker can continue accepting persistent messages safely once the database connection is lost. Exact behavior depends on the error, version, and configuration: the broker may reject/block operations, fail transactions, fail to start, or lose its master lock.

More importantly, when the client does not know whether a commit succeeded:

```text
Client sends M1
   -> Broker DB commits M1 successfully
   -> Socket fails before client receives confirmation
   -> Client retries M1
   -> Broker may store M1 a second time
```

This is a **duplicate from an uncertain send outcome**, which switching from KahaDB to JDBC does not solve. Attach a stable business `eventId`, and use an idempotent consumer or tested duplicate detection mechanism.

### 5.3. DB replication and durability configuration

How durable the JDBC store actually is depends on the database configuration:

- Is the PostgreSQL transaction log/WAL flushed under appropriate durability settings?
- Does storage have an unsafe volatile cache on power loss?
- Is replication synchronous or asynchronous; on failover, has the standby definitely received every transaction **already confirmed to clients**?
- Do backups/PITR protect the database store, and have restores been tested?
- Could two brokers ever run against **two diverged DB copies** (split brain)?

Do not claim "PostgreSQL has replication so the broker cannot lose data" without verifying replication commit acknowledgment and failover tests. Restoring from an older backup can lose messages/ACKs newer than the backup; redrive and business reconciliation plans must account for this.

### 5.4. Do not mix broker transactions with business transactions

Suppose a Java application uses PostgreSQL, which is also the server hosting the ActiveMQ JDBC store:

```mermaid
flowchart LR
    A["JMS consumer"] --> J["Session.commit() on broker"]
    A --> D["businessDb.commit()"]
    J --> BS["Broker JDBC persistence transaction"]
    D --> DS["Business database transaction"]
    BS -.-> DB[("Same PostgreSQL cluster<br/>still two separate transactions")]
    DS -.-> DB
```

**Using the same DB server does not automatically merge two transactions into one.** `Session.commit()` and the business JDBC `Connection.commit()` remain two separate transaction boundaries. If the consumer commits business data and then dies before ACKing, the broker can redeliver. **Inbox/idempotency** designs or properly configured XA are what address the problem at the required level.

## 6. Database locking and shared-store active/standby

Classic's JDBC store can be used for **shared-database master/slave** (depending on version and configuration). Two brokers are configured to point to **the same database/store**, but only **one broker holding the required ownership/lock** is allowed to act as the active broker. The other broker waits to take over.

```mermaid
flowchart TB
    DB[("PostgreSQL<br/>shared JDBC store + lock")]
    A["Classic broker A<br/>active / lock holder"] <-->|"Read/write + lock"| DB
    S["Classic broker B<br/>standby / wait for lock"] -.->|"Wait for lock"| DB
    C["JMS clients<br/>failover transport"] --> A
    C -.->|"Fail over if A is lost"| S
```

### 6.1. Operational invariants

1. **Only one active writer** uses the same message store at a time. If both write independently, storage and delivery logic risk corruption.
2. **The DB lock is part of the election mechanism.** Do not disable `useDatabaseLock` and assume two brokers are safe sharing a store.
3. Standby can only take over while the DB is operational and the locking mechanism allows it.
4. **The database remains a single shared dependency:** two brokers do not eliminate DB outages; broker HA is not database HA.
5. Clients must have a mechanism to connect to whichever broker is active, such as ActiveMQ Classic OpenWire **Failover Transport**.

Example Classic client URI:

```text
failover:(tcp://broker-a.example:61616,tcp://broker-b.example:61616)?randomize=false
```

Correctness also depends on lock loss/DB recovery times, dead-broker detection, DNS, network partitions, and version; do not publish RTO/RPO figures before testing.

### 6.2. Failure cases that must be tested

| Failure | Mandatory question |
|---|---|
| Broker A dies while DB is healthy | Does B acquire the lock and accept connections? Are messages intact? |
| Broker A loses DB connectivity | Does A step down from active? Is there a risk A continues accepting writes after losing the lock? |
| Both brokers live, both lose DB connectivity | Do both safely reject writes, or do clients see uncertain outcomes? |
| DB fails over to a replica | How are lock/transaction states preserved? Do the two brokers avoid split-brain? |
| Client fails over mid-`send()/commit()` | Are duplicate messages sent? Does the app use a stable `eventId`? |
| Restoring an older backup | How are missing messages/ACKs compared to pre-restore reconciled? |

**Do not confuse JDBC shared-store active/standby with a network of brokers or business-level replication.** They solve different problems. The shared-store model does not create two independent persistence copies across two brokers.

## 7. Java hands-on: send PERSISTENT, restart broker, then receive

The experiment uses a fixed queue `demo.jdbc.restart` to test **message survival across a broker restart**, not merely across a connection reconnect.

### 7.1. Maven dependency

```xml
<dependency>
  <groupId>org.apache.activemq</groupId>
  <artifactId>activemq-client</artifactId>
  <version>5.18.5</version>
</dependency>
```

Uses the `javax.jms` client and OpenWire; the Classic broker has a connector listening on `tcp://localhost:61616`. The version is an example; pick one supported by your project.

### 7.2. Java `ClassicJdbcRestartProbe.java`

```java
import java.util.UUID;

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

public final class ClassicJdbcRestartProbe {
    private static final String QUEUE = "demo.jdbc.restart";

    public static void main(String[] args) throws JMSException {
        if (args.length < 1 ||
            (!"send".equals(args[0]) && !"receive".equals(args[0]))) {
            System.err.println("Usage: java ... ClassicJdbcRestartProbe "
                    + "send|receive [tcp://localhost:61616]");
            System.exit(2);
        }

        String url = args.length > 1
                ? args[1] : "tcp://localhost:61616";

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        String user = System.getenv("BROKER_USER");
        String pass = System.getenv("BROKER_PASSWORD");
        Connection connection = user == null || user.isEmpty()
                ? factory.createConnection()
                : factory.createConnection(user, pass);

        try {
            // Both modes run in two independent processes.
            // Each mode uses a JMS transacted Session.
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);

            try {
                Queue queue = session.createQueue(QUEUE);

                if ("send".equals(args[0])) {
                    send(session, queue);
                } else {
                    connection.start();
                    receive(session, queue);
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void send(Session session, Queue queue)
            throws JMSException {
        MessageProducer producer = session.createProducer(queue);

        try {
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);

            String eventId = UUID.randomUUID().toString();
            TextMessage message = session.createTextMessage(
                    "InvoiceRequested: " + eventId);
            message.setStringProperty("eventId", eventId);

            producer.send(message);
            session.commit();

            System.out.printf(
                    "SEND COMMITTED: eventId=%s, JMSMessageID=%s%n",
                    eventId, message.getJMSMessageID());
        } catch (JMSException | RuntimeException e) {
            session.rollback();
            throw e;
        } finally {
            producer.close();
        }
    }

    private static void receive(Session session, Queue queue)
            throws JMSException {
        MessageConsumer consumer = session.createConsumer(queue);
        try {
            Message msg = consumer.receive(10_000L);
            if (!(msg instanceof TextMessage)) {
                session.rollback();
                throw new IllegalStateException(
                        "Expected durable TextMessage after restart");
            }

            TextMessage text = (TextMessage) msg;
            System.out.printf(
                    "RECEIVED: eventId=%s, body=%s, JMSRedelivered=%s%n",
                    text.getStringProperty("eventId"),
                    text.getText(),
                    text.getJMSRedelivered());

            // Test ACK/commit; production must execute business work first.
            session.commit();
            System.out.println("RECEIVE COMMITTED");
        } catch (JMSException | RuntimeException e) {
            session.rollback();
            throw e;
        } finally {
            consumer.close();
        }
    }
}
```

**Verification scope of the code:** the sender commits a persistent message; the receiver must only be run **after the broker actually stops and starts**. `connection.start()` is not a broker restart. The consumer performs no DB business work in the demo; in real systems, commit side effects and idempotency before the JMS ACK.

### 7.3. Hands-on scenario

1. Start PostgreSQL and a Classic broker with the JDBC adapter; verify the broker is using the intended database.
2. Run the program in **`send`** mode; record `eventId` and `JMSMessageID`. Ensure `SEND COMMITTED` is printed.
3. **Stop the broker** in the test environment. Ideally also run a **process kill/crash** round rather than only a graceful shutdown, but never do this on a production broker.
4. Restart with the **same broker configuration and same JDBC store**; verify the broker acquires the DB lock and starts up successfully.
5. Run the program in **`receive`** mode; verify `eventId` matches and `RECEIVE COMMITTED` is printed.
6. Run `receive` again: on a clean queue with no other messages, it should time out because the ACKed message is gone.
7. Try the `DeliveryMode.NON_PERSISTENT` variant: **do not expect** the message to survive a restart. This is a control test to clarify delivery modes, not proof that the DB definitely contains no rows.

Example invocation (after building the application classpath):

```bash
# Before stopping the broker
java -cp "target/classes:target/dependency/*" \
  ClassicJdbcRestartProbe send tcp://localhost:61616

# Stop then restart the same broker, then:
java -cp "target/classes:target/dependency/*" \
  ClassicJdbcRestartProbe receive tcp://localhost:61616
```

The `:` classpath separator here is for Unix; Windows uses `;` and the appropriate Maven execution workflow. Dependencies need to be copied to `target/dependency` if using this invocation style. This lesson does not run commands or alter configurations outside the assigned files.

### 7.4. Check in the right places, not just the console

| Checkpoint | Before restart, after send | After restart, before receive | After receive commit |
|---|---|---|---|
| `SEND COMMITTED` | Yes | — | — |
| Queue message count | Outstanding message in test queue | Still outstanding | No test message left if ACKed |
| Database tables | Related store state present | Store intact and broker recovers it | Broker updates ACK/dequeue state |
| Consumer log | Not yet run | Not yet run | Receives matching `eventId` |
| Next `receive` run | — | — | Does not re-receive ACKed message under normal conditions |

**Do not require a SQL query to show exactly one `ACTIVEMQ_MSGS` row:** stores have metadata, batching/transactions, or differing schemas; queue metrics on the broker are a more appropriate delivery measure.

## 8. Tuning and capacity: where are the bottlenecks?

### 8.1. Message latency depends on the SQL path

For persistent messages, latency can include:

```text
broker routing
  + connection acquisition
  + SQL write/read/update
  + DB transaction commit & WAL/disk
  + network RTT between broker and DB
  + DB/pool contention and queueing
```

Do not guess that "a JDBC store increases throughput" just because the DB is powerful: benchmarks must hold constant message size, persistent ratio, producer count, session transactions, batch size, ACK rate, and durability requirements.

Common bottlenecks:

- DB located far from the broker increases RTT for store operations.
- Pool too small: broker threads wait for connections; pool too large: DB overloads and contention rises.
- Insufficient WAL/disk IOPS or checkpoints causing latency spikes.
- Very large messages increase network I/O, row sizes, memory, and backup costs.
- Long-offline durable topic subscribers accumulate durable backlogs.
- Long send/ACK transactions increase lock hold times and recovery duration.

### 8.2. Preliminary capacity estimation

Example: **100 messages/second**, average payload **20 KiB** each, retained for a queue with delayed ACKs for **6 hours**:

```text
100 msg/s × 6 h × 3,600 s/h = 2,160,000 messages
2,160,000 × 20 KiB ≈ 41.2 GiB raw payload
```

This figure **excludes** row/index overhead, metadata, transaction log/WAL, replication copies, backups, temporary files, dead tuples, durable subscription references, or headroom. It is only an upper-level estimate for the raw payload of the backlogged messages under those assumptions, not an exact forecast of JDBC table size.

When backlogs grow continuously, also calculate **drain time after consumers recover**:

```text
Backlog = 2,160,000 messages
Producer still sending = 100 messages/s
Consumer max processing = 150 messages/s
Net drain rate = 50 messages/s
Ideal drain time = 43,200 s = 12 hours
```

In practice it may take longer due to DB load and retries. If consumer throughput does not exceed producer arrival rate, the backlog will never drain.

### 8.3. What should be configured and monitored?

| Component | Metrics to watch | Purpose |
|---|---|---|
| Classic broker | Enqueue/dequeue rate, `QueueSize`, `InFlightCount`, store usage, producer/consumer count | Understand backlog and delivery flow |
| JDBC pool | Active/idle connections, wait time, timeouts, validation errors | Know if the broker is waiting for DB connections |
| PostgreSQL | Connection count, commit latency, WAL throughput, disk latency, lock waits, deadlocks | Identify DB bottlenecks |
| DB storage | Table/index sizes, free disk, WAL space, backup/PITR health | Prevent disk full and loss of recoverability |
| Broker HA | DB lock ownership, master/standby transitions, client reconnect time | Detect split-brain risk or slow failover |

Depending on version, Classic's `storeUsage` metric does not map directly to total bytes occupied on PostgreSQL. **Do not** rely solely on the broker's store usage percentage to predict DB free disk.

You can check **estimated** PostgreSQL table sizes/health with a read-only query:

```sql
SELECT schemaname,
       relname,
       n_live_tup,
       n_dead_tup
FROM pg_stat_user_tables
WHERE lower(relname) LIKE 'activemq_%'
ORDER BY relname;
```

`n_live_tup` is a **statistical estimate**, not the count of messages ready to consume, and does not replace JMX. On large tables, avoid running `SELECT COUNT(*)` continuously just for dashboards.

## 9. Misconceptions and configuration mistakes to avoid

| Misconception / symptom | Reality | Remediation |
|---|---|---|
| "Using JDBC gives automatic HA" | DB remains a shared dependency; locking and DB HA are separate problems | Test active/standby, DB failover, split-brain |
| Broker still uses KahaDB | `persistenceAdapter` was not applied or points to wrong config | Check startup log/JMX and actual config path |
| Broker reports missing `org.postgresql.Driver` | JDBC driver is not on the **broker** classpath | Install driver into the broker runtime |
| Broker cannot initialize schema | Missing DDL privileges, wrong dialect, or missing tables | Bootstrap/migrate schema per version and privilege policy |
| JDBC connect timeout | DNS, firewall, pool, overloaded DB, or wrong credentials | Test DB connectivity independently from broker host |
| Two brokers writing to the store at once | Improper DB locking / lost lock | Halt rollout, verify single active writer |
| Message ACKed but SQL row mistaken for backlog | Row/metadata and queue metrics have different semantics | Reconcile using destination metrics |
| Sent `NON_PERSISTENT` expecting restart survival | Delivery mode does not guarantee durability | Use persistent mode and test restart |
| App DB transaction committed means JMS committed | Two separate transactions, even on the same server | ACK after DB commit, use idempotent consumer |
| Unlimited DB connections to boost throughput | Exceeds DB capacity, worsens contention | Load test and size pool for the whole system |
| Reading/writing `ACTIVEMQ_MSGS` directly to "fix bugs" | Violates persistence adapter invariants | Use broker APIs/admin tools and proper backup/restore |

### 9.1. Checklist for taking a JDBC store to production

- [ ] Tested recovery with un-ACKed persistent messages across both **graceful restarts** and **broker crashes**.
- [ ] Tested DB down, DB slow, DB failover, pool exhaustion, and near-full disk scenarios.
- [ ] Broker/DB use TLS, least-privilege permissions, and credentials are not stored in repos or logs.
- [ ] DDL/schema bootstrap has an upgrade plan when changing ActiveMQ Classic versions.
- [ ] Backup/PITR and real restores have been rehearsed; RPO/RTO defined.
- [ ] If two brokers share a JDBC store, database locking and failover have been tested.
- [ ] Alerts combine queue backlog/ACK rate with pool waits, lock waits, WAL, and free disk.
- [ ] Do not expect the database store to automatically synchronize transactions with an external business DB.
- [ ] Have idempotency mechanisms for producer retries and consumer redeliveries.
- [ ] Measured throughput/latency with realistic message sizes, persistent ratios, durable subscribers, and production-like load.

## 10. Applied questions

1. The broker uses `jdbcPersistenceAdapter`, but the producer sets `DeliveryMode.NON_PERSISTENT`. Should messages be expected to survive a broker restart? Why or why not?
2. In Classic, how do the roles of `ACTIVEMQ_MSGS`, `ACTIVEMQ_ACKS`, and `ACTIVEMQ_LOCK` differ?
3. A producer calls `send()` and then the connection drops during `Session.commit()`. Why doesn't JDBC automatically let the producer know whether the message is in the store?
4. Two brokers point to the same PostgreSQL instance with JDBC store enabled. What must hold true about the database lock to prevent concurrent writes?
5. Why doesn't active/standby broker HA help when the **shared database** loses accessibility?
6. The business DB and ActiveMQ JDBC store run on the same PostgreSQL server. Why is the consumer's `jdbcConnection.commit()` still not `jmsSession.commit()`?
7. A queue has 2 million backlogged messages and the database has only 10 GiB free. Which metrics will you check before deciding to increase the connection pool?
8. Design a crash test after producer commit but before consumer ACK; specify which data and metrics prove the message stayed safe and was not processed twice.

## 11. References

- [ActiveMQ Classic — Persistence](https://activemq.apache.org/components/classic/documentation/persistence): persistence store options in Classic.
- [ActiveMQ Classic — JDBC Support](https://activemq.apache.org/components/classic/documentation/jdbc-support): JDBC Persistence Adapter and DataSource/dialect configuration.
- [ActiveMQ Classic — JDBC Master Slave](https://activemq.apache.org/components/classic/documentation/jdbc-master-slave): shared-DB mechanism and locking for active/standby.
- [ActiveMQ Classic — Failover Transport](https://activemq.apache.org/components/classic/documentation/failover-transport-reference): client connections across changing active broker nodes.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): transaction semantics; also consult WAL, durability, and monitoring docs for your deployed version.
- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/): JMS delivery modes, session transactions, and acknowledgments.

**Conclusion:** In ActiveMQ Classic, JDBC persistence moves durable message storage to an RDBMS. This leverages SQL infrastructure and enables certain shared-store models, but **puts database latency, connection pools, locks, storage, durability, and availability directly into the broker's critical path**. To be reliable, you must verify **JMS PERSISTENT + broker JDBC configuration + database transactions/durability + recovery/HA** together, while still designing producers and consumers to tolerate uncertain commit outcomes and redelivery.
