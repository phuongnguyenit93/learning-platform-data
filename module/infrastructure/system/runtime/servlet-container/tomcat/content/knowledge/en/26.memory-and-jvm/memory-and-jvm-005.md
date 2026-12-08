# Thread Dumps for Detecting Waits, Locks, and Thread Exhaustion

## 1. Objectives and Context

When a Java application running in Apache Tomcat starts returning HTTP 503s, timing out, or responding slowly, the problem is not necessarily a lack of CPU or heap. One group of threads may be blocked on a lock; others may be waiting on the JDBC connection pool, socket I/O, or the result of another task on the same Executor; all request-processing workers may be tied up even while the JVM has plenty of free memory.

A **thread dump** is a point-in-time snapshot of Java threads: thread names, stack traces, states, monitors owned or waited on, and other runtime details depending on the JDK/tool. It helps answer: "What is this thread doing?", "Who or what resource is it waiting on?", and "Why are no idle workers left to serve requests?"

In the **Memory and JVM** section for Apache Tomcat, this lesson focuses on diagnosing **waits, locks, and thread exhaustion**, tying directly into Connectors, Servlets, JDBC, HTTP clients, shared Executors, and background tasks. The material applies to Tomcat 10.1 and JDK 17/21; virtual thread features apply to Java 21 and later.

After this lesson, the reader will be able to:

- Distinguish a thread dump from a heap dump, CPU profile, JFR recording, and GC log.
- Capture a thread dump from the right JVM using `jcmd`, `jstack`, or OS signals while controlling production impact.
- Interpret `RUNNABLE`, `BLOCKED`, `WAITING`, and `TIMED_WAITING` states in stack-trace context.
- Identify Java monitors, `ReentrantLock`, `Condition`, `CountDownLatch`, `CompletableFuture`, and other synchronization primitives.
- Distinguish true deadlocks from lock contention, pool starvation, task-dependency starvation, and normal I/O waits.
- Relate Tomcat request workers to `maxThreads`, shared Executors, `maxConnections`, and `acceptCount`.
- Spot signs of JDBC connection pool exhaustion, HTTP downstream timeouts, and request threads held too long.
- Compare multiple thread dumps over time rather than diagnosing from a single snapshot.
- Understand `ThreadMXBean` limitations with virtual threads and how to use JDK 21 virtual-thread dumps.
- Correlate thread dumps with JMX, access logs, CPU, GC/JFR, and distributed traces.
- Build runbooks, sampling strategies, sensitive-data protections, and service recovery checklists.

**Principle:** a thread dump shows state at capture time; it does not prove root cause on its own. `WAITING` can be completely normal; worker exhaustion can stem from a slow backend rather than an undersized `maxThreads`.

## 2. Where Do Thread Dumps Fit in the Tomcat Request Path?

~~~mermaid
flowchart LR
    C["Browser / API client"]
    P["Proxy / Load balancer"]
    N["Tomcat NIO Connector: acceptor / poller"]
    E["Request-processing Executor"]
    S["Servlet / Filter / business code"]
    J["JDBC pool / database"]
    H["HTTP client / downstream"]
    C --> P --> N --> E --> S
    S --> J
    S --> H
~~~

In a standard NIO Connector setup:

- **Acceptor** accepts TCP connections per Connector configuration.
- **Poller** monitors ready sockets/events; these usually use far fewer threads than connection counts.
- **Request-processing workers** run Filter/Servlet/business logic and may wait on JDBC, HTTP clients, locks, or futures.
- **Async Servlets** can release the request worker before processing completes, while tasks on external executors still consume threads/resources.
- **JDBC pools**, HTTP client connection pools, and framework executors are **separate** limits from the Tomcat Connector pool.

An HTTP keep-alive connection does not continuously occupy a busy Tomcat worker. Tomcat NIO can manage many idle sockets waiting for requests without tying up one platform thread per socket.

### 2.1. Do Not Confuse Four Types of Resource Exhaustion

| Phenomenon | Typical symptoms | Clues to inspect |
|---|---|---|
| Out of Tomcat request workers | `currentThreadsBusy` near `maxThreads`, rising request queues, high latency | Worker thread dump and JMX `ThreadPool` |
| Out of JDBC connections | Many request workers waiting at `getConnection` | `DataSource` stacks and pool active/idle/waiters |
| Out of HTTP client connections | Workers waiting to acquire a connection or remote response | HTTP client pool metrics and stacks |
| Out of CPU/native threads | `RUNNABLE` loops/high CPU or unable to create native threads | Per-thread CPU, OS limits, JVM logs |

A system can hit **multiple bottlenecks at once**. For example, with a 20-connection JDBC pool and 200 Tomcat workers all waiting on it, raising Tomcat `maxThreads` to 500 adds zero DB capacity and can worsen the incident.

### 2.2. What a Dump Shows vs What It Does Not

A dump typically reveals:

- Thread name and Java thread ID; sometimes native thread ID and OS thread ID.
- Java stack frames and lock owner/monitor info.
- Thread state at capture time.
- Package names showing whether execution sits in Tomcat, app code, JDBC driver, HTTP client, or sync libraries.
- Thread statistics and deadlock reports depending on capture method.

A dump **does not directly reveal**:

- Exact HTTP request URL, username, trace ID, or SQL bind parameters for each worker.
- Exactly how long a thread has been waiting at the current stack frame without extra data.
- Full request queue depth in kernel/backlog or complete socket state.
- Database server query plans and DB-side locks.
- All platform and virtual threads identically across every dump format.

To gather sufficient evidence, take multiple snapshots and correlate with contemporaneous metrics/logs/configurations.

## 3. Tomcat's Thread Model and Effective Limits

A Tomcat HTTP Connector typically has attributes such as:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           maxThreads="200"
           maxConnections="8192"
           acceptCount="100" />
~~~

This is an illustrative HTTP NIO configuration, not a blanket production preset. In Tomcat 10.1, the default `maxThreads` of the internal thread pool is 200; when a Connector references a shared `Executor`, `maxThreads` on the Connector is no longer the effective cap.

### 3.1. `maxThreads`, `maxConnections`, and `acceptCount`

| Parameter | Limits | Is NOT |
|---|---|---|
| `maxThreads` | Max request-processing threads created by the **Connector internal pool** | Maximum TCP connections |
| `maxConnections` | Connections the Connector accepts/processes concurrently per NIO/NIO2 | Maximum business tasks JVM-wide |
| `acceptCount` | OS-managed listen backlog when `maxConnections` is full (subject to OS tuning) | Tomcat spare worker threads |
| `minSpareThreads` | Minimum idle workers kept ready in the internal pool | Currently busy workers |
| `maxQueueSize` | Task queue limit in applicable Executor/Connector configurations | Keep-alive socket count |

High busy worker counts cause requests to wait, yet whether a client times out also depends on proxies, connect timeouts, backlog, downstream timeouts, and async handling.

### 3.2. Shared Executors Shift Where to Look

Example:

~~~xml
<Service name="Catalina">
    <Executor name="sharedWorkers"
              namePrefix="tomcat-shared-"
              maxThreads="240"
              minSpareThreads="24" />

    <Connector port="8080"
               protocol="HTTP/1.1"
               executor="sharedWorkers" />
</Service>
~~~

The `Executor` must be declared before Connectors referencing it. With a shared `Executor`, Tomcat shares one pool across multiple Connectors. `maxThreads` on the Connector is ignored, and JMX may report Connector `maxThreads` as `-1` to indicate that setting does not apply.

**When reading dumps:** worker names may carry prefix `tomcat-shared-` instead of `http-nio-8080-exec-`. Grepping solely for `http-nio` misses real request workers. Always check `server.xml` and effective Executor/`ThreadPool` MBeans.

### 3.3. Thread Names Are Only Clues

Commonly seen names:

~~~text
http-nio-8080-Acceptor
http-nio-8080-Poller
http-nio-8080-exec-17
https-jsse-nio-8443-exec-4
tomcat-shared-23
Catalina-utility-1
pool-3-thread-2
HikariPool-1 housekeeper
~~~

Exact names vary by Tomcat release, Connector, Executor, and framework. A thread named `pool-3-thread-2` could belong to the app, a scheduler, or any library. Base diagnosis on stacks and thread creation sources, not prefixes alone.

### 3.4. Tomcat Virtual Threads

Tomcat 10.1 supports `StandardVirtualThreadExecutor` on Java 21+:

~~~xml
<Service name="Catalina">
    <Executor name="virtualWorkers"
              className="org.apache.catalina.core.StandardVirtualThreadExecutor"
              namePrefix="tomcat-virt-" />
    <Connector port="8080"
               protocol="HTTP/1.1"
               executor="virtualWorkers" />
</Service>
~~~

`VirtualThreadExecutor` creates a virtual thread per task rather than using a bounded platform-thread pool like `StandardThreadExecutor`. Thus the classic "200 busy threads out of 200 `maxThreads`" reading no longer applies directly. Bottlenecks can still be the DB pool, HTTP downstreams, memory, CPU, or total concurrent tasks.

Virtual threads do not make SQL queries faster; they mainly scale concurrency when blocking I/O can unmount without tying up a carrier thread. Virtual-thread dump details appear in a dedicated section below.

## 4. Java `Thread.State` Values

Each platform thread appears in one of the standard states:

| State | Primary meaning | Illustrative case | Caution |
|---|---|---|---|
| `NEW` | `Thread` object not yet started | Unstarted thread | Rare in live thread dumps |
| `RUNNABLE` | JVM considers thread runnable or executing native/I/O | Computing or inside `socketRead` | **Does not** automatically mean burning CPU |
| `BLOCKED` | Waiting to enter a monitor lock (`synchronized`) | Waiting for another thread to release monitor | Look for `waiting to lock` and `locked` on owner |
| `WAITING` | Indefinite Java-level wait | `Object.wait`, `LockSupport.park`, `Future.get` | Can be normal idle or hung |
| `TIMED_WAITING` | Timed Java-level wait | `Thread.sleep`, timed park/wait | May be normal scheduler wait |
| `TERMINATED` | Thread finished execution | Completed worker | Usually absent from live dumps |

