# Managing Producer-Side Retries to Prevent Message Duplication

> **Chapter:** Producer  
> **Context:** Java applications using JMS to send asynchronous events or commands to Apache ActiveMQ Classic/Artemis. This lesson focuses on **producer retries**, moments when you cannot tell whether the broker received a message, bounding attempt counts, and preventing a business event from being processed multiple times. Examples clearly separate generic JMS mechanics, ActiveMQ Classic behavior, and Artemis-specific features.

## 1. Core problem: a send error does not mean the broker never received it

Suppose Order Service emits command `InvoiceRequested` with `eventId=EVT-1001` to queue `billing.commands`. The producer calls `send()` or `commit()`, and the connection drops right as the broker responds.

Two sequences look identical to the application:

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    P->>B: SEND EVT-1001
    Note over B: Case A: message not yet recorded
    B--xP: Connection lost before acceptance
    Note over P: Producer sees error; retry is necessary
~~~

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    P->>B: SEND/COMMIT EVT-1001
    B->>B: Accept/commit message
    B--xP: ACK/response lost on network
    Note over P: Producer also sees error/timeout
    P->>B: Retry EVT-1001
    Note over B: Risk of storing another message
~~~

**The producer cannot always distinguish the two cases from an exception.** This is the *ambiguous outcome* or *uncertain commit* problem: the broker may have succeeded, yet the application never received confirmation evidence.

If you automatically call `send()` again with a newly constructed JMS message, the system may end up with **two messages carrying the same business meaning**. Even though the two messages have different `JMSMessageID` values, both still request issuing the same invoice.

**Practical goals** are:

- Ensure critical events are not silently dropped on transient errors.
- Bound retry counts, latency, and accumulated backlog.
- Attach **one stable business identifier** across every attempt for the same event.
- Allow duplicate transport deliveries while **never executing duplicate business side effects**.
- Distinguish broker-level duplicate suppression from consumer-side idempotency.

Do not promise "end-to-end exactly-once" merely because the producer enables persistent delivery or JMS transactions.

## 2. Confirmation boundaries of a JMS producer

Consider the pipeline:

~~~text
Business database
    |
    | Create event EVT-1001
    v
Producer -> JMS client -> broker -> queue -> consumer -> Billing database
           ^            ^
           |            |
         send()      broker commit/accept
~~~

A producer can fail at multiple points:

| Point | What the producer knows | Could a message exist on the broker? | Action |
|---|---|---|---|
| Before calling `send()` due to validation error | Provider send was never invoked | No, not from this attempt | Fix bug; do not network-retry |
| Unable to connect to broker | Send session not established | No, not from this unsent session | Bounded connect retry if transient |
| `send()` fails/times out after starting | Outcome is uncertain | **Possibly** | Reuse same `eventId`, record uncertain state |
| `send()` returns normally on transacted session before `commit()` | Transaction incomplete | Uncommitted data may exist, not stably published | Must `commit()`; `rollback()` if intentionally aborting |
| `commit()` throws error or loses reply | Unknown whether broker committed | **Possibly** | Treat outcome as **unknown**, retry with deduplication |
| `commit()` returns normally | Local JMS transaction completed per provider contract | Accepted by broker within configured guarantees | Safe to mark published in outbox |
| Consumer finishes business work and ACKs | Producer normally does not observe this directly | Message may have left consumer backlog | Needs separate business status/monitoring if required |

**Note on transacted producers:** `send()` may only enlist the message in an open transaction; the meaningful confirmation point to mark "published" is `session.commit()`. Never treat `send()` returning as sufficient on an uncommitted transacted session.

With non-transacted sessions, `send()`'s contract depends on delivery mode, sync/async settings, and client/provider configuration. A fast API return does not equate to downstream processing. In particular, async send optimizations shift which error boundary callers observe.

### 2.1. Why does persistent delivery not prevent duplicates?

`DeliveryMode.PERSISTENT` asks the provider to handle messages with durable storage semantics. It reduces message loss from broker failures, yet **does not ensure a business event appears only once** when producers retry with new messages.

Different properties:

- *Durable*: the broker strives to retain messages per its persistence contract.
- *At least once*: messages can be redelivered until acknowledged.
- *Idempotent*: executing the same operation twice yields the same business result as once.
- *Exactly once processing*: a harder system-level goal requiring proven transaction/deduplication boundaries, never granted automatically by a JMS flag.

