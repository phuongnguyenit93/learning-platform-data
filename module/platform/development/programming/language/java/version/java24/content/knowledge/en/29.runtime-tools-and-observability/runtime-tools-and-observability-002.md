# Reading Carrier Thread Count, Mounted Virtual Threads, and Scheduler Queue

## 1. Objective: Observing Java 24's Virtual-Thread Scheduler

**Virtual threads** (a final feature since **Java 21, JEP 444**) allow applications to create many concurrent I/O tasks without dedicating a separate OS thread to each task. However, when using virtual threads, looking at the number of **Java platform threads** in `ThreadMXBean` or the number of waiting connections is not enough to tell whether the scheduler is overloaded.

**Java 24** adds two notable observability tools:

- **`jdk.management.VirtualThreadSchedulerMXBean`** (**JDK-8338890**): an MXBean for reading **target parallelism**, the number of **platform threads in the pool**, the number of **mounted virtual threads**, and the number of **virtual threads waiting on the scheduler**; it can also change target parallelism when needed and supported.
- **`jcmd <pid> Thread.vthread_scheduler`** (**JDK-8337199**): an external diagnostic command for a running process that prints the scheduler and associated delayed-task schedulers; accompanied by `Thread.vthread_pollers` to inspect I/O pollers.

This lesson belongs to the **Runtime Tools and Observability** chapter of the `JAVA_VERSION_JAVA24` module. We will learn how to **accurately read carrier thread counts, mounted virtual threads, and the scheduler queue**, rather than merely memorizing command names. The content also applies to newer JDKs such as Java 25–27, though exact counts and log structures still depend on the actual implementation and runtime.

> **Version status as of November 2026:** Virtual threads have been final since Java 21; **the MXBean and two `jcmd` commands mentioned above were added in Java 24** and remain present in Java 25–27. Java 24 is a non-LTS release past its regular update cycle; for new applications, choose a supported JDK such as Java 25 LTS. Neither `--enable-preview` nor incubator modules are required for virtual threads.

## 2. Understanding Carrier, Mount, Unmount, and Queue Accurately

A virtual thread is a `java.lang.Thread` instance scheduled by the JVM. When it needs to **execute Java code**, the scheduler can **mount** the virtual thread onto a **platform thread**; the platform thread carrying that virtual thread is called a **carrier thread**. The OS schedules the carrier, while the JVM schedules the virtual thread.

When a virtual thread performs a blocking operation **capable of unmounting** (such as waiting on network I/O or `CountDownLatch.await()`), the JVM can **unmount the virtual thread from its carrier**. That carrier can then be used to run another virtual thread.

```text
                         Virtual threads
             ┌───────────────────────────────┐
             │ VT-1    VT-2     VT-3    VT-4│
             └───┬───────┬────────┬─────────┘
                 │       │        └── queued (not yet running)
                 │       ▼
                 │   await / I/O  ── unmounted (waiting)
                 ▼
           JVM virtual-thread scheduler
                 │                 │
                 ▼                 ▼
            carrier-1         carrier-2       ← platform threads
                 │                 │
                 └──── OS scheduler ┘

          VT waiting on I/O ≠ VT waiting on scheduler.
```

**Three states to distinguish:**

1. **Mounted:** the virtual thread is attached by the scheduler to a carrier for execution. It can transition to unmounted when hitting a supported blocking point.
2. **Queued:** the virtual thread is waiting for the scheduler to **start or resume execution**. This is the scheduler's queue of runnable/schedulable tasks, not all tasks waiting on I/O.
3. **Unmounted and waiting:** the virtual thread is still **alive** but does not currently need to occupy a carrier (e.g., waiting on a latch or network response). It may **not be included in `getQueuedVirtualThreadCount()`** until woken up.

**Do not deduce `mounted + queued = number of live virtual threads`.** An application may maintain thousands of virtual threads waiting on requests/responses while having only a few mounted and very few queued.

### When a Virtual Thread Is Pinned to a Carrier

A virtual thread **cannot unmount** at certain blocking points when native/foreign-function frames are present or in specific VM situations. This is called **pinning**. When pinned, a virtual thread can prevent a carrier from serving other virtual threads during that period.

**Important version difference:** Prior to Java 24, blocking inside a `synchronized` block was a common source of pinning. **JDK 24 (JEP 491)** eliminates pinning **caused by monitor synchronization** in HotSpot. Therefore, **do not recommend converting every `synchronized` to `ReentrantLock` solely to avoid pinning** on Java 24+. Pinning involving JNI/native/FFM and certain special code paths is still worth measuring using thread dumps, JFR, and scheduler metrics.

