# Managing State When Multiple Tasks Share Beans

## 1. Why does shared state easily cause bugs?

In a Spring Shell application, commands and services are usually registered as Spring beans. By default, a bean has `singleton` scope: Spring creates one instance per bean definition in an `ApplicationContext` and reuses that instance wherever the bean is injected.

This works well for services that hold no per-invocation state. For example, `ProjectService` can share repositories, configuration, and HTTP clients to handle many requests. Risk appears when a singleton bean stores data that changes per command or per task:

- Task A writes the current filename into a field; task B overwrites that field before A reads it back.
- Two tasks increment a counter concurrently and lose updates.
- A mutable list is modified concurrently while another command iterates over it.
- A background task keeps running after the launching command returns, mutating state outside the timeframe the user expects.

Spring manages bean lifecycle and injection; that alone does not make an object thread-safe. If a bean is shared by multiple commands or tasks, the bean's own design must specify what data is immutable, what belongs exclusively to each task, and what requires synchronization.

## 2. Singleton beans in Spring Shell applications

In the annotation model, command classes are registered as Spring components. Example:

~~~java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class ProjectCommands {

    @ShellMethod(key = "project status")
    public String status() {
        return "Project service is ready";
    }
}
~~~

`@ShellComponent` is a Spring-managed component. Unless another scope is specified, this bean uses the default `singleton` scope. Services injected into commands are also typically singletons.

Do not conclude that all commands in a shell session always run sequentially. A REPL session may process commands one after another. However, background tasks can overlap if the application uses `TaskExecutor`, `@Async`, schedulers, listeners, or separate processing threads. When multiple tasks are running, they can invoke the same singleton service concurrently.

Therefore, design shared beans to be safe even when calls occur concurrently. Never store temporary per-execution data in fields of singleton commands or services.

## 3. Distinguishing configuration data, business data, and task state

Before choosing a scope or synchronization mechanism, classify your data:

| Data kind | Example | Appropriate management |
|---|---|---|
| Shared configuration | API URL, retry limit, default environment name | Immutable singleton bean or read-only snapshot. |
| Business logic | Price calculation, permission check, repository query | Stateless singleton service. |
| Single-invocation input | File path, project ID, export options | Method parameters or dedicated request object. |
| State of one background task | Task ID, progress, status, error | Dedicated task context and task-ID registry. |
| Shared state updated concurrently | Counters, caches, registries | Atomic types, concurrent collections, or invariant-scoped locks. |
| State that must survive process exit | Import history, pending jobs, processing results | Database or durable storage. |

A helpful rule is keeping singleton services free of per-invocation mutable state; pass per-call data via parameters. If you need to track multiple tasks, store each task's state by ID instead of holding a single `currentTask` variable.

## 4. Bug example: storing per-invocation data in a singleton field

The following code has a race condition if two tasks share the bean:

~~~java
@Service
public class ExportService {

    private String currentFile;

    public void export(String fileName) {
        currentFile = fileName;
        prepareFile(currentFile);
        writeFile(currentFile);
    }
}
~~~

Suppose task A calls `export("a.csv")`, then task B calls `export("b.csv")` before A executes `writeFile(...)`. The `currentFile` field may now be `b.csv`, causing A to write to the wrong file.

Fix this by turning temporary data into local variables:

~~~java
@Service
public class ExportService {

    public void export(String fileName) {
        Path output = prepareFile(fileName);
        writeFile(output);
    }
}
~~~

Each invocation gets its own stack frame and local variables. The bean is still shared without sharing temporary data across calls. If `prepareFile(...)` or `writeFile(...)` uses another mutable collaborator, verify that collaborator's thread safety as well.

## 5. Passing a dedicated request object per task

When a command receives many parameters, group them into an immutable request object. Records fit well because record components are final:

~~~java
import java.nio.file.Path;
import java.util.Locale;

public record ExportRequest(
        Path source,
        Path destination,
        String format,
        Locale locale) {
}
~~~

