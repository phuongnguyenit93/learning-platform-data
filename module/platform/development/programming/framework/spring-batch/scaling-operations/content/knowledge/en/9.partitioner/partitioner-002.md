# Mapping Partition Names to ExecutionContext in Spring Batch

## 1. Why Does `Partitioner` Return a `Map`?

When processing several million records with Spring Batch, running multiple threads is not enough: the framework needs to know **which slice of data each worker is responsible for**. In the **Partitioner** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, the key technique is mapping a **partition name** to an **`ExecutionContext` containing work parameters**.

Here is the primary contract of the `org.springframework.batch.core.partition.support.Partitioner` interface:

```java
public interface Partitioner {
    Map<String, ExecutionContext> partition(int gridSize);
}
```

An implementation may return:

```text
Map<String, ExecutionContext>
├── "partition0" → { "minId": 1,      "maxId": 250000,  "batchId": "B20261126" }
├── "partition1" → { "minId": 250001, "maxId": 500000,  "batchId": "B20261126" }
├── "partition2" → { "minId": 500001, "maxId": 750000,  "batchId": "B20261126" }
└── "partition3" → { "minId": 750001, "maxId": 1000000, "batchId": "B20261126" }
```

Practical significance:

- The map **key** is a stable partition name, for example `partition0`. It helps Spring Batch identify the unit of work when creating and recovering `StepExecution` instances.
- The **value** is a **separate** `ExecutionContext` object for that partition, holding the parameters the worker needs: ID range, tenant code, file path, processing date, snapshot version, etc.
- The manager step passes these contexts to the worker steps. The workers can share the same **step definition** while receiving different input slices.
- A context is neither a thread nor the entire record set. It is a **description of the slice of work** and the place where the framework can persist state needed for restarts.

This is the bridge between data partitioning, parallel execution, and failure management. For large workloads, an accurate map design prevents common bugs: duplicate processing, skipped ranges, overwritten checkpoints, or restarting on a different slice than the initial run.

After this lesson, you will know how to construct the map, name keys, choose data for the context, bind the context into a reader via `@StepScope`, verify the output, and design safely for retries/restarts in local or remote partitioning.

## 2. Four Concepts to Distinguish

| Concept | Represents | Not Equivalent To |
| --- | --- | --- |
| `Partitioner` | Work-splitting planner: partition name → context. | A running worker, a thread, or a reader query. |
| `ExecutionContext` | Key-value map storing execution parameters/state for a scope. | `ApplicationContext`, bean scope, transaction, or executor configuration. |
| `StepExecution` | A specific step execution carrying status, metrics, and context. | A bare partition name, or a `JobInstance`. |
| `TaskExecutor` / `PartitionHandler` | Mechanism for orchestrating and executing worker partitions. | Range generator or an exactly-once guarantee mechanism. |

In partitioning, the **manager step** holds the plan, while the **worker step** executes one data slice. Spring Batch uses the names produced by the partitioner to generate worker execution identifiers, commonly seen as `workerStep:partition0`. Each worker execution is bound to its corresponding context.

Illustrative example:

```text
                  Job
                   |
          Manager step "ordersManager"
                   |
          Partitioner.partition(3)
                   |
      +------------+------------+
      |            |            |
"partition0"  "partition1"  "partition2"
      |            |            |
EC {1..100}  EC {101..200} EC {201..300}
      |            |            |
     workerStep:partition0
             workerStep:partition1
                          workerStep:partition2
      |            |            |
      +------------+------------+
                   |
            Aggregate results
```

`EC` stands for `ExecutionContext`; the diagram emphasizes the **one name → one context → one worker step execution** relationship. The vertical staggering in the diagram does not indicate execution order.

### What Is `ExecutionContext`?

Spring Batch's `ExecutionContext` stores execution-related key-value pairs. It supports methods such as:

```java
ExecutionContext context = new ExecutionContext();
context.putString("batchId", "B20261126");
context.putLong("minId", 1L);
context.putLong("maxId", 250_000L);
context.putInt("attemptBudget", 3);

String batchId = context.getString("batchId");
long minId = context.getLong("minId");
long maxId = context.getLong("maxId");
```

`ExecutionContext` is also used by readers/writers to save checkpoints. Therefore, **partition parameters** and **processing state** may coexist in the step execution context, so you should never arbitrarily overwrite keys owned by another component.

## 3. The `Map<String, ExecutionContext>` Contract

`partition(int gridSize)` takes a `gridSize` integer. This is a **partition count hint** provided by the manager, not a mandatory thread count and not a strict requirement that the implementation produce that exact number of entries.

