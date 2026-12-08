# Load Testing, Soak Testing, and Skewed Data Distributions

This lesson belongs to the **Testing** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches how to use Elasticsearch for indexing, full-text search, and document analytics—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search. It also covers shard administration, query optimization, security, backups, and Java or Spring Data Elasticsearch integration.

A valuable Elasticsearch performance test must simulate realistic data, write rates, query patterns, and user access patterns. Benchmarks run solely with uniform data and short bursts can produce flattering numbers while missing hot shards, oversized tenants, hot queries, prolonged merges, or memory degradation after hours of operation. This lesson develops a methodology for load testing, soak testing, and skewed data distributions, then uses node and shard metrics to explain root causes when the system slows down.

## Objectives

After this lesson, you will be able to:

- Distinguish load tests, stress tests, spike tests, capacity tests, and soak tests.
- Build representative workloads for indexing, search, aggregations, and mixed read/write traffic.
- Choose open-loop or closed-loop load models and understand their impact on latency.
- Design uniform, Zipf, hot-key, tenant-skew, and document-size distributions.
- Prepare repeatable environments, load generators, SLOs, and baselines.
- Use Elasticsearch Rally to run benchmarks by track/challenge.
- Monitor throughput, p50/p95/p99, error rates, queues, heap, disk, and shard metrics.
- Detect hot nodes, hot shards, routing skew, and query skew.
- Design soak tests long enough to surface cumulative degradation.
- Analyze results, isolate bottlenecks, and validate optimization changes.
- Produce benchmark reports comparable across runs.

## 1. Why does Elasticsearch need dedicated load testing?

### 1.1. Functional benchmarks do not reveal load capacity

A query returning the right documents in a few milliseconds for a single user does not prove the system can serve hundreds of concurrent requests. As load grows, components begin contending for resources:

- Search and indexing share CPU, heap, disk, and network.
- Every request can fan out across multiple shards.
- A single shard or node receiving most requests can become a bottleneck.
- Refreshes, segment merges, and replica recovery generate additional I/O.
- High-cardinality aggregations can spike heap usage and reduce time.
- Full queues lead to rejected requests and application-layer retries.
- GC, cache churn, or disk saturation can steadily push latency upward.

Therefore, load testing must observe both application responses and Elasticsearch internal state.

### 1.2. Performance is a property of the workload

There is no single QPS number independent of workload. 2,000 queries per second may be lightweight if each query filters a single `keyword` field across a few shards, yet very heavy if each query executes nested aggregations across many shards and returns large bucket counts.

Whenever reporting a benchmark, always document:

- Document count and total data volume.
- Mappings, analyzers, shard/replica counts, and index settings.
- Document distribution across tenants, keys, and time.
- Mix ratios of indexing, updates, deletes, search, and aggregations.
- Bulk size, page size, concurrency, and arrival rate.
- Cache state, refresh interval, and warm-up duration.
- Hardware, Elasticsearch version, JVM, and topology.
- Latency, throughput, and error-rate targets.

Never compare two runs when any of these conditions differ without explicitly noting the difference.

## 2. Types of performance tests

| Test type | Purpose | Load pattern | What to observe |
|---|---|---|---|
| Load test | Evaluate behavior at expected traffic | Ramp to target load | SLOs, throughput, queues, and errors |
| Stress test | Find limits or breaking points | Push beyond expected load | Saturation, 429s, timeouts, recovery |
| Spike test | Evaluate response to sudden bursts | Rapidly raise then drop load | Queue buildup, autoscaling, recovery |
| Soak test | Detect degradation over time | Hold steady load for extended duration | Heap, GC, segments, disk, lag |
| Capacity test | Determine maximum load meeting SLOs | Test multiple load levels and configs | Peak throughput with compliant latency |
| Scalability test | Measure efficiency when adding resources | Scale nodes/CPU/RAM or shards together | Throughput gain relative to added resources |

A system can pass a 15-minute load test and fail after 8 hours due to segment merge backlogs, disk growth, cache churn, or consumer lag. Soak tests provide the time-horizon perspective that short benchmarks cannot replace.

## 3. Defining SLOs and stop criteria

### 3.1. Translating business requirements into measurable metrics

For example, a search service might target:

| Metric | Illustrative target |
|---|---:|
| Search latency p95 | ≤ 150 ms |
| Search latency p99 | ≤ 400 ms |
| Indexing visibility lag p95 | ≤ 5 s |
| Search throughput | ≥ 1,500 requests/s |
| Bulk ingestion | ≥ 30,000 documents/s |
| HTTP 429 and 5xx | < 0.1% |
| Mapping/schema errors | 0 |
| Cluster health | Never red in steady state |

These numbers are illustrative. Actual SLOs must derive from user experience, system SLAs, and resource budgets.

### 3.2. Measuring latency by percentile

Never rely solely on mean latency. If 99 requests take 20 ms and one request takes 5 seconds, the average may look low while users feel severe degradation.

- p50: latency at the midpoint of the distribution.
- p95: 95% of requests complete at or below this value.
- p99: captures tail latency and rarer slow requests.
- max: useful for spotting outliers, though highly sensitive to sample count.

