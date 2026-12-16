# Retries, Dead-Letter Queues, and Unprocessable Messages

## Learning Objectives

In a system using Kafka or an equivalent message broker, a consumer cannot always process a message on the first attempt. A database may lose connectivity for a few seconds; a downstream HTTP service may return `503`; an event may contain malformed JSON, lack critical fields, or carry a schema version the consumer does not support yet. **Retrying every error infinitely** can stall partitions, repeat side effects, and let one broken message block every subsequent message. Conversely, **silently skipping failing messages** causes silent business data loss.

This lesson belongs to the **Messaging and Events** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. The overall goal of the module is designing integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation so test suites stay stable in CI. This lesson focuses on designing and verifying **retries, dead-letter queues/topics (DLQ/DLT), poison messages, offsets/acks, and recoverability**.

After this lesson, you will be able to:

- Classify **transient**, **permanent**, **deserialization**, **business**, and **dependency** errors and decide which should be retried.
- Explain attempt counts, backoff, jitter, deadlines, lag, consumer groups, partition ordering, offset commits, and the impact of retries on throughput.
- Configure Spring Kafka `DefaultErrorHandler` and `DeadLetterPublishingRecoverer` with proper DLT naming, partitions, and serializers.
- Understand the difference between exceptions inside a listener, deserializer errors **before the listener runs**, blocking retries, and non-blocking retry topics.
- Build an idempotent consumer using PostgreSQL and verify no duplicate effects occur when messages are redelivered.
- Write integration tests with Kafka + PostgreSQL Testcontainers, JUnit 5, Spring TestContext, and Awaitility to verify happy paths, poison messages, retry exhaustion, DLT, and replays.
- Establish DLT operational workflows: monitoring, triage, fixing root causes, safe redrives, and preventing infinite replay loops.

## 1. Problem: Where Does a Message Fail?

Suppose Billing Service emits `InvoiceIssued`. Reporting Service's consumer receives the event, writes a read model to PostgreSQL, and may invoke a notification service.

~~~mermaid
sequenceDiagram
    participant P as Billing producer
    participant K as Kafka topic invoices.events
    participant C as Reporting consumer
    participant D as PostgreSQL
    participant H as External notification API
    participant X as Dead-letter topic
    P->>K: InvoiceIssued (eventId, invoiceId)
    K->>C: Deliver record
    C->>C: Deserialize + validate
    alt Valid and DB available
        C->>D: Transaction: dedupe + projection
        D-->>C: Commit
        C-->>K: Offset/ack progress
    else Transient error
        C->>C: Backoff + bounded retry
        C->>D: Retry processing
    else Unprocessable or retries exhausted
        C->>X: Publish original record + error metadata
        X-->>C: Broker ack
        C-->>K: Mark recovered per policy
    end
    Note over H: External HTTP calls do not auto-roll back with DB
~~~

**Two things must never be equated:**

- "The consumer method received the record" vs "the business transaction committed".
- "The record moved to the DLT" vs "the business operation succeeded".

A DLT is a **failure quarantine zone for investigation and recovery**—not a trash can you can forget. Routing to a DLT requires alerts, an owning resolver, and a redrive procedure if the data still matters.

## 2. Four States of a Message

| State | Meaning | Testing Practice |
|---|---|---|
| On main topic | Producer sent record to broker | Use an observer consumer to inspect key/value/headers |
| Read by consumer | Listener/container received record | Controlled spy/metrics or side-effect/attempt probe |
| Business effect applied | DB transaction or external action succeeded | Query PostgreSQL post-commit; inspect remote fake if present |
| Recovered to DLT | Policy stopped retrying on main topic | Observer consumer reads DLT record and checks zero success side effects |

These are distinct states; a record can exist on both the main topic and the DLT, and Kafka retains records per retention even after a group commits offsets. "Ack" does not delete a record from a topic. RabbitMQ has different queue ack mechanics; never apply Kafka offset reasoning blindly to RabbitMQ.

## 3. Classify Errors Before Writing Retry Logic

Whether retrying makes sense depends on the **root cause and the likelihood that state will change**:

| Category | Example | Auto-Retry? | Final Direction |
|---|---|---|---|
| Transient infrastructure | Brief DB connection loss, flaky broker/network | Yes, bounded attempts/time | Success or DLT/alert |
| Transient downstream | HTTP `429`/`503`, short timeout | Conditionally, with deadline and idempotency | Success or DLT/alert |
| Permanent contract | Malformed JSON, wrong field type, unknown enum, unsupported schema version | Usually no | Immediate DLT/quarantine |
| Permanent validation | Missing `invoiceId`, negative amount, blank tenant | No, if retries cannot fix payload | DLT and fix producer/contract |
| Temporary domain state | Event references an invoice not yet materialized | Depends on consistency/ordering; bounded retry | Success or compensating workflow |
| Invalid domain state | Permanently canceled invoice | Usually no; may audit/reject | DLT/rejection per contract |
| Duplicate event | `eventId` already processed successfully | No retry needed | Ack, no repeated side effect |
| Security/tenant violation | Unauthorized producer, tenant mismatch | Never infinite auto-retry | Quarantine/secure audit |
| Code bug | Unexpected `NullPointerException` | Never assume transient | Fail + alert, DLT when policy dictates |

Do not treat every `RuntimeException` as retryable. Conversely, do not treat every HTTP 4xx as permanent either: `429 Too Many Requests` is usually transient; `409` may be temporary or permanent depending on the API.

### Decision Flow

~~~mermaid
flowchart TD
    A["Listener receives record"] --> B{"Deserialize + contract valid?"}
    B -->|No| C["PermanentMessageException"]
    C --> D["DLT/quarantine per policy"]
    B -->|Yes| E{"Event already processed?"}
    E -->|Yes| F["Ack without repeating effects"]
    E -->|No| G["Apply business operation"]
    G --> H{"Succeeded?"}
    H -->|Yes| I["Commit DB before ack/offset"]
    H -->|No| J{"Cause retryable?"}
    J -->|No| D
    J -->|Yes| K{"Retry budget remaining?"}
    K -->|Yes| L["Backoff → reprocess"]
    L --> G
    K -->|No| D
~~~

An error should only be marked `non-retryable` when there is no reason to expect retrying the same input could help. For errors of unknown origin, policy should specify whether to run a brief retry before quarantining, rather than retrying endlessly.

## 4. Retry Is Not Synonymous with Redelivery and Replay

Three terms are often used interchangeably:

- **Retry:** actively reprocessing a failed attempt, either inside the same listener container or via a retry topic.
- **Redelivery:** the broker/container delivers the same record again because appropriate ack/offset progress was not recorded or after a rebalance/restart.
- **Replay/redrive:** intentionally re-emitting or rereading stored messages (from main topic/DLT/backup) for recovery or reprocessing.

A Kafka record can be processed multiple times even if the application **configured no explicit retries**—for example, if the process crashes after DB commit but before offset commit. Consumers must enforce idempotency for effects that must not repeat.

### Delivery Semantics

| Semantics | Practical Guarantee | Consequence |
|---|---|---|
| At-most-once | May lose messages, does not intentionally repeat | Usually unsuitable for critical financial commands |
| At-least-once | Records may be reprocessed | Must guard against duplicate side effects |
| Exactly-once within a specific scope | Kafka transactions can uphold guarantees inside configured Kafka pipelines | Does not automatically make PostgreSQL or external HTTP exact-once |

Never rely on Kafka producer `enable.idempotence=true` to claim a consumer updates SQL "exactly once". Idempotent producers prevent certain duplicates from producer retries **within the producer session/protocol scope**; they do not replace dedupe tables and business transactions.

## 5. Blocking Retries vs Non-Blocking Retry Topics

### Blocking Retries

The listener/container holds the failing record and retries with backoff per error handler. Meanwhile, processing other records on that same consumer thread/partition can stall.

~~~mermaid
flowchart LR
    T["Main topic partition"] --> R1["Attempt 1"]
    R1 -->|Fail| W1["Backoff"]
    W1 --> R2["Attempt 2"]
    R2 -->|Fail| W2["Backoff"]
    W2 --> R3["Attempt 3"]
    R3 -->|Fail| D["DLT"]
    R2 -->|Success| OK["Commit effect + progress"]
    R3 -->|Success| OK
~~~

Suited for brief outages: a DB disconnect lasting a few hundred milliseconds, or an RPC needing a short retry. Unsuited for blocking a partition for hours.

### Non-Blocking Retry Topics

Configurations like Spring Kafka `@RetryableTopic` route failing records to retry topics for later processing, letting the main-topic consumer keep advancing while the failing record waits.

~~~mermaid
flowchart LR
    M["invoices.events"] -->|Fail| R1["invoices.events-retry"]
    R1 -->|Fail + delay| R2["invoices.events-retry-long"]
    R2 -->|Exhausted| D["invoices.events-dlt"]
    M -->|Success| S["Projection DB"]
    R1 -->|Success| S
    R2 -->|Success| S
~~~

**Critical trade-off:** moving a record to a separate retry topic can **break per-key processing order** relative to the main stream. A later record for the same invoice can pass through the main topic before the older record finishes retrying. Never pick non-blocking retries for aggregates requiring strict ordering without version checks, dependency controls, or an explicit ordering design.

| Criterion | Blocking Retry | Retry Topic |
|---|---|---|
| Backoff duration | Short/bounded | Supports longer delays |
| Main partition impact | Can stall progress | Main consumer keeps advancing |
| Per-aggregate ordering | Easier to preserve in the same partition | Must verify since retries cross topics |
| Topics/consumers count | Low | Higher; requires deployment and lag management |
| Observability | Listener attempts/backoff | Retry topic lag, record age, DLT |
| Complexity | Lower | Higher: topology, naming, concurrency |

Whichever approach you choose, define a **retry budget**, error classification, and behavior when broker/DLT publishing fails.

## 6. Designing a Retry Budget: Attempts, Backoff, Jitter, and Deadline

Never write "retry 3 times" without stating whether that includes the initial attempt. For example, `FixedBackOff(200L, 2L)` in Spring Kafka specifies a 200 ms interval and **two retries after the initial attempt**—meaning at most three listener attempts in the normal flow.

Factors to calculate:

- **Max attempts:** maximum execution count (distinguish first attempt from retries).
- **Backoff:** fixed, exponential, or driven by an HTTP dependency's `Retry-After`.
- **Jitter:** controlled randomization so consumers do not retry in lockstep.
- **Total deadline:** prevent total retry duration from exceeding business deadlines or processing stale work too late.
- **Partition lag:** blocking retries increase lag; monitor lag and record age.
- **Consumer liveness:** long backoffs interact with poll/heartbeat/rebalance; use framework-supported pause/resume/error handlers rather than sleeping blindly for long periods.
- **Idempotency:** each attempt may have executed partial side effects before failing.

### Simple Budget Calculation Example

With 1 initial attempt + 2 retries, 200 ms backoff each, and up to 500 ms processing per attempt, the *approximate upper bound* is 3 × 500 + 2 × 200 = 1,900 ms—**excluding** broker latency, scheduling, DB pools, DLT publishing, and rebalances. Do not treat this arithmetic as a hard latency SLA when external dependencies have their own deadlines.

For sending emails, retrying seconds or minutes later may make sense; for reserving volatile inventory, an old event may no longer be valid. Policy must factor **record age** and business expiration into decisions.

## 7. Example Event Contract: `InvoiceIssued`

This lesson uses Kafka and Spring Kafka as the primary example. Billing Service produces events; Reporting Consumer persists projections in PostgreSQL.

~~~json
{
  "eventId": "94b0df2e-7cfa-4187-842e-ab992f6814a9",
  "eventType": "invoice.issued",
  "schemaVersion": 1,
  "invoiceId": "657ff3e5-11ad-4fa6-b160-c42a31cff18b",
  "tenantId": "tenant-a",
  "totalAmount": 149.90,
  "occurredAt": "2026-06-01T08:30:00Z"
}
~~~

| Field | Contract | Failure Path |
|---|---|---|
| `eventId` | Unique UUID, stable across retries/replays | Missing/wrong type → permanent |
| `eventType` | `invoice.issued` | Unsupported type → route/reject |
| `schemaVersion` | This consumer supports `1` | Unsupported newer version → quarantine/DLT |
| `invoiceId` | UUID, used as Kafka record key | Missing/key mismatch → permanent |
| `tenantId` | Non-blank, belongs to authorized tenant | Security/contract failure |
| `totalAmount` | Non-negative `BigDecimal` | Negative/wrong type → permanent |
| `occurredAt` | Valid `Instant`, explicit timezone contract | Bad format → permanent |

Java DTO:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record InvoiceIssuedEvent(
        UUID eventId,
        String eventType,
        int schemaVersion,
        UUID invoiceId,
        String tenantId,
        BigDecimal totalAmount,
        Instant occurredAt
) {}
~~~

