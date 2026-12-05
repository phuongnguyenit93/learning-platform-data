# Idempotent ItemProcessor in Spring Batch

## 1. Why does ItemProcessor need to be idempotent?

Imagine a Spring Batch job reading 10 million orders, calculating reward points for each order, and saving the results to PostgreSQL. The job runs with a **multi-threaded step** or is split into multiple partitions to fit an overnight processing window. During execution, a write may time out, a chunk may roll back, or the job runner process may stop before state is checkpointed. During recovery, the framework may **pass an item through `ItemProcessor` again**.

If the second invocation deducts money, adds points to a shared variable, writes a business log, or calls a payment API again, the result will be wrong even though Spring Batch restarted according to its mechanism.

Lesson objectives:

- Understand the exact meaning of an **idempotent `ItemProcessor`** in Spring Batch chunk, retry, and restart flows.
- Write a **pure processor, deterministic with respect to its input, without mutable per-item state** so it can be called again safely.
- Recognize the boundary of processor-level idempotency: a well-written processor alone is **not enough** to prevent duplicate writes in the writer, database, or external systems.
- Design appropriate business keys, unique constraints, UPSERTs, retries, and checkpoints when scaling concurrency via multi-threading, parallel steps, partitioning, or remote processing.
- Build tests and operational metrics to detect repeated side effects, data drift, and resource bottlenecks.

> **Scope:** this lesson belongs to the **Idempotency** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module, focusing on **Idempotent ItemProcessor**. Java examples illustrate Spring Batch 5.x, Java 17+, and PostgreSQL; the principles apply more broadly, though APIs or SQL syntax must be adapted to your version/database management system.

## 2. Understanding "idempotent" properly in ItemProcessor

Mathematically, an endomorphism `f` is called idempotent when `f(f(x)) = f(x)`. However, in Spring Batch, `ItemProcessor<I, O>` typically transforms from an **input type `I`** to an **output type `O`**, so the expression `f(f(x))` may **not be type-valid**.

In batch processing, the practical requirement is: **given the same input item and the same processing rule version, calling `process(item)` multiple times must produce the same business outcome, without creating unwanted additional side effects**.

A stronger design approach is a **pure transformation**:

1. The output depends only on the input and business parameters fixed for the run (for example `ruleVersion`).
2. Do not mutate the input object directly; create a new result object whenever possible.
3. Do not update the database, send messages, call APIs with write effects, or increment business counters inside `process`.
4. Do not rely on the current time, unseeded randomness, global mutable data, or execution order across threads.

| Processing snippet | Safe when reprocessing the same item? | Reason |
| --- | --- | --- |
| Computing `points = amountCents / 100` from immutable data | **Yes**, if the rule does not change | Deterministic output, no side effects |
| `item.setAmount(item.amount * 0.9)` on the input object itself | **Not guaranteed** | If the same object is passed again, the value may be discounted again |
| `total += item.amount()` in a field of a singleton processor | **No** | Re-invocation adds multiple times; multiple threads also cause race conditions |
| `repository.save(...)` inside `process` | **Not self-guaranteed** | Database writes can happen before a chunk rollback/retry |
| `return null` when an immutable filter rule holds | **Yes**, at the filtering decision level | The same item under the same rule is always filtered; `null` means **filter item**, not an error |
| Reading `Instant.now()` for every deadline calculation | **Unstable** | The same item on retry/restart can yield a different result |

**Boundary takeaway:** a pure processor guarantees *recomputing the same data*; an idempotent writer guarantees *re-writing does not corrupt the target state*; proper transaction and restart design guarantees *progress is recovered consistently within the limits of participating resources*. Do not equate these three guarantees with an "exactly once" promise for the entire system.

## 3. When can an item be reprocessed?

```mermaid
flowchart TD
    A[ItemReader reads OrderRow] --> B[ItemProcessor computes OrderScore]
    B --> C[ItemWriter writes to database]
    C --> D{Chunk commit succeeded?}
    D -->|Yes| E[Checkpoint and continue]
    D -->|No, rollback| F[Recover or retry]
    F --> A
    G[Job stopped / process crashed] --> H[Restart same JobInstance]
    H --> A
```

