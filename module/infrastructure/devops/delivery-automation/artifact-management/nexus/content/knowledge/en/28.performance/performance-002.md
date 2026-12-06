# Distinguishing CPU, Memory, Database, and Storage Bottlenecks

## 1. Objectives and Scope

When Nexus Repository is slow, immediately adding CPU or allocating more RAM often fails to fix the root cause. An artifact download request can be slowed down by CPU metadata processing, JVM garbage collection, PostgreSQL queries, disk/blob store I/O, object storage, or network links between components. With a wrong diagnosis, adding resources can increase costs without improving throughput.

This lesson belongs to the **Performance** chapter and focuses on **distinguishing CPU, memory, database, and storage bottlenecks**. It covers building a baseline, using Nexus and OS metrics, reading CPU/heap/GC/database/disk/network signals, correlating latency with workloads, tracing bottlenecks along each request path, and performing verified optimizations.

After this lesson, you will be able to:

1. Distinguish CPU saturation from I/O wait and request thread saturation.
2. Recognize heap pressure, GC pauses, native memory pressure, and host memory exhaustion.
3. Distinguish database latency/connection contention from Nexus application issues.
4. Identify blob store, disk IOPS/latency, object storage, and network bottlenecks.
5. Use the Nexus metrics endpoint, Usage Center, Status Checks, and infrastructure tools for their intended purposes.
6. Categorize slowdowns in uploads, downloads, search, browse, and background tasks.
7. Make small changes, measure before/after, and roll back when results degrade.
8. Determine when to scale hardware, split workloads, or upgrade deployment profiles.

> **Scope:** Guidance for self-hosted Nexus Repository 3 and observability principles applicable to deployments with PostgreSQL, filesystem, or cloud blob stores. Nexus Cloud has its own operational metrics and limits; self-hosted OS/JVM configurations do not apply directly.

## 2. Request Path Model

A repository request typically passes through a reverse proxy/network, web container, Nexus application, metadata database, and blob store. Not every request uses all components to the same degree.

~~~mermaid
flowchart LR
    C["Maven / npm / Docker / Browser"] --> P["Proxy / Load Balancer"]
    P --> J["Nexus HTTP / Jetty"]
    J --> A["Nexus application"]
    A --> D["PostgreSQL / H2"]
    A --> B["Blob store"]
    B --> S["Disk / NAS / Object storage"]
    A --> U["Remote upstream"]
    U --> N["Network / DNS / TLS"]
~~~

| Workload | Commonly Prominent Components |
|---|---|
| Cached artifact download | Network, blob store read, proxy, client bandwidth |
| First-time proxy fetch | DNS/TLS, outbound network, upstream, database metadata, blob write |
| Maven/npm search | Database/index, CPU, heap, and serialization |
| Large artifact upload | Client network, proxy buffering, blob write, database metadata |
| Multi-layer Docker pull | Network, blob store throughput, file/object concurrency |
| Cleanup/compact/index task | Database, blob store, disk I/O, CPU, and heap |

This path helps ask the right questions: at which hop does latency appear, and which resource rises concurrently with latency?

## 3. Measuring a Baseline Before Optimizing

Do not draw conclusions from a single check or a point-in-time CPU graph. Pick a normal window and a peak window with comparable workloads.

### 3.1. Defining the Workload

Record requests/second, concurrent client count, and peak hours; GET/HEAD ratio versus PUT/POST; average, p95, and max artifact sizes; Proxy repository cache hit/miss ratio; number of components, assets, repositories, and blob stores; Search/Browse/UI/API ratio versus download/upload; running background tasks; top repositories and top formats by requests/bytes.

Break down by format because Maven metadata/search, npm metadata, Docker manifests/layers, and raw files have different I/O profiles.

### 3.2. Minimum Metric Set

| Layer | Metrics | Question |
|---|---|---|
| Service | Request rate, p50/p95/p99 latency, 4xx/5xx statuses | Where are users experiencing slowdowns? |
| CPU | Process CPU, system CPU, run queue, CPU throttling | Is processing capacity exhausted? |
| Memory | JVM heap used/committed, GC pause, process RSS, swap | Is there heap or host memory pressure? |
| Database | Query latency, active/idle connections, locks, transaction retries | Is metadata responding in time? |
| Storage | Read/write latency, IOPS, throughput, queue depth, free space | Are blob/data directories waiting on I/O? |
| Network | RTT, retransmits, throughput, DNS/TLS/connect time | Is there slowness between nodes/hops? |
| Nexus tasks | Task duration, failures, overlap with peak | Are background jobs competing for resources? |

