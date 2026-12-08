# Bucket Script, Bucket Selector, and Bucket Sort in Elasticsearch

A revenue report often requires multiple processing steps for each data group: summing revenue, summing cost, computing profit, filtering out groups below a threshold, and sorting the remaining groups by profit. Offloading all calculations to the application forces the client to download many buckets and compute, filter, and sort them itself. Elasticsearch provides **pipeline aggregations** to perform these steps on the results of other aggregations.

The three key pipeline aggregations in this lesson are:

- **Bucket Script:** computes a new metric per bucket from sibling metrics.
- **Bucket Selector:** keeps or removes buckets based on the result of a Boolean script.
- **Bucket Sort:** sorts, skips a leading number of buckets, and limits the number of returned buckets.

They operate on aggregation results. They do not replace queries/filters for reducing input documents, and they do not modify the search hits list.

This lesson belongs to the **Advanced Aggregations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, and document analytics—from mapping, analyzers, Query DSL, and relevance scoring to aggregations and vector search—alongside shard management, query optimization, security, backups, and Java/Spring Data Elasticsearch integration. This content focuses on combining the three pipeline aggregations to build reports with computed metrics, bucket filter conditions, and result ordering.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish metric aggregations, bucket aggregations, and pipeline aggregations.
2. Explain why pipeline aggregations process already-computed aggregation results.
3. Use `buckets_path` to reference metrics within the current bucket.
4. Write a Bucket Script to compute profit, ratios, or derived metrics.
5. Write a Bucket Selector to retain buckets matching a condition.
6. Use Bucket Sort to order and limit buckets.
7. Distinguish filtering buckets from filtering documents in query context.
8. Understand the effects of `gap_policy`, `format`, `from`, `size`, and sort paths.
9. Recognize the limitations of Bucket Sort when the parent is a Terms aggregation.
10. Design and test a multi-step summary report on realistic data.

## 2. Reviewing the three aggregation types

Elasticsearch has many aggregations, which can be grouped by role:

| Type | Role | Examples |
|---|---|---|
| Bucket aggregation | Splits documents into groups | `terms`, `date_histogram`, `range`, `filter` |
| Metric aggregation | Computes values over documents in a scope | `sum`, `avg`, `min`, `max`, `value_count` |
| Pipeline aggregation | Computes or processes results of other aggregations | `bucket_script`, `bucket_selector`, `bucket_sort` |

Example category report:

1. `terms` creates buckets for each category.
2. `sum` calculates total revenue and cost in each category.
3. `bucket_script` calculates profit and profit margin from those two totals.
4. `bucket_selector` excludes categories that do not meet the profit threshold.
5. `bucket_sort` sorts categories by profit and returns only the top buckets.

### 2.1. Pipeline aggregations do not run directly on individual documents

A pipeline aggregation takes the output of other aggregations as its input. In the example above, Bucket Script does not iterate over individual orders to sum revenue itself; the `sum` aggregations have already computed the totals in each bucket. The script simply uses those results to produce a new metric.

```mermaid
flowchart TD
    A["Search query / filter"] --> B["Bucket aggregation: terms by category"]
    B --> C["Metric aggregation: sum revenue, sum cost"]
    C --> D["Bucket Script: profit, margin"]
    D --> E["Bucket Selector: keep buckets meeting threshold"]
    E --> F["Bucket Sort: sort and limit buckets"]
    F --> G["Aggregation response"]
```

The diagram illustrates the logical processing flow. Pipeline aggregations only operate on the aggregation result tree; they do not modify indexed data.

## 3. Preparing practice data

We create the `sales_pipeline_demo` index to compute revenue, cost, profit, and profit margin by category. The commands use Kibana Dev Tools or Elasticsearch Console on a dev/test cluster.

### 3.1. Mapping

```http
PUT /sales_pipeline_demo
{
  "mappings": {
    "properties": {
      "order_id": { "type": "keyword" },
      "category": { "type": "keyword" },
      "region": { "type": "keyword" },
      "status": { "type": "keyword" },
      "revenue_vnd": { "type": "double" },
      "cost_vnd": { "type": "double" },
      "quantity": { "type": "integer" },
      "order_date": { "type": "date" }
    }
  }
}
```

Revenue and cost use numeric types so they can be summed and computed. For real currency data, choose an appropriate storage convention; many systems store the smallest currency unit as integer/long to avoid floating-point rounding errors.

### 3.2. Index sample documents

