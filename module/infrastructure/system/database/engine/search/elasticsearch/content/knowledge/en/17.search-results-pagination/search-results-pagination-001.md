# Reading hits, total, _score, took, and failed shard information

An Elasticsearch search request does not just return a list of documents. The response also tells you **how many results matched**, how each hit is ranked, how long Elasticsearch took to process the request, and whether all shards completed the query. If an application only reads `hits.hits` and ignores metadata, it can display an incorrect result count, misinterpret relevance scores, or treat an incomplete response as a full result.

This lesson belongs to the **Search Results and Pagination** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The content explains the Search API response structure, `hits`, `total`, `_score`, `max_score`, `took`, `_shards`, shard failures, and partial results. The examples help Java/Spring Data Elasticsearch applications distinguish between exact counts, lower bounds, timed-out results, and results with failed shards.

## 1. Overall structure of a Search response

Calling the Search API:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "size": 10
}
~~~

A typical response has the structure:

~~~json
{
  "took": 12,
  "timed_out": false,
  "_shards": {
    "total": 3,
    "successful": 3,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": {
      "value": 2,
      "relation": "eq"
    },
    "max_score": 4.82,
    "hits": [
      {
        "_index": "products",
        "_id": "p-1001",
        "_score": 4.82,
        "_source": {
          "name": "Tai nghe Bluetooth chống ồn",
          "price": 1290000
        }
      },
      {
        "_index": "products",
        "_id": "p-1002",
        "_score": 2.31,
        "_source": {
          "name": "Tai nghe Bluetooth",
          "price": 890000
        }
      }
    ]
  }
}
~~~

This is an illustrative response; actual `took` numbers, scores, IDs, and shard counts depend on your data, mapping, and cluster.

| Field | Meaning |
| --- | --- |
| `took` | Time Elasticsearch spent processing the search request, in milliseconds |
| `timed_out` | Indicates whether the search exceeded the timeout and terminated early |
| `_shards` | Statistics of queried, successful, skipped, and failed shards |
| `hits.total` | Total matching documents or a lower bound depending on the counting mode |
| `hits.max_score` | Highest score among the returned hits, if scores are computed |
| `hits.hits` | Array of documents found in the current page |

The response may also include `aggregations`, `suggest`, `profile`, `_clusters` when using cross-cluster search, or other metadata depending on the request and version. This lesson focuses on the fields you need to read in most search endpoints.

## 2. hits.hits: documents in the current page

`hits.hits` is the array of documents Elasticsearch returns for the current request. Each element is a **hit** containing document metadata and content.

Example of a hit:

~~~json
{
  "_index": "products",
  "_id": "p-1001",
  "_score": 4.82,
  "_source": {
    "name": "Tai nghe Bluetooth chống ồn",
    "category": "audio",
    "price": 1290000,
    "in_stock": true
  }
}
~~~

| Property | Meaning |
| --- | --- |
| `_index` | Physical index containing the returned document |
| `_id` | Document ID within the index |
| `_score` | Relevance score of the hit; may be `null` if scoring is not computed |
| `_source` | Original JSON of the document, if requested and available |
| `sort` | Sort values of the hit when the request uses sort; must be preserved for `search_after` pagination |
| `highlight` | Highlighted text fragments if the request enables highlighting |
| `fields` | Field values requested via `fields` or an equivalent mechanism |
| `matched_queries` | Names of matched named queries if the request assigns query names |

Not every hit has all of the fields above. For example, `_source` can be disabled or filtered via `_source: false`, `includes`, or `excludes`; `sort` only appears when sorting is applied; `highlight` only appears when requested.

### 2.1. hits.hits is only one page

If the request uses:

~~~json
{
  "from": 0,
  "size": 10
}
~~~

then `hits.hits` contains at most 10 hits from the first page, not all matching documents. `hits.total` can be larger than the number of elements in the array.

For example:

- `hits.total.value = 245`
- `hits.total.relation = "eq"`
- `hits.hits.length = 10`

This means there are 245 matching documents, but the response only carries the 10 documents of the current page.

