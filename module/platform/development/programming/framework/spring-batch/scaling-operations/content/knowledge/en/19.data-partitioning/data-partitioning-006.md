# Physical Partition-Based Partitioning

## 1. What Is a Physical Partition and Why Leverage It?

A data platform may already distribute records across **physical partitions** at the storage layer: monthly PostgreSQL table partitions, database shards across multiple machines, or partitioned directories/datasets in a data lake. When building a Spring Batch job, we can leverage these existing boundaries to distribute work rather than scanning the entire source with a single sequential reader.

For example, an `orders` table has 24 partitions by `order_date`. A job needs to reconcile 12 months of data. Each month can become a dispatch unit for a worker, though **12 physical tables do not automatically create 12 Spring Batch `StepExecution`s**. The application must still design the `Partitioner`, input mapping, `PartitionHandler`, worker step, and restart policy.

In the **SPRING_BATCH_SCALING_OPERATIONS** module, this topic belongs to the **Data Partitioning** chapter, serving the goal of scaling Spring Batch for large-data workloads via multi-threaded steps, parallel steps, partitioning, and distributed models. The design must balance throughput, CPU/I/O/DB resources, thread safety, retry/restart behavior, and data accuracy.

> **Core principle:** a physical partition describes **where data is stored or how it is sliced**; a Spring Batch partition describes **a unit of work and checkpointing**. The two can be mapped 1:1, 1:n, or n:1, but should never be conflated.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish physical storage partitions, logical work partitions, and worker `StepExecution`s.
2. Leverage PostgreSQL range/list/hash partitions and recognize **partition pruning**.
3. Create an immutable manifest, mapping physical partitions into `ExecutionContext` and a `@StepScope` reader.
4. Write a local partitioned step example with a bounded `TaskExecutor`, without interpolating untrusted table names into SQL.
5. Handle partition size skew, I/O saturation, DDL maintenance, and data changes across restarts.
6. Scale out to remote partitioning/shards once the real bottleneck is identified.

## 2. Distinguishing the Three Partition Layers

| Layer | Example | Who creates/manages it? | What it guarantees |
| --- | --- | --- | --- |
| **Physical database partition** | `public.orders_2026_10` holding October orders | Database/DBA, schema, and partition key | The database manages data placement and rule-based routing/pruning |
| **Spring Batch logical partition** | `month-202610` with `startDate`/`endDateExclusive` | `Partitioner` | A parameter set defining one unit of work |
| **Worker StepExecution** | `ordersWorkerStep:month-202610` | Spring Batch/`JobRepository` | Status, counters, and `ExecutionContext` for retries/restarts |

Mapping example:

```mermaid
flowchart TB
    S["PostgreSQL: parent orders"] --> P1[("orders_2026_09")]
    S --> P2[("orders_2026_10")]
    S --> P3[("orders_2026_11")]
    M["Frozen partition manifest"] --> T["Spring Batch Partitioner"]
    T --> C1["month-202609: [09-01,10-01)"]
    T --> C2["month-202610: [10-01,11-01)"]
    T --> C3["month-202611: [11-01,12-01)"]
    C1 --> W1["Worker StepExecution 1"]
    C2 --> W2["Worker StepExecution 2"]
    C3 --> W3["Worker StepExecution 3"]
    W1 -->|Range SQL| S
    W2 -->|Range SQL| S
    W3 -->|Range SQL| S
    W1 --> G["Manager aggregate"]
    W2 --> G
    W3 --> G
```

Here each worker **queries the parent table `orders` with predicates on the partition key**, allowing PostgreSQL to select the appropriate physical partition automatically. You do not need to concatenate SQL like `FROM orders_2026_10` per worker.

### 2.1. Partition Count Does Not Equal Thread Count

Suppose the database has 120 monthly partitions and the manifest selects 12 months:

- The database has **120 physical partitions**.
- The `Partitioner` is written to return **12 logical partitions**.
- The local executor has `core=max=4`, so at most **4 worker tasks** managed by that pool execute concurrently.
- If a worker's processor opens an extra executor or makes async API calls, active business requests/transactions may exceed four.

`gridSize(4)` is a **hint** to the partitioner/handler, not a command to "create exactly four partitions." If the `Partitioner` ignores `gridSize` and returns 12 entries, the framework still creates 12 worker `StepExecution`s.

### 2.2. Physical Layout Does Not Automatically Create Parallelism

A partitioned table can be scanned by **one** SQL statement and still run in a sequential Spring Batch step. Conversely, an unpartitioned table can still be partitioned by Spring Batch using ID ranges. Physical partitions become advantageous when they improve **data locality, query pruning, data lifecycle management**, or align work with underlying resources.

## 3. Common Types of Physical Partitions

### 3.1. Range Partitioning

Splits by value ranges: dates, timestamps, sequential IDs, or business periods.

| Physical partition | Example range |
| --- | --- |
| `orders_2026_09` | `2026-09-01 ≤ order_date < 2026-10-01` |
| `orders_2026_10` | `2026-10-01 ≤ order_date < 2026-11-01` |
| `orders_2026_11` | `2026-11-01 ≤ order_date < 2026-12-01` |

This is a natural fit for monthly batch jobs because boundaries are **deterministic** and predicates are easy to write for database partition pruning.

### 3.2. List Partitioning

Splits by value sets, such as regions `north`, `central`, `south`. Each physical partition holds one or more discrete values. If there are too many tenants/regions, creating one table partition per tenant can inflate planning overhead and catalog metadata.

With list partitions, the manifest can hold a **trusted set of region codes** instead of date ranges. Workers must filter on the exact partition key and ensure no two logical partitions overlap on the same value.

### 3.3. Hash Partitioning

The database distributes rows by hashing a partition key across a configured number of partitions. Hash partitions can spread data fairly evenly, but never assume the physical rule matches `id % N`.

**Specifically in PostgreSQL:** hash partitioning uses an internal hash function, so an application predicate like `order_id % 8 = k` is **not** a reliable way to match rows in physical hash partition `remainder=k`. If exact mapping is needed, inspect the DBMS catalog/bounds and write queries tailored to that partition type, or split by independent logical ID ranges instead.

### 3.4. Physical Shards and Data Lake Partitions

"Physical partition" can also refer to:

- A database shard hosted on a separate endpoint/cluster.
- A file group laid out as `s3://bucket/orders/year=2026/month=11/...`.
- A Parquet dataset with row groups supporting block-level reads.

These do **not share the same API as PostgreSQL declarative table partitions**. Workers must understand the corresponding endpoints, permissions, readers, and checkpointing semantics. The primary code examples below illustrate **PostgreSQL range partitions**; section 11 extends to shards and object storage.

## 4. Example Physically Partitioned PostgreSQL Schema

Suppose a platform stores orders by date and must sync them monthly.

```sql
CREATE TABLE orders (
    order_date DATE NOT NULL,
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (order_date, order_id)
) PARTITION BY RANGE (order_date);

CREATE TABLE orders_2026_09 PARTITION OF orders
    FOR VALUES FROM ('2026-09-01') TO ('2026-10-01');

CREATE TABLE orders_2026_10 PARTITION OF orders
    FOR VALUES FROM ('2026-10-01') TO ('2026-11-01');

CREATE TABLE orders_2026_11 PARTITION OF orders
    FOR VALUES FROM ('2026-11-01') TO ('2026-12-01');
```

**Why does the primary key include `order_date`?** PostgreSQL requires `UNIQUE`/`PRIMARY KEY` constraints on a partitioned parent table to include all partition key columns, subject to expression restrictions. Using `PRIMARY KEY (order_id)` alone when partitioned by `order_date` is rejected on the parent. If the business requires globally unique `order_id` regardless of date, design a dedicated solution and validate against the real schema rather than assuming per-child unique constraints protect the parent.

### 4.1. Queries Should Target the Parent Table with a Partition Predicate

```sql
SELECT order_date, order_id, amount
FROM orders
WHERE order_date >= DATE '2026-10-01'
  AND order_date < DATE '2026-11-01'
ORDER BY order_date, order_id;
```

When the optimizer proves other partitions cannot contain matching rows, it applies **partition pruning**. Querying the parent keeps SQL stable, simplifies permissions, and avoids assembling child table names in application code.

**Having a `WHERE` clause does not guarantee pruning:** effectiveness depends on the partition key, predicate form, data types, prepared statement parameters, DB version, and query plan. Observe actual execution behavior.

### 4.2. Verifying Pruning with EXPLAIN

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_date, order_id, amount
FROM orders
WHERE order_date >= DATE '2026-10-01'
  AND order_date < DATE '2026-11-01'
ORDER BY order_date, order_id;
```

- Check which child partitions are actually scanned, `Append`/`Partition Pruning`, and buffer I/O.
- PostgreSQL can prune at **planning** and/or **execution** time with suitable parameters. A generic plan may differ from a custom plan; test with real JDBC/prepared statements.
- `EXPLAIN ANALYZE` **actually executes the query** and can be heavy: run in staging or under controlled test loads. When you only want to inspect the estimated plan, use `EXPLAIN`.
- If a predicate transforms the partition key **column** via arbitrary functions or casts, the optimizer may struggle to prune. Prefer direct bounds `order_date >= ? AND order_date < ?` with matching types.

### 4.3. Inventorying Physical Partitions from the Catalog

This PostgreSQL-specific SQL inspects the partition tree:

```sql
SELECT
    t.relid::regclass::text AS relation_name,
    t.parentrelid::regclass::text AS parent_name,
    t.isleaf,
    pg_get_expr(c.relpartbound, c.oid) AS partition_bound
FROM pg_partition_tree('public.orders'::regclass) AS t
JOIN pg_class AS c ON c.oid = t.relid
ORDER BY t.level, relation_name;
```

Results show `public.orders_2026_10` with its corresponding bound. **Never parse the display string `partition_bound` with regex as a long-term contract**: catalog display formatting is not a business manifest. Better practice:

1. An administration layer maintains a verified **partition registry**: key, start/end dates, child relation, and status.
2. A prep job reconciles the registry against the live catalog to detect missing, detached, or overlapping partitions.
3. Freeze the manifest for the batch run.
4. Workers receive **validated ranges**, never raw SQL fragments or arbitrary table names.

If a `DEFAULT` partition exists, include it in your classification policy; never silently ignore rows falling outside expected ranges.

## 5. Locking an Immutable Manifest Before Dispatch

Physical partitions can change as DBAs create new monthly partitions, detach old ones, or move data to archives. Re-scanning the latest catalog during a Spring Batch run or restart can change the **partition name → data** mapping compared to the initial run.

Illustrative manifest:

```json
{
  "businessBatchId": "orders-import-2026-q4",
  "manifestVersion": 1,
  "sourceSnapshotId": "orders-snapshot-v17",
  "partitions": [
    {
      "partitionName": "month-202610",
      "physicalRelation": "public.orders_2026_10",
      "startInclusive": "2026-10-01",
      "endExclusive": "2026-11-01",
      "estimatedRows": 2500000
    },
    {
      "partitionName": "month-202611",
      "physicalRelation": "public.orders_2026_11",
      "startInclusive": "2026-11-01",
      "endExclusive": "2026-12-01",
      "estimatedRows": 4100000
    }
  ]
}
```

**`sourceSnapshotId` is an example logical snapshot identifier**, not a default PostgreSQL API that keeps snapshots alive forever. If an application needs identical data across hours and multiple restarts, use a **durable** snapshot/staging copy or another immutability policy. A standard MVCC transaction snapshot only lives for a single transaction and **cannot be reused across a new `JobExecution`**.

### 5.1. Requirements for a Safe Manifest

1. `partitionName` is **unique, short, and stable** within the same `JobInstance`.
2. Each name maps to the **exact same range and data source** on restart.
3. Ranges are half-open `[startInclusive, endExclusive)` so adjacent partitions never double-count boundary dates.
4. Boundaries are verified **non-overlapping**; if business rules require continuity, verify **no gaps** as well.
5. Explicit policy for `DEFAULT`/NULL/out-of-range records; never silently drop them.
6. Mechanism to detect changes in schema, child relations, snapshots, or input records.
7. Manifest is stored durably by `manifestId` and referenced by identifying `JobParameters`.
8. Contains no credentials, raw SQL queries, PII, or raw payloads.
9. Locked partitions have retention holds preventing DDL retention from dropping them while a `JobInstance` may still restart.
10. Reconciliation exists between expected record counts and unique output results.

**Crucial distinction:** freezing the list of physical partitions **does not freeze the rows inside them**. If users update or delete past orders, restarted readers may see different values even when ranges and table names stayed identical.

### 5.2. Watermarks, CDC, and Snapshots

Options for keeping inputs consistent:

| Source | How scope is preserved | Limitations to address |
| --- | --- | --- |
| Append-only by `order_date` | Lock date/ID bounds plus no-edit policy on old rows | Late-arriving data and retroactive edits can break assumptions |
| Continuously updated table | Materialize snapshot into staging/immutable table | Storage cost, snapshot creation, and cleanup |
| CDC/event log | Lock sequence/offset; process versioned events | Ordering, deduplication, and replay |
| Object storage | Pin object generation/version or immutable keys | Version retention and permission to read exact versions |
| MVCC transaction | Point-in-time snapshot within one transaction | Does not persist across job restarts or span transactions/workers |

If the requirement is "process existing orders from Oct 01 up to before Nov 01," date predicates may suffice for **scope** but not for **content**. Write down the exact input contract before enabling parallelism.

## 6. Partitioner Converting Physical Ranges into ExecutionContexts

In Spring Batch, `Partitioner` returns `Map<String, ExecutionContext>`. Each key is a logical partition name; the context supplies validated parameters. Using `LinkedHashMap` preserves manifest order for operational clarity, yet **does not guarantee worker execution or completion order**.

Spring Batch 5.x Java example for the partition SPI; the code accepts a manifest already verified by a dedicated step/registry:

```java
record PhysicalSlice(
        String partitionName,
        LocalDate startInclusive,
        LocalDate endExclusive) {}

