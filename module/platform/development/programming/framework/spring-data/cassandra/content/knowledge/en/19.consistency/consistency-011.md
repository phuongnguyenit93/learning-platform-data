# Limits of Inferring Ordering Solely from Quorum Math

## Learning objectives

When working with **Spring Data Cassandra**, we often encounter the formula:

\[
R + W > N
\]

Here `N` is the **replication factor** (the number of data copies within the scope under consideration), `R` is the number of replicas required to respond for a read, and `W` is the number of replicas required to acknowledge a write. If `N = 3`, choosing `R = 2` and `W = 2` means every subset of two replicas out of the same three replicas intersects.

That is a useful mathematical observation. However, **intersecting replica sets do not by themselves prove an application has a sequential operation history satisfying every business requirement**. To speak of sequential ordering or linearizability, we must also examine **concurrent writes, timestamps, data scope, read-modify-write, datacenters, retries, and conditional mechanisms**.

This lesson belongs to the **Consistency** chapter of the `SPRING_DATA_CASSANDRA` module. Its goal is to help you use repositories, `CassandraTemplate`, `CqlTemplate`, or `CqlSession` without mistakenly assuming that picking `QUORUM` or `LOCAL_QUORUM` can replace a data-access synchronization protocol.

After this lesson, you will be able to:

- Compute quorum for a given replication factor and prove the overlap condition.
- Distinguish **quorum intersection**, **sequential consistency**, **linearizability**, and **serializability**.
- Explain the role of **timestamp-based last-write-wins**, even when a later write request received quorum acknowledgment.
- Recognize **read-modify-write** race conditions that quorum does not solve.
- Analyze differences between `QUORUM` and `LOCAL_QUORUM` when an application runs across multiple datacenters.
- Properly use **lightweight transactions (LWT)** and `IF` conditions when compare-and-set on a partition is required.
- Design retries, reads/writes through Spring Data, and concurrency tests based on an **explicit consistency contract**, rather than relying on a consistency level name.

## 1. Concepts often conflated

Before discussing quorum, distinguish several consistency properties.

| Concept | Core meaning | What must not be inferred |
| --- | --- | --- |
| **Quorum intersection** | The read-answering and write-acknowledging replica sets share at least one replica. | Does not mean operations are ordered into a single logical history. |
| **Sequential consistency** | Outcomes match some sequential order of operations preserving each client's program order. | Does not necessarily preserve real-time order across different clients. |
| **Linearizability** | Each operation appears to take effect atomically at a point between invocation and response; real-time order is respected. | Does not automatically create an atomic transaction across multiple objects/partitions. |
| **Serializability** | Transaction outcomes match some serial execution order of transactions. | Does not mean every individual database operation is linearizable in real time. |
| **Last-write-wins (LWW)** | On value conflicts, Cassandra compares timestamps and data conflict-resolution rules. | A larger timestamp is not necessarily the request sent later by wall-clock time. |

The phrase "ordering" (or sequentiality) in team discussions is sometimes used loosely for several of the properties above. When designing systems, **name the exact property that must hold**: a consistent history in client order, linearizability on a single key, or a transaction spanning multiple rows.

### Real-time ordering example

Suppose operation A completes and returns success **before** a client starts operation B:

```text
Real time ─────────────────────────────────────────────────>

Client A:   [ write(status = "PAID") ]-- returns success

Client B:                                      [ write(status = "SHIPPED") ]
                                              ^ starts after A finished
```

If the API promises **linearizability** for the `status` register, B is the later write in real time and history must respect that. Merely having a replica in the intersection of quorums does not by itself enforce that ordering rule.

## 2. Quorum in Cassandra: a set calculation

Suppose each partition has `N = 3` replicas:

```text
Replicas of partition P:
  { A, B, C }

Write quorum W = 2:
  { A, B } acknowledge the write

Read quorum R = 2:
  { B, C } respond to the read

Intersection:
  { A, B } ∩ { B, C } = { B }
```

Since `W + R = 4 > 3`, **any two-replica subsets** drawn from the three-replica set share at least one common element.

More generally, for sets `Wset` and `Rset` drawn from the same `N` replicas:

\[
|Wset \cap Rset| \geq R + W - N
\]

Therefore, if `R + W > N`, the right-hand side is greater than 0 and the intersection is non-empty.

### Why is intersection useful?

If a new value was written and acknowledged by a quorum, a subsequent quorum read within the **same replica scope** has the opportunity to observe at least one copy that received that write. Cassandra can compare responses to pick the data version per system semantics.

In single-key scenarios without complex contention, with properly managed timestamps, and when participating replicas satisfy the required assumptions, quorum reads/writes can provide strong and useful visibility. That is why `QUORUM` and `LOCAL_QUORUM` are used in many workloads.

However, **proving set intersection is a condition on replica placement**, not a proof of **application operation ordering**.

### Calculation table for several consistency levels

With `RF = 3` in a single datacenter:

| Write CL | W threshold | Read CL | R threshold | R + W > 3? |
| --- | ---: | --- | ---: | --- |
| `ONE` | 1 | `ONE` | 1 | No, 2 ≤ 3. |
| `ONE` | 1 | `QUORUM` | 2 | No, 3 ≤ 3. |
| `QUORUM` | 2 | `QUORUM` | 2 | Yes, 4 > 3. |
| `ALL` | 3 | `ONE` | 1 | Yes, 4 > 3. |
| `ALL` | 3 | `QUORUM` | 2 | Yes, 5 > 3. |

The `R + W > N` condition is a **threshold counting rule on a fixed replica set**. You cannot ignore topology, special consistency levels, transitioning replicas, and local/global differences and plug values blindly into the formula.

## 3. From intersection to sequential history: the missing reasoning step

Imagine a **register** keyed by `item_id` with one status field:

```sql
CREATE TABLE item_status_by_id (
    item_id uuid PRIMARY KEY,
    status text
);
```

Suppose `RF = 3`, and all writes/reads use `QUORUM`. A read after a completed write gets responses from a quorum intersecting the write quorum. Yet to conclude "this is a linearizable register," you must still prove:

1. **Which write counts as newer?** Does the system use real-time ordering across completed operations?
2. **What when two clients write concurrently?** Is there a coordination/consensus mechanism deciding that order?
3. **How are timestamps assigned?** Can they differ across clients or coordinators?
4. **How do reads handle competing versions?** Which version wins when multiple timestamps exist?
5. **What do success/timeout mean?** A request without a response may still have affected some replicas.
6. **What is the scope of the guarantee?** One cell, one row, one partition, or multiple partitions?
7. **Do reads and writes use the same datacenter/replica scope?**

None of those questions are answered by the inequality `R + W > N` alone.

### Highlight

**Quorum intersection can help find a written version, yet by itself does not define which version must be "newest" under the business contract.**

Quorum operates inside a concrete system with specific value-selection rules, timestamps, and error handling. Never treat quorum as a complete consensus algorithm.

## 4. Crucial counterexample: timestamps and last-write-wins

In Cassandra, regular writes use timestamps to resolve conflicts across values. Columns with a larger timestamp typically beat columns with a smaller timestamp, under Cassandra's LWW/tombstone and conflict-resolution rules.

Timestamps do not necessarily match request completion order on a user's clock. An application can supply an explicit CQL timestamp, or timestamps may be generated on a client/coordinator with clock skew.

### 4.1. A history with two *non-concurrent* writes

Initially `status = 'NEW'`.

```text
Real time ─────────────────────────────────────────────────>

A: UPDATE status='PAID',    timestamp=2_000_000
   [========== QUORUM succeeded ==========]

B:                                         UPDATE status='SHIPPED',
                                           timestamp=1_000_000
                                           [=== QUORUM succeeded ===]

C:                                                              QUORUM READ
                                                                 -> 'PAID'
```

In this example B starts **after A already completed**, yet B carries a **smaller** timestamp than A. Cassandra can accept B at quorum while LWW rules still select A's value on read.

Illustrative CQL statements supplying timestamps:

```sql
-- An existing UUID in the table, used as an experiment example.
UPDATE item_status_by_id
USING TIMESTAMP 2000000
SET status = 'PAID'
WHERE item_id = 11111111-1111-4111-8111-111111111111;

-- Sent after the operation above returned success,
-- but intentionally using a smaller timestamp:
UPDATE item_status_by_id
USING TIMESTAMP 1000000
SET status = 'SHIPPED'
WHERE item_id = 11111111-1111-4111-8111-111111111111;

SELECT status
FROM item_status_by_id
WHERE item_id = 11111111-1111-4111-8111-111111111111;
```

The two `UPDATE` statements only illustrate timestamp conflict. To reproduce the quorum scenario, **consistency level must be set in the calling tool/driver**—you cannot read CQL text alone and conclude an operation used `QUORUM`.

### 4.2. Why does this example break linearizability reasoning?

Since A completed before B began, a linearizable history of writes to **an overwrite register** must place A before B. Read C after B completed must return B if no other writes occurred.

Yet in the history above, C reads A because A's timestamp is larger. Hence linearizability cannot be inferred simply because **all three requests used quorum**.

The flaw is not in the overlap formula: **the quorums still intersected**. The flaw is substituting **timestamp order** for **real-time operation order** without proving they always agree.

### 4.3. How can timestamp skew happen in production?

- Clients or coordinators have skewed system clocks.
- An application explicitly sets timestamps to replay or backfill data.
- An older record is replayed with an unusually large timestamp.
- Services implement inconsistent timestamp assignment rules.
- Retries or delayed requests carry pre-generated timestamps.

The Java Driver can supply timestamp generators to mitigate issues within a client process, yet **a monotonic generator in one process does not prove timestamps increase globally across all clients and datacenters**.

**Lesson:** when business order must be respected, you cannot rely solely on LWW clocks/timestamps plus quorum. Design explicit conditions or an appropriate protocol.

## 5. Two concurrent writes: quorum does not decide "who wins by business rules"

Two services update the same state concurrently:

```text
Service A                       Service B
   |                                |
   |--- UPDATE status='APPROVED' -->|
   |                                |--- UPDATE status='REJECTED'
   |                                |
   +--- QUORUM ACK                  +--- QUORUM ACK
                   \                /
                    \              /
                     Read final state
                        per LWW
```

