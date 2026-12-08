# Track total hits, timeouts, and controlling response cost

## 1. Why control the cost of a search response?

A search results page typically needs to return a list of documents, a result count, whether a next page exists, and some summary information. Yet every part of the response carries its own cost:

- Accurately counting all matching documents can force Elasticsearch to keep counting across multiple shards even when the client displays only 20 results.
- A query can run slowly due to many shards, broad filters, heavy aggregations, or script scoring.
- Returning many documents and full `_source` increases network data transfer, JSON parsing, and client memory usage.
- Highlighting, explain, profiling, and aggregations can bloat responses or substantially increase processing time.
- When timeouts or shard errors occur, the response may contain only partial results; the application must recognize that.

Elasticsearch provides mechanisms to tune the amount of work done and data returned. Three frequently confused parameters are:

- **track_total_hits:** controls the extent to which the total matching document count is tracked.
- **timeout:** bounds shard-side search processing time; upon expiration, results may be incomplete.
- **terminate_after:** stops collecting after a set number of matching documents per shard; results may be cut off early.

They solve different problems. Reducing returned hits does not equal reducing counting cost; `timeout` does not guarantee complete results; `terminate_after` is not a safe way to retrieve exact top documents.

This lesson belongs to the **Search Results and Pagination** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It connects the Search API, Query DSL, aggregations, shards, response payloads, PIT/`search_after`, and Java/Spring Data Elasticsearch integration.

After this lesson, you can:

1. Distinguish returned hit count from total matching documents.
2. Choose `track_total_hits` `false`, `true`, or an integer threshold.
3. Read `hits.total.value` and `hits.total.relation` with their exact meanings.
4. Handle timeouts, shard failures, and partial results at the application layer.
5. Distinguish `timeout` from `terminate_after` and `size` limits.
6. Reduce payloads using `_source` filtering, `fields`, and response filtering.
7. Design paginated APIs when exact totals are unnecessary.
8. Use PIT + `search_after` with appropriate total-hit tracking.
9. Measure the impact of exact counts, aggregations, the fetch phase, and shard fan-out.
10. Build honest response contracts when results are partial.

**Guiding principle:** compute and return only the data the user experience genuinely requires. If the UI only needs to know whether a next page exists, counting every hit accurately is unnecessary. If the system needs totals for reporting or business rules, deliberately choose a counting mechanism and handle timeouts/partial results properly.

## 2. Distinguishing hits, total hits, and response size

### 2.1. A query involves three different numbers

Suppose a query matches 18,420 documents, and the request sets `size` to 20:

| Concept | Value | Meaning |
|---|---:|---|
| Matching documents | 18,420 | Total documents satisfying the query across the index |
| Returned hits | 20 | Number of documents in the `hits.hits` array |
| Total-hit tracking | Per configuration | Extent to which Elasticsearch tracks total matching documents |

`size` controls the number of returned hits. It does not implicitly limit how many documents are evaluated to determine ranking, total hits, or aggregations.

Example:

~~~json
{
  "size": 20,
  "query": {
    "match": {
      "title": "wireless headphones"
    }
  }
}
~~~

This request asks for at most 20 documents in the response. It does not mean only 20 documents are examined.

### 2.2. Search response structure

A response typically contains:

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
      "value": 18420,
      "relation": "eq"
    },
    "max_score": 8.71,
    "hits": [
      {
        "_index": "products",
        "_id": "p-101",
        "_score": 8.71,
        "_source": {
          "title": "Wireless headphones"
        }
      }
    ]
  }
}
~~~

Meaning:

- **took:** time Elasticsearch reports for the search process, in milliseconds; excludes total client-side wait time.
- **timed_out:** indicates whether the search hit a timeout.
- **_shards:** counts of participating, successful, skipped, and failed shards.
- **hits.total:** total hits tracked according to the `track_total_hits` mode.
- **hits.max_score:** highest score among returned results per query/sort.
- **hits.hits:** actual documents returned, up to `size`.

Do not interpret `took` as end-to-end latency. Clients also experience queuing, network, TLS, deserialization, application processing, and UI rendering time.

### 2.3. relation has two important values

When total hits are returned, `relation` indicates whether the value is exact or just a lower bound:

| relation | Meaning |
|---|---|
| `eq` | `value` is the exact hit count |
| `gte` | There are at least `value` hits; the actual total may be higher |

Example:

~~~json
{
  "hits": {
    "total": {
      "value": 10000,
      "relation": "gte"
    }
  }
}
~~~

This means **at least 10,000** documents matched, not that the exact total is 10,000.

If `relation` is `eq`:

~~~json
{
  "hits": {
    "total": {
      "value": 732,
      "relation": "eq"
    }
  }
}
~~~

There are exactly 732 matching documents for the query and snapshot used by the search.

Applications must read both `value` and `relation`. Displaying only `value` while ignoring `relation` can mislead users into treating a lower bound as an exact total.

## 3. track_total_hits: false, true, and integer thresholds

### 3.1. Not tracking total hits

If the UI does not need an exact total:

~~~json
{
  "track_total_hits": false,
  "size": 20,
  "query": {
    "match": {
      "title": "wireless headphones"
    }
  }
}
~~~

This tells Elasticsearch not to track total hits. Depending on version and response contract, `hits.total` may be omitted; the client should treat total count as **unavailable**, never defaulting it to 0.

The benefit is that Elasticsearch can skip part of the work required to accurately count every matching document. The degree of improvement depends on query, shards, sort, and data. `track_total_hits=false` does not make every query cheap; script scoring, sorting, aggregations, or large candidate sets can still consume heavy resources.

Suitable for:

- Infinite scroll.
- Search-as-you-type.
- Result pages needing only a "Show more" button.
- APIs returning only top N.
- Recommendations or feeds.
- Flows using PIT + `search_after` without showing totals.

### 3.2. Counting all hits accurately

If business logic requires an exact total:

~~~json
{
  "track_total_hits": true,
  "size": 20,
  "query": {
    "term": {
      "status": "published"
    }
  }
}
~~~

Elasticsearch tracks the exact count of matching documents. This can be expensive on large indices or broad queries, especially when coordinating across many shards.

