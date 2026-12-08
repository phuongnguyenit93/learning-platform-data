# The two query and fetch phases in distributed search

## 1. Why must an Elasticsearch query work across multiple shards?

In an e-commerce application, a user types **"wireless headphones"** and expects the top 10 most relevant products. However, product data may be partitioned across multiple *primary shards*, and each shard may have one or more *replicas*. Elasticsearch cannot assume all documents reside in a single Lucene index.

Elasticsearch solves distributed search by having a **coordinating node** coordinate across shards, collect local results, and return a unified list. For common search types, execution is described in terms of **two logical phases: the query phase and the fetch phase**.

- **Query phase:** find documents matching the conditions, compute scores or sort keys, pick the top hits on each shard, and merge into a global ranking.
- **Fetch phase:** based on the selected hit list, retrieve the contents of the documents to return, process components like `_source`, stored fields, and highlights, and assemble the response.

These two phases allow the system to transfer only **lightweight ranking metadata** from many shards in the first step; document payloads are typically retrieved only for the final winning hits. This is foundational for scaling full-text search, Query DSL, relevance scoring, and hybrid search in distributed systems.

This lesson belongs to the **Distributed Architecture** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module. Its concepts apply directly when designing queries, reading results from REST APIs or Java/Spring Data Elasticsearch, optimizing shards and pagination, and diagnosing slow queries. Security, snapshot/restore, and vector search are mentioned only where relevant to the search flow.

### Learning objectives

After this lesson, you will be able to:

1. Describe the path of a `_search` request across the coordinating node and shards.
2. Distinguish hit metadata in the query phase from document contents in the fetch phase.
3. Explain how Elasticsearch selects local Top-K on each shard and merges into global results.
4. Recognize the effects of shard-local scoring, `dfs_query_then_fetch`, aggregations, pagination, and partial shard failures.
5. Measure and optimize query/fetch costs based on observed symptoms.

## 2. Components involved in a search request

An **index** is partitioned into **primary shards**. Each shard is a Lucene index containing inverted indices, segments, and search data structures. A **replica shard** is a copy of a primary shard that can serve read requests and improve availability. Copies of the same shard form a *shard group*.

When a client calls `GET /products/_search`, the receiving node acts as the **coordinating node** for that request. It determines the target shard set, dispatches tasks to the relevant shards, combines results, and returns JSON to the client. The coordinating node may be a dedicated coordinating node or any node capable of accepting requests.

Example of an index with 3 primary shards and one replica per shard:

```text
                     HTTP /_search
                          |
                          v
                    [Client node]
                   Coordinating node
                          |
            +-------------+-------------+
            |             |             |
            v             v             v
      Shard group 0   Shard group 1   Shard group 2
      P0      R0      P1      R1      P2      R2
       \      /        \      /        \      /
        pick 1          pick 1          pick 1
         copy            copy            copy
            |             |             |
            +------+------+-------------+
                   Query results
                          |
               Merge / pick global Top-K
                          |
                 Fetch from shards with hits
                          |
                    JSON response
```

**A normal search request picks one available copy of each shard to query**, either a primary or a replica; it does not send the query to both the primary and all replicas simultaneously and double-count results. Copy selection is influenced by query distribution, availability, adaptive replica selection, and parameters such as `preference`. It does not mean primaries are exclusively for writes while replicas are exclusively for reads.

When searching across multiple indices or via an alias, the target shard set is the union of relevant shards. Routing, shard pre-filtering, and internal optimizations can reduce how many shards actually run the search work.

### Distinguishing two types of "ID"

During the query phase, Lucene uses an **internal doc ID** per shard/segment to identify hits. This doc ID is not the application's `_id` supplied at index time. Coordinated results must retain the **source shard and internal document reference** so the fetch phase retrieves the exact document. After fetch, the REST response normally displays `_index`, `_id`, `_score`, and `_source`.

Never persist Lucene doc IDs to retrieve documents later: they are internal details that can change when segments merge or searchers refresh. Business clients should rely on `_index`, `_id`, and stable business keys.

## 3. Overview of the two query and fetch phases