A valid map must satisfy these properties:

1. **Unique keys:** the map holds only one value per name. Two slices with the same key will overwrite each other if `put` is called without checking.
2. **Deterministic and stable names:** given the same input and partition plan, names must not change across retries/restarts.
3. **Non-null values:** every name maps to a valid `ExecutionContext`.
4. **Separate contexts:** instantiate a new `ExecutionContext` for **each partition**; never reuse the same object and mutate its values inside a loop.
5. **Sufficient routing data:** the worker must be able to unambiguously identify its own slice, such as `minId/maxId` and `batchId`.
6. **Non-overlapping ranges:** if each record should only be processed once, worker read predicates must be mutually exclusive.
7. **Complete coverage:** the union of all slices must cover the entire finalized input intended for processing.
8. **Persistable/readable context data:** prefer `String`, numbers, booleans, and simple types supported by the `JobRepository` serializer.

**`gridSize` is not the number of concurrent workers.** For example, if the partitioner returns 16 entries while the executor only has 4 threads, at most 4 worker partitions typically run concurrently in local partitioning. The number of active workers is also affected by resources such as JDBC connections, downstream limits, and other jobs.

### Operational Role of Partition Names

Choose traceable and stable names, such as `partition0000`, `partition0001`, or `tenant-acme`. Do not use `UUID.randomUUID()` or a fresh timestamp on each call to `partition()`, because the system may fail to match slices on restart.

If names contain delimiters or special characters, adopt an unambiguous, log-friendly convention; avoid placing secrets or personally identifiable information in names. A short, consistent naming scheme makes it easy to look up logs, metrics, metadata, and errors for each worker.

### Never Return the Same Object for All Keys

This is a dangerous logic bug:

```java
// WRONG: the same instance is mutated and assigned to every partition.
ExecutionContext shared = new ExecutionContext();

for (int i = 0; i < 4; i++) {
    shared.putLong("minId", ...);
    shared.putLong("maxId", ...);
    partitions.put("partition" + i, shared);
}
```

Every key can end up pointing to the context holding the **values from the last iteration**. Workers will read the exact same slice, leading to duplicated data or mass omissions.

The right approach is to instantiate **`new ExecutionContext()` inside each loop iteration**.

## 4. Designing the Contents of Each ExecutionContext

Information placed in the context should consist of **parameters identifying the slice of work**, rather than the full data to be processed.

| Suggested Key | Type | Role |
| --- | --- | --- |
| `batchId` | String | Identifies the immutable dataset/snapshot being processed. |
| `minId` | long | Starting ID key, inclusive lower bound. |
| `maxId` | long | Ending ID key, inclusive upper bound. |
| `tenantId` | String | Scopes data by tenant, if required by the architecture. |
| `inputResource` | String | Identifier/path of the input file for a slice. |
| `partitionVersion` | int | Partitioning scheme version, if migration/verification is needed. |

Do not stuff millions of items, large JSON payloads, JDBC connections, `DataSource`, service beans, lambdas, or thread objects into `ExecutionContext`. The context is persisted via `JobRepository` at appropriate points; keeping it small keeps metadata compact, avoids unsupported-object serializer failures, and reduces I/O overhead.

Do not store passwords, tokens, connection secrets, or sensitive data in the context. Instead, pass a data-source **identifier** or credential reference; the worker resolves configuration through an appropriate secrets-management mechanism.

### Key Namespacing to Prevent Collisions

If the application uses multiple components and readers write their own checkpoints, you can namespace parameters like this:

```java
context.putLong("range.minId", minId);
context.putLong("range.maxId", maxId);
context.putString("input.batchId", batchId);
```

The worker accesses them using the exact keys, e.g., `stepExecutionContext['range.minId']`. Prefixing is not required by Spring Batch, but it helps anyone inspecting metadata tell which keys belong to the partition plan and which belong to the reader/writer.

For simplicity, the code examples below use three keys: `batchId`, `minId`, and `maxId`.

## 5. Complete Example: Building an ID-Range Map

Suppose a finalized batch has IDs from 101 to 125 and we want to split it into 4 partitions. The convention uses **inclusive bounds on both ends**: `[minId,maxId]`.

```text
partition0 → {batchId="B42", minId=101, maxId=107}
partition1 → {batchId="B42", minId=108, maxId=113}
partition2 → {batchId="B42", minId=114, maxId=119}
partition3 → {batchId="B42", minId=120, maxId=125}
```

Every ID in the domain appears in exactly one interval. If the table has ID gaps, some positions inside an interval will have no actual record; that does not invalidate the range.

