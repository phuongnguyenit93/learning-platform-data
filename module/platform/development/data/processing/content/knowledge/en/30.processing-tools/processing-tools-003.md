# Role of Spring Batch for Batch Jobs with Progress Tracking

In a data processing system, not every job finishes within a single HTTP request or can hold all data in memory. Importing one million records, normalizing customer data at end of day, or reconciling monthly orders can run from minutes to hours. Operators need to answer: **how far has the job progressed, which parts have been committed, which step failed, and can it resume from where it stopped or must it re-run from scratch?**

**Spring Batch** is a framework in the Spring ecosystem built for **batch data processing with explicit state and lifecycle**. The framework provides the `Job`, `Step`, `ItemReader`, `ItemProcessor`, and `ItemWriter` models, transaction boundaries, metadata persistence, and job restart capabilities. It fits the **DATA_PROCESSING** module well, where pipelines need to perform normalization, filtering, transformation, grouping, joining, and aggregation using Java, Java Collections, or the Stream API while controlling errors, throttling load, and verifying results.

This lesson belongs to the **Processing Tools** chapter. The focus is the role of Spring Batch in **batch processing with progress tracking**, rather than introducing a library to replace the entire Java Stream API or a distributed streaming system.

## 1. Why Does a Batch Processing Program Need a Framework?

Consider a requirement to import 800,000 transactions from a CSV file into a database. Each row must have the customer name normalized, amount validated, invalid records filtered out by rules, and valid rows written to a destination table.

A simple Java loop can process the data:

```java
for (TransactionRow row : rows) {
    if (isValid(row)) {
        TransactionRow normalized = normalize(row);
        save(normalized);
    }
}
```

This snippet illustrates transformation logic; the types and methods here are hypothetical application components. For a small dataset, this approach may suffice. However, when data is large and execution can be interrupted, the application must also solve operational questions on its own:

- If the process crashes at row 370,000, how do we know which portion was committed?
- Should we write record-by-record or in groups to reduce transaction count and limit memory?
- If 20 lines have invalid formatting while the rest are valid, should we skip and log the errors or fail the whole batch?
- If the database temporarily loses connection, how many retries are allowed and at which step?
- When viewing progress, where do `read`, `processed`, `written`, `skipped`, and `failed` counts come from?
- How do we distinguish a completed run from one that was stopped or failed?

Spring Batch provides the structure to answer these questions. Business logic such as `normalize` and `isValid` is still written by the developer; Spring Batch manages how data flows through steps and how execution metadata is stored.

### Distinguishing Tool Roles

| Tool | Where Is It Strong? | What Does It Not Solve Automatically? |
| --- | --- | --- |
| **Java Collections / Stream API** | Transforming, filtering, grouping, joining, and aggregating data inside a Java application. | Does not automatically persist long-running progress, Job state, or checkpoints to restart after JVM termination. |
| **ExecutorService / CompletableFuture** | Concurrent execution, awaiting results, bounding thread counts, cancelling tasks. | Does not automatically guarantee execution history, data checkpoints, or batch recovery. |
| **Spring Batch** | Coordinating batch jobs, splitting Steps/Chunks, managing transactions and metadata, restart, retry/skip. | Does not replace transformation logic, does not automatically produce correct results for every source, and does not guarantee exactly-once with external systems by default. |
| **Scheduling tools** (cron, Kubernetes CronJob, application schedulers) | Deciding **when** to start a job. | Does not process individual records or store internal state per Step according to the Spring Batch model. |

Spring Batch can run inside a Spring Boot application, in a scheduled process, or triggered on demand. Scheduling and batch processing are two separate responsibilities.

## 2. Core Architecture: Job, Step, and Chunk

A Job represents **a complete business task**, such as "import sales for November 29". A Job can contain multiple Steps to read, clean, write data, and reconcile.

```mermaid
flowchart TD
    T[Scheduler / API / CLI] --> L[JobLauncher]
    L --> J[Job: importSalesJob]
    J --> S1[Step 1: read and clean CSV]
    S1 --> R[ItemReader]
    R --> P[ItemProcessor]
    P --> W[ItemWriter]
    S1 --> S2[Step 2: post-import reconciliation]
    J -. execution metadata .-> Repo[(JobRepository)]
    S1 -. checkpoint / counts .-> Repo
    S2 -. Step result .-> Repo
```

