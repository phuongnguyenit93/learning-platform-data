# Sub-Aggregations and Building Multi-Dimensional Analytics

## 1. From a Single Summary Number to Multi-Dimensional Reports

An online store wants to build a revenue dashboard. Knowing only system-wide total revenue is not enough. Operations needs to answer:

- What is the revenue by product category?
- Within each category, which brands contribute the most?
- For each brand, how does revenue change month over month?
- How many orders, units, and what average value does each group have?
- Can metrics be broken down by region, order status, or tenant?

Elasticsearch supports building these reports with **bucket aggregations**, **metric aggregations**, and **sub-aggregations**:

- Bucket aggregations partition documents into groups.
- Metric aggregations compute sums, averages, min, max, or estimated distinct counts.
- Sub-aggregations place aggregations inside a parent bucket aggregation to further subdivide groups or compute metrics over the exact document set of the parent bucket.

For instance, a report can follow this structure:

```text
Revenue
└── category
    ├── revenue, quantity, order count
    └── brand
        ├── revenue, average price
        └── month
            ├── revenue
            └── quantity
```

Sub-aggregations describe data across multiple dimensions in a single Search request. Good design requires clearly identifying whether each document represents an order, an order line, or a product; otherwise counts and totals can carry the wrong meaning.

This lesson belongs to the **Basic Aggregations** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module. The module teaches indexing, full-text search, and document analytics—from mappings, analyzers, Query DSL, and relevance scoring to aggregations, vector search, shard administration, query optimization, security, and Java/Spring Data Elasticsearch integration.

### Learning Objectives

After this lesson, you will be able to:

1. Understand how bucket aggregations, metric aggregations, and sub-aggregations differ.
2. Design an aggregation tree by category, brand, region, and time.
3. Combine `terms`, `date_histogram`, `filters`, and metric aggregations.
4. Compute sums, averages, counts, and estimated distinct counts per bucket.
5. Understand the meaning of document counts when each document represents an order line.
6. Use `nested` and `reverse_nested` aggregations for object arrays mapped as `nested`.
7. Use pipeline aggregations to compute derived values or sort already-created buckets.
8. Control bucket counts, errors, and costs when nesting multiple dimensions.
9. Practice with the REST API and integrate aggregations with Java/Spring.

## 2. Three Concepts to Distinguish

### 2.1. Bucket Aggregation

A bucket aggregation creates document groups based on a condition or field value. Common types:

| Aggregation | Grouping method |
|---|---|
| `terms` | One bucket per selected distinct value |
| `date_histogram` | Buckets by time intervals |
| `histogram` | Buckets by numeric intervals |
| `range` | Buckets by declared intervals |
| `filters` | Buckets by individual query filters |
| `nested` | Switches aggregation scope into nested documents |

A bucket contains `doc_count` and optional child aggregations.

### 2.2. Metric Aggregation

A metric aggregation computes over documents in the current scope:

| Metric | Meaning |
|---|---|
| `sum` | Sum of values |
| `avg` | Arithmetic mean |
| `min`, `max` | Minimum/maximum value |
| `value_count` | Number of values counted in the field |
| `cardinality` | Estimated number of distinct values |
| `stats` | Count, min, max, avg, sum |
| `extended_stats` | Stats plus variance and standard deviation |
| `percentiles` | Distribution percentiles |

Metric aggregations are typically leaf nodes in the tree because they return numeric results instead of creating child buckets.

### 2.3. Sub-Aggregation

A sub-aggregation is an aggregation declared inside the `aggs` block of a parent bucket aggregation.

Example:

```json
{
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "line_total"
          }
        }
      }
    }
  }
}
```

Here, `by_category` is the parent bucket aggregation; each category creates a bucket; `revenue` is a metric sub-aggregation running on the documents of that category bucket.

A sub-aggregation can be a metric or another bucket aggregation, which in turn can hold deeper sub-aggregations. This nesting creates multi-dimensional reports.

## 3. Identify the Right Document Grain Before Aggregating

Before writing a query, determine what a single document represents. For sales reporting, there are at least three common models:

| Document grain | One document represents | `doc_count` in category means |
|---|---|---|
| Order | One order | Number of orders containing that category |
| Order line | One product line item in an order | Number of line items in that category |
| Product | One product in the catalog | Number of products in that category |

In this lab, each document is **one order line**. Therefore:

- `doc_count` is the number of line items, not unique orders.
- `sum(quantity)` is the total number of product units.
- `sum(line_total)` is total line-item revenue.
- `cardinality(order_id)` is an estimated count of distinct orders, not guaranteed exact by default.

