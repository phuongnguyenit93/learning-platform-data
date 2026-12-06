# Estimating CPU, RAM, Capacity, and Storage Performance for Sonatype Nexus Repository

> **Chapter:** Installation  
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`  
> **Objective:** Plan infrastructure sizing for Nexus Repository serving Maven, npm, and Docker build/release pipelines; explain how to select CPU, RAM, database, blob store, and I/O budgets based on real traffic.  
> **Scope:** Self-hosted Nexus Repository 3, single-node or HA; figures reference official documentation as of 2026-11-30. Profile-based recommendations are only starting points; benchmark against your actual workload and deployed version.

## 1. Why Size Before Installing?

A single Nexus Repository can simultaneously act as a **hosted repository** storing artifacts published by CI/CD, a **proxy repository** caching dependencies from Maven Central/npm registry/Docker Hub, and a **group repository** exposing a unified URL for build agents. Disk usage grows as teams release new versions or proxy caches expand; latency rises when concurrent requests, metadata operations, or database I/O exceed service capacity.

Six questions to answer before provisioning machines:

1. What is the **average, peak-hour, and short-burst** request rate? What are the read/write ratio, cache hit/miss ratio, response sizes, and concurrency?
2. How many artifacts/assets must be retained across Maven, npm, and Docker? What are the retention policies, proxy cache expectations, rollback requirements, and backup rules?
3. Are you choosing Community, Pro, or another edition; which license and database are supported for the expected load?
4. Where do metadata/database live, and is the blob store on local disk, NFSv4, or object storage? What is the latency to PostgreSQL/blob store?
5. What service levels are acceptable during peak CI hours: p95/p99 latency, error rate, publish/pull duration, RTO, and RPO?
6. When will expansion be needed, and who owns monitoring capacity, IOPS, latency, and recovery?

**There is no single CPU/RAM/GB specification that fits every Nexus deployment.** Most latency depends on disk I/O, network, the database backend, and client repository usage patterns; CPU still matters for request processing, metadata, compression/decompression, TLS, and background tasks. Sonatype also emphasizes that I/O is a more common performance bottleneck than CPU in [System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html).

## 2. Understanding the Data Path to Provision the Right Resources

```mermaid
flowchart LR
  CI["CI agents / developers\nMaven · npm · Docker"] -->|HTTPS: GET, HEAD, PUT, POST| LB["Reverse proxy / LB"]
  LB --> NR["Nexus Repository\nCPU · JVM heap · direct memory"]
  NR -->|Metadata lookup| DB["Embedded H2 or\nexternal PostgreSQL"]
  NR -->|Read / write artifact files| BS["Blob store\nSSD · NFSv4 · object store"]
  NR -->|Proxy cache miss| UP["Upstream registries"]
  BS -.-> BK["Backup / DR"]
  DB -.-> BK
