# Reconciling Persistent Data and In-Flight Work After Broker Switchover

> **Chapter:** High Availability  
> **Scope:** ActiveMQ Classic and Apache Artemis when a broker stops operating, the standby broker assumes the active role, and JMS clients reconnect. This lesson focuses on **reconciling durably persisted messages, messages currently dispatched but unacknowledged, and transactions awaiting outcomes**. Java examples use Java 17, `jakarta.jms`, Classic 6.x or Artemis 2.57.x. Do not treat a successful reconnect as proof of zero data loss or zero duplicates.

## 1. Why Comparing Two `QueueSize` Numbers Is Insufficient

A consumer receives `OrderPaid` from queue `ha.reconcile.lab`, writes an inventory update, and then the primary broker stops right as the consumer prepares to call `commit()`. Once the backup becomes active, that message may reappear in the queue, or be absent if the commit applied before the primary lost connectivity. Looking solely at queue depth rising or falling, you **cannot conclude whether processing was missed or duplicated**.

```text
                  Before failover                          After failover

Publisher           Primary                            Active backup
   │                   │                                     │
   ├── persistent SEND─▶│  journal/store record              │
   │◀── send/commit ACK─┤                                     │
   │                   │ ── shared-store or replication ────▶│
   │                   │                                     │
Consumer             │                                     │
   │◀── delivery ──────┤                                     │
   ├── local processing│                                     │
   ├── ACK/commit ── X │              failover               │
   │                   X                                     │
   └── reconnect ───────────────────────────────────────────▶│
                                         persistent data recovered;
                                         session/in-flight rebuilt
```

To assess accurately, **track every event via an immutable business ID** and separate:

1. **Physical existence:** were messages/ACKs/transactions durably written to the persistence store or HA replica per the topology's guarantees?
2. **JMS state:** is the message pending, scheduled, paged, dispatched yet un-ACKed, ACKed/committed, or moved to DLQ/expiry?
3. **Business outcome:** did the consumer actually finish its external side effect; it may have committed the DB while the broker never received the ACK.

The goal is **zero loss of durably confirmed events, zero unintended duplicate business effects, and explicit identification of uncertain items**. This is a data reconciliation problem, not merely measuring downtime.

## 2. Guarantee Boundaries of Each HA Topology

### 2.1. Artemis: Shared-Store and Replication

| Component | Shared-Store Primary/Backup | Replication Primary/Backup |
|---|---|---|
| Data source | Both brokers use the **same** data directory on a shared filesystem | Each broker uses its **own data directory**, synced over the network |
| Required data | Message journal, bindings, paging, large-message files on shared store | Durable data **successfully synchronized** from primary to backup |
| When backup may activate | After acquiring shared-store ownership/lock | After HA pairing and **initial synchronization complete**, then activation per quorum/lock policy |
| Critical risks | Exclusive lock/fencing, filesystem consistency, volume disconnect | Lag/incomplete sync, quorum/split-brain, picking stale copy on failback |
| Copies live sessions? | **No** | **No** |

Per Artemis guidance, **only message data written to storage** has a basis to survive failover; in-flight sends/ACKs not yet flushed to storage are not automatically preserved simply because a client sets `ha=true`. With replication, an **unsynchronized** backup is not a ready 1:1 comparison copy. Before fault injection, record that the **backup is paired and synchronized**, not merely process "running".

Artemis `broker.xml` fragments to identify HA type, **not a complete HA config** (cluster connections, connectors, volumes, quorum/fencing must be designed separately):

```xml
<!-- Primary in SHARED-STORE topology: inside existing <core>. -->
<ha-policy>
    <shared-store>
        <primary/>
    </shared-store>
</ha-policy>
```

```xml
<!-- Matching backup, on ANOTHER broker instance. -->
<ha-policy>
    <shared-store>
        <backup/>
    </shared-store>
</ha-policy>
```

With **replication** instead of shared-store, the topology uses `<ha-policy><replication><primary>...` and `<backup>...` with matching group/coordination settings. Never apply shared-store config onto two independent data directories expecting messages to replicate automatically. When the old primary returns, **never** force it active on its stale journal/copy without a valid failback/sync workflow.

### 2.2. Classic: Shared KahaDB/JDBC; Do Not Confuse Network of Brokers with an HA Store

