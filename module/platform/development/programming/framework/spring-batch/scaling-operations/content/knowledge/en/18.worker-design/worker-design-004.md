# Workers Process Only Their Assigned Scope in Spring Batch

## 1. Why Is Data Boundary an Enforceable Contract?

When running Spring Batch across multiple threads, processes, or machines, **a worker must never unilaterally expand the portion of data it processes**. The manager can distribute work by ID range, tenant, file, time window, or chunk message. Each worker must execute strictly within its **assigned scope**, record results for that scope, and never proactively pull additional data outside the contract.

For example, suppose a job processes 10 million orders split into four ID partitions. Worker A is assigned `[1, 2_500_001)`. If A runs `WHERE id >= 1` and forgets the upper bound, A will also read data belonging to B, C, and D. The system might still run fast and every `StepExecution` might report `COMPLETED`, yet records could be updated multiple times, deadlock, trigger duplicate notifications, or skew aggregations.

This lesson belongs to the **Worker Design** chapter in the `SPRING_BATCH_SCALING_OPERATIONS` module. The module's goal is to scale Spring Batch for large workloads using multi-threaded steps, parallel steps, partitioning, and distributed processing models—while measuring bottlenecks, ensuring thread safety, handling retry/restart, and operating within real resource constraints. Here, **data ownership/scope** is the foundational principle ensuring every scaling strategy preserves correctness.

After this lesson, you will know how to:

- Express a partition contract using `ExecutionContext` and distinguish it from a chunk contract via `ChunkRequest`.
- Ensure both reader **and** writer enforce the same tenant/ID/file boundaries instead of trusting manager code alone.
- Verify disjointness, full coverage, and prevent workers from scanning the entire source.
- Design fail-fast validation, least privilege, idempotency, retry/restart, and observability for concurrent workers.
- Test misconfiguration scenarios, worker crashes, mutating inputs, and duplicate side effects.

> **Example version note:** Java snippets target **Spring Batch 5.x** (specifically 5.2.x) and Java 17+. Across other major versions, packages and APIs may differ. The code illustrates worker contracts and must be integrated with your application's `JobRepository`, transaction manager, and specific database/broker infrastructure.

## 2. "Assigned Scope" Can Take Many Forms

| Scaling Approach | Work Assignment Unit | Information Worker Must Receive | Common Mistake |
| --- | --- | --- | --- |
| **ID-based local/remote partitioning** | Key range or shard | `tenantId`, `startInclusive`, `endExclusive`, snapshot/run ID | Forgetting upper bound; recalculating `MIN/MAX` locally |
| **File-based partitioning** | Single file or file group | URI/manifest ID, version/checksum, logical file ID | Worker running its own glob scan and double-processing files |
| **Time-based partitioning** | Time window | `fromInclusive`, `toExclusive`, timezone, watermark | Two windows both including the boundary timestamp |
| **Hash-based partitioning** | Bucket of a stable key | `bucketIndex`, `bucketCount`, hash version | Changing bucket count or hash function between restarts |
| **Remote chunking** | `ChunkRequest<T>` containing manager-read items | Chunk payload, request identity/correlation | Worker reading extra items outside the request |
| **Dynamic work queue** (custom design) | Atomically claimed logical task | Task ID, lease/owner, claim status | Multiple workers running `SELECT status='NEW'` without claiming |

There is no single representation for all worker types. What is universal is that **the manager or authorized dispatcher determines the work**, and the worker executes strictly that unit. In remote partitioning, scope is typically passed via `StepExecutionContext`. In remote chunking, the item list already lives inside `ChunkRequest`; workers should not invent additional ID partitions unless explicitly part of the business design.

### Visualizing the Manager–Worker Relationship

```mermaid
flowchart TD
    J["Job / Manager"] --> P["Partitioner or request dispatcher"]
    P --> C0["ExecutionContext: tenant=7, IDs [1, 2501)"]
    P --> C1["ExecutionContext: tenant=7, IDs [2501, 5001)"]
    P --> C2["ExecutionContext: tenant=7, IDs [5001, 7501)"]
    P --> C3["ExecutionContext: tenant=7, IDs [7501, 10001)"]
    C0 --> W0["Worker 0: scoped reader + guarded writer"]
    C1 --> W1["Worker 1: scoped reader + guarded writer"]
    C2 --> W2["Worker 2: scoped reader + guarded writer"]
    C3 --> W3["Worker 3: scoped reader + guarded writer"]
    W0 --> A["Outputs + StepExecution/metrics"]
    W1 --> A
    W2 --> A
    W3 --> A
```

This diagram depicts **partitioning**. In remote chunking, the manager reads items and sends chunks to workers over middleware, so individual workers do not run `ItemReader`s over ID ranges.

## 3. Three Invariants to Guarantee

Let `D` be the dataset to process for a job run, and `P_i` be the dataset assigned to worker/partition `i`.

**One — Disjointness:**

\[
\forall i \neq j:\quad P_i \cap P_j = \varnothing
\]

**Two — Full coverage:**

\[
\bigcup_{i=0}^{n-1} P_i=D
\]

**Three — Worker confinement:** let `R_i` be the set of items worker `i` actually pulls for processing.

\[
R_i \subseteq P_i
\]

These invariants operate independently at two layers:

- **Manager/partitioner:** produces a non-overlapping, fully covering plan.
- **Worker:** executes strictly within its slice; never invokes queries, APIs, or writers beyond `P_i`.

Even if the manager partitions accurately, a worker using a wrong predicate can still violate the third invariant. Conversely, if every worker obeys its scope but the manager omits a range, the job still fails to cover `D`.

For **remote chunking**, a logical item can be redelivered by the broker in a new request or the same request after an error. In that setting, the invariants describe **intended assignment** rather than proving each item executes physically only once. Idempotency is still required to govern business effects under redelivery.

### 3.1. Half-Open Interval Rule

For integer IDs, consistently use `[startInclusive, endExclusive)`:

```sql
SELECT id, tenant_id, amount
FROM orders
WHERE tenant_id = :tenantId
  AND id >= :startInclusive
  AND id < :endExclusive
ORDER BY id;
```

Adjacent ranges `[1, 2501)` and `[2501, 5001)` **never overlap at ID 2501**: the first excludes 2501 while the second includes it. By contrast, using `BETWEEN 1 AND 2500` and `BETWEEN 2500 AND 5000` reads ID 2500 twice because `BETWEEN` is inclusive on both ends.

Beyond numeric ranges, `tenant_id` is also part of the scope. A worker authorized for tenant 7 must never read orders with matching IDs belonging to tenant 8 just because `start/end` values match.

### 3.2. Correct Boundaries Must Bind to a Stable Input Set

A partition may keep `[1, 2501)` constant while the underlying rows shift if records are continuously inserted, deleted, or updated. For restartable and reconcilable results, establish an appropriate **snapshot, watermark, manifest, or batch run ID**. Pinning `MIN/MAX` once only fixes *key bounds*; it does not automatically create a consistent snapshot of rows inside the range.

## 4. Designing a Minimal `ExecutionContext` Contract

For range- and tenant-based partitions, each worker `StepExecution` receives an explicit parameter set:

```yaml
partitionName: partition0003
tenantId: 7
startInclusive: 7501
endExclusive: 10001
manifestVersion: v1
```

This is an **illustrative contract representation**, not a file Spring Batch reads automatically. In practice, the `Partitioner` populates `ExecutionContext` via `putLong`/`putString`, and `partitionName` is the key in the partition map.

| Field | Mandatory or Purpose-Dependent? | Rule |
| --- | --- | --- |
| `tenantId` | Mandatory for multi-tenant sources | Must be enforced in every read/write query |
| `startInclusive` | Mandatory for ranges | Non-null; explicit numeric type convention |
| `endExclusive` | Mandatory for ranges | Must exceed start; never alter bounds if reader finishes early |
| `partitionName` | Must remain stable across restarts | Name must map to the exact same scope within a `JobInstance` |
| `manifestVersion`/`snapshotId` | Critical when inputs mutate | Identifies the pinned dataset; worker never recomputes it |
| `scopeChecksum` or signed/verified plan | Depends on sensitivity | Detects parameters tampered with or mismatched against the plan |

Values must be **complete, valid, and verifiable** before the worker opens resources. If `endExclusive` is missing, never default to `Long.MAX_VALUE` or fall back to `SELECT *`, which silently widens the scope.

### 4.1. A `Partitioner` Generating Contiguous Ranges

Example `Partitioner` creating half-open ID intervals for a tenant. The input domain must be **pinned prior to partitioning**:

```java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class TenantRangePartitioner implements Partitioner {
    private final long tenantId;
    private final long startInclusive;
    private final long endExclusive;

    public TenantRangePartitioner(long tenantId,
                                  long startInclusive,
                                  long endExclusive) {
        if (tenantId <= 0 || endExclusive <= startInclusive) {
            throw new IllegalArgumentException("Invalid partition domain");
        }
        Math.subtractExact(endExclusive, startInclusive);
        this.tenantId = tenantId;
        this.startInclusive = startInclusive;
        this.endExclusive = endExclusive;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        long total = endExclusive - startInclusive;
        int count = (int) Math.min(total, (long) gridSize);
        long size = total / count;
        long remainder = total % count;
        long cursor = startInclusive;

        Map<String, ExecutionContext> contexts = new LinkedHashMap<>();
        for (int i = 0; i < count; i++) {
            long next = Math.addExact(
                    cursor, size + (i < remainder ? 1 : 0));
            ExecutionContext context = new ExecutionContext();
            context.putLong("tenantId", tenantId);
            context.putLong("startInclusive", cursor);
            context.putLong("endExclusive", next);
            context.putString("manifestVersion", "v1");
            contexts.put(String.format("partition%04d", i), context);
            cursor = next;
        }

        if (cursor != endExclusive) {
            throw new IllegalStateException("Partition coverage mismatch");
        }
        return contexts;
    }
}
```

**Example limitations:** this class requires a **non-empty** domain whose width fits in `long`; empty domains require dedicated handling in the management step. `manifestVersion="v1"` is purely illustrative; production must use a real ID/version bound to the pinned input set rather than hard-coding a dummy label.

The algorithm advances a single `cursor` variable for both the upper bound of one partition and the lower bound of the next, reducing overlap risk. It divides the **numeric key space**, which does not guarantee equal record counts if IDs are sparse or skewed.

### 4.2. Manager Decides Inputs; Workers Never Recalculate

An anti-pattern is having a worker receive `partitionIndex=3`, run `SELECT MIN(id), MAX(id)` itself, and divide by the number of online workers. If workers observe different snapshots, or if `gridSize` changes between initial run and restart, the same partition name can bind to a completely different data slice.

Instead:

1. The manager builds the plan from **one stable snapshot/manifest**.
2. `Partitioner` returns `partitionName → ExecutionContext` deterministically.
3. Workers read exact parameters from `StepExecutionContext` and can cross-check against a durable manifest.
4. If parameters are inconsistent, the worker **fails fast** instead of scanning the source to “self-heal.”
5. The plan and partition-name mapping must stay compatible across restarts of the same `JobInstance`.

## 5. Workers Must Enforce Scope in Both Reader and Writer

Constraining only the `ItemReader` is **not enough**. A processor might emit extra objects, a mapping bug might alter `tenantId`, or a writer might execute an overly broad SQL update. Apply defense in depth:

1. **Validate input context**: reject missing tenant or invalid ID bounds.
2. **Scoped reader**: SQL includes all scope-defining columns (tenant, lower bound, upper bound, timestamp/snapshot if applicable).
3. **Item-level guard**: before any side effect, verify each item still lies within scope.
4. **Scoped writer**: `WHERE`/partition predicates on update statements also enforce boundaries, never relying solely on the `ItemReader`.
5. **Database constraints/permissions**: unique keys, row-level security, or least-privilege DB accounts where business rules require. Application checks do not replace DB permissions.

