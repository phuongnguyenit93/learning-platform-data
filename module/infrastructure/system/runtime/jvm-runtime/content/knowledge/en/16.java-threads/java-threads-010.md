# Reading Thread Dumps to Connect Thread States to Application Code

A thread dump is a snapshot of a JVM process's threads at a point in time. It shows which Java state each thread is in, which methods its stack trace passes through, which monitors it holds, and which locks or operations it is waiting on. The real value of a thread dump lies not in counting how many threads are `RUNNABLE` or `WAITING`, but in connecting those signals to the application code, requests, and resources causing the wait.

When a request hangs, a worker stops processing tasks, or latency spikes abnormally, a thread dump helps answer: where is the thread executing, what is it waiting for, who holds the lock, and are other threads stuck at the same spot? To draw accurate conclusions, read the header, `Thread.State`, stack trace, lock details, and multiple snapshots over time. A single dump is only a point-in-time state; it does not prove a thread is stuck forever.

This lesson belongs to the Java Threads section of the `RUNTIME_JVM_RUNTIME` module. It covers how to collect thread dumps, read HotSpot dump structures, map stack frames back to source code and application flows, identify lock contention, deadlocks, and thread pool starvation, and correlate data with logs, metrics, and JFR to pinpoint root causes.

## Objectives

After this lesson, you will be able to:

- Collect thread dumps using `jcmd`, `jstack`, and appropriate signal mechanisms.
- Read headers, Java `Thread.State`, stack traces, monitors, and ownable synchronizers.
- Map stack frames back to classes, methods, files, and source line numbers.
- Distinguish waiting on monitors, parking, I/O, queues, `Future`s, and CPU-bound work.
- Identify lock owners, dependency chains, and signs of deadlock.
- Detect thread pool starvation, blocked workers, and non-progressing requests.
- Compare multiple dumps to find threads or stacks that are not changing.
- Combine thread dumps with request IDs, application logs, JFR, and CPU metrics.
- Avoid wrong conclusions drawn from a single state or a single stack trace line.

## 1. What Questions Does a Thread Dump Answer?

A thread dump lets you observe thread activity inside a JVM at sampling time. Depending on the JVM and version, a dump can contain:

- Thread name and thread ID.
- Java state such as `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING`.
- Native thread ID (`nid`) on HotSpot.
- Stack trace of each thread.
- Monitors awaited or held by the thread.
- Ownable synchronizers held or awaited by the thread.
- CPU time and elapsed time if provided by the runtime.
- A deadlock report if the JVM detects a lock cycle.

A thread dump does not automatically explain the business meaning of a thread. A thread name like `http-worker-17` only hints at its role; stack traces and application logs connect that thread to a specific request or task.

### 1.1. When Should You Take a Thread Dump?

Situations that commonly call for thread dumps:

- Request timeouts or sudden latency spikes.
- A thread pool has many busy workers yet throughput is low.
- The application is unresponsive or appears hung.
- High CPU and you need to find which threads consume CPU.
- Many threads stay `BLOCKED` or `WAITING` for a prolonged period.
- Suspected deadlock, lock contention, or starvation.
- Shutdown hangs because certain threads fail to terminate.
- Virtual threads surge or carriers are pinned.

There is no need to take a dump merely because you see a `WAITING` thread. A thread pool worker waiting for a new task or a scheduler waiting for an event may be normal.

## 2. Collecting Thread Dumps on HotSpot

Before taking a dump, identify the exact PID of the target Java process. Use a JDK compatible with the process and an account with attach permissions.

### 2.1. Using `jcmd`

List Java processes:

~~~bash
jcmd -l
~~~

Capture a thread dump with lock information:

~~~bash
jcmd <pid> Thread.print -l
~~~

The `-l` option asks to display additional details about locks/synchronizers that the JVM can provide. This is usually a good choice when investigating monitor contention and deadlocks.

### 2.2. Using `jstack`

~~~bash
jstack -l <pid>
~~~

`jstack -l` takes a thread dump and prints extra lock info on HotSpot. Depending on the JDK, `jstack` may not support all thread types or newer runtime structures as well as more specialized commands.

### 2.3. Sending Signals on Unix-Like Systems

On some Unix/Linux systems, you can send `SIGQUIT` to the Java process:

~~~bash
kill -3 <pid>
~~~

HotSpot typically writes the thread dump to standard error or wherever the process's logs are configured. `SIGQUIT` in this case asks the JVM to print diagnostics; it is not like `SIGKILL`.

