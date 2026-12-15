# Monitoring the Scheduler via JDK 24's New VirtualThreadSchedulerMXBean

> **Chapter:** Runtime Tools and Observability — **JAVA_VERSION_JAVA24**. This lesson introduces `jdk.management.VirtualThreadSchedulerMXBean`, a **JDK-specific JMX/MXBean interface**, added in **JDK 24** to monitor and adjust the target parallelism of the scheduler serving **virtual threads**. The focus is on collecting metrics, properly interpreting estimated metrics, combining `jcmd`/JFR tools, and making verified operational decisions.

**Currency as of November 2026:** Oracle confirms that `VirtualThreadSchedulerMXBean` has **`Since: 24`** and continues to be provided in **JDK 25, 26, and 27**; it is neither preview nor incubator. This is a **JDK-specific API in the `jdk.management` module**, not a standard Java SE library interface guaranteed across every JVM implementation. **JDK 24** also added two commands, `jcmd Thread.vthread_scheduler` and `Thread.vthread_pollers` (JDK-8337199). On **JDK 24+**, **JEP 491** changes how virtual threads interact with `synchronized`: they no longer pin the carrier merely because of entering an ordinary Java monitor. Avoid repeating guidance based on the JDK 21 assumption that every `synchronized` causes pinning.

## 1. Learning Objectives

After this lesson, you will know how to:

1. Distinguish between **virtual thread**, **carrier platform thread**, **scheduler target parallelism**, and **the number of virtual threads waiting to run**.
2. Obtain `VirtualThreadSchedulerMXBean` using `ManagementFactory.getPlatformMXBean(...)`.
3. Properly read `getParallelism()`, `getPoolSize()`, `getMountedVirtualThreadCount()`, and `getQueuedVirtualThreadCount()`.
4. Handle the `-1` sentinel for unknown metrics, without assuming the data is strictly exact.
5. Access the bean via `MBeanServer`/JMX with its official `ObjectName`.
6. Know that `setParallelism(int)` can **adjust the entire JVM**, but does not change the number of virtual threads or automatically resolve every bottleneck.
7. Use `jcmd Thread.vthread_scheduler`, `Thread.vthread_pollers`, thread dumps, and JFR for contextual diagnostics.
8. Design a **CPU-bound** test workload contrasted against **park/sleep** virtual threads, then observe how the metrics change.
9. Avoid confusing traditional `ThreadMXBean` with virtual thread counters.
10. Propose metric panels, alerts, investigation workflows, and experiments when tuning Java 24+ applications.

**Prerequisites:** JDK 24 or newer with the `jdk.management` module, basic knowledge of Java threads, `ProcessHandle` or PID when using `jcmd`. Examples use standard Java along with the JDK-specific management API; no external libraries are used.

## 2. The Problem to Solve: Thousands of Virtual Threads on Few Carriers

`Thread.ofVirtual()` or `Executors.newVirtualThreadPerTaskExecutor()` allows creating many virtual threads. Unlike platform threads, each virtual thread **does not need to be permanently bound to an OS thread**.

When a virtual thread needs to execute Java code, the scheduler **mounts** it onto a **carrier** (a platform thread). When the virtual thread waits for I/O or parks in a supported way, it usually **unmounts**, returning the carrier to another virtual thread.

~~~mermaid
flowchart TD
    A["Virtual threads: A, B, C, D, ..."] --> B["Virtual thread scheduler<br/>target parallelism = P"]
    B --> C["Carrier platform thread 1"]
    B --> D["Carrier platform thread 2"]
    B --> E["Carrier platform thread ..."]
    C --> F["Execute Java code of virtual thread A"]
    D --> G["Execute Java code of virtual thread B"]
    F --> H["A waits on I/O → unmount"]
    H --> B
    B --> I["A becomes ready again → queued"]
~~~

**Read the diagram as a conceptual model, not a scheduler contract:** OpenJDK/HotSpot's scheduler is implemented using `ForkJoinPool`; queuing behavior, work stealing, compensation for blocked carriers, and actual execution depend on the runtime version.

### Three State Groups to Distinguish

| Group | Example | Necessarily occupies a carrier? |
|---|---|---|
| **Mounted** | Virtual thread executing Java on a carrier | **Yes**, at the time of observation |
| **Queued/runnable** | Virtual thread ready to start/resume but waiting for the scheduler | **Not yet**, waiting to be mounted |
| **Parked/waiting** | Virtual thread waiting on I/O, timer, lock, or a supported signal | **Usually no**, though pinning exceptions exist |

**There is no formula `virtualThreadCount = mounted + queued`.** A virtual thread may be **parked** without belonging to either of these two groups. Furthermore, queued/mounted are **instantaneous estimates** that can change even while you are reading them.

### Connection to JDK 24 and JEP 491

Starting in **JDK 24**, `synchronized` no longer automatically causes a virtual thread to pin its carrier merely because of an ordinary Java monitor (JEP 491). However, **native methods** and **foreign-function calls** can still pin the carrier, reducing the ability to unmount while waiting. Therefore, **do not** use the old argument "any synchronized causes pinning" to explain a dashboard on JDK 24–27.

## 3. Where Is the New API Located and What Is Its Status?

Fully qualified interface name:

~~~java
jdk.management.VirtualThreadSchedulerMXBean
~~~

- **Package:** `jdk.management`.
- **Module:** `jdk.management` (JDK-specific, exported API).
- **Since:** **24**.
- **Official JMX ObjectName:** `jdk.management:type=VirtualThreadScheduler`.
- **Superinterface:** `java.lang.management.PlatformManagedObject`.
- **How to obtain within the same JVM:** `ManagementFactory.getPlatformMXBean(VirtualThreadSchedulerMXBean.class)`.
- **How to use in JMX tools:** read the MBean at the ObjectName above; `ManagementFactory.getPlatformMXBean(connection, ...)` can be used if you have an `MBeanServerConnection`.

