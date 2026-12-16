# Thread Dumps, Heap Dumps, and Diagnosing Hung Tests

When a test does not finish, simply increasing the timeout or re-running usually does not reveal the root cause. The process may be waiting on a lock, out of threads in a pool, waiting for a database connection, stuck in a deadlock, blocked on I/O, or still running while constantly performing GC. To find the cause, evidence must be collected while the symptom is still occurring.

In Java applications, a **thread dump** records the state and stack trace of threads at a single point in time. It helps identify whether threads are running, waiting on a monitor, waiting on a condition, waiting on a socket, or deadlocked. A **heap dump** records objects on the Java heap along with their reference relationships. It is useful when suspecting memory leaks, unexpected object retention, or memory exhaustion making tests slow or hang.

These two dump types answer different sets of questions. A thread dump is typically the first step when a test hangs for unknown reasons. A heap dump should be captured when there are signs of memory issues or when you need to inspect which objects are being retained. Both can contain sensitive data and impose significant load on the process, so choose the right process, right timing, and controlled storage.

## 1. Identifying Hung Test Symptoms Correctly

A "hung" test can manifest in several ways:

- The test method does not finish even though no assertions remain to run.
- The test is waiting on an HTTP response, database query, or message.
- A thread is in the `BLOCKED` state waiting for a monitor lock.
- A thread is in `WAITING` or `TIMED_WAITING` for a condition, future, queue, or sleep.
- A thread pool has run out of workers so new tasks cannot execute.
- The JVM runs garbage collection continuously, with high CPU but very low test progress.
- The process uses little CPU while holding workers, sockets, browsers, or database connections.
- The test method finished, but the JVM does not exit due to remaining non-daemon threads or shutdown hooks.
- The build runner waits on a forked test JVM or worker process that has not exited.

Distinguish between **unfinished test method**, **unfinished test runner**, and **non-exiting JVM**. They can have different causes. For example, all tests may pass, yet an un-shutdown executor keeps the JVM alive indefinitely; a thread dump in that case typically shows worker threads waiting on a queue.

### 1.1. Identifying the Process to Investigate

A single build command can spawn multiple processes:

- Maven/Gradle process orchestrating the build.
- Forked JVM running JUnit.
- One or more Gradle test workers.
- Browser drivers, browser processes, or auxiliary services.
- Application test server JVM.

A thread dump of the Maven launcher does not necessarily contain the threads running tests. A heap dump of the Gradle daemon likewise does not reflect the test worker's heap. Before capturing dumps, verify the process ID (PID), command line, working directory, and parent-child relationships.

On a machine with a JDK:

```bash
jcmd -l
```

This command lists the JVMs that diagnostic tools can attach to. On Windows PowerShell, you can combine it with:

```powershell
Get-CimInstance Win32_Process |
  Where-Object { $_.Name -match 'java|javaw' } |
  Select-Object ProcessId, ParentProcessId, Name, CommandLine
```

On Linux:

```bash
ps -eo pid,ppid,etime,%cpu,%mem,args | grep '[j]ava'
```

Do not pick a PID based solely on the name `java`. Match the command line against the test class, module, worker number, or build directory to avoid dumping the wrong JVM.

## 2. What Is a Thread Dump?

A thread dump is a snapshot of a JVM's threads at a moment in time, typically containing:

- Thread names and IDs.
- Thread states at capture time.
- Stack traces, i.e., active call chains.
- Monitor locks held or awaited by each thread.
- Synchronizer/ownable synchronizer details if supported by the tool.
- Deadlock indicators detected by the JVM.

A thread dump is not a complete historical log. A single dump shows state at only one instant. If a thread is waiting on a condition, one dump alone may not reveal how long it has been waiting or whether it is making progress between snapshots.

### 2.1. Common Thread States

| State | Meaning in Java | What to Check |
|---|---|---|
| RUNNABLE | Thread is running or ready to run; may be performing native I/O | CPU, repeated stack frames, syscalls, and progress |
| BLOCKED | Waiting to acquire an intrinsic monitor lock | Which thread holds the lock, and where the lock is held |
| WAITING | Waiting indefinitely for a condition or signal | Who will notify/unpark, which task must complete |
| TIMED_WAITING | Waiting with a timeout, e.g., sleep, timed wait, or park | Deadline, retry/backoff, and termination condition |
| TERMINATED | Thread has finished; typically no longer appears in current dumps | Task outcome and thread lifecycle |

