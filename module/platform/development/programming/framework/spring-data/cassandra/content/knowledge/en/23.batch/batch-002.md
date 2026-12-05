# Logged Batch, Unlogged Batch, and Counter Batch in Spring Data Cassandra

In **Apache Cassandra**, a `BATCH` statement groups multiple CQL mutations (`INSERT`, `UPDATE`, `DELETE`) into a single request. The name "batch" easily leads developers familiar with SQL or JDBC to assume this is a way to **speed up bulk inserts**, **execute all operations sequentially**, or **perform an ACID transaction**. All three assumptions can be wrong.

Cassandra has three options to distinguish: **logged batch**, **unlogged batch**, and **counter batch**. They differ in the **batchlog**, completion guarantees upon failure, type of data updated, idempotency, and overhead when mutations span multiple partitions. With **Spring Data Cassandra**, developers also need to understand how to use `CassandraTemplate`/`CassandraOperations.batchOps(...)`, the Java Driver `BatchStatement`, repositories, and raw CQL in the context of entity modeling, partition keys, consistency, paging, and performance.

This lesson belongs to the **Batch** chapter of the `SPRING_DATA_CASSANDRA` module. The goal is to choose the right batch type for each access pattern, accurately explain "atomicity" and "isolation" in Cassandra, recognize the "batch for throughput" anti-pattern, and write meaningful tests for timeouts or replica failures.

> **Rule of thumb:** **UNLOGGED** is usually suitable when you need to group a small number of mutations within the **same partition**; **LOGGED** is for a small number of **multi-partition** mutations that need completion guarantees via the batchlog; **COUNTER** is strictly for counter updates and is **unsafe to retry blindly**. If the goal is simply to write many independent rows quickly, consider **prepared statements + bounded asynchronous execution**, not BATCH by default.

## 1. What Is BATCH, and What Is It Not?

General syntax in CQL:

```sql
BEGIN [ UNLOGGED | COUNTER ] BATCH
    INSERT INTO ...;
    UPDATE ...;
    DELETE ...;
APPLY BATCH;
```

The `BEGIN BATCH` form without a modifier defaults to a **logged batch**. The body consists of mutations; it is not used to wrap `SELECT` queries to read data and then decide updates as in a multi-statement SQL transaction.

A batch can reduce some round trips between the application and the coordinator, but **packing multiple CQL statements into one message does not reduce the number of replicas, partitions, or I/O required**. When a batch touches multiple partitions or nodes, the coordinator still must distribute mutations to the respective replicas.

Things you must **not** assume from a batch:

- There is no general SQL transaction `COMMIT`/`ROLLBACK`.
- There is no default **snapshot isolation across multiple partitions**.
- It does not automatically execute the first `UPDATE` and then apply the second `UPDATE` strictly in textual order.
- It does not automatically check a business condition like "update only if status is still NEW"; that requires CQL with appropriate `IF`/LWT.
- It does not make a query missing a partition key efficient.
- It does not turn counter updates into idempotent operations.
- It does not guarantee writing thousands of partitions faster than sending many controlled independent mutations.

**Key definition:** "Batch acknowledged" and "all replicas have converged" are not the same thing. Consistency level and replication still govern request responses; the batchlog plays a separate role when a logged batch encounters an error.

## 2. Comparison Table of the Three Batch Types

| Feature | LOGGED | UNLOGGED | COUNTER |
|---|---|---|---|
| CQL | `BEGIN BATCH` or `BEGIN LOGGED BATCH` in supported versions | `BEGIN UNLOGGED BATCH` | `BEGIN COUNTER BATCH` |
| Purpose | Ensures the mutation group can be completed on failure via batchlog | Groups mutations without needing a distributed batchlog | Groups `counter` column increment/decrement operations |
| Distributed batchlog | Yes for multi-partition batches; single-partition may be optimized to skip logging | No | Dedicated counter mechanism; do not mix with regular data batches |
| Multi-partition atomicity | Guaranteed in the sense of **eventual completion**, not simultaneous visibility | No batchlog guarantee; can be partially applied | Do not apply regular data transaction expectations; must follow counter semantics |
| Cross-partition isolation | **No** | **No** | Do not infer snapshot transactions |
| When single-partition | Cassandra supports isolation for mutations within the partition | Can be used for small same-partition mutation groups | Use only when genuinely needed to group counters |
| Mutation types | Regular data INSERT/UPDATE/DELETE, per CQL constraints | Regular data INSERT/UPDATE/DELETE | Only valid counter updates |
| Retry after timeout | Must consider mutation and business idempotency | Must consider mutation and partial-apply possibility | **Double-counting risk**; do not retry blindly |
| Use to speed up multi-partition bulk writes? | **Not recommended** | **Not recommended** | **Not recommended** |

Details on mixing LWT, timestamps, statement types, and batch limits depend on Cassandra version. This table describes the core principles to apply before checking a specific API.

### Atomicity and Isolation Must Be Understood Differently

- **Atomicity of a logged multi-partition batch** primarily means the mechanism that **all mutations will eventually be completed** via the batchlog once partially applied, or none will be applied if the batch is rejected at an appropriate stage. This is **not instant rollback**.
- **Isolation** is whether another reader can observe an intermediate state. With multi-partition batches, a reader **can** observe a mutation in partition A before the mutation in partition B becomes visible.
- A **single-partition batch** has partition-scoped atomicity and isolation semantics per CQL, but **does not create a table-wide or cluster-wide transaction**.

Do not call a logged multi-partition batch an "ACID transaction like PostgreSQL" in technical documentation.

## 3. Start From the Partition Key, Not the Statement Count

Suppose an application writes account events by day:

```sql
CREATE TABLE account_events_by_day (
    account_id uuid,
    bucket_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    amount_minor bigint,
    PRIMARY KEY ((account_id, bucket_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
```

Here:

- `(account_id, bucket_day)` is the **composite partition key**.
- `occurred_at` and `event_id` are clustering columns.
- The same account on **different days** belongs to **two different partitions**.
- Two events with different `event_id` and `occurred_at` on the same account/day are **two rows in the same partition**.

Diagram:

