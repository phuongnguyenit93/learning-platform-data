# ClassLoadingMXBean and Loaded Class Counts

## 1. What Does ClassLoadingMXBean Track?

`ClassLoadingMXBean` is a JVM platform management bean that provides overview counters for class loading and unloading activity. An application can obtain the bean via `ManagementFactory.getClassLoadingMXBean()` to observe the number of currently loaded classes, total classes loaded since JVM startup, and total classes unloaded.

Three primary counters:

- `getLoadedClassCount()`: number of classes currently loaded in the JVM at sampling time.
- `getTotalLoadedClassCount()`: total number of classes loaded since JVM startup.
- `getUnloadedClassCount()`: total number of classes unloaded since JVM startup.

The bean also provides `isVerbose()` and `setVerbose(boolean)` to read or toggle detailed logging of class loading information.

`ClassLoadingMXBean` belongs to `java.lang.management`, was introduced in Java 5, and remains a standard API in modern Java. It is useful when monitoring class loading rates, class loader activity, application startup, and signs of class loaders being retained after redeploys.

This lesson belongs to the **JVM Monitoring** chapter of the `JAVA_VERSION_JAVA5` module. The module focuses on Java 5 foundations that remain practical today, while clearly distinguishing original APIs from observation tools added in newer JDKs. Java examples in this lesson are compatible with Java 5 syntax.

## 2. Obtaining ClassLoadingMXBean from the JVM

Direct way to obtain the bean:

```java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

public class ClassLoadingSnapshot {

    public static void main(String[] args) {
        ClassLoadingMXBean bean =
                ManagementFactory.getClassLoadingMXBean();

        System.out.println(
                "Currently loaded: " + bean.getLoadedClassCount()
        );

        System.out.println(
                "Total loaded: " + bean.getTotalLoadedClassCount()
        );

        System.out.println(
                "Total unloaded: " + bean.getUnloadedClassCount()
        );

        System.out.println(
                "Verbose: " + bean.isVerbose()
        );
    }
}
```

`ManagementFactory.getClassLoadingMXBean()` returns the bean representing class loading activity of the current JVM. You do not need to create your own implementation of this interface.

The bean is a JVM-wide view, not tied to a single application, package, or class loader. In a process running multiple applications, the counters reflect activity across all components sharing the same JVM.

### 2.1. One JVM Has One Overall Class Loading View

ClassLoadingMXBean does not directly answer questions such as:

- Which specific class was just loaded?
- Which class loader defined that class?
- From which JAR or module was the class loaded?
- How many bytes of metadata does each class occupy?
- At what timestamp was a specific class unloaded?

These are more detailed questions requiring logging, JFR, additional JMX tools, or runtime diagnostic tools. Do not infer those details solely from the three aggregate counters.

## 3. Understanding the Three Counters Properly

| Method | Return type | Meaning |
| --- | --- | --- |
| `getLoadedClassCount()` | `int` | Number of classes currently loaded |
| `getTotalLoadedClassCount()` | `long` | Total number of classes loaded since JVM startup |
| `getUnloadedClassCount()` | `long` | Total number of classes unloaded since JVM startup |

### 3.1. Loaded Class Count

`getLoadedClassCount()` is the current count. The value can rise as the application loads more classes and fall when the JVM unloads eligible classes.

For example, at startup an application may load frameworks, dependencies, proxies, and business classes. Over long runs, the current count may continue rising if the application loads plugins or generates classes dynamically.

A high value alone does not prove a bug. Compare it against the baseline, actual load, application structure, and trends over time.

### 3.2. Total Loaded Class Count

`getTotalLoadedClassCount()` is a cumulative counter since JVM startup. It does not decrease when classes are unloaded.

If a class with the same binary name is defined by two different class loaders, those are two class definitions in two separate loader namespaces. Therefore, do not interpret the cumulative counter as the number of unique class names in source code.

For example, an application may create many class loaders for plugins or redeployed modules. The total loaded class count can grow quickly even if the current class count does not increase correspondingly.

