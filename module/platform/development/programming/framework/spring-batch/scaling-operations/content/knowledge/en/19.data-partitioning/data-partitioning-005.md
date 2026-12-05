# Tenant-Based Partitioning

## 1. The Problem: Each Tenant Is an Independent Data Domain

In a **multi-tenant** application, many customers or organizations (tenants) share a single platform, yet each tenant's data and access rights must remain strictly isolated. For example, a SaaS platform must calculate month-end invoices for 2,000 tenants: 1,900 tenants have a few thousand invoices, 99 tenants have hundreds of thousands of invoices, and one giant tenant has tens of millions of invoices. If all data flows through **a single sequential step**, the job can exceed its processing window even while CPU and database capacity remain available.

**Tenant-based partitioning** turns a tenant—or a subset of a tenant's data—into the **unit of dispatch and recovery**. The manager creates partitions, and each worker step only reads, processes, and writes the data belonging to its assigned partition. Independent partitions can run concurrently via `TaskExecutorPartitionHandler` within a single JVM or scale out via remote partitioning.

This lesson belongs to the **Data Partitioning** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module, where the goal is scaling Spring Batch for large data using multi-threading, parallel steps, partitioning, retry/restart, and resource governance. A sound solution must simultaneously satisfy:

1. **Isolation:** never misread, cross-write, or leak data across tenants.
2. **Completeness:** never omit or duplicate records by business key.
3. **Restartability:** partitions retain their exact identity and dataset across restarts of a `JobInstance`.
4. **Bounded concurrency:** worker count fits CPU, DB connections, I/O, and per-tenant quotas.
5. **Operability:** identify which tenant is slow or failing without letting one giant tenant stall the whole job.

### After This Lesson, You Can

- Distinguish tenant partitioning from multi-threaded steps, parallel steps, and ID/time range partitioning.
- Build an immutable tenant manifest and a `Partitioner` producing `ExecutionContext`s with explicit tenant IDs/ranges.
- Use `@StepScope` to bind tenant parameters for JDBC readers and processors.
- Design idempotent writers keyed by the **composite tenant + entity key**, preventing cross-tenant writes.
- Balance large and small tenants, size `gridSize` and thread pools, handle retry/restart, and monitor multi-tenant workloads at scale.

## 2. How Does Tenant Partitioning Work?

```mermaid
flowchart TB
    A["Tenant list and input snapshot"] --> P["TenantPartitioner"]
    P --> C1["partition tenant-A"]
    P --> C2["partition tenant-B"]
    P --> C3["partition tenant-C"]
    C1 --> W1["Worker StepExecution A"]
    C2 --> W2["Worker StepExecution B"]
    C3 --> W3["Worker StepExecution C"]
    W1 --> DB[("Tenant-filtered source/target")]
    W2 --> DB
    W3 --> DB
    W1 --> M["Manager aggregates status"]
    W2 --> M
    W3 --> M
    M --> O["Reconcile and publish if passed"]
```

A `Partitioner` returns `Map<String, ExecutionContext>`. Each key is a stable **partition name**; the context carries read parameters such as `tenantId` and `highWatermarkId`. Spring Batch uses these contexts to create worker `StepExecution`s such as `tenantWorkerStep:tenant-0001` and records separate state per partition in `JobRepository`.

| Component | Responsibility | What not to confuse |
| --- | --- | --- |
| `Partitioner` | Splits input and creates contexts per partition | Does not execute SQL processing the whole dataset |
| `ExecutionContext` | Supplies tenant/range parameters and checkpoints | Not a place for tokens, passwords, or lists of millions of records |
| Worker `Step` | Runs read → process → write for one partition | May execute multiple times via retries/restarts |
| `PartitionHandler` | Dispatches StepExecutions to workers | Does not guarantee strictly one thread per tenant |
| `gridSize` | Hint about split granularity for `Partitioner`/handler | Not forced to equal tenant count, partition count, or thread count |
| `TaskExecutor` | Caps concurrent local workers | Does not enforce cluster-wide caps or API limits if workers spawn extra threads |
| `JobRepository` | Tracks JobExecution, StepExecution, and checkpoints | Does not enforce tenant security policies or external exactly-once semantics |

**One tenant does not always equal one partition.** A giant tenant can be split into multiple `tenant + range` partitions, while many tiny tenants can be packed into one partition via a group manifest. However, ownership rules must remain unambiguous—never split arbitrarily just to spin up more threads if doing so breaks transaction boundaries or data isolation.

## 3. Choosing the Right Data Partitioning Model

| Workload type | Choice | Why |
| --- | --- | --- |
| Many tenants, each with an independent set of invoices | One tenant → one partition | Easy auditing/isolation and per-tenant restart |
| One tenant accounts for 80% of total data | Tenant + ID/time ranges | Prevents a single worker from becoming the critical path |
| Tens of thousands of tiny tenants | Group small tenants via manifest | Reduces JobRepository/step setup overhead while preserving tenant boundaries |
| Work must run **sequentially within each tenant** | Partition by tenant, each worker processes in order | Parallelism across tenants while preserving internal ordering |
| Distinct pipelines: billing and report delivery | Parallel steps | Separate business steps, not splits of the same pipeline |
| One reader and stateless processor over a small dataset | Controlled multi-threaded step | Less configuration, though checkpoints and isolation must be checked per version |
| Each tenant has its own schema/database | Tenant partitioning with safe routing datasource/connection | Must address transactions, identity, and connection lifecycle |
| Data spans multiple nodes, local CPU/RAM exhausted | Remote partitioning | Each worker needs source/target access and JobRepository coordination |