```mermaid
flowchart TD
    A["account_events_by_day"] --> P1["Partition: account A + 2026-11-25"]
    A --> P2["Partition: account A + 2026-11-26"]
    A --> P3["Partition: account B + 2026-11-25"]
    P1 --> E1["Event E1 08:00"]
    P1 --> E2["Event E2 09:00"]
    P2 --> E3["Event E3 10:00"]
    P3 --> E4["Event E4 11:00"]
```

**Two INSERTs E1 and E2** can be grouped into a single-partition batch. **INSERTs E1 and E3** touch two different day partitions, even for the same account. **INSERTs E1 and E4** touch two different accounts. CQL does not decide "same partition" from the table name or the API caller; it relies on the **entire partition key**.

Read path specifying the partition:

```sql
SELECT occurred_at, event_id, event_type, amount_minor
FROM account_events_by_day
WHERE account_id = ?
  AND bucket_day = ?
LIMIT 20;
```

Choosing the right batch does not replace designing tables for efficient read paths.

## 4. UNLOGGED Batch: Grouping Same-Partition Mutations

To write two events for the same account on the same day:

```sql
BEGIN UNLOGGED BATCH
    INSERT INTO account_events_by_day (
        account_id, bucket_day, occurred_at, event_id,
        event_type, amount_minor
    ) VALUES (
        11111111-1111-1111-1111-111111111111,
        '2026-11-25',
        '2026-11-25T08:00:00Z',
        aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1,
        'DEBIT',
        120000
    );

    INSERT INTO account_events_by_day (
        account_id, bucket_day, occurred_at, event_id,
        event_type, amount_minor
    ) VALUES (
        11111111-1111-1111-1111-111111111111,
        '2026-11-25',
        '2026-11-25T09:00:00Z',
        aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2,
        'CREDIT',
        80000
    );
APPLY BATCH;
```

Both INSERTs share `(account_id, bucket_day)`. Cassandra processes mutations in that partition with the atomicity/isolation characteristics of a same-partition batch; it is **not** a way to get guaranteed transaction isolation across rows in multiple partitions.

### When Does This Approach Make Sense?

- Need to write a **small, bounded** group of rows in the same partition as one logical write step.
- Need to prevent readers from seeing a partial subset of mutations **within the same partition**.
- Mutation count and total payload are tightly bounded, not growing to tens of MBs.
- Have a safe retry model for idempotent value assignments with fixed IDs.

### When Should You Avoid It?

- Grouping 5,000 events across hundreds of accounts thinking "one request will be faster".
- A single-partition batch where rows are huge or the partition is extremely wide/hot.
- Batching merely to replace queue/bulk ingest logic that already needs concurrency and backpressure.
- Mixing regular tables with counter tables.

**Note:** A logged batch that touches only **one partition** may be optimized by Cassandra into an unlogged batch. Using `UNLOGGED` for a single partition expresses intent clearly, though if existing code uses `BEGIN BATCH`, do not assume it always pays distributed batchlog overhead like a multi-partition batch.

## 5. LOGGED Batch: Why Is the Batchlog Needed Across Multiple Partitions?

Suppose the system maintains two denormalized lookup tables:

```sql
CREATE TABLE transfers_by_id (
    transfer_id uuid PRIMARY KEY,
    account_id uuid,
    bucket_day date,
    amount_minor bigint,
    status text
);

CREATE TABLE transfers_by_account_day (
    account_id uuid,
    bucket_day date,
    occurred_at timestamp,
    transfer_id uuid,
    amount_minor bigint,
    status text,
    PRIMARY KEY ((account_id, bucket_day), occurred_at, transfer_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    transfer_id DESC
);
```

A transfer must appear in the lookup table by `transfer_id` and in the list table by account/day. These two mutations **are not in the same partition**, because they belong to two tables with different primary keys.

Logged batch example:

```sql
BEGIN BATCH
    INSERT INTO transfers_by_id (
        transfer_id, account_id, bucket_day, amount_minor, status
    ) VALUES (
        99999999-9999-9999-9999-999999999999,
        11111111-1111-1111-1111-111111111111,
        '2026-11-25',
        250000,
        'PENDING'
    );

    INSERT INTO transfers_by_account_day (
        account_id, bucket_day, occurred_at,
        transfer_id, amount_minor, status
    ) VALUES (
        11111111-1111-1111-1111-111111111111,
        '2026-11-25',
        '2026-11-25T10:00:00Z',
        99999999-9999-9999-9999-999999999999,
        250000,
        'PENDING'
    );
APPLY BATCH;
```

Cassandra uses a **distributed batchlog** to store information about the mutations to be completed. The batchlog enables recovery if the coordinator fails after starting execution. If some mutations were applied, the replay mechanism can continue sending the missing ones.

However, during execution or replay, another client can read the record in `transfers_by_id` **before** the corresponding record appears in `transfers_by_account_day`. **There is no multi-partition isolation.**

### Should Logged Batch Be Used for Money Transfers?

The example above only illustrates **maintaining two projections of a transfer record**, not an atomic money-transfer algorithm between two balances. Writing a debit to account A and a credit to account B in a logged batch **does not automatically** create an ACID transfer workflow, balance validation, double-spend prevention, rollback, or transaction ordering.

If the system truly needs a financial invariant across multiple accounts, you need an appropriate transactional/ledger design or orchestration mechanism; do not rely on a logged batch as proof of business safety.

## 6. What Is the Batchlog, and How Is It Not the Commit Log?

In Cassandra, the **commit log** is the per-node mutation recovery mechanism on storage nodes. The **batchlog** is a separate component dedicated to completing **logged batches** when a mutation group is sent to multiple partitions/replicas.

A simplified flow:

```mermaid
sequenceDiagram
    participant App as Java Service
    participant Coord as Coordinator
    participant BL as Batchlog replicas
    participant A as Replica of partition A
    participant B as Replica of partition B
    App->>Coord: BEGIN BATCH (LOGGED)
    Coord->>BL: Persist batchlog entry
    BL-->>Coord: Batchlog persisted
    Coord->>A: Apply mutation A
    Coord->>B: Apply mutation B
    A-->>Coord: Acknowledgment
    B-->>Coord: Acknowledgment
    Coord-->>App: Response according to CL
    Note over Coord,BL: Batchlog can replay unfinished mutations
```

