# Distinguishing Management APIs, Search APIs, and CAT APIs in Elasticsearch

Elasticsearch exposes REST APIs over HTTP to create and manage indices, write documents, perform full-text search, compute aggregations, inspect shards, monitor clusters, and perform many other tasks. When developing with Java or Spring Data Elasticsearch, or troubleshooting in Kibana Dev Tools, it is crucial to choose the right API based on **the purpose of the operation**, **the required output format**, and **access permissions**.

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, REST API knowledge underpins learning mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, query tuning, shard administration, security, and backups. This lesson focuses on three groups that are commonly confused: **management/administration APIs**, **search APIs**, and **CAT APIs (compact and aligned text APIs)**.

After this lesson, you will be able to:

- Look at an endpoint and explain whether it is for managing resources, querying data, or quickly observing system state.
- Choose JSON REST APIs appropriately for backends/monitoring and use CAT APIs properly for human diagnostics.
- Read key response fields and distinguish HTTP status from cluster/shard status.
- Practice on a single index, comparing outputs across management, search, and CAT APIs.
- Select least-privilege permissions when connecting from Java, Spring Data Elasticsearch, and operational tools.

> **Version scope:** Examples use common APIs in Elasticsearch 8.19 and 9.x in self-managed mode or equivalently supported environments. Endpoint names, parameters, entitlements, and API availability on Elastic Cloud Serverless must be checked against the documentation for the **exact version/deployment type** you are running. Examples are written for **Kibana Dev Tools → Console**.

## 1. Map of Elasticsearch REST API Groups

A request typically consists of an **HTTP method**, **endpoint**, **query parameters**, optional **body**, and **credentials**. Responses are usually JSON with an HTTP status code, whereas CAT APIs return tabular plain text by default.

```text
Application / Operational Tool
            |
            | HTTPS + authentication + authorization
            v
      Elasticsearch REST API
            |
            +-- Management (cluster / index / mapping / snapshot ...)
            |      +-- GET  /_cluster/health
            |      +-- PUT  /lesson_index
            |      +-- GET  /lesson_index/_mapping
            |      +-- PUT  /lesson_index/_settings
            |
            +-- Search and Data Analytics
            |      +-- GET  /lesson_index/_search
            |      +-- POST /lesson_index/_msearch
            |      +-- GET  /lesson_index/_count
            |
            +-- CAT (human-readable diagnostic tables)
                   +-- GET /_cat/health?v=true
                   +-- GET /_cat/indices?v=true
                   +-- GET /_cat/shards?v=true
```

| Criterion | Management APIs | Search APIs | CAT APIs |
|---|---|---|---|
| Primary purpose | Inspect, create, configure, and operate Elasticsearch resources | Query documents, compute relevance scores, and analyze data | Quickly inspect operational metrics in a compact table |
| Typical users | Administrators, DevOps/SRE, deployment pipelines, config services | Backend services, search apps, data/analytics, Java clients | Operators, learners using Console/terminal |
| Representative endpoints | `/_cluster/health`, `/{index}/_mapping`, `/{index}/_settings`, `/_snapshot` | `/{index}/_search`, `/{index}/_count`, `/{index}/_msearch` | `/_cat/indices`, `/_cat/nodes`, `/_cat/shards` |
| Response format | Structured JSON; some write operations mainly confirm acknowledgment | JSON with `hits`, `aggregations`, `_shards`, query duration | Columnar text by default; supports `format=json` but still intended for humans |
| Modifies the system? | **Yes** for write/config APIs; many read-only APIs also exist | Standard queries **do not modify documents**; search APIs are not data-write paths | Common CAT endpoints are observational tools, not for modifying resources |
| Use as application interface? | Yes, where administration is needed with strict permission controls | **Yes**, this is the primary path for retrieving search data | **No**: Elastic designs CAT for humans and recommends JSON APIs for apps |

**Note on classification:** These are three **functional groupings to guide API selection**, not three mutually exclusive compartments in reference docs. Document write APIs like `PUT /{index}/_doc/{id}` and `POST /_bulk` belong to Document/Bulk APIs; they handle indexing and must not be conflated with search APIs simply because both operate on data. An API like `GET /_cluster/health` is **read-only management**, whereas `PUT /_cluster/settings` is **configuration-mutating management**.

## 2. Management APIs: Operating Clusters, Nodes, and Indices

