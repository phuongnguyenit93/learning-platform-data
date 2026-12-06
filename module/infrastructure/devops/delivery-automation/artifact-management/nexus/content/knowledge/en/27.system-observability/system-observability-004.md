# Monitoring JVM, Heap, Garbage Collection, and Thread Counts

> **Chapter:** System Observability. **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — operating Nexus Repository to manage and distribute artifacts in build/release pipelines, including hosted/proxy/group repositories, Maven, npm, Docker registry, retention, access control, CI/CD, backup, and troubleshooting.

## 1. Problem Statement: Slow Nexus Does Not Always Mean CPU Is the Cause

Users report slow package downloads in Nexus, sluggish UI responses, and frequent CI timeouts. Host dashboards show CPU has not hit thresholds and disk space is still sufficient. Operations sees the Java process using nearly all of its heap and decides to increase Xmx. After the change, GC pauses grow longer, the container gets OOMKilled, and Nexus restarts.

To troubleshoot properly, you need to observe multiple parts of the JVM and host simultaneously:

- Heap: how much memory Java objects are occupying and how much remains after GC.
- Garbage collection (GC): frequency, pause duration, collection type, and memory reclaimed.
- Direct/off-heap memory: native memory outside the Java heap, commonly used for I/O and buffers.
- Threads: thread count, WAITING/BLOCKED/RUNNABLE states, stack traces, and pool saturation.
- Host/container: physical RAM, memory limits, CPU throttling, file descriptors, network, storage latency, and OOM events.
- Nexus workload: request rate/latency, maintenance tasks, database/blob store, and remote proxies.

No single heap number proves Nexus is healthy or short on RAM. You must align heap/GC/thread metrics on the same timeline as requests and node resources.

After this lesson, learners can:

1. Distinguish heap, direct memory, native memory, and host/container RAM.
2. Monitor pre/post-GC heap occupancy and recognize rising retained memory trends.
3. Read GC logs to evaluate pauses, collection frequency, and allocation pressure.
4. Monitor thread count, thread states, pool saturation, and detect deadlocks/blocked threads.
5. Collect metrics, GC logs, thread dumps, and heap dumps at the right moment.
6. Investigate OOMs, continuous Full GCs, thread exhaustion, and unresponsive Nexus instances.
7. Establish dashboards, alerts, and runbooks based on workload baselines.

## 2. Memory Regions of a Nexus JVM

The JVM does not use only the Java heap. A Nexus process also requires direct memory, metaspace, code cache, thread stacks, native libraries, TLS/network buffers, JVM runtime, and OS/container memory.

```mermaid
flowchart TD
    H["Host / Container RAM limit"] --> J["Nexus Java process"]
    H --> O["OS, page cache, agents and sidecars"]
    J --> HEAP["Java Heap (-Xms / -Xmx)"]
    J --> DIRECT["Direct / Off-heap buffers"]
    J --> META["Metaspace + Code Cache"]
    J --> STACK["Thread stacks"]
    J --> NATIVE["JVM + native libraries"]
    HEAP --> GC["Garbage Collector"]
    GC --> LIVE["Live objects retained"]
    GC --> FREE["Reclaimed heap regions"]
```

### 2.1. Heap

The heap is where the JVM allocates Java objects. The garbage collector finds unreferenced objects and reclaims reusable memory. The heap has a maximum limit set by Xmx; high current heap usage alone does not prove a memory leak.

Two numbers to watch:

- **Used heap:** memory occupied by objects at measurement time.
- **Post-GC live set:** amount of heap remaining after an appropriate GC cycle.

If heap rises during peak load and drops after GC, that may be normal allocation. If the post-GC level climbs steadily across many cycles without returning to baseline, investigate retained objects, unbounded caches, or workload changes.

### 2.2. Direct memory and native memory

Direct memory resides outside the heap and is commonly used for I/O buffers. It is not fully reflected in Java heap metrics. A process may have free heap space yet still hit container limits due to direct buffers, thread stacks, metaspace, native libraries, or page cache.

When investigating OOMs, distinguish:

| Symptom | Possible meaning |
| --- | --- |
| Java heap space | Cannot allocate an object in the heap |
| GC overhead limit exceeded | JVM spends too much time in GC while reclaiming too little |
| Direct buffer memory | Cannot allocate a direct buffer |
| Metaspace | Class metadata exceeded limit/cannot allocate |
| Native thread creation failed | Cannot create another OS thread, possibly due to RAM/PID/ulimit |
| Container OOMKilled without Java heap OOM | Kernel/container memory limit exceeded by total RSS/native memory |

### 2.3. Thread stacks

Each Java thread requires its own stack. Increasing thread counts can consume substantial native memory, PIDs, and scheduler capacity. Do not arbitrarily enlarge thread pools or stack sizes, as that can raise total memory usage and worsen the problem.

## 3. Principles for Configuring Nexus Memory

Current Sonatype Memory Overview documentation (updated 2026-11-20) states:

- Both minimum heap and maximum heap must be set; Xms and Xmx should be equal.
- Do not increase heap beyond recommendations or set differing Xms/Xmx arbitrarily.
- The documented minimum heap is 2703M.
- If heap is larger than 8 GB, sufficient RAM is required and G1GC should be enabled per Sonatype guidance.
- Host RAM should be at least 8 GB; at least one-third of host RAM should remain unallocated for the OS and other needs.
- Total max heap + max direct memory should not exceed roughly two-thirds of host RAM per Sonatype guidance.

Specific recommendations also depend on the database. For PostgreSQL/H2, Sonatype guides Xmx as a ratio of host RAM and separate `MaxDirectMemorySize`; legacy OrientDB configurations have different calculations. Use the memory overview table matching your database/version rather than applying one generic formula to every instance.

### 3.1. Example allocation from documentation

Illustrative example for a 16 GB RAM host using PostgreSQL/H2 from Sonatype's table:

```text
-Xms8G -Xmx8G
-XX:MaxDirectMemorySize=4g
```

This is a maximum example from the documentation table, not an automatic recommendation for every 16 GB server. Room must remain for the OS, page cache, a co-located database if on the same host, agents/sidecars, thread stacks, and native components. If Nexus runs in a container, check both the cgroup memory limit and node RAM; a container can OOM even if the host has free RAM.

### 3.2. High heap does not automatically mean increase Xmx

Before increasing heap, determine:

1. Used heap before and after Full/Major GC.
2. Rate of increase in post-GC live set per hour/day.
3. GC pause time and percentage of time the JVM spends in GC.
4. Allocation rate and workload at the time of increase.
5. Direct memory, RSS, container limit, metaspace, and thread count.
6. Database/blob store latency, concurrent tasks, and request volume.

If the post-GC live set is low and stable while the heap frequently fills during peaks, it may simply be normal workload allocation. If the live set grows continuously or native memory hits limits, raising Xmx may only delay the crash or starve the OS of memory.

## 4. Garbage Collection: Read Trends Instead of a Single Pause

GC reclaims dead objects and can introduce application pauses depending on the collector/phase. With G1GC, events typically include young/mixed collections and concurrent marking; Full GCs usually warrant attention, though you must read the cause/reason in the log for context.

### 4.1. Metrics to monitor

| Metric/characteristic | What to observe | Signs needing investigation |
| --- | --- | --- |
| Heap used before GC | Allocation level before collection | Rising unusually fast compared to baseline |
| Heap used after GC | Remaining live set | Trending upward over multiple cycles |
| GC pause duration | Time app is stopped during pauses | p95/p99 rising, pauses exceeding SLO |
| GC frequency | Rate of young/mixed/full GCs | Too frequent, intervals between collections shrinking |
| Full GC count | Number of Full GCs | Repeating or spiking suddenly |
| Allocation rate | Bytes allocated per second | Spikes from requests/tasks or loops |
| Promotion/old-gen occupancy | Long-lived objects | Old gen growing without dropping |
| Concurrent GC duration | Time collector runs in background | Higher CPU or unable to keep up with allocation |
| Safepoint time | Time JVM pauses at safepoints | Total pause exceeds the actual GC portion |

