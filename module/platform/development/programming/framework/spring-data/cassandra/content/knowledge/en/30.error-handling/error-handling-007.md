# Classifying Retryable Operations by Idempotency

## 1. Why Classify Before Retrying?

In an application using **Spring Data Cassandra**, operations flow through repositories, `CassandraTemplate`, or `CqlSession` to the Apache Cassandra cluster. The distributed cluster may have already received and applied a write command while the response was lost, the connection dropped, or the client timed out. Therefore, when encountering a timeout, the application **cannot simply assume the command never ran**.

Suppose an order-status service sends an update command. Cassandra writes the data, yet the response back to the service times out. If the service replays the command, there are two vastly different outcomes:

- `UPDATE ... SET status = 'PAID'`: writing the exact same value to the same record usually does not alter the intended business outcome.
- `UPDATE ... SET total = total + 1` on a `counter` column: running it again increments the total twice.

That is why **idempotency** is the central criterion when deciding which operations can be retried. This topic connects directly to error handling, query-driven table design, partition keys, consistency levels, and performance in Spring Data Cassandra; merely turning on retries without examining statement semantics can corrupt data.

After this lesson, you should be able to:

1. Distinguish *unknown-outcome* errors from errors guaranteed not to have executed.
2. Evaluate idempotency from **CQL + input data + timing constraints + business side effects**, not merely from API names like `save()`, `update()`, or `delete()`.
3. Mark statements accurately at the Java Driver level and set appropriate retry bounds.
4. Choose reconciliation or deduplication strategies for non-idempotent operations.

## 2. Understanding Idempotency Correctly

In terms of state semantics, an operation `f` is idempotent when applying the same operation repeatedly produces the same final outcome as applying it once:

\[
f(f(S)) = f(S)
\]

Where `S` is the data state prior to the operation. This definition should be interpreted against the **observable state the business cares about**, while also accounting for Cassandra specifics: timestamps, TTLs, concurrent writes, and downstream systems receiving side effects.

Two simple examples:

```sql
-- Assigning the same value to the same key: usually idempotent in data value.
UPDATE profile_by_user
SET display_name = 'Lan'
WHERE user_id = 8a207f30-5835-4af6-8bf6-d85d90f91b11;

-- Incrementing a counter: non-idempotent.
UPDATE view_count_by_page
SET views = views + 1
WHERE page_id = 8a207f30-5835-4af6-8bf6-d85d90f91b11;
```

Re-running the first statement typically leaves `display_name = 'Lan'` unchanged; re-running the second increments `views` yet again.

**Three points to keep separate:**

- **Data idempotency does not mean identical responses.** An `INSERT ... IF NOT EXISTS` may return `[applied] = true` the first time and `false` afterward, even though only one row was created.
- **Idempotency of a single CQL statement does not guarantee idempotency of the entire business flow.** If after writing data the application sends an email, emits an event, or charges a payment, re-running the entire function can still cause duplicate side effects.
- **Being marked idempotent does not mean you should always retry.** Consider error type, attempt count, deadline, system load, and driver policy.

## 3. Classification Matrix for Cassandra Operations

The assessments below apply when retrying **the same operation with the same key and same parameters**; the conditions in the last column determine practical safety.

