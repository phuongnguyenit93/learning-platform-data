# Tenant or Business-Domain Partitioning

**Tenant/business-domain partitioning** is a strategy that distributes Spring Batch work along **meaningful boundaries in the data model**, such as tenant, store, sales region, legal entity, business type, or `(tenant, region)` pair. Rather than slicing a table into pure ID intervals, the manager identifies each dataset belonging to a worker, places that routing info into `ExecutionContext`, and launches independent **worker `StepExecution`s**. This strategy is especially useful when tenants or regions have distinct policies, data keys, and resource quotas.

This lesson belongs to the **Partitioner** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch for large-data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models, while measuring bottlenecks, ensuring thread safety, handling retries/restarts, operating jobs, and choosing resource-aligned architectures. This topic emphasizes **domain-level data independence, protecting tenant boundaries, load balancing under skewed data distributions, and restarting against a stable partitioning plan**.

## 1. Learning Objectives

After this lesson, you should be able to:

1. Distinguish partitioning **by tenant**, **by business region**, **by tenant-and-region pair**, and **by primary key**.
2. Define **data-ownership invariants**: every eligible record belongs to exactly one partition in the snapshot, and no worker ever writes into another tenant.
3. Design an **immutable partition manifest** mapping `partitionName` to `tenantId`, `regionCode`, `snapshotId`, and `batchKey`.
4. Implement a `Partitioner` in Spring Batch 5.x alongside a `@StepScope` worker using `JdbcPagingItemReader`, a stateless processor, and an idempotent writer.
5. Explain why passing `tenantId` in `ExecutionContext` alone is **not enough** to guarantee data isolation and security.
6. Sub-partition large tenants, prevent **noisy neighbor** effects, throttle connection/API quotas, and measure per-group throughput.
7. Test cross-tenant leakage, records moving between regions, empty tenants, retries/restarts, and scenarios where one worker fails after others committed.

**Running scenario:** a commerce platform serves 80 tenants. Each tenant has orders across `north`, `central`, and `south`; some tenants have only a few hundred orders per day, while two large tenants process millions of orders. An end-of-day job must normalize totals for all finalized tenants without letting tenant A's outputs, logs, or side effects leak into tenant B.

## 2. Technical Boundaries vs. Business Boundaries

A **partition** in Spring Batch is an **orchestration unit**: one entry in `Map<String, ExecutionContext>` spawns one worker `StepExecution`. It does not automatically enforce database isolation or security. **Tenant** is a data-ownership and access-control boundary; **region** is a business attribute representing a branch, market, delivery zone, or accounting unit.

| Strategy | Partition Key | Usually Fits When | Risk to Manage |
| --- | --- | --- | --- |
| By tenant | `tenant_id` | Tenants are independent with distinct SLAs/quotas | One tenant vastly larger than the others |
| By region | `region_code` | Data is organized regionally and independent per region | One region spans multiple tenants; missing tenant predicate leaks data |
| By tenant–region pair | `(tenant_id, region_code)` | Need both tenant isolation and smaller workload slices | Region changes while job runs; a record could be processed in two places |
| By business key | `(tenant_id, account_id)` or key group | Need ordering or transactions scoped by account | Too many groups, or uneven load across accounts |
| Tenant–region–bucket | `(tenant_id, region_code, bucket_id)` | One tenant–region is too huge and needs multiple workers | Bucketing algorithm must stay stable across restarts |

**Example:** two tenants both have a `north` region. If a reader filters only by `WHERE region_code = 'north'`, tenant A's worker can read B's records too. Therefore, whenever data is owned by tenant, predicates must bind **both `tenantId` and `regionCode`**, not just region name.

### One Partition Is Not One Transaction

A worker is still a `StepExecution` that can read millions of records in chunks, say 200 items/transaction. One partition commits many times; a worker failing mid-way cannot automatically roll back previously committed chunks. Restart policies and idempotent writers remain mandatory.

## 3. Fitting the Model into Spring Batch Architecture

`Partitioner.partition(gridSize)` reads a **finalized partitioning plan** and returns a map. `PartitionHandler` or the partitioned manager step configuration dispatches workers:

~~~mermaid
flowchart TD
    S["Data snapshot + Immutable manifest"] --> M["Manager Step"]
    M --> P["TenantRegionPartitioner"]
    P --> A["partition001: tenant A / north"]
    P --> B["partition002: tenant A / south"]
    P --> C["partition003: tenant B / north"]
    P --> D["partition004: tenant C / central"]
    A --> W1["Worker StepExecution 001"]
    B --> W2["Worker StepExecution 002"]
    C --> W3["Worker StepExecution 003"]
    D --> W4["Worker StepExecution 004"]
    W1 --> DB[("Output with tenant_id")]
    W2 --> DB
    W3 --> DB
    W4 --> DB
~~~

The diagram is an **example plan**; it does not assume every tenant has all three regions or that each region has only one tenant. Partitions can run concurrently on threads in the same JVM (**local partitioning**) or across middleware to separate workers (**remote partitioning**).

**Concepts to keep distinct:**

- `gridSize` is a suggested partition count or orchestration hint passed to `Partitioner`; it does not automatically equal the number of tenants or workers.
- **Manifest entry count** dictates how many partitions this lesson's implementation creates. It may be more or fewer than `gridSize`.
- **Thread pool / worker concurrency** dictates how many partitions run simultaneously, constrained by CPU/DB/API limits and competing workloads.
- **Chunk size** is the number of items per worker transaction, not the number of tenants or regions per partition.
- **`JobRepository`** persists `JobExecution`, `StepExecution`, and `ExecutionContext`; partition metadata supports inspection and restarts, but does not replace database access-control constraints.