**Never serialize JPA entities directly** as events. Entities change with ORM mappings; payloads need a versioned contract. For JSON, specify handling for unknown fields, nulls, missing fields, and numeric precision. For Avro/Protobuf/Schema Registry, also define schema IDs and compatibility modes.

### Keys and Headers

Kafka record **key** should be `invoiceId` when business rules require ordering across events for the same invoice. Headers may include correlation ID, trace ID, schema ID, and event type, though never trust them merely because they exist. Tests must assert the right key was sent and `eventId` stays unchanged across retries/redrives.

## 8. PostgreSQL Schema for an Idempotent Consumer

Create the projection and processed-marker table inside the same database transaction:

~~~sql
CREATE TABLE invoice_projection (
    invoice_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0),
    applied_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE processed_invoice_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

`applied_count` is an observation column for the example so you can verify duplicate events **are not reapplied**. In production, projections may store versions/states instead of this counter. When an invoice receives multiple distinct valid events, define state transitions and ordering; never use `invoiceId` alone as the dedupe key, as that would wrongly drop valid subsequent events.

### Why Must the Processed Marker Share the Same Transaction?

| Failure Window | Marker and Projection in Same Transaction | Separate Transactions |
|---|---|---|
| Projection update fails | Marker rolls back alongside | Marker may save first, causing replay to skip |
| Marker insert fails | Projection is not updated | Projection may write first, causing replay to duplicate |
| Commit finishes, offset uncommitted | Replay sees marker and skips | Effects can repeat |
| Two concurrent consumers see same `eventId` | PK/unique serializes duplicate handling | Out-of-DB check-then-insert races |

Idempotent processing protects **business effects**; it does not make duplicate records disappear from Kafka.

## 9. Transactional Consumer Handler with Duplicate Protection

Example using `JdbcTemplate`, `@Transactional`, and PostgreSQL `ON CONFLICT`:

~~~java
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

class PermanentMessageException extends RuntimeException {
    PermanentMessageException(String message) {
        super(message);
    }
    PermanentMessageException(String message, Throwable cause) {
        super(message, cause);
    }
}

@Service
class InvoiceProjectionHandler {
    private static final String CONSUMER = "invoice-projection-v1";

    private final JdbcTemplate jdbc;

    InvoiceProjectionHandler(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(InvoiceIssuedEvent event) {
        validate(event);

        int inserted = jdbc.update("""
            INSERT INTO processed_invoice_events
                (consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT (consumer_name, event_id)
                DO NOTHING
            """, CONSUMER, event.eventId());

        if (inserted == 0) {
            return; // Same eventId already applied successfully.
        }

        jdbc.update("""
            INSERT INTO invoice_projection
                (invoice_id, tenant_id, total_amount, applied_count)
            VALUES (?, ?, ?, 1)
            ON CONFLICT (invoice_id) DO UPDATE SET
                tenant_id = EXCLUDED.tenant_id,
                total_amount = EXCLUDED.total_amount,
                applied_count =
                    invoice_projection.applied_count + 1
            """,
            event.invoiceId(), event.tenantId(),
            event.totalAmount());
    }

    private static void validate(InvoiceIssuedEvent e) {
        if (e == null
                || e.eventId() == null
                || e.invoiceId() == null
                || e.tenantId() == null
                || e.tenantId().isBlank()
                || e.totalAmount() == null
                || e.totalAmount().signum() < 0
                || e.occurredAt() == null
                || e.schemaVersion() != 1
                || !"invoice.issued".equals(e.eventType())) {
            throw new PermanentMessageException(
                "Invalid invoice event contract");
        }
    }
}
~~~

**What to test:**

1. Valid event inserts the exact row with right `tenant_id` and `total_amount`.
2. Re-emitting the same `eventId` does not increment `applied_count`.
3. If the second SQL statement throws, the transaction rolls back the marker from the first SQL statement; retries can still succeed.
4. Two concurrent consumers processing the same `eventId` do not increment the counter twice; DB unique constraint provides real protection.
5. Validation errors happen before mutations and are classified permanent for DLT routing.
6. An event with a new `eventId` but existing `invoiceId` is a **new event**; the sample handler increments the counter, whereas real systems must check event type/version to prevent state regression.

Some systems require **serializable isolation**, optimistic locking, aggregate versions, or explicit row locks to guard ordered event types. Deduplicating by `eventId` does not automatically guarantee ordering.

## 10. Listener Errors and Deserialization Errors Happen in Two Different Places

### Case A: Receive String, Parse JSON Inside the Listener

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class InvoiceEventsListener {
    private final ObjectMapper mapper;
    private final InvoiceProjectionHandler handler;

    InvoiceEventsListener(
            ObjectMapper mapper,
            InvoiceProjectionHandler handler) {
        this.mapper = mapper;
        this.handler = handler;
    }

    @KafkaListener(
        topics = "${app.events.topic}",
        groupId = "${app.events.group-id}"
    )
    public void consume(ConsumerRecord<String, String> record) {
        InvoiceIssuedEvent event;
        try {
            event = mapper.readValue(
                    record.value(), InvoiceIssuedEvent.class);
        } catch (JsonProcessingException e) {
            throw new PermanentMessageException(
                    "Event JSON cannot be parsed", e);
        }

        // Guard against payload mismatching metadata/key.
        if (event == null
                || event.invoiceId() == null
                || !event.invoiceId().toString()
                        .equals(record.key())) {
            throw new PermanentMessageException(
                    "Invoice key mismatch");
        }

        // Handler is another Spring bean: @Transactional runs via proxy.
        handler.apply(event);
    }
}
~~~

With `StringDeserializer`, the broker record is deserialized into a `String`, so bad JSON throws **inside the listener** and flows through the error handler. This is a clean approach for poison-JSON tests.

### Case B: `JsonDeserializer` Fails Before the Listener Is Invoked

If the consumer's value deserializer is configured as `JsonDeserializer<InvoiceIssuedEvent>`, malformed JSON can throw a deserialization exception **during Kafka client `poll()`**, before Spring Kafka invokes `@KafkaListener`. A `try/catch` inside the listener **cannot catch it**; the container can stall on the same offset if error handling lacks deserialization-failure support.

Spring Kafka provides `ErrorHandlingDeserializer` to wrap delegate deserializer exceptions and attach error details as headers that the listener container/error handler can process.

Illustrative configuration guide:

~~~yaml
spring:
  kafka:
    consumer:
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
      properties:
        spring.deserializer.value.delegate.class: org.springframework.kafka.support.serializer.JsonDeserializer
        spring.json.value.default.type: com.example.messaging.InvoiceIssuedEvent
        spring.json.trusted.packages: com.example.messaging
~~~

In a real app, adjust `com.example.messaging.InvoiceIssuedEvent` and trusted packages to your project's packages; never leave `spring.json.trusted.packages: "*"` open unconditionally. With typed deserializers, the error handler must configure a DLT producer supporting **raw `byte[]`** (for records failing deserialization) as well as valid DTOs/values if routing both to DLT; do not assume `KafkaTemplate<String,String>` can emit every failure payload.

**Rule:** Determine whether errors occur **before the listener or inside the listener**, pick matching deserializer/error-handler/DLT-serializer settings, and write tests that actually send **raw malformed bytes** from a producer.

## 11. Spring Kafka `DefaultErrorHandler`: Bounded Blocking Retries

Example for the String-payload listener in section 10A:

~~~java
import org.apache.kafka.common.TopicPartition;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.listener.DefaultErrorHandler;
import org.springframework.kafka.listener.DeadLetterPublishingRecoverer;
import org.springframework.util.backoff.FixedBackOff;

@Configuration
class InvoiceKafkaFailureConfiguration {