Report percentiles per operation class: term lookup, full-text search, aggregations, bulk indexing, updates, and deletes. Never lump everything into one number when request types have vastly different costs.

### 3.3. Throughput must be paired with errors

Throughput is the number of operations completed per unit time. Distinguish:

- Offered load: requests the load generator attempts to send.
- Accepted load: requests accepted by the server.
- Successful throughput: operations that succeed.
- Completed throughput: operations that finish, including errors.

If the system rapidly returns `429`, completed throughput may rise while successful throughput falls. Never declare a benchmark successful based solely on requests per second.

### 3.4. Stop criteria

Define stop conditions before starting a run:

- Error rate or 429 rate exceeds threshold over a sustained window.
- p99 breaches SLO across multiple measurement windows.
- Heap/GC or disk pressure approaches operational limits.
- Cluster turns `red` or shards go offline.
- Queues continue growing without draining.
- Load generator or network becomes the bottleneck.
- Test traffic impacts shared infrastructure beyond approved boundaries.

A stress test needs explicit limits and a runbook to halt traffic. Never attempt to prove a breaking point by damaging production environments.

## 4. Load generation models: open-loop vs. closed-loop

### 4.1. Closed-loop

In a closed-loop model, a client sends a request, waits for the response, and then sends the next request. Concurrency stays roughly constant.

Advantages:

- Easily simulates clients with think time between requests.
- Simple to control concurrency.
- Easy to set up in basic benchmarks.

Limitations: when the server slows down, clients automatically slow their send rate. The system may be overloaded while the benchmark fails to sustain the intended offered load. This masks queueing and introduces coordinated omission.

### 4.2. Open-loop

In an open-loop model, the load generator sends requests on a predetermined schedule or arrival rate without waiting for prior requests to finish before dispatching the next.

Advantages:

- Simulates an arrival rate independent of response time.
- Exposes queue buildup when the server falls behind.
- Matches systems receiving continuous event or user traffic.

Limitations:

- Can build huge client-side backlogs if queues are unbounded.
- Requires sufficient load-generator capacity.
- Requires recording delayed or dropped iterations if the generator falls behind.

Choose the model matching real behavior. If users issue queries after reading results, closed-loop can represent part of the workload. If an event stream arrives continuously from many producers, open-loop is usually more accurate.

### 4.3. Coordinated omission

If a client measures latency only after dispatching a new request, intervals where the server stalled may go unrecorded because the client stopped sending. When the server recovers, the benchmark may report far lower latencies than users actually experienced.

To reduce bias:

- Record scheduled arrival time and actual send time.
- Measure latency from when the request was scheduled to be sent, where supported by the tool.
- Use an arrival-rate executor or open-loop model when appropriate.
- Monitor generator queues and missed iterations.
- Do not allow clients to silently throttle load without logging it.

## 5. Designing a representative workload

### 5.1. Splitting workloads into operation classes

Example search platform for a catalog and orders:

| Operation | Illustrative share | Characteristics |
|---|---:|---|
| Exact lookup by ID | 20% | GET or `term` query |
| Full-text search | 35% | `match`/`multi_match`, filters |
| Filter and sort | 20% | Range, `keyword`, date sort |
| Aggregation | 10% | `terms`, `date_histogram`, metrics |
| Bulk indexing | 10% | Continuous document batches |
| Update/delete | 5% | Status updates, deletions |

Ratios must reflect production traffic. You can define multiple profiles: search-heavy, ingest-heavy, balanced, and reporting-heavy.

### 5.2. Creating diverse queries

Do not repeat a single query across an entire benchmark if production issues diverse queries. Vary:

- Query terms and string lengths.
- Filter selectivity: very narrow, medium, and broad.
- Time windows: one hour, one day, multiple months.
- Result counts and page sizes.
- Sort fields and sort directions.
- Aggregation cardinalities and bucket counts.
- Tenant IDs and categories.
- Query cache hit/miss ratios.
- Queries targeting recent vs. historical data.

Repeating identical queries leverages caches far more heavily than real workloads. Benchmark both hot-cache and cold/warm-cache scenarios as needed.

### 5.3. Mixing indexing and search

In production, indexing and search typically run concurrently. Running each in isolation helps find raw ceilings, but it fails to represent resource contention.

A mixed profile might look like:

- 65% search requests.
- 25% bulk indexing.
- 5% updates/deletes.
- 5% aggregations/reporting.

These percentages are examples only. Keep the same profile fixed when comparing configurations so results remain valid.

## 6. Data design: scale and diversity

### 6.1. Corpora must resemble production

A tiny corpus fits easily into the filesystem cache and hides disk/merge pressure. A corpus with only a few keyword values makes aggregations behave completely differently from high-cardinality data.

Characterize the corpus by:

- Total document count.
- Total source size.
- Field count and mapping complexity.
- Nested objects per document.
- Text length and token distributions.
- Cardinality of `keyword` fields.
- Timestamp distribution.
- Ratio of new vs. older documents.
- Ratio of inserts, updates, and deletes.
- Mix of large and small documents.

When testing scale, generate datasets large enough to represent the workload's working set rather than picking arbitrary round document counts.

### 6.2. Heterogeneous document sizes

