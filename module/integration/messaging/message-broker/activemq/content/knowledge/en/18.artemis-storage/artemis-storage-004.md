# Send durability, commit, and journal synchronization policies

> **Chapter:** Artemis Storage  
> **Scope:** Apache ActiveMQ **Artemis**, Java JMS producers/consumers, and Core journal. This lesson focuses on send confirmation boundaries, transaction commits, storage synchronization, and crash recovery; do not apply these parameters directly to ActiveMQ Classic.  
> **Goal:** Distinguish `send()` returning, `session.commit()` succeeding, and the journal actually being synced; intentionally configure `journal-sync-transactional`, `journal-sync-non-transactional`, and `blockOnDurableSend`; build scenarios to measure and verify crash recovery.

## 1. A successful send does not guarantee data is durable on disk

A payment service publishes a `PaymentCaptured` message:

```java
producer.send(message);
System.out.println("Message sent");
```

This log line cannot answer on its own: if the Artemis broker crashes right after, will the message still exist on restart? The answer depends on the **entire path** from the JMS client to the journal:

```mermaid
flowchart LR
  P["Java Application"] -->|"send / commit"| C["Artemis JMS client<br/>buffer, transport"]
  C -->|"protocol request"| B["Broker<br/>route + transaction"]
  B -->|"journal append"| J["Journal buffer / OS cache"]
  J -->|"sync policy"| D["Durable storage"]
  B -. "protocol response" .-> C
  C -. "return / exception" .-> P
  B --> Q["Queue / consumer"]
```

Three milestones must be distinguished:

1. **API completion:** `send()` or `commit()` returned without throwing an exception.
2. **Broker confirmation:** the client waited for and received a response from the broker for the corresponding operation.
3. **Durability boundary:** the broker requested synchronization of the relevant journal records down to storage according to configuration.

They combine into a meaningful guarantee only when you clearly know the **delivery mode, transaction mode, client confirmation mode, journal synchronization, and persistent storage state**. A fast-returning Java method cannot substitute for sync evidence.

## 2. Two distinct write paths: non-transactional and transactional

### 2.1. Non-transactional persistent send

```java
Session session = connection.createSession(
    false, Session.AUTO_ACKNOWLEDGE);
Queue queue = session.createQueue("payments.events");
MessageProducer producer = session.createProducer(queue);
producer.setDeliveryMode(DeliveryMode.PERSISTENT);

producer.send(session.createTextMessage("payment-42"));
```

With a non-transacted Session, the send is a standalone JMS operation. When the broker writes a persistent message via this path, the flag directly governing sync is:

```xml
<journal-sync-non-transactional>true</journal-sync-non-transactional>
```

You must still ask: does the Artemis client **wait for the server to confirm the durable send**? If a non-blocking send mode is used, `send()` can return before the broker finishes processing, regardless of how strictly the broker's sync is configured.

### 2.2. Persistent send inside a JMS transaction

```java
Session session = connection.createSession(
    true, Session.SESSION_TRANSACTED);
Queue queue = session.createQueue("payments.events");
MessageProducer producer = session.createProducer(queue);
producer.setDeliveryMode(DeliveryMode.PERSISTENT);

producer.send(session.createTextMessage("payment-42"));
// Sending inside a transaction is not yet a committed publish.
session.commit();
```

`send()` only adds work to the Session's transaction; **`session.commit()`** is the transaction completion boundary. If you call `rollback()`, messages from that transaction do not become committed messages for consumers to process.

Artemis persists the operation records and transaction records needed for recovery; the transaction sync boundary is governed by:

```xml
<journal-sync-transactional>true</journal-sync-transactional>
```

`journal-sync-transactional` affects commits of JMS transactions containing persistent messages, not a property that increases durability for individual `send()` calls prior to commit.

### 2.3. State table to remember

| Situation | Is the message considered committed? | Conditions required to expect recovery |
|---|---|---|
| Non-transacted `NON_PERSISTENT` send | May be dispatched immediately | No crash-survival guarantee like persistent |
| Non-transacted `PERSISTENT` send | Once the broker accepts the operation | Client confirmation + `journal-sync-non-transactional` + persistence/storage |
| Transacted send called `send`, not yet `commit` | **Not yet** | Must not assume message is committed |
| Transacted send followed by `rollback` | **No** | Transaction's messages are rolled back |
| Transacted `commit` confirmed successful | Yes | `journal-sync-transactional` + proper storage |
| `commit` timed out / lost connection before reply | **Unknown** to the producer | Needs reconciliation and safe retry with same business event ID |

