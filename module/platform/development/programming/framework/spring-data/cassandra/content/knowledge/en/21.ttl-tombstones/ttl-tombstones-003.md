# Changing TTL on Partial Data Rewrites in Spring Data Cassandra

**Time to live (TTL)** in Apache Cassandra is not a single countdown timer attached to an entire Java entity. TTL is applied to **written data values**, and each rewrite of a column can create a **new expiration time** or **remove the expiration** for that column alone. Consequently, a partial row update (*partial update*) can cause certain columns to disappear after their TTL while other columns remain.

This lesson belongs to the **TTL and tombstones** chapter of the **SPRING_DATA_CASSANDRA** module. We will practice CQL `INSERT`/`UPDATE ... USING TTL`, `TTL(column)`, `default_time_to_live`, compare `CqlTemplate` with `CassandraTemplate`, and design tests to avoid mistakes around data lifecycles, tombstones, consistency, and performance.

Examples use Apache Cassandra assuming an existing `commerce` keyspace, Spring Data Cassandra, and Java driver 4.x. API names may vary across Spring Data versions; verify your project's dependencies before deploying to production.

## 1. The Right Mental Model: TTL Attaches to Written Values

Consider a notifications table:

```sql
CREATE TABLE commerce.notifications_by_id (
    notification_id uuid PRIMARY KEY,
    recipient_id uuid,
    message text,
    state text,
    updated_at timestamp
);
```

`notification_id` is the **partition key** and also the entire primary key. Cassandra routes operations by this key value. Columns `message`, `state`, and `updated_at` hold data that can be written with different TTLs per mutation.

Example writing a notification with a 600-second TTL:

```sql
INSERT INTO commerce.notifications_by_id (
    notification_id, recipient_id, message, state
) VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    'Order has been delivered',
    'NEW'
) USING TTL 600;
```

In this write, the column values provided in the `INSERT` receive a 600-second TTL according to CQL data semantics. Do not interpret this as **creating a single timer belonging to the Java `NotificationRow` entity**.

### 1.1. Three Concepts to Keep Separate

| Concept | Accurate Understanding | Example |
| --- | --- | --- |
| **Cell value TTL** | Lifespan assigned when a specific value is written. | `message` has 420 seconds of TTL left. |
| **Write time / write timestamp** | Metadata used to reconcile value versions across replicas. | `WRITETIME(state)` returns a microsecond timestamp. |
| **Table default TTL** | Default TTL rule for writes that do not explicitly override TTL. | `default_time_to_live = 600`. |

A column **without TTL** does not mean it will be stored forever regardless of `DELETE`, overwrites, or table alterations. It simply means the current write has no independent auto-expiration timer for that value.

**Primary keys do not get TTLs like regular data columns.** When no live data remains and any relevant row liveness marker has expired, the row may stop appearing in results; however, you should not think of "the primary key expiring" as setting a TTL directly on `notification_id`.

### 1.2. Lifecycle Diagram of a Row

```mermaid
flowchart TD
    A["INSERT message + state USING TTL 600"] --> B["message: has TTL 600"]
    A --> C["state: has TTL 600"]
    B --> D["UPDATE state = READ, no TTL"]
    C --> D
    D --> E["message: old TTL continues counting down"]
    D --> F["state: newly written value has no TTL"]
    E --> G["message can expire"]
    F --> H["state can still remain"]
```

Here, `UPDATE` **writes only `state`**. Cassandra does not automatically "refresh the TTL" of `message` just because both columns live in the same row.

## 2. Core Experiment: Rewriting One Column Without TTL

This is the case where applications make mistakes most often.

### 2.1. Step 1 — Initial Write with TTL

```sql
INSERT INTO commerce.notifications_by_id (
    notification_id, message, state
) VALUES (
    33333333-3333-3333-3333-333333333333,
    'You have a new notification',
    'NEW'
) USING TTL 600;
```

Immediately afterward, observe the remaining lifespan:

```sql
SELECT
    notification_id,
    message,
    TTL(message) AS message_ttl,
    state,
    TTL(state) AS state_ttl
FROM commerce.notifications_by_id
WHERE notification_id = 33333333-3333-3333-3333-333333333333;
```

Initial `message_ttl` and `state_ttl` values are normally positive integers close to 600, though **not necessarily equal to 600** due to elapsed time, processing latency, and rounding/representation.

### 2.2. Step 2 — Update Only `state`, Without Specifying TTL

```sql
UPDATE commerce.notifications_by_id
SET state = 'READ'
WHERE notification_id = 33333333-3333-3333-3333-333333333333;
```

Because the illustrative table **has no default TTL**, the logical result after the update is:

| Column | Before UPDATE | After UPDATE |
| --- | --- | --- |
| `message` | Old value, TTL counting down. | **Not rewritten**; old TTL continues counting down. |
| `state` | `NEW`, with counting-down TTL. | `READ`, **newly written value without TTL**. |
| `notification_id` | Primary key. | Not a column whose "TTL is renewed". |

Observe again:

```sql
SELECT
    message,
    TTL(message) AS message_ttl,
    state,
    TTL(state) AS state_ttl
FROM commerce.notifications_by_id
WHERE notification_id = 33333333-3333-3333-3333-333333333333;
```

