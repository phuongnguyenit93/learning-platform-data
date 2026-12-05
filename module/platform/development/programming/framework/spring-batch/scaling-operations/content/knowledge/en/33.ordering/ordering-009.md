# Guaranteeing Order When Merging Output in Spring Batch

## 1. Problem Statement and Goals

In the **Ordering** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we learn how to scale Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed workers. Increasing concurrency shortens runtime, yet has an important consequence: **completion order no longer matches original read order**.

For example, a system receives one million transaction events and must export **a single output file in ascending `eventTime, eventId` order**. When split across 16 partitions:

- Partition 12 can finish before partition 0.
- Two chunks of the same step can commit out of read order if the step uses multiple threads.
- A broker can redeliver or deliver a chunk reply late.
- A `COMPLETED` worker may still hold an old output file while another `FAILED` worker needs restarting.
- Simply concatenating outputs in **file appearance order / worker completion order** produces a final output that violates sorting requirements.

**Lesson goal:** Define a **verifiable ordering contract**, produce and merge output in exact order across the entire `JobInstance`, control memory on large datasets, and preserve correctness across retries/restarts.

After this lesson, you will be able to:

1. Distinguish **input order**, **processing order**, **commit order**, **message delivery order**, and **published output order**.
2. Distinguish **global total order**, **per-key order**, **per-partition order**, and cases needing only an unordered result set.
3. Design a **deterministic, unique sort key**, including tie-breakers when two events share a timestamp.
4. Choose among **staging database + `ORDER BY`**, **concatenating sorted non-overlapping ranges**, **k-way merge**, or **external sort**.
5. Use a **completion barrier across all partitions** before publishing the final file.
6. Calculate memory, file-descriptor budgets, and algorithmic complexity of merge strategies.
7. Design **manifests, checksums, atomic publishing, unique business keys, and idempotency** to survive failures between file writing and updating `JobRepository`.
8. Explain why sorting within each partition, `ORDER BY` in the reader, or Kafka partition order **do not automatically create global output order**.
9. Test ordering, completeness, duplicates, data skew, late replies, restarts, and publish failures.
10. Pick an architecture aligned with business requirements and real resources.

> **Illustrative versions:** Java 17+, Spring Batch **5.2.x**, Spring Framework 6, and PostgreSQL. Code snippets are reference components for an application with a `JobRepository`, transaction manager, schema, input snapshot, and bean wiring; not a standalone runnable project. No extra `SPECIAL_NOTE` requirements apply to this lesson.

## 2. Specify Clearly What “Order” Refers To

Suppose three transactions have sort keys:

| Event | `eventTimeMicros` | `eventId` | Sort Key |
| --- | ---: | ---: | --- |
| A | 100 | 21 | (100, 21) |
| B | 100 | 22 | (100, 22) |
| C | 101 | 10 | (101, 10) |

Desired order is `A → B → C`. Under parallel processing:

```mermaid
sequenceDiagram
    participant P0 as Partition 0
    participant P1 as Partition 1
    participant DB as Business DB
    participant O as Output collector
    Note over P0,P1: A,B in P0; C in P1
    P0->>P0: process A (slow)
    P1->>DB: commit C
    P1->>O: emit C first
    P0->>DB: commit A,B
    P0->>O: emit A,B later
    Note over O: Arrival order: C,A,B — wrong global order
```

Different kinds of order:

| Concept | Where Is It Guaranteed? | Enough for Global Merge? |
| --- | --- | --- |
| **Source order** | Sorted input file or query | No, when workers run concurrently |
| **Within-partition order** | Each worker's reader/writer preserves local order | Insufficient if ranges interleave |
| **Process completion order** | Which item finishes first | Unstable under CPU/I/O variance |
| **Transaction commit order** | Which transaction commits first | Not a business sort key |
| **Broker delivery/reply order** | Which message is delivered/acked first | Does not imply committed order |
| **Global output order** | Final artifact sorted by defined key | This is the requirement of this lesson |
| **Per-key order** | Events for one account/customer follow order | May suffice for some domains without global order |

**Settle before coding:** Does the system require **global total order** or merely **per-account order**? Imposing global order when unneeded adds avoidable I/O, memory, synchronization, and publication latency.

## 3. An Unambiguous Ordering Definition

For event `e`, pick the key:

```text
sortKey(e) = (eventTimeMicros, eventId)

Compare left to right:
  1. ascending eventTimeMicros
  2. on timestamp tie, ascending eventId
```

`eventId` must be **unique** within a run's output set to establish a total order. If two records can share both `eventTimeMicros` and `eventId` yet remain distinct results, add another immutable tie-breaker such as `sourceShardId` and `sourceRecordId`.

### Why Is `ORDER BY event_time` Alone Insufficient?

If 5,000 records share a timestamp, SQL gives no stable ordering among them without secondary keys in `ORDER BY`. Two runs can produce identical content with differently ordered simultaneous records.

```sql
-- Insufficient to guarantee deterministic total order on timestamp ties.
ORDER BY event_time_micros

-- Better if event_id is unique within the run.
ORDER BY event_time_micros ASC, event_id ASC
```

### What the Contract Should Specify

- Columns in the sort; priority order; `ASC/DESC`.
- `NULLS FIRST` vs. `NULLS LAST` or disallowing nulls.
- Timezone and timestamp normalization (e.g., UTC microseconds).
- Numeric/string/collation types: lexicographic `"100"` differs from numeric `100`.
- Tie-breaker immutable across retries/restarts.
- Duplicate key handling: **fail**, deduplicate, aggregate, or version selection.
- When publication is allowed: **all partitions complete and data reconciled**.
- For streaming, **late-event/watermark** policy.

**Never use `System.currentTimeMillis()` at worker completion time as a sort key** when aiming for original event order. That value changes on retry and measures processing time rather than business event time.

## 4. Anti-Pattern: Merging in Worker Return Order

A deceptively simple implementation:

```java
// Wrong if the business requires total order.
List<Future<Path>> futures = submitAllPartitions();

for (Future<Path> future : futures) {
    Path shardOutput = future.get();
    Files.copy(shardOutput, finalOutputStream);
}
```

**Even when iterating futures in submission order**, concatenation is valid only if **shard key ranges** match global key order and **each shard is already sorted**. If shards split by `hash(account_id)`, keys across shards interleave, making `concat` wrong.

An even riskier approach:

```java
// Never append to the same file from multiple workers expecting exact order.
synchronized (sharedOutputStream) {
    writeProcessedItem(item);
}
```

`synchronized` only prevents byte interleaving between two calls inside one JVM; lock acquisition order still depends on the scheduler. It does **not** sort by `eventTimeMicros`, nor does it protect multiple worker processes across hosts.

### Why Is a Thread-Safe Writer Insufficient?

Thread safety means **not corrupting shared state**. Ordering means **emitting data in a defined happens-before order**. A writer can be thread-safe and still write `C,A,B` in the earlier example.

## 5. Choosing an Architecture by Requirement

| Requirement | Appropriate Design | Trade-Off |
| --- | --- | --- |
| Result set only; no order needed | Parallel writes to sink by unique key | Highest throughput potential |
| Ordering within each business key | Route same key to one partition/consumer, serialize per key | Must handle skew and preserve order on retry |
| Global order after job finishes | **Staging → globally ordered export** | Extra read/sort/export step |
| Global order, shards have **contiguous key ranges** | **Sort each shard → concatenate by range** | Must prove ranges are disjoint and complete |
| Global order, shards have interleaved keys | **Sort each shard → k-way merge** | Heap, file handles, and validation |
| Too many shards / oversized files | **Hierarchical external merge** or DB sort | Multiple I/O passes |
| Streaming output before all inputs arrive | Watermarks/reordering with late-data policy | Exact global order impossible under unbounded lateness |
| Output to Kafka | Per-partition/per-key guarantees, or a sequencer for global | Global sequencer caps throughput |

