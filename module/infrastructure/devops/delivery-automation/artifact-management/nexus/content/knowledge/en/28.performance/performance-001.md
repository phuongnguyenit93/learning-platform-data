# Measuring Actual Load by Request Count and Artifact Size

## 1. Why Must We Measure Both Request Rate and Artifact Size?

Nexus Repository serves many types of load: Maven/Gradle downloads many small dependencies, npm reads metadata then downloads tarballs, Docker pulls manifests and multiple layers, Raw downloads large archives, and CI concurrently uploads packages and images. The same number of requests per second can represent vastly different actual loads.

For example:
- 200 GETs/second for small metadata primarily puts pressure on HTTP handling, database/index, and cache.
- 20 downloads/second for multi-layer images can drive network and blob storage utilization high.
- 10 uploads/second with 2 GiB archives can saturate ingress, disk/object storage, and connection pools.
- A single Maven component resolution can generate multiple HTTP requests for metadata, POM, checksum, and artifact.

Therefore, a benchmark that only reports "Nexus handles 500 requests/second" without stating request mix, artifact size, cache state, concurrency, and latency is insufficient for production sizing.

This lesson belongs to the **Performance** chapter of the Sonatype Nexus Repository operations module. The goal is to build a load-testing methodology close to real workloads, identify bottlenecks by layer, and forecast serving capacity by both request count and bytes transferred.

After this lesson, you will be able to:

1. Distinguish requests, component downloads, operations, throughput, and concurrency.
2. Design workloads by format, HTTP method, size, and upload/download ratio.
3. Measure p50/p95/p99 latency, errors, RPS, and MiB/s.
4. Separate warm-cache, cold-cache, metadata-heavy, and large-artifact tests.
5. Monitor CPU, heap/GC, thread pool, database, network, and blob storage.
6. Collect metrics with Prometheus and analyze logs.
7. Calculate actual throughput and find saturation thresholds.
8. Identify I/O, database, proxy, or client bottlenecks before scaling.
9. Build a capacity model and compare against Sonatype reference sizing.
10. Write a repeatable benchmark report and compare across upgrades.

> **Principle:** Describe workloads using request rate, concurrency, artifact size, and operation ratio. Measure latency and error rate alongside throughput; do not take a single short run or a single RPS number as a capacity commitment.

## 2. Quantities to Distinguish

| Quantity | Definition | Example |
|---|---|---|
| Request count | Number of HTTP requests in a time period | 120,000 requests/hour |
| RPS | Requests per second | Average 33.3 RPS |
| Concurrency | Number of requests processed concurrently | 80 in-flight requests |
| Operation | User/client-level action | One Maven dependency resolution |
| Component download | Fetching one component/package | Download payment-api JAR |
| Artifact size | Bytes of one asset/image/layer | 40 MiB JAR |
| Throughput | Actual data transferred over time | 180 MiB/s |
| Latency | Time to complete a request/operation | p95 = 220 ms |
| Error rate | Percentage of failed operations/requests | 0.3% |
| Queue/wait time | Time spent waiting before being processed | 450 ms |

### 2.1. One Download Does Not Equal One Request

Sonatype Usage Metrics counts HTTP requests sent to repository endpoints. A single component download can generate multiple requests:
- Metadata request.
- POM/manifest/package metadata request.
- Checksum request.
- Asset bytes request.
- Redirect or auth challenge.
- HEAD/GET retry depending on the client.

Therefore, request count is not the number of package downloads or build runs. When reconciling Usage Center data with access logs/CI metrics, you must identify the unit of measurement for each system.

Usage Metrics currently only counts requests hitting the `/repository/*` path. REST API, UI, health checks, and other endpoints are not included in this same count. Hence, do not use Usage Center request count to extrapolate total HTTP load for the entire instance.

### 2.2. RPS and Throughput Answer Two Different Questions

~~~text
RPS = Completed HTTP requests / Measurement seconds