```http
PUT /sales_pipeline_demo/_doc/o-001
{
  "order_id": "o-001",
  "category": "headphones",
  "region": "north",
  "status": "paid",
  "revenue_vnd": 5000000,
  "cost_vnd": 3500000,
  "quantity": 10,
  "order_date": "2026-11-01"
}

PUT /sales_pipeline_demo/_doc/o-002
{
  "order_id": "o-002",
  "category": "headphones",
  "region": "south",
  "status": "paid",
  "revenue_vnd": 2000000,
  "cost_vnd": 1300000,
  "quantity": 4,
  "order_date": "2026-11-02"
}

PUT /sales_pipeline_demo/_doc/o-003
{
  "order_id": "o-003",
  "category": "earbuds",
  "region": "north",
  "status": "paid",
  "revenue_vnd": 4000000,
  "cost_vnd": 3200000,
  "quantity": 20,
  "order_date": "2026-11-03"
}

PUT /sales_pipeline_demo/_doc/o-004
{
  "order_id": "o-004",
  "category": "earbuds",
  "region": "south",
  "status": "paid",
  "revenue_vnd": 2000000,
  "cost_vnd": 1400000,
  "quantity": 10,
  "order_date": "2026-11-04"
}

PUT /sales_pipeline_demo/_doc/o-005
{
  "order_id": "o-005",
  "category": "speakers",
  "region": "north",
  "status": "paid",
  "revenue_vnd": 3000000,
  "cost_vnd": 2700000,
  "quantity": 6,
  "order_date": "2026-11-05"
}

PUT /sales_pipeline_demo/_doc/o-006
{
  "order_id": "o-006",
  "category": "accessories",
  "region": "south",
  "status": "paid",
  "revenue_vnd": 1000000,
  "cost_vnd": 600000,
  "quantity": 25,
  "order_date": "2026-11-06"
}

PUT /sales_pipeline_demo/_doc/o-007
{
  "order_id": "o-007",
  "category": "wearables",
  "region": "north",
  "status": "paid",
  "revenue_vnd": 10000000,
  "cost_vnd": 9500000,
  "quantity": 8,
  "order_date": "2026-11-07"
}

PUT /sales_pipeline_demo/_doc/o-008
{
  "order_id": "o-008",
  "category": "headphones",
  "region": "north",
  "status": "cancelled",
  "revenue_vnd": 900000,
  "cost_vnd": 500000,
  "quantity": 2,
  "order_date": "2026-11-08"
}

POST /sales_pipeline_demo/_refresh
```

Document `o-008` has status `cancelled` to demonstrate query filtering. Report calculations will only include `paid` orders.

### 3.3. Expected results before applying pipelines

For paid orders:

| Category | Revenue | Cost | Profit | Margin |
|---|---:|---:|---:|---:|
| headphones | 7.000.000 | 4.800.000 | 2.200.000 | 31,43% |
| earbuds | 6.000.000 | 4.600.000 | 1.400.000 | 23,33% |
| speakers | 3.000.000 | 2.700.000 | 300.000 | 10,00% |
| accessories | 1.000.000 | 600.000 | 400.000 | 40,00% |
| wearables | 10.000.000 | 9.500.000 | 500.000 | 5,00% |

Margin is calculated as:

\[
ProfitMargin(\%) =
\frac{Revenue - Cost}{Revenue} \times 100
\]

We will use these figures to verify Bucket Script, Bucket Selector, and Bucket Sort.

## 4. buckets_path: how pipelines read metrics

A pipeline aggregation needs to know where its input metrics live. The `buckets_path` parameter maps a variable name in the script to an aggregation path.

Example:

```json
"buckets_path": {
  "revenue": "total_revenue",
  "cost": "total_cost"
}
```

The script can read both values via `params.revenue` and `params.cost`.

Some rules:

- Metric paths typically reference a child aggregation name inside the current bucket.
- For nested bucket aggregations, use `>` to traverse bucket levels.
- For multi-value metric aggregations, you may need to specify the sub-metric, such as `stats.avg`.
- `_count` is a special path referencing the bucket's `doc_count` in pipeline aggregations that support it.
- Input metrics must have numeric values compatible with the calculation.

Path examples:

| Path | Meaning |
|---|---|
| `total_revenue` | Child metric named `total_revenue` in the current bucket |
| `sales_stats.avg` | The `avg` value of the multi-value metric `sales_stats` |
| `by_region>total_revenue` | Traverse through the `by_region` bucket aggregation to a child metric |
| `_count` | Number of documents in the bucket, for pipelines supporting this path |

The path must match the actual aggregation structure. If a metric name is wrong or does not exist in that scope, Elasticsearch will report an error when parsing or executing the aggregation.

## 5. Bucket Script: computing a new metric per bucket