final class FrozenPhysicalPartitioner implements Partitioner {

    private final List<PhysicalSlice> slices;

    FrozenPhysicalPartitioner(List<PhysicalSlice> frozenSlices) {
        this.slices = List.copyOf(frozenSlices);
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> contexts = new LinkedHashMap<>();

        for (PhysicalSlice slice : slices) {
            if (!slice.startInclusive().isBefore(slice.endExclusive())) {
                throw new IllegalArgumentException(
                        "Invalid physical range: " + slice.partitionName());
            }

            ExecutionContext context = new ExecutionContext();
            context.putString("startDate", slice.startInclusive().toString());
            context.putString("endDate", slice.endExclusive().toString());

            if (contexts.putIfAbsent(slice.partitionName(), context) != null) {
                throw new IllegalArgumentException(
                        "Duplicate partition name: " + slice.partitionName());
            }
        }

        return contexts;
    }
}
```

This example validates **valid ranges and duplicate names**, assuming the manifest was already checked upstream for **overlaps/gaps and mapping to physical partitions**. Production should not treat this alone as a complete manifest validator.

**Key details:**

- If `slices` has 12 entries, this implementation creates 12 partitions even with `gridSize=4`.
- `ExecutionContext` stores string dates—small and cleanly serializable by `JobRepository`. Never put a JDBC `Connection` or `DataSource` into the context.
- If a physical partition is detached or altered, never silently swap the range while reusing the same `partitionName`.
- On restart, Spring Batch inspects saved partition `StepExecution` metadata to decide what to re-run; `PartitionNameProvider` helps when enumerating partitions is costly, provided returned names match the partitioner exactly.

### 6.1. Checking Intersections Before Creating a JobExecution

A rule you can run over date-sorted `PhysicalSlice`s:

```text
previous.endExclusive <= current.startInclusive  -> no overlap
previous.endExclusive =  current.startInclusive  -> contiguous
previous.endExclusive <  current.startInclusive  -> gap present
previous.endExclusive >  current.startInclusive  -> overlap (invalid)
```

A gap is not always an error: a job might intentionally import only October and December. But if the contract requires full quarter coverage, a gap for November is a preflight failure. Record skip reasons or fail before processing data, rather than discovering missing counts afterward.

## 7. @StepScope Reader and Partition Pruning

### 7.1. Order Data Model

```java
record OrderRow(LocalDate orderDate, long orderId, BigDecimal amount) {}
```

### 7.2. Range-Based JdbcCursorItemReader

```java
@Bean("physicalOrdersReader")
@StepScope
JdbcCursorItemReader<OrderRow> physicalOrdersReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['startDate']}") String startDate,
        @Value("#{stepExecutionContext['endDate']}") String endDate) {

    LocalDate from = LocalDate.parse(startDate);
    LocalDate to = LocalDate.parse(endDate);

    return new JdbcCursorItemReaderBuilder<OrderRow>()
            .name("physicalOrdersReader")
            .dataSource(dataSource)
            .sql("""
                 SELECT order_date, order_id, amount
                 FROM orders
                 WHERE order_date >= ?
                   AND order_date < ?
                 ORDER BY order_date, order_id
                 """)
            .preparedStatementSetter(ps -> {
                ps.setDate(1, java.sql.Date.valueOf(from));
                ps.setDate(2, java.sql.Date.valueOf(to));
            })
            .rowMapper((rs, rowNumber) -> new OrderRow(
                    rs.getDate("order_date").toLocalDate(),
                    rs.getLong("order_id"),
                    rs.getBigDecimal("amount")))
            .build();
}
```

**Explanation:**

1. `@StepScope` creates a reader per **`StepExecution`**, giving each partition its own bounds and checkpoint.
2. SQL queries the **parent table `orders`** with `order_date >= ? AND order_date < ?`; PostgreSQL can apply partition pruning according to the execution plan.
3. `ORDER BY order_date, order_id` defines a unique ordering key in this schema example. For other sources, choose a **unique deterministic order** so cursor/paging and restarts never shuffle rows randomly.
4. Bounds come from the manifest, not unvalidated user requests or concatenated table names.
5. JDBC driver behavior, fetch size/cursor mode, transaction isolation, and reader state must be benchmarked; the name `JdbcCursorItemReader` alone does not guarantee low-memory streaming across every driver setting.
6. If source data mutates after checkpointing, row order can shift even though the parent table stays the same; pair with snapshots or idempotent reprocessing.

### 7.3. What If You Must Access a Child Table Directly?

Technically you can query child `orders_2026_10`, yet **identifiers cannot be bound safely with a JDBC `?` parameter**:

```sql
-- Invalid if attempting to bind a table name as a value.
SELECT order_id FROM ? WHERE order_date >= ?;
```

**Never interpolate a client-supplied `physicalRelation` string directly into SQL**. If you truly must query a child directly (e.g., a shard or legacy schema without parent querying), you must:

- Resolve the relation name from a **server-side trusted registry**, cross-checked against the catalog and an allowlist.
- Validate schema/relation names and quote identifiers using proper driver/framework quoting.
- Restrict service-account privileges to prevent accessing out-of-scope tables.
- Keep the relation-to-partition mapping stable across restarts.
- Test against renamed schemas, detached partitions, and database migrations.

**Prefer querying the parent with a partition-key predicate** whenever the DB supports it, reducing SQL injection exposure and application coupling to physical layout.

## 8. Worker Step and Manager Step for Local Partitioning

The snippets below target **Spring Batch 5.x** because `chunk(size, transactionManager)` uses explicit syntax. In Spring Batch 6.x, several builder APIs changed; verify against your dependency version (e.g., `chunk(size).transactionManager(transactionManager)`). The `Partitioner → ExecutionContext → worker StepExecution` pattern remains the same foundation.

### 8.1. The Writer Must Be Idempotent

Suppose the sink is `order_summary` with an appropriate business key:

```sql
CREATE TABLE order_summary (
    order_date DATE NOT NULL,
    order_id BIGINT NOT NULL,
    normalized_amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (order_date, order_id)
);
```

PostgreSQL `JdbcBatchItemWriter` example:

```java
@Bean("orderSummaryWriter")
JdbcBatchItemWriter<OrderRow> orderSummaryWriter(DataSource dataSource) {
    return new JdbcBatchItemWriterBuilder<OrderRow>()
            .dataSource(dataSource)
            .sql("""
                 INSERT INTO order_summary
                     (order_date, order_id, normalized_amount)
                 VALUES (?, ?, ?)
                 ON CONFLICT (order_date, order_id)
                 DO UPDATE SET
                     normalized_amount = EXCLUDED.normalized_amount
                 """)
            .itemPreparedStatementSetter((order, ps) -> {
                ps.setDate(1, java.sql.Date.valueOf(order.orderDate()));
                ps.setLong(2, order.orderId());
                ps.setBigDecimal(3, order.amount());
            })
            .build();
}
```

UPSERT reduces duplicate risks **when the same record is reprocessed**, yet is only output-safe if the transformation is deterministic and source versions are controlled. Out-of-DB event publishing or API calls need dedicated idempotency keys or outboxes.

### 8.2. Worker Step

```java
@Bean("physicalOrdersWorkerStep")
Step physicalOrdersWorkerStep(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        @Qualifier("physicalOrdersReader") ItemStreamReader<OrderRow> reader,
        @Qualifier("orderSummaryWriter") ItemWriter<OrderRow> writer) {

    return new StepBuilder("physicalOrdersWorkerStep", repository)
            .<OrderRow, OrderRow>chunk(250, transactionManager)
            .reader(reader)
            .writer(writer)
            .build();
}
```

`chunk(250)` is the maximum items per chunk, **not partition count or thread count**. `ItemStreamReader` stores checkpoints per `StepExecution`. A re-run partition can re-read part of its data; the writer needs unique constraints and business reconciliation.

### 8.3. Bounded Worker Pool

```java
@Bean("physicalPartitionExecutor")
ThreadPoolTaskExecutor physicalPartitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setThreadNamePrefix("physical-partition-");
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(16);
    return executor;
}
```

Four workers is the limit of **this pool**. Queries hitting the same PostgreSQL instance still contend for CPU, buffer cache, disk IOPS, and DB connections. Scaling from four to 32 threads does not create 32 separate disks.

### 8.4. Partition Manager Step

```java
@Bean("physicalOrdersManagerStep")
Step physicalOrdersManagerStep(
        JobRepository repository,
        @Qualifier("physicalOrdersWorkerStep") Step worker,
        @Qualifier("physicalOrdersPartitioner") Partitioner partitioner,
        @Qualifier("physicalPartitionExecutor") TaskExecutor executor) {

    return new StepBuilder("physicalOrdersManagerStep", repository)
            .partitioner(worker.getName(), partitioner)
            .step(worker)
            .gridSize(4)
            .taskExecutor(executor)
            .build();
}
```

The `physicalOrdersPartitioner` bean represents `FrozenPhysicalPartitioner` built from an immutable manifest. Setting `.gridSize(4)` does not force that implementation to emit four partitions; it emits the entries in the manifest.

**Note on large manifests:** if the `Partitioner` produces thousands of partitions while the executor has 4 threads and a queue of 16, the handler may submit tasks rapidly and hit `TaskRejectedException` depending on implementation and submission timing. Do not assume `gridSize` or `queueCapacity` automatically applies **admission control** for arbitrary partition counts. When partition counts are huge, design grouping or bounded-dispatch `PartitionHandler`s and test on your target Spring Batch version.

## 9. Physical Partition Pruning and Its Limits

Partition pruning solves only part of the I/O problem: skipping irrelevant physical partitions. It **does not reduce the cost of matching rows inside a giant partition**, nor does it eliminate writer contention.

### 9.1. Predicates to Prefer vs. Avoid

| Predicate | Suitability | Explanation |
| --- | --- | --- |
| `order_date >= ? AND order_date < ?` | Good for range partitions on `order_date` | Direct half-open bounds, easy for the optimizer to prove |
| `order_date = ?` | Good when filtering a single day | Can touch only the partition holding that date |
| `EXTRACT(MONTH FROM order_date) = 10` | Do not assume good pruning | Transforms the partition key, omits year, and lacks range bounds |
| `date_trunc('month', order_date) = ?` | Needs measurement; can hinder pruning | Predicate does not directly mirror partition constraints |
| `order_id BETWEEN ? AND ?` | Cannot prune by `order_date` | `order_id` is not the partition key in this example |
| Querying child table by literal name | Reads exact child if allowlisted | Couples to physical layout, complicates permissions and migrations |

Optimizers can handle certain complex expressions depending on DB version and plans, so this table is a **design guide**, not an absolute guarantee. Verify with `EXPLAIN`, `EXPLAIN ANALYZE`, and database read-I/O metrics.

### 9.2. Do Not Confuse Partition Pruning with Indexing

- **Partition pruning** eliminates physical partitions that cannot hold matching rows.
- **Indexes** speed up accessing a subset of rows **inside a partition** or relation.
- **Parallel query** is PostgreSQL using multiple workers within a single SQL statement, **distinct from** Spring Batch partitioning.
- **Spring Batch partitioning** creates multiple worker `StepExecution`s, each running its own query and transactions.

You can use all of them simultaneously, but doing so risks **oversubscription**: 8 Spring Batch workers, each spawning DB parallel query workers, alongside other jobs can exhaust DB CPU/memory. Measure total resource consumption rather than looking solely at the Java executor pool.

### 9.3. Too Many Physical Partitions Also Carry a Cost

PostgreSQL partitioning does not mean smaller splits are always faster. Thousands of partitions inflate query planning time, index management, catalog size, and backend metadata—especially if queries fail to prune cleanly.

If each partition holds only a few hundred rows across tens of thousands of child tables, review the **physical partition design** with a DBA before adding Spring Batch workers. Never alter a production schema purely for a single batch benchmark: OLTP overhead, retention, maintenance, and migrations matter just as much.

## 10. Load Balancing When Physical Partitions Are Uneven

Suppose a table has 12 monthly partitions:

| Month type | Partition count | Size per partition | Impact |
| --- | ---: | ---: | --- |
| Normal months | 10 | 8 million orders | Fairly even processing |
| Promo month | 1 | 90 million orders | One worker runs for a very long time |
| Low-volume month | 1 | 100 thousand orders | Finishes fast, relatively high overhead |

If **each physical partition → one worker partition**, the promo month becomes the **straggler/critical path**. Once the other 11 workers finish, growing the thread pool will not split the 90-million-order partition on its own.

### 10.1. Splitting One Physical Partition into Multiple Logical Ranges

The solution is assigning work by **physical month + logical order ID range**, for example:

```text
month-202611-range-00:
    order_date in [2026-11-01, 2026-12-01)
    order_id   in [0, 10000000)

