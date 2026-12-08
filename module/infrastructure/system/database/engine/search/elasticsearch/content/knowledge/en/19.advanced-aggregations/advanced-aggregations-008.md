# Bucket Limits, Memory, and Circuit Breaker Errors

## 1. Why can aggregations cause Elasticsearch to run out of memory?

Aggregations answer questions such as daily revenue, products per brand, unique customer counts, or order distributions across multiple dimensions. A single query can produce many buckets, and each bucket can contain sub-aggregations to compute additional metrics.

For example, a dashboard might request:

- 2,000 brands.
- Each brand broken down across 365 days.
- Each day further split across 20 regions.
- Each bucket also computing average price and top documents.

Bucket counts can multiply across the grouping dimensions. Even when a request sets `size: 0` and returns no search hits, Elasticsearch still has to allocate data structures to compute the aggregations. Such a request can consume substantial heap, CPU, network bandwidth, and shard-reduction time.

Elasticsearch provides two key layers of protection:

- **`search.max_buckets`:** limits the total number of aggregation buckets allowed in a single search response.
- **Circuit breakers:** track estimated memory usage of specific operations and reject operations that exceed limits to protect the JVM heap.

These two mechanisms are related but do not replace each other. A request can exceed the bucket limit even when heap is still available; conversely, a request with few buckets can still consume heavy memory due to fielddata, cardinality, sub-aggregations, concurrent requests, or intermediate buffers.

This lesson belongs to the **Advanced Aggregations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It connects bucket aggregations, `terms`, `date_histogram`, `cardinality`, `composite` pagination, JVM heap, shards, circuit breakers, and Java/Spring Data Elasticsearch integration.

After this lesson, you will be able to:

1. Estimate how bucket counts grow when nesting multiple bucket aggregations.
2. Explain the `search.max_buckets` limit and `too_many_buckets_exception`.
3. Choose reasonable `size` and `shard_size` values for `terms` aggregations.
4. Use `composite` aggregations to paginate large bucket sets page by page.
5. Bound `date_histogram`, `histogram`, and empty buckets.
6. Distinguish fielddata, global ordinals, and request memory.
7. Identify fielddata, request, and parent circuit breakers.
8. Read `circuit_breaking_exception` and breaker statistics.
9. Mitigate aggregation memory pressure without arbitrarily raising breaker limits.
10. Design REST APIs, benchmark, and test bounded aggregations.

**Core principle:** bound bucket counts before requests run, limit document scope and cardinality, paginate buckets when scanning many values, and monitor heap and breakers. Never treat circuit breakers as the sole workload-control mechanism.

## 2. What is a bucket and why does the count grow quickly?

### 2.1. Bucket aggregations group documents

Bucket aggregations divide documents into groups by a criterion. Each bucket typically has a `key` and `doc_count`, and can contain sub-aggregations to compute metrics or build child buckets.

Example `terms` aggregation by category:

~~~json
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
~~~

If 6 categories match, the aggregation returns 6 buckets. Each bucket has a category `key` and `doc_count`.

Some aggregations create a single bucket, such as `filter`, `nested`, or `global`. Others create multiple buckets, such as `terms`, `filters`, `date_histogram`, `histogram`, `range`, `significant_terms`, and `composite`.

Metric aggregations such as `sum`, `avg`, `min`, `max`, `stats`, and `cardinality` do not create child buckets in the same way, though they can still use memory to accumulate or estimate values.

### 2.2. Sub-aggregations multiply bucket counts

Suppose each category contains a `terms` aggregation by brand:

~~~json
{
  "size": 0,
  "aggs": {
    "categories": {
      "terms": {
        "field": "category",
        "size": 100
      },
      "aggs": {
        "brands": {
          "terms": {
            "field": "brand",
            "size": 50
          }
        }
      }
    }
  }
}
~~~

With 100 categories and 50 brands per category, child brand buckets alone can reach 5,000. Adding parent category buckets and other sub-aggregations pushes the total response bucket count even higher.

Adding a 365-day `date_histogram` beneath each brand scales buckets by orders of magnitude:

~~~text
100 categories
  × 50 brands per category
  × 365 days per brand
  = 1,825,000 daily buckets
~~~

This is a worst-case estimate to identify risk. Actual bucket counts depend on how many combinations have documents, how aggregations generate buckets, and per-branch limits.

### 2.3. Bucket count vs. document count

A document can belong to multiple buckets if a field is multi-valued. For instance, a product with tags `audio`, `sale`, and `bluetooth` is counted in three tag buckets.

Therefore:

- The sum of `doc_count` across buckets can exceed the document count.
- Bucket count is the number of groups created, not the number of documents.
- Sub-aggregations create separate buckets inside each parent bucket.
- An aggregation response with zero hits can still hold thousands of buckets.

Do not sum `doc_count` across buckets and assume it equals unique documents.

### 2.4. Bucket count and memory are not strictly proportional

Two requests both creating 10,000 buckets can use different amounts of memory due to:

- Key length.
- Field cardinality and field type.
- Presence of sub-aggregations.
- Use of `top_hits`, `scripted_metric`, or `cardinality`.
- Number of participating shards and intermediate reduction state.
- Concurrent request volume.
- Segment counts, global ordinals, and cache state.

Hence, `search.max_buckets` is a structural response limit, not an exact formula predicting JVM heap consumption.

## 3. search.max_buckets

### 3.1. Limiting total buckets in a single response

Elasticsearch exposes a cluster setting:

~~~http
GET /_cluster/settings?include_defaults=true&flat_settings=true
~~~

Look for:

~~~text
search.max_buckets
~~~

In current Elasticsearch versions, the default is **65,536 buckets** per response. This setting is dynamic and adjustable at the cluster level. Requests attempting to return more buckets than the limit are rejected.

Illustrative configuration:

~~~http
PUT /_cluster/settings
Content-Type: application/json

{
  "persistent": {
    "search.max_buckets": 20000
  }
}
~~~

The example lowers the limit to 20,000 to illustrate configuration syntax. Suitable values depend on heap, node count, shards, concurrency, and workload. Never copy a number into production without benchmarking.

### 3.2. too_many_buckets_exception

When an aggregation creates too many buckets, the request may be rejected with an error like:

~~~json
{
  "error": {
    "type": "too_many_buckets_exception",
    "reason": "Trying to create too many buckets. Must be less than or equal to: [65536] but was [70000]."
  },
  "status": 400
}
~~~

Exact wording varies by version and configuration, though the error type shows the request exceeded the bucket limit.

This is a query-design or request-limit error. It differs from `circuit_breaking_exception`:

- `too_many_buckets_exception`: bucket count exceeded the response limit.
- `circuit_breaking_exception`: estimated memory usage exceeded a breaker limit.