### 4.1. `RUNNABLE` Does Not Necessarily Mean Using CPU

In a traditional HotSpot dump:

~~~text
"http-nio-8080-exec-12" ... 
   java.lang.Thread.State: RUNNABLE
    at sun.nio.ch.SocketDispatcher.read0(Native Method)
    at sun.nio.ch.SocketDispatcher.read(...)
    ...
~~~

The thread may be waiting on native I/O despite its `RUNNABLE` label. To confirm a CPU hotspot, inspect **per-thread CPU time**, OS `top -H`/`pidstat`, or JFR/CPU profilers. Never raise CPU limits or kill threads solely because they read `RUNNABLE`.

### 4.2. `WAITING` Does Not Mean Deadlocked

~~~text
"http-nio-8080-exec-3" ...
   java.lang.Thread.State: WAITING (parking)
    at jdk.internal.misc.Unsafe.park(Native Method)
    at java.util.concurrent.locks.LockSupport.park(...)
    at java.util.concurrent.locks.AbstractQueuedSynchronizer$ConditionObject.await(...)
    ...
~~~

This could simply be an idle worker waiting on a task queue—completely normal. If deeper stack frames show JDBC pool borrowing with dozens of request threads waiting identically, `WAITING` signals something worth investigating.

### 4.3. `BLOCKED` Only Describes Monitor Contention

A thread waiting on a `synchronized` monitor usually shows `BLOCKED`. However, `ReentrantLock`, `Semaphore`, `Condition`, `CountDownLatch`, or `CompletableFuture` appear as `WAITING`/`TIMED_WAITING` (`parking`). Never restrict lock-contention searches to threads in `BLOCKED` state.

### 4.4. One Snapshot Does Not Show Wait Duration

A thread seen in `WAITING` at 10:00:01 may have waited 1 ms or since 09:50. Capture multiple timestamped dumps and compare matching thread IDs and stack fingerprints to determine if threads are stuck long-term.

## 5. Capturing Dumps Safely in Production

Before capturing, verify the **exact Tomcat PID**, operator permissions, and output storage. Thread dumps may contain class/method names, file paths, hostnames, exception text, and sensitive config details. Treat dumps as internal data requiring protection.

### 5.1. Identifying the Target JVM

On Linux, for example:

~~~sh
jcmd -l
ps -eo pid,user,etime,command | grep '[o]rg.apache.catalina.startup.Bootstrap'
~~~

Some Tomcat instances run under different Java commands, systemd wrappers, or containers; do not rely solely on grepping `Bootstrap`. Cross-check PID against `CATALINA_BASE`, service manager/container ID, start time, and listening ports.

If a host runs multiple JVMs (other Tomcat instances, build tools, monitoring agents), never run diagnostic commands against an unverified PID.

### 5.2. Using `jcmd Thread.print`

JDK 17/21 HotSpot typically supports:

~~~sh
jcmd 12345 Thread.print -l > /var/secure-diagnostics/tomcat-12345-01.txt
~~~

Here `12345` is an example PID; `-l` prints additional `java.util.concurrent` lock information (ownable synchronizers) when supported. Depending on the JDK, `Thread.print` also accepts `-e` for extended info.

Before running in an unfamiliar environment:

~~~sh
jcmd 12345 help Thread.print
~~~

**Impact:** Oracle classifies `Thread.print` as medium impact depending on thread count. Never capture hundreds of rapid-fire dumps on an overloaded JVM; space them reasonably and account for file write I/O.

### 5.3. Using `jstack` When Appropriate

~~~sh
jstack -l 12345 > /var/secure-diagnostics/tomcat-12345-jstack.txt
~~~

`jstack` prints stacks and concurrent locks, though Oracle marks it experimental/unsupported and recommends `jcmd` for modern JVM diagnostics. Both generally require matching user/permissions with the target JVM process.

If `jcmd`/`jstack` attach is denied, do not attempt unauthorized account switching or drop in unknown agents. Check effective user permissions, attach policies, PID namespaces, OS security settings, and SRE procedures.

### 5.4. Capturing 3 Spaced Dumps

During a live incident, a small sequence like:

~~~sh
jcmd 12345 Thread.print -l > /var/secure-diagnostics/dump-01.txt
sleep 10
jcmd 12345 Thread.print -l > /var/secure-diagnostics/dump-02.txt
sleep 10
jcmd 12345 Thread.print -l > /var/secure-diagnostics/dump-03.txt
~~~

Ten seconds is an **illustrative** interval, not a rigid rule. Fast-moving incidents may benefit from shorter gaps; long-running jobs may need wider gaps. Weigh cost and timing before taking repeated captures.

If services expose PII/secrets in thread names or stack data, restrict file permissions and redact before sharing. Never store dumps in `webapps`, web roots, or any HTTP-downloadable path.

### 5.5. Naming and Storing Dumps

Filenames should indicate instance, PID, timestamp, and sequence:

~~~text
tomcat-orders-prod-node03-pid12345-20261128T100000Z-01.txt
tomcat-orders-prod-node03-pid12345-20261128T100010Z-02.txt
tomcat-orders-prod-node03-pid12345-20261128T100020Z-03.txt
~~~

Attach an incident record containing:

- Host/container/pod identity and JVM PID.
- UTC capture timestamp and OS timezone.
- Tomcat/JDK versions and staging/production environment.
- Request rate, 5xx, p95/p99, and CPU at the same time.
- Effective Connector or Executor configuration.
- Exact tool and command used.

Create a diagnostics directory readable only by operations accounts with sufficient space and proper permissions; avoid shared `/tmp` if system policy prohibits it.

### 5.6. `SIGQUIT` Signal on Linux/Unix

When attach tools fail yet you have permission to signal the Java process, HotSpot typically supports:

~~~sh
kill -QUIT 12345
~~~

