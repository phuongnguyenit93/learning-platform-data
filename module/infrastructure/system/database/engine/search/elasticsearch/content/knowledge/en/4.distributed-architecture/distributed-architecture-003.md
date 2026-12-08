# Primary shards and replica shards in data distribution

## Lesson objectives

In the **Distributed Architecture** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, primary shards and replica shards are two foundational concepts for understanding how Elasticsearch stores, searches, and preserves data when a node fails.

After this lesson, you will be able to:

1. Distinguish **data partitioning** via primary shards from **data replication** via replica shards.
2. Explain the relationships among an Elasticsearch index, shard group, shard copy, Lucene index, and node.
3. Describe the path of a write operation and a search query across shards.
4. Calculate shard copy counts, identify `green`, `yellow`, and `red` scenarios, and explain role promotion when a primary fails.
5. Configure `number_of_shards` and `number_of_replicas`, inspect shard placement, and experiment with changing replica counts in a lab.
6. Evaluate trade-offs in storage capacity, read/write throughput, fault tolerance, and the limitations of replicas compared to snapshots.

This lesson focuses on data distribution mechanisms. Mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, query optimization, security, backups, and Java/Spring Data Elasticsearch integration build on these concepts in deeper lessons.

## 1. Starting from index, shard, and node

An **Elasticsearch index** is a logical collection of documents with its own mapping and settings. Elasticsearch divides an index into **primary shards**. Each primary shard holds a portion of the index's documents and is backed underneath by a **Lucene index**. Elasticsearch can maintain **replica shards**, which are copies of those data partitions.

A **node** is an Elasticsearch process participating in a cluster. Nodes with a data role can store shard copies; nodes may also carry other roles, such as participating in cluster management or coordinating queries, depending on configuration.

| Term | Scope | Key takeaway |
|---|---|---|
| **Index** | Logical collection of documents | For example `products`; applications query via the index name |
| **Primary shard** | One data partition of an index | Each logical document is routed to one primary shard |
| **Replica shard** | Copy of a primary shard | Holds the same logical data slice as its corresponding shard |
| **Shard group** | All copies of the same partition | Includes the primary and replicas sharing the same shard ID |
| **Shard copy** | One physical instance of a shard group | Currently holds either the primary or replica role |
| **Lucene index** | Storage and search engine inside a shard copy | Consists of segments and structures such as inverted indices |
| **Node** | Elasticsearch process in the cluster | Can hold multiple shard copies from different shard groups |

Example of an index with **2 primary shards and 1 replica per primary**:

- Shard group **0**: one `P0` and one `R0`, containing the same logical subset of documents belonging to partition 0.
- Shard group **1**: one `P1` and one `R1`, containing the same logical subset of documents belonging to partition 1.
- A total of **4 shard copies**, but only **2 independent data partitions**.

One possible allocation across three nodes:

```mermaid
flowchart TD
    IDX["Index: es-lab-distribution-003"] --> G0["Shard group 0"]
    IDX --> G1["Shard group 1"]
    G0 --> P0["P0: primary — Node A"]
    G0 --> R0["R0: replica — Node B"]
    G1 --> P1["P1: primary — Node B"]
    G1 --> R1["R1: replica — Node C"]
```

This diagram is **illustrative**, not a guarantee that Elasticsearch will pick these exact nodes. The shard allocator also evaluates constraints such as node roles, disk resources, load balancing, and fault domains.

**Important rule:** Elasticsearch does not place two shard copies of the same shard group on the same node. Thus, `P0` and `R0` must live on different nodes, as must `P1` and `R1`. A node can still hold shard copies belonging to *different shard groups*, like `R0` and `P1` on Node B in the diagram.

## 2. How do primary shards partition data?

### 2.1. Each document belongs to one primary shard

Suppose the `products` index has two primary shards. When an application writes documents with `_id` values `p01`, `p02`, `p03`, and `p04`, Elasticsearch picks **one** primary shard responsible for each document.

