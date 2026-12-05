# Observing Heap, GC, Compaction, and Storage Pressure

In a **Spring Data Cassandra** application, a slow request does not necessarily originate from a poorly written CQL query. Latency can climb because the **Java application heap is under pressure**, **Garbage Collection (GC) pauses threads for too long**, a **Cassandra node is compacting many SSTables**, or **disks are nearly full**, causing background tasks to contend with reads/writes for I/O. Because these factors interact, performance observability must connect **application → Java Driver → Cassandra coordinator/replica → disk**.

This lesson belongs to the **Observability and Operations** chapter of **SPRING_DATA_CASSANDRA**. Its goal is to identify the right components to measure, interpret heap/GC/compaction/storage signals, analyze realistic scenarios, and choose remediation actions safe for Cassandra's distributed data model. Specific metric names and tool capabilities can vary by Cassandra, Java Driver, Spring Boot, and monitoring system versions; verify them against your deployed versions.

## 1. How Do the Four Signal Groups Relate?

Imagine a service writing events, querying by tenant, and returning data through a repository:

```text
HTTP request
    |
    v
Spring Service / CassandraRepository / CassandraTemplate
    |               APPLICATION JVM
    |               - heap / allocation / GC pause
    |               - pool / driver timeouts
    v
CqlSession / Cassandra Java Driver
    |
    v
Cassandra Coordinator
    |               CASSANDRA NODE JVM
    |               - heap / off-heap / GC
    |               - request queues / read latency
    v
Replica(s)
    |               STORAGE & BACKGROUND TASKS
    |               - memtable, commit log
    |               - SSTables, compaction, tombstones
    |               - disk space / disk I/O
    v
Read / Write result
```

A typical cascading issue:

1. The application continuously deletes or updates large amounts of data, creating extra **tombstones** and new SSTables.
2. Compaction must read and rewrite SSTables; when generated too rapidly, the compaction backlog grows.
3. Disks become busy or available capacity drops, causing read/write latency to rise.
4. The driver waits longer; pending requests accumulate in the application.
5. The application retains more objects, response buffers, or request contexts; allocation and GC pressure can increase.
6. API p99 increases, even though repository logic and CQL have not changed.

The reverse happens too: the application returns an oversized result set, maps huge numbers of entities, and triggers **GC in the application JVM**, while Cassandra nodes remain healthy. Therefore, when you see a "high heap" chart, the first question is: **which process's heap?**

| Group | Where to observe | Key signals | Diagnostic question |
| --- | --- | --- | --- |
| Application JVM | Spring Boot / Micrometer / JFR | Heap used/committed/max, allocation, GC pauses, thread count | Is the API slow due to mapping, buffering, or service GC? |
| Cassandra JVM | JMX / exporter / GC logs | Heap, GC pause/frequency, CPU, off-heap/direct memory | Is the node paused or starved of resources to serve requests? |
| Compaction | JMX / `nodetool compactionstats` | Pending tasks, running compactions, bytes processed, duration | Are new SSTables being merged fast enough for write/TTL rates? |
| Storage | Host/container metrics / `nodetool tablestats` | Disk used/free, IOPS, latency, SSTable size/count, snapshots | Is there room for new writes, compaction, streaming, and recovery? |
| Query path | Driver + server metrics | p95/p99, timeouts, retries, tombstones read, partitions | Which query/partition is tied to the pressure? |

## 2. Distinguishing Heap, Off-Heap, Page Cache, and Disk Space

The **JVM heap** is the memory region managed by GC. However, a Cassandra process's memory footprint is not just heap:

- **Heap**: many Java structures, request objects, and metadata; usage depends on version and configuration.
- **Off-heap/direct/native memory**: certain caches, native allocations, and Cassandra/driver components; not fully captured by `jvm_memory_used_bytes{area="heap"}`.
- **OS page cache**: RAM used by the operating system to cache SSTable data on disk; this can be critical for Cassandra reads.
- **Disk**: commit logs, SSTables, indexes, snapshots, streaming data, and temporary operational files.

Do not conclude "the node has plenty of heap, so it has plenty of RAM": the OS and native buffers can still run short of RAM. Likewise, do not assume "RAM used near 100%" is bad if most of it is reclaimable page cache. Separate **process RSS, JVM heap, off-heap, and OS available memory**.

