# Detecting Background Threads That Prevent Process Exit

A Spring Shell command can finish running, print its result, and return control to the runner, yet the terminal window still does not exit. In scripts or CI, a job can remain in the running state even though no user-visible work remains. A common cause is a **non-daemon background thread** that is still alive.

In a Spring Boot application, those threads can come from **@Scheduled**, **@Async**, custom executors, timers, message listeners, background clients, or manually started threads. The right fix is locating the live thread, identifying the bean or library that created it, and closing the resource according to the application lifecycle.

This article walks through diagnosing with thread dumps, spotting common thread sources in Spring, configuring ApplicationContext closure after command completion, and ensuring executors/threads stop in an orderly way. Content focuses on Spring Shell 4, Spring Boot 4, and Java 21 or newer.

## 1. Why Does the JVM Keep Running After a Command Finishes?

In a non-interactive Spring Shell application, a command may finish very quickly. However, the JVM begins automatic shutdown only once all non-daemon threads have terminated. A thread waiting for its next task is still alive; it can sit in WAITING or TIMED_WAITING consuming no CPU while still keeping the process alive.

Example:

~~~java
public class BackgroundThreadExample {

    public static void main(String[] args) {
        System.out.println("Command completed.");

        Thread worker = new Thread(() -> {
            while (true) {
                try {
                    Thread.sleep(60_000);
                }
                catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    return;
                }
            }
        }, "background-worker");

        worker.start();
    }
}
~~~

After the main method finishes, the **background-worker** thread is still running. Newly created threads inherit daemon status from their creator thread by default; main is normally non-daemon, so the worker in the example is also non-daemon. The JVM cannot exit automatically yet.

This differs from a long-running command actively doing business work. When a command has already printed its final output and the process remains alive, inspect threads rather than looking only at CPU usage or output.

## 2. Daemon and Non-Daemon Threads

Java distinguishes two kinds of platform threads:

| Kind | Effect on JVM Shutdown |
|---|---|
| Non-daemon | The JVM waits for the thread to finish before starting automatic shutdown |
| Daemon | Does not keep the JVM alive; may be stopped when the JVM exits |

The main thread is normally non-daemon. Threads created from main using the Thread constructor normally inherit the creator's daemon status. Thread pools created via Java's default factories also typically use non-daemon workers.

Example creating a daemon platform thread:

~~~java
Thread background = Thread.ofPlatform()
        .name("optional-metrics")
        .daemon(true)
        .start(this::collectMetrics);
~~~

Daemon threads fit auxiliary work that can safely be abandoned when the JVM exits, such as optional telemetry or cache refreshes. Do not convert every worker to a daemon just to make the process exit quickly. If a thread is writing data, sending transactions, processing files, or finishing critical business logic, JVM exit can cut that work off mid-flight.

**Virtual threads** are marked as daemon by Java. They do not keep the JVM alive on their own. However, that does not replace task lifecycle management: virtual threads can be stopped on JVM exit and provide no guarantee that critical work finished.

## 3. Distinguishing a Spring Shell REPL from a One-Shot Command

Spring Shell has two distinct execution modes:

- **Interactive mode:** the application opens a REPL so users can enter multiple commands. The process must stay alive until the user exits.
- **Non-interactive mode:** the application runs a command from arguments or a script and exits. This is the mode typically used in Bash, PowerShell, CI, and schedulers.

In Spring Shell 4, interactive mode is enabled by default, even when launched with command-line arguments. To run commands from process arguments, set:

~~~yaml
spring:
  shell:
    interactive:
      enabled: false
~~~

Spring Shell then uses **NonInteractiveShellRunner**. Command completion does not guarantee the JVM exits: other non-daemon threads can still keep the process alive.

If the goal is a CLI that runs once and closes the entire Spring context, Spring Shell provides the **spring.shell.context.close** property. Check this built-in mechanism before writing custom shutdown logic.

## 4. Using spring.shell.context.close for One-Shot Commands

Spring Shell can request closing the **ApplicationContext** after the shell completes execution. Configuration:

~~~yaml
spring:
  shell:
    interactive:
      enabled: false
    context:
      close: true
~~~

The **spring.shell.context.close** property registers a listener on **ApplicationReadyEvent** and requests closing the context after the shell finishes. This option is not enabled by default.

