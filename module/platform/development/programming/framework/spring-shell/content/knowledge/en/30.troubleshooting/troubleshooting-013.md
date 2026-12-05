# Process Hangs Waiting for Input, Background Threads, or Unclosed Resources

A Spring Shell application can appear to hang in three different situations: a command is waiting for user input, a command already returned its output yet a background thread keeps the JVM alive, or shutdown is waiting for executors and resources to close. All three can prevent the terminal from returning a prompt or prevent a CI job from terminating.

Effective troubleshooting begins by locating where the process is waiting. If the main thread is reading the terminal, check the runner and STDIN stream. If the command already printed output yet the JVM stays alive, look for non-daemon threads and unstopped executors. If the application is closing its context, inspect unfinished tasks, I/O timeouts, and resource close callbacks.

This article uses Spring Shell 3.4.x as the primary example while noting runner differences in 4.x. Java examples apply to standard Spring Boot/Spring Shell applications; substitute your project's actual command, executor, and resource names.

## Identifying the Exact Symptom

Not every running process is hung. An interactive REPL is meant to stay alive waiting for the next command. A long-running command may also be doing normal work. Before editing code, identify when the process stopped making progress.

| Symptom | Possible Cause | Clues to Look For |
| --- | --- | --- |
| Command returns nothing, cursor sits at input prompt | Command or UI component is waiting for input | Thread reading terminal, System.in, JLine, or UI loop |
| Command printed output yet process does not exit | Executor, scheduler, or background thread still alive | Thread pool, timer, I/O client, or consumer thread still active |
| Process hangs only during shutdown | Task does not finish or shutdown is blocked | Thread in WAITING/TIMED_WAITING, unfinished Future, blocked close callback |
| Works in terminal, hangs in CI/container | Command still asks for input or STDIN stays open | No TTY, input redirected, Docker keeps STDIN open |
| Hangs only on large datasets | Pool exhaustion, full queue, deadlock, or I/O without timeout | Multiple workers waiting, lock contention, socket read |
| App exits only after pressing Ctrl+C | Unclosed background thread or runner waiting for input | Shutdown hook frees resources or signal interrupts waiting thread |

Record three timestamps: when the command was invoked, when the command printed its final output, and when the JVM actually exited. If output was already printed while the process remained alive, do not keep editing the command body before checking background threads.

## First Step: Verify Spring Shell's Run Mode

Spring Shell provides interactive and non-interactive runners. Interactive mode is designed to keep the shell open, waiting for the next user command. That is right for a REPL, but wrong for a batch task expected to run and exit.

In Spring Shell 3.4.x, there are three runners:

| Runner | Purpose |
| --- | --- |
| InteractiveShellRunner | Opens a REPL and waits for the user to enter multiple commands |
| NonInteractiveShellRunner | Runs the command passed via process arguments and exits |
| ScriptShellRunner | Runs a script file passed via an @/path/file argument |

Starting in Spring Shell 3.3.x, only NonInteractiveShellRunner is enabled by default. To enable the REPL or script runner, configure explicitly:

~~~yaml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: true
    script:
      enabled: true
~~~

In Spring Shell 4.x, interactive mode is enabled by default. If your goal is running a command from process arguments and exiting, set:

~~~yaml
spring:
  shell:
    interactive:
      enabled: false
~~~

Do not guess which runner is active merely from whether a prompt appears. Check actual configuration, version, and how commands are passed at startup.

In Spring Shell 3.4.x, ShellContext separates interaction mode from PTY availability:

~~~java
import org.springframework.shell.context.InteractionMode;
import org.springframework.shell.context.ShellContext;

public boolean isInteractive(ShellContext shellContext) {
    return shellContext.getInteractionMode() == InteractionMode.INTERACTIVE;
}

public boolean hasTerminal(ShellContext shellContext) {
    return shellContext.hasPty();
}
~~~

These two values answer two different questions. InteractionMode tells you whether the shell is running a REPL or a non-interactive command; hasPty tells you whether the terminal has a pseudo-terminal. A process can run a non-interactive command with STDOUT piped, or have a terminal yet run one command and exit.

## Command Waiting for Input

### Identifying Forgotten Prompts

A command can accidentally request interactive input when invoked in CI:

- Calling Scanner.nextLine() or BufferedReader.readLine() on STDIN.
- Using ConfirmationInput, StringInput, selectors, or ComponentFlow.
- Running TerminalUI.run() or a blocking UI loop.
- Invoking an interactive library asking for a password, confirmation, or profile choice.
- Waiting on a Future/CompletableFuture while background work waits for input from the command itself.

Spring Shell provides input components like ConfirmationInput. That component runs a key-reading loop and returns only after the user finishes interacting. It fits interactive REPLs with a terminal, but should not be invoked unconditionally in batch commands.

Example of a command prompting for confirmation:

~~~java
import org.springframework.shell.component.ConfirmationInput;
import org.springframework.shell.standard.AbstractShellComponent;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class ArtifactCommands extends AbstractShellComponent {

    private final ArtifactService artifactService;

    public ArtifactCommands(ArtifactService artifactService) {
        this.artifactService = artifactService;
    }

    @ShellMethod(key = "artifact delete", value = "Delete artifact")
    public String delete(String name) {
        ConfirmationInput input =
                new ConfirmationInput(getTerminal(), "Delete " + name + "?", false);
        input.setResourceLoader(getResourceLoader());
        input.setTemplateExecutor(getTemplateExecutor());

        ConfirmationInput.ConfirmationInputContext result =
                input.run(ConfirmationInput.ConfirmationInputContext.empty());

        if (!result.getResultValue()) {
            return "Operation canceled";
        }

        artifactService.delete(name);
        return "Deleted " + name;
    }
}
~~~

If this command is called from a script or CI, no user is present to respond. Replace the prompt with an explicit option such as --yes, or refuse to run when not in interactive mode.

~~~java
@ShellMethod(key = "artifact delete", value = "Delete artifact")
public String delete(
        String name,
        @ShellOption(defaultValue = "false") boolean yes) {

    if (!yes) {
        throw new IllegalArgumentException(
                "Confirm with --yes when running this command");
    }

    artifactService.delete(name);
    return "Deleted " + name;
}
~~~

For destructive operations, never treat EOF or a missing TTY as implicit confirmation. Requiring callers to pass --yes explicitly keeps batch commands predictable.

### Handling EOF Instead of Waiting Forever

If code reads STDIN directly, handle the case where no more data arrives. BufferedReader.readLine() returns null when the stream has ended. Never loop on readLine() infinitely after receiving EOF.

~~~java
String line = reader.readLine();
if (line == null) {
    throw new IllegalStateException(
            "No input data; pass --file or pipe data to STDIN");
}
~~~

Do not close System.in inside a command if the stream is managed by the shell. Closing it can prevent subsequent commands in the same REPL from reading input. For file streams opened by the command itself, use try-with-resources to close them.

### Distinguishing STDIN, TTY, and Interaction Mode

In Docker, three options are commonly confused:

| Option | Effect |
| --- | --- |
| -i | Keeps STDIN open for the container |
| -t | Allocates a pseudo-terminal |
| -it | Both keeps STDIN open and allocates a pseudo-terminal |

A container running a REPL usually uses docker run -it. A batch command normally does not need -t; pass -i only if the command genuinely reads data from a pipe. If -i is set without sending EOF or closing the pipe write end, the program can wait indefinitely for input.

Example running batch mode with a file:

~~~bash
docker run --rm \
  --mount type=bind,src="$PWD/input",dst=/input,readonly \
  spring-shell-cli:1.0 \
  artifact import --file /input/data.csv
~~~

Example reading CSV from STDIN:

~~~bash
cat ./input/data.csv | docker run --rm -i spring-shell-cli:1.0 artifact import --stdin
~~~

The command must have a branch handling --stdin and terminate upon EOF. -i merely keeps the stream open; it does not automatically turn piped data into command arguments.

## Command Not Returning Due to Blocked I/O

A command may not prompt the terminal yet still hang waiting on network, database, filesystem, or child processes.

Calls prone to hanging indefinitely without timeouts:

- HTTP connect/read/response.
- JDBC queries or acquiring connections from a pool.
- Socket read or accept.
- Reading files from a network filesystem.
- ProcessBuilder.waitFor() when a child process does not exit.
- Future.get() or CompletableFuture.join() when the task never finishes.
- Locks, semaphores, or queues waiting for resources.

Configure timeouts at the exact layer performing I/O. A timeout at the command layer cannot automatically free a stuck socket or query if the underlying library does not support cancellation.

Example with Java HttpClient:

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(20))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