`RUNNABLE` does not guarantee CPU consumption. A thread may sit inside a native call or wait on I/O while the JVM still reports `RUNNABLE`. Read the stack trace and cross-check CPU/process metrics.

`WAITING` is not automatically an error either. Thread pool workers awaiting new tasks, schedulers awaiting timers, or test frameworks awaiting events can be normal behavior. A problem exists when the thread supposed to wake it up is dead, the condition can never happen, or deadlines have been exceeded.

### 2.2. Reading Stack Traces Top-Down

Stack traces are typically read from the top frame (where the thread is paused) down through callers. Look for frames in:

- `java.util.concurrent`: `Future.get`, `CountDownLatch.await`, `CompletableFuture`, executors, and queues.
- `java.lang.Object`: `wait`, `monitorenter`, or `synchronized` blocks.
- JDBC/connection pools: acquiring connections, waiting on queries, or waiting on locks.
- HTTP clients/sockets: waiting on response, connect, or read.
- Selenium/Playwright bridges: waiting on browser commands or driver responses.
- JUnit/TestNG: lifecycle callbacks, extensions, test execution, or teardown.
- Application code: services, repositories, fixtures, cleanup, and retry wrappers.

Do not stop at library frames. Follow the lower frames to find the test method or application component that initiated the waiting call. Thread names also provide context such as `pool-3-thread-1`, `ForkJoinPool`, `http-nio`, `Test worker`, or custom executor names.

## 3. Collecting Thread Dumps

### 3.1. Using jcmd

`jcmd` is typically the preferred JDK tool for sending diagnostic commands to a running JVM:

```bash
jcmd PID Thread.print -l
```

Replace `PID` with the verified process ID. Depending on the JDK and permissions, output prints to the terminal. Redirect output to a file:

```bash
jcmd PID Thread.print -l > thread-dump-01.txt
```

In PowerShell:

```powershell
jcmd PID Thread.print -l |
  Out-File -Encoding utf8 thread-dump-01.txt
```

Run the command from an account permitted to attach to the JVM. Different JDK/JRE users, container boundaries, or OS permissions can cause attach failures. If attach fails, check the user running the JVM, JDK version, namespaces/containers, and any flags disabling attach.

### 3.2. Using jstack

`jstack` can also capture JVM thread stacks:

```bash
jstack -l PID > thread-dump.txt
```

Depending on the environment, `jstack` may fail to attach or be constrained by runtime versions. Use a tool compatible with the running JDK and record the tool version in evidence.

### 3.3. Using kill -3 on Linux/Unix

On Linux/Unix, send a `SIGQUIT` signal to the JVM:

```bash
kill -3 PID
```

For HotSpot JVMs, this signal generally instructs the JVM to print a thread dump to standard error or wherever JVM logging is configured. It does not kill the process. However, output location depends on how the process was launched and how logs are redirected. Check console logs, container logs, or the corresponding stderr file.

Do not rely on this command reflexively across all operating systems. On Windows, use `jcmd`/`jstack` or platform-supported dump mechanisms.

### 3.4. Capturing Multiple Snapshots Instead of Just One

A single thread dump is an instantaneous snapshot. When a test hangs, take 3 dumps spaced slightly apart—for example, 5–10 seconds—if circumstances and overhead allow:

```bash
jcmd PID Thread.print -l > thread-dump-01.txt
```

Wait an appropriate observation interval and run again:

```bash
jcmd PID Thread.print -l > thread-dump-02.txt
jcmd PID Thread.print -l > thread-dump-03.txt
```

Compare the dumps:

- Do thread stacks change?
- Do threads change states?
- Does the thread count keep growing?
- Does the same lock owner hold the lock across every dump?
- Are thread pool tasks making progress?
- Are multiple threads blocked on the same dependency?

If stacks and states remain unchanged across multiple snapshots, that is a strong indicator of lack of progress, though wait conditions and timeouts still need checking. Some valid operations wait legitimately for a while, such as a test waiting for a service to start.

## 4. Analyzing Deadlocks and Lock Contention

