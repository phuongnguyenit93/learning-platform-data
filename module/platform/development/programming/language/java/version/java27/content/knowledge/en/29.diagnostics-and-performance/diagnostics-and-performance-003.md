# `jcmd`, Thread Dumps, and Analyzing Blocked Tasks in Java 27

In the **Diagnostics and Performance** chapter, a Java application may still be running with low CPU and plenty of heap space, yet APIs respond very slowly or fail to respond at all. Causes can include **lock contention**, **deadlocks**, tasks waiting on a connection pool, an executor with no free workers, prolonged network I/O, or an unending CPU loop.

Java 27 provides supported diagnostic tools for gathering evidence from a running JVM, notably **`jcmd`** and **thread dumps**. A thread dump shows what threads are doing at the time of observation, which call stacks are executing or waiting, and details on monitors and synchronizers. It is valuable for **narrowing down root causes**, though it **does not by itself explain the entire application**.

This lesson focuses on using `jcmd` and thread dumps on **HotSpot/OpenJDK Java 27**, covering both **platform threads** and **virtual threads**. The goal is to distinguish `BLOCKED`, `WAITING`, `TIMED_WAITING`, and `RUNNABLE` states; trace **waiter — resource — owner** relationships; investigate executor/JDBC/I/O bottlenecks; and verify findings using multiple snapshots, Java Flight Recorder (JFR), and metrics.

> **Investigation principle:** collect evidence before changing configuration, use tools within authorized operational boundaries, and avoid outdated guides that rely solely on `jstack` or treat every `WAITING` thread as an error. In Java 27, virtual-thread diagnostic tools have different observation scope than traditional thread dumps.

## 1. When Do You Need a Thread Dump?

A thread dump is especially useful when an application:

- Fails to complete requests even though the process is still alive.
- Shows elevated p95/p99 latency that CPU or heap metrics do not explain.
- Logs "waiting for connection", "task timed out", or "thread pool exhausted".
- Has too many threads waiting on the same lock or resource.
- Hangs during shutdown because tasks or executors do not terminate.
- Consumes high CPU due to one or more threads spinning in a loop.
- Runs many virtual threads suspected of waiting on resources or falling behind in scheduling.

**Do not look at a single metric and jump to conclusions.** For example, low CPU alongside growing pending requests can appear when many tasks wait on a database; high CPU may be legitimate computation, GC, or a buggy loop; and `WAITING` can be the normal state of an idle worker.

### 1.1. The foundational triad of evidence

```text
                Application symptoms
              latency / timeout / errors
                        |
          +-------------+-------------+
          |             |             |
          v             v             v
     Thread dumps   JVM/JFR data   Resource metrics
     stack + locks   timeline       DB pool, queue,
                                   network, CPU, GC
          |             |             |
          +-------------+-------------+
                        v
               Root-cause hypothesis
                        |
                        v
             Reproduce and verify
```

Thread dumps answer **where tasks are waiting**; metrics and tracing answer **how long they wait, how many requests are affected, and which resource is exhausted**. The two layers of information complement each other.

## 2. What Is `jcmd` and How Is It Used?

`jcmd` ships with the JDK and sends **diagnostic commands** to a running JVM. It can print thread stacks, capture JFR recordings, inspect JVM parameters, compiler state, or GC details.

Basic syntax:

```text
jcmd -l
jcmd <pid> help
jcmd <pid> help Thread.print
jcmd <pid> help Thread.dump_to_file
```

Here `<pid>` is the process ID of the **target JVM**, not the PID of a single thread. If multiple Java processes exist, identify the exact application and environment before attaching.

**Key operational requirements:**

1. The tool must run where it can access the target JVM; typically on the same host with matching user/group permissions.
2. Inside containers, PID namespaces can prevent `jcmd -l` from showing the target process; determine the PID from the proper namespace/container.
3. The attach mechanism may be disabled or blocked by security policy.
4. Diagnostic command names and options depend on the JVM/version. Run `jcmd <pid> help` against the **running** JVM rather than relying solely on documentation from another JDK.
5. Output may contain class names, file paths, thread names, or sensitive data. Share only with authorized personnel and retain according to policy.

Do not run commands against all JVMs using PID `0` just to "poke around"; select a specific process, especially in shared environments.

### 2.1. Finding the right process

```text
jcmd -l
```

Illustrative output example:

```text
18452 com.example.orders.Main
18703 org.example.BatchRunner
```

Pick the exact PID of the service under investigation. If the process runs inside a container, a shell outside the container may see a different PID; use container management tools or attach within the appropriate namespace.

### 2.2. Checking a command before taking a dump

```text
jcmd 18452 help Thread.print
jcmd 18452 help Thread.dump_to_file
```

This quickly confirms which options the target JVM supports. On some non-HotSpot JDK vendors, the diagnostic command set may differ.

## 3. Two Important Thread Dump Types in Java 27

In Java 27, distinguish between:

1. **`Thread.print`**: the traditional HotSpot VM thread dump, useful for platform threads and **mounted** virtual threads.
2. **`Thread.dump_to_file`**: a streamlined thread dump that can output plain text or JSON and lists **both platform and virtual threads**, including virtual threads not fully represented in `Thread.print`.