This is a **conceptual diagram**, not the exact message count across all Cassandra versions. The server may optimize single-partition batches and behaviors depending on topology/CL. What matters is that **the batchlog adds I/O and network overhead** for multi-partition logged batches, so it should be used for the **recovery guarantees of a small write group**, not as a throughput booster.

The batchlog is not Kafka, not a business event log, and not a queryable audit history store. Do not rely on "having a batchlog" to replace reconciliation and monitoring of denormalized tables.

## 7. Atomicity Does Not Mean Rollback or Simultaneous Visibility

A failure state:

```text
Client sends LOGGED batch containing A and B.

T0  Batchlog is stored.
T1  Mutation A reaches the appropriate replicas.
T2  Replica B / network fails.
T3  Client times out or receives an error.
T4  Processing/replay mechanism attempts to complete the missing mutation.

Between T1...T4, a reader may see A without seeing B yet.
```

Things you must understand:

1. **A logged multi-partition batch has no instant rollback** when one mutation fails.
2. The batchlog aims for **eventual completion** of a mutation group accepted at the appropriate stage.
3. Do not read across both tables expecting a consistent transactional snapshot.
4. **A timeout does not guarantee that no mutation was applied.**
5. A read consistency level like `LOCAL_QUORUM` does not turn multiple partitions into an isolated transaction.

This is why critical services often need **PENDING/COMPLETED statuses**, stable request IDs, reconciliation mechanisms, idempotent retries, and handling of temporary discrepancies. A logged batch supports part of the data completion goal, not the full business contract.

### Single-Partition Isolation Is a Different Scope

If two mutations share a partition, Cassandra can guarantee isolation of updates within that partition. However, operations outside that partition, or touching a second table with a different partition, do not gain "cross-table transaction isolation" merely by being in the same CQL BATCH.

## 8. Multi-Partition UNLOGGED Batch: An Anti-Pattern to Recognize

An example that seems to save network round trips:

```sql
BEGIN UNLOGGED BATCH
    INSERT INTO transfers_by_id (
        transfer_id, account_id, bucket_day, amount_minor, status
    ) VALUES (
        88888888-8888-8888-8888-888888888888,
        11111111-1111-1111-1111-111111111111,
        '2026-11-25', 120000, 'NEW'
    );

    INSERT INTO transfers_by_id (
        transfer_id, account_id, bucket_day, amount_minor, status
    ) VALUES (
        77777777-7777-7777-7777-777777777777,
        22222222-2222-2222-2222-222222222222,
        '2026-11-25', 80000, 'NEW'
    );
APPLY BATCH;
```

Two different `transfer_id` values create **two partitions** in `transfers_by_id`. If the coordinator or a replica fails, **there is no distributed batchlog** guaranteeing that all mutations in the batch complete. One transfer may exist while the other was never successfully written.

Cassandra can warn when an **unlogged batch spans multiple partitions** based on configured thresholds. Even if no warning appears, that **does not prove** a multi-partition UNLOGGED batch is a good write strategy.

**Usually better to replace with:** two independent prepared statements (or multiple statements with bounded async concurrency) if they have no group completion requirement. When mutations must be tightly coupled, consider a small logged batch combined with business state/reconciliation.

## 9. COUNTER Batch for Counter Columns

A counter in Cassandra is not a regular integer type. It is updated via **increment/decrement operations**:

```sql
CREATE TABLE page_views_by_day (
    page_id uuid,
    bucket_day date,
    views counter,
    errors counter,
    PRIMARY KEY (page_id, bucket_day)
);
```

Counter batch example:

```sql
BEGIN COUNTER BATCH
    UPDATE page_views_by_day
    SET views = views + 1
    WHERE page_id = 11111111-1111-1111-1111-111111111111
      AND bucket_day = '2026-11-25';

    UPDATE page_views_by_day
    SET errors = errors + 1
    WHERE page_id = 11111111-1111-1111-1111-111111111111
      AND bucket_day = '2026-11-25';
APPLY BATCH;
```

Both updates are **counter updates**. In this table `(page_id, bucket_day)` is the partition key; this example is same-partition, yet counter semantics still differ from writing `int` or `bigint` cells.

### Why Is a COUNTER Batch Dangerous on Retry?

An `UPDATE ... SET views = views + 1` statement is **not idempotent**:

- Executed once: `views` increases by 1.
- Executed twice: `views` can increase by 2.
- If the client times out after the mutation was already applied and retries the whole batch, both `views` and `errors` can increment **again**.

**A counter batch does not provide exactly-once counting.** If a business event must be counted exactly once, you need domain-layer deduplication, durable event IDs, or a different data/computation model. Do not simply enable an aggressive retry policy and hope Cassandra recognizes an already-counted event.

### Do Not Mix Counter and Non-Counter Mutations

Invalid batch-type mixing example:

```sql
-- DO NOT USE: mixing a counter update and a regular INSERT.
BEGIN COUNTER BATCH
    UPDATE page_views_by_day
    SET views = views + 1
    WHERE page_id = 11111111-1111-1111-1111-111111111111
      AND bucket_day = '2026-11-25';

    INSERT INTO transfers_by_id (
        transfer_id, account_id, bucket_day, amount_minor, status
    ) VALUES (
        88888888-8888-8888-8888-888888888888,
        11111111-1111-1111-1111-111111111111,
        '2026-11-25', 100, 'NEW'
    );
APPLY BATCH;
```

A counter batch **only contains Cassandra-accepted counter operations**. Do not use `COUNTER` as an alias for a logged or unlogged batch. Counters also have specific restrictions around TTL, write timestamps, and conditional updates; check the server version before proposing unusual CQL.

## 10. Logged, Unlogged, and Counter: Which Type Should You Choose?

A decision table based on requirements:

| Requirement | Usually Suitable Choice | Conditions |
|---|---|---|
| Write two regular rows in the **same partition** needing isolation | Same-partition **UNLOGGED** | Small, bounded, exact partition key |
| Write two projection tables in different partitions needing group eventual completion | **LOGGED** | Few mutations, acceptable lack of cross-partition isolation |
| Increment/decrement `counter` | **COUNTER** | Accept retry risk and counter rules |
| Bulk import millions of rows across thousands of partitions | **Do not use one giant batch** | Prepared statements + bounded concurrency / pipeline |
| Independent writes with no atomic group requirement | **Separate statements** | Easy to measure throughput, retry per mutation |
| Need compare-and-set on order status | **LWT/conditional CQL**, not a regular batch | Evaluate contention/latency |
| Need multi-account financial transaction with rollback/isolation | **Appropriate transactional/ledger design** | Logged batch does not meet this requirement |
| Need consistent snapshot read across multiple partitions | **Not solved by BATCH** | Use a different access/sync model |

Do not pick a batch type using a rule like "the more rows, the more you should use LOGGED". Base the decision on **partition scope**, **failure recovery requirements**, **data type**, and **acceptable business risk**.

## 11. CQL Limitations of BATCH

BATCH has its own DML structure, not a container for arbitrary SQL:

- Only valid `INSERT`, `UPDATE`, `DELETE` types are allowed (no wrapping `SELECT` to read and then decide writes).
- Do not use a batch as a sequence of operations whose textual order determines the outcome when the same cell is written multiple times.
- Do not arbitrarily interpolate table/column names from HTTP input to build CQL; identifiers must come from query constants/allowlists.
- Do not mix counter and non-counter mutations.
- Not all combinations of `IF`, `USING TIMESTAMP`, `TTL`, and batch types are supported by default. Conditional batches have specific constraints and are not a general way to transact across partitions.
- Batch payload and statement count are subject to driver, native protocol, and server configuration limits.

### Watch Out for Conditional Operations (LWT)

`INSERT ... IF NOT EXISTS` or `UPDATE ... IF ...` uses **lightweight transactions**. Cassandra supports certain forms of conditional batches with restricted conditions, but **does not allow turning any multi-partition LOGGED batch into a general conditional LWT transaction**. Check CQL for your version and keep conditional logic scoped to the appropriate partition/row.

Do not name a method `transferAtomically` just because it runs `BEGIN BATCH`. API names should reflect actual capabilities: e.g., `persistTransferProjections` paired with a reconciliation workflow if projections must converge.

## 12. Timestamps of Mutations Inside a BATCH

Cassandra attaches a **write timestamp** to data to resolve cell conflicts. In CQL, if per-mutation timestamps are not specified, operations in a batch can use the **same write timestamp** generated or passed at the batch level.

Example:

```sql
BEGIN UNLOGGED BATCH USING TIMESTAMP 1760000000000100
    UPDATE account_events_by_day
    SET event_type = 'PROCESSED'
    WHERE account_id = 11111111-1111-1111-1111-111111111111
      AND bucket_day = '2026-11-25'
      AND occurred_at = '2026-11-25T08:00:00Z'
      AND event_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1;

    UPDATE account_events_by_day
    SET amount_minor = 120000
    WHERE account_id = 11111111-1111-1111-1111-111111111111
      AND bucket_day = '2026-11-25'
      AND occurred_at = '2026-11-25T09:00:00Z'
      AND event_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2;
APPLY BATCH;
```

`USING TIMESTAMP` takes **microseconds since Unix epoch**, which differs from the CQL `timestamp` column `occurred_at`. This snippet only illustrates configuring timestamps for updates on two rows in the same partition; in production you need a synchronized timestamp source and rules to prevent writing future timestamps.

**Do not put multiple UPDATEs to the same cell with the same timestamp in one batch expecting the later statement to win.** When timestamps match, Cassandra uses cell conflict resolution rules, not CQL line order.

Depending on version and statement type, combining a **batch-level timestamp** with **per-statement timestamps** has specific restrictions; do not apply both arbitrarily. Counter updates do not use timestamps/TTL like regular cells.

## 13. Consistency Level and Replication Factor When Running BATCH

Suppose a keyspace has RF=3 in a single datacenter. `LOCAL_QUORUM` requires the appropriate threshold within the DC; `LOCAL_ONE` usually yields lower latency but weaker replica acknowledgment. When a batch contains multiple partitions:

- Each partition has a replica set determined by that key's token.
- The coordinator and batchlog perform distinct coordination work.
- Consistency level still affects acknowledgment conditions and timeout likelihood.
- `LOCAL_QUORUM` **does not add isolation between partitions**.
- The batchlog **does not replace** RF, repair, or backup/retention policies.
- A timed-out request may have partially applied mutations or be undergoing replay.

If the keyspace spans two datacenters, `QUORUM` and `LOCAL_QUORUM` differ in the replica scope that must acknowledge. A logged batch's latency can still be affected by cross-region topology even with local consistency, since the system still performs the required replication work.

**Do not pack hundreds of partitions into one coordinator expecting token-aware routing to hit all "nearest" replicas.** A batch touching many partitions has no single routing key representative of all mutations.

## 14. Batch Does Not Automatically Increase Bulk Ingestion Throughput

A common counter-example: to import 200,000 events across 5,000 accounts, a developer splits them into 200 batches of 1,000 INSERTs each. This can cause:

1. Large mutation sets for the coordinator to parse and distribute.
2. Distributed batchlog writes if LOGGED, adding I/O and network load.
3. Fan-out to many replicas/token ranges.
4. Tail latency and timeouts when some nodes are busy.
5. Warnings/failures due to batch size exceeding thresholds.
6. Unpredictable retries: a batch of many mutations does not share a single application state at failure time.
7. Hot partitions if grouped under an oversized key or many mutations in one bucket.

A better solution is usually to **prepare one or a few CQL templates, bind each row, and send many independent statements asynchronously with bounded concurrency**. For instance, the target is not "peak throughput under any condition", but steady throughput that avoids unbounded queue, timeout, and compaction buildup.

### Batch Sizing: Two Different Limits

| Concept | What to Control |
|---|---|
| **Statement count** in batch | Stay within driver/protocol limits; Java Driver 4.x has a specific count limit |
| **Payload size** after serialization | Depends on row/cell byte size, not just statement count |
| **Distinct partition count** | Fan-out, coordinator performance, replica distribution |
| **Execution time** | Timeouts and tail latency |
| **Concurrency level** | Concurrent batches/statements; must not be unbounded |
| **Tombstone/compaction state** | Subsequent write and read overhead |

