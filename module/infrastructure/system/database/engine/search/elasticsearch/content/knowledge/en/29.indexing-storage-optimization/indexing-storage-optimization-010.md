# Load Testing with Elasticsearch Rally and Capacity Planning

Elasticsearch Rally (commonly shortened to Rally) is the dedicated benchmarking tool for Elasticsearch. Rally generates load following a repeatable scenario, sends data and queries on a schedule, collects performance metrics, and saves results from each run for comparison.

Rally helps answer two closely linked questions: how much realistic workload a given Elasticsearch configuration can handle, and how many resources are required to meet current demand plus projected growth. Benchmark results are only meaningful when data, mappings, queries, shard settings, replicas, hardware, and load generation reflect the target deployment environment.

This lesson places Rally within the indexing and storage optimization scope of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module. Examples use Elasticsearch and Rally; when applying to search workloads, include representative queries such as full-text, aggregations, pagination, or vector search if the application genuinely uses them.

## 1. What Does Rally Measure?

Rally describes benchmarks using these concepts:

| Concept | Meaning |
|---|---|
| Track | Describes the dataset, indexes/data streams, operations, and benchmark scenario |
| Challenge | A specific scenario within a track, such as ingesting the entire dataset or running mixed ingest and search |
| Operation | An Elasticsearch action such as bulk indexing, search, force merge, or fetching stats |
| Task | A scheduled operation specifying client count, warm-up, and rate limits |
| Car | An Elasticsearch configuration Rally uses when provisioning clusters itself |
| Race | A single benchmark execution against a specific track, challenge, car, and environment |
| Tournament | A comparison across races, often used to measure the impact of configuration or version changes |

A track can contain multiple operations and challenges. For example, an order system track might define bulk order writes, status search queries, ID-based detail lookups, and daily revenue aggregations. Challenges can run groups individually or combine them to simulate production load.

Rally can measure throughput, latency, service time, error rate, index size, segments, merges, refreshes, flushes, GC, and other resource metrics depending on the pipeline and enabled telemetry. As a result, a benchmark can expose a configuration that writes faster yet burns excessive CPU or degrades search latency.

## 2. Preparing the Benchmark Environment

### Install Rally on a dedicated load-generator machine

Rally is primarily developed and tested on Linux and macOS. Rally can benchmark an Elasticsearch cluster running on Windows, though Rally itself must run on a compatible Unix machine. When using Rally strictly as a load generator connecting to a remote cluster, no JDK is needed on the Rally host; a JDK is required when Rally launches Elasticsearch locally.

Installation prerequisites listed in Rally 2.13.0 documentation include Python 3.10 through 3.13 and pip. Git is needed for certain pipelines or track repositories; if using only the `benchmark-only` pipeline with a local track via `--track-path`, Git may not be required. The load generator should use an SSD because Rally reads the corpus from disk and multiple clients may read different chunks concurrently.

Rally can be installed inside a virtual environment:

~~~bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install esrally

esrally --version
esrally configure
~~~

`esrally configure` initializes Rally configuration and prompts for environment details. Configuration typically resides in the user's home directory under `~/.rally`. Preserve the configuration, Rally version, Python version, and environment details alongside benchmark outputs so later runs can be reproduced.

When benchmarking large clusters, a single load-driver host may lack CPU, network bandwidth, or corpus disk read speed. In that case, distribute load drivers via `--load-driver-hosts` and Rally daemons across multiple load-generator machines. Before adding clients, confirm the load generator itself is not saturated.

### Choose a safe test cluster

Benchmarks may create indexes, write data, delete indexes, refresh, and force merge according to operations defined in the track. Use a dedicated test cluster or staging environment with prepared data where writes and deletions are permitted. Never run an unverified track against production.

The benchmark account needs appropriate privileges for track operations. Use a dedicated account scoped to the needed indexes and permissions. If the cluster enforces TLS and authentication, verify certificates, endpoints, and credentials before running. Never put real passwords into documentation, source code, or shared logs; use a secret injection mechanism suited to your runtime environment.

Locate the Rally host close enough to the cluster so the network does not become an unexpected bottleneck. If production traffic passes through a load balancer or proxy, decide whether to benchmark the endpoint directly or via the production path. These two approaches answer different questions: pure Elasticsearch capacity versus capacity of the entire access path.

### Record the baseline before running

Before every race, record details that can alter results:

- Elasticsearch version, plugins, node configurations, and hardware types.
- Node counts by role and data tier.
- Primary shard count, replica count, routing, and shard allocation.
- Mappings, analyzers, ingest pipelines, dynamic mapping, and document size.
- `refresh_interval`, translog, merge, and related index settings.
- Heap, RAM, CPU, disk type, IOPS, storage bandwidth, and network.
- Concurrent search, ingest, snapshot, ILM, recovery, or background tasks running.
- Dataset, document count, insert/update/delete ratio, and ID collision rate.
- Service targets: throughput, p95/p99, error rate, and post-write visibility latency.

If you compare two configurations while changing shards, replicas, refresh interval, mappings, and hardware simultaneously, it becomes impossible to tell which change caused the difference. Change one factor per test round.

## 3. Selecting the Right Pipeline

Rally provides three primary pipelines:

| Pipeline | How It Works | Use Case |
|---|---|---|
| `from-distribution` | Downloads an Elasticsearch distribution, provisions a cluster, and runs the benchmark | Benchmarking official releases in a Rally-managed environment |
| `from-sources` | Builds Elasticsearch from a source revision, provisions, and benchmarks | Testing Elasticsearch source code changes or CI |
| `benchmark-only` | Connects to an already provisioned cluster and generates load against it | Benchmarking staging or operations-managed clusters |

To benchmark a distribution managed by Rally, run:

~~~bash
esrally race --distribution-version=8.x.y --track=geonames
~~~

Replace `8.x.y` with the exact version to test. Rally downloads the distribution, spins up a cluster per the selected pipeline, and executes the track. This is convenient for learning the tool or comparing releases in a reproducible environment.

To benchmark an existing cluster, use `benchmark-only`:

~~~bash
esrally race \
  --track=geonames \
  --pipeline=benchmark-only \
  --target-hosts=es01.example.net:9200,es02.example.net:9200
~~~

For clusters using HTTPS and basic authentication, pass client options:

~~~bash
esrally race \
  --track=geonames \
  --pipeline=benchmark-only \
  --target-hosts=es01.example.net:9243 \
  --client-options="use_ssl:true,verify_certs:true,basic_auth_user:'rally-user',basic_auth_password:'<SECRET>'"
~~~

This syntax is illustrative; substitute your environment's host, port, user, and secret. Never disable certificate verification in real environments just to make a benchmark connection succeed.

Because `benchmark-only` does not provision the cluster, Rally cannot automatically collect full host-level telemetry—such as CPU usage and disk I/O—the way self-provisioned pipelines do. Combine Rally outputs with Elasticsearch Monitoring, Node Stats, and OS metrics. Additionally, results are harder to reproduce unless the target cluster configuration is saved alongside the race.

## 4. Running Your First Race

Start by listing available tracks:

~~~bash
esrally list tracks
~~~

Then inspect details of a track and its challenges:

~~~bash
esrally info --track=geonames
~~~

This command shows the dataset description, document count, compressed/uncompressed sizes, and challenges supported by the track. Read this before running because a challenge can delete or create indexes, modify replicas, bulk index, refresh, force merge, and execute queries.

Run a race with a standard track:

~~~bash
esrally race \
  --track=geonames \
  --pipeline=benchmark-only \
  --target-hosts=es01.example.net:9200 \
  --user-tags="environment:staging"
~~~

`--user-tags` attaches run purpose to metadata—such as `environment:staging`, `change:refresh-interval-test`, or a ticket ID. Add tags to distinguish baseline, contender, and tested configurations.

After execution, Rally prints a summary report and stores metrics under a race ID. List recent races with:

~~~bash
esrally list races
~~~

Record the race ID together with configuration details. To compare two runs, use:

~~~bash
esrally compare \
  --baseline=<BASELINE_RACE_ID> \
  --contender=<CONTENDER_RACE_ID>
~~~

The compare report displays metric deltas between baseline and contender. Inspect throughput, latency, merges, refreshes, GC, index size, and error rate together. A change that increases throughput while pushing p99 past SLO or raising errors may still be unacceptable.

## 5. Building a Track Representative of Real Workloads

Standard tracks like `geonames` are useful for validating Rally and establishing a shared reference point. They cannot substitute for your application's actual workload. Real datasets differ in document size, field distribution, update ratio, mappings, pipelines, queries, and selectivity.

### Creating a track from an existing index or data stream

If you already have a cluster holding suitable test data, Rally can generate a basic track from an index:

~~~bash
esrally create-track \
  --track=orders \
  --target-hosts=127.0.0.1:9200 \
  --indices="orders,customers" \
  --output-path=./rally-tracks
~~~

For data streams, use `--data-streams` and specify the corresponding pattern. If the cluster requires TLS or authentication, add `--client-options`.

`create-track` extracts mappings, settings, and a document corpus to build the track. Run it against sanitized test data; never copy sensitive production data into shared benchmark corpora. After generating the track, verify the generated mapping files, document counts, corpus format, and operations.

Run the generated track using its directory path:

~~~bash
esrally race \
  --track-path=./rally-tracks/orders \
  --pipeline=benchmark-only \
  --target-hosts=es01.example.net:9200
~~~

### Track structure

Tracks are defined in JSON. A track usually contains:

- `indices`: indexes and mapping/settings files.
- `corpora`: document sources, counts, and data formats.
- `operations`: bulk, search, or other operations.
- `schedule`: client counts, warm-up, iterations/time periods, and execution schedule.
- `challenges`: named benchmark scenarios to choose from.

The example below illustrates operations and schedule; a complete track also needs corresponding corpus and index definitions:

~~~json
{
  "operations": [
    {
      "name": "bulk-orders",
      "operation-type": "bulk",
      "bulk-size": 1000
    },
    {
      "name": "search-paid-orders",
      "operation-type": "search",
      "body": {
        "query": {
          "term": {
            "status": "paid"
          }
        }
      }
    }
  ],
  "schedule": [
    {
      "parallel": {
        "tasks": [
          {
            "name": "index-orders",
            "operation": "bulk-orders",
            "clients": 4,
            "warmup-time-period": 60
          },
          {
            "name": "query-paid-orders",
            "operation": "search-paid-orders",
            "clients": 2,
            "warmup-iterations": 50,
            "iterations": 1000,
            "target-throughput": 50
          }
        ]
      }
    }
  ]
}
~~~

In this example, four clients run bulk indexing while two clients execute search queries during the same interval. The query task is capped at 50 requests/second across all clients in that task. The bulk operation runs as fast as the load generator and cluster allow because no target throughput is set. In a real track, tune corpus, client counts, warm-up, and durations to match the simulated load.

Rally supports sequential and parallel schedules. A challenge can run indexing before search, or run them concurrently to test CPU, disk, cache, and thread pool contention. If production both ingests and searches simultaneously, include a mixed challenge; indexing-only results will not reveal how the two workloads interact.

### Modeling bulks and queries

For bulk indexing, parameters to test include:

- `bulk-size`: number of documents per Bulk request.
- `clients`: number of concurrent clients.
- `ingest-percentage` or `ingest-doc-count`: portion of the corpus to ingest.
- `pipeline`: existing ingest pipeline to apply.
- `conflicts` and `conflict-probability`: simulate ID conflict operations when needed.
- `refresh`: Bulk API refresh behavior if the scenario specifically tests that option.

Do not pick `bulk-size` based solely on document count. Large documents, many fields, nested objects, or heavy pipelines can push payload bytes past healthy limits even when document count per batch looks modest. Test multiple batch sizes and track throughput, latency, heap, network, and 429s.

For search, model queries with realistic selectivity, hit counts, response sizes, and concurrency. When using aggregations, match representative cardinality and bucket counts. For vector search, benchmark queries must use matching vector dimensions, filters, `k`, `num_candidates`, and data distributions close to production.

### Controlling load generation

When `target-throughput` is omitted, Rally generally executes operations as fast as possible to measure maximum throughput. When specified, it sets the target rate across all clients in the task. For example, `target-throughput: 100` with four clients means the entire task targets 100 requests/second, averaging 25 requests/second per client.

Rally supports deterministic and Poisson schedules. Deterministic schedules produce steady, repeatable arrival intervals. Poisson schedules model more independent request arrival times, fitting workloads with random arrival patterns. Pick the schedule matching how requests actually arrive at the system.

Use warm-up to exclude startup effects from core measurements. For batch operations, time periods are often practical; for repeated queries, iteration counts are easier to control. Check how challenges terminate when running parallel tasks to avoid stopping one workload prematurely.

## 6. Reading Summary Reports and Metrics

Rally reports many metrics. Understand their units and definitions before using them for decisions.