In Spring Data Cassandra, the application JVM also has memory layers: entities materialized by `CassandraTemplate`, collections returned by repositories, DTOs, and Java Driver buffers. A query reading hundreds of thousands of rows and calling `toList()` can create immediate memory pressure in the service, even when the CQL statement runs cleanly on the server.

### Minimal Set of Memory Metrics

| Metric | Meaning | Careful interpretation |
| --- | --- | --- |
| Heap used / max | Heap occupancy at measurement time | "High used" after warmup is not proof of a leak; examine post-GC curves and trends. |
| Old generation / live set after GC | Volume of long-lived objects | Steady growth across many GC cycles is a signal to investigate. |
| Allocation rate | Bytes of new objects per second | Sudden spikes may stem from query mapping, page size, or traffic. |
| GC pause p95/p99, total GC time | Frequency and duration threads are paused | Correlate pause timestamps with latency/timeout spikes. |
| Direct / off-heap / RSS | Memory outside heap or total footprint | Surfaces RAM pressure not visible inside heap. |
| OS available memory / page faults | Capacity to serve workload and cache | Rising swapping or major page faults degrades latency. |

There is no single fixed heap usage percentage that is universally "safe" for every collector. Look at **heap reclamation cycles, GC overhead, headroom, and actual load**.

## 3. Observing the Spring Data Cassandra Application JVM

If the application uses Spring Boot with Actuator and Micrometer, JVM metrics can be exposed via an endpoint for Prometheus or an equivalent monitoring system.

Guiding configuration example:

```yaml
# application.yml — example, requires actuator + matching registry
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    tags:
      application: order-service
```

Exposing the `prometheus` endpoint depends on registry dependencies and security policies. In production, restrict access and avoid exposing sensitive health details/metrics to the Internet. Observable meters include memory, GC, CPU, and threads; exact names vary by registry/binder and version.

Common Micrometer/Prometheus metric groups:

```promql
# Common metric name examples; verify actual names after scraping.
jvm_memory_used_bytes{area="heap"}
jvm_memory_max_bytes{area="heap"}
jvm_gc_pause_seconds_count
jvm_gc_pause_seconds_sum
process_resident_memory_bytes
process_cpu_usage
```

**Charting note:** `jvm_gc_pause_seconds_count` counts GC events, while `jvm_gc_pause_seconds_sum` sums GC duration. `rate(...[5m])` gives event frequency or GC time per wall-clock second; it is **not p99 GC pause**. To read percentiles, you need appropriate histograms/distributions or GC/JFR analysis tools rather than dividing sum by count.

A reference ratio:

```promql
# Heap used / max ratio of an application.
# Meaningful only when corresponding series share labels and max is finite.
sum by (instance) (jvm_memory_used_bytes{area="heap"})
/
sum by (instance) (jvm_memory_max_bytes{area="heap"})
```

Do not aggregate all instances into a single average if your goal is finding **one instance** suffering from GC or memory pressure. On dashboards, break down at least by application, instance/pod, and deployment environment.

### Measuring Individual Cassandra Operations at the Application Layer

A Spring Data repository call may execute multiple queries or materialize many objects. Create application meters with **low-cardinality tags** to locate pressure-inducing operations:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

public final class EventQueryFacade {

    private final EventReader reader;
    private final MeterRegistry registry;

    public EventQueryFacade(EventReader reader, MeterRegistry registry) {
        this.reader = reader;
        this.registry = registry;
    }

