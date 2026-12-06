# Understanding the Impact of Storage Latency on Uploads and Downloads in Nexus Repository

## 1. Context: Why Can an Artifact Repository Be Slow Even on a Fast Network?

In the build and release pipeline, **Sonatype Nexus Repository** receives artifacts from CI/CD, saves them to a blob store, and serves massive waves of Maven, npm, or Docker downloads. When a pipeline deploying a JAR takes tens of seconds, an `npm install` drags unusually long, or `docker pull` stalls, many engineers only check network bandwidth. However, duration also depends heavily on **storage latency**: every time Nexus writes, reads, searches, or confirms data, the storage and metadata systems can add wait time.

A system achieving high sequential read throughput can still respond poorly when handling **huge numbers of small files**. Conversely, a large Docker image file may be bottlenecked primarily by bandwidth and streaming capacity even when the initial read latency from the blob store is very low.

This lesson belongs to the **Storage** chapter of the Nexus Repository operations module, focusing on **the impact of storage latency on uploads and downloads**. The goal is to help operators pinpoint the real bottleneck instead of blindly throwing CPU, memory, or network bandwidth at the problem without evidence.

After this lesson, learners will be able to:

1. Distinguish **latency**, **throughput**, **IOPS**, **queue depth**, and **tail latency** in the context of an artifact repository.
2. Describe the steps where uploads/downloads wait on the blob store, metadata/database, upstream, or reverse proxy.
3. Explain why Maven/npm with many small assets behave differently from large Docker layers and why cache hits differ from cache misses.
4. Design controlled measurements to determine whether slowness stems from the client, proxy, Nexus, metadata, blob store, or upstream.
5. Select appropriate optimizations and verify results via p95/p99, download times, and error rates.

> Example URLs, speeds, latencies, and figures in this lesson are **illustrative**. Behavior of Nexus, metadata stores, blob store filesystems, or object storage varies with version, configuration, and deployment environment. Measure on your real system before committing to upgrades or architectural changes.

## 2. Key Quantities

### 2.1. Latency vs. Throughput

| Quantity | Meaning | How to Interpret in Nexus |
| --- | --- | --- |
| **Latency** | Time an operation or request waits to complete, usually in ms | How long it takes to look up metadata, open a blob, or commit content |
| **Throughput** | Amount of data or operations processed per unit time | MiB/s downloading packages, requests/s, artifacts/s |
| **IOPS** | Number of I/O operations per second the storage handles | Critical under heavy small-request, metadata, or small-file workloads |
| **Queue depth** | Number of operations queued or actively serviced by storage | Deep queues drive latency up when the system is busy |
| **p50, p95, p99** | Response-time percentiles; p95 is the threshold 95% of samples stay under | Exposes the slowest tail requests hidden by averages |
| **TTFB** | Time To First Byte: from request start until the first response byte as measured by the client | Separates pre-stream wait time from streaming speed |
| **Durability** | Guarantee that data survives faults per backend commitments | Never trade away safe persistence for speed without evaluating risk |

**Low latency does not guarantee high throughput**, because throughput also depends on bandwidth, payload size, concurrency, and CPU limits. Conversely, ample network bandwidth cannot erase many sequential round-trip waits caused by metadata or small assets.

### 2.2. A Bounded Estimation Model

For a single simple request, picture:

~~~text
Client-perceived duration
  ≈ DNS + TCP/TLS + processing wait
    + time to first byte
    + transfer time for remaining body
~~~

Do not double-count TTFB if your measurement tool already includes DNS, TCP/TLS, and server processing inside TTFB. To approximate a request with **non-overlapping components**:

~~~text
T_total ≈ T_connect_and_TLS + T_wait_before_body + T_transfer
~~~

On the Nexus side, a request may wait across multiple stages:

~~~text
T_service ≈ T_auth + T_metadata + T_blob_IO
            + T_other_processing + T_queue
~~~

This is strictly a **mental model**. Stages can overlap in parallel, streaming overlaps I/O with network transfer, and caches may skip steps; therefore, never sum metrics with overlapping intervals and claim it as an exact measurement.

### 2.3. Example of Many Small Operations

Suppose one build requires **2,000 small assets**, each incurring an average **12 ms of storage wait on a serialized path**:

~~~text
2,000 × 12 ms = 24,000 ms = 24 seconds
~~~

This is **theoretical sequential wait**, excluding caching, parallel downloads, or batched operations. If Maven/npm downloads multiple assets in parallel, total duration drops; if concurrency limits or queue depth saturate, tail latency can surge instead.

A 500 MiB file over an effective 100 MiB/s path takes at least roughly:

~~~text
500 MiB / 100 MiB/s = 5 seconds of data transfer
~~~

Adding 20 ms to open the blob barely affects the total. Yet if blob store throughput drops to 20 MiB/s, reading alone takes around 25 seconds. What matters is **identifying which step dominates the total**.