When the context closes, Spring invokes lifecycle callbacks on managed beans: executors, schedulers, connection pools, clients, or components with destroy methods. This is well suited for one-shot CLIs whose background beans are properly managed by Spring's lifecycle.

Example configuration for an application executing a single command:

~~~yaml
spring:
  shell:
    interactive:
      enabled: false
    context:
      close: true
~~~

Do not enable this option if the application must keep a REPL open or continue serving a background task after the first command ends. For interactive applications, the context should close only after the shell session ends at the user's request.

Note: closing ApplicationContext does not automatically stop a manually created thread whose reference was discarded, or an executor not registered as a Spring bean. Those resources still require their own stop mechanism.

## 5. Finding Threads Keeping the Process Alive with jcmd

Do not guess bean names or add thread-closing code before knowing which thread is still alive. Capture a thread dump of the lingering process:

~~~bash
jcmd -l
~~~

This lists JVM processes visible to the tool. Pick the PID of the Spring Shell application and print stack traces of all threads:

~~~bash
jcmd 18420 Thread.print
~~~

To include lock details:

~~~bash
jcmd 18420 Thread.print -l
~~~

Replace **18420** with the actual PID. On Windows you can run **jcmd.exe**; on Linux/macOS **jcmd** is normally used. The tool must run on the same host and usually requires the same effective user/group as the target process.

The JDK recommends **jcmd** for diagnostics rather than legacy tools like **jstack**. A thread dump includes thread names, states, stack frames, and lock info; it is the first thing to inspect when a process fails to exit.

## 6. Reading a Thread Dump to Find the Origin

When reading a thread dump, focus on threads created by your application or libraries:

| Clue in Thread Dump | Likely Source | What to Check |
|---|---|---|
| **pool-1-thread-1**, **pool-2-thread-1** | ExecutorService created with Executors | Was the executor shut down? |
| **task-1**, **task-2**, or custom prefix | ThreadPoolTaskExecutor | Is the executor bean managed and destroyed by Spring? |
| **scheduling-1** | ThreadPoolTaskScheduler | Is there an active @Scheduled method or periodic scheduler? |
| **Timer-0** | java.util.Timer | Was the Timer cancelled? |
| **Thread-0**, **Thread-1** | Manually created or library thread | Which code created or runs it per the stack trace? |
| **SimpleAsyncTaskExecutor-...** | Spring SimpleAsyncTaskExecutor | Is a task waiting, blocked, or never finishing? |
| Client/listener thread names | Kafka, AMQP, HTTP client, or SDK | Does the listener/client stop/close in lifecycle callbacks? |
| Thread inside shutdown hook | Hook registered by app or library | Is the hook blocked or waiting indefinitely? |

A thread in **WAITING**, **TIMED_WAITING**, or **PARKED** is not necessarily a bug. Idle workers in a thread pool normally wait for new tasks. If that worker is non-daemon and the executor has not shut down, it still keeps the JVM alive.

For example, an idle worker stack might show **ThreadPoolExecutor.getTask()** or **LinkedBlockingQueue.take()**. A scheduler waiting for the next run might sit in **ScheduledThreadPoolExecutor$DelayedWorkQueue.take()**. A Timer might sit in **TimerThread.mainLoop()**.

Do not draw conclusions from thread names alone. Read the stack frames to identify the class or library owning the thread. Take two thread dumps a few seconds apart if you need to distinguish a progressing thread from a stuck thread. If a thread is RUNNABLE, BLOCKED, or WAITING on I/O, inspect the frames and locks involved before deciding how to stop it.

## 7. Identifying Common Thread Sources in Spring

The following features can create or use background threads:

| Mechanism | Impact |
|---|---|
| **@EnableScheduling** and **@Scheduled** | Registers scheduled tasks and a scheduler |
| **@EnableAsync** and **@Async** | Dispatches methods to an executor |
| **ThreadPoolTaskExecutor** | Maintains worker threads to process tasks |
| **ThreadPoolTaskScheduler** | Maintains scheduler threads for periodic tasks |
| **Executors.newSingleThreadExecutor()** | Creates an executor with its own worker |
| **Executors.newScheduledThreadPool()** | Creates scheduler workers for timed tasks |
| **new Thread(...).start()** | Creates a thread manually |
| **new Timer()** | Creates a Timer thread |
| Message listeners or background clients | May open consumer, heartbeat, reconnect, or polling threads |
| Shutdown hooks | Can keep the JVM in its shutdown sequence until hooks finish |