Enable `true` only when the product truly needs an exact number, such as:

- Reporting counts of orders matching filter conditions.
- Admin pages requiring exact total record counts.
- Business workflows requiring quantity verification.
- Reconciliation checks requiring full hit counts.

Do not enable `true` by default on every request just because the UI displays "10,000 results". If showing "10,000+" suffices, a threshold or lower bound is enough.

### 3.3. Counting accurately up to a threshold

You can pass an integer:

~~~json
{
  "track_total_hits": 1000,
  "size": 20,
  "query": {
    "match": {
      "title": "wireless headphones"
    }
  }
}
~~~

Meaning:

- If hits do not exceed the 1,000 threshold, Elasticsearch can return an exact total with `relation: eq`.
- If hits exceed the threshold, the response returns a lower bound with `relation: gte`.
- The threshold is the exact counting limit requested by the application.

Example:

~~~json
{
  "hits": {
    "total": {
      "value": 843,
      "relation": "eq"
    }
  }
}
~~~

There are exactly 843 hits.

If results exceed the threshold:

~~~json
{
  "hits": {
    "total": {
      "value": 1000,
      "relation": "gte"
    }
  }
}
~~~

There are at least 1,000 hits. The application can display "1,000+ results".

This is a balanced option for many interfaces: exact numbers for small sets, lower bounds for large sets.

### 3.4. Default 10,000 does not mean every request needs an exact count

Elasticsearch's Search API defaults to tracking total hits up to a threshold commonly set at **10,000**. Beyond the threshold, responses can report `value` 10,000 and `relation` `gte`.

If an API needs consistent behavior, declare `track_total_hits` explicitly rather than relying on defaults. Default values can vary by version or configuration; verify against your running cluster.

### 3.5. Configuration selection table

| UI / business requirement | Suggested config | Response handling |
|---|---|---|
| No total needed | `false` | Total unavailable |
| Only need to know if at least N hits exist | `N` | `eq` or `gte` |
| Need exact total | `true` | `eq` if request completed fully |
| Display "N+" | Threshold `N` | `gte` when reaching/exceeding threshold |
| Infinite scroll | `false` or small threshold | Use `has_more`/cursor |
| Reconciliation report | `true` or Count API | Check timeouts and shard failures |

### 3.6. Exact count is not the same as returned hits

Example request:

~~~json
{
  "track_total_hits": true,
  "size": 5,
  "query": {
    "match_all": {}
  }
}
~~~

If the index has 100,000 documents, the response can return 5 documents in `hits.hits` and a total of 100,000 in `hits.total`.

Conversely:

~~~json
{
  "track_total_hits": false,
  "size": 5,
  "query": {
    "match_all": {}
  }
}
~~~

The response can still return 5 documents, while total hits are untracked. Disabling total counting does not disable searching or mean only 5 documents were searched.

## 4. Timeout: limiting search processing time

### 4.1. Configuring timeout

You can set a timeout via the Search API query parameter:

~~~http
POST /products/_search?timeout=1s
Content-Type: application/json

{
  "size": 20,
  "query": {
    "match": {
      "title": "wireless headphones"
    }
  }
}
~~~

Timeout is a time budget for shard-side search execution. By default, no per-request timeout is set. When a shard hits the timeout, Elasticsearch can halt remaining work and return partial results with `timed_out=true`.

**Do not treat timeout as a hard end-to-end deadline.** Real client-side duration also includes queuing, network, coordinating node, response serialization, and application processing. Search timeout also does not replace timeouts in HTTP clients, reverse proxies, or API gateways.

### 4.2. Detecting timeouts in the response

Example timed-out response:

~~~json
{
  "took": 1007,
  "timed_out": true,
  "_shards": {
    "total": 8,
    "successful": 8,
    "failed": 0
  },
  "hits": {
    "hits": [
      {
        "_id": "p-101",
        "_score": 4.2
      }
    ]
  }
}
~~~

Returned hits may be useful, but they do not prove all matching results were found. Do not display "No more results" simply because `hits.hits` has few documents when `timed_out=true`.

Depending on how the request and shards terminated, shard information can differ. Always check both `timed_out` and `_shards`, not just HTTP status or `took`.

### 4.3. Timeout and partial results

By default, Elasticsearch usually allows returning partial results on shard timeouts or failures. You can control this with `allow_partial_search_results`:

~~~http
POST /products/_search?timeout=1s&allow_partial_search_results=false
Content-Type: application/json

{
  "size": 20,
  "query": {
    "match_all": {}
  }
}
~~~

When partial results are disallowed, the request can fail instead of returning an incomplete result. Design the API layer to translate this error into an appropriate state—such as bounded retries, a transient error response, or a retry prompt.

When partial results are allowed, the response can help speed-prioritized UX, yet the API must explicitly mark partial status. Never turn partial results into exact reporting metrics.

### 4.4. Timeout is not a cure for inefficient queries

If a query consistently times out, raising the timeout from 1 second to 30 seconds just makes clients wait longer. First find the root cause:

- `match_all` or overly broad query conditions.
- Script scoring running on too many candidates.
- High-cardinality aggregations.
- Sorting on unsuitable fields or across many shards.
- Too many participating shards.
- Nodes under indexing/merge pressure.
- Saturated queues, CPU, heap, or disk I/O.
- Highlighting or fetching many large fields.

Optimize queries, mappings, and shard fan-out before relaxing timeouts.

### 4.5. Separating timeouts per layer

A system may have multiple timeouts:

| Layer | Example | Purpose |
|---|---|---|
| Elasticsearch search timeout | `timeout=1s` | Limits search work on shards |
| HTTP client timeout | connect/read/request timeout | Limits wait time from application |
| API gateway timeout | Gateway deadline | Prevents holding user connections indefinitely |
| Application deadline | Request budget | Splits budget across business steps |
| Retry budget | Retry count/duration | Prevents unbounded retries under cluster overload |

Timeouts must align. If a gateway times out after 2 seconds while the application retries 3 times waiting 2 seconds each, the request will still breach the user deadline.

## 5. terminate_after: stopping collection early

