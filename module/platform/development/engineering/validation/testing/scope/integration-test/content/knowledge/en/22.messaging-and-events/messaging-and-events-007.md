# Ordering, Partitions, and Execution-Order Limits

## 1. When Events Arrive in Order Yet the Final Data Is Still Wrong

A Spring Boot application receives a request to update an order's status. The service writes to PostgreSQL, and then an `OrderStatusChanged` event flows through Kafka to a consumer updating an aggregate table used for read APIs. Imagine three events:

~~~text
Order O-100:
  v1 = CREATED
  v2 = PAID
  v3 = SHIPPED
~~~

The broker may store them in exact `v1 → v2 → v3` order inside the same partition. However, a consumer receives `v1` and hands the work off to a thread pool; the `v1` job runs slower than the `v2` and `v3` jobs. Ultimately, the `v1` job overwrites `SHIPPED` back to `CREATED`. Kafka **did not violate log order**; the application lost **side-effect completion order**.

Another bug: a producer distributes all events for one order across two different partitions and expects consumers to synchronize across the whole topic. Kafka provides no global order across partitions. Tests checking only "all three messages received" easily pass green even though the projection table ends up in the wrong final state.

The lesson **"Ordering, Partitions, and Execution-Order Limits"** belongs to the **Messaging and Events** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. The module's goal is learning to design integration tests verifying real interactions across API, service, database, messaging, and external dependencies; using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to create stable test suites in CI.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **event creation order**, **DB commit order**, **broker append order**, **delivery order**, **processing order**, **offset commit order**, and **side-effect write order**.
2. Explain ordering boundaries within a Kafka partition, topic, and consumer group.
3. Choose an aggregate-based message key so related events land in one partition when partitioning remains stable.
4. Understand the effects of producer retries, idempotence, `max.in.flight.requests.per.connection`, and transactions on ordering.
5. Analyze listener concurrency, asynchronous handoffs, rebalances, failures, retries, and dead-letter topics.
6. Design outbox publishers, version/sequence guards, deduplication, and late-event handling mechanisms.
7. Write JUnit tests with Kafka and PostgreSQL Testcontainers to verify ordering at each layer rather than merely counting messages.
8. Build deterministic tests, isolated fixtures, cleanup, and parallel CI execution strategies.

## 2. Multiple Kinds of "Order" Need Explicit Descriptions

| Order | Determined by Which Component? | Question to Ask | Automatically Guaranteed by Kafka? |
| --- | --- | --- | --- |
| **Business sequence** | Aggregate/domain | Does the order transition `CREATED → PAID → SHIPPED`? | No |
| **Transaction commit order** | Database | Which of two updates commits first? | No |
| **Publish/append order** | Producer and broker | In what order are records appended to a partition? | Log order **within a partition** |
| **Delivery/read order** | Consumer fetch/poll | Which offsets does the consumer receive first? | By offset within a partition; no total order across partitions |
| **Start execution order** | Listener/executor | Which handler starts first? | No if the application parallelizes |
| **Completion order** | Business code/DB/network | Which side effect commits first? | No |
| **Offset commit order** | Consumer group | Which offset does the broker record as processed? | Does not prove DB side effects share the transaction |
| **External event order** | HTTP, Kafka, email, payment | Which impact does the partner receive first? | No universal guarantee |

Example:

~~~text
A partition has log:
  offset 41: Order O-100 / v1
  offset 42: Order O-100 / v2
  offset 43: Order O-100 / v3

Consumer poll receives in order 41, 42, 43.
Thread pool:
  v1 takes 400 ms
  v2 takes  80 ms
  v3 takes  20 ms

PostgreSQL commit order:
  v3 → v2 → v1

Final projection: v1 (WRONG).
~~~

Therefore, when hearing a requirement to "preserve right order", ask **order of what, within which key scope, up to which boundary, and how are errors handled?** Never interpret the requirement as a broker boolean `ordering=true`.

### Ordering Is Not Synonymous with Once-Only

- **Ordering:** events in the same logical stream are observed and/or applied in a defined happens-before relation.
- **At-least-once:** events may be redelivered, so duplicates are a normal condition to tolerate.
- **At-most-once:** events may be lost if offsets commit before side effects and a crash occurs.
- **Exactly-once:** requires stating the exact *scope*; Kafka transactions/Streams can provide specific semantics inside Kafka, whereas an HTTP POST, another database, or email does not automatically join the broker transaction.

A system can process events in the right append order while still seeing duplicates; or deduplicate well while still applying an older version after a newer version.

## 3. Kafka Log: Order Is Defined Within a Single Partition

A Kafka topic is split into one or more **partitions**. Each partition is an ordered log; the broker assigns a monotonically increasing **offset** per partition to appended records. Offsets are not topic-wide sequence numbers.

~~~mermaid
flowchart LR
    P["Producer"] --> TOPIC["orders.events"]
    TOPIC --> A["Partition 0"]
    TOPIC --> B["Partition 1"]
    TOPIC --> C["Partition 2"]
    A --> A1["offset 10: O-1/v1"]
    A --> A2["offset 11: O-1/v2"]
    B --> B1["offset 6: O-2/v1"]
    B --> B2["offset 7: O-2/v2"]
    C --> C1["offset 19: O-3/v1"]
~~~

Key facts to remember:

- `partition=0, offset=11` only has meaning within partition 0 of that topic.
- You cannot claim `partition 0 offset 11` occurred before `partition 1 offset 7` by comparing the two offset numbers.
- The broker stores an **append order** per partition; it does not understand business events v1/v2 or application-defined versions.
- Two independent producers sending for the same aggregate can race; broker order does not necessarily reflect "which user clicked first" or when source transactions committed.
- Producer success when the broker acks per policy does not mean a consumer finished processing or PostgreSQL projection committed.
- Consumers in **different groups** can be at completely different progress points while reading the same partition log.

### Ordering Guarantee Stated Accurately

An accurate statement:

> For records successfully appended to **the same Kafka partition**, Kafka stores and delivers them in that partition's offset order. An application wanting to preserve side-effect order must also have compatible consumer processing and failure policies.

An inaccurate statement:

> Kafka guarantees every event on a topic finishes processing in business order, even across retries, multiple partitions, multiple consumers, or external APIs.

## 4. Message Keys and Keeping Same-Aggregate Events Together

Suppose the business requirement is: **every event for an order must be processable in order version**, while two different orders can run in parallel.

Common strategy:

~~~text
topic: orders.events
message key: orderId
value: {
  "eventId": "...",
  "orderId": "O-100",
  "aggregateVersion": 3,
  "state": "SHIPPED"
}
~~~

When the Kafka producer uses a consistent default partitioner with stable key serialization and an unchanged partition count, identical byte keys normally map to the same partition.

~~~mermaid
flowchart TD
    A["orderId O-100"] --> K["Stable key serialization"]
    K --> H["Partitioner"]
    H --> P["Partition 1"]
    P --> V1["O-100 v1"]
    V1 --> V2["O-100 v2"]
    V2 --> V3["O-100 v3"]
    B["orderId O-200"] --> K2["Partitioner"]
    K2 --> P0["Partition 0 or 1"]
~~~

**Important:**

1. The key must be the **aggregate ID**, not a random `eventId`. Keying by `eventId` scatters events for the same order across multiple partitions.
2. Null keys can be distributed by separate strategies and do not guarantee same-order affinity.
3. Records with different keys **can still** share a partition due to hash collisions/bucket mapping; a partition is not a dedicated lock per order.
4. Changing key serialization, using a custom partitioner, or increasing partition counts can **shift existing keys to new partitions** on subsequent sends.
5. If the same order is published by two producer paths with different key encodings (e.g., `"0012"` and `"12"`), key affinity breaks.
6. Sharing a partition does not prove the producer emitted v1 before v2 in business sequence. You must protect emission order at the source.

### Increasing Partitions Can Break Historical Key Expectations

Suppose `hash(key) mod 4 = 1` before expanding a topic from 4 to 8 partitions. That key can move to a different partition when the count changes. Old v1/v2 events remain in partition 1, while new v3 lands in partition 5. A consumer group can read v3 and v2 concurrently, breaking business order.

Do not treat changing partition counts as a harmless performance tweak for topics with strict per-key ordering. Options include migrating to a new topic, policy-driven draining/dual-read phases, versioned explicit partition routing, or sufficiently strong downstream version guards. Test topology changes whenever the system supports this operationally.

### Key Affinity Also Has a Cost

A "hot" customer/order generating many events concentrates load on a single partition. If the workload must process every event for the same aggregate in strict order, that portion of load cannot be arbitrarily parallelized while preserving the guarantee. Choose partition counts and aggregate granularity based on real throughput—never switch to random `eventId` keys just to "balance better" at the cost of consistency.