Suppose a query requests the top 5 most relevant products across 4 shards:

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Coordinating node
    participant S0 as Shard 0
    participant S1 as Shard 1
    participant S2 as Shard 2
    participant S3 as Shard 3
    C->>N: _search (query, size=5)
    par Query phase
        N->>S0: Run query, collect local Top-K
        N->>S1: Run query, collect local Top-K
        N->>S2: Run query, collect local Top-K
        N->>S3: Run query, collect local Top-K
    end
    S0-->>N: Hit refs, scores, sort values
    S1-->>N: Hit refs, scores, sort values
    S2-->>N: Hit refs, scores, sort values
    S3-->>N: Hit refs, scores, sort values
    Note over N: Merge and pick global Top-5
    par Fetch phase (shards with selected hits)
        N->>S0: Fetch selected hits
        N->>S2: Fetch selected hits
    end
    S0-->>N: Source/fields/highlight
    S2-->>N: Source/fields/highlight
    N-->>C: Globally ordered hits
```

The diagram shows a scenario where the global Top-5 happen to reside only on shard 0 and shard 2, so fetch does not necessarily run on every shard. In reality, fetch requests go to whichever shards hold the final selected hits.

The name **query then fetch** describes the default Search API strategy. Elasticsearch applies additional optimizations such as checking whether a shard can possibly match (*can-match/pre-filter*), incremental result reduction, rescoring, or extra phases for specialized search types. Therefore, **two phases represent the core logical model**, not a promise that every internal request involves strictly two network round trips.

## 4. Query phase: from search criteria to global Top-K

### 4.1. Coordinating node selects shards and dispatches requests

The client sends Query DSL, for example:

```http
GET /shop-products/_search
{
  "from": 0,
  "size": 10,
  "query": {
    "match": {
      "name": "wireless headphones"
    }
  }
}
```

The coordinating node resolves `shop-products` to target indices/aliases, identifies the shards to query, and picks an available copy for each shard. If routing criteria apply, the shard set may be narrowed.

### 4.2. Each shard executes the query on its local Lucene index

Each shard performs work corresponding to the Query DSL:

- Identifies documents matching keywords, filters, and Boolean clauses.
- Uses inverted indices or appropriate search structures to retrieve candidates; filtering/sorting can use doc values.
- Computes `_score` when relevance scoring is needed, or evaluates sort keys when sorting by price, creation date, priority, etc.
- Builds a **local top hits list** containing internal doc references, scores, and sort values.
- Collects local aggregation states if the request includes `aggs`; these will be reduced/merged afterward.

Each shard sees only data visible to its current searcher. If a document was just written and not yet refreshed, the query phase typically will not see it even though a Get API call by `_id` can already read it.

### 4.3. How many candidates does each shard return?

With `from` and `size` pagination, the coordinator needs enough hits to skip the first `from` results and return the next `size` hits. Consequently, each shard typically prepares **up to roughly `from + size` local top hits**. This is why deep pagination consumes heavy CPU and memory across shards.

For example, `from=2000`, `size=20` across 5 shards can require each shard to retain up to 2020 candidates before the coordinator selects the final 20 hits. Actual resource usage also depends on internal optimizations, sort fields, query structure, and data; do not treat this as an exact memory formula.

### 4.4. Coordinating node merges global results

Upon receiving the local Top-K lists, the coordinating node merges them by sort criteria. Default scored searches rank higher `_score` first; if the request specifies `sort`, that field ordering is applied.

At this point, the coordinator knows **which hits belong in the result page**, though full document contents may not have been loaded yet.

If no stable sort is specified and multiple hits tie on score, ordering across shards or copies can be unstable. When consistent pagination is required, use an explicit sort key with a unique tie-breaker, ideally combining Point in Time (PIT) with `search_after`.

## 5. Numerical example: three shards competing for Top-3

Suppose `size=3`, `from=0`, and shards computed similarity scores as shown below. **Scores are illustrative numbers**, not BM25 values from a real index.

| Shard | Candidate | `_score` | Local rank |
|---|---|---:|---:|
| Shard 0 | Product A | 8.0 | 1 |
| Shard 0 | Product B | 5.0 | 2 |
| Shard 1 | Product C | 9.2 | 1 |
| Shard 1 | Product D | 7.6 | 2 |
| Shard 2 | Product E | 8.8 | 1 |
| Shard 2 | Product F | 4.0 | 2 |

The query phase unfolds as follows:

1. Each shard runs the same search criteria and ranks its own candidates.
2. Shard 0 returns A/B, shard 1 returns C/D, and shard 2 returns E/F along with scores and hit references.
3. The coordinator merges them into **C (9.2), E (8.8), A (8.0), D (7.6), B (5.0), F (4.0)**.
4. With `size=3`, only **C, E, and A** are selected as the global Top-3.
5. The fetch phase only needs to load contents for C from shard 1, E from shard 2, and A from shard 0.

Diagram:

```text
Shard 0: [A:8.0] [B:5.0] ---\
Shard 1: [C:9.2] [D:7.6] ----+--> COORDINATOR
Shard 2: [E:8.8] [F:4.0] ---/      Merge & keep Top-3
                                        |
                                        v
                                 C:9.2 E:8.8 A:8.0
                                        |
                         +--------------+--------------+
                         |              |              |
                      Fetch C        Fetch E        Fetch A
                         |              |              |
                         +--------------+--------------+
                                        |
                                  Return 3 hits