| Characteristic | `Thread.print` | `Thread.dump_to_file` |
| --- | --- | --- |
| Output | `jcmd` console | Plain text or JSON file |
| Platform threads | Yes | Yes |
| Virtual threads | Mounted virtual threads only | Includes virtual threads; suited for large workloads |
| Monitor/lock details | Includes stack and lock info, supports `-l` | Includes thread states and lock info in the new format |
| Deadlock detection | Traditional dump can assist platform-thread deadlock detection | **Does not automatically run deadlock detection** |
| Consistency | Traditional HotSpot VM snapshot-style dump | **Not an atomic/consistent snapshot**; per-thread timestamps |
| Detailed VM/OS info | Richer; may include native/VM details | Omits all object addresses/JNI/heap details of traditional dumps |
| Output size | Depends on printed threads | Can become very large with many virtual threads |

**Do not use `Thread.print` as proof that "only this many virtual threads exist."** Unmounted virtual threads waiting on I/O may not appear as they do in `Thread.dump_to_file`.

### 3.1. Taking a traditional dump

```text
jcmd <pid> Thread.print -l
```

`-l` requests additional information about `java.util.concurrent` locks/ownable synchronizers when supported by the JVM. You can add `-e` for extended thread information:

```text
jcmd <pid> Thread.print -e -l
```

Run the command while the service is experiencing the issue; output is often long. You can save it via shell redirection, taking care not to accidentally overwrite an earlier diagnostic file.

### 3.2. Dumping all threads, including virtual threads

```text
jcmd <pid> Thread.dump_to_file -format=json threads-01.json
```

You can use the default plain text format by **omitting** the format option:

```text
jcmd <pid> Thread.dump_to_file threads-01.txt
```

Per the **Java 27 `jcmd` man page**, valid format values are `plain` or `json` (defaulting to `plain`). Some guides from other versions/sources show `-format=text`; when scripting for Java 27, prefer `plain`/`json` and verify with `help` on the target JVM.

**Watch the file location:** relative paths may be resolved against the working directory of the **target JVM**, not the current directory of the user invoking `jcmd`. In operational environments, specify an absolute path to an authorized writable directory.

### 3.3. Avoid overwriting older dumps by accident

By default `Thread.dump_to_file` does not overwrite an existing file; `-overwrite` is available if truly needed. When investigating changes over time, use sequential numbering or timestamps instead of overwriting.

```text
jcmd <pid> Thread.dump_to_file -format=json /var/tmp/threads-01.json
jcmd <pid> Thread.dump_to_file -format=json /var/tmp/threads-02.json
jcmd <pid> Thread.dump_to_file -format=json /var/tmp/threads-03.json
```

These are **illustrative commands** for Unix-like systems. On Windows or in containers, replace paths with valid writable paths.

## 4. A Thread Dump Is Not a Complete Conclusion

A thread dump is an **observational sample**. A thread waiting at the instant of capture may resume immediately afterward. Conversely, a long-stuck task may show the same stack across multiple samples.

For `Thread.dump_to_file`, the Java 27 documentation notes that the dump **does not pause the entire JVM to capture a single consistent snapshot**. Each thread carries a timestamp, so threads may be observed at slightly different instants. This is especially important before inferring a **lock ownership cycle** from a single file.

### 4.1. Multi-snapshot workflow

```text
T0: Confirm symptoms and save metrics.
T1: Thread dump #1.
T2: Thread dump #2 after an appropriate interval.
T3: Thread dump #3 if symptoms persist.
T4: Correlate stacks, states, lock owners, queues, and pool metrics.
```

The interval between samples depends on the incident: a few seconds for hung requests, longer for rare timeouts. There is no single fixed interval valid for all applications. The goal is to distinguish **brief legitimate waits** from **abnormally prolonged waits**.

When investigating a transient issue that may disappear quickly, capture low-impact evidence first and record timestamps/correlation IDs before intervening.

## 5. Reading the Header of a Platform Thread

An illustrative traditional thread dump snippet:

```text
"order-worker-7" #53 daemon prio=5 ...
   java.lang.Thread.State: BLOCKED (on object monitor)
        at com.example.orders.Inventory.reserve(Inventory.java:84)
        - waiting to lock <0x000000071234abcd> (a java.lang.Object)
        at com.example.orders.OrderService.place(OrderService.java:121)
```

Depending on JDK and options, the header may include:

- **Thread name:** most useful when code assigns meaningful names.
- **Thread ID** (`#53` or another ID field): used for correlating data inside the JVM.
- **Native thread ID** (`nid`) for platform threads: helpful when correlating with OS-level CPU profilers.
- **Daemon/priority/elapsed/cpu** if provided by the format.
- **Thread state** and **stack frames**.

The line `Inventory.reserve(Inventory.java:84)` identifies the execution point involved in waiting. To understand **why** it is waiting, combine the lock identifier, owner, other threads' stacks, and source logic.

**Do not equate Java thread IDs with OS thread IDs.** Under virtual-thread scheduling, no single OS thread is permanently bound to a virtual thread across its entire lifetime.

### 5.1. Meaning of lock lines

In some traditional dumps:

```text
- waiting to lock <0x...>
- locked <0x...>
```

`waiting to lock` describes the monitor the thread wants to enter; `locked` describes the monitor the thread holds at that frame. You can search for the same object identifier across other threads **within the same appropriate dump** to find the owner.

Lock addresses and representations are VM implementation details; do not treat them as stable identifiers across JVM restarts.

## 6. Understanding `Thread.State` Correctly

Java defines standard thread states:

| State | Primary meaning | Is it an error? |
| --- | --- | --- |
| `NEW` | Thread created but not yet started | Usually normal |
| `RUNNABLE` | Executing in the JVM or runnable per the JVM thread model | Does not automatically mean CPU is busy |
| `BLOCKED` | Waiting to enter or re-enter an **object monitor** (`synchronized`) | Could be legitimate contention or a bottleneck |
| `WAITING` | Waiting indefinitely for another action | Often normal; inspect what condition it awaits |
| `TIMED_WAITING` | Waiting up to a specified timeout | Often normal; wait duration still merits observation |
| `TERMINATED` | Thread has exited | Usually absent from live thread dumps |

**`BLOCKED` has a specific technical meaning:** waiting on a Java object monitor. A thread waiting in `ReentrantLock.lock()` or `Semaphore.acquire()` typically shows `LockSupport.park`/AQS frames and state `WAITING`, **not necessarily `BLOCKED`**.

### 6.1. `RUNNABLE` does not necessarily mean burning CPU

A `RUNNABLE` thread may be inside an I/O/native call or simply eligible to run, not necessarily consuming 100% CPU. To identify CPU hotspots, compare **per-thread CPU time deltas**, JFR/execution samples, and OS metrics.

### 6.2. `WAITING` does not mean deadlock

For example, an idle worker waiting on a queue:

```text
java.lang.Thread.State: WAITING (parking)
  at jdk.internal.misc.Unsafe.park(...)
  at java.util.concurrent.locks.LockSupport.park(...)
  at java.util.concurrent.LinkedBlockingQueue.take(...)
```

This can be **normal** when no tasks are available. If API responses are hanging, ask: was the task submitted? Is it sitting in the queue? Are workers busy in another step?

### 6.3. `TIMED_WAITING` does not guarantee a timeout covers the entire request

A `Thread.sleep`, `Condition.await(timeout, unit)`, or timed socket operation may show a timed wait. However, **the deadline of a single wait** does not equal **the end-to-end request deadline**. A request can go through multiple sequential waits and still breach its SLA.

## 7. Classifying Bottlenecks from Stacks and States

| Common stack/frame | Potential area to investigate | Additional evidence |
| --- | --- | --- |
| `synchronized`/monitorenter; `BLOCKED` | Contention on an object monitor | Monitor owner, lock hold duration |
| `ReentrantLock`, `AbstractQueuedSynchronizer`, `LockSupport.park` | Waiting on a lock or synchronizer | AQS owner, queue length, contention metrics |
| `Semaphore.acquire` | Out of permits for a bounded resource | Available permits, request rates |
| `CountDownLatch.await` | Task waiting for a signal that never arrives | Who must call `countDown`, lifecycle, and timeout |
| `FutureTask.get`/`CompletableFuture.join` | Waiting on an async result | Future producer, executor queue/cancellation |
| `ThreadPoolExecutor.getTask`/`BlockingQueue.take` | Worker waiting for a task | Queue/active workers; usually normal |
| JDBC driver/pool `getConnection` | Pool exhausted, connections held too long | Active/idle/pending counts, checkout duration |
| HTTP client, `SocketRead`, TLS/driver I/O | Slow downstream or network stall | Timeouts, server latency, retries, TCP metrics |
| `Object.wait`/`Condition.await` | Waiting on a condition | Signal path, producer/consumer |
| A method continuously `RUNNABLE` | CPU loop or CPU-heavy work | CPU samples, stack delta, profiler |
| High virtual thread scheduler queue | Many tasks unscheduled/resuming | `Thread.vthread_scheduler`, JFR, CPU/load |

This table is only a guide. The same frame can appear during healthy operation and during an incident; interpret it in **workload context**.

## 8. Wait-For Graph: Waiters, Resources, and Owners

An effective way to read a dump is to sketch a diagram:

```text
Task A ------ waits for ------> Lock X
                                |
                                | owned by
                                v
                              Task B
                                |
                                +------ waits for ------> Lock Y
                                                         |
                                                         | owned by
                                                         v
                                                       Task C
```

If Task C is performing slow I/O, both A and B slow down even though neither directly touches the network. **The root issue** is not necessarily the thread with the most waiters: it may be an owner holding a lock too long or an unresponsive downstream service.

### 8.1. Deadlock when a cycle exists

```text
Thread A holds Lock X ------ waits for Lock Y
    ^                              |
    |                              v
Thread B waits for Lock X <--- holds Lock Y
```

If neither A nor B can make progress because each needs a lock held by the other, that is a **deadlock**. However, **not every long wait chain is a deadlock**: an owner may release the resource once it finishes its work.

### 8.2. Questions to ask

1. **Which resource** is the thread waiting for?
2. Who **holds or is responsible for producing** that resource?
3. What is the owner **doing**: computing, doing I/O, waiting on another lock, or failed?
4. Is there a **closed wait cycle**, or just a chain that eventually progresses?
5. Does this situation persist across multiple dumps?
6. Are there deadlines/cancellation to break prolonged waits?

## 9. Complete Example: Safely Reproducing `BLOCKED`

The following program creates two **platform threads**. One thread holds a monitor briefly while the other attempts to enter the same monitor and must wait. The program terminates on its own and **does not create a permanent deadlock**.

