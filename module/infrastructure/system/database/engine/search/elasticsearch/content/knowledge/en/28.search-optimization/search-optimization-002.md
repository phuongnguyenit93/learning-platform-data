# Query Cache, Shard Request Cache, and Filesystem Cache in Elasticsearch

A dashboard may repeat the same status and region filters across hundreds of thousands of orders. Another report may run the same daily aggregation every minute. Any search query must also read Lucene segments from storage. Elasticsearch and the operating system provide multiple cache layers to reduce work that would otherwise be recomputed or re-read.

The three commonly discussed layers are the **node query cache**, **shard request cache**, and **filesystem cache**. They store different things: the query cache holds the results of filter queries per segment; the request cache holds search results at the shard level; and the filesystem cache holds data pages of index files in OS-managed memory.

This lesson belongs to the **Search Optimization** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, and document analysis—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search—along with shard management, query optimization, security, backups, and Java/Spring Data Elasticsearch integration. This content focuses on how the three cache layers work, choosing the right cache for a workload, tracking hits/misses, and avoiding tuning that degrades overall performance.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the node query cache, shard request cache, and filesystem cache.
2. Explain how the query cache stores filter results per Lucene segment.
3. Identify query context vs. filter context in Query DSL.
4. Explain how the request cache stores search results at the shard level.
5. Use `request_cache` and `preference` for dashboards with repeated queries.
6. Understand why refreshes can invalidate the effectiveness of the request cache.
7. Explain the role of the OS page cache for Lucene index files.
8. Interpret hit count, miss count, evictions, and memory size.
9. Optimize query shape, refresh interval, and memory for your workload.
10. Design benchmarks to determine which cache actually helps.

## 2. Three Cache Layers Solve Three Kinds of Work

Elasticsearch does not have a single cache storing every search result. Each layer operates at a different scope and stores different data.

| Cache | What Does It Store? | Scope | Most Useful When |
|---|---|---|---|
| Node query cache | Matching document set for a filter query on a segment | Node, with entries tied to Lucene segments | The same filter is reused repeatedly |
| Shard request cache | Result of a search request on a shard | Shard copy on a node | The same aggregation/search request runs repeatedly |
| Filesystem cache | Byte pages of Lucene files on the filesystem | Operating system and node | Multiple queries re-read the same segment/index files |

For example:

- The query cache can hold the result of the `status=paid` filter so many different queries can reuse it.
- The request cache can hold the result of a revenue-by-category aggregation for the same request.
- The filesystem cache can keep Lucene segment pages in RAM so other queries avoid reading from storage again.

The layers can reinforce one another in the same workload. If the request cache hits, the shard can return the stored result without re-executing the entire search; if the request cache misses, the query cache and filesystem cache can still speed up the underlying execution.

## 3. What Is the Node Query Cache?

The node query cache stores the results of queries running in **filter context**. Results are represented as matching document sets per Lucene segment. The query cache is managed at the node level and shared across shards on that node.

When an eligible filter query is used repeatedly, Elasticsearch can cache its matching document set. The next time that same filter is applied to the corresponding segment, Elasticsearch can reuse the cached result instead of re-evaluating the query against every document.

Example filter:

~~~json
{
  "term": {
    "status": "paid"
  }
}
~~~

If the `status=paid` filter is used frequently on the same segments, the query cache can make subsequent queries faster.

### 3.1. The Query Cache Stores Results per Segment

A Lucene index is divided into segments. The query cache does not store one single document set for the whole index; each entry is tied to the segment it describes.

This has several implications:

- The same filter can have separate entries for different segments.
- New segments do not have cache entries yet and must be evaluated on query.
- When segments are merged and removed, entries tied to the old segments are no longer useful.
- The cache is managed automatically; the application does not build per-segment keys.

### 3.2. The Query Cache Does Not Store Full Search Responses

The query cache does not store hit lists, aggregation trees, or complete JSON responses. It stores filter query results so query execution can reuse them.

A request can use the query cache for a filter clause and still need to compute scoring, sorting, or aggregations. Thus, a query cache hit does not mean the entire request returns without further processing.

### 3.3. Cache Admission and Eviction

Elasticsearch automatically decides which queries are worth caching based on usage frequency and segment/query criteria. Not every filter query is cached on its very first run. The cache has a memory limit and uses eviction to make room for other entries.

