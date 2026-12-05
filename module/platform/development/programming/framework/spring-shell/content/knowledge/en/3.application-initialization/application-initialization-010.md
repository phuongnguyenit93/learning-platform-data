# Stopping the Application and Verifying Resource Release

A Spring Shell application does not complete its lifecycle simply because the user finished entering the last command. When a session ends, the application needs to stop background tasks, close connections, release files and sockets, and close the Spring context so the process can exit cleanly.

This is especially important for CLIs that run long-lived operations in production environments. A command may open a database connection, create an executor, start a scheduler, or write temporary data. If those resources are not closed properly, the application may keep the process alive, leak connections, or leave files and half-finished tasks behind.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish ending a shell session, closing the Spring ApplicationContext, and terminating the JVM process.
- Explain the role of shutdown hooks and lifecycle callbacks in Spring.
- Choose `@PreDestroy`, `@Bean(destroyMethod = ...)`, or `SmartLifecycle` for each resource type.
- Design a shutdown workflow with timeouts, error handling, and proper interrupt restoration.
- Test and confirm that resources are genuinely released when the application stops.

## 1. Stopping an Application Is a Multi-Layered Process

When using Spring Shell in a terminal, at least three events must be distinguished:

1. **Ending the shell session:** the command input loop stops and the application no longer waits for user commands.
2. **Closing the Spring ApplicationContext:** the container stops lifecycle-aware beans, invokes destruction callbacks, and releases resources managed by beans.
3. **Terminating the JVM process:** the Java process exits and returns an exit code to the operating system.

These three events usually happen sequentially during a normal exit, yet they are not the same operation. A prompt disappearing does not prove the JVM has exited. Similarly, a command returning a successful result does not prove connections or executors have been closed.

For a Spring Shell application running as a standalone CLI, the desired shutdown flow is typically:

```mermaid
flowchart TD
    A[User requests exit] --> B[Stop accepting new commands]
    B --> C[Complete or cancel running work per policy]
    C --> D[Close Spring ApplicationContext]
    D --> E[Lifecycle callbacks release resources]
    E --> F[JVM process exits]
    F --> G[Operating system receives exit code]
```

The exit command name and loop control depend on configuration, Spring Shell version, and how the application is launched. What matters is that the exit path leads to closing the context or an equivalent lifecycle management mechanism.

## 2. Resources That Need to Be Released

In a CLI, resources are not just open files. Common types include:

| Resource | Risk if Not Released | Common Closing Approach |
|---|---|---|
| JDBC connection or connection pool | Holds database connections open, exhausts the pool | Close the connection or bean-owned pool |
| HTTP client and sockets | Holds sockets, threads, or connection managers | Call `close()` or the corresponding shutdown method |
| Executor and scheduler | Background threads keep running, JVM fails to exit | Stop accepting tasks, await termination, and shut down executor |
| Files, streams, and writers | Holds file handles, unflushed data | Close streams/writers after writing finishes |
| Watchers and listeners | Continues receiving events after application stops | Unregister listeners and close watchers |
| Temporary resources | Leaves files, directories, or locks behind | Delete or release according to ownership policy |

Clearly identify who owns each resource. If a bean creates an executor or client itself, that bean is normally responsible for closing it. If a resource is managed by another bean, do not arbitrarily close a shared resource from a command, as doing so can break remaining operations.

For resources that exist only within a short operation, prefer `try-with-resources` to close immediately when the operation finishes. Spring lifecycles are better suited for resources whose lifetime is tied to a bean or the entire application.

## 3. How Does Spring Manage Bean Lifecycles?

The Spring container manages the lifecycle of the beans it creates and owns. When `ApplicationContext` is closed gracefully, the container stops lifecycle-supporting beans and then runs destruction callbacks for singleton beans.

Common mechanisms include:

- `@PreDestroy`: marks a method to run before the bean is destroyed.
- `DisposableBean.destroy()`: destruction callback via a Spring interface.
- `@Bean(destroyMethod = "...")`: explicitly specifies the method to close a resource owned by the returned bean.
- `AutoCloseable.close()` or `close()` configured as a destroy method: releases self-closing objects.
- `Lifecycle` and `SmartLifecycle`: manages components that need to start/stop with the application lifecycle, supporting ordered and timed shutdown coordination.

There is no need to implement every mechanism on the same bean. Pick one clear approach matching the resource API, and avoid closing the same object multiple times if closing is not idempotent.

These callbacks only apply to objects managed by the Spring container. `prototype` beans are created by the container and handed to the caller, yet the container does not track them to invoke destroy callbacks automatically when the caller finishes. Objects instantiated with `new` outside the container also do not receive lifecycle callbacks automatically. In those cases, the creator or owner must close the resource explicitly.