A deadlock occurs when two or more threads hold resources needed by each other, creating a circular wait that cannot break itself.

```mermaid
flowchart LR
    A[Thread A holds Lock 1] --> B[Thread A waits for Lock 2]
    C[Thread B holds Lock 2] --> D[Thread B waits for Lock 1]
    B --> C
    D --> A
```

In a thread dump, you may see Thread A waiting on a monitor owned by Thread B while Thread B waits on a monitor owned by Thread A. HotSpot may print a `Found one Java-level deadlock` section along with lock and thread details.

### 4.1. Deadlock Inspection Procedure

1. Look for a deadlock summary at the end of the dump if present.
2. Record thread names and monitor/lock identities.
3. Identify which thread owns the lock and which threads are waiting for it.
4. Trace stacks down to `synchronized` blocks or lock acquisition code.
5. Inspect lock acquisition order across code paths.
6. Cross-check subsequent dumps to confirm the wait relationship persists.
7. Correlate with the test methods, fixtures, or services spawning the two flows.

Even if the JVM reports no deadlock, prolonged lock contention or deadlocks over native/distributed locks not tracked by the JVM may still exist. Check database locks, file locks, distributed locks, semaphores, and separate connection pools.

### 4.2. Lock Contention Is Not Necessarily a Deadlock

Multiple threads may wait on the same lock yet eventually proceed when the owner releases it. This is contention. If a critical section is too long—such as holding a lock during network calls or I/O—wait times can push tests past timeouts.

Look for:

- One lock owner appearing across multiple dumps.
- Multiple `BLOCKED` threads waiting on the same monitor.
- The owner's stack sitting inside a query, network call, or sleep.
- Waiting thread counts rising with concurrency.
- Test durations spiking when running with more workers.

Remedies include shortening critical sections, avoiding slow dependency calls while holding locks, reducing shared mutable state, or choosing appropriate concurrency primitives.

## 5. Common Thread Dump Patterns in Hung Tests

### 5.1. Uncompleted Future.get or CountDownLatch.await

A test thread may wait on an asynchronous task:

```java
Future<Result> future = executor.submit(this::runOperation);
Result result = future.get();
```

If the task does not run because the executor ran out of threads, or if the task waits for a resource held by the test thread itself, `Future.get` can wait forever if no timeout is given. In dumps, the test thread typically sits in `FutureTask.get`/`LockSupport.park`, while worker threads may be blocked on databases, locks, or HTTP calls.

Check:

- Was the task actually submitted?
- Does the executor still have active workers?
- Is a task waiting on another task submitted to the same small pool?
- Does the `Future` have a timeout and cancellation policy?
- Was an exception swallowed in the worker, preventing a latch from counting down?

### 5.2. Thread Pool Starvation

Thread pool starvation occurs when all workers are occupied with waiting tasks, preventing the tasks needed to unblock them from ever running.

For example, a pool has two threads. Two parent tasks both wait on child tasks submitted to the same pool. Because no free worker remains, child tasks cannot start; parent tasks never receive results.

Remedies:

- Avoid blocking waits inside the same small pool if child tasks depend on that pool.
- Separate executors for different categories of work.
- Use asynchronous composition instead of blocking where appropriate.
- Set timeouts and monitor queue lengths/active counts.
- Do not blindly increase pool size if downstream dependencies are already overloaded.

### 5.3. Waiting on Database Connections

Threads may be waiting to acquire connections from a pool. In dumps, stacks typically pass through the connection pool implementation down to repository/service code.

Cross-check with metrics:

- Active, idle, and pending connections.
- Connection acquisition timeouts.
- Transactions staying open too long.
- Connections held while making remote service calls.
- Tests failing to close connections/result sets/transactions.

If all connections are held by threads waiting on other operations, the pool can be exhausted. Inspect both thread owners and transactions; merely increasing pool size can overload the database further.

### 5.4. Waiting on HTTP/Sockets or External Dependencies

Stacks may pass through HTTP clients, socket reads, or TLS handshakes. A test may be waiting on an unresponsive server, DNS, proxy, or sandbox service.

Collect additionally:

- Request ID/correlation ID.
- Configured host, endpoint, and timeouts.
- Connect timeout, read timeout, and overall deadline.
- Network traces or server-side logs.
- In-flight request counts and retry counts.

