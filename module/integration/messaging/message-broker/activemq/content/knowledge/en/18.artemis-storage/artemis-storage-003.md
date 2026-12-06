# JDBC store and selection criteria compared to file journal

> **Chapter:** Artemis Storage  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — practicing ActiveMQ Artemis in asynchronous Java/JMS messaging systems.  
> **Focus:** Persistent message storage mechanisms in Artemis using **file journal** or **JDBC store**, `broker.xml` configuration, and selection criteria based on performance, recovery, operations, and HA requirements.

## 1. Decision scenario

An order service receives a `PaymentConfirmed` message and enqueues a `PrepareShipment` command. The system must ensure:

- Messages sent by producers in **persistent** mode within committed send transactions are not easily lost when the broker restarts.
- Consumers only ACK/commit after business processing completes; if a consumer disconnects before ACK, the message still has a chance to be redelivered.
- When the broker encounters an incident, operations knows **where durable data resides**, how to back it up, and which procedure restores it.
- `send/commit` latency stays within SLO under real load, even when the system experiences paging or large messages.

Artemis supports two primary persistence approaches:

1. **File journal**: stores bindings, messages, and persistence structures on the filesystem, with the message journal optimized for sequential writes; this is the default/standard approach on Artemis brokers.
2. **JDBC store**: uses a relational database via JDBC to persist the supported persistence components in place of the corresponding file store configuration.

This lesson does not assume by default that "databases are more reliable than files" or "files are always faster than databases." **Either is reliable only when durability configuration, infrastructure, backups, HA, and failure-mode testing are properly implemented.**

### Map of a message's path

~~~mermaid
flowchart TD
    P[Java JMS Producer] -->|PERSISTENT + send + commit| B[Artemis broker]
    B --> R[Route to durable queue]
    R --> S{Configured store}
    S -->|file store| J[Bindings + message journal / file areas]
    S -->|database-store| DB[(JDBC relational database)]
    J --> C[Consumer]
    DB --> C
    C -->|JMS commit / ACK| A[Update processed state]
~~~

**Important point:** The store only determines **where and how the broker persists data**; it does not turn **business DB operations**, **HTTP side effects**, and **JMS transactions** into a single atomic transaction. Persistent messages also do not mean consumers will never receive duplicates: redelivery is part of reliable design.

## 2. What does the file journal store?

In an Artemis broker using the file store, critical persistence data is typically separated into distinct areas:

| Data group | Common directory setting | Function |
|---|---|---|
| **Bindings** | `bindings-directory` (usually `data/bindings`) | Queue/address binding definitions and metadata required for recovery |
| **Message journal** | `journal-directory` (usually `data/journal`) | Records for adding/deleting/updating messages and related transactions |
| **Large messages** | `large-messages-directory` (usually `data/large-messages`) | Bodies of large messages handled through the separate storage path |
| **Paging** | `paging-directory` (usually `data/paging`) | Message data offloaded to paging when the address-full policy triggers |

Do not assume every payload and every state resides in **a single** journal file. Backing up only `data/journal` while omitting bindings, large messages, or paging can yield an incomplete restore. Exact directory names depend on the instance configuration.

### 2.1. Why is a journal usually advantageous for brokers?

Message brokers typically write vast numbers of small messages, ACKs/commits, and continuous state updates. The file journal is designed around **append/update records**, avoiding row-by-row random writes typical of a general-purpose RDBMS workload. Artemis offers several journal I/O types, notably:

- **NIO**: performs file I/O via Java NIO, suitable when native async I/O is unavailable.
- **ASYNCIO**: uses native asynchronous I/O on supported environments, especially when Linux/storage devices meet requirements.
- **MAPPED**: a journal I/O option depending on version and platform, using memory-mapped files.

Not every environment can run `ASYNCIO`. Brokers handle/fall back differently depending on release; always verify **startup logs** to see which I/O implementation is actually active, rather than relying solely on the requested XML setting.

A file journal configuration fragment for reference, placed **inside the existing `<core>` element of `broker.xml`**, is:

~~~xml
<!-- File journal example; use only on file-store instances. -->
<journal-type>NIO</journal-type>
<bindings-directory>data/bindings</bindings-directory>
<journal-directory>data/journal</journal-directory>
<large-messages-directory>data/large-messages</large-messages-directory>
<paging-directory>data/paging</paging-directory>
<journal-sync-transactional>true</journal-sync-transactional>
<journal-sync-non-transactional>true</journal-sync-non-transactional>
~~~

These tags are a **configuration fragment**, not a complete file. Actual directories are resolved relative to the broker instance/configuration; verify resolved data paths at runtime. When using the file journal, place data on durable volumes with adequate IOPS, low flush latency, and proper backup/restore policies.

### 2.2. Durability is a chain of conditions, not just a persistent flag

For a critical command to survive a broker restart, you must examine at least all of these together:

1. Producer sends with `DeliveryMode.PERSISTENT`.
2. Broker has `persistence-enabled=true` and a valid store configuration.
3. The queue/subscription must exist durably under the routing model; e.g., a durable anycast queue or durable topic subscription has been created.
4. Producer receives the transaction `commit`/acknowledgment outcome per the system's trust boundary.
5. Storage and data-sync methods meet crash durability requirements; power, filesystems, volumes, database WAL, and replication cannot be assumed "always safe" without testing.

Messages can expire via TTL, move to DLQ/expiry, be ACKed by consumers, be purged, or be lost due to infrastructure disasters beyond configuration control. **Persistent does not mean retained forever**, and **a durable queue does not make non-persistent messages persistent**.

## 3. How does the JDBC store work?

Instead of storing primary persistence in file journal directories, Artemis can select a **database store**. The broker uses a JDBC driver to write data into tables in the configured RDBMS. This mechanism does not turn messages into "JSON rows in a business table" managed by your application; **the table schemas are internal Artemis structures**.

### 3.1. Involved tables

With database-store configuration, Artemis documentation allows naming the tables used for various persistence parts:

| `database-store` parameter | Role |
|---|---|
| `bindings-table-name` | Stores binding metadata required by the broker |
| `message-table-name` | Stores journal message contents/state |
| `large-message-table-name` | Stores large-message data per the JDBC implementation |
| `page-store-table-name` | Data supporting paging under the JDBC store mechanism |
| `node-manager-store-table-name` | Node-manager/lock data used in certain HA/shared-store modes |

Different versions may differ in implementation details, SQL type limits, and table initialization rules. **Do not treat table names or schemas as a public API to directly INSERT/UPDATE/DELETE messages.** Use JMS, broker management, or official Artemis tools to manage queues; use SQL primarily to observe DB health/resources per verified runbooks.

### 3.2. What changes when moving from file to JDBC?

~~~mermaid
flowchart LR
    subgraph FILE[File store]
      F1[Artemis Broker] --> F2[(Journal / Bindings / Paging / Large message files)]
    end
    subgraph JDBC[JDBC store]
      J1[Artemis Broker] --> J2[JDBC driver]
      J2 --> J3[(Database tables + WAL/redo log)]
    end
~~~

The RDBMS itself still requires physical durability mechanisms: **WAL/redo logs, fsync, checkpoints, backups, replication, or storage subsystems**. Choosing JDBC store therefore does not "eliminate the journal" in an infrastructure sense; it **delegates durable write responsibility** to the database's transaction log and storage engine.

Operational consequences:

- Every broker persistence operation adds **driver overhead, SQL transactions, connections, and sometimes network round-trips**.
- The database may leverage your organization's existing monitoring/backup platform, but the broker now depends on **database availability and latency**.
- A database disconnect, connection exhaustion, deadlock, or full storage directly impacts broker send/commit/ACK.
- If database replication is enabled, you must know whether replication is **synchronous** or **asynchronous** to assess failover data loss; "DB has a replica" does not equal RPO = 0.

## 4. Configuring database-store on Artemis

### 4.1. Prerequisites for the PostgreSQL lab

The following example uses PostgreSQL available at `127.0.0.1:5432`. This is a **local test environment**, not a pattern containing production secrets.

Prerequisites:

- Your deployed Artemis version **supports JDBC store and the corresponding PostgreSQL dialect/JDBC driver**. Check the **exact version's** documentation before deciding for production.
- The broker can load `org.postgresql.Driver` from the **classpath loaded by the startup script**. Add the PostgreSQL JDBC JAR only to the appropriate `lib` directory of the distribution/instance per installation docs; do not assume it is already bundled.
- A database and account with privileges to create/write/read the required Artemis tables.
- A broker instance using JDBC must **not** point to the same set of tables simultaneously with another independent broker; exceptions require an Artemis-supported and properly configured HA/shared-store mechanism.

Example creating the DB via `psql` with an admin account on a lab machine:

~~~sql
-- Practice on lab PostgreSQL only; do not use real passwords.
CREATE ROLE artemis_lab LOGIN PASSWORD 'dev-only-password';
CREATE DATABASE artemis_lab OWNER artemis_lab;
~~~

These statements usually need to run separately in an administrative connection because PostgreSQL forbids `CREATE DATABASE` inside a transaction block. If the role/database already exists, do not recreate it. Configure schemas, access privileges, and DB TLS per organizational standards for production.

### 4.2. `broker.xml` configuration fragment

In `ARTEMIS_INSTANCE/etc/broker.xml`, under the existing `<core>`, configure **one** store:

~~~xml
<!-- Local PostgreSQL example; DO NOT use this literal secret in production. -->
<store>
    <database-store>
        <jdbc-connection-url>jdbc:postgresql://127.0.0.1:5432/artemis_lab?user=artemis_lab&amp;password=dev-only-password</jdbc-connection-url>
        <jdbc-driver-class-name>org.postgresql.Driver</jdbc-driver-class-name>

        <bindings-table-name>ART_BINDINGS</bindings-table-name>
        <message-table-name>ART_MESSAGES</message-table-name>
        <large-message-table-name>ART_LARGE_MESSAGES</large-message-table-name>
        <page-store-table-name>ART_PAGE_STORE</page-store-table-name>
        <node-manager-store-table-name>ART_NODE_MANAGER</node-manager-store-table-name>
    </database-store>