| Operation | Practical Classification | Conditions and Risks to Check |
|---|---|---|
| `SELECT` by partition key | Usually retryable | Does not mutate Cassandra state; two reads may return different results due to concurrent writes or consistency level. |
| `INSERT` same primary key, same values | Conditional | Acts as an upsert, usually value-safe; avoid dynamic TTLs, regenerated timestamps, new UUIDs, and external side effects. |
| `UPDATE SET col = fixed_value` | Conditional | Same key and value; concurrent writes, timestamps, and TTLs can affect the final outcome. |
| `DELETE` same key | Conditional | Repeated deletes usually leave the record absent; account for timestamps/tombstones and competing writes. |
| Adding an element to a `set` | Conditional | Set union does not create duplicate values; still check TTL, timestamps, and concurrency. |
| Assigning fixed `map[key] = value` | Conditional | Same map key and value are usually value-safe; evaluate timing factors. |
| `counter = counter + n` | **Non-idempotent** | A retry can add `n` again. |
| `list = list + [...]` or prepend | **Non-idempotent** | May append the same element multiple times, altering order or length. |
| `INSERT/UPDATE ... USING TTL n` | **Not strictly time-idempotent** | Re-writing can refresh the data's expiration timestamp. |
| CQL using values regenerated per attempt | **Unsafe if regenerating inputs** | `now()`, new UUIDs, fresh timestamps, or changing payloads can produce different effects. |
| `INSERT/UPDATE/DELETE ... IF ...` (LWT) | **Requires special handling** | Condition results can differ across attempts; timeouts obscure whether the earlier attempt applied. |
| `BATCH` | Depends on all child statements | One unsafe counter/list makes retrying the whole batch unsafe; `LOGGED BATCH` does not automatically make operations idempotent. |

Do not classify every `INSERT` as safe or every `UPDATE` as unsafe. The core question is: **how will replaying that exact request affect the same data under current state and concurrent writes?**

## 4. Operations Usually Eligible for Retries

### 4.1. `SELECT` Read Queries

```sql
SELECT booking_id, status, updated_at
FROM booking_by_id
WHERE booking_id = ?;
```

Re-reading does not modify Cassandra state. For brief connectivity glitches or eligible read timeouts, the driver/application may retry within its budget. However:

- `CONSISTENCY ONE`, `LOCAL_QUORUM`, or other consistency levels affect read results and success likelihood; they **do not define idempotency**.
- Two `SELECT` calls are not guaranteed to return identical values if another client is updating concurrently or replicas are not yet fully synchronized.
- Broad queries lacking a partition key, heavy queries, or repeated pagination increase load; excessive retries worsen overload.
- If the application processes results by accumulating revenue, writing files, or emitting events, deduplicate at the **result-processing step** even though `SELECT` itself is safe to re-read.

### 4.2. Fixed-Value Assignment Writes

```sql
-- Key and data must be identical across attempts.
INSERT INTO booking_by_id (booking_id, guest_id, status)
VALUES (?, ?, 'CONFIRMED');

UPDATE booking_by_id
SET status = 'CONFIRMED'
WHERE booking_id = ?;
```

In Cassandra, a regular `INSERT` is an **upsert** by primary key: resending the same key does not create a second row with that primary key. `UPDATE SET` assigning fixed values also generally leaves the same final value. This group is best suited for considering retries, provided:

1. Partition key and clustering key remain unchanged across attempts.
2. Written values are prepared **once** before retrying; never generate new UUIDs or new data inside each retry attempt.
3. No accumulative operations or list updates creating duplicate elements are used.
4. TTL, timestamps, and concurrent operation impacts have been analyzed.
5. Surrounding workflow steps do not replay side effects outside Cassandra.

In applications where multiple writers update the same cell, remember Cassandra resolves conflicts by timestamp using *last-write-wins*. Replaying the same value with a **newer timestamp** can overwrite a valid update that just arrived from another writer. Hence, sequential value idempotency alone does not guarantee safety under all concurrent races.

### 4.3. Repeated Deletes and Set Operations

```sql
DELETE FROM booking_by_id WHERE booking_id = ?;

UPDATE guest_preferences_by_id
SET tags = tags + {'quiet-room'}
WHERE guest_id = ?;
```

Deleting the same key multiple times generally leaves the row absent; set union with the same element does not create duplicates of that element. However, repeated `DELETE`s generate tombstones with different write timestamps; excessive deletes add storage/read overhead and can interact with concurrent updates. Evaluate safety against timestamps and actual query characteristics rather than assuming every delete is unconditionally safe.

## 5. Operations That Must Not Be Retried Blindly

### 5.1. Counters: Increments/Decrements Are Accumulative Mutations

