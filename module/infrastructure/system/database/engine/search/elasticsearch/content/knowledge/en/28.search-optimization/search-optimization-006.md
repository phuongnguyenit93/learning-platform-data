# Limiting Deep Pagination, Bucket Counts, and Result Sizes

**Chapter:** Search Optimization  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Scope:** Controlling returned hits, total hits, and aggregation bucket counts; understanding the cost of `from`/`size`; using `search_after` with Point in Time (PIT) for stable deep pagination; choosing Scroll for batch exports; bounding `terms`/`date_histogram`/`top_hits`; using `composite` aggregations to paginate buckets; integrating these techniques into Java/Spring Data Elasticsearch.

## 1. Why Must Search Results Be Bounded?

A search API may match millions of documents. If an application tries to fetch all of them in one request or lets clients arbitrarily request very deep pages, Elasticsearch has to perform far more work than necessary:

- Every shard must collect and hold many candidate hits to satisfy large offsets.
- The coordinating node must receive, merge, and sort results across shards.
- Aggregations can allocate thousands or millions of intermediate buckets.
- `top_hits` can return multiple additional documents per bucket.
- Computing exact total hits can force inspecting far more documents.
- Oversized responses increase network traffic, heap pressure, serialization cost, and application latency.

The problem is not just a large JSON response. Costs accrue across shards, the coordinator, heap, CPU, network, and open search contexts.

This lesson focuses on three distinct bounds that should be designed explicitly:

1. **Returned hits:** the actual number of documents returned in `hits.hits`.
2. **Total hits:** the matching document count reported in `hits.total`.
3. **Bucket count:** the number of aggregation groups built and returned.

These three quantities are not the same. For example, a single request may return 20 hits, report at least 10,000 total hits, and generate 500 aggregation buckets.

### Learning Objectives

After this lesson, learners will be able to:

- Explain why `from`/`size` becomes expensive at large offsets.
- Understand and configure `index.max_result_window`.
- Use `search_after` with a stable sort and PIT.
- Distinguish PIT pagination from Scroll.
- Choose `track_total_hits` according to UI and business requirements.
- Use the Count API when only document counts are needed.
- Understand `search.max_buckets` and `index.max_inner_result_window`.
- Bound `terms`, `date_histogram`, `cardinality`, `composite`, and `top_hits`.
- Avoid unbounded bucket creation or oversized responses.
- Read responses, errors, and observability metrics to tune limits.
- Integrate bounded pagination and aggregations in Java/Spring Data Elasticsearch.

## 2. Distinguishing Hits, Total Hits, and Buckets

| Component | Location | Meaning | Controlled By |
|---|---|---|---|
| Returned hits | `hits.hits` | Documents actually included in response | `size`, `from`, `search_after` |
| Total hits | `hits.total` | Matching document count or lower bound | `track_total_hits` |
| Aggregation buckets | `aggregations` | Statistical summary groups | `size`, `shard_size`, `composite` `size`, `search.max_buckets` |
| Inner hits | `hits.hits[].inner_hits` | Child documents or nested hits | `inner_hits` `size`/`from`, `index.max_inner_result_window` |
| `top_hits` | Bucket aggregation | Detailed hits inside each bucket | `top_hits` `size`/`from` |

Example response:

~~~json
{
  "hits": {
    "total": {
      "value": 10000,
      "relation": "gte"
    },
    "hits": [
      {
        "_id": "product-1",
        "_source": {
          "name": "Keyboard"
        }
      }
    ]
  },
  "aggregations": {
    "by_category": {
      "buckets": [
        {
          "key": "keyboard",
          "doc_count": 1200
        }
      ]
    }
  }
}
~~~

In this response:
- One hit is returned in the abbreviated example.
- Total hits are at least 10,000 because `relation` is `gte`.
- The aggregation contains one bucket in the illustrated portion.

Do not use `size` to infer the total matching document count. Likewise, do not treat bucket count as document count.

## 3. `from`/`size`: Standard Pagination

`from`/`size` is well suited for UIs with small page numbers, such as page 1, page 2, or page 5.

### 3.1. Basic Request

~~~http
POST /products/_search
{
  "from": 0,
  "size": 20,
  "query": {
    "match": {
      "name": "wireless keyboard"
    }
  },
  "sort": [
    {
      "created_at": "desc"
    }
  ]
}
~~~

- `from` is the number of leading hits to skip.
- `size` is the number of hits to return.
- Page 1 uses `from = 0`.
- Page 2 with 20 hits/page uses `from = 20`.
- Page 3 uses `from = 40`.

### 3.2. Cost Grows With Offset

When requesting `from = 9900` and `size = 100`, Elasticsearch must process enough hits to skip the first 9,900 results and keep the next 100.

In a multi-shard cluster, each shard must send candidate hits to the coordinator for merging. Thus, cost grows with `from + size` and the number of participating shards.

Example page 501 at 20 hits/page:

~~~http
POST /products/_search
{
  "from": 10000,
  "size": 20,
  "query": {
    "match_all": {}
  }
}
~~~

This request exceeds the default limit of most indices.

### 3.3. `index.max_result_window`

By default, Elasticsearch caps `from + size` at 10,000 hits via the `index.max_result_window` setting.

Examples:
- `from = 0, size = 20`: total window 20.
- `from = 9980, size = 20`: total window 10,000.
- `from = 10000, size = 20`: total window 10,020, exceeding the default.

Inspect the setting:

~~~http
GET /products/_settings?filter_path=*.settings.index.max_result_window
~~~

Update the setting:

~~~http
PUT /products/_settings
{
  "index": {
    "max_result_window": 10000
  }
}
~~~

Do not raise the limit simply to let a UI jump to arbitrarily deep pages. Increasing `max_result_window` increases how many candidates shards must collect and retain in memory. When the use case requires traversing the full result set, choose `search_after` or Scroll.

### 3.4. When Is `from`/`size` Appropriate?

Use `from`/`size` when:
- The result window is bounded.
- Users only view early pages.
- Direct jumps to small page numbers are needed.
- Sorting and queries do not generate oversized responses.
- Total window stays within index limits.

Do not use `from`/`size` to export millions of documents or back a crawler iterating over all results.