This is the most important rule in reporting: metrics are meaningful only when document grain and units of measurement are clearly defined.

## 4. Preparing Lab Data

We will build a report following the `category → brand → month` tree. Sample data includes tenant, region, sale date, quantity, unit price, and line total.

### Step 1 — Create Index and Mapping

```http
PUT /sales-lines-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": { "type": "keyword" },
      "line_id": { "type": "keyword" },
      "product_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "category": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "region": { "type": "keyword" },
      "status": { "type": "keyword" },
      "sold_at": { "type": "date" },
      "quantity": { "type": "integer" },
      "unit_price": { "type": "double" },
      "line_total": { "type": "double" }
    }
  }
}
```

Fields used for grouping such as `category`, `brand`, `region`, and `tenant_id` are `keyword`. `sold_at` is `date`; `quantity`, `unit_price`, and `line_total` are numeric for metric calculations.

`number_of_replicas: 0` is only for a single-node lab. Production requires replicas configured for availability and cluster capacity.

### Step 2 — Load Sample Order Lines

```http
POST /sales-lines-lab/_bulk?refresh=wait_for
{"index":{"_id":"l-001"}}
{"order_id":"o-100","line_id":"l-001","product_id":"p-01","tenant_id":"tenant-a","category":"keyboard","brand":"Logitech","region":"south","status":"completed","sold_at":"2026-01-05T10:00:00+07:00","quantity":2,"unit_price":1200000,"line_total":2400000}
{"index":{"_id":"l-002"}}
{"order_id":"o-100","line_id":"l-002","product_id":"p-02","tenant_id":"tenant-a","category":"mouse","brand":"Logitech","region":"south","status":"completed","sold_at":"2026-01-05T10:00:00+07:00","quantity":1,"unit_price":500000,"line_total":500000}
{"index":{"_id":"l-003"}}
{"order_id":"o-101","line_id":"l-003","product_id":"p-03","tenant_id":"tenant-a","category":"keyboard","brand":"Keychron","region":"north","status":"completed","sold_at":"2026-01-18T14:00:00+07:00","quantity":1,"unit_price":1800000,"line_total":1800000}
{"index":{"_id":"l-004"}}
{"order_id":"o-102","line_id":"l-004","product_id":"p-04","tenant_id":"tenant-a","category":"keyboard","brand":"Logitech","region":"south","status":"completed","sold_at":"2026-02-03T09:00:00+07:00","quantity":3,"unit_price":1100000,"line_total":3300000}
{"index":{"_id":"l-005"}}
{"order_id":"o-103","line_id":"l-005","product_id":"p-05","tenant_id":"tenant-a","category":"monitor","brand":"Dell","region":"north","status":"completed","sold_at":"2026-02-12T11:00:00+07:00","quantity":1,"unit_price":4200000,"line_total":4200000}
{"index":{"_id":"l-006"}}
{"order_id":"o-104","line_id":"l-006","product_id":"p-06","tenant_id":"tenant-a","category":"mouse","brand":"Logitech","region":"south","status":"cancelled","sold_at":"2026-02-20T15:00:00+07:00","quantity":2,"unit_price":450000,"line_total":900000}
{"index":{"_id":"l-007"}}
{"order_id":"o-105","line_id":"l-007","product_id":"p-07","tenant_id":"tenant-b","category":"keyboard","brand":"Keychron","region":"central","status":"completed","sold_at":"2026-03-02T10:00:00+07:00","quantity":2,"unit_price":1750000,"line_total":3500000}
{"index":{"_id":"l-008"}}
{"order_id":"o-106","line_id":"l-008","product_id":"p-08","tenant_id":"tenant-a","category":"monitor","brand":"Dell","region":"south","status":"completed","sold_at":"2026-03-15T10:00:00+07:00","quantity":2,"unit_price":3900000,"line_total":7800000}
{"index":{"_id":"l-009"}}
{"order_id":"o-107","line_id":"l-009","product_id":"p-09","tenant_id":"tenant-a","category":"keyboard","brand":"Keychron","region":"north","status":"completed","sold_at":"2026-03-22T10:00:00+07:00","quantity":1,"unit_price":1850000,"line_total":1850000}
```

The bulk body is NDJSON, not a JSON array. Each action and source is on its own line; real requests require a trailing newline. Check `errors` and each item in `items`. `refresh=wait_for` makes the lab data searchable immediately after writing.

## 5. Sub-Aggregation by category → brand → month

