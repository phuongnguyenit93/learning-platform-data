# XA/JTA, Distributed Transactions, and Resource Coordination Overhead

> **Chapter:** Acknowledgments and Transactions  
> **Scope:** Distributed transactions between a database and Apache ActiveMQ Artemis/Classic via XA, Jakarta Transactions (JTA), and two-phase commit (2PC); focuses on coordination, failure recovery, overhead, and architectural trade-offs.

## 1. When the DB Commits but JMS Send Fails

The Order service performs two actions: writing `Order(O-1001)` to the database and sending `OrderCreated(O-1001)` to an Artemis queue for Inventory to process. If each operation has its own transaction, every execution order has a failure window:

| Sequence | Possible Failure | Consequence |
|---|---|---|
| DB commit then JMS send | Service dies before broker accepts message | DB has the order, but no event exists |
| JMS send then DB commit | DB rejects commit | Event references a nonexistent order |
| DB commit, JMS send, broker response lost | Broker may have accepted it while producer does not know | Retry may create a duplicate message |

If **both the database and message broker are XA-capable resource managers** and the application is managed by a **JTA transaction manager**, both resources can be coordinated within a single **global transaction**. The goal of 2PC is never reporting a successful commit in a state where one branch committed while the other rolled back on the normal path; if a failure happens between phases, the transaction manager (TM) must recover the final decision.

```mermaid
flowchart TB
    A["Order Service<br/>JTA transaction boundary"] --> TM["Transaction Manager (TM)<br/>coordinator + recovery log"]
    TM --> DB["Database XAResource<br/>XADataSource"]
    TM --> MQ["Artemis XAResource<br/>JMS XA connection / resource adapter"]
    DB --> T["orders table"]
    MQ --> Q["orders.created queue"]
```

**Scope of the guarantee:** XA only coordinates resources actually participating in **the same global transaction**. Emails, HTTP calls to payment gateways, filesystems, or databases in another consumer service do not automatically become participants. XA also does not solve duplicate delivery after a crash in a consumer outside the transaction.

## 2. Distinguishing XA, JTA, 2PC, and Local Transactions

| Component | Role | Practical Application |
|---|---|---|
| **Local JDBC transaction** | `commit`/`rollback` on a single DB connection | Manages only database transactions |
| **Local JMS transaction** | `Session.commit()`/`rollback()` in a transacted JMS session | Manages only JMS sends/receives of that session |
| **XA** | Protocol/API for a resource manager to join a global transaction: `start`, `end`, `prepare`, `commit`, `rollback`, `recover` | XA DB drivers and Artemis XA client/adapter |
| **JTA/Jakarta Transactions** | API for global transactions and TM resource coordination: `UserTransaction`, `@Transactional` | App server/TM managing boundaries and enlistment |
| **2PC** | Two-phase algorithm: prepare, then uniformly commit/roll back | Coordinating a database with a message broker |
| **TM** | Coordinator holding transaction identity, global decision, and durable recovery log | Narayana, Atomikos, app server TM |
| **RM** | Resource manager protecting data and branch decisions in a transaction | DB engine and ActiveMQ broker |

### 2.1. Java APIs and Namespaces

In modern Jakarta EE, transaction management APIs live in `jakarta.transaction`, and JMS lives in `jakarta.jms`. However, XAResource/Xid/XAException still belong to Java SE `javax.transaction.xa`:

```java
import jakarta.transaction.Transactional;
import jakarta.transaction.UserTransaction;
import jakarta.jms.ConnectionFactory;

import javax.transaction.xa.XAResource;
import javax.transaction.xa.Xid;
import javax.transaction.xa.XAException;
```

`XAResource` is the interface **TM and resource adapters** use to coordinate; business code typically uses `@Transactional` or `UserTransaction`, without manually invoking prepare/commit on each branch.

## 3. Two-Phase Commit: Why Does Prepare Exist?

The JTA transaction manager assigns an `Xid` to the global transaction and participating branches. `Xid` carries the global transaction identifier and branch qualifier, matching resource manager states during recovery. Typical sequence:

1. Start global transaction.
2. When the application obtains a JDBC connection via an **XA-enabled managed DataSource**, TM enlists the DB.
3. When the application uses an **XA-enabled managed JMS connection factory**, TM enlists Artemis.
4. The application executes `INSERT` and `send`. Both belong to the global transaction and are not final commits yet.
5. When the application finishes successfully, TM begins 2PC; on error, TM rolls back per policy.

```mermaid
sequenceDiagram
    participant APP as Application
    participant TM as JTA Transaction Manager
    participant DB as DB XA RM
    participant MQ as Artemis XA RM
    APP->>TM: Begin transaction
    APP->>DB: JDBC INSERT (enlisted)
    APP->>MQ: JMS send (enlisted)
    APP->>TM: Commit requested
    Note over TM,MQ: Phase 1: prepare
    TM->>DB: prepare(Xid)
    DB-->>TM: XA_OK
    TM->>MQ: prepare(Xid)
    MQ-->>TM: XA_OK
    Note over TM: Persist commit decision in recovery log
    Note over TM,MQ: Phase 2: commit
    TM->>DB: commit(Xid, false)
    TM->>MQ: commit(Xid, false)
    TM-->>APP: Commit completed
```

In the **prepare** phase, each RM checks whether it can commit and persists the state needed to fulfill the decision later. `XA_OK` reports prepared; `XA_RDONLY` means a read-only branch, typically needing no phase-2 commit. If any resource fails to prepare, TM coordinates rolling back the involved branches. If all resources are ready, TM must durably persist the commit decision and then instruct each RM to commit.

In some cases when TM detects only **one resource manager** needing commit, it may apply the one-phase commit optimization `commit(xid, true)`, skipping full two phases. TM can use `XAResource.isSameRM` to recognize connections belonging to the same RM; do not count connections as independent participants.

### 3.1. Prepared but Not Yet Committed: In-Doubt State

```text
           TM crashes after both resources PREPARED
                      |
           +----------+----------+
           v                     v
    DB branch in-doubt    Artemis XA branch in-doubt
           |                     |
           +----------+----------+
                      v
       TM restart + durable recovery log
       -> restore decision -> commit/rollback
```

This is the hard part of XA. **2PC is a blocking protocol** under certain failures: a prepared resource must not unilaterally roll back or commit without knowing the coordinator's decision. While waiting, the database may hold locks or the broker may hold prepared transactions. XA requires **transaction recovery** capabilities in both TM and RMs, not just rollback in a `catch` block.

If the coordinator recorded a commit decision and only the DB received commit before broker connectivity dropped, the broker may hold its prepared branch until TM recovery resends the commit command. What must be avoided is an operator manually rolling back the broker just because “the queue doesn't show the message yet”; doing so can leave the two resources inconsistent.

## 4. Integrating Artemis, XA-Aware JDBC, and a JTA Transaction Manager

Broker XA support **alone** is not enough to build a global transaction. Three layers must align:

| Layer | Required Conditions | Failure If Missing |
|---|---|---|
| **Artemis broker** | Proper address/queue, durable persistence and journal, send/receive permissions, suitable storage | Message misrouted, preparedness/recovery compromised |
| **JMS client/resource adapter** | XA-capable client and adapter/pool genuinely managed by TM | JMS send may execute outside the JTA transaction |
| **Transaction manager** | XA-aware DB pool and JMS resource, durable recovery log, node identity, timeout, recovery credentials | No true 2PC or unable to recover in-doubt transactions |

### 4.1. Queues and Journal in Artemis

This element is inserted under the **existing `<addresses>`** in `broker.xml`, not a complete XML file:

```xml
<address name="orders.created">
    <anycast>
        <queue name="orders.created"/>
    </anycast>
</address>
```

If controlled auto-create is enabled, queues can be created dynamically. For an XA lab, predeclaring avoids mistaking authorization/provisioning errors for distributed transaction errors.

Journal sync options relating to transaction durability recorded on the broker (placed under `<core>` of `broker.xml` if your Artemis version supports the corresponding settings):

```xml
<journal-sync-transactional>true</journal-sync-transactional>
<journal-sync-non-transactional>true</journal-sync-non-transactional>
```

**The broker's journal is distinct from the TM's recovery log.** If the TM's 2PC decision log is lost, the broker may still hold prepared branches without knowing whether to commit or roll back. Never delete the journal to “clear” a prepared transaction.

