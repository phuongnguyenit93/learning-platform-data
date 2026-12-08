# JFR, `jcmd`, and JVM Diagnostic Data

Apache Tomcat is a servlet container running inside a JVM. When users report slow responses, unresponsiveness, or abnormally rising memory usage, checking Tomcat Connectors, logs, and HTTP health checks gives only part of the answer. **JVM-level** data is often needed to reveal where CPU is spent, whether GC causes long pauses, what resources threads wait on, and whether memory growth lies in heap or native memory.

**Java Flight Recorder (JFR)** captures timestamped events for trend and correlation analysis; **`jcmd`** sends diagnostic commands to a running JVM to query state, start JFR, take thread dumps, or inspect memory. A **JFR recording**, thread dump, GC log, and heap dump are distinct data artifacts with different costs and sensitivity levels. Collecting the right artifact helps diagnose Tomcat without causing extra production incidents.

This lesson focuses on modern JDKs such as Java 17/21 and Tomcat running on Linux, Windows, VMs, or containers. Command syntax and event lists can vary by JDK/JVM build; **always check `jcmd <PID> help` and environment policies before running commands in production**.

## 1. Distinguishing Tools from the Data They Produce

| Tool/source | Function | Typical output/data | Use case |
|---|---|---|---|
| `jcmd` | Sends diagnostic commands to a running JVM | Text output, thread dump, heap dump, JFR control | Fast isolation during an incident |
| Java Flight Recorder | Collects JVM and app events over time | `.jfr` file | CPU sampling, GC, allocations, blocking, and I/O |
| `jfr` CLI | Reads/inspects `.jfr` files on supporting JDKs | Summary, events, metadata | Quick inspection without a GUI |
| Java Mission Control (JMC) | GUI analyzer for JFR recordings | Timelines, flame graphs/call trees by function | Deep investigation and comparing recordings |
| GC unified logging | JVM writes GC activity logs | Text/log files | Analyzing pauses, heap occupancy, and GC cycles |
| Thread dump | Snapshot of thread stacks/states | Text | Thread starvation, deadlocks, DB waits |
| Heap dump | Snapshot of heap objects | Large `.hprof` file | Retained heap, suspected memory leaks |
| Native Memory Tracking (NMT) | Summarizes HotSpot-tracked memory | Text summary/diff | Separating heap, thread, class, code, GC memory |

**JFR is not a heap dump**, and `jcmd` is not a full real-time monitoring suite. Choose tools based on the question under investigation, capture overhead, and node risk.

## 2. Multiple Data Layers of a Tomcat Instance

~~~mermaid
flowchart TD
    A[Users: errors and latency] --> B[Proxy / Connector / Servlet]
    B --> C[Tomcat request worker and Executor]
    C --> D[JDBC / HTTP downstream / filesystem]
    C --> E[JVM: CPU / GC / threads / memory]
    E --> F[JFR timeline / event samples]
    E --> G[jcmd: Thread.print / heap info / NMT]
    B --> H[Access log / HTTP SLI / tracing]
    D --> I[DB pool / upstream metrics]
    F --> J[Correlate timelines, pinpoint bottleneck]
    G --> J
    H --> J
    I --> J
~~~

An HTTP request passes through multiple stages: waiting for a worker, running filters, borrowing a JDBC connection, running SQL, calling external APIs, and building the response. JVM events like GC pauses affect many concurrent requests at once; errors on a single endpoint may stem from SQL queries or business logic.

**Never use JFR as the sole source for verifying business correctness.** JFR can hold Java execution samples or socket I/O yet does not automatically know "order 123 succeeded." Supplement it with access logs, application metrics, traces, and dependency telemetry.

## 3. JVM Heap Is Only One Part of Process Memory

Tomcat/JVM memory spans multiple regions:

- **Java heap:** objects, arrays, collections, session state; governed by `-Xmx`.
- **Metaspace:** class/classloader metadata; can grow on redeploy classloader leaks.
- **Code cache:** JIT-compiled machine code.
- **Thread stacks:** stacks for worker threads and other threads.
- **Direct/native buffers:** e.g., NIO/direct buffers and native libraries.
- **GC, JVM runtime, and native allocations:** internal structures and memory mappings.
- **JFR buffers and recording files:** carry their own memory/disk footprint.
- **Container/OS memory:** RSS, page cache, cgroup limits, and other charges.

Thus:

~~~text
JVM -Xmx = 2 GiB
Process RSS = 2.8 GiB
Container memory limit = 3 GiB
~~~

does not automatically prove a Java heap leak. Analyze heap usage, metaspace, thread counts, direct memory, and native memory. A container can `OOMKill` the JVM while heap remains below `-Xmx` due to off-heap regions.

**RSS does not equal heap committed**, and NMT does not cover 100% of third-party or OS native allocations. Compare multiple sources rather than mechanically adding metrics.

## 4. When Should You Use JFR?

JFR shines when you want to observe **a sequence of events over an interval**:

1. Abnormal CPU growth after deployment.
2. Rising p95/p99 latency with unclear logs.
3. Rising GC pauses or allocation rates.
4. Worker threads waiting on monitors/locks or I/O.
5. Unusual exception spikes or class loading activity.
6. A traffic burst slowing the process before self-recovery.
7. Comparing two app versions or configs in an experiment.
8. Correlating CPU/GC/threads with traffic shift timestamps.