Do not record authorization headers, cookies, tokens, or sensitive bodies into evidence. If payloads are needed, use sanitized test data.

### 5.5. Test Method Finishes but JVM Does Not Exit

Thread dumps may reveal live threads such as:

- Executor workers not shut down.
- Scheduler/timer threads waiting on tasks.
- Unclosed browser driver services.
- Unstopped message consumers or HTTP servers.
- Non-daemon threads created by libraries.
- Shutdown hooks blocked during teardown.

Inspect setup/teardown lifecycles and resource ownership. Shut down executors with `shutdown`, wait boundedly for termination, and use `shutdownNow` when necessary per policy. Close browsers, clients, servers, and listeners in teardown even when assertions fail.

## 6. What Is a Heap Dump?

A heap dump is a snapshot of the object graph on the Java heap at capture time. It typically contains:

- Object classes and instances.
- Shallow size and retained heap computed by analysis tools.
- Reference relationships between objects.
- Thread objects and related metadata.
- GC roots and reference paths keeping objects alive.
- Arrays, collections, maps, caches, and large object graphs.

A heap dump helps answer:

- Which objects consume the most memory?
- Which collections grow without bound?
- Why is an object not being reclaimed by the garbage collector?
- Which caches or static fields retain references?
- Which test fixtures remain alive after tests finish?
- Are too many objects created by test data factories?

A heap dump is not a thread dump and does not fully describe native memory, off-heap direct buffers, metaspace, thread stacks, or every historical allocation. It shows objects retained at snapshot time, not automatically when they were allocated. To understand allocations over time, Java Flight Recorder (JFR), profilers, or allocation tracing may be needed.

## 7. When Should You Capture a Heap Dump?

Heap dumps are useful when there is evidence of memory issues:

- The JVM throws `OutOfMemoryError: Java heap space`.
- Heap usage rises steadily after every test suite.
- Full GCs occur frequently yet post-GC heap remains high.
- Tests become unusually slow accompanied by long GC pauses.
- Object/collection counts grow with the number of test runs.
- Fixtures, static caches, or listeners hold objects past teardown.
- Retained objects and GC roots need identification.

Do not capture heap dumps by default for every test timeout. Heap dumps can be as large as a substantial portion of the heap, require free disk space, and cause significant pauses. When a test is simply waiting on a lock or socket, a thread dump usually provides more direct evidence.

### 7.1. Distinguishing Heap Pressure from CPU or I/O Bottlenecks

| Symptom | Hypothesis | Next Evidence |
|---|---|---|
| Post-GC heap grows across runs | Objects are retained or workload increased | Heap dumps at comparison intervals |
| Frequent Full GCs, high CPU | Allocation pressure or heap too small | GC logs, JFR, heap occupancy |
| Low CPU, threads WAITING/BLOCKED | Waiting on locks, futures, or I/O | Multiple thread dumps |
| High RSS but low Java heap | Native memory, direct buffers, thread stacks, or libraries | NMT, OS memory maps, direct buffer metrics |
| Thread count rises without dropping | Thread leak or unclosed executors | Thread dumps and thread counts |
| Heap grows during a specific test | Test fixtures/object graphs retaining references | Heap dump and test ID/retained paths |

RSS (resident set size) is not equal to Java heap. Do not conclude a memory leak just because a process uses a lot of RAM; separate heap, metaspace, direct/native memory, thread stacks, and memory-mapped files.

## 8. Collecting Heap Dumps with jcmd

First verify the PID and available disk space. Then:

```bash
jcmd PID GC.heap_info
jcmd PID GC.heap_dump /path/to/test-worker.hprof
```

On Windows, use a valid path for the machine running the JVM:

```powershell
jcmd PID GC.heap_info
jcmd PID GC.heap_dump D:\test-diagnostics\test-worker.hprof
```

`GC.heap_dump` can cause a pause and typically triggers a GC to dump only live objects by default; exact behavior depends on options and JDK. Read the help output for the exact runtime:

```bash
jcmd PID help GC.heap_dump
```

Some JDKs support an `-all` option to include unreachable objects present at dump time. Use only with a specific analytical reason because files can be much larger. Explicitly note whether a dump used live or all mode so analysts interpret its contents accurately.