```sql
UPDATE view_count_by_page
SET views = views + 1
WHERE page_id = ?;
```

If Cassandra already incremented `views` from 10 to 11 yet the response was lost, retrying can raise it to 12. Counters are a classic **non-idempotent** case. This cannot be fixed by calling `.setIdempotent(true)` or raising the consistency level.

Mitigation depends on business needs: tolerate approximate metrics, process events with unique IDs alongside an appropriate deduplication store, or redesign storage as event records with stable keys for aggregation. Never assume a `processed` marker row in another partition and a counter update act as **an atomic transaction**.

### 5.2. List Append/Prepend: Repeated Additions Create Duplicates

```sql
UPDATE audit_by_booking
SET remarks = remarks + ['confirmed']
WHERE booking_id = ?;
```

Replaying the statement can produce `['confirmed', 'confirmed']` instead of a single entry. For event histories, a better Cassandra design is usually **one row per event with a stable event ID**, such as a table queried by `(booking_id, event_time, event_id)` matching the access pattern. On retries, writing the same primary key and content is much easier to control than list concatenation.

### 5.3. TTL: Same Data Value, Shifted Expiration

```sql
INSERT INTO session_by_id (session_id, state)
VALUES (?, 'ACTIVE') USING TTL 600;
```

Suppose the first write applied at 10:00, expected to expire around 10:10. If retried at 10:01 and Cassandra reapplies the TTL, expiration shifts to around 10:11. The two writes are not time-equivalent even though `state` stays `ACTIVE`.

If the business requires a strict deadline, store and evaluate a **business-defined expiration timestamp**, or recompute TTL carefully from that same fixed deadline. Even then, evaluate concurrency, clock skew, and required precision; do not mark an operation safe solely because the primary key stays constant.

### 5.4. Regenerating Data Inside Retry Loops

```java
// Unsuitable when targeting a single logical request.
for (int attempt = 0; attempt < 3; attempt++) {
    UUID eventId = UUID.randomUUID(); // Different key on every attempt.
    // Write a new event keyed by eventId...
}
```

If the first write succeeded yet timed out, the loop creates a second event. Determine `eventId` on the caller side per **single business request**, keeping it and the payload identical across retries. Apply the same rule to `now()`/timestamps, random values, allocated sequence numbers, and any data derived from current time.

## 6. Special Case: `IF` Conditions and Lightweight Transactions (LWT)

```sql
INSERT INTO booking_by_id (booking_id, status)
VALUES (?, 'CREATED')
IF NOT EXISTS;

UPDATE booking_by_id
SET status = 'CONFIRMED'
WHERE booking_id = ?
IF status = 'PENDING';
```

Cassandra uses LWT/compare-and-set to evaluate conditions. With `INSERT ... IF NOT EXISTS`, the first run may return `[applied] = true`; once applied, repeating the same statement returns `[applied] = false`. With `UPDATE ... IF status = 'PENDING'`, a subsequent attempt may fail because the first already transitioned status to `CONFIRMED`.

Therefore, **never interpret `[applied] = false` on a retry as proof that the original attempt failed**. When a conditional write times out, verify current state by specific key, compare command IDs/versions, or use an equivalent business verification mechanism before deciding how to proceed. When multiple clients compete, inspecting a single status column alone may not clarify which writer performed the change.

LWT supports conditional checks within the scoped Cassandra data, but does not offer atomic transactions across multiple partitions, tables, external systems, or payment operations. `IF NOT EXISTS` on a separate deduplication table also does not guarantee that business updates elsewhere succeed atomically alongside it.

## 7. Classifying at the Batch and Paging Levels

### Batch

A batch is safe to retry only when **every child statement and every business side effect are safe to replay**. Batches of fixed-value assignments can be considered; batches with counter increments, list appends, or TTLs require separate scrutiny. Cassandra requires counter updates to be isolated in dedicated counter batches, never mixed with regular mutations. `LOGGED BATCH` helps ensure mutations in the batch are propagated to replicas, but it does not make statement contents idempotent and is not an isolated relational transaction. Large batches or batches spanning many partitions also increase latency and cluster pressure.