The service receives the request as a parameter:

~~~java
@Service
public class ExportService {

    public ExportReceipt export(ExportRequest request) {
        // Use only this request's data for the current invocation.
        Path source = request.source();
        Path destination = request.destination();
        // Read source, transform, and write destination.
        return new ExportReceipt(destination, "COMPLETED");
    }
}
~~~

`ExportReceipt` is an application result type. The request is never stored in a mutable field of the service. If two commands call `export(...)` concurrently with two different requests, each call operates strictly on the data passed to it.

Not every object becomes safe simply by being passed as a parameter. If a request contains a mutable `List`, the caller could still mutate the list while the service reads it. Use immutable collections or defensive copies at the request boundary when needed.

## 6. Choosing the right scope for stateful beans

Spring Framework supports several core scopes:

| Scope | Meaning | Suitable for typical CLI? |
|---|---|---|
| `singleton` | One instance per bean definition per container | Yes, for stateless services and synchronized shared registries. |
| `prototype` | Creates a new instance each time the container is asked for the bean | Can be used to create a stateful object for one task. |
| `request` | One instance per HTTP request | Not available in a standard CLI Spring ApplicationContext. |
| `session` | One instance per HTTP session | Not available in CLIs running without a web context. |
| `application`, `websocket` | Bound to corresponding web lifecycles | Not a per-command or per-CLI-task scope. |

The `request` and `session` scopes are designed for web-aware `ApplicationContext`s. Do not annotate a command with `@RequestScope` or `@SessionScope` expecting Spring Shell to create a scope per entered command.

### Prototype does not automatically create a new instance on every method call

A common mistake is injecting a prototype bean directly into a singleton:

The two classes in this example are placed in separate Java files.

~~~java
@Component
@Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
public class ImportContext {
    private String source;
}

@Service
public class ImportCoordinator {

    private final ImportContext context;

    public ImportCoordinator(ImportContext context) {
        this.context = context;
    }
}
~~~

In this example, Spring creates one `ImportContext` when instantiating `ImportCoordinator` and injects that single instance into the singleton. The singleton retains that same instance for its entire lifetime. The prototype dependency is not automatically re-resolved on each coordinator method call.

If you need a fresh prototype instance at runtime, use `ObjectProvider`:

The example below also consists of two classes in separate files: `ImportContext.java` and `ImportCoordinator.java`.

~~~java
import java.util.UUID;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.config.ConfigurableBeanFactory;
import org.springframework.context.annotation.Scope;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;

@Component
@Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
public class ImportContext {
    private final UUID taskId = UUID.randomUUID();

    public UUID taskId() {
        return taskId;
    }
}

@Service
public class ImportCoordinator {

    private final ObjectProvider<ImportContext> contextProvider;

    public ImportCoordinator(ObjectProvider<ImportContext> contextProvider) {
        this.contextProvider = contextProvider;
    }

    public ImportContext createContextForTask() {
        return contextProvider.getObject();
    }
}
~~~

Each call to `getObject()` asks Spring to create a new prototype instance. The coordinator obtains that context and passes it to the corresponding worker; it does not store it in a single field shared across all tasks. The example only illustrates obtaining the instance; the application must add methods to launch tasks and manage the context as needed.

Spring does not manage the full lifecycle of a prototype bean once handed to a client: destruction callbacks are not invoked automatically as with singletons. If a prototype holds file handles, streams, or closeable resources, the owning code must clean them up explicitly. For pure data like requests or task snapshots, creating a plain Java object via constructor is often simpler than declaring a prototype bean.

## 7. Managing multi-task state by task ID

If a CLI runs multiple background tasks, each task needs its own identifier. A singleton registry can manage state by ID using `ConcurrentHashMap`. Stored values should be immutable records so readers never observe an object mid-mutation.

~~~java
// Place this enum in TaskStatus.java.
public enum TaskStatus {
    QUEUED, RUNNING, SUCCEEDED, FAILED, CANCELLED
}
~~~