**Key difference from a multi-threaded step:** partitioning creates **multiple independent `StepExecution`s**, making it straightforward to pinpoint a failing tenant and restart per partition compared to a single step sharing one reader/ExecutionContext. A multi-threaded step does not automatically create per-tenant checkpoints.

## 4. Three Multi-Tenant Storage Models and Their Impact on Partitioning

### 4.1. Shared Database, Shared Schema

For instance, an `invoice` table has a `tenant_id` column. This is easy to illustrate, yet also easy to leak data if any query misses the tenant predicate:

```sql
-- Safely read by tenant and batch data watermark.
SELECT invoice_id, tenant_id, amount
FROM invoice
WHERE tenant_id = :tenantId
  AND invoice_id <= :highWatermarkId
ORDER BY invoice_id;
```

**Never** run `SELECT * FROM invoice` inside the worker and filter by tenant only after the reader returns items: another tenant's data would already have passed through memory, logs, and the processor. The tenant predicate must be enforced at **the data access source**, and the writer must continue enforcing tenant identity.

Candidate index depending on DB/workload:

```sql
CREATE INDEX idx_invoice_tenant_id
    ON invoice (tenant_id, invoice_id);
```

This index helps locate a tenant's rows by ID in suitable workloads; inspect the actual execution plan, statistics, selectivity, and index overhead. Never assume this index is optimal for every status or date filter.

### 4.2. Shared Database, Schema per Tenant

Each tenant has a schema such as `tenant_abc.invoice`. The worker must select the right schema or connection context **before acquiring a connection or starting a transaction**. Never concatenate unvalidated input into SQL (`"SELECT ... FROM " + tenantId + ".invoice"`); schema identifiers cannot be bound via `?` and carry SQL injection risk.

Maintain a server-side mapping of **validated tenant ID → authorized schema**, along with a managed connection/session lifecycle. If using `SET search_path` or changing the default schema on pooled connections, set and **reset** it properly on every transaction/worker to prevent "tenant leakage" when connections are reused.

### 4.3. Database per Tenant

Each tenant has its own datasource/credentials or database. The partition context holds only the **tenant code**; the worker resolves the datasource through a trusted registry instead of taking JDBC URLs/passwords from caller-supplied `JobParameters` or `ExecutionContext`.

You can use `AbstractRoutingDataSource` if the routing key is set **before the transaction/connection is acquired**. Any `ThreadLocal`-based routing must be set and cleared precisely at the worker boundary—never assume the manager thread's context propagates automatically to executor threads. Once a transaction has acquired a connection, mutating a `ThreadLocal` afterward **does not switch the underlying database of the active connection**.

| Storage model | Advantages | Concurrency risks |
| --- | --- | --- |
| Shared schema | Simple infrastructure, single pool | Missing `tenant_id` predicate can leak data |
| Schema per tenant | Structural and namespace isolation | Schema routing, connection reuse, schema DDL version drift |
| Database per tenant | Strong data isolation and per-tenant quotas | Many pools, network/credential rotation, DB capacity management |

**Security design must not rely solely on the partitioner.** A context specifying tenant A does not stop a buggy writer from writing tenant B records. Enforce tenant validation end-to-end from source to sink alongside appropriate database-level isolation.

## 5. Locking the Tenant Set with an Immutable Manifest

Suppose the manager scans "currently active" tenants on each run. If a tenant is deactivated or added before a restart, `Partitioner` could produce a different list, causing old partition metadata to mismatch.

Create a **frozen tenant manifest** right before the first `JobExecution` to lock the scope of a batch run. Example manifest:

```json
{
  "businessBatchId": "billing-2026-11",
  "manifestVersion": 1,
  "partitions": [
    {
      "partitionName": "tenant-0001",
      "tenantId": "t-a91",
      "highWatermarkId": 1500900
    },
    {
      "partitionName": "tenant-0002",
      "tenantId": "t-b24",
      "highWatermarkId": 1600120
    }
  ]
}
```

IDs and numbers are illustrative only. In production, an authorized service generates the manifest, signs/checksums it or enforces integrity verification as needed, and persists it durably for restarts. `businessBatchId` identifies the **business batch run**; `JobExecutionId` identifies a technical execution attempt and changes on restart.

### What the Manifest Must Guarantee

1. **Stable identity:** `partitionName` always maps to the same `tenantId` and data scope when restarting the same `JobInstance`.
2. **Exact roster:** which tenants are eligible, the period/date scope, and whether data readiness is valid.
3. **Data snapshot:** `highWatermarkId` or an appropriate snapshot/cutoff if the source mutates continuously.
4. **Disjoint ownership:** no two partitions process the same invoice unless explicit deduplication rules exist.
5. **Access authorization:** tenants come from a trusted registry; never accept unvalidated client-supplied IDs.
6. **Auditability:** tracks who froze the manifest, which version was used, and expected record counts.
7. **Data minimization:** no secrets, tokens, personal names, or raw payloads—only required references.