Raising `search.max_buckets` may allow the request to pass validation, but it also allows larger response trees. If heap is insufficient, requests can still trip a circuit breaker or strain the JVM.

### 3.3. Counting both parent and child buckets

When evaluating against the limit, do not look only at the outermost aggregation's `size`. Include:

- Parent buckets.
- Child buckets inside every parent bucket.
- Parallel aggregation branches.
- Buckets created by `filters` or `range`.
- Empty buckets generated by `date_histogram`/`histogram` with `min_doc_count` and bounds.
- Multi-level nested buckets.

For instance, 3 independent `terms` branches each with `size: 10,000` do not each get 65,536 buckets; the total bucket count across the entire response must stay within the limit.

### 3.4. Bucket limits do not bound all internal memory

`search.max_buckets` caps the number of buckets returned in the response. It does not directly limit:

- Global ordinals loaded into heap.
- All per-shard intermediate structures.
- Memory across concurrent requests.
- Total fielddata cache usage.
- `_source` size loaded during the fetch phase.
- Objects allocated by scripts or runtime fields.

Thus, requests well under the bucket limit can still consume heavy memory. Monitor breaker stats and realistic workloads.

## 4. Designing terms aggregations to control cardinality

### 4.1. size is the number of returned buckets

`terms` aggregation defaults to returning at most 10 term buckets. You can raise `size`:

~~~json
{
  "size": 0,
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 50
      }
    }
  }
}
~~~

A larger `size` returns more buckets and typically increases memory needed to collect, reduce, and maintain state for sub-aggregations.

Never set `size` to an enormous number just to "get everything." When scanning high-cardinality values, `composite` aggregation is usually much more appropriate.

### 4.2. shard_size is the number of candidates each shard sends

`terms` aggregation runs distributedly. Each shard picks local candidate terms and sends them to the coordinating node for reduction.

- `size`: final number of buckets desired in the response.
- `shard_size`: number of candidate terms each shard collects/sends to improve global top-bucket selection.

Default `shard_size` is typically computed as:

~~~text
shard_size = size × 1.5 + 10
~~~

Exact behavior can vary by version or configuration. A larger `shard_size` can improve top-bucket accuracy—especially when term distributions differ across shards—at the expense of more intermediate data, network transfer, and shard/coordinator memory.

Example:

~~~json
{
  "size": 0,
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 20,
        "shard_size": 60,
        "show_term_doc_count_error": true
      }
    }
  }
}
~~~

Only increase `shard_size` when you observe count or top-term inaccuracy. Do not raise both `size` and `shard_size` simultaneously without knowing which one drives cost.

### 4.3. Why can terms counts be approximate?

Each shard sends only a subset of candidates. A term can have moderate frequency on individual shards—missing every shard's local top list—yet belong in the global top list when summed across the cluster. If shards omit that term, the coordinator cannot include all of its counts.

Fields to inspect:

- `doc_count`: document count reported for the bucket.
- `doc_count_error_upper_bound`: upper bound on count error in configurations where Elasticsearch can compute it.
- `sum_other_doc_count`: total document counts across buckets omitted from the top `size`.
- `show_term_doc_count_error`: enables per-bucket error reporting where supported.

Do not assume every `terms` `doc_count` is exact. In particular, ordering buckets by sub-aggregations or metrics has specific semantics and error characteristics; consult ordering documentation before relying on top buckets for reports.

### 4.4. Narrowing candidates with queries and filters

If a dashboard only summarizes a specific tenant, status, and time window, narrow the baseline documents first:

~~~json
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "paid" } },
        {
          "range": {
            "created_at": {
              "gte": "2026-11-01T00:00:00Z",
              "lt": "2026-12-01T00:00:00Z"
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 30
      }
    }
  }
}
~~~

Filter context does not affect relevance scoring while shrinking the document set evaluated by aggregations. Tenant and permission filters must always be constructed on the backend.

### 4.5. Choosing the right aggregation for cardinality

| Need | Suitable choice |
|---|---|
| Top 10 popular brands | `terms` with small `size` |
| Top categories within a tenant | Query filter + `terms` |
| Fixed list of statuses | `filters` aggregation |
| Fixed price brackets | `range` or `filters` aggregation |
| Estimated distinct `customer_id` count | `cardinality` |
| Scan all category + brand combinations | `composite` |
| Total revenue per category | `terms` + `sum` |
| Retrieve a few representative documents per bucket | Small `top_hits` or `top_metrics` |

When the list of values is known and small, `filters` aggregation can be clearer than `terms`. When all multi-field combinations are needed, `composite` paginates buckets page by page.

## 5. Cardinality aggregation and memory budgets

### 5.1. Cardinality is an approximate distinct count

The `cardinality` aggregation estimates the number of unique values for a field:

~~~json
{
  "size": 0,
  "aggs": {
    "unique_customers": {
      "cardinality": {
        "field": "customer_id"
      }
    }
  }
}
~~~

Elasticsearch uses HyperLogLog++ to estimate distinct counts. This uses far less memory than holding a complete hash set of every unique value, though the result is approximate.

Do not use `cardinality` when the business requires exact distinct counts. Choose an exact counting strategy, such as `composite` pagination over unique values or a dedicated reporting store/warehouse.

### 5.2. precision_threshold

You can tune `precision_threshold`:

~~~json
{
  "size": 0,
  "aggs": {
    "unique_customers": {
      "cardinality": {
        "field": "customer_id",
        "precision_threshold": 3000
      }
    }
  }
}
~~~

`precision_threshold` trades off memory for accuracy. The current default is 3,000; the maximum supported value is 40,000. Raising the threshold improves accuracy at low-to-moderate cardinalities while consuming more memory.

Elasticsearch documentation describes memory usage as roughly proportional to `threshold × 8` bytes for the underlying structure. This is an implementation estimate, not a guarantee of total heap for the entire request; shard count, concurrent aggregations, and version all affect real usage.

Do not set `precision_threshold` to 40,000 on every request out of habit. Choose it based on business accuracy requirements and benchmarks.

### 5.3. Do not confuse cardinality with terms size

- `terms` builds a bucket for each returned value.
- `cardinality` returns a single estimated distinct count without building per-value buckets.
- `composite` builds paginated buckets to traverse many values or combinations.

If you only need the number of unique customers, `cardinality` is far lighter than returning hundreds of thousands of `terms` buckets. If you need the list of individual customers, `cardinality` cannot replace `composite`.

## 6. Date histograms and histograms can emit empty buckets

### 6.1. Interval choice determines bucket count

`date_histogram` divides time into intervals:

~~~json
{
  "size": 0,
  "aggs": {
    "orders_per_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "day"
      }
    }
  }
}
~~~

Daily buckets create one bucket per day containing data. If a query spans many years, bucket counts reach thousands. Nesting `category` or `brand` inside multiplies buckets across every group.

Pick intervals aligned with the screen:

- 7-day dashboard: hourly or daily.
- 90-day dashboard: daily or weekly.
- Multi-year report: monthly or quarterly.
- Overview analytics: coarser intervals first, drilling down when users narrow the range.

### 6.2. min_doc_count and extended_bounds

`min_doc_count = 0` emits empty buckets within the data range. `extended_bounds` extends generated buckets to the specified edges even when no documents exist there.

~~~json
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
    "daily_orders": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "day",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-01T00:00:00Z",
          "max": "2026-11-30T00:00:00Z"
        }
      }
    }
  }
}
~~~

This request emits 30 daily buckets even on orderless days. If `extended_bounds` spans multiple years at a small interval, bucket counts can explode.

### 6.3. hard_bounds to cap bucket range

`hard_bounds` restricts generated buckets within a strict range:

~~~json
{
  "date_histogram": {
    "field": "created_at",
    "calendar_interval": "day",
    "min_doc_count": 0,
    "extended_bounds": {
      "min": "2026-11-01T00:00:00Z",
      "max": "2026-11-30T00:00:00Z"
    },
    "hard_bounds": {
      "min": "2026-11-01T00:00:00Z",
      "max": "2026-11-30T00:00:00Z"
    }
  }
}
~~~

`extended_bounds` pads empty buckets out to the desired range boundaries; `hard_bounds` prevents generating buckets outside allowed boundaries. They serve two distinct purposes.

### 6.4. Numeric histograms also need reasonable intervals

~~~json
{
  "histogram": {
    "field": "price_minor",
    "interval": 100000
  }
}
~~~

Small intervals produce many buckets. For values spanning 0 to 100 million, an interval of 1,000 can generate roughly 100,000 price buckets before even counting nested dimensions. Use `range` aggregation with fixed business brackets when granular histograms are unnecessary.

## 7. Composite aggregation: paginating high-cardinality buckets

### 7.1. When is composite needed?

`terms` aggregation is built for top buckets. If you need all values or all combinations across multiple fields, raising `terms.size` into the hundreds of thousands is a poor strategy.

`composite` aggregation constructs buckets from multiple value sources and supports pagination via `after_key`. Each response returns at most `size` buckets.

`composite` has its own cost and must be load-tested before production rollout. Pagination bounds each response size, without making a full scan of high-cardinality combinations free.

### 7.2. First page

Example grouping by `category` then `brand`:

~~~json
{
  "size": 0,
  "aggs": {
    "category_brand": {
      "composite": {
        "size": 100,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          },
          {
            "brand": {
              "terms": {
                "field": "brand",
                "order": "asc"
              }
            }
          }
        ]
      }
    }
  }
}
~~~

`size = 100` requests up to 100 composite buckets per response. Each bucket carries a composite key of `category` and `brand` plus `doc_count`.

### 7.3. Next page using after_key

The response may return:

~~~json
{
  "aggregations": {
    "category_brand": {
      "after_key": {
        "category": "electronics",
        "brand": "delta"
      },
      "buckets": [
        {
          "key": {
            "category": "electronics",
            "brand": "acme"
          },
          "doc_count": 12
        },
        {
          "key": {
            "category": "electronics",
            "brand": "beta"
          },
          "doc_count": 9
        },
        {
          "key": {
            "category": "electronics",
            "brand": "delta"
          },
          "doc_count": 5
        }
      ]
    }
  }
}
~~~

The subsequent request repeats the same `sources` and `size`, adding `after` set to the exact `after_key` object:

~~~json
{
  "size": 0,
  "aggs": {
    "category_brand": {
      "composite": {
        "size": 100,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          },
          {
            "brand": {
              "terms": {
                "field": "brand",
                "order": "asc"
              }
            }
          }
        ],
        "after": {
          "category": "electronics",
          "brand": "delta"
        }
      }
    }
  }
}
~~~

Always use the `after_key` returned by Elasticsearch. It often matches the last bucket's key, though that is not guaranteed; never infer `after` from the last bucket.

### 7.4. Choosing page size

- Start with 100 or 500 buckets per page.
- Measure latency, memory, response bytes, and page count.
- Only raise `size` when pages are stable and the workload needs fewer round trips.
- Avoid huge page sizes.
- Keep `sources`, order, query, and parameters constant across the entire scan.
- If data changes during traversal and a consistent snapshot is needed, evaluate PIT on search requests per your version's support.

`composite` supports sub-aggregations, though they add computation and payload per bucket. Do not nest large `terms` aggregations beneath `composite` without calculating total buckets and memory.

### 7.5. Composite is not terms with after

`composite` has distinct semantics:

| Terms | Composite |
|---|---|
| Focuses on top buckets by order | Focuses on scanning buckets by key |
| `size` selects top bucket count | `size` selects page bucket count |
| `shard_size` tunes shard candidates | `after_key` continues to the next page |
| Can have distributed `doc_count` error | Designed for bucket pagination |
| Suits top-N facets | Suits exporting/scanning combinations |

Do not pick `composite` just for top 10 brands; `terms` is simpler. Do not set a huge `terms.size` to export all brands; `composite` fits better.

## 8. Pipeline aggregations do not eliminate parent bucket costs

### 8.1. bucket_sort only processes already-created buckets

Example:

~~~json
{
  "size": 0,
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 1000
      },
      "aggs": {
        "sales": {
          "sum": {
            "field": "revenue_minor"
          }
        },
        "top_five": {
          "bucket_sort": {
            "sort": [
              { "sales": { "order": "desc" } }
            ],
            "size": 5
          }
        }
      }
    }
  }
}
~~~

`bucket_sort` runs after non-pipeline aggregations. It only sorts and truncates buckets already returned by the parent aggregation. Here `terms` still finds and processes up to 1,000 buckets before `bucket_sort` keeps 5.

Never set `terms.size = 50,000` assuming `bucket_sort.size = 10` will only cost 10 buckets' worth of resources.

### 8.2. bucket_selector is also post-processing

`bucket_selector` filters buckets using a pipeline condition after parent buckets and associated metrics have already been computed. It trims the response without stopping the parent aggregation from building initial buckets.

When the goal is lowering computation cost, reduce candidates, cardinality, or intervals; do not rely on pipeline filters to save upstream work.

### 8.3. Heavy sub-aggregations

A `terms` aggregation with 100 parent buckets, each holding `top_hits` of size 10 plus a nested `terms` of size 50, generates substantial data. Consider:

- Use `top_hits` only when full document hits per bucket are genuinely needed.
- Use `top_metrics` when only a few metric fields from the top document are needed.
- Cap `top_hits` `size` and `_source` fields.
- Avoid nesting large `terms` aggregations across multiple levels.
- Calculate expected bucket counts before deploying.

## 9. Fielddata, global ordinals, and aggregation memory

### 9.1. Keyword fields and global ordinals

`terms` aggregations on `keyword` fields typically use global ordinals to group values efficiently. Global ordinals map terms across all segments of a shard and may reside in JVM heap.

The fielddata cache covers both fielddata and global ordinals. Building global ordinals on high-cardinality fields can incur significant heap usage and refresh latency.

To monitor:

~~~http
GET /_cat/fielddata?v&bytes=mb
~~~

Or:

~~~http
GET /_nodes/stats/indices/fielddata?fields=brand,category,customer_id
~~~

High-cardinality `keyword` fields are not inherently wrong, though you should verify that aggregations genuinely need that field and understand its global ordinals footprint.

### 9.2. Text fields and fielddata

`terms` aggregations on `text` fields are disabled by default. Enabling `fielddata` loads analyzed terms into heap.

Example mapping:

~~~json
{
  "title": {
    "type": "text",
    "fielddata": true
  }
}
~~~

This configuration can drive sharp heap growth, especially on fields with many tokens and large documents. For faceting on intact values such as brand, category, or SKU, use a `keyword` field or `keyword` multi-field instead of enabling `fielddata` on `text`.

### 9.3. eager_global_ordinals is a trade-off

You can enable `eager_global_ordinals` on a `keyword` field to build global ordinals during refresh rather than waiting for the first query that needs them. This reduces latency on the first post-refresh search while shifting cost to refresh/indexing, and still uses memory to hold the ordinals.

Do not enable it on every field. Consider it only for frequently aggregated fields and measure refresh latency, heap, and search latency.

## 10. Circuit breakers in Elasticsearch

### 10.1. What is a circuit breaker?

Circuit breakers track estimated memory usage for specific operations. If a new operation risks exceeding the limit, Elasticsearch rejects the request rather than allocating further heap and risking an `OutOfMemoryError`.

Circuit breakers do not track every allocation in the JVM. They are bounded safety guards, not an absolute guarantee that a node will never run out of memory.

Key breakers for aggregations:

- **Request breaker:** tracks per-request memory structures, such as structures allocated to compute aggregations.
- **Fielddata breaker:** tracks estimated memory required to load fielddata and global ordinals.
- **Parent breaker:** caps total memory tracked across child breakers or real memory usage depending on configuration.
- **In-flight requests breaker:** tracks memory for requests currently being read from the network layer; relevant to large payloads.

### 10.2. Request circuit breaker

The request breaker protects data structures allocated during single-request execution, such as memory for computing aggregations.

Key settings:

~~~text
indices.breaker.request.limit
indices.breaker.request.overhead
~~~

The current default limit is typically 60% of JVM heap. This is an Elasticsearch default setting, not a dedicated per-request quota, and does not mean any single request is always allowed 60% of heap. Concurrent requests also contribute toward the parent breaker.

If a single aggregation request demands too much memory, the request breaker can reject it.

### 10.3. Fielddata circuit breaker

The fielddata breaker protects memory needed to load fielddata into cache:

~~~text
indices.breaker.fielddata.limit
indices.breaker.fielddata.overhead
~~~

The current default limit is typically 40% of JVM heap. If loading fielddata or global ordinals would breach the estimated limit, the operation is rejected.

This is another reason never to enable `fielddata` on `text` fields merely for `terms` aggregations or sorting.

### 10.4. Parent circuit breaker

The parent breaker controls total tracked memory. When `use_real_memory = true`, the current default limit is typically 95% of JVM heap; when `false`, typically 70%.

Settings:

~~~text
indices.breaker.total.use_real_memory
indices.breaker.total.limit
~~~

The parent breaker acts as an overall ceiling. Child breakers are not isolated, dedicated heap partitions; combined activity on a node can trip the parent breaker even before any individual child breaker hits its own limit.

### 10.5. In-flight requests breaker

The in-flight requests breaker protects memory used while reading requests from the network:

~~~text
network.breaker.inflight_requests.limit
network.breaker.inflight_requests.overhead
~~~

Very large search or bulk payloads add pressure here. Shrink request bodies, bound document/field counts, use smaller batches, and control concurrency as practical mitigations.

### 10.6. Defaults are only starting points

Breaker defaults can vary by version, configuration, and managed environment. Inspect your actual cluster via the Cluster Settings API and your version's documentation.

Never sum 60% request + 40% fielddata + 95% parent and assume that represents allocated heap. Breakers track overlapping or distinct scopes while the parent breaker governs the overall limit.

## 11. Recognizing circuit_breaking_exception

### 11.1. Typical error response

When a breaker trips, Elasticsearch typically rejects the request with HTTP 429 and error type `circuit_breaking_exception`.

Example:

~~~json
{
  "error": {
    "type": "circuit_breaking_exception",
    "reason": "[parent] Data too large, data for [<request>] would be [123848638/118.1mb], which is larger than the limit of [123273216/117.5mb], real usage: [120182112/114.6mb], new bytes reserved: [3666526/3.4mb]",
    "bytes_wanted": 123848638,
    "bytes_limit": 123273216
  },
  "status": 429
}
~~~

The breaker name in `reason` may be `parent`, `request`, `fielddata`, or another breaker. Exact fields and formatting depend on version.

Useful details:

- Which breaker tripped.
- Estimated memory after the operation.
- Memory limit.
- Real usage if tracked by that breaker.
- New bytes reserved.
- Node and request pattern at the time of failure.

### 11.2. Do not retry indefinitely

If an oversized aggregation request is rejected, immediately resending the identical payload usually triggers the same failure and adds cluster load.

Applications should:

1. Detect `circuit_breaking_exception`.
2. Log the request fingerprint, aggregation shape, and node/breaker if available.
3. Return a handled error to the client or fall back to a lighter query.
4. Avoid tight automatic retry loops.
5. Retry only with bounded backoff when temporary pressure is likely to have eased.
6. Monitor breaker trip rates and heap pressure.

### 11.3. Circuit breaker vs. too_many_buckets_exception

| Error | Cause | Primary fix |
|---|---|---|
| `too_many_buckets_exception` | Exceeded `search.max_buckets` | Reduce bucket count or paginate with `composite` |
| `circuit_breaking_exception` | Estimated memory exceeded breaker | Reduce memory/request pressure and concurrency |
| `search_phase_execution_exception` | Failure during query/aggregation phase | Inspect root cause and shard failures |
| `timeout` | Did not finish within allowed time | Optimize query, narrow scope, set intentional deadlines |
| `rejected_execution_exception` | Thread pool/queue rejected work | Reduce concurrency, apply backpressure, check cluster load |