JFR is built for low-overhead event collection, yet **its cost is not zero**. Overhead depends on enabled events, sampling frequency, stack trace depth, allocation speed, recording duration, and I/O speed. `profile` settings or heavy custom events cost more than `default` settings.

Capture only on authorized systems and timeframes; enforce duration/size caps, protect output files, and measure overhead at start.

## 5. When Is JFR Not Enough?

| Situation | How does JFR help? | Additional data needed |
|---|---|---|
| Rising HTTP 503s | Thread/CPU/GC events | Access logs, LB 5xx, JDBC pool, app traces |
| Slow DB queries | Can show thread/I/O waits | DB slow queries/locks, SQL plans, pool borrow metrics |
| Multi-day heap leak | Allocation and GC trends | Authorized heap dump, retained paths, classloader refs |
| Rising native memory | Partial runtime events | NMT, RSS/cgroup, native allocator metrics |
| Deadlock | Blocking/monitor events | Multi-point thread dumps, `Thread.print -l` |
| Wrong Host/Context | Rarely explains directly | Tomcat deployment logs, route config, smoke tests |
| Expired TLS certificate at proxy | Not the right tool | Synthetic TLS probes, certificate inventory |
| Wrong data authorization | Does not validate business logic | App audit logs, authorization tests |

Never launch a long, verbose JFR recording just because you lack a clear question. Start from **symptoms and timestamps**, picking the lowest-cost artifact that can answer the question.

## 6. Preparation Before Running `jcmd`

`jcmd` ships with many JDK/HotSpot distributions. Sending commands to a JVM generally requires:

- Compatible JDK/JVM tools installed on the host or inside an authorized attach environment.
- OS permissions compatible with the target Java process (typically the same user).
- A running JVM with attach/diagnostic commands enabled.
- No blocking policies like `-XX:+DisableAttachMechanism` or OS/container restrictions.
- Access to the correct PID namespace inside containers.
- Sufficient disk/write permissions if the command writes files.

Lacking `jcmd` inside a minimal JRE-only container image does not mean the JVM is broken. Prepare an approved debug container or diagnostic procedure, verifying versions, permissions, and namespaces rather than assuming attach always works.

Some JVM implementations lack full HotSpot command parity; **check `help` from the target JVM before invoking commands**.

## 7. Identifying the Right Tomcat JVM/PID

On Linux:

~~~bash
jcmd -l
ps -eo pid,user,etime,args | grep '[j]ava'
~~~

`jcmd -l` lists visible JVMs in the current environment, yet may omit processes due to user, container namespace, or permissions. Never blindly pick the first line saying "java": hosts can run multiple Tomcats and Java apps.

To verify diagnostic command access:

~~~bash
jcmd <JAVA_PID> help
jcmd <JAVA_PID> VM.version
~~~

Replace `<JAVA_PID>` with the real PID. Run under an authorized account rather than escalating to `root` casually to bypass policy.

`VM.command_line` or `VM.system_properties` can expose JVM args/system properties **containing credentials**. Never save or share raw outputs in tickets/chats before reviewing and redacting sensitive data.

## 8. Identifying the Right JVM Inside a Container

A Tomcat Pod/Container may see the Java process as PID `1`, while the host assigns a different PID. Depending on environment and permissions:

~~~bash
# Run inside the container when the image includes JDK tools:
jcmd 1 VM.version

# Example PID check only; do not assume the JVM is always PID 1:
ps -ef
~~~

In Kubernetes, `kubectl exec` or ephemeral debug containers require RBAC and organizational approval. If Tomcat runs as an unprivileged user and lacks required temp directories for attach, commands may fail.

Never flip production `securityContext` to `privileged` or open `hostPID` namespaces just to grab JFR without formal approval. Distinguish an attach failure from a JVM crash.

When extracting recordings via `kubectl cp` or similar tools, treat files as internal data; store them securely and purge temp copies per retention rules.

## 9. Discovering Diagnostic Commands on the Live JVM

Before relying on guides from another version:

~~~bash
jcmd <JAVA_PID> help
jcmd <JAVA_PID> help JFR.start
jcmd <JAVA_PID> help JFR.dump
jcmd <JAVA_PID> help Thread.print
jcmd <JAVA_PID> help VM.native_memory
~~~

Commands differ by JDK/VM and runtime flags. Rely on `help` from the **running JVM** for parameter names, defaults, and prerequisites.

Never run intrusive commands like `GC.heap_dump` or `GC.run` just to explore the CLI. Some commands induce pauses, heavy CPU/disk I/O, or require higher operational approval.

## 10. What Settings Does a JFR Recording Have?

A recording can configure:

| Parameter | Meaning | Operational note |
|---|---|---|
| `name` | Identifier for the running recording | Used to check/dump/stop the exact recording |
| `settings` | Event profile name, e.g., `default` or `profile` | `profile` captures finer detail with higher overhead |
| `duration` | Auto-stop time limit | Prevents recordings running forever |
| `filename` | Output file path | Requires permissions and separate disk space |
| `maxsize` / `maxage` | Bounds on retained data where supported | Prevents runaway disk consumption |
| `disk` | Whether to write disk-backed chunks | Affects memory and I/O |
| `delay` | Wait time before starting | Helps align capture with scheduled events |

