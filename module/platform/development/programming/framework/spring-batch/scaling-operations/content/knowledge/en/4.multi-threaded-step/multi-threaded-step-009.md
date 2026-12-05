# Evaluating a Multi-Threaded Step for a Workload

## 1. Problem: Should You Add Multiple Threads to a Step?

A Spring Batch job processing several million records daily can exceed its operational window. Attaching a `TaskExecutor` to a step is one way to increase concurrency within the same JVM, yet **it is not the first optimization for every slow job**. If data reading or writing is the bottleneck, or if business rules require preserving order, adding threads can make the system slower, corrupt data, or make restarts hard to control.

In the **SPRING_BATCH_SCALING_OPERATIONS** module, choosing among a multi-threaded step, parallel steps, local/remote chunking, and partitioning must rely on **measured metrics**, actual CPU/I/O/DB resources, item independence, thread safety, and retry/restart capability.

**Goal:** after this lesson, you can answer these questions:

1. Does the workload actually contain enough parallelizable work?
2. Is the project using **Spring Batch 5.x or 6.x**, and which part of the step truly runs in parallel?
3. Can the `ItemReader`, `ItemProcessor`, `ItemWriter`, transactions, and target systems withstand concurrency?
4. Is the speedup worth the CPU, RAM, DB connections, locks, and restart risk?
5. When is a multi-threaded step no longer suitable, and when should you move to partitioning or a distributed architecture?

## 2. First: Distinguish Spring Batch Mechanics by Version

The same `taskExecutor(...)` call exists, yet **the execution model changed in Spring Batch 6.x**:

| Aspect | Spring Batch 5.x | Spring Batch 6.x |
| --- | --- | --- |
| Work dispatched to worker threads | **Chunks** can read, process, write, and commit concurrently | **`ItemProcessor`** can run concurrently; standard multi-threaded step reader and writer run sequentially |
| Thread safety | Audit reader, processor, writer, and shared chunk state | Processor must be thread-safe; reader/writer run sequentially in this model yet still need clean restarts |
| Completion order | Chunks can commit out of order | Processors can finish out of order; never infer business order from completion order |
| Chunk transaction | Chunk runs on the chunk's worker thread | Transaction on the coordinator thread **does not propagate** to processor worker threads |
| Concurrency limit | Legacy `throttleLimit` mechanism (default 4), deprecated since 5.0 | Control via executor and mechanisms aligned with the new model |
| If full chunk parallelization is needed | Multi-threaded step already provides chunk concurrency | Look into **local chunking** or **partitioning** |

**Important consequence:** in Spring Batch 6.x, if `ItemWriter` consumes 80% of runtime and has hit the database ceiling, giving the processor a 16-thread pool cannot turn the writer into 16 parallel writers. Conversely, if the processor calls a blocking API and items are independent, raising concurrency can shrink overall wait time.

`@StepScope` binds objects to `StepExecution`, **not one bean per thread**. Therefore, you cannot rely on `@StepScope` to prove a processor with mutable fields is thread-safe.

> **Scope of application:** When using Spring Batch 5.x, audit stateful readers/writers with strict rigor. When using 6.x, never directly carry over the "one chunk per thread" assumption from 5.x examples.

## 3. Analyze the Workload Before Changing Code

Proper performance measurement separates three types of time:

- **Work time:** CPU data transformation, normalization, computation, encryption, business validation.
- **Wait time:** database queries/writes, HTTP, file I/O, brokers, locks, connection pools.
- **Coordination overhead:** task/thread creation, queuing, GC, transaction begin/commit, metadata, and retries.

Across `ItemReader` → `ItemProcessor` → `ItemWriter`, diagnostic questions locate the bottleneck:

| Observation target | What to measure | Diagnostic hint |
| --- | --- | --- |
| Reader | Items/s, query duration, page/cursor reads, connection waits | Sequential reader or slow SQL may cap the entire step |
| Processor | CPU/item, HTTP wait time, P95/P99 latency, API errors | If independent and dominant in runtime, concurrency may help |
| Writer | Batch write latency, commit time, lock waits, deadlocks | If DB is already congested, more threads usually worsen contention |
| JVM | CPU/core, heap, GC pauses, active threads, task queue | Too many workers can shift time into GC or scheduling |
| Infrastructure | Container CPU quota, DB connection pool, API rate limits | Never treat host-machine cores or connections as the job's private budget |
| Batch metadata | `readCount`, `writeCount`, `filterCount`, `skipCount`, retries, duration | Always reconcile against distinct destination data, not just step counters |

### 3.1. Throughput, Latency, and Deadlines

```text
throughput (items/s) = successfully processed items / completion time (seconds)

target throughput = items to process / allowed time window
```

Example: needing to process **1,200,000 items in 30 minutes**, target throughput is:

```text
1,200,000 / (30 × 60) ≈ 667 items/second
```

If the single-threaded run achieves only 300 items/s, you must find a way to speed up by at least ~2.23x. Yet 667 items/s is not proof that you need exactly three threads: actual speedup depends on how serial/parallel work overlaps, transaction overhead, and downstream limits.

**Single-item latency can rise while total throughput improves.** When comparing runs, report total throughput, P95 latency, and task queue depth together; looking solely at total runtime can mask an overloaded API or DB.

### 3.2. Estimating the Theoretical Ceiling in Spring Batch 6.x

If the reader supplies at most `R_read` items/s, the writer persists at most `R_write` items/s, and the processor averages `t_process` seconds/item across `N` concurrent worker tasks, a simple steady-state pipeline estimate is:

```text
Theoretical max throughput ≲ min(R_read, N / t_process, R_write)
```

Example:

| Component | Measured capacity |
| --- | ---: |
| Sequential reader | 1,800 items/s |
| Processor | Avg 20 ms/item, 4 workers ≈ 200 items/s |
| Sequential writer | 650 items/s |

With 4 workers, the processor is likely the bottleneck near **200 items/s**. Scaling up to 16 workers lifts theoretical processor capacity to ~800 items/s, yet the pipeline remains capped by the writer at **650 items/s**. These numbers ignore overhead, variance, and retries; use them as **directional estimates**, not a substitute for benchmarking.

If the bottleneck sits in the sequential writer/reader in Batch 6.x, consider **local chunking**, **local partitioning**, or SQL/batch-write optimization; adding processor workers does not solve a sequential bottleneck.

## 4. Conditions Where a Multi-Threaded Step Fits

Use this "green/red light" checklist to evaluate before writing configuration:

| Criterion | Green light (good fit) | Red light (stop and redesign) |
| --- | --- | --- |
| Item independence | Each item processes standalone without prior item results | Order-dependent, running balance calculations, or global sequences |
| Processing share | CPU-bound or I/O-bound processor takes significant time | Parallelizable portion is tiny compared to reads/writes |
| Thread safety | Stateless processor, thread-safe clients | Shared mutable map/counter/cursor/session |
| Target data | Unique keys, upserts, or clear idempotency | Retries can trigger duplicate payments or postings |
| Transactions | Clear awareness of whether side effects live in processor or writer | Processor implicitly relies on chunk transaction on another thread |
| Downstream | DB/API has headroom under higher concurrency | DB pool full, 429s/rate limits, high lock waits |
| Restart | Safe rerun semantics despite out-of-order completion | Checkpoint uses a single `lastProcessedId` ignoring uncommitted items |
| Operations | Benchmarked, instrumented, and load-tested | Decisions based purely on thread/CPU counts |

**Immediate anti-pattern example:** processing account balance movements in strict chronological order. If a later item depends on the balance produced by an earlier item, arbitrary parallel execution yields wrong results. You can design **partitioning by account**, keeping processing sequential within each account while running different accounts in parallel. That is a data-partitioning problem, not merely a thread pool setting.

## 5. Configuring a Bounded Trial

Start from a **single-threaded baseline**, then run a trial with a bounded pool. Examples below omit imports and the `InvoiceRow`/`InvoiceRecord` models. For Spring Batch 6.x, configure the step using:

### 5.1. Bounded Thread Pool

```java
@Bean("batchProcessorPool")
ThreadPoolTaskExecutor batchProcessorPool() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setThreadNamePrefix("batch-processor-");
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(32);
    // Saturation policy must be tested together with the step.
    return executor;
}
```

This pool reuses up to four workers and queues at most 32 waiting tasks. **The queue does not increase executing tasks.** If both the pool and queue fill up, tasks may be rejected; submission rejections must be distinguished from business exceptions inside `ItemProcessor`.

### 5.2. Spring Batch 6.x Step

```java
@Bean
Step processInvoices(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InvoiceRow> reader,
        ItemProcessor<InvoiceRow, InvoiceRecord> processor,
        ItemWriter<InvoiceRecord> writer,
        @Qualifier("batchProcessorPool") TaskExecutor taskExecutor) {

    return new StepBuilder("processInvoices", jobRepository)
            .<InvoiceRow, InvoiceRecord>chunk(100)
            .transactionManager(transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .taskExecutor(taskExecutor)
            .build();
}
```

**Understand accurately:** multiple `process(...)` calls can run concurrently; the standard Batch 6.x step's reader and writer still run sequentially. `chunk(100)` is the chunk size, **not the thread count**.

The easiest processor pattern to control is **stateless**:

```java
@Bean
ItemProcessor<InvoiceRow, InvoiceRecord> invoiceProcessor() {
    return row -> {
        BigDecimal total = row.amount().subtract(row.discount());
        return new InvoiceRecord(row.id(), total);
    };
}
```

Values live strictly in local variables; logic touches no shared fields, connections, `EntityManager`, or mutable `HashMap`. If caching/shared state is mandatory, verify concurrent library support and the business semantics of concurrent updates.

### 5.3. Syntax and Notes for Spring Batch 5.x

Spring Batch 5.x passes the transaction manager to `chunk`:

```java
return new StepBuilder("processInvoices", jobRepository)
        .<InvoiceRow, InvoiceRecord>chunk(100, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .taskExecutor(taskExecutor)
        .build();
```

In 5.x, **chunks** can run concurrently, so readers/writers must also be checked for multithreaded access. Readers holding cursors/file offsets can read duplicates or skip records if multiple threads mutate state. `SynchronizedItemStreamReader` can guard `read()` when used properly, yet **does not guarantee safe restarts** if chunks commit out of order.

Version 5.x also has the legacy `throttleLimit` defaulting to 4; this API has been **deprecated since 5.0**. An 8-thread pool may not run 8 concurrent chunks if this limit remains active. Never copy legacy `throttleLimit` settings into Spring Batch 6.x.

> This is **illustrative code for benchmarking**. In real runs, declare a `Job`, datasource-backed reader/processor/writer, transaction manager, and proper Spring Boot configuration. Test one concurrency mechanism per benchmark pass so approaches do not contend on shared resources.

## 6. Data Correctness Is a Mandatory Criterion

A faster job that **drops items, writes duplicates, or corrupts order** is a failure, regardless of how much throughput grew.

### 6.1. Race Conditions and Shared Mutable State

Example of an unsafe processor:

```java
class UnsafeProcessor implements ItemProcessor<InvoiceRow, InvoiceRecord> {
    private int sequence = 0; // Shared mutable field

    @Override
    public InvoiceRecord process(InvoiceRow row) {
        return new InvoiceRecord(row.id(), ++sequence);
    }
}
```

Multiple threads incrementing `sequence` can lose updates. Swapping in `AtomicInteger` fixes only **counter atomicity**, not input-ordered numbering. If sequence numbers are a business constraint, allocate them in the database or use a controlled sequential/partitioned strategy.

### 6.2. Transactions Do Not Propagate to Worker Threads

Spring transactions use thread-bound context. In a **6.x** multi-threaded step, a processor running on a worker thread **does not automatically join the coordinator thread's chunk transaction**. Therefore:

- `@Transactional(propagation = MANDATORY)` on a processor can fail because the worker thread has no active transaction.
- If the processor sends HTTP requests or writes outside the DB, a writer rollback will not undo those side effects.
- Prefer pure data transformation in the processor and transactional writes in the writer; if the processor needs its own transaction, configure it deliberately via `TransactionTemplate` or `@Transactional` through a Spring proxy and manage consistency carefully.

### 6.3. Idempotency, Retry, and Checkpoints

In Batch 5.x, chunks can commit out of order; chunk IDs 201–300 may finish before IDs 101–200. Saving `lastProcessedId=300` and skipping all IDs ≤ 300 on restart will lose 101–200 if that chunk never committed.

Conditions to verify:

1. **Unique business key** at the sink, e.g., `invoiceId` plus `sourceVersion` if needed; use appropriate unique constraints/upserts.
2. **Conditional retries**: transient errors differ from permanent data errors. For API errors, set timeouts/backoff and bound concurrency; never blindly retry when side effects might already have succeeded.
3. **Semantically accurate checkpoints**: state must reflect committed units, not the highest item ID ever read/processed.
4. **Restart testing**: interrupt the job while some chunks have completed and others are in flight; rerun and reconcile **distinct** record counts and business values.
5. **`JobRepository`** persists Batch state, but does not guarantee "exactly once" for HTTP/file/external side effects.

Never treat `saveState(false)` or synchronizing `read()` as a universal answer to every restart problem. The right approach depends on reader traits, transaction scope, and source/sink semantics.

## 7. Evaluating Resource Limits and Backpressure

A 4-thread pool caps workers **of one executor**, not system-wide application concurrency:

| Scope | Example | What to watch |
| --- | --- | --- |
| Single pool | `core=max=4` | At most 4 pool workers, though `CallerRunsPolicy` can make the submitting thread run extra tasks |
| Multiple pools | 3 jobs, each with pool 4 | Up to 12 workers inside the same JVM |
| Multiple pods | 5 pods, each with pool 4 | Up to 20 workers cluster-wide when all are loaded |
| Database | 12-connection JDBC pool | Shared across writer, reader, `JobRepository`, and other jobs |
| API | 300 req/s or 8 concurrent requests | Enforce limits/rate control at **the API tier**, not just a single pod's pool |

A bounded queue absorbs short bursts. If tasks arrive continuously faster than they finish, the queue fills up. With `ThreadPoolTaskExecutor`, the default raises `TaskRejectedException`. Pick an observable overload behavior:

- **Throttle submission** or concurrent job count if upstream can wait.
- **Cap concurrency and rate** at critical downstreams, such as HTTP clients or DB pools.
- **Reduce pool size** if adding threads raises deadlocks/429s/GC.
- Never choose `DiscardPolicy` or `DiscardOldestPolicy` for completeness-required processing.
- Use `CallerRunsPolicy` only after testing, because tasks run on the submitting thread and alter transaction/context assumptions.

**Pool size is a budgeting mechanism**, not a guarantee of step success; measure queue depth, rejected tasks, CPU, DB waits, latency, and correctness together.

## 8. Controlled Benchmarking: An Illustrative Dataset

Suppose there are **600,000 invoices**, identical data source, identical logic, and identical infrastructure. The table below presents **hypothetical numbers for learning analysis**, not an official benchmark:

| Workers | Runtime | Approx. throughput | Speedup |
| ---: | ---: | ---: | ---: |
| 1 | 2,400 s | 250 items/s | 1.00× |
| 2 | 1,320 s | 455 items/s | 1.82× |
| 4 | 780 s | 769 items/s | 3.08× |
| 8 | 720 s | 833 items/s | 3.33× |
| 16 | 850 s | 706 items/s | 2.82× |

Scaling 4 → 8 workers saves only **60 seconds**. Scaling to 16 actually slows down, likely from contention or downstream saturation. If the SLA is **15 minutes**, pool 4 already satisfies it; picking 8 needs concrete justification (deadline margin, run-to-run variance, resource cost, other jobs).

### 8.1. Building a Fair Comparison Process

