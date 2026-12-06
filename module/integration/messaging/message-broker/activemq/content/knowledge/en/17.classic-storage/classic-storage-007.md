# Consistent Backup and Recovery by Persistence Adapter Type

> **Chapter:** Classic Storage  
> **Scope:** Apache **ActiveMQ Classic** and how to protect message stores across **KahaDB**, **mKahaDB**, and **JDBC persistence adapters**. Focuses on backup consistency points, required files/tables, isolated recovery, and JMS verification. Paths/commands below are lab examples; verify against your running Classic instance and version before use.

## 1. "Backing up the broker" depends on the persistence adapter

A Classic broker holds `OrderCreated(O-1001)` sent in `PERSISTENT` mode, durable topic subscriber backlogs, DLQ messages, and some scheduled messages. After server failure, operations rebuilds the broker from a backup. If only `activemq.xml` or a single journal file was copied, the new broker may start yet **fail to recover messages**, lose subscriptions, or drift out of sync with ACK state.

The first question must be: **Which persistence adapter is Classic using, and where does state reside?**

| Adapter / case | Primary data location | Preferred strategy for a consistent backup | Common mistake |
|---|---|---|---|
| **KahaDB** | Broker's KahaDB directory: journal segments, index, redo/metadata | **Cold backup** after cleanly stopping the broker; copy the **entire** store directory | Copying only `db-*.log` while the broker is writing or omitting the index |
| **mKahaDB** | Multiple KahaDB stores managed per filter/destination under parent dir | Stop the broker, back up the **entire store tree**, not just one queue's folder | Missing sub-stores or multi-store metadata |
| **JDBC persistence** | Tables and metadata in the database used by the JDBC adapter | DB-native consistent backup/snapshot, ideally with the broker quiesced/stopped; use PITR if available | Copying separate tables via `SELECT` while the broker writes, or copying only broker filesystem |
| **Memory / non-persistent** | State in RAM; messages are not durably persisted | No reliable message backup across restarts from RAM | Assuming "persistent producer" suffices even when broker persistence is off |
| **Legacy LevelDB / replicated LevelDB** | Store and replication mechanism of older Classic versions | Backup/recovery plan **for that exact version**, checking topology/format | Applying KahaDB procedures or copying one replica and calling it a cluster snapshot |

**No single command backs up every adapter.** This is why **adapter config, broker version, data paths, and timestamp** must be saved alongside every backup artifact.

### 1.1. What level of "consistency" is required?

There are at least three layers:

1. **File/DB consistency:** data is captured at a point where the store can open and recovery does not see an invalid combination of files/tables.
2. **Broker transaction consistency:** messages sent/ACKed in uncommitted transactions are not arbitrarily turned into committed after restore; journal or DB snapshots reflect a supported transaction state.
3. **Application consistency:** events in the broker match expectations of producers/consumers and external business databases. **Backing up only the broker does not create an atomic checkpoint with application databases.**

For example: at backup time, message `O-1001` is awaiting ACK. Afterward, the consumer commits its DB and ACKs. Upon restoring the older backup, the message may reappear **even though the database already recorded processing**. This is a normal consequence of restoring to an earlier point in time, not proof of a broker bug. Consumers must still be idempotent.

```mermaid
flowchart TD
    A["Identify adapter and all state stores"] --> B["Choose recovery point / RPO"]
    B --> C["Quiesce producers/consumers and stop broker cleanly"]
    C --> D{"Persistence adapter?"}
    D -->|"KahaDB / mKahaDB"| E["Back up entire store directory + config"]
    D -->|"JDBC"| F["DB-native snapshot/dump/PITR + config"]
    D -->|"Memory"| G["No message store to recover"]
    E --> H["Checksum and store manifest"]
    F --> H
    H --> I["Test restore in isolated environment"]
    I --> J["Reconcile messages / subscriptions / DLQ / logs"]
```

**RPO** (Recovery Point Objective) is the maximum acceptable data loss, whereas **RTO** (Recovery Time Objective) is the time required to restore service. A once-daily cold backup may yield a consistent copy yet **cannot meet a few-minute RPO**. Lowering RPO requires appropriate snapshot/WAL/replication strategies, not simply running `tar` more often while the broker writes.

## 2. Before backing up: verify the exact instance, store, and state

In Classic, `conf/activemq.xml` typically contains `<persistenceAdapter>` inside the broker configuration. Do not infer the adapter from a Docker image name, leftover directories on disk, or Java client version. A broker may have switched from KahaDB to JDBC while an old KahaDB folder remained behind.