**This is not a preview JEP and does not require `--enable-preview`.** It does not use `jdk.incubator.*` or `--enable-native-access`. However, **modular code with `module-info.java`** must declare dependencies on `jdk.management` and `java.management`; classpath applications can resolve this module according to the runtime/JDK configuration.

Oracle JDK 24 Release Notes (JDK-8338890) describe this as a new interface to observe and manage the scheduler via JMX. The feature remains present in the JDK 27 Javadoc with **the same core methods**.

## 4. Four Important Metrics and One Adjustment Operation

~~~text
VirtualThreadSchedulerMXBean
├── int  getParallelism()
├── void setParallelism(int size)
├── int  getPoolSize()
├── int  getMountedVirtualThreadCount()
└── long getQueuedVirtualThreadCount()
~~~

| Method | Meaning | What must not be inferred |
|---|---|---|
| **`getParallelism()`** | Scheduler's **target parallelism** | Not the total number of virtual threads or the number of OS cores always in use |
| **`getPoolSize()`** | Number of carrier **platform threads created and not yet terminated** in the pool | Not the number of busy carriers; can be **greater than target parallelism** |
| **`getMountedVirtualThreadCount()`** | **Estimate** of the number of currently mounted virtual threads; may return `-1` | Not the number of live virtual threads; may **overestimate** reality |
| **`getQueuedVirtualThreadCount()`** | **Estimate** of the number of virtual threads queued to start/resume; may return `-1` | Does not count all threads waiting on I/O/timers; not an exact queue size |
| **`setParallelism(int size)`** | Changes the **target parallelism** of the running scheduler | Does not start or terminate virtual threads to match this value |

### 4.1. Target Parallelism Values

According to the Oracle/HotSpot implementation note, the scheduler is a `ForkJoinPool` with:

- **Default parallelism:** equal to `Runtime.getRuntime().availableProcessors()`.
- **Minimum target parallelism:** **1**.
- **Maximum target parallelism:** **32767** per Javadoc.
- **`setParallelism(0)`** or out-of-range values throw `IllegalArgumentException`.
- A JVM/provider that does not support changing the target may throw `UnsupportedOperationException`.

`getParallelism()` gives the **target level**. It **does not strictly bound** the number of carriers the scheduler can create in every situation. `getPoolSize()` can be **greater than `getParallelism()`**, for example due to compensation mechanisms for blocked workers; do not conclude the metric is wrong if you see that.

### 4.2. Sentinel and Estimation Accuracy

The Javadoc allows:

- `getPoolSize() == -1` if the thread count is unknown.
- `getMountedVirtualThreadCount() == -1` if the mounted count is unknown.
- `getQueuedVirtualThreadCount() == -1` if the queued count is unknown.
- Mounted and queued may **overestimate**.

Therefore, **`-1` means unknown**, not negative one live thread. When exporting to metrics systems, mark missing/unknown or drop the sample, rather than plotting `-1` as a real count and computing wrong ratios.

### 4.3. Why Read the Metrics Separately?

Measurements from the MXBean are not an **atomic snapshot of the entire scheduler**. A virtual thread can run/park/unpark between two reads; the sum or difference of metrics must not be treated as a strict logical invariant.

For operational observability, prefer **time series over multiple samples**, alongside workload/latency/CPU, instead of guessing root causes from a single data point.

## 5. Simple Example: Reading Scheduler Metrics Directly

Create **`VirtualSchedulerSnapshot.java`**:

~~~java
import java.lang.management.ManagementFactory;

import jdk.management.VirtualThreadSchedulerMXBean;

public class VirtualSchedulerSnapshot {

    public static void main(String[] args) {
        VirtualThreadSchedulerMXBean scheduler =
                ManagementFactory.getPlatformMXBean(
                        VirtualThreadSchedulerMXBean.class);

        if (scheduler == null) {
            System.out.println(
                    "Virtual thread scheduler MXBean is unavailable");
            return;
        }

        System.out.println("ObjectName = " + scheduler.getObjectName());
        System.out.println("Parallelism = " + scheduler.getParallelism());
        System.out.println("Pool size = " + scheduler.getPoolSize());
        System.out.println("Mounted = "
                + scheduler.getMountedVirtualThreadCount());
        System.out.println("Queued = "
                + scheduler.getQueuedVirtualThreadCount());
    }
}
~~~

Compile and run on **JDK 24+**:

~~~shell
java --version
javac VirtualSchedulerSnapshot.java
java VirtualSchedulerSnapshot
~~~

An **illustrative** output format (not actual measurements from this lesson):

~~~text
ObjectName = jdk.management:type=VirtualThreadScheduler
Parallelism = 8
Pool size = 0
Mounted = 0
Queued = 0
~~~

The numbers can vary widely, even right after JVM startup. Because the scheduler has not created carriers yet without load, it may report `pool size = 0` while `parallelism` is a non-zero target level.

**Do not assert the numbers above as expected unit test output.** Only verify the ObjectName, return types, valid ranges, and that no exception occurs.

### 5.1. Why Can't `ManagementFactory.getThreadMXBean()` Replace It?

`ManagementFactory.getThreadMXBean()` returns `java.lang.management.ThreadMXBean`, which primarily monitors **platform threads**. Since JDK 24, its Javadoc explicitly states that it **does not support monitoring or managing virtual threads**; `getThreadCount()` and `getTotalStartedThreadCount()` are not the total number of virtual threads.