1. Run a **single-threaded baseline** on representative data; record duration, accurate item count, CPU/heap/GC, transactions, and DB/API latency.
2. Test pool levels 2–4–8 with **the exact same input, chunk size, version, DB config, and API config**; defer queue/chunk-size tuning to a separate round.
3. Repeat each level enough times to expose variance from caches, JVM warm-up, data, and infra; record medians or ranges, never cherry-pick the fastest single run.
4. Record `activeCount`, `poolSize`, queue depth, rejections, throughput, error/retry counts, DB pending connections, lock waits, and P95 API latency.
5. Reconcile `readCount`, `writeCount`, `filterCount`, `skipCount`, and **distinct** output IDs. Counters alone miss many business bugs.
6. Re-test while **two jobs run concurrently**, not just one job in an empty environment; verify shared resource quotas.
7. Intentionally kill mid-run and restart; evaluate duplicates/losses, recovery time, and impact of in-flight tasks.

### 8.2. An Immediately Visible Metric

```java
void observePool(ThreadPoolTaskExecutor pool) {
    int workers = pool.getPoolSize();
    int busy = pool.getActiveCount();
    int waiting = pool.getThreadPoolExecutor().getQueue().size();

    // Export workers, busy, waiting as time-series metrics.
    // Combine with duration, successful items, retries, and DB/API latency.
}
```

When `busy ≈ workers` continuously and the queue grows, a backlog is forming. Yet `queueSize` alone is insufficient: a zero queue can reject tasks, while a long queue can appear briefly during fast reader bursts. Watch **trends** and companion bottlenecks.

## 9. Architecture Selection Rules After Benchmarking

```mermaid
flowchart TD
    A[Job slow or breaching deadline] --> B{Have baseline and identified bottleneck?}
    B -->|No| C[Measure CPU, I/O, DB, API, throughput, correctness]
    C --> B
    B -->|Yes| D{Items independent and processor parallelizable?}
    D -->|No| E[Keep sequential, redesign data boundaries / parallel steps]
    D -->|Yes| F{Do reader/writer or transactions block it?}
    F -->|No| G[Try multi-threaded step with bounded executor]
    F -->|Yes| H[Consider local chunking or partitioning]
    G --> I{Meets SLA, accurate data, enough headroom?}
    I -->|Yes| J[Operate with metrics, retry/restart tests]
    I -->|No| K{Sequential bottleneck or need multiple machines?}
    K -->|Sequential| H
    K -->|Multiple machines| L[Appropriate remote partitioning / remote chunking]
```

| Scenario | Approach worth trying |
| --- | --- |
| Moderate data, processing requires strict ordering | Single-threaded step or order-preserving partitioned design |
| Many independent items, heavy processor, infra headroom | Multi-threaded step |
| Batch 6.x bottlenecked by sequential reader/writer, need full chunks split | Local chunking or partitioning |
| Distinct, independent business stages | Parallel steps via split/flow |
| Dataset splittable by ID/date/tenant, isolated checkpoints needed | Local partitioning with per-partition `StepExecution` |
| Must utilize CPU/RAM across multiple nodes with broker/ops readiness | Remote partitioning or remote chunking |
| Must offload an entire step to worker nodes (supported versions) | Remote step execution |

**Adding threads and splitting data are two different things.** A multi-threaded step still has only one `StepExecution` for that step; partitioning creates dedicated `StepExecution`s per slice. When isolated checkpoints are needed or you want to avoid a shared mutable reader, partitioning is usually easier to govern.

## 10. Real-World Scenario: 1.2 Million Records in 30 Minutes

A company must normalize **1,200,000 transactions in 30 minutes**. Baseline is 300 items/s, so throughput must reach roughly 667 items/s. The processor calls a customer-lookup API; reader and writer use PostgreSQL.

**Initial findings:**

- Reader achieves 1,500 items/s measured alone.
- Processor averages 15 ms/item, mostly network wait; each worker should serve roughly 67 items/s without contention.
- Writer achieves 900 items/s uncontended.
- The backend API caps **500 requests/s across all application clients**.