A 1 KB document payload and a 200 KB payload produce very different serialization, network, indexing, and storage costs. A corpus containing only small documents can overestimate throughput when production carries large metadata blobs or nested arrays.

Build size buckets matching production distributions, for example:

| Bucket | Illustrative share | Source size |
|---|---:|---:|
| Small | 70% | 1–4 KB |
| Medium | 25% | 4–32 KB |
| Large | 5% | 32–256 KB |

Track bytes/s and documents/s simultaneously. High document throughput does not necessarily imply high byte bandwidth or indexing work.

## 7. What is a skewed data distribution?

A skewed data distribution occurs when document counts, document sizes, or access frequencies are unevenly distributed across keys, tenants, shards, or time intervals.

Skew can exist at multiple layers:

1. **Volume skew:** some tenants or keys hold far more documents than others.
2. **Access skew:** some documents, tenants, or queries are accessed much more frequently.
3. **Routing skew:** custom routing sends disproportionate documents to the same shard.
4. **Temporal skew:** most writes hit the newest index or shard.
5. **Size skew:** a few documents are much larger than the rest.
6. **Query skew:** a subset of expensive queries consumes most CPU/search time.
7. **Shard/node skew:** document counts, disk usage, or activity differ across shards/nodes.

A dataset with uniform document counts can still exhibit access skew if 10% of documents receive 90% of requests. Conversely, volume skew does not always create hot shards if routing and workloads spread evenly.

## 8. Distributions to test

### 8.1. Uniform distribution

Every key has roughly equal selection probability. This serves as a useful baseline for aggregate ceilings, though it rarely represents production.

### 8.2. Zipf distribution

Zipf produces a few very popular keys and many rare keys. Ranking keys by frequency, the probability of choosing rank `k` is inversely proportional to `k` raised to `s`:

```text
P(key_rank = k) = (1 / k^s) / H(N, s)
```

where `N` is the number of keys, `s` controls skewness, and `H` is the normalizing sum. Larger `s` concentrates more requests onto the top keys.

No single value of `s` fits every system. Derive histograms from production or test multiple skew levels to measure sensitivity.

### 8.3. Hot-key distribution

One or a few keys receive the bulk of traffic—for instance, an anchor tenant, a viral product, or an order read repeatedly by multiple services.

Hot-key tests help detect (especially with GET by ID or custom routing mapping a key to a fixed shard):

- One shard receiving disproportionately many requests.
- One routing key overloading a primary shard.
- One document undergoing continuous updates.
- Application-level locking or version conflicts.
- High cache hit rates masking cold-query cost.

### 8.4. Tenant skew

For example, the largest 1% of tenants hold 50% of documents or requests, while the remainder share the rest. Multi-tenant systems must test large, small, and newly onboarded tenants.

Questions to answer:

- How much storage can one tenant occupy?
- Does tenant-based routing concentrate data into too few shards?
- Do large-tenant queries use larger page sizes or heavier aggregations?
- Does a hot tenant degrade latency for other tenants?
- Do rate limits and quotas work properly?

### 8.5. Temporal skew

For logs, events, or time-series data, recent data receives most write traffic. If all producers write to the current write index, its primary shards can run much hotter than read-only historical indices.

Testing should cover rollovers, new indices, ingest bursts, and queries across historical data.

## 9. Skew and shard routing

### 9.1. Default routing

Without custom routing, Elasticsearch hashes the document ID to select the target shard in an index. With well-distributed IDs, documents typically spread fairly evenly.

### 9.2. Custom routing

Applications can pass a routing key to co-locate related documents on the same shard—such as routing by tenant ID. This reduces the number of shards queried when searching a single tenant's data.

However, if one tenant dominates traffic or volume, the shard assigned that tenant's routing key can become a hot shard. Many small tenants alongside one giant tenant do not always fit the same routing strategy.

Example indexing a document with routing:

```http
PUT /products/_doc/P-1001?routing=tenant-42
{
  "tenantId": "tenant-42",
  "productId": "P-1001",
  "name": "Mechanical Keyboard"
}
```

Querying with the same routing key:

```http
GET /products/_search?routing=tenant-42
{
  "query": {
    "term": {
      "tenantId": "tenant-42"
    }
  }
}
```

When using custom routing, pass the matching routing value on get, update, delete, and targeted searches. Wrong routing can cause documents not to be found even though they exist.

### 9.3. One hot shard degrades the whole index

When searches fan out across shards, the coordinating node waits for responses from all required shards to assemble results. One slow shard stretches the latency of the entire request.

When routing searches to a single shard, requests avoid fan-out, yet if that shard holds a hot tenant, that shard itself can saturate. Routing optimization is a trade-off between fan-out and load distribution.

Searches without routing normally fan out to relevant shards, and Elasticsearch can choose among shard copies to distribute search load. Thus, access skew creates pronounced hot shards primarily when access/routing patterns concentrate onto one shard or when one shard holds heavier data or query cost than others; a hot query alone does not automatically imply a hot shard.

### 9.4. Do not fix skew by blindly adding shards

Adding primary shards can raise parallel indexing capacity on new indices, but it also increases cluster state overhead, heap, file handles, search fan-out, and merges. The primary shard count of an existing index cannot be changed directly via settings updates; you must design a new index and reindex, or use split when eligible.