Cassandra has warning/failure configurations for batch size, such as `batch_size_warn_threshold`, `batch_size_fail_threshold`, and warnings for multi-partition unlogged batches depending on version. **Do not treat server thresholds as optimization targets**: batches smaller than the threshold can still cause poor latency.

In every benchmark, measure **p95/p99 latency, throughput, timeouts, pending requests, queue depth, coordinator load, replica write latency, and compaction backlog**, not just CQL statements sent per second.

## 15. Spring Data Cassandra: CassandraBatchOperations

Spring Data Cassandra provides an API to group mapped entity operations via `CassandraOperations.batchOps(...)` and `CassandraBatchOperations`. It supports adding entity inserts/updates/deletes, attaching options, and finally calling `execute()`.

Example service writing two entities in the same partition:

```java
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import org.springframework.data.cassandra.core.CassandraOperations;
import org.springframework.data.cassandra.core.CassandraBatchOperations;
import org.springframework.stereotype.Service;

@Service
public class EventBatchService {

    private final CassandraOperations operations;

    public EventBatchService(CassandraOperations operations) {
        this.operations = operations;
    }

    public void savePair(DeviceEvent first, DeviceEvent second) {
        // Must validate the full partition key, not just accountId.
        if (!first.getAccountId().equals(second.getAccountId())
                || !first.getBucketDay().equals(second.getBucketDay())) {
            throw new IllegalArgumentException(
                "Both rows must belong to the same partition"
            );
        }

        CassandraBatchOperations batch =
            operations.batchOps(DefaultBatchType.UNLOGGED);

        batch.insert(first, second);
        batch.execute();
    }
}
```

Assume `DeviceEvent` is a complete `@Table("account_events_by_day")` entity with `getAccountId()` and `getBucketDay()` mapped to the partition key; both IDs are non-null. These validation methods and entity class are application-defined, not built-in Spring Data classes. When using a composite primary key class, validation should compare all partition key components inside the ID rather than relying on illustrative getters if the project does not have them.

**Do not reuse a `CassandraBatchOperations` instance after `execute()`.** The API documentation states each instance executes only once. Create a new batch for each new request.

### LOGGED with Two Entities from Two Tables

In the `transfers_by_id` and `transfers_by_account_day` projection use case, you can choose:

```java
CassandraBatchOperations batch =
    operations.batchOps(DefaultBatchType.LOGGED);

batch.insert(transferById);
batch.insert(transferByAccountDay);
batch.execute();
```

Both entities need appropriate separate `@Table` mappings. The problem still **has no isolation between the two partitions**; Spring's mapping API does not alter server semantics.

### Batch-Level QueryOptions

In Spring Data Cassandra versions supporting `withQueryOptions`, you can configure CL:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.core.cql.QueryOptions;

QueryOptions options = QueryOptions.builder()
    .consistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();

operations.batchOps(DefaultBatchType.LOGGED)
    .withQueryOptions(options)
    .insert(transferById, transferByAccountDay)
    .execute();
```

`withQueryOptions` is present in specific versions (modern Javadoc notes support from Spring Data 4.4), so check your resolved dependencies. `QueryOptions` adjusts batch execution options; it **does not turn it into an LWT**.

### withTimestamp Is Not withTtl

`CassandraBatchOperations.withTimestamp(long)` sets the **write timestamp**, which is microsecond mutation metadata, **not TTL**. Do not pass TTL seconds into this API. If individual entities need distinct TTLs or special write options, use appropriate `WriteOptions`/CQL and test on your exact version.

## 16. Spring Data Repository Does Not Mean Every Save Shares a Batch

A service calling:

```java
repositoryA.save(transferA);
repositoryB.save(transferB);
```

is making **two separate calls**. Spring Data repositories do not automatically bundle them into a Cassandra logged batch just because both lines sit in one Java method, nor do they create an RDBMS transaction merely from `@Transactional` as developers familiar with JPA might expect.

Similarly, `saveAll(entities)` or bulk repository APIs must be checked against your Spring Data version's implementation: **do not assume** it uses your desired batch type/atomicity without inspecting the implementation and integration tests. When you need batch writes with specific semantics, use **`CassandraOperations.batchOps(DefaultBatchType...)` or Java Driver BatchStatement** to state the batch type explicitly.

### Avoid Relying on Wrong Partition Entity Mapping

If an entity has composite key `((account_id, bucket_day), occurred_at, event_id)`, a method comparing only `accountId` between two entities is insufficient to confirm they share a partition. `bucketDay` must also match. This is a common mistake that turns a supposedly single-partition batch into a multi-partition one, causing warnings/fan-out and altered failure semantics.

## 17. Java Driver 4.x: BatchStatement, DefaultBatchType

At the Java Driver layer, a `BatchStatement` can be built from prepared/bound statements. Example **UNLOGGED** batch of two rows in the same partition:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class EventDriverBatchDao {
    private final CqlSession session;
    private final PreparedStatement insert;

    public EventDriverBatchDao(CqlSession session) {
        this.session = session;
        this.insert = session.prepare(
            "INSERT INTO account_events_by_day " +
            "(account_id, bucket_day, occurred_at, event_id, " +
            " event_type, amount_minor) VALUES (?, ?, ?, ?, ?, ?)"
        );
    }

    public void writeTwoEvents(
            UUID accountId, LocalDate day,
            Instant timeA, UUID eventA,
            Instant timeB, UUID eventB) {

        BatchStatement batch =
            BatchStatement.builder(DefaultBatchType.UNLOGGED)
                .addStatement(insert.bind(
                    accountId, day, timeA, eventA, "DEBIT", 120000L
                ))
                .addStatement(insert.bind(
                    accountId, day, timeB, eventB, "CREDIT", 80000L
                ))
                .build()
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

        session.execute(batch);
    }
}
```

The `accountId` and `day` values are shared across **both** rows; that is the condition placing them in the same partition. For a counter batch, replace `DefaultBatchType.UNLOGGED` with `COUNTER` and use **only counter statements**; do not merely swap the enum in the code above because two regular-column INSERTs would violate the batch type.

