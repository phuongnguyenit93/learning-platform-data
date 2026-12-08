# Configuring `number_of_shards`, `number_of_replicas`, and `refresh_interval` in Elasticsearch

## Objectives and Context

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, we learn how to index, perform full-text search, and analyze documents with Elasticsearch, including mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, performance, security, backups, and Java/Spring Data Elasticsearch integration. A seemingly minor index design decision can affect how quickly search results update, how many nodes are needed, resource consumption, and failure recovery capability.

This lesson in the **Indexes and Aliases** chapter focuses on three index settings:

- `index.number_of_shards`: the number of **primary shards** used to partition an index's logical data.
- `index.number_of_replicas`: the number of **replicas per primary shard**.
- `index.refresh_interval`: the interval between **periodic refreshes** so indexed changes become visible in search.

After this lesson, you will be able to:

1. Set these three values when creating an index via the REST API and inspect the effective configuration.
2. Distinguish **static settings** from **dynamic settings**; know when a new index must be created.
3. Calculate shard copies, estimate replica storage, and understand why a cluster can turn `yellow`.
4. Understand **near real-time search**, the effect of `refresh_interval`, and the cost of forcing refreshes.
5. Choose initial parameters based on data load, fault tolerance, and SLOs; validate with benchmarks.
6. Use **index aliases** and **index templates** to evolve index designs safely.

> **Principle:** These three settings solve three different problems: **data partitioning**, **replication/availability**, and **search result freshness**. Never use one setting to substitute for the role of another.

## 1. Understanding Indices, Primary Shards, Replicas, and Refresh

An Elasticsearch index contains documents and mappings. Data is split across a number of **primary shards**; each shard is an independent Lucene index. Based on configuration, Elasticsearch maintains corresponding **replica shards** for each primary. Shard copies are assigned to data nodes according to allocation policies.

```mermaid
flowchart LR
    API["Java / Spring Boot Application"] --> I["Index catalog-products-v1"]
    I --> P0["Primary 0"]
    I --> P1["Primary 1"]
    I --> P2["Primary 2"]
    P0 --> R0["Replica 0"]
    P1 --> R1["Replica 1"]
    P2 --> R2["Replica 2"]
    API -->|Search via alias| A["Alias catalog-products-read"]
    A --> I
```

The diagram shows logical relationships, **not physical placement**: a primary and replica of the same shard ID must be placed on different nodes when assigned. The cluster also evaluates disk space, tiers, awareness, and other constraints before placing shards.

When an application sends a write request, Elasticsearch routes the document to the appropriate primary shard and coordinates replication to participating replicas. A successful write **does not automatically mean** the document can be found immediately via `_search`: the data must go through an appropriate **refresh** to reopen search structures. Refresh is **different** from transactions, flush, and snapshots.

| Parameter | What It Controls | Unit | Can Be Updated Directly on an Open Index? |
|---|---|---|---|
| `index.number_of_shards` | Number of primary shards of the index | Positive integer | **No**; set at index creation; changing usually requires a new index or split/shrink under preconditions |
| `index.number_of_replicas` | Number of replicas **per** primary | Non-negative integer | **Yes**; cluster creates or removes replicas according to allocation rules |
| `index.refresh_interval` | Periodic shard refresh schedule | Time interval, e.g., `1s`, `5s`, `30s`; `-1` disables periodic refresh | **Yes**; affects visibility delay in search and indexing cost |

Default values and optimization behaviors can depend on version, deployment environment, and templates. Therefore, **read the effective settings** of the actual index before concluding which values the system uses. Examples in this lesson use explicit configurations to avoid relying on defaults.

## 2. `number_of_shards`: Number of Primary Shards

### 2.1. Mechanism

If you create an index with:

```json
{
  "settings": {
    "number_of_shards": 3
  }
}
```

Elasticsearch creates **three primary shards**, typically with shard IDs `0`, `1`, `2`. Each document is assigned to one primary shard via the routing mechanism. When querying the whole index, Elasticsearch typically coordinates results from **one shard copy of each relevant primary shard group**.

Having more primary shards helps distribute work across multiple data nodes, while also increasing operational overhead. **There is no "more shards always equals faster" formula.**