You cannot assume `p01` always goes to shard 0, `p02` always goes to shard 1, or that documents are distributed round-robin. Elasticsearch uses a **routing** mechanism based on the routing value and index parameters; the exact calculation also involves `number_of_routing_shards` and other settings. By default, routing uses the document's `_id`. If the application supplies custom routing, that value determines the target shard.

Conceptual flow:

```mermaid
flowchart LR
    A["Document + _id / routing"] --> B["Elasticsearch computes target shard"]
    B --> P0["Primary shard 0"]
    B --> P1["Primary shard 1"]
    P0 --> R0["Replica of shard 0"]
    P1 --> R1["Replica of shard 1"]
```

The arrows from shard selection to `P0` and `P1` represent **two mutually exclusive alternatives**: a given document enters one shard group, and that shard group's data is then replicated to its replicas. A document is never written independently to both primary shards.

### 2.2. What benefits does data partitioning provide?

- **Distributed storage:** partitions can reside on different data nodes, allowing an index to grow larger than the capacity of a single node.
- **Query parallelization:** a search query can execute across multiple shard groups.
- **Write load distribution:** documents are routed to different primary shards; depending on the write pattern, primaries can process work across different nodes.

However, increasing primary shard counts does not guarantee faster queries. Too many shards increase metadata, resource, and query coordination overhead; overly large primary shards can make recovery or data balancing harder. Measure against your actual data volume and workload.

### 2.3. Limitation on configuring primary shard count

`index.number_of_shards` is set at index creation time and **cannot be modified directly** via standard settings updates. If you need to change how data is partitioned, review appropriate procedures such as **reindex**, **split**, or **shrink**, each with its own preconditions and impact.

Do not confuse `number_of_shards` with node count: a three-node cluster can hold an index with just one primary shard, or an index with more primary shards than nodes. Shard count and node count are separate decisions.

## 3. Why do replica shards copy data?

### 3.1. A replica holds a logical copy of one primary shard

With `number_of_replicas: 1`, each primary shard has **one additional replica shard**. With `number_of_replicas: 2`, each primary has **two additional replicas**. A replica does not hold a new slice of the index's data; it stores a copy of the data slice managed by its corresponding primary.

For example, two primaries split the index's documents into parts A and B:

| Shard group | Logical data | Copies when 1 replica is configured |
|---|---|---|
| 0 | Part A | `P0` and `R0`, both holding Part A data |
| 1 | Part B | `P1` and `R1`, both holding Part B data |

**Consequence:** increasing replicas **does not increase the total logical document count** of an index. If an index has 1,000 documents and 1 replica per primary, a proper `_count` query should count roughly 1,000 logical documents visible to search, not 2,000 just because there are two copies.

### 3.2. Two main purposes of replicas

**Availability:** when a node holding a shard's primary fails, Elasticsearch can promote a validly synchronized replica to the primary role. When the cluster stabilizes, Elasticsearch can create a new replica to restore the desired redundancy level.

**Read serving capacity:** for many queries, Elasticsearch can choose either the primary *or* a replica of each shard group to execute the query. Under high query concurrency, shard copies spread across multiple nodes can help share search load.

Replicas also incur costs: extra storage space, synchronization traffic, CPU, I/O, and memory resources for shard copies. A replica is **not** an isolated backup with an independent history.

### 3.3. Shard copy count formula

Let `P` be the number of primary shards and `R` be the number of replicas **per primary**:

\[
\text{Total shard copies} = P \times (1 + R)
\]

| Primaries `P` | Replicas/primary `R` | Total copies | Logical data partitions |
|---:|---:|---:|---:|
| 1 | 0 | 1 | 1 |
| 1 | 1 | 2 | 1 |
| 2 | 1 | 4 | 2 |
| 3 | 2 | 9 | 3 |
| 5 | 1 | 10 | 5 |

If a shard group requires `R + 1` copies, in principle at least `R + 1` eligible data nodes are needed to place them on separate nodes. **Having enough nodes does not guarantee allocation**: disk space, data tiers, shard allocation filtering, zone awareness, and other constraints can still leave some replicas unassigned.

