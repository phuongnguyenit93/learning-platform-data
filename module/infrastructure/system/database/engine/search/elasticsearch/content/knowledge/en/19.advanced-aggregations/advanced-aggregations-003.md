# Pipeline Aggregation: derivative, cumulative_sum, and moving_fn

## Lesson objectives

In the **Advanced Aggregations** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, metric aggregations such as `sum`, `avg`, and `value_count` describe data within each document set. When analyzing time series, we often need to go further: the change between two periods, the cumulative total up to the current point, or a smoothed trend over a recent window.

**Pipeline aggregations** address this group of problems by reading the results of other aggregations and performing calculations across the buckets that have already been created.

After this lesson, you will be able to:

1. Explain that pipeline aggregations operate on aggregation results and distinguish them from metric aggregations that read documents directly.
2. Understand the scope of parent pipeline aggregations and how to place them inside a multi-bucket aggregation.
3. Use `buckets_path` to reference input metrics or pipelines by their exact aggregation names.
4. Use `derivative` to calculate the change between consecutive buckets and normalize by a time unit.
5. Use `cumulative_sum` to compute a running total across buckets.
6. Use `moving_fn` with Painless `MovingFunctions` to calculate moving averages, max/min, or appropriate window functions.
7. Handle empty buckets, missing values, `gap_policy`, `min_doc_count`, and `extended_bounds`.
8. Combine pipeline aggregations with `date_histogram`, `terms`, and query filters.
9. Interpret results accurately, verify against a reference dataset, and integrate with Java/Spring Data Elasticsearch.

The examples use the Elasticsearch REST API in Kibana Dev Tools. Pipeline aggregations are computed from the aggregation results within the request; they do not write new values back into documents. Script syntax, parameters, and responses should be verified on your actual cluster version.

## 1. What problem do pipeline aggregations solve?

### 1.1. Metric aggregations compute over documents

Suppose an index stores orders with `amount` and `created_at` fields. You can calculate daily total revenue using `sum` inside `date_histogram`:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "created_at",
        "fixed_interval": "1d"
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

The result contains one bucket per day and one `daily_sales` value. This is a metric aggregation: it reads values from the documents belonging to the bucket and computes their sum.

### 1.2. When you need to compute over bucket results

From the daily revenue series, the business might ask:

- How much did today's revenue increase or decrease compared to yesterday?
- What is the cumulative revenue from the start of the period up to the current day?
- What is the average revenue over the most recent three days?
- Is the growth trend steady or just a sudden spike?

These calculations need to read the `daily_sales` results across different buckets. Pipeline aggregations do exactly that:

- `derivative` calculates the difference between the current bucket and the previous bucket.
- `cumulative_sum` accumulates values across the bucket sequence.
- `moving_fn` applies a function over a sliding window of adjacent buckets.

### 1.3. Computation flow

```mermaid
flowchart TD
    A["Documents in index"] --> B["Query filter"]
    B --> C["Date histogram / Terms buckets"]
    C --> D["Metric aggregation: sum, avg, count"]
    D --> E["Pipeline aggregation"]
    E --> F["Derivative: difference"]
    E --> G["Cumulative sum: running total"]
    E --> H["Moving function: sliding window"]
    F --> I["Aggregation response"]
    G --> I
    H --> I
```

Pipeline aggregations run after the input metric and bucket aggregations have produced their results. Therefore, they depend on the declared bucket structure and metric names.

### 1.4. Pipeline aggregations do not re-read raw documents

A pipeline aggregation does not replace `sum`, `avg`, or `date_histogram`. It consumes their output.

For example:

- `sum(amount)` computes revenue within a single day.
- `derivative(daily_sales)` takes the daily revenue series and computes the difference.
- `cumulative_sum(daily_sales)` takes the daily revenue series and accumulates it.

Without a suitable input metric or bucket aggregation, a pipeline aggregation has no data to compute over.

## 2. Structure and scope of pipeline aggregations

### 2.1. Parent pipeline aggregations

The three aggregations in this lesson are parent pipeline aggregations. They are declared inside a multi-bucket aggregation, where each bucket holds the source metric and the corresponding pipeline result.

Example structure:

```json
{
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "created_at",
        "fixed_interval": "1d"
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        },
        "daily_change": {
          "derivative": {
            "buckets_path": "daily_sales"
          }
        },
        "running_sales": {
          "cumulative_sum": {
            "buckets_path": "daily_sales"
          }
        },
        "moving_average": {
          "moving_fn": {
            "buckets_path": "daily_sales",
            "window": 3,
            "script": "MovingFunctions.unweightedAvg(values)"
          }
        }
      }
    }
  }
}
```

`sales_by_day` creates multiple buckets. Within each bucket:

- `daily_sales` computes the input metric.
- `daily_change` reads that metric and the immediately preceding bucket.
- `running_sales` adds the current value to the preceding buckets.
- `moving_average` takes a window of buckets and applies a function.

### 2.2. Difference from sibling pipeline aggregations

Elasticsearch has several categories of pipeline aggregations. Parent pipeline aggregations such as `derivative`, `cumulative_sum`, and `moving_fn` produce a value for each bucket of their parent multi-bucket aggregation.

Sibling pipeline aggregations operate across the child buckets of a sibling aggregation and typically return a single aggregated result at the sibling level. For instance, `stats_bucket` calculates statistics across metrics of multiple buckets.

In this lesson, we focus on parent pipelines because we want a new value attached to each day or time interval.

### 2.3. Why can't they be placed at the top level?

`derivative`, `cumulative_sum`, and `moving_fn` require a series of buckets to compute over. They must be placed inside a parent aggregation that produces buckets, such as `date_histogram`, `histogram`, or `terms`.

A request containing only:

```json
{
  "aggs": {
    "daily_change": {
      "derivative": {
        "buckets_path": "daily_sales"
      }
    }
  }
}
```

lacks a valid multi-bucket parent and is not a valid structure for these parent pipeline aggregations.

## 3. buckets_path — referencing input data

### 3.1. Pointing to a metric in the same bucket

`buckets_path` is the path to the aggregation the pipeline needs to read. In this example:

```json
{
  "aggs": {
    "daily_sales": {
      "sum": {
        "field": "amount"
      }
    },
    "daily_change": {
      "derivative": {
        "buckets_path": "daily_sales"
      }
    }
  }
}
```

`daily_sales` is the aggregation name, not the field name in the mapping. The pipeline reads the output of the `daily_sales` metric in each bucket.

### 3.2. Pointing to nested metrics

If a metric is inside a child bucket aggregation, use `>` to traverse aggregation levels:

```json
{
  "aggs": {
    "by_service": {
      "terms": {
        "field": "service"
      },
      "aggs": {
        "daily": {
          "date_histogram": {
            "field": "@timestamp",
            "fixed_interval": "1d"
          },
          "aggs": {
            "latency_avg": {
              "avg": {
                "field": "latency_ms"
              }
            },
            "latency_change": {
              "derivative": {
                "buckets_path": "latency_avg"
              }
            }
          }
        }
      }
    }
  }
}
```

Here `latency_change` is inside `daily`, so the path only needs to be `latency_avg`. If the pipeline were placed at another level, the path would need to traverse the bucket aggregation names, such as `daily>latency_avg`.

### 3.3. Multi-value metrics

Some metric aggregations return multiple values, such as `stats` returning `avg`, `min`, `max`, and `sum`. When a specific value is needed, append the property name after a dot:

```json
{
  "buckets_path": "latency_stats.avg"
}
```

Do not point to a multi-value metric without selecting a component value if the pipeline expects a single numeric input.

### 3.4. Special paths

Some pipeline aggregations support special paths such as `_count` to reference the bucket's document count. For example, you can compute the derivative of the daily order count:

```json
{
  "orders_change": {
    "derivative": {
      "buckets_path": "_count"
    }
  }
}
```

`_count` is the number of documents in the bucket, not the sum of a numeric field. If you need revenue, use a `sum` metric on `amount`.

## 4. Derivative Aggregation

### 4.1. What is derivative?

`derivative` calculates the difference between the current bucket's value and the immediately preceding bucket's value:

```text
current derivative = current metric - previous metric
```

For daily revenue:

| Day | Revenue | Derivative |
|---|---:|---:|
| Day 1 | 100 | null |
| Day 2 | 150 | +50 |
| Day 3 | 120 | -30 |
| Day 4 | 180 | +60 |

The first bucket has no preceding bucket to compare against, so its derivative is typically `null`. A positive value indicates an increase, negative indicates a decrease, and 0 indicates no change.

Derivative is an absolute difference, not percentage growth. Computing percentage change requires an additional calculation, usually via another pipeline or an appropriate script.

### 4.2. Basic syntax

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "created_at",
        "fixed_interval": "1d",
        "min_doc_count": 0
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        },
        "daily_change": {
          "derivative": {
            "buckets_path": "daily_sales"
          }
        }
      }
    }
  }
}
```

`daily_change.value` in each bucket is the difference between that bucket's `daily_sales` and the previous bucket's `daily_sales`.

### 4.3. Normalizing by time unit

If buckets have a fixed time interval, you can specify `unit` to normalize the derivative to a given time unit:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "created_at",
        "fixed_interval": "1d"
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        },
        "sales_per_day": {
          "derivative": {
            "buckets_path": "daily_sales",
            "unit": "1d"
          }
        }
      }
    }
  }
}
```

When `unit` is used, the response may contain both `value` and `normalized_value`. `value` is the raw metric difference between two buckets; `normalized_value` is the value adjusted to the requested time unit.

For example, if two buckets are one day apart, a difference of 50 units corresponds to 50 units/day. If spacing between buckets varies, normalization allows comparing rates of change on the same unit scale.

For time series, choose meaningful intervals and units. Do not rely on `unit` to turn irregular buckets into clean data if timestamps or bucket boundaries do not accurately reflect the measurement period.

### 4.4. Derivative on order counts

You can use `_count` instead of a `sum` metric:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "orders_by_day": {
      "date_histogram": {
        "field": "created_at",
        "fixed_interval": "1d",
        "min_doc_count": 0
      },
      "aggs": {
        "order_count_change": {
          "derivative": {
            "buckets_path": "_count"
          }
        }
      }
    }
  }
}
```

If yesterday had 20 orders and today has 27 orders, the derivative is +7 orders. If today drops to 15 orders, the derivative is -5 orders.

### 4.5. Derivative is not percentage growth

When revenue goes from 100 to 150:

- Derivative is +50.
- Relative growth is 50%.

When revenue goes from 1,000 to 1,050:

- Derivative is also +50.
- Relative growth is only 5%.

If a dashboard needs percentage growth, never label `derivative` as `growth_rate`. Compute the ratio with an extra operation and handle the case where the previous value is 0.

### 4.6. First bucket and gaps

The first bucket has no prior value, so its derivative is `null`. If an intermediate bucket's metric is missing, behavior depends on `gap_policy` and the input metric. Section 8 explains how to generate empty buckets and handle missing values.

## 5. Cumulative Sum Aggregation

### 5.1. What is cumulative sum?

`cumulative_sum` computes a running total across the bucket sequence:

```text
current running_total
    = previous running_total + current metric