Measure using the same timestamps and timezone to correlate Nexus, reverse proxy, database, and OS metrics logs. Use p95/p99 and segment by repository/operation; averages can hide a slow subset of requests.

### 3.3. Baseline Worksheet

| Item | Normal Window | Peak Window | Internal Alert |
|---|---:|---:|---:|
| Requests/sec | Record | Record | Per workload |
| p95 download latency | Record | Record | Per SLA |
| p95 search latency | Record | Record | Per SLA |
| Process CPU | Record | Record | Do not look at average CPU alone |
| JVM heap after GC | Record | Record | Must not climb continuously |
| GC pause p95 | Record | Record | Per GC/SLO |
| DB query p95 | Record | Record | Per DB SLO |
| Disk read/write latency | Record | Record | Per storage SLA |
| Disk free space | Record | Record | Must not hit critical reserve |
| Blob throughput | Record | Record | Compared against capacity |

Fill in with real data from your deployment. There is no single CPU, heap, or disk latency threshold that fits every Nexus instance.

## 4. Distinguishing the Four Bottleneck Groups

### 4.1. Initial Decision Tree

~~~mermaid
flowchart TD
    A["p95/p99 latency rising"] --> B{"Is process CPU saturated?"}
    B -->|Yes| C["CPU hot path, GC, compression, indexing, thread contention"]
    B -->|No| D{"Are GC pauses / heap pressure rising?"}
    D -->|Yes| E["Heap, allocation, memory pressure"]
    D -->|No| F{"Is DB query / connection latency rising?"}
    F -->|Yes| G["PostgreSQL, locks, pool, DB network"]
    F -->|No| H{"Is disk/blob/network latency rising?"}
    H -->|Yes| I["Storage, object store, network, I/O queue"]
    H -->|No| J["Proxy, client, upstream, thread pool, DNS/TLS, task contention"]
~~~

This tree is only for scoping. A single workload can hit both database and storage bottlenecks simultaneously, or GC pauses can drive CPU up. Always cross-check multiple metrics and logs before changing configurations.

### 4.2. Quick Identification Table

| Symptom | CPU | Memory/JVM | Database | Storage/I/O |
|---|---|---|---|---|
| Process CPU | Sustained high | May spike during GC | May be low | May be low despite high latency |
| Post-GC heap | May be stable | Rising steadily or near max | May be stable | May be stable |
| GC pause | Normal or elevated due to CPU | Clearly rising, Full GC | Not a direct cause | May lengthen due to I/O |
| DB query latency | May rise due to host CPU | May rise during GC pauses | Clearly rising | Rises if DB data disk is congested |
| Disk await/queue | May be normal | Swap may increase I/O | DB storage may be high | Clearly rising |
| Network | Normal if purely CPU | Normal if purely memory | May rise toward DB | May show high retransmits/RTT |
| Request type | Search/index/serialization | Many large objects/metadata | Search/browse/metadata writes | Uploads/downloads/large blobs |

## 5. Diagnosing CPU Bottlenecks

### 5.1. Symptoms

- High Nexus process CPU while latency increases.
- Long run queue, low CPU idle, and no corresponding disk I/O wait.
- Higher concurrency does not increase throughput further.
- Search, metadata processing, checksums, compression, indexing, or specific tasks consume CPU.
- One or a few cores saturated while others sit idle may indicate a hot thread/lock contention.

High CPU alone does not prove Nexus needs more vCPUs. GC, lock contention, excessive thread counts, retry loops, or upstream response parsing can also generate CPU pressure.

### 5.2. Gathering Evidence

On Linux, reference commands:

~~~bash
top -H -p "$(pgrep -f org.sonatype.nexus.karaf.NexusMain | head -1)"
pidstat -u -r -d -p ALL 1
vmstat 1
mpstat -P ALL 1
~~~

Process match commands depend on how Nexus is started; determine the actual PID before running. Windows Server can use Performance Monitor/Process Explorer and corresponding counters.

