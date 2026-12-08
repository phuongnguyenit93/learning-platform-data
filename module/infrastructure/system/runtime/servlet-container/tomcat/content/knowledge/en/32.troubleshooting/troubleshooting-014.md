# High CPU, Long GC Pauses, and Memory Leaks in Apache Tomcat

Apache Tomcat runs inside a JVM process. Therefore, when Tomcat responds slowly, CPU spikes, or process memory grows continuously, the cause may lie in application code, thread pool configuration, session management, Garbage Collector (GC) behavior, or JVM native resources.

These three symptoms often appear together yet require separate diagnosis:

- **High CPU** indicates that one or more threads are consuming significant processing time. Those threads may be executing application code, handling requests, performing GC, or spinning in a faulty loop.
- **Long GC pauses** indicate the JVM is spending excessive time collecting garbage or experiencing noticeable stop-the-world pauses. Causes include high object allocation rates, insufficient heap size, large live object sets, or memory leaks.
- **Memory leaks** occur when objects are no longer needed yet remain reachable, preventing GC from reclaiming them. Heap usage can keep climbing even after traffic drops.

This lesson aims to identify which resource is growing, gather evidence from the JVM and Tomcat, trace reference paths retaining objects, and verify improvements after remediation.

## 1. Understanding Memory Regions of a Tomcat Process

Not all memory reported by the operating system for a Java process belongs to the Java heap.

| Resource region | Typical contents | Signs of trouble |
|---|---|---|
| Java heap | Request objects, sessions, caches, collections, object-backed buffers | Post-GC heap continues rising; frequent Full GCs; potential `OutOfMemoryError: Java heap space` |
| Metaspace | Class and classloader metadata | Metaspace grows after every deploy/redeploy; potential `OutOfMemoryError: Metaspace` |
| Direct/native memory | `DirectByteBuffer`, TLS, native libraries, internal JVM structures | RSS rises while heap remains relatively steady; direct buffer or native allocation failures |
| Thread stacks | Per-Java-thread native stack | Excessive thread counts inflate native memory; failure to create new threads |
| Non-JVM memory | Page cache, shared libraries, OS-managed regions | RSS and container memory differ significantly from heap metrics |

Tomcat typically creates request threads through connectors or executors. Applications may also spawn schedulers, executors, and custom threads. Each thread reserves native stack space; therefore, raising `maxThreads` not only affects concurrency but also increases memory footprint and context-switching overhead.

GC manages only heap objects. GC does not automatically release live threads, file descriptors, sockets, unclosed connections, or native allocations. Thus, a flat heap does not guarantee the process has no memory growth.

## 2. Gathering Baseline Data Before Changing Configuration

Before restarting or changing `-Xmx`, record the incident timestamp, Java and Tomcat versions, load level, request rate, latency, error rate, session count, latest deployment, and recent config changes. Comparing healthy baselines against incident-time data prevents jumping to conclusions from a single snapshot.

Locate the Tomcat PID and inspect the running JVM:

~~~bash
jcmd -l
jcmd <PID> VM.version
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
~~~

On Linux, inspect process-level and per-thread CPU:

~~~bash
top -H -p <PID>
ps -L -p <PID> -o pid,tid,pcpu,stat,comm
free -h
~~~

On Windows, identify the Java process via PowerShell and run the matching `jcmd` commands:

~~~powershell
Get-CimInstance Win32_Process -Filter "name='java.exe'" |
  Select-Object ProcessId, CommandLine

jcmd -l
~~~

`jcmd` normally needs to run under the same OS user account as the JVM process. Use a JDK toolkit compatible with the running JVM and verify attach permissions if connection fails.

To observe heap and GC trends over time:

~~~bash
jstat -gcutil <PID> 5s 12
~~~

Typical columns show Eden, Survivor, Old Generation, and Metaspace utilization, Young GC and Full GC counts, and cumulative GC times. Exact column names and sets vary by JDK version. A multi-sample time series is far more informative than a single reading.

Do not record only the current heap percentage. Determine whether the heap grows fast or slowly, whether it drops after GC, whether Old Generation rises across collections, and whether growth correlates with requests or session counts.

## 3. Diagnosing High CPU

### 3.1. Identifying the CPU-Consuming Thread