**No cell in this table proves the consumer has processed the business logic.** Producer commit only proves broker acceptance/send transaction per contract; consumer receive/ack is a separate step.

## 3. How does journal append differ from journal sync?

Artemis stores durable messaging state using the journal and related storage areas. The journal holds records needed to recover messages, references, transaction operations, commits, and acknowledgments as implemented by Artemis.

```text
Producer -> broker receives persistent message
                |
                +--> append journal record
                |      |
                |      +-- record may sit in buffer/page cache
                |      |
                |      +-- sync journal per policy
                |                 |
                |                 +-- storage receives durable flush request
                |
                +--> broker sends response per protocol/client mode
```

**Append** may only indicate data has been written into a buffer or OS page cache. **Sync** forces the broker to wait for the synchronization boundary of the relevant records before considering them compliant with durability configuration. If the broker sends confirmation without requesting sync, data may not yet have crossed the durable boundary when the client receives the response.

### 3.1. The two sync flags do not substitute for each other

| `broker.xml` option | Write group covered | When `true` | When `false` |
|---|---|---|---|
| `journal-sync-non-transactional` | Persistent journal writes **not using transactions** | Requests sync appropriate for the non-tx path | Risk of losing unflushed records on sudden failure |
| `journal-sync-transactional` | Transaction journal boundaries, especially prepare/commit | Requests sync for transaction state needed for recovery | Risk of losing unsynced transaction records on sudden failure |

Both settings are typically enabled by default in common Artemis releases, but should be configured **explicitly** according to your system's durability requirements and verified against your exact deployed version. If your system has both non-tx producers and transacted consumers, **both paths** matter.

### 3.2. Is journal sync an absolute guarantee?

No. Sync relies on the contract and actual behavior of the OS, filesystem, disk/controller, and storage device. Scenarios outside a simple "journal synced" guarantee include:

- Physical disk/controller failure or a device claiming to flush when it actually is not durable.
- Complete loss of the broker node/disk before state was adequately backed up or replicated.
- Mounting the wrong data volume on restart.
- Messages that expired, were purged, or were validly ACKed by a consumer.
- HA/failover switching to a node lacking the same data.

**Crash recovery on the same storage** differs from **disaster recovery upon storage loss**. Do not equate journal sync with replication/backup or exactly-once business processing.

## 4. `broker.xml` example: durability-focused configuration

The elements below belong inside `<core>` of Artemis `broker.xml`. This is a **configuration fragment**, not a complete file; merge it into the active configuration rather than adding a second `<core>`.

```xml
<!-- Inside <core> of Artemis broker.xml -->
<persistence-enabled>true</persistence-enabled>

<!-- NIO works across many test environments. -->
<journal-type>NIO</journal-type>

<journal-sync-non-transactional>true</journal-sync-non-transactional>
<journal-sync-transactional>true</journal-sync-transactional>

<addresses>
  <address name="payments.events">
    <anycast>
      <queue name="payments.events" durable="true"/>
    </anycast>
  </address>
</addresses>
```

Explanation:

1. `persistence-enabled=true` allows the broker to use persistence. When persistence is disabled, do not treat `PERSISTENT` and the two sync flags as proof that messages survive restarts.
2. `journal-type=NIO` selects Java NIO. Artemis also supports `ASYNCIO` on systems with proper native AIO and `MAPPED` on supported releases; each backend has different I/O and tuning characteristics.
3. `journal-sync-non-transactional=true` and `journal-sync-transactional=true` prioritize durability on both write paths.
4. `durable=true` defines a durable **queue definition**. It **does not turn** `DeliveryMode.NON_PERSISTENT` into a persistent message.
5. `ANYCAST` and queue name `payments.events` match Java `Session.createQueue("payments.events")`. Do not use a JMS Topic of the same name and expect queue-like routing.

Test suites should pre-provision the **durable queue** to avoid letting auto-create/auto-delete cause a false "journal lost messages" conclusion.

### 4.1. Speed-oriented test configuration, staging only

```xml
<journal-sync-non-transactional>false</journal-sync-non-transactional>
<journal-sync-transactional>false</journal-sync-transactional>
```

