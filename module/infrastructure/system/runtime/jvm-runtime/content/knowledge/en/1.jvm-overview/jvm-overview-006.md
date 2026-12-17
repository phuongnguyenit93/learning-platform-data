# Relationships Between the JVM, Processes, Threads, and System Resources

The JVM runs inside an operating system process and consumes resources allocated to that process by the OS. Inside the JVM reside the heap, class metadata areas, garbage collector, JIT compiler, and various runtime threads. Java applications also spawn threads, allocate objects, open files, establish network connections, and use native memory. Consequently, an application can hit CPU, memory, or OS resource bottlenecks even when the Java heap still has ample free space.

To explain a runtime issue accurately, you must inspect two levels simultaneously: **inside the JVM** and **the process from the OS perspective**. Heap dumps reveal much about Java objects; thread dumps reveal Java thread states; GC logs and Java Flight Recorder (JFR) capture runtime activity. OS tools supplement this with information on CPU, process memory, thread counts, and open handles.

## 1. Four Concepts to Distinguish

### Operating System Process

A process is a running program managed by the operating system. The OS assigns a process its own virtual address space, identifier (PID), access permissions, and resource allowances. Depending on the OS, a process may own or open resources such as:

- Virtual memory regions and resident physical memory pages.
- One or more operating system threads (OS threads).
- Open files, network sockets, pipes, and other handles.
- CPU scheduling time, security context, environment variables, and startup arguments.

A process's virtual address space establishes a protection boundary between processes. One process normally cannot arbitrarily read or write another process's memory. However, multiple processes can still share data via files, sockets, shared memory, or IPC mechanisms.

### JVM

The JVM (Java Virtual Machine) is the execution environment for Java bytecode. It manages class loading, linking, bytecode execution, JIT compilation, object allocation, garbage collection, synchronization, and interaction with native code.

In the typical invocation flow, the `java` command launches a process; the launcher's native code loads the JVM library and creates a JVM inside that process. The JVM uses memory regions and threads belonging to that process. The JVM is not a separate OS process running alongside the Java process.

This is the common model when running applications via `java`. Some native applications may embed a JVM through the JNI Invocation API; in that case, the host process is created by the native application and the JVM is initialized within that process. Implementation details and limits on the number of JVMs per process depend on the vendor.

### Thread

A thread is an independent unit of execution within a process. Threads in the same process typically share the address space, heap, program code, and process resources. Each thread has its own execution state and stack according to the applicable threading model.

The JVM has threads executing application code as well as internal threads. For example, GC threads perform garbage collection, JIT threads compile hot code, and signal handler or service threads handle other tasks. These internal threads also consume CPU, stack memory, and OS resources.

### System Resources

System resources are the capabilities and objects utilized by a process, including CPU, RAM, virtual memory, threads, storage devices, files, sockets, network bandwidth, and limits enforced by the OS or container.

A Java application may behave soundly at the logic level yet still be throttled by resources outside the JVM. For instance, exhausting file descriptors prevents opening new sockets; lacking native memory prevents the JVM from creating additional OS threads; low CPU quota increases request latency even while heap remains stable.

## 2. Relationship Between Process and JVM

In a standard launch, you can visualize the structure as follows:

~~~mermaid
flowchart TB
    OS["Operating System"]
    P["Java Process (PID)"]
    JVM["JVM Runtime"]
    APP["Java Application Code"]
    RT["JVM Services"]
    HEAP["Heap and Objects"]
    META["Class Metadata"]
    CODE["Code Cache and Runtime Structures"]
    T1["Application Threads"]
    T2["GC / JIT / Service Threads"]
    RES["Files, Sockets, CPU, RAM, and Handles"]
    OS --> P
    P --> JVM
    JVM --> APP
    JVM --> RT
    JVM --> HEAP
    JVM --> META
    JVM --> CODE
    JVM --> T1
    JVM --> T2
    P --> RES
    OS --> RES
~~~

This diagram shows logical relationships, not exact memory boundaries of every JVM. The JVM consumes process resources; the operating system is what schedules OS threads, maps virtual memory, manages open files, and enforces resource limits.

One PID normally represents one Java process when launched with `java`. That process's Java threads may show up as multiple thread IDs in OS monitoring tools. Running three service instances with three `java` commands typically creates three independent processes, each with its own heap, GC, and lifecycle.

This carries practical operational implications:

- Restarting one JVM process does not directly restart other Java processes.
- Heaps of separate JVMs are not automatically shared with one another.
- One process can terminate while other processes continue running.
- Multiple JVMs on the same host compete for CPU, RAM, native memory, disk, and network bandwidth.