| Design | Potential Benefits | Risks to Measure |
|---|---|---|
| Few primary shards | Less metadata, lower overhead, and less query fan-out | Larger shards, limited write/search distribution, longer recovery |
| Many primary shards | More parallel units to distribute across nodes | Overly small shards, many Lucene indices, high RAM/CPU usage and merge/recovery cost |
| Appropriately sized primary shards | Balances distribution capability and management cost | Must be tested against actual data volume and query patterns |
| Skewed data distribution across shards | No inherent benefit | Hot shards, uneven disk/node load, rising P95/P99 even if shard count looks sufficient |

A small index with a few thousand documents can run well on **one primary shard**. A larger index with high write or query volume may need multiple primary shards. Decide based on **Lucene size per primary**, growth rate, CPU, SSD, throughput, search latency, recovery time, and routing constraints. Reference shard size figures are only starting points for benchmarking, not absolute thresholds.

### 2.2. Can `number_of_shards` Be Changed After Creation?

You **cannot directly update** `index.number_of_shards` on an existing index with `PUT /{index}/_settings`. This is a **static index setting** decided at index creation; closing and reopening the index does not turn it into a dynamic setting.

When you need to change the primary shard count:

- Create a **new index** with the desired shard count and mapping, **reindex/catch up** data, test, and then switch the alias.
- Consider **split index** or **shrink index** if specific technical preconditions are met (index state, target shard count, routing, shard placement, and operational procedure).
- For **data streams** or lifecycle-managed indices, update the template applied to **future backing indices**, combined with an appropriate rollover workflow.

Adding nodes does not automatically "double your shards": adding nodes only expands cluster resources, not the designed primary shard count of existing indices.

### 2.3. When Routing Creates Hot Shards

Default routing is typically based on the document ID. If an application supplies custom `routing` by tenant, many documents from a large tenant can pile onto the same shard ID. In that case, increasing primary shards on a new index still may not split that single routing key's data.

Example:

```http
PUT /tenant-events/_doc/event-001?routing=tenant-a
{
  "tenant_id": "tenant-a",
  "event_type": "opened_page"
}
```

To identify hot shards, inspect storage size, indexing rate, and search rate per shard/node; do not look only at the number of shards per node. When using custom routing, related GET/UPDATE/DELETE operations must also pass routing consistently with the chosen model.

## 3. `number_of_replicas`: Number of Copies per Primary

### 3.1. Calculating Shard Copies

If `P` is the number of primary shards and `R` is the number of replicas per primary:

```text
Primary shards = P
Replica shards = P × R
Total shard copies = P × (R + 1)
Total copy storage ≈ D × (R + 1)
```

Where `D` is the index size across **primary shards**; the storage formula is approximate and excludes operational overhead, headroom for segment merges, translog, recovery, and disk watermarks.

Example of an index with **3 primaries** and **90 GiB** total primary data:

| `number_of_replicas` | Primary | Replica | Total Shard Copies | Estimated Copy Storage |
|---:|---:|---:|---:|---:|
| `0` | 3 | 0 | 3 | ~90 GiB |
| `1` | 3 | 3 | 6 | ~180 GiB |
| `2` | 3 | 6 | 9 | ~270 GiB |

Each document remains **one logical document** in the index; adding replicas does not multiply search `hits.total` by two or three.

### 3.2. What Do Replicas Help With?

1. **Availability and recovery:** If a node holding a primary fails, an eligible synchronized replica can be promoted to primary after cluster coordination.
2. **Read capacity:** More shard copies on nodes with available resources can help distribute **concurrent search requests**.
3. **Hardware fault tolerance:** Can continue serving relevant data during certain node loss scenarios as long as valid copies remain.

In return, each replica requires storage, network, CPU, and write/merge processing cost. **Replicas do not necessarily reduce the latency of a single isolated search request**, since Elasticsearch usually selects one copy from each shard group for that request. They also **do not replace snapshots**: accidental deletions or bad updates replicate to every copy.

### 3.3. How Many Data Nodes Are Needed?

Elasticsearch does not place a primary and a replica of the same shard ID on **the same node**. Therefore, to assign all copies of a shard group, the minimum count condition is typically:

```text
number_of_data_nodes_eligible >= number_of_replicas + 1
```

This is a **necessary condition**. Data nodes must also satisfy disk watermarks, data tier roles, allocation filtering, awareness, and spare capacity.

Examples:

- **1 data node**, `number_of_replicas=1`: primaries are assigned, but replicas usually stay `UNASSIGNED` → cluster/index can be `yellow`.
- **2 eligible data nodes**, `number_of_replicas=1`: each primary and its replica can be placed on two nodes; `green` status still depends on other constraints.
- **2 data nodes**, `number_of_replicas=2`: cannot place all **3 shard copies** of the same primary onto three distinct nodes; at least a third eligible node is required.

If **availability zone** fault tolerance is required, counting nodes alone is insufficient: you must design zone topology and allocation awareness. Two nodes in the same zone can lose connectivity together. Replicas and master-eligible node quorum are two distinct design considerations.

### 3.4. `number_of_replicas` Is a Dynamic Setting

It can be changed after index creation:

```http
PUT /catalog-products-v1/_settings
{
  "index": {
    "number_of_replicas": 2
  }
}
```

If the settings update is accepted, Elasticsearch will attempt to create the additional replicas. **Request acknowledgement does not guarantee all replicas have finished allocating or recovering.** Afterward, check `/_cluster/health` and `/_cat/shards`.

Reducing replicas from 1 to 0 can also be done dynamically, but it trades away fault tolerance. Never lower replicas in production just to "turn yellow into green" without understanding SLA requirements.

A related setting is `index.auto_expand_replicas`; if enabled, replica counts can adjust dynamically based on the number of eligible nodes. Inspect the actual configuration rather than guessing both a fixed replica value and auto-expansion at once.

## 4. `refresh_interval`: Search Result Freshness

### 4.1. What Is Refresh?

Elasticsearch provides **near real-time search**. After a document is indexed, the data has been accepted for writing, but it may **not yet appear in `_search` results** until the shard refreshes.

Refresh opens search segments/readers so indexed changes become visible. Refresh is not synonymous with:

- **Flush**: process related to Lucene commits and translog, serving durability/recovery.
- **Snapshot**: backup copy used to restore an index/cluster.
- **Replication**: maintaining eligible shard copies on other nodes.
- **Business transactions** between Elasticsearch and a relational database.

For example, `PUT /catalog-products-v1/_doc/P001` may return `201 Created`, yet immediately afterward `GET /catalog-products-v1/_search` does not find P001 because refresh has not occurred yet. Meanwhile, the **Get API by ID** can see the new version via realtime GET semantics for that endpoint.

```mermaid
sequenceDiagram
    participant App as Spring Boot API
    participant ES as Elasticsearch
    participant Search as Search reader
    App->>ES: Index document P001
    ES-->>App: 201 Created
    App->>ES: _search
    ES->>Search: Query current reader
    Search-->>ES: May not see P001 yet
    ES-->>App: HTTP 200, no hit for P001
    Note over ES,Search: Refresh opens a new reader
    App->>ES: _search
    ES->>Search: Query refreshed reader
    Search-->>ES: Can see P001
    ES-->>App: HTTP 200, hit for P001
```

This diagram illustrates ordering; whether a document is found also depends on Query DSL, analyzers, routing, permissions, and actual data.

### 4.2. Setting the Periodic Refresh Interval

Example:

```json
{
  "settings": {
    "refresh_interval": "5s"
  }
}
```

Meaning:

| Value | Primary Behavior | Scenarios to Consider |
|---|---|---|
| `"1s"` | Periodic refresh with a short target interval | Need new data to appear fairly quickly; evaluate refresh cost |
| `"5s"` or `"10s"` | Lengthens refresh interval | Tolerate slightly staler search data to reduce overhead |
| `"30s"` | Further extends refresh; may fit heavy ingest phases | Re-check search UX and freshness expectations |
| `"-1"` | Disables **periodic refresh** | Bulk loading or special processing; need a plan to refresh afterward |

Some Elasticsearch versions/configurations optimize refreshes for shards that have not been searched for a period of time. Therefore, **never equate this setting with a guarantee that "after exactly N seconds the document will be found."** Runtime behavior also involves node load, the refresh scheduler, routing, replication, and explicit refresh calls.

A longer `refresh_interval` **does not make writes less durable solely because the interval is larger**; it primarily affects the schedule for making data searchable. Durability guarantees still depend on write acknowledgement, translog, and system configuration.

### 4.3. Search Freshness vs. Performance Cost

Frequent refreshes can increase small segments, cost reader reopenings, affect cache management, and create more merge pressure under continuous indexing. Lengthening the refresh interval can improve write throughput in some workloads, at the trade-off of search results and aggregations not yet containing new documents.

**Questions to choose the interval:**