| Metric | Meaning | How to Use |
|---|---|---|
| Throughput | Completed operations or documents per unit of time, depending on operation | Measures ingest or query capacity |
| Latency | Time from submitting a request until receiving the full response, including wait time before Elasticsearch serves it | Evaluates client-observed latency |
| Service time | Time from sending the request until receiving the response, excluding that wait time | Separates server serving time from queuing/wait time |
| Processing time | Request processing time plus Rally client-side overhead | Detects whether the load generator/client introduces overhead |
| Error rate | Percentage of error responses out of total responses | Flags failed or unacceptable benchmark runs |
| Store size | Index size per Index Stats, excluding translog | Estimates index footprint; verify primary/total scope before sizing |
| Translog size | Size of translogs | Tracks write overhead and flush state |
| Merge time/throttle | Cumulative merge duration and time merges were throttled | Detects segment merge pressure |
| Refresh/flush time | Cumulative time spent on refreshes and flushes | Evaluates cost of search visibility updates and durable commits |
| GC time/count | Duration and frequency of garbage collection | Detects heap or allocation pressure |
| Segment count/memory | Segment count and segment-related memory | Tracks overhead and post-ingest state |

### Distinguishing latency, service time, and processing time

In Rally, `latency` includes time a request waits before Elasticsearch can serve it. `service_time` excludes that wait time. `processing_time` additionally includes processing overhead inside Rally's load generator.

If latency rises while service time stays relatively steady, queuing or request scheduling may be contributing to delay. If processing time noticeably exceeds service time, inspect the load generator, CPU, corpus reading, network, and client count. Never collapse these three metrics into one generic "latency" concept.

### Understanding cumulative metrics

Metrics such as indexing time, merge time, refresh time, and flush time sum durations across multiple shards and threads. If multiple threads run concurrently for 10 minutes, cumulative processing time can exceed 10 minutes. Never interpret these figures as wall-clock duration of the benchmark.

Rally reports throughput per task; for bulk operations, throughput is typically documents/second. For search operations, throughput is typically operations/second. When comparing, check units and operation names so you never compare documents/s with requests/s.

### Accounting for overhead when collecting detailed results

Certain operations support `detailed-results`. Depending on the operation, this mode parses responses in greater detail and adds client-side overhead. Enable it when investigating per-item bulk errors or gathering extra metadata; for formal performance comparisons, keep the setting identical across runs and factor in that overhead.

When using `benchmark-only`, collect cluster and OS metrics over the same time window:

~~~http
GET /_cluster/health
GET /_nodes/stats/os,process,jvm,fs,thread_pool,indices
GET /_cat/allocation?v
GET /_cat/shards?v
GET /_cat/recovery?v
~~~

Cross-check CPU, heap, GC, filesystem cache, disk latency, disk throughput, network, queues, rejections, indexing pressure, merges, and shard distribution. A high throughput number alone does not prove the cluster still has headroom.

## 7. Repeatable Benchmarking Workflow

A practical workflow breaks down into these phases:

1. **Smoke test:** run a small track or short challenge to verify Rally connectivity, corpus readability, permissions, and target indexes.
2. **Baseline:** run a representative workload against the current cluster configuration. Record race ID, cluster info, and SLO targets.
3. **Warm-up:** let the JVM, caches, filesystem cache, and connection pools stabilize. Exclude warm-up samples from main metrics.
4. **Load ramp:** step up clients or target throughput to find the region where latency begins climbing steeply.
5. **Steady state:** hold the target evaluation load long enough to observe indexing, refreshes, merges, GC, and queries together.
6. **Soak test:** run an extended test to catch gradual growth in queues, disk, segments, translogs, heap, or errors over time.
7. **Cooldown:** stop sending load and observe queues, merges, refreshes, recovery, and disk space after data settles.
8. **Compare:** re-run the identical track and setup after each change; compare baseline against contender.
9. **Failure scenario:** if high availability is required, test capacity when losing a node or failure domain under a prepared test plan.

Repeat each measurement multiple times. Compare medians and dispersion rather than cherry-picking the best race. Keep corpus, mappings, track, challenge, Rally version, Elasticsearch version, client counts, and hardware identical when evaluating a single change.

Never run an overly short benchmark and extrapolate long-term capacity. Merges, refreshes, GC, cache warm-up, and background tasks shift behavior over time. A run with strong ingest numbers yet rapidly filling disks or growing merge backlogs may fail sustained workloads.

## 8. Capacity Planning from Rally Results