## 4. Defining Invariants: No Duplicates, No Gaps, No Cross-Tenant Leakage

Before writing code, formally define the logical dataset to process:

~~~text
S = {records belonging to snapshot X, eligible for processing in batch B}

owner(record) = (tenantId, regionCode)

partition(record) = exact single entry in manifest B
~~~

A sound design requires these **invariants**:

1. **Coverage:** every eligible record in the snapshot is assigned to **exactly one partition**.
2. **Non-overlap:** no two partitions ever own the same record in the snapshot.
3. **Tenant isolation:** tenant A's worker never reads or writes tenant B's records, even when `regionCode` or `orderId` collides.
4. **Identity stability:** partition names, tenants, regions, snapshot, and splitting rules stay identical across restarts of the same `JobInstance`.
5. **Replay safety:** retries/restarts produce no extra unintended business effects; the writer uses a tenant-scoped idempotency key.
6. **Tenant fairness:** one large tenant must not monopolize the connection pool, API quota, or service time of small tenants when SLAs demand fairness.

**Input and output key sets must be reconciled by `(tenantId, businessId)` pairs**, not by `businessId` alone if order codes can repeat across tenants.

### Region Is Not Always a Disjoint Partition Key

An order might belong to sales region `north` as well as shipping region `south`. If you create partitions across both region types in the same job without defining **a single unique owner rule**, that order can be processed twice. Pick **one primary partitioning dimension** per snapshot or persist a **record → partition mapping** protected by a unique constraint.

If business requirements intentionally want one record to contribute to multiple regional reports, that is an **intentional fan-out**, not non-overlapping partitioning: you must include `reportDimension` in the output key and guard against unintended double counting.

## 5. Manifest and Snapshot: The Foundation for Restarts

Never have `Partitioner` query a **mutating** tenant/region table on every re-run and assign `partition0`, `partition1` in a fresh order. A newly added tenant/region can shift partition indices and cause Spring Batch to misinterpret completed `StepExecution`s.

Instead, **finalize a work plan** before the manager step starts:

1. Determine fixed `batchKey` and `snapshotId`.
2. Snapshot or stage source records together with `tenantId` and `regionCode` computed under a **fixed rule version**.
3. List `(tenantId, regionCode)` pairs that have work, or permitted no-op regions per policy.
4. Assign stable `partitionKey`s such as `p00001`, `p00002`, and store them in a manifest table. Avoid naming partitions with unnormalized tenant strings that could collide, contain unsafe characters, or expose customer identities in logs.
5. Publish the **immutable** manifest/snapshot. On restart, reuse that exact staging table and manifest without recomputing partitions from the live source.

PostgreSQL example:

~~~sql
CREATE TABLE staged_order (
    snapshot_id  VARCHAR(100) NOT NULL,
    tenant_id    VARCHAR(80) NOT NULL,
    region_code  VARCHAR(40) NOT NULL,
    order_id     BIGINT NOT NULL,
    gross_total  NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (snapshot_id, tenant_id, order_id)
);

CREATE INDEX idx_staged_order_owner
    ON staged_order (snapshot_id, tenant_id, region_code, order_id);

CREATE TABLE partition_manifest (
    batch_key     VARCHAR(100) NOT NULL,
    partition_key VARCHAR(40) NOT NULL,
    snapshot_id   VARCHAR(100) NOT NULL,
    tenant_id     VARCHAR(80) NOT NULL,
    region_code   VARCHAR(40) NOT NULL,
    estimated_rows BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (batch_key, partition_key),
    UNIQUE (batch_key, tenant_id, region_code)
);

CREATE TABLE normalized_order (
    batch_key    VARCHAR(100) NOT NULL,
    tenant_id    VARCHAR(80) NOT NULL,
    order_id     BIGINT NOT NULL,
    region_code  VARCHAR(40) NOT NULL,
    net_total    NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (batch_key, tenant_id, order_id)
);
~~~

In this model, one order belongs to **one tenant and one region** per snapshot; `PRIMARY KEY(snapshot_id, tenant_id, order_id)` ensures the same order cannot appear in two regions within the same snapshot. If real data allows one order across multiple regions, change the data model and work semantics before applying this constraint verbatim.

Example manifest:

| `partition_key` | `snapshot_id` | `tenant_id` | `region_code` | `estimated_rows` |
| --- | --- | --- | --- | ---: |
| `p00001` | `snap-20261126` | `tenant-a` | `north` | 1,200,000 |
| `p00002` | `snap-20261126` | `tenant-a` | `south` | 340,000 |
| `p00003` | `snap-20261126` | `tenant-b` | `north` | 250 |
| `p00004` | `snap-20261126` | `tenant-c` | `central` | 18,000 |

**`estimated_rows`** is strictly scheduling/load-estimation metadata, not the count the framework reads automatically or a completion condition. Verify consistency between the manifest catalog and staging **before** the manager begins. If a finalized tenant/region has 0 rows, you may omit its partition or spawn an intentional no-op; do not treat empty slices as data errors if business rules allow them.

## 6. Implementing TenantRegionPartitioner

In Spring Batch 5.x, `org.springframework.batch.core.partition.support.Partitioner` defines `partition(int gridSize)` returning `Map<String, ExecutionContext>`. We read the **immutable manifest**, never discovering tenants from live tables.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.jdbc.core.JdbcTemplate;

public final class TenantRegionPartitioner implements Partitioner {
    private final JdbcTemplate jdbc;
    private final String batchKey;

