# Garbage Collection, Pause Times, and Request Latency

A Java application running on **Apache Tomcat** can process thousands of HTTP requests quickly and then suddenly experience a batch of requests taking hundreds of milliseconds or several seconds. Those requests do not necessarily execute slow SQL, the network is not necessarily failing, and average CPU may look normal. One cause to examine is **Garbage Collection (GC)**, especially **Stop-The-World (STW)** intervals when Java application threads temporarily cannot continue executing work.

Seeing GC does not mean there is a bug: **GC is the JVM's normal memory management mechanism**. A performance problem arises when pause duration, collection frequency, allocation rate, CPU spent on GC, or memory exhaustion pushes request latency and throughput past acceptable thresholds. Conversely, a slow request does not prove GC is the culprit; Tomcat workers may be waiting on a JDBC pool, I/O, locks, or a proxy.

This lesson belongs to the **Memory and JVM** chapter of module `RUNTIME_SERVLET_CONTAINER_TOMCAT` — covering Tomcat architecture and operations as a servlet container for Java web applications, from Connectors, Servlet lifecycle, classloaders, and WARs to sessions, JNDI, TLS, logging, monitoring, performance, and production troubleshooting. The focus is on understanding **how garbage collection works, how much GC pauses impact requests, how to measure them, and how to tune with evidence**, rather than tweaking JVM flags at random.

Examples assume standalone Tomcat running on a modern JDK. JVM syntax, collectors, and metrics vary across **JDK 8, 11, 17, 21, and newer releases**, as well as JVM distributions. When operating in production, check against your exact JDK build and environment; do not copy flags from this guide verbatim to production.

## 1. Learning Objectives

After this lesson, the reader will be able to:

1. Distinguish Java heap, metaspace, direct/native memory, thread stacks, and process/container memory.
2. Describe object allocation, object reachability, young/old generations, and JVM collection types.
3. Explain **STW pauses**, safepoints, concurrent GC, and why "concurrent" does not mean "never pauses."
4. Distinguish pause duration, GC frequency, total GC time, allocation rate, heap occupancy, and promotion.
5. Relate GC/safepoint pauses to HTTP request latency, worker threads, queueing, and p95/p99/p99.9.
6. Collect and interpret GC unified logging, JFR, JMX, `jcmd`, and `jstat` as supported by the JDK.
7. Differentiate G1, Parallel GC, ZGC, and Shenandoah by throughput/latency goals and support level.
8. Understand the roles of `-Xms`, `-Xmx`, `-XX:MaxGCPauseMillis`, and container memory limits.
9. Recognize allocation pressure, memory leaks, classloader leaks on WAR redeploy, humongous objects, and `OutOfMemoryError` risks.
10. Design load tests and GC-latency troubleshooting runbooks with guardrails and before/after comparisons.

## 2. JVM Memory Model: Heap Is Not All of Tomcat's RAM

Tomcat is a JVM process. The memory seen by the operating system/container consists of more than the Java heap.

~~~mermaid
flowchart TD
    P[Tomcat JVM process memory] --> H[Java heap]
    P --> M[Metaspace / class metadata]
    P --> CS[Code cache / JIT]
    P --> TS[Thread stacks]
    P --> N[Native libraries / JVM structures]
    P --> B[Direct ByteBuffers and other off-heap]
    H --> Y[Young generation / short-lived objects]
    H --> O[Old generation / long-lived objects]
    P --> OS[OS and container memory accounting]
~~~

The diagram illustrates **types of memory regions**, not fixed partitions of predetermined sizes. With newer garbage collectors, generations and region/heap organization can differ; do not apply the Young/Old diagram identically to every collector.

| Region | What does it hold? | Typically associated with |
|---|---|---|
| **Java heap** | Objects/arrays managed by JVM GC | Allocation rate, young/mixed/full GC, Java heap OOM |
| **Metaspace** | Class metadata, classloaders | WAR redeploy, dynamic class generation, metaspace OOM |
| **Code cache** | Machine code compiled by JIT | JIT activity, code cache pressure |
| **Thread stacks** | Call stacks and stack frames of threads | Tomcat workers count, app executors, native OOM |
| **Direct/off-heap buffers** | Buffers outside Java heap, NIO/TLS/network | `ByteBuffer` allocation, direct memory OOM |
| **Native JVM/OS memory** | GC structures, libc, threads, internal caches | RSS/container OOM even when heap has free space |

### 2.1. Heap Usage Differs from Process RSS

- **Heap used:** heap memory currently holding live/in-use objects as measured by the JVM.
- **Heap committed:** heap area the JVM has committed and can use; does not mean all of it holds live objects.
- **Heap max:** configured/computed heap limit, typically related to `-Xmx`.
- **RSS / resident memory:** physical memory currently resident per OS measurement; includes non-heap/native memory and is affected by mappings/sharing.
- **Container memory usage:** depends on cgroup and meter definitions; can include caches or components outside the Java process.

Never conclude "40% heap is free so the container cannot OOM." A Tomcat JVM with `-Xmx=2g` can still consume more than 2 GiB RAM due to direct buffers, metaspace, stacks, and JVM/native overhead. Conversely, rising RSS is not automatically a **Java object leak**.

### 2.2. Memory Flow from a Request

A Tomcat request can allocate:

- HTTP headers/path/cookie strings and parsing objects.
- JSON/XML request/response DTOs and buffers.
- Collections, temporary caches, template rendering objects.
- Database result rows converted into entities.
- Compression/TLS/network buffers.
- Objects retained in `HttpSession`, caches, or queues.

Short-lived objects can be reclaimed quickly; objects held by sessions/caches/static references can survive long and grow the **live-set**. GC tuning cannot "clean up" objects that remain reachable via valid JVM references.

## 3. How Does Garbage Collection Reclaim Objects?

Under reachability rules, an object becomes eligible for collection when no longer reachable from relevant roots (threads, static fields, JNI references, classloader roots, etc.) per the active GC algorithm. GC does not merely count local variables, nor is it guaranteed to run precisely when code calls `System.gc()`.

### 3.1. Allocation and Survival

~~~mermaid
flowchart LR
    R[HTTP requests] --> A[Allocate objects]
    A --> S{Objects still reachable?}
    S -->|No| G[Eligible for reclamation]
    S -->|Yes| L[Live objects survive GC]
    L --> P[May remain / age / be moved]
    P --> O[Long-lived live set]
    G --> F[Memory becomes reusable]
~~~

In generational collectors, many short-lived objects are created in the young region and die soon after; objects surviving collection cycles can be retained/moved/promoted per collector policy. Details such as eden, survivor, old regions, region relocation, and generations depend on the collector/JDK.

**Do not treat young GC as a bug.** A normal application serving many requests allocates many objects and collects frequently. The real question is whether allocation volume, pause duration, and latency/SLO impact are reasonable.

### 3.2. The Generational Hypothesis

The common observation is that most objects die young while a few live long. Generational collectors optimize reclamation by focusing on short-lived groups. However, do not assume every JVM/collector is generational or that every object surviving two GCs is "old": those are implementation details.

### 3.3. Common Types of GC Events

| Term | Simple description | What to measure |
|---|---|---|
| Young collection | Reclaims objects in the young region/role | Pauses, reclaimed bytes, frequency |
| Mixed collection (G1) | G1 collects young plus selected old regions | Pauses, old occupancy, evacuation |
| Concurrent marking/relocation | GC performs part of its work alongside application threads | CPU overhead, phases, and STW components |
| Full GC | Broad collection, usually a serious warning for low-latency targets | Trigger cause, pauses, post-GC memory |
| Reference processing | Handles soft/weak/phantom references per GC | Pause/workload impact |
| Safepoint | Coordination point for the JVM to perform consistent operations | Time-to-safepoint and operation duration |

Do not lump every long pause under the term "Full GC": a G1 evacuation pause, a non-GC safepoint, and a concurrent collector phase each have distinct meanings.

## 4. Stop-The-World and Safepoints

**STW** is an interval during which Java application threads (mutator threads) are paused so the JVM can perform work requiring a consistent state, often GC-related though not exclusively GC.

Example of a running request:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat Servlet worker
    participant G as JVM GC
    participant DB as Database
    C->>T: GET /orders/42
    T->>DB: Query order
    DB-->>T: Query completed
    G->>T: Stop-the-world safepoint
    Note over T,G: Java request processing pauses
    G-->>T: Mutators resume after pause
    T-->>C: HTTP 200
~~~

In this example the DB query has completed, yet the Tomcat worker cannot proceed to serialize/send the response until the STW pause finishes. On the client timeline, the pause can inflate total latency. However, the exact increase depends on **pause timing**, what the thread was doing, proxy/network buffering, and how many requests were affected.

### 4.1. Safepoints Are Not Only for GC

The JVM may require safepoints for various operations such as certain deoptimizations or other runtime activities, depending on the JDK. Observe both GC logs and **safepoint logs** to distinguish:

- Time spent waiting for threads to reach a safepoint/synchronization.
- Time spent by the JVM performing the operation at the safepoint.
- Operation type—whether it is GC or not.

If GC pause events are short while total safepoint time is long, do not assume the garbage collector has a bug. Inspect time-to-safepoint and the real cause.

### 4.2. Concurrent GC Still Has STW Pauses

A collector labeled **concurrent/low-pause** performs much of its work concurrently with application threads, typically reducing certain pauses. Yet there can still be short STW phases plus CPU/memory-barrier overhead or concurrent work costs. **"Concurrent" does not mean "zero GC overhead," "no request is ever slow," or "no CPU headroom needed."**

### 4.3. Pause Time and Application Throughput

GC affects performance through at least three mechanisms:

1. **STW latency:** application threads do not run Java work during pauses.
2. **Concurrent CPU contention:** GC threads compete for CPU with application threads.
3. **Allocation/heap pressure:** CPU/cache/memory bandwidth, promotion, and memory retention increase work and risk GC falling behind.

Two collectors with different pause distributions can yield different throughput. A collector with smaller pauses that burns more concurrent CPU does not automatically deliver better total performance for a CPU-bound application.

### 4.4. `System.gc()` Is Not a Per-Request Heap Cleanup Solution

`System.gc()` is a hint/suggestion to the JVM and can trigger expensive GC activity depending on the collector/flags/version. Do not call it periodically from a Servlet or after each batch to "reduce lag"; it can worsen pauses and cannot reclaim still-reachable objects.

