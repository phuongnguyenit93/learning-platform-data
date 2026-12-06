# Disk Sync Policies and the Latency vs. Durability Trade-off

> **Chapter:** Classic Storage  
> **Scope:** Apache ActiveMQ **Classic** with the **KahaDB** persistence adapter, focusing on journal disk sync policies, costs on the send/commit path, and message loss exposure when failures occur. Configuration examples target Classic's `activemq.xml` and **do not apply directly to Artemis's `broker.xml`**.

A producer sends `PaymentRequested` in `PERSISTENT` mode. The broker writes data to the journal and returns a success result. Immediately afterward, the server loses power, and after restart some messages are missing from the queue. Does that mean JMS `PERSISTENT` "didn't work"?

To answer this, we must distinguish **writing to process/OS buffers**, **requesting the OS to sync to the storage device**, and **data actually being durable against the failure type under consideration**. In KahaDB, the `journalDiskSyncStrategy` policy is one of the most important knobs controlling the trade-off between **write latency** and **post-failure recoverability**.

This lesson does not cover JMS broadly or the full storage architecture; the goal is to know **which exact policy is active, where the data-loss window lies, how to measure it, and when durability must not be traded for speed**.

## 1. Path of a persistent message

```mermaid
sequenceDiagram
    participant P as Java/JMS producer
    participant B as ActiveMQ Classic
    participant J as KahaDB journal
    participant OS as OS page cache
    participant D as Storage device
    P->>B: send(PERSISTENT) / transaction commit
    B->>J: Append journal record
    J->>OS: Write bytes
    Note over OS: Data is in buffers<br/>not necessarily on stable storage
    opt Strategy requires disk sync
        J->>OS: fsync / force
        OS->>D: Flush per OS / device semantics
        D-->>OS: Completion
        OS-->>J: Sync completed
    end
    B-->>P: Send/commit completion per actual processing path
```

**Do not read the diagram as a promise that every Classic version uses the exact same internal ordering.** Whether the producer receives a response before or after a sync command depends on KahaDB policy, sync/async send settings, transactions, and version. The diagram shows **the boundaries that need inspection**, not a fixed call trace.

| Milestone | Reality | What cannot yet be concluded |
|---|---|---|
| Producer JVM calls `send()` | Application requests sending the message. | That the broker definitely received or durably stored it. |
| Broker appends journal | KahaDB writes the record to the journal write path; may pass through buffers/caches. | That the device durably persisted the full record against power loss. |
| OS receives write call | Bytes may reside in the page cache. | That data cannot be lost on OS crash/power loss. |
| Disk sync completes | Broker requested flush/sync per OS/storage semantics. | That storage or hypervisor is honest, RAID lacks volatile cache, or the cluster has replicas. |
| Producer receives success | The send/commit call completed per **the active client + broker mechanism**. | That consumer business logic ran, no duplicates exist, or nothing can be lost under any failure. |

A fast `write()` call often reflects only **writing into cache**. The cost of `fsync()/force()` can be significantly higher because it must wait for underlying layers to confirm the flush; when a device or virtualization layer retains an unsafe buffer, even a sync completion notice must be interpreted within appropriate hardware assumptions.

### 1.1. Journal, index, and checkpoint have different roles

KahaDB writes significant state changes to an **append-style journal** and maintains index/recovery structures. When the broker restarts, it uses stored state together with the journal to recover appropriate records and message references.

- **Journal disk sync:** determines when to request syncing **journal data** to stable storage; the main topic of this lesson.
- **Index/checkpoint:** manages index state, snapshots/checkpoints, and housekeeping; can affect performance and recovery time, but **must not be treated as the same switch as journal disk sync**.
- **Journal cleanup/compaction:** reclaims journal files no longer needed per broker state; not an option guaranteeing messages always survive crashes.

Seeing files in the `kahadb` directory after a restart is **not sufficient** to prove every message reported as sent by the broker has a valid recoverable record.

## 2. Three `journalDiskSyncStrategy` options in KahaDB

ActiveMQ Classic versions supporting the KahaDB `journalDiskSyncStrategy` attribute commonly accept **`always`**, **`periodic`**, and **`never`**. The default and exact support level must be checked against your **actual Classic version**; do not extrapolate from another version's docs for production decisions.

| Strategy | Meaning for journal write path | Strengths | Trade-offs / risks |
|---|---|---|---|
| **`always`** | KahaDB requests a journal disk sync on write paths requiring sync per strategy mechanics, rather than waiting for a background sync schedule. | Stronger protection for persistent journal records completed along synchronous write paths, provided storage honors syncs. | Incurs disk sync cost, increasing latency especially on small writes, slow fsyncs, and busy devices. |
| **`periodic`** | Journal is synced on a cycle configured by `journalDiskSyncInterval`, rather than forcing sync on every write path like `always`. | Fewer sync waits on the hot path, which can increase throughput and lower latency. | Records successfully handled by the broker that **have not reached the next sync** risk loss on OS/storage crash. |
| **`never`** | KahaDB does not actively request journal disk syncs under this strategy. | Minimizes KahaDB-initiated sync overhead. | Cannot rely on timely journal flushes before power loss/kernel crash; durability depends on other OS/storage flushing. |

### 2.1. `always`: prioritizing durability on the write path

