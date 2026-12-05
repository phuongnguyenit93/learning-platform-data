# Distinguishing LWT, Batches, and Multi-Operation Relational Transactions

In a booking application, a "confirm booking" request may need to do several things: **hold a slot**, **change booking status**, **record history**, **update a query-serving table**, and **send a notification**. People accustomed to relational databases often want to wrap all of them in one transaction. On **Apache Cassandra**, however, three concepts — **lightweight transactions (LWT)**, **CQL BATCH**, and **multi-operation relational transactions** — offer very different guarantees.

- **LWT** uses a Paxos consensus mechanism to evaluate conditions such as `IF NOT EXISTS` or `IF state = ?`, typically serving **compare-and-set / optimistic locking** within a supported partition scope.
- **CQL BATCH** groups mutations to send and execute as a batch; **LOGGED**, **UNLOGGED**, and **COUNTER** variants have distinct semantics and costs. A regular BATCH **does not automatically check conditions**, **is not a multi-partition SQL transaction**, and **does not provide arbitrary business rollback**.
- **RDBMS transactions** can span multiple SQL statements, enforce isolation levels, and commit/rollback within the DBMS's transaction boundary. Cassandra provides no general equivalent across arbitrary partitions/tables, much less covering external payment gateway or email calls.

This lesson belongs to the **LWT and Optimistic Locking** chapter in the **`SPRING_DATA_CASSANDRA`** module. The module covers accessing Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL, alongside query-driven table design, partition keys, consistency, paging, and performance for distributed systems.

**Learning objectives:**

1. Distinguish **CAS conditions**, **atomicity**, **isolation**, **durability**, **rollback**, and **consistency levels**.
2. Understand the difference among regular `UPDATE`, `UPDATE ... IF`, `BEGIN LOGGED BATCH`, and SQL `BEGIN/COMMIT` transactions.
3. Choose **LOGGED/UNLOGGED/COUNTER batches** for the right purpose and avoid treating batches as a universal write speedup.
4. Grasp the limits of **conditional batches** and why multiple partitions cannot be treated as a single global LWT transaction.
5. Handle `[applied]`, timeouts, and unknown outcomes according to their true semantics.
6. Break multi-step workflows into state machines, idempotency, outbox/retry/reconciliation, or sagas.
7. Write examples with Java Driver / Spring Data Cassandra and design integration tests for mid-workflow failures.

## 1. First: Which Guarantee Is the "Transaction" Asking For?

A single requirement can bundle several different guarantees:

| Requirement | Booking Example | Related Mechanism |
| --- | --- | --- |
| **Atomicity** | Two changes in the same scope take effect together per published guarantee | Within-partition mutations, scoped batches |
| **Isolation** | Readers never observe an illegal intermediate state | DBMS/partition/transaction isolation |
| **Conditional write / CAS** | Move `PENDING` to `CONFIRMED` only if version is still 3 | LWT `IF` |
| **Durability** | Confirmed data survives according to design | Replication, commit log, consistency, batchlog |
| **Rollback** | If step 3 fails, undo prior changes before commit | Transaction engine or business compensation |
| **Global ordering** | Two geographic regions agree on which booking wins a slot | Paxos scope / writer ownership |
| **Cross-system atomicity** | If slot is held, payment is also captured or all are cancelled | Not automatic in Cassandra; requires workflow coordination |

**Do not use the single word "atomic" to stand in for all the requirements above.** A logged batch may guarantee **its mutations eventually apply**, yet that **does not mean** a transaction with general isolation and instant rollback as an app expects from an RDBMS.

### Practical Questions Before Choosing a Tool

- Must the condition be enforced on **one partition/key** or across dozens of independent keys?
- Must readers never see partial data across multiple tables during writes?
- If a request times out, can the application **reconcile**?
- Does a request span only **Cassandra** operations or also payments/emails/search indexes?
- Can the product tolerate **eventual consistency** across query-specific tables?

Answer these before picking `LWT`, `BATCH`, or a workflow architecture.

## 2. End-to-End Example: Confirming a Booking

Suppose the application must perform these steps:

1. Hold slot `S` for booking `B` if nobody holds it yet.
2. Transition booking `B` from `PENDING` to `CONFIRMED`.
3. Write a `BOOKING_CONFIRMED` history event and publish a notification.

Tables optimized for read paths:

```sql
CREATE TABLE IF NOT EXISTS reservations_by_slot (
    slot_id uuid PRIMARY KEY,
    booking_id uuid,
    state text,
    updated_at timestamp
);

CREATE TABLE IF NOT EXISTS bookings_by_id (
    booking_id uuid PRIMARY KEY,
    slot_id uuid,
    status text,
    business_version bigint,
    last_event_id uuid
);

CREATE TABLE IF NOT EXISTS booking_events_by_booking (
    booking_id uuid,
    event_sequence bigint,
    event_id uuid,
    event_type text,
    occurred_at timestamp,
    PRIMARY KEY (booking_id, event_sequence)
);
```

**Partition scopes differ:**

| Table | Partition Key | What It Protects / Reads |
| --- | --- | --- |
| `reservations_by_slot` | `slot_id` | Who currently holds a slot |
| `bookings_by_id` | `booking_id` | Current status of a booking |
| `booking_events_by_booking` | `booking_id` | Event history of a booking |

Because slot and booking are **entities with different partition keys**, an LWT on `slot_id` **does not automatically form a transaction** with an LWT on `booking_id`. Sharing `booking_id` across two tables also does not automatically turn them into a cross-table SQL transaction boundary.

In the history table, `event_sequence` must be assigned by the application **in a controlled manner**. Cassandra does not auto-generate globally sequential unique sequence numbers across multiple writers.

## 3. Quick Comparison Table of the Three Mechanisms

| Property | LWT / `IF` | Regular CQL BATCH | Multi-Statement RDBMS Transaction |
| --- | --- | --- | --- |
| Goal | CAS / conditional mutation | Group write mutations | Unit of multiple ops committed/rolled back together |
| How triggered | `IF NOT EXISTS`, `IF column = ...` | `BEGIN [LOGGED/UNLOGGED/COUNTER] BATCH` | `BEGIN`/`START TRANSACTION`, `COMMIT`/`ROLLBACK` |
| Auto-checks version before writing? | **Yes**, when condition is specified | **No**, except supported conditional batches with `IF` | Achievable via `WHERE`, locks, constraints/isolation |
| Returns `[applied]`? | **Yes** for conditional statements | Regular batch **no** | No such Cassandra column |
| Scope | Supported partition / CQL condition | Mutations in batch; depends on LOGGED/UNLOGGED and partitions | Tables/rows inside the RDBMS transaction |
| General multi-partition isolation | **No** | **No** | Yes, per engine and isolation level |
| Arbitrary multi-step rollback | No | No | Yes, within uncommitted transaction scope |
| Protects HTTP/email side effects? | No | No | Usually not either, if outside DB transaction |
| Latency / cost | Paxos; contention can be high | LOGGED has batchlog/coordination; multi-partition adds overhead | Depends on locks, logs, isolation, and workload |