Do not adjust breaker limits to fix `too_many_buckets_exception`. Do not merely lower `search.max_buckets` when the real issue is fielddata or request memory.

## 12. Diagnosing memory and breakers

### 12.1. View breaker statistics

~~~http
GET /_nodes/stats/breaker
~~~

Key fields per breaker:

- `estimated_size_in_bytes`: currently estimated memory.
- `limit_size_in_bytes`: breaker threshold.
- `overhead`: estimation multiplier.
- `tripped`: number of times the breaker has rejected operations.

Compare across nodes to spot hotspots. A node holding more shards or skewed data can trip more often than others.

### 12.2. View JVM heap

~~~http
GET /_nodes/stats/jvm
~~~

Monitor:

- `heap_used_percent`.
- `heap_used_in_bytes`.
- `heap_max_in_bytes`.
- Garbage collection count/time.
- Version-specific JVM metrics.

Sustained high heap pressure drives up search latency, triggers frequent GC, and trips breakers. Never judge from a single snapshot; observe time series under representative workloads.

### 12.3. View fielddata and global ordinals

~~~http
GET /_cat/fielddata?v&bytes=mb
~~~

~~~http
GET /_nodes/stats/indices/fielddata?fields=*
~~~

Identify fields with unusually high memory consumption. Cross-reference with mappings and the aggregation queries using those fields.

### 12.4. View cluster settings

~~~http
GET /_cluster/settings?include_defaults=true&flat_settings=true
~~~

Inspect settings such as:

- `search.max_buckets`.
- `indices.breaker.request.limit`.
- `indices.breaker.fielddata.limit`.
- `indices.breaker.total.limit`.
- `indices.breaker.total.use_real_memory`.
- `network.breaker.inflight_requests.limit`.

Some settings are static, others dynamic; do not alter settings via API unless version documentation and deployment permissions allow.

### 12.5. Monitor nodes and shards

~~~http
GET /_cat/nodes?v&h=name,heap.percent,ram.percent,cpu,load_1m
~~~

~~~http
GET /_cat/shards?v
~~~

Assess:

- Heap per node.
- Shard count per node.
- Oversized or skewed shards.
- Search queues and rejections via node stats / thread pools.
- Indexing/merge activity concurrent with aggregations.
- How many shards a request fans out to.

An aggregation fanning out across many shards requires reducing substantial intermediate state on the coordinating node. Shard design and concurrency directly govern cost.

## 13. How to reduce bucket and memory pressure

### 13.1. Reduce input cardinality

- Filter by tenant, status, time range, and document type.
- Aggregate only on fields meaningful to the dashboard.
- Avoid bucketing on random IDs or near-unique values unless necessary.
- Normalize data before indexing.
- Use `keyword`, numeric, and `date` fields properly.
- Keep UI-exposed dimension lists bounded.

### 13.2. Shrink the bucket tree

- Reduce `terms.size`.
- Add only sub-aggregations that are genuinely needed.
- Do not nest multiple large `terms` levels.
- Use `range` or `filters` for fixed business groups.
- Use coarser date intervals on overview dashboards.
- Bound `extended_bounds` and `hard_bounds`.
- Avoid emitting thousands of empty buckets when the UI only renders a few weeks.

### 13.3. Paginate instead of fetching everything

Use `composite` when scanning all values or combinations. Pick a modest page size, preserve `after_key`, and keep queries/sources constant. Avoid holding all buckets in application memory if pages can be streamed or written incrementally.

`composite` still consumes resources; load-test and limit concurrency for export jobs.

### 13.4. Choose appropriate metrics

- Use `cardinality` for approximate distinct counts when tolerance permits.
- Use `sum`/`avg`/`min`/`max` instead of `scripted_metric` for simple formulas.
- Use `top_metrics` instead of `top_hits` when only a few metric fields from the representative document are needed.
- Avoid storing entire documents in `scripted_metric` state.
- Set reasonable `precision_threshold` values.
- Never enable `fielddata` on `text` if a `keyword` subfield meets the need.

### 13.5. Cap concurrency

Even when a single request stays under breaker limits, concurrent aggregation requests can push combined memory past thresholds.

Applications should:

- Cap concurrent dashboard/export requests.
- Use queues or semaphores for heavy analytics jobs.
- Enforce timeouts and cancellation.
- Apply per-tenant or per-user rate limits.
- Isolate interactive search workloads from batch analytics if necessary.
- Bound request size and aggregation branch counts.
- Apply backpressure when the cluster begins returning 429s or rejections.

### 13.6. Do not raise breaker limits as the first step

Raising request, fielddata, or parent breaker limits lets operations consume more heap and narrows the safety margin before `OutOfMemoryError`.

Before changing limits, identify:

- Which breaker tripped.
- Which request and aggregation triggered the error.
- Sustained heap usage over time.
- Concurrent request counts.
- Participating shard counts.
- Active global ordinals/fielddata usage.
- Whether nodes have adequate RAM and proper heap sizing.
- Whether the workload can reduce buckets or paginate.

If a legitimate workload outgrows cluster capacity, scale nodes/resources or adjust architecture. Never mask unbounded queries by raising breakers.

## 14. REST lab: controlling buckets and observing breakers

This lab uses a dedicated index with mock data. You need an Elasticsearch HTTPS endpoint and an API key with permissions to create indices, bulk index, search, and read node stats/cluster settings for diagnostics. Never intentionally trigger an `OutOfMemoryError` or trip breakers on a shared cluster.

### 14.1. Setup

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_agg_limits_008"
~~~

These values are placeholders. Never commit API keys or put secrets in URLs/logs. If an index with that name already exists, choose another name; never delete indices you do not own.

### 14.2. Create mapping

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "order_id": { "type": "keyword" },
        "tenant_id": { "type": "keyword" },
        "category": { "type": "keyword" },
        "brand": { "type": "keyword" },
        "customer_id": { "type": "keyword" },
        "status": { "type": "keyword" },
        "created_at": { "type": "date" },
        "price_minor": { "type": "long" },
        "tags": { "type": "keyword" }
      }
    }
  }'
~~~