For a synchronously sent persistent message, KahaDB is typically used to **append the journal and perform disk sync per the strategy before completing the write step requiring confirmation**. Choosing `always` serves as a **baseline for workloads that cannot accept losing messages acknowledged as received**, though guarantees still depend on:

1. The broker actually using KahaDB with persistence enabled.
2. The client not enabling an **async send** mode causing producer `send()` to return before knowing the broker accepted the message.
3. Storage/OS/hypervisor honoring flush semantics rather than acknowledging early from unprotected volatile cache.
4. Data not being removed by expiry, purge, DLQ, valid acknowledgment, or replaced by another policy.
5. The failure mode falling within persistence assumptions; journal sync **does not automatically create HA/replication**.

**Do not turn `always` into an "exactly-once" claim.** If the producer loses a response or the consumer dies after a side effect before ACKing, messages can still be re-sent or redelivered. `always` protects part of storage state; it does not coordinate transactions with external databases or payment systems.

### 2.2. `periodic`: better latency, explicit risk window

Configuration example:

```xml
<kahaDB directory="/var/lib/activemq-lab/kahadb"
        journalDiskSyncStrategy="periodic"
        journalDiskSyncInterval="1000"/>
```

`journalDiskSyncInterval` is measured in **milliseconds**; `1000` is one second. The risk window cannot simply be interpreted as "guaranteed to lose at most one exact second of messages": write timing, sync thread scheduling, I/O backlogs, JVM pauses, OS state, and device behavior all affect how many records can be lost.

**Notable case:** Producer A observes `send()` complete at time T0 with the broker in periodic mode. The OS crashes at T0+200ms before the relevant journal sync. The message just reported as successful **may not be recovered**. If the system promised "every successful send survives any power failure," `periodic` may **fail to meet** that contract.

Lowering the interval from 1000ms to 100ms can narrow the unsynced window, but typically increases flush frequency, I/O contention, and tail latency; there is no basis to conclude it is "as safe as always."

### 2.3. `never`: not "durable writes, just faster"

`never` does not mean writing purely to RAM; the journal may still be written through the operating system, and the OS may proactively flush caches under its own policies. Therefore, **seeing messages still present after a clean restart** can happen with `never`. It **does not prove** data will survive a kernel panic, power loss, or infrastructure outage.

Consider `never` only in **isolated benchmarks or loss-tolerant workloads** with a clearly defined acceptable loss scope; do not use it for payment instructions, orders, or mandatory audits simply because a throughput metric rises.

### 2.4. Legacy setting `enableJournalDiskSyncs`

Some older Classic versions/guides used the boolean attribute `enableJournalDiskSyncs`. In versions supporting `journalDiskSyncStrategy`, this boolean attribute has been **superseded/deprecated** in KahaDB configuration; check your version and **do not mix both styles assuming an invariant precedence order**.

The choice in this practical guide is to use explicit **`journalDiskSyncStrategy`**. When upgrading from an old XML file, verify startup logs and effective runtime settings; do not merely add a new attribute and assume old guarantees remain intact.

## 3. Latency, throughput, and durability trade-offs

A producer can send more messages/second when skipping disk sync waits, but those numbers **cannot be compared fairly** when the durability contracts of the two configurations differ.

```mermaid
flowchart TD
    W["Write persistent message"] --> S{"KahaDB sync strategy"}
    S -->|"always"| A["Sync journal on write paths requiring sync"]
    S -->|"periodic"| P["Append to journal, sync on schedule"]
    S -->|"never"| N["Do not force journal sync from KahaDB"]
    A --> L["Hot-path fsync/force cost<br/>typically higher latency, stronger protection"]
    P --> M["Fewer hot-path syncs<br/>window of unflushed records"]
    N --> R["Lowest sync overhead<br/>no active flush guarantee"]
```

| Metric | Proper measurement method | Pitfall to avoid |
|---|---|---|
| **Send latency p50/p95/p99** | Measure `nanoTime` around `send()` calls with identical delivery mode and send path. | Comparing synchronous `send()` under `always` against async send under `periodic`; semantics are mismatched. |
| **Commit latency** | With a transacted `Session`, measure `session.commit()` separately. | Attributing per-`producer.send()` time inside a transaction as durable commit time. |
| **Throughput** | Messages reported completed by the provider per second under steady load. | Counting `send()` invocations before connection loss or uncommitted transactions. |
| **CPU/I/O/iowait** | Track flush latency, journal disk utilization, and filesystem throughput. | Concluding from CPU alone; bottlenecks may lie in the block device or fsync queue. |
| **Recovery/result audit** | Reconcile messages acknowledged to producers against messages recovered after an isolated failure test. | Using a single clean shutdown as proof of power-loss resilience. |

Several factors cause variance across runs:

- **Hardware:** NVMe SSD, SATA, SAN, RAID controllers, and cloud block devices have different flush latencies; sequential write throughput does not directly represent fsync latency.
- **Frequency and message size:** 1,000 messages of 1KB differ from one 1MB message; batching changes round-trip counts and commit frequency.
- **JVM/OS:** GC pauses, scheduler, filesystem, mount options, and page-cache pressure impact p99.
- **Broker traffic:** Consumer ACKs, transactions, queue indexes, and message paging contend for the same persistence adapter/device.
- **Warm-up state:** Cold start/recovery differs from steady state; writing a few messages into cache does not measure behavior when disk is nearly full.