This lesson focuses on **duplicate publishing from producers**; consumer-side duplicates from crashes after DB commit and before ACK must still be addressed in the overall design.

## 3. Rule number one: one event, one `eventId` across every attempt

Every business event needs a unique identifier—such as `EVT-1001` or a UUID—**generated once** when the event is created and persisted alongside the intent to publish.

~~~text
Order #O-1001 creates InvoiceRequested:
    eventId = EVT-1001
    orderId = O-1001
    type    = invoice.requested.v1

Attempt #1 -> JMSMessageID = ID:broker-...:1
Attempt #2 -> JMSMessageID = ID:broker-...:2
Attempt #3 -> JMSMessageID = ID:broker-...:3

Every attempt carries eventId = EVT-1001.
~~~

`JMSMessageID` is managed by the JMS provider per message/send. When retrying with a fresh message or across providers, that ID can change; **never use `JMSMessageID` to decide whether two sends represent the same business effect**.

Java example:

~~~java
TextMessage message = session.createTextMessage(payload);
message.setStringProperty("eventId", stableEventId);
message.setJMSType("invoice.requested.v1");
producer.send(message);
~~~

Each attempt can build a fresh `TextMessage` on a fresh session, as long as it uses the **exact same** `stableEventId` and equivalent business content. Preferably persist payload/version alongside `eventId` in a transactional outbox so restarts never construct a divergent event.

**Avoid this common mistake:**

~~~java
for (int attempt = 1; attempt <= 5; attempt++) {
    String eventId = UUID.randomUUID().toString(); // WRONG: new ID every retry
    publish(eventId, payload);
}
~~~

The right approach generates and stores the ID **before the retry loop**, or reads back the persisted ID:

~~~java
String eventId = existingOutboxRecord.getEventId();
for (int attempt = 1; attempt <= 5; attempt++) {
    publish(eventId, existingOutboxRecord.getPayload());
}
~~~

The second snippet illustrates the data rule; `existingOutboxRecord` and `publish` are application code, not JMS objects.

## 4. Classify errors before retrying

Do not retry every `JMSException` identically. When an exception stems from a network drop/timeout after send began, the outcome may be **unknown**; when it stems from bad credentials or an invalid destination, immediate retries are pointless.

| Error group | Examples | Retry? | What to preserve |
|---|---|---|---|
| **Input validation error** | Missing required payload field, bad schema | No | Route to data repair workflow |
| **Config/permission error** | ACL denies send, bad credentials, missing address with auto-create off | Do not spin-retry | Alert and fix configuration |
| **Connection failure before send starts** | Broker unavailable, cannot establish connection | Yes, bounded | Keep event pending |
| **Timeout/disconnect during send/commit** | Reply ACK lost, socket closed mid-commit | Yes, noting **prior outcome is unknown** | Keep `eventId`, record attempt/unknown |
| **Broker overload** | Producer flow control, backlog/disk full, quota | Wait/backoff on signals | Avoid retry storms adding load |
| **Unclassified error** | Unrecognized error code | Per policy; favor investigation state | Never assume broker did not receive it |

**No standard set of JMS error codes suffices to classify every exception as retryable.** Applications need an adapter classifier tailored to the ActiveMQ client version, exception class, error code, linked exception (`getLinkedException()`), and deployment topology. If an exception is unrecognized, never turn it into an infinite retry loop.

A safe rule: **retries only increase the chance a message is accepted; deduplication/idempotency is what protects you when past outcomes are uncertain.**

## 5. Designing a retry policy: bounds, backoff, jitter, and time budgets

### 5.1. Bound attempt counts

Choose `maxAttempts`, counting the initial try. For example:

~~~text
maxAttempts = 4

attempt 1: send
attempt 2: resend after backoff
attempt 3: resend after backoff
attempt 4: final attempt
afterward: keep pending/unknown state and raise operational alert
~~~

**Exhausting retries does not mean deleting the event.** For critical business commands, retain them in a durable outbox/queue for a later cycle or move them to a state for operator review. Keeping events only in RAM risks losing publish intent if the process crashes mid-retry.

### 5.2. Exponential backoff with jitter

A suitable formula for transient errors:

~~~text
baseDelay = 250 ms
maxDelay  = 8_000 ms

cap(attempt) = min(maxDelay, baseDelay * 2^(attempt - 1))
sleep        = random(0, cap(attempt))   // full jitter
~~~

For instance, `attempt=1` caps at 250 ms, `attempt=2` caps at 500 ms, and `attempt=3` caps at 1,000 ms. Jitter prevents multiple producers that failed together from **waking up and sending in lockstep**.

With many producers, add shared **rate limiting/circuit breakers** to avoid a thundering herd. Pace retries using broker backpressure signals, business deadlines, and queue capacity rather than timers alone.

### 5.3. Budget total time, not just sleep delays

Even a bounded policy can take minutes if each `send/commit` call blocks for too long. Total time budget includes:

~~~text
T_total <= sum of per-attempt timeouts + sum of backoffs + connection setup overhead
~~~

With synchronous APIs, connect timeouts, send timeouts, and failover reconnects may be governed by separate layers. Establish **one clear retry owner**: transport/client failover handles brief protocol-level reconnects; the application retry loop owns **logical publish attempts** while guarding uncertain outcomes.

### 5.4. Retries do not extend business validity

If an event is meaningful only for 60 seconds after order creation, do not retry it the next day with a fresh 60-second TTL as if it just happened.

Persist an independent `businessExpiresAt` timestamp and check it before publishing:

~~~text
occurredAt         = 2026-11-17T10:00:00Z
businessExpiresAt  = 2026-11-17T10:01:00Z

Attempt #1 at 10:00:10: still valid
Attempt #2 at 10:00:30: still valid
Attempt #3 at 10:02:00: business window expired -> stop publishing, handle expiry
~~~

JMS TTL sets the **lifetime of a single send attempt**; creating a new message on retry can assign a new expiration timestamp. Both policies must be designed together.

## 6. ActiveMQ Classic Java example: bounded retry with a stable event ID

The example uses **ActiveMQ Classic 5.x, JMS 1.1 (`javax.jms`)**, and Maven artifact `org.apache.activemq:activemq-client` matching your broker/JDK. It sends an `InvoiceRequested` command using **PERSISTENT + a transacted Session**, up to 4 attempts.

**Demo limitations:** the code retries every `JMSException` to keep structure clear; production must distinguish permanent failures, persist to a durable outbox, and alert. Each attempt opens a fresh connection/session to isolate attempts; high-throughput apps should use connection pools/lifecycle reuse. Hardcoded credentials below are for lab use only.

~~~java
import java.util.concurrent.ThreadLocalRandom;
import java.util.UUID;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

import org.apache.activemq.ActiveMQConnectionFactory;

public final class ClassicRetryPublisher {
    private static final String URL = "tcp://localhost:61616";
    private static final String USER = "app";
    private static final String PASSWORD = "lab-secret";
    private static final int MAX_ATTEMPTS = 4;

    public static void main(String[] args) throws Exception {
        // Demo only: in production, read eventId from a committed outbox.
        String eventId = UUID.randomUUID().toString();
        String payload =
                "{\"eventId\":\"" + eventId
                + "\",\"orderId\":\"O-1001\"}";

        publishWithRetry(eventId, payload);
    }

    static void publishWithRetry(String eventId, String payload)
            throws InterruptedException, JMSException {
        JMSException last = null;

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            try {
                sendOneTransaction(eventId, payload);
                System.out.println("Published eventId=" + eventId
                        + ", attempt=" + attempt);
                return;
            } catch (JMSException failure) {
                last = failure;

                // UNKNOWN: commit may already have succeeded on the broker.
                System.err.println("Attempt " + attempt
                        + " uncertain for eventId=" + eventId
                        + ": " + failure.getMessage());

                if (attempt == MAX_ATTEMPTS) {
                    break;
                }

                long capMillis = Math.min(
                        8_000L, 250L << (attempt - 1));
                long delayMillis = ThreadLocalRandom.current()
                        .nextLong(capMillis + 1);
                Thread.sleep(delayMillis);
            }
        }