### Paging

Re-reading the same page using a paging state is essentially a read operation, yet results are not an immutable snapshot of the entire dataset. If the application consumed part of a page, retried, and **re-appended all results**, downstream consumers may receive duplicate records. Keep query/parameters/paging state consistent, design checkpoints, and deduplicate by record or event key at the sink when streaming data.

## 8. Marking Idempotency in Spring Data Cassandra and Java Driver

Spring Data Cassandra provides entity mapping, repositories, and `CassandraTemplate` for convenience. However, method names like `save()`, `insert()`, or `delete()` **are not enough to know whether a request is safe to replay**. Classification must examine actual CQL and use-case side effects. Marking idempotency on a statement is a mechanism of **DataStax/Apache Cassandra Java Driver 4.x**; configuration or statement integration depends on the Spring Data and driver versions in use.

When fine-grained per-statement control is needed, a Spring service can use the application-configured `CqlSession`:

```java
import java.util.UUID;

import org.springframework.stereotype.Service;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

@Service
public class BookingWriteService {

    private final CqlSession session;

    public BookingWriteService(CqlSession session) {
        this.session = session;
    }

    public void setStatus(UUID bookingId, String status) {
        // Same bookingId + status; no TTL, no increments.
        SimpleStatement statement = SimpleStatement.builder(
                "UPDATE booking_by_id SET status = ? WHERE booking_id = ?")
            .addPositionalValues(status, bookingId)
            .setIdempotent(true)
            .build();

        session.execute(statement);
    }

    public void recordView(UUID pageId) {
        // Counter increments once per actual execution.
        SimpleStatement statement = SimpleStatement.builder(
                "UPDATE view_count_by_page SET views = views + 1 WHERE page_id = ?")
            .addPositionalValues(pageId)
            .setIdempotent(false)
            .build();

        session.execute(statement);
    }
}
```

In this example, `.setIdempotent(true)` passes the **developer's declaration** to the driver. The driver does not prove that the CQL or overall business workflow is actually idempotent. This flag enables components such as retry policies and speculative execution to consider re-executing the request per configuration. It **does not force the driver to retry every error** and does not make counters safe.

Usage notes:

1. With `PreparedStatement`/`BoundStatement`, set the idempotency flag on the executed statement according to your driver version's API.
2. An unmarked statement falls back to the default in the driver's execution profile/configuration; never guess the default and rely on it to protect data.
3. Verify whether retry policy and speculative execution are enabled, execution counts, deadlines, and metrics for your driver version. **Speculative execution** can send an additional attempt before the first finishes, so it likewise requires idempotency.
4. With repositories or `CassandraTemplate`, verify which statements and policies actually apply; if different mutations need distinct settings, check customization hooks supported by your Spring Data version or use `CqlSession` at explicit boundaries.
5. Do not enable retries across multiple layers (driver, Spring Retry, HTTP/message consumers) without a shared budget, or total executions can grow exponentially.

For example, if the driver retries up to 3 times and the service also retries up to 3 times, a single business request could trigger up to 9 attempts when all retry layers fire. Attempt bounds and latency budgets must be designed coherently across layers.

## 9. Handling Errors by Likelihood of Write Success

In distributed systems, a timeout may occur **before**, **during**, or **after** Cassandra applies the command; what the driver reports depends on the error type and observable execution state. Distinguish:

| Scenario | Appropriate Handling |
|---|---|
| CQL syntax error, wrong data type, access denied | Fix the request/configuration; retrying the same payload usually will not solve it. |
| Transient error where the request clearly was never sent | Bounded retries may be used if genuinely transient; still respect deadlines and cluster load. |
| Read timeout on a read query | Can consider retrying per retry policy and consistency; avoid infinite loops. |
| Write timeout or connection loss after the request may have been sent | **Write state may be indeterminate**; auto-replay only when proven safe, otherwise reconcile. |
| Timeout or unclear outcome of an LWT | Read/compare state and operation ID before deciding. |
| Overload, too many requests, insufficient replicas for consistency | Bound retries, use jittered backoff, monitor health, and prioritize system recovery. |