A **valid comparison** holds constant the Classic version, KahaDB, producer mode, message size/count, storage device, producer/consumer counts, queue, QoS, transaction style, heap, and CPU quota; change only the strategy/interval per run.

## 4. Guarantee scope from producer to consumer

### 4.1. Synchronous vs. asynchronous send is an independent axis

The Classic JMS client has extended options such as `useAsyncSend` and `alwaysSyncSend`. If you want to measure how long a `send()` takes to complete **after receiving an appropriate broker response**, configure synchronous sending and verify behavior for your specific version/client. Example:

```java
ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
factory.setUseAsyncSend(false);
factory.setAlwaysSyncSend(true);
```

These two setters are **ActiveMQ Classic extensions**, not standard methods on `javax.jms.ConnectionFactory`, and they **do not force KahaDB to fsync**: flush policy remains on the broker. If async send is enabled, a very fast `send()` call **is not a measurement of broker durable storage time**.

### 4.2. `PERSISTENT` differs from journal sync

`DeliveryMode.PERSISTENT` is a requirement placed on the JMS provider for message retention. `journalDiskSyncStrategy` is how **KahaDB performs journal syncing** under a chosen strategy. They act at two different layers:

| Layer | Control | Example |
|---|---|---|
| **Producer** | `DeliveryMode.PERSISTENT` / `NON_PERSISTENT`. | `producer.setDeliveryMode(DeliveryMode.PERSISTENT)`. |
| **Broker persistence adapter** | KahaDB, JDBC, or other option. | `<persistenceAdapter><kahaDB .../></persistenceAdapter>`. |
| **Journal sync** | `always`/`periodic`/`never` for KahaDB. | `journalDiskSyncStrategy="always"`. |
| **OS/storage** | Cache, flush, durable write, controller/battery, filesystem. | `fsync`, RAID protected write cache, block device semantics. |
| **Consumer** | ACK/transaction and business logic. | `session.commit()` after processing; idempotency protection. |

A `NON_PERSISTENT` message does not become persistent simply because KahaDB is set to `always`. Conversely, sending `PERSISTENT` **does not bypass** the risk introduced by `periodic`/`never` under crash conditions.

### 4.3. JMS transactions and response timing

In a transacted producer `Session`:

```java
Session session = connection.createSession(
    true, Session.SESSION_TRANSACTED);
MessageProducer producer = session.createProducer(
    session.createQueue("orders.work"));
producer.setDeliveryMode(DeliveryMode.PERSISTENT);

for (int i = 0; i < 50; i++) {
    producer.send(session.createTextMessage("order-" + i));
}
session.commit();  // This is the completion boundary of the JMS send transaction.
```

The `send()` calls inside a transaction **are not yet a committed transaction**. If the process or broker fails before `commit()`, do not treat the 50 messages as completely accepted. Conversely, when `commit()` throws `JMSException` due to a lost response, treat the outcome as **potentially uncertain**: the broker may have committed and only the response was lost.

**Batching** can reduce per-message overhead by grouping multiple operations into one transaction/round-trip, but it also widens the blast radius of a single commit and increases potential duplicate handling after failures. Measure both `commit()` latency and batch size, not just messages/second.

## 5. Configuring KahaDB in `activemq.xml`

In a standalone ActiveMQ Classic installation, broker configuration is typically loaded from `<instance>/conf/activemq.xml` or a path specified by the launcher. Before editing, verify **which runtime file is actually loaded**; on systems where `ACTIVEMQ_BASE` differs from `ACTIVEMQ_HOME`, editing the file in the installation directory may have no effect on the running broker.

Locate the existing `<persistenceAdapter>` inside the `<broker>` element. In the lab, choose **one** KahaDB configuration; do not add two persistence adapters or two `<kahaDB>` elements operating on the same store.

### 5.1. Option A — prioritizing durability

This is the starting point for order-processing, payment, or high-durability event pipelines:

```xml
<!-- Fragment inside <broker> of activemq.xml (Classic). -->
<persistenceAdapter>
    <kahaDB directory="/var/lib/activemq-lab/kahadb"
            journalDiskSyncStrategy="always"/>
</persistenceAdapter>
```

Replace `/var/lib/activemq-lab/kahadb` with a writable data directory of your **lab instance**. On Windows, use a path valid for the active launcher/Java runtime. The path must reside on a suitable volume with sufficient space and must not be shared uncontrolled with another broker.

**Do not assume effect from the XML file alone:** check startup logs, persistence adapter, data directory, and KahaDB parameters of the exact process before running benchmarks.

### 5.2. Option B — periodic syncing

Use only when an explicit decision has been made regarding the **risk of losing unsynced records**:

```xml
<persistenceAdapter>
    <kahaDB directory="/var/lib/activemq-lab/kahadb"
            journalDiskSyncStrategy="periodic"
            journalDiskSyncInterval="500"/>
</persistenceAdapter>
```

For example, `500` means a **500ms** target interval. This is a flush schedule parameter, **not** an SLA guaranteeing "at most 500ms of data loss." If the broker/OS stalls, scheduling lags, or storage ignores flush semantics, the actual window can differ.