Throughput_MiB_per_sec =
  Total transferred bytes / 1,048,576 / Measurement seconds
~~~

Example at 100 RPS:
- Average 8 KiB response generates about 0.78 MiB/s payload.
- Average 20 MiB response generates about 2,000 MiB/s payload.

This is a hypothetical calculation for illustration; actual throughput is also constrained by network, TLS, cache, storage, and request concurrency.

### 2.3. Little's Law and Concurrency

~~~text
Concurrency ≈ Throughput in operations/sec × Average latency in seconds
~~~

For example, 100 operations/s with an average latency of 0.25 s requires about 25 concurrent operations in steady state. This is only an approximation for a stable system; bursts, queuing, retries, and sub-requests can make actual concurrency higher.

Do not increase concurrency indefinitely to force higher RPS. When the service is saturated, adding in-flight requests typically increases queuing and p95/p99 without a corresponding increase in throughput.

## 3. Designing Realistic Workloads

Benchmarks should describe how the organization actually uses Nexus. Before running tests, gather data from access logs, CI logs, Usage Metrics, package manager configurations, and storage inventory.

### 3.1. Request Mix Matrix

| Workload | Common HTTP Pattern | Typical Size | Primary Pressure |
|---|---|---|---|
| Maven metadata | GET/HEAD many small files | A few KiB to hundreds of KiB | Database, cache, request handling |
| Maven artifact | GET asset | A few MiB to hundreds of MiB | Network, blob read |
| npm metadata | GET metadata/packument | Small to medium | Request rate, cache, metadata |
| npm tarball | GET asset | Hundreds of KiB to tens of MiB | Blob read, network |
| Docker manifest | GET/HEAD manifest | A few KiB | Registry routing/auth |
| Docker layers | GET blob | A few MiB to multiple GiB | Storage/network throughput |
| Raw | GET/PUT file | A few MiB to multiple GiB | Blob I/O, upload/download |
| Publish Maven/npm | PUT/POST by format | Small to large | DB write, blob write, network |
| Docker push | POST/PATCH/PUT per registry protocol | Multiple layers | Network, blob store, concurrency |
| Search/REST | GET/POST API | Small metadata | Database/index and authorization |

Do not collapse client protocol traffic into a single request mix if the deployment uses them very differently. Docker layer downloads and Maven metadata require separate measurement scenarios.

### 3.2. Determining Artifact Size Distribution

Collect size distributions rather than just taking the average:

| Percentile | Sample Size | Meaning |
|---|---:|---|
| p50 | 2 MiB | Typical asset |
| p75 | 12 MiB | Moderately large asset |
| p90 | 80 MiB | Large artifact |
| p95 | 350 MiB | Tail workload |
| p99 | 1.5 GiB | Outlier to keep controlled |

The table above is just an example. Use data from actual artifacts, separated by format and read/write. If you only benchmark 1 MiB files while production routinely pulls 1 GiB images, the results are meaningless for sizing.

### 3.3. Read/Write Ratio

Create at least three scenarios:

| Scenario | Read | Write | Purpose |
|---|---:|---:|---|
| Consumer-heavy | 95% | 5% | Dependency/image download |
| CI mixed | 70% | 30% | Concurrent build resolution and publishing |
| Release burst | 50% | 50% | Multiple concurrent builds/release candidates |

These ratios are examples; replace them with measured ratios. Uploads can heavily impact the database and blob store even if they represent a small percentage of requests.

## 4. Benchmark Suites to Run

### 4.1. Baseline and Sanity Test

Start with one client, one repository, and one artifact:
1. Verify DNS/TLS/auth.
2. GET/HEAD a known artifact.
3. Download all bytes and verify checksum.
4. Upload a lab artifact.
5. Verify the artifact after upload.
6. Record latency, bytes, and status code.

The goal is to prove the test path works correctly before generating concurrency.

### 4.2. Warm-Cache Test