### 5.1. How it works

The Search API provides `terminate_after` to cap matching documents collected **per shard**. Example:

~~~http
POST /products/_search?terminate_after=1000
Content-Type: application/json

{
  "query": {
    "term": {
      "status": "published"
    }
  },
  "size": 20
}
~~~

Once a shard collects the configured number of documents, it can stop further collection. The response may include `terminated_early=true`.

If an index has 5 shards and `terminate_after=1000`, this is not a global request cap of 1,000 documents; the cap applies per shard. Total potential collection across shards can be much larger than the parameter value.

### 5.2. terminate_after applies before sorting

This is an especially important point: `terminate_after` applies before the sort step. Thus, if a query requests the most popular or newest products, a shard can stop before encountering the best documents according to sort.

Example:

~~~json
{
  "sort": [
    { "popularity": "desc" },
    { "product_id": "asc" }
  ],
  "query": {
    "term": {
      "status": "published"
    }
  }
}
~~~

If `terminate_after` halts collection early, documents with very high popularity encountered past the threshold may never be evaluated. Results are no longer guaranteed to be the exact top-N across the entire matching set.

### 5.3. When to use and when not to use?

Consider `terminate_after` for use cases accepting approximate results or merely checking whether enough matching documents exist.

Do not use it when you need:

- Exact total hits.
- Strictly accurate top-N by sort.
- Reporting or reconciliation.
- Aggregations reflecting all matching documents.
- Complete pagination across the entire result set.

If a request terminates early, do not treat total hits or aggregations as representing the whole document set. Inspect `terminated_early` in the response and propagate that status to the application layer.

### 5.4. Comparing the mechanisms

| Mechanism | What does it control? | Can make results incomplete? | Purpose |
|---|---|---|---|
| `track_total_hits=false` | Disables total hit tracking | Total unavailable; hit list still queried normally | Reduces counting cost |
| `timeout` | Search duration on shards | Yes, upon timeout | Caps processing time |
| `terminate_after` | Documents collected per shard | Yes, stops early before sorting | Caps approximate collection |
| `size` | Returned hit count | Does not itself invalidate total hits | Limits response hits |
| `_source` filtering | Fields returned in `_source` | Does not alter hit set | Reduces payload |
| `filter_path` | Fields in response JSON | Does not alter internal search results | Shrinks returned response JSON |

Do not substitute one mechanism for another merely because they all make responses shorter or faster.

## 6. Reducing response size

### 6.1. Return only needed hits

If the UI renders 20 results, set `size=20`. Do not return hundreds of documents and let the client discard the excess.

~~~json
{
  "size": 20,
  "query": {
    "match": {
      "title": "tai nghe bluetooth"
    }
  }
}
~~~

`size` limits hits in the response; it does not replace candidate limits or exact counting.

### 6.2. Filtering _source

If the UI only needs title, thumbnail, and price:

~~~json
{
  "size": 20,
  "_source": [
    "title",
    "thumbnail_url",
    "price_minor"
  ],
  "query": {
    "match": {
      "title": "tai nghe bluetooth"
    }
  }
}
~~~

You can use `includes`/`excludes`:

~~~json
{
  "_source": {
    "includes": [
      "title",
      "price_minor",
      "brand"
    ],
    "excludes": [
      "description",
      "raw_content",
      "embedding"
    ]
  },
  "query": {
    "match_all": {}
  }
}
~~~

Source filtering reduces returned data. However, Elasticsearch may still need to load and decode `_source` to extract selected fields; it does not mean zero fetch cost. If only fields with doc values are needed, consider `fields` or `docvalue_fields`.

### 6.3. Using docvalue_fields for eligible fields

Example reading timestamp and price from doc values:

~~~json
{
  "size": 20,
  "_source": false,
  "docvalue_fields": [
    "price_minor",
    {
      "field": "created_at",
      "format": "strict_date_optional_time"
    }
  ],
  "query": {
    "term": {
      "status": "published"
    }
  }
}
~~~

`docvalue_fields` fits field types supporting doc values such as `keyword`, numeric, and `date`. Do not use it to retrieve standard full-text content. Verify data types and response formats in your running Elasticsearch version.

### 6.4. Return only fields the client needs

Default search responses can include metadata like `_index`, `_id`, `_score`, sort values, and `_source`. Clients should not depend on fields they do not need.

To trim response JSON further, you can use `filter_path`:

~~~http
POST /products/_search?filter_path=took,timed_out,hits.total,hits.hits._id,hits.hits._score,hits.hits._source.title
Content-Type: application/json

{
  "size": 10,
  "track_total_hits": false,
  "_source": ["title"],
  "query": {
    "match_all": {}
  }
}
~~~

`filter_path` filters parts of the JSON response at the REST layer. It shrinks payloads sent to clients but **does not replace optimizing query/fetch work inside Elasticsearch**. To reduce execution cost, optimize queries, `size`, `fields`, aggregations, and fetch work.

### 6.5. Do not return embeddings or raw content if the UI does not need them

Fields like vector embeddings, large HTML bodies, log payloads, file metadata, or full descriptions can bloat responses.

Typically:

- Use vectors for querying without returning vectors in hits.
- Return snippets or excerpts instead of full text.
- Return reference URLs to binary/object storage rather than embedding base64.
- Return only fields rendered on the current page.
- Use a dedicated detail endpoint when the user opens a document.

## 7. Aggregations and exact counts

### 7.1. size=0 when only aggregations are needed

If an endpoint only needs counts by category without returning document hits:

~~~json
{
  "size": 0,
  "track_total_hits": false,
  "query": {
    "term": {
      "status": "published"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      }
    }
  }
}
~~~

`size=0` omits hit documents from the response, yet Elasticsearch still runs aggregations over the matching document set. It does not make aggregations free.

### 7.2. track_total_hits=false does not disable aggregations

`track_total_hits` controls total hit tracking, not aggregations. The query above still returns buckets even when `hits.total` is untracked.

Conversely, if an aggregation processes millions of documents or high-cardinality fields, cost can remain high. Optimize aggregations separately: filter early, pick suitable fields, limit buckets, consider composite aggregations for bucket pagination, and monitor memory.