    public TenantRegionPartitioner(JdbcTemplate jdbc, String batchKey) {
        this.jdbc = jdbc;
        this.batchKey = batchKey;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be > 0");
        }

        var entries = jdbc.query("""
                SELECT partition_key, snapshot_id, tenant_id, region_code
                FROM partition_manifest
                WHERE batch_key = ?
                ORDER BY partition_key
                """,
                (rs, rowNum) -> new ManifestEntry(
                        rs.getString("partition_key"),
                        rs.getString("snapshot_id"),
                        rs.getString("tenant_id"),
                        rs.getString("region_code")),
                batchKey);

        if (entries.isEmpty()) {
            throw new IllegalStateException(
                    "No frozen partitions for batch " + batchKey);
        }

        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        for (ManifestEntry entry : entries) {
            ExecutionContext context = new ExecutionContext();
            context.putString("snapshotId", entry.snapshotId());
            context.putString("tenantId", entry.tenantId());
            context.putString("regionCode", entry.regionCode());

            ExecutionContext previous =
                    result.putIfAbsent(entry.partitionKey(), context);
            if (previous != null) {
                throw new IllegalStateException(
                        "Duplicate partition key: " + entry.partitionKey());
            }
        }
        return result;
    }

    private record ManifestEntry(
            String partitionKey,
            String snapshotId,
            String tenantId,
            String regionCode) {}
}
~~~

**Characteristics to understand:**

- `gridSize` is validated but **does not dictate the entry count** in this implementation. One manifest entry produces one partition, even if the executor has fewer threads.
- `partitionKey` must be generated durably during preparation. `ORDER BY partition_key` gives a deterministic map order, though there is **no guarantee on worker execution or completion order**.
- `ExecutionContext` holds only small, serializable metadata. Never put entire order lists or sensitive credentials inside it.
- `snapshotId`, `tenantId`, and `regionCode` must all be non-null and validated when building the manifest; never let an empty string implicitly mean "all tenants".
- If the manifest changes after the job has started, a later `partition()` call can return different slices; that is a **snapshot-contract violation**, not something Spring Batch repairs automatically.

In production, you can add `manifestVersion` and a checksum, or store the immutable partition map directly in durable metadata; building and validating the manifest is a separate step, never ad-hoc inside `Partitioner`.

## 7. Reader: Filtering by Tenant, Region, and Snapshot

The worker receives `tenantId`, `regionCode`, and `snapshotId` from `stepExecutionContext`. Example reader using `JdbcPagingItemReader`, sorted by `order_id` which is unique **within `(snapshot, tenant, region)`** per the finalized schema.

~~~java
record StagedOrder(
        String tenantId,
        String regionCode,
        long orderId,
        BigDecimal grossTotal) {}

record NormalizedOrder(
        String tenantId,
        String regionCode,
        long orderId,
        BigDecimal netTotal) {}

@Bean
@StepScope
JdbcPagingItemReader<StagedOrder> tenantRegionReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['snapshotId']}") String snapshotId,
        @Value("#{stepExecutionContext['tenantId']}") String tenantId,
        @Value("#{stepExecutionContext['regionCode']}") String regionCode) {

    return new JdbcPagingItemReaderBuilder<StagedOrder>()
            .name("tenantRegionReader")
            .dataSource(dataSource)
            .selectClause("""
                    SELECT tenant_id, region_code, order_id, gross_total
                    """)
            .fromClause("FROM staged_order")
            .whereClause("""
                    WHERE snapshot_id = :snapshotId
                      AND tenant_id = :tenantId
                      AND region_code = :regionCode
                    """)
            .sortKeys(Map.of("order_id", Order.ASCENDING))
            .parameterValues(Map.of(
                    "snapshotId", snapshotId,
                    "tenantId", tenantId,
                    "regionCode", regionCode))
            .rowMapper((rs, rowNum) -> new StagedOrder(
                    rs.getString("tenant_id"),
                    rs.getString("region_code"),
                    rs.getLong("order_id"),
                    rs.getBigDecimal("gross_total")))
            .pageSize(200)
            .saveState(true)
            .build();
}
~~~

**Three critical data-isolation points:**

1. The worker filters on **all three keys** `snapshot_id`, `tenant_id`, and `region_code`; never `region_code` alone.
2. `@StepScope` instantiates a **separate reader per `StepExecution`**, so tenant A's paging/checkpoint state is never shared with B's worker. Scope alone does not protect shared singleton services.
3. `sortKeys` must produce a **unique, deterministic order** over the read set; if duplicate `order_id`s are allowed inside a slice, use a composite sort key or another unique record key.

`saveState(true)` is only useful when the staging source is untouched across restarts. If an order changes regions mid-run while workers read live data instead of a snapshot, a record could be processed by two workers or missed by all.

### Checking the SQL Predicate Directly

~~~sql
SELECT order_id, gross_total
FROM staged_order
WHERE snapshot_id = :snapshot_id
  AND tenant_id = :tenant_id
  AND region_code = :region_code
ORDER BY order_id;
~~~

With index `(snapshot_id, tenant_id, region_code, order_id)`, the DB can execute slice scans relatively efficiently. Check actual execution plans on your real database; never claim a single index is optimal for every tenant distribution and workload shape.

## 8. Processor and Writer: Preserving Tenant Identity Through Output

The processor should be **stateless** and carry tenant/region through to the output. This also provides a simple way to catch transformations that accidentally strip ownership info:

~~~java
@Bean
ItemProcessor<StagedOrder, NormalizedOrder> normalizeOrder() {
    return row -> {
        if (row.grossTotal() == null ||
                row.grossTotal().signum() < 0) {
            throw new IllegalArgumentException(
                    "Invalid amount for order " + row.orderId());
        }
        return new NormalizedOrder(
                row.tenantId(),
                row.regionCode(),
                row.orderId(),
                row.grossTotal().setScale(2, RoundingMode.HALF_UP));
    };
}
~~~

A `@StepScope` writer receives the **current partition's** tenant/region identity, verifies that no item carries another tenant/region, and writes using output key `(batch_key, tenant_id, order_id)`:

~~~java
@Bean
@StepScope
JdbcBatchItemWriter<NormalizedOrder> normalizedOrderWriter(
        DataSource dataSource,
        @Value("#{jobParameters['batchKey']}") String batchKey,
        @Value("#{stepExecutionContext['tenantId']}") String tenantId,
        @Value("#{stepExecutionContext['regionCode']}") String regionCode) {

    return new JdbcBatchItemWriterBuilder<NormalizedOrder>()
            .dataSource(dataSource)
            .sql("""
                 INSERT INTO normalized_order(
                     batch_key, tenant_id, order_id, region_code, net_total)
                 VALUES (
                     :batchKey, :tenantId, :orderId, :regionCode, :netTotal)
                 ON CONFLICT (batch_key, tenant_id, order_id)
                 DO UPDATE SET
                     region_code = EXCLUDED.region_code,
                     net_total = EXCLUDED.net_total
                 """)
            .itemSqlParameterSourceProvider(item -> {
                if (!tenantId.equals(item.tenantId())
                        || !regionCode.equals(item.regionCode())) {
                    throw new IllegalStateException(
                            "Cross-partition ownership violation");
                }
                return new MapSqlParameterSource()
                        .addValue("batchKey", batchKey)
                        .addValue("tenantId", tenantId)
                        .addValue("regionCode", regionCode)
                        .addValue("orderId", item.orderId())
                        .addValue("netTotal", item.netTotal());
            })
            .build();
}
~~~

**Why does the key include `tenant_id`?** Two tenants can share the same `order_id`. If the output uses `order_id` alone as primary key, tenant B's writer can overwrite tenant A's row even when readers filtered properly.

UPSERT prevents replayed items from creating extra rows, yet **does not automatically ensure identical values** if amounts, regions, or rule versions changed. When the same `(batchKey, tenantId, orderId)` arrives under a different region, `DO UPDATE` can mask a region-migration bug; in strict environments, check versions/snapshots and **fail on mismatch** rather than silently overwriting.

If business logic accumulates balances or deducts inventory, `UPDATE total = total + delta` is **not idempotent** on chunk replay. Use a unique operation ID, transactional deduplication checks, or deterministic result writes computed from the snapshot.

## 9. Wiring Manager and Worker Steps in Local Partitioning

Spring Batch 5.x, Java 17+ example, assuming valid `JobRepository`, `JdbcTemplate`, `DataSource`, and `PlatformTransactionManager` configuration:

~~~java
@Bean
@StepScope
Partitioner tenantRegionPartitioner(
        JdbcTemplate jdbcTemplate,
        @Value("#{jobParameters['batchKey']}") String batchKey) {
    return new TenantRegionPartitioner(jdbcTemplate, batchKey);
}

@Bean
Step tenantRegionWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("tenantRegionReader") ItemReader<StagedOrder> reader,
        @Qualifier("normalizeOrder")
                ItemProcessor<StagedOrder, NormalizedOrder> processor,
        @Qualifier("normalizedOrderWriter")
                ItemWriter<NormalizedOrder> writer) {

    return new StepBuilder("tenantRegionWorkerStep", jobRepository)
            .<StagedOrder, NormalizedOrder>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}

@Bean
ThreadPoolTaskExecutor tenantRegionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("tenant-region-");
    executor.initialize();
    return executor;
}

@Bean
Step tenantRegionManagerStep(
        JobRepository jobRepository,
        @Qualifier("tenantRegionWorkerStep") Step workerStep,
        @Qualifier("tenantRegionPartitioner") Partitioner partitioner,
        @Qualifier("tenantRegionExecutor") TaskExecutor executor) {

    return new StepBuilder("tenantRegionManagerStep", jobRepository)
            .partitioner(workerStep.getName(), partitioner)
            .step(workerStep)
            .gridSize(4)
            .taskExecutor(executor)
            .build();
}

@Bean
Job tenantRegionJob(
        JobRepository jobRepository,
        @Qualifier("tenantRegionManagerStep") Step managerStep) {
    return new JobBuilder("tenantRegionJob", jobRepository)
            .start(managerStep)
            .build();
}
~~~

In this example:

- The manager reads the current manifest for `batchKey` and spawns one partition per entry.
- Each worker `StepExecution` receives exactly one `(snapshotId, tenantId, regionCode)` tuple via `ExecutionContext`.
- `@StepScope` reader and writer bind to the worker `StepExecution`, preventing shared paging state or context across partitions.
- `gridSize=4` does not restrict `Partitioner` to returning four entries; the executor has four threads, while partition count can be much higher.
- `chunk(200)` sets the transactional batch size for **each** worker; it is not one transaction per tenant.

This is a **local partitioning** setup. To switch to remote partitioning, replace the orchestration mechanism with an appropriate Spring Batch Integration/`PartitionHandler`, ensure every worker accesses the snapshot and `JobRepository` consistently, and handle messaging delivery/ack failures. Swapping `TaskExecutor` for a broker connection alone is not a complete migration.

## 10. Tenant Isolation: More Than Just Adding WHERE tenant_id

