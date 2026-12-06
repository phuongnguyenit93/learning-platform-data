# Journal Reclamation, Open Transactions, and Data-Pinning Subscriptions

> **Chapter:** Classic Storage  
> **Scope:** KahaDB journal/checkpoint/cleanup mechanics of **Apache ActiveMQ Classic 5.x**; why un-ACKed messages, durable topic subscriptions, or unresolved transactions can retain data on disk. Includes Classic config snippets and Java JMS examples with `javax.jms`; **do not use KahaDB XML for ActiveMQ Artemis**.

## 1. Symptom: the queue is empty, yet the KahaDB directory keeps growing

A Classic broker ingests millions of persistent messages. By end of shift, the web console shows `QueueSize=0`, yet `data/kahadb` still contains many `db-N.log` files and disk usage has not dropped. This is **not yet proof of a store leak**.

KahaDB is a **log-structured persistent store**. Enqueue, ACK, subscription state, and transaction operations are appended sequentially to the journal. When a consumer ACKs successfully, the message no longer needs delivery, yet the bytes holding the old record **are not erased in place**. A journal segment becomes eligible for reclamation only after the broker determines no live state still requires records within it, and the corresponding checkpoint/cleanup mechanism runs.

Three areas to check first:

1. **Pending queue messages or dispatched but un-ACKed messages**: workers may still hold messages in-flight.
2. **Existing durable topic subscriptions**: an offline subscriber can still retain a backlog of persistent topic messages.
3. **Unfinished transactions**: uncommitted local JMS sessions or, especially, **prepared but unresolved XA transactions**.

```mermaid
flowchart LR
    P["Persistent producer"] --> J[("KahaDB journal<br/>db-N.log")]
    J --> I["Index and broker state"]
    I --> Q["Queue pending / in-flight"]
    I --> S["Durable topic subscription"]
    I --> X["Open/prepared transaction"]
    Q --> A["ACK / JMS commit"]
    S --> B["Subscription ACK / unsubscribe"]
    X --> C["Commit / rollback / recovery"]
    A --> G["Checkpoint / cleanup"]
    B --> G
    C --> G
    G --> R["Segment with no references<br/>-> eligible for reclaim"]
```

**Objective:** explain journal reclamation conditions, locate the exact holder retaining data, reproduce three cases with JMS, and handle disk pressure **without manually deleting journal/index files**.

## 2. Four state layers to distinguish

| Component | Role | Consequence when investigating |
|---|---|---|
| **Journal segments** (`db-*.log`) | Sequentially appended records of persistent messages, ACKs, and transaction states | One segment can contain both finished records and records that must still be kept |
| **Index/page file** | Lookup of destination, message, and subscription state for recovery and dispatch | Never treat the index as a "harmless cache file" and delete it separately |
| **Checkpoint** | Flushes/syncs index state needed for recoverability | Completing a checkpoint **does not mean** a segment will be deleted |
| **Cleanup/GC** | Identifies old unreferenced segments and reclaims or archives them per config | Managed **per file**, not subtracting bytes per individual ACK |

### 2.1 Example of a single message pinning an entire journal segment

```text
db-1.log:
    M1 enqueue -> ACK           (completed)
    M2 enqueue -> ACK           (completed)
    M3 enqueue                  (un-ACKed)

db-2.log:
    M4 enqueue -> ACK
    M5 enqueue -> ACK

db-3.log:
    segment actively receiving new writes
```

If M3 still awaits delivery, the segment containing M3 may not be eligible for deletion yet. **Do not assume the single oldest message always pins every newer segment**: KahaDB tracks state/references more subtly than this example, and file retention depends on ACKs, transactions, subscriptions, and implementation version.

### 2.2 Enqueue, dispatch, ACK, and cleanup do not happen at the same instant

