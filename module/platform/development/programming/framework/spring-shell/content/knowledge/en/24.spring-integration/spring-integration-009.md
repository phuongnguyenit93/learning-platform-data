# Distinguishing Synchronous Execution from Offloading to Background Tasks

A Spring Shell command can process data right while the user waits, or offload work to an executor so the shell can keep accepting other commands. This choice affects responsiveness, error tracking, state management, shutdown handling, and how the command behaves in CI.

Spring Shell executes a command body synchronously on the current calling thread. Only when the command method returns does the shell process the result and continue its loop. To run long-running work in the background, the application must explicitly use an asynchronous executor such as `ThreadPoolTaskExecutor` or `@Async` with a suitable executor. The `TaskExecutor` abstraction itself does not guarantee running on another thread: `SyncTaskExecutor` executes immediately on the calling thread. Spring Shell does not automatically move a command to the background simply because the work takes a long time.

This article focuses on Spring Shell 3.x and Spring Framework. Examples use `@ShellComponent`/`@ShellMethod` from Spring Shell 3.4.x, `TaskExecutor`, and `ThreadPoolTaskExecutor` to manage background work.

## Synchronous execution in commands

In synchronous execution, the command calls the service and waits for the service to finish before returning a result:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class ReportCommands {

    private final ReportService reportService;

    public ReportCommands(ReportService reportService) {
        this.reportService = reportService;
    }

    @ShellMethod(key = "report generate", value = "Generate report")
    public String generate() {
        ReportResult result = reportService.generate();
        return "Generated report: " + result.fileName();
    }
}
```

When a user types `report generate`, the shell calls `reportService.generate()` and waits for that method to return. During that time, the command has not finished, so the REPL does not display the prompt for the next command. If the service throws an exception, the exception follows Spring Shell's error-handling pipeline.

Synchronous execution is appropriate when:

- The work is short with predictable completion time.
- The user needs the result immediately to decide the next step.
- The command runs once in a script or CI and needs the exit code to reflect the final outcome.
- Waiting for the result is a natural part of the operation.

There is no need to spawn a separate thread for every command. Adding asynchrony to a short operation increases error-handling and state-management complexity without meaningful benefit.

## Offloading work to background tasks

For long-running tasks, a command can submit a `Runnable` to a `TaskExecutor` and immediately return an identifier. The executor decides which thread runs the work, how it is queued, and what concurrency limits apply.

```mermaid
flowchart TD
    A[User invokes command] --> B[Command validates parameters]
    B --> C[Create Job ID and QUEUED record]
    C --> D[TaskExecutor receives Runnable]
    D --> E[Command returns Job ID]
    E --> F[REPL accepts next command]
    D --> G[Worker runs business logic]
    G --> H{Outcome}
    H -->|Success| I[Mark SUCCEEDED]
    H -->|Failure| J[Mark FAILED]
    F --> K[Command job status]
    K --> L[Read status and result]
    I --> L
    J --> L
```

This flow separates two concerns:

1. The command accepts the request, validates input data, and confirms that the task has been queued.
2. The worker executes the business logic, updates status, and stores the result or error so another command can inspect it.

An early return from the command does not mean the work succeeded. It only confirms that the application accepted or queued the request. Final outcomes must be checked via task status.

## Configuring `ThreadPoolTaskExecutor`

Spring provides `TaskExecutor` as an abstraction for submitting a `Runnable` to an execution engine. `ThreadPoolTaskExecutor` is a common implementation when an application needs to bound worker count and queue size.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class BackgroundTaskConfiguration {

    @Bean("shellJobExecutor")
    ThreadPoolTaskExecutor shellJobExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(25);
        executor.setThreadNamePrefix("shell-job-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        return executor;
    }
}
```

Meaning of the parameters:

| Parameter | Meaning |
| --- | --- |
| `corePoolSize` | Number of core workers kept in the pool |
| `maxPoolSize` | Maximum workers allowed when the queue is full |
| `queueCapacity` | Maximum number of tasks that can wait in the queue |
| `threadNamePrefix` | Thread name prefix for readable logs and diagnostics |
| `waitForTasksToCompleteOnShutdown` | Instructs executor to wait for accepted tasks during shutdown |
| `awaitTerminationSeconds` | Maximum wait time for the executor to finish during shutdown |

A bounded queue keeps the application from accumulating unbounded tasks when submission outpaces processing. When all workers are busy and the queue is full, the executor can reject tasks with `TaskRejectedException`. The command must catch this case and report clearly instead of claiming the task was accepted.

The rejection policy also affects when the command returns. For instance, `CallerRunsPolicy` makes the submitting thread execute the task itself when the pool is saturated; the command can therefore block and run business logic on the calling thread. If your application requires fast command returns, choose an appropriate rejection policy and test behavior when the pool is full.

Spring Boot may auto-configure an `AsyncTaskExecutor` for some integrations. When the application needs a dedicated pool for CLI jobs, declaring a named bean and injecting it via `@Qualifier` avoids accidentally sharing an executor with unrelated work.

## Tracking a job's status

When a command returns immediately, users need a way to check whether work is queued, running, or finished. A small state model can store:

- A unique Job ID.
- Status: `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, or `REJECTED`.
- Timestamps for submission, start, and completion.
- Sanitized result details or error message.

Example placing the enum and record in two separate files for sharing across services and commands:

```java
public enum JobStatus {
    QUEUED,
    RUNNING,
    SUCCEEDED,
    FAILED,
    REJECTED
}
```

```java
import java.time.Instant;
import java.util.UUID;

public record JobSnapshot(
        UUID id,
        JobStatus status,
        Instant submittedAt,
        Instant startedAt,
        Instant finishedAt,
        String detail) {
}
```

`JobSnapshot` is a read-only view for display. Internal state is managed by a synchronized object so workers and commands access it safely:

```java
import java.time.Instant;
import java.util.UUID;

final class BackgroundJob {

    private final UUID id;
    private final Instant submittedAt = Instant.now();

    private JobStatus status = JobStatus.QUEUED;
    private Instant startedAt;
    private Instant finishedAt;
    private String detail = "Waiting for worker.";

    BackgroundJob(UUID id) {
        this.id = id;
    }

    synchronized void markRunning() {
        if (status != JobStatus.QUEUED) {
            return;
        }
        status = JobStatus.RUNNING;
        startedAt = Instant.now();
        detail = "Task is running.";
    }

    synchronized void markSucceeded(String message) {
        status = JobStatus.SUCCEEDED;
        finishedAt = Instant.now();
        detail = message;
    }

    synchronized void markFailed(String message) {
        status = JobStatus.FAILED;
        finishedAt = Instant.now();
        detail = message;
    }

    synchronized void markRejected() {
        status = JobStatus.REJECTED;
        finishedAt = Instant.now();
        detail = "Queue is full; task was not accepted.";
    }

    UUID id() {
        return id;
    }

    synchronized JobSnapshot snapshot() {
        return new JobSnapshot(
                id, status, submittedAt, startedAt, finishedAt, detail);
    }
}
```

Methods that update state and create snapshots synchronize on the same object. Commands read a consistent snapshot, while workers update status without touching the terminal directly.

## Creating a service to accept and execute jobs

The service below stores jobs in a `ConcurrentHashMap`, registers the record before submitting the task to the executor, and updates status inside the worker:

```java
import java.nio.file.Path;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.core.task.TaskExecutor;
import org.springframework.core.task.TaskRejectedException;
import org.springframework.stereotype.Service;

@Service
public class ImportJobService {

    private static final Logger log =
            LoggerFactory.getLogger(ImportJobService.class);

    private final TaskExecutor taskExecutor;
    private final ImportService importService;
    private final ConcurrentMap<UUID, BackgroundJob> jobs =
            new ConcurrentHashMap<>();