Setting these to `false` **changes the durability guarantee**, not merely a speed tweak. On a sudden crash, unsynced records can be lost, potentially losing messages or transactions the application believed were committed.

Never use this configuration for financial/audit messages or non-reproducible business commands just because a benchmark showed higher throughput.

### 4.2. Do not back up only the journal

Artemis storage can include:

- **Message journal** and **bindings journal**.
- **Page files** if an address enters paging.
- **Large-message files** for sufficiently large messages.
- Scheduler/HA/replication data depending on features and topology.

When moving volumes, backing up/restoring, or failing over, you must manage **the entire set of recoverable state regions**, not just copy a few journal files and assume the data is complete.

## 5. Client `blockOnDurableSend`: protocol confirmation or disk sync?

The Artemis Core/JMS client has the `blockOnDurableSend` option (exact property names may vary across configuration mechanisms). It controls whether a client sending a **durable message** **waits for the broker's response**.

```java
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

factory.setBlockOnDurableSend(true);
```

This is an **Artemis-specific client API**, not a method on standard JMS `ConnectionFactory` and not an ActiveMQ Classic property.

### 5.1. Non-transactional persistent send matrix

| `blockOnDurableSend` | `journal-sync-non-transactional` | Interpretation of `send()` returning successfully |
|---|---|---|
| true | true | Client waits for broker confirmation; with a healthy store, confirmation is tied to the non-tx durable send journal sync path |
| true | false | Client receives processing response, **does not prove** the record was synced to durable storage |
| false | true | `send()` may return before response; broker may finish sync afterward, but the call **has not proven the outcome** |
| false | false | Both non-blocking send window and unsynced write exist; must explicitly accept data-loss risk |

**Do not apply this matrix to a transacted Session.** When transacted, examine `session.commit()`, transaction journal records, and `journal-sync-transactional`.

A similar option `blockOnNonDurableSend` only adjusts waiting for **non-durable sends**; it **does not** provide persistent recovery guarantees. Likewise, enabling TLS or application-level transactions cannot make the broker fsync if journal sync is disabled.

### 5.2. Libraries/frameworks can mask effective configuration

In Spring, `JmsTemplate` or a pooled `ConnectionFactory` may reuse already-created connections; mutating the underlying factory config will not necessarily affect existing pooled connections. Verify:

- Actual Artemis client artifact and `javax.jms`/`jakarta.jms` namespace.
- `DeliveryMode` applied to messages by the producer/template.
- Whether JMS transactions are managed by a listener/container.
- Effective `blockOnDurableSend` and send/transport options.
- Whether `convertAndSend` runs inside an uncommitted transaction callback.

**Waiting for broker confirmation** does not mean **the consumer has processed the message**. Those two events occur in different transactions and lifecycles.

## 6. Java JMS: non-transacted producer to measure durable send

The following Java snippets use `javax.jms` with a compatible Artemis JMS client. When a project uses Jakarta Messaging, choose `jakarta.jms` and the matching client artifact; do not mix imports between the two namespaces.

```java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class NonTransactionalSender {
    public static void send(String eventId) throws JMSException {
        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
        factory.setBlockOnDurableSend(true);

        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                false, Session.AUTO_ACKNOWLEDGE);
            try {
                Queue queue = session.createQueue("payments.events");
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    TextMessage message =
                        session.createTextMessage("PaymentCaptured");
                    message.setStringProperty("eventId", eventId);
                    message.setIntProperty("schemaVersion", 1);

                    producer.send(message);
                    System.out.println("send returned; eventId=" + eventId
                        + "; JMSMessageID=" + message.getJMSMessageID());
                } finally {
                    producer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
            // Production: manage factory/connection via app/pool lifecycle.
        }
    }
}
```

With broker `journal-sync-non-transactional=true`, `blockOnDurableSend(true)` makes the program wait for proper confirmation. **If the connection drops during `send`**, the producer may not know whether the broker persisted the message; do not retry with a new `eventId` for the same business event.

### 6.1. Non-transacted sending does not require `Connection.start()`

`Connection.start()` enables message delivery to consumers. A producer-only flow does not need `start()` to send. Do not place `start/stop` inside every send worker if the `Connection` is shared between consumers and producers.

### 6.2. Measure send latency without assuming it equals fsync duration

```java
long started = System.nanoTime();
producer.send(message);
long elapsedNanos = System.nanoTime() - started;
System.out.println("sendLatencyMs=" + elapsedNanos / 1_000_000.0);
```