**A watermark ID is not a full snapshot.** `invoice_id <= highWatermarkId` only excludes newer IDs; it does **not** prevent older IDs from being updated or deleted between runs. If business requirements demand a consistent point-in-time snapshot, use an immutable source, CDC snapshot/versioning, controlled version/cutoff columns, or a dedicated staging snapshot. Restart correctness depends on stability of the actual underlying dataset, not just an integer bound.

### Why Not Use Dynamic Tenant IDs as Step Names?

Keep the **logical step name** fixed, such as `tenantWorkerStep`. `Partitioner` produces partition names like `tenant-0001`, and Spring Batch creates worker StepExecutions such as `tenantWorkerStep:tenant-0001`. Partition names must be immutable and safe to store in metadata.

Avoid using emails, real company names, tokens, or sensitive URIs as partition names. Even `tenantId` or `tenantAlias` may be sensitive; use a stable internal alias if needed and restrict read access to `JobRepository` and dashboards.

## 6. Implementing a Tenant Partitioner

With a locked manifest, we can emit one `ExecutionContext` per tenant. The following code uses Spring Batch's `Partitioner` API; it consumes **verified** entries from the manifest instead of re-scanning tenants on every restart.

```java
record TenantSlice(
        String partitionName,
        String tenantId,
        long highWatermarkId
) {}

final class TenantPartitioner implements Partitioner {

    private final List<TenantSlice> frozenManifest;

    TenantPartitioner(List<TenantSlice> frozenManifest) {
        this.frozenManifest = List.copyOf(frozenManifest);
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        for (TenantSlice slice : frozenManifest) {
            ExecutionContext context = new ExecutionContext();
            context.putString("tenantId", slice.tenantId());
            context.putLong("highWatermarkId", slice.highWatermarkId());

            if (result.putIfAbsent(slice.partitionName(), context) != null) {
                throw new IllegalArgumentException(
                        "Duplicate partition name: " + slice.partitionName());
            }
        }
        return result;
    }
}
```

**Characteristics:**

- `partitionName` is the key in the map returned by `partition(...)` and must be unique and stable. You should also check that two different `partitionName`s never point to the same tenant/range slice.
- `tenantId` and `highWatermarkId` are serialized into the partition `ExecutionContext`, so never put secrets or arbitrary non-serializable objects inside.
- `gridSize` is a **hint**, not a command forcing Spring Batch to produce N partitions. The partitioner above **intentionally produces one partition per manifest entry**.
- In production, `TenantPartitioner` is built from a manifest loaded by `manifestId` in identifying `JobParameters` or a frozen registry; avoid hardcoding `TenantSlice`s.
- If splitting one tenant into multiple partitions, extend the record to `tenantId + startIdExclusive + endIdInclusive` or time ranges, and verify non-overlapping bounds.

**Warning at high tenant counts:** with 50,000 tenants, 50,000 partitions can overwhelm `JobRepository` and dispatch mechanisms. `gridSize(8)` will not shrink this to eight partitions if the implementation ignores the hint. Use grouping or a `PartitionHandler` with admission control; never configure an unbounded queue just to hide the cost.

## 7. Worker Reading Tenant Data with @StepScope

In Spring Batch, `@StepScope` injects values from the **partition's `StepExecutionContext`** when the worker step begins. With `JdbcCursorItemReader`, ensure SQL binds the tenant in the database, uses deterministic ordering, and supports valid checkpointing.

### 7.1. Data Model

```java
record Invoice(long id, String tenantId, BigDecimal amount) {}

record NormalizedInvoice(
        long id,
        String tenantId,
        BigDecimal normalizedAmount
) {}
```

### 7.2. Tenant-Scoped Reader (Spring Batch 5.x)

```java
@Bean("tenantInvoiceReader")
@StepScope
JdbcCursorItemReader<Invoice> tenantInvoiceReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['tenantId']}") String tenantId,
        @Value("#{stepExecutionContext['highWatermarkId']}") Long highWatermarkId) {

    return new JdbcCursorItemReaderBuilder<Invoice>()
            .name("tenantInvoiceReader")
            .dataSource(dataSource)
            .sql("""
                SELECT invoice_id, tenant_id, amount
                FROM invoice
                WHERE tenant_id = ?
                  AND invoice_id <= ?
                ORDER BY invoice_id
                """)
            .preparedStatementSetter(ps -> {
                ps.setString(1, tenantId);
                ps.setLong(2, highWatermarkId);
            })
            .rowMapper((rs, rowNum) -> new Invoice(
                    rs.getLong("invoice_id"),
                    rs.getString("tenant_id"),
                    rs.getBigDecimal("amount")))
            .build();
}
```

This example uses **Java 17+ text blocks** and Spring Batch 5.x syntax. Add real imports/dependencies, suitable indexes, and compatible JDBC transaction/driver configuration.

Important notes:

- `WHERE tenant_id = ?` uses a **bind parameter**, never string concatenation from inputs.
- `ORDER BY invoice_id` requires a unique sort key within the tenant's scope. If IDs can repeat within a tenant, add a tiebreaker key.
- `@StepScope` creates a reader instance **per `StepExecution`**, avoiding sharing one cursor across partitions. It does not solve concurrency if you enable multi-threaded chunks *inside the same worker step*.
- `JdbcCursorItemReader` holds a cursor/connection over its lifecycle; many concurrent partitions consume more DB resources. Measure open connections/cursors before adding workers.
- Positional read checkpoints are safe only while source rows and ordering abide by the immutability contract. `highWatermarkId` alone does not guarantee this if old rows are updated or deleted.
- Default `saveState` behavior must be tested on restart; never disable it carelessly if resuming from the last committed point is required.

