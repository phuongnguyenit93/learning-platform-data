# Testing Duplicate Messages, Idempotent Consumers, and Outbox

> **Chapter:** Testing  
> **Scope:** Java/JMS with ActiveMQ Classic and Artemis; implementation examples use **Spring Boot 3, Jakarta JMS, and PostgreSQL**. Focuses on proving that messages may be delivered multiple times, consumers still produce exactly one business effect, and a transactional outbox protects data writes alongside event publication. Code snippets must live inside an application with configured schema, transaction manager, and broker for the environment.

A producer sends a command successfully but times out before receiving the response. Unknown whether the broker committed the message, it retries. A consumer updates the database and then the JVM crashes before ACK. The broker redelivers the message once connectivity recovers. An outbox relay reads an outbox row, sends the message to the broker successfully, and crashes before marking the row published. All three scenarios can produce **multiple deliveries for the same logical event**.

Reliable systems do not assume a message arrives only once. They are designed so **delivery may repeat while business effects never repeat**. Two core mechanisms:

- **Idempotent consumer / inbox:** receives the same event multiple times yet commits the business state change at most once per business event ID.
- **Transactional outbox:** writes the business state change and the intent to publish an event in the same database transaction; a relay republishes until the broker confirms receipt.

Both must be tested under **retries, concurrency, crashes, and unknown commit outcomes**. Simply testing a single happy-path send/receive does not prove idempotency.

## 1. Duplicate Delivery Differs from Duplicate Business Effects

JMS and brokers provide delivery, acknowledgment, transactions, redelivery, and persistence. They cannot automatically know whether two messages with identical bodies represent the same business event or two distinct valid commands.

| Concept | Example | Meaning |
|---|---|---|
| **Delivery attempt** | Broker delivers message a 2nd time after rollback | One instance of a consumer receiving a message |
| **JMSMessageID** | Provider-assigned ID for a specific message instance | Provider-level message identity; not a business key |
| **eventId / commandId** | order-created-7f... | Stable identifier of one logical event/command |
| **Business key** | paymentAttemptId, orderId + version | Domain key; may need to distinguish multiple attempts |
| **Idempotent effect** | Same commandId updates state at most once | Final state does not change when the same command is re-applied |

**Never use JMSMessageID as your default idempotency key.** Producer retries can generate a brand-new JMS message with a different provider ID, even though it carries the exact same command. Forwarding across brokers, replaying from a DLQ, or republishing from an outbox should also never depend on the provider preserving JMSMessageID.

The message contract should carry an **immutable eventId/commandId** created at origin. This ID is persisted in the database/outbox, propagated via JMS properties, and used as a unique key on the consumer.

### 1.1. Common Duplicate-Producing Windows

~~~mermaid
flowchart TD
    P["Producer sends"] --> A["Broker commits"]
    A --> T["Producer times out before response"]
    T --> R["Producer retries same commandId"]
    A --> D["Broker dispatches"]
    D --> DB["Consumer commits DB"]
    DB --> C["Crash before JMS ACK"]
    C --> RD["Broker redelivery"]
    O["Outbox relay sends"] --> B["Broker accepts"]
    B --> X["Crash before published_at"]
    X --> O
~~~

Duplicate sources that must be tested independently:

1. **Producer retry:** broker may have received/committed the message while the response was lost on the way back to the producer.
2. **Consumer rollback:** processing error rolls back the JMS transaction; broker redelivers the message.
3. **Crash after DB commit, before JMS ACK:** database saved the effect; broker does not know the receive completed.
4. **Network bridge/reconnect:** forwarding/ACK outcome is unknown or messages are replayed across topology.
5. **Outbox relay crash:** broker received the message, yet the outbox row is not yet marked published.
6. **DLQ replay/manual replay:** operator replays the same business event during recovery.
7. **Concurrency:** two consumers receive two deliveries of the same event nearly simultaneously.

These are normal occurrences in an **at-least-once** model. A correct consumer must tolerate receiving the same eventId repeatedly.

### 1.2. Where Must "Exactly-Once" Be Defined?

The phrase "exactly-once" is often overused. Separate it clearly:

- **Exactly-once delivery:** a message is delivered by the broker strictly once across all crashes/retries. Do not rely on this assumption for end-to-end JMS.
- **Exactly-once database effect:** the same eventId creates a committed business change in the database strictly once, enforced by unique keys and transactions.
- **Exactly-once external side effect:** e.g., charging a credit card once; requires an idempotency key or reconciliation mechanism on the payment provider. A DB inbox cannot roll back an already-succeeded HTTP request.

In this article, the verification target is **one durable business effect per eventId**, even when the message is delivered multiple times.

## 2. Event ID and Immutable Payload Contract

A message should carry a clear envelope:

~~~json
{
  "eventId": "evt-2026-000041",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "occurredAt": "2026-11-17T09:30:00Z",
  "aggregateId": "order-1042",
  "aggregateVersion": 8,
  "payload": {
    "orderId": "order-1042",
    "status": "CONFIRMED"
  }
}
~~~

Design rules:

- **eventId** is generated once for a logical event; retries/replays must preserve the same ID.
- **eventType + schemaVersion** determines how the payload is decoded.
- **aggregateId + aggregateVersion** supports ordering checks or stale-event detection per aggregate.
- **occurredAt** is the business timestamp, not when the broker received or the consumer committed.
- The payload for a given eventId must be immutable. If an eventId reappears with a different payload, that is an **identity conflict**, never silently treated as a normal duplicate.
- One order can have multiple valid commands; never use orderId alone as eventId if each command must be processed independently.

### 2.1. JMS Properties and Body Are Two Distinct Parts

Example producer setting event ID in properties for quick consumer access:

~~~java
jmsTemplate.convertAndSend(
    "orders.events.v1",
    jsonPayload,
    message -> {
        message.setStringProperty("eventId", eventId);
        message.setStringProperty("eventType", "OrderConfirmed");
        message.setIntProperty("schemaVersion", 1);
        return message;
    }
);
~~~

If eventId also appears in the JSON body, verify that **property and body match** at the consumer. Never let one place write eventId A and the other eventId B; otherwise inbox deduplication could key on the wrong ID.

JMS properties have specific data types and constraints; use valid property names and avoid reserved/provider-specific properties unless intentional. With Artemis, broker-specific properties like duplicate-detection ID carry specific semantics; never substitute them for application-layer eventId.

### 2.2. Hashing Payloads to Detect Reused Event IDs

An inbox can store the **SHA-256 of the immutable payload**. When eventId already exists:

- Matching hash: duplicate delivery of identical content; skip the business effect and allow the listener to complete ACK.
- Differing hash: same ID reused for different content; quarantine/DLQ and alert rather than silently dropping.

