# Identifying duplicate messages using stable business identifiers

> **Chapter:** Reliability  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — using Apache ActiveMQ Classic and Artemis for asynchronous messaging via queues/topics, JMS, acknowledgment, transactions, and reliable recovery mechanisms.  
> **Direct goal:** Choose an identifier that stays **stable across retries/redeliveries**, detect duplicate messages at the consumer using a database transaction and unique constraint, distinguish this from broker duplicate detection, and verify the failure windows that risk executing a business operation twice.

## 1. One business operation, two messages: how duplicates form

Suppose the payment service must publish a `PaymentRequested` event with business ID `evt-pay-001`. The producer sends the message to queue `payments.requested`, but the connection drops right before receiving the completion response.

```mermaid
sequenceDiagram
    autonumber
    participant P as Producer / Outbox relay
    participant B as ActiveMQ broker
    participant C as Billing consumer
    participant D as Database
    P->>B: SEND eventId=evt-pay-001
    B->>B: Persist / commit message
    B--xP: Response lost on network
    Note over P: Unknown whether first attempt succeeded
    P->>B: Retry with same eventId=evt-pay-001
    B->>C: Deliver copy A
    C->>D: Apply payment and save eventId
    D-->>C: COMMIT
    C->>B: JMS ACK / COMMIT
    B->>C: Deliver copy B
    C->>D: Detect eventId already processed
    D-->>C: DUPLICATE — do not apply again
    C->>B: JMS ACK / COMMIT
```

Another scenario also causes repetition: **the consumer committed the database but crashed before ACKing JMS**. Because the broker does not know the work completed, it may redeliver that message—potentially even to a different worker process.

Two goals must be separated:

- **Duplicate message/delivery:** Multiple message copies or multiple deliveries may exist for the same event.
- **Duplicate business effect:** The business operation executes twice—for instance, creating two charges, issuing two promo codes, or deducting inventory twice.

In a retry-tolerant system, having **multiple deliveries** is not necessarily an error. The goal is that **each business event is allowed to cause a side effect once per the processing contract**, even if the message is sent or delivered multiple times.

**Core takeaway:** You cannot turn "same event" into "same message ID" using JMS alone. You must establish a **stable business identifier** at the event source and enforce it at the side-effect boundary.

## 2. Which ID should identify duplicate messages?

### 2.1. Four identifiers that must not be conflated

| Identifier | Created by | Immutable across send retries? | Proper role |
| --- | --- | --- | --- |
| Business `eventId` or `jobId` | Producer or event source, persisted durably | **Yes, if designed properly** | Primary deduplication key for the same event |
| `paymentId` / `orderId` / aggregate ID | Business system | Usually stable per entity | Protects business invariants such as one invoice per order |
| `JMSMessageID` | JMS provider on `send()` | **Not guaranteed** stable when producer resends | Tracing physical messages, delivery diagnostics |
| `JMSCorrelationID` | Application or provider per context | Depends on how it is set | Correlating request/reply or workflows; not inherently unique |

The Jakarta Messaging specification states that `JMSMessageID` is assigned by the provider when a message is sent. Two `send()` calls can produce **two physical messages** with different `JMSMessageID`s, even when carrying the same business event. On **redelivery of a single message**, `JMSMessageID` may stay the same; relying on it, however, **does not solve producer resends**.

```text
Original event:
    eventId = evt-pay-001
    paymentId = pay-2026-001

Producer send attempt 1:
    eventId = evt-pay-001
    JMSMessageID = ID:provider:1001

Producer retry send attempt 2:
    eventId = evt-pay-001        <-- must stay unchanged
    JMSMessageID = ID:provider:1002  <-- may differ
```

**`JMSRedelivered` and `JMSXDeliveryCount` are not deduplication keys.** They help observe delivery attempts for a single message and diagnose rollbacks, but do not reliably detect two physical messages representing the same event.

### 2.2. Choosing the right business identifier scope

A good identifier must answer: **is this the same business intent/action?**

- `eventId` for `OrderCreated` and `OrderPaid` must differ even though they share the same `orderId`.
- Two replays of the **same `OrderPaid`** must preserve the same `eventId`.
- Two *legitimate but separate* payment actions for the same customer must not be merged just because they share `customerId`.
- In multi-tenant systems, you can use `(tenant_id, event_id)` as the key or generate globally unique event IDs. Define the uniqueness scope **before** designing unique constraints.
- For independent consumers—such as Billing and Analytics receiving the same event—use `(consumer_name, event_id)` so **each consumer can process the event once**. A single global `event_id` key across the entire system would accidentally cause Analytics to skip events already processed by Billing.

A sensible approach is a UUID generated by the producer **once when writing the event/outbox record**, then kept in storage. Do not call `UUID.randomUUID()` afresh on **each send retry**.

### 2.3. Principles for keeping IDs genuinely stable

1. Generate the ID when the **business event is recorded**, not during network retries.
2. Persist it alongside the payload/outbox; retrieve that exact ID after a process restart.
3. Use clear namespaces and formats: `tenant + eventId`, plus version if policy requires; avoid arbitrary truncation or case changes.
4. Never reuse an ID for two different business operations. **Same ID with a different payload** is a contract violation requiring an alert—**never** silently ACK it as a valid duplicate.
5. Keep identification rules consistent when replaying from a DLQ, replaying historical data, or migrating brokers.
6. Log only necessary IDs and metadata; avoid embedding personal data directly into IDs unless needed.