## 3. Where Does Nexus Access Data?

Nexus manages repository/component/asset metadata and actual artifact contents. High-level path:

~~~mermaid
flowchart LR
  C["CI / Maven / npm / Docker"] -->|"HTTPS"| P["Reverse proxy / ingress"]
  P --> N["Nexus Repository"]
  N <-->|"Lookups, updates"| M["Metadata / database"]
  N <-->|"Read and write content"| B["Blob store"]
  N <-->|"Cache miss via proxy repo"| U["Upstream registry"]
  N -->|"Response"| P
~~~

Exact execution steps vary by format, repository type, cache policy, and Nexus version. Do not assume every request traverses all branches above, nor infer a universal metadata/blob write order across all cases.

### 3.1. Role of Metadata/Database

Metadata tells Nexus which repository holds a component, its version, where assets live, and applicable policies and references. Querying and updating metadata can generate many small I/O operations or database queries.

If the database suffers high latency, deep queues, or resource starvation, the classic symptom is **many requests stalling right at asset lookup/resolution**, even though isolated large-blob reads still benchmark fast.

Therefore, separate **metadata/database latency** from **blob store latency** during diagnosis. The two systems may run on the same or separate infrastructure and carry independent monitoring metrics.

### 3.2. Role of the Blob Store

The **blob store** is where Nexus manages file/package contents: Maven JARs/POMs, npm tarballs, or Docker image contents. Depending on deployment, it may use a file backend or supported object storage. Exact options and features must be checked in documentation for your running version.

Key storage characteristics include:

- **Per-operation read/write latency**, especially across many small objects.
- **Sequential throughput** for large artifacts or multiple parallel streams.
- **IOPS and concurrency** when many pipelines publish/resolve simultaneously.
- **Limits, throttling, or retries** on remote storage backends.
- **Durability** and backup/restore methods consistent with metadata.

Never treat the blob store as an arbitrary directory you can copy, rename, or clean manually. Blobs and metadata managed by Nexus must stay consistent.

### 3.3. Does Repository Type Change the I/O Path?

| Repository Type | Typical Read Path | Notable Latency Impact |
| --- | --- | --- |
| **Hosted** | Resolve asset then read internal blob | Blob store and metadata sit on the read path; without upstream caches, each fetch hits the backend |
| **Proxy: cache hit** | Serve cached content | Avoids full upstream fetch on this turn; still may check cache/metadata |
| **Proxy: cache miss** | Contact upstream, download content, update cache, then serve client | Adds upstream RTT and throughput, cache handling, and blob I/O |
| **Group** | Select appropriate member repository to fulfill request | Can incur lookup logic across members; actual content lives in hosted/proxy members |

Nexus does not automatically duplicate artifacts inside a group for every download. For a proxy, a package existing upstream does not prove it is cached locally. A slow first response followed by a faster repeat can come from **cold cache → warm cache**, or from OS page cache, DNS/TLS reuse, or shifting background load; verify further before concluding.

## 4. Upload Path: Where Does Storage Latency Occur?

Suppose a CI pipeline publishes `com.example.platform:billing-client:1.4.0` to Maven hosted `maven-releases`:

~~~mermaid
sequenceDiagram
  participant CI as CI/Maven
  participant RP as Reverse proxy
  participant NX as Nexus
  participant DB as Metadata
  participant BS as Blob store
  CI->>RP: HTTP upload request
  RP->>NX: Forward request and payload
  NX->>NX: Check auth, permissions, repository policy
  NX->>BS: Write asset content
  BS-->>NX: I/O result
  NX->>DB: Update related metadata
  DB-->>NX: Update result
  NX-->>RP: Upload response
  RP-->>CI: Publish result
~~~

This diagram is a **logical illustration for analysis**, not a guarantee of commit order, buffering, or transaction boundaries across every Nexus release. In practice, steps may overlap, repeat, or require extra operations.

### 4.1. Impact on Small Files vs. Large Files

**For Maven:** One version may include POMs, JARs, sources, Javadoc, metadata, and checksums. When publishing issues many requests, **fixed per-request latency** accumulates quickly. If every request waits on metadata and the blob store, high asset counts make deployment slow even for small payloads.

**For npm:** An npm package typically includes package metadata and a tarball. Publish time depends on package size, authentication, metadata, streaming, and backend health. Do not assume the operation count mirrors Maven.

**For Docker:** Pushing an image involves Registry V2 API interactions, manifests, and layers; existing layers may be skipped depending on client/registry behavior. Large layers stress throughput and long-running request handling; many small or parallel layers drive up IOPS, queuing, and concurrency.

### 4.2. Upload Observation Table

