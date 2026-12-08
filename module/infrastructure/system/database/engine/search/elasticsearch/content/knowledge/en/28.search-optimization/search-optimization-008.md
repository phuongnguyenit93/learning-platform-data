# Impact of Shard Fan-Out, Segments, and Data Skew

An Elasticsearch query can look simple in Query DSL yet still run slowly when an index is split into many shards, each shard accumulates too many segments, or data and traffic concentrate on a few shards. These three factors affect different stages of the same search: shard fan-out determines how many shards the query must reach, segments affect how much Lucene work runs inside each shard, and skew determines which shard becomes the bottleneck.

To optimize effectively, examine the entire request path from the coordinating node through the selected shards into Lucene and back to the reduce step. Simply adding shards or adding replicas rarely fixes the root cause.

## 1. Where Does a Search Query Travel?

An index is divided into primary shards, and each primary shard can have zero or more replica shards. Primary and replica shards are copies of the same logical shard; Elasticsearch picks one eligible copy to execute each shard-level request.

When receiving a search request, the coordinating node resolves the target indices or aliases, identifies the shard groups to query, picks one copy per group, and dispatches the request to the nodes hosting those shards. Each shard executes the query over its local Lucene data and returns intermediate results. The coordinating node gathers those results, merges rankings, selects final hits, and performs any required reduce steps for aggregations.

```mermaid
flowchart LR
    C[Client] --> N[Coordinating node]
    N --> S1[Shard group 1]
    N --> S2[Shard group 2]
    N --> S3[Shard group 3]
    S1 --> L1[Lucene segments]
    S2 --> L2[Lucene segments]
    S3 --> L3[Lucene segments]
    L1 --> R[Shard results]
    L2 --> R
    L3 --> R
    R --> N
    N --> F[Reduce and return results]
    F --> C
```

Shards typically execute in parallel, so query duration is not simply the sum of all shard durations. Roughly:

\[
T_{request} \approx T_{dispatch} + \max(T_{shard_1}, \ldots, T_{shard_n}) + T_{reduce}
\]

This is only a mental model. Actual duration also depends on thread pool queues, dispatch rounds, networking, the fetch phase, aggregations, CPU load, and I/O. Consequently, a single slow shard can stretch out the entire request even when all other shards finish quickly.

## 2. Shard Fan-Out and Distributed Query Cost

**Shard fan-out** is the number of shard groups a search request queries. Even a request targeting a single index may fan out to every primary shard of that index. If the request targets multiple indices, an alias spanning many indices, or a wildcard expanding to many backing indices, the queried shard count grows rapidly.

For example, an index with 12 primary shards queried without routing typically hits 12 shard groups. Searching across 8 similarly configured indices can reach 96 shard groups. Each shard handles a slice of the work, while the coordinating node must dispatch and gather far more responses.

### 2.1. Which Costs Does Fan-Out Increase?

- **Dispatch and coordination:** the coordinating node creates and tracks many shard-level requests, collects responses, and handles per-shard failures.
- **CPU and memory:** every shard executes the query, builds scorers, reads data structures, and holds temporary search state. Total cluster work can grow even when final hit counts stay constant.
- **Network:** more shards ship intermediate results to the coordinating node. With large `from` or `size`, each shard must retain and transmit more candidates so the coordinator can assemble the exact result page.
- **Reduce:** the coordinator merges results from many shards. Distributed aggregations must also merge buckets and intermediate statistical state.
- **Tail latency:** the probability that at least one shard responds slowly rises as more shards participate. Requests usually wait for the slowest shard unless governed by timeout policies.
- **Resource contention:** many high-fan-out requests running concurrently amplify pressure on search thread pools, CPU, heap, disk I/O, and network.

Fan-out is not inherently bad. Splitting data into multiple shards increases parallelism and spreads data across nodes. Problems arise when participating shard counts outstrip available resources, or when tiny shards cause coordination overhead to dominate.

### 2.2. Replicas Do Not Multiply a Single Request's Shard Fan-Out

