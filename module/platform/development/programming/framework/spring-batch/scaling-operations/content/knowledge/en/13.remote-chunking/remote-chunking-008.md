# Manager Bottleneck When Reading Too Slowly in Remote Chunking

In **remote chunking**, the manager reads items, groups them into chunks, and dispatches them to workers over middleware. Workers process/write and return results; **workers do not split ranges and read the source themselves** as in remote partitioning. Therefore, if the manager reads slowly, adding more workers still cannot produce more input data. This is an **architectural constraint**, not merely a shortage of threads.

This lesson belongs to the **Remote Chunking** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. You will learn how to prove the manager is the bottleneck, distinguish slow reading from congestion on message/reply channels, optimize the read path safely, and decide when to switch to partitioning. Every change must preserve thread safety, prevent duplicate or missing data across retries/restarts, and finish within the batch window using real resources.

## 1. Where Does the Manager Sit in the Data Path?

A remote chunking system typically has two message streams: requests carrying items and replies confirming processing outcomes.

```mermaid
flowchart LR
    DB["Source DB / file / API"] --> R["Manager: ItemReader"]
    R --> CH["Assemble chunk"]
    CH --> SER["Serialize + send request"]
    SER --> Q["Broker request"]
    Q --> W1["Worker 1: process + write"]
    Q --> W2["Worker 2: process + write"]
    Q --> W3["Worker N: process + write"]
    W1 --> D["Target system"]
    W2 --> D
    W3 --> D
    W1 --> REP["Broker reply"]
    W2 --> REP
    W3 --> REP
    REP --> M["Manager: aggregate replies"]
```

Here, **the manager's `ItemReader` is the shared feeder** for all workers. Without new items/chunks being dispatched, workers sit idle even when completely healthy. Adding a worker increases **consumption** capacity; it never increases the manager's **chunk production** capacity.

Name the stages to observe:

| Stage | Work Performed | Recommended Metrics |
| --- | --- | --- |
| Read | Query source, call API, read file, map rows to items | Items/s, `read()` duration, query latency, bytes/s |
| Assemble | Group items into chunks, update read state | Actual chunk size, heap, GC |
| Send | Serialize and push request via outbound adapter/broker | Send latency, messages/s, bytes/s, send errors |
| Queue | Broker stores/delivers requests to workers | Backlog, oldest message age, consumer count |
| Worker | Processor and writer | Items/s, P95 chunk duration, CPU, downstream latency |
| Reply | Worker emits status, manager receives and aggregates | Reply backlog, correlation, timeouts, in-flight count |

**Important note:** A "slow manager" may mean a **genuinely slow reader**, or the manager may be **blocked sending messages or waiting on replies**. Both cause a low request rate. Never tune SQL when the actual bottleneck is a clogged reply channel.

## 2. Nature of the Throughput Limit

Let:

- `R_read`: steady-state manager read rate, in items/second.
- `R_send`: packaging and send capacity converted to items/second.
- `R_broker`: broker request transport capacity, in items/second.
- `R_workers`: aggregate effective worker processing/writing capacity.
- `R_dest`: sustainable target system throughput.

In an overlapping pipeline, end-to-end speed is capped by the slowest stage:

\[
R_{\text{end-to-end}}\;\lesssim\;
\min(R_{\text{read}},R_{\text{send}},R_{\text{broker}},
R_{\text{workers}},R_{\text{dest}})
\]

This is a **capacity model**, not an exact equality observed at every instant. Startup, batch commits, backpressure, retries, tail latency, and control flow can push actual throughput lower.

With `W` identical workers, each achieving `r_worker` items/second at concurrency efficiency `e`:

\[
R_{\text{workers}}\approx W\times r_{\text{worker}}\times e
\]

When `R_read = 600` items/second while eight workers can process 3,200 items/second combined, the entire pipeline still completes at **roughly 600 items/second at most** unless another item source exists.

### SLA Problem

A job must process **2,400,000 items in 20 minutes**:

\[
R_{\text{required}}=\frac{2,400,000}{20\times60}
=2,000\text{ items/second}
\]

The manager reads only **650 items/second**:

\[
T_{\text{best by reader}}\geq\frac{2,400,000}{650}
\approx3,692\text{ seconds}\approx61.5\text{ minutes}
\]

Even with infinite worker and broker capacity, a 20-minute SLA is unattainable with that reader. Scaling workers from 4 to 20 does not address the root cause.

**Target thresholds** also need headroom. If you want normal load to consume at most 80% of sustainable reader capacity, the target read rate must be at least:

\[
R_{\text{reader target}}\geq\frac{2,000}{0.8}
=2,500\text{ items/second}
\]

That 2,500 items/second figure is a design target assuming 20% headroom, not a promise that the job finishes in 20 minutes if other stages remain unmeasured.