| Tool | What does it count/observe? |
|---|---|
| `ThreadMXBean.getThreadCount()` | Live platform threads |
| `VirtualThreadSchedulerMXBean.getPoolSize()` | Carrier threads created by the scheduler and not yet terminated |
| `VirtualThreadSchedulerMXBean.getMountedVirtualThreadCount()` | Estimated virtual threads currently occupying a carrier |
| `VirtualThreadSchedulerMXBean.getQueuedVirtualThreadCount()` | Estimated virtual threads waiting for scheduling |
| `jcmd Thread.dump_to_file` | Thread stack details within the scope supported by the JDK; different from aggregate metrics |

**Do not add `ThreadMXBean.getThreadCount()` and `getMountedVirtualThreadCount()` to find OS thread counts**: those sets can overlap via carriers, and the items being counted are not of the same kind.

## 6. Hands-on Example: Comparing CPU-bound and Parked Virtual Threads

To see that **queued** does not equal all virtual threads, try two phases:

- **CPU-bound:** Many virtual threads are ready to run and execute a short CPU loop. If target parallelism is low, some tasks may queue up.
- **Parked/timed wait:** Virtual threads use `Thread.sleep(...)`, usually unmounting from their carriers. They still exist without needing to stay continuously in **mounted/queued**.

**This is a simulated workload for learning observability**, not a production benchmark. Do not use long spin-wait loops in a real service.

Create **`VirtualSchedulerWorkload.java`**:

~~~java
import java.lang.management.ManagementFactory;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

import jdk.management.VirtualThreadSchedulerMXBean;

public class VirtualSchedulerWorkload {

    private static final int TASKS = 24;

    private static void printSample(
            String phase,
            VirtualThreadSchedulerMXBean bean,
            AtomicInteger completed) {
        System.out.printf(
                "%s parallelism=%d pool=%d mounted=%d queued=%d done=%d%n",
                phase,
                bean.getParallelism(),
                bean.getPoolSize(),
                bean.getMountedVirtualThreadCount(),
                bean.getQueuedVirtualThreadCount(),
                completed.get()
        );
    }

    private static void runPhase(
            String name,
            boolean cpuBound,
            VirtualThreadSchedulerMXBean bean)
            throws InterruptedException {

        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger completed = new AtomicInteger();
        Thread[] threads = new Thread[TASKS];

        for (int i = 0; i < TASKS; i++) {
            threads[i] = Thread.ofVirtual()
                    .name(name + "-vt-" + i)
                    .start(() -> {
                        try {
                            start.await();
                            if (cpuBound) {
                                long deadline =
                                        System.nanoTime() + 150_000_000L;
                                while (System.nanoTime() < deadline) {
                                    Thread.onSpinWait();
                                }
                            } else {
                                Thread.sleep(Duration.ofMillis(350));
                            }
                        } catch (InterruptedException ex) {
                            Thread.currentThread().interrupt();
                        } finally {
                            completed.incrementAndGet();
                        }
                    });
        }

        start.countDown();

        // Take multiple samples: metrics are estimates, not snapshots.
        for (int sample = 0; sample < 15; sample++) {
            printSample(name, bean, completed);
            Thread.sleep(Duration.ofMillis(100));
        }

        for (Thread thread : threads) {
            thread.join();
        }

        printSample(name + "-final", bean, completed);
    }

    public static void main(String[] args)
            throws InterruptedException {
        VirtualThreadSchedulerMXBean bean =
                ManagementFactory.getPlatformMXBean(
                        VirtualThreadSchedulerMXBean.class);

        if (bean == null) {
            throw new IllegalStateException(
                    "JDK virtual thread scheduler MXBean not available");
        }

        System.out.println("scheduler=" + bean.getObjectName());
        runPhase("cpu", true, bean);
        runPhase("sleep", false, bean);
    }
}
~~~

### Running the Test

On JDK 24+:

~~~shell
javac VirtualSchedulerWorkload.java
java -Djdk.virtualThreadScheduler.parallelism=2 VirtualSchedulerWorkload
~~~

The property `jdk.virtualThreadScheduler.parallelism` is documented in the Java 24 `Thread` implementation note; place it before the main class name so the JVM picks it up at startup. The command above limits the **initial target parallelism** to 2 in the test JVM to make queuing easier to observe.

**Do not run this CPU-bound test on a production JVM.** It creates 24 short CPU-busy tasks solely for demonstration; exact timings and counts still depend on scheduling and the test machine.

### How to Read the Output

A line looks like:

~~~text
cpu parallelism=2 pool=2 mounted=2 queued=14 done=8
~~~

This line **only illustrates the format**, and does not claim the program always prints those numbers. In practice, the sampler might catch `queued=0` if the load finishes fast enough or due to scheduling between reads.

| What you may see | Reasonable interpretation |
|---|---|
| `cpu` phase shows rising queued | Many runnable tasks are competing for carriers/scheduler |
| `cpu` phase has mounted around parallelism | Carriers are busy executing virtual threads |
| `sleep` phase shows small mounted/queued even with many incomplete tasks | Virtual threads are **sleeping/parked** and generally do not occupy carriers |
| Pool size stays the same after load drops | Created carriers **have not terminated yet**, which does not mean they are still busy |
| Mounted/queued has value `-1` | Runtime cannot return a measurement, **not negative load** |

**Do not infer performance from `queued` alone.** A transient queue spike when a batch starts is normal. To conclude overload, you also need latency, throughput, CPU, blocking I/O, and actual request counts.