        // Caller/outbox must retain event in pending or unknown state.
        throw new JMSException(
                "No confirmed publish after " + MAX_ATTEMPTS
                + " attempts for eventId=" + eventId
                + "; do not discard the event",
                last == null ? null : last.getErrorCode());
    }

    static void sendOneTransaction(String eventId, String payload)
            throws JMSException {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(URL);

        Connection connection = null;
        Session session = null;
        MessageProducer producer = null;

        try {
            connection = factory.createConnection(USER, PASSWORD);
            session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);

            Queue queue = session.createQueue("billing.commands");
            producer = session.createProducer(queue);
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);

            TextMessage message = session.createTextMessage(payload);
            message.setJMSType("invoice.requested.v1");
            message.setStringProperty("eventId", eventId);

            producer.send(message);
            session.commit(); // Only returning cleanly confirms publish.
        } finally {
            // Closing an uncommitted session drops pending local state.
            // If commit reply was lost, closing local session does not prove
            // the broker rolled back; retries can still create duplicates.
            closeQuietly(producer);
            closeQuietly(session);
            closeQuietly(connection);
        }
    }

    static void closeQuietly(MessageProducer producer) {
        if (producer != null) {
            try { producer.close(); }
            catch (JMSException ignored) { /* log in production */ }
        }
    }

    static void closeQuietly(Session session) {
        if (session != null) {
            try { session.close(); }
            catch (JMSException ignored) { /* log in production */ }
        }
    }

    static void closeQuietly(Connection connection) {
        if (connection != null) {
            try { connection.close(); }
            catch (JMSException ignored) { /* log in production */ }
        }
    }
}
~~~

**Design analysis:**

1. `eventId` is generated **outside the retry loop**. With a real outbox, it must be durably persisted before the dispatcher runs so restarts never generate a different ID.
2. Each attempt creates `Session.SESSION_TRANSACTED`. `producer.send()` and `session.commit()` share one local JMS transaction.
3. If `commit()` returns normally, the caller has provider-level confirmation that publish completed. If it throws `JMSException`, the caller treats the outcome as **uncertain**, even though a copy may already exist on the broker.
4. Backoff uses full jitter and a bounded attempt count.
5. `Session`/`Connection` in JMS 1.1 are not `AutoCloseable`, so `finally` closes them. `closeQuietly` prevents cleanup exceptions from masking the primary send failure; log cleanup failures in production.
6. The `JMSException` thrown after exhausting attempts states "no confirmed publish," **not an assertion that the broker lacks the message**. Callers must keep the event pending/unknown.

**Important:** the snippet above does not yet provide error classification, send timeouts, a durable outbox, broker deduplication, or an idempotent consumer. It demonstrates the producer-side retry loop, not a recipe proving exactly-once. In production, retry only recoverable errors and use time-bounded connection/transport configuration.

### 6.1. Necessary improvement: stop retrying permanent failures

Instead of catching every `JMSException` and retrying, real systems classify errors per provider:

~~~text
if credential/configuration/destination/authorization error:
    mark OUTBOX_BLOCKED; alert; do not fast-retry

if transient connection/broker unavailable:
    mark OUTBOX_PENDING; retry with backoff + jitter

if send/commit outcome unknown:
    mark OUTBOX_UNKNOWN; retry with same eventId + deduplication
    or reconcile per business contract
~~~

There is no universal `isRetryable(JMSException)` method across all JMS providers. A classifier is an adapter tied to client/broker version and real failure modes, and should be tested with intentionally injected faults.

## 7. Classic Failover Transport: prevent two retry layers from fighting

The ActiveMQ Classic Java client provides **Failover Transport** to reconnect automatically when a broker becomes temporarily unreachable. Illustrative URL:

~~~text
failover:(tcp://broker-a:61616,tcp://broker-b:61616)?randomize=false&initialReconnectDelay=250&maxReconnectDelay=4000&maxReconnectAttempts=5
~~~

Failover transport manages **protocol-level reconnection/transport request replay per Classic client mechanics**. It does not automatically make business operations exactly-once. An interrupted send recovered by the client has a different observability boundary from an app **constructing a fresh message and calling send again**.

If you simultaneously combine:

- A failover transport with long reconnect waits;
- An application JMS retry loop with `maxAttempts`;
- An outbox scheduler replaying every few seconds;

then connection counts, send attempts, and total wait times become unpredictable. Assign **one control boundary per layer**:

| Layer | Appropriate responsibility | What NOT to do |
|---|---|---|
| Failover transport | Reconnect, absorb brief network blips within configured bounds | Wait indefinitely without an application deadline |
| JMS send transaction | Confirm publish via `commit()` | Infer from `send()` that business work completed |
| Outbox dispatcher | Persist publish intent, bound retries, record attempts/unknowns | Generate a new event ID on each attempt |
| Consumer/business DB | Prevent duplicate business execution | Treat `JMSMessageID` as a unique business-event key |

When using Classic's `timeout`, `maxReconnectAttempts`, or async send options, consult documentation for your exact version and test killing the broker mid-`send/commit`. **A timeout does not prove the broker rejected the message.** Moreover, failover clients buffer/replay messages within specific caches and limits; never assume every cache/replay setting is safe across all workloads and transactions.

## 8. Artemis duplicate detection: reducing broker duplicates on resend

Artemis has a dedicated **duplicate message detection** feature using a **duplicate detection ID** attached to messages. This is a useful addition on the **broker ingress path**, complementing application `eventId` and idempotent consumers.

With the Artemis JMS client, set the property named `_AMQ_DUPL_ID` to a stable ID for the same event:

~~~java
// Jakarta JMS; effective only with Artemis client/broker supporting this feature.
TextMessage message = context.createTextMessage(payload);

message.setStringProperty("eventId", stableEventId);    // Business
message.setStringProperty("_AMQ_DUPL_ID", stableEventId); // Artemis broker

context.createProducer()
       .setDeliveryMode(DeliveryMode.PERSISTENT)
       .send(queue, message);
~~~

When Artemis receives messages carrying a duplicate detection ID already present in that **address's ID cache**, the broker can detect and drop duplicates per feature semantics. This checks the **message ID at the broker**, not invoice state in your database.

### 8.1. Limits of the duplicate ID cache

- **The cache has finite size**; older IDs get evicted as newer messages arrive. Late retries may no longer be detected as duplicates.
- Depending on configuration, the cache can be persisted; verify behavior across restarts, failovers, and replication.
- Detection scope is tied to an **address**, so changing addresses, topologies, clusters, or routing paths can alter results.
- The ID must stay identical **across every attempt of the same event**, and distinct between independent events.
- Accidentally reusing one ID for two different events can cause a valid message to be dropped.
- Duplicate detection **does not replace unique keys/idempotency in the consuming database**.

Artemis configuration typically includes core cache parameters:

~~~xml
<!-- Illustrative parameters inside <core> of broker.xml.
     Verify against your Artemis schema/version. -->
<id-cache-size>20000</id-cache-size>
<persist-id-cache>true</persist-id-cache>
~~~

Size `id-cache-size` and `persist-id-cache` against throughput, maximum retry window, and HA topology. For instance, 20,000 IDs at 2,000 distinct events/second covers roughly 10 seconds of history under simple conditions. That would not protect a retry arriving minutes later; never treat that simple division as a formal SLA—measure against actual traffic.

**Do not treat `_AMQ_DUPL_ID` as a standard JMS requirement that ActiveMQ Classic must understand.** It is Artemis-specific and must be verified across AMQP/OpenWire clients, bridges, or other broker versions. A multi-broker application should keep its own standard `eventId` and enable duplicate detection as a broker-specific optimization.

### 8.2. Separating three layers of duplicate protection

| Layer | Mechanism | What it prevents | What it does NOT guarantee |
|---|---|---|---|
| **Producer/outbox** | Preserves event ID, bounds retries | Avoids minting new logical events on retry | Does not prevent the broker from receiving two copies of the event |
| **Artemis broker** | `_AMQ_DUPL_ID` and duplicate ID cache | Drops duplicate sends still present inside the cache window | Does not govern DB side effects or duplicates outside cache scope |
| **Consumer DB** | Unique key/inbox, business transaction | Prevents executing business side effects twice for the same event | Does not stop the broker from receiving/storing two messages |

This framing prevents mistaking "the broker dropped a duplicate message" for "the whole system is end-to-end exactly-once."

## 9. Transactional outbox: never losing publish intent on process crash

An in-memory retry loop only helps while the process stays alive. If Order Service commits its DB and crashes before sending the event to the broker, the order exists yet `InvoiceRequested` may never be sent.

**Transactional outbox** closes the gap between the business database and message publishing:

~~~mermaid
flowchart LR
    A["Business transaction"] --> B["Commit Order + Outbox row in same DB transaction"]
    B --> C["Outbox dispatcher"]
    C -->|JMS send/commit| D["ActiveMQ queue"]
    C -->|publish confirmed| E["Mark SENT"]
    D --> F["Consumer"]
    F --> G["Inbox / unique event ID + business DB commit"]
    G --> H["JMS ACK"]
~~~

### 9.1. Minimal schema example

PostgreSQL example:

~~~sql
CREATE TABLE outbox_events (
    event_id        UUID PRIMARY KEY,
    event_type      TEXT NOT NULL,
    destination     TEXT NOT NULL,
    payload_json    TEXT NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('PENDING', 'SENT', 'BLOCKED')),
    attempts        INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at         TIMESTAMPTZ
);
~~~