Example **KahaDB** (fragment inside existing `<broker>`):

```xml
<persistenceAdapter>
    <kahaDB directory="${activemq.data}/kahadb"
            journalMaxFileLength="32mb"/>
</persistenceAdapter>
```

Example **JDBC** (`brokerDataSource` bean must be declared separately pointing to the configured DB):

```xml
<persistenceAdapter>
    <jdbcPersistenceAdapter dataSource="#brokerDataSource"/>
</persistenceAdapter>
```

If using **mKahaDB**, it may look like:

```xml
<persistenceAdapter>
    <mKahaDB directory="${activemq.data}/mKahaDB">
        <filteredPersistenceAdapters>
            <filteredKahaDB perDestination="true">
                <persistenceAdapter>
                    <kahaDB journalMaxFileLength="32mb"/>
                </persistenceAdapter>
            </filteredKahaDB>
        </filteredPersistenceAdapters>
    </mKahaDB>
</persistenceAdapter>
```

These XML snippets are **independent alternatives**; never place all three adapters side by side in the same broker. `${activemq.data}` is a Classic configuration variable resolved at runtime; determine the **actual resolved path** before backing up.

### 2.1. Create a pre-stop state inventory

| Subject | What to record |
|---|---|
| Broker | Classic version/build, broker name, active node, active `activemq.xml` file |
| Persistence adapter | KahaDB/mKahaDB/JDBC, actual directory or DB/schema/table prefix |
| Destinations | Queues, DLQs, durable topic subscriptions, pending/delivering counts |
| Scheduler | Whether `schedulerSupport` is enabled; whether the job scheduler store sits **outside** the KahaDB directory |
| Transactions | Open transacted sessions, pending ACKs, prepared/in-doubt XA transactions (if XA is used) |
| Platform | Docker named volume/bind mount, service account, file ownership, filesystem, database version |
| Recovery | RPO/RTO, backup timestamp, artifact checksums, externally managed TLS/secret configs |

Note on the scheduler: ActiveMQ Classic supports delayed/scheduled delivery via a job scheduler; when enabled, scheduled data may use a **separate job scheduler store** from the main message store. **Backing up KahaDB while forgetting the scheduler store** can cause scheduled events never to return after restore. Verify actual paths per your broker config/version.

### 2.2. Quiescing does not mean "discard all pending messages"

Recommended sequence for a **cold backup**:

1. Stop application producers/jobs/schedulers from sending new messages; do not generate new work.
2. Let in-progress consumers finish/commit necessary work. For deliveries with uncertain state, close/roll back per design; **do not blindly ACK** just to bring queues to 0.
3. Capture verification baselines: message IDs/event IDs, queue depths, durable subscription backlogs, DLQs, scheduled job counts, and transaction states.
4. **Gracefully stop the broker** using the exact instance's service manager (systemd/service, Classic script, or Docker stop with an ample grace period).
5. **Verify the JVM/process has completely exited**, and no other broker/standby is writing to the store before copying data.

On Classic distributions with standard scripts, you can run:

```bash
# Example on a direct ActiveMQ Classic host installation:
./bin/activemq stop

# Verify the actual process stopped via service manager / process monitor.
# Do not rely solely on the stop command returning exit code 0.
```

With Docker Compose, you can use `docker compose -p classic-lab stop -t 90 broker` **if the Compose service is indeed named `broker`**. That is an illustrative name, not a claim every image uses it. Avoid immediate `docker kill` while the broker is flushing journals, unless intentionally testing crash recovery.

**Backing up only when the broker is cleanly stopped** is the simplest way to obtain a verifiable checkpoint. Production systems requiring online backups must use supported **atomic/consistent** storage- or DB-level snapshots with tested recovery; copying live changing files sequentially does not constitute a consistent hot backup.

## 3. KahaDB: back up the whole store, not just the journal

KahaDB is ActiveMQ Classic's common persistence adapter. Depending on config/version, the store directory typically holds journal segments like `db-*.log`, index/metadata like `db.data`, and recovery files. The broker writes, rotates segments, and cleans up journals as messages/ACKs/transactions progress.

**Why not copy only `db-*.log`?** A checkpoint needs consistency across logs, indexes, journal positions, transaction metadata, and broker state. Copying files sequentially while the broker runs can capture **the index from t1** alongside **the journal from t2**. Even though parts can rebuild on startup, **do not** treat self-recovery as a backup method.