Save as `BlockedTaskDemo.java` for practice:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class BlockedTaskDemo {
    private static final Object MONITOR = new Object();
    private static final CountDownLatch HELD = new CountDownLatch(1);
    private static final CountDownLatch RELEASE = new CountDownLatch(1);

    public static void main(String[] args) throws InterruptedException {
        Thread holder = Thread.ofPlatform()
            .name("demo-monitor-holder")
            .start(() -> {
                synchronized (MONITOR) {
                    HELD.countDown();

                    try {
                        // Hold the monitor long enough to capture a thread dump.
                        RELEASE.await(30, TimeUnit.SECONDS);
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                    }
                }
            });

        // Ensure holder enters synchronized before contender starts.
        HELD.await();

        Thread contender = Thread.ofPlatform()
            .name("demo-monitor-contender")
            .start(() -> {
                synchronized (MONITOR) {
                    System.out.println("Contender acquired monitor");
                }
            });

        long pid = ProcessHandle.current().pid();
        System.out.println("PID: " + pid);
        System.out.println("Capture dump before monitor is released");

        try {
            Thread.sleep(15_000);
        } finally {
            RELEASE.countDown();
        }

        holder.join();
        contender.join();
        System.out.println("Demo finished");
    }
}
```

Compile and run:

```text
javac BlockedTaskDemo.java
java BlockedTaskDemo
```

While the program is running, open another terminal and capture a dump using the printed PID:

```text
jcmd <pid> Thread.print -l
```

Or:

```text
jcmd <pid> Thread.dump_to_file -format=json blocked-demo.json
```

**Expected observation** when captured in time:

- `demo-monitor-holder` owns `MONITOR` and is waiting on `CountDownLatch`.
- `demo-monitor-contender` is in state `BLOCKED`, trying to enter the same monitor.
- After `main` calls `RELEASE.countDown()`, `holder` exits `synchronized`, `contender` acquires the monitor, and the program exits.

If you take the dump after the monitor has already been released, `contender` will no longer be `BLOCKED`; that is the nature of snapshots, **not a bug in the demo code**.

### 9.1. Analyzing the cause from the example

This is **time-bounded lock contention**, not a deadlock. Owner `demo-monitor-holder` has an exit condition: `RELEASE.await` is released by `main`, and the `await` itself has a timeout. Hence both threads have a path to progress.

The situation becomes alarming if the owner waits for a signal that **the contender itself must emit**, while the contender cannot enter the monitor to do its work. That creates a logical wait cycle.

### 9.2. Do not hold monitors across long I/O waits

The demo holds the monitor while awaiting a latch for easy observation; this is **not a recommended design pattern**. In production, shorten lock hold times, avoid calling remote APIs or processing large datasets inside critical sections, and apply proper timeouts/lock discipline.

## 10. Investigating `ReentrantLock`, AQS, and `LockSupport`

With `ReentrantLock`, a waiter usually **does not** show `Thread.State.BLOCKED`, even though it is logically blocked by a lock. Its stack may look like:

```text
java.lang.Thread.State: WAITING (parking)
  at jdk.internal.misc.Unsafe.park(...)
  at java.util.concurrent.locks.LockSupport.park(...)
  at java.util.concurrent.locks.AbstractQueuedSynchronizer...
  at java.util.concurrent.locks.ReentrantLock.lock(...)
```

Do not overlook these threads just because filtering for `BLOCKED` returns nothing.

### 10.1. Who owns the `ReentrantLock`?

`Thread.print -l` and locked ownable synchronizer entries can help identify locks, though whether **the owner** is shown depends on the synchronizer type and dump detail. Cross-check:

- Acquire/release stack frames.
- Lock identifier and owner information (if present).
- Lock wait-time metrics.
- Code owning the `ReentrantLock` instance.
- Traces of tasks likely holding the lock during a long call.

If your application controls the code, measure lock contention via controlled telemetry; you do not need to expose lock internals over an HTTP endpoint.

### 10.2. `Condition.await` waits on a condition, not to acquire the lock

With `Condition.await()`, the thread **releases the associated lock** per its contract and waits for a signal. Thread dumps show it parked/waiting. Finding a lock owner is not enough to identify the cause; look at **who is responsible for calling `signal()` or `signalAll()`** and which predicate must become true.

## 11. Exhausted Thread Pools, Full Queues, and Producer/Consumer Stalls

An API can hang without any monitor deadlock:

```text
HTTP request
    |
    v
submit task to ThreadPoolExecutor
    |
    +--> task sits in queue, not yet picked up by a worker
    |
    +--> caller calls Future.get() and waits
```

If all workers are busy with long tasks or waiting on tasks queued in **the same pool**, the system can induce **thread starvation deadlock** (deadlock due to no free workers), even though the JVM detects no monitor lock cycle.

### 11.1. The trap of submitting and awaiting within the same executor

Pseudocode illustrating the anti-pattern:

```java
// PSEUDOCODE — avoid this pattern with bounded executors:
// executor.submit(() -> {
//     Future<?> child = executor.submit(someOtherTask);
//     child.get(); // Parent holds a worker while waiting for child to run.
// });
```

If the pool has only one worker and the parent holds that worker waiting for the child, the child sits in the queue with nobody to execute it. `findDeadlockedThreads()` may **not detect** this deadlock because no JVM object monitor/ownable synchronizer cycle exists.

### 11.2. Which metrics should you inspect?

| Metric | Notable warning sign |
| --- | --- |
| Executor `activeCount` | Sustained near maximum |
| Queue size/age | Growing and oldest tasks are not draining |
| Completed task count | Not rising proportionally to submitted tasks |
| Rejection count | Tasks rejected due to policy/quota |
| Task duration | Tasks occupying workers for too long |
| Future wait time | Callers waiting on results from unscheduled tasks |

Do not increase pool size indefinitely as a quick fix: that can shift the failure to the database, CPU, or OS limits.

## 12. JDBC Pools, Semaphores, and Downstream I/O

Systems using virtual threads or large executors are often constrained by **downstream resources**, not the number of threads they can create.

For example, 200 concurrent requests need JDBC, while the pool has only 20 connections:

```text
200 tasks
   |
   +--- 20 tasks borrow JDBC connections
   |
   +-- 180 tasks wait for the pool to return a connection