Features and defaults vary by JDK. Installations can supply custom `.jfc` settings, so "JFR is running" **does not guarantee every event you want is enabled**.

### `default` vs `profile`

- **`settings=default`**: targets lower overhead and general monitoring.
- **`settings=profile`**: enables more events or lower thresholds for detailed profiling.

Neither is universally superior. For general GC/CPU overview, `default` may suffice; for method sampling/allocations, consider `profile` over a short bounded window while monitoring overhead.

## 11. Starting a JFR Recording via `jcmd`

Example **only when authorized** on staging Tomcat or a production node per runbook:

~~~bash
jcmd <JAVA_PID> JFR.start \
    name=tomcat-incident \
    settings=profile \
    duration=120s \
    disk=true \
    maxsize=256m \
    filename=/secure/jfr/tomcat-incident.jfr
~~~

Meaning:

1. `JFR.start`: launches a recording on the target JVM.
2. `name`: clear identifier avoiding collisions with other recordings.
3. `settings=profile`: selects the profile event set; assess overhead first.
4. `duration=120s`: stops automatically after the specified interval.
5. `disk=true` and `maxsize`: enables disk buffering and bounds file growth per JDK support.
6. `filename`: output path in a directory **writable by the JVM**, with ample space and access protection.

`/secure/jfr` is merely an example; create directories via approved deployment tooling, ensure existence, and block public downloads. Never make directories world-writable.

**Never launch `profile` recordings across every node simultaneously during a cluster overload.** Pick one representative or canary node, check cost, and expand only if justified.

## 12. Checking, Dumping, and Stopping Recordings

Common commands:

~~~bash
# List active recordings.
jcmd <JAVA_PID> JFR.check

# Take a snapshot from a running recording.
jcmd <JAVA_PID> JFR.dump \
    name=tomcat-incident \
    filename=/secure/jfr/tomcat-snapshot.jfr

# Stop a named recording if still running.
jcmd <JAVA_PID> JFR.stop name=tomcat-incident
~~~

**Ordering matters:** a recording with `duration=120s` may already finish before you call `JFR.stop`, making stop irrelevant. If a recording had a `filename`, verify the finished file afterward.

`JFR.dump` snapshots data without waiting for completion, though it incurs I/O and extra disk space. Dumping repeatedly every few seconds adds noise without a clear hypothesis.

If the JVM faces I/O saturation or near-full disks, defer dumps or route output to a dedicated safe volume per policy to avoid worsening the incident.

## 13. Using the `jfr` CLI to Inspect Recording Files

Modern JDKs include the `jfr` tool to inspect `.jfr` files without launching a GUI.

~~~bash
jfr summary /secure/jfr/tomcat-incident.jfr
jfr metadata /secure/jfr/tomcat-incident.jfr
jfr print --events jdk.CPULoad,jdk.GarbageCollection \
    /secure/jfr/tomcat-incident.jfr
~~~

- `summary`: recording duration, event types, counts, and size.
- `metadata`: schema/event type definitions captured.
- `print`: prints selected events for quick inspection.

You can use `jfr print --json` on supporting JDKs for structured export, remembering JSON exports also carry sensitive diagnostic data; never expose them publicly in dashboards or chats.

**Missing events do not prove a phenomenon never happened.** Events might be disabled, thresholded out, skipped by sampling, outside the recording window, or unsupported on that JDK version.

## 14. What Is Java Mission Control Used For?

**Java Mission Control (JMC)** is a standalone GUI toolkit for inspecting and analyzing JFR recordings in supported environments. Typical workflow:

1. Retrieve the `.jfr` file via a secure transfer workflow.
2. Open the file in JMC on an authorized workstation.
3. Inspect the recording timespan, CPU load, GC, memory, threads, and I/O.
4. Inspect call trees/hot methods or allocation views if corresponding events exist.
5. Zoom into the timeframe matching latency/CPU anomalies.
6. Compare against baselines and external metrics/access logs.
7. Document hypotheses with evidence rather than relying on a single chart.

JMC **is not necessarily bundled with every JDK**, and UI tabs vary by release. Analyze strictly within organizational environments; never upload production Tomcat diagnostics to unapproved online services.

## 15. JFR Event Types Relevant to Tomcat

| Group | Example events on modern HotSpot/JDK | Question |
|---|---|---|
| CPU | `jdk.CPULoad`, `jdk.ExecutionSample` | Is CPU busy, and which methods are sampled? |
| GC | `jdk.GarbageCollection`, `jdk.GCHeapSummary`, GC pause events | Do GCs align with high-latency bursts? |
| Allocation | `jdk.ObjectAllocationInNewTLAB` and other alloc events per settings | Which code paths allocate heavily? |
| Lock/monitor | `jdk.JavaMonitorEnter`, `jdk.ThreadPark` | Where do threads block on monitors or park long? |
| Socket I/O | `jdk.SocketRead`, `jdk.SocketWrite` | Do slow socket reads/writes match error timestamps? |
| File I/O | `jdk.FileRead`, `jdk.FileWrite` | Are blocking file operations spiking? |
| Exceptions | Configured exception events | Is exception churn adding overhead? |
| JVM/class | Class loading, compilation, or safepoint events per JDK | Is redeploy/JIT/class loading abnormal? |