**Preferred rule of thumb:** If data already lands in a staging DB and you need one ordered output file, index-backed `ORDER BY` is usually easier to audit. If jobs emit file shards and you want to avoid DB materialization, use k-way merge or range concatenation after a barrier.

## 6. Strategy A: Database Staging Followed by `ORDER BY` Export

Workers run independently and **never try to write final output in commit order**. Instead, they write into a staging table with unique business keys. Once all partitions complete, one step exports globally in order.

```mermaid
flowchart TB
    J["JobInstance: orderedExportJob"] --> M["Partition manager step"]
    M --> P0["Worker 0"]
    M --> P1["Worker 1"]
    M --> P2["Worker 2"]
    P0 --> S[("Staging table<br/>unique(run_key,event_id)")]
    P1 --> S
    P2 --> S
    M --> G{"All required partitions<br/>COMPLETED?"}
    G -->|No| F["Job FAILED / STOPPED<br/>Do not publish"]
    G -->|Yes| E["Ordered export step<br/>ORDER BY event_time_micros, event_id"]
    S --> E
    E --> V["Validate count, keys, checksum"]
    V --> U["Publish immutable artifact/manifest"]
```

**Strength:** Worker commit order becomes irrelevant to final artifact order; the database enforces sorting via **an explicit `ORDER BY` query**.

### 6.1. Illustrative PostgreSQL Staging Schema

```sql
CREATE TABLE ordered_payment_stage (
    run_key           varchar(160) NOT NULL,
    event_id          bigint NOT NULL,
    event_time_micros bigint NOT NULL,
    rule_version      varchar(40) NOT NULL,
    net_amount        numeric(20,2) NOT NULL,
    payload_hash      varchar(64) NOT NULL,
    PRIMARY KEY (run_key, event_id)
);

CREATE INDEX idx_stage_run_order
    ON ordered_payment_stage
        (run_key, event_time_micros, event_id);
```

`PRIMARY KEY (run_key,event_id)` provides a unique index for idempotency. Index `(run_key,event_time_micros,event_id)` supports equality on `run_key` followed by ordered export; storage/write costs of extra indexes must be benchmarked.

**Never** create an index duplicating the PK. If writer throughput bottlenecks, a second index adds write amplification; consider external sorting post-staging or building the index at an appropriate stage.

### 6.2. Workers Write Staging Without Deciding Global Order

```sql
INSERT INTO ordered_payment_stage (
    run_key, event_id, event_time_micros,
    rule_version, net_amount, payload_hash
)
VALUES (
    :runKey, :eventId, :eventTimeMicros,
    :ruleVersion, :netAmount, :payloadHash
)
ON CONFLICT (run_key, event_id) DO NOTHING;
```

`DO NOTHING` blocks duplicate rows with the same key yet **can mask payload mismatches**. Production must verify conflicts share identical `event_time_micros`, `rule_version`, `net_amount`, and `payload_hash`, rejecting mismatches; use first-write-wins only under an explicit policy.

If duplicates are legitimate (e.g., multiple transformation versions for one payment), include `ruleVersion`/business version in the key and redefine the sort key accordingly. **Never use `JobExecutionId` as a dedup key** because it changes on restart.

### 6.3. Official Export Query

```sql
SELECT event_time_micros, event_id, net_amount
FROM ordered_payment_stage
WHERE run_key = :runKey
ORDER BY event_time_micros ASC, event_id ASC;
```

`ORDER BY` here is **the result-set ordering contract**. Even when 32 workers insert rows in arbitrary commit orders, the query returns rows in sort-key order. Relying on physical clustering or index scans without `ORDER BY` **never guarantees SQL order**.

Use a paging reader to avoid loading the entire staging table into heap.

## 7. Java 5.2: Export Reader With a Unique Sort Key

Example DTO:

```java
public record OrderedPayment(
        long eventTimeMicros,
        long eventId,
        BigDecimal netAmount) {}
```

A `JdbcPagingItemReader` using framework-managed keyset/paging:

```java
@Bean("orderedStageReader")
@StepScope
JdbcPagingItemReader<OrderedPayment> orderedStageReader(
        DataSource dataSource,
        @Value("#{jobParameters['runKey']}") String runKey) {

    Map<String, Order> sort = new LinkedHashMap<>();
    sort.put("event_time_micros", Order.ASCENDING);
    sort.put("event_id", Order.ASCENDING);

    return new JdbcPagingItemReaderBuilder<OrderedPayment>()
            .name("orderedStageReader")
            .dataSource(dataSource)
            .selectClause("""
                SELECT event_time_micros, event_id, net_amount
                """)
            .fromClause("FROM ordered_payment_stage")
            .whereClause("WHERE run_key = :runKey")
            .parameterValues(Map.of("runKey", runKey))
            .sortKeys(sort)
            .pageSize(1000)
            .rowMapper((rs, rowNum) -> new OrderedPayment(
                    rs.getLong("event_time_micros"),
                    rs.getLong("event_id"),
                    rs.getBigDecimal("net_amount")))
            .saveState(true)
            .build();
}
```

**Verify with your actual version/driver:**

- `event_id` is unique within `run_key`, so `(event_time_micros,event_id)` establishes a total order.
- `LinkedHashMap` explicitly captures priority order. If your framework/provider uses another comparator, inspect generated SQL rather than assuming from map insertion order.
- `pageSize(1000)` is items per page, **not** chunk transaction size.
- `@StepScope` creates the reader per `StepExecution`. **Do not** share this stateful reader across multiple chunk threads without verifying thread safety/checkpointing.
- `saveState(true)` enables stateful restart; keep staged inputs **immutable past the barrier**.
- `JdbcPagingItemReader` may generate different SQL from illustrative queries; inspect SQL logs and `EXPLAIN (ANALYZE, BUFFERS)`.
- If staging rows are added/edited mid-export, a restart can observe a shifted dataset. Barriers and frozen snapshots are prerequisites.

### 7.1. Writing One Ordered Output File From One Step

A sequential export worker writes to a **staging file**, never directly to a public destination. Assume `stagingOutputPath` is controlled by the work order rather than arbitrary request input:

```java
@Bean("orderedFileWriter")
@StepScope
FlatFileItemWriter<OrderedPayment> orderedFileWriter(
        @Value("#{jobParameters['stagingOutputPath']}")
        String stagingOutputPath) {

    return new FlatFileItemWriterBuilder<OrderedPayment>()
            .name("orderedFileWriter")
            .resource(new FileSystemResource(stagingOutputPath))
            .lineAggregator(row ->
                    row.eventTimeMicros() + "\t"
                    + row.eventId() + "\t"
                    + row.netAmount().toPlainString())
            .saveState(true)
            .build();
}
```

This example uses TSV without free-form strings so each record fits cleanly on **one physical line**; if strings contain tabs/newlines, escape/quote or use a standard format.

**Restart and publication warnings:**

- `FlatFileItemWriter` supports `ItemStream` state for restarts, yet **the filesystem does not participate in `JobRepository`/database transactions**. Test crashes right across flush/commit/context boundaries.
- Staging output must be **owned by a single writer step**; never let partition workers append concurrently to this file.
- Never expose incomplete files downstream. A `FAILED` `StepExecution` can leave a partial file.
- If using object storage that lacks random truncate/seek required by file writers, design multipart/staging uploads rather than wrapping object storage in a fake `FileSystemResource`.
- Keep output path/format/version fixed across restarts; changing resources between attempts breaks checkpoints.
- Validate the file path resides inside an allowed directory with sufficient disk quota.

### 7.2. Sequential Step for Ordered Export