The diagram illustrates **the possibility of item recomputation**, rather than guaranteeing that every rollback re-reads from the source in the exact same way. In Spring Batch, item buffering, whether the reader participates in the transaction, fault-tolerant steps, the retry policy, and `ItemStream` checkpoints determine the exact mechanism. **Never assume `process` runs only once per business ID**.

In scaled environments, the probability of reprocessing increases further with:

- **Multi-threaded step:** multiple chunks/workers can run concurrently; processing order is no longer that of a sequential Step. A shared processor must be safe when called from multiple threads.
- **Partitioning:** each partition has its own `StepExecution` and `ExecutionContext`. A failed partition can be restarted while other partitions have already committed; there is no single transaction spanning all partitions.
- **Parallel steps:** different Steps may touch the same business key if data boundaries are not clearly defined.
- **Remote partitioning / remote chunking:** network failures, timeouts, message redelivery, or worker crashes can result in **at-least-once delivery** depending on integration and infrastructure; deduplication must be designed at the business boundary.

### Common confusion about retry and restart

**Retry** re-attempts an operation within a single execution when a configured recoverable error occurs; **restart** resumes an incomplete `JobInstance` based on metadata and checkpoints in `JobRepository`. Both can cause data to be recomputed. Supplying new identifying `JobParameters` typically creates a **new JobInstance**, rather than resuming the previous run.

In certain fault-tolerant chunk configurations, Spring Batch may **cache processor outputs** on rollback to reduce recomputation. That is an implementation optimization, not a contract allowing the processor to have side effects. Correctness must still hold when the framework actually invokes `process` again.

## 4. Anti-pattern: mutating input and holding mutable state

```java
// WRONG example: can compound discounts and recount on retry.
public class UnsafeDiscountProcessor implements ItemProcessor<Order, Order> {
    private long totalDiscounted; // shared mutable state in singleton

    @Override
    public Order process(Order order) {
        order.setNetAmount(
            order.getNetAmount().multiply(new BigDecimal("0.90"))
        );
        totalDiscounted++; // not thread-safe, not restart-safe
        return order;       // returns the same mutated object
    }
}
```

For an order initially having `netAmount = 100`, the first call produces `90`, and a re-invocation on the **same object** produces `81`. Across multiple threads, `totalDiscounted++` can also lose updates; if the job restarts after a process crash, that field resets to its initial value. Even if the addition is synchronized with `AtomicLong`, the counter is still business-incorrect when the same item is processed multiple times.

The fix is to read immutable original values (`grossAmount`, `amountCents`, snapshot...), produce a new output object, and only aggregate meaningful totals at the writer/target table or through metrics with clear semantics.

## 5. Pure ItemProcessor example: computing points from original amount

Suppose a source record has `orderId`, `sourceVersion`, and an amount in **cents** (`amountCents`, avoiding `double`). Rule `v1`: 1 point per 100 cents, rounded down. The same order version and the same rule version must yield the same number of points.

```java
import java.util.Objects;
import org.springframework.batch.item.ItemProcessor;

// Package-private records can live in the same file as the class below.
record OrderRow(long orderId, long sourceVersion, long amountCents) {}

record OrderScore(
        long orderId,
        long sourceVersion,
        String ruleVersion,
        long points) {}

public final class OrderScoreProcessor
        implements ItemProcessor<OrderRow, OrderScore> {

    private final String ruleVersion;

    public OrderScoreProcessor(String ruleVersion) {
        this.ruleVersion = Objects.requireNonNull(ruleVersion);
        if (!"v1".equals(ruleVersion)) {
            throw new IllegalArgumentException("Unsupported ruleVersion: " + ruleVersion);
        }
    }

    @Override
    public OrderScore process(OrderRow item) {
        if (item.orderId() <= 0
                || item.sourceVersion() < 1
                || item.amountCents() < 0) {
            throw new IllegalArgumentException("Invalid order data: " + item.orderId());
        }

        // Compute from the ORIGINAL amount: do not mutate item, do not use shared state.
        long points = item.amountCents() / 100L;
        return new OrderScore(
                item.orderId(), item.sourceVersion(), ruleVersion, points);
    }
}
```