Check user/system/steal/iowait CPU, run queue/context switches, CPU per thread/process, CPU throttling in containers/Kubernetes, and request types and tasks active when CPU spikes.

### 5.3. Remediation Approach

1. Identify the requests/tasks generating CPU instead of immediately adding vCPUs.
2. Reduce concurrency or schedule heavy tasks outside peak hours.
3. Check retry loops, broad searches, metadata-heavy workloads, and overly aggressive client polling.
4. Check JVM/GC logs if CPU spikes coincide with GC.
5. Check thread contention before modifying thread pools.
6. Scale CPU or node count per reference architecture when CPU is genuinely the bottleneck.

**Do not increase the Jetty thread pool as a default fix.** More threads can cause more requests to contend for the database, blob store, and heap, making overall load heavier. Sonatype advises caution because each concurrent request thread can increase internal workload inside Nexus Repository.

## 6. Diagnosing Memory Bottlenecks

### 6.1. Distinguishing Heap, Native Memory, and Host RAM

Nexus runs on the JVM, but heap is only part of the memory footprint:

- **JVM heap:** application objects, metadata/caches; managed by GC.
- **Metaspace/code cache:** class metadata and compiled code.
- **Direct/native buffers:** network, NIO, and native libraries.
- **Thread stacks:** each thread occupies its own stack region.
- **Process RSS:** total resident memory of the process.
- **OS cache/buffers:** filesystem cache that aids I/O.

Free heap does not mean the host has enough RAM. Conversely, heap near max can still be healthy if GC reclaims steadily and latency meets SLA.

### 6.2. Symptoms of Heap Pressure

- Heap used rises continuously and does not drop after GC.
- Old generation grows across cycles.
- Long GC pauses or repeated Full GCs.
- High allocation rate and dropping throughput.
- `OutOfMemoryError` or process terminated by the OOM killer.
- Search/index/cleanup or request bursts creating large objects.

### 6.3. Symptoms of Host Memory Pressure

- Process RSS and total RAM near limits.
- Swap-in/swap-out or major page faults increasing.
- Kernel/container OOM events.
- Direct buffer/native allocation failures even when heap is not full.
- Disk I/O rising due to swap; Nexus latency rises accordingly.

### 6.4. Observing the JVM and Configuring Heap

Collect GC logs using configurations/runtimes supported by Nexus; inspect heap used/committed/max, pause duration, allocation rate, Full GC count, and post-GC occupancy. `jcmd`/JFR can be used when supported and under proper security procedures.

Current Sonatype documentation recommends:

- `Xms` and `Xmx` should be set equal.
- Do not increase heap beyond deployment profile recommendations.
- If heap exceeds 8 GiB, ensure enough RAM for the remainder and G1GC must be enabled per guidance.
- Nexus needs RAM for native memory, thread stacks, OS, and filesystem cache outside the heap.
- At a high level, Sonatype recommends allocating at most roughly two-thirds of available RAM to Nexus and keeping roughly one-third for system processes/buffers.

This is sizing guidance, not a formula replacing profiles/architecture. Do not increase heap just to reduce GC frequency if host RAM is insufficient. An overly large heap can lengthen Full GCs and starve the page cache needed by blob storage.

Do not take heap dumps in production during low disk or high load without estimating size and impact; dumps can be very large.

## 7. Diagnosing Database Bottlenecks

Nexus stores metadata/component state in the database; requests can be slow even when Nexus CPU is low if queries are waiting on the database, locks, or connections. Database latency can also be affected by the database's own storage.

### 7.1. Symptoms

- p95/p99 increases for search, browse, component listing, or metadata uploads.
- Nexus request threads wait on the database while process CPU is not saturated.
- Connection count near limit or connection acquire time rising.
- Slow PostgreSQL queries, lock waits, or deadlocks.
- Increasing transaction retries/status check warnings.
- Nexus nodes and database located far apart with fluctuating RTT.

### 7.2. PostgreSQL Metrics

Monitor active/idle connections and pool saturation; query latency, slow queries, and query rate; lock waits, deadlocks, and long-running transactions; transaction commits/rollbacks/retries; buffer cache hit ratio, disk reads/writes, and WAL/checkpoint behavior; DB host CPU/RAM/storage latency; network RTT from Nexus to PostgreSQL.

