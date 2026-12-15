# Java Hands-On Practice: Observing Metrics with MXBeans and Analyzing Locks with ThreadMXBean

## 1. Problem Statement: From JVM Metrics to Lock Contention Root Causes

Suppose a Java service starts slowing down. Dashboards show thread count rising, heap usage creeping up, and request latencies stretching. Looking solely at "high thread count" is not enough to conclude CPU saturation or deadlock. We need to combine two observability layers:

1. **MXBeans** expose structured metrics and status of the JVM or application: heap, class loading, runtime uptime, garbage collection, platform thread counts, and business counters.
2. **`ThreadMXBean`** captures snapshots of **platform threads**, revealing which threads are `BLOCKED`, which object they are waiting on, who owns the monitor, what the owner thread is doing on its stack, and distinguishing **object monitors** from **ownable synchronizers** such as `ReentrantLock`.

The ultimate goal connects these questions:

~~~text
                     Service latency rising
                              |
         +--------------------+--------------------+
         |                                         |
     MXBean metrics                           ThreadMXBean
         |                                         |
    Heap / classes / threads                ThreadInfo snapshots
    GC / uptime / CPU support                      |
    Application counters                       State, stack
         |                                    owner / waiting lock
         |                                         |
         +--------------------+--------------------+
                              |
                  Evidence-backed hypotheses
                  - monitor contention
                  - ownable synchronizer
                  - lock owner blocked on I/O
                  - queue/backpressure/DB latency
                              |
                        Verify with
                metrics + JFR + application traces
~~~

This hands-on exercise includes **three complete programs**:

- **`JvmMxbeanMetricsDemo.java` (Java 17+):** reads platform MXBeans, reads attributes via JMX `MBeanServer`/`CompositeData`, and registers/observes a custom application MXBean.
- **`ThreadLockInspectionDemo.java` (Java 21+):** creates releasable lock contention, captures `ThreadInfo[]`, inspects `MonitorInfo`, `LockInfo`, monitor acquisition stack frames, and lock owners, then cleans up all threads.
- **`VirtualSchedulerMxbeanDemo.java` (Java 24+):** monitors the scheduler via current `VirtualThreadSchedulerMXBean`, while demonstrating that virtual threads sit outside `ThreadMXBean`'s scope.

All three were tested on **OpenJDK 24.0.2** targeting `javac --release 17`, `--release 21`, and `--release 24`. This lesson uses only APIs **still applicable in Java SE 25** and avoids removed JVM management mechanisms.

## 2. What Is an MXBean? Observation vs Control

**JMX (Java Management Extensions)** provides `MBeanServer`, `ObjectName`, management interfaces, and remote/local inspection. An **MXBean** is a management bean following **Open Types mapping rules** so a JMX client does not need server-side implementation classes on its classpath.

For instance, `MemoryMXBean.getHeapMemoryUsage()` returns a `MemoryUsage` object when called directly in Java; yet reading `HeapMemoryUsage` through `MBeanServer.getAttribute(...)` yields `CompositeData`. A client using a typed proxy can transparently convert it back via MXBean mapping.

### Distinguishing Roles

| Component | Role |
| --- | --- |
| `ManagementFactory` | Entry point to retrieve JVM platform MXBeans |
| `MemoryMXBean` | Heap/non-heap memory and GC notification support |
| `ThreadMXBean` | Metrics, snapshots, and deadlock diagnostics for **platform threads** |
| `ClassLoadingMXBean` | Loaded/unloaded class counts |
| `RuntimeMXBean` | JVM name/vendor/version, uptime, and start time |
| `OperatingSystemMXBean` | Available processors, OS name/load average where supported |
| `GarbageCollectorMXBean` | GC counts and times reported by provider |
| `MemoryPoolMXBean` | Usage and threshold support per memory pool |
| `MBeanServer` | Registry and attribute/operation access via `ObjectName` |
| `JMX.newMXBeanProxy` | Typed proxy accessing an MXBean over `MBeanServerConnection` |
| `ApplicationMetricsMXBean` | Custom interface for business counters in the demo |
| `VirtualThreadSchedulerMXBean` | JDK 24+ extension for the **virtual-thread scheduler**, not per-virtual-thread stacks |

**Do not mistake MXBeans for a complete monitoring system.** An MXBean exposes point-in-time metrics and optional management operations, yet does not record time series, store traces, or provide alerting/SLOs. Continuous observability requires exporters/collectors, bounded polling intervals, storage, and business context.

### Modules

- `java.lang.management.*` lives in module `java.management`;
- `javax.management.*` also lives in module `java.management`;
- `jdk.management.VirtualThreadSchedulerMXBean` is an extension in module `jdk.management`, **available since Java 24**;
- `java.util.concurrent.locks.ReentrantLock` and `Thread` belong to `java.base`.

All examples run on a standard JDK classpath with zero external dependencies. When packaging a custom runtime via `jlink`, ensure required modules are included. Never assume every JVM vendor supports all optional capabilities.

## 3. Platform MXBeans to Measure and What Each Value Means

### 3.1. Heap Memory

~~~java
MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
MemoryUsage heap = memory.getHeapMemoryUsage();
long used = heap.getUsed();
long committed = heap.getCommitted();
long max = heap.getMax();
~~~

This is an **in-method snippet** requiring imports `MemoryMXBean`, `MemoryUsage`, and `ManagementFactory`.

- `used`: currently used memory as a point-in-time snapshot; high usage does not automatically imply a memory leak.
- `committed`: memory guaranteed available to the JVM by the OS; typically ≥ `used`.
- `max`: maximum limit if defined; **can be -1** if undefined.
- `getNonHeapMemoryUsage()`: JVM-provider non-heap regions; does not replace OS RSS or container memory limits.

Never compute `used/max` when `max==-1`, and never treat a single high `used` sample as a bug. Normal GC activity creates sawtooth usage patterns. Diagnosing leaks requires post-GC trends, allocation rates, heap dumps/JFR, and container limits.

### 3.2. Runtime and Class Loading

~~~java
RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();
ClassLoadingMXBean classes = ManagementFactory.getClassLoadingMXBean();
long uptimeMillis = runtime.getUptime();
int loaded = classes.getLoadedClassCount();
~~~

In-method snippet requiring imports. `RuntimeMXBean.getUptime` measures how long the JVM has been running, not user request latency; `getLoadedClassCount` counts currently loaded classes, not requests or class-load callbacks.

### 3.3. Garbage Collection

~~~java
for (GarbageCollectorMXBean gc :
        ManagementFactory.getGarbageCollectorMXBeans()) {
    long collections = gc.getCollectionCount();
    long totalMillis = gc.getCollectionTime();
    // -1 means the VM does not define this metric.
}
~~~

In-method snippet importing `GarbageCollectorMXBean`. Collector lists, names, and counters **depend on runtime and GC configuration**. `getCollectionCount`/`getCollectionTime` may return -1 if unavailable; never hardcode a specific collector name.

### 3.4. `ThreadMXBean`: Thread Counts and CPU Time

~~~java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
int platformCount = bean.getThreadCount();
int peakPlatformCount = bean.getPeakThreadCount();
boolean supportsCpu = bean.isCurrentThreadCpuTimeSupported();
if (supportsCpu && bean.isThreadCpuTimeEnabled()) {
    long currentCpuNanos = bean.getCurrentThreadCpuTime();
}
~~~

In-method snippet. **Per the Java SE 25 contract, `ThreadMXBean` tracks platform threads only.** Platform thread counts do not reflect total live virtual threads. CPU time has **nanosecond precision without nanosecond accuracy guarantees**; providers may not support it or may disable it by default. Unsupported or invalid queries can return **-1**; always check capability and enabled flags first.

`ThreadMXBean` also supports contention monitoring, yet **never toggle it on in production solely for a chart**, as it adds overhead and alters JVM-wide state.