## 3. Four Metrics of `VirtualThreadSchedulerMXBean`

`VirtualThreadSchedulerMXBean` resides in the **`jdk.management`** package, inside the JDK-specific **`jdk.management`** module, **not** the traditional `java.lang.management.ThreadMXBean`. The MXBean is registered under the ObjectName:

```text
jdk.management:type=VirtualThreadScheduler
```

| Method | Unit | Exact meaning on HotSpot JDK 24 |
| --- | --- | --- |
| `getParallelism()` | Target platform threads | Scheduler **target parallelism**, defaulting to `Runtime.availableProcessors()`. Not necessarily equal to current worker count. |
| `getPoolSize()` | Platform threads | Platform threads the scheduler **has created and not yet terminated**, including carriers holding virtual threads **and** workers without a virtual thread. Can exceed target parallelism; `-1` if unknown. |
| `getMountedVirtualThreadCount()` | Virtual threads, **estimate** | Number of virtual threads **currently mounted** in the scheduler; ideally equals the number of platform threads acting as carriers at that instant. May **overestimate** or return `-1`. |
| `getQueuedVirtualThreadCount()` | Virtual threads, **estimate** | Number of virtual threads waiting for the scheduler to **start or resume**. May **overestimate** or return `-1`; **excludes blocked/unmounted virtual threads**. |

**Formulas to avoid:** `poolSize = parallelism`, `mounted = poolSize`, or `queued = all pending requests` **are not invariants**. Workers can be idle, extra carriers may be added due to runtime conditions, and all metrics are **point-in-time snapshots**, not an exact report of the entire task lifecycle.

### Example of Reading a Snapshot

Suppose an application reports:

```text
parallelism=8 poolSize=9 mounted=4 queued=120
```

**These are illustrative numbers, not actual measurements.** A reasonable interpretation:

- **`parallelism=8`**: the scheduler targets 8 concurrent workers, **not** that the application may create at most 8 virtual threads.
- **`poolSize=9`**: 9 platform threads belong to the pool, including potentially idle threads; the pool can exceed the target.
- **`mounted≈4`**: an estimated 4 virtual threads are carried by carriers at the sampling instant.
- **`queued≈120`**: roughly 120 virtual threads are waiting for a turn to run; if this persists, analyze CPU, pinning, blocking, or load.

If `mounted=0` and `queued=0` while the HTTP server still has **2,000 requests waiting on the DB**, this can be **completely normal**: those virtual threads are parked/unmounted, awaiting I/O results, and **require no carriers** while waiting.

## 4. Quick Reading with `jcmd`: No Application Source Changes Required

The two new JDK 24 `jcmd` commands are useful when investigating a running JVM that lacks monitoring code or a JMX dashboard.

### 4.1. Identifying the Process and Runtime

```bash
java -version
jcmd -l
jcmd <PID> VM.version
jcmd <PID> help Thread.vthread_scheduler
```

Replace `<PID>` with the actual Java process ID. `jcmd` commands require **appropriate attach permissions**, typically the same user and on the same host/process namespace; inside containers, you may need to run `jcmd` **inside the container** or locate the PID in the real namespace. Do not run `jcmd 0` in multi-JVM production environments just to inspect one app, as it can send commands to every discovered JVM.

### 4.2. Printing Scheduler Information

```bash
jcmd <PID> Thread.vthread_scheduler
```

This command was added in **JDK 24** and has **impact: Low** according to the Oracle `jcmd` manual. It prints information about the virtual thread scheduler and **delayed task schedulers** supporting timed operations. Look for fields/sections corresponding to:

- **Parallelism/target parallelism**.
- **Size/pool size** of worker platform threads.
- **Mounted/active virtual threads** (when reported by the implementation).
- **Queued virtual threads**.
- **Delayed/scheduled tasks** information if present.

**Do not hard-code a parser relying on a single output line**: labels, layout, and displayed details can vary across JDK builds/vendors. Do not add delayed timer queues into the runnable virtual thread queue without understanding the data types.

### 4.3. Printing I/O Pollers

```bash
jcmd <PID> Thread.vthread_pollers
```

This command prints information about **I/O pollers** supporting virtual threads blocked on network I/O. It **does not** directly return the total count of all blocked sockets/requests; use it as a supplementary signal when investigating I/O traffic or waiting virtual threads.

### 4.4. Thread Dumps and Why `Thread.print` Is Not Enough