### 7.3. When only a count is needed, consider Count API

If an endpoint needs only the total matching document count, you can use the Count API:

~~~http
POST /orders/_count
Content-Type: application/json

{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "paid" } },
        { "term": { "tenant_id": "tenant-a" } }
      ]
    }
  }
}
~~~

The Count API returns the matching document count without returning or sorting hits like a search request. It still performs work to identify matching documents; do not assume it is free. If both hits and exact counts are needed, evaluate whether two separate requests are truly warranted or if `track_total_hits=true` in a single search makes more sense.

### 7.4. Cardinality aggregation is not an exact count

The `cardinality` aggregation estimates distinct value counts using HyperLogLog++. It fits large-scale distinct counts where controlled approximation is acceptable; it does not replace exact counts when business logic demands exact numbers.

Distinguish:

- `hits.total`: number of documents matching the query.
- `_count` API: number of documents matching the query.
- `cardinality`: estimated number of distinct values of a field.
- `terms` bucket `doc_count`: documents in each bucket; bucket sums may not equal total hits if only top buckets are fetched.

## 8. Paginating without needing exact total hits

### 8.1. Using size + 1 to determine has_more

An infinite scroll UI usually only needs to know whether more results remain.

If page size is 20, request 21 hits:

~~~json
{
  "size": 21,
  "track_total_hits": false,
  "query": {
    "match": {
      "title": "tai nghe bluetooth"
    }
  },
  "sort": [
    { "_score": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

The application handles it as follows:

1. If 0 to 20 hits return, there is no next page for the current snapshot/query.
2. If 21 hits return, return the first 20 hits to the client and set `has_more=true`.
3. The 21st hit serves solely to confirm more data exists.
4. The next page cursor must take sort values from the 20th hit returned to the client, not the 21st hit.

Why take the cursor from hit 20? Because the next request must resume right after the last document the user received. Using the 21st hit's sort values would skip that document.

### 8.2. Combining with search_after

First request:

~~~json
{
  "size": 21,
  "track_total_hits": false,
  "query": {
    "match": {
      "title": "tai nghe bluetooth"
    }
  },
  "sort": [
    { "_score": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

Suppose the application returns the first 20 hits and the 20th hit has sort values:

~~~json
{
  "sort": [7.81, "p-120"]
}
~~~

The next page request uses:

~~~json
{
  "size": 21,
  "track_total_hits": false,
  "query": {
    "match": {
      "title": "tai nghe bluetooth"
    }
  },
  "sort": [
    { "_score": "desc" },
    { "product_id": "asc" }
  ],
  "search_after": [7.81, "p-120"]
}
~~~

Values above are illustrative. The application must copy the exact `sort` array from the last returned hit, preserving types and order.

### 8.3. PIT to hold a snapshot

When data can change while users flip pages, use PIT together with `search_after`. Each request in the session must keep query and sort consistent, extend `keep_alive`, and use the latest PIT ID if the response updates it.

If a query has time-dependent scoring, pass the exact same `now` value for the entire pagination session. Otherwise, rankings can change between pages even though PIT preserves document snapshots.

### 8.4. Missing total does not preclude good UX

Some ways to display:

- "Showing 20 results" instead of "Exactly 20 results".
- "More results available" when `has_more=true`.
- "All results loaded" when the request completed with no extra hit.
- "At least 10,000 results" when `relation` is `gte`.
- Hide total counts if the application does not need them.

Do not turn a lower bound into an exact count or a partial response into "all loaded".

## 9. Controlling shard fan-out and coordination cost

### 9.1. Every shard does its own work

Search requests are typically sent to relevant shards. The coordinating node gathers shard results, reduces them, and returns the response. If an alias points to many indices with hundreds of shards, a small client query can still trigger hundreds of shard requests.

Costs can stem from:

- Query execution on each shard.
- Exact hit counting.
- Sorting and top-N collection.
- Aggregations.
- Fetching documents and `_source`.
- Inter-node networking.
- Result reduction on the coordinating node.

Reducing the number of participating shards can matter more than trimming a few response fields.

### 9.2. Routing and filters

If data is partitioned by tenant and the application knows the tenant ID, use routing during indexing and searching under the same routing scheme. This can reduce the number of shards queried.

Example:

~~~http
POST /orders/_search?routing=tenant-a
Content-Type: application/json

{
  "track_total_hits": false,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "paid" } }
      ]
    }
  }
}
~~~

Routing must align with how documents were indexed. Tenant filters must still be applied to ensure semantics and authorization. Do not pass untrusted client-supplied routing values directly.

### 9.3. Limiting concurrent shard requests

The Search API provides `max_concurrent_shard_requests` to cap concurrent shard requests per node for a single search request. It helps smooth fan-out and traffic bursts, though setting it too low can increase latency.

This knob must be benchmarked against shard counts, nodes, concurrency, and workload. Never raise batch indexing, search concurrency, and shard concurrency simultaneously without watching CPU, queues, and p95/p99.

### 9.4. pre_filter_shard_size

For multi-shard queries, `pre_filter_shard_size` can trigger a pre-filter phase to skip shards guaranteed to have no matches based on pre-checkable conditions. Effectiveness depends on query, shard count, routing, and metadata. It does not replace query filters or good schema design.

### 9.5. batched_reduce_size

When a request receives results from very many shards, the coordinating node must reduce the data. `batched_reduce_size` caps how many shard results are reduced at once to bound memory. Tuning it trades off between memory and latency; change it only after measuring on multi-shard clusters.

## 10. Request cache and query stability

### 10.1. Search request cache

The request cache can help repeated aggregation requests, especially when hits are unneeded. By default, the search request cache suits requests with `size=0`. Cached entries are invalidated when shards refresh and data changes.

Example request:

~~~http
POST /products/_search?request_cache=true
Content-Type: application/json

{
  "size": 0,
  "track_total_hits": false,
  "query": {
    "term": {
      "status": "published"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      }
    }
  }
}
~~~

Enable only when requests are stable and likely to repeat. Caching helps little if every request carries differing parameters or indices refresh continuously.

