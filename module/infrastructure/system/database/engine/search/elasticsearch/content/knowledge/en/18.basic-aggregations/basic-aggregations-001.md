# Aggregation Tree, Buckets, Metrics, and Input Data Scope

## 1. What Questions Do Aggregations Answer?

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch supports document indexing, full-text search, Query DSL, relevance scoring, aggregations, vector search, and Java or Spring Data Elasticsearch integration. A search query typically returns a list of matching documents. Analytical systems also need to answer aggregate questions:

- How many orders are there in each category?
- What is the total revenue and average order value for each category?
- How does revenue vary by status and region?
- In which month did order volume surge?
- Which SKU appears most frequently across line items?

**Aggregations** are the built-in data analytics mechanism in Elasticsearch. A single request can simultaneously search for documents, group them into buckets, and compute metrics over each group.

The lesson focuses on three core components:

1. **Aggregation tree**: a tree structure consisting of parent aggregations, child aggregations, and sibling branches.
2. **Bucket aggregation**: partitions a document set into groups based on conditions or values.
3. **Metric aggregation**: computes one or more values over the current document set.

Beyond tree structure, you must understand **input data scope**. A search-level query, `global`, `filter`, `post_filter`, `nested`, and `reverse_nested` can cause aggregations to see different document sets.

After this lesson, you will be able to read and design an aggregation tree; distinguish buckets from metrics; choose `terms`, `range`, `histogram`, `date_histogram`, `filter`, and `filters`; use `sum`, `avg`, `min`, `max`, `value_count`, `cardinality`, `stats`, and `percentiles`; and explain query scope, filter bucket, global scope, post-filter scope, and nested scope.

## 2. What Does an Aggregation Tree Consist Of?

Aggregations are declared in the `aggs` or `aggregations` section of a search request. Each aggregation has an application-defined name, an aggregation type, and its own parameters. A bucket aggregation can contain child aggregations inside `aggs`.

Example:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        },
        "average_order": {
          "avg": {
            "field": "amount"
          }
        },
        "by_status": {
          "terms": {
            "field": "status"
          },
          "aggs": {
            "status_revenue": {
              "sum": {
                "field": "amount"
              }
            }
          }
        }
      }
    }
  }
}
```

Logical tree:

```mermaid
flowchart TD
    A["Search request<br/>query scope"] --> B["by_category<br/>terms bucket"]
    B --> C["revenue<br/>sum metric"]
    B --> D["average_order<br/>avg metric"]
    B --> E["by_status<br/>terms bucket"]
    E --> F["status_revenue<br/>sum metric"]
```

- `by_category` creates a bucket for each category value.
- `revenue` and `average_order` compute over the documents in the corresponding category bucket.
- `by_status` further splits the documents of each category by status.
- `status_revenue` computes the sum of `amount` in each status bucket.

### 2.1. Parent and Child Aggregations

A child aggregation is executed on the **document scope produced by its parent bucket**. Because `by_status` sits inside `by_category`, it only groups the statuses of documents belonging to the current category.

If `by_status` is placed as a sibling of `by_category`, both run on the same input scope of the aggregation tree. Position in the tree therefore carries scoping semantics, not just JSON formatting.

A bucket aggregation can contain metric aggregations, other bucket aggregations, or pipeline aggregations. Pipeline aggregations reference results using `buckets_path`; this topic will be covered in depth in the pipeline aggregations lesson.

### 2.2. Aggregation Names and Aggregation Types

Names such as `by_category`, `revenue`, or `average_order` are chosen by the application. The aggregation type is the API name such as `terms`, `sum`, or `avg`.

```json
{
  "revenue": {
    "sum": {
      "field": "amount"
    }
  }
}
```

Here `revenue` is the result name in the response; `sum` is the actual metric aggregation type. You can rename `revenue` to `total_sales` without changing the calculation.

## 3. Bucket Aggregations: Partitioning Documents into Groups

Bucket aggregations create groups of documents based on field values, value ranges, or conditions. Each bucket has a `doc_count`, which is the number of documents belonging to that bucket in the current scope.

`doc_count` is neither the total number of values in the field nor the total number of documents in the entire index. It counts documents within the bucket under consideration. For nested aggregations, the counted documents may be nested documents rather than root documents.

### 3.1. Terms: Grouping by Discrete Values

Use `terms` to group by category, status, region, brand, or any field with a discrete set of values:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "by_status": {
      "terms": {
        "field": "status",
        "size": 10,
        "order": {
          "_count": "desc"
        }
      }
    }
  }
}
```