</store>
~~~

**Exact explanation of placement and constraints:**

- `<store><database-store>...</database-store></store>` belongs to the **Core broker** configuration, not inside `<addresses>`, `<address-settings>`, or `<acceptors>`.
- `jdbc-connection-url` is the JDBC URL **the broker uses to access the DB**, not the URL Java JMS producers/consumers use to connect to Artemis.
- `jdbc-driver-class-name` must exist on the broker classpath and match the driver JAR.
- Table names must be **verified against your database's identifier limits** and must not collide with another broker's tables.
- `&` in the XML URL must be escaped as `&amp;`. Copying unescaped `&password=...` into XML can prevent the broker from parsing the configuration.
- The literal password string is only to make URL passing clear **in the lab**. Production should supply secrets via a secret manager, externalized configuration/property expansion, or a version-supported datasource, along with TLS and least-privilege DB permissions.
- Do not configure two `<store>` elements simultaneously. The default file-store and `database-store` are **alternatives**, not two backends that automatically replicate to each other.

The configuration above is an environment-dependent practice sample: you must prepare PostgreSQL, the driver, the account, and permissions. When Artemis starts, **check logs for JDBC store initialization, connection/schema errors, and created table counts**, rather than merely assuming everything works because the broker process is running.

### 4.3. Advanced JDBC parameters to understand before tuning

Artemis also provides JDBC store settings for **journal synchronization**, **database lock hold/renewal periods**, and certain batch/page limits depending on version. Common names in the documentation include:

- `jdbc-journal-sync-period`: synchronization interval under the broker's JDBC journal mechanism.
- `jdbc-lock-renew-period`: lock/lease renewal period when the corresponding node manager mechanism is used.
- `jdbc-lock-expiration`: lock expiration threshold in DB-backed HA modes.
- `jdbc-max-page-size-bytes` and dialect/driver-specific limits if supported by the version.

**Do not set these parameters arbitrarily just to boost speed.** For journal sync, understand the relationship between send/commit responses and crash consistency; for lock periods/expiration, account for stop-the-world GC pauses, network latency, and database stalls. A misconfigured lock expiration can lead two brokers to believe they both hold active status during severe failures.

Example **illustrating placement**—do not paste without verifying against your exact Artemis version's documentation:

~~~xml
<store>
  <database-store>
    <!-- ... jdbc-connection-url, driver, table names ... -->
    <jdbc-journal-sync-period>5</jdbc-journal-sync-period>
  </database-store>
</store>
~~~

Configuration values and time units must be verified against version documentation. In particular, never claim that setting a tiny value automatically grants absolute durability; it still depends on database commits, WAL/fsync, and storage infrastructure.

### 4.4. Address and queue for verification

In the same `broker.xml`, inside the existing `<addresses>` section, add an anycast queue dedicated to the lab:

~~~xml
<address name="lab.storage.orders">
    <anycast>
        <queue name="lab.storage.orders">
            <durable>true</durable>
        </queue>
    </anycast>
</address>
~~~

This configuration fragment is separate from the store section. `<durable>true</durable>` creates a durable queue, while how messages are stored is determined by the **broker-level store**. Do not think of `durable queue` as a directive that picks file journal vs. JDBC. Both Java producers and consumers still use the exact same JMS queue `lab.storage.orders`, regardless of whether the backend is file or JDBC.

## 5. Comparing JDBC store vs. file journal by decision criteria

| Criterion | File journal | JDBC store | Usage conclusion |
|---|---|---|---|
| **Write path** | Broker writes journal and persistence files on a volume | Broker goes through JDBC/RDBMS; DB writes WAL/storage | File usually has fewer I/O layers; still benchmark on real setups |
| **Commit latency** | Depends on journal I/O, sync, volume/fsync | Depends on driver, network, DB transaction/WAL/locks | Measure **p95/p99 commit**, not just average throughput |
| **Throughput** | Usually the optimal choice for high-volume small-message broker workloads | May be lower due to SQL/DB overhead or contention | For high throughput, start with file journal and test JDBC under equivalent load |
| **Durability** | Determined by volume and sync/journal configuration | Determined by RDBMS transactions, WAL/fsync, HA/replication | Neither option gives RPO=0 by default under every failure |
| **HA** | Can use appropriate HA/replication/shared-store policies | Can use DB shared-store/node manager if supported by version/mode | JDBC does not turn two brokers into HA automatically; needs policy, locks, fencing |
| **Backup/restore** | Must keep journal/bindings/paging/large-message directories consistent | Uses consistent snapshot/backup of **all broker DB tables** | JDBC helps when the org already operates mature RDBMS backups/PITR |
| **Observability** | Broker metrics, journal I/O, disk, queue metrics | Broker metrics **plus** DB queries/locks/WAL/connections | JDBC adds more monitoring points, not always simpler ones |
| **Operational cost** | Durable volumes, IOPS, broker snapshots and restores | Requires DB cluster, driver, schema, credentials, TLS, connection limits | Choose based on team capability and total cost |
| **Failure dependencies** | Disk/volume failures can slow or halt the broker | DB/network failures directly impact broker persistence | Shared RDBMS may introduce a wider fault domain |
| **Large messages/paging** | Dedicated file directories | JDBC tables/mechanisms per version | Must benchmark large payloads and paging, not just small messages |
| **Isolated deployment** | Separate volumes per instance/HA policy | Separate databases or table sets per instance/HA policy | Never let two independent brokers share one store |
| **Migration / switching** | Cannot automatically "read" JDBC tables | Cannot automatically "import" old journal files | Migration requires a controlled process, not just editing XML |