Bucket Script is a parent pipeline aggregation. It runs a script for each bucket of its parent multi-bucket aggregation and creates a new numeric metric from existing metrics.

### 5.1. Example: computing profit

We group orders by category, compute total revenue and cost, and then take the difference:

```http
GET /sales_pipeline_demo/_search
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
        "field": "category",
        "size": 20
      },
      "aggs": {
        "total_revenue": {
          "sum": {
            "field": "revenue_vnd"
          }
        },
        "total_cost": {
          "sum": {
            "field": "cost_vnd"
          }
        },
        "profit": {
          "bucket_script": {
            "buckets_path": {
              "revenue": "total_revenue",
              "cost": "total_cost"
            },
            "script": "params.revenue - params.cost"
          }
        }
      }
    }
  }
}
```

In each bucket:

1. `total_revenue` calculates total revenue.
2. `total_cost` calculates total cost.
3. `profit` takes both values and computes the difference.

Sample response excerpt:

```json
{
  "key": "headphones",
  "doc_count": 2,
  "total_revenue": {
    "value": 7000000.0
  },
  "total_cost": {
    "value": 4800000.0
  },
  "profit": {
    "value": 2200000.0
  }
}
```

Bucket Script does not sum documents directly and does not create new buckets. It only produces a derived metric for the current bucket.

### 5.2. Computing profit margin

You can reference the newly created `profit` metric to compute a ratio:

```http
GET /sales_pipeline_demo/_search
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
        "field": "category",
        "size": 20
      },
      "aggs": {
        "total_revenue": {
          "sum": {
            "field": "revenue_vnd"
          }
        },
        "total_cost": {
          "sum": {
            "field": "cost_vnd"
          }
        },
        "profit": {
          "bucket_script": {
            "buckets_path": {
              "revenue": "total_revenue",
              "cost": "total_cost"
            },
            "script": "params.revenue - params.cost"
          }
        },
        "margin_percent": {
          "bucket_script": {
            "buckets_path": {
              "revenue": "total_revenue",
              "profit": "profit"
            },
            "script": "params.revenue > 0 ? 100.0 * params.profit / params.revenue : 0.0",
            "format": "###.##"
          }
        }
      }
    }
  }
}
```

`format` produces an additional `value_as_string` display string; the numeric `value` is preserved for subsequent processing steps. Check the actual response when formatting decimals or currency units.

The `params.revenue > 0` guard prevents division by zero. If business logic specifies special handling for categories with zero revenue, return an appropriate value rather than mechanically defaulting to 0.

### 5.3. Using _count to compute average per document

Bucket Script can also combine metrics with the bucket's document count:

```http
GET /sales_pipeline_demo/_search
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
        "field": "category",
        "size": 20
      },
      "aggs": {
        "total_revenue": {
          "sum": {
            "field": "revenue_vnd"
          }
        },
        "average_revenue_per_order": {
          "bucket_script": {
            "buckets_path": {
              "revenue": "total_revenue",
              "orders": "_count"
            },
            "script": "params.orders > 0 ? params.revenue / params.orders : 0.0"
          }
        }
      }
    }
  }
}
```

In the `headphones` bucket, `doc_count` is 2 and `total_revenue` is 7,000,000, so the average revenue per order is 3,500,000.

### 5.4. gap_policy and missing metrics

Pipeline aggregations may encounter buckets without valid input values. `gap_policy` specifies how gaps are handled:

| Value | Meaning |
|---|---|
| `skip` | Skip buckets with missing input values |
| `insert_zeros` | Replace missing values with 0 |

Example:

```json
{
  "bucket_script": {
    "buckets_path": {
      "revenue": "total_revenue",
      "cost": "total_cost"
    },
    "gap_policy": "skip",
    "script": "params.revenue - params.cost"
  }
}
```

Choose `insert_zeros` only when 0 is genuinely meaningful in the business domain. If a metric is missing due to incomplete data, turning it into 0 can distort the report.

## 6. Bucket Selector: filtering buckets with a script

Bucket Selector is a parent pipeline aggregation that executes a script returning a Boolean. Buckets where the script returns `true` are kept; buckets where it returns `false` are removed from the aggregation result.

### 6.1. Keeping only categories with minimum profit

Suppose the report only needs categories with at least 500,000 VND in profit:

```http
GET /sales_pipeline_demo/_search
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
        "field": "category",
        "size": 20
      },
      "aggs": {
        "total_revenue": {
          "sum": {
            "field": "revenue_vnd"
          }
        },
        "total_cost": {
          "sum": {
            "field": "cost_vnd"
          }
        },
        "profit": {
          "bucket_script": {
            "buckets_path": {
              "revenue": "total_revenue",
              "cost": "total_cost"
            },
            "script": "params.revenue - params.cost"
          }
        },
        "profitable_only": {
          "bucket_selector": {
            "buckets_path": {
              "profit": "profit"
            },
            "script": "params.profit >= 500000"
          }
        }
      }
    }
  }
}
```