### 3.5. `OperatingSystemMXBean` and Provider Extensions

`java.lang.management.OperatingSystemMXBean.getAvailableProcessors()` is the standard portable API. Deeper CPU/memory metrics reside in JDK-specific `com.sun.management.OperatingSystemMXBean` and vary by VM/provider. Never cast blindly assuming portable standard Java APIs, and avoid deprecated provider-specific methods in new code.

## 4. Reading MXBeans via `MBeanServer` and Open Types

Three common access paths:

1. **Direct**: `ManagementFactory.getMemoryMXBean()`.
2. **JMX attribute**: `MBeanServerConnection.getAttribute(ObjectName,attribute)`.
3. **Typed proxy**: `JMX.newMXBeanProxy(...)`, or `ManagementFactory.newPlatformMXBeanProxy(...)` for platform beans.

Memory attribute example:

~~~java
MBeanServer server = ManagementFactory.getPlatformMBeanServer();
ObjectName memoryName =
        new ObjectName(ManagementFactory.MEMORY_MXBEAN_NAME);
CompositeData cd = (CompositeData)
        server.getAttribute(memoryName, "HeapMemoryUsage");
long used = (Long) cd.get("used");
~~~

In-method snippet importing `MBeanServer`, `ObjectName`, and `CompositeData`. `ManagementFactory.MEMORY_MXBEAN_NAME` corresponds to `java.lang:type=Memory`. Open Type fields `used`, `committed`, `init`, and `max` map to `MemoryUsage` getters.

**Never expose full JMX data over unauthenticated endpoints.** `MBeanServer` exposes rich JVM internals, and several beans offer state-mutating operations. This lesson uses `MBeanServer` **strictly inside the same JVM** without opening any remote JMX port.

## 5. Creating Custom Business MXBeans Alongside JVM Metrics

Production services often track metrics such as:
- Jobs **accepted**;
- Jobs **rejected** due to overload;
- Jobs **processed**;
- Configured queue capacity.

Define a public management interface ending in `MXBean` (or annotated with `@MXBean`). `MBeanServer` exposes its getters as JMX attributes. Implementations can use `AtomicLong` for thread-safe counter updates and reads.

**Note:** `Accepted` and `Processed` carry distinct semantics. Accepted tracks queue admission; Processed should reflect final application-defined completion. Incrementing an in-memory counter does not replace transactional acknowledgment.

Example 1 below registers a custom MXBean on the platform `MBeanServer`, reads it via both **typed proxy** and **attribute lookup**, and **unregisters in `finally`** to leave no stray management beans behind.

## 6. Program 1 (Java 17+): JVM Metrics + Custom MXBean

**File `JvmMxbeanMetricsDemo.java` — complete source code:**

~~~java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;
import java.lang.management.OperatingSystemMXBean;
import java.lang.management.RuntimeMXBean;
import java.lang.management.ThreadMXBean;
import java.util.concurrent.atomic.AtomicLong;
import javax.management.JMX;
import javax.management.MBeanServer;
import javax.management.ObjectName;
import javax.management.openmbean.CompositeData;

public final class JvmMxbeanMetricsDemo {
    public interface ApplicationMetricsMXBean {
        int getQueueCapacity();
        long getAccepted();
        long getRejected();
        long getProcessed();
    }

    public static final class ApplicationMetrics implements ApplicationMetricsMXBean {
        private final int capacity;
        private final AtomicLong accepted = new AtomicLong();
        private final AtomicLong rejected = new AtomicLong();
        private final AtomicLong processed = new AtomicLong();

        public ApplicationMetrics(int capacity) {
            this.capacity = capacity;
        }

        @Override public int getQueueCapacity() { return capacity; }
        @Override public long getAccepted() { return accepted.get(); }
        @Override public long getRejected() { return rejected.get(); }
        @Override public long getProcessed() { return processed.get(); }

        public void accepted() { accepted.incrementAndGet(); }
        public void rejected() { rejected.incrementAndGet(); }
        public void processed() { processed.incrementAndGet(); }
    }

    public static void main(String[] args) throws Exception {
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        ThreadMXBean threads = ManagementFactory.getThreadMXBean();
        ClassLoadingMXBean classes = ManagementFactory.getClassLoadingMXBean();
        RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();
        OperatingSystemMXBean os = ManagementFactory.getOperatingSystemMXBean();

        MemoryUsage heap = memory.getHeapMemoryUsage();
        System.out.println("heap usage available: "
                + (heap != null && heap.getUsed() >= 0));
        System.out.println("committed heap >= used: "
                + (heap != null && heap.getCommitted() >= heap.getUsed()));
        System.out.println("runtime uptime nonnegative: " + (runtime.getUptime() >= 0));
        System.out.println("loaded class count positive: "
                + (classes.getLoadedClassCount() > 0));
        System.out.println("platform thread count positive: "
                + (threads.getThreadCount() > 0));
        System.out.println("processors positive: "
                + (os.getAvailableProcessors() > 0));

        boolean cpuCapable = threads.isCurrentThreadCpuTimeSupported();
        boolean cpuEnabled = cpuCapable && threads.isThreadCpuTimeEnabled();
        long cpuNs = cpuEnabled ? threads.getCurrentThreadCpuTime() : -1;
        System.out.println("CPU feature gated before read: "
                + (!cpuEnabled || cpuNs >= 0));
        System.out.println("GC bean list available: "
                + (ManagementFactory.getGarbageCollectorMXBeans() != null));

        MBeanServer server = ManagementFactory.getPlatformMBeanServer();
        ObjectName memoryName = new ObjectName(ManagementFactory.MEMORY_MXBEAN_NAME);
        System.out.println("platform memory MXBean registered: "
                + server.isRegistered(memoryName));
        CompositeData heapOpenData =
                (CompositeData) server.getAttribute(memoryName, "HeapMemoryUsage");
        System.out.println("JMX heap CompositeData used numeric: "
                + (heapOpenData.get("used") instanceof Long));

        ObjectName appName =
                new ObjectName("example.observability:type=ApplicationMetrics");
        ApplicationMetrics app = new ApplicationMetrics(2);
        server.registerMBean(app, appName);
        try {
            app.accepted();
            app.accepted();
            app.rejected();
            app.processed();
            app.processed();
            ApplicationMetricsMXBean proxy =
                    JMX.newMXBeanProxy(server, appName, ApplicationMetricsMXBean.class);
            System.out.println("application MXBean recognized: "
                    + JMX.isMXBeanInterface(ApplicationMetricsMXBean.class));
            System.out.println("application MXBean registered: "
                    + server.isRegistered(appName));
            System.out.println("proxy sees accepted=2: " + (proxy.getAccepted() == 2));
            System.out.println("proxy sees rejected=1: " + (proxy.getRejected() == 1));
            System.out.println("proxy sees processed=2: " + (proxy.getProcessed() == 2));
            System.out.println("JMX attribute capacity=2: "
                    + ((Integer) server.getAttribute(appName, "QueueCapacity") == 2));
        } finally {
            server.unregisterMBean(appName);
        }
        System.out.println("application MXBean unregistered: "
                + !server.isRegistered(appName));
    }
}
~~~

Compile and run from the directory containing the file:

~~~bash
javac --release 17 JvmMxbeanMetricsDemo.java
java JvmMxbeanMetricsDemo
~~~

**Exact stdout** verified on **OpenJDK 24.0.2** (compiled `--release 17`):

~~~text
heap usage available: true
committed heap >= used: true
runtime uptime nonnegative: true
loaded class count positive: true
platform thread count positive: true
processors positive: true
CPU feature gated before read: true
GC bean list available: true
platform memory MXBean registered: true
JMX heap CompositeData used numeric: true
application MXBean recognized: true
application MXBean registered: true
proxy sees accepted=2: true
proxy sees rejected=1: true
proxy sees processed=2: true
JMX attribute capacity=2: true
application MXBean unregistered: true
~~~