    @Bean
    DefaultErrorHandler defaultErrorHandler(
            KafkaTemplate<String, String> template) {

        var recoverer = new DeadLetterPublishingRecoverer(
                template,
                (record, exception) -> new TopicPartition(
                    record.topic() + ".DLT",
                    record.partition()));

        // Initial attempt + at most 2 retries; 200 ms backoff each.
        var handler = new DefaultErrorHandler(
                recoverer,
                new FixedBackOff(200L, 2L));

        // Poison/invalid contracts are quarantined immediately.
        handler.addNotRetryableExceptions(
                PermanentMessageException.class);

        return handler;
    }
}
~~~

**Expected behavior:**

- Valid event: listener/handler succeeds → database commits → container manages offset/ack progress per config.
- `PermanentMessageException`: does not retry twice; recoverer publishes the original record to `topic + ".DLT"`.
- Transient exception (e.g., `DataAccessResourceFailureException`): error handler retries within budget; once exhausted → publishes to DLT.
- DLT publisher fails: **never treat the message as recovered**. Configure and test recoverer error handling, offset/ack behavior, and alerts per your real Spring Kafka version.

### Why Specify an Explicit Destination?

`DeadLetterPublishingRecoverer` has default naming/partition policies depending on version and configuration. Here, the destination is `invoices.events.DLT` and **preserves the source partition**. Therefore, the DLT must have **at least as many partitions** as the main topic. Otherwise, DLT publishing can fail with "invalid partition" and break recovery.

To pick partitions automatically, use `new TopicPartition(dltTopic, -1)` per the recoverer API; the record is then routed by the producer's partitioner without guaranteeing the original partition. Choose intentionally per ordering/forensics contract.

### Do Not Rely on Exception Message Strings

`DefaultErrorHandler` wraps exceptions in some cases; specific Spring Kafka versions inspect causes and maintain built-in fatal exception lists. Tests must prove actual policy on the container/broker versions in use. Never compare literal `"Connection refused"` strings or stack traces to classify permanent vs transient errors.

## 12. Listener, Producer, and Topic Configuration

Example application properties:

~~~yaml
app:
  events:
    topic: invoices.events
    group-id: reporting-projection

spring:
  kafka:
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
      acks: all
    consumer:
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      auto-offset-reset: earliest
      enable-auto-commit: false
    listener:
      ack-mode: record
~~~

`enable-auto-commit=false` hands progress management to the listener container. `ack-mode: record` lets the container manage progress per record and error-handler policy, yet **does not make offset commits and DB commits atomic**. Tests must verify DB transaction commits, redelivery behavior, and runtime DLT recovery.

Create main topic and DLT with matching partition counts:

~~~java
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.TopicBuilder;

@Configuration
class InvoiceTopicConfiguration {
    @Bean
    NewTopic invoiceEvents(
            @Value("${app.events.topic}") String name) {
        return TopicBuilder.name(name)
                .partitions(3)
                .replicas(1)
                .build();
    }

