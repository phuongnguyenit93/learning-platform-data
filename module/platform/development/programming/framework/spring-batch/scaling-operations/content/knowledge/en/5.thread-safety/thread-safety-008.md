# Local Variables and Per-Item Data in Spring Batch

## Lesson Objectives

In the **Thread Safety** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we examine a core principle when scaling throughput for large data workloads: **using local variables and per-item data to minimize shared mutable state**. This principle helps across multi-threaded steps, parallel steps, partitioning, and distributed workers, but works only when you clearly understand which objects are actually shared.

After this lesson, you will be able to:

- Distinguish a per-invocation local variable from instance fields, static fields, singleton beans, `ThreadLocal`, and references to mutable objects.
- Design a stateless `ItemProcessor` that produces new outputs from input items without mutating shared state.
- Identify **item ownership** across reader → processor → writer, especially with multiple threads or asynchronous processing.
- Understand the limits of `@StepScope`: suitable for isolating state per `StepExecution`, yet does not automatically create one reader per thread inside the same multi-threaded step.
- Verify thread safety, transactions, retry/restart, ordering, and performance on realistic data before scaling concurrency.

> **Illustrative version:** Spring Batch **5.2.x**, Java 17+, and Spring Framework 6.x. Code snippets focus on item processing principles and omit full application dependencies/imports or infrastructure. When using APIs from other versions, consult the matching Javadoc.

## 1. What Do Local Variables Mean in a Multi-Threaded Environment?

Consider a `process` helper method:

```java
BigDecimal calculateNetAmount(
        BigDecimal grossAmount,
        BigDecimal fee) {

    BigDecimal netAmount = grossAmount.subtract(fee);
    return netAmount.setScale(2, RoundingMode.HALF_EVEN);
}
```

Each method invocation has **semantically separate parameter and local variables**. Two threads calling `calculateNetAmount` concurrently do not overwrite a shared `netAmount` variable. Moreover, `BigDecimal` is immutable; `subtract` returns a new value, so this example needs no locks.

Contrast this with a mutable field:

```java
@Component
class UnsafeNetAmountCalculator {
    private BigDecimal lastNetAmount = BigDecimal.ZERO;

    BigDecimal calculate(BigDecimal gross, BigDecimal fee) {
        lastNetAmount = gross.subtract(fee);
        return lastNetAmount; // Another thread may have just written the field.
    }
}
```

If that bean is a singleton (the default for `@Component`), two threads can interleave writes to `lastNetAmount`. Thread A's return value may be the value Thread B just wrote. There is no business reason to store a temporary result in a field, so the best fix is to **delete the field** and use a local variable.

### Comparing Storage Locations and State Scope

| Data location | Who can access it? | Risk |
| --- | --- | --- |
| Local primitive variable like `long count` in one call | Code inside that call, unless exported elsewhere | Typically no race with other calls |
| Local reference to a **newly created, non-escaping** object | Only the owning thread/invocation | Typically safe if no internal sharing exists |
| Local reference to a **shared mutable** object | Multiple invocations may point to the same instance | Still races even though the reference variable is local |
| Instance field of a singleton bean | Threads, steps, and jobs using that bean | Races, cross-`JobExecution` contamination |
| Static mutable field | Callers sharing the class within the classloader | Wide sharing, hard to isolate |
| `ThreadLocal` | Current thread within one JVM | State leaks on thread-pool reuse; lacks propagation and checkpoints |
| `StepExecutionContext` | State of a single `StepExecution` | Good for properly scoped checkpoints; not a multi-thread atomic counter |
| Shared DB table / object store | Multiple processes and JVMs | Requires transactions, unique keys, locking, and idempotency |

**Variable scope does not equal referenced object scope.** Java allows a local variable to hold a reference to a heap object accessed by many threads; even marking the reference `final` does not make that object's fields immutable.

## 2. Local Variables Do Not Protect a Shared Mutable Object

The example below uses a local variable yet remains thread-unsafe:

```java
@Component
class UnsafeFormatter {
    private final StringBuilder sharedBuilder = new StringBuilder();

    String format(String orderId, BigDecimal amount) {
        StringBuilder builder = sharedBuilder; // Local variable, object is still shared.
        builder.setLength(0);
        builder.append(orderId).append(":").append(amount);
        return builder.toString();
    }
}
```

Two threads can call `setLength(0)`/`append` on the same `StringBuilder`, interleaving outputs. The fix is creating the object per invocation:

```java
@Component
class SafeFormatter {
    String format(String orderId, BigDecimal amount) {
        StringBuilder builder = new StringBuilder();
        builder.append(orderId).append(":").append(amount);
        return builder.toString();
    }
}
```

`builder` is freshly allocated and never passed to another thread or stored in a field/cache. Each invocation gets its own builder. `StringBuilder` is still mutable, yet has a single owner within this call's scope, requiring no synchronization.

### Three Cases That Cause an Object to "Escape"

An object created inside a method can become shared if:

1. You store it in a singleton field, static collection, or shared cache.
2. You pass it into a queue, future, callback, or executor for another thread to read/mutate **before the current thread finishes using it**.
3. You return the reference outward and another caller continues mutating it while the first consumer is still processing it.

```java
// Anti-pattern: create a local list but pass the still-mutated list to another thread.
List<Long> batch = new ArrayList<>();
CompletableFuture<Void> task =
        CompletableFuture.runAsync(() -> sendIds(batch), executor);

batch.add(100L); // Two threads may touch the same ArrayList.
```

An option with clearer ownership:

```java
List<Long> batch = new ArrayList<>();
batch.add(100L);
List<Long> snapshot = List.copyOf(batch); // Structural list snapshot.

CompletableFuture<Void> task =
        CompletableFuture.runAsync(() -> sendIds(snapshot), executor);
```

`List.copyOf` creates an unmodifiable list via the list API, but it is a **shallow copy**: if elements themselves are mutable objects, those elements can still be mutated elsewhere. Deep-copy or use immutable elements when you need a full data snapshot.

## 3. What Is "Per-Item Data"?

In chunk-oriented Spring Batch, an item typically follows this path:

```mermaid
flowchart LR
    R["ItemReader: read item"] --> P["ItemProcessor: transform item"]
    P --> W["ItemWriter: write result Chunk"]
    W --> T["Transaction commit / checkpoint"]
```

**Per-item data** is any information tied strictly to a single record being processed: ID, amount, intermediate computation values, normalized results, validation errors, or immutable metadata. Keep this data in:

- Parameters of `process(item)` and local variables within that invocation.
- A newly constructed output object for that specific item.
- Immutable values passed into the processing function (such as `runKey`, `businessDate`).
- Durable records keyed by business key once the item commits.

Do not store the "currently processing item" in a singleton field like `currentItem`. When multiple chunks or partitions execute concurrently, that field no longer corresponds to any single item.

### Ownership Table

| Data | Appropriate owner | Reason |
| --- | --- | --- |
| `gross`, `fee`, `net` computed for one payment | Single processor invocation | No sharing needed, trivial to recompute on retry |
| `paymentId`, `runKey` of the result | Immutable output item | Writer knows unambiguously what data to persist |
| Reader cursor/paging state | One `StepExecution` in partitioning | Isolated restarts and data boundaries |
| Job-wide monetary total | DB/staging or post-worker aggregation step | Avoids in-memory lost updates and transaction drift |
| `fromId/toId` range | Corresponding partition's `ExecutionContext` | Pins the data slice each worker owns |
| Connection pool and API client | Shared thread-safe, bounded component | Optimizes resource reuse without items managing pools |

**An item does not automatically have an exclusive object instance.** A reader might return cached entities, reused mutable objects, or multiple references to the same aggregate. Under concurrency, inspect how the reader constructs and owns items; never assume every `read()` call returns an unshared object.

## 4. Designing a Stateless `ItemProcessor` with Local Variables

### 4.1. Anti-Pattern: Storing Item Values in Bean Fields