Suppose an index has 12 primary shards with 2 replicas each. A full-index search request generally queries one shard copy per shard group—roughly 12 shard-level executions, not all 36 copies simultaneously. Replicas add shard copies to distribute concurrent read load and maintain availability, but do not shrink the number of logical shards a query must touch.

If a query fans out to 12 shard groups, adding replicas helps spread concurrent requests across nodes when the cluster has spare capacity. However, any individual request still awaits results from all required shard groups and remains bounded by its slowest shard.

### 2.3. Reducing Fan-Out by Narrowing Search Scope

The most effective measure is querying only shards capable of holding relevant data:

1. **Target specific indices or data streams.** For time-series data, identify the indices or backing indices covering the needed time span and target them where possible. A timestamp range filter is still required for exact document filtering, but do not assume it always removes old indices from fan-out. Avoid overly broad wildcards when the application knows the relevant index scope.
2. **Use routing with a stable query key.** If documents are indexed with custom routing, queries can pass that routing key so Elasticsearch selects only the matching shard group or routing partition.
3. **Use filtered aliases or `search_routing` where appropriate.** Alias filters narrow matching documents; configuring `search_routing` on an alias restricts queried shard groups. A filter alone does not guarantee reduced shard fan-out.
4. **Avoid deep pagination with `from` and `size`.** Each shard must prepare enough candidates for the page before coordinator reduction. For deep pagination, prefer `search_after` paired with Point in Time (PIT) when consistency requirements fit.
5. **Evaluate aggregations and total hit counts.** Aggregations with many buckets or exact total-hit counting make shard execution and reduce steps heavier.

For instance, if an application always searches one tenant's orders and documents are indexed using the tenant code as routing key, queries can restrict shards via `routing`:

```http
GET orders-2026.11/_search?routing=tenant-42
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-42" } },
        {
          "range": {
            "created_at": {
              "gte": "2026-11-01",
              "lt": "2026-12-01"
            }
          }
        }
      ]
    }
  }
}
```

The critical requirement is that documents must be indexed with the exact same routing key. At search time, `routing` only restricts where Elasticsearch looks; it does not implicitly add a `tenant_id` filter. Therefore, keep the tenant filter in the query to enforce business rules. Omitting or mismatching the routing key either reverts to wide fan-out or misses documents.

## 3. How Segments Affect Search Inside a Shard

Each shard is an independent Lucene index. Lucene stores data in **segments**. Segments are largely immutable once written: new data creates new segments rather than modifying existing segments in place. Elasticsearch uses refresh to make indexed changes searchable; a refresh can create additional segments whenever new data arrives.

Over time, a shard can accumulate many segments of varying sizes. Lucene searches across existing segments and merges results at the shard level. Numerous small segments commonly build up during continuous write workloads with frequent refreshes.

### 3.1. Why Do Too Many Segments Make Queries Heavier?

As segment counts rise, several costs increase:

- Queries must be prepared and executed across more segments. Structures like scorers, iterators, and filters must be initialized or evaluated per segment.
- Shards manage more segment readers and metadata; opening, retaining, and closing reader resources add overhead.
- Intermediate per-segment results must be combined before the shard replies to the coordinator.
- Numerous small segments heighten background merge pressure. Merging consumes CPU, disk I/O, and temporary disk space; if merges lag behind writes, they compete with searches for resources.
- Segments containing deleted documents continue occupying space until merges purge them into new segments.

Do not conclude that fewer segments is universally better. Overly sparse refreshes delay new data appearing in search results. Overly aggressive merging drives up I/O and hurts indexing. The objective is balancing data freshness, write throughput, and read cost.

### 3.2. Refresh and Merge Serve Different Roles

**Refresh** makes new data searchable by opening a searcher that sees newly created segments. `refresh_interval` governs automatic refresh frequency. Short intervals suit applications needing rapid visibility, while creating more small segments under continuous writes.