```bash
# Platform threads and mounted virtual threads (snapshot):
jcmd <PID> Thread.print

# Thread dump rich in virtual thread info, written to file:
jcmd <PID> Thread.dump_to_file -format=text vt-threads.txt
jcmd <PID> Thread.dump_to_file -format=json vt-threads.json
```

`Thread.print` is the traditional HotSpot dump, useful for seeing **carriers and mounted virtual threads**, but **does not list all unmounted virtual threads**. `Thread.dump_to_file` is better suited for viewing virtual threads, yet **is not guaranteed to list every live VT**: Oracle JDK 24 documentation mentions virtual threads waiting on **network I/O** and virtual threads created via **`ExecutorService`**. A VT created directly with `Thread.ofVirtual().start(...)` and waiting on a latch as in a demo might **not appear** in the dump. JSON is suitable for automated analysis tools; if you need an exact count of application tasks, application-level instrumentation is still required.

**Thread dumps can contain sensitive data in stack traces**, task names, or internal details. Save them to secure paths with controlled read permissions and retention policies; do not upload production thread dumps to public services.

## 5. Reading in Java: `VirtualThreadSchedulerMXBean`

Obtain the MXBean via **`ManagementFactory.getPlatformMXBean`**:

```java
import java.lang.management.ManagementFactory;
import jdk.management.VirtualThreadSchedulerMXBean;

VirtualThreadSchedulerMXBean scheduler =
        ManagementFactory.getPlatformMXBean(
                VirtualThreadSchedulerMXBean.class);

if (scheduler == null) {
    throw new IllegalStateException(
            "Runtime does not provide VirtualThreadSchedulerMXBean");
}

System.out.println("parallelism=" + scheduler.getParallelism());
System.out.println("poolSize=" + scheduler.getPoolSize());
System.out.println("mounted=" + scheduler.getMountedVirtualThreadCount());
System.out.println("queued=" + scheduler.getQueuedVirtualThreadCount());
```

This is a **fragment inside a method**. When compiling with JDK 24, specify the JDK-specific module being used:

```bash
javac --add-modules jdk.management MyApp.java
java --add-modules jdk.management MyApp
```

`MyApp.java` is only a placeholder name for the application source file. The complete example in the next section is named **`VirtualSchedulerProbe.java`**.

### From JMX to Monitoring Dashboards

The MXBean is registered at **`jdk.management:type=VirtualThreadScheduler`**, so JMX tools with access can read the **Parallelism**, **PoolSize**, **MountedVirtualThreadCount**, and **QueuedVirtualThreadCount** attributes. This is how you integrate with **JMX exporters**, dashboards, and alerting.

**Scope of applicability:** `jdk.management.VirtualThreadSchedulerMXBean` is a **JDK-specific extension** introduced in **Java 24**, not a standard JMX API required of every third-party JVM. Java 25–27 in compatible JDK builds continue to provide this API. When using a custom `jlink` image, do not omit the `jdk.management` module if the application needs to access this interface.

**Security:** Do not enable **unauthenticated remote JMX** in real environments. Only expose metrics through controlled endpoints with TLS, authentication, and network policies; avoid exposing `setParallelism` management capability to unauthorized parties.

## 6. Complete Java Demo: Queue Under CPU Load Then Transitioning to Parked

The demo creates **two distinct phases** with the same number of virtual threads but very different scheduling states:

1. **CPU-saturated:** Two virtual threads continuously consume CPU on **two carriers**; 80 other virtual threads are created and must **wait in the scheduler queue**.
2. **Parked:** When the two CPU workers are released, the 80 virtual threads run and then enter **`CountDownLatch.await()`**. They remain **alive** but can **unmount**; the queued count drops significantly even while 80 tasks are still incomplete.

> This is a **diagnostic experiment on a test machine**, not a scheduling model or benchmark for production deployment. The demo intentionally sets `-Djdk.virtualThreadScheduler.parallelism=2` to produce an easily observable queue; do not hard-code `parallelism=2` for real applications without measuring throughput/latency.

Create **`VirtualSchedulerProbe.java`**:

```java
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import jdk.management.VirtualThreadSchedulerMXBean;

public class VirtualSchedulerProbe {
    private static final int WAITING_TASKS = 80;

    private static void sample(String phase,
            VirtualThreadSchedulerMXBean scheduler) {
        System.out.printf(
                "%-14s | parallelism=%d poolSize=%d mounted=%d queued=%d%n",
                phase,
                scheduler.getParallelism(),
                scheduler.getPoolSize(),
                scheduler.getMountedVirtualThreadCount(),
                scheduler.getQueuedVirtualThreadCount());
    }

    public static void main(String[] args) throws InterruptedException {
        VirtualThreadSchedulerMXBean scheduler =
                ManagementFactory.getPlatformMXBean(
                        VirtualThreadSchedulerMXBean.class);
        if (scheduler == null) {
            throw new IllegalStateException(
                    "VirtualThreadSchedulerMXBean unavailable");
        }

        System.out.println("JDK=" + Runtime.version());
        System.out.println("PID=" + ProcessHandle.current().pid());
        sample("startup", scheduler);

        int burners = Math.min(2, scheduler.getParallelism());
        AtomicBoolean stopCpu = new AtomicBoolean(false);
        CountDownLatch burnersStarted = new CountDownLatch(burners);
        CountDownLatch waitersStarted =
                new CountDownLatch(WAITING_TASKS);
        CountDownLatch releaseWaiters = new CountDownLatch(1);
        List<Thread> cpuThreads = new ArrayList<>();
        List<Thread> waitingThreads = new ArrayList<>();

        try {
            // Two VTs occupy CPU while stopCpu flag is false.
            for (int i = 0; i < burners; i++) {
                Thread t = Thread.ofVirtual().name("cpu-" + i)
                        .start(() -> {
                            burnersStarted.countDown();
                            while (!stopCpu.get()) {
                                Thread.onSpinWait();
                            }
                        });
                cpuThreads.add(t);
            }
            if (!burnersStarted.await(5, TimeUnit.SECONDS)) {
                System.err.println(
                        "Not all CPU workers started; check scheduler");
            }

            // These VTs initially wait on the scheduler because carriers are busy.
            for (int i = 0; i < WAITING_TASKS; i++) {
                Thread t = Thread.ofVirtual().name("wait-" + i)
                        .start(() -> {
                            waitersStarted.countDown();
                            try {
                                releaseWaiters.await(); // unmount while parked
                            } catch (InterruptedException e) {
                                Thread.currentThread().interrupt();
                            }
                        });
                waitingThreads.add(t);
            }

            System.out.println("PHASE 1: CPU occupying carriers");
            for (int i = 0; i < 5; i++) {
                Thread.sleep(1_000);
                sample("CPU busy", scheduler);
            }

            // Once CPU workers finish, queued VTs get to run.
            stopCpu.set(true);
            for (Thread t : cpuThreads) {
                t.join();
            }
            if (!waitersStarted.await(5, TimeUnit.SECONDS)) {
                System.err.println("Not all waiters ran");
            }
            Thread.sleep(200); // give waiters time to park

            System.out.println("PHASE 2: VTs alive but parked");
            for (int i = 0; i < 5; i++) {
                Thread.sleep(1_000);
                sample("parked", scheduler);
            }
        } finally {
            stopCpu.set(true);
            releaseWaiters.countDown();
            for (Thread t : cpuThreads) {
                t.join();
            }
            for (Thread t : waitingThreads) {
                t.join();
            }
        }

        sample("completed", scheduler);
    }
}
```

### Compiling and Running on JDK 24

```bash
java -version
javac -version
javac --add-modules jdk.management VirtualSchedulerProbe.java
java --add-modules jdk.management \
     -Djdk.virtualThreadScheduler.parallelism=2 \
     VirtualSchedulerProbe
```

**PowerShell** can use a single line for the run command:

```powershell
java --add-modules jdk.management -Djdk.virtualThreadScheduler.parallelism=2 VirtualSchedulerProbe
```

**No `--enable-preview` needed.** The commands use the JDK 24 compiler to demonstrate the new API; do not mix a JDK 23 compiler (which lacks the MXBean) with a JDK 24 runtime. On JDK 25/26/27, the corresponding API exists and similar commands can be used for comparison, though do not assume identical numbers.

### Reading Output by Meaning, Not Predicting Specific Numbers

```text
JDK=24...
PID=...
startup        | parallelism=2 poolSize=... mounted=... queued=...
PHASE 1: CPU occupying carriers
CPU busy       | parallelism=2 poolSize=... mounted=... queued=...
...
PHASE 2: VTs alive but parked
parked         | parallelism=2 poolSize=... mounted=... queued=...
...
completed      | parallelism=2 poolSize=... mounted=... queued=...
```

**Qualitative expectation:** during `CPU busy`, `queued` is typically high because waiting tasks have not yet been mounted. After the CPU workers finish, the 80 tasks enter `await` and unmount, so `queued` usually drops even though the tasks have not completed yet. `mounted` and `poolSize` may also vary.