### 10.2. now and script params can reduce cache effectiveness

Queries using `now` or per-request varying parameters generate distinct cache keys or continuously changing results. For reports over closed days, compute fixed time boundaries in the application and pass explicit timestamps so repeated queries are easier to reuse.

Do not round timestamps solely for caching if business rules genuinely demand rolling windows. Data accuracy matters more than cache hit rates.

### 10.3. Request cache does not replace query cache

The request cache stores eligible search request results at the shard level. The query cache stores eligible filter/query context results per segment. The two caches have distinct semantics and usage conditions; do not conflate them into one concept.

## 11. Response components that typically drive cost

| Component | Potential impact | Control measure |
|---|---|---|
| Exact total hits | Keeps counting matching documents | `false` or threshold where appropriate |
| Large `size` | Fetches and serializes many documents | Fetch only hits needed by UI |
| Large `_source` | Increases I/O, parsing, and network | Source filtering or `docvalue_fields` |
| Highlighting | Analyzes fields and builds fragments | Highlight only essential fields |
| Explain | Computes and returns score details | Enable only for debugging |
| Profile | Collects detailed per-query-part timings | Use temporarily when diagnosing |
| High-cardinality aggregations | Increases CPU/memory and reduce work | Filter early, cap buckets, composite |
| Script scoring | Runs scripts over candidates | Narrow inner query, use `function_score` if sufficient |
| Nested queries / `inner_hits` | Adds nested and fetch work | Cap `inner_hits` and nested scope |
| Multi-field sorting | Reads/compares multiple sort values | Keep only essential sort keys |
| Many shards | Fan-out, networking, and reduce | Routing, index design, shard sizing |
| Large response metadata | JSON and network overhead | Select returned fields, `filter_path` |

A small response does not prove a query was cheap. For example, `size=1` may still evaluate millions of candidates to find the top document. Conversely, a simple query can run quickly while producing a huge response from returning large `_source` payloads.

## 12. Designing response contracts for application APIs

### 12.1. Do not use a single number for every state

An API can return a structure like:

~~~json
{
  "items": [],
  "page": {
    "size": 20,
    "has_more": true,
    "next_cursor": "opaque-signed-cursor"
  },
  "total": {
    "value": 1000,
    "relation": "gte",
    "exact": false
  },
  "execution": {
    "timed_out": false,
    "partial": false
  }
}
~~~

If `track_total_hits=false`, `total` can be `null`/omitted per contract rather than `value=0`. If `relation=gte`, `exact=false`. If `timed_out` or shard failures occur, `execution.partial` must reflect result status.

This is an illustrative application schema, not the default Elasticsearch response.

### 12.2. Handling statuses

| Elasticsearch response | How application API should interpret |
|---|---|
| `timed_out=false`, failed shards `0` | Search completed per reported shard status |
| `timed_out=true` | Results may be incomplete |
| failed shards `> 0` | Some shards failed to return successful results |
| `relation=eq` | Exact total within a completed request |
| `relation=gte` | Total is a lower bound |
| total unavailable | Total count unknown; do not set to `0` |
| `terminated_early=true` | Collection stopped early; do not treat hits/total/aggregations as complete |

If the application permits partial results, return an explicit flag and exclude them from exact reports. If business rules demand completeness, configure `allow_partial_search_results=false` and handle errors appropriately.

### 12.3. Cursors must be protected

Pagination cursors can hold PIT IDs, `search_after` values, query fingerprints, sort definitions, and tenant/session info. Clients should never be able to alter these values directly.

Sign or encrypt cursors, binding them to user/tenant and expiration. The backend must verify permissions on every request, even while a PIT is open. PIT is not an authorization mechanism.

## 13. REST lab: track_total_hits, timeout, and payload

This lab uses a dedicated index with dummy data. An HTTPS endpoint and API key with permissions to create indices, write documents, and search are required.

### 13.1. Preparation

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_search_response_009"
~~~

Do not commit API keys to Git or put secrets in URLs/logs. If an index with the same name exists, choose another lab name; do not delete indices whose ownership is unclear.

### 13.2. Create index and mapping

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "product_id": { "type": "keyword" },
        "title": { "type": "text" },
        "category": { "type": "keyword" },
        "status": { "type": "keyword" },
        "tenant_id": { "type": "keyword" },
        "price_minor": { "type": "long" },
        "description": { "type": "text" },
        "created_at": { "type": "date" }
      }
    }
  }'
~~~

### 13.3. Load sample documents

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_bulk?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @- <<'NDJSON'
{"index":{"_id":"p-001"}}
{"product_id":"p-001","title":"Tai nghe Bluetooth chống ồn","category":"audio","status":"published","tenant_id":"tenant-a","price_minor":1290000,"description":"Tai nghe không dây chống ồn chủ động, thời lượng pin dài và micro đàm thoại rõ.","created_at":"2026-11-28T10:00:00Z"}
{"index":{"_id":"p-002"}}
{"product_id":"p-002","title":"Tai nghe Bluetooth thể thao","category":"audio","status":"published","tenant_id":"tenant-a","price_minor":890000,"description":"Thiết kế nhẹ cho vận động, chống mồ hôi và kết nối ổn định.","created_at":"2026-11-27T10:00:00Z"}
{"index":{"_id":"p-003"}}
{"product_id":"p-003","title":"Loa Bluetooth mini","category":"audio","status":"published","tenant_id":"tenant-a","price_minor":450000,"description":"Loa di động nhỏ gọn cho bàn làm việc và chuyến đi.","created_at":"2026-11-26T10:00:00Z"}
{"index":{"_id":"p-004"}}
{"product_id":"p-004","title":"Tai nghe có dây","category":"audio","status":"draft","tenant_id":"tenant-a","price_minor":250000,"description":"Tai nghe có dây dùng cho học tập và gọi điện.","created_at":"2026-11-25T10:00:00Z"}
{"index":{"_id":"p-005"}}
{"product_id":"p-005","title":"Bàn phím cơ","category":"computer-accessories","status":"published","tenant_id":"tenant-a","price_minor":1590000,"description":"Bàn phím cơ có đèn nền và switch tactile.","created_at":"2026-11-24T10:00:00Z"}
{"index":{"_id":"p-006"}}
{"product_id":"p-006","title":"Tai nghe Bluetooth cao cấp","category":"audio","status":"published","tenant_id":"tenant-b","price_minor":2290000,"description":"Tai nghe cao cấp với âm thanh không gian và chống ồn.","created_at":"2026-11-23T10:00:00Z"}
{"index":{"_id":"p-007"}}
{"product_id":"p-007","title":"Tai nghe Bluetooth văn phòng","category":"audio","status":"published","tenant_id":"tenant-a","price_minor":1090000,"description":"Tai nghe cho cuộc gọi video, có micro khử nhiễu và đệm tai êm.","created_at":"2026-11-22T10:00:00Z"}
{"index":{"_id":"p-008"}}
{"product_id":"p-008","title":"Tai nghe gaming USB","category":"audio","status":"published","tenant_id":"tenant-a","price_minor":990000,"description":"Tai nghe gaming với micro và âm thanh định hướng.","created_at":"2026-11-21T10:00:00Z"}
NDJSON
~~~

