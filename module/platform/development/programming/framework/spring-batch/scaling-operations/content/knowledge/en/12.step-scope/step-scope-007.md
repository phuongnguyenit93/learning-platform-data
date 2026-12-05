# The `input.fileName` Placeholder and Late Binding in Spring Batch

## 1. The Problem: File Name Known Only When the Job Starts

A daily data import system may need to read different files:

~~~text
/data/import/customers-2026-11-24.csv
/data/import/customers-2026-11-25.csv
/data/import/customers-2026-11-26.csv
~~~

If you hardcode the path into a `FlatFileItemReader` bean, every file change forces you to modify configuration or redeploy the application. A better approach is letting the job launcher pass the file name via a **job parameter** keyed as `input.fileName`; the reader retrieves that value only when a `StepExecution` starts.

In Spring Batch, the common expression is:

~~~java
@Value("#{jobParameters['input.fileName']}") String inputFileName
~~~

This is **late binding**: the bean is defined when Spring builds the application context, while the `input.fileName` value is bound to the bean at step execution time. The bean must be annotated with **`@StepScope`** (or another appropriate scope) for this mechanism to work properly.

This **"The `input.fileName` Placeholder"** lesson belongs to the **Step scope** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module targets scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed processing; hence you need to understand not only placeholder syntax, but also thread safety, retry/restart, worker services, bottleneck measurement, and data correctness.

After this lesson, you will be able to:

- Write `#{jobParameters['input.fileName']}` accurately and understand each part of the expression.
- Distinguish **Spring property placeholders** `${input.fileName}` from **SpEL** `#{...}` reading from job/step contexts.
- Build a `@StepScope` reader with a stable name, checkpointing, and a file path pulled from job parameters.
- Pass `input.fileName` when launching a job, understanding identifying parameters and restarts.
- Transition from one file per job to one file per partition using `stepExecutionContext`.
- Diagnose missing-parameter errors, non-existent files, file mutations across restarts, and unreachable paths on workers.

Java examples use **Java 17+, Spring Batch 5.x, and Spring Boot 3.x**. When moving across major versions, verify the APIs, imports, and job-launching mechanisms of your specific version.

## 2. `input.fileName` Is a Dotted Key Name

Syntax breakdown:

~~~java
@Value("#{jobParameters['input.fileName']}")
~~~

| Component | Meaning |
|---|---|
| `@Value(...)` | Spring injects the expression result into a bean parameter or field |
| `#{...}` | Spring Expression Language (**SpEL**) syntax |
| `jobParameters` | Parameters belonging to the running job execution, exposed by Spring Batch within scope |
| `['input.fileName']` | Accesses **a literal key** named exactly `input.fileName` |
| `inputFileName` | Java variable name; does not need to match the key |

The dot in `input.fileName` is **a character inside the key name**, not a directive to access a `fileName` property on an `input` object. Bracket notation with quotes is the clear, explicit choice:

~~~java
// Correct: a single key named "input.fileName".
@Value("#{jobParameters['input.fileName']}") String fileName

// Avoid using dot notation to express a dotted key:
// @Value("#{jobParameters.input.fileName}") String fileName
~~~

Keys such as `input.fileName`, `input.fileFormat`, and `import.businessDate` can all exist; however, launchers, schedulers, and workers must agree strictly on key casing and punctuation.

### Property Placeholders `${...}` vs. SpEL `#{...}`

~~~java
// Reads an application environment property, e.g. from application.yml:
@Value("${input.fileName}") String configuredFile

// Reads JobParameters specific to a batch run:
@Value("#{jobParameters['input.fileName']}") String runtimeFile
~~~

| Expression | Source | Best-Suited Scenario |
|---|---|---|
| `${input.fileName}` | Spring `Environment`: `application.yml`, system properties, environment variables... | Default path or **deployment** configuration |
| `#{jobParameters['input.fileName']}` | `JobParameters` of the current run | Each launch can pick a **different file** |
| `#{jobExecutionContext['input.fileName']}` | `JobExecutionContext` | File prepared by an earlier step for a later step |
| `#{stepExecutionContext['input.fileName']}` | `StepExecutionContext` | Each step/partition receives its **own dedicated file** |

