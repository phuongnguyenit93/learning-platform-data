# Heap Dumps and Analyzing Objects Retaining Memory

An application running on Apache Tomcat can climb in memory usage over many hours or multiple redeployments. Sometimes a cache is simply doing its job; other times a `Map` retains too many entries, an `HttpSession` holds huge objects, a scheduled thread stays alive after the webapp stops, or an old WAR's classloader remains referenced by a longer-lived component. Increasing `-Xmx` may postpone failure, yet it does nothing to explain **which objects occupy memory and why the garbage collector cannot reclaim them**.

A **heap dump** is a snapshot of the Java heap's object graph at a moment in time. Analyzing a heap dump answers three questions: (1) which object types occupy the most memory, (2) what holds references keeping them reachable, and (3) whether growth across operational/redeployment cycles is a leak or legitimate live data.

This lesson belongs to the **Memory and JVM** chapter in the module covering Apache Tomcat architecture and operations for Java web applications. Content focuses on JDK 17/21 and Tomcat 10.1 in production contexts: distinguishing heap from native memory, safely taking dumps via `jcmd` or on `OutOfMemoryError`, reading histograms, retained sizes, dominator trees, and Paths to GC Roots in Eclipse Memory Analyzer (MAT), spotting typical Servlet/Session/classloader leaks, securing sensitive dump contents, fixing bugs, and validating across multiple reload/redeploy cycles.

> **Principle:** Do not declare a leak merely because heap grows or you see one large object. You must prove an **unnecessary live reference**, identify the **GC root/owner** retaining it, explain why the intended lifecycle failed to release it, and verify after the fix. Heap dumps contain sensitive data; capturing, copying, and storing them must be treated like handling production data.

## 1. Where Do Heap Dumps Fit in the JVM Memory Picture?

A Tomcat process uses several kinds of memory:

| Area | Contents | Directly visible in HPROF heap dump? |
|---|---|---|
| **Java heap** | Object instances, arrays, Java data payloads | **Yes**, as a snapshot |
| **Metaspace** | Metadata of JVM-loaded classes | **Not full Metaspace size**; heap can reveal related objects/classloaders |
| **Thread stacks** | Native stacks and execution frames | **Does not measure total stack bytes**; some thread roots/references appear |
| **Direct/native buffers** | Native memory of direct `ByteBuffer`s | Heap shows wrappers/owners, yet **excludes full native payloads** |
| **JIT code cache** | Compiled native machine code | No |
| **JNI/native libraries** | Allocations outside the Java heap | No |
| **Mapped files/kernel socket buffers** | OS mappings and buffers | No |
| **Process RSS** | Sum of resident pages across many regions | Cannot be derived accurately from a heap dump |

For example, if a dashboard reports container RSS = 3 GiB while post-GC heap used is only 1 GiB, you cannot claim "the remaining 2 GiB is leaked Java objects." Check Metaspace, thread stacks, direct buffers, code cache, native allocations, memory mappings, and environment accounting.

### 1.1. Diagnostic Path

~~~mermaid
flowchart TD
    A["Memory rising or OOM"] --> B{"Where is it growing?"}
    B -->|Post-GC heap used rising| C["Heap histogram / dump / MAT"]
    B -->|Metaspace/classes rising| D["Classloaders, class unloading, NMT"]
    B -->|RSS rising, heap stable| E["Native memory, direct buffers, threads, NMT"]
    B -->|Only a spike under load| F["Check caches, traffic, GC, and allocation rate"]
    C --> G["Dominators + Path to GC Roots"]
    G --> H["Identify owner/lifecycle retaining object"]
    H --> I["Fix and re-measure across cycles"]
~~~

A heap dump is a powerful tool, **not the answer to every form of memory pressure**.

## 2. Distinguishing Memory Leaks, Valid Retention, and Temporary Spikes

A Java memory leak is not necessarily failing to call `free()`; it is usually **objects whose intended lifecycle has ended yet remain reachable from GC Roots**, preventing the garbage collector from reclaiming them.

Scenarios:

- **Leak:** A static registry in the common classloader holds a Servlet instance from an old Context after redeployment.
- **Leak:** A WAR-created executor thread stays alive, keeping its `Runnable` and old `WebappClassLoader` alive.
- **Leak:** A `ThreadLocal` on a long-lived worker holds a value referencing an old request context/session.
- **Valid retention:** A bounded cache is full and actively serving the application.
- **Valid retention:** Active sessions remain alive within their configured lifetime.
- **Temporary growth:** During traffic peaks, in-flight requests create objects; once load subsides and GC runs, usage returns to baseline.
- **Allocation pressure:** Objects are allocated/die rapidly; GC throughput is busy without long-term retention growth.

### 2.1. Reading the Heap "Sawtooth"

~~~text
Heap used
  ^
  |         /|         /|         /|
  |        / |        / |        / |
  |    /| /  |   /|  /  |   /|  /  |
  |___/ |/   |__/ |_/   |__/ |_/   |____> time
        GC         GC         GC
~~~

A GC sawtooth is normal. What matters is the **post-GC baseline** across intervals of comparable workload.

~~~text
If post-GC baseline:
  t0 = 450 MiB
  t1 = 480 MiB
  t2 = 470 MiB
  t3 = 460 MiB
=> normal fluctuation, insufficient evidence of a leak.

If across 10 redeploys, baseline climbs ~80 MiB each time
and old-version classloaders stay reachable:
=> suspect lifecycle retention; prove with heap graph.
~~~

Never rush to conclusions from one heap screenshot without knowing GC timing, startup/warm-up state, or active session counts.

## 3. From Symptoms to Hypotheses

| Symptom | Possible cause groups | Priority tools |
|---|---|---|
| `java.lang.OutOfMemoryError: Java heap space` | Heap overloaded, huge object graph, leak, or sizing | Heap metrics, histogram, heap dump/MAT |
| `GC overhead limit exceeded` | GC spending excessive time reclaiming too little | GC logs, heap histogram/dump, allocation profiling |
| `OutOfMemoryError: Metaspace` | Many classes/classloaders, config, or classloader retention | Class loading metrics, heap dump for loaders, NMT |
| `OutOfMemoryError: Direct buffer memory` | Direct buffers and native resources | Buffer pool metrics, NMT, wrapper ownership |
| Container `OOMKilled` without Java OOME | RSS hit cgroup limit before JVM could dump | Container events, RSS, NMT, memory flags |
| Metaspace climbs after every redeploy | Old `WebappClassLoader` still reachable or slow unloading | Tomcat lifecycle logs, MAT, classloader stats |
| Memory grows with request count | Unbounded session/cache/collection growth | Histogram delta, dominator tree, metrics |
| RSS climbs while post-GC heap is flat | Native/thread/direct/mmap | NMT, process/thread/OS metrics |

**Do not equate OOME type with root cause.** `Java heap space` may stem from a valid burst with `-Xmx` too low; `Metaspace` may come from legitimate plugin class growth; always prove unexpected retention.

### 3.1. Crucial Timeline Markers

Record immediately:

- Timestamp when memory started climbing and recent app version changes.
- Traffic/RPS, active sessions, request concurrency, queue depth.
- JVM heap committed/used after GC and GC pauses/frequency.
- Loaded/unloaded class counts, Metaspace used/committed.
- Tomcat Context versions and reload/redeploy timestamps.
- DB pool, thread count, executors, scheduled jobs.
- Container limits and rollout mechanics (temporary surge pods).
- Corresponding 5xx/timeout/GC/OOM events.

Without these timestamps, a heap dump might show a huge object without explaining why it exists.

## 4. What Does an HPROF Heap Dump Contain and Omit?

A standard HotSpot heap dump is an HPROF file, typically ending in `.hprof`. It describes objects, classes, arrays, references, and certain GC root info at capture time.

You can use it to:

- Count instances by class/package.
- Inspect **shallow heap** of each object.
- Inspect **retained heap** and dominator hierarchies.
- Trace reference chains from GC roots to objects.
- Read Java `String`s, collections, `byte[]`, `char[]`, and field values (when present).
- Locate live old `WebappClassLoader`s.
- Compare object counts/bytes between two snapshots under controlled conditions.

Do not use it to:

- Measure total RSS or native memory accurately.
- Determine **allocation chronological order** without supplementary data.
- Prove an object is a leak solely from a large shallow size.
- Know what code a Java thread executed over the previous hour.
- Determine DB/socket state solely from Java wrapper objects.
- Replace GC logs, JFR, thread dumps, or OS metrics.

### 4.1. Taking a Dump Can Impact the Application

Creating a heap dump can trigger a **stop-the-world pause**, consume CPU, I/O, and disk, and possibly trigger a GC depending on options/JDK. Dumping a large heap can time out requests and fill filesystems.

Never take repeated dumps across all production nodes without approval and a capacity plan. Prefer canary/staging or a drained node whenever possible.

## 5. Safe Preparation Before Capturing a Heap Dump

Pre-capture checklist:

1. State a clear reason: "After each `/orders` redeploy, baseline heap and Metaspace grow; suspect old classloader."
2. Select **one instance** and an appropriate capture window.
3. Obtain approval per operations/incident procedures.
4. Verify the PID of the right Tomcat JVM to avoid mixing Java processes.
5. Check JDK tools (`jcmd`), attach permissions, and compatibility.
6. Ensure the destination directory has free space equal to or exceeding actual heap usage, plus safety margin.
7. Ensure the dump directory is not publicly exposed via webapps, reverse proxies, object storage URLs, or uncontrolled backups.
8. Set appropriate file permissions and ownership, with an encryption/transfer plan.
9. Check cgroup/ephemeral storage/container overlay limits.
10. Define abort criteria if latency/CPU/disk degrade severely.
11. Snapshot metrics and request rate to interpret the capture properly.
12. Agree on retention deadline and who is authorized to open the dump.

### 5.1. Never Dump Into `webapps`

Avoid:

~~~text
$CATALINA_BASE/webapps/heap.hprof
$CATALINA_BASE/webapps/ROOT/heap.hprof
/public/downloads/tomcat-heap.hprof
~~~

If the web server accidentally serves that file, outsiders can download data residing in JVM memory. Always write to a secured path outside the webroot.

### 5.2. File Size Does Not Equal `-Xmx`

`-Xmx` sets max heap, not necessarily used heap at capture time. HPROF size depends on the object graph, dump mode, and format/implementation. Never assume a fixed rule like "a heap dump always equals `-Xmx`" when planning disk budgets.

## 6. Identifying the Tomcat PID

On an authorized Linux host/container, you can run:

~~~bash
# List Java processes visible in the same JDK environment.
jcmd -l

# Or check system-managed processes/services.
ps -ef | grep '[o]rg.apache.catalina.startup.Bootstrap'
~~~

Example:

~~~text
21874 org.apache.catalina.startup.Bootstrap start
~~~

Confirm the PID against service/container identity, command line, release metadata, or process namespace; never pick the first PID just because it says "java."

### 6.1. Required Permissions

`jcmd` uses the Attach mechanism. It usually must run under a user compatible with the target process and in a JDK/runtime allowing attach. If a minimal container runtime holds only a JRE without `jcmd`, use an approved diagnostic workflow (such as an authorized debug container sharing the PID namespace) rather than turning on public remote JMX.

Some hardened configurations block attach. If denied, record the blocker and follow an approved alternative instead of running JVMs as root just to take dumps.

## 7. Capturing a Dump with `jcmd`

Basic command on a HotSpot JDK:

~~~bash
# Use the verified PID.
PID=21874

# Directory must exist and be readable only by operators.
OUT="/secure-diagnostics/tomcat-$(date -u +%Y%m%dT%H%M%SZ).hprof"

jcmd "$PID" GC.heap_dump "$OUT"
~~~

This writes a file containing full object information. On common JDKs, `GC.heap_dump` may request a full GC before dumping by default; anticipate pauses and understand how the collector decides which objects remain.

### 7.1. The `-all` Option

Some HotSpot builds support:

~~~bash
jcmd "$PID" GC.heap_dump -all /secure-diagnostics/tomcat-all.hprof
~~~

`-all` includes unreachable objects awaiting collection and usually skips a full GC beforehand. **Do not use `-all` to compare live-object retention unless you distinguish unreachable garbage.**

Verify options on the exact running JDK:

~~~bash
jcmd "$PID" help GC.heap_dump
~~~

Options such as compression or parallel dump vary by JDK version. Never copy flags from a newer JDK onto an older runtime without checking `help`.

### 7.2. Recording Filename and Metadata

Example record:

~~~text
incident_id: INC-2401
service: orders-api
tomcat_context: /orders
version: 2.4.0
jdk: 17
node: tomcat-prod-02
capture_time_utc: 2026-11-28T15:00:00Z
heap_used_before/after_gc: measured values
in_flight_requests: measured value
file: /secure-diagnostics/tomcat-....hprof
retention_until: YYYY-MM-DD
owner: on-call SRE
~~~

All values are illustrative. Never paste passwords, tokens, raw dumps, or public download URLs into tickets.

### 7.3. Dump Missing or Failing

Check:

- Attach permissions and PID.
- Target path existence and free space.
- Disk quotas/inodes/ephemeral storage.
- Whether the JVM is stopping, killed, or unresponsive.
- Container filesystem namespace (the file may sit inside the container, not the host).
- `jcmd` error output.
- Whether the JVM vendor/version supports that command.

Even when the command reports success, confirm the file is complete and opens cleanly in an analyzer before discarding other evidence.

## 8. Heap Dumps on `OutOfMemoryError`

You can configure the JVM at startup:

~~~bash
# Example JVM flags; dump directory must be prepared beforehand.
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/secure-diagnostics
~~~

Set these via Tomcat's environment-managed JVM options (systemd, container image/startup scripts), not by editing files outside your scope.

### 8.1. Notes