If A and B happen concurrently, a linearizable contract may allow either consistent order between the two operations, yet **quorum intersection provides no business rule choosing which order**. Cassandra resolves conflicts via timestamps and data rules without asking "which approval workflow is allowed to write later."

More concerning, states often carry **business constraints**: after `APPROVED`, it must not silently flip to `REJECTED` without an undo step. An ordinary `UPDATE` write does not check a state machine.

Quorum only states that enough replicas acknowledged per the consistency level; **it does not state that the new state is a valid transition**.

### Multiple columns and state changes

Suppose a table has `status`, `approved_by`, and `approved_at`. Even when CQL writes multiple columns in one operation under Cassandra's corresponding atomicity guarantees, **do not infer that changes from two distinct business operations were ordered into a global transaction history**.

If a workflow needs to compare state before transitioning, model the condition explicitly.

## 6. Read-modify-write: lost update bugs even when reads/writes are QUORUM

A common bug that does not even require clock skew.

Suppose a SKU has **1 unit of inventory left** and two orders try reserving stock simultaneously:

```sql
CREATE TABLE stock_by_sku (
    sku text PRIMARY KEY,
    remaining int,
    version bigint
);
```

Initial data:

```text
sku = 'SKU-001'
remaining = 1
version = 7
```

Two services execute concurrently:

```text
Time            Service A                       Service B
--------------------------------------------------------------------
T1              QUORUM READ -> remaining=1
T2                                              QUORUM READ -> remaining=1
T3              Check >0, decide to hold 1
T4                                              Check >0, decide to hold 1
T5              QUORUM UPDATE remaining=0
T6                                              QUORUM UPDATE remaining=0
T7              Report hold succeeded           Report hold succeeded
```

Both services can receive full quorum acknowledgments, and the final stored state is `remaining = 0`, yet **both orders were told they successfully reserved the single remaining unit**.

This is a **check-then-act race**, also known as a *read-modify-write* bug or a form of business-process *lost update*.

### Why can't R + W > N save you?

Both A's and B's reads are valid and can both observe `1`, because at that moment neither update had been committed. Quorum intersection **does not lock the row between the read and the write**; it does not force B to re-check the data immediately before confirming the reservation.

Raising `ONE` to `QUORUM` changes the replica response threshold; **it does not merge two separate statements into one atomic compare-and-set**.

### Note on counters

Cassandra's `counter` offers increment/decrement semantics distinct from regular integer writes, yet counters should not be treated as a complete solution for non-negative inventory constraints or single-reservation holds. Counter retries, business constraints, and cross-system failures still need dedicated design.

## 7. LWT: when you must compare state before writing

For single-row/partition constraints, Cassandra provides **lightweight transactions (LWT)** via conditional statements such as `INSERT ... IF NOT EXISTS`, `UPDATE ... IF ...`, or `DELETE ... IF EXISTS` within CQL's supported scope.

Conditional operations use **Paxos/consensus** per Cassandra semantics to decide whether the operation is applied.

### 7.1. Compare-and-set by version

For `stock_by_sku`, you can use:

```sql
UPDATE stock_by_sku
SET remaining = 0,
    version = 8
WHERE sku = 'SKU-001'
IF version = 7;
```

Two clients both attempt transition `7 → 8`:

```text
Initially: remaining=1, version=7

Service A: IF version=7 -> applied successfully
           remaining=0, version=8

Service B: IF version=7 -> not applied
           because current version is no longer 7
```

Checking `IF version = 7` together with writing the new values is one **conditional operation**. Under LWT semantics and supported scope, only one competing operation can win the initial condition.

Upon receiving condition failure, Service B must **re-read state and make a business decision**: report out-of-stock, retry under bounded rules, or pick another SKU. Never treat `[applied]=false` as success simply because the CQL request suffered no network error.

### 7.2. IF NOT EXISTS for unique record creation

```sql
INSERT INTO stock_by_sku (sku, remaining, version)
VALUES ('SKU-001', 1, 1)
IF NOT EXISTS;
```

If two concurrent processes try creating the same key, the conditional statement prevents both from believing they created a brand-new row. However, **the key must match the uniqueness scope**: if SKU is unique only per tenant, the primary key must include tenant as well.

### 7.3. IF EXISTS for existence-conditioned deletes

```sql
DELETE FROM stock_by_sku
WHERE sku = 'SKU-001'
IF EXISTS;
```

With this statement, the conditional result distinguishes "delete applied" from "not applied because row was absent," based on observed state. It does not guarantee data bytes are purged from every SSTable right after deletion.

## 8. SERIAL, LOCAL_SERIAL, and regular consistency

With LWT, distinguish the **serial consistency level** of the conditional/consensus phase from the **regular consistency level** of the data operation.

| Type | Examples | Function |
| --- | --- | --- |
| **Regular CL** | `ONE`, `LOCAL_QUORUM`, `QUORUM` | Replica acknowledgment threshold for reads/writes per CQL rules. |
| **Serial CL** | `SERIAL`, `LOCAL_SERIAL` | Coordination scope/condition for the LWT protocol. |