| Symptom | Possible Hypothesis | Evidence to Gather |
| --- | --- | --- |
| Every small Maven file uploads equally slowly | Fixed latency in metadata/blob or proxy/network RTT | Per-request timing, database/storage latency, RTT |
| Small uploads are fast, large Docker layers are very slow | Network/blob store throughput or proxy limits | MiB/s rate, CPU, disk/network throughput, timeouts |
| Fast when jobs are few, slow when CI runs in bursts | I/O queuing, concurrency/connection pool limits | p95/p99, queue depth, disk await, throttling |
| CI succeeds after a long pause at the end of the request | Waiting for backend write finalization/verification/metadata | Server-side timing, logs, blob/DB metrics |
| Uploads frequently fail with HTTP 413 or 504 | Request body/timeout limit or gateway cannot reach backend | Reverse proxy error logs and upload config |
| Returns 401/403 immediately | Credentials or privileges, not storage latency | Auth logs and publisher account permissions |

HTTP `400`, `405`, or `409` can also stem from repository type, deployment policy, or an existing version. Never bucket them under "slow disk" just because they appeared during an upload.

### 4.3. Slow to Commit vs. Slow to Transfer

Distinguish two scenarios:

1. **Transfer rate stays low throughout the upload:** inspect client–proxy–Nexus network, parallel backend writes, throughput caps, and backpressure.
2. **Payload finishes sending quickly, then the response hangs:** suspect server-side processing, metadata persistence, storage flush/commit, checksum verification, or server queuing.

You cannot reliably distinguish these from a CLI progress bar alone. Compare client and server timestamps, I/O latency, metadata queries, and reverse proxy logs to see when the request arrived, when bytes finished transferring, and when the response completed.

## 5. Download Path: Why Both TTFB and Transfer Rate Matter

A Maven consumer requests a JAR stored in hosted:

~~~mermaid
sequenceDiagram
  participant C as Consumer
  participant P as Reverse proxy
  participant N as Nexus
  participant M as Metadata
  participant B as Blob store
  C->>P: GET asset
  P->>N: GET asset
  N->>M: Resolve asset / permissions
  M-->>N: Asset details
  N->>B: Read blob
  B-->>N: Data
  N-->>P: Stream response
  P-->>C: Stream data
~~~

Here you can analyze:

- **High TTFB:** client waits long before the first byte, pointing to DNS/TLS, auth, metadata, blob open wait, queuing, or upstream.
- **Low TTFB followed by slow transfer:** sequential backend read speed, bandwidth, backpressure, CPU/TLS, or client limits are likely culprits.
- **Fast start then slowdown:** check warm/cold caching, contention, bandwidth caps, throttling, or load-dependent latency.
- **404 responses:** check coordinates/version, repository URL, group members, and proxy cache; do not blame slow I/O by default.

### 5.1. Proxy Downloads: Adding Upstream Dependencies

With a proxy repository such as `maven-central`, requests take one of two paths:

~~~text
Cache hit:
Client → Nexus group/proxy → metadata/cache/blob → Client

Cache miss:
Client → Nexus group/proxy → upstream registry
       → receive content → write/cache per Nexus mechanism → Client
~~~

A cache miss can incur upstream RTT, timeouts, or throughput caps, plus cache write work and Nexus resources. A cache hit can still be slow if local blob reads drag or metadata has contention.

**Do not** interpret "high cache hit ratio" as proof downloads are always fast. If blob store p99 latency spikes, even cache-hit requests can stall.

### 5.2. Maven/npm: Many Small Assets

A Maven build may fetch POMs, metadata, JARs, plugins, and deep transitive dependencies. npm may pull metadata/tarballs for many packages, especially with an empty client cache. Each request pays setup, lookup, and first-byte costs.

If storage or metadata adds a few milliseconds per request, total build time can explode when many requests sit **on a sequential dependency chain**. Whether the client fetches in parallel, uses keep-alive, pools connections, or caches locally determines real impact.

### 5.3. Docker: Large Layers and Parallelism

An image consists of manifests and layers. Layers already on the client or registry do not re-transfer. To analyze `docker pull`, determine:

- How many layers actually require downloading?
- Which layers are huge vs. tiny?
- How many concurrent streams are client and Nexus using?
- Does blob store read throughput degrade under parallel streams?
- Do reverse proxy/TLS and network speeds keep up with backend throughput?
- Are cache/upstream fetches involved in the pull path?

Looking only at **total image size** or total `docker pull` wall time is insufficient. A pull on a host already holding most layers cannot be compared directly with a pull on a fresh runner.

## 6. Storage Backends and Their Latency Impact

### 6.1. File Blob Stores on Disk

File-based backends are shaped by the filesystem, block storage layer, and OS. Depending on deployment, behavior differs across:

- Low-latency local SSD/NVMe;
- network-attached block storage or virtual disks with IOPS/throughput caps;
- shared storage contending with noisy-neighbor workloads;
- OS RAM/page cache layers.

Under heavy small-request workloads, **IOPS and tail latency** can matter far more than datasheet maximum sequential read figures.