## 3. How Does the JVM Organize Memory?

The JVM Specification describes runtime data areas functionally. Concrete physical layout depends on the implementation. In HotSpot, beyond the heap there are multiple native memory regions and internal structures.

| Region or component | Sharing scope | Purpose | Relation to process resources |
|---|---|---|---|
| Heap | Shared across threads | Stores Java objects and arrays | Usually the largest region managed by GC; contributes to process memory. |
| Method area / class metadata | Shared | Stores class structure, methods, runtime constant pool | In HotSpot, class metadata is stored primarily in Metaspace, which belongs to native memory. |
| Java stack of platform thread | Per thread | Stores method call frames, local variables, and call metadata | Usually paired with the OS thread's native stack; many threads increase native memory demand. |
| PC register | Per thread | Tracks the currently executing bytecode instruction position | Represents the thread's execution state inside the JVM. |
| Native method stack | Per thread when using native code | Supports native method calls | May involve stacks and memory used by native libraries. |
| Code cache | Shared within the JVM | Stores JIT-compiled machine code | Native memory; does not reside inside the Java heap. |
| Direct buffer / native allocation | Varies by object and library | Exchanges I/O data or interacts with native code | Can consume off-heap RAM and is subject to separate limits. |
| GC and runtime structures | Mostly shared | Tracks the heap, manages GC, compilation, and coordination | Consumes native memory and CPU. |

### Heap Is Not the Entire Memory of the JVM

The heap holds Java objects managed by the GC. The `-Xms` and `-Xmx` options configure initial and maximum heap size per the JVM. For example:

~~~bash
java -Xms512m -Xmx2g -jar service.jar
~~~

`-Xmx2g` sets the maximum heap cap around 2 GiB. That does not mean the process can use at most 2 GiB of RAM. The JVM also needs Metaspace, code cache, stacks, GC structures, direct buffers, library native memory, and other mapped regions.

Consequently, process memory usage (such as RSS on Linux or Working Set on Windows) can be substantially higher than live heap usage. Conversely, the heap may be reserved or committed by the JVM in implementation-specific ways; do not equate configured heap size, committed heap, used heap, and resident physical RAM of the process.

### Metaspace and Native Regions

In HotSpot starting from Java 8, class metadata is stored primarily in Metaspace using native memory. When an application loads large numbers of classes, repeatedly creates class loaders, or retains class loaders longer than expected, Metaspace can grow. A cap can be configured via `-XX:MaxMetaspaceSize`, though setting it too low can trigger `OutOfMemoryError: Metaspace`.

Code cache stores machine code generated by the JIT. Direct byte buffers, JNI libraries, TLS, drivers, native clients, and certain data-processing libraries can also allocate off-heap memory. These regions are not fully reflected in typical heap charts.

### Stacks and Thread Counts

Each platform thread normally has its own stack. The `-Xss` option adjusts stack size per platform thread depending on the JVM. If an application spawns too many platform threads, total stack memory demand and OS thread resources can rise sharply.

Virtual threads (standardized in Java 21) follow a different model: the JVM manages their state and stacks as stack chunks—typically stored on the heap—and schedules them onto a pool of platform threads called carrier threads. A virtual thread does not occupy a dedicated OS thread for its entire lifetime. Even so, they still consume memory, objects, and resources while running; blocking operations or native calls in certain cases can pin the carrier thread. Optimization details depend on the JDK version and workload type.

## 4. Java Threads and Operating System Threads

### Platform Threads

In mainstream modern JVMs, a platform thread typically maps one-to-one with an OS thread. When a platform thread executes Java code, the OS schedules that OS thread onto a CPU. If the thread blocks on I/O or waits on a lock, the OS thread may block or transition to a waiting state.

Creating many platform threads means asking the OS to create additional OS threads. This incurs thread creation overhead, stack allocation, kernel structures, and scheduling cost. Excessive thread counts can inflate memory consumption, context switching, and CPU contention.

### Virtual Threads

Virtual threads let an application create a large number of logical threads at lower cost than platform threads for I/O-waiting workloads. The JVM schedules virtual threads onto carrier platform threads. When a virtual thread waits on an operation where it can unmount from its carrier, the carrier is free to run another virtual thread.

Virtual threads do not make CPUs compute faster and do not manufacture extra CPU capacity. For compute-heavy workloads, CPU core count and CPU quota remain the limit. Virtual threads also do not eliminate limits on database connections, sockets, file descriptors, or downstream service capacities. Applications must still bound concurrency on finite-capacity resources.

### Java Thread States

Java defines thread states via `Thread.State`:

| State | Meaning |
|---|---|
| `NEW` | Thread object has been created, but `start()` has not been called yet. |
| `RUNNABLE` | Ready to run or currently executing in the JVM; not necessarily executing on a CPU at the exact moment of observation. |
| `BLOCKED` | Waiting to acquire an intrinsic lock / monitor to enter or resume a `synchronized` block. |
| `WAITING` | Waiting indefinitely for another thread or condition, e.g., `Object.wait()` without timeout or `Thread.join()` without timeout. |
| `TIMED_WAITING` | Waiting for a bounded period, e.g., `sleep()`, `wait(timeout)`, or `join(timeout)`. |
| `TERMINATED` | The `run()` method has finished executing. |

Java thread states are not a direct mirror of OS thread states. For instance, `RUNNABLE` can include threads actively executing as well as threads waiting on certain OS-level operations. When reading thread dumps, inspect stack traces, states, monitors, and inter-thread relationships together.

### Daemon and Non-Daemon Threads

Daemon threads perform background work; the presence of daemon threads does not keep the JVM alive once all non-daemon threads have terminated. Non-daemon threads typically execute the main application work. The JVM can initiate normal shutdown when no active non-daemon threads remain, unless the application invokes other termination mechanisms.

Do not mark all background threads as daemon threads just to work around shutdown issues. If a daemon thread is writing data or completing a transaction, the JVM may exit before that work finishes. Tasks that must be guaranteed to complete require an explicit shutdown and drain/await procedure.

## 5. Who Manages Which Resources?

The JVM and the OS cooperate but carry distinct responsibilities:

| Resource | JVM / Java application | Operating system |
|---|---|---|
| Java objects | Allocated on the heap; GC reclaims them when no longer reachable per reference rules | Allocates and maps physical/virtual memory for the process. |
| Platform threads | Java API creates, synchronizes, and coordinates threads at the JVM layer | Creates OS threads, schedules, context-switches, and manages native stacks. |
| Virtual threads | JVM creates and schedules onto carrier threads | Schedules carrier OS threads; does not directly schedule each virtual thread as an individual OS thread. |
| Files | Java API opens, reads, writes, and closes file handles | Checks permissions, grants handles/file descriptors, performs I/O. |
| Sockets | Java networking API creates and uses connections | Manages sockets, kernel buffers, ports, and network resources. |
| CPU | JIT optimizes code; GC and application consume CPU time | Schedules threads onto CPUs and enforces quotas/priorities. |
| Native memory | JVM and native libraries request memory regions | Allocates/maps memory pages and enforces process/container limits. |

GC manages the lifecycle of Java objects on the heap. GC does not replace intentionally closing files, sockets, database connections, locks, or native resources. A Java object may no longer be used in business logic while still holding a file descriptor or native resource until the application closes it or another cleanup mechanism runs.

### Closing Resources Deterministically

For resources implementing `AutoCloseable`, use try-with-resources:

~~~java
import java.io.BufferedReader;
import java.nio.file.Files;
import java.nio.file.Path;

public class ReadConfig {
    public static void main(String[] args) throws Exception {
        Path path = Path.of("config.properties");
        try (BufferedReader reader = Files.newBufferedReader(path)) {
            System.out.println(reader.readLine());
        }
    }
}
~~~

Upon leaving the `try` block, Java invokes `close()` even if the body throws an exception. This ties resource lifetime to a clear lexical scope. Apply the same principle to streams, sockets, JDBC connections, statements, channels, and closeable clients.

For thread pools or executors, manage shutdown, task completion waiting, and resource release via their APIs. For direct buffers or JNI resources, follow the library's release contract; do not rely on GC to determine when off-heap resources are reclaimed.

## 6. CPU: The JVM Executes, the OS Schedules

The JVM decides how to execute bytecode: interpreting, JIT-compiling, and optimizing code based on runtime behavior. However, the operating system decides which OS thread runs on a CPU, for how long, and on which core.

A Java process's CPU is consumed by multiple activities:

- Application business logic and libraries.
- GC, including concurrent phases and phases coordinating with application threads.
- The JIT compiler and runtime services.
- Serialization, encryption, compression, logging, and I/O processing.
- Busy loops, lock contention, or context switching caused by excessive threads.

When CPU usage is high, do not assume business code is the sole culprit. Continuous GC runs, heavy JIT compilation, polling loops, or threads contending on a lock can also drive CPU up.

### CPU Limits in Containers

In container environments, CPU may be restricted via quotas or cgroup settings. Having many physical cores on a host does not mean a container is allowed to consume that entire capacity. Modern JVMs can detect many container limits, though behavior depends on JDK version and configuration.