| Parameter | Meaning |
| --- | --- |
| `field` | Field used for grouping. |
| `size` | Maximum number of buckets returned. |
| `order` | Sort by `_count`, `_key`, or a child metric. |
| `min_doc_count` | Minimum number of documents required for a bucket to be returned. |
| `missing` | Fallback value to group documents missing the field into one bucket. |
| `show_term_doc_count_error` | Requests displaying bucket count error information in certain distributed scenarios. |

By default, `terms` returns at most the 10 buckets with the highest document counts; it does not automatically return every value in the index. When there are multiple shards, Elasticsearch collects candidate terms from each shard and merges them on the coordinating node; `doc_count` may be partially understated in distributed execution. Check `doc_count_error_upper_bound` and `sum_other_doc_count` when you need to understand result completeness.

If you need to paginate through a very large number of values, look into the `composite` aggregation. Do not arbitrarily raise `terms.size` to tens of thousands because doing so can increase memory usage and cross-shard coordination overhead.

### 3.2. Choosing Aggregatable Fields

`terms` is commonly used with `keyword`, numeric, boolean, or other compatible field types. For `text` fields, the default mapping disables `fielddata` because building fielddata can consume significant heap memory.

```json
{
  "properties": {
    "title": {
      "type": "text",
      "fields": {
        "keyword": {
          "type": "keyword"
        }
      }
    },
    "category": {
      "type": "keyword"
    }
  }
}
```

Full-text search uses `title`; aggregations or sorting on the full title value can use `title.keyword`. Do not enable `fielddata: true` on a `text` field just to make an aggregation work when a `keyword` multi-field solves the problem.

### 3.3. Range: Grouping by Numeric or Date Intervals

`range` creates buckets according to intervals declared by the application:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "amount_ranges": {
      "range": {
        "field": "amount",
        "keyed": true,
        "ranges": [
          { "key": "small", "to": 500000 },
          { "key": "medium", "from": 500000, "to": 1000000 },
          { "key": "large", "from": 1000000 }
        ]
      }
    }
  }
}
```

`from` is inclusive, while `to` is an exclusive upper bound. Therefore, an amount of 500,000 belongs to the `medium` bucket, and an amount of 1,000,000 belongs to the `large` bucket.

`range` can also be used with date fields:

```json
{
  "created_periods": {
    "range": {
      "field": "created_at",
      "ranges": [
        {
          "key": "first_half",
          "from": "2026-01-01",
          "to": "2026-07-01"
        },
        {
          "key": "second_half",
          "from": "2026-07-01",
          "to": "2027-01-01"
        }
      ]
    }
  }
}
```

`range` is suitable when bucket boundaries carry fixed business meaning, such as price tiers, age brackets, or reporting periods.

### 3.4. Histogram: Dividing Numbers into Equal Intervals

If you want to create buckets using numeric intervals of equal width, use `histogram`:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "amount_distribution": {
      "histogram": {
        "field": "amount",
        "interval": 500000,
        "min_doc_count": 0,
        "extended_bounds": {
          "min": 0,
          "max": 2000000
        }
      }
    }
  }
}
```

`interval` is the bucket width. `min_doc_count: 0` allows empty buckets to be returned within the generated range; `extended_bounds` extends the range of buckets to display even when there are no documents at either end. `extended_bounds` is not a filter that excludes documents and does not replace a query or range filter.

If you need a hard limit on the generated bucket range, consider `hard_bounds`. `extended_bounds` can expand the displayed buckets, whereas `hard_bounds` restricts buckets to the specified range.

### 3.5. Date Histogram: Grouping by Time