~~~java
import java.time.Instant;
import java.util.UUID;

// Place this record in TaskSnapshot.java.
public record TaskSnapshot(
        UUID id,
        TaskStatus status,
        int completed,
        int total,
        String message,
        Instant updatedAt) {

    public TaskSnapshot withStatus(TaskStatus next, String nextMessage) {
        return new TaskSnapshot(
                id, next, completed, total, nextMessage, Instant.now());
    }

    public TaskSnapshot withProgress(int nextCompleted, String nextMessage) {
        return new TaskSnapshot(
                id, status, nextCompleted, total, nextMessage, Instant.now());
    }
}
~~~

Registry:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import org.springframework.stereotype.Service;

@Service
public class TaskRegistry {

    private final ConcurrentMap<UUID, TaskSnapshot> tasks =
            new ConcurrentHashMap<>();

    public TaskSnapshot create(UUID id, int total) {
        TaskSnapshot initial = new TaskSnapshot(
                id, TaskStatus.QUEUED, 0, total, "Waiting", Instant.now());

        TaskSnapshot previous = tasks.putIfAbsent(id, initial);
        if (previous != null) {
            throw new IllegalStateException("Task ID already exists: " + id);
        }
        return initial;
    }

    public TaskSnapshot markRunning(UUID id) {
        return tasks.compute(id, (key, current) -> {
            if (current == null || current.status() != TaskStatus.QUEUED) {
                throw new IllegalStateException("Cannot transition task to RUNNING: " + id);
            }
            return current.withStatus(TaskStatus.RUNNING, "Processing");
        });
    }

    public TaskSnapshot updateProgress(UUID id, int completed, String message) {
        return tasks.compute(id, (key, current) -> {
            if (current == null || current.status() != TaskStatus.RUNNING) {
                throw new IllegalStateException("Task is not in RUNNING state: " + id);
            }
            int bounded = Math.max(0, Math.min(completed, current.total()));
            int monotonic = Math.max(current.completed(), bounded);
            return current.withProgress(monotonic, message);
        });
    }

    public TaskSnapshot finish(UUID id) {
        return tasks.compute(id, (key, current) -> {
            if (current == null || current.status() != TaskStatus.RUNNING) {
                throw new IllegalStateException("Cannot finish task: " + id);
            }
            return current.withProgress(current.total(), "Complete")
                    .withStatus(TaskStatus.SUCCEEDED, "Complete");
        });
    }

    public TaskSnapshot fail(UUID id, String safeMessage) {
        return tasks.compute(id, (key, current) -> {
            if (current == null) {
                throw new IllegalArgumentException("Task not found: " + id);
            }
            return current.withStatus(TaskStatus.FAILED, safeMessage);
        });
    }

    public Optional<TaskSnapshot> find(UUID id) {
        return Optional.ofNullable(tasks.get(id));
    }

    public List<TaskSnapshot> findAll() {
        return List.copyOf(tasks.values());
    }
}
~~~

`ConcurrentHashMap.compute(...)` performs atomic updates per key. Because `TaskSnapshot` is immutable, commands read either the complete old snapshot or the complete new snapshot rather than a partially modified object. This protects operations on each individual task ID; it does not create an atomic transaction across multiple task IDs.

Functions passed to `compute(...)` should be short and only compute the new snapshot. Never call databases, network APIs, or wait on other tasks inside this function because doing so holds the map's synchronization locks longer than necessary.

The example above is an in-memory registry for a single process. Data is lost when the CLI exits and is not shared across application instances. If you need history, post-restart resumption, or multiple workers across processes, store task state in a database or shared store.

## 8. Running background tasks with TaskExecutor

Spring provides `TaskExecutor` to submit work to a container-managed executor. Configure a bounded thread pool:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class TaskExecutionConfiguration {

    @Bean(name = "cliTaskExecutor")
    public ThreadPoolTaskExecutor cliTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(50);
        executor.setThreadNamePrefix("cli-task-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(20);
        return executor;
    }
}
~~~

