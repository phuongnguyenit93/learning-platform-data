# Heap OutOfMemoryError and Distinguishing It from Data Leaks

## 1. Investigation Objective

OutOfMemoryError (OOME) occurs when the JVM cannot satisfy an allocation request or a related resource limit. For a Java heap space error, the heap no longer has sufficient capacity to satisfy allocations after the garbage collector has attempted to reclaim memory. However, a heap OOME does not by itself prove the application has a memory leak.

A heap can be exhausted because:
- The actual live set of objects is larger than the allocated heap.
- Objects that are no longer needed remain reachable from GC roots.
- A traffic spike or large payload creates an allocation burst.
- Caches, queues, or buffers are unbounded.
- The application creates objects faster than GC can keep up.
- The configured heap is too small for the workload.
- A single large data structure or array cannot be allocated.

This lesson helps distinguish heap exhaustion, memory leaks, allocation churn, high-water marks, and data leaks; read GC logs/heap dumps; trace reference paths keeping objects alive; and verify fixes with repeated workloads.

The investigation goal is to identify the mechanism leaving the heap without headroom, prove which objects are retained and why, and verify that the fix stabilizes the live set without regressing latency, throughput, or resources.

## 2. Distinguishing Heap OOME, Memory Leaks, and Data Leaks

Three concepts are easily confused:

| Concept | Meaning | Symptoms |
|---|---|---|
| Heap OOME | The JVM cannot satisfy an allocation in the Java heap | OutOfMemoryError, GC pressure, allocation failure |
| Memory leak | Objects are no longer needed but remain reachable and cannot be reclaimed | After-GC live set or retained heap grows across equivalent cycles |
| Data leak | Data is exposed to unauthorized people or systems | Secrets/PII appear in logs, dumps, responses, or misconfigured storage |

A memory leak can lead to a heap OOME, but not every heap OOME is caused by a memory leak. A data leak is a security/confidentiality incident, not a technical root cause synonymous with heap exhaustion.

A heap dump captured to investigate a memory leak can contain sensitive data. Therefore, investigating a memory leak must also protect the artifact so it does not create a secondary data leak.

## 3. Types of OutOfMemoryError to Distinguish

Not every OOME message refers to the heap:

| Message/symptom | Related resource region | Investigation direction |
|---|---|---|
| Java heap space | Java heap | Live set, allocation, GC, heap sizing |
| GC overhead limit exceeded | GC spends most of its time reclaiming very little heap | Live set, churn, heap pressure, collector |
| Requested array size exceeds VM limit | Array size exceeds JVM/implementation limit | Data size, algorithm, chunking structures |
| Metaspace | Class metadata native memory | Class loading/unloading, class loader retention, Metaspace limit |
| Compressed class space | Compressed class metadata space | Class count, class loaders, and corresponding limit |
| Direct buffer memory | Direct byte buffers outside Java heap | BufferPoolMXBean, release/cleaner, native memory |
| unable to create native thread | OS/JVM cannot create a thread | PID/thread limits, stack size, native memory, cgroup |
| Native memory allocation failure | Native allocation or process memory pressure | NMT, RSS/PSS, native libraries, OS/container |

The Java heap space message is the most direct signal of heap exhaustion. If a container is OOM-killed before the JVM throws OOME, there may be no Java exception or heap dump. Always check exit status, kernel/container events, and memory.events.

## 4. Heap, Allocation, and Live Set

### 4.1. Memory Concepts

- **Used heap:** amount of heap currently in use at measurement time; fluctuates with allocations and GC.
- **Committed heap:** heap memory the JVM has obtained from the operating system for use.
- **Max heap:** maximum heap limit, typically governed by -Xmx.
- **Live set:** objects still reachable after GC has processed the relevant regions.
- **Allocation rate:** rate of new object creation, typically measured in bytes/second or bytes/request.
- **Retained heap:** amount of memory that would be freed if an object or group of objects no longer kept other objects reachable.

Pre-GC used heap does not represent the amount of data the application needs to retain long-term. An application with high allocation churn may have used heap near max before GC yet drop sharply after GC. Conversely, post-GC occupancy rising steadily across equivalent workloads can signal abnormal retention.