```

**Key point:** the coordinator **does not need to load `_source` for all six candidates** just to compare scores. Still, it must collect enough ranking metadata from the shards to pick the final three hits.

If `sort: [{"price":"asc"}]` is used instead of sorting by `_score`, the coordinator merges based on price and sort values rather than the score table above.

## 6. Fetch phase: retrieving contents of selected hits

The fetch phase starts once the coordinator has the winning hit list. It groups hit references by shard and sends data retrieval requests to those shards. Each shard returns contents for its specified hits, after which the coordinator restores the selected global order and builds `hits.hits` in the response.

Depending on the request, fetch may include:

| Component | Example | Impact |
|---|---|---|
| `_source` | Original product JSON | Returns business fields for UI/API; can cost I/O and bandwidth if documents are large. |
| `stored_fields` | Fields explicitly configured as stored | Works as intended only if mapping defines appropriate stored fields. |
| `docvalue_fields` | Prices or timestamps retrieved via doc values | Can avoid loading full `_source` for certain field-reading use cases. |
| Highlight | Highlighting "headphones" in name/description | May require re-analyzing text and consume significant CPU. |
| `script_fields` / runtime fields | Values computed from data | Can add per-fetched-hit computation cost. |
| `inner_hits` | Related nested or parent/child items | Can make fetch more complex and resource-intensive. |

A single hit typically looks like:

```json
{
  "_index": "shop-products-v1",
  "_id": "sku-1001",
  "_score": 8.0,
  "_source": {
    "sku": "sku-1001",
    "name": "Wireless headphones",
    "price": 1290000
  }
}
```

In the example above, `_score=8.0` is purely illustrative. In real execution, scores depend on index contents, analyzers, term statistics, and scoring configuration.

### What if document contents are not needed?

A request can use `"_source": false` when only hit metadata is needed, or select specific fields with `_source` filtering. Filtering fields shrinks response payload size; however, **source filtering does not necessarily avoid reading and parsing the entire `_source` from storage**. If strict I/O optimization is required, evaluate mappings, doc values, stored fields, and real profiling.

With `"size": 0`, the request returns no hits in `hits.hits`, so no `_source` needs to be fetched for hits. This is a common pattern for dashboards needing only aggregations.

## 7. Hands-on REST API: observing query, fetch, and result ordering

Examples use Kibana Dev Tools or a REST client on a test cluster. To observe multiple shards even on a single-node learning machine, create an index with 3 primary shards and 0 replicas. In production, choose primary and replica counts based on data volume, performance, and availability requirements; do not copy this lab configuration into production.

### Step 1 — Create a three-shard index

```http
PUT /shop-products-query-fetch-lab
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" }
    }
  }
}
```

### Step 2 — Ingest documents with Bulk

```http
POST /shop-products-query-fetch-lab/_bulk?refresh=wait_for
{"index":{"_id":"sku-1001"}}
{"sku":"sku-1001","name":"Noise cancelling wireless headphones","category":"headphone","price":1290000}
{"index":{"_id":"sku-1002"}}
{"sku":"sku-1002","name":"Sports Bluetooth headphones","category":"headphone","price":590000}
{"index":{"_id":"sku-1003"}}
{"sku":"sku-1003","name":"Wired headphones for computers","category":"headphone","price":190000}
{"index":{"_id":"sku-1004"}}
{"sku":"sku-1004","name":"Wireless Bluetooth speaker","category":"speaker","price":850000}
{"index":{"_id":"sku-1005"}}
{"sku":"sku-1005","name":"Headphones carrying case","category":"accessory","price":120000}
```

The Bulk API takes **NDJSON**: each action line and document line is a standalone JSON object, not wrapped in a JSON array. Actual request bodies must end with a newline character. Check `errors` and `items` in the response to confirm every operation succeeded.

### Step 3 — Inspect which nodes hold the shards

```http
GET /_cat/shards/shop-products-query-fetch-lab?v

