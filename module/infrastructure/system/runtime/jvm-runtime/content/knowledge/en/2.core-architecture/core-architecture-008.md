# Observing a Running JVM to Connect Architecture with Evidence

To understand a running JVM, you must combine multiple perspectives: JVM process and configuration, thread states, heap usage, garbage collector activity, executing code, and events unfolding over time. No single command explains an entire runtime incident.

This lesson demonstrates how to collect and read evidence from a running Java process using tools included in the JDK: `jcmd`, `jstack`, `jstat`, GC logs, and Java Flight Recorder (JFR). We also examine how to analyze heap dumps, class histograms, and native memory to connect observed symptoms with the JVM's internal architecture.

## 1. Start with the Right JVM Process

Before taking thread dumps or heap dumps, identify the exact process under investigation. A single machine may run multiple Java services, multiple JDK versions, or multiple JVMs across different containers.

### 1.1 List Java Processes

Run `jcmd -l` from a suitable JDK:

```bash
jcmd -l
```

This command lists JVMs visible to the attach mechanism, typically alongside PID and main class or JAR name. The PID is the operating system process identifier. In container environments, a PID seen from the host may differ from the PID inside the container; run diagnostic tools inside the right namespace or container holding the target process.

Once you have the PID, query that exact process about its running environment:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.uptime
```

These commands confirm the JVM version, launch arguments, VM flags, and uptime. They are especially useful when production configuration differs from local or staging configuration.

### 1.2 Conditions for Successful Attach

Tools such as `jcmd`, `jstack`, and `jmap` typically use the attach mechanism to send requests to the target JVM. In standard environments, keep in mind:

- The tool should come from a JDK compatible with the target JVM; using the same major version is the safest choice when available.
- The user running the tool needs appropriate OS permissions, typically the same user as the Java process.
- The tool must see the process on the same host/namespace; with containers, check PID namespaces and access permissions.
- The attach mechanism may be disabled by JVM flags or restricted by OS and deployment security policies.

If attach fails, verify PID, user, container, and JDK version first. Do not conclude the JVM has crashed solely because `jcmd` failed to connect. You can run `jcmd <pid> help` to see commands supported by that JVM, and `jcmd <pid> help <command>` to inspect syntax for a specific command.

## 2. Capture a Quick Runtime Snapshot

An initial inspection should collect low-disruption information first:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.classloader_stats
jcmd <pid> GC.heap_info
```

These commands show which JVM version is running, what flags it started with, how many class loaders exist, and how the heap is organized and used. `VM.classloader_stats` is a HotSpot diagnostic command; level of detail can vary across JDKs. If a command is absent from `help`, use the corresponding tool for your running distribution.

Record the timestamp, PID, hostname/container, JDK version, service name, load level, and active operations during collection. Snapshots are meaningful only when you know they belong to the same process and timeframe.

## 3. Thread Dumps: What Is the JVM Doing at the Thread Level?

A thread dump is a point-in-time snapshot of Java threads, typically including thread names, states, stack traces, and monitor/lock information. It helps answer: which threads are running, waiting, blocked, or holding a lock needed by other threads?

### 3.1 Capturing Thread Dumps

You can use `jcmd`:

```bash
jcmd <pid> Thread.print
```

To include additional information about `java.util.concurrent` locks when supported by the JVM:

```bash
jcmd <pid> Thread.print -l
```

`jstack` is another JDK tool for capturing thread dumps:

```bash
jstack -l <pid>
```

Depending on JDK version, flags may differ; check `jcmd <pid> help Thread.print` or `jstack -help` if syntax is rejected. Save output to timestamped files to compare across captures.

### 3.2 Reading Thread States

Common thread states in Java thread dumps:

| State | Meaning | Follow-up Indicators |
|---|---|---|
| `RUNNABLE` | The thread may be running on CPU or performing a native/I/O operation. | Stack trace, OS CPU usage, and subsequent snapshots. `RUNNABLE` does not always mean high CPU. |
| `BLOCKED` | The thread is waiting to acquire a monitor to enter or re-enter a `synchronized` block. | Which thread holds that monitor; are many threads waiting on one lock? |
| `WAITING` | The thread is waiting on an event or condition without a timeout. | `Object.wait`, `LockSupport.park`, `Future.get`, or which synchronization primitive is being awaited? |
| `TIMED_WAITING` | The thread is waiting with a bounded timeout. | `Thread.sleep`, `wait(timeout)`, `parkNanos`, or a timed wait operation. |