## 5. Producer: Sending in Order Is Not Enough Under Wrong Retry Settings

Even when a producer calls:

~~~java
kafkaTemplate.send("orders.events", "O-100", "v1");
kafkaTemplate.send("orders.events", "O-100", "v2");
~~~

Two asynchronous `send` calls do not mean the consumer received them or the business handler finished. Distinguish send invocation, record append/ack, and downstream effects.

### 5.1. Retries Can Reorder Without an Idempotent Producer

A classic situation:

~~~text
Producer sends batch A (v1) to partition P.
Producer sends batch B (v2) to P while A is still in-flight.

A hits a retriable error.
Broker appends B successfully.
A retries and succeeds afterward.

Broker log may become: v2 → v1.
~~~

Kafka's **idempotent producer** uses producer IDs and sequence numbers to prevent duplicates from retries and maintain ordering within constraints supported by the Kafka client.

Settings commonly inspected:

~~~properties
spring.kafka.producer.acks=all
spring.kafka.producer.properties.enable.idempotence=true
spring.kafka.producer.properties.max.in.flight.requests.per.connection=5
spring.kafka.producer.properties.delivery.timeout.ms=120000
~~~

Notes:

- With idempotence, Kafka requires compatible settings such as `acks=all`, valid retries, and `max.in.flight.requests.per.connection` within Kafka's supported limit (commonly at most 5). Exact defaults depend on client version and configuration—**never infer solely from a snippet**.
- `acks=all` is an ack/durability policy, **not** consumer completion.
- Idempotence protects **a single producer session and its partitions** within the protocol scope; it does not automatically deduplicate two business events with different `eventId`s or two independent producer instances.
- Producer failures/restarts, split brains, or application retries of the same command still require application-level event IDs/versions/idempotency.
- Calling `.get()` on a send future only awaits the publish result; it does not prove DB commit order or downstream processing.
- Kafka producer transactions are scoped to Kafka/consumer offsets; PostgreSQL/HTTP side effects require separate mechanisms.

### 5.2. Options When Multiple Producers Update the Same Aggregate

If writer A and writer B both update one order, Kafka append order may not match the desired business state transition order. Solve this at the **source**:

- Use transactions/locking or optimistic concurrency control to issue strictly sequential `aggregateVersion` values.
- Ensure outbox events commit in the same transaction as the state change.
- Build a publisher strategy that does not invert events for the same aggregate.
- Consumers should not blindly trust "the record polled later", and should verify version/business transitions.
- Across multiple source systems, establish one sequence authority or merge protocol; a Kafka partition key does not create global business total order.

## 6. Consumer Group: One Owner per Partition, No Group-Wide Order

In a stable Kafka consumer group, each partition is normally assigned to **one consumer member** in the group at a time. If a topic has 3 partitions and a group has 5 consumer instances, at least 2 instances sit idle without partitions. Raising listener concurrency from 1 to 20 on a 3-partition topic cannot make 20 instances process **the same partition** concurrently in normal operation.

~~~mermaid
flowchart LR
    P0["Partition 0"] --> C0["Consumer A"]
    P1["Partition 1"] --> C1["Consumer B"]
    P2["Partition 2"] --> C2["Consumer C"]
    C0 --> DB[("PostgreSQL")]
    C1 --> DB
    C2 --> DB
~~~

**However:**

- Two partitions can be processed in parallel, and completion order among A/B/C is not guaranteed by the broker.
- One consumer member can own multiple partitions and poll records from several partitions; never assume all records in a poll batch share global ordering.
- Rebalances can revoke and reassign partitions; in-flight work, offset commits, and duplicates can arise across crashes/timeouts/ownership handoffs.
- If a listener offloads work to an executor and **returns success before the job finishes**, the Kafka container can advance/ack offsets before side effects commit.
- Across different consumer groups, the same event can be processed at completely different speeds; never assume cross-microservice timing alignment.

### Spring Kafka Concurrency

~~~properties
spring.kafka.listener.concurrency=3
spring.kafka.consumer.enable-auto-commit=false
spring.kafka.listener.ack-mode=record
spring.kafka.consumer.auto-offset-reset=earliest
~~~

With a matching listener container, `concurrency=3` can spawn up to 3 consumer threads, each handling its assigned partitions. `ack-mode=record` is one option committing after each record succeeds in the listener; committing offsets to Kafka may be async/sync per container config and **does not automatically sit inside the PostgreSQL transaction**.

Never describe `concurrency=3` as "each order gets 3 threads". Records from the same partition in a synchronous listener normally invoke sequentially on one consumer thread, while distinct partitions run concurrently.

## 7. Common Ordering Killer: Listener Handing Work to an Executor

Counterproductive example:

~~~java
@KafkaListener(topics = "orders.events", groupId = "orders-read-model")
void onEvent(OrderEvent event) {
    executor.submit(() -> projectionService.apply(event));
    // Returns from listener immediately even though DB update is unfinished.
}
~~~

If the listener container assumes the method succeeded upon return, offsets can be committed while workers are still running. Aside from losing events on process crashes, thread-pool jobs can finish out of order for the same aggregate.

Safe pattern for a straightforward consumer:

~~~java
@KafkaListener(
    topics = "orders.events",
    groupId = "orders-read-model"
)
public void onEvent(String payload) {
    OrderEvent event = objectMapper.readValue(
        payload, OrderEvent.class
    );
    projectionService.applySynchronously(event);
    // Returns only after the local DB transaction has completed.
}
~~~

The snippet above is a **design pattern**: `objectMapper` and `projectionService` are bean dependencies, parsing exceptions must go through a Spring Kafka error handler, and offset commit policies must be configured appropriately. Do not copy a method omitting checked-exception handling into a class and expect it to compile verbatim; a real implementation declares `throws`, maps errors, or uses a message converter.

If throughput forces parallelizing within a single partition, you need a **keyed/striped executor** or pipeline serializing per aggregate, combined with ack coordination, backpressure, error handling, and rebalance support. That is a dedicated architecture, not something `CompletableFuture.runAsync` can guarantee.

### Async Completion Rule

If event `v2` of the same order must wait for `v1`, the concurrency controller must enforce **completion/commit order**, not just starting `v1` first. Per-key ordered queues help, yet if `v1` fails, you need an explicit policy: block `v2`, retry `v1`, or handle absolute version/snapshot events that can safely supersede `v1`.

## 8. Failures/Retries/DLT: How Does One Failing Record Affect Ordering?

Suppose partition P holds:

~~~text
offset 100: order O-100 v1
offset 101: order O-100 v2
offset 102: order O-100 v3
~~~

The consumer fails while processing offset 101. Multiple policies exist:

| Policy | What Happens | Ordering Consequence |
| --- | --- | --- |
| **Blocking retry** | Holds/reseeks offset 101 before advancing to 102 | Can keep applying v2 before v3, but slows down the partition |
| **Non-blocking retry topic** | Moves v2 to a retry topic; main consumer advances to v3 | v3 may apply before v2; per-aggregate order no longer holds by default |
| **DLT after retry limit** | v2 goes to dead-letter; main topic moves to 102 | Creates a gap; replaying requires version and state policies |
| **Skip and commit** | Drops 101, proceeds to 102 | Easily loses business effects if v2 is a required delta |
| **Pause partition** | Pauses receiving more on that partition on error | Preserves boundary at the cost of throughput |
| **Quarantine aggregate** | Blocks only O-100, lets other keys advance | Requires complex queues/state and ack coordination |

Spring Kafka provides `DefaultErrorHandler`/retry mechanisms and `DeadLetterPublishingRecoverer`, yet **sending a record to a DLT does not mean the consumer applied all business transitions in order**. A DLT stores failures for follow-up, not proof of downstream data correctness.

### A Common Broken Example

~~~text
v1 SUCCESS → projection CREATED.
v2 FAIL, routed to retry topic.
v3 SUCCESS → projection SHIPPED.
v2 RETRY LATER → projection PAID.      (wrong if overwritten unconditionally)
~~~

This can be fixed with version-aware projections if events carry **full state snapshots** (v3 is newer, so v2 cannot regress it), whereas if events are `StockDecreasedBy(5)` or `MoneyDebited(100)`, v2 cannot be arbitrarily skipped. Correctness depends on event semantics.

### Policy Questions to Ask Before Choosing Retries