### 5.1. Worker Step Example Using `StepExecutionContext`

Assume the schema:

```sql
CREATE TABLE orders (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    amount DECIMAL(18, 2) NOT NULL,
    processed BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (tenant_id, id)
);
```

Here the business key is **`(tenant_id, id)`**, not `id` alone. The worker is permitted to update rows within `AssignedScope(tenantId, start, end)`. Spring Batch 5.2 Java example:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;

record OrderRow(long id, long tenantId, BigDecimal amount) {}

record AssignedScope(long tenantId,
                     long startInclusive,
                     long endExclusive) {
    AssignedScope {
        if (tenantId <= 0 || endExclusive <= startInclusive) {
            throw new IllegalArgumentException("Invalid worker scope");
        }
    }

    boolean contains(OrderRow item) {
        return item.tenantId() == tenantId
                && item.id() >= startInclusive
                && item.id() < endExclusive;
    }
}

@Configuration
public class ScopedWorkerConfig {
    private static AssignedScope requireScope(
            Long tenantId, Long startInclusive, Long endExclusive) {
        if (tenantId == null || startInclusive == null || endExclusive == null) {
            throw new IllegalArgumentException("Missing partition bounds");
        }
        return new AssignedScope(tenantId, startInclusive, endExclusive);
    }

    @Bean
    @StepScope
    public JdbcCursorItemReader<OrderRow> scopedOrderReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['tenantId']}") Long tenantId,
            @Value("#{stepExecutionContext['startInclusive']}") Long start,
            @Value("#{stepExecutionContext['endExclusive']}") Long end) {

        AssignedScope scope = requireScope(tenantId, start, end);
        return new JdbcCursorItemReaderBuilder<OrderRow>()
                .name("scopedOrderReader")
                .dataSource(dataSource)
                .sql("SELECT id, tenant_id, amount FROM orders "
                    + "WHERE tenant_id = ? AND id >= ? AND id < ? "
                    + "ORDER BY id")
                .preparedStatementSetter(ps -> {
                    ps.setLong(1, scope.tenantId());
                    ps.setLong(2, scope.startInclusive());
                    ps.setLong(3, scope.endExclusive());
                })
                .rowMapper((rs, rowNum) -> new OrderRow(
                        rs.getLong("id"),
                        rs.getLong("tenant_id"),
                        rs.getBigDecimal("amount")))
                .saveState(true)
                .build();
    }

    @Bean
    @StepScope
    public ItemWriter<OrderRow> scopedOrderWriter(
            JdbcTemplate jdbcTemplate,
            @Value("#{stepExecutionContext['tenantId']}") Long tenantId,
            @Value("#{stepExecutionContext['startInclusive']}") Long start,
            @Value("#{stepExecutionContext['endExclusive']}") Long end) {

        AssignedScope scope = requireScope(tenantId, start, end);

        return chunk -> {
            List<Object[]> args = new ArrayList<>();
            for (OrderRow item : chunk.getItems()) {
                if (!scope.contains(item)) {
                    throw new IllegalStateException(
                            "Item outside assigned partition: " + item.id());
                }
                args.add(new Object[] {
                        item.id(), scope.tenantId(),
                        scope.startInclusive(), scope.endExclusive()
                });
            }

            jdbcTemplate.batchUpdate(
                    "UPDATE orders SET processed = TRUE "
                    + "WHERE id = ? AND tenant_id = ? "
                    + "AND id >= ? AND id < ? "
                    + "AND processed = FALSE",
                    args);
        };
    }

    @Bean
    public Step workerStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            @Qualifier("scopedOrderReader")
            JdbcCursorItemReader<OrderRow> reader,
            @Qualifier("scopedOrderWriter") ItemWriter<OrderRow> writer) {

        return new StepBuilder("workerStep", jobRepository)
                .<OrderRow, OrderRow>chunk(100, transactionManager)
                .reader(reader)
                .writer(writer)
                .build();
    }
}
```

**Notable points in this code:**

- `@StepScope` binds the reader and writer to parameters of the **current `StepExecution`** and prevents sharing reader state across concurrently executing partitions. Do not annotate the `Step` bean itself with `@StepScope`; the step is reusable configuration, while stateful/late-bound components need the scope.
- `requireScope(...)` rejects missing parameters. **Never fall back** to a default tenant or a full-table query when context is absent.
- The reader SQL filters by `tenant_id` and `id >= start AND id < end`. `ORDER BY id` provides deterministic ordering for cursors/checkpoints.
- The writer checks **every item** and still includes tenant and range predicates in `UPDATE`. If a processor or mapper accidentally mutates an item's ID outside the scope, the writer throws an exception rather than touching another worker's partition.
- The writer sets `processed = TRUE` guarded by `processed = FALSE` to avoid mutating state twice if the same row is reprocessed. This illustrates an idempotent update, **not a sufficient guard** for monetary credits, external API calls, or non-idempotent side effects.
- `StepBuilder` uses the worker's transaction manager; writes within a chunk commit or roll back per actual transaction configuration.

**Limitations and prerequisites:** this snippet defines only the worker step, omitting the manager `PartitionStep` and remote partitioning transport. When workers run on separate machines, they must have proper connectivity to `JobRepository`/metadata infrastructure and receive manager-created `StepExecution`s per remote partitioning architecture. Broker, serialization, and `StepExecutionRequestHandler` details belong to the orchestration configuration layer.

### 5.2. Why Must the Writer Retain Scope Predicates?

Compare these two statements:

```sql
-- WRONG: writer accidentally updates every tenant sharing the same ID.
UPDATE orders SET processed = TRUE WHERE id = :id;

-- RIGHT: constrain by both the tenant key and the assigned range.
UPDATE orders SET processed = TRUE
WHERE tenant_id = :tenantId
  AND id = :id
  AND id >= :startInclusive
  AND id < :endExclusive
  AND processed = FALSE;