When testing multiple strategies on the same dataset, **stop and restart the broker properly** after changing XML. If running multiple instances in parallel, use separate data directories and ports. Never change the strategy on a production broker holding important backlogs just to observe messages/second.

### 5.3. Option C — not actively syncing the journal

```xml
<persistenceAdapter>
    <kahaDB directory="/var/lib/activemq-lab/kahadb"
            journalDiskSyncStrategy="never"/>
</persistenceAdapter>
```

This option is for **measuring performance ceilings** or workloads where the business accepts message loss in crash windows. Do not interpret `never` as equivalent to JMS `NON_PERSISTENT`: the persistent journal may still be written, but KahaDB does not actively request journal syncs under this strategy. If an application must have durable storage proof before returning HTTP 200 for a critical order, this setting is usually unsuitable.

### 5.4. Configuration boundaries: KahaDB, JDBC, and Artemis

`journalDiskSyncStrategy` is a **KahaDB** setting. It **does not** control `COMMIT`/fsync of an RDBMS if Classic uses the **JDBC persistence adapter**. With a JDBC store, durability depends on the underlying database's transactions and WAL/flush settings; you cannot put KahaDB attributes on JDBC and expect the database to change.

Artemis uses its own journal mechanism and storage configuration in `broker.xml`. Do not copy KahaDB attributes onto Artemis or use KahaDB benchmark results to conclude Artemis has identical guarantees.

### 5.5. Pre-change checks

| Check | Question to answer |
|---|---|
| Instance | Which exact `activemq.xml`, `ACTIVEMQ_BASE`/`ACTIVEMQ_CONF` is the process using? |
| Persistence | Is broker `persistent` enabled and genuinely using `kahaDB`? |
| Store | Which device hosts the data directory, could another instance share it, how much free space remains? |
| Safety | Are lab data backups and recovery ready? Are real business messages still pending? |
| Version | Does this Classic release support `journalDiskSyncStrategy`/`journalDiskSyncInterval`? What effective values appear in logs? |
| Client | Is the producer using `PERSISTENT` and sync or async send? Is there transaction/commit batching? |
| Observability | Do you have send/commit latency, disk latency, journal size, and queue backlog metrics for comparison? |

**A common mistake:** changing `journalDiskSyncInterval` while leaving `journalDiskSyncStrategy="always"`, then wondering why numbers didn't change. The interval only applies when the strategy is **`periodic`**; it is not a "default latency" for all write paths.

## 6. Distinguishing failure types before measuring "message loss"

Not every "broker stop" tests durability with respect to disk sync.

| How the broker stopped | Can OS page cache survive? | What does the test tell you? |
|---|---|---|
| **Clean shutdown** of Classic | OS/broker typically gets to flush and close the store. | Tests normal startup/recovery; **does not prove** power-loss survival when unsynced. |
| **Only the JVM process died**, OS stays up | **Yes**; page cache usually remains intact and may be flushed by the OS. | Tests process crash recovery; **not equivalent** to power loss/kernel crash. |
| **Kernel crash / host power loss** | Page cache may be lost; only durably persisted data is safe. | Better suited for evaluating unsynced risk, but must be tested in an isolated environment with safe fault injection. |
| **Storage controller/volume fault** | Depends on infrastructure, caches, and replicas. | KahaDB sync alone cannot fix corruption, volume loss, or lying controller flushes. |
| **Network partition / client disconnect** | Broker may still be running and persisting data. | `send/commit` outcome may be **UNKNOWN** due to lost response; do not assume the message was lost. |

In particular, **do not kill the Java process once, see messages still present, and declare `periodic` or `never` safe**. The OS page cache can still hold records KahaDB never asked to sync and flush them after the broker dies.

For a true power-loss test, perform it only on an **isolated test VM/host** with snapshots/backups and no one else's data. This lesson **does not provide commands to force-kill machines/volumes**; that requires a dedicated infrastructure testing procedure.

### 6.1. Three windows not to conflate

```text
Producer                     Broker                         Storage
   | send(PERSISTENT)            |                               |
   +---------------------------> |                               |
   |                             | append journal                |
   |                             +-----------> OS page cache     |
   |                             |                               |
   |                             | [strategy: always / periodic] |
   |                             |     sync to stable storage    |
   |                             |                               |
   | <---- success response ----- |                               |
   |                             |                               |
   |      (a) broker accepted    (b) in OS cache     (c) durably flushed
```

With `always`, the goal is to close/complete the non-durable interval (b) **before the broker finishes the write paths requiring sync**. With `periodic` and `never`, a success response is not necessarily evidence of reaching milestone (c). Response timing also depends on whether the client uses synchronous or asynchronous send.

## 7. Java/JMS: measuring send latency and checking message presence

To focus on KahaDB, the lab uses **ActiveMQ Classic client 5.x**, `javax.jms`, and a dedicated queue `lab.classic.sync`. The Java client does two things:

- `send N`: sends **N persistent messages** synchronously, records each `send()` latency, and prints `runId` and `sequence` for reconciliation.
- `browse`: inspects messages still on the queue **without consuming/acking**, grouped by `runId` for post-recovery reconciliation.

