# Cardinality, Approximate Accuracy, and precision_threshold in Elasticsearch

An e-commerce system may store millions of orders, yet business reports often need to know **how many distinct customers** placed orders, how many unique customers purchased per brand, or how many unique users exist in each region. Counting total documents cannot answer this question because a single customer can appear across multiple documents.

Elasticsearch provides the **Cardinality aggregation** to estimate the number of distinct values of a field. This aggregation uses the **HyperLogLog++ (HLL++)** algorithm, so the result is approximate and may have some error. The **precision_threshold** parameter lets you tune the trade-off between accuracy and memory.

This lesson belongs to the **Basic Aggregations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, and document analytics—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search—as well as shard administration, query optimization, security, backup, and Java/Spring Data Elasticsearch integration. This content focuses on distinct counts, the approximate nature of the Cardinality aggregation, and choosing `precision_threshold` for a workload.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish document count, occurrence count, and distinct value count.
2. Write a Cardinality aggregation to count distinct values of a field.
3. Explain practically how HyperLogLog++ estimates cardinality.
4. Understand why results are not guaranteed to be exact.
5. Use `precision_threshold` and know its default value of 3,000 and maximum limit of 40,000.
6. Evaluate trade-offs among accuracy, memory, and bucket count.
7. Combine `cardinality` with `terms`, `filter`, and query contexts.
8. Handle missing fields, multi-valued fields, and composite keys.
9. Distinguish Cardinality aggregation from Terms and Composite aggregations.
10. Measure error on representative data and choose an appropriate configuration for production.

## 2. What Is Cardinality?

Cardinality is the number of distinct values in a dataset. For example:

| Document | customer_id |
|---|---|
| order-1 | c-01 |
| order-2 | c-02 |
| order-3 | c-01 |
| order-4 | c-03 |
| order-5 | c-02 |

There are 5 documents and 5 occurrences of `customer_id`, but only **3 unique `customer_id` values**: `c-01`, `c-02`, and `c-03`.

These are three different questions:

- Number of orders: count documents.
- Number of times customers appear in the data: count recorded values.
- Number of unique customers: count distinct values.

The Cardinality aggregation answers the third question.

### 2.1. Distinguishing from doc_count

In a bucket aggregation response, Elasticsearch typically returns `doc_count`, which is the number of documents in the bucket. The Cardinality aggregation returns `value`, which is the estimated number of unique field values within that bucket's scope.

```json
{
  "aggregations": {
    "by_brand": {
      "buckets": [
        {
          "key": "acme-audio",
          "doc_count": 1200,
          "unique_customers": {
            "value": 730
          }
        }
      ]
    }
  }
}
```

In this example:

- `doc_count: 1200` means there are 1,200 documents in the brand bucket.
- `unique_customers.value: 730` estimates there are 730 distinct `customer_id` values in the bucket.

You cannot use `doc_count` as a substitute for distinct count because the same customer can create multiple documents.

## 3. Cardinality Aggregation Syntax

Basic query:

```http
GET /orders/_search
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
```

Key parts:

- `size: 0` omits the hits list; the response focuses on aggregations.
- `aggs` declares the aggregations.
- `unique_customers` is the application-defined name for the aggregation.
- `cardinality` selects the aggregation type.
- `field` specifies the field whose distinct values should be counted.

The response looks like:

```json
{
  "hits": {
    "total": {
      "value": 10000,
      "relation": "gte"
    },
    "hits": []
  },
  "aggregations": {
    "unique_customers": {
      "value": 18234
    }
  }
}
```

`hits.total.value` is the total number of documents matching the query; `aggregations.unique_customers.value` is the cardinality estimate. The two metrics mean different things.

## 4. Why Does Elasticsearch Use Approximate Results?

To count every unique value exactly across millions or billions of documents, the system must track the set of values seen so far. A straightforward approach stores a data structure containing every unique value, but memory cost can grow with cardinality and the number of groups being computed.

The Cardinality aggregation uses the **HyperLogLog++** algorithm to estimate the number of distinct elements with a much smaller statistical structure than storing the entire value set. The algorithm relies on hashing values and using hash statistics to infer set size.

Key characteristics:

- Can process large datasets without holding every unique value in an exact set on the coordinator.
- Per-shard sketches can be merged to produce an index-wide result.
- Results can deviate from the exact count.
- Accuracy can be tuned via `precision_threshold`, at the cost of additional memory.

This makes it well-suited for dashboards, trend reports, behavioral analytics, and distinct count metrics that need efficiency at large scale. If a business use case requires an exact auditable figure, choose another strategy or cross-check against an exact data source.

### 4.1. Visualizing HLL++

Instead of remembering every `customer_id` seen, the algorithm hashes the values and updates statistics in a sketch. The sketch represents the value set and is used to estimate its size.

```mermaid
flowchart TD
    A["Documents in index"] --> B["Read field values"]
    B --> C["Hash values"]
    C --> D["Update HLL++ sketch on shard"]
    D --> E["Merge sketches from shards"]
    E --> F["Estimate distinct value count"]
    F --> G["Cardinality value"]
```

This diagram shows the conceptual flow. The internal details of HLL++ are more complex; you do not need to implement the algorithm yourself to use the Cardinality aggregation.

### 4.2. Do Not Confuse Approximate with Arbitrary Randomness

The result has controlled statistical error governed by the algorithm's properties and configuration. It is not a completely random measurement. However, you should not assume a query will always return a fixed exact value or always deviate by the exact same percentage across all cardinalities, mappings, and data distributions.

When you need to know the actual error, compare against an exact count on a verifiable test dataset.

## 5. What Does precision_threshold Control?

`precision_threshold` is a parameter on the Cardinality aggregation to tune the desired accuracy relative to memory cost.

Common rules:

| Property | Value |
|---|---:|
| Default | 3,000 |
| Maximum | 40,000 |
| Values above 40,000 | Capped at the maximum of 40,000 |
| Purpose | Tunes approximate accuracy and memory usage |

Cardinalities below the threshold are expected to yield near-exact results. This is an **expectation of accuracy**, not a guarantee that every result below the threshold is always 100% exact.

### 5.1. Syntax

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "unique_customers": {
      "cardinality": {
        "field": "customer_id",
        "precision_threshold": 10000
      }
    }
  }
}
```

In this example, the application requests a precision threshold of 10,000 for counting distinct `customer_id` values. This does not mean the result is capped at 10,000; the actual cardinality can exceed the threshold, though relative accuracy will decrease according to the algorithm's behavior.

### 5.2. precision_threshold Is Not a Result Limit

Common misconceptions:

- Not `size`: does not limit the number of hits.
- Not bucket count: does not determine how many buckets are returned.
- Not a filter threshold: does not exclude documents whose ID exceeds the value.
- Not a guarantee of exact counts below the threshold.
- Not the maximum number of values the aggregation can count.

It is an accuracy configuration parameter for cardinality estimation.

### 5.3. Which Value Should You Choose?

You can start from:

- `3000` for typical cases, matching the default value.
- `10000` when distinct count accuracy matters more and the workload permits extra memory.
- `40000` when higher accuracy is needed within supported limits and costs have been benchmarked.

Do not set `40000` for every aggregation simply because it is the highest allowed value. Consider the number of buckets, concurrent requests, shard sizes, and cluster memory limits.

## 6. Accuracy and Memory

Increasing `precision_threshold` generally improves estimate accuracy while increasing the memory needed for the sketch. Actual consumption also depends on the number of active aggregations/buckets and how the query is distributed across shards.

For example, a global cardinality aggregation needs only one estimation. However, if you place `cardinality` inside a `terms` aggregation that creates thousands of buckets, each bucket maintains its own distinct count estimation. The cost can increase substantially.

### 6.1. Global Cardinality vs. Per-Bucket Cardinality

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "unique_customers": {
      "cardinality": {
        "field": "customer_id",
        "precision_threshold": 10000
      }
    },
    "by_brand": {
      "terms": {
        "field": "brand",
        "size": 100
      },
      "aggs": {
        "unique_customers": {
          "cardinality": {
            "field": "customer_id",
            "precision_threshold": 10000
          }
        }
      }
    }
  }
}
```

This query has:

- One distinct customer sketch at the global level.
- One distinct customer sketch for each `brand` bucket.

If there are many brands or multiple nested bucket levels, the number of sketches to manage grows. Do not look only at the `precision_threshold` of a single aggregation; inspect the entire aggregation tree.

