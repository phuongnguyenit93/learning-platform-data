# Send Timeouts and Uncertain Outcomes After Disconnection

> **Chapter:** Producer  
> **Scope:** Java producers using JMS/Jakarta Messaging to send messages to Apache ActiveMQ Classic or Apache Artemis. This lesson focuses on **when the broker has received a message but the producer has not received a response**, setting timeouts, handling retries, and verification evidence. Application examples use Java 17 and `jakarta.jms`; broker-specific configuration covers Classic 6.x (OpenWire) and Artemis 2.x (Core).

## 1. The hardest scenario: a timeout where the message may have been sent

Suppose the payment service emits a `PaymentAuthorized` event with business key `payment-714`. The `producer.send(...)` call times out after 5 seconds. One of **two events indistinguishable from the client-side error** may have occurred:

```text
                       SCENARIO A: NOT RECEIVED
Producer                                       Broker
   | ---------- SEND(payment-714) ---X           |
   |                                            |
   | <--- timeout / connection lost             |
   |                                            |
   | No message was received                    |

                       SCENARIO B: RECEIVED
Producer                                       Broker
   | ---------- SEND(payment-714) ------------> |
   |                                  Store/route message
   |           X----------- CONFIRM ------------ |
   | <--- timeout / connection lost             |
   |                                            |
   | Message was received, but client does not know
```

In Scenario B, resending with **a different event ID** can create duplicate messages. In Scenario A, failing to resend can lose the event. The problem also exists with transactions: if the network drops while `commit()` is in progress, the client may not know whether the transaction committed or not.

**Principle:** a timeout measures the **caller's waiting limit**, not a confirmation that the message was canceled on the broker. A `JMSException`/`JMSRuntimeException` during send due to a network drop also **does not prove** "the broker never received the message." The Jakarta Messaging specification states that when a send encounters an error, whether the send succeeded or not may be **indeterminate**. <https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html>

What must be designed is a third business outcome: **IN_DOUBT** (uncertain), instead of forcing every exception into `FAILED`.

## 2. Classifying outcomes to avoid wrong retries

| Timing/observation | State to record | What can be claimed? | How to handle |
|---|---|---|---|
| Payload validation, config, or connection **fails before calling send** | `NOT_SUBMITTED` | This call did not send the message | Fix data/credentials/endpoint; retry per error type |
| `send` returns normally with **broker-confirmed synchronous send** | `BROKER_CONFIRMED` | Broker confirmed per provider guarantee level and durability policy | Mark published; still distinguish from consumer processing completion |
| `send` times out, drops socket, or gets transport error **while in-flight** | `IN_DOUBT` | Cannot be sure whether the broker received/stored it | Keep the **same `eventId`**, reconcile or retry with deduplication |
| Asynchronous send: `send` method returned, no callback yet | `PENDING_CONFIRMATION` | No send-completion confirmation yet | Wait for callback within bounded time; do not prematurely mark succeeded |
| Asynchronous send: `CompletionListener.onCompletion` | `BROKER_CONFIRMED` per provider contract | Equivalent guarantee level to synchronous send per spec | Mark completed |
| Asynchronous send: `onException` or callback wait timeout | `IN_DOUBT` | Message may have reached the broker | Reconcile/retry with stable ID |
| Producer transaction `commit()` loses connection | `IN_DOUBT` | Commit may have been applied while response was lost | Do not treat rollback/retry as proof the previous transaction did not commit |

Two boundaries to grasp:

- **Send succeeded ≠ business processing succeeded.** Send confirmation only concerns the broker's responsibility of acceptance; it does not confirm the consumer finished charging/settling. Durable guarantees also depend on delivery mode, queue bindings, journal, and broker policies.
- **`JMSMessageID` does not substitute for business `eventId`.** The provider generates `JMSMessageID` at send time; creating a new message on retry can generate a new `JMSMessageID`, even though it is the same event. Use an `eventId` generated **once** at the data source and preserved across attempts.

## 3. Why "send timeout" is not a single timeout

When operators say "send hung," separate the cause:

| Wait layer | Examples | Stop condition | Meaning when threshold exceeded |
|---|---|---|---|
| **Initial connection** | DNS, TCP, TLS, authentication | Connect/handshake timeout or attempt limit | If send has not been called yet, that attempt's message was not sent |
| **Connection recovery wait** | Failover transport, Core reconnect | Reconnect attempts, retry interval, failover timeout | Earlier in-flight requests may still have unknown outcomes |
| **Waiting for broker response to send** | Synchronous persistent send | Classic send/failover timeout, Artemis `callTimeout` | Broker may have processed it while reply never arrived |
| **Broker backpressure/flow control** | Memory/disk full, slow consumers | `BLOCK`/`FAIL` policy or broker limits | Does not mean broker died or socket dropped |
| **Waiting for transaction commit** | `Session.commit()`, `JMSContext.commit()` | Call/connection timeout | Can result in **commit in-doubt** state |
| **Waiting for async send callback** | `CompletionListener` | Application-tracked deadline | Send method returning does not mean callback confirmed |

Do not use `setTimeToLive(5000)` as a send timeout: **TTL** is the message's lifetime **after being sent**, not a wait limit for `send`. Likewise, `deliveryDelay` only schedules delivery; it does not resolve uncertainty.

### Synchronous and asynchronous sends differ in evidence

- **Classic:** Per documentation, non-transacted `PERSISTENT` sends wait for broker confirmation by default; setting `useAsyncSend=true` can let `send` return before knowing whether the broker received the message. Persistent messages inside a transaction are primarily finalized at `commit`.
- **Artemis Core:** `blockOnDurableSend=true` (default) makes non-transacted durable sends wait for a response; `blockOnNonDurableSend=false` (default) lets non-durable sends skip waiting. When a transaction is open, `commit` itself is the primary confirmation boundary.
- **Jakarta Messaging asynchronous API:** `MessageProducer.send(..., CompletionListener)` decouples invoking send from the callback; `onCompletion` is required to provide reliability equivalent to synchronous send. An error during send or in `onException` **can still leave broker state indeterminate**. Do not assume Classic fully supports all JMS 2.0/3.1 async send features; verify your exact client version before using.

Choose the send mode to match data requirements. For business events that must not be lost, prefer **confirmed persistent sends** and a safe retry workflow; only enable unconfirmed async sends if message-loss risk is explicitly defined.

## 4. Timeout and retry configuration in ActiveMQ Classic

In Classic, two common causes of a blocked `send()` are **failover transport waiting for reconnection** and **producer flow control due to broker resource exhaustion**. The two mechanisms have different timeouts; configuring one does not replace the other.

### 4.1. Bounding sends blocked during failover

Example URI for Classic 6.x/Jakarta Messaging using a lab broker:

```java
import org.apache.activemq.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory = new ActiveMQConnectionFactory(
    "failover:(tcp://127.0.0.1:61616)" +
    "?timeout=5000" +
    "&maxReconnectAttempts=3" +
    "&startupMaxReconnectAttempts=3" +
    "&initialReconnectDelay=500");

// Intentionally keep synchronous persistent send while diagnosing.
factory.setUseAsyncSend(false);
factory.setAlwaysSyncSend(true);
```

| Option | Meaning |
|---|---|
| `failover:(tcp://...)` | Automatically reconnects after an OpenWire transport loss; a single URI is also valid |
| `timeout=5000` | Caps wait time for a **send blocked by failover** (5,000 ms); timeout does not close the connection or stop reconnection |
| `maxReconnectAttempts=3` | Limits reconnection attempts after an initial connection had succeeded |
| `startupMaxReconnectAttempts=3` | Limits connection attempts before any initial connection succeeds |
| `initialReconnectDelay=500` | Initial backoff before attempting reconnection |
| `setUseAsyncSend(false)`, `setAlwaysSyncSend(true)` | Avoids non-blocking send options when the goal is verifying confirmed persistent sends |