    public List<EventView> recent(UUID tenantId, Instant from, int limit) {
        Timer.Sample sample = Timer.start(registry);
        boolean success = false;

        try {
            List<EventView> result = reader.recent(tenantId, from, limit);
            success = true;
            return result;
        } finally {
            sample.stop(Timer.builder("app.cassandra.read.duration")
                    .tag("operation", "events_recent")
                    .tag("outcome", success ? "success" : "error")
                    .register(registry));
        }
    }
}
```

Here `EventReader` and `EventView` are application-defined interfaces/DTOs. The snippet illustrates timer placement; it does not replace measuring the full HTTP path. **Never put `tenantId`, primary keys, raw CQL text, or exception messages as metric labels**, as cardinality is very high and sensitive data can leak.

Combine three perspectives to localize pressure:

- HTTP p99 rises, `app.cassandra.read.duration` stays low, app GC pauses rise → check mapping outside the timer, serialization, thread pools, and request processing.
- `app.cassandra.read.duration` rises, driver timeouts rise, app GC is normal → investigate Cassandra nodes, network, consistency, and queries.
- Both app GC and Cassandra latency rise → bidirectional correlation may exist; examine timelines and workload shifts before concluding root cause.

## 4. Observing Heap and GC on Cassandra Nodes

Cassandra runs on its own JVM separate from the application. Collect JVM metrics for **each node**, not just a coordinator or representative node. Primary sources:

1. Cassandra **JMX**, via an exporter/agent configured by operations.
2. **GC logs** of the running JVM, collected and analyzed for long pauses, allocations, and frequency.
3. **JFR/JVM tooling** if JVM version and deployment policies allow.
4. **OS metrics**: CPU, available memory, RSS, swap, disk I/O, file descriptors, network.

Examples of standard Java MBeans:

```text
java.lang:type=Memory
java.lang:type=MemoryPool,name=...
java.lang:type=GarbageCollector,name=...
java.nio:type=BufferPool,name=direct
```

Cassandra also exposes its own metrics via JMX, such as **ClientRequest**, **Table/Keyspace**, **Compaction**, and **ThreadPools** groups. **Exact MBean/counter names must be checked on your running version**, especially when using a JMX exporter mapping them to Prometheus.

### Reading GC Charts Correctly

A "sawtooth" heap graph—rising with allocations and dropping after GC—is usually normal behavior. Watch for:

- **GC frequency**: at the same traffic level, is GC happening much more often?
- **Pause duration**: do p95/p99 and max pauses align with timeouts/app latency spikes?
- **Old generation/live set after GC**: is it creeping upward over time even after load drops?
- **CPU spent on GC**: is the collector consuming an abnormal CPU share, competing with request processing?
- **Off-heap memory and RSS**: is RAM pressure manifesting in server GC or coming from native/page cache?
- **Restarts/OOM**: simply enlarging heap may mask rather than fix data distribution or high-allocation queries.

Do not assume "increasing `-Xmx` always fixes GC". Raising heap can add headroom, yet it shrinks RAM available for page cache or alters GC pause behavior depending on collector and JVM. Heap sizing must reflect dataset size, workload, physical RAM, container limits, and guidance for your Cassandra version.

### Example: Collecting GC Logs

With a JVM supporting Unified Logging (such as Java 11/17), a configuration like this illustrates log rotation:

```text
-Xlog:gc*,safepoint:file=/var/log/cassandra/gc.log:time,uptime,level,tags:filecount=10,filesize=20M
```

This is an **example JVM option**, not a command to run live on a traffic-serving node. Paths, file write permissions, service names, Java version, and existing logging configuration must be verified before applying; changing JVM arguments typically requires a planned restart.

A single long GC pause log line is only a **symptom**. Correlating it with timestamps of request timeouts, compaction activity, allocations, disk I/O, and workload leads to reliable root causes.

## 5. What Is Compaction and Why Does It Affect Performance?

Cassandra writes data via an LSM-tree mechanism: updates enter memtable/commit log and flush into immutable SSTables. Over time, a single logical row may span multiple SSTables. **Compaction** reads and rewrites SSTables according to the configured strategy to merge data versions, manage tombstones, and optimize the read path.

Resources compaction can consume:

- **Disk I/O**: reading old SSTables, writing new SSTables.
- **CPU and memory**: processing keys, metadata, and compression/decompression depending on settings.
- **Disk headroom**: output SSTables must be written before input files become eligible for deletion.
- **Storage bandwidth** competing with reads, writes, and streaming.

Thus, a node with **plenty of free heap** can still be slow because compaction saturates I/O. A node with many SSTables may also need to read more data structures to answer a single query.

### Compaction Strategies and Workload Patterns

| Strategy | General characteristics | What to watch when observing |
| --- | --- | --- |
| STCS (SizeTieredCompactionStrategy) | Groups similarly sized SSTables; often fits certain write-heavy workloads | SSTable count, read amplification, disk headroom during compaction |
| LCS (LeveledCompactionStrategy) | Organizes data into levels to bound overlap | Write amplification, pending work, read latency stability |
| TWCS (TimeWindowCompactionStrategy) | Groups SSTables by time windows | Fits certain time-series/TTL workloads when writes and expirations align cleanly over time; watch out-of-order/late timestamps |

**Do not choose TWCS just because a table has a timestamp column.** Retroactive updates, uneven deletes, or mixed TTL distributions can cause compaction/tombstone behavior to diverge from expectations. Evaluate workload, Cassandra version, and test benchmarks before changing strategy.

### Viewing Compaction Work with nodetool

```bash
# Run on Cassandra host/pod with appropriate permissions
nodetool compactionstats

