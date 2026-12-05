# JobLaunchingGateway and integration flows in Spring Batch

> **Chapter:** Spring Batch Integration  
> **Objective:** Use Spring Integration to receive events, convert them into `JobLaunchRequest`, launch Spring Batch via `JobLaunchingGateway`, distinguish launch responses from completion status, and design safe orchestration flows for high-volume workloads. Examples use **Spring Batch 5.2.x**, Spring Integration Java DSL, and Java 17.

## 1. Problem statement: Automatically running a batch job when a new file arrives

A data processing service receives CSV files from partners over SFTP, a synced directory, or object storage. Each file must trigger an invoice import job. The system also has to handle requirements harder than calling `jobLauncher.run(...)` directly:

- Files may arrive continuously while a single job takes tens of minutes to finish.
- A notification may be redelivered or a file may be detected multiple times.
- A job may fail to launch, launch successfully yet **fail during execution**, or still be running when the caller needs a response.
- With large data volumes, multiple concurrent jobs can exhaust connection pools or increase database lock waits.
- Operations need to trace from an input event to its `JobExecution`, track progress, and restart the right `JobInstance`.

Spring Batch Integration combines two responsibilities:

1. **Spring Integration** builds an *integration flow* to ingest messages, filter, transform, route, and handle errors.
2. **Spring Batch** executes jobs/steps and manages `JobInstance`, `JobExecution`, checkpoints, transactions, retries, and restarts via `JobRepository`.

`JobLaunchingGateway` sits at **the boundary between the two worlds**. It turns a message carrying a `JobLaunchRequest` into a job launch invocation, then passes the resulting `JobExecution` downstream in the flow.

This is a **job-launching orchestration** mechanism; it does not automatically turn steps into parallel steps, multi-threaded chunks, or remote workers. Scaling inside the job still has to be configured separately.

## 2. Standard flow: Message → JobLaunchRequest → JobExecution

```mermaid
flowchart TD
    A["File / SFTP / HTTP / message broker"] --> B["Inbound adapter"]
    B --> F["Filter + check file readiness"]
    F --> T["Transformer"]
    T --> R["JobLaunchRequest<br/>Job + JobParameters"]
    R --> G["JobLaunchingGateway"]
    G --> L["JobLauncher"]
    L --> JR[("JobRepository")]
    L --> JOB["Spring Batch Job<br/>reader / processor / writer"]
    G --> E["JobExecution reply"]
    E --> H["Log / response handler"]
    JOB --> JR
    JR --> MON["JobExplorer + dashboard<br/>latest status"]
    H --> MON
```

Role of each point:

| Component | Role | Do not confuse with |
| --- | --- | --- |
| **Inbound adapter** | Receives `File`, SFTP/JMS events, or payloads from an external source | It does not run Spring Batch by itself |
| **Filter/validator** | Rejects unsuitable inputs and requires file readiness | Filtering by `.csv` suffix does not verify upload completion |
| **Transformer** | Creates `JobLaunchRequest` | Should not execute logic importing millions of items here |
| **JobLaunchingGateway** | Receives request, invokes `JobLauncher`, and produces reply | Not a remote chunking gateway |
| **JobLauncher** | Creates/launches `JobExecution` using `JobRepository` | Does not dictate all threading inside steps |
| **JobRepository** | Persists execution state and supports restarts | Does not replace the business data store |
| **JobExplorer** | Reads back current metadata | Does not modify completed JobExecution outcomes |

Spring Batch 5.2 provides `org.springframework.batch.integration.launch.JobLaunchingGateway`, which internally delegates to `JobLaunchingMessageHandler`. The input payload must be `JobLaunchRequest`; the typical reply payload is `JobExecution`.

## 3. What does JobLaunchRequest contain?

`JobLaunchRequest` is an object bundling the **`Job`** to run and the **`JobParameters`** for that run:

```java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.integration.launch.JobLaunchRequest;

JobParameters params = new JobParametersBuilder()
        .addString("input.file.path", "/data/batch/ready/invoice-20261126.csv")
        .toJobParameters();

JobLaunchRequest request = new JobLaunchRequest(invoiceImportJob, params);
```

`invoiceImportJob` is the `Job` bean defined by the application. `JobLaunchRequest` **does not contain** step execution logic and does not start the job simply by being constructed.

### Role of JobParameters

Spring Batch identifies a `JobInstance` from **the Job name and the set of identifying `JobParameters`**. Designing parameters is therefore more than passing a path:

| Parameter | Example | Should it be identifying? |
| --- | --- | --- |
| `input.file.path` | `/data/batch/ready/invoice-20261126.csv` | Yes, when the path is immutable per import |
| `source.snapshot.id` | `snapshot-20261126-01` | Yes, when data is versioned |
| `business.date` | `2026-11-26` | Depends on business contract |
| `operator.note` | `scheduled-import` | Can be non-identifying |
| Random `launch.timestamp` | System clock on every poll | **Do not add by default** if you want deduplication/restarting the same instance |