**Common pitfall:** Classic documentation explicitly states that `failover timeout` causes the current send call to throw an error while the transport continues reconnecting. The message from the failed send **may still be resent at another time**; never assume the provider withdrew it from the broker. If another send-operation timeout is needed in the ActiveMQ Java client, `ActiveMQConnectionFactory.setSendTimeout(int)` is a Classic-specific API whose interaction with failover and your exact version must be tested. Neither timeout guarantees "no duplicate sends."

Do not collapse all timeouts into a single overall "max connection time." DNS/TLS time, broker backpressure, reconnect branches, and connection closing may still need separate service-level monitoring.

### 4.2. Broker flow control: wait for space or fail fast?

When `memoryUsage`, `storeUsage`, or `tempUsage` hits its limit, Classic can block producers. An option in `activemq.xml` is:

```xml
<!-- Config snippet: edit inside existing <systemUsage>,
     do not create two duplicate blocks. -->
<systemUsage>
  <systemUsage sendFailIfNoSpaceAfterTimeout="3000">
    <memoryUsage>
      <memoryUsage limit="64 mb"/>
    </memoryUsage>
  </systemUsage>
</systemUsage>
```

`sendFailIfNoSpaceAfterTimeout=3000` waits up to 3 seconds for resources, then returns an error if enough space is still not freed. `sendFailIfNoSpace=true` is a variant that rejects immediately. In real configurations, **keep** the broker's other store/temp usage settings and test on staging; the snippet above only illustrates the attribute, not a full `activemq.xml`.

When the broker returns an explicit resource error, distinguish it from **losing confirmation over the network**. Even so, general producer logic should still include `eventId` and safe retry capability. Never disable flow control just to "fix" send timeouts and risk filling up the disk.

## 5. Timeout configuration for the Artemis Core client

Artemis has its own group of parameters for blocking calls, reconnection, and durable sends. Example for Artemis 2.57.0 (one Core lab broker):

```java
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory = new ActiveMQConnectionFactory(
    "tcp://127.0.0.1:61616" +
    "?callTimeout=5000" +
    "&callFailoverTimeout=5000" +
    "&blockOnDurableSend=true" +
    "&reconnectAttempts=3" +
    "&retryInterval=1000");
```

| Option | Meaning | Limit to understand |
|---|---|---|
| `callTimeout=5000` | 5 seconds waiting for a response to a blocking Core call | A timeout error does not tell you whether the broker processed the request |
| `callFailoverTimeout=5000` | Wait limit during failover (distinct from normal `callTimeout`) | Default may wait indefinitely during failover; bound it per SLA |
| `blockOnDurableSend=true` | Wait for confirmation on non-transacted durable sends | Does not make the consumer finish business work; needs proper journal/durable binding |
| `reconnectAttempts=3`, `retryInterval=1000` | Number of attempts and interval between reconnects | Auto-reconnect does not solve the application not knowing whether the previous send succeeded |

With Artemis Core, durability of a persistent send also depends on broker settings: `journal-sync-non-transactional=true` (default) and a durable queue to hold the message. For transactions, `journal-sync-transactional=true` governs confirming that `commit` was durably written. Changing these options to reduce latency can weaken guarantees during power loss or broker crashes.

For automatic session reattachment after brief network blips, Artemis provides `confirmationWindowSize` to buffer/replay protocol commands. **Do not confuse Core-layer replay with business deduplication**: after broker restarts, failovers, or application retries, outcomes can still be in-doubt. An `eventId`/idempotency strategy is still required.

### When the broker is full in Artemis

With `address-full-policy=BLOCK`, producers may block waiting for resources to free; `FAIL` rejects with an error; `PAGE` writes messages to the paging store. Never assume every timeout is a network issue. Example of **one entry** in `broker.xml` dedicated to the lab queue:

```xml
<address-setting match="orders.intake">
    <max-size-bytes>1048576</max-size-bytes>
    <address-full-policy>BLOCK</address-full-policy>
</address-setting>
```

Integrate this entry into the existing `<address-settings>` without adding duplicate elements. The 1 MiB limit here is purely to exercise backpressure; in production, account for message sizes, paging/disk, and real consumption rates. With `BLOCK`, sends can stall; client timeouts and broker metrics must be read together.