### Interpreting Results Without Hardcoding VM Metrics

- `heap usage available` and `committed heap >= used` verify valid snapshot ranges without **hardcoding** heap sizes, which differ across machines and JDKs.
- `runtime uptime nonnegative`: JVM uptime is non-negative, which says nothing on its own about service health.
- `loaded class count positive`: JVM loaded classes; does not indicate whether classloader leaks exist.
- `platform thread count positive`: JVM has platform threads; **excludes virtual thread totals**.
- `processors positive`: available CPUs > 0; says nothing about CPU utilization or throughput.
- `CPU feature gated before read`: reads CPU time only if supported **and** enabled, without mutating JVM-wide policies.
- `GC bean list available`: verifies the list is returned without assuming a specific collector name.
- `platform memory MXBean registered` and `JMX heap CompositeData used numeric` prove JMX attribute access yields Open Types matching MXBean mapping rules.
- `application MXBean recognized`: public nested interface ending in `MXBean` satisfies convention.
- `proxy sees...` confirms a typed JMX proxy reads counters updated via `AtomicLong`.
- `JMX attribute capacity=2` confirms `getQueueCapacity()` maps to JMX attribute `QueueCapacity`.
- `unregistered` confirms clean lifecycle teardown leaving no leftover demo bean in the platform registry.

**Limitations:** this is a synchronous console demo with no remote JMX and no monitoring backend. In production, do not register/unregister MXBeans per request; register once at startup and unregister on shutdown with managed exporters.

## 7. `ThreadMXBean`: From Thread Counts to Lock-Bearing Snapshots

Reading platform thread counts:

~~~java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
int count = bean.getThreadCount();
int peak = bean.getPeakThreadCount();
long[] ids = bean.getAllThreadIds();
~~~

In-method snippet with proper imports. `getPeakThreadCount` can be reset by management operations; never treat it as an immutable lifetime record across restarts. `getAllThreadIds` returns a snapshot of platform thread IDs, excluding virtual threads.

### Check Capabilities Before Requesting Lock Ownership

~~~java
boolean monitors = bean.isObjectMonitorUsageSupported();
boolean ownables = bean.isSynchronizerUsageSupported();
if (monitors && ownables) {
    ThreadInfo[] sample = bean.getThreadInfo(
            new long[]{firstThreadId, secondThreadId}, true, true);
}
~~~

In-method snippet with two IDs. The two booleans in `getThreadInfo(ids,true,true)` request **locked monitors** and **locked ownable synchronizers**, **not** "enable tracing and count threads." Passing `true` when the VM lacks support throws `UnsupportedOperationException`; pass `false` for unsupported flags if you still want partial snapshots.

**Never call `getThreadInfo(threadId)` and conclude a thread holds no locks** just because `getLockedMonitors()`/`getLockedSynchronizers()` are empty; the basic overload does not request lock ownership arrays.

## 8. Reading `ThreadInfo`: State, Blocked Lock, and Owner

`ThreadInfo` is an **observational snapshot**, not a lock controller. Key fields:

| API | Meaning |
| --- | --- |
| `getThreadId()/getThreadName()` | Platform thread ID/name in the snapshot |
| `getThreadState()` | `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING`, etc. |
| `getStackTrace()` | Current call stack at snapshot time |
| `getLockInfo()` | Lock object the thread is **waiting to acquire**, if any |
| `getLockOwnerId()/getLockOwnerName()` | Current owner of the awaited lock, if known; ID can be `-1` |
| `getLockedMonitors()` | Object monitors the thread **currently holds** |
| `getLockedSynchronizers()` | Ownable synchronizers the thread **currently holds** |
| `getBlockedCount()/getWaitedCount()` | Count of blocked/waiting events per management metrics |
| `getBlockedTime()/getWaitedTime()` | Accumulated elapsed time when contention monitoring is enabled; can be `-1` |
| `isInNative()/isDaemon()` | Additional diagnostic metadata |

**Crucial distinction:** the lock a thread is *waiting on* and the locks it *holds* are two separate sets. A thread can hold monitor A and `ReentrantLock` B while waiting on latch C.

### `RUNNABLE`, `BLOCKED`, and `WAITING` Do Not Equate to CPU Usage

- `BLOCKED`: typically waiting to enter a `synchronized` monitor.
- `WAITING`: may be waiting in `Object.wait`, `LockSupport.park`, `CountDownLatch.await`, or `Condition.await`.
- `TIMED_WAITING`: waiting with a timeout, such as timed wait/sleep/park.
- `RUNNABLE`: executing Java or blocked inside native code/I/O per provider; **does not prove 100% CPU usage**.

`ReentrantLock` parks contenders, so they normally appear as `WAITING`/`TIMED_WAITING` rather than `BLOCKED`. Filtering only on `Thread.State.BLOCKED` misses many lock contention bottlenecks.

## 9. `MonitorInfo`: Held Object Monitors and Stack Acquisition Sites

When a platform thread enters `synchronized(lock)`, it owns that object monitor until leaving the block/method (unless calling `Object.wait` **on that same monitor** per contract).

`ThreadInfo.getLockedMonitors()` returns `MonitorInfo[]`. `MonitorInfo extends LockInfo` and adds:

- `getLockedStackDepth()`: **index into `ThreadInfo.getStackTrace()`** where the monitor was acquired; not the count of held monitors.
- `getLockedStackFrame()`: corresponding `StackTraceElement`; may be `null` if unavailable.
- `getClassName()` and `getIdentityHashCode()` inherited from `LockInfo`.

~~~java
for (MonitorInfo monitor : ownerInfo.getLockedMonitors()) {
    int depth = monitor.getLockedStackDepth();
    StackTraceElement[] stack = ownerInfo.getStackTrace();
    if (depth >= 0 && depth < stack.length) {
        StackTraceElement acquisition = monitor.getLockedStackFrame();
        if (acquisition != null && acquisition.equals(stack[depth])) {
            System.out.println("Acquired monitor at " + acquisition);
        }
    }
}
~~~

In-method snippet with `ThreadInfo ownerInfo`. If depth is negative or frame is `null`, **do not** index the array. Stack depth limits, providers, and snapshot timing can affect availability.

### Identity Hash Is Not an Absolute Unique ID

`LockInfo.getIdentityHashCode()` relates to `System.identityHashCode(object)`. It helps correlate objects **within the same JVM and snapshot**, yet hashes can collide across objects and do not persist across restarts. Never use it as a business key, cryptographic token, or cross-system unique ID.

## 10. `LockInfo` and `ReentrantLock`: No Acquisition Stack Frame

`ThreadInfo.getLockedSynchronizers()` returns `LockInfo[]` for held **ownable synchronizers**, such as the internal AQS synchronizer of `ReentrantLock` or `ReentrantReadWriteLock.WriteLock`.

- `LockInfo` exposes **`className`** and **`identityHashCode`**.
- It does **not** have `getLockedStackDepth()` or `getLockedStackFrame()` like `MonitorInfo`.
- The class name can be an implementation-internal type; never hardcode `ReentrantLock$NonfairSync`.
- `ReentrantReadWriteLock.ReadLock` is shared, so it is not included as an exclusive ownable synchronizer under this contract.
- `Semaphore` permits, latches, `StampedLock`, and custom synchronizers are not fully represented in `getLockedSynchronizers()`.

~~~java
for (LockInfo lock : ownerInfo.getLockedSynchronizers()) {
    System.out.println(lock.getClassName()
            + "@" + Integer.toHexString(lock.getIdentityHashCode()));
}
~~~

In-method snippet with `ThreadInfo ownerInfo`. **Never cast a `ReentrantLock`'s `LockInfo` to `MonitorInfo`** expecting stack frames. To know where `ReentrantLock.lock()` was called earlier, use instrumentation, tracing, or JFR with application context, because the thread's current stack may have moved far elsewhere.