If the bulk response has no errors and eight operations succeed, `_count` of the index is expected to be 8. The lab uses fixed IDs so re-running overwrites the same documents rather than creating duplicates.

### 13.4. Exact count

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 3,
    "track_total_hits": true,
    "query": {
      "term": {
        "status": "published"
      }
    },
    "_source": ["product_id", "title"]
  }'
~~~

There are 7 documents with `status=published` in the sample corpus, so if the request completes with no shard failures, `hits.total` is expected to be `value=7`, `relation=eq`. The response returns at most 3 documents because `size=3`.

### 13.5. Disabling total-hit tracking

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 3,
    "track_total_hits": false,
    "query": {
      "term": {
        "status": "published"
      }
    },
    "_source": ["product_id", "title"]
  }'
~~~

The result still returns up to three matching documents. Do not interpret an omitted total as zero matching documents.

### 13.6. Counting accurately up to a threshold

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 3,
    "track_total_hits": 5,
    "query": {
      "term": {
        "status": "published"
      }
    },
    "_source": ["product_id"]
  }'
~~~

With 7 published documents, the response total is expected to be `value=5`, `relation=gte`. This is a lower bound, not an exact total.

Try changing the threshold to 10: since hits are 7, the response is expected to be `value=7`, `relation=eq`.

### 13.7. Filtering tenant and status before returning results

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 10,
    "track_total_hits": 10,
    "query": {
      "bool": {
        "filter": [
          { "term": { "tenant_id": "tenant-a" } },
          { "term": { "status": "published" } }
        ]
      }
    },
    "_source": ["product_id", "title", "price_minor"]
  }'
~~~

Expect 6 documents belonging to `tenant-a` with `status` published. `p-004` is excluded for being `draft`; `p-006` is excluded for belonging to `tenant-b`. This represents business filtering and backend authorization; never rely on clients passing tenant IDs unchecked.

### 13.8. Shrinking payload with source filtering

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 3,
    "track_total_hits": false,
    "_source": ["product_id", "title", "price_minor"],
    "query": {
      "term": {
        "status": "published"
      }
    }
  }'
~~~

Compare with a request without `_source` filtering. The response omits long `description` fields. The hit set and match conditions remain identical.

### 13.9. Running aggregations only

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 0,
    "track_total_hits": false,
    "query": {
      "term": {
        "status": "published"
      }
    },
    "aggs": {
      "by_category": {
        "terms": {
          "field": "category"
        }
      }
    }
  }'
~~~

`hits.hits` has no documents because `size=0`, yet the aggregation still computes. In the sample corpus, the `audio` bucket holds matching published documents; `computer-accessories` holds the mechanical keyboard. Aggregation `doc_count` is the document count in each bucket, not total hit response size.

### 13.10. Testing timeout

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?timeout=1ms&allow_partial_search_results=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 10,
    "query": {
      "match_all": {}
    }
  }'
~~~

The small lab index may finish within 1 ms so `timed_out` might remain `false`. This is not a test forced to timeout; the goal is observing the `timed_out` field and understanding the response contract. Do not generate massive load on shared clusters just to force a timeout.

If a test environment runs a sufficiently heavy query and a timeout occurs, note `timed_out=true` and verify the application does not mark the results complete.

### 13.11. Testing terminate_after

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?terminate_after=1" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 10,
    "query": {
      "term": {
        "status": "published"
      }
    },
    "sort": [
      { "price_minor": "asc" },
      { "product_id": "asc" }
    ]
  }'
~~~

On a default single-shard lab index, Elasticsearch may stop after collecting one matching document and the response may report `terminated_early=true`. Because `terminate_after` applies before sorting, the returned document is not guaranteed to be the lowest-priced document across the entire published set.

Actual results depend on shard count, segment order, and data. Never use this example as a production query for exact top-N retrieval.

### 13.12. Taking part of the response with filter_path

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?filter_path=took,timed_out,_shards,hits.hits._id,hits.hits._source.product_id" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 3,
    "track_total_hits": false,
    "_source": ["product_id"],
    "query": {
      "term": {
        "status": "published"
      }
    }
  }'
~~~

`filter_path` makes the JSON response smaller. It does not replace reducing `size`, source filtering, or query optimization.

### 13.13. Cleaning up the lab index

Delete only once confirmed you created the index and no longer need it:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

This command deletes the entire index. Never run it on business or shared indices.

## 14. Java and Spring Data Elasticsearch integration

### 14.1. Designing API responses separate from Elasticsearch responses

You do not need to pass raw `SearchResponse` objects straight to the frontend. The backend can convert them into DTOs with explicit semantics:

~~~java
public record TotalHitsView(
    Long value,
    String relation,
    boolean exact
) {}

public record SearchExecutionView(
    boolean timedOut,
    boolean partial,
    boolean terminatedEarly
) {}

public record ProductSearchResponse<T>(
    List<T> items,
    TotalHitsView total,
    boolean hasMore,
    String nextCursor,
    SearchExecutionView execution
) {}
~~~

