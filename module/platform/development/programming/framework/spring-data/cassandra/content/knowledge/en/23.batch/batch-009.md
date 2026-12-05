# Batch Failures, Uncertain Outcomes, and Retryability in Spring Data Cassandra

In **Spring Data Cassandra**, a service may need to write multiple mutations tied to a single business operation: an order by ID, a read view by customer, and a status for the UI. It is tempting to put all of them into a **CQL batch** and treat the batch as a "transaction". Yet Cassandra is a distributed system: **batches carry different guarantees than RDBMS transactions**, and when a request times out or the connection drops, the client may **not know for sure** which mutations were applied.

This lesson belongs to the **Batch** chapter of the **SPRING_DATA_CASSANDRA** module. The focus is on error classification, reasoning about uncertain outcomes (*unknown/ambiguous outcomes*), deciding whether to retry, designing idempotency, controlling batch sizes, and testing failures on a multi-node cluster. Examples use **CQL, a Spring-managed `CqlSession`, `CqlTemplate`, and application-level entities/repositories**.

> **Core principle:** Never answer "the batch failed so data didn't change" based solely on a timeout error. You must distinguish **request never executed**, **request partially received**, **logged batch recorded in the batchlog**, **mutations sent to replicas**, and **whether the response reached the client**.

## 1. Why Are Batches Not SQL Transactions?

A relational transaction leads developers to expect `BEGIN TRANSACTION` → multiple statements → `COMMIT` or `ROLLBACK` with ACID guarantees matching an isolation level. CQL batch **does not have an equivalent meaning**.

Cassandra provides:

- **`LOGGED BATCH`:** groups mutations and uses the **batchlog** when needed to support **eventual delivery atomicity** for an accepted batch. It does not provide general isolation: concurrent queries can observe partial changes while mutations are being applied.
- **`UNLOGGED BATCH`:** does not write a batchlog protecting mutations across multiple partitions. If a mid-flight failure occurs, **some partitions may be written while others are not**. For mutations in the same partition, Cassandra can optimize and provide local atomicity under single-partition batch conditions.
- **`COUNTER BATCH`:** dedicated to counter mutations, with distinct characteristics and limits; retrying a counter increment risks **double-incrementing**, and must never be reasoned about like a regular upsert.

The primary goal of CQL batch is **grouping mutations with atomicity relationships**, not automatically speeding up bulk ingestion. Putting thousands of writes into a multi-partition logged batch typically adds coordination/batchlog overhead and creates hot coordinators.

| Desired Behavior | LOGGED Batch | Multi-Partition UNLOGGED Batch | Traditional RDBMS Transaction |
| --- | --- | --- | --- |
| Send multiple mutations in one request | Yes | Yes | Yes |
| Recover to complete accepted/logged batch mutations | Has batchlog mechanism | No batchlog | Uses RDBMS transaction log |
| Isolation: readers cannot see intermediate state | **Not generally guaranteed** | **Not guaranteed** | Depends on isolation level |
| Auto-rollback all mutations on client timeout | **No** | **No** | Cannot infer from timeout alone; must check commit |
| Prevent duplicate external side effects | No | No | Does not cover external systems automatically |
| Auto-increase throughput with large batches | No | No | Not a general conclusion |

**Important note:** Even with a logged batch, "atomicity" should not be interpreted as "every node and every reader sees all mutations at the exact same instant". During network or coordinator failures, part may apply before the rest completes via the batchlog; instantaneous visibility and final converged state are two separate questions.

## 2. Example Setup: Two Tables for Two Read Paths

Suppose an order service serves two access patterns:

1. `orders_by_id` — look up an exact order by `order_id`.
2. `orders_by_customer_day` — list a customer's orders on a given day, newest first.

```sql
-- Assume keyspace commerce already exists with an appropriate replication strategy.
CREATE TABLE commerce.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    order_day date,
    created_at timestamp,
    status text,
    total_amount decimal
);

CREATE TABLE commerce.orders_by_customer_day (
    customer_id uuid,
    order_day date,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id, order_day), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

The second table has composite partition key `(customer_id, order_day)`; two clustering columns handle ordering and prevent collisions when orders share the same `created_at`. Computing the day in UTC vs. a business timezone must be decided consistently before writing.

Creating an order requires writing both tables:

```sql
BEGIN LOGGED BATCH

    INSERT INTO commerce.orders_by_id
    (order_id, customer_id, order_day, created_at, status, total_amount)
    VALUES (
        11111111-1111-1111-1111-111111111111,
        22222222-2222-2222-2222-222222222222,
        '2026-11-25',
        '2026-11-25T09:00:00Z',
        'NEW', 250000.00
    );

    INSERT INTO commerce.orders_by_customer_day
    (customer_id, order_day, created_at, order_id, status, total_amount)
    VALUES (
        22222222-2222-2222-2222-222222222222,
        '2026-11-25',
        '2026-11-25T09:00:00Z',
        11111111-1111-1111-1111-111111111111,
        'NEW', 250000.00
    );

APPLY BATCH;
```

These are **two different partitions**: one partition by `order_id`, one partition by `(customer_id, order_day)`. Even in the same keyspace, they do not become one partition and do not gain simultaneous isolated visibility just by being placed in a batch.

### 2.1. Reconciliation Queries After Writing

```sql
SELECT order_id, customer_id, status, total_amount
FROM commerce.orders_by_id
WHERE order_id = 11111111-1111-1111-1111-111111111111;

SELECT created_at, order_id, status, total_amount
FROM commerce.orders_by_customer_day
WHERE customer_id = 22222222-2222-2222-2222-222222222222
  AND order_day = '2026-11-25';