Once `state = 'READ'` is written without TTL:

- `TTL(state)` returns **`null`** because the current value has no TTL.
- `TTL(message)` remains the positive number of seconds left on the old value as long as it has not expired.
- When `message` expires, that column becomes `null`/absent in results while `state` still exists.

**There is no automatic mechanism copying TTL from the old `state` value to the new value.** If `state` should also expire after a set interval, the new write statement must explicitly specify the corresponding TTL or rely on the table's default TTL.

### 2.3. An Illustrative Timeline

Assuming zero competing writes, table default TTL = 0, and healthy cluster clocks:

| Relative Time | `message` | `state` | Reason |
| --- | --- | --- | --- |
| `t = 0` | `"You have a new notification"`, TTL 600 s | `NEW`, TTL 600 s | INSERT with TTL. |
| `t = 180 s` | ~420 s TTL left | `READ`, no TTL | UPDATE rewrites only `state` without TTL. |
| `t = 420 s` | ~180 s TTL left | `READ`, no TTL | No other writes. |
| After `t ≈ 600 s` | Old value expired | `READ` can still remain | Two columns have different lifecycles. |

This is a **logical model**, not a guarantee of millisecond-exact visibility timing across all replicas. TTL expiration and physical data cleanup are two distinct phases.

## 3. Partial Writes with a New TTL: Only Written Columns Are Affected

If you want to replace `state` with a value that only survives for **5 more minutes**, use `USING TTL 300`:

```sql
UPDATE commerce.notifications_by_id USING TTL 300
SET state = 'READ'
WHERE notification_id = 33333333-3333-3333-3333-333333333333;
```

The 300-second TTL applies to the **`state` value written in this UPDATE**, and does not automatically reset the TTL of `message`.

If two columns are updated in the same mutation:

```sql
UPDATE commerce.notifications_by_id USING TTL 300
SET state = 'READ',
    updated_at = '2026-11-25T10:00:00Z'
WHERE notification_id = 33333333-3333-3333-3333-333333333333;
```

Both **`state` and `updated_at`** values written in the mutation get TTL 300. `message` remains untouched.

| CQL | Rewritten Columns | New TTL of Written Columns |
| --- | --- | --- |
| `UPDATE ... SET state = 'READ'` | Only `state` | No TTL if table default is 0. |
| `UPDATE ... USING TTL 300 SET state = 'READ'` | Only `state` | 300 seconds. |
| `UPDATE ... USING TTL 300 SET state = ..., updated_at = ...` | `state` and `updated_at` | 300 seconds for each newly written value. |
| `UPDATE ... USING TTL 900 SET message = ...` | Only `message` | 900 seconds; `state` is unchanged. |

Do not think of TTL 300 as "adding 300 seconds to the old TTL". **The new write creates a value with a new TTL**, and the expiration is computed under Cassandra's rules for that write. If multiple columns must share the same **business expiration deadline**, compute the remaining TTL and organize intentional mutations.

### 3.1. Can You Choose Different TTLs for Two Columns?

Yes, though not by placing two different TTLs inside a single `UPDATE ... USING TTL` for two values. For example:

```sql
-- message lives 30 more minutes from this write.
UPDATE commerce.notifications_by_id USING TTL 1800
SET message = 'Important notification'
WHERE notification_id = 33333333-3333-3333-3333-333333333333;

-- state lives 10 more minutes from this write.
UPDATE commerce.notifications_by_id USING TTL 600
SET state = 'NEW'
WHERE notification_id = 33333333-3333-3333-3333-333333333333;
```

**Trade-off:** These are two separate mutations. If the second fails, the row may sit in an unintended TTL state. If business atomicity is needed under concurrency, reconsider the data model and update mechanism instead of assuming two `UPDATE` statements form an ACID transaction.

### 3.2. Unconditional `UPDATE` Can Upsert

CQL `UPDATE` in Cassandra does not require the row to exist beforehand. An `UPDATE ... USING TTL 300 SET state = ... WHERE notification_id = ...` can create new data for that key if no matching row exists yet.

Thus, **"extending a column's TTL" does not automatically mean "modify only if the notification already exists"**. If existence or expected state checks are truly needed, consider `IF EXISTS` or `IF state = ...` (LWT) and inspect `[applied]`. LWT carries its own latency cost and consistency rules.

## 4. Using TTL 0 to Remove Expiration from Written Values

CQL supports `USING TTL 0` to write a value **without a TTL expiration**, rather than meaning "expire immediately".

Example of a notification that needs to be retained:

```sql
UPDATE commerce.notifications_by_id USING TTL 0
SET message = 'Notification archived',
    state = 'ARCHIVED'
WHERE notification_id = 33333333-3333-3333-3333-333333333333;
```

Meaning:

- `message` is rewritten with no TTL.
- `state` is also rewritten with no TTL.
- Another column **not appearing in `SET`** is not automatically rewritten or stripped of its TTL just because the statement includes `USING TTL 0`.
- On a table with a non-zero `default_time_to_live`, explicit TTL 0 **overrides the table default TTL** for the written values, per the Cassandra version's semantics.