Dashboards can pull metrics from JMX/Prometheus exporters or Nexus metrics endpoints. Metric names and collector types depend on the JVM/Nexus version; do not copy metric names from another exporter without checking.

### 4.2. Example reading a GC timeline

| Time | Heap before GC | Heap after GC | Pause | Assessment |
| --- | ---: | ---: | ---: | --- |
| 10:00 | 5.8 GB | 2.1 GB | 90 ms | High allocation but healthy reclamation |
| 10:10 | 6.4 GB | 2.2 GB | 110 ms | Near baseline |
| 10:20 | 6.8 GB | 3.5 GB | 480 ms | Live set rising, correlate with workload |
| 10:30 | 7.1 GB | 4.9 GB | 1.8 s | Retained heap growing, pauses lengthening |
| 10:40 | 7.8 GB | 6.7 GB | 4.2 s | High pressure; investigate before increasing heap |

Illustrative hypothetical table. Concluding a leak requires multiple cycles under comparable workload conditions; a single spike could be caused by indexing, cache warmup, a large import, or a maintenance task.

## 5. Enabling and Managing GC Logging

Sonatype recommends writing GC logs to a dedicated file with timestamps and rotation so they can be correlated with `nexus.log`/`request.log`. For Java 11/17, Sonatype provides this example:

```text
-Xlog:gc*,classhisto*=trace:file=/nexus-data/log/gc.%t.log:time,uptime:filecount=10,filesize=200M
```

The `/nexus-data` path is only an example. Replace it with your actual data/log directory and verify the filesystem has room for up to 10 files at ~200 MB each (~2 GB total). Class histogram tracing helps when investigating memory retention but can lengthen Full GCs by several seconds; enable it when deep analysis is required rather than by default, as it is heavier than basic GC logging.

### 5.1. Enabling GC logging via jcmd when supported by the JVM

Sonatype notes that Nexus 3.79+ may bundle `jcmd`. If the tool is available and supported by the runtime/JDK, logging can be enabled at runtime:

```bash
jcmd "$PID" VM.log \
  output="file=/nexus-data/log/gc.%t.log" \
  output_options="filecount=10,filesize=200M" \
  what="gc*" \
  decorators="time,uptime"
```

If class histograms are needed, add the `classhisto` tag per Sonatype guidance and weigh the overhead. Verify the PID belongs to the Nexus JVM and the path is writable. Do not run `jcmd` against an unverified PID or write logs to a nearly full volume.

If configured via JVM startup options instead of `jcmd`, changes generally require restarting Nexus; schedule a change window and retain the old configuration for rollback. Do not append new startup options if the instance already has `Xlog` options—merge them according to the deployment's runtime configuration.

### 5.2. Why must logs be rotated?

- Unrotated GC logs can fill up the data disk.
- Without timestamps, it is hard to correlate pauses with requests/tasks.
- Histogram logging can increase log size and Full GC duration.
- Limiting file count/size preserves evidence without consuming unbounded storage.

GC logs are diagnostic data, not a replacement for time-series metrics. Keep retention long enough to compare baselines and incident windows.

## 6. Heap Dumps: Create Only When Storage Is Prepared

A heap dump captures a snapshot of the object graph in the heap and can be nearly as large as the used heap. The file can contain sensitive in-memory contents such as URLs, package metadata, temporary credentials, or request data. Access permissions and retention must be controlled.

Sonatype documents using `jcmd` to enable dumps on `OutOfMemoryError`:

```bash
jcmd "$PID" VM.set_flag HeapDumpPath /some/very/large/space/
jcmd "$PID" VM.set_flag HeapDumpOnOutOfMemoryError true

# Verify runtime flags
jcmd "$PID" VM.flags -all | grep -E 'HeapDumpOnOutOfMemoryError|HeapDumpPath'
```

Replace the path with a dedicated filesystem that has ample space; heap dumps should not be written to small blob store volumes. Verify file permissions, disk capacity, and encryption/transfer procedures before enabling. Never send heap dumps over public channels or attach them to uncontrolled tickets.

Distinguish:

- Heap dump: analyzes which objects hold heap and their reference paths.
- Thread dump: analyzes running/waiting/blocked threads and current stacks.
- GC log: analyzes collector activity over time.