If `hits.hits` is empty, you cannot immediately conclude the index has no documents. The query might not match, a filter might exclude all results, `size` might be 0, a shard might have failed, or the response might have been affected by a timeout. Read the entire response before drawing conclusions.

### 2.2. _source is not all metadata

`_source` is the original JSON content stored with the document according to the index configuration. The fields `_index`, `_id`, and `_score` are hit metadata and sit outside `_source`.

Example request retrieving only part of the source:

~~~http
GET /products/_search
Content-Type: application/json

{
  "_source": ["name", "price"],
  "query": {
    "term": {
      "category": "audio"
    }
  }
}
~~~

The application only receives `name` and `price` inside `_source`, yet it can still read `_index`, `_id`, and other hit metadata. Source filtering reduces payload size; it is not a field-level authorization mechanism.

## 3. hits.total: total matching documents

In modern Elasticsearch versions, `hits.total` is typically an object:

~~~json
{
  "value": 245,
  "relation": "eq"
}
~~~

The two properties have distinct meanings:

- `value`: the exact count or reported threshold/lower bound.
- `relation`: the relationship of the value to the actual total.

| relation | Meaning |
| --- | --- |
| `eq` | The value is the exact hit count |
| `gte` | The actual total is **greater than or equal to** the reported value |

For example:

~~~json
{
  "value": 10000,
  "relation": "gte"
}
~~~

This means there are **at least 10,000** matching documents; you cannot say the exact total is 10,000.

Some older versions may return `hits.total` as an integer instead of an object. When integrating across multiple versions, use the client/model matching the version and do not assume every cluster returns the exact same shape.

### 3.1. Why can total only be a lower bound?

Accurately counting every matching document can incur extra work, especially when a query matches very many documents across multiple shards. The Search API provides the `track_total_hits` option to control counting behavior:

| Value | Behavior |
| --- | --- |
| Parameter omitted | Default usually tracks accurately up to a threshold of 10,000 hits |
| `true` | Tracks the exact total hit count |
| `false` | Does not track total hits; the response may omit `hits.total` |
| Integer, e.g. `1000` | Counts accurately up to that threshold; if exceeded, reports a lower bound with `relation: "gte"` |

Defaults and details may depend on the version. Check the Search API documentation for the cluster you are using.

### 3.2. Requesting an exact count

~~~http
GET /products/_search
Content-Type: application/json

{
  "track_total_hits": true,
  "size": 10,
  "query": {
    "term": {
      "status": "active"
    }
  }
}
~~~

If the response returns:

~~~json
{
  "hits": {
    "total": {
      "value": 245678,
      "relation": "eq"
    }
  }
}
~~~

then the total 245,678 is exact for the results of that request. However, exact counting can increase search cost; enable it only when the product truly requires an exact number.

### 3.3. Capping total to improve performance

~~~http
GET /products/_search
Content-Type: application/json

{
  "track_total_hits": 1000,
  "size": 20,
  "query": {
    "match": {
      "name": "bluetooth"
    }
  }
}
~~~

If there are 600 hits, the response can return `value: 600`, `relation: "eq"`. If there are 80,000 hits, the response can return `value: 1000`, `relation: "gte"`.

Applications should display the count according to the relation:

- `eq`: "245 results".
- `gte`: "At least 1,000 results".
- Missing `hits.total`: there is no reliable total count from the response; the UI can simply display the current page's list.

Do not display `gte` as an exact count. If the API returns a lower bound of 1,000, saying "1,000 results" is inaccurate information.

### 3.4. track_total_hits is not size

These two parameters solve two different needs:

| Parameter | Impact |
| --- | --- |
| `size` | Maximum number of hits returned in `hits.hits` |
| `track_total_hits` | Extent to which Elasticsearch tracks matching hit counts |

For example, `size: 20` and `track_total_hits: true` can return 20 hits along with an exact total of 245,678. `size: 100` and `track_total_hits: 1000` can return 100 hits while reporting only a lower-bound total if matches exceed the threshold.

## 4. _score and max_score: relevance scoring

`_score` is the score Elasticsearch uses to rank hits by how well they match the query. For full-text queries like `match`, the score can depend on BM25, term frequency, term rarity, field length, and boosts.

Example:

~~~json
{
  "hits": {
    "max_score": 4.82,
    "hits": [
      {
        "_id": "p-1001",
        "_score": 4.82
      },
      {
        "_id": "p-1002",
        "_score": 2.31
      }
    ]
  }
}
~~~

In this example, `p-1001` has a higher score than `p-1002` for the executed query. `_score` is a **ranking score**, not a probability, match percentage, or absolute rating.

### 4.1. When does _score have a value?

If no sort is declared, the Search API usually sorts by `_score` descending. Queries in query context such as `match`, `multi_match`, `must`, and `should` can contribute to the score.

Conditions placed in filter context such as `bool.filter` and `must_not` only decide whether a document is kept; they do not contribute relevance scores.

Example:

~~~json
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe bluetooth" } }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "in_stock": true } }
      ]
    }
  }
}
~~~

Here, the `match` query can determine the relevance order; category and stock only restrict the document set.

### 4.2. When can _score be null?

If the request sorts by a field:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "tai nghe"
    }
  },
  "sort": [
    { "price": "asc" }
  ]
}
~~~

Elasticsearch may skip computing scores because result ordering is determined by `price`. In that case, a hit's `_score` and `max_score` can be `null`.

If you want to sort by a field while still requesting score calculation for reading or other uses in the response, enable:

~~~json
{
  "track_scores": true,
  "sort": [
    { "price": "asc" }
  ]
}
~~~

`track_scores: true` requests computing and returning scores; it **does not change the sort order**. Results are still sorted by `price` first. If you want `_score` as a secondary criterion, you must also declare `_score` in the sort list in the proper priority order.

### 4.3. max_score is not the maximum score across the entire index

`hits.max_score` represents the highest score among the hits in the current response when scores are computed. It is not:

- A theoretical maximum score of Elasticsearch.
- The highest score of all documents in the index.
- A fixed relevance threshold usable for comparing arbitrary queries.
- A probability that a document is relevant.

If `hits.hits` is empty or scores are not computed, `max_score` can be `null`.

### 4.4. Do not compare scores across independent queries

A document with `_score: 5.2` in query A is not necessarily more relevant than a document with `_score: 3.7` in query B. Different term statistics, fields, boosts, analyzers, similarities, and document sets can shift the scale.

If you need to evaluate ranking quality, use a test query set and relevance judgments, measuring metrics such as precision/recall or NDCG; do not set a global score threshold without calibration.

## 5. took: time Elasticsearch spent processing the search

The `took` field is measured in **milliseconds**:

~~~json
{
  "took": 18
}
~~~

It represents the time Elasticsearch spent executing the search request inside the cluster, from receiving the request until the response is ready to send as measured by Elasticsearch. This is not the entire end-to-end time a user experiences in the browser.

End-to-end application time may also include:

- Time the client waits for a connection from the connection pool.
- Network latency between the application and the cluster.
- Gateway/proxy overhead.
- Time the application spends building the query and serializing the request.
- Time spent deserializing the response and processing results.
- UI rendering time.

Therefore, `took: 18` does not guarantee that the user receives results in 18 ms.

### 5.1. took is not the sum of individual shard times

Shards can process work in parallel. `took` is the duration of the search request from the coordinator's perspective, not a simple sum of every shard's duration. One slow shard can affect overall completion time; multiple shards running in parallel does not mean `took` equals the sum of individual times.

### 5.2. Measure both server time and client latency

Applications should record at least two numbers:

| Metric | Source | Purpose |
| --- | --- | --- |
| Elasticsearch `took` | Search response | Observe processing time inside the cluster |
| Client elapsed time | Monotonic clock in the application | Measure end-to-end time the service waited |

Example:

~~~text
client_elapsed_ms = 74
elasticsearch_took_ms = 18
~~~

The gap cannot automatically be attributed to a single cause, but it indicates whether investigating the connection pool, network, gateway, or application processing is worthwhile.

### 5.3. Use took to track trends

A single response is not enough to conclude whether a cluster is fast or slow. Track:

- p50, p95, p99 of `took`.
- p50, p95, p99 of client elapsed time.
- Query profile/endpoint and request size.
- Successful/failed shard counts.
- `timed_out`, 429/503 responses, and error rates.
- CPU, heap, GC, thread pool queue/rejected counts, and I/O.