| Concept | Role | Example in Pipeline |
| --- | --- | --- |
| `Job` | Defines the complete workflow consisting of one or more Steps. | `importSalesJob`. |
| `JobParameters` | Parameters identifying an execution run, including parameters used to identify `JobInstance`. | File path, data date, source code. |
| `JobInstance` | Logical identity of a Job with a set of identifying parameters. | Import sales for Nov 29 from source A. |
| `JobExecution` | Information about **one execution attempt** of a JobInstance. | First run FAILED, retry COMPLETED. |
| `Step` | Processing unit with its own state and transaction boundaries. | Read CSV, clean, write data. |
| `StepExecution` | Execution info for one Step: status, counters, timing, errors. | Read 12,000, wrote 11,950, filtered 50. |
| `ItemReader<T>` | Incrementally retrieves one unit of data from a source. | Read each CSV line or JDBC row. |
| `ItemProcessor<I,O>` | Transforms, validates, or filters each item. | Normalize name; return `null` to filter out. |
| `ItemWriter<O>` | Writes a group of output items. | Batch insert into destination table. |
| `JobRepository` | Stores Job/Step metadata, executions, and execution contexts. | COMPLETED/FAILED status, counts, and checkpoints. |
| `JobExplorer` | Provides an API to read execution metadata. | Progress monitoring screen or history query. |

`JobRepository` is the critical component enabling Spring Batch to manage work **across multiple executions**. In systems requiring reliable restarts, configure a persistent repository, typically using a relational database with metadata tables initialized for the exact Spring Batch version.

### Two Common Ways to Write a Step

- **Chunk-oriented Step**: reads item by item, processes, and writes in groups; suitable for file imports, record transformations, and loading data into target tables.
- **Tasklet Step**: runs a custom operation, such as checking file existence, moving a file after import, or calling a reconciliation procedure. State and restartability must be managed appropriately.

Choose based on business boundaries. Do not force every operation into reader–processor–writer, nor pack an entire long process into a single Tasklet if per-item tracking and grouped checkpoints are needed.

## 3. How Does Chunk-Oriented Processing Create Progress and Transaction Boundaries?

Suppose a Step uses `chunk(100, transactionManager)`:

1. `ItemReader` reads up to 100 items one by one (or until end of data).
2. `ItemProcessor` processes each item; items returning `null` are **filtered** and not passed to the writer.
3. `ItemWriter` receives a `Chunk` containing the remaining items and writes them.
4. If processing and writing succeed, the chunk's transaction is committed; metadata, counts, and state of components supporting `ItemStream` are updated via the checkpoint mechanism.
5. Proceed to the next chunk until the data source ends or the Step fails/stops.

```mermaid
flowchart LR
    I[(CSV / JDBC)] --> R[Reader]
    R --> P[Processor]
    P -->|valid item| B[Chunk up to 100 read items]
    P -->|returns null| F[Filter]
    B --> W[Writer]
    W -->|Commit succeeds| DB[(Target table)]
    W -. rollback on error .-> RR[Retry / Skip / Fail]
```

The diagram shows the conceptual flow: in practice, the chunk collects input items, the processor filters/transforms, and the writer receives the post-processed output set. When a chunk reads 100 records and filters 5, the writer may only receive 95 records. Therefore, **differing `readCount` and `writeCount` values are normal**, not automatically data loss.

### What Does Chunk Size Affect?

| Chunk Size | Strengths | Trade-offs |
| --- | --- | --- |
| Very small, e.g., 1–10 | Short transactions; easier to narrow rework on failure. | Many commits, high overhead; throughput may be low. |
| Medium, e.g., 100–1,000 | Balances write frequency, memory, and rollback scope. | Must measure based on item size and DB latency. |
| Very large, e.g., tens of thousands | Can reduce commit count for certain workloads. | Holds more data, long transactions, longer locks, and expensive rollbacks. |

**Chunk size is not the thread count**, nor does it mean Spring Batch reads the entire file into RAM. A suitable reader can read sequentially item by item; how many items are held in memory also depends on the processor, writer, buffering, retries, and data access configuration.

