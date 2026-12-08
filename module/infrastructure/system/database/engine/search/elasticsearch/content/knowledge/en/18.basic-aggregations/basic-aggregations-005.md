# Terms Aggregation, size, shard_size, and Count Error

## 1. Why Can Counting Top Categories Be Inexact?

A store has millions of products distributed across multiple shards. A dashboard needs to display the 10 brands with the most products. A `terms` aggregation query returns a list of buckets and document counts per bucket, yet the counts sometimes do not match direct checks for individual brands.

The reason lies in how Elasticsearch executes distributed aggregations:

- Each shard computes candidate buckets from its local data.
- Each shard sends only a limited number of candidate buckets to the coordinating node.
- The coordinating node merges candidates and selects the global top buckets.
- A term with a large cluster-wide count that is spread thinly across shards may fail to make the candidate list on some shards.

Therefore, **the Terms aggregation is a distributed top-bucket aggregation that trades off accuracy against cost**. Two critical parameters are:

- `size`: the final number of buckets returned to the client.
- `shard_size`: the number of candidate buckets each shard sends to the coordinating node.

Increasing `size` returns more buckets. Increasing `shard_size` generally improves `doc_count` accuracy for top buckets, but increases network transfer and memory usage on the coordinating node.

This lesson belongs to the **Basic Aggregations** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module. Its content connects Query DSL, `keyword` mappings, document data analysis, shards, performance, and Java/Spring Data Elasticsearch integration.

### Learning Objectives

After this lesson, you will be able to:

1. Understand buckets and document counts in a Terms aggregation.
2. Distinguish `size` from `shard_size` during top-terms calculation.
3. Read `doc_count_error_upper_bound`, per-bucket errors, and `sum_other_doc_count`.
4. Know when document counts are exact, bounded in error, or cannot determine an error bound.
5. Use `min_doc_count` and `shard_min_doc_count` properly.
6. Understand the impact of ordering, multi-valued fields, and cardinality.
7. Choose between Terms aggregation, Composite aggregation, or other summarization approaches based on requirements.
8. Practice with the REST API and call aggregations from Java API Client/Spring.

## 2. How Does a Terms Aggregation Create Buckets?

A Terms aggregation groups documents by each distinct value of a field. Each value creates a bucket; `doc_count` is the number of documents in that bucket.

Suppose we have the data:

| Document | category |
|---|---|
| p-1001 | keyboard |
| p-1002 | mouse |
| p-1003 | keyboard |
| p-1004 | monitor |
| p-1005 | keyboard |

A Terms aggregation on `category` produces:

| Bucket key | doc_count |
|---|---:|
| keyboard | 3 |
| mouse | 1 |
| monitor | 1 |

`doc_count` counts documents containing that value, not the number of times a string appears in JSON or inventory stock quantities. If you need total stock quantity, use a metric aggregation on a numeric field like `stock_quantity`.

### 2.1. Use Fields of an Appropriate Type

Terms aggregations are commonly run on:

- `keyword`: category, brand, status, tag, business codes.
- Numeric types: numeric fields when grouping by exact numeric values.
- `boolean`, `ip`, and other types capable of forming term buckets.

Avoid running Terms aggregations directly on default `text` fields, because `fielddata` is disabled by default and enabling it can consume substantial heap. If you need both full-text search and exact grouping, use a multi-field:

```json
{
  "name": {
    "type": "text",
    "fields": {
      "raw": {
        "type": "keyword"
      }
    }
  }
}
```

Run content searches on `name`; run aggregations on `name.raw`.

## 3. Distributed Terms Aggregation Mechanics

Suppose an index has 4 primary shards. A Terms aggregation wants the top 3 categories:

```text
Client
  |
  | Search request + terms(size=3)
  v
Coordinating node
  |
  +------> Shard 0: select local candidate buckets
  |
  +------> Shard 1: select local candidate buckets
  |
  +------> Shard 2: select local candidate buckets
  |
  +------> Shard 3: select local candidate buckets
  |
  v
Each shard sends up to shard_size candidate buckets
  |
  v
Coordinating node merges doc_count by key
  |
  v
Select global top size buckets
  |
  v
Response returns buckets + error metadata
```