### What If You Replace `Thread.sleep` with Blocking Network I/O?

In cases of I/O where the JDK supports unmounting, you may see many virtual threads waiting on the network while the mounted count stays low. **Do not** equate that with an idle service: requests may still be waiting on upstream, a connection pool, or timeouts. In that case, correlate HTTP/DB metrics, `jcmd Thread.vthread_pollers`, and socket JFR events.

## 7. Monitoring Through the JMX MBeanServer

The new MXBean is automatically registered with the **platform MBeanServer** under the exact name:

~~~text
jdk.management:type=VirtualThreadScheduler
~~~

This name differs from `java.lang:type=Threading` used by `ThreadMXBean`. In JMX, the getters are exposed as **attributes**, such as `Parallelism`, `PoolSize`, `MountedVirtualThreadCount`, and `QueuedVirtualThreadCount`.

### 7.1. Accessing via ObjectName in the Same JVM

Create **`VirtualSchedulerJmxProbe.java`**:

~~~java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;
import javax.management.ObjectName;

public class VirtualSchedulerJmxProbe {

    public static void main(String[] args) throws Exception {
        MBeanServer server =
                ManagementFactory.getPlatformMBeanServer();

        ObjectName name = new ObjectName(
                "jdk.management:type=VirtualThreadScheduler"
        );

        if (!server.isRegistered(name)) {
            System.out.println("VirtualThreadScheduler MXBean unavailable");
            return;
        }

        Object parallelism = server.getAttribute(name, "Parallelism");
        Object poolSize = server.getAttribute(name, "PoolSize");
        Object mounted = server.getAttribute(
                name, "MountedVirtualThreadCount");
        Object queued = server.getAttribute(
                name, "QueuedVirtualThreadCount");

        System.out.println("Parallelism=" + parallelism);
        System.out.println("PoolSize=" + poolSize);
        System.out.println("Mounted=" + mounted);
        System.out.println("Queued=" + queued);
    }
}
~~~

Run:

~~~shell
javac VirtualSchedulerJmxProbe.java
java VirtualSchedulerJmxProbe
~~~

This approach lets you observe the MBean by its **standard name** without referencing the `jdk.management.VirtualThreadSchedulerMXBean` class in source code. However, it still requires **the runtime to actually have that bean**, which not every Java SE JVM implements.

### 7.2. Proxy for a Remote JMX Connection

If an administration tool already has an authenticated and secured `MBeanServerConnection`, it can obtain a typed proxy:

~~~java
// Illustrative snippet inside a method that already has MBeanServerConnection connection:
VirtualThreadSchedulerMXBean remote =
        ManagementFactory.getPlatformMXBean(
                connection,
                VirtualThreadSchedulerMXBean.class);

if (remote != null) {
    System.out.println(remote.getQueuedVirtualThreadCount());
}
~~~

Using this code requires importing `java.lang.management.ManagementFactory`, `javax.management.MBeanServerConnection`, and `jdk.management.VirtualThreadSchedulerMXBean`.

**Security:** Remote JMX is a sensitive administrative interface, especially because the bean has **`setParallelism`**. Do not enable unauthenticated JMX on public networks. Prefer management tooling with authentication, TLS, access control, and restricted network scope; avoid publishing JMX ports directly from containers to the Internet.

### 7.3. Modular Applications

If the application uses `module-info.java`, explicitly declare dependencies:

~~~java
module com.example.scheduler.monitor {
    requires java.management;
    requires jdk.management;
}
~~~

On the classpath, module changes are usually unnecessary, but a minimal runtime built with `jlink` may **not contain `jdk.management`**. In that case, verify the module is present and include it in the appropriate runtime image. Do not try using `--add-modules jdk.incubator.*`; this bean belongs to the **official JDK module `jdk.management`**.

## 8. setParallelism: Changing the Scheduler at Runtime

API:

~~~java
void setParallelism(int size)
~~~

According to the Javadoc, it **adjusts the target parallelism** of the scheduler. Increasing it can allow the scheduler to use more carriers when needed; decreasing it can reduce the number of carriers the scheduler uses. However, the change **does not force every mounted thread to unmount immediately** and does not automatically adjust application backpressure.

### Example for Test JVMs Only

~~~java
// Assuming VirtualThreadSchedulerMXBean bean has already been obtained:
int original = bean.getParallelism();

try {
    bean.setParallelism(2); // Test in an isolated JVM only!
    System.out.println("New parallelism=" + bean.getParallelism());

    // Generate test load and observe latency/queued/pool/CPU.
} finally {
    bean.setParallelism(original);
}
~~~

This is an **illustrative code snippet**, not a standalone program. `setParallelism` can throw `IllegalArgumentException` or `UnsupportedOperationException` per the Javadoc; for safe handling in real tooling, you must catch/log errors during both **set** and **restore** and never continue assuming the old configuration was restored.

**Operational warning:** This is a **JVM-wide scheduler change**, not scoped to a single request, executor, or group of virtual threads. It affects all workloads sharing the default virtual thread scheduler in the same JVM. Only change it with an owner, administrative authorization, and a rollback plan after observing sufficient data.

### When Might Tuning Be Considered?

- An A/B experiment proves CPU-bound tasks are queuing while **actual CPU quota/headroom remains** and latency is impacted.
- The application has controllable load phases that warrant evaluating a target change alongside metrics.
- Investigating specific runtime conditions with JDK/vendor guidance.

**Do not use `setParallelism` as the sole fix for:**

- Database/network blocking due to a slow downstream.
- A connection pool or rate limiter set too low.
- Prolonged native/FFM pinning.
- Already saturated host/container CPU.
- Queue growth from upstream sending too many requests without backpressure.