**Benchmark limitations:** The code prints to console for each successful message to leave an acceptance trail; console I/O and small sample sizes affect throughput. Latencies from `nanoTime` are only client-side measurements **for this setup**, not a substitute for dedicated steady-state load benchmarks.

### 7.1. `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab.activemq</groupId>
  <artifactId>kahadb-sync-lab</artifactId>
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

Version `5.18.4` here only illustrates the Classic 5.x branch API, not a claim that it is current or production-safe. For real environments, choose a patched release and check compatibility and JVM requirements before operating.

### 7.2. `KahaDbSyncProbe.java`

Create `src/main/java/lab/KahaDbSyncProbe.java`:

```java
package lab;

import java.util.Arrays;
import java.util.Enumeration;
import java.util.UUID;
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

public final class KahaDbSyncProbe {
    private static final String QUEUE = "lab.classic.sync";

    private KahaDbSyncProbe() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            throw new IllegalArgumentException(
                "Usage: send [messageCount] | browse");
        }

        String url = System.getenv("ACTIVEMQ_BROKER_URL");
        if (url == null || url.trim().isEmpty()) {
            url = "tcp://127.0.0.1:61616";
        }

        // These options are Classic client extensions.
        // Goal: avoid accidentally measuring client-side async send latency.
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        factory.setUseAsyncSend(false);
        factory.setAlwaysSyncSend(true);

        String user = System.getenv("ACTIVEMQ_USER");
        String password = System.getenv("ACTIVEMQ_PASSWORD");
        Connection connection = (user == null || user.trim().isEmpty())
                ? factory.createConnection()
                : factory.createConnection(user, password);

        try {
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                connection.start();
                switch (args[0]) {
                    case "send":
                        int n = args.length > 1
                                ? Integer.parseInt(args[1]) : 100;
                        if (n <= 0 || n > 10000) {
                            throw new IllegalArgumentException(
                                "messageCount must be from 1 to 10000");
                        }
                        sendAndMeasure(session, n);
                        break;
                    case "browse":
                        browse(session);
                        break;
                    default:
                        throw new IllegalArgumentException(
                            "Invalid mode: " + args[0]);
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void sendAndMeasure(Session session, int n)
            throws JMSException {
        Queue queue = session.createQueue(QUEUE);
        MessageProducer producer = session.createProducer(queue);
        long[] durations = new long[n];
        String runId = UUID.randomUUID().toString();
        try {
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);
            for (int i = 1; i <= n; i++) {
                TextMessage message = session.createTextMessage(
                        "sync-test " + runId + " #" + i);
                message.setStringProperty("runId", runId);
                message.setIntProperty("sequence", i);

                long start = System.nanoTime();
                producer.send(message);
                durations[i - 1] = System.nanoTime() - start;

                // Logged after send() succeeds; stored on client host.
                System.out.println("SEND_OK run=" + runId
                        + " seq=" + i
                        + " jmsId=" + message.getJMSMessageID());
            }
        } finally {
            producer.close();
        }

        Arrays.sort(durations);
        double sumMs = 0.0;
        for (long elapsed : durations) {
            sumMs += elapsed / 1_000_000.0;
        }
        System.out.println("SUMMARY run=" + runId + " n=" + n);
        System.out.printf("send_ms mean=%.3f p50=%.3f "
                        + "p95=%.3f p99=%.3f max=%.3f%n",
                sumMs / n,
                percentileMs(durations, 0.50),
                percentileMs(durations, 0.95),
                percentileMs(durations, 0.99),
                durations[n - 1] / 1_000_000.0);
    }

    private static double percentileMs(long[] sorted, double p) {
        int index = (int) Math.ceil(p * sorted.length) - 1;
        index = Math.max(0, Math.min(index, sorted.length - 1));
        return sorted[index] / 1_000_000.0;
    }

    private static void browse(Session session) throws JMSException {
        Queue queue = session.createQueue(QUEUE);
        QueueBrowser browser = session.createBrowser(queue);
        int total = 0;
        try {
            Enumeration<?> records = browser.getEnumeration();
            while (records.hasMoreElements()) {
                Message message = (Message) records.nextElement();
                total++;
                String runId = message.getStringProperty("runId");
                int seq = message.propertyExists("sequence")
                        ? message.getIntProperty("sequence") : -1;
                System.out.println("IN_QUEUE run=" + runId
                        + " seq=" + seq
                        + " jmsId=" + message.getJMSMessageID());
            }
        } finally {
            browser.close();
        }
        System.out.println("BROWSED total=" + total);
        // QueueBrowser does not acknowledge or consume messages.
    }
}
```

**Why is this measurement meaningful yet limited?**

- The producer sets `DeliveryMode.PERSISTENT` and explicitly requests synchronous sends on the Classic client. `SEND_OK` means **the send call completed along the configured JMS path**, not a universal promise of power-loss recovery.
- `System.nanoTime()` wraps only `producer.send()`; console printing happens **after** the measurement. However, printing per message still affects inter-send spacing and overall load.
- Queue `lab.classic.sync` must be dedicated, with no other consumers, no TTL/expiry/purge; otherwise `browse` cannot cleanly reconcile "present/missing" per `runId`.
- `QueueBrowser` observes unconsumed messages; **it does not prove they were fsynced**. A message in the page cache can also be browsed successfully by the broker before a crash.
- For a serious failure test, the `SEND_OK` log must be persisted **off the broker's host/volume** via a reliable logging mechanism; stdout alone does not constitute a durable audit ledger.