In a one-shot CLI application, verify whether scheduling, async listeners, or background clients truly belong enabled. A bean copied from a server application can accidentally activate periodic tasks unnecessary for the command line.

## 8. @Scheduled Can Keep a Spring Shell Process Alive

Example application enabling scheduling:

~~~java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication
@EnableScheduling
public class TaskCliApplication {
}
~~~

A bean with a periodic task:

~~~java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class HousekeepingTasks {

    @Scheduled(fixedDelay = 60_000)
    public void cleanup() {
        // Clean temporary data on a schedule.
    }
}
~~~

The scheduler can keep waiting for its next run after a non-interactive command finishes. If the application does not need periodic tasks, remove **@EnableScheduling** or make the bean conditional so it is only created in the server application.

If the scheduler is a genuine requirement, clarify whether the CLI is meant to be a long-running process. A one-shot command and a daemon running periodic tasks are two different deployment models; never keep a one-shot CLI alive solely because a scheduler was unintentionally initialized.

## 9. @Async and Executors Must Be Managed

Spring Boot auto-configures an **AsyncTaskExecutor** if the context lacks a suitable executor. When virtual threads are disabled, the default executor is typically **ThreadPoolTaskExecutor**. When virtual threads are enabled on Java 21 or newer, Boot may use **SimpleAsyncTaskExecutor** with virtual threads.

Example:

~~~java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class ReportService {

    @Async
    public void generateReport() {
        // Process background report.
    }
}
~~~

To enable annotation-driven async processing, the application needs **@EnableAsync** on a configuration class:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration
@EnableAsync
public class AsyncConfiguration {
}
~~~

If a command calls **generateReport()** and returns immediately, the command has finished while the background task may still be running. Decide clearly:

- The CLI must wait for the report to finish before exiting.
- The CLI only submits the request and returns a job ID, while a long-running worker processes it in another process.
- The CLI permits cancelling/dropping the task on shutdown.

Never leave background tasks running without a contract for completion, retries, and shutdown. If the command needs to return the result, use **Future** or **CompletableFuture** and wait with a bounded timeout instead of fire-and-forget.

## 10. Configuring Shutdown for Spring Boot Executors and Schedulers

Spring Boot provides properties for executors to await running tasks when the context closes:

~~~yaml
spring:
  shell:
    interactive:
      enabled: false
    context:
      close: true
  task:
    execution:
      shutdown:
        await-termination: true
        await-termination-period: 20s
    scheduling:
      shutdown:
        await-termination: true
        await-termination-period: 20s
~~~

Meaning:

- **spring.shell.context.close:** requests closing the Spring context after the shell finishes.
- **spring.task.execution.shutdown.await-termination:** instructs the executor to wait for running tasks on shutdown.
- **spring.task.execution.shutdown.await-termination-period:** maximum time the executor waits.
- **spring.task.scheduling.shutdown.await-termination:** instructs the scheduler to wait for running tasks on shutdown.
- **spring.task.scheduling.shutdown.await-termination-period:** maximum time the scheduler waits.

Await-termination properties take effect only after the executor/scheduler receives the shutdown signal. They do not automatically stop manual threads or executors not managed by Spring. If a task ignores interruption or fails to finish within the limit, shutdown can still drag on.

When **spring.threads.virtual.enabled=true** on Java 21 or newer, Spring Boot may use **SimpleAsyncTaskScheduler** for scheduled tasks instead of a thread pool scheduler. Virtual threads are daemon, yet tasks must still be designed to finish or cancel properly when the context closes.

Do not set overly long timeouts just to hide a hung task. Choose limits matching business needs, log incomplete tasks, and define cancellation or recovery policies.

## 11. Managing Application-Created ThreadPoolTaskExecutor

If you need a custom executor, declare it as a Spring bean so the container calls lifecycle callbacks when closing the context:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class BackgroundExecutionConfiguration {

    @Bean
    ThreadPoolTaskExecutor backgroundExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(50);
        executor.setThreadNamePrefix("cli-background-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(20);
        return executor;
    }
}
~~~

**ThreadPoolTaskExecutor** integrates with the Spring lifecycle and is initialized and shut down by the container when the bean is destroyed. Do not create an executor inside a command method and drop the reference; otherwise, Spring cannot manage its lifecycle.

