# Recovering Consumers, Subscriptions, and Transactions After Failover

> **Chapter:** High Availability  
> **Scope:** Recovering **JMS consumers**, **durable topic subscriptions**, and **transaction/acknowledgment state** after Apache ActiveMQ Artemis fails over from primary to backup; contrasting differences with ActiveMQ Classic. The focus is not on building a cluster from scratch, but on **which messages remain, who is authorized to receive them again, when to commit, and how to verify non-duplicate processing**.

## 1. After Failover Finishes, Does the Application Truly Resume in the Right Place?

Order Worker is reading queue `orders.to-process` on an Artemis primary. The worker receives message `E-101` and begins writing to the database before committing JMS. The primary stops; the backup activates. Afterward, the worker reconnects and may receive `E-101` again.

For a durable topic subscriber, failure is even subtler: a subscription received earlier events while the broker had to retain a backlog during app downtime; when the backup takes over, the new subscriber must reattach to the **exact same subscription** rather than creating a brand-new subscription under a different name or client ID.

**Five recovery states are five separate tasks:**

| Layer | Question to Answer | What Must Not Be Inferred |
|---|---|---|
| **Broker HA** | Did the backup take over the **appropriate persistent data, bindings, and transaction state**? | An open broker port does not prove it uses the right store/synchronized replica |
| **JMS connection** | Did the client locate the new primary and complete handshake/authentication? | TCP connected does not prove queue/subscription correctness |
| **Consumer/subscription** | Has the consumer reopened; for topics, was the subscription identity preserved? | Recreating a Java consumer object does not recover the backlog of a differently named subscription |
| **Acknowledgment/transaction** | Did the received message and pre-failure JMS commit/ACK finish, or is it uncertain? | A successful `receive()` does not mean the message was ACKed |
| **Business effect** | Did the DB, payment, or side effect commit? Is it safe to rerun? | JMS failover cannot roll back a database transaction outside the JMS session |

```mermaid
sequenceDiagram
    participant C as JMS Consumer
    participant P as Artemis Primary
    participant B as Artemis Backup
    participant DB as Business DB
    C->>P: Receive E-101 (JMS uncommitted)
    C->>DB: Write business side effect
    Note over P: Primary stops operating
    B-->>B: Promote when HA conditions are met
    C--xP: Connection lost / failover
    C->>B: Reconnect, reopen session + consumer
    B->>C: May redeliver E-101
    C->>DB: Idempotency check E-101
    C->>B: Commit/ACK when safe
```

**Key takeaway:** HA helps **keep the service running** and protects a subset of broker state per storage/replication policy; it does **not** automatically promise "each message is processed exactly once" when consumers or networks fail between commit points.

## 2. Recoverability Depends on How the Broker Protects Its Store

Before inspecting consumers, identify which Artemis HA mechanism is in use. Never infer that two broker containers automatically give the backup all queues, subscriptions, and transactions.

### 2.1. Shared Store vs. Replication

| Criterion | Artemis Shared-Store HA | Artemis Replication HA |
|---|---|---|
| Durable data source | Primary/backup access the same shared storage with mutual-exclusion controls | Primary streams required state to backup over replication link |
| Condition for backup takeover | Primary relinquishes store/lock ownership; backup allowed to open store | Backup eligible and sync/quorum/HA policy permits activation |
| Risks to manage | Shared storage availability, locking, fencing, I/O, preventing dual writes | Replication lag/sync state, network partitions, split-brain, quorum, separate disks |
| If backup starts without synced data | Must never open a different store claiming it is the same message store | Must never silently activate an empty replica claiming the backlog is preserved |
| What to observe | Store identity/lock owner, journal/bindings, active broker | Replication sync, backup activation, journal/bindings, broker identity/quorum |

In both models, **persistent messages + durable queues/subscriptions + consistent broker HA state** are prerequisites for testing backlog recovery. `NON_PERSISTENT` messages, temporary queues, connection/session objects, and in-memory application state are **not** made durable merely by having a backup.

Modern Artemis 2.x releases have different HA variants/policies; `<ha-policy>` structure, node/`cluster-connection` settings, quorum, failback, and synchronization must be verified against the **exact running version**. The example below shows **only the shared-store HA policy section**, not a complete `broker.xml`:

```xml
<!-- PRIMARY: insert this element inside <core> of primary broker.xml -->
<ha-policy>
    <shared-store>
        <primary/>
    </shared-store>
</ha-policy>
```

```xml
<!-- BACKUP: use on backup with compatible shared store -->
<ha-policy>
    <shared-store>
        <backup/>
    </shared-store>
</ha-policy>
```

These two fragments are **not sufficient to deploy HA**: you still need cluster connectors, compatible storage paths/locking, permissions, acceptors, HA pair identity, takeover tests, and fencing. If using replication instead of shared store, **do not apply** shared-store fragments and never point both nodes to the same data directory. Never run two active brokers writing to the same journal.

### 2.2. Data That Must Survive Failover

For consumers to resume with accurate state, check at minimum:

- **Queue message store and bindings:** durable queues still exist; un-ACKed/uncommitted persistent messages remain.
- **Durable topic subscription metadata:** subscription queues, client IDs/subscription names, per-subscription backlogs, and routing types.
- **Transaction records:** committed sends/ACKs versus uncommitted or prepared XA transactions.
- **Scheduled redelivery, DLQ, expiry, paging, and large-message storage:** sufficient store/replicated data exists to restore the full message lifecycle.
- **Security/connector configuration:** new clients connect to the promoted primary using the same app identity and matching permissions.

Never look only at one queue's `message count` while ignoring **durable subscription backlogs**, page cursors, or delivering messages. A freshly auto-created queue can report count 0 and make the app appear "healthy" while the old subscription's data sits in another store/queue.

### 2.3. Promotion, Failback, and Split-Brain Risk

**Failover** is the backup taking over when the primary stops serving per HA policy conditions. **Failback** is returning control to the old primary under controlled coordination when appropriate; not every deployment allows automatic failback. Network partitions can cause two nodes to both *believe* they are allowed to serve if quorum/fencing is improperly designed.

When testing, do not merely kill the primary and run a producer: confirm a **single active node**, clients route to that node, and un-ACKed data does not split into two independent branches. Never start the old primary alongside an active backup without a topology rejoin/failback plan.

## 3. Recovering Queue Consumers: What Happens to In-Flight Messages?

A queue consumer is a **runtime subscription** to a queue; Java `Connection`, `Session`, and `MessageConsumer` objects can become invalid on broker failure. A JMS provider supporting reconnect/failover may automatically recover part of those resources; otherwise, the application must **close old handles, create new sessions, and reconnect within bounded limits**.