If CPU is already at its limit, raising target parallelism may only increase contention, context switching, and memory overhead.

### Distinguishing from Startup JVM Properties

| Configuration method | Scope | When applied |
|---|---|---|
| `-Djdk.virtualThreadScheduler.parallelism=N` | Initial parallelism of the default scheduler | **When the JVM/scheduler is created**, per JDK implementation |
| `-Djdk.virtualThreadScheduler.maxPoolSize=N` | Configured limit on carriers the scheduler may use, per JDK implementation | At scheduler initialization; **not an MXBean setter** |
| `VirtualThreadSchedulerMXBean.setParallelism(N)` | Changes **target parallelism** of the running scheduler | At runtime, JVM-wide |

According to the JDK 24 `Thread` Javadoc, `maxPoolSize` defaults to 256, while `parallelism` defaults to `availableProcessors()`. **Target parallelism is not maximum pool size.** Do not use `setParallelism` as if it could change `maxPoolSize`, and do not assume every JVM implementation must use these exact system properties.

## 9. New jcmd Commands in JDK 24

In addition to the MXBean, **JDK 24** adds two diagnostic commands (JDK-8337199):

~~~shell
jcmd <PID> Thread.vthread_scheduler
jcmd <PID> Thread.vthread_pollers
~~~

**Meaning:**

- **`Thread.vthread_scheduler`:** Information about the virtual thread scheduler, target parallelism, thread counts, and several counters. May also include **delayed-task schedulers** supporting virtual threads performing timed operations.
- **`Thread.vthread_pollers`:** Information about the **I/O pollers** used for virtual threads blocked in network I/O.

These commands are **not** MBean getters; they provide a diagnostic snapshot in the JDK's command output format. Do not build a production parser tightly coupled to every text line of `jcmd`, as the format can change.

### Complete Usage

~~~shell
# List Java processes (visible to jcmd):
jcmd -l

# Check whether the target JVM supports the commands:
jcmd <PID> help Thread.vthread_scheduler
jcmd <PID> help Thread.vthread_pollers

# Diagnostics:
jcmd <PID> Thread.vthread_scheduler
jcmd <PID> Thread.vthread_pollers
~~~

`<PID>` is the **actual process ID**; replace it with the number when running (do not type literal angle brackets into the shell).

**Attach requirements:** According to the Oracle `jcmd` manual, the tool must run **on the same machine**, typically with the **same effective user/group** as the target JVM. In containers or Kubernetes, PID namespaces, attach permissions, images lacking JDK tools, or JVM options can make attaching harder. Do not use `jcmd` as a high-frequency periodic metric source if MXBean/JMX suffices.

### Comparing MXBean and jcmd

| Tool | Strengths | Limitations |
|---|---|---|
| `VirtualThreadSchedulerMXBean` | Programmatic metrics via Java/JMX, easy time series collection | Estimated metrics, does not explain per-stack causes |
| `Thread.vthread_scheduler` | Snapshot with additional counters/details from the JVM | Text format/fields depend on build |
| `Thread.vthread_pollers` | Observes I/O polling infrastructure for virtual threads | Not a counter of all virtual threads waiting on I/O |
| `Thread.dump_to_file` | Thread stacks and states for analysis | Overhead and file size grow with workload |
| **JFR** | Time-stamped events: pinning, submit failures, I/O/blocking | Requires configuring/interpreting event thresholds and overhead |

## 10. Thread Dumps and JFR to Explain a Growing Queue

The MXBean tells you **what is happening in aggregate**; it does not tell you **which** virtual thread is causing slowness. When `queued` is high or throughput drops, you need to dig deeper.

### 10.1. Thread Dumps

On JDK 24+, you can generate a thread dump:

~~~shell
jcmd <PID> Thread.dump_to_file -format=text threads.txt
jcmd <PID> Thread.dump_to_file -format=json threads.json
~~~

Choose one format at a time as needed, avoiding overwriting files with the same name. Oracle states that these thread dumps can capture virtual threads, including threads waiting on network and threads created via `ExecutorService`, but **they are not a perfect snapshot of every virtual thread in all situations**; they differ from traditional thread dumps in the kinds of metadata included.

**Security warning:** Thread dumps can contain request names, stack frames, resource paths, and internal details. Store files with least-privilege permissions and reasonable retention, and avoid sending them automatically into public logs.

### 10.2. JFR Events Related to Virtual Threads

Several important events according to Oracle documentation:

| Event | Meaning | Default |
|---|---|---|
| `jdk.VirtualThreadStart` | Virtual thread starts | **Disabled** by default |
| `jdk.VirtualThreadEnd` | Virtual thread ends | **Disabled** by default |
| `jdk.VirtualThreadPinned` | Virtual thread pins carrier longer than threshold | **Enabled**, typically 20 ms threshold |
| `jdk.VirtualThreadSubmitFailed` | Error when scheduler submits/starts or unparks virtual thread | **Enabled** by default |
| `jdk.SocketRead` / `jdk.SocketWrite` | Data and duration of socket operations | Depends on recording configuration, usually has threshold |

Example of recording JFR during a test JVM run:

~~~shell
java -XX:StartFlightRecording=filename=virtual-threads.jfr,dumponexit=true,settings=profile \
     -jar your-app.jar
~~~

`your-app.jar` is an **artifact placeholder**; replace it with the real application. On PowerShell, put the command on one line.

Inspect the recording after the JVM dumps the JFR file:

~~~shell
jfr summary virtual-threads.jfr
jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed virtual-threads.jfr
~~~