Warm-cache tests use dependencies/artifacts already cached in the proxy or OS/page cache:
- Run the same set of metadata and assets multiple times.
- Measure latency and throughput after the cache is warmed up.
- Check whether upstream requests decrease.
- Record cache hits/misses if metrics/logs support it.

Warm-cache results indicate performance when popular data is already available; they do not represent first-time component downloads.

### 4.3. Cold-Cache Test

Cold-cache tests measure cases where components are not yet in the proxy:
- Select packages/versions that have never been requested.
- Measure DNS, TLS, outbound proxy, and upstream latency.
- Record the first request and subsequent requests after the cache is populated.
- Separate upstream download time from Nexus cache serving time.

Do not delete production blobs/caches to create a cold test. Use a lab proxy repository or dedicated namespace/coordinates.

### 4.4. Metadata-Heavy Test

Generate a workload consisting of many small requests: Maven metadata/POM/checksums, npm package metadata, Docker manifest/authentication, and REST search/read APIs if within benchmark scope.

Measure RPS, p95/p99, database activity, CPU, heap, and thread queue. This scenario often exposes per-request overhead and query/index bottlenecks.

### 4.5. Large-Artifact Test

Use files/layers sized near actual p90/p95. Measure:
- Download MiB/s.
- Upload MiB/s.
- Time to first byte.
- Total transfer time.
- Proxy buffering and temporary disk usage.
- Blob store latency/IO throughput.
- Network retransmissions and connection resets.

Run both a single large download and multiple concurrent downloads. A single transfer might perform well while aggregate throughput drops when multiple clients contend for I/O.

### 4.6. Mixed Concurrency Test

Combine metadata, downloads, uploads, and search over a steady interval. Use a repeatable workload schedule, maintain a portion of background traffic, and step up concurrency in stages.

Do not run load tests against production repositories without authorization and rate limits. Prefer staging/lab environments with comparable capacity, data volume, and topology.

## 5. Building a Load Ramp Schedule

~~~text
Warm-up        5-10 minutes
Load step 1    25 concurrent clients
Load step 2    50 concurrent clients
Load step 3    100 concurrent clients
Load step 4    150 concurrent clients
Steady state   15-30 minutes at each level
Cool-down      5-10 minutes
~~~

This is an example schedule; client counts and durations must match the test environment.

### 5.1. Stepped Load Increase

Increase concurrency gradually to identify the saturation point. At each step record:
- Offered RPS: how many requests the client intends to send.
- Achieved RPS: how many the server actually completes.
- p50/p95/p99 latency.
- Error/timeout rate.
- MiB/s.
- Server resources/queues.
- Client resources and network.

When offered RPS continues to increase but achieved RPS stops growing while latency/queuing rises sharply, the system has hit a limit at some layer.

### 5.2. Do Not Measure Average Time Alone

Average latency hides tail latency. A system with a 100 ms average but an 8-second p99 will cause many pipelines to time out.

Report at minimum:
- p50: typical request experience.
- p90: majority of traffic.
- p95: critical tail for production workloads.
- p99: outliers/congestion.
- Max: useful for incident investigation, but sensitive to a single anomalous sample.

Also record sample count. p99 over 100 requests is not as stable as p99 over hundreds of thousands of requests.

## 6. Collecting Metrics from Nexus

### 6.1. Prometheus Metrics Endpoint

Nexus can expose metrics in Prometheus format.

| Nexus version | Endpoint |
|---|---|
| Before 3.81 | `/service/metrics/prometheus` |
| 3.81 and later | `/service/rest/metrics/prometheus` |

The endpoint requires the `nx-metrics-all` privilege. Use a dedicated read-only metrics service account, restrict permissions, and only expose the endpoint to the monitoring network.

Example scrape config:

~~~yaml
scrape_configs:
  - job_name: "nexus"
    scrape_interval: 15s
    scrape_timeout: 10s
    metrics_path: /service/rest/metrics/prometheus
    scheme: https
    static_configs:
      - targets:
          - "nexus.example.org"
    basic_auth:
      username: "metrics-reader"
      password_file: "/etc/prometheus/secrets/nexus-password"
~~~

Example configuration for Nexus 3.81+. On older versions, change `metrics_path` to the appropriate endpoint. Do not commit passwords to config files; use a secret file/secret manager and restrict access permissions.

### 6.2. Metrics to Put on Dashboards

Actual metric names depend on version and deployment; inspect the endpoint before writing fixed queries.

Groups to observe:
- JVM heap/non-heap and garbage collection.
- Process CPU/load.
- Jetty request/thread pool/queued requests if metrics are exposed.
- HTTP request count/latency by endpoint if available.
- Database connection pool, query latency, and active connections if available.
- Blob store I/O, object request latency, and errors if available.
- Network bytes in/out.
- Task duration/failure.
- Repository component counts and Usage Metrics.

Do not assume every metric is available in every edition. Combine the Prometheus endpoint, JVM/JMX, or telemetry/support ZIP if the corresponding features are supported.

### 6.3. Endpoint Version Must Be Checked

Starting in Nexus 3.81, the Prometheus endpoint changed from `/service/metrics/prometheus` to `/service/rest/metrics/prometheus`. The Metrics Data API also has a different versioned path; do not use old endpoints in new dashboards if the instance has been upgraded.

Check HTTP status, authentication, scrape target health, and sample timestamps. If a Prometheus target is DOWN, first distinguish network/TLS/auth issues from metric instrumentation issues.

## 7. Monitoring Resources by Layer

### 7.1. CPU

High CPU can come from TLS termination, checksum/hashing, metadata parsing, garbage collection, compression, or request concurrency. Low CPU does not prove the system has spare capacity: threads may be waiting on disk/network/database.

Monitor CPU utilization per process/host, CPU throttling if containerized, load average/run queue, TLS proxy CPU separately from Nexus, and GC CPU time.

### 7.2. Memory and Garbage Collection

Monitor heap used/committed/max, non-heap, GC pause/time/count, and process RSS. Signs:
- Heap rising continuously across cycles: leak/cache growth or unstable workload.
- Long GC pauses: increased tail latency.
- Heap near max and high allocation rate: heap/GC analysis needed.
- RSS rising while heap is stable: direct buffers/native memory/caches or OS page cache.

Do not increase heap mechanically. Nexus needs RAM for the JVM, but it also needs memory for the OS filesystem cache and companion processes.

### 7.3. Thread Pool and Connection Pool

Monitor active threads, queued requests, utilization, and rejected requests if metrics are available. When a pool approaches saturation, request wait time and p95/p99 rise; client timeouts can appear even before CPU is full.

Increasing Jetty `maxThreads` is not a sustainable scaling strategy. Sonatype warns that each additional thread can increase concurrent workload inside Nexus. Before changing thread pools, find what is holding threads: database waits, remote upstreams, blob I/O, or long-running requests.

### 7.4. Database

Monitor active/idle connections, pool wait, query latency, lock wait, transaction rate, connection errors, and DB CPU/IOPS. Search, component metadata, and uploads can put pressure on the database even with small payloads.

If the database is the bottleneck:
- Inspect slow queries/locks using DB tooling.
- Check connection pool saturation.
- Separate background tasks from peak request windows.
- Reduce client concurrency if needed.
- Verify schema/index/upgrade state.
- Do not increase connection limits when the DB lacks capacity to process more work.

### 7.5. Blob Store and Network

Nexus is more often limited by disk and network I/O than by CPU. Monitor read/write latency and throughput, IOPS/queue depth, filesystem capacity/inodes, network bandwidth/retransmits/drops, object-store request latency/errors/throttling, and blob store path latency.

