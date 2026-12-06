# KahaDB, Journal, Index, and Startup Recovery Process

> **Chapter:** Classic Storage  
> **Product:** Apache ActiveMQ **Classic**; the exact KahaDB mechanism/files do not apply to Apache ActiveMQ **Artemis**.  
> **Objective:** Explain journal records, the KahaDB index, checkpoint/cleanup, and the recovery sequence on broker restart; practice verifying that persistent messages survive a restart and analyze limitations when the journal/index is corrupted.

## 1. Problem statement: the broker crashes after receiving a message but before consumer processing

Queue `orders.persisted` receives message `M1` with delivery mode `PERSISTENT`. The producer receives a send success response, and then the Classic broker is abruptly shut down before the consumer ACKs. Upon restarting, the broker must know:

- Was `M1` sent and committed to the store?
- Which destination does `M1` belong to, and has it been ACKed/removed yet?
- Are there any uncommitted or prepared JMS transactions?
- In which part of the journal is the message located so the broker can deliver it again to a consumer?
- Which part of the index can be used immediately, and which part of the index must be recovered from records after the checkpoint?

That is the job of **KahaDB** — the file-based persistence adapter that is the default in ActiveMQ Classic since 5.4. KahaDB is not an SQL database and is not the default storage component of Artemis.

```mermaid
flowchart LR
    P[Producer sends PERSISTENT] --> B[ActiveMQ Classic Broker]
    B --> J[(Append-only journal\nlog files)]
    J --> I[(B-tree / PageFile index)]
    I --> C[Cursor / consumer dispatch]
    C --> W[Consumer]
    W -->|ACK / transaction commit| B
    B -->|Write ACK record and update state| J
```

The diagram shows the **logical** flow and does not require the journal to wait for the index to be written to disk on every send. It is precisely sequential writing combined with checkpointing that allows the index to be updated lazily while remaining recoverable after a crash.

## 2. Data model: the journal is the change history, the index is the lookup structure

KahaDB combines two mechanisms:

1. **Append-only journal**: records events that change the state of the message store sequentially, avoiding random writes to multiple disk locations for each message.
2. **Paged index** (*PageFile*, using a B-tree-like lookup structure): stores processed metadata to locate messages by destination/sequence/location and manage pending state; it can be checkpointed and recovered based on the journal.

### 2.1. Example change sequence

```text
Time        Business Operation        Logical Record in KahaDB
t1          Producer sends M1         ADD M1 -> queue orders.persisted
t2          Producer sends M2         ADD M2 -> queue orders.persisted
t3          Consumer processes M1     REMOVE/ACK M1
t4          Broker checkpoint         Write index state and replay position
t5          Producer sends M3         ADD M3 -> queue orders.persisted
t6          Broker crash              No clean shutdown
```

After the next startup, the broker needs to restore the queue to an equivalent state:

```text
orders.persisted: M2, M3 still pending
M1 already ACKed => must not reappear merely because the index had not been flushed yet
```

The names `ADD`/`REMOVE` here only describe **logical** events; on disk, they are encoded into binary KahaDB commands/records along with metadata for transactions. Do not open journal files in a text editor and interpret lines as plain text logs.

### 2.2. What does the journal store?

Depending on the destination type and operation, the journal stores records related to:

- New messages that need to be persisted, including payload/required metadata.
- Acknowledgments or operations removing a message from pending state.
- JMS transactions: incomplete updates, commit/rollback, and state needed for recovery.
- Metadata needed to recover the index/durable subscriptions according to each version's structure.

**The journal is not an immutable backup file**: it is split into multiple log segments, and the broker can reclaim segments that are no longer referenced. After a message is ACKed, information about the message may remain in the physical file until a cleanup cycle; conversely, a segment may be retained because it holds an ACK record needed for recovery.

### 2.3. What does the index store?

The index helps the broker find pending messages without scanning **the entire journal on every receive**. You can picture it as:

```text
Index:
  destination = orders.persisted
     sequence=42 -> Journal Location(fileId=7, offset=...)
     sequence=43 -> Journal Location(fileId=8, offset=...)

Journal:
  db-7.log -> ... ADD M2 ...
  db-8.log -> ... ADD M3 ...
```

`Location` is a reference to a journal record, not the message body stored directly inside the B-tree. KahaDB manages multiple metadata structures, including destination/message information and transaction/durable subscription information; the diagram above only illustrates the principle for ease of learning.

**A critical distinction:** the index is the fast lookup engine and state checkpoint; the journal is the replayable history source. However, you must not conclude that "deleting the index is always safe": the journal may be missing segments that were already cleaned up, subscription metadata may depend on index structures, and safety depends on the store state and version.

## 3. Common files seen in a KahaDB directory

An example directory of a Classic broker:

```text
data/
└── kahadb/
    ├── lock
    ├── db.data
    ├── db.redo
    ├── db-1.log
    ├── db-2.log
    └── db-3.log
```

These are **typical names**, not a mandatory list of files that always appear identically. The number of logs, auxiliary file names, `indexDirectory`, and `dataDirectory` paths depend on the version/configuration.

| File/group | Role | Handling rule |
| --- | --- | --- |
| `db-*.log` | Journal segments containing store state-change records | **Do not delete manually** as they may still hold pending messages, ACKs, or transactions |
| `db.data` | On-disk PageFile/index metadata, serving B-tree/lookups | Do not delete while the broker is running; risk of incomplete state recovery if mishandled |
| `db.redo` | Recovery/redo file for PageFile/index update operations, maintaining metadata consistency on crash mid-write | Do not treat as a copy of the entire journal or an independent backup |
| `lock` | Access lock for the KahaDB store, preventing two uncoordinated brokers from writing to the same directory | Do not delete to force two processes to share a store |
| Additional files/archives | May appear due to preallocation/archiving or store features | Verify their role for the specific version before acting |

According to the official documentation, `indexDirectory` (supported since Classic 5.10) can place `db.data` and `db.redo` in a **different** location from the journal directory. Therefore, a backup that only captures the journal directory may miss the index; conversely, backing up only `db.data` is not enough to replay recent changes. You must capture the **entire store scope** using a consistent strategy.

### 3.1. Why does the index have a `db.redo` file?

When updating multiple index pages, a power loss/crash right in the middle of writing can leave metadata partially written. `db.redo` supports the PageFile recovery mechanism: storing information to verify/complete inconsistent index changes.

Do not confuse two types of replay:

- **Index/PageFile redo:** protects the internal consistency of metadata/index when an update is interrupted.
- **KahaDB journal replay:** reapplies business records to reconstruct store state from a known point to the end of the valid journal portion.

`db.redo` does not replace `db-*.log`, and vice versa. If the index is corrupted, it may need to be rebuilt from the journal; this is a conditional troubleshooting operation, **not a routine restart procedure**.

## 4. Write path of a PERSISTENT message

A simplified path:

```mermaid
sequenceDiagram
    participant P as JMS Producer
    participant B as Classic Broker
    participant J as KahaDB journal
    participant I as KahaDB index
    participant C as JMS Consumer

    P->>B: send(M1), PERSISTENT
    B->>J: append ADD M1
    J-->>B: complete according to sync policy
    B-->>P: send confirmation (per client/transport/tx)
    B->>I: update index / checkpoint on schedule
    B->>C: dispatch M1
    C->>B: ACK or session.commit()
    B->>J: append REMOVE/ACK M1
    B->>I: update pending state
```

The diagram does not depict the strict physical ordering of every dispatch/index operation: Classic has **concurrent store and dispatch** options. What matters for durability is:

1. The producer uses `DeliveryMode.PERSISTENT` and the broker has `persistent="true"` with an active persistence adapter.
2. If the producer session is transacted, `send()` is only part of the transaction; **`session.commit()`** is what confirms the send transaction has completed.
3. The **disk sync** policy determines the safety of records written to OS buffers that have not yet been flushed to storage.
4. Consumer ACK/commit after processing is a **state change** that must be persisted; if a crash occurs before the ACK is durable, the message may be redelivered.

### 4.1. `PERSISTENT` does not mean "safe against every failure"

Three failure domains must be kept separate:

| Failure | What does KahaDB handle? | Limitations |
| --- | --- | --- |
| Broker process killed/crashed, disk intact | Recovers state from index + valid journal | Only records durable according to the sync policy |
| Server loses power, storage intact after reboot | Replays records durably written | Page cache, controller cache, and fsync/device guarantees affect tail data |
| Disk failure/loss of entire server | Local KahaDB **does not automatically replicate to another node** | Requires separate backup/HA/replication or storage redundancy |

`DeliveryMode.NON_PERSISTENT` does not carry the same guarantee of surviving a restart. If a test happens to observe a non-persistent message remaining in RAM after a soft restart or a special case, do not infer that JMS requires storing it.

## 5. Checkpoint: how the index catches up with the journal

### 5.1. Why not durably update every B-tree page on every message?

If every ADD/ACK had to perform random writes across multiple index pages and `fsync` every page, I/O overhead would be high. KahaDB favors sequential journal writes and maintains/updates the index via internal transactions and checkpoints.

```text
Journal:  t0 ---- t1 ---- t2 ---- t3 ---- t4 ---- t5 ---- t6
                              ^
                    checkpoint / recovery position
Index:    metadata reflects checkpointed state
Crash:                                               X
Restart:            load index + replay from recovery position -> t6
```

**Checkpoint is not another name for journal fsync.**