```

Tasks waiting on the pool typically show frames/conditions from the pool implementation, often in `WAITING` or `TIMED_WAITING`, not necessarily `BLOCKED`.

### 12.1. Proper diagnosis requires three layers

1. **Thread dump:** tasks waiting in `getConnection()` or a pool acquisition method.
2. **Pool metrics:** active/idle/pending counts, borrow duration, timeouts, leak detection.
3. **DB metrics:** running queries, lock waits, transaction duration, connection limits.

If 20 connections are held by very slow queries, raising the pool to 100 can overload the database further. Find out **why the 20 connections are not being returned** first.

### 12.2. Network waits do not mean deadlock

A thread stopped in `SocketDispatcher.read`, an HTTP client, or driver network I/O may simply be waiting for the remote server to send data. To confirm:

- Did the request reach the server?
- Is the server executing a slow query?
- Are connect/read/request timeouts configured properly?
- Is there a retry storm or rate limiting?
- Is there a DNS/TLS/proxy/network issue?

A thread dump cannot measure RTT, packet loss, or remote server state. Combine it with distributed tracing and server-side telemetry.

## 13. Virtual Threads: Capturing Dumps for Very Large Task Counts

A virtual thread is a `Thread` managed by the Java runtime; it mounts onto a carrier platform thread and unmounts when waiting on I/O. A waiting virtual thread may still hold task state/context while **not occupying a carrier**.

Use:

```text
jcmd <pid> Thread.dump_to_file -format=json vthreads-01.json
```

This command is better suited than `Thread.print` when observing **large numbers of virtual threads**, including those unmounted at dump time.

### 13.1. How reading virtual thread dumps differs

- There may legitimately be **huge numbers of tasks** waiting.
- Inspecting thread states alone does not tell you whether the carrier scheduler is congested.
- Group stacks by **where they are waiting** to spot concentrated bottlenecks.
- A few CPU-bound virtual threads can occupy carriers for a long time.
- JSON dumps can be huge; use analysis tools rather than opening the entire file in a text editor.
- `Thread.dump_to_file` **does not automatically detect deadlocks**, especially across complex locks and tasks.

### 13.2. `Thread.vthread_scheduler`

```text
jcmd <pid> Thread.vthread_scheduler
```

This command inspects the state of the virtual-thread scheduler and delayed-task schedulers. When queued/waiting task counts are high or few carriers are making progress, correlate with CPU, task submission rate, and stack traces to find the cause.

```text
jcmd <pid> Thread.vthread_pollers
```

This command reports information about I/O pollers serving virtual threads waiting on network/socket I/O.

**Do not interpret a large scheduler queue in isolation as a bug.** Queue size also depends on submission rate, I/O conditions, parallelism, snapshot timing, and workload type.

### 13.3. `synchronized` and pinning in Java 27

Some articles covering virtual threads on Java 21–23 advised replacing **every** `synchronized` block with `ReentrantLock` to avoid **carrier pinning**. In **Java 27**, that guidance is **outdated**: JEP 491 (introduced in JDK 24) eliminated pinning caused by Java monitors in ordinary blocking scenarios.

Pinning can still occur in situations involving **native/foreign calls** or execution paths that cannot unmount per the runtime. When investigating, check the `jdk.VirtualThreadPinned` JFR event on the actual JDK and inspect the recorded reason.

Do not treat "uses `synchronized`" as proof of pinning in Java 27. Nonetheless, **actual lock contention can still make tasks wait a long time**; removing pinning does not eliminate Java synchronization semantics.

## 14. Deadlock Detection: Key Limitations of `ThreadMXBean`

Java provides the thread management API:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();
```

Methods:

- `findMonitorDeadlockedThreads()`: finds cycles waiting on **object monitors**.
- `findDeadlockedThreads()`: finds cycles of **object monitors and ownable synchronizers** where supported by the JVM.
- `dumpAllThreads(...)`: retrieves platform-thread info with stacks/locks within API scope.

**Java 27 caveat:** `ThreadMXBean` **does not support monitoring/managing virtual threads**. Deadlock detection via these methods **applies only to platform threads**; cycles involving virtual threads will not be found by them.

### 14.1. In-JVM deadlock check example