```

In a schema with `PRIMARY KEY (tenant_id, id)`, the same `id` can exist across multiple tenants. The first writer could update another tenant's data even if the reader filtered properly. Adding scope predicates in the writer acts as **defense in depth**, not a substitute for database-level checks and constraints.

**Never use `UPDATE ... WHERE id BETWEEN start AND end` when partitions use `[start, end)`:** `BETWEEN` is inclusive at both endpoints and can double-write at the upper boundary.

### 5.3. Guarding When a Processor Transforms Data

In the example above, the processor is a pass-through. If a processor emits a different output object—say `OrderCommand(targetOrderId, targetTenantId, amount)`—the writer must validate the **output keys** against the scope, not just the input item. A valid input item transformed to target another tenant is still a scope violation unless an explicit cross-tenant contract permits it.

Some tasks update multiple records (such as an order header and its line items). Clearly define the **unit of ownership**: updating an entire aggregate under the same key/tenant may be valid, whereas updating aggregates belonging to another partition requires coordination or repartitioning. Never silently widen scope merely because a SQL join returns extra rows.

## 6. File-Processing Workers: A Resource with Explicit Identity

In file partitioning, the “assigned scope” is typically a single URI or list of URIs drawn from a **pinned manifest**. A worker should never receive a directory glob and run `Files.walk` to discover *whatever* new files exist at startup.

A typical context:

```yaml
partitionName: file0007
manifestId: import-2026-11-26-v3
resourceUri: s3://batch-input/orders/part-007.csv
resourceVersion: 3Lg5-example-etag
expectedSha256: e1e6-example-checksum
```

This is an **illustrative manifest**; the version and checksum strings are placeholders. The worker must:

1. Verify `manifestId` exists and that this partition actually owns the assigned `resourceUri`.
2. Check that the URI resides inside an allowed storage prefix; defend against path traversal and aliases/symlinks that cause duplicate reads or privilege escalation.
3. Where supported, validate object version/ETag/checksum, byte size, or record count before reading; note that an ETag is not always a file's SHA-256 hash.
4. Read only the pinned file/version. Never pick up new files dropped into the directory after the manager built the plan.
5. Write outputs keyed by **partition name or logical file ID** so multiple workers never write unsynchronized to the same output file.

If the same business key appears in two different files, “each worker reads one file” **does not guarantee** logical records won't be double-processed. Define ownership by logical record key, manifest deduplication, or idempotent writers as required.

### 6.1. Be Careful Splitting Large Files by Byte Offset

For CSV/JSONL, never arbitrarily split a file at byte `500_000_000` and start reading lines there if the offset can land mid-UTF-8 character, mid-record, or inside a quoted multiline CSV field. If splitting one large file into segments, define an algorithm that **snaps to true record boundaries** and prove every record belongs to exactly one segment.

A worker receiving `startOffset/endOffset` may decode only within its approved segment bounds; never “read on until EOF” past the segment end. When a small *lookahead* read is needed to detect a line boundary, separate **technical bytes read** from **authority to process/commit records**, ensuring each record has a single owner.

## 7. Time-Window and Hash-Based Workers

### 7.1. Time Windows: Shared Timezone, Open Upper Bound

When partitioning by time, use `[fromInclusive, toExclusive)` consistently:

```sql
SELECT event_id, event_time
FROM events
WHERE tenant_id = :tenantId
  AND event_time >= :fromInclusive
  AND event_time < :toExclusive
