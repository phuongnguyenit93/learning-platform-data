# Distinguishing durability, availability, and recoverability

> **Chapter:** Reliability  
> **Scope:** Apache ActiveMQ Classic and ActiveMQ Artemis in asynchronous JMS messaging. This article focuses on distinguishing **durability**, **availability**, and **recoverability**, measurable via failure scenarios, RPO/RTO, persistence, HA, backup/restore, and Java verification. These three goals complement each other; they are not three names for the same mechanism.

## 1. Three different questions about a message

Order Service sends command `InvoiceRequested(eventId=E-1001)` to JMS queue `billing.commands`. The producer uses `PERSISTENT` messages, a JMS transaction, and receives a successful commit reply. Immediately afterward, the machine hosting the broker fails.

There are three independent questions:

1. **Durability:** Does the confirmed message still exist after failures/restarts within the guaranteed scope?
2. **Availability:** When a node fails, can producers/consumers keep sending and receiving within an acceptable time?
3. **Recoverability:** If a process, volume, or entire cluster fails, by what procedure can state and service be restored, how long does it take, and what is the maximum data loss?

| Property | What must be protected | Verification question | Primary tools |
|---|---|---|---|
| **Durability** | Messages/transactions accepted by the broker and still owed delivery | "After a broker crash, are pending messages still there?" | JMS `PERSISTENT`, journal/KahaDB, commit, storage sync, appropriate replication |
| **Availability** | Application ability to send/receive at runtime | "When a node fails, how long until clients resume operating?" | Primary/backup HA, failover, reconnect, capacity, health checks |
| **Recoverability** | Bringing services **and data** back to a consistent state after major failure | "If a volume is lost, where do we restore from, and what are actual RPO/RTO?" | Consistent backups, restore, replay, DR rehearsals, runbooks |

A system can be **durable yet unavailable**, **highly available yet lose data**, or **backed up yet unable to recover within required time limits**.

~~~mermaid
flowchart LR
    P["Java Producer"] -->|send/commit| B["Active Broker"]
    B --> S[("Persistent Store")]
    B -. "HA failover" .-> BK["Backup Broker"]
    S -. "Backup / restore" .-> DR["Recovery Copy"]
    B -->|deliver / ACK| C["Java Consumer"]
    C --> DB[("Business DB")]
~~~

**End-to-end distinction:** a JMS consumer ACK does not mean the invoice committed in the database; a local JMS transaction does not automatically make transactions between the broker and an external database atomic.

## 2. Durability: durable for which data and which failures?

To expect a message to remain receivable after a broker restart, you must define **message state**, **storage constraints**, and **failure types**.

### 2.1. Boundary of a confirmed message

A send flow typically has these milestones:

~~~text
Producer creates M1
  -> setDeliveryMode(PERSISTENT)
  -> send(M1) in transacted Session
  -> session.commit() succeeds
  -> Broker takes responsibility for delivering message
  -> Crash, restart on the same persistent store
  -> M1 remains pending if not ACKed/expired/purged
~~~

In a transacted session, `send()` returning is not enough to claim the send transaction finished. **`commit()` is the boundary**. If the commit reply is lost mid-flight, the producer does not know whether commit occurred: that is an *ambiguous outcome*, requiring retry with the same `eventId` and an idempotent consumer.

If the message was ACKed by a consumer, exceeded TTL, was purged, or had its queue/durable subscription deleted, its absence from pending **is not proof of a durability bug**.

### 2.2. PERSISTENT does not mean "cannot be lost under any circumstances"

JMS `DeliveryMode.PERSISTENT` instructs the provider to handle the message with durable storage semantics. It does not make disks indestructible.