### 3.1. Message State Matrix Around Failure Time

| State Right Before Failure | What Can Happen After Backup Takeover | Handling Strategy |
|---|---|---|
| Persistent message still **ready**, undelivered | Message remains eligible for delivery if HA store/replication preserved it | New consumer receives normally |
| Message `receive()`d yet **un-ACKed/uncommitted** | Delivery may return to the queue and redeliver | Accept duplicate delivery, enforce business idempotency |
| Consumer committed JMS successfully and broker durably persisted result | Message should not redeliver solely due to valid failover | Check transaction/ACK evidence and test per fault mode |
| Consumer called `commit()`, lost connection before response | **Unknown outcome:** commit may or may not have happened | Do not guess; reconcile via inbox/idempotency and DB/broker state |
| Transaction rolled back prior to failure | Message eligible for redelivery per policy | Never produce a new message via producer just to "retry" |
| Message expired (TTL) or moved to DLQ | May no longer appear in ready queue | Inspect expiry/DLQ and timestamps; do not assume HA lost it |
| `NON_PERSISTENT` message | Crash survival varies by runtime/HA; no durability promise | Use only where loss is acceptable |

On the broker, an **acknowledgment only counts once accepted by the broker for that session/transaction**. In the app, `onMessage` returning or logging "done" before the transaction actually commits does not prove the broker recorded the ACK.

### 3.2. JMS Modes You Must Understand During Failover

| Mode | What to Control After Reconnect/Failover |
|---|---|
| `AUTO_ACKNOWLEDGE` | Provider ACKs per contract upon message receipt/listener return or sync receive; not atomic with external databases |
| `CLIENT_ACKNOWLEDGE` | `message.acknowledge()` normally ACKs **all messages received on the session**, not just that single message; be very careful with multiple in-flight messages |
| `Session.SESSION_TRANSACTED` | `session.commit()` ACKs deliveries in the JMS transaction; rollback triggers broker redelivery. Commit during failover can fail/be indeterminate |
| JTA/XA | Transaction manager coordinates JMS + other resources when **genuinely enlisted in XA**; prepared branches need dedicated transaction recovery |

**Lab recommendation:** use a **transacted `Session`**, one consumer, process one message sequentially, then `commit()`; if the JMS session breaks, create a new one rather than reusing the old object. For higher throughput, scale the **number of independent sessions/consumers**, never sharing one JMS `Session` across multiple threads.

### 3.3. JMS Headers Are Only Observability Aids

`JMSRedelivered` indicates a redelivered message, and `JMSXDeliveryCount` usually reflects delivery attempts when provided. Both help spot post-failover retries, yet are **not idempotency keys**:

- A relay may republish the **same logical event** as a new JMS message: `JMSRedelivered=false` even though the business event was already processed.
- `JMSMessageID` can change on a new producer send.
- How delivery counts behave across crashes/failovers, rollbacks, policies, or upgrades must be verified for your exact provider/version.

Use a **business-assigned stable `eventId` or `commandId`**, stored as a message property and in the DB inbox. Upon receiving a duplicate, the consumer still commits/ACKs the message after verifying the side effect already completed.

## 4. Durable Topic Subscriptions: Must Recover the **Exact Identity**

Queues retain messages for any authorized consumer; publish/subscribe **topics** depend on whether a subscription already existed. With a **durable topic subscription**, the broker retains a backlog for the logical subscription while the consumer is offline, provided the subscription was registered before publication and the broker preserves subscription state.

### 4.1. Topic Address, Subscription Queue, and Consumer Session

In Artemis, a JMS topic typically maps to a **multicast address**. Each durable subscription corresponds to a broker-managed subscription queue/binding that holds messages not yet confirmed by that subscriber.

```mermaid
flowchart TD
    P["Producer publishes PERSISTENT<br/>Topic orders.changed"] --> A["Artemis MULTICAST address<br/>orders.changed"]
    A --> S1["Durable subscription<br/>billing-v1"]
    A --> S2["Durable subscription<br/>analytics-v1"]
    S1 --> C1["Billing consumer<br/>may be offline"]
    S2 --> C2["Analytics consumer"]
```

Therefore:

- `Connection`/`Session`/`MessageConsumer` are **runtime objects** that can drop and be recreated.
- The durable subscription queue/backlog is **broker state** that survives disconnects/failovers if HA storage is sound.
- On reconnect, the consumer must open the **same logical durable subscription**, rather than creating a new subscription expecting the old backlog to migrate automatically.

### 4.2. Client ID and Subscription Name Form Part of the Identity Key

For an **unshared durable subscription** in JMS, identity ties to the **client identifier** and **subscription name** (alongside compatible topic, selector, and `noLocal` constraints). In the lab:

```text
clientID         = billing-worker-prod-01
subscriptionName = order-changed-billing-v1
topic            = orders.changed
```

When opening a new connection after failover, the app uses the **exact `clientID` and `subscriptionName`** to resume draining the backlog. Replacing `billing-worker-prod-01` with a fresh UUID on every pod restart creates a **different logical subscription**, leaving the old backlog operationally "orphaned".

| After Failover/Restart | Expected Outcome |
|---|---|
| Same `clientID` + `subscriptionName`, same topic/selector | Consumer reattaches to old subscription and resumes un-ACKed messages |
| Changed `clientID` but kept `subscriptionName` | Registers a separate subscription; old backlog does not transfer |
| Kept `clientID` but changed `subscriptionName` | Creates a new subscription, losing link to old backlog |
| Calling `unsubscribe(subscriptionName)` | **Deletes subscription** and backlog per broker/JMS semantics; never use to "reconnect" |
| Two unshared consumers sharing same client ID/subscription concurrently | Subject to exclusivity constraints and can error/kick each other; design sharing or ownership |
| Subscription never existed, producer publishes with no subscriber | Durable topics do not retroactively store messages for a "future" subscriber |

**Never use `UUID.randomUUID()` as `clientID` on every container boot.** Stable names must come from configuration/deployment inventory while avoiding collisions between two active replicas. For **unshared durable**, normally only **one active consumer** serves a logical subscription. To have multiple replicas share work concurrently, consider **shared durable subscriptions** and verify client/broker support rather than sharing a client ID on the unshared API.

### 4.3. How Shared Durable Differs from Unshared Durable

Jakarta Messaging (JMS 2.0+) provides:

```java
// Unshared durable: one active consumer for the logical subscription.
MessageConsumer exclusive =
        session.createDurableConsumer(topic, "order-changed-billing-v1");

// Shared durable: multiple consumers can split messages of the same
// logical subscription if runtime/provider supports and config matches.
MessageConsumer shared =
        session.createSharedDurableConsumer(
                topic, "order-changed-billing-shared-v1");
```