- Do users require "publish and immediately searchable" or can they accept a 5–10 second delay?
- Is data queried continuously via search or primarily written in batches?
- Is the priority indexing throughput or search freshness?
- Do business screens reconcile price, inventory, or access rights against an authoritative source of truth?

For example, a batch log ingestion system can tolerate less frequent refreshes; an authoring application needing "save and find immediately" can use **`refresh=wait_for`** on specific operations requiring that behavior, while evaluating latency.

### 4.4. `refresh_interval`, `refresh=true`, and `refresh=wait_for`

These three mechanisms are frequently confused:

| Mechanism | Effect | Cost and Limits |
|---|---|---|
| `index.refresh_interval` | Schedules periodic refresh | Does not guarantee every write is immediately visible to search |
| `refresh=true` on supported write APIs | Directly triggers a refresh on affected shards when the operation finishes | Can create many small segments and raise write/search cost if overused |
| `refresh=wait_for` on supported write APIs | Waits for an appropriate refresh to make the new write visible to search | Increases response wait time; does not trigger periodic refresh by itself if completely disabled |

Example of indexing a document and waiting for search visibility:

```http
PUT /catalog-products-v1/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth chống ồn",
  "price": 1590000
}
```

When using `refresh=wait_for` with `refresh_interval=-1`, **there is no periodic refresh to wake up waiting requests**. In many situations you must explicitly refresh or adjust the setting before waiting; do not design latency-sensitive requests to depend on unbounded waits. Other behaviors may trigger refreshes under internal conditions, so do not describe `-1` as "forbidding all refreshes."

Explicitly refreshing an index:

```http
POST /catalog-products-v1/_refresh
```

This command should generally be used for **testing or explicit control needs**, not called after every document in an ingestion pipeline. A refresh response indicates the shard operation status and **does not substitute for cross-system consistency guarantees**.

## 5. Hands-on: Creating an Index with All Three Settings

Suppose we build a product search index with 3 primaries, 1 replica, and a 5-second refresh interval:

```http
PUT /catalog-products-v1
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1,
    "refresh_interval": "5s"
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "updated_at": { "type": "date" }
    }
  },
  "aliases": {
    "catalog-products-read": {},
    "catalog-products-write": {
      "is_write_index": true
    }
  }
}
```

Explanation:

- `number_of_shards=3` fixes the index structure at creation.
- `number_of_replicas=1` requests one replica per primary, totaling **3 primaries + 3 replicas = 6 shard copies**.
- `refresh_interval=5s` lets search tolerate update delay depending on refresh activity.
- `name` uses `text` for full-text search, and `name.raw` uses `keyword` for exact filtering/sorting when needed.
- Two aliases allow the application to use logical names `catalog-products-read` and `catalog-products-write`, avoiding coupling to versioned index names.

This example assumes the index/alias names do not yet exist. If the index exists or an alias conflicts with another index name, creation can fail. Every request creating or modifying resources requires appropriate permissions and should be run in a learning environment.

### 5.1. Reading Back Index Settings

```http
GET /catalog-products-v1/_settings
```

Condensed response (additional metadata may appear):

```json
{
  "catalog-products-v1": {
    "settings": {
      "index": {
        "number_of_shards": "3",
        "number_of_replicas": "1",
        "refresh_interval": "5s"
      }
    }
  }
}
```

Numeric setting values **may be represented as JSON strings** in the response. Do not rely on JSON number types when parsing the settings API.

To read with flattened field names:

```http
GET /catalog-products-v1/_settings?flat_settings=true
```

To inspect undeclared defaults as well:

```http
GET /catalog-products-v1/_settings?include_defaults=true
```

**Distinguish:** user-declared settings, defaults provided by Elasticsearch, and settings applied via index templates. When debugging "why does a new index have 1 or 3 primaries?", trace the templates applied at creation time rather than looking only at the index name.

### 5.2. Writing via the Write Alias and Searching via the Read Alias

```http
PUT /catalog-products-write/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth chống ồn",
  "category": "audio",
  "price": 1590000,
  "updated_at": "2026-11-29T10:00:00Z"
}
```

```http
GET /catalog-products-read/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe" } }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  },
  "size": 10
}
```

Reading the response:

- A new write may return `201 Created` with `result:"created"`; an overwrite may return `200 OK` with `result:"updated"`, depending on the API and document state.
- Search typically returns HTTP `200` with `hits.hits[]`; zero hits is still a valid result.
- `refresh=wait_for` is used to demonstrate waiting for a new document to appear in search; do not use it indiscriminately if the system needs high-volume ingestion.
- The search query, analyzer, and mapping still determine whether a document matches. A refresh does not mean every query will match the document.

### 5.3. Checking Shard Count and Cluster Health

```http
GET /_cat/shards/catalog-products-v1?v&h=index,shard,prirep,state,docs,store,node
```

```http
GET /_cluster/health/catalog-products-v1?level=shards
```

The `_cat/shards` table reports shard ID, `p`/`r`, node, and state such as `STARTED` or `UNASSIGNED`. The Health API returns `green`, `yellow`, or `red` based on allocation state:

| Status | Brief Explanation |
|---|---|
| `green` | All expected primary and replica shards are assigned |
| `yellow` | Primaries are assigned, but at least one replica is missing |
| `red` | At least one primary shard is unassigned |

If the example runs on a cluster with **only one data node**, the status may be `yellow` because there is no other node to hold replicas. The index can still be searched and written while relevant primaries are available; this state does not mean all documents are lost.

To explain unassigned shards:

```http
POST /_cluster/allocation/explain
{}
```

The `node_allocation_decisions` and `deciders` sections of the response can point to missing nodes, disk limits, tiers, or awareness. Never adjust settings by guesswork before reading the cause.

## 6. Changing Dynamic Settings and Verifying the Impact

Both replica count and refresh interval can be updated on an active index:

```http
PUT /catalog-products-v1/_settings
{
  "index": {
    "number_of_replicas": 2,
    "refresh_interval": "10s"
  }
}
```

Expected effects:

1. Primaries remain **3**.
2. Requested replicas increase to **6**, making **9** total shard copies.
3. The system needs sufficient data nodes and allocation conditions to create two replicas for each primary.
4. Storage footprint and replication overhead increase; creation/recovery time for the new replicas depends on load and network.
5. The periodic refresh interval extends from `5s` to `10s`, which can reduce overhead while delaying search visibility of new data.

Verify after updating:

```http
GET /catalog-products-v1/_settings?flat_settings=true
GET /_cat/shards/catalog-products-v1?v&h=shard,prirep,state,store,node
GET /_cluster/health/catalog-products-v1
```

**Note:** Elasticsearch can report that the settings update succeeded even while some replicas remain unallocated. If `yellow` persists, inspect allocation, capacity, and node count.

### 6.1. Pausing Periodic Refresh During Large Bulk Loads

In a controlled data ingestion pipeline, you can consider:

```http
PUT /catalog-products-v1/_settings
{
  "index": {
    "refresh_interval": "-1"
  }
}
```

After ingestion finishes:

```http
PUT /catalog-products-v1/_settings
{
  "index": {
    "refresh_interval": "5s"
  }
}
```

And if existing data must appear in search immediately during the exercise:

```http
POST /catalog-products-v1/_refresh
```

Use `-1` only when you truly accept that data **will not appear on a periodic schedule**. If the job fails midway without restoring the setting, search can keep returning stale data until another refresh occurs. Therefore, the pipeline needs **`finally`/config rollback** logic, observability, and an error recovery procedure.

Temporarily raising `refresh_interval` will not fix a cluster overloaded by complex mappings, skewed shard distribution, disk I/O bottlenecks, or oversized Bulk requests; measure the actual bottleneck.

### 6.2. Do Not Use `PUT /_settings` to Change Primary Shards

The following request is an **invalid example—do not run**:

```http
PUT /catalog-products-v1/_settings
{
  "index": {
    "number_of_shards": 6
  }
}
```

Elasticsearch rejects changing this static setting after the index is created. To move from 3 primaries to 6 primaries, design a **new index + data migration + alias switch**, or use split/shrink when technical preconditions permit. Confirm the current mapping, shard count, routing, and aliases before planning.

## 7. Index Templates: Applying Settings to Future Indices

When an application creates new versioned indices or uses rollover, manual configuration easily leads to inconsistent settings across indices. A **composable index template** lets you declare settings/mappings applied when creating indices matching an index pattern.

Example:

```http
PUT /_index_template/catalog-products-template
{
  "index_patterns": ["catalog-products-v*"],
  "priority": 200,
  "template": {
    "settings": {
      "number_of_shards": 3,
      "number_of_replicas": 1,
      "refresh_interval": "5s"
    },
    "mappings": {
      "properties": {
        "product_id": { "type": "keyword" },
        "name": { "type": "text" },
        "category": { "type": "keyword" },
        "price": { "type": "long" },
        "updated_at": { "type": "date" }
      }
    }
  }
}
```