month-202611-range-01:
    order_date in [2026-11-01, 2026-12-01)
    order_id   in [10000000, 20000000)
```

Each query requires **both predicates**:

```sql
SELECT order_date, order_id, amount
FROM orders
WHERE order_date >= :startDate
  AND order_date < :endDate
  AND order_id >= :startId
  AND order_id < :endId
ORDER BY order_date, order_id;
```

The month predicate enables partition pruning, while the ID predicate divides work **inside that physical partition**. Ranges must be non-overlapping, cover all target rows, and remain fixed in the manifest. Never split `order_id` into arbitrary ranges if the data lacks suitable ID distribution or the source mutates between runs.

In PostgreSQL, two workers reading the same physical partition still share underlying disk and buffer cache; doubling workers does not double IOPS. Without a proper index for the ID range scan, each worker may scan large portions of the physical partition and multiply total I/O.

### 10.2. Grouping Many Small Physical Partitions

If 10 years of data contain many nearly empty months, creating a `StepExecution` per month can cost more than reading the rows. You can bundle a **group of months** into one logical partition via a manifest list of fixed ranges; the worker processes them sequentially with explicit checkpoints.

Watch out for:

- A wide date range query may touch multiple physical partitions; still check pruning.
- If one logical partition spans multiple months, design checkpoints at month/record granularity sufficient for restart.
- Changing month groupings on restart while reusing old partition names breaks checkpoint compatibility.
- Never bundle partitions with conflicting retention, access, or isolation rules.

### 10.3. Choosing Granularity by Actual Processing Time

`estimatedRows` is only a rough signal. A 10-million-row partition can be cheaper than a 1-million-row partition if every row in the latter calls an external API or runs heavy math. Balance by **estimated seconds**, p95 duration, bytes read, DB latency, index selectivity, and historical timings.

## 11. Physical Shards, Tablespaces, and Data Lakes

### 11.1. Physical Partitions in One Database Do Not Equal Multiple Machines

PostgreSQL declarative partitioned tables normally live inside the same PostgreSQL instance/cluster. They can reside on different tablespaces or physical layouts, yet **do not automatically create multiple DB servers**. Scaling CPU/I/O across multiple nodes requires database sharding/distributed databases and corresponding routing.

| Model | Physical placement | Suitable Spring Batch unit | Risks |
| --- | --- | --- | --- |
| PostgreSQL monthly partitions | One DB cluster, multiple child tables | Monthly range with pruning | Shared DB pool/IOPS, DDL maintenance |
| PostgreSQL partitions on separate tablespaces | May span disks depending on infra | Manifest ranges/children | Independent I/O not guaranteed if underlying storage is shared |
| Database sharding | Shards A/B/C on separate endpoints | `shardId + range` | Credentials/routing, cross-shard consistency |
| Hive/S3 partitioned dataset | Directories/prefixes `date=...` | Manifest file/prefix groups | Mutable listings, versions/URIs, networking |
| Parquet row groups | Row groups inside files | File/row-group identifiers | Reader must support ranges and row-group semantics |

### 11.2. With Database Shards

Worker `ExecutionContext` can carry `shardId` and bounds, **never JDBC passwords or caller-supplied URLs**. Inside the worker, a trusted registry maps shard ID to an access-controlled datasource; set routing before the transaction acquires a connection. If using a `ThreadLocal` shard context, clear it in `finally` and never assume it propagates automatically across an executor.

Conceptual context example:

```json
{
  "partitionName": "shard-03-range-002",
  "shardId": "shard-03",
  "fromIdInclusive": 5000000,
  "toIdExclusive": 6000000
}
```

Workers hitting distinct shards achieve much stronger resource independence than child tables in a single DB, though cross-shard transactions, retries, and snapshot consistency grow harder. Pair with idempotent sinks and business reconciliation.

### 11.3. With Physical Partitions in Object Storage

A layout like `s3://lake/orders/year=2026/month=11/` maps neatly to monthly logical partition names. However, prefix/object listings are not automatic snapshots:

- Lock a manifest of object keys, generation/version IDs, sizes, and checksums before dispatching.
- Remote workers need IAM and network access to exact URIs; manager-local paths do not exist on remote workers.
- Readers must understand the file format (CSV, Parquet, ORC) and record boundaries; never slice byte ranges blindly.
- If keys can be overwritten, pin version IDs or enforce immutable naming.
- Never store access keys, signed URLs, or sensitive payloads in `ExecutionContext`/metadata.

This is **architectural guidance**, not S3-ready Spring Batch code. The `JdbcCursorItemReader` in the PostgreSQL example cannot read object storage URIs directly.

## 12. DDL Maintenance: Partitions Can Vanish Mid-Job

A major benefit of physical partitioning is fast retention management, such as detaching or dropping old monthly partitions. Yet that poses a major risk to running or restartable Spring Batch jobs.

### 12.1. Operations That Can Interfere

| Operation | Risk to batch jobs | Mitigation |
| --- | --- | --- |
| `CREATE TABLE ... PARTITION OF` | Adds data regions after manifest is locked | Scope new data to the next batch run |
| `ATTACH PARTITION` | Changes topology, checks constraints, takes locks | Schedule carefully and reconcile manifest/catalog |
| `DETACH PARTITION` | Parent queries no longer see old data | Prohibit detaching within the restart retention window |
| `DROP TABLE child` | Data disappears; restarts fail to read | Retention gate tied to `JobInstance`s and archives |
| `UPDATE` on partition key | Rows can migrate across partitions or leave scope | Immutable source/snapshots and data-correction policies |
| `REINDEX`/maintenance | Spikes I/O, locks/waits, shifts query latency | Coordinate DBA windows with batch schedules and monitor locks |
| Rows landing in `DEFAULT` partition | Missed if manifest only lists monthly partitions | Quarantine and inventory the default partition |