### 3.1. What must be preserved at minimum?

- **The entire KahaDB directory** specified in `<kahaDB directory="...">`, including related files/subdirectories — never cherry-pick individual segments.
- **Broker configuration** using KahaDB, plus destination, policy, durable subscription, and security configs if stored externally.
- **Scheduler store** if scheduled messages are used and reside on a separate path.
- Java version, ActiveMQ Classic version, plugins/customizations, filesystem permissions, mount/volume mappings.
- Archive checksums and a manifest so restorers can match the right backup to the right instance.

Depending on setup, `tmp_storage`/temp directories may vary; **never promise** to recover non-persistent messages by copying temp files. `PERSISTENT` mode and broker persistence are prerequisites for recoverable data, and messages already ACKed may no longer exist in the snapshot.

### 3.2. Cold backup on Linux

Assuming KahaDB's **actual path** is verified as `/srv/activemq/data/kahadb`, the broker is completely stopped, and the backup user has read access. The example below creates an archive outside the store:

```bash
# Run AFTER broker is stopped and path is verified.
STORE=/srv/activemq/data/kahadb
BACKUP=/srv/activemq/backups
STAMP=2026-11-17T-backup01

test -d "$STORE" || { echo "Store path not found"; exit 1; }
mkdir -p "$BACKUP"

tar -C "$STORE" -czpf "$BACKUP/classic-kahadb-$STAMP.tar.gz" .
tar -tzf "$BACKUP/classic-kahadb-$STAMP.tar.gz" >/dev/null
sha256sum "$BACKUP/classic-kahadb-$STAMP.tar.gz" \
  > "$BACKUP/classic-kahadb-$STAMP.tar.gz.sha256"
```

**Note:** these are example Bash commands, not commands to run blindly on any host. `/srv/activemq/data/kahadb` may **not** exist in a real installation; retrieve the path from broker runtime/config first. If backups live on the same failing disk, the archive can be lost too; copy to independent storage with proper access controls.

If the scheduler store uses `/srv/activemq/data/scheduler`, **back up the entire scheduler store separately** at the same broker stop point, and label both archives as belonging to the same checkpoint. Do not assume archiving KahaDB alone covers delayed jobs.

`tar -tzf` only verifies the archive table of contents is readable; **it does not prove the broker can open it**. `sha256sum` detects transfer/storage corruption, yet still does not replace restore testing.

### 3.3. Restoring KahaDB into an isolated broker

1. Provision a **Classic instance of a compatible version** with the backup; never run it on the live store.
2. Configure different listeners/ports or disable ingress; **prevent** production clients from accidentally connecting and consuming restored messages.
3. Stop the test broker, prepare an **empty data directory** owned by the service user, and ensure no process holds a lock file.
4. Extract the **entire archive** into the exact KahaDB directory; restore the scheduler store from the same checkpoint if applicable.
5. Apply the saved config, verifying file ownership/permissions, mount paths, broker version, plugins, and credentials.
6. Start the test broker, read store recovery logs, and inspect queues/backlogs/durable subscriptions/scheduled jobs and message IDs.
7. Only after an isolated restore passes should the same procedure be used for disaster recovery. **Never extract over an open live store.**

Example restoring a full archive onto a **stopped lab instance**:

```bash
# Target directory created empty; test broker is STOPPED.
RESTORE=/srv/activemq-test/data/kahadb
ARCHIVE=/srv/activemq/backups/classic-kahadb-2026-11-17T-backup01.tar.gz

mkdir -p "$RESTORE"
tar -C "$RESTORE" -xzpf "$ARCHIVE"
# Re-verify file ownership for the test broker's service account.
# Do not start the test instance before restoring corresponding scheduler/config.
```

Do not manually delete index or lock files just because they appear after restore. Distinguish a **lock file actively held by a running process** from one sitting on disk; stop and verify no other broker is using the store before intervening.

## 4. mKahaDB: consistency spans the **entire store tree**

**Multi KahaDB** can split data across multiple KahaDB stores — e.g., per destination or via `filteredPersistenceAdapters`. This changes the unit of backup:

```text
Classic Broker (logical structure illustration)
└── mKahaDB parent
    ├── multi-store coordination metadata
    ├── store / filter A  -> KahaDB journal + index
    ├── store / filter B  -> KahaDB journal + index
    └── store / filter C  -> KahaDB journal + index
```