Driver 4.x built-in statements are **immutable**: setters on `BatchStatement` return a new instance. The code keeps the return value of `setConsistencyLevel(...)`; never call the setter and discard the returned instance.

**PreparedStatement** can be reused, while **BoundStatement** carries data for each mutation. Never recreate the session or re-prepare per HTTP request in Spring Boot; inject the lifecycle-managed `CqlSession`.

## 18. Java Driver COUNTER Batch: Illustrative Code and Pitfalls to Avoid

A counter update pattern using prepared statements:

```java
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

PreparedStatement incrementViews = session.prepare(
    "UPDATE page_views_by_day SET views = views + 1 " +
    "WHERE page_id = ? AND bucket_day = ?"
);

PreparedStatement incrementErrors = session.prepare(
    "UPDATE page_views_by_day SET errors = errors + 1 " +
    "WHERE page_id = ? AND bucket_day = ?"
);

BatchStatement counterBatch =
    BatchStatement.builder(DefaultBatchType.COUNTER)
        .addStatement(incrementViews.bind(pageId, day))
        .addStatement(incrementErrors.bind(pageId, day))
        .build();

session.execute(counterBatch);
```

This snippet goes **inside a method** that already has `session`, `pageId`, and `day`. Use the correct keyspace/table and ensure both statements are counter mutations. Do not force `setIdempotent(true)` on this batch type: a retry can increment the counts again after an ambiguous timeout.

For applications requiring exact-once event counting, treat this as an **example that does not satisfy that requirement** without an independent deduplication mechanism.

## 19. Bounded Async Writes: Alternative to Bulk Batching

When ingesting hundreds of thousands of independent rows, the common strategy is to prepare a statement once, bind each row, call `executeAsync`, and throttle the number of *in-flight* requests.

Conceptual pseudocode:

```java
// PSEUDOCODE - not standalone runnable Java.
PreparedStatement insert = session.prepare(INSERT_CQL);

Semaphore permits = new Semaphore(MAX_IN_FLIGHT);

for (Event event : source) {
    permits.acquire();

    session.executeAsync(insert.bind(
        event.accountId(),
        event.bucketDay(),
        event.occurredAt(),
        event.eventId(),
        event.type(),
        event.amountMinor()
    )).whenComplete((result, failure) -> {
        try {
            recordSuccessOrFailure(event, failure);
        } finally {
            permits.release();
        }
    });
}

// At the end of the pipeline, wait for in-flight requests to finish,
// with proper retry/backoff and shutdown policies.
```

The snippet above is **intentionally pseudocode**: production code must also handle `InterruptedException`, backpressure, non-blocking callbacks on I/O threads, lifecycle management, completion barriers, and retries. Do not copy an unbounded fire-and-forget loop into production.

Key takeaway: scale throughput via **bounded concurrency** and distributing write workload by partition/token, rather than dumping all mutations onto one coordinator in a giant batch. With multiple writers, retries must preserve stable primary keys and establish idempotency for each mutation.

## 20. Retries, Timeouts, and Idempotency

A logged batch can time out even though the batchlog was written successfully or some mutations were already applied. A multi-partition unlogged batch can complete only partially. A counter batch can increment even though the client receives a timeout.

| Batch Type | On Timeout, What Can the Client Know for Sure? | Safer Policy |
|---|---|---|
| LOGGED | Cannot infer from timeout alone that nothing was done | Keep IDs/mutations stable, reconcile eventual completion, retry when safe |
| Single-partition UNLOGGED | Cannot assume "no mutation reached the server" | Read/verify outcome, idempotent retry if appropriate |
| Multi-partition UNLOGGED | Risk of partial execution | Avoid this design for groups needing completion |
| COUNTER | Unknown whether the increment was already applied | Avoid uncontrolled automatic retries; use dedup/event model if needed |

A regular batch with `INSERT`s assigning fixed values to the same primary keys is generally **easier to make safely retryable** than counters or non-idempotent collection updates. Still, TTL, write timestamps, nulls/tombstones, LWT, and service-level side effects all affect safety.

**Do not regenerate each row's UUID after a timeout** if the original request might have succeeded: this can create duplicate data. Likewise, writing a batch containing a fresh timestamp on each retry can unintentionally create different cell versions.

If the driver exposes an `idempotent` option on statements/batches, that is a **declaration letting the driver decide retry/speculative execution behavior**, not something that makes an underlying mutation idempotent.

## 21. Testing the Three Batch Types: Separating Correctness From Failure Simulation

Labs should run in a **dedicated test keyspace**, without affecting production. On a single node with RF=1, you can verify basic syntax and outcomes, but **it is insufficient to prove batchlog replay or replica failures**. To validate distributed behavior, you need a multi-node test cluster with appropriate RF, logging/metrics, and controlled fault injection.

### 21.1. Creating Keyspace and Tables

```sql
CREATE KEYSPACE IF NOT EXISTS batch_lab
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
};

CREATE TABLE IF NOT EXISTS batch_lab.account_events_by_day (
    account_id uuid,
    bucket_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    amount_minor bigint,
    PRIMARY KEY ((account_id, bucket_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);

CREATE TABLE IF NOT EXISTS batch_lab.transfers_by_id (
    transfer_id uuid PRIMARY KEY,
    account_id uuid,
    bucket_day date,
    amount_minor bigint,
    status text
);

CREATE TABLE IF NOT EXISTS batch_lab.transfers_by_account_day (
    account_id uuid,
    bucket_day date,
    occurred_at timestamp,
    transfer_id uuid,
    amount_minor bigint,
    status text,
    PRIMARY KEY ((account_id, bucket_day), occurred_at, transfer_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, transfer_id DESC);

CREATE TABLE IF NOT EXISTS batch_lab.page_views_by_day (
    page_id uuid,
    bucket_day date,
    views counter,
    errors counter,
    PRIMARY KEY (page_id, bucket_day)
);
```

The DC name `dc1` is only valid if your test node actually belongs to that DC. At RF=1, levels like `QUORUM` cannot simulate multi-replica fault tolerance.

### 21.2. Same-Partition UNLOGGED