Exact event names, availability, default enablement, and thresholds change across releases. The names above are **examples to search for**, not guaranteed to exist in every recording.

JFR CPU samples provide a **statistical sample**, not exact method call counts. Socket events do not replace distributed tracing and cannot show every SQL query or HTTP endpoint automatically.

## 16. Correlating JFR with Tomcat Metrics

Example during 14:05–14:07:

~~~text
HTTP p99 latency         rose from 200 ms to 2.8 s
Tomcat busy threads      near max
JDBC pool active         30/30
JDBC borrow wait         rising
JFR CPU load             not high
JFR thread samples       many stacks waiting on pool/locks
DB lock waits            rising
~~~

Signals point toward **database or synchronization bottlenecks**, not CPU starvation. Raising `maxThreads` would only queue more threads on JDBC and increase p99.

Conversely:

~~~text
HTTP latency             rising
Tomcat busy threads      high
JFR CPU load             near 100% quota
JFR execution samples    concentrated in serialization/compression
JDBC pool                idle
~~~

This pattern suggests a CPU-bound workload. Focus on CPU profiling, code optimization, throttling heavy jobs, and checking CPU quotas—not enlarging the JDBC pool.

When aligning timelines, keep clocks and timezones consistent and watch for skew across nodes/proxies/databases. Convert JFR timestamps and access logs to a single time base.

## 17. Thread Dump: Thread State Snapshot

`jcmd Thread.print` is one of the first tools to reach for when Tomcat is still alive yet requests stall or crawl.

~~~bash
jcmd <JAVA_PID> Thread.print -l
~~~

Depending on JVM/JDK, `-l` prints extended lock details when supported. Output includes thread names, Java states, stack frames, and lock ownership.

Common patterns:

| State/stack | Possible meaning | Cross-check |
|---|---|---|
| `RUNNABLE` in parsing/compression code | CPU-heavy work, though sometimes native I/O | CPU samples, process CPU |
| `WAITING`/`TIMED_WAITING` at JDBC borrow | Thread waiting for a connection | Pool active/idle/waiters, DB |
| Waiting in `java.net` or HTTP client | Waiting on outbound network I/O | Upstream latency, socket timeouts |
| `BLOCKED` on monitor | Lock contention | Lock owner, monitor events, thread history |
| Thread idle at executor queue | Healthy idle worker | Busy workers and request queue |
| New thread names after each redeploy | Possible unstopped scheduler/executor | Context lifecycle, classloader leaks |

**Do not treat every `WAITING` thread as broken.** Pool threads normally sit in `WAITING` when idle.

To observe trends, capture a few approved snapshots rather than dumping continuously. On JVMs with thousands of threads, thread dumps carry cost and expose internal details: control frequency, file size, and storage.

## 18. Deadlock vs Lock Contention: Clear Distinction

**Deadlock** occurs when threads hold resources and wait on one another in an unbreakable cycle. **Lock contention** occurs when many threads wait for the same lock while the owner still makes progress and finishes.

Conceptual example:

~~~text
Thread A:
  owns lock OrderCache
  waits for lock PaymentLedger

Thread B:
  owns lock PaymentLedger
  waits for lock OrderCache
~~~

Thread dumps pinpoint lock owners and involved threads. Some JVMs detect Java-level deadlocks in `Thread.print`; not every wait cycle is detected automatically, such as database row-lock deadlocks or distributed deadlocks.

Use JFR monitor/park events to see **contention duration/frequency over time** when enabled. Combine thread dumps, DB lock metrics, and app traces.

Never alter `maxThreads` to fix a deadlock; more threads just create more waiters and complicate triage.

## 19. `GC.heap_info`: Quick Heap Overview

~~~bash
jcmd <JAVA_PID> GC.heap_info
~~~

This reports heap info as supported by the active collector/JDK. It is a status check, **not a heap dump**.

Right questions to ask:

- Is the JVM running near heap capacity?
- How are collector regions/generations reported?
- Should we correlate with GC logs or JFR heap summaries?

For instance, a sawtooth heap curve where GC clears short-lived allocations is completely normal. **Heap used rising over one minute does not prove a memory leak.**

Investigating leaks requires checking **post-GC trends over time**, allocation rate, GC pressure, and retained objects. A high heap max with low RSS can also be normal depending on reserved vs committed memory.

## 20. `GC.class_histogram`: Object Class Statistics

~~~bash
jcmd <JAVA_PID> GC.class_histogram
~~~

A histogram lists instance counts and shallow sizes by class. Useful when suspecting floods of `byte[]`, `String`, session objects, or classloader-related objects.

However:

- It shows only a **snapshot** without explaining what retains references.
- Shallow size does not equal retained size of an object graph.
- Some execution modes trigger a safepoint/GC pause or heavy CPU on large heaps.
- Large object counts may be legitimate given cache/request volumes.
- Running it repeatedly in production adds strain.

A histogram never replaces a heap dump and retained-reference analysis when hunting a real leak.

**Before running**, check `jcmd <PID> help GC.class_histogram`, authorized windows, heap size, and performance impact.

## 21. Heap Dump: Deep Data at High Cost