In the lab data:

- `headphones` has profit 2,200,000: kept.
- `earbuds` has profit 1,400,000: kept.
- `speakers` has profit 300,000: excluded.
- `accessories` has profit 400,000: excluded.
- `wearables` has profit 500,000: kept because it meets the threshold.

### 6.2. Combining multiple conditions

You can filter by both profit and margin at the same time:

```json
{
  "bucket_selector": {
    "buckets_path": {
      "profit": "profit",
      "margin": "margin_percent"
    },
    "script": "params.profit >= 500000 && params.margin >= 15"
  }
}
```

With this condition:

- `headphones`: profit 2,200,000 and margin ~31.43% → kept.
- `earbuds`: profit 1,400,000 and margin ~23.33% → kept.
- `speakers`: profit below 500,000 and margin below 15% → excluded.
- `accessories`: profit below 500,000 despite high margin → excluded.
- `wearables`: profit meets 500,000 but margin below 15% → excluded.

The final result leaves only `headphones` and `earbuds`.

### 6.3. Bucket Selector does not reduce upstream aggregation work

This is a very important performance point:

- Elasticsearch still has to run the parent bucket aggregation.
- Metric aggregations such as `sum` still have to be computed for all buckets.
- Bucket Script must execute to produce the input metrics.
- Bucket Selector only removes buckets from the result after all required values have been computed.

Therefore, Bucket Selector is **not equivalent to a query filter** and is not a way to reduce the number of documents processed. If you want to reduce input documents, put the condition in the `query` or a `filter` aggregation. Use Bucket Selector when the condition depends on the bucket's computed metric results.

### 6.4. Bucket Selector does not filter search hits

Bucket Selector only affects buckets in the aggregation tree. It does not delete documents from the index, change query results, or remove hits from `hits.hits`. If the request has `size` greater than 0, `hits` still reflects the original query, while the aggregation response may contain only a subset of buckets.

### 6.5. gap_policy

Bucket Selector also supports `gap_policy`. With `skip`, buckets with missing inputs are not evaluated by the script in the normal way; with `insert_zeros`, missing values are replaced with 0. Choose according to report semantics and test cases where metrics have no data.

## 7. Bucket Sort: sorting and limiting buckets

Bucket Sort is a parent pipeline aggregation used to sort the buckets of its parent multi-bucket aggregation, and optionally skip a number of leading buckets and limit the number of returned buckets.

### 7.1. Sorting by a metric

Example sorting categories by profit descending:

```http
GET /sales_pipeline_demo/_search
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
        "field": "category",
        "size": 20
      },
      "aggs": {
        "total_revenue": {
          "sum": {
            "field": "revenue_vnd"
          }
        },
        "total_cost": {
          "sum": {
            "field": "cost_vnd"
          }
        },
        "profit": {
          "bucket_script": {
            "buckets_path": {
              "revenue": "total_revenue",
              "cost": "total_cost"
            },
            "script": "params.revenue - params.cost"
          }
        },
        "sort_by_profit": {
          "bucket_sort": {
            "sort": [
              {
                "profit": {
                  "order": "desc"
                }
              },
              {
                "_key": {
                  "order": "asc"
                }
              }
            ]
          }
        }
      }
    }
  }
}
```

Bucket Sort orders by `profit` descending. If two buckets have the same profit, `_key` ascending is used as a tie-breaker for more deterministic ordering.

### 7.2. Using from and size

Bucket Sort can take a slice of the bucket list:

```json
{
  "bucket_sort": {
    "sort": [
      {
        "profit": {
          "order": "desc"
        }
      }
    ],
    "from": 0,
    "size": 2
  }
}
```

- `from: 0`: start from the first bucket.
- `size: 2`: keep at most two buckets after sorting.
- `from: 2, size: 2`: skip the first two buckets and take the next two from the existing set of buckets.

`from` and `size` here control buckets in the aggregation response; they are not the `from`/`size` of search hits.

### 7.3. Sorting by key or document count

Bucket Sort supports special sort criteria:

| Sort path | Meaning |
|---|---|
| `_key` | Bucket key, e.g., category name |
| `_count` | Number of documents in the bucket |
| Child metric name | Value of a metric aggregation or pipeline metric in the bucket |

Example sorting by document count descending:

```json
{
  "bucket_sort": {
    "sort": [
      {
        "_count": {
          "order": "desc"
        }
      }
    ],
    "size": 5
  }
}
```

Sorting by `_count` returns the buckets with the most documents among those provided by the parent. If you need to rank by revenue, profit, or a computed ratio, use the path to that metric.

## 8. Combining all three pipeline aggregations

The final report needs to:

1. Include only paid orders.
2. Group by category.
3. Compute total revenue and cost.
4. Compute profit and margin.
5. Keep categories with profit of at least 500,000 VND and margin of at least 15%.
6. Sort by profit descending and take only the top two categories.

```http
GET /sales_pipeline_demo/_search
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
        "field": "category",
        "size": 20
      },
      "aggs": {
        "total_revenue": {
          "sum": {
            "field": "revenue_vnd"
          }
        },
        "total_cost": {
          "sum": {
            "field": "cost_vnd"
          }
        },
        "profit": {
          "bucket_script": {
            "buckets_path": {
              "revenue": "total_revenue",
              "cost": "total_cost"
            },
            "script": "params.revenue - params.cost"
          }
        },
        "margin_percent": {
          "bucket_script": {
            "buckets_path": {
              "revenue": "total_revenue",
              "profit": "profit"
            },
            "script": "params.revenue > 0 ? 100.0 * params.profit / params.revenue : 0.0",
            "format": "###.##"
          }
        },
        "keep_profitable": {
          "bucket_selector": {
            "buckets_path": {
              "profit": "profit",
              "margin": "margin_percent"
            },
            "script": "params.profit >= 500000 && params.margin >= 15"
          }
        },
        "top_by_profit": {
          "bucket_sort": {
            "sort": [
              {
                "profit": {
                  "order": "desc"
                }
              },
              {
                "_key": {
                  "order": "asc"
                }
              }
            ],
            "from": 0,
            "size": 2
          }
        }
      }
    }
  }
}
```

Expected results from the lab data:

| Rank | Category | Revenue | Cost | Profit | Margin |
|---:|---|---:|---:|---:|---:|
| 1 | headphones | 7.000.000 | 4.800.000 | 2.200.000 | 31,43% |
| 2 | earbuds | 6.000.000 | 4.600.000 | 1.400.000 | 23,33% |

Reading the flow:

- The query excludes cancelled orders before aggregations run.
- `terms` creates category buckets.
- `sum` computes the two base metrics.
- `bucket_script` creates `profit` and `margin_percent`.
- `bucket_selector` retains buckets meeting both thresholds.
- `bucket_sort` sorts the remaining buckets and returns at most two buckets.

Pipeline aggregations are declared as child aggregations of `by_category`, in the same scope as the metrics they reference. Verify the response on your running Elasticsearch version if you change the structure or dependencies between multiple pipeline aggregations.

The pipelines in the example are sibling aggregations under the same parent bucket. Do not nest Bucket Selector as a child of Bucket Script, or Bucket Sort as a child of Bucket Selector; each pipeline must sit inside the appropriate multi-bucket aggregation scope and reference metrics via `buckets_path`.

## 9. Important limitation of Bucket Sort with Terms

Bucket Sort only processes the buckets that the parent multi-bucket aggregation created and returned to the pipeline step. It **cannot recover buckets that the parent already dropped earlier**.

Example:

```json
{
  "terms": {
    "field": "category",
    "size": 20
  },
  "aggs": {
    "top_by_profit": {
      "bucket_sort": {
        "sort": [
          {
            "profit": {
              "order": "desc"
            }
          }
        ],
        "size": 5
      }
    }
  }
}
```

Bucket Sort only sorts at most the 20 buckets returned by the parent Terms aggregation. If the index has 50,000 categories, categories outside those initial 20 buckets cannot appear after Bucket Sort.

### 9.1. Parent terms.size and bucket_sort.size are two different limits

| Parameter | Effect |
|---|---|
| `terms.size` | Limits how many buckets the parent Terms aggregation returns |
| `terms.shard_size` | Adjusts how many candidate buckets are collected from each shard to reduce skew when merging Terms |
| `bucket_sort.from` | Skips leading buckets in the set already returned by the parent |
| `bucket_sort.size` | Limits the final number of buckets in the pipeline response |

If parent `terms.size` is 20 and `bucket_sort.size` is 5, the pipeline can return at most 5 of those 20 buckets.

### 9.2. Do not use Bucket Sort to paginate all buckets

Bucket Sort has `from` and `size`, but that paginates over the set of buckets already returned by the parent. Increasing `from` does not ask the parent Terms aggregation to fetch more buckets beyond its `size` limit.