**`QUORUM` is not another name for `SERIAL`.** A normal `UPDATE ...` sent with `QUORUM` is still not a CAS operation.

### How do SERIAL and LOCAL_SERIAL differ?

- `SERIAL` applies cluster-wide serial consistency scope suited to global LWT per Cassandra semantics.
- `LOCAL_SERIAL` confines serial consistency coordination to the **local datacenter** in supported situations, carrying different trade-offs than global scope.

In multi-datacenter deployments, if two regions contend on the same key, **do not assume `LOCAL_SERIAL` in two DCs yields the same global coordination guarantee as `SERIAL`**. Define one serial consistency strategy matching topology and business contracts rather than mixing levels arbitrarily when a single serialization point is needed.

### Do not overuse LWT

LWT has higher coordination cost than regular writes and can impact latency/throughput, especially when many requests contend on the same partition. Use it when **atomic conditions are genuinely needed**.

Do not convert every log or timestamp update into an LWT just to "be more consistent." First ask:

1. Does the business rule require detecting contention?
2. Does that rule apply within a single partition/key?
3. Do all writers use the same protocol?
4. Are latency and contention costs acceptable?
5. If LWT succeeds on this table while writing another table fails, how will that be handled?

## 9. Java Driver: putting regular CL and serial CL in the right places

Spring Data Cassandra relies on the Java Driver for CQL communication. When an explicit conditional operation is needed, use the Spring-managed `CqlSession` to control the statement and consistency levels directly.

Java Driver 4.x example:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public final class StockCasGateway {

    private final CqlSession session;
    private final PreparedStatement updateIfVersion;

    public StockCasGateway(CqlSession session) {
        this.session = session; // Spring manages session/lifecycle.
        this.updateIfVersion = session.prepare("""
            UPDATE stock_by_sku
            SET remaining = ?, version = ?
            WHERE sku = ?
            IF version = ?
            """);
    }

    public boolean tryUpdate(
            String sku,
            int newRemaining,
            long observedVersion) {

        long newVersion = Math.addExact(observedVersion, 1);

        BoundStatement statement = updateIfVersion.bind(
                newRemaining,
                newVersion,
                sku,
                observedVersion
        )
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

        ResultSet result = session.execute(statement);
        return result.wasApplied();
    }
}
```

In this example:

- The prepared CQL includes `IF version = ?`, making it an **LWT**, not a regular update.
- `setConsistencyLevel(...)` sets regular CL.
- `setSerialConsistencyLevel(...)` sets serial CL for the conditional operation.
- `result.wasApplied()` indicates whether the condition was applied.
- Prepare `PreparedStatement` once for the gateway; each call creates a `BoundStatement` with its own arguments.
- `CqlSession` is injected and **never closed after each request**.

This example sets `LOCAL_QUORUM + LOCAL_SERIAL` for a workload with a coordination strategy **within an appropriate datacenter scope**. It is **not a blanket recommendation for every multi-DC application**. For cluster-wide coordination, evaluate `SERIAL`, matching regular CL, topology, and your Cassandra version.

### Protects only part of the business process

`tryUpdate(...)` returning `true` does not say:

- An order in another table was successfully written.
- Payment completed.
- A reservation was confirmed in an external service.
- No other writer deliberately overwrote `remaining` using an **unconditional** statement.

If stock reservation spans multiple tables or systems, design state models, idempotency keys, reconciliation, or compensation workflows accordingly.

## 10. Spring Data Repository and CassandraTemplate: CL does not alter semantics

Typical repository:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface StockRepository
        extends CassandraRepository<Stock, String> {
}
```

with entity:

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("stock_by_sku")
public class Stock {
    @PrimaryKey
    private String sku;

    @Column("remaining")
    private Integer remaining;

    @Column("version")
    private Long version;

    // Constructor, getters/setters per project conventions.
}
```

Calling:

```java
Stock stock = repository.findById("SKU-001").orElseThrow();
stock.setRemaining(stock.getRemaining() - 1);
repository.save(stock);
```

is a **read-then-write** pattern. Without an accompanying conditional mechanism, picking regular CL `QUORUM` still does not turn those three lines into an atomic CAS; two services can read the exact same version and make the exact same decision.

This snippet illustrates logic and assumes getters/setters and repository injection exist. Never copy it into a production order flow without concurrency protection.

### Can you use Spring Data optimistic locking?

Some Spring Data Cassandra generations support version/optimistic-locking models and conditional write mechanisms depending on API/version. However, never assume that **every** `version` field or every `repository.save()` automatically becomes Paxos/LWT merely because a property is named `version`.

When intending to use that feature:

1. Verify support and annotations/APIs for your exact Spring Data Cassandra version.
2. Verify the actual CQL includes `IF` conditions or the proper CAS path.
3. Verify how version-mismatch errors are surfaced.
4. Ensure all significant writers obey the same policy.
5. Write an integration test with two concurrent operations on the same key.

If the Spring Data layer API cannot express the required constraint cleanly, **prepared CQL via `CqlSession` or appropriate `CqlTemplate`** is clearer than guessing semantics.

## 11. LOCAL_QUORUM across multiple datacenters: intersection can vanish

Suppose a keyspace uses `NetworkTopologyStrategy` with two datacenters:

```text
Datacenter DC-A:  A1, A2, A3   (RF=3)
Datacenter DC-B:  B1, B2, B3   (RF=3)
```

A `LOCAL_QUORUM` write in DC-A only requires **2 of 3 replicas in DC-A** to acknowledge per its rules.

A `LOCAL_QUORUM` read in DC-B only requires **2 of 3 replicas in DC-B** to respond.

```text
Write quorum in DC-A: { A1, A2 }