**Merge** consolidates multiple segments into larger ones in the background while reclaiming deleted documents. Merging keeps segment counts under control and removes dead data, at the cost of system resources. Elasticsearch manages merging automatically during normal operation; tune merge parameters only after measuring a concrete bottleneck.

Common operational choices:

- During bulk indexing or batch loads, raise `refresh_interval` or temporarily disable refreshes if freshness requirements allow, then restore normal settings afterward.
- For near-real-time search indices, pick `refresh_interval` based on visibility SLAs and actual write load.
- For indices that have finished receiving writes and are effectively read-only, consider a force merge after rollover. Force merging is heavy on I/O and temporary disk space; never schedule it routinely on actively written indices.
- Do not blindly force every shard down to one segment. One huge segment reduces merge flexibility and carries substantial operational cost.

Example refresh configuration for a new index:

```http
PUT events-v2
{
  "settings": {
    "number_of_shards": 6,
    "number_of_replicas": 1,
    "refresh_interval": "10s"
  }
}
```

`10s` is only an example. Pick a value matching data freshness needs, write rates, segment accumulation, and real-workload benchmarks.

## 4. Data Skew and Hot Shards

Elasticsearch assigns documents to shards by routing. By default, `_id` determines the target shard. When applications use custom routing, the routing value selects the shard or shard subset holding the document. This is powerful for key-scoped queries, but can produce **data skew** if certain routing keys generate vastly more data or traffic than others.

Skew can occur at several levels:

- **Document or storage skew:** one shard holds noticeably more documents or bytes than other shards.
- **Read traffic skew:** one tenant, product, or key is queried far more frequently, turning its shard into a hot shard.
- **Write traffic skew:** one routing key receives most incoming events, forcing one shard to bear heavy indexing and merging.
- **Temporal skew:** the newest index or backing index absorbs nearly all writes and real-time searches, while older indices stay mostly read-only.
- **Node-level skew:** multiple hot or oversized shards happen to land on the same node, pushing that node's CPU, heap, or I/O higher than peers.

### 4.1. Why Does One Hot Shard Slow Down the Whole Request?

A query fanning out across shards typically waits for all queried shards to finish. If one shard holds more data, more segments, colder caches, or heavy concurrent writes and merges, that shard responds slower than the rest. The coordinating node waits for that slow shard's results, pushing up p95 and p99 latency for the whole request.

This can happen even when cluster-wide average CPU looks healthy. A single node or shard can be saturated while others sit largely idle. Relying solely on cluster-level averages easily hides hot shards.

### 4.2. Benefits and Risks of Custom Routing

Suppose a system stores orders for many tenants. Using `tenant_id` as routing key keeps single-tenant queries on the shard holding that tenant's data, cutting fan-out dramatically.

However, if one tenant dwarfs all others or drives most traffic, all of that tenant's documents pile onto a single shard, creating a hot shard. Adding replicas helps spread concurrent read requests across copies, but does not split the underlying data or write/merge cost of a single routing key concentrated on one shard.

Remediation options include:

1. Use default `_id` routing if tenant-scoped queries are not the primary pattern. This distributes documents more evenly, though tenant queries may fan out widely.
2. Pick a higher-dispersion routing key, such as combining tenant with a stable partitioning component, if query patterns allow.
3. For a very large routing key, consider `index.routing_partition_size` so one key maps to a subset of shards instead of a single shard. This raises fan-out within the partition while relieving single-shard concentration.
4. When data is already severely skewed, create a new index with an improved routing strategy and reindex. Changing routing settings on an existing index does not redistribute already-indexed documents.

Routing partitions are a design decision requiring testing. Applications must pass consistent routing on index and search paths, and verify how partitioning impacts queried shards, correctness, and per-shard load.

### 4.3. Hot Shard vs. Hot Node

A hot shard is a shard handling disproportionate load relative to other shards. A hot node is a node bearing higher total load than peer nodes. A node can become hot by hosting one hot shard or by accumulating too many moderately busy shards.