## 3. Idempotent consumer: deduplication must share a transaction with the business effect

The standard durable pattern is an **inbox / processed-message table** in the consumer's database:

```mermaid
flowchart TD
    M["Receive message: eventId"] --> X["BEGIN database transaction"]
    X --> I["INSERT consumer_name,eventId into inbox"]
    I --> D{"INSERT succeeded?"}
    D -->|Yes — new ID| B["Write business effect in same DB transaction"]
    D -->|No — existing ID| V["Verify payload does not conflict"]
    V --> C["DB COMMIT"]
    B --> C
    C --> J["JMS COMMIT / ACK"]
    B -->|DB error| R["DB ROLLBACK, JMS ROLLBACK"]
    V -->|Same ID, different payload| R
```

**Mandatory rule:** The inbox row and business change must live in the **same database transaction**. Writing:

```text
INSERT processed_events; COMMIT
call payment / create invoice; COMMIT
ACK JMS
```

means a crash after the first commit but before the business effect will cause redeliveries to see the ID already exists and **skip unfinished work**. That is broken "deduplication" that can **lose business work**.

### 3.1. SQL design with unique constraints

PostgreSQL example:

```sql
CREATE TABLE processed_messages (
    consumer_name       VARCHAR(80) NOT NULL,
    event_id            VARCHAR(128) NOT NULL,
    payload_signature   VARCHAR(256) NOT NULL,
    processed_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE payments (
    payment_id          VARCHAR(128) PRIMARY KEY,
    amount_minor        BIGINT NOT NULL CHECK (amount_minor > 0),
    status              VARCHAR(20) NOT NULL,
    source_event_id     VARCHAR(128) NOT NULL UNIQUE
);
```

Two layers of invariants:

- `PRIMARY KEY (consumer_name, event_id)` detects **the same event already processed for the same consumer**. It allows other independent consumers to process that event too.
- `PRIMARY KEY (payment_id)` and `UNIQUE(source_event_id)` protect business semantics. If a producer accidentally generates **two different eventIds** for the same payment, the inbox will not treat them as duplicates, yet `payments` still rejects creating two payments with the same `payment_id`.

`payload_signature` records a fingerprint of the business content to detect **same eventId with conflicting content**. In demos, a normalized string `paymentId + "|" + amountMinor` with restricted characters suffices; production typically hashes a payload canonicalized under a consistent format/version, though this signature does not replace authorization checks or cryptographic MACs.

### 3.2. Atomic "claim" preventing races across multiple JVMs

```sql
BEGIN;

INSERT INTO processed_messages (
    consumer_name, event_id, payload_signature
)
VALUES ('payment-worker', 'evt-pay-001', 'pay-001|19900')
ON CONFLICT (consumer_name, event_id) DO NOTHING;

-- If INSERT affects 1 row: new event, apply side effect.
-- If 0 rows affected: duplicate ID, verify stored payload_signature.
-- On the new-event path, create the payment in the same transaction.

COMMIT;
```

**Do not check first with `SELECT EXISTS` and then INSERT** without a unique constraint: two workers can both read "does not exist" and both execute the side effect. With a unique key, PostgreSQL arbitrates directly on the constraint; competing transactions for the same ID wait on each other until the first commits or rolls back.

When `ON CONFLICT DO NOTHING` returns 0 rows, read the stored `payload_signature`:

- **Matches:** Valid resend per contract; can DB commit and then ACK JMS.
- **Differs:** ID was improperly reused or payload was altered; raise an error or quarantine—**do not silently mark as processed**.

### 3.3. Separating two transactions: database and JMS

```text
DB transaction:   [claim inbox + business write] ---> DB COMMIT
JMS transaction:  [receive delivery] -------------> JMS COMMIT/ACK
```

A JMS local transaction **does not** automatically include a JDBC transaction. The standard sequence:

1. Consumer receives a message using a transacted JMS session/context.
2. Opens a database transaction, claims the event ID; if new, performs the business write in the **same DB transaction**.
3. DB commit succeeds.
4. **Afterward**, JMS commits so the broker acknowledges the message.

Outcomes by crash point:

| Crash timing | DB committed? | JMS ACKed? | Redelivery and effect |
| --- | --- | --- | --- |
| Before DB transaction | No | No | Redelivered, processed as new |
| After claim but before DB commit | No (transaction rolls back) | No | Redelivered, reclaimed and processed |
| **After DB commit, before JMS commit** | **Yes** | **No** | Redelivered, sees inbox and **writes nothing more** |
| After JMS commit | Yes | Yes | No redelivery needed under normal semantics |
| When JMS commit times out | Yes | Unknown | If redelivered, inbox keeps it safe; do not infer commit failed |
| When DB commit times out | Unknown | No | Rollback/retry JMS; inbox/unique constraint handles whether DB committed or not |