Read quorum in DC-B:  { B1, B2 }

Intersection:
  { A1, A2 } ∩ { B1, B2 } = ∅
```

**Here there is zero replica overlap between the two local quorum sets.** Replication to DC-B may still be in flight when the DC-A request already returned success; an early read in DC-B can observe stale data under certain operational conditions.

### Mistake in the math

Never compute:

```text
DC-A: RF=3, W_LOCAL_QUORUM=2
DC-B: RF=3, R_LOCAL_QUORUM=2

2 + 2 > 3  => infer intersection
```

because those two `2`s **do not pick replicas from the same three-replica set**. To apply the intersection inequality, identify the underlying set and quorum scope accurately.

### What about within the same datacenter?

When both read and write use `LOCAL_QUORUM` in the **same DC** with RF=3, two-element local quorum sets in that DC do intersect. This is one reason `LOCAL_QUORUM` helps reduce cross-DC latency.

Still, **local quorum intersection does not prove linearizability** for operations with competing timestamps or unconditional read-modify-write.

### Key points when reading cross-region

| Requirement | What must be clarified |
| --- | --- |
| User writes in DC-A, reads immediately in DC-A | Evaluate regular CL within the same scope, timestamps, and competing data. |
| Writes in DC-A, reads immediately in DC-B | Do not use per-DC local quorum math to prove global intersection. |
| Requires conditional operations across multiple DCs | Define serial consistency and cluster-wide client routing strategy. |
| Needs low latency per region | Acknowledge and explicitly design acceptable cross-region replication lag if suitable. |
| Shifts region during DC outage | Inspect post-failover semantics, stale-read risk, and incomplete writes. |

Consistency level **does not replace** documenting a clear cross-region read-after-write contract.

## 12. Write/read timeout errors: responses are not a complete sequential log

A request can time out because the client did not receive enough responses within the allowed window. That **does not prove Cassandra never processed the request**.

Example:

```text
Client         Coordinator             Replicas
  |                |                      |
  |--- UPDATE ---->|                      |
  |                |--- send to A, B, C -->|
  |                |<--- A received -------|
  |                |<--- B responds slowly-|
  |<-- TIMEOUT ----|                      |
  |                                       |
  |   Final state uncertain from timeout alone
```

After a timeout, different states may exist depending on operation type, consistency level, which replicas received it, and other concurrent requests.

### Risk of blind retries

If a client retries `UPDATE status='PAID'` with no competing operations and compatible semantics, retrying may be relatively straightforward. However, if:

- A `status='REFUNDED'` write just happened afterward.
- The client retries with a newer, higher timestamp.
- The task also emits events, sends emails, charges money, or increments counters.

then a retry can overwrite a valid newer state or trigger duplicate side effects.

Quorum does not provide **exactly-once execution**. When designing retries, account for **idempotency**, business state, operation ordering, and uncertain timeout outcomes.

### LWT timeouts also require careful handling

A timed-out LWT cannot be assumed to have failed its condition; the decision may already have been applied or be finalizing. For critical workflows:

1. Record the business-level operation ID/intent if needed.
2. Read/verify state with appropriate semantics before retrying.
3. Retry only conditionally, with the same key and same policy.
4. Never turn a timeout exception into confirmation of "no order placed."

## 13. Read repair, anti-entropy, and tombstones do not replace consensus

Cassandra has mechanisms to help replicas gradually converge and resolve differences, such as **read repair** depending on version capabilities, **anti-entropy repair**, hinted handoff, and compaction.

These mechanisms are operationally vital, yet **their purpose differs from linearizing all application requests**.

### Read repair

When the read path detects replicas holding different data, Cassandra can use reconciliation/repair mechanisms per version and configuration. That improves replica convergence, yet does not turn a sequence like:

```text
read remaining
if remaining > 0:
    write remaining - 1
```

into an atomic CAS operation.

### Repair and deleted data

Tombstones mark deleted values/rows so replicas do not resurrect old data under proper conditions. Repair/compaction processes and `gc_grace_seconds` affect deletion safety.

**Do not lower `gc_grace_seconds` or skip repair just to boost performance** without understanding topology and operational workflows. Those changes can compromise correctness of deleted data.

### Hinted handoff

Hinted handoff can replay some missed writes to temporarily absent replicas within Cassandra's mechanism limits. It is not a "global transaction log" proving every operation was serialized or instantly applied across every DC.

### Section conclusion

**Replica convergence** and **operation serialization** are two distinct goals. A system can converge toward a value by timestamp while still failing the requirement "two clients must never both reserve the last remaining unit."

## 14. Correctness across multiple partitions and multiple tables

Cassandra encourages **query-driven table design**. One business entity may have multiple views:

```sql
CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    order_status text
);