### 5.1. Pragmatic selection rules

**Prefer the file journal when:**

- You need high throughput and low commit latency for many small messages.
- You have durable disks/volumes where fsync can be monitored and IOPS provisioned.
- You can deploy Artemis-native HA/replication without requiring a shared DB.
- Operations already has consistent volume backup/restore and recovery testing.
- There is no data-governance requirement forcing broker data into an RDBMS.

**Evaluate the JDBC store when:**

- Infrastructure mandates managing data in an RDBMS with mature backup, audit, PITR, and operations.
- Throughput/latency scales fit within the DB's resource budget.
- Your chosen HA/shared-store mode **is supported by Artemis** with your current JDBC driver/DB/version.
- You accept the DB/network dependency and have timeouts, monitoring, and DB-failure runbooks.
- Centralizing operations on the database outweighs SQL and JDBC overhead.

**Do not choose JDBC just to inspect or edit messages with SQL.** Artemis does not design journal tables as a business-event query interface. If the business needs historical analytics, auditing, or time-based replay, emit/store events in a dedicated event store/analytics system rather than querying broker internal tables directly.

## 6. HA: does a shared database automatically provide safe failover?

**No.** Having a highly available PostgreSQL cluster only solves **database availability**. The broker still needs:

1. A valid Artemis HA policy for your running version, such as the corresponding shared-store or replication mechanism.
2. Rules governing **who is allowed to be active** and how standby takes over, along with store write-access restrictions.
3. **Node manager/lease/lock** mechanisms if using shared store, with proper timeouts and monitoring.
4. Client connections configured for proper failover/reconnect with defined timeouts.
5. Split-brain/fencing checks when a broker loses network access to the DB while still communicating with other systems.

~~~mermaid
flowchart TB
    C[Producer / Consumer clients] --> A[Active broker]
    B[Standby broker] -.->|HA policy / lease| A
    A --> DB[(JDBC shared store)]
    B -.->|Takes over only when eligible| DB
    DB --> W[DB WAL + storage + replication]
~~~

**Do not point two independent live brokers at the same JDBC URL and the same set of tables** expecting automatic safe load sharing. If both write to the store without proper HA coordination, severe lock and message-state corruption can result. If you need horizontal load distribution, use supported clustering/routing mechanisms, typically with **independent stores per live broker**; that is a different problem from a shared-store HA pair.

### 6.1. RPO and RTO must be measured separately

- **RPO (Recovery Point Objective):** maximum tolerable data loss. Async DB replicas can lose transactions not yet replicated when the primary DB fails; file journals likewise depend on flushes/storage/HA.
- **RTO (Recovery Time Objective):** time until the broker is available again. Includes DB failover, broker failure detection, acquiring locks/leases, re-reading the store, rebuilding queues, and client reconnection.

An RDBMS backed up every 5 minutes does not give the broker RPO = 0. Systems using synchronous DB replication must also measure latency and evaluate availability/performance trade-offs. Only claim "JDBC improves HA" if **end-to-end failover tests** prove it.

## 7. Lab verifying message persistence across restart

The goal is to use the **exact same JMS program** against both store types to separate API semantics from the persistence backend. Run on **two separate lab instances** or two cleanly prepared runs. **Do not share store directories, and do not swap JDBC onto an instance that still has journal data you need to keep.**

### 7.1. Java setup

Example using Java 17, `jakarta.jms.*`, and a broker-compatible Artemis Jakarta client. Condensed POM:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <artemis.version>2.33.0</artemis.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.activemq</groupId>
        <artifactId>artemis-jakarta-client</artifactId>
        <version>${artemis.version}</version>
    </dependency>
</dependencies>
~~~

The version above is just an example to pin the dependency; verify broker, JDK, and client compatibility in your environment. Environment variables `ARTEMIS_USER` and `ARTEMIS_PASSWORD` are the **JMS broker** credentials, independent of the broker's **PostgreSQL JDBC store** credentials.

### 7.2. Transacted send and receive program

The code has three modes:

- `send <runId>`: sends 5 persistent messages carrying `runId` and `seq` properties, then commits once.
- `receive <runId>`: receives and acknowledges 5 messages in a transacted session; prints `eventId` and `JMSXDeliveryCount`.
- `rollback-one <runId>`: receives one message and rolls back, showing it **remains available** for another receive. This mode **is not a crash durability test**, only verifying ACK semantics.

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class StoragePersistenceLab {
    private static final String URL = "tcp://127.0.0.1:61616";
    private static final String QUEUE_NAME = "lab.storage.orders";

    public static void main(String[] args) throws Exception {
        if (args.length != 2 ||
                !(args[0].equals("send")
                    || args[0].equals("receive")
                    || args[0].equals("rollback-one"))) {
            System.out.println(
                "StoragePersistenceLab send|receive|rollback-one <runId>");
            return;
        }

        String runId = args[1];
        if (!runId.matches("[A-Za-z0-9_-]{1,60}")) {
            throw new IllegalArgumentException(
                "runId may only contain letters, digits, _ and -");
        }

        String user = env("ARTEMIS_USER");
        String password = env("ARTEMIS_PASSWORD");
        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(URL);

        try (JMSContext ctx = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue queue = ctx.createQueue(QUEUE_NAME);
            switch (args[0]) {
                case "send" -> send(ctx, queue, runId);
                case "receive" -> receive(ctx, queue, runId, false);
                case "rollback-one" -> receive(ctx, queue, runId, true);
                default -> throw new AssertionError();
            }
        }
    }

    private static void send(
            JMSContext ctx, Queue queue, String runId) throws Exception {
        var producer = ctx.createProducer()
            .setDeliveryMode(DeliveryMode.PERSISTENT);

        try {
            for (int seq = 1; seq <= 5; seq++) {
                String eventId = runId + ":" + seq;
                TextMessage message = ctx.createTextMessage(
                    "{\"eventId\":\"" + eventId
                    + "\",\"seq\":" + seq + "}");
                message.setStringProperty("runId", runId);
                message.setStringProperty("eventId", eventId);
                message.setIntProperty("seq", seq);
                producer.send(queue, message);
                System.out.println("SENT " + eventId);
            }
            ctx.commit();
            System.out.println("SEND_COMMITTED " + runId);
        } catch (Exception failure) {
            ctx.rollback();
            throw failure;
        }
    }

    private static void receive(
            JMSContext ctx, Queue queue, String runId, boolean rollbackOne)
            throws Exception {

        // Select only this test batch to avoid accidentally consuming stale data.
        String selector = "runId = '" + runId + "'";
        JMSConsumer consumer = ctx.createConsumer(queue, selector);

        try {
            int count = 0;
            int limit = rollbackOne ? 1 : 5;

            while (count < limit) {
                Message message = consumer.receive(5000);
                if (message == null) {
                    System.out.println(
                        "TIMEOUT after " + count + " messages");
                    break;
                }

                if (!(message instanceof TextMessage text)) {
                    ctx.rollback();
                    throw new IllegalArgumentException(
                        "Lab only reads TextMessage");
                }

                int deliveryCount = message.propertyExists(
                    "JMSXDeliveryCount")
                    ? message.getIntProperty("JMSXDeliveryCount") : -1;

                System.out.printf(
                    "RECEIVED id=%s seq=%d deliveryCount=%d body=%s%n",
                    text.getStringProperty("eventId"),
                    text.getIntProperty("seq"),
                    deliveryCount,
                    text.getText());

                if (rollbackOne) {
                    ctx.rollback();
                    System.out.println("ROLLED_BACK: message not ACKed");
                    return;
                }

                // Production: perform idempotent side effects before commit.
                ctx.commit();
                count++;
            }
            System.out.println("RECEIVE_COMMITTED count=" + count);
        } finally {
            consumer.close();
        }
    }

    private static String env(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env var " + key);
        }
        return value;
    }
}
~~~

The code intentionally targets a configured **anycast** queue with no competing consumers. Change `runId` for each new lab round, e.g. `FILE01` and `JDBC01`; do not re-send the same `runId` and mistake them for the original five messages. Each `receive` run ACKs/commits the selected messages; therefore, to verify survival across restart, **do not run `receive` before the restart**.

### 7.3. Procedure for file journal

1. Create or use an independent **file-store lab instance**, with fresh data and queue `lab.storage.orders`. Verify `persistence-enabled=true`.
2. Start the broker, check the logs for which journal I/O is active, and confirm the queue is empty.
3. Run `StoragePersistenceLab send FILE01` and wait for `SEND_COMMITTED FILE01`.
4. Verify queue count is 5 with no active consumers.
5. **Stop the broker cleanly** using the instance script or management tool, keeping the entire `data` directory intact; restart it.
6. Run `StoragePersistenceLab receive FILE01` and expect all five events to be read; after commit, queue count returns to 0.