If explicit GCs appear in logs, investigate which library/tool/JMX call triggered them and consider appropriate JVM policies after verification.

## 5. How Do GC Pauses Enter p95/p99 Latency?

To understand tail latency, separate three measurements:

- **End-to-end request latency:** time from client/load balancer until receiving the result; includes queueing, network, Tomcat, and downstream.
- **Application/request processing time:** time measured by Tomcat/application, which may include CPU, blocking I/O, locks, and GC-related delays.
- **GC pause time:** duration of a GC/safepoint operation per JVM logging, not a request timer.

A single `180 ms` pause can hit multiple concurrent requests. Yet **you cannot simply add GC pause p99 to request p99** to predict final p99; the two distributions are not sample-paired and quantiles do not add linearly in general.

### 5.1. Illustrative Timeline

~~~text
Time (ms)    0      50     100    150    200    250    300
             |------|------|------|------|------|------|

Request A:   [work =======][STW GC pause ===][work][response]
Request B:         [waiting/dispatch][STW GC pause ===][work]
Request C:                [queued during STW =======][work]

GC:                       [  120 ms pause  ]
~~~

Pause timing determines the impact on each request. A request finishing before the pause is untouched; a request arriving during the pause waits for the JVM/worker to resume. With asynchronous I/O, some OS/network activity can still progress while Java mutators are paused, so **do not assume the entire wall-clock pause adds identically to every request**.

### 5.2. Observing p50, p95, p99, and p99.9

| Situation | P50 | P95/P99 | What to suspect |
|---|---|---|---|
| Most requests fast, a few hit a long GC pause | Near normal | Clear spike | STW/safepoint tail amplification |
| Short but frequent GC pauses and high concurrent CPU | May rise | May rise | GC CPU overhead/allocation pressure |
| All requests slow alongside rising DB query latency | Rises | Rises | DB/downstream, or GC is secondary |
| RPS rises, Tomcat busy threads/queues grow | Slight or sharp rise | Spike | Saturation/queueing; isolate root |
| GC logs normal, request p99 bad | Normal or rising | Bad | Pool waits, I/O, locks, proxy, client network |

**P99 latency** is a quantile of measured requests within a window/statistic; it does not mean "99% of all requests are always fast." If sampling is used or only successful requests are timed, timeouts—often the worst requests—may be omitted.

### 5.3. Coordinated Omission

A closed-loop load generator may stop sending new requests while the JVM is paused, recording fewer requests during the stall. Resulting p99 figures can look **artificially good** because arrivals that should have occurred during the pause were never measured.

For GC/tail-latency tests, separate arrival rate, completion rate, and client-observed latency; use a load generator capable of handling **coordinated omission** when possible. Do not rely solely on average throughput or server-side handler timers.

### 5.4. Consequences at Proxy and Timeouts

During an STW pause:

1. The Java handler may not finish building or sending the response in time.
2. The reverse proxy still enforces its own upstream timeouts.
3. If pause plus queueing exceeds timeout, the proxy can return `504` or close the upstream connection.
4. Once resumed, Tomcat may continue running handler code even though the client disconnected, depending on framework and cancellation.

Thus a 504 spike **can correlate with** GC, yet a 504 alone does not prove GC. Align timestamps across proxy logs, request traces, GC pauses, and worker concurrency.

## 6. Which GC Metrics Are Truly Useful?

Do not monitor solely "% heap used." A dashboard needs to cover memory, GC activity, and service impact.

| Metric | Definition | Question |
|---|---|---|
| Heap used/committed/max | Heap memory at measurement time | Is the post-GC live-set growing? |
| Allocation rate | Bytes of objects allocated over time | Is each request allocating more objects than before? |
| GC pause duration | STW time distribution of GC events | Do p95/p99/max pauses exceed targets? |
| GC pause time rate | Total pause time in window (properly non-overlapping/bounded) | How much time is the app stopped? |
| GC event frequency | Event count by type over time | Does frequency jump as workload shifts? |
| Post-GC occupancy | Heap still used after an event | Are long-lived objects accumulating? |
| Old/tenured occupancy | Volume of long-lived objects | Is live-set or promotion growing? |
| Promotion/evacuation | Surviving objects moved across regions per collector | Pressure on old generation/regions? |
| GC CPU | CPU spent by GC threads where supported | Is GC competing with app for CPU? |
| Safepoint total/sync time | Time to reach and run safepoints | Are pauses from GC or another operation? |
| Direct buffers/metaspace/native | Non-heap memory | Can container OOM while heap is healthy? |
| Request latency and throughput | p50/p95/p99, RPS, errors | Does user impact align with GC? |

### 6.1. Non-Uniform JMX Attributes

Java platform MBeans provide `MemoryMXBean`, `GarbageCollectorMXBean`, `MemoryPoolMXBean`, and `ThreadMXBean`. `GarbageCollectorMXBean.getCollectionCount()` and `getCollectionTime()` follow API units/semantics, yet collectors may expose multiple MBeans or account concurrent vs pause time differently.

Therefore do not blindly sum collection times across multiple GC MBeans and call it "% STW time." Check the **specific collector**, metric descriptions, and exporter unit conversions. For precision, cross-check GC unified logs/JFR pause events.

### 6.2. GC Pause % Is Not GC CPU %

For instance, if one minute contains 300 ms of non-overlapping STW pauses, the wall-clock pause ratio in that window is roughly **0.5%**, yet GC may burn much more CPU outside those pauses during concurrent work. Conversely, a single 300 ms pause can still breach a strict p99 SLO despite a small average pause ratio.

### 6.3. Is a Heap Sawtooth Normal?

Many applications exhibit heap used rising via allocation and dropping after GC:

~~~text
heap used
   ^
   |     /\       /\        /\
   |    /  \     /  \      /  \
   |___/    \___/    \____/    \____
   +--------------------------------> time
~~~

A sawtooth itself **is not a memory leak**. What warrants suspicion is a **post-GC floor** climbing steadily across cycles under equivalent workload without legitimate cache warm-up or data growth.

## 7. JVM Collectors: G1, Parallel, ZGC, and Shenandoah

The JDK and distribution determine which collectors exist and are supported. Never assume a flag works on Tomcat merely because you saw it in an article for another JVM.

| Collector | General goal | Key traits to note |
|---|---|---|
| **G1 GC** | Balances throughput, heap management, and pause goals | Region-based, young/mixed collections, concurrent marking; still has STW pauses |
| **Parallel GC** | Throughput with parallel STW collection | Can suit batch/throughput-first workloads; pauses can be long with large live sets |
| **ZGC** | Low latency with most work concurrent | Still has STW phases/CPU overhead; generational support depends on JDK |
| **Shenandoah** | Low-pause concurrent collection | Not provided by every JDK distribution; behavior varies by release |

### 7.1. G1 GC

G1 uses regions and coordinates concurrent/stop-the-world phases to manage the heap. Young collections occur regularly; mixed collections reclaim old regions when eligible. When allocation or live-set exceeds heap/CPU capacity, G1 may miss pause targets and hit heavier phases such as evacuation failure or Full GC, depending on the situation.

Signs to watch in logs:

- G1 Evacuation Pause / young normal/mixed events.
- Concurrent mark cycle and completion duration.
- Humongous allocations/regions.
- To-space exhausted / evacuation failure or Full GC.
- Pre/post-event heap occupancy.

Do not switch collectors simply because you see "G1 Young." Evaluate pause distribution against request SLOs.

### 7.2. Parallel GC

Parallel GC generally prioritizes throughput using multiple GC threads during STW phases. If a Tomcat application lacks tight tail-latency requirements, has memory headroom, and wants maximum throughput, it can be an experimental option. For p99-sensitive interactive services, validate pauses carefully since some workloads incur long STWs.

### 7.3. ZGC

ZGC is designed to reduce pause durations via concurrent processing. On **JDK 21**, **Generational ZGC** is supported under that version's flags, while newer JDKs may change options/defaults. Therefore do not mechanically copy a JDK 21 `-XX:+ZGenerational` flag to every other JDK release; check the **running JDK's** flags/docs.

ZGC does not inherently make application code use less CPU, nor does it fix memory leaks. High-allocation applications need CPU for concurrent GC; if cgroup CPU limits are too tight, GC can fall behind or application throughput can drop.

### 7.4. Shenandoah

Shenandoah performs extensive concurrent GC work to shrink pauses; availability and configuration depend on OpenJDK build/vendor/version. Do not assume "having Java 17 guarantees Shenandoah" without checking the JVM distribution.

### 7.5. Choose Collectors by SLO, Not by Name

Criteria:

1. Request SLOs and tail-latency goals (e.g., max p99, error budget).
2. Heap/live-set size, allocation rate, and object survival.
3. CPU headroom for concurrent work and container quota.
4. Required throughput, startup/warm-up behavior.
5. Organizational instrumentation/observability and operational readiness.
6. JDK version, vendor support, and rollout/rollback.

Compare collectors only when **workload, JDK, heap/container limits, and load shape are comparable**, and accept that switching collectors can change CPU/RSS even as pauses drop.

## 8. Key JVM Flags: `Xms`, `Xmx`, and Pause Targets

JVM flags must be set at **Java process startup**, before Tomcat launches. A WAR application cannot change JVM max heap by editing `web.xml` or setting a random system property.

### 8.1. Common Flags

| Flag | Meaning | Notes |
|---|---|---|
| `-Xms` | Initial heap size | Does not imply fixed committed/RSS throughout lifetime |
| `-Xmx` | Maximum Java heap size | Not the total process memory limit |
| `-XX:+UseG1GC` | Selects G1 when supported by JDK | May already be default depending on JDK/ergonomics |
| `-XX:MaxGCPauseMillis=N` | Soft goal for collectors like G1 | **Not an SLA**; JVM does not guarantee every pause < N |
| `-XX:+UseParallelGC` | Selects Parallel GC when supported | Usually requires benchmarking throughput vs latency |
| `-XX:+UseZGC` | Selects ZGC when supported | Behavior/flags vary by JDK version |
| `-XX:+UseShenandoahGC` | Selects Shenandoah when supported by build | Do not apply if JVM lacks it |
| `-Xlog:gc...` | Unified GC logging on JDK 9+ | Syntax differs from JDK 8 logging |
| `-XX:+HeapDumpOnOutOfMemoryError` | Generates dump on certain OOM conditions | Large/sensitive file; may not run on OS kill |