`date_histogram` is a histogram tailored for date fields:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "orders_per_month": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "month",
        "time_zone": "+07:00",
        "min_doc_count": 0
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
```

| Interval type | Examples | Interpretation |
| --- | --- | --- |
| `calendar_interval` | `day`, `week`, `month`, `quarter`, `year` | Calendar-aware, accounting for month/year lengths and time zone rules. |
| `fixed_interval` | `1h`, `15m`, `7d` | Fixed duration in time units. |

Do not use `calendar_interval` and `fixed_interval` together in the same aggregation. For monthly reporting, `calendar_interval: month` is usually more appropriate than a fixed 30-day interval. Explicitly set `time_zone` so dates and months in reports align with the business time zone.

You can use `extended_bounds` to display months with zero orders and `min_doc_count: 0` to generate empty buckets. Without bounding the date range via a query or bounds, you should not expect the aggregation to automatically generate every time period a user wants to view.

### 3.6. Filter and Filters: Grouping by Conditions

`filter` creates a single bucket from documents that match a query:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "paid_orders": {
      "filter": {
        "term": {
          "status": "paid"
        }
      },
      "aggs": {
        "paid_revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

`filters` creates multiple buckets based on multiple conditions:

```json
{
  "orders_by_state": {
    "filters": {
      "filters": {
        "paid": {
          "term": {
            "status": "paid"
          }
        },
        "cancelled": {
          "term": {
            "status": "cancelled"
          }
        }
      },
      "other_bucket": true,
      "other_bucket_key": "other"
    }
  }
}
```

Each filter bucket can contain child metrics. Filters inside `filters` can overlap: a document can appear in multiple buckets if it satisfies multiple conditions. `other_bucket` groups documents that do not match any filter.

### 3.7. Buckets for Missing Field Values

A document missing the grouping field will not automatically appear as a regular terms value. You can use `missing` to group documents with missing values into one bucket:

```json
{
  "by_brand": {
    "terms": {
      "field": "brand",
      "missing": "unknown"
    }
  }
}
```

`missing` is a fallback label inside the aggregation; it does not write default data to `_source` and does not modify the mapping.

## 4. Metric Aggregations: Computing Statistics Over Documents

Metric aggregations compute numeric values from the documents in the current scope. A metric can return a single number or a set of statistics.

### 4.1. Single-Value Metrics

| Metric | Meaning |
| --- | --- |
| `sum` | Sum of values of a numeric field. |
| `avg` | Arithmetic mean of present values. |
| `min` | Minimum value. |
| `max` | Maximum value. |
| `value_count` | Counts the number of field values, including when the field is multi-valued. |
| `cardinality` | Estimates the number of distinct values. |

Example:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "total_revenue": {
      "sum": {
        "field": "amount"
      }
    },
    "average_order_value": {
      "avg": {
        "field": "amount"
      }
    },
    "smallest_order": {
      "min": {
        "field": "amount"
      }
    },
    "largest_order": {
      "max": {
        "field": "amount"
      }
    },
    "amount_values": {
      "value_count": {
        "field": "amount"
      }
    },
    "unique_customers": {
      "cardinality": {
        "field": "customer_id"
      }
    }
  }
}
```

`value_count` is not the number of distinct documents. If one document has three values in a multi-valued field, it contributes three to `value_count`. The bucket's `doc_count` still counts documents.

`cardinality` uses an approximation algorithm to balance accuracy and memory. It is useful for distinct counts on large datasets, but should not be used as an exact count. You can adjust `precision_threshold` to tune the trade-off between accuracy and memory.

### 4.2. Multi-Value Metrics

`stats` returns multiple statistics in a single aggregation:

```json
{
  "amount_stats": {
    "stats": {
      "field": "amount"
    }
  }
}
```

The result typically includes `count`, `min`, `max`, `avg`, and `sum`.

`extended_stats` adds statistics such as standard deviation and variance:

```json
{
  "amount_extended_stats": {
    "extended_stats": {
      "field": "amount",
      "sigma": 2
    }
  }
}
```

`percentiles` estimates percentiles:

```json
{
  "amount_percentiles": {
    "percentiles": {
      "field": "amount",
      "percents": [50, 90, 95, 99]
    }
  }
}
```

Percentiles are useful when the average does not describe the distribution well, such as order values with extreme outliers or long-tailed latencies. This is an approximate calculation on large datasets; if you need higher precision or another algorithm, check the options and limits for the Elasticsearch version you are running.