A SpEL expression can be evaluated by Spring during bean creation. If the bean is instantiated too early, **no execution `JobParameters` exist yet** to read. Thus, getting the `#{...}` syntax right is not enough by itself: the bean must also be instantiated at the right time.

## 3. Role of `@StepScope` and Late Binding Timing

A regular `@Bean` is singleton-scoped and created when the application context starts. `@StepScope` declares a **scoped proxy** so the actual target object is created only when an active `StepExecution` exists.

~~~mermaid
flowchart TD
    A[Spring Boot startup] --> B[Register Job, Step, scoped reader proxy]
    B --> C[JobLauncher runs with JobParameters]
    C --> D[StepExecution starts]
    D --> E[StepScope creates target reader]
    E --> F["SpEL looks up key input.fileName"]
    F --> G[FlatFileItemReader opens file]
    G --> H[Read chunks and checkpoint]
    H --> I[Close reader, StepExecution ends]
~~~

Minimal example:

~~~java
@Bean
@StepScope
public FlatFileItemReader<CustomerRow> customerReader(
        @Value("#{jobParameters['input.fileName']}") String path) {
    return createCustomerReader(path);
}
~~~

`createCustomerReader` here is an illustrative helper; the next section replaces it with a full builder. Each `StepExecution` gets its own target reader, allowing partitions to use distinct context values without sharing a global cursor.

**`@StepScope` does not create extra threads.** Concurrency comes from a `TaskExecutor`, partition handler, parallel flow, or worker service. Conversely, if multiple threads share **a single** `StepExecution`, `@StepScope` does not automatically make `FlatFileItemReader` thread-safe; you must still evaluate cursor access and checkpointing.

### Why Does the Bean's Return Type Matter?

`FlatFileItemReader` also implements `ItemStream` and must receive `open`, `update`, and `close` calls for checkpointing/restarts. When writing `@Bean`, return **the concrete type** (or an interface fully exposing `ItemStream`), rather than just `ItemReader<CustomerRow>`, so the lifecycle is properly exposed through the proxy:

~~~java
@Bean
@StepScope
FlatFileItemReader<CustomerRow> customerReader(/* ... */) {
    // ...
}
~~~

This is not merely code style. When the stream lifecycle goes unrecognized, a run can read data yet **fail to save or restore progress** as expected.

## 4. End-to-End Example: CSV Import with `input.fileName`

Assume the CSV file has a header:

~~~csv
id,email
1001,a@example.org
1002,b@example.org
1003,c@example.org
~~~

And a PostgreSQL target table:

~~~sql
CREATE TABLE customer_import (
    id BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL
);
~~~

### 4.1. Reader, Writer, Step, and Job Beans

This is a Spring Batch 5.x configuration class. The application must provide `JobRepository`, `PlatformTransactionManager`, `DataSource`, and the corresponding Spring Batch metadata schema.

~~~java
import javax.sql.DataSource;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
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
public class CustomerImportJobConfiguration {
    public record CustomerRow(long id, String email) {}

    @Bean
    @StepScope
    public FlatFileItemReader<CustomerRow> customerReader(
            @Value("#{jobParameters['input.fileName']}") String inputFileName) {

        if (inputFileName == null || inputFileName.isBlank()) {
            throw new IllegalArgumentException(
                    "Required job parameter: input.fileName");
        }

        return new FlatFileItemReaderBuilder<CustomerRow>()
                .name("customerReader")
                .resource(new FileSystemResource(inputFileName))
                .encoding("UTF-8")
                .strict(true)
                .linesToSkip(1) // Skip header "id,email"
                .delimited()
                .names("id", "email")
                .fieldSetMapper(fs -> new CustomerRow(
                        fs.readLong("id"),
                        fs.readString("email")))
                .saveState(true)
                .build();
    }