This is the main example of the lesson. The query restricts to tenant A and completed order lines in 2026, then splits by category, brand, and month.

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "completed" } },
        {
          "range": {
            "sold_at": {
              "gte": "2026-01-01T00:00:00+07:00",
              "lt": "2027-01-01T00:00:00+07:00"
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
        "size": 10
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "line_total"
          }
        },
        "units": {
          "sum": {
            "field": "quantity"
          }
        },
        "average_line_value": {
          "avg": {
            "field": "line_total"
          }
        },
        "order_count_estimate": {
          "cardinality": {
            "field": "order_id",
            "precision_threshold": 1000
          }
        },
        "by_brand": {
          "terms": {
            "field": "brand",
            "size": 5
          },
          "aggs": {
            "brand_revenue": {
              "sum": {
                "field": "line_total"
              }
            },
            "brand_units": {
              "sum": {
                "field": "quantity"
              }
            },
            "by_month": {
              "date_histogram": {
                "field": "sold_at",
                "calendar_interval": "month",
                "time_zone": "Asia/Ho_Chi_Minh",
                "min_doc_count": 0
              },
              "aggs": {
                "monthly_revenue": {
                  "sum": {
                    "field": "line_total"
                  }
                },
                "monthly_units": {
                  "sum": {
                    "field": "quantity"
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

### 5.1. Reading the Result Tree

```text
aggregations
└── by_category
    └── buckets[]
        ├── key: keyboard | mouse | monitor
        ├── doc_count
        ├── revenue
        ├── units
        ├── average_line_value
        ├── order_count_estimate
        └── by_brand
            └── buckets[]
                ├── key: Logitech | Keychron | Dell
                ├── doc_count
                ├── brand_revenue
                ├── brand_units
                └── by_month
                    └── buckets[]
                        ├── key_as_string
                        ├── doc_count
                        ├── monthly_revenue
                        └── monthly_units
```

Each level processes only documents belonging to its parent bucket. For instance, `by_month` sits inside a `brand` bucket of category `keyboard`, so it aggregates only order lines belonging to that exact category and brand.

### 5.2. Why Is `size: 0` on the Search Request?

`size: 0` at the Search request level requests no hits list. Aggregations still execute over documents matching the query. This is standard for dashboards or reporting APIs that need only statistics.

It differs from `size` inside a Terms aggregation:

- Search `size`: number of hit documents returned.
- Terms `size`: number of aggregation buckets returned.

### 5.3. Why Is the Query Filter Outside the Aggregations?

`query.bool.filter` restricts the input document set for all aggregations. In this example:

- Only tenant A is counted.
- Only order lines with status `completed` are counted.
- Only data within the date range is counted.

Set the tenant filter on the server from authenticated identity. Never let clients pick an arbitrary tenant and treat the filter as a standalone authorization mechanism.

## 6. Combining Multiple Metrics in the Same Bucket

Inside each category bucket, multiple metrics can be computed simultaneously:

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "line_total"
          }
        },
        "average_unit_price": {
          "avg": {
            "field": "unit_price"
          }
        },
        "min_price": {
          "min": {
            "field": "unit_price"
          }
        },
        "max_price": {
          "max": {
            "field": "unit_price"
          }
        },
        "price_stats": {
          "stats": {
            "field": "unit_price"
          }
        },
        "price_percentiles": {
          "percentiles": {
            "field": "unit_price",
            "percents": [50, 90, 95]
          }
        }
      }
    }
  }
}
```

A single category bucket can hold multiple independent metric results. There is no need to run multiple Search requests just to obtain `sum`, `avg`, `min`, and `max` over the same document set.

### 6.1. `value_count` Is Not Distinct Count

- `value_count` counts recorded values in the field.
- `cardinality` estimates the number of distinct values.
- `doc_count` counts documents in the bucket.

If each document has one `order_id`, then `value_count(order_id)` typically equals `doc_count`, even though multiple order lines can share the same order ID. To estimate unique orders, use `cardinality` or an appropriate data model.

### 6.2. Cardinality Is an Estimate

`cardinality` uses the HyperLogLog++ algorithm to estimate distinct counts within bounded memory. `precision_threshold` controls target accuracy/memory; higher values can improve accuracy while increasing cost. It is not a guarantee of strictly exact results.

If financial reports require strictly exact unique order counts, consider data modeling or an exact calculation process rather than relying on `cardinality` by default.

## 7. Multiple Independent Dimensions with Filters Aggregation

Terms aggregation splits by field values. Filters aggregation splits documents by predefined conditions, fitting dashboards that need fixed business segments.

Example separating `completed`, `cancelled`, and `pending`:

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "by_status": {
      "filters": {
        "filters": {
          "completed": {
            "term": {
              "status": "completed"
            }
          },
          "cancelled": {
            "term": {
              "status": "cancelled"
            }
          },
          "pending": {
            "term": {
              "status": "pending"
            }
          }
        }
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "line_total"
          }
        },
        "by_category": {
          "terms": {
            "field": "category",
            "size": 10
          }
        }
      }
    }
  }
}
```

The result has one bucket per named filter. Within each status bucket, `revenue` sums monetary totals and `by_category` further divides by category.

### 7.1. Differences Between `filters` and `terms`

| Criterion | `terms` | `filters` |
|---|---|---|
| How buckets are created | From field values occurring in data | From query filters defined by the author |
| Number of buckets | Depends on cardinality and `size` | Matches declared filters |
| Buckets with zero documents | Usually absent if term does not appear | Can return buckets with `doc_count: 0` |
| When to use | Top categories/brands/statuses | Fixed business groups like active/inactive or condition bands |

One document can match multiple filter buckets if filters overlap. Therefore, the sum of `doc_count` across `filters` buckets does not necessarily equal the unique document count.

## 8. Date Histogram Nested Inside Terms

Date Histogram creates buckets over time. When placed inside a Terms aggregation, you can track monthly trends per category or brand.

Example `category → month`:

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "monthly": {
          "date_histogram": {
            "field": "sold_at",
            "calendar_interval": "month",
            "time_zone": "Asia/Ho_Chi_Minh",
            "min_doc_count": 0,
            "extended_bounds": {
              "min": "2026-01-01",
              "max": "2026-06-30"
            }
          },
          "aggs": {
            "revenue": {
              "sum": {
                "field": "line_total"
              }
            }
          }
        }
      }
    }
  }
}
```

### 8.1. Calendar Interval vs. Fixed Interval

- `calendar_interval: month` splits by calendar months, which vary in length.
- `fixed_interval: 30d` splits by fixed 30-day durations, not equivalent to calendar months.
- `time_zone` determines how buckets align to a time zone.

For monthly reports of Vietnamese businesses, agree on a business time zone such as `Asia/Ho_Chi_Minh`. Timestamps should be stored consistently, usually in UTC or with explicit offsets.

### 8.2. `min_doc_count` and `extended_bounds`

- `min_doc_count: 0` allows generating empty buckets within the requested bounds.
- `extended_bounds` extends the bucket range to include boundary marks even when no documents occur there.
- `hard_bounds` can restrict generated buckets when bounding the time domain is needed.

`extended_bounds` does not replace a `range` query. To limit input documents from January to June, still place a `range` filter in the query. Bounds control the bucket timeline, while the query controls which documents are aggregated.

## 9. Building Analytics by Region and Category

Another report might need `category → region → metric`:

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "completed" } }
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
        "by_region": {
          "terms": {
            "field": "region",
            "size": 10
          },
          "aggs": {
            "revenue": {
              "sum": {
                "field": "line_total"
              }
            },
            "units": {
              "sum": {
                "field": "quantity"
              }
            },
            "average_unit_price": {
              "avg": {
                "field": "unit_price"
              }
            }
          }
        }
      }
    }
  }
}
```