Do not run this command without knowing where the service's stdout/stderr goes, because dumps can rapidly grow logs.

### 2.4. Checking Supported Commands

Diagnostic commands vary by JDK and vendor. You can check:

~~~bash
jcmd <pid> help
jcmd <pid> help Thread.print
~~~

If attaching fails, check the service user, attach permissions, container namespaces, tool version, and JVM policy. Do not assume a process cannot produce a thread dump just because one command fails to connect.

## 3. Taking Multiple Snapshots to See If Threads Progress

A thread can be temporarily `WAITING` or `BLOCKED` while waiting for a resource. To know whether it is stuck, take multiple dumps spaced by an interval suited to the symptom.

For example, while an incident is occurring:

~~~bash
jcmd <pid> Thread.print -l > thread-1.txt
~~~

Wait a short interval, then capture again:

~~~bash
jcmd <pid> Thread.print -l > thread-2.txt
~~~

And one more snapshot:

~~~bash
jcmd <pid> Thread.print -l > thread-3.txt
~~~

The sampling interval depends on the application. For an incident lasting several minutes, taking dumps a few seconds apart works well. Avoid capturing continuously too densely because diagnostics have overhead and can produce huge logs.

### 3.1. What to Compare?

For each important thread, compare:

- Did the state change?
- Did the top stack frame change?
- Did the thread traverse different methods or stay frozen on the exact same line?
- Does the awaited monitor have the same owner?
- Did the associated task/request change?
- Did CPU time increase, if reported in the dump?

If a thread keeps the exact same stack across multiple dumps and makes no progress, that warrants investigation. However, a thread waiting on an external condition may legitimately keep the same stack; check the wakeup condition and expected wait time.

### 3.2. Do Not Compare Object Monitor IDs as Permanent Identifiers

Dumps may print internal addresses or IDs for monitors/objects. These values are useful within a single snapshot to match waiters with owners. Do not assume they are stable identifiers across different dumps or across processes. Objects can move in the heap and addresses can change.

Prefer comparing thread names, stacks, owner/waiter relationships, and application context rather than relying solely on an object address.

## 4. Structure of a Thread Entry in a HotSpot Dump

A HotSpot thread entry might look like:

~~~text
"http-worker-17" #42 prio=5 os_prio=0 cpu=153.42ms elapsed=812.11s
   tid=0x000001f6a1c2d000 nid=0x4a20 waiting for monitor entry
   [0x000000d4a2afe000]
   java.lang.Thread.State: BLOCKED (on object monitor)
        at com.example.order.InventoryService.reserve(InventoryService.java:87)
        at com.example.order.OrderService.submit(OrderService.java:142)
        at com.example.web.OrderController.create(OrderController.java:61)
        ...
   - waiting to lock <0x0000000712345678> (a java.lang.Object)
~~~

This is an illustrative example, not a fixed format for every JDK.

### 4.1. Thread Name

`http-worker-17` is the name assigned by the application or framework. Good names help identify thread groups, for example:

- `http-nio` or `http-worker`: request handling.
- `pool-thread`: `ExecutorService` workers.
- `scheduler`: periodic tasks.
- `ForkJoinPool.commonPool-worker`: common `ForkJoinPool`.
- `Reference Handler` or internal JVM names: runtime threads.

Thread names are not enough to pinpoint a specific request. For correlation, applications should log request IDs or task IDs and trace contexts.

### 4.2. Java Thread Number and `tid`

The header can contain `#42` as the thread sequence number in the process and `tid` as an internal JVM identifier. These fields should not be treated as the same identifier as the native thread ID.

### 4.3. `nid` — Native Thread ID

On HotSpot, `nid` is typically the native thread ID in hexadecimal. It helps connect a Java thread to an OS thread when investigating CPU or scheduler issues.

On Linux, you can view threads by PID:

~~~bash
top -H -p <pid>
~~~

To correlate, convert hex `nid` to decimal and compare against the TID shown by OS tools. Display formats and equivalent tools differ on Windows and macOS.

### 4.4. CPU Time and Elapsed Time

If the header includes `cpu=...` and `elapsed=...`, they report CPU time consumed and time elapsed since thread startup or per dump definition. A thread with rapidly rising CPU time may be doing CPU-bound work; a thread with large elapsed time yet low CPU spends most of its time waiting.