A bounded queue prevents the application from accepting unlimited work while workers are busy. Decide how to handle a full queue: reject the task, ask the user to retry, or record a failure status. Never drop tasks silently.

The coordinator creates the ID and initial status before submitting the task:

~~~java
import java.nio.file.Path;
import java.util.UUID;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.core.task.TaskRejectedException;
import org.springframework.core.task.TaskExecutor;
import org.springframework.stereotype.Service;

@Service
public class ImportTaskLauncher {

    private final TaskExecutor executor;
    private final TaskRegistry registry;
    private final ImportWorker worker;

    public ImportTaskLauncher(
            @Qualifier("cliTaskExecutor") TaskExecutor executor,
            TaskRegistry registry,
            ImportWorker worker) {
        this.executor = executor;
        this.registry = registry;
        this.worker = worker;
    }

    public UUID start(Path source, int totalRows) {
        UUID id = UUID.randomUUID();
        registry.create(id, totalRows);

        try {
            executor.execute(() -> run(id, source));
        }
        catch (TaskRejectedException ex) {
            registry.fail(id, "Task queue is full; please try again later");
        }

        return id;
    }

    private void run(UUID id, Path source) {
        try {
            registry.markRunning(id);
            worker.importFile(source,
                    (completed, message) -> registry.updateProgress(id, completed, message));
            registry.finish(id);
        }
        catch (Exception ex) {
            // Write stack trace to logs; put only a safe message in displayed status.
            log.error("Import task {} failed", id, ex);
            registry.fail(id, "Import failed. Check logs by task ID for details.");
        }
    }
}
~~~

`ImportWorker`, logger `log`, and progress callbacks are application components you declare. `ImportTaskLauncher` is a singleton yet stores no current task ID in a field; each task ID is passed explicitly into `run(...)`. If the queue rejects a task, the registry marks that task `FAILED` instead of leaving it stuck in `QUEUED` forever.

## 9. Attaching transactions to the right execution thread

If a worker writes to a database, place transaction boundaries on the service called from the worker:

~~~java
import java.nio.file.Path;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@FunctionalInterface
interface ProgressReporter {
    void report(int completed, String message);
}

@Service
public class ImportWorker {

    @Transactional
    public void importFile(Path source, ProgressReporter progress) {
        // Read data, validate, and write to database.
        // Call progress.report(...) when progress updates are needed.
    }
}
~~~

The `worker.importFile(...)` call from the task executor runs on a worker thread. When the call passes through the Spring proxy, that method's transaction starts on that worker thread. Never open a transaction on the command thread expecting a worker thread to inherit it; transaction contexts are normally bound to the executing thread.

For very long tasks, a single transaction spanning an entire file can hold connections and locks for too long. In that case, consider batching with a separate transaction per batch, saving checkpoints, and designing safe reruns. The in-memory `TaskRegistry` only tracks displayed progress; actual committed state must be determined from durable storage.

## 10. Displaying task status from Spring Shell commands

The command simply receives requests, calls the launcher, and reads snapshots from the registry:

~~~java
import java.nio.file.Path;
import java.util.UUID;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class ImportCommands {

    private final ImportTaskLauncher launcher;
    private final TaskRegistry registry;

    public ImportCommands(ImportTaskLauncher launcher, TaskRegistry registry) {
        this.launcher = launcher;
        this.registry = registry;
    }

    @ShellMethod(key = "import start", value = "Start import in background mode")
    public String start(@ShellOption("--file") String file) {
        UUID id = launcher.start(Path.of(file), 1000);
        return "Submitted import task. Task ID: " + id;
    }

    @ShellMethod(key = "task status", value = "View status of a task")
    public String status(@ShellOption("--id") UUID id) {
        return registry.find(id)
                .map(task -> task.status() + " - " + task.completed()
                        + "/" + task.total() + " - " + task.message())
                .orElse("Task not found: " + id);
    }
}
~~~

