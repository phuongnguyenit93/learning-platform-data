# Separating Node Roles by Ingest, Search, and Storage Workloads

An Elasticsearch cluster may ingest millions of events per day, serve interactive queries, and retain data for months or years. These three workload types have distinct characteristics: ingest consumes CPU to parse and normalize data, search needs CPU and memory to execute queries and aggregate results, and storage requires disk capacity, I/O, and appropriate retention policies. If all workloads compete on the same group of nodes, a large bulk ingest burst or a heavy aggregation query can impact the remaining streams.

Elasticsearch lets you assign roles to nodes to separate responsibilities. You can dedicate nodes for ingest pipelines, use coordinating-only nodes as query entrypoints and coordinators, and tier data nodes by storage profile such as hot, warm, cold, and frozen. Master-eligible nodes should have steady resources to manage cluster state. Good design lets each workload type scale independently while keeping the architecture simple enough to operate and monitor.

## 1. Distinguishing Node Roles and Workload Types

Node roles define which functions a node can take on. Key roles include:

| Role | Responsibility | Typical workload |
|---|---|---|
| `master` | Participates in master election and manages cluster state | Cluster coordination, metadata, allocation |
| `ingest` | Executes ingest pipeline processors | Parsing, enriching, normalizing, and transforming events before indexing |
| `data_hot` | Stores frequently written and heavily queried data | Ingest/indexing, hot search, high I/O |
| `data_warm` | Stores less frequently modified data still queried regularly | Historical search, larger capacity and lower cost than hot |
| `data_cold` | Stores infrequently queried data that still needs searchability | Infrequent search, optimizing storage cost |
| `data_frozen` | Serves frozen data, typically backed by searchable snapshots | Large capacity, sparse queries, higher latency |
| `data_content` | Stores non-time-series data | Content data, catalogs, profiles, or application data |

Elasticsearch does not have a standalone node role named `search`. Search work is split between coordinating nodes and data nodes: the coordinating node receives the request, distributes the query to relevant shards, gathers, and reduces results; data nodes execute the query portion on the shards they hold. Thus, when referring to "separating search nodes," architectures commonly use coordinating-only nodes dedicated to search traffic paired with data nodes sized for query execution.

A single node can hold multiple roles. In small clusters, this reduces machine count and cost. In large clusters, dedicating specialized roles isolates resources and allows scaling per workload. A role defines a node's capability; it does not automatically ensure traffic goes to the right place. Load balancers, client endpoints, allocation policies, and ILM must be configured in alignment.

## 2. Reference Architecture Separating Ingest, Search, and Storage

A reference architecture can be organized as follows:

```mermaid
flowchart TB
    P[Applications, Agents, Beats, Logstash] --> ILB[Ingest Load Balancer]
    ILB --> IN[Dedicated ingest nodes]
    IN --> HOT[Hot data tier]
    C[Search clients] --> SLB[Search Load Balancer]
    SLB --> CO[Coordinating-only nodes]
    CO --> HOT
    CO --> WARM[Warm data tier]
    CO --> COLD[Cold data tier]
    CO --> FROZEN[Frozen tier / searchable snapshots]
    M[Admin and cluster coordination] --> MASTER[Dedicated master-eligible nodes]
    HOT --> WARM
    WARM --> COLD
    COLD --> FROZEN
```

Ingest traffic passes through ingest nodes to run pipelines, then documents are indexed into primary shards on eligible data nodes, typically the hot tier for new data. Search traffic passes through coordinating-only nodes to distribute queries to shards across data tiers and aggregate results. Master-eligible nodes manage cluster state and should not be pulled into heavy data workloads.

This diagram is a reference model. Some systems do not need cold/frozen tiers; others do not need dedicated ingest nodes because pipelines are simple and traffic is low. Start from real load metrics, identify points of resource contention, and only then split roles.

## 3. Dedicated Ingest Nodes