## 3. How to Recognize a Manager Read Bottleneck

Several signals typically appear together:

- Healthy workers **receive fewer chunks** than they can handle.
- The request queue stays nearly empty, worker CPU is low, and there is no meaningful backlog.
- `ItemReader.read()` or the source query shows high latency; input throughput plateaus at a low level.
- Adding workers does not increase requests/s or items/s proportionally.
- The manager waits on DB connections, I/O, source APIs, or query throttling.
- Read duration grows over time as tables expand or paging reaches deeper offsets.

However, **an empty request queue alone does not prove a slow reader**. It can also occur when the manager is paused/stopped, sends fail, consumers drain requests faster than they arrive, or the manager is blocked waiting for replies. Always inspect signals side by side.

### Diagnostic Matrix

| Symptom | Hypothesis to Test | Additional Evidence |
| --- | --- | --- |
| Request queue low, workers idle, `read()` slow | Source reader/DB is the bottleneck | Query plans, DB waits, CPU, P95 read latency |
| Request queue low, workers idle, `read()` fast | Send/serialization/flow control is blocking manager | Send duration, outbound channel, reply waits, logs |
| Request queue grows steadily, workers busy | Workers or target process slower than read rate | Worker chunk duration, DB locks, API 429s |
| Request queue grows yet workers idle | Workers fail to consume requests | Consumer bindings, broker auth, deserialization errors |
| Request queue low, **reply queue grows** | Reply handling or correlation is backed up | Reply consumers, header mapping, manager logs |
| Manager read count stalls for minutes | Chunks may not commit or manager awaits replies | Live reader timing, send/in-flight counts, thread dumps |
| Only certain runs are slow | Workload distribution, data skew, or external load | Compare run times, tenant/date volume, DB load |

The goal is not proving "the manager has an issue" from a single metric, but separating time spent **reading**, **packaging/sending**, and **waiting for replies**.

## 4. Why `StepExecution.readCount` Alone Is Not Enough

`StepExecution.readCount` is valuable for reconciling items recorded by Spring Batch across the step lifecycle. However, it is not a real-time counter of every `ItemReader.read()` call:

1. The reader may have returned items in memory while the transaction/chunk has not yet finished.
2. The manager may be blocked sending or awaiting replies, delaying metadata updates relative to your observation.
3. Retries, rollbacks, and restarts make **attempted reads** diverge from committed/written items.
4. After a JVM crash, final persisted metadata may lag behind what was actually read in memory.

Therefore, collect two categories of metrics:

- **Business/Batch counters:** `readCount`, `writeCount`, `commitCount`, `rollbackCount`, timestamps/exit status from `JobRepository`.
- **Read-stage instrumentation:** items returned directly by the reader, per-`read()` duration, reader errors, query latency, and bytes/s.

In dashboards, label clearly whether a series represents `items_read_attempted` or `items_read_committed` so rollbacks are never double-counted.

### Java Example: Instrumenting `ItemStreamReader` on the Manager

The wrapper below measures reader invocation latency using Micrometer and Spring Batch 5.x. It **delegates the entire `ItemStream` lifecycle** to the underlying reader so checkpoints are never accidentally dropped.

```java
import java.util.concurrent.TimeUnit;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.ItemStreamReader;

public final class ObservedReader<T> implements ItemStreamReader<T> {

    private final ItemStreamReader<T> delegate;
    private final Timer readLatency;
    private final Counter returnedItems;
    private final Counter readErrors;

    public ObservedReader(
            ItemStreamReader<T> delegate,
            MeterRegistry registry) {
        this.delegate = delegate;
        this.readLatency = Timer.builder("batch.manager.read.latency")
                .description("Duration of ItemReader.read calls")
                .register(registry);
        this.returnedItems = Counter.builder("batch.manager.read.returned")
                .description("Items returned by manager reader")
                .register(registry);
        this.readErrors = Counter.builder("batch.manager.read.errors")
                .register(registry);
    }

    @Override
    public T read() throws Exception {
        long startNanos = System.nanoTime();
        try {
            T item = delegate.read();
            if (item != null) {
                returnedItems.increment();
            }
            return item;
        } catch (Exception ex) {
            readErrors.increment();
            throw ex;
        } finally {
            readLatency.record(
                    System.nanoTime() - startNanos,
                    TimeUnit.NANOSECONDS);
        }
    }

    @Override
    public void open(ExecutionContext context) {
        delegate.open(context);
    }

    @Override
    public void update(ExecutionContext context) {
        delegate.update(context);
    }

    @Override
    public void close() {
        delegate.close();
    }
}
```

Example usage in a manager step:

```java
// Underlying reader is an ItemStreamReader<OrderInput> configured
// with proper query, sort key, and business checkpointing.
ItemStreamReader<OrderInput> measuredReader =
        new ObservedReader<>(sourceReader, meterRegistry);

// Pass measuredReader into the manager step's reader configuration.
// Do not share the same stateful sourceReader across multiple StepExecutions.
```

Configure the Micrometer beans and dependencies in a real application. The `returnedItems` counter tracks items returned per **invocation**, so it can recount after rollbacks/retries—unlike committed `readCount` and distinct target rows. The timer also measures the end-of-stream `null` read and exceptions; for P95 analysis, add separate timers for queries vs. EOF if needed.

Never tag every metric series with `jobExecutionId` or record IDs, which explodes cardinality; keep granular IDs in logs and tracing. The wrapper must not alter reader thread-safety semantics and must be registered properly with the step lifecycle.

## 5. Decomposing Latency: Why Is Reading Slow?

Average `read()` duration is not the same as database query time. A reader may fetch an entire page at once and then serve items rapidly from a buffer; per-item timings will show **many fast samples and occasional slow spikes**.

Analyze at least four layers:

| Layer | Symptoms | What to Inspect |
| --- | --- | --- |
| SQL/DB | Sequential scans, huge sorts, high rows-scanned-to-returned ratio | Query plan, indexes, buffer hits/misses, locks |
| Transport | High network RTT, tiny fetch size, TLS/connection overhead | DB client metrics, fetch size, round trips |
| Reader implementation | Per-item query/API call, heavy mapping, deep offset paging | Call-stack profiling, queries/item, page latency |
| Manager infrastructure | CPU throttling, GC, heap pressure, pool wait | JVM metrics, thread dumps, connection pool pending |

**Distinguish latency from throughput:** A source API taking 80 ms/request yet returning 1,000 items per call feeds data far faster than a 10 ms/request API returning one item. Measure real items/s and bytes/s, not just single-call latency.

When a reader uses lazy fetching, a stopwatch around `read()` captures application-level timing while SQL latency pinpoints the driver. Warm DB caches during microbenchmarks can artificially inflate read speeds; always test with representative data volumes and load.

## 6. Query Design Mistakes That Make the Manager Slower Over Time

### 6.1. Missing Index Matching Filter and Sort Order

Suppose the manager reads ready orders in ascending ID order:

```sql
SELECT id, customer_id, amount, currency
FROM orders
WHERE status = 'READY'
  AND id > :lastId
  AND id <= :highWatermark
ORDER BY id
LIMIT :pageSize;
```

This illustrates **keyset/range pagination**. Verify whether an index on `status` and `id` matches actual data distribution and query plans. Never add indexes blindly: indexes carry write, maintenance, and storage costs.

Inspect the query plan for a sample query in a test environment:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, customer_id, amount, currency
FROM orders
WHERE status = 'READY'
  AND id > 100000
  AND id <= 2000000