### 6.2. Impact of Bucket Count

| Configuration | Cost risk |
|---|---|
| One global cardinality | Usually easier to control |
| Cardinality inside a few dozen buckets | Adds per-bucket sketches |
| Cardinality inside thousands of buckets | Memory and CPU can increase significantly |
| Many cardinality aggs in one request | Increases total resource usage per request |
| Many concurrent requests | Increases resource pressure on the cluster |

Eliminate unnecessary buckets, limit `terms` size, and use high precision thresholds only on metrics that truly need them.

### 6.3. There Is No Fixed Memory Number for Every Query

You should not estimate actual memory usage simply by multiplying `precision_threshold` by the number of buckets. Sketch representation, cardinality state, shards, Elasticsearch version, and execution details all affect cost. Treat the threshold as a tuning knob, then measure heap, circuit breakers, latency, and load on representative data.

## 7. Preparing the Practice Index

We will create an index named `cardinality_demo` to demonstrate distinct customers globally, by brand, and by region.

### 7.1. Mapping

```http
PUT /cardinality_demo
{
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "customer_id": {
        "type": "keyword"
      },
      "brand": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "region": {
        "type": "keyword"
      },
      "tags": {
        "type": "keyword"
      },
      "amount_vnd": {
        "type": "long"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

Fields used for distinct counting such as `customer_id`, `brand`, `region`, and `tags` are declared as `keyword`, suitable for counting intact values.

### 7.2. Indexing Sample Data

```http
PUT /cardinality_demo/_doc/o-001
{
  "order_id": "o-001",
  "customer_id": "c-01",
  "brand": "acme-audio",
  "category": "headphones",
  "region": "north",
  "tags": ["wireless", "bluetooth"],
  "amount_vnd": 2500000,
  "created_at": "2026-11-01T09:00:00Z"
}

PUT /cardinality_demo/_doc/o-002
{
  "order_id": "o-002",
  "customer_id": "c-02",
  "brand": "acme-audio",
  "category": "earbuds",
  "region": "north",
  "tags": ["wireless", "portable"],
  "amount_vnd": 1200000,
  "created_at": "2026-11-02T10:00:00Z"
}

PUT /cardinality_demo/_doc/o-003
{
  "order_id": "o-003",
  "customer_id": "c-01",
  "brand": "sound-lab",
  "category": "headphones",
  "region": "south",
  "tags": ["noise-cancelling", "wireless"],
  "amount_vnd": 3100000,
  "created_at": "2026-11-03T11:00:00Z"
}

PUT /cardinality_demo/_doc/o-004
{
  "order_id": "o-004",
  "customer_id": "c-03",
  "brand": "sound-lab",
  "category": "speakers",
  "region": "south",
  "tags": ["bluetooth", "portable"],
  "amount_vnd": 1800000,
  "created_at": "2026-11-04T12:00:00Z"
}

PUT /cardinality_demo/_doc/o-005
{
  "order_id": "o-005",
  "customer_id": "c-04",
  "brand": "acme-audio",
  "category": "headphones",
  "region": "north",
  "tags": ["studio", "wired"],
  "amount_vnd": 2200000,
  "created_at": "2026-11-05T13:00:00Z"
}

PUT /cardinality_demo/_doc/o-006
{
  "order_id": "o-006",
  "customer_id": "c-02",
  "brand": "sound-lab",
  "category": "earbuds",
  "region": "north",
  "tags": ["wireless", "travel"],
  "amount_vnd": 1500000,
  "created_at": "2026-11-06T14:00:00Z"
}

PUT /cardinality_demo/_doc/o-007
{
  "order_id": "o-007",
  "customer_id": "c-05",
  "brand": "acme-audio",
  "category": "headphones",
  "region": "south",
  "tags": ["noise-cancelling", "travel"],
  "amount_vnd": 2700000,
  "created_at": "2026-11-07T15:00:00Z"
}

PUT /cardinality_demo/_doc/o-008
{
  "order_id": "o-008",
  "brand": "sound-lab",
  "category": "headphones",
  "region": "south",
  "tags": ["wireless"],
  "amount_vnd": 1900000,
  "created_at": "2026-11-08T16:00:00Z"
}