```sql
USE batch_lab;

BEGIN UNLOGGED BATCH
    INSERT INTO account_events_by_day (
        account_id, bucket_day, occurred_at, event_id, event_type, amount_minor
    ) VALUES (
        11111111-1111-1111-1111-111111111111, '2026-11-25',
        '2026-11-25T08:00:00Z', aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1,
        'DEBIT', 120000
    );

    INSERT INTO account_events_by_day (
        account_id, bucket_day, occurred_at, event_id, event_type, amount_minor
    ) VALUES (
        11111111-1111-1111-1111-111111111111, '2026-11-25',
        '2026-11-25T09:00:00Z', aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2,
        'CREDIT', 80000
    );
APPLY BATCH;

SELECT occurred_at, event_id, event_type, amount_minor
FROM account_events_by_day
WHERE account_id = 11111111-1111-1111-1111-111111111111
  AND bucket_day = '2026-11-25';
```

**Expected:** two events in the same partition, read in the declared clustering order. Passing on a single-node lab proves CQL works, **not isolation under all failure scenarios**.

### 21.3. Multi-Partition LOGGED

```sql
BEGIN BATCH
    INSERT INTO transfers_by_id (
        transfer_id, account_id, bucket_day, amount_minor, status
    ) VALUES (
        99999999-9999-9999-9999-999999999999,
        11111111-1111-1111-1111-111111111111,
        '2026-11-25', 250000, 'PENDING'
    );

    INSERT INTO transfers_by_account_day (
        account_id, bucket_day, occurred_at, transfer_id, amount_minor, status
    ) VALUES (
        11111111-1111-1111-1111-111111111111,
        '2026-11-25', '2026-11-25T10:00:00Z',
        99999999-9999-9999-9999-999999999999,
        250000, 'PENDING'
    );
APPLY BATCH;

SELECT * FROM transfers_by_id
WHERE transfer_id = 99999999-9999-9999-9999-999999999999;

SELECT * FROM transfers_by_account_day
WHERE account_id = 11111111-1111-1111-1111-111111111111
  AND bucket_day = '2026-11-25';
```

**Expected in steady state:** both tables contain a projection of the transfer. To test replay/partial visibility, use fault injection in a multi-node lab cluster, not just two SELECTs after everything has settled.

### 21.4. COUNTER Batch

```sql
BEGIN COUNTER BATCH
    UPDATE page_views_by_day
    SET views = views + 1
    WHERE page_id = 11111111-1111-1111-1111-111111111111
      AND bucket_day = '2026-11-25';

    UPDATE page_views_by_day
    SET errors = errors + 1
    WHERE page_id = 11111111-1111-1111-1111-111111111111
      AND bucket_day = '2026-11-25';
APPLY BATCH;

SELECT views, errors
FROM page_views_by_day
WHERE page_id = 11111111-1111-1111-1111-111111111111
  AND bucket_day = '2026-11-25';
```

**Expected on a fresh test table/partition:** `views=1` and `errors=1`. Rerunning the exact batch increments counters to 2/2 — illustrating **non-idempotency**, not a Cassandra execution bug.

Do not use DELETE/TRUNCATE in production to "reset counters" in exercises; counter tables have distinct mutation rules, so isolate labs and use fresh keys.

## 22. Integration Tests with Spring Data and Java Driver

A Java integration test skeleton (abbreviated for learning purposes):

```java
import static org.junit.jupiter.api.Assertions.*;

import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.cassandra.core.CassandraOperations;

@SpringBootTest
class EventBatchIntegrationTest {

    @Autowired CassandraOperations operations;

    @Test
    void savesTwoEventsInSamePartition() {
        DeviceEvent a = testEvent("DEBIT");
        DeviceEvent b = testEvent("CREDIT");

        assertEquals(a.getAccountId(), b.getAccountId());
        assertEquals(a.getBucketDay(), b.getBucketDay());

        operations.batchOps(DefaultBatchType.UNLOGGED)
            .insert(a, b)
            .execute();

        // Query by full composite partition key, assert 2 new events.
        // Each test uses a fresh partition UUID and isolated seed data.
    }
}
```

This is a **skeleton**, not a standalone Java file: `DeviceEvent`, `testEvent`, and Cassandra/test fixture configurations must be implemented; Spring Boot/JUnit, driver, and schema versions must align. Use fresh keys per test to avoid stale data, timestamps, or tombstones from previous runs.

### Which Cases Are Needed?

| Case | Verification Target |
|---|---|
| UNLOGGED two rows one partition | Both rows exist after successful execute; read using full partition key |
| LOGGED two projections | In steady state, both tables contain corresponding records |
| COUNTER single update | Value increases by the exact delta |
| COUNTER rerun same batch | Can increment again; explicitly document non-idempotency |
| Multi-partition UNLOGGED writes | Must not assume all-or-nothing behavior on failure |
| Batch mixing counter and regular | Cassandra rejects per batch type rules |
| Batch containing SELECT | CQL rejects inside a DML batch |
| Oversized batch | Triggers warnings/errors/latency per server thresholds; never test on production |
| Timeout error | Do not assume zero mutations applied; test retry safety |
| LWT IF across multiple partitions | Do not treat as a SQL transaction; verify CQL constraints |
| Same batch timestamp | Do not rely on statement order to determine winner |
| Batch with varying CL | Chooses replica acknowledgment threshold, does not create cross-partition isolation |

**Fault injection:** perform only on a dedicated test cluster. Killing nodes or blocking networks improperly can cause data loss or disrupt live traffic; control RF, DC, repair state, and recovery procedures. A clean integration test alone does not prove system safety if the coordinator dies right in the middle of a batch.

## 23. Metrics, Warnings, and Signs of Batch Abuse

Monitor:

- Server logs for **batch size warnings/failures**.
- Count of **multi-partition unlogged batches** and configured warnings.
- Batchlog pending/replay counts or related metrics in your Cassandra version.
- Coordinator CPU, network, and request latency p50/p95/p99.
- Replica write latency, timeouts, failures, and unavailable errors.
- Serialized batch size and partition count per batch by query identifier.
- Compaction backlog, tombstones, and disk utilization.
- Driver-side in-flight concurrency, queue depth, retry rate, and backpressure.