Do not rely only on averages; a few very slow requests can be masked by many fast ones.

## 6. _shards: which shards succeeded or failed?

Elasticsearch distributes a search to the relevant shards. The `_shards` section reports execution status:

~~~json
{
  "_shards": {
    "total": 5,
    "successful": 4,
    "skipped": 0,
    "failed": 1
  }
}
~~~

| Field | Meaning |
| --- | --- |
| `total` | Number of shards targeted by the search request |
| `successful` | Number of shards that completed successfully |
| `skipped` | Number of shards skipped due to pre-filtering optimizations or eligible mechanisms |
| `failed` | Number of failed shards |

`skipped` does not mean an error. Elasticsearch can determine upfront that a shard cannot contain matching results and skip it. Conversely, `failed > 0` is a signal that requires inspecting details.

### 6.1. Shard failure details

When shards fail, the response may contain a `failures` array:

~~~json
{
  "_shards": {
    "total": 5,
    "successful": 4,
    "skipped": 0,
    "failed": 1,
    "failures": [
      {
        "shard": 2,
        "index": "products",
        "node": "node-data-03",
        "reason": {
          "type": "query_shard_exception",
          "reason": "failed to create query"
        },
        "status": "400"
      }
    ]
  }
}
~~~

This is an abbreviated example. Real failures may include `index_uuid`, `node`, `status`, `reason.caused_by`, and other details.

When debugging, record:

- Which index had a shard failure.
- The shard number and node involved.
- HTTP status or exception type.
- `reason.type`, `reason.reason`, and `caused_by` if present.
- The corresponding query/request ID for log correlation.

Do not just log a generic "Elasticsearch search failed" message and discard shard details; this information is often the key clue to distinguish mapping/query errors, unavailable nodes, circuit breakers, or timeouts.

### 6.2. Shard failures can occur even when hits are returned

A search can return partial results from successful shards while other shards fail, if partial results are allowed. In that case:

- `hits.hits` may contain documents.
- `hits.total` may reflect only the shards that completed.
- `_shards.failed` is greater than 0.
- `_shards.failures` describes the failed shards.

Do not interpret those results as the complete results of the entire index. For reporting, billing, or decisions requiring data integrity, partial results may be unacceptable.

## 7. Partial results and allow_partial_search_results

The Search API has the `allow_partial_search_results` parameter to control returning partial results when shards are unavailable or fail:

~~~http
GET /products/_search?allow_partial_search_results=true
Content-Type: application/json

{
  "query": {
    "match_all": {}
  }
}
~~~

When partial results are allowed, Elasticsearch can return a response containing hits from successful shards along with failure information in `_shards`.

If the request sets:

~~~http
GET /products/_search?allow_partial_search_results=false
Content-Type: application/json

{
  "query": {
    "match_all": {}
  }
}
~~~

then the search request can fail instead of returning partial results when it cannot execute completely under that policy. Check the HTTP status and error body in the client; do not assume `hits` is always present to read.

The default usually allows partial search results, though it can be adjusted by cluster settings or request parameters. Applications should choose the policy based on business requirements rather than relying blindly on defaults.

### 7.1. When are partial results acceptable?

| Use case | Partial results |
| --- | --- |
| Autocomplete / quick suggestions | May be acceptable if the UI indicates best-effort results |
| Interactive product search | Depends on requirements; should display a status if shards are missing |
| Analytics dashboards | Usually must warn or avoid presenting numbers as complete metrics |
| Reconciliation, financial reporting, compliance checks | Usually unacceptable to have missing results |
| Fetching a document by ID in a specific index | Consider the read API's semantics; do not mechanically apply Search policy |

If partial results are accepted, the application API should expose a clear status such as `complete: false` or `partial: true` along with normalized error info. Do not let users assume counts or buckets are complete.

### 7.2. Partial results are not caused solely by shard failures

Other signals also indicate an incomplete response:

- `timed_out: true`: the search exceeded the allowed time and may have stopped before finishing.
- `_shards.failed > 0`: one or more shards failed.
- `terminated_early: true`: query execution stopped early due to `terminate_after`.
- `hits.total.relation: "gte"`: the hit count is only a lower bound, not an exact total.
- `track_total_hits: false`: total hits were not tracked.

These signals have different meanings. Do not collapse them into a single "search success" status.

## 8. timed_out and terminated_early

### 8.1. timed_out

Example response:

~~~json
{
  "took": 2000,
  "timed_out": true,
  "_shards": {
    "total": 5,
    "successful": 5,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": {
      "value": 10000,
      "relation": "gte"
    },
    "hits": []
  }
}
~~~

This example illustrates that `timed_out: true` can occur even when `failed` is 0. A timeout does not mean a shard threw an exception-style error; the search may have been halted by its deadline during execution.

The application needs to decide:

- If complete results are required: mark the request incomplete and return an appropriate error/message.
- If best-effort is acceptable: return a partial status, without claiming an exact total.
- Record timeouts by endpoint and query profile for investigation.

### 8.2. terminate_after and terminated_early

The `terminate_after` parameter limits the number of documents collected per shard before stopping early:

~~~http
GET /products/_search?terminate_after=1000
Content-Type: application/json

{
  "query": {
    "term": {
      "status": "active"
    }
  }
}
~~~

If the query stops early due to this limit, the response may contain:

~~~json
{
  "terminated_early": true
}
~~~

This is an intentional optimization mechanism for certain use cases, but it is unsuitable when you need all results or exact totals. Check `terminated_early` and do not present the data as having scanned every document.

## 9. Reading response fields together

Do not inspect individual fields in isolation. Some common combinations:

| Scenario | hits | total | _score | took | shards |
| --- | --- | --- | --- | --- | --- |
| Complete search, with relevance | May have hits | `eq` if exact count | Has value | Normal | `failed: 0` |
| Many results, total capped | Hits per `size` | `gte` | Has value if scored | Normal | `failed: 0` |
| Field sort, no score tracking | Has hits | Depends on `track_total_hits` | May be `null` | Normal | `failed: 0` |
| One shard fails, partial allowed | May have hits | May be missing relative to whole index | May have value | May increase | `failed > 0` |
| Search timeout | May have hits or be empty | May be a lower bound | May or may not be present | Near deadline | May have `failed: 0` |
| No matching documents | Empty | `0`, `eq` if exact count | `max_score: null` | Normal | `failed: 0` |
| Total not tracked | Has hits | May omit `hits.total` | Per query/sort | Normal | Per execution |

### 9.1. Example: complete response

~~~json
{
  "took": 14,
  "timed_out": false,
  "_shards": {
    "total": 3,
    "successful": 3,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": {
      "value": 2,
      "relation": "eq"
    },
    "max_score": 3.5,
    "hits": [
      {
        "_index": "products",
        "_id": "p-1",
        "_score": 3.5,
        "_source": { "name": "Tai nghe Bluetooth" }
      },
      {
        "_index": "products",
        "_id": "p-2",
        "_score": 2.1,
        "_source": { "name": "Tai nghe không dây" }
      }
    ]
  }
}
~~~

Interpretation:

- There are two matching documents accurately per `hits.total`.
- The current page contains both documents.
- Hit `p-1` has a higher score in this query.
- Elasticsearch took 14 ms according to `took`.
- All three shards succeeded; there are no shard failures.

### 9.2. Example: partial results

~~~json
{
  "took": 35,
  "timed_out": false,
  "_shards": {
    "total": 3,
    "successful": 2,
    "skipped": 0,
    "failed": 1,
    "failures": [
      {
        "shard": 1,
        "index": "products",
        "node": "node-data-02",
        "reason": {
          "type": "unavailable_shards_exception",
          "reason": "primary shard is not active"
        },
        "status": "503"
      }
    ]
  },
  "hits": {
    "total": {
      "value": 80,
      "relation": "eq"
    },
    "hits": [
      {
        "_index": "products",
        "_id": "p-1",
        "_score": 2.8,
        "_source": { "name": "Tai nghe Bluetooth" }
      }
    ]
  }
}
~~~