## 4. Write path: primary processes first, replicas follow

Suppose a client sends a request:

```http
PUT /products/_doc/p01
{
  "title": "Learning Elasticsearch",
  "category": "search"
}
```

Overview of the write flow using the primary:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Coordinating node
    participant P as Primary shard
    participant R as Replica shard

    C->>E: PUT /products/_doc/p01
    E->>P: Route operation to target primary
    P->>P: Validate and execute index operation
    P->>R: Replicate operation to valid replicas
    R-->>P: Report processing status
    P-->>E: Write result and shard info
    E-->>C: Index response
```

Key steps:

1. The receiving node determines the target shard via routing and forwards the operation to the shard group's authoritative primary.
2. The primary executes the write, managing operation ordering and state. Elasticsearch uses mechanisms such as sequence numbers and primary terms to track operations and support recovery.
3. Required data/operations are replicated to eligible replicas according to the replication mechanism of the running version and configuration.
4. The client receives the result, where `_shards` metadata indicates how many shard copies succeeded or failed for the operation.

Do not treat the diagram as a guarantee about byte ordering on disk, refresh timing, or that every replica must finish writing before returning a response. Write durability details, translog behavior, and acknowledgement conditions depend on configuration and cluster state.

### 4.1. `wait_for_active_shards` checks preconditions

Some write APIs support `wait_for_active_shards`, for example:

```http
PUT /products/_doc/p01?wait_for_active_shards=all
{
  "title": "Learning Elasticsearch",
  "category": "search"
}
```

This parameter specifies the number of active shard copies required **before proceeding** with the write. In many default configurations, the effective value is `1`, requiring an active primary; `all` requires all configured shard copies to be active before starting.

Understand this accurately: `wait_for_active_shards` checks the **availability** of shard copies before execution; it does not guarantee replication will succeed on all copies or replace backups. When an operation times out or a replica fails, examine both the operation response and shard status.

### 4.2. Write success differs from immediate search visibility

Elasticsearch is a **near real-time** search system. Even after the primary and replicas have accepted an update, a `_search` query may not see the document until a refresh makes the changes searchable. Different shard copies may refresh at slightly different moments within a short window.

For labs requiring predictable results, you can use:

```http
POST /products/_refresh
```

or the `refresh=wait_for` option on appropriate write APIs. In high-throughput applications, avoid forcing a refresh per request, as it increases segment overhead and hurts write throughput.

## 5. Read path: searching one shard copy per group

Suppose an index has two shard groups, `0` and `1`, each with one primary and one replica. When a client sends:

```http
GET /products/_search
{
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  }
}
```

The coordinating node typically performs these steps:

1. Identifies the shard groups relevant to the index and query. With appropriate routing, the shard scope can be narrowed.
2. Selects **one appropriate shard copy for each shard group** to execute that shard's search work. The chosen copy may be a primary or a replica.
3. Sends the query to the chosen copies; each copy uses its Lucene index and segments to find matching hits.
4. Merges and sorts results across shard groups; normal searches also include a phase to fetch the requested fields.
5. Returns the logical result set to the client. A document present on both primary and replica is never counted as two documents in a single search result.

```mermaid
flowchart TD
    Q["GET /products/_search"] --> CO["Coordinating node"]
    CO --> G0["Select one copy of shard group 0"]
    CO --> G1["Select one copy of shard group 1"]
    G0 --> S0["Lucene search on chosen copy"]
    G1 --> S1["Lucene search on chosen copy"]
    S0 --> M["Merge hits / aggregations / sort"]
    S1 --> M
    M --> RESP["Response returned to client"]