The row count `1000` in the example is illustrative; real applications should determine total records while validating the file or use stage-based progress. The command holds no shared `currentTask` variable. Users can track multiple tasks by their distinct IDs.

## 11. When to use synchronized, atomics, and concurrent collections?

Choose tools according to the invariant being protected:

| Tool | When to use | Limitations |
|---|---|---|
| `AtomicInteger`, `AtomicLong` | A single numeric value needing atomic updates | Does not protect multiple fields together as one unit. |
| `AtomicReference<T>` | Swapping an immutable snapshot | Must create a new snapshot; does not make mutable inner objects thread-safe. |
| `ConcurrentHashMap` | Multiple threads adding, reading, or updating map entries | Multi-key operations are not automatically a single transaction. |
| `synchronized` | A short block needing to protect multiple steps on the same monitor | Can cause contention; coordinates only callers sharing the same monitor. |
| `Lock` | Need explicit lock policies, timeouts, or wait conditions | Must unlock in `finally`. |

Example using `AtomicLong` for a global counter:

~~~java
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.stereotype.Service;

@Service
public class ImportMetrics {

    private final AtomicLong completedFiles = new AtomicLong();

    public long recordCompletedFile() {
        return completedFiles.incrementAndGet();
    }

    public long completedFiles() {
        return completedFiles.get();
    }
}
~~~

If two values must always change consistently together, separate atomics per field are not enough. Group them into an immutable record and update via `AtomicReference.updateAndGet(...)`, or protect the update block with a lock.

Never hold a lock while waiting for user input, calling a remote API, or reading a large file. Perform I/O outside locked regions and keep the locked state-update section as small as possible.

## 12. @Async and proxy considerations

Besides calling `TaskExecutor` directly, Spring supports `@Async`. Enable async support with `@EnableAsync`:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration
@EnableAsync
public class AsyncConfiguration {
}
~~~

Then annotate the method that should run asynchronously:

~~~java
import java.util.concurrent.CompletableFuture;

import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class ReportService {

    @Async("cliTaskExecutor")
    public CompletableFuture<ReportReceipt> generate(ReportRequest request) {
        ReportReceipt receipt = generateSynchronously(request);
        return CompletableFuture.completedFuture(receipt);
    }
}
~~~

The call returns a `CompletableFuture`, letting the caller continue working and retrieve the result later. If an error occurs, it is observed via the future when the caller awaits or composes it. For `void` methods, exceptions are not returned to the caller; configure an `AsyncUncaughtExceptionHandler` if centralized handling is needed.

By default, `@Async` uses proxy mode. Calls must pass through the Spring proxy; calling an `@Async` method from another method on the same object (self-invocation) does not trigger async advice. A dedicated service injected into the command or coordinator keeps this boundary clear.

## 13. Do not use ThreadLocal as default storage for task context

`ThreadLocal` binds data to the current thread, not to a logical task. When using a thread pool:

- A task may run on a different thread from the one that received the command.
- One thread is reused across many tasks.
- Callbacks or continuations may execute on another thread.
- Stale values can linger if code fails to call `remove()` in `finally`.

Therefore, never put task IDs, current projects, current users, or business requests in `ThreadLocal` expecting them to follow a task across an executor. Passing context explicitly via parameters is the most testable approach.

Spring's `TaskDecorator` can wrap a `Runnable` before the executor runs it. It is useful for propagating technical context such as MDC correlation IDs or trace context when a clear capture/restore/clear policy exists. Decorators do not turn ThreadLocal into a per-task scope and should not replace request objects.

Spring includes `SimpleThreadScope`, but this scope is not registered by default. Its Javadoc also notes that it does not automatically clean up thread-bound objects. Furthermore, thread scope binds to pool worker threads rather than logical task lifecycles, so it is usually not a good choice for isolating per-task state in a CLI.