If you want to track detailed **Start/End** events, you need to enable them in a suitable **JFR configuration**; do not assume the default recording contains the full lifecycle of all virtual threads. In applications with huge numbers of virtual threads, enabling Start/End for every thread can generate **massive data volume**. Ensure event/threshold selection and data access permissions follow operational policy.

### 10.3. Interpreting Pinning Accurately on JDK 24+

Since JEP 491, `synchronized` is no longer a **default** reason for a virtual thread to pin its carrier. Pinning can still occur when executing a native method or foreign function; if a `VirtualThreadPinned` event appears, inspect the actual stack. **Do not** immediately conclude every pin is caused by synchronized solely from the event name.

Pinning can reduce carrier utilization, but **does not by itself make a program produce incorrect results**. Distinguish scalability/latency issues from correctness bugs.

## 11. Observation Map: From Metrics to Causes

Many situations can cause `queued` to rise, but their fixes differ.

| Symptom | Reasonable hypothesis | What to cross-check |
|---|---|---|
| Queued rises while CPU is near 100% quota | CPU-bound work is competing for carriers | Host/container CPU, app CPU profile, throughput |
| Queued stays high, mounted high, latency rises | Scheduler cannot keep up with runnable work | Load pattern, per-request durations, runnable tasks, jcmd scheduler |
| Pool size higher than parallelism | Scheduler has more existing carriers, possibly from blocking compensation | JFR pinning, native calls, thread stacks |
| Mounted low, queued low, but request latency high | Threads are waiting on I/O/downstream or throttled upstream | Socket events, DB connection pool, HTTP metrics |
| Queued = 0 but service stops processing requests | Bottleneck may be in accept queue, lock, rate limiter, or outside scheduler | Server request queue, worker admission control |
| Mounted/queued = -1 | Metric unavailable | Runtime/build support, whether metric exporter handles sentinel |
| VirtualThreadSubmitFailed appears | Scheduler hit submit/unpark issue, possibly resource exhaustion | JFR stacks, resource exhaustion, JVM logs |
| Increasing `setParallelism` does not raise throughput | Bottleneck is not at target parallelism | CPU, I/O, lock contention, downstream SLO |

**There is no single diagnostic formula.** Use **aligned time series** and traces to establish the relationship between the scheduler, latency, and useful work.

### Example Practical Investigation Workflow

~~~mermaid
flowchart TD
    A["Alert: p95/p99 latency spike"] --> B["Check CPU, memory, I/O,<br/>queued/mounted/pool/parallelism"]
    B --> C{"Queued high across multiple samples?"}
    C -->|"No"| D["Prioritize checking downstream,<br/>DB pool, I/O, locks, admission"]
    C -->|"Yes"| E{"Is CPU saturated?"}
    E -->|"Yes"| F["CPU profiling, reduce CPU-bound work,<br/>backpressure, increase quota if justified"]
    E -->|"No"| G["jcmd scheduler + dump + JFR"]
    G --> H{"Pinning/native blocking?"}
    H -->|"Yes"| I["Reduce/change native blocking,<br/>control pinning"]
    H -->|"Unclear"| J["Run A/B test on target parallelism,<br/>inspect latency/CPU/throughput"]
    F --> K["Re-run load test and monitor"]
    I --> K
    J --> K
    D --> K
~~~

## 12. Exporting Metrics to Dashboards Properly

Some suggested metric names (chosen by the **application**, not official JDK names):

~~~text
jvm_virtual_scheduler_parallelism
jvm_virtual_scheduler_pool_size
jvm_virtual_scheduler_mounted_threads
jvm_virtual_scheduler_queued_threads
~~~

**Definitions:**

| Metric | Unit | Type | Notes |
|---|---|---|---|
| `jvm_virtual_scheduler_parallelism` | Target threads | Gauge | Target, not actual thread count |
| `jvm_virtual_scheduler_pool_size` | Platform threads | Gauge | Existing carriers, not busy count |
| `jvm_virtual_scheduler_mounted_threads` | Virtual threads | Gauge/estimate | Do not sum as total virtual threads |
| `jvm_virtual_scheduler_queued_threads` | Virtual threads | Gauge/estimate | May overestimate; excludes parked threads |
| `app_request_duration_seconds` | Seconds | Histogram | **Application**-generated metric to correlate scheduler with latency |
| `app_in_flight_requests` | Requests | Gauge | Not synonymous with queued |
| `process_cpu_usage` | CPU | Gauge/rate | Helps rule out lack of CPU headroom |

When a metric is `-1`, **drop the sample or mark it unavailable**—do not send negative values into charts. You can sample every **1–5 seconds** depending on observability granularity, then compute appropriate rolling averages/maxes/percentiles. Do not invoke the metric exporter at ultra-high frequencies just because Java provides a convenient getter.

### Alerts Should Be Multi-Signal

**Do not set rules like `queued > 10 => error` for every service.** Queue increases during brief bursts are normal; appropriate thresholds depend on workload and SLOs.

A **framework-only** rule suggestion to calibrate against data:

~~~text
Alert for investigation when:
- queued remains elevated across multiple samples over a meaningful window;
- and p95/p99 latency or timeout/error rate rises concurrently;
- or JFR reports VirtualThreadSubmitFailed with resources near limits;
- or throughput drops while admission rate remains constant.
~~~

**Do not treat the queued/parallelism ratio as a throughput guarantee.** Queued is an estimate and the scheduler adapts to load; parallelism is a target, not guaranteed capacity.

### Cardinality and Security

Do not attach `virtualThreadId`, raw stack trace, unique request ID, or user ID labels to every scheduler metric. Use stable labels such as `service`, `instance`, `jdk_version`, `environment`, and `scheduler` as actually needed. This limits cardinality explosion and information leakage risk.