### 7.3. Measuring JMS transaction latency separately from send

When an application uses a transacted session, do not label each `send()` as a completed transaction. A separate measurement must wrap `commit()`:

```java
Session tx = connection.createSession(
        true, Session.SESSION_TRANSACTED);
MessageProducer p = tx.createProducer(
        tx.createQueue("lab.classic.sync.tx"));
p.setDeliveryMode(DeliveryMode.PERSISTENT);

for (int i = 0; i < 25; i++) {
    p.send(tx.createTextMessage("batch-" + i));
}
long startedAt = System.nanoTime();
tx.commit();
long commitMsNanos = System.nanoTime() - startedAt;
System.out.println("JMS_COMMIT_TIME_MS="
        + commitMsNanos / 1_000_000.0);

p.close();
tx.close();
```

This is a **standalone code snippet** assuming `connection` already exists and the broker has the corresponding queue. In real applications, use `try/finally` for resources and handle `JMSException`, especially when commit returns an uncertain state. Comparing `batch size=25` against `batch size=1` must report **commit count, commit p99 latency, and wait time from the first message in the batch until commit**.

## 8. Benchmark procedure and interpreting results

### 8.1. Run one configuration first

1. Prepare a **lab-only** Classic broker with KahaDB, a known disk/volume, a clean queue, and proper logging.
2. Set `journalDiskSyncStrategy="always"` in the **active** `activemq.xml`; safely restart the broker.
3. Verify the broker loaded the right persistence adapter and the client uses synchronous sends.
4. From the Maven project directory, run:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.KahaDbSyncProbe" "-Dexec.args=send 200"
mvn -q compile exec:java "-Dexec.mainClass=lab.KahaDbSyncProbe" "-Dexec.args=browse"
```

5. Record `runId`, p50/p95/p99, disk state, and message count. If any consumer is reading the queue, do not use that run to draw persistence conclusions.
6. Switch in turn to `periodic` (with an explicitly documented interval) and `never` **on a test instance where data loss is acceptable**, restart, and repeat the same workload. For meaningful numbers, run multiple trials with warm-up and compare under identical device conditions.

**Do not test all three configurations in the same running process assuming the attribute hot-reloads.** Confirm the broker actually uses the new strategy after each restart/instance switch.

### 8.2. Recommended recording table

| Trial | KahaDB strategy | Interval | Client mode | Send p50 | Send p99 | Throughput | Notes |
|---|---|---|---|---|---|---|---|
| A | `always` | N/A | `PERSISTENT` + sync send | Measured | Measured | Measured | Priority durability baseline. |
| B | `periodic` | 500ms | `PERSISTENT` + sync send | Measured | Measured | Measured | Has unflushed window risk. |
| C | `never` | N/A | `PERSISTENT` + sync send | Measured | Measured | Measured | No KahaDB-initiated journal sync. |

The "Measured" cells **have no fabricated benchmark numbers**: performance depends on storage and load. For a fair comparison, do not simultaneously change message size, producer count, transaction mode, or queue topology.

### 8.3. Valid recovery test

In an **isolated and authorized** fault-injection environment, if you want to measure sync-related data loss:

1. Build a list of `(runId, sequence)` pairs for sends **reported successful** by the client, stored via reliable audit logging **off the broker's host/volume**.
2. Ensure the queue has no consumers, no TTL, no purge, and no eviction policies.
3. Induce failure using an infrastructure testing tool with a recovery plan and backup, **distinguishing process crash, OS crash, and power loss**.
4. Restart with the same store, wait for KahaDB recovery to finish, and browse the queue by `runId`.
5. Reconcile the client-confirmed message set against the surviving set post-recovery; separate out sends/commits with **UNKNOWN** outcomes.

Conclusions apply only to the **tested failure type** and storage used. A graceful shutdown test or killing only the JVM **does not** quantify data loss from an unflushed OS page cache.

### 8.4. When numbers look "too good"

If all three strategies show nearly identical latency, do not assume `always` is free. Possible reasons:

- The benchmark did not generate enough pressure; filesystem/device flush is intrinsically very fast.
- Producer is async or transacted, and you are measuring `send()` instead of `commit()`.
- Some sends are not persistent, or the broker is not using KahaDB.
- The edited config is not the runtime file, so the strategy never changed.
- Console output, network RTT, or another bottleneck is masking disk sync cost.

If `periodic` is faster and loses no messages after a clean restart, that **does not disprove** the data-loss window. Check the proper failure model and sync timing.

## 9. Not only new messages get lost: acknowledgment state matters too

KahaDB must persist changes across the **message lifecycle**, not just initial send records. If changes are not synced in time, the state recovered after a crash can differ from what was previously observed.

### 9.1. New message not yet journal-synced

```text
T0: Producer sends M1, broker appends journal.
T1: Producer receives success response.
T2: OS/power failure before the relevant journal record is synced.
T3: Broker restarts, KahaDB recovery.