**TTL 0 is not DELETE.** To logically delete data immediately, use `DELETE` or write `null` per CQL semantics; that creates a different kind of mutation and can generate tombstones.

### 4.1. Does an Expired Value "Recover" with TTL 0?

No. If `message` has expired and is no longer readable by the application, sending `USING TTL 0` **cannot restore the old content** merely by changing TTL. The `UPDATE` must provide a **new value**, or the application must retrieve the data from another reliable source.

Do not attempt a "set TTL 0" operation as a metadata patch separate from the value, because TTL is part of writing a new value; CQL `UPDATE` still requires a valid `SET`.

## 5. Table-Level Default TTL Changes How Updates Without TTL Behave

Cassandra allows setting a **table-level default TTL**:

```sql
CREATE TABLE commerce.notifications_with_default_ttl (
    notification_id uuid PRIMARY KEY,
    message text,
    state text
) WITH default_time_to_live = 900;
```

Now look at writes that omit `USING TTL`:

```sql
INSERT INTO commerce.notifications_with_default_ttl
(notification_id, message, state)
VALUES (
    44444444-4444-4444-4444-444444444444,
    'Content with default TTL',
    'NEW'
);

UPDATE commerce.notifications_with_default_ttl
SET state = 'READ'
WHERE notification_id = 44444444-4444-4444-4444-444444444444;
```

For the **newly written values**, Cassandra uses `default_time_to_live = 900` when the statement specifies no other TTL. Therefore:

- `message` continues counting down from the INSERT.
- `state` is rewritten and **receives a new 900-second default TTL**, rather than becoming permanent like in the table without a default TTL.
- The UPDATE **does not extend `message`** if `message` is absent from `SET`.

Comparison table:

| Table Config | UPDATE `state` without TTL | UPDATE `state` with `USING TTL 300` | UPDATE `state` with `USING TTL 0` |
| --- | --- | --- | --- |
| `default_time_to_live = 0` | New `state` has no TTL. | New `state` has TTL 300. | New `state` has no TTL. |
| `default_time_to_live = 900` | New `state` gets default TTL 900. | New `state` gets TTL 300, overriding default. | New `state` has no TTL, overriding default. |

**Do not conclude "UPDATE without `USING TTL` always removes TTL" before checking the table schema.** Always inspect `default_time_to_live` on the exact table and Cassandra version.

### 5.1. Changing Default TTL Does Not Renew All Old Cells

When adjusting `default_time_to_live` with `ALTER TABLE`, the goal is changing the default rule for future writes, not scanning and updating TTLs on all stored values.

```sql
-- DDL example for test table only.
ALTER TABLE commerce.notifications_with_default_ttl
WITH default_time_to_live = 1200;
```

Previously written values retain their own TTL/expiration metadata. Changing the lifespan of an existing value requires rewriting that value or running an appropriate migration workflow.

### 5.2. TTL Has Technical Bounds

TTL values represent seconds and are constrained by Cassandra's storage types/versions as well as maximum expiration date rules. Do not habitually set a "100-year" TTL assuming every cluster accepts it. For long-term retention policies, verify version limits or use another retention strategy.

Do not set negative TTLs or pass `0` expecting "delete immediately"; both misunderstand the model.

## 6. Observing Accurately with `TTL()` and `WRITETIME()`

To verify behavior, Cassandra provides CQL functions:

- `TTL(column)`: remaining TTL seconds of the current column value, if that column has a TTL and a live value.
- `WRITETIME(column)`: write timestamp of the column value, typically expressed in **microseconds since Unix epoch**, not the time `SELECT` executes.

Example:

```sql
SELECT
    notification_id,
    message,
    TTL(message) AS message_ttl,
    WRITETIME(message) AS message_write_time,
    state,
    TTL(state) AS state_ttl,
    WRITETIME(state) AS state_write_time
FROM commerce.notifications_by_id
WHERE notification_id = 33333333-3333-3333-3333-333333333333;
```

How to interpret:

| Observation | What Can Be Concluded | What Cannot Be Concluded |
| --- | --- | --- |
| `TTL(message) = 210` | The `message` value currently has ~210 seconds left at that read. | The value will be physically purged from SSTables in exactly 210 seconds. |
| `TTL(state) = null` and `state = 'READ'` | The current value of `state` has no TTL. | The whole row or `message` also has no TTL. |
| `message = null` and `TTL(message) = null` | No live `message` value is visible at that read. | That `message` was never written; it may have expired/been deleted. |
| `WRITETIME(state)` changes after UPDATE | `state` has a new visible write timestamp. | Every column in the row was rewritten at the same time. |

`TTL(column)` is an observation **at read time**. Do not assert exact equality like `assertEquals(600, ttl)` in tests over a network/cluster, because a few seconds may have passed. Use assertions like `ttl > 0` and `ttl <= expectedSeconds` (with environment-appropriate tolerance) and also verify that untouched columns were not refreshed.

**Note on distinguishing `null`:**

- `TTL(column) = null` when a value **exists without a TTL**.
- `TTL(column) = null` also occurs when **the column has no live value**.
- Therefore, read both `column` and `TTL(column)` together to explain what happened.

Use `TTL` and `WRITETIME` with supported CQL columns/types; do not assume they work on partition keys, counters, or arbitrary collection elements like a plain scalar.