In PostgreSQL, certain detach/attach forms support concurrency-friendly locking better than others, though exact locking depends on version and constraints. **Never** assume a DDL command is "lock-free" just because it includes the word `CONCURRENTLY`.

### 12.2. Contract Between DBAs and the Batch Scheduler

Define an explicit **maintenance protocol**:

1. Batch builds the manifest and registers `businessBatchId` along with required physical relations.
2. The retention system places holds on those relations until the job completes or the approved restart window expires.
3. DBAs detach/drop only once no active or failed restartable job still needs the old partition, keeping an archive/restore plan if forced drops occur.
4. If a child's schema/version drifts, preflight fails clearly instead of silently switching to a new child.
5. After publishing, emit a completion signal/metadata releasing retention holds under change control.

### 12.3. Default Partition and Late-Arriving Records

If an order arrives with an `order_date` outside existing ranges, PostgreSQL routes it to the default partition if one is configured. If the job only reads monthly partitions, rows in the default partition may go **unprocessed**.

Define clearly:

- Is a default partition allowed at all?
- If yes, is it inventoried as a **separate partition/quarantine** or treated as an input error?
- Is there a workflow to move rows into the proper physical partition once a DBA adds the range?
- Do late-arriving orders belong to the old batch or the new batch, and under what business cutoff?

Never shove rows into a physical partition manually by bypassing constraints or running ad-hoc updates. Preserve DB partition key invariants and a unified batch policy.

## 13. Transactions, Checkpoints, and Restarts

### 13.1. Each Partition Has Its Own StepExecution and Context

Three-month manifest example:

```text
JobInstance: ordersImport(manifestId=orders-q4-v1)

physicalOrdersWorkerStep:month-202610    COMPLETED
physicalOrdersWorkerStep:month-202611    FAILED
physicalOrdersWorkerStep:month-202612    COMPLETED

Restarting the same JobInstance:
- month-202610 and month-202612 are generally skipped by default.
- month-202611 re-runs from its valid checkpoint/recovery logic.
- Partition names and SQL ranges must not change between JobExecutions.
```

Spring Batch reuses persisted partition metadata to determine which slices must restart. Never generate partition names from **current catalog enumeration order** if the catalog can gain or lose physical partitions: yesterday's `partition0` must never point to a different month today.

### 13.2. Mutating Sources Can Break Checkpoints

`JdbcCursorItemReader` typically stores read position (row count) in `ExecutionContext` on checkpoint. If before a restart an older row is deleted or rows are inserted earlier in the `ORDER BY` sequence, a positional index points to the wrong row. Thus, **freezing partition boundaries is not enough**: you need an immutable snapshot or a business-key verification/reprocessing strategy.

Dangerous example:

```text
Run 1: November partition reads and commits 10,000 rows.
Between runs: 100 rows with older order_date are inserted mid-order.
Run 2: reader jumps to "row 10,001" against the mutated set.

=> May re-read/skip items unexpectedly.
```

Never promise exactly-once just because `JobRepository` stores checkpoints. For mutable sources, consider snapshot tables, custom keyset-based checkpoints paired with a frozen watermark, or re-running the whole range with an idempotent writer. Each option carries trade-offs and requires testing.

### 13.3. Writers and Side Effects

- For DB sinks, unique keys/upserts on `order_date + order_id` reduce duplicates in this example.
- For external APIs, use idempotency keys or an outbox; a DB rollback cannot undo an HTTP request already sent.
- If partition X commits and partition Y fails, X's transaction **does not roll back automatically**.
- If outputs require whole-quarter consistency, write to staging keyed by `businessBatchId` and publish only after the manager reconciles all partitions as succeeded.
- Never use a single restart's `JobExecutionId` as an immutable staging key when the same snapshot must survive restarts (each restart gets a new `JobExecution`).

### 13.4. Overload Failures Are Not Data Errors

`TaskRejectedException` during partition submission, `CannotGetJdbcConnectionException` when the DB pool drains, lock timeouts, or disk saturation can occur outside item processing. Item-level `skip(...)` policies do not cure executor or DB exhaustion. Identify the failing layer, shed load, or restore infrastructure before restarting. Never retry infinitely and trigger a connection storm.

## 14. Thread Safety and Resource Budgeting

Physical partition splitting often puts multiple workers on the same database. **Having multiple child tables under one parent table does not guarantee hardware-independent parallel reads**.