Each shard only knows its local data. If a brand ranks 4th on every individual shard yet ranks 1st across the whole cluster, shards might omit that brand from the candidates sent to the coordinator when `shard_size` is too small. The coordinator cannot add counts it never received.

This is why a Terms aggregation can return top buckets in an approximately right order while having an understated `doc_count`.

### 3.1. Skewed Distribution Example

Suppose there are 3 shards and we want the top 2 brands:

| Shard | Brand A | Brand B | Brand C |
|---|---:|---:|---:|
| Shard 0 | 100 | 95 | 90 |
| Shard 1 | 5 | 100 | 95 |
| Shard 2 | 5 | 95 | 100 |
| Total | 110 | 290 | 285 |

If each shard sends only one candidate bucket, Shard 0 may send only Brand A, while the other two shards send Brand B or C. The coordinator misses counts for brands on shards that did not send them, leading to undercounted global totals.

This example illustrates the mechanism rather than a fixed Elasticsearch output. Actual candidates depend on `shard_size`, document distribution, and bucket ordering on each shard.

## 4. Preparing the REST Lab

The commands below run in Kibana Dev Tools or a REST client on a test cluster. Use a dedicated `products-terms-lab` index. Configuring one primary shard and zero replicas is strictly for a single-node lab; production requires appropriate shard and replica counts.

### Step 1 — Create the Mapping

```http
PUT /products-terms-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "brand": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "tags": {
        "type": "keyword"
      },
      "price_vnd": {
        "type": "long"
      },
      "stock_quantity": {
        "type": "integer"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

`category`, `brand`, `status`, and `tags` are `keyword` for grouping by exact value. `price_vnd` and `stock_quantity` are numeric fields usable in metric and range aggregations.

### Step 2 — Load Sample Data

```http
POST /products-terms-lab/_bulk?refresh=wait_for
{"index":{"_id":"p-1001"}}
{"product_id":"p-1001","tenant_id":"tenant-a","category":"keyboard","brand":"Logitech","status":"active","tags":["wireless","office"],"price_vnd":1290000,"stock_quantity":12,"created_at":"2026-11-01T10:00:00Z"}
{"index":{"_id":"p-1002"}}
{"product_id":"p-1002","tenant_id":"tenant-a","category":"keyboard","brand":"Keychron","status":"active","tags":["mechanical","office"],"price_vnd":1890000,"stock_quantity":8,"created_at":"2026-11-02T10:00:00Z"}
{"index":{"_id":"p-1003"}}
{"product_id":"p-1003","tenant_id":"tenant-b","category":"mouse","brand":"Logitech","status":"active","tags":["wireless","gaming"],"price_vnd":490000,"stock_quantity":30,"created_at":"2026-11-03T10:00:00Z"}
{"index":{"_id":"p-1004"}}
{"product_id":"p-1004","tenant_id":"tenant-a","category":"keyboard","brand":"Logitech","status":"inactive","tags":["mechanical","gaming"],"price_vnd":1590000,"stock_quantity":0,"created_at":"2026-11-04T10:00:00Z"}
{"index":{"_id":"p-1005"}}
{"product_id":"p-1005","tenant_id":"tenant-b","category":"monitor","brand":"Dell","status":"active","tags":["office","display"],"price_vnd":3690000,"stock_quantity":5,"created_at":"2026-11-05T10:00:00Z"}
{"index":{"_id":"p-1006"}}
{"product_id":"p-1006","tenant_id":"tenant-a","category":"mouse","brand":"Logitech","status":"active","tags":["wireless","office"],"price_vnd":590000,"stock_quantity":22,"created_at":"2026-11-06T10:00:00Z"}
{"index":{"_id":"p-1007"}}
{"product_id":"p-1007","tenant_id":"tenant-a","category":"keyboard","brand":"Keychron","status":"active","tags":["mechanical"],"price_vnd":2190000,"stock_quantity":4,"created_at":"2026-11-07T10:00:00Z"}
{"index":{"_id":"p-1008"}}
{"product_id":"p-1008","tenant_id":"tenant-b","category":"monitor","brand":"Dell","status":"active","tags":["display","office"],"price_vnd":4290000,"stock_quantity":7,"created_at":"2026-11-08T10:00:00Z"}
```

The bulk body is NDJSON, not a JSON array. Each action and source is on its own line; real requests require a trailing newline. Check `errors` and each item under `items`. `refresh=wait_for` makes the lab data searchable right after writing.

## 5. Basic Terms Aggregation

Use `size: 0` to retrieve only aggregations without a hits list:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "categories": {
      "terms": {
        "field": "category"
      }
    }
  }
}
```