The snippet below must be **integrated into the process being diagnosed**. Running it in a separate Java process will not read threads from another service.

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public final class DeadlockProbe {
    private DeadlockProbe() { }

    public static void reportPlatformThreadDeadlocks() {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();

        final long[] deadlocked;
        try {
            deadlocked = bean.findDeadlockedThreads();
        } catch (UnsupportedOperationException ex) {
            System.err.println("Ownable synchronizer inspection unsupported");
            return;
        }

        if (deadlocked == null || deadlocked.length == 0) {
            System.out.println("No supported platform-thread deadlock found");
            return;
        }

        ThreadInfo[] details = bean.getThreadInfo(
            deadlocked, true, true
        );

        for (ThreadInfo info : details) {
            if (info != null) {
                System.err.println(info);
            }
        }
    }
}
```

**Do not read "No supported platform-thread deadlock found" as "there is no hang anywhere in the system."** The API does not detect application-level starvation, all resource deadlocks, or cycles involving virtual threads.

### 14.2. Why deadlock detectors are not enough

One thread waiting on Redis, one thread holding a database connection, and a task stuck on a missing callback can form a business-level wait cycle without the JVM knowing they form a single logical resource dependency.

When automatic deadlock detection falls short, construct a **wait-for graph** from stacks, metrics, and workflows, then verify with controlled operations or changes.

## 15. JFR: Moving from Snapshots to Event History

Thread dumps show **a single instant**. **Java Flight Recorder (JFR)** adds a **timeline** of latencies, lock contention, parks, monitor waits, I/O, and virtual-thread events captured under the active recording configuration.

Start a short recording:

```text
jcmd <pid> JFR.start name=ThreadInvestigation settings=profile duration=60s filename=threads.jfr
```

Check recording status:

```text
jcmd <pid> JFR.check
```

Use Java Mission Control (JMC) or a compatible JFR analysis tool. You can also print specific events:

```text
jfr print --events jdk.ThreadPark,jdk.JavaMonitorEnter,jdk.JavaMonitorWait threads.jfr
```

For virtual threads:

```text
jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed threads.jfr
```

Event names and enabled events depend on the JDK and JFR configuration. **Seeing zero events does not prove an event never occurred** if the recording configuration disabled it, set a high threshold, or filtered the data.

### 15.1. Events to look for by symptom

| JFR event group | How it helps |
| --- | --- |
| `jdk.JavaMonitorEnter` | Identifies lock contention when entering a monitor |
| `jdk.JavaMonitorWait` | Observes monitor wait occurrences and durations |
| `jdk.ThreadPark` | Observes tasks parked in synchronizers or waiting |
| `jdk.SocketRead` / `jdk.SocketWrite` | Network I/O durations |
| `jdk.VirtualThreadPinned` | Diagnoses remaining pinning occurrences and reasons |
| `jdk.VirtualThreadSubmitFailed` | Failures or pressure when scheduling/resuming virtual threads |
| CPU/execution samples | Separates CPU hotspots from wait bottlenecks |

JFR events have thresholds and overhead. When hunting short waits, verify that the recording profile and thresholds actually capture the event instead of trusting an empty result.

### 15.2. How thread dumps and JFR work together

```text
Thread dump #1/#2:
  140 tasks in waiting stack "DataSource.getConnection"
        |
        v
JFR / traces:
  Connection wait time jumped sharply starting at 09:12
        |
        v
Pool + DB metrics:
  20/20 connections active; 5 transactions running > 1 minute
        |
        v
Evidence-backed hypothesis:
  Long-running transactions/queries hold connections and build a queue