    @Bean
    NewTopic invoiceEventsDlt(
            @Value("${app.events.topic}") String name) {
        return TopicBuilder.name(name + ".DLT")
                .partitions(3)
                .replicas(1)
                .build();
    }
}
~~~

Production must choose replication factor, `min.insync.replicas`, ACLs, retention, and partition counts per infrastructure; single-broker test containers normally support only replication factor 1. When topic auto-creation is disabled, environment migrations/provisioning must pre-create both main and DLT topics.

## 13. What Is a DLT and What Information Does It Preserve?

A DLT/DLQ stores messages **that cannot be processed under current policy**, usually alongside error metadata. It lets the system keep processing subsequent records on the main topic while preserving forensic evidence for operators.

A DLT record can include:

- **Original key** and original raw payload; never turn invalid JSON into a fake valid object.
- **Original topic/partition/offset** if the recoverer attaches metadata headers.
- **Exception class/type** and constrained/sanitized stack trace or message.
- **Timestamp**, consumer/group/retry metadata per config.
- **Correlation/event ID** when parseable; if the payload is broken, rely on a unique key to locate the record.
- **Schema version** if part of the contract.

Specific header names like `kafka_dlt-original-topic` and `kafka_dlt-exception-fqcn` can vary across library versions/frameworks; never hardcode header names or expose sensitive data in public APIs without verifying your actual library and configuration. In tests, prefer verifying **topic, key, value, and original routing metadata** rather than full stack traces.

**A DLT is not an end-client endpoint.** It needs strict access control, retention, encryption/PII policies, and operational handling flows. Never publish sensitive messages to a DLT/topic lacking appropriate ACLs.

## 14. Offsets, Acknowledgments, and Crash Windows

~~~mermaid
sequenceDiagram
    participant K as Kafka broker
    participant C as Consumer
    participant D as PostgreSQL
    participant L as Dead-letter topic
    K->>C: Deliver record at offset N
    C->>D: BEGIN + apply eventId
    D-->>C: COMMIT
    Note over C,K: Crash here may cause record redelivery
    C-->>K: Commit offset N+1
    opt Consumer fails before DB commit
        C->>C: Retry or recover
        C->>L: Publish failed record
        L-->>C: DLT ack
        C-->>K: Progress per recovery policy
    end
~~~

Cases:

| Event Sequence | Consequence | Safeguard |
|---|---|---|
| DB commit → crash before offset commit | Record may be redelivered | Processed marker / idempotent effect |
| Offset commit → crash before DB commit | Lost effect unless redelivered | Avoid acking before business commit |
| DLT publish succeeds → crash before offset progress | Same record may enter DLT again | Idempotent DLT handling by original identity |
| DLT publish fails → offset skipped wrongly | Message risks being lost | Never treat recovery as success; test failover/alerts |
| Consumer restarts after outbox/DB schema change | Replaying old events may fail to parse | Compatibility/replay tests |

In Kafka, committing offsets usually records the **next offset to read**, not record deletion. Another consumer group can still reread older offsets within retention. Never expect a Kafka broker to provide atomicity with a JDBC transaction unless an explicit coordination protocol is built.

## 15. Retries and Idempotency with External Side Effects

If a consumer sends emails, books shipments, or calls a payment API, retrying after a timeout can produce duplicate actions.

Example:

1. Consumer calls `POST /payments`.
2. Payment provider charges successfully.
3. Response is lost due to timeout.
4. Consumer retries the message.
5. If resending without an idempotency key, the customer can be charged twice.

**Safer design:**

- Use `eventId` or a stable business operation ID as the idempotency key when the provider supports it.
- Record business/attempt state and reconciliation policies.
- Never equate "sent the request" with "provider definitely hasn't processed it".
- To call APIs after DB commit, use an outbox/saga rather than holding a DB transaction open across slow network calls.
- Test with WireMock/MockWebServer: inject controlled failures, verify the idempotency key header, check attempt counts, and ensure no duplicate "success" action occurs.

Consumer idempotency in the **DB** does not automatically protect HTTP side effects if the HTTP call runs before the DB marker commits. Every external system needs its own idempotency or compensation/reconciliation strategy.

## 16. When Should `@RetryableTopic` Be Used?

Spring Kafka provides non-blocking retry support routing records to delayed retry topics. Illustrative example:

~~~java
import org.springframework.kafka.annotation.DltHandler;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.annotation.RetryableTopic;
import org.springframework.retry.annotation.Backoff;

@RetryableTopic(
    attempts = "4",
    backoff = @Backoff(delay = 1_000, multiplier = 2.0),
    include = {TransientProjectionException.class},
    exclude = {PermanentMessageException.class},
    dltTopicSuffix = ".DLT"
)
@KafkaListener(topics = "${app.events.topic}",
               groupId = "${app.events.group-id}")
public void listenWithRetryTopic(String payload) {
    // Parse, validate, and apply in service.
}

@DltHandler
public void handleDlt(String payload) {
    // Quarantine/alert; do not treat business operation as complete.
}
~~~

**This is an alternative pattern; do not combine it blindly with `DefaultErrorHandler` on the same listener.** APIs/configuration and how Spring Kafka creates retry/DLT topics vary by version. Verify exact annotation support, partition/topic naming, `@DltHandler` signature, listener container factory, and behavior for non-retryable records. `TransientProjectionException` is an illustrative application exception type, not a built-in Spring class.

Non-blocking retries do not necessarily preserve strict ordering for events sharing a key. If an invoice has `issued → paid → cancelled`, test the case where an earlier event moves to a retry topic while a later event processes first. You may need a version-based state machine, per-aggregate queues, or blocking retries.

## 17. Kafka Testcontainers and PostgreSQL Testcontainers

Target integration test configuration: run **real broker + real database**, without mocking `KafkaTemplate`/`InvoiceProjectionHandler` in full integration cases.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class InvoiceMessagingIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static KafkaContainer kafka = new KafkaContainer(
        DockerImageName.parse("apache/kafka-native:3.8.0"));

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers",
                kafka::getBootstrapServers);
        registry.add("app.events.topic",
                () -> "invoices.events.it");
        registry.add("app.events.group-id",
                () -> "invoice-projection-it");
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired org.springframework.kafka.core.KafkaTemplate<String,String>
            kafkaTemplate;

    // @Test methods in later sections go inside this class.
}
~~~

**Run prerequisites:** Java 17+, compatible Spring Boot/Spring Kafka versions, PostgreSQL driver, Flyway/Liquibase migrations, Spring Boot Testcontainers, Testcontainers Kafka/PostgreSQL/JUnit, Awaitility, and Docker/container runtime. `@ServiceConnection` for PostgreSQL requires Spring Boot 3.1+. The `org.testcontainers.kafka.KafkaContainer` namespace requires a newer Testcontainers version supporting native Kafka images; older projects use different namespaces/image classes. Never mix examples across two major versions without checking compatibility.

For the tests below, the application must include the beans/topic configs/serializers from earlier sections, and Hibernate if used must run migration-first (`ddl-auto=validate`). Some snippets sit in separate classes to keep lifecycles distinct; they are configuration building blocks to assemble in a sample project rather than a single standalone copy-paste program.

## 18. Sending a Real Message and Observing DB Side Effects

Test pattern using a Spring Kafka producer and Awaitility:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

@Autowired ObjectMapper mapper;

@Test
void validMessageCommitsProjectionAndMarker() throws Exception {
    UUID invoiceId = UUID.randomUUID();
    UUID eventId = UUID.randomUUID();

    InvoiceIssuedEvent event = new InvoiceIssuedEvent(
            eventId, "invoice.issued", 1,
            invoiceId, "tenant-a",
            new BigDecimal("149.90"), Instant.now());

    String json = mapper.writeValueAsString(event);
    kafkaTemplate.send(
            "invoices.events.it",
            invoiceId.toString(), json)
        .get(10, TimeUnit.SECONDS);

    await().atMost(Duration.ofSeconds(15))
        .untilAsserted(() -> {
            var row = jdbc.queryForMap("""
                SELECT tenant_id, total_amount, applied_count
                FROM invoice_projection
                WHERE invoice_id = ?
                """, invoiceId);

            assertThat(row.get("tenant_id")).isEqualTo("tenant-a");
            assertThat((BigDecimal) row.get("total_amount"))
                .isEqualByComparingTo("149.90");
            assertThat(((Number) row.get("applied_count")).intValue())
                .isEqualTo(1);

            Integer processed = jdbc.queryForObject("""
                SELECT COUNT(*) FROM processed_invoice_events
                WHERE consumer_name = ? AND event_id = ?
                """, Integer.class,
                "invoice-projection-v1", eventId);
            assertThat(processed).isEqualTo(1);
        });
}
~~~

This test proves the listener received the event over Kafka and the DB projection/marker committed. It **does not** automatically prove durable consumer offset commit or that retry/DLT executed. For retry tests, add fault injection and observe attempt counts.