```

Elasticsearch selects shard copies based on multiple factors, including availability and execution health. Do not assume every query always runs on primaries or distributes uniformly across all replicas.

### Do replicas make search faster?

Replicas **can** improve search throughput under high concurrency because multiple copies can split read load. However, adding replicas on nodes starved for CPU/RAM/I/O, or without enough concurrent queries to utilize them, may not reduce single-request latency. More primary shards can also enable parallelism, but increase fan-out, result merging, and heap overhead.

Performance evaluation must account for index size, query volume, concurrency, node count, CPU, RAM, disk speed, caching, and actual shard count.

## 6. When a node or shard fails

### 6.1. Primary lost while a valid replica survives

Returning to the earlier example layout:

| Node | Stored shard copies |
|---|---|
| A | `P0` |
| B | `R0`, `P1` |
| C | `R1` |

If **Node A** goes down:

1. The cluster detects that the node is no longer participating via cluster management.
2. Copy `R0` on Node B can be **promoted** to the new primary for shard group 0 if eligible and validly synchronized.
3. `P1` remains active on Node B; `R1` remains on Node C.
4. Elasticsearch can allocate a new replica for group 0 when an eligible node and resources are available.

Failure detection, role promotion, and recovery can cause temporary disruption. Replica counts are not a promise that every request succeeds with zero latency during failover.

### 6.2. Replica lost

If only `R1` on Node C is lost, `P1` can still accept writes and serve reads. However, shard group 1 loses redundancy. The index may transition from `green` to `yellow` until the replica is reallocated and recovered.

### 6.3. All copies of a shard group lost

If no valid shard copy remains for a partition, that shard group's primary cannot operate. The index may enter the `red` state; part of the index's data is unavailable. Depending on the situation and recovery mechanisms, some operations may fail or return incomplete results. If no copies of the data remain and no appropriate snapshot exists, permanent data loss is possible.

### 6.4. Interpreting health by shard allocation

| Status | Main condition | What to inspect |
|---|---|---|
| **`green`** | All configured primary and replica shards are active | Does not guarantee fast queries or existing backups |
| **`yellow`** | All primaries are active, but at least one replica is unassigned/inactive | Node count, replica count, allocation constraints |
| **`red`** | At least one primary is inactive | Which shard lost its primary, recovery options, and affected data |

Health reflects shard allocation; it does not directly equate to query correctness, hardware health, or backup readiness.

### 6.5. Why is a single-node cluster often `yellow`?

An index with `1 primary + 1 replica` requires at least two eligible data nodes to place the two copies on separate nodes. With only one node, the primary can be `STARTED` while the replica remains `UNASSIGNED`; the index is typically `yellow`.

For a single-node lab, explicitly setting `number_of_replicas: 0` lets the index reach `green` when the primary is active. This provides **no node-loss fault tolerance**. A `green` status on one index also does not make the entire cluster `green` if other indices still have unassigned shards.

## 7. Hands-on: observing primaries and replicas via REST API

The commands below use **Kibana Dev Tools Console** syntax; you can translate them to cURL or an HTTP client with appropriate endpoints, TLS, and authentication. This assumes permissions to create indices and write data in a practice cluster.

The index name used here is `es-lab-distribution-003`. Before creating it, check if the index already exists; if it is in use, change the name consistently throughout the lab rather than deleting existing data.

### Step 1 — Verify the cluster and initial state

```http
GET /
GET /_cluster/health
GET /_cat/nodes?v=true
```

Note `cluster_name`, Elasticsearch version, `number_of_data_nodes`, and `status`. If your environment has only one node, seeing unassigned replicas in subsequent steps is expected behavior, not necessarily an application error.

Check the index name:

```http
HEAD /es-lab-distribution-003
```

If the index does not exist, the API typically returns `404`; permission errors may require checking identity and privileges before drawing conclusions.

### Step 2 — Create an index with two primaries and one replica per primary

```http
PUT /es-lab-distribution-003
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

The index has **2 shard groups**, each requiring **2 shard copies**, totaling **4 copies** when fully allocated. Two primaries represent two data partitions; two replicas do not create additional partitions.

Verify the actual mapping and settings:

```http
GET /es-lab-distribution-003/_settings
GET /es-lab-distribution-003/_mapping
```

`index.number_of_shards` should be `2` and `index.number_of_replicas` should be `1`. Other default settings may appear in the response.