### 4.2. Two Container-Managed XA Resources

Example JNDI names provisioned by the **app server/TM**:

```text
java:app/jdbc/OrdersXA  -> JDBC XADataSource in TM-managed pool
java:app/jms/EventsXA   -> XA-enabled, JTA-managed JMS ConnectionFactory
```

Pre-run checklist:

1. JDBC driver provides `XADataSource`, the XA pool is enlisted by TM, and the DB user has sufficient permissions and recovery credentials.
2. Artemis XA connection factory / JCA resource adapter matches `jakarta.jms` in the runtime. Some Artemis clients expose `org.apache.activemq.artemis.jms.client.ActiveMQXAConnectionFactory`, but **instantiating this class directly in Java does not enlist it in JTA**.
3. Server configures the adapter in **XA transaction support** mode with matching broker URL/protocol, username/password/TLS, and pool/recovery; exact config names depend on the server.
4. TM recovery log resides on durable storage, **node identity** stays stable across restarts, and the recovery worker can connect to both database and broker.
5. Transaction timeout is enabled and prepared/in-doubt branches are monitored; never allow a request to hang indefinitely.

There is no universal XA XML/YAML config snippet across all Jakarta EE servers. The application example below assumes the server already provides XA resources at the two JNDI names above. If you simply use `new ActiveMQConnectionFactory(url)` and a plain JDBC connection, both operations may remain **two local transactions** even if the method carries `@Transactional`.

## 5. Jakarta EE Code: Writing DB and Sending JMS in One Transaction

This is a **Jakarta EE managed transaction** example, not a standalone Java `main()` needing only a broker client JAR. Use a JDK compatible with your Jakarta EE runtime, an app server with CDI/JTA, and the two provisioned JNDI XA resources.

Create the table:

```sql
CREATE TABLE orders (
    order_id VARCHAR(64) PRIMARY KEY,
    amount_minor BIGINT NOT NULL
);
```

Service class:

```java
package lab.orders;

import jakarta.annotation.Resource;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import jakarta.transaction.Transactional;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

@ApplicationScoped
public class OrderCommandService {
    @Resource(lookup = "java:app/jdbc/OrdersXA")
    private DataSource dataSource;

    @Resource(lookup = "java:app/jms/EventsXA")
    private ConnectionFactory messagingFactory;

    @Transactional(
        value = Transactional.TxType.REQUIRED,
        rollbackOn = SQLException.class
    )
    public void createOrder(String orderId, long amountMinor)
            throws SQLException {
        if (orderId == null || orderId.isBlank() || amountMinor < 0) {
            throw new IllegalArgumentException("Invalid order input");
        }

        // Both handles must be supplied by XA-aware managed pools.
        try (Connection db = dataSource.getConnection();
             JMSContext jms = messagingFactory.createContext()) {

            try (PreparedStatement ps = db.prepareStatement(
                    "INSERT INTO orders(order_id, amount_minor) VALUES (?, ?)")) {
                ps.setString(1, orderId);
                ps.setLong(2, amountMinor);
                ps.executeUpdate();
            }

            Queue destination = jms.createQueue("orders.created");
            TextMessage message = jms.createTextMessage(
                    "OrderCreated:" + orderId);
            message.setStringProperty("eventId", orderId);
            message.setStringProperty("orderId", orderId);
            jms.createProducer()
               .setDeliveryMode(DeliveryMode.PERSISTENT)
               .send(destination, message);
        }
        // The JTA transaction manager commits/rolls back after method exit.
        // Do NOT call db.commit() or a local JMS Session.commit().
    }
}
```

**What Must Be Understood Before Using This Code:**