**None of these options is "an RDBMS transaction, only faster" in a general sense.** Each mechanism answers a different consistency requirement.

## 4. Regular Writes and Last-Write-Wins

First, consider a statement without `IF`:

```sql
UPDATE bookings_by_id
SET status = 'CONFIRMED',
    business_version = 4
WHERE booking_id = ?;
```

This is a **regular mutation**. If writers A and B concurrently update the same cell, Cassandra reconciles values by **write timestamp** (last-write-wins), not by business version:

```text
Initial: status=PENDING, version=3

Worker A: SET status=CONFIRMED, version=4
Worker B: SET status=CANCELLED, version=4

Both regular UPDATEs can be acknowledged.
The winning value is determined by cell timestamp metadata.
There is no "B failed the condition" result because there is no IF.
```

Even with `ConsistencyLevel.ALL`, it **does not become compare-and-set**. Regular consistency governs replica response requirements, not whether `business_version` is still 3.

**Corollary:** if two workers could both emit "confirmed" and "cancelled" side effects, **regular writes + quorum** are not enough to protect the invariant.

## 5. LWT: Conditional Check and Write

LWT attaches a condition to the mutation:

```sql
UPDATE bookings_by_id
SET status = 'CONFIRMED',
    business_version = 4
WHERE booking_id = ?
IF status = 'PENDING' AND business_version = 3;
```

Here Cassandra evaluates the condition via **Paxos**, under the corresponding serial consistency scope, before treating the request as applied. Among competing requests on the same key:

- One request can receive `[applied] = true`.
- Another request can receive `[applied] = false` because status/version changed.
- **Timeouts, unavailable errors, or contention** can occur, so not every request reliably receives one of the two booleans.

### Meaning of [applied]

| Result | Interpretation |
| --- | --- |
| `[applied] = true` | LWT condition held and mutation was applied |
| `[applied] = false` | Condition did **not** hold; not a network error |
| No reliable response due to timeout | Outcome **may be unknown from the client's perspective** |

A false response sometimes includes current values of condition columns or the existing row (e.g., `INSERT IF NOT EXISTS`). **Do not assume every LWT variant returns the whole row.** When you need current data to classify conflicts, check column metadata or run a `SELECT` by key.

## 6. LWT Uses Paxos, Yet Does Not Turn the Whole Workflow into a Transaction

LWT is the right tool to protect **one condition on Cassandra-supported data**, for example:

```sql
INSERT INTO reservations_by_slot (
    slot_id, booking_id, state, updated_at
) VALUES (?, ?, 'HELD', ?)
IF NOT EXISTS;
```

It enforces the invariant "at most one booking may hold a slot" **if all writers for that slot use the same LWT path and consensus policy**.

However, after the slot-holding LWT succeeds, the app still wants:

```sql
UPDATE bookings_by_id
SET status = 'CONFIRMED'
WHERE booking_id = ?;
```

These two statements hit two different partitions. **The first LWT succeeding does not guarantee the second statement succeeds**; if step two times out, Cassandra does not automatically roll back the held slot.

### Critical Limitations

1. LWT does not bundle **multiple independent operations** into a general ACID transaction.
2. Does not enforce relational constraints like foreign keys across tables.
3. Does not automatically handle writing denormalized copies to other tables.
4. Does not guarantee an email is sent exactly once.
5. Does not protect invariants if another writer updates the same data with an **unconditional write** bypassing CAS rules.

Treat LWT as **one conditional atomic step inside a workflow**, not the entire workflow.

## 7. Serial Consistency Differs from Regular Consistency

A conditional statement typically involves **two consistency levels**:

| Category | Examples | Where Applied? |
| --- | --- | --- |
| Regular consistency | `ONE`, `LOCAL_QUORUM`, `QUORUM` | Replica response level for reads/writes and normal execution phase |
| Serial consistency | `SERIAL`, `LOCAL_SERIAL` | Scope of **Paxos/LWT** coordination |

Java Driver 4.x example:

```java
BoundStatement request = prepared.bind(slotId, bookingId, now)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(
            DefaultConsistencyLevel.LOCAL_SERIAL);
```

In a **single-datacenter** cluster, `LOCAL_SERIAL` is usually appropriate when deployment policy permits. In **multi-DC**, if writers in multiple DCs can compete for the same `slot_id`, do not assume independent `LOCAL_SERIAL` in each DC enforces a global invariant. Evaluate `SERIAL` or **single-writer ownership** per key.

**Do not confuse them:** a high regular quorum does not create CAS, and setting serial level on an `UPDATE` without `IF` does not turn it into an LWT.

## 8. Java Driver: One Explicit CAS

A gateway with a clear contract:

```java
package example.booking.data;

import java.time.Instant;
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

public final class SlotReservationGateway {
    private final CqlSession session;
    private final PreparedStatement reserve;

    public SlotReservationGateway(CqlSession session) {
        this.session = session;
        this.reserve = session.prepare("""
            INSERT INTO reservations_by_slot
                (slot_id, booking_id, state, updated_at)
            VALUES (?, ?, 'HELD', ?)
            IF NOT EXISTS
            """);
    }

    public boolean tryReserve(
            UUID slotId, UUID bookingId, Instant now) {
        BoundStatement statement = reserve.bind(
                slotId, bookingId, now)
            .setConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_SERIAL);

        ResultSet result = session.execute(statement);
        Row row = result.one();
        if (row == null) {
            throw new IllegalStateException(
                    "Missing LWT result row");
        }
        return row.getBoolean("[applied]");
    }
}
```

This illustrates **a single CAS step**; the boolean return omits timeout details because timeouts surface via exceptions. Production services should distinguish **APPLIED**, **NOT_APPLIED**, **UNKNOWN/RECONCILE**, and infrastructure errors rather than `catch(Exception) { return false; }`.

**Lifecycle:** `CqlSession` is Spring-managed and shared; `PreparedStatement` is prepared per query shape for reuse; each request builds its own `BoundStatement` with appropriate parameters and options.

## 9. What Does CQL BATCH Actually Do?

`BEGIN BATCH ... APPLY BATCH` groups **INSERT, UPDATE, and DELETE** statements into one batch. Its primary purpose is **grouped write / mutation-completion guarantees** within Cassandra's supported bounds, not an interface for dozens of arbitrary SQL statements like an RDBMS transaction.

Example illustrating **two denormalized copies**:

```sql
CREATE TABLE IF NOT EXISTS booking_summary_by_id (
    booking_id uuid PRIMARY KEY,
    tenant_id uuid,
    status text
);

CREATE TABLE IF NOT EXISTS booking_summary_by_tenant (
    tenant_id uuid,
    booking_id uuid,
    status text,
    PRIMARY KEY (tenant_id, booking_id)
);

BEGIN LOGGED BATCH
    INSERT INTO booking_summary_by_id
        (booking_id, tenant_id, status)
    VALUES (?, ?, ?);

    INSERT INTO booking_summary_by_tenant
        (tenant_id, booking_id, status)
    VALUES (?, ?, ?);
APPLY BATCH;
```

The two tables have different partition keys, making this a **multi-partition/multi-table batch**. `LOGGED` uses a **batchlog** to aid mutation recovery if the coordinator fails. However, a reader querying both tables while the batch is applying **is not guaranteed** to observe a cross-table consistent snapshot like an RDBMS.

### BATCH Is Not a General Speedup

`BATCH` **does not** collapse multiple partitions into one partition or reduce how many replicas must be written. Multi-partition batches can increase coordinator load, batchlog overhead, network traffic, and latency. Cassandra generally favors **small, purposeful batches** rather than grouping unrelated mutations solely to cut client round trips.

## 10. LOGGED, UNLOGGED, and COUNTER BATCH

| Type | Primary Meaning | Warning |
| --- | --- | --- |
| `LOGGED BATCH` | Uses batchlog to recover grouped mutations under Cassandra semantics | Does not create cross-partition SQL isolation; multi-partition overhead |
| `UNLOGGED BATCH` | Skips batchlog protection for multi-partition mutation groups | Across multiple partitions, failures can leave partial mutations applied |
| `COUNTER BATCH` | Dedicated to counter updates | Do not mix counters and non-counters; does not replace inventory CAS |

Syntax examples:

```sql
BEGIN LOGGED BATCH
    INSERT INTO booking_summary_by_id
        (booking_id, tenant_id, status)
    VALUES (?, ?, ?);
    INSERT INTO booking_summary_by_tenant
        (tenant_id, booking_id, status)
    VALUES (?, ?, ?);
APPLY BATCH;

-- Use UNLOGGED only when scope/cost is clearly understood.
BEGIN UNLOGGED BATCH
    UPDATE booking_summary_by_id
    SET status = ? WHERE booking_id = ?;
APPLY BATCH;
```

The single-statement `UNLOGGED` snippet **is not a recommendation to wrap a single UPDATE in a batch**; it is purely to show syntax. For a single mutation, executing a regular statement is cleaner.

### COUNTER Is Not for the "Remaining Slots Must Be >= 0" Invariant

Cassandra counters have distinct limits and semantics. Never treat `COUNTER BATCH` as if it were:

```sql
UPDATE inventory SET available = available - 1
WHERE available > 0;
```

That conditional SQL **is not** valid CQL counter CAS. To prevent overselling slots, model **explicit allocation units** and a dedicated concurrency strategy (such as holding a slot/key via LWT) rather than assuming counter decrements are transactional.

## 11. BATCH Atomicity Does Not Mean Multi-Partition Isolation

Confusion often arises because the word **atomic** is sometimes used when describing logged batches.

A logged batch uses a batchlog to help Cassandra **eventually finish all mutations in the batch** even if the coordinator crashes after logging the batch. However:

1. Mutations on different partitions **can apply and become visible at different times**.
2. A reader querying each table/partition separately can observe **intermediate states**.
3. If a client times out, **never conclude the batch did not run**; some or all mutations may have applied or will be replayed.
4. There is no arbitrary `ROLLBACK` for writes already queued for batchlog recovery.
5. Durability, visibility, and failure handling also depend on replication, consistency, schema, and cluster health.

```mermaid
sequenceDiagram
    participant A as Application
    participant C as Coordinator
    participant L as Batchlog/replicas
    participant P as Partition A
    participant Q as Partition B
    A->>C: BEGIN LOGGED BATCH (A, B)
    C->>L: Record batchlog per protocol
    C->>P: Mutation A
    P-->>C: Ack A
    Note over Q: Mutation B may not be visible yet here
    C->>Q: Mutation B
    Q-->>C: Ack B
    C-->>A: Result per consistency/failures
    Note over L,Q: If needed, batchlog replays; not an SQL rollback
```

This diagram illustrates **non-simultaneous visibility** across partitions; actual wire-level ordering and batchlog timing vary by version, topology, and failure mode.

### When Is Isolation Stronger?

Within **a single partition**, Cassandra provides atomicity/isolation guarantees for mutations and batches within that scope under its supported model. Never extrapolate that guarantee into **cluster-wide multi-partition isolation** just because all statements sit between `BEGIN BATCH` and `APPLY BATCH`.

## 12. Single-Partition Batches vs. Multi-Partition Batches

Suppose a booking has multiple line items in the same partition:

```sql
CREATE TABLE IF NOT EXISTS booking_items_by_booking (
    booking_id uuid,
    item_no int,
    item_state text,
    note text,
    PRIMARY KEY (booking_id, item_no)
);
```

Items of one booking share **the same `booking_id`**, meaning the same partition in the table:

```sql
BEGIN UNLOGGED BATCH
    UPDATE booking_items_by_booking
    SET item_state = 'CONFIRMED'
    WHERE booking_id = ? AND item_no = 1;

    UPDATE booking_items_by_booking
    SET item_state = 'CONFIRMED'
    WHERE booking_id = ? AND item_no = 2;
APPLY BATCH;
```

This illustrates grouping mutations within a single partition. Both `booking_id` markers must bind to **the exact same value** per the caller contract.

**What it does not do:** the batch above does not check that both items were previously `PENDING`. If another writer is moving an item to `CANCELLED`, unconditional writes still follow Cassandra's conflict resolution rules.

### Never Design Giant Partitions Just to Enable Single-Partition Batches

Cramming every booking of a tenant into one partition to use single-partition batches causes **hot partitions**, huge partition sizes, compaction/tombstone overhead, and replica pressure. Partition keys must first match **query shapes and data/load bounds**, and only then consider batching.

## 13. Conditional Batches: What About BATCH with IF?

CQL also supports **conditional batches** within bounds/constraints permitted by Cassandra. With **`IF` mutations** inside a valid single partition, a batch can use **Paxos/LWT** to evaluate conditions rather than merely grouping writes.

Example of intending to "confirm two items that are both PENDING" in **one partition**:

```sql
BEGIN BATCH
    UPDATE booking_items_by_booking
    SET item_state = 'CONFIRMED'
    WHERE booking_id = ? AND item_no = 1
    IF item_state = 'PENDING';

    UPDATE booking_items_by_booking
    SET item_state = 'CONFIRMED'
    WHERE booking_id = ? AND item_no = 2
    IF item_state = 'PENDING';
APPLY BATCH;
```

**Necessary warning:** This is an **illustrative conditional batch pattern**; verify exact syntax/limits on your **real Cassandra server version** and ensure all statements target **the same partition** as required by conditional batches. Never infer that arbitrary pairs of partitions, arbitrary sets of tables, or arbitrary conditions can be put into a conditional batch to get a global ACID transaction.

### A Conditional Batch Is Not a "Stronger" Logged Batch

| Criterion | Regular BATCH | Conditional BATCH |
| --- | --- | --- |
| Has `IF` | No | Yes, per supported syntax |
| Checks prior state/version | No | Yes, via Paxos |
| Condition scope | No CAS | Restricted to supported partition/statements |
| `[applied]` result | Not part of regular batch contract | Present per conditional outcome |
| Multi-partition RDBMS rollback | No | No |
| Load / latency | Batch overhead, varies by type | Adds LWT consensus overhead |

**Never call a regular batch an LWT**, and never call a valid conditional batch a cross-table/arbitrary-partition SQL transaction.

## 14. Why Not Wrap the 3 Booking Steps in One Logged Batch?

A common anti-pattern:

```sql
-- ANTI-PATTERN: no slot-ownership condition.
BEGIN LOGGED BATCH
    INSERT INTO reservations_by_slot (
        slot_id, booking_id, state
    ) VALUES (?, ?, 'HELD');

    UPDATE bookings_by_id
    SET status = 'CONFIRMED'
    WHERE booking_id = ?;
APPLY BATCH;
```

If two customers submit batches with **the same `slot_id` and different `booking_id`s**, both batches can be accepted as regular mutations; the slot's final value obeys last-write-wins, **providing zero guarantee that only one request won the slot**.

Adding `LOGGED` does not create `IF NOT EXISTS`. Adding `LOCAL_QUORUM` does not turn slot uniqueness into CAS either.

**Conceptually right approach:** use a conditional LWT to establish slot ownership, and **then** orchestrate the remaining steps with an idempotent workflow and per-step error handling.

## 15. Relational Transactions: Key Differences

An RDBMS such as PostgreSQL can support:

```sql
-- PostgreSQL-style SQL example, not CQL.
BEGIN;

UPDATE inventory
SET available = available - 1
WHERE sku = 'ROOM-101' AND available > 0;

-- Application checks affected row count; if 0, ROLLBACK.
INSERT INTO bookings (booking_id, sku, status)
VALUES ('booking-123', 'ROOM-101', 'CONFIRMED');

COMMIT;
```

If the app decides not to proceed before `COMMIT`, it can `ROLLBACK` to undo changes **within that DB transaction**. An RDBMS also provides constraints, locks, isolation levels, and engine-level concurrency checks.

In Cassandra, there is no general equivalent to:

```text
BEGIN TRANSACTION;
  LWT hold slot S;
  UPDATE booking B;
  INSERT event E;
  call Payment API;
  send email;
ROLLBACK everything if the last step fails;
```

**Even an RDBMS transaction does not automatically roll back an external payment API or email.** Cross-system consistency still requires outboxes, sagas, idempotency, or an appropriate coordination mechanism.

### ACID Differs from Cassandra Consistency Levels

"Consistency" in ACID refers to **transaction constraints/invariants**; "consistency level" in Cassandra refers to **replica acknowledgments / consensus scope**. The shared word must never be conflated.

## 16. Letter-by-Letter ACID Comparison

| Letter | RDBMS Transaction (Engine-Scoped) | Cassandra LWT | Cassandra BATCH |
| --- | --- | --- | --- |
| **A — Atomicity** | Whole-transaction commit/rollback supported by engine | Atomic conditional decision within supported scope | Grouped write guarantees per batch type/scope; **no arbitrary rollback** |
| **C — Consistency** | Pre/post-transaction constraints/invariants enforced by engine | Protects **explicit CQL condition**; unaware of all business rules | Does not check versions/invariants automatically |
| **I — Isolation** | Isolation levels like READ COMMITTED, REPEATABLE READ, SERIALIZABLE per engine | LWT consensus, **not free-form multi-op SQL isolation** | Single-partition has specific guarantees; **multi-partition has no general isolation** |
| **D — Durability** | WAL/storage and engine settings | Relies on Cassandra replication/durability and conditional outcome | LOGGED has batchlog recovery; still depends on replication/CL/cluster |

Never read this table as claiming every RDBMS always runs `SERIALIZABLE` or every Cassandra write shares one fixed guarantee. **Configuration, versions, topology, and query shapes always matter.**

## 17. Does Spring's @Transactional Turn Cassandra into an RDBMS?

In Spring projects, `@Transactional` often brings JPA/JDBC transaction managers to mind. However, **an annotation works only when a transaction manager supporting those underlying operations** is configured and scoped properly.

```java
@Transactional
public void confirmBooking(UUID slotId, UUID bookingId) {
    reserveSlotUsingCassandra(slotId, bookingId);
    updateBookingUsingCassandra(bookingId);
    sendEmail(bookingId);
}
```

**Never conclude** from the annotation above that Cassandra will automatically roll back the slot reservation if `updateBookingUsingCassandra` or `sendEmail` fails.

Distinguish:

1. Spring `@Transactional` is a **declarative programming model**.
2. A `PlatformTransactionManager`/`ReactiveTransactionManager` is bound to specific resources; it cannot magically turn arbitrary connectors into one global transaction.
3. **Spring Data Cassandra does not provide multi-statement/multi-table ACID transactions like JPA/JDBC** merely via Repositories/`CassandraTemplate`.
4. Without a suitable transaction manager, the annotation either lacks the expected semantics or fails configuration; if another resource's transaction manager exists, it still does not enlist Cassandra and email automatically.

**Right practice:** design explicit workflows and test failure/recovery directly rather than treating an annotation as a cross-step rollback promise.

## 18. Spring Data Cassandra: Abstractions Do Not Change Database Semantics

An application may use:

- `CassandraRepository`: CRUD, derived queries, `@Query`.
- `CassandraTemplate`: entity mapping, `Query`/`Update`, and versioned entity APIs.
- `CqlOperations`/`CqlTemplate`: CQL, callbacks, `RowMapper`.
- `CqlSession`: direct Java Driver, `PreparedStatement`/`BatchStatement`/`ResultSet`.

**Choosing an abstraction does not change the database's guarantees.**