These two snippets illustrate **two different choices**, not creating both in one session for the same subscription. With shared durable, each message in the backlog of **one logical subscription** is delivered to one participating consumer for load sharing; it is not broadcast to every replica like **separate** durable subscriptions.

When scaling, clarify:

1. Multiple **separate subscriptions** so each system (Billing/Analytics) gets a full copy?
2. Or one **shared subscription** so multiple Billing workers split processing?
3. Is Client ID used or omitted, and how does the provider key shared subscriptions by name/client ID?
4. Is **ordering per aggregate** required? Multiple shared consumers can make completion order differ from publication order.

Never convert an existing unshared durable subscription with a live backlog to shared durable simply by swapping the API call assuming zero data loss. Plan identity/binding migration, selectors, backlog draining, cutover, and verify subscriber semantics on your exact Artemis version.

### 4.4. Do Not Alter Selectors/Topics Mid-Recovery Without a Plan

An existing durable subscription is tied to its topic, message selector, and `noLocal` setting. Changing them can require replacing the subscription; depending on the provider/API, that may fail or delete/recreate the binding. **Never** edit a selector mid-failover to "quickly patch a bug": snapshot the backlog and review migration policy first.

### 4.5. Broker Configuration for Both Destination Types

Example entries inside the **existing** `<addresses>` block of Artemis `broker.xml`:

```xml
<address name="lab.ha.orders">
    <anycast>
        <queue name="lab.ha.orders"/>
    </anycast>
</address>
<address name="lab.ha.events">
    <multicast/>
</address>
<address name="DLQ">
    <anycast>
        <queue name="DLQ"/>
    </anycast>
</address>
```

Queue `lab.ha.orders` serves the queue test; JMS topic `lab.ha.events` uses the multicast address. Durable subscription queues may be created by the broker when clients subscribe per auto-create/authorization policy; if auto-create is restricted, pre-provision the subscription/binding **before producers publish**. Do not assume `session.createTopic(...)` on the client creates a durable subscription on the broker.

Add the lab redelivery policy inside the existing `<address-settings>` block:

```xml
<address-setting match="lab.ha.#">
    <dead-letter-address>DLQ</dead-letter-address>
    <max-delivery-attempts>6</max-delivery-attempts>
    <redelivery-delay>2000</redelivery-delay>
    <redelivery-delay-multiplier>2.0</redelivery-delay-multiplier>
    <max-redelivery-delay>30000</max-redelivery-delay>
</address-setting>
```

This is a **test** policy (6 deliveries total including the first attempt, nominal delays 2→4→8→16→30s). Ensure the DLQ exists, broker persistence is enabled, storage/journal is durable, and the backup receives this state per HA topology. When a transaction rolls back after failover, messages may redeliver delayed per policy rather than appearing immediately in the ready queue.

## 5. Post-Failover Transactions: Do Not Equate Broker HA with Atomic Commits

A JMS **transacted `Session`** groups sends/receives/ACKs on that session into a **local JMS transaction**. `commit()` finalizes the JMS transaction, yet if the connection dies right as the commit request goes out, the client may **not know** whether the broker recorded it.

### 5.1. Three Critical Failure Windows

```text
Consumer receives E-101
    |
    v
Business DB transaction COMMIT
    |
    |  [Window A: JVM dies before JMS commit -> may redeliver]
    v
JMS session.commit()
    |
    |  [Window B: connection dies between commit and reply -> unknown outcome]
    v
JMS commit acknowledged to client
```

| Failure Point | Business DB | JMS ACK/Transaction | Safe Handling |
|---|---|---|---|
| Before DB commit | Can roll back | JMS uncommitted | Roll back JMS; message can redeliver |
| DB committed, died before JMS commit | **Committed** | **Incomplete** | Redelivery → check inbox; skip duplicate side effect |
| During JMS `commit()`, connection drops | **Committed** | **Unknown outcome** | Do not assume message ACKed/lost; create new session, idempotency |
| JMS commit succeeded, service returns HTTP error | **Committed** | ACKed | Do not resend logical command with a new ID |
| JMS ACK before DB commit (anti-pattern) | Can roll back | Broker already removed message | **Risk of lost business effect**; avoid this order |

When an app processes events by transferring funds, refunding, or writing external databases, it needs a **durable inbox/unique business key record**. Non-XA pattern: within one DB transaction, insert inbox + side effect, **commit DB first**, then call `session.commit()` to ACK JMS. Crashing between those two steps can cause duplicate delivery without causing duplicate side effects.

**Never call `session.commit()` before the DB side effect actually commits.** That ordering easily drops unrecoverable work because the broker believes the message is done.

### 5.2. JMS Producer Mid-Commit During Failover

For producers using `SESSION_TRANSACTED`, multiple `send()` calls do not become committed messages until `session.commit()`. If failover causes `commit()` to error/lose its reply:

- The transaction may have rolled back, or committed with a lost confirmation, depending on timing/provider.
- **Never** reuse a broken `Session` assuming the old transaction can continue.
- **Never** blindly republish with a new `eventId`: that can create duplicate business events.
- For critical DB-backed events, use a **transactional outbox**, keep the event ID stable, retry once a new connection is established, and rely on a consumer inbox.

Artemis native failover can automatically recover connections/sessions under supported conditions, yet **does not guarantee every in-progress transaction replays/commits intact**. The app must handle exceptions/rollbacks and re-establish clean transaction boundaries.

### 5.3. Prepared XA/JTA Transactions Cannot Simply Be "Rolled Back" Post-Failover

With **XA/JTA distributed transactions**, a transaction manager (TM) coordinates multiple `XAResource`s, such as a JDBC DB + Artemis. A transaction may sit in the **prepared/in-doubt** phase when the primary dies. Backup recovery of broker store/replicated transaction records is only half the puzzle; the TM also needs a **durable recovery log**, connectivity to the right RM post-failover, and commit/rollback resolution by `Xid`.

```mermaid
sequenceDiagram
    participant TM as Transaction Manager
    participant DB as Database XA RM
    participant A as Artemis Primary
    participant B as Artemis Backup
    TM->>DB: prepare(Xid)
    DB-->>TM: XA_OK
    TM->>A: prepare(Xid)
    A-->>TM: XA_OK
    Note over A,B: Primary fails; backup takes over persisted XA state
    TM->>B: recover / locate prepared Xid
    Note over TM: Read decision from recovery log
    TM->>B: commit/rollback(Xid) per decision
    TM->>DB: complete remaining branch
```

Operational recommendations:

1. Confirm **which transactions use local JMS** and which truly enlist in JTA/XA; `@Transactional` alone does not turn a manually opened connection into XA.
2. The TM recovery module needs credentials, RM identity/connection recovery, and endpoints reaching the new primary.
3. With prepared XA branches, **never** wipe journals or arbitrarily force commit/rollback; doing so can create **heuristic mixed outcomes** if the DB already committed the peer branch.
4. Reconcile `Xid`, TM logs, broker prepared transactions, and DB recovery state before manual intervention.

**Boundary:** a successful broker failover does not heal transactions committed on another database or 2PC decisions missing from TM logs. And a Saga spanning services must not be mistaken for XA simply because messages pass through one Artemis cluster.

## 6. Idempotency: Making Consumers Safe Against Post-Failover Duplicates

An application often cannot distinguish these two events via JMS alone:

- Message `E-101` was **redelivered** by the broker after an incomplete ACK/commit.
- An outbox relay lost a send reply and **republished** `E-101` as a new physical message.

In both cases, the Java consumer must process the **same logical `eventId`** at most once **at the business effect layer**.

### 6.1. Sample PostgreSQL Schema for Inbox

Run on the **consumer lab database**, not on the broker:

```sql
CREATE TABLE consumer_inbox (
    consumer_key VARCHAR(128) NOT NULL,
    event_id     UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_key, event_id)
);

CREATE TABLE processed_orders (
    event_id     UUID PRIMARY KEY,
    order_id     VARCHAR(64) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

To handle redelivery of `E-101` without writing twice, the consumer executes **one DB transaction**:

```sql
BEGIN;
INSERT INTO consumer_inbox (consumer_key, event_id)
VALUES ('queue-orders-worker', '00000000-0000-0000-0000-000000000101')
ON CONFLICT DO NOTHING;

-- Only when inbox INSERT adds one row:
INSERT INTO processed_orders(event_id, order_id)
VALUES ('00000000-0000-0000-0000-000000000101', 'O-1001');
COMMIT;
```

This SQL illustrates the **new-event branch**. In real code, inspect the row count returned by the inbox `INSERT`; when 0, **skip** `INSERT processed_orders`. Use real UUIDs from the `eventId` property; `0000...0101` is only a valid sample UUID.

After the DB transaction commits, **only then** call JMS `session.commit()`. If the broker redelivers after failover, the inbox already holds the key, so the consumer skips the side effect while still committing JMS to stop infinite redelivery.

### 6.2. Event Idempotency Alone Is Not Enough for Payments

If the same business command is emitted under **two different event IDs**, the inbox sees two distinct events. Payment Service therefore also needs `paymentIdempotencyKey` or a unique business key on `orderId + paymentStepId`; Inventory Service uses a unique reservation key. `JMSXDeliveryCount` cannot substitute for those keys.

## 7. Java Lab: Recreating JMS Consumers and Reattaching Durable Subscriptions

This example implements **a consumer process** reading from queue `lab.ha.orders` or durable topic `lab.ha.events`, writing inbox + result to PostgreSQL, and **only then committing JMS**. When the JMS provider reports a broken session/connection, the program closes old handles, sleeps briefly, and opens a fresh connection/session/consumer.

**Prerequisites:** JDK 17, Maven; a lab Artemis broker **already configured for HA with functional reconnect topology**. `BROKER_URL` must be a bootstrap URI suited to your client and deployment; passing only the primary URI when starting **a fresh process after that primary already died** may fail to locate the backup. For Artemis Core HA clients, backup connector discovery, seed addresses, and reconnect options must be verified on your **exact client/broker version**.

### 7.1. Maven

Create `pom.xml` in an **independent** lab project. Versions Artemis client 2.38.0 and PostgreSQL JDBC 42.7.4 are pinned for illustration; real deployments should use tested JDK-compatible, patched versions.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.messaging</groupId>
    <artifactId>artemis-ha-consumer-lab</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.38.0</version>
        </dependency>
        <dependency>
            <groupId>org.postgresql</groupId>
            <artifactId>postgresql</artifactId>
            <version>42.7.4</version>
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

### 7.2. Consumer with Local JMS Transaction and DB Inbox

Create `src/main/java/FailoverAwareConsumer.java`:

```java
import jakarta.jms.Connection;
import jakarta.jms.Destination;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.Topic;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;

public final class FailoverAwareConsumer {
    private static final String QUEUE = "lab.ha.orders";
    private static final String TOPIC = "lab.ha.events";
    private static final String CONSUMER_KEY = "orders-projection-v1";