### Java Implementation

The following example targets Spring Batch 5.x and Java 17+. `BigInteger` is used for **boundary arithmetic** to prevent overflow when a `BIGINT` ID range is huge. Required imports include `Partitioner`, `ExecutionContext`, `BigInteger`, `Map`, `LinkedHashMap`, `Collections`, and `Objects`.

```java
public final class IdRangePartitioner implements Partitioner {

    private final long minId;
    private final long maxId;
    private final String batchId;

    public IdRangePartitioner(long minId, long maxId, String batchId) {
        this.minId = minId;
        this.maxId = maxId;
        this.batchId = Objects.requireNonNull(batchId, "batchId");
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize < 1) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        // Finalized dataset with no records.
        if (minId > maxId) {
            return Collections.emptyMap();
        }

        BigInteger one = BigInteger.ONE;
        BigInteger total = BigInteger.valueOf(maxId)
            .subtract(BigInteger.valueOf(minId))
            .add(one);

        // Do not create more ranges than the number of ID values in the domain.
        int count = total.compareTo(BigInteger.valueOf(gridSize)) < 0
            ? total.intValueExact()
            : gridSize;

        BigInteger[] qr = total.divideAndRemainder(
            BigInteger.valueOf(count)
        );

        BigInteger normalWidth = qr[0];
        int extra = qr[1].intValueExact();

        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        BigInteger cursor = BigInteger.valueOf(minId);

        for (int i = 0; i < count; i++) {
            BigInteger width = normalWidth.add(
                i < extra ? one : BigInteger.ZERO
            );
            BigInteger upper = cursor.add(width).subtract(one);

            ExecutionContext context = new ExecutionContext();
            context.putString("batchId", batchId);
            context.putLong("minId", cursor.longValueExact());
            context.putLong("maxId", upper.longValueExact());

            String partitionName = "partition" + i;
            result.put(partitionName, context);

            cursor = upper.add(one);
        }

        return result;
    }
}
```

Key takeaways from the code:

- `result` is a `Map<String,ExecutionContext>`; each iteration creates a **separate context** and a distinct key.
- `minId` and `maxId` are stored in the context rather than passed directly via thread-local variables or mutable singleton fields.
- The number of created partitions is `min(gridSize, number of values in the domain)`. That is a specific choice of this implementation; the interface does not require every partitioner to behave this way.
- The ranges are contiguous and non-overlapping. If the domain spans `L` values, each range has width `q` or `q+1`, where `q = floor(L/count)`.
- `BigInteger` does not alter the ID schema: the actual boundaries are still stored as `long`, because they start and end within the source's `long` range.
- Returning an empty map for an empty input set must be verified against actual job completion rules. Do not assign a dummy `[0,0]` range to avoid querying unintended data.

### Why Use LinkedHashMap?

`LinkedHashMap` provides deterministic iteration order matching insertion order; it makes logs and debugging easier to read. However, Spring Batch does not guarantee that workers run or commit in key order. If business logic requires *global ordering*, concurrent partitions are usually inappropriate.

### Verifying the Map Output

```java
Map<String, ExecutionContext> parts =
    new IdRangePartitioner(101L, 125L, "B42").partition(4);

parts.forEach((name, ctx) -> System.out.printf(
    "%s: batch=%s, range=[%d,%d]%n",
    name,
    ctx.getString("batchId"),
    ctx.getLong("minId"),
    ctx.getLong("maxId")
));
```

Expected output:

```text
partition0: batch=B42, range=[101,107]
partition1: batch=B42, range=[108,113]
partition2: batch=B42, range=[114,119]
partition3: batch=B42, range=[120,125]
```

This checks the **map structure and range continuity**, not proof that every record was read accurately from the database.

## 6. Creating Partitions from Real Data

In production, `minId` and `maxId` are typically queried from the database **after the input dataset has been finalized**. For instance, an `orders_staging` table has a `BIGINT` `id` key and `batch_id`:

```sql
SELECT MIN(id) AS min_id, MAX(id) AS max_id
FROM orders_staging
WHERE batch_id = :batchId;
```

An adapter can fetch the bounds and delegate to `IdRangePartitioner`. Here is a Java example focused on constructing the `Map`, omitting full datasource configuration:

```java
public final class DatabaseOrdersPartitioner implements Partitioner {

    private final JdbcTemplate jdbcTemplate;
    private final String batchId;

    public DatabaseOrdersPartitioner(
            JdbcTemplate jdbcTemplate,
            String batchId) {
        this.jdbcTemplate = jdbcTemplate;
        this.batchId = batchId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, Object> bounds = jdbcTemplate.queryForMap(
            """
            SELECT MIN(id) AS min_id, MAX(id) AS max_id
            FROM orders_staging WHERE batch_id = ?
            """,
            batchId
        );

        if (bounds.get("min_id") == null) {
            return Collections.emptyMap();
        }

        long minId = ((Number) bounds.get("min_id")).longValue();
        long maxId = ((Number) bounds.get("max_id")).longValue();

        return new IdRangePartitioner(
            minId, maxId, batchId
        ).partition(gridSize);
    }
}
```

`batchId` must represent a finalized dataset, and the **same filter predicate** must appear in the worker query. If the adapter computes min/max by `batch_id` but the worker forgets the batch filter, ranges can mix records from different batches.

**Restart limitation:** if upstream inserts, deletes, or reassigns records in the batch while running, MIN/MAX can change. Even if the name remains `partition0`, the contents of the interval can differ from the first run. When a system requires exact restarts, both the dataset and the **partitioning plan** must stay stable; you can use immutable staging, versioned snapshots, a partition-plan persistence table, or an appropriate metadata mechanism. Never assume re-querying MIN/MAX is always safe.

## 7. Wiring the Map to Manager Step and Worker Step

In Spring Batch 5.x, local partitioning can be configured with the builder DSL as follows. The `JobRepository`, `PlatformTransactionManager`, `ItemReader<OrderRow>`, and `ItemWriter<OrderRow>` beans are provided by the application; the example only illustrates wiring.

```java
@Bean
public ThreadPoolTaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("partition-worker-");
    executor.initialize();
    return executor;
}

@Bean
public Step ordersWorker(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<OrderRow> ordersReader,
        ItemWriter<OrderRow> ordersWriter) {

    return new StepBuilder("ordersWorker", jobRepository)
        .<OrderRow, OrderRow>chunk(200, transactionManager)
        .reader(ordersReader)
        .writer(ordersWriter)
        .build();
}

@Bean
public Step ordersManager(
        JobRepository jobRepository,
        Step ordersWorker,
        Partitioner ordersPartitioner,
        @Qualifier("partitionExecutor") TaskExecutor executor) {

    return new StepBuilder("ordersManager", jobRepository)
        .partitioner("ordersWorker", ordersPartitioner)
        .step(ordersWorker)
        .gridSize(8)
        .taskExecutor(executor)
        .build();
}
```

`ordersPartitioner` is a bean of `IdRangePartitioner` or `DatabaseOrdersPartitioner`. When it needs `batchId` from `JobParameters`, the application can use an appropriate scoped configuration; for example:

```java
@Bean
@StepScope
public Partitioner ordersPartitioner(
        JdbcTemplate jdbcTemplate,
        @Value("#{jobParameters['batchId']}") String batchId) {
    return new DatabaseOrdersPartitioner(jdbcTemplate, batchId);
}
```

Here, the partitioner bean belongs to the **manager step scope**; parameter binding happens when the manager step executes. Check your specific Spring Batch/Spring Boot configuration and verify that the step definition actually uses a scoped proxy at runtime.

**One partitioner creates multiple `StepExecution` instances, not multiple `JobInstance` instances.** All workers belong to the same job execution, each receiving its own plan. In local partitioning, the executor manages concurrency; worker steps live in the same JVM. When using remote partitioning, a corresponding `PartitionHandler` for the broker/remote workers is needed, while the partitioner's `Map<String,ExecutionContext>` contract keeps the same role.

## 8. Workers Reading Context via StepScope

Map entries do not inject themselves into SQL automatically. The worker needs to read bounds from `stepExecutionContext` to build queries, pagination, and checkpoints for the right slice.

Example using `JdbcPagingItemReader` for PostgreSQL:

```java
@Bean
@StepScope
public JdbcPagingItemReader<OrderRow> ordersReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['batchId']}") String batchId,
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxId']}") Long maxId) {

    PostgresPagingQueryProvider queryProvider =
        new PostgresPagingQueryProvider();

    queryProvider.setSelectClause("id, customer_id, total_amount");
    queryProvider.setFromClause("orders_staging");
    queryProvider.setWhereClause(
        "batch_id = :batchId AND id >= :minId AND id <= :maxId"
    );
    queryProvider.setSortKey("id");

    return new JdbcPagingItemReaderBuilder<OrderRow>()
        .name("ordersReader")
        .dataSource(dataSource)
        .queryProvider(queryProvider)
        .parameterValues(Map.of(
            "batchId", batchId,
            "minId", minId,
            "maxId", maxId
        ))
        .pageSize(200)
        .rowMapper((rs, index) -> new OrderRow(
            rs.getLong("id"),
            rs.getLong("customer_id"),
            rs.getBigDecimal("total_amount")
        ))
        .saveState(true)
        .build();
}
```