```java
@Component
class UnsafePaymentProcessor
        implements ItemProcessor<RawPayment, NormalizedPayment> {

    private BigDecimal currentAmount;

    @Override
    public NormalizedPayment process(RawPayment item) {
        currentAmount = item.amount().setScale(2, RoundingMode.HALF_EVEN);
        return new NormalizedPayment(
                item.id(), currentAmount, item.currency(), "unknown-run");
    }
}
```

When the same processor bean is invoked concurrently, thread A can write `currentAmount`, thread B overwrites it, and A reads B's value. Annotating the bean with `@StepScope` does not fundamentally fix this if threads **belong to the same `StepExecution`** in a multi-threaded step.

### 4.2. Stateless Processor Returning Immutable Output

Assume input and output are Java records (Java 17+):

```java
public record RawPayment(
        long id,
        BigDecimal amount,
        String currency) {}

public record NormalizedPayment(
        long id,
        BigDecimal amount,
        String currency,
        String runKey) {}
```

Creating the processor:

```java
@Bean
@StepScope
ItemProcessor<RawPayment, NormalizedPayment> paymentProcessor(
        @Value("#{jobParameters['runKey']}") String runKey) {

    return item -> {
        // All of these values are local to each process(item) call.
        BigDecimal normalized =
                item.amount().setScale(2, RoundingMode.HALF_EVEN);
        String currency = item.currency().trim().toUpperCase(Locale.ROOT);

        return new NormalizedPayment(
                item.id(), normalized, currency, runKey);
    };
}
```

Why does this design work well under concurrency?

1. The processor has no mutable fields; every invocation creates separate local values.
2. `BigDecimal` and `String` are immutable, and `runKey` is captured as an unchanging value.
3. The processor **creates a new output object** instead of mutating input that the reader or another thread might hold.
4. Each output carries a specific `id` and `runKey`, enabling the writer to enforce idempotency constraints.
5. No API calls, DB mutations, or running totals occur inside the processor; an item can be reprocessed cleanly on chunk rollback/retry.

`@StepScope` here serves **late binding of `runKey` per `StepExecution`**. The processor remains stateless even when the same target instance is invoked by multiple threads in one step. `@StepScope` **does not mean "one instance per item" or "one instance per thread."**

> **Business note:** `RoundingMode.HALF_EVEN` and currency code normalization are illustrative only; real rounding/validation rules must follow your data contract or accounting rules. `ItemProcessor` can return `null` to filter an item; that behavior must be a verifiable business decision, never a workaround to hide concurrency errors.

### 4.3. Immutable Records Also Have Limits

Java records are shallowly immutable: component references cannot be reassigned, yet if a component points to a `List<MutableLine>`, elements inside that list can still be mutated.

```java
public record PaymentBatch(List<PaymentLine> lines) {
    public PaymentBatch {
        lines = List.copyOf(lines);
    }
}
```

This snippet snapshots **the list of references**; for true immutability, `PaymentLine` must also be immutable (e.g., a record containing only `long`, `String`, `BigDecimal`). If using mutable JPA entities, map them to immutable DTOs or enforce ownership before passing them across threads.

## 5. Avoid Mutating Input Items Directly Under Concurrency

Another anti-pattern requiring no shared fields:

```java
ItemProcessor<MutablePayment, MutablePayment> processor = item -> {
    item.setNetAmount(item.getGrossAmount().subtract(item.getFee()));
    return item;
};
```

`item` is a local parameter variable, yet the **instance** it references may also be held by a reader/cache, ORM persistence context, listener, or async task. Two threads touching the same entity cause races and can dirty data before another transaction is ready.

Map to a new object instead:

```java
ItemProcessor<MutablePayment, NormalizedPayment> processor = item -> {
    BigDecimal net = item.getGrossAmount().subtract(item.getFee());
    return new NormalizedPayment(
            item.getId(), net, item.getCurrency(), "fixed-run");
};
```