Subdirectory names are determined by implementation/version; **do not deduce exact directory names from queue names**. Changing filters or `perDestination` can alter how the broker lays out stores.

**Rule:** stop the broker and back up the **mKahaDB parent directory and all child stores**, not only queues currently holding messages, because durable subscriptions, ACK metadata, and store management state still live there. If multiple mounts host multiple stores, ensure all mounts are captured at the same checkpoint; copying mount A while writing and mount B minutes later does not yield a broker-consistent snapshot.

### 4.1. Example mKahaDB backup

If the actual config resolves the parent to `/srv/activemq/data/mKahaDB`:

```bash
# Classic broker is STOPPED. Parent path is illustrative.
STORE=/srv/activemq/data/mKahaDB
BACKUP=/srv/activemq/backups
mkdir -p "$BACKUP"
test -d "$STORE" || { echo "Missing mKahaDB parent"; exit 1; }

tar -C "$STORE" -czpf "$BACKUP/classic-mkahadb-checkpoint01.tar.gz" .
tar -tzf "$BACKUP/classic-mkahadb-checkpoint01.tar.gz" >/dev/null
sha256sum "$BACKUP/classic-mkahadb-checkpoint01.tar.gz"
```

Restore requires the **matching mapping/filter configuration** and exact parent directory before starting the broker. Never transplant a single `orders` queue sub-store from one snapshot alongside a `billing` sub-store from another snapshot; mixing checkpoints breaks relationships among messages, ACKs, and transaction metadata.

### 4.2. Scenario: restore shows "one queue present, another missing"

If the broker starts and shows backlogs for only some destinations, check:

1. Did the backup include **all** child stores, or did a script archive only one subfolder?
2. Were `filteredKahaDB`, `perDestination`, directory prefix, and broker version preserved accurately?
3. Does the test runtime parent path point to the extracted backup, or did the broker initialize empty stores elsewhere?
4. Were the remaining destinations already consumed/ACKed or expired before the checkpoint?

Do not randomly edit filter configs and restart repeatedly "to see if queues appear": keep the original backup untouched and work on an **isolated recovery copy**.

## 5. JDBC persistence: use **database snapshots**, not KahaDB file copies

When Classic uses `jdbcPersistenceAdapter`, message/ACK state and metadata live in the database configured via `dataSource`. Tables typically bear names like `ACTIVEMQ_MSGS`, `ACTIVEMQ_ACKS`, and `ACTIVEMQ_LOCK`, though **actual names can change due to `tablePrefix`, schema, or version**. Never hardcode three table names and assume the backup is complete.

### 5.1. The consistency unit of JDBC is a transactional snapshot

Commands like:

```sql
-- ILLUSTRATES AN UNSAFE PRACTICE ONLY, DO NOT USE AS BACKUP:
SELECT * FROM ACTIVEMQ_MSGS;  -- captured at t1
SELECT * FROM ACTIVEMQ_ACKS;  -- captured at t2
```

do not capture a single point in time. The broker may have ACKed or inserted messages between the two `SELECT`s. Backups must use an **RDBMS-supported consistent dump/backup/snapshot mechanism** covering all required schemas and metadata.

**Preferred lab approach:** cleanly stop the Classic broker, ensure no other broker/standby or job is writing to persistence tables, and then take a **database-native backup**. The database server **can stay running** for backup tools to work; a "cold broker backup" **does not** require shutting down the database.

**If online backup is required:** use transactional snapshots or physical backups with WAL/redo per DB documentation, checking application consistency. In PostgreSQL, `pg_dump` produces an MVCC-consistent logical snapshot as of start time; for physical backups, use `pg_basebackup` plus WAL per supported procedures. **Never copy a running PostgreSQL data directory directly** with a `cp -r`.

### 5.2. PostgreSQL example: logical backup of Classic's dedicated database

Suppose the broker stores data in a **dedicated database** `classic_broker` on PostgreSQL. Classic is verified stopped, and the backup role holds necessary privileges. In Bash, authenticate via `.pgpass`/`PGPASSFILE` or another secure mechanism; never embed passwords in commands, URLs, or drafts:

```bash
export PGHOST='db.internal.example'
export PGPORT='5432'
export PGUSER='broker_backup'
export PGDATABASE='classic_broker'

mkdir -p backup
pg_dump --format=custom \
  --file=backup/classic-jdbc-checkpoint01.dump

# Verify the archive TOC is readable.
pg_restore --list backup/classic-jdbc-checkpoint01.dump \
  > backup/classic-jdbc-checkpoint01.contents.txt
sha256sum backup/classic-jdbc-checkpoint01.dump
```