This approach typically achieves **at-least-once message delivery + idempotent database effect**. It **does not** create a distributed transaction across all resources.

**Critical boundary:** If the side effect **calls a payment gateway, HTTP API, or sends email** outside the DB transaction, the inbox and business write **are not sufficient on their own**. You need an idempotency key at the target API, an outbox for secondary tasks, or a transaction/saga with reconciliation. For example, calling a gateway and dying before writing the inbox can still charge the gateway twice unless the provider supports idempotency.

## 4. Producers must preserve eventId across send/retry/restart

A consumer can only recognize duplicates if the source ID does not change. Design the producer with a **transactional outbox**:

```sql
CREATE TABLE payment_outbox (
    event_id          VARCHAR(128) PRIMARY KEY,
    payment_id        VARCHAR(128) NOT NULL,
    amount_minor      BIGINT NOT NULL CHECK (amount_minor > 0),
    state             VARCHAR(20) NOT NULL DEFAULT 'NEW',
    created_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

When recording business state in the source DB:

```text
BEGIN DB transaction
  -> write payment/order intent into business table
  -> generate eventId ONCE and INSERT payment_outbox(eventId, ...)
COMMIT DB transaction
```

A relay reads the outbox record:

```text
Attempt 1: load evt-pay-001 -> send -> lost reply
Attempt 2: load evt-pay-001 -> resend -> same eventId
Attempt 3: process restart -> load evt-pay-001 -> resend -> same eventId
```

Update the outbox to `SENT` only after confirmation under the chosen send/commit mechanism. Even if the relay fails to update status or disconnects, the consumer inbox remains the safety net for business effects. The relay might mark `SENT` late and publish duplicates: the design must tolerate this.

**Avoid two common mistakes:**

- Generating `eventId` inside `retrySend()`: every retry changes the ID, so the inbox treats it as a new event.
- Using `paymentId` alone as the `eventId` for every event: `PaymentRequested` and `PaymentCancelled` can be **two distinct valid events** for the same payment and must not be collapsed.

## 5. Broker-side duplicate detection: an additional layer of protection

### 5.1. Artemis: the `_AMQ_DUPL_ID` property

Apache ActiveMQ **Artemis** maintains a **per-address duplicate ID cache**. Producers can set the JMS property `_AMQ_DUPL_ID` (`String` in JMS). When the broker receives an ID already present in that address's cache, it **does not route the duplicate message** to the target queue. This is an **ingress filter**, distinct from a consumer-side inbox.

```java
TextMessage msg = context.createTextMessage(body);
msg.setStringProperty("eventId", eventId);      // Business contract ID
msg.setStringProperty("_AMQ_DUPL_ID", eventId); // Artemis broker dedup
context.createProducer().send(queue, msg);
```

According to Artemis documentation:

- The duplicate ID cache is **circular with finite capacity**, maintained per address. Older IDs are evicted when full, so very late resends **can bypass the cache**.
- You can set `id-cache-size` (default typically 20,000 in official documentation) and `persist-id-cache` to control cache size and durability on the broker.
- If a message in a **JMS transaction** carries an already-existing duplicate ID, the broker has a mechanism to **ignore that entire transaction** per documentation. Do not share one duplicate ID across multiple transactions containing distinct valid events.
- A message being ACKed or expiring **does not immediately remove its ID** from the cache; this matters when a producer retries after the consumer finishes.
- The cache reduces duplicate storage/dispatch, but **does not protect consumer side effects when the same message is redelivered after a crash before ACK**, nor beyond the cache window or across systems not sharing a cache.

Artemis **`broker.xml`** configuration snippet—place these fields under the existing `<core>` section per your running version's schema:

```xml
<!-- Place inside core; do not create a second core -->
<id-cache-size>50000</id-cache-size>
<persist-id-cache>true</persist-id-cache>
```

`50000` is an illustrative sizing example to widen the resend-suppression window; the proper size depends on message rate, retry duration, and broker resources. **The cache is not a permanent idempotency table.** When reconfiguring, restoring, rotating, or clearing the cache, duplicate detection behavior can change; never rely solely on the cache to protect financial charges.

### 5.2. Classic does not use Artemis's property verbatim

`_AMQ_DUPL_ID` is an **Artemis-specific** mechanism. Do not assume setting this same property on ActiveMQ **Classic** activates a duplicate cache with Artemis semantics. With Classic, the provider-portable solution is:

1. Producer carries a durable business `eventId`.
2. Consumer uses a database inbox/unique constraint.
3. Redelivery/transactions/DLQs are configured specifically for Classic.
4. If using Classic-specific client/broker duplicate suppression features, verify the mechanism and scope for **your exact version**, without replacing the DB protection layer.

| Mechanism | Duplicate type handled well | Limitations |
| --- | --- | --- |
| Artemis `_AMQ_DUPL_ID` | Producer resends same ID within address cache window | Finite, per-address, does not cover all redeliveries/DB side effects |
| JMS ACK/transaction | Manages incomplete messages on the broker | Does not enlist external DB/API into the same local JMS transaction |
| Consumer inbox + unique index | Multiple deliveries/sends of same event within consumer scope and ID retention | Needs transaction with business effect; requires long-term storage management |
| Business unique constraint | Two different eventIds targeting the same business resource | Must identify proper invariant and handle conflicts intentionally |
| External API idempotency key | Retries of operations on systems outside the DB | Depends on target API, TTL, and key scope |

**Recommendation:** You can enable Artemis duplicate detection to reduce duplicate traffic **while also** keeping a consumer inbox. Do not treat the two layers as substitutes for each other.

## 6. Hands-on: Java 17, Artemis JMS, and PostgreSQL

### 6.1. Outcomes to observe

The example runs a producer multiple times with the **same `eventId`**, each time creating a new JMS message; the consumer receives using a **transacted JMSContext**, records the event ID, and creates the payment in **one JDBC transaction**, committing the DB before ACKing JMS.

Modes:

- `send evt-pay-001 pay-001 19900`: sends a message with a business ID without broker duplicate detection; calling twice creates two sends.
- `send-broker-dedup evt-pay-002 pay-002 29900`: adds `_AMQ_DUPL_ID`; duplicate sends can be filtered immediately by Artemis at the broker.
- `receive`: receives one message and processes it idempotently; two `receive` processes can run independently.
- Environment variable `FAIL_AFTER_DB_COMMIT=true` on a consumer run simulates failure **after DB commit but before JMS commit** to test redelivery.

**Limitation:** This demo creates a payment record **in PostgreSQL** without calling a payment gateway. If a real payment gateway is involved, add an idempotency key/reconciliation at the gateway as analyzed in section 3.

### 6.2. Artemis broker and PostgreSQL

Assume the Artemis broker runs on `tcp://127.0.0.1:61616`, has an acceptor for Artemis Core clients, persistence enabled, and an account with SEND/CONSUME permissions on `payments.requested`.