`Runtime.getRuntime().availableProcessors()` returns the number of processors visible as available to the JVM at the time of the call. Applications frequently use this value to size pools; check it inside the actual running container because the visible count can differ from the host machine.

If worker counts far exceed actual CPU capacity, CPU-bound tasks can contend and raise response latency. For I/O-bound workloads, concurrency can exceed core count, yet sockets, connection pools, and load on downstream services must still be bounded.

## 7. Process Memory, Heap, and Container Memory

When monitoring Java, distinguish at least four metrics:

1. **Heap used**: heap capacity currently occupied by objects.
2. **Heap committed**: heap capacity the JVM has committed for potential use.
3. **Native memory**: memory outside the heap, such as Metaspace, code cache, stacks, direct buffers, and native libraries.
4. **Process RSS / Working Set**: the portion of process memory currently resident in RAM as measured by the OS.

These metrics are not equal and are calculated differently. Certain shared or mapped regions may be accounted for differently across RSS, PSS, Working Set, and container counters. Thus, when comparing values, check the metric definitions of the tools you are using.

### Example: Stable Heap Yet Container Still Runs Out of Memory

Suppose a service runs with `-Xmx2g`. Post-GC heap charts hover steadily around 700 MiB, yet process memory keeps climbing until the container gets OOM-killed.

Possibilities to inspect include:

- Metaspace growing due to loading many classes or unreleased class loaders.
- Growing platform thread count; each thread needs a stack and kernel structures.
- Direct buffers or native libraries holding substantial off-heap memory.
- JNI or third-party libraries allocating native memory without releasing it.
- Memory-mapped files, I/O buffers, or native caches growing.
- Other processes or sidecars inside the same container sharing the memory limit.

In this situation, increasing `-Xmx` can make things worse because the heap may claim most of the remaining container limit. Cross-check heap, native memory, thread count, and container counters before changing configuration.

### JVM OOM vs. OS OOM

Common errors include:

| Symptom | Scope | Investigation direction |
|---|---|---|
| `OutOfMemoryError: Java heap space` | Java heap | Heap dump, retained objects, allocation rate, cache structures, and object lifecycle. |
| `OutOfMemoryError: Metaspace` | Class metadata in native memory | Loaded class count, class loaders, Metaspace limit. |
| `OutOfMemoryError: unable to create native thread` | OS threads or related native resources | Thread count, user/process/container limits, stack size, and native memory. |
| `OutOfMemoryError: Direct buffer memory` | Off-heap direct buffers | Direct buffer count and lifecycle, direct memory limit, NIO libraries. |
| Process killed by OS/container | Process or container memory limit | Kernel/container OOM events, RSS, memory limit, native memory, and co-located container processes. |

An OOM kill can terminate the process without producing a Java stack trace or heap dump. In containers, inspect exit codes, platform OOM events, and OS logs rather than searching only for `OutOfMemoryError` in application logs.

## 8. Measuring and Diagnosing from Both Sides

No single tool exposes every resource. Correlate JVM telemetry with OS metrics over the same time window.

### Checking Process and Resources on the OS

On Linux, common commands include:

~~~bash
# Find Java processes
ps -ef | grep '[j]ava'

# View CPU, RAM, and states of threads inside the process
top -H -p <pid>

# View process threads
ps -L -p <pid> -o pid,tid,stat,pcpu,comm

# View file descriptor limits and open descriptor count
ls /proc/<pid>/fd | wc -l
cat /proc/<pid>/limits
~~~

On Windows, you can use Task Manager or Process Explorer to check CPU, Working Set, thread count, and handle count of the process. PowerShell can assist with quick checks:

~~~powershell
Get-Process -Id <pid> | Select-Object Id, CPU, WorkingSet64, Threads, HandleCount
~~~

Tools and metric names differ across operating systems. When comparing against JVM metrics, record units, sampling timestamps, and PIDs to avoid matching metrics from the wrong process.

### Inspecting from the JVM with jcmd

`jcmd` is often a practical starting point for querying a running JVM:

~~~bash
# List JVMs visible to the tool
jcmd -l

# View command line and JVM flags
jcmd <pid> VM.command_line
jcmd <pid> VM.flags

# View heap info
jcmd <pid> GC.heap_info

# Capture thread dump
jcmd <pid> Thread.print
~~~

Diagnostic commands may require the same user or appropriate attach permissions. A severely hung JVM, restricted permissions, or an exited process may fail to respond. Save outputs with timestamps, PID, and JDK version.

### Tracking Native Memory

HotSpot provides Native Memory Tracking (NMT) to monitor several native memory categories managed by the JVM. NMT must be enabled at startup:

~~~bash
java -XX:NativeMemoryTracking=summary -jar service.jar
~~~