```

Increasing the thread pool is not necessarily the answer; the fix may be query optimization, timeouts/rollbacks, and closing connections in the proper scope.

## 16. Order of Reading a Dump During a Live Incident

When opening a dump of thousands of lines, **do not read sequentially from line 1 to the end** and pick a random stack.

### Step 1: Identify important thread groups

Categorize by:
- Thread name or service prefix (such as `http-worker`, `db-sync`, `job-`).
- Thread state.
- Top stack frames or waiting method signatures.
- Specific business call paths.
- Platform vs. virtual thread, if indicated by the format.

### Step 2: Count by stack signature

Illustrative summary table:

| Stack signature | Task count | Typical state |
| --- | ---: | --- |
| `HikariPool.getConnection` | 230 | WAITING/TIMED_WAITING |
| `CompletableFuture.join` | 80 | WAITING |
| `SocketDispatcher.read` | 22 | RUNNABLE/WAITING depending on thread/runtime |
| `Inventory.reserve` | 12 | BLOCKED |
| `ThreadPoolExecutor.getTask` | 8 | WAITING — often completely normal |

These numbers are **only an example**, not measurements from a real system. Focus on unusually large clusters and groups directly tied to impacted requests.

### Step 3: Find the owner or producer

If waiting on a lock, identify the owner. If waiting on a `Future`, find the task producing the result. If waiting on a connection pool, find which requests are holding connections. If network I/O is waiting long, check the server/downstream service and deadlines.

### Step 4: Compare multiple snapshots

If 230 tasks remain stuck at the same location across multiple dumps and pending request counts continue climbing, that is far stronger evidence than a single snapshot.

### Step 5: Verify with metrics and tracing

Cross-check request duration, request rate, errors, active/idle connections, executor queue length, CPU usage, JFR park/monitor events, and network timeouts.

### Step 6: Fix the root cause and re-test

After fixing, run the same workload and compare wait times, pending tasks, throughput/p99, and shutdown behavior. Do not declare success just because one previously seen stack disappeared from a dump.

## 17. CPU Spikes vs. Blocked Tasks

If process CPU is high, prioritize finding the threads or code paths consuming CPU. `RUNNABLE` threads are a starting point, but **state `RUNNABLE` does not measure CPU time**.

Where available, combine:
- OS-level per-thread CPU usage.
- `jcmd <pid> Thread.print -e` and provided CPU info.
- JFR execution samples/CPU profiling.
- Stacks repeatedly observed at the same execution point.

Example compute loop:

```java
static long busyWork(long n) {
    long sum = 0;
    for (long i = 0; i < n; i++) {
        sum += (i * 31) ^ (i >>> 3);
    }
    return sum;
}
```

A thread staying in this method for a long time **is not necessarily a bug**: the workload may genuinely be CPU-intensive. Ask whether the task is making progress, has a deadline or abnormal input, and is starving other requests of CPU.

### 17.1. Distinguishing CPU contention from lock contention

- High CPU, few threads waiting on locks: inspect CPU profile, algorithms, GC, or load.
- Low CPU, many threads waiting on locks: inspect lock owners and hold durations.
- High CPU **and** many threads waiting: the owner may be holding a lock during heavy computation, though you must prove this from stacks and metrics.

## 18. Special Issues in the Virtual-Thread Scheduler

Virtual threads let many tasks wait on I/O without tying up a platform carrier per task. Yet they **do not make every task free** and do not automatically fix deadlocks or resource exhaustion.

Situations to watch for:

1. **Many tasks waiting on downstream:** may be normal up to permitted concurrency; watch timeout/pool metrics.
2. **Many CPU-bound tasks:** virtual threads do not replace scheduling strategies for heavy CPU computation.
3. **Remaining carrier pinning:** inspect `jdk.VirtualThreadPinned` with reasons, especially around native/foreign operations.
4. **Continuously growing scheduler queue:** compare against CPU availability, task arrival/completion rates, pinning, and GC.
5. **Large objects in `ThreadLocal`:** many live virtual threads can retain memory even when unmounted from carriers.
6. **Deadlocks involving virtual threads:** `ThreadMXBean.findDeadlockedThreads()` does not detect cycles involving them.

**Do not pool virtual threads to "cure" many tasks waiting on a slow service.** Bound scarce resources with connection pools, `Semaphore`, or proper rate limiting; fix deadlines and downstream causes.

## 19. Diagnostic Commands and Impact Levels

`jcmd` marks some commands with an **impact** level (Low/Medium/High). Do not treat all diagnostic commands as zero-impact read operations.

| Tool/command | Purpose | Operational considerations |
| --- | --- | --- |
| `jcmd <pid> help` | Inspect available command set | Usually minimal impact |
| `Thread.print -l` | Stacks and locks of platform/mounted virtual threads | Medium; output can be large |
| `Thread.dump_to_file -format=json` | Dump including virtual threads to a file | Medium, depends on thread count; requires disk space |
| `Thread.vthread_scheduler` | Inspect scheduler | Usually low impact |
| `Thread.vthread_pollers` | Inspect I/O pollers | Usually low impact |
| `JFR.start` | Start recording | Overhead depends on config, duration, and events |
| `GC.class_histogram` | Object class counts and sizes | Can significantly impact heap/GC |
| `GC.heap_dump` | Write HPROF heap dump | **High impact**, files can be very large and sensitive |

**Do not take a heap dump as your first step just because an API hangs.** Heap dumps help when investigating object retention/memory leaks, not as the most direct tool for `ReentrantLock`, JDBC pool waits, or `Future.get()`.

### 19.1. Securing diagnostic data

A thread dump can expose method/class names, internal packages, paths, and sometimes log/data context. JFR files and heap dumps can contain even more sensitive data.

- Collect only under authorized permissions.
- Record timestamp, PID, JVM version, and environment.
- Store files in directories with restrictive ACLs/permissions.
- Never post raw dumps on public channels.
- Enforce retention limits and delete files per procedure after investigation.
- Avoid repeatedly capturing large dumps when disk space is low.

## 20. Incident Runbook When a Service Hangs

Below is a short **runbook** for HotSpot Java 27 with appropriate operational permissions.

### 20.1. Collect evidence

1. Record timestamp, service version, host/container, request rate, p99, error rate, CPU, heap/GC, and pool metrics.
2. Identify the exact JVM:
   ```text
   jcmd -l
   jcmd <pid> VM.version
   ```
3. Capture a traditional dump for locks/platform threads:
   ```text
   jcmd <pid> Thread.print -l
   ```
4. If using virtual threads or needing full thread visibility:
   ```text
   jcmd <pid> Thread.dump_to_file -format=json threads-01.json
   ```
5. If symptoms persist, capture additional dumps at subsequent intervals:
   ```text
   jcmd <pid> Thread.dump_to_file -format=json threads-02.json
   ```
6. For recurring incidents, start a time-bounded JFR recording:
   ```text
   jcmd <pid> JFR.start name=HangStudy settings=profile duration=60s filename=hang.jfr
   ```

### 20.2. Triage and prioritize

| Observed symptom | Investigation priority |
| --- | --- |
| Many `BLOCKED` on one monitor | Monitor owner, critical section, lock ordering |
| Many `WAITING` on AQS/`ReentrantLock` | Lock contention, synchronizer ownership |
| Many tasks waiting on `Future.get()` | Producer tasks, executor queue, dependency cycles |
| Many tasks waiting on DB pool | Pool active/pending counts, connection leaks, slow transactions |
| Many tasks in socket read | Downstream latency/timeouts/network |
| Many virtual threads with high scheduler queue | Scheduler metrics, CPU, pinning, arrival/completion |
| Many threads executing the same CPU-heavy frame | CPU sampling, algorithms, input characteristics |
| JVM reports platform-thread deadlock | Lock cycles/ordering, controlled recovery |

### 20.3. Remediation actions

- Shorten lock hold durations; **never** perform long network/database calls while holding a monitor if avoidable.
- Design consistent lock acquisition ordering, limit scope, and consider timeouts/cancellation.
- Avoid submitting to and awaiting tasks on the same small worker pool where starvation can occur.
- Configure request/read/connect timeouts and overall deadlines for I/O.
- Return connections to the pool via standard lifecycles; investigate long-running queries.
- With virtual threads, bound **underlying resources** instead of pooling virtual threads.
- Test fixes in staging/load tests, checking throughput, tail latency, and queue health.
- If a service restart is needed during a production incident, follow runbooks and authorization; dumps do not replace procedures for handling in-flight data or rolling back transactions.

## 21. Common Traps When Analyzing Thread Dumps

| Mistake | Why it is wrong | Correct approach |
| --- | --- | --- |
| Seeing a `WAITING` thread and concluding deadlock | Idle workers are also `WAITING` | Inspect stack, task role, owner/producer, and duration |
| Counting only `BLOCKED` threads | AQS/`ReentrantLock`/`Semaphore` often show `WAITING` | Also analyze `LockSupport.park` stacks |
| Seeing `RUNNABLE` and concluding 100% CPU | Thread state does not measure CPU usage | Use CPU time/JFR/OS metrics |
| Taking only one dump | May capture a brief transient wait | Take multiple samples and compare |
| Assuming `Thread.print` includes all virtual threads | It omits unmounted virtual threads | Use `Thread.dump_to_file` |
| Treating JSON dump as an atomic snapshot | Virtual thread dumps are non-atomic and timestamped | Do not infer lock cycles from a single sample |
| Expecting `Thread.dump_to_file` to report deadlocks | That command does not run deadlock detection | Use complementary tools and build a wait-for graph |
| Using `ThreadMXBean` to count/detect deadlocks across virtual threads | The API does not support virtual threads | Use virtual thread dumps/JFR/task metrics |
| Seeing callers in `Future.get()` and blaming callers | The producer or executor may be stalled | Trace the task producing the result |
| Seeing JDBC waits and raising connection pool infinitely | Slow queries may be holding connections | Inspect DB/transactions/connection lifetimes |
| Using `-format=text` from old examples without checking | Java 27 man page specifies `plain`/`json` | Omit format or use `-format=json`; check `help` |
| Using Java 21 advice to claim all `synchronized` blocks pin in 27 | JEP 491 changed behavior in JDK 24 | Inspect actual JFR pinning reasons |
| Capturing huge heap dumps for every hang | High operational impact and data risk | Prioritize thread dumps/JFR/metrics based on symptoms |
| Growing thread pools while ignoring queues/pools | May simply push the bottleneck downstream | Fix dependencies, timeouts, resource bounds |
| Assuming "no deadlock detected" means progress | Detector has limited scope | Check starvation, logical waits, and virtual threads |

## 22. Java 27 Diagnostic Checklist

Before reporting a root cause, verify:

1. [ ] Correct PID/JDK/host/container of the failing process?
2. [ ] Have timestamp, request metrics, and concrete symptom description?
3. [ ] Checked `jcmd <pid> help` to use commands valid for the target JVM?
4. [ ] Captured multiple snapshots rather than a single file if the issue persisted?
5. [ ] Distinguished `Thread.print` from `Thread.dump_to_file` when virtual threads are in use?
6. [ ] Classified `BLOCKED`, `WAITING`, `TIMED_WAITING`, and `RUNNABLE` by stack and context?
7. [ ] Identified the lock owner or task producer behind waiters?
8. [ ] Checked `Future.get`/executor queues to rule out thread starvation?
9. [ ] Checked DB/HTTP downstream metrics and deadlines when seeing I/O waits?
10. [ ] For virtual threads, checked scheduler/pollers and JFR pinning where appropriate?
11. [ ] Remembered `ThreadMXBean` does not detect deadlocks involving virtual threads?
12. [ ] Avoided outdated pinning/format guidance?
13. [ ] Documented both supporting hypotheses **and falsifying evidence** before changing code?
14. [ ] Confirmed dump collection is authorized and poses no disk/CPU/security risk?
15. [ ] After fixing, ran load tests checking queues, latency, throughput, and shutdown?

**Remember:** a blocked thread is not an incident; **tasks waiting without timely progress** are the signal to investigate. To explain that symptom, connect three elements: **what the stack is waiting for**, **who owns or produces it**, and **why the release condition did not happen on time**. `jcmd`, thread dumps, and JFR provide the evidence to answer those questions.

## Official References

- [Java SE 27 — The `jcmd` Command](https://download.java.net/java/early_access/jdk27/docs/specs/man/jcmd.html): `Thread.print`, `Thread.dump_to_file`, `Thread.vthread_scheduler`, `Thread.vthread_pollers`, impact, and options. Once Java 27 is officially released, use the corresponding GA man page.
- [Java SE 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): thread dumps, scheduler observation, JFR, and virtual thread/carrier behavior.
- [Java SE 27 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): using JVM investigation tools, thread states, and lock details.
- [Java SE 27 — Troubleshoot Process Hangs and Loops](https://docs.oracle.com/en/java/javase/27/troubleshoot/troubleshoot-process-hangs-loops.html): workflow for investigating hung processes or loops.
- [Java SE 27 API — `Thread.State`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.State.html): standard thread states.
- [Java SE 27 API — `ThreadMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/ThreadMXBean.html): managing **platform threads**, deadlock detection, and virtual thread support limits.
- [Java SE 27 API — `ThreadInfo`](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/ThreadInfo.html): lock owners, stacks, monitor, and synchronizer data.
- [Java SE 27 API — `ReentrantLock`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): lock state, acquire/release, and conditions.
- [Java SE 27 API — `ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): worker pools, queues, and task metrics.
- [Java SE 27 — Java Flight Recorder](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder.html): event recording, profiling, and timeline analysis.
- [OpenJDK JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): changes to pinning behavior with monitors on modern JDKs.