### 7.3. Processor Must Never Cross Tenant Boundaries

Records read by the worker already carry `tenantId`. A processor should verify it never transforms a record into another tenant's data, while avoiding shared mutable state.

```java
@Bean("tenantInvoiceProcessor")
@StepScope
ItemProcessor<Invoice, NormalizedInvoice> tenantInvoiceProcessor(
        @Value("#{stepExecutionContext['tenantId']}") String expectedTenantId) {

    return invoice -> {
        if (!expectedTenantId.equals(invoice.tenantId())) {
            throw new IllegalStateException(
                    "Tenant boundary violation in batch input");
        }

        BigDecimal normalized = invoice.amount()
                .setScale(2, RoundingMode.HALF_UP);

        return new NormalizedInvoice(
                invoice.id(), expectedTenantId, normalized);
    };
}
```

Never log full invoice payloads or tenant PII in exceptions. In practice, even `tenantId` in context shouldn't be blindly trusted; the worker should receive it from a verified manifest and access only what its principal/identity authorizes.

## 8. Idempotent Writer: Tenant + Entity as the Business Key

A common bug is keying the writer solely on `invoice_id`, even though multiple tenants both have invoice `1001`. If the target key is only `invoice_id`, inserts/updates can overwrite another tenant's data.

In PostgreSQL, design the target table as:

```sql
CREATE TABLE normalized_invoice (
    tenant_id TEXT NOT NULL,
    invoice_id BIGINT NOT NULL,
    normalized_amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (tenant_id, invoice_id)
);
```

Example writer using `JdbcBatchItemWriter` and UPSERT (PostgreSQL-specific):

```java
@Bean("tenantInvoiceWriter")
JdbcBatchItemWriter<NormalizedInvoice> tenantInvoiceWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<NormalizedInvoice>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO normalized_invoice
                    (tenant_id, invoice_id, normalized_amount)
                VALUES (?, ?, ?)
                ON CONFLICT (tenant_id, invoice_id)
                DO UPDATE SET
                    normalized_amount = EXCLUDED.normalized_amount
                """)
            .itemPreparedStatementSetter((item, ps) -> {
                ps.setString(1, item.tenantId());
                ps.setLong(2, item.id());
                ps.setBigDecimal(3, item.normalizedAmount());
            })
            .build();
}
```

**Why combine these two pieces?**

- `PRIMARY KEY (tenant_id, invoice_id)` prevents one tenant from overwriting another tenant's record via colliding IDs.
- `ON CONFLICT` makes replaying the same invoice deterministic **provided the transformation is pure/idempotent and the source is immutable**.
- The writer does not accept unchecked client-submitted `tenantId`s: the processor/step already validated the partition boundary, and database-side RLS/write policies can add further defense.
- UPSERT does not replace business versioning. If an invoice changes between two runs, replays could overwrite newer or older state; add `sourceVersion`, conditional updates, or snapshot policies.
- An idempotent writer on one table does **not** make external emails or payment APIs idempotent. External side effects require idempotency keys/outboxes and reconciliation.

### 8.1. Avoid Updates/Deletes Missing the Tenant Predicate

If business logic uses an update statement, this query:

```sql
UPDATE normalized_invoice
SET normalized_amount = :amount
WHERE invoice_id = :invoiceId;
```

**is unsafe in a shared schema** when invoice IDs are only unique per tenant. Use:

```sql
UPDATE normalized_invoice
SET normalized_amount = :amount
WHERE tenant_id = :tenantId
  AND invoice_id = :invoiceId;
```

Apply the same rule to `DELETE`, `MERGE`, summary queries, and staging writes. The tenant predicate must not appear only in the reader and vanish downstream.

## 9. Wiring Local Partitioning with StepBuilder

The snippets below illustrate **Spring Batch 5.x** using an isolated worker step per partition, a local thread pool, and a manager step. Reader, processor, and writer were defined in previous sections.

### 9.1. Worker Step

```java
@Bean("tenantWorkerStep")
Step tenantWorkerStep(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        @Qualifier("tenantInvoiceReader") ItemStreamReader<Invoice> reader,
        @Qualifier("tenantInvoiceProcessor")
            ItemProcessor<Invoice, NormalizedInvoice> processor,
        @Qualifier("tenantInvoiceWriter") ItemWriter<NormalizedInvoice> writer) {

    return new StepBuilder("tenantWorkerStep", repository)
            .<Invoice, NormalizedInvoice>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}
```

`chunk(200)` means at most 200 invoices per chunk—**not 200 tenants or 200 workers**. `StepExecutionContext` holds the distinct tenant ID and high watermark for each partition. Resources like JDBC cursors close per reader lifecycle when the worker step finishes.

### 9.2. Resource-Bounded Executor

```java
@Bean("tenantPartitionExecutor")
ThreadPoolTaskExecutor tenantPartitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setThreadNamePrefix("tenant-partition-");
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(16);
    return executor;
}
```