When Java process CPU spikes, check which threads consume CPU. On Linux, `top -H -p <PID>` lists individual threads. Take the hot thread's TID, convert it to hexadecimal, and match it against the `nid` field in a thread dump.

~~~bash
printf '%x\n' <TID>
jcmd <PID> Thread.print -l > /tmp/tomcat-threads-1.txt
~~~

For example, if the TID converts to `2a7c`, search for `nid=0x2a7c` in the thread dump file. The stack trace there shows whether the thread is executing inside a servlet, filter, JSON library, JDBC driver, logger, or other code.

Capture roughly three thread dumps spaced 5 to 10 seconds apart during the incident. If the same thread repeatedly appears at the same stack location while CPU stays high, that is a strong signal. A `RUNNABLE` thread is not always consuming CPU; always corroborate with OS-level CPU stats.

Common causes include:

- Infinite loops or algorithms whose complexity spikes on large inputs.
- Pathological regular expressions or serializing/deserializing huge payloads.
- Heavy temporary object allocation forcing GC to work continuously.
- Excessive logging, expensive log formatting, or logging inside tight loops.
- Many requests contending on a shared lock, cache, or resource.
- Application code making synchronous external calls and spawning excessive threads or callbacks.
- GC threads consuming CPU due to allocation pressure or an oversized live object set.

If CPU is concentrated in GC threads, switch to analyzing GC logs. If CPU is concentrated in request threads, examine stack traces and profile application code before tuning GC parameters.

### 3.2. Using Java Flight Recorder to Find Hot Spots

Java Flight Recorder (JFR) captures CPU samples, stack traces, object allocations, lock contention, thread activity, and JVM events. On JDKs supporting JFR, capture a short profile during the incident:

~~~bash
jcmd <PID> JFR.start name=tomcat-cpu settings=profile duration=120s filename=/tmp/tomcat-cpu.jfr
~~~

Open the recording in Java Mission Control to inspect hot CPU methods, stack traces, allocation hot spots, lock contention, and GC timings. Choose a duration long enough to cover a representative workload cycle. Profiling introduces overhead, so weigh duration and load carefully in production.

JFR distinguishes methods genuinely burning CPU from methods that merely appear often in thread dumps. If a hot spot sits inside a third-party library, check the library version and call pattern before rewriting logic yourself.

### 3.3. Checking Thread Pools and Concurrency

In Tomcat, busy threads climbing near `maxThreads` can queue requests, raise latency, and push CPU higher due to excessive concurrent work. Blindly increasing `maxThreads` can worsen matters as more threads compete for CPU, heap, connection pools, and downstream services.

Check:

- Current thread count and busy thread count.
- Request volume, processing time, errors, and p95/p99 latency.
- JDBC and external service connection pools.
- Concurrent request count and payload sizes.
- Shared locks or synchronized blocks.

When CPU is already saturated, throttling concurrency, shedding load, or scaling out instances should be considered before raising thread counts on a single JVM.

## 4. Analyzing Long GC Pauses

### 4.1. Enabling GC Logs

On JDK 9 and later, unified logging records GC and safepoint events. You can configure this in `CATALINA_OPTS` inside `setenv.sh`:

~~~bash
CATALINA_OPTS="$CATALINA_OPTS -Xlog:gc*,safepoint:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20M"
~~~

Ensure the log directory exists, is writable, and has appropriate disk quotas. Verify syntax against your exact JDK version before deploying.

On JDK 8, a common configuration is:

~~~bash
CATALINA_OPTS="$CATALINA_OPTS -Xloggc:/var/log/tomcat/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+UseGCLogFileRotation -XX:NumberOfGCLogFiles=5 -XX:GCLogFileSize=20M"
~~~

Once enabled, observe under representative load. Do not draw conclusions from a single Full GC or a brief anomaly.

### 4.2. Reading Key Signals

When analyzing GC logs, focus on:

- **Young GC frequency:** frequent Young GCs can be normal if pauses are short and throughput is healthy. A sudden frequency spike suggests rising allocation rates.
- **Pause durations:** long pauses halt request processing for the duration. Correlate pause timestamps with request latency spikes and monitoring alerts.
- **Post-GC Old Generation:** if live-object occupancy keeps climbing after collections, inspect caches, sessions, queues, or retained references.
- **Full GC:** repeated Full GCs point to severe memory pressure, though you should inspect trigger reasons, heap size, and post-GC live set.
- **Allocation rate:** high allocation rates keep GC busy even without a leak—for instance, requests generating large numbers of short-lived objects.
- **Metaspace:** if Metaspace grows with each deployment, inspect web application classloaders and resources.
- **Safepoints:** some pauses stem from safepoint synchronization or other JVM operations. Inspect safepoint logs alongside GC logs to distinguish them.

