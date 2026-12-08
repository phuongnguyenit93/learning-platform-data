# Verifying Version, Cluster Health, and Sample Data

## Lesson Objectives

In the **Environment** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, before studying mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, or Java/Spring Data Elasticsearch integration, you need an environment verified with concrete evidence.

After completing this lesson, you will be able to:

1. Connect to the right Elasticsearch cluster and read the Elasticsearch version, Lucene version, and node info via REST APIs.
2. Explain `green`, `yellow`, and `red` health statuses, read shard metrics, and recognize why a single-node environment can report `yellow`.
3. Check whether an index exists, inspect its mappings/settings, and verify indexed document counts.
4. Create a practice index and ingest a dataset with predictable verification results.
5. Validate data using `_count`, `_search`, `_mapping`, `_cat/shards`, and a simple aggregation.
6. Isolate common errors involving connectivity, permissions, refresh timing, shards, and sample data.

**Scope:** operations target a practice cluster where you have permission to connect and create indices. The index name used throughout is `es-lab-products-v1`; choose a distinct name if that index already exists on your cluster. `GET` requests are read-only observations. `PUT`/`POST` commands modify data in the practice index.

## 1. Identify the Endpoint and Practice Tooling

Elasticsearch exposes HTTP(S) APIs, typically on port `9200`. The address, authentication mechanism, and certificates depend on how it is deployed: local, Docker, VM, or managed service. Examples:

| Environment | Illustrative Address | What to Check |
|---|---|---|
| Local Elasticsearch with TLS | `https://localhost:9200` | HTTP CA certificate, user account, or API key |
| Local Elasticsearch with TLS explicitly disabled | `http://localhost:9200` | Use only when the actual lab environment permits it |
| Container publishing port to host | `https://localhost:9200` or mapped address | Port mapping and container HTTP/TLS settings |
| Cluster on another host | `https://es.example.internal:9200` | DNS, network, firewall, TLS, and access permissions |
| Managed Elasticsearch service | Provider-issued HTTPS endpoint | CA/trust, token/API key, and corresponding privileges |

This lesson uses **Kibana Dev Tools → Console** syntax so commands can be run sequentially, for example:

```http
GET /
```

In Console, the base URL and authentication are normally handled by the Kibana session connected to Elasticsearch. If using another HTTP client, prepend the full endpoint and configure authentication per your setup.

Example with `curl` when a local cluster uses HTTPS and Basic authentication:

```bash
curl --cacert /path/to/http_ca.crt --user elastic https://localhost:9200/
```

`curl` prompts for the password if not supplied inline. Substitute the CA certificate path, username, and endpoint for your actual cluster. The `elastic` account is merely an example for environments that provision it; real applications should use scoped identities. Never record passwords or API keys in sample docs, shell history, or repositories.

On Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`; invoke `curl.exe` when you want the real cURL program. Console `GET /...` syntax is OS-independent and is used throughout the remainder of the lesson.

### Initial Connectivity Check

```http
GET /
```

A successful response normally contains fields like:

```json
{
  "name": "es-node-1",
  "cluster_name": "learning-cluster",
  "cluster_uuid": "...",
  "version": {
    "number": "<running version>",
    "lucene_version": "<corresponding Lucene version>"
  },
  "tagline": "You Know, for Search"
}
```

This is an **illustration of the fields to inspect**, not JSON meant as input data. Real values for `name`, `cluster_name`, `cluster_uuid`, and version fields come directly from your cluster's response; exact structure may vary across releases.

If you receive HTTP `401`, check authentication first; `403` usually means the identity authenticated successfully but lacks permission for the specific API or resource. If the connection is refused or fails TLS, check the endpoint, process status, and certificate setup before testing data queries.

## 2. Check Elasticsearch and Lucene Versions

### 2.1. Read Cluster Version via the Root Endpoint

```http
GET /
```

Key fields to inspect:

- `version.number`: the Elasticsearch version advertised by the endpoint. Record this to match documentation, APIs, and compatible clients.
- `version.lucene_version`: the Apache Lucene version used by Elasticsearch, if exposed by the current version.
- `cluster_name` and `cluster_uuid`: identify the cluster to avoid running labs against the wrong environment.
- `name`: the name of the specific node that answered the request, not a list of all nodes in the cluster.

Do not infer the Elasticsearch server version from Kibana's UI version, Docker tags, or installed Java library versions. Those values can differ from the actual running Elasticsearch service.

### 2.2. Inspect Node Versions and Roles

```http
GET /_nodes?filter_path=cluster_name,nodes.*.name,nodes.*.version,nodes.*.roles
```

The `_nodes` API returns per-node details. `filter_path` simply narrows displayed fields for readability. On a multi-node cluster, compare `version` across nodes; temporary differences can occur during a controlled rolling upgrade. If mixed versions appear outside a maintenance window, verify the upgrade plan and compatibility against version-specific docs.

For a tabular summary:

```http
GET /_cat/nodes?v=true
```

In `_cat/nodes`, columns such as `name`, `ip`, `roles`, `heap.percent`, `ram.percent`, and `cpu` provide a quick view of nodes and resource usage. Column names can vary by version and the `h` parameter; `_cat` is designed for human inspection, whereas programmatic integrations should prefer structured JSON APIs.

**What to record:** capture `version` from `GET /`, the node/version list from `GET /_nodes`, and `cluster_name`/`cluster_uuid`. This is the minimum baseline needed later when checking install guides, plugins, Java clients, or Spring Data Elasticsearch.

## 3. Check Cluster Health

### 3.1. Reading `_cluster/health`

```http
GET /_cluster/health
```

Commonly returned fields:

| Field | Meaning to Understand |
|---|---|
| `cluster_name` | Name of the cluster being queried |
| `status` | Primary/replica shard allocation status: `green`, `yellow`, `red` |
| `number_of_nodes` | Total nodes in the cluster |
| `number_of_data_nodes` | Nodes holding data roles |
| `active_primary_shards` | Number of active primary shards |
| `active_shards` | Total active shard copies, including primaries and replicas |
| `unassigned_shards` | Number of unassigned shard copies |
| `initializing_shards` | Shards currently initializing |
| `relocating_shards` | Shards currently moving between nodes |
| `timed_out` | Whether the health API timed out waiting for a requested condition |

### 3.2. Interpreting the Three Health Statuses

| Status | Meaning | Next Step |
|---|---|---|
| **`green`** | All required primary and replica shards are allocated | Shard allocation is healthy; still verify queries and resources |
| **`yellow`** | All primary shards are active, but at least one replica shard is unassigned | Inspect which shards are unassigned, node count, replica settings, and allocation conditions |
| **`red`** | At least one primary shard is not active | Part of the data may be inaccessible; check allocation and node status |

`green` reflects shard allocation—it **does not automatically guarantee** fast queries, accurate data, proper permissions, or safe disk headroom. `yellow` likewise does not mean all searches fail: primary shards still serve requests, though redundancy for some partitions is incomplete.

#### Common Case: Single-Node Cluster

If an index has **1 primary shard + 1 replica**, Elasticsearch cannot place both the primary and replica copy of the same shard onto the single node. As a result, a single-node environment often has unassigned replicas and reports `yellow`, while primaries continue serving queries.

For an **isolated practice index** on a single-node cluster, you may intentionally set `number_of_replicas: 0` so that index can reach `green`. This is strictly for lab setups; production clusters must configure replicas according to fault-tolerance requirements and node count. Always distinguish **cluster-wide** health from **index-level** health: a `green` sample index will not make the whole cluster `green` if other indices still have unassigned shards.

### 3.3. Inspecting Index Shards and Health

```http
GET /_cat/indices?v=true
GET /_cat/shards?v=true
```

To inspect a specific index after creating it in the next section:

```http
GET /_cluster/health/es-lab-products-v1
GET /_cat/shards/es-lab-products-v1?v=true
```

Columns such as `prirep` (`p` for primary, `r` for replica), `state`, `docs`, and `node` show where each copy resides. If the cluster is relocating or initializing shards, counts may change during observation.

When investigating why a shard remains unassigned, `_cluster/allocation/explain` provides diagnostic reasons. Use this deeper diagnostic step after confirming unassigned shards from health/cat APIs.

## 4. Pre-Flight Check Before Creating Sample Data

Before writing test data, verify the following:

1. `GET /` returns the expected cluster name and version.
2. `GET /_cluster/health` shows no primary shard issues outside your scope; if `red`, understand why before proceeding.
3. Your identity has permission to create indices, write documents, read mappings, and search in the practice namespace.
4. Confirm `es-lab-products-v1` does not conflict with existing active data; if it already exists, pick a dedicated lab name and use it consistently across all examples.

Check whether the index already exists:

```http
HEAD /es-lab-products-v1
```

Normally, HTTP `200` means the index exists and `404` means it was not found. If your identity has restricted permissions or sits behind a proxy, status codes may reflect access policy; do not infer non-existence from authorization failures.

List indices visible to your current permissions:

```http
GET /_cat/indices?v=true
```

The examples below assume `es-lab-products-v1` **does not yet exist** or you have substituted a completely new name.

## 5. Create Index and Mapping for the Sample Dataset

We use a set of documents modeling a technical bookstore. A fixed dataset makes it straightforward to validate mappings, text analysis, filtering, aggregations, and later Java/Spring Data Elasticsearch integration.

### 5.1. Field Design

| Field | Type | Purpose |
|---|---|---|
| `sku` | `keyword` | Product code: exact matching, filtering |
| `title` | `text` + `title.keyword` | Full-text search by title and exact full-value access when needed |
| `description` | `text` | Full-text search on descriptions |
| `category` | `keyword` | Filtering and bucket aggregations |
| `price_vnd` | `long` | Price in VND for range queries or sorting |
| `in_stock` | `boolean` | Availability status |
| `created_at` | `date` | Date filtering and sorting |

For `price_vnd`, integer values avoid floating-point rounding confusion for currency. `title`/`description` use the default analyzer for `text` when none is specified; Vietnamese tokenization quality should be verified with `_analyze` in the analyzer lessons.

### 5.2. Create an Index with One Primary and Zero Replicas for a Single-Node Lab

```http
PUT /es-lab-products-v1
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "title": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "description": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "price_vnd": {
        "type": "long"
      },
      "in_stock": {
        "type": "boolean"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

A successful response usually contains `acknowledged: true` and index/shards confirmation. If `resource_already_exists_exception` is returned, an index with that name already exists; avoid deleting indices with unknown ownership. Pick a different index name to continue.

In multi-node or production environments, never blindly copy `number_of_replicas: 0` from this example. Primary and replica counts must be chosen based on data volume, query load, and fault tolerance.

### 5.3. Verify Applied Mapping and Settings

```http
GET /es-lab-products-v1/_mapping
GET /es-lab-products-v1/_settings
```

Confirm `sku` and `category` are `keyword`; `title` and `description` are `text`; `price_vnd` is `long`; `title.keyword` exists; and `settings.index` shows the configured `number_of_shards` and `number_of_replicas`. The settings API may return additional default or auto-generated entries; it does not need to match the creation JSON line for line.

## 6. Ingest Five Sample Documents Using the Bulk API

### 6.1. Practice Dataset

| ID | SKU | Title | Category | Price (VND) | In Stock |
|---|---|---|---|---:|---|
| `p01` | `ES-001` | Elasticsearch căn bản | search | 250.000 | Yes |
| `p02` | `LC-002` | Lucene thực hành | search | 320.000 | Yes |
| `p03` | `DB-003` | SQL thực chiến | database | 290.000 | No |
| `p04` | `ES-004` | Elasticsearch nâng cao | search | 420.000 | Yes |
| `p05` | `JV-005` | Java và Spring Data | application | 350.000 | Yes |

Descriptions and creation dates are populated in the Bulk request below.

### 6.2. Send the Bulk Request

`_bulk` uses **NDJSON** format: one action metadata line and one document source line per `index` operation. Do not pretty-print each document across multiple lines. The payload must end with a trailing newline; Dev Tools supports entering Bulk payloads as illustrated.

```http
POST /es-lab-products-v1/_bulk
{"index":{"_id":"p01"}}
{"sku":"ES-001","title":"Elasticsearch căn bản","description":"Nhập môn lập chỉ mục và tìm kiếm toàn văn bằng Elasticsearch","category":"search","price_vnd":250000,"in_stock":true,"created_at":"2026-09-12"}
{"index":{"_id":"p02"}}
{"sku":"LC-002","title":"Lucene thực hành","description":"Tìm hiểu analyzer, term và chỉ mục đảo trong Apache Lucene","category":"search","price_vnd":320000,"in_stock":true,"created_at":"2026-09-18"}
{"index":{"_id":"p03"}}
{"sku":"DB-003","title":"SQL thực chiến","description":"Truy vấn bảng quan hệ và tối ưu SQL","category":"database","price_vnd":290000,"in_stock":false,"created_at":"2026-10-01"}
{"index":{"_id":"p04"}}
{"sku":"ES-004","title":"Elasticsearch nâng cao","description":"Phân tích dữ liệu bằng aggregation và Query DSL trong Elasticsearch","category":"search","price_vnd":420000,"in_stock":true,"created_at":"2026-10-08"}
{"index":{"_id":"p05"}}
{"sku":"JV-005","title":"Java và Spring Data","description":"Kết nối ứng dụng Java với hệ thống tìm kiếm","category":"application","price_vnd":350000,"in_stock":true,"created_at":"2026-10-11"}

```

**Always inspect `errors` and individual `items[]` in the Bulk response.** HTTP `200` at the request level does not guarantee every individual operation succeeded; `errors: true` means at least one item failed, requiring inspection of `items[].index.error`. Re-running the same 5 `_id` values with `index` overwrites those documents, keeping the logical document count at 5 if the index holds only this sample set and all items succeed.

### 6.3. Refresh to Make Data Searchable

```http
POST /es-lab-products-v1/_refresh
```

Elasticsearch is **near real-time** search. A successful write does not guarantee newly written documents appear immediately in `_search`; refreshing makes new segments searchable. Manual refresh is used here for reproducible lab steps, not as a default after every write in high-throughput production pipelines.

Note an important distinction: `GET /es-lab-products-v1/_doc/p01` can reflect recent changes via real-time GET even before `_search` sees them after a refresh. Thus, fetching a document by ID and querying via search answer two different questions.

## 7. Verify Counts, Mappings, and Searchability

### 7.1. Count Documents

```http
GET /es-lab-products-v1/_count
```

If a fresh index was created and all five items succeeded, expected output is:

```json
{
  "count": 5,
  "_shards": {
    "total": 1,
    "successful": 1,
    "skipped": 0,
    "failed": 0
  }
}
```

The `_shards` block is an **illustration** for an index with one primary shard serving the request; exact counts can vary by cluster. Focus on verifying `count: 5` and `failed: 0`.

Fetch one document by ID:

```http
GET /es-lab-products-v1/_doc/p01
```

Confirm `found: true`, `_id: "p01"`, and `_source.sku: "ES-001"`.

### 7.2. Full-Text Search

```http
GET /es-lab-products-v1/_search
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

With the mapping and dataset created above, expected results are **2 documents: `p01` and `p04`**. `match` analyzes the query string using the field's analyzer; `_score` and ordering can vary across datasets, versions, and similarity settings, so verify the matched ID set primarily.

### 7.3. Exact Filter by Category and Stock Status

```http
GET /es-lab-products-v1/_search
{
  "size": 10,
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "term": { "in_stock": true } }
      ]
    }
  }
}
```

Expected results are `p01`, `p02`, and `p04`: all three products in category `search` have `in_stock: true`. Filters test exact boolean inclusion without computing full-text relevance scores.

### 7.4. Range Query by Price

```http
GET /es-lab-products-v1/_search
{
  "_source": ["sku", "price_vnd"],
  "query": {
    "range": {
      "price_vnd": {
        "lte": 300000
      }
    }
  },
  "sort": [
    { "price_vnd": "asc" }
  ]
}
```

Expected results are **`p01` (250,000 VND)** and **`p03` (290,000 VND)** in ascending order. This illustrates numeric range queries rather than text analysis.

### 7.5. Terms Aggregation by Category

```http
GET /es-lab-products-v1/_search
{
  "size": 0,
  "aggs": {
    "products_by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
```

Across the five documents, expected buckets are:

| `key` | `doc_count` |
|---|---:|
| `search` | 3 |
| `application` | 1 |
| `database` | 1 |

For buckets tied on `doc_count`, Elasticsearch applies tie-breaking sort rules, so display order may differ from the table. Match on `key`/`doc_count` pairs. `category` uses `keyword`, making it suitable for exact-value aggregations.

## 8. Check Shards and Index After Ingest

```http
GET /_cluster/health/es-lab-products-v1
GET /_cat/indices/es-lab-products-v1?v=true
GET /_cat/shards/es-lab-products-v1?v=true
```

For the sample index on a cluster with sufficient resources and an allocated primary shard:

- `GET /_cluster/health/es-lab-products-v1` can report `green` because the sample index has 1 primary shard and 0 replicas.
- `_cat/shards` shows one primary shard row `p` for the sample index in state `STARTED` once allocated.
- `_cat/indices` displays index name, health, open status, `docs.count`, and store size. Store size has no fixed "correct answer" because Lucene segments, metadata, refreshes, and merges affect it.
- Cluster-wide `GET /_cluster/health` may still report `yellow`/`red` if **other indices** have issues. Never infer whole-system health solely from one sample index.

Do not treat `docs.count` in `_cat/indices` as the sole business-level verification metric. It reflects Lucene-level documents; with nested mappings or ongoing writes/deletes, that number can differ from logical document counts. In this flat lab, `_count` and `_search` checks verify counts more clearly.

### Verification Evidence to Record Before the Next Lesson

Your verification record should capture the observed facts below without saving credentials:

| Item | API | Criterion |
|---|---|---|
| Cluster | `GET /` | Expected `cluster_name`/`cluster_uuid`; recorded version |
| Nodes | `GET /_nodes` | Node list, versions, and roles observed |
| Health | `GET /_cluster/health` | Understood `status`, `active_primary_shards`, and `unassigned_shards` |
| Lab index | `GET /es-lab-products-v1/_mapping` | Mapping matches designed fields |
| Lab shard | `GET /_cat/shards/es-lab-products-v1?v=true` | Primary shard allocated |
| Data | `GET /es-lab-products-v1/_count` | `count = 5` |
| Search | `match` on `title` | Matches `p01`, `p04` |
| Filter | `term` on `category` and `in_stock` | Matches `p01`, `p02`, `p04` |
| Aggregation | `terms` on `category` | Buckets return counts `3/1/1` |

## 9. Symptom-Based Troubleshooting

| Symptom | Common Cause | Next Check |
|---|---|---|
| `Connection refused` / timeout | Elasticsearch not running, wrong hostname/port, port unpublished, network blocked | Verify endpoint, process/container, port, and network reachability |
| TLS handshake or certificate error | Using `http` instead of `https`, wrong CA/chain, or hostname mismatch | Check scheme, trusted CA, certificate, and hostname; never disable TLS checks as a "fix" |
| HTTP `401` | Missing or invalid authentication | Verify username/API key and authentication setup |
| HTTP `403` | Insufficient privileges for API or index | Inspect role privileges of the active identity |
| `HEAD /index` returns `404` | Index does not exist or typo in name | Check namespace, name, permissions, and index creation step |
| `resource_already_exists_exception` | Sample index name already taken | Choose a fresh index name consistently across all commands |
| Bulk HTTP `200` but missing documents | One or more Bulk items failed | Check `errors` and `items[].index.status/error`; fix failed items |
| `_count` below 5 right after Bulk | Document error, missing refresh, or checking wrong index | Check Bulk item errors, refresh, index name, and IDs |
| `_search` misses doc while `GET _doc/id` finds it | Search has not refreshed yet | Run `POST /index/_refresh` in lab and retry |
| `yellow` on a single-node cluster | Unassigned replicas due to single node | Check `_cat/shards`, verify replica count, distinguish lab index vs. cluster |
| `red` or unexpected `unassigned_shards` | Primary shard unallocated, node/storage/allocation issue | Check health, shards, nodes, logs; use allocation explain if needed |
| `match` results differ from expected | Wrong mapping, analyzer, field, content, or stale data | Check `_mapping`, `_analyze`, `_source`, and actual query |
| Aggregation returns empty buckets | Wrong field name/type or data differs from expectation | Verify `category` is `keyword`, mapping, and `_count` |

If testing on a shared cluster, **never alter replica settings or delete other indices** just to turn the cluster `green`. For this lab, verify your assigned index's health, then report cluster-wide status as a separate observation.

### Minimum Diagnostic Flow

```mermaid
flowchart TD
    A["GET / succeeds?"] -->|No| B["Check URL, TLS, network, auth"]
    A -->|Yes| C["GET /_cluster/health"]
    C --> D{"Lab index primary shard ready?"}
    D -->|No| E["Check shard allocation and nodes"]
    D -->|Yes| F["Inspect Bulk errors"]
    F --> G{"Any item errors?"}
    G -->|Yes| H["Fix failed items and re-ingest"]
    G -->|No| I["Refresh and GET /_count"]
    I --> J{"count = 5?"}
    J -->|No| K["Check index, IDs, mapping, and source data"]
    J -->|Yes| L["Run match, filter, aggregation"]
```

This diagram assumes you have already created the lab index. When `_cluster/health` reports `yellow` due to replicas on **other indices**, you can still test queries on the lab index as long as its primary shard is ready.

## 10. Self-Check Questions

1. Why should you read `version.number` from `GET /` even if you already know the Kibana or Docker image version?
2. A single-node cluster has an index showing `yellow` because its replica is unassigned. Must searches against the primary shard fail?
3. Between `GET /_cluster/health` and `GET /_cluster/health/es-lab-products-v1`, which reflects the whole system and which reflects a single index?
4. Why must you still inspect `errors` and `items[]` after a Bulk HTTP `200` response?
5. Why can `_search` occasionally miss a document while `GET /_doc/p01` already returns it?
6. With the lab dataset, how many documents match `category = "search"` and `in_stock = true`? Why?
7. What `key`/`doc_count` pairs does the `terms` aggregation on `category` return?
8. When `_count = 5` yet a `match` query fails to return expected hits, what should you inspect first?

**Answer guide:** (1) the server version is direct evidence of the running cluster; (2) no, an active primary still serves searches; (3) cluster-wide vs. index-scoped; (4) each Bulk item reports its own outcome; (5) search depends on refresh whereas real-time GET reads recent writes; (6) 3 documents: `p01`, `p02`, `p04`; (7) `search: 3`, `application: 1`, `database: 1`; (8) mapping, analyzer, queried field, actual values in `_source`, refresh, and target index/ID.

## 11. Readiness Criteria Before Moving On

A learning Elasticsearch environment can be considered **ready for upcoming lessons** once you have verified the right endpoint and cluster version, understood observed health/shards, created the sample index, Bulk-indexed all five documents successfully, confirmed `_count` returns 5, and verified query/aggregation outputs.

From this foundation, the **mappings and analyzers** lessons will explain how text is tokenized into terms; **Query DSL, relevance scoring, and aggregations** will reuse the shared dataset to verify query correctness; **vector search** will build upon appropriate vector mappings; and **shard management, query tuning, security, backups, and Java/Spring Data Elasticsearch integration** will rely on your verified ability to inspect version, cluster state, and data via REST APIs.