Inside the **existing `<addresses>`** of `broker.xml`, create the queues:

```xml
<addresses>
    <address name="payments.requested">
        <anycast>
            <queue name="payments.requested"/>
        </anycast>
    </address>
    <address name="payments.DLQ">
        <anycast>
            <queue name="payments.DLQ"/>
        </anycast>
    </address>
</addresses>
```

Inside the **existing `<address-settings>`**, configure retry limits:

```xml
<address-settings>
    <address-setting match="payments.requested">
        <redelivery-delay>1000</redelivery-delay>
        <max-delivery-attempts>5</max-delivery-attempts>
        <dead-letter-address>payments.DLQ</dead-letter-address>
    </address-setting>
</address-settings>
```

Both snippets above are **excerpts**: if the file already has `<addresses>` / `<address-settings>`, **merge the corresponding elements** rather than adding duplicate sections. Verify configuration compatibility with your Artemis version and do not use a queue holding production data for repeated rollback testing.

On PostgreSQL, create database `messaging_demo` and execute the two `CREATE TABLE` statements from section 3.1. The example uses JDBC URL `jdbc:postgresql://127.0.0.1:5432/messaging_demo`. The DB user needs INSERT/SELECT on `processed_messages` and INSERT on `payments`. Pass the password via `DB_PASSWORD`; do not hardcode it in source code.

### 6.3. Maven `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example.messaging</groupId>
    <artifactId>stable-event-id-demo</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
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
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

These are **explicitly pinned example versions**, not an implication that they are the latest releases. The code uses `jakarta.jms` and the Artemis Jakarta client; for Classic 5.x, switch to the appropriate `javax.jms` dependency/API while keeping the exact same business ID + database inbox approach.

### 6.4. Complete Java code

Create `src/main/java/example/messaging/StableEventIdDemo.java`:

```java
package example.messaging;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Locale;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class StableEventIdDemo {
    private static final String ADDRESS = "payments.requested";
    private static final String CONSUMER_NAME = "payment-worker";

    private StableEventIdDemo() {}

    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            throw new IllegalArgumentException(
                    "Usage: send|send-broker-dedup <eventId> <paymentId> "
                    + "<amountMinor> | receive");
        }

        String brokerUrl = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String brokerUser = requiredEnv("BROKER_USER");
        String brokerPassword = requiredEnv("BROKER_PASSWORD");
        ConnectionFactory factory = new ActiveMQConnectionFactory(brokerUrl);

        switch (args[0]) {
            case "send", "send-broker-dedup" -> {
                if (args.length != 4) {
                    throw new IllegalArgumentException(
                            "Usage: send|send-broker-dedup "
                            + "<eventId> <paymentId> <amountMinor>");
                }
                String eventId = validateId(args[1]);
                String paymentId = validateId(args[2]);
                long amountMinor = Long.parseLong(args[3]);
                if (amountMinor <= 0) {
                    throw new IllegalArgumentException("amountMinor > 0 required");
                }
                send(factory, brokerUser, brokerPassword,
                     eventId, paymentId, amountMinor,
                     "send-broker-dedup".equals(args[0]));
            }
            case "receive" -> {
                if (args.length != 1) {
                    throw new IllegalArgumentException("Usage: receive");
                }
                receive(factory, brokerUser, brokerPassword);
            }
            default -> throw new IllegalArgumentException(
                    "Unknown mode: " + args[0]);
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env: " + name);
        }
        return value;
    }

    private static String validateId(String value) {
        if (!value.matches("[A-Za-z0-9_-]{1,80}")) {
            throw new IllegalArgumentException(
                    "IDs may contain only letters, digits, _ and -");
        }
        return value;
    }

    private static void send(ConnectionFactory factory, String user,
                             String password, String eventId,
                             String paymentId, long amountMinor,
                             boolean brokerDedup) {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue destination = context.createQueue(ADDRESS);
            String body = String.format(Locale.ROOT,
                    "{\"eventId\":\"%s\",\"paymentId\":\"%s\","
                    + "\"amountMinor\":%d}",
                    eventId, paymentId, amountMinor);
            TextMessage message = context.createTextMessage(body);
            message.setStringProperty("eventId", eventId);
            message.setStringProperty("paymentId", paymentId);
            message.setLongProperty("amountMinor", amountMinor);

            if (brokerDedup) {
                // ARTEMIS-SPECIFIC FEATURE: broker-side ID cache.
                message.setStringProperty("_AMQ_DUPL_ID", eventId);
            }

            context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .send(destination, message);

            String providerId = message.getJMSMessageID();
            context.commit();

            System.out.printf("SEND COMMIT eventId=%s jmsMessageId=%s "
                            + "brokerDedup=%s%n",
                    eventId, providerId, brokerDedup);
        }
    }

    private static void receive(ConnectionFactory factory, String user,
                                String password) throws Exception {
        String dbUrl = System.getenv().getOrDefault(
                "DB_URL", "jdbc:postgresql://127.0.0.1:5432/messaging_demo");
        String dbUser = requiredEnv("DB_USER");
        String dbPassword = requiredEnv("DB_PASSWORD");

        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED);
             Connection database =
                DriverManager.getConnection(dbUrl, dbUser, dbPassword)) {

            database.setAutoCommit(false);
            JMSConsumer consumer = context.createConsumer(
                    context.createQueue(ADDRESS));
            Message message = consumer.receive(5000);

            if (message == null) {
                System.out.println("No message in 5 seconds");
                return;
            }

            try {
                if (!(message instanceof TextMessage)) {
                    throw new IllegalArgumentException(
                            "Expected a TextMessage");
                }

                String eventId =
                        validateId(message.getStringProperty("eventId"));
                String paymentId =
                        validateId(message.getStringProperty("paymentId"));
                if (!message.propertyExists("amountMinor")) {
                    throw new IllegalArgumentException(
                            "Missing amountMinor");
                }
                long amountMinor =
                        message.getLongProperty("amountMinor");
                if (amountMinor <= 0) {
                    throw new IllegalArgumentException(
                            "Invalid amountMinor");
                }

                // Illustrative signature normalized via validateId().
                String signature = paymentId + "|" + amountMinor;

                boolean first = claimEvent(database, eventId, signature);
                if (first) {
                    // Side effect and inbox must share the SAME DB transaction.
                    insertPayment(database, paymentId, amountMinor, eventId);
                } else {
                    verifyDuplicate(database, eventId, signature);
                }

                // DB commit completes before JMS commit.
                database.commit();
                System.out.printf("DB COMMIT eventId=%s first=%s%n",
                        eventId, first);

                // Failure injection: this run behaves like a crash
                // after DB commit, before JMS commit (without killing process).
                if ("true".equalsIgnoreCase(
                        System.getenv("FAIL_AFTER_DB_COMMIT"))) {
                    throw new IllegalStateException(
                            "Simulated failure after DB COMMIT");
                }

                context.commit();
                System.out.printf("JMS COMMIT eventId=%s %s%n",
                        eventId, first ? "APPLIED" : "DUPLICATE-SKIPPED");
            } catch (Exception failure) {
                try {
                    database.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                try {
                    context.rollback();
                } catch (RuntimeException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }

    private static boolean claimEvent(Connection db, String eventId,
                                      String signature) throws SQLException {
        String sql = """
            INSERT INTO processed_messages
                (consumer_name, event_id, payload_signature)
            VALUES (?, ?, ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """;

        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1, CONSUMER_NAME);
            ps.setString(2, eventId);
            ps.setString(3, signature);
            return ps.executeUpdate() == 1;
        }
    }

    private static void insertPayment(Connection db, String paymentId,
                                      long amountMinor, String eventId)
            throws SQLException {
        String sql = """
            INSERT INTO payments
                (payment_id, amount_minor, status, source_event_id)
            VALUES (?, ?, 'RECORDED', ?)
            """;
        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1, paymentId);
            ps.setLong(2, amountMinor);
            ps.setString(3, eventId);
            ps.executeUpdate();
        }
    }

    private static void verifyDuplicate(Connection db, String eventId,
                                        String signature) throws SQLException {
        String sql = """
            SELECT payload_signature FROM processed_messages
            WHERE consumer_name = ? AND event_id = ?
            """;
        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1, CONSUMER_NAME);
            ps.setString(2, eventId);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next() ||
                        !signature.equals(rs.getString(1))) {
                    throw new IllegalStateException(
                            "Same eventId with different business payload");
                }
            }
        }
    }
}
```