| Failure | Can persistent store protect? | Limits to verify |
|---|---|---|
| Broker process crash, volume intact | This is the core goal | Valid journal; commit completed; message still pending |
| Clean restart | Usually retains persistent messages | Store not wiped; not previously expired/ACKed |
| Power loss, disk intact | Possibly | Journal sync, OS cache, controller, filesystem, hardware |
| Volume deleted/physically corrupted | No, if only one copy exists | Needs replicas, backups, or replay outside that volume |
| Whole-site loss | No, if data lives only at that site | Needs DR across independent fault domains |
| Consumer already ACKed M1 | M1 no longer has normal delivery obligation | ACK is not historical data backup |
| Producer sent NON_PERSISTENT | Cannot demand the same guarantee | Surviving a clean restart once does not create a durable contract |

**Durability is always tied to a *failure model*.** "Survives a process restart" is not synonymous with "survives destruction of the disk, node, or data zone."

### 2.3. Persistent messages differ from durable topic subscriptions

- `PERSISTENT`: delivery mode **of the message**.
- **Durable subscription**: the **subscriber's** subscription identity that persists while the consumer is offline.

A persistent event published to a topic **before a subscriber registers** is not automatically replayed to the new subscriber. Even a pre-existing durable subscription remains subject to TTL, expiry policies, delete permissions, storage, and HA.

Check both **committed messages** and whether **destinations/subscriptions are actually retaining backlog**, rather than just checking that the producer enabled `PERSISTENT`.

## 3. Availability: data survives, yet service may stop

A single broker with persistent KahaDB crashes at 10:01; an admin restarts it at 10:12 on the same volume, and clients reconnect at 10:13. Messages remain intact, yet from 10:01 to 10:13 producers/consumers could not operate.

~~~text
Durability:     PASS   (M1 still exists after restart)
Availability:   OUTAGE (clients stopped sending/receiving during outage)
Recoverability: process restart verified; volume loss not yet verified
~~~

**"Port 61616 open" is not a complete availability criterion.** A broker may accept TCP while producers face flow control, full stores, ACL rejections, wrong queue/address configs, or consumer lag breaching deadlines. Measure availability by the ability to **complete send/receive/commit** within business SLOs.

### 3.1. HA reduces downtime; it does not guarantee zero message loss

In a primary/backup topology, a failover includes:

1. Detecting primary failure.
2. Verifying the backup is eligible to become active and holds ownership of storage/replicas.
3. Ensuring **two primaries do not accept writes simultaneously**.
4. Backup serving queues/destinations with appropriate state.
5. JMS clients reconnecting or failing over.
6. Consumers recovering sessions and handling unACKed messages.
7. Checking which producer commits were confirmed versus still *unknown*.

Proper HA requires both **fencing/quorum** against split-brain and client endpoint discovery. Running two brokers with two independent stores **does not automatically** ensure a message sent to broker A is durable on broker B.

### 3.2. Availability RTO must be measured at the application

If the backup starts at `T+5s` but the JMS client completes its first send at `T+45s`, the useful "failover time" metric for the application is **45 seconds**, not 5 seconds. For Billing flows, observe consumer resumption and backlog drain time as well.

Measuring only process startup misses transport timeouts, reconnects, TLS/authentication, consumer creation, and rolled-back transactions.

## 4. Recoverability: recovering when HA can no longer help

Recoverability addresses scenarios like **deleted volumes, corruption, site loss, broken configs, or accidental queue deletion**. These failures can leave both primary and backup without valid state.

A genuinely recoverable plan includes:

- **Consistent** backups of required data and configuration.
- Copies in an appropriate fault domain, not sitting on the exact volume being protected.
- Restore procedures compatible with broker version, journal/store formats, and credentials/secrets.
- Reconciling pending messages, durable subscriptions, DLQ/expiry, and indeterminate transactions.
- Replaying from a transactional outbox or event log when backups miss recent messages.
- Idempotent consumers so business logic does not re-execute after restore/replay.
- Periodic restore drills recording actual times and outcomes.

### 4.1. RPO and RTO are different

**RPO (Recovery Point Objective):** maximum acceptable data loss. Can be measured as the time interval between the newest recoverable data and the failure time, or by auditing lost messages/transactions.