Then you can query it:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

The `detail` mode gives finer breakdown at potentially higher overhead. NMT does not track every allocation made by every native library; therefore, NMT totals do not necessarily equal total process RSS. It is an isolation evidence source to be cross-referenced with OS data and application libraries.

### GC Logs and Heap Dumps

GC logs reveal garbage collection activity, pause durations, pre/post-GC heap occupancy, and related events. On modern HotSpot, enable unified logging:

~~~bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar service.jar
~~~

A heap dump captures the Java object graph at a point in time. You can configure dump generation on heap OOM:

~~~bash
java -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=./dumps -jar service.jar
~~~

Or request a dump from a running process:

~~~bash
jcmd <pid> GC.heap_dump ./heap.hprof
~~~

Heap dumps help identify retained objects, reference paths, and structures occupying heap. They do not fully capture native memory, file descriptors, or total process memory. Dumps can be large, I/O-intensive, and pause the application; ensure sufficient disk space and restrict access permissions since dumps can contain sensitive application data.

### Thread Dumps and Java Flight Recorder

A thread dump records stack traces, thread states, and synchronization details at a point in time. Taking multiple thread dumps a few seconds apart helps distinguish a transient wait from a long-stuck thread, while spotting deadlocks or lock contention.

JFR records runtime events such as CPU sampling, allocations, GC, thread parking, monitor contention, I/O, and more depending on configuration. For example, you can run a short recording:

~~~bash
jcmd <pid> JFR.start name=runtime-check settings=profile duration=60s filename=runtime-check.jfr
~~~

Once finished, open the `.jfr` file in Java Mission Control (JMC) to examine events and timeline correlations. JFR is valuable when understanding where CPU is spent, which methods drive allocations, how GC behaves, and where threads spend time waiting. Recording overhead depends on event types and settings; pick duration, detail level, and storage path accordingly.

## 9. Combining Evidence to Find Root Causes

An investigation workflow can follow these steps:

1. Confirm the exact PID, incident timestamp, JDK version, container limits, and startup command line.
2. Check CPU, RSS/Working Set, thread count, handles/file descriptors, and OOM events from the OS.
3. Capture heap info, GC logs, thread dumps, and JVM flags for the same time window.
4. If the heap does not explain RAM consumption, enable or query NMT when feasible; inspect direct buffers and native libraries.
5. Use JFR to pinpoint relevant CPU, allocation, GC, locking, or I/O activity.
6. Correlate resource spikes with request load, connection counts, active tasks, and recent deployment changes.

Do not conclude "memory leak" solely because RSS rises. A process may retain committed memory for reuse, caches may warm up with load, or a native allocator may not immediately return freed pages to the OS. Inspect trends over time and identify which memory category is growing.

## 10. Example: A Service Creating Too Many Threads

Suppose a service spawns a platform thread per request. As traffic grows, thread count climbs continuously. Consequences can include:

- Stacks and OS thread structures consume substantial native memory.
- The OS spends significant time scheduling and context-switching.
- Many threads contend on the database connection pool or shared locks.
- The application may hit `unable to create native thread` or rising latency before heap ever nears `-Xmx`.

To investigate, compare OS thread counts over time against thread dumps. If thread count rises alongside waiting requests, locate where threads are created and inspect recurring stack traces. Check OS/container limits and connection pool settings. For suitable workloads, use bounded executors or virtual threads while still capping downstream resources such as database connections.

A bounded executor enforces backpressure instead of spawning unbounded threads. Virtual threads cut costs for many waiting tasks, yet do not replace load limits on databases, external APIs, or file descriptors.

## 11. Operational Principles to Remember

- **Each process has its own resource boundary.** The PID links JVM metrics with OS metrics.
- **The JVM uses both heap and native memory.** `-Xmx` is not the total RAM cap of the process.
- **Java threads and OS threads are related, though not always one-to-one.** Platform threads generally map one-to-one; virtual threads are scheduled by the JVM onto carrier threads.
- **The OS schedules CPU and manages handles.** The JVM can optimize code, yet cannot bypass CPU quotas or OS resource limits.
- **GC does not close off-heap resources on the application's behalf.** Close files, sockets, connections, and `AutoCloseable` resources deterministically.
- **Diagnostics require multiple sources of evidence.** Correlate GC logs, heap dumps, thread dumps, JFR, NMT, and OS metrics by identical PID and timestamps.

When a Java service slows down, runs out of memory, or fails to spawn new threads, identify which resource is exhausted and which component holds it. Correctly separating responsibilities among the application, JVM, and operating system is the foundation for explaining incidents and choosing effective remedies.