These flags **should not all be pasted together**. Pick only one supported collector and matching goals/options; never combine `UseG1GC`, `UseParallelGC`, and `UseZGC` in one JVM.

### 8.2. `MaxGCPauseMillis` Is a Goal, Not a Deadline

G1 uses `MaxGCPauseMillis` to guide pause work size vs throughput. If set unrealistically low given a large live-set or tight CPU/heap, GC may burn significant effort or miss the goal. There is no guarantee every GC pause stays under that number.

If an SLO requires `p99 < 200 ms`, do not assume `-XX:MaxGCPauseMillis=20` guarantees request p99 < 200 ms. Requests also depend on SQL, proxy queues, network, CPU, locks, and other GC/safepoint phases.

### 8.3. Is `Xms` Equal to `Xmx` Always Better?

Configuring `-Xms` equal to `-Xmx` can avoid certain heap expansions/contractions and stabilize behavior for some workloads, yet it can also hold more committed memory than needed, hurt container density, and does not directly fix allocation hotspots.

Decisions should weigh:

- Post-GC live-set/old occupancy and genuinely needed free heap.
- CPU/GC pause/throughput under target load.
- Container memory limit and non-heap/native headroom.
- Startup/commit/resident memory behavior.
- Selected garbage collector and how it returns memory to the OS.

Do not treat "`Xms=Xmx`" as a mandatory rule for every production JVM.

### 8.4. Lab JVM Options Example

~~~bash
# For JDKs supporting Unified Logging; illustrative options only.
export CATALINA_OPTS="-Xms512m -Xmx1536m -XX:+UseG1GC \
 -XX:MaxGCPauseMillis=200 \
 -Xlog:gc*,safepoint:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20M"
~~~

This is a **lab fragment**, not a complete startup script. Do not paste `export` into the console of an already-running JVM expecting its current heap to change. On Windows, shell/batch syntax differs; use `setenv.bat` with Windows escaping/quoting rules.

In standalone Tomcat, JVM options typically go in `$CATALINA_BASE/bin/setenv.sh` or `setenv.bat`, or in service-manager/container deployment manifests as appropriate. Do not edit the distribution's `catalina.sh` if an official configuration mechanism exists; avoid upgrade conflicts.

**Note on `CATALINA_OPTS` vs `JAVA_OPTS`:** `CATALINA_OPTS` typically applies to the Tomcat start/run JVM, while `JAVA_OPTS` can apply to multiple scripts/tools. Under systemd/service wrappers or container images, these variables might not be read if the startup path differs. Verify the **effective JVM command line/flags**.

### 8.5. Checking Effective Flags

Example on a JVM where `jcmd` is authorized:

~~~bash
jcmd <PID> VM.command_line
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
~~~

These commands require appropriate attach permissions, JDK tools installed, matching user/privileges, and attach not disabled. Output varies across builds/versions. Do not paste sensitive data into public tickets; command lines or system properties can expose secrets.

## 9. Enabling GC Logging in a Controlled Way

To identify pause causes, **GC logs with timestamps, uptime, levels, and tags** are often primary evidence. On JDK 9+, Unified Logging supports `-Xlog`.

### 9.1. Example Logging for GC and Safepoints

~~~text
-Xlog:gc*,safepoint:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Set at JVM startup; writes files subject to file permissions and disk space. Depending on JDK/vendor, `gc*` tags can produce significantly more volume than `gc`, so measure overhead/storage. You can choose a narrower scope and enable detailed debug logging during short investigation windows.

Lower-volume example:

~~~text
-Xlog:gc,safepoint:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=10,filesize=10M
~~~

Coordinate JVM log rotation with log collectors/file management: do not let an agent and the JVM rotate/delete the same files incompatibly. Never write GC logs to a tiny filesystem or a publicly downloadable webroot.

### 9.2. Illustrative G1 Log Sample

~~~text
[2026-11-28T12:00:05.123+0700][125.456s][info][gc,start] GC(37) Pause Young (Normal) (G1 Evacuation Pause)
[2026-11-28T12:00:05.155+0700][125.488s][info][gc] GC(37) Pause Young (Normal) (G1 Evacuation Pause) 900M->590M(1536M) 32.0ms
~~~

These lines **illustrate the format**, not real server output. You can read:

- `GC(37)` is the event ID per JVM format.
- `900M->590M(1536M)` illustrates pre/post used heap and reported heap capacity for the event.
- `32.0ms` is the duration logged for this GC pause per collector/tags.
- Timestamp/uptime helps place the event on the request latency timeline.

Do not conclude "GC permanently saved 310 MB of heap" from one line: heap occupancy continues shifting with requests/caches/live-set, and uncollected regions may remain.

### 9.3. Illustrative Safepoint Log Sample

~~~text
[2026-11-28T12:00:05.156+0700][125.489s][info][safepoint] Safepoint "G1CollectForAllocation", Reaching safepoint: 1.2ms, At safepoint: 32.5ms, Total: 33.7ms
~~~

Operation/field names vary by JDK, and the sample above only illustrates **how to read** the two parts: time to reach safepoint and time at safepoint. Do not assume every safepoint event is GC, nor add this GC line and safepoint line as two separate pauses if they describe the same operation.

### 9.4. Synchronizing Timestamps and Time Zones

Proxy logs may use local timezone, JVM logs have ISO timestamps/uptime, and traces use UTC. To correlate:

- Use NTP/clock sync across nodes.
- Know whether a GC event timestamp indicates **start or end** per tag.
- Convert everything to UTC or one unified time base.
- Keep JVM uptime as well when verifying events across restarts.
- Calculate intervals properly when log lines describe phases of the same event.

If a node's clock drifts by a few seconds, an appearance that "the GC pause happened after the 504" may be clock skew rather than causality.

### 9.5. JDK 8 Does Not Support All These Options

JDK 8 typically uses flags like `-XX:+PrintGCDetails` or `-Xloggc:...` depending on distribution and version, not JDK 9+ `-Xlog:gc*`. **Do not copy one GC logging snippet** across major JDK versions without testing in staging. Upgrading to a supported modern JDK provides unified logging/JFR and major GC improvements.

## 10. JFR: Connecting GC, Allocations, CPU, and Threads

**Java Flight Recorder (JFR)** provides a JVM event timeline showing GC pauses alongside CPU, allocations, safepoints, thread stalls, and application activity.

### 10.1. Capturing a Time-Bounded Recording

~~~bash
# Check JFR availability and active recordings
jcmd <PID> JFR.check

# Start a bounded recording in staging
jcmd <PID> JFR.start name=tomcat-gc-diagnosis settings=profile duration=90s filename=/tmp/tomcat-gc-diagnosis.jfr
~~~

Commands are illustrative; adjust options per JDK version/permissions. `settings=profile` typically captures more events than lightweight configs, so evaluate overhead and production scope. Recordings contain class metadata, allocation stacks, and potentially sensitive data; store them securely and never upload to external services.

### 10.2. Useful Events and Questions

| Event type | Question |
|---|---|
| Garbage collection events | What is the collector doing? Event duration and cause? |
| GC pauses/phases | STW portion vs concurrent work? |
| Allocation in new TLAB / outside TLAB | Which call stacks allocate heavily? |
| Object count/heap statistics (when present) | Live-set and class/object patterns? |
| CPU load / execution samples | Concurrent GC CPU or application hotspot? |
| Java monitor enter / thread park | Is there lock/starvation alongside GC? |
| Socket read/write | Do I/O waits match request latency? |
| Thread start/end | Is there thread churn or a leak? |

Event availability/field names depend on JDK and JFR settings. A JFR recording **does not capture every single allocation**; sample-based allocation events pinpoint hotspots, yet you should not infer exact per-object byte totals from samples without understanding statistical semantics.

### 10.3. Combining JFR with GC Logs

GC logs excel at detailed collector events, heap occupancy, causes, and safepoints. JFR excels at correlating timelines, allocation stacks, CPU work, and thread waits. The two **complement each other**; you do not need to run both at maximum detail continuously in production.

If JFR allocation stacks point to `ObjectMapper.writeValueAsString` creating huge byte arrays, inspect response payload sizes and serialization paths. Reducing allocations can lower young GC frequency, yet always re-measure application throughput, heap/live-set, and response latency.

## 11. `jcmd`, `jstat`, JMX, and OS Metrics

### 11.1. Relatively Lightweight Observation Commands

~~~bash
# JVM heap metadata snapshot, not a full heap dump
jcmd <PID> GC.heap_info

# Thread dump (may be sensitive), used to distinguish locks/I/O/GC
jcmd <PID> Thread.print

# Periodic GC/utilization statistics if JDK provides jstat
jstat -gcutil <PID> 1000 10
~~~

`jstat -gcutil` reports region occupancy and GC counters/times per implementation/JDK. Young/old columns, concurrent collectors, and generation meanings differ; do not interpret every column from one table for ZGC/G1/Parallel alike.

### 11.2. Native Memory Tracking (NMT)

If process RSS far exceeds heap or container memory climbs without GC anomalies, NMT helps categorize native memory. NMT **typically must be enabled at JVM startup** at an appropriate level:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Then, on a compatible JDK:

~~~bash
jcmd <PID> VM.native_memory summary
~~~

Do not expect to enable NMT via attach if the JVM started without the proper flag/support; depending on version, a restart is required. NMT adds overhead and misses memory allocated by native libraries outside the JVM; treat it as a diagnostic tool, not an exact RSS meter.

### 11.3. OS and Container Observability

Observe:

- Process RSS and virtual size per OS.
- Container memory usage, limit, and OOM kill events.
- CPU usage, CPU throttling, and memory pressure metrics.
- Swapping/page faults if swap is enabled.
- Native direct buffer statistics, active threads, and stack memory.
- Disk space for GC logs/JFR recordings/heap dumps.

A process with stable post-GC heap yet rising RSS can still suffer a native memory leak, direct buffer growth, thread leak, or filesystem mapping/cache behavior. **Do not fix it by raising `-Xmx`**, which shrinks non-heap/native headroom.

### 11.4. GC MBeans and Exporters

Metric names in Prometheus/Micrometer/JMX exporter vary by exporter version. Conceptual example:

~~~text
jvm_gc_pause_seconds histogram
jvm_memory_used_bytes{area="heap"} gauge
jvm_memory_committed_bytes{area="nonheap"} gauge
jvm_threads_live_threads gauge
http_server_request_duration_seconds histogram
~~~