```

| Component | Role and Load Pattern | Bottleneck Indicators |
|---|---|---|
| Nexus node | Protocol handling, authentication, queries, background tasks | CPU saturation, GC pauses, heap/direct memory, queuing, HTTP latency |
| H2/PostgreSQL database | Configuration, component/asset metadata, indexes, and state | I/O latency, transaction duration, active/pending connections, locks, database size |
| Blob store | Stores binaries, manifests, metadata files, and checksums | Read/write MiB/s, IOPS, latency, object API timeouts, file/inode counts |
| Network | Traffic between clients ↔ Nexus ↔ DB/blob store/upstreams | Bandwidth, packet loss, RTT, connection count |
| Temp and log areas | Uploads, temporary downloads, JVM/request logs, and task files | Disk full, inode exhaustion, read-only filesystem |

In a single-node H2 setup, metadata and blob stores can both reside under the **data directory**. In production models using PostgreSQL, metadata lives in a separate database while binaries remain in the blob store. A **group repository** is an aggregated access path over member hosted/proxy repositories, not a full copy of every artifact; do not double storage estimates just because an artifact is accessed through a group URL.

## 3. Building a Measurable Workload Profile

To avoid guessing from developer headcount or repository count, collect data over at least one typical release cycle, including peak build days and cleanup/backup windows.

| Input | How to Collect | Why It Matters |
|---|---|---|
| Average requests/s, 1–5 minute p95/p99, burst peaks | Reverse proxy, access logs, metrics dashboards | Sizing CPU, connections, and throughput headroom |
| GET/HEAD vs. PUT/POST ratio, 2xx/4xx/5xx responses | Nexus/ingress logs | Reads, writes, and metadata calls impose different loads |
| Egress/ingress MiB/s, artifact size percentiles | Proxy/LB/network, repository metadata | Estimating bandwidth and blob store throughput |
| Concurrent requests and service time | APM, load tests, CI job durations | Reveals queuing and thread limits |
| Component, asset, and blob counts, actual bytes used | Nexus UI, blob store/metrics | Computing storage and tracking growth |
| Retained builds by format and retention policy | Release policy, deployment history | Identifies data that *must* be preserved |
| Cache miss rate and proxy refresh frequency | Proxy request logs and upstream logs | Estimating cache writes and external network reliance |
| Background task schedule (cleanup, compact, backup, index) | Nexus Tasks, scheduler | Budgeting I/O and maintenance windows |

**Distinguish four commonly confused quantities:**

- `rps` (*requests per second*) is a request rate, distinct from total requests/day.
- `concurrency` is the number of requests being processed simultaneously, not rps. You can approximate concurrent requests ≈ throughput × response time when units match and the system is steady.
- `component` is a package/version or manifest unit per format; `asset`/`blob` are the files and binary payloads. Do not multiply component count by an average single-file size when a component has multiple assets.
- Docker **logical image** size does not equal actual **unique bytes** written to the blob store because layers may be shared. Measure actual byte growth across cycles to calibrate your model.

## 4. Choosing Sonatype CPU and RAM Profiles

[System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html) publishes reference cloud-native architecture profiles. The values below are **recommendations per Nexus node**, excluding external PostgreSQL resources, load balancers, object storage, backups, monitoring, or OS memory for other services.

| Profile | Target Traffic (Sustained; Burst) | Min Nexus Nodes | vCPU per Node | RAM per Node |
|---|---|---:|---:|---:|
| XS | 100 rps; 150–200 rps | 1 | 4 | 16 GiB |
| S | 500 rps; 900–1,200 rps | 1 | 8 | 32 GiB |
| M | 4,000 rps; 6,000–8,000 rps | 3 | 8 | 32 GiB |
| L | 8,000 rps; 12,000–16,000 rps | 3 | 32 | 128 GiB |
| XL | 15,000 rps; up to 50,000 rps | 4 | 48 | 192 GiB |

This table reflects **reference architectures under Sonatype's workload assumptions**, not guaranteed performance for every file format or network link. With multi-GB Docker images, network and blob store bottlenecks may hit before CPU; with dense npm/Maven metadata, small I/Os and database latency may dominate.

### 4.1. Check edition and database limits before using the table

Two **separate** sets of limits must be evaluated simultaneously:

- **Community Edition:** Sonatype publishes usage thresholds of **40,000 components** and **100,000 HTTP requests/day**; exceeding these thresholds may block adding new components. This is an edition quota.
- **Embedded H2:** Sonatype only supports workloads up to **100,000 components** or **200,000 requests/day** on H2 and **does not support running Nexus with H2 in containers**. This is an architectural/database limit; it **does not expand CE quotas**.
- **External PostgreSQL:** Recommended by Sonatype for production deployments and **required** for HA. Place PostgreSQL close to Nexus in network latency, in the same region for cloud-managed DBs.
- Reaching 100,000 requests/day on CE averages only about **1.16 rps** spread across 24 hours. Therefore, the XS profile's **100 rps sustained** row cannot be used to assume CE or H2 is licensed/capable of handling 8.64 million requests per day. Check **quotas, database support, and profile** together.

Reference architecture docs sometimes show H2 in minimal XS examples even though the profile's baseline throughput exceeds H2's daily limit. In real designs, **never use baseline rps to ignore H2 limits**; migrate to PostgreSQL before operating beyond supported thresholds.

### 4.2. How much CPU do you need?

Start from the matching profile, then measure actual CPU **per node** under workloads including:

- Multiple Maven builds resolving dependencies concurrently and uploading SNAPSHOTs.
- `npm install` across hundreds of package metadata/tarball requests, generating many small HTTP calls.
- Docker pulls/pushes with large manifests and layers, especially when multiple runners pull simultaneously.
- Background tasks: cleanup, blob store compaction, backups, index rebuilds, export/import.

If CPU remains below limits while p95 latency climbs, investigate I/O, DB connection pools, network, and GC before adding vCPUs. In HA, total CPU equals **CPU per node × node count**, but you must size for **surviving the loss of a node**; never divide total CPU evenly and assume the service remains adequate when one node goes down.

## 5. Calculating JVM RAM Correctly

Nexus runs on a JVM with at least three memory consumers:

1. **Java heap** (configured via `-Xms` and `-Xmx`): Java objects and in-application metadata/caches.
2. **Direct/off-heap memory** (configured via `-XX:MaxDirectMemorySize`): NIO buffers and off-heap data exchange.
3. **Other RAM:** metaspace, thread stacks, JIT/native allocations, page cache, kernel, OS processes, monitoring agents.

Per [Nexus Repository Memory Overview](https://help.sonatype.com/en/nexus-repository-memory-overview.html):

- `-Xms` and `-Xmx` **must be equal**; the documented minimum heap floor is **2703M**.
- Budget RAM **for both heap and direct memory**; avoid assigning all RAM to `-Xmx`.
- Sonatype states a rule of thumb reserving **roughly one-third of physical RAM** for the OS and non-JVM activity. On a dedicated host, total heap + direct memory limits should stay within roughly **2/3 of host RAM**, leaving headroom for native overhead.
- Heap values larger than 8 GiB require reviewing garbage collection behavior, heap occupancy, pause times, and warmup; on Java 21 releases, verify the current runtime's garbage collector rather than copying Java 8-specific flags.
- Example configurations in Sonatype docs also include memory tables for PostgreSQL/H2 with fairly high heap and direct memory; **verify the combined total against host/container RAM limits**, especially in Kubernetes.

**Conservative starting budgets for benchmarking** (not mandatory Sonatype presets):

| RAM Dedicated to Nexus | Example Max Heap | Example Max Direct | Nominal Reserve |
|---|---:|---:|---:|
| 16 GiB | 6 GiB | 4 GiB | ≥6 GiB for OS/native/cache |
| 32 GiB | 12 GiB | 8 GiB | ≥12 GiB for OS/native/cache |

The gap between physical RAM and heap + direct **is not all free RAM**: the JVM also uses metaspace/native memory, thread stacks, and OS page cache. These figures are **conservative starting points for benchmarking**, not replacements for official profile sizing or observed measurements. For workloads needing larger heaps, increase host/container RAM accordingly rather than only raising `-Xmx`.

### 5.1. Configuration on archive-installed servers

On self-hosted archive/native installations, edit the corresponding lines in `$install-dir/bin/nexus.vmoptions`:

```properties
-Xms6g
-Xmx6g
-XX:MaxDirectMemorySize=4g
```

These are **three illustrative memory lines** for the 16 GiB host in the table above; do not delete other options in the config file. Ensure the file is owned by the Nexus service user, apply changes during a maintenance window, and **restart** for the JVM to pick up the settings. Since `nexus.vmoptions` resides in the installation directory, re-verify it after every version upgrade.

### 5.2. Containers and Kubernetes

For **Nexus Repository 3.78 and later**, Sonatype instructs configuring the Docker image JVM via the **`INSTALL4J_ADD_VM_PARAMS`** environment variable; editing `nexus.vmoptions` inside the image no longer takes effect as it did on archives.

```yaml
# Illustrative snippet for Docker/Kubernetes runtime environments.
env:
  - name: INSTALL4J_ADD_VM_PARAMS
    value: "-Xms6g -Xmx6g -XX:MaxDirectMemorySize=4g"