Capacity planning combines business demand, benchmark measurements, and operational limits. No single formula converts document counts into node counts; Rally supplies empirical data to calibrate the model.

### Step 1: Estimate business load

Gather daily and hourly figures:

- New documents per day and average source byte size.
- Rates of updates, deletes, retries, and ingest pipelines.
- Peak factor between peak hours and daily average.
- Search QPS by query type, concurrency, and response size.
- Proportion of simultaneous ingest and search.
- Retention, rollover, ILM, and time data stays in each tier.
- Monthly/quarterly data growth and anticipated traffic spikes.

Calculate average ingest rate:

~~~text
Q_average = documents_per_day / 86,400
Q_peak = Q_average × peak_factor
~~~

For example, a system receiving 50 million documents per day:

~~~text
Q_average = 50,000,000 / 86,400
          ≈ 579 documents/second
~~~

If peak hours run five times the average:

~~~text
Q_peak = 579 × 5
       ≈ 2,895 documents/second
~~~

This represents logical document load. If updates or retries occur, add the actual write operations the cluster must handle. Model search load separately by QPS and query mix, then validate it in a mixed challenge.

### Step 2: Determine SLO-compliant write capacity

Use Rally to step up load. At each level, record throughput, p95/p99, error rate, 429s, CPU, disk, heap/GC, merges, and queues.

Define `Q_slo` as the highest throughput of the tested cluster configuration that still satisfies service criteria, for example:

- p95/p99 stays within agreed thresholds.
- Error rate and rejections remain within acceptable bounds.
- Queues do not grow continuously across steady-state windows.
- CPU, heap, disk, and network retain headroom.
- Search latency still meets SLO while ingest runs concurrently.

Never use peak throughput right at saturation onset as normal operating capacity. Choose a target utilization `U` to reserve headroom for bursts, merges, recovery, and load fluctuations:

~~~text
Q_planned = Q_slo × U
~~~

`U` is a system design policy, not an Elasticsearch constant. For instance, choosing 0.7 for initial planning:

~~~text
Q_slo = 4,000 docs/s
U = 0.70

Q_planned = 4,000 × 0.70
          = 2,800 docs/s
~~~

If peak demand is 2,895 docs/s, this setup lacks sufficient headroom under that assumption. Optimize the workload or benchmark another configuration. Never assume adding one node scales throughput linearly; re-measure on the new topology.

### Step 3: Estimate primary and replica storage

Input size does not equal on-disk index size. Mappings, analyzers, inverted indexes, doc values, stored fields, compression, translogs, and segment merges affect the ratio. Derive the ratio from representative data after the index stabilizes.

Define:

~~~text
alpha = primary_store_size / source_payload_size

primary_storage =
    source_bytes_per_day × retention_days × alpha

all_shard_copies =
    primary_storage × (1 + replica_count)
~~~

Use `primaries.store.size_in_bytes` to estimate primary storage; use totals including replicas when sizing all cluster copies. Do not multiply by replicas twice if the input measurement already includes primaries and replicas.

For example, suppose a system ingests 200 GB of source data daily with 30-day retention. Benchmarks show primary store after stabilization equals 45% of source size, and the index has one replica:

~~~text
alpha = 0.45

primary_storage = 200 GB/day × 30 days × 0.45
                = 2,700 GB

all_shard_copies = 2,700 GB × (1 + 1)
                 = 5,400 GB
~~~

If internal policy caps filesystem utilization at 70%, minimum raw disk capacity by simple division is:

~~~text
disk_capacity = 5,400 GB / 0.70
              ≈ 7,715 GB
              ≈ 7.7 TB
~~~

70% here is an operational headroom example, not an Elasticsearch default watermark. The 7.7 TB figure is only a baseline estimate. Add space for translogs, segment merges, snapshot/restore staging if sharing the filesystem, growth, node disconnects, uneven shard distribution, and watermark limits. Snapshot repositories are usually designed and sized separately.

Do not divide total storage by node count and assume every node hits the same utilization. Verify shard allocation per data tier, replica placement, node capacity, and single-node loss scenarios. The node with the least free space is usually the first concern as the cluster approaches watermarks.

### Step 4: Estimate primary shard count

Shard count affects indexing/search parallelism, heap overhead, metadata, segments, and recovery duration. Elasticsearch can perform poorly with too many tiny shards; oversized shards also slow recovery and certain operations.

