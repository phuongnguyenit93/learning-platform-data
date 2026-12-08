# Document, Field, Index, Shard, Replica, Node, and Cluster in Elasticsearch

## 1. The Big Picture

In the **Overview** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, we build a mental model of how Elasticsearch stores and searches data. This forms the foundation for learning indexing, full-text search, mapping, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard management, query optimization, security, backups, and integration with Java or Spring Data Elasticsearch.

Suppose an e-commerce platform needs to search products by name, filter by category, and count products per brand. Data might include products like “Tai nghe Bluetooth không dây” with name, description, brand, price, and in-stock status. Elasticsearch represents each product as a **document**, each attribute as a **field**, groups documents in an **index**, and divides an index into **shards**. Shards can have **replicas** and are allocated across **nodes** in a **cluster**.

Relationships to remember:

```text
Cluster (Elasticsearch cluster)
  ├── Node A (an Elasticsearch process)
  │     └── Shard copies allocated on Node A
  ├── Node B
  │     └── Shard copies allocated on Node B
  └── Node C
        └── Shard copies allocated on Node C

Index (logical concept spanning one or more nodes)
  ├── Primary shard 0 ── Replica shard 0
  └── Primary shard 1 ── Replica shard 1
        └── Each primary holds a partition of the index's documents
```

Do not think of an index as a folder residing entirely on a single node: **an index is a logical dataset; its shard copies are the units distributed across nodes**.

## 2. Seven Core Concepts

| Concept | Nature | Example in Product System |
|---|---|---|
| **Document** | Unit of data indexed and retrieved, typically represented as a JSON object. | A product `p001`. |
| **Field** | Attribute inside a document; mapping defines the field's data type and how it is indexed. | `title`, `brand`, `price_vnd`. |
| **Index** | Logical collection of documents with corresponding mapping, settings, and shard layout. | `catalog-products`. |
| **Shard** | Physical partition and unit of data distribution for an index; each shard is a Lucene index. | Shard 0 holds a subset of products. |
| **Replica** | Copy of a primary shard containing the same set of documents as that primary. | Replica 0 is a copy of primary 0. |
| **Node** | An Elasticsearch process participating in the cluster, capable of holding shards and performing other roles. | `es-data-01`. |
| **Cluster** | Collection of nodes coordinating together under one cluster, managing metadata, shard allocation, and distributed requests. | `search-prod`. |

### 2.1. Document: A Searchable Entity

A document can represent a product, article, access log, profile, or event. Example payload sent by an application:

```json
{
  "title": "Tai nghe Bluetooth không dây",
  "description": "Tai nghe chống ồn, kết nối Bluetooth",
  "brand": "Acme Audio",
  "category": "audio",
  "price_vnd": 1299000,
  "in_stock": true,
  "tags": ["bluetooth", "wireless"],
  "created_at": "2026-11-20T08:00:00Z"
}
```

When stored via the Document API, Elasticsearch also manages metadata such as `_index` (the index containing the document) and `_id` (a unique identifier **within the scope of that index**). The original JSON data is usually stored in `_source` by default; the structures serving search are separate indexed representations. Therefore, **being stored in `_source` does not mean a field is always searchable, sortable, or aggregatable**.

Two documents in different indexes can have the same `_id`. Resubmitting a document with the same `_id` to the same index via an index operation replaces the document content at that ID. Documents do not have a fixed column schema like a row in a relational table, though they are still governed by mapping rules.

### 2.2. Field: Attributes and How Data Is Interpreted

A field is a path to a value inside a document, such as `title`, `price_vnd`, or `manufacturer.country`. The field type determines which operations Elasticsearch can execute:

| Field Type | Suitable For | Notes |
|---|---|---|
| `text` | Full-text search on names, descriptions, content. | Usually passes through an analyzer to produce tokens; results can be scored for relevance. |
| `keyword` | Exact filtering, grouping, sorting by labels or codes. | Suitable for brands, product codes, string statuses. |
| `long`, `integer`, `float`... | Quantities, prices, scores, range filters. | Choose type according to value domain; e.g., integer VND prices can use `long`. |
| `date` | Timestamps, time-range filtering, daily statistics. | Values must be sent in a format accepted by the mapping. |
| `boolean` | True/false attributes. | E.g., `in_stock`. |
| `object`, `nested` | Nested structured data. | Regular object arrays can be flattened during indexing; use `nested` when preserving correlations between fields within each element. |