## 14. In-memory data vs. durable data

A `ConcurrentHashMap` is safe for concurrent access inside one JVM but does not preserve data across runs. When the CLI closes, task state in the map disappears. If your application needs to:

- Resume tasks after process restarts.
- Let multiple CLI or worker instances inspect the same status.
- Retain history, audits, and failure outcomes.
- Prevent two processes from processing the same job simultaneously.

then state must be stored in a database or shared store. Use a job table with ID, status, progress, update timestamp, and version. Use optimistic locking or conditional updates so two workers cannot perform conflicting status transitions.

Do not confuse database transactions with Java locks. `synchronized` only coordinates threads within the same JVM on the same monitor; it does not prevent another process or host from writing to the same record. Database constraints, transactions, and job-claiming mechanisms protect invariants across shared storage.

## 15. Testing when multiple tasks share beans

Sequential tests rarely uncover race conditions. Create genuine overlap in tests using `CountDownLatch`, `CyclicBarrier`, or an executor.

Scenarios to cover:

1. Two concurrent calls to the same singleton service with different requests never mix data.
2. Multiple task IDs are created and updated concurrently without losing or overwriting another task's state.
3. Progress updates for a single task follow state rules and never regress unexpectedly.
4. A full queue is reported clearly without leaving tasks stuck in `QUEUED`.
5. Exceptions in workers transition the right task to `FAILED` and get logged.
6. The `task status` command reads snapshots while workers update without collection access errors.
7. Prototype contexts fetched via `ObjectProvider` yield a fresh instance per request.
8. Transactions start on the worker thread and roll back when the worker fails.
9. Shutdown waits for or cancels tasks according to the configured executor policy.
10. When state must be durable, restarting the application does not lose persisted job records.

To catch shared-field bugs, intentionally pause two tasks at a point using a latch to force interleaving. Verify final outcomes per ID rather than merely checking the total number of executed tasks.

## 16. Process for choosing a state management strategy

1. Identify which beans are shared across multiple commands or tasks.
2. Remove per-invocation temporary data from singleton fields; move it to local variables or request objects.
3. Use immutable objects for configuration and status snapshots.
4. If each task needs its own stateful object, create a dedicated context and pass it with the task; use prototype scope only when Spring genuinely needs to construct the object.
5. Use `ObjectProvider` if a singleton needs to request a fresh prototype instance at runtime.
6. Use atomics or concurrent collections for suitable shared operations; lock multi-step invariants.
7. Place transactions on services invoked on worker threads.
8. Use a database if state must be durable or shared across multiple processes.
9. Test with overlapping tasks and verify there is no state leakage.

## Conclusion

In Spring Shell, commands and services are usually singleton beans, meaning multiple tasks can share one instance. Singleton beans are safe when holding configuration and stateless logic; per-execution data belongs in local variables or explicitly passed request/task contexts. When tracking multiple background tasks, use distinct IDs and thread-safe registries with immutable snapshots. `prototype` scope creates a new instance only when requested from the container; injecting a prototype directly into a singleton does not swap instances per call. For shared state, choose atomics, concurrent collections, or locks suited to your invariants; for data that must survive restarts or be shared across processes, use durable storage.

## References

- [Spring Shell 3.4 – Command Registration](https://docs.spring.io/spring-shell/reference/3.4/commands/registration.html)
- [Spring Framework 6.2 – Bean Scopes](https://docs.spring.io/spring-framework/reference/6.2/core/beans/factory-scopes.html)
- [Spring Framework 6.2 – Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/6.2/integration/scheduling.html)
- [Spring Framework 6.2 – SimpleThreadScope Javadoc](https://docs.spring.io/spring-framework/docs/6.2.16/javadoc-api/org/springframework/context/support/SimpleThreadScope.html)
- [Java – ConcurrentHashMap API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [Java – AtomicReference API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html)