### 3.5. Page-Number vs. Cursor Pagination

Page-number UIs are convenient for small result sets. Cursor pagination is better suited when datasets are large or continuously changing.

| Pagination Style | Next Request | Strengths | Limitations |
|---|---|---|---|
| `from`/`size` | Sends numeric offset | Simple, supports jumping across shallow pages | Deep offsets are expensive |
| `search_after` | Sends sort values of last hit | Avoids skipping prior offsets | Requires stable sort; no arbitrary page jumps |
| PIT + `search_after` | Sends PIT ID and sort values | Consistent snapshot across pages | Must manage PIT lifecycle |
| Scroll | Sends scroll ID | Scans large batches | Holds search context; unsuitable for interactive UIs |

## 4. `search_after`: Deep Pagination Using a Cursor

`search_after` does not require Elasticsearch to skip thousands of earlier hits. Instead, the client passes the sort values of the last hit from the previous page to retrieve the next page.

### 4.1. Stable Sort Requirement

`search_after` requires a deterministic sort order. If multiple documents share identical sort values, include a unique tie-breaker or use PIT to get a stable internal tie-breaker.

Do not sort solely on `created_at` when many documents can share the same timestamp without a tie-breaker. Ordering among tied documents can shift between requests.

Example sorting by timestamp and document key:

~~~http
POST /products/_search
{
  "size": 20,
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "created_at": "desc"
    },
    {
      "product_id": "asc"
    }
  ]
}
~~~

`product_id` must use a `keyword` mapping and hold unique values across the result set. Do not default to sorting directly on `_id`; `_id` lacks doc values and is not designed as a general-purpose sort field.

### 4.2. Capturing Sort Values From the Last Hit

Each hit includes a `sort` array when the request specifies `sort`. Example:

~~~json
{
  "_id": "product-020",
  "sort": [
    1795939200000,
    "SKU-1020"
  ],
  "_source": {
    "product_id": "SKU-1020",
    "name": "Wireless Keyboard"
  }
}
~~~

The client saves the exact `sort` array from the final hit. The next request passes this array in `search_after`.

### 4.3. Requesting the Next Page

~~~http
POST /products/_search
{
  "size": 20,
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "created_at": "desc"
    },
    {
      "product_id": "asc"
    }
  ],
  "search_after": [
    1795939200000,
    "SKU-1020"
  ]
}
~~~

`search_after` values must match the exact order and types of the `sort` array. Do not calculate timestamps manually, read values from `_source` instead of `sort`, or drop the tie-breaker.

### 4.4. `search_after` Does Not Use Offsets

When using `search_after`:
- Keep `from` at its default of 0 or omit it.
- Do not combine with Scroll.
- Keep `query` and `sort` identical across pages.
- Update only `search_after` using the previous page's last hit `sort` values.
- If `sort` or `query` changes, the old cursor is no longer valid.

`search_after` works when users advance sequentially page by page. It does not support jumping straight to page 500 like offset pagination.

## 5. PIT + `search_after`: Maintaining a Consistent Snapshot

`search_after` without PIT can encounter duplicates or skipped hits if the index changes between requests. For instance, if a new document is inserted or another document's timestamp changes, sort positions can shift.

**Point in Time (PIT)** creates a stable view of the index for a period of time. Combining PIT with `search_after` lets subsequent pages read from the same logical snapshot.

### 5.1. Opening a PIT

~~~http
POST /products/_pit?keep_alive=2m
~~~

The response returns a PIT ID:

~~~json
{
  "id": "46ToAw..."
}
~~~

`keep_alive` controls how long Elasticsearch keeps the PIT open after its latest activity. Pick a duration sufficient for traversal speed; do not keep PITs open unnecessarily long.

### 5.2. First Page With PIT

~~~http
POST /_search
{
  "size": 100,
  "pit": {
    "id": "46ToAw...",
    "keep_alive": "2m"
  },
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "created_at": "asc"
    },
    {
      "_shard_doc": "asc"
    }
  ],
  "track_total_hits": false
}
~~~

When using PIT, Elasticsearch provides an internal `_shard_doc` tie-breaker if none is specified. You can include `_shard_doc` explicitly as shown to define deterministic ordering within the snapshot. This is a technical ordering inside PIT, not a business sort order.

### 5.3. Next Page

Suppose the last hit on the previous page returned `sort`:

~~~json
{
  "sort": [
    1795939200000,
    4294967298
  ]
}
~~~

Send the next request:

~~~http
POST /_search
{
  "size": 100,
  "pit": {
    "id": "46ToAw...",
    "keep_alive": "2m"
  },
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "created_at": "asc"
    },
    {
      "_shard_doc": "asc"
    }
  ],
  "search_after": [
    1795939200000,
    4294967298
  ],
  "track_total_hits": false
}
~~~

`search_after` values must be copied verbatim from the last hit's `sort` array. Never fabricate a cursor by incrementing timestamps or adding 1 to `_shard_doc`.

### 5.4. Use the Latest PIT ID

A search response may return a new PIT ID. If the response includes `pit_id`, the client should use that latest ID in subsequent requests while extending `keep_alive` on each request as needed.

Application cursor state should hold:
- Latest PIT ID.
- Sort values of the last hit.
- Query/sort version or signed token.
- Expiration time.

Never expose raw PIT IDs and sort values to untrusted clients without checking permissions and query scope.

### 5.5. Closing a PIT

When finished or when the user ends the session, close the PIT:

~~~http
DELETE /_pit
{
  "id": "46ToAw..."
}
~~~

A PIT expires automatically after `keep_alive` if unrenewed. Nevertheless, close it proactively to release search contexts promptly.

### 5.6. Considerations When Using PIT

- PIT holds references to required segments; refreshes and merges may force older segment resources to remain on disk longer.
- Too many long-lived PITs can increase file handles, disk usage, and memory pressure.
- PIT is not a backup snapshot and does not replace snapshot repositories.
- Do not share one indefinite PIT across all users.
- If the query changes, open a new PIT and start a new cursor.
- PITs can be opened on indices, aliases, or data streams subject to access permissions.

## 6. Scroll: Batch Scanning Data