ORDER BY event_time, event_id;
```

Given `[2026-11-26T00:00Z, 2026-11-27T00:00Z)` and `[2026-11-27T00:00Z, 2026-11-28T00:00Z)`, an event at exactly `2026-11-27T00:00Z` belongs to the second window. Never use `event_time <= :toInclusive` on both windows.

Prefer **Instant/UTC** or an explicit timezone definition, and avoid `23:59:59.999` cutoffs since DB columns may store microsecond or nanosecond precision. For sources with late-arriving events, define watermarks and backfill runs—never let workers unilaterally widen their windows to “catch up” on late arrivals without a plan.

### 7.2. Hash Partitions: Never Change Bucket Count Locally

If the manager assigns `bucket = floorMod(stableHash(key), bucketCount)`, workers must use the **exact same hash function version** and `bucketCount`:

```java
int ownerBucket(long recordId, int bucketCount) {
    if (bucketCount <= 0) {
        throw new IllegalArgumentException("Invalid bucketCount");
    }
    return Math.floorMod(Long.hashCode(recordId), bucketCount);
}
```

Never let individual workers compute `bucketCount` from the count of currently running instances. Scaling from four to six instances would change `bucketCount`, shifting ownership of many records and causing duplicates or gaps across restarts or while older workers remain active. In systems needing topology changes, the manager must govern **versioned assignment plans** and controlled cutovers.

## 8. In Remote Chunking, the Scope Is the `ChunkRequest` Itself

In **remote chunking**, the manager owns the `ItemReader` and sends actual items inside `ChunkRequest<T>` over middleware. Workers are not responsible for re-scanning the source over ID ranges. The contract is straightforward:

> **A worker processes only the items inside the received `ChunkRequest`**, plus any permitted auxiliary lookups specifically for those items under business rules; never fetch extra items to “fill out” a chunk or utilize idle CPU.

Suppose a worker receives a request containing `[1001, 1002, 1003]`. Valid vs. invalid actions:

| Worker Action | Within Scope? | Reason |
| --- | --- | --- |
| Load details for IDs 1001–1003 and process them | **Yes**, if access rights are verified | Fetches auxiliary data strictly for assigned items |
| Batch-update the three IDs 1001, 1002, 1003 | **Yes** | Matches the exact item list in the request |
| Finish early and run `SELECT TOP 100 * WHERE status='NEW'` for more work | **No** | Self-assigns data outside the request; competes with manager or other workers |
| Receive duplicate request from broker redelivery and check idempotency before processing | **Yes** | Retries the same logical work under transport and contract rules |
| When request skips gaps, query from first ID to last ID and process all rows in between | **No** | Chunk contains only items selected by the manager; min/max span is not the assigned scope |
| Email all customers of a tenant just because one item for that tenant arrived | **No**, unless explicitly defined by business contract | Side effect exceeds ownership unit |

### 8.1. Do Not Confuse `ChunkRequest` with `ExecutionContext`

| Aspect | Remote Partitioning Worker | Remote Chunking Worker |
| --- | --- | --- |
| Manager sends | `StepExecution`/`ExecutionContext` describing scope | `ChunkRequest<T>` containing `Chunk<? extends T>` |
| Worker reads primary source | **Yes**, via scoped reader | Usually **no**; manager already read items |
| How scope is enforced | Reader and writer predicates, file/partition identity | Item list and request metadata, processor/writer validation/guards |
| Metadata | Worker `StepExecution` managed via partition/repository mechanics | Manager owns the step; worker returns `ChunkResponse`/contribution |
| Retry mechanism | Step/chunk restarts per `StepExecution` and transactions | Broker redelivery, handler retry/reply, and manager restart |

In Spring Batch 5.2, `ChunkRequest` carries `sequence`, `items`, `jobId` (JobInstance ID in the 5.2 API), and `StepContribution`. The worker handler receives the request, processes the chunk, and emits a `ChunkResponse`. In logs, distinguish the request ID from the broker's `JMSMessageID`; a redelivered chunk can have a brand-new transport message ID.

### 8.2. Remote Chunking Workers Can Receive Chunks Out of Order

Because multiple consumers pull from the request queue, chunks can be processed and completed in a different order than the manager dispatched them. Workers must process each request **independently based on its contents**; never assume sequence 12 arrives after sequence 11 in the same process. If business logic demands strict ordering per key (such as sequential transactions on one account), design **explicit ordering, key-based partitioning, or serialization**, rather than scaling workers and hoping the broker preserves global order.

### 8.3. Rejecting Spoofed or Stale Requests

In multi-tenant and distributed worker environments:

- Verify requests originate from authorized channels/brokers using TLS and broker ACLs.
- Validate `jobId`/run context or an allowlisted scope when stricter isolation is needed. A payload field **is not a security signature** if untrusted clients can modify it.
- Cap item counts and message sizes; reject oversized payloads or unsafe DTO deserialization.
- Validate that every item falls within the allowed tenant/operation scope before calling APIs or writers.
- Classify stale requests from completed or canceled jobs; never assume every old message lingering in a queue is still valid.

**Scope security** and **data plan correctness** are two distinct responsibilities. TLS/ACLs block unauthorized senders, but do not replace boundary validation on `ExecutionContext` or item lists.

## 9. The “Workers Pull Extra Work” Mistake and Valid Alternatives

Some teams try to “optimize” by letting workers query the database themselves after finishing a chunk:

```sql
-- Anti-pattern when the manager already created partitions or sent a ChunkRequest.
SELECT id FROM orders
WHERE processed = FALSE
ORDER BY id
LIMIT 100;
```

Two workers can observe the exact same 100 rows before either commits. Worker A, assigned `[1, 2501)`, could even pull IDs in Worker B's slice. This ceases to be static scope-based distribution and renders metadata and restarts meaningless.

There are two valid architectural paths; pick **one** and build the full contract:

1. **Static partitioning or remote chunking:** workers accept only `ExecutionContext` or `ChunkRequest`; when idle, they wait for the manager/broker to assign the next unit. Never query the source on their own.
2. **Dynamic work stealing / claim queue** (custom business architecture): data requires an **atomic claim** mechanism. Workers acquire tasks via conditional updates/locks inside a transaction with explicit lease/owner/expiry tracking so two consumers never claim the same task. Some databases support `SELECT ... FOR UPDATE SKIP LOCKED`, though exact syntax and semantics depend on DB engine and isolation level.

If you choose the second path, define **who owns each task and when leases expire**. Never mix an ad-hoc claim queue with Spring Batch manager-created partitions, or two orchestrators will both believe they are the source of truth.

### 9.1. Never Expand Scope Upon Encountering a Sparse Range

Partition `[2501, 5001)` might contain only 20 rows due to sparse IDs or tenant filters. The worker should process those 20 rows and finish—**never spill over into `[5001, 7501)` to make up 2,500 rows**. Uneven load is a partitioner/tuning concern, never a reason for a worker to break its ownership contract.

### 9.2. Never Use an Internal Queue to Secretly Share a Mutable Reader

A worker step using `JdbcCursorItemReader` holds a stateful cursor. Feeding a single singleton reader to multiple threads lets them race on cursor state and checkpoints. The safe approach is `@StepScope` for stateful readers under partitioning, or an explicitly designed and tested thread-safe reader. `@StepScope` does not absolve you from ensuring processors and writers do not misuse mutable shared state.

## 10. Retry, Restart, and Idempotency: Preserving Scope Across Attempts

### 10.1. Replaying the Same Scope Is Valid; Widening Scope Is Not

A worker may reprocess **the same assigned scope** when a chunk rolls back or the broker redelivers a request. That does not violate “process only the assigned scope” in terms of *scope*, though it can cause **duplicate business effects**. Distinguish:

- **Scope correctness:** read/written items fall strictly inside the assigned work unit.
- **Execution attempts:** the same item may be *attempted* multiple times due to retries.
- **Business exactly-once effect:** the business operation commits once (if required) via idempotency, transactions, and reconciliation.

Example:

```text
workerStep:partition0002 is assigned [5001, 7501)
Attempt 1: writes id=5001..5300 then fails at id=5301.
  -> Committed chunks may remain in the DB; the failed chunk rolls back.
Attempt 2 (restart): resumes only per checkpoint/restart policy.
  -> Must never read id < 5001 or id >= 7501.
  -> Must not produce duplicate side effects for already-committed items.