Connect timeout bounds connection establishment; request timeout bounds waiting for the response. For JDBC, configure both pool connection timeout and statement query timeout per system policy. For other libraries, locate the corresponding connect, read, call, or request timeout settings.

If a command waits on a Future, supply a deadline and handle timeouts:

~~~java
try {
    ImportResult result = future.get(30, TimeUnit.SECONDS);
    return "Imported " + result.count() + " records";
}
catch (TimeoutException exception) {
    future.cancel(true);
    throw new IllegalStateException("Import task exceeded 30-second timeout", exception);
}
catch (InterruptedException exception) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Command interrupted while waiting for task", exception);
}
catch (ExecutionException exception) {
    throw new IllegalStateException("Import task failed", exception.getCause());
}
~~~

With Futures returned by ExecutorService, cancel(true) requests interrupting the running task; the task must cooperate with interruption to stop. With CompletableFuture, cancel(true) does not guarantee interrupting the executing thread. When background work must be stoppable, use an explicit cancellation mechanism or retain executor Futures. If business code swallows InterruptedException or ignores the interrupt flag, cancellation may fail to release the worker.

## Process Remains Alive After Command Completes

### Why Has the JVM Not Exited?

The JVM begins shutdown when no non-daemon platform threads remain running, unless shutdown is triggered explicitly. A command returning therefore does not mean the JVM must exit immediately. An executor or library may still hold live worker threads.

Common culprits:

- Executors.newFixedThreadPool() or newSingleThreadExecutor() created without shutting down.
- ScheduledExecutorService or Timer with remaining scheduled tasks.
- Threads created directly with new Thread() that never finish.
- Consumers/listeners running message polling loops.
- Client SDKs with their own connection managers or event loops.
- A background task blocked on a queue, lock, or I/O.
- TerminalUI event loop still running.

Do not fix this by marking every thread as a daemon. Daemon threads do not keep the JVM alive, but the JVM can terminate them mid-flight on exit, leaving writes, transactions, or cleanup incomplete. Manage thread and resource lifecycles properly.

### Use Spring-Managed Executors

Prefer ThreadPoolTaskExecutor or TaskScheduler declared as Spring beans. Spring manages executor lifecycle when the ApplicationContext closes.

~~~java
@Configuration
@EnableAsync
public class AsyncConfiguration {

    @Bean("shellJobExecutor")
    public ThreadPoolTaskExecutor shellJobExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(20);
        executor.setThreadNamePrefix("shell-job-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(20);
        return executor;
    }
}
~~~

Clear thread name prefixes make it easy to locate the executor in thread dumps. Bounded queues prevent commands from submitting tasks faster than workers can drain them indefinitely. Waiting for tasks on shutdown gives active and queued tasks time to finish; await termination caps that wait. If a task can hang forever, shutdown can still stall up to the configured timeout.

Services can use this executor:

~~~java
@Service
public class ImportService {

    @Async("shellJobExecutor")
    public CompletableFuture<ImportResult> importFile(Path file) {
        ImportResult result = doImport(file);
        return CompletableFuture.completedFuture(result);
    }

    private ImportResult doImport(Path file) {
        // Read file and import data; all streams must be closed.
        return new ImportResult(0);
    }
}
~~~

Note that @Async works by default through a Spring proxy. Calling an @Async method from another method on the same instance bypasses the proxy and runs synchronously on the caller's thread. If a command unexpectedly executes long work on the shell thread, check whether calls pass through the proxy and which executor is selected.

Also verify the actual TaskExecutor implementation. SyncTaskExecutor always runs tasks on the calling thread; ThreadPoolExecutor's CallerRunsPolicy can likewise run tasks on the submitting thread when the pool is saturated. Both configurations make a command block on work it thought was offloaded.

Tasks must cooperate with interruption:

~~~java
public void processRecords(List<Record> records) {
    for (Record record : records) {
        if (Thread.currentThread().isInterrupted()) {
            return;
        }

        process(record);
    }
}
~~~

When a call can throw InterruptedException:

~~~java
try {
    blockingOperation();
}
catch (InterruptedException exception) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Never catch InterruptedException and discard it. Restoring the interrupt status informs higher call layers that the task was asked to stop.

### Avoid Waiting on Tasks Within the Same Thread Pool

A subtle hang occurs when a task in a pool submits a child task to the same pool and blocks waiting for it. If all workers are waiting on child tasks, no idle worker remains to run them.

Example pool with only two workers:

~~~java
executor.execute(() -> {
    Future<?> child = executor.submit(this::doChildWork);
    child.get();
});
~~~

If both workers execute this block simultaneously, both child tasks sit in the queue with zero workers available to run them. This is thread-starvation deadlock by design.

Fix this by never blocking on child tasks inside the same saturated pool; use CompletableFuture composition, a separate executor for child work, or increase concurrency after understanding downstream resource limits. Never raise pool sizes blindly without checking load and connection limits.

## Unclosed Resources

An unclosed resource can pin a thread, socket, file handle, or connection. Distinguish resources owned by a single command from resources shared across the Spring container.

### Close Streams and Files with try-with-resources

~~~java
public long countLines(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.lines().count();
    }
}
~~~

Streams opened inside a command should be closed within the same scope. Never store an open stream in a singleton field unless the component manages its lifecycle explicitly.

### Let Spring Manage Shared Resources

Shared beans such as DataSource, connection pools, executors, or shared clients should be configured as beans and closed through container lifecycle callbacks. Do not close a shared injected DataSource or executor after each command; other commands may still need it.

For resources created internally by a bean, use @PreDestroy or destroyMethod:

~~~java
@Component
public class RemoteClientHolder {

    private final CloseableRemoteClient client;

    public RemoteClientHolder(CloseableRemoteClient client) {
        this.client = client;
    }

    @PreDestroy
    public void close() throws IOException {
        client.close();
    }
}
~~~

If the client is a bean created by a library or auto-configuration, check whether the bean already has an automatic destroy method/lifecycle before closing it a second time.

The example above assumes RemoteClientHolder owns the client's lifecycle. If the client is declared as a standalone bean shared by multiple components, configure destroyMethod="close" on the factory bean itself; do not close the shared resource from another consumer bean.

### Stop Background Services via Lifecycle Callbacks

If a bean launches its own background loop, provide a stop mechanism. For processes with asynchronous shutdown or ordering requirements across multiple beans, consider SmartLifecycle. Spring delivers stop signals before destruction callbacks during normal context shutdown.

~~~java
@Component
public class QueueWorker implements SmartLifecycle {

    private volatile boolean running;
    private Thread worker;

    @Override
    public synchronized void start() {
        if (running) {
            return;
        }
        running = true;
        worker = new Thread(this::runLoop, "queue-worker");
        worker.start();
    }

    private void runLoop() {
        while (running && !Thread.currentThread().isInterrupted()) {
            // Poll with a finite timeout, process messages, or loop back to check the stop flag.
        }
    }

    @Override
    public synchronized void stop() {
        running = false;
        if (worker != null) {
            worker.interrupt();
            try {
                worker.join(5000);
                if (worker.isAlive()) {
                    throw new IllegalStateException(
                            "Queue worker did not stop within 5 seconds");
                }
            }
            catch (InterruptedException exception) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(
                        "Interrupted while stopping queue worker", exception);
            }
        }
    }

    @Override
    public void stop(Runnable callback) {
        stop();
        callback.run();
    }

    @Override
    public boolean isRunning() {
        return running;
    }

    @Override
    public boolean isAutoStartup() {
        return true;
    }
}
~~~

This example illustrates a simple worker. In production applications, prefer Spring-managed executors over creating raw Threads. If using a dedicated thread, ensure the loop exits promptly on interruption and invoke the stop callback only after the worker has truly stopped.

## Shutdown Waiting on Tasks

When Spring's ApplicationContext closes, lifecycle beans are stopped and destruction callbacks run. If a task is still running, closing can block waiting for the executor to finish tasks according to its configured policy.

Points to check:

- Does the task have a hard deadline, or can it wait indefinitely on the network?
- Does the executor accept new submissions while the context is closing?
- Is the queue holding too many tasks to drain before shutdown?
- Do tasks respond to interruption?
- Do @PreDestroy callbacks perform blocking synchronous I/O?
- Was a dependent bean closed before the last task finished using it?

Setting waitForTasksToCompleteOnShutdown=true alone does not guarantee fast shutdown. It can force the executor to drain the entire queue. Set bounded queue capacities, task timeouts, and await-termination limits aligned with acceptable shutdown durations.

Never use System.exit(0) to mask an unclosed executor or resource. It forces JVM shutdown without fixing what kept threads stuck; active workers may be killed mid-work. Let the runner finish per its mode, close the ApplicationContext, and return the proper exit code.