The QUIT signal (often `Ctrl+\` in terminals) asks the JVM to print a thread dump to **standard output** or wherever service stdout is redirected. It is **not** `SIGTERM` and normally **does not stop the process**.

Know where stdout goes: systemd journal, `catalina.out`, container logs, or terminal. Under service managers, output files can be huge, log-rotated, or access-restricted.

**Never use `kill -9` to take a dump**: `SIGKILL` terminates the process immediately without producing a normal thread dump. Never send arbitrary signals in production without knowing JVM/OS behavior.

### 5.7. Windows Service

On Windows, Tomcat commonly runs under a Windows Service wrapper rather than a `catalina.bat` console. The safe way to dump is usually `jcmd`/`jstack` from a compatible JDK:

~~~powershell
jcmd -l
jcmd 12345 Thread.print -l > C:\SecureDiagnostics\tomcat-12345.txt
~~~

For Windows Services, verify:

- Actual Java process and service account.
- Operator permissions to read/attach to the JVM.
- Bitness, JDK version, and filesystem permissions on the output path.
- Whether `jcmd` exists in the JRE/runtime image.
- That the output path exists and is not publicly exposed.

`Ctrl+Break` can dump when running interactively in a console, not as a universal trigger for background Windows Services. Do not assume "no dump exists" after trying keyboard shortcuts on a background service.

### 5.8. Containers and Kubernetes

Inside a container, the Java process PID in its namespace may be `1` while having a different PID on the host. `jcmd` generally needs to run **inside the same PID namespace** or via authorized tooling able to attach to the target JVM.

Illustrative example:

~~~sh
# Run inside a container having JDK tools and proper permissions:
jcmd -l
jcmd 1 Thread.print -l
~~~

In Kubernetes, exact options depend on pod security policies, whether images include JDK tools, exec/debug permissions, and namespace sharing. Never assume PID is always `1` in every pod. Check the real PID; minimal JRE-only images may lack `jcmd`.

Printing dumps to container stdout can feed into log aggregation with wider retention and access. Writing to a container file requires authorized extraction and cleanup afterward; never expose a debug HTTP endpoint dumping thread traces to arbitrary callers.

### 5.9. When Attach Fails

Common cases:

| Message or symptom | Likely cause |
|---|---|
| `Unable to attach to target VM` | Different user, attach disabled, different namespace, severely hung JVM |
| `No such process` | Wrong PID, process restarted, or mismatched PID namespace |
| `Command not recognized` | Using a JRE lacking `jcmd` or mismatched JVM/JDK |
| `Permission denied` writing file | Output directory permissions mismatch shell/service user |
| Command returns slowly or times out | JVM overloaded, attach mechanism unresponsive |
| Dump captured yet lacks request workers | Wrong process, differently named shared Executor, or virtual-thread mode |

Check permissions and PIDs first rather than escalating OS privileges needlessly. Avoid untrusted attach tools; diagnostic commands add load, especially on JVMs with thousands of threads.

## 6. Structure of a Traditional HotSpot Thread Dump

Exact formatting depends on JDK, though a platform thread often looks like:

~~~text
"http-nio-8080-exec-27" #103 daemon prio=5 os_prio=0
   tid=0x00007f... nid=0x2a31 waiting on condition
   java.lang.Thread.State: WAITING (parking)
    at jdk.internal.misc.Unsafe.park(Native Method)
    at java.util.concurrent.locks.LockSupport.park(...)
    at java.util.concurrent.locks.AbstractQueuedSynchronizer$ConditionNode.block(...)
    ...

   Locked ownable synchronizers:
    - None
~~~

These fields are an abridged example, not verbatim output from a specific JVM build. Reading them:

- **Thread name**: hints at pool/component.
- **`#103`**: Java thread sequence ID or metadata depending on format.
- **`tid`**: JVM internal thread pointer in some formats.
- **`nid`**: native OS thread identifier (commonly hex on Linux).
- **`java.lang.Thread.State`**: Java-level thread state.
- **`at ...`**: stack frames; the top frame shows current execution/wait point.
- **`- waiting to lock / - locked / parking to wait for`**: monitor and synchronizer clues.
- **`Locked ownable synchronizers`**: `java.util.concurrent` locks the JVM can report.

### 6.1. Read Stacks Top-Down

Example:

~~~text
java.lang.Thread.State: WAITING (parking)
 at jdk.internal.misc.Unsafe.park(Native Method)
 at java.util.concurrent.locks.LockSupport.park(...)
 at java.util.concurrent.CompletableFuture$Signaller.block(...)
 at java.util.concurrent.CompletableFuture.waitingGet(...)
 at java.util.concurrent.CompletableFuture.join(...)
 at com.example.orders.OrderService.loadPrice(OrderService.java:88)
 at com.example.orders.OrderServlet.doGet(OrderServlet.java:47)
 at jakarta.servlet.http.HttpServlet.service(...)
~~~

The bottom frames show the request entering from `HttpServlet` into `OrderService`. The top frames show the worker waiting at `CompletableFuture.join`, without telling why the future hasn't completed. Locate the thread/task responsible for completing the future, executor queue state, and timeouts.

Glancing only at the top line `Unsafe.park` and concluding "Unsafe is broken" is wrong; it is a standard primitive backing many valid waits.

### 6.2. Java Thread ID vs OS Native Thread ID

When matching dumps with `top -H`, Linux TIDs correspond to hex **`nid`**. For instance, `nid=0x2a31` matches a different decimal native thread ID; convert between decimal and hex when aligning with `top`/`pidstat`.

Do not confuse `java.lang.Thread.getId` with native TID. Check tool formats and JDK versions; virtual threads do not maintain a fixed native OS thread ID like platform threads.

### 6.3. System Threads That Are Rarely Root Causes

Names like `Reference Handler`, `Finalizer` (JDK-dependent), `Signal Dispatcher`, `Common-Cleaner`, `Attach Listener`, `GC Thread`, `VM Thread`, or `JIT CompilerThread` normally exist in healthy JVMs. Never conclude the system is hung merely because these sit in `WAITING`.

Focus on **request workers**, **application-managed executors**, **scheduled workers**, **database/HTTP clients**, and **lock owners** tied to the incident timeframe.

## 7. Distinguishing Lock Contention from Deadlock

### 7.1. Lock Contention

Suppose many requests enter a `synchronized` block:

~~~java
public final class InventoryCache {
    private final Object lock = new Object();

    public void update() {
        synchronized (lock) {
            // Brief operation on shared state.
        }
    }
}
~~~

If thread A holds the lock and thread B must wait for A to release it, B shows `BLOCKED`. That is **contention**; if A releases in a few milliseconds, behavior may be completely acceptable.

Contention becomes severe when critical sections are too long or hold locks during DB calls, HTTP calls, sleeps, or other blocking operations:

~~~java
synchronized (lock) {
    // Anti-pattern: holding a monitor across a slow network call.
    remotePricingService.call();
}
~~~

All other requests needing that monitor line up; thread dumps show dozens of `BLOCKED` workers while one owner sits inside a socket read.

### 7.2. Deadlock Is a Dependency Cycle

**Deadlock** occurs when threads block permanently waiting on resources held by other threads in the same group, forming an unbreakable cycle (absent timeouts, interruption, or external intervention).

~~~mermaid
flowchart LR
    A["Thread A holds Lock X"] -->|"waits for Lock Y"| B["Thread B holds Lock Y"]
    B -->|"waits for Lock X"| A
~~~

Illustrative Java example **only for understanding the bug—never run in production**:

~~~java
public final class LockOrderAntiPattern {
    private final Object inventoryLock = new Object();
    private final Object orderLock = new Object();

    public void reserve() {
        synchronized (inventoryLock) {
            synchronized (orderLock) {
                // ...
            }
        }
    }

    public void cancel() {
        synchronized (orderLock) {
            synchronized (inventoryLock) {
                // ...
            }
        }
    }
}
~~~

If both methods run concurrently and each thread acquires one lock then waits for the other, deadlock can occur. This snippet omits thread-creation code and does not guarantee deadlock on every run; it illustrates **inconsistent lock acquisition ordering**.

### 7.3. Identifying Owners and Waiters in a Dump

An abridged stack pair might look like:

~~~text
"http-nio-8080-exec-11"
   java.lang.Thread.State: BLOCKED (on object monitor)
     at com.example.orders.InventoryService.reserve(...)
     - waiting to lock <0x0000000012345678> (a java.lang.Object)
     - locked <0x0000000087654321> (a java.lang.Object)

"http-nio-8080-exec-12"
   java.lang.Thread.State: BLOCKED (on object monitor)
     at com.example.orders.OrderService.cancel(...)
     - waiting to lock <0x0000000087654321> (a java.lang.Object)
     - locked <0x0000000012345678> (a java.lang.Object)
~~~

Compare object identities:

- Thread 11 holds Object `87654321` and waits for Object `12345678`.
- Thread 12 holds Object `12345678` and waits for Object `87654321`.
- Two edges form a wait cycle.

When a dump prints **Found one Java-level deadlock** or an equivalent banner, that is strong evidence of deadlock within the scope the JVM detects. Yet the absence of that banner **does not** prove every liveness hang is free of deadlock.

### 7.4. Detecting Deadlocks with `ThreadMXBean`

`java.lang.management.ThreadMXBean` provides:

~~~java
long[] ids = ManagementFactory
        .getThreadMXBean()
        .findDeadlockedThreads();
~~~

`findDeadlockedThreads` detects cycles among platform threads waiting on object monitors and ownable synchronizers when supported by the JVM. `findMonitorDeadlockedThreads` is narrower: object monitors only.

These APIs do not detect every deadlock type: application-logic deadlocks, database locks, distributed service cycles, semaphores lacking clear monitor cycles, or cycles involving virtual threads per JDK 21 documentation limits.

### 7.5. Sample Code to Inspect Owners via `ThreadInfo`

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public final class DeadlockInspector {
    public static void main(String[] args) {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        long[] deadlocked = bean.findDeadlockedThreads();

        if (deadlocked == null || deadlocked.length == 0) {
            System.out.println("No platform-thread deadlock detected");
            return;
        }

        ThreadInfo[] details =
                bean.getThreadInfo(deadlocked, true, true);
        for (ThreadInfo info : details) {
            if (info != null) {
                System.out.println("Thread: " + info.getThreadName());
                System.out.println("Waiting lock: " + info.getLockName());
                System.out.println("Lock owner: " + info.getLockOwnerName());
                System.out.println(info);
            }
        }
    }
}
~~~

**Important:** running this `main` via `java` as a new process only inspects that new process's JVM. To inspect Tomcat, execute inside the target authorized JVM or query the Threading MXBean over a secured JMX connection. Never expose a public servlet letting any client trigger deadlock detection on a production JVM.

### 7.6. Fixing Deadlocks

Remedies depend on business logic and typically include:

1. Enforcing a consistent global lock order (e.g., always acquire `inventoryLock` before `orderLock`).
2. Shortening critical sections; never hold locks during slow I/O.
3. Using concurrent data structures where design permits.
4. Using `tryLock` with timeouts when appropriate, properly handling failure/state rollback.
5. Separating resource ownership and avoiding bidirectional callbacks under the same lock.
6. Writing concurrency tests exercising interleavings to verify no cycles form.

**Never** try to fix deadlocks by raising `maxThreads`: new workers will simply pile onto the same deadlocked locks, wasting memory and queues.

## 8. `ReentrantLock`, `Condition`, `Semaphore`, and `CompletableFuture`

Not every lock wait displays as `BLOCKED`. Popular concurrency utilities built on `AbstractQueuedSynchronizer` (AQS) use `LockSupport.park`, placing threads in `WAITING` or `TIMED_WAITING`.

| Primitive | Stack signature often seen | Investigation path |
|---|---|---|
| `synchronized` monitor | `BLOCKED`, `waiting to lock`, `locked` | Find monitor owner and cycle |
| `ReentrantLock.lock` | `AQS.acquire`, `LockSupport.park` | Find thread holding `ReentrantLock` and its critical section |
| `Condition.await` | `AQS.ConditionObject.await` | Who signals? Can condition predicate ever become true? |
| `Semaphore.acquire` | `AQS.acquireSharedInterruptibly` | Who holds permits? Are permits released in `finally`? |
| `CountDownLatch.await` | `CountDownLatch.await` | Which tasks never called `countDown`? |
| `CompletableFuture.join/get` | `CompletableFuture.waitingGet`, `Signaller.block` | Which future hasn't completed? Are tasks running on its Executor? |
| `FutureTask.get` | `FutureTask.awaitDone` | Was the task scheduled/executed? |
| `BlockingQueue.take` | `LinkedBlockingQueue.take`, `ArrayBlockingQueue.take` | Idle worker or dead producer? |
| `ScheduledThreadPoolExecutor` | `DelayedWorkQueue.take` | Scheduler waiting for next run is normal |

### 8.1. Waiters Do Not Always Identify Owners

For Java monitors, dumps often list `waiting to lock` and owner. For `CompletableFuture` or `CountDownLatch`, "who will complete it / which worker holds the permit" is rarely present in the output. Inspect the **entire dependency system**:

- Which executor received the task?
- Queue depth, active threads, rejected tasks?
- Is the task blocked elsewhere?
- Are timeouts/cancellations configured?
- Is there a code path that never completes the future or calls `countDown`?

### 8.2. Task-Starvation Deadlock in the Same Bounded Pool

Anti-pattern example:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(1);

Future<String> outer = executor.submit(() -> {
    Future<String> inner =
            executor.submit(() -> "done");
    return inner.get(); // Waiting on a task queued right behind itself.
});
~~~

The pool has 1 worker: `outer` occupies the worker and waits on `inner`; `inner` sits in the queue and cannot run. This is a **thread-starvation deadlock** and may not appear as a Java monitor deadlock in `ThreadMXBean` because no monitor/synchronizer cycle is recognized by the tool.

Fix: never synchronously wait on a task submitted to the same bounded executor; use proper async continuations, separate executors by workload boundary, or design acyclic task dependencies.

### 8.3. Should Every `WAITING` Thread Be Woken Up?

No. A worker normally sitting in `BlockingQueue.take` when idle is healthy. Ask: "At the time of 503 responses, how many request workers were busy and what were their stacks?"

A dump showing 100 `WAITING` threads at a task queue signals an idle pool; a dump showing 100 `WAITING` threads inside JDBC pool borrow signals DB connection exhaustion.

## 9. Detecting Tomcat Request-Processing Thread Exhaustion

### 9.1. Typical Picture When a Worker Pool Saturates

A Tomcat NIO app using an internal pool with `maxThreads=200` may show:

~~~text
JMX ThreadPool (http-nio-8080):
  currentThreadCount = 200
  currentThreadsBusy = 200
  maxThreads = 200

HTTP telemetry:
  request p99 = 28 seconds
  upstream 504 = rising
  JVM CPU = 35%
~~~

**Worker saturation does not require high CPU.** If most workers wait on network I/O, the database pool, or locks, CPU can stay low while active request workers hit the ceiling.

### 9.2. Procedure Linking Dumps to JMX

1. Identify the **actual** Connector or shared Executor serving requests.
2. Read `currentThreadsBusy`/`currentThreadCount`/`maxThreads` (when an internal pool applies).
3. Capture 3 thread dumps while saturation is actively occurring.
4. Filter thread names matching that worker pool.
5. Group by stack pattern: JDBC borrow, socket read, lock contention, CPU loops, idle queue wait.
6. Count how many workers sit in each group; compute percentages against busy workers, not all JVM threads.
7. Cross-check HTTP latency, retries, status codes, and downstream metrics.
8. Pick the root cause and fix the right pool/timeout/logic.

Example:

~~~text
200 busy workers:
  120 at DataSource.getConnection()
   55 at remotePriceClient.execute()
   20 at synchronized(InventoryCache)
    5 doing CPU validation
~~~

This breakdown points strongly toward JDBC pool and HTTP downstream bottlenecks. Do not declare all 200 deadlocked; check each group's cause and the lock owners' stacks.

### 9.3. `maxThreads` `-1` When a Connector Uses a Shared Executor

With `server.xml`:

~~~xml
<Executor name="sharedWorkers"
          maxThreads="240"
          namePrefix="tomcat-shared-" />
<Connector port="8080" executor="sharedWorkers" />
~~~

Connector `maxThreads` via JMX may report `-1`. This does not mean "negative threads" or a broken configuration: Tomcat flags that the Connector's internal `maxThreads` attribute does not apply. Inspect the Executor MBean and worker prefix `tomcat-shared-`.

If two Connectors share one `Executor`, traffic on one Connector can starve services on the other Connector. During triage, never look solely at one port's request rate.

### 9.4. Busy Workers Yet Few `RUNNABLE` Threads in Dump

A request-processing worker can sit in `WAITING`/`TIMED_WAITING` while waiting on:

- JDBC pool borrow.
- Remote HTTP call/response.
- `CompletableFuture.join`.
- Java monitors/locks.
- `Thread.sleep` from retry/backoff or bad code.

Thus **busy** means the worker is assigned to an active request, not that every busy worker has Java state `RUNNABLE`. Group thread dumps by stack and work source, not merely counting `RUNNABLE`.

### 9.5. Do Not Confuse HTTP Request Concurrency with Connection Count

Tomcat NIO can keep thousands of keep-alive connections open with only a few hundred request workers. High `maxConnections` does not expand parallel Servlet execution beyond `maxThreads`.

If raising `maxThreads` has no effect, look for a shared Executor, queue backlog, DB pool, remote timeout, or locks. Some requests may also be in async mode or WebSocket rather than holding a worker under the synchronous model.

### 9.6. Queue Buildup and Head-of-Line Blocking

Thread dumps do not display connections waiting in kernel socket queues or listen backlogs. Under overload:

~~~mermaid
flowchart LR
    I["Incoming requests"]
    N["Connector accept / processing queue"]
    W["All workers busy"]
    D["Workers waiting on DB/HTTP/lock"]
    I --> N --> W --> D
    D -.->|"Slow results"| W
~~~

When queues grow, clients can time out before the Servlet even starts. Queue wait time **does not always appear inside Servlet SERVER spans**. Combine proxy timings, access log durations, and Executor/Connector metrics to separate pre-dispatch queue time.

## 10. JDBC Pool Exhaustion in Thread Dumps

A Servlet can look up JNDI and obtain a `DataSource` cleanly, yet stall at `getConnection` when the pool is exhausted.

### 10.1. Illustrative Stack Pattern

~~~text
"http-nio-8080-exec-78" ...
   java.lang.Thread.State: WAITING (parking)
    at jdk.internal.misc.Unsafe.park(Native Method)
    at java.util.concurrent.locks.LockSupport.park(...)
    at java.util.concurrent.locks.AbstractQueuedSynchronizer$ConditionObject.await(...)
    at org.apache.commons.pool2.impl.GenericObjectPool.borrowObject(...)
    at org.apache.tomcat.dbcp.dbcp2.PoolingDataSource.getConnection(...)
    at com.example.orders.OrderRepository.findOrder(OrderRepository.java:42)
    at com.example.orders.OrderServlet.doGet(OrderServlet.java:63)
~~~

This stack is simplified for readability; exact frames vary by Tomcat DBCP version and pool library. If the app uses HikariCP or Tomcat JDBC Pool, class/frame names differ.

**Meaning:** the request worker reached repository code yet could not acquire a `Connection`. This is a JDBC pool wait—not proof that the current SQL query is slow, since the DB may never have received the query yet.

### 10.2. Different Root Causes Behind the Same Stack

| Possibility | Data to gather |
|---|---|
| Connection leak | Active connections never return to idle; stacks retain connections without closing |
| Long queries/transactions | Slow DB queries, long transactions, and held connections |
| `maxTotal` too low | DB connection capacity, request concurrency, pool metrics |
| Multiple Contexts/nodes sharing DB quota | Sum of `maxTotal` across all pools exceeds DB `max_connections` |
| Database slow creating new connections | DNS/TCP/TLS/auth handshakes, connection timeout |
| Health checks/monitoring competing for pool | Rising probe frequency, heavy connection acquisition |

Adjust limits only after measuring pool active/idle/waiters and DB health. Raising Tomcat `maxThreads` simply multiplies threads fighting over the same pool.

### 10.3. Finding Which Thread Holds a `Connection`

This is tricky: a thread dump rarely tells you directly which request owns a pooled `Connection`. Use:

- Pool metrics (active/idle, borrow waits, pool size).
- Controlled connection leak detection or abandoned connection logging.
- Sanitized JDBC statement/transaction tracing.
- DB session/lock monitoring matched to app connection identity.
- Source code audits for `try-with-resources`.

Good code example:

~~~java
try (Connection conn = dataSource.getConnection();
     PreparedStatement ps = conn.prepareStatement(
             "SELECT status FROM orders WHERE id = ?")) {
    ps.setLong(1, orderId);
    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            return rs.getString(1);
        }
    }
}
~~~