### 4.2. Why Post-GC Matters

GC reclaims objects that are no longer reachable. If heap occupancy remains high after appropriate GC cycles, identify the surviving objects and the reference paths keeping them alive.

Not all collectors provide an identical live-set measurement at every event. Concurrent collectors can measure at different phases; metrics must be interpreted alongside collector type, GC phase, and log context.

### 4.3. Allocation Churn Example

An endpoint creates many DTOs and Strings per request, but the objects are freed once the response completes. A high allocation rate can make GC run frequently even though the post-GC live set stays flat.

If you look only at used heap or GC frequency, you might mistakenly conclude there is a memory leak. Compare allocation rate against retained/live set.

## 5. Signs of a Memory Leak

A memory leak typically manifests through multiple combined pieces of evidence:
- Post-GC live set increases across equivalent load cycles.
- Instance counts or retained heap of a class group grow over time.
- Objects still have reference paths from GC roots after business work has finished.
- Queues, caches, listeners, ThreadLocals, or registries grow without bounds/cleanup.
- After draining and quiescence, memory does not return to a stable plateau.
- Growth slope increases with request count or cycle count rather than stopping after warm-up.

A single snapshot is insufficient to prove a leak. Caches may be warming up, class metadata may grow during initial class loading, or allocators/collectors may retain committed memory for reuse.

Measure across multiple cycles of the same workload with consistent draining and quiescence intervals. Look for retained objects and ownership paths instead of looking only at RSS.

## 6. Distinguishing Leaks, Bursts, Churn, and High-Water Marks

| Phenomenon | Post-GC live set | Allocation rate | Across multiple cycles |
|---|---|---|---|
| Memory leak | Grows continuously | May be high or normal | Keeps rising, no plateau |
| Allocation churn | Relatively stable | High | Usually repeats around a steady level |
| Burst workload | Temporarily increases | Spikes sharply | Drops after load/drain finishes |
| Cache warm-up | Increases initially | Depends on workload | Plateaus once cache is full |
| High-water mark | May stay elevated after peak | Has dropped | Stable; allocator/heap may not return memory to OS |
| Insufficient heap sizing | High relative to Xmx but not necessarily rising per cycle | May be normal | Stable too close to limit |

To distinguish a high-water mark from a leak, inspect reachable objects and retained heap trends. Heap committed or RSS not dropping immediately after GC does not by itself prove a leak.

## 7. Pinpointing the Right Cause from Symptoms

Start with these questions:
1. Is the OOME actually Java heap space?
2. Was the process killed by the kernel/container instead of throwing OOME?
3. Did the error appear under rising load, after long uptime, or on a specific request?
4. Does post-GC live set increase across equivalent cycles?
5. Is the allocation rate abnormally high?
6. Does a particular class or object graph dominate retained heap?
7. Which GC root keeps those objects reachable and why?
8. Is max heap appropriate for the container memory budget?

Align OOME timestamps with application logs, request IDs, GC logs, JFR, container events, and deployment changes. Do not blame an endpoint or cache merely because it was active at the same time.

## 8. Ensuring Evidence Is Captured When OOME Occurs

HotSpot can be configured to generate a heap dump on OOME:

~~~bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/secure/jvm-dumps
-XX:ErrorFile=/secure/jvm-logs/hs_err_pid%p.log
~~~

Heap dumps are typically in HPROF format and contain the Java heap object graph. ErrorFile is a fatal error log, not a heap dump; it does not replace HPROF.

Before enabling in production:
- Pre-create the directory and set appropriate owner/permissions.
- Check disk capacity, quotas, and filesystem limits.
- Define retention and cleanup rules.
- Control who can read/copy artifacts.
- Check behavior when multiple instances hit OOME simultaneously.
- Verify a dump is actually written on the exact JDK and deployment image.

A heap dump can be nearly as large as the used heap, causing significant I/O and pauses. Do not place it in a web root, shared temp, or undersized volume.

## 9. Reading GC Logs to Identify Heap Pressure

### 9.1. Enabling Unified Logging on JDK 9+

Example:

~~~bash
-Xlog:gc*,gc+heap=debug,safepoint=info:file=/secure/jvm-logs/gc.log:time,uptime,level,tags
~~~