If an executor serves only a single command, consider running synchronously instead of creating a pool. If it serves multiple commands in a REPL, keep it at bean scope and close it when the shell/application context terminates.

## 12. Managing Raw ScheduledExecutorService

If you need the **ScheduledExecutorService** API directly, register the executor as a bean and specify its shutdown method:

~~~java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class NativeSchedulerConfiguration {

    @Bean(destroyMethod = "shutdown")
    ScheduledExecutorService maintenanceScheduler() {
        return Executors.newSingleThreadScheduledExecutor();
    }
}
~~~

Spring calls **shutdown()** when destroying the bean. For an executor created manually outside the Spring context, its owning code must call **shutdown()**, wait with a bounded **awaitTermination()**, and then call **shutdownNow()** if remaining tasks must be cancelled.

Example shutdown sequence:

~~~java
import java.util.concurrent.TimeUnit;

executor.shutdown();
try {
    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
        executor.shutdownNow();
    }
}
catch (InterruptedException ex) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
~~~

Do not call shutdown from individual commands if the executor is a shared singleton. Closing the executor belongs to the component that owns its lifecycle.

## 13. Stopping Manually Created Threads with Lifecycle Callbacks

If you truly need a manual platform thread, store its reference and provide a way to request shutdown. Never write an infinite loop without a stop flag or interruption handling.

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
public class PollingWorker {

    private final AtomicBoolean running = new AtomicBoolean();
    private volatile Thread worker;

    @PostConstruct
    public void start() {
        running.set(true);
        worker = Thread.ofPlatform()
                .name("polling-worker")
                .start(() -> {
                    while (running.get()) {
                        try {
                            pollOnce();
                            Thread.sleep(1_000);
                        }
                        catch (InterruptedException ex) {
                            Thread.currentThread().interrupt();
                            break;
                        }
                    }
                });
    }

    private void pollOnce() {
        // Read a bounded amount of data or check a status.
    }

    @PreDestroy
    public void stop() {
        running.set(false);
        Thread current = worker;
        if (current != null) {
            current.interrupt();
            try {
                current.join(5_000);
            }
            catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }
    }
}
~~~

When the context closes, **@PreDestroy** signals the worker to stop, interrupts it, and waits up to five seconds. The loop must check the flag or respond to interruption in order to exit.

If **pollOnce()** blocks inside an API that does not support interruption, the thread may remain alive after the join timeout. In that case, configure timeouts on the I/O API, close the blocking socket/stream, or use a resource-specific cancellation mechanism. There is no safe forcible method in Java guaranteed to terminate an arbitrary thread.

## 14. Never Swallow InterruptedException

During executor shutdown, Spring or Java may send interruptions to ask tasks to exit. If code catches **InterruptedException** and ignores it, the thread can keep running and prevent the process from exiting.

Anti-pattern:

~~~java
try {
    Thread.sleep(1_000);
}
catch (InterruptedException ex) {
    // Ignore interruption.
}
~~~

Proper pattern when the exception cannot be thrown to the caller:

~~~java
try {
    Thread.sleep(1_000);
}
catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
~~~

If a task has a long loop, check **Thread.currentThread().isInterrupted()** between units of work. For I/O, configure timeouts and close resources so blocking calls can terminate. Do not busy-wait on a stop flag because that burns CPU and cannot unblock stalled I/O.

## 15. Shutdown Hooks Can Also Prevent the JVM from Exiting

When the JVM begins shutdown, registered shutdown hooks run concurrently. The JVM waits for all hooks to finish before completing the shutdown sequence. A hung, endlessly waiting, or deadlocked hook keeps the process alive.

Hook anti-pattern:

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    while (true) {
        // No exit condition.
    }
}));
~~~

If custom cleanup is needed, prefer Spring bean lifecycle mechanisms such as **@PreDestroy**, **DisposableBean**, or **SmartLifecycle**. If a shutdown hook is required for a resource outside Spring, it must complete in bounded time and must not depend on beans that have already been destroyed.

Never call **Runtime.halt()** to force the process to stop. Halt skips shutdown hooks, finally blocks, and resource cleanup. **System.exit()** initiates the shutdown sequence but still cannot fix a hung hook; it is no substitute for proper lifecycle design.

