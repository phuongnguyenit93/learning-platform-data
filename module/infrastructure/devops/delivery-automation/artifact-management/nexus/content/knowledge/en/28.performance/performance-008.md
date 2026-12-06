# Load Testing with Realistic Bounds and Data

> **Chapter:** Performance. **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage and distribute artifacts across build and release pipelines, including hosted/proxy/group repositories, Maven, npm, Docker registry, retention, access control, CI/CD, backup, and troubleshooting.

## 1. Problem Statement: A Single RPS Number Does Not Describe Real Load

A Nexus instance serves hundreds of pipelines. When the platform team tests by repeatedly sending GET requests for one small file, the system reaches 2,000 requests/second. Yet during release hours, Maven restores crawl, Docker pulls time out, npm metadata requests surge, and publishers uploading large artifacts stall. The earlier benchmark failed to predict this because it measured only one endpoint, one file size, and a warm cache.

Repository manager performance depends on the mix of operations:

- Clients reading metadata, checking versions, and downloading assets.
- CI resolving dependencies through groups/proxies with both cache hits and cache misses.
- Developers and pipelines pulling Docker layers, many of which are shared.
- Publishers uploading packages, image layers, or archives of varying sizes.
- Background tasks running cleanup, index rebuilds, compaction, or backups.
- Database, blob store, network, and reverse proxy handling concurrent load.

A useful test must reproduce these characteristics within safe bounds, then measure latency, throughput, error rates, and resource consumption at every layer.

After this lesson, learners will be able to:

1. Build workload profiles close to how developers and CI use Nexus.
2. Prepare datasets with realistic size distributions, component counts, and cache warmth.
3. Define load bounds, ramp-up, steady state, spike, soak, and stop conditions.
4. Measure p50/p95/p99 latency, successful throughput, error rate, bytes, and resources.
5. Distinguish bottlenecks across Nexus JVM, database, blob store, disk, network, proxy, or client.
6. Compare cold-cache vs warm-cache, and read-heavy vs mixed read/write.
7. Write benchmark reports stating test conditions, limitations, results, and capacity decisions.

Examples use self-hosted Nexus and test repositories. Never run stress tests or large uploads against production Nexus without change approval, rate limits, and a stop plan.

## 2. Objectives and Scope of a Load Test

Before picking a tool, write down the exact questions to answer:

- Can Nexus handle 300 CI workers resolving dependencies concurrently?
- Does Docker pull p95 stay under 1.5 seconds when the cache is warm?
- Do proxy cache misses to upstream raise system-wide latency?
- Does a 500 MB upload degrade downloads for other pipelines?
- Can the S3 blob store sustain expected peak request/byte rates?
- After adding repositories or growing component counts, how does throughput change?

### 2.1. Distinguishing Load, Stress, Spike, and Soak

| Test Type | Goal | Execution | Ends When |
| --- | --- | --- | --- |
| Smoke | Validate scripts, auth, and endpoints | Few VUs/RPS, a few minutes | Basic flows succeed |
| Load | Measure at expected load | Ramp to target and hold steady | Duration ends and SLOs pass |
| Stress | Find limits and degradation modes | Step up load under close monitoring | Stop condition reached |
| Spike | Observe bursts | Jump rapidly to peak then drop | Resources/latency stabilize again |
| Soak | Detect degradation over time | Hold moderate load for hours | Window ends or warning signs appear |
| Capacity | Determine headroom and operating point | Run multiple load levels vs SLO | Safe threshold with reserve identified |

Load testing answers how the system behaves under defined conditions. Stress testing finds limits, which does not mean crashing Nexus. Stop once SLO violations are identified, queues grow uncontrollably, or resources hit protective thresholds.

### 2.2. Defining SLOs Before Running

Example lab SLOs:

| Metric | Example Target | Notes |
| --- | ---: | --- |
| Metadata download p95 | ≤ 500 ms | Separated by format/endpoint |
| Package download p95 | ≤ 2 s | Grouped by defined file size |
| 100 MB upload p95 | ≤ 10 s | Depends on network and storage |
| HTTP 5xx/timeouts | < 0.1% | Excluding intentional negative test errors |
| Read availability | ≥ 99.9% in test window | Combining Status API and synthetic checks |
| Host memory | Within operating limits | Do not watch heap alone |
| Blob store latency | Within agreed baseline | Measure the corresponding backend |

These numbers are practice examples, not Sonatype defaults or guarantees. Production SLOs must reflect consumer needs, artifact sizes, network topology, architecture, and storage capability.

Do not lump 1 KB and 2 GB download latencies into a single p95. Bucket operations by endpoint, format, and size range for meaningful results.

## 3. Preparing a Realistic Environment and Dataset

### 3.1. Test Environments Must Match Key Influencing Factors

Record both Nexus and backend configurations:

| Component | Attributes to Record |
| --- | --- |
| Nexus | Version/build, edition, topology, node count, enabled features |
| JVM | Java version, `Xms`/`Xmx`, direct memory, GC collector |
| Database | H2/PostgreSQL, version, vCPU/RAM, connections/latency |
| Blob store | File/S3/object store, region, volume type, IOPS, throughput |
| Network | Client-to-Nexus RTT, bandwidth, TLS, proxy/LB path |
| Reverse proxy | NGINX/Ingress/LB, body limits, timeouts, and buffering |
| Repository | Format, hosted/proxy/group, member order, policies |
| Dataset | Component count, asset count, blob count, total bytes |
| Client | Maven/npm/Docker/NuGet version, runner image, concurrency |

If tests run on local disk while production uses S3, upload/download results cannot directly predict production. If production has three Nexus nodes while the lab has one, linear scaling cannot be assumed either.

Sonatype recommends PostgreSQL for appropriate deployments and requires low-latency Nexus-to-database connections; sizing profiles differentiate node counts, CPU/RAM, and databases per profile. Never alter topology or database mid-benchmark during A/B comparisons. See [System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html).

### 3.2. Datasets Need Distribution, Not Just Total Size

Prepare a representative dataset:

- Repository count by format and type.
- Component/package version counts.
- Assets/blobs per component.
- Total bytes and count of small blobs.
- P50/P90/P99 artifact sizes including small, medium, and large files.
- Ratio of metadata requests to downloaded bytes.
- Ratio of frequently accessed (hot) vs rarely accessed (cold) packages.
- Ratio of packages already in proxy cache vs requiring upstream fetch.
- Number of versions, classifiers, platforms, and reusable Docker layers.

Simulated example distribution for a CI workload:

| Data Group | Share by Request | Size Distribution | Purpose |
| --- | ---: | --- | --- |
| Metadata/index | 35% | Typically under 100 KB | Version/dependency resolution |
| Small packages | 35% | 100 KB–10 MB | Common libraries |
| Medium packages | 20% | 10–250 MB | Binaries and toolchains |
| Large artifacts | 8% | 250 MB–2 GB | Images/archives/layers |
| Upload/publish | 2% | 1 MB–1 GB | Release pipelines |

This is only a learning profile. Replace weights with anonymized data from request logs, CI telemetry, and Usage Center. Share by request differs from share by bytes; a few large downloads can dominate bandwidth.

### 3.3. Do Not Generate Load by Looping a Single File

Looping one URL warms the cache immediately and fails to represent initial restores across multiple builds. Use a catalog of URLs covering diverse components/versions/sizes; sample using a deterministic distribution so runs are comparable.

Separate two scenarios:

- **Warm cache:** dependencies already present in the proxy cache; measures serving capacity from Nexus/blob store.
- **Cold cache:** a test package set not yet cached; measures Nexus upstream fetches, outbound TLS/network, and cache writes.

Never purge production caches to run cold-cache tests. Use dedicated test proxy repositories and mock/test upstream feeds; if using public upstreams, enforce rate limits and respect upstream policies.

### 3.4. Sanitizing and Seeding Datasets