### 8.1. Using jmap

On JDKs with `jmap`, a dump can be collected with:

```bash
jmap -dump:live,format=b,file=heap-live.hprof PID
```

Depending on the JDK, `live` may trigger a full GC before dumping. Supported commands and options vary by version. Check `jmap -h` on the running JDK first and weigh pause impact before running.

### 8.2. Automatic Dump on OutOfMemoryError

You can configure the JVM to generate a heap dump when `OutOfMemoryError` occurs:

```bash
java -XX:+HeapDumpOnOutOfMemoryError \
     -XX:HeapDumpPath=./diagnostics \
     -jar test-runner.jar
```

For Maven/Gradle, JVM arguments must be passed to the exact forked test process or test worker. Setting options on the JVM launching the build does not mean they automatically apply to child JVMs.

Verify:

- Does the test runner fork processes or run inside a daemon?
- Are JVM arguments passed to the forked test JVM?
- Is the dump path writable with sufficient disk space?
- Can multiple workers OOM simultaneously and overwrite the same filename?
- Can artifact upload still run after the process OOMs?

Use unique filenames containing run ID, worker ID, and timestamp. Ensure enough storage; a heap dump will not be written if the disk is already full.

## 9. Analyzing Heap Dumps

Commonly used tools:

- **Eclipse Memory Analyzer (MAT):** opens HPROF files, shows histograms, dominator trees, retained heap, and paths to GC roots.
- **VisualVM:** inspects heaps/processes and supports several memory analysis workflows.
- **JDK Mission Control (JMC):** analyzes JFR and runtime data; JFR is useful for understanding allocations/GC over time.
- Internal profiler/APM tools capable of ingesting HPROF or linking heap telemetry.

### 9.1. Starting with the Histogram

The histogram shows instance counts and total shallow size by class. Look for classes with abnormal counts:

- Rapidly growing `byte[]`, `char[]`, or `String`.
- `HashMap`, `ArrayList`, queues, or caches with excessive entries.
- Domain objects such as `Order`, `User`, `TestFixture`, or `Response`.
- Framework classes holding listeners, callbacks, or test contexts.
- Large buffers, JSON trees, or DOM nodes.

Shallow size is only the size of the object itself. A small object can retain a huge graph. To see true impact, check retained heap and the dominator tree.

### 9.2. Dominator Tree and Retained Heap

The dominator tree groups objects by retention relationships. Object A dominates object B if every path from GC roots to B passes through A. If A and its references are removed, B can also become unreachable.

Retained heap estimates how much heap would be freed if an object and the subgraph retained solely by it were reclaimed. This metric is more useful than shallow size when locating objects holding large collections.

Examples:

- A static map holding 50,000 test fixtures.
- A listener registry retaining references to completed test contexts.
- A `ThreadLocal` keeping worker objects alive after tests finish.
- An unbounded cache holding entire responses.

Do not delete an object merely because it tops the dominator tree. A large cache might be intentional. Inspect ownership, retention policy, bounds, and expected lifecycle.

### 9.3. Paths to GC Roots

When selecting a suspect object, inspect reference paths from the object to GC roots. Common roots include:

- Class static fields.
- Local references on live thread stacks.
- JNI/global references.
- Active threads or classloaders.
- References held by the framework/runtime.

Example retention path:

```text
GC Root
  -> static TestRegistry
  -> Map entries
  -> TestExecutionContext
  -> large response body
  -> byte[]
```

This path suggests the registry fails to remove contexts after tests complete. Verify lifecycle and ownership before fixing. If an object is held by a thread stack, check whether that thread is hung or still running past teardown.

## 10. Distinguishing Heap Leaks, Allocation Pressure, and Native Memory

A **memory leak** consists of objects no longer needed by business logic that remain reachable so GC cannot reclaim them. **Allocation pressure** occurs when the application creates objects rapidly—potentially legitimately, yet forcing frequent GC. **Native memory growth** occurs outside the Java heap, such as direct buffers, native libraries, thread stacks, or metaspace.