## 16. Distinguishing Live Threads from JVM Shutdown Hooks

There are two different phases:

1. **Before shutdown:** the JVM has not started shutting down because a non-daemon thread is still alive.
2. **During shutdown:** the JVM has started running shutdown hooks, but a hook has not finished.

A thread dump distinguishes the two cases. If worker or scheduler threads are still running and the JVM has not entered shutdown, inspect the executor/thread owner. If the stack shows a shutdown hook blocked inside a destroy method, inspect bean cleanup, network closes, executor await-termination, or custom hooks.

Do not confuse internal JVM threads with application threads. Thread dumps contain many daemon threads for GC, compilers, reference processing, and runtime internals; their presence does not indicate why the process is hanging.

## 17. Step-by-Step Diagnostic Procedure

When a non-interactive command has printed its output yet the process stays alive, follow this sequence:

1. **Confirm execution mode:** check **spring.shell.interactive.enabled=false** if this is a one-shot command.
2. **Wait briefly:** confirm whether the command finished or has an intentionally running background task.
3. **Find the PID:** use **jcmd -l** or your OS process manager.
4. **Capture a thread dump:** run **jcmd PID Thread.print -l**.
5. **Find non-daemon application threads:** filter thread names, states, and stack frames for executors, schedulers, timers, clients, or manual threads.
6. **Correlate with beans:** search application configuration for **@EnableScheduling**, **@Scheduled**, **@EnableAsync**, **@Async**, ExecutorService, Timer, new Thread, and client listeners.
7. **Identify the owner:** does the thread belong to a Spring bean, a third-party library, or custom code?
8. **Check lifecycle:** does the bean have a destroy callback? Does the context actually close after the command?
9. **Fix where the thread is created:** remove unneeded tasks or manage executors/threads via Spring lifecycle.
10. **Test the real process:** run the JAR non-interactively in a separate process and verify it exits within a timeout.

If one thread dump is unclear, take another a few seconds later and compare stacks. A thread waiting on a queue may simply be an idle worker; a thread stuck in I/O or on a lock may point to an external dependency issue or deadlock.

## 18. Testing That the CLI Actually Exits

Unit tests for commands do not prove the JVM will exit. Add an integration test that launches the artifact or application in a separate process:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.fail;

import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class CliProcessLifecycleTests {

    @Test
    void oneShotCommandTerminatesAfterCompletion() throws Exception {
        boolean windows = System.getProperty("os.name")
                .toLowerCase()
                .contains("win");
        Path java = Path.of(
                System.getProperty("java.home"),
                "bin",
                windows ? "java.exe" : "java"
        );
        Path jar = Path.of(System.getProperty("app.jar"))
                .toAbsolutePath();

        Process process = new ProcessBuilder(
                java.toString(),
                "-Dspring.shell.interactive.enabled=false",
                "-Dspring.shell.context.close=true",
                "-jar",
                jar.toString(),
                "task",
                "list"
        )
                .redirectErrorStream(true)
                .redirectOutput(ProcessBuilder.Redirect.DISCARD)
                .start();

        if (!process.waitFor(20, TimeUnit.SECONDS)) {
            process.destroy();
            if (!process.waitFor(2, TimeUnit.SECONDS)) {
                process.destroyForcibly();
                process.waitFor();
            }
            fail("CLI did not exit after command completion.");
        }

        assertThat(process.exitValue()).isZero();
    }
}
~~~

This test assumes the JAR is built and the **app.jar** system property points to the artifact. Use a separate process to verify exit timing and exit code. Redirect output so the test does not stall on a full pipe buffer when checking only lifecycle behavior.

Additional test cases to include:

| Test Case | Expected Result |
|---|---|
| Synchronous command with no background tasks | Process exits after command finishes |
| Spring-managed executor present | Executor receives shutdown when context closes |
| Unneeded @Scheduled present | No scheduler thread remains after command ends |
| Running @Async task | Task completes within timeout or cancels per policy |
| Raw ExecutorService bean | destroy method calls shutdown |
| Manual thread | @PreDestroy stops and joins worker |
| Interrupted task | Task responds to interruption and exits |
| Shutdown hook | Hook completes within limit |
| Task blocked on I/O | Timeout or resource close unblocks the task |
| Interactive REPL | Process stays alive until the user exits |