    private static String requireEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing env " + name);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1 ||
                (!"queue".equals(args[0]) &&
                 !"durable-topic".equals(args[0]))) {
            throw new IllegalArgumentException(
                "Usage: queue | durable-topic");
        }
        boolean topicMode = "durable-topic".equals(args[0]);
        String brokerUrl = requireEnv("BROKER_URL");
        String brokerUser = requireEnv("BROKER_USER");
        String brokerPassword = requireEnv("BROKER_PASSWORD");
        String jdbcUrl = requireEnv("JDBC_URL");
        String dbUser = requireEnv("DB_USER");
        String dbPassword = requireEnv("DB_PASSWORD");

        // Stable across restarts for the *same* unshared subscription.
        String clientId = topicMode ? requireEnv("JMS_CLIENT_ID") : "";
        String subscriptionName = topicMode
                ? requireEnv("JMS_SUBSCRIPTION_NAME") : "";

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);
        try {
            while (!Thread.currentThread().isInterrupted()) {
                try (Connection connection =
                             factory.createConnection(
                                 brokerUser, brokerPassword)) {

                    if (topicMode) {
                        connection.setClientID(clientId);
                    }
                    try (Session session = connection.createSession(
                            true, Session.SESSION_TRANSACTED)) {

                        Destination destination = topicMode
                                ? session.createTopic(TOPIC)
                                : session.createQueue(QUEUE);
                        try (MessageConsumer consumer = topicMode
                                ? session.createDurableConsumer(
                                      (Topic) destination, subscriptionName)
                                : session.createConsumer(
                                      (Queue) destination)) {

                            connection.start();
                            System.out.println(
                                "CONSUMER_READY mode=" + args[0]);
                            receiveLoop(consumer, session,
                                        jdbcUrl, dbUser, dbPassword);
                        }
                    }
                } catch (JMSException failedSession) {
                    // Never reuse broken session/consumer after JMS failure.
                    System.err.println("JMS_RECONNECT_REQUIRED type="
                            + failedSession.getClass().getSimpleName());
                    Thread.sleep(2000L); // Reconnect backoff only, not message retry.
                }
            }
        } finally {
            factory.close();
        }
    }

    private static void receiveLoop(MessageConsumer consumer,
                                    Session session,
                                    String jdbcUrl,
                                    String dbUser,
                                    String dbPassword)
            throws JMSException, InterruptedException {
        while (!Thread.currentThread().isInterrupted()) {
            Message message = consumer.receive(3000L);
            if (message == null) {
                continue;
            }

            String eventIdText = message.getStringProperty("eventId");
            String orderId = message.getStringProperty("orderId");
            int deliveryCount = message.propertyExists("JMSXDeliveryCount")
                    ? message.getIntProperty("JMSXDeliveryCount") : -1;
            System.out.printf(
                "DELIVERY eventId=%s count=%d redelivered=%s%n",
                eventIdText, deliveryCount, message.getJMSRedelivered());

            try {
                UUID eventId = UUID.fromString(eventIdText);
                if (orderId == null || orderId.isBlank()) {
                    throw new IllegalArgumentException("Missing orderId");
                }

                boolean firstTime = applyOnceInDb(
                    jdbcUrl, dbUser, dbPassword, eventId, orderId);
                System.out.printf("DB_COMMIT_OK eventId=%s fresh=%s%n",
                                  eventId, firstTime);

                // Optional fault-injection: only for isolated lab.
                long pauseMs = Long.parseLong(
                    System.getenv().getOrDefault(
                        "TEST_PAUSE_BEFORE_JMS_COMMIT_MS", "0"));
                if (pauseMs > 0 && pauseMs <= 30000) {
                    Thread.sleep(pauseMs);
                }

                session.commit(); // ACK belongs to JMS local transaction.
                System.out.printf("JMS_COMMIT_OK eventId=%s fresh=%s%n",
                                  eventId, firstTime);
            } catch (SQLException | IllegalArgumentException failure) {
                // Business DB didn't reach successful completion:
                // roll back JMS delivery, let broker redelivery/DLQ policy work.
                System.err.println("DB_OR_PAYLOAD_FAILED type="
                        + failure.getClass().getSimpleName());
                session.rollback();
            }
            // JMSException in commit()/rollback() propagates to outer loop.
            // The commit outcome may be unknown; reconnect and rely on inbox.
        }
    }

    private static boolean applyOnceInDb(
            String jdbcUrl, String dbUser, String dbPassword,
            UUID eventId, String orderId) throws SQLException {
        try (java.sql.Connection db =
                     DriverManager.getConnection(
                             jdbcUrl, dbUser, dbPassword)) {
            db.setAutoCommit(false);
            try {
                int inserted;
                try (PreparedStatement claim = db.prepareStatement("""
                        INSERT INTO consumer_inbox(consumer_key, event_id)
                        VALUES (?, ?)
                        ON CONFLICT DO NOTHING
                        """)) {
                    claim.setString(1, CONSUMER_KEY);
                    claim.setObject(2, eventId);
                    inserted = claim.executeUpdate();
                }

                if (inserted == 1) {
                    try (PreparedStatement effect = db.prepareStatement("""
                            INSERT INTO processed_orders(event_id, order_id)
                            VALUES (?, ?)
                            """)) {
                        effect.setObject(1, eventId);
                        effect.setString(2, orderId);
                        effect.executeUpdate();
                    }
                }
                db.commit(); // Inbox and effect COMMIT together.
                return inserted == 1;
            } catch (SQLException error) {
                db.rollback();
                throw error;
            }
        }
    }
}
```

**What the program demonstrates accurately:**

1. In `queue` mode: opens a fresh consumer on `lab.ha.orders` after detecting a JMS session failure. In `durable-topic` mode: recreates the **exact same client ID/subscription name**; never calls `unsubscribe()` on reconnect.
2. One `Session` is used on **one thread**, sequentially; `SESSION_TRANSACTED` ensures JMS deliveries are ACKed only once `session.commit()` completes per provider.
3. DB writes `consumer_inbox` and `processed_orders` **in the same transaction**. On redelivery after DB commit, `ON CONFLICT DO NOTHING` returns 0; the program avoids creating a duplicate effect row.
4. Losing JMS confirmation after `session.commit()` is an **unknown outcome**; the program does not guess it was ACKed, instead opening a new session and relying on the inbox if redelivered.
5. `TEST_PAUSE_BEFORE_JMS_COMMIT_MS` is strictly for lab fault injection: pauses **after DB commit but before JMS commit** to make crash/failover simulation easier. **Never enable** in production.

**What the program does not promise:** it does not build an Artemis HA cluster, configure quorum/fencing, guarantee bootstrap URI discovery on cold start, provide Spring Boot graceful shutdown/lifecycle, or turn local DB + local JMS into XA. Production needs connection timeouts, retry budgets, readiness, observability, secrets/TLS, connection pools, and backpressure.

### 7.3. Test Producer for Queues and Topics

To generate messages with stable `eventId`s, write `src/main/java/HaTestPublisher.java`:

```java
import jakarta.jms.Connection;
import jakarta.jms.DeliveryMode;
import jakarta.jms.MessageProducer;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
import java.util.UUID;

public final class HaTestPublisher {
    public static void main(String[] args) throws Exception {
        if (args.length != 2 ||
                (!"queue".equals(args[0]) &&
                 !"topic".equals(args[0]))) {
            throw new IllegalArgumentException(
                "Usage: queue|topic <orderId>");
        }
        String url = System.getenv("BROKER_URL");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        if (url == null || user == null || password == null) {
            throw new IllegalArgumentException("Set broker env vars");
        }

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        try (Connection connection =
                     factory.createConnection(user, password);
             Session session = connection.createSession(
                     false, Session.AUTO_ACKNOWLEDGE)) {

            jakarta.jms.Destination destination =
                    "topic".equals(args[0])
                        ? session.createTopic("lab.ha.events")
                        : session.createQueue("lab.ha.orders");
            try (MessageProducer producer =
                         session.createProducer(destination)) {
                producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                producer.setTimeToLive(0L);
                TextMessage message =
                        session.createTextMessage("OrderChanged:" + args[1]);
                message.setStringProperty(
                        "eventId", UUID.randomUUID().toString());
                message.setStringProperty("orderId", args[1]);
                producer.send(message);
                System.out.println("PUBLISHED eventId="
                        + message.getStringProperty("eventId"));
            }
        } finally {
            factory.close();
        }
    }
}
```

Use this publisher only to emit **new events** in the lab. To intentionally simulate a producer retrying **the same logical event**, preserve `eventId` (from a durable outbox or fixed value); **never** invoke this program with `UUID.randomUUID()` claiming the consumer should discard the new event; the inbox distinguishes them as two logical events.

### 7.4. Sample Run Commands

Only after the Artemis lab has **primary/backup HA**, broker queues/topics, and the PostgreSQL schema from section 6:

```bash
export BROKER_URL='tcp://127.0.0.1:61616'
export BROKER_USER='lab'
export BROKER_PASSWORD='replace-with-local-lab-secret'
export JDBC_URL='jdbc:postgresql://127.0.0.1:5432/ha_lab'
export DB_USER='ha_lab'
export DB_PASSWORD='replace-with-local-db-secret'