With an illustrative domain record:

```java
public record OrderRow(
    long id,
    long customerId,
    BigDecimal totalAmount
) {}
```

Binding flow:

```text
Partitioner:
    partition1 -> ExecutionContext{minId=250001, maxId=500000, batchId=B42}

Worker StepExecution "ordersWorker:partition1":
    stepExecutionContext['minId'] = 250001
    stepExecutionContext['maxId'] = 500000

@StepScope reader:
    SQL WHERE batch_id='B42'
          AND id >= 250001
          AND id <= 500000
```

Without `@StepScope`, a singleton reader bean might be instantiated before a step context exists or share state inappropriately. `@StepScope` only isolates scope per **StepExecution**; it is not safe by default if multi-threaded chunk processing is also enabled inside a single partition. With local partitioning, each worker step typically processes chunks sequentially, leaving concurrency to the **manager step**.

`JdbcPagingItemReader` requires a deterministic paging order; `id` is a sensible sort key when it is a unique, immutable key. When a reader enables `saveState(true)`, checkpoints must stay tied to the right worker step/context and a fixed dataset so restarts remain reliable.

## 9. When to Use JobParameters, JobExecutionContext, or StepExecutionContext?

These three storage locations are easy to confuse:

| Source | Scope | Example | Common Binding Syntax |
| --- | --- | --- | --- |
| `jobParameters` | Input to a logical run; identifying fields determine `JobInstance`. | `batchId`, processing date, source ID. | `@Value("#{jobParameters['batchId']}")` |
| `jobExecutionContext` | Context attached to `JobExecution`. | Shared job-level metadata/snapshot created by a prior step. | `@Value("#{jobExecutionContext['snapshotId']}")` |
| `stepExecutionContext` | Context attached to one `StepExecution`; in partitioning, holds slice-specific range parameters. | `minId`, `maxId`, reader checkpoint. | `@Value("#{stepExecutionContext['minId']}")` |

If `batchId` identifies the dataset, it should usually be an **identifying job parameter**. The partitioner can read this parameter and copy it into each partition context as a simple value so workers read consistently. Do not try to turn `minId`/`maxId` into **job-wide parameters** when every partition needs distinct values.

A worker's `ExecutionContext` does not automatically propagate to the job context or to other partitions' contexts. If you need to aggregate results after workers complete, use an appropriate aggregation/listener mechanism, read `StepExecution` instances through the framework, or store results in a data store designed for that purpose. Never treat the context as a shared-memory map updated concurrently by multiple threads.

## 10. Common Mistakes When Designing the Map

### 10.1. Two Partitions with the Same Name

```java
partitions.put("partition", firstContext);
partitions.put("partition", secondContext);
```

The second `Map.put` replaces the first value. The actual result contains only **one** partition; one data slice is dropped from the plan.

Prevention: base names on an index or unique slice key, and assert `partitions.put(name, value) == null` if you want to fail fast on name collisions.

### 10.2. Two Partitions with the Same Range

Different names, yet both workers' `ExecutionContext` instances hold `[1,100]`. The map is valid by keys, but wrong on data: both workers read the exact same slice.

Prevention: verify disjointness and coverage of all intervals using unit/property tests and data reconciliation.

### 10.3. Wrong Data Types in Context

The partitioner writes `context.putString("minId", "100")`, while the worker declares `Long minId` with binding that lacks reliable conversion, or code calls `getLong("minId")` directly. This can trigger runtime binding or cast errors.

Prevention: standardize the context schema: `putLong/getLong`, `putString/getString`, key names, and boundary semantics. Test serialization and readback as well.

### 10.4. Omitting batchId or Dropping a Tenant Filter

The ID range is computed for `batchId=B42`, yet the worker queries all records in the range, mixing in data from other batches.

Prevention: all source-selection predicates must match between the planning query and the worker query; verify the same `batchId`/`tenantId`/snapshot filters.

### 10.5. Using Context as a Huge Result Store

Putting a list of hundreds of thousands of records into the context creates massive metadata, can break serializers, and makes restarts hard to manage.

Prevention: store a **locator** (ID range, object key, shard ID, filter) in the context; read actual data from the proper source.

### 10.6. Changing gridSize on Restart Without Preserving the Plan