A single heap dump rarely proves a leak on its own. Compare multiple dumps or histograms under similar workload conditions to spot growing object counts/retained sizes.

## 7. Thread Count and Thread Dumps

Threads are units of execution; having threads waiting on I/O or queues is normal. High thread count alone does not prove a leak. Observe counts over time alongside states, stack traces, CPU, and pool usage.

### 7.1. Thread states

| State | Meaning | What to look for |
| --- | --- | --- |
| RUNNABLE | Running or ready to run; may be performing native I/O | High CPU, identical repeating stacks |
| BLOCKED | Waiting on a monitor lock | Multiple threads waiting on the same lock |
| WAITING | Waiting indefinitely for a signal | Unsignaled queue/condition or idle thread pool |
| TIMED_WAITING | Waiting with a timeout | Sleep, wait, or socket timeout |
| TERMINATED | Thread has finished | Normal unless abnormal thread creation churn occurs |

State names are only part of the picture. Read stack traces and group threads by name/pool to see which threads handle HTTP, database, blob store, scheduler, or remote proxies.

### 7.2. Collecting thread dumps via Metrics API

For Nexus Repository 3.81.0 and later:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_MONITOR_USER:$NEXUS_MONITOR_PASSWORD" \
  "$NEXUS_URL/service/rest/metrics/threads" \
  -o thread-dump-$(date -u +%Y%m%dT%H%M%SZ).txt
```

For Nexus 3.80.0 and earlier, the corresponding endpoint is at `/service/metrics/threads`. Metrics endpoints require authentication and appropriate metrics permissions. Support API docs mention administrator or `nx-metrics-all`; current Service Metrics docs use `nexus:metrics:read`. Privilege names depend on the instance's version/role model, so verify the docs and privileges present in your exact instance. Use a dedicated monitoring account; do not grant broad admin access to dashboards.

Collect multiple dumps spaced 10–30 seconds apart during an incident to separate progressing threads from stuck threads. A single point-in-time dump is only a snapshot.

### 7.3. Taking thread dumps from Linux when the endpoint is unavailable

Sonatype also documents capturing dumps from the JVM process on Linux. Depending on the runtime, you can use `jcmd`:

```bash
jcmd "$PID" Thread.print -l > /secure-diagnostics/threads-01.txt
sleep 15
jcmd "$PID" Thread.print -l > /secure-diagnostics/threads-02.txt
sleep 15
jcmd "$PID" Thread.print -l > /secure-diagnostics/threads-03.txt
```

Before running, verify the PID, execution permissions, diagnostics filesystem, and free space. Do not place dump files in a public repository or broadly readable location. If Nexus is unresponsive, gather diagnostics before restarting, because restarting wipes the state of stuck threads.

### 7.4. How to read a thread dump

1. Count total threads and group by name/pool.
2. Look for multiple BLOCKED threads on the same monitor/lock.
3. Look for identical stacks repeating across multiple dumps.
4. Cross-check RUNNABLE threads with CPU; RUNNABLE does not necessarily consume continuous CPU if inside a native call.
5. Inspect database/HTTP/blob store stacks to spot slow I/O.
6. Check the deadlock section if detected by the JVM.
7. Compare dumps over time; threads changing stacks/making progress may simply reflect a slow workload.

Do not immediately enlarge thread pools when queues grow. If the database or remote storage is slow, adding threads lets more requests wait on I/O simultaneously, increasing memory usage and overloading upstream.

## 8. Metrics API and System Status

### 8.1. Endpoints by version

Sonatype documents the following endpoints:

| Endpoint | Available since | Meaning | Permission |
| --- | --- | --- | --- |
| `/service/rest/v1/status` | 3.16.0 | Ready for read operations | None |
| `/service/rest/v1/status/writable` | 3.16.0 | Ready for write operations | None |
| `/service/rest/v1/status/check` | 3.20.0 | Detailed system checks | Admin or corresponding metrics permission |
| `/service/rest/metrics/data` | 3.81.0 | Metrics JSON | Admin or corresponding metrics permission |
| `/service/rest/metrics/ping` | 3.81.0 | HTTP connector ping | Admin or corresponding metrics permission |
| `/service/rest/metrics/threads` | 3.81.0 | Thread dump | Admin or corresponding metrics permission |
| `/service/rest/metrics/prometheus` | 3.81.0 | Prometheus metrics | Admin or corresponding metrics permission |

Before 3.81.0, metrics endpoints used the `/service/metrics/` prefix instead of `/service/rest/metrics/`. Check your Nexus version before configuring collectors. `/status` and `/status/writable` return 200 on success and 503 when unavailable. `/status/check` can return HTTP 200 even if one or more checks fail; you must parse the detailed body rather than checking only the status code. See [System Status and Metrics REST API](https://support.sonatype.com/hc/en-us/articles/226254487-System-Status-and-Metrics-REST-API-for-Sonatype-Nexus-Repository).

### 8.2. Querying JSON metrics

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_MONITOR_USER:$NEXUS_MONITOR_PASSWORD" \
  -H "Accept: application/json" \
  "$NEXUS_URL/service/rest/metrics/data" \
  -o nexus-metrics.json
```