A general Elastic guideline targets shards around 10–50 GB and keeps document counts per shard under 200 million. This is a design starting point, not a rigid limit or substitute for benchmarking. Datasets, workloads, hardware, and recovery time objectives may justify different choices.

Preliminary estimate:

~~~text
primary_shard_count ≈
    ceil(primary_storage / target_primary_shard_size)
~~~

With 2.7 TB of primary storage and a target of roughly 30 GB per primary shard:

~~~text
2,700 GB / 30 GB ≈ 90 primary shards
~~~

Using daily indexes in the 30-day example, 90 primary shards corresponds to roughly 3 primary shards per daily index. Re-check per-shard sizes and document counts after benchmarking; actual distribution may be uneven.

Replicas are copies of primary shards. Adding replicas increases storage and write cost because every operation must replicate to copies, while potentially improving fault tolerance and search serving capacity. Replicas do not substitute for picking the right primary count. Test replica counts based on availability and search load requirements, then re-measure ingest throughput.

### Step 5: Estimate node count and failure headroom

Node count must simultaneously satisfy compute, disk, network, shard placement, and fault tolerance. Model it as:

~~~text
N_design = max(
    N_compute,
    N_storage,
    N_failure_domains,
    N_operational_minimum
)
~~~

Where:

- `N_compute`: nodes needed to meet throughput and query concurrency per topology benchmarks.
- `N_storage`: nodes needed to distribute shard copies within target disk utilization limits.
- `N_failure_domains`: nodes/failure domains needed to place primaries and replicas per fault-tolerance requirements.
- `N_operational_minimum`: minimum nodes required by the chosen cluster architecture and node roles.

To find `N_compute`, benchmark candidate topologies in turn and pick the smallest node count satisfying `Q_slo(n) × U >= Q_peak`. `Q_slo(n)` must come from measuring an `n`-node topology with the same workload and SLO—never by multiplying single-node throughput by node count. For `N_storage`, inspect actual shard copies allocated per node and confirm the hottest node stays within target disk usage even after factoring in node failure scenarios.

Evaluate losing one node or one failure domain. When fault tolerance is required, surviving capacity after an outage must handle peak load for the expected recovery window. The reliable way is benchmarking both healthy and degraded (node-lost) topologies in staging. Never divide throughput by node count to infer exact `N-1` capacity.

### Step 6: Check bottlenecks beyond CPU

A cluster with spare CPU can still be constrained by:

- **Disk throughput/latency:** indexing, translogs, merges, and recovery all generate I/O.
- **Filesystem cache:** search relies heavily on OS cache; over-allocating heap shrinks RAM left for caching.
- **Network:** bulk payloads, replication, search responses, snapshots, and recovery share bandwidth.
- **Heap and GC:** large mappings, many shards, fields, and aggregations elevate memory pressure.
- **Shard distribution:** a hot node or hot shard can saturate before other nodes.
- **Ingest pipelines:** heavy processors or external service calls throttle processing speed.
- **Concurrent search:** search contends with ingest for CPU, disk, and cache.

Use Rally to simulate mixed load and monitoring tools to watch all these limits together. Whenever changing shard counts, replicas, pipelines, or refresh policies, re-run the same track to measure the effect.

## 9. Combined Throughput and Storage Example

Suppose a system has these requirements:

| Input | Value |
|---|---:|
| Documents/day | 50 million |
| Peak factor | 5 |
| Source payload/day | 200 GB |
| Retention | 30 days |
| Measured primary store/source ratio | 0.45 |
| Replicas | 1 |
| Example disk utilization target | 70% |
| Search SLO | p95 below application-defined threshold |

From document count, peak ingest demand is roughly 2,895 docs/s. Rally benchmarks a three-data-node topology and measures 4,000 docs/s while p95/p99, error rate, and resource headroom remain within chosen bounds.

Using a 70% utilization target, planned sustainable throughput is 2,800 docs/s. Under this assumption, the three-node setup falls just short of the 2,895 docs/s peak demand. Operations can optimize mappings, pipelines, batching, shards, or test a different topology. After making changes, re-run both ingest-only and mixed workloads to verify.

From source payload and the primary store ratio, estimated primary storage is 2.7 TB. One replica brings total shard copies to roughly 5.4 TB. At a 70% disk utilization target, simple division yields about 7.7 TB of disk capacity before adding headroom for translogs, merges, node failures, and shard distribution.