Scroll retains a search context to fetch sequential batches of documents from an initial search. It suits exports, reindexing, or large batch processing jobs scanning entire result sets.

Scroll is not designed for interactive UI pagination:
- Search contexts remain open on the cluster.
- Resources stay pinned for the scroll duration.
- Results reflect the initial search context rather than live updates per page.
- Clients must manage scroll IDs and close contexts.

### 6.1. Opening a Scroll

~~~http
POST /products/_search?scroll=1m
{
  "size": 1000,
  "query": {
    "range": {
      "created_at": {
        "gte": "2026-01-01T00:00:00Z"
      }
    }
  },
  "sort": [
    "_doc"
  ]
}
~~~

Sorting by `_doc` is suitable when scanning quickly in internal order without needing business ordering.

### 6.2. Fetching Subsequent Batches

The first response returns `_scroll_id`. Pass it to fetch the next batch:

~~~http
POST /_search/scroll
{
  "scroll": "1m",
  "scroll_id": "DXF1ZXJ5..."
}
~~~

Continue until `hits.hits` is empty. Use the latest scroll ID if a response returns an updated one.

### 6.3. Closing the Scroll Context

~~~http
DELETE /_search/scroll
{
  "scroll_id": [
    "DXF1ZXJ5..."
  ]
}
~~~

Always close the scroll upon completion, including when a batch job fails or is canceled. On the client side, use `finally`/cleanup blocks to avoid leaking contexts.

### 6.4. Choosing PIT or Scroll

| Use Case | Choice |
|---|---|
| User clicking "Next page" | PIT + `search_after` |
| Deep traversal with business sorting | PIT + `search_after` |
| Batch exporting millions of documents | Scroll or PIT + `search_after` depending on workload |
| Reindex/batch scan needing internal order | Scroll with `_doc` can fit |
| UI pages 1–5 | `from`/`size` |
| Wanting to jump straight to page 500 | `from`/`size` only if window is small; if deep, redesign UX/cursor |

Scroll remains supported for batch use cases. For new flows needing stable pagination, PIT + `search_after` is usually more flexible.

## 7. Limiting Returned Hits and Total Hits

### 7.1. `size` Controls Only Returned Hits

~~~http
POST /products/_search
{
  "size": 20,
  "query": {
    "term": {
      "status": "active"
    }
  }
}
~~~

The request returns at most 20 hits. That does not mean only 20 documents matched.

### 7.2. `track_total_hits`

By default, Elasticsearch counts exact hits up to a threshold of 10,000. Beyond that threshold, the response may return `relation = gte` indicating the actual total is greater than or equal to the reported value.

Options:

| Value | Meaning | When to Use |
|---|---|---|
| `false` | Do not compute total hits | UI does not need a total count |
| `true` | Count all matching hits accurately | Reports requiring exact counts |
| Integer N | Count accurately up to threshold N | UI only needs precision up to a cap |

Setting `track_total_hits = true` can disable top-hit collection optimizations such as Max WAND. Enable exact counting only when business logic genuinely requires the exact figure.

Example when exact count is not needed:

~~~http
POST /products/_search
{
  "size": 20,
  "track_total_hits": false,
  "query": {
    "match": {
      "name": "keyboard"
    }
  }
}
~~~

Example when exact total is needed:

~~~http
POST /products/_search
{
  "size": 20,
  "track_total_hits": true,
  "query": {
    "term": {
      "status": "active"
    }
  }
}
~~~

Example when only needing to know at least 1,000 results exist:

~~~http
POST /products/_search
{
  "size": 20,
  "track_total_hits": 1000,
  "query": {
    "match": {
      "name": "keyboard"
    }
  }
}
~~~

### 7.3. Reading `relation`

The response may contain:

~~~json
{
  "hits": {
    "total": {
      "value": 10000,
      "relation": "gte"
    },
    "hits": []
  }
}
~~~

- `relation = eq`: `value` is the exact total.
- `relation = gte`: `value` is a lower bound; the true total may be higher.

Do not display `"10,000 exact results"` when `relation` is `gte`. The UI should show `"10,000+ results"` or render appropriate page controls.

### 7.4. Exact Counts With the Count API

If you only need the number of matching documents without hits, use the Count API:

~~~http
POST /products/_count
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "active"
          }
        },
        {
          "range": {
            "price": {
              "gte": 100
            }
          }
        }
      ]
    }
  }
}
~~~

The Count API returns the matching document count. Exact counting still incurs query execution cost; avoid firing expensive counts on every keystroke. Cache or compute asynchronously if business rules allow.

### 7.5. `terminate_after`

`terminate_after` limits how many documents are collected per shard before query execution stops early. This is a per-shard limit, not an exact global cap across the cluster.

Example:

~~~http
POST /products/_search
{
  "size": 10,
  "terminate_after": 1000,
  "query": {
    "term": {
      "status": "active"
    }
  }
}
~~~

When a query stops early, the response may set `terminated_early = true`. Do not treat this result as an exact total or an accurate statistical report. `terminate_after` also does not replace `size`, `track_total_hits`, or `search.max_buckets`.

Because the cap is enforced per shard and execution may halt before seeing all matching documents, do not use `terminate_after` for reports requiring complete aggregations or statistics.

## 8. Limiting Aggregation Buckets

Aggregations can build large numbers of buckets. A `terms` request on `user_id` with millions of unique values can consume massive memory even when the final response does not return every bucket.

### 8.1. `search.max_buckets`

The cluster setting `search.max_buckets` caps the maximum buckets allowed in a single response. The default is 65,536 buckets.

When exceeded, Elasticsearch may return `too_many_buckets_exception`.

Inspect the setting:

~~~http
GET /_cluster/settings?include_defaults=true&filter_path=*.search.max_buckets
~~~

Do not treat raising `search.max_buckets` as your first fix. Instead, constrain cardinality, time ranges, individual aggregation bucket sizes, or switch to `composite` pagination.

### 8.2. Bucket Counts Multiply Through Nested Aggregations

For example:
- 100 `category` buckets.
- Each category has 30 `brand` buckets.
- Each brand has 12 `month` buckets.

Child buckets grow as the product of nesting levels. A compact-looking JSON aggregation tree can generate tens of thousands of buckets.