The response above only illustrates how to read metadata; `hits.total` in a partial response cannot be treated as the total across the entire index. Even though `relation` displays `eq`, the application must still inspect `_shards.failed`: an exact total is only meaningful across the shards that actually succeeded, without guaranteeing the full dataset.

### 9.3. Example: sort by price

~~~json
{
  "hits": {
    "max_score": null,
    "hits": [
      {
        "_id": "p-2",
        "_score": null,
        "sort": [890000]
      },
      {
        "_id": "p-1",
        "_score": null,
        "sort": [1290000]
      }
    ]
  }
}
~~~

This is a valid result when sorting by price without requesting score tracking. Do not treat `_score: null` as a query error.

## 10. Handling responses at the application layer

A backend API should normalize the Search response before returning it to the UI. You can use a structure like:

~~~json
{
  "items": [],
  "total": {
    "value": 1000,
    "relation": "gte"
  },
  "tookMs": 18,
  "complete": false,
  "timedOut": false,
  "shards": {
    "total": 5,
    "successful": 4,
    "skipped": 0,
    "failed": 1
  }
}
~~~

This is an **application DTO**, not the raw Elasticsearch response. It helps the UI understand:

- `items`: hits mapped into DTOs.
- `total.value` and `total.relation`: whether the count is exact or a lower bound.
- `tookMs`: server time reported by Elasticsearch.
- `complete`: whether the application considers the results complete per its policy.
- `timedOut`: whether the search timed out.
- `shards`: normalized shard summary information.

### 10.1. Rules for determining complete

A strict policy may consider a response complete when:

~~~text
complete =
    timed_out == false
    AND terminated_early != true
    AND shards.failed == 0
    AND request-level response succeeded
~~~

`hits.total.relation = "gte"` or `track_total_hits=false` does not necessarily mean the hit list is missing documents; it only indicates that the total is not exact. The application should separate two states:

- **Completeness of the hit set in the request:** were there shard errors, timeouts, or early termination?
- **Accuracy of the total:** `eq`, `gte`, or untracked?

For example, a response with all shards successful and the first 20 hits on the page, but a total of `gte 1000`, can still be a valid result page; only the total number is not exact.

### 10.2. Normalizing shard failures

It is not necessary to send full internal exceptions down to the browser. The backend can return:

~~~json
{
  "complete": false,
  "warnings": [
    {
      "code": "SEARCH_SHARD_FAILED",
      "index": "products",
      "shard": 1,
      "message": "A data partition could not be searched right now."
    }
  ]
}
~~~

Exception details, node names, and stack traces should be recorded in controlled logs for operations teams to investigate. Do not expose sensitive internal details to public clients.

## 11. Java API Client integration

With the Elasticsearch Java API Client, search results are commonly represented via `SearchResponse<T>`, `HitsMetadata<T>`, and `Hit<T>`. Example:

~~~java
SearchResponse<ProductDoc> response = client.search(
    s -> s
        .index("products-results-lab")
        .query(q -> q.match(m -> m
            .field("name")
            .query("tai nghe bluetooth")
        ))
        .size(10),
    ProductDoc.class
);

long tookMs = response.took();
boolean timedOut = response.timedOut();

var hits = response.hits();
var total = hits.total();

if (total != null) {
    long totalValue = total.value();
    String totalRelation = total.relation().toString();
    System.out.println("total=" + totalValue + " relation=" + totalRelation);
}

for (var hit : hits.hits()) {
    String id = hit.id();
    Float score = hit.score();
    ProductDoc source = hit.source();

    System.out.println("id=" + id + ", score=" + score + ", product=" + source);
}

var shardStats = response.shards();
int failedShards = shardStats.failed();

if (failedShards > 0) {
    for (var failure : shardStats.failures()) {
        System.err.println(
            "index=" + failure.index()
                + ", shard=" + failure.shard()
                + ", reason=" + failure.reason().reason()
        );
    }
}
~~~

This example illustrates the modern Java API Client style; imports and model details may vary across client versions. When upgrading the client version, re-check the signatures of `SearchResponse`, `ShardStatistics`, and `ShardFailure`.

Points to note:

- `total` can be null if the request does not track totals.
- `score` can be null if the request does not compute scores.
- `source` can be null if source is disabled or not returned.
- You must check `timedOut()` and `shards().failed()` before treating results as complete.
- If a request-level search fails, the client may throw an exception instead of returning `SearchResponse`; handle both branches.

### 11.1. Measuring client elapsed time

Java can use `System.nanoTime()` to measure elapsed time:

~~~java
long startedAt = System.nanoTime();

SearchResponse<ProductDoc> response = client.search(
    s -> s.index("products-results-lab").size(10),
    ProductDoc.class
);

long clientElapsedMs =
    (System.nanoTime() - startedAt) / 1_000_000;

long elasticsearchTookMs = response.took();

System.out.println("clientElapsedMs=" + clientElapsedMs);
System.out.println("elasticsearchTookMs=" + elasticsearchTookMs);
~~~

This shortened snippet omits the query builder; in a real application, also record exceptions, client timeouts, and cancellations.

## 12. Spring Data Elasticsearch

Spring Data Elasticsearch provides the `SearchHits<T>` and `SearchHit<T>` abstractions to read results:

~~~java
SearchHits<ProductDoc> searchHits =
    operations.search(query, ProductDoc.class);

long totalHits = searchHits.getTotalHits();
float maxScore = searchHits.getMaxScore();

for (SearchHit<ProductDoc> hit : searchHits.getSearchHits()) {
    String id = hit.getId();
    float score = hit.getScore();
    ProductDoc content = hit.getContent();
}
~~~

Specific methods and exposed metadata can differ by Spring Data Elasticsearch version. `SearchHits` generally helps read total hits, max score, and the hit list; if you need all raw details such as `took`, shard failures, timeouts, or newer Elasticsearch response metadata, you may need to use the Elasticsearch Java API Client directly or the appropriate extension for your version.

**Do not assume every abstraction preserves all fields from the REST response.** If business requirements need partial result detection, verify which Search API metadata is available in your Spring Data version and design an appropriate adapter layer.

## 13. Common mistakes when reading Search responses

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Using `hits.hits.length` as total results | Counts only hits on the current page | Read `hits.total` and `relation` |
| Displaying `gte 10000` as exactly 10,000 | Reports an inaccurate count | Display "at least 10,000" |
| Assuming `hits.total` is always present | Fails when `track_total_hits=false` or on different APIs/versions | Check null/shape and relation |
| Thinking `_score` is a percentage | Misinterprets relevance | Treat score as a ranking measure |
| Treating `_score: null` as an error | Falsely flags an error when sorting by field | Enable `track_scores` if scores are needed |
| Comparing scores across two different queries | Rankings do not share the same scale | Evaluate on the same query/test set |
| Using `took` as client latency | Misses network/app overhead | Also measure elapsed time on the client |
| Reading only `took`, ignoring timeout | May use incomplete results | Check `timed_out` |
| Ignoring `_shards.failed` | Displays partial results as complete | Read `failures[]` and set a partial policy |
| Treating `skipped` as an error | Raises false alarms | Distinguish skipped from failed |
| Concluding complete just from `failed=0` | There may still be timeouts or early termination | Check all completeness signals |
| Catching only exceptions, ignoring partial responses | Misses shard errors inside HTTP 200 | Inspect response metadata |
| Sending raw shard/node exceptions to the UI | Leaks infrastructure details | Normalize warnings and keep details in logs |

## 14. Lab: reading and interpreting Search API results

Create a test index:

~~~http
PUT /products-results-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "status": { "type": "keyword" }
    }
  }
}
~~~

Insert data:

~~~http
POST /products-results-lab/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{"index":{"_id":"p-1"}}
{"name":"Tai nghe Bluetooth chống ồn","category":"audio","price":1290000,"status":"active"}
{"index":{"_id":"p-2"}}
{"name":"Tai nghe Bluetooth","category":"audio","price":890000,"status":"active"}
{"index":{"_id":"p-3"}}
{"name":"Bàn phím không dây","category":"accessory","price":890000,"status":"active"}
~~~

### Step 1. Read hits, total, and score

~~~http
GET /products-results-lab/_search
Content-Type: application/json

{
  "track_total_hits": true,
  "size": 10,
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  }
}
~~~