`try-with-resources` guarantees the `Connection` returns to the pool upon exiting the block even if an exception is thrown. Never store a `Connection` in a singleton/static field shared across Servlet requests.

### 10.4. Pool Timeout Differs from Connector Timeout

If a request waits 30 seconds to borrow a connection before throwing `SQLException`, inspect the pool borrow wait (e.g., DBCP `maxWaitMillis`) and transaction/query timeouts. Tomcat Connector `connectionTimeout`/`keepAliveTimeout` do not replace JDBC pool or DB driver timeouts.

In production, align timeouts within the end-to-end request budget. If the reverse proxy times out at 20 seconds while JDBC pool borrow waits 60 seconds, Tomcat workers keep waiting long after clients gave up.

## 11. HTTP Downstream and Socket I/O Waits

Workers may be calling `pricing-service` or `authentication-service`:

~~~text
"http-nio-8080-exec-81"
   java.lang.Thread.State: RUNNABLE
    at sun.nio.ch.SocketDispatcher.read0(Native Method)
    at sun.nio.ch.SocketDispatcher.read(...)
    at sun.nio.ch.NioSocketImpl.implRead(...)
    at java.net.Socket$SocketInputStream.read(...)
    at com.example.client.PricingClient.loadPrice(...)
    at com.example.orders.OrderService.checkout(...)
~~~

Do not interpret `RUNNABLE` inside `socketRead` as CPU-bound. It is waiting for bytes from the peer/HTTP client stack. Check:

- HTTP client DNS/connect/read timeouts.
- CLIENT and downstream SERVER trace spans.
- Proxy/network metrics and HTTP client connection pool occupancy.
- Retry counts and retry budgets.
- Per-thread CPU time/JFR to confirm whether CPU is actually consumed.

### 11.1. Three Types of HTTP Client Timeouts

| Timeout | Waiting on | Dump clue |
|---|---|---|
| Connection acquisition | Borrowing connection from HTTP client pool | Often `WAITING`/parking inside client pool |
| TCP connect/TLS handshake | Establishing a new connection | `connect`/`SSLSocket`/handshake frames |
| Read/response timeout | Data or response from downstream | Socket read, HTTP client response wait |

Do not bump all three simply because every error says "timeout." Measure the exact waiting phase via metrics or spans and confirm whether downstream is timing out, congested, or leaking connections.