Maintain log rotation and size limits appropriate for the runtime. Tag names and log levels can vary by JDK; verify on the actual binary.

### 9.2. Logging on JDK 8

Common configuration example:

~~~bash
-XX:+PrintGCDetails
-XX:+PrintGCDateStamps
-Xloggc:/secure/jvm-logs/gc.log
-XX:+UseGCLogFileRotation
-XX:NumberOfGCLogFiles=5
-XX:GCLogFileSize=20M
~~~

Flags and rotation behavior depend on update version/vendor. Verify supported flags before rollout.

### 9.3. Reading Trends

Monitor:
- Heap occupancy before/after GC.
- Young/old generation or corresponding collector regions.
- GC frequency and duration.
- Promotion/tenuring and old occupancy.
- Full GC or concurrent cycles.
- Allocation/evacuation failures if reported in logs.
- Safepoint duration and application pause times.

A single Full GC does not prove a leak. What matters is how much heap is reclaimed and the post-GC occupancy trend across multiple cycles.

## 10. Collecting Histograms and Heap Dumps

### 10.1. Class Histogram

You can inspect instance counts and total shallow size by class:

~~~bash
jcmd <pid> GC.class_histogram
~~~

Histograms help find classes with large instance counts or shallow sizes. The impact can be significant, and some collection modes may trigger GC or pause the process; check command impact on the JDK in use.

Histograms do not fully show which objects hold which objects. Use them for orientation, then analyze a heap dump if needed.

### 10.2. Intentional Heap Dumps

~~~bash
jcmd <pid> GC.heap_dump /secure/jvm-dumps/incident.hprof
~~~

Or use jmap if supported by the JDK/runtime:

~~~bash
jmap -dump:format=b,file=/secure/jvm-dumps/incident.hprof <pid>
~~~

Heap dumps can cause pauses, heavy I/O, and consume disk space. Verify options, impact, and permissions for your JDK. Do not take repeated frequent dumps on an already unstable process.

### 10.3. On-OOME Dumps vs. Manual Dumps

Automatic dumps preserve state near the time of OOME. Manual dumps taken earlier can help compare across points in time. Both have distinct value; record timestamp, PID, build, JDK, and collection reason in a manifest.

## 11. Analyzing Heap Dumps with Eclipse MAT

A basic analysis workflow:

1. Open the HPROF file in Eclipse Memory Analyzer (MAT).
2. Inspect the overview and histogram to find classes with high instance counts/shallow sizes.
3. Inspect the dominator tree to identify objects holding the largest retained heap.
4. Open paths to GC roots to find the reference chains keeping objects alive.
5. Inspect object owners and lifecycles.
6. Compare dumps from different timestamps if available.
7. Map the object graph back to code paths and business logic.

### 11.1. Shallow Size and Retained Heap

Shallow size is the size of the object itself. Retained heap is the amount of heap that could be freed if that object and the objects reachable only through it were no longer held.

A Map can have a small shallow size yet huge retained heap because it holds hundreds of thousands of entries and downstream objects. Therefore, sorting a histogram only by shallow size can miss major dominators.

### 11.2. GC Roots

Common roots:
- Static fields of loaded classes.
- Local references on stacks of live threads.
- JNI global references.
- Active threads and thread contexts.
- Certain internal JVM references or system class loaders.

The path from a GC root to an object explains why the collector could not reclaim it. Determine which references are valid by business logic and which should have been cleared.

### 11.3. Reading Reference Paths

Example:

~~~text
GC Root
  -> ApplicationClass.cache
  -> ConcurrentHashMap
  -> CacheEntry
  -> UserSession
  -> LargePayload
~~~

If sessions have expired yet remain inside a cache without eviction, the reference path reveals the owner retaining the data. Fix lifecycle/eviction rather than immediately increasing heap.

## 12. Common Memory Leak Patterns

### 12.1. Unbounded Static Collections

A static Map/List storing every request or session retains objects for the lifetime of the class loader. Enforce size limits, TTL, eviction, and monitor hit/miss/entry counts.

### 12.2. Caches Without Eviction

