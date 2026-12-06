# Transactional outbox for coordinating data updates and message publishing

> **Chapter:** Reliability  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic and Artemis in asynchronous messaging with queues/topics/routing, JMS, acknowledgment, transactions, redelivery, DLQs, security, and reliable broker operations.  
> **Scope:** Solving the problem of **writing to a database and publishing a message from the same business change**. Examples use **PostgreSQL, Java/JDBC, Jakarta JMS, and ActiveMQ Artemis**; the outbox mechanism does not depend on a specific broker. No additional `SPECIAL_NOTE`.

## 1. The problem: DB update succeeds without a message

Suppose the **`POST /orders`** API must create an order in PostgreSQL and publish a `ShippingRequested` event to the `shipping.commands` queue on ActiveMQ Artemis. The shipping worker only begins processing when it receives the message.

A naive implementation uses two independent systems:

~~~java
orderRepository.insert(order);            // PostgreSQL COMMIT
jmsProducer.send(shippingQueue, message); // JMS SEND
~~~

The first line succeeds, yet the JVM can die before the second line. The order exists, but the shipping worker has no idea there is work to do. Reversing the order is also unsafe:

~~~java
jmsProducer.send(shippingQueue, message); // Broker accepts
orderRepository.insert(order);            // DB may roll back
~~~

The worker may receive `ShippingRequested` for an order that was never created successfully. Even when both operations live in the same Java method or share a `@Transactional` annotation, **a JDBC transaction and a JMS transaction do not automatically become a single atomic transaction**.

Transactional outbox changes the flow:

1. In **one PostgreSQL transaction**, write the business data **and** an outbox record describing the message to publish.
2. Commit that transaction: **both exist or both roll back together**.
3. An independent **relay** process reads committed outbox records and publishes them to the broker.
4. Only after receiving an appropriate publish/commit outcome does the relay mark the record published. If the outcome is uncertain, the relay can retry.
5. The consumer processes by **immutable `eventId`**, tolerating the same message being published or delivered multiple times.

~~~mermaid
flowchart LR
    API["Order API"] -->|"One DB transaction"| DB[("orders + outbox_events")]
    DB -->|"Poll or CDC"| R["Outbox relay"]
    R -->|"JMS persistent send + commit"| B[["ActiveMQ queue: shipping.commands"]]
    B -->|"Delivery may repeat"| W["Shipping consumer"]
    W -->|"DB transaction"| S[("shipment_jobs + consumer_inbox")]
    W -->|"JMS ACK after DB commit"| B
~~~

**Core outbox guarantee:** there is no state where **an order committed without saving the intent to publish the message**. It **does not** create an atomic transaction between the DB and the broker; therefore, **at-least-once publication** and **idempotent consumption** are mandatory parts of the design.

### 1.1. Precisely distinguishing three meanings of "success"

| Evidence | What can be stated? | What cannot be inferred |
|---|---|---|
| `orders + outbox_events` DB commit | Business intent and publish intent were saved **atomically in the DB** | The broker has received the message |
| Relay `JMSContext.commit()` succeeded | The send transaction on the broker/JMS side was confirmed by the provider per configuration | The consumer has processed it successfully |
| Consumer DB commit, then JMS ACK | The business effect in the consumer DB was saved; the broker can remove the message after ACK | All side effects outside the DB are automatically exactly-once |

In this example, the HTTP API can return `201 Created` for the persisted **order resource**; status `shipping=PENDING` remains accurate. Do not respond "shipment created" immediately upon committing the outbox.

## 2. Why local transactions or JMS transactions alone are not enough

Examine four failure points:

~~~text
Order DB             Relay                 ActiveMQ broker
   |                   |                            |
   | COMMIT order      |                            |
   X <crash>           |                            |  (no outbox)
   |                   |                            |
   | COMMIT order      |                            |
   | + outbox          |                            |
   |------------------>| poll committed outbox      |
   |                   |--- JMS SEND/COMMIT ------->|
   |                   X <crash before mark>         |  (message already exists)
   |                   |                            |
   |                   | retry same eventId ------->|  (may duplicate)
~~~

- **Without outbox:** crashing after committing the order and before publishing loses the publish intent.
- **With outbox:** if the order commits, the outbox record also commits; the relay can read and publish it even if the API dies.
- **Relay dies after JMS commit but before DB update `PUBLISHED`:** the broker has the message, the outbox is still unmarked, so the relay publishes it again next time; **duplicates may occur**.
- **Consumer dies after DB commit but before JMS ACK:** the broker redelivers; the consumer must prevent duplicate business effects.

Do not try to patch this gap with `Thread.sleep`, blind retries, or holding a JDBC transaction open during a broker call. Two commits belong to two independent resource managers. XA/2PC can coordinate **resources that genuinely support XA**, but brings its own recovery, timeouts, transaction logs, operations, and availability trade-offs; outbox is commonly chosen when **eventual consistency and duplicate delivery** are acceptable with simpler distributed coordination.

## 3. Designing stateful, recoverable outbox data

The following PostgreSQL example uses three states:

- **`PENDING`**: committed record eligible to be claimed by a relay once `next_attempt_at` is due.
- **`IN_FLIGHT`**: a relay claimed it with a `claim_token` and a time-bounded lease.
- **`PUBLISHED`**: the relay received the JMS send/commit result and updated this outcome in the DB.