These fields are not present in every dump. Never assume a missing field equals zero.

## 5. Reading `Thread.State` Alongside the Stack Trace

The state is a starting point, while the stack trace shows what operation the thread is performing.

| State | Question to answer when reading the stack |
|---|---|
| `RUNNABLE` | Is the thread computing, in native code, or waiting for OS resources? |
| `BLOCKED` | Which monitor is the thread waiting on, and which thread holds it? |
| `WAITING` | Is the thread parked, waiting, joining, or waiting on an abstraction? |
| `TIMED_WAITING` | What timeout is applied and when can the thread resume? |
| `NEW` | Why was the thread created without being started? |
| `TERMINATED` | Thread finished; is an exception or task failure logged elsewhere? |

### 5.1. `RUNNABLE`: CPU or Native I/O?

`RUNNABLE` does not prove a thread is burning CPU. Inspect the stack:

- Computational loop or parser: may be CPU-bound.
- `SocketDispatcher.read`, `SocketInputStream`, or native read: may be in I/O.
- Native code: check library documentation and OS metrics.
- Lock-free retry loop: can burn CPU without waiting on a monitor.

Correlate native thread ID with CPU usage to find which threads actually consume CPU. JFR execution samples also help locate hot stacks.

### 5.2. `BLOCKED`: Waiting for an Intrinsic Monitor

`BLOCKED` in `Thread.State` typically means the thread is waiting to enter a `synchronized` block or `synchronized` method because another thread holds the monitor.

Example stack:

~~~text
java.lang.Thread.State: BLOCKED (on object monitor)
    at com.example.cache.Cache.refresh(Cache.java:54)
    - waiting to lock <0x...> (a java.lang.Object)
~~~

The `waiting to lock` line identifies the monitor the thread wants to acquire. Look for another entry with a matching `locked` line to find the owner in the same snapshot.

### 5.3. `WAITING`: Check the Method Causing the Wait

`WAITING` can originate from many mechanisms:

- `Object.wait()`: waiting for `notify`/`notifyAll`, interruption, or wakeup.
- `Thread.join()`: waiting for another thread to terminate.
- `LockSupport.park()`: waiting for `unpark`, interruption, or library condition.
- `AbstractQueuedSynchronizer`: may be `ReentrantLock`, `Semaphore`, `CountDownLatch`, or `Condition`.
- `BlockingQueue.take()`: waiting for an element.

Do not deduce `Object.wait` solely from `WAITING`. The stack trace reveals which primitive is in use.

### 5.4. `TIMED_WAITING`: Identify the Timeout

The stack can show:

- `Thread.sleep`: thread is sleeping.
- `Object.wait(timeout)`: waiting on monitor condition with a time limit.
- `Thread.join(timeout)`: waiting for another thread for a bounded time.
- `LockSupport.parkNanos` or `parkUntil`: waiting with timeout.
- Library API with timeout: read deeper stack frames to identify the calling layer.

If many workers are sleeping or waiting on retries with the same interval, inspect backoff, retry storms, and timeout configurations.

## 6. Mapping Stack Frames Back to Source Code

Java stack traces normally display class, method, file, and line number. This is the bridge from thread state to application code lines.

Example:

~~~text
at com.example.order.InventoryService.reserve(InventoryService.java:87)
~~~

This can be read as:

- Class: `com.example.order.InventoryService`.
- Method: `reserve`.
- Source file: `InventoryService.java`.
- Line: `87`.

Open the exact source version matching the running binary and inspect line 87 and surrounding lines. If it is a database call or lock, keep tracing into implementations and callers.

### 6.1. Use the Exact Source Version

Stack traces are only useful if the source matches the running artifact. If the service was built from a different commit, line 87 may already be different code.

Verify:

- Build version or commit SHA of the service.
- Deployed JAR/WAR.
- Class loader if plugins or multiple class versions exist.
- Corresponding source branch/tag.
- `LineNumberTable` in class files.

Never open the latest source file and assume it is the code running in production.

### 6.2. `LineNumberTable` and `javap`

Class files can contain a `LineNumberTable` mapping bytecode indices back to source lines. Inspect with:

~~~bash
javap -classpath application.jar -c -l com.example.order.InventoryService
~~~

Depending on whether the class lives in a JAR or module, pass the right classpath. `-l` output displays line number tables if compiled with that metadata; `-c` displays bytecode to pinpoint execution positions.