When measuring, separate client-facing network links from internal storage paths while monitoring disk utilization, I/O await, and queue depth under real load. If disks continuously queue deeply, widening WAN bandwidth to clients will not help.

### 6.2. Object Storage or Remote Backends

When your Nexus version and architecture support an object storage blob store, operations traverse the network to a remote storage service. Each object operation incurs **network RTT**, potential retries, API limits, throttling, and distinct throughput traits. With thousands of small assets, per-operation latency dominates; with large blobs, streaming/transfer throughput dominates.

Avoid sweeping claims that object storage is always slower than local SSD or file backends are always faster than object storage. Actual performance depends on object size, concurrency, network distance, caching, cost, and the specific backend. Also avoid tuning thread counts or retry settings blindly without measuring p95/p99 and error rates.

### 6.3. Do Not Overlook Metadata

Sometimes the blob store reads 500 MiB smoothly while loading a tiny asset stalls unusually long. Look at metadata/database latency, connection pools, locks/contention, and Nexus CPU/GC.

Conversely, fast metadata lookups paired with slow byte transfers point toward blob throughput, reverse proxies, networking, and streaming bottlenecks. **Measuring layer by layer** prevents investing in the wrong component.

| Clue | Top Suspect | Supporting Measurement |
| --- | --- | --- |
| Many small GETs have high TTFB, disks mostly idle | Metadata, authentication, or CPU/GC | Server-side timing, DB latency, CPU/GC |
| Reasonable TTFB, slow large-file streaming | Blob throughput or network | Backend MiB/s, NIC, client transfer speed |
| Only cache misses are slow | Upstream or cache writes | Upstream timing, cache status, proxy logs |
| Slow only during peak hours | Queuing/concurrency/throttling | Time-series p95/p99, active requests, queue depth |
| Every endpoint including the UI is slow | Overall Nexus/proxy/database/host saturation | CPU, memory/GC, connection pools, proxy timing |

## 7. Analyzing Latency with Formulas and Examples

### 7.1. Quantifying Per-Asset Overhead

Suppose a build performs **800 effective asset reads**, each waiting **8 ms** sequentially on a non-overlapped I/O step:

~~~text
Sequential wait cost:
800 × 8 ms = 6.4 seconds
~~~

If latency rises to **30 ms**:

~~~text
800 × 30 ms = 24 seconds

Added time in the sequential scenario:
24 - 6.4 = 17.6 seconds
~~~

This illustrative estimate shows how **small latency increases × high request counts** noticeably slow builds. Never apply this simple multiplication directly to workloads with parallel downloads, caching, or overlapped I/O; measure real wall time and concurrency.

### 7.2. Quantifying Large-File Streaming

Suppose CI downloads a **1 GiB** (1,024 MiB) artifact. Theoretical minimum transfer time by effective throughput:

| Effective Throughput | Theoretical Transfer Time |
| --- | --- |
| 200 MiB/s | ~5.1 seconds |
| 100 MiB/s | ~10.2 seconds |
| 40 MiB/s | ~25.6 seconds |
| 20 MiB/s | ~51.2 seconds |

These numbers ignore handshakes, validation, metadata work, congestion, retries, and scheduling. When a client measures only 20 MiB/s, compare real throughput across Nexus→blob store and Nexus→client legs before blaming storage.

### 7.3. How Much Does Parallelism Help?

If a single request waits 20 ms on I/O, running 100 requests serially spends at least ~2 seconds waiting. Moderate concurrency overlaps operations and cuts total time. Yet if the backend has limited IOPS or tight connection pools, excessive concurrency lengthens queues and worsens p99.

Rule of thumb:

~~~text
Low concurrency       → May underutilize backend capacity
Moderate concurrency  → Often improves aggregate throughput
Excessive concurrency → Queuing, timeouts, throttling, tail latency spike
~~~

This is not a rule for any single magic thread count. Measure throughput and latency across load steps to find the stable operating point rather than cranking every limit to maximum.

## 8. Designing Reliable Measurements

Merely timing "how many minutes `mvn deploy` took" cannot isolate storage latency. Measure **client-side, Nexus-side, and backend-side** within the same time window.

### 8.1. Define the Question and Path

Before measuring, record:

- **Repository:** hosted, proxy, or group; Maven/npm/Docker format.
- **Action:** upload, download, cache hit, or cache miss.
- **Artifact:** coordinates, version, size, asset count, or layer count.
- **Client:** which network zone the CI runner sits in, and whether local caching is active.
- **Current load:** build job count, concurrent connections, peak vs. off-peak hours.
- **Recent changes:** storage tier, backup jobs, cleanup, reverse proxy, DB, or Nexus config.

Pick one **small asset** benchmark and one **large artifact** benchmark for comparison. Use artifacts that truly exist; never hit a root directory and treat HTTP 404 as a blob read benchmark.

### 8.2. Measuring Downloads with curl

Example using an existing Maven POM in a group, with an illustrative URL:

~~~bash
curl --fail --location --silent --show-error \
  --output /dev/null \
  --write-out 'dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s size=%{size_download}B speed=%{speed_download}Bps\n' \
  'https://nexus.example.internal/repository/maven-public/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom'
~~~

**Reading curl fields accurately:** `time_namelookup`, `time_connect`, `time_appconnect`, and `time_starttransfer` are cumulative timestamps from request start, not independent segments to sum. Approximate server/network wait from TLS completion to first byte can be estimated as the difference between those two milestones when a fresh TLS handshake occurs. `time_total - time_starttransfer` approximates remaining body transfer time, though buffering and client behavior also play a role.

Example without redirects:

~~~text
dns=0.002s connect=0.006s tls=0.018s
ttfb=0.120s total=0.155s size=... speed=...
~~~

Do not assume all 120 ms is storage latency. TTFB includes connection establishment and every intervening layer before the client sees the first byte; inspect Nexus logs/metrics to decompose further.

For authenticated repositories, use your environment's secure credential mechanism (such as a restricted config file) rather than leaking tokens into shell history or logs. On Windows PowerShell, invoke `curl.exe` to avoid shell alias differences, and replace `/dev/null` with `NUL` or an equivalent sink.

### 8.3. Measuring Uploads in a Test Environment

To measure uploads accurately, use the **native client for that format** against a permitted test hosted repository:

| Format | Measurement Scenario | What to Observe |
| --- | --- | --- |
| Maven | `mvn deploy` of a sample library with a fresh test version | Total time, asset count, HTTP/CI logs, release/snapshot policy |
| npm | `npm publish` of a sample package to test npm-hosted | Tarball size, response time, auth or policy errors |
| Docker | `docker push` of a test image to Docker hosted | Which new layers actually upload, per-layer time, speed, retries |

Use a **new version/tag** on each test run matching repository policy; never attempt to overwrite immutable releases just to "repeat a measurement." Avoid pushing test artifacts into production repositories without an approved process. Afterward, clean up test artifacts via authorized retention/owners rather than manually deleting from the blob store.

Repeat runs under identical conditions and record **median/p95** plus variance; never report a single sample as an SLO.

### 8.4. Comparing Warm Cache vs. Cold Cache

Useful comparison steps:

1. Download **content already in the Nexus proxy cache**.
2. Download **content not yet in the proxy cache** via upstream, in an appropriate test setup.
3. Compare runs where the **client already holds a local cache** vs. clean client fetches.

To test a cache miss, pick a controlled uncached package/version. **Never purge the entire production proxy cache** just to manufacture a cold cache. When comparing, record DNS/TLS reuse, OS page cache state, and load levels so you don't misattribute every difference to the blob store.

### 8.5. Minimum Measurement Matrix

| Scenario | Size | Source | Purpose |
| --- | --- | --- | --- |
| Small Maven POM/JAR | KiB to a few MiB | Hosted or group | Fixed latency, metadata, high request counts |
| Large Maven JAR | Tens/hundreds of MiB | Hosted | Blob read/write throughput |
| npm package | Metadata + tarball | Group and hosted | Difference between resolve and publish |
| Docker image | Multiple layers, including large ones | Hosted/group | Streaming and concurrency |
| Proxy warm | Cached package | Proxy/group | Serving performance from Nexus |
| Proxy cold | Uncached package | Proxy/group | Upstream cost + cache write |
| Concurrent runners | Identical workload | Same Nexus | Queue depth, p95/p99, and load limits |

Measure during at least one low-load window and one representative peak window. Never run extreme load tests on production without approved load limits and an operational window.

## 9. Layer-by-Layer Observability: Which Metrics to Collect?

### 9.1. Client and Reverse Proxy Side

Log timestamped details per request or pipeline step: URL/repository, method, status, response time, and bytes transferred. Pair with:

- Client DNS/connect/TLS/TTFB/total timings.
- MiB/s transfer rate and request/layer count.
- Proxy request timing, upstream response time, and 413/502/504 statuses.
- Retries, timeouts, connection resets, and active concurrent connections.

If the proxy waits long on the backend while client connect/TLS are fast, inspect Nexus and storage next. If the backend responds rapidly yet clients receive data slowly, inspect the client-side network, bandwidth caps, or proxy buffering.

### 9.2. Nexus Side

Depending on version and monitoring stack, gather:

| Group | What to Observe |
| --- | --- |
| Request | Rate, p50/p95/p99 latency, HTTP 4xx/5xx, busiest endpoints/repositories |
| Runtime | CPU, memory, GC pauses, thread pools, connection pools, queues |
| Metadata/database | Query latency, connections, disk I/O, locks/contention if exposed |
| Blob store | Read/write latency, request counts, throughput, I/O errors/retries/throttling |
| Proxy repository | Upstream latency/errors, cache hit/miss where observable |
| Scheduled tasks | Cleanup, compaction, backup, integrity checks, or related background jobs |