Sonatype recommends placing cloud object stores in the same region as Nexus. Storage Planning documentation notes that object stores can be up to roughly 3 times slower than file-based blob stores under the described conditions; performance depends heavily on the network between Nexus and the object store. Do not treat this figure as a universal benchmark for every provider/topology.

## 8. Prometheus, Usage Metrics, and Request Counts

Nexus Usage Metrics are useful for understanding request/component scale and entitlement usage. However, this is not a full APM system:
- Metrics have an update delay.
- Requests Per Day/Peak Requests only count `/repository/*` endpoints.
- A single component download can generate multiple requests.
- Monthly requests update daily/UTC per Usage Metrics documentation.
- HA support and edition may affect panels/metrics.

Use Usage Center for usage trends/entitlements; use Prometheus and reverse proxy/access logs for detailed latency and near-realtime observation.

### 8.1. Correlating Requests with Operations

Example:
- A CI run downloads 150 Maven dependencies.
- Each dependency needs metadata, POM, checksum, and JAR.
- Nexus may receive many more than 150 HTTP requests.
- Build retries can increase request counts even when the number of dependencies is unchanged.

To calculate cost per operation, correlate CI run IDs with access logs or tracing if the architecture supports it. Do not divide total requests by build count and treat it as an invariant constant.

## 9. Evaluating Reverse Proxy and Client-Side Effects

A reverse proxy can terminate TLS to reduce handshake CPU on Nexus. However, a proxy also creates bottlenecks if buffering writes temp files to slow disk, body limits are too low, timeouts are mismatched, keep-alive is suboptimal, worker/connection limits are small, or TLS CPU is constrained.

Monitor proxy metrics/logs independently, separating upstream time from total request time. Check `upstream_response_time`, request time, status codes, and bytes sent/received if supported by the proxy.

Clients can also limit throughput:
- Maven parallel downloads.
- npm concurrency/retries.
- Docker daemon concurrent downloads/uploads.
- CI runner CPU/disk/network.
- TLS trust/auth retries.
- Client local cache.

A benchmark with a single weak runner may measure the client bottleneck instead of Nexus. Use multiple load generators and inspect the CPU/network of the generators themselves.

## 10. Reference Sizing and How to Use It Properly

Sonatype publishes sizing profiles for cloud-native reference architectures. The System Requirements page currently lists:

| Profile | Minimum Nodes | vCPU/node | RAM/node | Reference Sustained Request Rate |
|---|---:|---:|---:|---:|
| Extra-Small (XS) | 1 | 4 | 16 GiB | 100 RPS |
| Small (S) | 1 | 8 | 32 GiB | 500 RPS |
| Medium (M) | 3 | 8 | 32 GiB | 4,000 RPS |
| Large (L) | 3 | 32 | 128 GiB | 8,000 RPS |
| Extra-Large (XL) | 4 | 48 | 192 GiB | 15,000 RPS |

The documentation states expected spikes corresponding to roughly 150–200, 900–1,200, 6,000–8,000, 12,000–16,000, and 50,000 RPS across the profiles. These are reference architecture sizings with specific assumptions/topologies, not throughput guarantees for arbitrary instances.

### 10.1. Do Not Map RPS Directly to a Profile

Before using the table:
1. Determine whether the deployment is self-hosted or cloud/reference architecture.
2. Identify the PostgreSQL/database topology and node count.
3. Measure request mix, artifact sizes, and read/write ratio.
4. Measure p95/p99 and throughput at peak.
5. Compare storage/network architecture against the reference.
6. Run benchmarks on an equivalent topology.
7. Choose a profile with headroom rather than barely matching peak RPS.

A deployment with 300 metadata-heavy RPS may demand more from the database than a deployment with 300 large-download RPS; large downloads may be network/storage-bound even while CPU sits idle.

## 11. When Does the Architecture Need Scaling?

### 11.1. Scaling Node Resources

Consider scaling CPU/RAM when sustained CPU is high and response latency increases correspondingly, GC is frequent with evident heap pressure, concurrency exceeds node capacity, or reference sizing indicates the node is below the required profile.