resources:
  requests:
    cpu: "4"
    memory: 16Gi
  limits:
    cpu: "4"
    memory: 16Gi
```

Use this snippet only as a reference concept. **Do not copy the YAML block verbatim** into `docker-compose.yml`: the `resources` key shown belongs to Kubernetes `containers[]`. For Docker Compose, use Compose's resource syntax. For Pro/HA deployments, consult Sonatype-supported Helm charts or operators.

Pod/container memory limits must cover heap, direct, native, and overhead combined. If `memory.limit` is too low, the container can be `OOMKilled` even before heap reaches `-Xmx`. If CPU limits are tight, measure CPU throttling before concluding you need a larger heap.

## 6. Calculating Storage Capacity from Artifact Lifecycle

Nexus maintains at least the following data categories; budget them separately so they can scale and be backed up cleanly:

| Category | Data Contained | How to Budget |
|---|---|---|
| Installation directory | Application binaries, previous versions kept for rollback | A few GB plus room for installers/updates; scale by retained versions |
| Data directory | Config, logs, temp, embedded data if H2, default blobs | Fast disk with room to write and grow; monitor filesystem separately |
| File/object blob store | Maven/npm/Docker assets, indexes, and blob metadata files | Size by actual written bytes, retention, cache, and growth |
| PostgreSQL | Metadata database and WAL/backups if external | Dedicated volume/managed DB, dedicated IOPS and free space |
| Backup, snapshot, DR | Database dumps, blobs, configs, and required keys | Budget outside production volumes; account for retained copies and restore space |

[System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html) requires **at least 4 GB of free disk space at all times**; below this threshold the database may switch to **read-only mode**. In practice, alert and expand capacity **well before** reaching 4 GB free—for example at 70%, 80%, or 90% utilization depending on risk and growth rate. These alert thresholds are **recommended internal rules**, not numbers enforced by Sonatype.

### 6.1. Blob store estimation formula

Base estimates on retained data in hosted repositories, expected proxy cache growth, and metadata overhead:

\[
S_{\text{blob}} \approx S_{\text{Maven}} + S_{\text{npm}} + S_{\text{Docker}} + S_{\text{proxy}} + S_{\text{overhead}}
\]

For each hosted tier with finite retention:

\[
S_{\text{format}} \approx
(\text{releases/day}) \times
(\text{actual new bytes written/release}) \times
(\text{retention days})
\]

Then choose provisioned capacity:

\[
S_{\text{provision}} \geq S_{\text{blob}} \times (1+h)
\]

where `h` is an operational headroom factor chosen by the team (e.g., **30%** above projected data). If your design goal is "never exceed 70% full," instead of adding 30%, compute `S_blob / 0.70`, which yields a larger reserve. Those two formulas represent **two different policies** and are not interchangeable.

In [Storage Planning](https://help.sonatype.com/en/storage-planning.html), Sonatype describes file-based blobs as `.bytes` binary files paired with small `.properties` files, plus filesystem metadata/block allocation. When measuring capacity, huge counts of small files consume significant inodes and blocks. Documentation estimates file blob store overhead at roughly **1.5 × blob count × block size**; calibrate with actual filesystem measurements and do not assume this covers logs, databases, or backups.

**Format-specific notes:**

- **Maven:** a single GAV version may include POM, JAR, sources, javadoc, checksums, and metadata; sum **total asset bytes** and pay attention to frequent SNAPSHOT builds.
- **npm:** count package tarballs and metadata, hosted retained versions, and proxy cache growth across dependencies.
- **Docker/OCI:** count **unique new layer/manifest bytes** rather than assuming every tag stores a full image; tags, manifests, and layers can share data. Calibrate from real measurements, especially with large images.
- **Hosted vs. proxy:** internal releases must be kept per retention policy; proxy caches fluctuate when pipelines change dependencies, so add headroom for cache misses/new pulls.
- **Group repository:** do not multiply a hosted repo's size just because it is exposed via a group.

### 6.2. Worked example with units

Assume hypothetical 1-month figures for three CI/CD teams, using **decimal GB** ($1\ \text{GB} = 10^9$ bytes):

| Source | Input Data | Projected Size |
|---|---|---:|
| Maven hosted | 30 builds/day × 150 MB new assets/build × 14-day retention | 63 GB |
| Docker hosted | 12 images/day × 650 MB actual new layers/image × 30-day retention | 234 GB |
| npm hosted | 20 versions/day × 15 MB/version × 30-day retention | 9 GB |
| Proxy caches | Currently measured 120 GB; assume 30% growth | 156 GB |
| File metadata and block overhead | Assumed and checked via test measurement | 6 GB |
| **Total projected blob** | | **468 GB** |

If the team chooses a **+30% headroom** policy:

\[
S_{\text{provision}} \geq 468 \times 1.30 = 608.4\ \text{GB}
\]

Provision an expandable blob volume—for instance **750 GB to 1 TB**—depending on disk procurement lead time, release demand, and growth risk; this **excludes** PostgreSQL, logs/tmp, migration staging space, snapshots, and separate backups. If policy caps utilization at 70%, you need at least `468 / 0.70 ≈ 669 GB` before separate allocations.

The figure **650 MB new layers/image** is an example assumption, **not** copied from `docker images` output or manifest display sizes. If teams share base images/layers, actual new bytes written can be much lower; if each image bundles independent payloads, it will be higher. Measure actual blob store growth between build cycles to replace assumptions.

### 6.3. Calculating growth and expansion windows

Given current usage `U`, capacity `C`, average net growth `g` GB/day, and an internal safety threshold `q` (e.g., `q = 0.8`), estimated days until reaching the threshold:

\[
T = \frac{qC-U}{g}, \qquad g>0
\]

Example: a 1,000 GB volume, currently using 650 GB, net growth 5 GB/day, alert threshold 80%:

\[
T = \frac{0.8 \times 1000 - 650}{5} = 30\ \text{days}
\]

Schedule expansion well before that date, accounting for approval lead time, maintenance windows, backup checks, and release peaks. If growth is uneven, use p95 or peak scenarios instead of a monthly average.

### 6.4. Logical deletion may not immediately reclaim physical space

Deleting components or running cleanup can **soft-delete** blobs; physical space is only reclaimed after running the appropriate compaction tasks. Therefore:

- Do not estimate free space solely from "how many components were deleted" without checking **actual bytes reclaimed**.
- Reserve temporary space for bulk migrations, imports, restores, and operations that create intermediate copies.
- Never edit or delete files directly inside the blob store via shell commands; doing so can desynchronize data from the database.
- Avoid running heavy compaction or repair tasks during peak release hours; verify I/O impact and version behavior first.

## 7. I/O Performance: Latency, IOPS, Throughput, and Network

Disk size only answers "how much can it hold." The system must also **read and write fast enough**.

| Metric | Meaning | Signs to Watch |
|---|---|---|
| **IOPS** | I/O operations per second | Many small files, metadata, PostgreSQL random I/O |
| **Throughput (MiB/s)** | Bytes read/written per second | Large Docker layers, Maven files, backup/restore |
| **Latency p95/p99 (ms)** | I/O or HTTP request latency | DB/blob latency climbing with concurrency |
| **Queue depth / await** | Storage device wait queue | Device hitting IOPS limits, write backlog |
| **Network bandwidth / RTT** | Data transfer across client–Nexus–DB–blob | Egress saturation, cross-region object store, timeouts |

Approximate binary payload bandwidth formula:

\[
B_{\text{read}}(\text{MiB/s}) \approx
R_{\text{read}}(\text{req/s})\times
\overline{s}(\text{MiB/request})
\]

If there are **40 GET/s** transferring files averaging **2 MiB**, you need about **80 MiB/s** of payload egress—roughly **~671 Mbit/s** before TLS, HTTP, retries, and overhead. A 1 Gbit/s link can saturate once spikes, uploads, and upstream fetches are added. This is an example **for commercial tiers/traffic testing**, not an assumption that CE or H2 supports 40 rps sustained all day. When most requests are `HEAD` or small metadata, use actual sizes instead of 2 MiB.

### 7.1. Choosing storage by latency sensitivity

**Metadata databases and embedded data need fast disks:** prefer SSD/NVMe with consistent IOPS and low latency; keep PostgreSQL close to Nexus on volumes tuned for random I/O and WAL. **Blob stores** need capacity and throughput; file-based SSDs are generally faster than object storage under synchronous I/O patterns.

Per [Storage Planning](https://help.sonatype.com/en/storage-planning.html):

- **Local filesystem/blob:** typically the lowest-latency option; size for both IOPS and throughput, not GB alone.
- **NFSv4-compatible** storage may be used if features, latency, and mount options are properly ensured; **NFSv3 is unsupported**, alongside other filesystems marked unsupported by Sonatype. Do not treat a slow NFS share as equivalent to SSD.
- **Cloud object store (S3, Azure, GCS depending on edition/version):** run Nexus in the **same cloud/region** as the object store. Sonatype notes object stores can be roughly three times slower than file blob stores under certain conditions; benchmark with real request patterns.
- **S3-compatible storage:** starting in Nexus 3.87.x, Sonatype moved the AWS SDK to the 2.x branch; verify compatibility of any S3-compatible backend before upgrading.
- **Group blob store:** configure this Pro feature when appropriate; avoid splitting blobs into too many small per-repo stores as it hurts management, search, cleanup, and performance.

The [AWS XS profile reference architecture](https://help.sonatype.com/en/nexus-repository-xs-aws-reference-architecture.html) uses local NVMe SSDs with **at least 200 GB for application/operational data**, **200 GB for blob storage**, and **at least 2,000 IOPS** in its reference design. This is a baseline for one **specific architecture**, not a rule that "every Nexus needs exactly 2,000 IOPS" or that large Docker datasets will fit in 200 GB.

### 7.2. Network and data synchronization

Account for each network path separately:

1. **CI/client ↔ Nexus:** artifact downloads, Docker pushes, metadata; use an HTTPS reverse proxy and sufficient link bandwidth.
2. **Nexus ↔ PostgreSQL:** latency-sensitive; co-locate in the same region, never across a WAN.
3. **Nexus ↔ blob store/cloud:** large-object throughput and round-trip counts can be substantial; measure retries/timeouts.
4. **Nexus ↔ upstream proxy:** on cache misses, response time depends on external CDNs/registries; concurrent client requests can amplify traffic.
5. **Nexus ↔ backup/DR:** syncs/snapshots consume I/O and bandwidth; schedule alongside restore objectives.

Do not try to "hit higher rps" by blindly raising Jetty thread counts when backend I/O is already saturated; that only increases queuing and pressure on the database/blob store.

## 8. Sizing PostgreSQL and HA

**PostgreSQL is not resource-free.** On a VM shared with Nexus, RAM/CPU for PostgreSQL must be subtracted from the host budget before sizing the JVM; in production, consider separating the database to prevent I/O contention. Sonatype recommends **external PostgreSQL** and requires low-latency connectivity. Current versions require an upstream-supported PostgreSQL release and the **`pg_trgm`** extension; the database user must be the owner per Sonatype guidelines.

Per the PostgreSQL table in [System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html), cloud-native reference profiles use:

| Profile | Reference PostgreSQL | vCPU | RAM |
|---|---|---:|---:|
| XS | H2 may be used in minimal layouts if all H2 limits are respected | — | — |
| S | `db.r8g.large` | 2 | 16 GiB |
| M | `db.r8g.2xlarge` (HA) | 8 | 64 GiB |
| L | `db.r8g.4xlarge` (HA) | 16 | 128 GiB |
| XL | `db.r8g.8xlarge` (HA) | 32 | 128 GiB |

Reference profile specs should be validated against the target engine/version/region and managed DB model. Active/active PostgreSQL with two writers is **not** supported by Nexus; design DB HA with one writer and vendor-supported standby/read replica/failover. Size database storage, WAL, connection limits, latency, and backups separately via load testing.

**Nexus HA** requires Nexus nodes, external PostgreSQL, shared/compatible storage backends, and load-balancer routing. You do not achieve HA by pointing two independent Nexus processes at the same data directory without a supported topology. Each node must meet CPU/RAM recommendations **individually**, plus headroom to survive node loss, rolling upgrades, or backend slowdowns.

## 9. Host Inspection on Linux and Inside Nexus

The following commands are **read-only** and apply where host access and tools are available. Run them on the actual node, mount, and representative load window. On large instances, scanning an entire blob store can be I/O-heavy: prefer dashboards/storage metrics or sampled measurements.

### 9.1. Linux host and filesystem

```bash
# CPU, RAM, swap, and load (Linux)
nproc
free -h
uptime
vmstat 1 5