```java
@Bean("orderedExportStep")
Step orderedExportStep(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        @Qualifier("orderedStageReader")
        ItemStreamReader<OrderedPayment> reader,
        @Qualifier("orderedFileWriter")
        ItemStreamWriter<OrderedPayment> writer) {

    return new StepBuilder("orderedExportStep", repository)
            .<OrderedPayment, OrderedPayment>
                    chunk(1000, transactionManager)
            .reader(reader)
            .writer(writer)
            .build();
}
```

No processor is needed for pure export; add a stateless processor if formatting/validation is required. **Never attach a `TaskExecutor` directly to the ordered export step** just to export faster: chunk completions may violate total order in the target file.

If ordered export becomes a bottleneck, optimize disk/format/buffering or use **sorted shard files + merge** instead of letting multiple threads write one file.

## 8. Barrier Before Merge: Never Publish While Any Partition Is `FAILED`

The manager partition step succeeds under configured policies only after required workers finish. Place ordered export/publish **after** the manager in the job flow:

```java
@Bean("orderedPaymentsJob")
Job orderedPaymentsJob(
        JobRepository repository,
        @Qualifier("partitionManagerStep") Step manager,
        @Qualifier("orderedExportStep") Step export,
        @Qualifier("publishStep") Step publish) {

    return new JobBuilder("orderedPaymentsJob", repository)
            .start(manager)
            .next(export)
            .next(publish)
            .build();
}
```

`partitionManagerStep` and `publishStep` are beans you implement. This is a **sequential job flow**: when manager is `FAILED`, export and publish **do not proceed on the normal path**; when export is `FAILED`, publish does not run either.

**Never confuse `allowStartIfComplete` with publish readiness.** If a partition finished `COMPLETED` in an earlier attempt, it normally skips on restart of the same `JobInstance`; that is safe only if its staging data/manifest still exists and passes verification.

### Right Boundaries for the Barrier

- “All futures returned” **is not enough** if a future failed and its exception was swallowed.
- “Broker request queue depth = 0” **is not enough** because unacked/in-flight/retries may remain.
- “Manager received all replies” **is not enough** without checking replies for failures or duplicates.
- “Every worker `COMPLETED` in `JobRepository`” must pair with **business output reconciliation** when non-transactional side effects exist.
- “All shard files written” must pair with checksums, counts, and a `SEALED` manifest, not merely `Files.exists`.

A publication barrier is a **business and technical condition**, not just a `join()` call.

## 9. Strategy B: Each Partition Writes Its Own File, Then Merge

When inputs are file shards or outputs are massive files, have each worker write to its own **partition-stable file**:

```text
work/
  run-2026-11-25-v1/
    partition-000.tsv
    partition-001.tsv
    partition-002.tsv
    ...
    partition-015.tsv
    manifest.json   // SEAL only after verification
```

Each worker `StepExecution` owns one exact logical shard output without sharing writers. Workers maintain stable checkpoints, file states, and versions across restarts.

**Before merging**, verify:

1. Shard list comes from an **immutable partition plan**, not arbitrary globbing.
2. Partition names are stable: `partition-000` maps to the exact same input range on restart.
3. Every shard is `COMPLETED` and its output file **is closed**.
4. File contents pass checksum, row count, min/max sort key, and schema version checks.
5. Each file is sorted under the identical comparator, or will be sorted before merging.
6. No stale worker still has permission to write/append/overwrite any shard being merged.
7. Shards achieve full coverage; duplicates/overlaps are detected per policy.

### Why Not Write the Same File Directly From Multiple Workers?

Multi-process appends to one file cause interleaving or partial writes. Even with distributed locks, **lock acquisition order does not equal business order**. A single writer guarantees ordered final output far more reliably; to parallelize, parallelize **creating sorted shards** and merge at the end.

## 10. When Is Concatenation Alone Valid?

Suppose partitioning splits **by the sort key itself** into non-overlapping ranges:

```text
Partition 0: eventTimeMicros ∈ [100, 200)
Partition 1: eventTimeMicros ∈ [200, 300)
Partition 2: eventTimeMicros ∈ [300, 400)
```

If each partition emits **records sorted ascending by `(eventTimeMicros,eventId)`**, all records in partition 0 precede partition 1, which precede partition 2. Then:

```text
global_output =
  content(partition-0)
  + content(partition-1)
  + content(partition-2)
```

satisfies global order. This is **ordered range concatenation**, not a k-way merge.

### Conditions That Must Be Proven

For non-empty shards `S_i` and comparator `≤`:

```text
A) Sort(S_i) holds for every shard i.

B) maxKey(S_i) < minKey(S_{i+1})
   when composite keys are unique and duplicates are forbidden.

C) Shard list is ordered strictly by range.

D) Shards miss no inputs and contain no unintended duplicates.

E) Publish only after all shards are SEALED.
```

If splitting by timestamp ranges yet boundary-simultaneous records fall into **two partitions**, duplicates can occur. Use half-open `[lower, upper)` bounds or **composite range boundaries** over `(timestamp,eventId)`, and verify overlap/coverage.

### When Ranges Split by `eventId` Yet Sorting Is by `eventTime`

Never concatenate automatically. Event ID 100 can have timestamp 500 while event ID 900 has timestamp 200. Event ID ranges do not ensure disjoint timestamp ranges. **Partition keys must align monotonically with the sort key** to concatenate.

## 11. When Is a K-Way Merge Required?

Suppose partitioning splits by `hash(accountId)`. Each worker sorts its output by `(eventTimeMicros,eventId)`, yet shards hold interleaved keys:

```text
S0: (100,1), (130,8), (180,3)
S1: (101,7), (120,5), (200,2)
S2: (100,4), (150,6), (190,9)

Desired global:
(100,1), (100,4), (101,7), (120,5), (130,8),
(150,6), (180,3), (190,9), (200,2)
```

Use a **k-way merge** with a min-heap:

1. Open one reader per sorted shard.
2. Read at most **one head record** from each shard and push into the heap under the comparator.
3. Pop the smallest record and write it to output.
4. Read the next record **only from that same shard** and push it back into the heap.
5. Repeat until all shards exhaust.
6. Verify total record counts, duplicate keys, output order, and checksums before publishing.

```mermaid
flowchart TD
    S0["Sorted shard 0"] --> H["Min-heap: at most K records"]
    S1["Sorted shard 1"] --> H
    S2["Sorted shard 2"] --> H
    H --> M["Pop min → emit<br/>read next from same shard"]
    M --> H
    M --> O[("Ordered staging output")]
    O --> V["Validate + publish"]
```

### Complexity

For `N` total records and `K` shards:

```text
Time:    O(N log K)
Memory:  O(K × record_footprint) + I/O buffers
FDs:     O(K) open input files
```

If `K` is huge (e.g., 100,000 shard files), you cannot open all simultaneously. Use a **hierarchical external merge** with bounded fan-in, or DB staging + sort.

Do not mistake merge algorithmic complexity for total job duration: parsing, network reads, disk writes, checksums, compression, and DB inserts often dominate wall time.

## 12. Java: Deterministic Comparator and Safe Record Parsing

To avoid CSV multiline/escaping subtleties, this example uses **three numeric TSV columns**:

```text
event_time_micros<TAB>event_id<TAB>net_amount
```

Illustrative shards contain no headers; each record is **one physical line**, and numeric values contain no tabs/newlines.

DTO and comparator:

```java
public record OrderedRow(
        long eventTimeMicros,
        long eventId,
        BigDecimal netAmount) {}

public final class RowOrder {

    private RowOrder() {}

    public static final Comparator<OrderedRow> COMPARATOR =
            Comparator.comparingLong(OrderedRow::eventTimeMicros)
                    .thenComparingLong(OrderedRow::eventId);

    public static OrderedRow parse(String line) {
        String[] columns = line.split("\t", -1);
        if (columns.length != 3) {
            throw new IllegalArgumentException("Invalid TSV columns");
        }

        return new OrderedRow(
                Long.parseLong(columns[0]),
                Long.parseLong(columns[1]),
                new BigDecimal(columns[2]));
    }

    public static String format(OrderedRow row) {
        return row.eventTimeMicros() + "\t"
                + row.eventId() + "\t"
                + row.netAmount().toPlainString();
    }
}
```