```mermaid
sequenceDiagram
    participant P as Producer
    participant K as KahaDB / Broker
    participant C as Consumer
    participant G as Cleanup
    P->>K: Persistent send + commit
    K-->>C: Dispatch message
    Note over K,C: Un-ACKed, message in-flight
    C->>K: JMS ACK / session.commit
    Note over K: Queue logic completed<br/>but record remains on disk
    K->>G: Checkpoint + reference check
    G->>K: Reclaim eligible segments
```

Therefore:

- `QueueSize=0` **is not enough** to confirm every message is ACKed; check in-flight counts and how metrics are defined in that Classic version.
- Increasing `DequeueCount` confirms the broker recorded consumption completion per that metric, **not** that journal segments were GCed.
- `StorePercentUsage` and actual filesystem/KahaDB directory sizes can diverge; indexes, archives, active files, and non-primary destinations all contribute.

## 3. Classic KahaDB configuration affecting reclamation behavior

A **fragment** of ActiveMQ Classic's `activemq.xml`:

```xml
<!-- Merge into existing XBean broker config.
     Keep only one persistenceAdapter matching the environment. -->
<persistenceAdapter>
    <kahaDB directory="data/kahadb"
            journalMaxFileLength="32mb"
            checkpointInterval="5000"
            cleanupInterval="30000"
            archiveDataLogs="false"/>
</persistenceAdapter>
```

`directory="data/kahadb"` is an **illustrative path** resolved relative to where the broker runs. Real systems may use `${activemq.data}`, container/volume mounts, or absolute paths. **Do not change the path while the broker is running and expect the data store to migrate there automatically.**

| Attribute | Purpose | What it does **not** guarantee |
|---|---|---|
| `directory` | Location for KahaDB; needs adequate capacity and write permissions | Changing the path will not copy or migrate the old store |
| `journalMaxFileLength` | Target size for newly created journal segments | Existing segments will not immediately shrink after changing it |
| `checkpointInterval` | Periodic checkpoint interval, typically in milliseconds | Every checkpoint will definitely delete some files |
| `cleanupInterval` | Scheduling cadence to inspect and reclaim eligible data, typically in milliseconds | Disk usage must drop on every tick |
| `archiveDataLogs` | Controls archiving eligible journal segments | Archiving onto the same filesystem will free disk space |

These attributes and meanings apply to **Classic KahaDB** in supported versions; verify the effective schema/config of your deployment. If another `persistenceAdapter` exists, **do not add a second block alongside it**. Tuning intervals while live references remain merely makes the broker check more often without fixing the root cause.

### 3.1 Do not confuse store limits with deletion mechanisms

Classic also has `storeUsage` inside `systemUsage`, snippet example:

```xml
<!-- Merge into existing systemUsage, do not create duplicates. -->
<storeUsage>
    <storeUsage limit="10 gb"/>
</storeUsage>
```

This is a **broker resource budget**, not an instruction to purge old messages or delete journals upon hitting 10 GiB. When the broker reaches the limit, producers may be blocked or receive errors per transport/flow control. Applications need timeouts, retries with backoff, and monitoring; never lower `storeUsage` to try forcing GC.

### 3.2 Actual space must be checked in three places

1. **KahaDB file sizes**: journals, indexes, and other files in the store directory; possibly archives if stored there.
2. **Store usage tracked by Classic**: broker/JMX metrics computed by its own accounting and policies.
3. **Actual filesystem free space**: also consumed by backups, snapshots, other apps, and broker logs.

Do not conclude "the store is healthy" merely because `StorePercentUsage` is low when the physical disk is nearly full. Conversely, a large KahaDB directory does not necessarily mean the primary queue still holds a backlog.

## 4. Three data-pinning causes to investigate deeply

### 4.1 Un-ACKed queue messages

A consumer called `receive()` or received an `onMessage()` callback without ACKing/committing yet. Some messages may sit **prefetched** on the client. From the broker's perspective, those messages remain unconfirmed deliveries requiring **redelivery** upon rollback or disconnect.