### 3.3. Total Unloaded Class Count

`getUnloadedClassCount()` is the total number of classes unloaded since JVM startup. This counter helps recognize whether the JVM is reclaiming groups of classes that are no longer used.

Class unloading is usually tied to the lifecycle of a class loader. When a class loader defines classes that are no longer referenced and the loader becomes eligible for reclamation, the JVM can unload the classes defined by that loader.

There is no standard API to request unloading an individual class by name. The application must manage references and class loader lifecycles properly.

### 3.4. Relationship Between the Counters

Conceptually, the current class count corresponds to total loaded classes minus unloaded classes. However, the getters are called individually and do not form an atomic snapshot; class loading/unloading activity can occur between reads.

When analyzing, treat these as measurements taken near the same time and prioritize trends across multiple samples. Do not conclude a bug just because subtraction at one point in time has a small discrepancy.

## 4. Reading Snapshots and Recording Metrics

A snapshot should include all three counters at the same sampling timestamp:

```java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

public class ClassLoadingReporter {

    public static void main(String[] args) {
        ClassLoadingMXBean bean =
                ManagementFactory.getClassLoadingMXBean();

        report(bean);
    }

    private static void report(ClassLoadingMXBean bean) {
        int current = bean.getLoadedClassCount();
        long total = bean.getTotalLoadedClassCount();
        long unloaded = bean.getUnloadedClassCount();

        System.out.println("loaded.current=" + current);
        System.out.println("loaded.total=" + total);
        System.out.println("loaded.unloaded=" + unloaded);
    }
}
```

In a monitoring system, export values as clearly named metrics. Do not merge current counts and cumulative counts into one metric because they have different interpretations and behaviors.

You can use labels such as:

- `jvm_classes_loaded_current`: number of classes currently loaded.
- `jvm_classes_loaded_total`: total number of classes loaded since JVM startup.
- `jvm_classes_unloaded_total`: total number of classes unloaded since JVM startup.

Metric names are conventions of the observability system, not mandatory JMX attribute names.

## 5. Tracking Deltas and Class Loading Rate

A single snapshot only shows state at one point in time. To understand activity over time, sample periodically and compute deltas.

Suppose there are two consecutive snapshots:

- `deltaLoaded`: difference in total loaded.
- `deltaUnloaded`: difference in total unloaded.
- `deltaCurrent`: difference in current loaded.

Formulas:

\[
\Delta loaded = total_{now} - total_{previous}
\]

\[
\Delta unloaded = unloaded_{now} - unloaded_{previous}
\]

\[
\Delta current = current_{now} - current_{previous}
\]

Average class loading rate over the sampling interval:

\[
loadRate = \frac{\Delta loaded}{elapsedSeconds}
\]

### 5.1. Delta Calculation Example

```java
int currentNow = bean.getLoadedClassCount();
long totalNow = bean.getTotalLoadedClassCount();
long unloadedNow = bean.getUnloadedClassCount();

long deltaLoaded = totalNow - previousTotal;
long deltaUnloaded = unloadedNow - previousUnloaded;
long deltaCurrent = currentNow - previousCurrent;

System.out.println("newly loaded=" + deltaLoaded);
System.out.println("newly unloaded=" + deltaUnloaded);
System.out.println("current change=" + deltaCurrent);
```

`previousTotal`, `previousUnloaded`, and `previousCurrent` are values from the previous snapshot. After recording the deltas, update them with the new snapshot so the next cycle can continue comparing.

If the JVM restarts or the monitoring agent switches to another process, create a new baseline. Do not compute deltas across two different processes.

### 5.2. Periodic Monitor Example Using Java 5

`ScheduledExecutorService` and `TimeUnit` have existed since Java 5 and can be used to take periodic snapshots without writing manual sleep loops:

```java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

public class ClassLoadingMonitor {

    public static void main(String[] args) {
        final ClassLoadingMXBean bean =
                ManagementFactory.getClassLoadingMXBean();

        ScheduledExecutorService scheduler =
                Executors.newSingleThreadScheduledExecutor();

        Runnable sampler = new Runnable() {
            public void run() {
                int current = bean.getLoadedClassCount();
                long total = bean.getTotalLoadedClassCount();
                long unloaded = bean.getUnloadedClassCount();

                System.out.println(
                        "current=" + current
                        + ", total=" + total
                        + ", unloaded=" + unloaded
                );
            }
        };

        scheduler.scheduleAtFixedRate(
                sampler,
                0,
                30,
                TimeUnit.SECONDS
        );
    }
}
```

This is a minimal example to illustrate sampling. In a real service, manage the scheduler lifecycle, handle exceptions in the sampler, export metrics to the monitoring system, and shut down the executor when the application stops.

### 5.3. Avoid Overly Aggressive Sampling

Class loading generally does not need sampling every few milliseconds. Choose an interval based on your goal:

- During startup or incident investigation: sample more frequently for a controlled time window.
- During operational monitoring: sample periodically by minutes or at a cadence suited for dashboards.
- For long-term trend tracking: store metrics with timestamps and JVM identity.

Sampling too aggressively produces extra logs and telemetry data without necessarily improving diagnostics. The three getters are lighter than enabling verbose class loading or recording every class event.

## 6. Interpreting Common Trends

| Observation | Possible explanation | What to check |
| --- | --- | --- |
| Current rises at startup then stabilizes | JVM loads frameworks, dependencies, and business classes at startup | Compare with post-startup baseline |
| Total rises yet current stays nearly stable | Classes are being loaded and unloaded during execution | Inspect plugins, proxies, script engines, or class generation |
| Current rises continuously over many cycles | Application may be creating class loaders or dynamic classes continuously | Check redeploys, plugin lifecycles, and classloader retention |
| Unloaded rises after redeploy/GC | Some old class loaders became eligible for reclamation | Confirm trends in current count and metadata memory |
| Total spikes during a load burst | May involve lazy initialization or workload-driven class generation | Compare with request rate and workload type |
| Current drops yet memory does not drop proportionally | Class count does not directly reflect metadata or heap size | Inspect MemoryPoolMXBean and GC data |

These are investigative hypotheses, not automatic conclusions. For example, a rising current count may be legitimate cache initialization; treat it as abnormal only when the trend does not match the expected lifecycle.

## 7. Class Loaders and Class Unloading Eligibility

Java allows multiple class loaders to define independent classes. Two classes with the same fully qualified name defined by two different class loaders can be treated by the JVM as two distinct types.

This mechanism supports:

- Plugins and extensions.
- Containers running multiple applications.
- Component reloading in development or operations environments.
- Frameworks generating proxies or dynamic implementation classes.
- Namespace isolation between independently loaded modules.

A class can usually be unloaded only when the class loader that defined it becomes eligible for reclamation. Simply no longer using an object of that class is insufficient if the class loader itself is still referenced.

### 7.1. References That Can Retain a Class Loader

Reference sources that often require investigation:

- Static fields of classes loaded by a long-lived class loader.
- Running threads holding an old context class loader.
- ThreadLocals holding objects belonging to an old class loader.
- Executors or callbacks still holding old tasks and classes.
- Global caches holding Class, Method, Constructor, or proxy references.
- Listeners, registries, or MBeans that were not deregistered.
- Framework/plugin registries that did not unregister components at shutdown.

Not every case is a memory leak. Trace the reference path retaining the loader and identify which component is responsible for releasing it.

### 7.2. Redeploy Does Not Mean Classes Unload Immediately

After a redeploy, an old class loader only becomes eligible for reclamation when no strong reference path remains from live components. The exact timing of class unloading depends on GC and the implementation; there is no fixed deadline.

Do not call `System.gc()` as an operational mechanism to force class unloading. A GC request is only a hint and cannot fix references that are still retaining the class loader.