If `blockOnDurableSend=false`, low latency may reflect only client-side work; if true and sync is true, it includes the broker/journal/response path. Compare within the **same configuration, network, and message type**.

## 7. Java JMS: separating transaction, send, and commit

```java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class TransactionalSender {

    public static void send(String eventId, boolean shouldCommit)
            throws JMSException {
        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("payments.events");
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                    TextMessage message =
                        session.createTextMessage("PaymentCaptured");
                    message.setStringProperty("eventId", eventId);

                    try {
                        producer.send(message);
                        System.out.println("sent inside transaction");

                        if (shouldCommit) {
                            session.commit();
                            System.out.println("transaction committed");
                        } else {
                            session.rollback();
                            System.out.println("transaction rolled back");
                        }
                    } catch (JMSException | RuntimeException ex) {
                        try {
                            session.rollback();
                        } catch (JMSException rollbackError) {
                            ex.addSuppressed(rollbackError);
                        }
                        throw ex;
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
```

**Important verification checks:**

- `send("evt-rollback", false)` must not produce a **committed delivery**.
- `send("evt-commit", true)` is treated by the broker as a committed transaction, with survival across recovery governed by `journal-sync-transactional` and storage.
- If `commit()` times out, **do not** conclude the transaction definitely rolled back; the broker may have committed before the reply was lost.

### 7.1. Transaction batching does not make each send durable immediately

A producer sends 100 messages in one JMS transaction:

```java
for (int i = 0; i < 100; i++) {
    TextMessage m = session.createTextMessage("batch-" + i);
    m.setStringProperty("eventId", "batch-42:" + i);
    producer.send(m);
}
session.commit();
```

Before commit, the 100 sends remain operations inside **the same transaction**. On rollback, none are published as a successful transaction. When commit is confirmed by the broker with `journal-sync-transactional=true`, this is **one durability boundary for the transaction**, not 100 separate "guarantees" corresponding to each `send()`.

Batching reduces overhead but carries trade-offs: latency waiting for commit, in-flight size, batch-wide errors, and potential duplicate retries if commit outcome is unclear. Attach both per-message IDs and a batch ID for reconciliation.

## 8. Consumer acknowledgment also has a journal boundary

Producer commit is **the act of publishing the message**, whereas consumer commit/ack is **the act of finishing receipt of the message**. A durable message written to the journal can be processed and validly ACKed by a consumer, leaving nothing pending when the broker restarts.

Transacted consumer example:

```java
Connection connection = factory.createConnection();
try {
    Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);
    try {
        Queue q = session.createQueue("payments.events");
        MessageConsumer consumer = session.createConsumer(q);
        try {
            connection.start();

            Message m = consumer.receive(5_000L);
            if (m != null) {
                // Record idempotent business DB effect first.
                processPaymentOnce(m.getStringProperty("eventId"));

                session.commit(); // Confirm message receipt in JMS transaction.
            }
        } catch (JMSException | RuntimeException e) {
            try { session.rollback(); }
            catch (JMSException rollbackError) {
                e.addSuppressed(rollbackError);
            }
            throw e;
        } finally {
            consumer.close();
        }
    } finally {
        session.close();
    }
} finally {
    connection.close();
}
```

This snippet **illustrates processing flow**, assuming `factory`, `processPaymentOnce(...)`, `MessageConsumer`, and imports exist in the application. The DB transaction inside `processPaymentOnce` **is not automatically part of the local JMS Session transaction**.

If the DB commits successfully but crashes before JMS commit, the broker can redeliver. If the ack/transaction has already committed, do not expect the message to remain pending just because storage is working properly. Therefore, a producer durability test must **disable consumers until after the broker recovers**.

### 8.1. Unknown outcome on the consumer side

When `session.commit()` throws an exception due to a disconnect, the consumer does not know whether the broker recorded the ack. If the message redelivers, the consumer must use an **idempotency key** in the DB to avoid applying duplicate side effects. Producer durability **does not** solve distributed transactions between JMS and a database.

## 9. Failure window table: when can messages be lost or duplicated?

