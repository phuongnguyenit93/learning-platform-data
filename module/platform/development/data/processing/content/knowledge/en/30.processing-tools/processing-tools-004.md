# The ItemReader, ItemProcessor, and ItemWriter Model

In the **Processing Tools** chapter of the **DATA_PROCESSING** module, we have seen pipelines spanning normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API. When data scales to millions of records or requires resuming after failure, a `for` loop or a `stream()` chain is often insufficient to manage transactions, checkpoints, output writing, retries, and monitoring.

The **ItemReader → ItemProcessor → ItemWriter** model splits a pipeline into three responsibilities: **reading**, **processing**, and **writing**. This is a prominent pattern in **Spring Batch**, commonly combined with *chunk* processing, transactions, and execution state to build batch data processing jobs. Its principles of data boundaries, resource limits, error handling, and verification also clarify the differences between batch, streaming, and distributed processing.

After this lesson, you will be able to:

- Explain the roles and contracts of `ItemReader<I>`, `ItemProcessor<I, O>`, and `ItemWriter<O>`.
- Describe how a step processes chunks, when writes occur, and when commits happen.
- Distinguish end-of-data, record filtering, and processing errors.
- Design a Java/Spring Batch example that reads, normalizes, filters, and writes to a DB.
- Recognize the limits of restart, checkpoints, retries, skips, transactions, and shared state in parallel processing steps.
- Choose a model suited to problems requiring accurate data, recoverability, and protection against overloading sources/sinks.

## 1. The Big Picture: Item-by-Item Pipeline

An **item** is the unit of data being processed: a CSV line, a transaction, an order, a Java object, or a row read from a DB. An item does not necessarily correspond to one physical line; choosing the unit depends on the problem.

```mermaid
flowchart LR
    A["Source: CSV / DB / API"] --> B["ItemReader<I>"]
    B --> C["ItemProcessor<I,O>"]
    C --> D["Chunk<O>"]
    D --> E["ItemWriter<O>"]
    E --> F["Sink: DB / file / service"]
    G["Step + transaction + state"] -. monitors .-> B
    G -. coordinates .-> C
    G -. commit / rollback .-> E
```

Business data example: read `RawTransaction` rows, filter out invalid transactions per policy, normalize region codes, convert currency units, and write `NormalizedTransaction` records. Afterward, another step can aggregate revenue or join with customer data.

Separating responsibilities brings practical benefits:

1. **Reading independent of processing:** Swap CSV for a DB without rewriting normalization rules.
2. **Processing independent of writing:** The same processor can work with a DB writer or a file export writer.
3. **Easier testing:** Pass an input item into the processor and verify the output without opening a DB.
4. **Clear operations:** The framework tracks items read, filtered, written, skipped, and commit/rollback counts.
5. **Boundary management:** Transactions typically align with chunks, avoiding holding the entire dataset in RAM.

This is a **batch processing** model. An ItemReader can read sequentially from a file, DB, or another adapter; these three interfaces alone do not automatically create event-time windows, distributed checkpoints, or backpressure from a streaming source.

## 2. Three Important Contracts

In modern Spring Batch, the three components have the following general form (simplified to show the core idea):

```java
public interface ItemReader<T> {
    T read() throws Exception;
}

public interface ItemProcessor<I, O> {
    O process(I item) throws Exception;
}

public interface ItemWriter<T> {
    void write(Chunk<? extends T> chunk) throws Exception;
}
```

`Chunk` above is a Spring Batch type; in the Spring Batch 5 API, `ItemWriter.write` receives `Chunk<? extends T>`. When reading documentation or project code using older versions, you may encounter a writer signature accepting `List<? extends T>`; always align with the exact dependency version in use.

| Component | Input | Output | Responsibility |
| --- | --- | --- | --- |
| `ItemReader<I>` | Data source and read state | One `I` or `null` | Sequentially supply items to the step |
| `ItemProcessor<I,O>` | One item of type `I` | One `O` or `null` | Normalize, validate, transform, filter |
| `ItemWriter<O>` | A chunk of items of type `O` | No return value | Write results in batches to the sink |

### 2.1. `ItemReader<I>`: Reading Item by Item