When designing aggregations, estimate the worst-case bucket product across levels before running in production.

### 8.3. `terms` Aggregation: Limiting `size`

~~~http
POST /products/_search
{
  "size": 0,
  "aggs": {
    "top_categories": {
      "terms": {
        "field": "category",
        "size": 20
      }
    }
  }
}
~~~

`size = 20` requests at most 20 `category` buckets. This is a sound choice for dashboards displaying top categories.

By default, `terms` aggregations return only 10 buckets. Do not omit `size` assuming Elasticsearch returns every unique value.

### 8.4. `shard_size` and `terms` Accuracy

`terms` aggregations execute distributedly:
1. Each shard collects candidate buckets.
2. Shards send candidates back to the coordinator.
3. The coordinator merges them and selects the final top buckets.

`shard_size` controls how many candidate buckets each shard returns. The default is derived from `size`, approximately `size × 1.5 + 10`.

Increasing `shard_size` improves accuracy of top terms and `doc_count` when data is skewed across shards, at the cost of higher memory and network usage. It does not increase the final number of buckets returned by `size`.

Example:

~~~http
POST /products/_search
{
  "size": 0,
  "aggs": {
    "top_categories": {
      "terms": {
        "field": "category",
        "size": 20,
        "shard_size": 50,
        "show_term_doc_count_error": true
      }
    }
  }
}
~~~

`show_term_doc_count_error` exposes potential counting error bounds where applicable. If you need to enumerate all high-cardinality values, do not raise `size` unboundedly; consider a `composite` aggregation.

### 8.5. `bucket_sort` Does Not Reduce Upstream Bucket Creation Cost

`bucket_sort` is a pipeline aggregation running after its parent multi-bucket aggregation has built its buckets. It can sort or truncate buckets in the response, but it does not reduce how many candidate buckets the parent `terms` aggregation builds.

~~~http
POST /products/_search
{
  "size": 0,
  "aggs": {
    "categories": {
      "terms": {
        "field": "category",
        "size": 500
      },
      "aggs": {
        "top_20_only": {
          "bucket_sort": {
            "sort": [
              {
                "_count": {
                  "order": "desc"
                }
              }
            ],
            "size": 20
          }
        }
      }
    }
  }
}
~~~

This example still builds up to 500 buckets in the parent before retaining 20 in the output. If the goal is reducing buckets and memory up front, cap `terms` `size` at 20 or use `composite` pagination across all keys.

### 8.6. `terms` Ordering and Accuracy

Distributed `terms` aggregations estimate `doc_count` for selected buckets. Sorting by `_count` descending is the standard case, though distributed error still applies.

Sorting by a metric sub-aggregation or `_count` ascending can produce less predictable results or higher cost. When use cases require enumerating all groups with exact counts, `composite` aggregations or dedicated processing pipelines are usually better suited.

## 9. Composite Aggregation: Paginating Through Buckets

A `composite` aggregation lets you step through buckets page by page rather than trying to return hundreds of thousands of buckets in one response.

### 9.1. First Page Request

~~~http
POST /products/_search
{
  "size": 0,
  "aggs": {
    "products_by_category": {
      "composite": {
        "size": 500,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category"
              }
            }
          },
          {
            "brand": {
              "terms": {
                "field": "brand"
              }
            }
          }
        ]
      }
    }
  }
}
~~~

`size = 500` caps the number of buckets in one composite page. Each bucket's key combines `category` and `brand`.

### 9.2. Using `after_key`

The response may contain:

~~~json
{
  "aggregations": {
    "products_by_category": {
      "after_key": {
        "category": "keyboard",
        "brand": "vendor-z"
      },
      "buckets": [
        {
          "key": {
            "category": "keyboard",
            "brand": "vendor-a"
          },
          "doc_count": 120
        }
      ]
    }
  }
}
~~~

The client takes `after_key` verbatim from the response and passes it into the next request. Do not construct `after_key` manually from the last bucket; the `after_key` returned by Elasticsearch is the exact cursor to use.

### 9.3. Next Page Request

~~~http
POST /products/_search
{
  "size": 0,
  "aggs": {
    "products_by_category": {
      "composite": {
        "size": 500,
        "after": {
          "category": "keyboard",
          "brand": "vendor-z"
        },
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category"
              }
            }
          },
          {
            "brand": {
              "terms": {
                "field": "brand"
              }
            }
          }
        ]
      }
    }
  }
}
~~~

Repeat until the response no longer returns `after_key` or returns no more buckets.

### 9.4. Composite Pagination and Changing Data

If you need consistent bucket traversal while the index changes, consider holding a single PIT across aggregation requests if your version and API support `composite` aggregations with PIT. Without a snapshot, buckets may shift between pages as documents are indexed, updated, or deleted.

Keep constant:
- Query/filter.
- Composite sources and source order.
- `size`.
- PIT (if used).
- `after_key` returned by Elasticsearch.

### 9.5. `composite` Does Not Replace All `terms` Aggregations

| Requirement | Recommended Choice |
|---|---|
| Top 10 categories | `terms` with `size: 10` |
| Top 100 brands by `doc_count` | `terms` with appropriate `size`/`shard_size` |
| Enumerating every category + brand pair | `composite` |
| Paginating buckets across multiple dimensions | `composite` |
| Approximate cardinality stats | `cardinality` |
| Fixed group of a few statuses | `filters` aggregation |

`composite` fits paginating through buckets; it is not necessarily ideal for top-N dashboards sorted by complex metrics.

## 10. Controlling `date_histogram` and Empty Buckets

`date_histogram` can generate many buckets across time ranges. Querying 5 years at a 1-minute interval produces an enormous number of buckets.

### 10.1. Choosing `calendar_interval` or `fixed_interval`

~~~http
POST /orders/_search
{
  "size": 0,
  "query": {
    "range": {
      "created_at": {
        "gte": "2026-11-01T00:00:00Z",
        "lt": "2026-12-01T00:00:00Z"
      }
    }
  },
  "aggs": {
    "orders_per_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "day",
        "min_doc_count": 1
      }
    }
  }
}
~~~

`calendar_interval` suits calendar units such as `day`, `week`, and `month`. `fixed_interval` suits fixed durations like `5m` or `1h`. Pick intervals matching dashboard resolution rather than input timestamp granularity.