    public ImportJobService(
            @Qualifier("shellJobExecutor") TaskExecutor taskExecutor,
            ImportService importService) {
        this.taskExecutor = taskExecutor;
        this.importService = importService;
    }

    public UUID submit(Path file) {
        UUID id = UUID.randomUUID();
        BackgroundJob job = new BackgroundJob(id);
        jobs.put(id, job);

        try {
            taskExecutor.execute(() -> execute(job, file));
            return id;
        }
        catch (TaskRejectedException exception) {
            job.markRejected();
            log.warn("Import job {} was rejected by the executor", id, exception);
        }
        return id;
    }

    private void execute(BackgroundJob job, Path file) {
        job.markRunning();
        try {
            int imported = importService.importFile(file);
            job.markSucceeded("Imported " + imported + " records.");
        }
        catch (Exception exception) {
            log.error("Import job {} failed", job.id(), exception);
            job.markFailed(
                    "Task failed. Check logs for details.");
        }
    }

    public Optional<JobSnapshot> find(UUID id) {
        BackgroundJob job = jobs.get(id);
        return job == null ? Optional.empty() : Optional.of(job.snapshot());
    }
}
```

Key points in the service:

1. Generate the ID and store the `QUEUED` record before calling `execute(...)`. A worker can start immediately after the executor accepts the task, so the record must already exist by then.
2. `TaskExecutor.execute(...)` only accepts the task; it does not return business results to the command.
3. The worker calls the business service, then transitions the job to `SUCCEEDED` or `FAILED`.
4. Full errors are logged on the host; status messages do not expose stack traces or sensitive data.
5. If the executor rejects the task, status transitions to `REJECTED` and the command reports an acceptance failure.

Using `ConcurrentHashMap` only stores state in process memory. When the application restarts, job records are lost. For jobs requiring long-term tracking or survival across process restarts, persist state in a database or use a durable queue.

## Job submission command and status query command

The Spring Shell command does not need to wait for the worker to finish. It simply accepts the request and returns the ID:

```java
import java.nio.file.Path;
import java.util.UUID;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class ImportCommands {

    private final ImportJobService jobService;

    public ImportCommands(ImportJobService jobService) {
        this.jobService = jobService;
    }

    @ShellMethod(key = "import start", value = "Queue a data import")
    public String start(
            @ShellOption(value = "--file") String file) {

        UUID id = jobService.submit(Path.of(file));
        JobSnapshot job = jobService.find(id).orElseThrow();
        if (job.status() == JobStatus.REJECTED) {
            return "Unable to queue task. " + job.detail()
                    + " Job ID: " + id;
        }
        return "Task accepted. Job ID: " + id;
    }

    @ShellMethod(key = "job status", value = "View task status")
    public String status(
            @ShellOption(value = "--id") String idText) {

        UUID id;
        try {
            id = UUID.fromString(idText);
        }
        catch (IllegalArgumentException exception) {
            return "Invalid UUID format for Job ID.";
        }

        return jobService.find(id)
                .map(job -> "Job: " + job.id()
                        + "\nStatus: " + job.status()
                        + "\nSubmitted: " + job.submittedAt()
                        + "\nStarted: " + job.startedAt()
                        + "\nFinished: " + job.finishedAt()
                        + "\nDetail: " + job.detail())
                .orElse("Job not found: " + id);
    }
}
```

Example usage:

```text
shell:> import start --file ./data/customers.csv
Task accepted. Job ID: 6c20a1b4-3e6c-4aab-bd8e-2f9b1a44a4f0

shell:> job status --id 6c20a1b4-3e6c-4aab-bd8e-2f9b1a44a4f0
Job: 6c20a1b4-3e6c-4aab-bd8e-2f9b1a44a4f0
Status: RUNNING
Detail: Task is running.