**Never compare by `netAmount` or `toString()` when business requires timestamp and event ID.** If sort keys are string timestamps, normalize timezone and format before comparing; string sorting is reliable only when encoding/collation/format preserve the exact order relation.

## 13. Java: Streaming K-Way Merge Validating Per-Shard Order

The merger below never loads all records into RAM. It actively **rejects unsorted shards and duplicate global keys**.

```java
public final class OrderedShardMerger {

    private record Node(int shardIndex, OrderedRow row) {}

    public static long merge(
            List<Path> orderedShardPaths,
            BufferedWriter destination) throws IOException {

        List<BufferedReader> readers = new ArrayList<>();
        OrderedRow[] previousPerShard =
                new OrderedRow[orderedShardPaths.size()];

        PriorityQueue<Node> heap = new PriorityQueue<>(
                Comparator.comparing(
                        Node::row, RowOrder.COMPARATOR));

        try {
            // Use only the list from a validated immutable manifest.
            for (Path path : orderedShardPaths) {
                readers.add(Files.newBufferedReader(
                        path, StandardCharsets.UTF_8));
            }

            for (int i = 0; i < readers.size(); i++) {
                OrderedRow first = readNextChecked(
                        readers.get(i), i, previousPerShard);

                if (first != null) {
                    heap.add(new Node(i, first));
                }
            }

            long written = 0;
            OrderedRow lastEmitted = null;

            while (!heap.isEmpty()) {
                Node current = heap.remove();
                OrderedRow row = current.row();

                if (lastEmitted != null
                        && RowOrder.COMPARATOR.compare(
                                lastEmitted, row) >= 0) {
                    throw new IllegalStateException(
                            "Duplicate or non-monotonic global sort key");
                }

                destination.write(RowOrder.format(row));
                destination.newLine();
                lastEmitted = row;
                written++;

                int source = current.shardIndex();
                OrderedRow next = readNextChecked(
                        readers.get(source),
                        source,
                        previousPerShard);

                if (next != null) {
                    heap.add(new Node(source, next));
                }
            }

            destination.flush();
            return written;

        } finally {
            IOException closeError = null;

            for (BufferedReader reader : readers) {
                try {
                    reader.close();
                } catch (IOException ex) {
                    if (closeError == null) {
                        closeError = ex;
                    } else {
                        closeError.addSuppressed(ex);
                    }
                }
            }

            if (closeError != null) {
                throw closeError;
            }
        }
    }

    private static OrderedRow readNextChecked(
            BufferedReader reader,
            int shardIndex,
            OrderedRow[] previousPerShard) throws IOException {

        String line = reader.readLine();
        if (line == null) {
            return null;
        }

        OrderedRow row = RowOrder.parse(line);
        OrderedRow previous = previousPerShard[shardIndex];

        if (previous != null
                && RowOrder.COMPARATOR.compare(previous, row) >= 0) {
            throw new IllegalStateException(
                    "Shard " + shardIndex
                    + " is not strictly increasing");
        }

        previousPerShard[shardIndex] = row;
        return row;
    }
}
```

**Intentional limits:**

- `merge(...)` takes a caller-owned `BufferedWriter` and **is not responsible for atomic publication**. Callers must write to a temp/staging artifact and validate before exposing.
- The reader counts one logical record per line; **not directly applicable to quoted multiline CSVs**.
- `previousPerShard` checks strict monotonicity per shard; `lastEmitted` checks global order/duplicates across shards.
- Checksum, file size, expected record count, and schema version checks must occur **before or around** merging; a comparator does not prove the source had all records.
- Throwing an exception during `finally` close can mask a primary exception thrown during merge. Production code should use standard resource management preserving the primary exception with suppressed close failures, though the snippet demonstrates closing all readers.
- When merging billions of rows, monitor `long written` bounds and design counts accordingly.
- Never allow workers to write into shard files while merging. Manifests must be `SEALED` and worker ownership terminated.

### Why Does Memory Not Grow With N?

The heap holds at most one record per shard; after each write, only one next record is read from that shard. Memory scales with `K` (open streams) and buffers, not total records `N`.

However, `Files.newBufferedReader` hits OS file-descriptor limits across tens of thousands of shards; use multi-round merging there.

## 14. Java: Testing K-Way Merge and Failure Cases

JUnit 5 example using `@TempDir`:

```java
@Test
void mergesInterleavedSortedShardsIntoGlobalOrder(
        @TempDir Path dir) throws Exception {

    Path s0 = dir.resolve("s0.tsv");
    Path s1 = dir.resolve("s1.tsv");

    Files.writeString(s0, """
            100\t21\t10.00
            102\t25\t20.00
            """);

    Files.writeString(s1, """
            100\t22\t30.00
            101\t23\t40.00
            """);

    Path merged = dir.resolve("merged.tsv");

    long count;
    try (BufferedWriter out = Files.newBufferedWriter(
            merged, StandardCharsets.UTF_8)) {
        count = OrderedShardMerger.merge(
                List.of(s0, s1), out);
    }

    assertEquals(4L, count);
    assertEquals(List.of(
            "100\t21\t10.00",
            "100\t22\t30.00",
            "101\t23\t40.00",
            "102\t25\t20.00"),
            Files.readAllLines(merged, StandardCharsets.UTF_8));
}
```

`Files.readAllLines` is fine in **tiny test fixtures**; never use it in production on multi-GB outputs to load everything into memory.

### Testing Unsorted Shards

```java
@Test
void rejectsNonMonotonicShard(@TempDir Path dir)
        throws Exception {

    Path bad = dir.resolve("bad.tsv");

    Files.writeString(bad, """
            200\t1\t1.00
            100\t2\t2.00
            """);

    Path output = dir.resolve("scratch.tsv");

    assertThrows(IllegalStateException.class, () -> {
        try (BufferedWriter writer =
                     Files.newBufferedWriter(output)) {
            OrderedShardMerger.merge(List.of(bad), writer);
        }
    });
}
```

### Testing Duplicate Global Keys

```java
@Test
void rejectsDuplicateSortKeyAcrossShards(@TempDir Path dir)
        throws Exception {

    Path a = dir.resolve("a.tsv");
    Path b = dir.resolve("b.tsv");

    Files.writeString(a, "100\t21\t1.00\n");
    Files.writeString(b, "100\t21\t1.00\n");

    assertThrows(IllegalStateException.class, () -> {
        try (BufferedWriter out =
                     Files.newBufferedWriter(dir.resolve("out.tsv"))) {
            OrderedShardMerger.merge(List.of(a, b), out);
        }
    });
}
```

**Important:** An error after partially writing `scratch.tsv` must ensure the file **is never published**. Integration tests must verify the final artifact/manifest still does not exist and temp files are cleaned up or quarantined.

## 15. More Shards Than File Descriptor Limits: Hierarchical Merge

A k-way merge with `K=10,000` can exceed open-file limits. Pick a **fan-in** `F`, such as 32 or 64, matching memory/FD budgets:

```text
Round 1:
  10,000 shards -> merge in groups of up to 32
  -> roughly 313 intermediate sorted files

Round 2:
  313 files -> merge in groups of up to 32
  -> roughly 10 intermediate files

Round 3:
  10 files -> 1 final sorted file
```

Advantage: at most `F` concurrent readers and bounded memory. Trade-off: each pass reads/writes additional bytes, needing disk space and cleanup policies. Intermediate files need:

- Immutable version/round/group IDs within an attempt.
- Checksums, record counts, and sorted invariants.
- Explicit `TEMP/SEALED` states.
- Garbage-collection policies for failed attempts that **never delete intermediates still in use**.