For sources/sinks transacting across multiple systems, a chunk boundary alone **does not** guarantee all side effects roll back together. For example, if a Step writes to a DB and calls an external API, a DB rollback cannot undo an already-completed API call.

## 4. Where Does Execution Progress Live?

Each Step run has a `StepExecution`. Spring Batch tracks useful counters and statuses:

| Property | Interpretation | When to Check |
| --- | --- | --- |
| `readCount` | Number of items successfully read by the reader. | Volume of input data that entered processing. |
| `writeCount` | Number of items written by the writer according to Step statistics. | Output volume successfully written by the Step within execution boundaries. |
| `filterCount` | Number of items removed by the processor returning `null`. | How many items were filtered out by business rules. |
| `readSkipCount` | Number of items skipped due to read errors. | Formatting or source read errors permitted by skip configuration. |
| `processSkipCount` | Number of items skipped due to processing errors. | Validation/transformation errors permitted by skip configuration. |
| `writeSkipCount` | Number of items skipped during writing. | Output errors permitted by skip configuration. |
| `commitCount` | Number of Step transactions committed per the counter. | Commit rate and checkpoint cadence, not total items. |
| `rollbackCount` | Number of rollbacks within the Step scope. | Diagnosing retries, transaction failures, or data errors. |
| `BatchStatus` / `ExitStatus` | Technical status and exit outcome of the Step/Job. | Distinguishing STARTED, COMPLETED, FAILED, STOPPED from business outcome. |

Counters serve execution observation; they do not replace verifying record counts at the target system. If a writer produces side effects on an external service, counters alone cannot prove the receiver committed every item accurately.

### Progress Percentage Formula: Conditional

If a **stable total input item count** `totalInput` is known in advance, a rough estimate is:

```text
readProgressPercent = 100 * readCount / totalInput
```

For example, if a file has 80,000 input records and the Step has successfully read 20,000 records, the UI can display about **25% of data read**. This is **not** "25% time remaining", nor is it "25% of data accurately written".

Limitations to state clearly in the UI:

- If the reader skips corrupted items via `readSkipCount`, a percentage based solely on `readCount` can underreport actual progress.
- If a job has multiple distinct Steps, do not use one Step's `readCount` as overall Job progress. Display progress per Step or weight by measured actual duration.
- If using a streaming source or query whose total record count is unknown or changing, an accurate % cannot be computed from a static denominator. Display "read N", items/s throughput, and status instead.
- While a Step is running, counters read from the repository may only reflect **committed/updated metadata checkpoints**, not real-time per-item counts.
- Only display **completed** when the Job/Step reaches the appropriate terminal status; never infer COMPLETED just because division hits 100%.

Beyond counts, an operational dashboard should display start time, elapsed duration, throughput, latest error, batch ID, and post-write reconciliation results.

## 5. Spring Batch Example: CSV Import, Cleaning, and Chunked JDBC Write

The following configuration illustrates the **Spring Batch 5.x API style with Java 17**, using Spring Framework, Spring JDBC, and an application-configured `JobRepository`/`PlatformTransactionManager`. The example highlights framework boundaries; database configuration, file sources, and job launching are handled by the Spring Boot application or infrastructure.

CSV input with header:

```csv
orderId,customer,amount
O-101,  Nguyen An  ,120.50
O-102, ,45.00
O-103,Tran Binh,230.00
```

Target table:

```sql
CREATE TABLE normalized_sale (
    order_id VARCHAR(50) PRIMARY KEY,
    customer VARCHAR(200) NOT NULL,
    amount DECIMAL(18, 2) NOT NULL
);
```

Java configuration:

```java
import java.math.BigDecimal;
import java.util.Locale;
import javax.sql.DataSource;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.FileSystemResource;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class SalesImportJobConfig {

    public record RawSale(
            String orderId, String customer, BigDecimal amount) {}

    public record NormalizedSale(
            String orderId, String customer, BigDecimal amount) {}

    @Bean
    @StepScope
    public FlatFileItemReader<RawSale> saleReader(
            @Value("#{jobParameters['inputFile']}") String inputFile) {
        return new FlatFileItemReaderBuilder<RawSale>()
                .name("saleReader")
                .resource(new FileSystemResource(inputFile))
                .linesToSkip(1)
                .delimited()
                .names("orderId", "customer", "amount")
                .fieldSetMapper(fields -> new RawSale(
                        fields.readString("orderId"),
                        fields.readString("customer"),
                        fields.readBigDecimal("amount")))
                .build();
    }

    @Bean
    public ItemProcessor<RawSale, NormalizedSale> saleProcessor() {
        return row -> {
            String customer = row.customer().trim();
            if (customer.isEmpty()) {
                return null; // Filter from output; increments filterCount.
            }
            if (row.amount().signum() < 0) {
                throw new IllegalArgumentException("Amount must be >= 0");
            }

            return new NormalizedSale(
                    row.orderId().trim(),
                    customer.toUpperCase(Locale.ROOT),
                    row.amount());
        };
    }

    @Bean
    public JdbcBatchItemWriter<NormalizedSale> saleWriter(DataSource ds) {
        return new JdbcBatchItemWriterBuilder<NormalizedSale>()
                .dataSource(ds)
                .sql("""
                     INSERT INTO normalized_sale (order_id, customer, amount)
                     VALUES (:id, :customer, :amount)
                     """)
                .itemSqlParameterSourceProvider(item ->
                        new MapSqlParameterSource()
                                .addValue("id", item.orderId())
                                .addValue("customer", item.customer())
                                .addValue("amount", item.amount()))
                .build();
    }

    @Bean
    public Step importSalesStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            FlatFileItemReader<RawSale> saleReader,
            ItemProcessor<RawSale, NormalizedSale> saleProcessor,
            JdbcBatchItemWriter<NormalizedSale> saleWriter) {

        return new StepBuilder("importSalesStep", repository)
                .<RawSale, NormalizedSale>chunk(100, transactionManager)
                .reader(saleReader)
                .processor(saleProcessor)
                .writer(saleWriter)
                .build();
    }

    @Bean
    public Job importSalesJob(
            JobRepository repository, Step importSalesStep) {

        return new JobBuilder("importSalesJob", repository)
                .start(importSalesStep)
                .build();
    }
}
```

This illustrative code uses Java 17 text blocks and can be adjusted to match actual schemas and dependency versions. Spring Batch supplies the Step/Job structure; the application must configure batch metadata infrastructure, transaction manager, datasource, and job launching. When using Spring Boot, coordinate with Boot's auto-configuration for the running version; do not blindly add `@EnableBatchProcessing` without understanding how it affects auto-configuration.

### Analyzing How Data Flows Through the Step

With the three input records above:

- The reader skips the header line via `linesToSkip(1)` and creates a `RawSale` per line.
- The processor normalizes the customer name, keeps the amount, and **filters out** `O-102` because its name is blank. Returning `null` in a processor is valid filtering, not an error by default.
- The writer sends the remaining two items to JDBC in a chunk; the `order_id` key identifies each record.
- If a record has a negative amount, `IllegalArgumentException` causes the Step to fail under the current configuration; the program has not configured skip or retry yet.
- With `chunk(100)`, three lines form a single final group smaller than 100 items. For larger files, the Step continues splitting into chunks.

Note: calling `trim()` on `customer` assumes no `null` values. If real data has missing or malformed values, write corresponding validation and error-handling policies.

### Why Does the Example Support the Restart Concept?

`FlatFileItemReader` can participate in the `ItemStream` lifecycle and save reading state via `ExecutionContext` when configured, uniquely named, and used properly in a Step. `JobRepository` stores metadata for recovery across committed boundaries. When a Job fails (`FAILED`) and is restarted with **the same JobInstance**, Spring Batch can resume from the appropriate checkpoint instead of automatically starting from the first line.

This depends on several conditions: the file source must retain compatible content and positions across runs; the metadata repository must be durable; and the writer and transactions must keep chunk writes and checkpoint markers consistent. If the writer sends data to a non-transactional external system, or the file is modified after a failure, separate idempotency and reconciliation mechanisms are required.