# Filesystem capacity and inodes
df -h /opt/sonatype-work/nexus3
df -i /opt/sonatype-work/nexus3

# Per-device I/O; requires the sysstat package
iostat -xz 1 5
```

Paths are examples. If the blob store resides on another volume, run `df`/`iostat` on that exact volume. Never conclude an SSD is fast enough from `%util` alone; examine `await` latency, queue depth, and throughput during slowdowns and compare against vendor-published volume limits.

### 9.2. Observing containers/Kubernetes

```bash
# Docker: replace container name for your environment
docker stats nexus

# Kubernetes: requires metrics-server and appropriate permissions
kubectl top pods -n <namespace>
kubectl top nodes

# Check requests/limits, OOMKilled status, and restarts
kubectl describe pod <nexus-pod> -n <namespace>
```

Distinguish actual CPU usage, CPU throttling, and network I/O. If `OOMKilled` occurs, inspect the **container memory limit** alongside `-Xmx`, direct memory, native overhead, and sidecars rather than looking only at total VM RAM.

### 9.3. Status APIs and Prometheus

Nexus provides:

- `GET /service/rest/v1/status`: indicates whether the instance can serve **reads**.
- `GET /service/rest/v1/status/writable`: indicates whether it can serve **reads and writes**.
- From Nexus **3.81+**, Prometheus metrics are at `/service/rest/metrics/prometheus`; older versions use `/service/metrics/prometheus`. Accessing metrics requires the `nx-metrics-all` privilege.

Examples:

```bash
# NEXUS_URL is pre-set, e.g., https://nexus.example.internal
curl --fail --silent --show-error "$NEXUS_URL/service/rest/v1/status"
curl --fail --silent --show-error "$NEXUS_URL/service/rest/v1/status/writable"