JSON metrics contain gauges/counters that vary by version. Check the actual schema/keys before building dashboards. Do not assume heap, thread, or GC metric names always exist or share identical units across all versions.

### 8.3. Prometheus scrape

```yaml
scrape_configs:
  - job_name: nexus-repository
    metrics_path: /service/rest/metrics/prometheus
    scheme: https
    static_configs:
      - targets:
          - nexus.example.internal
    basic_auth:
      username: $NEXUS_METRICS_USER
      password: $NEXUS_METRICS_PASSWORD
```

This is a conceptual configuration example; Prometheus does not expand environment placeholders in every config format. Use your environment's secret injection mechanism, protect config files, and verify TLS. Do not store plaintext passwords in Git. If deploying an older Nexus version, change `metrics_path` to the legacy endpoint.

## 9. Which Panels Should a JVM/Nexus Dashboard Include?

Build a dashboard sharing a single timeline across JVM, host, and requests:

| Group | Panel | Why needed |
| --- | --- | --- |
| JVM heap | Used/max, post-GC used, old-gen occupancy | Distinguish allocation peaks from retained memory |
| GC | Pause p50/p95/max, count, full GC, time spent | Quantify impact on latency |
| Allocation | Allocation rate, promotion rate if available | Identify object-heavy workloads |
| Direct/native | Direct buffer used, process RSS, container working set | Detect off-heap memory usage |
| Threads | Live thread count, state count, pool active/queue | Spot thread growth and saturation |
| CPU | Process CPU, host CPU, container throttling | Separate CPU pressure from GC/blocked waits |
| Nexus requests | Request rate, status, latency, bytes | Tie JVM pressure to workload |
| Storage/DB | Blob store I/O/latency, DB connections/latency | Detect bottlenecks outside the JVM |
| Host/container | RAM limit, free memory, OOM events, PID count | Ensure the process retains headroom |

### 9.1. Correlation matters more than an isolated dashboard

For example:

- GC pauses rising alongside request p99: JVM pauses may be contributing to latency.
- Stable heap but rising RSS: inspect direct/native memory, thread stacks, or mmap.
- Thread count rising with DB connection waits: check pool/DB latency instead of merely adding threads.
- High CPU with low GC pauses: check hot loops, compression, indexing, or request handlers.
- Low CPU with many BLOCKED threads: look for lock contention or I/O waits.
- Post-GC heap rising over hours and histograms showing growing object types: investigate cache/retention or leaks.

## 10. Baseline-Based Alerting

Do not use a single 80% heap threshold as the sole alert for every Nexus instance. Use baselines tailored to workload, version, database, and peak hours.