- **Journal sync** protects newly written records against power loss/crash.
- **Index checkpoint** brings index/metadata state to a consistent milestone to reduce replay work.
- **Journal cleanup** determines which segments are no longer referenced and eligible for reclamation.

These operations have different schedules and effects. Do not infer that "`checkpointInterval = 5000` ms means the broker can lose at most 5 seconds of messages." The data loss window depends on the **journal sync strategy**, not simply the checkpoint interval.

### 5.2. Related options

Example defaults documented by KahaDB for many Classic versions:

| Property | Documented example/default | Impact to understand |
| --- | --- | --- |
| `checkpointInterval` | `5000` ms | Journal/index checkpoint cycle; reduces replay but adds I/O |
| `cleanupInterval` | `30000` ms | Cycle for checking journal segment cleanup eligibility |
| `journalMaxFileLength` | `32mb` | Target size of each journal log segment |
| `indexCacheSize` | `10000` pages | Number of cached index pages; consumes memory |
| `indexWriteBatchSize` | `1000` | Index update batch size |
| `indexDirectory` | Unset | By default, index resides in the same directory as the journal |
| `journalDiskSyncStrategy` | `always` from Classic 5.14+ | Trade-off between sync safety and throughput |
| `checksumJournalFiles` | `true` on modern versions | Enables checksums to detect corrupted journal records |

The values here are **reference examples from documentation**, not a mandate to copy verbatim for every workload/Classic version. Only tune after measuring disk speed, persistent send/ACK rates, startup recovery, store usage, and actual errors.

## 6. Restart: normal and post-crash recovery paths

### 6.1. Clean startup: load index and continue

When the broker is stopped properly and KahaDB is intact:

1. The broker starts, reads the persistence adapter configuration, and resolves the store path.
2. Acquires the lock/verifies store ownership; two independent brokers must not write to the same KahaDB directory simultaneously.
3. Opens the journal and PageFile/index, reading valid metadata/checkpoints.
4. Recovers changes not yet fully reflected in the index if needed (often minimal).
5. Restores queues, pending messages, transaction state, and durable subscriptions according to stored state.
6. The broker becomes ready to accept clients; consumers reconnect and receive messages still eligible for delivery.

A normal restart **does not necessarily scan the entire journal from the beginning**. Recovery is shortened thanks to the index and the most recent recorded position.

### 6.2. Startup after a crash: replay missing delta

Suppose before the crash:

```text
Index checkpoint indicates: M1 already ACKed; M2 still pending
Journal after checkpoint:   ADD M3, ACK M2, ADD M4
Broker crash
```

Recovery steps:

```mermaid
flowchart TD
    A[Start opening KahaDB] --> L[Check lock and journal]
    L --> I{Index/PageFile readable?}
    I -->|Yes| P[Restore metadata, determine recovery position]
    I -->|No| X[Detect corrupted index\nrecovery mechanism per config/version]
    X --> R{Journal complete and valid?}
    R -->|No| E[Stop/investigate, do not arbitrarily ignore errors]
    R -->|Yes| F[Rebuild index via recovery mechanism]
    P --> J[Replay necessary journal records]
    F --> J
    J --> T[Recover commit/rollback and related states]
    T --> Q[Restore pending messages\nM3, M4; M2 already ACKed]
    Q --> B[Broker ready to serve]
```

On the normal recovery path, the broker determines the replay starting point from metadata/index, sequentially reads the journal records that still need to be applied, and updates the lookup structures. When the index is corrupted, KahaDB code has logic that can **detect index load errors and rebuild from the journal**; this process can take a very long time and does not guarantee complete recovery if the journal is incomplete or corrupted. Do not modify/delete the index to "force" a startup as a routine operational step.

### 6.3. Rebuilding the index is not magic

An action like "delete `db.data` so KahaDB rebuilds it automatically" carries risks:

- Old journal segments may have already been cleaned up, so full history since destination/subscription creation no longer exists.
- Some durable subscription metadata, transactions, or checkpoint positions may not reconstruct as expected in older versions.
- The journal may be missing/unfsynced or corrupted; the index cannot recreate data that no longer exists.
- Deleting the index while the broker is running makes files inconsistent and can cause worse store corruption.
- A backup containing only a subset of files causes recovery to see mixed points in time.

**Safe runbook:** stop all processes using the store, **take a full copy of all data first**, preserve logs/version/configuration, check disk and journal integrity, then test on a clone in a lab environment. Only use special recovery options according to the documentation for the **exact Classic version** and with a rollback plan. Do not propose manual deletion commands as a first resort.

## 7. What are the limits of `journalDiskSyncStrategy`?

Since Classic 5.14, KahaDB provides `journalDiskSyncStrategy`. According to the documentation:

| Strategy | Mechanism | Pros | Risks |
| --- | --- | --- | --- |
| `always` | Requires disk sync on each journal write | Strongest protection for persistent records per storage contract | Frequent fsyncs can limit throughput |
| `periodic` | Syncs at `journalDiskSyncInterval` when new writes occur, and on journal rotation | Fewer synchronous I/O stalls | Window where messages were acknowledged as sent but data is not yet synced |
| `never` | Does not actively sync the journal | Can be faster | Higher risk of data loss on process/host crash |

**Do not claim RPO=0 just because of `always`.** Correctness also depends on whether storage performs a genuine flush, hardware durability, the send/transaction path, and failure domains such as complete disk death. `periodic` has a risk window tied to the interval and OS/drive behavior; do not treat it as an exact RPO figure applicable to every outage.

For financial workflows where every message must be preserved, setting `journalDiskSyncStrategy="always"` and measuring latency under realistic load is usually a sensible starting point. For regenerable analytics, `periodic` should only be considered if the business owner **accepts the message-loss risk**, with upstream replay/idempotency and a clear SLA.

**Legacy configuration warning:** `enableJournalDiskSyncs` has been deprecated since Classic 5.14; do not mix it with `journalDiskSyncStrategy` and assume which value wins. For pre-5.14 branches, use the attribute supported by that version.

## 8. Classic `activemq.xml` configuration for a lab broker

Example fragment to place inside `<broker>` for Classic 5.14+:

```xml
<!-- Place inside <broker xmlns="http://activemq.apache.org/schema/core"> -->
<persistenceAdapter>
    <kahaDB
        directory="data/kahadb-recovery-lab"
        journalMaxFileLength="32mb"
        checkpointInterval="5000"
        cleanupInterval="30000"
        journalDiskSyncStrategy="always"
        checksumJournalFiles="true"/>
</persistenceAdapter>
```

This is **not the entire `activemq.xml`**. A real-world broker also has transport connectors, destination policies, security, and `systemUsage`. The directory in the example is a **relative** path based on the startup environment; in production, configure an absolute path or a stably configured variable, ensuring write permissions and a durable volume.

At the same time, the broker must have persistence enabled, for example:

```xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="kahadb-lab"
        persistent="true"
        ...>
    <!-- persistenceAdapter above -->
</broker>
```

The `...` is a **structural illustration**, not valid XML to copy and run directly. If using a Classic distribution file, replace the `persistenceAdapter` block properly and keep the rest of the broker configuration intact.

### 8.1. Properties that should not be enabled as a "quick fix"

- `ignoreMissingJournalfiles="true"`: may allow skipping missing journal files, but loses corruption-detection guarantees and risks losing messages; **do not** use it just to get the broker running at all costs.
- `checkForCorruptJournalFiles="true"`: improves detection of corrupted journal segments at startup, but **does not** guarantee automatic repair of all corruption.
- `archiveCorruptedIndex="true"`: retains the corrupted index during recovery, useful for diagnostics; not a backup policy.
- `forceRecoverIndex` (if supported on your version): only consider under a runbook with a data backup and clear understanding of the mechanism.
- `enableIndexWriteAsync="true"`: changes the index update path, requires benchmarking and crash testing; do not assume "more async is always better" for persistent workloads.

A configuration change that lets the broker start by **ignoring missing data** should not be reported as "successfully recovered."

## 9. Journal cleanup: why do log files keep growing even when everything is ACKed?

KahaDB divides the journal into segments. Only a segment with **no remaining required references** can be reclaimed (on the cleanup cycle). Common reasons old logs are retained:

1. A segment still contains a pending message belonging to a queue or a durable topic subscription.
2. A segment contains an ACK linked to an ADD in another segment that is still in use; deleting the ACK too early could cause replay to resurrect an already-ACKed message.
3. There is an incomplete/prepared transaction whose record is needed for recovery.
4. The segment is currently being written to or is at a position not yet safe for cleanup.

Example:

```text
db-1.log: ADD M1, ADD M2
db-2.log: ACK M1, ADD M3
db-3.log: ACK M2, ACK M3

At the point M1 is ACKed:
  db-1.log still has ADD M2
  db-2.log has ADD M3 and ACK M1
  => cannot delete just because "M1 is done"
```

Even when queue depth drops to 0, the journal may remain large for a while due to checkpoint/cleanup cycles, ACK references, other durable subscriptions, and transactions. Classic provides **ack compaction** (depending on version) to consolidate ACK information and free old segments.

### 9.1. Two common misconceptions

**Misconception 1: `cleanupInterval=30000` means every file older than 30 seconds is deleted.** False. This is the *eligibility check* interval, not a message or journal retention time.

**Misconception 2: Disk is nearly full, so just delete the oldest `db-1.log`.** False and dangerous: old logs may hold ADDs/ACKs/transactions needed for recovery. Check pending destinations, inactive durable subscribers, DLQs, scheduled messages, and transactions, then adjust capacity/retention via supported APIs and procedures.