## 7. Spring Data Cassandra: Two Update Styles with Different Scopes

When using Spring Data Cassandra, distinguish **writing a specific property** from **rewriting the entity**.

### 7.1. `CqlTemplate`: Updating Exactly One Column

`CqlTemplate` gives control over the CQL statement in a Spring repository/service:

```java
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.CqlTemplate;
import org.springframework.stereotype.Service;

@Service
public class NotificationStateWriter {

    private final CqlTemplate cqlTemplate;

    public NotificationStateWriter(CqlTemplate cqlTemplate) {
        this.cqlTemplate = cqlTemplate;
    }

    public void markReadWithoutTtl(UUID notificationId) {
        // No TTL specified: if table default TTL = 0,
        // the new state will have no TTL.
        cqlTemplate.execute(
            "UPDATE commerce.notifications_by_id " +
            "SET state = ? WHERE notification_id = ?",
            "READ", notificationId
        );
    }

    public void markReadForFiveMinutes(UUID notificationId) {
        // Only state is written with TTL 300.
        cqlTemplate.execute(
            "UPDATE commerce.notifications_by_id USING TTL 300 " +
            "SET state = ? WHERE notification_id = ?",
            "READ", notificationId
        );
    }

    public void archiveStateWithoutExpiry(UUID notificationId) {
        cqlTemplate.execute(
            "UPDATE commerce.notifications_by_id USING TTL 0 " +
            "SET state = ? WHERE notification_id = ?",
            "ARCHIVED", notificationId
        );
    }
}
```

In all three methods, `message` is absent from `SET`, so it **is not rewritten**. The bound `UUID` type for `notification_id` matches the CQL `uuid` column.

The return value of `CqlTemplate.execute(...)` on an unconditional `UPDATE` **is not an updated-row count**. An UPDATE can upsert by key; relying solely on its boolean return value to conclude "an existing notification was updated" is incorrect.

### 7.2. `CqlTemplate` with Dynamic TTL

When TTL is chosen per business policy:

```java
import java.time.Duration;
import java.util.UUID;

public void updateStateWithTtl(UUID id, String state, Duration ttl) {
    if (id == null || state == null || ttl == null) {
        throw new IllegalArgumentException("Missing update arguments");
    }

    long seconds = ttl.getSeconds();
    if (seconds <= 0 || seconds > Integer.MAX_VALUE) {
        throw new IllegalArgumentException("TTL seconds out of supported range");
    }

    cqlTemplate.execute(
        "UPDATE commerce.notifications_by_id USING TTL ? " +
        "SET state = ? WHERE notification_id = ?",
        (int) seconds, state, id
    );
}
```

The snippet above illustrates a method inside a service holding `cqlTemplate`; actual TTL rules are further constrained by the Cassandra version, so `Integer.MAX_VALUE` **does not guarantee the server accepts values up to that ceiling**. To avoid abnormal lifecycle risks, enforce a tighter policy cap in the application, e.g., at most 30 days.

Never accept an arbitrary TTL from a public API without enforcing permissions/retention rules.

### 7.3. `CassandraTemplate`: Watch Out for Whole-Entity Updates

`CassandraTemplate` works with entity metadata:

```java
import java.time.Duration;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.UpdateOptions;

// notificationRow is a mapped entity with a complete primary key.
UpdateOptions options = UpdateOptions.builder()
    .ttl(Duration.ofMinutes(5))
    .build();

template.update(notificationRow, options);
```

**Do not assume the call above only updates `state`.** Depending on version, entity saving behavior, conversion settings, and present properties, the mapper can generate a mutation for **multiple columns**. If multiple values are written in the same mutation with a 5-minute TTL, their TTLs can change as well.

Example:

- The service reads an entity containing `message` and `state`.
- Only `state` is modified on the Java object.
- Then it calls an update API accepting the **entire entity** with `UpdateOptions.ttl(300s)`.
- If the mapper emits both `message` and `state` in the write statement, `message` can have its **TTL unintentionally refreshed**.

When the business requirement is to **update only one column** and preserve the TTL of all other columns, prefer a column-targeted update API or explicit CQL `SET state = ...`. Verify the actual CQL emitted by the framework on your project's version.

### 7.4. When to Use a Repository?

`CassandraRepository` is well suited for finding and saving entities by key. However, a standard `save(entity)` **is not equivalent to PATCHing a single property**.

If `PATCH /notifications/{id}/state` must preserve `message`'s TTL, do not default to:

```java
// Needs careful review; NOT guaranteed to preserve other columns' TTL.
NotificationRow row = repository.findById(id).orElseThrow();
row.setState("READ");
repository.save(row);
```

Rewriting the entity can alter the TTL of any column emitted by the mapper, risking contract violations. Define a dedicated method for partial updates and verify `TTL(message)` before and after in tests.

## 8. Distinguishing Omitted Columns, `null`, and `UNSET`

A subtle bug is confusing **"not writing a column"** with **"writing null to a column"**.

In CQL/driver:

- **Omitting a column from `SET`**: the column does not participate in the mutation; its current TTL stays untouched.
- **Writing `null`** under CQL semantics: typically a value deletion, generating a tombstone — **not** "keeping the current TTL".
- **UNSET** via driver/bind marker (in supported statements/APIs): indicates not updating the corresponding value; distinct from `null`.
- **Rewriting the same value**: even if the business value is unchanged, it is still a new write that can create a new write timestamp/TTL.

Comparison:

```sql
-- Only state changes; message is not written.
UPDATE commerce.notifications_by_id
SET state = 'READ'
WHERE notification_id = 33333333-3333-3333-3333-333333333333;

-- message is logically deleted, not preserved.
UPDATE commerce.notifications_by_id
SET message = null
WHERE notification_id = 33333333-3333-3333-3333-333333333333;

-- Old message is rewritten with a new TTL; old TTL is not kept.
UPDATE commerce.notifications_by_id USING TTL 300
SET message = 'You have a new notification'
WHERE notification_id = 33333333-3333-3333-3333-333333333333;
```

**Do not write `UNSET` as a CQL literal equivalent to `null`.** `UNSET` is a driver parameter-value concept in supported execution paths; check usage and behavior in the specific API.

### 8.1. JSON PATCH and Partial Entity Updates

In a REST API, a client might send:

```json
{
  "state": "READ"
}
```

The API layer must ensure this payload becomes **only** `SET state = 'READ'`, without turning the absent `message` field into a Java `null` sent down to Cassandra as a delete.

A clean design uses a dedicated command:

```java
public record ChangeNotificationState(
    java.util.UUID notificationId,
    String nextState
) {}
```

Then the service executes CQL targeting only `state`. This keeps **absent** (unchanged) distinct from **null** (if the API permits deletion) and avoids accidentally changing other columns' TTLs.

## 9. Partial Rewrites and Timestamps: More Than Just TTL

Cassandra uses per-value write timestamps to reconcile competing mutations. Every update to a column can not only change its TTL, but also produce a **new value version** by timestamp.

Example:

```sql
UPDATE commerce.notifications_by_id
USING TTL 300
SET state = 'READ'
WHERE notification_id = 33333333-3333-3333-3333-333333333333;
```

If another writer writes `state='NEW'` with a higher or lower timestamp, the observed outcome may defy the intuition of "whichever statement ran last wins". Do not arbitrarily mix manual timestamps with server/driver default timestamps.

### 9.1. TTL and `USING TIMESTAMP` Are Different Concepts

```sql
UPDATE commerce.notifications_by_id
USING TTL 300 AND TIMESTAMP 1795597200000000
SET state = 'READ'
WHERE notification_id = 33333333-3333-3333-3333-333333333333;
```

- `USING TTL 300` describes the lifespan of the written value.
- `USING TIMESTAMP ...` sets the mutation's write timestamp for conflict reconciliation, in **microseconds**.
- `updated_at` is an **application data column**; setting `updated_at` does not alter the TTL of other cells.

Do not use future timestamps to "guarantee" a write wins; it can cause valid subsequent mutations to be shadowed by the high-timestamp version. Above all, **do not confuse write timestamp with business TTL start time**; to make data expire at a specific business instant, calculate and set the appropriate TTL at write time.

### 9.2. TTL Expiration Does Not Resurrect Old Values

When `state='READ'` overwrites `state='NEW'` with a newer timestamp and then `READ` hits its TTL, Cassandra does not fall back to returning `NEW` as a valid value. TTL expiration carries deletion/tombstone semantics so prior values do not resurrect under healthy operation.

An operational exception to understand is **zombie data** when tombstones are purged prematurely before stale replicas reconcile; that is a repair/`gc_grace_seconds` issue, not a valid way to recover old values.

## 10. Tombstones: The Cost of Expiration and Writing Null

TTL lets data auto-expire, but it is not free.

When a value with a TTL expires:

1. At expiration time, Cassandra **treats the value as logically deleted**.
2. Tombstone/expiration metadata must prevent stale records from slow or out-of-date replicas from overwriting the deleted state.
3. Physical bytes in SSTables are reclaimed later after compaction and safety conditions are met.
4. Reading data with many tombstones can consume extra resources, especially on huge partitions or wide range scans.

```mermaid
flowchart LR
    W["Write message USING TTL 600"] --> LIVE["Live value"]
    LIVE --> EXP["TTL expires: value treated as deleted"]
    EXP --> MARK["Tombstone / deletion metadata"]
    MARK --> SAFE["Replica convergence, grace, and compaction conditions"]
    SAFE --> GC["Physical reclamation possible"]
```

**Do not interpret "TTL expired" as "disk shrinks immediately".** Reclamation is governed by compaction strategy, SSTable structure, repair state, timestamps, and the grace period.

### 10.1. How Does `gc_grace_seconds` Relate?

`gc_grace_seconds` is a table parameter helping govern tombstone retention duration to reduce the risk of old data on unrepaired replicas reappearing after tombstones are collected.

- It is not the TTL duration of every column.
- It is not a compaction schedule.
- It is not a "guaranteed timestamp when tombstones leave disk".
- It is not a way to "make TTL faster".
- It must be coordinated with anti-entropy repair policy and your Cassandra version.