On the first run, `partition1` corresponds to `[101,200]`; on the next run, re-splitting makes that name represent `[251,375]`. Metadata and checkpoints risk being matched to a different slice.

Prevention: keep the plan stable for the same `JobInstance`, explicitly version schemes, and verify how the framework reuses old `StepExecution` entries on restart. Only rebalance when creating a new instance or following a verified migration procedure.

### 10.7. Using Random Keys for "Load Balancing"

Names like `random-...` do not distribute work any better; they only destroy determinism and hinder restart observability.

Prevention: use deterministic names, increase the number of smaller slices, or apply a data-balancing algorithm based on record counts or estimated cost.

## 11. How Does the Map Affect Retries and Restarts?

Spring Batch persists job and step state in `JobRepository`. When a worker receives a partition, its initial `ExecutionContext` carries boundaries and parameters; while the worker runs, readers/writers may update checkpoints in the step context. State and context are persisted according to the framework's transaction/checkpoint mechanism.

Example:

```text
JobInstance: importOrders(batchId=B42)

Run #1:
  ordersWorker:partition0  [1..100]     COMPLETED
  ordersWorker:partition1  [101..200]   FAILED after a few chunks
  ordersWorker:partition2  [201..300]   COMPLETED

On restart:
  partition0 / partition2: typically skipped because they are already COMPLETED
  partition1: resumes from the saved checkpoint if eligible
```

**Key takeaway:** the "partition name" identifies the slice of work. When an existing name is reused, it must continue to carry the **same business meaning** and data boundaries as the previous run. If the dataset shifts or the partitioner recomputes different bounds, recovery may no longer align with old checkpoints.

Requirements to verify:

1. **Dataset remains immutable over the instance lifecycle.** If upstream can insert lower IDs into the same batch, or delete/move records out of the filter, a new read pass may not match the initial run.
2. **Stable map and names.** Do not randomly alter partition counts, names, or definitions during a restart.
3. **Reader saves state properly.** `saveState(true)` or an equivalent mechanism must be compatible with scope, data, and paging.
4. **Idempotent writer.** External side effects outside a transaction may have already occurred before a chunk failed; retries may invoke them again.
5. **Proper handling of completed steps.** Already `COMPLETED` steps/partitions usually do not re-run unless explicitly configured to. Never assume restart always re-runs all data from scratch or always resumes at the exact next item.
6. **Consistent PartitionNameProvider if used.** When using an optimization that only lists partition names on restart, the returned name list must match the names generated by `partition(gridSize)`.

### Duplicate-Resistant Writer Example

In PostgreSQL, one way to write target data by unique key:

```sql
INSERT INTO orders_result(id, batch_id, normalized_amount)
VALUES (:id, :batchId, :amount)
ON CONFLICT (id)
DO UPDATE SET
    batch_id = EXCLUDED.batch_id,
    normalized_amount = EXCLUDED.normalized_amount;
```

Upserts reduce the risk of duplicates from repeated ID operations, though they do not solve every scenario: outputs must be deterministic for the same input; if records carry different versions or priorities, matching update rules and business keys are required.

### Failure Does Not Roll Back Other Partitions

If one worker fails while other workers have already committed, already-committed transactions **do not automatically roll back**. On restart, the framework relies on each slice's metadata and checkpoints; a final reconciliation confirms that every record in the batch was processed as required.

## 12. Relationship to Parallel Steps, Multi-Threaded Steps, and Remote Partitioning

From the same `Map<String, ExecutionContext>`, you can contrast four ways to add concurrency:

| Model | Unit of Parallelism | Uses `Partitioner` Map? | Notes |
| --- | --- | --- | --- |
| Multi-threaded step | Chunks within a single step. | Not required. | Easily shares reader/state; requires thread safety. |
| Parallel flows/steps | Independent flows or steps. | Not required. | Watch dependencies and resource contention between flows. |
| Local partitioning | Partition `StepExecution` instances in the same JVM. | **Yes.** | `TaskExecutor` limits concurrent workers. |
| Remote partitioning | `StepExecution` instances across separate processes/JVMs. | **Yes.** | Requires transport, worker deployment, retry/dedup, and remote monitoring. |

In local partitioning, the same worker step definition executes multiple times with different contexts; with `@StepScope`, each `StepExecution` gets its own reader. This is usually easier to manage state-wise than attaching an executor to a step that shares a single mutable reader.

With remote partitioning, the manager still creates partitions from the map, but dispatches slices to workers via middleware or a matching handler. The context must be **serializable in the actual deployment**; never place process-bound objects, local file handles, or manager-only resources inside it. If a file path is sent to a remote worker, the worker must have access to that path or corresponding object storage.