Ingest nodes run processors in an Elasticsearch ingest pipeline before documents are indexed. Processors like `grok`, `date`, `geoip`, `rename`, `set`, `script`, or `enrich` can consume CPU and memory, especially when parsing complex logs or performing large enrichments.

When pipelines become a bottleneck, you can separate ingest nodes so preprocessing does not compete directly with search and storage workloads. Example configuration for an ingest-only node:

```yaml
cluster.name: production-search
node.name: es-ingest-01
node.roles: [ ingest ]
network.host: 10.0.10.11
discovery.seed_hosts:
  - es-master-01.internal:9300
  - es-master-02.internal:9300
  - es-master-03.internal:9300
```

Route ingest traffic through a separate endpoint or load balancer pointing to the ingest nodes. For example, Logstash can send data to the ingest endpoint and specify a pipeline on write:

```ruby
output {
  elasticsearch {
    hosts => [
      "https://es-ingest-01.internal:9200",
      "https://es-ingest-02.internal:9200"
    ]
    index => "logs-orders-%{+YYYY.MM.dd}"
    pipeline => "orders-normalize"
  }
}
```

When applications or Agents write directly, similar output configurations must target the ingest endpoint. If a request requires running an ingest pipeline, ensure it goes through a node with the `ingest` role. With index default pipelines or request-specified pipelines, check request flow and node role configuration to avoid errors when no eligible ingest node exists.

Dedicated ingest nodes offload only pipeline processing. Once the pipeline finishes, documents must still be routed to primary shards on data nodes; hot data nodes still bear the cost of indexing, translog, refresh, merge, and storage. Adding ingest nodes therefore does not replace scaling the hot tier if the bottleneck lies in data node indexing or disk I/O.

### When Should Ingest Be Separated?

- Pipelines contain heavy `grok`, scripts, `enrich`, or CPU-intensive parsing steps.
- Large bulk requests spike data node CPU before operations even reach shards.
- Ingest traffic can spike suddenly and needs independent scaling.
- Preprocessing resources must be bounded to protect search latency.

If pipelines use only a few lightweight processors and ingest rates are low, keeping the `ingest` role on existing nodes can be simpler. Monitor ingest count, current, failed, and time to decide whether separation is warranted.

## 4. Coordinating-Only Nodes for Search Traffic

Every node in Elasticsearch can perform basic coordinating duties. A coordinating-only node is a node without other specialized roles; it receives client requests, scatters requests to shards, gathers results, and performs reduce/final aggregations before returning responses.

Example coordinating-only node configuration:

```yaml
cluster.name: production-search
node.name: es-search-coord-01
node.roles: []
network.host: 10.0.20.11
discovery.seed_hosts:
  - es-master-01.internal:9300
  - es-master-02.internal:9300
  - es-master-03.internal:9300
```

`node.roles: []` means the node takes no specialized roles such as master, data, or ingest. It still joins the cluster and serves as a coordinating node. If the environment needs `remote_cluster_client` or another role, declare that role explicitly instead of an empty array.

Route search clients through a search load balancer pointing to coordinating-only nodes. Upon receiving a search request, the coordinating node determines which shards to query, sends requests to eligible shard copies, collects top hits or aggregation buckets, and reduces results. Per-shard query execution still runs on data nodes.

Coordinating-only nodes are useful when:

- Many clients exist and a dedicated endpoint tier for search is needed.
- Queries span many shards, heavy aggregations, or large responses where the reduce phase consumes significant CPU and heap.
- Connection handling and request coordination need isolation from the ingest endpoint.
- Request coordinators need to scale independently from shard storage capacity.

Do not assume coordinating-only nodes execute the full search. If data nodes lack CPU, heap, cache, or I/O, adding coordinators will not solve shard-level bottlenecks. For large aggregations, coordinators also need adequate heap and network bandwidth; do not undersize them.

### Separating Endpoints by Traffic Type

A system can expose three internal endpoints:

| Endpoint | Node pool | Typical clients | Purpose |
|---|---|---|---|
| `es-ingest.internal` | Ingest nodes | Elastic Agent, Beats, Logstash, producers | Execute ingest pipelines and route documents to data tiers |
| `es-search.internal` | Coordinating-only nodes | Backend APIs, dashboards, analytics clients | Coordinate searches and reduce results |
| `es-admin.internal` | Master-eligible or controlled admin endpoint | Admin tools, automation | Cluster management and privileged operations |

Admin endpoints do not strictly need to expose master nodes directly; a separate coordinating endpoint with restricted privileges can be used. What matters is separating traffic flows and permissions while ensuring clients can retry when one node in a pool is temporarily unavailable.

## 5. Tiering Data Nodes by Storage Characteristics

Data tiers allow placing data according to lifecycle and access frequency. Instead of keeping every index on the same node group, new data lands on the hot tier and transitions gradually to warm or cold as updates stop and queries decline.

| Data tier | Data profile | Typical hardware considerations | Suitable workloads |
|---|---|---|---|
| Hot (`data_hot`) | New data actively ingested and heavily queried | Fast SSDs, high CPU and IOPS | Continuous indexing, real-time dashboards, near-real-time queries |
| Warm (`data_warm`) | Rarely modified data, still queried fairly often | Large-capacity SSDs or balanced storage | Logs from days/weeks ago, historical reports |
| Cold (`data_cold`) | Infrequently queried data still requiring searchability | High-capacity, lower-cost storage | Long-term audit/log retention with infrequent queries |
| Frozen (`data_frozen`) | Very rarely queried data, usually via searchable snapshots | Cache and storage for searchable snapshots; latency may be higher | Rare investigations, long-term compliance retention |
| Content (`data_content`) | Data not following a time-series lifecycle | Balanced capacity and performance | Catalogs, products, profiles, and application content |

Tiers are allocation policies and node profiles; they do not magically make slow storage perform like SSDs. Cold and frozen carry distinct trade-offs. Frozen typically relies on searchable snapshots and configured snapshot repositories; factor in cache latency, repository access costs, and recovery capabilities.

Example hot and warm node configuration:

```yaml
# Hot data node
node.name: es-hot-01
node.roles: [ data_hot ]
```

```yaml
# Warm data node
node.name: es-warm-01
node.roles: [ data_warm ]
```

Tier nodes can be deployed across distinct machine pools. Ensure the cluster has enough nodes in each tier to meet replica counts, shard allocation awareness, and fault-tolerance goals. A tier with only one node prevents allocating replicas within that tier and eliminates redundancy if that node fails.

## 6. Routing Indices to the Right Data Tier Using ILM

For time-series data, Index Lifecycle Management (ILM) is typically the right mechanism to move indices across phases by age or size thresholds. For instance, new data is written on the hot tier, transitions after rollover to warm to shrink shard count and optimize segments, and is deleted upon expiration.

Simple policy example:

```http
PUT _ilm/policy/orders-logs-policy
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "50gb",
            "max_age": "1d"
          }
        }
      },
      "warm": {
        "min_age": "7d",
        "actions": {
          "shrink": {
            "number_of_shards": 1
          },
          "forcemerge": {
            "max_num_segments": 1
          }
        }
      },
      "delete": {
        "min_age": "30d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
```

Attach the policy to a data stream template via `index.lifecycle.name`:

```http
PUT _index_template/orders-logs-template
{
  "index_patterns": ["logs-orders-*"],
  "data_stream": {},
  "template": {
    "settings": {
      "index.lifecycle.name": "orders-logs-policy"
    }
  }
}
```

In modern data-tier setups, ILM automatically coordinates migrating indices to matching tiers in warm/cold phases unless overridden by custom allocation actions. Check `index.routing.allocation.include._tier_preference` and ILM status to confirm indices sit in the intended tier.

Example checking index settings and tier preference:

```http
GET orders-logs-*/_settings?flat_settings=true&filter_path=*.settings.index.lifecycle.*,*.settings.index.routing.allocation.*
GET orders-logs-*/_ilm/explain
```

Avoid setting manual allocation filters that conflict with tier preferences or ILM policies. Forcing an index onto a non-existent tier or one lacking nodes leaves shards unassigned and turns health yellow/red. With data streams, rollover creates a new backing index; older backing indices can move through warm/cold per policy while the write index stays on the hot tier.

## 7. Combining Roles in Small and Production Clusters

Not every cluster needs five separate node pools. Role count and separation should be based on load, SLA, capacity, and failure domains.

| Scale | Architecture to consider | Notes |
|---|---|---|
| Single-node development | One node with default roles | Simple for learning; no fault tolerance and typically replicas set to 0 |
| Small 3-node cluster | Three nodes combining master/data/ingest as needed | Reduces cost, though ingest/search/storage contend for resources |
| Medium-load production | Three dedicated masters; hot/warm data; ingest role on data or dedicated nodes; coordinating pool when needed | Separate masters first, then separate ingest/coordinators when metrics justify |
| Heavy-load production | Dedicated masters; ingest pool; coordinating pool; hot/warm/cold/frozen data tiers | Scale each pool independently by CPU, I/O, queries, ingest rate, and retention |

A reference production setup might consist of three master-eligible nodes, two ingest nodes, two coordinating-only nodes, three hot data nodes, and a pool of warm/cold nodes. These counts are an example topology; compute shard counts, replicas, growth volume, and minimum nodes per tier before deploying.

Avoid creating too many small pools. Each pool adds deployment, TLS, monitoring, upgrade, and troubleshooting overhead. Dedicated nodes without enough workload still consume resources and raise operational complexity.

## 8. Capacity Planning by Workload Type

When separating roles, measure load per layer instead of looking solely at aggregate CPU:

**Ingest:** track events/second, bulk size, pipeline time, failed event count, CPU-heavy processors, and queues/rejections. Complex `grok` pipelines or large `enrich` lookups can require substantial CPU and heap. Check ingest stats:

```http
GET _nodes/stats/ingest?filter_path=nodes.*.name,nodes.*.ingest
```

**Search coordination:** track requests/second, p95/p99 latency, shards hit per query, response size, aggregation reduce time, heap, and circuit breakers. Coordinators need network throughput and enough heap for results gathered from many shards.

**Data tiers:** track disk usage, disk watermarks, IOPS, indexing/search thread pools, merges, refreshes, translogs, shard sizes, and recovery. The hot tier usually needs high write speed; warm/cold balance capacity and historical query serving.

**Master:** track heap, CPU, pending cluster tasks, cluster state publish times, and election logs. Masters should not run heavy pipelines or take direct search traffic if coordination isolation is the goal.

Overview APIs:

```http
GET _nodes/stats/ingest,indices,thread_pool,jvm,fs,process
GET _cat/nodes?v&h=name,roles,cpu,heap.percent,ram.percent,disk.used_percent
GET _cat/allocation?v
GET _cluster/health?level=indices
```

Scale ingest nodes when pipeline processing is the bottleneck; scale coordinators when request coordination/reduce is the bottleneck; scale data tiers when shard-level queries, indexing, or disk are the bottleneck. Never scale one layer just because another layer's CPU is high.

## 9. Security and Traffic Routing

With multiple endpoints, protect each pool with TLS and authentication. Use API keys or user roles with least privilege for producers, search services, and automation. For instance, producers need only write access to a data stream; search services need only read access to relevant indices. Never grant cluster admin privileges to ordinary ingest or search clients.

Key principles:

- Use separate DNS or load balancers for ingest and search, with health checks per node pool.
- Configure sensible timeouts and retries; avoid infinite retries that amplify load when the cluster is overloaded.
- With the Bulk API, handle per-item errors and retry only transient errors.
- Do not expose master nodes directly to external client access.
- Maintain transport TLS for node-to-node communication and HTTP TLS for clients.
- When changing node roles, ensure discovery seeds, firewalls, and security configurations permit the node to join the cluster properly.