The results show revenue per region within each category. This structure works well for drill-down dashboards: the user picks a category and views the corresponding regions.

## 10. Filter Aggregation vs. Query Filter

Both can constrain documents, yet their scopes of effect differ.

### 10.1. Query Filter Constrains All Aggregations

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "completed"
          }
        }
      ]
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
```

Every aggregation below sees only `completed` documents.

### 10.2. Filter Aggregation Constrains a Single Branch

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "query": {
    "match_all": {}
  },
  "aggs": {
    "all_lines_by_category": {
      "terms": {
        "field": "category"
      }
    },
    "completed_only": {
      "filter": {
        "term": {
          "status": "completed"
        }
      },
      "aggs": {
        "by_category": {
          "terms": {
            "field": "category"
          }
        },
        "revenue": {
          "sum": {
            "field": "line_total"
          }
        }
      }
    }
  }
}
```

Here, `all_lines_by_category` aggregates all statuses; `completed_only` creates a separate filter bucket; sub-aggregations inside `completed_only` compute only over `completed` documents.

Use `filter` aggregation when a single Search request needs multiple statistical branches over different subsets of documents.

## 11. Nested Aggregations for Object Arrays

A product document can contain a `variants` array:

```json
{
  "product_id": "p-500",
  "name": "Laptop",
  "variants": [
    {
      "sku": "LAP-BLK-16",
      "color": "black",
      "stock": 5
    },
    {
      "sku": "LAP-SLV-32",
      "color": "silver",
      "stock": 8
    }
  ]
}
```