```

Exact replay behavior depends on reader checkpoints, transactions, and `StepExecution` state. **Never equate re-read counts with committed counts**: a rolled-back chunk may be re-read without any DB commit from the previous attempt.

### 10.2. Boundaries Do Not Self-Heal on Restart

In Spring Batch partitioning, partition names and `ExecutionContext` entries must preserve a **stable mapping** within the same `JobInstance`. For instance, if `partition0002` represents `[5001, 7501)`, changing `gridSize`, splitting logic, or the ID domain so it now represents `[4001, 6001)` will misalign completion metadata and checkpoints.

Before restarting:

- Use the exact same identifying `JobParameters` and input snapshot/manifest.
- Verify `partitionName → assigned scope` still matches the job's initial plan.
- Never let workers recompute boundaries from current thread counts.
- Never let a fresh directory glob substitute different files for existing partition assignments.
- If the partition plan must change, treat it as a **data-contract change** requiring a controlled migration/reconciliation plan or a new `JobInstance`.

Remote chunking has its own failure window: a worker may commit to the DB and crash before ACK/reply. The broker redelivers the same `ChunkRequest` to another worker; the new worker still processes only the assigned items, yet **idempotency** is needed to prevent applying side effects a second time.

### 10.3. Stable Idempotency Keys Tied to Logical Work

For non-idempotent operations like charging money or emitting events, avoid relying solely on `StepExecutionId` or `JMSMessageID` to mark completion—those IDs can change across retries or restarts. Use a deterministic key like `(businessBatchId, tenantId, orderId, operationType)`.

```sql
CREATE TABLE processed_operation (
    business_batch_id VARCHAR(100) NOT NULL,
    tenant_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    operation_type VARCHAR(40) NOT NULL,
    PRIMARY KEY (business_batch_id, tenant_id, order_id, operation_type)
);
```

Within the same DB transaction as the side effect, insert the uniquely constrained operation key. If the key already exists from a committed transaction, skip re-executing the business action. For external APIs outside the DB transaction, use downstream idempotency keys, a transactional outbox, or an explicit reconciliation process.

**Never automatically interpret a writer returning “0 rows updated” as full business completion.** With a `processed=TRUE` flag, it might indicate prior completion; yet if the `WHERE` clause was wrong or the row is missing, it could signal missing data. Define policies to tell those cases apart.

### 10.4. Worker Errors Must Never Be “Fixed” by Pulling Other Data

When a worker processes a partition slowly, loses DB connectivity, or hits a bad record:

- **Transient errors:** roll back and retry with bounded attempts/backoff per step or broker policy.
- **Permanent data errors:** skip in a controlled way or fail and route to DLQ/quarantine per architecture; write audit logs.
- **Invalid scope:** fail fast—never retry endlessly and never widen queries to find “other valid rows.”
- **Committed request with lost reply:** reconcile and replay idempotently; never grab arbitrary other requests from the broker.

Workers should report clear status back to the manager or orchestration layer. In remote partitioning, `StepExecution` and `JobRepository` support tracking; in remote chunking, workers return `ChunkResponse` to the manager and require coordinated ACK/request/reply configuration.

## 11. Observing Workers with the Right Signals

Do not measure only `READ_COUNT` or `WRITE_COUNT`. To prove “workers processed only their assigned scope,” capture **ownership evidence** without exposing sensitive data:

```text
jobInstanceId=501
jobExecutionId=902
stepExecutionId=1453
partitionName=partition0002
tenantId=7
startInclusive=5001
endExclusive=7501
manifestVersion=v3
workerInstance=worker-b
readCount=...
writeCount=...
scopeViolationCount=0
duplicateSuppressedCount=...
retryCount=...
```

In remote chunking, replace `partitionName/start/end` with `chunkSequence`, logical request ID, and item count, adding delivery attempt/correlation where useful. These fields are **recommended structured log fields**, not all built-in fields of `StepExecution` or `ChunkRequest`.

### 11.1. Key Metric Groups

| Metric | What Does It Reveal? |
| --- | --- |
| `scopeViolationCount` | Items falling outside the assigned tenant/range/file/manifest |
| `duplicateSuppressedCount` | Retries/redeliveries encountering already-committed operations |
| `partitionStart/End`, manifest version | Whether workers are running against the right plan and snapshot |
| `READ_COUNT`, `WRITE_COUNT` per `StepExecution` | Progress and load skew across workers |
| `readLatency`, `processLatency`, `writeLatency` | Where the worker's real bottleneck sits |
| DB lock waits/deadlocks/connection waits | Overlapping writers or concurrency exceeding DB pool |
| JMS redelivery, DLQ, pending replies | Failing workers or misrouted requests/replies |
| **Distinct** source keys and **distinct** target keys | Business-level duplicates or gaps |

In remote partitioning, worker `StepExecution` rows such as `workerStep:partition0002` typically appear in `JobRepository` metadata. In remote chunking, the manager aggregates contributions per chunk, so there is not necessarily a separate `StepExecution` row per worker or message.

### 11.2. Check Metadata, But Do Not Trust Metadata Alone

```sql
SELECT STEP_NAME, STATUS, READ_COUNT, WRITE_COUNT,
       COMMIT_COUNT, ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_NAME;
```

A `StepExecution` with status `COMPLETED` means the step finished according to Spring Batch logic—it **does not prove** every item stayed inside its true scope if reader/writer SQL had bugs. Likewise, `WRITE_COUNT` alone cannot prove external side effects did not duplicate across retries. Combine metadata checks with ownership audits, DB constraints, and data reconciliation.

## 12. Validating Plans and Actual Data

### 12.1. Fail Fast If Two Partitions Overlap

If you store run plans in a `partition_plan` table with columns `run_id, partition_name, tenant_id, start_id, end_exclusive`, you can detect overlapping pairs:

```sql
SELECT a.partition_name AS partition_a,
       b.partition_name AS partition_b,
       a.tenant_id,
       a.start_id AS a_start,
       a.end_exclusive AS a_end,
       b.start_id AS b_start,
       b.end_exclusive AS b_end