- `@Transactional(REQUIRED)` applies only when the container/CDI interceptor actually intercepts the method call. Direct `new OrderCommandService()` or self-invocation bypassing the proxy will not start a JTA transaction.
- `rollbackOn = SQLException.class` triggers rollback on checked `SQLException`; runtime exceptions also trigger rollback per Jakarta Transactions. If code catches and swallows an exception, it must mark the transaction rollback-only appropriately.
- The Java types `DataSource` and `ConnectionFactory` **do not prove XA by themselves**: the app server must supply XA-aware managed resources, and TM must actually enlist both DB and JMS.
- Do not call JDBC `Connection.commit()` or JMS `Session.commit()` inside a global transaction. TM holds authority over the 2PC decision.
- `try-with-resources` closes application handles; the transaction continues to be managed by TM/interceptor. Resource closing and pooling rules follow your runtime.
- `eventId` is set stably for consumer deduplication; XA does not handle duplicate side effects in a consumer on another system.

When both XA resources prepare/commit successfully, the DB row exists and the message is committed on the broker. If either fails **before** the commit decision, TM can roll back both. If failure occurs **after prepare**, the outcome must be resolved by TM recovery; do not infer state solely from an HTTP-side exception.

### 5.1. A Subtle Bug That Silently Bypasses XA

Suppose a developer replaces `java:app/jms/EventsXA` with a manually constructed factory:

```java
// WRONG for 2PC goals: client created outside JTA-managed resources.
ConnectionFactory standalone =
        new org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory(
                "tcp://localhost:61616");

try (JMSContext jms = standalone.createContext("lab", "secret")) {
    jms.createProducer().send(
        jms.createQueue("orders.created"),
        jms.createTextMessage("OrderCreated:O-1001"));
}
```

Even though the outer method is managed by `@Transactional`, this send **must not be assumed enlisted** in the global transaction. If the DB rolls back after the send already completed outside XA, the event can still appear on the broker. Therefore, the most important test is not “can it send a message”, but **injecting a failure after send and proving both DB and JMS roll back together** while checking TM enlistment logs.

## 6. XA When a Consumer Receives JMS and Writes to a Database

The reverse direction also needs atomicity: the broker acknowledges message consumption only when the database write succeeds. A Jakarta EE application using a **Message-Driven Bean (MDB)** with **container-managed transactions** can let JTA coordinate JMS delivery and the JDBC resource, provided the broker's resource adapter genuinely supports XA.

Example MDB logic (destination, activation, and adapter must be configured on the application server; these annotations **do not** specify a concrete queue yet):

```java
package lab.orders;

import jakarta.annotation.Resource;
import jakarta.ejb.MessageDriven;
import jakarta.ejb.TransactionAttribute;
import jakarta.ejb.TransactionAttributeType;
import jakarta.jms.Message;
import jakarta.jms.MessageListener;
import jakarta.jms.JMSException;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

@MessageDriven
@TransactionAttribute(TransactionAttributeType.REQUIRED)
public class OrderProjectionConsumer implements MessageListener {
    @Resource(lookup = "java:app/jdbc/OrdersXA")
    private DataSource dataSource;

    @Override
    public void onMessage(Message message) {
        try {
            String eventId = message.getStringProperty("eventId");
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException("Missing eventId");
            }

            try (Connection db = dataSource.getConnection();
                 PreparedStatement ps = db.prepareStatement(
                     "INSERT INTO processed_events(event_id) VALUES (?)")) {
                ps.setString(1, eventId);
                ps.executeUpdate();
            }
            // Container and JTA handle message delivery ack/commit.
        } catch (JMSException | SQLException error) {
            throw new IllegalStateException("Processing failed", error);
        }
    }
}
```

Prerequisites:

1. Table `processed_events(event_id PRIMARY KEY)` exists.
2. The MDB is bound to `orders.created` via app server/JCA adapter activation configuration, and JMS delivery **is enlisted in the same JTA transaction**. If the MDB resource adapter is non-XA, this example has no two-phase guarantee.
3. DB is provided via `OrdersXA` with an XA driver/managed connection pool.
4. Runtime errors roll back the CMT transaction; the broker may redeliver the message per policy. Do not call `message.acknowledge()` manually in this model.
5. If `eventId` already exists, an **idempotency rule** is required: a unique-key violation must not simply trigger infinite rollbacks, or the message will redeliver into the DLQ. Detect already-completed events and commit the transaction without creating a new side effect.

**Limitation of this example:** if the MDB calls an HTTP payment gateway before DB commit, XA cannot roll back that HTTP call. The global transaction covers JMS delivery and the DB participant, **not** external HTTP/payment gateways; you still need an idempotency key on the external service.