The response looks like:

```json
{
  "aggregations": {
    "categories": {
      "doc_count_error_upper_bound": 0,
      "sum_other_doc_count": 0,
      "buckets": [
        { "key": "keyboard", "doc_count": 4 },
        { "key": "monitor", "doc_count": 2 },
        { "key": "mouse", "doc_count": 2 }
      ]
    }
  }
}
```

This is an illustrative response for the lab dataset, not a guarantee that every cluster will return the same ordering or error fields. With a single primary shard and all buckets returned, the counts in this example can be determined accurately.

### 5.1. `size`: Number of Buckets Returned

`size` controls the maximum number of buckets returned after the coordinator merges shard results:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "top_brands": {
      "terms": {
        "field": "brand",
        "size": 2
      }
    }
  }
}
```

If there are 20 distinct brands but `size: 2`, the response returns only the top two buckets according to the selected ordering. Other buckets do not appear in the `buckets` array.

`size` is not the number of documents read, nor does it cap the total documents evaluated by the aggregation. It limits the number of returned buckets.

### 5.2. `shard_size`: Number of Candidates Sent by Each Shard

Example:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "top_brands": {
      "terms": {
        "field": "brand",
        "size": 2,
        "shard_size": 10
      }
    }
  }
}
```

`shard_size` increases the number of candidate buckets sent from each shard to the coordinator. It often improves counts and top buckets when data is distributed.

By default, Elasticsearch typically calculates `shard_size` larger than `size`; a common default formula is:

\[
shard\_size = size \times 1.5 + 10
\]

Default values and calculations may vary by version and ordering type. Unless you have a specific reason, let Elasticsearch pick the default before tuning.

## 6. Distinguishing size and shard_size

| Parameter | Applied where? | Effect | Primary cost |
|---|---|---|---|
| `size` | Final output after merging | Number of buckets returned to client | Larger response, more buckets retained on coordinator |
| `shard_size` | Each shard before sending candidates | Increases terms considered during merging | Network, heap, and coordinator merge work |

Example with 5 shards:

- `size=10`, `shard_size=25`: each shard sends up to 25 candidates; the coordinator merges and returns at most 10 buckets.
- `size=50`, default `shard_size`: the client receives at most 50 buckets; each shard typically sends more than 50 candidates using the default heuristic.

### 6.1. When to Increase size

Increase `size` when the UI or report genuinely needs to display more buckets—for instance, expanding a dashboard from top 5 categories to top 20.

### 6.2. When to Increase shard_size

Increase `shard_size` when:

- Top buckets look right, but `doc_count` is understated.
- The dataset is spread across many shards.
- Globally popular terms are not always in the local top terms of each shard.
- Current count errors affect business decisions.

Increasing `shard_size` does not guarantee accuracy for every ordering type. It improves the coordinator's chance of receiving enough candidates, but does not replace choosing an appropriate ordering.

### 6.3. Do Not Set shard_size Excessively Large on Instinct

If each shard sends thousands or tens of thousands of buckets:

- Internal responses between shards and the coordinator grow larger.
- The coordinator needs heap to hold and merge many buckets.
- CPU and network usage rise.
- Nested aggregations multiply the cost by the bucket count.

Increase incrementally while measuring latency, heap, circuit breakers, and error. Avoid setting `shard_size` to the full cardinality if you only need the top 10.

## 7. Reading Count Error Fields in Responses

Terms aggregations include important fields:

| Field | Meaning |
|---|---|
| `doc_count` | Number of documents recorded in the bucket. |
| `doc_count_error_upper_bound` | Upper bound on potential missing document count, when Elasticsearch can compute it. |
| `sum_other_doc_count` | Sum of document counts contributed to buckets not returned. |
| `show_term_doc_count_error` | Requests returning per-bucket count error in the response when ordering supports error calculation. |

### 7.1. `doc_count_error_upper_bound`

At the aggregation level:

- `0`: document counts of the returned buckets are exact according to aggregation statistics.
- Positive number: counts could be understated, with the maximum missing count bounded by this number.
- `-1`: Elasticsearch cannot provide a meaningful upper bound for the ordering in use.

This is an **upper bound on possible missing count**, not a count of documents guaranteed to be missing. A value of 7 does not mean every bucket is missing 7 documents.

### 7.2. Per-Bucket Error

You can request:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "top_brands": {
      "terms": {
        "field": "brand",
        "size": 5,
        "show_term_doc_count_error": true
      }
    }
  }
}
```

When ordering supports error calculation, each bucket can include its own `doc_count_error_upper_bound`. This helps identify which buckets have more reliable counts. Not every ordering type supports error bounds; when indeterminable, the response may use `-1` at the appropriate level.

### 7.3. When Can Counts Be Exact?

- With a single shard, there is no missing-candidate error from cross-shard merging; however, other aggregation and data limits still apply.
- When ordering by key, Elasticsearch can compute exact counts for returned buckets because every shard contributes for the selected keys.
- When ordering by `_count desc`, Elasticsearch can provide an error bound, and raising `shard_size` generally improves accuracy.
- With orderings that do not support bounds, do not assume counts are exact simply because top buckets look reasonable.

Do not take a response with `doc_count_error_upper_bound: 0` in a single-shard lab and conclude a multi-shard production cluster will always be exact.

## 8. sum_other_doc_count Is Not the Number of Remaining Buckets

`sum_other_doc_count` is the total document count added into buckets that were not returned due to `size` limits or bucket filtering.

For example:

| Category | doc_count |
|---|---:|
| keyboard | 100 |
| mouse | 80 |
| monitor | 50 |
| camera | 20 |
| speaker | 10 |

If `size=2`, the response returns `keyboard` and `mouse`; the remaining buckets contribute `sum_other_doc_count = 80` in this simple case.

Do not interpret this field as:

- The number of omitted buckets.
- The number of unique documents outside the top buckets.
- The total index documents not appearing in the first two buckets.

If the field is multi-valued, one document can contribute to multiple buckets. The sum of bucket counts plus `sum_other_doc_count` can then exceed the number of unique documents.

## 9. Ordering and Accuracy

Ordering directly impacts the Terms aggregation's ability to estimate errors.

### 9.1. Ordering by Count Descending

This is the common case:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "top_brands": {
      "terms": {
        "field": "brand",
        "size": 10,
        "order": {
          "_count": "desc"
        },
        "show_term_doc_count_error": true
      }
    }
  }
}
```

Elasticsearch can estimate the upper bound of error caused by shards not sending every bucket. This ordering is usually appropriate when you want the most popular top terms.