### 14.3. Index sample data

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_bulk?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @- <<'NDJSON'
{"index":{"_id":"o-001"}}
{"order_id":"o-001","tenant_id":"tenant-a","category":"electronics","brand":"acme","customer_id":"c-001","status":"paid","created_at":"2026-11-01T10:00:00Z","price_minor":120000,"tags":["audio","sale"]}
{"index":{"_id":"o-002"}}
{"order_id":"o-002","tenant_id":"tenant-a","category":"electronics","brand":"acme","customer_id":"c-002","status":"paid","created_at":"2026-11-02T10:00:00Z","price_minor":180000,"tags":["audio"]}
{"index":{"_id":"o-003"}}
{"order_id":"o-003","tenant_id":"tenant-a","category":"electronics","brand":"beta","customer_id":"c-001","status":"paid","created_at":"2026-11-03T10:00:00Z","price_minor":220000,"tags":["mobile"]}
{"index":{"_id":"o-004"}}
{"order_id":"o-004","tenant_id":"tenant-a","category":"electronics","brand":"beta","customer_id":"c-003","status":"refunded","created_at":"2026-11-04T10:00:00Z","price_minor":90000,"tags":["mobile","sale"]}
{"index":{"_id":"o-005"}}
{"order_id":"o-005","tenant_id":"tenant-a","category":"electronics","brand":"delta","customer_id":"c-004","status":"paid","created_at":"2026-11-05T10:00:00Z","price_minor":310000,"tags":["computer"]}
{"index":{"_id":"o-006"}}
{"order_id":"o-006","tenant_id":"tenant-a","category":"home","brand":"acme","customer_id":"c-002","status":"paid","created_at":"2026-11-06T10:00:00Z","price_minor":450000,"tags":["home"]}
{"index":{"_id":"o-007"}}
{"order_id":"o-007","tenant_id":"tenant-a","category":"home","brand":"beta","customer_id":"c-005","status":"paid","created_at":"2026-11-07T10:00:00Z","price_minor":520000,"tags":["home","sale"]}
{"index":{"_id":"o-008"}}
{"order_id":"o-008","tenant_id":"tenant-a","category":"sports","brand":"acme","customer_id":"c-006","status":"paid","created_at":"2026-11-08T10:00:00Z","price_minor":650000,"tags":["sport"]}
{"index":{"_id":"o-009"}}
{"order_id":"o-009","tenant_id":"tenant-a","category":"sports","brand":"delta","customer_id":"c-001","status":"paid","created_at":"2026-11-09T10:00:00Z","price_minor":720000,"tags":["sport","sale"]}
{"index":{"_id":"o-010"}}
{"order_id":"o-010","tenant_id":"tenant-b","category":"electronics","brand":"zenith","customer_id":"c-007","status":"paid","created_at":"2026-11-10T10:00:00Z","price_minor":880000,"tags":["audio"]}
{"index":{"_id":"o-011"}}
{"order_id":"o-011","tenant_id":"tenant-a","category":"sports","brand":"delta","customer_id":"c-006","status":"paid","created_at":"2026-11-11T10:00:00Z","price_minor":930000,"tags":["sport"]}
{"index":{"_id":"o-012"}}
{"order_id":"o-012","tenant_id":"tenant-a","category":"electronics","brand":"zenith","customer_id":"c-008","status":"paid","created_at":"2026-11-12T10:00:00Z","price_minor":990000,"tags":["computer","sale"]}
NDJSON
~~~

If the bulk response reports no errors and all 12 operations succeed, `_count` is expected to be 12.

### 14.4. Bounded terms aggregation

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 0,
    "query": {
      "bool": {
        "filter": [
          { "term": { "tenant_id": "tenant-a" } },
          { "term": { "status": "paid" } }
        ]
      }
    },
    "aggs": {
      "by_category": {
        "terms": {
          "field": "category",
          "size": 10
        },
        "aggs": {
          "by_brand": {
            "terms": {
              "field": "brand",
              "size": 10
            }
          }
        }
      }
    }
  }'
~~~

Results include only `tenant-a` and `paid` documents. Categories are expected to be `electronics`, `home`, and `sports`. The `by_brand` sub-aggregation runs inside each category. Because the corpus is small, bucket counts stay low.

### 14.5. Comparing cardinality with terms

Cardinality:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 0,
    "query": {
      "term": {
        "tenant_id": "tenant-a"
      }
    },
    "aggs": {
      "unique_customers_estimate": {
        "cardinality": {
          "field": "customer_id",
          "precision_threshold": 1000
        }
      }
    }
  }'
~~~

The result estimates distinct `customer_id` values in `tenant-a`. In a small fixture, the estimate may match the exact unique customer count, yet the API retains approximate semantics.

Using `terms` to return every `customer_id` would create one bucket per value and would not scale well on large datasets.

### 14.6. Composite pagination by category + brand

First page:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 0,
    "aggs": {
      "category_brand": {
        "composite": {
          "size": 3,
          "sources": [
            {
              "category": {
                "terms": {
                  "field": "category",
                  "order": "asc"
                }
              }
            },
            {
              "brand": {
                "terms": {
                  "field": "brand",
                  "order": "asc"
                }
              }
            }
          ]
        }
      }
    }
  }'
~~~

With this fixture, the first page begins with combinations ordered by `category` then `brand`. Copy the `after_key` object from the response into the next request:

~~~json
{
  "size": 0,
  "aggs": {
    "category_brand": {
      "composite": {
        "size": 3,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          },
          {
            "brand": {
              "terms": {
                "field": "brand",
                "order": "asc"
              }
            }
          }
        ],
        "after": {
          "category": "electronics",
          "brand": "delta"
        }
      }
    }
  }
}
~~~

`after` in this example illustrates continuing after `electronics`/`delta`. In practice, use the exact `after_key` from the prior response; never infer a value from the last bucket if the response supplies a different `after_key`.

### 14.7. Date histogram bounded to one month

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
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
      "daily_orders": {
        "date_histogram": {
          "field": "created_at",
          "calendar_interval": "day",
          "min_doc_count": 0,
          "extended_bounds": {
            "min": "2026-11-01T00:00:00Z",
            "max": "2026-11-30T00:00:00Z"
          },
          "hard_bounds": {
            "min": "2026-11-01T00:00:00Z",
            "max": "2026-11-30T00:00:00Z"
          }
        }
      }
    }
  }'
~~~

The response returns 30 daily buckets, including days with no documents. Try widening bounds to several years and observe bucket count; avoid generating heavy load on shared clusters.

### 14.8. Reading breaker stats and fielddata

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_nodes/stats/breaker" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_cat/fielddata?v&bytes=mb" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_nodes/stats/jvm" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Compare `estimated_size_in_bytes` against `limit_size_in_bytes` and observe `tripped`. Never intentionally lower breaker limits or create hundreds of thousands of buckets to trip a shared cluster.

### 14.9. Reading search.max_buckets

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_cluster/settings?include_defaults=true&flat_settings=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Locate `search.max_buckets` and check it against your aggregation design. The setting may sit under `defaults` if no persistent/transient override has been set.