## 6. Java code: sending with a stable identifier and classifying IN_DOUBT

The example below uses `jakarta.jms`, so it works for either provider when you **choose the matching dependency and synchronous config**. The message carries a fixed `eventId`; Artemis can additionally enable broker-side deduplication. The code intentionally uses `PERSISTENT` and synchronous sends so `send` returning carries the strongest confirmation meaning allowed by the chosen config.

### 6.1. Dependency: choose one provider per application

**Classic 6.4.x (OpenWire):**

```xml
<dependency>
  <groupId>org.apache.activemq</groupId>
  <artifactId>activemq-client</artifactId>
  <version>6.4.0</version>
</dependency>
```

**Artemis 2.57.0 (Core):**

```xml
<dependency>
  <groupId>org.apache.artemis</groupId>
  <artifactId>artemis-jakarta-client</artifactId>
  <version>2.57.0</version>
</dependency>
```

Do not put both providers into one project just to switch connections by editing a URI. Configure the factory at startup for the deployed broker, while `SendOnce` depends only on the standard `ConnectionFactory`.

### 6.2. `SendOnce.java`

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.JMSRuntimeException;
import jakarta.jms.Queue;

public final class SendOnce {
    private SendOnce() {}

    public static final class SendInDoubt extends RuntimeException {
        public final String eventId;

        public SendInDoubt(String eventId, Throwable cause) {
            super("Send outcome unknown for eventId=" + eventId, cause);
            this.eventId = eventId;
        }
    }

    public static void publish(ConnectionFactory factory,
                               String user, String password,
                               String eventId, String payload,
                               boolean artemisCore) {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("eventId must be stable");
        }
        if (user == null || password == null) {
            throw new IllegalArgumentException("Missing credentials");
        }

        // If creating context fails here, send has not been called.
        JMSContext ctx = factory.createContext(
            user, password, JMSContext.AUTO_ACKNOWLEDGE);
        try {
            Queue destination = ctx.createQueue("orders.intake");
            JMSProducer producer = ctx.createProducer()
                .setDeliveryMode(DeliveryMode.PERSISTENT)
                .setTimeToLive(0)
                .setProperty("eventId", eventId);

            // Effective only on Artemis supporting duplicate detection.
            // Never reuse one eventId for different events.
            if (artemisCore) {
                producer.setProperty("_AMQ_DUPL_ID", eventId);
            }

            try {
                producer.send(destination, payload);
                System.out.println("SEND_CONFIRMED eventId=" + eventId);
            } catch (JMSRuntimeException sendFailure) {
                // Failure at the send boundary does not prove broker did not receive it.
                throw new SendInDoubt(eventId, sendFailure);
            }
        } finally {
            try {
                ctx.close();
            } catch (JMSRuntimeException closeFailure) {
                // Cleanup failure after SEND_CONFIRMED does not reverse the send.
                // In production: emit metrics/structured log and manage pool.
                System.err.println("WARN context close failed: " +
                    closeFailure.getClass().getSimpleName());
            }
        }
    }
}
```

**Meaning of the code:** `SendOnce` deliberately **does not retry automatically inside `catch`**. Upon `SendInDoubt`, the caller must keep the event in an unconfirmed state and proceed according to the retry policy defined below. Never send a message with a new payload simply because the previous attempt timed out.

Queue `orders.intake` must exist or the broker must allow destination creation; the account must have send permission. The factory lines in Sections 4/5 wire into `SendOnce.publish(...)`:

```java
// In Classic app (using Classic factory from Section 4):
SendOnce.publish(factory, user, password, eventId, payload, false);