Some metrics are not exposed natively in every Nexus build; where absent, rely on logs, appropriate exporters, or infrastructure telemetry. Never assume a specific metric name exists without verifying configuration.

### 9.3. OS and Storage Side

On Linux hosts with standard utilities, read-only observation examples:

~~~bash
# Inspect device utilization, await times, and queue depth periodically.
iostat -xz 1 10

# Check filesystem space; not a latency measurement.
df -h
~~~

`iostat` availability and columns depend on packages and storage drivers; metrics like `await`, `aqu-sz`, and `%util` must be interpreted according to device type, storage architecture, and workload. With object storage, Nexus host disk metrics **do not directly reflect** remote object service latency; inspect backend API latency, throughput, throttling, and network telemetry.

Monitor I/O on the database as well, not just the blob store partition. If storage or metadata runs on an external managed service, pull telemetry from that service.

### 9.4. Correlating Data Across the Same Time Window

Example during a spike where p95 download latency jumped from 150 ms to 1.8 seconds:

~~~text
09:00 - 09:05  Client p95 GET asset: spiked sharply
09:00 - 09:05  Reverse proxy upstream time: rose proportionally
09:00 - 09:05  Nexus CPU: normal
09:00 - 09:05  Blob read latency p95: spiked sharply
09:00 - 09:05  Storage queue depth: high
~~~

When metrics move in lockstep, the blob store contention hypothesis gains strong backing. Still, **correlation alone does not prove causation**: find the competing workload, test one controlled change, and re-measure.

## 10. Common Diagnostic Scenarios

### Scenario A — Maven Slow on Thousands of Small Assets

**Symptom:** A clean runner spends several minutes resolving dependencies despite modest total download bytes. TTFB rises uniformly across many assets during peak hours.

**Hypotheses:** Per-request metadata/blob overhead, low parallelism, missing local cache, storage queuing, or slow upstream.

**Test:** Compare cached vs. uncached assets; compare p95 TTFB from the same client; inspect DB and blob read latency alongside request counts. If blob latency spikes alongside queue depth, check IOPS and competing workloads. If only cache misses are slow, analyze upstream before swapping disks.

**Conditional takeaway:** Match storage/metadata tier to heavy small-I/O demand, cut redundant fetches, leverage proxies/caches properly, and pin dependency versions where reproducible builds apply.

### Scenario B — Large Docker Layer Push Is Slow, Maven POMs Are Normal

**Symptom:** Small Maven POMs/JARs upload briskly, whereas multi-hundred-MiB Docker layers crawl without notably high TTFB.

**Hypotheses:** Low network or blob write throughput, proxy buffering, body-size limits, backend throttling, or concurrent upload contention.

**Test:** Measure MiB/s across runner, reverse proxy, and backend; check timeouts/413/504 and blob write logs. Test moderate concurrency in a lab and compare read vs. write speeds. Do not blame metadata if nearly all time is spent streaming layers.

### Scenario C — Proxy Cache Miss Is Slow, Subsequent Downloads Fast

**Symptom:** First `npm install` of an uncached package drags; repeat runs finish much faster.

**Hypotheses:** Upstream fetch plus cache population time, or local npm/OS caching on the client.

**Test:** Control local client cache, verify via supported means whether the package was in Nexus cache, and compare upstream latency and request counts. Never wipe production caches to stage this test.

### Scenario D — After Moving Blob Store to Remote Backend, p99 Spikes

**Symptom:** p50 resembles the old baseline, yet p99 across many small-asset downloads climbs while large-file throughput remains strong.

**Hypotheses:** Object-operation tail latency, network RTT/retries, throttling, or suboptimal concurrency.

**Test:** Measure latency by object size and percentile alongside API errors, retries, and network health. If backend tail latency is confirmed, evaluate storage architecture, network locality, caching, limits, and scaling. Never rush into migrating data or cranking concurrency without testing recoverability and consistency.

### Scenario E — Both Browse/Search and Downloads Are Slow

**Symptom:** Opening the UI component browser and metadata APIs stalls too, while sequential storage tests remain healthy.

**Hypotheses:** Metadata/database, CPU/GC, or the Nexus application overall is overloaded rather than blob throughput.

**Test:** Measure query latency, connection pools, CPU/GC, request queues, and API latency vs. blob read p95. If the DB is bottlenecked, fix DB contention before spending money on faster blob storage.

## 11. Decision-Driven Isolation Workflow