In production, obtain `runKey` from `JobParameters`/`StepExecutionContext` rather than hard-coding it. Mapping to an immutable DTO clarifies that **the reader still owns the source item while the writer receives a distinct output value**. This is a design principle; creating a new object does not by itself guarantee transaction safety, idempotency, or record uniqueness.

### When Is In-Place Mutation Still Acceptable?

It can be used when all three conditions are proven:

- The item instance has a single exclusive owner throughout the mutation window.
- No other thread, cache, or transaction accesses the same instance before mutation completes.
- Retry/restart behavior handles items properly if partially mutated.

When hard to prove, immutable outputs are usually easier to reason about, test, and operate, despite extra allocations.

## 6. Multi-threaded Steps: Local Variables Are Safe, Readers/Writers Still Need Review

A multi-threaded step uses a `TaskExecutor` to run chunks across multiple threads. `process(item)` calls have isolated local variables, yet **the same `StepExecution`** and several components can be shared:

```mermaid
flowchart TB
    S["Single StepExecution: normalizePayments"] --> E["TaskExecutor: 4 threads"]
    E --> C1["Chunk A -> processor.process(item A)"]
    E --> C2["Chunk B -> processor.process(item B)"]
    E --> C3["Chunk C -> processor.process(item C)"]
    C1 --> W["ItemWriter / DB"]
    C2 --> W
    C3 --> W
```

Illustrative configuration snippet in Spring Batch 5.2.x:

```java
@Bean
Step normalizePaymentsStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<RawPayment> reader,
        ItemProcessor<RawPayment, NormalizedPayment> processor,
        ItemWriter<NormalizedPayment> writer,
        @Qualifier("chunkExecutor") TaskExecutor chunkExecutor) {

    return new StepBuilder("normalizePayments", jobRepository)
            .<RawPayment, NormalizedPayment>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .taskExecutor(chunkExecutor)
            .build();
}
```

**Mandatory condition for real use:** `reader` and `writer` in this example must be selected/configured **for safe concurrent invocation**. Never take a `JdbcCursorItemReader` or non-thread-safe mutable reader, add `taskExecutor`, and assume safety. Depending on the reader, you may need to synchronize reads, partition the dataset, or change architecture to preserve restartability.

**`@StepScope` is not `@ThreadScope`**: in a multi-threaded step, multiple threads process chunks of **the same `StepExecution`**, so a scoped reader can be accessed concurrently by them. Only local variables inside each `process(item)` call stay unshared; reader state, writer buffers, input item references, and bean dependencies still need auditing.

### A Local Variable Can Indirectly Read Shared State

```java
public NormalizedPayment process(RawPayment item) {
    BigDecimal rate = exchangeRateCache.get(item.currency());
    BigDecimal amount = item.amount().multiply(rate);
    return new NormalizedPayment(item.id(), amount, item.currency(), "run");
}
```

`rate` is a local variable, yet `exchangeRateCache` may be a mutable shared map. If the cache updates between two calls, two items on the same day could receive different rates; if the map is not thread-safe, structural corruption/races also occur.

For reconciliation batches, pin a `rateSnapshotId` per job and read an **immutable snapshot** or consistent DB query. A thread-safe cache alone does not guarantee business consistency across items.

## 7. Partitioning: Per-Item Scope and Per-`StepExecution` Scope

In **local partitioning**, each partition is a separate `StepExecution`. This makes isolating reader state with `@StepScope` straightforward when a dataset splits into non-overlapping regions.

Suppose we process IDs 1..1,000,000, split into four partitions:

| Partition | ID range | `StepExecution` name |
| --- | --- | --- |
| `partition-0` | 1..250,000 | `paymentWorker:partition-0` |
| `partition-1` | 250,001..500,000 | `paymentWorker:partition-1` |
| `partition-2` | 500,001..750,000 | `paymentWorker:partition-2` |
| `partition-3` | 750,001..1,000,000 | `paymentWorker:partition-3` |

### 7.1. Assigning Explicit Data Ranges