Filters whose values change constantly, repeat rarely, or run only once generally do not benefit much. The cache is not a place to force every query to be stored.

## 4. Filter Context Lets the Query Cache Take Effect

Query DSL has two important contexts:

- **Query context**: evaluates how well a document matches and contributes to `_score`.
- **Filter context**: only determines whether a document matches; does not compute a relevance score for that clause.

The query cache focuses on queries running in filter context.

Example using `bool.filter`:

~~~http
GET /orders/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "paid"
          }
        },
        {
          "term": {
            "region": "north"
          }
        }
      ]
    }
  }
}
~~~

The two clauses `status` and `region` do not need relevance scoring, so they belong in `filter`. If they are used repeatedly, they can qualify for the query cache.

If text ranking is needed, keep the text search in query context and place data-narrowing conditions in `filter`:

~~~http
GET /orders/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "description": "wireless headphones"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "paid"
          }
        },
        {
          "term": {
            "region": "north"
          }
        }
      ]
    }
  }
}
~~~

`match` contributes relevance scores to the results; `status` and `region` narrow the document set. This split preserves intended relevance scoring while enabling filter reuse.

### 4.1. Do Not Move Every Query Into Filter

Filters do not compute scores. If the application needs relevance scores for ranking, do not move text search clauses into `filter` merely for caching. Use query context for conditions needing scoring and filter context for purely boolean conditions.

## 5. What Is the Shard Request Cache?

The shard request cache stores the results of search requests at the shard level. When the same request arrives at the same shard copy and the cache entry is still valid, the shard can return the cached result rather than re-executing the search over the data.

The request cache is especially useful for:

- Dashboards repeatedly running the same aggregations.
- Summary reports that do not need a list of hits returned.
- Statistical queries on indices that change infrequently.
- Search requests with stable bodies and parameters.

Unlike the query cache, the request cache stores results at the request/shard level. It can bypass repeating multiple steps of query processing, aggregations, and response calculation on the shard.

### 5.1. Defaults Favor `size: 0` Requests

By default, Elasticsearch only caches search requests with `size: 0`. These requests do not return document hits and are typically used for aggregations or statistics.

Example:

~~~http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "orders_by_region": {
      "terms": {
        "field": "region"
      }
    }
  }
}
~~~

If the request is repeated and the shard has not refreshed since the previous run, the request cache can return the stored aggregation result.

### 5.2. Caching Requests That Return Hits

You can request caching for search requests that return hits using the `request_cache=true` parameter:

~~~http
GET /orders/_search?request_cache=true
{
  "size": 20,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "sort": [
    {
      "order_date": {
        "order": "desc"
      }
    }
  ]
}
~~~

Enable this only for requests likely to repeat with stable results. Requests returning hits can change frequently, especially on actively ingested indices, so the cache may be invalidated before it is reused.

### 5.3. Enabling or Disabling the Request Cache

Request parameters:

- `request_cache=true`: request using the request cache for this request.
- `request_cache=false`: do not use the request cache for this request.

You can also control it at the index level via settings:

~~~http
PUT /orders/_settings
{
  "index.requests.cache.enable": true
}
~~~

The index-level setting enables or disables request caching capability for the index. Individual requests can still opt out when needed.

## 6. What Causes Request Cache Hits or Misses?

The request cache is only useful if requests repeat closely enough and the shard copy holds a valid cache entry.

Key factors:

- Stable request body: changing queries, aggregations, sorts, or values in the body can produce a different cache key.
- Stable shard copy: the request must land on a shard copy that holds the cache entry.
- Shard data has not refreshed: a refresh invalidates the shard's request cache.
- Cacheable request: certain request patterns, such as dynamic time expressions using `now`, are not suited for caching.
- Entry has not been evicted due to memory pressure.

### 6.1. Using Fixed Time Boundaries

A dashboard sending `gte: now-24h` on every run has a condition that changes with the current clock. Requests using `now` are not cached by the request cache as stable results.

If a report can use a fixed time window, send absolute values:

~~~http
GET /orders/_search?request_cache=true&preference=orders-dashboard
{
  "size": 0,
  "query": {
    "range": {
      "order_date": {
        "gte": "2026-11-28T00:00:00Z",
        "lt": "2026-11-29T00:00:00Z"
      }
    }
  },
  "aggs": {
    "revenue_by_region": {
      "terms": {
        "field": "region"
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
~~~

When resending the same body and same `preference`, the request has a chance to hit the cache entry if the shard has not refreshed and the entry still exists.

### 6.2. Using a Stable `preference`

By default, search requests may be routed to different shard copies. The request cache lives on each shard copy on a node, so a subsequent run hitting another replica might not find the entry created earlier.

A `preference` parameter with a stable string, such as `preference=orders-dashboard`, helps route requests sharing that preference to the same shard copies unless the cluster state changes. This can improve cache locality.

`preference` does not make data immutable and does not prevent refresh invalidation. It only helps repeated requests reach the same shard copies.

## 7. How Does Refresh Affect the Request Cache?

The request cache stores results based on shard data at the time the request ran. When a shard refreshes and opens a new searcher, the searchable content changes; Elasticsearch invalidates the request cache entries for that shard.

This is particularly important for continuously written indices:

- Frequent ingestion creates new changes.
- Refreshes invalidate old request cache entries.
- Dashboards may miss the cache heavily if requests arrive between refreshes.

On indices that change rarely or are read-only, the request cache typically has higher hit potential because shards do not refresh continuously.

### 7.1. Adjusting the Refresh Interval

You can increase `refresh_interval` to reduce refresh frequency, at the cost of new documents taking longer to become visible in search.

Example:

~~~http
PUT /orders/_settings
{
  "index": {
    "refresh_interval": "30s"
  }
}
~~~

Do not apply this value blindly to every index. Choose `refresh_interval` based on search visibility requirements, ingest throughput, and dashboard cadence. For data requiring near-real-time visibility, a long refresh interval may be unacceptable.

### 7.2. Read-Only Indices

Historical indices that have stopped ingesting are strong candidates for the request cache. Without new refreshes, repeated requests can reuse cached entries longer, provided entries are not evicted and requests still route to the corresponding shard copies.

## 8. Filesystem Cache and OS Page Cache

Elasticsearch uses Lucene to store indices. Lucene reads segment files from the filesystem; the operating system can retain previously read data pages in RAM's **page cache**.

The filesystem cache does not store query or aggregation results. It caches file contents so subsequent reads can be served from RAM instead of storage.

For example:

- Query A reads the term dictionary and postings from a segment.
- Those file pages are retained by the OS in the page cache.
- Query B reading the same file regions can be served from RAM.
- Query C with different conditions that still accesses those segments can also benefit.

That is why the filesystem cache helps many query types even when query bodies differ.

### 8.1. The Page Cache Lives Outside the JVM Heap

The page cache is managed by the operating system, not allocated directly as heap cache by Elasticsearch. RAM left over after allocating the JVM heap is available for the filesystem cache.

If nearly all RAM is assigned to the JVM heap, the OS lacks memory to cache index files. Queries may then have to read from storage far more often.

A common starting rule of thumb is dedicating roughly half of RAM to the heap and the rest to the OS/page cache. This is not a mandatory ratio: consider container memory limits, workload, index size, heap pressure, and actual resources.

### 8.2. Segments and the Page Cache

Lucene segments are largely immutable once created. Queries reading the same segments repeatedly can benefit from the page cache. When merges create new segments, old files can be deleted once no readers use them; pages of the old files are gradually reclaimed by the OS.

After a node restart or shard relocation, the page cache may be cold. Initial queries can be slower than later ones as the OS reads data from storage.

### 8.3. No Elasticsearch API Manages the Page Cache Like the Query Cache

The page cache is managed by the OS. Elasticsearch does not expose a setting like `request_cache` to toggle the page cache per index. You need to monitor RAM, I/O, and filesystems at the OS level.

On Linux, tools such as `free`, `vmstat`, `iostat`, or infrastructure monitoring agents help inspect memory pressure and storage I/O. Elasticsearch's Nodes Stats API provides general filesystem and I/O visibility:

~~~http
GET /_nodes/stats/fs,os,process
~~~

Do not infer a page cache hit ratio from a single field in Elasticsearch node stats; combine OS metrics with query benchmarks.

## 9. Detailed Comparison of the Three Caches

| Criterion | Node query cache | Shard request cache | Filesystem cache |
|---|---|---|---|
| Cache unit | Filter result per segment | Search request result per shard | File data pages |
| Contents | Bitset/matching document set | Shard-level search result | Bytes of Lucene index files |
| Managed by | Elasticsearch | Elasticsearch | Operating system |
| Scope | Node, entries tied to segments | Shard copy on node | OS/node |
| Benefit condition | Eligible filter context used repeatedly | Identical request, shard not refreshed | File pages accessed repeatedly |
| Common invalidation | Segment merge/close, eviction | Refresh, shard/mapping changes, eviction | OS page reclaim under memory pressure, deleted/unused files, or node restart |
| Ideal workload | Repeated filters | Repeated dashboards/aggregations | Queries reading the same index files |
| Configuration | Node/index query cache settings | Index/request settings | RAM and OS/storage |

Do not compare hit ratios across the three caches as if they measure the same thing. A query cache hit means a filter result was reused; a request cache hit means a shard response was reused; a page cache hit means file bytes were served from RAM.

## 10. Preparing a Practice Index

Create an `orders` index with fields suited for filtering, sorting, and aggregations:

~~~http
PUT /orders
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 1,
    "refresh_interval": "30s",
    "index.requests.cache.enable": true,
    "index.queries.cache.enabled": true
  },
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "region": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "amount": {
        "type": "double"
      },
      "order_date": {
        "type": "date"
      },
      "description": {
        "type": "text"
      }
    }
  }
}
~~~