When deep query inspection is needed, use `pg_stat_activity`, `pg_stat_database`, and `pg_stat_statements` if extensions are enabled and DBA permissions allow. Do not run heavy analytical queries against the production database during an incident without assessing impact.

### 7.3. H2 or PostgreSQL?

Sonatype currently recommends external PostgreSQL for production deployments requiring concurrency/scale. Embedded H2 has bounded use cases; current system requirements state H2 supports up to 200,000 requests/day or 100,000 components, and container deployments are not supported on H2. For HA, external PostgreSQL is required; do not use the embedded database.

If workloads exceed H2's scope, tuning heap or CPU will not fix the database architecture issue. Evaluate migrating to PostgreSQL following the migration guide and support matrix.

### 7.4. Database Network and Placement

Sonatype recommends a low-latency connection between Nexus and PostgreSQL; when using cloud databases, Nexus nodes should reside in the same region. High RTT increases the duration of metadata-dependent operations.

Check DNS, packet loss, TLS, connection setup, and firewalls. Do not rely solely on ping; measure actual connection/query times under workload.

### 7.5. Remediation Approach

1. Confirm database latency increases alongside request latency.
2. Identify slow queries, locks, or connection saturation.
3. Check database storage, CPU, and pool before increasing pool size.
4. Review broad searches/filters and scheduled tasks causing spikes.
5. Move the DB closer to Nexus if network latency is the cause.
6. Optimize the database per version guidelines and DBA review.
7. Choose PostgreSQL/external DB when scale or concurrency exceeds current deployment limits.

## 8. Diagnosing Storage and I/O Bottlenecks

### 8.1. Nexus's Two Storage Groups

Nexus needs to store application/database data and blob content. The blob store holds artifact files along with related metadata/hashes/indexes; Nexus renames/obfuscates blob contents. Do not manually move, rename, delete, or edit files inside a blob store using filesystem tools.

| Storage | Role | Performance Characteristics |
|---|---|---|
| Application/data + DB storage | Database, metadata, configuration, and runtime data | Requires low latency and consistent response |
| Blob store | JARs, layers, packages, raw assets | Requires high throughput and capacity |
| Object storage | S3 or S3-compatible backend | Depends on network, request latency, multipart/chunk behavior |

### 8.2. Signs of a Storage Bottleneck

- Nexus CPU is not high, yet download/upload requests are slow.
- Disk await/latency, queue depth, or I/O wait increases.
- Throughput hits the ceiling of the volume/NAS/object store.
- Low free storage space or I/O errors.
- Database query latency rises simultaneously when the data volume disk slows down.
- Large Docker pulls/downloads are slower than metadata/search.

### 8.3. Linux Storage Diagnostics

~~~bash
iostat -xz 1
pidstat -d -p ALL 1
df -h
df -i
lsblk
~~~

Read `await`/`r_await`/`w_await` as I/O completion time; `aqu-sz` as average queue depth; throughput and IOPS relative to provisioned capacity; filesystem free space and inodes. `%util` alone does not prove modern/RAID storage has reached its ceiling.

On Windows, use Performance Monitor counters such as Disk sec/Read, Disk sec/Write, Current Disk Queue Length, and throughput. On cloud platforms, check volume IOPS/throughput limits, burst balance, throttling, and storage service latency.

### 8.4. Blob Store and Object Storage

Sonatype recommends placing blob stores in a low-latency location. Storage Planning documentation notes that object storage can be up to roughly three times slower than filesystem blob stores in some workloads; cloud object storage should be in the same region as Nexus because network speed/latency strongly affects it.

This is a warning to benchmark on real workloads, not a guarantee that every object store is exactly three times slower. Measure GET/HEAD/PUT latency by blob size, request rate and concurrency, multipart/chunk behavior, network RTT/retransmits/throughput, and object-store throttling/429/5xx.

Blob store groups can span multiple storage locations; check slow/unreachable members and their impact on the group. Having many blob stores can add extra work to queries, cleanup, and indexing tasks; avoid creating large numbers without reason.

### 8.5. Low Capacity Is Also a Performance Incident