Do not scale CPU if the bottleneck is object-store latency or the database.

### 11.2. Scaling Database/Storage/Network

If DB waits/IOPS are the bottleneck, optimize database architecture and query workloads. If blob I/O is the bottleneck, evaluate filesystem, storage class, region, and object-store connections. If the network is saturated, inspect NICs, links, load balancers, and egress paths.

Isolate the bottleneck subsystem before adding Nexus nodes, because adding nodes can increase load on the shared database/blob store.

### 11.3. Proxy Nodes for Read-Heavy Traffic

Sonatype describes a proxy-nodes model to offload read-only traffic from the primary node during heavy read loads or spikes. This architecture requires the latest Nexus Repository, a load balancer if there are multiple proxy nodes, and separate storage per node per the documentation.

Concept:
- The primary node acts as the system of record for hosted components.
- Proxy nodes receive read-only workloads.
- A load balancer distributes read traffic.
- Write/administrative traffic continues according to the documented supported topology.

Do not spin up multiple Nexus instances pointing to the same blob store/file path if the architecture does not support it; follow the reference architecture and deployment guide for the exact version.

## 12. Designing Repeatable Benchmarks

| Category | Fields to Record |
|---|---|
| Software | Nexus version, Java version, DB version, proxy version |
| Topology | Node count, CPU/RAM, DB, blob store, region |
| Dataset | Component count, asset count, total bytes, repository formats |
| Request mix | GET/HEAD/PUT/POST/search, format distribution |
| Artifact sizes | p50/p90/p95/p99, total bytes |
| Cache | Cold/warm, proxy cache state, client cache state |
| Load | Concurrency, offered RPS, duration, ramp-up |
| Client | Generator count, CPU/RAM/network, package manager version |
| Network | RTT, bandwidth, TLS, proxy/load balancer |
| Results | Achieved RPS, MiB/s, p50/p95/p99, errors |
| Server | CPU, heap/GC, threads, DB, storage, network |
| Notes | Warm-up, anomalies, retries, excluded runs |

### 12.1. Repeated Runs

- Run at least three times per load profile under equivalent conditions.
- Warm up before measuring.
- Hold steady-state long enough to observe queues/GC/storage.
- Do not change the dataset between comparison runs.
- Record configs/versions and tuning parameters.
- If a run fails due to out-of-scope generator/network errors, mark it invalid rather than deleting results.
- Compare median and variance across runs.
- Re-run after upgrades or DB/storage/proxy changes.

Do not cherry-pick the "best run" to present. Report the median, variance range, and measurement conditions.

## 13. Bottleneck Identification Runbook

When p95/p99 increases or throughput drops:

1. Confirm client generators are not saturated.
2. Check DNS/connect/TLS and reverse proxy timings.
3. Compare achieved RPS against offered RPS.
4. Check error rates and retry counts.
5. Correlate CPU, run queue, and GC.
6. Check Jetty active/queued threads.
7. Check database pool/slow queries/locks.
8. Check blob store latency/IOPS/queues.
9. Check network throughput/retransmits.
10. Group by format and artifact size.
11. Run isolated tests to pinpoint the slow layer.
12. Change one variable at a time and re-benchmark.

### 13.1. Bottleneck Symptom Matrix

| Observation | Likely Bottleneck | Differentiating Test |
|---|---|---|
| CPU 100%, storage idle | CPU/TLS/GC/request processing | Profile CPU, isolate TLS, reduce concurrency |
| Low CPU, thread queue rising | I/O wait, DB, or upstream | Measure wait time and subsystem latency |
| p99 spikes alongside GC pauses | Heap/GC pressure | GC logs and heap allocation |
| Slow uploads, good downloads | Blob write, proxy body handling, DB write | Lab raw upload and storage write test |
| Slow large downloads | Blob read/network | Compare local blob read with remote transfer |
| Slow metadata, good asset transfers | Database/index/query | Isolated search/metadata test |
| Cold proxy slow, warm proxy fast | Upstream/egress/cache miss | Compare first-hit vs cached |
| High reverse proxy time, fast upstream | Proxy/network/client side | Compare `request_time` with `upstream_response_time` |
| Nexus fast but client slow | Runner/disk/decompression/client cache | Swap generator and check client resources |
| Adding nodes does not increase RPS | Shared DB/blob/network bottleneck | Monitor shared resource saturation |