## 7. At Which Phase Did the Failure Occur? Failure Matrix

| Failure Point | Participant State | Required Action |
|---|---|---|
| Application throws exception before prepare | Uncommitted changes | TM rolls back enlisted branches |
| One RM refuses prepare | Unprepared and possibly prepared branches | TM decides rollback and instructs all involved branches to roll back |
| **TM dies after both RMs prepared**, before completing decision | DB and broker may hold **in-doubt** branches | Start TM recovery, read transaction log to resolve decision |
| TM persisted commit decision, committed DB, then lost broker connection | DB committed, broker may remain prepared | TM recovery must resend `commit` to Artemis |
| Broker committed but TM lost response | Producer/app may see error or timeout | TM retries/resolves by Xid; do not hastily republish event with a new ID |
| TM recovery log permanently lost | RMs remain prepared lacking global decision | Investigate durable logs/backups and admin tools; risk of needing manual resolution |
| Operator manually rolls back a prepared branch while the other committed | Two RMs may become inconsistent | **Heuristic mixed outcome**, requires manual data incident remediation |

### 7.1. In-Doubt and Heuristic Outcomes

An **in-doubt** branch is prepared and awaiting a commit/rollback decision; resource managers may retain transaction records, locks, or related resources. If the broker is unavailable, TM cannot finish commit; if TM is unavailable, prepared broker and DB branches continue waiting.

**Heuristic completion** occurs when an RM/operator makes an independent decision no longer consistent with TM. For instance, the DB committed, and an operator sees a prepared XA transaction in Artemis and deletes/rolls back that branch to “clean up”, leaving the DB with an order while the broker has no event. This is an atomicity breach requiring business reconciliation, possibly replaying the event or compensating per procedure.

### 7.2. Recovering Prepared Transactions on Artemis

Artemis supports inspecting and managing prepared XA transactions via management interfaces/JMX, depending on version. Some management APIs provide operations to list prepared transactions and force commit/rollback by transaction identifier. These commands are for **controlled administration**, not a routine substitute for transaction manager recovery.

Safe procedure:

1. Identify which TM owns the transaction, its node identity, Xid, and transaction timestamp.
2. Read the TM recovery log to see whether a decision was durably persisted; check whether an active recovery worker exists.
3. Compare Xids/branches on both the database and Artemis broker; confirm both states to avoid mistaking an active transaction for a stuck prepared one.
4. Restore connectivity, credentials, and resource adapters so TM can finish recovery autonomously first.
5. Only when backed by evidence of the final decision should manual operations be executed, accompanied by audit logs and a data reconciliation plan.
6. Verify DB rows, message queues, consumer acks, and that no abnormal prepared branches remain.

**Never delete journals, data directories, or broker volumes to break an XA lock.** Doing so destroys state needed for recovery. When TM runs across multiple nodes/pods, ensure recovery node/transaction identity and log access follow your framework's design; a new TM instance will not automatically know an old TM's decisions without its logs.

## 8. XA/2PC Coordination Overhead

| Cost Area | Mechanism | Metrics to Measure |
|---|---|---|
| **Network round-trips** | TM prepares, collects votes, persists decision, and awaits confirmations from multiple RMs | P50/P95/P99 `prepare` and `commit` duration |
| **Disk I/O** | TM and RMs must persist durable logs for recovery | fsync latency, disk pressure, throughput |
| **Locks/in-doubt** | Prepared resources must hold safe state until decision arrives | Lock waits, prepared transaction count, age |
| **Availability coupling** | Global commit requires multiple participants cooperating and recoverable | Timeout rate when broker/DB degrades |
| **Pools and threads** | Waiting on XA holds DB XA connections, JMS XA sessions, and request threads | Pool saturation, request latency |
| **Operational recovery** | Must manage Xids, node IDs, recovery credentials, orphan detection | In-doubt branch count, recovery backlog |
| **Complexity** | Configuring JTA, resource adapters, TM logs, security, and deployment | Enlistment bugs, runbooks, recovery time |