## 8. Detecting Signs of a Class Loader Leak

A practical investigation workflow:

1. Record a class count snapshot before redeploy.
2. Perform the redeploy following normal procedures.
3. Record snapshots after redeploy and after natural GC cycles.
4. Repeat multiple times under the same workload.
5. Compare current loaded, total loaded, and unloaded.
6. If current count climbs across redeploys and unloading does not keep pace, collect classloader statistics or a heap dump per operational procedures.
7. Find old class loaders that are still reachable and the reference paths holding them.
8. Inspect threads, ThreadLocals, static caches, listeners, executors, and registries.
9. Fix the lifecycle of the reference-holding component and repeat the measurement.

The meaningful signal is a reproducible trend across multiple cycles, not a single isolated measurement.

### 8.1. Class Count Does Not Replace a Heap Dump

ClassLoadingMXBean does not tell you which objects are retaining a class loader. When you need to find reference paths, use a heap dump and heap analysis tools to inspect GC roots, class loader instances, and the object graph.

When taking a heap dump in production, consider file size, pause duration, access permissions, and sensitive data inside the heap.

### 8.2. Distinguishing a Class Loader Leak from Legitimate Class Generation

Some frameworks generate proxies, adapters, or runtime expression classes. Total loaded can grow according to the number of schemas, queries, or new data types processed.

Check cache and variant-bounding policies. If an application intentionally generates classes per unbounded input, metadata growth can occur even without a class loader leak.

## 9. Enabling Verbose Class Loading

`isVerbose()` reports the current verbose class loading mode. `setVerbose(true)` enables this mode; `setVerbose(false)` disables it.

```java
ClassLoadingMXBean bean =
        ManagementFactory.getClassLoadingMXBean();

boolean previous = bean.isVerbose();

try {
    bean.setVerbose(true);

    // Thực hiện thao tác chẩn đoán trong thời gian ngắn.
} finally {
    bean.setVerbose(previous);
}
```

Verbose class loading produces extra information about loaded classes. The format and output destination depend on the runtime; do not treat the log content as a stable data API to parse in an application.

### 9.1. Using Verbose Mode for a Limited Time

Enable it only for targeted investigations:

- Identify groups of classes loaded during a phase.
- Check loading order at startup.
- Observe class loaders or class sources during a reproduction.
- Correlate class loading events with a business operation.

After collecting sufficient data, disable verbose mode and store logs per retention policies. Avoid leaving it enabled continuously on high-load systems because logs can grow very large.

### 9.2. Verbose Mode Does Not Provide a Full Classloader Graph

Class loading logs can show loaded classes and some source details depending on the runtime, but they do not replace heap analysis. They do not automatically reveal why an old class loader remains reachable.

## 10. Observing via JMX

`ClassLoadingMXBean` is a platform MXBean and is registered in the platform MBean server. Applications can read it directly via `ManagementFactory`, or management systems with JMX access can read it.

Obtaining the platform MBean server in-process:

```java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;

MBeanServer server =
        ManagementFactory.getPlatformMBeanServer();
```

The MBean server lets management tools read attributes exposed by platform MXBeans. The standard ObjectName for the ClassLoading MXBean is:

```text
java.lang:type=ClassLoading
```

The corresponding JMX attributes are named `LoadedClassCount`, `TotalLoadedClassCount`, `UnloadedClassCount`, and `Verbose`. A monitoring system can read these attributes via a JMX client or managed exporter rather than opening unprotected ports itself.

### 10.1. Protecting Remote JMX

Remote JMX can expose operational details and in some configurations allow modifying management attributes. When enabling remote management:

- Enable authentication and TLS per platform configuration.
- Restrict network access using firewalls or network policies.
- Use least-privilege accounts.
- Do not expose JMX ports directly to the Internet.
- Manage credentials and certificates as operational secrets.
- Audit sensitive administrative operations.

Do not enable remote JMX solely to fetch three counters if metrics can be collected internally or via an approved monitoring agent.