If stacks show `Unknown Source` or lack line numbers, the binary may lack debug metadata or the runtime may not provide mappings. Build artifacts with line information if line-level diagnostics are required.

### 6.3. Meaning of Top Frame and Caller Frames

In a stack trace, the first frame is usually where the thread is currently executing or waiting at snapshot time. Frames below form the caller chain.

Example:

~~~text
at java.net.SocketInputStream.read(...)
at com.example.client.RemoteClient.fetch(RemoteClient.java:118)
at com.example.service.ProfileService.load(ProfileService.java:73)
at com.example.web.ProfileController.get(ProfileController.java:42)
~~~

Reading top to bottom:

1. The thread is inside a socket read operation.
2. Application code called that operation from `RemoteClient.fetch`.
3. `ProfileService.load` called `RemoteClient`.
4. The request originated in `ProfileController`.

Thus, the observed condition is that the thread is waiting on a network read; the caller chain shows which request path led to that operation.

### 6.4. Lambda, Proxy, and Framework Frames

Stacks can contain synthetic or framework frames:

- Lambda frames.
- Dynamic proxy frames.
- Reflection or `MethodHandle` frames.
- Spring proxies/interceptors.
- Servlet container or RPC framework frames.

Trace past these frames to the first application method. When needing to pinpoint a specific request, match thread names, request IDs in logs, and trace spans.

### 6.5. Native and Compiled Frames

Some frames may be native methods, runtime code, or lack source lines. That does not automatically indicate a JVM bug. For native calls, inspect the invoked library, call duration, OS thread, and native profiling tools if needed.

The JIT compiles bytecode to machine code, yet HotSpot can still present reconstructed Java stack traces at the method/source-line level. When details are missing, use JFR, debuggers, or profilers for deeper visibility.

## 7. Finding the Monitor Owner and Lock Contention

A `BLOCKED` thread typically waits for a monitor held by another thread. To find the cause:

1. Find the `BLOCKED` thread and its `waiting to lock` line.
2. Note the monitor ID in the snapshot.
3. Find the thread with a matching `locked` line for that monitor.
4. Read the owner's stack to determine what the owner is doing while holding the lock.
5. Check whether the owner is waiting on I/O, invoking callbacks, acquiring another lock, or performing long work inside `synchronized`.
6. Check whether many waiters are waiting on the same monitor.

Example:

~~~text
"http-worker-17" #42
   java.lang.Thread.State: BLOCKED (on object monitor)
    at com.example.order.InventoryService.reserve(InventoryService.java:87)
    - waiting to lock <0x0000000712345678> (a java.lang.Object)

"scheduler-1" #18
   java.lang.Thread.State: RUNNABLE
    at com.example.cache.Cache.refresh(Cache.java:54)
    - locked <0x0000000712345678> (a java.lang.Object)
    at com.example.scheduler.RefreshJob.run(RefreshJob.java:31)
~~~

In this example, `scheduler-1` holds the monitor while running `Cache.refresh`, and `http-worker-17` waits for the same monitor in `InventoryService.reserve`. Investigate why `refresh` holds the lock so long and whether work inside the lock can be shortened or moved outside the `synchronized` region.

### 7.1. One Owner Can Bottleneck Many Requests

If one thread holds a lock for a long time and dozens of workers wait on the same monitor, throughput can plummet even though only a single thread is holding the bottleneck.

Do not only count waiters. Locate the owner and ask:

- Is the owner blocked on I/O while holding the lock?
- Is the owner calling external code or callbacks?
- Is the owner waiting on another lock?
- Is the critical section performing heavy work?
- Can the `synchronized` scope be narrowed or replaced with another synchronization structure?

## 8. Identifying Deadlocks

A deadlock occurs when threads hold resources and wait for resources held by other threads, forming a cycle that cannot make progress.

Example:

~~~java
final Object lockA = new Object();
final Object lockB = new Object();

void taskOne() {
    synchronized (lockA) {
        synchronized (lockB) {
            work();
        }
    }
}

void taskTwo() {
    synchronized (lockB) {
        synchronized (lockA) {
            work();
        }
    }
}
~~~

If `taskOne` holds `lockA` and waits for `lockB`, while `taskTwo` holds `lockB` and waits for `lockA`, the two threads can deadlock.

### 8.1. Signs in the Dump

HotSpot can print a report similar to:

~~~text
Found one Java-level deadlock:
"worker-A":
  waiting to lock monitor 0x... (object A)
  which is held by "worker-B"