# Per-table storage/SSTable/tombstone statistics
nodetool tablestats perf.events_by_tenant_day

# Thread pool status / pending and dropped tasks
nodetool tpstats
```

These commands are primarily for **observation**; they do not start major compactions or mutate data. Formatting, units, and specific fields vary by version. In particular, **pending compaction tasks** is a point-in-time count of queued tasks, **not remaining wait time**.

Signals of compaction pressure are stronger when they occur together:

1. Pending compactions rise steadily across multiple observation intervals.
2. SSTable volume and relevant SSTable counts keep climbing.
3. Disk I/O utilization/latency climbs high or I/O throughput saturates.
4. Read/write p95/p99 and timeouts rise in the same time window.
5. Free disk drops faster than expected from business write rates.

A brief spike in pending tasks right after flushing multiple memtables is not necessarily a problem. More concerning is when **task generation rate exceeds steady processing rate over a prolonged period**.

## 6. Measuring Storage Pressure Accurately

A Cassandra node holds several types of data on disk: table and index SSTables, commit logs, snapshots, streaming data, and system files. Four numbers are not interchangeable:

- **Logical size**: estimated business data per schema.
- **Data load** reported by Cassandra via `nodetool status`: data volume managed by the node, not filesystem `df` utilization.
- **Disk used/free**: actual usage on each volume/mount storing Cassandra data.
- **Disk I/O latency/throughput**: actual performance of the device or storage system; can bottleneck well before disk fills up.

Basic inspection commands:

```bash
# Cluster status, ownership, and load info reported by Cassandra
nodetool status

# Size, SSTables, and per-table statistics
nodetool tablestats perf.events_by_tenant_day

# Actual mount free space and usage
df -h