Sonatype system requirements mandate maintaining at least 4 GB of free disk space; below this level, the database may switch to read-only mode. Monitor free capacity separately for the data directory, DB volume, temp/work directory, and blob store.

Volume expansion or cleanup must follow retention/backup plans. Never delete blob files directly to free disk space.

## 9. Diagnosing Network and Upstream Bottlenecks

Many issues are mistaken for CPU or storage:

- Reverse proxy buffering or body-size limits affecting uploads.
- DNS lookup, TLS handshake, or certificate validation increasing connect time.
- Rising network RTT between Nexus and PostgreSQL/object store.
- Packet loss/retransmissions reducing download throughput.
- Proxy repositories waiting on upstream Maven/npm/container registries.
- Clients limiting concurrency or download speed.

Compare the same artifact over internal network vs public path; use proxy access logs to break down request duration if the log format includes upstream timing. Check connect time, time-to-first-byte, and total response time.

A proxy repository that is slow only on cache misses may point to upstream rather than the blob store. Slow hosted downloads during peak hours may point to the blob store/network egress.

## 10. Nexus Metrics and Limits of the Status API

### 10.1. Metrics Endpoint

Sonatype exposes telemetry/metrics via an endpoint requiring authentication and the `nexus:metrics:read` privilege:

~~~text
Nexus Repository 3.81.0 and later:
GET /service/rest/metrics/data

Before 3.81.0:
GET /service/metrics/data
~~~

Metrics may also be included in `metrics.json` inside a Support ZIP. Grant the metrics privilege only to a monitoring principal; protect the endpoint from public access and do not publish metrics/support dumps externally if they contain internal metadata.

### 10.2. Usage Center

Usage Center provides scale information such as component counts and request metrics, depending on edition. Most metrics update within one hour; monthly requests update daily. It is not a real-time latency dashboard.

Community Edition has hard limits per current documentation: 40,000 components or 100,000 requests/day; exceeding limits may block adding components until usage drops back below the limit. Pro has different usage display behavior. Always check your current edition/license.

### 10.3. Status API Is Not a Hardware Health Check

~~~text
GET /service/rest/v1/status
GET /service/rest/v1/status/writable
~~~

The `status` endpoint verifies the server responds to read requests; `writable` verifies read and write requests or that the instance is not in read-only mode.

These two endpoints only reflect Nexus internal status and do not validate hardware, external databases, or disk access. Dedicated monitoring must be used for PostgreSQL, filesystem, network, object store, CPU, RAM, and cloud volumes. An HTTP 200 on status does not prove the entire upload/download path is healthy.

## 11. Diagnosing by Request Type

| Symptom | Check First | Likely Bottleneck |
|---|---|---|
| Slow search, fast download | DB queries/locks, heap, indexing, filter breadth | Database/CPU/memory |
| Slow Hosted download | Blob read latency, network egress, proxy timing | Blob store/network |
| Proxy cache miss slow, hit fast | DNS/TLS/upstream RTT, remote registry latency | Upstream/network |
| Slow large upload | Request buffering, proxy timeout, blob write, DB metadata | Network/storage |
| Slow layer-by-layer Docker pull | Blob read, object store concurrency, network | Storage/network |
| UI slow but repo downloads fine | Browser path, UI APIs, DB search, CPU | Application/database |
| All requests slow in waves | GC pauses, DB, storage queue, scheduled tasks | Shared resource |
| Background cleanup drags on | Blob store count, DB, I/O, concurrent tasks | Storage/database |

Correlate the same request ID/timestamp across reverse proxy, Nexus, PostgreSQL, and host metrics. Do not look only at aggregate CPU or total RAM and blame the application.

## 12. Controlled Investigation Workflow

1. **Confirm symptoms:** record start time, user impact, endpoint/format/repository, p50/p95/p99, throughput, error codes, and node scope.
2. **Isolate the layer with latency:** separate DNS/connect/TLS, proxy upstream time, Nexus processing, DB queries, and blob reads/writes.
3. **Compare with resources:** in the same window, compare CPU/run queue, heap/GC/RSS/swap, DB queries/locks/connections, disk latency/queue, network RTT/retransmits, and task schedules.
4. **Form a hypothesis:** search p99 rising with DB lock waits leans toward DB; downloads slowing with blob disk await leans toward storage; all endpoints slowing with GC pauses leans toward memory; high CPU on a hot thread with healthy DB/storage leans toward application CPU.
5. **Change one variable:** pick a reversible change such as lowering task concurrency, shifting schedules, improving DB placement, or increasing storage IOPS per architecture.
6. **Re-measure and roll back:** compare p95/p99, throughput, errors, and CPU/heap/GC/DB/storage/network under the same workload; revert if latency does not improve or another layer degrades.