Do not hard-code the assumption that every `WriteTimeoutException` means data was not written. The driver's default retry policy will not automatically retry every timeout type either. Applications must rely on the actual error type, driver version policy, and whether the request can be safely replayed.

### Distinguishing Three Handling Paths

```mermaid
flowchart TD
    A[Operation hits error or timeout] --> B{Error clearly unfixable by retry?}
    B -->|Yes| C[Return contextual error and fix root cause]
    B -->|No| D{Could the operation have already applied?}
    D -->|No| E[Bounded retry if error is transient]
    D -->|Yes or uncertain| F{Is the request genuinely idempotent?}
    F -->|Yes| G[Retry per policy, backoff, and deadline]
    F -->|No or unclear| H[Reconcile by key/operation ID]
    H --> I[Decide to continue, compensate, or return pending status]
```

In the diagram, "idempotent" means timestamps/TTLs, concurrency, child statements, and side effects have all been verified—not merely that two CQL commands look alike.

## 10. Deduplication Design for Critical Business Operations

A non-idempotent command may still need fault tolerance. Shift the focus from "retry an arbitrary statement" to **retrying a business request with a stable identifier**.

For example, a service consumes `booking-confirmed` events under *at-least-once delivery*. Instead of appending to a history list or generating a fresh event ID on each processing attempt:

1. Accept a durable `operationId` or `eventId` from the producer tied to a single logical event.
2. Key the event storage table on `bookingId` and `eventId` aligned with query needs, with a stable payload.
3. If a consumer re-runs, it writes under **the same key** instead of generating a new event.
4. When "process once" checks span multiple tasks, design explicit processing states/markers and crash-recovery logic. LWT can coordinate contention within its scope, yet does not create atomic transactions across other services or partitions.
5. Maintain a reconciliation path keyed by `operationId` to resolve unknown-outcome timeouts.

Example query-oriented event history model per booking:

```sql
CREATE TABLE booking_event_by_booking (
    booking_id uuid,
    event_time timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((booking_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
```

`event_time` and `event_id` must remain **unchanged on retry**. This illustrative table is optimized for querying events by booking; for large partitions, consider size bounds, time bucketing, or alternative models. When using time as part of the clustering key, replaying the same event with a new timestamp will still insert a second row.

**Note on counters:** logging events under stable keys helps detect duplicates and provides source data for recomputation, yet **does not automatically make counter increments exactly-once**. Synchronization between logs and aggregates must be designed separately, especially when they live in different partitions.

## 11. Case Exercises: Which Operations Should Be Retried?

### Scenario A — Updating Booking Status

The application executes:

```sql
UPDATE booking_by_id
SET status = 'CANCELLED'
WHERE booking_id = ?;
```

It returns a write timeout. If `booking_id` stays fixed, no TTL is set, state is not driven by competing versions, and no side effects are replayed, resending can be acceptable in terms of value. However, if another worker just moved the booking from `CANCELLED` to `REFUNDED`, retrying with a newer timestamp can overwrite a valid state. When concurrent state transitions exist, use appropriate versioning/conditions or reconciliation instead of blind retries.

### Scenario B — Incrementing View Counts

The application executes:

```sql
UPDATE view_count_by_page
SET views = views + 1
WHERE page_id = ?;
```

Do not auto-replay after an unknown-outcome timeout. If small discrepancies are acceptable, the application can accept the uncertainty. If exact counting is required, design a deduplicated event stream and aggregation pipeline; raising consistency or setting `idempotent=true` does not eliminate double-counting risk.

### Scenario C — Keeping a 10-Minute Session Alive