`gridSize` is a partition count hint, while **executor pool/worker capacity** dictates actual execution concurrency. Increasing `gridSize` can reduce imbalance via smaller slices, but also increases `StepExecution` count, metadata, and scheduling overhead.

## 13. Evaluating Load Balance of the Map

A map with accurate boundaries is **not guaranteed to be balanced in workload**. Suppose actual IDs are `10,11,50,51,52,1000,1001,1002`. Splitting `[10,1002]` evenly into three intervals of width 331 yields:

| Partition | Range | Actual Record Count |
| --- | --- | ---: |
| partition0 | 10–340 | 5 |
| partition1 | 341–671 | 0 |
| partition2 | 672–1002 | 3 |

`partition1` is empty; one worker finishes immediately while another drags on. If records have varying processing costs (e.g., HTTP calls), runtime skew grows even larger.

Alternative strategies:

- Split by **ID quantiles** or count estimates so each range holds a similar number of records.
- Create more small ranges than workers so workers pick up remaining partitions as they finish earlier ones.
- Partition by **date, tenant, shard, or business group** if data has locality and reduces write contention.
- Use historical telemetry to estimate per-slice cost and build the map within a processing budget.

For instance, creating 16 partitions on a 4-thread pool makes sense when per-partition overhead is low and it reduces skew. Conversely, if 10,000 partitions each hold only a handful of records, repeated `StepExecution`/metadata creation can lower overall throughput.

**Do not tune thread count before measuring.** Collect per-partition duration, record count, read/write latency, DB connection wait, lock wait, CPU, heap, queue depth, retries, and actual progress.

## 14. Testing the Map Before Production

### Testing Structure and Invariants

With `IdRangePartitioner(101,125,"B42")` and `gridSize=4`, the expected result is:

```text
partition0: [101,107]
partition1: [108,113]
partition2: [114,119]
partition3: [120,125]
```

Assertions to include:

1. The map has 4 keys, each key is non-null, and each value is a distinct context instance.
2. Each context contains the right `batchId` and both bounds have type `long`.
3. Every `minId <= maxId`, ranges are contiguous, and total width equals 25.
4. Calling `partition(4)` again with unchanged inputs produces **equivalent names and values**.
5. Reading across all partition readers misses no actual ID and duplicates none.

JUnit pseudo-test:

```java
@Test
void splitsRangesWithoutOverlap() {
    Map<String, ExecutionContext> parts =
        new IdRangePartitioner(101L, 125L, "B42").partition(4);

    assertEquals(4, parts.size());
    assertEquals(
        101L, parts.get("partition0").getLong("minId")
    );
    assertEquals(
        107L, parts.get("partition0").getLong("maxId")
    );
    assertEquals(
        108L, parts.get("partition1").getLong("minId")
    );
    assertEquals(
        125L, parts.get("partition3").getLong("maxId")
    );
    assertEquals(
        "B42", parts.get("partition2").getString("batchId")
    );
    assertNotSame(parts.get("partition0"), parts.get("partition1"));
}
```

### Edge Cases to Test

| Input | Expectation |
| --- | --- |
| `minId=7, maxId=7, gridSize=8` | A single partition containing `[7,7]`. |
| `minId=10, maxId=9, gridSize=4` | Empty map per the example's convention. |
| `minId=1, maxId=2, gridSize=10` | Two partitions; does not create eight invalid ranges. |
| `gridSize=0` | Reports an input error. |
| `minId=Long.MIN_VALUE, maxId=Long.MAX_VALUE` | No overflow during intermediate boundary calculations. |
| Source with sparse IDs, deleted records | Ranges cover the ID domain; readers only return records present in the DB. |
| Batches with different tenants and `batchId`s | Readers do not mix data across groups. |
| Restart after some workers `COMPLETED` | No lost or duplicated records; names and contexts used for resume remain stable. |

### Reconciling Data by Key Set

Matching `COUNT(*)` between input and output **is not enough**: two distinct ID sets can still have the same count. When exactly-once semantics per business key are required, compare the two ID sets, verify unique constraints, and test retry/restart failures:

```sql
-- Finalized input IDs not yet present in the target
SELECT id FROM orders_staging WHERE batch_id = :batchId
EXCEPT
SELECT id FROM orders_result WHERE batch_id = :batchId;

-- Target IDs belonging to the batch but missing from the input
SELECT id FROM orders_result WHERE batch_id = :batchId
EXCEPT
SELECT id FROM orders_staging WHERE batch_id = :batchId;
```

