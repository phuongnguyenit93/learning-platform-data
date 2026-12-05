# Retrying the Same Operation While Preserving Update Semantics

In **Apache Cassandra**, a write request may already have been processed by one or more replicas even if the application receives a **timeout** or loses its connection before seeing a response. Consequently, when using **Spring Data Cassandra**, the critical question is not just *"should we retry?"* but also *"does repeating that operation preserve the intended business outcome?"*

An `INSERT` with a **stable primary key** and unchanged data can be designed to retry safely. Conversely, incrementing a counter, appending to a list, updating state based on a previously read value, or generating a new ID on every retry can lead to **double counting, duplicate records, lost updates, or resurrecting deleted data**. Cassandra also resolves conflicts using **per-cell write timestamps**, not necessarily the order in which requests were sent or responses were received by the application.

This lesson belongs to the **Timestamps and Conflicts** chapter of the **SPRING_DATA_CASSANDRA** module and focuses on preserving **update semantics** under retries, timeouts, and multiple writers. We will work through entity mapping, repositories, `CassandraTemplate`, CQL, prepared statements, LWT conditions, TTL, and testing strategies aligned with distributed data modeling.

## 1. Timeout Means Unknown Outcome, Not "Not Written"

Suppose an API receives a command to confirm payment for an order:

~~~text
Client                  Coordinator               Replica A, B, C
  |                          |                          |
  | --- UPDATE status ------>|                          |
  |                          |---- mutation ----------->|
  |                          |<--- A acknowledged ------|
  |                          |<--- B slow to respond ---|
  |                          |                          |
  |<----- TIMEOUT -----------|                          |
  |                          |                          |
  |     Client cannot conclude whether the write applied.|
~~~

Suppose the keyspace has replication factor **RF=3** and the operation uses `LOCAL_QUORUM`, requiring two matching responses in the local datacenter. If the client times out, some replicas may already have applied the mutation. The response can also be lost **after** the coordinator finished its work.

Therefore:

- **Success** means the operation was acknowledged at the requested consistency level; it does not mean every replica converged instantaneously.
- **Timeout** means the application **did not receive enough acknowledgments in time**; it does not prove the operation never happened.
- **Retry** can cause **the same command to execute multiple times**. If the command is not idempotent, the result can differ sharply from executing once.

When designing APIs, treat a write timeout as an **ambiguous outcome**. Only return "definitely failed and not written" when you have solid evidence from the error type and business workflow.

## 2. Preparing a Table with a Clearly Defined Primary Key

Suppose the business queries orders by customer and order date:

~~~sql
CREATE KEYSPACE IF NOT EXISTS commerce_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS commerce_ks.orders_by_customer_day (
    customer_id      uuid,
    order_day        date,
    placed_at        timestamp,
    order_id         uuid,
    status           text,
    total_amount     decimal,
    last_request_id  uuid,
    PRIMARY KEY ((customer_id, order_day), placed_at, order_id)
) WITH CLUSTERING ORDER BY (
    placed_at DESC, order_id DESC
);
~~~

In this table:

| Component | Role |
| --- | --- |
| `(customer_id, order_day)` | **Composite partition key**, determines the partition and replica set |
| `placed_at`, `order_id` | **Clustering columns**, identify the exact row and order within the partition |
| `status` | Business status to update |
| `total_amount` | Monetary amount stored in a CQL `decimal` column |
| `last_request_id` | Trace of the request that last updated the row; aids retry analysis, **does not guarantee exactly-once by itself** |

The datacenter name `dc1` and RF=3 are illustrative; match your topology and replicas. In production, manage keyspaces/tables via a controlled schema migration workflow.

**Key point:** the full primary key consists of **four** values. If a retry alters `order_id` or `placed_at`, Cassandra writes to **a different row**, even if the business payload looks identical. If you also need to look up orders by `order_id` alone, design a dedicated read table rather than scanning without a partition key.

## 3. Keyed Upserts: Idempotency Must Be Designed

In Cassandra, regular `INSERT` and `UPDATE` carry **upsert** semantics: write the supplied values to the row matching the primary key, regardless of whether the row already exists.