# Terminal A: queue consumer.
mvn -q compile exec:java \
  -Dexec.mainClass=FailoverAwareConsumer \
  -Dexec.args="queue"

# Terminal B: publish one message to queue.
mvn -q compile exec:java \
  -Dexec.mainClass=HaTestPublisher \
  -Dexec.args="queue O-1001"
```

To test **durable topic**:

```bash
# Terminal A: register subscription BEFORE publishing.
export JMS_CLIENT_ID='billing-lab-fixed'
export JMS_SUBSCRIPTION_NAME='orders-changed-v1'
mvn -q compile exec:java \
  -Dexec.mainClass=FailoverAwareConsumer \
  -Dexec.args="durable-topic"

# Terminal B, once subscription exists:
mvn -q compile exec:java \
  -Dexec.mainClass=HaTestPublisher \
  -Dexec.args="topic O-1002"
```

**The `BROKER_URL` path above is only a local example**, not a reliable HA bootstrap if that single endpoint dies. Across failovers, you need a tested native Artemis HA client/topology, or a connector/discovery bootstrap reachable to the new primary. Never copy a `localhost` example into production expecting newly started clients to find a backup on another host.

PowerShell equivalent uses `$env:BROKER_URL = '...'`, `$env:JDBC_URL = '...'` and `$env:BROKER_USER`, `$env:BROKER_PASSWORD`, `$env:DB_USER`, `$env:DB_PASSWORD`, `$env:JMS_CLIENT_ID`, `$env:JMS_SUBSCRIPTION_NAME`; Maven commands run with the same `-Dexec.mainClass`/`-Dexec.args`.

**How to test crashing after DB commit:** in the consumer lab, set `TEST_PAUSE_BEFORE_JMS_COMMIT_MS=15000` (must be set before starting the process), send a message, watch for `DELIVERY`, then stop the primary **per the HA test plan** during the pause window. Once the provider/session errors, check broker redelivery and confirm the DB has only one `processed_orders` row for that `eventId`. Never run this test against a production database or broker.

## 8. Failover Verification Scenarios: Must Measure Both Data and Subscriptions

The tests below must only run on **two Artemis nodes in a lab**, already verified to have **one active primary and one synced/takeover-eligible backup**, with filesystem or replication configured and tested separately. Create `PERSISTENT` messages and track exact `eventId`s. **Never** assume any arbitrary container stop triggers safe failover: with replication, ensure the backup is synchronized; with shared-store, ensure valid locking/fencing.

### 8.1. Minimum Test Matrix

| Case | Steps | PASS Evidence |
|---|---|---|
| **A. Queue backlog** | No consumers open; publish 5 persistent messages to `lab.ha.orders`; trigger backup takeover | Queue on new primary still shows 5 unconsumed messages, then consumer receives all `eventId`s |
| **B. Queue in-flight** | Consumer receives event, stops before `session.commit()`; fail over primary | Event redelivered or transaction handled per broker state; inbox has no duplicate effect for same event |
| **C. Durable offline** | Start durable consumer **to register** `clientID/subscriptionName`; stop consumer; publish 3 messages; fail over; reconnect with same identity | 3 messages retained for subscription and delivered on reopen without creating a new subscription |
| **D. Changed client ID** | With same backlog as Case C, open a **different** client ID in test instance | Cannot retrieve old subscription's backlog; management still shows old subscription requiring planned cleanup |
| **E. Unknown JMS commit** | Inject fault right when calling `session.commit()` | May see JMS exception, redelivery or not; DB inbox keeps side effect once |
| **F. Unknown producer commit** | Send in transacted session, sever connection around `commit()` | App does not guess; outbox/`eventId` and consumer inbox control retry |
| **G. Redelivery/DLQ** | Force a message to throw on every delivery | Redelivery count and delay follow policy; after budget expires, lands in DLQ rather than silently disappearing |
| **H. Failback/rejoin** | Bring old primary back after backup is active; fail back per policy | Single active owner, no split-brain, data/bindings/subscriptions remain intact |

**Special note on Case A:** when the pre-failover queue holds 5 messages, the right outcome is 5 messages **still present** at recovery; if a consumer is running concurrently, ready count may drop while delivering count rises. Pause consumers or use a browser/management rather than taking a point-in-time queue count and claiming lost messages.

### 8.2. Testing a Durable Subscription Across Real Offline Time

1. On the primary lab broker, run `FailoverAwareConsumer durable-topic` with `JMS_CLIENT_ID=billing-lab-fixed`, `JMS_SUBSCRIPTION_NAME=orders-changed-v1`.
2. Verify in Artemis management: the logical subscription queue/binding exists on `lab.ha.events` and consumer count increased.
3. Stop the consumer program **gracefully**, **without calling `unsubscribe`**. Consumer count drops to 0, yet the durable subscription/binding must persist.
4. Publish 3 events **after the subscription was registered**, while the consumer program is offline.
5. Wait for backup sync/takeover per scenario, then restart the consumer with the **exact same client ID and subscription name**.
6. Verify 3 event IDs are received, `consumer_inbox` has 3 corresponding rows, and subscription backlog drops after JMS commits.

If the subscriber receives 0 messages, check whether it **actually registered before publishing**, durable vs. non-durable, topic name/routing type, selector, `clientID`/`subscriptionName`, TTL/expiry, HA replication of bindings, and whether another consumer already consumed them. Never hastily invent a new subscription name; it can mask a backlog stranded on the old subscription.

### 8.3. Testing DB Commit Without JMS Commit

1. Clear **lab data only** per authorized DB/queue cleanup procedures; never delete a broker journal while running.
2. Start consumer with `TEST_PAUSE_BEFORE_JMS_COMMIT_MS=15000`.
3. Publish `E-201` and wait for logs:

   ```text
   DELIVERY eventId=E-201 count=1 redelivered=false
   DB_COMMIT_OK eventId=E-201 fresh=true
   ```

   `E-201` here is an illustrative name; the actual program generates a UUID. Use the **real UUID printed by the publisher**.

4. Stop the primary right inside the test window and let the backup take over; depending on failover/provider, the commit call may fail, block during reconnect, or succeed.
5. If the event redelivers, watch for `DB_COMMIT_OK ... fresh=false` followed by `JMS_COMMIT_OK` on the next delivery.
6. Query the DB:

   ```sql
   SELECT event_id, COUNT(*) FROM processed_orders
   GROUP BY event_id HAVING COUNT(*) > 1;

   SELECT consumer_key, event_id, processed_at
   FROM consumer_inbox
   ORDER BY processed_at DESC LIMIT 20;
   ```

   The `COUNT(*) > 1` query must return zero rows since `event_id` is the primary key. **Check both `fresh=false` logs and side-effect counts** to prove the inbox prevented duplicate processing; relying solely on `processed_orders`'s unique constraint does not confirm which code branch executed.

**Do not force a conclusion of "guaranteed double delivery"** if the test misses the timing window. The broker may have persisted the commit before primary stopped, or the provider may have recovered and committed cleanly. Repeat on the lab broker with targeted fault injection, recording timestamps/broker logs and event IDs; never alter business logic just to force duplicates.

### 8.4. Crashing After ACK Before DB Commit Is an Anti-Pattern

If an app implements `JMS ACK/commit → DB write` and the JVM dies in between, the broker may **not redeliver** even though the database was never updated. That is lost business work, not an HA bug. Never build production flows in that order. The lesson's rule is **DB commit + inbox first, JMS ACK second**, or true JTA/XA if atomic coordination across two resource managers is required.

## 9. Runbook for Recovering Consumers, Durable Subscriptions, and Transactions

During a real outage, do not blindly mass-restart consumers hoping "errors clear themselves". Follow **dependency order**:

### Step 1 — Prove One Valid Active Broker Exists

- Determine whether the primary node died or only lost app connectivity; separate **broker failure** from **network partition**.
- Confirm backup takeover per HA policy, synchronized/active status, valid journal/store identity, bindings, and paging/large messages.
- If the old primary is alive yet isolated, resolve **quorum/fencing** to prevent two actives; never allow clients to send to both sides.
- Check broker activation logs, backup logs, disks, journal recovery, and security/transport endpoints. Never wipe journals, paging directories, or open an empty store to resolve an outage.

### Step 2 — Restore Connectivity and JMS Resources

- Ensure clients have endpoints/discovery routes to the new primary. For native Artemis clients, verify topology updates, backup connectors, and reconnect settings; for load balancers/proxies, confirm targets truly shifted.
- Watch for auth/TLS and permission errors on the new broker; config drift from primary can let clients connect over TCP yet fail opening sessions/consumers.
- For any `Session` reporting an unrecoverable error, **close the old connection/session/consumer**, create fresh ones, and retry with backoff; avoid tight infinite loops spawning thousands of retries per second.
- Never stack an infinite application retry loop **on top of** infinite provider reconnects without timeouts/metrics; clarify which layer owns retries and controlled shutdown.

### Step 3 — Confirm Queues and Durable Subscriptions Exist

- For queues: inspect queue name, address, routing, durable binding, ready/delivering/scheduled counts, consumer count, and DLQ.
- For durable topics: locate the exact **client ID + subscription name**, subscriber binding/queue, and backlog; never call `unsubscribe` and recreate as a "fix".
- If using shared durable, check active consumer counts, load-sharing behavior, and reordering risk.
- If a subscription disappeared or was renamed, **halt business processing** to locate the root cause and recovery point; do not create a third subscription before knowing where the old backlog sits.

### Step 4 — Handle Transactions and In-Flight Messages

- Distinguish `AUTO_ACKNOWLEDGE`, `CLIENT_ACKNOWLEDGE`, transacted JMS, and JTA/XA; determine what committed pre-outage.
- For unknown local JMS ACK/commit, never delete business records or resend events with new IDs; let the broker redeliver per policy and rely on the inbox.
- For prepared XA, inspect TM recovery logs/`Xid` and let the transaction manager resolve them; **never manually force heuristic rollback/commit** without a coordinated decision.
- Check poison messages, redelivery policies, DLQ, and expiry; never bulk-replay the DLQ before fixing root causes.

### Step 5 — Re-Enable Processing Gradually and Reconcile

- Ramp up consumer concurrency gradually while watching throughput/latency/redeliveries/error rates. With huge backlogs, avoid a "thundering herd" overloading downstream services.
- Reconcile pre/post-outage `eventId` lists, DB inbox, DLQ, durable backlogs, and business state.
- Record actual RPO/RTO: which persistent data survived, time until consumers resumed steady processing, and any duplicate/late events.
- Only purge/clean up subscriptions after ownership and retention are verified and approved.

## 10. Metrics and Alerts: Do Not Measure Only How Long Until the Broker Opens a Port

| Group | Metrics/Logs to Watch | Danger Signals |
|---|---|---|
| HA broker | Primary/backup role, sync/activation, store lock owner, quorum/fencing logs | Zero actives, unsynced backup, two nodes fighting for active |
| Client reconnect | Connection failures, reconnect attempts, reconnect latency, current endpoint | Connection loops, stuck pointing at dead primary, TLS/auth mismatch |
| Queue | Ready/delivering/scheduled counts, messages added/acknowledged, consumers | Growing backlog while consumers fail to commit |
| Durable subscriptions | Subscription name/clientID, active/inactive consumers, pending per subscription | Subscription renamed on every restart, orphaned backlog with no consumer |
| JMS transactions | Commit/rollback failures, unknown outcomes, redelivery count | Spike in `commit()` errors after failover |
| Inbox/DB | Duplicate event count, DB commit errors, idempotency constraint conflicts | Duplicated business effects or messages ACKed before DB |
| XA (if used) | Prepared/in-doubt `Xid` count, oldest age, TM recovery failures | Long-lived prepared branches, TM missing logs/credentials |
| DLQ/expiry | Count, oldest age, replay rate | Critical events "disappearing from ready queue" unprocessed |
| Backpressure | Broker memory/paging/disk, consumer throughput, retry rate | Failover recovers backlog, yet consumers/downstream choke |

**Meaningful SLAs** are not just "backup activates in N seconds", but also: **how soon consumers reconnect and resume processing, whether subscription backlogs remain intact, how fast in-doubt transactions reconcile, and whether business side effects are neither duplicated nor lost**.

## 11. Comparing ActiveMQ Classic: Failover Transport Does Not Replace Recovery Logic

ActiveMQ Classic handles HA and reconnection differently from Artemis. For Classic OpenWire clients, `FailoverTransport` typically uses a URI like:

```text
failover:(tcp://classic-a:61616,tcp://classic-b:61616)?randomize=false
```

This is **Classic client/OpenWire syntax**—**never** copy it directly into an Artemis Core JMS connection factory. It supplies endpoints for the client to try, **without making two standalone brokers share a persistence store**.

| Aspect | ActiveMQ Artemis | ActiveMQ Classic |
|---|---|---|
| Broker HA | Shared-store/replication HA policies and matching client topology | Shared filesystem or JDBC locking/master–slave per deployment; config differs from Artemis |
| Client mechanism | Artemis Core HA topology, reconnect/failover, backup connectors or appropriate URI/discovery | OpenWire `failover:(...)` transport with dedicated options |
| Durable subscription | JMS client ID/subscription name, provider-managed durable queues/bindings | JMS client ID/subscription name, metadata saved via persistence adapter |
| Transactions on reconnect | In-flight local JMS transactions may roll back/be indeterminate; app handles | `FailoverTransport` has provider-specific reconnect/replay yet still requires checking commit/duplicate/rollback outcomes |
| Message persistence | Artemis journal/paging/replication/shared-store | KahaDB/JDBC adapters/locks; only a backup on the right store has the backlog |
| Consumer idempotency | Mandatory when DB/HTTP side effects sit outside JMS transactions | **Still mandatory** due to replay/ACK unknowns and duplicate business events |

With Classic, a client can reconnect to another endpoint that uses a **different KahaDB/DB store**, leading to "connected but missing durable subscription". That is not recovering the right broker, but **pointing at the wrong logical broker**. Verify persistence ownership and client IDs, just as you verify Artemis store identity.

Do not confuse Classic `maximumRedeliveries` (redelivery attempts) with Artemis `max-delivery-attempts` (total delivery attempts), and never assume identical JMS error mappings across providers/versions.

## 12. Post-Failover Recovery Anti-Patterns

| Anti-Pattern | Consequence | Replacement |
|---|---|---|
| Declaring failover done as soon as broker opens port | Broker may lack the right durable queue/subscription | Verify store, bindings, event IDs, and takeover state |
| Generating a new `clientID` on every restart | Old subscription orphaned; backlog never consumed | Fixed client ID + subscription name per logical subscriber |
| Calling `unsubscribe` then `createDurableConsumer` again | Can wipe unprocessed backlog | Reattach to existing subscription; plan migrations |
| Two unshared durable consumers using the same client ID | Collisions/exclusivity errors | Single active owner or proper shared durable design |
| Sharing one JMS `Session` across multiple threads | Races/violates JMS threading contract | One independent session per consumer thread |
| Treating `JMSRedelivered` as a deduplication key | Misses producer resends using new physical messages | Stable business `eventId` + durable inbox |
| Committing JMS before DB | Message lost on DB rollback or process crash | Commit DB inbox/effect before JMS ACK |
| Retrying `session.commit()` on a broken session | Unknown whether old transaction remains valid; corrupt state risk | Open new session, reconcile, enforce idempotency |
| Deleting journals or prepared XA to "unblock" | Loses recovery state, creates inconsistent commits | TM recovery, `Xid` correlation, decision log |
| Restarting hundreds of consumers simultaneously | Backlog recovery triggers retry storm/downstream overload | Ramp up concurrency, rate-limit, backpressure |
| Failing back old primary without fencing | Risk of two active brokers and split-brain | Follow supported topology/quorum/failback procedure |
| Checking only `ready queue = 0` | Messages may be delivering, paged, DLQ, or on old subscription | Trace message lifecycle and queue/subscription bindings |

## 13. Advanced Exercises and Completion Criteria

**Exercise 1 — Queue in-flight:** Send 5 persistent messages to `lab.ha.orders`. Let the consumer process 2, then trigger failover while the third is not yet JMS-committed. Record `eventId`, `JMSMessageID`, and `JMSXDeliveryCount` before/after. Why might the third message be redelivered?

**Exercise 2 — Offline durable:** Create a durable subscription before running the publisher, stop the consumer, publish 3 messages, and fail over. Restart with the **exact same `JMS_CLIENT_ID`/`JMS_SUBSCRIPTION_NAME`**. Compare pending counts and subscriber identity on primary/backup. Then try a different name in a separate isolated lab and explain why the old backlog does not move over.

**Exercise 3 — Unknown commit:** Use `TEST_PAUSE_BEFORE_JMS_COMMIT_MS` to kill primary after DB commit. Observe session commit error or reconnect, then prove `processed_orders` has no duplicate effects even if the event redelivers.

**Exercise 4 — Distinguishing three states:** Broker/DB logs show: JMS consumer disconnected, durable subscription queue exists, inbox already has the row, message is still ready. Describe the right steps to reconnect and ACK without repeating the side effect.

**Exercise 5 — Shared durable:** Design two Billing replicas sharing a durable topic backlog. Contrast shared durable, two unshared durable subscriptions, and two consumers fighting over one client ID; discuss ordering by `orderId`.

**Exercise 6 — XA recovery:** Create a transaction spanning DB and Artemis via a JTA TM in a lab, fail primary after prepare, and let backup take over. List the `Xid` info, TM recovery logs, prepared branches, and final decision checks needed before manual intervention.

**Exercise 7 — Split-brain:** Primary loses network to backup yet keeps writing store/accepting producers; backup thinks it may activate. State quorum/fencing requirements and why listing two client endpoints alone cannot guarantee a single source of truth.

**Exercise 8 — Failback:** Once the backup has activated and accepted new messages, the old primary returns. Design the check sequence for sync, fencing, consumer reconnect, durable bindings, and detecting duplicate/late deliveries before resuming full production traffic.

### Acceptance Checklist

- [ ] Distinguish **broker takeover**, **client reconnect**, **consumer recreation**, **subscription restoration**, and **transaction recovery**.
- [ ] Understand why persistent messages and durable queues/subscriptions require synced store/replication; temporary/non-persistent state has no equivalent guarantee.
- [ ] Queue consumers handle un-ACKed/uncommitted messages via rollback/redelivery/idempotency.
- [ ] Durable topic subscribers reattach with the **same client ID/subscription name**, never calling `unsubscribe` to reconnect.
- [ ] Never share one JMS `Session` across threads; implement bounded reconnect, health/readiness, and graceful shutdown.
- [ ] Sequence DB commit before JMS commit; resolve post-failover **unknown outcomes** via inbox/`eventId`.
- [ ] When using XA/JTA, maintain TM recovery logs, `Xid` correlation, and prepared-transaction recovery procedures.
- [ ] Test failover, offline durable subscribers, commit failures, DLQs, and failback in an isolated HA lab.
- [ ] Monitor consumer/subscription backlogs, commit/reconnect metrics, storage, and business side effects.

**Conclusion:** recovering from failover is far more than getting an Artemis backup to open a port. A trustworthy system **recovers the right store and subscriptions**, reopens consumers with stable identities, respects **indeterminate ACK/transaction outcomes**, and uses **durable idempotency** to absorb redelivery/replay without duplicating business effects. For XA, the transaction manager resolves decisions by `Xid`; for local JMS + separate DB, an inbox and **DB commit before JMS ACK** form the core protection.
