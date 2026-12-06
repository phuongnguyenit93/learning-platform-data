# MultiKahaDB and Partitioning Storage by Destination

> **Chapter:** Classic Storage  
> **Scope:** Apache ActiveMQ **Classic** with `KahaDB`/`MultiKahaDB` persistence adapters. Focuses on mapping **destination → store**, isolating the impact of backlogs on journal cleanup, `activemq.xml` configuration, JMS verification, and migration/operational considerations. This is **not** the storage mechanism of Artemis.

## 1. Problem: a backed-up queue pins data of other queues

Suppose a Classic broker serves:

- `orders.fast`: high message volume, but consumers usually process immediately.
- `reports.slow`: consumers may stop for many hours, accumulating a deep backlog.
- `orders.audit`: requires durable storage and recovery across broker restarts.

With a **single shared KahaDB store**, the journal contains data/metadata for multiple destinations. Even though `orders.fast` messages have already been consumed, the broker cannot arbitrarily delete a journal segment if it still holds live records or references needed for `reports.slow`. The consequence can be disk growth, delayed journal cleanup, and unrelated queues interfering with one another.

**MultiKahaDB** lets a Classic broker route *message storage* to **multiple KahaDB persistence adapters** based on destination — for example, one store per queue:

```mermaid
flowchart TB
    P["JMS producers"] --> B["ActiveMQ Classic Broker"]
    B --> R["MultiKahaDB\nFilteredPersistenceAdapters"]
    R -->|"orders.fast"| S1[("KahaDB store A\njournal + index")]
    R -->|"reports.slow"| S2[("KahaDB store B\njournal + index")]
    R -->|"orders.audit"| S3[("KahaDB store C\njournal + index")]
    S1 --> C1["Consumer fast"]
    S2 --> C2["Consumer slow"]
    S3 --> C3["Consumer audit"]
```

When `reports.slow` builds up a backlog, journal segments belonging to the **separate store of `orders.fast`** are not pinned merely by messages in the `reports.slow` store. This is **isolation of storage and journal cleanup lifecycles**, not creating new brokers or splitting a cluster.

**Critical limitation:** All stores still belong to **one broker process**, potentially sharing the same JVM, filesystem, disk, and aggregate quotas. MultiKahaDB does not automatically provide HA, replication, protection against single-disk failure, or guaranteed throughput increases.

## 2. At what layer does MultiKahaDB operate?

A message follows this logical path:

```text
Producer
   |
   v
Broker receives message
   |
   +-- Destination = orders.fast (queue)
   |      -> Matching queue filter
   |      -> KahaDB instance for orders.fast
   |
   +-- Destination = reports.slow (queue)
          -> Matching queue filter
          -> KahaDB instance for reports.slow
```

### 2.1. Components

| Component | Role | What **not** to misunderstand |
| --- | --- | --- |
| `<mKahaDB>` | Parent adapter managing multiple child persistence adapters | Not a separate broker or network transport |
| `<filteredPersistenceAdapters>` | List of destination mapping rules | Not a JMS selector filtering body/properties |
| `<filteredKahaDB queue="...">` | Selects a store by **queue name** matching pattern | Does not decide which consumer receives the message |
| `<filteredKahaDB topic="...">` | Selects a store for **topics** matching pattern | Does not turn a topic into a queue |
| `perDestination="true"` | Creates one child KahaDB per destination matching the rule | Does not mean one store per message or per consumer |
| Nested `<kahaDB>` | Template/configuration for child stores such as journal file size | Does not create independent storage directories if all instances erroneously point to the same path |

Standard KahaDB stores durable state using an **append-only journal** and an **index** to retrieve messages/queues. The journal spans multiple segments; the index requires consistent checkpoint/recovery. MultiKahaDB applies that same mechanism across **multiple child stores** instead of one global journal/index for all destinations.

### 2.2. Storage partitioning differs from routing partitioning

| Activity | Who decides? | How does MultiKahaDB affect it? |
| --- | --- | --- |
| Producer sends to queue `orders.fast` | JMS destination and Classic routing | Does not change the send path |
| Broker delivers message to consumer A/B | Queue, dispatch policy, prefetch, consumer | Does not change receive semantics |
| Broker persists message of `orders.fast` | Persistence adapter selected by filter | **Selects the child KahaDB store** |
| Broker moves poison message to `DLQ.orders.fast` | DeadLetterStrategy / destination policy | DLQ is a **different destination** and may map to a different store |
| Durable topic subscription retains offline messages | Topic/subscription and persistence | The corresponding topic store manages subscription data |