If a staging database already has an index supporting `ORDER BY`, ordered DB reads can be far simpler than building multi-round file merges. Benchmark the full pipeline.

## 16. Merging Output Must Follow a “Seal” and Validation Step

Each shard needs a manifest entry:

```json
{
  "runKey": "settlement-2026-11-25-v1",
  "sortContract": "event_time_micros_asc,event_id_asc",
  "schemaVersion": "ordered-payment-tsv-v1",
  "shards": [
    {
      "partition": "part-000",
      "uri": "file:/staging/part-000.tsv",
      "recordCount": 200000,
      "minKey": [100, 1],
      "maxKey": [500, 90],
      "checksumSha256": "example-hex-from-verified-file",
      "state": "SEALED"
    }
  ]
}
```

This JSON is an **application contract example**, not a default Spring Batch schema. The checksum string is an illustrative placeholder; production computes real SHA-256 over file bytes and persists an immutable manifest. The manifest also records total partition count, expected input coverage, and transform version.

**Never use `Files.exists` to assume a shard is complete.** A file can exist after a JVM crash even if the writer never flushed/closed or the `StepExecution` is `FAILED`. “SEALED” is established only after:

1. The valid worker `StepExecution` reached `COMPLETED`.
2. The file writer closed and bytes are durable per storage contract.
3. Count/min/max/checksum are verified.
4. No stale worker retains write permissions to that path.
5. Metadata/manifest is persisted conditionally without mixing old attempts.

### Manifest Order Differs From On-Disk File Order

`Files.list(dir)`, `glob`, broker reply order, `HashMap` iteration, or completion order **do not define merge order**. For concatenating sorted ranges, sort by **range lower bound**. For k-way merge, the per-record comparator dictates output; shard list order only affects tie-breaking if the comparator is non-total — which itself is a bug to fix.

## 17. Safe Final Publication: Temp → Validate → Atomic Visibility

When merging produces a large file, downstream must never observe a **partially written** output.

Recommended workflow:

```mermaid
flowchart TD
    P["All partitions COMPLETED<br/>shards SEALED"] --> M["Merge into temporary/versioned artifact"]
    M --> V{"Validate count, order,<br/>unique keys, checksum"}
    V -->|Fail| F["Quarantine temp + FAILED<br/>Do not publish"]
    V -->|Pass| S["Seal immutable artifact"]
    S --> C{"Publish pointer/manifest<br/>via compare-and-swap"}
    C -->|Success| O["Visible final output"]
    C -->|Conflict/Unknown| R["Reconcile active version<br/>and idempotent retry"]
```

### Local Filesystem

Within the same filesystem on supporting OSes, atomic rename/move flips visibility of a finished file. However, **atomic rename does not automatically provide no-overwrite, fsync durability, or distributed locks across all providers**. With Java `Files.move(..., ATOMIC_MOVE)`, behavior when the target already exists is provider-specific; never rely on omitting `REPLACE_EXISTING` as a universal no-overwrite guarantee.

A production protocol should include **exclusive run/version ownership**, non-existent new target paths or a publication CAS table/manifest, and proper fsync/durable storage handling.

### Object Storage

Object storage typically lacks filesystem-style atomic renames. Common pattern:

1. Upload the artifact to an **immutably versioned object key**.
2. Verify bytes/size/checksum and completed upload status.
3. Update an active manifest/pointer referencing that key via **conditional update / compare-and-swap** or a metadata-store transaction.
4. Readers consume only the artifact referenced by the active manifest.
5. On retry, if the active pointer already points to the matching checksum/version, treat publish as **idempotent success**.

**Never** treat an upload API returning success as an entire business transaction commit when downstream needs multiple objects or a paired database pointer update.

### Crash After Publish Before `JobRepository` Status

`publishStep` can crash **after the pointer switches to the new artifact** yet before `StepExecution` is marked `COMPLETED`. Restart will re-run the publish step. It must:

- Query the active pointer / `runKey` / version / checksum.
- If the exact expected artifact and checksum are already published, return idempotent success.
- If unpublished, attempt conditional publish.
- If a different active version exists, **fail and require investigation**; never overwrite unconditionally.

This is why publication must be idempotent; `BatchStatus.COMPLETED` alone cannot guarantee exactly-once side effects.

## 18. Restart: Which Partitions Re-Run, Which Merges Are Preserved?

Suppose:

```text
JobInstance: orderedPaymentsJob + identifying(runKey=snapshot-v1)

Execution 1:
  part-000 COMPLETED -> shard-000 SEALED
  part-001 COMPLETED -> shard-001 SEALED
  part-002 FAILED    -> shard-002 TEMP/partial
  part-003 COMPLETED -> shard-003 SEALED
  manager FAILED
  merge/publish NOT STARTED

Execution 2 (restart same JobInstance):
  completed workers are reused/skipped per default policy
  part-002 resumes/retries from checkpoint
  validate all shards SEALED
  manager COMPLETED -> ordered merge -> publish
```

**Key conditions:**

- `runKey`/identifying `JobParameters` stay unchanged.
- `Partitioner` regenerates **the exact same partition names and bounds**. Never alter shard mappings on restart.
- Input snapshot/schema/rules version stays immutable.
- `COMPLETED` workers must still have their committed outputs or staging rows intact.
- Partial files from `FAILED` workers are cleanly recovered via reader/writer state or regenerated by a verified workflow.
- No stale in-flight remote workers can modify already-sealed shards.
- Merge restarts from a fresh temp artifact or a checkpoint compatible with immutable inputs; never blindly append onto an old final file.

### Putting `JobExecutionId` in Shard Filenames Is an Anti-Pattern

Naming a shard `part-002-execution-100.tsv` on the first run and `part-002-execution-101.tsv` on restart leaves **two files for the same logical partition**. Manifests must identify versions and select the single `SEALED` file; better yet, use stable logical shard IDs with attempt-specific temp paths, publishing/committing one validated final version.

Never use a **new identifying** timestamp, UUID, or `run.id` to “restart”, because that creates a separate `JobInstance` and bypasses old checkpoints.

## 19. Separating Sort/Stable Keys From Broker Redelivery Ordering

In remote chunking:

- The manager reads chunks in source order.
- Worker A may process chunk 5 before worker B processes chunk 4.
- Worker B may commit chunk 4 while its reply arrives late.
- The broker may redeliver chunk 4 even after it committed.

Never append global output in `ChunkResponse` arrival order. Instead:

1. Workers write results to staging keyed by stable business keys / chunk correlation.
2. The manager tracks progress per protocol only on valid completions.
3. Ahead of final export, reconcile all required items/chunks.
4. Ordered export selects records by **business sort key**.
5. Publish an immutable versioned artifact.

If **exact source sequence** (rather than event-time sorting) is required, persist an immutable `sourceOrdinal` assigned when staging inputs and sort by `sourceOrdinal`. Never use commit time or arrival order as a proxy for source ordinal.

### With Remote Partitioning

Remote partitioning hands workers `StepExecution`s where each worker reads its own input slice. If key ranges interleave across partitions, workers reaching `COMPLETED` do not establish global order. Staging + `ORDER BY` or sorted shard merging is still required.

**Transports can guarantee local ordering, never global ordering across concurrent workers or partitions.**

## 20. Ordering in Kafka: Per-Partition Is Not Global

Kafka orders records by offset **within one topic partition**. Across multiple partitions:

```text
Kafka partition 0: A1 -> A2 -> A3
Kafka partition 1: B1 -> B2 -> B3

No default global ordering exists between A2 and B1.
```

If business logic needs ordering **per account ID**, route all events for that account to the same Kafka partition/key and ensure consumer processing/commits do not reorder per-key via internal async pools. If a single globally ordered file across all accounts is needed, add a final merge or sequencer step.

### Never Compare Kafka Offsets Across Different Partitions for Global Order