There is no rule that “XA is always twice as slow”. Actual cost depends on RM count, network proximity, drivers, journal sync, lock contention, and optimizations like one-phase commit when only one RM participates. However, 2PC generally increases **how long transactions hold resources** and the risk of blocking when a participant degrades.

### 8.1. Timeouts Are Not a Single Knob

- **JTA transaction timeout:** limits global transaction duration; TM may mark rollback-only on expiry.
- **XA resource timeout:** TM may invoke `XAResource.setTransactionTimeout` where supported by drivers, though semantics must be verified.
- **JDBC statement/lock/socket timeout:** governs database queries and lock waits.
- **JMS transport/reconnect timeout:** governs broker connectivity; does not resolve in-doubt branches on its own.
- **Recovery retry interval:** TM replays persisted decisions after failure, which can outlive an HTTP request's lifetime.

When an HTTP request times out, never assume the global transaction rolled back. If TM already persisted a commit decision and needs to recover the broker, the client may have received a timeout while the final outcome will be commit.

### 8.2. Keep Global Transactions as Short as Possible

**Do not put slow operations inside an XA transaction:** calling HTTP services, waiting for user confirmation, uploading large files, image processing, or long analytics batches. A better approach is validating and preparing data beforehand, opening the global transaction only for the JDBC + JMS work needing atomic commit, then returning and continuing non-transactional steps per architecture.

## 9. Four Configuration Mistakes That Cause “Fake XA”

**Mistake 1 — XA DataSource only, JMS stays non-XA.** The service has `@Transactional`, JDBC is enlisted, while JMS sends through a manually constructed or unmanaged connection factory. A DB rollback **does not** roll back JMS.

**Mistake 2 — XA client present without TM management.** `XAConnectionFactory` exposes XA resource access; it does not create a global transaction by itself, maintains no durable coordinator log, and does not enlist the database.

**Mistake 3 — Swallowing exceptions.** Code catches `SQLException`, logs it, and returns; TM may see the method succeed and commit. Specify `rollbackOn` or explicitly mark rollback-only and propagate errors per framework rules.

**Mistake 4 — Recovery logs on ephemeral volumes.** A pod is replaced, losing the TM node identity and transaction log while the database/broker still hold prepared Xids. Transactions can stay in-doubt for a long time; store TM logs durably and test recovery strategies.

Be especially cautious with **last-resource commit optimization (LRCO)**: some TMs allow **one non-XA resource** to join a global transaction via last-resource handling. This is not full 2PC and carries a failure window that can produce inconsistent results. Do not advertise LRCO as equivalent to atomic XA between two RMs.

## 10. When to Choose XA vs. Transactional Outbox

| Decision | XA/JTA + 2PC | Local DB Transaction + Outbox |
|---|---|---|
| How DB + message are handled | TM coordinates both XA RMs | Write order and outbox record in **one** DB transaction; worker sends JMS later |
| When broker is disconnected | Global transaction may time out/roll back/go in-doubt | DB + outbox still commit; publication is deferred, requires outbox capacity |
| When message appears on broker | After global commit | Eventual publication after DB commit |
| Integration requirements | XA driver/adapter, TM, durable recovery logs | Outbox table, polling/CDC, retry publisher |
| Duplicate messages | Still need consumer/external deduplication | Retry publisher may send duplicates; requires event ID/idempotency |
| Cost | Round-trips, locks, 2PC logs, and recovery | Lag, backlog, claim/retry, outbox cleanup |
| Fits best when | Atomic coordination across XA-capable RMs is required and team can operate 2PC | Eventual delivery is acceptable and coupling availability of both RMs simultaneously is undesirable |

Outbox concept example:

```sql
BEGIN;
INSERT INTO orders(order_id, amount_minor)
VALUES ('O-1001', 5000);
INSERT INTO outbox(event_id, aggregate_id, payload, status)
VALUES ('E-1001', 'O-1001', 'OrderCreated:O-1001', 'NEW');
COMMIT;
```

After DB commit, a publisher reads the outbox row, sends a persistent message via JMS, and marks the result once the provider confirms completion. If the response is lost, the publisher can retry **the same event ID**. Consumers must be idempotent; outbox alone does not prevent duplicate sends. Claim/lease management, event ordering, retries, DLQ or failed states, cleanup, and backlog observability are required.