### 4.3. Missing Fields and Metric Denominators

Metrics typically skip documents that have no value for the target field. For example, `avg(amount)` divides by the count of valid `amount` values, not automatically by the full `doc_count` if some documents lack `amount`.

You must distinguish:

- `doc_count`: number of documents in the bucket.
- `value_count`: number of field values counted.
- `cardinality`: estimated number of distinct values.
- `avg`: mean over valid values.

When reporting ratios or averages, clearly define the business denominator. Do not infer order count from `value_count` if a field can contain multiple values per document.

## 5. Input Data Scope of Aggregations

Data scope is the easiest part to get wrong when designing an aggregation tree. A metric can have the right formula yet produce the wrong business meaning if it receives the wrong document set.

### 5.1. Top-Level Query Constrains Aggregation Input

When a search request includes a `query`, the query is applied before computing aggregations. Regular aggregations receive the documents matching the query:

```http
GET /orders/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "by_region": {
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
```

Here `by_region` only aggregates paid orders. If a region has many cancelled orders, those orders are excluded from the buckets because they were already filtered out by the top-level query.

`size: 0` only hides the hits list in the response; it does not make aggregations receive an empty set. The search query still runs and aggregations still compute over the matching documents.

### 5.2. Filter Aggregations Create Sub-Scopes

A top-level query can select the overall dataset, and each `filter` bucket then creates a narrower scope:

```http
GET /orders/_search
{
  "size": 0,
  "query": {
    "term": {
      "region": "north"
    }
  },
  "aggs": {
    "paid_in_north": {
      "filter": {
        "term": {
          "status": "paid"
        }
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    },
    "shipped_in_north": {
      "filter": {
        "term": {
          "status": "shipped"
        }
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
```

Both filter aggregations only receive orders in `north`, because the top-level query has already constrained `region`. Each bucket then filters by its own `status`. This is a way to compute multiple metrics over the same shared input set.

If you need multiple parallel filter conditions, you can use the `filters` aggregation to avoid repeating bucket structures and make group comparisons easier.

### 5.3. Global: Bypassing the Top-Level Query

The `global` aggregation creates a scope comprising all documents in the index's search context, ignoring the top-level query. It can only be placed at the top level of aggregations and cannot be nested inside another bucket aggregation:

```http
GET /orders/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "paid_scope": {
      "terms": {
        "field": "region"
      }
    },
    "all_orders": {
      "global": {},
      "aggs": {
        "by_status": {
          "terms": {
            "field": "status"
          }
        },
        "all_revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

The two branches have different scopes:

- `paid_scope` receives documents matching `status=paid`.
- `all_orders` receives all documents in the index, including cancelled and shipped orders.

`global` does not alter the search request's hits. It only changes the scope for the aggregation branch inside it. If you need global scope while still applying another common condition, add a `filter` aggregation inside `global` to re-establish that condition.

For example, to count all orders in the `north` region regardless of status:

```json
{
  "all_north_orders": {
    "global": {},
    "aggs": {
      "north_only": {
        "filter": {
          "term": {
            "region": "north"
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
    }
  }
}
```

### 5.4. Post Filter: Filtering Hits While Preserving Aggregation Facets

`post_filter` is applied after aggregations have been computed. It filters the returned hits list, but does not filter the input to aggregations:

```http
GET /products/_search
{
  "query": {
    "match": {
      "description": "wireless headphones"
    }
  },
  "post_filter": {
    "term": {
      "brand": "acme"
    }
  },
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand"
      }
    }
  }
}
```

Hits only include products from brand Acme, while the `brands` aggregation still counts brands across the document set matching the `description` query. This is a common pattern for faceted navigation: the user selects a facet to narrow the product list while other facets continue showing counts over the base result set.

| Mechanism | Hits | Regular aggregations |
| --- | --- | --- |
| Top-level `query` | Filtered | Filtered with the same scope |
| `post_filter` | Additionally filtered | Unaffected |
| `filter` aggregation | Does not filter hits | Only that bucket and its child aggregations are filtered |
| `global` aggregation | Does not change hits | Global branch ignores the top-level query |

Do not replace a top-level query with `post_filter` if your goal is also to reduce the number of documents analyzed by aggregations. `post_filter` is primarily meant for cases where hits and facets need different scopes.

### 5.5. Nested and reverse_nested: Switching Scope Between Root and Nested Documents

When a mapping declares an object as `nested`, Elasticsearch stores each nested object as a separate Lucene document to preserve relationships between fields within the same object. To aggregate fields inside a nested path, you need a `nested` aggregation:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "line_items": {
      "nested": {
        "path": "items"
      },
      "aggs": {
        "by_sku": {
          "terms": {
            "field": "items.sku"
          },
          "aggs": {
            "item_revenue": {
              "sum": {
                "field": "items.line_total"
              }
            },
            "parent_orders": {
              "reverse_nested": {},
              "aggs": {
                "order_revenue": {
                  "sum": {
                    "field": "amount"
                  }
                }
              }
            }
          }
        }
      }
    }
  }
}
```