POST /cardinality_demo/_refresh
```

The dataset has 8 orders and 5 distinct `customer_id` values recorded. Document `o-008` omits `customer_id` to demonstrate missing-field behavior. Customers `c-01` and `c-02` appear across both brands; `c-01` appears in both regions.

## 8. Counting Unique Customers Across the Entire Index

```http
GET /cardinality_demo/_search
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
```

In the lab dataset, the actual number of present `customer_id` values is 5: `c-01`, `c-02`, `c-03`, `c-04`, and `c-05`. Because the dataset is small, the result typically shows this exact number; in principle, however, the Cardinality aggregation remains an approximate aggregation and not an exact-count contract.

### 8.1. Counting Multiple Fields in One Request

```http
GET /cardinality_demo/_search
{
  "size": 0,
  "aggs": {
    "unique_customers": {
      "cardinality": {
        "field": "customer_id"
      }
    },
    "unique_orders": {
      "cardinality": {
        "field": "order_id"
      }
    },
    "unique_regions": {
      "cardinality": {
        "field": "region"
      }
    }
  }
}
```

The aggregations are independent and can be executed in the same request. In the lab dataset:

- There are 5 non-missing `customer_id` values.
- There are 8 `order_id` values.
- There are 2 regions.

There is no need to run three separate search requests if they share the same document set and query context.

## 9. Cardinality per Bucket

A report often needs the number of distinct customers per brand, category, or region. Place a Cardinality aggregation inside a bucket aggregation to compute distinct counts for each group.

### 9.1. Distinct Customers by Brand

```http
GET /cardinality_demo/_search
{
  "size": 0,
  "aggs": {
    "by_brand": {
      "terms": {
        "field": "brand",
        "size": 10
      },
      "aggs": {
        "unique_customers": {
          "cardinality": {
            "field": "customer_id",
            "precision_threshold": 3000
          }
        }
      }
    }
  }
}
```

Expected results based on the lab data:

| Brand | Orders (doc_count) | Unique customers |
|---|---:|---:|
| acme-audio | 4 | 4 |
| sound-lab | 4 | 3 |

In the `sound-lab` bucket, document `o-008` is missing `customer_id`, so by default it does not contribute to cardinality. The remaining three values are `c-01`, `c-02`, and `c-03`.

### 9.2. Distinct Customers by Region

```http
GET /cardinality_demo/_search
{
  "size": 0,
  "aggs": {
    "by_region": {
      "terms": {
        "field": "region",
        "size": 10
      },
      "aggs": {
        "unique_customers": {
          "cardinality": {
            "field": "customer_id"
          }
        }
      }
    }
  }
}
```

Results on the lab data:

- `north` has `c-01`, `c-02`, `c-04`: 3 customers.
- `south` has `c-01`, `c-03`, `c-05`: 3 customers.

Adding 3 + 3 = 6 does not yield the system-wide unique customer count because `c-01` appears in both regions. The global cardinality is 5. **Distinct counts across buckets can overlap; never sum buckets to infer a global distinct count.**

### 9.3. Multiple Bucket Levels

You can nest another category or date histogram level:

```http
GET /cardinality_demo/_search
{
  "size": 0,
  "aggs": {
    "by_brand": {
      "terms": {
        "field": "brand",
        "size": 10
      },
      "aggs": {
        "by_category": {
          "terms": {
            "field": "category",
            "size": 10
          },
          "aggs": {
            "unique_customers": {
              "cardinality": {
                "field": "customer_id",
                "precision_threshold": 5000
              }
            }
          }
        }
      }
    }
  }
}
```

Each brand/category combination has its own cardinality estimate. When bucket counts grow as the product of multiple dimensions, carefully evaluate memory and execution time.

## 10. Combining Queries and Filters

Aggregations operate by default on the document set selected by the query. For example, counting customers only in November:

```http
GET /cardinality_demo/_search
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
    "unique_customers": {
      "cardinality": {
        "field": "customer_id"
      }
    }
  }
}
```

If the query contains multiple conditions such as tenant, status, and time range, all regular aggregations compute over the documents matching that query.

### 10.1. Filter Aggregations for Condition Groups

To compare unique customers across condition groups in the same request:

```http
GET /cardinality_demo/_search
{
  "size": 0,
  "aggs": {
    "headphones_only": {
      "filter": {
        "term": {
          "category": "headphones"
        }
      },
      "aggs": {
        "unique_customers": {
          "cardinality": {
            "field": "customer_id"
          }
        }
      }
    },
    "sound_lab_only": {
      "filter": {
        "term": {
          "brand": "sound-lab"
        }
      },
      "aggs": {
        "unique_customers": {
          "cardinality": {
            "field": "customer_id"
          }
        }
      }
    }
  }
}
```

A `filter` aggregation creates an isolated scope for its child aggregations. This is a useful way to compare multiple data segments without sending multiple requests.

### 10.2. Query Filters vs. Aggregation Filters

- `query` restricts the document set for both hits and regular aggregations.
- A `filter` aggregation creates a separate bucket with its own condition.
- A `global` aggregation (if used) is a top-level aggregation that can compute over the entire index scope while ignoring the search-level query; in that case, add a child filter if you want to reapply conditions.

Do not place tenant or access-control conditions only inside an aggregation filter and assume hits are also protected. Authorization filters must be enforced in the appropriate query/server-side layer.

## 11. Missing Fields and the missing Parameter

By default, documents without a value for the counted field do not contribute a distinct value. In the lab dataset, `o-008` lacks `customer_id`, so it is not included in the default unique customer result.

You can supply a fallback value using `missing`:

```http
GET /cardinality_demo/_search
{
  "size": 0,
  "aggs": {
    "unique_customers_including_missing": {
      "cardinality": {
        "field": "customer_id",
        "missing": "UNKNOWN"
      }
    }
  }
}
```

When documents lack `customer_id`, Elasticsearch uses the fallback value `UNKNOWN` for them. If multiple documents lack the field, they together represent a single `UNKNOWN` value rather than each document producing a separate distinct value.

### 11.1. Avoiding Collisions with Real Values

If valid data already contains `customer_id` equal to `UNKNOWN`, the fallback value will collide with the real value and cardinality will count them as one value. Choose a sentinel guaranteed not to appear in real data, or handle missing data via a dedicated normalized field.

### 11.2. Missing Differs from Null and Empty Strings

Distinguish these cases:

- Field absent from the document.
- Field with a `null` value.
- Field with an empty string.
- Field with a placeholder value like `UNKNOWN`.

Mapping, ingest pipelines, and JSON indexing determine whether these cases produce an indexed value. Standardize data conventions before interpreting distinct counts.

## 12. Multi-Valued Fields and Field Types

The Cardinality aggregation evaluates the indexed values for a field. If a document has multiple values, each value can participate in the distinct set.

Example document:

```json
{
  "order_id": "o-100",
  "tags": ["wireless", "bluetooth", "travel"]
}
```

Cardinality on `tags` counts distinct tags across the entire document set. It does not count documents that have tags, nor does it pick only the first tag.

### 12.1. Prefer keyword for Distinct Values

For text data:

```json
{
  "product_name": {
    "type": "text",
    "fields": {
      "keyword": {
        "type": "keyword"
      }
    }
  }
}
```

If you need to count exact product names, use `product_name.keyword` instead of the analyzed `text` field. Counting on a `text` field may run into `fielddata` limitations or count analyzed tokens rather than original values as intended.

### 12.2. Do Not Enable fielddata Just to Count Raw Strings

`fielddata` on `text` can consume significant heap and is rarely the right choice for distinct counts of verbatim strings. Use a `keyword` multi-field or an explicitly normalized `keyword` field.

### 12.3. Normalize Before Counting

If `ACME`, `Acme`, and `acme` should be treated as the same brand, normalize data using an ingest pipeline, the application, or an appropriate normalizer on the `keyword` field. Cardinality counts indexed terms; it does not automatically treat case variants as the same entity unless the mapping normalizes them.

## 13. Counting Distinct Combinations Across Multiple Fields

The Cardinality aggregation accepts a single field as input. If you want to count unique pairs such as `(customer_id, brand)` or `(country, device_type)`, you need to create a key representing the combination.

### 13.1. Creating a Composite Key at Ingest Time

For example, add a `customer_brand_key` field:

```json
{
  "customer_id": "c-01",
  "brand": "acme-audio",
  "customer_brand_key": "c-01|acme-audio"
}
```

Mapping:

```json
"customer_brand_key": {
  "type": "keyword"
}
```

Aggregation:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "unique_customer_brand_pairs": {
      "cardinality": {
        "field": "customer_brand_key",
        "precision_threshold": 10000
      }
    }
  }
}
```