```

These two reads are **two separate requests**, each observing data per its own CL/replicas; they do not form a cross-table snapshot transaction. If the batch just timed out, reconciliation may require bounded retries/polling and a clear terminal strategy, rather than reading once and declaring all mutations done.

## 3. Logged Batches and the Batchlog: Understanding the Guarantee

For batches writing multiple partitions, a logged batch normally records batch info in the **batchlog** before sending mutations to target replicas. If the coordinator fails after the batchlog is durably stored, replay can resend unfinished mutations.

```mermaid
flowchart TD
    A["Client sends LOGGED BATCH"] --> B["Coordinator receives request"]
    B --> C["Write batchlog per protocol"]
    C --> D["Distribute mutations to partitions A/B"]
    D --> E["Replicas acknowledge per CL"]
    E --> F["Client receives success response"]
    D --> FAIL["Coordinator/network failure midway"]
    FAIL --> REPLAY["Batchlog replay can complete missing mutations"]
    REPLAY --> VERIFY["Final state after system converges"]
```

This diagram illustrates the idea, not the exact RPCs across all Cassandra versions. **Never equate the moment the client receives an exception with the coordinator rolling back.**

### 3.1. Two Distinct Moments in a Logged Batch

- **Batch recording moment:** Cassandra accepted/logged enough data to support completing the mutations under logged-batch mechanics.
- **Reader observation moment per mutation:** different replicas and partitions may not yet be updated or returning the new state simultaneously.

For instance, Reader A can see the order in `orders_by_id` while Reader B right afterward does not yet see it in `orders_by_customer_day`. This alone does not prove the batchlog lost data or violated the *eventual batch atomicity* contract. You must know which response occurred, which CL was used, and whether the system has had time to replay/converge.

### 3.2. Where Might a Timed-Out Logged Batch Actually Be?

| Possible Failure Point | What the Client Typically Sees | What Cannot Be Concluded From Error Alone |
| --- | --- | --- |
| Request never left client | Client error before sending. | Do not claim Cassandra wrote it; yet you must verify it truly wasn't sent. |
| Connection lost while sending | Timeout / network error. | Unknown whether coordinator received enough of it. |
| Coordinator received, batchlog write uncertain | Timeout / unavailable / error. | Cannot infer no mutation reached any replica. |
| Batchlog written, one mutation applied | Timeout / connection lost. | Cannot treat as rollback; replay may complete it. |
| All mutations applied, response lost | Timeout / connection lost. | Cannot infer the batch failed at the data layer. |
| Client receives success | No exception. | Does not imply snapshot isolation or instant sync across all replicas. |

Under prolonged outages, "will complete" still depends on cluster health, recovery, and operations. Never turn the batchlog mechanism guarantee into an **absolute deadline promise** for every reader.

### 3.3. The Batchlog Is Not a Business Queue

The batchlog serves **Cassandra mutation recovery**; it does not replace:

- A durable business event log for replaying product workflows.
- An HTTP request's idempotency key.
- An outbox/CDC protocol to sync Kafka, send emails, or process payments.
- A reconciliation tool for read tables after migrations.
- An audit log traceable back to user requests.

You cannot read the batchlog as a business task list to decide "has the email been sent yet?".

## 4. Unlogged Batches: When Is Only Part Written?

`UNLOGGED BATCH` avoids batchlog overhead. This can make sense when mutations share **one partition** and the system does not need a multi-partition logged batch. However, with the two read tables in Section 2, mutations target two different partitions; if a node/coordinator drops mid-execution, the system can leave behind:

| `orders_by_id` | `orders_by_customer_day` | Interpretation |
| --- | --- | --- |
| Has row | Has row | Both mutations likely succeeded. |
| Has row | No row | **Partial application** can happen. |
| No row | Has row | **Partial application** can also happen. |
| No row | No row | Data not observed yet; does not prove the request was never sent. |

With a **logged batch**, do not assume intermediate states are invisible to readers; the crucial difference is that the **batchlog aims to complete mutations** once recorded, whereas multi-partition unlogged batches lack that mechanism.

### 4.1. One Partition or Multiple Partitions?

Example table with keys:

```sql
CREATE TABLE commerce.order_events_by_order (
    order_id uuid,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY (order_id, occurred_at, event_id)
);
```

Two `INSERT`s with the **same `order_id`** and different clustering columns belong to **one partition** of this table. That is a reasonable use case for a small same-partition batch if grouping mutations is genuinely justified.

Conversely:

- Two different `order_id`s → two partitions.
- One `order_id` in `orders_by_id` and one `customer_id` in `orders_by_customer_day` → two partitions in different tables.
- Multiple rows with the same `customer_id` and different `order_day` in a table with partition key `(customer_id, order_day)` → multiple partitions.

**Never judge partitions merely by "same business entity" or same tenant.** Always check the exact `PRIMARY KEY` definition.

### 4.2. Do Not Mechanically Use UNLOGGED for Bulk Throughput

A massive multi-partition batch can cause hot coordinators, timeouts, and batch-size warnings; replicas still must process mutations proportional to data volume. When the goal is simply ingesting 100,000 independent records, consider **prepared statements + async requests with bounded concurrency** instead of packing them into a giant batch.

## 5. Counter Batches: Retries Can Double the Effect

Cassandra provides `COUNTER BATCH` for updates on counter columns. Counter increments are **not idempotent**:

```sql
CREATE TABLE commerce.daily_counters (
    counter_day date PRIMARY KEY,
    requests counter
);