## 11. Limitations of ClassLoadingMXBean

ClassLoadingMXBean is a source of aggregate metrics, not a class loading profiler.

It does not provide:

- Lists of loaded class names.
- Class counts per class loader.
- Timestamps or stack traces of individual class loads.
- Metadata size of individual classes.
- Total metaspace size.
- Reference paths preventing a class loader from unloading.
- CPU time spent on class loading or verification.

Do not use class counts as a substitute for memory metrics. A small class and a class with large metadata structures both count as one class in the counter.

### 11.1. Combining with Other MXBeans

To investigate deeper, combine with:

| Question | Appropriate observation source |
| --- | --- |
| How much heap is in use? | `MemoryMXBean` |
| Which memory pool is growing? | `MemoryPoolMXBean` |
| How is GC behaving? | `GarbageCollectorMXBean` |
| Which threads are live? | `ThreadMXBean` |
| Which class loaders remain alive? | Heap dump, classloader statistics, or runtime tools |
| Which class was loaded at what time? | Class loading logs or JFR |
| Is metaspace growing? | Memory pool metrics and runtime tools |

Specific memory pool names can differ across JVM implementations. Discover the pools provided by the running runtime instead of hard-coding pool names for every vendor.

### 11.2. Class Count and Metaspace Are Different Measurements

Class count measures the number of classes. Metaspace is the native memory region used for class metadata on HotSpot from Java 8 onward. Rising class counts often accompany rising metadata, though the byte growth depends on class sizes, class loaders, constant pools, and related metadata.

Use `MemoryPoolMXBean` or runtime tools to measure memory. Do not estimate metaspace size by multiplying class count by a fixed factor.

## 12. Observation Tools on Modern JDKs

ClassLoadingMXBean is a stable API for tracking overview counts. When detail is needed, combine tools according to the running JDK version.

### 12.1. Unified Logging Since JDK 9

JDK 9 introduced unified logging. You can enable class loading and unloading log tags with the JVM option:

```text
-Xlog:class+load=info,class+unload=info
```

This option is a JVM startup configuration, not a method on ClassLoadingMXBean. Syntax and log levels should be checked on the exact target JDK.

On older JDKs, verbose class loading options can be used per runtime documentation. Do not put unified logging syntax into launch scripts required to run on Java 5.

### 12.2. Java Flight Recorder

Java Flight Recorder on modern JDKs can collect class loading/unloading events alongside other runtime events. Event data helps investigate timing, source, and related activity when more detail is needed than aggregate counters provide.

JFR is not part of the Java 5 API. Capabilities, enabling methods, and permissions depend on the JDK build and runtime distribution. Use JDK Mission Control or compatible tools to analyze recordings per operational policy.

### 12.3. Choosing Tools by Question

- Need an overview dashboard: ClassLoadingMXBean.
- Need trends over time: metric deltas from the counters.
- Need to know which classes were loaded: class loading logs or JFR.
- Need to know which loaders remain live: classloader statistics or heap dumps.
- Need to know metadata memory growth: MemoryPoolMXBean and runtime tools.

Choose the least intrusive tool sufficient to answer the question. Collect detailed logs or dumps only when there is a targeted investigation and an appropriate storage plan.

## 13. Setting Alert Thresholds

There is no universal class-count threshold suitable for every application. Class counts depend on frameworks, libraries, plugins, proxy generation, and deployment structure.

Alerts can be built based on baselines and trends:

- Current loaded exceeds the normal post-startup range.
- Current loaded continues rising over multiple time windows while workload is stable.
- Total loaded increases unusually fast relative to request rate or deployment count.
- Unloaded fails to increase after redeploy cycles where the system is expected to reclaim old loaders.
- Class loading rate spikes alongside rising latency or metadata memory.

Alerts should include a sustained duration to avoid triggering on normal lazy initialization bursts. Combine with memory pools and GC before concluding a leak.