Caches can grow with key cardinality. Configure maximum size/weight, TTL, admission policies, and metrics. TTL alone is insufficient if cleanup never runs or entries remain held by other references.

### 12.3. Unregistered Listeners/Callbacks

Objects register listeners on a singleton/event bus without unregistering when their lifecycle ends. The registry retains the listener, and the listener retains the entire component object graph.

Design explicit close/unregister logic and test repeated component creation/destruction.

### 12.4. Uncleaned ThreadLocals

Thread pools reuse workers. ThreadLocal values can outlive a request and retain large objects.

When the lifecycle requires it, call remove in a finally block:

~~~java
try {
    context.set(requestContext);
    handleRequest();
} finally {
    context.remove();
}
~~~

Do not merely set the value to null if the goal is to remove the ThreadLocal entry from the thread's map; call remove when appropriate.

### 12.5. Unbounded Queues, Futures, and Tasks

Executor queues, pending CompletableFutures, retry queues, or message buffers can retain large payloads. Set queue capacities, backpressure, timeouts, cancellation, and overload policies.

A growing queue is not necessarily a leak if consumers are simply slow; however, without bounds, it can lead to heap OOME.

### 12.6. Class Loader Retention

Plugins, application redeploys, or hot reloads can create new class loaders while old class loaders stay reachable through ThreadLocals, static registries, threads, JDBC drivers, or MBeans. Class metadata and objects belonging to old class loaders cannot be reclaimed.

Check class loader counts, loaded/unloaded classes, and GC root paths. Close resources and unregister threads/drivers/MBeans upon undeploy.

### 12.7. JNI Global References

Native code can retain JNI global references longer than needed. Java objects remain reachable even though the application no longer uses them. Audit native lifecycles and corresponding DeleteGlobalRef calls.

## 13. JFR for Distinguishing Allocation Churn and Retention

JFR can provide:
- Allocation samples and stacks where objects were created.
- Thread/CPU activity.
- GC events and heap summaries.
- Old object sampling if supported by the JDK/event configuration.
- Exceptions and application-defined events.

Recording example:

~~~bash
jcmd <pid> JFR.start name=heap-investigation settings=profile duration=120s filename=/secure/jfr/heap-investigation.jfr
jfr summary /secure/jfr/heap-investigation.jfr
~~~

Allocation profiles answer "where and how frequently are objects allocated?" Heap dumps/dominator trees answer "which objects are still retained and who holds them?" These are different questions, so combining both is often necessary.

Event coverage, thresholds, and overhead depend on JDK/settings. Inspect the event list and recording configuration; do not assume every JDK enables old-object events in the default profile.

## 14. Measuring Live-Set Growth Across Multiple Cycles

To verify a leak, use a repeatable workload:

1. Start baseline and candidate in separate processes.
2. Warm up using the same protocol.
3. Run the same request mix, payloads, and offered load.
4. Drain queues and wait for quiescence.
5. Record post-GC occupancy, histograms, or appropriate snapshots.
6. Repeat for at least several cycles of equal duration.
7. Compare growth slopes and retained objects across cycles.

Example table:

| Cycle | After-GC live set | Queue depth after drain | Cache entries |
|---|---:|---:|---:|
| 1 | 420 MiB | 0 | 18,000 |
| 2 | 435 MiB | 0 | 24,000 |
| 3 | 451 MiB | 0 | 30,000 |
| 4 | 468 MiB | 0 | 36,000 |

The hypothetical table shows live set and cache entries rising together after each cycle. This is a signal to investigate, not standalone proof that the cache is root cause; confirm with heap dump and GC-root paths.

### 14.1. Calculating Growth Slope

If L_n is the post-GC live set after cycle n:

~~~text
growth slope = (L_n - L_1) / (n - 1)
growth per request = retained growth / completed requests
~~~

Use consistent units, workload, and measurement method. If the baseline has warm-up growth, separate warm-up from measurement cycles.

### 14.2. Identifying a Plateau

A bounded cache may grow over several cycles and then plateau. An unbounded leak typically continues growing as request count or cycle count rises.

A small slope does not automatically indicate a leak; account for measurement noise, class loading, JIT, cache warm-up, and collector behavior. Use multiple runs and compare trends rather than a single number.