BEGIN COUNTER BATCH
    UPDATE commerce.daily_counters
    SET requests = requests + 1
    WHERE counter_day = '2026-11-25';
APPLY BATCH;
```

If the first attempt applied and the response was lost, a single retry can move `N` to `N+2` instead of `N+1`.

- Counter batches must not arbitrarily mix counter mutations with regular mutations.
- Counters do not share the idempotency model of an `INSERT` with deterministic values.
- Never force `isIdempotent=true` on a counter batch.
- If the business requires counting **exactly once per event**, consider recording event IDs separately and building a deduplicated summary/projection table, rather than expecting counter retries to be safe.

**Never treat `COUNTER BATCH` as a variant of `LOGGED BATCH` to rescue uncertain increments.** It has its own semantics and cannot cure double-application on retry.

## 6. Return Values: Success, Condition False, and Timeout Are Three Distinct States

Distinguish:

1. **Success with response:** the driver received acknowledgment matching the statement contract and CL. Does not mean readers across all partitions/replicas immediately see a unified snapshot.
2. **Condition failure with response:** with LWT/conditional statements, Cassandra can return `[applied] = false`. The condition was not met; this is **not a timeout**.
3. **Exception / timeout / lost response:** write status may be **unknown from the client's perspective**. Classify the error and reconcile against the business contract.

```mermaid
flowchart TD
    START["Send batch/request"] --> RESULT{"Valid response received?"}
    RESULT -->|"Yes"| OK{"Has IF/LWT?"}
    OK -->|"No"| ACK["ACK per CL; no update count"]
    OK -->|"Yes"| APPLIED{"[applied]?"}
    APPLIED -->|"true"| COMMIT["Condition accepted"]
    APPLIED -->|"false"| CONFLICT["Condition unmet"]
    RESULT -->|"No, timeout/network error"| UNKNOWN["Uncertain outcome"]
    UNKNOWN --> RECON["Reconcile; retry only when safe"]
```

### 6.1. ResultSet.wasApplied() Is Not "Number of Rows Written"

Java driver provides `ResultSet.wasApplied()` to read the application status of conditional operations. For statements **without an IF condition**, `wasApplied()` normally returns `true` per API semantics — not a count of rows written or proof that records existed beforehand.

Therefore:

```java
// Understand the result accurately for each statement type:
ResultSet result = session.execute(batch);
boolean applied = result.wasApplied();
```

**Do not write:** "`applied==true` means two existing rows were updated and all readers see them simultaneously." For a regular batch, watch the **response/CL**, not a JDBC affected-row count.

### 6.2. Conditional Batches Are Not a Universal Cure

Cassandra may support conditional batches under strict partition-scope and syntax constraints depending on version. Never assume an LWT batch can provide an arbitrary CAS transaction across multiple tables/partitions.

If the problem requires "create order only if `order_id` does not yet exist", `INSERT ... IF NOT EXISTS` on the **primary business key** may be needed. Yet populating a read table in another partition still needs a **data propagation and recovery** plan. LWT on the primary table **does not automatically make a write to the read table atomic alongside it**.

## 7. Driver Exception Types and Their True Meanings

Java driver 4.x exceptions to distinguish:

| Error / Situation | Typical Meaning | Can It Be Treated as "Nothing Written"? |
| --- | --- | --- |
| `UnavailableException` | Not enough live replicas to satisfy CL when coordinator evaluated. | Do not extrapolate across full lifecycle/retries; inspect specific request. |
| `WriteTimeoutException` | Replicas did not acknowledge enough before timeout. | **No.** Some mutations may already have applied. |
| `ReadTimeoutException` during reconciliation | Did not receive enough read responses. | **No.** Do not conclude data is absent. |
| `DriverTimeoutException` or connection drop | Client received no complete response within deadline. | **No.** Server may have processed it. |
| CQL syntax / invalid query error | Invalid query or schema mismatch. | Not a reason for infinite retries; fix query/schema. |
| `[applied]=false` on conditional LWT | Condition not met. | Known outcome about the condition, not an unknown outcome. |

Exact exceptions can vary by Cassandra and Java driver version. **Never write `catch (RuntimeException) { retry(); }`**: retrying every error creates useless load and risks duplicate effects.

### 7.1. Distinguish Availability From Business Correctness

For example, with RF = 3, writing at `LOCAL_QUORUM` needs 2 replicas in the local DC to acknowledge. If a node is slow:

- Coordinator sends the mutation.
- One replica writes successfully.
- The second replica responds after the timeout.
- Client receives `WriteTimeoutException`.

The client's exception **is insufficient to prove** whether one or two replicas wrote, or whether the batchlog already recovered / is recovering the mutation group. Never conclude "business order was not created" from a single exception.

### 7.2. Error Classification Before Retrying

Classify using these questions:

1. Was the request **definitely not sent**, or could it have crossed the network?
2. Is this a **permanent error** (invalid CQL, missing permissions) or a **transient error** (temporary replica shortage/timeout)?
3. Is the mutation **idempotent or non-idempotent**?
4. Is the batch **LOGGED/UNLOGGED/COUNTER**, and how many partitions does it touch?
5. Does it involve TTL, timestamps, versions, CAS, counters, collection mutations, or side effects outside Cassandra?
6. Is there an **opId/idempotency key** available for reconciliation?
7. On retry, could it emit duplicate business events or regress state?

A "transient" error **does not automatically** mean "retrying immediately is safe".

## 8. Idempotency: Prerequisite for Controlled Retries

An **idempotent** operation is one where re-executing the same action does not corrupt the business state it intends to produce. In Cassandra, distinguish **value-level idempotency** from **metadata/side-effect idempotency**.

| Mutation Kind | Risk on Retry | Assessment |
| --- | --- | --- |
| `INSERT` same full key, same deterministic values | May be safe for business value, yet timestamp/TTL can change. | **Idempotent only once concurrency/TTL are accounted for.** |
| `UPDATE state='PAID' WHERE key=?` | Rewrites same value; could overwrite a newer version if a retry arrives late. | Needs version/timestamp protocol if multiple writers exist. |
| `DELETE FROM ... WHERE full_key=?` | Re-deleting may not alter final logical state; tombstone/timestamp still updates. | Usually easier to retry than counters; still analyze concurrency. |
| `UPDATE counter = counter + 1` | Increments a second time. | **Not idempotent.** |
| `list_col = list_col + [?]` | Can append the element again. | **Not idempotent** for lists. |
| `INSERT/UPDATE ... USING TTL 600` | Each rewrite can refresh expiration. | Not idempotent if the contract requires a fixed expiry time. |
| `INSERT ... IF NOT EXISTS` | Subsequent attempt can return `[applied]=false` even if the first succeeded. | Requires reconciliation by business ID. |
| `UPDATE ... IF version=3` | Retry can return false after the first attempt bumped version. | Must re-read/reconcile; do not treat false as initial failure. |

### 8.1. TTL Changes Whether "Rewriting Identical Data Is Safe"

Suppose an item must expire at exactly **12:00**. First write happens at 11:50 with `TTL 600`, then the response is lost. Client retries at 11:52 with the **same TTL 600**:

- First write: intended expiry near 12:00.
- Retry write: value is rewritten and can expire near **12:02**.
- Business value didn't change, yet the **retention contract shifted**.

The fix is storing a business-fixed **expiresAt**, recomputing remaining TTL on each write, or designing appropriate reconciliation. Once past the deadline, never retry a write with a fresh TTL that "resurrects" data outside policy.

### 8.2. Timestamps Help, But Are Not a Silver Bullet

Some mutations use explicit CQL timestamps to maintain ordering and prevent retries from arbitrarily creating new versions:

```sql
BEGIN LOGGED BATCH USING TIMESTAMP 1795597200000000
    UPDATE commerce.orders_by_id
    SET status = 'PAID'
    WHERE order_id = 11111111-1111-1111-1111-111111111111;