Do not assert only that the command printed "Done". The acceptance criterion is that the process exited, no thread kept the JVM alive, and the exit code is right.

## 19. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| Command finishes but process never exits | Non-daemon thread remains alive | Take a thread dump and locate the owner |
| **scheduling-1** thread present | @Scheduled or scheduler bean still active | Remove unneeded scheduling or close the context |
| **pool-1-thread-1** thread present | ExecutorService was never shut down | Register executor as a bean and configure destroy |
| **Thread-0** thread present | Manual thread lacks stop condition | Keep a reference, interrupt, and join |
| Context closed yet process stays alive | Thread outside Spring lifecycle | Manage directly or fix library creating the thread |
| Task ignores shutdown | Swallows InterruptedException or untimed I/O | Handle interrupts and close resources |
| Shutdown waits too long | await-termination too long or task never exits | Set a sensible timeout and log remaining tasks |
| Disabling background threads loses data | Turned critical workers into daemons | Use graceful shutdown and bounded waits |
| Have thread dump but cannot spot key thread | Looking only at name or state | Read stack frames and check daemon/non-daemon |
| Process stuck in shutdown sequence | Shutdown hook or bean destroy blocked | Inspect hooks and cleanup callbacks |
| Interactive shell exits after first command | Enabled spring.shell.context.close in a REPL | Enable only for one-shot CLIs |
| Test process hangs | Test lacks timeout or JAR still runs interactively | Disable interactive mode and use waitFor(timeout) |

## 20. Operational Checklist

- [ ] Determined whether the application is an interactive REPL or a one-shot command.
- [ ] Disabled interactive mode for one-shot commands.
- [ ] Considered **spring.shell.context.close=true** when context needs to close after shell execution.
- [ ] Avoided enabling **@EnableScheduling** or **@EnableAsync** if commands do not need them.
- [ ] Registered executors and schedulers as Spring beans.
- [ ] Configured destroy methods calling shutdown on raw executors.
- [ ] Gave manual threads stop flags, interruption handling, and bounded joins.
- [ ] Ensured tasks never swallow **InterruptedException**.
- [ ] Added timeouts or resource-close cancellation for background I/O.
- [ ] Ensured shutdown hooks complete in bounded time.
- [ ] Avoided using daemon flags to hide leaked workers.
- [ ] Used **jcmd** thread dumps when processes fail to exit.
- [ ] Checked both non-daemon threads and shutdown hooks.
- [ ] Tested the real process with timeouts and exit codes.
- [ ] Verified critical tasks complete or cancel per policy.

In Spring Shell, command completion and JVM exit are two distinct events. When a CLI runs once, let the shell finish, close the ApplicationContext, shut down executors, and stop manual threads via lifecycle hooks. When a process lingers, use a thread dump to find the true owner before patching. An orderly shutdown both frees resources and ensures critical work is not cut off just to close the terminal faster.

## References

- [Spring Shell — Context Close](https://docs.spring.io/spring-shell/reference/customization/contextclose.html) — the spring.shell.context.close property and why background threads can keep a process alive after shell completion.
- [Spring Shell 4 — Execution](https://docs.spring.io/spring-shell/reference/execution.html) — interactive/non-interactive mode and ShellRunner.
- [Spring Boot 4 — Task Execution and Scheduling](https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html) — auto-configuration for executors, schedulers, @Async, and @Scheduled.
- [Spring Boot 4 — Application Properties](https://docs.spring.io/spring-boot/4.0/appendix/application-properties/index.html) — shutdown properties for task execution and task scheduling.
- [Spring Framework 7 — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html) — TaskExecutor, TaskScheduler, ThreadPoolTaskExecutor, ThreadPoolTaskScheduler, and lifecycle.
- [Spring Framework 7 API — ExecutorConfigurationSupport](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/ExecutorConfigurationSupport.html) — shutdown, waitForTasksToCompleteOnShutdown, and awaitTermination.
- [Java SE 21 — Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html) — daemon/non-daemon threads, virtual threads, and JVM shutdown rules.
- [Java SE 21 — Runtime](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Runtime.html) — shutdown sequence and shutdown hooks.
- [Java SE 21 — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html) — shutdown, shutdownNow, awaitTermination, and executor lifecycle.
- [Java SE 21 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html) — jcmd, Thread.print, and thread dumps.