~~~sql
INSERT INTO commerce_ks.orders_by_customer_day (
    customer_id, order_day, placed_at, order_id,
    status, total_amount, last_request_id
) VALUES (?, ?, ?, ?, ?, ?, ?);
~~~

Writing twice with the **same primary key and same values** normally does not create two logical rows. Yet distinguish carefully:

~~~text
Retry A (correct):
  order_id = UUID-123, placed_at = T1, amount = 250000
  order_id = UUID-123, placed_at = T1, amount = 250000
  => still targets the same row

Retry B (wrong):
  attempt 1: order_id = UUID-123, placed_at = T1
  attempt 2: order_id = UUID-999, placed_at = T2
  => targets two different primary keys
~~~

**Design principle:** generate `order_id`, `placed_at`, `order_day`, and business data **once at the command-intake boundary**, then reuse those exact values on every retry of **the same operation**.

Merely having the "same primary key" is not enough to make every operation idempotent: an update might increment a counter, modify a collection, assign a fresh TTL, or use a value that changes on each invocation. Inspect the **full CQL semantics**.

## 4. Distinguishing Idempotent, At-Least-Once, and Exactly-Once

An operation is **idempotent** if executing it multiple times with the same inputs produces the **same intended logical state as executing it once**, under the stated assumptions.

| Concept | Practical meaning |
| --- | --- |
| **At-most-once attempt** | Avoids automatic retries; on timeout, outcome is unknown and work may be lost |
| **At-least-once processing** | May process the same command more than once to avoid dropping work |
| **Idempotent operation** | Repeating the same command is designed not to cause unintended logical side effects |
| **Exactly-once business effect** | Each business action produces a single effect; typically requires idempotency keys, state persistence, concurrency control, and reconciliation |

**Idempotent writes do not automatically make the entire workflow exactly-once.** Saving an order to Cassandra may be safe to retry, while sending an email, calling a payment gateway, or publishing an event to another system can still duplicate unless guarded separately.

An API can accept at-least-once delivery and then combine a **stable request ID** with conditional state storage to achieve a **non-duplicated business effect**. Define the boundary of that guarantee clearly rather than just calling `setIdempotent(true)` on a statement.

## 5. Write Timestamps Decide Win/Loss, Not Last Arrival

Cassandra resolves write conflicts using **per-cell write timestamps**. Between two competing values on the same cell, the larger timestamp takes precedence; equal timestamps use dedicated tie-breaking rules. Never rely on tie-breakers to decide business order.

Example:

~~~text
At the status cell of the same row:

Writer A: status='PAID',       write timestamp = 1_000_000
Writer B: status='CANCELLED',  write timestamp = 1_000_010

Even if A reaches the coordinator after B, B's value wins
because B's write timestamp is higher.
~~~

To specify an explicit write timestamp:

~~~sql
UPDATE commerce_ks.orders_by_customer_day
USING TIMESTAMP ?
SET status = ?
WHERE customer_id = ?
  AND order_day = ?
  AND placed_at = ?
  AND order_id = ?;
~~~

**The unit of `USING TIMESTAMP` is microseconds** since Unix epoch. Do not confuse it with the `placed_at timestamp` column, which describes business time and has CQL type `timestamp`. Never pass `System.currentTimeMillis()` directly to `USING TIMESTAMP` thinking it is microseconds.

With multiple writers:

- **Abnormally high timestamps** in the future can cause subsequent legitimate writes to lose.
- **Clock skew** across applications can make write order diverge from business action order.
- **Equal timestamps with different values** is a situation you should never intentionally create.
- A retry using a new timestamp can compete against other updates as **a brand-new write**, rather than simply replaying the previous attempt.

Usually, let the driver/Cassandra timestamp mechanism handle timestamps according to standardized configuration. Only assign timestamps manually when you have a specific requirement and understand the consequences.

## 6. Retrying a Value-Setting Write with a Fixed Timestamp

Suppose the application needs to insert an order for the first time and keep the **same write timestamp** if the command is re-sent. You can prepare CQL like:

~~~sql
INSERT INTO commerce_ks.orders_by_customer_day (
    customer_id, order_day, placed_at, order_id,
    status, total_amount, last_request_id
) VALUES (?, ?, ?, ?, ?, ?, ?)
USING TIMESTAMP ?;
~~~

Java Driver 4.x example illustrating a pre-constructed command:

~~~java
PreparedStatement prepared = session.prepare("""
    INSERT INTO commerce_ks.orders_by_customer_day (
      customer_id, order_day, placed_at, order_id,
      status, total_amount, last_request_id
    ) VALUES (?, ?, ?, ?, ?, ?, ?)
    USING TIMESTAMP ?
    """);

// Values created/locked ONCE for the same business command.
UUID orderId = command.orderId();
Instant placedAt = command.placedAt();
LocalDate orderDay = placedAt.atZone(ZoneOffset.UTC).toLocalDate();
long writeTimestampMicros = command.writeTimestampMicros();

BoundStatement statement = prepared.bind(
    command.customerId(), orderDay, placedAt, orderId,
    "NEW", command.totalAmount(), command.requestId(),
    writeTimestampMicros
).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
 .setIdempotent(true);

session.execute(statement);
~~~

This snippet assumes `command` holds validated data and `CqlSession session` is managed by Spring. You must import the Java types and driver classes; this illustrates **how to bind and reuse a command**, not a complete API controller.

**Conditions for marking idempotent:** this write assigns fixed values to **the same cells**, does not increment counters, does not append to lists, does not generate new keys, does not set shifting TTLs, and triggers no external business side effects on the retry path. If any of those conditions change, re-evaluate.

Keeping the timestamp fixed reduces the chance of a stale retry carrying a newer timestamp than another operation. However, it **does not guarantee** exactly-once semantics or prevent all conflicts: another writer can use an equal/higher timestamp or modify other cells. For strict business sequencing, stronger state/condition models are required.

## 7. Producing Microsecond Timestamps in the Right Unit

When business logic genuinely requires specifying a write timestamp, never mistakenly pass milliseconds:

~~~java
import java.time.Instant;

public final class Timestamps {
    private Timestamps() {}

    public static long toMicros(Instant instant) {
        return Math.addExact(
            Math.multiplyExact(instant.getEpochSecond(), 1_000_000L),
            instant.getNano() / 1_000L
        );
    }
}
~~~

Example:

~~~java
Instant commandAcceptedAt = Instant.now();
long micros = Timestamps.toMicros(commandAcceptedAt);

// Store micros alongside command metadata to reuse on retries.
~~~

Do not call `Instant.now()` again **inside each retry** if the goal is to preserve the same command's write timestamp. Distinguish clearly:

| Time | What is it used for? |
| --- | --- |
| `placed_at` | Order placement time in the primary key, supporting queries |
| `commandAcceptedAt` | Milestone when the business command was accepted |
| `writeTimestampMicros` | Cassandra mutation precedence under contention |
| `expiresAt` | Retention deadline if TTL is used |

Do not mechanically use an old event's event time as the write timestamp: a late-arriving event would be written with a low timestamp and **lose** to existing updates.

## 8. Retrying the Same Operation with a New Timestamp Can Break State

Suppose an order moves from `NEW` to `PAID`, and later another workflow cancels the order per business rules. Timeline:

~~~text
T1: Request A writes status='PAID'       (write ts=100)
T2: Request A times out, outcome unknown
T3: Request B writes status='CANCELLED'  (write ts=110)
T4: Request A retries, assigning ts=120

Under last-write-wins, PAID(ts=120) can overwrite CANCELLED(ts=110).
~~~

If A reuses timestamp 100, A's retry **will not beat** the stored state at timestamp 110. Even so, this only illustrates timestamp rules — it does not guarantee payment/cancellation business logic was properly serialized.

**Stronger solution:** model state transitions, define valid transitions, and use **conditional updates/LWT** when conditions must be enforced. Timestamps do not understand the meaning of `PAID` vs `CANCELLED`.

## 9. Naive Read-Modify-Write Easily Loses Updates

Suppose two instances read the same entity concurrently:

~~~text
Initial: status=NEW, total_amount=250000