## 15. Heap Sizing and Container Headroom

### 15.1. Xmx Is Not Total Process Memory

Process memory also includes:
- Java heap.
- Metaspace and compressed class space.
- Code cache.
- Thread stacks.
- Direct/mapped buffers.
- Native libraries and allocators.
- JVM internal/native structures.
- Memory mappings, shared libraries, and OS-charged container memory.

If the container memory limit is 2 GiB, setting Xmx=2 GiB leaves no room for other regions. The process can be OOM-killed even before the heap reaches Xmx.

### 15.2. Budgeting

A conceptual model:

~~~text
container memory budget
  >= max heap
   + metaspace/code cache
   + thread stacks
   + direct/native buffers
   + JVM/native library overhead
   + safety headroom
~~~

Measure RSS/PSS, cgroup memory.current, and memory.events under real workloads. Do not apply a fixed Xmx percentage to all applications; it depends on thread count, direct buffers, native agents, collector, and workload.

### 15.3. When Should You Increase Xmx?

Increasing heap is only justified when:
- The live set is valid and stable.
- There are no unexpected retention paths.
- The container/host has sufficient memory headroom.
- GC pauses and latency remain within SLO.
- Capacity planning proves the workload needs a larger heap.

If the live set grows continuously due to a leak, increasing Xmx only delays the OOME and makes the incident happen later.

## 16. Distinguishing Heap OOME from Data Leaks and Protecting Dumps

A data leak occurs when sensitive data is accessed or disclosed beyond authorized boundaries. Heap dumps can contain passwords, tokens, cookies, private keys, PII, and payloads. Core dumps can also contain native buffers and process secrets.

During investigation:
- Store dumps in encrypted storage with restricted access.
- Record incident ID, timestamp, build, JDK, PID, and checksum.
- Do not attach HPROF files to public tickets or send them to unapproved external services.
- Grant access scoped by incident and time limit.
- Rotate secrets if credentials may have appeared in an exposed dump.
- Delete copies, backups, or object versions per retention policy.

Distinguish:
- Heap OOME is an availability/resource failure.
- Memory leak is a retention cause that can lead to OOME.
- Data leak is a confidentiality incident.
- A dump can be evidence for investigating a memory leak while simultaneously being a source of a data leak if mishandled.

## 17. Investigation Example: Heap OOME from an Unbounded Cache

An API starts throwing Java heap space after a few hours. GC logs show Full GC reclaims very little heap. The histogram shows many CacheEntry and UserSession instances.

Workflow:
1. Verify the OOME is Java heap space, not a container OOM-kill.
2. Record Xmx, container limit, RSS/PSS, and GC logs.
3. Capture a heap dump in protected storage.
4. Use MAT to inspect the dominator tree.
5. Discover ApplicationCache holds many CacheEntry instances via a static ConcurrentHashMap.
6. Open paths to GC roots and confirm the static field is the owner.
7. Check TTL/eviction; discover entries are never removed.
8. Fix the cache with a maximum size/weight and eviction policy.
9. Run the same workload for multiple cycles.
10. Confirm post-GC live set reaches a plateau and cache entry count does not grow unboundedly.

Do not conclude the cache is root cause from the histogram alone. GC-root paths and reproduction confirm ownership.

## 18. Common Mistakes

| Mistake | Why it is wrong | Better practice |
|---|---|---|
| Every Java heap space error is a memory leak | Heap may be undersized, experiencing a burst, or holding a valid live set | Measure post-GC and analyze retained heap |
| Looking only at pre-GC used heap | Allocation churn makes readings fluctuate | Compare post-GC across the same phase |
| Immediately increasing Xmx | Can mask a leak and exceed container limits | Identify live set and memory budget |
| Looking only at the histogram | Does not show what retains objects | Use dominator tree and paths to GC roots |
| Treating non-decreasing RSS as a leak | Allocator/collector may retain memory for reuse | Check object reachability and plateau |
| Calling System.gc() to confirm a leak | GC does not guarantee reclaiming all objects or returning memory to OS | Use dumps, GC evidence, and repeated cycles |
| Disabling GC overhead limit | Can prolong thrashing | Fix retention/allocation or sizing |
| Ignoring container OOM-kills | JVM may not have time to throw OOME | Check cgroup memory.events and exit status |
| Taking dumps repeatedly | Causes pauses/I/O and fills disk | Have a capture plan and disk budget |
| Sharing HPROF without controls | Dumps can contain credentials/PII | Encrypt, enforce least privilege, and set retention |
| Fixing a cache and running only a smoke test | Misses cumulative leaks | Run repeated-cycle/soak tests |