Abbreviated example:

```text
"http-worker-17" #82 prio=5 os_prio=0 tid=0x... nid=0x52a waiting for monitor entry
   java.lang.Thread.State: BLOCKED (on object monitor)
        at com.acme.OrderService.update(OrderService.java:84)
        - waiting to lock <0x000000071234abcd>
        at com.acme.OrderController.handle(OrderController.java:41)
```

This thread is waiting on a monitor in `OrderService.update`. Find the thread owning the corresponding monitor and inspect its stack trace. Looking only at the BLOCKED thread is insufficient to determine the root cause; the lock-holding thread might be running slowly, waiting on I/O inside a synchronized block, or waiting on another lock.

### 3.3 Distinguishing Normal Waiting from Bottlenecks

A `WAITING` thread in a thread pool can be completely normal if it is idle waiting for new work. A `TIMED_WAITING` thread in a scheduler may simply be sleeping until its next cycle. Conversely, hundreds of `BLOCKED` threads on the same monitor strongly signal lock contention.

To separate transient states from persistent stalls, capture multiple thread dumps a few seconds apart—such as three snapshots over a short interval. If the same thread repeatedly sits at the same stack frame or monitor, that is stronger evidence than a single isolated snapshot.

### 3.4 Detecting Deadlocks

A deadlock occurs when threads hold resources and wait for resources held by other threads, forming an unbreakable wait cycle. A thread dump may report a `Found one Java-level deadlock` section listing the involved threads and locks.

Example of lock ordering causing deadlock:

```java
final Object accountLock = new Object();
final Object inventoryLock = new Object();

void updateAccountThenInventory() {
    synchronized (accountLock) {
        synchronized (inventoryLock) {
            // Update both resources.
        }
    }
}

void updateInventoryThenAccount() {
    synchronized (inventoryLock) {
        synchronized (accountLock) {
            // Update both resources.
        }
    }
}
```

If two threads enter the two methods concurrently, each may acquire one lock and wait for the other. A common prevention technique is enforcing a consistent lock acquisition order across every execution path. For other lock types, also examine stack traces and the state of `LockSupport`, `Condition`, `Future`, or the corresponding concurrency library.

### 3.5 Connecting Thread Dumps with CPU

Thread dumps show where threads are in their call stacks; OS tools show which threads consume CPU. On Linux, you can view per-thread stats for a process with:

```bash
top -H -p <pid>
```

When correlating, OS TID columns are typically displayed in decimal, while `nid` in HotSpot thread dumps is typically in hexadecimal. Convert TID to hex and search for `nid=0x...` in the dump to link CPU usage with the exact thread's stack trace. Equivalent syntax and tools vary by operating system.

A `RUNNABLE` thread with high CPU and the same repeating stack across multiple snapshots may be caught in a CPU-intensive loop. A `RUNNABLE` thread with low CPU may be in a native call or I/O; additional OS/JFR data is needed to distinguish.

## 4. Heap Histograms and Heap Dumps: Which Objects Hold Memory?

Thread dumps describe thread activity; heap dumps describe objects and reference relationships at capture time. These two data sources answer different questions.

### 4.1 Check Heap Info and Histograms First

Check the heap overview:

```bash
jcmd <pid> GC.heap_info
```

Capture a class histogram:

```bash
jcmd <pid> GC.class_histogram
```

A histogram typically lists class names, instance counts, and total shallow size of instances for each class. It helps spot groups of objects occupying substantial counts or bytes, such as `byte[]`, `char[]`, `String`, collections, or application domain classes.

A histogram does not fully show which objects retain other objects. A class with tiny shallow size can retain a massive reference tree. To find memory owners, examine retained sizes and reference paths. Generating a histogram can consume CPU or affect the process depending on options/JDK; check `jcmd <pid> help GC.class_histogram` before running on sensitive services.

### 4.2 Creating a Heap Dump

You can instruct the JVM to write a heap dump:

```bash
jcmd <pid> GC.heap_dump /path/to/heap.hprof
```

On Windows, use a valid path on the host running the process, such as `C:\temp\heap.hprof`. The target directory must exist and the JVM user must have write permission. Paths are interpreted within the filesystem seen by the target process; in containers, files may be written inside the container.