Given `OrderRow(42, 3, 12345)`, every call with `ruleVersion = "v1"` produces `OrderScore(42, 3, "v1", 123)`. No lock is needed; `OrderScoreProcessor` only holds a `final` `String`, so it can be shared during parallel execution. Java `record` types provide reference-immutable data carriers and `equals/hashCode`, making result verification easier.

In the example, rule `v1` is **locked down**. When changing the reward-point algorithm, define `v2` with separate logic and reassess storage keys; do not keep the `v1` label while changing its output. When reading from a mutable source, ensure `sourceVersion` genuinely reflects the business version; do not use `JobExecutionId` as the order's key.

### Binding rule parameters to a Step

If each run selects a rule version via `JobParameters`, you can late-bind it in Step scope:

```java
@Bean
@StepScope
public ItemProcessor<OrderRow, OrderScore> orderScoreProcessor(
        @Value("#{jobParameters['ruleVersion']}") String ruleVersion) {
    return new OrderScoreProcessor(ruleVersion);
}
```

Relevant imports: `org.springframework.context.annotation.Bean`, `org.springframework.batch.core.configuration.annotation.StepScope`, `org.springframework.beans.factory.annotation.Value`. The `ruleVersion` parameter must be provided and kept stable when restarting the **same JobInstance**. For rules that vary by date, pass the cutoff date or rule table version as an explicit parameter instead of reading the current date inside `process`.

**`@StepScope` does not automatically turn unsafe logic into thread-safe code.** It creates an instance per `StepExecution`, which is very useful when binding partition context. In a multi-threaded step, a single `StepExecution` can still be executed by multiple threads, so contending mutable state must still be avoided. For a completely pure processor, a singleton bean can be used if step/job parameters are not needed.

## 6. A pure processor still needs an idempotent writer

Suppose the writer receives the same `OrderScore` twice (due to retry, restart, or job rerun). If the writer executes:

```sql
UPDATE accounts
SET total_points = total_points + :points
WHERE account_id = :accountId;
```

then points can be added **twice**, even though `OrderScoreProcessor` returned the exact same output. To make the target state safe, define the **business identity** of a scoring event. For example, one result row corresponds to the tuple `(order_id, source_version, rule_version)`.

### Schema and duplicate-safe INSERT (PostgreSQL)

```sql
CREATE TABLE order_scores (
    order_id        BIGINT NOT NULL,
    source_version  BIGINT NOT NULL,
    rule_version    VARCHAR(32) NOT NULL,
    points          BIGINT NOT NULL,
    PRIMARY KEY (order_id, source_version, rule_version)
);

-- The first write succeeds; a repeat write with the same key adds no new row.
INSERT INTO order_scores (order_id, source_version, rule_version, points)
VALUES (42, 3, 'v1', 123)
ON CONFLICT (order_id, source_version, rule_version) DO NOTHING;
```

The `PRIMARY KEY` is a deduplication guard that **remains effective even when multiple partitions/nodes write concurrently**. Checking existence with a `SELECT` before doing an `INSERT` is not safe enough because two workers can both read "not found" before both attempt to insert; you need a unique constraint and an atomic database operation.

### Corresponding Spring Batch writer

```java
@Bean
public JdbcBatchItemWriter<OrderScore> orderScoreWriter(DataSource dataSource) {
    return new JdbcBatchItemWriterBuilder<OrderScore>()
        .dataSource(dataSource)
        .sql("""
            INSERT INTO order_scores
                (order_id, source_version, rule_version, points)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (order_id, source_version, rule_version)
            DO NOTHING
            """)
        .itemPreparedStatementSetter((item, ps) -> {
            ps.setLong(1, item.orderId());
            ps.setLong(2, item.sourceVersion());
            ps.setString(3, item.ruleVersion());
            ps.setLong(4, item.points());
        })
        .assertUpdates(false)
        .build();
}
```

Key imports: `javax.sql.DataSource`, `org.springframework.batch.item.database.JdbcBatchItemWriter`, `org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder`, `org.springframework.context.annotation.Bean`.