1. Do events represent *absolute state* or *cumulative deltas*?
2. Is there a contiguous `aggregateVersion`/sequence able to detect gaps?
3. Are side effects idempotent, and how are duplicates handled?
4. How long can a partition wait on one failing event?
5. During DLT/replays, is the old version still valid?
6. Are Kafka offset acks committed **after** PostgreSQL side effects succeed?
7. During consumer rebalances, how is in-flight work stopped or handed off?

## 9. Event Version, Idempotency, and Business Order

A record should carry metadata independent of Kafka offsets:

~~~json
{
  "eventId": "evt-7af8",
  "aggregateId": "order-O-100",
  "aggregateVersion": 3,
  "eventType": "OrderStateChanged",
  "state": "SHIPPED",
  "occurredAt": "2026-12-12T10:15:00Z",
  "schemaVersion": 1
}
~~~

Fields serve distinct purposes:

- `eventId`: deduplicates a **logical event** when the broker redelivers.
- `aggregateId`: grouping/partition key, ownership, and projection lookup.
- `aggregateVersion`: **logical change order** on an aggregate, issued sequentially inside transactions.
- `occurredAt`: domain timestamp, insufficient for ordering because clocks can skew or tie.
- `schemaVersion`: **payload contract** version, not business sequence.
- Kafka offset: partition append position, unsuitable as a business aggregate version.

### Full-State Events vs Delta Events

Full-state example:

~~~json
{"aggregateId":"O-100","aggregateVersion":3,"state":"SHIPPED"}
~~~

If a projection at v1 receives v3 before v2, it can jump directly to `SHIPPED` **if** the business contract specifies v3 carries all state needed for the projection. When v2 arrives late, ignore v2 via a version guard.

Delta example:

~~~json
{"aggregateId":"O-100","aggregateVersion":3,"stockDecreasedBy":2}
~~~

If the projection has not applied v2 yet, applying v3 immediately loses a delta. For delta events, you usually must wait for the next contiguous version, replay history, or build specialized accumulation + deduplication. Never blindly apply "last write wins" to money, inventory, or irreversible actions.

### Full-State Projection Update Table

| Current Projection | Incoming Event | Application Rule | Result |
| --- | --- | --- | --- |
| Absent | v1 CREATED | Insert | v1 CREATED |
| v1 CREATED | v2 PAID | Newer version | v2 PAID |
| v2 PAID | v2 PAID duplicate | Ignore/no-op | v2 PAID |
| v3 SHIPPED | v2 PAID late | Reject/no-op | v3 SHIPPED |
| v1 CREATED | v3 SHIPPED | Can apply if full snapshot | v3 SHIPPED |
| v1 CREATED | v3 delta | Cannot safely apply alone | Await gap/replay |

**Versions alone do not guarantee business correctness** if the source issues wrong versions, leaves unhandled gaps, or emits payloads insufficient to apply independently.

## 10. Transactional Outbox: Preserves Publish Intent, Not Every Order

An event-losing pattern:

~~~text
1. UPDATE orders in PostgreSQL.
2. COMMIT.
3. kafkaTemplate.send(...).
4. Process crashes before step 3.
→ DB changed, yet Kafka has no event.
~~~

Or the reverse:

~~~text
1. kafkaTemplate.send(...).
2. Kafka ack.
3. UPDATE orders.
4. PostgreSQL rolls back.
→ Downstream receives an event for an uncommitted change.
~~~

A **transactional outbox** puts domain changes and event rows inside the **same PostgreSQL transaction**:

~~~mermaid
flowchart LR
    API["OrderService"] --> TX["PostgreSQL transaction"]
    TX --> ORDER[("orders")]
    TX --> OUTBOX[("outbox_events")]
    OUTBOX --> PUB["Publisher or CDC"]
    PUB --> KAFKA[("Kafka orders.events")]
    KAFKA --> PROJ["Projection consumer"]
    PROJ --> READDB[("Read model PostgreSQL")]
~~~

What an outbox provides:

- If the DB rolls back, zero committed outbox events exist.
- If the DB commits, publish intent is durably persisted.
- Publishers can retry after crashes because outbox rows remain until marked/acked per policy.

However, an outbox **does not automatically guarantee**:

- Publishing to Kafka strictly once (publishers may resend after broker ack if crashing before marking published).
- Publishing events in `aggregateVersion` order if multiple publisher workers claim rows without coordination.
- Right business order if two transactions for the same aggregate issue wrong versions.
- Consumer side effects running once in another PostgreSQL DB or HTTP service.
- Zero event version gaps in source data.

### Auto-Incrementing Outbox IDs Are Not Commit Clocks

Two transactions can allocate identity/sequence IDs first and commit in the opposite order. Thus `ORDER BY outbox.id` does not always match **commit order** of domain updates. If business rules require per-aggregate sequence, issue versions via optimistic locking/row locks inside transactions, pair with a suitable outbox publisher/CDC, and check sequences at the consumer.

### Never Scan Outboxes with `OFFSET` While the Filter Mutates

Counterexample:

~~~sql
SELECT *
FROM outbox_events
WHERE published = false
ORDER BY id
LIMIT 100 OFFSET 100;
~~~

Once the previous batch is marked `published=true`, the filtered set shrinks; advancing `OFFSET` skips events. Use claim/lease patterns, keyset seeking, or CDC, always with idempotency/recovery. `FOR UPDATE SKIP LOCKED` helps multi-publisher concurrency, yet lets workers skip locked rows and publish a later event first—yielding no strict FIFO. When **per-aggregate event ordering** is needed, coordinate per aggregate with checkpoints/versions.

## 11. Sample Schema: Order, Outbox, Projection, and Processed-Event IDs

Suppose a service creates/updates orders in PostgreSQL, writes events in the same transaction, and a publisher relays outbox rows to Kafka. A consumer updates another read model. This example covers **full-state events** only; delta events require stricter gap rules.

~~~java
public record OrderStateEvent(
    String eventId,
    String orderId,
    long aggregateVersion,
    String state
) {}
~~~

Illustrative PostgreSQL schema (apply via real Flyway/Liquibase migrations):

~~~sql
CREATE TABLE orders (
    order_id VARCHAR(100) PRIMARY KEY,
    aggregate_version BIGINT NOT NULL DEFAULT 0,
    state VARCHAR(30) NOT NULL
);

CREATE TABLE outbox_events (
    event_id VARCHAR(100) PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL REFERENCES orders(order_id),
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(60) NOT NULL,
    payload JSONB NOT NULL,
    published BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE (order_id, aggregate_version)
);

CREATE TABLE order_projection (
    order_id VARCHAR(100) PRIMARY KEY,
    aggregate_version BIGINT NOT NULL,
    state VARCHAR(30) NOT NULL
);

