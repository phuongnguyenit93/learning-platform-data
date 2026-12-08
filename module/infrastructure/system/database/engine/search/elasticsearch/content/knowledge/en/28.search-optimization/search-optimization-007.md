# Index Sorting, Routing, and Narrowing Queried Shards

An Elasticsearch search query is typically coordinated across multiple shards of the target indices. Each shard receives the request, performs its share of the work, and sends results back to the coordinating node to merge. When a query only needs data for a single tenant or a small time window, sending the request to every shard creates unnecessary network, CPU, and memory overhead.

Three techniques are commonly combined to cut this cost:

- **Routing** directs writes and queries to the shard holding a related group of documents.
- **Index sorting** orders documents inside segments according to a query-friendly sort order, enabling faster top-N retrieval in certain cases.
- **Shard pre-filtering** and targeting specific indices allow Elasticsearch to skip shards whose metadata proves they cannot contain matches.

These three techniques address different parts of the search path. Routing and pre-filtering can reduce how many shards are queried; index sorting optimizes finding and collecting results inside each selected shard. Therefore, index sorting does not replace routing, and a filter inside Query DSL alone does not guarantee Elasticsearch skips shards.

## 1. How Does Elasticsearch Pick Shards for a Search Request?

A client sends a search request to any node. That node acts as coordinator, resolves the target indices or data streams, determines which shards must participate, dispatches the request to appropriate shard copies, and merges returned results.

For a query without routing targeting an index with six primary shards, Elasticsearch generally dispatches the query across all six logical shards. Replicas provide additional shard copies to distribute read load and preserve availability; replicas do not reduce the number of logical primary shards the query must inspect.

Search cost can be split into two parts:

1. **Fan-out:** how many shards the coordinator must query and gather responses from.
2. **Work per shard:** how much data each shard reads, how many documents it evaluates, and how many results it collects.

Routing and narrowing target indices/shards primarily reduce fan-out. Index sorting primarily reduces work per shard when the query's sort order aligns with the index sort order.

## 2. Custom Routing: Co-Locating Related Data on the Same Shard

By default, Elasticsearch uses the document ID as the routing value. That value is hashed to select one primary shard in the index. When indexing documents with custom routing, the application supplies a value such as `tenant_id`, `customer_id`, or `account_id`; Elasticsearch uses that value to select the shard.

When documents for the same tenant are indexed with the same routing value, they land on the same shard under standard routing. When querying only that tenant, the client passes the same routing value so Elasticsearch routes the search request only to that shard.

### 2.1. Declaring the Mapping and Indexing Documents

For example, consider an orders index with a `tenant_id` field. Setting routing as required rejects write requests missing routing early, preventing accidental indexing under the default `_id` routing.

```http
PUT orders-v1
{
  "settings": {
    "number_of_shards": 6
  },
  "mappings": {
    "_routing": {
      "required": true
    },
    "properties": {
      "tenant_id": { "type": "keyword" },
      "created_at": { "type": "date" },
      "status": { "type": "keyword" },
      "total": { "type": "scaled_float", "scaling_factor": 100 }
    }
  }
}
```

Index a document with routing `tenant-42`:

```http
PUT orders-v1/_doc/order-100?routing=tenant-42
{
  "tenant_id": "tenant-42",
  "created_at": "2026-11-28T09:30:00Z",
  "status": "paid",
  "total": 125.50
}
```

With the Bulk API, routing is specified in each action's metadata:

```http
POST _bulk
{ "index": { "_index": "orders-v1", "_id": "order-101", "routing": "tenant-42" } }
{ "tenant_id": "tenant-42", "created_at": "2026-11-28T10:00:00Z", "status": "pending", "total": 80.00 }
```

### 2.2. Querying With the Same Routing Value

When reading only orders for `tenant-42`, pass the same routing value on the search request:

```http
GET orders-v1/_search?routing=tenant-42
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-42" } },
        { "term": { "status": "paid" } }
      ]
    }
  }
}
```

`routing=tenant-42` lets the coordinator narrow which shard to query. The `term` condition on `tenant_id` is still needed to express the business filter and verify matching data. Routing is a request-routing mechanism, not an authorization or security boundary.

Routing values must stay consistent between writes and reads. If a document is written with `routing=tenant-42` but searched with a different routing value, the queried shard may not hold that document and results will be missing. Omitting routing on search forces Elasticsearch to query all shards, though the query filter will still locate properly written documents. Get, Update, and Delete operations by ID also require the matching routing value when documents were indexed with custom routing.

A search request can accept multiple comma-separated routing values:

```http
GET orders-v1/_search?routing=tenant-42,tenant-43
```