| Signal | Suggested alert | Investigation step |
| --- | --- | --- |
| Continuously rising post-GC heap | Upward slope across multiple cycles/hours | Heap histogram/dump, caches, workload |
| Prolonged GC pauses | p95/max exceeds SLO or multiples of baseline | GC log, allocation, Full GC, safepoints |
| Repeated Full GCs | Multiple occurrences in a short window | Live set, direct memory, heap sizing |
| Abnormal live thread growth | Exceeding baseline over time | Thread dumps, pool config, queues |
| Rising BLOCKED threads | Multiple threads on the same lock | Monitor owner and deadlock |
| Container memory near limit | RSS/working set approaching limit | Heap + direct + native + sidecars |
| OOMKilled / Java OOM | Any occurrence | JVM error, kernel/container events, dumps |
| Nexus write status 503 | Writable check failing | Frozen server, DB/storage/system status |
| Request latency rising with GC | p95/p99 spiking concurrently | Correlate `request.log` with GC timeline |

Alerts should include runbook links, dashboard links, instance/node, version, and timestamp. Avoid isolated alerts that create noise without a clear verification action.

## 11. Incident Investigation Procedure

### 11.1. Nexus is slow or unresponsive

1. Record timestamp, request ID, user symptoms, and affected node.
2. Collect metrics, multiple thread dumps, GC logs, and system telemetry before restarting.
3. Read `nexus.log` and `request.log` on the same timeline.
4. Check CPU, host/container RAM, cgroup OOMs, PID/thread counts, and disk I/O.
5. Identify blocked threads, lock contention, GC pauses, or I/O waits.
6. Check the database/blob store and reverse proxy/load balancer.
7. Restart only after gathering evidence or when required to restore service under incident policy.

Sonatype recommends collecting thread dumps and system diagnostics before restarting, then inspecting `nexus.log`/`request.log`, JVM memory settings, system logs, and telemetry. Restarting too early can destroy thread/heap state needed for RCA.

### 11.2. Java heap OOM

- Retrieve the JVM error log and identify the OOM type.
- Inspect the heap dump if configured and disk space allowed.
- Cross-check the GC log prior to the OOM; look for repeated Full GCs, post-GC occupancy, and allocation rates.
- Analyze the heap dump with approved tools to find dominators/retained size.
- Compare object counts, maps/caches, classloaders, and reference chains.
- Inspect unusual workloads/tasks at the time heap grew.
- Adjust Xmx only after verifying host/container headroom and database type.

### 11.3. Direct memory or native OOM

- Check process RSS/working set and container `memory.current`/limit.
- Check Java error logs for Direct buffer memory or native allocation failures.
- Check thread counts, stack memory, metaspace, code cache, and native libraries.
- Compare heap used against total process memory; free heap does not mean the process has free RAM.
- Verify direct memory sizing against Sonatype documentation and version.

### 11.4. Thread exhaustion or lock contention

- Capture multiple thread dumps 10–30 seconds apart.
- Group threads by name and state; find repeating stacks and monitor locks.
- Check deadlock reports.
- Correlate with request latency, DB pool, outbound HTTP, and storage.
- Check cgroup PID limits/ulimit if the JVM cannot spawn new threads.
- Identify which pool is bottlenecked before changing pool sizes.

## 12. Hands-On Exercise: Diagnosing Rising Heap and Thread Counts

**Lab scenario:** Self-hosted Nexus runs on a single node with 16 GB RAM and PostgreSQL. Users report rising p99 latency during peak build hours. Post-GC heap grows from 2 GB to 6 GB over several hours; live threads double over baseline; GC pauses lengthen. The goal is to gather evidence and determine whether to investigate heap retention, blocked threads, or storage/database.

### Execution