| Case | Failure point | Outcome to anticipate |
|---|---|---|
| N1 | Non-tx `send` did not reach broker | Do not expect the message |
| N2 | Non-tx `send` in progress, connection lost before reply | Producer **does not know** whether broker persisted it |
| N3 | Non-tx persistent send confirmed, client block=true, non-tx sync=true | Expect recovery on same storage if not ACKed/expired |
| N4 | Non-tx sync=false, sudden crash before record flushes | **Risk of losing** an already-confirmed message |
| T1 | Transactional `send` executed, not yet committed | Do not treat message as committed |
| T2 | Transactional `rollback` | Message from that transaction is not published |
| T3 | Commit confirmed, transactional sync=true | Expect committed transaction to survive crash on same storage |
| T4 | Commit processed on broker but reply lost | Client **does not know outcome**; retry must preserve event ID |
| T5 | Transactional sync=false, crash before journal flush | **Risk of losing** committed transaction |
| C1 | Consumer receives then crashes before ack/commit | Redelivery possible per broker policy |
| C2 | DB commits then consumer crashes before JMS commit | Redelivery can cause duplicate side effects if not idempotent |
| C3 | Consumer JMS ack/commit succeeds, queue empty after restart | May be **correct behavior**, not lost persistence |

**Synchronization and crash-recovery guarantees** assume the broker restarts on the exact same data volume, storage is uncorrupted, and messages were not altered in state by policies. Never conclude that `journal-sync=true` prevents data loss if a disk is completely destroyed or a node lacks a replica.

### 9.1. Graceful shutdown does not simulate power loss

A clean broker stop usually gets a chance to flush and finish housekeeping. Therefore the test:

```text
stop broker gracefully -> start -> message still there
```

is **not** enough to prove data survives power loss. Distinguish:

- **Graceful shutdown:** application/broker has time to finish flushing.
- **Kill broker process:** tests process crash/recovery; OS and page cache may still survive.
- **Host/power/storage failure:** can lose unsynced caches and suffer disk/controller errors; requires a dedicated lab environment, never test in production.

Crucially: running `sync=false` dozens of times without losing a message **does not prove the configuration is safe**. The OS may simply happen to flush in time.

## 10. The journal does not cover every storage path

Artemis also has:

- **Bindings journal**: queue/binding metadata.
- **Paging files**: where messages/pages are kept when an address enters paging per policy.
- **Large-message files**: large data per threshold.
- **HA/replication storage**: serves standby topology, depending on HA type.

Thus testing only with a small queue that never triggers paging is **insufficient** if production uses large messages or paging. On recovery, you must use the complete set of data directories and HA conditions.

### 10.1. A durable queue does not automatically mean persistent messages

```xml
<address name="payments.events">
  <anycast>
    <queue name="payments.events" durable="true"/>
  </anycast>
</address>
```

A durable queue enables the broker to recover the queue definition per config; keeping messages across a crash requires **persistent messages**, valid transaction/ack status, and durable storage. Conversely, persistent messages sent to a short-lived/non-durable destination do not guarantee that queue survives a restart.

With a JMS Topic, the corresponding subscription queue must already exist at publish time; persistent publishing when no matching durable subscriber exists does not create a historical replay log.

### 10.2. Journal backend, batching, and sync latency

Artemis supports `NIO`, `ASYNCIO`, and `MAPPED` in some versions. Buffer settings like `journal-buffer-timeout`, `journal-buffer-size`, and `journal-max-io` relate to performance and must match the journal backend. Never treat buffer tuning as a safe replacement for `journal-sync-*`.

The cost of processing a send/commit may include encoding, network, routing, journal write, sync, and server response. **Not every send call waits for all of these steps** if the client is non-blocking or the transaction has not committed yet. When benchmarking, measure **send latency** and **commit latency** separately, along with messages per transaction.

## 11. Retrying on unknown commit outcome: preserving the event ID

Suppose:

```mermaid
sequenceDiagram
    participant P as Java producer
    participant B as Artemis broker
    participant D as Journal / disk
    P->>B: JMS commit(eventId=evt-42)
    B->>D: Append + sync per transactional policy
    D-->>B: complete
    B--xP: Reply lost
    Note over P: JMSException or timeout<br/>does not prove rollback
```

The actual outcome may be that the message already exists on the broker even though the producer thinks the send failed.

**Safe pattern:**

1. Generate `eventId` when the business event is created, not a fresh one on each retry.
2. If send/commit fails before the outcome is known, record the outcome as **UNKNOWN**.
3. Retry or investigate later using the **same `eventId`**.
4. Consumer stores `eventId` with a unique constraint in the **same DB transaction as the business effect**.
5. Log `eventId`, `JMSMessageID`, destination, commit phase, retry count, and trace ID for reconciliation.
6. For flows that update a DB then publish an event, apply **transactional outbox** or an appropriate transaction coordination pattern; journal sync does not merge a DB transaction with JMS.