Both set differences must be empty if business rules require one target record per input ID. When legitimate filtering or skipping exists, define the expected set according to business policy before reconciling.

## 15. Operating and Monitoring Partition Maps

A useful dashboard displays the **partition name** alongside routing context (provided it contains no sensitive info), status, and progress:

| Field / Metric | Purpose |
| --- | --- |
| `jobInstanceId`, `jobExecutionId` | Distinguish restarts from new job instances. |
| `partitionName`, `workerStepExecutionId` | Correlate metadata, logs, and specific workers. |
| `batchId`, `minId`, `maxId` | Investigate the data slice currently or previously processed. |
| `readCount`, `writeCount`, `skipCount` | Check per-slice progress and counts. |
| `BatchStatus`, `ExitStatus`, error details | Identify stopped, failed, or completed partitions. |
| Partition processing duration | Detect skew and stuck workers. |
| Active threads, DB connection wait, lock wait | Identify real resource bottlenecks. |
| Retries, restart count, checkpoints | Assess stability and recoverability. |

Never assume one `COMPLETED` partition means the whole job has finished. The manager may still have other workers running or failing. For large workloads, distinguishing **overall status** from **per-worker status** is critical so you do not restart or stop the wrong unit of work.

When a partition hangs, use `ordersWorker:partitionN` to look up logs, ID range, committed transactions, active queries, and reader state. Do not manually edit `ExecutionContext` in metadata tables to "push" a partition onto a new range without a strict migration and data-reconciliation procedure.

## 16. Practice Exercises

**Exercise 1 — Map Design.** An order dataset has IDs `[100,112]`; `gridSize=4`. Write out the map with names `partition0...partition3` and exact ranges. Answer: `[100,103]`, `[104,106]`, `[107,109]`, `[110,112]`.

**Exercise 2 — Bug Spotting.** A loop generates distinct names but reuses the same `ExecutionContext`. Predict what values workers will read and explain why duplicates or missing records can occur.

**Exercise 3 — Distinguishing Data Sources.** `batchId` comes from `JobParameters`, while `minId/maxId` come from `stepExecutionContext`. Write appropriate SpEL expressions for the reader and explain why you should not store all bounds as job parameters.

**Exercise 4 — Load Skew.** Four partitions take `[12, 10, 11, 65]` minutes on a 4-thread pool. Describe how to adjust the map plan so a single slice does not dictate total job runtime. Consider the overhead of creating extra partitions.

**Exercise 5 — Restart.** `partition0` and `partition2` completed, while `partition1` failed after committing several chunks. Write a checklist to verify names, contexts, checkpoints, writer idempotency, and ID reconciliation when restarting the same `JobInstance`.

**Exercise 6 — Remote.** A context contains the manager's path `C:\local\orders.csv`. Explain why a remote worker on another host may fail to read it, and propose using an object-storage URI or shared storage with controlled access permissions.

## 17. Implementation Checklist

- [ ] `Partitioner` returns `Map<String,ExecutionContext>` with unique names and non-null contexts.
- [ ] Each partition has its own context; never reuse the same mutable object.
- [ ] Clear key/value schema using simple types that support serialization and readback.
- [ ] Map covers the selected dataset without overlaps or gaps; worker filter predicates match the source.
- [ ] Partition names and their meanings stay stable across restarts of the same `JobInstance`.
- [ ] `gridSize` and executor concurrency are treated as two distinct parameters.
- [ ] Reader uses `@StepScope` to bind `stepExecutionContext`; no unsafe shared reading state.
- [ ] Writer and side effects have idempotency/deduplication on retry or restart.
- [ ] Input data and partition plan maintain stable snapshots/versions for restarts.
- [ ] Tested empty batch, single ID, sparse IDs, `BIGINT` bounds, and mid-run failures.
- [ ] Measured per-partition duration, skew, CPU, DB connections, locks, retries, and total throughput.
- [ ] Reconciled business key sets after normal runs and restarts.

## 18. Summary

In Spring Batch, `Partitioner.partition(gridSize)` creates a **map from partition name → ExecutionContext**. The name helps the framework and operators identify the unit of work; the context carries boundaries and parameters so the worker processes only its assigned slice. The manager step turns them into independent worker `StepExecution` instances, and the handler/executor governs execution.

A good map is not merely one with enough entries. It requires **stable names, isolated contexts, non-overlapping data ranges, persistence/recovery support, and alignment with real resources**. Combined with step-scoped readers, idempotent writers, failure testing, and per-partition metrics, this mechanism delivers its full benefit when scaling large-data workloads.