Elasticsearch has no separate `array` type for ordinary values: for example, `tags` can contain multiple `keyword` values for the same field. A field can also be indexed in multiple ways via **multi-fields**: `title` as `text` for full-text search and `title.raw` as `keyword` for sorting or grouping by the entire name.

**Mapping** describes data types and indexing behaviors. Relying on dynamic mapping without control can cause Elasticsearch to infer field types unsuited to your use case. Changing the type of an existing field typically requires creating an index with the new mapping and reindexing the data.

### 2.3. Index: Logical Namespace for a Document Set

An index is referenced by name, such as `catalog-products`. When creating an index, you configure its mapping and settings, including the number of primary shards and replicas per primary. A search request targeting the index is distributed by Elasticsearch to the appropriate shards.

You can loosely analogize **a document to a data row** and **an index to a table**, though that is only an initial mental bridge. Elasticsearch is optimized for indexing and search queries with its own sharding and synchronization mechanisms; documents do not carry the full relational constraints of a SQL database.

### 2.4. Shard: Data Partition of an Index

Each **primary shard** holds a subset of the index's documents and is an independent Lucene index. When writing a document, Elasticsearch determines the target primary shard via routing (by default tied to `_id`, or using `_routing` if specified). A document belongs to **one primary shard** at write time; replicas of that primary maintain corresponding copies.

Sharding enables data distribution across multiple nodes and distributed query execution. However, shards also consume memory, management resources, file handles, and query coordination overhead. **More shards does not automatically mean faster**; a small index split across too many shards can become slow and waste resources.

`index.number_of_shards` is the number of **primary shards**. This is a static setting set at index creation; it cannot be changed directly on an existing index. When changing primary shard layout is truly necessary, you typically plan a reindex or use the split/shrink APIs under their respective constraints.

### 2.5. Replica: Copies to Improve Availability

Each primary shard can have `0`, `1`, or more **replica shards**. Replicas hold the same logical data as the primary and can serve search queries. Replicas also help restore availability when a node hosting a primary fails: an eligible replica can be promoted to primary.

Elasticsearch does not allocate a primary and a replica **of the same shard** onto the same node. Therefore, on a cluster with only one data node, when an index requests one replica, that replica will usually remain `UNASSIGNED`. Shard copies are not historical backups: accidental deletes or bad updates still replicate to replicas; point-in-time recovery requires proper snapshots/backups.

`index.number_of_replicas` is the number of replicas **per primary shard**, not the total replicas for the entire index. This setting can be adjusted operationally; increasing replicas can improve capacity for certain read loads but increases storage usage, synchronization overhead, and the number of copies maintained on writes.

### 2.6. Node: Process Executing Cluster Roles

A node is an Elasticsearch process. A single machine can run multiple nodes, though remember that **separating nodes does not necessarily equate to separating physical machines or failure domains**. In real systems, node placement across machines, racks, or availability zones affects fault tolerance.

Common roles:

- **Data node:** holds shards and performs local reads/writes and searches on data.
- **Master-eligible node:** can participate in electing the cluster coordination node; the elected node manages metadata and shard allocation decisions.
- **Ingest node:** processes documents through ingest pipelines before indexing.
- **Coordinating node:** receives requests, forwards them to appropriate shards, and aggregates results; every node can coordinate requests, including dedicated coordinating nodes that hold no data.

Roles can be combined depending on configuration. A node is not an index and does not permanently own a shard: Elasticsearch can reallocate shard copies when the cluster changes.

### 2.7. Cluster: System-Wide Coordination Boundary

A cluster manages member nodes, index state, mappings, settings, and shard allocation. A cluster can consist of one node for practice or multiple nodes to distribute data and improve availability. When nodes join or leave the cluster, Elasticsearch can recover and rebalance shard copies based on allocation policies, disk space, and placement constraints.

