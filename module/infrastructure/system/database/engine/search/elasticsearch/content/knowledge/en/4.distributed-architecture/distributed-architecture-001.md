# Master-eligible, data, ingest, and coordinating node roles

Elasticsearch is a distributed search engine: documents are indexed into **shards**, shards are distributed across **nodes**, and nodes coordinate together to form a **cluster**. To effectively implement full-text search, Query DSL, relevance scoring, aggregations, vector search, shard management, or Java/Spring Data Elasticsearch integration, you first need to understand **what each node is responsible for**.

In the **Distributed Architecture** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, this lesson focuses on four key role groups: **master-eligible**, **data**, **ingest**, and **coordinating**. A single node can take on multiple roles simultaneously, or be designed for a dedicated role in a large cluster.

## 1. From node to cluster: foundational concepts

- **Node:** an Elasticsearch process participating in a cluster, backed by the CPU, heap, memory, disk, and network resources of the machine/VM/container running it.
- **Cluster:** a collection of nodes sharing a common cluster state and coordinating indexing, search, and shard allocation operations.
- **Index:** a collection of documents managed under a logical name, with its own mapping, settings, and shards.
- **Primary shard:** the primary copy of a portion of an index's data; documents are distributed to primary shards according to routing rules.
- **Replica shard:** a copy of a primary shard that increases availability and can share search load.
- **Cluster state:** shared information about nodes, indices, mappings, routing, and administrative components required for nodes to coordinate.

Node roles are declared via the `node.roles` setting in the startup configuration, for example:

~~~yaml
node.name: es-01
node.roles: [ master, data, ingest ]
~~~

This is an example of a **multi-role** node, useful for learning or small deployments. When `node.roles` is omitted entirely, Elasticsearch uses the default set of roles appropriate for the version. When an explicit list is declared, only the roles in that list are assigned, in addition to the request-coordinating capability inherent to every node.

## 2. Map of roles in a cluster

| Role | Common setting | Primary responsibilities | Signals to monitor |
| --- | --- | --- | --- |
| **Master-eligible** | `master` | Can participate in master election and cluster state publication | Stability, sufficient quorum, cluster-state responsiveness |
| **Elected master** | One of the elected master-eligible nodes | Coordinates metadata, cluster state changes, and shard allocation decisions | Cluster state and the cluster's ability to process changes |
| **Data** | `data` or specialized data roles such as `data_hot`, `data_content` | Holds primary/replica shards; executes indexing, search, and aggregations on shards | Disk capacity, I/O, CPU, heap, query load |
| **Ingest** | `ingest` | Executes ingest pipelines on documents before indexing | Processing speed, CPU, processor execution time, pipeline errors |
| **Coordinating** | Present on **every node**, no dedicated role name | Receives requests, routes them, and merges results | CPU, heap, network, and request load |
| **Coordinating-only** | `node.roles: []` | Acts solely as a request coordinator without any of the roles listed above | Gather/aggregation resources, required node count |

The following diagram illustrates how roles typically interact; the actual path can vary depending on the endpoint, pipeline, version, and node selection:

~~~mermaid
flowchart LR
    App["Application / Java Client"] --> C["Coordinating node"]
    C -->|Write with pipeline| I["Ingest node"]
    I -->|Processed document| D1["Data node A: primary shard"]
    D1 -->|Replicate changes| D2["Data node B: replica shard"]
    C -->|Search on shard| D1
    C -->|Search on shard| D2
    D1 -->|Shard results| C
    D2 -->|Shard results| C
    M["Elected master"] -. "Cluster state / shard allocation" .-> D1
    M -. "Cluster state / shard allocation" .-> D2
~~~

The most common misconception: **the master is not a server that must process every search query**. The cluster master manages state and coordinates metadata; data nodes execute most of the shard-level work; the node receiving the request coordinates and merges the results.

## 3. Master-eligible node: participating in cluster management

A **master-eligible node** has `master` in `node.roles`. It can participate in the election mechanism; at any normal point in time, only **one node is the elected master** of the cluster.

The elected master coordinates critical cluster state changes, for example:

1. Updating index metadata and mappings when valid changes occur.
2. Coordinating shard allocation, relocation, and recovery decisions.
3. Handling node join or leave events.
4. Publishing new cluster state versions to the relevant nodes.

A master-eligible node is **not synonymous** with the node currently acting as master. The remaining master-eligible nodes must remain ready to participate in an election when a failure occurs and be able to receive cluster state updates from the elected master.

### 3.1. Election and quorum