### 9.2. Diagnosing segments that are not reclaimed

- Inspect queue depths, durable subscriptions, pending transactions, and ownerless destinations.
- Monitor `storeUsage`, free disk, I/O latency, and journal growth rate.
- Check broker logs related to `org.apache.activemq.store.kahadb.MessageDatabase` and checkpoint/cleanup/recovery warnings; only enable TRACE with a strict time limit in a lab or under an operational plan because logs can become huge.
- Distinguish **preallocated files** from actual bytes written and actual allocated disk; do not conclude a memory leak solely from displayed file sizes.
- Review `enableAckCompaction`, `compactAcksAfterNoGC`, and archiving strategies per version when many ACKs pin old segments.

## 10. Java/JMS hands-on: persistent messages survive a restart

Objective: using **the same broker and the same KahaDB directory**, demonstrate:

1. Producer sends **three PERSISTENT messages** in a JMS transaction and commits.
2. Stop and start the broker **without deleting the store**.
3. A browser or consumer after restart sees the three messages.
4. Consumer commits ACKs for the three messages, restarts again, and confirms no pending messages remain.
5. Avoid confusion with old messages by using a dedicated lab queue name per run.

### 10.1. Java 17 Maven dependency

Example for **ActiveMQ Classic 5.18.x** with `javax.jms`:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.activemq</groupId>
        <artifactId>activemq-client</artifactId>
        <version>5.18.3</version>
    </dependency>
</dependencies>
```

This API version is **illustrative**, not a recommendation to keep an old version in production. If using Classic 6.x, choose `jakarta.jms` and the client artifact for that branch. Storage exercises do not use the Artemis JMS client: **Artemis does not use KahaDB as its default store**.

### 10.2. A single program supporting multiple runs

```java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.QueueBrowser;
import javax.jms.Session;
import javax.jms.TextMessage;

import org.apache.activemq.ActiveMQConnectionFactory;

import java.util.Enumeration;
import java.util.HashSet;
import java.util.Set;

public final class KahaDbRestartProbe {
    private static void require(boolean condition, String problem) {
        if (!condition) throw new IllegalStateException(problem);
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 2 || args.length > 3) {
            throw new IllegalArgumentException(
                "Usage: <seed|browse|drain|empty> <queueName> [brokerURL]");
        }

        String mode = args[0];
        String queueName = args[1];
        String brokerUrl = args.length == 3
                ? args[2] : "tcp://localhost:61616";