Do not change heap, thread pool, database pool, and storage at the same time.

## 13. Optimization by Bottleneck Group

| Bottleneck | Priority Action | Avoid |
|---|---|---|
| CPU | Find hot operations/threads, eliminate unnecessary work, scale per profile | Increasing thread pool without measurement |
| Memory | Compare heap and RSS, GC, allocations, host RAM; tune per profile | Assigning all RAM to `Xmx` |
| Database | Slow queries/locks/connections, low-latency placement, PostgreSQL sizing | Increasing pool when DB is overloaded |
| Storage | Separate DB/data and blob workloads per design, increase IOPS/throughput, low-latency storage | Editing/deleting blobs directly |
| Object storage | Same region, benchmark GET/PUT/HEAD, concurrency and throttling | Placing Nexus and bucket in distant regions |
| Network | Optimize routes/DNS/TLS/proxy and bandwidth | Blaming Nexus when upstream is slow |
| Task contention | Schedule cleanup/compact/index off-peak, avoid overlap | Running multiple maintenance tasks concurrently |

## 14. Changes Requiring Caution

### 14.1. Thread Pool

A larger thread pool does not create extra CPU, IOPS, or database capacity. If downstream is congested, increasing concurrent requests can deepen queues, increase heap usage, and pile up waiting connections. Only adjust the thread pool per Sonatype/support guidance after proving request threads are the limit and downstream has sufficient capacity.

### 14.2. JVM Heap

Heap is not a storage buffer. Increasing `Xmx` can shrink filesystem cache and native headroom. Review memory overview, profile sizing, and GC logs before changing. Keep `Xms`/`Xmx` equal per recommendations and do not exceed sizing profiles.

### 14.3. Database Connection Pool

Increasing the connection pool only helps when the database has spare CPU/IO capacity and workloads are constrained by a small pool. If queries are slow due to locks or DB storage, adding connections worsens contention.

### 14.4. Blob Store and Object Storage

Do not manually alter blob store paths, move files, or edit metadata outside Nexus. Use supported storage administration/task features and follow migration procedures. Benchmark with blob sizes and concurrency matching production workloads.

## 15. Capacity Planning and Scaling

Sonatype System Requirements uses workload-profile sizing rather than user-count-only rules:

| Profile | Sustained Requests/Second | Reference Spike |
|---|---:|---:|
| XS | 100 | 150–200 |
| S | 500 | 900–1,200 |
| M | 4,000 | 6,000–8,000 |
| L | 8,000 | 12,000–16,000 |
| XL | 15,000 | up to 50,000 |

Profiles have different node/vCPU/RAM requirements and assume specific reference architectures. Do not extrapolate these numbers into SLAs for custom instances; consult full profiles, HA requirements, database, and storage before sizing.

Scaling out only makes sense when the bottleneck is app compute/request processing and the topology supports it. If the bottleneck is the PostgreSQL writer, storage, or network to the object store, adding Nexus nodes can overload downstream further.

## 16. Hands-On Lab: Classifying Four Performance Incidents

**Context:** Self-hosted Nexus with Maven Hosted/Proxy, Docker Hosted, PostgreSQL, and an S3-compatible blob store. During peak hours, consumers report unstable search/download/upload performance.

### Scenario A — CPU

- Nexus process CPU: sustained 95%.
- Post-GC heap: stable.
- GC pauses: low.
- DB p95 and disk await: normal.
- Search p99 rising.

Task: find hot threads/requests, analyze search patterns/indexes/tasks, and prove CPU is the limit before scaling.

### Scenario B — Memory

- `Xmx` nearly full after every GC.
- Old-gen growing over time.
- Repeated Full GCs and request latency spikes coinciding with pauses.
- Host low on RAM, swap-in rising.

Task: separate heap pressure from host memory pressure; inspect allocation/GC logs, RSS, swap, and thread count; propose sizing within the profile.