Service A reads entity, sets status=PAID.
Service B reads entity, sets total_amount=260000.

If both A and B save the ENTIRE entity, one write
can send the stale value of the column the other service just changed.
~~~

In Spring Data Cassandra, `repository.save(entity)` or `CassandraTemplate.update(entity)` **must not be assumed to perform JPA-style dirty checking that writes only changed fields**. Mapped statements can include multiple properties in the mutation depending on the API/version. If an entity was read from a stale snapshot, other columns can be overwritten.

When updating only one column, use explicit CQL:

~~~sql
UPDATE commerce_ks.orders_by_customer_day
SET status = ?
WHERE customer_id = ?
  AND order_day = ?
  AND placed_at = ?
  AND order_id = ?;
~~~

This narrows the set of touched cells, **yet does not create compare-and-set** and does not stop two writers from both modifying `status`. When a value must be guarded by prior state, use an LWT condition.

## 10. Non-Idempotent Operations: Counters and Lists

An `update` method name or a stable primary key is not enough to make retries safe.

### Counter

Example counter table:

~~~sql
CREATE TABLE commerce_ks.page_views_by_day (
    page_id text,
    view_day date,
    views counter,
    PRIMARY KEY (page_id, view_day)
);

UPDATE commerce_ks.page_views_by_day
SET views = views + 1
WHERE page_id = ? AND view_day = ?;
~~~

If the first attempt succeeded before the client timed out and retried, the counter increments **twice**. Never mark counter increments as idempotent, and never blindly auto-retry them. Cassandra counters also carry their own restrictions and cannot use `USING TTL` or `USING TIMESTAMP` like regular column updates.

### List Append

~~~sql
CREATE TABLE commerce_ks.user_notifications (
    user_id uuid PRIMARY KEY,
    recent_messages list<text>
);

UPDATE commerce_ks.user_notifications
SET recent_messages = recent_messages + ['payment-ok']
WHERE user_id = ?;
~~~

Retrying an append can insert **duplicate elements**. Ordered lists are poorly suited as unbounded event logs, especially when paging and concurrent updates are needed. To store notifications/events, consider a **multi-row table** with a stable event ID and a query-driven clustering key.

### Quick Look at Operations

| Operation | Is retrying with same input safe by default? | Notes |
| --- | --- | --- |
| Assigning a fixed scalar value to the same cell | Often can be designed safely | Account for timestamps, TTL, concurrent writes |
| `INSERT` with same key and same data without TTL | Often can be designed safely | Does not create duplicate rows for the same primary key |
| `counter = counter + 1` | **No** | Can increment multiple times |
| `list = list + [...]` | **No** | Can append duplicate elements |
| Adding an element to a `set` | Depends on semantics and concurrent add/remove | Does not imply an exactly-once workflow |
| `DELETE` with same key | Depends on timestamps/races | Retrying with a new tombstone can affect subsequent writes |
| LWT `IF ...` | Must inspect outcome | Retry can get `applied=false` after first attempt succeeded |

Whenever you are not certain an operation is idempotent, **never set `setIdempotent(true)` just to make the driver retry more**.

## 11. TTL Means the Same Write No Longer Shares the Same Deadline

TTL is the **time-to-live** of written cells, measured in seconds:

~~~sql
INSERT INTO commerce_ks.orders_by_customer_day (
    customer_id, order_day, placed_at, order_id, status
) VALUES (?, ?, ?, ?, ?)
USING TTL 86400;
~~~

If the statement re-executes 30 minutes later, reusing `USING TTL 86400` can produce a **different actual expiration deadline than the first attempt**, depending on write application time, timestamps, and Cassandra's TTL handling. Do not assume replaying with the same TTL keeps data alive until **the exact same point in time**.

For a business rule like "retain status until the end of the UTC day," compute the deadline from an absolute timestamp:

~~~text
deadline = 2026-11-26T00:00:00Z
Attempt A: TTL computed from remaining time until deadline.
Retry B: recompute, or skip writing if already past expiration.
~~~

Each approach has risks when retries hit the same cell and contend with another writer's timestamps. If retention must align strictly with event time or handle late replays, **define an explicit deadline policy**, compare against current time, and test cluster/driver behavior rather than hardcoding a TTL number and declaring the write idempotent.