In Classic, master/slave models typically use **shared filesystem/KahaDB** or a **shared JDBC database** with exclusive locking. The backup takes the lock when the primary stops and opens its client connector; data comes from the **same persistence store**. A network connector linking two active brokers **does not automatically create a full replica of every queue and in-flight transaction**.

Classic shared-store example, excerpt inside `conf/activemq.xml` of a properly operated HA broker:

```xml
<persistenceAdapter>
    <kahaDB directory="/shared/activemq/kahadb"/>
</persistenceAdapter>
```

Both primary and standby point to the proper shared store directory **only when the filesystem supports stable exclusive locking**; never allow two active brokers to write to the same KahaDB concurrently. For JDBC master/slave, verify the shared database/lock rather than comparing KahaDB journals across nodes that do not share data.

**Classic Failover Transport** switches client endpoints automatically, **without replacing an HA storage mechanism**:

```java
import org.apache.activemq.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory = new ActiveMQConnectionFactory(
    "failover:(tcp://classic-primary:61616,tcp://classic-backup:61616)" +
    "?randomize=false&timeout=5000");
```

Per Classic docs, failover transport tracks/replays transactions within protocol limits. If a commit happens right inside a network-drop window, the client may receive `TransactionRolledBackException`, yet **you must never rely on a `"reconnect success"` log line to claim every ACK or external side effect ran exactly once**.

## 3. State Classification at Broker Cutover Time

| Failure Window | Known Before Failover | Observable After Failover | How to Reconcile |
|---|---|---|---|
| **A. Not yet sent** | Producer has not called `send` | No message from that attempt | Check outbox/event source |
| **B. Sent and durably confirmed** | Broker confirmed `send` or `commit` per chosen durability mode | Un-ACKed messages have basis to recover | Look up `eventId` in queue, DLQ, expiry, or processing ledger |
| **C. Send awaiting reply** | Socket dropped mid-`send`/`commit` | Broker may or may not have received/persisted | Record `IN_DOUBT`; never conclude "unsent" |
| **D. Dispatched, un-ACKed/uncommitted** | Consumer holds message in Session | May **redeliver** from storage after session loss | Attach `eventId`, read `JMSXDeliveryCount`/broker metrics |
| **E. ACK/commit in flight** | Client lacks transaction confirmation | Message may still exist or be removed from queue | Inspect commit logs, queue, and **business ledger** |
| **F. Consumer updated DB yet missed JMS commit** | External side effect may already be done | Message may redeliver | Consumer must be idempotent on `(consumerGroup,eventId)` |
| **G. Non-persistent/unflushed** | No durable storage commitment | May be lost | Exclude from "guaranteed survival" set |
| **H. Prepared XA** | Transaction belongs to distributed TM | May need recovery/heuristic handling | Use XA/JTA recovery; **never** manually replay arbitrarily |

**Core point:** `PERSISTENT` + durable queue + working store + send/commit confirmation means something very different from `NON_PERSISTENT` or asynchronous sends lacking broker confirmation. A successful `receive()` **does not mean the message is durably ACKed**. For transacted consumers, the decisive boundary is `commit()`.

### A Typical Timeline

```text
T0  Producer: sends persistent eventId=pay-714, commit() returns OK
T1  Consumer: receives pay-714, not yet committed/ACKed
T2  Consumer: updates external system, result succeeded
T3  Primary dies before consumer commits JMS
T4  Backup active; new consumer may receive pay-714 again
T5  Idempotency ledger detects pay-714 already processed, skips side effect
T6  Consumer commits/ACKs to finish handling redelivered message
```

At T4, **the message reappearing is correct recovery behavior**, not automatically a producer duplicate. Duplicates in **message delivery** are acceptable; what must be prevented is duplicate **business effects** at T5.

## 4. Why Counts Can Differ After Failover Without Data Loss

For a queue with multiple consumers, some messages are **in-delivery**. After failover, old sessions are torn down and the broker returns those messages to pending or scheduled-for-redelivery; hence:

- `deliveringCount` / `InFlightCount` can drop to 0 when sessions are destroyed.
- Pending message count can rise correspondingly, even though **total un-ACKed data is unchanged**.
- Messages successfully ACKed/committed right before the failure disappear from the source queue normally.
- DLQs, expiry, scheduled messages, paging, selectors, and message groups alter observed shapes.
- Historical enqueue/dequeue counters can reset on broker restart; they are **not a persistent ledger**.