# List snapshots managed by Cassandra
nodetool listsnapshots
```

`df -h` must run on **the host/container mounting the actual data volume**. If a pod uses a PersistentVolume, understand the mount point and how storage reports quotas; the container root filesystem may not be where SSTables live. Aside from the Cassandra data directory, also check commitlog/snapshot volumes if mounted separately.

### Why Should Disk Never Approach 100%?

During compaction, Cassandra may need to keep **both input and output files temporarily on disk simultaneously**. Furthermore, streaming, bootstrap, repair, snapshots, and normal data growth all need headroom. When disk nears full:

1. Compaction may lack sufficient space to finish.
2. Old SSTables persist; read amplification and space usage fail to drop as expected.
3. New writes, flushes, or maintenance may fail, impacting availability.
4. If multiple nodes run short of space together, load rebalancing or streaming may become impossible.

There is no universal "80% is always dangerous" or "20 GB free is always enough" rule across every cluster. Forecast **disk growth rate**, size of compactions needed, volume limits, data skew across nodes, and headroom for failures/rebuilds. For large tables or heavy write traffic, absolute free bytes matter as much as percentages.

### Impact of TTL, Deletes, Tombstones, and Snapshots

Cassandra marks deletions with tombstones. TTL-expired data does not necessarily free disk space immediately: immutable SSTables and tombstone/compaction rules dictate when bytes can be reclaimed. Copies on other replicas that have not yet seen a tombstone also tie into deletion safety and repair processes.

Snapshots typically use hard links or equivalent mechanisms depending on filesystem and version; reported "snapshot size" should not be mechanically added to SSTable size when estimating actual disk usage. However, snapshots can retain old SSTables that would otherwise be freed after compaction. When disk usage grows unexpectedly, check snapshots and retention policies; **never manually delete SSTable/snapshot files directly on the filesystem**.

Tombstone pressure typically surfaces in queries reading large amounts of deleted or expired data; monitor read latency, tombstone-related metrics/warnings, and schema/time-bucket design. Do not use `ALLOW FILTERING` or merely shrink page size to mask a query with heavy read amplification.

## 7. Assembling Telemetry into an Operations Dashboard

A useful dashboard aligns on a shared timeline and drills down **application → Cassandra cluster → node → keyspace/table**. Example layout:

| Panel | Series / metrics | Value during investigation |
| --- | --- | --- |
| User experience | API request rate, p95/p99, errors/timeouts | Pinpoints when user impact began |
| Spring application | Heap, allocation, GC pauses, threads/CPU, driver in-flight/errors | Separates client bottlenecks from server bottlenecks |
| Cassandra requests | Read/write latency, timeouts, unavailable, per-node failures | Identifies DB-side issues |
| Cassandra JVM | Heap used/max, GC pauses, CPU, RSS/off-heap | Detects pressure on specific nodes |
| Compaction | Pending/running tasks, bytes processed, SSTable count | Shows background backlogs and read amplification |
| Disk | Used/free, IOPS, throughput, I/O latency, filesystem saturation | Reveals lack of headroom or I/O bottlenecks |
| Data model | Partition size, tombstones, row/cell reads, table stats | Shows which query/table drives heavy work |
| Operations events | Deploys, schema changes, repair, bootstrap, compaction config changes | Correlates changes with incident onset |

### Prometheus/JMX Exporter: Metric Naming Caveats

Prometheus does not know every Cassandra metric by default. You need a **JMX exporter or equivalent collector** with mapping rules, then confirm actual series names via the endpoint. JMX groups like `org.apache.cassandra.metrics:type=Compaction,name=PendingTasks` or table metrics may be renamed by the exporter. Thus, the following PromQL queries illustrate **analytical structure**, not a guarantee those exact metric names exist in every cluster:

```promql
# Application JVM: total GC pause rate (GC seconds / wall-clock second).
sum by (instance) (
  rate(jvm_gc_pause_seconds_sum{application="order-service"}[5m])
)

# Application JVM: heap usage ratio by instance.
sum by (instance) (
  jvm_memory_used_bytes{application="order-service",area="heap"}
)
/
sum by (instance) (
  jvm_memory_max_bytes{application="order-service",area="heap"}
)
```

For Cassandra, find the exact series your exporter emits for **heap/GC, pending compaction, read latency, and disk I/O** and build corresponding dashboard panels; never invent specific Prometheus names without knowing the exporter mapping. Scrape per node and choose bounded-cardinality labels; avoid labeling by `tenant_id`, partition key, or CQL containing user data.

Dashboards must show **concurrent load**. When RPS doubles, more GC cycles and higher IOPS are not necessarily errors; error rates, p99, and backlog growth rates distinguish healthy scaling from resource exhaustion.

## 8. Incident Diagnosis Workflow: Start from Impact, Gather Evidence

Use a repeatable investigation flow and avoid destructive actions before knowing the root cause.

### Step 1 — Confirm Symptoms

Determine the timeframe, affected applications/endpoints, error rate, p95/p99, consistency level, query type, and handling nodes. Compare against the same hour/day previously and check recent deployments or schema changes.

### Step 2 — Separate Application from Cassandra

- If **HTTP p99 rises while driver/server latency stays flat**, inspect app heap/GC, thread starvation, serialization, or calls to other services.
- If **driver latency, server latency, and timeouts rise together**, shift focus to Cassandra/network.
- If only one app instance is slow, inspect that instance before blaming the whole cluster.
- If only one Cassandra node is slow, check token ownership, hot partitions, disk, and GC on that node.

### Step 3 — Correlate Heap/GC with Compaction and Disk

```text
API p99 rises / timeouts rise
             |
             v
  App GC pauses rising?
      /              \
    Yes               No
    |                  |