Elasticsearch uses a consensus mechanism to maintain a validly elected master. Master election depends on a **majority of the current voting configuration**, and should not be oversimplified as "any two nodes can form a cluster." In a typical architecture with **three voting master-eligible nodes**, the cluster can maintain quorum when one of the three nodes becomes unavailable.

~~~mermaid
flowchart TD
    V["Voting configuration: 3 members"] --> A["es-master-1"]
    V --> B["es-master-2"]
    V --> C["es-master-3"]
    A --> Q{"At least 2 votes?"}
    B --> Q
    C --> Q
    Q -->|Yes| H["Can maintain / elect a valid master"]
    Q -->|No| N["No quorum: cannot elect a new master"]
~~~

Quorum helps prevent two network partitions from both claiming mastership. If a cluster loses quorum, many operations that require updating cluster state cannot proceed; never use tricks that initialize a new cluster to mask a quorum failure in an existing cluster.

### 3.2. Dedicated master-eligible node

In large clusters, certain nodes can be dedicated **exclusively** to the master-eligible role:

~~~yaml
cluster.name: search-prod
node.name: es-master-1
node.roles: [ master ]
~~~

These nodes do not hold data shards and do not execute ingest pipelines. However, **they still have coordinating capability** because every Elasticsearch node can coordinate requests. Since the master is critical to overall cluster stability, **do not intentionally route search traffic, bulk indexing, or heavy aggregations through dedicated masters**. Applications and load balancers should prefer appropriate data nodes or dedicated coordinating nodes.

Not every cluster needs dedicated masters. For labs or very small clusters, nodes combining `master`, `data`, and `ingest` are usually simpler and more resource-efficient.

### 3.3. What is a voting-only node?

A node with `master` and `voting_only` participates in cluster-state elections and acknowledgements, but is **not eligible to become the elected master**:

~~~yaml
node.name: es-voter-3
node.roles: [ master, voting_only ]
~~~

This is a conditional option when designing voting topology and fault tolerance, not a "free" server replacement. A voting-only node still needs to be sufficiently stable, with adequate networking and resources so it does not slow down cluster state publication. Deciding to use it should be based on the actual **voting configuration**, rather than just counting nodes with the master role.

## 4. Data node: executing work on shards

**Data nodes** hold index shards and handle data workloads: indexing documents, querying, filtering, relevance scoring, aggregations, reading/writing Lucene data, and shard recovery. This is typically the group of nodes consuming most of the CPU, heap, I/O, and disk resources in a search system.

Example of a data node without master or ingest roles:

~~~yaml
cluster.name: search-prod
node.name: es-data-1
node.roles: [ data ]
~~~

When writing a document, the request is routed to the **primary shard** responsible for that document; the operation is replicated to the corresponding replica copies according to Elasticsearch's replication mechanism. When searching, each relevant shard is typically served by an appropriate shard copy, after which the coordinating node merges the results.

### 4.1. Primary and replica shards must be placed properly

Suppose an index has **2 primary shards** and **1 replica per primary**:

~~~text
Index: products
  Shard 0: primary P0, replica R0
  Shard 1: primary P1, replica R1

Data node A: P0, R1
Data node B: R0, P1
~~~

A primary and a replica of the **same shard** cannot be placed on the same node. When a node goes down, the cluster can promote a surviving copy to primary depending on cluster state and conditions. This process differs from restoring data from a snapshot: replicas improve availability, whereas snapshots are necessary to recover from many forms of data loss or accidental deletion.

Durability and availability depend on the replica state at the time of failure, allocation configuration, node count, and the ability to maintain quorum for cluster decisions.

### 4.2. Specialized data tier roles

In systems storing logs, metrics, or time-series events, Elasticsearch also supports **data tier roles** for different data management strategies:

| Role | Typical focus | Usage examples |
| --- | --- | --- |
| `data_content` | Less time-dependent content data, typically serving application queries | Product catalogs, articles, documents |
| `data_hot` | Recent data, typically experiencing heavy write and read activity | Newly arriving logs and events |
| `data_warm` | Data with fewer writes but still queried frequently | Recent historical logs |
| `data_cold` | Infrequently accessed data, optimized for storage cost | Older logs queried on demand |
| `data_frozen` | Very rarely queried data, typically using searchable snapshots | Long-term retention with infrequent queries |

Example of a node holding data roles only for content and hot data:

~~~yaml
node.name: es-data-hot-1
node.roles: [ data_hot, data_content ]
~~~

When designing tiers, distinguish the general `data` role from specialized `data_*` roles. If you want indices to allocate across tiers automatically, you must also configure appropriate allocation rules and lifecycle policies; **naming a role alone does not automatically move shards over time**. Support for cold/frozen tiers, searchable snapshots, and storage options also depends on the version, license, and deployment model.