### Reading Metrics by Exact Name

| Observation | Classic (JMX Queue Destination) | Artemis (`QueueControl`/Metrics) |
|---|---|---|
| Un-ACKed / queued message count | `QueueSize` | `messageCount` |
| Dispatched yet un-ACKed | `InFlightCount` | `deliveringCount` |
| Total added to queue since counter start | `EnqueueCount` | `messagesAdded` |
| Successfully ACKed in stats window | `DequeueCount` | `messagesAcknowledged` |
| Expired / dropped per policy | `ExpiredCount` + DLQ | `messagesExpired`, `messagesKilled` + expiry/DLQ queues |
| Scheduled/redelivery messages | Corresponding broker scheduler/JMX | `scheduledCount`/`scheduledMessageCount` per API/metrics |

**Never add and subtract blindly.** Classic `QueueSize` includes un-ACKed messages in the store; Artemis `messageCount` includes scheduled, paged, **and in-delivery messages**. Thus `messageCount + deliveringCount` in Artemis **double-counts** in-delivery messages. Counters like `EnqueueCount` typically track since broker creation/reset, not a consistent transactional snapshot across two nodes.

An easy example (queue with **no other consumers**, no DLQ/expiry during measurement):

| Milestone | Total Un-ACKed | In-Flight | Pending Remainder (Illustrative) |
|---|---:|---:|---:|
| Before failover | 100 | 12 | 88 |
| After failover, old sessions destroyed | 100 | 0 | 100 |
| After 5 transactions succeed | 95 | 0 | 95 |

Do not declare "backup gained 12 duplicate messages" simply because pending jumped from 88 to 100. Those are simply the 12 messages **returning from in-flight**.

## 5. Reconciling by Event ID: Three Sources of Evidence

To verify confirmed messages and incomplete work, you need an **event ID independent of the JMS provider**. `JMSMessageID` aids tracing, yet can change when an event is recreated/resent by a producer; derive `eventId` from the business source, persist it durably, and keep it invariant across retries.

| Evidence Source | Data Needed | What It Does **Not** Prove |
|---|---|---|
| **Producer outbox/ledger** | `eventId`, `batchId`, created time, `sendStatus=CONFIRMED/IN_DOUBT`, publish time | `CONFIRMED` does not prove a consumer processed it |
| **Broker queue/management** | Queue/address, message count, in-flight, scheduled, DLQ/expiry, `eventId` metadata | A browse is not a global snapshot and can miss in-flight messages |
| **Consumer business ledger** | Unique `(consumerGroup,eventId)`, side-effect commit time, outcome | Does not itself tell if the message remains pending on the broker |

Reconcile **per `eventId`**, never solely by message totals:

```text
eventId       Producer ledger        Broker/queue state         Business ledger        Decision
------------------------------------------------------------------------------------------------
pay-711       CONFIRMED              pending                   absent                 resume consuming
pay-712       CONFIRMED              redelivered/in-flight     COMMITTED              ACK again, do not double-process
pay-713       IN_DOUBT               pending                   absent                 do not resend blindly
pay-714       CONFIRMED              not in source             COMMITTED              reconciliation complete
pay-715       CONFIRMED              not in source             absent                 investigate DLQ/expiry/routing
```

**`IN_DOUBT` is a client knowledge state**, not a special physical queue. The message might or might not be on the broker. When send outcome cannot be proven, retries must keep the **same `eventId`** with deduplication; on Artemis you can use duplicate detection `_AMQ_DUPL_ID` (bounded by per-address cache), and consumers must still be idempotent.

### The "Balance" Principle Once the System Is Quiescent

Only after **stopping producers, clearing old in-flight sessions, and pausing consumers** in a lab environment can you assemble a relatively stable state set:

```text
Set of event IDs from outbox confirmed/under-investigation
     |
     +--> processed successfully (consumer ledger)
     +--> still waiting in source queue
     +--> moved to DLQ or intentionally expired
     +--> scheduled/redistributed/paged or newly in-flight
     +--> unreconciled ==> INVESTIGATE
```