If every item calls one API, even setting pool 16 or 32 leaves the **500 requests/s API quota below the 667 items/s SLA**. The right conclusion is not "raise the pool further," but change the design: request more quota, use a batch API, cache valid lookups, reduce calls/item, or renegotiate the deadline.

**If the API quota is legitimately raised**, the next step is starting with a pool of 8–12 processor tasks, benchmarking P95 latency, rate limits, DB lock waits, and post-restart outputs. Then select the level meeting the SLA with headroom rather than treating 12 as an absolute magic number.

Before production, kill the job right after some transactions commit to the DB; verify unique keys and upserts ensure restarts do not insert duplicate rows. If the workload must compute balances in order, partition by account or serialize within each group—never let threads process transactions for the same account arbitrarily.

## 11. Common Evaluation Mistakes

| Claim | Correction |
| --- | --- |
| "If CPU isn't full, adding threads is guaranteed to be faster." | Bottleneck may be DB, API, locks, or sequential pipeline segments. |
| "With 8 workers, reader, processor, and writer all have 8 copies." | False for standard Batch 6.x multi-threaded steps. |
| "A pool of 4 means at most 4 tasks cluster-wide." | Every pool/pod has its own budget, plus other jobs and clients. |
| "`chunk(100)` means 100 items run in parallel." | Chunk size is items per chunk, not worker count. |
| "`@StepScope` creates one processor per thread." | Scope follows step execution and can still share state across threads. |
| "If the writer wrote 600,000 items, there are definitely 600,000 unique IDs." | Reconcile destination data, skips/retries, and business identifiers. |
| "Increasing concurrency doesn't affect transactions." | Transactions are thread-bound, critical in Batch 6.x. |
| "Thread-safe equals restart-safe." | Concurrent access safety is distinct from checkpoint/replay correctness. |
| "One fast benchmark run suffices to pick pool size." | Multiple runs, concurrent load, failure tests, and headroom are required. |
| "The executor automatically guarantees exactly-once." | Idempotency/unique keys, transactions, and proper recovery are still needed. |

## 12. Pre-Rollout Decision Checklist

- [ ] Confirmed Spring Batch 5.x/6.x and exact `taskExecutor(...)` semantics.
- [ ] Captured a single-threaded baseline with representative data and explicit SLA.
- [ ] Broken down read, process, write, commit, and API/DB wait durations.
- [ ] Confirmed items run independently; ordering/transaction requirements documented.
- [ ] Processor is thread-safe; reader/writer match version rules with no unsafe shared state.
- [ ] Bounded pool/queue, rejection policy, and saturation monitoring configured.
- [ ] Concurrency accounted across all jobs, pools, pods, DB, and API quotas.
- [ ] Results reconciled by unique business keys, not throughput metrics alone.
- [ ] Appropriate retry/backoff configured; tested crash/restart and idempotency.
- [ ] Load-tested repeatedly, measuring P95/P99, CPU, RAM/GC, DB locks, and throughput.
- [ ] Plan in place to move to local chunking/partitioning if reader/writer bottlenecks appear.
- [ ] Final configuration meets SLA with headroom and stable operability.

## References

- [Spring Batch — Scaling and Parallel Processing (6.x)](https://docs.spring.io/spring-batch/reference/scalability.html): new multi-threaded step, processor transactions, local chunking, and partitioning.
- [Spring Batch — Scaling and Parallel Processing (5.2)](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): parallel chunks, `throttleLimit`, and thread-safety limits.
- [Spring Batch — Item Reader and Writer Implementations (5.2)](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-reader-writer-implementations.html): stateful readers, `SynchronizedItemStreamReader`.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `TaskExecutor` and pool management.
- [Spring Framework — ThreadPoolTaskExecutor API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html): concurrency/queue settings and runtime metrics.

**Takeaway:** evaluating a multi-threaded step must begin with measurement and data correctness. A multi-threaded step fits when work truly parallelizes, items are sufficiently independent, and downstreams have headroom. Once you hit reader/writer limits or need independent checkpoints, switch to an appropriate data-splitting mechanism instead of endlessly adding threads.