### Scenario C — Database

- Nexus CPU 40%.
- Search p99 rising.
- PostgreSQL active connections near pool max, lock waits rising.
- High database disk latency.

Task: identify slow queries/locks/DB I/O, measure network RTT, and build a database optimization plan; do not immediately increase the pool.

### Scenario D — Storage

- DB query p95 normal.
- Docker layer download p99 rising.
- Blob object store GET latency and network RTT rising.
- Nexus CPU/heap normal.

Task: measure GET/HEAD throughput, object store latency/throttling, network placement, and test workloads with matching blob sizes.

### Deliverables

| Evidence | Requirement |
|---|---|
| Baseline | Normal/peak request profile and latency percentiles |
| Metrics | CPU, heap/GC/RSS, PostgreSQL, disk/blob, network |
| Diagnosis | One primary bottleneck and evidence ruling out other layers |
| Remediation | Priority change, risk, and rollback |
| Verification | Same workload before/after, latency and throughput |
| Runbook | Dashboards, alerts, and owner for similar incidents |

**Pass criteria:** correctly classify CPU, memory, database, or storage using time-aligned data; do not guess-tune threads/heap/pools; explain the bottleneck and prove improvement after the change.

## 17. Operations Checklist

- [ ] Normal/peak baseline exists for request rate and p95/p99.
- [ ] Latency classified by download/upload/search/proxy cache miss.
- [ ] Process CPU, run queue, throttling, and I/O wait are monitored.
- [ ] JVM heap, GC pauses, RSS, native memory, and swap are tracked separately.
- [ ] PostgreSQL queries, connections, locks, retries, and storage checked.
- [ ] DB resides in low-latency placement per architecture.
- [ ] Blob store GET/PUT latency, IOPS, throughput, and queues are monitored.
- [ ] Object storage is in the same region and benchmarked with real workloads.
- [ ] Filesystem free space is above reserve; data/DB/blob volumes measured separately.
- [ ] Status API distinguished from hardware/database/disk health checks.
- [ ] Metrics endpoint protected by metrics-read permission.
- [ ] Heavy tasks do not overlap peak hours if avoidable.
- [ ] Thread pool, heap, or DB pool not increased without evidence.
- [ ] Every change has a baseline, expected result, and rollback path.
- [ ] Scaled per profile with downstream bottlenecks identified before scaling out.

## 18. Official References

1. [Sonatype — System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): CPU/I/O characteristics, sizing profiles, H2/PostgreSQL, RAM, and disk reserve.
2. [Sonatype — Nexus Repository Memory Overview](https://help.sonatype.com/en/nexus-repository-memory-overview.html): JVM heap and memory types.
3. [Sonatype — Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html): runtime properties, Jetty threads, and storage-related tuning.
4. [Sonatype — Storage Guide](https://help.sonatype.com/en/storage-guide.html): blob store layout, repository association, and storage behavior.
5. [Sonatype — Storage Planning](https://help.sonatype.com/en/storage-planning.html): filesystem/object storage placement and latency.
6. [Sonatype — Metrics/Telemetry](https://help.sonatype.com/en/nexus-repository-telemetry.html): metrics endpoint, permissions, and `metrics.json` in Support ZIP.
7. [Sonatype — Status API](https://help.sonatype.com/en/status-api.html): read/writable status endpoints and hardware/DB check limitations.
8. [Sonatype — Status Checks](https://help.sonatype.com/en/status-checks.html): deadlock, scheduler, transaction retries, and system checks.
9. [Sonatype — Usage Metrics](https://help.sonatype.com/en/usage-metrics.html): component/request metrics and update cadence.
10. [Sonatype — Usage Center](https://help.sonatype.com/en/usage-center.html): usage limits and deployment scale signals.

**Key Takeaways:** High CPU, high heap, slow DB, and slow blob I/O produce distinct symptoms. Measure request latency alongside OS/JVM/database/storage/network in the same time window; separate Status API from hardware and external service health. Nexus is frequently I/O-bound, PostgreSQL needs low-latency connectivity, blob stores need appropriate storage, and heap is only one fraction of host RAM. Change only one variable after forming a hypothesis, re-measure with the same workload, and keep a rollback path ready.