## 5. Ingest node: processing documents before indexing

An **ingest node** has the `ingest` role and executes **ingest pipelines**: a sequence of processors that transform documents before they are written to a shard.

Common use cases:

- Normalizing field names, adding source metadata or ingestion timestamps.
- Extracting or transforming data from logs and events.
- Preparing content for indexing according to a defined mapping.
- Enriching data when supported by processors, connectors, or deployment capabilities.

Example of a dedicated ingest node:

~~~yaml
cluster.name: search-prod
node.name: es-ingest-1
node.roles: [ ingest ]
~~~

An ingest node with the configuration above does not store data shards, though it still has coordinating capability. It is suitable when pipelines consume significant CPU, such as running grok across many logs, complex string processing, or expensive enrichment processors. For small workloads, `ingest` can often be co-located with data nodes to reduce network and operational overhead.

### 5.1. Illustrating an ingest pipeline

This illustrative pipeline adds an `ingest_source` field to indicate that a document passed through processing:

~~~http
PUT /_ingest/pipeline/mark-ingested
Content-Type: application/json

{
  "description": "Mark documents processed by the pipeline",
  "processors": [
    {
      "set": {
        "field": "ingest_source",
        "value": "api"
      }
    }
  ]
}
~~~

Using the pipeline in a write operation:

~~~http
PUT /products/_doc/p-1001?pipeline=mark-ingested
Content-Type: application/json

{
  "name": "Bluetooth Headphones",
  "category": "audio"
}
~~~

Elasticsearch processes the document through the pipeline before indexing it. If the first node receiving the request does not have the `ingest` role and the request requires a pipeline, the cluster must forward the work to a node with ingest capability. Deployment configuration must ensure ingest nodes are available for flows that require pipeline processing.

**Ingest pipelines are not the same as Logstash**: Logstash is a standalone data processing pipeline component that runs outside Elasticsearch; ingest pipelines execute inside Elasticsearch nodes. Choose where to process based on data sources, processors, CPU cost, pipeline complexity, and scalability.

### 5.2. Common ingest pitfalls

1. Pipeline failures caused by missing fields, wrong data types, or unsupported processors.
2. Expensive processors running on data/master nodes can increase latency for other workloads when nodes share multiple roles.
3. Bulk API writes with complex pipelines can consume heavy CPU even when the cluster still has plenty of disk space.
4. Pipelines only process data **at ingestion time**; they do not automatically modify documents that have already been indexed.

You can use `POST /_ingest/pipeline/mark-ingested/_simulate` to test beforehand, and `GET /_nodes/stats/ingest` to inspect per-node pipeline statistics.

## 6. Coordinating node: request coordination point

**Every Elasticsearch node can act as a coordinating node** when receiving a request from a client. This role **is not enabled or disabled by a role name**. Its responsibilities include:

- Parsing and routing requests to the required shards or nodes.
- For search, gathering and combining results from shards; applying the reduce phase.
- For queries returning many hits or large aggregations, managing result-merging overhead and memory on the receiving node.
- Sending the final response back to the application, such as the Java API Client or Spring Data Elasticsearch.

A **coordinating-only** node has an empty role list:

~~~yaml
cluster.name: search-prod
node.name: es-coord-1
node.roles: []
~~~

This node does not take on master, data, or ingest responsibilities, yet it still receives requests, maintains the necessary cluster state, and coordinates distributed tasks. Dedicated coordinating nodes are useful when there are many client services, high query fan-out, or a need to offload aggregation merging from data nodes.

However, **adding coordinating-only nodes does not automatically improve performance**. They also require CPU, heap, and network bandwidth; too many nodes add cluster state maintenance overhead. Measure load before scaling them out.

### 6.1. Search query flow

Suppose an application sends a Query DSL request with `match` and a `terms` aggregation:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "match": { "name": "bluetooth headphones" }
  },
  "aggs": {
    "categories": {
      "terms": { "field": "category.keyword", "size": 10 }
    }
  },
  "size": 10
}
~~~

This query assumes `name` is mapped as `text` and `category.keyword` actually exists as a `keyword` field. If the index uses `category` directly as `keyword`, aggregate on `category` instead of `category.keyword`.

High-level flow:

1. The client sends the request to node A; A becomes the coordinating node for the request.
2. A uses cluster state and routing to determine the relevant shards.
3. A dispatches the query work to an appropriate copy of each shard; data nodes execute the Lucene query, score documents, and compute each shard's partial aggregation.
4. A **reduces/merges** the results, determines the top hits or combined aggregations, and performs the fetch step when appropriate for the search type.
5. A returns the response to the client.