Not every node needs to store data; nor is a cluster limited to a single index. A data node commonly holds many shards belonging to multiple different indexes.

## 3. Illustrating How an Index Spans Multiple Nodes

Suppose the `catalog-products` index is configured with:

```json
{
  "number_of_shards": 2,
  "number_of_replicas": 1
}
```

Logically this results in **2 primary shards** (`P0`, `P1`) and **2 replica shards** (`R0`, `R1`), totaling **4 shard copies**. The total number of shard copies follows the formula:

```text
Total shard copies = Primary shards × (1 + Replicas per primary)
                   = 2 × (1 + 1) = 4
```

Suppose the cluster has three data nodes and Elasticsearch allocates them as follows (just one illustrative layout):

```mermaid
flowchart TB
    subgraph cluster["Cluster search-prod"]
        subgraph nodeA["Node A"]
            P0["Primary shard 0 (P0)"]
        end
        subgraph nodeB["Node B"]
            R0["Replica shard 0 (R0)"]
            P1["Primary shard 1 (P1)"]
        end
        subgraph nodeC["Node C"]
            R1["Replica shard 1 (R1)"]
        end
    end
    P0 -. "Replicate data" .-> R0
    P1 -. "Replicate data" .-> R1
```

If `P0` holds documents `p001` and `p004`, then `R0` also holds the documents belonging to that same partition. `P1` and `R1` hold another group of documents. Replicas **do not increase the logical document count** of the index and **are not new data partitions**.

If Node A goes down, the cluster can promote `R0` on Node B to be the new primary, and then recreate a replica when allocation conditions allow. During recovery, cluster health status may change. Continued operation depends on available shard copies, node count, configuration, and failure type; replicas do not guarantee absolute safety against all failures.

## 4. What Happens During Writes and Searches?

### Document Write Flow

1. The application sends an index request for a document to a receiving node.
2. Elasticsearch determines the target primary shard based on the document's routing.
3. The primary shard processes the write; replicas of that shard are coordinated to maintain consistent copies according to the replication mechanism.
4. Once written successfully, the document can be retrieved by ID; appearing in **search** results also depends on the **refresh** cycle because Elasticsearch is a *near real-time* search engine.

### Document Search Flow

1. The application sends a query to a node; this node acts as the **coordinator** for the request.
2. The coordinator identifies the relevant shards of the index. Typically, a full-index query needs to execute on each primary shard group, using one available shard copy (primary **or** replica) per group.
3. The shards execute the search against their local data and return intermediate results.
4. The coordinator merges, sorts results, merges any aggregation parts, and responds to the application. For standard queries, Elasticsearch also performs a fetch phase to retrieve the matching documents' contents from the shards.

Minimal diagram:

```mermaid
flowchart LR
    App["Application"] --> Coord["Coordinating node"]
    Coord --> S0["One copy of shard 0"]
    Coord --> S1["One copy of shard 1"]
    S0 --> Reduce["Merge results"]
    S1 --> Reduce
    Reduce --> App
```

This explains why **shard count**, **shard placement**, **replica count**, **query type**, and **node capacity** can all affect query latency.

## 5. Practice with a Product Index

The commands below use **Kibana Dev Tools Console** HTTP syntax (they can also be converted to equivalent REST requests). You need a running Elasticsearch cluster and an account with permissions to create indexes, write documents, search, and view cluster status. The index name in this example is for practice data; do not run against a production index with the same name.

### Step 1: Create the Index, Specifying Mapping and Shard Count

```http
PUT /catalog-products
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      },
      "description": { "type": "text" },
      "brand": { "type": "keyword" },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "in_stock": { "type": "boolean" },
      "tags": { "type": "keyword" },
      "created_at": { "type": "date" }
    }
  }
}
```

Here `title` enables full-text search; `title.raw` stores a `keyword` form for sorting/grouping by full title. `brand` and `category` are labels for exact filtering. We declare two primary shards to observe data distribution; the right shard count for a real system must be based on index size and actual load.