### 11.2. Retry Amplification Exhausts Threads

If a normal user request makes 1 remote call yet the library retries 3 times, a slow downstream holds workers far longer and multiplies concurrent calls. Under concurrent load, workers and connections saturate rapidly.

Check:

1. Retry count, backoff, and per-attempt timeout.
2. Overall request deadline across proxy/Servlet.
3. Cancellation when clients disconnect.
4. Circuit breaker/bulkhead policies.
5. Idempotency for side-effecting operations.

Never add unlimited retries to "beat network errors"; it hammers an already overloaded downstream harder.

## 12. CPU-Bound Threads: When `RUNNABLE` Is Actually the Problem

If JVM CPU hits 90–100% while request latency spikes, locate the threads burning CPU rather than counting all `RUNNABLE` threads generically.

### 12.1. Correlating Java Dumps with Native Thread CPU

On Linux, you can run:

~~~sh
top -H -p 12345
~~~

or an equivalent OS tool to view CPU per native thread. Convert Linux decimal TID to hex to match `nid` in the HotSpot dump. For example:

~~~text
OS TID (decimal): 10801
OS TID (hex):     0x2a31
HotSpot dump:     nid=0x2a31
~~~

This illustrates correlation; never confuse process PID with thread TID. On Windows, use OS/JVM tools capable of showing per-thread CPU and matching native IDs.

### 12.2. Busy Loop Symptoms

~~~text
"http-nio-8080-exec-22" ... RUNNABLE
    at com.example.orders.DiscountRule.calculate(DiscountRule.java:117)
    at com.example.orders.OrderService.checkout(OrderService.java:65)
    at com.example.orders.OrderServlet.doPost(OrderServlet.java:47)
~~~

If across three dumps spaced 10 seconds apart the same thread sits in `DiscountRule.calculate` while the OS reports heavy sustained CPU on that thread, suspect a busy loop, heavy algorithm, or retry spin.

However, seeing the same frame across 30 seconds alone does not prove a loop; it could be a native call, blocking operation, or coincidental sampling. Verify with JFR CPU method profiling or `async-profiler` per policy.

### 12.3. CPU-Bound vs I/O-Bound Signatures

| Signal | CPU-bound | I/O-bound |
|---|---|---|
| JVM CPU | Typically high | Often low |
| Stack | App compute, regex, serialization, crypto | Socket read, JDBC borrow, `Future.get` |
| Per-thread CPU time | Rises sharply over interval | Rises little while wall time climbs |
| Potential fixes | Optimize algorithm, cut contention, cache properly | Timeouts, pool capacity, downstream health, async |

If high CPU comes from GC, application thread dumps alone are insufficient: inspect GC logs, JFR GC events, heap occupancy, and allocation pressure.

## 13. Reading Multiple Dumps: Detecting Stalls vs Progress

One dump captures only a single instant. For intermittent issues, trigger dumps when p99 spikes, CPU jumps, or JMX busy threads approach ceilings.

### 13.1. Tracking the Same Thread Over Time

Example:

| Time | Thread `exec-45` | Interpretation |
|---|---|---|
| T0 | `CompletableFuture.join` at `OrderService.java:88` | Waiter observed |
| T0+10s | Same stack, same future path | Possibly prolonged wait |
| T0+20s | Same stack, no timeout yet | Locate future producer/completer |

If thread IDs change across dumps because pools recycle threads or processes restart, identical thread names alone do not prove the same unit of work. In thread pools, the same worker runs sequential requests; correlate with access logs, controlled trace/request IDs, and timestamps.

### 13.2. Stack Fingerprinting

To group threads waiting on the same thing, pick meaningful frames:

~~~text
Tomcat worker -> OrderRepository.findOrder -> DBCP.borrowObject
Tomcat worker -> OrderService.loadPrice -> SocketDispatcher.read0
Tomcat worker -> OrderService.checkout -> CompletableFuture.join
Tomcat worker -> InventoryCache.update -> waiting to lock <...>
~~~

Do not group solely on the top frame `Unsafe.park`: completely unrelated primitives share that top frame. Include enough frames to identify the business operation.

### 13.3. A Snapshot Is Not a Continuous Trace

A thread can execute dozens of tasks between two dumps; seeing the same stack twice shows recurrence at two timestamps, not proof that the thread **never left that frame** in between.

For exact timelines of lock contention, `JavaMonitorBlocked`, thread parks, and CPU-consuming methods, pair dumps with JFR sampling/events.

### 13.4. Do Not Judge Duration by Stack Depth

A 40-frame stack trace does not mean an operation is slower than a 10-frame stack. Stack depth reflects active call nesting, not execution time.

To locate critical paths, combine tracing, CPU profiling, and pool/network timings with dumps.

## 14. Combining JMX `ThreadMXBean` and Tomcat MBeans

JMX supplies continuous metrics showing when to trigger a thread dump.

### 14.1. JVM `java.lang:type=Threading`

`Threading` MXBean commonly exposes:

~~~text
ThreadCount
PeakThreadCount
DaemonThreadCount
TotalStartedThreadCount
CurrentThreadCpuTime
ThreadCpuTimeEnabled (if supported by JVM)
~~~

`ThreadMXBean` supports deadlock detection and `dumpAllThreads` with `lockedMonitors`/`lockedSynchronizers`, yet in JDK 21 traditional `ThreadMXBean` APIs focus on **platform threads** and omit unmounted virtual threads.

### 14.2. Tomcat `ThreadPool` and `GlobalRequestProcessor`

Common MBeans:

~~~text
Catalina:type=ThreadPool,name="http-nio-8080"
Catalina:type=GlobalRequestProcessor,name="http-nio-8080"
~~~

Exact names vary by Connector, Engine/Service, and Tomcat version. Discover via `ObjectName` patterns first:

~~~text
Catalina:type=ThreadPool,*
Catalina:type=GlobalRequestProcessor,*
Catalina:type=Executor,*
~~~

Key metrics:

| Metric | Interpretation |
|---|---|
| `currentThreadsBusy` | Gauge of busy threads in that pool |
| `currentThreadCount` | Existing worker threads in the pool |
| `maxThreads` | Configured cap when applicable to that pool type |
| `requestCount` | Counter of processed requests; resets on restart |
| `errorCount` | Error counter per request processor implementation |
| `processingTime` | Cumulative processing time, not current latency |

When a Connector uses a shared Executor or virtual-thread Executor, read the Executor's MBean/metrics rather than dividing by Connector `maxThreads = -1`.

### 14.3. Aligning Telemetry Around Dumps

~~~text
10:00:00  currentThreadsBusy=60;  p99=250 ms
10:05:00  currentThreadsBusy=195; p99=8s
10:05:03  thread dump #1
10:05:13  thread dump #2
10:05:23  thread dump #3
10:05:30  pool waiters=150; DB CPU normal
~~~

If all dumps show workers in `getConnection` while pool metrics report zero idle connections, focus strongly on the JDBC pool/connection leaks. If 195 busy workers sit in `SocketDispatcher.read` to `pricing-service`, prioritize that downstream.

### 14.4. Rising Thread Count Does Not Prove a Thread Leak

An executor spawning workers up to `maxThreads` under load spike is normal. After traffic drops, some idle threads stay alive per `minSpareThreads`/idle policy.

A thread leak manifests as scheduler/custom-executor threads climbing continuously across deploys/requests without shutting down. Compare thread names, creation stacks, Context reload timestamps, and stack signatures rather than reacting to a single jump.

## 15. Java 21 Virtual Threads: Dump the Right Type to See the Issue

Java 21 includes virtual threads as a standard feature. Tomcat 10.1 supports `StandardVirtualThreadExecutor` or virtual-thread Connector setups depending on release.

A virtual thread is a `java.lang.Thread` mounted onto a **carrier platform thread** by the JVM scheduler when running. When a virtual thread blocks on supported I/O, it unmounts, freeing the carrier for another virtual thread. Hence tens of thousands of virtual threads do not map to tens of thousands of OS threads.

### 15.1. Traditional Dumps vs Virtual-Thread Dumps

| Tool/API | What JDK 21 shows | Limitations |
|---|---|---|
| `jcmd PID Thread.print` | Platform threads and mounted virtual threads per HotSpot dump behavior | Not a full list of parked virtual threads |
| `jcmd PID Thread.dump_to_file` | Specialized dump including platform and virtual threads (text/JSON) | Lacks full lock/native detail and does not auto-detect deadlocks |
| `ThreadMXBean.dumpAllThreads` | Platform threads | Does not list all virtual threads |
| `ThreadMXBean.findDeadlockedThreads` | Supported cycles among platform threads | Does not detect cycles involving virtual threads |
| JFR virtual-thread events | Enabled/recorded virtual-thread events | Not an instantaneous full snapshot of all tasks |

Therefore, if Tomcat runs virtual threads and a traditional dump shows only a few `WAITING` `ForkJoinPool` carrier threads, **do not conclude there is no pending work**. Thousands of virtual threads may be parked waiting on the DB pool or network invisible in traditional dumps.

### 15.2. Capturing a Virtual-Thread Dump with `jcmd`

Oracle JDK 21 documents:

~~~sh
jcmd 12345 Thread.dump_to_file -format=json /var/secure-diagnostics/vthreads-12345.json
~~~

Plain/text format flags vary slightly by JDK/man page across updates. Check syntax on the actual JVM:

~~~sh
jcmd 12345 help Thread.dump_to_file
~~~

The example uses JSON to avoid plain/text naming discrepancies. Target paths must be writable by the JVM diagnostic command per implementation; avoid unintentionally overwriting existing files.

Per Oracle's virtual-threads documentation, `Thread.dump_to_file` lists live threads including virtual threads yet **is not a stop-the-world consistent JVM snapshot**. Output carries per-thread timestamps, lacks object addresses and JNI/heap stats of traditional HotSpot dumps, and **performs no automatic deadlock detection**.