ORDER BY id
LIMIT 1000;
```

**Warning:** `EXPLAIN ANALYZE` **actually executes the query**. Against large production sources, ensure proper permissions and timing; for write queries, it can trigger real side effects. Inspect rows scanned, actual time, buffer I/O, sorts, and execution plan rather than assuming an index is used merely because it exists.

### 6.2. Deep `OFFSET` on Large Tables

Example:

```sql
SELECT id, amount
FROM orders
ORDER BY id
LIMIT 1000 OFFSET 5000000;
```

Many database engines must walk past huge numbers of rows before returning deep pages, causing throughput to decay as offset grows. One alternative is keyset pagination on a unique, stable, well-indexed sort key.

However, do not assume every Spring Batch `JdbcPagingItemReader` uses `OFFSET`: it builds queries by sort keys depending on the database/paging query provider. Inspect the **actual SQL generated by the reader** and check its query plan before concluding.

### 6.3. Unstable Reads While the Source Mutates

During a batch run, another workflow may change `status` from `READY` to another state or insert new orders. If the reader relies solely on a mutable filter and a `lastId` watermark, pagination can skip or miscount business records. Design for stability:

- Capture a `highWatermark` at the start of the run for a stable upper bound.
- Use a business snapshot or immutable ingestion source when repeatability is required.
- Use CDC offsets or a transactionally marked work-queue table when frequent updates occur.
- Define policies for **late arrivals**, updates, and deletes.
- Use a **unique** sort key—never rely on non-unique timestamps without a tie-breaker.

**Never tweak concurrency to mask snapshot/ordering bugs.** A fast reader returning wrong or duplicated items still fails batch requirements.

## 7. Choosing the Right Reader and Read Configuration

| Reader / Source | Strengths | Watch-Outs |
| --- | --- | --- |
| `JdbcPagingItemReader` | Paging and restart state via sort key/reader; convenient for large datasets | Sort key must be stable and unique; measure query plan and page size |
| `JdbcCursorItemReader` | Efficient sequential streaming with cursor/fetch size | Long-lived connection and cursor; driver/DB quirks, timeouts, restarts |
| File streaming reader | Reads record-by-record instead of loading whole file | I/O, parsing, encoding, seek/line offsets on restart |
| REST API paginated reader | No direct DB access required | Request quotas, cursor expiry, retries, snapshots, network |
| Cache-wrapped `ItemReader` | Cuts round trips in specific cases | Heap footprint, invalidation, consistency/restart |

Tunings to evaluate:

1. **Optimize SQL and indexes** for filters, sort keys, and real selectivity.
2. **Tune page size / fetch size** to cut network round trips without blowing heap or holding locks too long.
3. **Drop unneeded columns** before serializing items into messages.
4. **Use batch fetching** if the reader currently queries DB/APIs per item.
5. **Eliminate repeated lookup queries:** move enrichment to worker processors if beneficial and workers can access the lookup source.
6. **Split heavy scans into preprocessing** (snapshot/staging) before starting remote chunking if necessary.
7. **Manage connection pools:** ensure the manager has enough connections to read without starving other steps.

Re-measure **true end-to-end throughput** after any read tuning, not just queries/sec. For example, an oversized fetch size can speed up reading while retaining large buffers in heap and spiking GC, slowing manager message dispatch.

## 8. Chunk Size Does Not Replace Reader Throughput

Remote chunking uses chunk size `k` to set how many items ride in one request message (except the final chunk). For `N` items:

\[
M_{\text{requests}}\approx
\left\lceil \frac{N}{k}\right\rceil
\]

Example with 2,400,000 items:

| Chunk Size | Approx. Request Messages | Primary Impact |
| ---: | ---: | --- |
| 10 | 240,000 | Heavy send/receive and header overhead |
| 100 | 24,000 | Reasonable benchmark baseline for some workloads |
| 1,000 | 2,400 | Fewer messages, larger chunks, harder retries |
| 10,000 | 240 | Risks message limits, long tail latency, large heap |

Increasing `k` can help if the manager spends heavily on **per-message overhead** or round trips. But if `ItemReader.read()` returns only 650 items/sec due to slow source SQL, neither chunk size 100 nor 1,000 will turn it into 2,000 items/sec.

Measure three effects separately:

- **Slow reading:** total reader time scales linearly with items and barely changes with chunk size.
- **Slow sending:** high per-message send latency; larger chunks can amortize per-item overhead if payloads remain valid.
- **Reply/backpressure:** in-flight or pending-reply limits halt manager reading; larger chunks can lengthen each chunk and increase wait times.

Never bump chunk size merely because "workers look idle." Pinpoint the first congested stage accurately.

## 9. When the Manager Is Blocked by Replies/Backpressure, Not `ItemReader`

In some setups, the manager reads and dispatches fast enough yet **must wait for replies** or hits its in-flight chunk cap. Request rates then drop even though `read()` is fast.

Causal diagnostic flow:

```mermaid
flowchart TD
    A["Low request rate, workers underutilized"] --> B{"Is reader read() slow?"}
    B -->|"Yes"| C["Inspect SQL, fetch, API, connection pool"]
    B -->|"No"| D{"Is send/request latency high?"}
    D -->|"Yes"| E["Inspect serializer, broker, outbound adapter, payload"]
    D -->|"No"| F{"Are replies/in-flight blocked?"}
    F -->|"Yes"| G["Inspect reply queue, correlation, timeouts, workers"]
    F -->|"No"| H["Inspect job lifecycle, stop/pause, thread scheduling"]