If `variants` is mapped as a regular `object`, Elasticsearch flattens the fields of object arrays. When you need to preserve relationships between fields of each element, declare type `nested`.

### 11.1. Nested Mapping

```http
PUT /products-nested-lab
{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "variants": {
        "type": "nested",
        "properties": {
          "sku": { "type": "keyword" },
          "color": { "type": "keyword" },
          "stock": { "type": "integer" }
        }
      }
    }
  }
}
```

Nested objects are indexed as separate nested documents linked to their parent document. This preserves the correlation among `color`, `sku`, and `stock` for each variant, at the cost of more internal documents and higher query/aggregation overhead.

### 11.2. Nested Aggregation

```http
GET /products-nested-lab/_search
{
  "size": 0,
  "aggs": {
    "variants_scope": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "by_color": {
          "terms": {
            "field": "variants.color"
          },
          "aggs": {
            "total_stock": {
              "sum": {
                "field": "variants.stock"
              }
            }
          }
        }
      }
    }
  }
}
```

The `nested` aggregation shifts scope from parent documents to nested documents at path `variants`. `doc_count` in the color bucket now counts nested variant documents, not parent products.

### 11.3. Returning to Parent with reverse_nested

If you need to count parent products by color:

```http
GET /products-nested-lab/_search
{
  "size": 0,
  "aggs": {
    "variants_scope": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "by_color": {
          "terms": {
            "field": "variants.color"
          },
          "aggs": {
            "parent_products": {
              "reverse_nested": {},
              "aggs": {
                "product_count": {
                  "cardinality": {
                    "field": "product_id"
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

`reverse_nested` switches from nested scope back to parent scope. `doc_count` in `parent_products` counts parent documents linked to that nested bucket. Only use `reverse_nested` inside a `nested` aggregation matching the mapping.

## 12. Pipeline Sub-Aggregations

Pipeline aggregations do not read document fields directly like regular metric aggregations. They consume outputs from previously computed aggregations/buckets via `buckets_path`.

Some pipeline aggregations:

| Pipeline | Purpose |
|---|---|
| `bucket_script` | Computes a new value from metrics inside a bucket |
| `bucket_selector` | Filters buckets based on an expression |
| `bucket_sort` | Sorts and truncates already-created buckets |
| `derivative` | Computes change between consecutive buckets |
| `cumulative_sum` | Computes a running total |
| `moving_fn` | Computes over a sliding window of buckets |

### 12.1. Computing Revenue per Unit

Inside each category, you can compute `revenue_per_unit` from total revenue and total quantity:

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "line_total"
          }
        },
        "units": {
          "sum": {
            "field": "quantity"
          }
        },
        "revenue_per_unit": {
          "bucket_script": {
            "buckets_path": {
              "total_revenue": "revenue",
              "total_units": "units"
            },
            "script": "params.total_units > 0 ? params.total_revenue / params.total_units : 0"
          }
        }
      }
    }
  }
}
```

`buckets_path` assigns aliases to input metrics. The script uses the metric values computed inside each category bucket. The sample handles division by zero to avoid errors when a bucket has zero quantity.

### 12.2. Filtering Buckets by Metric

Example keeping only categories with revenue above 5 million:

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "line_total"
          }
        },
        "high_revenue_only": {
          "bucket_selector": {
            "buckets_path": {
              "amount": "revenue"
            },
            "script": "params.amount > 5000000"
          }
        }
      }
    }
  }
}
```

Pipeline selectors run after buckets and metrics have already been computed. It can drop buckets from the response, but does not spare Elasticsearch the work of computing the initial buckets and metrics.

### 12.3. Bucket Sort Only Sorts Existing Buckets

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 50
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "line_total"
          }
        },
        "top_by_revenue": {
          "bucket_sort": {
            "sort": [
              {
                "revenue": {
                  "order": "desc"
                }
              }
            ],
            "size": 5
          }
        }
      }
    }
  }
}
```

`bucket_sort` only sorts parent buckets already created and returned by the Terms aggregation. It cannot recover categories previously dropped due to Terms `size` or shard candidate selection. If you need globally top categories by revenue, design an appropriate distribution/ordering strategy and check the accuracy limits of sub-aggregation ordering; do not rely on `bucket_sort` to fix missing candidates.

## 13. Top Documents Inside Each Bucket

Sometimes a dashboard needs summary metrics alongside a few representative products in each group. You can use `top_hits` or `top_metrics` as a sub-aggregation.

Example fetching the highest-value order lines in each category:

```http
GET /sales-lines-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "top_lines": {
          "top_hits": {
            "size": 2,
            "sort": [
              {
                "line_total": {
                  "order": "desc"
                }
              }
            ],
            "_source": [
              "product_id",
              "brand",
              "line_total",
              "sold_at"
            ]
          }
        }
      }
    }
  }
}
```

`top_hits` returns fuller documents but can consume memory and produce large responses. If you only need a few sorted field values, consider `top_metrics` to reduce payload size. Cap hits per bucket and total buckets.

## 14. Limiting Bucket Count and Controlling Performance

Multi-dimensional sub-aggregations can grow bucket counts exponentially.

For example:

- 20 categories.
- Each category has 30 brands.
- Each brand has 12 months.
- Each month has 5 regions.

The theoretical maximum number of leaf buckets can reach:

\[
20 \times 30 \times 12 \times 5 = 36{,}000
\]

This excludes intermediate buckets, metrics, shard-level structures, and sibling branches. Elasticsearch enforces `search.max_buckets` to protect the cluster from responses with excessive buckets.

### 14.1. Cost-Reduction Principles

1. Use query filters to restrict tenant, time range, and status upfront.
2. Request only the analytical dimensions the dashboard actually needs.
3. Set reasonable `size` limits on each Terms aggregation.
4. Avoid stacking multiple high-cardinality Terms levels.
5. Use Date Histogram with an appropriate time interval.
6. Limit `top_hits` per bucket.
7. Use Composite aggregation when paginating all buckets.
8. Monitor heap, latency, aggregation circuit breakers, and bucket counts.
9. Consider pre-aggregated reports or transforms when the same statistics are queried frequently over large datasets.

### 14.2. Sub-Aggregations Do Not Shrink Input Document Count

Nesting aggregations does not mean each level reads only an independent slice of data. Each child bucket is computed over documents belonging to its parent bucket. With many dimensions, Elasticsearch still has to process the corresponding dataset and bucket structures.

Do not add extra aggregation branches just to "fetch everything upfront." Design responses around the dashboard's real needs.

## 15. Reading Responses and Avoiding Unit Confusion

With the `category → brand → month` tree:

- `by_category.buckets[].doc_count`: number of order-line documents in the category.
- `revenue.value`: sum of `line_total` in the category.
- `units.value`: sum of `quantity` in the category.
- `order_count_estimate.value`: estimated distinct `order_id` count.
- `by_brand.buckets[].doc_count`: number of order-line documents for that brand in the category.
- `by_month.buckets[].doc_count`: number of order-line documents for that brand in the month.
- `monthly_revenue.value`: total money in that month and brand.

### 15.1. Total Revenue Across Levels

If child buckets cover the entire parent bucket without dropped candidates or errors, summing brand revenues can match category revenue. However, this does not hold if:

- Terms `size` truncates buckets.
- Filters or `min_doc_count` drop some buckets.
- Data has missing fields or multi-valued fields.
- Distributed Terms aggregations miss metric contributions due to candidate selection.

Always verify bucket scope and errors before reconciling totals.

### 15.2. Average Metrics Are Not Additive

Do not sum or average per-bucket `avg` values to obtain an overall average. To compute an overall average, sum `sum` and divide by `value_count`, or run `avg` at the parent level on the right field and document set. An average of child averages is only accurate when weights happen to match.

## 16. Java API Client Integration

Example building the `category → brand → month` aggregation using the Elasticsearch Java API Client:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.CalendarInterval;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;

public class SalesAggregationService {
    private final ElasticsearchClient client;

    public SalesAggregationService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<Void> aggregateSales() throws IOException {
        return client.search(s -> s
            .index("sales-lines-lab")
            .size(0)
            .aggregations("by_category", a -> a
                .terms(t -> t
                    .field("category")
                    .size(10)
                )
                .aggregations("revenue", child -> child
                    .sum(sum -> sum.field("line_total"))
                )
                .aggregations("by_brand", child -> child
                    .terms(t -> t
                        .field("brand")
                        .size(5)
                    )
                    .aggregations("orders", metric -> metric
                        .cardinality(c -> c.field("order_id"))
                    )
                    .aggregations("by_month", month -> month
                        .dateHistogram(h -> h
                            .field("sold_at")
                            .calendarInterval(CalendarInterval.Month)
                            .timeZone("Asia/Ho_Chi_Minh")
                        )
                        .aggregations("monthly_revenue", metric -> metric
                            .sum(sum -> sum.field("line_total"))
                        )
                    )
                )
            ),
            Void.class
        );
    }
}
```

This illustrates request construction; enum names and builders may vary by Java API Client version. In real applications, add server-side query filters for tenant/status/date range before running aggregations.

### 16.1. Reading Buckets and Metrics

Example iterating over the response:

```java
var categories = response.aggregations()
    .get("by_category")
    .sterms();