**Why does this survive two concurrent consumer processes?** Both call `INSERT ... ON CONFLICT DO NOTHING` on `(consumer_name, event_id)`. PostgreSQL's unique index arbitrates the contention; only one DB transaction is allowed to claim the new event. The other transaction, once the conflict resolves, reads the committed record and skips the side effect. This is not an application-level "check then insert" that is prone to races.

**Why can it still fail?** If a producer intentionally sends two events with **different IDs but the same paymentId**, the unique key on `payments.payment_id` throws an error, the DB transaction rolls back, and the message can be redelivered/DLQed. This is a **business conflict to investigate**, not something to swallow and ACK to hide data issues.

**Demo limitation:** The application uses JMS properties as DB inputs; the JSON body contains the same data for inspection. In production, parse/validate the body schema and cross-check properties before committing; do not trust property values from unauthenticated producers. `payload_signature` here is a simple structured string, not a digital signature; for complex payloads, canonicalize the data and compute a versioned hash.

### 6.5. Running resend and redelivery tests

Set the environment variables in the **terminal running Maven**:

```text
BROKER_USER       = account granted permissions on Artemis
BROKER_PASSWORD   = secret for the Artemis account
DB_USER           = PostgreSQL account for the demo
DB_PASSWORD       = PostgreSQL secret
BROKER_URL        = tcp://127.0.0.1:61616
DB_URL            = jdbc:postgresql://127.0.0.1:5432/messaging_demo
```

Example run commands:

**Test A — two sends, one business effect:**

```bash
mvn -q compile exec:java -Dexec.mainClass=example.messaging.StableEventIdDemo -Dexec.args="send evt-pay-001 pay-001 19900"
mvn -q compile exec:java -Dexec.mainClass=example.messaging.StableEventIdDemo -Dexec.args="send evt-pay-001 pay-001 19900"

mvn -q compile exec:java -Dexec.mainClass=example.messaging.StableEventIdDemo -Dexec.args=receive
mvn -q compile exec:java -Dexec.mainClass=example.messaging.StableEventIdDemo -Dexec.args=receive
```

Expected **after both consumer runs**: one log shows `APPLIED` and the other `DUPLICATE-SKIPPED`. The `payments` table has only **one** `pay-001` row; `processed_messages` has one `(payment-worker, evt-pay-001)` row. The two sends may have **two different `JMSMessageID`s**. Verify results by `eventId` rather than relying on log ordering.

```sql
SELECT payment_id, amount_minor, source_event_id
FROM payments WHERE payment_id = 'pay-001';

SELECT consumer_name, event_id, payload_signature
FROM processed_messages WHERE event_id = 'evt-pay-001';
```

**Test B — simulating lost ACK after DB commit:**

```bash
mvn -q compile exec:java -Dexec.mainClass=example.messaging.StableEventIdDemo -Dexec.args="send evt-pay-002 pay-002 29900"
```

In the consumer terminal, set `FAIL_AFTER_DB_COMMIT=true`, then run:

```bash
mvn -q compile exec:java -Dexec.mainClass=example.messaging.StableEventIdDemo -Dexec.args=receive
```

The first consumer command **deliberately terminates with an error** after DB commit but before JMS commit. **Unset `FAIL_AFTER_DB_COMMIT`**, wait for any redelivery delay, and run `receive` again. Expect the subsequent run to log `DUPLICATE-SKIPPED` and **create no extra payment**.

This simulates the failure window via an exception and JMS rollback; **it is not a real OS crash**. To test fail-stop behavior, terminate the process at the exact boundary in an isolated environment without risking production data loss.

**Test C — Artemis broker duplicate detection:**

```bash
mvn -q compile exec:java -Dexec.mainClass=example.messaging.StableEventIdDemo -Dexec.args="send-broker-dedup evt-pay-003 pay-003 39900"
mvn -q compile exec:java -Dexec.mainClass=example.messaging.StableEventIdDemo -Dexec.args="send-broker-dedup evt-pay-003 pay-003 39900"

mvn -q compile exec:java -Dexec.mainClass=example.messaging.StableEventIdDemo -Dexec.args=receive
```

If the address cache is enabled, has not been cleared/overwritten, and there is no other backlog, the broker can filter the second send so the queue receives only one logical copy. The **verification point** is the enqueue/queue metrics delta together with duplicate warning logs, **not** just seeing how many times `send()` returned normally.

**Test ordering note:** Run A/B/C on a cleanly managed demo queue or use fresh IDs and paymentIds for each run. Do not `TRUNCATE` tables or purge shared queues while other workers are processing. For multi-worker testing, run two `receive` commands concurrently in two terminals after sending two messages with the same `eventId`, and verify the unique constraint prevents duplicate effects.

### 6.6. When should a duplicate NOT be ACKed?

Case of the same `eventId` with conflicting payloads:

```text
send evt-pay-010 pay-010 19900
send evt-pay-010 pay-010 29900
```

If the first succeeds, the inbox stores signature `pay-010|19900`. The second carries signature `pay-010|29900`: the consumer will **throw**, roll back, and avoid marking it normally processed. After the configured redelivery limit, the broker routes the message to the DLQ; operators investigate whether the producer reused an ID improperly or data was altered.