**Do not blindly reduce `gc_grace_seconds` to 0** to fix tombstone/disk-full issues in production. If a replica stays down long enough without repair, premature tombstone cleanup creates zombie data risk. Any change requires an operational runbook and knowledge of the table's data characteristics.

### 10.2. High TTL Volume and Compaction Strategy

An event table with millions of short-TTL values can accumulate large tombstone volumes. For time-series or window-expiring workloads, consider:

- **Time-bucketed partitioning** to bound partition size and align queries with keys.
- Choosing TTLs matching real retention, avoiding pointless frequent rewrites of the same cell.
- Evaluating **TimeWindowCompactionStrategy (TWCS)** when data is time-windowed, mostly immutable, and fairly uniform in TTL.
- Avoiding arbitrarily mixing non-TTL data, ultra-short TTLs, and ultra-long TTLs in the same table/window if efficient SSTable dropping is the goal.
- Monitoring tombstone scans, p95/p99 latency, disk usage, compaction backlog, and repair health.

TWCS does not automatically guarantee every tombstone is cleaned on time. Out-of-order updates, rewrites of old data, or mixed TTLs can degrade reclamation efficiency.

## 11. Consistency and TTL: What Do You Read Before Replicas Converge?

Cassandra is a distributed system. With RF = 3 in a datacenter, a `LOCAL_QUORUM` write requires a majority of replicas in the local DC to respond. That **does not mean every replica immediately holds the exact same state**.

In a TTL test:

- Write `state='READ'` with a new TTL at `LOCAL_QUORUM`.
- Immediately reading `state` at `LOCAL_ONE` might hit a replica that has not yet applied the mutation in certain situations.
- A single `TTL(state)` result from one replica/CL does not prove cluster-wide synchronization.
- Changing TTL cannot fix hot partition keys, write timeouts, or missing repairs.

To verify **partial update semantics** in isolation, start with a fresh key, no competing writes, clear TTL schema, and read/write with an appropriate CL (e.g., `LOCAL_QUORUM` when RF/topology allow). Only afterward introduce network faults and replica recovery.

Do not take a single `SELECT TTL(...)` at `LOCAL_ONE` as proof that all replicas applied the new mutation. Equally, do not assume an expired value will stay around forever due to one lagging replica: Cassandra uses version/tombstone metadata to reconcile according to its rules.

## 12. Designing Integration Tests for Partial TTL Updates

A good test should verify both **what changes** and **what must remain unchanged**. For `notifications_by_id` without a default TTL, a minimal scenario:

1. Write `message` and `state` with a 600-second TTL.
2. Read `TTL(message)` and `TTL(state)`, verifying both have positive TTLs.
3. Run `UPDATE` on `state='READ'` **without TTL**.
4. Read back, verifying `state='READ'` and `TTL(state)=null`.
5. Verify `message` still holds its value, `TTL(message)>0`, and it **was not refreshed** back to 600.
6. Next, run `UPDATE state='ACK' USING TTL 120`.
7. Verify `TTL(state)>0` and does not exceed the new TTL value.
8. In separate tests, verify `USING TTL 0` and `default_time_to_live`.

To keep tests from being overly time-sensitive, use sufficiently long TTLs for immediate assertions rather than waiting 600 seconds across the entire CI suite. Tests for **actual expiration** should use short TTLs, bounded-timeout polling, and proper read assertions.

### 12.1. JUnit 5 Example with `CqlSession`

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PartialTtlUpdateIntegrationTest {

    @Autowired
    CqlSession session;

    @Test
    void rewritingOneColumnDoesNotRefreshOtherColumnTtl() {
        UUID id = UUID.randomUUID();

        session.execute(SimpleStatement.builder(
                "INSERT INTO commerce.notifications_by_id " +
                "(notification_id, message, state) " +
                "VALUES (?, ?, ?) USING TTL 600")
            .addPositionalValues(id, "Content with TTL", "NEW")
            .build());

        Row first = loadTtlRow(id);
        assertNotNull(first);
        assertEquals("NEW", first.getString("state"));
        assertTrue(first.getInt("message_ttl") > 0);
        assertTrue(first.getInt("state_ttl") > 0);

        // Only state is written; no TTL set, assuming table default = 0.
        session.execute(SimpleStatement.builder(
                "UPDATE commerce.notifications_by_id " +
                "SET state = ? WHERE notification_id = ?")
            .addPositionalValues("READ", id)
            .build());

        Row afterUpdate = loadTtlRow(id);
        assertNotNull(afterUpdate);
        assertEquals("READ", afterUpdate.getString("state"));
        assertTrue(afterUpdate.isNull("state_ttl"));
        assertEquals("Content with TTL",
                     afterUpdate.getString("message"));
        assertTrue(afterUpdate.getInt("message_ttl") > 0);

        // Write new state with 120-second TTL.
        session.execute(SimpleStatement.builder(
                "UPDATE commerce.notifications_by_id USING TTL 120 " +
                "SET state = ? WHERE notification_id = ?")
            .addPositionalValues("ACK", id)
            .build());

        Row afterTtlUpdate = loadTtlRow(id);
        assertEquals("ACK", afterTtlUpdate.getString("state"));
        int ttl = afterTtlUpdate.getInt("state_ttl");
        assertTrue(ttl > 0 && ttl <= 120);
        assertTrue(afterTtlUpdate.getInt("message_ttl") > 0);
    }

    private Row loadTtlRow(UUID id) {
        return session.execute(SimpleStatement.builder(
                "SELECT message, TTL(message) AS message_ttl, " +
                "state, TTL(state) AS state_ttl " +
                "FROM commerce.notifications_by_id " +
                "WHERE notification_id = ?")
            .addPositionalValue(id)
            .build()).one();
    }
}
```

**Limitations of the test example:**

- Schema must exist with table default TTL = 0; Spring test needs valid keyspace/contact points configuration.
- The test uses a fresh ID and no competing writers.
- TTLs of 600/120 reduce timing sensitivity of assertions, though an extremely slow or stalled environment can still make tests flaky.
- On multi-replica clusters, choose CL and topology appropriate for test needs; the example uses driver defaults to focus on TTL semantics.
- This test verifies **partial CQL updates**, not that `CassandraTemplate.update(entity, options)` has the same write scope. Add dedicated tests inspecting generated CQL/mapping if the application uses the template.

### 12.2. Testing TTL 0 and Default TTL

With `notifications_with_default_ttl`:

```sql
INSERT INTO commerce.notifications_with_default_ttl
(notification_id, message, state)
VALUES (
    55555555-5555-5555-5555-555555555555,
    'New content', 'NEW'
);