## 10. Deploying Role Changes Safely

Node roles are static node settings, and changes typically require a restart. Do not change roles across multiple nodes simultaneously, especially on master-eligible nodes or data nodes holding critical shards.

Controlled change procedure:

1. Record current roles, node ID, shard allocation, cluster health, and node load.
2. Determine new roles and verify the node meets disk, CPU, heap, network, and failure-domain requirements.
3. For data nodes, verify replicas and shard evacuation capability before stopping the node. For master-eligible nodes, check quorum and voting configuration.
4. Update `node.roles` in configuration while keeping matching cluster name, transport TLS, and discovery settings.
5. Restart nodes one by one using a rolling procedure; wait for the node to rejoin, show the right roles, and finish shard recovery before continuing.
6. Update load balancers or client endpoints so traffic reaches the new pool.
7. Monitor ingest latency, search p95/p99, indexing rejections, disk watermarks, cluster health, and pending tasks.

Verify roles after the node joins:

```http
GET _cat/nodes?v&h=name,ip,node.role,master
GET _nodes?filter_path=nodes.*.name,nodes.*.roles
```

If a new node fails to join, do not delete its data path or bootstrap a new cluster as a fix. Check cluster name, transport TLS, discovery, version compatibility, and node logs before retrying.

## 11. Common Design Mistakes

| Mistake | Impact | Fix |
|---|---|---|
| Sending pipeline-heavy ingest to coordinating-only nodes without `ingest` role | Pipeline has no eligible node to execute | Route requests through ingest nodes or keep `ingest` role on receiving nodes |
| Adding ingest nodes while hot data tier stays overloaded | Pipelines are lighter, but indexing still bottlenecks on data nodes | Measure indexing pressure, merges, disk I/O, and expand hot tier if needed |
| Assuming coordinating-only nodes run shard queries | Scaling coordinators while data nodes remain the bottleneck | Monitor query execution and shard-level load on data nodes |
| Using one node for master, ingest, search, and storage in large production | Workload types contend for CPU, heap, and I/O | Split roles based on bottlenecks and SLAs |
| Moving indices to warm/cold with allocation filters conflicting with ILM | Unassigned shards, yellow/red health | Use consistent tier preferences/ILM and check Explain API |
| Cold/frozen tier lacks nodes or snapshot repository | Unable to allocate or serve searchable snapshots | Verify topology, repository, cache, and tier settings before transitioning data |
| Splitting too many tiny node pools | Increases operational cost and complexity | Split only when metrics prove clear benefit |

## 12. Architecture Selection Checklist

- [ ] Classified workloads: ingest pipelines, search coordination, shard-level queries, and storage.
- [ ] Identified required roles: master, ingest, coordinating-only, and data tiers.
- [ ] Selected separate endpoints/load balancers for ingest and search if traffic isolation is needed.
- [ ] Defined hot/warm/cold/frozen tiers based on write frequency, query pattern, retention, and cost.
- [ ] Verified replicas, minimum nodes, failure domains, and allocation awareness per tier.
- [ ] Attached ILM/data stream policies and verified tier preferences.
- [ ] Measured CPU, heap, I/O, latency, queues, ingest stats, and disk before scaling.
- [ ] Prepared a rolling procedure and verified quorum before modifying master roles.
- [ ] Configured TLS, API keys, and least-privilege access per client pool.
- [ ] Verified health, queries, ingest, and recovery capability after shifting traffic.

Separating node roles is effective when tied to measurable workload profiles. Ingest nodes handle preprocessing, coordinating-only nodes route requests and reduce results, data tiers store shards across their lifecycle, and master nodes handle cluster coordination. With clear role division, accurate endpoint routing, and per-tier monitoring, Elasticsearch can scale ingest, search, and storage independently while maintaining stable operations.