Detecting the same ID with a different payload signals a **serious contract violation**. Simply calling `return` upon seeing an existing ID would mask a payment of 19,900 changing to 29,900 without anyone noticing.

## 7. Limits of the dedup table: TTL, replay, fan-out, and migration

### 7.1. ID retention must cover the replay window

The inbox grows with processed events; it cannot grow indefinitely without a plan. Yet purging IDs too early causes old messages arriving via DLQ/replay to be processed **again as new**.

When choosing retention, consider:

- How long producers may retry or outbox relays may remain disconnected.
- How long messages can remain in the broker and DLQ.
- Scheduled operational replay/backfill windows.
- How long a consumer might be offline or restored from backup.
- How long the business allows the same action to repeat.

If the system allows **replay after 90 days**, a 7-day inbox TTL is unsafe unless another mechanism retains IDs longer (e.g., a unique business ledger). You can archive the inbox, partition by time, or use unique business keys, but you must prove that late replays still do not create unintended side effects.

### 7.2. An event fanned out to multiple groups is multiple **valid** executions

For example, `OrderCreated(eventId=evt-order-001)` routed to Billing and Analytics:

```text
Billing   -> inbox key (billing, evt-order-001)   -> processed once
Analytics -> inbox key (analytics, evt-order-001) -> processed once
```

This is **not** two duplicate executions within the same business function. If both share a table unique only on `event_id`, the second group will be wrongly rejected. Scope deduplication by **consumer contract**, tenant, and event ID as needed.

### 7.3. Different eventIds with the same side effect

The inbox protects "same event ID". If a producer bugs out and creates `evt-001`, `evt-002` for the **same payment intent**, the DB still sees two distinct events. Therefore:

- Enforce **business constraints** such as `UNIQUE(payment_id)` or an idempotency key at the payment gateway.
- Derive keys from **intent semantics**: e.g., a stable `chargeRequestId`, not just `orderId` if an order legitimately supports multiple charges.
- If the business permits multiple charges, give each charge intent its own ID and explicit state rather than forcing an incorrect unique constraint.

### 7.4. Replaying from DLQ and schema changes

A DLQ may hold old messages with an older envelope/schema version. When replaying:

1. Preserve the original `eventId` if it is genuinely the **same event** being retried.
2. Transform schemas via an adapter without arbitrarily changing event meaning or IDs.
3. The consumer inbox must check already-processed IDs before applying side effects.
4. If replay is intended to create a **new business action** rather than retry an old one, assign a new business identifier, record `causationId`/`originalEventId`, and confirm whether the side effect is valid.

An operation that "purges the inbox and replays everything" is unsafe when irreversible side effects exist.

## 8. Observing duplicates and classifying errors

An idempotent system should not hide all duplicates under "success". Metrics and logs must distinguish intentional resends from incidents:

| Signal | Meaning | Investigation direction |
| --- | --- | --- |
| `duplicate_skipped_total{consumer}` | ID already processed, payload consistent | Excessive producer retries or consumer redeliveries? |
| `duplicate_conflict_total{consumer}` | Same ID with conflicting payload | ID-generation bug or payload altered after publish |
| `inbox_insert_conflict_rate` | Multiple workers claiming/receiving duplicates simultaneously | Worker contention, relay retries, replay backlog |
| `jms_redelivery_count` | UnACKed message redelivered | Processing errors, connection drops, backoff settings |
| `producer_send_timeout_total` | Producer did not receive send/commit outcome | Must not automatically conclude broker did not commit |
| `dlq_messages_total` | Messages exceeded redelivery limit | Classify poison payloads, business conflicts, and infra errors |
| `outbox_unsent_age_seconds` | Source event not yet confirmed published | Track stuck relays and late retry exposure |

For each message, log at minimum: `eventId`, `consumerName`, `paymentId` (if non-sensitive), `JMSMessageID` for tracing, `JMSRedelivered`, `JMSXDeliveryCount`, outcome `APPLIED/DUPLICATE-SKIPPED/CONFLICT`, and timestamps for DB/JMS commits. Do not log payloads containing PII/credentials. In multi-tenant environments, ensure metrics do not create unbounded label cardinality per `eventId`.

**Clear error classification:**

- **Transient** (DB timeout, network connection): roll back so the broker redelivers with backoff.
- **Valid duplicate**: DB performs no duplicate side effect, JMS ACK/commit.
- **Conflicting-payload duplicate**: alert, route to DLQ/quarantine per policy; do not skip silently.
- **Malformed/unsupported schema event**: controlled quarantine; do not retry infinitely like an infrastructure fault.
- **Unknown external side-effect outcome**: query status via idempotency key on the target system; do not blindly call again.

## 9. Faulty designs to recognize