The application writes `INSERT ... USING TTL 600` at 10:00, times out, and retries at 10:01. Status may still be `ACTIVE`, yet its lifetime has been extended. If the business contract requires expiration at 10:10, represent the deadline explicitly and enforce it on read/write; never assume a same-key upsert is time-idempotent.

### Scenario D — Creating a Booking with `IF NOT EXISTS`

The first attempt applies yet times out; the second returns `[applied] = false`. Do not immediately return a "booking already exists" error as though the first request failed. The system must distinguish a booking created by this `operationId` from one created by another operation, then return the right response or enter reconciliation.

## 12. Pre-Retry Review Checklist

When reviewing a feature using Spring Data Cassandra, use this checklist:

| Question | If the Answer Is "No" or "Unclear" |
|---|---|
| Can you pinpoint the exact CQL executed through repository/template/driver? | Inspect actual mappings and statements before classifying. |
| Do all retries use the exact same partition key, clustering key, and payload? | Pin IDs, timestamps, and inputs once per logical request. |
| Does replaying the operation produce the same data and business outcome? | Do not set `idempotent=true` before addressing increments, lists, or side effects. |
| Do TTLs, timestamps, or concurrent writes affect the result? | Analyze expiration rules, version ordering, and LWT if needed. |
| Have all mutations inside any batch been evaluated? | Classify according to the riskiest element. |
| Could an error occur after Cassandra applied the command? | Prepare read-back/reconciliation handling for unknown outcomes. |
| Are driver policies, speculative execution, and external retries budgeted together? | Configure timeouts, attempt caps, backoff/jitter, and metrics. |
| Have failures *after a successful write but before response* been tested? | Add fault-injection tests to catch duplicate writes or shifted deadlines. |

The highest-value test cases are: sending an idempotent mutation twice; simulating a lost response after a write; replaying the same event with a stable `eventId`; introducing concurrent writes between two attempts; inspecting TTL before/after retry; and verifying that counters/lists are never auto-resent by policies meant for safe operations.

## 13. Common Misconceptions

**"Calling `repository.save(entity)` twice is always safe."** Not necessarily. Check keys, values, timestamps/TTLs, and side effects; a repository cannot infer full business semantics.

**"Cassandra does not create duplicate rows per primary key, so every `INSERT` is idempotent."** True only in the sense of not creating two rows with the same primary key. If a new key is generated, TTL is refreshed, or timestamps overwrite newer data, the effect still differs.

**"Marking `idempotent=true` prevents duplicate writes."** No. It is metadata for the driver and policies; the driver does not generate deduplication keys or alter CQL semantics.

**"`IF NOT EXISTS` makes every retry return the same result as the first attempt."** False. The condition can fail after the first attempt already succeeded. Distinguish operation result from current state.

**"Raising consistency level gives exactly-once semantics."** No. Consistency governs read/write acknowledgment thresholds and availability; it does not prevent two counter-increment requests from both being applied.

**"`LOGGED BATCH` solves retry issues for all statements."** No. Batches do not fix the accumulative nature of counters/lists or the impact of TTLs and concurrent writes.

## 14. Takeaways

- **Usually retryable:** reads and fixed-key/fixed-value writes, once timestamps, TTLs, concurrency, and side effects are verified.
- **Do not blindly retry:** counter increments/decrements, list appends/prepends, regenerated values/IDs, and requests with external side effects.
- **Require dedicated reconciliation:** conditional/LWT operations and unknown-outcome write timeouts on non-idempotent requests.
- **At the technical layer:** declare idempotency accurately on Java Driver statements; coordinate retry policies, speculative execution, consistency, attempt limits, and backoff.
- **At the design layer:** use stable keys/operation IDs, query-aligned tables, and recovery workflows to handle duplicate delivery without assuming cross-partition transactions.

The single most important practical rule: **only allow automatic retries once you prove repeating the exact request is safe—even when the first attempt actually succeeded.**