**Be careful with cleanup:** This test commits rows from the listener thread. Any transaction on the test method does not automatically roll back those rows. Use per-test invoice IDs, explicit cleanup in a separate transaction, or dedicated databases/schemas—never `deleteAll()` in shared environments.

## 19. Testing Poison JSON → DLT Without Touching the Business DB

Reliable verification steps:

1. Start broker and main topic + DLT.
2. Use a **dedicated observer consumer group** subscribed to the DLT and wait for partition assignment.
3. Send raw malformed JSON to the main topic with a unique key.
4. Poll the DLT with a deadline; filter by the test's key or correlation ID.
5. Assert the DLT holds the raw payload and (if per policy) original topic metadata.
6. Assert no success projection/processed marker was written.
7. Send a valid event afterward and prove the listener keeps processing.

Helper creating an observer consumer:

~~~java
import java.util.Properties;
import java.util.UUID;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

static KafkaConsumer<String, String> newObserver(
        String bootstrapServers) {
    Properties props = new Properties();
    props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            bootstrapServers);
    props.put(ConsumerConfig.GROUP_ID_CONFIG,
            "dlt-observer-" + UUID.randomUUID());
    props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
    props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class);
    props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class);

    return new KafkaConsumer<>(props);
}
~~~

Test with the observer running on the JUnit thread (`KafkaConsumer` is not thread-safe):

~~~java
import java.time.Duration;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import org.apache.kafka.clients.consumer.ConsumerRecord;

@Test
void malformedJsonIsQuarantinedInDlt() throws Exception {
    String uniqueKey = UUID.randomUUID().toString();
    String raw = "{\"eventId\":\"not-a-uuid\",\"broken\":";

    try (var observer = newObserver(kafka.getBootstrapServers())) {
        observer.subscribe(List.of("invoices.events.it.DLT"));

        // poll() performs group join/assignment.
        await().atMost(Duration.ofSeconds(10))
            .until(() -> {
                observer.poll(Duration.ofMillis(100));
                return !observer.assignment().isEmpty();
            });

        kafkaTemplate.send(
            "invoices.events.it", uniqueKey, raw)
            .get(10, TimeUnit.SECONDS);

        AtomicReference<ConsumerRecord<String, String>> found =
            new AtomicReference<>();

        await().atMost(Duration.ofSeconds(15))
            .until(() -> {
                for (var record :
                        observer.poll(Duration.ofMillis(200))) {
                    if (uniqueKey.equals(record.key())) {
                        found.set(record);
                    }
                }
                return found.get() != null;
            });

        assertThat(found.get()).isNotNull();
        assertThat(found.get().value()).isEqualTo(raw);
        assertThat(found.get().topic())
            .isEqualTo("invoices.events.it.DLT");
    }

    // You can also verify no marker/projection exists; since the broken
    // payload lacks a valid invoiceId, use test-specific keys/metadata
    // or instrumentation to rule out any success side effects.
}
~~~

If the test suite emits multiple events, never assert "DLT has only 1 record" on a shared topic; filter by unique key. A dedicated observer group avoids competing for partitions with the main listener. Bounded polling avoids arbitrary `Thread.sleep`.

### When a Message Fails Deserialization Before the Listener

The test above with `StringDeserializer` causes malformed JSON to throw inside the listener. If your project uses `ErrorHandlingDeserializer` with typed values, write a **dedicated raw-bytes test** and verify the DLT producer serializer can emit raw payloads. Never reuse a `StringDeserializer` test and claim it covers Kafka deserializer-level failures.

## 20. Transient Retries: Measure Attempts, Not Just Final State

A test that simulates a dependency returning 503 or a temporary DB fault and sees the projection appear **does not automatically prove the right number of retries ran**. The first request might have succeeded, the test might have read an old fixture, or the handler might have retried endlessly.

Design **controlled fault injection**:

- Use a test-only bean/adapter `InvoiceProcessingGate` called **before DB mutations**, keyed by `eventId → number of times to fail`.
- Fail only the test's own `eventId`. Never use a global boolean that breaks concurrent tests.
- For that specific event, fail twice with `TransientProjectionException` (runtime), and succeed on the third try.
- Use a thread-safe `ConcurrentHashMap<UUID, AtomicInteger>` because the listener runs on a Kafka container thread.
- After the handler writes the projection, verify attempt counter = 3 and `applied_count = 1`.
- Clear fault-injection state in `@AfterEach` so new events are unaffected.

Gate pseudo-API:

~~~java
interface InvoiceProcessingGate {
    void beforeApply(UUID eventId);
}

class TransientProjectionException extends RuntimeException {
    TransientProjectionException(String message) {
        super(message);
    }
}

// Test-only gate: setFailures(eventId, 2)
// beforeApply(eventId) attempts 1, 2 -> throw TransientProjectionException
// before DB mutation; attempt 3 -> return normally.
~~~

Inject the gate via constructor into `InvoiceProjectionHandler` and supply a NOOP bean in production. Tests verify the handler was invoked and exceptions actually threw; do not mock the Kafka listener or repository in this test group.

### Retries Exhausted

`FixedBackOff(200L, 2L)` allows 1 initial attempt and 2 retries for retryable exceptions. If the gate keeps throwing across all attempts:

1. DLT must receive the fixture's original event.
2. Zero processed markers or success projections exist.
3. Instrumentation records attempts matching policy.
4. Consumer can process the next valid record after recovery.
5. If DLT publishing fails, tests must never treat the record as processed successfully.

Exact attempt counts can be affected by rebalances/restarts/container restarts and how the framework initializes delivery attempts; keep test conditions stable and measure at the handler boundary rather than guessing from broker message counts.

## 21. Consumer Redelivery, Replay, and Verifying Idempotency

Send the **same `eventId`** twice through real Kafka:

~~~java
@Test
void duplicateEventDoesNotApplyBusinessEffectTwice()
        throws Exception {
    UUID invoiceId = UUID.randomUUID();
    UUID eventId = UUID.randomUUID();

    InvoiceIssuedEvent event = new InvoiceIssuedEvent(
            eventId, "invoice.issued", 1,
            invoiceId, "tenant-a",
            new BigDecimal("10.00"), Instant.now());

    String json = mapper.writeValueAsString(event);

    kafkaTemplate.send(
        "invoices.events.it", invoiceId.toString(), json)
        .get(10, TimeUnit.SECONDS);

    await().atMost(Duration.ofSeconds(15))
        .untilAsserted(() -> assertThat(
            jdbc.queryForObject("""
                SELECT applied_count FROM invoice_projection
                WHERE invoice_id = ?
                """, Integer.class, invoiceId)).isEqualTo(1));

    kafkaTemplate.send(
        "invoices.events.it", invoiceId.toString(), json)
        .get(10, TimeUnit.SECONDS);

    // A test-only signal is required to prove the second delivery was
    // observed by the consumer before concluding deduplication works.
    // Use an attempt probe or controlled restart/replay.

    // After that signal:
    assertThat(jdbc.queryForObject("""
        SELECT applied_count FROM invoice_projection
        WHERE invoice_id = ?
        """, Integer.class, invoiceId)).isEqualTo(1);
}
~~~