If JSON payloads are serialized with differing field order or whitespace, raw byte hashes can differ despite logically equivalent content. Pick one of two contracts:

1. **Immutable wire payload:** producer stores exact bytes and every retry resends those exact bytes.
2. **Canonical representation:** normalize JSON/schema before hashing.

Never casually parse and re-stringify with differently configured serializers between producer and consumer.

## 3. Idempotent Consumers via Inbox and Unique Constraints

The most common, easily testable approach is recording processed event IDs in the **same database transaction** as the business mutation. Unique constraints act as the synchronization lock when multiple consumers run concurrently.

### 3.1. PostgreSQL Schema

~~~sql
CREATE TABLE consumer_inbox (
    consumer_name   VARCHAR(120) NOT NULL,
    event_id        VARCHAR(160) NOT NULL,
    payload_sha256  CHAR(64) NOT NULL,
    processed_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE orders (
    order_id        VARCHAR(120) PRIMARY KEY,
    status          VARCHAR(40) NOT NULL,
    version         BIGINT NOT NULL
);
~~~

The primary key is **(consumer_name, event_id)**, not just eventId. This lets two independent logical consumers process the same event when architecture requires two distinct projections/side effects. Each consumer name must remain stable per contract; renaming it arbitrarily makes the inbox treat old events as brand-new.

Do not delete inbox rows right after ACK. Retention must span at least the **maximum window an event can replay**, including broker retention, DLQ retention, backup restores, and outbox replay horizons. Deleting markers early and replaying old events can re-run business effects.

### 3.2. Atomicity Between Inbox and Business Update

Within **one DB transaction**:

1. Attempt to insert key (consumer_name, event_id).
2. If insert succeeds, apply the business update.
3. If the key already exists and the hash matches, skip applying the update again.
4. If the key exists with a different hash, raise an identity conflict.
5. Commit the marker and business update together.

**Never** write and commit the inbox row separately before the business update. If the process crashes between the two commits, subsequent redeliveries see the marker and skip the missing update. Conversely, updating the business state before inserting the inbox in a separate transaction allows crashes to run the update twice.

### 3.3. Java Service with Spring Boot 3 and JdbcTemplate

Examples use **Java 17, Spring Boot 3, Jakarta JMS, and PostgreSQL**. This service handles an event body decoded as a JSON string; the transaction manager named **transactionManager** represents the application's PostgreSQL datasource.

~~~java
package com.example.orders.messaging;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class IdempotentOrderProcessor {
    private static final String CONSUMER = "orders-projection-v1";

    private final JdbcTemplate jdbc;
    private final ObjectMapper objectMapper;

    public IdempotentOrderProcessor(
            JdbcTemplate jdbc,
            ObjectMapper objectMapper) {
        this.jdbc = jdbc;
        this.objectMapper = objectMapper;
    }

    @Transactional(transactionManager = "transactionManager")
    public ProcessResult process(String eventId, String payload) {
        String hash = sha256(payload);

        int inserted = jdbc.update("""
            INSERT INTO consumer_inbox
                (consumer_name, event_id, payload_sha256)
            VALUES (?, ?, ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """,
            CONSUMER, eventId, hash
        );

        if (inserted == 0) {
            String previousHash = jdbc.queryForObject("""
                SELECT payload_sha256
                FROM consumer_inbox
                WHERE consumer_name = ?
                  AND event_id = ?
                """,
                String.class, CONSUMER, eventId
            );

            if (!MessageDigest.isEqual(
                    previousHash.getBytes(StandardCharsets.US_ASCII),
                    hash.getBytes(StandardCharsets.US_ASCII))) {
                throw new EventIdentityConflictException(eventId);
            }

            return ProcessResult.DUPLICATE;
        }

        try {
            OrderConfirmed event =
                objectMapper.readValue(payload, OrderConfirmed.class);

            int changed = jdbc.update("""
                UPDATE orders
                SET status = ?, version = ?
                WHERE order_id = ? AND version = ?
                """,
                "CONFIRMED",
                event.aggregateVersion(),
                event.orderId(),
                event.aggregateVersion() - 1
            );

            if (changed != 1) {
                throw new IllegalStateException(
                    "Order missing or aggregate version mismatch: "
                    + event.orderId());
            }

            return ProcessResult.APPLIED;
        } catch (Exception error) {
            // Runtime exception rolls back both inbox insert
            // and business update in the same transaction.
            throw new IllegalArgumentException(
                "Cannot process event " + eventId, error);
        }
    }

    private static String sha256(String value) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(impossible);
        }
    }

    public enum ProcessResult {
        APPLIED,
        DUPLICATE
    }

    public record OrderConfirmed(
        String orderId,
        long aggregateVersion
    ) {}

    public static final class EventIdentityConflictException
            extends RuntimeException {
        public EventIdentityConflictException(String eventId) {
            super("Same eventId has different payload: " + eventId);
        }
    }
}
~~~

PostgreSQL's unique constraint serializes concurrent transactions. If two transactions insert the same eventId simultaneously, one wins; the other waits until the conflict resolves and receives **inserted = 0** once the first row commits. It then reads the stored hash and compares content.

If the same eventId carries a different payload, the exception rolls back the current transaction. That is a **contract-violating message**, not a benign duplicate; configure error handlers/redelivery/DLQ to isolate it after a finite number of attempts. Never catch the exception and return normally, or the listener might ACK a corrupt message.

**ProcessResult.DUPLICATE** is a successful delivery-handling outcome: the business effect is not re-applied, yet the listener may commit the JMS receive.

### 3.4. Wiring the Listener with a Local JMS Transaction

~~~java
package com.example.orders.messaging;

import org.springframework.jms.annotation.JmsListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class OrderConfirmedListener {
    private final IdempotentOrderProcessor processor;

    public OrderConfirmedListener(IdempotentOrderProcessor processor) {
        this.processor = processor;
    }

    @JmsListener(
        destination = "orders.events.v1",
        containerFactory = "transactedJmsListenerContainerFactory"
    )
    public void onMessage(
            String payload,
            @Header("eventId") String eventId) {
        processor.process(eventId, payload);
        // Do not ACK manually here; listener container commits session.
    }
}
~~~

The listener factory must enable a local transacted session:

~~~java
import jakarta.jms.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;

@Bean
public DefaultJmsListenerContainerFactory
        transactedJmsListenerContainerFactory(
            ConnectionFactory connectionFactory) {

    var factory = new DefaultJmsListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setSessionTransacted(true);
    factory.setConcurrency("2-8");
    return factory;
}
~~~

**The two transactions in this example remain two separate local resources:**