    @Bean
    public JdbcBatchItemWriter<CustomerRow> customerWriter(
            DataSource dataSource) {

        return new JdbcBatchItemWriterBuilder<CustomerRow>()
                .dataSource(dataSource)
                .sql("""
                    INSERT INTO customer_import (id, email)
                    VALUES (:id, :email)
                    ON CONFLICT (id)
                    DO UPDATE SET email = EXCLUDED.email
                    """)
                .itemSqlParameterSourceProvider(row ->
                        new MapSqlParameterSource()
                                .addValue("id", row.id())
                                .addValue("email", row.email()))
                .build();
    }

    @Bean
    public Step importCustomersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            FlatFileItemReader<CustomerRow> customerReader,
            JdbcBatchItemWriter<CustomerRow> customerWriter) {

        return new StepBuilder("importCustomersStep", jobRepository)
                .<CustomerRow, CustomerRow>chunk(200, transactionManager)
                .reader(customerReader)
                .writer(customerWriter)
                .build();
    }

    @Bean
    public Job importCustomersJob(
            JobRepository jobRepository,
            Step importCustomersStep) {

        return new JobBuilder("importCustomersJob", jobRepository)
                .start(importCustomersStep)
                .build();
    }
}
~~~

Key takeaways:

1. The reader pulls the file name from **`JobParameters` of the running execution**, not an environment variable or singleton field.
2. `@StepScope` defers `@Value` evaluation until the step runs; when wiring the `Step`, the dependency is just a proxy.
3. `name("customerReader")` allows `ItemStream` to persist checkpoints under a stable name.
4. `strict(true)` ensures an unopenable resource fails loudly rather than silently processing 0 records.
5. `linesToSkip(1)` skips the CSV header. Adjust this if the file has no header.
6. `chunk(200)` caps the number of items per transaction/chunk; it does **not** spawn 200 threads.
7. The SQL `ON CONFLICT` clause uses **PostgreSQL** syntax; it demonstrates idempotent upserts on the same ID. Other databases require their respective upsert syntax.

Real applications also need CSV schema validation, malformed-line policies, skip/retry rules, and record reconciliation. An idempotent upsert on this table **does not guarantee** that other side effects (APIs, emails, message brokers) are also idempotent.

### 4.2. Providing Parameters When Launching the Job

Use `JobParametersBuilder` to clearly illustrate passing keys without relying on the CLI syntax of one specific Spring Boot version:

~~~java
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;

// Inside a service method with JobLauncher and Job injected:
JobParameters parameters = new JobParametersBuilder()
        .addString("input.fileName",
                   "/data/import/customers-2026-11-26.csv", true)
        .addString("businessDate", "2026-11-26", true)
        .toJobParameters();

jobLauncher.run(importCustomersJob, parameters);
~~~

`true` in `addString(..., true)` marks the parameter as **identifying**. This snippet belongs inside a service or command handler method, with `jobLauncher` and `importCustomersJob` injected as dependencies.

When launching jobs explicitly via an API, scheduler, or code, it is common to set:

~~~yaml
spring:
  batch:
    job:
      enabled: false
~~~

so Spring Boot does not auto-run jobs at startup outside the intended orchestration flow. **Never assume** a command-line `--input.fileName=/path` argument automatically becomes a Spring Batch `JobParameter` across every version or startup mechanism; it may merely become a Spring `Environment` property. Always verify how your application maps arguments into `JobParameters`.

### 4.3. Identifying Parameters and `JobInstance`

Spring Batch identifies a `JobInstance` by job name and **identifying `JobParameters`**. If changing files means changing the dataset, marking `input.fileName` as identifying gives each file an independent instance:

| Launch Attempt | `input.fileName` | `businessDate` | Identity Outcome |
|---|---|---|---|
| Run 1 | `customers-2026-11-25.csv` | `2026-11-25` | Job instance for the 25th |
| Run 2 | `customers-2026-11-26.csv` | `2026-11-26` | Different job instance |
| Restart of Run 2 | `customers-2026-11-26.csv` | `2026-11-26` | Same identifying values; reuses prior metadata per lifecycle |