| Faulty design | Why it breaks | Replacement |
| --- | --- | --- |
| Using `JMSMessageID` as unique business ID | Resending via `send()` can yield a new provider ID | Event ID generated/persisted durably at source |
| Generating a new UUID on every retry | Same event looks like two legitimate events | Keep ID from outbox/source record |
| `if (!exists) insert` without UNIQUE | Two concurrent consumers can both see it absent | Unique constraint + atomic INSERT/ON CONFLICT |
| Committing inbox first, then processing | Crash between the two steps loses work | Inbox and business write in same DB transaction |
| ACKing JMS before DB commit | Crash loses redelivery for unfinished work | DB commit → JMS commit |
| Same eventId with different payload still ACKed as duplicate | Hides corrupted data or producer bugs | Compare signature/version, quarantine/alert |
| Sharing one eventId across all events of an `orderId` | `OrderCreated` and `OrderPaid` wrongly merged | Separate event ID per event |
| Using one shared inbox table unique only on `eventId` across all consumers | Legitimate fan-out blocked at second consumer | Key `(consumer_name,event_id)` |
| Trusting Artemis duplicate cache to block all duplicates forever | Cache is finite; distinct from consumer redelivery and DB | Complementary broker dedup + durable inbox |
| Using an in-memory Set to deduplicate across multiple JVMs | Process restarts and replicas do not share state | Shared durable store, DB unique constraint |
| Assuming inbox protects an HTTP payment gateway | Side effects outside DB are not atomic with inbox | API idempotency key, outbox/saga, and reconciliation |
| Deleting inbox before replaying historical DLQ | Old records look new, re-triggering side effects | Retention covering replay horizon; preserve business unique keys |

## 10. Practice exercises with evaluation criteria

### Exercise A — Distinguishing JMSMessageID and eventId

A producer sends `PaymentRequested(eventId=evt-A)` twice, each time calling a new `send()`. Question: must the two `JMSMessageID`s be identical? What key should the inbox use? If the second send uses `eventId=evt-B` for the same payment, what can still protect against double charging?

**Solution outline:** `JMSMessageID` may differ; inbox keys on `(consumer_name, eventId)`. If the event ID changes erroneously, the business constraint on `payment_id` or a gateway idempotency key prevents duplicate effects.

### Exercise B — Two workers racing on the same event ID

Open two `receive` processes, then send two separate messages with the same `eventId` and payload. Observe both workers competing to claim inside `processed_messages`.

**Requirement:** Prove there is exactly one inbox row and one payment; explain why `SELECT` before `INSERT` cannot replace the unique constraint.

**Solution outline:** The unique constraint arbitrates concurrent inserts; one transaction performs the side effect, while the other merely ACKs after verifying the signature.

### Exercise C — Crash between DB commit and JMS ACK

Run `send evt-pay-200 pay-200 50000`, then run `receive` with `FAIL_AFTER_DB_COMMIT=true`. Unset the flag and run `receive` again.

**Requirement:** Observe that the same event is redelivered yet the `payments` table row count does not grow; explain the DB/JMS commit order.

**Solution outline:** The first run wrote inbox/payment to the DB while JMS stayed unACKed and rolled back; the second run reads the inbox, skips the side effect, and commits JMS.

### Exercise D — ID collision with different payload

Send `evt-pay-300` with `pay-300 10000` and let it succeed; then send the **same eventId** with amount `20000`.

**Requirement:** Should the second message be ACKed as a valid duplicate? What should be observed in DLQ/metrics?

**Solution outline:** No. Signature mismatch triggers a data-conflict error; rollback leads to DLQ or quarantine per policy once retries are exhausted.

### Exercise E — Differences between broker cache and inbox

Send twice using `send-broker-dedup`, then intentionally disable/clear/adjust the cache in the demo environment only and repeat. Compare enqueued message counts and `payments` row counts.

**Solution outline:** The broker cache can filter at ingress within its active window but may miss very late/out-of-cache sends; the DB inbox still protects effects as long as its record remains.

### Exercise F — Multi-consumer independent fan-out

An `OrderCreated(eventId=evt-order-001)` is sent to Billing and Analytics via two subscription queues. What should each group's inbox unique key be? Can a single shared table unique only on `eventId` be used?

**Solution outline:** Each group uses key `(consumer_name,eventId)` or a separate table; each group processes once independently.

## 11. References

1. Apache ActiveMQ Artemis — [Duplicate Message Detection](https://artemis.apache.org/components/artemis/documentation/latest/duplicate-detection.html): `_AMQ_DUPL_ID`, per-address cache, sizing and persistence, transaction behavior.
2. Jakarta Messaging — [Specification 3.1](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html): provider-generated `JMSMessageID`, duplicate delivery, acknowledgment, and transactions.
3. PostgreSQL — [INSERT ... ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): unique constraints and atomic behavior under concurrent inserts.
4. PostgreSQL — [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): concurrent writes and transaction retry conditions.
5. Apache ActiveMQ Artemis — [Message Redelivery and Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html): delays, delivery attempts, and DLQ.
6. Apache ActiveMQ Classic — [Redelivery Policy](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling): redelivery and DLQ behavior on Classic.

> **Conclusion:** A message can be sent or delivered multiple times while still representing **one business event**. The unique identifier used to prevent duplicate processing must be generated **once at the source and kept stable across retries**; the consumer must store that identifier together with the side effect in the **same DB transaction**, and only then ACK/commit JMS. Artemis's duplicate cache reduces routed copies, but does not replace a durable inbox, business unique constraints, and idempotency for systems outside JMS.