```

### Cross-Check Evidence

| Observation | Cautious Conclusion |
| --- | --- |
| `read()` slow, send fast, no broker backlog | Evidence points to reader bottleneck |
| `read()` fast yet outbound send takes seconds | Evidence points to send/broker bottleneck |
| Workers done, reply queue growing | Reply path issue; inspect manager consumer |
| Workers not pulling chunks, huge request queue | Consumer/worker/target bottleneck |
| No new requests, manager waiting on Future/Condition | Chunk/reply coordination is blocking, not SQL |
| Stale `STARTED` metadata, no live process | Likely stale execution after crash; verify runtime before restart |

A missing `ChunkResponse` does not prove a worker failed to write to the target. Never re-dispatch data solely because a reply hasn't appeared; check delivery semantics, correlation, and idempotency.

## 10. Measure Feeder Capacity Instead of Counting Workers

To find the manager's maximum item-feeding rate, run two controlled measurements on **the exact same dataset**:

**Measurement A — Reader alone:** run reading with identical query, fetch/page size, and snapshot conditions into a lightweight sink to determine `R_read`. Do not measure on a few thousand cached rows if production processes millions.

**Measurement B — Full manager path:** read, serialize, dispatch to broker, and receive replies with representative workers/sink, measuring `R_manager` alongside per-stage timings.

If `R_read = 700` items/s and `R_manager = 650` items/s, the reader is strongly implicated as the bottleneck. If `R_read = 8,000` yet `R_manager = 650`, the bottleneck lies downstream of the reader (serialization, send, replies, memory, or coordination).

### Illustrative Metrics Profile

| Stage | Steady Throughput | Notes |
| --- | ---: | --- |
| Reader + mapper | 650 items/s | Slow source query |
| Serialize + outbound adapter | 5,000 items/s | Headroom available |
| Broker request/reply | ~10,000 items/s equiv. | Headroom available |
| 8 workers | 3,200 items/s | Headroom available |
| Target database | 4,000 items/s | Headroom available |

In this profile, adding workers yields negligible benefit. After optimizing the reader to 3,000 items/s, the pipeline advances toward roughly 3,000 items/s (assuming other stages hold capacity).

Conversely, if after reader optimization workers reach only 2,400 items/s total, workers become the new bottleneck. Tuning is a **measure–change–remeasure loop**, not endlessly cranking up one knob.

## 11. Why Adding Threads Inside the Manager Usually Fails

A manager `ItemReader` typically holds sequential state: a cursor, current page, last key, or file offset. **Reading the same stateful reader from multiple threads** risks duplicate items, skipped items, or corrupted checkpoints.

Commonly misunderstood fixes:

- **Adding threads to the manager**: does not turn one stateful reader into multiple independent readers.
- **`SynchronizedItemStreamReader`**: serializes access to a non-thread-safe reader, which **does not make a single reader faster** and actually serializes the read path.
- **Growing the worker pool**: expands only processing/writing capacity, not the manager-owned read stream.
- **Increasing `gridSize`**: is a partitioning concept, not a knob that splits a remote chunking reader.
- **Running multiple identical managers reading the full table**: causes duplicate processing and contention on `JobRepository` and targets unless partitions and `JobInstance`s are strictly isolated.

When the reader is an architectural ceiling unsolvable via SQL or caching, evaluate **remote partitioning** so workers read independent slices directly. That is a pattern change, not a remote chunking parameter tweak.

## 12. Splitting Reads Across Independent Domains

There are ways to scale reading while keeping correctness, each with different complexity trade-offs:

| Approach | Effect | Conditions and Limits |
| --- | --- | --- |
| Optimize single manager reader | Cuts query/read duration | Requires good index/scan plans to reduce latency |
| Pre-stage into immutable files/shards | Fast sequential reads from staging | Pays upfront ETL cost and needs clear snapshot/versioning |
| Run independent `JobInstance`s per slice | Multiple managers read disjoint slices | Must design identifying parameters, ranges, SLAs, and restarts |
| Local partitioning | Multiple readers/`StepExecution`s on JVM threads | Host and DB handle concurrency; `@StepScope` readers |
| Remote partitioning | Workers across hosts read partitions directly | Source supports concurrent readers; worker/repo/messaging infra |
| CDC or offset-based event ingestion | Processes only new/changed data instead of full scan | Must handle update/delete semantics, late arrivals, checkpoints |
| Workload reduction (early filter, incremental) | Reduces `N_run` | Requires crisp definition of in-scope records |

**Sometimes the best scaling choice is reading less data**, not adding machines. A nightly job scanning 100 million rows to find 500 thousand new rows should prioritize incremental reads, indexes, or CDC if business rules permit.

### When to Switch to Remote Partitioning?

- The reader is already tuned yet still falls short of target throughput.
- Data splits cleanly by range, file, or tenant, and workers can access the source.
- The source has sufficient IOPS and connections for parallel readers.
- Shipping item payloads through the broker in remote chunking is expensive.
- Partition naming, checkpointing, restartability, `JobRepository`, and concurrency limits are clearly designed.

Conversely, if the source database is already I/O-saturated, aiming ten worker readers at it will rarely improve throughput. Benchmark end-to-end rather than switching architectures blindly.

## 13. Managing Mutating Data When Speeding Up the Manager

Reader optimization must still guarantee **zero skipped or duplicated items** across restarts. Specifically:

1. **Keyset pagination:** sort keys must be unique and immutable, with a tie-breaker when sorting by timestamps.
2. **Snapshot boundary:** fix `highWatermark` or a business version before reading; later arrivals belong to the next run by contract.
3. **Checkpoint:** persist last processed key/offset accurately, never advancing the watermark past safely handled data.
4. **Late arrivals/updates/deletes:** require explicit policies; `created_at` does not always equal ingestion visibility time.
5. **Writer idempotency:** retries or crashes may cause items to be re-read; workers must suppress duplicate side effects.
6. **Retention/cleanup:** never purge source or staging rows before all chunks finish and are confirmed.

Example: a reader scans IDs 1 through 1,000,000, while another thread inserts a row whose ID falls below the current `lastId`. A keyset reader may never see that row. If source inserts can "backfill ID gaps," use snapshots or event tracking rather than relying purely on `id > lastId`.

### Do Not Confuse Read Checkpoints with Worker Commits

In remote chunking, manager reading/sending and worker writing occur in separate processes; there is **no default single database transaction** spanning reading, broker messages, and target rows.

A worker may commit results and lose the reply. The manager cannot infer "unwritten" from the absence of a reply. Restarts must design for redelivery and target-side idempotency.

Speeding up reading via read-ahead or prefetching increases in-flight items/chunks; account for loss/re-reading on manager crashes and bound memory usage. Never open unbounded queues to mask a bottleneck.

## 14. Retry/Restart and Extra Read Load

Several situations raise reader load while business item counts on dashboards appear flat:

| Situation | Impact on Manager / Read Path |
| --- | --- |
| Chunk send fails and retries | Clarify whether manager re-reads or resends in-flight payload |
| Worker finishes but reply is lost | May require reconciliation; redelivery duplicates writes if non-idempotent |
| Job rollback/restart | Reader may reopen at checkpoint and re-read some items |
| One bad data item triggers retries | Increases load and runtime with no rise in distinct items |
| Source API throttling / 429s | `read()` backs off, dropping read throughput |
| Late-arriving data or reprocessing | Actual `N_run` exceeds daily inserts |

Do not size capacity strictly from "2 million average new items/day" if jobs must catch up after outages. If a system ingests 2.4 million items/day, a two-day outage accumulates roughly 4.8 million backlog items on top of incoming traffic during recovery. A 2,500 items/s manager may satisfy normal schedules yet fail tight recovery SLAs.

When reporting throughput, track items **attempted to read**, items **checkpointed/committed**, distinct business keys **written successfully at target**, and request/reply retries separately. They are not guaranteed to match.

## 15. Practical Monitoring Across Manager, Broker, and Workers

A solid dashboard when diagnosing a slow-reading manager should include:

| Metric | Scope | Alert Hint |
| --- | --- | --- |
| `manager_read_items_per_second` | Manager | Below SLA-required throughput across consecutive windows |
| `manager_read_latency_p95` | Manager | Climbs under DB load, deeper paging, or connection waits |
| `manager_read_errors` | Manager | Rising SQL/API/fetch failures |
| `manager_send_latency_p95` | Manager | Reading is fast yet publishing stalls |
| `request_queue_depth` + age | Broker | Distinguishes starved queues from backed-up queues |
| `worker_active_consumers` | Worker | Workers receive little work despite available resources |
| `worker_chunk_duration_p95` | Worker | Surfaces slow workers or slow targets |
| `reply_pending_age` / correlation errors | Reply path | Manager waiting on responses |
| `manager_heap_gc` | JVM | Prefetch/serialization creating memory pressure |
| `source_db_query_p95`, connections pending | DB | Confirms true bottleneck at source |
| `job_duration`, committed items | JobRepository | End-to-end outcome verification |

Short decision flowchart:

```mermaid
flowchart TD
    A["Job misses throughput target"] --> B["Measure read() and read rate separately"]
    B --> C{"Reader < required throughput?"}
    C -->|"Yes"| D["Optimize SQL/fetch/snapshot/read path"]
    C -->|"No"| E["Measure serialize/send/reply/backpressure"]
    D --> F{"Optimized reader still insufficient?"}
    F -->|"Yes"| G["Reduce workload or try multiple readers/partitioning"]
    F -->|"No"| H["Remeasure full pipeline and source/target"]
    E --> H
    G --> H