The last point is especially important: a topic with multiple durable subscribers **does not automatically create one KahaDB store per subscriber**. With `perDestination` enabled for topics, the boundary is the **topic destination** per filter, while subscription data remains tied to that same topic/store and can still affect journal reclamation speed.

## 3. Minimal configuration: one KahaDB store per queue and topic

Example configuration inside `<broker>` of `activemq.xml`, replacing the **active persistence adapter** with a MultiKahaDB adapter:

```xml
<persistenceAdapter>
    <mKahaDB directory="${activemq.data}/mKahaDB">
        <filteredPersistenceAdapters>
            <filteredKahaDB queue=">" perDestination="true">
                <persistenceAdapter>
                    <kahaDB journalMaxFileLength="32mb"/>
                </persistenceAdapter>
            </filteredKahaDB>

            <filteredKahaDB topic=">" perDestination="true">
                <persistenceAdapter>
                    <kahaDB journalMaxFileLength="32mb"/>
                </persistenceAdapter>
            </filteredKahaDB>
        </filteredPersistenceAdapters>
    </mKahaDB>
</persistenceAdapter>
```

**Notes:**

- `directory="${activemq.data}/mKahaDB"` is the **root directory** for MultiKahaDB. Ensure it resides on a persistent volume and the broker process has write permissions.
- `queue=">"` and `topic=">"` use ActiveMQ Classic's `>` wildcard to match all queues/topics respectively within the pattern scope.
- `perDestination="true"` causes each matching queue or topic to use its **own child KahaDB store**.
- `journalMaxFileLength="32mb"` limits the target size of **a single journal segment file**, **not** the maximum capacity of the queue or the total store.
- The snippet above is a **configuration excerpt**: preserve other broker configurations (connectors, destination policies, security, management) in the original file and ensure only **one** `<persistenceAdapter>` is active.

In per-destination mode, let MultiKahaDB automatically manage subdirectories per destination. **Do not hardcode the same `directory` across all child `<kahaDB>` elements**: stores must not arbitrarily share one set of journal/index files. Inspect the actual names/directories created by your Classic version instead of assuming exact subdirectory paths from examples.

### 3.1. Expected mapping

With the configuration above:

| Destination generating persistent messages | Type | Expected store |
| --- | --- | --- |
| `orders.fast` | Queue | Dedicated store for `orders.fast` |
| `reports.slow` | Queue | Dedicated store for `reports.slow` |
| `orders.audit` | Queue | Dedicated store for `orders.audit` |
| `events.orders` | Topic | Dedicated store for topic `events.orders` |
| `DLQ.orders.fast` | Queue | If it exists and matches `queue=">"`, gets its own store **for the DLQ** |

**Stores may be created lazily** when a destination actually uses persistence, depending on version and message path. Merely declaring a queue name in Java code is not enough proof that a child journal has been initialized and written to.

**Do not confuse queue name with directory name**: actual paths may be escaped/sanitized and contain internal metadata; cross-check configuration, broker startup logs, and store metrics to confirm the mapping.

## 4. When you do not want one store per queue: grouping by pattern

One store per destination isolates retention, but if you have thousands of short-lived queues or queue names dynamically generated per tenant/request, the number of journals/indexes can grow very large.

Another option is to **group multiple queues with similar operational characteristics into one store**, while keeping critical queues in separate stores:

```text
Queue                        Desired KahaDB store
orders.import                orders-group
orders.enrich                orders-group
billing.capture              billing-group
billing.refund               billing-group
logs.temporary               general / per-destination per policy
```

### 4.1. Example splitting two queue groups

This is an excerpt of queue rules. When applying it, you must **add mappings for other destinations** (especially topics and non-matching queues) and verify actual policy matching:

```xml
<filteredPersistenceAdapters>
    <!-- orders.* queues share one store. -->
    <filteredKahaDB queue="orders.>" perDestination="false">
        <persistenceAdapter>
            <kahaDB journalMaxFileLength="64mb"/>
        </persistenceAdapter>
    </filteredKahaDB>

    <!-- billing.* queues share another store. -->
    <filteredKahaDB queue="billing.>" perDestination="false">
        <persistenceAdapter>
            <kahaDB journalMaxFileLength="32mb"/>
        </persistenceAdapter>
    </filteredKahaDB>
</filteredPersistenceAdapters>
```