```

Example:

| Day | Daily revenue | Cumulative revenue |
|---|---:|---:|
| Day 1 | 100 | 100 |
| Day 2 | 150 | 250 |
| Day 3 | 120 | 370 |
| Day 4 | 180 | 550 |

The source metric is revenue in each bucket; `cumulative_sum` accumulates it across buckets.

### 5.2. Syntax

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "created_at",
        "fixed_interval": "1d",
        "min_doc_count": 0
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        },
        "running_sales": {
          "cumulative_sum": {
            "buckets_path": "daily_sales"
          }
        }
      }
    }
  }
}
```

Each bucket returns `running_sales.value`. The first bucket starts with its own metric value; subsequent buckets add their current metric value.

### 5.3. Bucket ordering determines meaning

`cumulative_sum` runs in the bucket order provided by the parent aggregation. For time-based reports, use `date_histogram` in ascending chronological order so the cumulative value progresses from past to present.

If buckets are sorted by another metric, the running total still adds in the current bucket order, though it may no longer carry chronological meaning. Confirm the sort order before interpreting results.

### 5.4. Cumulative sum is not a period-wide total

A top-level `sum` returns a single total across all documents in query scope. `cumulative_sum` returns a series of running totals bucket by bucket.

Use:
- `sum` if you only need total revenue for the entire period.
- `cumulative_sum` if you need a cumulative revenue curve by day/month.
- `derivative` if you need period-over-period differences.

### 5.5. Cumulative sum with document-free buckets

If `date_histogram` generates empty buckets and the `sum` metric returns 0 for them, the running total stays flat across days without revenue.

For example, if Day 1 revenue is 100, Day 2 is 0, and Day 3 is 50, cumulative values are 100, 100, and 150 respectively.

This makes sense when no documents means no transactions. For other metrics like `avg`, an empty bucket may have no value; choose `gap_policy` according to business semantics.

## 6. Moving Function Aggregation

### 6.1. What is moving function?

A moving function applies a function over a window of neighboring buckets. As the window slides across the bucket series, the result is recomputed at each position.

Common applications:

- Moving average to smooth revenue fluctuations.
- Moving max to observe peaks over recent periods.
- Moving min to observe troughs.
- Moving sum to compute rolling totals over a window.
- Custom functions to produce business-specific indicators.

`moving_fn` uses a Painless script and can invoke built-in helpers on `MovingFunctions`.

### 6.2. Basic syntax

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "created_at",
        "fixed_interval": "1d",
        "min_doc_count": 0
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        },
        "moving_average_3d": {
          "moving_fn": {
            "buckets_path": "daily_sales",
            "window": 3,
            "script": "MovingFunctions.unweightedAvg(values)"
          }
        }
      }
    }
  }
}
```

- `buckets_path`: metric fed into the window.
- `window`: number of buckets in the window.
- `script`: Painless script computing a result from the `values` array.
- `MovingFunctions.unweightedAvg(values)`: unweighted arithmetic mean of the values in the window.

With a daily `date_histogram`, `window: 3` represents three daily buckets, not three hours or a duration automatically inferred from timestamps.

### 6.3. The sliding window is aligned to the current bucket

By default, the moving window is aligned to the current bucket and looks backward at preceding buckets. With `window: 3`, the result on the current day uses up to three buckets: the current day and the two preceding buckets.

Example sequence:

```text
100, 150, 0, 120, 180, 160, 220
```

Once the window has a full three buckets:
- Position 3: (100 + 150 + 0) / 3 = 83.33.
- Position 4: (150 + 0 + 120) / 3 = 90.
- Position 5: (0 + 120 + 180) / 3 = 100.
- Position 6: (120 + 180 + 160) / 3 = 153.33.
- Position 7: (180 + 160 + 220) / 3 = 186.67.

At the start of the series, there are not yet three buckets to fill the window. Specific behavior for initial partial buckets should be verified on your cluster version; do not hard-code assumptions about partial windows without verifying the actual response.

### 6.4. Common MovingFunctions helpers

Example moving average:

```json
{
  "moving_fn": {
    "buckets_path": "daily_sales",
    "window": 7,
    "script": "MovingFunctions.unweightedAvg(values)"
  }
}
```

Example maximum value in the window:

```json
{
  "moving_fn": {
    "buckets_path": "daily_sales",
    "window": 7,
    "script": "MovingFunctions.max(values)"
  }
}
```

Example sum over the window:

```json
{
  "moving_fn": {
    "buckets_path": "daily_sales",
    "window": 7,
    "script": "MovingFunctions.sum(values)"
  }
}
```

Function names and parameters can depend on Elasticsearch version. Check the `MovingFunctions` API for your target version before using a specific helper in production.

### 6.5. Moving average is not cumulative average

Two easily confused concepts:

- **Moving average:** uses only a recent finite window, such as three days.
- **Cumulative average:** averages from the start of the series up to the current bucket.

`moving_fn` with `window: 3` drops older buckets from the window as time advances. `cumulative_sum` never drops old values; it retains the accumulated total from the beginning of the series.

### 6.6. Moving function and unevenly spaced data

`window` counts buckets, not milliseconds. If a `date_histogram` uses `calendar_interval: 1M`, `window: 3` spans three monthly buckets. If buckets have irregular spans or missing intervals, understand how buckets are constructed before interpreting results.

For time series, choose an appropriate histogram interval and generate empty buckets when business logic requires a continuous series.

## 7. Combining all three pipeline aggregations in one request

### 7.1. Complete daily example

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
    "sales_by_day": {
      "date_histogram": {
        "field": "created_at",
        "fixed_interval": "1d",
        "min_doc_count": 0,
        "order": {
          "_key": "asc"
        }
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        },
        "daily_change": {
          "derivative": {
            "buckets_path": "daily_sales",
            "unit": "1d"
          }
        },
        "running_sales": {
          "cumulative_sum": {
            "buckets_path": "daily_sales"
          }
        },
        "moving_average_7d": {
          "moving_fn": {
            "buckets_path": "daily_sales",
            "window": 7,
            "script": "MovingFunctions.unweightedAvg(values)"
          }
        }
      }
    }
  }
}
```