| API | Suitable Operations | What to Verify |
| --- | --- | --- |
| Repository `save(...)` | Standard entity writes | Is `@Version` or a condition present? Is optimistic locking active? |
| `@Version` entity repository | Optimistic locking supported by Spring Data | Version mapping, conditional outcomes/exceptions |
| `CassandraTemplate` | Mapping, queries, options, and module-supported operations | Generated CQL, conditions, consistency, version behavior |
| `CqlOperations` | CQL with bindings/callbacks | Can it read `[applied]`/current fields if needed? |
| Java Driver `CqlSession` | LWTs, batches, specialized options | Right statement types, CL, serial CL, timeout handling |

If a task only needs keyed CRUD, a Repository makes sense. If it requires **"claim slot only if absent"** or **"inspect exact LWT results,"** use an explicit CAS-capable API; when both `[applied]` and metadata are needed, a custom driver gateway is usually clearer.

## 19. @Version Is Not BATCH

Spring Data Cassandra supports optimistic locking for entities with `@Version` in compatible versions. Example:

```java
import java.util.UUID;
import org.springframework.data.annotation.Version;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("bookings_by_id")
public class BookingState {
    @PrimaryKey("booking_id")
    private UUID bookingId;

    private String status;

    @Version
    @Column("business_version")
    private Long businessVersion;

    // Constructors, getters/setters per Spring Data conventions.
}
```

With proper framework/mapper configuration, `@Version` optimistic locking can use LWT conditions to check version and raise `OptimisticLockingFailureException` if another writer changed the record.

However:

- `@Version` **guards versioned entity updates**, not multi-partition transactions.
- It does not replace state-machine rules like "never transition `CANCELLED` back to `PENDING`."
- It does not automatically write an audit event log alongside state in a cross-table SQL transaction.
- If another writer uses unconditional `UPDATE`, it can weaken the invariant.
- Do not assume optimistic-lock exceptions always carry the current row; re-reading may be needed.

**Ask both questions in code review:** "Is optimistic locking active on this entity?" and "How does the multi-table workflow recover if a downstream step fails?" These are two separate questions.

## 20. Java Driver: Writing a LOGGED Batch

Driver 4.x provides `BatchStatement` and `DefaultBatchType`. An example writing **two projection tables** with prepared statements:

```java
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class ProjectionBatchGateway {
    private final CqlSession session;
    private final PreparedStatement byId;
    private final PreparedStatement byTenant;

    public ProjectionBatchGateway(CqlSession session) {
        this.session = session;
        this.byId = session.prepare("""
            INSERT INTO booking_summary_by_id
                (booking_id, tenant_id, status)
            VALUES (?, ?, ?)
            """);
        this.byTenant = session.prepare("""
            INSERT INTO booking_summary_by_tenant
                (tenant_id, booking_id, status)
            VALUES (?, ?, ?)
            """);
    }

    public void writeProjections(
            UUID bookingId, UUID tenantId, String status) {
        BatchStatement batch = BatchStatement
            .builder(DefaultBatchType.LOGGED)
            .addStatement(byId.bind(bookingId, tenantId, status))
            .addStatement(byTenant.bind(tenantId, bookingId, status))
            .setConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_QUORUM)
            .build();

        session.execute(batch);
    }
}
```

**What this code guarantees and does not guarantee:**

- It is a **CQL logged batch**, not an SQL chain with a transaction manager.
- It has no `IF`, so it checks neither booking state nor version before writing.
- It touches **two different partitions** and pays batchlog overhead.
- It does not promise readers will see **both tables update simultaneously**.
- On timeout, callers must not assume "both rolled back."

This illustrates the API choice—**not a blanket recommendation for logged multi-partition batches on every projection update**. At high scale, benchmark and consider event-driven updates/reconciliation.

## 21. When Should You Use BatchStatement?

Appropriate cases:

1. Grouping a small number of clearly related mutations, especially **within the same partition** and within Cassandra's supported scope.
2. Requiring group-completion recovery and accepting **logged batch overhead**.
3. Applying **multiple columns/rows in the same partition** as one update unit without needing cross-partition CAS.
4. A **single-partition** conditional batch supported by server docs/version and verified by integration tests.

Cases where batches should not be the default:

- Sending 10,000 mutations across thousands of partitions just to make fewer network calls.
- Using logged batches as a distributed write-throughput booster.
- Mixing counter updates with non-counter updates.
- Treating a batch as a distributed lock across multiple partitions.
- Using batches to simulate business rollback after an external API call.
- Grouping unrelated mutations merely because they arrive in the same HTTP request.

**Oversized batches** spike memory/network/CPU, trigger server warnings, and inflate tail latency. Keep batches small, measure p95/p99, partition counts, and byte sizes, and consider bounded-concurrency async writes instead of huge batches.

## 22. Do LWT and BATCH Prevent Lost Updates Equally?

No. Compare two update approaches:

**A. Unconditional batch:**

```sql
BEGIN LOGGED BATCH
    UPDATE bookings_by_id
    SET status = 'CONFIRMED'
    WHERE booking_id = ?;
APPLY BATCH;
```

This is still a **regular write**. Another writer can write `CANCELLED` with a higher timestamp and win; callers receive no `[applied] = false` for a stale version.

**B. Conditional LWT:**

```sql
UPDATE bookings_by_id
SET status = 'CONFIRMED',
    business_version = 4
WHERE booking_id = ?
IF status = 'PENDING' AND business_version = 3;
```

LWT B checks version/state inside the CAS protocol. It pays **extra consensus cost**, in exchange for enforcing the condition that A lacks.

**Conclusion:** choose LWT when you need **write-time condition checks**, not to "bundle statements." Choose BATCH when you need **mutation grouping under well-understood semantics**, not to get a relational transaction.

## 23. Never Mix Conditional and Unconditional Writes on an Invariant

Suppose Service A uses only:

```sql
INSERT INTO reservations_by_slot (
    slot_id, booking_id, state
) VALUES (?, ?, 'HELD')
IF NOT EXISTS;
```

Yet backfill job B runs:

```sql
UPDATE reservations_by_slot
SET booking_id = ?, state = 'HELD'
WHERE slot_id = ?;
```

B can **bypass the LWT condition** and overwrite protected state. A system cannot claim "slots are always unique under CAS policy" unless all writers obey the policy.

Likewise, a logged batch containing a regular write to `reservations_by_slot` does not join Paxos with other LWTs merely by targeting the same table.

**Write paths to audit:** APIs, background workers, data migrations, admin UIs, retry/reconciliation jobs, failover scripts, and services in other DCs.

## 24. Multi-DC: Serial Consistency and Batchlogs Do Not Replace Each Other

In multi-datacenter Cassandra:

- `SERIAL`/`LOCAL_SERIAL` governs the **Paxos consensus scope** of LWTs.
- `QUORUM`/`LOCAL_QUORUM` governs **regular consistency**.
- `LOGGED BATCH`'s batchlog governs **mutation-group completion**, **not** Paxos CAS.