`assertUpdates(false)` is **intentional in this example**: legitimate duplicates can cause `INSERT ... DO NOTHING` to return 0 affected rows. If the business logic requires every item to insert or update exactly one row, you should not disable update-count assertions. With a writer like this, Spring Batch's `writeCount` reflects items passed to the writer; **it does not mean** the number of new rows actually inserted into the table.

**Warning about data conflicts:** `DO NOTHING` will also ignore cases with **the same key but different `points`**. That hides non-pure bugs, input mutations without incrementing `sourceVersion`, or rule changes without incrementing `ruleVersion`. In systems requiring auditability, monitor/audit by comparing computed values against existing records, or use an `ON CONFLICT` strategy that allows updates only under defined business version conditions. Do not use `DO NOTHING` to mask inconsistent data.

### Updating an account balance: use a ledger or idempotent transaction

If the target is an **account's total points**, a naive `UPDATE balance = balance + points` is not idempotent. A practical design is to store a **ledger** with a unique key per business event, and only add to the balance when inserting the ledger row **actually succeeds**, executing both inside the same DB transaction. Alternatively, recompute the balance from the unique ledger rows. If the balance and the ledger live in different systems, a dedicated consistency mechanism is needed; cross-system transactions cannot be inferred from a pure processor alone.

## 7. Why calling APIs or sending messages inside process is very risky

```java
// Avoid placing unsafe side effects inside ItemProcessor.
public PaymentResult process(PaymentRequest request) {
    paymentGateway.charge(request); // call succeeds, but the chunk may still roll back
    return new PaymentResult(request.id());
}
```

Suppose the API has already charged the payment, but afterwards the DB commit or metadata checkpoint fails. On restart, `process` may call `charge` again. Spring Batch's local transaction **cannot roll back** an HTTP request that has already succeeded.

Solutions should be chosen based on system characteristics:

| Approach | When to use | Key considerations |
| --- | --- | --- |
| `Idempotency-Key` supported by target API | Payment/order APIs with a deduplication contract | The key must derive from business identity, stay stable across retries; check key retention TTL |
| Unique constraint + business state in DB | Writing to the same transactional database | Design state/transactions so concurrent workers cannot process the same event |
| Transactional outbox | Need to publish events to a broker after DB write | Write business row + outbox row in one DB transaction; consumers must also handle duplicate messages |
| Inbox/deduplication at consumer | Broker may redeliver messages | Unique event key and update result within the appropriate transactional unit |

For external side effects, simply "setting a sent flag" **before** or **after** the API call leaves a failure window: writing before then crashing can drop the call; calling before then crashing can duplicate it. An idempotency protocol on the receiving system, transactional outbox/inbox, or a state machine with reconciliation is usually necessary for safe semantics. Do not rely on `synchronized`, `@StepScope`, or local in-memory caches as cross-process/cross-node deduplication.

## 8. Item filtering, business errors, and non-deterministic rules

`ItemProcessor.process` can return `null` to **filter** an item out before it reaches the writer. The filtering decision should be deterministic with respect to the input data and fixed rules:

```java
@Override
public OrderScore process(OrderRow item) {
    if (item.amountCents() == 0) {
        return null; // filter by fixed condition
    }
    return new OrderScore(
        item.orderId(), item.sourceVersion(), "v1", item.amountCents() / 100);
}
```

The snippet above only illustrates filtering behavior; adapt the condition to your business rules. **`null` is not a way to report errors.** For malformed data or invariant violations, throw an explicit exception and decide fail/skip/quarantine behavior via the Step policy. When using skip, record failed items and provide a reconciliation mechanism; never let silent skips lose data.

Often-overlooked sources of **non-determinism**:

- **Time:** `now()`, system date, time zone, or business calendar changing between retry and restart.
- **Random/UUID:** generating a new ID on every `process` execution breaks unique-key deduplication.
- **Live data lookups:** exchange rates, tier tables, feature flags, or customer profiles changing between runs.
- **Mutable state:** internal caches can be mutated by another thread, even when backed by `ConcurrentHashMap`.
- **Rounding behavior:** changing monetary formulas, precision/rounding differences, `double` types, or locale formatting.