Example distinguishing identifying parameters using the boolean-flag overload:

```java
JobParameters params = new JobParametersBuilder()
        .addString("source.snapshot.id", "snapshot-20261126-01", true)
        .addString("input.file.path", "/data/batch/ready/invoice.csv", false)
        .toJobParameters();
```

The snippet above is valid only when `snapshot.id` uniquely identifies an **immutable** version of the file. If a file at the same path has its contents overwritten without changing the snapshot ID, restarts may read stale or inconsistent data. Never use a non-identifying parameter to hide mutable input.

**Rule:** Same job and same set of identifying parameters → same `JobInstance`. An already `COMPLETED` instance normally cannot be launched again as a new run; a `FAILED` instance can be restarted if the job permits and metadata/readers support it.

## 4. Synchronous vs. asynchronous behavior is decided by JobLauncher

`JobLaunchingGateway` calls `JobLauncher`. In Spring Batch 5.2, `TaskExecutorJobLauncher` uses a `TaskExecutor` to determine whether work runs on the calling thread or another thread.

| Launcher configuration | When the gateway returns `JobExecution` | Meaning of status in the reply |
| --- | --- | --- |
| `SyncTaskExecutor` | Usually after the job has finished | Reflects the execution's terminal status |
| `ThreadPoolTaskExecutor` | Usually right after launch acceptance/handoff to another thread | May only be `STARTING`/`STARTED`; **does not prove the job succeeded** |
| Launch rejected before execution creation | No normal reply | Flow receives a launch error (e.g., messaging exception) |

```mermaid
sequenceDiagram
    participant S as Integration flow
    participant G as JobLaunchingGateway
    participant L as TaskExecutorJobLauncher
    participant J as Batch Job
    participant R as JobRepository
    S->>G: JobLaunchRequest
    G->>L: run(Job, JobParameters)
    L->>R: Create JobExecution
    alt Synchronous launcher
        L->>J: Run on calling thread
        J->>R: COMPLETED or FAILED
        J-->>L: Finish
        L-->>G: Final JobExecution
    else Asynchronous launcher
        L->>J: Schedule on executor
        L-->>G: Initial JobExecution
        J->>R: Update status later
    end
    G-->>S: Reply JobExecution
```

**Important note:** A job ending `FAILED` **does not necessarily make the gateway throw an exception**. Once a `JobExecution` is created, the launcher can return a `JobExecution` carrying `BatchStatus.FAILED`. Conversely, **unable-to-launch** errors (instance already running, invalid parameters, missing config, etc.) can raise `MessageHandlingException` wrapping the `JobLauncher` root cause.

Therefore, separate two questions:

- **Launch accepted?** Was a `JobExecution` created?
- **Job finished successfully?** When did `JobRepository` confirm terminal status and business completion criteria?

Do not treat the gateway's `reply-timeout` as a timeout for **the entire job duration**. It governs **sending the reply** into a potentially blocking channel—distinct from Spring Batch execution runtime.

## 5. Dependencies and minimum prerequisites

A matching Spring Boot application needs **compatible** component versions:

```text
org.springframework.boot:spring-boot-starter-batch
org.springframework.integration:spring-integration-core
org.springframework.integration:spring-integration-file
org.springframework.batch:spring-batch-integration
spring-boot-starter-jdbc + JDBC driver for your DB
```

The lines above are **reference dependency coordinates**, not a complete build file. When using the Spring Boot BOM, let the BOM manage Spring Batch/Integration versions; never mix Spring Batch 5.2 APIs with Spring Batch 6 artifacts.

Required infrastructure beans:

- A durable database-backed `JobRepository`; do not rely on in-JVM state for restarts.
- Declared `Job` and `Step` beans.
- A `JobLauncher` configured for the synchronous or asynchronous mode the application chooses.
- A `JobLaunchingGateway` taking that launcher.
- An `IntegrationFlow` with message source, transformer, and reply handling.
- A `JobExplorer` or listener to observe final outcomes.
- For file inbound flows: input directory, read permissions, staging policy, and duplicate prevention strategy.

## 6. Realistic job example: Reading CSV via JobParameters

This example imports an `invoiceId,amount` file into PostgreSQL. Demo table:

```sql
CREATE TABLE invoice_import (
    invoice_id BIGINT PRIMARY KEY,
    amount NUMERIC(18, 2) NOT NULL
);
```

Java 17 / Spring Batch 5.2 sample:

```java
package com.example.batch.integration;

import java.math.BigDecimal;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.FileSystemResource;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration(proxyBeanMethods = false)
public class InvoiceBatchConfig {

    public record Invoice(long invoiceId, BigDecimal amount) {}

    @Bean
    @StepScope
    public FlatFileItemReader<Invoice> invoiceCsvReader(
            @Value("#{jobParameters['input.file.path']}") String path) {

        return new FlatFileItemReaderBuilder<Invoice>()
                .name("invoiceCsvReader")
                .resource(new FileSystemResource(path))
                .linesToSkip(1)
                .delimited()
                .names("invoiceId", "amount")
                .fieldSetMapper(fields -> new Invoice(
                        fields.readLong("invoiceId"),
                        fields.readBigDecimal("amount")))
                .build();
    }

    @Bean
    public ItemWriter<Invoice> invoiceDbWriter(JdbcTemplate jdbcTemplate) {
        return chunk -> {
            for (Invoice item : chunk) {
                jdbcTemplate.update("""
                    INSERT INTO invoice_import(invoice_id, amount)
                    VALUES (?, ?)
                    ON CONFLICT (invoice_id)
                    DO UPDATE SET amount = EXCLUDED.amount
                    """, item.invoiceId(), item.amount());
            }
        };
    }

    @Bean
    public Step invoiceImportStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            FlatFileItemReader<Invoice> invoiceCsvReader,
            ItemWriter<Invoice> invoiceDbWriter) {

        return new StepBuilder("invoiceImportStep", repository)
                .<Invoice, Invoice>chunk(200, transactionManager)
                .reader(invoiceCsvReader)
                .writer(invoiceDbWriter)
                .build();
    }

    @Bean
    public Job invoiceImportJob(
            JobRepository repository, Step invoiceImportStep) {

        return new JobBuilder("invoiceImportJob", repository)
                .start(invoiceImportStep)
                .build();
    }
}
```

**Explicit limitations:**

1. `@StepScope` ensures the reader is instantiated with a `StepExecution` context and late-binds `input.file.path`; it does not open the file at application startup.
2. `ON CONFLICT DO UPDATE` makes re-writing **the exact same input** safely repeatable for the demo table. However, if two different files share an ID with different amounts, it could overwrite data unintentionally. Production requires source versions, checksums, unique business keys, and a conflict policy.
3. Chunks are managed by `PlatformTransactionManager`; JDBC transactions do not wrap file polling or the message broker.
4. For long-running jobs, source files must remain **immutable** throughout the run and any restarts; never let producers keep appending to a file already opened by the reader.
5. The job and step above do not yet include custom fault tolerance, validation/quarantine, or tracing. Exercises add these once the launching flow is clear.
6. If Spring Boot auto-launches Jobs at startup, control that setting in application config so the Job does not run **twice**: once at startup and once from the integration flow event.

## 7. Synchronous JobLaunchingGateway configuration

To observe behavior easily while learning, first configure a **synchronous** launcher. With `SyncTaskExecutor`, the call from the flow blocks until the job finishes.

```java
package com.example.batch.integration;

import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.batch.core.launch.support.TaskExecutorJobLauncher;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.launch.JobLaunchingGateway;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.SyncTaskExecutor;

@Configuration(proxyBeanMethods = false)
public class SynchronousJobLaunchConfig {

    @Bean
    public JobLauncher filePollingJobLauncher(JobRepository repository) {
        TaskExecutorJobLauncher launcher = new TaskExecutorJobLauncher();
        launcher.setJobRepository(repository);
        launcher.setTaskExecutor(new SyncTaskExecutor());
        return launcher;
    }

    @Bean
    public JobLaunchingGateway fileJobLaunchingGateway(
            JobLauncher filePollingJobLauncher) {
        return new JobLaunchingGateway(filePollingJobLauncher);
    }
}
```

Spring manages the `JobLauncher` lifecycle when declared as a bean, including lifecycle dependency checks. With `SyncTaskExecutor`, if a job runs for 20 minutes, the inbound poller thread can stay occupied for that duration. This is simple to reason about but usually unsuitable when inputs arrive continuously.

**Crucial distinction:** “Gateway” here refers to `JobLaunchingGateway` in Spring Batch Integration. It is a reply-producing message handler—not an HTTP gateway and not a remote chunking processor.

## 8. IntegrationFlow: File → Transformer → Gateway → Reply

The pattern below uses **Spring Integration Java DSL**. The inbound file adapter emits a `java.io.File` payload. The transformer converts the file into a `JobLaunchRequest`, and the gateway returns `JobExecution`.