Both results must be checked per node and per data tier. If one node receives more shards or larger shards than expected, the cluster can hit watermarks even while cluster-wide disk space looks free. If a node fails, remaining shards may relocate and generate additional disk/network load.

## 10. From Benchmarks to Operational Plans

Rally outputs should translate into testable decisions:

| Benchmark Result | Capacity Decision |
|---|---|
| Steady throughput below peak demand | Optimize or scale compute capacity; re-benchmark |
| p95/p99 climbs steeply as clients increase | Pinpoint saturation point; reserve headroom below it |
| Disk grows faster than forecast | Update expansion ratio, retention, and tier capacity |
| Merge throttling or disk latency climbs | Inspect storage, segment merges, refreshes, and indexing pressure |
| Search slows during concurrent ingest | Reduce resource contention or scale capacity for mixed workloads |
| Hot nodes or imbalanced shards | Audit routing, primary shard count, and allocation |
| N-1 topology fails peak demand | Add headroom or adjust availability/capacity targets |
| Small corpus looks good while full corpus degrades | Check caches, segments, cardinality, and longer run durations |

Schedule periodic benchmarks whenever changing Elasticsearch version, mappings, analyzers, ingest pipelines, shard counts, replicas, storage types, or application workloads. Archive race IDs, track revisions, corpus checksums, cluster configs, dashboard snapshots, and change notes. Together, these form a performance history for catching regressions and updating capacity plans.

## 11. Common Mistakes

- Using a standard track as sole proof of production readiness.
- Running Rally on the same machine as Elasticsearch and assuming measured CPU and disk reflect the cluster.
- Using an overly tiny corpus, unrealistic ID repetition, or omitting ingest pipelines.
- Benchmarking ingest alone without concurrent search even though production runs both.
- Comparing two races with different versions, mappings, shards, replicas, datasets, or refresh policies without noting the differences.
- Reading throughput while ignoring p95/p99, error rates, merge throttling, and disk metrics.
- Confusing latency with service time, or cumulative metrics with wall-clock time.
- Enabling detailed results on one race and disabling it on another before directly comparing them.
- Extrapolating node counts linearly without benchmarking the new topology.
- Using total cluster disk space while ignoring hot nodes, tier allocation, and node failure scenarios.
- Omitting translogs, merge headroom, retention, replicas, and snapshot storage.
- Running a single race and treating its result as final sizing.

## 12. Hands-On Checklist

- [ ] Install Rally on a separate Linux/macOS host and confirm the load generator has ample CPU, SSD, RAM, and network.
- [ ] Select the appropriate pipeline: Rally-managed cluster or pre-existing cluster.
- [ ] Prepare a test cluster and benchmark account with appropriate privileges.
- [ ] Select track/challenge and review operations that create, write, or delete indexes.
- [ ] Use representative datasets, mappings, pipelines, and queries; scrub sensitive data.
- [ ] Run a smoke test before ramping load.
- [ ] Record race ID, user tags, versions, track revision, and cluster configuration.
- [ ] Execute warm-up, load ramp, steady state, soak, and cooldown per test objectives.
- [ ] Collect throughput, latency, service time, error rate, disk, heap/GC, merges, and shard distribution.
- [ ] Run mixed workloads if production both ingests and searches.
- [ ] Repeat benchmarks and use `compare` to evaluate changes.
- [ ] Calculate primary storage, replica copies, disk headroom, shard counts, and failure capacity from measured data.
- [ ] Validate N-1 topology in staging before finalizing operational capacity.

## References

- [Rally Quickstart](https://esrally.readthedocs.io/en/stable/quickstart.html)
- [Rally Installation](https://esrally.readthedocs.io/en/stable/install.html)
- [Rally Pipelines](https://esrally.readthedocs.io/en/stable/pipelines.html)
- [Rally Command Line Reference](https://esrally.readthedocs.io/en/stable/command_line_reference.html)
- [Rally Track Reference](https://github.com/elastic/rally/blob/master/docs/track.rst)
- [Define Custom Workloads: Tracks](https://esrally.readthedocs.io/en/stable/adding_tracks.html)
- [Rally Metrics](https://esrally.readthedocs.io/en/stable/metrics.html)
- [Rally Summary Report](https://esrally.readthedocs.io/en/stable/summary_report.html)
- [Compare Results: Tournaments](https://esrally.readthedocs.io/en/stable/tournament.html)
- [Elastic: Size your Elasticsearch shards](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/size-shards)