This creates a pool of **4 workers max**, with 16 queued tasks. It does **not guarantee** accepting an unbounded number of partitions: if the manager tries to submit hundreds of tasks almost instantaneously, the queue/pool can fill up and throw `TaskRejectedException`. Use an 8–12 partition manifest to test the sample; in production with thousands of tenants, design **grouping or a partition handler with bounded dispatch** per your framework version instead of simply setting a massive queue.

### 9.3. Manager Step

```java
@Bean("tenantManagerStep")
Step tenantManagerStep(
        JobRepository repository,
        @Qualifier("tenantWorkerStep") Step worker,
        @Qualifier("tenantPartitioner") Partitioner partitioner,
        @Qualifier("tenantPartitionExecutor") TaskExecutor executor) {

    return new StepBuilder("tenantManagerStep", repository)
            .partitioner(worker.getName(), partitioner)
            .step(worker)
            .gridSize(4)
            .taskExecutor(executor)
            .build();
}
```

`gridSize(4)` is a hint passed to the partitioner; `TenantPartitioner` in section 6 ignores the hint and creates partitions from the manifest. With 12 entries, 12 partitions are created, while the fixed 4-worker executor runs at most four tasks from **this pool** simultaneously.

**Version note:** examples using `chunk(200, transactionManager)` apply to Spring Batch 5.x. Spring Batch 6.x changed builder APIs and multi-threaded step models; verify against your dependency version when applying. The core `Partitioner → StepExecutionContext → worker step` mechanism stays the same.

## 10. Large Tenants, Small Tenants, and the Skew Problem

### 10.1. One Tenant Can Dictate Total Job Duration

Suppose 100 tenants total 20 million invoices:

| Tenant group | Tenant count | Invoices/tenant (hypothetical) | Total |
| --- | ---: | ---: | ---: |
| Small | 90 | 10,000 | 900,000 |
| Medium | 9 | 900,000 | 8,100,000 |
| Very large | 1 | 11,000,000 | 11,000,000 |
| **Total** | **100** | — | **20,000,000** |

If each tenant is one partition, the other 99 partitions finish early, yet the largest partition still has to read and process **11 million invoices**. Increasing the thread pool from 8 to 32 will not make that single giant partition finish any faster.

### 10.2. Splitting a Large Tenant into Independent Ranges

For example, tenant `t-big` is split by locked ID bounds:

```text
partitionName = "tenant-big-range-0001"
tenantId      = "t-big"
startId       = 0          (exclusive)
endId         = 500000     (inclusive)

partitionName = "tenant-big-range-0002"
tenantId      = "t-big"
startId       = 500000     (exclusive)
endId         = 1000000    (inclusive)
```

The worker executes:

```sql
SELECT invoice_id, tenant_id, amount
FROM invoice
WHERE tenant_id = :tenantId
  AND invoice_id > :startId
  AND invoice_id <= :endId
ORDER BY invoice_id;
```

Correctness depends on **non-overlapping, gap-free** intervals across the target record domain and a snapshot-frozen input. Never fetch a fresh `MAX(invoice_id)` on each restart and regenerate different ranges that cause old partition names to point to new slices.

If the business requires processing transactions **in strict order within each tenant** (such as sequential balance updates), you must not split one tenant into arbitrary parallel ranges. You can only parallelize **across tenants**, or partition by a finer sub-key (account/order) when ordering constraints are per sub-key and independence is proven.

### 10.3. Grouping Small Tenants

With 50,000 tiny tenants, one `StepExecution` per tenant can cost more than the business processing itself. You can create one partition for **a group of tenants**, and have the worker process each tenant in a deterministic order from the manifest.

Exercise caution:

- When switching between two tenants, **never reuse un-reset tenant-specific transaction, session, or reader state**.
- Never run a single SQL query over the whole group while omitting tenant predicates or permission checks.
- Maintain per-member checkpoints or a cleanly defined restartable group cursor; `saveState(false)` is not an automatic fix.
- Never pack tenants with differing isolation, data residency, or SLA requirements into the same process/credential if policy forbids it.
- Keep group-to-tenant mappings immutable across restarts.

### 10.4. Fairness and Quotas

Tenant-based partitioning can let a large tenant monopolize workers/DB pools, starving small tenants. Measure:

- **Per-tenant duration**, input size, throughput, timeouts, and retries.
- Concurrent partitions of a giant tenant; cap them so one tenant cannot occupy every worker.
- **Tenant-level** DB/API quotas alongside global application quotas.
- Scheduling/prioritization options for smaller tenants without breaking business deadlines.

If you need a **global per-tenant** concurrency limit across multiple pods, a local `maxPoolSize` is insufficient; use a shared coordinator/quota or a guaranteed fair-dispatch strategy.

## 11. Thread Safety and Tenant Context Inside Workers

With partitioning, each partition owns a separate `StepExecution`, yet singleton beans can still execute across multiple worker threads.

| Component | Safe design |
| --- | --- |
| `@StepScope` reader | One instance per StepExecution; keeps tenant/range/checkpoint isolated |
| Processor | Stateless or isolated state; verifies input tenant |
| Writer | Enforces tenant + entity key; never shares mutable `Connection` or `EntityManager` |
| `ExecutionContext` | Per-partition data; never use as a global mutable map |
| `DataSource` | Thread-safe pool; routes tenant before connection acquisition, resets after transaction |
| `TaskExecutor` | Bounded threads/queue, monitor saturation; never mistake pool size for global quota |
| JobRepository | Persists worker StepExecution state and checkpoints; protect metadata access |