~~~mermaid
sequenceDiagram
    participant App as Java / Spring App
    participant C as Coordinating node
    participant D1 as Data node A
    participant D2 as Data node B
    App->>C: GET /products/_search
    C->>D1: Query shard 0
    C->>D2: Query shard 1
    D1-->>C: Top hits + partial aggregations
    D2-->>C: Top hits + partial aggregations
    C->>C: Merge / reduce
    C-->>App: Search response
~~~

The diagram simplifies the query/fetch phases. Actual search execution also depends on routing, selected shard copies, query types, and optimizations in the Elasticsearch version. The key takeaway is that **the coordinating node gathers and merges results** while **data nodes execute the search on shards**.

### 6.2. Document write flow

A document write path can look like:

~~~text
Java Client
  -> receiving node (coordinating)
  -> ingest node (if a pipeline is required)
  -> data node holding the primary shard
  -> data nodes holding the corresponding replicas
  -> write response
~~~

The receiving node does not need to hold the target shard. This explains why clients can connect through multiple nodes and still write the right document using the same index and ID. Write completion, active shard copy requirements, refresh, and when a document becomes searchable are distinct concepts; Elasticsearch provides **near real-time search**.

## 7. Choosing roles by deployment scale

There is no single layout that fits every cluster. The patterns below illustrate design principles only:

| Pattern | Reference role assignment | When appropriate | Trade-offs |
| --- | --- | --- | --- |
| **Single-node learning** | `[master, data, ingest]` | Installing Elasticsearch, testing REST APIs, indexing, search | No fault tolerance for node loss |
| **Small cluster** | Several nodes combining `master, data, ingest` | Need distribution while prioritizing simplicity | Master can be impacted by write/search load |
| **Large, dedicated cluster** | Dedicated master-eligible; dedicated data nodes; ingest as needed; coordinators by load | Many shards, bulk indexing, heavy pipelines and queries | Higher resource cost and operational complexity |
| **Observability / time-series data** | Dedicated masters, data tiers, ingest if heavy pipelines, coordinators when needed | Logs, metrics, traces, and lifecycle management | Requires retention, allocation, and tier cost planning |

Example role configurations **for reading and comparison**, not a complete production-ready cluster:

~~~yaml
# nodes 1, 2, 3: each node has its own config file and node.name
node.roles: [ master ]

# data node serving content and hot data indices
node.roles: [ data_content, data_hot ]

# dedicated ingest
node.roles: [ ingest ]

# dedicated coordinator
node.roles: []
~~~

Each block represents a **different node type**; do not paste all four `node.roles` lines into a single file. Each node must also be properly configured for `cluster.name`, discovery, networking, TLS, access control, volumes, and capacity.

### 7.1. Practical design rules

**Provision enough master-eligible nodes for quorum.** A stable master helps the cluster manage metadata and shard allocation. In deployments requiring high availability, three stable, fault-isolated master-eligible nodes are a common choice, though you must still verify the actual voting configuration.

**Separate ingest when pipelines create bottlenecks.** If data node CPU spikes during log parsing or event processing, consider dedicated ingest nodes. Only split them out when metrics show it is necessary.

**Scale data nodes according to data and query load.** Watch disk capacity, shard count, heap, I/O, search load, and replicas. Do not treat adding nodes as a cure-all for inefficient mappings or queries.

**Scale coordinating nodes according to fan-out and reduce load.** Monitor CPU/heap/network, request volume, aggregations, and p95/p99 latency. Avoid sending application traffic to dedicated masters when better options exist.

**Organize failure domains.** Across multiple machines, consider zone placement/awareness, distributing master voters and shard replicas so a single machine or zone failure does not compromise both quorum and data.

## 8. Inspecting active roles with Elasticsearch APIs

With proper permissions and TLS/HTTP endpoints configured, you can use these read-only APIs:

~~~http
# List nodes, roles, and the current elected master
GET /_cat/nodes?v&h=name,ip,node.role,master,heap.percent,cpu

# Node roles and names in JSON format
GET /_nodes?filter_path=nodes.*.name,nodes.*.roles

# Cluster health: primary/replica shard status
GET /_cluster/health

# Shard locations and primary/replica distinction
GET /_cat/shards?v

# Per-node ingest pipeline statistics
GET /_nodes/stats/ingest
~~~

When reading the output:

- In `_cat/nodes`, the indicator in the `master` column shows which node is currently the elected master; the `node.role` column shows the roles, though the single-letter codes may need to be checked against your Elasticsearch version.
- In `_nodes`, the `roles` array is clearer for verifying dedicated master, ingest, data, or coordinating-only nodes.
- `_cat/shards` helps verify how primary and replica shards are distributed; replicas are not guaranteed to be present if the cluster lacks nodes or hits allocation constraints.
- `_cluster/health` indicates cluster status, but `green` alone does not prove good search performance or that data is backed up.

Grant appropriate cluster monitoring read permissions to operators and monitoring apps. The CAT API is intended for human inspection; automated systems should prefer JSON APIs and structured metrics.

## 9. Practice: reasoning through node failures

Suppose a cluster has three master-eligible nodes, two data nodes holding primaries and replicas, and one dedicated ingest node. Consider each scenario:

| Incident | Possible impact | What to check |
| --- | --- | --- |
| Elected master leaves the cluster | Remaining voters with quorum can elect a new master | Voting configuration, election logs, network stability |
| Loss of voting configuration quorum | Cannot elect a new master and many cluster state changes are blocked | Connectivity between voters, surviving nodes, avoid improper bootstrapping |
| One data node disconnects | Replicas may be promoted; some shards may become unavailable | Primary/replica placement, shard health, storage |
| The only dedicated ingest node fails | Requests requiring ingest pipelines may fail or go unprocessed | Remaining ingest capacity, pipeline stats, and logs |
| Coordinating-only node fails | Requests routed through that node fail; clients can fail over to other nodes if configured | Endpoints, load balancer, client retry/timeout settings |
| High data node CPU during aggregations | Increases per-shard latency, potentially extending coordinator wait time | Query profile, shard layout, heap, CPU, and slow logs |

System fault tolerance does not depend on roles alone: you must consider **quorum, shard replicas, network infrastructure, client routing, capacity, and recovery policies** together.

## 10. Common misconceptions

**Misconception 1: Every request passes through the elected master.** In reality, requests are typically sent to an appropriate cluster node; the receiving node acts as coordinator while data nodes execute shard work. The master coordinates cluster metadata.

**Misconception 2: A node without `data` cannot receive requests.** Every node can coordinate requests. A node with `node.roles: []` is coordinating-only and still consumes heap, network, and maintains cluster information.

**Misconception 3: `master-eligible` and `elected master` are the same.** Multiple nodes can be eligible for election, but normally only one is the elected master at any time.

**Misconception 4: Having replicas is enough to replace snapshots.** Replicas provide high availability for shards; accidental deletions, logic bugs, or widespread failures still require snapshots and restore procedures.

**Misconception 5: Splitting every role is always faster.** Separating roles adds node, connection, data transfer, cluster-state, and operational overhead. For small workloads, multi-role nodes are often sensible; for large workloads, specialization should be driven by measurements.

**Misconception 6: Changing `node.roles` and restarting is always safe.** When repurposing a node that already holds data or metadata, Elasticsearch performs data path checks to prevent starting in an invalid state. Changing from a data node to master-only or coordinating-only requires shard migration and repurposing procedures according to your version's documentation; never edit it arbitrarily on a production cluster.

## 11. Self-practice questions and exercises

1. **A cluster has only 1 master-eligible node and 5 data nodes.** If the master-eligible node stops, why can't the 5 running data nodes automatically elect a master? How would you arrange roles to increase availability?
2. **An application has a high write rate and an ingest pipeline with many processors.** CPU spikes and data node heap is under pressure. Which metrics would you measure before deciding to split out ingest nodes?
3. **An aggregation query needs to read many shards.** Identify the work done by data nodes versus the coordinating node, and explain why the coordinator also needs sufficient resources.
4. **An index has 2 primaries, 1 replica per primary, and 2 data nodes.** Draw a valid shard placement; describe the conditions for the cluster to continue serving data when one node is lost.
5. **A node has `node.roles: []`.** Can it receive `GET /_search`? Why does this node still need heap and networking?
6. **A node has `[master, voting_only]`.** Can this node be elected as the elected master? What does it contribute to the consensus mechanism?

## 12. Key takeaways

When designing distributed Elasticsearch, match each role to its proper responsibility:

- **Master-eligible:** participates in cluster management and consensus; the **elected master** coordinates cluster state.
- **Data:** stores and processes primary/replica shards; performs most indexing, search, and aggregation work.
- **Ingest:** processes documents in pipelines before indexing.
- **Coordinating:** available on every node, receives/routes requests and merges results; `node.roles: []` creates a coordinating-only node.

These boundaries help you diagnose incidents accurately and choose a topology matched to real load. They also form the foundation for subsequent topics: shard allocation, Query DSL, query optimization, data tier management, backups, security, and integrating Elasticsearch into Java/Spring Data Elasticsearch applications.