for (var categoryBucket : categories.buckets().array()) {
    String category = categoryBucket.key();
    double categoryRevenue = categoryBucket.aggregations()
        .get("revenue")
        .sum()
        .value();

    var brands = categoryBucket.aggregations()
        .get("by_brand")
        .sterms();

    for (var brandBucket : brands.buckets().array()) {
        String brand = brandBucket.key();
        long orderEstimate = brandBucket.aggregations()
            .get("orders")
            .cardinality()
            .value();

        var months = brandBucket.aggregations()
            .get("by_month")
            .dateHistogram();

        for (var monthBucket : months.buckets().array()) {
            double monthRevenue = monthBucket.aggregations()
                .get("monthly_revenue")
                .sum()
                .value();

            System.out.printf(
                "%s / %s / %s: revenue=%.2f%n",
                category,
                brand,
                monthBucket.keyAsString(),
                monthRevenue
            );
        }
    }
}
```

`categoryRevenue`, `brand`, and `orderEstimate` show how to read different branches; adjust numeric types and accessors according to your client version's generated API. `cardinality` is an estimate, so name variables and fields to reflect that.

## 17. Spring Data Elasticsearch

Spring Data Elasticsearch supports aggregations via `ElasticsearchOperations` and query abstractions such as `NativeQuery`. Builder syntax and packages change across versions; when building multi-dimensional reports, follow the exact dependency version in use.

One way to structure a service:

```java
import org.springframework.stereotype.Service;
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;

@Service
public class SalesReportService {
    private final ElasticsearchOperations operations;

    public SalesReportService(ElasticsearchOperations operations) {
        this.operations = operations;
    }