These are illustrative labels/metrics only. When aggregating GC pauses across JVMs, do not average per-node p99s to derive cluster p99; use valid histograms/buckets with consistent labels/windows. Never put raw URLs, session IDs, or user emails in metric labels—they cause cardinality explosions and leak data.

## 12. Allocation Rate and Object Creation Cost in Servlets

Many objects are allocated while parsing requests, mapping DTOs, serializing entities to JSON, running templates, or creating network byte arrays. Usually they die fast and collectors handle them well, yet **excessive allocation rates** can trigger frequent young GCs, memory bandwidth pressure, higher survivor/promotion rates, and CPU overhead.

### 12.1. High Allocation Is Not Always a Leak

Suppose during peak traffic:

~~~text
Requests/sec             1,000
Allocated bytes/request  200 KiB
Allocation rate          ~195 MiB/s
Live heap after GC       stable
~~~

If live heap stays stable while allocation rate is high, the issue is usually **allocation churn** rather than permanently retained objects. Churn can drive frequent GC work; verify whether it impacts request latency/CPU before micro-optimizing every allocation.

### 12.2. Common Allocation Sources in Tomcat Webapps

| Source | Example | Improvement to measure |
|---|---|---|
| JSON serialization | Temporary strings and byte arrays | Streaming, bounding payloads, reusing config |
| Regex validation | Repeatedly compiling regex and `Matcher` | Precompile thread-safe `Pattern`, avoid catastrophic backtracking |
| Data mapping | Copying large collections/DTOs | Reduce unnecessary copies, batch/paginate |
| Logging | Redundant message formatting/stacktraces | Structured logs, guard arg evaluation when level off |
| Compression | Intermediate buffers for gzip/TLS | Choose sensible buffer/chunk sizes |
| Caching | Unbounded object caching | TTL/size limits, eviction |
| Session state | Storing large object graphs in `HttpSession` | Store IDs/small state, externalize data |

Do not blindly micro-optimize string concatenation or wrapper objects; JIT escape analysis/optimizations may eliminate allocations in some cases. Prioritize **JFR allocation profiling and representative load tests**.

### 12.3. Bounded-Allocation Lab Servlet

This example is for isolated labs/staging only. It creates a bounded number of objects without storing them in static fields/sessions.

~~~java
package com.example.lab;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

@WebServlet("/lab/allocations")
public class AllocationLabServlet extends HttpServlet {
    private static final int CHUNKS = 32;
    private static final int CHUNK_BYTES = 16 * 1024;

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        // Roughly 512 KiB arrays/request; avoid running with high concurrency.
        List<byte[]> chunks = new ArrayList<>(CHUNKS);
        long checksum = 0L;
        for (int i = 0; i < CHUNKS; i++) {
            byte[] data = new byte[CHUNK_BYTES];
            data[0] = (byte) i;
            data[data.length - 1] = (byte) (i + 1);
            checksum += data[0] + data[data.length - 1];
            chunks.add(data);
        }
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println("checksum=" + checksum
                + ",chunks=" + chunks.size());
    }
}
~~~

Total requested array payload is roughly `32 × 16 KiB = 512 KiB` per request, excluding object headers/`List` overhead. This **is not an exact allocation-rate benchmark** because the JVM/JIT/runtime can optimize parts of the work and real numbers depend on workload. Keep rates and duration small, verify with JFR/metrics, and never flood production to force GC.

### 12.4. Why Not Hold `byte[]` in a Static Field?

If you changed the lab code to:

~~~java
private static final List<byte[]> RETAINED = new ArrayList<>();
~~~

and kept appending arrays without bound, you would create a **retention leak pattern**: objects stay reachable via the static reference so GC cannot reclaim them. Never deploy such code as a live endpoint. To study distinguishing leaks from churn, use an isolated test harness with bounded allocations and cleanup.

## 13. Memory Leaks and Post-GC Live-Set

A **Java memory leak** usually consists of objects no longer needed for business logic that remain reachable through references the application forgot to release. Because the JVM still sees them as reachable, GC follows the rules properly and **cannot** reclaim them.

### 13.1. Two Easily Confused Charts

~~~text
Healthy allocation churn:
heap used   /\/\  /\/\  /\/\
post-GC     ----  ----  ----   (approximately stable)

Possible retained-heap growth:
heap used   /\/\_ /\/\__ /\/\___
post-GC     ____/ ____/ ____/  (rising floor)
~~~

A rising post-GC floor **does not automatically prove** a leak: cache warm-up, growing active sessions, batch processing, or legitimate dataset growth can explain it. Hold load and business traffic comparable and inspect object histograms/retained paths under authorized investigation.

### 13.2. Common Object-Retention Sources

- `static Map/List` without size or TTL limits.
- `HttpSession` holding large object graphs or excessive timeouts.
- `ThreadLocal`/MDC not `remove()`d when Tomcat worker threads are reused.
- Scheduled executors, background threads, or listeners not stopped on Context stop.
- Unclosed `Connection`/`ResultSet`/streams indirectly pinning buffers and references.
- Unbounded queues for async jobs or caches.
- External libraries holding webapp callbacks/listeners.
- Classloader leaks after hot redeploy.

### 13.3. Why Raising `-Xmx` Only Delays a Leak

If unneeded objects stay retained, the live-set grows until hitting the heap cap. Raising `-Xmx` stretches the time to failure yet can enlarge pauses/memory usage and impact co-located processes. Find the **reference chain** retaining objects and fix lifecycle/eviction rather than merely enlarging the heap.

### 13.4. Sessions and Distributed Deployments

An `HttpSession` may hold a shopping cart, permissions list, results, or per-user cache. With many users, even moderate per-session objects can inflate heap dramatically. With replication or an external session store, RAM/serialization patterns change; measure on every node and backend.

Example of poor design:

~~~java
request.getSession().setAttribute(
        "allOrders", loadEveryOrderForUser());
~~~

If `allOrders` is a large collection and the session lives long, the object graph cannot be collected easily. Prefer pagination, storing reference IDs, or fetching data per request when needed; do not stash whole datasets in the session just because JVM heap is available.

## 14. Classloader Leaks on WAR Redeploy in Tomcat

A Tomcat-specific trait is that each web application typically has a **webapp classloader** managing `WEB-INF/classes` and `WEB-INF/lib`. On redeploy, Tomcat needs to drop references to the old classloader so classes, static fields, and objects of the previous WAR become eligible for GC.

~~~mermaid
flowchart TD
    R[Tomcat running] --> CL1[Old Webapp ClassLoader]
    CL1 --> O[Old classes / static fields]
    R --> X[Shared Executor or non-daemon thread]
    X --> TL[ThreadLocal / context classloader reference]
    TL --> CL1
    R --> CL2[New Webapp ClassLoader]
    CL2 --> NEW[New classes]
    CL1 -.->|still reachable via thread| LEAK[Old version cannot be reclaimed]
~~~

The diagram simulates a reference path keeping the old classloader reachable. Not every thread/`ThreadLocal` automatically leaks; there must be an actual reference from GC roots or library lifecycles holding the old classloader.

### 14.1. Signs Across Multiple Redeployments

- Metaspace or loaded class count climbs steadily across redeployments.
- Heap/live-set grows despite constant active user counts.
- Tomcat logs warnings about `ThreadLocal`s or threads started by the webapp and not stopped.
- Multiple classloader instances of old versions appear in heap/class histograms.
- Old threads/buffers/sessions are not released.

Tomcat provides version-dependent **memory leak protection/detection**, capable of warning when a webapp starts a thread, uses `ThreadLocal`, or registers a JDBC driver. However, these mechanisms cannot guarantee cleanup for every library/application construct. Fix lifecycle management in the application.

### 14.2. `ServletContextListener` Cleanup

Illustrative example of an application owning a `ScheduledExecutorService` and stopping it on Context destruction:

~~~java
package com.example.orders;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