Each routing value can hash to a different shard. As the list of routing values grows, the number of selected shards grows too; passing all tenants in a single request usually defeats fan-out reduction.

### 2.3. Routing via Aliases

Aliases can store default routing for writes and searches. This is handy when an application or component works exclusively with one specific tenant:

```http
POST _aliases
{
  "actions": [
    {
      "add": {
        "index": "orders-v1",
        "alias": "tenant-42-orders",
        "index_routing": "tenant-42",
        "search_routing": "tenant-42"
      }
    }
  ]
}
```

The application can query the alias without repeating the routing parameter on every request:

```http
GET tenant-42-orders/_search
{
  "query": {
    "term": {
      "tenant_id": "tenant-42"
    }
  }
}
```

`index_routing` applies to writes through the alias; `search_routing` applies to searches through the alias. If an alias points to multiple indices, ensure routing conventions are compatible across all of them. Alias filters can restrict matching documents, but should not be treated as a substitute for `search_routing` when the goal is reducing queried shards.

## 3. Partitioned Routing for Large Tenants

Standard routing sends every document sharing a routing value to a single shard in each index. This works great when tenants have roughly uniform sizes and traffic. However, a very large or write-heavy tenant can turn that shard into a hot shard while other shards sit with spare capacity.

Elasticsearch supports `index.routing_partition_size` to spread documents sharing one routing value across a bounded subset of shards. When partition size exceeds one, the routing value selects a shard partition; the document ID then selects a shard within that partition. Thus, one tenant's documents span a few shards instead of just one.

Example creating an index with eight primary shards and a partition size of two:

```http
PUT orders-partitioned-v1
{
  "settings": {
    "number_of_shards": 8,
    "routing_partition_size": 2
  },
  "mappings": {
    "_routing": {
      "required": true
    },
    "properties": {
      "tenant_id": { "type": "keyword" },
      "created_at": { "type": "date" },
      "status": { "type": "keyword" }
    }
  }
}
```

When writing, the application still passes the tenant routing value:

```http
PUT orders-partitioned-v1/_doc/order-200?routing=tenant-42
{
  "tenant_id": "tenant-42",
  "created_at": "2026-11-28T11:00:00Z",
  "status": "paid"
}
```

When searching with `routing=tenant-42`, Elasticsearch queries the shards belonging to that tenant's partition. More shards are queried than with single-shard routing, yet still far fewer than all eight shards.

Partition size is an index-design choice that must be set at index creation. Its value must be less than `number_of_shards`. Raising partition size spreads a large tenant's write load better, while increasing the shards queried per request for that tenant. Choose the value based on tenant size skew, write throughput, and query rates; do not raise partition size merely because one shard occasionally spikes CPU.

## 4. Index Sorting: Ordering Documents for Faster Top-N Retrieval

Elasticsearch stores documents in Lucene segments. Index sorting configures the sort order of documents when segments are created and maintains that order across merges. For example, a logs index can be sorted by `@timestamp` descending to serve queries fetching the newest logs.

Index sorting is an index-level setting configured at index creation. You cannot enable or change index sort order on an existing index via normal settings updates. To change the sort order, create a new index with the desired settings and migrate data via reindex or rollover.

### 4.1. Configuring Index Sort

Example orders index sorted by creation time descending:

```http
PUT orders-sorted-v1
{
  "settings": {
    "number_of_shards": 6,
    "index": {
      "sort.field": ["created_at"],
      "sort.order": ["desc"]
    }
  },
  "mappings": {
    "_routing": {
      "required": true
    },
    "properties": {
      "tenant_id": { "type": "keyword" },
      "created_at": { "type": "date" },
      "status": { "type": "keyword" }
    }
  }
}
```

Fields used for index sorting must support sorting and have doc values. Common types include `keyword`, numeric types, `date`, and `boolean`. Analyzed `text` fields are unsuitable directly; if sorting by string content is required, use a separate `keyword` field or multi-field. Nested fields are not supported as index sort fields.

You can specify multiple fields and ascending/descending orders per field:

```json
{
  "index": {
    "sort.field": ["tenant_id", "created_at"],
    "sort.order": ["asc", "desc"]
  }
}
```

Field order matters. In this example, `tenant_id` is the primary sort key; `created_at` orders documents within each tenant. For multi-valued fields, `index.sort.mode` can be set to `min` or `max` to pick the value used during sorting. Keep multi-valued sort handling consistent with query sorts.

### 4.2. Matching Query Sort With Index Sort

Index sorting allows Elasticsearch to terminate early when collecting top documents inside each segment if the query's sort matches the index sort order. For example, with index sort `created_at desc`, a query fetching the 20 newest orders should use the same order:

```http
GET orders-sorted-v1/_search
{
  "size": 20,
  "track_total_hits": false,
  "sort": [
    { "created_at": { "order": "desc" } }
  ],
  "query": {
    "term": {
      "status": "paid"
    }
  }
}
```

`track_total_hits: false` skips computing exact total hits. If the application requests exact total hits, Elasticsearch may need to continue evaluating matching documents rather than stopping once top results are collected. Therefore, early termination depends on both sort alignment and hit-counting requirements.

Index sort does not create a global order across the entire index. Documents are sorted within each segment; searches still combine results across segments and participating shards. If a query's sort differs from the index sort, Elasticsearch still returns properly sorted results without leveraging early termination.

### 4.3. Cost of Index Sorting

Sorting documents adds work during indexing, segment creation, and merges. This can reduce ingest throughput or increase merge pressure, especially on write-heavy indices. Index sorting typically fits read-heavy workloads running repeated top-N queries with a few stable sort orders.

Do not configure index sorting for every field an application might ever sort on. Start from your most critical queries, determine their real sort order, and measure both search latency and indexing speed before and after the change.

## 5. Narrowing Target Indices and Queried Shards

Routing is one deliberate way to select shards. In addition, you can reduce fan-out by restricting target indices and letting Elasticsearch prune shards that cannot match.

### 5.1. Targeting Appropriate Indices or Data Streams

If data is partitioned by time, target the data stream, alias, or subset of indices covering the required time span. For instance, querying November 28 data should not accidentally hit years of historical log indices.

```http
GET logs-2026.11.28,logs-2026.11.29/_search
{
  "query": {
    "range": {
      "@timestamp": {
        "gte": "2026-11-28T00:00:00Z",
        "lt": "2026-11-29T00:00:00Z"
      }
    }
  }
}
```

The index names above are illustrative. In real systems, use data streams or stable aliases so the application does not manage physical index lists manually across rollovers.

### 5.2. Shard Pre-Filtering and `can_match`

When a request targets many shards, Elasticsearch can run a pre-filter step before the main query phase. During this step, shards check whether the query can possibly match based on shard metadata. If a shard proves it cannot have matches, the coordinator skips that shard during the main query phase.

A classic example is a time-range `range` query across indices or shards with disjoint date spans. If the query's time window does not intersect a shard's data bounds, that shard can be skipped from the main request.

The `pre_filter_shard_size` parameter controls the shard-count threshold triggering pre-filtering. Example:

```http
GET logs-*/_search?pre_filter_shard_size=64
{
  "query": {
    "range": {
      "@timestamp": {
        "gte": "2026-11-28T00:00:00Z",
        "lt": "2026-11-29T00:00:00Z"
      }
    }
  }
}
```

Pre-filtering is not guaranteed to prune shards for every query. Pruning ability depends on the query and available metadata. Keep time conditions explicit, select sensible index scopes, and adjust the pre-filter threshold only after observing real workloads.

### 5.3. Distinguishing Shard Pruning From Other Parameters

Several parameters alter search execution without directly reducing the logical shard set:

| Mechanism | Primary Effect | Automatically Reduces Queried Shards? |
| --- | --- | --- |
| `routing` | Selects shards by routing value | Yes |
| Alias `search_routing` | Applies default routing for searches via alias | Yes |
| Restricting target indices/data streams | Reduces indices and shards in request scope | Yes |
| `can_match` pre-filter | Skips shards proven unable to match | Yes, when eligible |
| `term` or `range` query filter | Reduces matching docs within a shard | Not guaranteed |
| `preference` | Influences which shard copy/replica serves the request | No |
| `size` | Caps hits returned to the client | No |
| `terminate_after` | Caps documents collected per shard | No |

Distinguishing these prevents optimizing in the wrong place. For example, shrinking `size` from 100 to 10 does not stop the coordinator from dispatching requests to shards. Adding a `term` filter reduces documents evaluated per shard, but without routing or eligible pre-filtering, all shards in the index scope may still be called.

## 6. Combining Routing and Index Sorting in One Query Flow

Suppose an order management system serves many tenants. Most queries fetch recent orders for a single tenant, while a few large tenants produce heavy write traffic. You can design it as follows:

1. Use `tenant_id` as custom routing so single-tenant queries avoid fanning out to every shard.
2. Use partitioned routing if a single large tenant creates a hot shard; choose partition size based on shard count and traffic.
3. Sort the index by `created_at desc` if newest-orders top-N queries dominate.
4. Keep the `tenant_id` condition in `filter` to enforce business data scoping.
5. For time-based data, narrow indices or data streams by time range and leverage pre-filtering when metadata allows.

A request combining routing and index sort might look like:

```http
GET orders-sorted-v1/_search?routing=tenant-42
{
  "size": 20,
  "track_total_hits": false,
  "sort": [
    { "created_at": { "order": "desc" } }
  ],
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-42" } },
        { "range": {
            "created_at": {
              "gte": "2026-11-01T00:00:00Z",
              "lt": "2026-12-01T00:00:00Z"
            }
        }},
        { "term": { "status": "paid" } }
      ]
    }
  }
}
```

In this request, routing narrows which shards are queried; filters select the tenant, time range, and status; and the sort matches the index sort to support early top-hit collection. Each part plays a distinct role, and overall effectiveness depends on data distribution and real query ratios.

## 7. Common Design Mistakes

### Sending Almost All Data Through One Routing Value

If every document shares the same routing value, most data piles onto a single shard. That shard becomes a hotspot for indexing, search, and merges. Pick a routing key that distributes workload well; in multi-tenant systems, evaluate both tenant count and tenant size skew.

### Inconsistent Routing Across Paths

One write path using `tenant_id` while another omits routing or uses a different expression scatters a tenant's documents across shards. Searching with one routing value will then miss misrouted documents. Standardize routing in the data access layer and audit Bulk API calls, retries, reindexing, and updates/deletes.

### Using Routing as a Security Boundary

Routing only selects shards. Users could supply a different routing value if an API lets them control that parameter. The backend must resolve the authenticated tenant from verified identity, attach routing server-side, and still apply tenant authorization filters in the query.

### Choosing Too Large a Partition Size

A large partition size spreads one tenant's load across more shards, but increases how many shards participate in every query for that tenant. Pick partition size by balancing hot-shard risk against fan-out, then measure p95/p99 latency and ingest throughput.

### Expecting Index Sorting to Reduce Shard Count

Index sorting does not select shards. If a request still targets hundreds of shards, every shard still receives and processes its share of work. Address fan-out via target indices, routing, or pre-filtering; use index sorting to optimize work inside each selected shard.

### Enabling Index Sorting Without Measuring Write Cost

Index sorting can speed up top-N searches, but increases segment creation and merge work. If ingest throughput is the primary priority or queries sort in many varied ways, the gains may not outweigh the cost. Measure search latency, indexing throughput, and merge activity together.

## 8. Evaluation Workflow in Real Environments

Before changing index or routing strategies, establish a baseline on a representative workload: query share per tenant, average shards touched per request, largest tenant size, write rate, p50/p95/p99 search latency, and indexing throughput.

After making changes, verify:

- **Correctness:** compare routed query results against full-index queries on the same dataset; test large tenants, multi-routing values, and Get/Update/Delete paths.
- **Shard balance:** inspect document counts, indexing rates, and search load per shard to spot hot shards or skew.
- **Fan-out:** confirm single-tenant requests actually hit only expected shards; track queried index/shard counts over time.
- **Index sort gain:** compare latency before and after using identical queries, data, and load; keep `track_total_hits` unchanged across comparisons.
- **Ingest cost:** monitor bulk indexing rates, segment creation, and merge activity after enabling index sorting.
- **Stability:** test with production-like concurrency and tenant skew rather than a single small tenant in dev.

You can use the Profile API to inspect the query phase of a specific request, though Profile adds overhead and should not be the sole latency measurement. Combine cluster/shard stats, slow logs, and external benchmarks to evaluate the full request path.

When rollover creates new indices, ensure index sort and routing partition settings carry over via index templates. Inspect mappings and settings across all backing indices behind an alias or data stream; an alias can point to indices created at different times with differing configurations.

## 9. Design Checklist

- [ ] Queries have a clear tenant or data-group scope and a stable routing key.
- [ ] All write paths, Bulk APIs, retries, and updates/deletes pass the right routing value.
- [ ] Mapping enforces routing if the application forbids documents lacking custom routing.
- [ ] Routing keys do not concentrate most traffic onto one shard; large tenants are evaluated separately.
- [ ] Partition size balances fan-out against load distribution.
- [ ] Index sort reflects common sort orders, uses doc-values-enabled fields, and is set at index creation.
- [ ] Query sort aligns with index sort; total-hit counting requirements are weighed explicitly.
- [ ] Search targets are bounded with appropriate indices, aliases, or data streams; time queries use explicit `gte`/`lt` bounds.
- [ ] Routing, pre-filtering, query filters, `preference`, `size`, and `terminate_after` are clearly distinguished when analyzing fan-out.
- [ ] Search latency, indexing throughput, merge activity, and result correctness are all measured.

When routing, index sorting, and shard pre-filtering are tailored to the actual workload, Elasticsearch can cut participating shards and per-shard work. Outcomes depend on routing conventions, data distribution, index settings, and query shapes; verify gains against your own system's metrics before broad rollout.