The scope changes along the tree:

1. The search query selects root order documents.
2. `nested` switches to nested documents at path `items`.
3. `by_sku` groups line items by SKU.
4. `item_revenue` computes over line items.
5. `reverse_nested` returns to the root order documents corresponding to the SKU bucket.
6. `order_revenue` computes over those root orders.

`doc_count` of the `by_sku` bucket counts nested line items. `doc_count` of the `parent_orders` bucket after `reverse_nested` counts root order documents. The two numbers have different units and must be labeled clearly in reports.

## 6. Reading Aggregation Responses

For the aggregation tree shown earlier, the response typically looks like:

```json
{
  "aggregations": {
    "by_category": {
      "buckets": [
        {
          "key": "electronics",
          "doc_count": 3,
          "revenue": {
            "value": 3400000.0
          },
          "average_order": {
            "value": 1133333.333
          },
          "by_status": {
            "buckets": [
              {
                "key": "paid",
                "doc_count": 2,
                "status_revenue": {
                  "value": 2600000.0
                }
              }
            ]
          }
        }
      ]
    }
  }
}
```

Components:

- `aggregations`: root of the result tree.
- `by_category`: aggregation name declared in the request.
- `buckets`: list of created groups.
- `key`: bucket value or key.
- `doc_count`: number of documents belonging to the bucket.
- `revenue.value`: child metric value.
- `by_status.buckets`: child buckets within the current category scope.

Single-value metrics typically have `value`. Bucket aggregations typically have `buckets`. Multi-value metrics such as `stats` return an object with multiple properties, whereas `percentiles` returns percentiles inside a `values` structure.

## 7. REST API Practice: Order Analysis

This lab uses a dedicated index `lab_basic_aggregations_001`. Run the `HEAD` request in step 1 first. Only run `PUT` if the index does not yet exist; if the name is already used by someone else, choose a different name and replace it consistently across all requests. Creation/deletion operations are for learning environments only.

### Step 1 — Check and Create the Index

```http
HEAD /lab_basic_aggregations_001
```

If the index does not exist:

```http
PUT /lab_basic_aggregations_001
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": { "type": "keyword" },
      "customer_id": { "type": "keyword" },
      "region": { "type": "keyword" },
      "category": { "type": "keyword" },
      "status": { "type": "keyword" },
      "amount": { "type": "long" },
      "quantity": { "type": "integer" },
      "created_at": { "type": "date" },
      "items": {
        "type": "nested",
        "properties": {
          "sku": { "type": "keyword" },
          "quantity": { "type": "integer" },
          "line_total": { "type": "long" }
        }
      }
    }
  }
}
```

The lab uses one primary shard and zero replicas to run on a single-node environment. In production, shard and replica configuration should be based on capacity, scalability, and availability requirements.

### Step 2 — Index Six Sample Orders