Branches **do not automatically form a clean disjoint partition**: an event can appear in both queue and ledger if the side effect committed before JMS ACK; an event can also exist as two physical messages if the producer retried. When counting, separate **unique `eventId` count** from **occurrence count** of the same `eventId`.

### DB Reconciliation Query Does Not Replace Broker Inspection

Suppose `outbox_events` stores all source events and `processed_events` has unique key `(consumer_group,event_id)`:

```sql
-- PostgreSQL: list source events lacking proof of consumer completion.
SELECT o.event_id, o.send_status, o.created_at
FROM outbox_events AS o
LEFT JOIN processed_events AS p
  ON p.event_id = o.event_id
 AND p.consumer_group = 'billing'
WHERE o.batch_id = :batch_id
  AND p.event_id IS NULL
ORDER BY o.created_at, o.event_id;
```

The output is a **list to reconcile against the broker/DLQ**, not a list of guaranteed losses. When side effects reside in a different system from the local DB, use the target system's idempotency keys/confirmation logs.

## 6. Safe Reconciliation Runbook Before and After Failover

### W0 — Confirm Exact HA Type and Storage

1. Record broker product/version, `brokerName`/node ID, HA type, current active/passive, datasource or volume mount, journal/bindings/paging/large messages, UTC time.
2. **Artemis replication:** start primary-loss tests only once the backup is **synchronized**. Check pairing/activation/quorum logs; if unsynced, stop and classify `NOT_READY`.
3. **Artemis shared store / Classic shared KahaDB:** verify **one owner** of the store/lock and matching storage paths on both nodes; never manually start two actives.
4. Record client URI/failover policy and persistence/durable/sync config. **Never** treat a cluster of two active brokers as standby HA without matching data protection.

### W1 — Establish Pre-Failure Baseline (T0)

On a **lab queue**, seed a batch of `PERSISTENT` messages, commit cleanly, and save the `eventId` manifest. Capture:

- Confirmed sent event ID list and unique count;
- Queue size, delivering/in-flight, scheduled, DLQ/expiry counts, and consumer count;
- Startup/synchronization logs from both nodes;
- Committed consumer ledger entries and count of messages currently processing yet uncommitted.

**Do not** run a destructive browse/ack tool while gathering baseline. When using `QueueBrowser`/JMX, scope by batch/selector; pause other consumers to minimize races.

### W2 — Execute Controlled Broker Switchover

In an approved staging environment, let a consumer receive **one message** in a transacted Session and **leave it uncommitted**. Then trigger primary loss per the planned HA scenario (management-forced failover or lab-only fault injection).

Record:

- Timestamps of primary losing active, backup activating, and client reconnecting;
- Exceptions from `send`/`commit`, especially `TransactionRolledBackException` or lost-reply errors;
- In-flight `eventId`; do not mix it with never-sent messages;
- Any replication/quorum/lock errors.

Never run `kill -9` or tamper with storage on production brokers. In Artemis, graceful shutdown **does not automatically** activate the backup in all shared-store configs (`failover-on-shutdown` may be `false`), so pick a trigger aligned with the test case.

### W3 — Post-Failover: Observe Without Destroying Data

1. Confirm **one active broker only** and that the backup actually activated via HA, not an independent broker with a same-named queue.
2. Before letting multiple consumers resume, capture metrics on the **new active broker** and use `QueueBrowser`/management to locate the batch's `eventId`s.
3. Reconcile `COMMIT_CONFIRMED` persistent messages against the outbox source; identify IDs that may have ACKed, moved to DLQ/expiry, or require investigation.
4. Reconcile the pre-switch in-flight event: it may now be pending, redelivered, or ACKed pre-failure. `JMSXDeliveryCount` is a supporting signal, **not absolute proof** across every crash/topology.
5. Only after preliminary results are recorded, resume consumers/producers per procedure, preserving `eventId` and idempotency.

### W4 — Conclude with Business Outcomes

For each `eventId` in the manifest, record outcomes using this template:

```text
runId:
broker product/version, HA mode, oldActive/newActive, storage identity:
backup synchronized before fault?:
eventId, JMSMessageID (if any):
producerStatus: CONFIRMED | IN_DOUBT:
before: sourceQueue / delivering / DLQ / consumerLedger:
after:  sourceQueue / delivering / DLQ / consumerLedger:
observed redeliveryCount:
business effect count (unique eventId):
decision: OK_PENDING | OK_PROCESSED | QUARANTINED | IN_DOUBT | INVESTIGATE:
evidence timestamps and broker logs:
```