## 13. A/B Test Before Tuning Parallelism

A `setParallelism` or startup property change must be evaluated like a runtime experiment:

| Component | Baseline | Variant |
|---|---|---|
| JDK build/vendor | Exact same build | Same build |
| Service/image | Same commit/config | Same commit/config |
| CPU quota/limits | Identical | Identical |
| Parallelism | Default or known value | New justified value |
| Workload | Same request mix, concurrency, duration | Identical |
| Metrics | Queued, mounted, pool, CPU, latency, throughput | Same instrumentation |
| JFR/jcmd | Capture diagnostics as needed | Capture equivalent |
| Conclusion | Real measurements with distributions | Evaluate SLOs and cost |

### Suggested Procedure

1. Set a clear goal: reduce p99 latency when CPU-bound tasks queue, or raise throughput without exceeding CPU quota.
2. Measure baseline across sufficiently long runs; record median/p95/p99, error rate, CPU, pool, and queued.
3. Change only **target parallelism**, keeping the same JDK, heap, GC, image, and workload.
4. Observe both **post-warmup steady state** and burst load scenarios. Do not look only at peak throughput.
5. If there is no improvement or a regression occurs, **restore the old configuration**.
6. Only roll out after staging/canary under realistic conditions meets the criteria.

**Do not evaluate an A/B test by running JDK 24 default against JDK 27 with a different parallelism:** New JDKs also change GC, JIT, scheduler, virtual thread synchronization, and other infrastructure. An experiment must isolate the effect of the runtime version.

### Container Considerations

`Runtime.availableProcessors()` can be affected by CPU quota/cpuset; when container resources change, the default target may change. Record `java --version`, `availableProcessors()`, CPU quota, `getParallelism()`, and `getPoolSize()` of the **exact production JVM**, rather than guessing from host physical CPUs.

## 14. Important Limitations When Using the MXBean

### 14.1. The MXBean Is JDK-Specific

The class resides in `jdk.management`, not standard Java SE `java.management`. A custom/`jlink` runtime or another implementation might lack the MXBean; management tools need a **fallback** (such as JFR/jcmd/server metrics) and must not crash the entire application merely because the bean is absent.

### 14.2. Not the Total Number of Virtual Threads

`getMountedVirtualThreadCount()` **does not** count all created or live virtual threads. `getQueuedVirtualThreadCount()` **does not** count virtual threads parked on I/O/timers. `getPoolSize()` counts platform carriers created by the scheduler. If you need to observe specific lifecycles, consider application-layer instrumentation or JFR Start/End with sensible sampling/limits.

### 14.3. Not a Profiler

The MXBean provides **aggregate** numbers. It does not reveal which stack causes pinning, CPU hotspots, connection pool saturation, or which thread is reading a socket. That is why **JFR**, `jcmd`, and business metrics are necessary.

### 14.4. JMX Management Has Write Impact

`setParallelism` is an operation that can affect the processing capacity of the **entire JVM**. If an exporter or operator only needs read access, configure **read-only** permissions where infrastructure allows, rather than granting full JMX write permissions to a dashboard.

### 14.5. Scheduler Target Is Not Admission Control

Increasing or decreasing parallelism does not precisely limit accepted requests, DB connections, created virtual threads, or existing tasks. Use **semaphores/rate limiters/bounded queues** at the application layer to control resources and backpressure, not `setParallelism` as a total request quota.

## 15. Troubleshooting Common Issues

| Symptom | Possible cause | Resolution |
|---|---|---|
| `cannot find symbol: VirtualThreadSchedulerMXBean` | Pre-JDK 24 compiler, `jdk.management` module missing/unresolved | Use JDK 24+ with required modules; for named modules add `requires jdk.management` |
| `NoClassDefFoundError` at runtime | Older runtime or `jlink` image missing module | Align build/runtime, include module, or use fallback |
| `ManagementFactory.getPlatformMXBean(...)` returns `null` | JVM does not implement this MXBean | Check vendor/build; do not assume all JVMs support it |
| `getPoolSize() == 0` even though parallelism > 0 | Pool has not needed to create carriers yet or currently has no work | Generate workload and re-measure; do not treat as an error |
| Queued spikes in a few samples | Burst of runnable tasks, CPU contention | Correlate with latency, CPU, load instead of hard alerting |
| Queued near 0 but requests remain slow | I/O/downstream/locks or admission queue outside scheduler | Inspect JFR socket, DB pool, server metrics |
| Pool size larger than parallelism | Pool may create additional carriers as needed | Monitor blocked/native/pinning; do not treat as a bug |
| Mounted/queued = `-1` | Metric unknown | Do not compute with sentinel; use alternative observation |
| `setParallelism(0)` rejected | Value outside valid range | Set within 1..32767 per Javadoc and operational limits |
| `setParallelism` throws `UnsupportedOperationException` | Runtime does not support changing target | Do not try to bypass; use runtime-supported config |
| `setParallelism` worsens latency | CPU saturation/contended work or another bottleneck | Restore, measure CPU and SLOs, reduce contention |
| `jcmd <PID>` fails to attach | Permissions, container namespace, image missing tools | Check PID, effective user, runtime image, attach policy |
| JFR lacks `VirtualThreadStart/End` | Events disabled by default | Explicitly configure if truly needed; control overhead |
| JFR shows `VirtualThreadPinned` | Native/foreign-function pinning or related condition | Inspect actual stack; do not blame `synchronized` by default on JDK 24+ |
| Remote JMX unreachable | JMX connector not enabled, network auth/TLS/ACL | Fix security and network policy; never expose unauthenticated ports |
| JDK 21 lacks MXBean | Interface was added in JDK 24 | Use JDK 24+ or appropriate JDK 21 observability solutions |