## Capture Thread Dumps to Locate Where Execution Is Waiting

A thread dump snapshots all thread stacks at a point in time. It reveals which thread is reading input, waiting on a Future, blocked on a lock, or waiting on a socket.

### Using jcmd

List running JVMs:

~~~bash
jcmd -l
~~~

Capture a thread dump:

~~~bash
jcmd <pid> Thread.print
~~~

Include lock information:

~~~bash
jcmd <pid> Thread.print -l
~~~

Run this command on the same host as the JVM under a user permitted to access the process. On Windows, jcmd ships with the JDK; inside containers, you need a JDK image or equivalent diagnostic tooling to attach to the JVM.

If jcmd is unavailable, use jstack <pid> or send SIGQUIT/kill -3 on supported OSes. Thread dumps are typically written to the process's STDERR or JVM logs.

### Reading Thread States

| State | Common Meaning | How to Investigate |
| --- | --- | --- |
| RUNNABLE | Executing or inside native I/O | Check CPU usage, stack trace, and socket/file calls |
| BLOCKED | Waiting to acquire a monitor lock | Find the thread holding the lock and related call chain |
| WAITING | Waiting indefinitely for a condition | Look for join, Future.get, queue take, or condition wait |
| TIMED_WAITING | Waiting with a timeout | Check sleep, poll, await, or timeout |
| TERMINATED | Thread has finished | Not keeping the JVM alive |

RUNNABLE does not always mean busy CPU; a thread can sit inside a native call waiting on I/O. Always read the full stack trace and thread name rather than judging by state alone.

Thread names narrow down the owner:

| Common Name | Likely Component |
| --- | --- |
| main | App startup, command runner, or synchronous blocking code |
| shell / JLine | Terminal reader or REPL loop |
| shell-job-* | Executor configured with thread name prefix |
| scheduling-* | Scheduler or periodic task |
| pool-* | Executor created by a library or application code |
| http-* / client-* | HTTP client, event loop, or external SDK |
| queue-worker | Application-created message worker |

Capture two or three thread dumps a few seconds apart. If a thread's stack remains frozen, it is likely waiting indefinitely or stuck on one call. If the stack changes while consuming CPU/I/O, the task may simply be progressing slowly rather than deadlocked.

### Example Stack Clues

- Thread in BufferedReader.readLine, Scanner.nextLine, or JLine input: waiting for terminal input.
- Thread in FutureTask.get, CompletableFuture.join, or CountDownLatch.await: waiting on another task or signal.
- Thread in SocketDispatcher.read, SocketInputStream.socketRead0, or HTTP client read: waiting on network I/O.
- Thread in AbstractQueuedSynchronizer or ReentrantLock: waiting on a lock or semaphore.
- Worker in LinkedBlockingQueue.take: idle waiting for new work; normal while the executor stays managed.
- Multiple workers waiting on child Futures in the same pool: suspect thread starvation.

When a deadlock occurs, the thread dump can pinpoint the lock cycle and involved threads. Save the complete dump rather than copying only the top few lines.

## Step-by-Step Diagnostic Workflow

1. Determine whether the application is running REPL or batch mode. Check Spring Shell version, runner properties, and command arguments.
2. Determine whether the command finished. Check final output logs, return timestamp, and exit code.
3. If the command has not returned, capture thread dumps. Inspect the main/shell thread and stacks waiting on input, I/O, Futures, or locks.
4. If the command returned yet the JVM remains alive, list non-daemon threads and identify the owning executor, scheduler, Timer, or client.
5. If stuck during shutdown, inspect executor queues, active tasks, await termination, and @PreDestroy/SmartLifecycle callbacks.
6. Add timeouts to I/O and Futures. Ensure tasks honor cancellation.
7. Close command-owned resources with try-with-resources; let Spring manage shared resource lifecycles.
8. Re-test in a TTY terminal, non-interactive mode, and CI/container to compare.
9. Verify the process terminates naturally and returns the expected exit code; never use System.exit to hide cleanup bugs.

## Regression Test Matrix