```java
@Bean
Partitioner paymentPartitioner() {
    return gridSize -> {
        long minId = 1L;
        long maxId = 1_000_000L; // Example: in production use a fixed snapshot.
        int count = Math.max(1, gridSize);
        long size = (maxId - minId + 1 + count - 1) / count;

        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();

        for (int i = 0; i < count; i++) {
            long from = minId + i * size;
            if (from > maxId) break;
            long to = Math.min(maxId, from + size - 1);

            ExecutionContext context = new ExecutionContext();
            context.putLong("fromId", from);
            context.putLong("toId", to);
            partitions.put("partition-" + i, context);
        }
        return partitions;
    };
}
```

Keys `fromId` and `toId` belong to **one partition's `ExecutionContext`**. Never store the current range in a singleton field like `currentFromId` or `currentPartition`.

### 7.2. `@StepScope` Reader with Local Variables in Row Mapper

```java
@Bean
@StepScope
JdbcPagingItemReader<Long> paymentIdReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['fromId']}") Long fromId,
        @Value("#{stepExecutionContext['toId']}") Long toId) {

    return new JdbcPagingItemReaderBuilder<Long>()
            .name("paymentIdReader")
            .dataSource(dataSource)
            .selectClause("SELECT id")
            .fromClause("FROM payment")
            .whereClause("WHERE id BETWEEN :fromId AND :toId")
            .sortKeys(Map.of("id", Order.ASCENDING))
            .parameterValues(Map.of("fromId", fromId, "toId", toId))
            .pageSize(500)
            .rowMapper((rs, rowNum) -> rs.getLong("id"))
            .build();
}
```

Each partition gets a separate stateful reader with its own range. Inside the worker, the read `Long` item is immutable. When transforming into richer attributes, the processor should build a new output DTO from this item.

### 7.3. Do Not Confuse Local Scope with Checkpoints

Local variables inside `process(item)` vanish once the call returns; this is **desirable** for recomputable intermediate values. Conversely, **reader offsets, watermarks, page numbers, or last committed keys** must be stored via `ItemStream` and `ExecutionContext`, not merely in a local variable living for one call.

Each partition's `StepExecution` has its own metadata and checkpoint. `JobRepository` lets Spring Batch restart a partition from persisted state, yet writer side effects must remain idempotent and partition mappings stable across restarts of the same `JobInstance`.

## 8. Writer: Per-Item Data and Transaction Boundaries

A completely stateless processor **still cannot guarantee job correctness** if the writer writes data unsafely.

Example writer using `JdbcBatchItemWriter` with PostgreSQL and unique key `(run_key, payment_id)`:

```java
@Bean
JdbcBatchItemWriter<NormalizedPayment> normalizedPaymentWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<NormalizedPayment>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO normalized_payment
                    (run_key, payment_id, amount, currency)
                VALUES (:runKey, :id, :amount, :currency)
                ON CONFLICT (run_key, payment_id) DO NOTHING
                """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                            .addValue("runKey", item.runKey())
                            .addValue("id", item.id())
                            .addValue("amount", item.amount())
                            .addValue("currency", item.currency()))
            .assertUpdates(false)
            .build();
}
```

Conditions for this example:

- Table `normalized_payment` requires a unique constraint or primary key on `(run_key, payment_id)`.
- `runKey` must stay stable across a logical run and its restarts.
- `ON CONFLICT DO NOTHING` is appropriate only if "this ID was already processed" is valid business behavior. If records carry versions or require updates, use conditional UPSERT.
- The transaction manager must manage DB connections and commit per chunk. Idempotent SQL alone does not fix missing/duplicate inputs and does not grant exactly-once semantics for external APIs.
- A writer can be called from multiple threads in a multi-threaded step; select a writer implementation documented as safe for concurrent use, or isolate writers/transactions per partition. Never infer all implementations are thread-safe just because they implement `ItemWriter`.

### Side Effects Do Not Belong in the Processor

```java
// Anti-pattern if processor may be re-invoked after rollback/retry.
public NormalizedPayment process(RawPayment item) {
    externalApi.sendMoney(item.id(), item.amount());
    return normalize(item);
}
```