### 9.2. Ordering by Key

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "brands_alphabetical": {
      "terms": {
        "field": "brand",
        "size": 20,
        "order": {
          "_key": "asc"
        }
      }
    }
  }
}
```

Ordering by `_key` sorts by term value. With key ordering, returned bucket counts can be computed accurately because the coordinator knows which keys to collect from shards, though this does not give you the highest-count top buckets.

### 9.3. Avoid Ordering by Count Ascending

`_count: asc` ordering is generally unreliable in multi-shard environments. A term with low counts on individual shards may be dropped from shard candidate lists even though its global count is not the smallest.

If you need the rarest terms, consider alternatives:

- Use a `composite` aggregation to paginate buckets by key and compare/sort in the application layer.
- Use a `filter` or narrow query if the terms to check are already known.
- Build offline/materialized summary reports if this is a frequent requirement.

### 9.4. Ordering by Sub-Aggregation

Ordering Terms buckets by a child metric such as total revenue can yield a different ranking than document count. However, distributed candidate selection across shards means ordering by a sub-aggregation does not always guarantee an accurate global top list.

Some cases—such as ordering by descending `max` or ascending `min`—have safety properties documented by Elasticsearch; general cases may return inaccurate results without useful error bounds. Only use complex orderings after verifying the guarantees of the metric type and server version.

## 10. min_doc_count and shard_min_doc_count

These two parameters have similar names but operate at different stages.

| Parameter | Applied | Meaning |
|---|---|---|
| `min_doc_count` | After merging at the coordinator | Only return buckets whose global document count meets the threshold. |
| `shard_min_doc_count` | On each shard | Drop buckets with low local counts before sending candidates. |

### 10.1. min_doc_count

Example returning only brands with at least 3 documents:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "min_doc_count": 3
      }
    }
  }
}
```

The threshold is evaluated against the merged count. This expresses "the bucket must contain at least N documents globally."

### 10.2. shard_min_doc_count

Example:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 20,
        "shard_min_doc_count": 2
      }
    }
  }
}
```

This threshold eliminates terms with low local counts on individual shards. If a brand appears once per shard across many shards—making it quite common overall—it could be filtered out on every shard and vanish from the final result.

Therefore, keep `shard_min_doc_count` at its default of `0` unless you have a clear reason and have verified the data distribution. When filtering by global count, prefer `min_doc_count`.

## 11. Pre-Aggregation Filtering and Multi-Valued Fields

### 11.1. Using query to Restrict Aggregated Data

Example aggregating only active products of tenant A:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "active" } }
      ]
    }
  },
  "aggs": {
    "categories": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
```

The query filter restricts the input document set for both hits and aggregations.

### 11.2. Distinguishing post_filter

`post_filter` only filters hits after aggregations, so aggregations still compute over the document set selected by the initial query:

```http
GET /products-terms-lab/_search
{
  "size": 10,
  "query": {
    "match_all": {}
  },
  "post_filter": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "by_status": {
      "terms": {
        "field": "status"
      }
    }
  }
}
```

This pattern is useful for faceted search UIs that want to show aggregation counts unaffected by the currently selected filter. If you want aggregations filtered too, put the condition in `query` or use an appropriate `filter` aggregation.

### 11.3. Multi-Valued Fields

A document can contain:

```json
{
  "product_id": "p-1001",
  "tags": ["wireless", "office", "bluetooth"]
}
```

A Terms aggregation on `tags` creates a bucket for each tag. The document above contributes 1 to each of the `wireless`, `office`, and `bluetooth` buckets. Consequently:

- One document can appear in multiple buckets.
- The sum of `doc_count` across all buckets can exceed the number of unique documents.
- `sum_other_doc_count` is also a sum of count contributions from unreturned buckets, not a distinct document count.

## 12. Sub-Aggregations: Metrics Inside Each Term

Terms aggregations are commonly used as parent buckets to compute per-group metrics.