Risk of periodic/never: M1 may be absent from recovered state.
```

This is the risk of **losing a message reported complete to the producer**, when the client receives a response before the strategy forces a durable flush. With `always` on fsync-compliant storage, this specific risk is greatly reduced; still, do not claim invulnerability against volume loss or administrative mistakes.

### 9.2. Acknowledgment not yet journal-synced

```text
T0: M2 is durably stored in the queue.
T1: Consumer processes and acknowledges M2; broker updates journal.
T2: OS/power failure before ACK state is durably synced.
T3: Broker restarts.

Risk: ACKed state may not be fully recovered;
      M2 may reappear and be processed by a consumer one more time.
```

This explains why sync trade-offs can cause **both loss of new messages and redelivery of seemingly completed messages**. Do not merely count missing messages after recovery; also check for **duplicate business effects** when consumers operated before the failure.

Even with `always`, duplicates can still happen if **the ACK/commit was persisted by the broker but the response failed to reach the client**, or if the producer retried a business request as a new message. Disk sync policy **does not replace idempotency**.

### 9.3. Journal data and external business state

A JMS local transaction groups JMS sends/receives within one provider boundary; it does not automatically encompass a JDBC or REST service transaction. If a consumer writes to a database and then calls `session.commit()`, a failure gap between the two systems still exists even with KahaDB set to `always`.

Therefore, a contract like "no lost orders and no double charging" typically requires:

- Producer sending persistent messages along a monitorable completion path.
- KahaDB store and storage infrastructure meeting the committed RPO.
- Consumer ACKing/committing after processing, with bounded redelivery/DLQ and alerts.
- Business idempotency keys, or an appropriate inbox/outbox/coordinated transaction.

Those are **four complementary parts**, which cannot be replaced by a single XML attribute.

## 10. Choosing a policy based on business requirements and SLOs

Work backward from **what is allowed to be lost** to the sync strategy, rather than starting from a benchmark table:

| Workload | Data goal | Default direction to consider | What must be verified |
|---|---|---|---|
| Payments, order creation, warehouse commands | Zero loss of broker-acknowledged messages under the specified failure model. | **`always`**, persistent send, reliable storage; consider HA/replication. | Send/commit p99 SLO, volume sync latency, recovery, idempotency. |
| Mandatory audit, accounting events | Must retain unconsumed records even after host failure. | **`always`** plus separate retention/backups. | Purge permissions, TTL, store health, post-recovery auditability. |
| Resamplable telemetry | Losing a few recent samples is acceptable; prioritize ingest. | `periodic` **only after** an explicit risk-acceptance policy. | Maximum acceptable loss window (RPO), actual sync timing, backlog, drop rate. |
| Reconstructible cached data | Lost messages after crash can be rebuilt from source of truth. | `periodic` or `never` may be considered in suitable isolated environments. | Rebuild plan, recovery time, sensitive data, downstream impact. |
| Throughput/device limit testing | Not for production durability claims. | Compare `always`, `periodic`, `never` in lab. | Fix workload and measure both RPO/recovery and throughput. |

**RPO (Recovery Point Objective)** is the maximum acceptable data loss in a defined disaster scenario. Setting `journalDiskSyncInterval=500` does not automatically translate into "guaranteed RPO = 500ms." Every RPO commitment must account for failover, disks, filesystems, disk controllers, and actual recovery mechanisms.

### 10.1. A short decision flowchart

```mermaid
flowchart TD
    A["Can the workload lose a message just acknowledged as received after power loss?"]
    A -->|"No"| B["Prefer always + persistent sync send<br/>verify stable storage infrastructure"]
    A -->|"Yes, explicitly defined"| C{"Need a measurable data-loss bound?"}
    C -->|"Yes"| D["Consider periodic<br/>measure interval, RPO, p99, and recovery"]
    C -->|"Only regenerable data"| E["never may be considered for suitable workloads<br/>do not use for mandatory commands"]
    B --> F["Test failure model + idempotency"]
    D --> F
    E --> F