If a job instance is already `COMPLETED`, relaunching with the same identifying parameters is normally rejected (e.g., `JobInstanceAlreadyCompleteException`). For a failed instance, restarting with the same identifying parameters lets the framework reuse prior execution metadata. Injecting a new `run.id` can inadvertently create a **different job instance** and reprocess from the start.

**An identical path does not guarantee identical data.** A file can be overwritten under the same name. When exact recovery is critical, lock down an additional checksum, file version, object generation, or snapshot key and verify it before restarting.

## 5. Same Key `input.fileName`, Three Different Data Scopes

### 5.1. `JobParameters`: One File per Run

~~~java
@Value("#{jobParameters['input.fileName']}") String inputFileName
~~~

Use when the scheduler or API picks the file at launch time. Every step in the same job execution can access that parameter; remote worker services also need the corresponding execution metadata for late binding.

### 5.2. `JobExecutionContext`: File Created by an Earlier Step

~~~java
@Value("#{jobExecutionContext['input.fileName']}") String inputFileName
~~~

Suppose `prepareInputStep` creates a snapshot and writes the path into its own **step context**. `consumeInputStep` **cannot read** that key via `stepExecutionContext[...]`, because the two steps own separate contexts. You can promote the key using `ExecutionContextPromotionListener`:

~~~text
prepareInputStep:
  stepExecutionContext["input.fileName"] = "/data/snapshots/input-v3.csv"
  -- promotion --> jobExecutionContext["input.fileName"]

consumeInputStep:
  @Value("#{jobExecutionContext['input.fileName']}")
~~~

Attach the promotion listener to the data-producing step and enforce proper step ordering. Never treat `JobExecutionContext` as a shared concurrent map written continuously by multiple parallel steps; if a shared manifest is needed, a DB record or versioned object store entry is easier to manage.

### 5.3. `StepExecutionContext`: One File per Partition

~~~java
@Value("#{stepExecutionContext['input.fileName']}") String inputFileName
~~~

This is the right choice when **each partition processes a separate file**. The manager/`Partitioner` produces separate contexts:

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class FileListPartitioner implements Partitioner {
    private final List<String> immutableFiles;

    public FileListPartitioner(List<String> immutableFiles) {
        this.immutableFiles = List.copyOf(immutableFiles);
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> plan = new LinkedHashMap<>();
        for (int i = 0; i < immutableFiles.size(); i++) {
            ExecutionContext context = new ExecutionContext();
            context.putString("input.fileName", immutableFiles.get(i));
            plan.put("filePartition" + i, context);
        }
        return plan;
    }
}
~~~

`gridSize` does not directly dictate the partition count in this example: the number of entries equals the number of files in the immutable manifest. Production should pull the file list from a manifest **stable across the job instance's lifecycle**, rather than rescanning a mutating directory and renumbering partitions on restart.

Update the reader's expression to fetch the file for the **exact partition**:

~~~java
@Bean
@StepScope
public FlatFileItemReader<CustomerRow> partitionedCustomerReader(
        @Value("#{stepExecutionContext['input.fileName']}") String fileName) {

    if (fileName == null || fileName.isBlank()) {
        throw new IllegalArgumentException("Missing partition file name");
    }
    return new FlatFileItemReaderBuilder<CustomerRow>()
            .name("partitionedCustomerReader")
            .resource(new FileSystemResource(fileName))
            .linesToSkip(1)
            .delimited()
            .names("id", "email")
            .fieldSetMapper(fs -> new CustomerRow(
                    fs.readLong("id"), fs.readString("email")))
            .build();
}
~~~

This is an **alternative variant**, not a bean shared alongside `customerReader` in the same step. `CustomerRow` is the DTO/record from the previous example and must be imported or moved to a shared package if placed in another class.