- The **process** method commits the PostgreSQL transaction upon returning successfully through the Spring transaction proxy.
- After the listener callback returns, the container commits the JMS receive session.
- If process throws before the DB commit, the DB rolls back and the listener container rolls back the receive.
- If the DB commits and the JVM dies before JMS commit, the broker redelivers. Because the inbox row is already committed, the next attempt returns DUPLICATE without repeating the business update.

This failure window is intentionally made safe by the inbox. **Never claim DB and JMS commit atomically** just because both are transacted. If the application has multiple transaction managers, specify the exact manager for business services and verify actual commit ordering.

### 3.5. Hash Mismatches and Poison Messages

An eventId reused with a different payload can indicate a producer bug, accidental event ID reuse, corruption, or an untrusted sender. Never blindly skip solely by eventId, as that conceals conflicting data.

Proper handling:

- Log **eventId, consumerName, and payload hashes** without logging sensitive payload data.
- Throw a classifiable error so retry policies handle it finitely.
- After the threshold, move the message to a **DLQ/quarantine** and raise an alert.
- Operators reconcile the producer, schema, and business aggregate before replaying.
- When correcting data, publish a new event with a new ID if it represents a new business event; never silently alter the body under an old eventId.

## 4. Transactional Outbox: Persisting Business State and Publish Intent Together

A common mistake is updating a database and calling JMS inside the same **@Transactional** method:

~~~java
@Transactional
public void confirmOrder(Order order) {
    orderRepository.save(order);
    jmsTemplate.convertAndSend("orders.events.v1", toEvent(order));
}
~~~

If the selected transaction manager is the database manager, the annotation manages only the database. The JMS send remains a separate resource. Three things can happen:

- DB commits but send fails: business state changed without publishing the event.
- Broker receives event but DB rolls back: consumers observe an event for an unsaved change.
- Broker receives event and producer loses connection before the response: caller retries and emits the event again.

**Transactional outbox** persists the event to publish in the same DB transaction as the business mutation. An independent relay reads the outbox and publishes after commit:

~~~text
DB transaction:
    UPDATE business aggregate
    INSERT outbox_event
    COMMIT

Relay:
    CLAIM pending rows
    SEND persistent JMS message
    MARK published_at
~~~

The outbox guarantees **publish intent is never separated from the business commit**. It can still publish duplicates if the relay crashes after the broker accepts the message but before marking published. Thus, it must be paired with the consumer inbox/idempotency in Section 3.

### 4.1. PostgreSQL Schema

~~~sql
CREATE TABLE outbox_event (
    event_id          UUID PRIMARY KEY,
    aggregate_id      VARCHAR(160) NOT NULL,
    aggregate_version BIGINT,
    event_type        VARCHAR(160) NOT NULL,
    destination       VARCHAR(240) NOT NULL,
    payload           TEXT NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at      TIMESTAMPTZ,
    attempts          INTEGER NOT NULL DEFAULT 0,
    next_attempt_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_owner       VARCHAR(160),
    lease_token       UUID,
    lease_until       TIMESTAMPTZ,
    failed_at         TIMESTAMPTZ,
    last_error        TEXT,
    CHECK ((lease_owner IS NULL) = (lease_token IS NULL)),
    CHECK ((lease_owner IS NULL) = (lease_until IS NULL)),
    CHECK (published_at IS NULL OR failed_at IS NULL)
);

CREATE INDEX outbox_pending_idx
    ON outbox_event (next_attempt_at, created_at, event_id)
    WHERE published_at IS NULL AND failed_at IS NULL;
~~~

- **event_id:** immutable ID propagated to JMS.
- **aggregate_id / aggregate_version:** supports tracing and per-aggregate ordering.
- **event_type / destination / payload:** routing and content finalized at business transaction commit.
- **published_at:** relay completed the send per JMS client contract; does **not** prove the consumer processed it.
- **attempts / next_attempt_at:** retry/backoff scheduling.
- **lease_owner / lease_token / lease_until:** temporary claim held by a relay worker.
- **failed_at:** terminal state removing permanently failing rows from automatic claims; requires a runbook to fix root cause and run controlled replay.
- **last_error:** sanitized error details; never store credentials or sensitive payloads.

The partial index avoids scanning historical published rows. Production needs controlled archival/cleanup; never delete pending rows.

Destinations should be mapped from **event_type** via an application-configured allowlist; never take arbitrary queue names from external requests and write them directly into the outbox for the relay to send. If the application connects to multiple brokers, inject the right `ConnectionFactory` into the relay's `JmsTemplate` using **@Qualifier**.

### 4.2. Business Update and Outbox Insert in the Same Transaction

Example using an eventId derived from an accepted command/idempotency key:

~~~java
package com.example.orders.application;