APPLY BATCH;
```

CQL write timestamps are in **microseconds since Unix epoch**. The number above only illustrates syntax; never hardcode fixed timestamp literals in production applications.

However:

- Timestamps do not replace `IF version=?` when optimistic concurrency is required.
- A future timestamp can block valid subsequent writes from winning.
- A retry with the same timestamp yet **different values** can trigger unpredictable tie-breaking rules.
- TTL still carries expiration-time semantics; **keeping the same timestamp does not prove every TTL retry is safe**.
- Never use unsynchronized client clocks or wrong units.

**Only use explicit timestamps when backed by a designed and verified protocol.**

## 9. Java Driver Example With a Spring-Managed CqlSession

`CassandraRepository` and `CassandraTemplate` excel at entity mapping. To explicitly demonstrate batch type and bound statements, we use **Java driver 4.x** via a Spring-created and managed `CqlSession`.

### 9.1. Prepared Statements and a Small LOGGED Batch

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

import org.springframework.stereotype.Service;

@Service
public class OrderBatchWriter {

    private final CqlSession session;
    private final PreparedStatement insertById;
    private final PreparedStatement insertByCustomerDay;

    public OrderBatchWriter(CqlSession session) {
        this.session = session;
        this.insertById = session.prepare(
            "INSERT INTO commerce.orders_by_id " +
            "(order_id, customer_id, order_day, created_at, status, total_amount) " +
            "VALUES (?, ?, ?, ?, ?, ?)"
        );
        this.insertByCustomerDay = session.prepare(
            "INSERT INTO commerce.orders_by_customer_day " +
            "(customer_id, order_day, created_at, order_id, status, total_amount) " +
            "VALUES (?, ?, ?, ?, ?, ?)"
        );
    }

    public void create(OrderToCreate order) {
        // Use the exact same business key values across both read paths.
        BatchStatement batch = BatchStatement.builder(DefaultBatchType.LOGGED)
            .addStatement(insertById.bind(
                order.orderId(), order.customerId(), order.orderDay(),
                order.createdAt(), "NEW", order.totalAmount()
            ))
            .addStatement(insertByCustomerDay.bind(
                order.customerId(), order.orderDay(), order.createdAt(),
                order.orderId(), "NEW", order.totalAmount()
            ))
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .build();

        // An exception/timeout here DOES NOT prove the batch rolled back.
        session.execute(batch);
    }

    public record OrderToCreate(
        UUID orderId,
        UUID customerId,
        LocalDate orderDay,
        Instant createdAt,
        BigDecimal totalAmount
    ) {}
}
```

This example shows:

1. Prepared statements are prepared at service construction, not per request.
2. Both mutations bind **exact CQL types**: `uuid`, `date`, `timestamp`, and `decimal`.
3. Batch type is `LOGGED`; regular CL here is `LOCAL_QUORUM` (requiring actual RF/topology support).
4. There is no "Java rollback" if `session.execute(batch)` times out.
5. `OrderToCreate` should be constructed from validated data with a **fixed orderId across all retries**.

This code illustrates sending a batch; it **does not yet include idempotency, unknown-outcome handling, or external-to-Cassandra events**. Do not use it verbatim as a complete production order-creation protocol.