```

Base all thresholds on baselines segmented by job type, dataset size, and peak traffic. Never treat `BATCH_STEP_EXECUTION.LAST_UPDATED` as a standalone heartbeat; a step handling long chunks or awaiting replies updates metadata infrequently.

## 16. Experiments to Validate Read-Path Optimization

Using the same representative workload, fix worker count, chunk size, and source/target limits. Then change one reader variable at a time:

| Experiment | Reader | Workers | Variables to Compare |
| --- | --- | ---: | --- |
| A | Current query | 4 | Baseline read/s, SQL latency, total duration |
| B | Optimized query + index | 4 | How much did the reader improve? |
| C | Controlled page/fetch size increase | 4 | Network calls, heap, GC, throughput |
| D | Fixed snapshot/high watermark | 4 | Correctness under concurrent inserts/updates |
| E | Optimized reader | 8 | Once reader is fast enough, do workers fall behind? |
| F | Optimized reader with broker latency | 8 | Does manager hit send/reply backpressure? |

Keep **actually measured** numbers in every row: p50/p95 throughput, total duration, errors, retries, rows read, rows written, query plans, and resource utilization. Never enter expected speedups as benchmark outcomes.

After optimizing, do not celebrate merely "reader rose from 650 to 4,000 items/s." If worker writers or the target DB cap out at 1,500 items/s, a 2,000 items/s SLA still fails. The bottleneck simply moved from the manager elsewhere.

### Finding the Saturation Point

Scale workers step-by-step across 1, 2, 4, and 8 instances (if infrastructure permits) and watch:

- Does request items/s rise with workers?
- Does `read()` slow down as workers contend on shared DB connections?
- Do request and reply queues grow?
- Do worker CPU or DB waits climb?
- Does end-to-end throughput sustainably approach or clear the target?

When scaling workers leaves request rate flat while the reader sits at its ceiling, that is strong evidence of a manager bottleneck. If request rate stays flat while the reader remains fast, investigate send/reply/backpressure first.

## 17. Case Study: Why Couldn't 12 Workers Finish on Time?

A job has these (hypothetical) measured numbers:

- Workload: **3,600,000 items**; deadline **30 minutes**.
- Manager reader: **900 items/second**.
- Each worker: **300 items/second** when supplied enough chunks.
- 12 workers deployed; broker and target DB sustain at least 4,000 items/second.
- Average item size 800 B with low send/reply latency.

Required throughput:

\[
R_{\text{required}}=
\frac{3,600,000}{30\times60}
=2,000\text{ items/second}
\]

Ideal aggregate worker capacity is `12 × 300 = 3,600 items/second`, yet end-to-end pipeline throughput is reader-capped at `900 items/second`:

\[
T_{\text{reader bound}}\ge
\frac{3,600,000}{900}=4,000\text{ seconds}
\approx66.7\text{ minutes}
\]

Consequence: the worker request queue stays shallow and many workers sit idle. Dropping from 12 workers to 6 while the reader still outputs 900 items/second leaves total duration nearly unchanged—further confirming a reader bottleneck.

### Option 1 — Optimize the Reader

Suppose tuning indexes, predicates, and fetch size pushes the reader to **2,600 items/second sustained**. Provided other stages retain capacity, minimum read time is roughly:

\[
3,600,000 / 2,600 \approx 1,385\text{ seconds}
\approx 23.1\text{ minutes}
\]

This can meet the 30-minute SLA **if** startup, retries, tail latency, and remaining stages combined stay under roughly 6.9 minutes. Confirm with end-to-end measurement.

### Option 2 — Switch to Remote Partitioning

If SQL tuning still stalls at 900 items/s due to a single sequential cursor/reader, yet the source DB supports independent range scans, remote partitioning can split the workload by ID or tenant so workers read directly. Still, 4 readers do not automatically guarantee 3,600 items/s: total DB IOPS, indexes, and connection pools remain hard limits.

### Option 3 — Reduce Data Read Volume

If the job re-scans 3.6 million items only to process 900 thousand new/changed records, switching to incremental/CDC reduces the requirement to:

\[
900,000 / (30 \times 60) = 500\text{ items/second}
\]

A 900 items/s reader then clears the bar without adding workers, provided watermark/CDC logic handles updates, deletes, and late arrivals accurately.

**Never choose an option from a single calculation.** Choose based on correctness, restartability, and representative benchmarks.

## 18. Common Optimization Mistakes

1. **Only adding workers:** the reader stays blocked and workers sit idle.
2. **Assuming an empty queue means slow reading:** overlooking send/reply backpressure and in-flight caps.
3. **Using `readCount` alone as a real-time gauge:** metadata reflects lifecycle/commit boundaries and can lag.
4. **Sharing one stateful reader across multiple threads:** causing races, duplicates, or skipped items.
5. **Raising chunk size unboundedly:** fails to speed up SQL reading while inflating payloads, timeouts, and retry costs.
6. **Tuning SQL without checking query plans:** indexes go unused or every slice still full-scans.
7. **Using deep `OFFSET` across every page:** read cost worsens on later pages.
8. **Omitting a snapshot/high watermark:** fast reads miss newly arriving or mutated records.
9. **Unbounded prefetch into heap:** manager hits GC pauses or OOM, erasing read speedups.
10. **Benchmarking only with a warm DB cache:** production performance drops sharply.
11. **Not re-measuring workers/target after tuning the reader:** the bottleneck shifts to DB/APIs and the job still misses SLAs.
12. **Restarting based only on message/reply counts:** missing chunks that committed with lost replies.
13. **Running multiple managers scanning overlapping inputs:** creating uncontrolled duplicate processing.
14. **Adding readers to an already I/O-saturated source DB:** total throughput may drop due to contention.

## 19. Practice Exercise: Pinpointing the True Cause

A system processes 2,880,000 items in **24 minutes**, with 1 KB per serialized item. The manager sends 200-item chunks, and four workers can each process 700 items/second when fed sufficiently.

Operators measure:

| Metric | Observed Result |
| --- | ---: |
| Manager `read()` | Steady average 750 items/second |
| Serialize/send capacity | 5,000 items/second |
| Broker request capacity | 6,000 items/second |
| Aggregate worker capacity | 2,800 items/second |
| Sustainable target | 3,500 items/second |
| Request queue | Very little backlog |

**Questions:**

1. What throughput does the SLA require?
2. According to the capacity model, which stage is the bottleneck?
3. What is the minimum duration if the reader stays unchanged?
4. Should you scale workers from 4 to 8 first?
5. If the reader is tuned up to 2,500 items/second, what becomes the next tightest constraint?
6. If after tuning the request rate stays 750 items/second while the `read()` timer shows 2,500 items/second, which layer should you investigate?

**Solution hints:**

- SLA requires `2,880,000 / (24 × 60) = 2,000 items/second`.
- The 750 items/second reader is the lowest figure, clearly the primary bottleneck candidate from observed data.
- Minimum time is `2,880,000 / 750 = 3,840 seconds = 64 minutes` (excluding overhead).
- Scaling workers is unwarranted because workers already have spare capacity, the request queue has no backlog, and the reader isn't feeding enough items.
- Once the reader reaches 2,500 items/second against 2,800 worker, 3,500 target, and 6,000 broker: the manager reader **remains the smallest link**, though it now clears the 2,000 target and needs end-to-end measurement for headroom.
- If the reader timer is fast yet request dispatch remains slow, investigate serialization/sending, broker adapters, replies/in-flight limits, thread scheduling, and transaction coordination first.

Follow-up exercise: suppose the reader drops to 1,200 items/second when the DB runs concurrently with another ETL job. Rebuild the capacity plan for **peak concurrency hours** instead of isolated single-job measurements.

## 20. Operational Checklist When Suspecting a Slow-Reading Manager

- [ ] Defined total item count and minimum throughput needed for the batch window/SLA.
- [ ] Measured `ItemReader.read()` independently, tracking returned items, query latency, and per-page behavior.
- [ ] Distinguished attempted reads from `StepExecution.readCount` and committed target output.
- [ ] Instrumented serialize/send, request/reply queues, in-flight chunks, and correlation.
- [ ] Verified workers are idle due to starved requests rather than consumer/adapter failures.
- [ ] Verified SQL plans, indexes, fetch sizes, and page sizes on representative data, not guesswork.
- [ ] Configured unique sort keys, snapshot/high watermarks, checkpoints, and late-arrival policies on the reader.
- [ ] Ensured stateful readers are never shared across threads without strict thread-safety guarantees.
- [ ] Measured source/target, JDBC pools, CPU, heap, GC, and API rate limits when raising concurrency.
- [ ] Tested worker crashes, lost replies, manager restarts, and target-side idempotency.
- [ ] Increased chunk size only when per-message overhead is the bottleneck and payloads stay within broker limits.
- [ ] Compared single-reader tuning, workload reduction, and local/remote partitioning based on true bottlenecks.
- [ ] Collected end-to-end metrics after every change without trading correctness for speed.

## 21. References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): remote chunking model and conditions where the manager reader does not bottleneck.
- [Spring Batch Reference — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): request/reply channels and manager–worker design.
- [Spring Batch Reference — Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): chunk lifecycle and transaction boundaries.
- [Spring Batch Reference — Database Readers](https://docs.spring.io/spring-batch/reference/readers-and-writers/database.html): cursor/paging readers and read parameters.
- [Spring Batch Reference — JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): metadata, state, and restarts.
- [Spring Batch Reference — Scaling Through Partitioning](https://docs.spring.io/spring-batch/reference/scalability.html#partitioning): when multiple independent readers/workers are needed instead of one manager reading everything.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): measuring latency with `Timer`.
- [PostgreSQL Documentation — EXPLAIN](https://www.postgresql.org/docs/current/sql-explain.html): interpreting query plans and `EXPLAIN ANALYZE` caveats.

> **Key takeaway:** Remote chunking **does not scale input reading** merely by adding workers. Whenever the manager's `R_read` falls below required throughput, the whole job slows down even if the broker and workers sit idle. Measure the reader separately, rule out send/reply backpressure, optimize queries and data consistency, and if read limits persist, reduce workload or switch to partitioning so workers read directly. The ultimate goal is **end-to-end throughput meeting SLAs with accurate retry/restart data correctness**.