This result proves the **recovery path after a clean restart** for a batch of persistent messages. It is **not enough** to prove RPO during sudden power loss, disks without fsync, kernel crashes, or multi-node failures; those scenarios require dedicated failure injection while protecting lab data.

### 7.4. Procedure for JDBC store

1. Create **another lab instance** with the same logical queue but using the `database-store` configuration from section 4 and a separate DB/table set.
2. Start PostgreSQL first and verify the broker can load the JDBC driver and connect to the DB.
3. Start the JDBC Artemis instance; confirm configured tables are created/loaded and queue `lab.storage.orders` appears in the console.
4. Run `StoragePersistenceLab send JDBC01` and wait for `SEND_COMMITTED JDBC01`; verify queue count = 5 with no other consumers.
5. Cleanly stop **only the Artemis process**—**do not stop PostgreSQL and do not drop tables**—then start the broker again.
6. Run `StoragePersistenceLab receive JDBC01`. All five events should be read and ACKed/committed; queue count drops to 0.

**Environment warning:** The Java code uses URL `tcp://127.0.0.1:61616`. When using two instances, run them one at a time on that port **or** update the URL to match the active instance's port; do not start two brokers binding to the same port.

### 7.5. Verification table

| Criterion | File journal lab | JDBC store lab |
|---|---|---|
| Send commit succeeded | `SEND_COMMITTED FILE01` | `SEND_COMMITTED JDBC01` |
| 5 messages present before restart | Check broker queue count | Check broker queue count |
| Data remains after clean restart | Expected yes | Expected yes |
| Receive and commit 5 messages | Expected yes | Expected yes |
| Test `rollback-one` (on a fresh batch) | Message redelivered by broker per policy | Same JMS semantics |
| Infrastructure persistence evidence | Journal/bindings/paging/large-message files | Broker tables in DB + transactions/WAL |
| When storage backend is unavailable | Volume/journal I/O errors | DB/connection/WAL errors |
| Production durability evidence | Requires crash/restore/HA tests | Requires crash/DB failover/restore/HA tests |

**Do not use direct inspection of journal files or SQL rows as business verification criteria.** Queue counts via broker management and clients reading the expected `eventId`s after restart provide application-level proof; backup/restore drills provide operational proof.

## 8. Meaningful comparative benchmarking

Do not run `send 5` once and conclude which store is faster. A reproducible measurement requires:

1. **Same Artemis version**, JDK, client, JMS message type, queue setup, and security for both configurations.
2. **Same hardware quota** accounting for RDBMS resources: CPU, RAM, disk, network, IOPS, WAL volume, connection limits.
3. Multiple payload scenarios: e.g., **1 KiB**, **32 KiB**, **1 MiB** (and realistic large-message thresholds), both single-queue and multi-queue.
4. Persistent producers with clearly defined ACK/commit modes: commit per message vs. batch of 100; do not compare transacted on one side with fire-and-forget on the other.
5. Measure **p50/p95/p99 latency** for send/commit, steady-state throughput, queue end-to-end latency, backlog growth, CPU, memory, disk/WAL I/O, and errors.
6. Test **DB/network interruption** for JDBC and **storage stall/fsync latency** for file, over equivalent test durations under load.
7. Run long enough to span a checkpoint cycle, journal rotation/compaction, and paging if applicable. Record warm-up and discard unstable initial numbers.

### Illustrative metrics table *for learning how to read results only*

| Metric (hypothetical, not a real benchmark) | File journal | JDBC store |
|---|---:|---:|
| P95 commit latency | 4 ms | 12 ms |
| P99 commit latency | 15 ms | 75 ms |
| Steady-state throughput | 8,000 msg/s | 4,500 msg/s |
| RTO after restart | 8 s | 12 s |

These numbers are **purely hypothetical** and must not be cited for product selection. Local PostgreSQL on NVMe or high-end storage can behave differently from a remote DB with synchronous replicas. What matters are **actual SLOs** and team operational costs, not an environment-free benchmark.

### 8.1. Common sources of bias

- File journal on local NVMe vs. JDBC using a DB across another network zone → unbalanced comparison.
- JDBC sharing a DB with OLTP workloads, measuring lock/SQL contention from other apps.
- Enabling fsync/synchronous commit on one side while relaxing durability on the other to boost numbers.
- Testing 1 KiB messages when production has large messages, paging, and heavy consumer ACKs.
- Measuring only `producer.send()` without counting transaction commit time.
- Different auto-create queue settings, consumer counts, prefetch/consumer windows, or TTL/DLQ configs.
- Benchmarking during unrecorded backups, checkpoints, or DB failovers.

**Benchmark conclusion:** When evaluating performance, measure at the exact guarantee boundary your business relies on—typically **broker-confirmed transaction commit**—and keep durability equivalent before comparing.

## 9. Backup, restore, and migration: practical limitations

### 9.1. File journal: backups must keep multiple regions consistent