**TTL is per cell, not per entity.** Rewriting `status` alone does not automatically extend `total_amount`'s TTL. When TTL expires, Cassandra uses tombstones and compaction per its internal mechanics rather than reclaiming disk space immediately.

## 12. `DELETE`, Tombstones, and the Risk of Losing Newer Records

Deletes also participate in timestamp resolution:

~~~sql
DELETE FROM commerce_ks.orders_by_customer_day
USING TIMESTAMP ?
WHERE customer_id = ?
  AND order_day = ?
  AND placed_at = ?
  AND order_id = ?;
~~~

Suppose:

~~~text
T1: DELETE a row (tombstone ts=100)
T2: Another writer recreates/writes valid row (write ts=110)
T3: Retry of old DELETE generates ts=120
~~~

The retry at T3 can **delete logically newer data**, because the new tombstone carries a higher timestamp than the write at T2. Fixing the delete timestamp to the original command's timestamp can prevent some cases where a stale delete overrides a newer higher-timestamp write.

Yet matching timestamps is not a **complete business synchronization solution**: Cassandra also has deletion/tie-breaking rules and concurrent write handling. If business logic requires "delete version X only if still current," use a conditional operation or proper state model rather than retrying `DELETE` with a fresh timestamp.

A related case is an **upsert resurrecting a deleted row**: if a replay of an old `INSERT` carries a write timestamp newer than the existing tombstone, data can reappear. That is why command lifecycles and update ordering must be managed.

## 13. Conditional Updates / LWT for State Transitions

For the rule "only transition an order from `NEW` to `PAID` if the current status is still `NEW`," use a **lightweight transaction (LWT)**:

~~~sql
UPDATE commerce_ks.orders_by_customer_day
SET status = 'PAID',
    last_request_id = ?
WHERE customer_id = ?
  AND order_day = ?
  AND placed_at = ?
  AND order_id = ?
IF status = 'NEW';
~~~

LWT evaluates the condition and commits the mutation via consensus. It is far safer than:

~~~text
SELECT status
if (status == NEW) UPDATE status=PAID
~~~

because two separate read and write statements do not form an **atomic compare-and-set**, even if both use `LOCAL_QUORUM`.

### Executing with Java Driver

~~~java
PreparedStatement conditional = session.prepare("""
    UPDATE commerce_ks.orders_by_customer_day
    SET status = 'PAID', last_request_id = ?
    WHERE customer_id = ? AND order_day = ?
      AND placed_at = ? AND order_id = ?
    IF status = 'NEW'
    """);

BoundStatement statement = conditional.bind(
    requestId, customerId, orderDay, placedAt, orderId
).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
 .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
 .setIdempotent(false);

ResultSet result = session.execute(statement);
Row row = result.one();
boolean applied = row != null && row.getBoolean("[applied]");
~~~

This illustrates Java Driver 4.x; import `PreparedStatement`, `BoundStatement`, `Row`, `ResultSet` and declare the input variables. `LOCAL_SERIAL` should be chosen according to consensus requirements in your actual topology/Cassandra version.

If `applied=true`, the condition held on that execution. If `applied=false`, the status may have been changed by your own earlier attempt or by another request. **Never infer "the previous attempt definitely failed" solely from `applied=false` on a retry.**

**LWT has its own cost and limitations**; do not enable it on every write when compare-and-set is unnecessary. LWT does not automatically turn multi-table updates and external service calls into a single ACID transaction.

## 14. Handling `applied=false` After an Ambiguous Previous Outcome

Suppose the first attempt with `requestId` completed, yet the response was lost:

~~~text
Attempt A:
  status NEW -> PAID, last_request_id=R1, applied=true
  response lost before reaching client

Attempt B (retry):
  IF status = NEW is no longer true
  applied=false
~~~

In this situation, `applied=false` **does not mean payment failed**. The service can re-read the row and check both status and request ID:

- If `status=PAID` and `last_request_id=R1`, there is consistent evidence that this request was already applied in the observed state.
- If `status=PAID` but `last_request_id=R2`, another writer likely won; do not falsely claim the outcome for R1.
- If the status moved to another value, consult the **business state machine** or check the ledger/idempotency record for true history.
- If the row is missing due to TTL, deletion, or wrong partition, do not draw conclusions about the prior write without checking those factors.

Even if a read sees `R1`, a subsequent writer can overwrite the row later. When business logic needs durable proof for each command, maintain a **per-request result record** with an explicit retention policy instead of relying solely on an overwritable `last_request_id`.

## 15. API Idempotency Keys: Preventing Duplicate Business Execution

An HTTP API can accept a client-generated idempotency key:

~~~http
POST /v1/orders/confirm-payment
Idempotency-Key: 9c53e4bc-9cbe-4f34-8a2e-ff1e64d117ae
Content-Type: application/json

{
  "orderId": "761663ef-12a4-42a3-b596-1fe3e39e1994",
  "expectedStatus": "NEW"
}
~~~

An idempotency key must be **scoped to tenant/identity, operation type, and a normalized hash of the request payload**. If a client reuses the same key with a different payload, the server must reject it per the API contract rather than silently treating it as a valid retry.

Conceptual flow:

~~~text
1. Authenticate request; extract tenant and request ID.
2. Look up known idempotency key and payload fingerprint.
3. If already completed with matching payload, return the recorded outcome.
4. If unknown, execute conditional transition.
5. Persist outcome using a durable strategy.
6. On timeout/unknown, transition to a state requiring lookup/reconciliation.
~~~

**Do not create a separate dedup table assuming two writes to two Cassandra tables form an atomic transaction.** If `requests_by_id` records `PROCESSING` while the order update fails, or the order updates while writing the dedup result fails, the workflow still has a **recovery gap**.

Practical approaches include placing markers/conditions in the same row when feasible, using LWT, state machines with intermediate states, per-request ledgers, timeout reconciliation, or outbox/event-driven workflows with clear guarantees. The goal is a **verifiable business effect**, not merely an extra `INSERT` into a "dedup" table.

## 16. Choosing Retry Policies for Driver and Service

The Java Driver provides retry policies, timeouts, and the `idempotent` flag to decide which failures may be retried. **Marking a statement idempotent describes the safety of the operation**, not a directive to "retry infinitely" or a guarantee against duplicates.

Example with a deterministic value-setting insert:

~~~java
BoundStatement insert = preparedInsert.bind(
    customerId, orderDay, placedAt, orderId,
    "NEW", amount, requestId, fixedWriteTimestampMicros
).setIdempotent(true)
 .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

session.execute(insert);
~~~

For counters, list appends, or complex conditional workflows, never toggle that flag casually. When unsure of the exact retry semantics in your driver version, **verify the policy implementation and real metrics** rather than guessing from class names.

### Coordinating Retry Layers

| Layer | What can it retry? | Risk |
| --- | --- | --- |
| Java Driver | A statement per retry policy, timeout, idempotency flag | Duplicate mutations if idempotency is misdeclared |
| Spring service | A repository/template/driver call | Generating different inputs, IDs, or timestamps than the previous attempt |
| HTTP gateway / client | The entire business request | Repeating both DB writes and external side effects |
| Queue consumer | Reprocessing a message after crash/redelivery | At-least-once causes duplicate business actions without deduplication |

If every layer retries independently multiple times, total executions multiply dramatically. Bound attempts with deadlines, jittered backoff, and rate limits; **never retry indefinitely** when a cluster is overloaded.

Classify errors before acting:

- `Unavailable`: not enough replicas are available for the requested CL according to the coordinator; inspect topology/CL rather than hammering retries.
- `WriteTimeout`: the write outcome **may be unknown**; check write type and idempotency rules.
- `ReadTimeout`: query ran slowly; check partitions, tombstones, and consistency.
- Connection or client timeout: does not prove the coordinator never processed the request.
- Schema/type/invalid query: fix data, query, or configuration instead of retrying the same failing request.

## 17. Retrying Operations with Repositories and `CassandraTemplate`

Spring Data Cassandra can work with entities:

~~~java
@PrimaryKeyClass
public class OrderKey implements Serializable {
    @PrimaryKeyColumn(name = "customer_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(name = "order_day", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private LocalDate orderDay;

    @PrimaryKeyColumn(name = "placed_at", ordinal = 2,
                      type = PrimaryKeyType.CLUSTERED,
                      ordering = Ordering.DESCENDING)
    private Instant placedAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 3,
                      type = PrimaryKeyType.CLUSTERED,
                      ordering = Ordering.DESCENDING)
    private UUID orderId;

    // Constructor/getters/setters/equals/hashCode per actual mapping.
}

@Table("orders_by_customer_day")
public class OrderRow {
    @PrimaryKey
    private OrderKey key;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    @Column("last_request_id")
    private UUID lastRequestId;
}
~~~

This condensed example requires adding imports, constructors, accessors, and checking your Spring Data version. Repository:

~~~java
public interface OrderRepository
        extends CassandraRepository<OrderRow, OrderKey> {
}
~~~

Retrying `repository.save(order)` with the same key and fixed properties can have stable upsert semantics. However:

- `save` does not automatically supply an **idempotency key** or ensure external side effects run only once.
- Mapped writes can emit **multiple columns** from the entity, rather than a partial update for only the changed field.
- If the application reconstructs the entity with a different timestamp, ID, or TTL, it is no longer the same logical command.
- Idempotency flags and execution options depend on API/driver versions.

When you need a fixed timestamp or a conditional statement, use the appropriate `CassandraTemplate` options API or write CQL through `CqlSession`. Never assume `@Query`/`@Modifying` automatically provides the right retry classification for every business case.

## 18. Concurrent Writes: State Updates and Multi-Table Data

In Cassandra, each cell can hold its own timestamp. Two writers modifying **two different columns** do not necessarily collide on the same cell; however, if one writer saves an entire entity containing a stale field, it can overwrite a cell updated by another writer.

For multi-table workflows:

~~~text
orders_by_customer_day    <- order status for customer screens
orders_by_status_day      <- copy supporting status queries
payment_events_by_order   <- payment events
~~~

Retrying a write to the first table **does not make all three tables consistent automatically**. Cassandra batches have specific semantics and limits, and are not arbitrary multi-table rollbackable SQL transactions. If the application also publishes events to queues or payment gateways, Cassandra cannot wrap external systems either.

A sound workflow typically requires:

1. Creating a stable **command ID** and persisting/checking processing state.
2. Performing conditional state transitions when required.
3. Recording outcomes/events idempotently.
4. Retrying verifiable steps with a reconciliation plan for ambiguous states.
5. Auditing denormalized tables and repairing divergence through approved operational paths.

**Raising RF/CL alone does not close gaps between separate writes across different tables or external systems.**

## 19. Testing Retries with Controlled Failure Injection

Test on a Cassandra test environment whose schema, driver, and replication resemble production. Never deliberately shut down production nodes to test idempotency.

| Scenario | How to test | Expected outcome |
| --- | --- | --- |
| Re-sending INSERT with same key | Reuse identical `order_id`/`placed_at`/payload | One logical row per primary key |
| Retry generating a new ID | Intentionally create two IDs in a test | Clearly exposes duplicate business-row risk |
| Write A times out, B updates state | Retry A with new vs fixed timestamp | Observe LWW risk; prevent stale replay overwriting B |
| Counter increment retried | Execute twice in a test | Demonstrates double-increment behavior |
| List append retried | Execute twice | Produces duplicate elements |
| LWT retried after lost response | Run the same conditional update twice | Second call returns `applied=false` even though first succeeded |
| TTL and replay | Repeat writes several minutes apart | Verify remaining expiration and cell scope |
| Stale DELETE replayed | Write a newer value before retrying delete | Observe risk of fresh tombstone deleting newer data |
| Client and driver both retrying | Configure attempt limits | Prevents unintended request storms |

To inspect the CQL write timestamp of a scalar column:

~~~sql
SELECT status, WRITETIME(status), TTL(status)
FROM commerce_ks.orders_by_customer_day
WHERE customer_id = ?
  AND order_day = ?
  AND placed_at = ?
  AND order_id = ?;