Each call to `read()` returns **the next item**. Returning **`null` signals end of data** to the step. This is a critical contract:

```text
read() → transaction A
read() → transaction B
read() → transaction C
read() → null             # end of source
```

If a malformed CSV line is encountered, the reader can throw an exception so skip/retry mechanisms handle it per step policy. Never return `null` to silently skip an invalid line: the framework will interpret that as **end of data**, risking loss of all remaining records.

A reader must define item boundaries and ensure each read advances to the proper position. Common reader types:

- `FlatFileItemReader`: reads text files line by line, combining a tokenizer and mapper to produce objects.
- `JdbcCursorItemReader`: reads query results via a JDBC cursor; consider connection hold duration and resource usage.
- `JdbcPagingItemReader`: reads page by page; requires a stable sort key to avoid missing or duplicating data on restart or when the source mutates.
- Custom reader: reads APIs, queues, or specialized systems; must manage pagination, timeouts, state, and replayability explicitly.

### 2.2. `ItemProcessor<I, O>`: Transforming or Filtering

`process(item)` receives one item and may return a different type. For example, `RawOrder` holds an amount string, while `NormalizedOrder` holds a `BigDecimal` and a normalized region code.

Three outcomes must be distinguished:

| Processor Outcome | Meaning | How Does a Typical Step Handle It? |
| --- | --- | --- |
| Returns an object `O` | Item was transformed and retained | Added to the chunk for the writer |
| Returns `null` | **Filters** item per business rules | Not passed to the writer; increments `filterCount` |
| Throws an exception | **Error** during processing | Step fails, or retries/skips if configured |

Example:

```java
ItemProcessor<RawOrder, NormalizedOrder> processor = raw -> {
    BigDecimal amount = new BigDecimal(raw.amountText().trim());
    if (amount.signum() == 0) {
        return null; // Filter: zero-amount transactions do not need output.
    }
    if (amount.signum() < 0) {
        throw new IllegalArgumentException("Negative amount: " + raw.orderId());
    }
    return new NormalizedOrder(
        raw.orderId().trim(),
        amount,
        raw.region().trim().toUpperCase(Locale.ROOT)
    );
};
```

The example above assumes records `RawOrder`, `NormalizedOrder`, and imports for `BigDecimal`, `Locale`, and `ItemProcessor`. Distinguish **intentional filtering** from **error data**: business rules dictate whether zero-amount transactions are omitted from reports or recorded separately. Do not use `null` to mask parsing exceptions.

### 2.3. `ItemWriter<O>`: Writing a Group of Results

The writer receives a **chunk**, not necessarily invoked once per item. It can write multiple records in a single JDBC batch statement, append multiple lines to a file, or invoke a bulk API endpoint.

```java
ItemWriter<NormalizedOrder> writer = chunk -> {
    for (NormalizedOrder order : chunk) {
        System.out.println(order);
    }
};
```

This is merely an illustrative writer for observing data. `System.out` does not participate in DB transactions and cannot roll back printed output. For real data writes, prefer writers supporting transactions or an explicit idempotency strategy.

**Note:** The chunk passed to the writer may contain fewer elements than items read because some items were filtered; if all are filtered, the writer may not receive a corresponding write call depending on the execution path. Never deduce "read 100 = wrote 100" when filtering, skipping, or errors occur.

## 3. Chunk-Oriented Processing: Read Many, Write Once

In the chunk-oriented model, a step reads multiple items sequentially, processes each item, collects the results, and then calls the writer and commits at the chunk boundary.

Suppose `chunkSize = 3` and the source has 7 records:

```text
Chunk 1:
  read A → process A → write candidate A
  read B → process B → null (filtered)
  read C → process C → write candidate C
  writer([A, C]) → commit

Chunk 2:
  read D → process D → write candidate D
  read E → process E → write candidate E
  read F → process F → write candidate F
  writer([D, E, F]) → commit

Chunk 3:
  read G → process G → write candidate G
  read() → null (EOF)
  writer([G]) → commit
```

Simplified diagram:

```mermaid
sequenceDiagram
    participant S as Chunk Step
    participant R as Reader
    participant P as Processor
    participant W as Writer
    participant DB as Transactional DB
    S->>DB: Begin transaction
    loop up to chunkSize items or EOF
        S->>R: read()
        R-->>S: Item I
        S->>P: process(I)
        P-->>S: O or null
    end
    S->>W: write(Chunk<O>)
    W->>DB: Batch INSERT/UPDATE
    S->>DB: Commit
```

**Important details:**

- In basic chunk configuration, chunk size counts items **read for processing**. After filtering, fewer elements may reach the writer.
- A successful chunk typically creates a commit point; on failure, the current chunk's transaction can roll back. Previously committed chunks are normally not rolled back together.
- For non-transactional read sources like files, a DB rollback does not automatically rewind the file; Spring Batch coordinates buffers, reader state, and retry/restart mechanisms. Never assume every source shares the properties of a transactional DB.
- Writing to non-transactional external systems like files, REST APIs, or sending emails may have already caused side effects before a chunk fails; a step rollback cannot undo those effects.

A chunk that is too large holds many items in memory and can prolong transactions; a chunk that is too small increases commit count and I/O overhead. Measure based on item size, query duration, recovery needs, and DB/API limits.

## 4. Practical Example: Normalizing Orders and Writing via JDBC

We build a batch step that:

1. Reads 4 sample orders as `RawOrder`.
2. Normalizes `orderId`, `region`, and converts `amountText` to `BigDecimal`.
3. Filters out orders with zero amount.
4. Writes valid orders to the `normalized_orders` table using JDBC batching.

The example uses Java 17 and **Spring Batch 5 configuration style**, with `StepBuilder` receiving `JobRepository` and `chunk(size, transactionManager)`. Spring Batch/Spring JDBC imports and dependencies are assumed present in the project; setting up `Job`, `JobRepository`, `DataSource`, job execution, and metadata schema belongs to application setup.

### 4.1. Target Table

General DDL example (adjust syntax for a specific DB):

```sql
CREATE TABLE normalized_orders (
    order_id VARCHAR(64) PRIMARY KEY,
    amount_vnd DECIMAL(19, 0) NOT NULL,
    region VARCHAR(16) NOT NULL
);
```

The primary key `order_id` helps detect certain duplicate writes. In production, choose an explicit rewrite strategy: ignore existing records, upsert, delete by partition then reload, or version data by job run. Having a primary key **does not automatically make the whole pipeline exactly-once**.

### 4.2. Step Configuration

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Locale;
import javax.sql.DataSource;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.item.support.ListItemReader;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.transaction.PlatformTransactionManager;

record RawOrder(String orderId, String amountText, String region) {}
record NormalizedOrder(String orderId, BigDecimal amountVnd, String region) {}

@Configuration
public class OrderBatchStepConfig {

    @Bean
    @StepScope
    public ListItemReader<RawOrder> orderReader() {
        return new ListItemReader<>(List.of(
            new RawOrder(" O-001 ", "150000", " vn "),
            new RawOrder("O-002", "0", "VN"),
            new RawOrder("O-003", "90000", "us"),
            new RawOrder("O-004", "40000", "VN")
        ));
    }

    @Bean
    public ItemProcessor<RawOrder, NormalizedOrder> orderProcessor() {
        return raw -> {
            String id = raw.orderId().trim();
            String region = raw.region().trim().toUpperCase(Locale.ROOT);
            BigDecimal amount = new BigDecimal(raw.amountText().trim());

            if (id.isEmpty() || region.isEmpty()) {
                throw new IllegalArgumentException("Missing order ID/region");
            }
            if (amount.signum() == 0) {
                return null; // Filter item per reporting rules.
            }
            if (amount.signum() < 0) {
                throw new IllegalArgumentException("Negative amount: " + id);
            }
            if (amount.scale() > 0) {
                throw new IllegalArgumentException("VND must be integer: " + id);
            }

            return new NormalizedOrder(id, amount, region);
        };
    }