Choosing `LOCAL_SERIAL` can reduce cross-DC cost under **single-DC writer ownership**. However, if multiple DCs can concurrently create competing reservations for the same `slot_id`, evaluate `SERIAL` or global ownership rather than treating independent `LOCAL_SERIAL` calls as one global transaction.

Multi-DC logged batches **do not guarantee immediate cross-table read-your-writes** across all DCs, and do not turn projection tables into globally synchronized snapshots.

## 25. Multi-Step Workflows: Put LWT Results Inside a State Machine

A disciplined design separates **the slot-hold decision** from **subsequent actions**:

```mermaid
flowchart TD
    A["HTTP request to confirm booking B"] --> B["Authorize, validate idempotency key"]
    B --> C["LWT: hold slot S IF NOT EXISTS"]
    C --> D{"[applied]?"}
    D -->|"false"| E["Conflict / inspect owner"]
    D -->|"timeout"| F["UNKNOWN: verification read / reconcile"]
    D -->|"true"| G["Record HOLD step succeeded"]
    G --> H["Transition booking state via condition/version"]
    H --> I{"State step succeeded?"}
    I -->|"Yes"| J["Record event / publish notification idempotently"]
    I -->|"No / unknown"| K["Recovery / retry / compensate per policy"]
```

### An Illustrative State Machine

```text
REQUESTED
    -> SLOT_HELD
    -> CONFIRMED
    -> EVENT_PUBLISHED

On failure:
    SLOT_HELD -> RELEASE_PENDING -> RELEASED
or
    SLOT_HELD -> RECONCILIATION_REQUIRED
```

**Note:** releasing a slot is **a new operation**, not an atomic rollback of the succeeded LWT. Releases should be conditional—**delete/change only while the owner is still booking B**—to avoid releasing a slot already transferred to another booking.

## 26. Compensating Actions Are Not Rollbacks

Suppose a slot was held via LWT, yet updating booking state failed. One option is **compensating** by releasing the slot:

```sql
DELETE FROM reservations_by_slot
WHERE slot_id = ?
IF booking_id = ?;
```

This is a **conditional DELETE** to avoid deleting another owner's reservation. However, consider:

- If another worker is still confirming the booking, compensation may race with the workflow.
- A timeout on `DELETE` itself has an unknown outcome that requires verification.
- If the slot hold carries a TTL, expiration and release can interact; never treat TTL as transaction rollback.
- You need a **state machine** specifying exactly when release is allowed.

**Compensation** is a new business operation that can fail and can be observed. It **does not erase history** of prior actions like an uncommitted RDBMS rollback.

## 27. Outboxes and Sagas: When External Steps Exist Outside Cassandra

If the workflow includes:

```text
Hold slot in Cassandra
    -> Charge payment provider
    -> Save booking state
    -> Send email
```

you cannot expect a `BEGIN BATCH` to commit or roll back **both the payment provider and email** together.

Typical workflow building blocks needed:

1. Stable **idempotency key** for the same booking intent.
2. **Durable state** per step (`PENDING`, `HELD`, `CHARGED`, `CONFIRMED`, `COMPENSATING`...).
3. **Bounded retries** with backoff and error classification.
4. **Outbox/event publishing** or a reliable queue for notifications, with consumer deduplication.
5. **Reconciliation** for timed-out/unknown requests.
6. **Compensation/sagas** when earlier steps succeeded and later steps failed.

### Caution with Outboxes on Cassandra

"Writing state and outbox in the same transaction" is a familiar RDBMS pattern. On Cassandra, **never assume two state/outbox tables in two partitions form an RDBMS-isolated transaction** simply because they are written in a logged batch. Evaluate same-partition storage models, exact guarantees, idempotent publishers, and recovery.

Never call a system "end-to-end exactly-once" just because Cassandra has logged batches or LWT; external APIs and message brokers have their own failure modes.

## 28. Idempotency and Unknown Outcomes After Timeouts

A common mistake:

```java
try {
    return gateway.tryReserve(slotId, bookingId, now);
} catch (RuntimeException e) {
    return false; // WRONG: timeout does not mean condition failed.
}
```

Proper classification:

| Outcome | Meaning | Recovery |
| --- | --- | --- |
| LWT `[applied] = true` | Slot held under condition | Proceed to next step |
| LWT `[applied] = false` | Slot already claimed / condition unmet | Check owner and request ID; may be own retry |
| LWT timeout | May have committed | Read-verify and compare booking ID / idempotency key |
| LOGGED BATCH timeout | Unsure how far mutations applied/replayed | Reconcile both tables; do not rush a false rollback |
| UNLOGGED BATCH multi-partition failure | Only some mutations may have applied | Reconcile each partition |
| Payment HTTP timeout | Unsure whether payment charged | Query provider using idempotency key / reference ID |

**Never generate a new booking ID on each retry of the same request** if you want to recognize an already-succeeded slot hold. Define stable IDs and reconciliation states.

## 29. Recovering When Two Denormalized Tables Diverge

Suppose `booking_summary_by_id` shows `CONFIRMED`, while `booking_summary_by_tenant` still shows `PENDING`.

Instead of trying to "roll back both tables," an event-driven workflow typically:

1. Identifies the **source of truth** for booking state (e.g., the versioned state table).
2. Detects drifted projections via audits/events/versions or reconciliation jobs.
3. Rewrites projections keyed by **known version**, preventing stale events from overwriting newer ones.
4. Applies retries/idempotency per projection.
5. Monitors convergence lag and stuck discrepancies.

If a user-facing response must be strongly consistent right after a business step, you may need to **read from the source-of-truth table** rather than relying on an eventually consistent projection immediately after writing.

### Note on Versions

A `business_version` column written by regular `UPDATE` **is not automatically an optimistic lock**. To stop stale workers from overwriting newer projections, design CAS/version conditions or appropriate storage models. Never treat an increasing integer in a payload as a guarantee Cassandra will prefer that version under LWW.

## 30. Performance: Pick Partition Scope Before Picking Batches

Measure performance by query shape and topology:

| Mechanism | Metrics to Track |
| --- | --- |
| LWT | p50/p95/p99, CAS contention, applied-false rate, serial consistency, timeouts |
| LOGGED BATCH | Batchlog overhead, bytes/batch, partitions/batch, coordinator load, timeouts |
| UNLOGGED BATCH | Partial failures, partition count, latency, recovery cost |
| Single-partition operations | Partition size, hot keys, tombstones, compaction, replica health |
| Workflow | Time-to-confirm, pending compensation, retry counts, message lag |
| Multi-DC | Cross-DC RTT, replication lag, writer ownership, failover |