The processor may re-run due to rollbacks, retries, restarts, re-read items, or message redeliveries. Calling `sendMoney` before DB commit sits outside the chunk transaction and can execute multiple times.

A standard solution is **pure computation in the processor**, writing status/outbox records inside the transaction in the writer, and letting a separate dispatcher handle delivery with idempotency keys. That enforces business correctness in durable storage instead of local flags like `boolean alreadySent`.

## 9. Local Variables, Async Boundaries, and Ownership Transfer

In a synchronous pipeline, `process(item)` completes before the writer receives the output item. When adding `AsyncItemProcessor`, `AsyncItemWriter`, `CompletableFuture`, or event queues, reference ownership must be re-examined.

Hazardous example:

```java
MutablePayment item = readMutablePayment();
CompletableFuture<Result> future =
        CompletableFuture.supplyAsync(() -> enrich(item), executor);

item.setAmount(BigDecimal.ZERO); // Async thread may read the mutated object.
```

Safe ownership example:

```java
MutablePayment source = readMutablePayment();
PaymentSnapshot snapshot = new PaymentSnapshot(
        source.getId(),
        source.getAmount(), // BigDecimal is immutable.
        source.getCurrency());

CompletableFuture<Result> future =
        CompletableFuture.supplyAsync(() -> enrich(snapshot), executor);
```

Here `PaymentSnapshot` is an immutable record. If there are mutable nested structures (such as `List<LineItemEntity>`), construct an appropriate deep snapshot before handoff.

**Handoff rule:** whenever an item crosses to another thread, clarify who may mutate it and when; ideally pass an immutable value and never mutate the input after handoff. Do not judge safety solely by the presence of `final`, `ThreadLocal`, or a local reference.

### Be Careful with `ThreadLocal`

`ThreadLocal` stores per-thread state, yet thread pools reuse workers across chunks and jobs. Without cleanup in `finally`, subsequent tasks may read stale values. Furthermore, `ThreadLocal` does not automatically propagate to async tasks and is not checkpointed for restarts.

```java
static final ThreadLocal<String> RUN_KEY = new ThreadLocal<>();

void runTask(String runKey) {
    try {
        RUN_KEY.set(runKey);
        performWork();
    } finally {
        RUN_KEY.remove();
    }
}
```

This snippet merely illustrates lifecycle cleanup when `ThreadLocal` is unavoidable. In Spring Batch, prefer embedding `runKey` in input values or binding it via properly scoped `JobParameters`/`StepExecutionContext`.

## 10. Retry/Restart: Transient Values May Be Lost, Progress State Must Not

Local variables are ideal for **recomputable** values:

```java
BigDecimal calculateFee(BigDecimal amount) {
    BigDecimal rate = new BigDecimal("0.015");
    BigDecimal fee = amount.multiply(rate);
    return fee.setScale(2, RoundingMode.HALF_EVEN);
}
```

If a chunk rolls back and retries, pure computation on the same input yields the same result. There is no need to persist intermediate `fee` values into `ExecutionContext` per item.

Conversely, the reader must know how far it committed, and the writer must determine whether an operation already committed. Those belong in **checkpoints/metadata or durable business state**.

| State | Where should it live? | On restart |
| --- | --- | --- |
| Intermediate computed value for one item | Local variable / immutable output | Recomputed from input |
| Reader ID, cursor, position | `ItemStream` reader + `StepExecutionContext` | Restored from persisted checkpoint |
| Partition bounds | `StepExecutionContext` and per-`JobInstance` snapshot | Kept stable to avoid reading wrong ranges |
| Processed business keys | DB with durable key/status marker | Prevents duplicate side effects transactionally |
| Job-wide committed total | Staging/DB query or post-barrier aggregation | Recomputable from durable data |
| In-memory telemetry counters | Atomic metric/counter (if needed) | Never used as accounting source of truth |
| Arbitrary timestamps or random values in processor | If affecting business output: pin/define policy | Must know if retries are allowed to alter output |