## 14. Troubleshooting and Common Benchmark Pitfalls

| Issue | Cause | Resolution |
|---|---|---|
| High RPS but slow downloads | Large payloads or saturated network | Report both MiB/s and latency |
| Good average, very high p99 | Tail requests hitting queues/GC/large transfers | Bucket by request size and percentiles |
| Results vary widely per run | Cache state, dataset, or external load changed | Fix conditions and run repetitions |
| Client CPU 100% | Load generator bottleneck | Add generators or reduce client overhead |
| Prometheus target DOWN | Wrong endpoint/version/TLS/auth | Check path, privileges, and network |
| Usage Center lower than access log | Usage Metrics only counts `/repository/*` or updates with delay | Compare matching metric scopes and timestamps |
| Larger thread pool doesn't speed up | Root cause in DB/blob/network | Find wait/queuing before changing `maxThreads` |
| Object store slower than expected | Region/network/operation latency | Verify same region and provider metrics |
| Proxy cold tests keep changing | Upstream throttling or unclean cache | Check remote rate limits and cache state |
| Unstable storage test | Blob store contention/background tasks | Separate maintenance windows and workloads |
| Search benchmark missing requests | Query/pagination/cached results | Verify page counts and data volume |
| Error rate rises under load | Server/client saturation or proxy limits | Reduce load step, find safe threshold |

## 15. Hands-On Lab: Benchmarking by Request Rate and Artifact Size

### Lab A — Build a Workload Inventory

1. Collect access logs or CI/package-manager telemetry for one week.
2. Group requests by Maven, npm, Docker, and Raw.
3. Calculate requests/day, peak RPS, and concurrent clients.
4. Extract p50/p90/p95/p99 artifact sizes.
5. Calculate read/write ratios and cache hit/miss ratios if available.
6. Create a workload matrix as the baseline.

**Outcome:** A representative workload profile instead of assuming all requests are alike.

### Lab B — Measure Metadata and Large Artifacts Separately

1. Create a lab repository and fixed dataset.
2. Run a metadata-heavy scenario with increasing concurrency.
3. Run large-artifact downloads/uploads separately.
4. Record RPS, MiB/s, p50/p95/p99, and errors.
5. Compare CPU, heap, threads, DB, and blob-store I/O.
6. Identify the load step where p99 begins rising rapidly.

**Outcome:** Distinguish request-handling limits from byte-throughput limits.

### Lab C — Warm-Cache and Cold-Cache

1. Create a lab proxy repository.
2. Select an uncached component and measure the first request.
3. Repeat the request to produce warm-cache samples.
4. Compare upstream time, server time, and client time.
5. Check cache state in logs/metrics.
6. Calculate warm-cache benefit per format.

**Outcome:** Isolate cache-hit performance from upstream retrieval.

### Lab D — Collect Metrics

1. Check the Nexus version.
2. Configure the Prometheus endpoint matching the version.
3. Grant read-only metrics privileges.
4. Scrape every 15–60 seconds during benchmarks.
5. Dashboard CPU, heap/GC, request rate, threads, DB, network, and storage.
6. Correlate target health and log timestamps.

**Outcome:** Every throughput change can be linked to specific resource metrics.

### Lab E — Find Bottlenecks and Build a Capacity Model

1. Step up load until throughput plateaus.
2. Identify the first saturating layer.
3. Test one change with a clear hypothesis.
4. Re-run the same workload at least three times.
5. Compare percentiles, throughput, and error rates.
6. Compare results against Sonatype reference sizing.
7. Propose headroom, scaling layer, and alert thresholds.