When you need **retained objects and reference paths**, a heap dump may be required:

~~~bash
jcmd <JAVA_PID> GC.heap_dump /secure/dumps/tomcat-heap.hprof
~~~

This is a **high-impact operation**, strictly for approved maintenance/incident windows. A heap dump can:

- Trigger a stop-the-world pause or GC depending on JVM/options.
- Write a massive file approaching live heap size.
- Saturate disk I/O and push containers toward storage/memory caps.
- Expose sensitive data: session state, tokens, SQL strings, user data, cached payloads.

Never trigger it solely because "Tomcat uses a lot of memory." Check heap/GC metrics and JFR first, confirm a leak hypothesis, verify disk budget, and establish an approved offline transfer/analysis plan.

**Never upload heap dumps to unapproved online analyzers.** Use tools like Eclipse Memory Analyzer (MAT) in controlled environments with retention and access restrictions.

## 22. Native Memory Tracking (NMT): Beyond the Java Heap

`VM.native_memory` breaks down several HotSpot-tracked native memory categories. It differs from a heap dump and excludes OS or third-party native library allocations.

NMT usually must be enabled at JVM startup, e.g.:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Apply this via Tomcat's approved JVM options mechanism and **restart** per procedure. Do not assume `jcmd` can turn NMT on in a JVM launched with tracking disabled.

Once enabled:

~~~bash
jcmd <JAVA_PID> VM.native_memory summary scale=MB
~~~

Reported categories often include Java Heap, Class, Thread, Code, GC, Compiler, and Internal depending on JVM version.

**NMT has overhead.** `detail` mode tracks finer data and costs more than `summary`. Weigh long-term production costs and avoid enabling `detail` across all nodes casually.

## 23. NMT Baselines and Time Diffs

To spot which native region grows during an incident, compare two checkpoints on an NMT-enabled JVM:

~~~bash
# Take a baseline at a chosen moment.
jcmd <JAVA_PID> VM.native_memory baseline

# After a load interval or redeploy:
jcmd <JAVA_PID> VM.native_memory summary.diff scale=MB
~~~

Workflow:

- Set a baseline at a sensible steady state.
- Wait across the target investigation window.
- Compare increases/decreases by memory category.
- Cross-check RSS/cgroup memory, heap, and thread counts.
- If `Thread` climbs sharply, check pools/thread leaks.
- If `Class`/Metaspace climbs after redeploy, inspect classloader lifecycles.
- If `Java Heap` climbs, inspect GC and retained objects.

**A positive diff does not automatically confirm a leak**: it can reflect JVM warm-up, JIT compilation, designed caches, or user growth. NMT cannot replace native profilers/allocator tools when growth occurs outside HotSpot-tracked regions.

## 24. Tomcat Classloader Leaks on Redeploy

Tomcat maintains multiple classloader layers: Common, webapp classloaders, and app/library loaders. When redeploying a WAR, the old version's classloader should become eligible for reclamation once strong references vanish.

References that can pin an old classloader:

- App-created threads not stopped in `ServletContextListener.contextDestroyed`.
- `ThreadLocal`s holding objects loaded by the webapp classloader.
- Unstopped `Scheduler`/`ExecutorService` instances.
- Static registries/global singletons living in long-lived parent classloaders.
- Uncleaned JDBC drivers or library registrations.
- Listeners, MBeans, or library callbacks holding references to webapp classes.

Observed signs:

~~~text
Deploy v1 -> heap/metaspace stable
Redeploy v2 -> class count/metaspace grows
Redeploy v3 -> keeps growing
Redeploy v4 -> old classloaders remain retained
~~~

JFR, GC/classloading metrics, NMT `Class` category, and heap dumps assist investigation, yet **you must prove the reference chain** before declaring a leak. Tomcat logs memory-leak warnings in some cases; read both logs and application lifecycles carefully.

Do not take rising class counts right after deployment as proof of a leak, as class loading and JIT may still be warming up.

## 25. Direct Buffers and Native Memory Pressure

NIO Connectors, network libraries, compression, and Java components can use direct/native buffers. An app can have spare heap while RSS or container memory continues climbing.

Pattern:

~~~text
Heap usage:       1.2 GiB / 2.0 GiB Xmx
RSS:              3.4 GiB
Container limit:  3.5 GiB
GC pauses:        normal
Risk:             cgroup OOMKill from non-heap/native
~~~

Investigation:

1. Confirm memory limits and `OOMKilled`/system logs.
2. Compare heap used/committed, metaspace, code cache, and thread counts.
3. Inspect direct buffer pool metrics if exposed by JVM/monitoring.
4. Inspect NMT summary/diff if enabled at startup.
5. Inspect JNI/native libraries, driver buffers, and mappings.
6. Never raise `-Xmx` when a container is nearly full without reserving non-heap headroom.

`MaxDirectMemorySize` and similar flags are version/implementation-dependent; avoid tuning them blindly for RSS growth before identifying which allocation grows.

## 26. GC Logs and JFR: How They Complement Each Other

JFR records GC events over time, while unified GC logging captures granular collector behavior when configured.

Example JVM option on modern HotSpot JDKs:

~~~text
-Xlog:gc*,safepoint:file=/secure/logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20m
~~~