Separate two distinct patterns. If heap grows under heavy load and drops sharply after GC, the application is likely allocating many temporary objects. If post-GC live heap climbs steadily across cycles, object retention or a memory leak is more probable.

### 4.3. Checking Heap Size and GC Collector

`-Xms` and `-Xmx` control initial and maximum heap size. Size them based on actual usage, instance density per host, container limits, and headroom needed for native memory, thread stacks, Metaspace, and the OS.

Avoid raising `-Xmx` simply because the heap frequently approaches capacity. With a leak, a larger heap only delays recurrence and can make Full GCs even longer. If the heap is genuinely undersized for valid load, increasing it can help, though allocation rates and pause times still require verification.

G1 GC is the common default on modern JDKs. `MaxGCPauseMillis` is a collector target, not a strict guarantee that every pause stays below that threshold. Tune G1 flags only after analyzing GC logs and understanding heap behavior. ZGC or other collectors can fit strict pause requirements, provided you evaluate JDK version, CPU overhead, memory headroom, and load behavior.

## 5. Identifying and Fixing Memory Leaks

### 5.1. Indicators

A strong indicator of a heap leak is post-GC live occupancy climbing over time in ways unexplained by traffic or request volume. High heap usage alone does not prove a leak: bounded caches, valid sessions, or data held for active business workflows can produce a large yet stable live set.

Correlate heap trends against active sessions, request rate, cache sizes, queue depths, thread counts, and deployment history. If heap jumps right after every deploy and never drops, inspect references holding the application classloader.

### 5.2. Common Retention Sources

| Source | How objects stay retained | Remediation |
|---|---|---|
| Static collections or caches | Global maps/lists accumulate entries unbounded | Enforce max size, TTL, and eviction policies; remove entries at end of lifecycle |
| `ThreadLocal` | Thread pools reuse worker threads so old values remain attached | Call `remove()` inside a `finally` block |
| `HttpSession` | Sessions never expire or store oversized objects | Audit session timeouts, active session counts, and stored attributes |
| Queues or executors | Producers enqueue work faster than consumers drain it | Bound queues, apply backpressure, and handle task rejections |
| Listeners or callbacks | Registered without corresponding unregistration | Deregister listeners when the component or webapp stops |
| Custom schedulers and threads | Threads keep running or retain the app's context classloader | Cancel tasks, shut down executors, and await termination on shutdown |
| JDBC and I/O | Unclosed connections, statements, result sets, or streams | Use `try-with-resources` and close resources within proper lifecycle |
| Web application redeploys | Leftover threads, `ThreadLocal`, drivers, or statics pin old `WebappClassLoader` | Stop app-created resources and release references on undeploy |
| Direct buffers | Native buffers still referenced or over-allocated | Manage buffer lifecycles and set appropriate direct-memory limits |

A classic `ThreadLocal` bug attaches per-request data to Tomcat worker threads without clearing it when the request finishes. Because worker threads are reused, data outlives the request and can even leak the classloader.

~~~java
try {
    requestContext.set(context);
    processRequest();
} finally {
    requestContext.remove();
}
~~~

Shut down application-created executors during application shutdown: call `shutdown()`, wait a bounded time for tasks to finish, then call `shutdownNow()` if necessary. Never leave background threads holding references to the classloader after Tomcat undeploys the app.

### 5.3. Using Class Histograms and Heap Dumps

A class histogram reports instance counts and estimated byte sizes per class:

~~~bash
jcmd <PID> GC.class_histogram
~~~

Capture histograms at different points under comparable load. If instances of a class grow continuously, trace which collection or object retains them. Histograms provide directional clues; they do not show full reference chains.

Heap dumps enable deeper analysis:

~~~bash
jcmd <PID> GC.heap_dump /secure-dump/tomcat-heap.hprof
~~~