Offset 15 in partition 0 does **not** necessarily precede offset 3 in partition 1. Offsets define order only within the same partition. Consumer lag and rebalances also tell you nothing about event-time sorting.

An online global sequencer is a **serialization point** whose throughput and failure modes must be evaluated. For finite batch snapshots, **post-processing ordered export** is usually simpler.

## 21. Event-Time Ordering With Late Data: Watermarks

Without a **finite sealed snapshot**, you cannot guarantee final output always stays in event-time order when past events can arrive at any time.

For instance, a worker published an event at timestamp 200, then later receives an event at timestamp 100. You cannot insert record 100 ahead of 200 in an already-emitted append-only stream unless you:

- Wait for a sufficiently conservative watermark before publishing.
- Support retractions/corrections/versioned replays.
- Or shift the contract to per-key order / eventual ordering.

### Watermarks Are Contracts With the Source

```text
watermark = 150

The system emits output only once confident
for eventTime <= 150 per the defined lateness policy.
```

A watermark **does not prove** no event older than the policy will ever arrive. If a timestamp-100 event arrives after the watermark passed 150, define a policy: reject/quarantine, correction log, or reprocess a new version.

**In Spring Batch** processing frozen files/snapshots, the cleaner path is usually **never publishing until the snapshot is SEALED and all partitions complete**. Watermarks apply mainly to continuous streaming or micro-batch ingestion.

## 22. Bounded Reorder Buffers and Backpressure

If streaming ordered output while workers execute asynchronously, you can maintain a reorder buffer keyed by `sourceOrdinal`:

```text
nextExpectedOrdinal = 100

Receive:
  101 -> buffer
  103 -> buffer
  102 -> buffer
  100 -> emit 100,101,102,103

If 100 never arrives, the buffer keeps growing.
```

Therefore, a reorder buffer must enforce:

- **Maximum item and byte bounds**.
- Gap deadlines/timeouts.
- Durable ownership of unreleased work.
- Upstream backpressure when the buffer nears capacity.
- Retry/repair workflows for missing ordinals.
- Strict rule never to emit beyond a gap when total order is contracted.

Never allow unbounded buffers merely to make streaming output look ordered; one stuck partition can trigger an out-of-memory crash. When strict low latency is unnecessary, batch **barrier + merge** avoids keeping huge datasets in RAM.

## 23. Ordering and Throughput: Costs to Measure

### Computational Complexity

| Strategy | CPU / Algorithmic Cost | Memory | I/O |
| --- | --- | --- | --- |
| Concatenate sorted ranges | `O(N)` copy | Bounded buffers | Each byte read/written once |
| K-way merge sorted shards | `O(N log K)` | `O(K)` records + buffers | Each byte read/written once |
| External hierarchical merge | `O(N log K)` comparisons + extra merge rounds | Bounded by fan-in | Multiple read/write passes |
| DB `ORDER BY` with matching index | Depends on index/plan and predicates | Controlled DB buffers | Index/heap reads; may avoid separate sort |
| Unindexed DB external sort | Typically `O(N log N)` comparisons | Bounded by DB `work_mem` | Spills to temp disk on large datasets |
| Online global sequencer | Minimal sorting if ordinal exists, yet serialized | Reorder window | Single-node bottleneck risk |

**Never treat Big-O as a real benchmark.** On large files, disk/network throughput, compression/decompression, JVM allocations, checksums, and open file counts often dominate runtime over comparisons.

### Chunk Size and Output Order

Increasing chunk size reduces transaction overhead, yet **does not guarantee global order**. In a multi-threaded step, chunk 10 can commit before chunk 9. With a final merger, chunk size is purely a performance tuning knob while staging/merge enforces the sort contract.

## 24. Testing Sort Keys: Timestamp Ties and Data Types

A comparator test:

```java
@Test
void usesEventIdToBreakEqualTimestampTies() {
    List<OrderedRow> rows = new ArrayList<>(List.of(
            new OrderedRow(101, 1, new BigDecimal("10.00")),
            new OrderedRow(100, 22, new BigDecimal("20.00")),
            new OrderedRow(100, 21, new BigDecimal("30.00"))
    ));

    rows.sort(RowOrder.COMPARATOR);

    assertEquals(List.of(21L, 22L, 1L),
            rows.stream().map(OrderedRow::eventId).toList());
}
```

This test proves equal timestamps break ties by event ID. Still, **correct sorting depends on input data and key uniqueness**: if two rows share `(timestamp,id)` while duplicates are forbidden, detect and fail.

### Numeric vs. String Sorting

```text
Lexicographic:
"100" < "20"  // true under string ordering

Numeric:
100 > 20
```

Never sort raw text `event_id` values when business keys are integers. If exporting zero-padded fixed-width strings to preserve lexicographic order, enforce strict formatting and version rules so new data cannot break ordering.

## 25. Integration Test: Partitions Finishing Out of Order

Test scenario with three partitions:

```text
P0: records (100,1), (103,4)
P1: records (101,2), (104,5)
P2: records (102,3), (105,6)

Execution order:
  P2 COMPLETED first
  P1 COMPLETED next
  P0 COMPLETED last

Global expected:
  (100,1), (101,2), (102,3), (103,4), (104,5), (105,6)
```

Tests should use `CountDownLatch` or a controlled executor to **force workers to finish out of order**, then verify the final artifact matches global key order.

Critical assertions:

- Each partition writes its exact subset/shard or staging rows.
- No final output becomes visible before the barrier.
- Final key sequence equals expected ordering.
- Record counts and business key sets match the expected snapshot.
- Duplicate keys are never silently accepted when forbidden by contract.
- Worker arrival order does not alter the final artifact's checksum.
- Identical behavior across varying worker counts, processing durations, or chunk sizes.

### JUnit Logic Skeleton

```java
@Test
void mergedOutputIndependentOfPartitionCompletionOrder()
        throws Exception {

    // Fixture: three SEALED sorted shards,
    // created in completion order P2, P1, P0.
    List<Path> manifestOrder = List.of(shard0, shard1, shard2);

    Path result = tempDir.resolve("merged.tsv");
    long count;

    try (BufferedWriter out = Files.newBufferedWriter(result)) {
        count = OrderedShardMerger.merge(
                manifestOrder, out);
    }

    assertEquals(6L, count);
    assertEquals(expectedOrderedLines,
            Files.readAllLines(result));
}
```

This is a **skeleton**: provide `shard0/1/2`, `tempDir`, and `expectedOrderedLines`. To verify Spring Batch end-to-end, wire `@SpringBatchTest`, `JobLauncherTestUtils`, `JobRepository`, partition manager, staging/publish steps, and a fail-once writer.

## 26. Fault Injection: Rollback and Restart Mid-Merge

Suppose partitions reached `COMPLETED` and the merge wrote 60% of the temp file before crashing.

**Never** treat a 60% temp file as a final artifact. On restart:

- Either **delete/quarantine the old temp file** and re-merge cleanly from immutable `SEALED` shards.
- Or use a dedicated merge checkpoint only if it accurately tracks **all input cursor states plus writer offset**. For custom k-way merges, checkpointing heap/position states across K shards atomically with output writes is much harder than restarting a sequential reader.
- Never blindly set `append=true` onto the old temp file and re-read shards from the start; that duplicates data and breaks order.
- If `JobRepository` marks the merge `StepExecution` `COMPLETED` while publication hasn't finished, restart should run only publication per flow rather than re-merging unless intentionally configured.
- If the final artifact published yet step status didn't commit, the publish step **must be idempotent** as shown in Section 17.

### When an Input Shard Vanishes

If `part-000` was `COMPLETED` in a prior run yet its output file is gone, skipping the worker based on metadata and merging without that shard is a severe bug. Never mark `SUCCESS`; inspect the manifest, storage retention, and source snapshot, and regenerate/reprocess safely.