## 11. Exercise 2: Diagnosing Monitors and Ownable Synchronizers

Two platform threads are explicitly coordinated:

~~~text
"diagnostic-owner"
  acquires ReentrantLock DATABASE_LOCK
  enters synchronized(GATE)
  calls CountDownLatch.await()           <-- WAITING yet STILL HOLDS both locks
       |
       +--> ThreadMXBean snapshot
               lockedMonitors(): GATE
               lockedSynchronizers(): ReentrantLock sync
               MonitorInfo.lockedStackFrame(): holdBoth(...)

"diagnostic-contender"
  tries synchronized(GATE)
       |
       +--> BLOCKED
            getLockInfo(): GATE
            getLockOwnerId(): diagnostic-owner threadId
            getLockedMonitors(): does NOT contain GATE (not acquired yet)
~~~

The code uses `Thread.ofPlatform()` and `Thread.threadId()`, requiring **Java 21+** — the modern way to create and identify platform threads. Avoid deprecated `Thread.getId()` in new code.

**Never create a permanent deadlock.** The owner waits on a latch inside `synchronized`; `main` always calls `release.countDown()` in `finally` and joins both threads, ensuring reliable cleanup.

### File `ThreadLockInspectionDemo.java` — Complete Code

~~~java
import java.lang.management.LockInfo;
import java.lang.management.ManagementFactory;
import java.lang.management.MonitorInfo;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.Arrays;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

public final class ThreadLockInspectionDemo {
    private static final Object GATE = new Object();
    private static final ReentrantLock DATABASE_LOCK = new ReentrantLock();