| Resource | Risk when adding workers | Mitigation |
| --- | --- | --- |
| JDBC pool | Connection exhaustion; readers hold cursors | Bound pools, measure active/pending, leave headroom for `JobRepository` |
| PostgreSQL CPU | Parallel query × many workers exceeds CPU quota | Monitor DB CPU, active sessions, and query plans |
| Disk/cache | Concurrent scans thrash IOPS/buffer cache | Lower concurrency, tune indexes/ranges |
| Locks/DDL | Retention/migrations contend on locks with batch | Maintenance windows and manifest retention holds |
| JVM heap | Large queues, buffered results, GC pressure | Bound queues and fetch sizes; stream cleanly |
| Network/API | Many workers hit the same endpoint | Rate limiters, bounded retries, cluster-wide quotas |
| ExecutionContext | Excessive entries or bloated payloads | Keep contexts compact; group partitions and use manifest IDs |
| Writer | Overlapping output keys or ranges | Unique keys, ownership validators, and idempotency |

### 14.1. Do Not Share Stateful Readers

`@StepScope` isolates reader instances per **`StepExecution`** across partitions. Still:

- A singleton `ItemProcessor` bean holding mutable fields can still be raced by concurrent workers.
- `@StepScope` does not give each **thread** its own bean if a worker step also enables multi-threaded chunks internally.
- Never share a `Connection`, `ResultSet`, `EntityManager`, or mutable cursor across worker threads.
- Never treat a partition's `ExecutionContext` as a global concurrent map.

### 14.2. Total Concurrency Can Exceed the Manager's Pool

Four partition workers might each run an asynchronous processor with 8 threads, pushing downstream business concurrency well past four. Multiple `JobExecution`s or pods multiply total load further. Therefore measure **total active JDBC connections and downstream request concurrency**, not just `TaskExecutor.getActiveCount()` on a single bean.

With remote partitioning, every worker pod also maintains its own pools/connections; effective concurrent partitions depend on transport dispatch and worker replicas, not merely `gridSize`.

## 15. Benchmarking and Choosing Logical Partition Counts

A PostgreSQL table has 24 physical partitions totaling 240 million orders. Suppose a job processes 12 historical months on a single database. The table below is **purely illustrative**, not an official benchmark:

| Local worker threads | Logical partitions | Runtime | Approx. throughput | Notes |
| ---: | ---: | ---: | ---: | --- |
| 1 | 12 | 240 minutes | 16.7k orders/s | Baseline |
| 2 | 12 | 138 minutes | 29.0k orders/s | Clear speedup |
| 4 | 12 | 82 minutes | 48.8k orders/s | Strong efficiency |
| 8 | 12 | 67 minutes | 59.7k orders/s | Approaching DB limit |
| 16 | 12 | 73 minutes | 54.8k orders/s | Lock/IOPS/GC pressure climbs |

This throughput example assumes **240 million** target rows, not that any arbitrary 12 months hold that exact count. If the target is under 90 minutes, four workers already meet it in this hypothetical setting; eight workers are only worth choosing if the extra deadline headroom helps without overloading the DB.

### 15.1. Metrics to Collect