~~~mermaid
flowchart TD
  A["Slow upload/download"] --> B{"Clear HTTP error?"}
  B -->|"401/403/404/409"| C["Check permissions, endpoint, version, and policy"]
  B -->|"413/502/504"| D["Check proxy, timeouts, size limits, and backend"]
  B -->|"No"| E{"High TTFB?"}
  E -->|"Yes"| F{"Only proxy cache misses slow?"}
  F -->|"Yes"| G["Upstream / DNS / proxy cache"]
  F -->|"No"| H["Metadata, auth, CPU/GC, blob-open latency"]
  E -->|"No"| I{"Low data throughput?"}
  I -->|"Yes"| J["Network, blob throughput, throttling, backpressure"]
  I -->|"No"| K["Check request count, concurrency, retries, and total time"]
  H --> L["Correlate metrics in the same time window"]
  J --> L
  G --> L
  K --> L
  L --> M["Change one variable in lab and re-measure"]
~~~

Note: HTTP 404 can reflect a missing package or a proxy error; backend timeouts can occasionally surface under other status codes. This chart is an **investigation sequence**, not rigid root-cause classification from a single HTTP status.

Every investigation write-up should cover five elements:

1. **Symptom:** job, command, artifact, version, and timestamp.
2. **Scope:** upload vs. download, which hosted/proxy/group, which format, single vs. many runners.
3. **Evidence:** latency percentiles, throughput, HTTP statuses, backend metrics.
4. **Hypotheses and tests:** falsifiable, changing few variables with controlled baselines.
5. **Outcome:** measured improvement, remaining risks, and owner.

## 12. Verifiably Reducing Latency Impact

### 12.1. Optimize at the Proven Bottleneck

| Measurement Finding | Appropriate Remediation | How to Prove It Worked |
| --- | --- | --- |
| High small-I/O latency on block storage | Move to storage tier with suitable IOPS/latency; cut contention | Small-asset p95, queue depth, requests/s |
| Slowness concentrated in metadata/database | Tune DB resources/connections/storage per version guidance | DB query latency and TTFB |
| Slow proxy cache misses | Check upstream, network routes, cache policy, reachability | Cold/warm comparison, upstream timing |
| Slow large-blob streaming | Inspect bandwidth, backend caps, proxy/ingress, contention | Client and storage MiB/s |
| Too many simultaneous uploads | Tune concurrency, stagger CI schedules, scale backend | Higher aggregate throughput with stable p95/p99 and errors |
| Clients re-fetching unchanged dependencies | Use valid client/CI caches and pinned lockfiles/versions | Network request counts, clean vs. repeat build duration |
| Heavy proxy/TLS overhead | Check keep-alive, routing, timeouts, supported tuning | Per-hop timings, not just total time |

Not every optimization is a checkbox in the Nexus UI. Many live in storage, database, CI, networking, and reverse proxies.

### 12.2. Trade-Offs Between Latency, Cost, and Safety

Certain optimizations carry risks if applied recklessly:

- **Increasing cache/retention times** lowers upstream reliance but increases storage footprint and cost.
- **Raising concurrency** improves throughput up to a point, then degrades tail latency and timeouts.
- **Choosing faster storage** costs more, yet beats adding CPU if evidence shows I/O is the bottleneck.
- **Shortening commit/flush durability paths** can jeopardize data safety if underlying persistence mechanisms change; adhere strictly to Nexus- and backend-supported settings.
- **Over-aggressive cleanup** can delete releases needed for rollback and trigger cache-miss storms afterward.
- **Changing storage backends** requires a migration plan, backup/restore, and metadata–blob consistency testing.

Never optimize by editing files inside the blob store or deleting metadata manually. Such actions can break Nexus's asset mappings.

### 12.3. Defining Operational Targets

Example internal target for a well-defined workload:

~~~text
Workload: GET 10 MiB Maven JAR, hosted, empty client cache
Client: CI runner in same network zone
Concurrency: 10 requests
Illustrative SLO: p95 total download < 2 s
Conditions: HTTP 200, valid checksum, zero retries
~~~

`2 s` is an **illustrative target**, not a universal recommendation or Nexus guarantee. Measure a baseline first, choose targets fitting build/release needs, and alert on meaningful drift.

Other targets may cover p95 Maven release upload, large Docker layer throughput, clean-runner `npm install` time, 5xx error rates, and blob store growth. Always specify **format, size, cache state, concurrency, and client locality** so measurements stay comparable.

## 13. Connecting Storage Latency to Retention, Backups, and CI/CD

Storage latency is never purely a hardware topic:

**CI/CD:** Simultaneous publish/pull waves at shift start or release cutovers create I/O spikes. Staggering CI schedules and understanding load profiles avoids long queues without sacrificing test quality.

**Cleanup and retention:** SNAPSHOTs, test npm packages, and stale Docker images bloat blob stores over time. Cleanup policies must respect active artifacts and rollback needs. Compaction/cleanup and maintenance tasks consume I/O too, so log their run windows when comparing p95/p99.

**Backups:** Backing up large datasets can contend with upload/download I/O on shared infrastructure. Proper backups preserve consistency between the blob store and metadata/database per deployment docs; never skip backups for temporary speed gains.