In file-store mode, queue metadata and message data can span separate directories. Copying directories individually while the broker is actively writing does not guarantee a **point-in-time consistent snapshot**. The simplest approach for a lab is stopping the broker cleanly before backing up; production can use consistent snapshot/backup mechanisms supported by Artemis documentation and the storage provider.

On restore, restore **the entire required dataset**, with matching versions and paths, then start the broker and verify queues/messages/transaction states.

### 9.2. JDBC store: use DB backups, but restore the full broker state

With JDBC, use **transactionally consistent backup/PITR** of PostgreSQL or the corresponding RDBMS. Backing up only the message table without bindings, page store, large messages, or node manager state may fail to yield a valid broker.

Specifically:

- Manage **retention and point-in-time**: restoring a DB to an earlier point can bring back already-ACKed messages or lose messages committed after the restore point. Consumers must be idempotent.
- Keep schema, version, driver, identity, and broker configuration aligned with the restored DB.
- Do not "clear the DLQ" or "delete messages" via manual `DELETE FROM ART_MESSAGES`.
- Do not treat a successful DB backup as sufficient: run **real restore drills** and have a client verify messages by `eventId`.
- RDBMS backups may offer strong encryption, access control, and auditing, but also introduce a new sensitive access surface.

### 9.3. Switching `file journal → JDBC` does not migrate backlog automatically

This is a mistake that can make the system appear to have "lost" messages:

~~~text
Initially:
  file store holds 20,000 un-ACKed messages

Operator edits broker.xml:
  <store><database-store>...</database-store></store>

Broker restarts:
  JDBC store is a different store.
  Old messages are NOT automatically imported from the file journal.
~~~

**Do not switch store backends by changing one XML tag on a production instance that still holds data.** Depending on needs, follow a controlled migration procedure:

1. Inventory queues, durable subscriptions, DLQs/expiry, backlogs, schemas, TTLs, message IDs, and permissions.
2. Stop producers or coordinate cutover, recording checkpoints/`eventId`s.
3. Drain the backlog out of the old store using a consumer, bridge, or **version-supported** export/import, then publish to the new store with confirmations and idempotency.
4. When ordering must be preserved, pause or partition cutover per stream/aggregate; avoid running two delivery paths that cause unintended duplicates.
5. Verify before/after message counts per queue, `eventId`s/hashes, ACKs, DLQs, durable subscriptions, and transactions.
6. Maintain backups and a clear rollback plan; only delete the old store after acceptance evidence is confirmed.

**Risk:** Republishing as new messages typically generates new `JMSMessageID`s; TTL, priority, selectors, delivery count, delayed messages, and provider-specific headers also need a migration plan—you cannot assume "copying the body is enough."

## 10. Operational observability and failure symptoms

| Symptom | What to check in File journal | What to check in JDBC store |
|---|---|---|
| Broker fails to start | Directory permissions, journal file locks, corruption, out of disk | Is DB running? Driver class loaded? URL/auth/TLS/schema grants valid? |
| Slow `send/commit` | Fsync, journal sync, disk latency, compaction, paging | Network RTT, connection/transaction latency, locks, WAL fsync/checkpoints |
| Throughput drops on large payloads | Large-message dir, paging, disk throughput | BLOB handling, page-store table, DB I/O and driver limits |
| Backlog growing steadily | Producer rate > consumer ACK, paging volume | Same, plus DB table/WAL growth |
| Broker loses store connection | Disk/volume unavailable | DB failover, connection resets, credential rotation, pool starvation |
| Disk full | Journal/paging/large-message volume | DB data/WAL volume, tablespaces, temp files |
| Slow failover | Journal recovery/HA policy, volume attach | DB/HA locks, recovery, connection setup, replication lag |
| Messages gone after migration | Possibly pointing to a fresh JDBC store | Not imported from old file-store |
| Restored backup unusable | Snapshot missing bindings/paging/large messages | DB backup missing tables/schema or inconsistent |
| Clients see duplicates after restore | ACK state rolled back in time | DB PITR restored messages ACKed after the restore point |

### Recommended metrics

**Broker:**

- Queue count/ready/delivering, enqueue/dequeue/ACK rates, oldest message age.
- Redeliveries, expirations, DLQ, transaction rollbacks, active paging.
- P95/P99 send/commit latency and error/timeout rates.
- Broker startup, recovery, and HA takeover durations.

**File store:**

- IOPS, disk throughput, fsync latency, volume utilization.
- Journal file count/size and paging/large-message utilization.
- Filesystem errors, permissions, I/O timeouts, snapshot age.

**JDBC:**

- DB connectivity and connect/execute/commit times.
- Active connections, lock waits, deadlocks, statement latency.
- WAL generation, checkpoint/sync latency, tablespace growth, replication lag.
- Backup/PITR age, restore drills, and DB failover times.

Use **`eventId`** across layers for reconciliation rather than SQL table names or journal file offsets as business keys. Retain broker/DB logs safely and avoid exposing plaintext credentials or sensitive payloads in diagnostics.

## 11. Exercises and decision scenarios

### Exercise 1 — Choosing a store by SLO