This request:
1. Considers only `paid` orders.
2. Groups revenue by day.
3. Computes revenue for each day.
4. Computes day-over-day change.
5. Computes cumulative revenue.
6. Computes a moving average over up to seven recent buckets.

`size: 0` only hides the hits list in the response; it does not stop aggregations from running over the documents selected by the query.

### 7.2. Nesting pipelines inside Terms buckets

To compute separate series per service:

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "by_service": {
      "terms": {
        "field": "service",
        "size": 10
      },
      "aggs": {
        "sales_by_day": {
          "date_histogram": {
            "field": "created_at",
            "fixed_interval": "1d",
            "min_doc_count": 0
          },
          "aggs": {
            "daily_sales": {
              "sum": {
                "field": "amount"
              }
            },
            "daily_change": {
              "derivative": {
                "buckets_path": "daily_sales"
              }
            },
            "running_sales": {
              "cumulative_sum": {
                "buckets_path": "daily_sales"
              }
            },
            "moving_avg": {
              "moving_fn": {
                "buckets_path": "daily_sales",
                "window": 3,
                "script": "MovingFunctions.unweightedAvg(values)"
              }
            }
          }
        }
      }
    }
  }
}
```

Each service gets its own time bucket series and pipeline outputs. Note that `terms` only creates buckets for the terms returned according to `size`/`order`; if a service falls outside the selected buckets, it has no results in the response.

### 7.3. Query filters limit pipeline scope

Aggregations run on the document set after the query is applied. For example, filtering to the `prod` environment:

```json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "environment": "prod" } },
        { "term": { "status": "paid" } }
      ]
    }
  }
}
```

Pipelines do not automatically know what constitutes production, staging, or valid orders. Apply the right filters before constructing buckets.

### 7.4. Distinguishing query filters from pipeline output

- Query filters determine which documents participate in aggregations.
- Bucket aggregations divide the documents into groups.
- Metric aggregations calculate metrics within each group.
- Pipeline aggregations transform the series of computed metrics.

Do not use `derivative` or moving averages as document filter conditions. They operate on bucket responses, not as per-document queries.

## 8. Empty buckets, gap_policy, and extended_bounds

### 8.1. Why do empty buckets matter?

A time series may have days with no documents. If `date_histogram` only creates buckets for days with data, the returned series skips missing days.

Example data:

```text
Day 1: 100
Day 2: 150
Day 4: 120
```

Without generating a bucket for Day 3, the derivative between Day 2 and Day 4 is computed across two adjacent buckets in the response. It does not automatically realize a calendar day was skipped.

If you need a continuous daily series, use `min_doc_count: 0` and `extended_bounds`.

### 8.2. Generating empty buckets with min_doc_count and extended_bounds

```http
GET /orders/_search
{
  "size": 0,
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "created_at",
        "fixed_interval": "1d",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-01",
          "max": "2026-11-07"
        }
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        },
        "running_sales": {
          "cumulative_sum": {
            "buckets_path": "daily_sales"
          }
        }
      }
    }
  }
}
```

`min_doc_count: 0` allows creating empty buckets between populated buckets. `extended_bounds` extends the bucket range to the specified start/end dates, even if no documents exist at the boundaries.

`extended_bounds` is not a query filter. It does not change which documents are matched; it controls the range of buckets generated.

### 8.3. Gap Policy

A pipeline aggregation can encounter missing metric values in a bucket. `gap_policy` specifies how to handle them:

| Value | Meaning |
|---|---|
| `skip` | Skip missing values during pipeline computation |
| `insert_zeros` | Replace missing values with 0 |

Example:

```json
{
  "moving_avg": {
    "moving_fn": {
      "buckets_path": "average_latency",
      "window": 3,
      "script": "MovingFunctions.unweightedAvg(values)",
      "gap_policy": "skip"
    }
  }
}
```

If a bucket has no `average_latency` value, `skip` omits that missing value from the function. With `insert_zeros`, the missing bucket is treated as 0, altering the average or derivative.

Choose the policy based on metric semantics:
- Zero revenue on a day with no transactions can validly be 0 if empty buckets are generated.
- Latency on a day with no requests usually means "no observation," not 0 ms latency.
- Order count on a day with no documents can be 0 if the dataset is complete.

### 8.4. Empty bucket vs. missing metric

This is an important distinction:

- `min_doc_count: 0` creates empty time buckets.
- A `sum` metric on an empty bucket typically evaluates to 0.
- An `avg` metric on a bucket with no values typically has no numeric result.
- `gap_policy` handles missing values received by the pipeline; it does not generate missing calendar days on its own.

If `sum` on an empty bucket is already 0, `gap_policy: skip` does not treat it as missing. It remains a valid 0 in the series.

### 8.5. Calendar interval and fixed interval

`fixed_interval` uses fixed durations such as `1h` or `1d`. `calendar_interval` uses calendar units such as day/month and is subject to calendar rules, time zones, and daylight saving time.

When computing time derivatives, verify the actual bucket spacing and normalization unit. When using moving windows, remember `window` counts buckets, not absolute days if calendar buckets vary in length.

## 9. Practice: analyzing daily revenue

The lab uses Kibana Dev Tools Console with a dedicated index `es-lab-pipeline-003`. Check before creating:

```http
HEAD /es-lab-pipeline-003
```

If the index already exists, pick a different unused name and replace it consistently in all requests. Do not delete or overwrite indices holding other data.

### 9.1. Create mapping

```http
PUT /es-lab-pipeline-003
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "service": {
        "type": "keyword"
      },
      "environment": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "amount": {
        "type": "double"
      },
      "latency_ms": {
        "type": "long"
      },
      "@timestamp": {
        "type": "date"
      }
    }
  }
}
```

Fields:
- `service`: service group.
- `environment`: environment.
- `status`: event status.
- `amount`: revenue / transaction value.
- `latency_ms`: latency to illustrate an average metric with missing buckets.
- `@timestamp`: transaction timestamp.

Verify mapping:

```http
GET /es-lab-pipeline-003/_mapping
```

### 9.2. Index reference data

`catalog` has no transactions on day 3. `search` has no transactions on day 4. A single day can have multiple transactions, so `sum` must sum all documents in that day.

```http
POST /es-lab-pipeline-003/_bulk
{"index":{"_id":"c01"}}
{"service":"catalog","environment":"prod","status":"paid","amount":100,"latency_ms":100,"@timestamp":"2026-11-01T10:00:00Z"}
{"index":{"_id":"c02"}}
{"service":"catalog","environment":"prod","status":"paid","amount":100,"latency_ms":120,"@timestamp":"2026-11-02T10:00:00Z"}
{"index":{"_id":"c03"}}
{"service":"catalog","environment":"prod","status":"paid","amount":50,"latency_ms":80,"@timestamp":"2026-11-02T15:00:00Z"}
{"index":{"_id":"c04"}}
{"service":"catalog","environment":"prod","status":"paid","amount":120,"latency_ms":140,"@timestamp":"2026-11-04T10:00:00Z"}
{"index":{"_id":"c05"}}
{"service":"catalog","environment":"prod","status":"paid","amount":180,"latency_ms":180,"@timestamp":"2026-11-05T10:00:00Z"}
{"index":{"_id":"c06"}}
{"service":"catalog","environment":"prod","status":"paid","amount":160,"latency_ms":160,"@timestamp":"2026-11-06T10:00:00Z"}
{"index":{"_id":"c07"}}
{"service":"catalog","environment":"prod","status":"paid","amount":220,"latency_ms":220,"@timestamp":"2026-11-07T10:00:00Z"}
{"index":{"_id":"s01"}}
{"service":"search","environment":"prod","status":"paid","amount":80,"latency_ms":80,"@timestamp":"2026-11-01T10:00:00Z"}
{"index":{"_id":"s02"}}
{"service":"search","environment":"prod","status":"paid","amount":90,"latency_ms":90,"@timestamp":"2026-11-02T10:00:00Z"}
{"index":{"_id":"s03"}}
{"service":"search","environment":"prod","status":"paid","amount":110,"latency_ms":110,"@timestamp":"2026-11-03T10:00:00Z"}
{"index":{"_id":"s04"}}
{"service":"search","environment":"prod","status":"paid","amount":130,"latency_ms":130,"@timestamp":"2026-11-05T10:00:00Z"}
{"index":{"_id":"s05"}}
{"service":"search","environment":"prod","status":"paid","amount":150,"latency_ms":150,"@timestamp":"2026-11-06T10:00:00Z"}
{"index":{"_id":"s06"}}
{"service":"search","environment":"prod","status":"paid","amount":140,"latency_ms":140,"@timestamp":"2026-11-07T10:00:00Z"}