## 14. Common Mistakes When Reading Class Loading Metrics

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using total loaded as current classes | Fails to reflect unloaded classes | Use getLoadedClassCount for the current number |
| Using current count to measure load frequency | Misses loading/unloading within the interval | Take the delta of total loaded |
| Treating total loaded as unique class names | Miscounts when multiple class loaders define the same name | Understand it is a JVM-wide cumulative counter |
| Treating unloaded count as active unloading rate | Confuses cumulative counter with rate | Compute the delta between two snapshots |
| Concluding a leak from one snapshot | False positives | Observe multiple cycles and check loader retention |
| Assuming unloading happens immediately after redeploy | Misjudges class loader lifecycles | Wait for GC conditions and investigate references |
| Calling System.gc to force unloading | No guarantee of effect, can cause operational impact | Fix references retaining the loader and observe natural GC |
| Treating class count as memory usage | Misestimates metadata | Read MemoryPoolMXBean and runtime tools |
| Leaving verbose enabled continuously | Large logs and added overhead | Enable only for investigation windows |
| Parsing verbose logs as a stable API | Implementation/version dependent | Use MXBeans for metrics and JFR/logs only for investigation |
| Exposing unprotected remote JMX | Leaks information and admin control | Authentication, TLS, firewall, and least privilege |
| Using unified logging on Java 5 | Older JVMs do not recognize the option | Use unified logging only on JDK 9 and later |

## 15. Complete Example: Periodic Snapshots and Deltas

The example below uses the Java 5 API to capture an initial snapshot, then computes deltas between samples. For simplicity, the loop runs in main; real applications should integrate with the service lifecycle.

```java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

public class ClassLoadingDeltaMonitor {

    public static void main(String[] args)
            throws InterruptedException {

        ClassLoadingMXBean bean =
                ManagementFactory.getClassLoadingMXBean();

        int previousCurrent = bean.getLoadedClassCount();
        long previousTotal = bean.getTotalLoadedClassCount();
        long previousUnloaded = bean.getUnloadedClassCount();

        while (true) {
            Thread.sleep(30000L);

            int current = bean.getLoadedClassCount();
            long total = bean.getTotalLoadedClassCount();
            long unloaded = bean.getUnloadedClassCount();

            long deltaLoaded = total - previousTotal;
            long deltaUnloaded = unloaded - previousUnloaded;
            long deltaCurrent = current - previousCurrent;

            System.out.println(
                    "current=" + current
                    + ", total=" + total
                    + ", unloaded=" + unloaded
                    + ", deltaLoaded=" + deltaLoaded
                    + ", deltaUnloaded=" + deltaUnloaded
                    + ", deltaCurrent=" + deltaCurrent
            );

            previousCurrent = current;
            previousTotal = total;
            previousUnloaded = unloaded;
        }
    }
}
```

The code is an observation example, not a complete monitoring service. Before using in production, add a mechanism to stop the thread, lifecycle-aware interrupt handling, timestamps, JVM identity, and metric export to the monitoring system.

### 15.1. Adding Load Rate

If an average rate is needed, record a timestamp with `System.nanoTime()` at each snapshot:

```java
long previousTime = System.nanoTime();

// Sau lần lấy mẫu kế tiếp:
long now = System.nanoTime();
double elapsedSeconds =
        (now - previousTime) / 1000000000.0;

double loadRate = deltaLoaded / elapsedSeconds;

System.out.println("classes.loaded.per.second=" + loadRate);

previousTime = now;
```

`System.nanoTime()` is suitable for measuring elapsed time within the same process. Do not use it as a calendar timestamp or compare it across two JVM launches.

## 16. Operational Checklist