Heap dumps can cause long pauses, consume substantial disk space, and spike disk I/O. Depending on the JDK and options, they may trigger a Full GC. Before running, inspect JVM guidance via `jcmd <PID> help GC.heap_dump`, check current load, free disk space, and file permissions. Heap dumps can contain sensitive application data, so store and share them strictly under security policy.

Open the HPROF file in Eclipse Memory Analyzer (MAT) or an equivalent tool, focusing on:

1. **Dominator Tree:** locate objects or collections retaining most of the heap.
2. **Retained Heap:** measure how much memory would be freed if an object became unreachable.
3. **Path to GC Roots:** trace reference chains from GC roots down to suspect objects.
4. **Leak Suspects:** use automated suspect hints to narrow scope, then verify via actual reference paths.
5. **Comparing heap dumps:** see which objects grew between two snapshots under similar load.

If RSS climbs while Java heap stays flat, a heap dump may miss the culprit. Inspect direct memory, thread stacks, and native allocations instead. If Native Memory Tracking was enabled at JVM startup (for example with `-XX:NativeMemoryTracking=summary`), summarize usage with:

~~~bash
jcmd <PID> VM.native_memory summary
~~~

NMT must be enabled at JVM launch and introduces overhead; weigh that cost before enabling it broadly on latency-sensitive systems.

### 5.4. Post-Redeploy Classloader Leaks

Each web application in Tomcat gets its own classloader. On undeploy or redeploy, an old classloader can only be collected if no live references to it remain elsewhere.

Common reference holders include:

- Application-created threads still running, especially those holding the webapp's context classloader.
- `ThreadLocal` entries on container threads holding objects loaded by the old classloader.
- JDBC drivers, logging handlers, MBeans, or listeners registered without unregistration.
- Static fields in shared libraries holding objects from the web application.
- Shutdown hooks or schedulers retaining application callbacks.

When stopping an application, explicitly close connection pools, shut down executors and schedulers, unregister app-registered listeners/MBeans/drivers, close I/O resources, and clear `ThreadLocal`s. Tomcat warnings about leftover threads or JDBC drivers on undeploy are signals to investigate—never merely suppress the warnings, as that leaves the underlying references intact.

## 6. Monitoring Tomcat via JMX and Metrics

JMX exposes connector, request processor, session manager, and component metrics. Commonly used MBeans include:

| MBean | Attributes to monitor | Meaning |
|---|---|---|
| `Catalina:type=ThreadPool,name="http-nio-8080"` | `currentThreadCount`, `currentThreadsBusy`, `maxThreads` | Current threads, busy threads, and max thread limit |
| `Catalina:type=GlobalRequestProcessor,name="http-nio-8080"` | `requestCount`, `errorCount`, `processingTime`, `maxTime` | Request volume, errors, and processing durations |
| `Catalina:type=Manager,context=/app,host=localhost` | `activeSessions`, `sessionCounter`, `expiredSessions`, `rejectedSessions` | Active, created, expired, and rejected sessions |

Exact MBean names vary by connector, host, context, and Tomcat version. Browse live MBeans in your target environment before configuring monitoring scrapers.

Combine JMX with application and OS metrics:

- Java process CPU and per-thread CPU.
- Used heap, post-GC heap, Metaspace, and RSS.
- Young GC counts, Full GC counts, total GC time, and pause durations.
- Request rate, throughput, p95/p99 latency, and error rate.
- Busy threads, total threads, and queue depth.
- Active session count and session payload size.
- Active and waiting JDBC pool connections.

Protect JMX as an administrative interface. Never expose remote JMX ports publicly; restrict allowed addresses, enforce authentication, and enable encryption per deployment policy. Collect only necessary attributes and keep management endpoints secured.

## 7. Practical Troubleshooting Workflow

Apply this sequence to a Tomcat instance showing high CPU, long GC pauses, or rising memory:

1. **Confirm scope:** check whether one instance or the whole cluster is affected, process CPU vs. host CPU, heap vs. RSS. Record timestamps and traffic levels.
2. **Capture configuration:** record JVM version, JVM flags, connector/executor configs, container limits, and deployment history.
3. **Collect thread dumps:** take three snapshots 5–10 seconds apart. For hot CPU threads, map TID to `nid` and inspect stack traces.
4. **Collect JFR on high CPU:** record a short profile under representative load to pinpoint hot methods, allocations, and lock contention.
5. **Analyze GC logs:** correlate pauses, GC frequency, allocation rates, and post-GC Old Generation occupancy.
6. **Inspect retained objects:** run a class histogram; if needed and operationally safe, capture a heap dump for dominator tree and GC root analysis.
7. **Inspect Tomcat resources:** check thread pools, sessions, executors, JDBC pools, listeners, and post-redeploy state.
8. **Fix the root cause:** bound caches/queues, fix `ThreadLocal` lifecycles, close resources, shut down background threads, or optimize allocation-heavy code.
9. **Verify under equivalent load:** re-measure CPU, GC pauses, post-GC heap, RSS, thread counts, sessions, p95/p99 latency, and error rates.

In severe production incidents, shedding load, draining an instance, or scaling out may be necessary to restore service. If you must restart, gather whatever safe diagnostics are feasible beforehand, because a restart erases heap state and active thread stacks. Restarting gives only temporary relief if the root cause remains.

## 8. Three Illustrative Scenarios

### Scenario A: CPU Near 100%, Steady Heap

A Tomcat instance hits high CPU while heap stays within a healthy band and GC pauses remain short. `top -H` shows a single request thread consuming CPU continuously. Three consecutive thread dumps show that thread stuck in the same regex-evaluation method.

The fix is to profile with JFR, inspect the input triggering catastrophic regex backtracking, and fix the expression or bound input sizes. Raising heap or switching GC collectors will not eliminate this CPU hotspot.

### Scenario B: Continuous GC and Climbing Old Generation

Traffic rises, Young GCs fire faster, and pause times climb. After every cycle, Old Generation retains more objects than before. A histogram reveals a cache map growing without bound.

The fix is to inspect cache keys, expiration policies, and entry counts over time. Enforce capacity limits or TTLs, and verify the cache does not hold finished-request objects. After remediation, post-GC heap should stabilize under the same load.

### Scenario C: Metaspace Grows After Every Redeploy

Heap changes little, yet Metaspace and classloader counts increase across deployments. Tomcat logs warn that an application-created thread is still running during undeploy.

The fix is to locate the app-started executor or scheduler, shut it down in lifecycle callbacks, unregister listeners, and clear `ThreadLocal`s. Across repeated redeploy cycles, classloader count and Metaspace should stabilize instead of climbing monotonically.

## 9. Mistakes to Avoid

- **Blindly raising `-Xmx`:** may postpone OOM but will not stop leaks, while shrinking memory left for native allocations and the OS.
- **Raising `maxThreads` when CPU is already saturated:** amplifies CPU contention, stack memory footprint, and pressure on databases or downstream services.
- **Switching GC collectors on a whim:** a different collector cannot fix an unbounded cache or runaway allocations.
- **Checking only current heap usage:** examine post-GC trends, Metaspace, direct/native memory, and RSS.
- **Restarting before gathering evidence:** destroys thread stacks and object graphs needed to diagnose the problem.
- **Taking unprepared heap dumps:** dumps can be huge, trigger long pauses, and contain sensitive data.
- **Treating redeploy warnings as harmless:** surviving threads or JDBC drivers pin classloaders and drive steady Metaspace growth across redeploys.

## 10. Operational Checklist

During troubleshooting, ensure you can answer these questions:

- Is high CPU occurring in the Java process, GC threads, or specific request threads?
- How are heap, Metaspace, direct memory, and RSS trending?
- Does post-GC heap climb steadily across cycles, or simply rise with load and drop back?
- Do GC pauses and total GC time correlate with request latency spikes?
- Is the thread pool exhausted or running excessive concurrency?
- Are active sessions, cache entries, queued items, or executor tasks growing?
- Are threads, `ThreadLocal`s, JDBC drivers, or listeners surviving undeploy/redeploy?
- Do you have thread dumps, GC logs, JFR, or heap dumps sufficient to verify the hypothesis?
- After the fix, do metrics stay stable under comparable load and across multiple redeploy cycles?

A solid diagnosis ties symptoms directly to concrete evidence: which thread burns CPU, which GC cycles pause requests, which objects dominate the heap, or which resources outlive application shutdown. With that link established, deciding what to adjust in application code, Tomcat config, or JVM flags becomes accurate and easy to verify.