### 11.1. ThreadLocal: Risk of Tenant Leakage on Thread Reuse

If the application uses a `ThreadLocal`-backed `TenantContextHolder`:

```java
TenantContextHolder.setTenant(tenantId);
try {
    // Execute work once tenant context is established.
    // Avoid acquiring Connection/EntityManager before setting context.
    doTenantWork();
} finally {
    TenantContextHolder.clear();
}
```

This is a **conceptual pattern**, not drop-in code for chunk transactions. If tenant context is set inside a processor **after a transaction/connection has already been opened**, routing can select the wrong tenant. Never assume Spring `@StepScope` propagates `ThreadLocal` across executors automatically. For worker steps, use an integration point that sets context **before the first connection is acquired**, guarantees `finally` cleanup on exceptions/stops/retries, and test thoroughly under thread pool reuse.

### 11.2. Adding Defense-in-Depth with Row-Level Security

With a PostgreSQL shared schema, **Row-Level Security (RLS)** provides an additional layer of defense. Conceptual example (use only when DBAs have designed policies, roles, and transaction contexts properly):

```sql
ALTER TABLE invoice ENABLE ROW LEVEL SECURITY;

CREATE POLICY invoice_tenant_policy
ON invoice
USING (
    tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
    tenant_id = current_setting('app.tenant_id', true)
);
```

**Implementation warnings:**

- `app.tenant_id` must be set **on the exact DB connection running the query** prior to access and be reset/transaction-scoped. Never just set a Java variable and assume the database enforces the policy.
- `SET LOCAL`/`set_config(..., true)` scopes to a transaction; a reader using its own connection might lack this setting unless configured properly. Test reader cursors, writers, listeners, and any auxiliary JDBC calls separately.
- Table owners and roles with `BYPASSRLS` can bypass policies under certain conditions. Use least-privilege DB roles, `FORCE ROW LEVEL SECURITY` where required, and review with a DBA.
- Apply RLS or access controls **to output tables as well**, not just source tables.
- Schema/database-per-tenant setups use different isolation mechanisms; do not blindly copy shared-schema RLS across every storage model.

RLS is defense-in-depth—**it does not replace** partition ownership checks, authorization, and cross-tenant guards in application code.

## 12. Retries, Restarts, and Mutating Data

### 12.1. Per-Partition Restart

Suppose the manager creates three fixed partitions:

```text
JobInstance: monthlyInvoiceJob(manifestId=manifest-2026-11)

tenantWorkerStep:tenant-0001 -> COMPLETED
tenantWorkerStep:tenant-0002 -> FAILED
tenantWorkerStep:tenant-0003 -> COMPLETED

Restarting the same JobInstance:
- tenant-0001 and tenant-0003 generally do not re-run by default.
- tenant-0002 re-runs per checkpoint/step policy.
- All partitions must still point to their original tenants/ranges.
```

Spring Batch tracks `JobExecution`/`StepExecution` in `JobRepository`, yet **does not guarantee exactly-once** for external systems outside the transaction. If a writer calls a billing API or publishes a message before metadata updates, replays can repeat side effects.

### 12.2. Crash-Point Checklist

| Failure point | Possible state | Handling |
| --- | --- | --- |
| Before opening reader | Zero items processed | Retry/restart per step state |
| After read but before commit | Chunk data may roll back | Reader checkpoint and transaction must align |
| After DB commit but before external ack | Sink already holds output; metadata/reply unclear | Idempotent writer and reconciliation; never assume "not written" |
| After calling an external non-TX API | API call may have succeeded despite job failure | Idempotency keys and business reconciliation |
| While switching schema/tenant context | Connection could retain previous context | Fail safely, reset, and verify tenant boundary before retry |
| Tenant source edited/deleted between restarts | Checkpoint may point into an altered dataset | Detect mutation; never restart blindly |

### 12.3. Preventing "One FAILED Tenant Breaks Everything"

One failing tenant does not automatically roll back results from other tenants. The manager aggregates partition outcomes to decide next steps; if business rules require an all-or-nothing batch, **publish only after all partitions complete and reconcile**.

You can isolate staged outputs by `businessBatchId + tenantId`; a publish step marks a complete data version only after every tenant succeeds. Never use an individual restart's `JobExecutionId` blindly as the data key, since a single business batch may span multiple `JobExecution`s.

If partial success is allowed by the business, define an explicit contract specifying which tenants succeeded, which failed, which snapshot gets published, and retry rules—never silently treat the whole Job as `COMPLETED`.

## 13. Benchmarking and Choosing Worker Count

Consider a job processing **20 million invoices** across 100 tenants. A single-threaded baseline takes **240 minutes**. Hypothetical benchmark table:

| Local workers | Total time | Approx. throughput | Notes |
| ---: | ---: | ---: | --- |
| 1 | 240 minutes | ~1,389 invoices/s | Baseline |
| 2 | 145 minutes | ~2,299 invoices/s | Clear reduction |
| 4 | 92 minutes | ~3,623 invoices/s | DB still has headroom |
| 8 | 78 minutes | ~4,274 invoices/s | Giant tenant becomes the critical path |
| 16 | 85 minutes | ~3,922 invoices/s | Lock/GC/DB contention climbs |

**These numbers are purely for learning how to read benchmarks**, not measured Spring Batch results. With one giant tenant, speed stops scaling linearly even while other workers sit idle.