The solution is typically to snapshot/version business dependencies, pass effective timestamps via job parameters, use `BigDecimal` with explicit rounding modes for financial math, and include the **rule version** in the result identity when appropriate.

## 9. Combining ItemProcessor with chunks, retry, and partitioning

A basic chunk step configuration might look like this (assuming the reader is declared separately and manages checkpoints properly):

```java
@Bean
public Step scoreOrdersStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<OrderRow> orderReader,
        ItemProcessor<OrderRow, OrderScore> orderScoreProcessor,
        ItemWriter<OrderScore> orderScoreWriter) {
    return new StepBuilder("scoreOrders", jobRepository)
        .<OrderRow, OrderScore>chunk(500, transactionManager)
        .reader(orderReader)
        .processor(orderScoreProcessor)
        .writer(orderScoreWriter)
        .faultTolerant()
        .retry(TransientDataAccessException.class)
        .retryLimit(3)
        .build();
}
```

Relevant imports: `org.springframework.batch.core.Step`, `org.springframework.batch.core.repository.JobRepository`, `org.springframework.batch.core.step.builder.StepBuilder`, `org.springframework.batch.item.ItemReader`, `org.springframework.batch.item.ItemProcessor`, `org.springframework.batch.item.ItemWriter`, `org.springframework.transaction.PlatformTransactionManager`, `org.springframework.dao.TransientDataAccessException`.

The example only retries **transient data access exceptions**; do not blindly retry validation failures, arithmetic errors, or business constraint violations. `retryLimit(3)` caps the **total number of attempts in the retry context** according to configuration, rather than guaranteeing three additional retries after the first attempt. In practice, analyze timeouts, backoff, transactions, and root causes before increasing the retry limit.

### Layers of guarantees must work together

| Layer | Question to answer | Example mechanisms |
| --- | --- | --- |
| **Reader** | Does re-reading produce the exact items needed? | `ItemStream` checkpoint, stable sort key, snapshot source |
| **Processor** | Does re-invocation or parallel execution change the output? | Pure function, immutable input/output, versioned rules |
| **Writer** | Does writing the same business event twice corrupt the target? | Unique key, UPSERT, ledger, transaction |
| **Step / JobRepository** | Is chunk/partition progress accurately recovered after failure? | Durable metadata, restart same JobInstance, `ExecutionContext` |
| **External system** | Can side effects over HTTP/messaging be deduplicated? | API idempotency key, outbox/inbox, reconciliation |

**Multi-threaded Step:** a pure singleton processor like `OrderScoreProcessor` can be called safely from multiple threads, but the reader/writer and listeners still need separate evaluation. `@StepScope` isolates by `StepExecution`, not "one instance per thread". Sharing mutable input objects across threads or keeping a shared counter in the processor remains dangerous.

**Partitioning:** assign each partition non-overlapping ID ranges/files/shards, passing boundaries via `ExecutionContext`. Each partition is a worker `StepExecution` with its own retry/checkpoint state. A pure processor lets a partition be reprocessed without skewing calculations; a unique key at the writer is an essential safeguard if two partitions accidentally attempt to write the same ID.

**Parallel flows:** two Steps running in parallel that both update an `account_balance` can still conflict even if each Step's processor is pure. You need data ownership, locking/transactions, and defined aggregation semantics; idempotency does not replace concurrency control.

**Remote workers:** requests may be resent on timeout because the manager does not know whether the worker succeeded. Deduplication keys must hold **across nodes and across runs**, stored in a system with appropriate consistency (typically a DB), not merely in worker memory.

## 10. Practical idempotency testing plan

Unit-testing `process(x).equals(process(x))` alone is not enough to prove the entire pipeline is safe. Test layer by layer using a small dataset with explicit IDs and versions.