CREATE TABLE processed_event_ids (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(100) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE INDEX idx_processed_event_aggregate
    ON processed_event_ids(aggregate_id);
~~~

- `orders.aggregate_version` is the business sequence issued by source transactions, not a Kafka offset.
- `outbox_events` durably captures publish intent alongside updates; `UNIQUE (order_id, aggregate_version)` fits the assumption of one event per transition.
- `order_projection` holds the latest state applied by the consumer and its version.
- `processed_event_ids` prevents repeated side effects when the same logical `eventId` is redelivered.
- Never seed `IT-...` orders/customers in product migrations; create test fixtures separately and clean up by owner.

### 11.1. Command Updating State and Outbox Atomically

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderStateCommandService {

    private final JdbcTemplate jdbc;
    private final ObjectMapper json;

    public OrderStateCommandService(
            JdbcTemplate jdbc, ObjectMapper json) {
        this.jdbc = jdbc;
        this.json = json;
    }

    @Transactional
    public void changeState(
            String orderId, long expectedVersion,
            String nextState) {

        // Authorization and valid business transitions must be
        // checked at the application layer before UPDATE.
        int changed = jdbc.update(
            """
            UPDATE orders
            SET state = ?,
                aggregate_version = aggregate_version + 1
            WHERE order_id = ?
              AND aggregate_version = ?
            """,
            nextState, orderId, expectedVersion
        );

        if (changed != 1) {
            throw new IllegalStateException(
                "Order not found or optimistic version conflict"
            );
        }

        long version = expectedVersion + 1;
        String eventId = UUID.randomUUID().toString();
        OrderStateEvent event = new OrderStateEvent(
            eventId, orderId, version, nextState
        );

        final String payload;
        try {
            payload = json.writeValueAsString(event);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException(
                "Cannot serialize outbox event", ex
            );
        }

        jdbc.update(
            """
            INSERT INTO outbox_events(
                event_id, order_id, aggregate_version,
                event_type, payload
            ) VALUES (
                ?, ?, ?, 'OrderStateChanged', CAST(? AS jsonb)
            )
            """,
            eventId, orderId, version, payload
        );
    }
}
~~~

Because the aggregate update and outbox insert share **the same Spring-managed PostgreSQL transaction**, insert or serialization errors throwing runtime exceptions roll back the whole transaction. Optimistic version checks prevent two writers from both succeeding at the same expected version; they do not automatically serialize publishing across **multiple outbox publisher workers**.

**Limitations:** this snippet omits state-machine validation, HTTP controllers, event publishers, authorization, and Kafka transactions. It illustrates only how to issue `aggregateVersion` and store the event **in the same DB transaction**.

## 12. Spring Kafka Consumer: Version Guard and Idempotency in PostgreSQL

A synchronous listener receives the Kafka record, verifies the key matches `orderId`, parses the payload, and invokes a transactional service to update the projection. Never offload to an executor and return success before DB commit.

### 12.1. Listener Preserving Processing Order Within a Partition

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Objects;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderProjectionListener {

    private final ObjectMapper json;
    private final OrderProjectionService projection;

    public OrderProjectionListener(
            ObjectMapper json,
            OrderProjectionService projection) {
        this.json = json;
        this.projection = projection;
    }

    @KafkaListener(
        topics = "orders.events",
        groupId = "orders-read-model"
    )
    public void onEvent(ConsumerRecord<String, String> record) {
        final OrderStateEvent event;
        try {
            event = json.readValue(
                record.value(), OrderStateEvent.class
            );
        } catch (JsonProcessingException ex) {
            throw new IllegalArgumentException(
                "Invalid event JSON", ex
            );
        }

        if (!Objects.equals(record.key(), event.orderId())) {
            throw new IllegalArgumentException(
                "Message key must match aggregateId"
            );
        }

        projection.apply(event);
        // Returns only after the projection transaction completes.
    }
}
~~~

### 12.2. Single Transaction Guarding Deduplication and Versions

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjectionService {

    private final JdbcTemplate jdbc;

    public OrderProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderStateEvent event) {
        if (event.eventId() == null
                || event.eventId().isBlank()
                || event.orderId() == null
                || event.orderId().isBlank()
                || event.aggregateVersion() <= 0) {
            throw new IllegalArgumentException(
                "Invalid event identity or version"
            );
        }

        int inserted = jdbc.update(
            """
            INSERT INTO processed_event_ids(
                consumer_name, event_id, aggregate_id
            ) VALUES ('orders-read-model', ?, ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """,
            event.eventId(), event.orderId()
        );

        if (inserted == 0) {
            return; // Duplicate of the same logical eventId.
        }

        jdbc.update(
            """
            INSERT INTO order_projection(
                order_id, aggregate_version, state
            ) VALUES (?, ?, ?)
            ON CONFLICT (order_id)
            DO UPDATE SET
                aggregate_version = EXCLUDED.aggregate_version,
                state = EXCLUDED.state
            WHERE order_projection.aggregate_version
                  < EXCLUDED.aggregate_version
            """,
            event.orderId(),
            event.aggregateVersion(),
            event.state()
        );
    }
}
~~~

This is a **full-state projection**: if v3 `SHIPPED` arrives before v2 `PAID`, the projection advances to v3; late v2 cannot overwrite backward thanks to the version condition. For duplicate `eventId`s, inserting the processed ID returns 0 due to the unique constraint and the operation becomes a no-op. If the projection transaction fails, the processed-ID insert rolls back together with the update.

For **delta events**, never use this pattern to blindly "skip all older events". For example, `MoneyDebited(500)` must guarantee each delta applies once with sequence continuity and recovery on missing events. Full snapshots and deltas have different ordering contracts.

### 12.3. Acking Offsets After Success Still Leaves a Duplicate Window

~~~properties
spring.kafka.consumer.enable-auto-commit=false
spring.kafka.listener.ack-mode=record
spring.kafka.consumer.auto-offset-reset=earliest

# If producers use Kafka transactions:
spring.kafka.consumer.properties.isolation.level=read_committed
~~~

With synchronous listeners and matching Spring Kafka container settings, records ack after the listener returns cleanly. However, **PostgreSQL commit and Kafka offset commit are not atomic**:

~~~text
Kafka delivers offset 100.
Consumer writes projection + processed ID and DB COMMITs.
Process crashes before committing Kafka offset.
Restart receives offset 100 again.
processed_event_ids detects duplicate, no-op.
Kafka offset commits after successful handling.
~~~

This is at-least-once delivery with idempotent DB side effects, **not end-to-end exactly-once delivery**.

Another pitfall:

~~~java
// ANTI-PATTERN: swallowing errors and returning normally.
@KafkaListener(topics = "orders.events")
void consume(String body) {
    try {
        service.apply(body);
    } catch (Exception ex) {
        log.warn("Cannot apply event", ex);
        // Container may treat the record as processed!
    }
}
~~~

Errors must never be converted into "success" unless business policy explicitly permits skipping that record. Use proper error handlers/backoff/DLT and test offset advancement and version-gap consequences.

## 13. JUnit + Kafka Testcontainers: Verifying Real Broker Ordering

Do not test Kafka ordering by mocking `KafkaTemplate` and asserting two calls occurred in sequence. That only proves **`send` was called**, without verifying partition logs, offsets, or delivery. For broker-level ordering tests, run real Kafka in Testcontainers.

### 13.1. Dedicated Two-Partition Topic, Real Producer and Consumer