**Never manually update `BATCH_STEP_EXECUTION.STATUS` to `FAILED` to force a worker rerun.** Arbitrary SQL edits to metadata break checkpoints and cause uncontrolled re-executions.

## 27. SQL: Verifying Sets, Counts, and Ordering in Staging

### 27.1. Count Committed Rows

```sql
SELECT COUNT(*) AS committed_rows
FROM ordered_payment_stage
WHERE run_key = :runKey;
```

The count must match **expected valid business rows** in the snapshot when no filtering/skipping applies. Yet `COUNT(*)` alone proves neither the exact **set of `event_id`s** nor correct transformations.

### 27.2. Find Missing Business Keys

Assume source table `payment_snapshot` keyed by `(snapshot_id,event_id)`:

```sql
SELECT s.event_id
FROM payment_snapshot s
LEFT JOIN ordered_payment_stage t
  ON t.run_key = :runKey
 AND t.event_id = s.event_id
WHERE s.snapshot_id = :snapshotId
  AND t.event_id IS NULL;
```

If every valid source row requires output, this must return **0 rows**. If processors legitimately filter/skip items, reconcile against the expected set after business rules/quarantine.

### 27.3. Find Extra Outputs

```sql
SELECT t.event_id
FROM ordered_payment_stage t
LEFT JOIN payment_snapshot s
  ON s.snapshot_id = :snapshotId
 AND s.event_id = t.event_id
WHERE t.run_key = :runKey
  AND s.event_id IS NULL;
```

### 27.4. Verify File Order After Export

In a DB, `ORDER BY` guarantees result-set row order, **not a persistent “physically sorted table”**. After exporting TSV/CSV, check **every adjacent key pair** in the file:

```text
for each pair (previous, current):
    assert compare(previous.sortKey, current.sortKey) < 0

assert recordCount == expectedCount
assert keys and values match business snapshot
```

The validator should stream so an 80 GB file never loads into RAM. Never inspect only the first and last rows, as two middle rows can still be swapped.

## 28. Data Skew and Barrier Delay

When one partition holds 90% of the data, the other 15 partitions finish `COMPLETED` early while the global merge still waits on the largest partition:

```text
P0...P14: finish ~2 minutes
P15:      finishes ~40 minutes

Barrier unlocks ~40 minutes, not ~2 minutes.
```

Measure:

- Records/bytes per partition.
- Per-worker elapsed times: min/p50/p95/max.
- Slowest partition and estimated remaining work.
- CPU/DB lock waits, storage read/parse times.
- Input distribution and partition-range skew.
- Merge duration relative to total job time to see if merging becomes the new bottleneck.

If the shard plan needs rebalancing, **never change partition names or bounds during a restart of an incomplete `JobInstance`**. Create a versioned plan for a fresh run or a checkpoint-compatible migration workflow.

### Can the Merger Itself Be Parallelized?

Yes, if you split the **global key space** into disjoint ranges and publish an ordered manifest or concatenate by range. If a single sequential byte file is required at the end, you still need a step establishing **range order** and safe publication. Parallelizing a merger across overlapping key ranges merely reintroduces an upper-tier k-way merge.

## 29. Benchmark Comparing Merge Strategies

Run on the identical immutable snapshot, expected output, and workers, then measure:

| Option | Input Partitioning | Output Strategy | What to Observe |
| --- | --- | --- | --- |
| B0 | 1 worker | Direct sorted export | Baseline correctness and runtime |
| B1 | 4 workers by event key ranges | Concatenate sorted shards | Reduced sort overhead when ranges align |
| B2 | 8 workers hashed by account | K-way merge | Heap/FD/CPU comparison cost |
| B3 | 8 workers → DB staging | Indexed `ORDER BY` export | Staging index cost and DB query throughput |
| B4 | 128 workers → 128 sorted shards | Hierarchical merge fan-in 16 | Temp disk and merge rounds |
| B5 | 8 remote workers | Staging + ordered publish | Broker, late replies, crash/restart |

### Metrics to Record

```text
job_duration_seconds
partition_max_duration_seconds
stage_insert_items_per_second
stage_writer_commit_p95_seconds
merge_items_per_second
merge_read_bytes / merge_written_bytes
merge_cpu_seconds
merge_peak_heap_bytes
merge_open_file_descriptors
merge_temp_disk_bytes
publish_latency_seconds
output_rows
output_monotonicity_violations
duplicate_keys
missing_keys
checksum_mismatch_count
restart_time_to_success_seconds
```

**Never select a configuration solely on throughput** if outputs are misordered or missing records. Correctness, idempotency, and recovery are mandatory pass gates before comparing speed.

## 30. Runbook When Final Output Is Misordered or Merge Fails

1. **Halt publication / revoke active pointer** per safe policy if an artifact may be wrong; never delete source/shards needed for investigation.
2. **Confirm the sort contract:** columns, ASC/DESC, nulls, timezone/collation, tie-breakers, version.
3. **Pin `JobInstance`:** job name + identifying parameters, `runKey`, snapshot, partition plan, and artifact version.
4. **Inspect `JobRepository`:** manager/worker `StepExecution`s, latest statuses, `COMPLETED`/`FAILED`/`UNKNOWN`, and prior executions.
5. **Check in-flight workers:** pending/unacked broker messages, DB transactions, open file handles, and late replies.
6. **Verify manifest:** all shards present, stable names, checksums/counts/min/max, and `SEALED` status.
7. **Run per-shard validators:** confirm monotonic comparators and zero duplicate keys.
8. **Check range boundaries:** for concatenation, verify `maxKey(shard i) < minKey(shard i+1)`; otherwise use k-way merge or re-sort properly.
9. **Compare business key sets** against expected snapshots; never compare counts alone.
10. **Isolate publish failure:** partial temp file, existing final artifact, pointer update succeeded or not?
11. **Recover cleanly:** restart the same `JobInstance` when valid; re-merge from immutable sealed shards or re-export from staging.
12. **Never corrupt `JobRepository`** with manual SQL `UPDATE`s on status/ExecutionContext or random identifying run IDs to bypass `COMPLETED`.
13. **Final reconciliation:** monotonic sorting, row counts, key sets, payloads/versions, checksum/size, and downstream visibility.
14. **Conditional publish:** versioned immutable artifact + CAS active pointer or equivalent filesystem ownership.
15. **Write postmortem/audit:** root cause, affected partitions, bytes/records, retries, downtime, and regression tests to add.

## 31. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sorting each partition then concatenating arbitrarily | Global order breaks when ranges interleave | K-way merge or order-compatible ranges |
| Appending output in reply completion order | Fast workers write ahead of slow workers | Staging / barrier / ordered export |
| Shared `synchronized` writer | Prevents byte interleaving yet lacks business order | Per-shard writer + merge |
| Sorting solely by non-unique timestamp | Nondeterministic tie ordering | Immutable tie-breaker |
| Using `JobExecutionId` in sort/business key | Restarts alter keys/order | Stable business key / source ordinal |
| Lexicographic sort on numeric IDs | `"100"` sorts before `"20"` | Typed comparator |
| Changing timezone/collation across attempts | Comparator shifts | Versioned sort contract |
| Concatenating shards split by event ID while sorting by event time | Incompatible ranges | K-way merge / DB sort |
| Publishing before all partitions are `COMPLETED` | Missing shards or partial output | Barrier and `SEALED` manifest |
| Trusting `Files.exists` means shard is ready | Partial files after crashes | Checksum/count/close + state |
| Listing files via unsorted glob | Nondeterministic concatenation | Immutable ordered manifest |
| K-way merge without verifying local shard sort | Garbage in, garbage out | Per-shard monotonic validation |
| Opening 100,000 files in one heap | Exceeds FD/memory limits | Hierarchical merge |
| Restarting merge by appending onto old temp from start | Duplicates and broken ordering | Fresh temp or compatible checkpoints |
| Writing final file directly to public path | Downstream reads partial data | Temp → validate → publish |
| Treating `Files.move(ATOMIC_MOVE)` as universal no-overwrite CAS | Provider-dependent overwrites/races | Ownership / conditional publish |
| Worker committed yet reply was lost | Replays / duplicate output | Idempotency & reconciliation |
| Assuming Kafka offsets across partitions give global order | Cross-partition order undefined | Per-key routing or final merge |
| Unbounded reorder buffer | Missing ordinal causes OOM | Bounded buffers / backpressure |
| Staging table mutates during export | Paging/restart drops or duplicates rows | Seal immutable snapshot |
| Checking only output row count | Missing keys masked by extra keys | Set difference + values/hashes + monotonicity |