import java.util.UUID;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderConfirmationService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper objectMapper;

    public OrderConfirmationService(
            JdbcTemplate jdbc,
            ObjectMapper objectMapper) {
        this.jdbc = jdbc;
        this.objectMapper = objectMapper;
    }

    @Transactional(transactionManager = "transactionManager")
    public void confirm(
            String orderId,
            long expectedVersion,
            UUID eventId) {

        long newVersion = expectedVersion + 1;

        int changed = jdbc.update("""
            UPDATE orders
            SET status = 'CONFIRMED', version = ?
            WHERE order_id = ? AND version = ?
            """,
            newVersion, orderId, expectedVersion
        );

        if (changed != 1) {
            throw new IllegalStateException(
                "Order missing or version conflict: " + orderId);
        }

        var event = new OrderConfirmed(
            eventId.toString(), orderId, newVersion);

        final String payload;
        try {
            payload = objectMapper.writeValueAsString(event);
        } catch (JsonProcessingException error) {
            throw new IllegalArgumentException(
                "Cannot serialize OrderConfirmed", error);
        }

        jdbc.update("""
            INSERT INTO outbox_event (
                event_id, aggregate_id, aggregate_version,
                event_type, destination, payload
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            eventId, orderId, newVersion,
            "OrderConfirmed", "orders.events.v1", payload
        );
    }

    public record OrderConfirmed(
        String eventId,
        String orderId,
        long aggregateVersion
    ) {}
}
~~~

**Never generate a fresh eventId on each API retry.** The ID must be created/stored with the command logic. If a client request times out and retries, the application must recognize the duplicate request or aggregate transition; otherwise, two requests can create two technically valid outbox rows for the exact same business intent.

If the business UPDATE succeeds yet the outbox INSERT fails, the exception rolls back **the entire transaction**. If both commit, the relay can publish after the request returns.

### 4.3. Testing Atomicity

| Scenario | Business row | Outbox row | Expected outcome |
|---|---|---|---|
| Both update and insert succeed | Committed | Committed | Relay can publish |
| Outbox insert fails on constraint | Rolled back | Absent | No business commit lacking an event |
| Business update fails | Rolled back | Uncommitted | No event emitted |
| Transaction rolls back after both statements | Rolled back | Rolled back | No row for relay |

Use a real database in integration tests (e.g., PostgreSQL Testcontainers), intentionally trigger a constraint violation or throw an exception, and re-query in a new transaction. **Mocking JmsTemplate cannot verify DB/outbox atomicity**, because that property resides entirely inside the database transaction.

## 5. Multi-Worker Relay: Short Claim, Out-of-Transaction Send, Fenced Mark

Never let multiple relay workers read the same pending row and publish concurrently. PostgreSQL supports **FOR UPDATE SKIP LOCKED** so workers claim distinct rows without waiting on rows locked by peers.

Never hold row locks during network sends: a slow broker can drag out database transactions and retain locks unnecessarily. Split into three phases:

1. Claim a batch in a short transaction, attach a lease/token, and commit.
2. Send messages to the broker outside the claim transaction.
3. On send success, mark published using the exact lease token; on error, schedule retry and release the lease.

### 5.1. Claiming a Batch in SQL

In the SQL statements below, colon names like **:worker_id** illustrate NamedParameterJdbcTemplate placeholders; the Java example in Section 6 uses JdbcTemplate's **?** placeholders.

~~~sql
WITH candidates AS (
    SELECT event_id
    FROM outbox_event
    WHERE published_at IS NULL
      AND failed_at IS NULL
      AND next_attempt_at <= clock_timestamp()
      AND (lease_until IS NULL OR lease_until < clock_timestamp())
    ORDER BY created_at, event_id
    LIMIT 100
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_event AS o
SET lease_owner = :worker_id,
    lease_token = :lease_token,
    lease_until = clock_timestamp() + interval '30 seconds',
    attempts = o.attempts + 1
FROM candidates AS c
WHERE o.event_id = c.event_id
RETURNING
    o.event_id, o.destination, o.event_type,
    o.payload, o.lease_token;
~~~

This runs inside **one DB transaction**. Row locks guard candidate selection; the UPDATE grants the lease. Once committed, other workers cannot claim those rows until the lease expires or is released.

**lease_token** is a fresh UUID per batch. When marking published/retry, the worker includes the token in the WHERE clause. If an old worker stalls past lease expiry and a new worker reclaims the row, the stale token cannot overwrite the new claim's state.

### 5.2. Lease Expiry Recovers Crashed Workers

With a 30-second lease:

- Worker finishes send: marks published and clears the lease.
- Worker encounters send error: sets `next_attempt_at` and clears the lease to retry after backoff.
- Worker crashes: cannot release lease; after 30 seconds another worker can claim the row.
- Stalled old worker wakes up late: stale token can no longer update the row.

Leases must exceed normal batch processing time. If publishing can run longer, reduce batch size, extend leases via heartbeat, or increase lease duration. **Fencing tokens prevent stale status updates, but cannot stop a stalled worker from sending after its lease expires.** Consumers must still be idempotent.

### 5.3. Marking Published and Scheduling Retries

After the broker send returns success:

~~~sql
UPDATE outbox_event
SET published_at = clock_timestamp(),
    lease_owner = NULL,
    lease_token = NULL,
    lease_until = NULL,
    last_error = NULL
WHERE event_id = :event_id
  AND lease_token = :lease_token
  AND published_at IS NULL
  AND failed_at IS NULL;
~~~

Check the updated row count:

- **1 row:** worker still owns the lease and marked successfully.
- **0 rows:** lease changed/expired or row was already handled; old worker must not overwrite. The earlier send may have succeeded, so duplicates remain possible.

On send failure:

~~~sql
UPDATE outbox_event
SET next_attempt_at = clock_timestamp() + interval '30 seconds',
    lease_owner = NULL,
    lease_token = NULL,
    lease_until = NULL,
    last_error = :sanitized_error
WHERE event_id = :event_id
  AND lease_token = :lease_token
  AND published_at IS NULL
  AND failed_at IS NULL;
~~~

30 seconds is illustrative. Production should use **exponential backoff with jitter and a cap**, distinguishing transient errors (broker unavailable, timeout) from permanent errors (bad destination, invalid payload/schema). Permanent errors need FAILED/quarantine and alerting rather than infinite retries.

When a permanent error is identified, the relay or operator can mark the row terminal using the held lease token:

~~~sql
UPDATE outbox_event
SET failed_at = clock_timestamp(),
    lease_owner = NULL,
    lease_token = NULL,
    lease_until = NULL,
    last_error = :sanitized_error
WHERE event_id = :event_id
  AND lease_token = :lease_token
  AND published_at IS NULL
  AND failed_at IS NULL;
~~~

FAILED rows are never auto-claimed by the poller again. After fixing config/schema, operators must execute an audited replay preserving the original eventId if it remains the same logical event.

### 5.4. Multiple Relay Workers Do Not Guarantee Global FIFO

`ORDER BY created_at` in the claim query **does not guarantee global publish order** when multiple workers run concurrently. Worker 1 claims event A, Worker 2 claims event B and sends faster; consumers may receive B before A.

If the domain requires per-aggregate ordering:

- Record **aggregate_version/sequence** in the same transaction as the aggregate.
- Claim only the lowest unpublished event per aggregate; later versions wait for earlier ones.
- Or partition relays by aggregate key so the same aggregate stays on one lane.
- Consumers inspect versions and handle early/late arrivals per contract.

Do not lock the entire outbox for global FIFO unless explicitly required; it severely limits throughput.

## 6. Java Relay with JmsTemplate

Continuing with **Spring Boot 3/Jakarta JMS**. The relay claims rows in a separate service transaction, sends persistent messages, and marks published only after the send returns.

### 6.1. Configuring Persistent JmsTemplate

~~~java
package com.example.orders.outbox;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.core.JmsTemplate;

@Configuration
public class OutboxJmsConfiguration {

    @Bean
    public JmsTemplate outboxJmsTemplate(
            ConnectionFactory connectionFactory) {
        JmsTemplate template = new JmsTemplate(connectionFactory);
        template.setExplicitQosEnabled(true);
        template.setDeliveryMode(DeliveryMode.PERSISTENT);
        return template;
    }
}
~~~

In Spring, custom `JmsTemplate` QoS properties apply only when **explicitQosEnabled=true**. Persistent delivery instructs the broker to store messages per the destination's persistence policy. It does not replace checking broker stores, send confirmations, TLS/auth, or consumer idempotency.

Relays should use synchronous send mode or provider-supported producer confirmations. Never enable async-send/window mode and treat an early API return as proof the broker persisted the message; check the exact semantics of your running Classic/Artemis client and version.

### 6.2. Record Representing a Claimed Outbox Row

~~~java
package com.example.orders.outbox;

import java.util.UUID;

public record ClaimedOutboxEvent(
    UUID eventId,
    String destination,
    String eventType,
    String payload,
    UUID leaseToken
) {}
~~~

### 6.3. Claim Service with a Short Transaction

~~~java
package com.example.orders.outbox;

import java.util.List;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OutboxClaimService {
    private final JdbcTemplate jdbc;

    public OutboxClaimService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(transactionManager = "transactionManager")
    public List<ClaimedOutboxEvent> claimBatch(
            String workerId,
            UUID leaseToken,
            int batchSize) {

        return jdbc.query("""
            WITH candidates AS (
                SELECT event_id
                FROM outbox_event
                WHERE published_at IS NULL
                  AND failed_at IS NULL
                  AND next_attempt_at <= clock_timestamp()
                  AND (
                      lease_until IS NULL
                      OR lease_until < clock_timestamp()
                  )
                ORDER BY created_at, event_id
                LIMIT ?
                FOR UPDATE SKIP LOCKED
            )
            UPDATE outbox_event AS o
            SET lease_owner = ?,
                lease_token = ?,
                lease_until = clock_timestamp()
                    + interval '30 seconds',
                attempts = o.attempts + 1
            FROM candidates AS c
            WHERE o.event_id = c.event_id
            RETURNING
                o.event_id,
                o.destination,
                o.event_type,
                o.payload,
                o.lease_token
            """,
            (rs, rowNum) -> new ClaimedOutboxEvent(
                rs.getObject("event_id", UUID.class),
                rs.getString("destination"),
                rs.getString("event_type"),
                rs.getString("payload"),
                rs.getObject("lease_token", UUID.class)
            ),
            batchSize, workerId, leaseToken
        );
    }
}
~~~

The claim transaction commits when the method returns through the Spring proxy. **OutboxRelay** calls this service from a separate bean so the transaction ends before any network send. If claim and send sat inside the same `@Transactional` method, DB locks could be held while the broker is slow.

### 6.4. Relay Publish and Mark

~~~java
package com.example.orders.outbox;

import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Component;

@Component
public class OutboxRelay {
    private final OutboxClaimService claimService;
    private final JmsTemplate outboxJmsTemplate;
    private final JdbcTemplate jdbc;

    public OutboxRelay(
            OutboxClaimService claimService,
            JmsTemplate outboxJmsTemplate,
            JdbcTemplate jdbc) {
        this.claimService = claimService;
        this.outboxJmsTemplate = outboxJmsTemplate;
        this.jdbc = jdbc;
    }

    public int publishBatch(String workerId, int batchSize) {
        UUID token = UUID.randomUUID();
        var events = claimService.claimBatch(
            workerId, token, batchSize);

        int markedPublished = 0;

        for (ClaimedOutboxEvent event : events) {
            try {
                outboxJmsTemplate.convertAndSend(
                    event.destination(),
                    event.payload(),
                    message -> {
                        message.setStringProperty(
                            "eventId", event.eventId().toString());
                        message.setStringProperty(
                            "eventType", event.eventType());
                        return message;
                    }
                );

                int updated = jdbc.update("""
                    UPDATE outbox_event
                    SET published_at = clock_timestamp(),
                        lease_owner = NULL,
                        lease_token = NULL,
                        lease_until = NULL,
                        last_error = NULL
                    WHERE event_id = ?
                      AND lease_token = ?
                      AND published_at IS NULL
                      AND failed_at IS NULL
                    """,
                    event.eventId(), event.leaseToken()
                );

                if (updated == 1) {
                    markedPublished++;
                } else {
                    // Lease changed or row already handled by another worker.
                    // Prior send may have succeeded; consumer must dedupe.
                }
            } catch (Exception failure) {
                String safeError =
                    failure.getClass().getSimpleName();

                jdbc.update("""
                    UPDATE outbox_event
                    SET next_attempt_at =
                            clock_timestamp() + interval '30 seconds',
                        lease_owner = NULL,
                        lease_token = NULL,
                        lease_until = NULL,
                        last_error = ?
                    WHERE event_id = ?
                      AND lease_token = ?
                      AND published_at IS NULL
                      AND failed_at IS NULL
                    """,
                    safeError, event.eventId(), event.leaseToken()
                );
            }
        }

        return markedPublished;
    }
}
~~~

This code demonstrates the mechanism; production must add **logging, metrics, scheduling, exponential backoff, lease renewal, DB error handling, and permanent/transient error classification**. The catch block here schedules a retry for every exception to keep the flow concise; permanent errors must branch to FAILED/quarantine via the lease-tokened update in Section 5.3 instead of retrying forever. If the broker send succeeds while updating `published_at` fails or the process crashes, the row stays pending/lease-expired and the relay resends the **same eventId**. That is the correct behavior of an at-least-once outbox.

**Never** catch an exception and mark published to suppress retries. If send times out with an unknown outcome, keep the row retryable and rely on consumer inbox/idempotency.

### 6.5. published_at Is Not a Consumer Receipt

**published_at** only records that the relay completed the send operation per the JMS client/provider contract. It does not prove the consumer received it, committed its database, succeeded on an external API, or avoided DLQ/expiry. To track how far consumer processing got, use **consumer-side outcomes/inbox/business metrics** or a separate confirmation event.

## 7. Testing Idempotency: Assert DB Outcomes, Not Just ACK Counts

An idempotent consumer test must prove **the business effect commits only once**, even when the processor is invoked repeatedly or concurrently. Checking callback execution counts is insufficient: callbacks can run twice while the inbox still protects a single update; that is the desired behavior.

### 7.1. Testing the Same Event Invoked Twice

~~~java
package com.example.orders.messaging;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class IdempotentOrderProcessorIT {
    @Autowired
    IdempotentOrderProcessor processor;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void repeatedEventChangesBusinessStateOnlyOnce() {
        String eventId = "evt-idempotency-" + java.util.UUID.randomUUID();
        String payload = """
            {
              "orderId": "order-test-1001",
              "aggregateVersion": 4
            }
            """;

        jdbc.update("""
            INSERT INTO orders(order_id, status, version)
            VALUES (?, 'PENDING', 3)
            ON CONFLICT (order_id) DO UPDATE
              SET status = 'PENDING', version = 3
            """,
            "order-test-1001"
        );

        var first = processor.process(eventId, payload);
        var second = processor.process(eventId, payload);

        assertThat(first)
            .isEqualTo(IdempotentOrderProcessor.ProcessResult.APPLIED);
        assertThat(second)
            .isEqualTo(IdempotentOrderProcessor.ProcessResult.DUPLICATE);

        Integer inboxRows = jdbc.queryForObject("""
            SELECT COUNT(*)
            FROM consumer_inbox
            WHERE consumer_name = ?
              AND event_id = ?
            """,
            Integer.class, "orders-projection-v1", eventId
        );

        Long version = jdbc.queryForObject("""
            SELECT version FROM orders WHERE order_id = ?
            """,
            Long.class, "order-test-1001"
        );

        assertThat(inboxRows).isEqualTo(1);
        assertThat(version).isEqualTo(4L);
    }
}
~~~

This test needs a real PostgreSQL schema and fixture. Do not annotate the test method with **@Transactional** when verifying that each processor call commits independently; a test-level transaction can mask the commit boundaries used by production listeners.

### 7.2. Testing Concurrent Arrivals of the Same Event

A unique constraint must protect even when multiple consumer threads process the same eventId concurrently:

~~~java
@Test
void concurrentDeliveriesApplyOneBusinessEffect() throws Exception {
    int workers = 8;
    var pool = java.util.concurrent.Executors
        .newFixedThreadPool(workers);
    var ready = new java.util.concurrent.CountDownLatch(workers);
    var start = new java.util.concurrent.CountDownLatch(1);
    var futures = new java.util.ArrayList<
        java.util.concurrent.Future<?>>();

    String eventId = "evt-concurrent-" + java.util.UUID.randomUUID();
    String payload = """
        {"orderId":"order-test-2001","aggregateVersion":9}
        """;

    jdbc.update("""
        INSERT INTO orders(order_id, status, version)
        VALUES (?, 'PENDING', 8)
        ON CONFLICT (order_id) DO UPDATE
          SET status = 'PENDING', version = 8
        """,
        "order-test-2001"
    );

    try {
        for (int i = 0; i < workers; i++) {
            futures.add(pool.submit(() -> {
                ready.countDown();
                start.await();
                processor.process(eventId, payload);
                return null;
            }));
        }

        if (!ready.await(10, java.util.concurrent.TimeUnit.SECONDS)) {
            throw new IllegalStateException("Workers did not become ready");
        }
        start.countDown();

        for (var future : futures) {
            future.get();
        }
    } finally {
        pool.shutdownNow();
    }

    Integer rows = jdbc.queryForObject("""
        SELECT COUNT(*) FROM consumer_inbox
        WHERE consumer_name = ? AND event_id = ?
        """,
        Integer.class, "orders-projection-v1", eventId
    );

    assertThat(rows).isEqualTo(1);

    Long version = jdbc.queryForObject("""
        SELECT version FROM orders WHERE order_id = ?
        """,
        Long.class, "order-test-2001"
    );
    assertThat(version).isEqualTo(9L);
}
~~~

`order-test-2001` must be seeded before running the test. Every worker must invoke the processor through its **Spring proxy** so each call gets its own transaction. If the test runs inside an outer transaction or invokes an internal method bypassing the proxy, it no longer tests real production transaction boundaries.

### 7.3. Testing Same ID with a Different Payload

~~~java
@Test
void sameEventIdWithDifferentPayloadIsRejected() {
    String eventId = "evt-conflict-" + java.util.UUID.randomUUID();

    jdbc.update("""
        INSERT INTO orders(order_id, status, version)
        VALUES (?, 'PENDING', 0)
        ON CONFLICT (order_id) DO UPDATE
          SET status = 'PENDING', version = 0
        """,
        "order-a"
    );

    processor.process(
        eventId,
        "{\"orderId\":\"order-a\",\"aggregateVersion\":1}"
    );

    org.assertj.core.api.Assertions.assertThatThrownBy(() ->
        processor.process(
            eventId,
            "{\"orderId\":\"order-b\",\"aggregateVersion\":1}"
        )
    ).isInstanceOf(
        IdempotentOrderProcessor.EventIdentityConflictException.class
    );
}
~~~

Expected result: the inbox preserves the original hash, business state is untouched by the second payload, and the exception is classified for quarantine/DLQ per policy. Never assert that a conflicting message is normally ACKed.

### 7.4. Testing Crash After DB Commit, Before JMS ACK

This is the most critical listener test:

1. Send a message with a fixed eventId.
2. Listener calls processor; PostgreSQL commits the inbox + business update.
3. A **test-only failure hook** throws an exception after the processor returns but before the listener method exits.
4. Listener container rolls back the JMS session; broker redelivers the message.
5. On the second attempt, processor returns DUPLICATE; listener exits cleanly and the container commits the receive.
6. Assert the business update applied only one effect, while at least two delivery attempts were observed.

The failure hook must be test-only and triggered once. Never add a production code path that can arbitrarily crash the listener. Run the test separately on the exact Artemis and Classic broker/client versions deployed; do not assume redelivery headers/metrics behave identically across providers.

## 8. Testing Outbox and Relay Under Failures

### 8.1. Atomicity: No Business Commit Without Outbox

The test must inject a failure after the business UPDATE but before the outbox INSERT completes—for example, intentionally violating a destination/event constraint. After the service throws, query in a fresh transaction:

- The business aggregate remains in its prior state.
- No outbox row exists for that eventId.
- No relay can publish the event.

Repeat with a successful transaction commit: both business state and outbox row must exist. This is a **database transaction** test and requires no running broker.

### 8.2. Relay Crash After Broker Send, Before published_at

This is the outbox duplicate window:

~~~mermaid
sequenceDiagram
    participant R as Outbox relay
    participant DB as PostgreSQL
    participant B as JMS broker
    participant C as Idempotent consumer
    R->>DB: Claim event evt-5001
    R->>B: Send persistent evt-5001
    B-->>R: Send accepted
    Note over R,DB: Process crash before UPDATE published_at
    Note over DB: Lease expires, row remains pending
    R->>DB: Another worker claims evt-5001
    R->>B: Resends same eventId
    B->>C: May deliver one or more times
    C->>DB: Inbox commits business effect once
~~~

The test should place a failpoint **after send returns but before updating published_at**:

1. Publish a fixed eventId; confirm the test broker receives the message.
2. Halt the relay at the failpoint so the row stays unmarked.
3. Wait for the lease to expire or release it via the test harness.
4. Run the relay again; it resends the same eventId.
5. Let the idempotent consumer process both deliveries.
6. Assert **one business effect**, outbox eventually marked published, and duplicate counter incremented.

Do not delete the first message from the broker to make the test look "clean"; the goal is proving the system tolerates both sends.

### 8.3. Testing Multiple Relay Workers

Run at least two workers concurrently against the same outbox table:

- Each worker claims batches with **SKIP LOCKED**.
- The same eventId never appears in two batches with active leases.
- If a worker dies, its lease expires and the row can be reclaimed.
- An old worker using an expired token cannot update a row reclaimed by a new worker.
- If the old worker still manages to send after lease expiry, the consumer deduplicates it.

Count **distinct published eventIds** and **send attempts** separately. Asserting that send attempts equal outbox row count will fail when simulating retries.

### 8.4. Broker-Specific and Real-Environment Tests

An integration suite should have two layers:

| Layer | Verifies | Does not replace |
|---|---|---|
| PostgreSQL + processor tests | Unique keys, transactions, rollbacks, concurrency, payload hashes | JMS delivery/redelivery |
| JMS + broker integration | Persistent send, transacted receive, redelivery, DLQ, restarts | Business DB/outbox atomicity |
| Full-flow tests | Outbox -> broker -> consumer inbox -> business outcome | Long-running load, soak, and failure tests |
| Production-safe synthetic | Real path with sandboxed test identities/side effects | Testing every schema, tenant, and payload |

Run integration tests on **ActiveMQ Classic and Artemis separately**, using their corresponding clients/APIs. Boot 3 uses **jakarta.jms**; Classic clients must be Jakarta-compatible when tested with Spring JMS 6. Boot 2/javax environments need separate profiles/dependencies. Never mix both namespaces on one test classpath.

## 9. Frequently Missed Test Cases

| Case | Why test it | Expected result |
|---|---|---|
| **Producer timeout after send** | Broker may have committed | Retry preserves eventId; consumer avoids duplicate effect |
| **Consumer rollback before DB commit** | No inbox/business row committed | Redelivery can reprocess cleanly |
| **Crash after DB commit before JMS ACK** | Inbox exists, broker redelivers | Next attempt returns DUPLICATE, JMS commits |
| **Two consumers process same ID concurrently** | Insert/update race | Unique key lets only one transaction apply |
| **Same ID, different payload** | Event identity violated | Conflict/quarantine, never silently dropped |
| **Outbox transaction rollback** | DB must not emit events for uncommitted state | No business row, no outbox row |
| **Relay crash after send** | Broker received yet outbox unmarked | Retry same eventId, consumer dedupes |
| **Lease expires while old worker runs** | Two workers can send | Token blocks stale update; consumer tolerates duplicate |
| **Broker restart after persistent send** | Verify real persistence | Message survives per broker/destination policy |
| **DLQ replay** | Operator may replay old events | Inbox retention still active |
| **Inbox cleanup followed by late replay** | Marker was deleted | Tests must prove retention policy prevents duplicate effects |
| **Out-of-order aggregate versions** | Parallel relays can reorder | Consumer detects stale/missing version per contract |
| **External API unknown timeout** | API may have executed side effect | Retry with same idempotency key or reconcile |

## 10. Artemis Duplicate Detection and Classic Audit Do Not Replace an Inbox

Artemis supports broker-side **duplicate detection** via duplicate ID properties per API/provider and address configuration. It can reduce duplicate messages during producer/bridge retries within the broker's cache window and semantics. ActiveMQ Classic also offers audit/duplicate-suppression mechanisms on certain paths.

However, broker-level duplicate detection has limits:

- Depends on provider, version, cache/window size, and message path.
- Cannot equate a payment API call with a committed DB event.
- Does not replace business unique keys at the consumer.
- May not cover replays after retention/cache eviction, restores, or alternate send paths.
- Does not turn DB and JMS into a single atomic transaction.

**Use broker deduplication as an optimization layer**, while inbox/business idempotency protects actual effects. Never let business logic depend exclusively on Artemis internal properties if messages might traverse Classic or another protocol.

## 11. Retention, Replay, and Operating Inbox/Outbox

### 11.1. Inbox Retention Must Exceed the Replay Horizon

Inbox markers must survive at least as long as an event could possibly return from:

- Queue retention/persistent backlogs.
- Redelivery and DLQ retention.
- Broker backups/restores.
- Outbox retries or manual replays.
- Consumer offsets/replay windows from another connector.
- Disaster recovery procedures restoring older messages.

If DLQs retain for 90 days while the inbox retains only 7 days, replaying a 60-day-old message can repeat business effects. Size retention for the **longest replay scenario**—potentially the lifetime of the business data if side effects cannot repeat.

### 11.2. Outbox Retention and Cleanup

Only archive/delete rows whose **published_at** is safely in the past, while retaining enough audit/replay data. Never delete pending, leased, or operator-unresolved FAILED rows.

Common strategies:

- Partition by `created_at` and archive old partitions after retention.
- Delete in small batches to avoid large transactions/locks.
- Keep event metadata/hashes and business correlations in an audit store if payloads must be purged for data policies.
- Maintain runbooks for FAILED rows, expired leases, and retries exceeding expected limits.

### 11.3. Replays Must Never Invent Arbitrary New Event IDs

When an operator replays an old event for recovery, keep the **original eventId/commandId** if it is still the same business event. Consumers that already processed it will deduplicate; if a new action must run again, create a **new command with a new ID**, linked to the original via causation/correlation ID with a documented business reason.

Never alter a payload under a previously published eventId. If correction is needed, emit a new event such as **OrderCorrection** or **PaymentReversal** per domain contract.

### 11.4. Inbox/Outbox Metrics

Useful custom metrics:

| Metric | Type | Question |
|---|---|---|
| **outbox_pending_count** | Gauge | How many events remain unpublished? |
| **outbox_oldest_pending_age_seconds** | Gauge | How old is the oldest pending event? |
| **outbox_publish_attempts_total** | Counter | How many attempts did the relay make? |
| **outbox_lease_expired_total** | Counter | How often did workers/leases expire? |
| **outbox_publish_failed_total** | Counter by error class | What broker/destination/serialization errors occur? |
| **consumer_duplicate_suppressed_total** | Counter by consumer | How many deliveries did the inbox catch as duplicates? |
| **consumer_event_identity_conflict_total** | Counter | Was an eventId reused with a different payload? |
| **consumer_business_commit_total** | Counter by outcome | How many business effects committed? |
| **consumer_dlq_total** | Counter | How many messages were quarantined? |

Never attach **eventId**, **orderId**, or **customerId** as Prometheus labels—cardinality explodes and data leaks. IDs belong in logs/traces; metric labels should be stable consumer names, controlled event types, outcomes, and error classes.

## 12. Implementation Mistakes and Fixes

| Symptom | Cause | Fix |
|---|---|---|
| Consumer processes twice after retry | Missing inbox or unstable key | Use immutable eventId and unique constraint |
| Inbox has row yet business update missing | Inbox committed separately from business transaction | Put both in the same DB transaction |
| Consumer ignores message with different payload | Checked only eventId without comparing payload hash | Detect identity conflict and quarantine |
| Message ACKed despite processing failure | Callback swallowed exception and returned normally | Let appropriate exception propagate to roll back or persist durable recovery |
| Outbox row exists but never publishes | Relay failing, stuck lease, or wrong destination | Monitor age/lease/attempts, retries, and FAILED handling |
| Outbox publishes duplicates | Crash after broker send before `published_at` | Keep eventId; rely on consumer inbox |
| Two relays publish the same row | Claim lacked lock/lease or token | SKIP LOCKED, lease expiry, and fencing token |
| Outbox holds DB transactions open long | JMS send inside claim transaction | Commit claim first; network send outside transaction |
| Per-aggregate events arrive out of order | Multiple relay workers | Sequence/version and partitioning/ordering policy |
| Cleanup deletes markers too early | Inbox retention shorter than replay window | Align retention with DLQ/backup/replay |
| Artemis duplicate ID treated as sufficient | Confused broker dedupe with business effect | Keep consumer inbox/idempotency |
| External API called twice | DB transaction does not cover HTTP/payment APIs | Downstream idempotency keys and reconciliation |

## 13. Comprehensive Labs

### Lab A — Repeated Delivery, One Business Effect

1. Create a test order and fixed eventId.
2. Send the same message twice to the test queue.
3. Let the transacted listener process both.
4. Query the inbox and business tables.
5. Verify two delivery attempts, one inbox key, and one business state transition.

**Pass:** distinguishes delivery count from business effect count.

### Lab B — Concurrent Duplicates

1. Send multiple copies with the same eventId to the queue.
2. Configure listener concurrency of at least 4.
3. Measure callbacks, suppressed duplicates, and business commits.
4. Repeat multiple times against a real PostgreSQL database.
5. Verify unique violations never fail valid transactions; duplicate paths resolve cleanly via ON CONFLICT.

**Pass:** exactly one transaction applies the business effect; the rest finish as valid duplicates.

### Lab C — Crash After DB Commit, Before JMS ACK

1. Use a test-only failpoint throwing an exception after processor commit.
2. Observe broker redelivery.
3. Verify the inbox row still exists.
4. Allow the next redelivery to succeed.
5. Count business updates and delivery attempts.

**Pass:** one business effect despite message redelivery.

### Lab D — Payload Mismatch

1. Send eventId X with payload A.
2. Send eventId X with payload B.
3. Verify the second delivery does not overwrite business state.
4. Check error classification, retry limit, and DLQ/quarantine.
5. Replay after fixing under a new event ID or explicit correction workflow.

**Pass:** benign duplicates and identity conflicts are never conflated.

### Lab E — Outbox Atomicity

1. Call OrderConfirmationService with a new eventId.
2. Verify business state and outbox row appear together.
3. Repeat with an intentional fault at the outbox insert step.
4. Verify the business update rolls back with the outbox insert.
5. Verify the relay claims only committed rows.

**Pass:** no committed business state without publish intent.

### Lab F — Relay Crash and Lease Recovery

1. Claim an outbox row and publish a persistent JMS message.
2. Halt the relay after send but before marking published.
3. Wait for lease expiry.
4. Let another worker claim and resend the same eventId.
5. Verify the consumer inbox ignores the duplicate and the outbox eventually marks published.

**Pass:** zero lost events; duplicate send attempts tolerated.

### Lab G — Two Relay Workers and Ordering

1. Run two relay workers with a small batch size.
2. Generate multiple events for one aggregate with ascending versions.
3. Observe send/receive order.
4. Enable partitioning/head-of-line handling if required by the domain.
5. Verify consumers detect version gaps or stale events.

**Pass:** demonstrates SKIP LOCKED protects claims without guaranteeing business FIFO.

### Lab H — Replay After DLQ/Backup Restore

1. Process an event successfully and retain its inbox marker.
2. Replay the same eventId from DLQ or backup fixture.
3. Verify the business effect does not repeat.
4. Simulate an expired retention marker in a sandbox and demonstrate the risk.
5. Choose retention long enough before permitting production replays.

**Pass:** inbox retention is sized by replay horizon, not raw table size.

## 14. Pre-Release Checklist

- [ ] Events carry a **stable eventId/commandId**; JMSMessageID is never used as a business key.
- [ ] Retries/replays preserve the same eventId; eventIds are never reused for differing payloads.
- [ ] Inbox has a unique key by consumer and eventId.
- [ ] Inbox marker and business DB effect commit in the **same database transaction**.
- [ ] Identical-payload duplicates are skipped deliberately; payload mismatches go to quarantine/DLQ.
- [ ] Listeners use transacted JMS sessions and exceptions are never swallowed improperly.
- [ ] DB commit and JMS ACK failure windows are understood; inbox tolerates redelivery.
- [ ] Business state and outbox row are written in the same transaction.
- [ ] Relay claims are short using SKIP LOCKED/leases; network sends occur outside claim transactions.
- [ ] Marking published uses fencing tokens; retries on unknown send outcomes reuse the eventId.
- [ ] Outbox sends use appropriate delivery mode/persistence and verify broker confirmation semantics.
- [ ] Retry/backoff/jitter, lease expiry, FAILED/quarantine handling, and runbooks are in place.
- [ ] Per-aggregate ordering is designed explicitly if the domain requires it.
- [ ] Tests cover sequential duplicates, concurrent duplicates, crash after DB commit, relay crash after send, and payload conflicts.
- [ ] Tests run separately against real Classic and Artemis brokers/clients; never mix `javax.jms` and `jakarta.jms`.
- [ ] Inbox/outbox retention exceeds DLQ, backup restore, and replay horizons.
- [ ] Metrics separate attempts, suppressed duplicates, business commits, outbox pending, and DLQ.
- [ ] External side effects use dedicated idempotency keys/reconciliation; DB inbox is not treated as transactional with HTTP APIs.

**Conclusion:** Testing duplicate messages must prove that **the same eventId can be delivered many times yet produce only one committed business effect**. Inbox/unique constraints protect the consumer; transactional outbox ties business commits to publish intent; leases and retries recover crashed relays. All three still accept duplicates at send/delivery boundaries, requiring **stable IDs, properly scoped transactions, immutable payloads, consumer idempotency, and failure-window testing**. That is the foundation for operating ActiveMQ Classic/Artemis reliably across retries, reconnects, redeliveries, and replays.