```text
queue pending:       2 messages
consumer in-flight:  8 messages
broker dequeue:      not yet incremented for those 8 messages

Looking only at QueueSize can misjudge the real backlog.
```

When debugging, inspect `QueueSize`, `InFlightCount`, consumer count, enqueue/dequeue counts, and worker logs showing `START`, `DB COMMIT`, and `JMS COMMIT`. **Do not treat a TCP-connected consumer as proof it is making progress.** Database deadlocks, stuck thread pools, or network issues can stall in-flight messages indefinitely.

### 4.2 Offline durable topic subscriptions

Suppose a reporting service created a durable topic subscription with `clientID=report-service` and `subscriptionName=daily-report`. The service stops, while topic producers continue publishing persistent messages. The broker must retain the backlog for the **subscription registered before going offline**, while messages remain valid and store policies permit.

```mermaid
sequenceDiagram
    participant D as Durable subscriber
    participant P as Topic producer
    participant B as Classic / KahaDB
    D->>B: Create durable subscription
    D--xB: Disconnect; subscription persists
    P->>B: Persistent publish T1, T2, T3
    Note over B: Retain pending topic messages for D
    D->>B: Reconnect with same clientID and subscriptionName
    B-->>D: Deliver valid backlog
    D->>B: ACK / commit
    Note over B: Segment eligible for GC once<br/>all live references clear
```

An **inactive** durable subscriber can pin journal data even when every active business queue has drained. Inspect the list of **active/inactive durable subscriptions**, topic, selector, pending count, backlog age, and owner.

**Distinction:** persistent topic messages **do not** automatically accumulate backlogs for future subscribers; a durable subscription must exist **prior to the offline period** needing recovery. When a consumer is decommissioned without removing its durable subscription, the broker can keep retaining data **nobody will ever consume**.

To release a backlog via `unsubscribe`, verify the subscription is **genuinely no longer needed** and inactive. This operation can **permanently lose** pending messages for that subscription. Never do it just because a disk dashboard is red; require owner confirmation, SLA/audit review, approval, and a replacement/replay plan.

### 4.3 Unfinished local JMS transactions

With `SESSION_TRANSACTED`:

- **Consumer received without commit**: delivery is in progress, message is not ACKed; after rollback or session loss it may be redelivered.
- **Producer sent without commit**: message is **not yet completely published** under the JMS transaction. Do not use a `send() returned` log as proof the message is durably present in the queue.
- **Long-running local transactions** keep delivery/send state open longer, though one should not deduce from an open session that it definitely "pins `db-10.log` specifically." Observe actual references and behavior.

Shorten transaction durations, avoid holding JMS transactions open across unbounded HTTP/DB calls, apply sound retry policies, and close sessions cleanly on worker failure. However, closing/rolling back sessions must follow business logic, not act as a "GC button."

### 4.4 Prepared/in-doubt XA transactions needing recovery

A trickier case is **XA two-phase commit**: the transaction manager told the resource to `prepare` successfully, then crashed before sending `commit` or `rollback` to the broker.

```mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Prepared: XA prepare
    Active --> RolledBack: rollback before prepare
    Prepared --> Committed: XA commit
    Prepared --> RolledBack: XA rollback
    Prepared --> InDoubt: Coordinator loses connection
    InDoubt --> Committed: Coordinator recovery -> commit
    InDoubt --> RolledBack: Coordinator recovery -> rollback
```

An XA prepared branch is state requiring recoverability across restarts. Sends/receives inside the branch and recovery metadata **can hold journal references**. Unlike uncommitted local transactions, prepared XA branches generally **cannot simply be assumed safe to roll back**.

Procedure:

1. Identify the responsible application and **transaction manager**.
2. Inspect recovery logs and Xid/branch lists across involved XA resources; reconcile database and broker states.
3. Let the transaction manager run **XA recovery** via its supported procedure; any manual resolution requires evidence and sign-off.
4. Once branches resolve, observe store/JMX changes across checkpoint/cleanup cycles.