1. Create test repositories isolated from release repositories.
2. Seed components/assets via native package clients or appropriate APIs.
3. Keep a manifest of URLs/paths and checksums for every artifact.
4. Verify read/write permissions for the test identity.
5. Run a separate warm-up pass and record cache state.
6. Reset datasets or take consistent snapshots between runs when comparing cold caches.
7. Never use production components containing licenses, secrets, or sensitive data in unprotected test environments.

## 4. Designing Workloads by Ecosystem

Package managers do not produce identical request patterns. Pick representative operations and record exact client versions.

| Ecosystem | Consumer Paths to Simulate | Workload |
| --- | --- | --- |
| Maven | Metadata/version lookup, POM, JAR/POM download | Resolve dependency graphs and fetch many artifacts |
| npm | Package metadata/packument and tarballs | Install multiple packages, hot/cold scopes |
| NuGet | Service index, registration metadata, nupkg | Restore solutions with direct/transitive dependencies |
| PyPI | Simple index, project metadata, wheel/sdist | `pip install` across varied packages/sizes |
| Docker/OCI | Manifest/index, config, layer blobs | Pull multiple images, shared layers and cold layers |
| Raw | Path-based file GET/PUT | Download release bundles, upload large artifacts |

### 4.1. Read-Heavy Workload

CI consumers often create bursts when many jobs start together. Simulate:

1. Many clients resolving metadata over a short interval.
2. Fetching dependencies across varied graphs and sizes.
3. Packages fetched by many jobs concurrently (hot objects).
4. Packages fetched by only one job (cold objects).
5. Controlled retries simulating timeouts/network hiccups.

Do not point all VUs at one URL if modeling package graphs. Each VU should walk a pre-seeded dependency manifest or URL set.

### 4.2. Proxy Cache Misses

Cold-cache requests include the time Nexus spends reaching the remote upstream. If the remote is slow, consumer latency rises even when Nexus JVM and the local blob store have spare capacity. Record:

- Cache hits/misses where identifiable from logs/telemetry.
- Remote upstream response time.
- Bytes received from upstream.
- Retry counts and HTTP statuses.
- Cache write time and Nexus client response time.

Do not mix cache hits and cache misses into one unsegmented percentile. A rate-limited public upstream registry can skew the entire benchmark.

### 4.3. Docker/OCI Layer Reuse

A Docker pull is not a single file download. Clients request manifests/indexes, configs, and multiple layers; shared layers across images enable cache reuse. A 10-layer image does not translate to a fixed 10 requests across every client/runtime.

Datasets should include images with mostly new layers, images sharing base layers, multi-architecture manifest/indexes, small/large layers, and tag/digest lookups. Measure full pull completion time and actual bytes received; raw request count alone does not reflect user experience.

### 4.4. Mixed Read/Write Workload

Include a small publish ratio to simulate releases overlapping CI hours:

- Upload Maven packages to hosted.
- `npm publish` to npm hosted.
- Docker push layers and manifests.
- Raw upload of large release files.

Use separate publisher credentials and test repositories. Do not hit endpoints that overwrite stable releases. Verify checksums and repository state after each upload batch.

## 5. Translating Workloads into Controlled Load Bounds

### 5.1. Virtual Users vs Arrival Rate

Two common models:

- **Closed workload (VU):** each virtual user sends a request, waits for the response, then proceeds. When Nexus slows down, requests/second drop automatically.
- **Open workload (arrival rate):** the test injects requests at a fixed rate regardless of response time. Useful for modeling CI arrivals, though dropped iterations and generator capacity must be monitored.

If the goal is to learn what latency Nexus exhibits at 100 requests/second, arrival rate decouples injection rate from server speed. If modeling 200 CI workers working continuously, closed VUs may mirror actual behavior more closely.

Document which model was used; never compare RPS from the two models as equivalent measurements.

### 5.2. Ramp-Up, Hold, and Ramp-Down

Illustrative stepped load schedule:

| Phase | Load Level | Duration | Purpose |
| --- | ---: | ---: | --- |
| Warm-up | 5 VUs | 5 minutes | Validate connections/cache and scripts |
| Step 1 | 25 VUs | 5 minutes | Low baseline |
| Step 2 | 50 VUs | 10 minutes | Moderate load |
| Step 3 | 100 VUs | 15 minutes | Expected load |
| Step 4 | 150 VUs | 10 minutes | Controlled burst |
| Cool-down | 5 VUs | 5 minutes | Observe recovery |

This is an illustrative scenario, not sizing advice. Adjust VU counts and durations to match actual consumer pipelines, build durations, and environment capacity.

### 5.3. Stop Conditions

Define stop conditions before starting tests:

- HTTP 5xx/timeouts exceed thresholds across multiple measurement windows.
- p95/p99 continuously violates SLOs.
- Database connection pool exhausts or query latency exceeds limits.
- Blob store/network throttling or sharp rise in I/O wait.
- Host/container memory nears limit, OOM events, or continuous JVM Full GCs.
- Unbounded queue growth or Nexus status reports non-writable.
- Upstream test feed continuously returns 429/5xx.
- Test generator overloads or dropped iterations rise.

When a stop condition triggers, throttle down/stop the generator first, then confirm Nexus recovers. Do not push a stress test further just to gather extra data.

## 6. Choosing Tools and Load Test Scripts

You can use k6, Gatling, JMeter, or internal tools. Pick a tool your team can maintain scripts in, reproduce datasets with, and export raw results from.

### 6.1. Example k6 Script for a Read Workload

The script below performs GET requests only against paths in a lab repository. Prepare `urls.txt` with one URL per line and ensure assets are non-sensitive. Inject environment variables from the runner's secret store.

```javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

const lines = open('./urls.txt').split('\n');
const urls = lines.map((value) => value.trim()).filter((value) => value.length > 0);

export const options = {
  scenarios: {
    nexus_read: {
      executor: 'ramping-vus',
      startVUs: 2,
      stages: [
        { duration: '2m', target: 10 },
        { duration: '5m', target: 25 },
        { duration: '5m', target: 50 },
        { duration: '2m', target: 0 },
      ],
      gracefulRampDown: '30s',
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<1500', 'p(99)<3000'],
  },
};

export default function () {
  if (urls.length === 0) {
    throw new Error('urls.txt must contain at least one URL');
  }

  const index = (__VU * 17 + __ITER * 13) % urls.length;
  const response = http.get(urls[index], {
    headers: {
      Authorization: 'Basic ' + __ENV.NEXUS_BASIC_AUTH,
    },
    tags: { workload: 'nexus-read' },
    timeout: '30s',
  });

  check(response, {
    'status is 200': (res) => res.status === 200,
    'response has body': (res) => res.body && res.body.length > 0,
  });
  sleep(0.3);
}
```

In the lab, populate `NEXUS_BASIC_AUTH` from the secret store as base64-encoded `user:password`, or replace with runner-protected auth. Never print the variable to logs. Never use this script against public repositories if the URL list contains production artifacts.

The script uses ramping VUs rather than a fixed arrival rate. Sleep duration and VU count influence request rate; document these settings alongside results. Segment the URL list into metadata, small files, medium files, and large files if comparing buckets.

### 6.2. Separating Read and Upload Tests

Do not start with a single script doing both GETs and large uploads. Stage them separately:

1. Read-only smoke test.
2. Read load by format.
3. Proxy cold-cache test.
4. Upload/write test on hosted lab.
5. Mixed test after each branch runs cleanly.

For uploads, use fixed-size test files and low initial concurrency. Measure bytes, duration, status, checksums, and disk I/O. Only increase concurrency after verifying body limits, temp storage, blob store quotas, and stop procedures.

### 6.3. Creating Fixed-Size Test Files

Linux:

```bash
fallocate -l 100M upload-test-100m.bin
sha256sum upload-test-100m.bin
```

PowerShell:

```powershell
$path = "upload-test-100m.bin"
$stream = [System.IO.File]::Create($path)
try {
    $stream.SetLength(100MB)
}
finally {
    $stream.Dispose()
}
Get-FileHash $path -Algorithm SHA256
```

Sparse files may not trigger physical I/O like real data. When benchmarking bandwidth/blob storage, generate files with real content or use sanitized release datasets.

## 7. Metrics to Collect

Do not watch RPS alone. Collect at least four groups: client, Nexus, host, and backend.

### 7.1. Client-Side

| Metric | Meaning |
| --- | --- |
| Request duration p50/p95/p99/max | Distribution of response times |
| Successful RPS | Successful requests per second |
| Error rate by status | Separate 401/403/404/429/5xx/timeouts |
| Bytes sent/received | Actual throughput |
| Connection/TLS time | Isolate connection overhead |
| Dropped iterations | Generator unable to inject planned load |
| Retry count | Detect clients masking errors via retries |

### 7.2. Nexus and Backend

Nexus `request.log` records timestamp, client IP, user ID, user-agent, status code, bytes sent, and total response time. It serves to correlate request-level latency with client measurements. `nexus.log` contains startup/shutdown, warnings, errors, and system activity; log files live under `data directory/log` and rotate per Sonatype configuration. See [Logging](https://help.sonatype.com/en/logging.html).

Also monitor:

- Nexus JVM heap, GC pauses, thread counts, CPU, and RSS.
- Database CPU, memory, active connections, query latency, I/O, and lock waits.
- Blob store request latency, throughput, throttling, and errors.
- Disk throughput, IOPS, queue depth, await/latency, and free space.
- Network bandwidth, RTT, packet retransmits, TLS handshakes, and connection resets.
- Reverse proxy/LB request duration, upstream duration, statuses, and connection limits.
- Nexus status/readiness/writability.

### 7.3. Status API

In Nexus Repository 3, the Status API checks serving readiness:

```bash
curl --fail --silent --show-error \
  "https://nexus.example.internal/service/rest/v1/status"

curl --fail --silent --show-error \
  "https://nexus.example.internal/service/rest/v1/status/writable"
```

Status endpoints check Nexus internal state; they do not thoroughly test hardware, external databases, or disks. Pair them with dedicated DB, storage, and host monitoring. See [Status API](https://help.sonatype.com/en/status-api.html).

### 7.4. RPS, Throughput, and Request Count

A single component download can generate multiple HTTP requests; Docker pulls especially involve many manifest/config/layer requests. Never equate request counts with download counts. Separate:

- Requests/second: HTTP request rate.
- Successful requests/second: rate of succeeding requests.
- Bytes/second: data throughput.
- Completed installs/pulls per minute: consumer experience.
- Time to complete restore/pull: full client-side transaction time.

Usage Center provides request/component metrics for administrators, though many metrics are not real-time: most update within one hour, and monthly requests update daily. Use load-test tools and request logs for immediate figures; use Usage Center for scale/licensing trends. See [Usage Metrics](https://help.sonatype.com/en/usage-metrics.html) and [Usage Center](https://help.sonatype.com/en/usage-center.html).

## 8. Analyzing Bottlenecks by Symptom

| Symptom | Possible Bottleneck | Next Check |
| --- | --- | --- |
| Client p99 rises, Nexus CPU low | Disk/network/upstream or client path | Request logs, network RTT, blob store latency |
| Warm cache fast, cold cache slow | Remote registry, DNS/TLS, or egress | Upstream duration, retries, rate limits |
| High JVM CPU, low GC pauses | Compression, metadata processing, hot code | CPU profile/GC/request mix |
| GC pauses/Full GC rise with p99 | Heap pressure or allocation bursts | GC logs, live set, task timeline |
| High thread count and BLOCKED | Lock/pool contention | Thread dumps across timestamps |
| High DB CPU/latency, Nexus threads waiting on DB | Database bottleneck | Query/connection metrics, DB IOPS |
| High blob store latency | Disk/S3/network storage | Backend request metrics, IOPS, throttling |
| Slow uploads, normal downloads | Write path, body buffering, storage commit | Proxy logs, body sizes, blob writes |
| Many 429s from upstream | Upstream quota/rate limit | Proxy config and upstream policy |
| RPS rises but successful RPS plateaus | Error/retry saturation | Status codes, dropped iterations, queues |

### 8.1. I/O Often Matters More Than CPU

Sonatype states Nexus Repository performance is primarily limited by disk and network I/O; CPU still affects long operations and thread counts. Therefore, if CPU is low yet latency is high, inspect storage/network before adding CPU or threads. See [System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html).

### 8.2. Do Not Raise Thread Pools as a First Step

Increasing maximum threads raises internal concurrency inside Nexus and drives more simultaneous requests into the database/blob store. If downstream is already slow, extra threads can deepen queues, connection pressure, and memory consumption. Sonatype advises caution with thread pool changes because each thread can increase concurrent workload. Thread pool tuning requires a hypothesis, A/B testing, and rollback. See [Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html).

### 8.3. Measure Database and Blob Store Separately

Do not watch the Nexus JVM alone. High request latency can stem from a full PostgreSQL connection pool or slow queries; PostgreSQL and Nexus sitting in different regions raising RTT; local blob store volumes running out of IOPS; S3/object stores throttling or slow network egress; or proxy upstreams running slower than Nexus.

Change one variable at a time when A/B testing. Changing heap, database size, blob store, and thread pool simultaneously obscures which change produced the improvement.

## 9. Sizing and Using Reference Data

Sonatype's System Requirements documentation currently publishes reference profiles for cloud-native architectures:

| Profile | Sustained Request Rate | Reference Spike | Minimum Nexus Nodes | vCPU/node | Memory/node |
| --- | ---: | ---: | ---: | ---: | ---: |
| XS | 100 RPS | 150–200 RPS | 1 | 4 | 16 GiB |
| S | 500 RPS | 900–1,200 RPS | 1 | 8 | 32 GiB |
| M | 4,000 RPS | 6,000–8,000 RPS | 3 | 8 | 32 GiB |
| L | 8,000 RPS | 12,000–16,000 RPS | 3 | 32 | 128 GiB |
| XL | 15,000 RPS | 50,000 RPS | 4 | 48 | 192 GiB |

These are reference profiles for architectures and workloads tested by Sonatype, not a guarantee that an arbitrary instance achieves identical RPS. Comparisons are only meaningful when topology, database, blob store, network, dataset, and request mix are comparable.

The documentation also notes CPU is not the primary limit in many cases; disk and network I/O often govern performance. HA deployments must meet resource requirements per node. PostgreSQL is recommended for appropriate deployments; H2 has explicit workload limits and is unsuitable for benchmarking and extrapolating to larger architectures.

### 9.1. Building a Capacity Model from Workloads

Example load forecast:

```text
Peak CI workers                = 120
Average requests per restore   = 80
Average restore duration       = 40 seconds
Expected restore arrival rate  = 30 restores/minute

Approximate request rate
  = 30 × 80 / 60
  = 40 requests/second
```

This calculation is a theoretical average before adding metadata retries, Docker layers, background tasks, and burst alignment. Many CI jobs starting simultaneously can create peaks well above the average. Measure actual transaction durations and request distributions before finalizing capacity.

### 9.2. Headroom

Do not operate near the benchmark ceiling. Set production targets below where SLO breaches begin, leaving headroom for release bursts, cache misses, background tasks, HA node failovers, database maintenance, storage latency spikes, and network degradation.

Specify headroom from failover/load-test data for your architecture rather than applying an arbitrary percentage to every system.

## 10. Comparing Results Across Runs

### 10.1. Keep Measurement Conditions Constant

For valid A/B comparisons, keep identical: Nexus version/build, dataset/content snapshot, client version/script revision, VU/arrival-rate, stage durations/random seed, cache state, network path/TLS/proxy/LB, and monitoring intervals.

Change only one primary variable such as blob store type, database resources, or heap sizing. Document any unavoidable secondary changes.

### 10.2. Reports Must Not Record Averages Alone

| Run | Workload | Successful RPS | p50 | p95 | p99 | Error Rate | Bytes/s | Notes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| A | Warm metadata/read | 420 | 80 ms | 260 ms | 610 ms | 0.02% | 18 MB/s | Baseline |
| B | Warm metadata/read | 455 | 78 ms | 240 ms | 530 ms | 0.01% | 20 MB/s | New blob volume |
| C | Cold proxy miss | 120 | 500 ms | 3.2 s | 8.1 s | 0.4% | 9 MB/s | Slow upstream |

Illustrative numbers. p50 reflects typical experience; p95/p99 reveal tail latency pipelines encounter. As load climbs, successful RPS may flatten while latency/errors climb—this marks saturation.

### 10.3. Archiving Benchmark Artifacts

Every run should archive:

- Test plan, scripts, and git commit.
- Dataset manifest/checksums and cache state.
- Nexus version, configuration snapshot, and topology.
- Load generator version/CPU/RAM.
- Raw results, summaries, logs, and dashboard snapshots.
- Request log window, server metrics, and backend telemetry.
- Whether stop conditions triggered.
- Conclusions, limitations, and reviewers.

Never store credentials or sensitive payloads in benchmark artifacts.

## 11. Controlling Risk During Load Runs

### 11.1. Safety Boundaries

- Run in staging/lab with resource quotas.
- Use dedicated test repositories, accounts, and namespaces.
- Use mock upstreams or authorized sources.
- Bound VUs, arrival rates, bandwidth, and upload sizes.
- Run smoke tests before load tests.
- Have an operator watching dashboards with authority to stop generators.
- Define stop conditions and test windows before starting.
- Never use data containing unauthorized secrets/licenses.

### 11.2. Impact Can Spill Outside Nexus

Proxy cold-cache load tests can hit public upstreams. Docker pulls consume bandwidth; upload tests can fill temporary disks, blob stores, or quotas. Database stress tests can affect shared systems.

Never run high-concurrency tests from a laptop or production runner without measuring the generator's and network's own capacity. An underpowered generator becomes the bottleneck and invalidates results.

### 11.3. Stopping and Recovery

1. Stop/ramp down the generator first.
2. Allow in-flight requests to finish or time out cleanly.
3. Confirm Nexus status/readiness/writability.
4. Check queues, database connections, blob store errors, and disk space.
5. Confirm caches/test artifacts do not impact shared systems.
6. Preserve evidence immediately while complete.
7. Clean up test datasets only after confirming tasks are no longer reading/writing them.
8. File an incident if unexpected impact occurred.

## 12. Hands-On Lab: Measuring Mixed Workload Load in a Nexus Lab

**Context:** A Nexus lab has Maven hosted/proxy/group, npm proxy, Docker hosted/proxy, and Raw hosted. The platform team wants to determine whether the system handles a CI restore burst of 50 concurrent workers, including hot/cold packages, Docker layer reuse, and a small amount of publishing.

### Execution

1. **Finalize goals:** write SLOs for metadata, package downloads, Docker pulls, uploads, error rate, and recovery.
2. **Inventory:** record version, nodes/topology, database, JVM, blob store, proxy/LB, network, repositories, and resource limits.
3. **Dataset:** prepare varied package sizes, versions, Docker images/layers, and URL lists; record counts/bytes/checksums.
4. **Warm/cold sets:** separate packages already in proxy cache from those only in the test upstream feed.
5. **Client mix:** prepare Maven/npm/NuGet/Docker/Raw clients per measured weights or a justified simulated profile.
6. **Generator check:** measure load generator CPU/RAM/network; verify it can generate target load without dropped iterations.
7. **Smoke:** run 2–5 VUs for 2 minutes; check auth, statuses, checksums, and response codes.
8. **Baseline:** run a read-only warm workload for 10 minutes; collect p50/p95/p99, RPS, bytes/s, and Nexus/backend metrics.
9. **Ramp load:** step 10 → 25 → 50 VUs across stages; hold 10–15 minutes at target level.
10. **Cold-cache:** run separately against test upstream; record cache hits/misses, remote latency, upstream errors, and retries.
11. **Docker reuse:** pull image groups sharing base layers and groups with unique layers; measure pull time and bytes.
12. **Mixed publish:** on the hosted lab, add a bounded number of small uploads; verify checksums after upload.
13. **Spike/soak:** run a brief spike then soak below SLO; execute only if the system is stable and no stop condition triggered.
14. **Analysis:** align client results, `request.log`, `nexus.log`, JVM, database, blob store, disk, and network on one timeline.
15. **Bottleneck:** pick one hypothesis, change one variable, and run an A/B comparison with identical dataset/scripts/cache state.
16. **Report:** state achieved load, SLOs, tail latency, error rates, headroom, limitations, and recommendations.
17. **Cleanup:** stop test tasks, clean up datasets per lab procedure, save results, and verify Nexus recovery.

### Acceptance Sheet

| Code | PASS Criterion | Evidence |
| --- | --- | --- |
| PERF-01 | Approved SLOs and stop conditions exist | Test plan |
| PERF-02 | Dataset has size distribution and checksums | Dataset manifest |
| PERF-03 | Warm-cache/cold-cache separated | Cache setup/evidence |
| PERF-04 | Mix by ecosystem defined | Client/workload matrix |
| PERF-05 | Generator has capacity with no unintended dropped load | Generator metrics |
| PERF-06 | Smoke test passed before load test | Smoke report |
| PERF-07 | p50/p95/p99, successful RPS, errors, and bytes/s measured | Raw test results |
| PERF-08 | Nexus request logs and system metrics collected | Monitoring snapshot |
| PERF-09 | Database/blob/network/host metrics collected | Backend telemetry |
| PERF-10 | Stop conditions enforced if thresholds reached | Stop log or test record |
| PERF-11 | Evidence-backed bottleneck analysis present | RCA/performance report |
| PERF-12 | A/B changed only primary variable and is reproducible | Script/config/dataset revision |
| PERF-13 | Nexus recovered and test dataset handled | Status checks/runbook |

**Self-check questions:** Why doesn't 2,000 RPS on GETting one small file represent Maven restores? Which components differ between cache hits and cache misses? How do closed VUs differ from arrival-rate models? Why measure p95/p99 instead of averages alone? Does request count equal component download count? How do you spot when the load generator is the bottleneck? Why measure blob store and database separately? When must a stress test be stopped? Why aren't Sonatype's sizing profiles a guaranteed RPS for every deployment?

Learners pass when they design and execute a realistic, safely bounded workload, collect client/Nexus/backend metrics, identify bottlenecks with evidence, and deliver capacity conclusions with explicit applicability conditions.

## 13. Official References

- [Sonatype — Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): XS–XL profiles, reference request throughput, CPU/I/O, memory, database, and storage.
- [Sonatype — Performance Data](https://help.sonatype.com/en/nexus-repository-performance-data.html): performance reports by specific features and tasks.
- [Sonatype — Logging](https://help.sonatype.com/en/logging.html): `nexus.log`, `request.log`, response status/bytes/time fields, and log management.
- [Sonatype — Status API](https://help.sonatype.com/en/status-api.html): read readiness and writability; limitations of health status checks.
- [Sonatype — Usage Metrics](https://help.sonatype.com/en/usage-metrics.html): request/component counting and metric update latency.
- [Sonatype — Usage Center](https://help.sonatype.com/en/usage-center.html): tracking usage and deployment scale.
- [Sonatype — Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html): thread pools and impacts of increasing concurrency.
- [Grafana k6 — Scenarios](https://grafana.com/docs/k6/latest/using-k6/scenarios/): VU models, arrival rates, and stages.
- [Grafana k6 — Thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/): pass/fail criteria by percentiles and error rates.