If `track_total_hits=false`, `total.value` should be `null` and `exact=false`. If `relation=gte`, `exact=false`. If `timed_out` or shard failures occur, `execution.partial=true` per API policy.

Never map unavailable totals to `0`; `0` means the query completed and matched zero documents, which differs completely from "counting not requested".

### 14.2. Configuring requests by need

Java API Client pseudocode:

~~~java
SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .size(20)
    .trackTotalHits(t -> t.enabled(false))
    .query(q -> q.match(m -> m
        .field("title")
        .query("tai nghe bluetooth")
    ))
    .source(src -> src.filter(f -> f
        .includes("product_id", "title", "price_minor")
    ))
);
~~~

Builder APIs vary by Java API Client version. The snippet illustrates the configuration goals: `size` limits returned hits, `trackTotalHits` disables exact counting, and source filtering bounds payloads. Verify the actual JSON request sent in your dependency version.

### 14.3. Handling total relation

Pseudocode:

~~~java
TotalHitsView toView(TotalHits totalHits) {
    if (totalHits == null) {
        return new TotalHitsView(null, null, false);
    }

    boolean exact = totalHits.relation() == TotalHitsRelation.Eq;

    return new TotalHitsView(
        totalHits.value(),
        totalHits.relation().jsonValue(),
        exact
    );
}
~~~

Method and enum names can vary across client versions. The invariants to preserve are:

- Missing total: total count unknown.
- `relation` `eq`: exact total.
- `relation` `gte`: total is a lower bound.

### 14.4. Handling timeouts and shard failures

After receiving a response, inspect:

- `timed_out`.
- `_shards.failed` and failure details.
- `terminated_early`.
- `hits.total.relation`.
- `took` and client elapsed time.

If the request throws an exception due to `allow_partial_search_results=false` or transport timeout, branch to error handling. Never catch all exceptions and return an empty list, as that disguises infrastructure failures as "no results".

### 14.5. Pagination with search_after

In cursor pagination:

1. Use `track_total_hits=false` if totals are unneeded.
2. Set an appropriate `size` and stable sort.
3. Extract sort values from the last hit returned to the client.
4. Sign a cursor containing query fingerprint, sort, PIT ID, and sort values.
5. Subsequent requests verify the cursor and pass `search_after`.
6. When using `size+1`, take the cursor from hit `pageSize`, not the extra hit.
7. Close PIT on completion or session expiration.

Spring Data Elasticsearch offers `Pageable`, `SearchHits`, and native query abstractions; PIT/`search_after` support varies by version. When granular semantics are needed, use the Java API Client in an adapter or native APIs supported by your Spring Data version. Do not assume `PageRequest` automatically translates to cursor pagination.

## 15. Measuring and optimizing within budgets

### 15.1. Separating query phase, fetch phase, and network

A search request can incur costs across multiple stages:

~~~text
Client request
   |
   v
Queue / coordinating node
   |
   v
Query phase on shards
   |-- Query matching
   |-- Sort / scoring
   |-- Total hit tracking
   |-- Aggregations
   |
   v
Reduce shard results
   |
   v
Fetch phase
   |-- Load requested fields
   |-- Highlight / source extraction
   |
   v
Serialize response
   |
   v
Network -> Application -> UI
~~~

`took` primarily reflects Elasticsearch search processing time, whereas client elapsed time covers many additional components. Measure both to pinpoint bottlenecks.

### 15.2. Benchmark matrix

| Run | track_total_hits | size | _source | Goal |
|---|---|---:|---|---|
| A | `true` | 20 | Full | Exact count baseline |
| B | `false` | 20 | Full | Measure total-hit tracking cost |
| C | `1000` | 20 | Full | Measure threshold |
| D | `false` | 20 | Select 3 fields | Measure payload/fetch |
| E | `false` | 0 | No hits needed | Measure aggregation-only |
| F | `false` | 21 | Select 3 fields | Infinite scroll `has_more` |

Keep query, corpus, mapping, shards, concurrency, and workload identical. Run warm-ups, repeat multiple times, and record median/p95/p99. Never change `track_total_hits`, `size`, source filtering, and shard counts simultaneously and guess which factor drove an improvement.

### 15.3. Metrics to monitor

| Metric | Why needed |
|---|---|
| Elasticsearch `took` | Search processing time reported by the cluster |
| Client end-to-end latency | Actual time the application waited |
| `timed_out` rate | Rate of timed-out searches |
| Shard failure rate | Rate of responses missing shards |
| Total relation distribution | Share of `eq`/`gte`/no total |
| Response bytes | Actual payload transferred over network |
| Hits returned | Actual documents returned |
| Aggregation latency | Separate aggregation cost |
| CPU / heap / GC | Node pressure |
| Search queue / rejections | Load absorption capacity |
| PIT open count / lifetime | Snapshot retention cost |
| `has_more` ratio | How often users continue paginating |

### 15.4. Setting per-endpoint budgets

No single configuration fits every endpoint:

| Endpoint | Total-hit policy | Response policy | Timeout / partial policy |
|---|---|---|---|
| Search box | `false` | Small `size`, minimal source | Short timeout, UX tolerates labeled partial |
| Infinite scroll | `false` | `size+1`, cursor | PIT and cleanup |
| Admin table | Threshold or `true` | Table-facing fields | May demand higher completeness |
| Dashboard | `false` if aggregations suffice | `size=0`, bounded buckets | Cache where appropriate |
| Reconciliation report | `true` or Count API | Essential data only | Partial unacceptable |
| Debug endpoint | Per goal | Bounded Explain/Profile | Controlled use only |

Budgets should align with SLAs, shard counts, index sizes, concurrency, and required business precision.

## 16. Common mistakes