// In Artemis app (using Artemis factory from Section 5):
SendOnce.publish(factory, user, password, eventId, payload, true);
// Once no JMSContext/Connection uses it anymore, close the Artemis factory.
```

The `eventId` value must be generated **when the business event is formed** and persisted durably—for example `order-123:PaymentAuthorized:v1`. On retry, pass **the exact same `eventId` and logical content**, even after the Java process restarts. Never call `UUID.randomUUID()` inside each send attempt.

### 6.3. When sending inside a transaction

When using `JMSContext.SESSION_TRANSACTED`, `send()` may only enlist the message in an uncommitted transaction. The decisive point transitioning to `BROKER_CONFIRMED` is **`commit()` succeeding**, not `send()` succeeding:

```java
try (JMSContext ctx = factory.createContext(
        user, password, JMSContext.SESSION_TRANSACTED)) {
    Queue q = ctx.createQueue("orders.intake");
    // Can add _AMQ_DUPL_ID on JMSProducer if using Artemis.

    ctx.createProducer()
       .setDeliveryMode(DeliveryMode.PERSISTENT)
       .setProperty("eventId", eventId)
       .send(q, payload);
    try {
        ctx.commit();
        System.out.println("COMMIT_CONFIRMED " + eventId);
    } catch (JMSRuntimeException commitFailure) {
        // Commit may have succeeded while the broker reply was lost.
        throw new SendOnce.SendInDoubt(eventId, commitFailure);
    }
}
```

Do not treat calling `rollback()` after a `commit()` timeout as proof that the broker rolled back the earlier transaction. On a disconnect, a new session cannot "undo" a transaction already committed on the old broker. Apply the same reconciliation and idempotency strategy as for non-transacted sends.

## 7. Safe retries: same eventId, bounded attempts, and deduplication

### 7.1. Outbox pattern for database-backed producers

A business transaction and sending a message to a broker typically involve **two separate systems**. If the application saves an order to the DB and then sends the message, it can crash between the two steps. The **transactional outbox** pattern ensures events are not lost at the source:

```text
DB Transaction:
    UPDATE orders SET status = 'AUTHORIZED' WHERE id = ...
    INSERT INTO outbox(event_id, payload, state) VALUES (..., ..., 'PENDING')
COMMIT DB

Outbox relay:
    read PENDING/RETRY_DUE outbox rows (with lease so two relays do not double-send)
    send(unchanged event_id)
       -> confirmed: mark SENT
       -> timeout/in-doubt: record last_error, next_retry_at, keep record
    retries reuse old event_id and old logical payload
```

An outbox ensures publishable data is durably stored in the DB; it **does not automatically deliver exactly-once**. A relay can send successfully and crash before updating `SENT`, so the same event can still be re-sent. You need broker deduplication or an idempotent consumer.

### 7.2. Artemis: the `_AMQ_DUPL_ID` mechanism

Artemis provides per-**address** duplicate detection. If a JMS message carries string property `_AMQ_DUPL_ID` and that value is still in the address's cache, a resend with the same ID **will not be routed again**. Configuration inside the `<core>` section of `broker.xml`:

```xml
<!-- Snippet to integrate into existing broker.xml. -->
<id-cache-size>50000</id-cache-size>
<persist-id-cache>true</persist-id-cache>
```

Limits to understand:

- The cache is a **bounded circular buffer** per address; older IDs can be evicted once newer IDs exceed its size. A late retry after the ID has been evicted can still create a duplicate.
- The cache can be persisted (`persist-id-cache=true` by default), though it still depends on configuration and storage; do not treat it as an infinite idempotency store.
- Two distinct events **must never** share the same duplicate ID. If sending a batch transaction, design ID scope to fit transaction semantics.
- This is an **Artemis broker** feature; do not assume `_AMQ_DUPL_ID` provides equivalent deduplication if migrating to Classic.

### 7.3. Consumers must still be idempotent

Even when an Artemis broker filters duplicates, consumer processing can repeat due to redeliveries or consumer crashes. A safe pattern stores `eventId` in a table with a **unique constraint** in the **same database transaction** as the side effect:

```sql
-- PostgreSQL example: one event causes at most one business change.
BEGIN;

INSERT INTO processed_events(event_id)
VALUES ('payment-714')
ON CONFLICT (event_id) DO NOTHING;