**Pass does not mean queue count equals pre-failover count**: messages may have been validly processed/ACKed. Pass means **every event in the expected set has a verified explanation and evidence**, zero unprevented duplicate side effects occurred, and zero confirmed IDs are missing without a valid trace.

## 7. Java/JMS Lab: Seed, Hold One In-Flight Message, Browse, and ACK Post-Failover

The exercise uses a **dedicated queue with zero production data**: `ha.reconcile.lab`. Set `PERSISTENT` and durable queue. Read `BROKER_URL`, `BROKER_USER`, `BROKER_PASSWORD` from environment variables; never put passwords in source or command lines. The lab uses Artemis Core first; switching the provider to Classic is shown in section 7.4.

### 7.1. Provisioning the Lab Queue

In Artemis `broker.xml`, add **one fragment** inside existing `<addresses>` on the HA-managed broker config:

```xml
<address name="ha.reconcile.lab">
    <anycast>
        <queue name="ha.reconcile.lab"/>
    </anycast>
</address>
```

This is a durable-by-default ANYCAST queue when explicitly configured. If using Classic, add inside existing `<destinations>`:

```xml
<queue physicalName="ha.reconcile.lab"/>
```

Never deploy a fresh broker config omitting active security, HA, or persistence elements. Test only once primary/backup sit in the **same HA topology**, backup is ready, and the queue exists before seeding.

### 7.2. Maven Dependency and Execution Rules

For Artemis 2.57.x / Java 17:

```xml
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.57.0</version>
</dependency>
```

Create `HaReconcileLab.java`:

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.JMSRuntimeException;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.QueueBrowser;
import jakarta.jms.TextMessage;
import jakarta.jms.TransactionRolledBackRuntimeException;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Enumeration;
import java.util.List;

public final class HaReconcileLab {
    private static final String QUEUE = "ha.reconcile.lab";