In a `perDestination="false"` rule, destinations **matching the same rule** share a single child persistence adapter. Sharing a store between `orders.import` and `orders.enrich` reduces store count, but a backlog on one queue can affect journal cleanup for the other queue **in that group**.

**Important note on fallback:** Do not deploy just this two-rule snippet to production when the broker has other queues/topics. You must include a fallback/default rule covering remaining destinations and test/verify the mapping. When configuring a broad rule like `queue=">"` alongside a narrow rule like `queue="orders.>"`, verify rule selection order/precedence for your version; do not assume the broad rule will not shadow the narrow one.

### 4.2. Choosing per-destination or grouped?

| Scenario | Configuration to consider | Why |
| --- | --- | --- |
| Few queues, sharply different backlogs | `perDestination="true"` | Prevents slow queues from pinning fast queues' journals |
| Many queues owned by same team and SLA, similar backlogs | Group by pattern | Reduces store/file handle count |
| Thousands of dynamic queues | Avoid indiscriminate per-destination | Too many stores increase overhead and complicate backup/recovery |
| One queue needs independent disk/cleanup visibility | Dedicated rule/store | Easier to isolate journal growth |
| Topic with many long-offline durable subscriptions | Consider dedicated topic store | Topic subscriber backlogs can still pin data in that topic's store |
| Virtual Topic with consumer queues | Check **actual physical queue names** | `Consumer.X.VirtualTopic.Y` is a queue; it may match queue rules, not topic rules |

There is no single optimal store split for every broker. The goal is to **isolate resources consumed by backlogs** while keeping store count operationally manageable.

## 5. Journal cleanup: what does MultiKahaDB solve and what doesn't it solve?

KahaDB uses journal segments and an index. A segment can only be cleaned up when its associated data/metadata is no longer needed for recovery. If a segment contains multiple destinations, a long-lived message can keep the segment ineligible for reclamation even when most other messages have been ACKed.

### Single-store case

```text
Journal segment J42 (single KahaDB)
  - orders.fast: M1  (ACKed)
  - orders.fast: M2  (ACKed)
  - reports.slow: N1 (un-ACKed)
  - orders.fast: M3  (ACKed)

N1 is still live -> J42 may not be cleaned up yet.
```

### Two-separate-stores case

```text
Store orders.fast:
  J1: M1, M2, M3 (ACKed) -> eligible for cleanup per KahaDB mechanism

Store reports.slow:
  J1: N1 (un-ACKed) -> must still be retained
```

This model illustrates journal lifecycle, **not** an exact byte-level description or every cleanup condition. KahaDB also has checkpoints/indexes, transaction metadata, and scheduler timing; files do not necessarily disappear the instant the final ACK is sent.

### Why MultiKahaDB does not automatically mean higher speed?

- **Can improve:** reduces the impact of another queue's backlog on file reclamation, helps isolate disk growth, and scopes recovery per store.
- **Can worsen:** each store has its own index/journal and checkpoint work, more files/handles, more complex startup/recovery, and more fragmented I/O.
- **Still shares resources:** disk space, IOPS, filesystem, JVM heap, broker store usage, thread scheduling, and HA topology can still be shared bottlenecks.
- **Does not change JMS semantics:** transactional send/receive, persistent delivery, DLQ, redelivery, and ordering remain governed by the broker/provider; it does not automatically guarantee "exactly once".

Consider both **the number of stores** and **the distribution of live messages across stores**, not just average message size.

## 6. Transactions can touch multiple stores

A transacted JMS session can send to multiple queues within the same broker:

```java
// session: javax.jms.Session in SESSION_TRANSACTED mode
MessageProducer producer = session.createProducer(null);
Queue fast = session.createQueue("orders.fast");
Queue slow = session.createQueue("reports.slow");

producer.send(fast, session.createTextMessage("fast-1"));
producer.send(slow, session.createTextMessage("slow-1"));
session.commit();
```

At the API level, that is **one local JMS transaction**. When MultiKahaDB places messages of the two destinations into two child stores, the broker must coordinate commit/recovery across multiple persistence adapters. This differs from a transaction touching only a single KahaDB store.

**Operational recommendations:**