The key must be encoded unambiguously. If using a simple delimiter, ensure component values cannot contain the delimiter in a way that causes collisions; better yet, use structured encoding or generate a stable key in the application.

### 13.2. Scripts and Runtime Fields

You can generate a combined value using a script or runtime field and then compute cardinality, but scripts typically incur higher CPU cost than pre-indexed fields and can cause extra allocations. If this metric runs frequently, consider materializing the composite key at ingest time to reduce per-query work.

Do not concatenate strings arbitrarily if two different value pairs could produce the same resulting string. A flawed composite key will undercount the true distinct count.

## 14. Cardinality vs. Terms and Composite Aggregations

These three aggregations serve different purposes:

| Aggregation | Result | Characteristics |
|---|---|---|
| `cardinality` | A single estimated distinct count | Compact, suited for large-scale distinct count metrics |
| `terms` | Buckets for popular values | Returns top buckets by `size`/`order`; has limits and shard distribution considerations |
| `composite` | Buckets by key, paginated with `after_key` | Can iterate through all keys across pages; requires more requests/work |

### 14.1. Why Not Sum the Buckets of Terms?

`terms` typically returns only a number of buckets bounded by `size` and can be affected by shard-level candidate selection. When field cardinality is high, the response does not necessarily contain all terms. Counting returned buckets is not a reliable way to obtain the total number of distinct values.