1. **Inventory:** record Nexus version, Java runtime, database, heap Xms/Xmx, `MaxDirectMemorySize`, host/container memory limit, and CPU count.
2. **Baseline:** collect JSON/Prometheus metrics, process RSS, thread counts/states, and request latency during 30 normal minutes.
3. **Peak observation:** collect the same metrics during peak build hours; mark cleanup/index/backup task windows.
4. **GC logging:** confirm GC logs have timestamps and rotation; if missing, enable via staging/change control.
5. **Heap trend:** compare used heap before/after GC across multiple cycles; calculate post-GC live set and note the slope.
6. **Thread dumps:** capture at least three dumps 15 seconds apart; group by thread name/state and compare stacks.
7. **Host checks:** check RSS, container memory limit, CPU throttling, PID limits, disk I/O, and OOM events.
8. **Nexus correlation:** cross-check `nexus.log`, `request.log`, status checks, and task timelines.
9. **Hypothesis:** classify evidence into allocation pressure, retained heap, direct/native pressure, blocked threads, or downstream I/O.
10. **Capacity review:** check Xmx/`MaxDirectMemorySize` against host RAM per database type and Sonatype Memory Overview; do not increase heap without headroom.
11. **Mitigation:** address the identified workload/task or bottleneck; apply memory/pool changes only through testing and change review.
12. **Verify:** monitor at least one comparable workload cycle and compare p95/p99, GC pauses, live set, RSS, and thread count.
13. **RCA:** archive metric snapshots, GC logs, thread dumps, error logs, and tuning decisions with an owner.

### Acceptance Form

| Code | PASS condition | Evidence |
| --- | --- | --- |
| JVM-OBS-01 | Accurately recorded version, Java, database, and memory limits | Runtime inventory |
| JVM-OBS-02 | Dashboard distinguishes heap from process/container memory | Dashboard screenshot/query |
| JVM-OBS-03 | Post-GC heap trend captured | GC log/metric timeline |
| JVM-OBS-04 | GC log has timestamps and rotation | File config and sample log |
| JVM-OBS-05 | Collected at least three thread dumps | Diagnostics bundle |
| JVM-OBS-06 | Classified thread states and repeating stacks | Thread analysis |
| JVM-OBS-07 | Correlated request latency, GC, and task timeline | Correlated timeline |
| JVM-OBS-08 | Verified remaining host/container memory headroom | RSS/cgroup/host metrics |
| JVM-OBS-09 | Evidence-backed root cause hypothesis | RCA notes |
| JVM-OBS-10 | Changes tested with rollback plan | Change record |
| JVM-OBS-11 | Post-remediation latency/GC/threads returned to target baseline | Before/after metrics |
| JVM-OBS-12 | Alerts and runbook created for recurring incidents | Alert rules/runbook |

**Self-check questions:** Does high used heap always mean a memory leak? What does the post-GC live set reveal? Why can increasing Xmx cause a container OOM even with free heap? How does direct memory differ from heap? How do GC pauses differ from total GC time? When can histogram logging introduce overhead? Does a RUNNABLE thread always mean high CPU? Why take multiple thread dumps? How did metrics endpoints change in Nexus 3.81.0? Why collect diagnostics before restarting?

Learners pass when they collect heap/GC/thread evidence, correlate it with requests and host resources, form an evidence-based hypothesis, and propose controlled memory/pool adjustments with post-deployment verification.

## 13. Official References

- [Sonatype — Nexus Repository Memory Overview](https://help.sonatype.com/en/nexus-repository-memory-overview.html): heap, direct memory, host RAM, Xms/Xmx, and database-specific recommendations.
- [Sonatype Support — Java Garbage Collection Logging](https://support.sonatype.com/hc/en-us/articles/360000870607-Java-Garbage-Collection-Logging): GC logs, histograms, jcmd, heap dump flags, rotation, and timestamps.
- [Sonatype Support — System Status and Metrics REST API](https://support.sonatype.com/hc/en-us/articles/226254487-System-Status-and-Metrics-REST-API-for-Sonatype-Nexus-Repository): status, metrics JSON, ping, thread dump, and Prometheus endpoints by version.
- [Sonatype — Service Metrics Data API](https://help.sonatype.com/en/service-metrics-data-api.html): JSON metrics and `nexus:metrics:read` permission.
- [Sonatype — Logging](https://help.sonatype.com/en/logging.html): `nexus.log`, `request.log`, log viewer, and log retention.
- [Sonatype Support — Troubleshoot Nexus Repository crash or no response](https://support.sonatype.com/hc/en-us/articles/43632854386963-How-to-troubleshoot-when-Nexus-Repository-suddenly-crashed-or-is-not-responding): pre-restart diagnostics, thread dumps, system memory, and logs.
- [Oracle — Java command reference](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): unified JVM logging and GC log configuration.