### 3.1. Using `@PreDestroy` for Bean-Owned Resources

Example of a bean creating a scheduler to run background tasks:

```java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

@Component
public class ReportScheduler {

    private final ScheduledExecutorService executor =
            Executors.newSingleThreadScheduledExecutor();

    public void schedule(Runnable task, long delay, TimeUnit unit) {
        executor.schedule(task, delay, unit);
    }

    @PreDestroy
    public void stop() {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

When the context closes, Spring invokes `stop()` during bean destruction. The method first stops accepting new tasks, waits up to five seconds for running tasks, and then requests cancellation of remaining tasks. If the stopping thread is interrupted, the code requests immediate shutdown and restores the interrupt status so upper layers can detect it.

The five-second wait is only an example. The application must select a timeout based on actual processing duration and the deployment environment's shutdown budget. `shutdownNow()` only sends an interrupt request to tasks; tasks must cooperate by handling interrupts in order to stop.

### 3.2. Declaring a Destroy Method for Configuration Beans

When a `@Bean` method produces an object with `close()`, you can explicitly declare the destroy method:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ClientConfiguration {

    @Bean(destroyMethod = "close")
    ManagedReportClient reportClient() {
        return new ManagedReportClient();
    }
}
```

In the example, `ManagedReportClient` is a hypothetical class with a `close()` method. When the context closes, Spring calls this method to release resources owned by the client.

Declaring `destroyMethod` clarifies the resource ownership contract right where the bean is created. This is useful for third-party libraries whose classes cannot be annotated with `@PreDestroy`.

### 3.3. Using `SmartLifecycle` for Coordinated Component Shutdown

Some components must stop in sequence or signal when an asynchronous shutdown has completed. For example, a worker must stop accepting new messages, finish processing the in-flight message, and only then close the client connection.

In this case, `SmartLifecycle` may fit better than a simple close callback. The interface provides start/stop mechanisms and a callback for asynchronous shutdown. When implementing `stop(Runnable callback)`, the component must invoke the callback once stopped; forgetting to invoke it can force context closure to wait until timeout.

`SmartLifecycle` also provides the concept of phases to coordinate startup and shutdown order among components. A component that must run earlier can start in a lower phase; at shutdown, the order is reversed. Use phases only when genuine dependencies exist, and document the reason clearly so maintainers understand the ordering.

## 4. Closing the ApplicationContext

Destruction callbacks are only invoked when the container goes through a proper close sequence. With `ConfigurableApplicationContext`, an application can call `close()` when it needs to terminate the context explicitly.

Illustrative example with a directly created context:

```java
import org.springframework.context.annotation.AnnotationConfigApplicationContext;

public class StandaloneRunner {

    public static void main(String[] args) {
        try (var context = new AnnotationConfigApplicationContext(AppConfig.class)) {
            // Initialize or coordinate application work.
        }
        // Context is closed upon exiting the try block.
    }
}
```

`AnnotationConfigApplicationContext` can be closed via `close()`, so a `try-with-resources` block guarantees closure is called whether the body finishes normally or throws an exception. This example illustrates context management; a real Spring Shell application needs the shell runtime to participate in the command loop and end the session before the context closes.

In a Spring Boot application, `SpringApplication` typically manages the context and registers a shutdown hook to close the context when the JVM undergoes normal shutdown. If an application alters shutdown hook configuration or manages the context manually, verify clearly which component is responsible for calling `close()`.

Avoid registering extra separate shutdown hooks per Spring bean when the same work can be expressed via lifecycle callbacks. JVM hooks have no guaranteed execution order relative to each other; multiple hooks closing resources concurrently can create race conditions.

## 5. Ways an Application Can Terminate

A CLI must identify every exit path supported by the product and ensure each passes through an appropriate cleanup sequence.

### 5.1. User Requests Normal Exit

The user enters the exit command provided by the application or triggers session termination. The runtime stops accepting new commands, coordinates session completion, and lets the application close the context. This is the exit path that needs to be tested most frequently.

Do not assume that every command named `exit` or `quit` across all versions and configurations behaves identically. Verify whether the command in actual use ends the shell session, closes the context, or merely returns control to an outer caller.

### 5.2. JVM Receives a Normal Shutdown Request

When the JVM receives a normal shutdown request, registered shutdown hooks execute. In a typical Spring Boot configuration, the framework-registered hook requests context closure, triggering bean destruction.

For example, pressing `Ctrl+C` in a terminal usually generates a termination signal that the JVM can handle with a shutdown sequence. Exact behavior depends on the operating system, how the process was launched, and the signal received.

### 5.3. Process Is Forcibly Terminated