## 19. OOME Investigation Report Template

~~~text
Incident ID:
Service / build / image digest:
JDK vendor/version/build:
OS / container / CPU and memory limits:
JVM flags / Xms / Xmx / collector:

Failure:
  Exact OOME message:
  Timestamp / timezone:
  Exit status / restart count:
  Java OOME or OS/container OOM-kill:

Workload:
  Request mix / payload:
  Offered load / achieved throughput:
  Warmup / measurement duration:
  Repeated cycle count:

Heap and GC:
  Used / committed / max:
  After-GC live set per cycle:
  GC frequency / pause / Full GC:
  Allocation rate:
  GC log artifact:

Heap analysis:
  Histogram top classes:
  Dominator:
  Retained heap:
  GC root path:
  Suspected owner/lifecycle:
  Heap dump path / checksum:

Other resources:
  RSS/PSS:
  Metaspace / code cache:
  Direct buffer:
  Thread count / stack:
  Cgroup memory.events:

Hypothesis:
Evidence supporting:
Evidence against:
Fix:
Acceptance thresholds:
Candidate repeated-cycle results:
Data sensitivity / artifact access:
Decision: CONFIRMED / REJECTED / INCONCLUSIVE
Rollback / next action:
~~~

Clearly separate observations, hypotheses, and conclusions. Do not include secrets or personal data from dumps in the report.

## 20. Checklist for Handling Heap OOME and Verifying Leaks

- [ ] Record the verbatim OOME message and timestamp.
- [ ] Distinguish Java heap OOME from Metaspace/direct/native/thread OOME.
- [ ] Check whether the process was container/OS OOM-killed.
- [ ] Record Xms/Xmx, collector, and container memory limit.
- [ ] Collect GC logs and post-GC occupancy trends.
- [ ] Record allocation rate, throughput, p95/p99, and error rate.
- [ ] Check heap/native/thread/direct buffer headroom.
- [ ] Capture a histogram while accounting for impact.
- [ ] Capture a heap dump when needed and protect the artifact.
- [ ] Analyze dominator tree, retained heap, and paths to GC roots.
- [ ] Identify the owner/lifecycle of suspected objects.
- [ ] Run repeated workloads with consistent drain/quiescence.
- [ ] Calculate growth slope and check for a plateau.
- [ ] Fix the proven retention or sizing cause.
- [ ] Re-run the same workload and verify the bottleneck did not merely shift.
- [ ] Protect, audit, and delete artifacts per retention policy.

## 21. Key Takeaways

Heap OOME signals that the JVM cannot satisfy allocations in the Java heap; it does not by itself prove a memory leak. A memory leak consists of objects no longer needed that remain reachable from GC roots. A data leak is unauthorized exposure of data, which is a different kind of security incident.

Distinguish cases using GC logs, post-GC live set, allocation rate, histograms, heap dumps, dominator trees, and paths to GC roots. Histograms show which classes account for many objects; dominators and GC-root paths show who retains them. JFR allocation samples show where objects are created, while heap dumps show which objects remain alive.

Measure across multiple equivalent workload cycles with warm-up, drain, and quiescence. Leaks typically exhibit continuously rising retained/live-set growth; cache warm-ups plateau; allocation churn can be high while the live set remains stable. Calculate growth slope and bytes/request to compare baseline and candidate.

Set Xmx within a container memory budget that leaves room for Metaspace, code cache, thread stacks, direct/native memory, and safety headroom. Increase heap only when the live set is valid, stable, and capacity permits. Heap dumps must be protected as sensitive data. Confirm a fix only when repeated-cycle tests show the live set plateaus and latency, throughput, error rates, and resource budgets meet criteria.