shell:> job status --id 6c20a1b4-3e6c-4aab-bd8e-2f9b1a44a4f0
Status: SUCCEEDED
Detail: Imported 1200 records.
```

The IDs and outputs above are illustrative. In real applications, commands might add `job list`, `job result`, or `job forget` depending on state retention policy. The registry in this example has no eviction mechanism, so production applications must enforce a retention window and remove completed jobs so the map does not grow unboundedly.

## Using `@Async` instead of calling `TaskExecutor` directly

Spring Framework also supports annotating a bean method with `@Async`. When invoked through a Spring proxy, the method body is dispatched to a `TaskExecutor` and the caller returns immediately. Async support must be enabled with `@EnableAsync`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration
@EnableAsync
public class AsyncConfiguration {
}
```

Example service returning a `CompletableFuture`:

```java
import java.util.concurrent.CompletableFuture;

import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class ReportAsyncService {

    private final ReportService reportService;

    public ReportAsyncService(ReportService reportService) {
        this.reportService = reportService;
    }

    @Async("shellJobExecutor")
    public CompletableFuture<ReportResult> generateAsync() {
        ReportResult result = reportService.generate();
        return CompletableFuture.completedFuture(result);
    }
}
```

Calling `generateAsync()` returns a `CompletableFuture`. The caller can proceed with other work before calling `get()` or attaching callbacks to consume the result. Exceptions inside the method are captured in the future and observed when the caller retrieves the result or registers an error handler.

Key points when using `@Async`:

- `@EnableAsync` enables annotation processing.
- `@Async("shellJobExecutor")` selects the executor by bean name.
- For methods returning values, use `Future` or `CompletableFuture`.
- `void` methods do not propagate exceptions to the caller; configure `AsyncUncaughtExceptionHandler` if you need custom handling.
- By default Spring uses proxies; an internal call from one method to another `@Async` method on the same instance bypasses the proxy and executes synchronously.
- Placing async methods in a dedicated service bean invoked from the command bean avoids self-invocation issues.

`@Async` fits well when offloading a service call to a worker without manually managing queues and registries. If users need to query status across multiple commands, the application still needs storage for Job ID, status, and results. `@Async` does not create a job-tracking UI automatically.

## Choosing `TaskExecutor` or `@Async`?

| Criterion | Direct `TaskExecutor` | `@Async` |
| --- | --- | --- |
| Invocation style | `execute(...)`; use `AsyncTaskExecutor.submit(...)` if a `Future` is needed | Call annotated bean method |
| Configuration | Inject specific executor | Requires `@EnableAsync` and matching executor |
| Job status | Managed by application | Still must be managed by application if tracking is needed |
| Return value | `execute` returns no future; `AsyncTaskExecutor.submit` can return `Future` | Method returns `Future`/`CompletableFuture` |
| Control point | Explicit at task submission site | Declarative on service method |
| Error handling | Catch inside `Runnable` or inspect `Future` | Captured in future, or `AsyncUncaughtExceptionHandler` for `void` |
| Queue control | Choose executor and configure pool directly | Uses configured executor |

If the command needs to create a Job ID, record status, and handle queue rejections cleanly, calling `TaskExecutor` directly makes control flow explicit. If you simply need to invoke a service asynchronously and receive a future, `@Async` can be more concise.

## Do not write output directly from workers to the terminal

In a REPL, the command and worker can run on two different threads. If the worker writes directly to `System.out` or the terminal writer while the user is typing another command, output can interleave with the prompt or corrupt the input line.

Let the worker update status in the job registry, and let a `job status` command read and display the information. If automatic REPL notifications are required, use your Spring Shell version's appropriate message/event mechanism and ensure updates are safely coordinated with the terminal. Do not pass the command's `PrintWriter` to the worker as a default notification channel.

## Data, transactions, and context across threads

A background task runs on a different thread from the command thread. Therefore, do not assume contexts bound to the original calling thread automatically transfer to the worker.