**Outcome:** Evidence-backed capacity recommendation with explicit assumptions.

### PASS Criteria

| Criterion | PASS when... |
|---|---|
| Workload model | Includes format, method, request mix, artifact size, and concurrency |
| Throughput | Reports both RPS and MiB/s |
| Latency | Includes p50/p95/p99 and sample count |
| Cache | Warm/cold tests are separated |
| Errors | Includes status/error/timeout rates |
| Metrics | Collected from Nexus, DB, proxy, network, and storage |
| Bottleneck | Identifies the first saturating layer |
| Repeatability | At least three equivalent runs |
| Capacity | Compared against reference sizing and workload assumptions |
| Safety | Load tests in authorized environment with rate limits and emergency stop |

## 16. Self-Check Questions

1. **What does RPS measure?** Number of HTTP requests completed in one second.
2. **What does throughput measure?** Number of bytes transferred per unit of time.
3. **Why can one component download generate multiple requests?** It involves metadata, checksum, asset, redirect, and auth requests.
4. **Does Usage Metrics count all HTTP traffic?** No; request metrics are documented for `/repository/*`.
5. **How does warm-cache differ from cold-cache?** Warm uses already-cached data; cold measures first access and upstream fetch.
6. **Why are p95/p99 needed?** Averages conceal tail latency.
7. **Does higher concurrency always yield higher throughput?** No; it may only increase queuing and latency.
8. **What is the Prometheus endpoint from Nexus 3.81 onward?** `/service/rest/metrics/prometheus`.
9. **Which privilege reads the Prometheus endpoint?** `nx-metrics-all`.
10. **Is increasing the Jetty thread pool a sustainable scaling solution?** No; additional threads can increase internal workload.
11. **Why can object storage be slow?** Network/region and many outbound object requests affect performance.
12. **What workload do proxy nodes solve?** Offloading read-heavy traffic from the primary node.
13. **When should the database be scaled?** When queries/connections/locks/IO are proven to be the bottleneck.
14. **Does reference sizing guarantee RPS for any deployment?** No; it depends on the reference topology and workload assumptions.
15. **What does a benchmark report require?** Workload, dataset, topology, cache state, RPS, MiB/s, latency, errors, and resource metrics.

## Official References

- [Sonatype – Prometheus](https://help.sonatype.com/en/prometheus.html): metrics endpoint and privileges.
- [Sonatype – Usage Metrics](https://help.sonatype.com/en/usage-metrics.html): request counting, `/repository/*` scope, and update latency.
- [Sonatype – Usage Center](https://help.sonatype.com/en/usage-center.html): usage limits/metrics and architecture scaling.
- [Sonatype – Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): sizing profiles, CPU/memory, and reference request rates.
- [Sonatype – Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html): warning on increasing Jetty thread pool and runtime settings.
- [Sonatype – Scaling with Proxy Nodes](https://help.sonatype.com/en/scaling-with-proxy-nodes.html): offloading read traffic and proxy-node architecture.
- [Sonatype – Storage Planning](https://help.sonatype.com/en/storage-planning.html): object storage, region, and performance.
- [Sonatype – Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html): TLS termination and reverse proxy behavior.
- [Sonatype – Performance Data](https://help.sonatype.com/en/nexus-repository-performance-data.html): Sonatype feature benchmark reports.
- [Sonatype – Repository Size Calculation Performance Data](https://help.sonatype.com/en/repository-size-calculation-performance-data.html): scale test example on repositories with millions of components/assets.

*Request mixes, artifact sizes, benchmark schedules, and numerical examples in this lesson are illustrative. Sonatype's reference sizing applies to specific architectures/assumptions and is not a performance guarantee. Before production, benchmark on realistic topologies and datasets, verify load generator load, and change only one factor at a time.*