### 2.1. Cluster- and Node-Level Management

| Practical need | Sample endpoint | Meaning |
|---|---|---|
| Check whether the cluster has all primary/replica shards | `GET /_cluster/health` | Returns JSON status `green`/`yellow`/`red` and shard counts |
| Identify why shards are unassigned | `POST /_cluster/allocation/explain` | Explains shard allocation decisions |
| View pending cluster tasks | `GET /_cluster/pending_tasks` | Assists with cluster diagnostics |
| Inspect node statistics | `GET /_nodes/stats` | CPU, JVM, heap, filesystem, thread pools, etc. per API |
| View cluster settings | `GET /_cluster/settings` | Reads configured values; supports `include_defaults` |
| Update cluster settings | `PUT /_cluster/settings` | Changes dynamic settings; system-wide impact requires authorization and change control |

Example checking health:

```http
GET /_cluster/health
```

Illustrative response with fields condensed:

```json
{
  "cluster_name": "es-learning",
  "status": "yellow",
  "number_of_nodes": 1,
  "active_primary_shards": 2,
  "active_shards": 2,
  "unassigned_shards": 2
}
```

Meaning of health colors:

- **Green:** all primary and replica shards are allocated.
- **Yellow:** primary shards are allocated, but some replica shards remain unassigned. In a single-node lab, replicas cannot be placed on the same node as primaries, so yellow is common.
- **Red:** at least one primary shard is unassigned; data or availability for some indices may be affected.

Health color is an **operational status inside the JSON payload**, not an HTTP code. For instance, `GET /_cluster/health` can still return **HTTP 200** while `status` is `yellow` or `red`.

### 2.2. Index- and Mapping-Level Management

| Need | REST API | Operation type |
|---|---|---|
| Create an index with mappings and settings | `PUT /articles` | Configuration write |
| View mappings | `GET /articles/_mapping` | Read |
| Add allowed mapping fields | `PUT /articles/_mapping` | Configuration write; restricted for changing existing field types |
| View index settings | `GET /articles/_settings` | Read |
| Change dynamic settings | `PUT /articles/_settings` | Configuration write; supports only dynamic settings |
| View index statistics | `GET /articles/_stats` | Read |
| Manage index aliases | `POST /_aliases`, `GET /_alias` | Write/read aliases |
| Configure snapshot repository | `PUT /_snapshot/{repository}` | Backup administration |
| Delete an index | `DELETE /articles` | Destructive operation; execute only when approved in real systems |

Not all management APIs mutate data. Separate **reading state/configuration** from **modifying configuration** and **deleting resources**. Also, a response with `"acknowledged": true` only confirms acknowledgment per the API contract; when creating an index, also inspect `shards_acknowledged` and index health if you need to confirm shards are active.

### 2.3. Common Operational Questions

**Why is an index yellow?** Start with `GET /_cluster/health/{index}`, then use `GET /_cat/shards/{index}` for a quick look; if you need the exact allocation reason, call `POST /_cluster/allocation/explain`.

**What fields are defined in the mapping?** Use `GET /{index}/_mapping`. CAT indices shows index status, not analyzer details, `text`/`keyword`/`dense_vector` types, or field configurations.

**Is the cluster running out of space or overloaded?** Use `GET /_nodes/stats` or relevant statistics APIs for monitoring systems; CAT nodes/allocation helps with quick human inspection.

## 3. Search APIs: Querying Documents and Computing Aggregations

The Search API retrieves data matching conditions, sorts results, computes `_score`, and aggregates metrics; it plays a central role in full-text search, filtered search, and vector search applications.

### 3.1. Common Search Endpoints

| Endpoint | Purpose | Use case |
|---|---|---|
| `GET /articles/_search` or `POST /articles/_search` | Search documents using Query DSL | Search box, filters, relevance ranking |
| `GET /articles/_count` or `POST /articles/_count` | Count documents matching a query | Result counts, volume reporting |
| `POST /articles/_msearch` | Send multiple queries in one HTTP request with NDJSON body | Dashboard pages with multiple search panels |
| `GET /articles/_explain/{id}` | Explain why a document matched and how it was scored | Analyzing relevance scores |
| `POST /articles/_search` with `aggs` | Group, count, and summarize over the result set | Statistics by topic, time, or numeric values |
| `GET /articles/_search` with `knn` | Nearest-neighbor search in vector space | Semantic/vector search with embeddings |