    @Bean
    public JdbcBatchItemWriter<NormalizedOrder> orderWriter(
            DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<NormalizedOrder>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO normalized_orders
                    (order_id, amount_vnd, region)
                VALUES (:orderId, :amountVnd, :region)
                """)
            .itemSqlParameterSourceProvider(item ->
                new MapSqlParameterSource()
                    .addValue("orderId", item.orderId())
                    .addValue("amountVnd", item.amountVnd())
                    .addValue("region", item.region()))
            .build();
    }

    @Bean
    public Step normalizeOrdersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ListItemReader<RawOrder> orderReader,
            ItemProcessor<RawOrder, NormalizedOrder> orderProcessor,
            JdbcBatchItemWriter<NormalizedOrder> orderWriter) {

        return new StepBuilder("normalizeOrdersStep", jobRepository)
            .<RawOrder, NormalizedOrder>chunk(2, transactionManager)
            .reader(orderReader)
            .processor(orderProcessor)
            .writer(orderWriter)
            .build();
    }
}
```

The program uses core Spring Batch components:

- `ListItemReader` uses an in-memory list to demonstrate the reading interface. It is suitable for demos and **is not a reader with durable checkpoints for production restarts**. `@StepScope` gives each step execution its own reader instance instead of reusing an exhausted iterator across runs.
- `ItemProcessor` is written as a lambda because the rules are pure and easy to test. It does not mutate inputs and returns `null` to filter zero-amount orders.
- `JdbcBatchItemWriter` generates batch statements with safe parameter binding; the example uses `MapSqlParameterSource` to map Java record accessors explicitly.
- `StepBuilder` wires the three components with `chunk(2, transactionManager)`. The step commits in chunks of up to 2 read items per standard policy.
- DB transactions are only properly guaranteed when the writer uses a connection managed compatibly with the configured `PlatformTransactionManager`; reader and writer do not automatically share a transaction if using two different `DataSource` instances.

**Expected result:** Reads 4 items, filters 1 item (`O-002`), writes 3 items; total `amount_vnd` in the target table is `150000 + 90000 + 40000 = 280000`. Region codes normalize to `VN` for `O-001` and `O-004`, and `US` for `O-003`. Re-running the job on the same data against a table with a primary key and plain `INSERT` will trigger duplicate key errors. Explicit idempotency and restart policies are required.

### 4.3. Same Problem with Java Collections and Stream API

For comparison, when small data is already in memory:

```java
List<NormalizedOrder> normalized = rawOrders.stream()
    .map(raw -> {
        BigDecimal amount = new BigDecimal(raw.amountText().trim());
        return new NormalizedOrder(
            raw.orderId().trim(),
            amount,
            raw.region().trim().toUpperCase(Locale.ROOT)
        );
    })
    .filter(order -> order.amountVnd().signum() > 0)
    .toList();
```

This snippet illustrates the `map → filter → collect` flow, assuming `rawOrders` already exists and required fields are valid. It does not define sink writing, transactions, restarts, or per-item error handling. When processing tens of GB of files, recovering from crashes, or writing to a DB in chunks, the Spring Batch model is more useful. For small datasets and pure Java operations, the Stream API can be a simpler choice.

## 5. State, Lifecycle, and Restart

Some readers/writers need to store **processing position**: CSV line number, DB page, offset, or last completed record. Spring Batch provides the `ItemStream` interface to manage resources and checkpoints:

```java
public interface ItemStream {
    void open(ExecutionContext executionContext)
            throws ItemStreamException;
    void update(ExecutionContext executionContext)
            throws ItemStreamException;
    void close() throws ItemStreamException;
}
```

`ExecutionContext` is where components can store state needed for an execution and restart. As the framework coordinates chunks, it calls the open, update, and close hooks on applicable item streams. In a restartable design, checkpoints should only record data safely processed and committed, rather than mutating state arbitrarily on every `read()` call.

Simplified lifecycle flow:

```mermaid
flowchart TD
    A["Start Step"] --> B["ItemStream.open(context)"]
    B --> C["Read & process chunk"]
    C --> D["Writer + update state + commit"]
    D --> E{"End of data?"}
    E -->|No| C
    E -->|Yes| F["ItemStream.close()"]
    D --> G["Error"]
    G --> H["Rollback chunk / fail Step"]
    H --> I["Restart from durable state if supported"]
```

**Limitations to understand:**

- An `ItemReader` is not required to implement `ItemStream`. Without durably persisted state, a custom reader may not restart at the right position.
- A file/DB reader may support restart, but that still depends on `saveState` configuration, context keys, job metadata, and source data stability between runs.
- For DB data frequently inserted/deleted/updated during paging, use a snapshot or stable pagination criteria; storing only "current page number" may not prevent duplicate or skipped reads.
- Some writers must manage output state, e.g., a file writer may need to restore write position after a crash; a typical HTTP writer cannot automatically roll back sent requests.
- Processor re-execution after rollback/retry can happen. Processors should be **deterministic** and minimize side effects. Never send emails, deduct money, or update external systems inside a processor without appropriate idempotency and transactional guarantees.

Checkpointing is a tool to **reduce the amount of rework**, not a default promise of end-to-end exactly-once. Combine it with transactions, data keys, and safe rewrite capabilities.

## 6. Error Handling: Filter, Skip, Retry, and Rollback

A good pipeline distinguishes permanent data errors from recoverable infrastructure failures.

| Situation | Example | Reasonable Handling |
| --- | --- | --- |
| **Filter** | Zero-value order intentionally excluded from report | Processor returns `null`, increments `filterCount` |
| **Validation error** | Negative amount / malformed date | Throw exception; may skip within limits if business allows |
| **Transient error** | Brief DB disconnect / short timeout | Bounded retry with backoff and timeout |
| **Writer error** | Primary key violation, DB constraint | Rollback chunk or handle per error policy |
| **Infrastructure error** | Disk full, DB down | Fail job, alert, recover, then restart |

### Fault Tolerance Configuration

In Spring Batch 5, fault tolerance can be added to a step (condensed example):

```java
return new StepBuilder("normalizeOrdersStep", jobRepository)
    .<RawOrder, NormalizedOrder>chunk(100, transactionManager)
    .reader(orderReader)
    .processor(orderProcessor)
    .writer(orderWriter)
    .faultTolerant()
    .skip(BadInputException.class)
    .skipLimit(20)
    .retry(TransientDataAccessException.class)
    .retryLimit(3)
    .build();
```

The snippet assumes `BadInputException` is defined for data errors, `TransientDataAccessException` is imported from Spring, and beans match the earlier example; this is an **alternative step configuration**, not an additional bean with a duplicate step name. An `IllegalArgumentException` thrown in the main example's processor will **not** be skipped by a configuration listing only `BadInputException`; thrown exception types must align with skip policy.

Considerations:

- `skipLimit(20)` is the step's total skip budget across configured skippable exceptions, not 20 errors per type by default.
- `retryLimit(3)` is the maximum number of retry attempts under the retry policy; verify exact exception types and step limits before production use.
- Retries can re-run the processor and re-invoke the writer on items in the chunk; side effects must have duplicate-prevention mechanisms.
- When writing to a transactional DB, rollback normally reverts SQL statements within the current chunk. When writing files, sending HTTP requests, or calling external services, **never assume a DB rollback undoes those side effects**.
- Skipping is not deleting errors: log counts, record IDs, causes, and source positions so records can be reprocessed or routed to quarantine/dead-letter storage.

### An Example Worth Distinguishing

Suppose 100 records are read, 6 records are filtered due to zero value, 2 records with invalid amounts are skipped per policy, and 92 records are written successfully. Upon normal completion without unexpected errors:

```text
readCount   = 100
filterCount = 6
skipCount   = 2
writeCount  = 92
```

The equation `read = filter + skip + write` is only an intuitive reconciliation check in a **one-to-one/non-expanding pipeline**, where each valid item is written exactly once and operational nuances can be ignored. With retries, rollbacks, writers performing external side effects, processors expanding one item into multiple outputs, or in-progress states, inspect actual metrics and exact definitions of each counter rather than applying one formula universally.

## 7. Distinguishing State Across Reader, Processor, and Writer

Each component carries different kinds of state:

| Component | Common State | Risk When Shared Improperly |
| --- | --- | --- |
| Reader | Cursor, offset, page, connection, file position | Duplicate reads, missed records, cross-thread interleaving |
| Processor | Lookup table, cache, counter, rule context | Race conditions, non-deterministic results |
| Writer | Buffer, file handle, transaction, DB connection | Duplicate writes, wrong order, data loss |

A processor relying only on input arguments and immutable configuration is much easier to parallelize than one updating shared mutable variables. Readers using cursors or holding offsets are **typically not thread-safe** without explicit synchronization or clear partitioning. If a step uses multiple threads, verify thread safety for every reader/processor/writer, transaction boundaries, output ordering, and restart behavior.

Scaling strategies include:

1. **Single-threaded chunk step:** Predictable ordering and checkpoints; good starting point.
2. **Multi-threaded step:** Multiple chunks/tasks can run concurrently depending on configuration; verify thread safety and ordered read/write needs.
3. **Partitioning:** Split data into disjoint ranges, giving each worker an independent reader and state, then reconcile totals.
4. **Remote chunking:** Manager dispatches chunks to workers over middleware; requires delivery guarantees and duplicate control.

Never simply increase thread counts and let all threads share an unsynchronized `ResultSet` or `Iterator`. When partitioning, partition keys and watermarks/ranges must not overlap, including during restarts.

## 8. Choosing Readers/Writers for Sources and Sinks

| Need | Suggested Reader / Writer | Design Notes |
| --- | --- | --- |
| Read large CSV | `FlatFileItemReader` | Encoding, delimiter, header, schema, malformed rows, restart |
| Read DB result stream | `JdbcCursorItemReader` | Long-lived connection, driver, fetch size, transaction |
| Read DB by pages | `JdbcPagingItemReader` | Stable sort key, snapshot, checkpoint |
| Batch write to DB | `JdbcBatchItemWriter` | Transaction, batch size, unique key, upsert |
| Export file | `FlatFileItemWriter` | Temp write, atomic rename, append/restart, encoding |
| Call HTTP API | Custom Reader/Writer or suitable adapter | Timeouts, rate limits, semaphore, idempotency, backpressure |

When joining data is needed:

- For small lookup data, load the table into an immutable `Map<K,V>` and look up inside the processor.
- For large datasets, avoid querying the DB **once per item** (*N+1 queries*) when you can join or batch-prefetch at the source or in SQL.
- For external APIs, use caching, bulk endpoints, and concurrency/rate limits to avoid exhausting resources.
- For aggregations requiring grouping, avoid having every processor update a shared `HashMap`; aggregate locally then reduce, or organize a dedicated step.

This ties Java Collections, Stream API, joining, and aggregation concepts directly into pipeline organization via processing tools.

## 9. Verifying the Pipeline End-to-End

Testing should not stop at "the job runs without errors". Define **data invariants** and test deliberate failure scenarios.

### Component-Level Testing

**Reader:** With a 3-item set, consecutive `read()` calls must return all 3 items followed by `null`. Also test malformed rows, EOF, and dropped connections.

**Processor:** On valid data, compare normalized fields accurately; on zero amount, expect `null`; on negative/malformed data, expect specific exceptions. A pure processor must produce identical output for identical input.

**Writer:** Write a chunk to a test DB, verifying row count, values, and transactions. Intentionally write a duplicate key to check rollback and step error reporting.

### Step/Job Testing

| Scenario | What to Verify |
| --- | --- |
| Empty source | Step completes, writer produces no spurious data |
| Final chunk smaller than `chunkSize` | All trailing items are still written |
| Some items filtered | `readCount`, `filterCount`, `writeCount` align logically |
| Corrupted row mid-file | Job follows skip policy; does not treat bad row as EOF |
| DB error on 3rd chunk | Prior chunks remain committed, current chunk rolls back per transaction |
| Restart after failure | Resumes at exact range, no lost or duplicated data |
| Retry on transient error | Bounded attempts, no duplicate side effects |
| Source mutates mid-job | Result remains consistent with chosen snapshot/policy |
| High load / multi-partition | Stays within memory, connection pool, rate limits, and avoids overlapping partitions |

In the order example, a successful run must yield exactly 3 IDs (`O-001`, `O-003`, `O-004`) totaling 280,000 VND. Reconciling read IDs against written IDs catches missing/duplicate records, while summing catches amount-transformation bugs.

For multi-step pipelines (normalize → join → group → aggregate), persist batch IDs or job parameters to trace input data, rule versions, and final outputs; use staging tables and atomic status transitions where appropriate.

## 10. Performance, Reliability, and Scalability

Metrics to measure before taking a pipeline to production:

- **Throughput:** items/second per step, total job time, items/transaction.
- **I/O:** active connections, connection acquisition time, DB/API latency and errors.
- **Memory:** item size, chunk size, queues, caches, and GC pressure.
- **Quality:** read/filter/write/skip counts, error rate, reconciliation discrepancies.
- **Recovery:** latest checkpoint, number of records re-run, restart duration.

Deployment recommendations:

1. Start with a single-threaded step and moderate chunk size (e.g., 100 or 500 items), measure, then tune.
2. Never configure multi-threading before verifying reader/writer thread safety and source/sink load capacity.
3. Configure timeouts, bounded queues, connection limits, and rate limits for external calls; Spring Batch does not enforce API/DB limits for you.
4. Use unique keys, transactions, upserts, or idempotency keys for sinks that may be rewritten after rollback/restart.
5. When multiple machines are needed, partition data by stable keys, monitor per-partition status, and define duplicate/replay policies.

### Batch, Streaming, and Distributed Processing

| Criterion | Batch via Reader–Processor–Writer | Continuous Streaming | Multi-Worker Distributed |
| --- | --- | --- | --- |
| Input | Bounded dataset or snapshot | Events arriving over time | Multiple source partitions |
| Progress | Job chunks, commits, checkpoints | Offsets, checkpoints, watermarks per platform | Progress/checkpoints per partition |
| Load control | Chunk size, pools/queues, limiters | Backpressure, source rate throttling | Worker-level and cluster-wide throttling |
| State | ExecutionContext and step state | Stateful operators/windows if any | Distributed state and recovery |
| Hard parts | Restarts, idempotent writers, single-chunk errors | Out-of-order, late events, windows, state | Work splitting, duplicate/skewed outputs, coordination, node failures |

The three interfaces in this lesson provide a clean **item-processing structure**, but do not inherently cover all streaming or distributed semantics. Tool selection should start from data characteristics and business requirements rather than achievable parallelism alone.

## 11. Practice Exercises

**Exercise 1 — Distinguish filtering from errors:** Create an `ItemProcessor<RawOrder, NormalizedOrder>` where 0 VND orders are filtered, negative orders throw `BadInputException`, and valid orders pass through. Write unit tests for all three cases and explain when to skip rather than fail the step.

**Exercise 2 — Swap the source:** Replace `ListItemReader` in the example with `FlatFileItemReader` reading a CSV with columns `order_id,amount_vnd,region`. Configure header, tokenizer, and mapper; test an empty file, malformed rows, and a 1,001-row file with chunk size 100.

**Exercise 3 — Verified restart:** Run a step with a DB writer, inject a failure in the third chunk, fix the root cause, and restart the same job instance using Spring Batch's mechanism. Verify keys, committed item count, and absence of duplicates after restart.

**Exercise 4 — Chunks and performance:** Test chunk sizes 10, 100, and 500 on the same dataset; measure throughput, commit count, memory, and DB time. Explain why the largest chunk is not necessarily the best.

**Exercise 5 — Multi-step pipeline:** From the `normalized_orders` table, build a second step grouping total amounts by `region` into a report table. Reconcile totals across the source table, normalized table, and report table by batch ID.

## Key Takeaways

**ItemReader** is responsible for fetching items and returning `null` only when **the source is truly exhausted**; **ItemProcessor** normalizes, transforms, or returns `null` for **intentional filtering**; **ItemWriter** receives a **chunk** to write data. A batch step combines these three components with transaction boundaries, checkpoints, and error policies to build monitorable, recoverable pipelines.

For the **DATA_PROCESSING** module, this model brings Java Collections and Stream API logic into structured batch workflows. Output correctness still depends on data validation, read/write boundary choices, restart state, idempotency, load bounds, and failure handling in every component.