**Do not expect `queued` to always equal exactly 80**: metrics are estimates; the runtime may add or reuse workers, and sampling affects results. If `parallelism` is not 2, check the `java` binary and startup property. The demo intentionally creates a short CPU spin to clarify behavior; **never use CPU spin loops** to wait on real requests.

### Observing Simultaneously from Another Terminal

While the program is in either phase, take the **printed PID** and run:

```bash
jcmd <PID> Thread.vthread_scheduler
jcmd <PID> Thread.vthread_pollers
jcmd <PID> Thread.dump_to_file -format=json virtual-threads.json
```

Compare the `jcmd` snapshot with nearby `sample(...)` lines. **They may not match** because the scheduler changes continuously; small differences alone do not prove a bug.

## 7. Traditional `ThreadMXBean` **Does Not Count Virtual Threads**

A common mistake is using:

```java
import java.lang.management.ManagementFactory;

int liveThreads = ManagementFactory.getThreadMXBean()
        .getThreadCount();
```

`java.lang.management.ThreadMXBean` primarily manages **platform threads**. On Java 24, `getThreadCount()`, `getPeakThreadCount()`, `getDaemonThreadCount()`, and `getTotalStartedThreadCount()` **exclude virtual threads**. Thus, 10,000 existing virtual threads does not mean `getThreadCount()` increases by 10,000.

| What do you want to know? | Which source to use? |
| --- | --- |
| Number of live JVM platform threads | `ManagementFactory.getThreadMXBean().getThreadCount()` |
| Number of platform threads in the **virtual-thread scheduler** | `VirtualThreadSchedulerMXBean.getPoolSize()` |
| Number of **mounted** VTs | `getMountedVirtualThreadCount()` |
| Number of VTs waiting on the scheduler | `getQueuedVirtualThreadCount()` |
| Blocked/parked VTs and stack traces | `jcmd Thread.dump_to_file` (incomplete scope), JFR, and application instrumentation |
| Number of in-flight requests or live tasks | **Application-level metrics**, cannot be fully derived from the scheduler MXBean |

**Do not calculate "total virtual threads = threadCount + queued".** `ThreadMXBean` and the scheduler MXBean count **two different sets**, and queued does not cover unmounted VTs.

## 8. Combining JFR to Analyze Causes of Queue Growth

`jcmd` and the MXBean return current snapshots, while **JDK Flight Recorder (JFR)** provides time-ordered events to trace **pinning**, submission failures, and virtual thread lifecycle characteristics.

### JFR Events Worth Monitoring

| Event | Default per Java 24 docs | Meaning |
| --- | --- | --- |
| `jdk.VirtualThreadPinned` | **Enabled**, default threshold **20 ms** | VT was pinned long enough that the carrier was not released during that interval. |
| `jdk.VirtualThreadSubmitFailed` | **Enabled** | JVM failed to start/unpark/schedule a VT, possibly due to resource exhaustion. |
| `jdk.VirtualThreadStart` | **Disabled** | View VT start events, though data volume can be high. |
| `jdk.VirtualThreadEnd` | **Disabled** | View VT end events; use a custom recording configuration. |

**JEP 491 on Java 24 changes how pinning is interpreted:** ordinary `synchronized` **no longer causes monitor-related pinning** as in JDK 21–23; native/FFM and specific runtime points can still cause pinning. JFR events have thresholds; **having no events** does not strictly prove no blocking or scheduler saturation occurred.

### Creating a JFR Recording for an Application

```bash
java -XX:StartFlightRecording=filename=virtual-threads.jfr,settings=profile,dumponexit=true \
     --add-modules jdk.management \
     -Djdk.virtualThreadScheduler.parallelism=2 \
     VirtualSchedulerProbe

jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed \
     virtual-threads.jfr
```

**Output may be empty** because the demo does not intentionally use JNI/FFM or trigger pinning; that is **not an error**. `VirtualThreadStart/End` are disabled by default; if you truly need to audit VT start/end counts, use a **custom JFR configuration** enabling those two events, or JDK Mission Control, and evaluate data/CPU impact when millions of virtual threads exist.

**Do not conclude** from a single recording that a high queue is "definitely caused by pinning." Combine scheduler metrics, CPU, JFR events, thread dumps, request latency, and downstream metrics.

## 9. How to Read the Three Key Numbers in Operations

### Scenario A — Many Virtual Threads, Low Queue

An I/O-bound service has tens of thousands of requests waiting on the DB. The MXBean might report:

```text
parallelism=16  poolSize=16  mounted=2  queued=0
```

This **can be normal behavior**: most virtual threads are **unmounted**, waiting on DB/sockets. Inspect the **DB connection pool**, downstream response time, and request timeouts rather than increasing scheduler parallelism just because the request count is large.

### Scenario B — Sustainably High Queue, Busy CPU

```text
parallelism=8  poolSize=8  mounted=8  queued=2500
```

When the queue remains elevated across consecutive samples while CPU is near capacity, too many virtual threads may be doing **CPU-bound work** or runnable tasks are competing for carriers. Check CPU profiles, allocation/GC, stack traces, and request concurrency. **Virtual threads do not make CPU computations run faster**; they are best suited for blocking I/O workloads.

### Scenario C — High Queue but CPU Not Full

```text
parallelism=8  poolSize=20  mounted=7  queued=1200
```

This is **not enough evidence** to blame the scheduler. Inspect JFR pinning events, native calls, class loading, lock contention, GC/safepoints, cgroup CPU throttling, and extra workers. `poolSize` exceeding `parallelism` **can be valid**, so do not use that ratio alone as an alarm.

### Scenario D — Queue Equals 0 but Users Still Wait

```text
parallelism=8  poolSize=8  mounted=1  queued=0
```

If p99 latency remains high, the issue may lie in **database locks, network, application executor/connection pool queues**, or unmounted virtual threads waiting for data. `getQueuedVirtualThreadCount()` **is not** a measure of all backpressure.

> The numbers in all four scenarios are **illustrative**, not taken from a benchmark or real JVM. What matters most is the **trend across multiple consecutive samples**, correlated with workload and other metrics.

## 10. Collecting Metrics and Setting Alerts Properly

In dashboards, collect at least the following series:

| Suggested metric | Source | Interpretation notes |
| --- | --- | --- |
| `vt_scheduler_parallelism` | `getParallelism()` | Target; defaults to `availableProcessors()`, may be affected by container CPU/quota. |
| `vt_scheduler_pool_size` | `getPoolSize()` | Created platform worker threads; not all JVM OS threads. |
| `vt_scheduler_mounted` | `getMountedVirtualThreadCount()` | **Estimate**; do not assume exact precision. |
| `vt_scheduler_queued` | `getQueuedVirtualThreadCount()` | **Estimate** of runnable/continuation queue; excludes blocked VTs. |
| `app_requests_inflight` | Application metrics | Request/task count, completely distinct from scheduled virtual threads. |
| `app_queue_length` | Application executor/connection pool | Business queues can grow while the scheduler queue stays low. |
| `cpu_utilization` / `cpu_throttling` | OS/container | Used to detect starvation or insufficient CPU quota. |
| `jfr_virtual_thread_pinned` | JFR | Only qualifying/enabled events; not every blocked VT. |
| `db_pool_pending` / `downstream_latency` | DB/client metrics | Explains cases where VTs are parked/unmounted yet requests are slow. |

### Principles for Recording Metrics

1. **Drop or mark missing** when `getPoolSize`, `getMountedVirtualThreadCount`, or `getQueuedVirtualThreadCount` returns `-1`; **do not record `-1` as a real count** or convert it to 0.
2. Sample at a reasonable interval, e.g. **1–5 seconds**, based on load and exporter cost; record timestamps and JDK version/vendor.
3. Watch for **sustained queuing** across multiple intervals, combined with p95/p99 latency, CPU, GC, and completed task counts. Do not page on a brief spike.
4. Do not compare absolute `queued` values between two JDK builds as a standardized international benchmark; this is a **JDK-specific, estimated metric**.
5. Ensure application-level cancellation/timeouts and resource limits; virtual threads can raise concurrency high enough to exhaust connection pools or downstream quotas.

### Should You Change `setParallelism`?

`VirtualThreadSchedulerMXBean.setParallelism(int)` allows **adjusting target parallelism** at runtime (when supported by the implementation). The default is available processors; this value **is not a cap on total virtual threads**.

**Do not rush to raise parallelism when queued is high.** If a CPU-bound workload already saturates CPU, adding carriers usually fails to boost throughput and increases contention. If the bottleneck is pinned/native blocking, optimize code and inspect pinning first. For properly unmounting I/O-bound workloads, the queue can stay low even under many requests.

In controlled experiments, you can set the HotSpot startup property:

```bash
java -Djdk.virtualThreadScheduler.parallelism=4 \
     --add-modules jdk.management VirtualSchedulerProbe
```