**RTO (Recovery Time Objective):** maximum allowed time for the service to restore functionality at a defined level.

For example, a disaster hits at 12:00, the last consistent backup was at 11:55, and the system resumes serving at 12:20:

~~~text
11:55             12:00                     12:20
  |-----------------|-------------------------|
backup            disaster                   restored
  ^                  ^                          ^
  |                  |                          |
data up to          RPO can be up to           RTO around
11:55 preserved     5 minutes without replay   20 minutes
~~~

Numbers above are illustrative. Replaying from an outbox can recover part of the events after 11:55, though you must check which events consumers already processed before the outage to avoid duplicate side effects.

**An RPO=0 target for all confirmed messages** requires proof across commit/replication synchronization, storage, and fault models—it does not appear automatically just because a config is labeled "HA".

### 4.2. Design classification table

| Design | Strengths | Unresolved areas |
|---|---|---|
| Single broker + persistent store | Can survive process restarts | Outage until restart; losing volume can lose data |
| Single broker + periodic backups | Can restore if disk fails | RPO depends on backup schedule; RTO depends on restore speed |
| HA + shared store | Backup can take over shared state | Shared store is a single fault domain; needs locking/fencing |
| HA + replicated store | Data replicated per HA policy | Must verify sync, quorum, and messages ACKed around failure time |
| HA + independent backup + DR drills | Covers both failover and disaster recovery | Must still measure RPO/RTO and handle duplicates/replays |
| Outbox + inbox/idempotency | Improves recoverability of **business** events | Does not replace broker capacity, HA, or backups |

## 5. Failure matrix: which property is being verified?

Assume messages under consideration committed at the producer and are not ACKed/expired, unless noted otherwise.

| Failure | Durability | Availability | Recovery |
|---|---|---|---|
| Consumer offline 10 minutes, queue intact | Persistent messages can keep waiting | Broker can stay online; business processing slows | Restart consumer, drain backlog |
| Clean broker restart on same disk | Can PASS | Interruption during restart | Start up and audit queues |
| Process crash, disk intact | Journal can replay | Single broker stops serving | Restart or HA takeover |
| Volume destroyed | Single store does not protect data | Primary stops serving | Replica/backup/replay |
| Primary lost, HA backup active | Depends on state sync | Can continue after failover | Reconcile *unknown* transactions |
| Network partition without fencing | Risk of divergence/split-brain | Can appear falsely "up" | Block duplicate writes, reconcile both sides |
| Producer timeout mid-commit | Outcome indeterminate | Client disrupted | Retry same `eventId` with deduplication |
| Consumer DB commits then crashes before ACK | Message may remain for redelivery | Consumer can reconnect | Inbox prevents duplicate side effects |
| Message expires via TTL | Can be legitimately discarded | Broker keeps serving | Check expiry policy; replay only if business permits |
| Accidental deletion of durable subscription | Pending messages may be lost | Rest of broker keeps running | Restore or replay if data source exists |

Do not treat messages disappearing due to ACK, TTL, or purge as the same failure class as volume loss. Only by stating the **cause and guarantee scope** does measuring durability make sense.

## 6. Classic: persistent KahaDB and HA limitations

ActiveMQ Classic commonly uses KahaDB. In `conf/activemq.xml`, a broker can declare:

~~~xml
<!-- Attributes on Classic <broker> element:
     persistent="true"
     deleteAllMessagesOnStartup="false" -->

<!-- Child element inside <broker> -->
<persistenceAdapter>
  <kahaDB directory="data/kahadb"/>
</persistenceAdapter>
~~~

This is a **fragment**, not a standalone XML file. `data/kahadb` must sit on a durable volume; when containers are deleted/recreated, the data directory must not be lost. Do not leave startup options enabled that wipe the entire backlog when testing durability.

Three things needed together:

1. Broker has persistence and a proper persistent store configured.
2. Producer uses `DeliveryMode.PERSISTENT`.
3. If sending inside a transacted session, `session.commit()` is confirmed.