- Do metrics distinguish current, total loaded, and total unloaded?
- Do snapshots include timestamps and JVM/process identity?
- Is the baseline reset when the JVM restarts?
- Do dashboards use deltas to compute load/unload rates?
- Are values compared against startup baselines and real workloads?
- Are rising trends observed across multiple windows?
- Are redeploys tracked across multiple cycles to detect loader retention?
- When a leak is suspected, are appropriate classloader statistics or heap dumps collected?
- Is class count distinguished from heap/metaspace usage?
- Is verbose class loading enabled only for limited windows?
- Is remote JMX secured with authentication, TLS, and network restrictions?
- Is unified logging configured only on JDK 9+?
- Are JFR and analysis tools appropriate for the deployed runtime?
- Are these counters avoided as proof that a specific class or specific loader is leaking?

## 17. Self-Check Exercises

1. Which package does ClassLoadingMXBean belong to?
2. How is the bean obtained from the current JVM?
3. What quantity does getLoadedClassCount() measure?
4. How does getTotalLoadedClassCount() differ from getLoadedClassCount()?
5. Is getUnloadedClassCount() a current gauge or cumulative counter?
6. Why can total loaded rise while current loaded stays stable?
7. Are two classes with the same name defined by two class loaders treated as the same runtime class?
8. What role does a class loader play in class unloading?
9. Why does a redeploy not guarantee that the old class loader is unloaded immediately?
10. Which types of references can retain an old class loader?
11. Can ClassLoadingMXBean be used to know which specific class was just loaded?
12. Why is class count not a metaspace metric?
13. When should verbose class loading be enabled?
14. Why should verbose mode not be left on continuously in production?
15. How is the delta of total loaded calculated between two snapshots?
16. Why must the baseline be reset when the JVM restarts?
17. In which JDK was unified logging for class load/unload introduced?
18. When is a heap dump needed instead of looking only at MXBeans?
19. Why should System.gc() not be called to force class unloading?
20. Which metrics should be combined when investigating a classloader leak?

**Suggested answers:**

1. java.lang.management.
2. ManagementFactory.getClassLoadingMXBean().
3. The number of classes currently loaded.
4. Total loaded is a cumulative counter since JVM startup.
5. A cumulative counter of unloaded classes.
6. Because new classes can be loaded and old classes unloaded within the same interval.
7. No; a class definition is tied to its class loader.
8. The class loader must become eligible for reclamation before the classes it defined can be unloaded.
9. Because threads, static fields, ThreadLocals, or registries may still retain the loader.
10. Thread context class loaders, ThreadLocals, static caches, executors, listeners, and registries.
11. No; the bean only provides aggregate counters.
12. Because one class has a different metadata size from another and the bean does not measure bytes.
13. When diagnosing class loading during a targeted time window.
14. Because logs can become huge and add overhead.
15. Current total minus previous snapshot total.
16. Counters restart with the new JVM lifecycle.
17. JDK 9.
18. When you need to find the object graph and GC roots retaining the class loader.
19. Because a GC request does not guarantee unloading and does not fix live references.
20. Current/total/unloaded class counts, memory pools, GC, classloader statistics, and heap dumps.

## 18. References

- [Java SE API — ClassLoadingMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ClassLoadingMXBean.html): loaded/unloaded counters and verbose mode.
- [Java SE API — ManagementFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ManagementFactory.html): obtaining platform MXBeans and the platform MBean server.
- [Java SE API — MemoryPoolMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryPoolMXBean.html): tracking memory pools separately from class counts.
- [Java SE API — ClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ClassLoader.html): lifecycle and class definition mechanism by class loader.
- [Java Platform Management and Monitoring](https://docs.oracle.com/en/java/javase/25/management/): MXBean architecture and JVM monitoring.
- [Java Flight Recorder documentation](https://docs.oracle.com/en/java/javase/25/jfapi/): collecting and analyzing runtime events on modern JDKs.

**Key takeaway:** ClassLoadingMXBean provides three distinct perspectives: current classes, total loaded classes, and total unloaded classes. Use snapshots and deltas to track trends; combine class loader lifecycles, GC, memory pools, and diagnostic tools when investigating leaks. Aggregate counters do not identify the offending class or loader, and do not replace memory metrics.