A system requires 20,000 persistent messages/sec with p99 commit under 15 ms. The team has local NVMe and already runs Artemis replication HA, without a dedicated DBA. Which baseline store should you benchmark first? Explain using commit latency, IOPS, recovery, and operational cost criteria.

**Analysis direction:** Start with the file journal (with the I/O type suited to the hardware) and benchmark against the exact SLO. Do not choose JDBC merely because the organization already has PostgreSQL; you need data proving the DB meets p99/throughput/HA targets.

### Exercise 2 — DB governance requirement

A bank mandates that all middleware data live inside a governed RDBMS with backups, encryption, PITR, and RBAC, at moderate message volume. When is JDBC store worth evaluating? Which DB failover, transaction durability, driver compatibility, and restore tests are mandatory?

**Analysis direction:** JDBC can reduce governance friction when a strong DB platform is already in place, but you must account for DB licensing/ops, WAL/replication, network dependencies, and real SLOs.

### Exercise 3 — "Switching stores" made queues disappear

After switching from file journal to JDBC, the console shows only a new empty queue; previously the file store held 3,500 messages. Are the messages definitely deleted? What recovery/migration procedure is required?

**Analysis direction:** The old store is not read automatically by JDBC; **do not delete old data**, halt risky actions, verify the backend/instance, restore the old config if appropriate, and drain/forward the backlog safely.

### Exercise 4 — Durability and transactions

A producer calls `JMSProducer.send()`, then the process crashes **before** `JMSContext.commit()`. Can you assert that the persistent message was committed by the broker? If the client times out **at the exact moment of commit**, how does the outcome differ?

**Analysis direction:** Sending within a transacted context before commit is insufficient to confirm; a timeout right at commit creates an indeterminate client state, requiring idempotency/outbox.

### Exercise 5 — Restoring DB to yesterday

A DBA restores the database store using PITR to 23:00 yesterday. Some events ACKed between 23:00 and 01:00 reappear. Is this an Artemis bug? How does the application guard against duplicate side effects?

**Analysis direction:** Restoring durable state to an earlier point can bring back messages ACKed after that point, or lose messages committed after it; requires RPO/runbooks/idempotency.

### Exercise 6 — Two brokers pointing to the same PostgreSQL

Operations starts two independent active Artemis brokers on two hosts with the same JDBC URL and the same `ART_MESSAGES` table, hoping to double throughput. What is wrong? Distinguish shared-store HA from clustering with separate stores.

**Analysis direction:** Sharing a store does not mean active/active clustering; you need a proper HA/lease policy or independent stores per live broker with valid clustering/routing.

### Lesson completion criteria

Learners should be able to explain and demonstrate:

- Which persistence data groups the file journal and JDBC store manage.
- How to enable `database-store` in the right place in `broker.xml`, with a valid JDBC driver and database.
- Why durable queue + persistent message + broker sync/DB durability + commit are all needed to form a meaningful guarantee chain.
- How to verify five messages surviving a restart on **both backends**, without confusing this with a crash test.
- Measurable criteria for choosing a store: SLOs, HA, backup/restore, DB dependencies, I/O, and operations.
- Why **switching stores is not migration**, DB backups are not broker HA, and JDBC tables are not a business API.

## 12. Conclusion and reference documentation

The **file journal** is the right baseline for many Artemis workloads because its write path is optimized for messaging and has fewer external infrastructure dependencies. The **JDBC store** is worth evaluating when an existing DB platform, governance requirements, and HA/backup capabilities provide real operational benefits while p95/p99, throughput, and failover still meet SLOs. Neither solution is immune to crashes, point-in-time restores to the past, backend outages, or duplicates from un-ACKed consumers.

When making the decision, follow this order: **define required durability semantics → verify broker/client/version → configure exactly one store → test persistent send/commit and restart → measure errors/latency under load → rehearse backup/restore and failover → finalize RPO/RTO and runbooks**.

**Official documentation to verify per version:**

- [Apache ActiveMQ Artemis — Persistence](https://artemis.apache.org/components/artemis/documentation/latest/persistence.html): file journal, JDBC database store, and related parameters.
- [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): addresses, anycast queues, routing, and storage semantics.
- [Apache ActiveMQ Artemis — High Availability](https://artemis.apache.org/components/artemis/documentation/latest/ha.html): HA policies, replication/shared-store, and takeover boundaries.
- [Apache ActiveMQ Artemis — Paging](https://artemis.apache.org/components/artemis/documentation/latest/paging.html): impact of address-full policy and paging.
- [Apache ActiveMQ Artemis — Large Messages](https://artemis.apache.org/components/artemis/documentation/latest/large-messages.html): handling and storing large payloads.

> **Key takeaway:** Choosing JDBC or file journal is a decision about the **broker's durability path and failure domain**, not a change to the JMS API. Producer/consumer code still sends, receives, commits, and rolls back as before; what must be proven by measurement is that data and business state recover correctly when real system failures occur.