## 16. Hands-on Exercises

1. **Read the API:** Obtain `VirtualThreadSchedulerMXBean` via `ManagementFactory.getPlatformMXBean`. Print the ObjectName and all four metrics.
2. **Estimated results:** Explain why `mounted=20` does not prove the JVM has only 20 virtual threads.
3. **Sentinel:** Design how an exporter handles `queued=-1` without distorting latency/throughput charts.
4. **Pool size:** Why is `poolSize=10`, `parallelism=8` a potentially valid state?
5. **CPU workload:** Run `VirtualSchedulerWorkload` with `-Djdk.virtualThreadScheduler.parallelism=2` in a test JVM and collect multiple queued/mounted samples.
6. **Sleep workload:** Compare the `sleep` and `cpu` phases. Why do 24 sleeping virtual threads not necessarily produce queued=24?
7. **JMX ObjectName:** Use `MBeanServer.getAttribute` to read `Parallelism` and `QueuedVirtualThreadCount` at `jdk.management:type=VirtualThreadScheduler`.
8. **Tuning:** In a separate test JVM, try `setParallelism(2)` and restore the original value. Document why this must not be done arbitrarily in production.
9. **jcmd:** Run `jcmd <PID> Thread.vthread_scheduler` and `Thread.vthread_pollers`; describe what information each command provides.
10. **Thread dump:** Generate a JSON dump; compare it with MXBean metrics and list two kinds of data that one tool provides and the other does not.
11. **JFR:** Record `VirtualThreadPinned`/`VirtualThreadSubmitFailed`. Explain the difference between the scheduler queue and pinning.
12. **ThreadMXBean:** Why is `ManagementFactory.getThreadMXBean().getThreadCount()` not the number of virtual threads in the program?
13. **JDK 21 vs 24:** A monitoring library compiled for JDK 24 uses `jdk.management.VirtualThreadSchedulerMXBean`. Why will it fail to compile/run on JDK 21?
14. **Incident:** Queued rises while p99 latency spikes; propose a diagnostic decision tree covering CPU, downstream, pinning, and backpressure before increasing parallelism.
15. **Safety:** If a metrics system has permission to call `setParallelism` over unauthenticated remote JMX, what is the risk and how should permissions be restricted?
16. **JDK Upgrade:** Name the JDK 24 features: the new MXBean and the two `jcmd` commands; why should metrics be re-verified when upgrading from JDK 24 to 27 instead of assuming internal counters remain unchanged?

**Completion criteria:** You can read the new MXBean on JDK 24+, understand **parallelism is a target**, **pool size is carriers**, **mounted/queued are estimates and may be `-1`**, combine `jcmd`/JFR when searching for root causes, and know that changing `setParallelism` affects the scheduler at the **JVM level**, not a single request.

## 17. Official References

1. Oracle, [JDK 24 Release Notes: New MXBean to Monitor and Manage Virtual Thread Scheduler (JDK-8338890)](https://www.oracle.com/java/technologies/javase/24all-relnotes.html) — confirms the new API in JDK 24 and the new `jcmd` commands.
2. Oracle, [`VirtualThreadSchedulerMXBean` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html) — all getters/setter, sentinels, ObjectName, how to obtain via `ManagementFactory`.
3. Oracle, [`VirtualThreadSchedulerMXBean` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html) — continued API support and official limits through JDK 27.
4. Oracle, [`jdk.management` package — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.management/jdk/management/package-summary.html) — location of JDK-specific APIs.
5. Oracle, [`ManagementFactory` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.management/java/lang/management/ManagementFactory.html) — `getPlatformMXBean`, `MBeanServerConnection`, and MXBean access.
6. Oracle, [`ThreadMXBean` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.management/java/lang/management/ThreadMXBean.html) — `getThreadCount` excludes virtual threads.
7. Oracle, [`Thread` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Thread.html) — scheduler system properties and virtual threads.
8. Oracle, [Virtual Threads — Java 24](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html) — scheduler/mounting, remaining pinning cases, JFR events, and thread dumps.
9. Oracle, [`jcmd` Command — Java 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html) — attach, PID, `Thread.vthread_scheduler`, and `Thread.vthread_pollers`.
10. Oracle, [`jcmd` Command — Java 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — both commands remain supported.
11. OpenJDK, [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — major change from JDK 24 when interpreting pinning.
12. Oracle, [Virtual Threads — Java 27](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) — scheduler/JFR knowledge still applicable on current JDKs.
13. Oracle, [Java Management Extensions (JMX) Technology](https://docs.oracle.com/en/java/javase/24/management/using-platform-mbean-server-and-platform-mxbeans.html) — using MBeanServer, MXBean proxies, and management deployment.
14. Oracle, [`ProcessHandle` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ProcessHandle.html) — obtaining PID and distinguishing JVM processes from platform/virtual threads.

> **Remember:** `jdk.management.VirtualThreadSchedulerMXBean` was added **in JDK 24** and remains available through **JDK 27**. Use `ManagementFactory.getPlatformMXBean` or JMX ObjectName `jdk.management:type=VirtualThreadScheduler` to inspect **target parallelism**, **carrier platform thread count**, **mounted**, and **queued virtual threads**. The mounted/queued counters are **estimates**, not the total count of virtual threads. During incidents, combine **`jcmd Thread.vthread_scheduler`, `Thread.vthread_pollers`, JFR, CPU, and latency metrics** before adjusting `setParallelism`.