This is a **JVM startup option** example, not a standalone shell command; exact syntax varies by JDK. Ensure directories exist, the JVM can write to them, and disk holds rotated logs.

When the app slows down:

- JFR: spot GC pause events aligning with p99 spikes.
- GC log: inspect collector actions, pause lengths, heap occupancy.
- OS metrics: check CPU throttling and RSS/cgroup pressure.
- Tomcat metrics: check busy threads and throughput.
- App traces: check whether requests waited on databases or GC.

GC logs and JFR never automatically prove all latency comes from GC. A 3-second request coinciding with a 20 ms GC pause mostly waited on I/O or locks.

## 27. Reading CPU Sample Events Properly

CPU method profiling in JFR relies on **sampling**. Seeing a package frequently in stack samples suggests CPU consumption there, yet always interpret in context:

- Do samples cover the exact incident window?
- Is CPU genuinely high, or are threads mostly blocked?
- Is the sampled method the root hotspot or just a common caller?
- Do JIT inlining or native frames affect stack interpretation?
- Were sampling rates and event thresholds adequate?
- Did recording settings include `jdk.ExecutionSample` or equivalent events?

If an app runs a CPU-bound loop:

~~~java
for (Item item : items) {
    String encoded = expensiveTransform(item);
    // Runs repeatedly per HTTP request.
}
~~~

JFR CPU samples can flag `expensiveTransform` as an optimization candidate. Yet never promise "throughput will double" before benchmarking after optimizing.

When latency comes mainly from JDBC waits, CPU samples may look **quiet** at the wait site because waiting burns little CPU; inspect thread/park/socket events, thread dumps, and DB metrics instead.

## 28. Custom JFR Events for Application Code

JFR lets applications emit custom events via the `jdk.jfr` API when you want visibility into domain operations unknown to the JVM, such as "order processing":

~~~java
package com.example.observability;

import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

@Name("com.example.shop.OrderProcessing")
@Label("Order processing")
@Category({"Application", "Shop"})
public final class OrderProcessingEvent extends Event {

    @Label("Operation")
    public String operation;

    @Label("Outcome")
    public String outcome;
}
~~~

Usage inside a service (illustrative snippet):

~~~java
OrderProcessingEvent event = new OrderProcessingEvent();
event.operation = "create-order";
event.begin();
try {
    processOrder();
    event.outcome = "success";
} catch (RuntimeException e) {
    event.outcome = "error";
    throw e;
} finally {
    event.end();
    if (event.shouldCommit()) {
        event.commit();
    }
}
~~~

Never record emails, session IDs, raw order payloads, Authorization headers, access tokens, or tenant secrets in custom events. For correlation, use non-sensitive identifiers with explicit retention policies.

Custom events are not automatically enabled or collected in every recording; verify settings and enablement. Avoid emitting extreme volumes or keeping full stack traces on ultra-high-rate requests without measuring overhead.

## 29. Continuous Recording with Rolling Retention

In production where unpredicted incidents must be captured, you can run a bounded low-overhead rolling JFR recording:

~~~bash
jcmd <JAVA_PID> JFR.start \
    name=tomcat-window \
    settings=default \
    disk=true \
    maxage=30m \
    maxsize=512m
~~~

Depending on the JDK version, the recording retains a recent rolling window bounded by `maxage`/`maxsize`. When an incident happens:

~~~bash
jcmd <JAVA_PID> JFR.check
jcmd <JAVA_PID> JFR.dump \
    name=tomcat-window \
    filename=/secure/jfr/tomcat-window-incident.jfr
~~~

Because this recording lacks a `duration`, establish **an owner, retention rules, stop procedures, and disk monitoring**. Never run continuous `profile` settings or high-cardinality custom events long-term without measuring overhead and storage.

If organizational policy forbids continuous recordings, use on-demand mode strictly inside incident windows.

## 30. Runbook for Diagnosing a Slow Tomcat

**Scenario:** p99 latency climbs, proxy reports 502/504s, Tomcat process remains alive.

**Sequence:**

1. Identify timeframe, affected instances, and recent deploy/config changes.
2. Check per-route HTTP error rates/latencies, Connector busy threads, and health checks.
3. Inspect CPU, RSS memory, GC pauses, JDBC pool, and DB/downstream latency.
4. Locate the exact Tomcat JVM PID and run `jcmd <PID> help` to confirm access/commands.
5. If short-term CPU/GC/locks are suspected, capture a bounded `settings=profile` JFR recording.
6. If many workers look hung, take a few controlled thread dumps.
7. If a native/heap leak is suspected, read `GC.heap_info` and NMT (if enabled).
8. **Only** capture a heap dump with an approved retained-object hypothesis and sufficient disk.
9. Correlate the JFR timeline with logs/metrics/traces and DB events.
10. Remediate the verified bottleneck: SQL/locks, pool waits, GC pressure, CPU hotspot, or classloader leak.
11. Verify post-fix p95/p99, error rate, heap/GC, and saturation.
12. Store diagnostic artifacts securely tagged with the incident ID and purge per retention policy.

**Do not restart before collecting evidence** unless urgent safety/availability risks demand immediate recovery. Restarting wipes states needed to reproduce leaks/hung stacks. Still, protecting users comes first: if forced to restart, grab minimal quick evidence first and follow the runbook.