**Warning:** if the manager creates 12 partitions yet all 12 readers still evaluate `#{jobParameters['input.fileName']}`, they can all read **the exact same full file** and process duplicates. `@StepScope` gives each partition its own reader, **not automatic data boundary splitting**. Boundaries must come from the partition plan or the reader.

### Avoiding Silent Fallback to a Shared File

An expression could pick the step context file if present and fall back to a job parameter. However, if the intent is **one file per partition**, fallback can mask a missing-key dispatch bug and cause multiple workers to process the shared file. For critical jobs, **fail fast** if a partition context lacks `input.fileName`.

## 6. Remote Workers and Real File Paths

In local partitioning, the reader opens files on the application's local filesystem. In **remote partitioning**, the target reader is instantiated inside a **worker process**; `input.fileName` must be accessible from the worker's environment, not solely the manager's machine.

~~~mermaid
flowchart LR
    S[Scheduler] -->|JobParameters| M[Manager]
    M -->|StepExecutionRequest| Q[(Broker)]
    Q --> W1[Worker A]
    Q --> W2[Worker B]
    W1 -->|Reads input.fileName| FS[(Shared storage)]
    W2 -->|Reads input.fileName| FS
    M <-->|Metadata| JR[(JobRepository)]
    W1 <-->|Metadata| JR
    W2 <-->|Metadata| JR
~~~

Having `/home/me/customers.csv` on the manager host does not mean a worker container sees a file at that path. Suitable patterns include:

- **Shared volume:** mount data at a consistent path, e.g. `/data/import/...`, on every worker pod.
- **Object storage:** pass an object key/URI with version and use a resource/adapter capable of streaming/reading objects; `FileSystemResource` **does not natively understand** URIs like `s3://...`.
- **Manifest:** split a list of files/keys into stable partitions, with each worker reading its assigned slice.
- **Staging step:** prepare snapshots somewhere workers can reach, write the location/version to context, and then run the consumer step.

Job parameters typically carry only **the source identifier**, not raw file bytes. A single large file on a shared volume can also become an I/O bottleneck when many workers read concurrently; measure storage throughput and read latency before scaling pods.

### Hardening When File Names Originate From an API

If callers can pass `input.fileName`, never blindly open arbitrary paths. Enforce directory/prefix allowlists, permissions, extension/format checks, size limits, symlink/path-traversal guards, and resource ownership. For object storage, enforce least-privilege IAM. Never store tokens, passwords, or sensitive presigned URLs in `JobParameters` or logs where metadata persists long-term.

## 7. Checkpointing and Restarts with Dynamic File Names

`FlatFileItemReader` implements `ItemStream`; during chunk processing, the framework coordinates reads and saves progress into `StepExecutionContext`. A context may look like:

~~~text
JobParameters:
  input.fileName = "/data/import/customers-2026-11-26.csv"

StepExecutionContext:
  customerReader.read.count = 400  (illustrative)
  ...                              (other internal keys)
~~~

Do not manually alter checkpoint keys managed by the reader. The name `customerReader` forms part of how state keys are persisted; renaming it before a restart can prevent the reader from finding its prior checkpoint.

Conditions for reliable recovery:

1. Relaunch **the same JobInstance** using the original identifying `JobParameters` after an execution fails.
2. Keep the referenced file **and its contents/version** unchanged.
3. Keep step names, partition names, and `ItemStream` names stable.
4. Keep state persistence enabled and follow proper `open/update/close` lifecycles.
5. Ensure CSV format, encoding, headers, and line ordering remain unchanged.
6. Writers and out-of-transaction side effects must be idempotent.

If a file is overwritten at the same path after a worker has processed 400 lines, line 401 on restart may be an entirely different record. Spring Batch **does not automatically verify checksums** if the application provides only a file name. For critical data, record and verify checksums/versions, or move inputs onto immutable snapshots.

### Retries and Side Effects