Guaranteeing "the message was written durably" and "the business side effect executes once" are two separate goals.

## 12. Tests with verification criteria

Prepare an **isolated staging** Artemis broker with durable queue `payments.events` and the proper data volume; configure persistence and sync as in section 4. Disable consumers during send-durability tests so messages are not ACKed prior to crash.

### Test A — Non-transacted persistent send and restart

1. Set `journal-sync-non-transactional=true`, `blockOnDurableSend=true`.
2. Send 20 distinct `eventId`s using `NonTransactionalSender`; record success for each call.
3. Crash/restart the test broker on the **same data volume**.
4. Start a transacted consumer, read and record each event ID before committing ACKs.
5. Verify all 20 IDs, queue state, and recovery logs.

**PASS:** messages confirmed under the durable send contract are still readable after recovery; no consumers or expirations skewed results.

### Test B — Transactional rollback vs. commit

1. `TransactionalSender.send("evt-rollback", false)`.
2. `TransactionalSender.send("evt-commit", true)`.
3. Restart the broker with no prior consumers.
4. Read the queue and verify which message exists.

**PASS:** rollback does not publish; commit succeeds under `journal-sync-transactional=true` and valid storage.

### Test C — Disconnecting mid-commit

1. Send multiple persistent transactions with distinct `eventId`s.
2. At the commit boundary, simulate connection loss **in staging**.
3. Record the unknown outcome on the producer side; do not assume rollback.
4. Recover the broker, inspect and reconcile `eventId`s.
5. Retry with the same `eventId` for cases needing retry; idempotent consumer guards business effects.

**PASS:** the application retains reconciliation capability and does not duplicate side effects.

### Test D — Comparing the four sync configurations

| Case | Non-tx sync | Tx sync | Focus of test | Theoretical risk |
|---|---|---|---|---|
| D1 | true | true | Both paths | Sync boundary exists on both modes |
| D2 | false | true | Non-tx | Unflushed non-tx records may be lost |
| D3 | true | false | Tx | Unflushed transaction records may be lost |
| D4 | false | false | Both | Both classes of risk present |

Measure throughput, p50/p95/p99 send and commit latency, and disk latency, then run restart/crash tests **matching the failure model**. **Do not** require `false` to lose messages as a PASS condition: hardware may flush in time; PASS means analyzing the reduced guarantee level.

### Test E — Consumer rollback/ack does not reflect send durability

1. Producer commits 5 persistent messages.
2. Transacted consumer receives one message, logs it, then rolls back.
3. Observe redelivery and queue metrics.
4. Consumer receives again and commits.
5. Restart the broker and verify ACKed messages are no longer pending.

**PASS:** distinguishes message crash recovery from recorded delivery/ack state.

### Test F — Two volumes with the same queue name but different data

1. Send 5 persistent messages to a test broker using data directory A.
2. Restart with the same directory A and confirm all messages exist.
3. On another test broker using an empty data directory B, create the same queue `payments.events`.
4. Observe that B does not automatically contain A's message history.

**PASS:** confirms queue names/XML do not imply data stored on another volume is present.

### Test G — Paging/large messages when real workloads use them

Send persistent messages sufficient to enter the paging or large-message path in testing. Record `eventId` and body checksums, restart the broker with **all correct data directories**, and re-read checksums. If paging/large-message paths were not actually triggered, do not mark those paths tested.

### Evidence table

| Case | Mode | Client blocking | Tx sync | Non-tx sync | Crash point | Recovered events |
|---|---|---|---|---|---|---|
| A | PERSISTENT, non-tx | true | true | true | After send confirmed | |
| B1 | PERSISTENT, tx | commit path | true | true | After rollback | |
| B2 | PERSISTENT, tx | commit path | true | true | After commit | |
| C | PERSISTENT, tx | commit path | true | true | Lost commit reply | |
| D2 | PERSISTENT, non-tx | true | true | false | Sudden crash | |
| D3 | PERSISTENT, tx | commit path | false | true | Sudden crash | |

Also record **Artemis version, client version/namespace, `journal-type`, OS/filesystem, data directory, disk/volume, message sizes, queue status, `eventId` inventory, and broker recovery logs**. These variables are essential to explain outcomes.