### Step 3 — Inspect shard locations and status

```http
GET /_cluster/health/es-lab-distribution-003
GET /_cat/shards/es-lab-distribution-003?v=true
```

Observe the key fields:

- `index`: index name.
- `shard`: shard ID, `0` or `1` in this example.
- `prirep`: `p` means primary, `r` means replica.
- `state`: e.g., `STARTED`, `INITIALIZING`, `RELOCATING`, or `UNASSIGNED`.
- `node`: where the shard copy is currently allocated, if assigned.

**Two valid lab outcomes:**

| Environment | Observable result | Interpretation |
|---|---|---|
| Cluster with at least two eligible data nodes and sufficient resources | 4 copies may be `STARTED`; index `green` | Each group's replica is placed on a different node from its primary |
| Single data node cluster | 2 primaries typically `STARTED`, 2 replicas `UNASSIGNED`; index `yellow` | Elasticsearch does not place a group's primary and replica on the same node |

Even with two or more data nodes, replicas are not guaranteed to allocate: data tiers, disk watermarks, node filters, and allocation awareness can still block placement. Read actual output instead of assuming a fixed state.

To explain an unassigned replica, such as the replica of shard 0 in a single-node cluster:

```http
POST /_cluster/allocation/explain
{
  "index": "es-lab-distribution-003",
  "shard": 0,
  "primary": false
}
```

The response details why allocation was rejected or delayed. Only run this request when the selected copy has an issue to diagnose; exact messages vary with cluster state and allocation policies.

### Step 4 — Ingest five test documents

`_bulk` expects **NDJSON** content, where each `index` operation consists of an action line and a document line. Ensure the final line ends with a newline character.

```http
POST /es-lab-distribution-003/_bulk
{"index":{"_id":"p01"}}
{"sku":"ES-001","title":"Elasticsearch distributed indexing","category":"search","created_at":"2026-09-01"}
{"index":{"_id":"p02"}}
{"sku":"LC-002","title":"Apache Lucene and shards","category":"search","created_at":"2026-09-02"}
{"index":{"_id":"p03"}}
{"sku":"JV-003","title":"Spring Data Elasticsearch","category":"application","created_at":"2026-09-03"}
{"index":{"_id":"p04"}}
{"sku":"QD-004","title":"Query DSL in Elasticsearch","category":"search","created_at":"2026-09-04"}
{"index":{"_id":"p05"}}
{"sku":"AG-005","title":"Aggregation with Java","category":"application","created_at":"2026-09-05"}

```

Check the `errors` field and `items[]` entries in the Bulk response. An HTTP `200` at the request level does not guarantee every item succeeded; if `errors: true`, inspect `items[].index.error`.

Because fixed `_id` values are used with `index` actions, re-running the same payload updates those logical documents. This example assumes a fresh index containing no data other than these five documents.

Wait for search visibility by refreshing the lab index:

```http
POST /es-lab-distribution-003/_refresh
```

In real write-heavy environments, you generally do not call a forced refresh after every request.

### Step 5 — Check document count regardless of replica count

```http
GET /es-lab-distribution-003/_count
```

With five successful items in a fresh index, the expected `count` is **5**. Even though the index has 2 primaries and 1 replica per primary, the result is **not** 10. Replicas hold copies for availability and querying; they do not create additional logical documents.

Try searching:

```http
GET /es-lab-distribution-003/_search
{
  "size": 10,
  "_source": ["sku", "title", "category"],
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  }
}
```

With this dataset, IDs `p01`, `p03`, and `p04` are expected to match. Exact ordering and `_score` values can vary depending on analyzers, term statistics, scoring configuration, and current state. Check only the hit count and ID set to verify core behavior.

Try an aggregation by category:

```http
GET /es-lab-distribution-003/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
```

Expected logical result: bucket `search` has `doc_count = 3` and bucket `application` has `doc_count = 2`, not doubled by replicas. Aggregations run across data partitions and combine into a single result for the client.

### Step 6 — Change replica count and observe