1. Do not assume a transaction touching two stores is two independent transactions; observe and test according to the **JMS contract provided by your broker version**.
2. Test broker crash cases **before commit, during commit, and after commit** with multi-destination transactions.
3. Do not treat a JMS local transaction as atomic with an external business database; outbox/idempotency is still required if needed.
4. When backing up and restoring, preserve the **entire MultiKahaDB state**, including any root-level metadata/transaction coordination, not just a single queue store copy.

If the application does not fundamentally require atomicity across multiple queues, transactions can be organized per business flow to reduce multi-store dependencies; however, do not split transactions arbitrarily if doing so breaks business invariants.

## 7. Java JMS: generating load on two queues to verify store separation

Example for **ActiveMQ Classic 5.x**, using `javax.jms` and OpenWire. Do not use the Artemis `jakarta.jms` client for this code.

Maven dependency:

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>5.19.0</version>
</dependency>
```

Assume the Classic broker has persistence enabled and loads the MultiKahaDB XML from section 3. Run against a **test broker** and ensure the test queues contain no important data.

File `MultiKahaDbProducer.java`:

```java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

import org.apache.activemq.ActiveMQConnectionFactory;

public final class MultiKahaDbProducer {
    public static void main(String[] args) throws JMSException {
        String url = System.getenv("ACTIVEMQ_URL");
        if (url == null || url.isBlank()) {
            url = "tcp://localhost:61616";
        }

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue fast = session.createQueue("orders.fast");
                Queue slow = session.createQueue("reports.slow");
                MessageProducer producer = session.createProducer(null);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    // Batch 1: send and commit 30 messages to fast queue.
                    for (int i = 1; i <= 30; i++) {
                        TextMessage m =
                                session.createTextMessage("fast-" + i);
                        m.setStringProperty("eventId", "evt-fast-" + i);
                        producer.send(fast, m);
                    }
                    session.commit();

                    // Batch 2: build larger backlog on slow queue.
                    for (int i = 1; i <= 300; i++) {
                        TextMessage m =
                                session.createTextMessage("slow-" + i);
                        m.setStringProperty("eventId", "evt-slow-" + i);
                        producer.send(slow, m);
                    }
                    session.commit();

                    System.out.println("Committed 30 fast + 300 slow");
                } catch (JMSException failure) {
                    try {
                        session.rollback();
                    } catch (JMSException rollbackError) {
                        failure.addSuppressed(rollbackError);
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

**Explanation related to MultiKahaDB:**

- Both destinations remain ordinary JMS queues. Java needs no awareness of KahaDB paths; **the broker selects the store** based on `MultiKahaDB` filters.
- `DeliveryMode.PERSISTENT` and `session.commit()` ensure the example generates data requiring persistence. With `NON_PERSISTENT` or uncommitted sessions, inspecting journal directories may not reflect the intended test.
- Two `commit()` calls separate the transactions; the goal here is creating different backlogs, **not** testing cross-store atomicity. Testing that transaction type is addressed separately in section 6.
- Counts of 30/300 are small for verifying mapping and restart. Observing journal cleanup or paging requires larger **controlled** load, but do not raise counts arbitrarily on a production broker.

### 7.1. Consumer draining only the fast queue

File `DrainFastQueue.java`:

```java
import javax.jms.Connection;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;

import org.apache.activemq.ActiveMQConnectionFactory;

public final class DrainFastQueue {
    public static void main(String[] args) throws JMSException {
        ActiveMQConnectionFactory factory = new ActiveMQConnectionFactory(
                System.getenv().getOrDefault(
                        "ACTIVEMQ_URL", "tcp://localhost:61616"));

        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue fast = session.createQueue("orders.fast");
                MessageConsumer consumer = session.createConsumer(fast);
                try {
                    connection.start();
                    int count = 0;

                    while (true) {
                        Message m = consumer.receive(1000L);
                        if (m == null) {
                            break;
                        }

                        // Simulate successful processing then ACK via commit.
                        session.commit();
                        count++;
                    }
                    System.out.println("Drained fast messages: " + count);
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

Expected in a clean test environment: `orders.fast` backlog drops near `0`, while `reports.slow` retains around `300` messages because no consumer is attached. **Do not expect disk usage to drop immediately**: journal cleanup depends on checkpoint conditions and live records; use logs/metrics and monitor over multiple cycles.

### 7.2. Observing the store with evidence

After sending messages:

1. Check Classic broker logs during adapter initialization to confirm there are **child KahaDB instances corresponding to the used queues**.
2. Inspect the MultiKahaDB directory: there are **independent store directories**, each with its own journal/index. Do not edit, move, or delete files while the broker is running.
3. Use the Classic web console or JMX to check `QueueSize`, `EnqueueCount`, and `DequeueCount` of `orders.fast` and `reports.slow`.
4. After draining `orders.fast`, wait for appropriate cleanup cycles and compare disk growth across stores under controlled load.
5. Orderly restart the broker and confirm the `reports.slow` backlog can still be received, assuming persistence/storage is working properly.

An example verification table (**illustrative** figures):

| Point in time | `orders.fast` backlog | `reports.slow` backlog | What it proves |
| --- | ---: | ---: | --- |
| Before test | 0 | 0 | Clean environment |
| After producer | 30 | 300 | Both queues received data |
| After draining fast | 0 | 300 | Consumer only processed the fast queue |
| After broker restart | 0 | 300 | Slow persistent messages survived |
| After cleanup | 0 | 300 | Check logs/journals to evaluate reclamation *per store* |

**You cannot prove MultiKahaDB is partitioning properly from queue backlogs alone.** A single KahaDB configuration produces the exact same backlog counts. Evidence of partitioning is the **broker mapping/logs and child journals/indexes**.

## 8. Capacity, store count, and choosing sensible boundaries

If `N` destinations are assigned `perDestination=true`, the number of child stores can grow with the number of destinations that **actually require persistence**. Each store incurs metadata, index, journal segment, file descriptor, and checkpoint/recovery overhead.

| Scale | Main risk | Mitigation |
| --- | --- | --- |
| Few queues with vastly different backlogs | Cross-pinning journals if combined | Use separate stores for queues with distinct data lifecycles |
| Hundreds of stable queues | Per-store overhead, yet manageable | Benchmark recovery, file count, disk IOPS |
| Thousands of dynamic queues | Store, file handle, startup/backup explosion | Group by pattern, adjust queue naming/lifecycle |
| One very large queue | That queue's store can still grow unbounded | Retention, consumer capacity, disk alarms; MultiKahaDB does not cap size |
| Multiple stores on same disk | Disk full impacts the whole broker | Reserve capacity, limit producers, alert on whole volume |

**Capacity example** (rough estimate, not a broker formula):

```text
orders.fast   10 GiB backlog
reports.slow  80 GiB backlog
audit.events  15 GiB backlog
+ journal/index overhead + recovery headroom

Total storage must still accommodate all stores + growth.
Splitting with MultiKahaDB does not make reports.slow's 80 GiB "disappear".
```

`journalMaxFileLength="32mb"` only controls how journal files are split; lowering this value does not guarantee reduced total disk usage, and too many small segments can increase metadata/recovery overhead.

### Metrics to monitor

- Broker `StorePercentUsage` / total free disk and storage growth rate.
- Number of existing child stores, directory/file descriptor counts, and startup duration.
- Queue backlog, dequeue rate, oldest message age, and offline durable subscriber count.
- KahaDB journal files per store, checkpoint/cleanup latency, and I/O errors.
- Full restart duration and ability to re-receive persistent messages.
- Divergence between producer and consumer rates; MultiKahaDB does not replace backpressure.

**Separating directories does not imply independent access permissions or quotas.** File permissions still follow the broker service account; JMS permissions follow the security plugin/policy. Never let different broker instances open the same active KahaDB directory simultaneously.

## 9. Migrating from single KahaDB to MultiKahaDB: avoiding an "empty broker" after restart

Suppose a broker is currently running:

```xml
<persistenceAdapter>
    <kahaDB directory="${activemq.data}/kahadb"/>
</persistenceAdapter>
```

And you change it directly to:

```xml
<persistenceAdapter>
    <mKahaDB directory="${activemq.data}/mKahaDB">
        <!-- filteredPersistenceAdapters... -->
    </mKahaDB>
</persistenceAdapter>
```

**Do not assume** MultiKahaDB will automatically read, split, and migrate historical data from the single KahaDB directory. The two storage layouts differ; the broker may start with new stores **containing none of the old backlog**, even though the old KahaDB files still sit on disk.

### Safe cutover procedure

1. **Inventory:** measure queue depths, durable subscriptions, unprocessed persistent messages, journal size, and open transactions. Identify which sources can replay/outbox.
2. **Freeze topology:** stop producers or divert ingress, drain drainable queues. Do not promise "drain everything" for queues holding offline data; create a concrete data migration list.
3. **Consistent backup:** stop the broker or use a supported snapshot method to preserve a complete, consistent snapshot of the **old store**.
4. **Plan migration:** use a tool/message-transfer path supported for your Classic version, or a controlled replay from a durable source. Never manually copy individual `db-*.log` or index files into new stores.
5. **Configure new MultiKahaDB:** distinct directory, proper filesystem permissions, mappings covering **every** queue/topic needing persistence, plus monitoring/backups for all child stores.
6. **Verify data:** compare message counts, business IDs, durable subscriptions, and selectors; you may need to accept duplicate deliveries and apply idempotency during replay.
7. **Canary/restart:** send/receive new messages, orderly restart the broker, and confirm backlog and child journals exist under the expected mapping.
8. **Rollback plan:** keep the old backup intact until sign-off; do not allow producers to write to both the old and new stores simultaneously without a sync/reconciliation mechanism.

Never open **two brokers** simultaneously pointing to the same KahaDB/MultiKahaDB directory. The store lock file is a safeguard, not a solution for sharing storage across active-active brokers.

### Backup/restore after adopting MultiKahaDB

- Back up **the entire MultiKahaDB root directory and all child stores**, along with transaction/recovery coordination metadata if present; do not grab only the largest queue store.
- Prefer a clean broker shutdown or a consistent filesystem snapshot following a supported procedure; copying changing journal files may not yield a valid restore point.
- Restore with a compatible broker version and mapping configuration; verify directory permissions, mount paths, and capacity.
- Test restoring into an **isolated** environment and consume a test message; do not treat "backup copy succeeded" as tested recovery.
- When changing `perDestination` or grouping patterns again, treat it as a **data layout change**, not a harmless tuning option.

## 10. Configuration and operational pitfalls

| Symptom | Likely cause | Check step |
| --- | --- | --- |
| After changing `kahaDB` → `mKahaDB`, broker shows empty queues | Old data was not migrated to new stores | Keep old store, review migration/restore plan |
| MultiKahaDB still has only one journal store | Rule lacks `perDestination`, uses a grouped pattern, or has no persistent messages yet | Inspect effective XML, startup logs, child store directories |
| Slow queue still pins fast queue's journal | Both queues match the **same** filtered store | Check filter mapping and `perDestination` |
| DLQ creates unexpected extra stores | DLQ is a separate queue matching `queue=">"` | Manage DLQ lifecycle and monitor store count |
| Thousands of subdirectories appear | Per-destination on dynamic queues | Group queues, clean up destinations safely |
| Store folder names look unreadable | Classic generates/escapes internal path names | Do not guess directory names; check broker logs/metadata |
| Disk does not drop right after ACK | Checkpoint/cleanup criteria not met yet, live messages/references remain | Monitor journals across multiple cycles, do not delete manually |
| Broker takes very long to restart | Many child stores, large index/journal recovery | Measure startup, reduce store cardinality, benchmark disk |
| Producer blocks despite small queue backlog | Total disk/store usage or broker flow control hit threshold | Check broker/volume usage, not just one queue |
| Offline durable topic pins journal | Subscriber has not received valid messages | Check durable subscriber backlog/topic store |
| Two-queue transaction fails on crash | Multi-store transaction needing verified recovery | Test crash around commit, keep full snapshot for recovery |
| Another broker fails to open store directory | KahaDB lock or another broker already using it | Do not share writable stores across broker instances |

## 11. Partitioning and cleanup verification lab

**Preparation:** ActiveMQ Classic test instance with dedicated disk/backup, OpenWire client, two queues `orders.fast` and `reports.slow`; do not operate on production data.

### Lab A — Evidence of separate stores

1. Enable `mKahaDB` XML with `perDestination=true` for queues and topics, restart test broker.
2. Run `MultiKahaDbProducer`, record 30/300 message counts.
3. Identify two separate child stores via **startup logs + journal/index directories**, not folder names alone.
4. Cleanly stop the broker, restart it, and verify the 30/300 persistent messages are still recognized.
5. Run `DrainFastQueue`, confirm fast backlog drops while slow stays intact.

**PASS** if store mappings are separate, backlog survives restart, and the fast consumer does not consume slow messages. Do not conclude pass merely from the existence of two empty directories.

### Lab B — Comparing cleanup when one queue has a backlog

1. In an isolated test environment, configure **single KahaDB**; send interleaved traffic to fast/slow with recorded payload and rate.
2. Drain fast while leaving slow with no consumer; observe total journal size and reclaimable segments after checkpoints.
3. Repeat with **per-destination MultiKahaDB**, keeping workload/TTL/ack mode identical.
4. Measure **journal files per store** and cleanup speed after supported cycles. Compare total disk, CPU, IOPS, heap, and startup/recovery duration.
5. If results do not improve, check whether the workload actually creates segments pinned by live messages in the single store; MultiKahaDB does not provide large gains for every data distribution.

**PASS** when it is proven that `reports.slow` backlog does not pin the journal **of the `orders.fast` store**; total disk is not required to always be smaller because MultiKahaDB has overhead.

### Lab C — Queue grouping and mapping verification

1. Switch to a grouping policy `orders.>` and `billing.>` on a test broker with **properly handled/migrated data**.
2. Send to `orders.import`, `orders.enrich`, and `billing.capture`.
3. Confirm the two `orders` queues share the intended store and `billing` resides in a different store.
4. Send to a queue **outside those patterns**; verify an appropriate fallback exists instead of message errors or unwanted stores appearing.
5. Add a DLQ destination and a topic durable subscription; verify the corresponding queue/topic rules.

### Self-check questions

1. **Does MultiKahaDB partition messages by consumer or by destination?** — By **destination** matching a filter; multiple destinations can be grouped into the same store.
2. **Does `perDestination=true` on queues create a separate store per message?** — No, per matching queue destination.
3. **Why can a queue A backlog pin queue B's journal when using a single shared KahaDB?** — Journal segments can still contain references to live messages of A.
4. **Does `journalMaxFileLength=32mb` cap a queue at 32 MB maximum?** — No; it only tunes the size of one journal file.
5. **Does splitting stores prevent disk full if all stores share the same volume?** — No.
6. **Does switching single KahaDB to MultiKahaDB automatically migrate backlogs?** — Never assume so; a verified migration/restore plan is required.
7. **Is a durable topic subscription equivalent to one store per subscriber?** — No; per-destination stores operate at the topic level.
8. **Is a DLQ queue stored inside the original queue's store?** — Not automatically; it is a separate destination, mapped by filters.
9. **Why back up the entire root directory rather than one child store?** — Consistent state across all stores and recovery coordination info are required.
10. **What is the primary value of MultiKahaDB?** — Separating journal/index lifecycles by destination/group to reduce cross-cleanup interference and isolate operations.

## 12. MultiKahaDB deployment checklist

- [ ] Identified which destinations have distinct backlogs/retentions needing separate stores.
- [ ] Distinguished **single KahaDB** from **mKahaDB with filtered persistence adapters**.
- [ ] Configured queue/topic filters covering actual destinations; verified fallback.
- [ ] Enabled `perDestination=true` only when store cardinality is manageable.
- [ ] Did not hardcode the same journal path across multiple child KahaDB stores.
- [ ] Understood `journalMaxFileLength` is not the maximum queue capacity.
- [ ] Tested persistent producer + commit + broker restart + consumer ACK.
- [ ] Observed store mapping, journal cleanup, checkpoint/recovery, IOPS, and file counts.
- [ ] Tested multi-queue/multi-store transactions if the application depends on such atomicity.
- [ ] Have consistent backups and a restore procedure for **all stores + metadata**.
- [ ] If migrating from single KahaDB, have a migration and rollback plan; **do not** treat editing XML as data migration.
- [ ] Allocated disk capacity and store usage alerts at broker/volume level.
- [ ] Did not confuse MultiKahaDB with clustering, replication, HA, or Artemis storage mechanisms.

## References

- [Apache ActiveMQ Classic — Multi KahaDB Persistence Adapter](https://activemq.apache.org/components/classic/documentation/multi-kahadb-persistence-adapter): configuring `mKahaDB`, `filteredKahaDB`, and destination partitioning.
- [Apache ActiveMQ Classic — KahaDB](https://activemq.apache.org/components/classic/documentation/kahadb): journal/index and persistence options.
- [Apache ActiveMQ Classic — Persistence](https://activemq.apache.org/components/classic/documentation/persistence): scope and selection of persistence adapters.
- [Apache ActiveMQ Classic — Per Destination Policies](https://activemq.apache.org/components/classic/documentation/per-destination-policies): distinguishing destination policies/routing from persistence filters.