**Disaster recovery:** After restoring, verify metadata and blob store match, repositories behave properly, and Maven/npm/Docker clients download artifacts with valid checksums/digests. A restored environment on a different storage tier, network zone, or cache state may exhibit different latency from production; validate representative performance post-restore.

**Access control:** 401/403 responses usually trace to auth/privileges, not I/O tuning. Use least-privilege CI accounts and a secret manager. When benchmarking private endpoints, verify valid credentials so auth failures are not misrecorded as storage latency.

## 14. Practical Exercise: Diagnosing Slow Nexus Downloads

### 14.1. Scenario

A company operates Nexus with:

- Maven hosted `maven-releases`, Maven group `maven-public`.
- npm group `npm-public` combining hosted and proxy.
- Docker hosted `docker-hosted` for CI image publishing.
- Nexus behind an HTTPS reverse proxy, with its blob store on service-allocated storage.

The Java team reports resolving 600 assets takes far too long; the Docker team reports pushing an 800 MiB layer is also slow. You are asked to determine whether both issues share a root cause.

### 14.2. Simulated Dataset

| Metric | Off-Peak | Peak Hours |
| --- | ---: | ---: |
| Maven asset GET p95 TTFB | 90 ms | 780 ms |
| Maven total download p95, small asset | 120 ms | 850 ms |
| Effective Docker push throughput | 80 MiB/s | 25 MiB/s |
| Blob storage read p95 | 18 ms | 260 ms |
| Blob storage write p95 | 25 ms | 310 ms |
| Database query p95 | 20 ms | 24 ms |
| Average storage queue depth | 2 | 48 |
| Nexus CPU | 35% | 39% |
| Reverse proxy 5xx | Near 0 | Rises under concurrent load |

This table is **simulated data for reasoning practice**, not a Nexus benchmark.

**Questions:**

1. Which metrics suggest **blob storage latency** could be a shared factor?
2. Why does a mostly flat database query p95 lower priority on the "DB is the bottleneck" hypothesis without ruling out the DB completely?
3. Why could Docker push throughput drop due to either blob writes or networking? Which metrics distinguish them?
4. How would you pick a **minimal-change** test to confirm contention?
5. Over which time windows should you report p95, p99, throughput, and errors to demonstrate remediation?

### 14.3. Suggested Solution and Verification Criteria

A sound analytical path:

- Both blob store read and write latencies jump sharply alongside queue depth during peak hours, while CPU and database query p95 stay relatively stable. This **supports the storage contention hypothesis**.
- Still check actual bytes/s at storage, NICs, HTTP proxy timings, and per-endpoint p95/p99 to confirm whether Docker is constrained by blob I/O or network bandwidth.
- Identify concurrent competing workloads during those exact minutes: simultaneous CI publishes, backups, cleanup, object-storage throttling, or noisy-neighbor jobs sharing storage.
- Choose one reversible intervention in a lab or approved window—such as capping concurrent publish jobs—and re-measure GET p95, upload MiB/s, storage queue depth, and HTTP 5xx.
- Recommend changing storage tiers or architectures only after comparing baseline vs. experimental metrics alongside cost, durability, backup/restore, and user impact.

### 14.4. Acceptance Checklist

| Item | Evidence to Collect |
| --- | --- |
| Distinguish latency vs. throughput | Correct use of ms, IOPS, MiB/s, p95/p99 |
| Map upload/download paths | Identified client, proxy, Nexus, metadata, blob, upstream |
| Document measurement conditions | Artifact size, concurrency, cache state, timestamp, runner location |
| Understand TTFB and total time | Never double-sum cumulative timestamps |
| Test hosted, proxy cache hit/miss | Never mistake local client cache for a Nexus cache hit |
| Separate auth/policy from performance | HTTP 401/403/404/409 investigated at the right layer |
| Isolate I/O bottlenecks across metrics | Client, proxy, Nexus, database, blob, and network |
| Controlled comparison test | One clear change, re-measured under matching conditions |
| Sustainable operational plan | Retention, backups, monitoring, ownership, and rollback |

### Self-Assessment Questions

1. Why can storage with fast sequential reads still cause slow Maven resolution across many small assets?
2. Does high TTFB always prove the blob store is slow? What other components can contribute?
3. What distinguishes downloads from hosted, proxy cache hit, and proxy cache miss?
4. Why can raising concurrency improve throughput at first yet eventually spike p99?
5. When large Docker layers pull slowly, what else must you measure beyond total `docker pull` wall time?
6. Which signals point toward database/metadata rather than the blob store?
7. Why shouldn't you purge a production proxy cache just to "test a cold cache"?
8. How do you prove a storage latency improvement genuinely speeds up CI without breaking artifact integrity?

**Completion criterion:** Learners can explain with metrics and diagrams why storage latency affects Nexus uploads and downloads; measure TTFB, total time, throughput, and backend latency; separate metadata, blob store, network, and upstream bottlenecks; and propose a verified, safe change for a shared artifact service.