### Step 2: Index Two Documents

```http
PUT /catalog-products/_doc/p001
{
  "title": "Tai nghe Bluetooth không dây",
  "description": "Tai nghe chống ồn dùng khi di chuyển",
  "brand": "Acme Audio",
  "category": "audio",
  "price_vnd": 1299000,
  "in_stock": true,
  "tags": ["bluetooth", "wireless"],
  "created_at": "2026-11-20T08:00:00Z"
}

PUT /catalog-products/_doc/p002
{
  "title": "Loa Bluetooth mini",
  "description": "Loa nhỏ gọn cho bàn làm việc",
  "brand": "Acme Audio",
  "category": "audio",
  "price_vnd": 690000,
  "in_stock": false,
  "tags": ["bluetooth", "speaker"],
  "created_at": "2026-11-21T09:00:00Z"
}
```

Read a document directly by ID:

```http
GET /catalog-products/_doc/p001
```

A typical response includes `_index`, `_id`, `_version`, `found`, and `_source`. The two documents may reside on different primary shards **or on the same primary shard**; you cannot deduce the target shard simply from insertion order.

### Step 3: Search and Aggregation

In this exercise, you can explicitly refresh so newly written results appear in search:

```http
POST /catalog-products/_refresh
```

Frequent manual refreshes carry overhead; real applications should rely on an appropriate refresh strategy rather than calling it after every write.

Search for products related to “tai nghe”:

```http
GET /catalog-products/_search
{
  "query": {
    "match": {
      "title": "tai nghe"
    }
  }
}
```

The `match` query on a `text` field analyzes the query into tokens using the active analyzer. Results include hits with `_score` (for scored queries); the default analyzer does not automatically handle every Vietnamese linguistic nuance well. Vietnamese analyzer design will be studied separately when covering text analysis.

Filter exactly by category and count products by brand:

```http
GET /catalog-products/_search
{
  "size": 0,
  "query": {
    "term": { "category": "audio" }
  },
  "aggs": {
    "products_by_brand": {
      "terms": { "field": "brand" }
    }
  }
}
```

`term` fits `category` of type `keyword`; the `terms` aggregation groups on `brand`, which is also `keyword`. With the sample data and after refresh, the `Acme Audio` bucket has `doc_count` equal to **2**. `size: 0` returns only the aggregation results without the hit list.

### Step 4: Observe Index, Shards, Nodes, and Cluster Health

```http
GET /catalog-products/_mapping
GET /catalog-products/_settings
GET /_cat/indices/catalog-products?v
GET /_cat/shards/catalog-products?v
GET /_cat/nodes?v
GET /_cluster/health/catalog-products?pretty
```

In `_cat/shards`, look at the `shard`, `prirep`, `state`, and `node` columns:

- `prirep = p` means a **primary** copy; `prirep = r` means a **replica** copy.
- `STARTED` indicates the shard copy is active; `UNASSIGNED` means the shard copy has not been assigned to a node.
- Rows with the same shard number and different `prirep` represent the primary and replica of **the same logical partition**.

A **single-data-node cluster** with an index set to `number_of_replicas: 1` commonly reports `yellow`, because a replica cannot be placed on the same node as its primary. Only in a single-node practice environment, if you want no unassigned replicas, you can set:

```http
PUT /catalog-products/_settings
{
  "index": {
    "number_of_replicas": 0
  }
}
```

Setting `0` replicas **reduces fault tolerance**; this is not a default configuration to copy into production. To actually have redundant copies, you need enough data nodes and satisfied allocation conditions.

## 6. Reading Cluster Health Status

| Status | Meaning for Shards | What to Check |
|---|---|---|
| **green** | All required primary and replica shards are assigned. | Monitor load, disk capacity, and node health as normal. |
| **yellow** | All primaries are assigned, but at least one replica is unassigned. | Check data node count, allocation limits, disk space, and replica settings. |
| **red** | At least one primary shard is unassigned, potentially making part of the data inaccessible. | Prioritize identifying missing primaries and causes via allocation diagnostics. |