`pg_dump` yields a consistent logical snapshot via PostgreSQL semantics. With the broker stopped and no writers active against the message store tables, the backup point is also easier to reason about operationally. Online, PostgreSQL still dumps consistently, though that state may lag behind the latest client confirmations; **declare the recovery point and RPO**, never promising to recover messages sent while the backup ran.

**Do not back up only a few guessed table names.** With a dedicated Classic DB, backing up the **entire database** is simpler; if the broker shares a database with other apps, establish clear schema/snapshot boundaries and ownership. Save related schema objects, `tablePrefix`, datasource/pool configs, and transaction boundaries.

### 5.3. Restoring JDBC into an isolated test database

Test restoring into an **empty, independent database** such as `classic_broker_restore`, with a test broker using a **different JDBC URL** from production. The command below assumes the target DB already exists with suitable roles/privileges:

```bash
# Run while the test broker is stopped, targeting an isolated test DB.
export PGHOST='db-test.internal.example'
export PGPORT='5432'
export PGUSER='restore_operator'

pg_restore \
  --dbname=classic_broker_restore \
  --no-owner --no-privileges \
  backup/classic-jdbc-checkpoint01.dump

# Check exit status and restore logs, not just command completion.
```

`--no-owner --no-privileges` helps when restoring under a different role in a **lab**, yet **does not recreate** privileges for the broker service account. After restoring, grant needed privileges on schemas/tables/sequences and verify datasource/lock settings before starting Classic. In production, follow the DBA's backup/restore plan and never overwrite a DB actively used by a live broker.

**PITR (Point-In-Time Recovery):** with physical backups + database WAL/redo, you can target a DB transaction recovery timestamp as supported by the engine, provided all logs are intact. Choose PITR points aligned with message production, commit/ACK, scheduler, and app state logs; picking a PITR timestamp "when the broker seemed healthy" does not guarantee cross-system consistency.

### 5.4. JDBC lock table and preventing two active brokers

Classic deployments can use DB-based locking/master–slave to ensure only one active broker owns the store. Tables like `ACTIVEMQ_LOCK` participate in ownership/lease tracking per configuration. After restore:

- The test broker must never connect to the **same production database** and contend for the lock with a live broker.
- Never manually delete/edit rows in the lock table upon seeing stale values; understand the locker/lease implementation and instance ownership first.
- Verify the test broker acquires active ownership on the **test DB**, with no unexpected standby writing test data concurrently.
- When changing DB endpoints/credentials, verify the broker genuinely uses the restored DB rather than silently creating empty tables in another schema.

If application and broker tables share one RDBMS, **one shared DB snapshot** can keep transactions consistent within that engine; however, producers/consumers and external services still hold independent state. Never equate "same DB server" with "all JMS and business changes are atomic" without true coordinated transactions.

## 6. Legacy adapters, memory stores, and special cases

### 6.1. Memory persistence

When a broker is configured without persistence, message state lives in memory and can vanish on restart. A producer's `DeliveryMode.PERSISTENT` **cannot create** a durable store when the broker runs non-persistently. In that case, backups cover **configuration and environment**, never promising queue backlog recovery.

### 6.2. LevelDB / replicated LevelDB in older Classic deployments

Some legacy Classic deployments use LevelDB or replicated LevelDB. They have distinct storage mechanics and/or topologies compared to KahaDB; support depends on version. **Never blindly apply** KahaDB `tar` scripts or treat a single replica snapshot as a consistent cluster-wide image.

Recommended approach:

1. Identify exact broker version, store implementation, active node, and sync/replication mechanism.
2. Follow snapshot/recovery procedures supported for that distribution and architecture; test fault recovery in an isolated environment.
3. Preserve cluster metadata, quorum/identity, storage, and matching configs; never start two nodes claiming ownership of the same copied data.
4. Plan a **controlled migration** to a supported adapter in your target version rather than assuming renaming the adapter on an old store auto-converts formats.

### 6.3. Prepared XA transactions and schedulers are state beyond "message bodies"

If Classic participates in XA/JTA, a backup may contain **prepared/in-doubt** transactions. Restoring one branch while the transaction manager holds decisions from another checkpoint creates inconsistency. Back up and restore **transaction manager recovery logs** alongside resource participants under a coordinated plan, or resolve each Xid per logged decisions.