If the cause is shard placement across nodes, review shard allocation and rebalancing. If the bottleneck lives inside a single shard due to routing keys or skewed data, moving that shard to another node merely moves the hotspot; distributing the load requires changing data partitioning or routing.

## 5. How the Three Factors Amplify One Another

Shard fan-out, segments, and data skew interact rather than act in isolation:

- Many small shards cause a single request to emit many shard-level requests, while each shard still manages its own segment overhead.
- Frequent refreshes during writes create many segments across many shards. With wide fan-out, per-segment overhead sums across all participating shards.
- Concentrated routing can create one shard that is both oversized and fragmented with segments due to heavy writes. If general queries still fan out across the whole index, that hot shard dictates tail latency.
- An oversized or heavily segmented shard takes longer to serve queries even when routed directly to that single shard.
- Adding shards for parallelism shrinks average shard size, but increases management, dispatch, and reduce costs. If data remains skewed, adding shards does not split a hot shard's load.

For example, a system continuously writing events across 48 primary shards, refreshing every second, and routing its largest tenant to a single key can simultaneously suffer tiny segments on the hot shard, merge contention against searches, and full-index queries stalling on that shard. Simply adding replicas or primary shards will not resolve all three causes.

## 6. Measuring and Pinpointing the Right Bottleneck

Before changing configuration, determine which requests are slow, when slowness occurs, and whether latency originates in shards, nodes, or the coordinating node. Measure p50, p95, p99, and throughput rather than comparing isolated runs.

### 6.1. Checking Shard Counts and Balance

List shards by index and store size:

```http
GET _cat/shards/orders-*?v&h=index,shard,prirep,state,docs,store,node&s=store:desc
```

Compare `docs` and `store` across primary shards of the same index. Wide disparities signal a need to inspect routing, document sizes, or data growth patterns. Also check which nodes hold the largest or busiest shards.

### 6.2. Checking Segments

List segments for an index:

```http
GET _cat/segments/orders-2026.11?v
```

Inspect segment counts per shard, segment sizes, deleted document counts, and imbalance across shards. Do not look only at index-wide segment totals; compare shard by shard alongside write rates, refreshes, and merges.

Retrieve deeper shard statistics:

```http
GET orders-2026.11/_stats?level=shards&filter_path=indices.*.shards.*.docs,indices.*.shards.*.store,indices.*.shards.*.segments
```

Monitor node statistics for search, refresh, and merge to see whether background merges are contending with search:

```http
GET _nodes/stats/indices/search,refresh,merge,segments
```

### 6.3. Identifying Expensive Shards or Queries

Enable the Profile API for a representative request:

```http
GET orders-2026.11/_search?profile=true
{
  "size": 20,
  "query": {
    "match": {
      "description": "wireless keyboard"
    }
  }
}
```

The Profile API shows per-shard timings for query components, helping locate expensive clauses. However, profiling adds overhead and does not capture full network, queuing, dispatch, or coordinator reduce time. Never use profile output as a final latency benchmark.

Combine these sources for a complete view:

- Search slow logs to spot slow shard-level queries under real load.
- Node stats and hot threads to detect CPU, search thread pool, merge, or I/O bottlenecks.
- Application request metrics to measure end-to-end latency and p95/p99 percentiles.
- `_cluster/allocation/explain` when suspecting shard allocation or rebalancing caused node imbalance.
- Comparing the same query with narrowed indices, routing, or tighter time ranges to quantify fan-out contribution.

`took` in the response reflects Elasticsearch's server-side search processing time; it does not replace client end-to-end measurement. If client latency far exceeds `took`, investigate networking, application queues, connections, and response handling.

### 6.4. Symptoms and Investigation Guide