-- Perform the business UPDATE only if the INSERT above actually added 1 row.
-- Then COMMIT the DB transaction.
COMMIT;
```

This SQL sketches the logic, not a complete consumer. In real code, check the `INSERT` row count, apply the side effect only when a new row was inserted, commit the DB, and only then acknowledge JMS. If the side effect calls an external API or transfers money, you also need an idempotency key supported by that target system; a local DB unique constraint cannot control external non-transactional side effects.

### 7.4. Choosing retry policy by error type

| Outcome type | Decision | Why |
|---|---|---|
| Invalid payload/validation before send | `REJECTED`, fix data | Infinite retries cannot fix bad data |
| Cannot connect to broker before sending | Retry with backoff and cap | No message sent by this attempt, yet avoid connection storms |
| `IN_DOUBT` due to lost ACK or timeout | Retry **same `eventId`** or reconcile first | Do not drop events, prevent duplicate side effects |
| Broker out of resources/flow control | Backoff, bound concurrency; alert on capacity | Tight retries worsen fullness |
| Broker confirms send succeeded | `SENT`, do not auto-retry | Consumer processing has its own lifecycle |
| Insufficient `send` permissions | Stop retrying and fix config/permissions | Retrying does not fix authorization |

Configure **exponential backoff + jitter**, cap total attempts or total retry duration, and maintain a dead-letter/manual review table for stuck records. Unbounded retries with new `eventId`s both overload the system and duplicate business operations. Monitor `IN_DOUBT` event counts over time separately.

## 8. Hands-on lab: proving why a timeout can mean "already sent"

### 8.1. Preparation

- A **lab-only** Classic or Artemis broker, durable queue `orders.intake`, persistent storage enabled, and an account with send/read permissions.
- Producer `SendOnce` from Section 6, and a simple consumer printing `eventId`, `JMSMessageID`, and receive timestamp (with no real side effects).
- A network path with a proxy capable of **cutting client-to-broker connections** (e.g., Toxiproxy or a lab firewall) plus a way to inspect the queue via JMX/management UI.
- Use **one fixed `eventId`** `lab-send-001` and a fixed body `order-created` across retries. When testing multiple scenarios, use a distinct `eventId` per scenario so results do not mix.

### 8.2. Test runs

| Test | Intervention timing | Producer observation | Broker/consumer observation |
|---|---|---|---|
| A. Normal | Do not cut connection | `SEND_CONFIRMED` | Message with matching `eventId` |
| B. Disconnect **before send** | Stop broker before creating context | Context/connection creation error | No message from this run |
| C. Network drop **during send** | Use proxy to cut connection during send/ACK window | May throw `SendInDoubt` | **May be 0 or 1 message**; depends on exact cut timing |
| D. Drop after broker received, before ACK reaches client | Fault injection blocks ACK return path in lab | May time out/`SendInDoubt` | Message may be found even though producer timed out |
| E. Retry same `eventId` | Resend message from run C/D | May see `SEND_CONFIRMED` | Artemis dedup may keep 1 copy; Classic may have 2 copies, consumer must dedup |
| F. Broker backpressure | Lower lab limits, stop consumer, fill address | Send slows down or times out | `BLOCK`/usage metrics appear; do not blame network drop |

**In practice:** hitting the exact window where "broker saved it, reply never returned" is hard with a blunt `docker stop`. The broker may not have received the request, received it without flushing to the journal, or processed it and sent a reply. Use a proxy/chaos tool to control traffic, correlate logs and queue status, and accept either valid outcome in Test C. **Never write an assertion assuming every timeout means the message does not exist.**

### 8.3. Results to record

```text
eventId:
broker / client artifact / JDK:
send timestamp, duration, timeout setting:
transport / failover / blockOnDurableSend:
exception class, cause chain:
send state: NOT_SUBMITTED | BROKER_CONFIRMED | IN_DOUBT:
broker enqueued count before/after:
eventId occurrences in queue/consumer:
Artemis duplicate-detection cache enabled?:
retry count, final business outcome:
```

If a consumer already acked the message, `QueueSize=0` **does not prove the broker never received it**; correlate logs, consumer `eventId` records, and enqueue counters. `EnqueueCount` can also reset on restart, so pair every measurement with timestamps and the exact broker instance.

## 9. Anti-patterns to avoid

1. **Immediate `catch (JMSException) { producer.send(message); }`** — no stable ID, no backoff, ignores possibility of prior receipt.
2. **Generating a new `eventId` on each attempt** — turns retries into distinct events, defeating business-key deduplication.
3. **Treating a timeout as a broker rollback** — timeouts do not issue message cancellations; in-doubt transactions may have committed.
4. **Using `JMSMessageID` as an idempotency key** — it identifies a JMS send, not stable across newly constructed messages.
5. **Using `Future.get(timeout)` and assuming the work was canceled** — calling-thread timeout does not guarantee interrupting `send`; socket/producer work may continue. Never use thread interruption as a JMS rollback mechanism.
6. **Enabling async sends just to stop timeouts** — makes `send` return faster while weakening broker-receipt evidence; failures surface later in callbacks or logs.
7. **Switching `address-full-policy` to `DROP` or disabling flow control to avoid waiting** — trades latency for message loss, violating reliability goals.
8. **Marking an outbox row `SENT` right before send** — crashing between the two steps leaves the event permanently unsent.

## 10. Operational checklist for a reliable producer

| Check | Passing criterion |
|---|---|
| Does each event have an immutable business ID? | `eventId` is persisted before sending and reused across all retries |
| Is the confirmation level explicit? | Marked successful only after sync ACK/successful callback or successful `commit` |
| Are timeouts layered cleanly? | Connect/reconnect, send ACK, broker flow control, and transactions distinguished |
| Do disconnect errors have a third state? | `IN_DOUBT` recorded; never assume guaranteed failure |
| Are retries disciplined? | Backoff + jitter + cap + same ID; no broker storms |
| Is deduplication present? | Artemis duplicate ID within cache limits **and/or** idempotent consumer |
| Was timed fault injection tested? | Test losing return ACK, confirming timeout can coexist with stored messages |
| Are production issues observable? | Metrics for timeouts/in-doubt/retries, broker flow control, and processing count per `eventId` |

When a producer loses connectivity between sending and receiving a reply, **there is no general way to deduce the outcome from the exception alone**. The right design preserves an in-doubt state, attaches a stable identifier to each event, retries in a controlled manner, and ensures idempotent consumer processing. Timeouts keep the system from **waiting forever**, while preventing loss and duplicates relies on confirmation mechanics and post-timeout business handling.

## Official documentation

1. [Jakarta Messaging 3.1 Specification](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html): send errors and indeterminate outcomes; `CompletionListener`.
2. [ActiveMQ Classic — Failover Transport Reference](https://activemq.apache.org/components/classic/documentation/failover-transport-reference): `timeout`, reconnect, and in-doubt commits.
3. [ActiveMQ Classic — Async Sends](https://activemq.apache.org/components/classic/documentation/async-sends): persistent send confirmation and impact of `useAsyncSend`.
4. [ActiveMQ Classic — Producer Flow Control](https://activemq.apache.org/components/classic/documentation/producer-flow-control): `sendFailIfNoSpaceAfterTimeout`, broker limits, and blocked producers.
5. [Apache Artemis — Guarantees of Sends and Commits](https://artemis.apache.org/components/artemis/documentation/latest/send-guarantees.html): `blockOnDurableSend`, journal sync, and send confirmation.
6. [Apache Artemis — Core Client Failover](https://artemis.apache.org/components/artemis/documentation/latest/client-failover.html): reconnect, `confirmationWindowSize`, and failover.
7. [Apache Artemis — Duplicate Message Detection](https://artemis.apache.org/components/artemis/documentation/latest/duplicate-detection.html): `_AMQ_DUPL_ID`, per-address cache, and deduplication limits.
8. [Apache Artemis — Address Settings](https://artemis.apache.org/components/artemis/documentation/latest/address-settings.html): `address-full-policy` and flow control.