Health color is a view of **shard allocation**, not a direct measure of query speed, relevance quality, security, or backup integrity. `green` also does not mean the application is free of bugs.

When encountering unassigned shards, you can start with:

```http
GET /_cat/shards/catalog-products?v&h=index,shard,prirep,state,node,unassigned.reason
```

For a specific unassigned shard, the `/_cluster/allocation/explain` API helps explain the cause. Shard placement decisions also depend on disk capacity, tiers, allocation filters, and policies separating copies across failure zones.

## 7. Choosing Shards and Replicas Based on Needs

| Decision | Potential Benefit | Costs or Risks to Consider |
|---|---|---|
| Increase **primary shards** when designing a new index | Can distribute a large dataset and search load across more nodes. | Many small shards cause overhead; primary count cannot be modified directly on an existing index. |
| Increase **replicas** | Extra copies to serve read load and increase availability if some nodes are lost. | Increases storage usage, replication work, and operational cost. |
| Add **data nodes** | More resources and locations to distribute shards. | Must evaluate resource balance, network, allocation, and failure zones. |
| Reduce unnecessary shards/indexes | Lowers management overhead and fan-out cost. | Must measure data volume, growth rate, and query needs before changing. |

There is no single optimal shard count for every system. Base your choice on actual shard size, data growth rate, node count, request rate, target latency, recovery time, and benchmark measurements. Shards from different indexes share cluster resources, so consider the **entire cluster**, not just one index.

Replicas support availability but do not replace snapshots. To protect against data loss from accidental deletion, application bugs, or multi-zone incidents, you need a backup/snapshot strategy and recovery testing.

## 8. Common Misconceptions

| Common Misconception | Correct Understanding |
|---|---|
| “An index is a single shard.” | An index has one or more **primary shards**; each primary may have replicas. |
| “Replicas hold additional new documents.” | Replicas are **copies** of the same data partition and do not create more logical documents. |
| “Each node holds only one index.” | A data node can hold many shards from many indexes. |
| “Creating more shards always makes search faster.” | Too many shards can increase distribution, resource, and result-merging overhead. |
| “Having replicas means no backups are needed.” | Replicas synchronize changes, including bad ones; snapshots solve historical recovery needs. |
| “Successful write means immediately searchable.” | Search is near real-time and depends on refresh; direct ID reads behave differently from search. |
| “A `yellow` cluster always means primary data loss.” | `yellow` means all primaries are assigned, though some replicas are unassigned. |

## 9. Self-Check Knowledge

1. An index with `3` primary shards and `2` replicas per primary will have how many shard copies? **Answer:** `3 × (1 + 2) = 9` shard copies, consisting of 3 primaries and 6 replicas.
2. When querying an entire index, does Elasticsearch need to query both the primary **and** the replica of each shard to get complete results? **No.** Normally one available copy from each primary shard group is sufficient for a search pass; replicas are alternative copies holding the same logical data.
3. Why does a cluster with only one data node usually show `yellow` when an index specifies one replica? **Because** a replica cannot reside on the same node as its corresponding primary, leaving the replica with nowhere to be allocated.
4. To filter exactly on `brand = "Acme Audio"`, should you choose a `text` or `keyword` field? **`keyword`**, because it is a label requiring exact matching.
5. Why is changing the replica count usually simpler than changing the primary shard count? **Because** replica count is a dynamic setting that can be adjusted, whereas an index's primary shard count is a static setting tied to how data is partitioned.

Once you clearly distinguish **document/field** (data model), **index/shard/replica** (data organization and replication), and **node/cluster** (execution infrastructure), it becomes much easier to read mappings, trace query paths, evaluate configurations, and diagnose shard allocation issues in subsequent Elasticsearch lessons.

### References

- [Elastic — General index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules): `number_of_shards`, `number_of_replicas`, and static/dynamic characteristics of settings.
- [Elastic — Cluster-level shard allocation and routing settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cluster-level-shard-allocation-routing-settings): rules for shard allocation and movement.
- [Elastic — Get the cluster health status](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-health): meanings of `green`, `yellow`, and `red` statuses.