**Do not benchmark merely on "one batch is faster than 10 sequential calls"** if the batch groups distinct partitions while individual calls can execute asynchronously via the driver with bounded concurrency.

### A Fair Comparison Test

1. Hold RF/topology, regular CL, payload, mutation count, and partition count constant.
2. Compare single-partition writes, logged multi-partition batches, and bounded async writes.
3. For LWT, test both **same-key contention** and **independent keys**.
4. Record timeouts/unknown outcomes and reconciliation cost, not just raw throughput.
5. Inspect schema, data distribution, tombstones, and compaction whenever p99 rises.

LWT and batches have different semantics, so **never pick "the fastest" while ignoring the invariant**.

## 31. Common Misconceptions

| Misconception | Correction |
| --- | --- |
| "`BEGIN LOGGED BATCH` equals `BEGIN TRANSACTION`." | No; there is no general multi-partition SQL isolation/rollback. |
| "`LOGGED` means all readers see every table change simultaneously." | No; cross-partition isolation is not guaranteed. |
| "`UNLOGGED` batch is cheaper so always use it." | Wrong; evaluate scope, partial failures, and workload. |
| "`COUNTER BATCH` guarantees never overselling slots." | No; counters are not conditional inventory CAS. |
| "`LOCAL_QUORUM` is enough to prevent lost updates." | No; you need LWT/version conditions. |
| "`IF NOT EXISTS` rolls back an UPDATE in another partition." | No; LWT protects only its own scope. |
| "`@Transactional` on a Spring service wraps Cassandra + email." | No transaction manager or semantics provides that automatically. |
| "Switching Repository to CassandraTemplate gives multi-step transactions." | No; abstractions do not alter the DB model. |
| "Batch failure means zero mutations happened." | No; partial writes or ongoing replay may happen depending on type and failure. |
| "LWT timeout equals `[applied] = false`." | No; timeouts can leave unknown outcomes. |
| "`@Version` protects every denormalized table." | No; optimistic locking protects operations/entities within its used scope. |
| "LWT fixes hot partitions and missing-key queries." | No; design tables around queries and distribute load. |
| "Compensation is a perfect rollback." | No; it is a new business step that can itself fail. |
| "Outbox inside a `LOGGED BATCH` is end-to-end exactly-once." | No; requires proper publisher/consumer/recovery and isolation design. |

## 32. Lab Exercise A: Comparing Regular UPDATE and LWT

Practice in a **test keyspace**, never using real bookings/slots.

**Step 1 — Create table:**

```sql
CREATE TABLE IF NOT EXISTS bookings_by_id (
    booking_id uuid PRIMARY KEY,
    slot_id uuid,
    status text,
    business_version bigint,
    last_event_id uuid
);
```

**Step 2 — Insert a booking:**

```sql
INSERT INTO bookings_by_id
    (booking_id, status, business_version)
VALUES
    (d3ca3220-2216-48ea-b58e-425e77744cc4, 'PENDING', 3);
```

**Step 3 — Try regular UPDATE with two workers:** one writes `CONFIRMED`, the other writes `CANCELLED`. Observe that both can receive write acknowledgments while the final value depends on timestamps.

**Step 4 — Reinitialize test data with another ID**, same `PENDING`/version 3 state, then have two workers run:

```sql
UPDATE bookings_by_id
SET status = 'CONFIRMED', business_version = 4
WHERE booking_id = ?
IF status = 'PENDING' AND business_version = 3;

-- Second writer uses same expected state/version but SETs CANCELLED.
```

**Step 5 — Read `[applied]`:** within the same LWT scope, with no bypassing writers and valid responses for both, **both cannot CAS-transition version 3 to version 4 successfully**.

**Step 6 — Test timeout:** deliberately simulate lost client responses in a test environment. Implement `UNKNOWN_RECONCILE` logic instead of treating every exception as false.

## 33. Lab Exercise B: Multi-Partition Batches and Partial Visibility

**Step 1 — Create two projection tables** as in Section 9 and insert a test booking.

**Step 2 — Write a LOGGED BATCH** updating both projections with the same status. Note that the statement **has no version condition**, and do not assume the batch is CAS.

**Step 3 — Have readers query both tables independently** while writers run controlled repeated updates. Observe there is no atomic two-table snapshot contract; experimental timing varies.

**Step 4 — In a controlled integration environment**, simulate coordinator/network failures. Verify how the app classifies timeouts and **re-reads both tables** before deciding to retry.

**Step 5 — Compare with an UNLOGGED multi-partition batch**, noting partial-application risk and reconciliation needs. Never assume a batch can roll back to the initial state.

**Step 6 — Try a single-partition batch** on `booking_items_by_booking`, ensuring all updates share the same `booking_id`. Compare isolation scope against the two-partition case.

**Step 7 — If your Cassandra version supports the conditional batch in Section 13**, test once with all conditions true and once with an item no longer `PENDING`. Read `[applied]` and confirm it is distinct from regular write batches.

## 34. Lab Exercise C: Designing a Recoverable Workflow

From the booking problem:

1. Designate **sources of truth**: slot ownership in `reservations_by_slot` and booking state in a versioned state table.
2. Design stable `requestId`/`bookingId` across retries.
3. Implement the **slot-holding LWT** returning three outcomes: **APPLIED**, **NOT_APPLIED**, **UNKNOWN**.
4. After holding the slot succeeds, transition booking state with **CAS/version checks**.
5. Simulate the state step failing after the slot was already held.
6. Decide policy: **idempotent retry**, **reconcile**, or owner-checked **conditional release**.
7. Specify publishing `BOOKING_CONFIRMED` with an idempotent consumer.
8. Write tests interrupting between every step, not just the happy path.
9. Draw the end-state matrix per failure mode: slot held/not held, booking confirmed/pending, event published/not published.
10. Measure recovery time for the system to move from intermediate states back to valid states.

**Passing criteria:** learners can explain why **no single `BEGIN BATCH`** solves the entire workflow, and protect invariants using the right mechanism at each step.

## 35. Self-Check Questions

**Question 1.** Does CQL `BEGIN LOGGED BATCH` create a multi-partition SQL transaction with rollback?

<details>
<summary>Suggested Answer</summary>

No. A logged batch uses a batchlog to recover grouped mutations under Cassandra semantics; it does not provide general SQL isolation/rollback across multiple partitions and external side effects.
</details>

**Question 2.** Is setting `LOCAL_QUORUM` on a regular `UPDATE` enough to enforce `IF status = 'PENDING'`?

<details>
<summary>Suggested Answer</summary>

No. Regular consistency governs replica responses only; you need `IF`/LWT conditions or a valid CAS mechanism to verify prior state.
</details>