## 13. Confusing implementation mistakes

| Symptom | Likely cause | Actual check |
|---|---|---|
| Non-tx `send()` returns very fast, but messages disappear after crash | Client non-blocking, broker non-tx sync false, wrong volume | Read effective client config, journal sync, and storage |
| Tx `send()` succeeds but consumer sees no messages | Missing `session.commit()` or rolled back | Trace tx commit phase |
| `commit()` times out, yet message is in the queue | Reply lost after broker committed | Mark UNKNOWN, retry with same `eventId`, idempotent consumer |
| Persistent message gone after restart | ACKed/expired, queue auto-deleted, wrong address type or volume | Check queue metadata, journal recovery, DLQ, and expiry |
| Producer p99 rises when sync is enabled | Slow disk fsync, journal backend, batch size, workload | Measure I/O, commit latency, throughput, safe tuning |
| Failover to another node loses messages | HA replication/shared storage insufficient | Check topology, synchronization/failover state |
| Queue durable yet non-persistent messages fail to recover | Confusing queue durability with message delivery mode | Send `PERSISTENT` and retest |
| `sync=false` survived 100 restarts without losing data | OS flushed in time, especially on clean stops | Do not infer power-loss guarantees from that test |
| Consumer hits DB twice despite `sync=true` | DB committed before JMS ack; valid redelivery | Unique `eventId` and DB idempotency |
| Backed up only journal, lost large-message data | Backup missed storage paths | Back up/restore the full set of data directories |

## 14. Pre-production checklist

- [ ] Critical flows distinguish `send` returned, broker confirmation, JMS transaction commit, and journal sync.
- [ ] Persistence is enabled; messages needing durability use `DeliveryMode.PERSISTENT` and appropriate durable destinations/queues.
- [ ] `journal-sync-non-transactional` is explicitly set per non-tx send goals.
- [ ] `journal-sync-transactional` is explicitly set per tx commit/ack goals.
- [ ] Effective Artemis client `blockOnDurableSend` satisfies the non-tx persistent send confirmation policy.
- [ ] Correct Artemis client artifact and `javax.jms` or `jakarta.jms` namespace selected; never mixed with Classic client.
- [ ] `send()` inside a transacted Session is never treated as a successful publish prior to commit.
- [ ] On unknown commit outcomes, retries keep a stable `eventId` and downstream is idempotent.
- [ ] JMS transactions are not confused with database transactions; outbox/idempotency verified where needed.
- [ ] Data directories for journal/bindings/pages/large messages persist across restarts and align with HA/backup.
- [ ] Crash/recovery tested against a documented failure model, not just graceful stops.
- [ ] Send/commit latency, disk/journal sync, and throughput measured under the same workload.
- [ ] Durability guarantees are never lowered for performance without evaluating business impact.

## 15. References

1. [Apache ActiveMQ Artemis — Persistence](https://artemis.apache.org/components/artemis/documentation/latest/persistence.html): journal types, persistent store, and `journal-sync-*`.
2. [Apache ActiveMQ Artemis — Configuration Reference](https://artemis.apache.org/components/artemis/documentation/latest/configuration-index.html): journal and broker properties.
3. [Apache ActiveMQ Artemis — Using JMS](https://artemis.apache.org/components/artemis/documentation/latest/using-jms.html): JMS producer/consumer and connection factory.
4. [Apache ActiveMQ Artemis — Flow Control](https://artemis.apache.org/components/artemis/documentation/latest/flow-control.html): producer buffering/confirmation and flow control.
5. [JMS `Session` API](https://docs.oracle.com/javaee/7/api/javax/jms/Session.html): `SESSION_TRANSACTED`, `commit`, and `rollback`.
6. [JMS `DeliveryMode` API](https://docs.oracle.com/javaee/7/api/javax/jms/DeliveryMode.html): `PERSISTENT`/`NON_PERSISTENT` semantics.

> **Remember:** `PERSISTENT` says the message **should be persisted**, `session.commit()` confirms the **JMS transaction**, `journal-sync-transactional`/`journal-sync-non-transactional` determine **when the broker requests journal synchronization**, and `blockOnDurableSend` determines **whether the client waits for the send response**. Align those boundaries properly, test recovery on real storage, and always prepare idempotency for unknown commit outcomes.