### Benchmarking Workflow

1. Freeze **a manifest and representative dataset**; record per-tenant baseline times and unique record counts.
2. Bucket tenants by size/duration, spotting heavy hitters and tenants with special SLAs.
3. Test pools `2 → 4 → 8` with constant chunk size, queries, transactions, and DB pool; vary one parameter at a time.
4. Measure throughput, `StepExecution` duration, read/write/skip/retry counts, CPU/GC, DB lock waits, pending connections, and API latency.
5. Run alongside scheduled load or live tenant API traffic to surface resource contention.
6. Test a giant tenant failing and restarting, a small tenant with bad data, and killing a worker right after commit.
7. Verify **unique invoice counts per tenant**, not just the job-wide total.
8. Pick a concurrency level that meets the deadline with headroom, then decide whether to split giant tenants into ranges or adopt remote partitioning.

### Observability Metrics to Have

| Metric | Meaning |
| --- | --- |
| `tenant_partition_duration_seconds` | Spots overly slow tenants/ranges |
| `tenant_partition_records_total` | Tracks partition record counts for reconciliation |
| `tenant_partition_retry_total` | Monitors recurring errors per tenant |
| `partition_executor_active_threads` | Verifies local concurrency |
| `partition_executor_queue_depth` | Detects backlogs or saturation |
| `batch_step_commit/rollback/skip` | Analyzes fault tolerance behavior |
| `db_connections_pending` | Shows if the DB pool is exhausted |
| `tenant_isolation_violation_total` | Alerts on cross-tenant or manifest mismatches |

These metric names **are suggestions only**. Never emit tens of thousands of tenant IDs as long-lived Prometheus labels if that causes cardinality explosion or data exposure; use size buckets in metrics and store specific tenant/partition IDs in access-controlled logs.

## 14. Local vs. Remote Tenant Partitioning

| Criterion | Local partitioning | Remote partitioning |
| --- | --- | --- |
| Worker scope | Same JVM, multiple threads | Multiple processes/pods/nodes |
| Data splitting | `Partitioner` creates tenant/range contexts | Same principle, with contexts distributed over middleware |
| Tenant access | Local datasource/SQL | Workers need proper network/DB/secret access |
| Concurrency limits | Local executor/pool and DB | Worker replicas, broker, per-tenant/cluster quotas |
| Recovery | StepExecution/checkpoints | Adds broker failures, reply/timeouts, and worker crashes |
| Security | Thread isolation and DB authorization | Adds service identity, broker ACLs, TLS, tenant routing |
| Observability | Single-app logs/metrics | Correlating job/partition/worker across nodes |

**Remote does not automatically guarantee isolation.** A worker on pod B still must validate tenant IDs, open the right datasource, run with least privilege, and write using the composite tenant key. Avoid passing DB passwords or tokens inside partition contexts/messages; workers should use workload identity or a secret manager.

If a giant tenant lives on a slow DB, adding pods may simply worsen DB connection contention. Before scaling remotely, pinpoint CPU, I/O, network, and database bottlenecks, and account for operational costs of brokers, JobRepository, and retries.

## 15. Real-World Scenario: Billing 600 Tenants

An enterprise platform must generate monthly invoices for **600 tenants within 60 minutes**. The sequential baseline takes 165 minutes. There are 10 especially large tenants and 590 small or medium tenants.

### Proposed Design

1. At period start, build a manifest containing `businessBatchId`, the list of 600 eligible tenants, and a data snapshot. Pin source cutoffs/versions where possible.
2. Assign one partition per medium tenant, and group tiny tenants if JobRepository overhead is significant. For the 10 large tenants, consider splitting by invoice ID ranges only where business logic is independent.
3. Build `tenantWorkerStep` with a `@StepScope` reader; SQL enforces `tenant_id = ?` and the assigned range.
4. Processor checks the tenant invariant; writer upserts with `PRIMARY KEY(tenant_id, invoice_id)`.
5. Start testing with a 4-worker executor, bounded queue/dispatch, and watch connections and DB locks. Do not assume `gridSize(4)` creates exactly four partitions.
6. When a tenant fails, preserve completed tenants' state. Fix the root cause, restart **the same `JobInstance`**, and reconcile the failed partition.
7. Publish the monthly snapshot only after all 600 tenants complete or under an approved partial-success policy.
8. Test cross-tenant leakage explicitly: inject a disallowed `tenantId`, test tenant context switching across reused threads, and test identical invoice IDs belonging to two tenants.

**Tuning trade-off:** an 8-worker pool might cut time from 70 to 58 minutes while sharply raising DB pending connections. With a 60-minute SLA, evaluate variance and headroom too; the right choice is not simply "58 is faster than 70," but reproducible stability under peak load.

## 16. Common Mistakes