Before changing shard counts, determine whether the bottleneck stems from shard count, routing, node hardware, query shape, or write concurrency.

## 10. Preparing the test environment

### 10.1. Isolating environments

Prefer a dedicated benchmark cluster matching production sizing. If using staging:

- Never run destructive benchmarks on indices used by other teams.
- Use uniquely prefixed indices and aliases.
- Cap resources and run durations.
- Notify operators in advance.
- Have a plan to halt load and clean up test data.
- Never use sensitive personal data without authorization.

Some benchmark tracks delete and recreate indices automatically. Read the challenge definition before running, especially for custom tracks.

### 10.2. Keeping configurations consistent

Record:

- Elasticsearch version and plugins.
- Node counts by role and data tier.
- CPU, RAM, heap, disk type/IOPS, and network.
- Primary and replica shard counts.
- Mappings, analyzers, and index templates.
- Refresh interval, replica count, and translog settings.
- JVM, GC, and OS details.
- Security/TLS and load balancer path.
- Client version and connection pool settings.

When changing a variable, document that exact variable. Avoid changing shard count, refresh interval, heap, and bulk size simultaneously, or you will not know which factor drove the result.

### 10.3. Verifying the load generator

The load generator can saturate before Elasticsearch does. Monitor CPU, memory, network, sockets, connection pools, and scheduler delays on the load-driver machine.

If the generator shows only 30% CPU while missed iterations climb, check arrival-rate configuration, client timeouts, and connection limits. Large clusters may require multiple load-driver hosts.

## 11. Using Elasticsearch Rally

### 11.1. What is Rally?

Elasticsearch Rally is a dedicated benchmarking tool. Rally uses:

- **Track:** describes the corpus, index/data stream, operations, and workloads.
- **Challenge:** execution schedule for the track's tasks.
- **Car:** Elasticsearch configuration under benchmark.
- **Race:** a single benchmark execution with metadata and metrics.
- **Telemetry:** extra metrics collected during the run.

Tracks can be pulled from built-in repositories or defined in JSON files. Custom tracks fit when you must model your system's exact mappings, data, queries, and skew.

### 11.2. Running a custom track against a benchmark cluster

Suppose `tracks/catalog-skew` holds the track JSON, mappings, and data:

```bash
esrally race   --track-path=./tracks/catalog-skew   --challenge=mixed-read-write   --user-tags="scenario:zipf-hot-tenant,build:baseline"
```

The challenge name must exist inside the track. Inspect the track before running:

```bash
esrally info --track-path=./tracks/catalog-skew
```

To benchmark a remote cluster, use the `benchmark-only` pipeline and specify target hosts:

```bash
esrally race   --track-path=./tracks/catalog-skew   --challenge=mixed-read-write   --pipeline=benchmark-only   --target-hosts=es-data-01:9200,es-data-02:9200   --client-options="use_ssl:true,verify_certs:true,ca_certs:'/path/to/ca.pem'"   --user-tags="scenario:zipf-hot-tenant,build:baseline"
```

For authenticated clusters, configure an API key or credentials via client options and protected secrets. Never disable TLS verification to bypass certificate errors. Check option syntax for your Rally version.

### 11.3. Custom tracks for skew

A custom track can define:

- Bulk operations loading a corpus with tenant distributions.
- Search operations drawing query parameters from a Zipf parameter source.
- Update operations targeting hot keys.
- Aggregation operations on high-cardinality fields.
- Task mixes with client counts and warm-up/measurement durations.
- Separate uniform baseline and skewed challenges.

Generate data ahead of time or from parameter sources with fixed seeds. If every run draws a different distribution, comparing two configurations becomes unreliable.

### 11.4. Reading Rally results

After each race, archive:

- Rally version, track revision, challenge, car, and Elasticsearch version.
- User tags describing the configuration.
- Per-task throughput and latency percentiles.
- Error rates.
- Indexing, merge/refresh, and query metrics.
- Node and JVM telemetry.

You can list races and compare runs using Rally's built-in comparison commands. Always preserve track revision and corpus version for reproducibility.

## 12. Building a load test plan

A typical plan runs in sequence:

1. **Sanity:** light load verifying data and queries are correct.
2. **Warm-up:** run the workload to warm the JVM, filesystem cache, and query paths.
3. **Baseline:** measure low load and standard configuration.
4. **Ramp-up:** increase arrival rate or concurrency in steps.
5. **Steady state:** hold target load long enough for percentiles to stabilize.
6. **Stress:** push past target load up to defined stop criteria.
7. **Recovery:** drop load back to normal and watch queues drain.
8. **Soak:** hold representative load for an extended period.
9. **Skew scenarios:** repeat the workload with skewed distributions.
10. **Compare:** compare each scenario against the baseline.

Not every test needs every phase. Split tests according to the specific question you want to answer so results stay easy to interpret.

### 12.1. Ramp-up

Example search load ramp-up:

| Phase | Offered load | Duration |
|---|---:|---:|
| Warm-up | 100 req/s | 5 minutes |
| Step 1 | 300 req/s | 5 minutes |
| Step 2 | 600 req/s | 5 minutes |
| Step 3 | 900 req/s | 10 minutes |
| Step 4 | 1,200 req/s | 15 minutes |
| Step 5 | 1,500 req/s | 20 minutes |

This is only an example schedule. Each step must last long enough to observe p95/p99, queues, and GC; if load has not stabilized, do not draw conclusions from that step's metrics.

### 12.2. Steady state

During steady state, hold the workload constant. Do not alter shard counts, refresh intervals, or replica counts mid-run. Record metrics over fixed windows, such as 1-minute intervals, to correlate components.

### 12.3. Recovery

When load drops, observe:

- Do thread pool queues drop back near 0?
- Do rejected counters stop rising?
- Does the bulk backlog drain completely?
- Does JVM heap return to a stable band after GC?
- Do merge backlogs and disk I/O subside?
- Do p95/p99 return to baseline?

A cluster that continues answering requests after load drops while queues fail to drain may still be carrying a lingering backlog.

## 13. Designing soak tests

### 13.1. What do soak tests check?

Soak tests hold a near-production workload long enough to uncover cumulative issues:

- Steadily climbing heap or lengthening GC pauses.
- Growing segment counts and merge backlogs.
- Disk utilization rising faster than expected.
- Request cache or fielddata cache churn.
- Periodically growing thread pool queues.
- Steadily increasing bulk consumer lag.
- Spikes triggered by index rollovers or lifecycle jobs.
- Memory leaks in clients, ingest pipelines, or plugins.
- Retry storms following transient errors.

Soak tests should span relevant operational cycles such as rollovers, snapshots, merges, backups, or peak traffic hours. A 6–24 hour duration can be a starting point for extended lab runs, though actual workloads and operational cycles dictate the required length.

### 13.2. Choosing soak load

Do not default to peak stress load for soak testing. Pick a representative steady production load or an agreed sustained-high level. Preserve realistic read/write ratios, query distributions, document sizes, and tenant skew.

### 13.3. Tracking trends, not just snapshots

Capture metrics at the beginning, middle, and end—or better, continuously at fixed intervals. Compare:

- Heap after GC over time.
- GC count and GC pause time.
- Segment count and merge time.
- Disk usage and translog size.
- Search/indexing queues.
- Rejected requests.
- p95/p99 and throughput.
- Consumer lag and indexing delay.

Periodic oscillations are not necessarily bugs. What matters is an unrecovered upward trend or a baseline worsening cycle after cycle.

### 13.4. Ending the soak test and recovery

After stopping load, keep observing for a cooldown window. Record how long queues take to drain, merge backlogs to clear, and latency to return to normal. A soak test is incomplete if you merely stop the load generator and declare success.

## 14. Skewed data scenarios

### 14.1. Scenario matrix

Create multiple profiles holding total document count and total offered load constant:

| Scenario | Volume distribution | Access distribution | Routing |
|---|---|---|---|
| U: Uniform | Even | Even | Default ID |
| Z: Zipf | Even | Zipf | Default ID |
| H: Hot tenant | One giant tenant | Concentrated on that tenant | Tenant routing |
| R: Routing skew | Even | Even | Many keys share one routing value |
| T: Temporal | Writes to newest index | Concentrated on recent data | Time-based index |
| S: Size skew | Many small docs, few huge docs | Mixed | Default ID |

Separate volume skew from access skew to isolate causes. Changing both data and query mix simultaneously obscures which factor slowed the cluster.

### 14.2. Tenant skew example

Suppose there are 10,000 tenants:

- 9,000 small tenants with 100 documents each.
- 900 medium tenants with 2,000 documents each.
- 100 large tenants with 100,000 documents each.

Total document volume is dominated by the large tenant tier. Next, apply a separate access distribution where a handful of tenants generate most search traffic.

This example helps probe system limits. In practice, pull histograms from production or anonymized data to avoid unrealistic proportions.

### 14.3. Generating a Zipf query mix

Given `N` keys and parameter `s`, sample keys from a Zipf distribution. Fix the seed per run for repeatability. Log actual key frequencies in the workload to confirm the generator produces the intended skew.

Do not record only generator configuration; measure the actual histogram of dispatched keys. If the generator is throttled or queries fail before sending, observed request distributions can diverge from intended ones.

### 14.4. Hot document updates

Another scenario has multiple workers repeatedly updating the same small set of documents. This tests:

- Version conflicts.
- Update API throughput.
- Primary shard concentration.
- Bulk item failures and retries.
- CPU and queues on nodes holding those shards.

Use idempotent operations or version checks so retries never corrupt business state.

## 15. Detecting hot nodes and hot shards

### 15.1. Node-level inspection

Use CAT Nodes to inspect CPU, heap, disk, and node roles:

```http
GET /_cat/nodes?v&s=name&h=name,role,heap.percent,ram.percent,cpu,load_1m,disk.used_percent
```

Compare across multiple timestamps. High CPU on a node in a single snapshot may just be a brief spike; a node consistently hotter than peers throughout steady state warrants investigation.

### 15.2. Inspecting shard allocation

```http
GET /_cat/allocation?v&s=node&h=node,shards,disk.percent,disk.indices,disk.used
```