Because a worker handles customer data, **tenant isolation is both a security and correctness requirement**, not just a query optimization. Apply defense in depth:

| Layer | Mechanism | What to Verify |
| --- | --- | --- |
| Manifest | Workers receive only job-approved tenant/region pairs | Tenant belongs to the batch; no out-of-scope partitions |
| SQL reader | Predicates include `snapshot_id`, `tenant_id`, `region_code` | Never returns rows outside the owner partition |
| Processor | Never alters `tenantId` outside explicit business rules | No data leakage through caches, logs, or shared services |
| Writer | Validates item owner; output key includes tenant | No cross-tenant writes; matching constraints |
| DB policy | Row-level security or per-tenant DB/schema when required | Workers run with least privilege and policies hold |
| Observability | Traceable logs/correlation IDs with sensitive fields redacted | No PII or tenant secrets in logs/metrics |

**Subtle bug example:** a singleton service has a `currentTenantId` field; worker A sets `tenant-a`, then worker B overwrites it with `tenant-b`. When A calls the service again, it operates under tenant B. Fix this by **passing tenant identity explicitly as a parameter**, or using an immutable per-call context object. Never use global mutable fields as a source of truth.

### ThreadLocal and SecurityContext

A `ThreadLocal` can linger across chunks/workers because thread pools reuse threads. If your architecture stores tenant context on threads, **set and clear it inside `try/finally`**, verify context propagation across async boundaries, and never rely on it instead of SQL access-control predicates. A more reliable pattern keeps tenant ID in `ExecutionContext`, inputs, and explicit repository parameters, paired with least-privilege DB roles.

### Row-Level Security and Connection Pools

On databases supporting row-level security, you can add an independent defense layer. However, policies relying on session variables must account for **pooled connection reuse**; never let a connection carry an old tenant context into another tenant's transaction. On PostgreSQL, scope session/transaction-local settings strictly to the active transaction and connection, and add cross-tenant integration tests. Never assume `SET tenant_id` stays bound to a single thread.

If each tenant has a **dedicated database**, `tenantId` in `ExecutionContext` alone is not enough to open the datasource; you need controlled datasource routing, per-tenant credentials, matching transaction handling, and per-tenant connection limits. Never store plaintext credentials in `JobParameters`/`ExecutionContext` since they may be persisted in `JobRepository`.

## 11. Large Tenants, Skewed Regions, and Sub-Splitting Strategies

In the example table, `tenant-a/north` has 1.2 million rows while `tenant-b/north` has only 250 rows. If each `(tenant, region)` pair gets one partition, the worker handling `tenant-a/north` will keep running long after all other workers finish, **erasing scaling gains**.

### Option 1 — Create More Small Partitions Than Workers

If there are 50 `(tenant, region)` pairs and a 4-thread pool, each worker picks up a new slice as soon as it finishes the previous one. This reduces worker idle time, though it still cannot split the **single largest pair**.

### Option 2 — Sub-Split Large Tenants by Bucket or Primary Key

For an oversized `(tenant, region)`, add `bucketId` to the owner tuple:

~~~text
owner = (tenantId, regionCode, bucketId)

tenant-a / north / bucket-0
tenant-a / north / bucket-1
tenant-a / north / bucket-2
tenant-a / north / bucket-3
~~~

The `bucketId` rule must be **deterministic and immutable within the snapshot**, such as `floorMod(hash(orderId), bucketCount)`, with `bucketCount` fixed per `JobInstance`. However, filtering SQL by a hash/modulo expression on a column can prevent the DB from using range indexes effectively; for heavy workloads, a better approach is **materializing `bucket_id` into the staging table** and indexing `(snapshot_id, tenant_id, region_code, bucket_id, order_id)`.

When moving to hybrid partitioning, update the manifest constraint from `UNIQUE(batch_key, tenant_id, region_code)` to `UNIQUE(batch_key, tenant_id, region_code, bucket_id)` and bind `bucketId` in the worker reader. **Never spawn two partitions for the same `(tenant, region)` while leaving the SQL query unchanged**, or both workers will read the entire slice.

### Option 3 — Partition by Business Key Requiring Order

If two transactions for the same account must run sequentially, splitting arbitrarily by `orderId` can send them to different workers and violate ordering invariants. In that case, **partitioning by account/merchant/customer ID** (or a stable consistent hash of the account) is usually more suitable. Split along **units that can be processed independently**, not raw row counts alone.

| Workload Shape | Suitable Splitting Direction | Risk to Weigh |
| --- | --- | --- |
| Many small tenants, fairly even load | One tenant / partition | Overhead if tenant count is massive |
| Few balanced regions per tenant | One tenant–region / partition | Ownership rules and cost when regions shift |
| One tenant dominates volume | Tenant–region–bucket or PK range within tenant | Reader must actually apply bucket/range predicates |
| Multiple tenants share an API quota | Group by tenant and cap per-tenant concurrency | Shared `TaskExecutor` does not enforce fairness on its own |
| Logic requires per-account sequential order | Partition by account key | High cardinality or huge hotspot accounts |

## 12. Fairness, Noisy Neighbors, and Backpressure

A **noisy neighbor** occurs when one tenant's heavy workload consumes most CPU, connection pool, I/O, threads, or API quota, delaying other tenants. Tenant partitioning enables per-tenant observability and throttling, yet **does not enforce quotas by itself**.

Practical controls:

- **Cap job-wide concurrent workers:** size pools/executors based on measurements; never spawn unbounded threads per tenant.
- **Cap per-tenant concurrency when SLAs require:** weighted queues, semaphores/quotas, or separate tenant schedules. If using a semaphore in workers, always release in `finally` and avoid holding permits longer than needed.
- **Schedule fairly:** prioritize smaller groups to cut tail latency or use weighted fair scheduling; map order from `Partitioner` does not guarantee strict fairness scheduling.
- **Separate workloads with distinct SLAs:** dedicated jobs/queues for premium tenants vs. background jobs are often easier to manage than stuffing everything into one split.
- **Monitor pools and downstreams:** DB connection wait, locks, API 429s, broker backlogs, and per-tenant queue time.

Never set `gridSize=80` and assume **80 tenants are running concurrently**. With a 4-thread pool, only a handful of `StepExecution`s run at once. When multiple partitions hit the DB together, required connections also depend on readers, writers, transactions, and `JobRepository`—not worker count alone.

## 13. Retry, Rollback, and Restart by Owner

Example:

~~~text
batchKey = settlement-20261126
snapshotId = snap-20261126

p00001 -> tenant-a / north: COMPLETED
p00002 -> tenant-a / south: FAILED after 8 committed chunks
p00003 -> tenant-b / north: COMPLETED

Restart with the same JobInstance:
  p00001, p00003: retain results, typically skipped per restart policy
  p00002: recover StepExecution/checkpoint appropriately
  p00002's reader still reads only tenant-a / south
  writer enforces idempotency on (batchKey, tenantId, orderId)
~~~

**Essential conditions:**

1. Identifying `JobParameters` stay unchanged when restarting the same `JobInstance`.
2. `partitionKey -> (snapshotId, tenantId, regionCode)` stays fixed.
3. Snapshot contents and business-rule versions do not change between runs.
4. Reader has reliable checkpoints; `@StepScope` and `ItemStream` names stay stable in each worker.
5. Writer tolerates replay or has explicit reconciliation and compensation.
6. Never start a second worker on the same partition before confirming the previous worker has stopped or lost ownership.

**Never manually edit `JobRepository` tables to force a `StepExecution` to `COMPLETED`.** Metadata guides Spring Batch restarts, yet business data reconciliation is still required. If a partition stays `UNKNOWN` or `STARTED` after a crash, verify actual ownership and transaction state before re-dispatching.

### External Non-Transactional Side Effects

A processor calling a payment API or sending emails can produce effects before a chunk rolls back. On retry, the same item may execute again. Use **idempotency keys** at the target system, deduplication tables, or a transactional outbox for events published after DB commit. Never assume a stateless processor alone guarantees *exactly-once effects* across systems.

### Must One Failing Tenant Fail the Whole Job?

Under default manager split/partition configuration, a worker failure can prevent the manager/job from reaching `COMPLETED`. This **fail-fast/fail-job** behavior suits batch-wide reconciliation workflows. When tenants must fail independently, consider **per-tenant jobs**, separate dispatch schedules, or per-tenant result staging followed by aggregation; continue past a failing tenant only when business rules allow it and errors are accurately reported. Never mark a failed tenant as succeeded just to let other tenants proceed.

## 14. Testing Partitioner: Correct and Stable Manifest Mapping

Initial unit/integration tests should verify that `Partitioner` produces the **exact work map**, rather than inferring correctness from job status alone:

~~~java
@Test
void mapsFrozenManifestToStablePartitionContexts() {
    JdbcTemplate jdbc = mock(JdbcTemplate.class);
    // In a real test, you can use H2/PostgreSQL with a fixed manifest table
    // instead of a mock to test SQL and ordering directly.

    // Expectations from a finalized manifest:
    // p00001 -> (snap-1, tenant-a, north)
    // p00002 -> (snap-1, tenant-a, south)
    // p00003 -> (snap-1, tenant-b, north)
    //
    // Verify:
    // - result.keySet() has the exact 3 partition names in stable order;
    // - every context has non-empty snapshotId, tenantId, and regionCode;
    // - no duplicate (tenantId, regionCode) within the same batch;
    // - calling again with the same manifest returns the identical mapping;
    // - changing gridSize does not alter the mapping in this implementation.
}
~~~

The snippet above is a **test scenario outline**, not a runnable unit test with assertions. For a `TenantRegionPartitioner` backed by `JdbcTemplate`, a simpler and more trustworthy test populates a manifest table in a test database and asserts the output directly:

~~~java
@Test
void frozenManifestIsMappedWithoutCrossTenantCollision() {
    // Assume JdbcTemplate is initialized against the test database
    // and 3 entries for the same batchKey have been inserted.
    Map<String, ExecutionContext> parts =
            new TenantRegionPartitioner(jdbcTemplate, "batch-test")
                    .partition(2);

    assertEquals(3, parts.size()); // gridSize is only a hint in this example
    assertEquals(
            List.of("p00001", "p00002", "p00003"),
            new ArrayList<>(parts.keySet()));

    assertEquals("tenant-a",
            parts.get("p00001").getString("tenantId"));
    assertEquals("north",
            parts.get("p00001").getString("regionCode"));
    assertEquals("tenant-b",
            parts.get("p00003").getString("tenantId"));
    assertEquals("north",
            parts.get("p00003").getString("regionCode"));
}
~~~

The test should set up the SQL fixtures and clean up between runs; if the manifest is empty, the sample implementation throws `IllegalStateException`. Add tests for manager error status on malformed manifests, invalid tenant IDs, and schema constraints rejecting duplicate owner pairs.

## 15. Integration Testing: Zero Cross-Tenant Data Leakage

An end-to-end test against a production-grade DB (such as PostgreSQL via Testcontainers) can populate these records:

| `snapshot_id` | `tenant_id` | `region_code` | `order_id` | `gross_total` |
| --- | --- | --- | ---: | ---: |
| `snap-1` | `tenant-a` | `north` | 101 | 100.00 |
| `snap-1` | `tenant-a` | `south` | 102 | 150.00 |
| `snap-1` | `tenant-b` | `north` | 101 | 250.00 |
| `snap-1` | `tenant-b` | `north` | 103 | 350.00 |
| `snap-1` | `tenant-c` | `central` | 104 | 450.00 |

In this example, **two tenants share order ID 101**. The manifest has four partitions (A/north, A/south, B/north, C/central). After execution:

- Output contains **five `(batchKey, tenantId, orderId)` keys** matching the five source records.
- Both `orderId=101` outputs for `tenant-a` and `tenant-b` exist with their respective values.
- No row from `tenant-b` is written with `tenant_id=tenant-a`.
- Inspecting each `StepExecution` by `partitionKey` shows only the rightful owner's reader read that partition's records.
- Runs with `gridSize=1` and `gridSize=8` on the same snapshot, under **separate test `JobInstance`s**, yield identical business outputs.

### Query to Reconcile Missing Data

~~~sql
SELECT s.tenant_id, s.region_code, s.order_id
FROM staged_order AS s
LEFT JOIN normalized_order AS n
  ON n.batch_key = :batch_key
 AND n.tenant_id = s.tenant_id
 AND n.order_id = s.order_id
WHERE s.snapshot_id = :snapshot_id
  AND n.order_id IS NULL;
~~~

### Query to Find Out-of-Snapshot Outputs

~~~sql
SELECT n.tenant_id, n.order_id
FROM normalized_order AS n
LEFT JOIN staged_order AS s
  ON s.snapshot_id = :snapshot_id
 AND s.tenant_id = n.tenant_id
 AND s.order_id = n.order_id
WHERE n.batch_key = :batch_key
  AND s.order_id IS NULL;
~~~

### Query to Detect Source Records Without a Partition Owner

~~~sql
SELECT s.tenant_id, s.region_code, COUNT(*) AS missing_rows
FROM staged_order AS s
LEFT JOIN partition_manifest AS p
  ON p.batch_key = :batch_key
 AND p.snapshot_id = s.snapshot_id
 AND p.tenant_id = s.tenant_id
 AND p.region_code = s.region_code
WHERE s.snapshot_id = :snapshot_id
  AND p.partition_key IS NULL
GROUP BY s.tenant_id, s.region_code;
~~~

The final query catches **coverage gaps**: a slice has records yet was omitted from the manifest. Also check for **output records with mismatched regions** or wrong values, since primary keys only block duplicate `(batchKey, tenantId, orderId)` rows rather than proving `region_code` or `net_total` accuracy.

~~~sql
SELECT s.tenant_id, s.order_id,
       s.region_code AS source_region,
       n.region_code AS output_region,
       s.gross_total,
       n.net_total
FROM staged_order AS s
JOIN normalized_order AS n
  ON n.batch_key = :batch_key
 AND n.tenant_id = s.tenant_id
 AND n.order_id = s.order_id
WHERE s.snapshot_id = :snapshot_id
  AND (n.region_code <> s.region_code
       OR n.net_total <> ROUND(s.gross_total, 2));
~~~

These queries assume the normalization rule rounds `gross_total` to two decimal places like the sample processor. When a processor legitimately filters or skips items, define the expected output set per policy instead of inferring missing rows solely from `COUNT` differences.

## 16. Failure Injection and Restart Testing

A test suite should deliberately inject faults rather than waiting for random race conditions:

| Scenario | Injected Fault | Evidence to Verify |
| --- | --- | --- |
| Worker A/south fails mid-chunk | Writer throws transient DB error | Chunk rolls back; `StepExecution` `FAILED` or retried per policy |
| `tenant-b` `COMPLETED` before A/south fails | Preserve B's outputs across restart | B's outputs are neither deleted nor overwritten |
| Progress lost after several committed chunks | Worker stopped at a controlled boundary | Safe resume/replay with no duplicated side effects |
| Manifest mutates after job starts | Add tenant or alter `p00002` mapping | Snapshot check detects violation instead of silently remapping |
| Tenant moves region in live table | Change `north` to `south` | Immutable staging retains original batch owner |
| Processor drops `tenantId` | Inject item with foreign tenant into writer | Writer guard rejects cross-partition ownership violation |
| One tenant has millions of records | Increase buckets or sub-split on a new snapshot | Zero duplicates/omissions; improved throughput and fairness |

In restart tests, **keep the failed run's identifying `JobParameters` and manifest unchanged**. To test a different bucketing scheme, use a **new batch/snapshot** rather than silently altering the mapping of a `JobInstance` that already has old `StepExecution`s.

Besides asserting `BatchStatus` and `ExitStatus`, verify **actual data** alongside transaction/rollback counts. A `COMPLETED` `JobExecution` can still represent a business bug if SQL lacked a tenant predicate or the writer used the wrong key.

## 17. Performance Benchmarking and Architecture Selection

With 80 tenants and some having multiple regions, `gridSize=4` is not automatically optimal. Run benchmarks:

| Run | Partitioning | Worker Pool | What to Observe |
| --- | --- | ---: | --- |
| A | By tenant | 1 | Baseline, duration of the largest tenant |
| B | By tenant | 4 | Contention when four tenants hit DB simultaneously |
| C | By tenant–region | 4 | Slowest partition duration, metadata overhead |
| D | By tenant–region | 8 | Connection waits, SQL locks, and API quotas |
| E | Tenant–region–bucket for large tenants | 4 | Does it cut skew while preserving isolation? |