### 15.3. JDBC Pool Waits Can Still Be the Bottleneck

Virtual threads scale blocking-I/O task counts, yet add zero `Connection`s to a `DataSource` pool and do not speed up the database. If 10,000 virtual threads simultaneously wait on a 30-connection pool, the bottleneck remains DB/pool contention.

Instead of treating 10,000 virtual threads like 10,000 "exhausted" OS threads, inspect:

- How many virtual threads wait on which operation groups.
- DB pool active/idle/waiters and transaction durations.
- CPU/carrier utilization, scheduler queues, and stalled tasks.
- Memory pressure and `ThreadLocal`/resource allocations.
- Request rate/latency and overall system backpressure.

**Virtual threads should not be pooled** like platform workers: per JDK 21 guidance, one virtual thread represents one task, while concurrency against scarce resources should be bounded via pools/semaphores/bulkheads on the resource itself.

### 15.4. Pinning in Java 21

On JDK 21, a virtual thread can become **pinned** to its carrier when blocking inside a `synchronized` block/method or native/foreign code; the carrier cannot serve other virtual threads while pinned.

Pattern to watch:

~~~java
private final Object lock = new Object();

public void loadRemotePrice() {
    synchronized (lock) {
        // Anti-pattern when long blocking I/O occurs under a monitor.
        pricingClient.readPrice();
    }
}
~~~

If a `synchronized` block is brief and rarely blocks, it may not need changes. If critical sections hold monitors across frequent or lengthy blocking I/O, pinning can throttle virtual-thread scheduler throughput.

### 15.5. Detecting Virtual-Thread Pinning

JDK 21 includes the JFR event:

~~~text
jdk.VirtualThreadPinned
~~~

Oracle documents a default threshold of 20 ms when enabled. On JDK 21 you can also try the diagnostic property:

~~~text
-Djdk.tracePinnedThreads=short
~~~

or `full` in appropriate diagnostic environments per JDK 21 guidance; enabling it can flood logs, so never leave it on indefinitely in production.

In newer JDKs, virtual-thread internals and pinning behavior have evolved. Do not mechanically apply Java 21 pinning rules to JDK 26/27; verify against the actual JDK version.

### 15.6. Common Misconceptions

| Wrong claim | Accurate understanding |
|---|---|
| "Every virtual thread is an OS thread." | Virtual threads multiplex onto carrier platform threads |
| "`ThreadMXBean` shows 200 threads so only 200 tasks exist." | Platform `ThreadMXBean` may omit virtual threads |
| "No deadlock report means virtual threads have no deadlocks." | Legacy detection misses cycles involving virtual threads |
| "Virtual threads prevent connection pool exhaustion." | DB pools remain an independent limit |
| "More virtual threads give more CPU." | CPU/DB/network capacity does not grow automatically |
| "`RUNNABLE` carrier = CPU bottleneck." | Verify carrier/workload CPU usage and stacks/JFR |

## 16. JDK Flight Recorder (JFR) for Time Context and Root Causes

A thread dump is a snapshot; JFR records JVM events/profiles over time, helping uncover:

- Thread park durations or Java monitor blocked events.
- CPU execution samples.
- Allocation pressure and GC pauses.
- File/socket I/O events per configuration.
- Virtual thread pinning or scheduler issues on supporting JDKs.

### 16.1. Starting a Controlled Recording

Example on a JFR-capable JDK:

~~~sh
jcmd 12345 JFR.start name=incident_threads settings=profile duration=60s filename=/var/secure-diagnostics/tomcat-incident.jfr
~~~

This is a short recording for staging or approved production troubleshooting, not a command to fire blindly. Check permissions, disk space, and overhead. `settings=profile` captures more events than `default`, so assess load before running on saturated systems.

Open `.jfr` files in JDK Mission Control (JMC) or compatible JFR tools to inspect thread states, Java Monitor Blocked, Execution Samples, and I/O timelines. Exact events depend on recording configuration and JDK version.

### 16.2. Printing Selected Events from JFR

Example checking recorded events:

~~~sh
jfr summary /var/secure-diagnostics/tomcat-incident.jfr
jfr print --events jdk.JavaMonitorEnter,jdk.ThreadPark /var/secure-diagnostics/tomcat-incident.jfr
~~~

Absence of an event **does not prove lock contention did not happen**: thresholds may be too high, event types disabled, or the recording missed the incident window.

### 16.3. Comparing `Thread.print`, JFR, Heap Dump, and CPU Profiler

| Tool | Best suited for | Cautions |
|---|---|---|
| `Thread.print` | Quick inspection of stacks, monitors, locks | Snapshot only; impact scales with thread count |
| `Thread.dump_to_file` (virtual) | Listing virtual-thread workloads | Does not replace traditional dump deadlock detection |
| JFR | Timelines, CPU samples, monitor/park events | Recording settings and overhead |
| CPU profiler | CPU-burning methods and hotspots | Sampling accuracy/security/impact |
| Heap dump | Retained objects, memory leaks, classloader refs | Huge files, contains sensitive data |
| JMX metrics | Tracking thread/pool trends | No per-request stacks |

Never capture a huge heap dump just to see a request's stack when a thread dump/JFR suffices. Heap dumps carry separate disk/memory impact and personal-data exposure risks.

## 17. Thread Dumps and Memory / Native Thread Exhaustion

A Tomcat JVM uses more than heap; platform threads require native stacks and OS/JVM structures. Spawning excessive platform threads or leaking threads can stop thread creation even while heap remains free.

### 17.1. Unable to Create Native Thread

Possible error message:

~~~text
java.lang.OutOfMemoryError: unable to create native thread
~~~

This differs from:

~~~text
java.lang.OutOfMemoryError: Java heap space
~~~

Native thread failure can stem from OS process/thread limits, container `pids.max`, cgroup constraints, native memory/stack pressure, or runaway thread creation by the app.

### 17.2. Signs of a Thread Leak

Suppose a WAR creates a `ScheduledExecutorService` on every request without shutting it down. Hours later dumps show:

~~~text
pool-41-thread-1
pool-42-thread-1
pool-43-thread-1
...
pool-350-thread-1
~~~

Many workers sit in `TIMED_WAITING` on a scheduler queue. Those threads **do not prove a deadlock**; the bug is their count climbing steadily unrelated to traffic and never being released after requests/Contexts finish.

Compare dumps over time, startup/redeploy logs, thread counts, RSS/native memory, OS limits, and source code creating executors.

### 17.3. Proper Lifecycle Fixes

If an app needs a scheduled job:

1. Create one application-scoped scheduler rather than one per request.
2. Document ownership and executor lifecycle explicitly.
3. Shutdown/cancel inside `ServletContextListener.contextDestroyed` or equivalent lifecycle hook.
4. Retain no webapp `ThreadLocal`/references after undeploy.
5. Ensure tasks do not hold JDBC `Connection`/HTTP response objects overly long.
6. Compare thread counts before/after multiple staging redeployments.

Never blindly raise `-Xmx` to cure `unable to create native thread`. Raising heap can actually shrink remaining native memory inside a container limit and worsen the problem.

### 17.4. Thread Stacks and `-Xss`

Platform threads consume stack memory per JVM/OS settings. `-Xss` affects Java thread stack size, yet **should not be blindly slashed** to squeeze more threads: overly small stacks trigger `StackOverflowError` and fail to cure thread leaks.

Set thread pool caps, resource budgets, and monitor native memory alongside heap/GC. OS limits differ per JVM/process, especially inside containers.

## 18. Thread Dumps and HTTP Async / WebSocket

With Servlet async, a request can call `AsyncContext.startAsync` and return the request worker to the pool. The HTTP response stays open while that worker idles ready for new tasks.

Therefore:

- Do not equate active HTTP requests with busy platform workers in async modes.
- Inspect the Executor or framework task threads executing async business logic.
- Check queue sizes, `asyncTimeout`, `onTimeout`/`onError`/`onComplete`, and lifecycle hooks.
- When clients time out while background tasks keep running, dumps still show tasks waiting on I/O.

With WebSocket, upgraded long-lived connections do not continuously tie up request workers, especially under NIO. Track WebSocket sessions and heartbeats via dedicated metrics; do not treat thread count as WebSocket connection count.

### 18.1. Blocking on `CompletableFuture` in a Servlet Defeats Async

If code runs:

~~~java
CompletableFuture<Result> future = service.executeAsync();
Result result = future.join();
~~~

directly on the request worker, the worker blocks until the future completes. Creating a future does not make the Servlet request asynchronous. Inspect stacks and framework behavior, and use `AsyncContext`/async response APIs properly when needed.

### 18.2. Thread Dumps Do Not Show Logical Request Identity

A background task can run after an HTTP response finishes. Triage requires correlation via sanitized logs/traces/request IDs rather than assuming every `TaskExecutor` stack belongs to an open HTTP request.

## 19. From Dump to Root Cause: Evidence-Based Classification

| Category | Typical dump appearance | Additional evidence | Resolution direction |
|---|---|---|---|
| Idle Tomcat worker | `WAITING` in `TaskQueue.take` | Low `currentThreadsBusy` | Normal; not a bug |
| Java monitor contention | `BLOCKED`, `waiting to lock` | Owner holding lock long | Shrink critical section; move blocking I/O out of locks |
| Java deadlock | Cycle of `waiting to lock`/`locked`, deadlock banner | `ThreadMXBean`, repeated dumps | Fix lock ordering or dependency cycle |
| JDBC pool wait | `WAITING` in `borrowObject`/`getConnection` | Pool active=max, high waiters | Close `Connection`s, fix slow SQL, size capacity |
| HTTP client wait | Socket read / HTTP pool acquire | Downstream latency, retries, timeouts | Fix network/client pooling/deadlines |
| CPU spin | `RUNNABLE` in app compute | Per-thread CPU spikes, JFR samples | Optimize algorithm or break busy loop |
| Executor starvation | `Future.join/get` on executor task | Queue holds inner tasks, workers busy | Remove nested synchronous waits |
| Native thread exhaustion | Many custom threads/schedulers | OS pids/nproc limits, native memory | Fix lifecycles, use bounded executors |
| Virtual-thread carrier pinning | Virtual tasks blocking inside `synchronized` | JFR `VirtualThreadPinned` | Avoid long blocking inside monitors on affected JDKs |
| GC pauses | Latency spikes hard to pin to stacks | GC logs, JFR GC pause events | Investigate allocations/heap/GC |
| Connector/backlog | Timed-out requests absent from Servlet stacks | Proxy/Connector/OS queue metrics | Handle upstream saturation, `maxConnections` |