```java
package com.example.batch.integration;

import java.io.File;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.integration.launch.JobLaunchRequest;
import org.springframework.batch.integration.launch.JobLaunchingGateway;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.integration.dsl.Pollers;
import org.springframework.integration.file.dsl.Files;
import org.springframework.integration.file.filters.SimplePatternFileListFilter;

@Configuration(proxyBeanMethods = false)
public class InvoiceFileLaunchFlowConfig {
    private static final Logger log =
            LoggerFactory.getLogger(InvoiceFileLaunchFlowConfig.class);

    @Bean
    public IntegrationFlow invoiceFileLaunchFlow(
            @Qualifier("invoiceImportJob") Job invoiceJob,
            @Qualifier("fileJobLaunchingGateway")
                    JobLaunchingGateway gateway) {

        return IntegrationFlow.from(
                        Files.inboundAdapter(new File("/data/batch/ready"))
                                .filter(new SimplePatternFileListFilter("*.csv")),
                        source -> source.poller(
                                Pollers.fixedDelay(5_000)
                                        .maxMessagesPerPoll(1)))
                .transform(File.class, file -> {
                    JobParameters parameters = new JobParametersBuilder()
                            .addString(
                                    "input.file.path",
                                    file.getAbsolutePath(),
                                    true)
                            .toJobParameters();
                    return new JobLaunchRequest(invoiceJob, parameters);
                })
                .handle(gateway)
                .handle(JobExecution.class, (execution, headers) -> {
                    log.info(
                            "batch_launch_reply jobExecutionId={} " +
                            "jobInstanceId={} status={}",
                            execution.getId(),
                            execution.getJobInstance().getInstanceId(),
                            execution.getStatus());
                    return null;
                })
                .get();
    }
}
```

`InvoiceBatchConfig`, `SynchronousJobLaunchConfig`, and `InvoiceFileLaunchFlowConfig` belong to the same example, with Spring Boot/DB infrastructure beans configured externally. The directory path and PostgreSQL table must exist; the example does not bundle real source files.

**Execution flow:**

1. The poller checks the ready directory every 5 seconds. `maxMessagesPerPoll(1)` limits how many file messages are picked up per polling cycle.
2. `SimplePatternFileListFilter("*.csv")` selects filenames matching the pattern; it **does not verify** that an upload has finished and is not a durable idempotency mechanism.
3. The transformer builds `JobParameters` with the path as an identifying parameter and wraps it with `Job` into a `JobLaunchRequest`.
4. `.handle(gateway)` launches the job. With the synchronous config in Section 7, the call returns only after the job completes.
5. The final handler logs `JobExecution` and terminates the message flow with `return null`. To notify another service of the outcome, replace this with an appropriate channel/adapter or listener.
6. If `JobLaunchingGateway` fails to launch the job, the error follows Spring Integration's exception propagation/error-channel rules and **does not proceed to the reply handler as a successful execution**.

### When should you avoid a simple File inbound adapter?

When files arrive via SFTP or object storage, a dedicated ingestion flow is better:

- An SFTP synchronizer/inbound adapter pulls/receives files into a **staging directory**.
- Validate size/checksum and wait for upstream file closure or a `.ready` marker.
- Move stabilized files to the `ready` directory using an atomic/infrastructure-safe publish operation.
- Only then construct `JobLaunchRequest`.
- After job success, archive or mark sources `processed` per workflow. Never move/delete files while the reader is actively reading.

For events from Kafka/JMS/AMQP, the transformer can receive a DTO carrying a **snapshot ID or URI** rather than a `File`. Never send `Job` objects over a broker; on the launching process, resolve the job from an allowlist of permitted beans.

## 9. When you need an immediate reply: Using an asynchronous launcher

In production, jobs may run for hours. When a poller or HTTP caller needs the `JobExecution ID` promptly, use `TaskExecutorJobLauncher` backed by a bounded executor.

**Replace** the Section 7 launcher config with:

```java
import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.batch.core.launch.support.TaskExecutorJobLauncher;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean
public ThreadPoolTaskExecutor batchLaunchExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(2);
    executor.setMaxPoolSize(2);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("batch-launch-");
    return executor;
}

@Bean
public JobLauncher filePollingJobLauncher(
        JobRepository repository,
        ThreadPoolTaskExecutor batchLaunchExecutor) {
    TaskExecutorJobLauncher launcher = new TaskExecutorJobLauncher();
    launcher.setJobRepository(repository);
    launcher.setTaskExecutor(batchLaunchExecutor);
    return launcher;
}
```

These two beans are **an alternative**, not registered alongside identically named synchronous beans in the same `ApplicationContext`.

With an async launcher:

- The gateway may return `JobExecution` before the job processes its first item.
- `execution.getStatus()` in the reply handler can be `STARTING`, `STARTED`, or another status depending on timing; never treat it as a signal that output succeeded.
- `ThreadPoolTaskExecutor` caps launch concurrency, yet its queue capacity of `8` only holds tasks in JVM memory—it is **not a durable queue**. If the process dies, queued in-RAM tasks can be lost; `JobRepository` still needs inspection to catch incomplete executions.
- Increasing concurrent jobs is completely different from increasing the `TaskExecutor` of a chunk step or partition handler inside a job; resource limits must be calculated **cumulatively**.

### Status interpretation table

| Status at gateway reply | How to interpret | What should you do? |
| --- | --- | --- |
| `STARTING` / `STARTED` | Job not yet confirmed finished | Store execution ID and continue tracking |
| `COMPLETED` | Job completed per metadata | Run any additional quality gates before publishing |
| `FAILED` | Job was created but processing failed | Investigate and decide on restart |
| `STOPPED` | Job stopped via Batch mechanism | Inspect restart conditions |
| No reply; gateway threw error | Problem during launch or on message flow | Inspect cause; do not assume an execution ID exists |

## 10. Retrieving final status via JobExplorer or listeners

For an asynchronous launcher, the returned `JobExecution` is an **initial snapshot**; to get the latest status, query `JobExplorer` by `JobExecution ID`.

```java
package com.example.batch.integration;

import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.explore.JobExplorer;

public final class JobExecutionStatusReader {
    private final JobExplorer jobExplorer;

    public JobExecutionStatusReader(JobExplorer jobExplorer) {
        this.jobExplorer = jobExplorer;
    }

    public JobExecution current(long jobExecutionId) {
        JobExecution current =
                jobExplorer.getJobExecution(jobExecutionId);
        if (current == null) {
            throw new IllegalArgumentException(
                    "No such JobExecution: " + jobExecutionId);
        }
        return current;
    }
}
```

From `current`, inspect `getStatus()`, `getExitStatus()`, `getStartTime()`, `getEndTime()`, the `StepExecution` collection, and counters. **Distinguish:** `JobExecution.getId()` is the run execution ID, whereas `JobExecution.getJobId()` returns the ID of the **JobInstance** it belongs to (do not swap them).

Another option is `JobExecutionListener.afterJob`:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobExecutionListener;