Track at minimum:

- **Per tenant/region:** record count, read/write/skip counts, latency, retries, queued partitions, completion time.
- **Executor:** active threads, queue depth, rejected tasks, task wait time.
- **Database:** connection pool active/wait, query plans, index scans, lock waits, deadlocks, transaction/commit latency.
- **JVM:** CPU, memory, GC pauses, and thread contention.
- **Business:** per-tenant record/value totals, deduplication hits, differences between snapshot and output.
- **Fairness:** p95 completion time per tenant, wait time of small tenants queued behind huge tenants.

**Qualitative example:** if 20 small regional partitions take 10 seconds each while one giant partition takes 20 minutes, raising the thread pool from 4 to 16 threads barely shrinks total runtime because the **slowest partition** dominates. Sub-splitting the large tenant by a stable key or bucket is far more effective.

When strict isolation is paramount and each tenant has dedicated SLAs and databases, consider **separate jobs per tenant** instead of one partitioned job. This adds an orchestration layer for error coordination, quotas, and status tracking, yet makes ownership and operational boundaries much clearer.

## 18. Common Mistakes

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| Tenant B's data appears in A's output | Reader lacks `tenant_id`; writer key omits tenant | Query all owner keys; key outputs by `(batch,tenant,businessId)`; test cross-tenant |
| One order processed in two regions | Region assignment is not mutually exclusive or shifts mid-job | Pin owner in staging, enforce unique constraint and coverage tests |
| Restart skips the wrong slice | Manifest regenerated; partition names shifted | Keep `partitionKey` mapping and `JobParameters` immutable |
| Giant tenant slows down whole job | Workload skew; one partition overly heavy | Sub-split by bucket/range within the tenant |
| Higher concurrency delays small tenants | Noisy neighbor; DB/API quota exhausted | Per-tenant caps, fair scheduling, measure queue wait |
| Duplicate data after retry | Additive writer updates or non-transactional side effects | Idempotency keys, deterministic UPSERT, transactional outbox |
| Tenant context leaks across threads | Uncleaned `ThreadLocal`, mutable singleton | Pass tenant explicitly, `try/finally`, no global mutable fields |
| Worker `COMPLETED` with wrong totals | Processor/rule version changed or input slice mutated | Pin snapshot/rules and reconcile values |
| Remote worker cannot find data | Snapshot exists only on one DB/host without access | Shared storage/DB or proper staging; verify permissions |
| Metadata errors with many partitions | Too many `StepExecution`/`ExecutionContext` rows or weak DB pool | Group partitions, optimize queries, measure `JobRepository` |

## 19. Practice Lab and Checklist

**Practice lab:** create a batch with three tenants A, B, C, each having `north` and `south` regions and heavily skewed record counts (A/north at least 100x larger than any other slice). Give two tenants the same `orderId=42`. Use a manifest with fixed `partitionKey`s and implement the job following the structure above.

Test runs:

1. **Data correctness:** run with one worker then four workers on the same snapshot, reconciling `(tenantId, orderId)` and normalized totals; zero omissions, duplicates, or cross-tenant leaks.
2. **Missing predicate:** in a separate test, deliberately omit `tenant_id` from the reader; integration tests must **catch** cross-tenant contamination instead of merely asserting `COMPLETED`.
3. **Wrong output key:** test a schema where only `orderId` is unique; demonstrate A/B ID collisions, then fix with the composite key.
4. **Failure and restart:** fail A/north after several chunks commit while other tenants are `COMPLETED`; restart the same `JobInstance` with the immutable manifest and reconcile final outputs.
5. **Large tenant:** add `bucketId` for A/north in a **new batch**, updating reader predicates and indexes accordingly, and compare slowest-partition runtime.
6. **Isolation:** test writer ownership guards, DB permissions or RLS if applicable, and verify thread-pool context cleanup.
7. **Operations:** measure per-tenant duration, queue wait, DB pool, CPU, GC, retries, and replayed item counts.

### Pre-Production Checklist

- [ ] Clearly define record ownership: by tenant, region, or business key; every record maps to exactly one owner in the snapshot.
- [ ] Maintain an immutable snapshot and manifest with `partitionKey`, `snapshotId`, `tenantId`, and `regionCode`; never regenerate mappings ad hoc on restart.
- [ ] Reader filters on **tenant + region + snapshot**, reads in deterministic order, and is scoped per `StepExecution`.
- [ ] Processors and shared dependencies are thread-safe, holding no mutable `currentTenant` in singletons.
- [ ] Writer validates ownership and uses a tenant-scoped business key; replays do not duplicate side effects.
- [ ] DB permissions/RLS/schema/datasource routing satisfy isolation requirements; never store secrets in `ExecutionContext`.
- [ ] Tested region changes, empty tenants, giant tenants, double ownership, and missing manifest entries.
- [ ] Retries/restarts preserve `JobInstance` and snapshot data; reconcile per tenant before declaring success.
- [ ] Executor/DB/API quota caps and fairness/noisy-neighbor metrics are in place.
- [ ] Benchmarked real load to choose between tenant-only, tenant–region, hybrid buckets, or per-tenant jobs.

**Remember:** tenant or business-domain partitioning scales Spring Batch along **real data-ownership boundaries**, not just record counts. `Partitioner` dispatches `StepExecution`s; **immutable manifests, full owner-key predicates, idempotent writers, and security controls** preserve correctness across concurrent runs and retries/restarts. Performance tuning requires handling giant tenants, fairness, and downstream capacity using real measurements—not merely raising partition counts.