In the lab, a 30-second refresh interval makes it easier to observe refresh effects on the request cache. In production, choose an interval matching data freshness requirements.

Add sample data:

~~~http
POST /_bulk?refresh=true
{"index":{"_index":"orders","_id":"o-100"}}
{"order_id":"o-100","status":"paid","region":"north","category":"headphones","amount":1250000,"order_date":"2026-11-28T10:00:00Z","description":"Wireless headphones"}
{"index":{"_index":"orders","_id":"o-101"}}
{"order_id":"o-101","status":"pending","region":"south","category":"speakers","amount":850000,"order_date":"2026-11-28T11:00:00Z","description":"Portable speaker"}
{"index":{"_index":"orders","_id":"o-102"}}
{"order_id":"o-102","status":"paid","region":"north","category":"earbuds","amount":450000,"order_date":"2026-11-28T12:00:00Z","description":"Bluetooth earbuds"}
{"index":{"_index":"orders","_id":"o-103"}}
{"order_id":"o-103","status":"paid","region":"west","category":"headphones","amount":1750000,"order_date":"2026-11-28T13:00:00Z","description":"Noise cancelling headphones"}
{"index":{"_index":"orders","_id":"o-104"}}
{"order_id":"o-104","status":"cancelled","region":"south","category":"accessories","amount":120000,"order_date":"2026-11-28T14:00:00Z","description":"Protective case"}
~~~

The bulk request uses `refresh=true` so the lab immediately sees the data after loading. Avoid using `refresh=true` per document in high-throughput production workloads.

## 11. Practicing With the Query Cache

To observe the query cache, run a filter in filter context multiple times on the same segments. In this example, disable the request cache to focus on query execution:

~~~http
GET /orders/_search?request_cache=false
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "paid"
          }
        },
        {
          "term": {
            "region": "north"
          }
        }
      ]
    }
  },
  "sort": [
    {
      "order_date": {
        "order": "desc"
      }
    }
  ]
}
~~~

Run the request repeatedly. If the filter qualifies for caching, Elasticsearch can reuse the filter result per segment. The query cache is automatic; there is no separate command to force a specific filter to be cached.

### 11.1. Inspecting Index Query Cache Stats

~~~http
GET /orders/_stats/query_cache
~~~

### 11.2. Inspecting Node Query Cache Stats

~~~http
GET /_nodes/stats/indices/query_cache
~~~

Inspect fields such as:

- `hit_count`: number of successful cache hits.
- `miss_count`: number of lookups finding no matching entry.
- `cache_size` or `cache_count`: current entry count depending on response/version.
- `memory_size_in_bytes`: memory currently used.
- `evictions`: number of entries evicted from the cache.

Read stats over a time interval and realistic workload. In a tiny lab, hit counts might not rise immediately because segments are too small, queries have not repeated enough, or the query does not meet caching criteria.

## 12. Practicing With the Shard Request Cache

Create an aggregation request with `size: 0` and a stable body:

~~~http
GET /orders/_search?request_cache=true&preference=orders-dashboard
{
  "size": 0,
  "query": {
    "range": {
      "order_date": {
        "gte": "2026-11-28T00:00:00Z",
        "lt": "2026-11-29T00:00:00Z"
      }
    }
  },
  "aggs": {
    "orders_by_region": {
      "terms": {
        "field": "region"
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
~~~

Send the request repeatedly with the same body and preference. While the cache entry stays valid, the shard can return the cached result.

### 12.1. Inspecting the Request Cache

~~~http
GET /orders/_stats/request_cache
GET /_nodes/stats/indices/request_cache
~~~

Common fields to inspect:

- `hit_count`: request cache hits.
- `miss_count`: request cache misses.
- `memory_size_in_bytes`: memory used.
- `evictions`: entries evicted from the cache.

Next, index another document or wait for a refresh, then run the request again. The shard's request cache entry may be invalidated, causing misses to rise.

### 12.2. Comparing `request_cache=true` and `false`

Run the same request with:

- `request_cache=true`
- `request_cache=false`

Compare latency and cache stats over multiple iterations. Do not conclude from a single run because the first run is also affected by a cold filesystem cache, JVM warm-up, shard relocation, and other system factors.

## 13. Monitoring and Interpreting Cache Statistics

You can inspect both caches at the node level:

~~~http
GET /_nodes/stats/indices/query_cache,request_cache
~~~

Or at the index level:

~~~http
GET /orders/_stats/query_cache,request_cache
~~~

### 13.1. Hit Count and Miss Count

`hit_count` increases when a request/query finds and reuses a cache entry. `miss_count` increases when no matching entry exists or the entry is invalid.

Hit ratio can be estimated using deltas over an observation interval:

\[
hit\ ratio = \frac{\Delta hits}{\Delta hits + \Delta misses}
\]

Use deltas rather than dividing cumulative totals since node boot, because node restarts or cache clears can reset or alter counters.

### 13.2. Evictions

Rising evictions can indicate memory pressure on the cache or many entries competing for space. However, evictions do not automatically prove you need to increase cache size. First determine:

- Which cache is experiencing evictions?
- Does the workload repeat enough?
- Are there too many distinct query bodies/filters?
- Is the node under heap pressure or high GC?
- Would growing the cache take RAM away from something more important?

### 13.3. Memory Size

`memory_size` shows how much memory the cache is consuming at the time of measurement. Compare it against heap pressure, GC, request latency, and the number of shards on the node. A larger cache does not always mean faster queries.

## 14. Optimizing the Query Cache

### 14.1. Put Non-Scoring Conditions in `filter`

Use `bool.filter` for status, tenant, region, category, and time ranges when those clauses only narrow documents.

~~~http
GET /orders/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "description": "wireless headphones"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "paid"
          }
        },
        {
          "term": {
            "region": "north"
          }
        }
      ]
    }
  }
}
~~~

Do not move clauses that require relevance scoring into `filter` just to increase caching.

### 14.2. Use Appropriate Mappings

Filters are typically used for exact matches, so fields like `status`, `region`, and `category` are usually suited to `keyword`. Numeric/date fields suit range filters. Avoid filtering on `text` fields if semantics require exact values; consider a `keyword` multi-field and explicit mappings.

### 14.3. Favor Reusable Filters

Filters on fixed statuses or tenants shared across many requests have better reuse potential than filters containing random user IDs or values appearing only once.

However, do not alter business semantics just to force caching. Optimize only conditions that are genuinely reusable.

### 14.4. Do Not Increase the Query Cache Blindly

The node setting `indices.queries.cache.size` controls the query cache size limit per Elasticsearch configuration. Default values and behavior may vary by version. Before increasing it:

1. Measure query cache hits, misses, and evictions.
2. Check heap pressure and GC.
3. Verify whether the workload actually has repeated filters.
4. Make incremental changes in a test environment.
5. Compare latency and heap after the change.

You can disable the query cache for a specific index using `index.queries.cache.enabled`, but do so only after proving the cache offers no benefit or incurs unnecessary overhead:

~~~http
PUT /ephemeral-events/_settings
{
  "index.queries.cache.enabled": false
}
~~~

## 15. Optimizing the Shard Request Cache

### 15.1. Design Stable Requests