### 14.2. When You Need to Enumerate All Distinct Values

Use the Composite aggregation to paginate through keys:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "all_customers": {
      "composite": {
        "size": 500,
        "sources": [
          {
            "customer": {
              "terms": {
                "field": "customer_id"
              }
            }
          }
        ]
      }
    }
  }
}
```

If the response includes `after_key`, send the next page request with that value in the `after` property. Repeat until there are no more pages. Once all keys have been iterated over a stable dataset, you can count the buckets to obtain an exact distinct count of indexed values.

Example request for the next page (illustrative value; in practice always pass the exact `after_key` returned by the response):

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "all_customers": {
      "composite": {
        "size": 500,
        "after": {
          "customer": "c-0500"
        },
        "sources": [
          {
            "customer": {
              "terms": {
                "field": "customer_id"
              }
            }
          }
        ]
      }
    }
  }
}
```

Do not construct `after` manually from the key of the last bucket; pass the exact `after_key` object returned by Elasticsearch, as that value is the valid cursor for the next page.

Composite aggregation can require more requests and work than Cardinality aggregation. If data changes while paginating, consider an appropriate consistent-read mechanism suited to your Elasticsearch version and reporting requirements.

### 14.3. Choosing by Business Requirement

- Dashboard needing a fast metric where small error is acceptable: `cardinality`.
- Need top 10 brands or top 20 categories: `terms`.
- Need to export the complete list of unique values: `composite` with full pagination.
- Need exact auditing figures: use exact enumeration/reconciliation and manage data consistency.

## 15. Measuring Error and Choosing precision_threshold

Do not pick a threshold by guesswork. Build a dataset where you can determine the exact distinct count outside Elasticsearch or by enumerating all keys.

### 15.1. Relative Error Formula

Let:

- `exact` be the exact number of unique values.
- `estimate` be the Cardinality aggregation result.

Relative percentage error:

\[
RelativeError(\%) =
\frac{|estimate - exact|}{exact} \times 100
\]

If `exact = 0`, do not divide; compare the two results directly.