### Deterministic Processing Matters

A processor calling `LocalDateTime.now()`, `UUID.randomUUID()`, or unpinned external APIs can produce different outputs when retrying the same item, even using only local variables. Hence **stateless does not automatically mean deterministic**. When outputs must remain stable, derive values from input event timestamps, identifying run parameters, or a deterministic per-item key.

If an event ID is needed for idempotency, derive it deterministically from `runKey + paymentId + eventType` in a safe format or store it on first write in the DB; avoid generating a fresh random UUID on every retry and expecting it to represent the same side effect.

## 11. Which Models Benefit Most from Local Variables and Per-Item Data?

| Model | Primary sharing point | Applying the principle |
| --- | --- | --- |
| Sequential step | Beans may be reused across jobs | Remove per-job state from singletons, produce per-item outputs |
| Multi-threaded step | Multiple chunk threads in **one `StepExecution`** | Stateless processor, thread-safe reader/writer, local values; scope does not isolate per thread |
| Parallel steps | Different `StepExecution`s may share singleton services | Stateless services and outputs isolated per step/run key |
| Local partitioning | Each partition has its own `StepExecution`, same JVM | `@StepScope` for stateful readers and local per-item processing |
| Remote partitioning | Separate worker JVMs, shared DB/broker | Immutable items, idempotent writers, DB/transport coordination instead of Java locks |
| Remote chunking | Chunks cross messaging/serialization boundaries | Clear DTO ownership, metadata correlation, retries/redelivery, and idempotency |

When data splits into independent partitions and the reader holds state, **partitioning + step-scoped reader + stateless processor** is usually far easier to verify than forcing a stateful reader inside a multi-threaded step. Still, never choose partitioning blindly: measure DB, CPU, I/O bottlenecks, and partition skew.

## 12. Intentional Concurrency Testing

A good test suite does more than confirm "job `COMPLETED`"; it proves **the dataset**, **business rules**, and **restarts** are all accurate.

### 12.1. Minimum Scenarios

1. **Two threads calling the same processor:** inputs `A` and `B` with vastly different amounts, repeated many times; each ID's output must match its own input.
2. **Two concurrent `JobExecution`s:** launch two distinct run keys/business dates sharing singleton services; zero per-job value mixing.
3. **Comparing concurrency modes:** run single-threaded, multi-threaded, and partitioned modes on the same snapshot; checksums, counts, and key sets must match.
4. **Shared mutable item:** intentionally let two callers hold the same instance to demonstrate input mutation is unsafe; then switch to immutable DTOs.
5. **Async handoff:** pass an item to an executor and deliberately mutate it on the caller; verify snapshots/copies eliminate the data race.
6. **Rollback/retry:** fail a chunk after some items were processed; final output has no duplicate side effects or skewed totals.
7. **Restart:** stop the job after several commits, restart the exact `JobInstance`; reader restores checkpoints and per-item values recompute accurately.
8. **Multiple worker JVMs:** simulate message redelivery in remote mode; DB unique/idempotency keys block duplicates.
9. **Ordering:** intentionally let higher partition IDs finish first; verify no dependence on thread order unless required, or verify ordered merge/sequence guards when mandatory.

### 12.2. Race-Oriented Testing

In unit/integration tests, `CountDownLatch` or `CyclicBarrier` can force two threads to read a singleton field concurrently before writing, reproducing lost updates. For a stateless processor, you can also pause two threads inside `process(item)` and verify they share zero mutable state.

Do not write a sequential `for` loop pretending to test concurrency and treat it as proof of thread safety. For real batches, add integration tests spanning multiple chunks/partitions, real transactions, and a database; verify business outputs both after job completion and after restarts.

### 12.3. Performance Metrics to Measure