Heap dumps can be very large, and creating one can pause the application significantly. In HotSpot, `GC.heap_dump` triggers a full GC by default before dumping so only live objects are written. The `-all` option requests dumping unreachable objects as well and skips the default pre-dump full GC. Exact syntax can differ by version, so check:

```bash
jcmd <pid> help GC.heap_dump
```

Heap dumps can contain sensitive in-memory business data such as tokens, user information, or request payloads. Store and share files according to your system's data protection policy.

### 4.3 Reading a Heap Dump

You can open `.hprof` files with Eclipse Memory Analyzer (MAT), Java Mission Control, or a compatible heap analysis tool. When investigating memory leaks, key concepts include:

- **Shallow size:** direct memory size of an object itself, excluding objects it references.
- **Retained size:** memory that would be freed if that object or object group were no longer retained by the reference paths under analysis.
- **Dominator:** an object dominates another object if every path from GC roots to the latter passes through the dominator.
- **Path to GC roots:** reference chain from a GC root to an object, revealing what keeps the object alive.

Basic reading workflow:

1. Open the histogram or dominator tree to find object groups with large retained heap.
2. Check classes and instance counts that look abnormal relative to expected load.
3. Select a representative object and inspect paths to GC roots.
4. Trace collections, caches, listeners, threads, or static fields holding the object.
5. Cross-reference with source code and business lifecycles to identify why the reference was not cleared.

For instance, a cache may retain millions of entries because it lacks size bounds or expiration. A heap dump reveals the object graph and retaining paths; a histogram alone only shows counts and shallow sizes.

## 5. GC Logs: How Is the Collector Reclaiming Memory?

GC logs provide time-series evidence on collection cycles, heap occupancy, pauses, and collector phases. Unlike a heap dump, which is a point-in-time snapshot, GC logs reveal trends and frequency.

### 5.1 Enabling Unified Logging on Modern JDKs

On JDK 9 and later, enable logging at JVM launch:

```bash
java \
  -Xlog:gc*,safepoint:file=logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

Ensure the `logs` directory exists and the JVM user has write access. `gc*` captures GC-related tags; `safepoint` helps correlate GC pauses with JVM pauses of application threads. `time` records wall-clock timestamps, `uptime` records elapsed time since JVM startup, and `filecount` and `filesize` bound log file rotation.

On older JDKs, common syntax included `-verbose:gc` or flags `-XX:+PrintGCDetails`, `-XX:+PrintGCDateStamps`; legacy flags do not replace Unified Logging syntax on modern JDKs.

### 5.2 Reading a GC Log Line

Illustrative example of a G1 young collection line:

```text
[12.345s][info][gc] GC(42) Pause Young (Normal) (G1 Evacuation Pause) 1024M->256M(2048M) 18.7ms
```

Key parts can be read as follows:

- `12.345s`: uptime at the event.
- `GC(42)`: GC cycle identifier in the log.
- `Pause Young`: collection type and pause phase.
- `1024M->256M`: recorded heap usage before and after collection.
- `(2048M)`: committed/recorded heap capacity in the context of that log line, not necessarily the entire maximum heap limit.
- `18.7ms`: reported pause duration for the event.

Exact formats vary by collector and JDK version. In real investigations, read the accompanying phase detail lines rather than relying on a single summary line.

### 5.3 Patterns to Watch For

| Symptom | Investigation Questions |
|---|---|
| Long pauses | Which phase dominates time? Is it related to safepoints or CPU saturation? |
| Overly frequent Young GCs | Is the allocation rate abnormally high? Are many objects surviving young collections? |
| Steadily rising post-GC heap | Is the live object set growing over time, or are load and caches warming up? |
| Repeated Full GCs | Are heap/Metaspace near limits? Are there large allocations, promotion failures, or explicit GC calls? |
| Prolonged concurrent phases | Is the collector starved of CPU, is live set large, or does allocation rate outpace collection? |
| Long safepoints | Is pause time inside GC or in a different safepoint operation? |

Do not conclude a memory leak simply because pre-GC heap rises. Observe post-GC occupancy across comparable collection cycles, correlating with load, caches, active requests, and heap dumps if needed.

### 5.4 Quick Monitoring with `jstat`

`jstat` samples statistics from a running JVM periodically. Example:

```bash
jstat -gcutil <pid> 1000 10
```

This samples every 1,000 ms for a total of 10 samples. Depending on JDK and collector, output may include columns such as `S0`, `S1`, `E`, `O`, `M`, `CCS`, `YGC`, `YGCT`, `FGC`, `FGCT`, and `GCT`. For collectors that do not use a traditional generational model, some columns may not carry expected meanings.

`jstat` suits rapid trend observation, such as rising old-region occupancy or increasing young collection counts. It does not replace detailed GC logs, heap dumps, or JFR. Check `jstat -options` and `jstat -help` for your JDK to see supported options.

## 6. Java Flight Recorder: Correlating Events Over Time

Java Flight Recorder (JFR) is a runtime event recording mechanism with typically low overhead when appropriately configured. JFR can capture CPU activity, allocations, GC, class loading, threads, monitor contention, I/O, and many other events. A single `.jfr` file aligns all these events onto one timeline.

### 6.1 Starting a Recording

On JDKs supporting JFR, start a recording on a running JVM:

```bash
jcmd <pid> JFR.start name=incident settings=profile
```

`settings=profile` typically collects richer detail than the default configuration, suitable for diagnostics while potentially adding extra overhead and larger output. For latency-sensitive systems, select recording settings and durations carefully.

Check active recordings:

```bash
jcmd <pid> JFR.check
```

### 6.2 Dumping and Stopping a Recording

Once sufficient data is gathered, dump the recording to a file and stop it:

```bash
jcmd <pid> JFR.dump name=incident filename=incident.jfr
jcmd <pid> JFR.stop name=incident
```

You can specify a duration when starting the recording if you want it to terminate automatically after a fixed window; check `jcmd <pid> help JFR.start` for version-specific syntax. Recording files must be saved where the process/tool has access permissions.

### 6.3 Reading a Recording

Summarize the file:

```bash
jfr summary incident.jfr
```

Print specific events as text:

```bash
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.ExecutionSample incident.jfr
```

Java Mission Control (JMC) provides a GUI to inspect timelines, hot methods, allocations, GC pauses, thread activity, and lock contention. Event names and display capabilities can vary across JDK/JMC versions.

JFR excels at answering time-ordered questions: did CPU spike before or after a GC pause? Did thread contention coincide with a latency spike? Which classes were loaded during startup? Which method drove allocations? JFR does not automatically prove root cause; interpret events in the context of workload and application behavior.

## 7. Observing Native Memory and Class Loaders

The Java heap is only part of process memory. Metaspace, thread stacks, direct buffers, Code Cache, native libraries, and internal JVM structures can consume native memory.

### 7.1 Native Memory Tracking

HotSpot includes Native Memory Tracking (NMT) to track selected groups of JVM-managed native allocations. NMT must be enabled at JVM startup, for example:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

You can then request statistics:

```bash
jcmd <pid> VM.native_memory summary
```

NMT adds overhead and does not necessarily track every allocation made by external native libraries outside the JVM. If NMT was not enabled at startup, it cannot be fully enabled on an already-running process via a single `jcmd` command; plan for the next restart.

### 7.2 Monitoring Class Loaders

```bash
jcmd <pid> VM.classloader_stats
```

If class loader counts or class counts rise continuously across deployments/reloads, verify whether old loaders are still retained by threads, `ThreadLocal`, static caches, listeners, or context class loaders. Class unloading logs can provide additional evidence of reclaimed classes.

A class loader can only be reclaimed when no reference paths keep it alive and unload conditions are met. Thus, a plugin stopping request handling does not mean its classes are immediately unloaded.

## 8. Combining Evidence by Scenario

These tools are strongest when used together. The following table outlines investigation flows by symptom:

| Symptom | First Evidence | Next Evidence | What to Confirm |
|---|---|---|---|
| High CPU | OS per-thread CPU and thread dumps | JFR execution samples | Hot threads, repeating stacks, CPU-consuming methods. |
| Slow or hung requests | Multiple thread dumps | JFR lock/I/O/CPU events and application logs | Threads waiting on locks, I/O, exhausted pools, or deadlocks. |
| Long GC pauses | GC logs and safepoint logs | JFR GC events | Collector phase, pauses, allocation rate, and CPU load. |
| Heap growing over time | GC logs, `jstat`, histogram | Heap dump and dominator tree | Which objects live long, which reference paths retain them. |
| Metaspace growing | `VM.classloader_stats`, GC/class unload logs | NMT and heap dump | Whether class/loader counts grow; which loaders remain held. |
| Slow startup | Class-loading logs and JFR | Thread dumps, application logs | Class-loading time, I/O, static initialization, or startup tasks. |
| Rising native memory with stable heap | NMT summary | Inspect direct buffers/JNI and OS tools | Which native allocation category grows and whether NMT covers it. |

### 8.1 Example: Service with High CPU

1. Identify the exact PID via `jcmd -l`, then inspect version and command line.
2. Use OS tools to find threads consuming high CPU.
3. Capture three thread dumps spaced seconds apart via `jcmd <pid> Thread.print -l`.
4. Map TID to `nid` in dumps and inspect stack traces of hot threads.
5. Record JFR over a short window to review execution samples and hot methods.
6. Correlate with requests, load, and recent changes around the incident time.

If a single thread burns high CPU with a repeating stack in one method, inspect loops, algorithms, input data, and JIT optimization level. If CPU spreads across many threads, examine total load, worker count, contention, and excessive concurrent work generation.

### 8.2 Example: Post-GC Heap Continues Rising

1. Enable or fetch GC logs to establish heap levels after comparable collection cycles.
2. Use `jstat -gcutil` to track heap regions and collection frequency over time.
3. Capture class histograms at two points under comparable load to compare instance counts.
4. If the upward trend persists, capture a heap dump following proper procedure.
5. In MAT, examine the dominator tree and paths to GC roots to locate collections or objects retaining memory.
6. Cross-reference with lifecycles of caches, sessions, listeners, and business data.

Heap growth can be legitimate behavior while caches warm up or traffic increases. Evidence for a leak is stronger when objects no longer needed by business logic stay retained across many cycles and instance counts/retained heap continue climbing.

### 8.3 Example: Latency Spikes Coinciding with GC Pauses

1. Compare timestamps of slow requests against GC logs and safepoint logs.
2. Identify which pause aligns with the latency spike and which phase that pause belongs to.
3. Use JFR to inspect allocations, GC phases, CPU, and thread activity in the same window.
4. Check allocation rates, object survival rates, heap sizing, and collector configuration.
5. Consider altering heap/collector settings only after identifying the dominant cause and re-measuring under representative load.

If pauses do not align with slow requests, continue investigating lock contention, I/O, thread pools, or external dependencies. Temporal correlation is a clue; it does not automatically prove causation.

## 9. Repeatable Evidence-Collection Workflow

A comparable investigation needs consistent evidence-capture conventions:

1. Record hostname/container, PID, service, JDK version, command line, and start timestamp.
2. Record symptoms, load level, sample requests, and timeline markers from application logs.
3. Capture low-disruption snapshots: `VM.flags`, `VM.uptime`, `GC.heap_info`, class loader stats.
4. Gather the matching data types: thread dumps for thread state, GC logs/JFR for timelines, heap dumps for the object graph.
5. Name files with PID and timestamp, e.g., `thread-<pid>-2026-12-05T101500.txt`.
6. Document exact commands, JDK version, flags, recording duration, and any observed capture impact.
7. Compare multiple snapshots or multiple runs under comparable load before concluding.

Dump and recording files can contain sensitive data from process memory. Store them in access-controlled locations, enforce retention limits, and share only what incident responders require.

## 10. Choosing Tools by Question

| Question | Appropriate Tool | Kind of Evidence |
|---|---|---|
| Which JVM is running and with what flags? | `jcmd -l`, `VM.version`, `VM.command_line`, `VM.flags` | Process identity and configuration. |
| Where are threads running or waiting? | `Thread.print`, `jstack` | Stack traces and thread states. |
| Which threads consume CPU? | OS tools combined with `nid` in thread dumps; JFR | Per-thread CPU and execution samples. |
| Which classes have the most instances? | `GC.class_histogram` | Instance counts and shallow size by class. |
| Which objects retain the heap? | Heap dump and MAT/JMC | Object graph, dominators, retained sizes, paths to roots. |
| When does GC happen and how long are pauses? | Unified GC logs, `jstat`, JFR | Collection cycles and timeline. |
| How do CPU, allocations, locks, and GC interact? | JFR and JMC | Runtime events on a unified timeline. |
| Where is native memory growing? | NMT via `jcmd`, OS tools | Tracked native allocation statistics. |

You do not need to collect every kind of dump in every incident. Start from a specific question, choose the least disruptive evidence able to answer it, and expand when data points to the next area to inspect. The goal is connecting an observable phenomenon to the responsible runtime component: class loader, thread, JIT, heap, collector, or native memory.