Replica count is a dynamically adjustable setting:

```http
PUT /es-lab-distribution-003/_settings
{
  "index": {
    "number_of_replicas": 0
  }
}
```

Then:

```http
GET /_cluster/health/es-lab-distribution-003
GET /_cat/shards/es-lab-distribution-003?v=true
```

The index now has 2 primary copies and no replicas. On a single-node environment, the health of **this lab index alone** can change from `yellow` to `green` when both primaries are active. At the same time, the index has no replicas left to promote if that node is lost.

When the cluster has enough suitable data nodes and you want to restore the lesson's configuration:

```http
PUT /es-lab-distribution-003/_settings
{
  "index": {
    "number_of_replicas": 1
  }
}
```

Elasticsearch will attempt to recreate replicas for the shard groups. Wait for allocation/recovery to finish, then check health and `_cat/shards`. With only one node, returning to `1` will normally turn the index `yellow` again.

**Scope limit:** only change settings on the lab index you own. Do not modify replica counts on shared indices or other systems just to change the cluster health color.

## 8. Designing shard allocation in real environments

### 8.1. Choosing primaries and replicas for different goals

| Goal | Role of primary | Role of replica |
|---|---|---|
| Hold data exceeding one node | Partitions data across shards that can sit on different nodes | Copies partitions; does not increase logical capacity |
| Increase write capacity | Allows partitions to accept writes across different primaries | Must also process replicated writes, adding write cost |
| Increase concurrent search capacity | Multiple partitions can be searched in parallel | Multiple copies can share read load |
| Survive single-node failure | A lost primary needs another copy to take over | A valid replica can be promoted |
| Optimize disk space | Total data size is spread across primaries | Requires additional storage for copies |
| Recover from accidental deletion | Logical deletes affect primary data | Deletes are also reflected on replicas; snapshots are needed |

There is no universal optimal setting for every index. Consider per-shard size, document volume, query patterns, ingest rate, node/zone count, heap, target latency, and recovery objectives.

### 8.2. Node distribution differs from fault-domain distribution

Primaries and replicas cannot share a node, but if all nodes sit on the same physical host, rack, or availability zone, an infrastructure outage can still impact multiple copies simultaneously. In production, configure and verify **allocation awareness** / **forced awareness** policies or appropriate zone management mechanisms to spread copies across fault domains.

Even with one replica, losing two nodes holding both copies of the same shard group simultaneously can make that partition unavailable. Replicas are built to improve availability, not eliminate recovery planning.

### 8.3. Replicas do not replace snapshots

Replicas and snapshots answer two different questions:

- **Replica:** if a shard copy or node fails, the cluster has another copy to continue serving or recover.
- **Snapshot:** stores data state in a managed repository, allowing restoration according to retention policies after accidental deletion, cluster corruption, or major disasters.

Logical changes, including accidental document deletions, can replicate to replicas. Therefore, having replicas does not mean an older version remains available for recovery. Dedicated administration and backup lessons cover snapshot/restore mechanisms separately.

### 8.4. Shards in systems with Query DSL, aggregations, and vector search

Shards determine **where data and query work are distributed**; mappings determine **how fields are indexed**. Each shard copy uses Lucene to handle text search, data structures for filtering/aggregations, and structures suited for vector search.

For Query DSL, the coordinating node gathers results from relevant shards. For aggregations, the system can compute local shard results and then merge them. For relevance algorithms like BM25 or approximate vector search, data distribution and multi-shard querying can affect scores, cost, and result ordering. Consequently, changing primary shard count is not a simple way to "improve relevance quality"; evaluate changes with proper tests.

In Java or Spring Data Elasticsearch applications, most index/search operations happen via the Elasticsearch client/API. The application does not pick a primary node per document itself, but it needs to understand routing, document identifiers, refresh semantics, and cluster state to design reliable read/write flows.

## 9. Common misunderstandings