Avoid calling `GET /_search` without specifying an index when your application only needs a specific dataset: the request could search across unintended indices. Target the appropriate index, data stream, or alias to control scope and permissions.

### 3.2. Query DSL Example and Response Fields

```http
GET /articles/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Elasticsearch" } }
      ],
      "filter": [
        { "term": { "topic": "search" } }
      ]
    }
  },
  "size": 10
}
```

Explanation:

- `match` runs full-text search against analyzed fields, suitable for text keywords.
- `term` matches an exact indexed token; here, `topic` should have a `keyword` mapping.
- `must` participates in matching and can influence `_score`; `filter` checks conditions without computing relevance scores.
- `size` caps returned hits; for deep pagination, review `from`/`size` limits and `search_after` options.

A `_search` response typically includes:

```json
{
  "took": 4,
  "timed_out": false,
  "_shards": {
    "total": 1,
    "successful": 1,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": {
      "value": 1,
      "relation": "eq"
    },
    "max_score": 0.3,
    "hits": [
      {
        "_index": "articles",
        "_id": "1",
        "_score": 0.3,
        "_source": {
          "title": "Học tìm kiếm với Elasticsearch",
          "topic": "search"
        }
      }
    ]
  }
}
```

This is an **illustrative response**, not a fixed score value. `_score` depends on analyzers, index statistics, scoring algorithms, and the query. Inspect:

- `hits.hits`: returned documents with metadata and `_source` data (when requested/returned).
- `hits.total.value` and `hits.total.relation`: counted hits; by default Elasticsearch optimizes total-hit tracking above a threshold, so for exact counts on large result sets consider `track_total_hits: true` or `_count`.
- `aggregations`: summary results when `aggs` is included in the query.
- `took`, `timed_out`, `_shards.failed`: execution signals. HTTP 200 does not guarantee all shards succeeded in every situation.

### 3.3. How Do the Search and Count APIs Differ?

`_search` returns hit lists, scores, pagination, and aggregations; `_count` returns only the number of documents matching Query DSL (along with shard execution info). If a UI needs only a **document count**, `_count` communicates intent more clearly.

```http
GET /articles/_count
{
  "query": {
    "term": {
      "topic": "search"
    }
  }
}
```

```json
{
  "count": 2,
  "_shards": {
    "total": 1,
    "successful": 1,
    "skipped": 0,
    "failed": 0
  }
}
```

The response assumes two documents have `topic=search`. Use `_count` with a query to count documents matching **business criteria**, rather than inferring counts from a CAT column named `docs.count`.

## 4. CAT APIs: Diagnostic Tables for Humans

**CAT** stands for **compact and aligned text**. CAT APIs format system statistics into concise columns convenient for reading in Dev Tools or terminals. Elastic explicitly states that CAT APIs are **for human consumption only** and recommends that applications use the **corresponding JSON APIs**.

### 4.1. Useful CAT Commands

| CAT endpoint | Quick observation | JSON API commonly used in code |
|---|---|---|
| `GET /_cat/health?v=true` | One-line cluster health summary | `GET /_cluster/health` |
| `GET /_cat/indices?v=true` | Index list, health, shards, docs, storage | `GET /{index}/_stats`, `GET /{index}/_settings`, `GET /_cluster/health/{index}` depending on data needed |
| `GET /_cat/shards?v=true` | Primary/replica shards, state, hosting node | `GET /_cluster/state`, `POST /_cluster/allocation/explain` for JSON/detailed diagnosis |
| `GET /_cat/nodes?v=true` | Nodes and summary operational metrics | `GET /_nodes/stats`, `GET /_nodes` |
| `GET /_cat/aliases?v=true` | Which indices aliases point to | `GET /_alias` |
| `GET /_cat/count/{index}?v=true` | Document count formatted for human reading | `GET /{index}/_count` |
| `GET /_cat/segments/{index}?v=true` | Lucene segment distribution | `GET /{index}/_segments` |
| `GET /_cat/recovery/{index}?v=true` | Shard recovery progress | `GET /{index}/_recovery` |

Some CAT APIs do not have a **one-to-one** JSON equivalent; choose the management or statistics API that provides the exact fields your application truly requires. Endpoint availability can differ on Elastic Cloud Serverless.

### 4.2. Display Parameters of CAT APIs