Test which template applies to a new index name:

```http
POST /_index_template/_simulate_index/catalog-products-v2
```

Notes:

- Templates affect **subsequently created indices**; they do not automatically change the primary shard count of `catalog-products-v1`.
- When creating an index with explicit settings/mappings, merge and precedence rules can make the effective configuration differ from the template; always read back `_settings`/`_mapping`.
- Index patterns can overlap; `priority` and component templates determine the resulting configuration. Avoid conflicts with built-in templates by designing patterns and priorities intentionally.
- Aliases can be declared in templates where appropriate, but when building a version-switching lifecycle, carefully control which aliases are assigned to old vs. new indices—especially the write alias. The example above **does not auto-assign aliases** to avoid accidentally creating two write targets.

If you change a template from `number_of_shards=3` to `6`, only indices **created after the change** can receive the new value from the effective template.

## 8. Using Aliases to Change Primary Shard Count More Safely

An **alias** is a logical name pointing to one or more indices; applications can access data via an alias to decouple physical index names from the API. An alias **does not automatically move documents** and does not alter static settings of the old index.

Suppose the system currently has:

```text
catalog-products-read  -> catalog-products-v1 (3 primaries)
catalog-products-write -> catalog-products-v1 (3 primaries)
```

After measuring throughput, you decide the new index version needs **6 primary shards**. Sample workflow:

1. Create `catalog-products-v2` with mappings, analyzers, `number_of_shards=6`, and replica/refresh per design.
2. Copy data from v1 to v2 using `_reindex` or an appropriate data pipeline.
3. Handle any updates occurring while reindex runs using **outbox/CDC, a catch-up mechanism, or a controlled write-freeze window**.
4. Verify document counts, data, analyzers, Query DSL, aggregations, query performance, and recovery readiness.
5. Switch read/write aliases in a controlled `_aliases` operation; monitor post-deployment and prepare a rollback plan.

Create the new index:

```http
PUT /catalog-products-v2
{
  "settings": {
    "number_of_shards": 6,
    "number_of_replicas": 1,
    "refresh_interval": "5s"
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "updated_at": { "type": "date" }
    }
  }
}
```

Reindex example:

```http
POST /_reindex
{
  "source": {
    "index": "catalog-products-v1"
  },
  "dest": {
    "index": "catalog-products-v2"
  }
}
```

**Important:** `_reindex` here is a one-time copy step. It **does not automatically sync subsequent changes**, does not guarantee update/delete ordering, and does not turn an index migration into a transaction across the source system, Elasticsearch v1, and Elasticsearch v2. Ensure mapping compatibility, permissions, and a data consistency strategy before switching aliases.