### 9.2. Deliberately Choosing Batch Type

```java
// When all mutations are verified to share one partition,
// consider a small unlogged batch if it fits the access pattern.
BatchStatement unlogged = BatchStatement
    .builder(DefaultBatchType.UNLOGGED)
    .addStatement(firstBoundStatement)
    .addStatement(secondBoundStatement)
    .build();
```

`firstBoundStatement` and `secondBoundStatement` above are `BoundStatement`s prepared by the application for **the same partition**. Never reuse sample code to group two different partitions without evaluating partial failure.

If you merely want to send many **independent** operations for throughput, separate prepared requests with bounded concurrency usually beat large batches.

### 9.3. Never Blindly Set isIdempotent

Java driver uses **idempotence** metadata and its retry policy to decide when retries are allowed. Mark a request/batch idempotent only when **every mutation** is genuinely safe to re-run under contention, timestamps, TTLs, counters, LWTs, and real workflows.

**Never mark all batches idempotent** via global config just to "see fewer errors". Doing so can turn a timeout into silent duplicate mutations the application fails to notice.

## 10. Spring Data Cassandra: Mapping-Layer Batches Do Not Alter Semantics

Spring Data Cassandra wraps Cassandra in abstractions, yet batch behavior is still determined by Cassandra. Depending on version, applications can use `CassandraTemplate` **batch operations** to group entity operations, or `CqlTemplate`/`CqlSession` for finer CQL control.

Do not confuse:

- `repository.saveAll(entities)` is an API to save a set of entities; **it is not automatically an ACID logged batch** across multiple partitions.
- `@Transactional` in a service **does not turn Cassandra mutations into an RDBMS transaction** with multi-table rollback.
- A template batch operation **does not guarantee readers see all changes simultaneously**.
- Statement consistency and timeout options affect ACKs/waiting, not duplicate writes on retry.

### 10.1. What Information Should the Service Layer Hold?

A create command can be modeled as:

```java
import java.time.Instant;
import java.util.UUID;

public record CreateOrderCommand(
    UUID operationId,
    UUID orderId,
    UUID customerId,
    Instant createdAt,
    String requestedBy
) {}
```

Where:

- `operationId` identifies **one business request**, stable across retries.
- `orderId` is the order's primary key, also stable across retries.
- `createdAt` is fixed on the initial attempt, never re-read via `Instant.now()` on each retry.
- `requestedBy` supports authorization/auditing; never dump sensitive fields arbitrarily into logs.

When an HTTP client retries after a timeout, **never generate a new UUID** treating it as the same creation attempt. That creates two separate orders regardless of whether the CQL batch is idempotent.

## 11. Designing Reconciliation When Outcomes Are Unknown

Suppose the client gets a timeout after sending a logged batch to create an order. The application has four options:

1. **Wait / re-check:** read the source table and read table by exact keys, with backoff and a deadline.
2. **Retry an idempotent mutation:** only after thoroughly analyzing timestamps, TTLs, concurrency, and ensuring no counters/list appends.
3. **Feed into a repair workflow:** if the source record exists yet a read table is missing it, re-apply the projection per version/operationId rules.
4. **Mark the request in-progress:** API returns `202 Accepted` with an operation ID and status-polling endpoint, instead of claiming create failed or succeeded when uncertain.

### 11.1. A State Machine for Order Creation Requests

```mermaid
flowchart TD
    A["Receive CreateOrder(opId, orderId)"] --> B{"Op already has terminal state?"}
    B -->|"Yes"| DONE["Return stored result"]
    B -->|"No"| C["Send batch with fixed keys"]
    C --> R{"Response received?"}
    R -->|"Success"| S["Confirm state per contract"]
    R -->|"Timeout/network error"| U["UNKNOWN: cannot report rollback"]
    U --> CHECK["Read/reconcile by ID + opId"]
    CHECK --> D{"Desired data complete?"}
    D -->|"Yes"| S
    D -->|"No/uncertain"| RETRY["Safe retry or repair worker"]
    RETRY --> CHECK
    CHECK -->|"Deadline exceeded"| PENDING["PENDING_RECONCILIATION"]
```

This does not mean every application must build a new operation-status table; it is an architectural pattern when business rules require durable request tracking. This lesson does not require adding files or changing production schemas.

### 11.2. Reconciliation Must Compare Content, Not Just Existence

For a fixed `orderId`, check:

- Does `orders_by_id` have the row, and do `customerId`, `orderDay`, `createdAt`, `status`, and `totalAmount` match?
- Does `orders_by_customer_day` have the row under the **full matching key**?
- Do both copies share the same business version/status per contract?
- Did stale retry data or another workflow overwrite a column?
- If one read path is missing, is auto-repair safe or should an alert fire for workflows with external side effects?

Both tables can eventually converge on final state without sharing the same "observation instant". Never use a single `LOCAL_ONE` read during a cluster outage as definitive proof that a mutation does not exist.

### 11.3. Why One Immediate Re-Read Is Insufficient

With a logged batch:

- Batchlog replay may still be in progress.
- A low-CL read may hit a replica that hasn't received the mutation yet.
- Temporarily unreachable nodes may need hints/repair.
- Concurrent writes may be altering values.

Reconciliation therefore needs **bounded duration, backoff retries, appropriate CL, and clear exit criteria**. If still uncertain past the deadline, move the request to pending/ticket handling; never silently claim "rolled back".

## 12. Retry Policies: Never Let Automatic Retries Hide Problems

Retries can originate at multiple layers:

- **Java driver retry policy** based on errors and statement metadata.
- **Spring Retry/Resilience4j** or service-layer interceptors.
- **HTTP clients** retrying on 502/504 or timeouts.
- **Message broker consumers** redelivering unacknowledged events.
- **Schedulers/workers** re-running failed jobs.

When these retry layers stack, one logical operation can hit Cassandra **far more times than expected**.

### 12.1. Minimum Rules

1. Keep **operation IDs and business primary keys** immutable across retries.
2. Retry only **transient** errors; schema/permission/invalid-CQL errors require fixing root causes.
3. Base retries on **proven idempotency**, not merely the `INSERT` keyword.
4. Cap attempt counts with **exponential backoff + jitter**, max total wait, and circuit breakers where needed.
5. Set sensible client and driver timeouts so retries never exceed API SLAs.
6. Never blindly retry non-idempotent counter/list operations.
7. For conditional mutations, distinguish **CAS false** from **ambiguous timeouts**.
8. Log operation ID, trace ID, batch type, mutation count, CL, and exception class; **never log raw secrets or sensitive payloads**.
9. When retries cannot guarantee completion within deadline, route to **reconciliation/dead-letter** handling.
10. Verify which layer actually owns retries to prevent multi-layer retry amplification.

### 12.2. Example Business-Layer Deduplication

An order-creation API should accept a client-supplied `Idempotency-Key` or assign a durable `operationId`. When a request arrives with the same key:

- If the operation already completed, return the prior result.
- If still processing, return in-progress status or wait within bounds.
- If state is unknown, reconcile by `orderId`/operation ID before issuing a new command.
- If a payload with the same key carries **different content** (changed `customerId` or amount), reject or return conflict; never silently treat it as identical.

**An idempotency key does not guarantee atomicity** when checked/written across multiple Cassandra tables. If strict "at most one request wins" is needed, you may need a dedicated operations table with `INSERT ... IF NOT EXISTS` on a consistent key, plus a continuation protocol to finish projections. Coordinating payments/emails requires a dedicated workflow.

## 13. Atomicity Without Isolation: Reading While a Batch Applies

Suppose a batch writes:

1. `orders_by_id.status = 'PAID'`.
2. `orders_by_customer_day.status = 'PAID'`.

A reader fetching order details may see `PAID`; a reader fetching the list right then may see `NEW`. Even if the logged batch eventually completes, **readers can witness intermediate states**.

```mermaid
sequenceDiagram
    participant W as Writer
    participant C as Cassandra
    participant A as Detail API
    participant B as List API

    W->>C: LOGGED BATCH status=PAID to both tables
    C-->>A: orders_by_id already shows PAID
    C-->>B: orders_by_customer_day may still show NEW
    Note over A,B: No snapshot isolation across two read paths
    C-->>W: ACK or timeout depending on timing
    Note over C: Batchlog/reconciliation may continue
```

**Never rely on "both tables updated in the same batch" as an invariant that must hold instantaneously on every request.** If the UI requires exact immediate payment status, read the authoritative source table by ID rather than a lagging denormalized view, or use a version/projection-watermark protocol.

### 13.1. Batches Do Not Provide Business Ordering Either

Sending a batched request does not serialize concurrent writers in request arrival order. Cassandra reconciles data by timestamps and CQL rules, while LWT provides conditional coordination via `IF` within supported bounds.

For example, two services concurrently update `status` from `NEW` to `PAID` or `CANCELLED`. Relying solely on a logged batch lets a late-arriving write win based on timestamp **in violation of the state machine**. Use conditional updates/version protocols or an explicit event model.

## 14. Defining Batch Success Properly in Business Logic

An order-creation method should never simply return:

```java
// API anti-pattern:
// return true;  // Because session.execute(batch) didn't throw.
```

Define clear levels:

| Level | What Is Actually Known | Used For |
| --- | --- | --- |
| `REQUEST_ACCEPTED` | System recorded the operation ID/command. | Initial API state; does not prove DB completion. |
| `BATCH_ACKNOWLEDGED` | Cassandra returned a valid response at CL. | Confirms call completed per request protocol. |
| `SOURCE_VERIFIED` | Source table holds expected data at specified read/CL. | Flows requiring read-after-write. |
| `PROJECTION_VERIFIED` | Read table reflects source data accurately. | List screens / secondary access paths. |
| `BUSINESS_COMPLETED` | Required external side effects processed per protocol. | Payments, emails, inventory, shipping. |

Not every endpoint must wait for the final level. However, APIs and documentation must state **which contract level constitutes success**, potential lag, and how clients poll status after timeouts.

## 15. Testing: Targeted Simulation of Timeouts and Partial Failures

A unit test mocking `session.execute` to throw a timeout only verifies **exception-handling code**, not whether Cassandra applied or skipped mutations. Evaluating batch semantics requires **integration tests** against a real Cassandra cluster and, for node failures, a multi-replica environment.

### 15.1. Baseline on a Healthy Cluster

With the two tables from Section 2, an integration test can:

1. Generate fresh `orderId` and `operationId`.
2. Send a logged batch containing both inserts.
3. Read back `orders_by_id` and `orders_by_customer_day` using full partition keys.
4. Verify both contain identical business data.
5. Resend the same command if testing idempotency; verify timestamp/TTL and version rules hold.
6. Verify results/timeouts under the configured CL.

**Note:** This test only proves final state on a healthy cluster; it does not verify behavior under fault injection.