~~~

`WRITETIME(status)` returns the write timestamp in **microseconds**; `TTL(status)` shows remaining seconds when the column has a TTL. These are observation tools, **not a complete proof of every request ever processed**, since Cassandra retains only effective state per storage semantics.

Also monitor timeouts/unavailable errors, retries, p95/p99 latency, duplicate records by business ID, LWT conflict counts, and commands requiring reconciliation. Never log sensitive data or full payment payloads.

## 20. Checklist Before Enabling Retries on an Operation

- [ ] A fixed **business command ID / idempotency key** persists across retries.
- [ ] Full primary key and CQL values are generated **once**, never generating fresh UUIDs or timestamps on retry of the same command.
- [ ] Operation is classified as scalar assignment, counter, list append, set mutation, delete, or LWT.
- [ ] **Write timestamps**, clocks, concurrent writes, and risk of stale updates overwriting newer ones are evaluated.
- [ ] If TTL is used, retention deadlines and replay effects are understood.
- [ ] Partial updates are used when modifying a single column rather than assuming dirty checking.
- [ ] LWT or state machines guard conditional business transitions.
- [ ] `applied=false` on an LWT retry is never assumed to prove the first attempt failed.
- [ ] External side effects have independent deduplication safeguards.
- [ ] Driver retry policies, idempotency flags, backoff, deadlines, and gateway retries are coordinated.
- [ ] Read/reconciliation paths handle write timeouts with uncertain outcomes.
- [ ] Failure modes are tested on a test cluster while observing metrics and actual data.

## 21. Self-Check

**Q1.** Why is a timeout on an `INSERT` insufficient to conclude Cassandra wrote nothing?

**Answer:** Replicas may have applied the mutation before the response was lost or timed out; the client only knows it did not receive enough acknowledgments in time.

**Q2.** Is retrying the same order while generating a new `order_id` still idempotent?

**Answer:** Not for the order record: the primary key changes, so Cassandra can create a new row. Use a stable ID for the same command.

**Q3.** Why can retrying `SET views = views + 1` produce wrong results?

**Answer:** Counter increments are not idempotent; if the first attempt succeeded, a retry increments the count a second time.

**Q4.** Why can assigning a new write timestamp to an old retry overwrite state just updated by another writer?

**Answer:** Cassandra reconciles cell versions by timestamp. A retry carrying a higher timestamp can win even though it belongs to an earlier business command.

**Q5.** With `UPDATE ... IF status='NEW'`, the first attempt succeeds but the response is lost; can the retry return `applied=false`?

**Answer:** Yes. The status is no longer `NEW` after the first attempt. Check the request ID, stored status, or ledger instead of treating `false` as proof that the first attempt failed.

**Q6.** Why doesn't a fixed TTL=86400 seconds automatically preserve the exact same expiration deadline when a command is replayed?

**Answer:** TTL depends on the time and semantics of the written value; replays can shift expiration. If retention follows an absolute deadline, implement an explicit deadline calculation/verification policy.

**Q7.** Does `repository.save(entity)` guarantee writing only modified Java properties like JPA dirty checking?

**Answer:** Not by default. Mapped writes can include multiple properties in the statement; when only one column should change, use an explicit partial update.

**Q8.** Does calling `setIdempotent(true)` ensure a payment gateway charges only once?

**Answer:** No. That flag guides the driver's Cassandra statement retries; external business effects require their own idempotency keys and control flows.

---

**Remember:** retrying a Cassandra operation must **preserve command identity and update semantics**, not merely re-execute the same code. Timeouts leave write outcomes ambiguous; `INSERT`/`UPDATE` normally upsert by primary key; Cassandra resolves conflicts using **per-cell write timestamps**. Value-assigning operations with stable inputs can be designed idempotently; counters, list appends, TTLs, `DELETE`s, and conditional transitions require specific semantic analysis. Use **LWT/state machines/idempotency keys**, bounded retries, and reconciliation where needed, keeping in mind that CL, repositories, and `CassandraTemplate` **do not automatically provide workflow-wide exactly-once effects**.