"worker-B":
  waiting to lock monitor 0x... (object B)
  which is held by "worker-A"
~~~

Read the report to identify the owner/waiter cycle. Then inspect each thread's stack trace to locate the two code sections that acquired locks in opposite orders.

### 8.2. Using `ThreadMXBean`

JMX can detect certain forms of deadlock:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public class DeadlockCheck {
    public static void inspect() {
        ThreadMXBean bean =
                ManagementFactory.getThreadMXBean();

        long[] ids = bean.findDeadlockedThreads();
        if (ids == null) {
            System.out.println("No JVM-detected deadlock");
            return;
        }

        ThreadInfo[] infos =
                bean.getThreadInfo(ids, true, true);
        for (ThreadInfo info : infos) {
            System.out.println(info);
        }
    }
}
~~~

`ThreadMXBean` capabilities and overloads depend on the JDK. `findDeadlockedThreads` can detect cycles involving monitors and JVM-supported ownable synchronizers. It does not detect all application-layer logical deadlocks, such as `Future` dependency cycles or distributed locks invisible to the JVM.

## 9. Reading `WAITING` and `park` to Find Library-Layer Causes

Many synchronization libraries do not use intrinsic monitors. Thus a thread can be `WAITING` even though it is waiting for a lock or permit.

Commonly seen stack frames:

| Notable stack frame | Likely waiting on |
|---|---|
| `Object.wait` | Condition on an intrinsic monitor |
| `Thread.join` | Another thread to terminate |
| `LockSupport.park` | Library parking mechanism |
| `AbstractQueuedSynchronizer.acquire` | `ReentrantLock` or AQS-based synchronizer |
| `ConditionObject.await` | A lock's `Condition` |
| `Semaphore.acquire` | A permit |
| `LinkedBlockingQueue.take` | An item in a queue |
| `FutureTask.get` | A task result |
| `ForkJoinPool.awaitWork` | Worker waiting for work |

Read frames further down to pinpoint the library and application caller. If many requests wait on a `Semaphore`, check which tasks hold permits and whether any failed to release them.

## 10. Identifying Thread Pool Starvation

Thread pool starvation occurs when all available workers are occupied by waiting or non-terminating tasks, leaving new tasks unable to run even if the system has other spare resources.

For example, a pool has four workers. Each worker runs a parent task, submits a child task to the same pool, and calls `Future.get()` to wait for the child task. If all four workers are waiting on `Future`, no free worker remains to execute the child tasks.

### 10.1. Signs in Thread Dumps

- Many threads with the same pool worker name.
- Their stacks pause at `Future.get`, `join`, or queue wait.
- The task queue grows while no worker executes new tasks.
- CPU may be low even though requests are hung.
- There are not necessarily any `BLOCKED` threads or monitor deadlocks.

### 10.2. Mapping Back to Executor Configuration

From thread names and stack traces, locate the corresponding executor in code:

- Where the pool is created and its size.
- Queue implementation and capacity.
- Rejection policy.
- Which tasks submit other tasks into the same pool.
- Which tasks block waiting on `Future` or I/O.
- Timeouts and cancellation policies.

If workers wait on child tasks within the same pool, consider non-blocking designs, splitting executors by task type, or using suitable async constructs. Raising pool size may delay the issue, yet cannot always resolve a dependency cycle.

## 11. `RUNNABLE` and Finding CPU-Consuming Threads

When process CPU is high, take a thread dump and match native thread IDs with OS tools. On Linux:

~~~bash
top -H -p <pid>
~~~

After identifying the TID with high CPU:

1. Match the TID with `nid` in the dump (converting hexadecimal to decimal if needed).
2. Read that thread's stack.
3. Identify the loop or application method running.
4. Capture additional dumps or JFR execution samples to confirm the stack recurs.
5. Inspect the input or request generating that workload.

A `RUNNABLE` stack is not necessarily a bug. The thread may be doing valid work. Look at CPU time, frequency of appearance, and whether it consumes most of the CPU while throughput fails to rise.

## 12. Connecting Threads to Requests and Application Code

Thread dumps usually lack full request IDs, URLs, users, or trace IDs. You must design correlation into the application.

### 12.1. Meaningful Thread Naming

Thread names should identify the pool or role. Example:

~~~java
ThreadFactory factory = Thread.ofPlatform()
        .name("payment-worker-", 0)
        .factory();