When creating an order, a single database transaction writes **the order and outbox row** together:

~~~sql
BEGIN;

INSERT INTO orders(id, status) VALUES ('O-1001', 'CREATED');

INSERT INTO outbox_events(
    event_id, event_type, destination, payload_json, status)
VALUES (
    'b6a3ecb6-0d48-4b46-9a90-efcbba08ea45',
    'invoice.requested.v1',
    'billing.commands',
    '{"eventId":"b6a3ecb6-0d48-4b46-9a90-efcbba08ea45","orderId":"O-1001"}',
    'PENDING'
);

COMMIT;
~~~

The dispatcher queries due pending rows, **claims them with an appropriate lease/lock mechanism** so multiple instances do not publish the same row together, reads the stored `eventId`/payload, and sends over JMS. Only once send/commit is confirmed does it update status to `SENT`.

If the broker commits the message and the dispatcher crashes before updating `SENT`, the outbox row remains pending and will be resent. This is intentional: **at-least-once publish + stable `eventId` + idempotent consumer**.

### 9.2. Operational mistakes to avoid with an outbox

- Never delete the outbox row immediately upon calling `send()` before confirmation/commit.
- Never regenerate `eventId` when picking up a row after a process restart.
- Never mark `SENT` merely because an async call was enqueued in a client buffer.
- Never hold a DB transaction locking rows for **seconds or minutes** waiting for broker reconnect; use expiring leases/ownership and bounded timeouts.
- Never lose retryability when `SENT` failed to write; if the broker already has the message, retries must reuse the exact same ID.
- Never delete pending/unknown rows just because retry limits expired. Transition them to `BLOCKED` for operator handling based on criticality.
- Never use an outbox as an excuse to skip monitoring latency, queue lag, and actual duplicate rates.

### 9.3. How should business statuses be interpreted?

| Outbox status | Accurate meaning |
|---|---|
| `PENDING` | Needs continued publishing; broker may already hold a copy if a prior attempt was uncertain |
| `SENT` | Dispatcher observed successful publish outcome; does not prove Billing finished processing |
| `BLOCKED` | Error requires fix/approval before continuing; does not mean the event was canceled |
| `UNKNOWN` (if added by system) | Send outcome unconfirmed; must reconcile or retry with the same ID |

Which rows matter most when investigating duplicates? Rows sharing an `eventId` with multiple send attempts, paired with broker/consumer logs showing retry timestamps and causes. A `SENT` record does not mean "invoiced"; if needed, track explicit business status or completion events separately.

## 10. Idempotent consumer: the final boundary preventing duplicate business effects

Producers bound send attempts, yet cannot guarantee consumers never see duplicates caused by:

- Producer retries after uncertain commits.
- Broker/client delivery replays after network interruptions.
- Consumer processing succeeding and crashing before ACK.
- Operators replaying messages from a DLQ or outbox history.

Consumers must process the same `eventId` **safely across repetitions**. Example inbox table:

~~~sql
CREATE TABLE consumed_events (
    consumer_name TEXT NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Inside **one database transaction** of the Billing consumer:

~~~text
BEGIN DB TRANSACTION
  INSERT INTO consumed_events(consumer_name, event_id)
  VALUES ('billing-service', eventId)
  ON CONFLICT DO NOTHING
  RETURNING event_id

  If INSERT succeeded:
      Create invoice / update business state in the SAME DB transaction

  If row already existed:
      Skip side effects because this event was already processed
COMMIT DB TRANSACTION

After DB commit succeeds -> JMS ACK/commit
~~~

If the database transaction fails, **do not ACK the message as processed**. If the DB commits and JMS ACK fails, redelivery finds the inbox row, skips the side effect, and safely ACKs.

**Condition:** the side effect and inbox insert must share a transaction or equivalent idempotency mechanism. If the consumer calls third-party APIs (email, payments), pass an idempotency key supported by that external system or use a dedicated workflow to prevent duplicate calls.

## 11. Fault-injection tests: proving duplicates happen and are handled

Testing only under healthy broker conditions hides these bugs. Design the scenarios below with a test queue, explicit `eventId`s, and observability on both producer and consumer.

### Test A — Retry when broker has not received it

1. Stop the broker before creating a connection.
2. Persist `EVT-A` with a fixed payload in the outbox; run the dispatcher.
3. Observe failed attempts and increasing backoff.
4. Start the broker and let the dispatcher retry.
5. Verify the queue receives the message and the outbox transitions to `SENT` once publish confirms.

**Expectation:** once the broker returns, the message publishes successfully; no outbox row vanishes on timeout.

### Test B — Commit reply lost

1. Use a network proxy/test harness that cuts the connection **after the broker commits** but before the producer receives the response.
2. Producer observes a `commit()` failure, records unknown state, and preserves `eventId=EVT-B`.
3. Let the dispatcher retry to success.
4. Verify two JMS messages may exist with the same `EVT-B` and different `JMSMessageID`s.
5. An inbox-backed consumer creates **one** invoice and ACKs every valid delivery.

**Expectation:** the app neither drops the event nor creates two invoices. This timing is hard to reproduce by "randomly killing the broker"; you must explicitly sever the response path to demonstrate uncertain outcomes.

### Test C — Dispatcher crashes before marking `SENT`

1. Send and commit a message successfully.
2. Intentionally kill the dispatcher **before** updating the outbox row to `SENT`.
3. Restart; the dispatcher sees the pending outbox row and resends the same ID.
4. Observe duplicate delivery and idempotent consumer behavior.

**Expectation:** one logical event, possibly multiple send attempts, **one business side effect**.

### Test D — Artemis duplicate detection

1. Declare queue `billing.commands` on Artemis and enable an appropriate duplicate ID cache.
2. Send two messages carrying the same `_AMQ_DUPL_ID=EVT-D` to the **same address**.
3. Observe the broker accepting only per duplicate-detection semantics while the ID remains cached.
4. Test two distinct IDs to confirm independent events still arrive.
5. Retest after restart/HA per `persist-id-cache`, after pushing many other IDs through the cache, and across address changes to map its boundaries.

**Expectation:** the feature suppresses short-window broker duplicates, yet a **consumer inbox remains essential** for duplicates arriving outside cache scope or via other paths.

### Test E — Permanent error

1. Use an account lacking send permission or target a forbidden destination.
2. Verify the producer does not spin in an infinite tight retry loop.
3. Move the row to `BLOCKED`, alerting with error code, destination, and `eventId` without logging sensitive payloads.
4. After fixing permissions, approve replaying the same `eventId`.

**Expectation:** the retry policy separates recoverable errors from configuration errors.

### Test F — Backpressure

1. Stop consumers and send sufficient load in a lab environment.
2. Observe producer latency, queue backlog, broker memory/store usage, and timeouts.
3. Add jitter/rate limiting and measure attempts/minute while the broker is full.
4. Start consumers; verify the backlog drains and the dispatcher resumes cleanly.

**Expectation:** retries do not worsen congestion; the system throttles pressure and avoids burning CPU while the broker is degraded.

## 12. Minimum metrics and logs to operate retries

Structured logs per attempt should capture:

~~~json
{
  "eventId": "EVT-1001",
  "destination": "billing.commands",
  "attempt": 3,
  "state": "UNKNOWN",
  "elapsedMs": 1700,
  "errorClass": "JMSException",
  "nextRetryDelayMs": 890
}
~~~

Avoid logging full sensitive payloads. If a `JMSMessageID` is available after send, use it to correlate broker logs, while keeping **`eventId` as the primary key of a logical publish**.

Useful metrics:

| Metric | Meaning |
|---|---|
| `outbox_pending_total` | Events still lacking publish confirmation |
| `outbox_oldest_age_seconds` | Wait age of the oldest pending event |
| `publish_attempts_total{result}` | Attempt count by success/unknown/rejected |
| `publish_retry_delay_seconds` | Backoff and connection pressure |
| `publish_confirmed_latency_seconds` | Elapsed time from event creation to publish confirmation |
| `duplicate_event_detected_total` | Duplicates caught by consumer inbox or broker |
| `publish_blocked_total{reason}` | Unrecoverable failures requiring intervention |
| `broker_queue_depth`, `producer_send_latency` | Assess backpressure and broker capacity |

Alerts must evaluate **outbox pending age** and **error rates**, not merely whether the producer is retrying. A system retrying continuously without ever confirming publishes is still an outage.

## 13. Common pitfalls

| Misconception | Consequence | Right approach |
|---|---|---|
| "`send()` threw an exception, so the broker definitely never received it." | Retry can create a second copy | Treat send/commit errors as unknown absent proof |
| "JMS transactions give exactly-once from Order DB to Billing DB." | Two DBs/brokers are not automatically atomic | Use outbox + inbox/idempotency, or explicitly tested XA |
| "Retries must generate a new UUID so every message is unique." | Loses ability to recognize the same event | Keep one stable `eventId` across all attempts |
| "`JMSMessageID` is enough." | Each new send can assign a different ID | Use a business `eventId` |
| "Persistent producers never produce duplicates." | Confuses durability with deduplication | Separate durability, retries, and idempotency |
| "Retrying 100 times immediately helps recovery." | Triggers retry storms against an overloaded broker | Bounded retries + backoff + jitter + rate limits |
| "Failover transport guarantees zero duplicate messages." | Does not cover app/outbox retries or uncertain commits | Test transport and enforce business-layer deduplication |
| "Artemis `_AMQ_DUPL_ID` replaces consumer idempotency." | Finite cache can miss late duplicates | Treat as a supplemental duplicate-reduction layer only |
| "Mark outbox `SENT` before broker commit to cut latency." | Permanently drops events if broker send fails | Mark `SENT` only after confirmed publish |
| "Delete events after 4 failed attempts." | Drops publish intent during prolonged outages | Retain pending/blocked with an operational runbook |
| "Rebuilding the message per retry means payload can change." | Two deliveries of one event carry conflicting payloads | Persist payload/schema alongside `eventId` |
| "JMS TTL on retries preserves the original business deadline." | Late retries resurrect expired business events | Store `businessExpiresAt` and check before sending |

## 14. Pre-production producer review checklist

- [ ] `eventId` is generated once at event creation and **durably persisted** with the payload.
- [ ] Publish mechanism survives process restarts without dropping unconfirmed events.
- [ ] Input/permission/config errors are classified separately from transient failures.
- [ ] `send/commit` timeouts are treated as **unknown** whenever rollback cannot be proved.
- [ ] Every attempt is time-bounded; max attempts, backoff, jitter, and total deadline are configured.
- [ ] There is one clear retry owner across transport failover, JMS publisher, and outbox dispatcher.
- [ ] `PERSISTENT`/transactions are configured as required, without equating them to business completion.
- [ ] If using Artemis duplicate detection, IDs are stable, cache size/persistence fits, and restarts/evictions were tested.
- [ ] Consumers prevent duplicate side effects via event ID and business transactions.
- [ ] Exhausted events remain queued or blocked for handling rather than dropped.
- [ ] Metrics for pending age, attempt outcomes, duplicates, broker backlog, and alerts are ready.
- [ ] Broker down, lost reply mid-commit, dispatcher crash post-commit, backpressure, and ACL errors have been tested.

## 15. Conclusion

Producer-side retries solve the problem of **increasing send reliability under transient failures**, while simultaneously introducing duplication risk whenever the broker received a message whose confirmation was lost. The sound design **preserves one `eventId` across every attempt**, applies **bounded retries with backoff/jitter and error classification**, persists publish intent in a **transactional outbox**, and enforces an **idempotent consumer**.

ActiveMQ Classic contributes persistent delivery, JMS transactions, and failover transport; Artemis adds duplicate detection via `_AMQ_DUPL_ID` and its broker cache. Those mechanisms improve reliability, yet never replace the business contract of "one event, one effect"—especially across crashes, late retries, and external database systems.