FROM partition_plan a
JOIN partition_plan b
  ON a.run_id = b.run_id
 AND a.tenant_id = b.tenant_id
 AND a.partition_name < b.partition_name
 AND a.start_id < b.end_exclusive
 AND b.start_id < a.end_exclusive
WHERE a.run_id = :runId;
```

For half-open intervals, the overlap condition is:

\[
A.start < B.end \quad\land\quad B.start < A.end
\]

The query result **must be empty** if each tenant/ID key has a single partition owner within a plan. Also verify every interval is non-empty (`start_id < end_exclusive`) and free of gaps:

```sql
SELECT tenant_id,
       partition_name,
       start_id,
       end_exclusive,
       LAG(end_exclusive) OVER (
           PARTITION BY tenant_id
           ORDER BY start_id, end_exclusive
       ) AS previous_end
FROM partition_plan
WHERE run_id = :runId
ORDER BY tenant_id, start_id, end_exclusive;
```

For each tenant, each subsequent `start_id` must **equal** `previous_end`. Also compare the first `start_id` and last `end_exclusive` against the pinned expected domain; checking only adjacent gaps misses truncated heads or tails.

These are illustrative SQL queries; `LAG` syntax, `run_id` types, and indexing depend on your database. Run validation queries **before dispatching partitions to executors**, not after side effects have occurred.

### 12.2. Reconciling Items Workers Actually Committed

With an audit log recording `run_id, partition_name, tenant_id, source_id` for **committed** items, detect out-of-scope items:

```sql
SELECT a.run_id, a.partition_name, a.tenant_id, a.source_id
FROM processing_audit a
LEFT JOIN partition_plan p
  ON p.run_id = a.run_id
 AND p.partition_name = a.partition_name
 AND p.tenant_id = a.tenant_id
WHERE a.run_id = :runId
  AND (
       p.partition_name IS NULL
       OR a.source_id < p.start_id
       OR a.source_id >= p.end_exclusive
  );
```

Expected result: **0 rows**. You can also detect records claimed by multiple partitions:

```sql
SELECT tenant_id, source_id,
       COUNT(DISTINCT partition_name) AS owner_count