# Query Prometheus endpoint with a granted read-only account/credential
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  "$NEXUS_URL/service/rest/metrics/prometheus"
```

Do not hardcode passwords in CI scripts or public config files; use a secret manager. The [Status API](https://help.sonatype.com/en/status-api.html) **does not replace disk, network, or external database health checks**, even when returning HTTP 200; monitor the OS, DB, and blob store independently.

### 9.4. Starter dashboard metrics and alerts

| Watch | Signal and Action |
|---|---|
| Requests/s, 5xx errors, HTTP p95/p99 by route/format | Analyze CI bursts, cache misses, overload, and background tasks |
| Heap used/committed, direct memory, GC pauses, OOM | Tune memory budget based on observed pressure |
| vCPU saturation, CPU throttling | Add compute only if CPU is genuinely the bottleneck |
| DB query latency, active/pending connections, WAL, disk queue | Check indexes, IOPS, network latency, DB instance sizing |
| Blob store used/available, growth GB/day, read/write latency | Expand volumes, tune retention, schedule compaction |
| Free disk bytes, inodes, filesystem latency | Alert early well before hitting the 4 GB threshold |
| Bandwidth/RTT across client, DB, blob, upstream | Check NIC/egress, routing, co-region placement, and timeouts |
| Backup duration, size, restore time | Ensure capacity and realistic RTO/RPO |

Specific thresholds like "alert at 80% disk" or "p95 under 500 ms" are **explicit internal targets**, not default Nexus SLAs. Where metrics are missing, establish a baseline before tuning parameters or buying hardware.

## 10. Benchmarking Along Real CI/CD Paths

Run load tests in a production-like environment with representative data. A practical test sequence:

1. **Baseline:** record Nexus version, edition, DB/blob backends, JVM options, CPU/RAM, volume IOPS/throughput, DB/object-store RTT, dataset size, and repo count.
2. **Maven:** run multiple concurrent `mvn dependency:go-offline` commands or real builds through a group repo; measure cold-cache, warm-cache, and `SNAPSHOT` uploads. Separate upstream 404s from load errors.
3. **npm:** run `npm ci` with a real lockfile through proxy/group; record total requests, metadata vs. tarball breakdown, cold/warm responses, and cached versions.
4. **Docker:** pull/push multi-layer images of varying sizes at realistic concurrency; measure bytes transferred and latency for manifests, layers, and registry authentication.
5. **Background tasks:** repeat tests while cleanup, compaction, backup, or reindex runs inside permitted windows; evaluate impact on publishing/downloads.
6. **Failures and recovery:** test reboot/rolling restart, DB/network/storage failover (where supported), backup restoration, and time to resume service.
7. **Conclusion:** evaluate against SLOs, inspect CPU/heap/direct/DB/IOPS/bandwidth usage, isolate the bottleneck, adjust **one group of variables per iteration**, and re-measure.

**Separate two test modes:** cold cache requires a clean prep in a test environment; warm cache tests repeated traffic. Never purge data or force proxy re-caching on production just to benchmark. Avoid load-testing beyond the edition and database quotas your environment is licensed/supported for.

```mermaid
flowchart TD
  A["Measure real traffic and storage"] --> B["Select edition + DB + profile"]
  B --> C["Calculate RAM, blob GB, IOPS, network"]
  C --> D["Run Maven/npm/Docker tests"]
  D --> E{"Meets SLO + sufficient headroom?"}
  E -->|Yes| F["Lock design and monitoring thresholds"]
  E -->|No| G["Identify bottleneck: CPU / JVM / DB / blob / network"]
  G --> H["Tune the right layer and re-test"]
  H --> D