For scheduled messages, locate the job scheduler store and synchronize stop/copy points with the main store. A queue can look empty at snapshot time while holding pending delayed schedules: losing the scheduler store means those messages never fire after restore even when the KahaDB message store was fully backed up.

## 7. Verifying recovery with Java/JMS without losing messages

Seeing the broker start and open the web console **is not enough** to declare a backup valid. A verification test must check **checkpointed messages** post-restore without ACKing/consuming them. With ActiveMQ Classic 5.x, JMS `QueueBrowser` inspects queued messages **without acknowledging consumption**.

### 7.1. Maven example for Classic

This uses Java 17 and the **Classic `javax.jms` client** (not Artemis's `jakarta.jms`). The example pins `5.18.4` to demonstrate integration; choose the version matching your broker and environment. Save `pom.xml` in a separate lab project:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.messaging</groupId>
    <artifactId>classic-backup-probe</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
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
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.3.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

### 7.2. A probe that sends persistent messages and browses read-only

Create `src/main/java/ClassicBackupProbe.java`:

```java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.QueueBrowser;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

import java.util.Enumeration;

public final class ClassicBackupProbe {
    private static final String QUEUE = "lab.backup.check";

    public static void main(String[] args) throws Exception {
        boolean send = args.length == 2 && "send".equals(args[0]);
        boolean browse = args.length == 1 && "browse".equals(args[0]);
        if (!send && !browse) {
            throw new IllegalArgumentException(
                    "Usage: send <checkpointId> | browse");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://localhost:61616");
        String user = System.getenv().getOrDefault("BROKER_USER", "lab");
        String password = System.getenv("BROKER_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Set BROKER_PASSWORD");
        }

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        Connection connection = factory.createConnection(user, password);
        try {
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                Queue queue = session.createQueue(QUEUE);
                if (send) {
                    sendOne(session, queue, args[1]);
                } else {
                    browseWithoutAck(connection, session, queue);
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void sendOne(Session session, Queue queue, String id)
            throws JMSException {
        MessageProducer producer = session.createProducer(queue);
        try {
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);
            producer.setTimeToLive(0L);
            TextMessage message = session.createTextMessage(
                    "backup-probe:" + id);
            message.setStringProperty("checkpointId", id);
            producer.send(message);
            System.out.printf("SENT checkpointId=%s jmsId=%s%n",
                    id, message.getJMSMessageID());
        } finally {
            producer.close();
        }
    }

    private static void browseWithoutAck(Connection connection,
                                         Session session, Queue queue)
            throws JMSException {
        QueueBrowser browser = session.createBrowser(queue);
        try {
            connection.start();
            Enumeration<?> items = browser.getEnumeration();
            int count = 0;
            while (items.hasMoreElements()) {
                Message message = (Message) items.nextElement();
                System.out.printf(
                    "VISIBLE checkpointId=%s jmsId=%s persistent=%s%n",
                    message.getStringProperty("checkpointId"),
                    message.getJMSMessageID(),
                    message.getJMSDeliveryMode()
                            == DeliveryMode.PERSISTENT);
                count++;
            }
            System.out.println("BROWSED_COUNT=" + count);
        } finally {
            browser.close();
        }
    }
}
```

**Test conditions:** queue `lab.backup.check` must exist or Classic must allow auto-creating the destination; the user needs `send` and `browse`/`consume` permissions per security policy. Stop other consumers while running the probe so counts do not shift. `QueueBrowser` inspects **without ACKing**, though browse output may not represent an immutable snapshot if the broker is concurrently writing or dispatching.

### 7.3. Practice: "send -> checkpoint -> restore -> browse"

On the **original lab Classic broker**, before backing up:

```bash
export BROKER_URL='tcp://localhost:61616'
export BROKER_USER='lab'
export BROKER_PASSWORD='replace-with-local-lab-secret'

mvn -q compile exec:java \
  -Dexec.mainClass=ClassicBackupProbe \
  -Dexec.args="send checkpoint-001"

mvn -q compile exec:java \
  -Dexec.mainClass=ClassicBackupProbe \
  -Dexec.args="browse"
```

Record `checkpointId=checkpoint-001` and `JMSMessageID`. Then:

1. Stop producers/consumers, stop the broker cleanly, and take a **backup matching the adapter** per sections 3–5.
2. Start the original broker again if continuing lab work; **do not overwrite the original broker with data from the restore test**.
3. Restore the artifact into an **isolated** test broker using a different port (e.g., `tcp://localhost:61626`) or isolated network. If using JDBC, the test broker must point to the restored DB, not the live DB.
4. In the test terminal, set `BROKER_URL=tcp://localhost:61626` and run `browse` again.
5. Verify `checkpoint-001` and the expected message ID/body are present, along with any DLQ/durable subscription data to preserve.
6. Run `browse` a second time: the message count **does not decrease from browsing**. To test consumer recovery, run a separate consumer, keeping in mind ACK/commit will consume the message.

If the test broker starts after restore yet **lacks `checkpoint-001`**, check the store/DB/schema path, active adapter, queue name, version, test consumer actions, and checkpoint timing. Do not jump to assuming the archive is corrupted merely because queue depth is 0.

## 8. Common backup/restore failure matrix

| Situation | Consequence | Verification and remediation |
|---|---|---|
| Copying KahaDB while broker writes | Journal/index from different times; recovery errors or lost state | Use cold backup; if online is mandatory, use tested consistent snapshots |
| Backing up only `db-*.log` | Missing metadata/index and possibly store components | Back up the **entire** KahaDB directory |
| mKahaDB copied only one queue folder | Other child stores and metadata omitted | Back up parent and all mapped stores under one checkpoint |
| Restoring to an instance configured for **JDBC** instead of KahaDB | Broker opens an empty DB and ignores the KahaDB archive | Match adapter, data directory, version, and config |
| Copying select JDBC tables with separate queries | Snapshot inconsistent between messages and ACKs | Use DB-native transactional backup or engine-supported physical backup |
| Restoring JDBC into a DB still used by production broker | DB lock contention or state/availability corruption | Restore only into an isolated DB and update test datasource |
| Forgetting job scheduler store | Scheduled messages never return | Locate and back up scheduler at the same checkpoint |
| Forgetting durable subscription metadata | Topic backlogs do not recover as expected | Restore full persistence store and related configs |
| Forgetting external TLS/roles/plugins | Broker starts, yet clients fail to connect or route differently | Keep config manifest, versions, and secrets via secret manager |
| Messages "reappear" after restoring an old backup | Snapshot predates consumer ACK / DB commit | Check checkpoint time, idempotency; this can be expected replay |
| ACKed message missing from backup | ACK committed before checkpoint | Expect only data present at the **recovery point** |
| Prepared XA transactions present | Missing TM decision or checkpoint skew with external DB | Recover per Xid/TM recovery logs; avoid arbitrary heuristic rollbacks |
| Test broker won't start due to lock/store permissions | Store still owned by another broker or wrong user permissions | Stop all writers, verify actual lock and file permissions; do not force-delete journals |

### 8.1. Which broker do you back up in an active/passive setup?

In Classic using a shared filesystem or JDBC shared database, one node normally holds the **active owner** role for the persistence store. Never let a restore test open **the same store** concurrently with the live broker. When taking a cold checkpoint, verify both active and standby have **no writers**, preventing automatic failover to standby mid-backup.

A live standby does not imply data is consistent across two separate devices: verify whether **the store is truly shared or replicated**, how fencing/quorum/locking work, and which resource the backup targets. If failover happens during backup, discard/mark the uncertain snapshot and re-run under control.

## 9. Production recovery plan: do not blindly overwrite with a backup

Disaster recovery aims for more than "the broker starts." You must restore to a clear data point with unambiguous ownership while preventing duplicate consumer side effects:

1. **Declare incident and isolate the old broker:** guarantee the failed production broker cannot revive and write to the store post-restore. Enforce topology fencing.
2. **Select recovery point:** retrieve the archive/snapshot with complete timestamp, checksum, adapter, broker version, and logs. Identify messages sent after the checkpoint that may be missing.
3. **Prepare restore environment:** compatible broker version, matching adapter, correct filesystem/DB schema, config, credentials/roles, plugins, and scheduler store.
4. **Restore data properly:** for KahaDB/mKahaDB extract full store into an empty target while broker is stopped; for JDBC use RDBMS restore/recovery into the target DB; never mix methods.
5. **Verify before opening ingress:** inspect broker recovery logs, queue counts, durable subscriptions, DLQs, scheduled jobs, pending XA if any, and sample event IDs.
6. **Re-enable producers/consumers in stages:** rate-limit, enforce idempotency/inbox, avoid storms from replayed backlogs; watch errors, redeliveries, DLQs, and DB side effects.
7. **Reconcile:** compare sent events, queued events, and processed events around the backup timestamp; handle gaps/duplicates per business runbook.
8. **Record actual RPO/RTO:** were post-checkpoint messages lost, how long did recovery take until steady service, and what needs improvement?

### 9.1. Manifest to store alongside each backup

```text
Backup ID: classic-storage-checkpoint01
Timestamp/timezone: <ISO-8601>
Broker name / Classic version / Java version: <actual values>
Adapter: KahaDB | mKahaDB | JDBC
Store path OR DB endpoint/schema/table prefix: <verified>
Scheduler enabled / scheduler store path: <verified>
HA active owner / fencing state: <verified>
Archive names and SHA-256: <actual checksums>
Config/TLS/plugin references: <controlled locations>
RPO expected / snapshot recovery point: <actual>
Probe checkpointId + JMSMessageID: <actual>
Queue count / durable subscriber / DLQ snapshot: <actual>
XA prepared transactions / TM reference: <if relevant>
Restore test date, target and result: <actual>
```

Never store plaintext passwords or TLS private keys in the manifest. For transactional data or PII, encrypt backups and apply access controls, retention, and secure deletion. **An untested backup is only a hypothesis.**

## 10. Hands-on exercises and self-assessment

**Exercise 1 — Choosing by adapter:** Broker A uses `<kahaDB>`; broker B uses `<jdbcPersistenceAdapter>`; broker C uses `<mKahaDB>`. Build a table for each broker: where state lives, how to take a consistent backup, which files/schemas must be restored, and what must not be done while the broker is running.

**Exercise 2 — Checkpoint skew:** A consumer receives `O-1001` without ACKing at backup time. Afterward, it commits its DB and ACKs. Upon restore, `O-1001` reappears. Explain why and describe idempotency keyed by `orderId`/`eventId`.

**Exercise 3 — mKahaDB missing sub-store:** A backup script grabs only the folder named after queue `orders`. After restore, queue `billing` is empty. Define the exact backup scope and the evidence needed from runtime config rather than guessing folder names.

**Exercise 4 — JDBC online snapshot:** PostgreSQL serves the broker while `pg_dump` runs alongside active producers/consumers. How consistent is the DB snapshot? Why might the application still see missing messages compared to `send()`s executed **after** the snapshot started? To achieve a 5-minute RPO, how must backups/WAL be designed?

**Exercise 5 — Scheduler:** A broker holds scheduled delayed messages not yet visible on the queue. Restoring only the main KahaDB store leaves which messages missing? Locate the scheduler store config and design a checkpoint preserving both.

**Exercise 6 — Evidenced recovery:** Send persistent event `checkpoint-001` with `ClassicBackupProbe`, stop the broker, take a KahaDB backup, restore into a test instance, and run `browse` twice. Record `JMSMessageID`, queue depth, and recovery logs, confirming `browse` does not ACK. Repeat using JDBC backup/restore in a separate environment.

**Exercise 7 — Two-broker incident:** The active broker stops for backup, yet standby seizes the shared store and keeps accepting messages. Why can the copy be inconsistent? Propose fencing and a safe stop/backup/start sequence.

### Acceptance checklist

- [ ] Verified the **actually running** adapter along with its store path or DB/schema.
- [ ] Defined RPO/RTO and scope of relevant messages, durable subscriptions, DLQs, schedulers, and XA.
- [ ] Quiesced clients, stopped the broker cleanly, and confirmed **no active writer/standby** before cold backup.
- [ ] KahaDB/mKahaDB: copied the entire store tree; JDBC: took a DB-native consistent snapshot/backup.
- [ ] Preserved configs, versions, plugins, permissions, and secret references with a manifest; did not scatter secrets.
- [ ] Verified archives/checksums and restored into an **isolated environment without touching live stores/DBs**.
- [ ] Read recovery logs, reconciled event IDs, queues/durable subscriptions/DLQ/scheduler, and prepared transactions if any.
- [ ] Verified idempotent consumers, handled post-restore replay/gaps, and recorded actual RPO/RTO.

**Conclusion:** in ActiveMQ Classic, **backup consistency depends on the persistence adapter**: KahaDB needs the full directory, mKahaDB needs the full multi-store tree, and JDBC needs a transactional database snapshot/backup. Regardless of adapter, you must still preserve configs/scheduler/recovery state, perform controlled stops or snapshots, restore **onto an isolated copy**, and reconcile by message IDs and business state; an archive that merely reads cleanly is not enough to prove a backup reliable.