If the process is terminated forcibly—such as via `kill -9`, `Runtime.halt()`, or power loss—the JVM has no opportunity to run shutdown hooks. Therefore, you cannot rely on `@PreDestroy` to guarantee cleanup in all failure scenarios.

Critical resources need additional safety mechanisms: transactions must have proper commit/rollback boundaries, temporary files need cleanup rules on next startup, locks need timeouts or leases, and external operations should support retries or idempotency where needed.

## 6. Designing a Graceful Shutdown Workflow

Graceful shutdown is a controlled stop giving components the chance to complete or safely cancel work before the process terminates.

A practical workflow can include:

1. Transition the application into a stopping state and reject new commands.
2. Stop accepting new work from schedulers, queues, or listeners.
3. Wait for running commands and tasks to finish within a configured timeout.
4. Cancel or mark overdue work as failed per business policy.
5. Close application-owned clients, connection pools, files, watchers, and executors.
6. Record the shutdown outcome and let the process exit with an appropriate exit code.

Not every application needs a custom orchestrator for all these steps. The Spring lifecycle can coordinate many components. The developer's job is to identify which work must stop first, which work depends on other resources, and the maximum wait time for each step.

### 6.1. Stop Accepting Work Before Closing Resources

Suppose `ReportScheduler` continues creating tasks while the connection pool is closing. New tasks could fail or keep the process alive. Therefore, schedulers and listeners must stop accepting work first; then await in-flight work; and finally close the clients used by that work.

If multiple beans depend on one another, express that relationship through lifecycle phases or explicit ownership structure. Do not rely on accidental log ordering to infer that destruction order is always right.

### 6.2. Set Timeouts and Handle Hung Tasks

Every waiting step needs a time limit. Otherwise, a hung worker could prevent the CLI from ever exiting. When the timeout expires, the application must decide whether to send an interrupt, cancel the task, close connections, or record the incomplete job state.

Interruption is a cooperative signal, not a forced safe-stop mechanism for arbitrary code. Background code should check for interrupts, use interrupt-aware APIs, and always release resources in `finally` or `try-with-resources`.

### 6.3. Log Enough Detail for Diagnostics

Shutdown logs should indicate when the application starts stopping, which components stopped, which components timed out or errored, and when the context finished closing. Avoid logging a single `Shutdown complete` line before cleanup callbacks have actually finished.

Do not write passwords, tokens, connection strings containing secrets, or sensitive data into cleanup logs. You can log pool names, pending task counts, and closing durations without exposing credentials.

## 7. Exit Codes and Cleanup Status

An exit code is the result a process returns to the operating system. It tells a script or pipeline whether the application succeeded or failed. An exit code alone does not prove that every resource was released.

The application needs a consistent mapping of outcomes:

| Outcome | Suggested Interpretation |
|---|---|
| Work succeeded and cleanup completed | Success exit code |
| Work failed but cleanup completed | Exit code reflecting the work failure |
| Cleanup encountered a critical error | Exit code reflecting shutdown error per application policy |
| A task timed out yet application still exited | Log the unstopped task clearly and return code by severity |

In a Spring Boot application, you can use Boot's exit code mechanism, such as `ExitCodeGenerator` and `SpringApplication.exit(...)`, following the API of the version in use. Determine when the exit code is computed so it reflects both the command result and any shutdown result the application intends to report.

Avoid calling `System.exit()` directly inside command methods or business beans. That call affects the entire JVM, makes context shutdown control difficult, and complicates testing. If a launcher needs to call `System.exit(code)`, keep it at the outermost layer after context closure has run and the exit code has been determined.

## 8. Verifying Resources Were Released

A log message indicating a callback ran is a useful signal, yet it is insufficient to prove external resources were released. Combine lifecycle tests with observing actual external state.

### 8.1. Testing Callbacks on Context Closure

A simple example using a flag to verify the destroy method was called:

```java
import java.util.concurrent.atomic.AtomicBoolean;

public class CloseProbe implements AutoCloseable {

    private final AtomicBoolean closed;

    public CloseProbe(AtomicBoolean closed) {
        this.closed = closed;
    }

    @Override
    public void close() {
        closed.set(true);
    }
}
```

In a test, register `CloseProbe` as a bean with `@Bean(destroyMethod = "close")`, create the context, assert the flag is `false`, close the context, and assert the flag becomes `true`.

```java
@Test
void closesManagedResourceWhenContextCloses() {
    AtomicBoolean closed = new AtomicBoolean(false);

    try (var context = new AnnotationConfigApplicationContext()) {
        context.registerBean("probe", CloseProbe.class,
                () -> new CloseProbe(closed));
        context.refresh();
        assertFalse(closed.get());
    }

    assertTrue(closed.get());
}
```

This is an illustrative test for a Spring context callback. It does not prove a real socket, database connection, or file was closed; those resource types require appropriate integration tests.