@WebListener
public class BackgroundJobLifecycle implements ServletContextListener {
    private ScheduledExecutorService executor;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newSingleThreadScheduledExecutor();
        // No task is scheduled in this example.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (executor == null) return;
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

This pattern only illustrates managing a **webapp-owned** resource. In production, ensure tasks handle interruption, do not retain long-lived references after shutdown, and do not create a new executor per Servlet/request. Never close Tomcat-managed shared Executors or JNDI DataSources the application does not own.

### 14.3. `ThreadLocal` and MDC

Tomcat reuses worker threads across requests, so a `ThreadLocal` set without removal can retain objects or contexts from a prior request:

~~~java
REQUEST_CONTEXT.set(context);
try {
    handleRequest();
} finally {
    REQUEST_CONTEXT.remove();
}
~~~

This is a pattern, not a full Java class. With async Servlets, callbacks, and thread-switching, context propagation/cleanup must happen on **every** execution path. Do not assume `finally` on the initiating thread clears `ThreadLocal`s set on other threads.

### 14.4. Classloader Leaks vs Code Cache/JIT Warm-Up

After deployment, loaded classes and JIT compilations naturally rise. Concluding a leak from Metaspace growth a few minutes after startup can be a false positive. Check across **multiple redeploy cycles**, full/concurrent class unloading, and classloader counts under comparable workloads; do not force Full GC in production without a plan just to get a clean measurement.

## 15. Humongous Objects, Large Payloads, and GC

In G1, an object very large relative to region size can be treated as a **humongous allocation** and handled via a special path, increasing region pressure/heap fragmentation or triggering GC activity in some workloads. The threshold depends on region size/JDK, not a fixed byte size across all heaps.

Common sources:

- Creating a single huge `byte[]` holding an entire upload/download.
- Serializing an entire report into one `String`/byte array.
- Reading whole files/videos into the heap instead of streaming.
- Building massive JSON/XML trees.
- Retaining large response/cache objects across many requests.

Remediation:

1. Identify allocation stacks via appropriate JFR/heap diagnostics.
2. Shrink payloads and paginate results.
3. Use streaming/chunked processing where API contracts and libraries allow.
4. Set request/upload size limits, validation, and bounded buffers.
5. Check response latency, memory overhead, and backpressure.

Do not change region size or switch collectors immediately upon seeing one humongous event; measure frequency, retention, heap headroom, and GC pause impact.

## 16. Native Memory and Container `OOMKilled`

A Tomcat process can be killed by the OS/container for exceeding its **memory limit** before the JVM reports `java.lang.OutOfMemoryError: Java heap space`.

### 16.1. Distinguishing Failure Modes

| Symptom | Possibility | Data to inspect |
|---|---|---|
| `OutOfMemoryError: Java heap space` | Insufficient heap or live-set/leak | Heap/GC logs, OOM dump if present |
| `OutOfMemoryError: Metaspace` | Class metadata/classloader retention | Loaded/unloaded classes, redeploy history |
| `OutOfMemoryError: Direct buffer memory` | Direct buffer usage exceeded limit | NIO/direct metrics, allocation paths, direct cap |
| `unable to create native thread` | Insufficient native memory or process/thread limits | Thread count, stacks, ulimit/cgroup pids |
| Container `OOMKilled` | Memory usage exceeded cgroup limit | Container events/RSS, native/heap headroom |
| Process exit code `137` (Linux context) | Possibly SIGKILL/OOM, not certain | Orchestrator/OS OOM events and process logs |

Do not conclude every exit 137 is OOM: a process sent SIGKILL by an operator or automation also yields that exit code. Read pod events, kernel/cgroup OOM counters, and logs.

### 16.2. Container Sizing

A **budget planning** formula, not fixed constants:

~~~text
Container memory budget
  >= heap committed/headroom
   + metaspace/class metadata
   + direct/off-heap buffers
   + thread stacks
   + code cache/JVM native structures
   + libraries, memory mappings, OS/accounting margin
~~~

If the container limit sits just slightly above `Xmx`, native allocations and file-backed memory accounting can kill the process before the Java heap reaches max. Conversely, setting `Xmx` too small relative to the live-set can induce GC thrashing even with abundant container RAM.

Modern JDKs provide container-awareness/ergonomics for heap sizing (e.g., percentage-based flags), yet do not assume every JVM build reads memory limits identically. Always verify effective `MaxHeapSize`/flags and cgroup metrics at runtime.

### 16.3. Thread Counts Also Consume Memory

Raising Tomcat `maxThreads` or creating many `ScheduledExecutor`s consumes additional native stacks and objects, plus per-request buffers/sessions. For CPU-bound work, more threads increase context switching without raising throughput. For I/O-bound work, still prefer bounded concurrency and respect downstream capacity rather than unbounded threads.

### 16.4. Focus on RSS, Not Only Heap

If post-GC heap stays around `600 MiB` while RSS climbs across deployments, check metaspace, classloaders, direct buffers, native libraries, and stack counts. NMT (if enabled) paired with OS metrics helps far more than raising `-Xmx`, which can worsen RSS.

## 17. Confirming Whether GC Truly Slows HTTP Requests

Two charts rising together show **correlation**, not automatic causation. Build a timeline from consistent measurement sources and look for evidence that requests were suspended by GC/safepoints rather than JDBC/HTTP clients/proxies.

### 17.1. Dataset to Correlate

| Source | Information | Limitations |
|---|---|---|
| Load balancer | End-to-end latency, 502/503/504, RPS, upstream time | May not reveal why the JVM paused |
| Tomcat `AccessLogValve` | Status, duration, safe request ID/route | Does not always capture full queue/proxy time |
| Application tracing | Spans per request/SQL/HTTP call | Sampling; missing spans on timeouts |
| GC unified logs | GC start/end, cause, heap before/after, pauses | Not directly tagged with request IDs |
| Safepoint logs | Sync and at-safepoint durations | Not every operation is GC |
| JFR | GC, allocations, CPU/threads/safepoints | Recording settings may omit events |
| JVM/OS metrics | CPU, CPU throttling, heap/RSS, GC time | Aggregation windows can smooth spikes |
| DB/downstream | SQL/remote latency, locks, timeouts | May be the true root cause |

### 17.2. Correlation Sequence

1. Pick **a specific p99 spike window**, e.g., 12:00:05–12:00:07 UTC; identify the serving Tomcat node.
2. Read request latency and upstream timing from the proxy using only safe route labels/request IDs.
3. Place GC and safepoint events from that **exact JVM instance** on the same time axis.
4. Check whether events paused mutators while requests were active and whether durations match the latency jump in magnitude.
5. Cross-check CPU throttling, Executor queues, JDBC borrow waits, and DB query/HTTP client durations.
6. With request traces, separate Java CPU work, I/O wait, queueing, GC suspension, or missing gaps.
7. Confirm repeatability across multiple pauses/workloads; avoid concluding from a single request.
8. Propose a safe, testable change and compare before/after.

### 17.3. Illustrative Timeline

~~~text
12:00:05.100  GET /orders/{id} begins on Tomcat A
12:00:05.125  SQL finishes
12:00:05.130  JVM begins STW GC
12:00:05.370  JVM ends STW GC (240 ms)
12:00:05.385  Servlet completes response

App CPU work apart from pause: ~45 ms
Observed request wall time:    ~285 ms
~~~

This is a constructed analytical example, not exact arithmetic. When request traces do not measure JVM pauses directly, gaps between spans can indicate suspension yet can also stem from scheduling/locks or instrumentation gaps. Add JFR/safepoint evidence.

### 17.4. When GC Is Not the Cause

Another example:

~~~text
12:00:05.100  GET /orders/{id} begins
12:00:05.120  Thread enters JDBC query
12:00:05.130  G1 young pause begins
12:00:05.145  G1 young pause ends (15 ms)
12:00:06.250  JDBC query returns (DB lock wait ~1.1s)
12:00:06.270  Response completes
~~~

Although a GC event occurred during the request, it cannot explain over a second of latency. The primary culprit may be a **DB lock**. Do not switch collectors just because an event overlapped in time.

### 17.5. Pause Spikes and Affected Request Counts

A JVM pause hitting many threads simultaneously can create a "horizontal band" of spikes across traces on the same node. If only one route/tenant is slow while others remain steady, shift suspicion to that route's logic or dependency, unless traffic timing uniquely aligns one group with pauses.

Across multiple load-balanced Tomcat instances, one node suffering long pauses can drive cluster p99 on a fraction of requests; **cluster-wide average CPU/GC metrics** can hide the anomaly. Label metrics by node/instance, JDK version, app version, max heap, and collector.

## 18. GC Thrashing, Promotion Failure, and Full GC

**GC thrashing** occurs when the JVM spends heavy effort collecting yet reclaims too little or immediately runs short of space again. Symptoms include high GC CPU, low throughput, rapid pauses, allocation failures, and eventually `OutOfMemoryError`.

### 18.1. Danger Signals

- High and climbing post-GC heap occupancy.
- Back-to-back GC cycles with very little reclaimed memory.
- Old/tenured occupancy near limit or rising humongous allocations.
- Full GC/promotion/evacuation failures appearing in logs.
- Rising request p99 and error rates; dropping worker throughput.
- Allocation pressure or leaks confirmed via profiling.

Do not blame every Full GC on "heap too small." Triggers can include explicit GC, allocation failure, metadata/class unloading, or collector-specific behavior. Read the `cause` and surrounding event chain.

### 18.2. Anti-Pattern: Restarting to Erase Evidence

Restarting the JVM temporarily drops heap used, making the system look healthy, yet if code still retains unneeded objects, the failure returns. For leak investigations capture safe metrics/recordings prior to restart; **never delay service recovery solely to obtain a heap dump** when memory is critically exhausted.

### 18.3. When the Heap Is Too Small for the Live-Set

Suppose the legitimate live-set is `1.5 GiB` while max heap is only `1.6 GiB`; the JVM has almost no room for short-lived allocations and concurrent collector work. Long pauses or allocation failures can occur even without any code leak.

Proper sizing accounts for live-set, peak allocations, collector overhead, GC goals, and container memory. Yet enlarging the heap must still preserve room for metaspace/native buffers, never placing `Xmx` right against the container limit.

### 18.4. Can an Oversized Heap Cause Problems?

A large heap does not automatically cause long pauses for every collector. Depending on collector, live-set/region work, and heap usage patterns, larger capacity can permit more data accumulation, lengthen certain phases, or reduce container density. Do not treat "larger heap always means slower GC" as a universal rule; measure actual pause distributions and throughput.

## 19. Heap Dump, Class Histogram, and Diagnostic Cost

When suspecting a retained-heap leak, you need **object types, retained sizes, and reference paths**. Observation tools vary in intrusiveness.

### 19.1. Some JVM Commands

~~~bash
# Heap summary statistics, relatively lightweight
jcmd <PID> GC.heap_info

# Class histogram: depending on JDK/flags may trigger safepoint or heavy impact
jcmd <PID> GC.class_histogram

# Heap dump when approved and disk capacity is sufficient
jcmd <PID> GC.heap_dump /secure/diagnostics/tomcat-heap.hprof
~~~

**Use extreme caution:** heap dumps can contain passwords, refresh tokens, personal data, and session contents; files can be huge, and capture can inflict pauses/CPU/disk pressure. Never run it in production out of curiosity or share files via unsecured chat/tickets.

### 19.2. Flags to Dump Heap on OOM

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/secure/diagnostics
~~~

Requirements:

- Directory with sufficient space and secure write permissions.
- Encryption, access control, and retention policy.
- Testing in staging to verify dumps are actually created.
- Handling/reading procedures that do not expose customer data.

If the container is OOMKilled directly by kernel/cgroup, **the JVM is not guaranteed time to write a heap dump**. Keep logs/metrics off-process and inspect orchestrator events.

### 19.3. An Object Histogram Does Not Give the Full Cause

Seeing many `byte[]` or `String` instances does not reveal **what retains them**; they may belong to valid caches, sessions, or request buffers. You need retained paths/dominator trees in a heap analyzer, code lifecycle review, and workload context. Never strip caches or slash session timeouts blindly without reviewing business needs.

### 19.4. When Is Native Memory Tracking Needed?

If post-GC heap stays flat while RSS/native usage climbs, a heap dump usually won't explain it fully. NMT and OS process memory/cgroup metrics can show growing categories (threads, class, code, GC, internal, arena, etc.). Native memory from JNI libraries or third-party allocators may not be completely visible to NMT; approved native profilers may be needed.

## 20. GC, Tomcat Worker Pools, and Cascading Bottlenecks

A brief GC pause does not necessarily bring down a server. Yet under high load and tight headroom, it can trigger queue buildup:

~~~mermaid
flowchart LR
    GC[STW pause / GC CPU pressure] --> W[Workers stop or progress slower]
    W --> Q[Incoming HTTP work queues increase]
    Q --> L[p95/p99 latency rises]
    L --> TO[Proxy/client timeouts]
    TO --> RT[Retries and connection churn]
    RT --> LOAD[More work after recovery]
    LOAD --> A[More allocation and possible GC pressure]
~~~

This is **one possible feedback loop**, not every GC pause triggers a retry storm. It depends on request rates, timeouts, buffers, autoscaling, retry budgets, and Tomcat/DB capacity.

### 20.1. Multi-Layer Protection

- Bounded request/worker queues and backpressure.
- Reasonable timeouts aligned with end-to-end deadlines.
- Retry budgets and idempotency for operations with side effects.
- Avoid routing all traffic to a GC-strained node when healthy nodes exist, without killing a node over normal young GCs.
- Sufficient CPU/memory headroom for concurrent GC work.
- Alerts based on **GC pause tail + user latency + queue metrics**, not merely young GC counts.

### 20.2. The JDBC Pool Can Become a Victim

If a Servlet holds a JDBC connection when the JVM enters STW, the connection cannot be returned on time even if the DB finished work. Active pool usage and borrow waits rise, tying up Tomcat workers. The symptom looks like JDBC pool exhaustion.

Distinguish from a slow database via timeline:

| If GC is root | If DB is root |
|---|---|
| GC pause/STW or throttling spikes first | SQL/lock/network latency rises first |
| Workers across unrelated routes pause together | DB-backed routes are disproportionately affected |
| DB server itself may remain fast | DB query/lock metrics show anomalies |
| JDBC connections held during JVM pause | JDBC connections held waiting on executing/locked queries |

Do not raise `maxTotal` or `maxThreads` before identifying which bottleneck appeared first.

### 20.3. Safepoints and Async Applications

Async Servlets free a worker while waiting on external I/O, yet Java callbacks, request handlers, and application continuations still require JVM execution. STW pauses delay scheduling/completing callbacks; you cannot "dodge GC pauses" merely by switching synchronous Servlets to `AsyncContext` without changing allocations/live-set.

## 21. Four Diagnostic Cases Sharing High Request p99 Symptoms

### 21.1. Case A — Frequent Young GC from Serialization

Assumed node data:

~~~text
HTTP request p99          450 ms (baseline 120 ms)
Request rate              600 req/s
Post-GC heap occupancy    relatively stable
Allocation rate           rapidly increased
G1 young GC frequency     rapidly increased
GC pause max              60 ms
JFR allocation stacks     JSON serialization / large DTO mapping
Database p99              unchanged
~~~

This is **allocation pressure**, not necessarily a leak. A few young GC pauses alone cannot account for every 450 ms request, yet GC frequency, CPU usage, and serialization work may all increase together.

Action plan:

1. Check recent changes that expanded payload/DTO fields.
2. Inspect JFR allocation samples and request size distributions.
3. Trim unnecessary copies/collections; apply pagination or streaming appropriately.
4. Verify post-GC live heap stays stable and CPU/GC overhead drops.
5. Re-measure p99 under identical workload before changing `Xmx` or collector.

### 21.2. Case B — Full GC and Rising Live-Set After Repeated Redeploys

Assumed data:

~~~text
Tomcat WAR redeploys       12 times
Old classloader count     increasing
Metaspace                 growing
Heap after GC             growing
Tomcat log                webapp-created background thread warning
Occasional long GC        observed
~~~

This strongly suggests a **classloader/resource leak**, though redeploy count alone does not confirm it. Steps:

- Inspect listener/executor/`ThreadLocal` cleanup.
- Evaluate references retaining old classloaders with authorized tools.
- Measure loaded/unloaded class counts and metaspace post-redeploy.
- Fix resource lifecycles and validate over multiple staging cycles.
- Do not treat JVM restarts as a permanent fix; restarts only drop references of the terminated process.

### 21.3. Case C — Slow JDBC While GC Only Coincides

Assumed data:

~~~text
HTTP request p99        3.0 s
GC max pause            25 ms
GC total pause ratio    low
JDBC pool active        30/30
JDBC borrow p99         2.0 s
SQL lock wait p99       1.5 s
Tomcat CPU              low/moderate
~~~

The primary issue is likely database locks or long queries/transactions causing pool starvation. Switching to ZGC or raising heap will rarely help. Capture query plans/DB lock timelines and resolve transaction contention.

### 21.4. Case D — Cgroup OOMKilled Despite Non-Full Heap

Assumed data:

~~~text
Container memory limit   2 GiB
JVM -Xmx                 1.8 GiB
Heap used after GC       1.1 GiB
Direct buffers           increasing
Thread stacks/native     significant
Container event          OOMKilled
GC logs                  no Java heap OOME observed
~~~

Here you must inspect **native memory/RSS/limits** rather than assuming GC "failed to clear the heap" when heap never hit its ceiling. Adjust memory budgets, direct buffer lifecycles, or thread counts, and do not place `Xmx` close to the limit without native headroom.

## 22. Latency-Oriented GC Tuning Workflow

Tuning an HTTP-serving JVM requires measuring **p99 request latency, RPS, error rate, GC pauses, GC CPU, heap/RSS, and downstream performance**. Optimizing one GC metric while degrading application throughput can yield an unacceptable outcome.

### 22.1. Step 1: Define SLOs and Baseline

Example targets:

~~~text
Route orders.read:
  p99 client latency target = 250 ms
  error rate target         = based on service SLO
Peak throughput baseline    = 500 req/s
JVM/container memory limit  = 4 GiB
Collector                   = G1 on selected JDK build
~~~

These are assumptions only. Measure both peak and normal operation: p50/p95/p99, request concurrency, GC events, heap after GC, CPU quota, allocation rate, warm-up, and database/query latency.

### 22.2. Step 2: Find the Primary Bottleneck

If:

- **Allocation rate high, post-GC heap stable:** optimize allocation hot paths first.
- **Post-GC occupancy climbing:** hunt retention/session/cache/classloader leaks.
- **Long GC pauses because heap hugs live-set:** review heap sizing/headroom or a compatible collector.
- **High CPU throttling:** increase CPU quota or reduce concurrent GC/app work per plan.
- **Native/RSS OOM:** examine non-heap/direct/stacks/NMT before enlarging heap.
- **DB waits rise before request p99:** fix DB/pool, do not blindly switch GC.

### 22.3. Step 3: Change Only One Variable Group

Safer staging progression:

~~~text
Experiment 1: Keep G1, same Xmx; reduce large response allocations
Experiment 2: Same code/traffic; adjust heap headroom
Experiment 3: Same heap/code/traffic; compare supported collector
~~~

Never simultaneously change `Xmx`, collector, JDK major version, session policy, node count, and proxy timeout and then declare "ZGC is better" if p99 drops. Other variables shifted, obscuring cause.

### 22.4. Step 4: Measure Trade-offs

| Metric | Good improvement | Needs reconsideration |
|---|---|---|
| GC pause p99/max | Drops in line with SLO | Drops yet request p99 stays unchanged |
| Request p99/timeouts | Drops under same load shape | Rises due to concurrent GC CPU |
| Throughput | Maintained/increased | Drops due to CPU/memory barrier overhead |
| Process CPU | Within quota with headroom | GC CPU approaches quota |
| RSS/container memory | Under limit with margin | Native + heap triggers OOM |
| Post-GC heap | Stable for workload | Rises due to unfixed leak |
| DB latency | Does not degrade | Higher request rate after tuning overloads DB |

### 22.5. Step 5: Roll Out with Rollback

For a load-balanced Tomcat cluster:

1. Pick one canary node with identical JDK/host class/capacity.
2. Drain the node and apply JVM flags via deployment manifest/service configuration.
3. Restart the node (most GC/heap flags require JVM restart).
4. Verify startup, active collector, actual `Xmx`, and memory limit.
5. Compare request latency/GC/RSS and downstream behavior against control nodes under equivalent load.
6. Return node to pool with warm-up/slow start if needed.
7. Expand rollout only after meeting criteria; maintain ready rollback to previous JVM flags/collector.

Do not equate setting a flag in a file with the flag **taking effect**. Verify with `jcmd VM.flags` or startup logs.

## 23. Meaningful GC and p99 Load Testing

### 23.1. Environment Preparation

- Document Tomcat/JDK versions, collector, and flags explicitly.
- Match or faithfully scale production CPU/memory limits.
- Pin datasets, session sizes, cache warm-up, and WAR version.
- Isolate database/downstream capacity from unrelated test noise.
- Define Tomcat node count and load balancer routing clearly.
- Provision sufficient resources for the client load generator.
- Synchronize clocks and enable GC logs/JFR capture.

### 23.2. Representative Workloads

A `/health` endpoint returning 200 typically allocates almost nothing and fails to reproduce pressure from large JSON parsing, JSP rendering, session creation, DB result mapping, or compression. Choose a request mix reflecting real business traffic, read/write ratios, response sizes, and keep-alive/HTTP/2 behavior.

With session-affinity workloads, ensure balanced load distribution; if one node gets more users, comparing GC across nodes does not compare collectors fairly.

### 23.3. Sample Test Plan

| Phase | Objective | Signals to capture |
|---|---|---|
| Low-load baseline | Clean startup/healthy baseline | Heap, GC baseline, latency |
| Warm-up | Stabilize JIT, classloading, caches, pools | Throughput, allocation trend |
| Step load | Controlled arrival rate ramp | CPU, GC pauses, p99, queues |
| Steady peak | Measure at expected peak load | Request SLO, GC/CPU/RSS |
| Short controlled burst | Test headroom | Pause peaks, errors, recovery |
| Cool-down | Inspect live-set and resource cleanup | Post-GC occupancy, threads/sessions |

Never run memory-exhaustion or unbounded-leak load tests against production. Define stop conditions on error rates, p99, memory headroom, and DB saturation.

### 23.4. Drawing Before/After Conclusions

A rigorous experiment records:

~~~text
Hypothesis:
  "Large response JSON increases allocation rate and young GC pauses."

Evidence before change:
  "JFR allocation hotspots in JSON writer; G1 young pause frequency
   increased under steady traffic; DB latency stable."

Change:
  "Paginate response and reduce redundant DTO copies."

Validation:
  "Same request mix and arrival rate; lower allocation rate;
   lower pause tail; request p99 improved; CPU/RSS stable."
~~~

Do not declare victory merely because total GC events fell if `request p99`, throughput, or error rates remain poor.

### 23.5. Tracking Missing Requests and Retries

During GC pauses/latency spikes, some requests time out/are rejected or retried by proxies/clients. Measuring only **successfully completed requests** yields artificially rosy percentiles. Log arrival rate, completion rate, timeout/retry counts, and client-observed latency to avoid coordinated omission as explained in section 5.

## 24. Controlled Hands-On Exercises

Perform the exercises below **only in an authorized lab or staging Tomcat**, using synthetic data, bounded concurrency/duration, and explicit stop criteria. Never use real customer traffic, cookies, tokens, heap dumps, or databases.

### Exercise 1: Recognize Normal Heap Sawtooth

1. Run lab Tomcat with a known heap limit.
2. Collect heap used/committed and GC event counts every few seconds.
3. Send moderate requests to a small app.
4. Plot heap used and mark GC timestamps.
5. Observe whether post-GC heap lows stay stable across cycles.

**Question:** Why do sawtooth curves and young GCs not prove a leak? Which cache warm-up scenarios can legitimately raise post-GC occupancy?

### Exercise 2: Measure Allocation Churn with the Lab Endpoint

Use `AllocationLabServlet` from section 12 on an isolated staging node. Lightly increase requests to compare:

~~~text
Before:
  baseline allocation rate
  G1 young GC frequency
  application p99

During:
  added bounded allocation endpoint
  allocation rate by JFR
  GC pause distribution

After:
  cooldown and post-GC live heap
~~~

Avoid unlimited retention and tens of thousands of clients. **Question:** when objects are properly freed, does post-GC heap necessarily keep growing?

### Exercise 3: Compare p99 Against GC Pauses

Generate moderate traffic in staging and capture:

- Client-observed request histogram.
- GC unified logs with time/uptime.
- Tomcat request durations and safe request IDs.
- CPU/throttling and JDBC query latency.

Pick a p99 spike window and check timestamps of every GC/safepoint event. If pauses were only `20 ms` while requests took `2 seconds`, investigate I/O/locks/queues before blaming GC.

### Exercise 4: Separate GC CPU from STW Ratio

Collect GC pause durations and process/GC CPU metrics over a steady-traffic window:

~~~text
Window                   60 s
Total non-overlap STW     0.3 s
Illustrative pause ratio 0.5%
~~~

Then observe how concurrent collector CPU can raise process CPU without producing matching 0.3 s pauses. **Question:** why does "0.5% GC pause ratio" not prove GC consumes only 0.5% CPU?

### Exercise 5: Spot Differences Between Heap and RSS

In lab Tomcat, record:

~~~text
Java heap used / max
Metaspace used
Direct buffer pools
Live thread count
Process RSS
Container memory usage
~~~

Compare `-Xmx` against the container limit and off-heap headroom. Do not adjust production memory quotas during the exercise. **Question:** via which mechanisms can a process be OOMKilled even though Java heap used has not reached `Xmx`?

### Exercise 6: WAR Redeployment and Classloader Cleanup

In staging:

1. Record steady-state loaded classes/metaspace/threads.
2. Deploy a WAR with a background executor managed by `ServletContextListener`.
3. Redeploy several times via an authorized automation script, allowing adequate warm-up.
4. Verify old executor threads stopped and warning logs report no leaks.
5. Compare loaded/unloaded class counts and heap/metaspace across cycles.

**Do not** rapid-fire redeploys to force OOM. If class unloading does not occur immediately, never force `System.gc()` in production; inspect GC cycles and reference paths.

### Exercise 7: Compare G1 with Another Supported Collector

On two **isolated and identically configured** staging instances:

- Same JDK build, code, dataset, heap, CPU quota, and GC logging.
- One G1 variant, one ZGC/Parallel/Shenandoah variant **if supported and suitable**.
- Identical request arrival rate, warm-up, and test duration.
- Compare request p95/p99, GC pause tail, throughput, CPU quota/throttling, and RSS.

Never crown a winning collector from a single run or isolated max pause. Consider variance, repeatability, and overhead.

### Exercise 8: Analyze Non-GC Safepoints

Capture GC and safepoint logs in the lab. Identify non-GC safepoint operations or events with notable `Reaching safepoint` durations. Compare against request latency; explain why a **safepoint delay** is not always reflected in a matching GC pause duration.

### Exercise 9: Scenario Separating GC from Database

Given two hypothetical datasets:

~~~text
Scenario A:
  GC pause max 400ms, DB p99 20ms,
  request spikes across unrelated routes.

Scenario B:
  GC pause max 15ms, DB lock wait p99 1.8s,
  only DB-backed routes are slow.
~~~

Write hypotheses and list additional data needed, without automatically recommending switching GC for both.

### Exercise 10: Design a Minimal Dashboard

Design a dashboard containing:

1. Client p50/p95/p99, RPS, timeouts/5xx.
2. GC pause histogram/count by collector/cause.
3. Post-GC heap trend, allocation rate.
4. Process CPU, GC CPU if supported, cgroup throttling.
5. RSS, metaspace, direct memory, threads.
6. Tomcat busy workers, JDBC pool borrow waits, DB query p99.
7. Deploy timestamps, JDK/collector/version labels.

Metric labels must have **low cardinality**; never include raw URLs, user IDs, session IDs, or secrets.

## 25. Troubleshooting: From Symptoms to Evidence

| Symptom | Hypothesis | Required evidence |
|---|---|---|
| Heap used rises and drops steadily | Normal churn | Stable post-GC live heap, reasonable GC pauses |
| Many GC events and high CPU | Allocation pressure or GC CPU overhead | JFR allocations/CPU, GC logs, CPU quota |
| Request p99 spikes alongside GC pauses | STW may impact tail | Same-node timeline, safepoint/GC durations, and traces |
| High request p99 yet short GC pauses | DB/HTTP/network/lock/other queue | JDBC borrows, SQL/HTTP timings, thread dumps |
| Post-GC heap floor climbs over hours | Retained objects/cache/leak | Equivalent workload, object references, session metrics |
| Back-to-back Full GCs, minimal reclaim | GC thrashing, live-set too big | GC cause/after-heap, allocation failures, heap sizing |
| Metaspace climbs after redeploy | Classloader retention | Loaded/unloaded classes, threads, old classloader refs |
| RSS climbs while heap stays flat | Native/direct/thread growth | NMT (if enabled), OS/cgroup metrics |
| Container OOMKilled, no Java OOME | OS/cgroup kill | OOM events, memory limit/usage, logs |
| JVM reports Java heap space OOME | Insufficient heap or leak | Heap dumps/logs, post-GC occupancy |
| JVM reports native thread OOME | Thread explosion or native limits | Thread count, stacks, cgroup pids/limits |
| Proxy 504s during heavy Tomcat GC | Requests waiting for Java to resume | Proxy timing + GC timeline, connection state |
| Only one Tomcat node GCs slowly | Node imbalance/config drift | Route affinity, traffic split, heap/JDK flags |
| GC rises after deploy | Warm-up/caches/classes or regression | Post-warm-up baseline, allocation stacks, deploy diff |
| Switching to ZGC raises CPU | Concurrent work/barriers/pressure | JFR/CPU profiles, same-load throughput |
| Frequent G1 humongous events | Large object allocations | GC region logs, JFR large-array allocation stacks |

### 25.1. When Seeing "GC overhead limit exceeded"

This can indicate the JVM is spending excessive time in GC while reclaiming very little (depending on collector/JDK), yet it does not mean "switching collectors fixes it." Check heap/live-set, repeated GCs, allocation pressure, retention leaks, and effective memory limits. The message alone does not show which objects retain the heap.

### 25.2. When Seeing "Allocation Failure"

A log showing cause `Allocation Failure` can reflect normal collector activity when an immediate allocation cannot fit in the target region; **not every event means application allocation failure or `OutOfMemoryError`**. Inspect GC type, reclaimed space, duration, and heap state. Rising events paired with Full GCs/low reclaim signal serious pressure.

### 25.3. When a Request Slows During Young GC

Check:

- Did the pause overlap the active request window?
- How large is the pause relative to the latency gap?
- Was the request also waiting on DB/network?
- Were multiple requests/routes affected on the same JVM?
- Does repetition create a quantile spike?

**Do not blame GC merely for happening in the "same second."** A 1-second log bucket holds many operations; check millisecond/nanosecond timestamps when available.

### 25.4. When Heap Dump Does Not Match RSS

Do not expect a heap dump to capture every direct buffer or native allocation. Collect `jcmd VM.native_memory` when NMT is enabled, OS RSS/cgroup data, `BufferPool` MBeans, and thread counts. Maintain dump security restrictions and consider approved native tooling when authorized.

### 25.5. When New `-Xmx` Does Not Change Live Runtime

Inspect Tomcat's startup mechanism:

- Is `setenv.sh`/`setenv.bat` read by the actual startup path?
- Does the process run under systemd, Windows Service, Docker/Kubernetes, or an IDE?
- Was a JVM option specified twice/overridden?
- Was the right instance restarted and verified via `jcmd VM.flags`?
- Does the JDK version/distribution support the GC option?

Do not edit `web.xml` or `application.properties` expecting JVM max heap to change unless the launcher passes them as JVM flags.

## 26. Production Runbook: p99 Spikes and Suspected GC

The runbook prioritizes **safe service restoration, accurate root-cause identification, and preserving evidence**. Changing Tomcat/GC flags requires approval and usually a JVM restart.

### 26.1. Determine Scope

1. Confirm affected SLOs: route, p99 latency, error rate, request rate, start time.
2. Identify affected nodes/versions: Tomcat instance, JDK build, collector, `Xms/Xmx`, CPU/memory quotas.
3. Check for recent deployments, traffic spikes, database maintenance, cache invalidations, or secret/config rotations.
4. Inspect load balancer: healthy nodes, sticky session skew, retries, and upstream response times.
5. Collect aligned windows of proxy/app GC logs, safepoints, CPU, heap/RSS, and DB/downstream metrics.

### 26.2. Isolate Failure Category

~~~mermaid
flowchart TD
    S[Request latency p99 or errors rising] --> A{Does GC pause/STW align with latency?}
    A -->|No| B[Investigate thread, I/O, DB pool, proxy]
    A -->|Yes or unclear| C{What changed first?}
    C -->|Allocation increases| D[JFR allocation hot stacks; reduce churn]
    C -->|Post-GC live heap rises| E[Cache/session/classloader retention]
    C -->|GC CPU high or throttling| F[CPU quota, GC work, application hotspots]
    C -->|RSS grows, heap stable| G[Native memory/NMT/direct/threads]
    C -->|Full GC with little reclaim| H[GC thrashing, leak or insufficient headroom]
    D --> V[Validate user latency, throughput, errors]
    E --> V
    F --> V
    G --> V
    H --> V
~~~

If GC timestamps overlap yet DB lock waits rose first, address the DB; the diagram only guides evidence collection. When multiple causes coincide, separate **mitigation actions** from **root-cause fixes**.

### 26.3. Collect Evidence Safely

Relatively lightweight sources:

- GC logs and safepoint logs enabled at startup.
- JMX/Prometheus metrics: heap, GC time, request percentiles, CPU.
- `jcmd GC.heap_info` and JVM state.
- Safe traces/request IDs (without raw URLs/tokens).

Sources requiring impact/authorization review:

- Time-bounded JFR `settings=profile`.
- Thread dumps.
- Class histogram.
- Heap dumps and native profiling.

**A heap dump is not step one for every p99 spike**: it consumes disk, can pause the JVM, and holds sensitive data. Never trigger `System.gc()`, Full GCs, or frequent dumps in production "just to see."

### 26.4. Mitigation

Depending on configuration and operational authority:

- Drain an anomalous node if remaining nodes have sufficient capacity.
- Throttle request rates or cap concurrency/large payloads via prepared controls.
- Disable/reduce allocation-heavy features behind a feature flag with rollback.
- Trim heavy debug/payload logging after checking security/audit impact.
- Scale CPU/memory quotas/replicas if capacity shortage is proven and downstream has headroom.
- Roll back a regressing WAR/code release, checking DB/session compatibility.
- Restart a leaking node only as temporary mitigation while continuing cleanup investigation.

Never switch the entire cluster to a new collector or push `-Xmx` against the container limit without canary testing and rollback. Doing so can cause simultaneous capacity loss and worsen RSS/CPU.

### 26.5. Post-Intervention Verification

1. JVM started with the desired collector/heap flags.
2. Node passes readiness without startup/Context errors.
3. GC pause tail, allocation rate, and post-GC live heap are healthier **under equivalent load**.
4. Request p95/p99 and 5xx/504 errors drop.
5. RPS/throughput did not degrade outside intended mitigation.
6. CPU throttling, RSS, direct memory, and database load do not spike abnormally.
7. No unintended session loss or route skew occurred beyond policy.
8. Record changes, measurements, and rollback criteria.

### 26.6. Postmortem

Build a timeline:

~~~text
T0  Version/payload/request mix changes
T1  Allocation rate starts rising
T2  G1 pause duration/frequency increases
T3  Tomcat busy workers / queue increases
T4  Proxy p99/timeouts increase
T5  Mitigation begins
T6  Pauses and request SLO recover
~~~

This is an illustrative hypothesis, not a template to force onto incidents lacking evidence. If DB p99 actually climbed before GC, the root cause differs. Postmortems must separate observed facts, inferences, and unknowns.

## 27. Common Misconceptions

**"GC happening means the JVM has a problem."** False. GC is normal operation; only workload, pause lengths, and user latency impact decide if there is an issue.

**"Fewer young GCs is always better."** Not always. Fewer GCs can come from a larger heap costing more RSS; the goal is throughput/latency within memory budgets.

**"GC pause p99 equals request p99."** False. One is a distribution of JVM events and the other of HTTP requests; windows, sampling, and queueing differ.

**"If a request is slow during GC, GC is the cause."** False. The request might have waited 2 seconds on the DB during a 20 ms GC pause.

**"Concurrent collectors have zero pauses."** False. Some STW work and concurrent CPU overhead remain.

**"`MaxGCPauseMillis` is a hard upper bound."** False. It is a soft pause goal (on applicable collectors), not a service latency SLA.

**"`Xmx` is all the RAM a Java process uses."** False. Non-heap/native/direct/thread stacks also consume memory.

**"If heap isn't full, the container can't OOM."** False. Cgroup limits can be breached by non-heap/native allocations.

**"Exit 137 always means OOM."** Uncertain. Verify kernel/orchestrator OOM events.

**"Rising RSS equals a Java heap leak."** False. Distinguish metaspace, native memory, and direct buffers.

**"Call `System.gc()` after every request to stabilize heap."** False. It cannot free reachable objects and causes pauses.

**"Raising `Xmx` always speeds up GC."** False. Headroom helps some workloads, yet heap sizing changes carry trade-offs.

**"Switching to ZGC fixes every p99 issue."** False. JDBC pools, DB locks, CPU quotas, and remote I/O still cause latency, and ZGC has CPU costs.

**"Full GC only happens when there is a heap leak."** False. Many causes/collector paths exist; read logs.

**"A `RUNNABLE` thread is burning CPU so it's unrelated to GC."** Uncertain. JVM thread states do not perfectly mirror OS waits; safepoints/GC can still block progress.

**"Session objects are GC'd right after the response."** False while sessions/caches/static fields still reference them.

**"Hot WAR redeploy always frees all old classes and threads."** Not guaranteed; classloader leaks can retain old versions.

**"JFR only has technical data, safe to share publicly."** False. Recordings/dumps can reveal class paths, user data, and internal details.

**"Seeing fewer GCs after tuning means we're done."** Insufficient; measure request p99, throughput, error rate, and CPU/RSS.

**"One cluster-wide GC histogram is enough."** Not when a single JVM suffers session skew or config drift; break down per node.

## 28. Production Checklist

- [ ] Identify JDK vendor/version/build, Tomcat version, GC collector, and effective flags per instance.
- [ ] Define SLOs for end-to-end request latency (p95/p99) and error rates per route/service.
- [ ] Measure GC pause durations/counts, post-GC heap, allocation rate, and GC CPU where supported.
- [ ] Collect safepoint timings separately rather than merging all pauses into GC.
- [ ] Correlate GC logs with request/trace/proxy timestamps using matching node and timezone.
- [ ] Track baseline CPU quota/throttling, process RSS, and container OOM events.
- [ ] Know `Xms`/`Xmx` and non-heap/native headroom; never place `Xmx` near the container limit.
- [ ] Monitor metaspace, direct buffers, thread counts, and classloader activity as needed.
- [ ] Distinguish allocation churn from retained heap growth.
- [ ] Enforce TTL/size limits and memory budgets on `HttpSession` and application caches.
- [ ] Clean up Servlets/Context listeners/executors/`ThreadLocal` across WAR redeployments.
- [ ] Enable GC logging with proper JDK syntax, rotation, file permissions, and disk headroom.
- [ ] Have SOPs, approvals, secure storage, and retention for JFR/thread dumps/heap dumps.
- [ ] Avoid enabling NMT, allocation profiling, or heavy GC debug without assessing overhead.
- [ ] Never use scheduled `System.gc()` in place of fixing memory leaks.
- [ ] Pick collector and `MaxGCPauseMillis` per SLO without treating pause goals as guarantees.
- [ ] Do not alter collector/`Xmx`/`Xms`/CPU quota simultaneously without a measurement/rollback plan.
- [ ] Ensure load tests include warm-up, representative request mixes, allocations, and session sizes.
- [ ] Measure client p99, arrival rate, and retries/timeouts to avoid coordinated omission.
- [ ] Observe database/JDBC pool, thread/Executor, and network latency to rule out non-GC bottlenecks.
- [ ] Alert on consecutive Full GCs, low reclaimed heap, long pauses, and container memory pressure.
- [ ] Roll out JVM flags node-by-node with traffic draining, readiness checks, and clear rollback.
- [ ] Check side effects on CPU/RSS/downstream capacity after shrinking GC pauses.
- [ ] Ensure no logs/JFR/heap dumps expose secrets to unauthorized locations.
- [ ] Maintain runbooks for heap OOM, native OOM, classloader leaks, and p99 spikes.
- [ ] Regression tests confirm **user-facing latency** goals are met after tuning.

## 29. Key Takeaways

**GC is a normal part of the JVM, not a bug in itself.** On Tomcat, STW safepoints/pauses can slow multiple HTTP requests together, driving worker queues, client/proxy timeouts, and p99 latency. Yet the first requirement is to **prove the degree of impact** via GC/safepoint logs, JFR, request traces, CPU, and downstream metrics rather than blaming GC for every slow request.

**Heap is not RSS**, and **allocation churn is not a memory leak**. Frequent young GCs with a stable live-set may call for optimizing allocations; rising post-GC live-set over time points to cache/`HttpSession`/classloader retention; container `OOMKilled` with free heap points to native/direct memory or thread stacks. Each case demands different diagnostic tools.

Choosing between G1, Parallel, ZGC, and Shenandoah depends on JDK/build, **tail-latency SLOs, throughput, CPU, and memory headroom**. `MaxGCPauseMillis` is a soft target, not an HTTP p99 guarantee. Reduce allocations/retention and fix WAR lifecycles before tuning flags, then compare under identical workloads, canary rollouts, and always re-verify user-facing results.

## References

- [Apache Tomcat – Memory Leak Protection](https://tomcat.apache.org/tomcat-11.0-doc/memoryleakprotection.html): classloader/`ThreadLocal`/webapp lifecycle and leak prevention.
- [Apache Tomcat – Class Loader HOW-TO](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html): web application classloaders and scoped libraries.
- [Apache Tomcat – The HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): worker/connection behavior related to request latency.
- [OpenJDK – Garbage Collection Tuning Guide, JDK 21](https://docs.oracle.com/en/java/javase/21/gctuning/): G1, Parallel, ZGC, and collector selection.
- [Java `java.lang.ref` package](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ref/package-summary.html): reference objects and reachability concepts.
- [Oracle Java – Unified JVM Logging](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): `-Xlog`, GC/safepoint logging, and JVM options.
- [Oracle Java – jcmd](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): `GC.heap_info`, `Thread.print`, `VM.flags`, JFR, and Native Memory Tracking commands.
- [Oracle Java – jstat](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jstat.html): GC/JVM statistics.
- [Java Flight Recorder API](https://docs.oracle.com/en/java/javase/21/jfapi/): event collection and performance analysis.
- [OpenJDK JEP 439 — Generational ZGC](https://openjdk.org/jeps/439): JDK 21 support and goals.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): request duration, tracing, and metric labels.
- [Google SRE Book – Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): latency, traffic, errors, and saturation.

Commands, configs, and numbers in this article are training examples. Before applying in production, verify **Tomcat/JDK vendor/version, supported GC flags, runtime permissions, CPU/container limits, diagnostic artifact security policies, and actual system load**. Never perform heap dumps, aggressive GC experiments, or load tests in production outside an approved change process.