```http
GET /_cat/shards/products?v&s=node,index,shard
```

Do not count shards alone. Shards differ in size and workload. A node with fewer shards can still run hot if it holds write-heavy shards or shards with huge documents.

### 15.3. Inspecting thread pools

```http
GET /_cat/thread_pool/search,write?v=true&s=node_name,name&h=node_name,name,active,queue,rejected,completed
```

`queue` shows tasks currently waiting at snapshot time; `rejected` and `completed` are cumulative counters since node startup. When comparing intervals, take two snapshots and compute deltas for cumulative counters. Continuously growing queues indicate the node cannot keep up with arrival rates.

### 15.4. Inspecting node stats

```http
GET /_nodes/stats/indices,thread_pool,jvm,fs,indexing_pressure?human
```

Metrics to watch:

- Indexing total/time, delete total/time.
- Search query/fetch total/time.
- Merge current/time/throttled time.
- Refresh total/time.
- JVM heap used/max and GC.
- Filesystem available bytes.
- Indexing pressure bytes/rejections.
- Thread pool active, queue, and rejected.

### 15.5. Inspecting shard-level stats

```http
GET /_stats/indexing,search,merge,refresh,segments?level=shards&human
```

Shard-level stats pinpoint which shard has abnormally high indexing/search time or document count. Cumulative counters should be compared by delta over a time window, bearing in mind shard relocations or node restarts alter the baseline.

### 15.6. Hot threads and allocation explain

When a node exhibits high CPU or backed-up queues, inspect hot threads:

```http
GET /_nodes/hot_threads?threads=5&interval=500ms&snapshots=5
```

If shards are not distributed as expected, use allocation explain to find why:

```http
POST /_cluster/allocation/explain
{
  "index": "products",
  "shard": 2,
  "primary": true
}
```

Allocation explain clarifies current shard placement decisions. It does not identify which queries are causing load; combine it with node/shard stats and workload metrics.

## 16. Root-cause analysis of skew

### 16.1. Hardware skew

Nodes in the same data tier should have uniform hardware. Differences in CPU, RAM, heap, disk throughput, or network can turn one node into a bottleneck even when shard counts are balanced.

Check:

- CPU cores and CPU throttling.
- Heap size and GC.
- Disk latency, IOPS, and throughput.
- Network bandwidth.
- Swap and memory pressure.
- Other processes running on the same host.
- Node roles and assigned workloads.

### 16.2. Shard distribution skew

Common causes:

- Too few primary shards relative to write concurrency and node count.
- Custom routing concentrating data onto a single shard.
- A write-heavy index having shards clustered on a subset of nodes.
- Uneven shard sizes.
- Rollover creating a new index with concentrated write load.
- Disk watermarks or allocation rules restricting eligible nodes.

Elasticsearch balances shards automatically, yet it cannot split a single hot shard across multiple shards on its own. Design shard counts, replicas, and routing thoughtfully upfront.

### 16.3. Query skew

Certain queries are far costlier than others:

- Broad wildcard/prefix queries.
- High-cardinality aggregations.
- Nested queries across many nested documents.
- Sorts on unoptimized fields.
- Script queries or runtime fields.
- Deep pagination.
- Queries fanning out across many indices/shards.

Log query classes and parameter distributions rather than measuring only aggregate search latency.

### 16.4. Indexing skew

Some shards receive more writes due to routing, tenant size, or hot indices. Inspect indexing total/time per shard and node, bulk sizes, replica writes, refreshes, merges, and indexing pressure.

Increasing bulk size reduces overhead up to a point; overly large bulks elevate memory, latency, and rejection risk. Find the sweet spot via benchmarking rather than guessing.

## 17. Factors influencing benchmark results

### 17.1. Refresh interval

Refresh makes new documents visible to search. Frequent refreshes incur overhead and can slow indexing. For ingest-heavy workloads, test longer refresh intervals if visibility lag is acceptable.

Never disable refresh and report search freshness as production-equivalent. If a benchmark measures read-after-write, keep refresh conditions aligned with real requirements.

### 17.2. Replica count

Replicas boost search capacity and availability, yet every write must be applied to replicas too. Benchmarking with zero replicas increases indexing throughput but misrepresents production configurations.

If you lower replicas for an initial bulk load, state it clearly and restore the count before measuring steady-state workloads. Never use single-node/zero-replica numbers to predict production cluster capacity.

### 17.3. Bulk size and concurrency

Test multiple bulk sizes and client counts. Measure documents/s, bytes/s, per-bulk latency, 429s, and memory. Optimal bulk size depends on document size, pipelines, shard count, and network.

### 17.4. Cache state

Run separately:

- Cold start / cold filesystem cache if measuring post-restart behavior.
- Warm cache after stabilization.
- Repeated-query workloads to measure cache benefit.
- Diverse-query workloads to minimize cache hits.

Never clear caches before every individual request. That creates an artificial workload that behaves differently from production.

### 17.5. Force merge

Force merge is resource-intensive. During continuous ingestion benchmarks, do not interleave force merges unless production actually runs them. For read-only index tests after bulk load, run force merge as a distinct phase and report it separately.