In the example, `JdbcBatchItemWriter` uses `DataSource`; to coordinate business commits with JDBC checkpoints reliably, the transaction manager and repository must be configured compatibly with the actual resources. Never assume two independent databases will commit atomically just because both participate in one Spring Batch Job.

## 6. Reading Progress and History with `JobExplorer`

A monitoring page can read metadata from `JobExplorer`. This illustrative snippet runs inside a service class where Spring has injected `JobExplorer`, with `executionId` identifying the run to inspect:

```java
JobExecution job = jobExplorer.getJobExecution(executionId);

if (job == null) {
    throw new IllegalArgumentException("Unknown executionId");
}

System.out.println("Job status: " + job.getStatus());
System.out.println("Job exit: " + job.getExitStatus());

for (StepExecution step : job.getStepExecutions()) {
    System.out.printf(
        "%s status=%s read=%d written=%d filtered=%d "
                + "readSkip=%d processSkip=%d writeSkip=%d "
                + "commit=%d rollback=%d%n",
        step.getStepName(),
        step.getStatus(),
        step.getReadCount(),
        step.getWriteCount(),
        step.getFilterCount(),
        step.getReadSkipCount(),
        step.getProcessSkipCount(),
        step.getWriteSkipCount(),
        step.getCommitCount(),
        step.getRollbackCount());
}
```

The main types used are `org.springframework.batch.core.JobExecution`, `org.springframework.batch.core.StepExecution`, and `org.springframework.batch.core.explore.JobExplorer`. The snippet only reads metadata; saving/sharing `executionId` must be handled when launching the job.

For a production dashboard, distinguish:

1. **Technical progress:** Job/Step status, items read/written/filtered/skipped, throughput, and execution duration.
2. **Business progress:** how many data days/orders/time ranges have been reconciled and confirmed.
3. **Reprocessability:** list of failed records, latest checkpoint, Job parameters, and retry outcomes.

Avoid polling the repository too aggressively to simulate "real-time" when metadata primarily updates at chunk boundaries. In large systems, supplement with Micrometer/observability metrics, listeners, or dedicated events while keeping `JobRepository` as the verifiable source of execution state.

## 7. JobInstance, JobExecution, and Restarting After Failure

Three concepts are easily confused:

```mermaid
flowchart TD
    D[Job definition: importSalesJob] --> I[JobInstance: inputFile=A, batchDate=D]
    I --> E1[JobExecution #1: FAILED]
    I --> E2[JobExecution #2: COMPLETED after restart]
    D --> I2[Another JobInstance: inputFile=B, batchDate=D]
    I2 --> E3[JobExecution #3: COMPLETED]
```

- **Job definition** is just the workflow configuration.
- **JobInstance** is identified by the Job name and identifying `JobParameters`. A JobInstance describes **the same logical unit of work**.
- **JobExecution** is each individual execution attempt of a JobInstance. If the first attempt fails and is properly restarted, the repository can record a new JobExecution for **the same JobInstance**.
- Once a JobInstance reaches COMPLETED, Spring Batch normally prevents re-running the same instance as a new run; to process a new dataset, supply appropriate new identifying parameters.

Example calling `JobLauncher` (placed inside a service class with `jobLauncher` and `importSalesJob` injected, handling checked exceptions at the caller):

```java
JobParameters params = new JobParametersBuilder()
        .addString("inputFile", "/data/sales-2026-11-29.csv")
        .addString("batchDate", "2026-11-29")
        .toJobParameters();

JobExecution execution = jobLauncher.run(importSalesJob, params);
System.out.println(execution.getId());
```

Key imports are `org.springframework.batch.core.JobParameters`, `org.springframework.batch.core.JobExecution`, `org.springframework.batch.core.JobParametersBuilder`, `org.springframework.batch.core.launch.JobLauncher`, and `org.springframework.batch.core.Job`.

**Important:** To restart a failed job, you must supply the same identifying parameters and a valid restart policy. Auto-incrementing `run.id` or attaching a fresh timestamp on every attempt typically creates a **new JobInstance**, causing data to be read from the beginning instead of resuming the previous run.

### `ExecutionContext` Is Not for Storing All Business State