| Scenario | How to trigger | Expectation |
| --- | --- | --- |
| Repeated processor calls | Call `process` with the same `OrderRow` 2–10 times | Same `OrderScore`, input unmodified, no side effects emitted |
| Parallel calls on same input | Invoke processor from multiple threads | All results identical, no races or shared-state contamination |
| Duplicate writes with same business key | Writer writes the same `OrderScore` twice | Target has only one corresponding row; track actual row count |
| Same key with different payload | Intentionally write different points for the same `(orderId, sourceVersion, ruleVersion)` | Detected via audit/invariant, not silently accepted as drifted data |
| Writer failure mid-chunk | Inject DB error before commit, then retry/restart | No double-counted points; business row count is accurate |
| Crash after external side effect | Simulate API success followed by worker crash before checkpoint | API/key/outbox yields a single outcome or triggers reconciliation |
| Restart a failed partition | Make one partition FAILED while others are COMPLETED | Only the failed part is rerun; target data is not duplicated |
| Increase concurrency | Run 1 → 2 → 4 → 8 workers on the same dataset | Identical final results; measure throughput, DB locks, connection usage |

A minimal unit test for a pure processor:

```java
@Test
void sameInputAndRuleYieldTheSameOutput() throws Exception {
    var processor = new OrderScoreProcessor("v1");
    var input = new OrderRow(42L, 3L, 12_345L);

    var first = processor.process(input);
    var second = processor.process(input);

    assertEquals(new OrderScore(42L, 3L, "v1", 123L), first);
    assertEquals(first, second);
    assertEquals(12_345L, input.amountCents());
}
```

The test uses JUnit Jupiter (`org.junit.jupiter.api.Test`, `org.junit.jupiter.api.Assertions.assertEquals`). This test only proves determinism of the Java example; claims about DB behavior, restarts, and concurrent workers require **integration tests** with a real database/`JobRepository` and realistic fault injection.

### Operational observability

- Track `JobExecutionId`, `StepExecutionId`, partition, retry/rollback/skip counts, processing throughput, latency, and error counts by business key.
- Reconcile **items read, items filtered, items passed to writer, and rows actually inserted/updated**. These counts may legitimately differ due to filters, skips, and valid duplicates.
- Emit `duplicate_suppressed`, `conflict_payload_mismatch`, and `idempotency_key_reuse` metrics at the writer or target service; avoid logging sensitive payloads.
- When scaling worker count, monitor CPU, DB pool usage, lock waits, I/O, and downstream rate limits. Do not increase concurrency simply because the processor is stateless: the writer or database may become the bottleneck.
- Periodically reconcile `(orderId, sourceVersion, ruleVersion)` between the source snapshot and the target table, verifying there are never two results for the same business key.

## 11. Reasoning scenarios

**Scenario A — Date-dependent recalculation.** A processor calls `LocalDate.now()` to select an exchange rate table. The job fails at 23:59 and restarts at 00:05. The same transaction could be converted using two different exchange rates. Redesign the processor to use an `effectiveDate` and `rateTableVersion` fixed for the run, then choose the corresponding deduplication key.

**Scenario B — Four partitions crediting account points.** Each partition has a pure `OrderScoreProcessor`, yet the writer executes `UPDATE accounts SET points = points + :points`. One partition restarts and updates several orders again. Design a ledger table with a unique key per order/version, identify where transactions are required, and explain why partition keys alone are not enough to guarantee balance correctness.

**Scenario C — Remote worker timeout.** Worker A successfully submits an order-creation request to the target API, but the confirmation message back to the manager is lost. The manager reassigns the work to Worker B. Describe a stable `Idempotency-Key`, how the target system records the request, and a verification/tracing strategy when the response is ambiguous.

## 12. Key takeaways

An idempotent `ItemProcessor` in Spring Batch should be designed as a **pure transformation**: given the same input and rule version, it can be called repeatedly or concurrently and still produce the same result without generating business side effects. However, **pipeline-wide** idempotency also depends on reader/checkpointing, transactions, writers, business keys, external systems, and restart behavior. The goal when scaling is **more workers processing faster while preserving accurate final results**, even under rollbacks, retries, restarts, or redelivered messages.

**Further reading (official documentation):**

- [Spring Batch Reference Documentation](https://docs.spring.io/spring-batch/reference/)
- [Spring Batch API — `ItemProcessor`](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/ItemProcessor.html)
- [Spring Batch API — `JdbcBatchItemWriterBuilder`](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/database/builder/JdbcBatchItemWriterBuilder.html)