- Use identical bodies across runs.
- Use `size: 0` for dashboards needing only aggregations.
- Avoid `now` if results must be cached.
- Pass fixed time boundaries for each reporting window.
- Use a stable `preference` to improve routing to the same shard copies.
- Avoid setting `request_cache=true` for arbitrary ad-hoc queries.

### 15.2. Use the Request Cache for Suitable Dashboards

Daily, weekly, or monthly summary dashboards often issue repeated requests. If the source data changes infrequently, the request cache can reduce aggregation computation time.

For real-time dashboards where data refreshes continuously and time windows shift every second, the cache may miss frequently. Consider separating stable historical statistics from real-time data.

### 15.3. Request Cache Memory Limits

The node setting `indices.requests.cache.size` controls memory allocated to the request cache. The default is typically small relative to the heap; check your running version's default before tuning.

If the request cache has many evictions alongside a low hit ratio, the issue may be non-repeating requests rather than an undersized cache. Growing the cache in that case only increases heap usage.

### 15.4. Refresh Frequency and the Request Cache

Increasing `refresh_interval` helps the request cache retain entries longer, but slows how quickly new documents appear in search. Balance freshness against cache reuse according to your application's SLA.

## 16. Optimizing the Filesystem Cache

The filesystem cache is not controlled via query cache or request cache settings. Optimization primarily comes down to node resources and index file access patterns.

### 16.1. Leave Enough RAM for the OS

Do not assign all RAM to the JVM heap. The heap needs enough room for indexing, search, metadata, and JVM structures; the remaining RAM lets the OS cache Lucene files.

Dedicating roughly 50% of RAM to the heap is a common starting point, not a rigid rule. In containers, calculate based on the memory limit actually granted to the process, not just the host's physical RAM.

### 16.2. Storage and I/O

The filesystem cache cannot fully compensate for slow storage when data is not yet in RAM. Monitor:

- Volume read latency and IOPS.
- Segment read throughput.
- Memory pressure and page reclaim.
- Page faults and OS cache behavior.
- Search latency after restarts or relocations.

### 16.3. Warm-Up After Restarts

After a node restarts, the page cache may not hold frequently accessed file pages yet. Initial queries may be slower. As the workload reads repeatedly, the OS brings needed pages back into RAM.

Do not run a heavy warm-up workload that disrupts production. If warm-up is needed, choose representative queries and a controlled rate.

### 16.4. Do Not Confuse the Filesystem Cache With Fielddata

Fielddata is an in-heap data structure maintained by Elasticsearch to support certain operations on `text` fields; the filesystem/page cache is an OS-level file cache. They differ in scope, purpose, and monitoring.

Do not enable fielddata on `text` fields thinking it improves the page cache or request cache. For string aggregations or sorting, use an appropriate `keyword` field.

## 17. Cache Invalidation and Clearing Caches

Caches are only useful while entries remain valid.

| Cache | Common Reasons Entries Become Invalid |
|---|---|
| Query cache | Segment merged/closed, entry evicted, or query/segment no longer eligible |
| Request cache | Shard refresh, mapping/shard changes, or entry evicted |
| Filesystem cache | OS reclaims pages under memory pressure, files deleted/unused, or node restart |

### 17.1. Refresh and Segment Merge

A refresh opens a new searcher so searches see newly refreshed changes. The shard's request cache is invalidated because previous search results no longer represent the shard's updated contents.

The query cache is tied to segments; when segments merge and old segment files are no longer used, corresponding entries lose usefulness. New segments must be evaluated and may be cached once queries run frequently enough.

### 17.2. Clearing Elasticsearch Caches

Elasticsearch provides a Clear Cache API for certain Elasticsearch-managed caches. For example:

~~~http
POST /orders/_cache/clear?query=true&request=true
~~~

Use this only for targeted testing or specific operational tasks. Clearing caches forces subsequent requests to recompute and can cause temporary latency spikes.

The Clear Cache API does not clear the OS page cache. The page cache is managed by the operating system.

## 18. Benchmarking Caches Properly

Do not evaluate caching simply by running one query twice and comparing times. Results are also affected by JVM warm-up, filesystem cache, shard placement, network, concurrent load, and refreshes.

Benchmarking workflow:

1. Pick a representative workload: repeated filters, dashboard aggregations, and segment-reading queries.
2. Record the query body, index, shard count, and request parameters.
3. Measure a reproducible cold-cache baseline.
4. Run multiple loops of the same requests.
5. Track query cache/request cache hits, misses, and evictions.
6. Measure p50, p95, p99 latency, throughput, CPU, heap, and disk I/O.
7. Change one variable at a time: filter shape, preference, refresh interval, or cache size.
8. Verify data freshness after changing `refresh_interval`.
9. Repeat under production-like concurrency.
10. Keep a configuration only when improvements are measurable and do not degrade other metrics.

### 18.1. Measure Deltas Instead of Cumulative Totals

Capture cache stats at the start and end of the benchmark. Compute hit/miss/eviction deltas over the measurement window. This avoids misleading conclusions from totals accumulated over hours or across restarts.

### 18.2. Isolate Cache Layers During Analysis

If the request cache hits, you cannot use that result to claim the query cache is faster. If the page cache is already warm, you cannot credit the entire improvement to the query cache.

To isolate a layer:

- Disable the request cache in queries benchmarking the query cache.
- Keep shard copies and datasets identical across comparisons.
- Track query cache stats separately.
- Use a steady read workload to observe the filesystem cache.
- Avoid clearing all caches between runs if your goal is simulating real workloads.

## 19. Common Mistakes

**Mistake 1 — Thinking the query cache stores full search responses.** It stores filter query results per segment; the request cache stores shard-level search results.

**Mistake 2 — Putting all conditions in `must`.** Clauses not needing scoring belong in filter context when semantics allow.

**Mistake 3 — Thinking every filter is cached.** Elasticsearch decides whether a query/segment qualifies and has sufficient usage frequency.

**Mistake 4 — Using the request cache for constantly changing requests.** Varying bodies, `now`, or frequent shard refreshes reduce cache reuse.

**Mistake 5 — Checking only HTTP latency.** Inspect hits/misses/evictions and p95/p99 over the same window.

**Mistake 6 — Increasing cache size when hit ratio is low.** If requests do not repeat, adding memory will not produce cache hits.

**Mistake 7 — Enlarging the JVM heap to help the filesystem cache.** A larger heap can steal RAM away from the OS page cache.

**Mistake 8 — Treating the page cache as controlled by Elasticsearch.** The OS manages the page cache; Elasticsearch simply reads index files through the filesystem.

**Mistake 9 — Increasing `refresh_interval` while forgetting freshness.** The request cache may hit more often, but new documents appear later in search.

**Mistake 10 — Periodically clearing caches as an optimization.** Clearing caches usually destroys cache benefits and triggers reload spikes.

**Mistake 11 — Confusing the query cache with fielddata.** They store different structures and carry different memory costs.

**Mistake 12 — Concluding cache effectiveness from a single run.** Benchmark across multiple iterations with concurrency while monitoring heap, CPU, and disk.

## 20. Java API Client and Spring Data Elasticsearch

Applications can pass `requestCache` and `preference` when constructing search requests. Example with the Java API Client:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;

public class OrderDashboardService {
    private final ElasticsearchClient client;

    public OrderDashboardService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<OrderDocument> loadDashboard()
            throws IOException {
        return client.search(request -> request
                .index("orders")
                .size(0)
                .requestCache(true)
                .preference("orders-dashboard")
                .aggregations("orders_by_region", aggregation -> aggregation
                        .terms(terms -> terms.field("region")))
                .query(query -> query.range(range -> range
                        .date(date -> date
                                .field("order_date")
                                .gte("2026-11-28T00:00:00Z")
                                .lt("2026-11-29T00:00:00Z")))),
                OrderDocument.class);
    }
}
~~~

This example shows passing `requestCache` and `preference` to a Search request. In a real application, add the corresponding aggregations and keep time boundaries stable if you want the request cached. Builders can differ across Java API Client versions; compile against your project dependencies.

With Spring Data Elasticsearch, you can use `NativeQuery`/`NativeQueryBuilder` or `ElasticsearchOperations` to build search requests. Depending on the version, the abstraction may not expose every query parameter; when exact control over `request_cache` or `preference` is required, use the Java API Client directly for dashboard queries.

Applications do not manage the node query cache or OS page cache directly. Focus on producing stable queries, proper mappings, appropriate filter contexts, and monitoring performance through metrics.

## 21. Cache Optimization Workflow for a Dashboard