**False-positive warning:** Asserting `applied_count == 1` right after the second send can finish **before the consumer receives the second record**. You need a barrier/attempt probe/offset observation proving the duplicate branch executed. Producer future completion only proves broker ack, not that the consumer processed the second delivery.

### `eventId` and Business Operation ID

If the producer generates a **new `eventId`** when retrying the same business command, `eventId` deduplication will not block the duplicate command. Add a command idempotency key (e.g., invoice issuance request ID) or business uniqueness constraint. Tests must distinguish **replaying the same event** from **two distinct events carrying the same business intent**.

## 22. Never Turn the DLT into an Infinite Loop

An anti-pattern:

~~~text
Main → DLT → DLT consumer auto-republishes to Main
  ↑                                            |
  └────────────────── forever ─────────────────┘
~~~

Without conditional checks, the same poison message can cycle endlessly and trigger a retry storm.

Safe redrive workflow:

1. **Detection:** alert on DLT rate, oldest age, and affected tenants/aggregates.
2. **Classification:** malformed JSON, new version, credential error, missing reference data, code bug.
3. **Decision:** discard with audit per policy, backfill data, fix producer/consumer, or redrive once root cause is fixed.
4. **Preserve identity:** retain `eventId`, `invoiceId`, key, tenant, and source metadata; add controlled redrive ID/attempt headers.
5. **Limits:** batch size, rate, max redrive attempts, feature flags, and manual approval for sensitive data.
6. **Choose destination:** main topic, a recovery topic, or a specialized consumer depending on ordering and offset needs.
7. **Verify:** confirm projection/business effect and processed marker after redrive.
8. **Close loop:** record outcome in audit ticket; retain evidence until retention policy allows deletion.

A schema-invalid message without fixing producer or consumer **remains invalid after redrive**. DLT does not replace schema evolution planning.

## 23. RabbitMQ: Same Principles, Different Ack/Routing from Kafka

With RabbitMQ, you can use:

- Exchanges and routing keys delivering messages to queues.
- Manual consumer ack/nack.
- DLX (dead-letter exchange) and DLQ (dead-letter queue).
- Retries via TTL + dead-letter routing or delayed-message plugins/policies depending on the system.

~~~mermaid
flowchart LR
    P["Publisher"] --> E["Main exchange"]
    E --> Q["Main queue"]
    Q --> C["Consumer"]
    C -->|Successful ack| OK["Business effect"]
    C -->|Nack/reject, dead-letter| DLX["DLX"]
    DLX --> D["DLQ"]
    D -->|Controlled redrive| E
~~~

| Risk | Kafka | RabbitMQ |
|---|---|---|
| Retry policy | Error handler, seek/backoff, retry topics | Requeue, retry queue/TTL/delayed routing |
| Progress | Consumer group offsets | Delivery ack/nack |
| Dead-letter | DLT by convention/producer topic | DLX/DLQ via policy/binding |
| Poison loop | Main/retry topics cycling infinitely | Requeue/DLX infinite loop |
| Ordering | Within a Kafka partition | Queue ordering affected by concurrency/requeue |
| What to test | Topic, partition, offset, DLT | Binding, routing, ack/nack, TTL, DLQ |

Never use unbounded `basicNack(requeue=true)` to handle permanent JSON errors. In AMQP, configure explicit dead-letter routing, track redelivery counts, and enforce stop criteria. Integration tests use RabbitMQ Testcontainers when production actually runs RabbitMQ; do not extrapolate its behavior from Kafka examples.

## 24. Observability, Metrics, and Security for Retries/DLT

In production, brokers stay healthy while large volumes of events silently get quarantined if metrics/alerts are missing.

Signals to track:

- `consumer_attempts` / retry count by low-cardinality error group.
- DLT arrival rate, DLT backlog/oldest record age.
- Consumer group lag, max poll interval/rebalances.
- Transient failures recovered after retry vs retries exhausted.
- Latency from `occurredAt` to business projection commit.
- Duplicate `eventId`s skipped.
- Schema/validation failure rate by whitelisted `schemaVersion` or event type.
- Failures when the DLT producer itself fails to publish.
- External API timeouts/rate limiting when consumers call dependencies.

Never put `eventId`, `invoiceId`, emails, or raw exception messages into **metric labels**, due to high cardinality and data-exposure risks. Keep such IDs in structured logs/traces with appropriate permissions, retention, and redaction.

### DLT Data Is Sensitive

DLT messages may contain full payloads, exception classes, request headers, and producer metadata. Enforce ACLs, encryption, retention, masking, auditing, and redrive permissions. Never write tokens/secrets into Kafka headers; never expose DLT dashboards publicly to every user.

## 25. Scenarios That Easily Produce False-Green Tests

| Anti-Pattern | Why It Is Wrong | Right Way to Test |
|---|---|---|
| Mock `KafkaTemplate.send` and call it integration | Skips broker/topic/serializer | Kafka Testcontainers + observer consumer |
| Call `listener.consume(json)` directly | Bypasses container/deserializer/offset/DLT | Publish record to real Kafka |
| `Thread.sleep(1000)` before asserting | Flaky, machine-speed dependent | Bounded Awaitility/poll on DB/DLT state |
| Assert DLT has only 1 record topic-wide | Topic has old/other-test data | Filter by unique key/event ID/test namespace |
| Assert DB count after duplicate send without awaiting second delivery | Async false positive | Attempt probe/barrier or offset observation |
| `@Transactional` test seeds parent row | Consumer thread cannot see uncommitted row | Commit fixtures before publishing |
| Use same group for observer and listener | Competes for partitions, starving listener | Dedicated observer group |
| Use same topic/group for parallel tests | Mixed offsets, rebalances | Topic/group namespaces, disable parallel or isolate broker |
| Retry every exception infinitely | Poison blocks partition and floods DLT | Classifier + finite attempts |
| Test DLT with malformed JSON when listener takes typed value failing before method | Does not test handler at the right point | `ErrorHandlingDeserializer` + raw payload test |
| DLT serializer cannot handle raw bytes | Recovery fails despite right handler config | DLT producer/serializer matching actual value type |
| Ack offset before DB commit | Lost effects on crash | Commit DB before progress, idempotency |
| DLT publish fails yet offset commits | Lost events | Test recovery error paths |
| Redrive changes `eventId` | Deduplication stops protecting | Keep identity, add separate redrive metadata |