### 14.10. Cleaning up the lab index

Run only after confirming you created the index and no longer need it:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

This command deletes the entire index. Never run it on business or shared indices.

## 15. Java and Spring Data Elasticsearch

### 15.1. Designing aggregation requests with a budget

At the application layer, never accept arbitrary `terms` sizes, `composite` page sizes, `precision_threshold` values, or aggregation depths from clients. Define per-endpoint budgets:

~~~java
public record AggregationLimits(
    int maxTermsBuckets,
    int compositePageSize,
    int maxDateBuckets,
    int maxFacetDimensions
) {}
~~~

Validation example:

~~~java
public void validate(AggregationRequest request, AggregationLimits limits) {
    if (request.termsSize() > limits.maxTermsBuckets()) {
        throw new IllegalArgumentException("terms size exceeds endpoint limit");
    }

    if (request.compositePageSize() > limits.compositePageSize()) {
        throw new IllegalArgumentException("composite page size exceeds endpoint limit");
    }

    if (request.facetDimensions().size() > limits.maxFacetDimensions()) {
        throw new IllegalArgumentException("too many aggregation dimensions");
    }
}
~~~

This is illustrative pseudocode. Exact APIs depend on your DTOs and Elasticsearch Java API Client version. The backend must validate before sending requests to the cluster.

### 15.2. Separating interactive analytics from exports

A dashboard endpoint typically needs the top 10 categories and a few metrics. An export job may need to scan hundreds of thousands of category/brand combinations.

Do not use the same request shape for both:

- Dashboard: small `terms` size, short date range, short timeout, and compact response.
- Export: `composite` pagination, bounded page size, `after_key` checkpoints, low concurrency, and controlled runtime.
- Exact reports: clarify count semantics and avoid approximate metrics when unacceptable.

### 15.3. Handling breaker exceptions

Applications must detect:

- HTTP 429 with error type `circuit_breaking_exception`.
- HTTP 400 with `too_many_buckets_exception`.
- Timeouts and shard failures.
- Rejected execution or overload errors.

Do not swallow all exceptions into empty responses. Emit structured logs containing endpoint, aggregation type, bucket limits, page size, tenant scope, and error type; avoid logging sensitive data.

For breaker exceptions, never immediately retry the exact same payload in a loop. Return a graceful temporary error or degrade to a simpler query per product policy.

### 15.4. Composite cursors in Java

Store `after_key` intact from the response for the next page:

~~~java
public record AggregationCursor(
    String queryFingerprint,
    Map<String, Object> afterKey,
    String tenantId,
    Instant expiresAt
) {}
~~~

Cursors must be signed or encrypted if exposed to clients. The backend verifies query fingerprint, tenant, permissions, and expiration before using `after_key`.

Never synthesize `after_key` from the last bucket. Never allow clients to alter bucket sources, ordering, or tenant filters between pages.

### 15.5. Spring Data Elasticsearch

Spring Data provides aggregation abstractions, though support for `composite`, `after_key`, and advanced aggregations varies by version. When fine-grained control is needed, use the Elasticsearch Java API Client inside a repository adapter or a compatible native query API.

Verify the serialized JSON request:

- `terms` `size` and `shard_size`.
- `composite` `sources`, `size`, and `after`.
- `date_histogram` intervals and bounds.
- `precision_threshold`.
- `size=0` when hits are unneeded.
- Tenant and time-range filters.
- Response `buckets` and `after_key`.
- Breaker and timeout error handling.

Do not assume repository abstractions automatically enforce application bucket budgets.

## 16. Benchmarking and operations

### 16.1. Benchmark matrix

| Run | Aggregation | Goal |
|---|---|---|
| A | `terms` size 10 | Baseline top buckets |
| B | `terms` size 100 | Impact of larger bucket responses |
| C | `terms` size 100 + higher `shard_size` | Accuracy vs. candidate cost |
| D | `cardinality` threshold 1000 | Distinct count with bounded memory |
| E | `cardinality` threshold 10000 | Precision vs. memory trade-off |
| F | `composite` size 100 | Bucket pagination cost |
| G | `date_histogram` day over 30 days | Time-series bucket count |
| H | `date_histogram` hour over 365 days | Bucket explosion scenario |
| I | `terms` + `top_hits` | Fetch phase and sub-aggregation impact |
| J | Same request under rising concurrency | Parent/request breaker pressure |

Keep corpus, mapping, shard count, and baseline query constant during comparisons. Run warm-ups, repeat runs, and record median/p95/p99.

### 16.2. Metrics to monitor

| Metric | Meaning |
|---|---|
| Search `took` and client latency | Server processing time and end-user wait time |
| Buckets returned | Bucket response size |
| Request breaker estimated/limit | Per-request memory pressure |
| Fielddata breaker estimated/limit | Fielddata/global ordinals pressure |
| Parent breaker estimated/limit | Overall tracked memory pressure |
| Breaker tripped count | Number of rejected operations |
| JVM heap used percent | Overall heap pressure |
| GC count/time | Garbage collection overhead |
| Fielddata/global ordinals memory | Which fields occupy heap |
| Response bytes | Serialization and network cost |
| Shard count/fan-out | Distributed execution fan-out |
| Query concurrency | Impact of simultaneous requests |
| Rejections | Signs of queue/thread pool saturation |

Never benchmark single requests in isolation. Production routinely sees multiple users running dashboards, exports, and searches concurrently.

### 16.3. Slow logs and Profile API

Search slow logs help pinpoint expensive aggregation requests. The Profile API breaks down execution time across query and aggregation components inside a single request, though profiling adds overhead and is not representative of production latency.

Use Profile to identify which aggregation branch is expensive; use node stats and breaker stats to observe memory; then re-benchmark with profiling disabled.

### 16.4. Operational thresholds

There is no single breaker or heap threshold that fits every cluster. Set alerts based on:

- Sustained high heap pressure.
- Rising breaker trip counts over time.
- Request breaker approaching limits during peak hours.
- Sudden jumps in fielddata/global ordinals after mapping or query changes.
- Search p95/p99 latency breaching SLOs.
- Rising rejections and thread pool queues.
- Shard or load imbalance across nodes.

When heap pressure remains high, diagnose the workload and memory sources before touching breaker limits.