- Pass IDs, immutable values, or required DTOs to the worker instead of passing JPA entities managed by the command's persistence context.
- Open transactions inside the service invoked by the worker when business logic requires transactions. Transactions on the command thread do not propagate to background threads.
- Never use lazy-loaded entities after the original session or transaction has closed.
- If `SecurityContext`, MDC, or tracing info is required, configure an explicit context-propagation mechanism such as `TaskDecorator`; do not assume ThreadLocals are shared across threads.
- Validate permissions and data in the executing service right before mutating operations. Validating arguments when the command queues a job does not replace checking permissions when the worker actually runs.

These rules matter especially when a task executes later after the user may have changed configuration or access permissions.

## Errors, cancellation, and resource limits

### Do not let exceptions disappear

Workers must catch and log exceptions, mark the job `FAILED`, and provide a safe message for status commands. Never merely log an exception and leave the job stuck in `RUNNING`.

With `@Async` returning a `Future`, exceptions are observed when reading the future. With `@Async void`, Spring cannot return exceptions to the caller; by default exceptions are logged and an `AsyncUncaughtExceptionHandler` can be configured. With `TaskExecutor.execute`, wrap the `Runnable` body in `try/catch` and update status explicitly.

### Limiting task count

Pools and queues must have limits suited to available resources. Under overload:

- Reject new tasks and tell the user to retry later.
- Limit concurrent running jobs by business type.
- Never use unbounded queues if tasks can be submitted continuously.
- Consider timeouts and bounded retry policies.
- Record `REJECTED` status or report submission failure.

Do not automatically retry every exception. Bad input cannot be fixed by retrying; transient downstream errors may merit retries with backoff and capped attempts.

### Cancelling tasks

Cancelling a job is more than flipping status to `CANCELLED`. The worker must have a way to receive the cancel signal and stop at a safe point. Using `Future.cancel(true)` may interrupt the thread; business code must check interrupts or cancellation tokens and clean up resources in `finally`. Tasks blocked on I/O or external calls may not stop immediately upon interruption.

Example checking interruption inside a loop:

```java
import java.util.concurrent.CancellationException;

for (ImportRecord record : records) {
    if (Thread.currentThread().isInterrupted()) {
        throw new CancellationException("Import was cancelled");
    }
    importOne(record);
}
```

Do not expose a cancel command unless the service actually supports stopping execution and updating status consistently.

## Shutdown and differences between REPL and single-run commands

Background tasks in an interactive shell can usually keep running after the command returns because the application keeps the REPL open. Users can invoke `job status` within the same process.

In a non-interactive run, the runner executes the command and completes the startup flow. If the command merely submits a job to an executor and returns an ID, the process may enter shutdown before work completes, depending on application context and executor lifecycles. Non-daemon threads can keep the JVM alive in some setups, but you should not rely on that detail to guarantee job completion.

Spring Shell 3.4.x provides the `spring.shell.context.close` property to close the context after the shell finishes executing. When enabled, the application must carefully account for active workers. `ThreadPoolTaskExecutor` can be configured to await tasks on shutdown, yet wait times remain finite and work may remain unfinished when the process exits.

For single-run commands in CI, choose one of the following:

- Execute synchronously so the exit code reflects the final result.
- Submit the task and wait on `Future.get()` or an equivalent barrier before finishing the command.
- Offload work to an independent worker/queue outliving the CLI process, and return only an acceptance receipt.

If work must continue after closing the terminal or restarting the application, an in-memory job registry and local executor are insufficient. Use a database/durable queue and an independent worker.

## Testing synchronous and asynchronous execution

Tests should verify when the command returns, job statuses, and worker errors:

| Scenario | What to verify |
| --- | --- |
| Synchronous command succeeds | Command returns only after service finishes |
| Synchronous command fails | Exception follows shell error-handling rules |
| Submit background job | Command returns Job ID without waiting for business work |
| Worker picks up job | Status transitions from `QUEUED` to `RUNNING` |
| Worker succeeds | Status becomes `SUCCEEDED` with result |
| Worker fails | Status becomes `FAILED`, logs have exception, detail leaks no secrets |
| Queue full | Job is rejected and command does not claim acceptance |
| Read status | Valid Job ID returns latest snapshot |
| Non-existent job | Command returns clear message |
| Multiple concurrent commands | Job registry and status updates are thread-safe |
| Shutdown | Workers are handled according to configured wait or cancel policy |
| Non-interactive | Process does not exit before required work finishes |

For asynchronous tests, avoid `Thread.sleep(...)` to guess when a worker finishes. Use `CountDownLatch`, `CompletableFuture`, Awaitility, or another test synchronization primitive to wait for concrete conditions. Tests should check both the final state and that the command returned at the expected time.

## Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming commands run in background automatically | Command blocks REPL until method returns | Offload work to `TaskExecutor` or call `@Async` service |
| Annotating `@Async` on same-class method and self-invoking | Self-invocation bypasses proxy, running synchronously | Call through another Spring bean or use executor directly |
| Using `@Async void` without error handling | Caller never sees exceptions | Return `Future` or configure `AsyncUncaughtExceptionHandler` |
| Returning Job ID before saving status record | Worker may start before status command finds job | Persist job record before submitting task |
| Ignoring queue rejections | Users think the job was accepted | Catch `TaskRejectedException` and report clearly |
| Using an unbounded queue | Queued tasks can exhaust memory | Set queue capacity and rejection policy |
| Worker writes directly to terminal | Output interleaves with prompt or user input | Worker updates job state; command displays status |
| Passing JPA entities from command thread | Persistence context invalid or lazy loading fails | Pass IDs/DTOs and open transactions in worker service |
| Assuming ThreadLocal propagates automatically | Loses security, tracing, or MDC context | Configure `TaskDecorator` or context propagation |
| In-memory job registry when restart recovery is needed | Loses state and results | Persist durably or use independent queue/worker |
| Fire-and-forget in non-interactive CLI | Process may shut down before job completes | Await result or hand off to a long-lived service |
| Cancelling job merely by changing status flag | Worker keeps executing work | Use interrupts/cancellation tokens and safe stopping points |

## Process for choosing an execution model

1. Measure execution duration and determine whether users must wait for the final outcome.
2. If tasks are short or single-run commands require the final exit code, keep execution synchronous.
3. If users must keep interacting in the REPL, submit work to a `TaskExecutor` or `@Async` service.
4. When a command returns early, generate a Job ID and persist status before submitting.
5. Bound pools/queues, handle rejections, and manage errors in workers.
6. Provide commands to check status and results; never let workers write to the terminal directly.
7. Define policies for shutdown, cancellation, state retention, and recovery.
8. Test interactive REPL, non-interactive runners, and queue saturation scenarios.

Synchronous execution gives commands straightforward results in a single call. Background tasks keep the REPL responsive while workers process long operations. When moving to asynchronous execution, the application must add Job IDs, status tracking, error handling, resource bounds, and lifecycle policies; otherwise, early command returns merely hide unfinished work.

## References

- [Command Execution – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/appendices/techintro/execution.html)
- [Execution and Shell Runners – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4/execution.html)
- [Context Close – Spring Shell 3.4.3-SNAPSHOT](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/customization/contextclose.html)
- [Task Execution and Scheduling – Spring Framework](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Task Execution and Scheduling – Spring Boot 3.4](https://docs.spring.io/spring-boot/3.4/reference/features/task-execution-and-scheduling.html)
- [@EnableAsync API – Spring Framework](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/annotation/EnableAsync.html)
- [@Async API – Spring Framework](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/annotation/Async.html)
- [ThreadPoolTaskExecutor API – Spring Framework](https://docs.spring.io/spring-framework/docs/6.1.14/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html)