```http
PUT /lab_basic_aggregations_001/_doc/o-001?refresh=wait_for
{
  "order_id": "o-001",
  "customer_id": "c-01",
  "region": "north",
  "category": "electronics",
  "status": "paid",
  "amount": 1200000,
  "quantity": 1,
  "created_at": "2026-01-03T09:00:00+07:00",
  "items": [
    { "sku": "hp-01", "quantity": 1, "line_total": 1200000 }
  ]
}

PUT /lab_basic_aggregations_001/_doc/o-002?refresh=wait_for
{
  "order_id": "o-002",
  "customer_id": "c-02",
  "region": "north",
  "category": "electronics",
  "status": "shipped",
  "amount": 800000,
  "quantity": 2,
  "created_at": "2026-01-04T10:00:00+07:00",
  "items": [
    { "sku": "hp-02", "quantity": 2, "line_total": 800000 }
  ]
}

PUT /lab_basic_aggregations_001/_doc/o-003?refresh=wait_for
{
  "order_id": "o-003",
  "customer_id": "c-01",
  "region": "south",
  "category": "books",
  "status": "paid",
  "amount": 250000,
  "quantity": 3,
  "created_at": "2026-01-05T11:00:00+07:00",
  "items": [
    { "sku": "bk-01", "quantity": 2, "line_total": 150000 },
    { "sku": "bk-02", "quantity": 1, "line_total": 100000 }
  ]
}

PUT /lab_basic_aggregations_001/_doc/o-004?refresh=wait_for
{
  "order_id": "o-004",
  "customer_id": "c-03",
  "region": "south",
  "category": "books",
  "status": "cancelled",
  "amount": 150000,
  "quantity": 1,
  "created_at": "2026-01-06T12:00:00+07:00",
  "items": [
    { "sku": "bk-01", "quantity": 1, "line_total": 150000 }
  ]
}

PUT /lab_basic_aggregations_001/_doc/o-005?refresh=wait_for
{
  "order_id": "o-005",
  "customer_id": "c-04",
  "region": "north",
  "category": "home",
  "status": "paid",
  "amount": 600000,
  "quantity": 2,
  "created_at": "2026-02-02T13:00:00+07:00",
  "items": [
    { "sku": "hm-01", "quantity": 2, "line_total": 600000 }
  ]
}

PUT /lab_basic_aggregations_001/_doc/o-006?refresh=wait_for
{
  "order_id": "o-006",
  "customer_id": "c-02",
  "region": "east",
  "category": "electronics",
  "status": "paid",
  "amount": 1400000,
  "quantity": 1,
  "created_at": "2026-02-03T14:00:00+07:00",
  "items": [
    { "sku": "hp-01", "quantity": 1, "line_total": 1400000 }
  ]
}
```

Fixed IDs let you re-run write requests without creating duplicate documents. `refresh=wait_for` makes data immediately available for the lab's search steps; do not force refreshes after every document in production ingest workloads.

### Step 3 — Build an Aggregation Tree by Category and Status

```http
GET /lab_basic_aggregations_001/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "order_count": {
          "value_count": {
            "field": "order_id"
          }
        },
        "revenue": {
          "sum": {
            "field": "amount"
          }
        },
        "average_order": {
          "avg": {
            "field": "amount"
          }
        },
        "by_status": {
          "terms": {
            "field": "status"
          },
          "aggs": {
            "status_revenue": {
              "sum": {
                "field": "amount"
              }
            }
          }
        }
      }
    }
  }
}
```

Expected results:

| Category | Orders | Total amount | Average amount |
| --- | ---: | ---: | ---: |
| electronics | 3 | 3,400,000 | 1,133,333.33 |
| books | 2 | 400,000 | 200,000 |
| home | 1 | 600,000 | 600,000 |

`order_count` counts `order_id` values; because each order has exactly one ID, it equals the number of orders in the lab. In general, a bucket's `doc_count` already counts documents, so there is no need to add `value_count` if you only want to count documents.

### Step 4 — Compare Query Scope and Filter Aggregation

Aggregate only paid orders:

```http
GET /lab_basic_aggregations_001/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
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
```

The results only include the 4 paid orders:

- electronics: 2 orders, 2,600,000.
- books: 1 order, 250,000.
- home: 1 order, 600,000.

Next, remove the top-level query and create two parallel filter buckets:

```http
GET /lab_basic_aggregations_001/_search
{
  "size": 0,
  "aggs": {
    "paid": {
      "filter": {
        "term": {
          "status": "paid"
        }
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    },
    "cancelled": {
      "filter": {
        "term": {
          "status": "cancelled"
        }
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
```

Both branches start from all six orders, and then each filter creates its own scope. `paid` has 4 orders; `cancelled` has 1 order with an amount of 150,000.