### 8.2. Integration Testing with Real Resources

Depending on the application, you can verify:

- Database connections or connection pools no longer hold active connections after context closure.
- TCP ports opened by the application have stopped listening.
- File handles are released and temporary files are handled per policy.
- Executor threads have terminated within the wait timeout.
- Listeners or consumers have stopped receiving messages.
- The CLI process has exited and the exit code matches the contract.

For files, checking solely whether a file exists may be insufficient: the application may be designed to retain output files after exit. Specify which resources must be deleted, which must be retained, and who owns them.

### 8.3. Testing Full Process Exit Paths

An end-to-end test can launch the JAR as a child process, send commands, send an exit instruction following the application's protocol, wait for the process to exit within a timeout, and assert the exit code and cleanup indicators.

Include at least these scenarios:

1. Normal exit after a succeeding command.
2. Exit after a command throws an exception.
3. Exit while a background task is running.
4. Shutdown exceeding the timeout.
5. Receiving a normal termination signal from the runtime environment.

Do not use forcible termination as a test criterion to prove cleanup. You can separately test crash recovery after forcible termination, which is a different problem since shutdown hooks are not guaranteed to run.

## 9. Common Design Mistakes

### Stopping Only the Prompt Without Closing the Context

The shell session has ended, yet beans still hold executors or connections. Check whether the exit path actually closes `ApplicationContext` or merely stops the command loop.

### Closing Resources Too Early

A running command still needs the connection pool, yet another callback or command already closed the pool. Stop accepting new work, await active work, and only then close dependencies.

### Waiting Indefinitely During Shutdown

A non-terminating task keeps the JVM alive. Set timeouts, handle interrupts, and record the state of incomplete work.

### Using Separate Shutdown Hooks per Bean

Hooks can run concurrently without deterministic ordering. Prefer letting Spring manage resources through lifecycle callbacks.

### Assuming `@PreDestroy` Runs in Every Scenario

Callbacks only run when the container gets a chance to execute its destruction sequence. `kill -9`, `Runtime.halt()`, or power loss does not guarantee callbacks run.

### Checking Only Logs

Logs can be written before sockets or threads actually finish closing. Add integration-level checks on resource and process state.

## 10. Pre-Release CLI Checklist

- [ ] Every normal exit path leads to session termination and context closure.
- [ ] Every long-lived resource has a responsible owning bean or component to close it.
- [ ] Executors and schedulers stop accepting new work before awaiting running tasks.
- [ ] Waiting steps have timeouts and handle interrupts properly.
- [ ] Cleanup callbacks do not invoke JVM termination calls from inside beans.
- [ ] Logs record shutdown start, outcome, and errors without exposing secrets.
- [ ] Tests verify destruction callbacks run when the context closes.
- [ ] Integration tests verify critical resources are actually released.
- [ ] Process tests verify exit codes and termination duration.
- [ ] Recovery plans exist for temporary data or incomplete work after forcible termination.

## 11. Self-Check

**Question 1.** Why is ending the Spring Shell prompt not enough to conclude the application stopped cleanly?

**Suggested answer:** The prompt is only the interactive interface. You need to confirm the shell loop ended, the Spring context closed, cleanup callbacks ran, and the JVM exited.

**Question 2.** When should you use `@PreDestroy` and when should you use `@Bean(destroyMethod = "close")`?

**Suggested answer:** `@PreDestroy` fits callbacks on beans you control. `destroyMethod` is useful when declaring a bean from an external class that exposes a closing method like `close()`.

**Question 3.** Why must an executor stop accepting new tasks before the connection pool is closed?

**Suggested answer:** New tasks may still need connections. Stopping intake and awaiting running work prevents using a resource after it has already been closed.

**Question 4.** Is `@PreDestroy` guaranteed to run when a process receives `kill -9`?

**Suggested answer:** No. Forcible termination skips JVM shutdown hooks, so Spring has no chance to close the context and invoke callbacks.

**Question 5.** How do you confirm a socket or executor has actually been released?

**Suggested answer:** Use integration tests or inspect actual runtime state: ports are no longer listening, threads have terminated, pools hold no active connections, and the process exits within the timeout.

## Conclusion

Stopping a Spring Shell application cleanly requires coordinating shell session termination, Spring ApplicationContext closure, and JVM process exit. Spring provides lifecycle callbacks such as `@PreDestroy`, destroy methods, and `SmartLifecycle` so beans release resources in line with their lifecycle.

Establish resource ownership, stop accepting new work, await running tasks within reasonable timeouts, close the context, and verify external state. A clearly designed and tested shutdown workflow ensures the CLI exits reliably, avoids lingering threads or connections, and provides trustworthy exit codes for operational scripts.