## 17. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `too_many_buckets_exception` | Total buckets exceeded `search.max_buckets` | Lower `size`, trim nesting levels, widen intervals, or use `composite` |
| `circuit_breaking_exception` from request breaker | Oversized aggregation/request structure | Reduce cardinality, sub-aggregations, and concurrency |
| Fielddata breaker trips | Heavy `text` fielddata or large global ordinals | Use `keyword` fields, reduce cardinality or cache pressure |
| Parent breaker trips | Combined heap pressure from multiple activities | Identify hotspot nodes/workloads, reduce concurrency and memory |
| Inaccurate `terms` counts | Insufficient `shard_size` / local candidates | Increase `shard_size` carefully or change counting approach |
| Oversized `terms` response | `size` set too high | Lower `size` or switch to `composite` |
| `date_histogram` creates tens of thousands of buckets | Interval too fine, bounds too wide | Widen interval, restrict range and bounds |
| `cardinality` uses heavy memory | High `precision_threshold` or many concurrent aggs | Lower threshold and concurrent aggregation counts |
| Aggregation on `text` field is slow | Fielddata loaded into heap | Use a `keyword` subfield |
| `bucket_sort` does not reduce memory | Parent buckets already built before pipeline | Reduce parent `size` |
| `size=0` still trips circuit breaker | Aggregations still allocate buckets and memory structures | Simplify aggregation complexity |
| Single request works, concurrent requests fail | Combined memory exceeds parent breaker | Cap concurrency and apply backpressure |
| `composite` export too slow | Too many pages or suboptimal page size | Benchmark page size, query filters, and index design |
| Heap spikes after refresh | Global ordinals rebuilt or fielddata grew | Monitor refreshes, field usage, and eager ordinals |

### 17.1. Diagnostic sequence

1. Classify the error: `too_many_buckets_exception` vs. `circuit_breaking_exception`.
2. Inspect `search.max_buckets` and the expected total bucket tree.
3. Check `terms.size`, `shard_size`, and sub-aggregation nesting depth.
4. Check `date_histogram` interval, `min_doc_count`, and bounds.
5. Check `cardinality` `precision_threshold` and concurrent aggregation counts.
6. Read `_nodes/stats/breaker` to identify which breaker tripped.
7. Read JVM stats, fielddata stats, and heap pressure.
8. Pinpoint the nodes/shards and query patterns driving pressure.
9. Reduce buckets, candidates, sub-aggregations, or concurrency.
10. Re-benchmark on representative workloads before changing cluster settings.

## 18. Self-check exercises

1. Distinguish bucket count from document count.
2. If `terms.size = 100` and each bucket holds a 365-day `date_histogram`, what is the estimated maximum number of daily buckets?
3. What does `search.max_buckets` limit and what is its current default?
4. Why doesn't `size=0` make aggregations free?
5. Distinguish `terms` `size` and `shard_size`.
6. Why can `terms` `doc_count` be approximate across multiple shards?
7. What do `sum_other_doc_count` and `doc_count_error_upper_bound` tell you?
8. When should `filters` aggregation be used instead of `terms`?
9. Why is `cardinality` better than `terms` when only an approximate distinct count is needed?
10. How does `precision_threshold` affect memory and accuracy?
11. How do `extended_bounds` and `hard_bounds` differ?
12. Why can an hourly `date_histogram` spanning multiple years cause bucket explosion?
13. Which use case does `composite` aggregation solve where a huge `terms.size` is unsuitable?
14. Why must you use the returned `after_key` rather than the last bucket's key?
15. Does `bucket_sort` reduce the work of creating parent buckets?
16. Distinguish the request, fielddata, and parent circuit breakers.
17. Which HTTP status does `circuit_breaking_exception` typically return?
18. Why shouldn't you immediately retry the exact same aggregation request after a breaker trip?
19. How do you monitor breaker and fielddata memory using the Node Stats API?
20. How should aggregation budget policies differ between dashboards and exports?

## 19. Pre-release checklist for heavy aggregations

- [ ] Estimated parent buckets, child buckets, and parallel branches.
- [ ] Expected total buckets sit comfortably below `search.max_buckets` with headroom.
- [ ] `terms.size` matches only the buckets the UI needs.
- [ ] `shard_size` is increased only when accuracy requires it.
- [ ] `doc_count_error_upper_bound` and `sum_other_doc_count` have been evaluated.
- [ ] Baseline query filters tenant, status, and time range appropriately.
- [ ] Not aggregating on `text` fields with `fielddata` when `keyword` fits.
- [ ] `cardinality` `precision_threshold` is chosen per accuracy requirements.
- [ ] `date_histogram` interval, `min_doc_count`, and bounds are capped.
- [ ] `composite` uses a moderate page size and intact `after_key`.
- [ ] Not relying on `bucket_sort`/`bucket_selector` to avoid creating parent buckets.
- [ ] `top_hits` and nested sub-aggregations are bounded.
- [ ] Benchmarked under concurrent requests.
- [ ] Monitored request, fielddata, and parent breaker stats.
- [ ] Monitored JVM heap, GC, and shard skew.
- [ ] Dedicated error handling exists for `too_many_buckets_exception` and `circuit_breaking_exception`.
- [ ] No infinite retries of identical payloads after breaker trips.
- [ ] Breaker limits are not raised before understanding memory sources and capacity.
- [ ] Large exports are paginated with concurrency limits.
- [ ] Regression tests cover bucket counts, `after_key`, and error paths.

## 20. Official references

- [Elasticsearch — Search settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/search-settings): `search.max_buckets` and search limits.
- [Elasticsearch — Circuit breaker settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/circuit-breaker-settings): parent, request, fielddata, and other breaker settings.
- [Elasticsearch — Circuit breaker errors](https://www.elastic.co/docs/troubleshoot/elasticsearch/circuit-breaker-errors): error responses and diagnostics.
- [Elasticsearch — High JVM memory pressure](https://www.elastic.co/docs/troubleshoot/elasticsearch/high-jvm-memory-pressure): handling heap pressure and heavy aggregation queries.
- [Elasticsearch — Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation): `size`, `shard_size`, count accuracy, and fielddata.
- [Elasticsearch — Cardinality aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-cardinality-aggregation): HyperLogLog++, `precision_threshold`, and memory trade-offs.
- [Elasticsearch — Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation): bucket pagination, sources, and `after_key`.
- [Elasticsearch — Bucket sort aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-pipeline-bucket-sort-aggregation): pipeline execution after parent buckets.
- [Elasticsearch — Field data cache settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/field-data-cache-settings): fielddata/global ordinals cache.
- [Elasticsearch — Get node statistics API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats): breaker, JVM, and fielddata metrics.

**Takeaway:** `search.max_buckets` limits total buckets per response; circuit breakers guard estimated memory across different operations. Reduce cardinality, sizes, and bucket nesting depth, cap date ranges, use `composite` to scan large bucket sets, monitor fielddata/global ordinals and breaker stats, and only then evaluate adjusting cluster capacity.