### 6.1. Do not confuse network of brokers with HA state replication

Classic uses network connectors to forward messages between brokers; **a network of brokers does not guarantee** broker B holds full queue state committed on A. Other Classic active/standby setups can use shared persistence/locking depending on version and infrastructure.

When reviewing Classic HA, require proof that:

- Only one broker is active against a shared store at any moment.
- Volume and file locks/fencing behave properly under host/network faults.
- Clients can reconnect to the new endpoint.
- Messages committed before failure still exist on the broker after failover.
- In-flight transactions / lost commit replies follow the unknown-outcome model.

**Never copy Artemis `ha-policy` into Classic `activemq.xml`**. The two brokers have different schemas and HA architectures.

### 6.2. Backing up KahaDB

Do not treat copying a KahaDB directory **while actively being written to** as a consistent backup unless using a supported snapshot/backup mechanism. Understand journal/index state, quiesce or safe snapshot procedures, and test restoring onto **a separate instance**. A "successful" backup does not prove the data can actually reopen.

## 7. Artemis: journal, paging, and HA choices

ActiveMQ Artemis uses a journal and corresponding data directories. Example of **some elements inside `<core>`** of `etc/broker.xml`:

~~~xml
<persistence-enabled>true</persistence-enabled>
<journal-type>NIO</journal-type>

<bindings-directory>data/bindings</bindings-directory>
<journal-directory>data/journal</journal-directory>
<paging-directory>data/paging</paging-directory>
<large-messages-directory>data/large-messages</large-messages-directory>

<journal-sync-transactional>true</journal-sync-transactional>
<journal-sync-non-transactional>true</journal-sync-non-transactional>
~~~

This is an illustrative fragment and must be merged according to the **schema and element order** of your Artemis release.

- `persistence-enabled` and the journal govern the broker's durable storage path.
- `journal-sync-*` controls journal syncing for the respective transaction modes; results also depend on OS, disk/controller, and version.
- Journal, bindings, paging, and large messages together comprise broker state; backups must keep **the consistent dataset**, not just copy the journal alone.
- `NON_PERSISTENT` does not automatically become persistent simply because `persistence-enabled` is true.

### 7.1. Replication and shared-store have distinct failure points

**Replication:** the primary broker replicates state to a backup per the HA policy. Ask how far the backup is synced, whether quorum/fencing exists, what triggers promotion, and which confirmed commits are protected before primary loss. **Never claim RPO=0 just because a backup is online.**

**Shared store:** primary and backup share state storage, with only one active broker owning the store. Reduces message replication traffic, yet **the shared volume is a single fault domain**: volume loss can knock out both brokers.

Role/element names in `<ha-policy>` changed across Artemis generations (newer docs use primary/backup; older docs used master/slave). Do not take an isolated HA XML snippet from one version as proof that production has safe quorum, cluster connections, and failover.

### 7.2. Client reconnect does not resolve indeterminate transaction outcomes

~~~text
Producer -> send() + commit()
Broker   -> committed and stored message
Network  -> commit reply lost
Client   -> reconnects to backup
Producer -> cannot tell whether previous attempt committed
~~~

If retrying with a new event ID, the consumer may generate duplicate invoices. Keep `eventId` stable in an outbox and use inbox/idempotency at the consumer. Artemis offers duplicate detection via `_AMQ_DUPL_ID` as a deduplication layer while the ID remains cached, **not a replacement** for business deduplication.

## 8. Java JMS: verifying durability across restarts

Examples use **Classic 5.x + `javax.jms`** and an appropriate version of `org.apache.activemq:activemq-client`. Lab broker is at `tcp://localhost:61616` with queue `lab.reliability.pending`; credentials `app/lab-secret` are illustrative and need send/consume permissions. When porting to Artemis Jakarta JMS, swap client/imports and provision the corresponding address/queue.

### 8.1. Transacted PERSISTENT producer