    // Build a NativeQuery with the category -> brand -> month
    // aggregation tree, execute through operations.search(...),
    // then map the aggregation response to a report DTO.
}
```

For complex aggregations or when newer Elasticsearch features are needed, you can use the Java API Client directly inside a Spring service. Separate query builders from controllers to:

- Whitelist allowed group-by fields.
- Obtain the tenant from the authenticated security context.
- Cap bucket counts and query timeouts.
- Normalize aggregation responses into stable DTOs for the frontend.
- Log queries and operational metrics.

Never accept raw aggregation DSL from clients and forward it directly to the cluster.

## 18. Common Issues and Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| Category revenue exceeds sum of brands | Brand Terms `size` truncated buckets or distributed error occurred | Check `size`, `shard_size`, error bounds, and remaining buckets. |
| `doc_count` interpreted as order count | Each document is actually an order line | Identify document grain; use `cardinality(order_id)` if an estimate is acceptable. |
| Overall average differs from average of child averages | Buckets have different document counts | Compute from sum/count or run `avg` at the parent level. |
| Months shifted by a day | Missing `time_zone` or inconsistent timestamps | Standardize UTC/offsets and business time zone. |
| Missing months with zero transactions | Default `min_doc_count` omits empty buckets | Use `min_doc_count: 0` and appropriate bounds. |
| Nested aggregation fails to run | Field not mapped as `nested` | Check mapping; create index with proper schema and reindex if changed. |
| Nested `doc_count` exceeds product count | Count is counting nested documents | Use `reverse_nested` to return to parent scope. |
| Pipeline cannot find metric | Wrong name or level in `buckets_path` | Verify aggregation names and relative path within current bucket. |
| `bucket_selector` does not speed up queries much | Pipeline runs after buckets/metrics are computed | Shrink input buckets and filter early via query/filter where appropriate. |
| `bucket_sort` does not return top-revenue category | Parent Terms already truncated candidates before `bucket_sort` | Increase candidates carefully or design proper ordering/Composite. |
| Exceeds `search.max_buckets` | Too many levels and high cardinality | Reduce sizes/dimensions, use Composite, or pre-aggregate. |
| Results differ from SQL reports | Different grain, time zone, missing values, or distinct-count approximation | Align metric definitions and reconcile on the same dataset. |

## 19. Multi-Dimensional Analytics Design Checklist

**Data Model**

- Does a single document represent an order, order line, or product?
- Do group-by fields have the right `keyword`/`date`/numeric mappings?
- Do object arrays need `nested` to preserve field correlations?
- How are missing fields and multi-valued fields handled?

**Aggregation Tree**

- Do parent and child buckets reflect reporting dimensions?
- Are metrics placed in the right bucket scope?
- Do you need Terms, Date Histogram, Filters, or Nested?
- Do you need to return to parent scope via `reverse_nested`?
- Does pipeline `buckets_path` point to the right metric?

**Correctness**

- Which document type is `doc_count` counting?
- Does `cardinality` tolerate approximation error?
- Are averages properly weighted?
- Are time zones and date ranges consistent?
- Could Terms `size`/`order` drop buckets?

**Performance**

- What is the total number of buckets that could be created?
- Are multiple high-cardinality Terms nested together?
- Is `top_hits` size bounded?
- Should Composite be used when iterating all buckets?
- Have latency, heap, and circuit breakers been measured?

**Security and Application**

- Is the tenant filter added server-side?
- Can clients select only whitelisted group-by dimensions?
- Are responses mapped to stable DTOs?
- Are timeouts, size limits, and logging in place?

## 20. Practice Exercises and Self-Check Questions

### Exercise 1 — Category → brand → month

In `sales-lines-lab`:

1. Run the `category → brand → month` aggregation.
2. Compute `revenue`, `units`, and `average_line_value` at each level.
3. Restrict to `tenant-a` and status `completed`.
4. Check category revenue totals against brand totals.
5. Explain why the two totals might not match.

### Exercise 2 — Statistics by Region

Add a `region` dimension under `category`. Compare revenue across `north`, `south`, and `central`. Restrict the time range by quarter and set the Vietnam time zone.

### Exercise 3 — Filters Aggregation

Create `completed`, `cancelled`, and `pending` buckets. Inside each bucket, compute revenue by category. Explain why one document can appear in multiple filter buckets if filters overlap.

### Exercise 4 — Nested and reverse_nested

Create a product index with `nested` `variants`. Aggregate stock by color, then use `reverse_nested` to count parent products per color.

### Exercise 5 — Pipeline Aggregations

Compute revenue per unit with `bucket_script`. Use `bucket_selector` to keep high-revenue categories. Try `bucket_sort` and explain its limitation when the parent Terms aggregation has already truncated buckets.

### Exercise 6 — Controlling Bucket Explosion

Build a `category → brand → region → month` tree. Calculate the theoretical bucket count, reduce sizes per dimension, and compare latency/response size. Determine when to switch to Composite aggregation.

### Questions

1. How do bucket aggregations differ from metric aggregations?
2. Which document set does a sub-aggregation run on?
3. Why must document grain be determined before aggregating?
4. Is `doc_count` on an order-line index the number of orders?
5. How does `cardinality` differ from `value_count`?
6. When should you use Filters aggregation instead of Terms?
7. How does `calendar_interval` differ from `fixed_interval`?
8. When are `nested` and `reverse_nested` needed?
9. Where do pipeline aggregations get their data?
10. Why can't `bucket_sort` recover buckets already dropped by Terms?
11. Why shouldn't you directly average child averages to get an overall average?
12. Which factors cause bucket counts and cost to grow exponentially?

## 21. Official References

- [Sub-aggregations](https://www.elastic.co/docs/explore-analyze/query-filter/aggregations): nesting aggregations inside buckets.
- [Bucket aggregations](https://www.elastic.co/docs/explore-analyze/query-filter/aggregations/bucket-aggregations): Terms, Date Histogram, Filters, and other bucket types.
- [Metric aggregations](https://www.elastic.co/docs/explore-analyze/query-filter/aggregations/metric-aggregations): Sum, Avg, Stats, Cardinality, and other metrics.
- [Date histogram aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-datehistogram-aggregation): calendar/fixed intervals, time zones, and bounds.
- [Nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-nested-aggregation): aggregating nested documents.
- [Reverse nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-reverse-nested-aggregation): returning to parent scope.
- [Pipeline aggregations](https://www.elastic.co/docs/reference/aggregations/pipeline): Bucket Script, Bucket Selector, Bucket Sort, and other pipelines.
- [Search settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/search-settings): limiting bucket count via `search.max_buckets`.
- [Java API Client aggregations](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/aggregations): building and reading aggregations in Java.

**Takeaway:** Sub-aggregations build multi-dimensional reports by nesting buckets and metrics in a single tree. Determine document grain first, place metrics in the right scope, use Terms for value grouping, Date Histogram for time, Filters for conditional groups, and Nested/Reverse Nested when object array correlations must be preserved. Pipeline aggregations compute over existing buckets; they do not replace initial bucket selection. Always control bucket counts, cardinality, errors, and access permissions so dashboards stay both accurate and operationally stable.