**Question 3.** What is the difference between `LOGGED` and `UNLOGGED` when a batch spans multiple partitions?

<details>
<summary>Suggested Answer</summary>

`LOGGED` uses a batchlog to assist completion/replay of the mutation group on failures; `UNLOGGED` lacks that safeguard for multi-partition batches, risking only partial mutations applying on error. Neither provides general multi-partition RDBMS isolation.
</details>

**Question 4.** Can a conditional batch include arbitrary partitions and guarantee global CAS?

<details>
<summary>Suggested Answer</summary>

No. Conditional batches have strict same-partition and CQL/version constraints; they are not arbitrary cross-table/cross-partition distributed transactions.
</details>

**Question 5.** When an LWT returns `[applied] = false`, what does that mean?

<details>
<summary>Suggested Answer</summary>

The condition did not hold, so the conditional mutation was not applied. It is a valid result, not a timeout. Check returned current fields or re-read if needed.
</details>

**Question 6.** The slot-holding LWT succeeds, and then updating booking state fails. Does Cassandra roll back the slot automatically?

<details>
<summary>Suggested Answer</summary>

No. Two steps on independent partitions do not belong to an RDBMS transaction. You need retries, reconciliation, or a safely designed conditional compensation.
</details>

**Question 7.** Does `@Transactional` roll back Cassandra and a Payment API together?

<details>
<summary>Suggested Answer</summary>

No. A Spring transaction manager governs specific resources; Cassandra lacks multi-step ACID transactions like JDBC/JPA, and external Payment APIs are outside that rollback scope anyway.
</details>

**Question 8.** Why does an LWT timeout differ from `[applied] = false`?

<details>
<summary>Suggested Answer</summary>

Timeouts leave the client uncertain of the outcome; the mutation may have applied. `false` confirms the condition failed. Timeouts require idempotency/reconciliation.
</details>

**Question 9.** Why should you not pack thousands of partitions into one `LOGGED` batch to boost speed?

<details>
<summary>Suggested Answer</summary>

Large batches incur heavy batchlog/coordinator/network overhead without reducing replicas/partitions to write; they can spike latency/heap and operational risk. Keep batches small and benchmark against bounded-concurrency async writes.
</details>

**Question 10.** Is compensation identical to `ROLLBACK` before `COMMIT` in an RDBMS?

<details>
<summary>Suggested Answer</summary>

No. Compensation is a new mutation/business step that is observable and can itself fail; it needs owner/version conditions, idempotency, and outcome tracking.
</details>

**Question 11.** Does `@Version` merge all denormalized tables into one transaction?

<details>
<summary>Suggested Answer</summary>

No. It supports optimistic locking for framework-managed operations/entities, without merging other partitions/tables or external side effects outside Cassandra.
</details>

**Question 12.** If users must never see stale/missing projections immediately after confirmation, what should you do?

<details>
<summary>Suggested Answer</summary>

Designate the source of truth, consider reading directly from the confirmed state table, or build explicit publication/reconciliation/status cursors. `LOGGED` batches do not provide multi-partition projection snapshots to all readers.
</details>

## 36. Design and Review Checklist

Before using LWT or BATCH in production:

1. What is the **exact invariant**? "One owner per slot," "version increments by one," or "three tables always identical at every instant"?
2. Do mutations target **the same partition** or multiple distinct partitions/tables?
3. When conditions are needed, are `IF`/CAS or `@Version` used properly?
4. If using conditional batches, are **partition constraints and CQL/server versions** verified?
5. If using logged batches, are **batchlog, partial visibility, and recovery** understood?
6. Are you creating **oversized batches** chasing throughput without benchmarking?
7. If using unlogged multi-partition batches, is there a **partial failure** plan?
8. Are counters mixed with non-counters or expected to support counter CAS?
9. Do any writers/jobs bypass LWT with unconditional updates?
10. Are **regular and serial consistency** configured for your RF/multi-DC topology?
11. Are `[applied] = false`, timeouts, and schema/permission errors separated?
12. Is there a stable **idempotency key** across retries?
13. Is there a state machine and safe **compensation** policy when later steps fail?
14. Are outboxes/idempotent consumers and reconciliation present for projections/events?
15. Do you know **which transaction manager** `@Transactional` uses and which resources it actually covers?
16. Are mid-workflow interruptions, multi-writer races, and failovers tested?
17. Are conflict rates, batch sizes, p95/p99, unknown outcomes, hot partitions, and recovery lag measured?
18. Are runbooks clear for support/ops handling **HELD bookings that are not yet CONFIRMED**?

## 37. Key Takeaways

- **LWT** is Cassandra's mechanism using **Paxos** to run **conditional writes / CAS** within supported bounds. It returns `[applied]` and incurs consensus overhead.
- **Regular CQL BATCH** groups mutations; **LOGGED** uses a batchlog to recover write groups, **UNLOGGED** lacks that multi-partition safeguard, and **COUNTER** is strictly for counter semantics.
- **BATCH does not create CAS**, and **LOGGED provides no multi-partition RDBMS isolation/rollback**.
- **Conditional BATCH** uses `IF` under strict partition/CQL rules; it is not an arbitrary global transaction.
- **Relational transactions** span multiple statements with engine-enforced commit/rollback and isolation; Cassandra provides no general equivalent via `@Transactional`/Repository/`CassandraTemplate`.
- **Regular consistency differs from serial consistency**: `LOCAL_QUORUM` does not replace `LOCAL_SERIAL`, and `ALL` does not turn `UPDATE` into CAS.
- **Timeout does not mean "not written"**: LWTs, logged batches, and external APIs have unknown states requiring reconciliation.
- For workflows across multiple tables or external systems, use **state machines, idempotency, bounded retries, outboxes, sagas/compensation, and reconciliation**.
- Pick **partition keys and query shapes** right first; avoid hot partitions, oversized batches, CAS-bypassing writers, and imaginary rollback guarantees.
- Evaluate **semantics, recoverability, and p95/p99** together, not just round-trip counts or nominal throughput.

### References

- [Apache Cassandra – CQL data manipulation: batch and conditional statements](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra – CQL consistency levels](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/consistency.html)
- [Apache Cassandra – Architecture overview](https://cassandra.apache.org/doc/stable/cassandra/architecture/overview.html)
- [Apache Cassandra – Data modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/intro.html)
- [Apache Cassandra Java Driver – Batches](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/batch/)
- [Apache Cassandra Java Driver – Prepared statements](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/prepared/)
- [Apache Cassandra Java Driver – Consistency](https://apache.github.io/cassandra-java-driver/4.18.0/core/consistency/)
- [Spring Data Cassandra – CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data Cassandra – Repository query methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
- [Spring Data Cassandra – CqlTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html)