Once v2 is verified complete, switch both aliases in a single request:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "catalog-products-v1",
        "alias": "catalog-products-read"
      }
    },
    {
      "add": {
        "index": "catalog-products-v2",
        "alias": "catalog-products-read"
      }
    },
    {
      "remove": {
        "index": "catalog-products-v1",
        "alias": "catalog-products-write"
      }
    },
    {
      "add": {
        "index": "catalog-products-v2",
        "alias": "catalog-products-write",
        "is_write_index": true
      }
    }
  ]
}
```

Alias actions execute as an atomic cluster metadata update for the alias operation. However, an **atomic alias switch does not mean cross-index data synchronization is atomic**. If the application keeps writing to v1 between reindexing and switching the write alias, v2 can miss data. Cutover design must handle write races using write pauses, compensating events, versioning, or an equivalent process.

Verify after switching:

```http
GET /_alias/catalog-products-read
GET /_alias/catalog-products-write
GET /catalog-products-v2/_settings?flat_settings=true
```

Note that if a write alias points to multiple indices, `is_write_index` must be explicitly specified. For a read alias pointing to multiple indices, searches can query across all referenced indices; for write requests, Elasticsearch requires an unambiguous write target according to alias rules.

In a Java/Spring Data Elasticsearch architecture, using read/write aliases in repository/search service configuration can avoid redeploying code whenever physical index names change, provided the project's libraries and routing mechanisms are configured properly.

## 9. Observing, Benchmarking, and Choosing Parameters with Evidence

### 9.1. Choosing Shards by Data Volume and Latency

Ask:

- After 3, 6, 12 months, how many GiB of **primary** data will the index hold?
- What are the document insert, update, and delete rates?
- Does search use Vietnamese analyzers, relevance scoring, aggregations, nested documents, or vector kNN?
- What P50/P95/P99 search latency, write throughput, and recovery times are required?
- How many data nodes, CPUs, SSDs, network bandwidth, and disk headroom are available?

Example system forecasting **120 GiB** of primary data:

| Option | Primary | Replica | Copies | Avg Primary Size/Shard | Estimated Copy Storage |
|---|---:|---:|---:|---:|---:|
| A | 3 | 1 | 6 | 40 GiB | 240 GiB |
| B | 6 | 1 | 12 | 20 GiB | 240 GiB |
| C | 6 | 2 | 18 | 20 GiB | 360 GiB |

Both A and B store roughly the same copy bytes because they have the same replica count; B has more shards, making it easier to spread across smaller units, but overhead and search fan-out also increase. C can provide extra copies when enough nodes exist, at higher storage/replication cost. **Do not declare a winning option from the table alone.**

### 9.2. Benchmarking `refresh_interval`

In an environment with production-like data and hardware, run the same workload with intervals such as `1s`, `5s`, `15s` and measure:

1. **Indexing throughput:** docs/s or MiB/s, Bulk latency, rejected operations, and merge/refresh activity.
2. **Search latency:** P50/P95/P99, QPS, and Query DSL/aggregation complexity.
3. **Search freshness:** delay from write API acknowledgement until target queries find the change.
4. **Resources:** CPU, heap, disk I/O, segment count, network, and recovery time.
5. **Business needs:** proportion of read-after-write requests, tolerance for stale data, and synchronization with transactional systems.

Tuning `refresh_interval` can benefit heavy-ingest systems, but an overly long interval can make users mistakenly think data was not saved. UX design and SLOs must align.

### 9.3. Key Observability APIs

```http
GET /catalog-products-v1/_settings?include_defaults=true
GET /_cat/indices/catalog-products-v1?v&h=health,status,index,pri,rep,docs.count,store.size,pri.store.size
GET /_cat/shards/catalog-products-v1?v&h=index,shard,prirep,state,docs,store,node
GET /_cluster/health/catalog-products-v1
GET /_nodes/stats/indices/refresh
```

| Signal | What to Check |
|---|---|
| `pri`/`rep` does not match expectations | Effective settings, templates, target index, and index creation state |
| Index `yellow` after increasing replicas | Data node count, disk thresholds, allocation, tiers, zone awareness |
| Slow indexing after lowering refresh interval | CPU, merge/refresh time, segment count, Bulk throughput |
| Search returns stale data | Actual refresh behavior, whether write/read aliases point to the same data, ingestion lag |
| High search P99 after increasing shard count | Fan-out, caches, shard skew, coordination, and aggregations |
| Incorrect data after switching aliases | Reindex/catch-up, mapping/analyzer, write race, alias targets |

`_cat` is handy for human inspection; for monitoring applications, prefer JSON APIs or proper monitoring systems rather than parsing unstable text columns.

## 10. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Choosing too many primaries thinking "more shards is always faster" | Lucene/metadata overhead, fan-out, high P99 | Benchmark at realistic index scale, monitor overhead |
| Choosing too few primaries for fast-growing data | Oversized shards, poor distribution, slow recovery | Plan for future capacity; prepare reindex/rollover |
| Assuming `number_of_shards` can be edited like replicas | Update settings API call fails | Create a new index or use split/shrink under preconditions |
| Increasing replicas without eligible data nodes | `UNASSIGNED` replicas, `yellow` index | Add capacity or adjust allocation properly |
| Treating replicas as backups | Accidental deletes or logic bugs propagate to replicas | Snapshot/restore and an appropriate source of truth |
| Thinking replicas speed up every single search | Latency does not drop as expected while cost increases | Measure concurrent read throughput and resources |
| Setting `refresh_interval=-1` and forgetting to re-enable | Search may stop seeing new changes on schedule | Restore the setting and refresh in a controlled way when the job ends |
| Calling `refresh=true` after every document | Slow writes, many small segments, high merge cost | Prefer Bulk, sensible refresh intervals, and `wait_for` when needed |
| Treating refresh like fsync/commit/backup | Misjudging data durability | Distinguish refresh, translog, flush, replicas, and snapshots |
| Switching aliases before reindex catches up | Missed or overwritten recent updates | CDC/outbox, versioning, data verification, and planned cutover |
| Updating a template and expecting old indices to change shards | Old indices retain old structure | Create new indices/backing indices and migrate data/aliases |
| Checking only HTTP 200 from Search | May miss timeouts or shard failures | Inspect `timed_out`, `_shards.failed`, and application SLOs |

## 11. Practice Exercises

### Exercise 1 — Create and Inspect Settings

Create index `training-products-v1` with `number_of_shards=2`, `number_of_replicas=1`, `refresh_interval="3s"`, and mappings including `name:text`, `category:keyword`, and `price:long`. Use `GET /training-products-v1/_settings` and `_cat/shards` to verify the configuration. State the expected health status if the cluster has only one data node.

### Exercise 2 — Calculate Shard Copies and Storage

An index has `P=4` primary shards, `R=2` replicas, and primary storage of 160 GiB:

1. How many replica shards are there?
2. Total shard copies?
3. Estimated copy storage?
4. Minimum number of eligible data nodes needed to place copies on distinct nodes?
5. Why is additional headroom still needed beyond the calculated storage?

**Hint:** 8 replicas, 12 shard copies, around 480 GiB copy storage, minimum 3 eligible data nodes when there are no extra constraints.

### Exercise 3 — Measure Refresh Visibility

Index a document using the Index API **without** passing the `refresh` parameter, call Search immediately afterward, and measure the time until it is found. Retry with `refresh=wait_for`. In a test environment, switch `refresh_interval` between `1s` and `10s` and compare latency distributions rather than measuring just once.

Explain why finding the document immediately on one attempt **does not prove** the index always refreshes at write time.

### Exercise 4 — Adjusting Replicas When Nodes Are Scarce

On a single-data-node learning cluster, create an index with one replica. Observe `yellow` and use `_cluster/allocation/explain` to read the reason. Explain how to reach `green` in a test environment and analyze why reducing replicas to 0 differs from adding a node.

### Exercise 5 — Changing Primary Shard Count Scenario

Index `training-products-v1` has two primaries and must be migrated to `training-products-v2` with four primaries. Write the workflow for creating the index, reindexing, syncing new changes, verifying data, switching read/write aliases, and rolling back. Point out where a **write race** occurs if users keep updating documents during reindexing.

### Exercise 6 — Choosing a Design for a Real System

A Spring Boot service manages 1 million products; searchable data includes name, description, category, price, and embeddings. The system has 3 data nodes, continuously updates prices, and requires stable P95 search latency.

Propose two options for `number_of_shards`, `number_of_replicas`, and `refresh_interval`. State assumptions about index size and workload, design measurements for search latency/index throughput, and describe how to verify sync lag. Do not deduce an optimal configuration solely from the count of 1 million products.

### Exercise 7 — True/False Analysis

Explain and correct the false statements:

- "An index with 3 primaries and 2 replicas has 5 shard copies in total."
- "`number_of_shards` can be modified with `PUT /_settings` at any time."
- "Increasing replicas from 1 to 2 doubles concurrent search throughput in every system."
- "`refresh_interval=-1` means data cannot be saved to the index."
- "`refresh=wait_for` creates a transaction between Elasticsearch and PostgreSQL."
- "Switching an alias to a new index also moves all documents automatically."
- "A `yellow` cluster always means all primary shards are lost."

**Hint:** All statements above are false; compare each against the shard copy, static settings, refresh, and alias migration mechanisms covered in this lesson.

## 12. Key Takeaways

The three key settings can be remembered with three questions:

1. **`number_of_shards` = how is data partitioned?** This is a static setting at index creation; it affects distribution, overhead, and how the architecture changes later.
2. **`number_of_replicas` = how many copies of each shard are kept?** This is a dynamic setting; it affects fault tolerance, concurrent read throughput, storage, write cost, and allocation.
3. **`refresh_interval` = how often is data made searchable on schedule?** This is a dynamic setting; it affects search freshness and indexing performance, but does not substitute for flush, replication, or backups.

For Java/Spring Data Elasticsearch applications, pay attention to **API behavior**, **post-write search delay**, **shard allocation**, and **read/write aliases**. Choose values based on requirements, measure under realistic workloads, and plan reindex/alias migrations whenever primary shard counts need to change.