```http
GET /_cat
GET /_cat/indices?v=true
GET /_cat/indices?help=true
GET /_cat/indices?v=true&h=health,status,index,pri,rep,docs.count,store.size&s=index:asc
GET /_cat/indices?format=json&h=index,docs.count
```

| Parameter | Purpose | Example |
|---|---|---|
| `v=true` | Show column header row | `/_cat/indices?v=true` |
| `h` | Select output columns | `h=index,pri,rep,docs.count` |
| `s` | Sort by column and direction | `s=index:asc` |
| `help=true` | List columns, short names, and descriptions | `/_cat/indices?help=true` |
| `format=json` | Return rows as a JSON array | `/_cat/indices?format=json` |
| `bytes` | Select byte display units | `bytes=mb` |

Example table output (illustrative numbers):

```text
health status index        pri rep docs.count store.size
green  open   rest_api_lab 1   0           2      9.7kb
```

**Common trap:** `format=json` only changes how CAT output is formatted; it does **not** make the returned fields a stable data contract suitable for long-term application dependencies. Column order, names, and formatting can change across commands or versions, and many values are pre-formatted display strings. When writing Java/monitoring tools, use JSON APIs with schemas tailored to that purpose.

### 4.3. Why Is CAT Indices `docs.count` Not Equal to `_count`?

`GET /_cat/indices` pulls low-level statistics from **Lucene**. The `docs.count` column can include **hidden nested documents** created internally by Elasticsearch to represent `nested` fields or other internal structures. By contrast, `GET /{index}/_count` is designed to count **logical Elasticsearch documents** matching a query. Additionally, recent index/refresh activity can cause timing discrepancies during observation.

For example, suppose a user indexes 1 product document containing 3 objects in a `nested` field. CAT indices may show more than 1 in `docs.count` because it counts internal Lucene nested documents, whereas `GET /products/_count` (defaulting to `match_all`) returns **1 Elasticsearch document**. Therefore:

- **For business dashboards:** use `_count` or `_search` with appropriate Query DSL.
- **For observing Lucene/shard metrics:** use CAT indices or JSON index stats, interpreting each metric's exact definition.
- **For ingesting CAT output into automation:** switch to the proper JSON API, even though CAT supports `format=json`.

## 5. Hands-On: Comparing All Three Groups on One Index

This lab assumes you have an Elasticsearch cluster supporting these REST APIs, connected to Kibana Dev Tools Console, logged in with an account having permission to create indices, write documents, read data, and inspect health/CAT. **Run only in an isolated lab environment**; never run create/delete commands on production clusters.

### Step 1 — Management API: Create Index and Mapping

```http
PUT /rest_api_lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "topic": {
        "type": "keyword"
      },
      "published_at": {
        "type": "date"
      }
    }
  }
}
```

Meaning:

- `title: text` fits `match` queries and relevance scoring; the default analyzer processes the text.
- `topic: keyword` fits exact filtering and `terms` aggregations.
- `published_at: date` supports date-range filtering.
- `number_of_shards: 1` and `number_of_replicas: 0` keep a **single-node** lab from turning yellow due to unassigned replicas. **Do not default to `replica=0` in production**, because losing the node holding a primary shard can cause service downtime or data loss without replicas/recovery mechanisms.

Check two read-only management APIs:

```http
GET /rest_api_lab/_mapping
GET /rest_api_lab/_settings
```

The `_mapping` output confirms the field types as created. `_settings` displays index settings, including values not explicitly passed in the original request that Elasticsearch generated automatically.

### Step 2 — Document API: Index Sample Data

This is a **Document API** used to add searchable data; it is not a CAT operation.

```http
PUT /rest_api_lab/_doc/1?refresh=wait_for
{
  "title": "Tìm kiếm toàn văn bằng Elasticsearch",
  "topic": "search",
  "published_at": "2026-11-29"
}

PUT /rest_api_lab/_doc/2?refresh=wait_for
{
  "title": "Tổng hợp dữ liệu bằng aggregation",
  "topic": "analytics",
  "published_at": "2026-11-28"
}
```

`refresh=wait_for` waits for a refresh so changes become searchable before the next step. In continuous ingestion systems, balance throughput/latency rather than forcing refresh on every request; this example prioritizes lab observability.

### Step 3 — Search API: Find Documents with Query DSL