```

## 11. Common Mistakes Causing Under-Provisioning

| Common Mistake | Consequence | Fix |
|---|---|---|
| Sizing RAM from `-Xmx` alone | `OOMKilled` before Java heap fills up | Include direct/native/cache memory and container limits |
| Multiplying Docker image GB by tag count | Usually wrong because manifests and layers are reused | Measure growth of **actual unique bytes written** |
| Using H2 at any scale for simplicity | Exceeds H2 support limits, unsuitable for HA | Size and deploy PostgreSQL according to profile |
| Assuming XS 100 rps means CE allows 100 rps 24/7 | Exceeds CE daily request quota | Verify edition quotas alongside throughput |
| Provisioning enough GB while ignoring IOPS/latency | Slow publishes/downloads under concurrency | Benchmark I/O and co-locate DB/blob near Nexus |
| Placing Nexus and object store in different regions | High round-trips, timeouts, and network egress costs | Deploy in the same region and measure latency |
| Deleting artifacts expecting instant space recovery | Soft-deletes keep occupying disk until compaction | Track physical bytes; run cleanup/compaction properly |
| Sharing one volume for data, WAL, and backups without budgets | Simultaneous disk full or I/O contention | Separate quotas/volumes and reserve recovery space |
| Treating HTTP 200 status as complete health | Misses slow filesystems or degraded databases | Combine status API with host/DB/blob telemetry |
| Creating separate blob stores for every repo | Higher admin, task, and indexing overhead | Organize by workload type and lifecycle; limit fragmentation |

## 12. Hands-On Exercise and Sizing Template

**Problem:** A group runs 20 Java services, 10 Node.js services, and 15 Docker images. Pipelines concentrate into a 2-hour post-work window; dependencies flow through Maven/npm/Docker proxies, and releases publish to hosted repos. Releases must be kept 60 days, preview builds 14 days, and backups must be restorable within 2 hours.

Complete the table with **measured data or cited assumptions**:

```text
Nexus version / edition: _________________________________________
H2 or PostgreSQL; if PostgreSQL, placement and profile: ___________
Deployment: VM / container / Kubernetes / HA: _____________________
24h requests and peak req/s (1-min, 5-min): _______________________
GET/HEAD/PUT/POST ratio; % cache miss: ____________________________
p50/p95/p99 response size (MiB), egress/ingress MiB/s: ____________
Client concurrency / burst concurrency: ___________________________
Hosted Maven/npm/Docker artifacts and retention: __________________
Current proxy cache size and GB/day growth: _______________________
New blob bytes/day by type (measured): ____________________________
Total projected blob files + metadata/block overhead: _____________
Headroom policy / newly provisioned capacity: _____________________
App node(s): node count, vCPU/node, RAM/node: _____________________
JVM heap/direct; remaining native + OS RAM: _______________________
DB IOPS, p95 latency, capacity + WAL: _____________________________
Blob store backend, IOPS, throughput, p95 latency: ________________
Bandwidth client-Nexus, Nexus-DB, Nexus-blob, Nexus-upstream: _____
Dedicated backup/snapshot space, retention, RPO, and RTO: _________
Alert thresholds & target expansion date: _________________________
Load test results & bottlenecks: __________________________________
Final decision and accountable owner: _____________________________
```

**Explanation requirements:** (a) select XS/S/M or larger based on rps and artifact mix; (b) justify blob capacity from retention and new bytes; (c) prove RAM covers heap/direct/native; (d) verify H2/CE eligibility vs. PostgreSQL/appropriate edition; (e) identify risks of losing a node or filling disk.

### Self-Check Questions

1. Why are 4 vCPU, 16 GiB RAM, and 200 GB blob from a reference architecture insufficient to prove a Docker registry system is properly sized?
2. A Pod is `OOMKilled` while metrics show heap usage at only 60%. Which other memory regions must be inspected?
3. H2 has a 200,000 requests/day support limit, and CE has a 100,000 requests/day quota. For CE on H2, which threshold governs protecting publishing pipelines?
4. Why does the database need low-latency storage even when the blob store has high throughput?
5. If cleanup deleted old versions but `df -h` has not dropped, what should you inspect?
6. When storing Docker images in an object store in a different region from Nexus, what factors can slow down requests?
7. If 40 GET/s transfer 2 MiB/request, does a 1 Gbit/s link leave enough headroom for all publish/pull and backup traffic?
8. To retain 14 days of test artifacts and 90 days of production releases, why can you not simply multiply daily average artifacts by 14?
9. Can you add the RAM of two HA nodes together and conclude one surviving node can carry the load if the other dies?
10. Before expanding a volume from 750 GB to 1 TB, which metrics should be checked besides `used bytes`?

## 13. Source Documentation for Cross-Checking

Recommendations and figures must be re-verified at deployment time because Sonatype updates database support, editions, reference architectures, and JVM options across releases.

1. [Sonatype Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html) — CPU/RAM by profile, databases, filesystems, minimum free space.
2. [Nexus Repository Memory Overview](https://help.sonatype.com/en/nexus-repository-memory-overview.html) — heap/direct/native memory and RAM reservation rules.
3. [Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html) — `nexus.vmoptions`, `INSTALL4J_ADD_VM_PARAMS`, data directory, and tmp.
4. [Storage Planning](https://help.sonatype.com/en/storage-planning.html) — estimating blob stores, I/O, and file/object storage layout.
5. [Storage Guide](https://help.sonatype.com/en/storage-guide.html) — binaries, metadata, soft delete/hard delete.
6. [Blob Stores](https://help.sonatype.com/en/blob-stores.html) — filesystem backends, NFSv4, and cloud stores.
7. [Nexus Repository AWS Size XS Reference Architecture](https://help.sonatype.com/en/nexus-repository-xs-aws-reference-architecture.html) — concrete SSD/IOPS baseline example.
8. [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html) — CE quotas and storage/HA feature entitlements.
9. [Prometheus](https://help.sonatype.com/en/prometheus.html) and [Status API](https://help.sonatype.com/en/status-api.html) — service health observability.
10. [Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html) — retention, blob stores, monitoring, and task scheduling.

> **Sizing completion criteria:** the estimation sheet uses **measured inputs**, every profile and backend is verified against **support limits**, reserve and restore space are accounted for, benchmarks meet SLOs during **peak CI hours**, and expansion alerts fire before hitting resource ceilings.