If you need to iterate through a large set of keys page by page, explore `composite` aggregation and `after_key`. Composite is designed for bucket key pagination; Bucket Sort is meant for sorting/limiting the results of an existing parent bucket set.

### 9.3. Be careful when ranking Terms by a pipeline metric

The parent Terms aggregation selects candidate buckets before Bucket Sort runs. Therefore, Bucket Sort does not guarantee finding the global top categories by profit in high-cardinality data if Terms already dropped a high-profit category that did not make the initial candidate set.

For reliable ranking reports:

- Choose `terms.size` and `shard_size` appropriate for the number of groups and data distribution.
- Test on multi-shard data with skewed distributions.
- If you need to scan all keys, use an appropriate bucket pagination strategy.
- If you need exact global ranking over very high cardinality, consider a dedicated data design or processing pipeline rather than assuming a small Bucket Sort sees all buckets.

## 10. How do Bucket Script, Selector, and Sort differ?

| Pipeline | Input | Output | Drops buckets? | Sorts? |
|---|---|---|---|---|
| Bucket Script | Metric paths and numeric script | New metric in each bucket | No | No |
| Bucket Selector | Metric paths and Boolean script | Keeps or drops buckets | Yes | No |
| Bucket Sort | Parent buckets and sort paths | Sorted/limited list of buckets | Can drop buckets outside slice | Yes |

### 10.1. When to use Bucket Script

Use when you need a derived metric from existing metrics:

- Profit = revenue - cost.
- Conversion rate = conversions / visits.
- Average order value = revenue / order count.
- Ratios between two metrics or formula-based composite scores.

The script must return an appropriate numeric type. If a denominator can be 0 or an input metric can be missing, handle it explicitly.

### 10.2. When to use Bucket Selector

Use when you want to drop buckets based on metric results:

- Keep only categories with revenue above a threshold.
- Keep only regions with enough unique customers.
- Keep only days with conversion rate above target.

If a condition depends only on document fields such as `status` or `tenant`, use a `query` or `filter` before aggregating rather than computing metrics and dropping buckets afterward.

### 10.3. When to use Bucket Sort

Use when you want to:

- Sort buckets by a computed metric.
- Select the top N buckets from the set returned by the parent.
- Take a slice of buckets with `from` and `size`.
- Add a secondary sort by `_key` for deterministic ordering when metrics tie.

## 11. Multi-level nested buckets_path

In multi-level aggregations, pipelines must reference the right scope. Example:

```json
{
  "aggs": {
    "by_region": {
      "terms": {
        "field": "region"
      },
      "aggs": {
        "by_category": {
          "terms": {
            "field": "category"
          },
          "aggs": {
            "total_revenue": {
              "sum": {
                "field": "revenue_vnd"
              }
            },
            "average_revenue": {
              "bucket_script": {
                "buckets_path": {
                  "revenue": "total_revenue",
                  "orders": "_count"
                },
                "script": "params.orders > 0 ? params.revenue / params.orders : 0.0"
              }
            }
          }
        }
      }
    }
  }
}
```

Bucket Script is placed inside `by_category`, so it computes the average for each category bucket within each region. If referencing an aggregation at another bucket level, the path must traverse the bucket levels using `>`.

Do not confuse a metric path with a document field name. `buckets_path` references aggregation names in the aggregation tree, whereas metric aggregations specify which document fields to compute over.

## 12. gap_policy, empty values, and script errors

Pipeline aggregations depend on input metrics. Some buckets may have no data or a metric may not be produced as expected.

### 12.1. Choosing a gap policy

| Situation | `skip` | `insert_zeros` |
|---|---|---|
| No input value | Skips the bucket in the pipeline | Replaces the missing value with 0 |
| Missing metric means "no data" | Usually more appropriate | Can be misleading as 0 |
| No revenue means revenue is 0 | Consider semantics carefully | Can be appropriate |

Do not choose `insert_zeros` just to avoid errors. Zero and missing data are two different states in reporting.

### 12.2. Checking division

```painless
params.denominator > 0
    ? params.numerator / params.denominator
    : 0.0
```

Decide the fallback value based on business requirements. In some reports, skipping buckets without a denominator may be more accurate than returning 0%.

### 12.3. Keeping scripts simple

Bucket Script and Bucket Selector use Painless. Best practices:

- Reference metrics via `params` rather than querying documents again.
- Avoid unnecessary loops and complex script structures.
- Check data types and denominators.
- Keep script sources stable to leverage the script compilation cache.
- Never concatenate untrusted user input directly into script sources.

## 13. Performance and placing conditions in the right layer

Pipeline aggregations are useful, though they add work after buckets and metrics are computed. Place each condition in the appropriate layer:

| Condition | Where to handle |
|---|---|
| Only include paid orders | `query`/filter before aggregation |
| Only include days within a month | Range query or `filter` aggregation |
| Keep only categories with profit > threshold | Bucket Selector |
| Compute profit from revenue and cost | Bucket Script |
| Sort categories by profit | Bucket Sort |
| Limit the number of parent categories created | Parent bucket aggregation, e.g., `terms.size` |

### 13.1. Query filter before aggregation

```http
GET /sales_pipeline_demo/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "paid" } },
        { "term": { "region": "north" } },
        {
          "range": {
            "order_date": {
              "gte": "2026-11-01",
              "lt": "2026-12-01"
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
        "size": 20
      }
    }
  }
}
```

The query filter reduces the document set entering the aggregation. Bucket Selector should only be used for conditions depending on bucket metrics that a query/filter cannot express directly.

### 13.2. Limiting bucket counts

A large `terms.size` can create many buckets and sub-aggregations. If each bucket contains multiple pipeline aggregations, processing cost and response size increase. Make sure to:

- Limit parent bucket sizes according to actual needs.
- Avoid creating unused metrics or pipelines.
- Use query filters to reduce documents before aggregating.
- Avoid nesting many high-cardinality bucket levels.
- Monitor latency, heap, circuit breakers, and response size.

## 14. Common mistakes

**Mistake 1 — Placing Bucket Script outside a multi-bucket aggregation.** Bucket Script requires a parent set of buckets to run over each bucket.

**Mistake 2 — Using a document field name in `buckets_path`.** The path must reference an aggregation name, such as `total_revenue`, not the field `revenue_vnd`.

**Mistake 3 — Confusing Bucket Selector with a query filter.** Selector filters buckets after metrics are computed; query filters reduce input documents.

**Mistake 4 — Thinking Bucket Selector removes search hits.** It only removes buckets from the aggregation response.

**Mistake 5 — Using Bucket Selector to reduce `sum` cost.** All required aggregations have already run before the selector evaluates its condition.

**Mistake 6 — Dividing by zero in Bucket Script.** Check denominators and define behavior for buckets with zero revenue.

**Mistake 7 — Using `insert_zeros` for every gap.** Missing data does not always mean a value of 0.

**Mistake 8 — Using Bucket Sort without increasing parent `terms.size`.** Bucket Sort cannot see buckets already dropped by the parent.

**Mistake 9 — Confusing `bucket_sort.size` with `terms.size`.** One limits pipeline output; the other limits parent buckets returned.

**Mistake 10 — Thinking `bucket_sort.from` paginates all buckets.** It only skips buckets within the existing parent set.

**Mistake 11 — Global ranking over a small Terms candidate set.** Categories not picked by Terms cannot appear in Bucket Sort.

**Mistake 12 — Sorting by a nonexistent metric.** Sort paths must match a metric aggregation inside the bucket and in the right scope.

**Mistake 13 — Using overly complex scripts.** Scripts run on every bucket; many buckets with heavy scripts can raise latency.

**Mistake 14 — Looking only at the final result without checking intermediate metrics.** When results look wrong, run Bucket Script alone and verify `sum` values before adding selector/sort.

## 15. Integration with Java API Client and Spring Data Elasticsearch

The Elasticsearch Java API Client supports pipeline aggregations via corresponding builders. Exact builder names and data types depend on the client version; the REST requests in this lesson are the best way to verify semantics on your cluster.

Example creating a Bucket Script with Java API Client 8.x:

```java
import co.elastic.clients.elasticsearch._types.Script;
import co.elastic.clients.elasticsearch._types.aggregations.Aggregation;
import java.util.Map;

Aggregation profitAggregation = Aggregation.of(a -> a
    .bucketScript(bs -> bs
        .bucketsPath(Map.of(
            "revenue", "total_revenue",
            "cost", "total_cost"
        ))
        .script(Script.of(s -> s.inline(i -> i
            .source("params.revenue - params.cost")
        )))
    )
);
```

This aggregation is placed as a child aggregation of `terms` by category, in the same scope as `total_revenue` and `total_cost`. Similarly, Bucket Selector uses a Boolean script; Bucket Sort takes a list of sort options, `from`, and `size`.

With Spring Data Elasticsearch, you can use `NativeQuery` or native aggregation builders depending on your version. Test the JSON request and aggregation response against an integration cluster, then map the metrics into dedicated report DTOs.

### 15.1. Separating report DTOs from entities

An aggregation response is not a regular domain document. A report DTO might contain:

- category key.
- document count.
- total revenue and total cost.
- profit and margin percent.