```http
GET /rest_api_lab/_search
{
  "query": {
    "match": {
      "title": "tìm kiếm"
    }
  },
  "track_total_hits": true,
  "_source": [
    "title",
    "topic",
    "published_at"
  ]
}
```

**Expected:** document `_id=1` matches the query “tìm kiếm”; `hits.hits` includes the document, `_score`, and `_source`. Exact scores depend on analyzers and version and should not be hardcoded in tests.

Compute a topic aggregation across both documents in the index:

```http
GET /rest_api_lab/_search
{
  "size": 0,
  "query": {
    "match_all": {}
  },
  "aggs": {
    "by_topic": {
      "terms": {
        "field": "topic",
        "size": 10
      }
    }
  }
}
```

**Expected:** `aggregations.by_topic.buckets` has two buckets, `search` and `analytics`, each with `doc_count=1`; `size: 0` requests no hits in the response while still computing the aggregation.

Verify document count:

```http
GET /rest_api_lab/_count
```

**Expected:** `count=2` (without a query, `_count` defaults to counting all documents using `match_all`).

### Step 4 — CAT API: Quick Inspection of the Same Index

```http
GET /_cat/indices/rest_api_lab?v=true&h=health,status,index,pri,rep,docs.count,store.size
GET /_cat/shards/rest_api_lab?v=true
GET /_cat/health?v=true
```

**Expected:** the `rest_api_lab` row shows `pri=1`, `rep=0`, `docs.count` aligned with indexed documents (2 after refresh in this example without `nested`), along with health status and index storage size. On a healthy single-node lab without pending replicas, index-level health can be green. **Cluster-wide** health may still be yellow/red due to **other indices**; do not infer cluster health solely from the sample index.

Inspect equivalent JSON APIs for their proper purposes:

```http
GET /_cluster/health/rest_api_lab
GET /rest_api_lab/_stats?filter_path=indices.*.primaries.docs.count,indices.*.total.store.size_in_bytes
```

Comparing what each result tells you:

| Question | Chosen API | Reason |
|---|---|---|
| Does the cluster/index have unassigned shards? | `/_cluster/health` (JSON) or `/_cat/shards` (human) | Inspects operational allocation state |
| What mapping does the index have for writing queries? | `/{index}/_mapping` | Returns exact JSON field structure |
| Find articles containing a phrase and fetch titles? | `/{index}/_search` | Query DSL, hits, scores, and `_source` |
| How many articles belong to topic `search`? | `/{index}/_count` with `term` query | Counts by business rule |
| Want to quickly scan the list of indices? | `/_cat/indices` | CAT for human operators |
| Want to periodically collect storage size in code? | `/{index}/_stats` | JSON API with numeric fields |

### Step 5 — Clean Up Lab Environment (Optional)

When sample data is no longer needed, in a lab environment only:

```http
DELETE /rest_api_lab
```

This is a **destructive index management API**; never run delete commands on production resources or shared indices.

## 6. Choosing the Right API in Real-World Scenarios

### Scenario A — Spring Boot Product Displaying Search Results

Requirement: users enter keywords, filter by topic, and view a list of articles and result counts. The backend should use `/{index}/_search` with `match`, `term`, `from/size` or `search_after` as appropriate, and `_count` when only counts are needed. CAT indices **do not** return document content by query and cannot replace the Search API.

### Scenario B — SRE Receives a Yellow Cluster Alert

Requirement: identify which resource has unassigned replicas. Start with `/_cluster/health` for the overall picture, then `/_cat/indices?v=true` and `/_cat/shards?v=true` for a quick scan; use `/_cluster/allocation/explain` if allocation causes are needed. Automated alerting tools should rely on JSON from `/_cluster/health` and appropriate statistics APIs for reliable parsing and data contracts.

### Scenario C — Application Needs a Document Count Report by Topic

Requirement: count articles per `topic`. Use `_search` with a `terms` aggregation for multiple groups or `_count` with a query for a single group. `_cat/indices.docs.count` is a Lucene statistic, not a filtered query result. For indices using `nested` or `semantic_text`, discrepancies are even more pronounced.

### Scenario D — Preparing Mapping Migration and Backup

Requirement: inspect mappings and take a snapshot before changing data. Use JSON management APIs such as `/{index}/_mapping`, `/_snapshot`, and the index aliases API to switch traffic from old to new indices. Never rely on CAT tables to verify full mappings, repository setup, snapshot completion status, or required privileges.