In the PostgreSQL example, upserting by `id` lets the same record re-execute without inserting duplicate rows. Yet if a writer also emits events or calls an API, committing the DB transaction and executing the external side effect may not be atomic. Use idempotency keys, transactional outboxes, or deduplication mechanisms rather than relying solely on checkpoints.

**Never mutate `input.fileName` inside a running `StepExecution`** expecting the reader to switch files mid-stream. To process a new source, use a separate step, partition, or clearly identified and orchestrated job instance.

## 8. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `inputFileName == null` | Job lacks `input.fileName` key or key has casing typo | Check launch parameters and add required validation |
| `No context holder available for step scope` | Accessing target bean outside `StepExecution` | Let the framework run the step or use test scope utilities |
| `${input.fileName}` never changes across jobs | Reading application property instead of per-run parameter | Use `#{jobParameters['input.fileName']}` |
| Dotted SpEL key misbehaves | Using property navigation instead of literal key lookup | Use `jobParameters['input.fileName']` |
| Reader fails to open file | File missing on worker, insufficient permissions, wrong mount | Check mount/permissions inside the failing worker process |
| All partitions read the same file | Reader reads job-level parameter instead of partition context | Use `stepExecutionContext['input.fileName']` |
| Restart reads at wrong position | Input mutated, reader renamed, or checkpointing disabled | Lock snapshots, keep stream names fixed, test restarts |
| Completed job refuses to re-run | Same identifying parameters as a `COMPLETED` instance | Respect lifecycle or intentionally create a new instance |
| Adding workers lowers throughput | Storage/DB pool bottlenecked or skewed file sizes | Measure I/O, JDBC waits, and per-partition durations |

### Testing Scoped Beans with `spring-batch-test`

`StepScopeTestUtils` activates the scope in tests. This is an **illustrative skeleton**, not a full test:

~~~java
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.test.MetaDataInstanceFactory;
import org.springframework.batch.test.scope.StepScopeTestUtils;

StepExecution execution = MetaDataInstanceFactory.createStepExecution();

StepScopeTestUtils.doInStepScope(execution, () -> {
    // Inside the callback, fetch the @StepScope bean from ApplicationContext.
    // To test jobParameters['input.fileName'], create a JobExecution
    // with JobParameters containing that key and attach the StepExecution.
    return null;
});
~~~

To prove the reader binds properly, tests should construct a `JobExecution` carrying `JobParameters` via the appropriate factory/builder, resolve the scoped reader, open a test file, read the first record, and close the stream. Add integration tests backed by metadata DB and real files, including mid-chunk failure and restart scenarios.

## 9. Performance and Observability When Scaling Spring Batch

`@StepScope` isolates state; it **does not directly increase throughput**. Worker count and I/O capacity govern speed:

| Dimension | Metrics to Track | Question |
|---|---|---|
| Job/step | `jobExecutionId`, `stepExecutionId`, duration, `readCount`, `writeCount`, rollbacks | Did the reader pick the right source and read everything? |
| Partition | Partition name, file key, row count, p95/p99 duration | Is one oversized file stalling the entire job? |
| Storage | Read latency, throughput, open file descriptors, error rate | Are concurrent workers saturating storage? |
| JVM | CPU, heap/GC, thread count, file handles | Are too many readers active at once? |
| Database | JDBC pool active/pending, SQL latency, lock waits | Is the writer or metadata DB the bottleneck? |
| Business | Expected, succeeded, failed, duplicate IDs, input version | Did restart preserve data correctness? |

For example, with 40 files and 4 workers, the manager can create 40 partitions while at most 4 execute concurrently if each worker handles one task at a time. Scaling to 8 workers can improve throughput **if** storage, DB, and pools have headroom; conversely, having more workers read from one slow disk can increase latency.

In a **multi-threaded step** where multiple chunks share one reader within a single `StepExecution`, `FlatFileItemReader` is not thread-safe by default. Usually it is better to split into independent `StepExecution` instances per file/range, or carefully engineer synchronization and checkpointing when partitioning is impossible.