### 15.2. Testing Multiple Thresholds

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "threshold_3000": {
      "cardinality": {
        "field": "customer_id",
        "precision_threshold": 3000
      }
    },
    "threshold_10000": {
      "cardinality": {
        "field": "customer_id",
        "precision_threshold": 10000
      }
    },
    "threshold_40000": {
      "cardinality": {
        "field": "customer_id",
        "precision_threshold": 40000
      }
    }
  }
}
```

Compare the estimates on the same snapshot/document set. Record:

- The estimated value.
- Error relative to the exact count.
- Request latency.
- Heap/circuit breaker usage and cluster load.
- Number of buckets if `cardinality` is nested inside a bucket aggregation.

### 15.3. Test Matrix

| Trial | Actual cardinality | Threshold | Error | Latency | Memory/load |
|---|---:|---:|---:|---:|---|
| A | 2,000 | 3,000 | Measure | Measure | Measure |
| B | 2,000 | 10,000 | Measure | Measure | Measure |
| C | 20,000 | 3,000 | Measure | Measure | Measure |
| D | 20,000 | 10,000 | Measure | Measure | Measure |
| E | 100,000 | 40,000 | Measure | Measure | Measure |

Do not fill the table with made-up numbers. Run on data representative of your system to identify the configuration that meets business requirements at an acceptable cost.

### 15.4. Pay Attention to Data Distribution

Two datasets with the same number of unique values but different distributions should still be included in benchmarks if they represent real workloads. Test:

- Low and high cardinality.
- Uniform and skewed distributions.
- Many repeated values and many near-unique values.
- Single shard and multiple shards.
- Global cardinality and cardinality nested inside many buckets.

## 16. Common Pitfalls

**Pitfall 1 — Confusing `doc_count` with cardinality `value`.** `doc_count` counts documents in the bucket; `cardinality` estimates the number of distinct values.

**Pitfall 2 — Treating cardinality as an exact count.** It is an approximate aggregation using HLL++; cross-check if the business requires exact figures.

**Pitfall 3 — Thinking `precision_threshold` limits the number of results.** It tunes accuracy and memory, not output cardinality.

**Pitfall 4 — Thinking a threshold below 40,000 guarantees exactness.** Values below the threshold are expected to be near-exact, not strictly guaranteed.

**Pitfall 5 — Setting the maximum threshold on every query.** Per-bucket sketches and concurrent requests can drive up cost; only raise it when benchmarks prove it necessary.

**Pitfall 6 — Summing distinct counts across buckets.** A single value can appear in multiple buckets, so summing buckets can double-count.

**Pitfall 7 — Using Terms aggregation and counting returned buckets.** Terms has bucket limits and shard candidate selection; it is not a tool for counting all distinct keys.

**Pitfall 8 — Counting a `text` field with the wrong semantics.** `text` is tokenized by an analyzer; use a `keyword` field or multi-field to count intact values.

**Pitfall 9 — Ignoring missing fields.** By default, documents lacking the field contribute no value; if missing values must form a group, use `missing` carefully.

**Pitfall 10 — Using a `missing` sentinel that can appear in real data.** A fallback value colliding with a valid value merges their distinct counts.

**Pitfall 11 — Unsafe composite key concatenation.** Delimiter collisions turn two different pairs into one key; use unambiguous encoding.

**Pitfall 12 — Neglecting bucket counts.** One global cardinality aggregation differs dramatically in resource cost from thousands of cardinality sub-aggregations.

**Pitfall 13 — Comparing results across different snapshots.** Inserted/deleted documents between runs can skew threshold evaluations.

**Pitfall 14 — Using cardinality to list individual values.** Cardinality only returns an estimated count; use Terms or Composite when you need keys and buckets.

## 17. Java API Client and Spring Data Elasticsearch Integration

In the Java layer, the Elasticsearch Java API Client supports declaring Cardinality aggregations in a Search request. Illustrative example for the 8.x client:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.aggregations.Aggregation;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;

public class CustomerMetricsService {
    private final ElasticsearchClient client;

    public CustomerMetricsService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<Void> countUniqueCustomers() throws IOException {
        Aggregation uniqueCustomers = Aggregation.of(a -> a
                .cardinality(c -> c
                        .field("customer_id")
                        .precisionThreshold(10000L)));

        return client.search(s -> s
                .index("cardinality_demo")
                .size(0)
                .aggregations("unique_customers", uniqueCustomers),
                Void.class);
    }
}
```

This code illustrates how to build the aggregation; exact builder names and types should be verified against the Java API Client version declared in your project. The result resides in the response's aggregation map under the name `unique_customers`; it is not part of the hits list.

With Spring Data Elasticsearch, you can use `NativeQuery`/`NativeSearchQuery` or the version-appropriate builder to construct the aggregation. Separate metric result DTOs from document entities and write integration tests to verify the JSON response and numeric types.

### 17.1. Exposing the Metric in an API

When returning distinct counts for a dashboard:

- Explicitly state that the figure is an estimate when using Cardinality aggregation.
- Avoid naming response fields `exactCustomerCount`.
- Consider logging `precision_threshold` alongside metric metadata for operability.
- Do not use estimates as settlement figures if the business requires exact numbers.
- Enforce tenant and time-range access controls in the query context.

## 18. Practice Exercises

### Exercise 1 — Counting Distinct Customers

Run a Cardinality aggregation on `customer_id` in the `cardinality_demo` index. Compare the result with the list of distinct `customer_id` values across the eight documents.

**Expected outcome:** distinguish order count from unique customer count; understand that documents missing the field are excluded by default.

### Exercise 2 — Comparing doc_count and cardinality

Run a Terms aggregation on `brand` with a Cardinality sub-aggregation on `customer_id`. Compare `doc_count` with `unique_customers.value`.

**Expected outcome:** explain that a single customer can place multiple orders within the same brand.

### Exercise 3 — Distinct by Region

Compute unique customers for `north` and `south`. Sum the two results and compare against global cardinality.

**Expected outcome:** recognize that customer `c-01` appears in both regions, so summing buckets double-counts.

### Exercise 4 — Missing Values

Run the default query, then add `missing: UNKNOWN`. Compare results and explain why `o-008` creates a single fallback value.

**Expected outcome:** understand that `missing` does not treat each document lacking the field as a separate distinct value.

### Exercise 5 — precision_threshold

Create a larger dataset with a known number of `customer_id` values. Run the same query with thresholds of 3000, 10000, and 40000; compare estimates, exact counts, latency, and resource usage.

**Expected outcome:** choose a threshold based on accuracy and cost.

### Exercise 6 — Composite Key

Create a `customer_brand_key` field at ingest time, then compute cardinality on it. Test whether the key suffers collisions when component values contain the delimiter.

**Expected outcome:** count distinct pairs using a normalized, unambiguous field.

### Exercise 7 — Cardinality or Composite?

Use Cardinality to get the unique customer count; use Composite to paginate all customer keys. Measure request count, duration, and resource usage.

**Expected outcome:** distinguish an approximate metric from the need to enumerate/count every key exactly.

### Exercise 8 — Writing a Java Service

Create a service returning unique customers per brand with a configurable threshold. Write an integration test verifying the aggregation name, response value, and tenant query filter.

**Expected outcome:** integrate the metric into an application without confusing an estimate for an exact count.

## 19. Self-Check Questions

1. What is cardinality?
2. How do document count and unique value count differ?
3. Which algorithm does the Cardinality aggregation use?
4. Why is HyperLogLog++ well-suited for large-scale distinct counting?
5. Why is the Cardinality result approximate?
6. What does `precision_threshold` control?
7. What are the default and maximum values of `precision_threshold`?
8. Does the threshold limit the output cardinality?
9. Why can raising the threshold increase memory usage?
10. Why can cardinality sub-aggregations inside many buckets become resource-intensive?
11. How does `doc_count` in a bucket differ from `unique_customers.value`?
12. Why can't you sum distinct counts across regions to get global distinct count?
13. How are documents missing the field handled by default?
14. How does `missing` substitute for a missing field?
15. Why can a `missing` sentinel cause collisions?
16. Why should you use `keyword` instead of `text` for distinct counts of intact values?
17. How do you count distinct `(customer_id, brand)` pairs?
18. When is the Terms aggregation unsuitable for counting all unique keys?
19. How does Composite aggregation help enumerate distinct keys?
20. Which factors should you measure before choosing `precision_threshold` for production?

## 20. Takeaways

The Cardinality aggregation uses **HyperLogLog++** to estimate the number of distinct values of a field. The value returned in `value` is a distinct count estimate; `doc_count` remains just the number of documents in the bucket. The `precision_threshold` parameter tunes desired accuracy and memory cost, defaulting to **3,000** with a maximum of **40,000**. Values below the threshold are expected to be near-exact, but not guaranteed exact.

Use Cardinality for large-scale distinct count metrics when controlled error is acceptable. Use Terms to view top buckets and Composite to paginate keys when you need to enumerate everything. When placing cardinality inside many buckets, raising the threshold, handling missing values, or counting composite keys, evaluate resource costs and collision risks. Choose your configuration through benchmarks on representative data and clearly communicate to dashboard users that the figure is an estimate.