    static String env(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing environment: " + key);
        }
        return value;
    }

    static String eventId(String batch, int index) {
        if (!batch.matches("[A-Za-z0-9_-]{1,64}") || index < 1) {
            throw new IllegalArgumentException("Invalid batch/index");
        }
        return batch + "-" + index;
    }

    static void seed(ConnectionFactory cf, String user, String password,
                     String batch, int count) throws Exception {
        if (count < 1 || count > 100) {
            throw new IllegalArgumentException("Lab limit: 1..100");
        }
        try (JMSContext tx = cf.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue queue = tx.createQueue(QUEUE);
            JMSProducer producer = tx.createProducer()
                .setDeliveryMode(DeliveryMode.PERSISTENT);
            for (int i = 1; i <= count; i++) {
                String id = eventId(batch, i);
                TextMessage m = tx.createTextMessage("DATA-" + id);
                m.setStringProperty("batchId", batch);
                m.setStringProperty("eventId", id);
                producer.send(queue, m);
            }
            // Mark batch confirmed only once commit returns OK.
            tx.commit();
            System.out.println("SEED_COMMIT_CONFIRMED batch=" + batch
                + " count=" + count);
        }
    }

    static void browse(ConnectionFactory cf, String user, String password,
                       String batch) throws Exception {
        eventId(batch, 1); // validate input used in JMS selector
        try (JMSContext ctx = cf.createContext(user, password)) {
            Queue queue = ctx.createQueue(QUEUE);
            QueueBrowser browser = ctx.createBrowser(
                queue, "batchId = '" + batch + "'");
            try {
                List<String> ids = new ArrayList<>();
                Enumeration<?> entries = browser.getEnumeration();
                while (entries.hasMoreElements()) {
                    Message m = (Message) entries.nextElement();
                    ids.add(m.getStringProperty("eventId"));
                }
                Collections.sort(ids);
                System.out.println("BROWSE_VISIBLE batch=" + batch
                    + " ids=" + ids);
            } finally {
                browser.close();
            }
        }
    }

    static void receive(ConnectionFactory cf, String user, String password,
                        String batch, int index, boolean hold)
                        throws Exception {
        String id = eventId(batch, index);
        try (JMSContext tx = cf.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue queue = tx.createQueue(QUEUE);
            String selector = "eventId = '" + id + "'";
            Message m = tx.createConsumer(queue, selector).receive(15_000L);
            if (m == null) {
                throw new IllegalStateException("No message for " + id);
            }
            int deliveries = m.propertyExists("JMSXDeliveryCount")
                ? m.getIntProperty("JMSXDeliveryCount") : -1;
            System.out.printf("RECEIVED_UNCOMMITTED id=%s jmsId=%s count=%d%n",
                id, m.getJMSMessageID(), deliveries);

            if (hold) {
                System.out.println(
                    "HOLD: failover primary in LAB, then press ENTER");
                System.in.read(); // intentionally hold tx uncommitted
            }
            try {
                tx.commit();
                System.out.println("CONSUME_COMMIT_CONFIRMED id=" + id);
            } catch (TransactionRolledBackRuntimeException rolledBack) {
                System.out.println("TX_ROLLED_BACK_CONFIRMED id=" + id);
                throw rolledBack;
            } catch (JMSRuntimeException uncertain) {
                System.out.println("TX_COMMIT_IN_DOUBT id=" + id);
                throw uncertain;
            }
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            throw new IllegalArgumentException(
                "Use seed|browse|hold|consume <batch> [countOrIndex]");
        }
        String url = env("BROKER_URL");
        String user = env("BROKER_USER");
        String password = env("BROKER_PASSWORD");
        String batch = args[1];

        ActiveMQConnectionFactory cf = new ActiveMQConnectionFactory(url);
        try {
            switch (args[0]) {
                case "seed" -> {
                    if (args.length != 3) throw new IllegalArgumentException();
                    seed(cf, user, password, batch, Integer.parseInt(args[2]));
                }
                case "browse" -> {
                    if (args.length != 2) throw new IllegalArgumentException();
                    browse(cf, user, password, batch);
                }
                case "hold", "consume" -> {
                    if (args.length != 3) throw new IllegalArgumentException();
                    receive(cf, user, password, batch,
                        Integer.parseInt(args[2]), args[0].equals("hold"));
                }
                default -> throw new IllegalArgumentException("Unknown command");
            }
        } finally {
            cf.close();
        }
    }
}
```

**This code intentionally limits side effects:** `seed` sends at most 100 lab messages in one JMS transaction; `browse` uses `QueueBrowser`, **without consuming**; `hold` leaves one message uncommitted in-flight; `consume` commits one message upon receipt. There is no real DB side effect and it does not prove business exactly-once. Use a fresh batch name per run (e.g., `ha_case01`) without reusing prior batches.

### 7.3. Running on Artemis HA

Example **Core JMS** URI for an application connecting to primary/backup and learning broker topology:

```text
tcp://artemis-primary:61616?ha=true&reconnectAttempts=30&retryInterval=500&initialConnectAttempts=10
```

Set this URI in `BROKER_URL` in the lab, with accurate DNS/host/port and topology-advertised connectors. `ha=true` **does not create a backup**, nor prove the backup is synced. Parameters only control client reconnect discovery and retries.

Procedure:

1. Ensure primary is active, backup synchronized, and no other consumers exist on `ha.reconcile.lab`.
2. Run `HaReconcileLab seed ha_case01 10`. Treat the batch as confirmed only upon seeing `SEED_COMMIT_CONFIRMED`.
3. Run `HaReconcileLab browse ha_case01`, save `ha_case01-1 ... ha_case01-10`; capture `messageCount` and `deliveringCount`.
4. Open another terminal and run `HaReconcileLab hold ha_case01 3`. It receives the third message, **leaves it uncommitted**, and waits for Enter.
5. From another terminal, **switch primary/backup per the approved lab HA scenario**; wait for backup to become active and verify old primary is not concurrently active.
6. In the `hold` terminal, press Enter and record whether commit **was confirmed rolled back**, **uncertain**, or succeeded; never assume every error is a rollback.
7. Once the old client/session exits, re-run `browse ha_case01` and inspect `ha_case01-3`. If redelivered, run `consume ha_case01 3` to ACK, then browse again.
8. Reconcile the initial 10-ID batch against pending remainder and processed IDs; check only the dedicated lab queue. If failover was incomplete or another consumer interfered, browse output may be affected.

**Example expected output** (not an actual executed transcript):

```text
SEED_COMMIT_CONFIRMED batch=ha_case01 count=10
BROWSE_VISIBLE batch=ha_case01 ids=[ha_case01-1, ..., ha_case01-10]
RECEIVED_UNCOMMITTED id=ha_case01-3 jmsId=ID:... count=1
HOLD: failover primary in LAB, then press ENTER
TX_ROLLED_BACK_CONFIRMED id=ha_case01-3
BROWSE_VISIBLE batch=ha_case01 ids=[ha_case01-1, ..., ha_case01-10]
```

If commit actually succeeded before failover took effect, `ha_case01-3` may **no longer be in the queue**; verify corresponding commit/ledger evidence. If failover/rollback occurred yet redelivery is delayed by schedule, the message may not appear immediately. `QueueBrowser` **is not an absolute snapshot**; combine with metrics and ensure no other consumers hold messages.

### 7.4. Running the Same Logic with Classic

Wiring snippet for Classic:

```java
import org.apache.activemq.ActiveMQConnectionFactory;