## 18. Backpressure and overload behavior

A healthy system is not only fast under low load; it also rejects or throttles gracefully under overload.

Monitor:

- HTTP 429 and rejected executions.
- Bulk item failures.
- Queue length and queue growth rate.
- Client retry rates.
- In-flight requests.
- Timeouts and connection resets.
- Consumer lag if an ingest pipeline exists.
- Recovery time once load subsides.

Retries without backoff trigger retry storms and worsen overload. Clients should use exponential backoff with jitter, cap retries, and preserve idempotency keys/document IDs.

If Elasticsearch returns persistent 429s, reduce client concurrency or send rate before adding hardware. Increase thread pools or indexing pressure limits only after identifying root causes and assessing risks.

## 19. Analyzing and comparing results

### 19.1. Comparing baseline vs. contender

Every configuration change should test a clear hypothesis:

- Adding primary shards to distribute indexing load.
- Adjusting routing to reduce search fan-out.
- Lengthening refresh interval to improve indexing throughput.
- Trimming aggregation buckets to save heap.
- Separating search and indexing clusters under sustained contention.

Run baseline and contender with the exact same corpus, track, seed, load profile, warm-up, duration, and cluster hardware. Repeat runs multiple times if variance is noticeable.

### 19.2. Sample results table

| Scenario | Throughput | p95 | p99 | 429 | Hottest node |
|---|---:|---:|---:|---:|---|
| Uniform | 1,500 req/s | 90 ms | 180 ms | 0 | data-02 |
| Zipf | 1,500 req/s | 145 ms | 520 ms | 0.2% | data-03 |
| Hot tenant routing | 1,200 req/s | 260 ms | 1,100 ms | 1.8% | data-03 |
| After routing redesign | 1,480 req/s | 105 ms | 240 ms | 0.05% | data-01 |

This is illustrative data for report formatting, not measurements from a live cluster.

### 19.3. Finding the saturation point

Plot offered load on the X-axis and successful throughput/latency on the Y-axis. Before saturation, throughput scales nearly linearly with offered load. Past saturation, throughput plateaus while latency, queues, and errors climb steeply.

A safe operating point sits below saturation with headroom for bursts, recovery, and traffic growth.

### 19.4. Distinguishing correlation from causation

CPU rising alongside p99 does not prove CPU is the sole cause. Cross-check:

- Which node has high CPU?
- Which shards reside on that node?
- Which query/index operations increased?
- Did queues and rejections increase?
- Did disk latency increase?
- Did heap/GC coincide with the spike?
- Did the load generator keep up?

Change one variable at a time and re-run the scenario to confirm hypotheses.

## 20. Troubleshooting by symptom

| Symptom | Possible cause | Investigation path |
|---|---|---|
| p99 spikes while p50 stays flat | Hot shard, query outliers, queueing | Compare shard stats, hot threads, and query classes |
| One node shows sustained high CPU | Skewed shard/task distribution | CAT nodes, CAT allocation, node stats |
| Write queue grows and 429s appear | Indexing exceeds capacity | Bulk concurrency, replicas, refresh, merges |
| Search queue grows | Expensive queries or wide search fan-out | Search stats, query profile, shard count |
| Heap climbs steadily during soak | Cache growth, aggregations, mappings, or leak | Heap/GC, circuit breakers, fielddata/request cache |
| Disk grows unevenly | Shard size skew or skewed indexing load | CAT allocation, shard stats, filesystem |
| Low throughput while cluster is idle | Load generator/network/connection pool bottleneck | Load-driver CPU, sockets, missed iterations |
| Queries slow only for large tenants | Tenant skew or routing hotspot | Tenant histogram, routing, shard metrics |
| Still slow after load drops | Un-drained queues/merges/recovery | Thread pools, merge stats, recovery, disk |
| Benchmark results fluctuate | Caches, background jobs, or shifting environment | Repeat races, control warm-up and cluster state |

## 21. Hands-on exercise: catalog search with Zipf and hot tenant

### 21.1. Lab objective

Create a benchmark with 3 profiles:

- Uniform: tenants and query keys sampled nearly evenly.
- Zipf: a small group of tenants/query keys receives most traffic.
- Hot tenant: one tenant holds large volume and receives most search/index traffic.

Hold total document count, document size distribution, and offered load constant to isolate the impact of distribution.

### 21.2. Preparing the index

```http
PUT /catalog-load-v1
{
  "settings": {
    "number_of_shards": 6,
    "number_of_replicas": 1,
    "refresh_interval": "5s"
  },
  "mappings": {
    "properties": {
      "productId": { "type": "keyword" },
      "tenantId": { "type": "keyword" },
      "category": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "keyword": { "type": "keyword" }
        }
      },
      "price": { "type": "scaled_float", "scaling_factor": 100 },
      "createdAt": { "type": "date" },
      "description": { "type": "text" }
    }
  }
}
```

The mapping is illustrative. Choose shard counts and refresh intervals for your lab goals. Do not treat 6 shards as a universal recommendation for every index.

### 21.3. Query mix