- OOME happens when resources are already exhausted; dumping can fail due to disk/OS/VM limits or process termination.
- A container `OOMKilled` by cgroup **does not necessarily throw `java.lang.OutOfMemoryError`** inside the JVM; the flag does not guarantee a dump.
- Some off-heap OOMEs require NMT/metaspace/direct-buffer diagnostics; HPROF may not tell the whole story.
- Automatic dumps can hold customer data, tokens, passwords, and sessions at crash time.
- Dump paths need quotas/retention so they never fill volumes holding WARs or OS files.
- Post-OOME, an application may be in an unsafe state to keep serving traffic; operations needs a separate restart/recovery policy.

### 8.2. Do Not Wait for a Crash When Steady Growth Is Proven

If post-GC heap climbs across deployments while headroom remains, consider a controlled dump prior to OOME. A near-crash dump shows huge object counts, yet the event itself can overload the node and cause the dump to fail.

## 9. Lighter Tools Before Taking a Full Dump

Before generating a massive file, you can run:

~~~bash
jcmd "$PID" GC.heap_info

# Histogram: lists instance counts and shallow bytes by class.
# Still can cause pauses; avoid frequent runs.
jcmd "$PID" GC.class_histogram
~~~

Some JVM/JDKs support `-all` to include unreachable objects:

~~~bash
jcmd "$PID" GC.class_histogram -all
~~~

Always cross-check `jcmd "$PID" help GC.class_histogram` against your runtime.

Example histogram:

~~~text
num    #instances       #bytes  class name
  1      2500000     80000000  [B
  2       600000     19200000  java.lang.String
  3       400000     12800000  java.util.HashMap$Node
  4         1200      9200000  com.example.orders.CachedReport
~~~

Numbers are purely illustrative. Class `[B` is `byte[]`, which does not tell you whether it backs response buffers, JWTs, or file caches. You need **reference owners** from a heap dump to tell.

### 9.1. A Histogram Does Not Show GC Roots

A million `String`s might belong to a valid cache, transient requests, or a leak. Histograms tell you **what**, not **why retained**.

### 9.2. When to Use JFR?

Java Flight Recorder (JFR) is useful for:

- Allocation rates and allocation hotspots.
- GC pauses/heap pressure.
- Thread scheduling, I/O, and stack traces.
- Observing symptoms over time.

A heap dump gives the object graph at **one instant**; JFR shows progression over time. Both tools complement one another—do not force one tool to replace all others.

## 10. Opening HPROF in Eclipse Memory Analyzer (MAT)

Eclipse MAT is a popular heap dump analyzer. Workflow:

1. Transfer the dump from the production node over an encrypted channel into an authorized analysis environment.
2. Secure file permissions and ensure the analysis host has adequate RAM/disk.
3. Open the `.hprof` file in a MAT version compatible with the dump format.
4. Wait for parsing/indexing; multi-GB dumps require extra disk and MAT heap.
5. Start with Overview, Histogram, and Leak Suspects Report.
6. Switch to Dominator Tree to locate objects retaining the largest heap shares.
7. Run Path to GC Roots to uncover specific reference chains.
8. Correlate with Context lifecycles, load profiles, and additional dumps.
9. Document findings using redacted reference paths without exporting sensitive object fields.

### 10.1. MAT Can Require Considerable RAM

Analyzing a large heap dump can consume substantially more RAM than the dump file size, depending on object count, references, indexes, and reports. Never open a huge dump casually on an 8 GiB laptop and assume the file is corrupt when MAT runs out of memory.

Configure `-Xmx` for MAT separately on the analysis workstation; never alter Tomcat's `-Xmx` to solve analysis-tool limits.

### 10.2. Avoid Running MAT on Production Nodes

Parsing dumps consumes heavy CPU/RAM/I/O; securely transfer files to a dedicated analysis host instead. Avoid competing for resources with live request-serving Tomcat processes.

## 11. Shallow Heap and Retained Heap

These are the two foundational concepts when reading MAT.

- **Shallow heap:** bytes occupied by the object itself, excluding objects it references.
- **Retained heap:** Java heap space that would be freed **if that object became unreachable** and all objects exclusively kept alive by it also became unreachable, per the analyzer's graph model.

Example:

~~~text
CacheManager object
  shallow = 64 bytes

CacheManager
  -> HashMap
      -> 100,000 CachedReport
          -> byte[]/String payloads

Retained heap of CacheManager can be huge
if no other independent live reference path reaches those payloads.
~~~

### 11.1. Illustrative Table

| Object | Shallow | Retained | Interpretation |
|---|---:|---:|---|
| `CacheManager` | 64 B | 380 MiB | Tiny object owning a huge graph |
| `byte[10000000]` | ~10 MiB | ~10 MiB | Large array accounts for nearly all itself |
| `HttpSession` | a few hundred bytes | 6 MiB | Session holds business objects |
| `WebappClassLoader` | small object size | possibly hundreds of MiB | Can retain related class/runtime object graphs |
| `String` | a few dozen bytes | varies by data/reference paths | Do not infer payload size from object header alone |

All figures are illustrative. Shallow heap depends on compressed oops, alignment, JDK, and object layout. Retained size is a **graph analysis metric**, not an amount of native memory immediately returned to the OS.

### 11.2. Do Not Arbitrarily Sum Individual Retained Sizes

Objects can co-retain or share other objects. Total retained heap of an arbitrary set of nodes does not necessarily equal the sum of their individual retained sizes; MAT uses the dominator structure for clean interpretation.

## 12. Dominator Tree: Who Actually Holds Memory?

In the graph of objects reachable from GC roots, object A **dominates** object B if every valid path from a root to B passes through A. The Dominator Tree highlights the "owning branches" keeping large object groups alive.

~~~mermaid
flowchart TD
    R["GC Roots"] --> S["Long-lived registry"]
    S --> M["CacheManager"]
    M --> H["HashMap"]
    H --> V["CachedReport instances"]
    V --> B["Large byte[] payloads"]
    R --> O["Other independent owner"]
    O --> X["Shared object"]
    M --> X
~~~

In this example, `CacheManager` dominates `CachedReport` instances not referenced elsewhere. However, `Shared object` is also reachable via `Other independent owner`, so it is not exclusively retained by `CacheManager`.

### 12.1. How to Read in MAT

1. Open Dominator Tree and sort by **Retained Heap**.
2. Expand branches occupying major percentages.
3. Spot structures: `HashMap`, `ArrayList`, queues, object arrays, session maps, cache nodes.
4. Identify domain/application objects and owning classloaders.
5. Inspect GC root/reference paths.
6. Ask whether retention remains valid given lifecycle and workload.
7. Form hypotheses at the code owner: missing cache invalidation, unremoved registry entry, unshut-down executor, etc.

**A large retained size is not automatically a bug.** A properly bounded in-memory index or cache can legitimately dominate the heap.

## 13. Paths to GC Roots: Explaining Why Objects Are Not Reclaimed

Suppose an instance of `com.example.orders.ReportCache` from an old WAR is kept alive by a static registry in a shared library:

~~~text
GC Root: static field of class loaded by CommonClassLoader
  -> com.company.platform.Registry.entries
  -> java.util.concurrent.ConcurrentHashMap
  -> com.example.orders.ReportCache (WAR v1)
  -> byte[] cache data
  -> WebappClassLoader v1 still has reachable objects
~~~

Removing the entry from `Registry.entries` cleanly when Context stops lets the reference graph be freed and makes classloader v1 eligible for unloading on GC.

### 13.1. Common GC Root Types

- Static fields of live classes.
- Thread objects and stack/local/`ThreadLocal` references.
- JVM/system classes, JNI global references.
- Parent classloader/shared registries.
- MBean/management registries.
- Shutdown hooks or listener registries living in the JVM.
- Scheduler queues or background consumers.
- Thread Context ClassLoader (TCCL).

Exact displayed paths vary by JVM and analyzer. Not every displayed root is the "business owner"; trace along the path to the place your application can fix.

### 13.2. What Does "Exclude weak/soft/phantom references" Mean?

MAT offers an option when finding Paths to GC Roots to exclude weak reference types in certain analyses. This helps isolate **strong retention paths** instead of mistaking objects only referenced weakly for leaks.

However:

- Weak references do not guarantee instant reclamation before GC runs.
- Soft references follow distinct collection policies and are not reliable cache eviction strategies for every workload.
- An object can still have multiple reference paths; inspect remaining strong paths.
- Never exclude all reference types and then declare an object definitely GC'd.

## 14. Comparing Multiple Snapshots to Spot Abnormal Growth

A single snapshot cannot tell when objects appeared. To detect growth, capture two or three dumps under **comparable conditions**:

~~~text
T0: after warm-up, steady load, before redeploy
T1: after 3 redeploy cycles, traffic/sessions back to baseline
T2: after 3 more redeploy cycles, similar workload
~~~

### 14.1. Histogram Delta

Suppose:

| Class | T0 instances | T1 | T2 | Notes |
|---|---:|---:|---:|---|
| `com.example.orders.CacheEntry` | 20,000 | 60,000 | 100,000 | Growing per cycle; find owner |
| `java.lang.String` | 120,000 | 150,000 | 140,000 | Fluctuating; unclear leak |
| `org.apache.catalina.loader.ParallelWebappClassLoader` | 1 | 4 | 7 | Suspect old Contexts retained; verify runtime/parallel deployment |
| `javax.sql.DataSource` implementation | 1 | 4 | 7 | Suspect old Context pools unclosed if scoped per app |
| `java.lang.Thread` | 120 | 123 | 126 | Check thread names, targets/TCCL |

Hypothetical numbers. Classloader and pool implementation names vary by Tomcat/JDK; never declare a leak solely from raw class counts.

### 14.2. Pitfalls When Comparing Dumps

- GC mode prior to capture may differ.
- T0 captured at 100 users vs T1 at 10,000 users are fundamentally different workloads.
- Caches require warm-up; cold caches do not represent steady state.
- Session TTLs longer than the measurement interval can raise legitimate retention temporarily.
- Startup/rolling parallel deployments can legitimately keep old versions alongside new ones.
- MAT comparison shows instance count/shallow heap deltas, **without tracking identical Java object IDs across snapshots** unless clear identifiers exist.

Confirm with path-to-GC-root analysis and lifecycle logs rather than histogram deltas alone.

## 15. Tomcat `WebappClassLoader` and Post-Reload/Redeploy Leaks

Tomcat isolates each web application's classloader from JVM/container-level classloaders. When a Context reloads/redeploys:

1. Old Servlet/Filter/Listener components are stopped/destroyed.
2. App-created resources must clean up per lifecycle hooks.
3. Tomcat removes the old Context/classloader from normal management paths.
4. A new Context/classloader is created for the new WAR.
5. If anything external still references the old version, the old classloader **is not reclaimed**.

### 15.1. Why Can One Small Reference Hold an Entire WAR?

~~~mermaid
flowchart TD
    G["GC Root: running Thread"] --> T["Thread contextClassLoader"]
    T --> C["Old WebappClassLoader"]
    C --> K["Class metadata / webapp graph"]
    G --> U["Runnable of WAR v1"]
    U --> Q["Application cache / queue"]
    Q --> B["Payloads and references"]
~~~

A WAR's classes stay pinned by any reachable loader. Un-unloaded Metaspace metadata can climb across redeployments while the heap retains smaller or larger object graphs depending on the app.

### 15.2. Finding Old Classloaders in MAT

- Search for instances of `org.apache.catalina.loader.WebappClassLoaderBase` or subclasses like `ParallelWebappClassLoader`.
- Inspect attributes/context identifiers/loader hierarchy to distinguish Contexts.
- Compare against active Contexts and parallel deployment versions.
- Run Paths to GC Roots on old loaders.
- Look for Thread/TCCL, registries, `MBeanServer`, JDBC `DriverManager`, or shared static caches.
- Check Tomcat stop/reload logs for warnings about `ThreadLocal`, unstopped threads, and JDBC driver cleanup.

**Counting multiple classloaders alone does not prove a leak**: Tomcat may run multiple webapps or parallel deployments. You must point to a loader belonging to a stopped Context that remains improperly reachable.

## 16. Leaks from Background Threads and Executors

An app creates a scheduled executor to refresh a cache without stopping it:

~~~java
// ANTI-PATTERN, FOR LAB ANALYSIS ONLY.
public final class BadScheduler {
    private final java.util.concurrent.ScheduledExecutorService executor =
        java.util.concurrent.Executors.newSingleThreadScheduledExecutor();

    public void start() {
        executor.scheduleAtFixedRate(
            () -> refreshCache(), 0, 30,
            java.util.concurrent.TimeUnit.SECONDS);
    }

    private void refreshCache() {
        // Simulated work.
    }

    // Missing stop()/shutdown() when Context stops.
}
~~~

The executor's thread holds the WAR-created `Runnable`, and TCCL may inherit `WebappClassLoader`. After redeploy, the old scheduler keeps running; every deploy adds another scheduler.

### 16.1. Reference Path You Might See

~~~text
GC Root: java.lang.Thread "pool-7-thread-1"
  -> Thread target / Worker
  -> ScheduledThreadPoolExecutor
  -> DelayedWorkQueue
  -> ScheduledFutureTask
  -> com.example.orders.BadScheduler lambda
  -> class of old WAR / cache references
~~~

Or the direct path:

~~~text
Thread
  -> contextClassLoader
  -> old ParallelWebappClassLoader
~~~

### 16.2. Fix via Application Lifecycle

Use `ServletContextListener` or framework bean destroy hooks to reject new tasks and shut down the executor:

~~~java
package com.example.orders;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

@WebListener
public final class CacheRefreshLifecycle
        implements ServletContextListener {

    private ScheduledExecutorService executor;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newSingleThreadScheduledExecutor();
        executor.scheduleWithFixedDelay(
            this::refreshCache, 10, 30, TimeUnit.SECONDS);
    }

    private void refreshCache() {
        // Never log secrets/request bodies or cache unboundedly.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ScheduledExecutorService current = executor;
        executor = null;
        if (current == null) return;

        current.shutdown();
        try {
            if (!current.awaitTermination(5, TimeUnit.SECONDS)) {
                current.shutdownNow();
                if (!current.awaitTermination(2, TimeUnit.SECONDS)) {
                    event.getServletContext().log(
                        "Cache refresh executor did not stop in time");
                }
            }
        } catch (InterruptedException ex) {
            current.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

`shutdownNow()` sends interrupts/cancellations, **without guaranteeing termination of blocking I/O**. Set connect/read/query timeouts on dependencies, monitor surviving threads, and never substitute a JVM shutdown hook for a Context listener (hooks do not run on WAR reload).

## 17. `ThreadLocal` Leaks and Long-Lived Worker Threads

`ThreadLocal` stores per-thread data, yet can cause retention on long-lived Tomcat pool threads.

Unsafe example:

~~~java
public final class RequestContextHolder {
    public static final ThreadLocal<UserContext> CURRENT =
        new ThreadLocal<>();

    public static void start(UserContext value) {
        CURRENT.set(value);
    }

    // Anti-pattern: no remove() after request.
}
~~~

A worker thread handling thousands of requests retains old values. If the `ThreadLocal` key or value uses classes loaded by the WAR, it can keep the classloader's object graph alive after Context stops.

### 17.1. Proper Cleanup Pattern with `finally`

~~~java
RequestContextHolder.CURRENT.set(context);
try {
    chain.doFilter(request, response);
} finally {
    RequestContextHolder.CURRENT.remove();
}
~~~

`remove()` must run on the **exact thread that called `set()`**. If requests use async dispatch, separate Executors, or framework context propagation, clean up on every execution context. Calling `remove()` once in `contextDestroyed` cannot clear `ThreadLocal`s on all other worker threads.

### 17.2. What to Look For in MAT

- Long-lived `java.lang.Thread`s.
- `threadLocals` and `ThreadLocalMap.Entry`.
- Nullified weak keys whose values still have strong references.
- Values belonging to old WARs carrying session/request/user data.
- GC root threads holding values of old classloaders.

Tomcat has mechanisms to help detect/mitigate `ThreadLocal` leaks, yet the application itself must clean up properly.

## 18. Leaks from Static Caches and Registries

Not every static field in a WAR leaks across redeployments.

**Crucial point:** Static fields inside classes loaded **by the old `WebappClassLoader`** can normally be GC'd alongside the classloader if **no external roots remain**. Conversely, static registries in JVM/Common classloaders or container-wide libraries can pin WAR objects.

### 18.1. Example of Retention Outside the Webapp

~~~text
CommonClassLoader
  -> com.company.platform.GlobalRegistry (static)
  -> ConcurrentHashMap<String, Object>
  -> com.example.orders.MyPlugin (loaded by old WAR)
  -> WebappClassLoader v1
~~~

If a WAR registers a callback into a global registry without unregistering on stop, the old classloader cannot be reclaimed.

### 18.2. Remediation

- Provide `register`/`unregister` APIs aligned with lifecycle.
- Avoid unbounded global listeners/observers.
- If a registry must outlive contexts, track owners, key TTLs, and clean up on Context stop.
- Bound caches: max entries/bytes, eviction policies, metrics.
- Avoid storing `ServletContext`, `Class`, `ClassLoader`, or request/session objects in global caches.
- Evaluate weak references where appropriate, without treating `WeakHashMap` as a universal leak cure.

### 18.3. Signs in MAT

A huge `ConcurrentHashMap` dominates payloads, rooted in a static field of a Common-level class. Locate where the WAR registers entries and add removal on stop rather than blindly expanding heap or tweaking GC.

## 19. JDBC Drivers, JNDI `DataSource`, and Connection Pool Leaks

Tomcat supports `DataSource` via JNDI; ownership boundaries matter:

| Resource | Typical owner | Proper cleanup |
|---|---|---|
| JDBC `Connection` borrowed from pool | Borrowing code | `try-with-resources`/`close()` per operation |
| Context JNDI `DataSource` | Tomcat Context/factory | Container closes per lifecycle/config |
| Global JNDI `DataSource` | Server/`GlobalNamingResources` | Server-managed; Contexts using `ResourceLink` do not close it |
| App-created Hikari/DBCP pool | Application/framework | App bean/listener destroy |
| JDBC driver loaded from WAR | Potentially belongs to `WebappClassLoader` | Deregister when app-owned, respecting `DriverManager` visibility |

### 19.1. Per-Request Leaks vs Per-Redeploy Leaks

**Forgetting to close `Connection`**:

- Active pool count climbs to max.
- Requests stall waiting to borrow connections.
- Heap may retain connection wrappers, statements, and stacks/contexts.
- Yet pool exhaustion **does not necessarily cause heap OOME**; it is a distinct resource leak.

**Old WAR pool left unclosed**:

- Scheduler/housekeeper threads stay alive.
- `DriverManager` or MBeans hold references.
- Old classloader/connection pool stays reachable.
- Physical DB connections can multiply across redeployments.

### 19.2. Do Not Accidentally Close Global Resources

If a `DataSource` comes from `java:comp/env/jdbc/SharedDB` via `ResourceLink` to a global pool, a stopping webapp has no business calling `close()` on the shared `DataSource`; doing so breaks sibling applications.

### 19.3. Tracing in MAT

Look for implementations such as:

- `org.apache.tomcat.dbcp.dbcp2.BasicDataSource`.
- `org.apache.tomcat.jdbc.pool.DataSource` if using Tomcat JDBC pool.
- Other pooling libraries like HikariCP when app-managed.
- JDBC drivers and registry references.
- Associated timer/housekeeper threads.
- MBean registrations if pools expose JMX.

Do not assume every `DataSource` on the heap is a leak: a global pool may be legitimately shared across Contexts.

## 20. `HttpSession` Holding Too Many Objects

Sessions may store carts, user preferences, auth state, or small caches. Retaining huge objects or deep reference graphs scales heap with user counts.

Example:

~~~java
// ANTI-PATTERN: placing full report data in Session.
byte[] reportBytes = generateVeryLargeReport();
request.getSession().setAttribute("report", reportBytes);
~~~

If 5,000 sessions each retain 2 MiB of payload on average:

\[
5\,000 \times 2\ \mathrm{MiB} = 10\,000\ \mathrm{MiB}
\]

This heap demand exceeds many single nodes, even before object overhead, replication, and active request workloads.

### 20.1. What to Look For in MAT

- `org.apache.catalina.session.StandardSession` or subtypes.
- Session attributes map.
- Large `byte[]`, `List`, `Map`, or DTOs.
- Parent refs from `ManagerBase`/session map.
- Session age, `maxInactiveInterval`, and active-session counts.

### 20.2. High Session Counts Are Not Automatically a Leak

With a 30-minute session TTL, active sessions rising during peak hours and dropping afterward is normal. Compare after expiration windows, logouts/invalidations, and equivalent traffic.

### 20.3. Reducing Footprint

- Store only identifiers/minimal state in sessions.
- Store large objects in data stores/caches with TTLs/quotas instead of sessions.
- Never put JDBC `Connection`s, `ServletRequest`s, `ClassLoader`s, or file streams in sessions.
- Account for session serialization/replication cost.
- Enforce sensible logout/invalidation/TTL per business and security requirements.

## 21. Caches: Intended Memory Retention vs Leaks

A cache can dominate the heap and still be healthy if it has clear upper bounds, TTL, eviction, and a sensible hit rate.

| Criterion | Healthy cache | Signs of trouble |
|---|---|---|
| Size | Explicit max entries/bytes | Grows with every new key |
| TTL/eviction | Expiration/cleanup active | Entries never evicted |
| Metrics | Size, hit/miss, eviction tracked | Only discovered via heap after OOME |
| Keys | Bounded/controlled cardinality | Unbounded raw URI/user/token keys |
| Values | Necessary bounded payloads | Entire requests/sessions/classloaders |
| Lifecycle | Closed/unregistered on Context stop | Old cache survives redeployments |

### 21.1. A Large Cache Is Not Automatically a Bug

Before deleting a cache, inspect p95 latency and DB load. Dropping an effective cache frees heap yet can slow the system, overload the DB, or trigger cache stampedes. The right fix is usually a bounded cache + metrics, not `cache.clear()` upon seeing large numbers.

## 22. Listeners, MBeans, and Shutdown Hooks Retaining Classloaders

Other JVM-wide registries can retain application objects:

- `MBeanServer` if the app registers MBeans without unregistering.
- Schedulers/Timers from shared libraries.
- `Runtime.addShutdownHook` registered by a WAR without removal.
- Global event buses/static listener registries.
- Unstopped logging appenders/async logging workers.
- JDBC `DriverManager`/driver registrations.
- RMI/JMX callbacks or service discovery registries.

### 22.1. MBean Registration

If an app registers an MBean implementing a WAR interface, the JMX registry can retain the object/loader when the Context stops. Save registered `ObjectName`s and unregister them in destroy callbacks, handling partial initialization failures as well.

### 22.2. Shutdown Hooks Do Not Handle Redeploys

JVM shutdown hooks run when the JVM shuts down normally, **not when reloading/undeploying a Context**. If a hook is a WAR `Runnable`, the JVM itself retains a reference to it until process exit.

Use app lifecycle hooks for cleanup; reserve JVM hooks only for genuinely JVM-wide components with proper deregistration.

## 23. Metaspace, Direct Memory, and RSS: When a Heap Dump Is Not Enough

### 23.1. Metaspace

Metaspace holds class metadata, not Java heap payloads. After repeated redeploys, a retained old `WebappClassLoader` blocks class unloading and inflates Metaspace.

Diagnostic commands depending on JDK:

~~~bash
jcmd "$PID" VM.metaspace
jcmd "$PID" VM.classloaders
~~~

Available diagnostic commands vary by JDK/vendor; check `jcmd "$PID" help`. Heap dumps expose the **classloader reference chain**, while native Metaspace sizing requires appropriate metrics/diagnostics.

### 23.2. Native Memory Tracking (NMT)

If the JVM started with NMT enabled:

~~~text
-XX:NativeMemoryTracking=summary
~~~

You can inspect:

~~~bash
jcmd "$PID" VM.native_memory summary
~~~

NMT must be enabled at startup and adds overhead; do not turn it on arbitrarily in live production without a change plan. NMT does not track every third-party off-JVM native allocation accurately, so OS/process metrics remain necessary.

### 23.3. Direct Buffers

A `java.nio.DirectByteBuffer` wrapper appears on the Java heap while its payload lives in native memory. When suspecting a direct buffer leak, inspect direct/mapped buffer pool metrics, reference graphs, allocation patterns, and when cleaners release native allocations.

### 23.4. Thread Stacks

Thousands of threads can consume significant native stack memory while heap dumps do not show equivalent sizes. Check thread counts, stack size settings, thread dumps, native/RSS metrics, and blocking causes. Raising Tomcat `maxThreads` can intensify native memory pressure.

## 24. Walkthrough of a Specific Leak: Old `WebappClassLoader`

Suppose after every `/orders` redeploy, Metaspace used climbs, threads named `orders-refresh` multiply, and MAT shows multiple old `WebappClassLoader`s.

Workflow:

1. Capture a baseline after startup/warm-up.
2. Perform one controlled lab redeploy.
3. Wait reasonably for tasks to finish and GC to run.
4. Check thread counts and classloader instances.
5. Take a second dump.
6. In MAT, find old `WebappClassLoaderBase` instances.
7. Run Path to GC Roots on the old loader.
8. Spot `Thread → contextClassLoader → old loader` or `Runnable → WAR object`.
9. Trace back to scheduler creation code lacking shutdown.
10. Add lifecycle cleanup and re-test 5–10 redeploy cycles.
11. Confirm old threads vanish, class unloading happens, and baseline stays flat across cycles.

### 24.1. Example of Flawed Analysis

> "MAT shows 5 classloaders, so there is definitely a leak."

Wrong, because five valid web applications or parallel deployments could be running.

### 24.2. Example of Evidence-Backed Conclusion

> "After 6 redeploys, 6 loaders belonging to stopped `/orders` generations remain. Each has a strong path from an unstopped `orders-refresh` thread. Thread count rose by 1 per redeploy; after adding `shutdown()` in `contextDestroyed`, old loaders were no longer reachable along this path and the memory baseline stabilized."

This is the standard of proof to aim for.

## 25. Walkthrough of a Specific Leak: Unbounded `Map` Cache

Suppose post-GC heap climbs with unique queries.

MAT Dominator Tree:

~~~text
GC Root: static GlobalRegistry
  -> ReportService
  -> ConcurrentHashMap cache
  -> 1,500,000 entries
  -> CachedReport
  -> byte[]/String payload
~~~

### 25.1. Determine Why the Cache Grew

Check:

- Are keys route templates or full URIs with random IDs?
- How long do values live?
- Are TTL/max sizes set?
- Who calls `put` and `remove`?
- Does the cache belong to the active Context or an old version?
- If users log out or reports expire, are entries evicted?
- Are multiple cache instances kept per tenant/version?

### 25.2. Structural Fixes

- Bounded caches with explicit capacity/weight caps.
- Business-driven TTLs and invalidation events.
- Bound payload sizes and avoid retaining unnecessary object graphs.
- Metrics for hit rate/evictions/current size.
- Lifecycle cleanup.
- Load test both hot/cold caches and post-GC memory.

Do not swap a `Map` to `WeakHashMap` without understanding key/value references; it may fail to fix the issue or degrade performance unpredictably.

## 26. Comparing Heap Dumps with Allocation Profiling

Heap dumps answer **what is currently retained**. Allocation profiling answers **what is being created rapidly**. Those are different questions.

| Symptom | Heap dump | Allocation profiler/JFR |
|---|---|---|
| Large `byte[]` stays alive post-GC | Shows object/retainer | May show creation site if allocations recorded |
| Millions of `String`s allocated then GC'd | Likely absent from live dump | Catches high allocation rate |
| Old classloader retains cache | Shows old loader path | Can help trace initialization code |
| Native direct buffer leak | Shows wrappers/refs only | Needs native/buffer profiling |
| GC pauses rise from allocation bursts | Lacks timeline | GC logs/JFR help |

If profiling shows heavy allocations yet live heap stays flat, that is **allocation churn**, not a leak. Reducing allocations helps GC yet does not necessarily fix retention.

## 27. Traps When Reading Heap Dumps

### 27.1. The Largest Object Is Not Always the Culprit

A huge `byte[]` may be valid data for an in-flight report. Inspect owner, business age, path to roots, and expected lifetime.

### 27.2. Retained Heap Is Not RSS Returned to the OS

After object graphs are GC'd, the JVM may keep heap pages committed rather than returning them immediately to the OS; RSS may drop slowly or not as expected. Judge by post-GC heap, allocation rate, and GC behavior rather than RSS alone.

### 27.3. Full GC During Dump Alters State

If `GC.heap_dump` triggers GC beforehand, unreachable garbage disappears—making the snapshot differ from an uncollected dump. Never compare two capture modes directly without noting capture conditions.

### 27.4. "Still Referenced" Does Not Mean "Must Be Freed"

Parallel WAR versions, active sessions, long-running operations, or global JNDI pools can be completely valid. Use lifecycle timelines and configs to verify.

### 27.5. Do Not Infer Historical Stack Traces from a Heap Snapshot

A heap dump gives a single point-in-time reference graph. To find allocation code paths, inspect source code, JFR/allocation profilers, or targeted logging/tracing.

### 27.6. Classloader Leaks Can Originate in Shared Libraries

Servlet code is not always directly at fault. Shared libraries can register callbacks, MBeans, threads, or global registries. Trace to the exact owner rather than "fixing" by clearing valid app objects.

## 28. Securing Heap Dumps as Sensitive Production Data

Heap dumps can contain:

- Session IDs, JWTs, API keys, passwords in `String`s/arrays.
- JDBC credentials and configuration.
- HTTP headers, request/response bodies, PII.
- Auth principals, user profiles, carts/transactions.
- Private key material or decrypted plaintext (app-dependent).
- Cache data, emails, message queue payloads, and secrets.

### 28.1. Mandatory Policies

1. Capture dumps only with a clear purpose, owner, and approval.
2. Restrict who has permission to trigger dumps.
3. Store outside webroots with least-privilege permissions and encrypted filesystems if policy mandates.
4. Never upload to public bug trackers, pastebins, or unauthorized chats.
5. Transfer via encrypted channels to controlled analysis hosts.
6. Never send dumps to third-party analysis services without data-processing approval.
7. Audit who accesses, copies, and reviews results.
8. Never quote raw tokens/secrets in reports; use redacted reference paths.
9. Enforce retention deadlines and policy deletion (including temp copies and index files).
10. If a dump leaks, treat it as a data/secret exposure incident and rotate at-risk credentials.

### 28.2. Container Operational Notes

Dumps written to pod/volume paths may sit on ephemeral storage, vanish on pod replacement, or trigger cgroup/node disk pressure. Never mount dump volumes across unrelated workloads with read access. When extracting dumps, preserve ownership and audit trails.

## 29. Production Runbook: From Alert to Remediation

### Phase A — Identify the Right Memory Domain

- Triage alerts: post-GC heap, RSS/cgroup usage, Metaspace, direct buffers, threads.
- Record timestamps, releases, traffic, and GC logs.
- Align against deploy/reload events.
- If heap is flat while RSS climbs, prioritize NMT/native analysis before jumping to a full heap dump.

### Phase B — Collect Controlled Evidence

- Pick one node with approval and disk budget.
- Capture histograms and thread/classloader metrics if appropriate.
- Take a dump via `jcmd`/OOME policy and verify the file.
- Record capture mode and sample time.
- Move the dump to a secure analysis environment.
- Minimize user impact via canary/draining where possible.

### Phase C — Analyze Object Graph

1. MAT Overview and Histogram.
2. Use Leak Suspects Report as an initial hint, not final proof.
3. Dominator Tree sorted by retained heap.
4. Inspect collections, sessions, old classloaders, and thread targets.
5. Paths to GC Roots, prioritizing strong references.
6. Compare multiple dumps under equivalent load.
7. Trace back to code/lifecycle owner; correlate with logs and metrics.

### Phase D — Fix and Verify

- Fix at the owner: remove registry entries, close app-owned clients, shut down executors, clear bounded caches, return JDBC `Connection`s, invalidate expired sessions.
- Add lifecycle/redeploy tests where appropriate.
- Test startup/stop/reload/parallel deployment in staging.
- Compare baseline post-GC heap, thread counts, classes/Metaspace, and cache sizes.
- Canary/rolling rollout, monitoring memory slope and p99/GC.
- Never silence observability or blindly bump `-Xmx` to mask the bug.
- Close the incident once stable trends are proven over a representative interval/cycles.

## 30. Lab: Proving a Leak Across Multiple Redeployments

**Goal:** observe an old `WebappClassLoader` retained by a thread from an old WAR, find it in MAT, and fix it via lifecycle cleanup. Use only Tomcat 10.1 + Java 17/21 in a lab you control.

### Step 1. Preparation

- A lab Tomcat containing no real data.
- WAR `memory-lab.war` with a Servlet or Listener.
- A scheduled executor **intentionally left unstopped** in lab version A.
- JDK tools like `jcmd` and Eclipse MAT on an analysis machine.
- A health endpoint and a safe redeploy script.
- A private HPROF directory with sufficient space.

### Step 2. Version A: Create a Retaining Reference

Use a lab listener that actively creates a thread tied to the classloader:

~~~java
package com.example.memorylab;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

@WebListener
public final class LeakyListener implements ServletContextListener {
    private ScheduledExecutorService executor;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newSingleThreadScheduledExecutor();
        executor.scheduleWithFixedDelay(
            () -> ping(), 0, 20, TimeUnit.SECONDS);
    }

    private void ping() {
        // Simulated work; no real DB/network calls.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        // INTENTIONALLY OMITTING shutdown() in Version A for learning.
        // DO NOT ship this code to production.
    }
}
~~~

### Step 3. Baseline

1. Deploy WAR A and call readiness.
2. Record running thread count, Context classloader, and post-GC heap used if available.
3. Take dump T0 at steady state.
4. Never save dumps inside `webapps`.

### Step 4. Run Multiple Cycles

Reload/redeploy WAR A 3–5 times in the lab. Allow adequate time for shutdown/GC and record:

~~~text
Cycle | Old classloaders | Active lab threads | Heap after GC
  0   |       ...        |        ...         | ...
  1   |       ...        |        ...         | ...
  2   |       ...        |        ...         | ...
  3   |       ...        |        ...         | ...
~~~

Do not call rising classloaders a leak until verifying each old loader belongs to a stopped Context with an invalid strong root.

### Step 5. Capture Dump T1 and Analyze

~~~bash
jcmd -l

# Replace PID and path with your lab values.
jcmd "$PID" GC.heap_dump /secure-diagnostics/lab-after-redeploy.hprof
~~~

In MAT:

1. Open T1; inspect Histogram and Dominator Tree.
2. Locate `WebappClassLoaderBase`/`ParallelWebappClassLoader`.
3. Pick an old loader for `memory-lab`.
4. Run Path to GC Roots.
5. Spot `Thread → TCCL` or `executor queue → Runnable` from WAR A.
6. Record only reference paths and retained bytes; never copy sensitive data.

### Step 6. Version B: Fix the Lifecycle

Replace `contextDestroyed`:

~~~java
@Override
public void contextDestroyed(ServletContextEvent event) {
    if (executor == null) {
        return;
    }
    executor.shutdown();
    try {
        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    } catch (InterruptedException ex) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    } finally {
        executor = null;
    }
}
~~~

In real apps add I/O timeouts and check which tasks keep running after `shutdownNow()`; lab `ping` has no blocking I/O.

### Step 7. Repeat Under Identical Workload

Redeploy WAR B 3–5 times:

- Compare leftover thread counts.
- Compare old loaders and retained heap.
- Check post-GC Metaspace trends.
- Confirm endpoints work with no new errors.
- Avoid comparing snapshots captured under vastly different traffic or GC modes.

### Step 8. Add a Cache or Session Lab Exercise

Pick either:

- An unbounded `HashMap` holding `byte[]`, using MAT to pinpoint the dominating cache owner; fix with a bounded cache.
- A session holding large reports, measuring memory across active sessions; fix by storing only report IDs instead of payloads.

Never use real secrets/data; avoid oversized dumps that fill disks.

### Step 9. Acceptance Table

| Test | Version A | Version B | PASS criteria |
|---|---|---|---|
| Thread count post-redeploy | Record | Record | No leftover lab threads from stopped versions |
| Old `WebappClassLoader` roots | Record path | Record path | Leaking strong root eliminated |
| Retained heap per old loader | Record | Record | Does not accumulate across cycles |
| Metaspace post-unload | Record | Record | No steady climb from old loaders |
| Session/cache behavior | Record | Record | Still functionally accurate |
| App responses and latency | Record | Record | No regression |
| Dump security | Verify | Verify | Private files, cleaned per policy |

## 31. Production Diagnostic Checklist

### Before Capturing

- [ ] Evidence of rising post-GC heap or OOME fitting heap analysis.
- [ ] Separated heap, Metaspace, direct buffers, thread stacks, and RSS.
- [ ] Verified exact PID, Tomcat Context/release/node.
- [ ] Know whether capture mode triggers GC beforehand.
- [ ] Approvals, disk/IO budget, stop criteria, and time window ready.
- [ ] Dump path outside webroot with restricted permissions.
- [ ] Security, transfer, retention, and deletion policies in place.

### During Analysis

- [ ] Reviewed class count/byte histograms, not just top `byte[]`.
- [ ] Analyzed shallow vs retained heap and dominators.
- [ ] Traced Path to GC Roots separating weak vs strong references.
- [ ] Cross-referenced traffic, active sessions, and deploy timeline.
- [ ] Used at least two snapshots/trend evidence to prove growth.
- [ ] Avoided mistaking valid parallel-deployment old loaders for leaks.
- [ ] Avoided mistaking global JNDI `DataSource`s for Context resources that must be closed.
- [ ] Checked Thread/TCCL, `ThreadLocal`, MBeans, registries, and JDBC drivers.
- [ ] Avoided inferring native RSS directly from HPROF.

### After Fixing

- [ ] Cleanup implemented by the proper lifecycle owner.
- [ ] No leftover `Connection`s, executors, listeners, or `ThreadLocal`s.
- [ ] Cache/session footprints bounded to business needs.
- [ ] Tested repeated reloads/redeploys/stops in the lab.
- [ ] Collected before/after post-GC heap, classloader/thread counts, p99, and GC metrics.
- [ ] Canary/rollback and memory-slope monitoring active.
- [ ] Temporary dumps/copies deleted per retention with no leaked sensitive data.

## 32. Expected Lesson Outcomes

Learners will be able to:

1. Explain why a Java heap dump does not directly measure total RSS/native memory.
2. Distinguish memory leaks, valid caches, and allocation spikes using post-GC timelines.
3. Safely prepare and capture HPROFs via `jcmd GC.heap_dump` or `HeapDumpOnOutOfMemoryError`.
4. Understand pause, disk, container OOMKill, and sensitive-content risks of dumps.
5. Use Eclipse MAT to interpret Histograms, shallow/retained heap, and Dominator Trees.
6. Trace Paths to GC Roots to pinpoint references retaining objects.
7. Compare dumps under comparable conditions to isolate abnormal growth.
8. Identify Tomcat `WebappClassLoader` leaks after reload/redeploy and distinguish them from parallel deployments.
9. Analyze leaks caused by Threads/TCCL, `ThreadLocal`, static registries, sessions, JDBC pools, and MBeans.
10. Use NMT/JFR/GC logs when issues lie outside the Java heap or involve allocation churn.
11. Implement owner/lifecycle cleanup and verify across multiple cycles.
12. Protect heap dumps as sensitive production data from creation through deletion.

**Conclusion:** A heap dump does not point a magic finger saying "here is the bug," yet it builds an indisputable chain of evidence from **GC Root → retaining reference → owner/lifecycle → fix → zero-accumulation verification**. This skill is essential for operating Tomcat stably across frequent reloads, redeployments, scaling, and long-running production workloads.

## References

- [Oracle JDK 17 — jcmd Tool](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html): `GC.heap_dump`, `GC.class_histogram`, and JVM diagnostics.
- [Oracle JDK 17 — Java Troubleshooting Guide](https://docs.oracle.com/en/java/javase/17/troubleshoot/): handling OOME, heap dumps, and memory diagnostics.
- [Oracle JDK 17 — java Tool](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): `-XX:+HeapDumpOnOutOfMemoryError` and JVM options.
- [Eclipse Memory Analyzer — Documentation](https://eclipse.dev/mat/): Heap Histogram, Dominator Tree, Retained Heap, and Path to GC Roots.
- [Apache Tomcat 10.1 — Memory Leak Protection](https://tomcat.apache.org/tomcat-10.1-doc/config/listeners.html): listeners/mechanisms helping prevent memory leaks.
- [Apache Tomcat 10.1 — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): Common/webapp classloader hierarchy.
- [Apache Tomcat 10.1 — Manager App How-To](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): reload/redeploy, app management, and status.
- [Apache Tomcat 10.1 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html): JNDI resource ownership and lifecycle.
- [OpenJDK JEP 387 — Elastic Metaspace](https://openjdk.org/jeps/387): Metaspace allocation/unloading and memory behavior.
- [Oracle — Native Memory Tracking](https://docs.oracle.com/en/java/javase/17/vm/native-memory-tracking.html): NMT and native memory diagnostic scope.