CREATE TABLE orders_by_customer (
    customer_id uuid,
    placed_at timestamp,
    order_id uuid,
    order_status text,
    PRIMARY KEY ((customer_id), placed_at, order_id)
);
```

An order is written to both tables to serve:

- Reading details by `order_id`.
- Listing orders by `customer_id` and `placed_at`.

Suppose the service writes to both tables at `QUORUM`:

```text
1) INSERT orders_by_id            -> QUORUM succeeded
2) INSERT orders_by_customer      -> TIMEOUT or error
```

Each operation may have honored its own quorum threshold, yet **the two tables can be out of sync with each other**.

### Why is R + W > N not enough?

The inequality applies to **one replica set of one partition**; it does not state that two operations on two partitions/tables will:

- Commit together.
- Roll back together.
- Be observed by all readers as an atomic transaction.
- Maintain a cross-table invariant.

CQL `BATCH` offers atomicity/write guarantees per Cassandra's mechanics, yet **must not be equated with RDBMS ACID transactions offering isolation and rollback across arbitrary partitions**. Multi-partition batches also incur coordinator overhead and are not a write-speedup trick.

### Architectural directions

Depending on business needs:

1. Identify the **source-of-truth table** for primary state.
2. Use operation IDs/idempotency keys so retries never create duplicate side effects.
3. Track which data views must be updated.
4. Design retries/reconciliation when a secondary table write is missed.
5. For critical workflows, use transitional states or an appropriate orchestration architecture.

Never promise "all order lists and details are always simultaneously consistent" just because two repositories are configured with `LOCAL_QUORUM`.

## 15. What makes a testable consistency contract?

Instead of stating:

> "The system uses QUORUM so data is always sequentially ordered."

describe the **business invariant** and the scope that must be protected.

Examples:

| Problem | Testable contract | Mechanisms to consider |
| --- | --- | --- |
| Reading config after writing in one DC | After a successful write, reads in the same DC under the chosen policy see valid data when no competing writes exist. | `LOCAL_QUORUM` read/write, timestamp alignment, and testing. |
| Never oversell inventory | Two competing requests on the same SKU never both confirm reserving the final unit. | CAS/LWT or another inventory coordination mechanism. |
| Never create two rows with the same business ID | Two duplicate-key create requests never both report creating a new row. | `IF NOT EXISTS` on a properly designed key. |
| Conditional state workflow | `NEW → PAID` only when current state is `NEW`. | `UPDATE ... IF status='NEW'`, inspect applied. |
| Display order immediately after writing both tables | Details and lists do not diverge beyond committed bounds. | Orchestration/reconciliation, partial-failure handling. |
| Immediate cross-DC read after write | State from DC-A must become visible in DC-B within a specific SLA. | Define cross-DC policy; do not infer from two disjoint local quorums. |

### Questions to ask before picking consistency

- Does "success" mean how many replicas acknowledged, or that a business decision was agreed upon?
- Must consistency hold **for one key**, one partition, multiple partitions, or multiple services?
- Are there **multiple concurrent writers**?
- Which order must be preserved: single-client order or real-time order across multiple clients?
- How much cross-datacenter sync lag is acceptable?
- On timeout, how will the client check state or retry under policy?
- Must side effects (orders, payments, notifications) never execute twice?

These questions define the contract, from which you then choose regular CL, serial CL, key modeling, and workflows.

## 16. Consistency level and performance: measurable trade-offs

Choosing stronger replica acknowledgment generally impacts **latency and availability**:

- `ONE` may respond earlier in certain situations, yet does not guarantee overlap with another small read quorum.
- `LOCAL_QUORUM` requires a majority of replicas in the local DC to respond, balancing regional visibility and cost.
- `QUORUM` is computed over the relevant replica scope; across multiple DCs, replica/scope selection can differ from local requirements.
- `ALL` requires all replicas in scope to respond, heavily affecting availability if a node fails.
- `SERIAL`/`LOCAL_SERIAL` for LWT adds consensus phases and contention costs.

No single CL table guarantees **minimum latency, maximum availability, and cluster-wide linearizable transactions all at once**.

### Empirical metrics to collect

| Metric | Measurement goal |
| --- | --- |
| p50/p95/p99 read and write latency | CL impact under real load. |
| Timeout and unavailable errors | Availability when nodes/DCs lag or disconnect. |
| LWT `applied=false` rate | Business contention level. |
| LWT latency | CAS cost when many clients update one key. |
| Retries and uncertain outcomes | Frequency of post-timeout reconciliation. |
| Read repair / repair backlog | Replica convergence and maintenance health. |
| Hot partitions / tombstones | Slow-query causes unrelated to CL level. |
| Cross-DC observation lag | Actual data lag users see across regions. |

**Do not fix a hot partition by switching all queries to QUORUM**, and do not solve lost updates by raising page size.

## 17. Paging and multi-read consistency

Suppose a repository returns:

```java
Slice<Event> first = repository.findDailyEvents(
        tenantId, deviceId, eventDay,
        CassandraPageRequest.first(20));