| Misconception | Accurate fact |
| --- | --- |
| "`gridSize(8)` means the manager creates only eight tenant partitions." | The Partitioner decides; `gridSize` is a hint, not a hard quota. |
| "`@StepScope` automatically authenticates tenants." | It binds context per StepExecution and performs no authorization. |
| "Once the reader filters by tenant, the writer needs no tenant predicate/key." | False; sinks and all updates/deletes must also enforce tenant boundaries. |
| "`invoice_id` is always globally unique across the SaaS." | It may only be unique per tenant; use a composite key. |
| "One tenant per partition is always optimal." | Large tenants cause skew; tiny tenants create metadata overhead. |
| "Splitting a large tenant into four ranges is always safe." | Not if ordering dependencies exist or range bounds are unstable. |
| "Renaming partitions between restarts is harmless." | Can misalign checkpoints or make Spring Batch treat them as new partitions. |
| "A watermark ID guarantees an immutable snapshot." | Not if older records are updated or deleted. |
| "`ThreadLocal` tenant context automatically propagates to executor workers." | Not automatically; set and clean up explicitly at worker boundaries. |
| "Setting `maxPoolSize=8` caps tenant API calls across all pods." | It only caps workers in that local pool, not cluster-wide. |
| "A DB transaction rollback undoes an HTTP payment call." | No; external side effects require idempotency/compensation. |
| "JobRepository guarantees per-tenant exactly-once processing." | Not end-to-end; requires idempotent writers and reconciliation. |
| "Just put tenant ID in metric labels." | Many tenants cause high cardinality and data-exposure risks. |

## 17. Self-Check Questions

**Question 1.** There are 1,000 tenants, `TenantPartitioner` from section 6 emits one entry/tenant, and `gridSize(4)` is set. How many partitions are created?

*Hint:* 1,000 partitions; `gridSize` does not force reducing the entries. A 4-worker executor simply runs at most four local tasks at a time unless configured otherwise.

**Question 2.** One giant tenant holds 70% of the data. Will scaling workers from 8 to 32 definitely reduce runtime?

*Hint:* No; that tenant remains a single partition and the critical path. Consider splitting it into independent ranges or optimizing that tenant's pipeline.

**Question 3.** The reader query already has `WHERE tenant_id = ?`. Is an `UPDATE` statement with only `WHERE invoice_id = ?` safe?

*Hint:* No, if invoice IDs can collide across tenants. Include `tenant_id` in the predicate plus database-side isolation.

**Question 4.** A restarted partition re-reads an invoice with ID below the high watermark whose `amount` was modified. Why can this produce wrong results?

*Hint:* A high watermark does not freeze older values; use an immutable/versioned snapshot or controlled change-tracking strategy.

**Question 5.** Why might calling `TenantContextHolder.setTenant(...)` inside the processor be too late for a routing datasource?

*Hint:* The transaction/DB connection may already have been acquired before the processor runs; context must be set prior to datasource/connection selection and cleaned up afterward.

**Question 6.** Tenants A and B both have `invoice_id=1001`. Is `PRIMARY KEY(invoice_id)` on the output table valid?

*Hint:* No in a shared-schema DB; you need a composite key with tenant and invoice ID, or a proven globally unique identifier.

## 18. Production Checklist

- [ ] Every tenant/range has clear ownership and non-overlapping data bounds.
- [ ] Manifest is immutable, `partitionName`s are stable, and identifying `JobParameters` stay unchanged on restart.
- [ ] Snapshot/version/cutoff handles source updates and deletions appropriately.
- [ ] Tenant IDs come from an access-controlled registry/manifest, never unvalidated client values.
- [ ] Reader filters tenant in the DB; processor verifies boundary; writer uses tenant key/predicate.
- [ ] Zero secrets/PII in `ExecutionContext`, partition names, logs, or metrics.
- [ ] `@StepScope` isolates readers per StepExecution; shared beans are never assumed thread-safe without proof.
- [ ] Tenant routing is set before DB connection acquisition and reset cleanly afterward, even on errors.
- [ ] Appropriate RLS/DB permissions configured when using shared schemas for defense-in-depth.
- [ ] Skew mitigation for giant tenants; grouping for tiny tenants where appropriate.
- [ ] Executors/dispatch bounded; total concurrency accounted for across jobs, pods, and pools.
- [ ] Tested reader checkpoints, idempotent writers, APIs/outboxes, and retries/restarts.
- [ ] Benchmarked per-tenant duration, CPU/DB/API, lock waits, and unique record counts.
- [ ] Tested intentionally injected tenant-isolation violations and thread-pool reuse.
- [ ] Publish only when all partitions satisfy business criteria; runbook exists for partial success.

## References

- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): `Partitioner`, `PartitionHandler`, `StepExecution`, and worker scaling.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): configuring local partitioning in Java.
- [Spring Batch — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/step/late-binding.html): `@StepScope` and reading `stepExecutionContext`.
- [Spring Batch — Database ItemReaders and ItemWriters](https://docs.spring.io/spring-batch/reference/readers-and-writers/database.html): JDBC cursor/paging readers and writers.
- [Spring Batch — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): `ExecutionContext`, checkpoints, and restarts.
- [Spring Framework API — AbstractRoutingDataSource](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/jdbc/datasource/lookup/AbstractRoutingDataSource.html): routing datasources via lookup keys.
- [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html): RLS, `USING`/`WITH CHECK`, and bypass privileges.
- [PostgreSQL — INSERT and ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): UPSERT with the right business key.

**Key takeaway:** Tenant-based partitioning delivers domain-aligned concurrency and per-tenant checkpointing, while introducing an obligation for **tenant isolation across reader → processor → writer → DB**. Partition identities must endure; large tenants need skew protection, tiny tenants need metadata-overhead control, and retries/restarts must pair with snapshots and idempotency. Only add workers once bottlenecks are measured and cross-tenant execution is impossible.