ConnectionFactory cf = new ActiveMQConnectionFactory(
    "failover:(tcp://classic-primary:61616,tcp://classic-backup:61616)"
    + "?randomize=false&timeout=5000");
HaReconcileLab.seed(cf, user, password, "classic_case01", 10);
HaReconcileLab.browse(cf, user, password, "classic_case01");
```

This is a **wiring snippet reusing the static methods**, running in a separate Classic application where the Artemis dependency/imports are replaced by `org.apache.activemq:activemq-client` (Classic 6.x). `HaReconcileLab.main` in the original example instantiates the Artemis factory; if writing a CLI runner for Classic, swap that factory instantiation for Classic's factory. Never mix two providers sharing the same class name in one program without package qualification.

## 8. Fault-Injection Scenarios and PASS Criteria

| Scenario | Injection Point | Mandatory Observation |
|---|---|---|
| F0 — baseline | No fault | Batch confirmed, all `eventId`s in queue, consumer commits reduce outstanding accurately |
| F1 — in-flight message | Consumer holds tx after receive, primary lost | Uncommitted message may redeliver, never recorded processed twice |
| F2 — uncertain producer commit | Cut connection during send/commit | `IN_DOUBT` error; inspect `eventId` before retrying, keep ID invariant |
| F3 — consumer completed external side effect | DB side effect succeeded while ACK uncommitted | Redelivery **does not** repeat side effect thanks to unique key/idempotency |
| F4 — replication unsynced | Backup has not finished copying data | **Do not run data test**; mark `NOT_READY`, never claim HA pass |
| F5 — failback | Old primary restarts after backup active | No split-brain, stale journal does not activate; complete sync/fencing |
| F6 — message in DLQ/expiry | Message moved per policy during failover | Evidence present in target destination; not labeled data loss |

**F2 is hard to trigger precisely** because it requires losing the reply after the broker already processed the commit. Use a lab network proxy/fault injector; random process kills do not guarantee hitting that window. Accept both physical outcomes (`committed` or `uncommitted`) whenever the exception provides insufficient proof.

### Signs That Fail Acceptance

- Another broker is active on a separate data store that the app mistook for the primary's backup.
- An unsynchronized replication backup was treated as a final replica.
- A `COMMIT_CONFIRMED` event with no business processing and no valid DLQ/expiry/routing is **missing** from reconciled datasets; investigate storage/HA.
- The same `(consumerGroup,eventId)` produced **two** real side effects despite valid consumer redelivery.
- An operator deleted the queue, ran `purge`, `removeMessages`, or bulk-replayed before collecting manifests and evidence, altering the incident scene.

## 9. Recovery When Missing/Duplicate/In-Doubt Items Are Found

| Reconciliation Finding | Next Action | Prohibited Action |
|---|---|---|
| Event confirmed, still pending | Let consumer process per policy | Resending with a new `eventId` |
| Event processed in ledger yet still queued | Idempotent consumer receives/ACKs again | Executing side effect a second time |
| Event in DLQ/expiry | Verify policy and execute approved replay | Purging DLQ or blindly replaying everything |
| Producer `IN_DOUBT`, message not seen | Check outbox and determine retry with **same `eventId`** plus dedupe/idempotency | Concluding "broker definitely did not receive" from timeout |
| Queue numbers differ only | Separate in-flight, scheduled, paged, and historical counters | Concluding data loss from one pair of `QueueSize` numbers |
| Both nodes active or replication diverged | **Halt writes**, resolve fencing/quorum and determine authoritative copy | Forcing both nodes to keep writing or manually merging journals |
| Prepared XA transaction | Hand off to transaction manager to recover prepare/commit/rollback | Deleting transaction records or arbitrarily resending messages |

On Artemis, you can use `_AMQ_DUPL_ID` duplicate detection for producer retries with the same ID, yet that cache is **bounded** and never replaces consumer idempotency. On Classic, test producer retry/failover strategies on your exact version. To ensure DB updates and JMS publishes are never lost if a process dies between steps, use a DB-transactional outbox and idempotent relay; local JMS transactions do not cover DB resources.

## 10. Post-Switchover Acceptance Checklist

- [ ] Correctly identified **old/new active broker**, HA topology, same store (shared) vs. synchronized backup (replication).
- [ ] Zero split-brain; two nodes never write two independent datasets; failback has valid fencing/sync.
- [ ] Clearly defined `PERSISTENT`, durable queues, journal/store sync, and when a producer counts as `CONFIRMED`.
- [ ] Pre-test `eventId` manifest exists rather than checking only total queue depth.
- [ ] Post-failover captures pending, delivering/in-flight, scheduled, DLQ/expiry, and business ledger; accounts for counter resets on restart.
- [ ] Received-but-uncommitted messages are evaluated under redelivery; redeliveries are not misclassified as producer duplicates.
- [ ] Indeterminate commits stay `IN_DOUBT`, retried with stable IDs and dedup safeguards.
- [ ] Consumers enforce unique `(consumerGroup,eventId)` / side-effect idempotency; ACKs follow reliable processing.
- [ ] Executed baseline verification plus at least one in-flight failover case on **dedicated lab brokers**, leaving production queues untouched.
- [ ] Every confirmed event has an explicit status and evidence; unresolved cases stay `INVESTIGATE` instead of being hidden via purge/replay.

**Conclusion:** across a broker switchover, persistent data does not vanish merely because in-flight sessions reset, yet **in-flight sessions/ACKs/commits are not replicated as a seamless state machine**. Accurate reconciliation requires **durable `eventId`s, verified storage/HA evidence, separating pending–in-flight–processed, recognizing `in-doubt` commits, and business idempotency**. Queue depth is merely an operational signal—never a substitute for an event ledger.

## Official Documentation

1. [Apache Artemis 2.57.0 — High Availability and Failover](https://artemis.apache.org/components/artemis/documentation/latest/ha.html): shared-store, replication synchronization, transaction state, and in-flight operations.
2. [Apache Artemis 2.57.0 — Core Client Failover](https://artemis.apache.org/components/artemis/documentation/latest/client-failover.html): `ha`, reconnect, reattachment, and `confirmationWindowSize`.
3. [Apache Artemis 2.57.0 — Management](https://artemis.apache.org/components/artemis/documentation/latest/management.html): `QueueControl`/`ActiveMQServerControl`, `listMessages`, `countMessages`, prepared transactions.
4. [Apache Artemis 2.57.0 — Metrics](https://artemis.apache.org/components/artemis/documentation/latest/metrics.html): `message.count`, `delivering.message.count`, `messages.acknowledged`, and scheduled metrics.
5. [ActiveMQ Classic — Shared File System Master Slave](https://activemq.apache.org/components/classic/documentation/shared-file-system-master-slave): exclusive locking on KahaDB/shared directory and client failover.
6. [ActiveMQ Classic — JDBC Master Slave](https://activemq.apache.org/components/classic/documentation/jdbc-master-slave): shared JDBC store/locking and broker activation.
7. [ActiveMQ Classic — Failover Transport Reference](https://activemq.apache.org/components/classic/documentation/failover-transport-reference): transaction replay, `TransactionRolledBackException`, timeouts, and `in-doubt` commit scenarios.
8. [ActiveMQ Classic — How Do I Find the Size of a Queue?](https://activemq.apache.org/components/classic/documentation/how-do-i-find-the-size-of-a-queue): `QueueSize`, `InFlightCount`, `EnqueueCount`, `DequeueCount`, and `QueueBrowser`.