```

This snippet is a contextual example assuming the classes/repository are defined and the Spring Data Cassandra version supports that API.

The client fetches the second slice a few seconds later:

```java
Slice<Event> next = repository.findDailyEvents(
        tenantId, deviceId, eventDay,
        first.nextPageable());
```

Even when each read uses `QUORUM` or `LOCAL_QUORUM`:

- A row may be newly inserted or deleted between the two calls.
- A TTL may expire.
- Paging state is a query continuation token, **not a transactional snapshot across multiple HTTP requests**.
- Data from another partition/day is not automatically merged into the same cursor.

If the application needs a "point-in-time data snapshot" report, design a dedicated snapshot/cutoff mechanism as required rather than inferring it from **quorum + paging**.

Similarly, consistency of independent reads does not create a **multi-table read transaction** at a single observation instant.

## 18. A tool-selection workflow

```mermaid
flowchart TD
    A["Business need"] --> B{"Multiple competing writers<br/>on the same state?"}
    B -- "No / risk accepted" --> C["Design schema and regular CL<br/>per read/write SLA"]
    B -- "Yes" --> D{"Need atomic condition<br/>on a single partition?"}
    D -- "Yes" --> E["LWT / CAS with IF<br/>and proper serial consistency"]
    D -- "Multiple partitions / systems" --> F["Business orchestration,<br/>idempotency, and reconciliation"]
    E --> G["Test concurrency + timeouts"]
    F --> G
    C --> G
    G --> H["Measure latency, errors, availability,<br/>and cross-DC behavior"]