FROM processing_audit
WHERE run_id = :runId
GROUP BY tenant_id, source_id
HAVING COUNT(DISTINCT partition_name) > 1;
```

If an item is **attempted** multiple times because failed transactions rolled back, an *attempt* audit table may hold multiple events without any duplicate commit. Therefore, define audit table semantics clearly: write inside the same transaction as the side effect to verify commits, or store attempts in a separate log/table with outcome classification. Never use reader invocation counts alone as proof of duplicate writes.

### 12.3. Is Coverage Accurate on Real Data?

With sparse IDs, total interval width might be 10,000 while only 8,000 rows exist. Never assert `SUM(partition_length) == SUM(READ_COUNT)`. Instead reconcile:

1. **Pinned source key set** (`D`) for the run/snapshot.
2. **Union of partition key sets** (`P_0 \cup ... \cup P_n`).
3. **Committed key set** in the target system, accounting for authorized skips and reported errors.

Comparing distinct key sets or verified hashes/checksums catches both **duplicates** and **gaps**; comparing simple row totals can be fooled when two rows are duplicated and two others are dropped.

## 13. Test Suite for Scoped Workers

### 13.1. Unit Tests for Guards and Boundaries

Test an `AssignedScope(tenantId=7, start=2501, end=5001)`:

| Item | Processed? | Reason |
| --- | --- | --- |
| `(tenant=7, id=2500)` | **No** | Below lower bound |
| `(tenant=7, id=2501)` | **Yes** | Lower bound is inclusive |
| `(tenant=7, id=5000)` | **Yes** | Last ID before upper bound |
| `(tenant=7, id=5001)` | **No** | Upper bound is exclusive |
| `(tenant=8, id=3000)` | **No** | Wrong tenant, even though ID is in range |
| `(tenant=7, id=3000)` | **Yes** | Matching tenant and in range |

Add invalid-input tests: `tenantId=null`, `start=null`, `end=null`, and `end <= start` must all be rejected. No code path should ever fall back to an unbounded query when context is missing.

### 13.2. Reader and Writer Integration Tests

Run against a test database containing two tenants with overlapping IDs, each having rows at the start, middle, and outside the range. Verify:

1. Reader returns only rows matching the assigned `tenant_id` and ID range.
2. Writer updates only rows of the assigned tenant; never touches matching IDs of the other tenant.
3. Passing an out-of-scope item directly into the writer throws an exception and rolls back the chunk transaction.
4. Test IDs exactly on the lower bound and immediately before the upper bound; verify zero off-by-one bugs.
5. Run two partition workers concurrently and verify no target row is double-committed across partitions, even when tenant IDs collide.
6. If a processor transforms output keys, test the guard at the **output**, not only at input.

In Spring Batch 5.x, run readers/writers inside an active `StepExecution` so `@StepScope` resolves context. For pure unit tests of the guard, test `AssignedScope.contains(...)` standalone without booting full Spring Batch.

### 13.3. Testing Non-Overlapping Partition Generation

A test suite for `TenantRangePartitioner` should cover:

| ID Domain | `gridSize` | Expected Outcome |
| --- | ---: | --- |
| `[1, 10001)` | 4 | Four contiguous, disjoint ranges covering 10,000 IDs |
| `[1, 11)` | 3 | Three ranges of lengths 4, 3, 3 |
| `[1, 4)` | 8 | Only three non-empty ranges |
| `[-5, 5)` | 4 | No errors crossing zero |
| `[10, 11)` | 1 | One range |
| `[10, 10)` | 4 | Fail fast or handle empty domain per manager policy |
| `[1, 100)` | 0 | Reject invalid `gridSize` |

Beyond partition count, assert `first.start == domain.start`, `last.end == domain.end`, `start < end` for all partitions, and `previous.end == next.start`. Never infer non-overlap merely from getting `gridSize` partitions.

### 13.4. Failure Injection and Restart Tests

| Test Case | Expected Behavior to Verify |
| --- | --- |
| Kill worker mid-chunk before commit | Uncommitted work rolls back; restart preserves the exact scope |
| Kill worker after commit, before ACK/reply | Replay may occur, yet idempotency prevents duplicate side effects |
| Tamper `endExclusive` on one worker to a larger value | Validator/manifest check blocks change; never writes into another partition |
| Change `gridSize` or file ordering then restart same `JobInstance` | Incompatible plan is detected; never silently swaps owners |
| Same file assigned via two alias URIs | Canonical identity/checksum or manifest validation flags duplicate |
| Worker loses access to DB/object store | Fails transparently with bounded retries; never substitutes another data source |
| Two workers claim the same dynamic task | Atomic claim/unique ownership prevents double execution |
| Wrong tenant with matching ID | Never reads/writes other tenant's data; raises scope error |
| Remote chunking worker queries source beyond request | Test detects out-of-request query as a contract violation |

Run these in test/staging against recoverable data and verify the **final data state**, not merely job status and logs.

## 14. Throughput Impact and Designing Efficient Workers

Restricting workers to their scope does not prevent scaling capacity. Once partitions are sound and workers are independent, you can still scale pools, threads, and worker instances—you just **never let a worker widen its dataset**.

### 14.1. Adding Workers Does Not Expand the Dataset

Suppose `D` holds 1 million records and the manager splits it into 20 partitions. Scaling workers from 4 to 8 allows up to **8 concurrent partitions** (depending on handler/executor/broker), without creating extra records or permitting any partition to read across boundaries.

If one partition holds 800,000 records while the other 19 hold very few, the problem is **partition-plan skew**. Fix it by redesigning distribution prior to the run using histograms, keysets, balanced ranges, or finer-grained contract partitions. Slow or idle workers should not read into another partition when metadata and restarts are not built for work stealing.

### 14.2. Measure All Three Dimensions

- **Data correctness:** zero scope violations, no overlaps/gaps, idempotency audits, zero tenant leaks.
- **Speed:** `READ_COUNT/s`, `WRITE_COUNT/s`, p95 chunk latency, per-partition duration, CPU, and disk/network.
- **Resilience:** retries/rollbacks, worker timeouts, stale requests/replies, restart duration, and manifest stability.

Monitor connection pools, DB lock waits, transaction durations, and downstream rate limits before raising concurrency. If the DB supports only 100 connections and 50 workers each request 5 connections, adding workers slows down or breaks the job. Balance `maxPoolSize`, chunk size, and worker count via benchmarks.

### 14.3. Over-Partitioning Also Has a Cost

One million partitions of just a few rows each generate massive `StepExecution` metadata, request, and transaction overhead. Conversely, two huge partitions cannot utilize 32 workers. Choose granularity based on **data volume, average item cost, processing capacity, and orchestration overhead**, while verifying owner mappings remain stable across restarts.

## 15. Pre-Production Design Checklist

- [ ] Ownership unit (tenant + key, file, range, time window, or `ChunkRequest` items) is defined as an explicit contract.
- [ ] Manager generates a plan with full coverage, zero overlaps, and ties to a verifiable snapshot/manifest.
- [ ] `Partitioner` supplies full scope in `ExecutionContext`; workers never recompute MIN/MAX or bucket counts.
- [ ] Workers fail fast on missing/invalid bounds, tenants, versions, or file identities—never falling back to full-table queries.
- [ ] `@StepScope` is applied to stateful or late-bound readers/writers per `StepExecution`.
- [ ] Reader, processor, **and writer** enforce the same tenant/partition scope; output keys are guarded when processors transform items.
- [ ] Database enforces unique constraints, access privileges, and row-level security appropriate to data sensitivity.
- [ ] For files, workers read only the assigned resource/version, block alias/symlink traversal, and verify checksums as needed.
- [ ] For remote chunking, workers process only items in `ChunkRequest` and never scan the source for more.
- [ ] Workers are stateless or thread-safe across chunks without improperly sharing mutable readers/cursors.
- [ ] Transactions, retries, skips, idempotency, and DLQ/ACK semantics are tailored to the architecture and real side effects.
- [ ] Partition names, manifests, and inputs stay stable when restarting the same `JobInstance`.
- [ ] Audits log `partitionName, tenantId, scope, sourceId` to detect out-of-scope processing and multi-owner records.
- [ ] Boundary IDs, multiple tenants, duplicate files, time windows, worker crashes, and restarts have been tested.
- [ ] Worker count, chunk size, and `gridSize` are tuned using throughput and DB load metrics, **never trading away data correctness**.

## 16. Conclusion

**Workers processing only their assigned scope** is the foundational scaling contract in Spring Batch. In partitioning, the manager determines `ExecutionContext`, and workers enforce that scope in **both reader and writer**, reject invalid parameters, and never recalculate ranges locally. In remote chunking, the scope is **the actual items inside `ChunkRequest`**; workers never pull extra work from the source.

Scope correctness and business exactly-once are **two distinct concerns**. A worker can still receive the same work unit again upon rollback or restart, requiring idempotency, transactions, and reconciliation. Only when scope is kept stable, zero overlaps/gaps are verified, and proper observability is in place does adding threads or workers yield useful throughput rather than accelerating data corruption.

### Official References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html) — partitioning and remote chunking.
- [Spring Batch Reference — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/step/late-binding.html) — `@StepScope` and `stepExecutionContext`.
- [Spring Batch 5.2 API — Partitioner](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/core/partition/support/Partitioner.html).
- [Spring Batch 5.2 API — ExecutionContext](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/item/ExecutionContext.html).
- [Spring Batch Reference — Spring Batch Integration / Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html) — remote chunking and remote partitioning.
- [Spring Batch 5.2 API — ChunkRequest](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/integration/chunk/ChunkRequest.html).