`PUBLISHED` **does not** mean the consumer finished. If the system needs to track business task status, use a dedicated status table such as `shipments` or `order_shipping_status`.

### 3.1. Illustrative PostgreSQL schema

~~~sql
CREATE TABLE orders (
    order_id         VARCHAR(64) PRIMARY KEY,
    state            VARCHAR(24) NOT NULL DEFAULT 'PLACED',
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    event_id          UUID PRIMARY KEY,
    aggregate_type    VARCHAR(80) NOT NULL,
    aggregate_id      VARCHAR(128) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type        VARCHAR(120) NOT NULL,
    payload           JSONB NOT NULL,
    status            VARCHAR(16) NOT NULL DEFAULT 'PENDING'
                      CHECK (status IN ('PENDING','IN_FLIGHT','PUBLISHED')),
    attempt_count     INTEGER NOT NULL DEFAULT 0
                      CHECK (attempt_count >= 0),
    next_attempt_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    claim_token       UUID,
    lease_until       TIMESTAMPTZ,
    last_error        TEXT,
    published_at      TIMESTAMPTZ,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX outbox_due_idx
    ON outbox_events (next_attempt_at, created_at)
    WHERE status = 'PENDING';

CREATE INDEX outbox_expired_lease_idx
    ON outbox_events (lease_until)
    WHERE status = 'IN_FLIGHT';

-- Depending on the domain contract, forbid writing two events of the same type
-- at the same version of an aggregate:
CREATE UNIQUE INDEX outbox_aggregate_event_version_idx
    ON outbox_events
       (aggregate_type, aggregate_id, event_type, aggregate_version);
~~~

**Meaning of key columns:**

| Column | Why it is needed |
|---|---|
| `event_id` | Business identifier **stable across retries**; consumers use it for deduplication. Do not substitute `JMSMessageID`. |
| `aggregate_id` and `aggregate_version` | Supports correlation and detecting out-of-order event processing per aggregate. |
| `event_type` + `payload` | Data contract for the receiver; include `schemaVersion` in the payload when schema evolution is needed. |
| `status` | Progress of the **relay**, not the business outcome. |
| `claim_token`, `lease_until` | Enables multiple relays to claim safely; detects dead relays or expired leases. |
| `attempt_count`, `next_attempt_at`, `last_error` | Retries with backoff and diagnostics. |
| `published_at` | Timestamp when the relay confirmed publication; used for metrics/retention. |

Some outbox setups only need an append-only table with `published_at` and `SELECT FOR UPDATE SKIP LOCKED`; the schema above targets **multi-relay polling** that may encounter crashes and requires explicit lease handling. Do not add every column if the workload does not need them, but once relays run in parallel, ownership and recovery mechanisms must be consistent.

**Version constraint:** the unique index on `aggregate_type, aggregate_id, event_type, aggregate_version` only makes sense if the domain model permits at most one event *of the same type* per aggregate version. If one valid transaction emits multiple events of the same type from the same aggregate version, adjust the key accordingly. `aggregate_version` does not automatically guarantee strict delivery order.

### 3.2. What content should an outbox record carry?

Example:

~~~json
{
  "schemaVersion": 1,
  "eventId": "93c0125b-5043-4605-ae3d-84aa0d41afe2",
  "eventType": "ShippingRequested",
  "orderId": "order-1029",
  "occurredAt": "2026-11-17T08:00:00Z"
}
~~~

Store **enough information for the consumer to process**, rather than dumping arbitrary full business objects into the payload. Use IDs, schema version, event type, and required facts; avoid passwords, tokens, and unnecessary sensitive data. If the consumer must query extra data from the source API, consider whether the source API is timely, versioned, and meets consistency expectations.

Distinguish:
- **Command** `ShippingRequested`: "perform this work"; can be sent to a queue for one worker group.
- **Domain event** `OrderPlaced`: "this happened"; may need multiple subscribers, topics, or multicast.

Outbox works for both commands and events; the **JMS destination, routing, and consumer semantics** must match the actual contract.

## 4. Writing the business row and outbox row in exactly one DB transaction

The standard API pattern uses one transaction in the **same PostgreSQL database**:

~~~sql
BEGIN;

INSERT INTO orders(order_id, state)
VALUES ('order-1029', 'PLACED');

INSERT INTO outbox_events(
    event_id, aggregate_type, aggregate_id,
    aggregate_version, event_type, payload
) VALUES (
    '93c0125b-5043-4605-ae3d-84aa0d41afe2',
    'Order', 'order-1029', 1, 'ShippingRequested',
    '{"schemaVersion":1,"eventId":"93c0125b-5043-4605-ae3d-84aa0d41afe2",
      "eventType":"ShippingRequested","orderId":"order-1029"}'::jsonb
);

COMMIT;
~~~

If **any** SQL statement fails, both roll back. If the process crashes after COMMIT, the outbox row remains for the relay to process. **Do not send JMS inside this DB transaction** just to feel safe: JDBC commit and JMS commit are still not atomic, while DB locks get held much longer.

### 4.1. Java/JDBC: one transaction, two INSERTs

Uses an application-configured `DataSource`. The snippet below has no DI framework dependencies:

~~~java
package lab;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class OrderWriter {
    private final DataSource dataSource;

    public OrderWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public UUID placeOrder(String orderId) throws SQLException {
        UUID eventId = UUID.randomUUID();

        try (Connection db = dataSource.getConnection()) {
            db.setAutoCommit(false);
            try {
                try (PreparedStatement st = db.prepareStatement(
                        "INSERT INTO orders(order_id, state) "
                        + "VALUES (?, 'PLACED')")) {
                    st.setString(1, orderId);
                    st.executeUpdate();
                }

                try (PreparedStatement st = db.prepareStatement(
                        "INSERT INTO outbox_events("
                        + "event_id, aggregate_type, aggregate_id,"
                        + "aggregate_version, event_type, payload) "
                        + "VALUES (?, 'Order', ?, 1, 'ShippingRequested', "
                        + "jsonb_build_object("
                        + "'schemaVersion', 1, "
                        + "'eventId', CAST(? AS text), "
                        + "'eventType', 'ShippingRequested', "
                        + "'orderId', CAST(? AS text)))")) {
                    st.setObject(1, eventId);
                    st.setString(2, orderId);
                    st.setString(3, eventId.toString());
                    st.setString(4, orderId);
                    st.executeUpdate();
                }

                db.commit();      // Order + outbox are persisted together.
                return eventId;
            } catch (SQLException | RuntimeException ex) {
                db.rollback();    // Never commit only one of the two rows.
                throw ex;
            }
        }
    }
}
~~~

**Prerequisite:** both INSERTs must use the **same `Connection`** in the same DB transaction. If an ORM or repository silently opens separate connections/transactions, the pattern loses atomicity; inspect the actual transaction manager. When the two tables live in **two different databases/resources**, a local JDBC transaction cannot span both either.

**HTTP retries:** if a client resends the same request after a timeout, generating a new `eventId` could emit two shipping requests for the same order. Production needs an **API idempotency key/unique business constraint** to return the result of the already-committed request, rather than merely catching a duplicate key error and returning an ambiguous failure. The example intentionally uses a unique `order_id` without implementing a full idempotent endpoint.

## 5. Relay polling: claim, publish, and mark with leases and ownership tokens

The relay determines recoverability. You should not let two instances read all `PENDING` rows with a plain `SELECT` and send concurrently; both could publish the same event.

A common design is:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: DB commit creates row
    PENDING --> IN_FLIGHT: relay claims + token + lease
    IN_FLIGHT --> PUBLISHED: JMS commit OK, update with matching token
    IN_FLIGHT --> PENDING: publish fails and schedules retry
    IN_FLIGHT --> IN_FLIGHT: lease expires, another relay reclaims
    PUBLISHED --> [*]: retain per retention / archive policy
~~~

In this example, **each relay claims one event at a time**, commits the claim quickly, and then calls the broker **outside any DB transaction**. This avoids holding row locks across network calls.

### 5.1. Safe claiming with PostgreSQL `SKIP LOCKED`

The following SQL runs in a **short DB transaction**:

~~~sql
WITH picked AS (
    SELECT event_id
    FROM outbox_events
    WHERE (status = 'PENDING' AND next_attempt_at <= now())
       OR (status = 'IN_FLIGHT' AND lease_until < now())
    ORDER BY created_at, event_id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_events AS o
SET status        = 'IN_FLIGHT',
    claim_token   = ?,
    lease_until   = now() + INTERVAL '60 seconds',
    attempt_count = o.attempt_count + 1
FROM picked AS p
WHERE o.event_id = p.event_id
RETURNING o.event_id, o.aggregate_id, o.event_type,
          o.payload::text AS payload_text,
          o.claim_token, o.attempt_count;
~~~

- `FOR UPDATE SKIP LOCKED` prevents parallel relays from **blocking each other on the same row** during selection.
- `claim_token` is a fresh UUID per claim, acting as a **fencing token for updating row state**.
- Lease expiration allows an event to be reclaimed if a relay crashes after claiming and before publishing.
- `attempt_count` aids metrics/retries, though it is not the exact number of times the broker definitely received the message.
- `ORDER BY created_at` only prioritizes older rows; with multiple relays and retries, it **does not guarantee event ordering for an order**.

**Lease limitation:** a relay might send to JMS very slowly, exceed its lease, and get reclaimed by another relay before its send completes. The fencing token only stops the stale relay from **updating the row status with an expired token**; it cannot recall a message already sent to the broker. Make publish timeouts shorter than the lease—or renew leases—and keep **consumers strictly idempotent**.

### 5.2. After JMS commit, mark published conditionally on token

~~~sql
UPDATE outbox_events
SET status       = 'PUBLISHED',
    published_at = now(),
    claim_token  = NULL,
    lease_until  = NULL,
    last_error   = NULL
WHERE event_id = ?
  AND claim_token = ?
  AND status = 'IN_FLIGHT';
~~~

If the UPDATE affects **0 rows**, the lease may have been reclaimed by another relay or the state changed; **do not** run a tokenless UPDATE to force `PUBLISHED`. The broker may have received the message from the old relay, while the new relay might publish it again. Emit a metric, investigate high token-mismatch rates, and rely on consumer deduplication.

If publishing fails or the **outcome is unknown**, set status back to `PENDING` with backoff using the held token:

~~~sql
UPDATE outbox_events
SET status          = 'PENDING',
    next_attempt_at = now() + (? * INTERVAL '1 second'),
    claim_token     = NULL,
    lease_until     = NULL,
    last_error      = ?
WHERE event_id = ?
  AND claim_token = ?
  AND status = 'IN_FLIGHT';
~~~

Never log full sensitive payloads/tokens into `last_error`; in production, normalize error codes and bound string length. If the database itself is unavailable and cannot update, the lease will expire and the row will still be reclaimed.

### 5.3. Java/JDBC + Jakarta JMS: minimal relay

A real application runs the relay periodically via a scheduler/worker. The snippet below shows **one `runOnce()` iteration**, suitable for embedding in a service supplied with a `DataSource`, `ConnectionFactory`, and credentials. It does not build a Spring application or HTTP server.

Corresponding Maven dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <version>42.7.4</version>
    </dependency>
    <dependency>
        <groupId>org.apache.activemq</groupId>
        <artifactId>artemis-jakarta-client</artifactId>
        <version>2.40.0</version>
    </dependency>
    <dependency>
        <groupId>jakarta.jms</groupId>
        <artifactId>jakarta.jms-api</artifactId>
        <version>3.1.0</version>
    </dependency>
</dependencies>
~~~

Versions are **pinned for illustration**, with no claim of being the latest. The Artemis native Jakarta JMS client communicates using the appropriate protocol for an Artemis broker; ActiveMQ Classic 5.x typically requires `activemq-client` and the `javax.jms` namespace.

~~~java
package lab;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSException;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import java.util.UUID;

public final class OutboxRelay {
    private static final String ADDRESS = "shipping.commands";

    private final DataSource dataSource;
    private final ConnectionFactory jmsFactory;
    private final String brokerUser;
    private final String brokerPassword;

    public OutboxRelay(DataSource dataSource, ConnectionFactory jmsFactory,
                       String brokerUser, String brokerPassword) {
        this.dataSource = dataSource;
        this.jmsFactory = jmsFactory;
        this.brokerUser = brokerUser;
        this.brokerPassword = brokerPassword;
    }

    private record Event(UUID id, String aggregateId, String type,
                         String payload, UUID token, int attempts) {}

    // Scheduler invokes periodically; multiple instances may call concurrently.
    public boolean runOnce() throws SQLException {
        Optional<Event> item = claimOne();
        if (item.isEmpty()) {
            return false; // No event due yet.
        }

        Event event = item.get();
        try {
            publishToJms(event);
        } catch (Exception sendOrCommitFailure) {
            // JMS commit may have occurred even though client received an exception.
            // Retry same eventId; consumer must tolerate duplicates.
            scheduleRetry(event, sendOrCommitFailure);
            return true;
        }

        // JMS commit returned success; update DB independently of JMS.
        // If DB fails, let lease expire and retry (may publish duplicate).
        if (!markPublished(event)) {
            System.err.println("OUTBOX_STALE_CLAIM eventId=" + event.id());
        }
        return true;
    }

    private Optional<Event> claimOne() throws SQLException {
        String sql = """
            WITH picked AS (
                SELECT event_id FROM outbox_events
                WHERE (status='PENDING' AND next_attempt_at <= now())
                   OR (status='IN_FLIGHT' AND lease_until < now())
                ORDER BY created_at, event_id
                LIMIT 1 FOR UPDATE SKIP LOCKED
            )
            UPDATE outbox_events o
            SET status='IN_FLIGHT',
                claim_token=?,
                lease_until=now() + INTERVAL '60 seconds',
                attempt_count=o.attempt_count + 1
            FROM picked p
            WHERE o.event_id=p.event_id
            RETURNING o.event_id, o.aggregate_id, o.event_type,
                      o.payload::text AS payload_text,
                      o.claim_token, o.attempt_count
            """;

        UUID token = UUID.randomUUID();
        try (Connection db = dataSource.getConnection()) {
            db.setAutoCommit(false);
            try {
                Optional<Event> result;
                try (PreparedStatement st = db.prepareStatement(sql)) {
                    st.setObject(1, token);
                    try (ResultSet rs = st.executeQuery()) {
                        result = rs.next()
                                ? Optional.of(new Event(
                                        (UUID) rs.getObject("event_id"),
                                        rs.getString("aggregate_id"),
                                        rs.getString("event_type"),
                                        rs.getString("payload_text"),
                                        (UUID) rs.getObject("claim_token"),
                                        rs.getInt("attempt_count")))
                                : Optional.empty();
                    }
                }
                db.commit(); // Release row lock before calling JMS.
                return result;
            } catch (SQLException | RuntimeException ex) {
                db.rollback();
                throw ex;
            }
        }
    }

    private void publishToJms(Event event) throws JMSException {
        try (JMSContext jms = jmsFactory.createContext(
                brokerUser, brokerPassword,
                JMSContext.SESSION_TRANSACTED)) {

            Queue queue = jms.createQueue(ADDRESS);
            TextMessage message = jms.createTextMessage(event.payload());
            message.setStringProperty("eventId", event.id().toString());
            message.setStringProperty("aggregateId", event.aggregateId());
            message.setStringProperty("eventType", event.type());

            jms.createProducer()
               .setDeliveryMode(DeliveryMode.PERSISTENT)
               .send(queue, message);

            jms.commit(); // This is the JMS publish/commit milestone.
        }
    }

    private boolean markPublished(Event e) throws SQLException {
        String sql = """
            UPDATE outbox_events
            SET status='PUBLISHED', published_at=now(),
                claim_token=NULL, lease_until=NULL, last_error=NULL
            WHERE event_id=? AND claim_token=? AND status='IN_FLIGHT'
            """;
        try (Connection db = dataSource.getConnection();
             PreparedStatement st = db.prepareStatement(sql)) {
            st.setObject(1, e.id());
            st.setObject(2, e.token());
            return st.executeUpdate() == 1;
        }
    }

    private void scheduleRetry(Event e, Exception error)
            throws SQLException {
        String sql = """
            UPDATE outbox_events
            SET status='PENDING',
                next_attempt_at=now() + (? * INTERVAL '1 second'),
                claim_token=NULL, lease_until=NULL, last_error=?
            WHERE event_id=? AND claim_token=? AND status='IN_FLIGHT'
            """;

        // Illustrative exponential backoff: 2, 4, 8... capped at 300 seconds.
        long delaySeconds = Math.min(
                300L, 1L << Math.min(8, e.attempts()));

        try (Connection db = dataSource.getConnection();
             PreparedStatement st = db.prepareStatement(sql)) {
            st.setLong(1, delaySeconds);
            st.setString(2, error.getClass().getSimpleName());
            st.setObject(3, e.id());
            st.setObject(4, e.token());
            if (st.executeUpdate() != 1) {
                System.err.println(
                        "OUTBOX_RETRY_TOKEN_MISMATCH eventId=" + e.id());
            }
        }
    }
}
~~~

**Reading the code in scope:**

- `OrderWriter` commits **orders + outbox** in one DB transaction; `OutboxRelay` runs later, completely decoupled from that transaction.
- `claimOne()` uses `SKIP LOCKED` with a token/lease and **commits the claim before calling JMS**.
- `publishToJms()` performs a **JMS transacted send**; calling `send()` inside a transaction is not enough—`jms.commit()` is required.
- `markPublished()` is a **separate DB update after JMS commit**. It can fail, causing duplicate publishing when the lease expires.
- `scheduleRetry()` schedules a resend with the **same `eventId`**. On errors during `commit()`, the relay cannot conclude the broker did not receive it.
- The example uses a `60 seconds` lease and sends one event at a time to keep boundaries clear. Production must configure appropriate timeouts, lease renewal, jitter, batching, concurrency limits, and health checks.

**Pitfall to avoid in real environments:** calling `runOnce()` in an unthrottled infinite loop can hammer the DB continuously. Use a scheduler with backoff when the outbox queue is empty, bounded connection pools, metrics, and graceful shutdown. For tasks claimed by a killed process, lease expiration allows another relay to resume.

### 5.4. Matching Artemis broker configuration

Snippet placed **inside** the existing `<addresses>` block of `broker.xml`:

~~~xml
<address name="shipping.commands">
    <anycast>
        <queue name="shipping.commands" durable="true"/>
    </anycast>
</address>
~~~

The JMS queue sent to `shipping.commands` must route to the corresponding queue; the relay user needs **send** permission. Using persistent delivery mode does not replace storage/journal configuration, backup/replication, or expiry policies. For **ActiveMQ Classic**, configure Classic-specific queues/stores/security and client libraries; the DB outbox **does not require** a specific broker product.

## 6. Failure points that must be simulated

This table matters more than testing only the happy path:

| Failure location | Where is the data? | What can happen? | Expected behavior of a sound design |
|---|---|---|---|
| API dies **before DB commit** | No committed order/outbox | Request fails or is indeterminate | Transaction rolls back; retry API via idempotency key |
| API dies **after DB commit** | Order and `PENDING` outbox exist | Relay runs later | Publish intent is not lost |
| Relay dies **after claim, before JMS send** | Outbox `IN_FLIGHT`, broker may not have message | Lease still active | Lease expires → reclaimed |
| Relay sends, **JMS transaction rolls back** | Outbox remains `IN_FLIGHT`/`PENDING` | No successful publish commit | Retry keeping the same `eventId` |
| Broker commits JMS but reply is lost | Broker **may** have the message | Relay sees timeout/exception | Retry may duplicate; consumer deduplicates |
| JMS commit succeeds, relay dies **before DB mark** | Broker has message, outbox not yet `PUBLISHED` | Next relay publishes again | Consumer applies business logic only once |
| DB mark `PUBLISHED` succeeds | Relay fulfilled publish responsibility | Consumer may still be offline/failing | Track delivery and business state separately |
| Consumer DB commits, dies **before JMS ACK** | Business DB changed, broker may redeliver | Duplicate delivery | Consumer deduplicates by `eventId`, ACKs after DB commit |
| Consumer keeps failing to process | Message retries then may go to DLQ | Outbox still `PUBLISHED` | Monitor DLQ and business status; never equate published with completed |
| Relay lease expires during slow JMS send | Two relays may publish concurrently | Duplicate even without a crash | Fence DB update, size timeout/lease properly, idempotency |

A meaningful test must inspect **DB rows, queue messages, `eventId`, and business effects** both before and after the crash point.

## 7. Idempotent consumer: the indispensable partner of outbox

Outbox does not prevent duplicate publishing: the consumer **must** tolerate at least two deliveries for the same `eventId`.

For each independent processing group, use `(consumer_name, event_id)` as the unique key. If both **Shipping** and **Analytics** process the same event, they must not block each other simply because they share an event ID.

### 7.1. Consumer schema

Example inside the Shipping service's database:

~~~sql
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(80) NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE shipment_jobs (
    order_id      VARCHAR(64) PRIMARY KEY,
    status        VARCHAR(24) NOT NULL DEFAULT 'NEW',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

When receiving a message, the consumer executes **in one DB transaction**:

~~~sql
BEGIN;

INSERT INTO consumer_inbox(consumer_name, event_id)
VALUES ('shipping-worker', '93c0125b-5043-4605-ae3d-84aa0d41afe2')
ON CONFLICT DO NOTHING;

-- Only when the INSERT above actually added 1 row:
INSERT INTO shipment_jobs(order_id, status)
VALUES ('order-1029', 'NEW');

COMMIT;
-- ONLY THEN does the consumer ACK/COMMIT JMS
~~~

In real code, check the row count INSERTed into `consumer_inbox`; if **0**, treat the event as already processed and **skip the side effect** before ACKing. The SQL above only illustrates the flow, not an automated conditional script.

### 7.2. Java/JDBC consumer handler with explicit conditional

~~~java
package lab;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class ShippingInboxHandler {
    private final DataSource dataSource;

    public ShippingInboxHandler(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void process(UUID eventId, String orderId)
            throws SQLException {
        try (Connection db = dataSource.getConnection()) {
            db.setAutoCommit(false);
            try {
                int inserted;
                try (PreparedStatement st = db.prepareStatement(
                        "INSERT INTO consumer_inbox(consumer_name,event_id) "
                        + "VALUES ('shipping-worker', ?) "
                        + "ON CONFLICT DO NOTHING")) {
                    st.setObject(1, eventId);
                    inserted = st.executeUpdate();
                }

                if (inserted == 1) {
                    try (PreparedStatement st = db.prepareStatement(
                            "INSERT INTO shipment_jobs(order_id,status) "
                            + "VALUES (?, 'NEW')")) {
                        st.setString(1, orderId);
                        st.executeUpdate();
                    }
                }

                db.commit();
            } catch (SQLException | RuntimeException ex) {
                db.rollback();
                throw ex;
            }
        }
    }
}
~~~

With PostgreSQL, the unique constraint guarantees two concurrent consumers handling the same event cannot both mark success. When the first DB transaction rolls back, both the inbox marker and the business update roll back together; another transaction can process later.

**Limitation:** if the business handler also calls an external carrier API outside the DB, a local transaction cannot manage external side effects. You must use an **idempotency key with the partner** or record state/reconcile before retrying. For events with multiple versions/order states, deduplication by `eventId` alone does not guarantee ordering: you need version checks/optimistic locking or keyed serialization.

### 7.3. JMS ACK after DB commit

~~~java
// Snippet inside a consumer using jakarta.jms, one message per turn.
try (JMSContext jms = factory.createContext(
        user, password, JMSContext.SESSION_TRANSACTED)) {
    JMSConsumer consumer = jms.createConsumer(
            jms.createQueue("shipping.commands"));
    Message message = consumer.receive(5000);

    if (message != null) {
        try {
            UUID eventId = UUID.fromString(
                    message.getStringProperty("eventId"));
            String orderId = message.getStringProperty("aggregateId");

            handler.process(eventId, orderId); // DB COMMIT inside.
            jms.commit();                       // JMS ACK COMMIT afterward.
        } catch (Exception failure) {
            jms.rollback(); // Let broker redeliver per policy.
            throw failure;
        }
    }
}
~~~

Here `factory`, `user`, `password`, and `handler` are configured by the application; this snippet is not a standalone Java file. The **JMS** transaction and **PostgreSQL** transaction remain independent. If the process crashes between the two commits, redelivery passes through `consumer_inbox` and avoids creating duplicate business effects.

## 8. Ordering: outbox does not automatically guarantee event order

Suppose an order emits:

~~~text
v1: OrderPlaced
v2: AddressChanged
v3: OrderCancelled
~~~

With two relays polling in parallel:
- Relay A claims `v1` but sends slowly.
- Relay B claims `v2` and publishes first.
- The consumer may see `v2` before `v1`, especially with retries and multiple queues/consumers.

**`ORDER BY created_at` + `SKIP LOCKED` does not guarantee strict per-aggregate ordering.** Common ways to handle this:

1. **Design out-of-order-tolerant consumers:** carry `aggregate_version`, accept only appropriate versions, or reconcile against latest state.
2. **Serialize publishing per aggregate:** do not claim `v2` while `v1` of the same aggregate is not yet processed per business rules; requires an intentional locking/partitioning strategy.
3. **Partition by key:** route all events of an aggregate through the same ordered lane/consumer; retries and failovers must still be handled.
4. **Database log CDC:** can preserve source commit order to some extent, though moving through queues with multiple workers and redeliveries can still alter completion order.

If an older event could overwrite newer state, **consumer-side version checking** is the only reliable final barrier.

## 9. Polling outbox vs CDC: choosing the right relay model

| Criterion | Polling publisher (example in this article) | CDC / transaction log relay |
|---|---|---|
| Detecting committed rows | Periodic query on `outbox_events` | Reads DB WAL/binlog via an appropriate connector |
| Latency | Depends on polling interval, DB load, backlog | Can be low; depends on connector/lag and infrastructure |
| Source load | Queries/indexes/locks; potentially many empty polls | WAL retention, replication slots/log capture, and connector ops |
| Concurrency | `SKIP LOCKED`, claim token, lease | Technology-specific connector partitioning/snapshots/offsets |
| Retry | Custom `PENDING/IN_FLIGHT`/backoff states | Connector/sink checkpoints/offsets and delivery retries |
| Ordering | Must be designed when multiple relays/workers run | Can preserve source log order, though downstream still needs constraints |
| Duplication | May publish duplicates | Still requires idempotency design and sink-guarantee verification |
| Operations | Easy to start once you already have a DB | Adds connector, log-read privileges, lag and retention monitoring |

With PostgreSQL, the **Debezium outbox event router** is a popular CDC relay option; however, it has **its own required table schema/mapping**. The `PENDING/IN_FLIGHT/PUBLISHED` outbox table in this article **cannot be dropped verbatim into a default Debezium setup and treated as equivalent**. When switching to CDC, redesign the table contract, routing config, offsets, and sink accordingly. Never let both a polling relay and a CDC relay read and publish from the same table without clear ownership rules.

CDC does not automatically give end-to-end exactly-once across **DB → connector → broker → consumer business DB**. Even when a connector supports transactions/checkpoints in one pipeline segment, verify the entire scope and still handle duplicates at the consumer.

## 10. JMS contract and ActiveMQ configurations to care about

Outbox solves **atomicity between the business DB and publish intent**. It does not configure messaging for you. You must verify:

- **Routing:** exact JMS queue/topic destination name; for Artemis, matching address/queue and **ANYCAST/MULTICAST**. A send confirmed by the client does not prove the message reached the intended queue if destination/routing is wrong.
- **Persistence:** producer uses `PERSISTENT`, broker has durable queues/store/journal matching requirements. Test broker restarts with real storage.
- **Security:** relay has only `send` permission on required destinations; consumer has only `consume`; separate TLS and credential management. Never store credentials inside outbox payloads.
- **Transaction:** relay marks `PUBLISHED` **only after** the chosen send/commit milestone; transacted JMS sessions require `commit()`.
- **Expiry/TTL:** if TTL is shorter than backlog/recovery duration, a message can expire before the consumer processes it, even though the outbox shows `PUBLISHED`. Align TTL policies with business requirements.
- **Redelivery/DLQ:** after publishing, consumer rollbacks can cause redelivery or DLQ routing; the outbox still stays `PUBLISHED`. Business-failure alerts must not rely solely on outbox status.
- **Client/protocol:** Java examples use `artemis-jakarta-client` with `jakarta.jms`. ActiveMQ Classic 5.x typically uses `activemq-client` with `javax.jms`; the DB/relay outbox pattern stays identical while XML/SDK/client policies must match the chosen product.

**Do not promise "exactly-once message delivery" just because an outbox exists.** What is achievable is **at-least-once publish + idempotent business effect within the designed system scope**, with failure-point handling and reconciliation.

## 11. Retries, poison events, retention, and housekeeping

### 11.1. Backoff and retry limits

Immediate retries against a disconnected broker create storms and spike DB load. Use exponential backoff with jitter; for example:

~~~text
attempt 1 -> 2 s (+ jitter)
attempt 2 -> 4 s (+ jitter)
attempt 3 -> 8 s (+ jitter)
...
max      -> 5 min (+ jitter)
~~~

Jitter prevents relays from retrying in lockstep. Classify errors:

- **Transient:** broker disconnect, timeout, service unavailable; rate-limited retries.
- **Invalid/malformed data:** unserializable schema or invalid destination; alert/quarantine, do not retry forever without fixing the root cause.
- **Uncertain JMS commit status:** **still tolerate duplicates**; never turn a timeout into certainty that the broker did not receive it.
- **Authorization error:** do not automatically broaden relay permissions; fix permissions/config accurately and replay.

If implementing `FAILED` or `QUARANTINED` states, update the **schema/check constraint, retry worker, alerts, and manual replay policy** consistently. The three-state schema in section 3 omits these states to keep the illustrative path concise.

### 11.2. Data retention and safe deletion

The outbox table can grow rapidly; you should:

1. Retain `PUBLISHED` rows long enough for investigation/auditing, or move them to an archive table.
2. Delete/archive rows only past an approved age and policy, ensuring `PENDING`/`IN_FLIGHT` rows needed for recovery are never deleted.
3. Monitor index bloat, vacuum, partitioning, and read/write throughput as volume grows.
4. If archiving for audit, distinguish "published" from "processed by consumer"; the outbox does not replace a business audit log.

Never delete retrying messages/rows just to silence a backlog alert. Have a controlled workflow to fix errors and republish using the original ID.

### 11.3. Recommended operational metrics

| Metric | Explanation | When to alert |
|---|---|---|
| `outbox_pending_count` | Events not yet published by relay | Grows continuously while API still creates events |
| `outbox_oldest_pending_age_seconds` | Age of oldest unpublished event | Exceeds publish SLA |
| `outbox_inflight_expired_count` | Leases expired, requiring reclaim | Many relays dying/hanging or lease too short |
| `outbox_publish_attempts_total` | Total relay publish attempts | Spikes while published count stalls |
| `outbox_publish_unknown_total` | Unknown JMS send/commit outcomes | Rises during broker/network instability |
| `outbox_published_total` | Rows transitioned to PUBLISHED | Not equivalent to shipping completed |
| `outbox_token_mismatch_total` | Relay lost claim ownership before updating DB | Lease expired during slow send, contention/GC pauses |
| `outbox_db_update_failures_total` | Failures updating status after publish | Risk of duplicate publish when lease expires |
| `consumer_deduplicated_total` | Duplicate deliveries safely skipped by consumer | Sudden spikes indicate relay/retry or broker issues |
| `shipping_business_failures_total` / DLQ size | Processing failures after publish | Publishing looks normal while business work stalls |

Tie alerts to **separate publish SLOs and business-processing SLOs**. A backed-up queue points to consumer/broker issues; an aging outbox row points to API DB/relay/JMS publish issues. When both climb together, investigate dependency chains and rate limits.

## 12. Minimal fault-test suite

Run these tests in a lab environment with dedicated queues and databases. Never purge or seed queues containing production data.

| Test | How to execute | What must be verified |
|---|---|---|
| **DB rollback** | Force the outbox INSERT to fail so the Order transaction rolls back | Neither order **nor** outbox row is committed |
| **API dies after DB commit** | Kill API after commit but before any publish | `PENDING` row remains and relay sends it |
| **Relay dies after claim** | Kill right after committing `IN_FLIGHT` update, before JMS send | Lease expires; another relay reclaims |
| **Relay dies after JMS commit** | Kill immediately before `markPublished` | Consumer may receive duplicate; business effect happens once |
| **Lost JMS commit response** | Use test hook/proxy to cut connection during commit | Relay marks uncertain/retries with same `eventId` |
| **Slower than lease** | Inject delay into JMS send exceeding lease | Stale token cannot mark; possible duplicate; consumer deduplicates |
| **DB unavailable after JMS commit** | Disconnect DB during mark step | Lease recovers and retries; no lost event |
| **Consumer crash after DB commit** | Kill before JMS ACK commit | Message may redeliver; inbox stops duplicate side effects |
| **Two competing relays** | Run two instances claiming continuously | Never two active claim tokens in DB for one row simultaneously |
| **Out-of-order aggregate** | Deliberately delay `v1` behind `v2` | Consumer version check stops stale state from overwriting newer state |
| **Poison message** | Send malformed schema payload with clear `eventId` | Quarantine/DLQ/alert triggers; event trace not lost |
| **Broker restart** | Send persistent message, stop and restart broker with same store | Verify persistence/queue recovery and relay reconciliation |

### 12.1. A scenario to reason through carefully

At T1, relay A claims `evt-9`. At T2, A sends JMS and commits successfully. At T3, A crashes before updating `PUBLISHED`. At T4, the lease expires, relay B claims `evt-9` and resends. At T5, the Shipping worker receives both deliveries.

**Valid outcome:** the two JMS messages may carry **two different `JMSMessageID`s** but the **same `eventId=evt-9`**. The consumer inserts only **one** `consumer_inbox` row and one shipment job thanks to the unique constraint in the same DB transaction. A relay eventually marks the outbox `PUBLISHED`. This is **controlled duplicate delivery**, not exactly-once delivery.

### 12.2. Why not mark `PUBLISHED` before sending?

If you update `PUBLISHED` in the DB and then call `send()`, the relay can die in between; the row will never be retried even though the broker does not have the message. Sound design **prioritizes never losing publish intent** and tolerates potential duplicate sends, because duplicates can be identified by `eventId`, whereas an unsent message already marked done is hard to recover.

## 13. Design review checklist

- [ ] Business row and outbox row are written in the **genuinely same DB transaction**.
- [ ] Event ID/aggregate ID/schema version are stable across retries, and HTTP request idempotency is defined.
- [ ] Relay reads only **committed rows**, with claiming that prevents multiple relays from taking the same live row.
- [ ] Claims use leases and tokens; crashes after claim can recover.
- [ ] JMS send/commit and DB mark-published are recognized as **two independent commits**.
- [ ] Rows are never marked published before JMS publish/commit outcomes satisfy policy.
- [ ] Uncertain JMS commit outcomes are handled via retry + idempotency, never assuming non-receipt.
- [ ] Consumer has inbox/dedup and business updates in the **same DB transaction**.
- [ ] Consumer ACKs/commits JMS after business DB commit succeeds.
- [ ] Per-aggregate ordering, TTL, no-route, queue durability, DLQ, and redrive are designed.
- [ ] Retry/backoff/jitter/retention and alerting have an operational owner.
- [ ] Faults tested at every boundary: **before/after DB commit, JMS commit, and mark published**.
- [ ] `outbox publish` SLO is separated from `business completed` SLO.

## 14. Technical conclusion

**Transactional outbox turns "write DB then try to send JMS" into "write DB and send intent in one commit, then publish messages retryably."** Thus, once a business change commits, the relay retains a durable record to recover publishing if the API or broker fails.

The boundary between **JMS commit** and **marking outbox `PUBLISHED`** remains non-atomic: relays can publish duplicates after errors or timeouts. A reliable solution relies on **immutable `eventId`, idempotent consumers, ACK after business commit, leases/fencing, controlled retries, reconciliation, and per-milestone monitoring**. Applying these principles with ActiveMQ Artemis or Classic ensures publish intent is never lost and business effects are not duplicated within the designed scope.