```

This diagram does not replace system-specific expert review, yet helps separate three problem classes:

1. **Choosing replica response thresholds** → regular consistency level.
2. **Deciding whether a conditional change applies** → LWT/CAS with serial consistency.
3. **Preserving invariants across operations/tables/systems** → workflow design, idempotency, reconciliation, or another suitable transaction mechanism.

## 19. Common mistakes and diagnostic guidance

| Symptom | Common wrong conclusion | Actual cause / check direction |
| --- | --- | --- |
| QUORUM write succeeded yet later read sees old value | "Quorum is broken." | Check timestamps/LWW, concurrent writes, topology, read CL, and DC scope. |
| Two orders both reserved the last stock unit | "Raising to ALL fixes it." | Read-modify-write race; requires CAS or coordination. |
| `LOCAL_QUORUM` in DC-B hasn't seen write from DC-A | "`2 + 2 > 3` so it must be visible." | The two quorums belong to **two different replica sets**; intersection can be empty. |
| LWT was not applied | "Cassandra threw a write error." | Check `[applied]`/`wasApplied()`: condition conflict is a valid outcome. |
| LWT timed out | "Definitely was not applied." | Client-side outcome may be uncertain; re-verify/query state. |
| Wrote table A then table B failed | "Both are QUORUM so it auto-rolled back." | Two operations on two tables do not form an RDBMS transaction. |
| Reads across pages show shifting results | "QUORUM must create a snapshot." | Paging state is not a snapshot transaction; data can mutate. |
| Retry overwrote newer state | "Each QUORUM call succeeded so it's safe." | Inspect timestamps, real-time order, idempotency, and business logic. |
| Only one node returns different data | "Raising CL is enough, skip repair." | Check replica divergence, read repair/repair, and tombstones. |
| LWT latency spikes suddenly | "Just add a new session." | Check partition contention, quorum/serial CL, topology, and load. |

### Recommended debugging sequence

1. **State the invariant clearly:** what counts as a valid business outcome?
2. **Record request history:** start/end times, client, keys, payload, status, timeouts.
3. **Verify schema and partition keys:** do all operations target one partition or multiple?
4. **Verify CL of every request:** which regular CL? Is there LWT and serial CL, or only regular writes?
5. **Verify timestamps and competing writers:** any anomalous timestamps or out-of-band clients?
6. **Verify topology/DC:** `QUORUM` or `LOCAL_QUORUM`, and which replica scope?
7. **Inspect CAS results:** `wasApplied()`, current version, and the service's conflict branch.
8. **Inspect retries/timeouts:** were requests retried or did side effects already happen?
9. **Measure availability/performance:** p95 latency, replica health, repair, tombstones, and contention.

If your goal is to prove linearizability, **do not use a handful of sequential read-write integration tests as sole evidence**; you need concurrent histories and a proper verification model.

## 20. Purposeful test suite

### 20.1. Timestamp skew experiment

Prepare a status record with two `UPDATE ... USING TIMESTAMP ...` operations on the same key. Let the first request finish before sending the second, yet assign a smaller timestamp to the second request.

Expectation:

- Both operations can be acknowledged at the configured regular CL.
- The final value can be decided by the larger timestamp.
- The test shows **quorum ACKs do not mean real-time write order wins**.

Run only in a test environment; never inject anomalous timestamps into production data.

### 20.2. Lost-update experiment

Create `stock_by_sku` with `remaining=1, version=7`. Run two concurrent threads:

1. Both read `remaining=1` at `QUORUM`.
2. Both decide to write `remaining=0`.
3. Both send an ordinary `UPDATE` at `QUORUM`.
4. Observe that both services may record "reserved stock."

This is a **business logic** test, so verify how many services confirmed the reservation, not only the final `remaining` value.

### 20.3. Same data experiment with CAS

Replace the regular write statement with:

```sql
UPDATE stock_by_sku
SET remaining = 0, version = 8
WHERE sku = 'SKU-001'
IF version = 7;
```

Ensure both clients use matching serial consistency, the same key/cluster scope, and no unconditional writer interferes.

Expectation:

- When two clients contend on the same initial version, both cannot receive **condition applied** for that same transition.
- The unapplied client must execute its conflict branch.
- Tests must also cover timeouts/retries, not only clean success responses.

### 20.4. Two-datacenter experiment

On a suitable test system:

1. Determine the replication factor in each DC.
2. Write using `LOCAL_QUORUM` in DC-A.
3. Read immediately in DC-B using `LOCAL_QUORUM`.
4. Observe behavior under normal sync and under latency/link failure.

The goal is to prove **two local quorums do not automatically intersect**, not to build a benchmark claiming every cross-DC read is always slow.

### 20.5. Multi-table experiment

Simulate writing to `orders_by_id` succeeding while `orders_by_customer` fails. Verify retry/reconciliation mechanisms can restore the list view without emitting order-created events twice or setting wrong state.

## 21. Applied exercises

**Question 1 — Quorum intersection.** A partition has three replicas. Write CL needs two replicas, read CL needs two replicas. What is the minimum overlap?

**Hint:** `2 + 2 - 3 = 1`. At least one replica is shared if both sets are drawn from **the same three-replica set**.

**Question 2 — Formula and linearizability.** Two writes on the same key have timestamps 2,000,000 and 1,000,000 respectively; the second write starts after the first finishes. Both are acknowledged at QUORUM. Can you conclude the final read definitely sees the second write?

**Hint:** No. LWW can prefer the first write's larger timestamp. Quorum intersection does not prove real-time ordering.

**Question 3 — Read-modify-write.** Two services both read inventory count 1 at QUORUM, then both update it to 0 at QUORUM. Is only one order guaranteed to confirm?

**Hint:** No. Two separate read/write steps lack an atomic condition. You need CAS/LWT or proper business coordination.

**Question 4 — Multi-region LOCAL_QUORUM.** Write in DC-A with `LOCAL_QUORUM` and read in DC-B with `LOCAL_QUORUM`. Why can't you directly compute `2 + 2 > 3`?

**Hint:** The two quorum sets belong to two different DCs; the replica sets share no elements in this example structure.

**Question 5 — IF and outcomes.** An `UPDATE ... IF version = 7` returns `wasApplied() == false`. Should you return HTTP "order placed successfully"?

**Hint:** No. The condition was not applied; handle the conflict and current state per business rules.

**Question 6 — Serial CL.** Is setting `setConsistencyLevel(LOCAL_QUORUM)` on a normal UPDATE equivalent to setting `setSerialConsistencyLevel(LOCAL_SERIAL)` for conditional operations?

**Hint:** No. Regular CL defines replica response thresholds; serial CL relates to the LWT protocol. Without `IF`, no CAS happens from that call.

**Question 7 — Timeouts.** After an LWT timeout, can the client conclude "nothing happened"?

**Hint:** No. Handle uncertain outcomes, re-check data/operation IDs, and retry conditionally.

**Question 8 — Two tables.** Writes to `orders_by_id` and `orders_by_customer` both target QUORUM. If the second fails, does the first table automatically roll back?

**Hint:** No. You need workflows/reconciliation; quorum applies per replica scope of each individual operation.

**Question 9 — Read repair.** Does read repair automatically solve the bug where two orders both reserve the last unit?

**Hint:** No. Repair helps replicas converge, whereas checking stock and conditionally decrementing is an operation-coordination problem.

**Question 10 — Paging.** Both slices are read with QUORUM. Can they be treated as one immutable snapshot?

**Hint:** No. Data can be written/deleted between the two reads; paging state does not create a transactional snapshot.

## Summary

With replication factor `N`, the **`R + W > N`** condition proves that **read quorum and write quorum intersect** when both are chosen from the same relevant replica set. This condition explains why CLs such as `QUORUM` and `LOCAL_QUORUM` can improve visibility of acknowledged data, yet **does not by itself prove sequential consistency, linearizability, or serializability** for the entire application.

To evaluate ordering, you must also consider **timestamps and last-write-wins**, concurrent writes, real-time order, read-modify-write, timeouts/retries, datacenter scope, and multiple tables. When you need **atomic compare-and-set on a key/partition**, use LWT with `IF` and appropriate serial consistency; when invariants span multiple partitions or systems, design dedicated business workflows, idempotency, and reconciliation.

In Spring Data Cassandra, repositories, `CassandraTemplate`, and `CqlSession` are just different access layers. **Choosing a consistency level picks part of a replica contract, not a switch for "all operations are sequentially ordered."** Start from business invariants, choose the matching mechanism, and test concurrent histories, cross-region data, and performance on a realistic distributed model.