~~~java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class ReliabilityProducer {
    public static void main(String[] args) throws Exception {
        if (args.length != 1 || args[0].trim().isEmpty()) {
            throw new IllegalArgumentException("Usage: ReliabilityProducer <eventId>");
        }
        String eventId = args[0];
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory("tcp://localhost:61616");
        Connection connection =
                factory.createConnection("app", "lab-secret");
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("lab.reliability.pending");
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                    TextMessage message = session.createTextMessage(
                            "eventId=" + eventId);
                    message.setStringProperty("eventId", eventId);
                    message.setJMSType("durability.probe.v1");

                    try {
                        producer.send(message);
                        session.commit();
                        System.out.println("COMMIT_CONFIRMED " + eventId
                                + " jmsId=" + message.getJMSMessageID());
                    } catch (Exception failure) {
                        // If commit response was lost, outcome may be unknown.
                        try {
                            session.rollback();
                        } catch (Exception rollbackFailure) {
                            failure.addSuppressed(rollbackFailure);
                        }
                        throw failure;
                    }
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
~~~

**Boundary:** `COMMIT_CONFIRMED` proves only that the caller observed a successful commit result per JMS. If `commit()` throws, calling rollback on the client **does not prove** the broker did not commit. `Connection.start()` is unnecessary for a producer-only client.

### 8.2. Transacted consumer to inspect backlog after restart

~~~java
import javax.jms.Connection;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class ReliabilityConsumer {
    public static void main(String[] args) throws Exception {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory("tcp://localhost:61616");
        Connection connection =
                factory.createConnection("app", "lab-secret");
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("lab.reliability.pending");
                MessageConsumer consumer = session.createConsumer(queue);
                try {
                    connection.start();
                    Message message = consumer.receive(10_000L);
                    if (message == null) {
                        System.out.println("NO_MESSAGE_WITHIN_TIMEOUT");
                        return;
                    }
                    String eventId = message.getStringProperty("eventId");
                    System.out.println("RECEIVED eventId=" + eventId
                            + " id=" + message.getJMSMessageID()
                            + " redelivered=" + message.getJMSRedelivered());

                    if (eventId == null || eventId.isEmpty()) {
                        session.rollback();
                        throw new IllegalStateException("Missing eventId");
                    }
                    // Lab only verifies message; no business database involved.
                    session.commit();
                    System.out.println("CONSUME_COMMITTED " + eventId);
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
~~~

In a transacted session, `session.commit()` acknowledges consumption within the **JMS transaction**. If the consumer also writes to a database, it needs its own DB transaction and idempotency: a local JMS transaction does not automatically wrap SQL transactions.

### 8.3. Running three distinct verification tests

**A. Durability — process restart**

1. Use a lab broker with persistence enabled, proper persistent volume, empty queue.
2. Run `ReliabilityProducer E-RESTART-001`; record the `COMMIT_CONFIRMED` line.
3. **Do not start the consumer** before stopping the broker.
4. Restart the broker reusing the **same store**, without enabling any data-wipe option.
5. Run `ReliabilityConsumer` and compare the received event ID with the sent ID.

This proves durability **across the tested restart scenario**, not survival across disk or site loss.

**B. Availability — broker offline**

1. Attempt send/receive while the broker is down.
2. Measure when failures begin, when the broker resumes, and when the first JMS API call completes successfully.
3. Even if Test A PASSes, a long outage may be observed: that is an availability risk.

**C. Recoverability — restoring from backup in an isolated lab**

1. Take a consistent backup using a mechanism supported by the broker version, recording the timestamp and set of event IDs.
2. Send additional messages after the backup and record commit states.
3. Simulate volume loss on a **cloned lab environment**—never delete shared/production volumes.
4. Restore, then inspect queues/subscriptions, pending messages, journal errors, and event IDs needing replay.
5. Measure actual RPO/RTO and test safe consumption after restore.

Test `NON_PERSISTENT` separately as a control. Even if it survives one clean restart, that **is not** a guarantee equivalent to `PERSISTENT`.

## 9. End-to-end reliability: where the broker cannot save the application

Two gaps matter even more than whether the broker itself restarts cleanly.

### 9.1. Source database commits, yet producer fails to send

~~~text
Order DB COMMIT
-> Order Service process dies before JMS send
-> broker has no event to retain or replay
~~~

Even a broker with perfect HA cannot know about an event that was never sent. Use a **transactional outbox** to commit **order + outbox row** in the same DB transaction, then have a dispatcher publish with a stable event ID and retry on ambiguous outcomes.

### 9.2. Consumer DB commits, yet JMS ACK never reaches broker

~~~text
Billing DB COMMIT invoice
-> consumer dies before JMS ACK / session.commit()
-> message may redeliver after failover/restart
-> risk of creating a second invoice
~~~

Use an **idempotent inbox/unique event ID**. Write the inbox marker and business side effect in the same DB transaction; ACK/commit JMS only after DB commit. If the ACK is lost, redelivery sees the inbox row and skips the duplicate side effect.

| Commit point | Guaranteed state | If response is lost |
|---|---|---|
| Commit Order DB + outbox | Publish intent is preserved in source DB | Reconcile DB transaction |
| Commit JMS send | Broker assumes responsibility for message per provider | May be unknown; retry same `eventId` |
| Commit Billing DB then ACK JMS | Business state and messaging state remain separate | May redeliver; inbox prevents duplicates |

No local JMS transaction automatically spans both a DB and a broker. XA is a separate infrastructure problem with its own costs and failure model; outbox/inbox is usually better suited when distributed transactions are not used.

## 10. Separate SLOs for durability, availability, and recovery

Do not use a single "broker uptime" metric for all three properties.

| Metric | How to measure properly | Pitfall to avoid |
|---|---|---|
| Durability test | **Committed and pending** messages remain receivable after defined faults | Counting ACKed or expired messages as data loss |
| Availability SLI | Ratio of sends/receives meeting deadlines and business criteria | Checking only TCP port openness |
| Failover time | From primary failure to **first successful client transaction** on the active node | Measuring only backup process start |
| RPO | Confirmed messages/transactions unrecoverable under the failure model | Relying solely on backup timestamp without inspecting data |
| RTO | From outage start until sending/receiving and business operations resume | Ignoring reconnect, reprocessing, and backlog |
| Recovery correctness | Reconciling event IDs, pending, DLQ, durable subscriptions, side effects | Checking only that the broker booted |
| Drain time | Time to clear backlog after failover/restore | Declaring recovery while queue lag keeps climbing |

A Billing system might set **illustrative** targets:

- Single process crash: all committed, pending persistent messages recover from a valid store.
- Node failover: first successful publish/consume within 2 minutes.
- Full volume loss: RPO at most 5 minutes for non-replayable data; RTO 30 minutes.
- Zero duplicate invoices for the same event ID, even during replays/HA redeliveries.

These targets require **testing**; they are not default guarantees of Classic or Artemis.

## 11. Reliable recovery runbook

1. **Classify the fault:** process, host, storage, network partition, site loss, configuration, or permissions.
2. **Prevent split-brain:** identify the current primary; verify fencing/quorum before promoting or restarting.
3. **Preserve evidence:** logs, journals, snapshots, replication status, event IDs, and timestamps; do not wipe data stores hastily.
4. **Restore service:** fail over or restart on the intact old store; verify JMS client reconnects and TLS/auth.
5. **If volume is lost:** restore from a consistent backup into an appropriate environment; never randomly copy files actively opened by a running broker.
6. **Reconcile:** compare pending/ACKed/expired/DLQ messages, durable subscriptions, and indeterminate transactions.
7. **Replay:** replay only from outbox/source with unchanged event IDs; rate-limit and ensure inbox/idempotency.
8. **Measure actuals:** time to first successful send/consume, queue drain, lost messages post-restore, duplicate side effects.
9. **Post-recovery check:** capacity, disk, journal, backup scheduling, and readiness for another failover.
10. **Retrospective:** update runbooks, SLOs, and schedule periodic drills per failure model.

**Backups must be restore-tested regularly.** A "backup success" notification does not prove the copy is consistent, version-compatible, or capable of opening queues cleanly.

## 12. Scenario exercises and answers

### A — KahaDB intact, broker down for 8 minutes

A queue holds committed PERSISTENT messages. The broker process dies, restarts 8 minutes later using the same store, and the messages are still there.

**Answer:** Demonstrates **durability across a process restart**. Availability suffered an 8-minute outage. Recoverability from volume loss was not verified.

### B — Two brokers with two independent stores

A producer sends to A and gets a successful commit; B is running but does not hold A's state. A and A's volume are lost.

**Answer:** B being online does not prove A's messages survive. An endpoint may remain available, yet **durability of messages confirmed by A failed** without replication, backups, or replay.

### C — Snapshots succeed, never restored

A team takes backups every 15 minutes but has never booted a broker from a backup.

**Answer:** No proof of recoverability exists yet. Run a restore drill checking journals/queues, RPO, and RTO alongside clients.

### D — HA switches over in 15 seconds, yet Billing creates duplicate invoices

Primary dies after Billing's DB commit but before JMS ACK; backup redelivers the message, and Billing creates a second invoice.

**Answer:** HA may have met availability, yet **end-to-end correctness failed**. An inbox/unique event ID prevents duplicate side effects.

### E — NON_PERSISTENT survives a clean restart

A developer sees `NON_PERSISTENT` messages still present and concludes they are as durable as `PERSISTENT`.

**Answer:** Incorrect. One observation does not alter the delivery contract; test the failure model and enforce system requirements.

### F — Requirement demands RPO=0 while tolerating 24-hour downtime

**Answer:** RPO governs data loss; RTO governs recovery time. RPO=0 does not automatically imply high availability, so both targets must be defined and verified independently.

## 13. Architecture decision checklist

- [ ] Defined durability for **confirmed** messages/transactions, queue/subscription types, and specific failure sets?
- [ ] Producers use `PERSISTENT`, transactions, and proper commits; consumers never ACK earlier than required DB commits?
- [ ] Store/journal/bindings/paging/large-message data live on durable volumes with proper storage protection?
- [ ] Tested clean restarts, process crashes, and a volume-loss scenario in an isolated lab?
- [ ] HA has active ownership, quorum/fencing, and client reconnect without split-brain?
- [ ] Failover measured by **actual successful JMS API calls**, not merely broker process status?
- [ ] Consistent backups stored in a separate fault domain and successfully restore-tested on another instance?
- [ ] RPO and RTO for node failure and site disaster measured independently?
- [ ] Audited TTL, expiry, purge, DLQ, and durable subscription lifecycles to distinguish data loss from valid deletion?
- [ ] Producers use stable `eventId`/outbox and consumers use inbox/idempotency for ambiguous commit/ACK outcomes?
- [ ] Metrics exist for queue lag, store/disk pressure, replication health, restore success, and duplicate side effects?
- [ ] Runbook clearly assigns owners for cutover, restore, reconciliation, replay, and periodic drills?

## 14. Conclusion

**Durability** answers whether committed messages are preserved across *defined failure types*. **Availability** answers whether the service can handle send/receive requests and how long interruptions last. **Recoverability** answers whether data, state, and operations can be restored within target **RPO/RTO** when ordinary HA falls short.

Enabling persistence in ActiveMQ Classic or Artemis **does not automatically create HA**; having a backup broker **does not automatically create DR**; having backup files **does not prove restorability**; and all three together **still do not guarantee once-only business processing**. A reliable architecture verifies persistence, failover, and restore/replay separately, then connects them through stable event IDs, outbox/inbox, and end-to-end observability from producer to consumer.