public final class JobCompletionLogListener
        implements JobExecutionListener {
    private static final Logger log =
            LoggerFactory.getLogger(JobCompletionLogListener.class);

    @Override
    public void afterJob(JobExecution execution) {
        log.info("batch_job_finished jobExecutionId={} " +
                        "jobInstanceId={} status={} exitCode={}",
                execution.getId(), execution.getJobId(),
                execution.getStatus(),
                execution.getExitStatus().getExitCode());
    }
}
```

Register the listener on `JobBuilder` via `.listener(listenerBean)`. Listeners work well for logging, metrics, or kicking off follow-up workflows, though emitting messages outside the DB transaction from a listener **does not carry built-in delivery guarantees**. When reliable outcome notifications are required, consider an outbox, durable event bus, or `JobRepository` polling/reconciliation.

### Identifying an execution for tracking

```text
jobName        = invoiceImportJob
jobInstanceId  = 807
jobExecutionId = 1234
status(reply)  = STARTING
status(later)  = COMPLETED
```

This is just an illustration. When restarting the same `JobInstance`, a **new `JobExecution ID`** is created; the orchestrator should also store `jobInstanceId` to view the history of all attempts.

## 11. Three error categories that must not be conflated

### Group A — Failures before creating JobExecution

Examples:

- `JobParametersInvalidException`: parameters fail validator checks.
- `JobExecutionAlreadyRunningException`: another execution of the same `JobInstance` is still running.
- `JobInstanceAlreadyCompleteException`: `JobInstance` already completed and cannot run again as a new instance.
- `JobRestartException`: job state or configuration disallows restart.

`JobLaunchingGateway` can wrap these into `MessageHandlingException`. Classify the **root cause** rather than turning on infinite retries for every messaging error.

### Group B — Job created, but business step FAILED

The gateway **may still have returned `JobExecution` normally**. With an async launcher, the failure occurs after the reply was already sent. Inspect `JobRepository`, failure exceptions, `ExitStatus`, and logs by `jobExecutionId`—do not assume success just because the integration handler threw no exception.

### Group C — Failures in the integration flow or messaging infrastructure

Examples:

- Adapter fails to read file; payload has wrong type.
- Transformer fails while building parameters.
- Channel cannot send because a queue is full.
- SFTP/Kafka/JMS connection failure or reply channel failure.

An `errorChannel` can collect message-endpoint errors under Spring Integration's model. For pollers, attach an **error handler/error channel** and enforce bounded retries/requeues; pre-launch message failures differ fundamentally from a job becoming `FAILED` **after launch**.

**Quick triage table:**

| Symptom | Error group | Right action |
| --- | --- | --- |
| Gateway reports instance already `COMPLETED` | A | Mark file processed or issue a new snapshot ID if genuinely new input arrived |
| Gateway reports instance `RUNNING` | A | Do not launch a duplicate job; monitor the active execution |
| Reply was `STARTING`, later DB shows `FAILED` | B | Investigate the failed step and retry/restart the right `JobInstance` |
| Gateway produces no reply; poller logs exception | A/C | Inspect exception chain and check `JobRepository` before replaying |
| Input message is redelivered | C/source | Use stable identifying parameters to prevent duplicate jobs |
| Job finishes cleanly yet nobody knows | B/observability | Use a listener or query `JobExplorer` and store correlation IDs |

## 12. Preventing duplicate launches and designing restarts

**Never append a random timestamp to every request** to “fix” `JobInstanceAlreadyCompleteException`. Doing so turns every redelivered event into a **new `JobInstance`**, causing data to be reprocessed repeatedly while old checkpoints no longer help.

A solid identity design:

```text
event identity       = sourceSystem + sourceFileId + sourceVersion
JobInstance identity = jobName + matching identifying JobParameters
JobExecution identity = each run/restart created by JobRepository
```

When the same event is redelivered:

1. Check the event → `JobInstance` mapping in the orchestrator or via `JobExplorer`.
2. If `STARTING/STARTED`, do not launch another job for the same input.
3. If `COMPLETED`, treat the event as already processed per business policy.
4. If `FAILED/STOPPED`, decide to restart with **the same identifying parameters** after fixing the root cause.
5. If input genuinely has a new version, create a **new `JobInstance`** with the new version.

Test the following scenarios:

| Scenario | Expected behavior |
| --- | --- |
| Same file polled twice very quickly | At most one `JobExecution` runs concurrently for the same `JobInstance` |
| Already-completed file detected again | No duplicate import under a random new `JobInstance` |
| Job `FAILED` mid-file and restarted | Reader resumes from valid metadata; writer produces no duplicate side effects |
| File content changes under the same name | Explicit new snapshot/version and policy; never restart using old checkpoints |
| Two app instances receive the same event | `JobRepository` and proper claim/lease mechanisms prevent double processing |
| Producer sends two messages with different IDs for one file | Stable business identity, not relying solely on message ID |

`JobRepository` enforces execution constraints per `JobInstance`, yet it **does not replace** idempotency management in target DBs, file archives, emails, APIs, and other side effects.

## 13. File readiness and input source state

`Files.inboundAdapter(...).filter("*.csv")` in the example only illustrates picking up files. A `.csv` file is not guaranteed to be finished uploading. The producer might still be appending, rewriting, or renaming it.

A safer ingestion workflow:

```mermaid
flowchart LR
    UP["Upload to staging"] --> VERIFY["Verify size/checksum/schema"]
    VERIFY --> SEAL["Publish immutable file to ready"]
    SEAL --> EVENT["Create stable event/manifest ID"]
    EVENT --> FLOW["IntegrationFlow + JobLaunchingGateway"]
    FLOW --> JOB["Spring Batch Job"]
    JOB --> CHECK{"BatchStatus + quality gate"}
    CHECK -->|PASS| DONE["Mark processed/publish output"]
    CHECK -->|FAIL| QUAR["Keep source for restart/quarantine"]
```

Additional deployment requirements:

- Use **atomic rename** on the same filesystem where supported, or post-upload marker/manifest publishing on object storage.
- Never delete or move a file actively in use by `FlatFileItemReader`, even after an async gateway returns `JobExecution ID`.
- If multiple pods ingest files, a local filesystem on one pod is not automatically visible to other pods. Use shared storage/object storage and worker-accessible URIs.
- Persist snapshot ID, path/URI, size, checksum, received timestamp, and ingest status in durable storage.
- If an event is lost while a file remains, provide a **reconciliation** mechanism listing unprocessed inputs.
- Spring Integration file filters can prevent repeats in certain setups, yet **never treat an in-memory filter as durable deduplication across restarts**.

## 14. Backpressure and scaling based on real resources

Creating `JobExecution` records quickly does not mean the total workload finishes faster. If a source emits 500 files/minute while each job takes 30 minutes, uncontrolled launching can saturate resources.

There are three independent concurrency layers:

| Layer | How concurrency increases | Primary resources |
| --- | --- | --- |
| **Inbound flow** | Pollers, executor channels, consumer counts | Event-intake CPU, buffers/queues, broker |
| **Job launching** | `TaskExecutor` on `TaskExecutorJobLauncher`, max active instances | `JobRepository`, memory, connection pools |
| **Inside the job** | Multi-threaded steps, parallel steps, partitioning, remote workers | Readers, CPU, disk, DB locks, downstream APIs |

For example: two jobs launch concurrently, each with four partitions, and each partition needs a JDBC connection. That can demand nearly eight connections **before counting metadata, cursor readers, and other services**. If the DB pool only has six connections, raising launcher pool size can slow every job down.

A practical throttling strategy:

1. Measure a single-job baseline, recording duration/throughput and DB/pool utilization.
2. Cap concurrent jobs before increasing internal step threads or workers.
3. Use a **durable** queue for source events when waits may be long; an in-JVM executor queue does not replace a broker.
4. Separate `JobRepository` quotas from heavy business workloads if infrastructure permits.
5. Define backlog policies: max pending jobs, oldest pending age, dead-letter/retry, and alert thresholds.
6. Reduce concurrency when DB lock waits or rollbacks climb, even if batch CPU looks idle.
7. Scale further only after idempotency, restarts, and data quality are verified.

```text
Successful throughput = valid items written / elapsed wall-clock time