**Never delete journals or arbitrarily roll back prepared XA branches** just to free disk: doing so can desynchronize JMS and database state or break transaction recovery.

### 4.5 ACK compaction and less obvious references

In some KahaDB versions, dependencies among ACK records, checkpoints, and journal segments can slow GC beyond expectations. Certain Classic versions support **ACK compaction** optimizations, though this is **version- and workload-dependent**, not a substitute for resolving genuinely pending subscriptions or transactions.

Before enabling advanced tuning properties:

- Confirm your ActiveMQ Classic version, effective KahaDB config, and exact symptom from logs/metrics.
- Test with representative workloads in staging; measure disk I/O, journal segment counts, and post-crash recovery.
- Keep backups and a rollback configuration.
- **Do not apply unverified tuning options** to force removal of pending messages legitimately awaiting delivery.

Additionally, other destinations in the same store (DLQs, forgotten queues, other durable topics), TTL/expiry forwarding, archives/snapshots, and filesystem cleanup errors can also keep disk usage from shrinking.

## 5. Runbook: finding why the journal is not being reclaimed

### Step 1 — Verify the right broker and volume

Record broker ID, version, persistence adapter, KahaDB path, mount/container volume, free space, and when journal growth began. Nodes in a cluster may each own separate stores; never infer node B's disk state from node A's metrics.

On Linux, perform **read-only** checks:

```bash
# Replace with the actual KahaDB directory in an authorized environment.
du -sh /path/to/actual/kahadb
ls -lh /path/to/actual/kahadb/db-*.log
df -h /path/to/actual/kahadb
```

Output tells you space used and segment counts, **not which segment is safe to delete**. Never judge by "very old timestamp" that a file has no live references.

### Step 2 — Collect broker metrics and subscription status

In Classic, use the console/JMX/monitoring exporter appropriately. Commonly relevant metrics:

| Metric / list | Question to answer |
|---|---|
| `QueueSize`, `InFlightCount` | Which queue is pending, which consumer holds un-ACKed messages? |
| `EnqueueCount`, `DequeueCount` | Are messages still accumulating or is ACK rate keeping up? |
| `DurableTopicSubscribers` (active) | Which subscriptions currently have active consumers? |
| `InactiveDurableTopicSubscribers` | Which subscriptions are offline yet still exist? |
| Pending count & oldest message age per subscription | Who is holding the oldest messages? |
| Broker `StorePercentUsage` & free disk | Are store budgets or filesystem nearing capacity? |
| XA recovery / in-doubt Xids | Are any branches unresolved by a coordinator? |
| KahaDB checkpoint/cleanup warnings | Is GC running and hitting I/O, index, or permission errors? |

**Attribute/JMX object names may differ across Classic versions and exporters**; do not assume similarly named counters in Classic and Artemis count identically. In particular, the main queue console **does not replace** the durable topic subscription list.

### Step 3 — Cross-check data age and owner

| Holder | Required evidence | Proper action |
|---|---|---|
| Persistent queue pending | Rising queue size, low consumer rate | Scale processing in a controlled way, throttle producers |
| Stalled in-flight | Consumer holds un-ACKed messages, slow DB/API | Fix worker, apply timeouts/session recovery without losing business work |
| Inactive durable topic | Subscription name/clientID, backlog, owner | Drain if needed, or unsubscribe **with approval** |
| XA prepared | Xid, coordinator logs, XA resource states | XA recovery per coordinator decision |
| DLQ/expired forwarding | DLQ backlog, expiry/dead-letter policy | Classify, reconcile, replay/purge per approved retention |
| Cleanup/GC stalled | Broker warnings, disk/permission errors, live references | Fix root cause, verify checkpoint/cleanup progress |
| Archive/snapshot | Space used by archives/backups on same filesystem | Adjust archive retention/rotation; do not touch active journals |

### Step 4 — Resolve live state first, then observe GC