## 7. Common Parameters and Best Practices for Calling REST APIs

### 7.1. Limiting Response Data

```http
GET /_cluster/health?pretty=true
GET /_nodes/stats?filter_path=nodes.*.jvm.mem.heap_used_percent
GET /rest_api_lab/_search?filter_path=took,hits.total,hits.hits._id,hits.hits._score
```

- `pretty=true` makes JSON readable while debugging; avoid enabling it continuously in applications because it increases payload size.
- `filter_path` filters fields **returned** by the REST API, useful for reducing network payload; it does not turn an expensive query into a cheap one or change internal search work.
- `human=false` (often the default on JSON stats APIs) favors machine-readable numeric fields/units where available; monitoring pipelines should consume `*_in_bytes`, `*_in_millis`, etc. when offered.
- `_source` or `_source_includes`/`_source_excludes` in search retrieves only needed document fields, avoiding unnecessary data transfer.

### 7.2. Calling via `curl` Over HTTPS

Against a self-managed cluster with TLS enabled and a valid API key, e.g., in a Bash-style terminal:

```bash
# Set ES_CA_CERT to the CA certificate path and ES_API_KEY to your lab API key.
curl --cacert "$ES_CA_CERT" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  "https://localhost:9200/_cluster/health?pretty=true"

curl --cacert "$ES_CA_CERT" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  -X POST "https://localhost:9200/rest_api_lab/_search" \
  -d '{"query":{"match":{"title":"tìm kiếm"}}}'

curl --cacert "$ES_CA_CERT" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  "https://localhost:9200/_cat/indices/rest_api_lab?v=true"
```

Both `GET` and `POST` are supported for `_search`; in applications, `POST` is usually more convenient with a JSON body. Never disable TLS verification with `-k` or embed API keys in source code. Production systems should store secrets in a secret manager/environment config and grant only required privileges.

### 7.3. Notes on API Security and Permissions

These API groups require **different privileges** per endpoint:

| Purpose | Reference privilege | Key point |
|---|---|---|
| Query documents | Index privilege `read` on target index/alias | Usually sufficient for `_search` and `_count` |
| View cluster health | Cluster privilege `monitor` (or broader as permitted by the API) | Users allowed to read documents cannot necessarily view cluster health |
| Create index | Index privilege `create_index` or `manage` depending on API | Separate administrative accounts/lifecycles from search backends |
| View CAT indices | Monitoring privileges at cluster/index scope per endpoint docs | CAT does not bypass authorization |
| Modify mappings/settings or delete index | Corresponding index management privileges | Restrict to trusted operator accounts or pipelines |

**Do not infer privileges from the HTTP verb alone.** A `GET` request may require `monitor` or `read`, while a `PUT` request may require `manage`. CAT APIs are not a “backdoor” to access system metadata without privileges.

In the Java API Client, management paths are typically invoked via sub-clients like `client.cluster()` and `client.indices()`; business queries go through `client.search(...)`; document writes use `client.index(...)` or bulk helpers. Spring Data Elasticsearch exposes query and index operations via `ElasticsearchOperations` / `IndexOperations` depending on version. For automated reporting tools, avoid writing string parsers for `/_cat/*` responses.

Illustrative flow in the Java API Client (omitting client initialization, TLS/API key configuration, and `Article` definition):

```java
// Search API: for applications retrieving document results.
SearchResponse<Article> response = client.search(s -> s
        .index("rest_api_lab")
        .query(q -> q.match(m -> m
                .field("title")
                .query("tìm kiếm"))),
    Article.class);

// Read response.hits().hits() and return _source to the user.
// Index/cluster management operations go through their respective sub-clients,
// using higher-privilege credentials only when strictly necessary.
```

This snippet illustrates API orientation, not a standalone Java program. In actual implementation, check dependencies and methods against your exact Elasticsearch Java API Client/Spring Data version.

## 8. Diagnosing Common Errors