This is an **implementation-specific option** of the JDK Reference Implementation, not guaranteed by Java SE across all VMs. Do not conclude 4 is optimal: measure throughput, p95/p99, CPU, and GC in the target environment. There is no need to tune `jdk.virtualThreadScheduler.maxPoolSize` without data and understanding of runtime limits.

## 11. Deployment Issues with Containers, JMX, and Toolchains

### 11.1. Containers and CPU Quotas

`Runtime.availableProcessors()` can reflect host CPU count or container quota depending on JVM configuration. Because **default parallelism follows the processor count seen by the JVM**, the same JAR can report different parallelism between a laptop and production Kubernetes. Use:

```bash
jcmd <PID> VM.flags
jcmd <PID> Thread.vthread_scheduler
```

Combine cgroup CPU metrics, thread dumps, and application metrics to understand causes. Never assume carrier count must always equal the vCPU count advertised by a cloud provider.

### 11.2. Environments Lacking `jdk.management` or Attach Permissions

- If `VirtualThreadSchedulerMXBean` is missing because a custom runtime image lacks the module, **repackage the `jlink` runtime** with `jdk.management`, or use `jcmd` when JDK tools and permissions are available.
- If `jcmd` cannot attach, check user, PID namespace, container setup, and security policy. Never open public debug/JMX ports just to "bypass" restrictions.
- For apps running on JDKs **older than 24**, the MXBean interface and `Thread.vthread_scheduler` **do not exist**; do not look for `--enable-preview` flags to make them appear.
- Tooling that collects only **platform ThreadMXBean** misses virtual-thread scheduling. Upgrade exporters/JMX dashboards to match JDK 24+.

### 11.3. Keep Observation Overhead Out of the Hot Path

Reading the MXBean is an observability operation and should not be called tens of thousands of times per request. Collect periodically from the monitoring subsystem, and scope `Thread.dump_to_file` and JFR event streams carefully. When queue growth occurs, take **a few thread dumps over time** instead of continuously dumping every VT in systems with millions of threads.

## 12. Common Misconceptions

| Symptom / assertion | Actual cause | Resolution |
| --- | --- | --- |
| "`poolSize=16` means there are 16 virtual threads." | `poolSize` counts **platform worker threads**, not VTs. | Check `mounted`/`queued` and application task metrics. |
| "`mounted=2` means only 2 requests." | Thousands of VTs may be parked without holding carriers. | Measure in-flight requests and dump/JFR; do not use mounted as request count. |
| "`queued=0` proves no tasks are waiting." | Scheduler queue differs from DB, latch, socket, or executor waiters. | Correlate downstream latency and application queues. |
| "`queued=500` is always a memory leak." | Could be legitimate CPU/load spike or transient burst. | Check trend, completion rate, CPU/p99, and stability. |
| "`poolSize > parallelism` is a JVM bug." | The scheduler can hold more platform workers than the target. | Inspect pinning/blocking and data in JFR/dumps. |
| "`getMountedVirtualThreadCount` must be thread-exact." | Javadoc specifies **estimate**, may overestimate/`-1`. | Use for trend tracking, not as a strict invariant. |
| `getQueuedVirtualThreadCount()==-1` | Implementation cannot determine/provide metric. | Record missing; do not treat as negative or zero queue. |
| `ThreadMXBean.getThreadCount` low despite 10,000 VTs | Legacy API only tracks platform threads. | Use `VirtualThreadSchedulerMXBean` and application telemetry. |
| `jcmd Thread.vthread_scheduler` not recognized | Pre-24 JDK or VM/vendor lacks diagnostic command. | Check `java -version`, `jcmd <PID> help`, tools from matching JDK. |
| `Thread.print` omits many parked VTs | Shows only mounted VTs alongside platform threads. | Use `Thread.dump_to_file -format=json` for broader view, still not guaranteed complete for all VTs. |
| "`synchronized` always pins the carrier." | That is **pre-JDK 24** knowledge. | JEP 491 resolved monitor-related pinning; check native/FFM and other blocking paths. |
| No `jdk.VirtualThreadPinned` event | Events have thresholds, configs, and varying blocking types. | Check recording/JFR config, dumps, CPU, and queue; do not conclude zero pinning with certainty. |
| Queue grows in container though laptop is fine | Different CPU quota/`availableProcessors`, downstream, or load. | Measure cgroup CPU throttling, parallelism, workload, and p99 in staging. |
| Enabling remote JMX to read scheduler exposes endpoint | Missing auth/TLS/network policy. | Use a controlled exporter with minimal required privileges. |