### 10.2. `extended_bounds` Can Create Empty Buckets

`extended_bounds` combined with `min_doc_count = 0` asks Elasticsearch to emit intervals containing zero documents. This helps continuous charts, but wide ranges with tiny intervals inflate bucket counts rapidly.

`extended_bounds` only expands the range of generated buckets; it does not replace a `range` query for filtering input documents. To restrict which documents are aggregated, add a separate `range` query as in the preceding `date_histogram` example.

~~~json
{
  "date_histogram": {
    "field": "created_at",
    "fixed_interval": "1h",
    "min_doc_count": 0,
    "extended_bounds": {
      "min": "2026-11-01T00:00:00Z",
      "max": "2026-11-07T23:00:00Z"
    }
  }
}
~~~

Always bound the time range and calculate expected bucket counts. Never allow unbounded `extended_bounds` or arbitrary client-supplied ranges.

### 10.3. `auto_date_histogram`

`auto_date_histogram` automatically picks an interval targeting approximately a desired bucket count:

~~~http
POST /orders/_search
{
  "size": 0,
  "aggs": {
    "orders_over_time": {
      "auto_date_histogram": {
        "field": "created_at",
        "buckets": 100
      }
    }
  }
}
~~~

This is useful for visualizations needing a bounded number of data points across arbitrary time spans. Actual returned bucket counts may differ from the target as Elasticsearch selects an appropriate interval.

## 11. `cardinality` and Counting Unique Values

If you only need an estimate of unique users, products, or sessions, use the `cardinality` aggregation instead of creating a `terms` bucket per value.

~~~http
POST /events/_search
{
  "size": 0,
  "aggs": {
    "unique_users": {
      "cardinality": {
        "field": "user_id",
        "precision_threshold": 3000
      }
    }
  }
}
~~~

`cardinality` uses HyperLogLog++ and returns an approximate count. `precision_threshold` controls the accuracy-vs-memory trade-off; higher thresholds consume more memory. This is not an exact count.

If business logic requires listing every user or exact per-group counts, `cardinality` does not replace `composite`/`terms`. If you only need approximate unique totals for a dashboard, it is far more efficient than bucketing every user.

## 12. `top_hits`, `top_metrics`, and `inner_hits`

### 12.1. `top_hits` Returns Documents Inside Each Bucket

~~~http
POST /products/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      },
      "aggs": {
        "latest_product": {
          "top_hits": {
            "size": 1,
            "sort": [
              {
                "created_at": "desc"
              }
            ],
            "_source": {
              "includes": [
                "product_id",
                "name",
                "created_at"
              ]
            }
          }
        }
      }
    }
  }
}
~~~

20 categories × 1 hit per bucket yields at most 20 top hits. If `top_hits` `size` grows to 100, the response can contain up to 2,000 hits from this aggregation alone.

### 12.2. Use `top_metrics` When You Only Need a Few Field Values

If you do not need full hit documents and only want field values from the top-sorted document, `top_metrics` is usually lighter than `top_hits`:

~~~http
POST /products/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      },
      "aggs": {
        "latest_product": {
          "top_metrics": {
            "metrics": [
              {
                "field": "price"
              },
              {
                "field": "product_id"
              }
            ],
            "sort": {
              "created_at": "desc"
            }
          }
        }
      }
    }
  }
}
~~~

`top_metrics` has restrictions on supported metric and sort types; check field types and version compatibility before replacing `top_hits`. If highlighting, full `_source`, or hit metadata is needed, `top_hits` may still be required.

`top_metrics` is designed to extract metrics from the top document according to sort order; it is not an API for returning full documents. Keep metric fields and sorts simple to keep responses compact.

### 12.3. `index.max_inner_result_window`

`index.max_inner_result_window` caps `from + size` for `inner_hits` and `top_hits`. The default is 100.

This setting differs from `index.max_result_window`:
- `max_result_window` governs top-level search hit pagination.
- `max_inner_result_window` governs nested `inner_hits`/`top_hits` inside a response.

Do not raise the inner window when only one or a few representative hits per bucket are needed. Reducing `top_hits` `size` is usually the right fix.

### 12.4. Field Collapse and `inner_hits`

Field collapsing groups hits by a `keyword` field and returns one representative hit per group. Adding `inner_hits` to fetch additional documents per group can multiply nested hit counts rapidly.

Constrain:
- Number of displayed groups.
- `inner_hits` per group.
- Fields included from `_source`.
- Number of groups expanded on user demand.

Do not return all documents for every group when the UI only needs a preview.

## 13. Other Bounds Affecting Responses

### 13.1. `_source` Filtering

Return only fields the application actually uses:

~~~http
POST /products/_search
{
  "size": 20,
  "_source": [
    "product_id",
    "name",
    "price",
    "category"
  ],
  "query": {
    "term": {
      "status": "active"
    }
  }
}
~~~

Reducing `_source` payloads lowers network and serialization cost. For eligible fields, `docvalue_fields` can replace full `_source`. Choose how fields are returned based on mappings and application needs.

### 13.2. Setting Search `size: 0` When Only Aggregations Are Needed

~~~http
POST /products/_search
{
  "size": 0,
  "track_total_hits": false,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      }
    }
  }
}
~~~

`size = 0` omits returned hits while still executing aggregations. `track_total_hits: false` skips counting total hits if the dashboard does not need that number.

### 13.3. Query Timeout and Partial Results

You can configure a timeout on search requests:

~~~http
POST /products/_search?timeout=2s
{
  "size": 20,
  "query": {
    "match": {
      "description": "wireless keyboard"
    }
  }
}
~~~

A timeout does not guarantee immediate cancellation across every layer; the response may flag `timed_out` and return partial results depending on settings. Applications must inspect `timed_out` and `_shards.failed` before treating data as complete.

Do not set `allow_partial_search_results` arbitrarily. For financial reports or workflows requiring completeness, partial responses must be handled explicitly.

### 13.4. `filter_path` Only Trims the Transmitted Response

You can use `filter_path` to receive only selected response fields:

~~~http
POST /products/_search?filter_path=hits.total,hits.hits._id,hits.hits._source
{
  "size": 20,
  "query": {
    "match_all": {}
  }
}
~~~

`filter_path` shrinks network response payloads, but does not reduce query or aggregation compute that Elasticsearch already performed. To lower compute cost, optimize queries, sorts, `size`, `track_total_hits`, and aggregations.

## 14. Designing Bounded Pagination and Aggregation APIs

### 14.1. Never Forward Arbitrary Elasticsearch Parameters From Clients

The backend should enforce:
- Max page size.
- Allowed sort fields.
- Max date range.
- Permitted aggregations.
- Bucket size caps.
- `track_total_hits` policy.
- PIT `keep_alive`.
- Active cursor/PIT limits per user/tenant.

Never accept `size=100000` or arbitrary client-supplied aggregation trees and forward them straight to Elasticsearch.

### 14.2. Capping Page Size in the API

Example API policy:
- Default page size: 20.
- Max page size: 100.
- `from`/`size` allowed only for the first 20 pages.
- Beyond that threshold, the API switches to cursor pagination.

Application limits should stay at or below Elasticsearch limits so bad requests never hit the cluster.

### 14.3. Opaque Cursors

Clients should only receive backend-issued cursor tokens. Tokens can encode/sign:
- PIT ID.
- `search_after` sort values.
- Query fingerprint.
- Sort version.
- Expiry.
- Tenant/security context.

The backend validates the token and authorization before calling Elasticsearch. Never allow clients to tamper with PIT IDs, sort values, or tenant filters.

### 14.4. Cursor Expiration

When a PIT expires:
- Return a clear cursor-expired error.
- Prompt the client to start a fresh search session.
- Do not silently open a new PIT and resume with old `search_after` values, because the new snapshot may have different ordering.
- Clean up any backend-stored cursor state.

### 14.5. Bounding Aggregations per Endpoint

Avoid building a single endpoint accepting arbitrary aggregation DSL. Create use-case-specific endpoints:
- Top categories dashboard.
- Daily orders over 30 days.
- Weekly unique users.
- Export all category-brand groups via composite cursor.

Each endpoint can independently bound `size`, interval, date range, and bucket nesting depth.

## 15. Java and Spring Data Elasticsearch

### 15.1. Java API Client: `from`/`size`

~~~java
// PSEUDOCODE: typed builders depend on the Elasticsearch Java API Client version.
SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .from(0)
    .size(20)
    .trackTotalHits(t -> t.enabled(false))
    .query(q -> q.match(m -> m
        .field("name")
        .query("wireless keyboard")
    ))
);

SearchResponse<ProductDocument> response =
    client.search(request, ProductDocument.class);
~~~

This example demonstrates setting page size and disabling total hit counting. Verify generated builders for your exact Java API Client version.

### 15.2. Java API Client: `search_after` and PIT

~~~java
// PSEUDOCODE: SearchRequest/Pit/SortOptions builders vary across client versions.
SearchRequest request = SearchRequest.of(s -> s
    .size(100)
    .pit(p -> p.id(pitId).keepAlive(k -> k.time("2m")))
    .sort(sortOptions)
    .searchAfter(lastSortValues)
    .trackTotalHits(t -> t.enabled(false))
);

SearchResponse<ProductDocument> response =
    client.search(request, ProductDocument.class);
~~~

The application must:
1. Open the PIT before fetching page 1.
2. Retain the latest PIT ID.
3. Read sort values from the last hit.
4. Build a new cursor.
5. Close the PIT upon completion or session end.

This snippet is pseudocode; `JsonData`, `FieldValue`, `SortOptions`, and builder types depend on your client version. Do not copy verbatim without matching project dependencies.

### 15.3. Spring Data Elasticsearch

Spring Data Elasticsearch provides `Pageable` and `SearchHits` for standard pagination. For shallow `from`/`size`, `Pageable` works cleanly:

~~~java
// PSEUDOCODE: exact APIs depend on the Spring Data Elasticsearch version.
Pageable pageable = PageRequest.of(0, 20, Sort.by(Sort.Direction.DESC, "createdAt"));
Query query = NativeQuery.builder()
    .withQuery(q -> q.matchAll(m -> m))
    .withPageable(pageable)
    .build();
SearchHits<ProductDocument> hits = operations.search(query, ProductDocument.class);
~~~

For `search_after`/PIT or advanced aggregations:
- Use `NativeQuery`/`ElasticsearchOperations` if the abstraction exposes everything needed.
- Use the Elasticsearch Java API Client directly when full control over PIT lifecycle and typed sort values is required.
- Keep cursor tokens separate from entity documents.
- Do not store PIT IDs inside domain entities or business databases as product attributes.
- Close PITs when users finish or cursors expire.

### 15.4. Aggregations in the Application

The backend should map aggregation responses into lean DTOs:
- Retain only needed `key`, `doc_count`, and metrics.
- Omit unneeded bucket metadata from UI responses.
- Give `composite` pagination its own cursor API.
- Label `cardinality` counts as approximate when displaying unique counts.
- Inspect `timed_out`, shard failures, and bucket counts before treating responses as complete.

### 15.5. Multi-Tenancy

When an index holds multiple tenants:
- Always attach the tenant filter server-side.
- Include tenant context in the cursor's query fingerprint.
- Never allow clients to override `tenant_id` inside cursors.
- Scope/limit PITs per user/tenant.
- Never reuse one tenant's cursor on another tenant's request.

## 16. Measurement and Diagnostics

### 16.1. Profile API

The Profile API shows shard-level execution time for queries and aggregations:

~~~http
POST /products/_search
{
  "profile": true,
  "size": 20,
  "query": {
    "match": {
      "name": "wireless keyboard"
    }
  }
}
~~~

Profiling adds overhead; use it for targeted diagnostics in suitable environments rather than enabling it on all production requests.

### 16.2. Metrics to Monitor

Monitor:
- Search latency p50/p95/p99.
- Query rate and rejected search tasks.
- Search thread pool queue and rejections.
- Heap pressure and GC.
- Response sizes.
- Returned hits and total hit relations.
- Bucket counts per aggregation.
- Open PIT/scroll contexts.
- Request timeouts and partial shard failures.
- HTTP 429 or circuit breaker exceptions.