~~~

For virtual threads, you can name by task type or use structured logging to associate requests. Avoid putting sensitive data or user info into thread names.

### 12.2. Logging Request IDs and Trace Context

When receiving a request, generate or accept a correlation ID and log it at key steps:

- Request accepted.
- Database query started.
- Downstream call invoked.
- Waiting on locks or queues if instrumented.
- Completed or timed out.

If using distributed tracing, correlate trace/span timestamps with thread dump timestamps. A thread dump does not replace tracing; it shows where a thread is, while tracing shows which services and dependencies a request traversed.

### 12.3. `ThreadLocal` and Context Propagation

Some frameworks store context in `ThreadLocal`. With thread pools, workers are reused so context must be cleared after each request. With virtual threads, `ThreadLocal` belongs to the virtual thread, yet data retained across large task counts can still grow the heap.

Do not deduce request context solely from a thread name. Use framework-supported logging/tracing context and verify how context propagates across executors, callbacks, or virtual threads.

## 13. Virtual Threads in Thread Dumps

Since Java 21, virtual threads can exist in very large numbers. Traditional dump tools do not always display all virtual threads or mount/unmount structures fully.

On HotSpot JDKs that support it, you can use:

~~~bash
jcmd <pid> Thread.dump_to_file -format=json threads.json
~~~

Check the runtime's syntax:

~~~bash
jcmd <pid> help Thread.dump_to_file
~~~

JSON thread dumps can be helpful when analyzing large numbers of virtual threads. Formats and visibility vary by JDK version.

### 13.1. What to Look For

- Many virtual threads waiting on the same downstream service.
- Virtual threads parked on the same synchronizer.
- Virtual threads pinned inside native or `synchronized` operations depending on JDK version.
- Carrier platform threads occupied for long periods.
- Tasks lacking timeouts and retaining many objects on their stacks.

Do not assume every virtual thread corresponds to an OS thread. Distinguish virtual threads from carrier platform threads when reading dumps and JFR.

## 14. Combining Thread Dumps with JFR

Thread dumps are snapshots; JFR provides a timeline. The two tools complement each other:

| Thread dump | JFR |
|---|---|
| Stack traces at one instant | Events and execution samples over time |
| Thread states | Thread start/end, park, sleep, monitor contention depending on events |
| Monitors awaited/held | Duration and frequency of certain contention types |
| Useful for finding owner/waiter | Useful for determining when and how long an issue occurred |

You can start a recording on HotSpot:

~~~bash
jcmd <pid> JFR.start name=thread-analysis settings=profile duration=60s filename=thread-analysis.jfr
~~~

Open the recording in JDK Mission Control. Event names and detail levels depend on the JDK and recording settings. Check metadata to confirm required events were recorded.

If a thread dump shows a worker `BLOCKED` on a monitor, JFR helps tell whether that contention happens frequently or just once. If many threads are `WAITING` on a queue, queue metrics and JFR help pinpoint when wait times began climbing.

## 15. Investigation Workflow from Symptom to Code Line

When a service hangs or slows down, follow this workflow:

1. **Record symptoms:** start time, endpoint, latency, error rate, throughput, and load level.
2. **Identify PID and runtime:** JDK vendor/version, container, and command line.
3. **Capture multiple thread dumps:** use `jcmd Thread.print -l`; keep timestamps for each snapshot.
4. **Group threads:** by name, state, top frame, and pool.
5. **Find wait points:** monitors, parks, `Future`s, queues, socket reads, or native calls.
6. **Find owners or dependencies:** for `BLOCKED`, find monitor owners; for `WAITING`, trace synchronizers or awaited tasks.
7. **Map to source:** open the exact artifact/source version, class, method, and line number.
8. **Map to requests:** use request IDs, trace IDs, logs, and timestamps to trace the business flow.
9. **Check progress:** compare dumps and CPU times; determine whether threads exit waits or change stacks.
10. **Collect JFR/metrics:** measure contention, parks, CPU, GC, and queueing in the same window.
11. **Identify root cause:** long lock scope, I/O inside locks, pool starvation, slow downstream, CPU loop, or missing timeouts.
12. **Fix and verify:** reproduce the same workload, capture fresh dumps/metrics, and verify symptoms are gone.

## 16. Real-World Investigation Example: Requests Waiting on Inventory

Suppose a dashboard shows order-creation requests experiencing high p99 latency. Three thread dumps taken a few seconds apart all show many `http-worker` threads `BLOCKED` at `InventoryService.reserve`.