- Total `JobExecution` duration, items/sec throughput, and p95/p99 chunk/partition times.
- CPU, heap allocation, and GC pressure from creating immutable DTOs.
- Active workers, executor queue depth, active/pending DB pool connections, and lock waits.
- `StepExecution` `readCount`, `writeCount`, `filterCount`, `skipCount`, `commitCount`, `rollbackCount`.
- Source-vs-target row differences by run key; duplicate rate caught by unique constraints.

Allocating a new object per item has a cost; usually you should measure first before switching to a shared mutable buffer "optimization." Large datasets frequently bottleneck on DB, serialization, or I/O instead; unchecked memory optimizations can introduce hard-to-fix correctness bugs.

## 13. Common Misconceptions

| Claim | True/false and why |
| --- | --- |
| "Local variables are always thread-safe." | **False as an absolute rule.** The reference variable is local, yet the object it points to can be shared and mutable. |
| "`final` makes an object immutable." | **False.** `final` prevents reassigning the reference, not mutating the object's fields or collections. |
| "`@StepScope` gives each thread its own reader." | **False in a multi-threaded step.** Scope binds to `StepExecution`, not individual threads. |
| "If the processor is stateless, the whole job is thread-safe." | **False.** Reader, writer, listeners, caches, DB, and external side effects still need evaluation. |
| "`AtomicLong` counts committed items accurately." | **Insufficient.** In-memory atomic increments do not roll back with transactions or survive restarts. |
| "If an object is a Java record, all nested data is immutable." | **False.** Records are shallowly immutable; inspect every component type. |
| "Using `ThreadLocal` prevents cross-job state contamination." | **False.** Thread-pool reuse, missing cleanup, and async handoffs can still leak state. |
| "Idempotent SQL alone guarantees correct output." | **Insufficient.** Partition mapping, snapshots, data coverage, and business logic must also be right. |
| "Keeping intermediate results in local variables prevents restarts." | **False in most cases.** Pure values can be recomputed; checkpoints must persist progress and committed side effects. |

## 14. Pre-Production Checklist

- [ ] Every mutable singleton/`static` field has a documented rationale, ownership scope, and protection mechanism.
- [ ] No `currentItem`, `currentRunKey`, `lastAmount`, or per-item buffers stored in shared singletons.
- [ ] Processor uses local variables for intermediate calculations and creates new output objects to isolate items.
- [ ] Audited references held in local variables: are any shared, mutable, or escaping into async/caches/listeners?
- [ ] Nested data in immutable DTOs is properly snapshotted; avoided accidental shallow copies.
- [ ] Reader/writer have thread-safety contracts suited for multi-threaded steps or are isolated per partition.
- [ ] Understood `@StepScope` creates beans per `StepExecution`, **not** guaranteed one bean per thread within the same step.
- [ ] `JobParameters`/`StepExecutionContext` are used at the right scope; cursors/checkpoints are never kept solely in local variables.
- [ ] Durable state and side effects are protected by transactions, unique keys, and idempotency/outbox where needed.
- [ ] Tested concurrent `JobExecution`s, item interleaving, async handoffs, rollbacks, restarts, and late-arriving data.
- [ ] Benchmarks show concurrency improves total runtime without saturating DB/APIs or causing abnormal GC.

## References

- [Spring Batch 5.2 Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, parallel steps, partitioning, and component thread-safety notes.
- [Spring Batch 5.2 Reference — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html): `@StepScope`, `@JobScope`, and accessing `JobParameters`/`ExecutionContext`.
- [Spring Batch 5.2 Reference — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html): `ItemReader`, `ItemProcessor`, `ItemWriter`, chunks, and commits.
- [Spring Batch 5.2 API — ItemProcessor](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/ItemProcessor.html): item processing and filtering contract.
- [Java SE 17 — Java Language Specification: Variables](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html): Java variable scope, references, and types.

**Key takeaway:** Local variables are safe from sharing only when **the data they reference also has clear ownership**. In parallel Spring Batch workloads, keep item transformations pure and stateless, prefer immutable outputs, isolate stateful readers per `StepExecution` during partitioning, and use transactions/idempotency to guard committed outputs. Thread safety, restartability, and throughput must each be verified independently.