    private static void holdBoth(CountDownLatch holding,
            CountDownLatch release) {
        DATABASE_LOCK.lock();
        try {
            synchronized (GATE) {
                holding.countDown();
                release.await();
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } finally {
            DATABASE_LOCK.unlock();
        }
    }

    private static boolean awaitBlocked(Thread thread)
            throws InterruptedException {
        for (int attempt = 0; attempt < 300; attempt++) {
            if (thread.getState() == Thread.State.BLOCKED) {
                return true;
            }
            Thread.sleep(10);
        }
        return false;
    }

    public static void main(String[] args) throws Exception {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        boolean monitorCapability = bean.isObjectMonitorUsageSupported();
        boolean syncCapability = bean.isSynchronizerUsageSupported();
        System.out.println("monitor ownership supported: " + monitorCapability);
        System.out.println("ownable synchronizer supported: " + syncCapability);
        if (!monitorCapability || !syncCapability) {
            System.out.println("lock detail unavailable; skipped: true");
            return;
        }

        CountDownLatch holding = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        CountDownLatch contenderReady = new CountDownLatch(1);
        Thread owner = Thread.ofPlatform().name("diagnostic-owner")
                .unstarted(() -> holdBoth(holding, release));
        Thread contender = Thread.ofPlatform().name("diagnostic-contender")
                .unstarted(() -> {
                    contenderReady.countDown();
                    synchronized (GATE) {
                        // Enter only after owner releases the monitor.
                    }
                });
        try {
            owner.start();
            if (!holding.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Owner has not acquired locks");
            }
            contender.start();
            if (!contenderReady.await(5, TimeUnit.SECONDS)
                    || !awaitBlocked(contender)) {
                throw new IllegalStateException("Contender did not block");
            }
            long ownerId = owner.threadId();
            long contenderId = contender.threadId();
            ThreadInfo[] details = bean.getThreadInfo(
                    new long[]{ownerId, contenderId}, true, true);
            ThreadInfo holdingInfo = details[0];
            ThreadInfo blockedInfo = details[1];
            if (holdingInfo == null || blockedInfo == null) {
                throw new IllegalStateException("Thread terminated before snapshot");
            }

            MonitorInfo monitor = Arrays.stream(holdingInfo.getLockedMonitors())
                    .filter(m -> m.getClassName().equals(GATE.getClass().getName())
                            && m.getIdentityHashCode()
                            == System.identityHashCode(GATE))
                    .findFirst().orElseThrow();
            int depth = monitor.getLockedStackDepth();
            StackTraceElement[] stack = holdingInfo.getStackTrace();
            boolean frameMatch = depth >= 0 && depth < stack.length
                    && monitor.getLockedStackFrame().equals(stack[depth]);
            boolean hasOwnableLock = Arrays.stream(
                    holdingInfo.getLockedSynchronizers())
                    .map(LockInfo::getClassName)
                    .anyMatch(name -> name.contains("ReentrantLock"));

            System.out.println("platform workers visible: "
                    + (Arrays.stream(bean.getAllThreadIds()).anyMatch(id -> id == ownerId)
                    && Arrays.stream(bean.getAllThreadIds()).anyMatch(id -> id == contenderId)));
            System.out.println("lock owner is WAITING yet holds monitor: "
                    + (holdingInfo.getThreadState() == Thread.State.WAITING));
            System.out.println("target monitor found: " + (monitor != null));
            System.out.println("monitor acquisition frame matches stack: " + frameMatch);
            System.out.println("monitor acquired inside holdBoth: "
                    + "holdBoth".equals(monitor.getLockedStackFrame().getMethodName()));
            System.out.println("owner holds ReentrantLock synchronizer: " + hasOwnableLock);
            System.out.println("contender is BLOCKED on monitor: "
                    + (blockedInfo.getThreadState() == Thread.State.BLOCKED));
            System.out.println("contender owner id matches: "
                    + (blockedInfo.getLockOwnerId() == ownerId));
            System.out.println("contender lock identity matches monitor: "
                    + (blockedInfo.getLockInfo() != null
                    && blockedInfo.getLockInfo().getIdentityHashCode()
                            == System.identityHashCode(GATE)));
            System.out.println("contender has not acquired monitor: "
                    + Arrays.stream(blockedInfo.getLockedMonitors())
                    .noneMatch(m -> m.getIdentityHashCode()
                            == System.identityHashCode(GATE)));

            ThreadInfo shallow = bean.getThreadInfo(ownerId);
            System.out.println("basic snapshot omits lock ownership arrays: "
                    + (shallow != null
                    && shallow.getLockedMonitors().length == 0
                    && shallow.getLockedSynchronizers().length == 0));
            long[] deadlocked = bean.findDeadlockedThreads();
            System.out.println("our two threads not deadlocked: "
                    + (deadlocked == null
                    || (Arrays.stream(deadlocked).noneMatch(id -> id == ownerId)
                    && Arrays.stream(deadlocked).noneMatch(id -> id == contenderId))));
        } finally {
            release.countDown();
            owner.join(5000);
            contender.join(5000);
            if (owner.isAlive() || contender.isAlive()) {
                owner.interrupt();
                contender.interrupt();
                throw new IllegalStateException("Lock workers did not terminate");
            }
        }
        System.out.println("both workers terminated: true");
    }
}
~~~

Commands:

~~~bash
javac --release 21 ThreadLockInspectionDemo.java
java ThreadLockInspectionDemo
~~~

**Exact stdout** on **OpenJDK 24.0.2**:

~~~text
monitor ownership supported: true
ownable synchronizer supported: true
platform workers visible: true
lock owner is WAITING yet holds monitor: true
target monitor found: true
monitor acquisition frame matches stack: true
monitor acquired inside holdBoth: true
owner holds ReentrantLock synchronizer: true
contender is BLOCKED on monitor: true
contender owner id matches: true
contender lock identity matches monitor: true
contender has not acquired monitor: true
basic snapshot omits lock ownership arrays: true
our two threads not deadlocked: true
both workers terminated: true
~~~

### Interpreting the Output

**`monitor ownership supported` / `ownable synchronizer supported`:** the tested runtime supports both features. On another VM returning `false`, the demo reports skipped without starting workers; production tools can request partial snapshots via flags.

**`platform workers visible`:** `getAllThreadIds()` shows both live threads because both were created via `Thread.ofPlatform`. This API does not enumerate virtual threads.

**`owner is WAITING yet holds monitor`:** the owner is waiting on `CountDownLatch.await()` without **exiting the `synchronized` block**, so it retains the monitor. Contrast this with `Object.wait()` **called on that monitor**, which releases that monitor while waiting.

**`target monitor found` / `monitor acquisition frame matches stack`:** `MonitorInfo` carries `GATE`'s identity and the frame inside `holdBoth`. `getLockedStackDepth()` is an index into `holdingInfo.getStackTrace()`, **not** nested locking depth.

**`owner holds ReentrantLock synchronizer`:** the ownable synchronizer of `ReentrantLock` appears in `LockInfo[]`. The code checks only that the class name contains `ReentrantLock` since internal implementation names vary by runtime. **`LockInfo` has no acquisition frame**; never confuse it with `MonitorInfo` stack frames to guess where `ReentrantLock.lock()` ran.

**`contender is BLOCKED` / `owner id matches`:** the contender cannot enter `synchronized` because `GATE` is owned. `getLockInfo()` reports the lock **it awaits**, while `getLockedMonitors()` excludes `GATE` because the contender **does not own it yet**.

**`basic snapshot omits lock ownership arrays`:** `getThreadInfo(ownerId)` omits ownership arrays. Never declare a thread "holds no locks" without requesting lock info.

**`our two threads not deadlocked`:** the program creates releasable contention with **no A→B→A wait cycle**. Even if `findDeadlockedThreads` detects unrelated deadlocks elsewhere in the JVM, the test verifies only the two thread IDs it created.

**`both workers terminated`:** `finally` releases the latch and joins both threads, leaving no hanging threads or permanent deadlocks.

## 12. Contention Monitoring and CPU Time: Optional Features with Overhead

Beyond state and stack, `ThreadMXBean` provides:
- `getBlockedCount()` and `getWaitedCount()`;
- `getBlockedTime()` and `getWaitedTime()`;
- Per-platform-thread CPU time when supported.

**Distinguish count vs time:** blocked count counts how many times a thread blocked entering a monitor; blocked time is the **accumulated approximate elapsed time** only when thread contention monitoring is enabled. When disabled, `getBlockedTime()` returns **-1**. Never plot -1 on a chart as "negative 1 ms"; it is the unavailable sentinel. `getWaitedTime()` follows the same convention.

Check capability before reading:

~~~java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
if (bean.isThreadContentionMonitoringSupported()) {
    boolean alreadyEnabled = bean.isThreadContentionMonitoringEnabled();
    // Only toggle state if JVM monitoring policy permits.
    // In production tools, avoid toggling on/off over another owner.
}
if (bean.isThreadCpuTimeSupported()
        && bean.isThreadCpuTimeEnabled()) {
    long cpuNanos = bean.getThreadCpuTime(targetPlatformThreadId);
    if (cpuNanos >= 0) {
        // Metric is CPU time, not wall-clock duration.
    }
}
~~~

In-method snippet assuming `targetPlatformThreadId`. `setThreadContentionMonitoringEnabled(true)` affects the **entire JVM**, adds overhead, and resets counters when re-enabled; enable only inside controlled diagnostic windows if you own the state and restore it cleanly. Never let a monitoring library silently flip settings owned by another agent.

**CPU ≠ blocked duration:** a thread waiting on a monitor consumes negligible CPU while wall-clock latency spikes; inspect `ThreadInfo` and blocked time rather than CPU counters alone.

## 13. Deadlock Analysis Within API Boundaries

`ThreadMXBean.findMonitorDeadlockedThreads()` finds deadlock cycles involving **object monitors**. `findDeadlockedThreads()` extends detection to **both object monitors and ownable synchronizers** when supported. Both apply strictly to **platform threads** tracked by `ThreadMXBean`, and do not detect deadlocks across databases, I/O, distributed locks, semaphore permits, or virtual threads.

~~~java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
if (bean.isSynchronizerUsageSupported()) {
    long[] deadlocked = bean.findDeadlockedThreads();
    if (deadlocked != null && deadlocked.length > 0) {
        boolean monitors = bean.isObjectMonitorUsageSupported();
        boolean synchronizers = bean.isSynchronizerUsageSupported();
        ThreadInfo[] details = bean.getThreadInfo(
                deadlocked, monitors, synchronizers);
        // Log/display owner, waiting lock, and bounded stack info.
    }
}
~~~

In-method snippet with imports. `null` can mean **no deadlock detected**; another JVM lacking support may behave differently, so check API docs/provider. Never equate `findDeadlockedThreads()==null` with "zero liveness issues anywhere in the system."

**Never create unrecoverable deadlocks** just to demonstrate. Demo 2 uses a latch with `finally` to shut down cleanly. If you ever need to test `findDeadlockedThreads` with a genuine cycle, run it **inside an isolated child process with a timeout/kill and log capture**, never leaving permanently wedged threads inside a live traffic-serving app.

### Viewing Owner and Contention as One Chain

~~~text
Contender BLOCKED on monitor M
  -> ThreadInfo.getLockInfo() identifies M
  -> ThreadInfo.getLockOwnerId() identifies owner P
  -> ThreadInfo of P:
       getLockedMonitors() includes M
       MonitorInfo.getLockedStackFrame() shows acquisition site
       getStackTrace() shows what P is currently doing
       getLockedSynchronizers() shows P's exclusive AQS locks
  -> Observe P's CPU/blocked time/JFR traces, not just one snapshot
~~~

For `ReentrantLock`, contenders are typically `WAITING` due to parking; the owner can often be inferred via AQS/JMX if supported by the runtime, yet **never** expect an owned `LockInfo` to carry an acquisition stack frame. Pair with logging, tracing, or instrumentation when you need to know who locked it and at which line.

## 14. Important Java 21+ Fact: `ThreadMXBean` Does Not Measure Virtual Threads

Per the Java SE 25 Javadoc, **`java.lang.management.ThreadMXBean` tracks platform threads only**. Specifically:
- `getThreadCount()/getPeakThreadCount()/getAllThreadIds()` cover platform threads only.
- `getThreadInfo(new long[]{virtualThreadId},...)` returns **`null`** for a virtual thread ID.
- `dumpAllThreads(...)` omits virtual threads.
- A `null` element in `getThreadInfo` can also mean the thread finished or never existed, so know the thread kind and lifecycle before drawing conclusions.
- Never conclude a service has few concurrent tasks from a low `ThreadMXBean` thread count when virtual threads are in use.

**Current alternative API:** starting in **JDK 24**, `jdk.management.VirtualThreadSchedulerMXBean` reports the **scheduler's target parallelism**, platform-thread pool size, and estimates of mounted and queued virtual threads. These are **scheduler aggregates**, **not** per-virtual-thread stacks or locked monitors through `ThreadMXBean`.

### Support Conditions and Sentinels

| JDK 24+ API | Meaning |
| --- | --- |
| `getParallelism()` | Scheduler target parallelism, not total live virtual threads |
| `getPoolSize()` | Live platform threads created by scheduler; may be `-1` if unknown |
| `getMountedVirtualThreadCount()` | Estimated mounted virtual threads; may be `-1` if unknown |
| `getQueuedVirtualThreadCount()` | Estimated queued virtual threads; may be `-1` if unknown |
| `setParallelism(int)` | **Mutates scheduler configuration**; never invoke during read-only monitoring |

These metrics are **estimates** and may overestimate; they are not transactionally consistent snapshots. Read them as timestamped gauges, never as synchronization or access-control inputs.

## 15. Exercise 3: `VirtualThreadSchedulerMXBean` in JDK 24+

**File `VirtualSchedulerMxbeanDemo.java`**, requires JDK 24+ because it imports `jdk.management.VirtualThreadSchedulerMXBean`. This is a current JDK API, **not available on Java 17/21**.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.Arrays;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import javax.management.MBeanServer;
import javax.management.ObjectName;
import jdk.management.VirtualThreadSchedulerMXBean;

public final class VirtualSchedulerMxbeanDemo {
    public static void main(String[] args) throws Exception {
        ThreadMXBean threads = ManagementFactory.getThreadMXBean();
        VirtualThreadSchedulerMXBean scheduler =
                ManagementFactory.getPlatformMXBean(
                        VirtualThreadSchedulerMXBean.class);
        MBeanServer server = ManagementFactory.getPlatformMBeanServer();
        ObjectName schedulerName =
                new ObjectName("jdk.management:type=VirtualThreadScheduler");
        System.out.println("virtual scheduler MXBean available: "
                + (scheduler != null));
        System.out.println("virtual scheduler JMX name registered: "
                + server.isRegistered(schedulerName));
        System.out.println("target parallelism positive: "
                + (scheduler != null && scheduler.getParallelism() > 0));
        System.out.println("pool size estimate valid: "
                + (scheduler != null && scheduler.getPoolSize() >= -1));
        System.out.println("mounted count estimate valid: "
                + (scheduler != null
                && scheduler.getMountedVirtualThreadCount() >= -1));
        System.out.println("queued count estimate valid: "
                + (scheduler != null
                && scheduler.getQueuedVirtualThreadCount() >= -1));

        CountDownLatch running = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        Thread virtual = Thread.ofVirtual().name("mxbean-virtual-sample")
                .unstarted(() -> {
                    running.countDown();
                    try {
                        release.await();
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                    }
                });
        try {
            virtual.start();
            if (!running.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Virtual thread did not start");
            }
            long virtualId = virtual.threadId();
            ThreadInfo[] selected =
                    threads.getThreadInfo(new long[]{virtualId}, false, false);
            boolean inPlatformDump = Arrays.stream(
                    threads.dumpAllThreads(false, false, 8))
                    .anyMatch(t -> t.getThreadId() == virtualId);
            System.out.println("virtual thread running: " + virtual.isAlive());
            System.out.println("ThreadMXBean excludes virtual ID: "
                    + (selected.length == 1 && selected[0] == null));
            System.out.println("platform dump excludes virtual ID: "
                    + !inPlatformDump);
        } finally {
            release.countDown();
            virtual.join(5000);
            if (virtual.isAlive()) {
                virtual.interrupt();
                throw new IllegalStateException("Virtual thread stuck");
            }
        }
        System.out.println("virtual worker terminated: true");
    }
}
~~~

Commands:

~~~bash
javac --release 24 VirtualSchedulerMxbeanDemo.java
java VirtualSchedulerMxbeanDemo
~~~

**Exact stdout** verified on OpenJDK 24.0.2:

~~~text
virtual scheduler MXBean available: true
virtual scheduler JMX name registered: true
target parallelism positive: true
pool size estimate valid: true
mounted count estimate valid: true
queued count estimate valid: true
virtual thread running: true
ThreadMXBean excludes virtual ID: true
platform dump excludes virtual ID: true
virtual worker terminated: true
~~~

**Interpreting the output:** the scheduler MXBean is registered under `jdk.management:type=VirtualThreadScheduler` with valid gauge values. The program **never** alters `setParallelism` or JVM settings. A virtual thread is kept alive via a latch, yet `ThreadMXBean.getThreadInfo` returns `null` and `dumpAllThreads` omits it — **strictly matching the API scope**, not missing permissions or a dead thread.

`getPoolSize()`, `getMountedVirtualThreadCount()`, and `getQueuedVirtualThreadCount()` vary with workload, so the demo verifies only `>= -1` without **hardcoding** thread numbers. Implementations may return `-1` for unknown; dashboards must never chart `-1` as a real negative thread count.

**Never use this JDK 24 extension to infer which `ReentrantLock` each virtual thread holds.** The scheduler MXBean exposes scheduler aggregates only. To inspect individual virtual threads, use **JDK diagnostic commands supporting virtual-thread dumps**, JFR, and application tracing.

## 16. Incident Investigation Workflow: Metric → Thread Dump → Hypothesis

Typical example:

**Scenario:** `application.request_latency_p99` rises, `ThreadMXBean.getThreadCount` rises, while heap stays flat. Do not jump to "CPU overloaded" — platform threads may be piling up on one monitor with low CPU.

### Step 1. Confirm Signals and Context

Collect gauges with matching timestamps:
- `RuntimeMXBean.getUptime` and JDK/build/version;
- `ThreadMXBean.getThreadCount`/`getPeakThreadCount`;
- `MemoryMXBean.getHeapMemoryUsage`;
- Custom app MXBean `Accepted`/`Rejected`/`Processed`/`QueueCapacity`;
- CPU feature support/enabled flags and CPU metrics if available;
- JFR/GC metrics if spikes align with GC pauses.

If **`Accepted` climbs fast, `Processed` lags, and `Rejected` climbs**, suspect backlog/overload rather than lock contention. If counters look normal yet many threads are `BLOCKED`, prioritize lock inspection.

### Step 2. Select Target Platform-Thread IDs

During an incident, obtain `getAllThreadIds()` or pick suspected IDs from a thread dump. Prefer **a suspected subset** instead of scanning the entire JVM every few milliseconds. Call:

~~~java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
boolean monitor = bean.isObjectMonitorUsageSupported();
boolean ownable = bean.isSynchronizerUsageSupported();
ThreadInfo[] snapshots = bean.getThreadInfo(
        suspectedPlatformThreadIds, monitor, ownable);
~~~

In-method snippet with `suspectedPlatformThreadIds`. `ThreadInfo[]` may contain **`null`** if an ID does not exist, exited, or is virtual; handle nullable entries safely.

### Step 3. Classify Blocked vs Lock-Holding Threads

For each snapshot:
- Is `getThreadState` `BLOCKED`, `WAITING`, or `TIMED_WAITING`?
- Does `getLockInfo` identify an awaited blocker/lock?
- Does `getLockOwnerId` yield an owner ID or `-1`?
- Does the owner's `getLockedMonitors` contain the matching object identity?
- For monitors: does `MonitorInfo.getLockedStackFrame` identify the acquisition site?
- Does the owner's `getLockedSynchronizers` reveal exclusive AQS locks held?
- Is the owner's current stack inside I/O, a latch, a DB call, logging, or a synchronized region?

**Never equate `WAITING` with "holds no locks"**; Demo 2 shows a `WAITING` owner holding both a monitor and an ownable synchronizer.

### Step 4. Take Multiple Snapshots and Measure Duration

A single snapshot is **transient** and cannot prove sustained contention. Capture 2–3 additional snapshots at reasonable intervals with bounded overhead, comparing:
- Number of threads waiting on the same lock;
- Whether the owner stays stuck holding the monitor;
- Whether `getBlockedCount` increases;
- Whether `getBlockedTime` increases when contention monitoring is enabled by its owner;
- Request latency, queue wait time, and JFR lock events.

Never treat `blockedCount > 0` as a bug; brief contention in healthy code increments it too. Look for **duration, SLO impact, and patterns**.

### Step 5. Combine with JFR and Modern Thread Dumps

JFR excels for CPU sampling, allocations, lock events, GC, and timelines. HotSpot `jcmd` can emit thread dumps showing **virtual threads** (depending on JDK/flags). `ThreadMXBean.dumpAllThreads` captures platform threads only; **the two tools have different scopes**, so never expect identical thread counts between them.

## 17. Reading Lock Metrics Accurately

### "No Monitors Reported" Does Not Prove No Monitors Held

Calling `ThreadMXBean.getThreadInfo(id)` or any overload with `lockedMonitors=false` returns empty `ThreadInfo.getLockedMonitors()` **even if the thread holds monitors**. Request the proper overload after capability checks.

### Contenders Have `getLockInfo`, Not That Locked Monitor

A `BLOCKED` thread waiting on a monitor has not acquired it yet: `getLockInfo()` describes what it **waits on**, while `getLockedMonitors()` lists monitors **already owned**. Search owned arrays to locate the owner; use waiting lock and owner ID to trace the dependency edge.

### Synchronizer Names May Reflect Internal `ReentrantLock` Classes

`LockInfo.getClassName()` often displays an internal AQS synchronizer rather than literally `java.util.concurrent.locks.ReentrantLock`. Never hardcode internal class names; match contextually per contract.

### `MonitorInfo` Has Acquisition Frame; `LockInfo` Does Not

`MonitorInfo.getLockedStackFrame()` reports the stack frame where the monitor was acquired if available. Ownable synchronizer `LockInfo` lacks that method. Knowing where `ReentrantLock.lock()` ran previously requires instrumentation or logging rather than blaming the current top stack frame.

### `Object.wait` vs `CountDownLatch.await` Inside `synchronized`

`Object.wait()` releases the monitor of the object waited upon (while waiting), whereas `CountDownLatch.await()` **never releases an enclosing monitor**. Waiting on a latch while holding a monitor can stall every thread needing that monitor — precisely what Demo 2 illustrates.

### JMX Snapshots Are Not Synchronization Controls

`ThreadInfo` exists for **monitoring**, not for deciding "which thread may acquire a lock." Thread states and owners can change immediately after taking a snapshot. Never use `getThreadState()==BLOCKED` as a liveness signal to drive business logic.

## 18. Observation Overhead and Security

### Avoid Excessive Full Thread Dumps

`ThreadMXBean.getThreadInfo(ids,true,true)` and `dumpAllThreads(true,true,maxDepth)` carry cost scaling with JVM activity and platform thread counts. Enabling contention monitoring adds further overhead. In production:
- Target suspected IDs or sample at measured cadences;
- Cap stack depth when full acquisition frames are unneeded;
- Take full dumps selectively during incident windows;
- Never invoke monitoring calls on every hot-path request;
- Measure the overhead of your collector/JMX exporter itself.

### Be Careful with Remote JMX

This lesson uses the **local `MBeanServer` only**. Exposing remote JMX risks leaking class/method names, runtime flags, heap/thread internals, or state-changing operations:
- Enforce network isolation, TLS, authentication, authorization, and restricted operations;
- Never open an unsecured public JMX port;
- Never expose secrets or raw payloads via MBean attributes;
- Namespace MBean `ObjectName` domains to avoid collisions with libraries;
- Implement explicit register/unregister lifecycles;
- Audit security policies before exposing setters or management operations.

### Exporting to Dashboards

Dashboards must never chart `getBlockedTime==-1` as negative duration or divide by `MemoryUsage.getMax()==-1`. Design charts with:
- Consistent units (bytes, milliseconds, nanoseconds);
- Bounded tag cardinality — never use thread IDs as permanent metric labels;
- Recording timestamps and build/runtime versions;
- Clear success/failure definitions for business counters;
- Monotonic counters vs fluctuating gauges;
- Alerts grounded in SLOs and sustained signals rather than single-sample spikes.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating every JMX bean as an MXBean | Different type mapping | Follow MXBean interface / Open Types |
| Casting `HeapMemoryUsage` via JMX to `MemoryUsage` | Attribute is `CompositeData` | Cast to `CompositeData` or use typed proxy |
| Hardcoding heap usage/GC counts in tests | Varies across runtimes | Assert invariants and sentinels |
| Dividing by `MemoryUsage.getMax()==-1` | Wrong ratios | Guard against undefined `-1` |
| Treating `getThreadCount` as total virtual threads | Incomplete view | `ThreadMXBean` tracks platform threads only |
| Using `getThreadInfo(id)` to check lock ownership | Omits lock arrays | Use `getThreadInfo(ids,true,true)` |
| Skipping `isObjectMonitorUsageSupported` | `UnsupportedOperationException` | Check capability first |
| Skipping `isSynchronizerUsageSupported` | `UnsupportedOperationException` | Check capability first |
| Assuming `WAITING` means zero monitors held | Thread may await a latch holding a monitor | Inspect `getLockedMonitors` |
| Expecting `BLOCKED` for all `ReentrantLock` contention | AQS parks into `WAITING` | Distinguish monitors vs ownable locks |
| Confusing `getLockInfo` with held locks | It is the awaited lock | Read `getLockedMonitors`/`getLockedSynchronizers` |
| Casting `LockInfo` to `MonitorInfo` | Ownable locks lack acquisition frames | Follow contract |
| Skipping negative `lockedStackDepth` check | `ArrayIndexOutOfBoundsException` | Bounds-check depth and frame |
| Treating `identityHashCode` as a unique ID | Collides, not durable across restarts | Correlate with context |
| Treating `findDeadlockedThreads()==null` as deadlock-free | Misses DB/I/O/virtual deadlocks | Combine JFR, app traces, other diagnostics |
| Running unguarded deadlocks in tests | Hangs JVM/CI | Isolated process or controlled contention |
| Enabling contention monitoring globally everywhere | Overhead and policy conflicts | Enable only when needed with clear owner |
| Treating CPU nanoseconds as wall time | Wrong latency math | Separate CPU time from elapsed time |
| Plotting `getBlockedTime==-1` as negative time | Unavailable sentinel | Display as unavailable |
| Hardcoding internal `ReentrantLock` sync class names | Varies across JVMs | Match contextually |
| Ignoring `null` elements in `ThreadInfo[]` | NPE on terminated/virtual IDs | Null-check entries |
| Treating scheduler MXBean as a per-virtual-thread profiler | Scheduler aggregate only | Use JFR/`jcmd` |
| Compiling JDK 24 extension on JDK 17 | Missing package/API | Separate `--release` targets |
| Exposing raw full thread dumps on public APIs | Leaks code/state | Enforce AuthN/AuthZ, retention, redaction |
| Registering custom MBean without unregistering | Resource/namespace leak | `finally`/shutdown lifecycle |
| Using `MBeanServer` snapshots to control threads | Races | Keep strictly read-only observability |
| Polling the entire JVM every 1 ms | High overhead | Budgeted/incident-triggered sampling |

## 20. Practice and Testing Checklist

| Scenario | Expected |
| --- | --- |
| Heap usage read | `used >= 0`, `committed >= used` |
| Undefined max memory | Accepts `-1` |
| ClassLoading bean | Loaded count positive |
| Runtime bean | Uptime non-negative |
| OS bean | Available processors > 0 |
| GC beans | List may vary by GC/JVM |
| CPU measurement disabled | Gated cleanly; never forced or silently toggled |
| Platform `MBeanServer` | Built-in memory bean registered |
| JMX `HeapMemoryUsage` attribute | Mapped `CompositeData` |
| Custom MXBean interface | Public, named `*MXBean` |
| Custom MXBean registration | `ObjectName` in dedicated namespace |
| Custom getters | Proxy and `getAttribute` reflect updated counts |
| MXBean unregistration | Removed from registry |
| Object monitor support | Capability checked |
| Ownable sync support | Capability checked |
| Platform owner/contender IDs | Visible in `ThreadMXBean` |
| Owner `WAITING` inside `synchronized` | Monitor still owned |
| `MonitorInfo` | Correct identity and `lockedStackFrame` |
| Stack depth | Valid index into `ThreadInfo` stack |
| `ReentrantLock` | `LockInfo` in owned synchronizers |
| Contender `BLOCKED` | `getLockOwnerId` points to owner |
| Contender before acquiring monitor | Absent from its owned monitors |
| Basic `getThreadInfo(id)` | Empty owned-lock arrays |
| Controlled contention | No deadlock cycle created |
| Cleanup | Latch released, threads join cleanly |
| `findDeadlockedThreads` | Handles `null`/unsupported without overclaiming |
| Live virtual thread | `ThreadMXBean.getThreadInfo` returns `null` |
| `dumpAllThreads` | Omits virtual thread ID |
| JDK 24 `VirtualThreadSchedulerMXBean` | Valid scheduler gauges and `ObjectName` |
| Unknown scheduler estimate | Accepts `-1` |
| Multiple thread snapshots | Never assumed to reflect atomic business state |
| Remote JMX | Not opened outside policy |
| Metrics backend | Includes timestamps, units, sampling, bounded cardinality |

## 21. Knowledge Self-Check

1. **What is an MXBean used for?** — Exposing management/monitoring interfaces with Open Type mapping.
2. **How do you obtain the platform `MBeanServer`?** — `ManagementFactory.getPlatformMBeanServer()`.
3. **What is `MemoryMXBean`'s `ObjectName`?** — `java.lang:type=Memory`.
4. **What is `ThreadMXBean`'s `ObjectName`?** — `java.lang:type=Threading`.
5. **What type does `HeapMemoryUsage` return via `MBeanServer`?** — `CompositeData`.
6. **How is a typed MXBean proxy created?** — `JMX.newMXBeanProxy`.
7. **What does a custom MXBean require?** — A public MXBean-compliant interface/annotation, compliant implementation, and `registerMBean`.
8. **Should remote JMX be opened by default?** — No.
9. **Can heap max equal -1?** — Yes, when undefined.
10. **Can GC collection time equal -1?** — Yes, when unsupported.
11. **What does `RuntimeMXBean` uptime measure?** — JVM elapsed uptime.
12. **Does `getLoadedClassCount` measure request count?** — No.
13. **Does `getThreadCount` include virtual threads?** — No.
14. **Which threads does `ThreadMXBean` monitor?** — Platform threads.
15. **How do you request locked monitors from `ThreadInfo`?** — Use `getThreadInfo(ids,true,true)` after checking capabilities.
16. **What type does `getLockedMonitors` return?** — `MonitorInfo[]`.
17. **What type does `getLockedSynchronizers` return?** — `LockInfo[]`.
18. **What does a contender's `getLockInfo` describe?** — The lock it is waiting on, not locks it holds.
19. **What can `getLockOwnerId` return when the owner is unknown?** — `-1`.
20. **What is `MonitorInfo.getLockedStackDepth`?** — An index into `ThreadInfo.getStackTrace`.
21. **Does a `ReentrantLock`'s `LockInfo` provide `getLockedStackFrame`?** — No.
22. **Can a `WAITING` thread still hold a monitor?** — Yes.
23. **Does `CountDownLatch.await` release an enclosing `synchronized` monitor?** — No.
24. **Does `Object.wait` on that monitor release it while waiting?** — Yes.
25. **Are `BLOCKED` and `WAITING` on an AQS lock the same?** — No.
26. **Does thread state reflect exact CPU usage?** — No.
27. **What does blocked time -1 mean?** — Disabled or unavailable per contract.
28. **Should you enable contention monitoring without coordinating with the JVM owner?** — No.
29. **Can a single snapshot prove zero deadlocks across an entire system?** — No.
30. **Why avoid creating permanent deadlocks in tests?** — Hangs the JVM/CI and prevents cleanup.
31. **Which Java version introduced `VirtualThreadSchedulerMXBean`?** — Java 24.
32. **Does it return per-virtual-thread stacks?** — No.
33. **What does `ThreadMXBean.getThreadInfo(virtualId)` return?** — `null`.
34. **Can `getQueuedVirtualThreadCount` return -1?** — Yes, when unknown.
35. **Does `ThreadMXBean` CPU time require checking support and enabled flags?** — Yes.
36. **Should custom MXBean getters expose secrets?** — No.
37. **How do you avoid MBean namespace collisions?** — Dedicated domain/`ObjectName` and register/unregister lifecycles.
38. **How do you confirm sustained lock contention?** — Bounded repeated snapshots + metrics/JFR.
39. **Is `isObjectMonitorUsageSupported` proof of lock ownership?** — No, only a capability check.
40. **What if a thread exits between collecting its ID and taking a snapshot?** — Handle `null`; do not retry infinitely.
41. **Should MXBeans be used to control lock acquisition?** — No.
42. **Why distinguish `LockInfo` from `MonitorInfo`?** — Only `MonitorInfo` carries the acquisition stack frame.
43. **Why do Count and Time metrics differ?** — Frequency vs duration; time requires contention monitoring enabled.
44. **Do `MemoryMXBean` and `RuntimeMXBean` replace a profiler?** — No, only high-level metrics/snapshots.
45. **When should you inspect JFR?** — When timelines, lock events, GC, or allocation profiles are needed.
46. **Is a custom MXBean alone an alerting system?** — No; you need collectors, storage, and alert rules.
47. **What is the ultimate goal when seeing many `BLOCKED` threads?** — Identify the lock owner and code path, quantify SLO impact, and fix the root cause.

## 22. Current Official Documentation

- [Java SE 25 — ManagementFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ManagementFactory.html): platform MXBeans, `getPlatformMBeanServer`, and registered `ObjectName`s.
- [Java SE 25 — MemoryMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap/non-heap usage and management.
- [Java SE 25 — MemoryUsage](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryUsage.html): `used`/`committed`/`max` and `-1` undefined sentinel.
- [Java SE 25 — RuntimeMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/RuntimeMXBean.html): uptime/start time and JVM identity.
- [Java SE 25 — ClassLoadingMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ClassLoadingMXBean.html): loaded/unloaded class counts.
- [Java SE 25 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): GC count/time.
- [Java SE 25 — ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html): platform threads, ownership capabilities, CPU/blocked time, and deadlock detection.
- [Java SE 25 — ThreadInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadInfo.html): thread state, waiting lock/owner, owned locks, and stack.
- [Java SE 25 — MonitorInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MonitorInfo.html): `lockedStackDepth`/`lockedStackFrame`.
- [Java SE 25 — LockInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/LockInfo.html): class identity of locks/ownable synchronizers.
- [Java SE 25 — JMX](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/JMX.html): `isMXBeanInterface` and `newMXBeanProxy`.
- [Java SE 25 — MBeanServer](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/MBeanServer.html): register/unregister, `getAttribute`.
- [Java SE 25 — Using the Platform MBean Server and Platform MXBeans](https://docs.oracle.com/en/java/javase/25/management/using-platform-mbean-server-and-platform-mxbeans.html): direct, proxy, and indirect access.
- [Java SE 25 — VirtualThreadSchedulerMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html): JDK 24+ scheduler parallelism/pool/mounted/queued virtual-thread estimates.
- [Java SE 25 — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): `Thread.ofPlatform`, `Thread.ofVirtual`, `threadId`, and states.
- [Java SE 25 — java.lang.management package](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/package-summary.html): MXBeans/Open Types standard.
- [Java SE 25 — Java Flight Recorder](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html): event recording and runtime observability.
- [OpenJDK — JEP 444 Virtual Threads](https://openjdk.org/jeps/444): virtual threads standard since Java 21.

**Conclusion:** Observing JVM metrics via `ManagementFactory` and JMX MXBeans exposes heap, uptime, loaded classes, GC, platform thread counts, and business counters — yet aggregate metrics alone never reveal who holds a lock. To diagnose contention, call `ThreadMXBean.getThreadInfo(ids,true,true)` after capability checks, inspect **awaited locks** via `getLockInfo`/`getLockOwnerId` and **held locks** via `getLockedMonitors`/`getLockedSynchronizers`; `MonitorInfo` can trace back to the acquisition stack frame. All results are point-in-time snapshots, never synchronization controls. Notably, `ThreadMXBean` excludes virtual threads; JDK 24+ adds `VirtualThreadSchedulerMXBean` for scheduler aggregates. Production-grade observability pairs snapshots with timestamped unit-consistent metrics, JFR, context-aware tracing, bounded sampling, overhead budgets, and secured JMX access.