        // A dedicated queue for a test run. For example:
        // lab.kahadb.restart.run42
        require(queueName.startsWith("lab.kahadb.restart."),
                "Do not test on a business queue");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        try (Connection connection = factory.createConnection()) {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            Queue queue = session.createQueue(queueName);

            switch (mode) {
                case "seed": {
                    MessageProducer producer =
                            session.createProducer(queue);
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    for (int i = 1; i <= 3; i++) {
                        TextMessage message =
                                session.createTextMessage("payload-" + i);
                        message.setStringProperty(
                                "eventId", queueName + ":" + i);
                        producer.send(message);
                    }

                    // send() in a transacted session is not enough:
                    // only after commit are the 3 messages considered sent.
                    session.commit();
                    producer.close();
                    System.out.println("SEED COMMITTED 3 messages");
                    break;
                }

                case "browse":
                case "empty": {
                    // Browser only inspects; does not consume/ACK.
                    connection.start();
                    QueueBrowser browser = session.createBrowser(queue);
                    Set<String> ids = new HashSet<>();
                    try {
                        Enumeration<?> e = browser.getEnumeration();
                        while (e.hasMoreElements()) {
                            Message message = (Message) e.nextElement();
                            String id = message.getStringProperty("eventId");
                            require(id != null && ids.add(id),
                                    "Missing/duplicate eventId: " + id);
                            System.out.println("BROWSE " + id);
                        }
                    } finally {
                        browser.close();
                    }

                    int expected = "empty".equals(mode) ? 0 : 3;
                    require(ids.size() == expected,
                            "Expected " + expected +
                            " pending messages, got " + ids.size());
                    System.out.println(
                            mode.toUpperCase() + " PASS: " + ids.size());
                    break;
                }

                case "drain": {
                    MessageConsumer consumer =
                            session.createConsumer(queue);
                    connection.start();

                    Set<String> ids = new HashSet<>();
                    for (int i = 1; i <= 3; i++) {
                        Message message = consumer.receive(5_000);
                        require(message instanceof TextMessage,
                                "Message missing or wrong JMS type");

                        String id = message.getStringProperty("eventId");
                        String body = ((TextMessage) message).getText();
                        require(id != null && ids.add(id),
                                "Missing/duplicate eventId: " + id);
                        require(body.startsWith("payload-"),
                                "Unexpected body: " + body);
                        System.out.println("RECEIVED " + id);
                    }

                    require(ids.size() == 3, "Unexpected message count");
                    session.commit();   // ACK all three received messages.
                    consumer.close();
                    System.out.println("DRAIN COMMITTED 3 ACKs");
                    break;
                }

                default:
                    throw new IllegalArgumentException(
                            "Unknown mode: " + mode);
            }
        }
    }
}
```

**Key points in the code:**

- `DeliveryMode.PERSISTENT` on the producer and `session.commit()` after seeding are two separate conditions.
- The queue must have a fresh name per test, such as `lab.kahadb.restart.run42`; calling `createQueue` does not by itself prove the broker is using KahaDB — inspect the `persistenceAdapter` configuration.
- `browse` only observes the queue after restart, **without ACKing**.
- `drain` uses a transaction to ACK after receiving and verifying all three messages.
- Because the lab has no other producers/consumers on this queue, enumeration can be used to check the observed message count; in production systems, `QueueBrowser` does not guarantee a complete snapshot.

### 10.3. Operational scenario

Run a lab Classic broker with the KahaDB configuration from section 8. Compile the program above with the appropriate dependency, then run `main` with arguments in order:

| Step | Mode + queueName | Observation |
| --- | --- | --- |
| 1. Broker running | `seed lab.kahadb.restart.run42` | `SEED COMMITTED 3 messages` |
| 2. **Cleanly stop broker** | Use the standard stop procedure for your Classic version | Keep the `data/kahadb-recovery-lab` directory intact |
| 3. **Start broker again** | Same config file, broker name, and KahaDB directory | Log shows opening persistence adapter, possibly with replay |
| 4. When broker is online | `browse lab.kahadb.restart.run42` | `BROWSE PASS: 3` |
| 5. Process messages | `drain lab.kahadb.restart.run42` | `DRAIN COMMITTED 3 ACKs` |
| 6. Second stop/start cycle | Still keep the store intact | Do not create a new test queue |
| 7. Final check | `empty lab.kahadb.restart.run42` | `EMPTY PASS: 0` |

Pass the broker URL as the third argument if not using `localhost:61616`. For brokers with authentication enabled, modify connection creation to obtain username/password from a secure source before running; do not test with production credentials.

**Comparison path:** After the first restart, three pending messages prove that persistent records and queue state recovered. After committing ACKs and the second restart, an empty queue proves that ACK state was also persisted. **No KahaDB files need to be deleted or edited** to prove this.

### 10.4. Crash testing is a separate test

Only in a lab with an isolated copy/queue:

1. Seed a new run ID and confirm producer commit succeeds.
2. Terminate the **broker process ungracefully** (using your test environment's admin tooling), without corrupting the filesystem.
3. Restart the broker with the **same store**.
4. Observe `Recovering from the journal`/`Recovery replayed ... operations` logs if present.
5. Browse/consume by ID; record pending count, broker startup duration, and latency until consumers reconnect.

Do not apply abrupt termination to production, and **do not directly kill processes or detach disks** in a shared environment. If testing power/storage loss, simulate on an isolated machine/volume with backups.

**Limitation explanation:** A few boundary messages may have been sent by the producer without receiving the **transaction commit response** when the broker crashed. After reconnecting, the producer cannot know the exact commit outcome from a network timeout alone; therefore, event IDs and idempotency/reconciliation are required rather than assuming "exception = definitely not written."

## 11. Reading startup logs to understand what KahaDB is recovering

Sequences that may appear on Classic (timings/record counts vary by version):

```text
Using Persistence Adapter: KahaDBPersistenceAdapter[...]
KahaDB is version ...
Opening MessageDatabase
Recovering from the journal @...
Recovery replayed ... operations from the journal in ... seconds
... broker started ...
```

**Do not assume every line will appear in every version.** Zero or very small replay volume after a clean shutdown is normal.

### 11.1. Signals to distinguish

| Signal | Valid inference | Do not infer |
| --- | --- | --- |
| `Using Persistence Adapter: KahaDB...` | Broker uses KahaDB at the displayed path | Every message sent is persistent |
| `Recovering from the journal @...` | There is a position requiring scan/replay | "The broker is losing data" |
| `Recovery replayed N operations...` | N records were replayed this time | The queue currently has N pending messages |
| `Index corrupted. Recovering...` | Index load failed, entering special recovery path | Rebuild is guaranteed to preserve 100% of metadata |
| `Missing journal file` / checksum/corruption | Store has an integrity issue needing investigation | Enabling `ignoreMissing` is a safe solution |
| Abnormally slow startup | Possible long replay, slow disk I/O, or abnormal index | Simply adding RAM will fix it |

Do not judge success solely because the TCP port is open. Confirm **queue message counts, durable subscriptions, transaction recovery, consume/ACK capability, and warning logs**.

### 11.2. Why can a restart be slow?

- The journal after the checkpoint has many operations to replay.
- The index is corrupted or metadata is missing, leading to rebuilding from most/all remaining journal files.
- Disk IOPS or throughput is saturated; network volumes have high fsync latency.
- Store has many destinations and subscriptions, prepared transactions, or complex ACK references.
- Large journal files, preallocation, fragmentation, and checksum verification across many files.

How to measure: record total duration `process start -> persistence recovered -> transport accepting -> consumer ready`, number of replayed records, log volume, disk read throughput, and errors. Do not claim recovery improved by measuring only container startup time without verifying all messages are intact.

## 12. Backup, HA, and recovery boundaries

### 12.1. Backing up KahaDB is not copying arbitrary files while the broker writes

If you copy `db.data` at time A, `db.redo` at B, and the journal at C while the broker is writing, the parts may not represent a consistent state.

ActiveMQ documentation recommends **freezing the filesystem** containing the database to take a consistent snapshot (if snapshotting while the broker is running). A more controllable approach in a lab is to stop the broker cleanly, back up the **entire store**, and test restoring onto a **separate lab broker**.

Recommended operational procedure:

1. Identify the exact KahaDB directory, `indexDirectory` (if separate), broker version, and configuration.
2. Ensure a consistent backup: stop the broker cleanly or use an atomic filesystem snapshot with appropriate support/freeze.
3. Back up **all** journal, index, redo, and related metadata files.
4. Verify checksums, record version/configuration metadata, and perform periodic **restore tests**.
5. Start **only one broker** on a cloned store; never let two processes write to the live store simultaneously.
6. After restore, verify pending messages, ACK state, durable subscriptions, and sample business IDs — not just file counts.

**Do not present a standalone KahaDB snapshot as an automatic HA promise.** Backups restore to a snapshot point with corresponding RPO/RTO; ActiveMQ Classic HA/master-slave/storage topology is a separate problem.

### 12.2. When a KahaDB disk actually fails

If the journal is missing records or data files are corrupted, there is no guarantee an index rebuild will rescue every message. Assess:

- Is there a recent consistent backup/snapshot?
- Which segments are missing; where do checksums report errors?
- Were any producer messages confirmed as successful that are now missing?
- Are durable subscriptions and transaction states intact?
- Can data be recovered from upstream event logs/outbox/replay by event ID?

**Data rescue must preserve evidence**: do not delete journals or repeatedly run with error-ignoring settings on the original store. Run recovery tests on a clone and document the verified data volume.

## 13. Tuning for the right goal: throughput, disk space, or recovery time?

| Goal | Metrics to measure | Options to consider | Trade-offs |
| --- | --- | --- | --- |
| Safe persistent sends | p95/p99 send + commit latency, fsync, message loss in fault tests | `journalDiskSyncStrategy=always` | More disk syncs |
| Lower journal write latency | Disk IOPS, batching, log rotation, fsync | `journalMaxFileLength`, preallocation, faster storage | Faster writes do not automatically mean safer writes |
| Shorter restart time | Recovery replayed operations, index health, read I/O, startup time | Checkpoint interval and index health | Too-frequent checkpoints add write load |
| Control disk filling | Journal size, storeUsage, queue/DLQ/durable pending | Cleanup, ack compaction, resolve root cause of pending | Never delete old logs manually |
| Scale destination count | Queue count, index memory, GC, startup time | `indexCacheSize`, `indexWriteBatchSize`, destination organization | More cache consumes heap |
| Isolate hot destinations | StoreUsage and journal retention per group | `mKahaDB` if needed, multiple stores by destination | Complex config, cross-journal transactions have overhead |

**You do not need `mKahaDB` right away** just to understand journal/index. A single KahaDB store is enough to demonstrate the concepts. `mKahaDB` can split destinations across multiple persistence adapters to reduce the impact of one queue pinning logs, but it does not change replay principles and makes multi-journal transactions more complex.

## 14. Misconceptions to correct

**"KahaDB is the Artemis journal."** False. KahaDB is the persistence adapter for ActiveMQ **Classic**; Artemis has its own journal/paging/bindings system. Do not copy Classic filenames `db.data`/`db.redo` or `journalDiskSyncStrategy` to an Artemis broker.

**"With a 5-second checkpoint, the broker can lose at most 5 seconds of data."** False. Checkpointing synchronizes the index/recovery position; the record loss window depends on the journal sync strategy and storage correctness.

**"Once a message is ACKed, the journal containing it is deleted immediately."** False. A journal segment may still contain other messages, ACKs, and needed transactions; cleanup operates by reference eligibility, not per immediate ACK.

**"`db.redo` is a full copy of message bodies."** False. It serves index/PageFile recovery, not as a replacement for the journal.

**"If you have the journal, just delete `db.data` when an error occurs."** False. While the index can be rebuilt under suitable conditions, cleaned-up journals, durable subscriptions, and corrupted data pose severe risks. Never operate on the original store without backing up and following a runbook.

**"Successful broker restart means no messages were lost."** False. You must reconcile producer-committed `eventId` sets, recovered messages, ACKed data, and messages in transactions/DLQs.

**"`PERSISTENT` protects against losing the entire disk."** False. A local store does not automatically replicate to another node.

## 15. Hands-on acceptance checklist

- [ ] Broker is **ActiveMQ Classic** and uses `KahaDBPersistenceAdapter` at the expected path.
- [ ] Classic version, `persistent=true`, and `journalDiskSyncStrategy` configuration are recorded.
- [ ] Producer sends `DeliveryMode.PERSISTENT` and the session transaction `commit()` succeeds.
- [ ] Lab queue has a dedicated name with no other consumers draining messages.
- [ ] After a clean restart, `browse` shows the expected un-ACKed messages.
- [ ] After `drain` and ACK commit, a second restart leaves no pending messages.
- [ ] Did not delete/modify `db-*.log`, `db.data`, `db.redo`, or `lock` during the test.
- [ ] Observed recovery logs and recorded startup time, without inferring message count from replayed record count.
- [ ] Understood how checkpointing differs from journal fsync and cleanup.
- [ ] Understood journal files are not reclaimed while pending messages, ACK references, or transactions remain.
- [ ] Know how to perform consistent backups and test restores on a clone.
- [ ] Only run ungraceful crash tests in a **lab environment** with regenerable data.

## 16. Self-check questions

1. Why does ActiveMQ Classic need both a journal and an index instead of scanning the journal for every `receive()`?
2. How does the role of `db.data` differ from `db.redo` and `db-*.log`?
3. If a message was committed by the producer and not yet ACKed by a consumer, what state must it be in after a clean broker restart?
4. When crashing after a checkpoint, by what step does the broker recover state instead of necessarily scanning the entire journal from the beginning?
5. Does `checkpointInterval` determine the data-loss window the way `journalDiskSyncStrategy` does?
6. Why can old journal segments remain when queue depth has dropped to 0?
7. When `db.data` is corrupted, should you delete it immediately and start the broker on a production store?
8. If a portion of the journal is lost while the index remains, can you guarantee zero message loss recovery?
9. What must be approved before using `periodic` sync for a payment flow?
10. Does KahaDB replace backups, replication, or HA when both the server and disk fail?

**Hints:** (1) sequential journal writes, fast index lookups; (2) index/PageFile, redo metadata, journal records; (3) still pending if the record is durable; (4) replay from the recovery position and handle transactions; (5) no; (6) remaining references/ACKs/transactions or cleanup cycle; (7) no, back up clone/runbook; (8) no; (9) message loss risk/RPO and upstream replay; (10) no.

## 17. Official references

- [ActiveMQ Classic — KahaDB](https://activemq.apache.org/components/classic/documentation/kahadb): configuration, journal sync, `indexDirectory`, `checkpointInterval`, and `cleanupInterval`.
- [ActiveMQ Classic — How do I back-up KahaDB](https://activemq.apache.org/components/classic/documentation/how-do-i-back-up-kahadb): filesystem snapshot/freeze and recovering the index from a consistent state.
- [ActiveMQ Classic — Why do KahaDB log files remain after cleanup](https://activemq.apache.org/components/classic/documentation/why-do-kahadb-log-files-remain-after-cleanup): pending message references, ACKs, and transactions pinning segments.
- [ActiveMQ Classic — Persistence](https://activemq.apache.org/components/classic/documentation/persistence): distinguishing persistence adapter generations and KahaDB characteristics.
- [ActiveMQ Classic — KahaDBPersistenceAdapter Javadoc](https://activemq.apache.org/components/classic/documentation/maven/apidocs/org/apache/activemq/store/kahadb/KahaDBPersistenceAdapter.html): available configuration APIs and `forceRecoverIndex`.
- [Apache ActiveMQ — KahaDB MessageDatabase source](https://github.com/apache/activemq/blob/main/activemq-kahadb-store/src/main/java/org/apache/activemq/store/kahadb/MessageDatabase.java): `open()`, `loadPageFile()`, `recover()`, journal replay, and index recovery paths for deep version-specific lookup.

> **Conclusion:** The **journal** records replayable change history; the **index/PageFile** provides fast lookup and holds message state; **checkpointing** shortens replay; **cleanup** only reclaims unreferenced journal segments. When the broker restarts, KahaDB combines the index/redo and journal to restore un-ACKed messages along with transaction state. Actual reliability still depends on `PERSISTENT`, `commit()`, **disk sync**, store integrity, and a separate backup/HA strategy.