Observe:

- `hits.total.value`: exact total hits.
- `hits.total.relation`: should be `eq` when counting accurately.
- `hits.hits`: actual documents in the page.
- `_score`: score of each hit.
- `max_score`: highest score on the page.

### Step 2. Try capping total

~~~http
GET /products-results-lab/_search
Content-Type: application/json

{
  "track_total_hits": 1,
  "size": 10,
  "query": {
    "match_all": {}
  }
}
~~~

With three lab documents, the total might still be counted accurately as 3 if the threshold is not exceeded in the same way. To observe `relation: "gte"`, use a test index with more documents than the chosen threshold or set the threshold smaller than the matching document count.

### Step 3. Disable total tracking

~~~http
GET /products-results-lab/_search
Content-Type: application/json

{
  "track_total_hits": false,
  "size": 10,
  "query": {
    "match_all": {}
  }
}
~~~

Observe the response and how the client handles the absence of a tracked hit total. The UI can still display hits on the current page, but must not infer the total from array length.

### Step 4. Sort by field and track score

Without `track_scores`:

~~~http
GET /products-results-lab/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "tai nghe"
    }
  },
  "sort": [
    { "price": "asc" }
  ]
}
~~~

Compare with:

~~~http
GET /products-results-lab/_search
Content-Type: application/json

{
  "track_scores": true,
  "query": {
    "match": {
      "name": "tai nghe"
    }
  },
  "sort": [
    { "price": "asc" }
  ]
}
~~~

The order remains ascending by price; the second request asks Elasticsearch to compute scores to return.

### Step 5. Read took and shard stats

Run the same query multiple times and record `took`, `_shards.total`, `successful`, `skipped`, and `failed`. Do not conclude a cluster is stable from a single run; observe multiple runs and compare against client elapsed time.

### Step 6. Test timeout/partial policy

In a lab environment with sufficient workload, test a short timeout and observe `timed_out`. Do not intentionally break production shards to create failures. Use the sample response in section 9.2 to practice reading `_shards.failures`.

## 15. Self-check exercises

1. Why does `hits.hits.length = 10` not mean the query found only 10 documents?
2. Distinguish `hits.total.value` and `hits.total.relation`. What does `gte` mean for the UI?
3. How do `track_total_hits: true`, `false`, and `1000` differ?
4. When can `_score` be `null` despite a valid `match` query?
5. Does `track_scores: true` change the sort order by `price`?
6. Why cannot `_score` values from two independent queries be compared directly?
7. Which components differentiate `took` from client elapsed time?
8. Distinguish `_shards.skipped` from `_shards.failed`.
9. An HTTP 200 response has `failed: 1` and still returns hits. What can the application conclude, and what cannot it conclude?
10. Why does `timed_out: true` still require handling even when `_shards.failed = 0`?
11. How does `terminated_early: true` affect interpreting total results?
12. Design an application DTO to separate hit list completeness from total accuracy.

## 16. Summary

When reading a Search response, inspect **`hits.hits`, `hits.total`, `_score`, `max_score`, `took`, `timed_out`, and `_shards`** together. `hits.hits` is the current page; `hits.total` may be exact (`eq`), only a lower bound (`gte`), or untracked. `_score` is a relevance score and may be null when scoring is skipped; `took` is Elasticsearch processing time, not end-to-end application latency.

`_shards.failed`, the `failures` array, `timed_out`, and `terminated_early` indicate that a response may be incomplete. HTTP 200 does not automatically guarantee all shards succeeded. Define a partial results policy based on business needs, normalize metadata in the backend API, and log enough details for operations.

When an application reads these fields properly, it can display honest result counts, explain relevance appropriately, monitor performance, and avoid presenting missing data as complete results. This forms the foundation for pagination, aggregations, and reliable Elasticsearch search applications.

### References

- [Elasticsearch – Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search)
- [Elasticsearch – Search response](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-search)
- [Elasticsearch – Paginate search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results)
- [Elasticsearch – Query and filter context](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-filter-context)
- [Elasticsearch Java API Client – Search](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/searching)
- [Spring Data Elasticsearch – Search operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html)