## 13. Exercises and Checklist

**Exercise 1 — Reading the numbers:** `parallelism=4`, `poolSize=6`, `mounted=3`, `queued=100`. How many virtual threads are alive? **Cannot be determined accurately**. The 100 queued do not necessarily include parked VTs, and poolSize counts platform workers.

**Exercise 2 — Parked vs queued:** 500 VTs are in `CountDownLatch.await()` and unmounted; must queue equal 500? **No**. They remain alive without waiting on the scheduler to resume; they are scheduled only when woken up.

**Exercise 3 — Tooling:** To read scheduler stats from a terminal on JDK 24, which command do you run? **`jcmd <PID> Thread.vthread_scheduler`**; to inspect pollers use **`Thread.vthread_pollers`**.

**Exercise 4 — API:** Does `ThreadMXBean.getThreadCount()` include virtual threads? **No**. Use **`VirtualThreadSchedulerMXBean`** for scheduler metrics and application metrics for live tasks.

**Exercise 5 — JVM flag:** Why does the demo use `-Djdk.virtualThreadScheduler.parallelism=2`? To deliberately create easily observable **CPU contention**, **not for production tuning**.

**Exercise 6 — Java 24:** Does `synchronized` still pin the carrier by default during I/O waits like in Java 21? **Not under the old monitor mechanism** thanks to JEP 491; native/FFM cases still require attention.

**Exercise 7 — Alerting:** Scheduler queue increases for 5 seconds, CPU 95%, p99 increases. Should you increase parallelism? **Inconclusive**. Inspect CPU-bound tasks, pinning, GC, and downstream; only change after A/B testing.

**Exercise 8 — Data source:** `getMountedVirtualThreadCount()` returns `-1`. Should dashboards report 0? **No**; this indicates **unknown/unavailable**, not a measurement of 0.

### Implementation Checklist

- [ ] Confirm **JDK 24+** and `jdk.management` availability in the runtime.
- [ ] Distinguish **carrier platform threads**, **mounted VTs**, **queued VTs**, and **parked/unmounted VTs**.
- [ ] Read `parallelism`, `poolSize`, `mounted`, `queued` from the MXBean or `jcmd`.
- [ ] Remember `mounted` and `queued` are **estimates**, and `-1` means unavailable.
- [ ] Do not use legacy `ThreadMXBean` to count virtual threads.
- [ ] Know `Thread.dump_to_file` gives a broader view than `Thread.print`, but **does not guarantee listing every parked VT**.
- [ ] Combine JFR `VirtualThreadPinned`/`SubmitFailed`, CPU, GC, and downstream latency.
- [ ] Do not apply outdated advice to "replace all `synchronized`" on **Java 24+**.
- [ ] Secure remote JMX, dump files, and JFR artifacts as they may contain sensitive data.
- [ ] Measure repeatedly under the **same JDK/build, CPU quota, and workload** before tuning the scheduler.
- [ ] Prioritize observability workflows and backpressure over blindly increasing parallelism.

## Official Documentation Still Applicable

1. [Oracle — Consolidated JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html): **JDK-8338890**, MXBean to monitor/manage scheduler; **JDK-8337199**, two new `jcmd` commands.
2. [Oracle Java SE 24 — `VirtualThreadSchedulerMXBean`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html): four metrics, `-1`/estimates, `setParallelism`, JMX ObjectName, JDK-specific interface.
3. [Oracle Java SE 24 — `jcmd`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html): `Thread.vthread_scheduler`, `Thread.vthread_pollers`, `Thread.print`, `Thread.dump_to_file`, and impact.
4. [Oracle Java SE 24 — Virtual Threads](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html): mount/unmount, carrier, pinning, JFR virtual-thread events, and thread dumps.
5. [Oracle Java SE 24 — `ThreadMXBean`](https://docs.oracle.com/en/java/javase/24/docs/api/java.management/java/lang/management/ThreadMXBean.html): manages only platform threads, does not monitor virtual threads.
6. [Oracle Java SE 24 — `Thread`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Thread.html): `Thread.ofVirtual`, scheduler implementation properties, and scheduling APIs.
7. [OpenJDK — JEP 444: Virtual Threads](https://openjdk.org/jeps/444): virtual threads finalized in Java 21 and the thread-per-request model.
8. [OpenJDK — JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): eliminates monitor-related pinning in Java 24, distinguishes native/foreign pinning.
9. [Oracle Java SE 27 — `VirtualThreadSchedulerMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html): confirms the API and metric semantics still apply when upgrading to newer JDKs.