Example using JUnit Jupiter, AssertJ, Apache Kafka Java clients, and **Testcontainers 1.x `KafkaContainer` API**. On Testcontainers 2.x, module/container classes may shift to `org.testcontainers.kafka.ConfluentKafkaContainer`; select dependencies compatible with your image and project version.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.AdminClientConfig;
import org.apache.kafka.clients.admin.NewTopic;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.apache.kafka.common.serialization.StringSerializer;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.KafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class KafkaPartitionOrderingIT {

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(DockerImageName.parse(
            "confluentinc/cp-kafka:7.6.1"
        ));

    @Test
    void ordersRecordsByOffsetInsideEachPartition()
            throws Exception {

        String topic = "it-ordering-" + UUID.randomUUID();

        try (AdminClient admin = AdminClient.create(Map.of(
                AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
                kafka.getBootstrapServers()))) {

            admin.createTopics(
                List.of(new NewTopic(topic, 2, (short) 1))
            ).all().get(15, TimeUnit.SECONDS);
        }

        Properties producerConfig = new Properties();
        producerConfig.put(
            ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
            kafka.getBootstrapServers()
        );
        producerConfig.put(
            ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );
        producerConfig.put(
            ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );
        producerConfig.put(ProducerConfig.ACKS_CONFIG, "all");
        producerConfig.put(
            ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true
        );

        try (KafkaProducer<String, String> producer =
                 new KafkaProducer<>(producerConfig)) {

            for (int version = 1; version <= 3; version++) {
                // Pin partitions explicitly to test broker ordering;
                // this does not test the production partitioner yet.
                producer.send(new ProducerRecord<>(
                    topic, 0, "order-A", "A-v" + version
                )).get(10, TimeUnit.SECONDS);
                producer.send(new ProducerRecord<>(
                    topic, 1, "order-B", "B-v" + version
                )).get(10, TimeUnit.SECONDS);
            }
        }

        Properties consumerConfig = new Properties();
        consumerConfig.put(
            ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            kafka.getBootstrapServers()
        );
        consumerConfig.put(
            ConsumerConfig.GROUP_ID_CONFIG,
            "it-group-" + UUID.randomUUID()
        );
        consumerConfig.put(
            ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        consumerConfig.put(
            ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        consumerConfig.put(
            ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false
        );

        TopicPartition p0 = new TopicPartition(topic, 0);
        TopicPartition p1 = new TopicPartition(topic, 1);

        Map<Integer, List<String>> values = new HashMap<>();
        values.put(0, new ArrayList<>());
        values.put(1, new ArrayList<>());

        try (KafkaConsumer<String, String> consumer =
                 new KafkaConsumer<>(consumerConfig)) {

            consumer.assign(List.of(p0, p1));
            consumer.seekToBeginning(List.of(p0, p1));

            Instant deadline = Instant.now().plusSeconds(15);

            while (values.get(0).size() + values.get(1).size() < 6
                    && Instant.now().isBefore(deadline)) {
                for (ConsumerRecord<String, String> record :
                        consumer.poll(Duration.ofMillis(250))) {
                    values.get(record.partition()).add(record.value());
                }
            }
        }

        assertThat(values.get(0))
            .containsExactly("A-v1", "A-v2", "A-v3");
        assertThat(values.get(1))
            .containsExactly("B-v1", "B-v2", "B-v3");

        // DO NOT assert topic-wide interleaving:
        // [A-v1, B-v1, A-v2, B-v2, ...].
    }
}
~~~

### 13.2. Conclusions and Limitations

This test proves the Kafka broker appended/read records in send order **within each partition**. It does not prove global ordering across partitions, nor does it test Spring `@KafkaListener`, database transactions, or default key hashing.

The test topic has a unique UUID, unique consumer group, and dynamic port from Testcontainers. No `Thread.sleep` is needed; poll until a deadline and assert results. In real suites, avoid sharing topics across tests when cleanup/retention/reassignment could conflict.

### 13.3. Testing Key Affinity Is a Separate Test

In the test above, partitions were specified directly. To verify the application keeps events for the same `orderId` in one partition, send **without specifying a partition**:

~~~java
var first = producer.send(new ProducerRecord<>(
    topic, "O-100", "event-v1"
)).get(10, TimeUnit.SECONDS);

var second = producer.send(new ProducerRecord<>(
    topic, "O-100", "event-v2"
)).get(10, TimeUnit.SECONDS);

assertThat(first.partition()).isEqualTo(second.partition());
~~~

Run with the **exact production serializer/partitioner/topology** and keep partition count steady. If partition counts grow or key bytes change, affinity can shift. Never use the explicit-partition test above to conclude the application's hash partitioner works properly.

## 14. Spring Boot + Kafka and PostgreSQL Testcontainers: Protecting Projections

A higher-level test must traverse the real Spring Kafka listener and real PostgreSQL. The goal is not hoping the broker reorders records on its own, but **deliberately emitting out-of-order versions** and proving the version guard keeps the read model right.

~~~mermaid
flowchart LR
    T["JUnit KafkaTemplate"] --> K[("Kafka Testcontainers")]
    K --> L["Spring @KafkaListener"]
    L --> S["OrderProjectionService @Transactional"]
    S --> P[("PostgreSQL Testcontainers")]
    P --> T
~~~

### 14.1. Topic and Serializer Configuration

If the application is permitted to create topics in test environments:

~~~java
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.TopicBuilder;

@Configuration
class OrderEventTopicConfiguration {
    @Bean
    NewTopic ordersEvents() {
        return TopicBuilder.name("orders.events")
            .partitions(2)
            .replicas(1)
            .build();
    }
}
~~~

Production may manage topics via Terraform/IaC/Kafka platform; creating topics in tests **is not an instruction to alter production topology**.

~~~properties
spring.kafka.producer.key-serializer=org.apache.kafka.common.serialization.StringSerializer
spring.kafka.producer.value-serializer=org.apache.kafka.common.serialization.StringSerializer
spring.kafka.consumer.key-deserializer=org.apache.kafka.common.serialization.StringDeserializer
spring.kafka.consumer.value-deserializer=org.apache.kafka.common.serialization.StringDeserializer
spring.kafka.consumer.enable-auto-commit=false
spring.kafka.consumer.auto-offset-reset=earliest
spring.kafka.listener.ack-mode=record
spring.kafka.listener.concurrency=2
~~~

### 14.2. JUnit Test Verifying Late v2 Does Not Overwrite v3

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.KafkaContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(properties = {
    "spring.kafka.listener.ack-mode=record",
    "spring.kafka.consumer.enable-auto-commit=false"
})
class OrderProjectionConsumerIT {

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(DockerImageName.parse(
            "confluentinc/cp-kafka:7.6.1"
        ));

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Autowired KafkaTemplate<String, String> producer;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    private String orderId;

    private void send(String eventId, long version, String state)
            throws Exception {

        OrderStateEvent event = new OrderStateEvent(
            eventId, orderId, version, state
        );

        producer.send(
            "orders.events",
            orderId,
            json.writeValueAsString(event)
        ).get(10, TimeUnit.SECONDS);
    }

    @Test
    void olderLateEventCannotOverwriteNewerProjection()
            throws Exception {
        orderId = "it-order-" + UUID.randomUUID();

        // Kafka append order = v1, v3, v2 matching send order.
        // Business aggregateVersion deliberately out-of-order.
        send("evt-" + UUID.randomUUID(), 1, "CREATED");
        send("evt-" + UUID.randomUUID(), 3, "SHIPPED");
        send("evt-" + UUID.randomUUID(), 2, "PAID");

        await().atMost(Duration.ofSeconds(20))
            .untilAsserted(() -> {
                var rows = jdbc.query(
                    """
                    SELECT aggregate_version, state
                    FROM order_projection WHERE order_id = ?
                    """,
                    (rs, rowNum) -> new Object[] {
                        rs.getLong("aggregate_version"),
                        rs.getString("state")
                    },
                    orderId
                );

                assertThat(rows).hasSize(1);
                assertThat(rows.get(0)[0]).isEqualTo(3L);
                assertThat(rows.get(0)[1]).isEqualTo("SHIPPED");

                Long processedCount = jdbc.queryForObject(
                    """
                    SELECT COUNT(*) FROM processed_event_ids
                    WHERE aggregate_id = ?
                    """,
                    Long.class, orderId
                );
                assertThat(processedCount).isEqualTo(3L);
            });
    }

    @AfterEach
    void cleanupOwnedProjection() {
        if (orderId != null) {
            jdbc.update(
                "DELETE FROM processed_event_ids WHERE aggregate_id = ?",
                orderId
            );
            jdbc.update(
                "DELETE FROM order_projection WHERE order_id = ?",
                orderId
            );
        }
    }
}
~~~

### 14.3. Why Wait for All Three Events to Process?

`KafkaTemplate.send(...).get()` only awaits the Kafka broker ack; it does not prove the listener wrote to the DB. If you assert projection version 3 right after sending v3, the test can **finish before v2 is processed**, failing to prove the stale version did not overwrite backward.

`await().untilAsserted(...)` asserts the projection stays at v3 while `processedCount == 3` for **that exact `orderId`**. With a synchronous listener and transactions as in section 12, this proves every logical event in the test passed through the handler, without guessing with sleep.

### 14.4. Scope and Lifecycle

- The example requires schema migrations, the listener/service from section 12, Spring Kafka Admin config, and `ObjectMapper`.
- `KafkaContainer` belongs to Testcontainers 1.x; on 2.x pick the compatible package/module.
- `@DirtiesContext(AFTER_CLASS)` prevents cached Spring contexts from pointing to stopped containers, at a runtime cost.
- This test does not traverse the inbound API or outbox publisher; it **does not** prove the source emitted v1/v2/v3 rightly.
- Topics/groups here are static; when running multiple test contexts in parallel against a shared cluster, namespace topic/group names per suite or use dedicated containers so consumer groups do not unintentionally compete.
- If the test fails mid-run, the listener may keep processing; use disposable resources or stop listeners before cleanup if fault injection or async work is involved.
- Events here are full-state snapshots; with deltas, skipping older versions this way would be wrong.

## 15. Duplicates, Event Gaps, and Two Different Consumer Models

An at-least-once system must tolerate **redelivery of the same `eventId`**, while how **version gaps** are handled depends on payload type.

### 15.1. Duplicate Events Must Be Verified in the DB, Not Only by Callback Counts

Scenario:

~~~text
offset 10: eventId=e1, order=O-100, version=1, state=CREATED
offset 11: eventId=e1, order=O-100, version=1, state=CREATED

Consumer receives both messages.
processed_event_ids should contain only one row for e1.
order_projection holds state CREATED/version 1.
No two emails sent, no stock deducted twice.
~~~

In real tests, send both records through Kafka and await a **barrier record** behind them on the same partition/aggregate to confirm the duplicate was also consumed. Asserting `processed_event_ids` has 1 row **right after the first send** does not prove the second message was handled.

For side effects outside PostgreSQL, a DB dedup table cannot protect if the handler sent an HTTP/email request before writing the dedup row and crashed. You may need inbox/outbox, provider idempotency keys, transaction staging, or a command/result state machine.

### 15.2. Version Gaps Are a Signal Requiring Classification

| Applied State | Incoming Event | Full-State Snapshot | Delta / Balance Event |
| --- | --- | --- | --- |
| v1 | v2 | Apply v2 | Apply v2 if ID unseen |
| v1 | v3, missing v2 | Can apply v3 if snapshot suffices | Do not apply yet; need v2/reconciliation |
| v3 | v2 late | Ignore v2 | Cannot simply drop if v2 never applied |
| v3 | v3 duplicate | Ignore | Guard duplicate by event ID/version |
| Absent | v5 | Apply only if v5 is self-contained | Need bootstrap/snapshot first |
| v3 | v4 of different aggregate | Process independently | Process independently per key scope |

SQL example for **deltas requiring strictly contiguous versions**:

~~~sql
UPDATE aggregate_totals
SET amount_minor = amount_minor + :delta,
    applied_version = :incoming_version
WHERE aggregate_id = :aggregate_id
  AND applied_version = :incoming_version - 1;
~~~

When affected rows = 0, distinguish duplicate/late, gap, nonexistent aggregate, and conflict. Never commit the Kafka offset as success for a missing delta hoping a later event fixes the balance. Pause/quarantine the aggregate, replay, rebuild from a source snapshot, or error out cleanly for controlled handling.

### 15.3. Idempotency Must Tie to Business Actions

- A Kafka offset is a log position, **not** a logical business event ID.
- `eventId` identifies an event emitted/delivered multiple times.
- `aggregateVersion` defines state order on the same aggregate.
- An HTTP payment/fulfillment `idempotencyKey` may match a command ID, yet is not automatically identical to `eventId`.
- For absolute state updates, version guards may suffice for projections; for financial operations, add ledger/inbox uniqueness and reconciliation.

**Tests must assert business outcomes** (balances, state, audits, row counts) rather than merely asserting a callback fired once.

## 16. Crashes, Rebalances, and Offset Commits: Where Duplicates Arise

Scenario:

~~~mermaid
sequenceDiagram
    participant K as Kafka partition P
    participant A as Consumer A
    participant DB as PostgreSQL
    participant B as Consumer B
    K->>A: offset 100
    A->>DB: BEGIN; apply event; COMMIT
    Note over A: Crash before committing Kafka offset
    K->>B: Partition P reassigned
    K->>B: Redeliver offset 100
    B->>DB: Deduplicate eventId / version guard
    DB-->>B: No-op succeeded
    B->>K: Commit offset after handling
~~~

In a steady group, one partition has one owner; **rebalances transferring ownership** do not guarantee async work in the old process stops or uncommitted old effects vanish. If listeners offload tasks, old and new generations can write overlapping DB updates. Anchor correctness in transactions/idempotency/version policies rather than trusting consumer lifecycles.

### 16.1. Committing Offset Before DB Loses Events

~~~text
Consumer polls offset=100.
Application commits Kafka offset=101.
DB write fails.
Process restarts from offset=101.
→ Business effect at offset=100 is skipped.
~~~

Conversely, committing DB before offset can produce duplicates on crash. Because Kafka and PostgreSQL do not share an ordinary transaction, the problem is solved by **at-least-once + idempotent effects**, not by arbitrarily swapping two commit calls.

### 16.2. Manual Acknowledgment Does Not Create Atomicity

`Acknowledgment.acknowledge()` lets the application signal processing completion inside a manual-ack Spring Kafka container. However:

- Acking before DB commit: risks lost effects.
- Acking after DB commit: risks duplicates if crashing in between.
- Acking from async threads must obey container policy/ordering; never assume arbitrary-order acks are automatically safe.
- For batch listeners or specialized acknowledgments, verify commit/reseek rules for your exact Spring Kafka version.

### 16.3. Rebalance Tests Must Have a Controllable Pause Point

To reproduce the issue:

1. Consumer A receives a record and pauses on a latch **before DB commit**.
2. Force A to lose partition ownership in a controlled scenario (member shutdown/timeout in a dedicated test environment).
3. Consumer B receives the partition and starts receiving/redelivering from the last committed offset.
4. Release A if needed to detect stale worker side effects.
5. Assert zero duplicate business effects or version regressions at the end.
6. Release all latches in `finally`, stop listener containers, and clean up resources.

**Never use a brief sleep and assume a rebalance happened.** Use Spring Kafka listener container events, assignment callbacks, broker group state, or a controllable test harness to verify the exact moment ownership shifts.

## 17. Kafka Transactions and the Scope of Exactly-Once Semantics

Kafka supports idempotent producers and transactions. In a Kafka read → process → Kafka write pipeline, one transaction can bind **output records** and **consumed offsets** into a single Kafka transaction via supported APIs.

~~~text
Kafka transaction:
  Consume input topic offset 100.
  Produce output topic event Y.
  Commit Kafka transaction (offset + output).
~~~

With consumer `isolation.level=read_committed`, records from aborted Kafka transactions are not read as committed. However, a Kafka transaction **does not automatically include**:

- PostgreSQL updates to `orders` or `order_projection`.
- Redis cache invalidations.
- HTTP POSTs creating shipments/charges.
- Sending emails/SMS.
- Writing files to object storage or another DB.

### 17.1. Two Separate Transactions Still Have a Crash Window

~~~text
BEGIN PostgreSQL;
UPDATE orders;
COMMIT PostgreSQL;

BEGIN Kafka transaction;
PRODUCE OrderUpdated;
COMMIT Kafka;
~~~

If a crash occurs between the two commits, the database changed while Kafka has no event. Outboxes solve this by storing publish intent in the same DB transaction so a publisher retries later. In the Kafka → PostgreSQL direction, deduplication and version guards protect side effects on redelivery.

### 17.2. When Must Kafka Transactions Be Tested?

- Send output events in a Kafka transaction and abort; assert `read_committed` consumers **do not** see the events.
- Send a committed transaction; assert output events and consumed offsets match the pipeline.
- Induce faults during producer restarts, verifying `transactional.id` and producer fencing per client docs.
- Confirm external actions (email/HTTP) do not fire before commit outcome is known.
- Never present a broker-transaction test as proof of "exactly-once payment".

**Any claim of exactly-once must name the covered resources and side effects.** If the requirement is "each order sends at most one email", Kafka-to-Kafka exactly-once does not suffice; the email provider still needs idempotency/business state.

## 18. Multiple Outbox Publishers Can Break Per-Aggregate Publication Order

Two committed rows in the outbox:

~~~text
order O-100, version 7, event e7
order O-100, version 8, event e8
~~~

Publisher A claims `e7` and hits a network pause. Publisher B claims `e8` and sends to the broker first. Kafka stores `e8` then `e7` if both share the key and B publishes before A. The broker preserves **append order**, yet business version order inverted on the publisher path.

### 18.1. Options Table

| Publisher Organization | Pros | Limitations |
| --- | --- | --- |
| Single sequential publisher for all events | Simple, easy to reason about | Low throughput, easy bottleneck |
| Serial publishing per `aggregateId` | Preserves version order per aggregate | Complex leases/locks/ownership |
| CDC from transaction log | Follows source log order per connector semantics | Must understand routing to Kafka partitions and configs |
| Multiple workers with `SKIP LOCKED` | High throughput, avoids waiting on locked rows | Can publish newer versions earlier |
| Downstream version guard only | Never regresses full-state projections | Cannot preserve individual delta effects |
| Sequence gap detection + replay | Catches missing events | Needs buffering/repair and backpressure |

No SQL `ORDER BY aggregate_version` automatically turns distributed workers into a critical section. One worker can hold v7 while another grabs v8 via `SKIP LOCKED`. If per-aggregate FIFO is required, design **serialization at claim/publish time** or a downstream protocol tolerant of out-of-order arrivals (under appropriate semantics).

### 18.2. Multi-Publisher Tests Must Create Real Contention

A fault-injection test can block worker A right after claiming v7, let B try claiming v8, and observe broker append order and projection state. When policy requires FIFO, assert B **does not** publish v8 before v7 completes/acks per policy. If the architecture promises only eventual full-state convergence, assert the projection does not regress when v7 arrives late.

Place latches precisely: sleeping after starting workers proves nothing about order. Also test lock/lease expiration, retries, and `published` state when the broker acks yet updating the DB flag fails.

### 18.3. Debezium/CDC Does Not Automatically Provide Global Total Order

A CDC connector can preserve ordering relations from the source change log per configuration, yet once events fan across multiple topics/partitions, connector tasks, or consumers, you **cannot** assume global business total order across all services. Routing keys, partition counts, transaction metadata, source commit order, and downstream apply order all require separate verification.

## 19. Cross-Partition, Cross-Topic, and Cross-Service: No Shared Clock

An order can generate events across multiple topics:

~~~text
orders.events:        OrderPaid(O-100,v2)
payments.events:      PaymentCaptured(P-20)
shipping.events:      ShipmentCreated(S-30)
notifications.events: EmailRequested(E-40)
~~~

Even if each topic preserves order inside its own partition, the system has no automatic **global happens-before relation** across four topics. A consumer reading `ShipmentCreated` before `OrderPaid` can be completely normal depending on producer and broker timing.

When business logic requires causal ordering:

- Define correlation/causation IDs and a source-of-truth state machine.
- Use choreography with idempotent handlers or orchestration/sagas when steps must coordinate.
- Include enough data/references in events to handle missing dependencies, or add retry/parking.
- Never rely on wall-clock timestamps across services for strict ordering; clocks skew.
- If a single authority issues global sequences, evaluate throughput/bottleneck vs consistency trade-offs rather than assuming Kafka provides it.
- Across multi-topic pipelines, test realistic arrival orders, not only the happy-path "desired sequence".

### A Causality Bug Example

~~~text
T1: PaymentCaptured is recorded.
T2: OrderPaid is about to update in DB.
T3: Notification consumer sees PaymentCaptured before OrderPaid.
T4: Notification queries DB and sees order not yet PAID.
T5: Consumer sends wrong email or permanently skips.
~~~

Fixes include emitting events only after source commits, using outboxes, retrying unready state, or carrying required state from a trusted source. Never "fix" this by adding a 500 ms sleep in the consumer and hoping cloud latencies stay below it.

## 20. Testing Events with Non-DB Side Effects

A consumer may:

1. Receive `OrderShipped` from Kafka.
2. Call an HTTP provider to send an SMS.
3. Write PostgreSQL `notification_sent=true`.
4. Ack the Kafka offset.

If the SMS provider accepted the request while the client timed out before step 3, Kafka redelivers the event. If the consumer sends the SMS again with a new idempotency key, the user receives two texts. This is not just ordering, but **unknown external outcome + duplicate side effect**.

### 20.1. Protective Design

- Bind a stable idempotency key to the business action (e.g., `notification:order-O-100:shipped`).
- Use the provider's idempotency or lookup-by-reference contract when supported.
- Persist send state via outbox/notification tables in the same transaction as business intent where appropriate.
- Implement retries with deadlines, backoff, and permanent vs transient classification.
- When delayed event versions arrive, check whether the older side effect is still valid.
- Run reconciliation jobs for cases where the provider acted yet the response/DB ack was lost.

### 20.2. Which Real Boundaries to Test?

| Goal | Keep Real | What Can Be Stubbed? |
| --- | --- | --- |
| Kafka redelivery and `eventId` dedup | Kafka + PostgreSQL Testcontainers | SMS/HTTP provider |
| HTTP adapter timeout/idempotency | Real HTTP client + local HTTP stub | Provider sandbox |
| Kafka + DB + HTTP side effect | Real consumer/DB/adapter | HTTP provider endpoint via WireMock |
| Provider sandbox contract | HTTP adapter + permitted sandbox | Kafka/DB may be omitted |
| End-to-end notification delivery | Real resources per policy | Do not make every PR test send real SMS |

Tests should assert **both right outcomes and forbidden outcomes**: never send a second SMS on event replay, never send mail before the order reaches a valid state, and never commit processed IDs before the local DB transaction succeeds.

## 21. Ordering Test Matrix: Prove the Right Layer and Right Contract

A strong integration suite goes beyond "sent 3 messages, received 3". It picks the exact **guaranteed order** and verifies final state across errors, retries, crashes, or cross-transaction side effects.

| Scenario | Data / Setup | Required Assertion | Real Boundary |
| --- | --- | --- | --- |
| Single partition, three records | Explicit partition 0, v1/v2/v3 | Offsets/values ordered within partition | Kafka broker |
| Two partitions | A on P0, B on P1 | A-v1→v3 and B-v1→v3; do not assert global interleaving | Kafka broker |
| Same aggregate key | Send without pinning partition, key `O-100` | All `O-100` records land in same partition under fixed topology | Producer + broker |
| Different aggregates | Keys `O-100`, `O-200` | Can process concurrently while each aggregate's state stays right | Consumer group + DB |
| Producer retry | Fault injection/retriable error | Does not invert order on partition per producer policy | Producer + Kafka |
| Out-of-order business versions | Append v1, v3, v2 for `O-100` | Read model ends at v3 when full snapshot | Kafka + PostgreSQL |
| Duplicate `eventId` | Send `e1` twice | One logical side effect, right inbox dedup | Kafka + DB |
| Duplicate version, different `eventId` | Two records with same `aggregateVersion` | Does not regress/double effects; source violation caught if needed | DB constraints + projection |
| Delta v3 arrives before v2 | Aggregate gap | Does not skip v2; quarantine/retry/replay per policy | Consumer + DB |
| Poison message | Malformed JSON/missing field | Error handler never acks falsely as success | Kafka listener |
| Blocking retry | v2 fails before v3 | v3 does not apply before v2 when semantics forbid | Listener error handling |
| Retry topic / DLT | v2 moved aside | Gap detected; never falsely called "in order" | Kafka + DLT/recovery |
| Crash after DB commit | Offset uncommitted | Redelivery does not repeat side effects | Kafka + DB + process lifecycle |
| Rebalance mid-processing | Two consumer members | No state regression or doubled effects on ownership shift | Kafka group + DB |
| Outbox rollback | Command DB throws exception | Zero committed domain updates or outbox rows | Spring transaction + PostgreSQL |
| Outbox crashes after broker ack | `published` flag not updated | Resend does not make consumer apply twice | DB + publisher + Kafka + consumer |
| Multiple publishers | Two versions of same aggregate | Right ordering policy, or downstream rejects stale | DB lock/lease + Kafka |
| Kafka transaction abort | Transactional input/output | `read_committed` never reads aborted records | Kafka transaction |
| External HTTP timeout | Provider acted yet response lost | Stable idempotency/reconciliation; no duplicate action | HTTP stub + Kafka + DB |
| Two groups reading one topic | Independent Groups A/B | Different progress does not imply synchronization | Kafka consumer groups |

### Writing Assertions as "After All Required Events Processed"

Flaky anti-pattern:

~~~java
producer.send(topic, key, payload).get();
assertThat(projectionState(key)).isEqualTo("PAID");
~~~

Broker ack does not wait for the listener. Use bounded polling with **barriers/processed counts** to prove late events actually ran:

~~~java
await().atMost(Duration.ofSeconds(20))
    .untilAsserted(() -> {
        assertThat(processedCountFor(orderId))
            .isEqualTo(expectedEventCount);
        assertThat(projectionState(orderId))
            .isEqualTo("SHIPPED");
    });
~~~

This is **skeleton code**: `processedCountFor`/`projectionState` must be implemented in test helpers. For duplicates sharing the same `eventId`, processed ID counts **do not rise**; use a trailing barrier event on the same key/partition or test instrumentation confirming duplicate completion/ack so you never mistake "saw `e1` once" for "handled redelivery too".

## 22. Keeping Tests Independent and Stable in CI

### 22.1. Fixtures Must Have Owners and Scopes

- Name probe topics `it-ordering-<runId>` when appropriate instead of sharing with other tests.
- When testing an application consumer with a fixed topic, use a **dedicated Kafka container per class/suite** or per-instance topic/group properties; never let two Spring contexts accidentally compete on the same group on a shared broker.
- Use dedicated `orderId` and `eventId` per method rather than hardcoding `O-1` across parallel tests.
- Create PostgreSQL fixtures after migrations; test-method rollback only cleans data **within that transaction**, never rows committed on consumer threads.
- Clean up rows by `aggregate_id`/`event_id` in FK order; never `TRUNCATE` shared tables during parallel runs.
- Never call `AdminClient.deleteTopics` on topics used by other tests.
- For fault injection/rebalances/long retries, prefer disposable containers/databases or stop listeners/publishers before cleanup to avoid races.
- Never assume Kafka offsets start at 0 on reused topics or previously committed consumer groups. Use fresh topics/groups or explicit seeks.

### 22.2. Startup Readiness Is a Separate Precondition

A "running" Kafka container does not mean the application listener has subscribed/received partition assignments and is ready. When tests send events right as the context initializes, records exist on the broker, yet `auto.offset.reset=latest` with an uncommitted group can skip older records.

Pick a strategy:

1. For fresh test topics/groups needing fixtures emitted before consumer start, configure `auto.offset.reset=earliest`.
2. Or await listener partition assignment via Spring Kafka test utilities/assignment callbacks before sending.
3. Use dedicated consumer group IDs per test to avoid stale committed offsets.
4. Verify topic creation/metadata readiness before sending.
5. Never treat `Thread.sleep(1000)` as a readiness check.

### 22.3. Awaitility/Polling Needs Deadlines and Progress Diagnostics

~~~text
deadline = 20 s
poll state every 100–300 ms, per timeout policy
assert:
  enough logical IDs processed
  projection version/state is right
  no forbidden side effects
on timeout:
  report safe topic, partition, group, offset lag, orderId
  never dump credentials or sensitive data
~~~

Never use infinite timeouts. For CI stability, size deadlines for container startup/workloads and attach diagnostic context to infrastructure failures. Asynchronous failures must fail the test rather than merely calling `log.warn` and passing green.

### 22.4. Reading Ordering/Lag Metrics Correctly

| Metric | Helps Detect | Does Not Prove on Its Own |
| --- | --- | --- |
| Consumer lag per partition | Slow or stalled group | Exact business ordering |
| Last applied `aggregateVersion` | Which version the projection holds | Absence of earlier missing deltas |
| Duplicate event count | Redelivery/publisher retry rates | Idempotent non-DB side effects |
| Gap/quarantine count | Out-of-order/missing versions | Whether gaps were repaired |
| DLT age/size | Unresolved failures | Correctly applied events |
| Outbox pending age | Publisher delays | In-version Kafka appends |
| Retry attempts | Faults and backoffs | Zero external duplicates |
| Rebalance frequency | Churn/consumer instability | DB correctness under races |

Correlated logs may include `eventId`, `aggregateId`, `partition`, `offset`, and `aggregateVersion` (when free of PII); never log bearer tokens, Kafka credentials, payment card numbers, full customer payloads, or sensitive personal data.

## 23. Hands-On Exercise: `PaymentCaptured` and `OrderShipped`

An e-commerce system has:

~~~mermaid
flowchart TD
    API["POST /orders and /payments"] --> DB[("PostgreSQL orders/payments/outbox")]
    DB --> PUB["Outbox publisher 3 workers"]
    PUB --> K[("Kafka: orders.events, payments.events")]
    K --> C1["Order projection consumer 4 threads"]
    K --> C2["Fulfillment consumer 2 threads"]
    C1 --> READ[("Read model PostgreSQL")]
    C2 --> SHIP["Shipping HTTP provider"]
~~~

Scenario definition:

- Order `O-77` goes through `v1 CREATED`, `v2 PAID`, `v3 SHIPPED`.
- All three events use key `O-77` on `orders.events`.
- Outbox publisher A claims v2 and times out. Publisher B sends v3 first.
- Consumer reads v3 while the read model is still at v1.
- v2 enters a retry topic and arrives late.
- Fulfillment consumer calls the HTTP provider to create a shipping label; the provider creates it and the response times out.
- Consumer crashes after the HTTP provider succeeds yet before Kafka offset commit.

### Requirements

1. Map the ordering chain: DB versions, outbox commit, Kafka append, consumer start/completion, HTTP side effect, and offset commit.
2. Explain why key `O-77` **cannot** prevent B from publishing v3 before A publishes v2.
3. Describe using optimistic locking so the source issues uncontended `aggregateVersion`s.
4. Propose an outbox claim/publish strategy preserving per-aggregate order if mandatory.
5. Design a full-state projection with a SQL version guard. When v3 arrives before v2, what must the final state be?
6. If events were `StockDecreasedBy(...)` instead of full-state, design a gap-handling policy for missing v2.
7. Write a JUnit + Kafka Testcontainers test proving v1/v2/v3 preserve order inside **a single partition**, without asserting cross-partition order.
8. Write a Spring Boot + PostgreSQL/Kafka Testcontainers test verifying v1, v3, v2 keeps the projection at `SHIPPED`/v3.
9. Use a processed-event table to test duplicate `eventId` redelivery after a crash.
10. When v2 moves to a retry topic/DLT, how do you prevent the main consumer from misapplying v3 for deltas?
11. Design a fixed HTTP idempotency key when fulfillment retries label creation after an unknown timeout.
12. Classify tests into PR, nightly/reliability, and production metrics to monitor.

### Solution Hints

| Issue | Approach |
| --- | --- |
| Key/partition | Same key + fixed topology routes to one partition; does not create business order on its own |
| Source sequence | Optimistic versioning or locking inside source DB transactions |
| Outbox order | Per-aggregate worker serialization/claiming or verified CDC contract |
| Projection | Only newer full-state event versions may UPSERT |
| Delta gap | Wait for v2/replay/reconcile; never skip blindly |
| Duplicate | Unique `(consumer, eventId)` and atomic DB transaction |
| Poison message | Error handler + retry/DLT + gap recovery policy |
| Crash after DB commit | Redelivery is normal; dedup prevents repeated writes |
| Crash after HTTP success | Stable idempotency key and provider lookup/reconciliation |
| Kafka test | Real broker; assert per-partition append/poll order |
| Integration test | Real listener/DB; wait for all processed IDs before asserting |
| CI | Dedicated resources, deadlines, no sleep, safe logs |
| Monitoring | Lag, `aggregateVersion`, gaps, DLT age, retries/duplicates |

**Reasoning Question A:** Kafka guarantees partition 0 processes offset 42 before offset 43—can we drop `aggregateVersion` from the read model?

**No.** Offsets reflect broker append order, not source business order. Publishers can emit version 3 before version 2, and async side effects can commit inverted. Versions also block stale replays during rebalances/retries.

**Reasoning Question B:** The consumer enabled Kafka exactly-once transactions—can we drop idempotency at the HTTP shipping provider?

**No.** Kafka transactions do not encompass external HTTP side effects. A timeout after the provider creates a shipment is an unknown outcome requiring separate idempotency/reconciliation.

**Reasoning Question C:** Moving an event to the DLT means subsequent events can safely process without affecting correctness?

**Not always.** For full-state snapshots with version guards, some cases still converge rightly. For deltas, skipping one event corrupts balances/stock; gaps and replays must be handled explicitly.

## 24. Ordering Review Checklist and Completion Criteria

- [ ] Defined whether ordering must hold per aggregate, per tenant, or topic-wide; avoid vague phrasing.
- [ ] Distinguished source business version, commit order, Kafka append offset, and completion order.
- [ ] Every event needing per-aggregate order uses a stable key, never a random `eventId`.
- [ ] Serializer/partitioner and partition counts are controlled; risks of scaling partitions are evaluated.
- [ ] Never compare offsets across two partitions to infer global order.
- [ ] Producer retries/idempotence, `acks`, and `max.in.flight` are configured per real client version.
- [ ] Never treat producer send future completion as consumer processing completion.
- [ ] Source issues `aggregateVersion` via transactions/locking with clear semantics.
- [ ] Domain update and outbox insert share one PostgreSQL transaction when atomic intent is needed.
- [ ] Outbox publishers cover recovery, claiming/leases, idempotency, and per-aggregate order policies.
- [ ] Consumers never offload async work and return success before side effects commit.
- [ ] Spring Kafka listener concurrency is understood as cross-partition concurrency, not parallel per key by default.
- [ ] Ack/offset commits happen only after success per policy, with crash-window tests.
- [ ] Listener errors are never swallowed as success.
- [ ] Retry/DLT policies do not leave unhandled gaps for delta events.
- [ ] Duplicate `eventId`s are handled idempotently in the side-effect transaction.
- [ ] Older versions never overwrite newer full-state projections.
- [ ] For delta events, version continuity and reconciliation are defined.
- [ ] Rebalances/crashes have strong tests when business rules require them.
- [ ] Kafka transactions are scoped accurately without promising exactly-once for DB/HTTP.
- [ ] Multiple topics/consumer groups are never assumed to have total ordering.
- [ ] External HTTP/email side effects have idempotency keys and unknown-outcome handling.
- [ ] Real broker tests exist with Kafka Testcontainers and per-partition assertions.
- [ ] Consumer + PostgreSQL Testcontainers tests cover projections, duplicates, and late events.
- [ ] Test fixtures isolate `aggregateId`/`eventId`/topic namespaces when running in parallel.
- [ ] Container/test lifecycles match Spring TestContext caching and listener background threads.
- [ ] Consumer readiness is verified without sleep or unclear offset resets.
- [ ] Async tests enforce deadlines and assert both completion/barriers and final data.
- [ ] Never delete topics, tables, or groups belonging to other tests in parallel.
- [ ] Kafka credentials, sensitive payloads, and private user data never leak into CI logs.
- [ ] Failures surface partition/offset/group/version/lag diagnostics without exposing secrets.

**Conclusion:** Kafka guarantees record order by **offset within each individual partition**; it does not automatically guarantee business transition order, transaction commit order, or side-effect completion order across workers, topics, and external systems. Aggregate keys, idempotent producers, and synchronous listeners form the right foundation; transactional outboxes secure durable publish intent, while version guards/inboxes/dedup/replays handle duplicates and out-of-order arrivals per event semantics. Integration tests should use **real Kafka and real PostgreSQL**, distinguish broker append order from business correctness, deliberately inject failures/rebalances/version gaps, and verify final state via bounded polling so suites stay stable in CI.