| Symptom | Possible Cause | How to Verify | Remediation |
|---|---|---|---|
| Queries across many indices are noticeably slower | Fan-out across many shard groups | Check target indices, shard counts, and reduce times | Narrow indices, time ranges, or use appropriate routing |
| High p99 despite stable p50 | One or a few shards/nodes responding slowly | Compare slow logs, shard stats, hot threads, and node stats | Resolve hot shard/node; reduce CPU and I/O contention |
| Search slows after heavy write periods | Many segments or merge backlog | Inspect `_cat/segments`, refresh, and merge stats | Tune refresh to SLA, optimize bulk writes, let merges catch up |
| One shard far exceeds peers in size or docs | Skewed routing or document sizes | Compare shard stats and inspect routing keys | Redesign routing or reindex to a new index |
| High coordinator CPU on wide queries or large aggregations | Many intermediate results to reduce | Measure shard counts, buckets, and page sizes | Reduce fan-out, bound buckets, optimize pagination and aggregations |
| Adding replicas leaves single requests slow | Fan-out and slowest shard unchanged | Compare per-shard latency and concurrent read load | Fix shard-level cause; use replicas for overall read throughput when appropriate |

## 7. Ordered Optimization Workflow

A practical workflow moves from request scope to data distribution before tuning Lucene settings:

1. **Select a representative workload.** Record queries, target indices, time windows, page sizes, aggregations, throughput, and p50/p95/p99 latencies.
2. **Narrow queried shards.** Use specific indices, time ranges, aliases, or routing to avoid calling shards that cannot match. Verify filters preserve correctness.
3. **Locate hot shards and nodes.** Compare doc counts, storage, segments, search load, and indexing load per shard. Separate allocation imbalance from routing skew.
4. **Adjust routing strategy if needed.** Use custom routing only when query patterns clearly benefit. Check for hot keys and consider routing partitions for oversized keys.
5. **Tune refresh and merge to SLA.** Meet freshness requirements while easing overly frequent refreshes if permitted. Force merge only after writes stop or on nearly immutable indices.
6. **Re-evaluate primary shard count.** Size shards based on data volume, parallelism, recovery speed, node capacity, and benchmarks. Never add shards blindly just because one query is slow.
7. **Control coordinator work.** Cap `from`/`size`, use `search_after` with PIT for deep pagination, and bound aggregation buckets and precision to business needs.
8. **Re-benchmark under equivalent load.** Compare identical datasets, query mixes, and concurrency. Track latency, throughput, CPU, heap, disk I/O, segment counts, and merges so bottlenecks do not merely shift elsewhere.

### 7.1. Choosing Shard Counts Deliberately

Primary shard count shapes per-shard size, parallelism, and management overhead. Too few shards can produce huge shards, limit work distribution, and lengthen recovery. Too many shards inflate metadata, background overhead, query fan-out, and reduce costs.

No single shard count fits every index. Estimate indexed data size, growth rate, read/write ratio, recovery goals, and eligible nodes, then validate with real workloads. Choose replica counts for availability and read capacity; replicas do not substitute for sound primary shard and routing design.

## 8. Pre- and Post-Change Checklist

Before making changes:

- Identify which indices and shard groups requests actually hit.
- Check variance in `docs`, `store`, and segment counts across shards.
- Determine whether slowness stems from query execution, merges, queues, network, or reduce.
- Verify whether routing keys distribute data and traffic evenly.
- Record baseline p50/p95/p99 latency, throughput, and node resources.

After making changes:

- Confirm requests still return complete data and preserve business filters.
- Re-measure queried shard counts and the slowest shard's response time.
- Monitor segment counts, merge activity, and disk usage.
- Verify load distributes more evenly across shards and nodes.
- Re-benchmark at equivalent concurrency and observe long enough to capture background merge behavior.

## 9. Conclusion

Shard fan-out determines distributed search scope, segments drive part of Lucene's per-shard cost, and data skew creates hot shards or hot nodes. Fast queries require controlling all three: hitting only necessary shards, aligning segment lifecycles with write patterns, and balancing data and traffic sensibly.

When investigating search latency, start with real requests and how many shards they touch, compare per-shard timings and state, and only then decide on routing, refresh, merge, or shard-count adjustments. This discipline targets the true bottleneck and avoids throwing hardware at problems without improving latency.