### 16.3. Using Slow Logs Properly

Search slow logs uncover slow shard-level queries. They do not replace overall metrics. Combine:
- Application tracing.
- Search slow logs.
- Profile API.
- Cluster/node stats.
- Query templates and request sampling.

### 16.4. Circuit Breakers and Bucket Errors

If a request creates too many buckets or an oversized response, Elasticsearch can throw `too_many_buckets_exception` or `circuit_breaking_exception`. Do not immediately retry the exact same request; reduce `size`, cardinality, date range, or aggregation depth first.

## 17. Lab 1 — Shallow Pagination and `max_result_window`

### Step 1 — Create the Lab Index

~~~http
PUT /products-pagination-lab
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      },
      "price": {
        "type": "double"
      }
    }
  }
}
~~~

### Step 2 — Load Sample Data

~~~http
POST /products-pagination-lab/_bulk?refresh=true
{"index":{"_id":"p-001"}}
{"product_id":"p-001","name":"Wireless Keyboard","category":"keyboard","created_at":"2026-11-01T08:00:00Z","price":1299.5}
{"index":{"_id":"p-002"}}
{"product_id":"p-002","name":"Mechanical Keyboard","category":"keyboard","created_at":"2026-11-02T08:00:00Z","price":1599.0}
{"index":{"_id":"p-003"}}
{"product_id":"p-003","name":"Wireless Mouse","category":"mouse","created_at":"2026-11-03T08:00:00Z","price":499.0}
~~~

For a small lab, you can add documents via script or Bulk API. The goal is having enough data to observe pagination and sorting.

### Step 3 — `from`/`size` Pagination

~~~http
POST /products-pagination-lab/_search
{
  "from": 0,
  "size": 2,
  "sort": [
    {
      "product_id": "asc"
    }
  ],
  "query": {
    "match_all": {}
  }
}
~~~

Change `from = 2` to view the next page.

### Step 4 — Test `max_result_window`

~~~http
PUT /products-pagination-lab/_settings
{
  "index.max_result_window": 3
}
~~~

Try a request with `from = 2, size = 2`. Since `from + size` equals 4, it exceeds the lab limit.

Reset to 10,000 or remove the setting override once the lab completes:

~~~http
PUT /products-pagination-lab/_settings
{
  "index.max_result_window": 10000
}
~~~

## 18. Lab 2 — PIT and `search_after`

### Step 1 — Open a PIT

~~~http
POST /products-pagination-lab/_pit?keep_alive=2m
~~~

Save the returned PIT ID.

### Step 2 — Fetch the First Page

~~~http
POST /_search
{
  "size": 2,
  "pit": {
    "id": "REPLACE_WITH_PIT_ID",
    "keep_alive": "2m"
  },
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "created_at": "asc"
    },
    {
      "_shard_doc": "asc"
    }
  ],
  "track_total_hits": false
}
~~~

Record the sort values of the last hit.

### Step 3 — Fetch the Next Page

Replace `search_after` with the sort array of the previous page's last hit:

~~~http
POST /_search
{
  "size": 2,
  "pit": {
    "id": "REPLACE_WITH_LATEST_PIT_ID",
    "keep_alive": "2m"
  },
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "created_at": "asc"
    },
    {
      "_shard_doc": "asc"
    }
  ],
  "search_after": [
    1793510400000,
    4294967298
  ],
  "track_total_hits": false
}
~~~

The timestamp and `_shard_doc` values above are illustrative. Use the exact `sort` array from your actual response.

### Step 4 — Verify Snapshot Consistency

While the PIT remains alive, index a new document. Continue paginating using the old PIT and observe the stable view. Open a new PIT to see the newly added document.

### Step 5 — Close the PIT

~~~http
DELETE /_pit
{
  "id": "REPLACE_WITH_LATEST_PIT_ID"
}
~~~

## 19. Lab 3 — Limiting Buckets and Composite Aggregations

### Step 1 — Top-N `terms`

~~~http
POST /products-pagination-lab/_search
{
  "size": 0,
  "aggs": {
    "top_categories": {
      "terms": {
        "field": "category",
        "size": 5
      }
    }
  }
}
~~~

### Step 2 — `date_histogram`

~~~http
POST /products-pagination-lab/_search
{
  "size": 0,
  "aggs": {
    "products_per_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "day",
        "min_doc_count": 1
      }
    }
  }
}
~~~

### Step 3 — Composite Aggregation

~~~http
POST /products-pagination-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "composite": {
        "size": 2,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category"
              }
            }
          },
          {
            "product": {
              "terms": {
                "field": "product_id"
              }
            }
          }
        ]
      }
    }
  }
}
~~~

Take `after_key` from the response and send the next request using the `after` field. Do not fabricate the cursor from the last bucket.

### Step 4 — Compare `cardinality` and `terms`

Use `cardinality` to estimate unique `product_id` values. Use `composite` to list individual keys. Explain why the two APIs solve different goals.

## 20. Common Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Result window exceeded | `from + size` exceeds `max_result_window` | Use `search_after` or cap page depth |
| Deep pages are very slow | Large offsets across many shards | Use cursor pagination |
| Duplicate documents across pages | Non-unique sort or concurrent index mutations | Add a tie-breaker and use PIT |
| Missing documents across pages | Sort values changed or refresh occurred mid-scan | Use PIT and keep query/sort fixed |
| `search_after` returns wrong results | Wrong order/types in sort values | Copy the exact `sort` array from the last hit |
| PIT expired | `keep_alive` too short or client idle too long | Start a new session; do not reuse old cursor |
| Growing scroll contexts | Failing to clear scroll or holding batches too long | Clean up scroll in `finally` |
| Displayed total hits inaccurate | `relation` is `gte` while UI treats it as `eq` | Show lower bound or request exact count |
| Search slows down while counting totals | `track_total_hits: true` on large sets | Use `false`/threshold or Count API when truly needed |
| `too_many_buckets_exception` | Too many nested buckets | Bound sizes/ranges or use `composite` pagination |
| `terms` misses top buckets | Low `shard_size` under skewed data | Raise `shard_size` carefully or use `composite` |
| `terms` returns approximate counts | Distributed candidate collection | Check `doc_count_error` and pick suitable aggregation |
| `date_histogram` creates too many buckets | Small interval over long range | Widen interval, restrict range |
| `top_hits` response too large | Many buckets × many hits | Reduce `size`, use `top_metrics` |
| Inner hits exceed window | `from + size` exceeds `max_inner_result_window` | Reduce inner hits or design a separate endpoint |
| PIT holds resources too long | Long `keep_alive` and many open cursors | Limit lifetime/count of PITs and close proactively |
| Timed out yet partial results shown | Not checking `timed_out`/`shard` failures | Inspect response status before returning data |
| Still OOM after raising `search.max_buckets` | Bucket count is not the only limit | Reduce cardinality and response complexity |