```

The final choice is not just about performance, it is the **contract with the producer**: if your API returns "order safely accepted," you must define which broker/storage state serves as the basis for returning that response.

## 11. Operations: when disk sync slows down or errors

### 11.1. Bottleneck symptoms and remediation

| Symptom | Possible cause | What to check |
|---|---|---|
| `send()` p99 spikes under `always` | High flush latency; storage experiencing I/O contention or queueing on a slow device. | Device p99 flush latency, iowait, journal disk metrics, throughput, commit size. |
| `periodic` is much faster overall but erratic tail latency | Background sync contends for I/O, GC/scheduler, page-cache pressure. | Sync schedule, OS metrics, shared resources, device health. |
| Broker reports started but persistent sends hang | Disk full, volume slow/unavailable, store lock, flow control, or broker I/O errors. | Broker logs, filesystem free space, permissions, KahaDB lock, store health. |
| Producer reports timeout/exception while broker is alive | Queue/persistence congested, TCP timeout, broker failover, backpressure. | Separate network errors, UNKNOWN send/commit outcomes, and disk path. |
| Messages survive clean restart with `never` | OS flushed cache during runtime or shutdown. | Do not infer power-failure resilience. |
| Duplicates after crash with no missing messages | Unpersisted ACK/commit state, producer retries, or non-idempotent business effects. | Reconcile using business key, `JMSMessageID`, commit/ack logs, recovery journal. |
| Edited XML but latency unchanged | Wrong instance/config, client using async send, benchmark measuring wrong stage. | Confirm runtime KahaDB, launcher, sync strategy, and client mode. |

Do not "fix" disk latency by switching straight to `never` before identifying why disk sync is slow. Safer alternatives include:

- Using storage with low **flush latency** and sufficient IOPS for the workload.
- Isolating non-critical workloads onto separate brokers/stores to protect critical queue latency.
- Considering bounded transaction batching if the semantic change is acceptable; monitor commit p99.
- Reducing message size or offloading large blobs to object storage while keeping references/idempotency keys in JMS messages when appropriate.
- Checking quotas, filesystem health, free space, and storage contention before raising timeouts.

### 11.2. Do not blindly trust "fsync completed" on unsafe hardware

The operating system may report success once the device controller/hypervisor acknowledges the write. If the controller has an unprotected write-back cache or the device ignores flushes/barriers, data can still be lost on power outage even though the broker requested sync. In high-durability systems, clarify:

1. Does the volume reside on a device/RAID/SAN/cloud block store with provider-committed **stable-write semantics**?
2. Is the controller write cache battery-backed or safely configured?
3. Does the backup/snapshot system have a tested restore plan without dropping needed journal files?
4. Can a failure of the entire host/availability zone lose the volume even if the journal synced? Is HA/replication needed?

**Journal sync ≠ backup ≠ replication.** A synced journal on a single volume still does not protect against losing the entire volume or accidental data deletion.

### 11.3. Procedure for changing production policy

If the business owner has approved the RPO/latency trade-off:

1. Record current configuration, client send mode, p50/p95/p99, backlog, disk health, and failure model.
2. Test on a **production-equivalent broker with isolated data**, measuring recovery, duplicates, and message loss under appropriate fault injection.
3. Establish a rollback plan back to `always` and a recovery path for lost messages — **reverting config does not bring already-lost data back**.
4. Roll out in a controlled manner, log version/config, and monitor error rates and send/commit tail latency.
5. If anomalies appear, prioritize halting the unreliable write path and investigating store health before resuming sends.

Never use production as a testbed for intentionally cutting power, deleting journals, or killing storage "to see if messages are lost."

## 12. Thought exercises and short answers

**1. `DeliveryMode.PERSISTENT` is set, yet KahaDB uses `journalDiskSyncStrategy="periodic"`. The client gets `send()` success, and then the host loses power before the next sync. Can messages be lost?**

**Yes.** `PERSISTENT` and the journal sync strategy act at different layers. On a synchronous send path, the broker may accept the record while the journal has not yet been forced to durable flush under `periodic`. Risk must be evaluated for your specific Classic version and storage.

**2. Running `never`, cleanly shut down the broker and restart; all 10,000 messages remain intact. Can you conclude the system survives power loss?**

**No.** Clean shutdown and the OS page cache can flush data. Testing power-loss durability requires host/storage-level failure scenarios and external audit evidence outside the broker.

**3. With `always`, a consumer processes a payment successfully and then `session.commit()` errors due to network loss. Can it re-process without a business check?**

**No.** The JMS commit outcome may be uncertain; even when storage is safe, duplicate processing can occur. Use a business idempotency key and reconciliation.

**4. Does running `periodic` with a 200ms interval guarantee losing at most 200ms of messages?**

**No.** The interval is a target schedule for running sync; actual data at risk depends on scheduling, write timing, I/O, and device behavior. It is not a broker-certified RPO.

**5. Producer uses `useAsyncSend=true`; measuring `producer.send()` on `always` yields 0.1ms. Is that disk sync latency?**

**No.** The client call may return before the broker completes durable persistence. Confirm the synchronous path and measure `send/commit` at the actual provider boundary.

**6. After a crash, a source queue contains a message a consumer previously ACKed. Is that always a broker bug "inventing extra messages"?**

**Not necessarily.** Unpersisted ACK state, a lost commit response, or another pending transaction can cause redelivery. Check JMS ID, business key, recovery journal, and sync policy; consumers must be idempotent.

**7. Classic uses the JDBC persistence adapter. Should you add `journalDiskSyncStrategy="always"` to `<jdbcPersistenceAdapter>`?**

**No.** That attribute belongs to KahaDB. With JDBC, evaluate the database's transaction and WAL/durability settings.

## 13. Key takeaways

**`always`, `periodic`, and `never` are not simply three "speed" levels; they change how KahaDB requests journal syncing, thereby changing the post-failure reliability of persisted state.** `always` prioritizes flushing on protected write paths; `periodic` reduces sync frequency and accepts an unflushed window; `never` does not actively sync the journal under the strategy. Never infer data-loss exposure from a single clean shutdown or a very fast `send()` benchmark.

To make the right choice for ActiveMQ Classic, verify the **exact `activemq.xml`, exact KahaDB store, exact JMS send path, failure modes to defend against, and stable-storage characteristics**. Then measure **p95/p99 latency, throughput, recovery outcomes, and duplicate processing**. For mandatory business commands, generally favor `PERSISTENT` + a strong sync strategy + controlled acknowledgment + idempotency, rather than trading away durability for throughput without an approved RPO commitment.