Check entities,       Driver/DB latency rising?
page size, allocation      /         \
& buffering               No          Yes
                          |            |
                      Network/pool    Cassandra node:
                      other/scheduler GC? compaction? disk?
                                         |
                                 +-------+-------+
                                 |               |
                           Compaction backlog   Disk nearly full
                           + I/O saturated      or slow I/O
                                 |               |
                          Schema / write rate   Headroom / snapshots /
                          TTL / SSTables        capacity / streaming
```

This decision tree is for **narrowing scope**, not claiming every symptom has a single cause. For example, GC and compaction can rise together under heavy write workloads.

### Step 4 — Inspect Status via Read-Only Commands

```bash
nodetool status
nodetool compactionstats
nodetool tpstats
nodetool tablestats perf.events_by_tenant_day
df -h
```

Compare results over time: take a snapshot during the incident and 5–15 minutes later (or an appropriate interval) to see whether backlogs are shrinking or growing. Never rely on a single `nodetool status` call to conclude "disk has enough room". Alongside read-only commands, check host metrics for I/O latency, CPU, RSS/GC logs, and application logs.

### Step 5 — Check Query and Data Model

If pressure centers on a specific table/query:

- Verify CQL includes the full partition key, valid clustering restrictions, and does not rely on `ALLOW FILTERING`.
- Inspect partition sizes, hot keys (from safe telemetry), and rows/tombstones traversed on the read path.
- Check whether the application bounds results, uses paging, and enforces appropriate timeouts.
- Check recent changes in TTL, deletions, data retention windows, and compaction strategy.
- If a few tenants/buckets are oversized, consider smaller buckets or an alternative query-driven read table; such modeling requires separate benchmarking and a migration plan.

### Step 6 — Choose Remediation Matching the Cause

Modify read paths, optimize data, shed load cleanly, or add capacity based on evidence. Avoid jumping first to enlarging heap or restarting nodes, as that can mask compaction debt or disk pressure. Any changes to topology, compaction, or repair must follow dedicated operational procedures and verify cluster recovery capacity.

## 9. Three Illustrative Operational Scenarios

### Scenario A — Application Exhausts Heap Headroom Reading Large Pages

**Context:** A Spring Data Cassandra endpoint recently replaced a bounded query with `repository.findAll()`, converted every entity to a DTO, and returned JSON.

**Observations:**

- HTTP p99 spikes across several application pods.
- App `jvm_memory_used_bytes` and allocation rate surge; app GC pauses align with slow requests.
- Cassandra node heap/GC and server read latency show no matching spike.
- Object counts and response payload sizes grow.

**Strong hypothesis:** The application materializes too many entities on the heap, creating garbage collector pressure. Confirm via heap dumps/JFR using appropriate environment tooling.

**Remediation:** Bound results, implement API paging/cursors, avoid holding entire result sets in a `List` unnecessarily; select only needed columns and re-measure allocation and p99. **Driver page size does not limit total rows** if application code still iterates through the whole result set.

### Scenario B — Write Burst Creates Compaction Backlog

**Context:** Write volume surges over a short period, producing many flushes and new SSTables.

**Observations:**

- `nodetool compactionstats` shows pending tasks climbing across repeated checks.
- Disk I/O latency and utilization rise, and read p99 climbs.
- SSTable count or table disk size grows.
- Node heap may look normal; GC pauses are not necessarily the primary factor.

**Strong hypothesis:** SSTable creation rate outpaces compaction throughput or storage I/O is saturated.

**Remediation:** Inspect write rate, compaction strategy, partition sizes, I/O capacity, and free disk headroom. Throttle ingestion if business SLAs allow; plan additional capacity or schema/workload optimization. Avoid manually running **major compaction** on an I/O- or disk-constrained cluster: it can increase load and temporarily demand even more disk space.

### Scenario C — Disk Usage Grows Even Though Live Row Count Drops

**Context:** A table uses TTL, and the system recently increased delete frequency; operators expect disk usage to fall immediately.

**Observations:**

- Filesystem usage keeps growing or fails to shrink.
- SSTables/tombstones and compaction activity rise.
- Old snapshots remain within retention, or a compaction backlog exists.
- Queries on partitions with heavy expired data start slowing down.

**Hypotheses to verify:** Space has not been reclaimed because data/tombstones still reside in SSTables, compaction has not caught up, or snapshots retain old files. You cannot assume space frees up solely because "TTL expired".

**Remediation:** Check `tablestats`, snapshot retention, `gc_grace_seconds`/repair policies, and compaction state. Review time-bucket/TTL modeling and compaction strategy. Only purge snapshots or adjust retention through approved procedures; **never delete SSTables manually or arbitrarily shorten tombstone safety mechanisms**, as this risks data integrity.

## 10. Alerting Based on Trends and Impact

Good alerts pair **user-facing symptoms** with **resources and backlogs**. The following examples are directional, not universal default thresholds for every system.

| Alert signal | Directional condition | Avoiding false positives |
| --- | --- | --- |
| API read/write p99 rising | Exceeds SLO over a sustained window alongside rising errors/timeouts | Compare with RPS and recent releases |
| Cassandra request timeouts | Sustained rise in timeout/unavailable rate | Separate network/driver issues from server issues |
| High GC pauses | GC time/pauses exceed baseline and coincide with latency spikes | Distinguish brief warmup spikes from prolonged GC |
| Rising heap live set | Post-GC retained heap trends upward across multiple cycles | Inspect traffic and allocation concurrently |
| Compaction debt | Pending tasks climb steadily while throughput falls behind | Check for brief flush bursts |
| Low disk headroom | Forecasted free disk insufficient for compaction/streaming/growth | Track absolute free bytes per volume |
| Disk I/O saturation | I/O latency climbs alongside read/write p99 | Separate high throughput that remains responsive |
| Hot partitions / tombstones | Slow queries on a specific table/partition, warnings/metrics rising | Do not conclude from a single sample |

For disk pressure, compute **estimated time until dangerous threshold** from growth rate, variance over time, and maintenance headroom. For GC and compaction, calibrate thresholds from your cluster's own baseline under normal traffic. Picking arbitrary neat numbers unconnected to SLOs and real data leads to alert fatigue.

When an alert fires, the runbook should specify: dashboard links, safe inspection commands, how to identify affected nodes/partitions, owner, actions requiring approval, and confirmation criteria showing the incident has subsided. Do not put operational cluster control permissions into the Spring application itself.

## 11. Actions to Avoid Without Sufficient Evidence

| Risky reflex | Why it can worsen the situation | First action to take instead |
| --- | --- | --- |
| Enlarging Cassandra heap as soon as p99 rises | May shrink page cache and alter GC without fixing disk I/O | Inspect GC pauses, RSS, page cache, and disk metrics |
| Restarting nodes because pending compactions are high | Loses progress/adds churn without removing backlog cause | Check pending trends, write rate, I/O, and recovery headroom |
| Running major compaction when disk is nearly full | Can require extra space and generate heavy I/O | Measure headroom, compaction strategy, and schedule maintenance |
| Manually deleting SSTable or snapshot files | Can corrupt data/metadata and violate retention policies | Use supported administrative tools after checking backups |
| Lowering GC grace without checking repair/replication | Can break deletion/tombstone safety if replicas lag | Review repair policy and replication model |
| Enabling CQL tracing on every request | Adds overhead and generates massive diagnostic data | Trace representative queries selectively |
| Blaming Cassandra when app heap rises | Could be entity mapping or returning oversized Lists | Compare app GC, driver, and server latency together |
| Drawing conclusions from `nodetool status` "Load" | Load is not filesystem free space | Check actual disk used/free on the proper mount |

Do not assume a `nodetool` command is safe just because its name looks familiar. The read-only status commands in this lesson are for investigation; commands changing schema, compaction, cleanup, snapshots, repair, or topology carry operational impacts and require proper change procedures.

## 12. Testing Alerts and Observability Readiness

Do not wait until the first production outage to discover your dashboards are missing data. Test at three levels:

### Level 1 — Telemetry Contract

Verify every application instance and Cassandra node emits required metrics:

- Application: heap/GC, request latency, errors/timeouts, traffic level.
- Database: heap/GC, compaction metrics, table stats, read/write latency.
- Infrastructure: available RAM, RSS, disk used/free, I/O latency.
- Labels: environment, cluster, node/instance, service; never create labels per partition key.

Check for scrape gaps, label changes across exporter versions, and dashboards that accidentally average p99 across all nodes into one chart hiding a failing node.

### Level 2 — Controlled Test Workloads

In a suitably resourced test environment, run controlled workloads:

1. **Multi-row reads** via repository/Template, observing app heap/allocation and page size effects.
2. **Write burst** on a test table, observing SSTable and pending compaction behavior over time.
3. **TTL/deletes** on a test dataset, inspecting space/tombstones/compaction; note a short test does not cover the full data lifecycle.
4. **Large partition vs. small partition queries**; observe read latency and tombstone warnings.
5. **Stepwise load ramp** with fixed concurrency per phase, recording p95/p99, errors, node CPU/I/O, and GC.

Never run tests that push production disks to dangerous levels. The goal is verifying dashboards and runbooks accurately reflect induced changes, not breaking the environment.

### Level 3 — Diagnostic Drills

Simulate an alert with test data or replayed metrics and ask on-call operators to:

- Pinpoint **which application, which node, and which timestamp** are affected.
- Use timelines to distinguish app GC, Cassandra GC, and compaction I/O.
- Supply evidence from dashboards plus read-only status commands.
- Propose reversible actions and verification criteria.
- Record any missing metrics to improve telemetry.

## 13. Hands-On Exercises

**Exercise 1 — Two JVMs, One Slow Request.** Build an API using `CassandraRepository` and measure p99 plus app heap/GC. Compare returning 20 entities versus 20,000 entities in a test environment. Explain why Cassandra servers can remain healthy while app GC spikes.

**Exercise 2 — Heap/GC Dashboard.** Create panels showing heap used/max, GC pause rate, and p99 per instance. Design logic distinguishing stable post-GC heap usage from a steadily climbing live set; write alerts tied to latency impact rather than arbitrary absolute thresholds.

**Exercise 3 — Compaction Backlog.** In a test cluster, load data in large batches into a table with an explicitly noted compaction strategy. Collect `nodetool compactionstats`, SSTable counts, disk I/O, and read p99 before and after the write burst. Describe when the backlog returns to baseline and what factors distort measurements.

**Exercise 4 — TTL and Disk.** Using test data and a clear snapshot policy, insert TTL records and measure disk and SSTable counts over time. Explain why TTL expiration does not immediately free filesystem space, and why SSTables must never be deleted manually.

**Exercise 5 — Finding Root Cause.** A system exhibits rising p99, climbing pending compactions, stable app heap, yet steadily shrinking free disk. Formulate hypotheses, list at least six metrics/commands to check, and describe how to gather evidence before taking operational action.

## 14. Operational Checklist

- [ ] Metrics clearly separate **application JVM** from **Cassandra JVM**.
- [ ] Heap used/max, GC pause/frequency, allocation or live set, RSS/off-heap, and OS memory are collected.
- [ ] Read/write latency, p95/p99, throughput, timeouts, and error rates are tracked on both client and server as appropriate.
- [ ] Pending compactions, active compactions, SSTable counts, and disk I/O are tracked per node/table.
- [ ] Disk free/used is checked accurately on the actual volumes holding data, commit logs, and snapshots when applicable.
- [ ] Partition keys, clustering keys, tombstones, TTLs, and paging behavior of investigated queries are understood.
- [ ] Dashboards include per-node views, deploy/schema change markers, and baseline/SLO-grounded alert thresholds.
- [ ] Operators know when `nodetool status`, `compactionstats`, and `tablestats` provide evidence without over-inferring beyond each command's scope.
- [ ] Major compaction, SSTable deletion, or GC/repair reconfiguration are never triggered from a single chart alone.
- [ ] Alerts and runbooks are tested prior to handling production incidents.

**Key takeaway:** Observing **heap, GC, compaction, and storage pressure** is a multi-layer problem. Spring Data Cassandra enables applications to access Cassandra via repositories, entity mapping, `CassandraTemplate`, and CQL, yet operational quality still depends on data partitioning, consistency levels, paging, and node processing capacity. By aligning application metrics, Cassandra JVM/GC, compaction, SSTables/tombstones, and disk space along a shared timeline, operations teams can separate symptoms from causes and pick fixes appropriate for a distributed system.