## 21. Production Checklist

- [ ] `from`/`size` used only for shallow pagination.
- [ ] `from + size` stays within `max_result_window`.
- [ ] API enforces a maximum page size.
- [ ] Sorts include a stable tie-breaker.
- [ ] `search_after` uses exact `sort` values from the last hit.
- [ ] PIT is used when a stable snapshot is required.
- [ ] Latest PIT ID is tracked and renewed properly.
- [ ] PIT/Scroll contexts are closed or expire cleanly.
- [ ] Scroll is used only for appropriate batch workloads.
- [ ] `track_total_hits` matches business needs.
- [ ] UI distinguishes `eq` vs. `gte` relations.
- [ ] Count API is used only when exact counts are required.
- [ ] `terminate_after` is never treated as an exact count.
- [ ] `terms` `size`/`shard_size` are bounded.
- [ ] `search.max_buckets` remains at a safe limit.
- [ ] `composite` aggregations use `after_key` from the response.
- [ ] `date_histogram` uses sensible ranges and intervals.
- [ ] `cardinality` results are presented as estimates.
- [ ] `top_hits`/`inner_hits` have clear caps.
- [ ] `top_metrics` is considered when only field values are needed.
- [ ] `_source` filtering trims response payloads.
- [ ] Dashboards use `size = 0` when hits are unnecessary.
- [ ] Backend checks `timed_out`, `terminated_early`, and shard failures.
- [ ] Cursor tokens are signed and bound to tenant/query.
- [ ] Monitoring tracks latency, bucket counts, PIT/scroll contexts, and heap.

## 22. Self-Check Questions

1. How do returned hits differ from total hits?
2. Why does `from`/`size` get more expensive as offset grows deeper?
3. What does `index.max_result_window` limit?
4. When is `from`/`size` still the right choice?
5. What information does `search_after` use to fetch the next page?
6. Why does sorting need a unique tie-breaker?
7. Why can `search_after` without PIT skip or duplicate hits?
8. How does PIT stabilize pagination?
9. Why should you retain the latest PIT ID and close the PIT?
10. Which workloads fit Scroll?
11. How do `track_total_hits` `false`, `true`, and an integer differ?
12. What does `relation: "gte"` mean?
13. When should you use the Count API?
14. Does `terminate_after` enforce a per-shard or cluster-wide limit?
15. What is the default value of `search.max_buckets`?
16. How does `terms` `size` differ from `shard_size`?
17. Why does raising `shard_size` increase memory and network usage?
18. When is a `composite` aggregation better than `terms`?
19. Why must you pass `after_key` from the response?
20. How can `extended_bounds` generate many empty buckets?
21. Is the `cardinality` aggregation exact?
22. How does `top_hits` differ from `top_metrics` in purpose?
23. What does `index.max_inner_result_window` apply to?
24. Does `filter_path` make query computation cheaper?
25. Why should a backend API sign cursor tokens and bind them to tenant context?

### Case Study Exercise

An e-commerce platform has 100 million products and orders. Search pages must display 20 results at a time; users can scroll through hundreds of thousands of results. A dashboard needs the top 20 categories, daily orders over 90 days, and unique users. An overnight job must export all matching orders for reconciliation.

Design:

1. `from`/`size` for initial pages and page size limits.
2. PIT + `search_after` for cursor pagination.
3. Sort fields and unique tie-breaker.
4. Cursor token holding PIT ID, sort values, query fingerprint, and tenant.
5. `track_total_hits` policy for the UI.
6. Count API for reports requiring exact totals.
7. `terms` aggregation for top 20 categories.
8. `date_histogram` with an appropriate interval for 90 days.
9. `cardinality` for unique users and how to present the estimate.
10. `composite` aggregation if exporting all buckets is required.
11. Scroll or PIT + `search_after` for batch export.
12. PIT/scroll cleanup when clients cancel or finish.
13. Bounds on `top_hits`, `inner_hits`, and response `_source`.
14. Monitoring latency, bucket counts, heap, and timeouts.

Explain why you should not raise `max_result_window` to serve hundreds of thousands of results, and why exact hit counts are not always needed for search UIs.

## 23. References

- [Paginate search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results) — `from`/`size`, `search_after`, PIT, and Scroll.
- [Point in Time API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-open-point-in-time) — opening PITs and managing snapshot search contexts.
- [Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search) — `size`, `from`, `track_total_hits`, `terminate_after`, and aggregations.
- [Count API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-count) — counting documents matching a query.
- [Search settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/search-settings) — `search.max_buckets` and search limits.
- [Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation) — `size`, `shard_size`, and distributed count accuracy.
- [Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation) — paginating through buckets with `after_key`.
- [Date histogram aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-datehistogram-aggregation) — calendar/fixed intervals, bounds, and bucket counts.
- [Cardinality aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-cardinality-aggregation) — estimating unique value counts.
- [Top hits aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-top-hits-aggregation) — bounding hits per bucket.
- [Top metrics aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-top-metrics) — fetching sorted metrics with a leaner response.

**Completion criteria:** Learners can bound hits, total hits, and buckets to fit requirements; use `from`/`size` for shallow pages, PIT + `search_after` for deep pagination, and Scroll for batch scans; choose `track_total_hits`/Count API appropriately; design bounded `terms`/`composite`/`date_histogram`/`cardinality`/`top_hits`; read `relation`, `after_key`, timeouts, and shard failures accurately; and implement safe cursor pagination and aggregations in Java/Spring Data Elasticsearch.