End-to-end latency = waiting for file readiness
                   + waiting for integration/launch
                   + batch job execution time
                   + validation/publish
```

Never evaluate overall job performance solely from async gateway reply latency: that usually reflects only **launch latency**.

## 15. Observability: Tracing from event to StepExecution

An effective investigation trail links all IDs:

```text
sourceEventId    = file-20261126-001
sourceSnapshotId = snapshot-20261126-01
jobName          = invoiceImportJob
jobInstanceId    = 807
jobExecutionId   = 1234
stepExecutionId  = 9015
messageId        = inbound-message-...
```

In structured logging, record:

| Field | Where it comes from | Purpose |
| --- | --- | --- |
| `sourceEventId`, `sourceSnapshotId` | Event/manifest | Deduplication and tracing back to source file |
| `messageId`, `correlationId` | Spring Integration headers | Tracing before execution creation |
| `jobName`, `jobInstanceId` | `JobParameters`, `JobExecution` metadata | Linking logical lifecycle |
| `jobExecutionId` | `JobExecution.getId()` | Distinguishing runs and restarts |
| `stepExecutionId` | `StepExecution` in worker | Diagnosing failed chunks/partitions |
| `status`, `exitCode` | `JobRepository` | Verifying terminal state |
| `readCount/writeCount/skipCount` | `StepExecution` | Auditing data quality and throughput |

Use metrics to monitor:

- File events received per minute, job launches accepted/rejected, and backlog.
- Active, succeeded, and failed `JobExecution`s; p50/p95 job duration.
- Pending DB connections, active worker threads, executor queue depth.
- Step read/write/skip/rollback counts, chunk duration, and retry rates.
- Age of unprocessed files and reconciliation/replay counts.

Never use `messageId`, `jobExecutionId`, or individual file paths as **Prometheus metric tags**; high cardinality drives up cost. Keep them in logs/traces and use low-cardinality tags such as `jobName`, `stepName`, and `status`.

## 16. Common configuration mistakes

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Gateway reports wrong payload type | Flow passes `File` directly without transforming to `JobLaunchRequest` | Add transformer and verify payload after transformation |
| `JobLaunchingGateway` exists but never runs | No endpoint/flow subscribes or inbound poller is inactive | Check flow wiring, auto-startup, and source |
| Job runs unexpectedly once at startup | Spring Boot auto-launches `Job` beans | Disable/control startup auto-launch so only integration flow triggers it |
| Same file spawns multiple runs | Random identifying parameter or missing dedup | Use stable source snapshot ID, `JobRepository`, and event store |
| `JobInstanceAlreadyCompleteException` repeats | File keeps getting re-polled after job is `COMPLETED` | Manage source/processed state and durable filters |
| Gateway returns `STARTING` even on long jobs | Expected behavior for async launcher | Track via `JobExplorer`/listeners; do not treat reply as completion |
| Job `FAILED` yet flow throws no error | Gateway returned a `JobExecution` with status `FAILED` | Handle terminal status, quality gates, and alerts separately |
| Step fails with `FileNotFoundException` | Input moved/deleted right after async gateway replied | Keep file immutable until job finishes |
| Increasing launcher pool makes jobs slower | DB/CPU/I/O/pool exhausted or lock contention | Measure end-to-end and lower concurrent jobs |
| Duplicate data on retry/restart | Writer lacks unique key/idempotency | Design business keys and test restarts |
| No reply received over bounded channel | Reply channel full, send timeout | Tune consumer/capacity; distinguish send timeout from job timeout |
| Poller stays silent on failures | `errorChannel`/error handler not observed | Log/alert message exceptions; classify pre- vs. post-launch errors |
| Upgrade to Batch 6 fails to compile gateway | Launcher constructor/API changed | Check Javadoc for exact version; do not blindly copy 5.2 config |

## 17. Practice and verification exercises

**Exercise A — Synchronous flow.** Create a 1,000-line `invoiceId,amount` file and run `IntegrationFlow` with `SyncTaskExecutor`. Record poll time, handler reply time, and `BatchStatus`. Explain why the poller stays blocked until the job completes.

**Exercise B — Asynchronous flow.** Switch the launcher to `ThreadPoolTaskExecutor` with pool size 2 and queue capacity 8. Add a small delay in a processor so the job takes longer; observe the early `JobExecution` reply and use `JobExplorer.getJobExecution(id)` to see the final status.

**Exercise C — Duplicate events.** Send the same file event twice with identical identifying parameters. Verify the job does not run two concurrent executions for the same `JobInstance`; after `COMPLETED`, re-launching is rejected per Spring Batch's contract.

**Exercise D — Job FAILED vs. launch failure.** Make the writer throw an exception after several chunks. Confirm the gateway may still have returned a `JobExecution`, yet the job's final status is `FAILED`. Cross-check exceptions, logs, and `StepExecution` counters.

**Exercise E — Restart.** Fail the job after committing several chunks. Re-run with the exact same identifying parameters and verify a new `JobExecution ID` under the same `JobInstance`. Reconcile source/target business keys and non-DB side effects.

**Exercise F — Input readiness.** Simulate an upstream writer still writing a file when the poller spots `*.csv`. Redesign with staging and marker/atomic publish; prove incomplete files are never read.

**Exercise G — Backpressure.** Generate 20 files at once, each requiring noticeable processing time. Cap the launcher pool and measure queue depth, pending DB connections, throughput, and total end-to-end latency; verify durable event handling across app restarts.

**Exercise H — Error channel and notifications.** Trigger one event with invalid parameters (causing a launch error) and one valid launch whose job finishes `FAILED`. Build two distinct alert branches without conflating messaging failures with business job failures.

### Pre-production checklist

- [ ] `JobLaunchRequest` specifies an authorized `Job` and stable identifying parameters.
- [ ] Launcher sync vs. async mode is explicit; replies are interpreted accurately.
- [ ] Final status tracking via `JobExplorer`/listeners and quality gates is in place.
- [ ] Input files are ready, immutable, and backed by snapshots/manifests for restarts.
- [ ] Event/`JobInstance` deduplication works across duplicate deliveries and app restarts.
- [ ] Launch errors, job execution errors, and message transport errors are classified separately.
- [ ] Concurrent jobs are bounded; connection pools, CPU, I/O, and backlogs are monitored.
- [ ] Writers are idempotent; data and side effects are reconciled after failures/restarts.
- [ ] Logs correlate event → `JobExecution` → `StepExecution`.
- [ ] Stop, restart, job failure, input changes, and multi-instance runs have been tested.

## 18. Official documentation

- [Spring Batch 5.2 — Launching Batch Jobs through Messages](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/launching-jobs-through-messages.html)
- [Spring Batch 5.2 — Available Attributes of the Job-Launching Gateway](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/available-attributes-of-the-job-launching-gateway.html)
- [Spring Batch 5.2 — JobLaunchingGateway Javadoc](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/launch/JobLaunchingGateway.html)
- [Spring Batch 5.2 — JobLaunchRequest Javadoc](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/launch/JobLaunchRequest.html)
- [Spring Batch 5.2 — TaskExecutorJobLauncher Javadoc](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/launch/support/TaskExecutorJobLauncher.html)
- [Spring Batch 5.2 — JobExplorer Javadoc](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/explore/JobExplorer.html)
- [Spring Batch 5.2 — JobExecution Javadoc](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/JobExecution.html)
- [Spring Integration — Java DSL](https://docs.spring.io/spring-integration/reference/dsl.html)
- [Spring Integration — File Support](https://docs.spring.io/spring-integration/reference/file.html)
- [Spring Batch 5.2 — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html)

> **Version note:** Java code targets **Spring Batch 5.2.x**. In Spring Batch 6, `JobLaunchingGateway`'s constructor accepts `JobOperator` instead of `JobLauncher` as in 5.2; related APIs and wiring may also differ. Always consult the reference/Javadoc for your exact operating version. Configuration snippets assume an existing database, datasource, and file source, and do not replace a complete application or project test suite.

**Takeaway:** `JobLaunchingGateway` is the bridge between a **Spring Integration message flow** and **Spring Batch `JobLauncher`**. A transformer constructs `JobLaunchRequest`, and the gateway returns `JobExecution`, yet **a launch reply never guarantees the job is `COMPLETED`**—especially with an asynchronous launcher. Reliable operation requires stable identifying parameters, duplicate handling, immutable input sources, backpressure, terminal status observation, and verified restart/idempotency behavior.