```http
POST /catalog-load-v1/_search
{
  "size": 20,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "wireless keyboard"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "tenantId": "tenant-042"
          }
        },
        {
          "term": {
            "category": "accessories"
          }
        },
        {
          "range": {
            "price": {
              "gte": 200000,
              "lte": 5000000
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "createdAt": "desc" }
  ]
}
```

Add category/price aggregations, exact lookups by `productId`, and a bulk indexing workload. Use the generator to vary `tenantId` per distribution.

### 21.4. Before and after measurements

Collect:

- Offered load and successful throughput.
- p50/p95/p99 by query class.
- 429s, 5xx, timeouts, and bulk item failures.
- Node CPU, heap, disk, and thread pool queues.
- Shard document counts, store sizes, and indexing/search times.
- Consumer/load generator resource metrics if available.

Run Uniform first, followed by Zipf and Hot tenant, keeping warm-up and measurement durations identical.

### 21.5. Analysis questions

1. How does Zipf change p99 compared to Uniform?
2. Does the hot tenant overheat a specific shard or node?
3. If using custom routing, how does document distribution shift?
4. If removing custom routing, how much does search fan-out increase?
5. Is throughput limited by CPU, disk, queues, or the load generator?
6. Which change improves p99 without over-allocating shards?
7. After stopping load, how long do queues and p99 take to recover?

## 22. Pre-, during-, and post-benchmark checklist

### Before running

- [ ] Define the benchmark question and SLOs.
- [ ] Select a dedicated cluster or approved environment.
- [ ] Record versions, nodes, heap, disk, network, and shard layout.
- [ ] Prepare a sufficiently large corpus and production-like mapping.
- [ ] Prepare a representative read/write/aggregation workload.
- [ ] Include Uniform, Zipf, hot-key, and tenant-skew profiles.
- [ ] Fix random seeds to reproduce distributions.
- [ ] Verify load generator and network capacity.
- [ ] Define warm-up, measurement, ramp-up, and stop conditions.
- [ ] Read the challenge before running Rally to verify index creation/deletion behavior.

### During the run

- [ ] Monitor offered load and successful throughput.
- [ ] Capture p50/p95/p99 per operation class.
- [ ] Monitor 429s, 5xx, timeouts, and bulk item failures.
- [ ] Monitor CPU, heap, GC, disk, and network.
- [ ] Monitor thread pool queues/rejections and indexing pressure.
- [ ] Monitor shard/node skew.
- [ ] Monitor the load generator and missed iterations.
- [ ] Avoid changing multiple configuration variables at once.
- [ ] Log timestamps of rollovers, merges, recoveries, or background jobs.

### After running

- [ ] Stop load and observe recovery.
- [ ] Archive Rally race ID, track revision, tags, and reports.
- [ ] Compute deltas for cumulative counters.
- [ ] Compare baseline and contender under identical conditions.
- [ ] Identify bottlenecks from node/shard/task metrics.
- [ ] Verify data and correctness after tests.
- [ ] Restore any index settings modified for the test.
- [ ] Clean up test indices and generated data per plan.
- [ ] Document conclusions, limitations, and next steps.

## 23. Review questions

1. Why can short load tests miss failures that surface only after hours?
2. How do open-loop and closed-loop models differ?
3. How does coordinated omission skew latency measurements?
4. Why is p99 more important than mean latency in some workloads?
5. Distinguish volume skew, access skew, and routing skew.
6. What user behavior does a Zipf distribution model?
7. Why can tenant-based custom routing create hot shards?
8. Why do equal shard counts not guarantee balanced workloads?
9. When should shard counts increase, and why cannot primary shard counts be changed in place on existing indices?
10. Why must successful throughput be tracked alongside offered load?
11. Is an HTTP 200 from the Bulk API sufficient proof that every document indexed successfully?
12. What should a soak test monitor regarding heap, merges, and queues?
13. How do you distinguish an Elasticsearch bottleneck from a load-generator bottleneck?
14. Why must seeds, corpora, and track revisions stay fixed when comparing benchmarks?
15. After reducing load, which metrics show that a cluster has recovered?

## 24. References

- [Elasticsearch Rally — Command Line Reference](https://esrally.readthedocs.io/en/stable/command_line_reference.html)
- [Elasticsearch Rally — Track Reference](https://esrally.readthedocs.io/en/stable/track.html)
- [Elasticsearch Rally — Run a Benchmark](https://esrally.readthedocs.io/en/stable/race.html)
- [Elastic — Hot spotting](https://www.elastic.co/docs/troubleshoot/elasticsearch/hotspotting)
- [Elastic — Size your Elasticsearch shards](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/size-shards)
- [Elastic — Tune for indexing speed](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/indexing-speed)
- [Elastic — Node statistics API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats)
- [Elastic — Shard request cache](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-request-cache)
- [Elastic — Index refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter)
- [Elastic — Indexing pressure settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/indexing-pressure-settings)

Load testing is meaningful when it reproduces realistic arrival rates, data, and access patterns. Load tests validate capacity at target traffic; soak tests uncover cumulative degradation; skew tests expose how tenants, keys, and routing concentrate load onto specific shards or nodes. Combining these three perspectives with request-, node-, and shard-level metrics identifies Elasticsearch's true limits and verifies that optimizations genuinely improve the system under production-like conditions.