Example computing average price and total stock quantity by category:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "categories": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price_vnd"
          }
        },
        "total_stock": {
          "sum": {
            "field": "stock_quantity"
          }
        },
        "price_range": {
          "stats": {
            "field": "price_vnd"
          }
        }
      }
    }
  }
}
```

Each category bucket contains:

- `doc_count`: number of products in the category.
- `average_price`: average price of documents with values.
- `total_stock`: sum of `stock_quantity`.
- `price_range`: `count`, `min`, `max`, `avg`, and `sum` of price.

### 12.1. Bucket Counts and Metrics Can Have Different Errors

If a distributed Terms aggregation misses a candidate or document contribution, child metrics computed over the documents collected for that bucket can also be understated. Increasing `shard_size` can improve candidate and metric completeness, though errors and ordering still need evaluation.

Do not treat `doc_count_error_upper_bound` as an error bound directly applicable to every child metric. It describes the bucket's document count error; totals, averages, or other metrics must be evaluated according to their own semantics and data.

## 13. include, exclude, and missing

### 13.1. Include/exclude

You can restrict which terms enter the aggregation:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "selected_brands": {
      "terms": {
        "field": "brand",
        "include": ["Logitech", "Dell"],
        "size": 10
      }
    }
  }
}
```

`include` and `exclude` support lists or patterns depending on field type and API syntax. Regex `include`/`exclude` can be useful, but avoid overly broad patterns that cause unnecessary overhead.

### 13.2. Missing

Documents missing the field normally do not create a bucket in a Terms aggregation. You can group them under a placeholder value:

```http
GET /products-terms-lab/_search
{
  "size": 0,
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "missing": "(unknown)"
      }
    }
  }
}
```

`missing` does not alter source documents; it only assigns a fallback value when the aggregation encounters documents missing the field.

## 14. Cardinality and Cost

Cardinality is the number of distinct values of a field. A `category` field usually has low cardinality; a user ID, session ID, or URL can have very high cardinality.

Running a Terms aggregation on a high-cardinality field can produce many candidate buckets and consume significant resources.

### 14.1. Costs to Watch

- Coordinating node heap when merging buckets.
- Global ordinals used for many `keyword` field types.
- Number of participating shards and candidate volume per shard.
- Number of buckets created at parent levels and in sub-aggregations.
- Response and network payload size.
- Refresh/rebuild time for global ordinals after data changes.

### 14.2. Optimization

1. Aggregate only on fields meaningful for reporting.
2. Keep `size` small and matched to UI needs.
3. Increase `shard_size` with measurement to reduce error.
4. Put query filters before aggregations to shrink the input document set.
5. Avoid nesting multiple high-cardinality Terms aggregations.
6. Use proper source/mapping; do not enable `fielddata` on `text` just for convenience.
7. Monitor heap, latency, and aggregation circuit breakers.
8. For repeated aggregations on rarely changing `keyword` fields, evaluate `eager_global_ordinals` if building ordinals at refresh time suits your workload.

### 14.3. When to Use Composite Aggregation?

Terms aggregation fits when you want the top buckets. If you need to paginate through **all buckets**, Composite aggregation is typically better suited because it supports pagination via `after_key`.

Do not raise `size` to hundreds of thousands just to retrieve every distinct value. That can overload both the response and the coordinator. Composite aggregation is built for batch bucket traversal.

## 15. Practice: Inspecting Errors Across Multiple Shards

The single-shard lab above helps explain aggregation structure, but it cannot reproduce missing-candidate errors across shards. To investigate:

1. Create a separate test index with multiple primary shards.
2. Load a larger dataset with term values distributed unevenly across shards.
3. Run a Terms aggregation with a small `size` and a low `shard_size` (though not below what results require).
4. Record top buckets, `doc_count_error_upper_bound`, and `sum_other_doc_count`.
5. Increase `shard_size` step by step and compare.
6. Run a baseline verification by iterating data or counting known terms individually on the test index.
7. Measure latency, heap, and response size in each run.

Example test query:

```http
GET /products-terms-multishard-lab/_search
{
  "size": 0,
  "aggs": {
    "top_brands": {
      "terms": {
        "field": "brand",
        "size": 5,
        "shard_size": 8,
        "show_term_doc_count_error": true
      }
    }
  }
}
```

Then try a larger `shard_size`:

```http
GET /products-terms-multishard-lab/_search
{
  "size": 0,
  "aggs": {
    "top_brands": {
      "terms": {
        "field": "brand",
        "size": 5,
        "shard_size": 40,
        "show_term_doc_count_error": true
      }
    }
  }
}
```

The dataset and shard distribution determine whether a difference is observed. If both requests return identical results, that does not prove `shard_size` has no effect; all top terms may already have appeared in the initial candidate lists.

## 16. Java API Client Integration

Example using the Elasticsearch Java API Client to run a Terms aggregation and read buckets:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch._types.aggregations.StringTermsBucket;
import java.io.IOException;

public class ProductAggregationService {
    private final ElasticsearchClient client;

    public ProductAggregationService(ElasticsearchClient client) {
        this.client = client;
    }

    public void topBrands() throws IOException {
        SearchResponse<Void> response = client.search(s -> s
                .index("products-terms-lab")
                .size(0)
                .aggregations("top_brands", a -> a
                    .terms(t -> t
                        .field("brand")
                        .size(5)
                        .shardSize(20)
                        .showTermDocCountError(true)
                    )
                ),
            Void.class
        );

        var terms = response.aggregations()
            .get("top_brands")
            .sterms();

        System.out.println(
            "aggregation error bound = " +
            terms.docCountErrorUpperBound()
        );
        System.out.println(
            "sum other doc count = " +
            terms.sumOtherDocCount()
        );

        for (StringTermsBucket bucket : terms.buckets().array()) {
            System.out.printf(
                "%s: %d (error <= %d)%n",
                bucket.key().stringValue(),
                bucket.docCount(),
                bucket.docCountErrorUpperBound()
            );
        }
    }
}
```

This example uses the string terms aggregation type. Generated type names, accessors, or numeric types may vary across Java API Client versions; use a dependency compatible with your server and check generated APIs in your IDE. Per-bucket errors are only meaningful when ordering supports error calculation and it was requested.

### 16.1. Placing in a Spring Service

You can inject `ElasticsearchClient` as a bean in a Spring Boot application and invoke the service above from an internal endpoint or scheduled reporting job.

Never let a controller accept arbitrary raw field names, index names, or aggregation DSL from clients. Whitelist aggregation fields, cap `size`/`shard_size`, validate tenants, and set appropriate timeouts.

## 17. Common Issues and Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| Missing globally popular bucket | Small `shard_size`; term missed candidate list on some shards | Increase `shard_size` thoughtfully and check error bounds. |
| Bucket `doc_count` lower than expected | Candidate missed shard contributions | Enable `show_term_doc_count_error` with supported ordering; increase `shard_size` or verify with a direct count. |
| `doc_count_error_upper_bound = -1` | Ordering does not support upper bound calculation | Switch to a suitable ordering or verify by other means; do not assume exact counts. |
| Large `sum_other_doc_count` | Many buckets fall outside top `size` | Increase `size` if the UI needs more buckets; use Composite to paginate all. |
| Sum of bucket counts exceeds document count | Multi-valued field; documents contribute to multiple buckets | Normal behavior; do not treat total bucket count as unique document count. |
| Terms aggregation on `text` reports `fielddata` disabled | Aggregating a `text` field | Use a `keyword` subfield; enable `fielddata` only after evaluating heap impact. |
| Increasing `shard_size` slows queries | Too many candidates sent and merged | Reduce `shard_size` to an adequate level, reduce sub-aggregations, or filter input data. |
| Rare buckets disappear | `shard_min_doc_count` drops low local-count candidates | Keep default `0` or lower threshold; use `min_doc_count` for global criteria. |
| Top terms change when adding shards | Candidate stats and data distribution changed | Review shard distribution, `shard_size`, and ordering. |
| Ascending count sort unreliable | Shards may drop low local-count terms | Avoid `_count asc` for rarest terms; consider Composite or separate workflows. |
| Sub-aggregation metric mismatches report | Bucket missed document contributions or unsafe ordering | Check errors, ordering, and verify metrics via reference query/batch. |

## 18. Pre-Dashboard Aggregation Checklist

**Mapping and Scope**

- Does the aggregated field have an appropriate `keyword`/numeric type?
- Do you need tenant, status, or time-range filters before aggregating?
- Is the field multi-valued?
- Are documents missing the field handled?

**Accuracy**

- Does ordering match the top-bucket goal?
- Is `size` sufficient for the number of buckets to display?
- Does `shard_size` provide enough candidates for the shard distribution?
- Are `doc_count_error_upper_bound` and `sum_other_doc_count` being read?
- Is `show_term_doc_count_error` needed?
- Is `shard_min_doc_count` used cautiously?

**Performance**

- What is the field's cardinality?
- Are there too many buckets or nested sub-aggregations?
- Should Composite be used instead of a huge `size`?
- Have heap, latency, response size, and circuit breakers been measured?

**Business Correctness**

- Does the dashboard need top N or all values?
- Is count measuring documents, tag assignments, or total quantity?
- Is `sum_other_doc_count` being mistaken for omitted unique documents?
- Have results been verified against baseline data?

## 19. Practice Exercises and Self-Check Questions

### Exercise 1 — Top Categories and Brands

In `products-terms-lab`:

1. Create Terms aggregations on `category` and `brand`.
2. Try `size=2` and `size=5`.
3. Record buckets and `sum_other_doc_count`.
4. Explain why `size` is not the number of documents read.

### Exercise 2 — Experimenting with size and shard_size

Create a multi-shard test index with skewed `brand` distribution:

1. Run `size=5` with a small `shard_size`.
2. Enable `show_term_doc_count_error`.
3. Increase `shard_size` to a larger value.
4. Compare top buckets, count errors, latency, and response size.
5. Note which dataset characteristics produced the difference.

### Exercise 3 — min_doc_count and shard_min_doc_count

Create a term appearing once across many shards with a large global count. Try different `min_doc_count` and `shard_min_doc_count` values. Explain why `shard_min_doc_count` can drop the term before the merge step.

### Exercise 4 — Sub-Aggregations

Compute average price and total stock by category. Compare results against reference queries per category. Analyze the impact if the Terms aggregation has document count errors.

### Exercise 5 — Multi-Valued Fields

Aggregate on `tags` and explain why the sum of bucket `doc_count` values can exceed the document count. Compare `sum_other_doc_count` with the number of unique documents in the index.

### Questions

1. How does a Terms aggregation build buckets from a field?
2. At which stage do `size` and `shard_size` differ?
3. Why can a larger `shard_size` improve counts?
4. What do `doc_count_error_upper_bound` values of `0`, positive integers, and `-1` mean?
5. Is `sum_other_doc_count` the number of unique documents outside the top N?
6. When can counts under key ordering be exact?
7. Why is `_count asc` unsuitable for finding the rarest terms across multiple shards?
8. How does `min_doc_count` differ from `shard_min_doc_count`?
9. Why do multi-valued fields push total bucket counts above document counts?
10. When should you choose Composite aggregation over Terms aggregation?

## 20. Official References

- [Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation): `size`, `shard_size`, ordering, count error, and Terms options.
- [Aggregations](https://www.elastic.co/docs/explore-analyze/query-filter/aggregations): bucket and metric aggregation concepts.
- [Keyword field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword): field mapping for exact match and aggregations.
- [Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation): paginating buckets with `after_key`.
- [Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search): queries, filters, and aggregations in Search requests.

**Takeaway:** Terms aggregations select top buckets from candidates returned by each shard. `size` determines how many buckets are returned; `shard_size` determines how many candidates each shard sends to the coordinator. Read `doc_count_error_upper_bound` to understand error bounds, `sum_other_doc_count` to see counts outside returned buckets, and enable `show_term_doc_count_error` when per-bucket errors are needed. Choose ordering carefully, keep `shard_min_doc_count` conservative, raise `shard_size` with measurement, and use Composite aggregation when you need to paginate through all buckets. This balances accuracy, cost, and reporting needs.