-- Rewrite state with TTL 0 to clear the default TTL.
UPDATE commerce.notifications_with_default_ttl USING TTL 0
SET state = 'PINNED'
WHERE notification_id = 55555555-5555-5555-5555-555555555555;

SELECT
    message, TTL(message) AS message_ttl,
    state, TTL(state) AS state_ttl
FROM commerce.notifications_with_default_ttl
WHERE notification_id = 55555555-5555-5555-5555-555555555555;
```

Expected: `message_ttl` remains positive (if not yet expired), `state = 'PINNED'`, and `state_ttl = null`. Where this override semantics is supported as described, the new `state` value has no TTL despite the table default.

### 12.3. Testing Actual Expiration

To demonstrate one column expiring while the other survives:

- Create fresh test data with a short `message` TTL (e.g., 6 seconds).
- Write `state` without TTL afterward.
- Poll `SELECT message, state` until `message` is no longer present, within a bounded timeout.
- Verify `state` remains; do not rely on a fixed `Thread.sleep(6000)` as a network/cluster timing guarantee.
- Use test tables only, avoiding long TTL waits in CI pipelines.

If TTL behaves unexpectedly because the schema has an unexpected default TTL, the test should catch that in preconditions instead of blaming Cassandra.

## 13. Risks When Syncing the Same Data Across Multiple Query Tables

An application often maintains multiple query tables, such as:

- `notifications_by_id` to look up by notification ID.
- `notifications_by_recipient_day` to list notifications by recipient and day.

These are **two independent Cassandra tables**, even though both represent one notification. A TTL written to one table does not automatically propagate to the other unless the application or a synchronization mechanism explicitly does so.

A real-world bug:

1. The notification creation API writes both tables with a 7-day TTL.
2. The `READ` endpoint updates only `state` in `notifications_by_id` and skips the listing table.
3. Users opening detail view see `READ`, while the list view still shows `NEW`.
4. A worker later rewrites the entire entity into the listing table **without TTL**, causing list records to outlive expectations.

Define retention as part of the data contract:

- Which fields are allowed to outlive others?
- On status updates, should TTL refresh or only content change?
- If one table has `default_time_to_live` and another does not, is the discrepancy acceptable?
- Who manages deletion and reconciliation of expired data across each table?
- Should event replay be allowed to "resurrect" an already-expired notification?
- Should `expires_at` be stored as a **business value** to compute remaining TTL on backfills/retries?

**TTL and `expires_at` are not the same thing.** TTL is a storage mechanism; `expires_at` can represent business policy. When data must "expire at exact time T" across multiple tables, compute remaining TTL on each write and design retries/backfills so they never inadvertently extend retention.

## 14. Common Errors and Resolutions

| Symptom | Possible Cause | Inspection / Fix |
| --- | --- | --- |
| `state` remains while `message` disappears | `state` rewritten without TTL; `message` kept old TTL and expired. | Read `TTL(state)`, `TTL(message)`; inspect the UPDATE statement. |
| Both `state` and `message` renewed unexpectedly | Whole-entity update API emitted multiple columns with a new TTL. | Inspect CQL generated by the mapper; use a partial update with explicit `SET`. |
| UPDATE without TTL still gives `state` a TTL | Table has a non-zero `default_time_to_live`. | Inspect schema; use explicit TTL 0 if business requires no expiration. |
| `TTL(state) = null` | Either no TTL **or** value is absent. | Read both `state` and `TTL(state)`. |
| `USING TTL 0` mistaken for "delete now" | Confusing zero TTL with DELETE. | Verify CQL semantics; use DELETE when deletion is needed. |
| Wrote `message = null` because field was missing in PATCH | Mapping/DTO turned absent into null. | Distinguish absent from null; update only truly changed fields. |
| Data expired yet disk hasn't shrunk | Tombstones/SSTables not yet reclaimed by compaction. | Measure compaction and tombstone GC conditions; don't force `gc_grace_seconds=0`. |
| Old column reappears after incident | Zombie data from replica missing tombstones/repair or improper recovery. | Check repair, downtime, grace, timestamps, and versions. |
| Very long TTL rejected by CQL or behaves abnormally | Value exceeds version/expiration date limits. | Enforce business bounds; check docs for running Cassandra version. |
| Retries make values live longer than expected | Rewriting same value sets a fresh TTL from retry time. | Store a fixed business deadline and compute remaining TTL before retry. |
| Differing TTL results across nodes | CL, unconverged replicas, or concurrent writes. | Test with suitable CL; inspect topology and timestamps. |
| Slow queries despite TTL | Many tombstones / hot partitions; TTL doesn't replace schema. | Narrow read ranges, use appropriate bucketing/compaction, monitor tombstones. |

### Checklist Before Performing Partial Data Updates

1. **Does the table have `default_time_to_live`?** What is its current value?
2. **Which exact columns are rewritten?** Is the API updating one field or the whole entity?
3. **Which columns get the TTL?** Is `USING TTL` explicitly set?
4. **What does TTL 0 mean in your running Cassandra version?**
5. **Are `null` values distinguished from fields omitted from the request?**
6. **Could write timestamps and competing writers** make outcomes unpredictable?
7. **Must multiple columns/tables share the same business deadline?**
8. **Do queries include full partition keys** and avoid accidentally scanning dense tombstones?
9. **Have you verified `TTL(column)` before/after updates** in integration tests?
10. **Have you monitored tombstones/compaction and replica downtime recovery** for large retention workloads?

## 15. Practice Exercises

**Exercise 1 — Old TTL vs. New Value.** A row has both `message` and `state` with 400 seconds of TTL left. Run `UPDATE ... SET state='READ' WHERE notification_id=?` on a table with `default_time_to_live=0`. What is each column's TTL after the update?

**Exercise 2 — Table with Default TTL.** A table sets `default_time_to_live=900`. Write `state='ACK'` without specifying TTL. Why might `TTL(state)` be near 900 instead of `null`?

**Exercise 3 — TTL 0.** Write CQL to remove TTL from `state` without altering `message`. Why can't you use `DELETE state` for this?

**Exercise 4 — Rewriting the Whole Entity.** A service calls `CassandraTemplate.update(entity, UpdateOptions.ttl(300s))` just because the user wanted to change status. Why must you inspect the CQL generated by the mapper?

**Exercise 5 — Expiration Instant.** A notification must expire at exact time T. The client retries 2 minutes later with the same `TTL 600`; what is the consequence? How should you redesign this?

**Exercise 6 — Null.** An API receives `{"state":"READ"}`, but the DTO has `message=null`. Why is sending `message=null` to Cassandra not "keeping the old message"?

**Exercise 7 — Tombstones.** Why has disk usage not decreased even though TTL expired? Should you immediately set `gc_grace_seconds=0` to free space?

**Exercise 8 — Observation.** Is `TTL(message) = null` enough to prove `message` is permanent? What else must you read?

**Exercise 9 — Query Tables.** Two tables store the same notification; the detail table expires after 7 days, while the list table gets replayed and rewritten without TTL. Where should the fix go?

### Suggested Answers

1. `message` keeps its counting-down TTL (~400 seconds minus elapsed time); `state` is rewritten with no TTL.
2. Because an UPDATE without `USING TTL` applies the table's default TTL to the newly written value.
3. `UPDATE ... USING TTL 0 SET state='READ' WHERE notification_id=?`. DELETE removes the value instead of preserving `READ` without TTL.
4. Because the mapper may write multiple columns; TTL 300 will apply to all written values, not just the field the user thought changed.
5. Retrying with a fixed TTL can extend expiration to nearly 10 minutes from the retry. Store a fixed `expires_at` deadline and calculate remaining TTL.
6. Null can create a tombstone/delete content. Keep absent and null distinct in request handling and mapping.
7. TTL expiration creates deletion metadata, and physical cleanup depends on compaction/repair/grace. Do not lower grace without a runbook due to zombie data risk.
8. No. `message` could have expired or never existed; inspect both the column value and the schema/default TTL.
9. Design consistent TTL propagation across tables, base retries/backfills on the same deadline, and implement reconciliation.

**Key takeaway:** In Cassandra, **every rewrite of a value can change that value's TTL**. `UPDATE` on a single column does not automatically refresh other columns; `USING TTL 300` sets a new expiration on written values; `USING TTL 0` removes expiration; and when a table has `default_time_to_live`, updates omitting TTL can still assign a new TTL. In Spring Data Cassandra, distinguish **partial CQL updates** from **whole-entity rewrites** so you do not inadvertently alter data lifecycles. Always verify with `TTL(column)`, monitor tombstones/repairs, and anchor retention to business contracts.

### Version-Specific References

- [Apache Cassandra — Time-to-live and expired data](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/overview.html)
- [Apache Cassandra — CQL UPDATE](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra — CQL functions TTL and WRITETIME](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/functions.html)
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data Cassandra — CQL template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html)