| Incorrect or incomplete statement | Accurate understanding |
|---|---|
| "Two primaries, one replica means three shards." | There are 2 primary shards **and 2 replica shards**, totaling 4 shard copies. `number_of_replicas` is the replica count *per primary*. |
| "Documents are written to every primary shard." | Each document is routed to one shard group, then replicated to that group's replicas. |
| "A replica is another partition of the data." | A replica stores a logical copy of the data in its corresponding primary shard. |
| "Having replicas doubles `_count`." | Count/search reflects logical documents and never double-counts copies of the same shard group. |
| "Every node holds a replica of every primary." | Allocation depends on replica count, eligible nodes, and constraints; not every node holds every shard. |
| "A single-node cluster with a `yellow` index cannot be searched." | If all primaries are active, searches can still run; unassigned replicas mean lost redundancy. |
| "Losing a primary loses the entire index." | A validly synced replica can be promoted for that shard group; the impact depends on the scenario. |
| "A `green` index means you have backups." | Green only describes allocation, not snapshots or recoverability from accidental deletion. |
| "Adding replicas always makes every query faster." | Replicas typically help concurrent read throughput at the cost of storage and replication overhead; benchmark first. |
| "You can update primary count via `PUT _settings` like replicas." | `number_of_shards` cannot be changed directly; appropriate procedures like reindex/split/shrink are required. |
| "`wait_for_active_shards=all` guarantees data is backed up." | It requires active copies before writing; snapshots and data durability are separate concerns. |

## 10. Self-check questions

1. An index has `3 primary shards` and `2 replicas` per primary. How many total shard copies are there? How many shard groups?
2. A cluster has only one data node, and an index has `2 primaries` and `1 replica`. Why is the index typically `yellow` even though both primaries are active?
3. In a three-node layout, Node A holds `P0` and Node B holds `R0`. If Node A is lost, what can happen to `R0`?
4. An index holds 5 logical documents with one replica per primary. Should `_count` return 5 or 10? Why?
5. Through what mechanism can adding replicas increase concurrent query capacity? Why does it not guarantee a single query runs faster?
6. If an application sends custom routing, can you assume documents are placed in shards based solely on the last digit of `_id`?
7. How do `number_of_shards` and `number_of_replicas` differ in their ability to change settings?
8. Why are replicas not a recovery mechanism when someone accidentally deletes all data?
9. In `_cat/shards`, what do `p`/`r` and `UNASSIGNED` help diagnose?
10. When deploying across multiple availability zones, is placing primaries and replicas on different nodes enough to guarantee surviving a full-zone outage?

**Suggested answers:**

1. `3 × (1 + 2) = 9` shard copies; **3 shard groups**.
2. A primary and replica of the same shard group cannot reside on the same node, so replicas have nowhere to allocate.
3. A validly synchronized replica can be promoted to the new primary as the cluster handles failover.
4. **5**, because copies do not increase the logical document count.
5. The cluster can distribute multiple queries across different shard copies; resources and coordination still govern individual query latency.
6. **No**; routing follows Elasticsearch's algorithm and configuration, and custom routing must also be accounted for.
7. Primary count cannot be changed directly via regular settings updates; replica count can be changed dynamically.
8. Deletes are replicated to replicas; snapshot/restore is required to recover a saved state.
9. Identifying the primary/replica copies of each shard group and which copies are unassigned.
10. **Not enough**; you must configure and verify fault-domain (zone/rack) allocation alongside a recovery plan.

## 11. Remember

**Primary shards answer "which partition does a document belong to?", while replica shards answer "how many copies does that partition have to serve queries and survive failures?"** Every logical document belongs to one shard group; within the group, one copy serves as primary alongside the configured number of replicas. Elasticsearch coordinates routing, replication, allocation, and failover to operate as a distributed search system built on Lucene.

As you practice the upcoming lessons of `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, inspect **primary count**, **replica count**, **shard placement**, **cluster/index health**, and **query results** before drawing conclusions about correctness or performance. That information forms the basis for designing mappings, Query DSL, aggregations, vector search, query optimization, security, backups, and Java/Spring Data Elasticsearch integrations in a real cluster.