After workers ACK, durable backlogs drain or owners approve unsubscribing, or XA branches resolve, observe `db-*.log` counts over **several** checkpoint/cleanup cycles. Do not expect bytes on disk to drop by the exact size of newly ACKed bodies, since reclamation operates by segment.

If disk still does not decrease, re-check **all references** and cleanup errors. Only escalate or tune KahaDB after proving no valid backlogs, in-doubt branches, or legitimate retention conditions remain.

## 6. Classic Java JMS lab: reproducing and clearing data-pinning cases

**Lab goal:** observe (A) queue messages received without committing, (B) an offline durable subscription accumulating persistent messages, and (C) producer `send` in an uncommitted local JMS transaction. **Prepared XA is not simulated via local transactions**, as it has different semantics.

Environment: ActiveMQ Classic 5.x using KahaDB, JDK 17, Gradle 8.x, OpenWire `tcp://127.0.0.1:61616`, and **lab-only** queue/topic `lab.store.queue` / `lab.store.topic`. Permissions needed to publish, consume, and create durable subscribers. If broker authentication is enabled, export `BROKER_USER` and `BROKER_PASSWORD` in terminals.

### 6.1 Minimal Gradle project

```text
classic-journal-lab/
├── settings.gradle
├── build.gradle
└── src/main/java/lab/JournalRetentionLab.java
```

`settings.gradle`:

```groovy
rootProject.name = 'classic-journal-lab'
```

`build.gradle`:

```groovy
plugins {
    id 'java'
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'org.apache.activemq:activemq-client:5.18.3'
    runtimeOnly 'org.slf4j:slf4j-simple:1.7.36'
}

application {
    mainClass = 'lab.JournalRetentionLab'
}
```

Dependencies are **illustrative API versions**, not claimed to be latest or production-approved. The lab uses Classic 5.x `javax.jms`; **do not switch imports to `jakarta.jms` without changing to the matching client dependency**.

### 6.2 Java producer/consumer/durable subscriber code

Create `src/main/java/lab/JournalRetentionLab.java`:

```java
package lab;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.Destination;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import javax.jms.Topic;
import javax.jms.TopicSubscriber;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class JournalRetentionLab {
    private static final String QUEUE_NAME = "lab.store.queue";
    private static final String TOPIC_NAME = "lab.store.topic";
    private static final String CLIENT_ID = "lab-journal-reporting";
    private static final String SUB_NAME = "offline-report";

    private JournalRetentionLab() { }

    public static void main(String[] args) throws Exception {
        if (args.length < 1 || args.length > 2) {
            help();
            return;
        }
        String mode = args[0];
        String url = env("BROKER_URL", "tcp://127.0.0.1:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        Connection connection = user == null || user.isBlank()
                ? factory.createConnection()
                : factory.createConnection(user, password);
        try {
            if (mode.startsWith("durable-")) {
                connection.setClientID(CLIENT_ID);
            }
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue(QUEUE_NAME);
                Topic topic = session.createTopic(TOPIC_NAME);
                switch (mode) {
                    case "queue-send":
                        sendBatch(session, queue, count(args));
                        break;
                    case "topic-send":
                        sendBatch(session, topic, count(args));
                        break;
                    case "queue-drain":
                        connection.start();
                        drain(session, session.createConsumer(queue));
                        break;
                    case "queue-hold":
                        connection.start();
                        holdReceive(session, queue);
                        break;
                    case "tx-send-hold":
                        holdSend(session, queue);
                        break;
                    case "durable-create":
                        TopicSubscriber sub =
                                session.createDurableSubscriber(topic, SUB_NAME);
                        try {
                            System.out.println("Durable subscription created");
                        } finally {
                            sub.close();
                        }
                        break;
                    case "durable-drain":
                        connection.start();
                        drain(session, session.createDurableSubscriber(
                                topic, SUB_NAME));
                        break;
                    case "durable-unsubscribe":
                        // Only use when the lab subscription is inactive.
                        session.unsubscribe(SUB_NAME);
                        System.out.println("UNSUBSCRIBED " + SUB_NAME);
                        break;
                    default:
                        help();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static int count(String[] args) {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: queue-send|topic-send <count>");
        }
        int result = Integer.parseInt(args[1]);
        if (result < 1 || result > 5000) {
            throw new IllegalArgumentException("count must be 1..5000");
        }
        return result;
    }

    private static void sendBatch(
            Session session, Destination destination, int count)
            throws Exception {
        MessageProducer producer = session.createProducer(destination);
        try {
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);
            String body = "x".repeat(8 * 1024);
            for (int i = 1; i <= count; i++) {
                TextMessage message = session.createTextMessage(
                        "id-" + i + ":" + body);
                message.setIntProperty("labSequence", i);
                producer.send(message);
            }
            session.commit();
            System.out.println("PERSISTENT COMMIT count=" + count);
        } finally {
            producer.close();
        }
    }

    private static void drain(Session session, MessageConsumer consumer)
            throws Exception {
        int received = 0;
        try {
            while (true) {
                Message message = consumer.receive(1500);
                if (message == null) {
                    break;
                }
                if (!(message instanceof TextMessage)) {
                    session.rollback();
                    throw new IllegalArgumentException(
                            "Unexpected message type");
                }
                session.commit(); // ACK JMS transacted receive.
                received++;
            }
            System.out.println("DRAINED " + received);
        } finally {
            consumer.close();
        }
    }

    private static void holdReceive(Session session, Queue queue)
            throws Exception {
        MessageConsumer consumer = session.createConsumer(queue);
        try {
            Message message = consumer.receive(10000);
            if (message == null) {
                System.out.println("No message to hold");
                return;
            }
            System.out.println("RECEIVED but NOT COMMITTED: "
                    + message.getJMSMessageID());
            Thread.sleep(60000); // Observe in-flight in console/JMX.
            session.rollback();  // Message may be redelivered.
            System.out.println("ROLLED BACK receive");
        } finally {
            consumer.close();
        }
    }

    private static void holdSend(Session session, Queue queue)
            throws Exception {
        MessageProducer producer = session.createProducer(queue);
        try {
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);
            producer.send(session.createTextMessage("uncommitted-send"));
            System.out.println("SEND called; transaction still open");
            Thread.sleep(60000);
            session.rollback();
            System.out.println("ROLLED BACK uncommitted send");
        } finally {
            producer.close();
        }
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static void help() {
        System.out.println("Usage:");
        System.out.println(" queue-send <count> | queue-hold | queue-drain");
        System.out.println(" topic-send <count>");
        System.out.println(" durable-create | durable-drain | durable-unsubscribe");
        System.out.println(" tx-send-hold");
    }
}
```

**Code intent:** `sendBatch` sends persistent messages and commits before reporting success; `queue-hold` receives without committing for 60 seconds, then rolls back; `durable-create` registers offline backlog retention; `durable-drain` ACKs every message; `tx-send-hold` demonstrates that an uncommitted `send()` does not mean a message is completely published.

**Note:** `durable-unsubscribe` can drop all unprocessed messages for the durable subscription. Run it only on the subscription **you created on a lab broker**, when inactive and holding no data worth keeping. Local JMS transactions in this example are **not** prepared XA.

### 6.3 Experiment A — uncommitted queue receive

```bash
# Run in the project directory once Gradle and a Classic broker are ready.
gradle run --args="queue-send 200"
gradle run --args="queue-hold"
```

During the 60 seconds while the console prints `RECEIVED but NOT COMMITTED`, observe in-flight metrics on `lab.store.queue`. After rollback, the un-ACKed message can be redelivered. Next:

```bash
gradle run --args="queue-drain"
```

Watch pending/in-flight counts, dequeues, and journal segment count over several cleanup cycles. **Do not predict exactly which file will be deleted** just because one message was ACKed.

### 6.4 Experiment B — offline durable topic subscription

Create the subscription **before** the producer publishes:

```bash
gradle run --args="durable-create"
gradle run --args="topic-send 200"
```

The subscription `(lab-journal-reporting, offline-report)` is now inactive yet holds a backlog. Check the inactive durable subscription list; do not look only at `lab.store.queue`. Afterward:

```bash
gradle run --args="durable-drain"
```

Once ACKed, the subscription backlog drops, yet **the subscription still exists** and will accumulate messages during future offline periods. When genuinely finished with the lab and the subscription is no longer needed:

```bash
# Only for the lab-created durable subscription.
gradle run --args="durable-unsubscribe"
```

The broker can reclaim eligible segments **after** checkpoint/cleanup; `unsubscribe` is not an immediate journal file deletion command.

### 6.5 Experiment C — uncommitted local transaction

```bash
gradle run --args="tx-send-hold"
```

The producer called `send`, yet the JMS transaction stays open for 60 seconds. After `rollback`, the uncommitted message never becomes published work. **Do not deduce from this experiment that a local transaction pins one specific KahaDB file.** Testing true prepared XA requires XA connections/resources, a transaction coordinator, and appropriate recovery logs.

### 6.6 Step-by-step observation table

| Milestone | Queue pending | In-flight | Durable pending | Journal segments | Free disk |
|---|---:|---:|---:|---:|---:|
| Before test | … | … | … | … | … |
| After queue-send | … | … | … | … | … |
| During queue-hold | … | … | … | … | … |
| After queue-drain | … | … | … | … | … |
| After topic-send while durable offline | … | … | … | … | … |
| After durable-drain | … | … | … | … | … |
| After a few cleanup cycles | … | … | … | … | … |

With 200 messages, total payload may not rotate the journal if `journalMaxFileLength=32mb`. You may raise counts **only in a lab with adequate space**, up to 5,000 per the code; huge backlogs are unnecessary to prove the principle. If segment count does not fall right away, that is not automatically a GC bug.

## 7. Under disk pressure: safe order of operations

1. **Do not manually touch journal/index files.** Collect logs, JMX, and filesystem state.
2. Verify actual volume space and what is holding messages: queue pending/in-flight, durable subscriptions, DLQs, in-doubt transactions.
3. If disk full is imminent, relieve producer pressure via flow control/rate limiting or expand the volume per runbook; never delete records needed for recovery.
4. Clear backlogs **properly**: fix consumers, drain needed subscriptions, get owner sign-off to unsubscribe unneeded ones; recover XA via the transaction manager.
5. Allow the broker to run checkpoint/cleanup per policy; track journal segment count, store usage, and free disk.
6. Only after proving no valid references remain should you investigate config/performance tuning or contact support for your specific Classic version.

### 7.1 Actions never to use as a "quick fix"

- Deleting or renaming `db-N.log` because it looks "old."
- Deleting the KahaDB index alone to force rebuild without a verified recovery procedure.
- Unsubscribing a durable subscriber with an unknown owner.
- Arbitrarily rolling back/committing prepared XA branches without reconciling the coordinator.
- Repeatedly restarting the broker expecting stale references to vanish.
- Enabling unbounded archiving on the same filesystem and assuming space was saved.

If a store migration is necessary, use **clean broker shutdown, consistent store copying, and verified recovery testing**, never copying/deleting individual journal segments while the broker is writing.

## 8. Commonly misdiagnosed situations