Spring Batch provides Job-scoped and Step-scoped `ExecutionContext` to persist values needed for re-execution, such as reader position, data page, or serializable checkpoints. `ItemStream` components interact with the context via `open`, `update`, and `close`.

However, `ExecutionContext` is unsuitable for storing millions of records, large objects, or unmanaged sensitive data. Keep state compact and stable across runs; large business data should live in a DB, file, or dedicated storage. If a reader does not support checkpoints, data ordering changes, or the source data mutates, design progress keys at the business layer.

## 8. Policy-Driven Error Handling: Fail, Filter, Skip, and Retry

These four behaviors have distinct meanings:

| Handling Approach | When to Choose? | Impact on Result |
| --- | --- | --- |
| **Filter** | Record is valid but out of processing scope. | Processor returns `null`, increments `filterCount`. |
| **Skip** | Invalid record can be bypassed per defined policy. | Increments skip count; log the failed record for reconciliation. |
| **Retry** | Transient error likely to resolve on its own, e.g., brief DB/network overload. | Retries within a limit; can increase runtime and external interactions. |
| **Fail** | Severe error or skip/retry limit exceeded. | Step/Job FAILED; data handling and restart depend on checkpoints/transactions. |

Fault tolerance configuration can be added to a Step (illustrative snippet assuming an application exception `InvalidRowException` and Spring JDBC):

```java
return new StepBuilder("importSalesStep", repository)
        .<RawSale, NormalizedSale>chunk(100, transactionManager)
        .reader(saleReader)
        .processor(saleProcessor)
        .writer(saleWriter)
        .faultTolerant()
        .retry(org.springframework.dao.TransientDataAccessException.class)
        .retryLimit(3)
        .skip(InvalidRowException.class)
        .skipLimit(10)
        .build();
```

`InvalidRowException` here is an application-defined exception type. This is a **configuration variant** of the Step in section 5; do not register two Step beans with the same name in the same configuration. Production policy must explicitly specify exception types, allowed counts, and responsibility for persisting skipped records. `skipLimit(10)` caps the number of skipped items before the Step transitions to failure.

Principles to uphold:

- Never retry infinitely on permanent data errors, such as missing product codes or negative amounts.
- Do not use skip to mask severe systemic failures; cap the error rate or stop the batch per business requirements.
- Retrying calls with external side effects requires **idempotency**, because a prior attempt may have succeeded even if the caller did not receive the response.
- When a chunk rolls back, some items may be reprocessed; processors with side effects or time dependencies must be designed accordingly.
- `ItemWriter` reporting success does not replace output reconciliation, especially when multiple destinations exist or data is written outside the Step transaction.

## 9. Designing Progress and Operability for Production Batches

Suppose a system must import 500,000 rows nightly, data contains malformed lines, the source is occasionally slow, and stakeholders want a progress monitoring page.

A pragmatic design:

1. **Clear batch identification:** `batchDate` parameter, data source code, and input version. Ensure each JobInstance maps to a single verifiable unit of data.
2. **Logical Step separation:** verify input → import/transform → reconcile → mark complete. Each Step produces understandable outcomes and error details.
3. **Choose restartable readers:** use readers with checkpoints suited to CSV/JDBC; keep source data consistent across runs.
4. **Choose chunk size after measuring:** start moderate, then measure memory, commit latency, throughput, and rollback cost.
5. **Write output safely:** define unique keys, upsert/idempotency, or duplicate-prevention policies. If using multiple databases, define transaction guarantees explicitly.
6. **Bound errors:** classify invalid records, transient errors, and fatal errors; set retry/skip limits and persist failed rows to an error table/file for reconciliation.
7. **Meaningful progress tracking:** read metadata from JobRepository/JobExplorer, supplement with throughput and timestamps; only show % when the denominator is stable.
8. **Controlled restart operations:** on FAILED/STOPPED, inspect checkpoints, Job parameters, side effects, and committed outputs before re-running the same JobInstance.
9. **End-of-Job reconciliation:** verify read, filtered, skipped, and written counts alongside actual record counts in the target system; only mark business success when all criteria pass.

### Progress Is More Than a Percentage

A dashboard can present:

```text
Job: importSalesJob
Batch: 2026-11-29 / source-A
Status: STARTED
Step: importSalesStep

Input total (snapshot): 500,000 rows
Read successfully:      318,000
Filtered:                 12,000
Skipped on read:             150
Written:                 305,850
Last checkpoint:         10:42:30
Throughput:              1,850 rows/s (rolling)
Business reconciliation: PENDING
```

These numbers are **illustrative**. In practice, define denominators consistently: data line count, items read, items skipped on error, items filtered, and items written. Do not assume every read/write count in a mid-run snapshot aligns exactly at every sampling instant.

## 10. Spring Batch Limitations and Integration with Other Models

Spring Batch specializes in jobs with **a defined start, bounded scope, and terminal state**. The framework can integrate with message brokers or execute via partitioning, but it does not turn a Job into an unbounded streaming engine with watermarks, event-time windows, and distributed state.

| Need | Suitable Approach |
| --- | --- |
| Import millions of records end-of-day, needing restart and progress reporting | Spring Batch with Job/Step/Chunk. |
| Transform a small `List` or `Stream` within a single request | Java Collections / Stream API. |
| Execute several independent I/O operations concurrently | `ExecutorService` / `CompletableFuture`; manage bounds and cancellation. |
| Process continuously arriving events by time windows and event-time | Consider an appropriate streaming engine; Spring Batch can handle offline stages or backfills. |
| Run a Job across multiple nodes | Design partitioning/remote chunking, data splitting, and suitable infrastructure; Spring Batch does not provide distributed guarantees without configuration. |
| Trigger a Job on schedule | External scheduler or orchestrator paired with JobLauncher. |

When enabling parallel execution in Spring Batch, verify **reader/writer thread safety**, output ordering, checkpoint consistency, and concurrent access to shared datasets. Never share a stateful `FlatFileItemReader` across multiple threads without proper synchronization or source partitioning. Increasing threads also cannot overcome DB connection limits, API rate limits, memory capacity, or transaction log sizing.

### Understanding Data Guarantees Accurately

**"Job COMPLETED"** indicates execution status according to the framework. It does not automatically prove every related business action completed accurately on external systems. For critical data, enforce DB constraints, transactions, identifying keys, event logs, and reconciliation steps.

**"Restartable"** depends on stateful recovery support in readers, writers, and infrastructure. When input data mutates or outputs are non-idempotent, restarts can create duplicates or omissions unless designed upfront.

**"Has progress"** means metadata exists to observe status and counters. Estimated time remaining is only a projection when the denominator and rate are relatively stable; processing status is not a guarantee of completion time.

## 11. Self-Check Scenarios

**Scenario A:** A Step reads 1,000 records, the processor returns `null` for 100 out-of-scope records, and 900 records are written successfully. Does differing `readCount` and `writeCount` mean data loss?

**Answer:** No. This can be intentional filtering. Cross-check `filterCount`, skip counters, and output data before concluding.

**Scenario B:** A CSV import Job fails after committing several chunks. An operator adds a new `run.id` parameter and re-runs to "resume". Will the job restart from the old checkpoint?

**Answer:** Usually no. A new identifying parameter creates a new JobInstance; the run risks starting over from the beginning. To restart, use the same JobInstance, a durable metadata repository, and readers/writers supporting state recovery.

**Scenario C:** The UI shows `readCount / total = 100%` but the Job has status FAILED because the writer failed to commit the last chunk. Should "success" be reported?

**Answer:** No. Read item count does not replace Job status or reconciliation results. Handle the error, inspect committed records, and conclude the Job based on business criteria.

**Scenario D:** A Step calls an API to update external data outside the DB and retries on timeout. Can the retry update data twice?

**Answer:** Yes. A timeout does not prove the first request failed. An idempotency key or reconciliation mechanism is needed alongside a bounded retry policy.

**Remember:** In a DATA_PROCESSING system, Spring Batch provides the structure for **batch jobs with progress tracking and recoverability**: Job defines the objective; Step and Chunk divide work into manageable units; JobRepository persists history and checkpoints; JobExplorer supports observability. Data transformation logic, retry/skip rules, source–sink consistency, and final reconciliation remain the application's design responsibility.