- Total `JobExecution` duration, manager step duration, and individual worker `StepExecution` durations.
- `readCount`, `writeCount`, `filterCount`, `skipCount`, `commitCount`, and retry/rollback counts.
- Records/s, bytes read/s, and row counts/s per physical month.
- Per-partition latency and **max/median partition time** to expose stragglers.
- PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)`, query durations, buffer hits/reads, and active sessions.
- JDBC pool active/pending connections, thread pool active/queued/rejected counts.
- Lock waits, table/DDL maintenance events, disk IOPS, network throughput, and CPU/GC.
- **Unique** target records by `order_date + order_id` and business control totals.

### 15.2. Load-Testing Workflow

1. Freeze a manifest covering realistic physical ranges and representative data.
2. Run a single-worker baseline and verify exact output accuracy.
3. Run `EXPLAIN` to confirm partition pruning and find scan/index bottlenecks.
4. Test 2 → 4 → 8 workers while **holding chunk size, input, and SQL constant**.
5. If one month is a straggler, test **multiple logical subranges** inside that month; treat this as a separate variable from thread pool size.
6. Test alongside concurrent OLTP/`JobRepository` load and other scheduled jobs.
7. Inject post-commit crashes, missing physical partitions, DB failovers, and DDL detach races in a test environment.
8. Test restarting the same `JobInstance` and reconcile data correctness—not just runtime.

## 16. Real-World Scenario: Reconciling Three Years of Transactions

An organization stores 36 months of financial transactions, with PostgreSQL storing each month in a physical partition. Every night, a job reconciles the most recent 12 months; one year-end month accounts for nearly 40% of total volume.

**Design:**

1. The scheduler generates a `businessBatchId` for the reconciliation run and locks the 12 target months.
2. Preflight inspects the partition registry/catalog (as needed) to confirm all 12 physical children exist, bounds do not overlap, and no stray rows sit in a default partition.
3. Write an immutable manifest storing `month-YYYYMM`, exclusive start/end dates, and source snapshot references. Hold retention on those physical relations until no restartable job needs them.
4. `FrozenPhysicalPartitioner` emits logical partitions from the manifest; the giant month is subdivided by ID ranges if record independence is verified.
5. The `@StepScope` worker queries parent `orders` using date bounds plus optional ID subranges so the DB prunes other partitions.
6. Use a fixed 4-worker pool and bounded dispatch; monitor DB connections, query plans, and I/O. Never assume 12 physical partitions mean 12 independent disks or DB nodes.
7. The writer writes to staging under `businessBatchId` with a unique business key, holding report publication until all partitions complete and amount/row-count totals reconcile.
8. If the November partition fails, retain completed partitions; fix the root cause, restart **the same `JobInstance`** with the frozen manifest/ranges.
9. Allow retention policies to detach old physical partitions only after publication. Never drop a partition still needed for retries.
10. Report per-partition runtimes, skew, and pre/post-restart reconciliation deltas.

**Operational conclusion:** physical partitions provide convenient boundaries for dividing data, yet you still must analyze query plans, source immutability, shared resources, and restart semantics. When data truly lives across independent distributed shards, remote partitioning may fit better than a local executor.

## 17. Common Misconceptions

| Claim | Accurate fact |
| --- | --- |
| "If the DB has 12 physical partitions, Spring Batch creates 12 workers automatically." | False; you need a `Partitioner` and `PartitionHandler`/executor. |
| "`gridSize(4)` always produces four logical partitions." | False; it is a hint, and implementations can return any count. |
| "A physical partition and a Spring Batch partition are the same." | False; storage layout differs from job-work/checkpoint units. |
| "Many child tables mean multiple DB servers." | False; PostgreSQL partitions typically live on the same DB cluster. |
| "Querying the parent always scans all children, so you must query children directly." | False; databases perform partition pruning given compatible predicates. |
| "Any `WHERE` clause prunes properly." | False; predicates must align with the partition key and be verified in query plans. |
| "Hash partition `remainder=2` means `id % 8 = 2`." | Not by default; DB internal hashing differs from simple modulo. |
| "Putting the table name in a JDBC `?` prevents SQL injection." | False; bind parameters are for values, not SQL identifiers. |
| "A manifest listing fixed months means monthly data cannot change." | False if the source still INSERTs/UPDATEs/DELETEs older rows. |
| "On restart, partition names can be generated from the latest catalog order." | False; old checkpoints can end up pointing at different data. |
| "A giant physical partition splits automatically when you grow the thread pool." | False; you must explicitly split it into safe logical subranges. |
| "Dropping an old child month won't affect a `FAILED` batch." | False if restarting still needs to read that data. |
| "`JdbcCursorItemReader` always streams and restarts cleanly on mutable sources." | False; depends on driver/transactions/checkpoints and source stability. |
| "Because the writer has a unique key, all side effects are exactly-once." | False; APIs, brokers, files, and snapshot consistency still need separate handling. |
| "Adding workers always increases throughput." | Throughput can drop due to DB connections, locks, IOPS, parallel query contention, and GC. |

## 18. Self-Check

**Question 1.** A table has 24 monthly physical partitions, while the manifest picks three months and `FrozenPhysicalPartitioner` returns three entries. Will `gridSize(8)` make Spring Batch create eight `StepExecution`s?

*Hint:* No. The manifest-driven partitioner creates three logical partitions; `gridSize` is merely a hint in this setup.

**Question 2.** Why prefer reading parent `orders` with `order_date >= ? AND order_date < ?` instead of concatenating child table names?

*Hint:* Parameters are bound safely, the database can apply partition pruning, the app stays decoupled from physical relation names, and SQL injection risk is avoided.

**Question 3.** One month has 90 million records while the other 11 months have under 5 million each. Will bumping workers from 8 to 32 help?

*Hint:* No. The huge month remains a single logical partition/critical path; consider safe ID subranges or optimizing SQL/IOPS.

**Question 4.** After `JobExecution` #1 fails, a DBA detaches October's physical partition. Can you restart from the old checkpoint without changing anything?

*Hint:* Not safely. Queries against the parent will no longer see October's rows, so restore the physical layout/source snapshot before restarting or switch to a recovery workflow.

**Question 5.** Why isn't locking `startDate`/`endDate` enough to guarantee clean reader restarts?

*Hint:* Rows inside the range can still be INSERTed, UPDATEd, or DELETEd, shifting row order. Use an immutable snapshot or checkpoint/reprocessing paired with idempotency.

**Question 6.** Does a physical HASH partition `remainder=3` always contain rows where `id % modulus = 3`?

*Hint:* Not by default; the database uses its own hash/routing function. Rely on official catalog/routing semantics rather than manual modulo math.

## 19. Pre-Production Checklist

- [ ] Clearly distinguished physical partitions/storage shards from logical Spring Batch partitions.
- [ ] Inventoried physical partitions, partition keys, bounds, and default/quarantine policies.
- [ ] Parent queries use pruning-friendly predicates; `EXPLAIN` confirms actual pruning.
- [ ] Manifest is immutable, and partition names/ranges never change across restarts.
- [ ] Source has appropriate snapshot/immutability/versioning; date bounds alone do not equal a snapshot.
- [ ] Ranges do not overlap; gaps are checked if full coverage is required.
- [ ] `ExecutionContext` is compact and contains no credentials, SQL fragments, or sensitive payloads.
- [ ] `@StepScope` reader isolates state; cursor/paging/transaction driver behavior is tested.
- [ ] No SQL identifiers built from untrusted data; direct child queries (if truly required) go through allowlists.
- [ ] Worker writer is idempotent; unique business keys and crash reconciliation verified.
- [ ] Pools/dispatch bounded; total DB connections, CPU/IOPS, and query parallelism maintain headroom.
- [ ] Skew handled: logical subranges inside giant physical partitions or grouping for tiny partitions.
- [ ] Retention/DDL never detaches/drops partitions still required for retries/restarts.
- [ ] Tested missing partitions, DB schema drift, default partitions, and late-arriving records.
- [ ] Benchmarked multiple concurrency levels on representative data and realistic load.
- [ ] Results published only once all partitions complete and business reconciliation passes.
- [ ] Remote workers have proper routing, identity, and source access without relying on manager-local paths.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): `Partitioner`, `PartitionHandler`, `gridSize`, and worker `StepExecution`s.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): Java local partitioning and `TaskExecutorPartitionHandler`.
- [Spring Batch API — Partitioner](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/partition/Partitioner.html): `partition(int gridSize)` contract.
- [Spring Batch — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/step/late-binding.html): `@StepScope` and `stepExecutionContext`.
- [Spring Batch — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints and restarts.
- [PostgreSQL — Table Partitioning](https://www.postgresql.org/docs/current/ddl-partitioning.html): range/list/hash partitions, pruning, maintenance, and key constraints.
- [PostgreSQL — Query Planning](https://www.postgresql.org/docs/current/runtime-config-query.html): `enable_partition_pruning` and planner options.
- [PostgreSQL — EXPLAIN](https://www.postgresql.org/docs/current/sql-explain.html): inspecting plans, `ANALYZE`, and `BUFFERS`.
- [PostgreSQL — pg_partition_tree](https://www.postgresql.org/docs/current/functions-admin.html): inspecting partition hierarchies in the catalog.

**Key takeaway:** Physical partition-based partitioning pays off when Spring Batch **accurately maps existing storage boundaries** onto logical partitions with durable identities, allowing the database to prune and serve data efficiently while workers restart safely on the exact same input set. Physical partition count, `gridSize`, and worker count are three separate quantities. Lock the manifest, verify SQL plans, protect retention/snapshots, and measure DB bottlenecks before scaling concurrency.