1. Identify which requests repeat and which change continuously.
2. Separate scoring search clauses from filter conditions.
3. Use appropriate keyword/date/numeric mappings.
4. Set dashboard aggregations to `size: 0` when hits are unnecessary.
5. Use stable time boundaries when reports do not require real-time windows.
6. Use a stable `preference` to increase shard cache locality.
7. Measure request cache hits/misses before and after changes.
8. Measure query cache stats for repeated filters.
9. Verify `refresh_interval` and freshness SLAs.
10. Check OS memory, heap pressure, and storage I/O.
11. Benchmark under realistic concurrency.
12. Record the best configuration and continue monitoring after rollout.

## 22. Practice Exercises

### Exercise 1 — Distinguishing the Three Caches

Write an example workload for the query cache, request cache, and filesystem cache. Explain what kind of data each cache stores.

**Expected outcome:** avoid confusing filter results, shard responses, and file pages.

### Exercise 2 — Filter Context

Run the same `status`/`region` filters in `bool.filter` multiple times. Monitor query cache stats.

**Expected outcome:** observe that repeated filters can be cached per segment.

### Exercise 3 — Query Cache and Request Cache

Run a query with `request_cache=false` while keeping the filter unchanged. Observe the query cache separately.

**Expected outcome:** understand that disabling the request cache does not disable the query cache.

### Exercise 4 — Request Cache for Aggregations

Run the same aggregation with `size=0` and `request_cache=true` multiple times. Track hits/misses.

**Expected outcome:** observe cache hits for a stable request.

### Exercise 5 — `now` vs. Fixed Timestamps

Compare a request using `now-24h` against one using two absolute timestamps.

**Expected outcome:** understand why dynamic requests are generally not cached and how to construct stable requests.

### Exercise 6 — Preference

Run a dashboard request with a fixed `preference` and without `preference`. Observe cache locality when multiple replicas exist.

**Expected outcome:** understand how `preference` helps repeated requests reach the same shard copies.

### Exercise 7 — Refresh Invalidation

Run a cached request repeatedly, then index an additional document and wait for a refresh. Monitor request cache stats.

**Expected outcome:** recognize that refreshes invalidate the shard's request cache entries.

### Exercise 8 — Filesystem Cache

Measure queries right after a node restart and again after a repeated read workload. Monitor OS memory and storage I/O.

**Expected outcome:** observe the difference between a cold and warm page cache.

### Exercise 9 — Benchmarking

Measure p50/p95/p99 latency, throughput, hits/misses, and evictions before and after a cache change.

**Expected outcome:** make tuning decisions based on measured data.

## 23. Self-Check Questions

1. What does the node query cache store?
2. Why is the query cache tied to Lucene segments?
3. How does filter context differ from query context?
4. Why is `bool.filter` usually appropriate for non-scoring conditions?
5. Does the query cache store entire search responses?
6. At what level does the shard request cache store data?
7. Why does the request cache favor `size=0` by default?
8. Can `request_cache=true` apply to requests returning hits?
9. How does a refresh affect the request cache?
10. Why can using `now` prevent a request from being cached?
11. How does a stable `preference` improve cache locality?
12. What does the filesystem cache store?
13. Does the page cache reside in the JVM heap or is it managed by the OS?
14. Why shouldn't you allocate all RAM to the JVM heap?
15. How do the query cache, request cache, and page cache differ in invalidation?
16. Should hit ratio be computed from deltas or cumulative totals?
17. Do rising evictions always mean you need to increase cache size?
18. Why can increasing `refresh_interval` improve the request cache while hurting freshness?
19. Does the Clear Cache API clear the OS page cache?
20. Which metrics should be measured when benchmarking caches?

## 24. Key Takeaways

The **node query cache** reuses filter query results per Lucene segment; it suits repeated filter contexts. The **shard request cache** reuses search results at the shard level; it suits dashboards and aggregations with stable requests, especially when `size` is 0 and shards refresh infrequently. The **filesystem cache** is managed by the operating system and keeps Lucene file pages in RAM to reduce storage reads.

Choose the right cache for the workload, monitor hits/misses/evictions, and measure latency alongside resource usage. Use filter context for non-scoring conditions, stable request bodies and `preference` for dashboards, and leave sufficient RAM for the OS page cache. Increase cache sizes or refresh intervals only after benchmarking and confirming that neither freshness suffers nor heap pressure increases.