## 11. Hands-On Verification of Global Transactions and Recovery

### 11.1. Pre-Test Configuration Check

Prepare an isolated lab environment consisting of an app server/TM, an XA-capable database, and ActiveMQ Artemis with queue `orders.created`. Record:

```text
TM provider/version, node identity, durable log location:
DB XADataSource JNDI, XA RM identity:
JMS XA ConnectionFactory / resource adapter JNDI:
Artemis endpoint, queue, persistence configuration:
Transaction timeout, recovery scan configuration:
Global Xid / correlation ID:
Event ID / order ID:
```

Do not check merely that code opens connections successfully. Inspect TM logs to confirm **both resources enlisted in the same global transaction**.

### 11.2. Test Matrix

| Scenario | How to Execute | Expected Result/Evidence |
|---|---|---|
| **Happy path** | Call `createOrder("O-1001", 5000)` | DB has order, queue has event if unconsumed, TM reports commit complete |
| **DB constraint error** | Resubmit duplicate `order_id` | DB rolls back; no committed message emitted from failed call |
| **JMS failure before prepare** | Stop broker before method sends, set finite connection timeout | Global transaction rolls back, DB does not commit order |
| **TM crash after prepare** | Use fault injection with exact checkpoint in isolated environment | Prepared branches are identified and recovered per TM log |
| **TM recovery credential failure** | Misconfigure credentials in isolated lab | Recovery failure is clearly logged; fixing credentials lets TM complete |
| **Consumer XA rollback** | MDB writes DB then throws runtime exception before transaction completion | JDBC update rolls back and JMS delivery is eligible for redelivery |
| **Extended broker outage** | Stop broker while app continues serving requests | Measure transaction/pool timeouts, rollback rate, and recovery time |

Randomly killing the broker **does not** prove you triggered an “after prepare” failure. Testing that phase requires a fault-injection/test harness able to hit that exact checkpoint. Never inject forced failures into shared brokers or databases.

### 11.3. Three Mandatory Sources of Evidence

1. **TM:** enlistment, global transaction status, prepare/commit/rollback, recovery log, and resolved prepared Xids.
2. **Database:** row presence/absence, held locks, event unique keys, commit outcome.
3. **Artemis:** queue messages added/ready/delivering, prepared XA branches, DLQ/expiry, and consumer acks.

An empty queue may simply mean a consumer already received and acked rapidly. When verifying the send path, pause consumers or use appropriate management tools; verify `eventId` and messages added rather than relying solely on queue depth.

## 12. Exercises and Analysis Questions

**Exercise 1 — Prepare phase:** Both DB and Artemis return `XA_OK`, then the coordinator dies. Why can't both automatically roll back? What durable logs, Xids, and recovery data are needed?

**Exercise 2 — Annotation bug:** Code catches `SQLException`, only logs it, and returns normally. Could the TM commit? Show how to fix using `rollbackOn` or marking rollback-only per container.

**Exercise 3 — Fake XA:** An application has `@Transactional` and an XA DB, but JMS uses `new ActiveMQConnectionFactory(...)`. Provide a timeline showing inconsistency, how to inspect TM enlistment, and how to fix the configuration.

**Exercise 4 — Prepared transaction:** Artemis shows a prepared XA branch after a TM pod crash, while the database still holds locks. Write a runbook to verify the decision, recover the coordinator, and inspect data before considering forcing commit/rollback.

**Exercise 5 — Latency:** Measure p50/p95/p99 for local JDBC, XA JDBC+JMS, and outbox under the same workload. Break down DB lock time, TM prepare/commit, journal I/O, and outbox publish lag; explain differences in availability.

**Exercise 6 — Business boundary:** XA covers Order DB and JMS event send; the consumer calls an HTTP payment gateway and crashes before ack. Why can the charge repeat? Propose an idempotency key, inbox, and reconciliation workflow.

**Completion criteria:** distinguish JTA transaction boundaries from the XA protocol and 2PC; accurately describe prepare/commit/recovery; configure **two XA-aware managed resources** instead of two local clients; reconcile DB/JMS outcomes in success, rollback, and in-doubt cases; explain lock, latency, and recovery costs; and know when transactional outbox is the right choice.