| Phenomenon | How to Recognize | Appropriate Tools |
|---|---|---|
| Retained objects | Post-GC heap rises across runs; abnormal retained paths | Heap dump, MAT |
| High allocation rate | Frequent allocations and GCs despite stable live set | JFR, GC logs, profiler |
| Growing Metaspace | Classes/classloaders increase or fail to unload | `jcmd VM.classloader_stats`, NMT |
| Growing Direct Buffers | Heap is low while direct memory/RSS is high | `BufferPoolMXBean`, NMT |
| Growing Thread Stacks | Thread count grows, native memory grows | Thread dumps, OS process metrics |
| Native Library Leak | RSS increases without heap growth explaining it | NMT, native profilers, OS tools |

If the JVM started with Native Memory Tracking (NMT), you can query:

```bash
jcmd PID VM.native_memory summary
```

NMT must be enabled at JVM startup, for example via `-XX:NativeMemoryTracking=summary` or `detail`. It cannot be enabled retroactively on a running process. NMT adds overhead and does not track every type of native allocation made by external libraries.

## 11. Combining Thread Dumps, Heap Dumps, and GC Logs

A single dump type is often insufficient to explain the entire symptom. Align them along a shared timeline:

| Evidence | Question Answered |
|---|---|
| Thread dump | Which threads are running/waiting and at which stack frames? |
| Heap dump | Which objects are retained and who holds the references? |
| GC log | When did GCs happen, how long were pauses, and what was heap before/after GC? |
| JFR | How did allocations, lock contention, thread scheduling, and runtime events unfold? |
| OS/process metrics | How did CPU, RSS, disk, network, and thread counts change? |
| Test report | Which test was running, which attempt, and what was the last assertion? |
| Application/service log | Which requests were waiting, correlation IDs, and dependency statuses? |

Example: a test hangs with high CPU, repeated Full GCs, and steadily growing post-GC heap. Thread dumps show the test worker still creating objects inside a retry loop. The heap dump shows retry history keeping entire response bodies in a static list. Combining the evidence points to unbounded diagnostic data accumulation rather than a deadlock.

Another example: stable heap, low CPU, multiple threads `WAITING` in `Future.get`, and no progress in the worker pool. Here a heap dump may be unnecessary; investigate task dependencies and executor starvation.

## 12. Collecting Dumps from Test Workers in Maven and Gradle

### 12.1. Maven Surefire/Failsafe

Maven can run tests in forked JVMs. When a test hangs, locate the PID of the forked JVM rather than defaulting to the Maven PID.

Fork configuration properties can help retain processes and distinguish workers:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <forkCount>2</forkCount>
        <reuseForks>true</reuseForks>
    </configuration>