| Symptom | Possible cause | How to verify |
|---|---|---|
| `QueueSize = 0`, journal still large | Offline durable topic, prepared XA, active file, cleanup hasn't run | Check durable subscribers, XA state, journal count/logs |
| `DequeueCount` rises yet disk doesn't shrink immediately | Segment still holds live records; awaiting checkpoint/cleanup | Monitor across multiple cycles; check in-flight and subscriptions |
| Large in-flight, small queue pending | Prefetch/consumers haven't committed or slow workers | Consumer state, ACK rate, DB/API latency |
| Inactive durable subscription grows steadily | Client never returns yet subscription keeps accumulating backlog | `ClientID`/`subName`/owner and pending age |
| Transaction manager crashed, broker restart didn't free journal | Prepared/in-doubt XA branch | Coordinator recovery logs/Xids |
| Disk full despite low broker `StorePercentUsage` | Other files/backups/archives or wrong volume measured | Filesystem free + actual store path |
| Short TTL yet store still balloons | Expired messages moved to DLQ, other copies, or cleanup pending | DLQ/expiry policy, archives/backups |
| All queues drained yet journal log count never hits 0 | Current active segment, index, and other destinations' data | Inspect whole broker, not just one queue |

### 8.1 TTL is not a physical delete command

Messages past `JMSExpiration` are no longer eligible for normal delivery, yet data may be forwarded to a DLQ depending on Classic's **`deadLetterStrategy/processExpired`**, or remain in journals/backups until cleanup. Setting producer TTL alone does not satisfy full data-deletion or retention requirements. Check **DLQ, expiry, and backup rotation**.

### 8.2 ACK compaction is an optimization, not a substitute for valid data removal

Some Classic versions offer **ACK compaction** to aid GC when ACK references pin old segments. This feature must be tested on your exact version and workload. If a durable subscription still needs pending messages or an XA branch remains prepared, ACK compaction **cannot remove the broker's storage responsibility**. Do not add advanced tuning merely upon seeing many `db-N.log` files; test in staging, measure I/O/GC, and keep a rollback path.

## 9. Verification exercises and checklist

### Scenario questions

1. A broker has `QueueSize=0` yet 20 GiB in KahaDB. There are two durable topic subscriptions inactive for 14 days. Which metrics and owner approvals must you gather before unsubscribing?
2. Why doesn't receiving and ACKing one message allow the broker to immediately delete part of `db-1.log`?
3. A consumer receives via `SESSION_TRANSACTED` and hangs on an HTTP call. What logical state is the message in, and what happens if the session drops?
4. An XA transaction completed `prepare` before the coordinator decided commit/rollback. Why is deleting the journal to "break the lock" wrong?
5. After draining a queue completely, the journal count hasn't changed in 10 seconds. List at least four possible causes other than "GC is broken."
6. In the lab, why must `durable-create` run before `topic-send` for the subscription to accumulate an offline backlog?
7. With `archiveDataLogs=true`, why might GC eligibility fail to increase free filesystem space?
8. Distinguish `checkpointInterval`, `cleanupInterval`, and `journalMaxFileLength`; which of the three directly identifies the owner of pending messages?

### Operational checklist

- [ ] Confirmed broker uses **ActiveMQ Classic KahaDB** with the exact directory/volume.
- [ ] Checked pending, in-flight, and dequeue counts; never relied on queue depth alone.
- [ ] Checked active/inactive durable topic subscriptions and backlogs per owner.
- [ ] Distinguished uncommitted local JMS transactions from prepared/in-doubt XA.
- [ ] Delegated unresolved XA branches to the appropriate transaction coordinator for recovery.
- [ ] Monitored journal segment counts, KahaDB size, store usage, and **filesystem free space**.
- [ ] Understood checkpoint/cleanup work per file and do not reclaim still-referenced messages.
- [ ] Have an approval process before unsubscribing durable subscriptions or purging DLQs.
- [ ] Never manually delete KahaDB journal/index files and never use restarts as a GC button.
- [ ] Ran the queue-hold, offline-durable, and uncommitted-send labs; recorded before/after metrics.

**Conclusion:** ActiveMQ Classic KahaDB reclaims journals by **eligible segments**, not by erasing individual message bytes the instant a consumer ACKs. **Un-ACKed messages, backlogged durable topic subscriptions, or unresolved transactions — especially prepared XA —** can retain data invisible on the main queue view. Proper diagnosis means **locating live references, resolving ACKs/subscriptions/transactions safely, and then observing checkpoint/cleanup** — never manually deleting journals to free disk.