| Symptom | Interpretation | Next check |
|---|---|---|
| HTTP `400` | Invalid request/JSON/DSL or unsupported parameter | Read `error.type` and `error.reason`; check API docs for your exact version |
| HTTP `401` | Missing or invalid authentication credentials | Check API key/token, TLS, headers |
| HTTP `403` | Authenticated, but lacks permissions for action/index | Check roles and index/cluster privileges |
| HTTP `404` | Index, resource, or route missing/unsupported | Verify index name, URL, deployment type, and version |
| HTTP `409` | Action/version conflict on concurrency-controlled APIs | Read error cause; handle conflict properly instead of blind retries |
| HTTP `429` | System rejected/throttled due to load or resource pressure | Inspect node stats, request size; retry with backoff if allowed |
| JSON health is `yellow` or `red` with HTTP 200 | Health API succeeded, cluster state still needs attention | `/_cluster/health`, `/_cat/shards`, `/_cluster/allocation/explain` |
| `_search` returns HTTP 200 but `_shards.failed > 0` | Shard failure occurred during search | Check `_shards.failures` and partial-results policy |
| CAT shows `docs.count` higher than `_count` | Lucene doc count differs from logical Elasticsearch doc count, possibly due to `nested` | Use `_count` for business logic; inspect mapping |
| CAT API unavailable on Serverless | Management/observability API set differs from self-managed | Consult the Serverless-specific API reference |

In system integrations, always verify **HTTP status**, **JSON structure**, and **business/operational state** separately. Likewise, do not treat `"acknowledged": true` as “data is ready for search” if refresh or shard allocation steps still remain.

## 9. Misconceptions to Avoid

1. **“Any API works for applications if it has `format=json`.”** False for CAT: Elastic intends CAT for human reading; structured JSON APIs are much better suited for integrations.
2. **“Management APIs always mutate data.”** Incorrect: `/_cluster/health`, `/{index}/_mapping`, and `/{index}/_stats` are read-only management APIs.
3. **“Every `GET` REST API is a search API.”** False: `GET /_cat/nodes`, `GET /_cluster/health`, and `GET /{index}/_search` serve completely different purposes.
4. **“CAT indices accurately counts business records.”** Not necessarily; `docs.count` can also include internal nested Lucene docs.
5. **“A green cluster means every query is fast and accurate.”** Incorrect: green reflects shard allocation status, not analyzer quality, relevance, mappings, or query performance.
6. **“Having search permission means I can alter mappings/indices.”** False: `read` and management privileges are distinct.
7. **“The Search API is how documents are written.”** False: index/write/bulk APIs handle indexing; search/query APIs handle reading and analytics.

## 10. Self-Check Questions

1. **An application needs to return 20 documents with `topic=java`, sorted by relevance.** Which API should you pick?  
   Hint: `/{index}/_search` with Query DSL, `size:20`, and proper mapping.
2. **You need to check whether the cluster is missing replicas and display status automatically on a dashboard.** Which API should you pick?  
   Hint: `/_cluster/health` (JSON), plus shard-level metrics if needed.
3. **You want to quickly list index names, health, and shard counts in Dev Tools.** Which API should you pick?  
   Hint: `/_cat/indices?v=true&h=index,health,pri,rep`.
4. **Reporting article counts by category.** Why not use `/_cat/indices.docs.count`?  
   Hint: use `_search` + `terms` aggregation to aggregate by business criteria, since CAT reports low-level per-index Lucene metrics.
5. **You need to verify whether `title` is mapped as `text` or `keyword`.** Which API should you pick?  
   Hint: `GET /{index}/_mapping`.

## 11. Official References

- [Elasticsearch REST APIs — catalog and groupings](https://www.elastic.co/docs/reference/elasticsearch/rest-apis).
- [CAT APIs — purpose and endpoint list](https://www.elastic.co/docs/api/elasticsearch/group/endpoint-cat).
- [CAT indices API — meaning of `docs.count` and permissions](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cat-indices).
- [Cluster APIs](https://www.elastic.co/docs/api/elasticsearch/group/endpoint-cluster) and [Cluster health API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-health).
- [Search API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-search) and [Count API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-count).
- [Create index API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-create).
- [Elasticsearch REST API common options — pretty, filter_path, human](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/common-options).
- [Elasticsearch API conventions — HTTP, content type, headers](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/api-conventions).
- [Elasticsearch security privileges](https://www.elastic.co/docs/reference/elasticsearch/security-privileges).
- [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java) and [Spring Data Elasticsearch Reference](https://docs.spring.io/spring-data/elasticsearch/reference/).

When consulting docs, match the exact **major/minor version** of your server and check the separate endpoint catalog if your cluster runs on **Elastic Cloud Serverless**.