Another thread named `scheduler-1` holds the corresponding monitor, and its stack is in `Cache.refresh`. That line of code calls a remote configuration service while still inside a `synchronized` block.

Reasoning flow:

1. Many request workers wait on the same monitor, so the bottleneck is likely concentrated in a critical section.
2. The monitor owner is `scheduler-1`, not a request worker.
3. The owner's stack shows a remote call happening while the monitor is still held.
4. High latency on the remote call keeps the lock held for a long time.
5. Inventory requests must wait for the owner to release the monitor, gradually exhausting the worker pool.
6. Logs and traces confirm remote call durations coincide with latency spikes.

A possible fix is fetching remote data outside the `synchronized` block, then entering a brief lock solely to update the cache. Races and data consistency must be handled carefully when splitting the locked region.

After fixing, rerun the same load and verify:

- The number of threads `BLOCKED` at `InventoryService` drops.
- Monitor hold duration is shorter.
- Request p99 decreases.
- Throughput and error rates improve.
- No race conditions or inconsistent cache data appear.

This example shows that thread dumps locate where threads wait; source code, logs, and traces explain the business cause.

## 17. Common Misconceptions

1. **"Many WAITING threads mean the application is hung."** Incorrect. Workers waiting on queues, latches, or new tasks can be normal.
2. **"RUNNABLE always consumes CPU."** Incorrect. A thread may be in native code or waiting for OS resources.
3. **"BLOCKED covers every kind of lock contention."** Incorrect. `BLOCKED` primarily describes waiting for an intrinsic monitor; `ReentrantLock` typically parks threads.
4. **"The top frame reveals the root cause."** Not necessarily. It shows the current location; you need the caller chain and code path.
5. **"Line numbers always match the latest source."** Incorrect. You need the exact artifact and build version.
6. **"One dump proves deadlock."** Insufficient. You need a lock cycle or proof that progress is impossible; multiple dumps help separate transient waits.
7. **"Monitor IDs are stable identifiers across all snapshots."** Do not assume this; use owner/waiter relationships within each dump.
8. **"Thread dumps always contain request IDs."** Incorrect. You must correlate logs/tracing or application instrumentation.
9. **"Thread pool starvation always appears as BLOCKED."** Incorrect. Workers can be `WAITING` on `Future` or queues.
10. **"jstack and jcmd have identical capabilities on all JDKs."** Incorrect. Check supported commands of the runtime.
11. **"A thread dump fully shows behavior over time."** Incorrect. It is a snapshot; use multiple dumps and JFR to see progression.
12. **"You can fix it immediately by increasing pool size."** Do not jump to conclusions. If tasks hold locks or wait on child tasks in the same pool, enlarging the pool may only postpone the bottleneck or overload downstream services.

## 18. Thread Dump Reading Checklist

- Confirmed the exact PID and JDK of the troubled service.
- Recorded timestamps and captured multiple snapshots if the issue persists.
- Grouped threads by name, pool, and state.
- Read top stack frames and caller chains.
- Identified which monitor `BLOCKED` threads wait on.
- Located the owner within the same snapshot.
- Read `WAITING`/`TIMED_WAITING` frames to identify the waiting API.
- Correlated `RUNNABLE` with CPU time or OS thread metrics.
- Opened the exact source version matching the deployed binary.
- Correlated threads with request IDs/trace IDs where available.
- Checked thread pools, queues, timeouts, and downstreams.
- Used JFR or metrics to confirm frequency and duration.
- Documented hypotheses, evidence, and post-fix verification steps.

## Conclusion

Reading thread dumps effectively means connecting three layers of information: Java state indicates what condition the thread is in, the stack trace shows which method it is executing or waiting in, while application code and logs/traces explain why business execution reached that spot. For `BLOCKED`, find the monitor owner and the code holding the lock. For `WAITING`, read the stack to distinguish `wait`, `park`, `Future`, queues, or synchronizers. For `RUNNABLE`, correlate CPU and native thread IDs to separate computation from I/O or native work.

One dump is only a snapshot. Take multiple timestamped dumps, combine them with GC/JFR/CPU metrics and request tracing, and trace back from class/method/line in the exact artifact to source code. This practice separates normal waiting from lock contention, deadlocks, pool starvation, slow I/O, or CPU loops, while producing solid evidence to verify fixes under representative load.