Example operational log per query type:

```text
operation=PERSIST_TRANSFER_PROJECTIONS
batch_type=LOGGED
table_count=2
partition_count=2
mutation_count=2
consistency=LOCAL_QUORUM
duration_ms=21
```

The numbers above are **illustrative only**, not real benchmarks. Never log full bind values or customer information.

A batch below the warning threshold **is not automatically optimal**: still evaluate node load, partition spread, and tail latency. If the batchlog becomes a hotspot, do not just raise timeouts to mask misuse of logged batches.

## 24. Self-Check Scenarios

**Question 1.** Two entities share `account_id` but have different `bucket_day`. Are they two rows in the same partition?

**Answer:** No. With primary key `((account_id, bucket_day), occurred_at, event_id)`, **both account and day** must match to form a single partition.

**Question 2.** A logged batch containing two INSERTs into two tables succeeded, yet a reader immediately afterward sees data in only one table. Does this contradict Cassandra semantics?

**Answer:** Not necessarily. Multi-partition logged batches **have no cross-partition isolation**; read timing, replica lag, and CL can affect what is observed.

**Question 3.** Should you group 10,000 INSERTs across 1,000 partitions into one logged batch to increase throughput?

**Answer:** No. This is an anti-pattern that typically spikes batchlog and coordinator overhead. Prepared statements with bounded concurrency/backpressure are a better starting point.

**Question 4.** A `COUNTER BATCH` timed out. Can you safely retry without checking because counter batches are atomic?

**Answer:** No. Counter increments are not idempotent; an increment may have applied before the timeout, and retrying causes overcounting. A dedup/event-counting model is needed if exact-once is the goal.

**Question 5.** Does `LOCAL_QUORUM` turn a multi-partition logged batch into an isolated transaction?

**Answer:** No. CL sets replica acknowledgment thresholds; it does not prevent observing intermediate states across partitions.

**Question 6.** Why might two UPDATEs on the same cell inside one batch not follow their CQL appearance order?

**Answer:** Because Cassandra uses write timestamps and tie-break rules to resolve conflicts. BATCH is not a sequential program running updates one after another.

**Question 7.** Does `CassandraRepository.saveAll(...)` guarantee running a logged batch?

**Answer:** Do not assume from the API name. To know the batch type, check the implementation/version, or explicitly use `CassandraOperations.batchOps(DefaultBatchType...)`.

## 25. Pre-Production Checklist for Using BATCH

1. **Purpose:** Do you need same-partition isolation, multi-partition eventual completion, or just higher throughput?
2. **Data type:** Regular mutations or counters? Never mix arbitrarily.
3. **Partition key:** Have you verified *all components* of the composite partition key for every row?
4. **Partition count:** Single partition or multiple? Are multiple tables with different partitions involved?
5. **Batch type:** Are LOGGED, UNLOGGED, or COUNTER explicitly chosen per semantics?
6. **Batch scope:** Are mutation count and total serialized bytes small, with API caps?
7. **Atomicity/isolation:** Are you confusing a logged multi-partition batch with a SQL transaction?
8. **Failure handling:** Do you have intermediate states, reconciliation, and a clear retry contract?
9. **Idempotency:** Are mutations safe to repeat? Do counters/collection appends need special handling?
10. **Timeouts:** Distinguish a response timeout from knowing for certain nothing was applied.
11. **Timestamps:** Do not rely on statement order; are clock skew and retry timestamps managed?
12. **Consistency/RF:** Is CL appropriate for the local DC without assuming cross-partition isolation?
13. **LWT:** Do you need an `IF` condition, optimistic locking, or a different transaction mechanism?
14. **Spring API:** Does your version properly support `batchOps(BatchType)`, `withQueryOptions`, and `withTimestamp`?
15. **Driver API:** Are prepared statements and `BatchStatement` typed properly without discarding immutable setter return values?
16. **Bulk ingest:** If throughput is needed, have you benchmarked prepared async writes with bounded concurrency?
17. **Monitoring:** Do you track batch size warnings, batchlog metrics, queue depth, p95/p99, and retry rates?
18. **Schema:** Are primary keys/clustering columns designed around access patterns rather than hidden behind batches?
19. **Tests:** Do you have tests for all three batch types, negative tests, and coordinator fault labs on a test cluster?
20. **Safety boundary:** Never run batch fault-injection or destructive DDL in production.

**Conclusion:** `LOGGED`, `UNLOGGED`, and `COUNTER` solve **different problems**. A logged batch uses the batchlog to help complete a mutation group spanning multiple partitions, **without providing cross-partition isolation**; an unlogged batch is useful for small same-partition write groups and does not guarantee multi-partition group completion on failure; a counter batch handles increments/decrements and carries **non-idempotent** risks on retry. With Spring Data Cassandra, choose the batch type explicitly via `CassandraOperations.batchOps(...)` or Java Driver `BatchStatement`, paired with proper partition design, appropriate consistency, batch limits, deliberate retries, and real measurements. **Batch is not a default way to accelerate large writes and does not replace business transactions.**

## References

- [Apache Cassandra — CQL DML / BATCH](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html): syntax, logged/unlogged/counter, partition isolation, and timestamps.
- [Apache Cassandra — CQL Single File](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/cql_singlefile.html): batch constraints and examples in CQL.
- [Spring Data Cassandra — Persisting Entities, Batch](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): `CassandraTemplate` and `CassandraBatchOperations`.
- [Spring Data Cassandra — CassandraOperations API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/CassandraOperations.html): `batchOps()`, `batchOps(BatchType)`.
- [Spring Data Cassandra — CassandraBatchOperations API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/CassandraBatchOperations.html): `insert`, `update`, `delete`, `withTimestamp`, `withQueryOptions`, `execute`.
- [Apache Cassandra Java Driver — Batch Statements](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/batch/): `BatchStatement`, builder, and immutable statements.
- [Apache Cassandra Java Driver — DefaultBatchType](https://apache.github.io/cassandra-java-driver/4.18.1/api/com/datastax/oss/driver/api/core/cql/DefaultBatchType.html): LOGGED, UNLOGGED, COUNTER types.