### 15.2. Illustrative JUnit 5 Happy-Path Test

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class OrderBatchIntegrationTest {

    @Autowired
    OrderBatchWriter writer;

    @Autowired
    CqlSession session;

    @Test
    void loggedBatchCanPopulateBothAccessPaths() {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        LocalDate day = LocalDate.parse("2026-11-25");
        Instant createdAt = Instant.parse("2026-11-25T09:00:00Z");

        writer.create(new OrderBatchWriter.OrderToCreate(
            orderId, customerId, day, createdAt,
            new BigDecimal("250000.00")
        ));

        Row byId = session.execute(
            com.datastax.oss.driver.api.core.cql.SimpleStatement.builder(
                "SELECT status, total_amount FROM commerce.orders_by_id " +
                "WHERE order_id = ?")
                .addPositionalValue(orderId)
                .build()
        ).one();

        Row byCustomer = session.execute(
            com.datastax.oss.driver.api.core.cql.SimpleStatement.builder(
                "SELECT status, total_amount FROM commerce.orders_by_customer_day " +
                "WHERE customer_id = ? AND order_day = ? " +
                "AND created_at = ? AND order_id = ?")
                .addPositionalValues(customerId, day, createdAt, orderId)
                .build()
        ).one();

        assertNotNull(byId);
        assertNotNull(byCustomer);
        assertEquals("NEW", byId.getString("status"));
        assertEquals("NEW", byCustomer.getString("status"));
        assertEquals(0, new BigDecimal("250000.00")
            .compareTo(byId.getBigDecimal("total_amount")));
    }
}
```

This illustrative test assumes keyspace/tables exist and the Spring context is properly configured. Real test suites should also assert `total_amount` on the second table, local DC/RF, retry policies, and read/write permissions rather than checking only one field.

### 15.3. Fault-Injection Matrix

| Scenario | How to Induce in a Test Cluster | What to Observe |
| --- | --- | --- |
| All replicas healthy | Run normal batch. | Success response, data present in both read paths. |
| One slow replica | Controlled network latency/chaos. | CL, timeouts, observed data levels. |
| Coordinator dies after accepting batch | Stop node/coordinator at the right moment. | Ambiguous response, batchlog/replay, eventual convergence. |
| Client disconnects while waiting | Drop connection or use test proxy. | Client sees error; DB may already have written. |
| Multi-partition UNLOGGED on error | Induce appropriate failure. | Only one table may contain a row. |
| Counter increment retry | Simulate lost response. | Risk of double-increment; tests must forbid blind retries. |
| TTL retry during delay | Use short TTL against deadline. | Does lifetime get extended? |
| Two writers editing status concurrently | Concurrent cluster updates. | Last-write-wins vs. CAS/version protocol. |

**Never use a single-node Cassandra container to draw conclusions about batchlog behavior when replicas or coordinators fail.** It is great for testing CQL/mappings, yet fault-tolerance tests require multi-node topology/RF and proper fault-injection tooling.

### 15.4. Safe Fault-Injection Procedure

- Run only on a **test cluster**; never stop production nodes.
- Before testing, verify RF, DC/racks, node status, and CL; run `nodetool status` in authorized environments.
- Log operation ID, order ID, batch type, mutation count, query hash, coordinator if observable, and send/timeout timestamps.
- Inject faults **in a single controlled step**, confirming the fault actually took effect rather than guessing via `sleep`.
- Run bounded multi-attempt reconciliation and record intermediate states.
- Restore the cluster and verify repair/hints/batchlog per your version's runbook.
- Separate error types: `Unavailable`, timeout, network, invalid CQL, CAS false.
- If a test cannot reproduce a target failure state, report **not reproduced**; never fake a PASS.

## 16. System Observability and Batch Optimization

Cassandra emits warnings and enforces configured thresholds for batch sizes. Defaults change across versions/configurations, so never hardcode a universal limit like "every cluster allows at most N KB".

Monitor:

| Metric | Meaning |
| --- | --- |
| Batch size (bytes) and mutation count | Prevents coordinators from buffering/sending oversized batches. |
| Partition count inside batches | Signals risk of batches fanning out across many nodes. |
| p50/p95/p99 batch latency | Measures impact on SLAs. |
| `WriteTimeout`/`Unavailable` and retry rates | Detects replica/network failures and retry storms. |
| Batchlog replay backlog/latency | Tracks logged-batch completion after failures. |
| Tombstones, compaction, disk | Measures effects of repeated overwrites, TTLs, and deletes. |
| Hot partitions/coordinators | Alerts on skewed load distribution. |
| Skew between source and read tables | Measures reconciliation quality and projection lag. |
| Duplicate business operations | Audits idempotency via operation IDs/event IDs. |

### 16.1. Practical Operational Rules

1. **Keep batches small**, cap mutations/bytes, and require a clear reason for batching.
2. Avoid cross-partition batches solely to boost bulk write throughput.
3. Limit concurrent retries after major failures; use backoff/jitter and concurrency caps.
4. Never downgrade CL on the retry path just to lower error counts unless business logic allows and tests confirm.
5. Add integration tests for batches using TTLs, counters, collections, and conditional mutations if applicable.
6. Fix data modeling/hot partitions before "raising timeouts to let batches pass".
7. Monitor logged-batch replay health, not just service exception logs.

## 17. Anti-Patterns to Avoid

| Anti-Pattern | Why It Is Dangerous | Fix |
| --- | --- | --- |
| "Batch errored so it definitely rolled back" | Timeouts/client errors leave server outcome unknown. | Use unknown state + reconciliation. |
| "LOGGED is a multi-table ACID transaction" | No general isolation across partitions. | Design appropriate read models/protocols. |
| "UNLOGGED is faster for all bulk ingests" | Cross-partition unlogged batches can partially apply and still create hot coordinators. | Bounded-concurrency async prepared statements. |
| "Retry every exception three times" | Counters/lists/TTLs/LWTs aren't safely idempotent; invalid CQL never recovers. | Classify errors and verify idempotency. |
| "Driver `wasApplied()=true` means 2 rows updated" | ResultSet is not a JDBC update count. | Rely on response/CL, and read data if needed. |
| "Just rewrite TTL 600 on timeout" | Can extend lifetime past policy. | Use fixed business deadlines and remaining TTL. |
| "Regenerate UUID on retry to avoid colliding with old row" | Creates duplicate business entities. | Keep business IDs/operation IDs stable. |
| "Store only logs instead of operation state" | Logs don't build durable replay/reconciliation protocols. | Idempotency store, state machine, reconciliation. |
| "CQL batch guarantees email sends together" | Emails live outside the Cassandra batch. | Idempotent outbox/CDC/event workflow. |
| "Retry conditional writes without checking [applied]" | CAS false differs from timeout; retry can return false after initial success. | Handle result and current version. |
| "Adding `@Transactional` is enough" | Does not grant RDBMS rollback to Cassandra. | Understand each abstraction and design workflows. |

## 18. Scenario Exercises

**Exercise 1 — Logged batch timeout.** A service sends `BEGIN LOGGED BATCH` writing `orders_by_id` and `orders_by_customer_day`, then receives `WriteTimeoutException`. Can it assert both tables have no row? How should it respond to the HTTP client?

**Exercise 2 — Two-partition unlogged.** An `UNLOGGED` batch writes two partitions and a node fails. The lookup-by-ID table has the row, while the customer table does not. Is this a possibility you must plan for? How should it be fixed?

**Exercise 3 — Counters.** A counter batch incrementing `requests + 1` times out; the client retries immediately. What can happen to the final result? If exact-once per event is required, what architecture is needed?

**Exercise 4 — TTL.** Data is created at 11:50 and must expire at 12:00. What business bug can retrying `INSERT ... USING TTL 600` at 11:53 cause?

**Exercise 5 — LWT.** First attempt of `INSERT IF NOT EXISTS` times out; second attempt returns `[applied]=false`. Can you conclude the first attempt failed? Which identifiers must reconciliation check?

**Exercise 6 — ResultSet.** A regular batch returns a response with `wasApplied()` true. A developer logs "updated exactly two existing rows". What is wrong?

**Exercise 7 — Isolation.** Detail API reads `PAID` while List API reads `NEW` as a logged batch updates two tables. Can this happen, and is a single immediate `LOCAL_ONE` re-read enough to confirm permanent data corruption?

**Exercise 8 — Retry policies.** The driver retries a mutation when eligible; Spring Retry retries the method; the HTTP client also retries with a fresh UUID. Which layers introduce duplicate risks and what must be unified?

**Exercise 9 — Bulk import.** 50,000 unrelated orders are packed into one logged batch. Why is this not faster by default than many prepared async inserts?

**Exercise 10 — Test correctness.** A unit test mocks `session.execute` to throw a timeout and asserts the table is empty. Why does this assertion fail to prove server rollback? What kind of test is needed?

**Suggested Answers:**

1. No. The logged batch may have been accepted/logged in the batchlog or mutations may have applied despite the error response. Return an uncertain/in-progress status with operation ID and run controlled reconciliation.
2. Yes. Multi-partition unlogged batches have no batchlog protecting cross-partition atomicity. Design idempotent retries, reconciliation, or switch to an appropriate protocol.
3. It can increment twice. Record event IDs and use deduplication/projections if exact-once business counting is required.
4. Retrying can refresh TTL toward 12:03; compute remaining TTL from a fixed business deadline to avoid extending retention.
5. No. The first attempt may have created the row, causing the second to be rejected because the key already exists. Reconcile by `orderId`/`operationId` and payload.
6. `wasApplied` is not an affected-row count for unconditional requests; CQL upserts also do not prove two rows existed beforehand.
7. Yes. Batches do not provide general isolation across two partitions; an immediate single-replica read is insufficient to prove permanent divergence.
8. All three layers can retry; in particular, generating a new UUID in HTTP causes duplicates. Standardize on a single `operationId`/business ID, one bounded retry policy, and an idempotency assessment.
9. Giant batches incur batchlog/coordinator overhead, cause timeouts, and skew load distribution. Measure prepared async requests with sensible per-partition concurrency.
10. Mocks only test exception-handling code. You need multi-node cluster integration tests with fault injection, post-failure DB inspection, and recovery/reconciliation verification.

**Remember:** In Cassandra, **a logged batch supports atomicity at the eventual-application level, without providing RDBMS-style snapshot isolation**. **Unlogged batches** spanning multiple partitions can write partially; **counter batches** risk doubling increments on retry. When a client receives a **timeout**, execution outcome may be **unknown**; never claim rollback or resend blindly. Classify errors, verify idempotency, keep business keys stable, account for TTL/versioning, reconcile via partition-key queries, coordinate retries across layers, and test failures on a multi-node Cassandra cluster before deploying.

### Version Reference Documentation

- [Apache Cassandra — CQL BATCH statement](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra — Data consistency and replication](https://cassandra.apache.org/doc/stable/cassandra/architecture/dynamo.html)
- [Apache Cassandra Java Driver 4.x — Batch statements](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/statements/batch/)
- [Apache Cassandra Java Driver 4.x — Retry policy and idempotence](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/retries/)
- [Spring Data Cassandra — CQL template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html)
- [Spring Data Cassandra — Repository abstraction](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories.html)