Separating DTOs keeps the API decoupled from the full Elasticsearch aggregation response structure and prevents confusing bucket metrics with document fields.

## 16. Debugging pipeline aggregations

When final results do not match expectations, verify layer by layer:

1. Run the query and parent bucket aggregation without any pipelines.
2. Add base metrics like `sum`/`avg` and check `doc_count`.
3. Add Bucket Script and manually verify the math on a few buckets.
4. Add Bucket Selector and check which condition drops each excluded bucket.
5. Add Bucket Sort and verify sort paths and parent size.
6. Test edge cases: missing metrics, zero denominators, and empty buckets.
7. Test across multiple shards and skewed data distributions.

The Profile API can help analyze query/aggregation execution times in a diagnostic environment, though it has overhead. Benchmark normal latency using requests without profiling enabled.

## 17. Practice exercises

### Exercise 1 — Computing profit with Bucket Script

Using the `sales_pipeline_demo` index, group by `category` and compute total revenue and cost. Add a Bucket Script to compute profit.

**Expected result:** profit for `headphones` is 2,200,000 VND and for `earbuds` is 1,400,000 VND.

### Exercise 2 — Computing margin percent

Add the `margin_percent` metric and handle zero revenue. Check display formatting and numeric values.

**Expected result:** distinguish `value` from `value_as_string`, and understand how to guard division.

### Exercise 3 — Filtering buckets by profit

Use Bucket Selector to keep categories with profit of at least 500,000 VND.

**Expected result:** verify `headphones`, `earbuds`, and `wearables` are retained by this threshold.

### Exercise 4 — Filtering by profit and margin

Add a minimum margin condition of 15%. Compare results before and after the selector.

**Expected result:** only `headphones` and `earbuds` remain.

### Exercise 5 — Sorting by profit

Use Bucket Sort to sort by profit descending and take the top two buckets.

**Expected result:** `headphones` comes before `earbuds`.

### Exercise 6 — Testing parent size

Create additional categories, set a small `terms.size`, and increase `bucket_sort.size`. Observe why Bucket Sort cannot return buckets the parent never produced.

**Expected result:** distinguish parent limits from pipeline limits.

### Exercise 7 — Bucket Selector and query filter

Compare filtering `status=paid` in the query versus creating buckets by `status` and then using a selector. Record document counts and cost.

**Expected result:** understand that document conditions belong before aggregation, while selectors are for bucket-level metrics.

### Exercise 8 — Handling gaps

Create buckets with missing or zero input metrics. Test `skip` and `insert_zeros`, and record the effect on scripts and report results.

**Expected result:** choose a gap policy based on data semantics.

### Exercise 9 — Writing a Java service

Create a service returning category, profit, margin, and top 5 buckets by profit. Map the response to a report DTO.

**Expected result:** integrate pipeline aggregations without mixing bucket responses with document entities.

## 18. Self-check questions

1. How do bucket aggregations, metric aggregations, and pipeline aggregations differ?
2. Why do pipeline aggregations run on the results of other aggregations?
3. What type of value does Bucket Script return?
4. What is `buckets_path` used for?
5. When should `_count` be used?
6. What does `>` in `buckets_path` mean?
7. Does `format` in Bucket Script change the numeric value or only format a string?
8. What return type does a Bucket Selector script require?
9. Does Bucket Selector reduce the number of documents processed by the query?
10. Does Bucket Selector remove search hits?
11. What special paths can Bucket Sort sort by?
12. Which part of the response do `from` and `size` in Bucket Sort affect?
13. Why does `terms.size` limit the reach of Bucket Sort?
14. What role does `terms.shard_size` play?
15. Why is Bucket Sort not a solution for paginating all buckets?
16. When should Composite aggregation be used?
17. What is the difference between a query filter and Bucket Selector?
18. How do `skip` and `insert_zeros` differ?
19. What should be checked when a script contains division?
20. In what order should pipeline aggregations be debugged?

## 19. Takeaways

Bucket Script **computes a new metric** from the metrics in each bucket. Bucket Selector **keeps or removes buckets** based on a Boolean condition. Bucket Sort **sorts and limits buckets** provided by the parent aggregation. All three are pipeline aggregations that operate on aggregation results and do not replace queries/filters for reducing input documents.

When combining them, compute base metrics first, reference them accurately via `buckets_path`, handle gaps and division explicitly, and only then filter and sort. In particular, Bucket Sort cannot see buckets that a parent Terms aggregation already dropped due to `size` or candidate selection. Choose an appropriate parent bucket size, benchmark on multi-shard data, and use Composite when you need to paginate through bucket keys.