**Never fix based on one symptom alone.** A handful of `BLOCKED` threads does not prove an outage; consider counts, durations, root owners, traffic load, and business request impact.

## 20. Five Practical Scenarios on Tomcat Systems

### 20.1. Scenario A: 200 Busy Workers Yet Only 30% CPU

**Assumptions:** Tomcat internal Connector `maxThreads=200`, `currentThreadsBusy=200`, request p99=20s, CPU=30%. Three dumps show:

~~~text
120 workers: getConnection / GenericObjectPool.borrowObject
 50 workers: HTTP response read from pricing-service
 20 workers: inventoryLock (BLOCKED)
 10 workers: CPU compute
~~~

Reasoning steps:

1. Do not mistake 200 busy workers for 200 CPU-intensive threads.
2. Check JDBC pool active/idle/waiters and `maxTotal`.
3. Check whether the 50 outbound calls hit the same endpoint/timeouts.
4. For the 20 `BLOCKED` threads, locate the lock owner; is the owner waiting on JDBC/HTTP?
5. Link the chain: a `synchronized` section holding the lock across DB calls can cascade all three groups together.
6. Review timeout budgets, connection lifetimes, and critical sections.

**Takeaway:** if the lock owner is blocked on the DB pool, raising `maxThreads` sends even more requests competing for DB and locks with little benefit. Fix the overly long lock hold, connection leak/pool contention, and downstream waits.

### 20.2. Scenario B: 503s After Switching to a Shared Executor

**Assumptions:** Before refactoring, port 8080 had internal `maxThreads=200`. After refactoring, Connectors 8080 and 8443 share an `Executor` with `maxThreads=240`.

When 8443 traffic surges, 8080 slows down, while the dashboard shows Connector 8080 `maxThreads=-1` and operators assume the configuration broke.

Investigation:

- Check `server.xml` to identify the real executor.
- Search dumps for thread names `tomcat-shared-*`.
- Inspect the `sharedWorkers` JMX Executor MBean.
- Group calls by port/URI in logs or traces, not just thread names.
- Inspect queue depth, rejected tasks, and combined load from both Connectors.

**Takeaway:** `maxThreads=-1` on a Connector is normal behavior for a shared Executor; the real pool bottleneck sits in the shared Executor serving multiple Connectors.

### 20.3. Scenario C: App Hangs Due to Future Waiting on Its Own Executor

**Assumptions:** A scheduled workload runs on a bounded executor with max=4; all four workers run outer tasks, each submitting an inner task to the same executor and calling `Future.get()` without a timeout.

Three dumps show:

~~~text
pool-worker-1: FutureTask.get()
pool-worker-2: FutureTask.get()
pool-worker-3: FutureTask.get()
pool-worker-4: FutureTask.get()
~~~

The queue holds four unstarted inner tasks. Java monitor deadlock detectors report nothing.

Correct diagnosis: **executor thread starvation / dependency deadlock**. Eliminate nested synchronous waits or redesign the executor/dependency graph rather than waiting for JVM monitor deadlock detection.

### 20.4. Scenario D: Each WAR Redeploy Adds 20 Threads

**Assumptions:** Every `orders.war` deploy creates a 20-thread `ScheduledExecutorService` without calling `shutdown` in `contextDestroyed`.

Dumps over time show:

~~~text
Before deploy:        230 live platform threads
After deploy 1:       250
After deploy 2:       270
After deploy 3:       290
~~~

Threads sit in `TIMED_WAITING` at `ScheduledThreadPoolExecutor.DelayedWorkQueue.take`. No deadlock exists. Yet thread count climbs steadily at constant traffic alongside webapp classloader leak warnings.

Fix: locate where the executor is created, assign clear ownership/lifecycle, shut down cleanly on Context destruction, cancel pending tasks, and verify across multiple redeploy cycles.

### 20.5. Scenario E: Many Virtual Threads Yet Few Workers in Traditional Dump

**Assumptions:** Tomcat runs Java 21 with `StandardVirtualThreadExecutor`. Request rates rise against a 20-connection JDBC pool, creating thousands of tasks waiting on connections.

Traditional `Thread.print` shows only a handful of carrier threads, making operators think the JVM is idle. JDK 21 `Thread.dump_to_file` reveals thousands of virtual threads stacked in `getConnection`/park.

Analysis:

1. Confirm Tomcat truly uses `VirtualThreadExecutor`.
2. Capture virtual-thread-aware dumps rather than relying solely on `ThreadMXBean` platform counts.
3. Align with JDBC pool waiters and DB capacity.
4. Separate virtual-thread count from native carrier/scheduler threads.
5. If pinning events occur, audit `synchronized` blocks wrapping long I/O.

**Takeaway:** virtual threads change how concurrency appears in diagnostics, yet never remove physical limits of databases, CPU, and connection pools.

## 21. Runbook for Investigating Thread Saturation

A practical workflow gathers evidence prior to restart without prolonging outages unnecessarily just to collect data:

### Step 1. Scope the Incident

Confirm affected services, nodes, start time, HTTP statuses/latencies, and whether a deploy, DB credential change, proxy edit, or traffic surge just occurred.

### Step 2. Check Request/CPU/GC

Collect:

- Request rate, error rate, p95/p99.
- CPU, RSS, heap occupancy, GC pauses/time.
- JVM live/peak platform threads.
- Tomcat Connector/Executor `currentThreadsBusy`/`maxThreads`.
- DB pool active/idle/waiters and downstream health.

### Step 3. Identify Executor Type

Check whether the Connector uses an internal pool, shared `StandardThreadExecutor`, or `StandardVirtualThreadExecutor`. This determines worker thread names, effective `maxThreads`, and appropriate dump type.

### Step 4. Verify Exact PID/Runtime

Match service manager/`CATALINA_BASE`, JDK version, container PID namespace, and JVM owner user. Never dump the wrong JVM on the host.

### Step 5. Capture Dumps During the Incident

When authorized, collect 2–3 timestamped dumps at a reasonable interval. For virtual threads, also capture `Thread.dump_to_file` if supported. Check output size and never place dumps in web roots or public logs.

### Step 6. Group Workers by Stack Fingerprint

Categorize:

~~~text
JDBC pool borrow
HTTP client read/connect/acquire
Java monitor / ReentrantLock contention
Future join/get / AQS park
CPU-bound application method
Normal executor queue wait
GC/system threads
~~~

Count **busy request workers** in each bucket rather than dividing by total JVM threads (which include GC/acceptors/pollers/schedulers).

### Step 7. Identify Lock Owners or Upstream Completers

For `BLOCKED`, trace the object identity to its lock owner. For `Future.get`, locate which task completes the future. For DB borrows, check who holds `Connection`s and why the pool isn't releasing them.

### Step 8. Compare Multiple Dumps

Check matching thread IDs and stacks across captures, whether queues/waiters drain, and whether tasks progress. Remember pools reuse thread names across requests and may spawn new threads.

### Step 9. Correlate Logs and Traces

Follow a few representative requests using sanitized trace IDs/logs; check timeouts/retries, database metrics, downstream errors, and deployment events.

### Step 10. Pick Low-Risk Short-Term Mitigation

Depending on cause and authority:

- Shed or rate-limit traffic to the overloading endpoint/job via feature flags/throttling.
- Isolate slow downstreams with validated bulkheads, timeouts, and circuit breakers.
- Scale replicas if request concurrency is the true bottleneck and downstreams have capacity.
- Drain/restart affected nodes per runbook when deadlocks cannot recover and spare capacity exists.
- Avoid reflexively raising `maxThreads` if all workers wait on an already-exhausted resource.

### Step 11. Fix Root Cause in Code/Config

Shorten `synchronized` blocks, close JDBC `Connection`s, fix executor starvation, set timeout budgets, manage thread-pool lifecycles, or optimize CPU-bound paths. Run concurrency and load tests in staging.

### Step 12. Verify After Change

Monitor busy threads, request queues, pool waiters, error ratios, p95/p99, CPU/GC, and thread counts over representative load. If tied to redeploy, verify repeated reloads do not climb in thread count.

### Step 13. Record Operational Lessons

Document timestamps, before/after snapshots, offending stack patterns, root cause, fix, rollback, owner, and alert improvements. Do not dump full raw dumps into public tickets.

## 22. Choosing the Right Fix by Failure Type

| Verified root cause | Suitable long-term fix | Counterproductive action |
|---|---|---|
| Java monitor deadlock | Enforce consistent lock order, cut nested locks, concurrency tests | Raising `maxThreads` |
| Prolonged lock contention | Shrink critical sections, move I/O out of monitors | Only adding CPU |
| JDBC pool connection leak | `try-with-resources`, leak detection, transaction discipline | Unbounded pool growth |
| DB overload/long transactions | Evidence-based query/index/transaction/DB capacity fixes | Blindly inflating both Tomcat and DB pools |
| Slow HTTP downstream | Timeouts, deadline propagation, budgeted retries, bulkheads | Unlimited retries and timeouts |
| Executor starvation | Remove nested sync joins, redesign task graph | Unbounded queues |
| CPU busy loop | Fix algorithm/bug, profile, resource guards | Endless restarts without code fixes |
| Native thread leak | Bounded executors, shutdown lifecycles, thread reuse | Raising `-Xmx` |
| Virtual-thread pinning (JDK 21) | Avoid long blocking I/O inside `synchronized`, monitor JFR | Treating virtual-thread count as OS threads |
| Connector backlog | Fix true worker bottleneck, backpressure/scaling | Raising `acceptCount` just to hide queues |