GET /shop-products-query-fetch-lab/_search_shards
```

`_cat/shards` shows the allocation layout; `_search_shards` shows which shards a search targets. On a single-node cluster, all three primary shards sit on that same node; they remain three independent Lucene indices, though the example does not incur inter-node network cost like a multi-node production cluster.

### Step 4 — Run a Top-3 query

```http
GET /shop-products-query-fetch-lab/_search?search_type=query_then_fetch
{
  "from": 0,
  "size": 3,
  "track_total_hits": true,
  "_source": ["sku", "name", "price"],
  "query": {
    "match": {
      "name": "headphones"
    }
  },
  "sort": [
    { "_score": "desc" },
    { "sku": "asc" }
  ],
  "highlight": {
    "fields": {
      "name": {}
    }
  }
}
```

Observe `hits.hits` and record:

1. `_index`, `_id`, `_score`, and `sort` of each hit.
2. `_source` and `highlight` returned for the hits on the result page.
3. `hits.total.value` shows total matching documents when `track_total_hits=true`, while the number of entries in `hits.hits` is capped by `size=3`.
4. `_shards.total`, `_shards.successful`, and `_shards.failed` to verify whether the request completed across target shards.

Do not hardcode expectations for exact ordering or score values in the example: data is distributed by routing and BM25 scores depend on term statistics, analyzers, and sorting.

### Step 5 — Query without fetching documents

```http
GET /shop-products-query-fetch-lab/_search
{
  "size": 0,
  "query": {
    "match": {
      "name": "headphones"
    }
  },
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

The request still searches shards and computes aggregations, yet `hits.hits` contains no documents because `size=0`. This separates **query/reduce** from fetching hit payloads.

## 8. Local scoring and the DFS query then fetch variant

### 8.1. Why can the same query be scored differently across shards?

Elasticsearch's standard scoring model is BM25. Part of the term/document frequency statistics is computed from the searched data. Under the default **`query_then_fetch`** strategy, scoring statistics are primarily shard-local. If data is heavily skewed across shards, local IDF values can differ, making cross-shard scores not strictly equivalent to those computed over a single unified index.

For example, shard A has very few documents containing "elasticsearch", while nearly every document on shard B contains that term. The same term occurrence can contribute different score weights due to per-shard term frequencies. This effect is usually more noticeable on very small datasets or unevenly distributed shards.

### 8.2. What does `dfs_query_then_fetch` do?

Elasticsearch supports `search_type=dfs_query_then_fetch` to perform a **distributed frequency search (DFS)** pre-phase that gathers relevant term/document statistics across shards before the query phase ranks hits. This makes scoring rely on more global statistics.

```http
GET /shop-products-query-fetch-lab/_search?search_type=dfs_query_then_fetch
{
  "size": 3,
  "query": {
    "match": {
      "name": "headphones"
    }
  }
}
```

| Characteristic | `query_then_fetch` | `dfs_query_then_fetch` |
|---|---|---|
| Status | Default for common searches | Used only when explicitly requested |
| Statistics for scoring | Primarily taken per shard | Gathers DFS stats across participating shards |
| Network/latency cost | Usually lower | Extra work / round trip before main query |
| When to consider | Most application queries | Small datasets, skewed shards, and cross-shard scoring consistency matters |

DFS does not guarantee documents are "always ranked correctly" in a business sense. It does not fix wrong analyzers, poor mappings, flawed ranking signals, shard failures, or inconsistencies from writes awaiting refresh. Normally, start with `query_then_fetch` and only test DFS when there is evidence of cross-shard scoring skew.

### 8.3. Queries sorted by fields do not necessarily need scores

If a request sorts by `created_at`, `price`, or a `keyword` field, Elasticsearch can optimize execution differently than queries ranked by `_score`. Avoid enabling `track_scores` unconditionally when scores are not needed: computing scores can incur extra overhead.

This also explains why stable pagination needs explicit sort fields, especially when multiple documents share identical scores.

## 9. Where do aggregations run in the distributed model?

Not everything produced during the query phase is Top-K documents. When a request includes `aggs`, each shard also collects local values, buckets, or statistics and returns intermediate aggregation structures. The coordinating node combines them to form the global aggregation.

Example request:

```http
GET /shop-products-query-fetch-lab/_search
{
  "size": 0,
  "aggs": {
    "count_by_category": {
      "terms": {
        "field": "category",
        "size": 5
      }
    },
    "average_price": {
      "avg": {
        "field": "price"
      }
    }
  }
}
```

Conceptually:

```text
Shard 0 -> bucket counts, sum/count for avg ---\
Shard 1 -> bucket counts, sum/count for avg ----> Coordinator
Shard 2 -> bucket counts, sum/count for avg ---/       |
                                                       v
                                                  Reduce aggs
                                                       |
                                           buckets + average_price
```

**Aggregations do not depend on fetching `_source` for individual hits.** Hence `size=0` fits dashboards well. Still, some aggregations like `terms` may select local top buckets before reducing; default results can be approximate when many buckets are distributed across shards. `cardinality` also uses an approximate algorithm. Never assume that merging guarantees every aggregation is exact.

When a request includes both hits and aggregations, both are handled within one search request but involve distinct work: **top hits require fetch**, while aggregations primarily collect on shards and reduce at the coordinator.

## 10. How deep pagination makes the query phase expensive

### 10.1. Larger `from + size` forces each shard to keep more candidates

Example:

```http
GET /shop-products-query-fetch-lab/_search
{
  "from": 9000,
  "size": 20,
  "query": {
    "match_all": {}
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

This request is valid while the result window stays within index limits, yet with three shards, each shard may have to retain up to 9020 local hits so the coordinator can return just the final 20 hits. That is why **query/merge** becomes resource-heavy even though the final **fetch** retrieves only 20 documents.

By default, Elasticsearch sets `index.max_result_window=10000`. Consequently, `from=10000`, `size=20` is typically rejected unless the setting is raised. Raising this limit does not fix the underlying resource cost.

### 10.2. `search_after` and Point in Time (PIT)

To paginate deeply through large result sets, use `search_after` with the sort values of the last hit from the previous page. Pair it with **PIT** to freeze a search view during pagination, preventing refreshes from shifting results between pages.

Example opening a PIT:

```http
POST /shop-products-query-fetch-lab/_pit?keep_alive=1m
```

Suppose the API returns a PIT `id`. Use that ID to fetch the first page:

```http
POST /_search
{
  "size": 2,
  "pit": {
    "id": "<PIT_ID_FROM_RESPONSE>",
    "keep_alive": "1m"
  },
  "query": {
    "match_all": {}
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

With PIT, Elasticsearch automatically supplies the `_shard_doc` tie-breaker for deterministic scrolling. On the next page, add `"search_after": [...]` using the **exact `sort` array from the previous page's last hit**, and continue passing the latest PIT ID if updated in the response. Do not guess `_shard_doc` values or sort directly on `_id` without mapping support.

PIT maintains a consistent search view at the cost of retaining segments/resources; pick a sufficient `keep_alive`, manage its lifecycle, and close the PIT when done. PIT does not automatically include documents written after the PIT was opened.

### 10.3. When should you avoid paginating tens of thousands of hits?

For end-user search UIs, usually only the first few pages are needed. If the goal is exporting all data, use a workload-appropriate traversal with controlled `size`, PIT + `search_after`, or a dedicated batch process. Avoid conflating "exporting every document" with "deep relevance ranking across millions of results."

## 11. NRT state, shard failures, and response consistency

### 11.1. Two phases do not turn multiple shards into one transaction

Each shard has its own searcher and refresh cycle. When the coordinator dispatches a query across shards, they may reflect slightly different visibility points. Query then fetch retrieves and merges results; it **does not create an index-wide transactional snapshot** or guarantee changes across shards become visible simultaneously.

For example, a new order lands on shard 0 while a payment history update lands on shard 2. If one change has refreshed and the other has not, search can observe a mixed state across shards. PIT stabilizes the read view across a sequence of paginated requests, but is not an ACID transaction from a source database.

### 11.2. Always inspect `_shards` and `timed_out`

A search response typically looks like:

```json
{
  "took": 17,
  "timed_out": false,
  "_shards": {
    "total": 3,
    "successful": 3,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": {
      "value": 5,
      "relation": "eq"
    },
    "hits": []
  }
}
```

This is a condensed JSON illustration for a `size=0` request matching 5 documents, not a fixed lab output.

- `_shards.total`: number of shards within the request's processing scope.
- `_shards.successful`, `failed`, `skipped`: shard-level execution outcomes.
- `timed_out`: whether the request exceeded the specified timeout.
- `took`: server-side time reported by Elasticsearch for executing the search; differs from end-to-end client latency over the network.
- `hits.total.relation`: can be `eq` or `gte` depending on how total hits are tracked, especially above the default exact-counting threshold.

Depending on configuration and request settings, Elasticsearch may return **partial** results when some shards fail. For tasks requiring all shards, consider `allow_partial_search_results=false` and handle errors explicitly rather than accepting incomplete data.

```http
GET /shop-products-query-fetch-lab/_search?allow_partial_search_results=false
{
  "size": 10,
  "query": {
    "match_all": {}
  }
}
```

Even when all shards succeed, results remain subject to NRT visibility and can shift across refreshes; never treat `failed=0` as a guarantee of "latest transactional state" from another system.

## 12. Factors that slow down the query phase and fetch phase

| Symptom | Commonly involved phase | Causes to investigate |
|---|---|---|
| Complex full-text or heavily filtered query takes a long time | Query | Analyzer/Query DSL, matching doc count, Boolean complexity, scripts, overloaded shards. |
| Large `from`, small `size`, yet query is still slow | Query + merge | Each shard keeps `from+size` candidates; coordinator merges many items. |
| Many-bucket aggregation is slow even with `size=0` | Query + reduce | High cardinality, large buckets, shard count, memory/circuit breaker limits. |
| Returning IDs only is fast, fetching full docs is slow | Fetch | Large `_source`, storage I/O, decompression, hit count, network payload transfer. |
| Enabling highlight sharply increases latency | Fetch | Analyzing/highlighting long text, many fields, or nested hits. |
| Searching across many small indices/shards is slow | Coordination + query | High fan-out, per-shard overhead, too many small shards. |
| High CPU and heap on coordinating node | Merge/reduce + fetch assembly | Deep pagination, large aggregations, large hits/responses, high search concurrency. |
| Same query latency fluctuates across replicas | Shard execution | Node load, caches, segments, replica selection, network, GC. |

To diagnose systematically, start by comparing a few targeted requests:

1. `size=0` with the same query to estimate matching/aggregation cost without returning hits.
2. `size=10, "_source":false` to roughly isolate payload transfer and source loading.
3. `size=10` with actual `_source` and highlighting to observe added fetch cost.
4. `from=0` vs. large `from` to identify deep pagination overhead.

**This is strictly a behavioral isolation heuristic**, as Elasticsearch optimizes differently when `size`, fields, and caches change. Never subtract two request durations and assume the difference equals exact "fetch time."

### Search Profile API

Add `"profile": true` to a request to see a per-shard breakdown of query execution:

```http
GET /shop-products-query-fetch-lab/_search
{
  "profile": true,
  "size": 3,
  "query": {
    "match": {
      "name": "headphones"
    }
  }
}
```

The Profile API is great for spotting expensive query/aggregation components, though **it does not measure every source of latency from client, queue, network, coordination, and fetch**. Combine it with search slow logs, node stats, heap/CPU/I/O metrics, dashboards, and application-side latency tracking. Profiling adds overhead, so enable it selectively during diagnostics.

### Optimizations that usually beat blind scaling

- **Reduce fan-out:** target specific indices/aliases, leverage routing when data is designed for it, avoid wildcards scanning the entire cluster.
- **Cut query cost:** use `filter` for non-scoring conditions, pick appropriate `keyword`/`date`/numeric mappings, cap aggregation bucket counts, and avoid expensive scripts when better index modeling works.
- **Cut sort/merge cost:** replace deep pagination with PIT + `search_after`; keep `size` modest; sort on fields with doc values and stable tie-breakers.
- **Cut fetch cost:** omit unused fields, avoid heavy highlighting across many hits, watch `_source` size, limit inner hits.
- **Manage shards:** balance shard size and count; too many tiny shards raise coordination overhead, while oversized shards create single-shard bottlenecks.
- **Measure real load:** monitor p95/p99, shards scanned, sort fields, response size, and client-side latency instead of looking solely at a single `took` value.

## 13. REST and Java integration: understanding what happens on the server

In the Java API Client, developers send a single `search` request; splitting and merging query/fetch happens server-side in Elasticsearch:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;

// client is a configured ElasticsearchClient.
// Product is a domain class/record mapped to _source.
SearchResponse<Product> response = client.search(s -> s
        .index("shop-products-query-fetch-lab")
        .size(10)
        .query(q -> q.match(m -> m
                .field("name")
                .query("headphones"))),
    Product.class
);

for (Hit<Product> hit : response.hits().hits()) {
    System.out.println(
        hit.index() + "/" + hit.id() + " score=" + hit.score()
    );
    Product product = hit.source();
    // Display product to the user, if _source is returned.
}
```

The distinction between `_id` and `_source` remains on the client: `hit.id()` is metadata, whereas `hit.source()` is the domain object deserialized from fetched content. The Java API Client does not require the application to send query/fetch calls to individual shards.

With Spring Data Elasticsearch, repositories or `ElasticsearchOperations` likewise construct search requests to the cluster. Mappings and Query DSL dictate the query contents, while Elasticsearch still coordinates the two phases server-side. When investigating slow queries, inspect both the generated DSL request and cluster metrics.

### Cases that do not fit a "simple two-phase" model

- **`dfs_query_then_fetch`:** adds a pre-query step to collect term statistics.
- **Aggregations with `size=0`:** performs collect/reduce with essentially no hit fetching.
- **kNN/vector search:** retrieval may involve candidate selection, rescoring, and dedicated handling for approximate/exact search; exact execution varies by API/version, though fetching data only for final hits still applies conceptually.
- **Cross-cluster search:** coordination spans multiple clusters, increasing network sensitivity and round-trip minimization strategies.
- **PIT, async search, rescore, collapse/inner hits:** introduce state or extra stages beyond the basic diagram.

Therefore, use the query/fetch model to **understand data flow and cost centers**, while checking version-specific API docs when analyzing specialized cases.

## 14. Scenario exercises

A product search service has 8 primary shards and 1 replica per shard. The engineering team runs into these issues:

1. **Page 1 is fast, page 500 is slow:** with `from=9980`, `size=20`, explain why the query phase is very expensive even though fetch only retrieves 20 products. Propose PIT + `search_after`.
2. **Enabling highlight increases latency:** describe the work added during the fetch phase. Suggest reducing highlighted fields and limiting hit count.
3. **When searching "headphones", scores across shards appear uneven:** explain BM25 with local statistics and when to benchmark `dfs_query_then_fetch`.
4. **Aggregation dashboard is slow despite `size=0`:** point out why skipping document fetch does not eliminate query/reduce aggregation cost.
5. **Search returns incomplete data without an HTTP error:** show how to read `_shards.failed`, `timed_out`, handle partial search, and distinguish it from unrefreshed writes.
6. **"With two replicas, results are doubled":** is this claim accurate? Explain why search picks one copy per shard group rather than summing hits from primary and replicas.

### Self-check questions

1. What information does the query phase return so the coordinator can merge global Top-K? Why is transferring full `_source` unnecessary yet?
2. When `size=10` and there are 50 shards, must 500 documents be fetched? Distinguish candidates evaluated from final hits.
3. Why might `_search` miss a newly written document even though the Get API already sees it?
4. Does `_score` across two shards always use index-wide statistics? What does DFS change and at what trade-off?
5. What is the difference between `hits.total.value` and the length of `hits.hits`?
6. When should `allow_partial_search_results=false` be used? Does this setting guarantee a cross-shard snapshot?
7. Why does deep pagination burden both the coordinating node and shards even when the final response has few documents?
8. With `size=0` and an aggregation, what work must the system still perform?

## 15. Key takeaways

| Stage | Core question | Primary output |
|---|---|---|
| Shard selection | Which shards and copies must the search run on? | Target shard/copy list. |
| Query phase | Which documents match, and what are their scores/sort keys? | Candidates and local ranking metadata. |
| Coordinator merge | Which hits actually belong to the global result page? | Winning hit references in global order. |
| Fetch phase | What content must be returned for those hits? | `_source`, fields, highlights, and hit metadata. |
| Reduce aggregations | How are local statistics/buckets combined? | Global aggregations with each type's accuracy traits. |

**Conclusion:** Elasticsearch scales search by executing query work close to the data on each shard, **merging ranked results at the coordinating node**, and then **fetching contents only for selected hits**. Understanding these two phases explains why shard counts, deep pagination, scoring, aggregations, highlighting, source loading, and shard failures affect latency and response completeness differently. This forms the foundation for using Query DSL, tuning search performance, and integrating Elasticsearch effectively in Java/Spring Boot.