### Production Runbook for File Name Errors

1. Using `jobExecutionId`, inspect `JobParameters` for the `input.fileName` key and source value; avoid logging sensitive URIs.
2. Check whether the reader is designed to pull from **job parameters** or **step execution context**.
3. Verify file/object version, permissions, and mounts inside the exact failing worker.
4. On restart, check checksum/version consistency and the `ItemStream` checkpoint.
5. Verify partitions do not overlap files/ranges and reconcile record counts before replaying.
6. Measure storage/DB waits before increasing concurrency or resizing pools.

## 10. Checklist for Using Placeholders Properly

- [ ] Launch key name is `input.fileName`, matching exact casing.
- [ ] Use `#{jobParameters['input.fileName']}` for per-run parameters; do not confuse with `${input.fileName}`.
- [ ] Reader uses `@StepScope`, return type exposes `ItemStream`, and reader name stays fixed.
- [ ] Validation catches missing keys, blank paths, unopenable files, and malformed formats.
- [ ] File-partitioned steps use `#{stepExecutionContext['input.fileName']}` with one file per partition.
- [ ] Identifying parameters, manifests, input versions, and checkpoints remain consistent across restarts.
- [ ] Worker services can actually access the file from their own environment.
- [ ] Writers are idempotent; out-of-transaction side effects have deduplication.
- [ ] Logs and metrics include execution/partition IDs and non-sensitive input identifiers.
- [ ] Tested missing files, bad headers, worker crashes mid-chunk, and input mutation scenarios on restart.

## 11. Exercises and Self-Check Questions

### Exercise 1 — Comparing Two Placeholders

Create `application.yml` with `input.fileName: /data/default.csv`, then launch the job with `JobParametersBuilder.addString("input.fileName", "/data/actual.csv", true)`. Write two demo beans using `${input.fileName}` and `#{jobParameters['input.fileName']}`. Explain why they read from two different sources.

### Exercise 2 — Missing Parameter

Launch the job omitting the `input.fileName` key, then misspell it as `input.filename`. Observe the failure and add explicit validation as soon as the reader is created. Verify the job does not falsely report completion with 0 records.

### Exercise 3 — One File per Partition

Create a manifest of six independent CSVs. Use `FileListPartitioner` to generate six `StepExecutionContext` entries with separate `input.fileName` values; update the reader expression and run with two, then four workers. Reconcile that no file is missing or processed twice.

### Exercise 4 — Checkpoint-Based Restart

Make the writer fail after a few chunks. Restart with **the same identifying `JobParameters`** and an immutable file, comparing checkpoints and written rows. In an isolated test environment, try editing the file at the same path to explain why checkpoints cannot be trusted if the source mutated.

### Exercise 5 — Worker Cannot See the File

Suppose the manager uses `/host/input/customers.csv` while the worker container only mounts `/mnt/data/customers.csv`. Design a shared volume/path mapping or object key strategy; add validation, permissions, and safe diagnostic logging.

**Self-Check:** What does the dot in `input.fileName` signify inside `['...']`? Why is `@StepScope` still needed even when the SpEL syntax is valid? What is the difference between a file name in `JobParameters` versus `StepExecutionContext`? Why must restarts keep the source immutable? Why does scaling from two to eight workers not guarantee reading files four times faster?

## 12. Conclusion

`input.fileName` is a classic input key for late binding. `#{jobParameters['input.fileName']}` allows every launch to select a different file without changing application configuration; combining it with `@StepScope` ensures the reader receives the value right when `StepExecution` starts and maintains an isolated checkpoint.

When scaling, pick **the right placeholder scope**: `JobParameters` for job-wide inputs, `JobExecutionContext` for data prepared and shared across steps, and `StepExecutionContext` for per-partition inputs. Correctness still depends on **immutable files across restarts, worker accessibility, the `ItemStream` lifecycle, idempotency, and real resource limits**; no placeholder or scope guarantees those conditions on its own.