## 32. Production Checklist

- [ ] Explicit ordering contract: sort keys, ASC/DESC, nulls, timezone, collation, tie-breaker, and schema version.
- [ ] Distinguished **global total order**, **per-key order**, and **unordered results**.
- [ ] Sort key stays unique/deterministic across retries/restarts; duplicate handling defined.
- [ ] Global order is never inferred from source read order, process order, commit order, or broker reply order.
- [ ] Concatenation is used only when every shard is sorted and key ranges are **disjoint and order-compatible**.
- [ ] When ranges interleave, k-way merge or database `ORDER BY` is used.
- [ ] K-way merge validates local sortedness, global monotonicity, duplicates, and counts.
- [ ] Fan-in/FD/memory/temp-disk budgets exist for large shard counts.
- [ ] Staging enforces unique business keys and detects payload mismatches on UPSERT/replay.
- [ ] Export queries have explicit `ORDER BY` backed by benchmarked indexes or external sorts.
- [ ] Partition plans and input snapshots stay pinned per `JobInstance`.
- [ ] Each partition gets its own worker `StepExecution`; writers never share unsafe mutable file handles.
- [ ] Job flow places a barrier before merge/publish; final outputs never expose when manager/workers are `FAILED`.
- [ ] Manifests list shards by logical identity, checksum, count, min/max, and `SEALED` state.
- [ ] Controls block stale in-flight workers from modifying sealed shards.
- [ ] Temp/staging files are never treated as final outputs by consumers.
- [ ] Publication uses immutable artifacts + conditional pointers/CAS or filesystem ownership contracts.
- [ ] Publish steps are idempotent when crashing after side effects but before `JobRepository` checkpoints.
- [ ] Tests force out-of-order worker completions and assert identical deterministic outputs.
- [ ] Tests cover duplicate keys, equal timestamps, shuffled shards, empty shards, and corrupt shards.
- [ ] Tests cover mid-merge failures, partial outputs, and restarts of the same `JobInstance`.
- [ ] For remote chunking, late replies/redeliveries and business-key deduplication are handled.
- [ ] For Kafka, ordering is understood as per-partition only; cross-partition offsets are never compared globally.
- [ ] For event-time streaming, watermark/late-event policies exist rather than promising unbounded exact global order.
- [ ] Monitoring tracks partition skew, merger throughput, disk/FD usage, temp bytes, and publish latency.
- [ ] Final artifacts are verified **sorted + complete + unique + accurate values**, beyond `BatchStatus` alone.
- [ ] Recovery runbooks and publish/version controls exist for misordered outputs.

## 33. Self-Check Questions

**1. Why can four workers reading already-sorted data still produce out-of-order output?** Because processing/commit/reply timings across workers are unconstrained by the global sort key.

**2. Does `synchronized` around a shared writer guarantee ordered output?** No. It prevents interleaved byte writes, not deciding which thread acquires the lock by business key order.

**3. Can you concatenate two files that are each individually sorted?** Only if every key in the first file **precedes** every key in the second file under the comparator, with no disallowed overlaps/duplicates.

**4. When partitions split by account hash, which merge gives global event-time order?** K-way merge of sorted shards or database staging + `ORDER BY`.

**5. Why can `ORDER BY event_time` be non-deterministic?** Because multiple rows sharing a timestamp have no tie-breaker; add a stable unique secondary key.

**6. Does memory of a k-way merge over K shards grow with N records?** Not directly; it holds roughly one record/reader per shard plus buffers, i.e., O(K), while processing N records in O(N log K).

**7. With 100,000 shard files, should you open all of them in a single heap?** No. Use a bounded-fan-in hierarchical merge or switch to a DB/external-sort engine.

**8. A worker reached `COMPLETED` yet its shard file was deleted before restart; can publish proceed?** No. Recover/reconcile durable shards; never treat status alone as proof a file exists.

**9. Does `JobStatus COMPLETED` after publish prove exact ordering?** No. Validate monotonic sort keys, coverage, duplicates, and values.

**10. Why is an idempotent writer needed even when merging only at the end?** A worker can commit then crash before reply/checkpoint; retries/redeliveries can re-write the same business keys into staging.

**11. If updating the publish pointer succeeds yet the JVM crashes before marking `StepExecution` `COMPLETED`, what should restart do?** Inspect the active pointer/checksum/version; if already right, return idempotent success without blindly overwriting.

**12. Does Kafka guarantee total order across all partitions?** No. Offset ordering exists only within each individual partition.

**13. How do you handle a late event whose timestamp is older than already-published records in an append-only stream?** Use watermarks with a late-data policy, corrections/retractions, or versioned reprocessing; you cannot invisibly splice into an emitted append-only stream.

**14. Does adding threads writing directly into one file improve ordering?** No. It increases contention and breaks order; optimize formatting/I/O or build shards in parallel and merge with verification.

**15. Why shouldn't you supply a fresh `run.id` when a partition of an old `JobInstance` fails?** Because a new identifying parameter creates a different `JobInstance`, losing the failed instance's checkpoints and worker history.

## References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, parallel steps, remote chunking, and partitioning.
- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html): reader, processor, writer, and chunk transactions.
- [Spring Batch 5.2 — Configuring a Job](https://docs.spring.io/spring-batch/reference/5.2/job/configuring.html): `JobBuilder`, step transitions, flows/barriers.
- [Spring Batch 5.2 — Database Readers and Writers](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/database.html): `JdbcPagingItemReader` and sort keys.
- [Spring Batch 5.2 — Flat File Item Writer](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/flat-files/file-item-writer.html): file output, state, and writer configuration.
- [Spring Batch 5.2 — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html): `open/update/close` and checkpointing.
- [Spring Batch 5.2 — Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): restarts, `StepExecutionContext`, and completed steps.
- [Spring Batch 5.2 — Testing](https://docs.spring.io/spring-batch/reference/5.2/testing.html): `@SpringBatchTest` and integration tests.
- [Java SE 17 — PriorityQueue](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/PriorityQueue.html): heap used for k-way merge.
- [Java SE 17 — Files.move](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html#move(java.nio.file.Path,java.nio.file.Path,java.nio.file.CopyOption...)): `ATOMIC_MOVE` and filesystem provider limits.
- [PostgreSQL — Indexes and ORDER BY](https://www.postgresql.org/docs/current/indexes-ordering.html): how indexes can support sorting.
- [PostgreSQL — Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html): sort/index plans, I/O, and estimates.
- [Apache Kafka — Introduction: Topics and Partitions](https://kafka.apache.org/documentation/#intro_topics): ordering and offsets within topic partitions.

**Key takeaway:** **Parallelism increases throughput without automatically preserving global output order.** Define your **total sort key** and requirement scope; run workers in parallel into staging or sorted shards, **wait for all valid partitions to finish**, then export with `ORDER BY`, concatenate compatible ranges, or run a k-way merge. Publish only once the artifact is verified **sorted, complete, unique, and accurate**, backed by manifests/checksums and idempotent publishing. Retries/restarts, late replies, and producer/consumer ordering must be enforced through checkpoints, stable business keys, and reconciliation — **never** by trusting thread, commit, or message arrival order.