| Scenario | How to Test | Expected Result |
| --- | --- | --- |
| REPL with TTY | Start shell and run multiple commands | Shell stays open until user types quit/exit |
| Batch without TTY | Pass command via process arguments | Command completes, process exits |
| Command needing confirmation | Run with and without --yes | Fails clearly without --yes, does not prompt |
| STDIN at EOF | Pipe file or empty input | Command detects EOF and exits or reports error |
| Slow network | Simulate unresponsive server | Timeout triggers within configured limit |
| Background task running | Trigger shutdown | Task finishes or cancels within deadline |
| Executor queue full | Submit more jobs than capacity | Rejects or applies backpressure per policy without unbounded growth |
| Open resources | Run repeatedly and close context | Files/sockets/connections are released |
| Interrupted worker | Send stop while worker polls | Worker observes interrupt and stops |
| CI/container | Run without TTY and check exit code | No prompt wait; stdout/stderr and exit code handled cleanly |

With Spring Shell, you can use ShellTestClient to test commands in interactive or non-interactive modes. Alongside command tests, add an integration test launching the executable JAR as a subprocess with a timeout and asserting the process exit code. Direct method tests cannot catch non-daemon threads left running after a command returns.

## Common Mistakes

| Wrong Fix | Why It Fails | Proper Fix |
| --- | --- | --- |
| Always enabling interactive runner in CI jobs | Shell may wait for next command or prompt | Select non-interactive mode for your version |
| Using ConfirmationInput in batch | No human operator is present to answer | Require --yes option or refuse execution |
| Calling Scanner.nextLine without checking EOF | May hang or mishandle empty input | Check for EOF and return a helpful error |
| Keeping Docker STDIN open needlessly | Process may continue waiting for input | Drop -i when not reading STDIN |
| Calling unbounded join/get | Command has no wait deadline | Apply timeout, cancel, and handle interrupts |
| Creating Executors without shutdown | Non-daemon workers keep JVM alive | Use Spring-managed executors or shut down in finally |
| Spawning Timer/thread inside a command | Thread outlives the command | Move lifecycle into a bean or terminate properly |
| Making threads daemon to force JVM exit | Tasks may be killed mid-flight | Shut down executors and resources cleanly |
| Swallowing InterruptedException | Task ignores shutdown signals | Restore interrupt status and exit |
| Waiting on child tasks in the same saturated pool | Workers wait on each other while child tasks starve | Use composition or a dedicated pool |
| Closing shared DataSource in a command | Subsequent commands lose connections | Let the container manage shared resources |
| Setting timeout only at command level | Underlying I/O may still pin the thread | Set timeouts on HTTP/JDBC/socket clients |
| Calling System.exit to terminate | Masks lifecycle bugs and complicates testing | Close context, stop executors, and return proper exit code |

## Checklist When a Command Appears to Hang

- [ ] Determined whether the process is in interactive or non-interactive mode.
- [ ] Checked TTY availability and whether STDIN is held open.
- [ ] No prompt/ConfirmationInput/TerminalUI blocks the batch path.
- [ ] Checked EOF handling on input streams.
- [ ] HTTP, JDBC, socket, and child process calls all configure timeouts.
- [ ] Future.get/join calls specify bounded timeouts.
- [ ] Executors and schedulers are Spring-managed or explicitly shut down.
- [ ] Tasks handle InterruptedException properly.
- [ ] Command-opened resources are closed via try-with-resources.
- [ ] Shared resources have proper lifecycle callbacks.
- [ ] Captured thread dumps when hangs persist.
- [ ] Batch process exits naturally with the expected exit code.

A Spring Shell process should stay alive only while work or an interactive session remains active. Once a batch command finishes, all background tasks and resources must have a clean termination path. Separating input waits, I/O waits, live workers, and shutdown waits pinpoints the true cause instead of blindly switching runners or forcing JVM termination.

## References

- [Execution – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/execution.html)
- [Shell Context – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/appendices/techintro/shellcontext.html)
- [Confirmation component – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/components/ui/confirmation.html)
- [Execution – Spring Shell 4.0.4](https://docs.spring.io/spring-shell/reference/execution.html)
- [TerminalUI – Spring Shell 4.0.2](https://docs.spring.io/spring-shell/reference/tui/intro/terminalui.html)
- [Task Execution and Scheduling – Spring Framework](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Customizing the Nature of a Bean – Spring Framework](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html)
- [ExecutorConfigurationSupport API – Spring Framework 6.2](https://docs.spring.io/spring-framework/docs/6.2.1/javadoc-api/org/springframework/scheduling/concurrent/ExecutorConfigurationSupport.html)
- [Thread API – Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html)
- [Runtime API – Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Runtime.html)
- [JDK Diagnostic Tools and jcmd – Java SE 21](https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html)