```

The Bulk API accepts NDJSON: each action line is paired with a document line and the payload ends with a trailing newline. Verify `errors: false` along with each `items[].index`; HTTP 200 does not guarantee all items succeeded.

Refresh and count:

```http
POST /es-lab-pipeline-003/_refresh
GET /es-lab-pipeline-003/_count
```

Expected `count: 13`, with 7 documents for `catalog` and 6 documents for `search`. If count differs from 13, resolve ingest errors before running pipeline queries.

### 9.3. T01 — Derivative, cumulative sum, and moving average for catalog

```http
POST /es-lab-pipeline-003/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "service": "catalog" } },
        { "term": { "environment": "prod" } },
        { "term": { "status": "paid" } }
      ]
    }
  },
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "1d",
        "time_zone": "UTC",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-01",
          "max": "2026-11-07"
        },
        "order": {
          "_key": "asc"
        }
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        },
        "daily_change": {
          "derivative": {
            "buckets_path": "daily_sales",
            "unit": "1d"
          }
        },
        "running_sales": {
          "cumulative_sum": {
            "buckets_path": "daily_sales"
          }
        },
        "moving_average_3d": {
          "moving_fn": {
            "buckets_path": "daily_sales",
            "window": 3,
            "script": "MovingFunctions.unweightedAvg(values)"
          }
        }
      }
    }
  }
}
```

Expected daily sales, derivative, and cumulative sum:

| Day | Daily sales | Derivative | Cumulative sum |
|---|---:|---:|---:|
| 2026-11-01 | 100 | null | 100 |
| 2026-11-02 | 150 | +50 | 250 |
| 2026-11-03 | 0 | -150 | 250 |
| 2026-11-04 | 120 | +120 | 370 |
| 2026-11-05 | 180 | +60 | 550 |
| 2026-11-06 | 160 | -20 | 710 |
| 2026-11-07 | 220 | +60 | 930 |

Day 3 has no documents. Thanks to `min_doc_count: 0`, the Day 3 bucket still appears; `sum` on the empty bucket is 0. Consequently, Day 3's derivative is 0 - 150 = -150; Day 4 is 120 - 0 = +120.

Three-bucket moving average once the window is full:

| Window end date | Three values | Moving average |
|---|---|---:|
| 2026-11-03 | 100, 150, 0 | 83.33 |
| 2026-11-04 | 150, 0, 120 | 90 |
| 2026-11-05 | 0, 120, 180 | 100 |
| 2026-11-06 | 120, 180, 160 | 153.33 |
| 2026-11-07 | 180, 160, 220 | 186.67 |

Early positions in the series may be computed using fewer buckets than the window size; focus verification on full three-bucket windows to check the formula clearly.

### 9.4. T02 — Separate pipeline for search service

```http
POST /es-lab-pipeline-003/_search
{
  "size": 0,
  "query": {
    "term": {
      "service": "search"
    }
  },
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "1d",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-01",
          "max": "2026-11-07"
        }
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        },
        "daily_change": {
          "derivative": {
            "buckets_path": "daily_sales"
          }
        },
        "running_sales": {
          "cumulative_sum": {
            "buckets_path": "daily_sales"
          }
        },
        "moving_average_3d": {
          "moving_fn": {
            "buckets_path": "daily_sales",
            "window": 3,
            "script": "MovingFunctions.unweightedAvg(values)"
          }
        }
      }
    }
  }
}
```

Expected metric series:

| Day | Daily sales | Derivative | Cumulative sum |
|---|---:|---:|---:|
| 2026-11-01 | 80 | null | 80 |
| 2026-11-02 | 90 | +10 | 170 |
| 2026-11-03 | 110 | +20 | 280 |
| 2026-11-04 | 0 | -110 | 280 |
| 2026-11-05 | 130 | +130 | 410 |
| 2026-11-06 | 150 | +20 | 560 |
| 2026-11-07 | 140 | -10 | 700 |

Day 4 is an empty bucket generated by the histogram. Three-bucket moving average for full windows:

| Window end date | Three values | Moving average |
|---|---|---:|
| 2026-11-03 | 80, 90, 110 | 93.33 |
| 2026-11-04 | 90, 110, 0 | 66.67 |
| 2026-11-05 | 110, 0, 130 | 80 |
| 2026-11-06 | 0, 130, 150 | 93.33 |
| 2026-11-07 | 130, 150, 140 | 140 |

### 9.5. T03 — Pipelines nested in Terms by service

The following request computes the revenue series for each service in a single search request:

```http
POST /es-lab-pipeline-003/_search
{
  "size": 0,
  "query": {
    "term": {
      "environment": "prod"
    }
  },
  "aggs": {
    "by_service": {
      "terms": {
        "field": "service",
        "size": 10
      },
      "aggs": {
        "sales_by_day": {
          "date_histogram": {
            "field": "@timestamp",
            "fixed_interval": "1d",
            "min_doc_count": 0,
            "extended_bounds": {
              "min": "2026-11-01",
              "max": "2026-11-07"
            }
          },
          "aggs": {
            "daily_sales": {
              "sum": {
                "field": "amount"
              }
            },
            "daily_change": {
              "derivative": {
                "buckets_path": "daily_sales"
              }
            },
            "running_sales": {
              "cumulative_sum": {
                "buckets_path": "daily_sales"
              }
            }
          }
        }
      }
    }
  }
}
```

Expect two service buckets: `catalog` and `search`. Each bucket has seven daily buckets and independent pipeline outputs. End-of-period cumulative revenues are 930 and 700, respectively.

### 9.6. T04 — Moving function on average latency and gap policy

Zero revenue on a day with no transactions can validly mean 0. Latency on a day with no requests should not be interpreted as 0 ms. With the `avg` metric, a day with no documents may have no numeric value for `moving_fn` to process.

```http
POST /es-lab-pipeline-003/_search
{
  "size": 0,
  "query": {
    "term": {
      "service": "search"
    }
  },
  "aggs": {
    "latency_by_day": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "1d",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-01",
          "max": "2026-11-07"
        }
      },
      "aggs": {
        "average_latency": {
          "avg": {
            "field": "latency_ms"
          }
        },
        "moving_latency_skip": {
          "moving_fn": {
            "buckets_path": "average_latency",
            "window": 3,
            "script": "MovingFunctions.unweightedAvg(values)",
            "gap_policy": "skip"
          }
        },
        "moving_latency_zero": {
          "moving_fn": {
            "buckets_path": "average_latency",
            "window": 3,
            "script": "MovingFunctions.unweightedAvg(values)",
            "gap_policy": "insert_zeros"
          }
        }
      }
    }
  }
}
```

Compare both results on Day 4:
- `skip` ignores the missing `average_latency` value when computing the window.
- `insert_zeros` treats the missing value as 0 and pulls the average down.

For days without requests, `skip` accurately reflects "no observation." Do not use `insert_zeros` if 0 ms is not a valid measurement in your domain.

### 9.7. T05 — Derivative normalized per day

```http
POST /es-lab-pipeline-003/_search
{
  "size": 0,
  "query": {
    "term": {
      "service": "catalog"
    }
  },
  "aggs": {
    "sales_by_day": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "1d",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-01",
          "max": "2026-11-07"
        }
      },
      "aggs": {
        "daily_sales": {
          "sum": {
            "field": "amount"
          }
        },
        "change_per_day": {
          "derivative": {
            "buckets_path": "daily_sales",
            "unit": "1d"
          }
        }
      }
    }
  }
}
```

With a 1-day interval, the daily normalized derivative has the same numerical magnitude as the bucket difference in this fixture. Inspect each bucket's response to distinguish `value` from `normalized_value` when `unit` is specified.

### 9.8. T06 — Pipelines on document counts

You can track daily changes in document counts:

```http
POST /es-lab-pipeline-003/_search
{
  "size": 0,
  "query": {
    "term": {
      "service": "catalog"
    }
  },
  "aggs": {
    "orders_by_day": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "1d",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-01",
          "max": "2026-11-07"
        }
      },
      "aggs": {
        "order_count_change": {
          "derivative": {
            "buckets_path": "_count"
          }
        },
        "running_order_count": {
          "cumulative_sum": {
            "buckets_path": "_count"
          }
        }
      }
    }
  }
}
```

For `catalog`, daily order counts are 1, 2, 0, 1, 1, 1, 1. Running total at the end of Day 7 is 7. Derivatives are null, +1, -2, +1, 0, 0, 0.

### 9.9. Verification summary table

| Test | Objective | Result to verify |
|---|---|---|
| T01 | Catalog sales pipeline | Daily sales, derivative, cumulative, and moving average match the table |
| T02 | Search sales pipeline | Day 4 has a 0 bucket; end-of-period cumulative is 700 |
| T03 | Terms + date histogram | Two services, each with seven daily buckets |
| T04 | Gap policy with avg latency | `skip` and `insert_zeros` yield different results on the missing day |
| T05 | Derivative unit | Response includes difference and daily normalized value |
| T06 | Pipelines on `_count` | `catalog` has 7 documents; final running count is 7 |

Verify bucket counts, date keys, input metrics, and pipeline outputs together. Checking only the final cumulative value can hide a missing day or missing empty bucket.

## 10. Interpreting results in dashboards

### 10.1. Positive and negative derivatives

A positive derivative means the metric rose compared to the previous bucket; negative means it fell. It does not explain the cause.

If revenue drops, inspect order count, average order value, traffic, campaigns, and ingest quality. Never conclude business decline from a single day's derivative alone.

### 10.2. Cumulative sum

`cumulative_sum` fits progress-to-date charts:
- Month-to-date cumulative revenue.
- Cumulative order count.
- Cumulative event count.
- Total volume processed within a batch period.

If dashboards use different time ranges, the starting point of `cumulative_sum` also differs. Clearly display the start date and active filters.

### 10.3. Moving function

Moving averages reduce noise in a series, at the cost of lag: a sudden shift gets smoothed out and appears later in the indicator. Smaller windows react faster with more noise; larger windows are smoother with more lag.

Do not replace raw data with moving averages. Display the raw metric alongside so viewers see both the trend and actual volatility.

### 10.4. Units and bucket length

If revenue is in VND, its derivative is in VND per bucket, or VND/day when normalized by day. Moving average also retains VND units.

If the metric is latency in ms:
- Derivative is in ms per bucket, or ms per time unit.
- Moving average stays in ms.

Never mix fields with different units in the same pipeline merely because both are numeric.

## 11. Performance and operations

### 11.1. Pipeline aggregations still depend on input buckets

Overall cost depends on:
- Number of documents matching the query.
- Number of buckets created.
- Number of metric aggregations per bucket.
- Number of pipeline aggregations.
- Moving function window size.
- Depth of nested bucket levels.

Pipelines do not eliminate the cost of input aggregations. If `terms` creates thousands of buckets and each contains a `date_histogram`, child bucket counts can grow rapidly.

### 11.2. Bucket limits

Monitor the cluster's `search.max_buckets` limit. Avoid overly fine-grained `date_histogram` intervals over long time spans unless needed. For example, per-second buckets across months can trigger massive bucket counts before any pipeline runs.

Pick intervals suited to the dashboard goal and constrain data with time filters.

### 11.3. Moving windows and bucket counts

A larger `window` means each step examines more values. Across many buckets, pipelines, and groups, aggregation cost scales up. Pick window sizes according to analytical needs rather than raising them arbitrarily.

### 11.4. Scripts and MovingFunctions

`moving_fn` uses scripts. Built-in `MovingFunctions` helpers avoid reimplementing common formulas. For custom scripts:
- Keep scripts short and deterministic.
- Avoid unnecessary loops.
- Validate data types and missing values.
- Test on representative datasets.
- Monitor aggregation times and cluster script limits.

### 11.5. Pipeline outputs are not automatically saved as fields

Pipeline aggregations compute results in the response. They do not update documents or add fields to mappings. If periodic indicators must be stored for other systems, the application can read the results and write them into a separate summary index idempotently.

Do not confuse aggregation pipelines with ingest pipelines. Ingest pipelines transform documents at index time; aggregation pipelines process grouped results at search time.

## 12. Common errors and diagnostics

| Symptom | Possible cause | Resolution |
|---|---|---|
| Pipeline complains `buckets_path` not found | Misspelled aggregation name or wrong nesting level | Verify metric name and pipeline placement |
| First bucket derivative is `null` | No prior bucket to diff against | Expected behavior |
| Derivative spans two non-consecutive days | Histogram did not emit empty buckets | Set `min_doc_count: 0` and `extended_bounds` if needed |
| Cumulative sum stays flat on no-revenue days | `sum` of empty bucket is 0 | Verify bucket keys and source metric |
| Moving average drops sharply on no-data days | Gaps filled with 0 or `sum` returned 0 | Choose appropriate `gap_policy` and metric |
| Moving function returns unexpected values | Window, script, bucket order, or gap policy | Inspect `values` in the window and cluster version |
| Top-level pipeline rejected as invalid | Missing multi-bucket parent | Nest inside `date_histogram`/`terms`/`histogram` |
| Cumulative sum not chronological | Parent buckets sorted by a metric | Sort buckets by ascending time key |
| Derivative units unclear | Unnormalized or `unit` mismatches interval | Align bucket interval and `unit` |
| Running total doubled | Duplicate data or repeated ingestion | Check document IDs, ingest idempotency, and filters |
| Boundary start/end dates missing | No buckets at the range edges | Use `extended_bounds` and check time range |
| Aggregation exceeds bucket limit | Too many nested `terms`/`date_histogram` buckets | Reduce cardinality, widen interval, or narrow range |
| Script error | Script syntax/API incompatible with version | Check `MovingFunctions`/Painless support on cluster |
| `avg` in empty bucket is `null` | No observations to average | Choose `skip`/`insert_zeros` per semantics |

### Pre-production pipeline aggregation checklist

```text
[ ] Is there a multi-bucket aggregation as parent?
[ ] Does buckets_path point to the exact metric at the right level?
[ ] Does bucket ordering match the series semantics?
[ ] Is the null derivative on the first bucket handled properly?
[ ] Does unit match the interval and metric units?
[ ] Does cumulative_sum start at the right bucket?
[ ] Is moving window understood as a count of buckets?
[ ] Are empty buckets generated via min_doc_count/extended_bounds when needed?
[ ] Does gap_policy match the meaning of missing values?
[ ] Are empty sum=0 values distinguished from missing avg values?
[ ] Are bucket counts and cardinality within limits?
[ ] Has the script been tested on the target cluster version?
[ ] Does the dashboard display units and time ranges?
[ ] Have results been verified against a reference dataset?
```

## 13. Java / Spring Data Elasticsearch integration

In Java applications, pipeline aggregations are sent as part of a Search request. Elasticsearch Java API Client and Spring Data Elasticsearch offer different abstractions depending on version; Query DSL structure and aggregation semantics remain identical to the REST API.

Typical implementation workflow:

1. Verify the index mapping for timestamps and numeric metrics.
2. Build query filters constraining status, environment, and time range.
3. Build a multi-bucket aggregation, typically `date_histogram` or `terms` wrapping `date_histogram`.
4. Declare source metrics such as `sum`, `avg`, or `value_count`.
5. Declare `derivative`, `cumulative_sum`, or `moving_fn` with `buckets_path` pointing to the right metric.
6. Read each bucket key and pipeline results from the aggregation response.
7. Map `null` values to a "no comparison available" state rather than coercing to 0.
8. Include units, interval, and filter context in the DTO/dashboard.
9. Write integration tests with fixtures covering empty buckets, multi-document buckets, and rising/falling metrics.

When using Spring Data Elasticsearch, you can construct Search requests via `NativeQuery`/`ElasticsearchOperations` or the Java API Client depending on your version. When an abstraction does not expose a pipeline option, use native aggregations compatible with your project's dependencies. Avoid copying builder APIs from other versions without verifying compilation and runtime behavior.

Pipeline aggregation responses expose metric values inside each bucket. DTOs should retain:
- Bucket `key`/`key_as_string`.
- Source metric.
- Derivative `value` and `normalized_value` if present.
- Cumulative value.
- Moving function value.
- Units and window size.
- Missing/`null` state.

Do not return only smoothed numbers if users need to cross-check against raw metrics.

## 14. Self-check questions

1. Where do pipeline aggregations read their input data from?
2. How do parent pipeline aggregations differ from sibling pipeline aggregations?
3. Why do `derivative`, `cumulative_sum`, and `moving_fn` require a multi-bucket parent?
4. Does `buckets_path` point to a field name or an aggregation name?
5. What path retrieves the `avg` field of a `stats` aggregation?
6. What calculation does `derivative` perform?
7. Why is the derivative of the first bucket `null`?
8. What is `unit` used for in `derivative`?
9. Is `derivative` a percentage growth rate?
10. How does `cumulative_sum` differ from a period-wide `sum`?
11. Why does bucket ordering affect `cumulative_sum`?
12. What does `moving_fn.window` count?
13. How does a moving average differ from a cumulative average?
14. What calculation does `MovingFunctions.unweightedAvg(values)` perform?
15. What roles do `min_doc_count: 0` and `extended_bounds` play?
16. How does `gap_policy: skip` differ from `insert_zeros`?
17. Why can an empty bucket have `sum = 0` while `avg` has no value?
18. Do pipeline aggregations update documents in the index?
19. Why must bucket counts be bounded when nesting `terms` and `date_histogram`?
20. Which cases should be tested when integrating with Java/Spring Data Elasticsearch?

**Guiding answers:**

1. From the results of bucket/metric aggregations executed in the same Search request.
2. Parent pipelines produce results per bucket of their parent; sibling pipelines aggregate across sibling buckets.
3. Because they need a sequence of buckets to diff, accumulate, or window over.
4. Aggregation name.
5. `stats_name.avg`.
6. Current metric value minus previous bucket's metric value.
7. There is no preceding bucket to compare against.
8. Normalizes the difference by a time unit.
9. No; `derivative` is an absolute difference.
10. `sum` returns one total; `cumulative_sum` returns a running-total series across buckets.
11. The pipeline accumulates in the order buckets are provided.
12. Number of buckets in the window.
13. Moving average uses a finite window; cumulative average covers everything from the start of the series.
14. Unweighted arithmetic mean of values in the window.
15. Generate empty buckets and extend the bucket range to the requested boundaries.
16. `skip` omits missing values; `insert_zeros` replaces missing values with 0.
17. Sum over an empty set is typically 0; average has no samples so it has no numeric value.
18. No; they only compute results in the aggregation response.
19. Because bucket counts and summary structures scale with cardinality and interval granularity.
20. Null first bucket, missing days, multiple documents per day, bucket ordering, gap policies, units, and null responses.

## 15. Takeaways

**Pipeline aggregations compute over the results of other aggregations.** `derivative` shows how much a metric changed between two buckets; `cumulative_sum` produces a running total; `moving_fn` applies a function over a window of recent buckets. All three require a multi-bucket parent and a `buckets_path` pointing to a suitable numeric metric.

For time series, build buckets with meaningful intervals, preserve chronological order, explicitly decide how to handle no-data days, and distinguish zero from missing values. Validate pipelines with fixtures containing empty buckets, rising/falling metrics, and multiple documents per period. In Java/Spring Data Elasticsearch, keep both raw metrics and pipeline outputs in response models so dashboards can explain fluctuations instead of showing only transformed numbers.