### Step 5 — Use global to Compare Full Index vs. Query Scope

```http
GET /lab_basic_aggregations_001/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "paid_scope": {
      "terms": {
        "field": "region"
      }
    },
    "all_orders": {
      "global": {},
      "aggs": {
        "by_status": {
          "terms": {
            "field": "status"
          }
        },
        "all_revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

`paid_scope` only receives the 4 paid orders. `all_orders` ignores the query and receives all six orders, with a total amount of 4,400,000. Two branches in the same aggregation tree can have different input scopes.

### Step 6 — Use post_filter for Facets

```http
GET /lab_basic_aggregations_001/_search
{
  "query": {
    "match_all": {}
  },
  "post_filter": {
    "term": {
      "category": "electronics"
    }
  },
  "aggs": {
    "categories": {
      "terms": {
        "field": "category"
      }
    }
  }
}
```

Hits only include the three electronics orders, while the `categories` aggregation still contains buckets for electronics, books, and home because `post_filter` does not narrow aggregation input.

### Step 7 — Group by Amount Ranges and Months

Range:

```http
GET /lab_basic_aggregations_001/_search
{
  "size": 0,
  "aggs": {
    "amount_ranges": {
      "range": {
        "field": "amount",
        "ranges": [
          { "key": "under_500k", "to": 500000 },
          { "key": "500k_to_1m", "from": 500000, "to": 1000000 },
          { "key": "at_least_1m", "from": 1000000 }
        ]
      }
    }
  }
}
```

Date histogram:

```http
GET /lab_basic_aggregations_001/_search
{
  "size": 0,
  "aggs": {
    "monthly_orders": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "month",
        "time_zone": "+07:00"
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
```

Expected results: January 2026 has 4 orders totaling 2,400,000; February 2026 has 2 orders totaling 2,000,000.

### Step 8 — Aggregate Nested Line Items and Return to Orders

```http
GET /lab_basic_aggregations_001/_search
{
  "size": 0,
  "aggs": {
    "items_scope": {
      "nested": {
        "path": "items"
      },
      "aggs": {
        "by_sku": {
          "terms": {
            "field": "items.sku",
            "size": 10
          },
          "aggs": {
            "item_revenue": {
              "sum": {
                "field": "items.line_total"
              }
            },
            "parent_orders": {
              "reverse_nested": {}
            }
          }
        }
      }
    }
  }
}
```

Expected results:

| SKU | Nested line items | Total line_total | Root orders |
| --- | ---: | ---: | ---: |
| hp-01 | 2 | 2,600,000 | 2 |
| hp-02 | 1 | 800,000 | 1 |
| bk-01 | 2 | 300,000 | 2 |
| bk-02 | 1 | 100,000 | 1 |
| hm-01 | 1 | 600,000 | 1 |

`by_sku.doc_count` counts line items; `parent_orders.doc_count` counts root orders containing the corresponding SKU. These two levels have different counting units.

### Step 9 — Verify and Clean Up the Lab

```http
GET /lab_basic_aggregations_001/_count
GET /lab_basic_aggregations_001/_mapping
```

Only delete after confirming the index contains only your practice data and is no longer needed for reference:

```http
DELETE /lab_basic_aggregations_001
```

This command deletes the entire index, orders, nested items, and mapping. Do not use wildcards, and do not delete application indices or data directories/Docker volumes to clean up a lesson.

## 8. Common Pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `terms` reports field is not aggregatable | Using a `text` field without fielddata | Use a `keyword` multi-field or an appropriately typed field. |
| Only 10 buckets returned | Default `terms.size` is 10 | Increase `size` in a controlled way or use `composite` for large bucket pagination. |
| Total bucket count lower than expected | `terms` only returns top terms; distributed data can have count errors | Check `sum_other_doc_count`, `doc_count_error_upper_bound`, shards, and terms parameters. |
| Average metric abnormally low or high | Documents missing values are excluded from the metric | Compare `doc_count`, `value_count`, and the count of valid values. |
| Cardinality does not equal exact distinct count | It is an approximate metric | Adjust `precision_threshold` or use another counting method if exact precision is required. |
| Date buckets shifted by day/month | Appropriate `time_zone` not set | Specify the business time zone and proper interval. |
| Histogram lacks desired empty buckets | Missing `min_doc_count: 0` or bounds | Use `min_doc_count`, `extended_bounds`, and `hard_bounds` when needed. |
| Aggregation includes unwanted documents | Top-level query does not restrict scope or `global` was used | Check query scope; add a filter bucket inside `global` if needed. |
| Hits are filtered but facets do not change | `post_filter` is being used | This is expected behavior; aggregations do not receive `post_filter`. |
| Nested bucket count exceeds order count | `doc_count` is counting nested documents | Use `reverse_nested` to return to root documents when counting orders. |
| Total revenue is doubled | Metric computed at the wrong nested/root scope or total field duplicated | Clearly define the data unit and scope before computing. |

## 9. Aggregation Design Checklist

Before writing an aggregation, answer these questions in order:

1. Does the user need a list of documents or only metrics? If only metrics, set `size: 0`.
2. Is the input document set the entire index or only documents matching a query?
3. Do you need `global`, `filter`, `filters`, or `post_filter` to create different scopes?
4. Should buckets be split by discrete values, numeric ranges, time, or conditions?
5. Do the fields have compatible aggregatable types?
6. Which metrics does each bucket need? `doc_count`, `sum`, `avg`, distinct count, or percentiles?
7. Does a child aggregation truly belong under the parent bucket?
8. Is there a risk of too many buckets, terms count errors, or high cardinality memory usage?
9. If using nested fields, is the metric counting nested items or root documents?
10. Do time zones, range boundaries, and metric units match business requirements?

Aggregation names should clearly describe their meaning, such as `monthly_revenue`, `orders_by_region`, or `paid_orders`, instead of `agg1` or `metric2`. Clear naming makes it easier for applications to parse responses and maintain query templates.

## 10. Practice Exercises

1. **Aggregation tree:** write a `category → status → region` tree where each bucket has total amount and average amount metrics. Explain the scope of each metric.
2. **Buckets and metrics:** using the six lab orders, compute order counts by category with `terms`, total amount with `sum`, and average value with `avg`. Cross-check with the result table.
3. **Range boundaries:** set amounts equal to 500,000 and 1,000,000. Determine which bucket receives each value and explain the `from` inclusive, `to` exclusive rule.
4. **Histogram:** group `amount` with an interval of 250,000; experiment with `min_doc_count`, `extended_bounds`, and `hard_bounds`.
5. **Date histogram:** compare `calendar_interval: month` with `fixed_interval: 30d`; explain why the two bucket types are not equivalent.
6. **Scope:** use a top-level query `status=paid`, then use `global` to compute full-index revenue. Explain why the two branches return different figures.
7. **Facets:** write a request using `post_filter` so hits only contain the electronics category while aggregations still count all categories.
8. **Nested:** aggregate revenue by SKU in `items`, then use `reverse_nested` to count root orders.
9. **Cardinality:** compare `value_count(customer_id)` and `cardinality(customer_id)`. Why do these two metrics not mean the same thing?
10. **Optimization:** an index has tens of thousands of brands. Evaluate the risks of increasing `terms.size` and propose a bucket pagination approach.

**Completion criteria:** learners can read an aggregation tree, distinguish buckets from metrics, accurately predict the data scope of query/filter/global/post_filter/nested, choose the right aggregation for discrete/range/time values, and explain `doc_count` compared to value-counting metrics.

## 11. Official References

- [Elastic — Aggregations](https://www.elastic.co/docs/explore-analyze/query-filter/aggregations)
- [Elastic — Bucket aggregations](https://www.elastic.co/docs/reference/aggregations/bucket)
- [Elastic — Metric aggregations](https://www.elastic.co/docs/reference/aggregations/metrics)
- [Elastic — Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation)
- [Elastic — Date histogram aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-datehistogram-aggregation)
- [Elastic — Global aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-global-aggregation)
- [Elastic — Nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-nested-aggregation)
- [Elastic — Reverse nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-reverse-nested-aggregation)

Parameters, bucket limits, metric calculations, and response structures should be verified against the **Elasticsearch version currently running**. Test on data whose distribution resembles production, especially when using `terms`, `cardinality`, histograms, or nested aggregations at large scale.