## 31. Case Study: High CPU After a WAR Upgrade

**Facts:**

~~~text
Version:                 shop-v42 -> shop-v43
HTTP p99:                250 ms -> 1.8 s
CPU on affected node:    90-100%
JDBC pool wait:          low
GC pauses:               normal
JFR execution samples:   concentrated in JSON serialization
~~~

**Hypothesis:** the new version increases per-request CPU cost by serializing larger data or altered DTO graphs.

**Verification:**

1. Compare endpoint/payload mix between v42 and v43.
2. Inspect JFR CPU samples under matched load and CPU quotas.
3. Use profiler/JFR to isolate hotspot code paths.
4. Check object allocations and GC during serialization.
5. Reproduce in staging with non-sensitive data.
6. Test serialization optimizations or controlled rollback.
7. Re-measure RPS/p99/CPU afterward.

Do not assume "Tomcat `maxThreads` is too low" just because `currentThreadsBusy` is high; adding threads can worsen CPU contention.

## 32. Case Study: Low CPU Yet Request Timeouts

**Facts:**

~~~text
Tomcat worker threads:  busy near cap
CPU:                    20-30%
JDBC connections:       active at max
DB slow queries:        rising
JFR thread/park:        heavy waits in DB pool
HTTP p99:               spiking sharply
~~~

**Hypothesis:** request workers block waiting on connections/SQL; database saturation propagates up to the HTTP layer.

**Verification and remediation:**

1. Measure JDBC borrow waits, connection hold times, and pool timeouts.
2. Inspect DB query/transaction/lock waits.
3. Check whether `Connection`s are held across external API calls.
4. Inspect thread states across multiple timestamped thread dumps.
5. Optimize SQL/transactions and release connections promptly.
6. Adjust pool max only within cluster-wide DB capacity.
7. Apply concurrency/admission control and retry backoffs.

JFR helps align timelines, yet **JFR does not automatically know individual SQL queries** unless app/drivers emit corresponding telemetry. Dedicated DB tracing and metrics remain necessary.

## 33. Case Study: Metaspace Growing After Redeployments

**Facts:**

~~~text
Tomcat instance:        same JVM across multiple redeploys
Heap after GC:          relatively stable
Metaspace usage:        growing per release
Loaded classes:         climbing steadily
Tomcat logs:            warnings about uncleaned threads/background resources
~~~

**Hypothesis:** old application code or libraries retain references to the webapp classloader post-redeploy.

**Investigation steps:**

1. Log redeploy timestamps alongside metaspace/class count trends.
2. Inspect thread names, MBeans, schedulers, and JDBC driver lifecycles.
3. Align GC/class unloading events with JFR/GC metrics.
4. Inspect NMT `Class` category if NMT is enabled, rather than relying solely on RSS.
5. If reference paths are needed, consider a heap dump per incident policy.
6. Fix lifecycle cleanup (`ServletContextListener` or framework hooks).
7. Run multiple redeploy cycles in staging and monitor post-GC metaspace.

Never raise `MaxMetaspaceSize` merely to mask a leak without investigation; the JVM will simply climb to the higher cap.

## 34. When Commands Fail: Troubleshooting Tooling Errors

| Symptom | Common possibilities | What to check |
|---|---|---|
| `jcmd: command not found` | Image only has JRE or wrong `PATH` | JDK tools, image manifest, `PATH` |
| `Could not attach to process` | Mismatched OS user/namespace, attach blocked | PID, permissions, security policy |
| Tomcat missing from `jcmd -l` | PID namespace or user visibility | `ps`, container PID mapping |
| `Unknown diagnostic command` | Unsupported by JVM/version | `jcmd <PID> help` |
| `JFR.start` cannot write file | Missing directory or permission/disk issue | Mounts, disk quota, JVM user |
| Expected JFR events missing | Disabled in settings, high threshold/sampling | `jfr summary`, metadata, settings |
| `VM.native_memory` disabled | NMT not enabled at startup | JVM startup flags and restart plan |
| `GC.heap_dump` very slow | Large heap, GC/safepoint, disk I/O | Maintenance window, disk headroom |
| JFR file too huge | Overly verbose events/long retention | `maxsize`, `duration`, `settings` |
| JFR lacks incident data | Wrong node/window or recording stopped | Node ID, clocks, duration, event summary |
| JVM died before dump | Crash/OOMKill | GC/crash logs, container logs, system metrics |
| JMC GUI fails to open file | Version/tool mismatch or truncated file | JDK/JMC compatibility, file integrity |

Never weaken production security—disabling SELinux, bypassing RBAC, or running privileged containers—just to make `jcmd` succeed. Establish an approved, permission-controlled debugging workflow.

## 35. Diagnostic Data Can Contain Sensitive Information

JFR files, heap dumps, thread dumps, and command outputs can expose internal data:

- Class/method/package names, hostnames/IPs/ports, file paths.
- Thread names, exception messages, stack frames.
- Strings or objects holding sessions/tokens/passwords in heap dumps.
- JVM system properties, environment variables, command-line flags.
- Application data written into custom JFR events.
- Network topologies or service interaction histories.

Therefore:

1. Allow only authorized personnel to collect diagnostic files.
2. Use dedicated directories with least-privilege filesystem permissions.
3. Transfer files via encrypted, approved channels.
4. Never upload to public paste sites or "online heap analyzers."
5. Never attach raw files to broad issue trackers without review.
6. Label files with incident ID, timestamp, node, and JDK/Tomcat versions **without secrets**.
7. Enforce retention limits and delete per policy when finished.
8. If sharing is needed, apply verified redaction/anonymization, especially on dumps.
9. Never leave verbose debugging enabled indefinitely just for convenience.
10. Audit access controls on copies, snapshots, backups, and CI artifacts.

A `.jfr` file exposes raw object values far less directly than a heap dump, yet **is still not automatically harmless or public**. Custom events can contain anything the app writes into them.

## 36. Staging Practice: Comparing CPU, GC, and Blocking

**Environment:** Tomcat on JDK 17/21 in staging with a demo app exposing three isolated endpoints: CPU-intensive calculation, controlled-delay JDBC query, and a normal baseline endpoint. Never use production data or stress shared systems without authorization.

### Step A — Baseline

1. Verify Tomcat PID and `jcmd` permissions.
2. Record JDK/Tomcat versions and CPU/memory limits.
3. Observe CPU, GC, busy threads, and HTTP p95/p99 at low load.
4. Capture a brief `default` JFR recording on baseline.
5. Run `jfr summary` to inspect recorded event types.

### Step B — Test CPU-Intensive Load

1. Ramp load on the CPU endpoint within lab limits.
2. Capture a short `profile` JFR with explicit `duration` and `maxsize`.
3. Inspect CPU load and execution samples.
4. Check p95/p99, process CPU, and container throttling.
5. Optimize code or cap concurrency; re-measure.

### Step C — Test Blocking Load

1. Use a lab `DataSource` with few connections and a simulated slow query.
2. Ramp concurrency in a controlled way.
3. Capture a thread dump; find workers waiting on the JDBC pool.
4. Read pool borrow metrics, slow query logs, and JFR blocking events.
5. Shorten hold times or apply admission control; re-measure.

### Step D — Test Heap/Native Trends

1. Safely increase object allocations in the lab.
2. Watch post-GC heap, GC pauses, and RSS.
3. If NMT was enabled at startup, take a baseline/summary diff.
4. Skip heap dumps unless the exercise requires retained-object analysis with ample disk/permissions.
5. Stop recordings, inspect, and purge artifacts per policy.

### Deliverable Summary

An experiment report should include a table with workload, timeframe, RPS, p95/p99, CPU, GC pauses, busy threads, JDBC waits, JFR evidence, hypothesis, change, and outcome. Separate **measured facts** from **inferences**.

## 37. Production Checklist for JFR and `jcmd`

- [ ] Verified exact Tomcat JVM PID, OS user, and container namespace.
- [ ] Checked `jcmd <PID> help` for the exact running JDK/version.
- [ ] Distinguished `jcmd`/JFR/`jfr` CLI/JMC/GC logs/thread dumps/heap dumps.
- [ ] Understood `Xmx` does not equal RSS due to non-heap/native memory.
- [ ] Recorded baseline HTTP SLIs, busy threads, GC, CPU, and JDBC pool before JFR.
- [ ] Captured JFR aligned with symptoms using bounded `duration`/`maxsize` and sensible `settings`.
- [ ] Provisioned a private JFR directory with minimal permissions and sufficient space.
- [ ] Avoided leaving verbose `profile`/custom events running long-term without overhead evaluation.
- [ ] Verified `JFR.check`, `JFR.dump`, and `jfr summary` afterward.
- [ ] Remembered absent events do not prove an issue did not occur.
- [ ] For CPU, paired JFR execution samples with process CPU and request metrics.
- [ ] For blocking, paired thread dumps with pool metrics, DB waits, and traces.
- [ ] For GC/heap, paired JFR GC events with GC logs and heap trends.
- [ ] For native memory, remembered NMT requires startup flags and misses external allocators.
- [ ] Never ran production heap dumps/histograms without approval and disk budgets.
- [ ] Did not automatically call "rising Metaspace" a classloader leak without tracing references.
- [ ] Checked thread, executor, driver, MBean, and `ThreadLocal` cleanup on redeploy.
- [ ] Did not open JMX/attach ports or escalate privileges merely to collect diagnostics.
- [ ] Applied classification, access control, encryption, and retention to JFR/dump files.
- [ ] Kept secrets/PII out of custom JFR events and avoided exposing raw command outputs.
- [ ] Maintained a runbook for quick minimal capture before restarts, with emergency recovery steps.
- [ ] Verified post-fix p95/p99, error rates, CPU, heap/GC, and saturation.
- [ ] Recorded **observations**, **hypotheses**, and **verifying evidence** cleanly.

**Conclusion:** `jcmd` lets you query state and invoke diagnostics on a running Tomcat JVM; **JFR** records timelines of CPU, GC, allocations, thread/lock waits, and I/O over time. Yet a JFR recording does not replace heap dumps, NMT, access logs, database metrics, or tracing. An effective workflow is **identify symptom → pick least intrusive tool → collect within safe bounds → correlate multiple sources → verify hypothesis → protect diagnostic data**. This approach resolves Tomcat memory and performance incidents without introducing new production risks.