</plugin>
```

This is an illustrative configuration for two forks. During investigation, record PIDs and the fork-to-test-class mapping. `reuseForks` affects JVM lifecycles and whether a worker runs multiple test classes. Do not alter concurrency settings while capturing evidence if doing so makes the symptom disappear.

### 12.2. Gradle Test Workers

Gradle typically uses separate worker processes for the `Test` task. Inspect the process tree to find the `Gradle Test Executor` and its PID. Thread dumps must be taken from the test worker holding the hung test.

JVM arguments for test workers must be placed in the `Test` task configuration, for example:

```groovy
tasks.withType(Test).configureEach {
    jvmArgs(
        '-XX:+HeapDumpOnOutOfMemoryError',
        '-XX:HeapDumpPath=build/diagnostics'
    )
}
```

In real projects, use separate directories per worker/run to avoid filename collisions. Verify the task applied the configuration and the worker process actually received the JVM arguments.

### 12.3. Keeping Processes Alive When Investigation Is Needed

If CI automatically kills processes after a timeout, configure a diagnostic step before termination:

1. When a test exceeds a threshold, mark the execution as hung.
2. Collect process metadata and multiple thread dumps.
3. If memory is suspected, collect heap info/GC logs before deciding on a heap dump.
4. Upload evidence tagged with run/worker ID.
5. After collection finishes or the deadline expires, terminate the process and clean up.

Do not leave processes hanging indefinitely just to hold evidence. Enforce a total collection timeout and log any errors if dump commands fail.

## 13. Procedure for Diagnosing a Hung Test

1. **Record symptoms.** Test ID, start time, expected timeout, elapsed wait time, and CI status.
2. **Identify the process.** Locate the exact test JVM/worker PID and command line.
3. **Collect baseline metrics.** CPU, RSS, heap usage, GC activity, thread count, and recent logs.
4. **Capture the first thread dump.** Use `jcmd PID Thread.print -l` or an equivalent tool.
5. **Capture additional dumps.** Take more snapshots a few seconds apart to check if threads are progressing.
6. **Classify thread states.** `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING`, deadlock, or non-exiting JVM.
7. **Cross-check dependencies.** Database pools, HTTP, browsers, message brokers, executors, and locks.
8. **Inspect memory.** Review heap/GC; capture a heap dump only when signs of memory pressure or abnormal retention appear.
9. **Analyze the object graph.** Histogram, dominator tree, retained heap, and paths to GC roots.
10. **Align the timeline.** Link dumps with test reports, logs, JFR, and process metrics.
11. **Propose a supported cause.** Distinguish verified causes from hypotheses.
12. **Write a regression test.** After fixing, verify the test finishes, resources are released, and the issue does not recur.

## 14. Scenario-Based Investigation Examples

### 14.1. Test Waits Indefinitely at Future.get

**Symptom:** An integration test starts but never returns a result. CPU is low.

**Evidence:** Thread dumps show the JUnit test thread in `FutureTask.get`. Two worker threads in the executor are both waiting on a latch. Logs reveal the callback meant to count down the latch was skipped when a dependency returned an error.

**Resolution:** Ensure all success/failure branches complete the future or latch; use meaningful timeouts; propagate exceptions to the test thread; add tests for failure paths. Do not increase timeouts merely to mask missed callbacks.

### 14.2. Multiple Threads BLOCKED on One Monitor

**Symptom:** The suite runs fast with one worker but hangs when concurrency increases.

**Evidence:** Multiple test workers are `BLOCKED` on the same monitor; one thread holds the lock while calling an external service. Subsequent dumps show the owner and stack unchanged.

**Resolution:** Move network calls out of critical sections, isolate state per test, or use safe concurrency structures. Add a stress test with barriers to reproduce contention.

### 14.3. Heap Grows After Every Test Class

**Symptom:** Early tests run fine; later, workers slow down, Full GCs run frequently, or OOM occurs.

**Evidence:** GC logs show live post-GC heap growing across runs. MAT analysis of the heap dump shows a static registry retaining test contexts and response payloads from completed classes.

**Resolution:** Clear registry entries during teardown, bound retention, stop storing large responses in global history; add a test running repeatedly across multiple classes and monitor the heap trend.

### 14.4. Test Passes but JVM Does Not Exit

**Symptom:** The report marks all tests passed, yet Maven/Gradle keeps waiting.

**Evidence:** Thread dumps show non-daemon schedulers and executor workers waiting on queues; they were created in setup without shutdown.

**Resolution:** Manage executors within the fixture lifecycle, shut them down in teardown, await termination with a timeout, and verify the process exits after tests.

### 14.5. Low Heap Yet Process Uses High RAM

**Symptom:** Java heap usage is low, yet the container approaches its memory limit.

**Evidence:** High RSS, high thread counts, or rising direct buffers/native allocations; heap dumps do not account for the RAM usage.

**Resolution:** Inspect NMT if enabled, direct buffer pools, thread stacks, native libraries, memory mappings, and container limits. Do not merely raise `-Xmx`, as a larger heap can push total RSS over the limit even faster.

## 15. Evidence Quality and Safety

Thread dumps can expose thread names, internal class/method names, URLs, or identifiers embedded in thread names and stacks. Heap dumps are even more sensitive because they can directly contain:

- Usernames, emails, or test data.
- Request/response bodies and cache contents.
- SQL parameters, URLs, or internal paths.
- Sessions, tokens, or secrets if kept in memory by the application.
- Customer data inside the object graph.

Heap dumps are especially sensitive because object contents may be recoverable. Never attach raw dumps to public tickets or widely accessible artifacts.

### 15.1. Storage Rules

- Save in a dedicated diagnostic directory scoped by test run and worker.
- Restrict access permissions to the investigating group.
- Encrypt in transit and at rest where supported by the platform.
- Set short retention with explicit deletion deadlines.
- Never write dumps into the repository or commit them to Git.
- Never include personal data in filenames.
- Record size, checksum, timestamp, PID, and JDK version.
- If external sharing is necessary, use a version processed through security procedures; never manually edit a dump and present it as the original.

### 15.2. Avoid Letting Diagnostics Overly Disturb the Symptom

Capturing dumps can trigger pauses, GCs, I/O, and disk growth. Follow this priority order:

1. Collect metadata/process metrics and logs.
2. Collect thread dumps (typically lighter than heap dumps).
3. Inspect heap info and GC behavior.
4. Capture a heap dump only if the question requires analyzing object retention or OOM.

If the process is nearly out of disk or memory, taking a heap dump can worsen the situation or fail partway through. Record why capture was skipped rather than continuing to add load.

## 16. Checklist Before, During, and After Capturing Dumps

**Before Capturing**

- [ ] Identified test ID, Test Run ID, worker, and hang start time.
- [ ] Identified the exact PID of the forked test JVM or test worker.
- [ ] Recorded JDK/JVM version, command line, and OS.
- [ ] Verified attach permissions and free disk space.
- [ ] Recorded initial CPU, RSS, heap, GC, and thread count.
- [ ] Determined where dumps will be stored and who has access.

**Thread Dumps**

- [ ] Collected at least one timestamped thread dump.
- [ ] Where appropriate, collected multiple dumps spaced a few seconds apart.
- [ ] Reviewed thread states, stack traces, lock owners, and deadlock summaries.
- [ ] Checked executors, `Future`s, database pools, HTTP/sockets, and teardown.
- [ ] Distinguished legitimate waiting threads from threads making no progress.

**Heap Dumps and Memory**

- [ ] Verified signs of memory pressure/retention before taking a heap dump.
- [ ] Considered pause impact, full GC, file size, and impact on the test.
- [ ] Recorded live/all mode, JDK version, and dump timestamp.
- [ ] Inspected histogram, dominator tree, retained heap, and GC roots.
- [ ] Distinguished heap from native memory, metaspace, direct buffers, and thread stacks.

**After Capturing**

- [ ] Evidence is linked to run, worker, PID, and test execution.
- [ ] Checksum/size/timestamp and dump command logs are recorded.
- [ ] Dumps are stored in a restricted-access location with retention limits.
- [ ] Timeline is cross-checked with GC logs, JFR, application logs, and test reports.
- [ ] Conclusions distinguish verified causes from hypotheses.
- [ ] A regression test or post-fix verification step exists.

## 17. Diagnostic Reporting Workflow

A concise yet traceable report should include:

| Field | Content |
|---|---|
| Test Run ID | CI run identifier |
| Test Execution ID | Hung test method/invocation |
| Worker/PID | Worker and dumped process |
| Environment | OS, container, JDK, heap settings |
| Symptom | Hung test method, non-exiting JVM, high CPU, or OOM |
| Timeline | Start time, timeout, timestamps of each dump |
| Thread evidence | Thread name/state, stack frames, and lock owner |
| Memory evidence | Heap usage, GC trend, dump size, and retained paths |
| Other evidence | GC logs, JFR, service logs, database metrics |
| Finding | Verified cause and supporting evidence |
| Hypothesis | Unverified hypothesis and how to test it |
| Follow-up | Fix, owner, regression test, and closure criteria |

Example of a strong conclusion: "Test `OrderRepositoryTest#locksDuringCleanup` exceeded its deadline. Three thread dumps spaced 5 seconds apart all show two workers `BLOCKED` on the same monitor; the owner holds the lock while awaiting an HTTP response. Post-GC heap is stable, so there is no evidence of a memory leak. Move the network call out of the critical section and add a parallel concurrency test."

Such a conclusion states what was observed, the supporting evidence, and what remains unproven. Avoid writing "JVM hung due to memory leak" based solely on one thread dump or high RSS alone.

Effective hung-test diagnosis starts by identifying the right process and taking timestamped thread dumps. Comparing multiple snapshots reveals deadlocks, lock contention, thread pool starvation, and dependency waits. When heap pressure or object retention appears, heap dumps alongside GC logs/JFR reveal the object graph and reference paths to GC roots. Tie all evidence to Test Run, worker, PID, and test execution, and restrict access since dumps can contain sensitive data. After fixing, verify with regression tests and check lifecycles so processes exit cleanly.