| Symptom | Possible cause | Resolution |
|---|---|---|
| UI shows 10,000 as an exact total | `relation` `gte` ignored | Read both `value` and `relation` |
| `track_total_hits=false` yet app reports 0 | Missing total mapped to zero | Represent total as unknown/`null` |
| `size=10` yet query stays slow | Broad candidates, exact count, sort, or aggregations | Optimize inner query/filters, total tracking, and shards |
| `timed_out=true` yet UI says no more results | Timeout flag not checked | Mark partial, offer retry |
| HTTP 200 yet missing shard data | App only checked HTTP status | Inspect `_shards.failed` and `failures` |
| `terminate_after` returns wrong top hits | Stops before sorting | Do not use when exact top-N is required |
| `terminate_after` fails to cap whole request | Confused per-shard with global | Account for shard count and semantics |
| `size=0` yet aggregation stays slow | Aggregation must scan full matching set | Filter early, cap buckets, benchmark |
| `filter_path` expected to speed queries greatly | Confused response filtering with execution filtering | Reduce payload and optimize queries separately |
| Source filtering shrinks payload yet fetch stays costly | `_source` still decoded to extract fields | Use `docvalue_fields` when fields qualify |
| Count API treated as free | Still must identify matching documents | Bound queries and monitor latency |
| Timeout raised repeatedly | Underlying query/shard/node bottleneck unaddressed | Profile, cut fan-out and candidates |
| PIT holds resources too long | Unclosed or excessive `keep_alive` | Cleanup and limit sessions |
| `has_more` wrong on last page | Not using `size+1` or wrong cursor | Use `pageSize+1` and cursor of last returned hit |

### 16.1. Diagnostic sequence

1. Check whether the request enables exact totals.
2. Check `size` and the number of participating shards.
3. Inspect `timed_out`, `_shards.failed`, and `terminated_early`.
4. Verify `hits.total` `relation`.
5. Isolate query-only cost from aggregations and fetch.
6. Trim `_source`, highlights, and unneeded response fields.
7. Measure `took`, client elapsed time, and response bytes.
8. Temporarily use the Profile API to isolate query bottlenecks if needed.
9. Inspect routing, shard fan-out, queues, CPU, heap, and disk.
10. Confirm the application never turns partial/unknown into complete/zero.

## 17. Self-check exercises

1. Distinguish document count in `hits.hits` from `hits.total`.
2. What does `relation=gte` mean? Why must `value` never be shown as an exact total?
3. When should you select `track_total_hits=false`, `true`, and an integer?
4. If `size=20` and total hits are 100,000, how many documents does the response return?
5. Why does `track_total_hits=false` not make aggregations free?
6. How does `timeout` differ from `terminate_after`?
7. Why does `timed_out=true` not prove a query has zero results?
8. What does `allow_partial_search_results=false` mean for APIs needing complete results?
9. Does `terminate_after` apply per shard or across the whole request?
10. Why can `terminate_after` make sorted top-N inaccurate?
11. How does `_source` filtering differ from `filter_path`?
12. When should `docvalue_fields` be used?
13. Why can `size=0` still execute expensive aggregations?
14. How do the Count API and `cardinality` aggregation differ?
15. Design `has_more` using `size+1` for page size 20; which hit supplies the cursor?
16. Why is PIT needed when the index changes during `search_after`?
17. If a request has `timed_out=true` but returns 10 hits, how should the API report execution state?
18. Design a benchmark comparing exact count, threshold, and disabled total tracking on the same query.
19. Which metrics help distinguish query phase, fetch phase, and network bottlenecks?
20. A dashboard needs only order counts by status; propose a search request that minimizes payload and avoids unnecessary total hit counting.

## 18. Pre-production checklist for search responses

- [ ] Determined whether the endpoint genuinely requires exact hit totals.
- [ ] `track_total_hits` explicitly set: `false`, `true`, or threshold.
- [ ] Application reads `hits.total.value` together with `relation`.
- [ ] Unavailable totals are never turned into `0`.
- [ ] `relation` `gte` is displayed as a lower bound.
- [ ] `size` requests only as many hits as the UI renders.
- [ ] Infinite scroll uses `size+1` or a cursor with explicit semantics.
- [ ] Cursors extract sort values from the last returned hit, never the extra hit.
- [ ] Deep pagination uses `search_after` and PIT when snapshots are needed.
- [ ] Timeouts configured per endpoint budget.
- [ ] Application checks `timed_out` and shard failures.
- [ ] Partial results carry a dedicated status, never masquerading as complete results.
- [ ] `terminate_after` used only when early-stop semantics are acceptable.
- [ ] `terminate_after` never used for exact counts, exact top-N, or complete reports.
- [ ] `_source` filtering/`fields` scoped to UI needs.
- [ ] `docvalue_fields` used only with doc-values-capable fields.
- [ ] `filter_path` not mistaken for query execution optimization.
- [ ] Aggregations use `size=0` when hits are unneeded and enforce bucket limits.
- [ ] Count API used for count-only endpoints where suitable.
- [ ] Cardinality not treated as an exact distinct count.
- [ ] Shard fan-out, routing, and concurrency measured.
- [ ] Request cache enabled only for reusable requests.
- [ ] Metrics exist for `took`, client latency, response bytes, timeouts, and shard failures.
- [ ] Tests cover `relation` `eq`/`gte`, unknown total, timeouts, partial, and `terminated_early`.

## 19. Official references

- [Elasticsearch — Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search): `track_total_hits`, `timeout`, `terminate_after`, `size`, `routing`, and search parameters.
- [Elasticsearch — Search your data](https://www.elastic.co/docs/solutions/search): queries, responses, and searching techniques.
- [Elasticsearch — Paginate search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results): `from/size`, `search_after`, and PIT.
- [Elasticsearch — Count API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-count): counting documents matching a query.
- [Elasticsearch — Search request cache](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/shard-request-cache): caching conditions and invalidation behavior.
- [Elasticsearch — Doc values](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values): columnar field reading.
- [Elasticsearch — Search profile](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile): analyzing per-shard query cost.
- [Elasticsearch — Search settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/search-settings): settings controlling search and partial results.

**Takeaway:** `track_total_hits` controls counting depth, `timeout` limits processing duration, and `terminate_after` stops collection early per shard. `size` limits only returned hits; source filtering and `filter_path` trim responses at two different layers. API designs must preserve the semantics of totals, timeouts, and partial results, especially when implementing infinite scroll or PIT + `search_after`.