### 22.1. Restart Is a Recovery Action, Not a Root-Cause Fix

Restarting the JVM clears hung locks, pools, and stuck threads, yet also erases runtime diagnostic state and drops in-flight requests/sessions depending on architecture. When SLAs demand immediate recovery, grab minimal safe diagnostics first, then drain/restart with rollback ready rather than delaying recovery for endless dumps.

After restart, thread IDs and native IDs reset. Never compare thread IDs across restarts as the same worker; use request metrics, stack signatures, and version/configuration.

### 22.2. Size Pools Against Real Capacity

Raising worker counts helps only when:

- CPU, downstream, DB, and native memory still have headroom.
- Concurrency is genuinely capped by the worker pool rather than another bottleneck.
- Request queues are bounded and error budgets permit.
- Load tests and capacity planning prove improvement.

An oversized request-processing pool raises memory footprint, context switching, connection pressure, GC overhead, and timeout amplification. Set caps from real workloads.

## 23. Security and Safety When Using Diagnostic Tools

Thread dumps can expose internal class/package names, endpoints, customer IDs embedded in thread names, and request clues. JFR captures heap allocations, I/O, class loading, and thread events.

### 23.1. Pre-Collection Rules

1. Capture only on JVMs you are authorized to monitor, using approved accounts.
2. Verify PID/node and tool impact beforehand.
3. Take the fewest captures and shortest durations needed.
4. Store files where only necessary operators/SREs have read access.
5. Avoid `jcmd 0` or wildcards targeting unintended Java processes.
6. Never paste full thread dumps/JFRs into public chat or open tickets.
7. Protect transfers/uploads and enforce policy retention.
8. Delete temporary files per procedure once the incident closes.

### 23.2. Never Expose Thread Dumps as a Public Endpoint

A servlet returning `Thread.getAllStackTraces` or `ThreadMXBean.dumpAllThreads` to HTTP callers leaks source structure, paths, libraries, and request logic while burning CPU/memory. Never ship such an endpoint as a public health check.

Use internal operational channels, secured JMX, or audited least-privilege JVM tooling instead.

### 23.3. Avoid Worsening an Outage

During an incident with tens of thousands of threads:

- Each dump can be megabytes or larger, stressing disk/log pipelines.
- `profile` JFR recordings with high event volume add overhead.
- Dumping to container stdout can flood log aggregation pipelines.
- Rapid repeated captures slow the JVM further, compounding timeouts.

Always weigh recovery priority first and collect only data directly testing your hypothesis.

## 24. Staging Tests and Hands-On Exercises

### 24.1. Observing Idle vs Busy Workers

1. Start staging Tomcat with a defined internal Executor.
2. With no traffic, capture `Thread.print -l`.
3. Locate worker threads `WAITING` on the executor queue.
4. Send GET/POST traffic with brief controlled processing/wait times.
5. Capture a dump under load and match worker stacks against `currentThreadsBusy`.

Expected finding: `WAITING` on a task queue is idle, whereas `WAITING` in `getConnection`/`Future` has a completely different meaning.

### 24.2. Testing Monitor Contention

In staging, create a `synchronized` method holding a lock briefly across concurrent requests. Capture a dump and match `waiting to lock`/`locked` on the same object identity. Never put long sleeps inside `synchronized` in production.

Then move blocking I/O outside the critical section, re-run the load test, and compare p99 and `BLOCKED` counts.

### 24.3. Testing Executor Starvation

Create a small bounded executor test with nested `Future.get` as in section 8, adding a test timeout so the suite never hangs forever. Capture a dump showing outer tasks waiting on inner tasks with no free workers left.

Fix using continuations or separate executors/task dependencies; verify starvation disappears with no pending tasks stuck.

### 24.4. Testing JDBC Connection Pool Exhaustion

In a test DB environment with explicit quotas, configure a small pool `maxTotal` and run concurrent requests. Observe:

- Requests waiting to enter `getConnection`.
- Workers stacked in pool borrow.
- Pool active/max/idle/waiters.
- Borrow `SQLException` timeouts when exceeded.

Then verify proper `Connection` closing and concurrency limiting rather than raising `maxThreads`.

### 24.5. Testing Virtual-Thread Visibility

With Tomcat 10.1 + JDK 21 supporting `VirtualThreadExecutor`:

1. Create a valid workload of many virtual threads waiting on test I/O.
2. Capture both `Thread.print` and `Thread.dump_to_file` JSON.
3. Compare which threads appear, noting carrier threads and parked virtual threads.
4. Use JFR if checking pinning on JDK 21.
5. Confirm the DB pool remains an independent bottleneck.

Do not spawn hundreds of thousands of virtual threads in production merely as a demonstration.

## 25. Production Checklist

1. Confirm Tomcat instance, node, `CATALINA_BASE`, Java version, and PID.
2. Identify whether the Connector uses an internal pool, shared Executor, or virtual threads.
3. Ensure thread-saturation alerts distinguish busy workers from total JVM threads.
4. Verify effective `maxThreads`; if Connector reports `-1`, inspect the shared Executor MBean.
5. Never equate many keep-alive connections with many busy threads.
6. Monitor `currentThreadsBusy`, `currentThreadCount`, request rate, latency, and error ratio.
7. Monitor DB/HTTP client pool metrics to isolate resource starvation.
8. During incidents, capture a few timestamped dumps rather than spamming continuously.
9. Run `jcmd`/`jstack` with proper permissions on a verified PID.
10. Never store dumps/JFR in `webapps` or public log storage.
11. Use multi-timestamp dumps and stack fingerprints rather than diagnosing from one snapshot.
12. Separate `RUNNABLE` on socket reads from threads actually burning CPU.
13. Separate idle `WAITING` on task queues from `WAITING` inside `getConnection`/`Future`.
14. For `BLOCKED`, find the monitor owner; for `WAITING` on AQS, find the underlying resource/completer.
15. Know how to read deadlock reports/`ThreadMXBean` and understand detection limits.
16. Have procedures for Executor thread-starvation deadlocks invisible to monitor detectors.
17. Pair per-thread CPU checks with JFR when suspecting CPU spin.
18. Separate pool wait time from SQL query execution time.
19. Size connection pools against total database capacity across all nodes.
20. Configure realistic timeout budgets and bounded retries for HTTP downstreams.
21. Ensure WAR executors/schedulers shut down properly on Context stop.
22. Test thread counts across multiple redeployments to catch leaks.
23. When using Java 21 virtual threads, add `Thread.dump_to_file` where needed.
24. Never rely on `ThreadMXBean` platform counts to assess total virtual tasks.
25. For virtual-thread pinning, cross-check JFR/`synchronized` I/O on the target JDK.
26. Monitor native thread/pids limits when hitting `unable to create native thread`.
27. Maintain rollback/drain procedures before restarting nodes holding sessions/in-flight requests.
28. Never raise `maxThreads`/`-Xmx` just to mask an unidentified root cause.
29. Protect sensitive information and enforce retention on diagnostic artifacts.
30. After fixing, re-measure p95/p99, queue waits, error rates, CPU/GC, pool occupancy, and thread trends.

## 26. Conclusion

A thread dump is the most effective tool to start analyzing **what Java threads are actually doing** when Tomcat slows down, hangs, or runs short of workers. It catches monitor locks and deadlocks, yet many severe incidents originate in JDBC pools, HTTP clients, Executor starvation, or native thread leaks that Java's deadlock detector never flags.

Three core takeaways:

1. **Read states in stack context:** `RUNNABLE` can mean waiting on I/O; `WAITING` can mean an idle worker or waiting on a scarce resource; `BLOCKED` typically points to monitor contention.
2. **Find the exact limit that is full:** Connector/Executor request-processing threads differ from TCP connections, JDBC connections, HTTP client pools, and virtual threads.
3. **Combine multiple evidence sources:** three thread dumps, JMX busy counts, pool metrics, OS per-thread CPU, JFR, access logs, and distributed traces separate symptoms from root causes.

For Tomcat 10.1 and Java 21, understand both shared Executors and `VirtualThreadExecutor`. Traditional `Thread.print` may miss parked virtual threads, and `ThreadMXBean` misses several deadlock forms. Sound operations mean collecting the right data with minimal disruption, fixing the true bottleneck, and validating under real load.

## 27. Official References

- Apache Tomcat 10.1 - HTTP Connector Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 - Executor Thread Pool Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html
- Apache Tomcat 10.1 - Monitoring and Managing Tomcat: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Apache Tomcat 10.1 - JDBC DataSource How-To: https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html
- Oracle Java 21 - `jcmd` command: https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html
- Oracle Java 21 - `jstack` command: https://docs.oracle.com/en/java/javase/21/docs/specs/man/jstack.html
- Oracle Java 21 - Diagnostic Tools and Thread Dumps: https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html
- Oracle Java 21 - `ThreadMXBean` API: https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadMXBean.html
- Oracle Java 21 - `ThreadInfo` API: https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadInfo.html
- Oracle Java 21 - Virtual Threads, Diagnostics and JFR: https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html
- Oracle Java 21 - Java Flight Recorder: https://docs.oracle.com/en/java/javase/21/jfapi/
- Oracle Java 21 - `jfr` command for viewing recordings: https://docs.oracle.com/en/java/javase/21/docs/specs/man/jfr.html
- Jakarta Servlet 6.0 Specification: https://jakarta.ee/specifications/servlet/6.0/