## 26. Minimum Integration Test Matrix

| Fixture | Expected Retry | Expected DLT | Expected DB |
|---|---|---|---|
| Valid invoice v1 | None | None | One projection + marker |
| Same `eventId` resent | No business reprocessing | None | `applied_count=1` |
| Malformed JSON | None per policy | One record keeping raw body | No projection written |
| Unsupported `schemaVersion` | None | DLT with version metadata | No projection written |
| Negative amount/blank tenant | None | DLT/quarantine | No marker written |
| DB connection fails 1 attempt then recovers | Brief retry | None | One business effect |
| DB fails continuously until budget exhausted | Finite attempts | DLT | No half-written marker |
| DLT broker/publisher fails | Recovery must report error | Cannot pretend success | Never drop event |
| Downstream HTTP `503` then `200` | Retry per policy | None if recovered | No duplicate external action |
| Timeout after external side effect | Never blind-retry | Per reconciliation policy | Protected by idempotency key |
| Consumer restarts after DB commit/uncommitted offset | Redelivery possible | Unneeded if deduped | One effect |
| Two events same invoice, version 1 then 2 | Per ordering policy | None if valid | Latest projection version |
| New producer event, old consumer | Per compatibility policy | DLT if unsupported | No mis-deserialization |
| Cross-tenant/wrong key | Permanent/security rejection | Quarantine | No leaked or mixed data |
| Replay from DLT after bug fix | No infinite loop | Redrive audit | Applied exactly once |

Split test groups by boundary (serializer, producer/broker, consumer/DB, retry/DLT, full journey) so every failure points to a clear root cause. Tests with heavy broker/container costs can live in a separate suite without dropping high-risk failure modes.

## 27. Hands-On Exercise

**Scenario:** Billing Service emits `InvoiceIssuedEvent` to Kafka. Reporting Service consumes it and stores `invoice_projection` and `processed_invoice_events` in PostgreSQL. The system must retry transient DB errors and route invalid or retry-exhausted messages to a DLT.

Implement:

1. Define the event contract from section 7 and PostgreSQL migrations from section 8.
2. Configure main topic `invoices.events.it` and DLT `invoices.events.it.DLT` with equal partition counts.
3. Implement a listener using `StringDeserializer`, parsing JSON inside the listener and throwing `PermanentMessageException` for malformed/invalid events.
4. Implement a `@Transactional` handler writing processed marker + projection atomically; duplicate `eventId` must not increment `applied_count`.
5. Configure `DefaultErrorHandler` with finite backoff/retries, non-retryable classifier, and `DeadLetterPublishingRecoverer` with explicit DLT routing.
6. Use Kafka and PostgreSQL Testcontainers; emit real events via `KafkaTemplate`.
7. Write a happy-path test using Awaitility to await projection, checking tenant/amount/marker.
8. Write a dedicated DLT observer group, send raw malformed JSON, assert DLT key/value, and confirm zero business side effects.
9. Design a test-only fault gate per `eventId`, failing twice before succeeding; assert attempts and single projection application.
10. Have the fault gate fail until the retry budget exhausts; assert DLT contains the event and zero half-written markers/projections exist.
11. Send a duplicate `eventId`, use a probe to confirm the second delivery was observed, and assert idempotent effects.
12. Test unsupported `schemaVersion`, key mismatch, blank tenant ID, and unknown event types; each must classify properly.
13. If using `@RetryableTopic` instead of blocking retries, test ordering when two records for the same invoice travel different topics.
14. Document the DLT redrive process after fixing data/code; preserve `eventId` and limit max redrive attempts.
15. Run the suite repeatedly with isolated test topics/groups/IDs, database cleanup, and bounded wait times.

**Completion criteria:** Tests prove records traversed a **real broker**, transient retries are bounded, permanent messages reach the right DLT, DLT records keep identity/payload needed for recovery, and **the database never records false success state**. Duplicate deliveries create no duplicate effects; failure recovery is observed rather than skipped.

## 28. Pre-Review Checklist

| Question | Expected Evidence |
|---|---|
| Are transient and permanent errors distinguished? | Classifier table + tests per category |
| Are retry budgets clear on attempts/backoff/deadline? | Config and attempt probe |
| Are infinite poison-message retries prevented? | Invalid JSON/version → DLT |
| Do errors happen before or inside the listener? | String parsing or properly configured `ErrorHandlingDeserializer` |
| Does the DLT topic exist with matching partitions/serializer? | `NewTopic` + observer test |
| Are DLT publish failures handled? | No false progress commits when recovery fails |
| Are raw payloads, keys, and diagnostic metadata preserved? | DLT consumer assertion |
| Are duplicate business effects prevented? | Processed marker and idempotent DB transaction |
| Is the DB-commit-before-offset crash window tested? | Redelivery/replay test |
| Are DB transactions and Kafka acks distinguished? | Assert both data state and offset/retry policy |
| Is external HTTP idempotency tested when used? | Idempotency key + WireMock |
| Do non-blocking retries preserve or violate ordering? | Same-key version/order test |
| Is there a redrive process preventing infinite loops? | Audit, approval, limits, preserve `eventId` |
| Are DLT/lag/retry metrics and alerts in place? | Observability contract and operations |
| Are sensitive data leaks in DLT/logs prevented? | ACLs, retention, redaction |
| Are real Kafka/PostgreSQL used in integration tests? | Testcontainers + Spring TestContext |
| Do async tests use bounded waits? | Awaitility/`consumer.poll` with deadlines |
| Are fixtures and consumer groups isolated? | UUIDs, dedicated observer group, cleanup |
| Are retry/DLT tests separated from happy paths? | Focused tests with clear targets |
| Are unverified gaps stated clearly? | Never infer exactly-once outside DB/Kafka scope |

**Key Takeaway:** Retries protect against **recoverable errors**; DLTs protect against **messages unprocessable under current policy**; idempotency protects against **redelivered messages**. Integration tests must observe the right boundaries: what the broker received, how many times the listener attempted, whether the database committed or rolled back, what the DLT captured, and whether recovery succeeds without introducing erroneous side effects.
