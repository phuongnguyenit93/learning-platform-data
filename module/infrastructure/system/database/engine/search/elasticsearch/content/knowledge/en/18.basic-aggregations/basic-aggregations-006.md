# Range, date_range, histogram, and date_histogram in Elasticsearch

## 1. Objective and Context

This lesson belongs to the **Basic Aggregations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. Elasticsearch not only searches documents with Query DSL but also aggregates data to build reports, facets, statistics, and charts. Four common bucket aggregations are **`range`**, **`date_range`**, **`histogram`**, and **`date_histogram`**.

They partition a document set into groups based on value ranges or time intervals:

- `range`: groups numeric values into application-defined intervals, such as low, medium, and high price.
- `date_range`: groups dates into calendar intervals, such as before November, during November, and after November.
- `histogram`: creates numeric buckets of equal width, such as every 500,000 VND.
- `date_histogram`: groups time by day, week, month, or fixed durations such as every 15 minutes.

After this lesson, you will be able to:

1. Distinguish bucket aggregations from metric aggregations.
2. Understand the `from` inclusive and `to` exclusive boundary convention.
3. Design ranges around business thresholds and read `doc_count`.
4. Choose `histogram` for numbers and adjust `interval`, `offset`, and `min_doc_count`.
5. Choose `date_histogram` with `calendar_interval` or `fixed_interval`.
6. Control time zones, start-of-day boundaries, and displayed time ranges.
7. Use `extended_bounds`, `hard_bounds`, `missing`, and `keyed` appropriately.
8. Nest metrics/sub-aggregations to compute sums, averages, and sub-groupings within each bucket.
9. Distinguish filters that affect aggregations from `post_filter`, which filters only hits.
10. Integrate aggregations into Java/Spring applications and evaluate performance.

> **Principle:** Bucket aggregations partition documents into groups; metric aggregations compute values over documents or buckets. Choose the bucket type according to data semantics: use `range`/`date_range` for business intervals, and `histogram`/`date_histogram` for uniform distributions.

## 2. Bucket Aggregations and Metric Aggregations

Aggregations are declared in the `aggs` or `aggregations` section of the Search API. A top-level query determines the input document set; aggregations process the documents matching that query.

Example computing total orders and average price:

~~~http
GET /sales/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "completed"
    }
  },
  "aggs": {
    "average_order_value": {
      "avg": {
        "field": "total_minor"
      }
    },
    "total_revenue": {
      "sum": {
        "field": "total_minor"
      }
    }
  }
}
~~~

`avg` and `sum` are metric aggregations: each returns a statistical value. Bucket aggregations return a set of buckets with `key`, `doc_count`, and optionally child aggregations.

### 2.1. Buckets and Metrics Can Be Nested

Example grouping orders by value range and computing average revenue within each range:

~~~http
GET /sales/_search
{
  "size": 0,
  "aggs": {
    "order_value_bands": {
      "range": {
        "field": "total_minor",
        "ranges": [
          { "key": "small", "to": 500000 },
          { "key": "medium", "from": 500000, "to": 2000000 },
          { "key": "large", "from": 2000000 }
        ]
      },
      "aggs": {
        "average_value": {
          "avg": {
            "field": "total_minor"
          }
        }
      }
    }
  }
}
~~~

Each bucket tells you how many documents belong to that group and the average value of `total_minor` inside that group.

### 2.2. `doc_count` Counts Documents, Not Automatically Business Quantities

If each document is an order, `doc_count` is the order count. If a document contains `quantity: 5`, `doc_count` still increments by 1 for that document. To compute total product units, add a `sum` metric on the `quantity` field.

Similarly, if each document represents a customer, `doc_count` is the number of customer documents in the bucket; do not assume it represents transaction count or event count.

## 3. Preparing the Practice Index

We use order data to demonstrate value ranges, revenue distributions, and time-based sales.

### 3.1. Create the Mapping

~~~http
PUT /sales-aggregation-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "order_id": { "type": "keyword" },
      "customer_id": { "type": "keyword" },
      "category": { "type": "keyword" },
      "status": { "type": "keyword" },
      "total_minor": { "type": "long" },
      "quantity": { "type": "integer" },
      "created_at": { "type": "date" }
    }
  }
}
~~~

`total_minor` stores money as integers in the smallest agreed unit in the data contract. This avoids floating-point errors in financial calculations. `created_at` uses `date` to support `date_range` and `date_histogram`.

`number_of_replicas: 0` is only for running the lab conveniently on a single data node. Production needs replicas configured according to availability and capacity requirements.

### 3.2. Load Sample Data

~~~http
PUT /sales-aggregation-lab/_doc/O001?refresh=wait_for
{
  "order_id": "O001",
  "customer_id": "C001",
  "category": "audio",
  "status": "completed",
  "total_minor": 350000,
  "quantity": 1,
  "created_at": "2026-11-01T02:15:00Z"
}
~~~

~~~http
PUT /sales-aggregation-lab/_doc/O002?refresh=wait_for
{
  "order_id": "O002",
  "customer_id": "C002",
  "category": "audio",
  "status": "completed",
  "total_minor": 1250000,
  "quantity": 2,
  "created_at": "2026-11-01T10:30:00Z"
}
~~~

~~~http
PUT /sales-aggregation-lab/_doc/O003?refresh=wait_for
{
  "order_id": "O003",
  "customer_id": "C003",
  "category": "computer",
  "status": "completed",
  "total_minor": 4200000,
  "quantity": 1,
  "created_at": "2026-11-03T04:45:00Z"
}
~~~

~~~http
PUT /sales-aggregation-lab/_doc/O004?refresh=wait_for
{
  "order_id": "O004",
  "customer_id": "C001",
  "category": "audio",
  "status": "pending",
  "total_minor": 790000,
  "quantity": 3,
  "created_at": "2026-11-05T15:00:00Z"
}
~~~

~~~http
PUT /sales-aggregation-lab/_doc/O005?refresh=wait_for
{
  "order_id": "O005",
  "customer_id": "C004",
  "category": "computer",
  "status": "completed",
  "total_minor": 2100000,
  "quantity": 1,
  "created_at": "2026-11-08T17:20:00Z"
}
~~~

~~~http
PUT /sales-aggregation-lab/_doc/O006?refresh=wait_for
{
  "order_id": "O006",
  "customer_id": "C005",
  "category": "audio",
  "status": "completed",
  "total_minor": 1250000,
  "quantity": 1,
  "created_at": "2026-11-15T03:10:00Z"
}
~~~

Timestamps in the examples are stored in UTC (`Z`). When reporting by day in Vietnam, we will specify `time_zone: "Asia/Ho_Chi_Minh"` in the date histogram.

## 4. `range` Aggregation: Grouping by Business Numeric Intervals

`range` aggregation creates buckets from intervals defined by the query author. It fits thresholds with business meaning such as price segments, age brackets, scores, quantities, or numeric durations.

Example partitioning orders by value:

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "aggs": {
    "order_value_ranges": {
      "range": {
        "field": "total_minor",
        "keyed": true,
        "ranges": [
          { "key": "under_500k", "to": 500000 },
          { "key": "500k_to_2m", "from": 500000, "to": 2000000 },
          { "key": "2m_and_more", "from": 2000000 }
        ]
      }
    }
  }
}
~~~

### 4.1. Range Boundary Convention

`from` is included in the bucket, while `to` is excluded. The interval can be expressed as:

\[
[from,\ to)
\]

With the three intervals above:

| Bucket | Condition | Boundary value |
|---|---|---|
| `under_500k` | `total_minor < 500000` | 500000 does not belong to this bucket |
| `500k_to_2m` | `500000 <= total_minor < 2000000` | 500000 belongs to this bucket |
| `2m_and_more` | `total_minor >= 2000000` | 2000000 belongs to this bucket |

Adjacent ranges do not overlap at the boundary if you use the same value for the previous bucket's `to` and the next bucket's `from`.

### 4.2. Ranges Can Overlap or Have Gaps

Elasticsearch does not require `ranges` to form a contiguous partition. For example:

~~~json
{
  "ranges": [
    { "key": "below_1m", "to": 1000000 },
    { "key": "above_500k", "from": 500000 }
  ]
}
~~~

A document with value 700,000 belongs to both buckets. This is valid behavior when overlapping segments are desired, though the sum of bucket `doc_count` values may exceed the number of unique documents.

If ranges do not cover the entire data domain, documents outside all ranges will not belong to any bucket. Make sure any gap is intentional rather than an accidental omission.

### 4.3. Custom Keys and `keyed`

When `keyed: true`, the response returns buckets as an object indexed by key:

~~~json
{
  "aggregations": {
    "order_value_ranges": {
      "buckets": {
        "under_500k": {
          "key": "under_500k",
          "to": 500000.0,
          "doc_count": 1
        },
        "500k_to_2m": {
          "key": "500k_to_2m",
          "from": 500000.0,
          "to": 2000000.0,
          "doc_count": 3
        },
        "2m_and_more": {
          "key": "2m_and_more",
          "from": 2000000.0,
          "doc_count": 2
        }
      }
    }
  }
}
~~~

The response numbers above only illustrate shape; run the query on the lab dataset for real results. Without `keyed`, `buckets` is typically an array. Custom keys help applications map buckets by stable business names instead of array index position.

### 4.4. Nesting Metrics Inside Each Range

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "completed"
    }
  },
  "aggs": {
    "order_value_ranges": {
      "range": {
        "field": "total_minor",
        "ranges": [
          { "key": "small", "to": 500000 },
          { "key": "medium", "from": 500000, "to": 2000000 },
          { "key": "large", "from": 2000000 }
        ]
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "total_minor"
          }
        },
        "average_order": {
          "avg": {
            "field": "total_minor"
          }
        },
        "units": {
          "sum": {
            "field": "quantity"
          }
        }
      }
    }
  }
}
~~~

Here the top-level query restricts the aggregation to completed orders. Inside each bucket, we compute total revenue, average order value, and total item units.

## 5. `date_range` Aggregation: Grouping by Date Intervals

`date_range` is similar to `range`, except it uses a `date` field and accepts date/time values or date math. It suits reports by business phase such as last week, this month, current quarter, or before/after a milestone.

Example:

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "aggs": {
    "sales_periods": {
      "date_range": {
        "field": "created_at",
        "time_zone": "Asia/Ho_Chi_Minh",
        "format": "yyyy-MM-dd",
        "keyed": true,
        "ranges": [
          {
            "key": "before_november",
            "to": "2026-11-01"
          },
          {
            "key": "november",
            "from": "2026-11-01",
            "to": "2026-12-01"
          },
          {
            "key": "december_onward",
            "from": "2026-12-01"
          }
        ]
      }
    }
  }
}
~~~

### 5.1. Boundaries and Time Zones

`date_range` uses the same `from` inclusive, `to` exclusive convention. With `time_zone: "Asia/Ho_Chi_Minh"`, `"2026-11-01"` is interpreted as local date midnight in that specified time zone rather than defaulting to UTC midnight.

If the application stores UTC timestamps but reports by local date, explicitly specify `time_zone` so date boundaries align consistently with business rules. Do not manually shift every timestamp in the application layer and then configure `time_zone` again, as that can skew boundaries.

### 5.2. Date Math

Date values can use date math in many contexts, such as `now-7d/d` or `now/d`. Date math is evaluated relative to query execution time and the applicable time zone/rounding.

Example retrieving the interval from the start of the day 7 days ago to the start of today:

~~~json
{
  "date_range": {
    "field": "created_at",
    "time_zone": "Asia/Ho_Chi_Minh",
    "ranges": [
      {
        "key": "last_7_local_days",
        "from": "now-7d/d",
        "to": "now/d"
      }
    ]
  }
}
~~~

This interval excludes today because `to` is exclusive. If the business requirement is "the last 7 days up to the current moment," use `to: "now"` instead of `now/d`. Document the exact time definition for dashboards and reports.

### 5.3. Nesting Metrics by Period

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "completed"
    }
  },
  "aggs": {
    "periods": {
      "date_range": {
        "field": "created_at",
        "time_zone": "Asia/Ho_Chi_Minh",
        "ranges": [
          { "key": "early_november", "from": "2026-11-01", "to": "2026-11-08" },
          { "key": "late_november", "from": "2026-11-08", "to": "2026-12-01" }
        ]
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "total_minor"
          }
        },
        "orders": {
          "value_count": {
            "field": "order_id"
          }
        }
      }
    }
  }
}
~~~

`doc_count` counts documents in the bucket; `value_count` counts field values. When `order_id` always has one value per order document, both counts typically match; if a field can be missing or multi-valued, they can differ.

## 6. `histogram` Aggregation: Equal-Width Numeric Buckets

Unlike `range`, `histogram` creates buckets of uniform width `interval`. It is suited for observing numeric distributions such as order values, item counts, latency, or document sizes.

Example where each bucket has width 500,000 currency units:

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "aggs": {
    "order_value_histogram": {
      "histogram": {
        "field": "total_minor",
        "interval": 500000,
        "min_doc_count": 0
      }
    }
  }
}
~~~

### 6.1. How Bucket Keys Are Determined

With `interval = 500000` and `offset = 0`, bucket keys align to multiples of `interval`. Intuitively:

- Bucket key `0` covers values from 0 up to below 500,000.
- Bucket key `500000` covers from 500,000 up to below 1,000,000.
- Bucket key `1000000` covers from 1,000,000 up to below 1,500,000.

Values exactly on a boundary belong to the bucket starting at that boundary. The bucket key is the start mark, not the midpoint of the bucket.

General formula:

\[
key = \left\lfloor \frac{value - offset}{interval} \right\rfloor
\times interval + offset
\]

### 6.2. `interval`

`interval` must be positive. Choose `interval` based on reporting semantics:

- Order value: 500,000 or 1,000,000 minor currency units.
- Latency: 10 or 50 milliseconds.
- Rating score: 1 point.
- Size: 1 MiB or 100 MiB after unit normalization.

An interval that is too small can generate too many buckets; an interval that is too large loses distribution detail. Balance chart resolution against readability and compute cost.

### 6.3. `offset`: Shifting Bucket Start Boundaries

`offset` shifts bucket boundaries. Example:

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "aggs": {
    "shifted_histogram": {
      "histogram": {
        "field": "total_minor",
        "interval": 500000,
        "offset": 250000
      }
    }
  }
}
~~~

With `interval` 500,000 and `offset` 250,000, buckets align at 250,000, 750,000, 1,250,000, and so on. `offset` must match the field's unit and reporting rules. Do not confuse `offset` with a filter condition or with modifying source values.

### 6.4. `min_doc_count` and Empty Buckets

`min_doc_count` sets the minimum number of documents required for a bucket to be returned. With `min_doc_count: 0`, `histogram` can include empty buckets lying between non-empty buckets.

However, setting `min_doc_count: 0` alone does not necessarily create buckets outside the observed data range. To extend the displayed range, use `extended_bounds`.

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "aggs": {
    "order_value_histogram": {
      "histogram": {
        "field": "total_minor",
        "interval": 500000,
        "min_doc_count": 0,
        "extended_bounds": {
          "min": 0,
          "max": 5000000
        }
      }
    }
  }
}
~~~

`extended_bounds` requests generating buckets across the declared display range even if some buckets have no documents. It does not filter input documents and does not change query results. If you want to analyze only orders from 0 to 5,000,000, add a corresponding `range` query/filter at the top level.

## 7. `date_histogram` Aggregation: Grouping Along Time

`date_histogram` is the standard choice for time-series charts. It creates buckets by day, week, month, hour, or fixed durations.

Example counting orders by local day:

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "aggs": {
    "orders_per_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "day",
        "time_zone": "Asia/Ho_Chi_Minh",
        "format": "yyyy-MM-dd",
        "min_doc_count": 0
      }
    }
  }
}
~~~

Responses can contain `key` in epoch milliseconds and `key_as_string` in the chosen format. `doc_count` is the number of documents whose timestamp falls into that bucket.

### 7.1. `calendar_interval` and `fixed_interval`

This is the most important choice in `date_histogram`.

| Property | `calendar_interval` | `fixed_interval` |
|---|---|---|
| Meaning | Calendar unit | Fixed duration |
| Examples | `day`, `week`, `month`, `quarter`, `year` | `15m`, `1h`, `24h`, `7d` |
| Boundaries | Calendar- and time-zone-aware | Fixed duration |
| Months | Follows actual month length | Do not use fixed interval for calendar months |
| Days in DST time zones | May be 23 or 25 hours | `24h` is always 24 hours |
| Best for | Daily/monthly calendar reports | Telemetry, uniform time windows |

Declare only one of `calendar_interval` or `fixed_interval` in the same `date_histogram`.

Use `calendar_interval: "month"` for monthly revenue reports. Use `fixed_interval: "30d"` only when you genuinely want 30-day duration windows. The two are not equivalent: calendar months can have 28, 29, 30, or 31 days.

In time zones with daylight saving time (DST), a calendar day can be 23 or 25 hours long. `calendar_interval: "day"` with a time zone follows local day boundaries; `fixed_interval: "24h"` remains a 24-hour duration.

### 7.2. Monthly Example

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "completed"
    }
  },
  "aggs": {
    "revenue_per_month": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "month",
        "time_zone": "Asia/Ho_Chi_Minh",
        "format": "yyyy-MM"
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "total_minor"
          }
        },
        "orders": {
          "value_count": {
            "field": "order_id"
          }
        }
      }
    }
  }
}
~~~

Each bucket represents one calendar month in the chosen time zone. `revenue` sums monetary totals and `orders` counts order ID values in that month.

### 7.3. Fixed Sub-Hourly Example

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "aggs": {
    "orders_per_15_minutes": {
      "date_histogram": {
        "field": "created_at",
        "fixed_interval": "15m",
        "time_zone": "Asia/Ho_Chi_Minh"
      }
    }
  }
}
~~~

Use `fixed_interval` for telemetry or charts needing equal-duration windows such as every 15 minutes, every hour, or every 24 hours.

## 8. Time Zones and `offset` in Date Histograms

### 8.1. `time_zone`

Timestamps in Elasticsearch are normally stored and processed in UTC. Reports grouped by local day must specify `time_zone` in the aggregation:

~~~json
{
  "date_histogram": {
    "field": "created_at",
    "calendar_interval": "day",
    "time_zone": "Asia/Ho_Chi_Minh"
  }
}
~~~

If you omit `time_zone`, buckets align to UTC. An order placed at 01:00 on November 2 in Vietnam would then be counted in November 1 UTC, contrary to what local users expect.

Time zones also affect day/week/month rounding. Prefer IANA names like `Asia/Ho_Chi_Minh` when possible to express time zone rules clearly.

### 8.2. `offset`: Business Days Starting Away from Midnight

A store might define a business day from 06:00 AM to 05:59 AM the next day. You can shift bucket boundaries using `offset`:

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "aggs": {
    "business_day_sales": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "day",
        "time_zone": "Asia/Ho_Chi_Minh",
        "offset": "+6h",
        "format": "yyyy-MM-dd HH:mm"
      }
    }
  }
}
~~~

`offset` is applied to bucket boundaries after time zone handling. Test timestamps immediately before and after the cutoff hour to confirm grouping matches business rules.

### 8.3. `extended_bounds` and `hard_bounds`

Dashboards sometimes need to display days with zero orders:

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "aggs": {
    "daily_orders": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "day",
        "time_zone": "Asia/Ho_Chi_Minh",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-01",
          "max": "2026-11-10"
        }
      }
    }
  }
}
~~~

- `min_doc_count: 0` enables returning empty buckets.
- `extended_bounds` expands generated buckets to the `min`/`max` marks even when no documents exist there.
- `hard_bounds` can restrict generated buckets to a hard domain, avoiding out-of-range buckets when data has stray timestamps.

`extended_bounds` is not a query filter. To exclude documents outside a time range, place a `range` query/filter at the top level. Only use `hard_bounds` when you want to cap the bucket domain; verify support and semantics for your running Elasticsearch version before deploying to production.

## 9. Comparing the Four Aggregation Types

| Type | Typical field | Bucket creation | Use cases |
|---|---|---|---|
| `range` | Numeric | Arbitrary application-defined intervals | Price tiers, scores, ages |
| `date_range` | Date | Arbitrary time intervals | Campaign phases, reporting periods |
| `histogram` | Numeric | Equal intervals by `interval` | Price, latency, size distributions |
| `date_histogram` | Date | Calendar or fixed-duration buckets | Daily, weekly, monthly, hourly charts |

Quick selection guide:

- Uneven business thresholds? Choose `range`/`date_range`.
- Numeric distribution chart with equal-width intervals? Choose `histogram`.
- Calendar or duration time series? Choose `date_histogram`.

Do not use `date_range` in place of `date_histogram` when generating many uniform time buckets. Conversely, do not force `date_histogram` when the business has irregular phases like pre-campaign, during-campaign, and post-campaign.

## 10. Query Filters, Aggregation Scope, and `post_filter`

Search API aggregations process documents matching the top-level query. Example:

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 10,
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "completed" } },
        { "term": { "category": "audio" } }
      ]
    }
  },
  "aggs": {
    "orders_per_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "day",
        "time_zone": "Asia/Ho_Chi_Minh"
      }
    }
  }
}
~~~

The query filters `status=completed` and `category=audio` constrain both hits and the documents processed by aggregations. `size: 10` only caps returned hits, not the documents aggregated.

### 10.1. `post_filter` Filters Hits Only After Aggregations

In faceted search UIs, you sometimes want aggregations to compute facets over a broader result set while hits show only the category selected by the user.

~~~http
GET /sales-aggregation-lab/_search
{
  "query": {
    "term": {
      "status": "completed"
    }
  },
  "aggs": {
    "categories": {
      "terms": {
        "field": "category"
      }
    }
  },
  "post_filter": {
    "term": {
      "category": "audio"
    }
  }
}
~~~

The `categories` aggregation is computed over completed orders prior to `post_filter`. Only the final hits are narrowed to the `audio` category. If you move `category` into `query.bool.filter`, the aggregation will also see only `audio`.

Do not use `post_filter` to enforce authorization. If aggregations expose metrics outside authorized scope, filtering hits alone fails to protect aggregated data.

### 10.2. `size: 0` When Only Aggregations Are Needed

If an endpoint only returns reports, set `size: 0` to skip returning unnecessary hits. Aggregations still run over all documents matching the query, not over the response's hit count.

## 11. Missing Values, Keys, and Bucket Ordering

### 11.1. Documents Missing a Field

Documents lacking a value for the aggregation field are normally excluded from buckets on that field. You can use `missing` to supply a default value:

~~~json
{
  "histogram": {
    "field": "quantity",
    "interval": 5,
    "missing": 0
  }
}
~~~

Be careful with `missing: 0`: substitution alters statistics and merges missing-data documents into the zero bucket. Use it only when the business confirms "no value" means 0. If missing differs from 0, track it separately with a `missing` aggregation or an `exists` filter.

### 11.2. `keyed`

`keyed: true` returns buckets as a key-indexed object instead of an array. Use custom keys for `range`/`date_range` when stable business names are needed. For `histogram`/`date_histogram`, the key is typically the bucket value (such as epoch millis for `date_histogram`), while `key_as_string` provides the formatted string representation.

### 11.3. Bucket Ordering

For `range` and `date_range`, buckets are returned in the order declared in the `ranges` array; declare ranges in the exact display order you want. For `histogram` and `date_histogram`, buckets are typically returned in ascending numeric or chronological key order.

If the application needs to re-sort groups by `doc_count` or a metric, sort in the application layer when the bucket count is small. For pipeline aggregations like `bucket_sort`, verify parent aggregation compatibility and version semantics before use; do not add an `order` property to a bucket aggregation type whose API does not support it.

## 12. Combining Multiple Bucket and Metric Levels

Aggregations can be nested across multiple levels. Example grouping revenue by month, then by category, then computing total revenue and order counts:

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "completed"
    }
  },
  "aggs": {
    "months": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "month",
        "time_zone": "Asia/Ho_Chi_Minh",
        "format": "yyyy-MM"
      },
      "aggs": {
        "categories": {
          "terms": {
            "field": "category",
            "size": 10
          },
          "aggs": {
            "revenue": {
              "sum": {
                "field": "total_minor"
              }
            },
            "average_order_value": {
              "avg": {
                "field": "total_minor"
              }
            }
          }
        }
      }
    }
  }
}
~~~

The result structure looks like:

~~~text
months
  ├── 2026-11
  │     ├── audio
  │     │     ├── doc_count
  │     │     ├── revenue
  │     │     └── average_order_value
  │     └── computer
  │           ├── doc_count
  │           ├── revenue
  │           └── average_order_value
  └── ...
~~~

Each level has its own `doc_count`. At the category level, `doc_count` is the number of documents in that category during that month. `revenue` and `average_order_value` are computed over the exact document set of that category bucket.

If you need many buckets on very high-cardinality fields, consider a `composite` aggregation to paginate buckets instead of setting a massive `terms.size`. `terms` fits top buckets; `composite` fits paginated traversal with `after_key`.

## 13. Verifying and Interpreting Results

### 13.1. Running a Complete Query

~~~http
GET /sales-aggregation-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "completed"
    }
  },
  "aggs": {
    "value_ranges": {
      "range": {
        "field": "total_minor",
        "ranges": [
          { "key": "small", "to": 500000 },
          { "key": "medium", "from": 500000, "to": 2000000 },
          { "key": "large", "from": 2000000 }
        ]
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "total_minor"
          }
        }
      }
    },
    "daily_orders": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "day",
        "time_zone": "Asia/Ho_Chi_Minh",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-11-01",
          "max": "2026-11-20"
        }
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "total_minor"
          }
        }
      }
    }
  }
}
~~~

This query returns two independent aggregation branches over the same set of completed orders:

- `value_ranges`: segmentation by order value.
- `daily_orders`: distribution by local day, including empty buckets across the display range.

### 13.2. Reading the Response

When inspecting responses, pay attention to:

- `aggregations.<name>.buckets`: list or object of buckets.
- `key`: bucket key.
- `key_as_string`: formatted date representation, if present.
- `from`/`to`: returned range bounds when applicable.
- `doc_count`: number of documents in the bucket.
- `value`: metric result such as `sum`, `avg`, `min`, or `max`.
- `value_as_string`: formatted metric representation if configured.
- Buckets with `doc_count: 0`: have no documents but are returned due to empty bucket/bounds settings.

Never interpret `doc_count` as total money. For total money, use `sum` on the monetary field; for average value, use `avg`.

### 13.3. Testing Boundary Timestamps

To catch time zone and offset bugs, create documents at these timestamps:

- Just before UTC midnight.
- Just after UTC midnight.
- Just before midnight in `Asia/Ho_Chi_Minh`.
- Just after the business day start time (e.g., 06:00).
- Exactly on `from` and exactly on `to`.

Verify which bucket each falls into. A time zone mistake can shift revenue into another day or month even though total revenue remains unchanged.

## 14. Java and Spring Boot

### 14.1. Building Aggregation Requests with Java and Jackson

When you want to keep JSON Query DSL explicit and avoid depending on client builder overloads that change across versions, you can build the request body using `Map` and serialize with Jackson. Example using Java 17 and Java `HttpClient`:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;

public class SalesAggregationClient {
    private final HttpClient httpClient = HttpClient.newHttpClient();
    private final ObjectMapper objectMapper = new ObjectMapper();
    private final String baseUrl;
    private final String apiKey;

    public SalesAggregationClient(String baseUrl, String apiKey) {
        this.baseUrl = baseUrl;
        this.apiKey = apiKey;
    }

    public String loadPriceRanges() throws Exception {
        Map<String, Object> body = Map.of(
            "size", 0,
            "aggs", Map.of(
                "order_value_ranges", Map.of(
                    "range", Map.of(
                        "field", "total_minor",
                        "keyed", true,
                        "ranges", List.of(
                            Map.of("key", "under_500k", "to", 500000),
                            Map.of(
                                "key", "500k_to_2m",
                                "from", 500000,
                                "to", 2000000
                            ),
                            Map.of("key", "2m_and_more", "from", 2000000)
                        )
                    )
                )
            )
        );

        String json = objectMapper.writeValueAsString(body);
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(baseUrl + "/sales-aggregation-lab/_search"))
            .header("Authorization", "ApiKey " + apiKey)
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8
            ))
            .build();

        HttpResponse<String> response = httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IllegalStateException(
                "Aggregation request failed: HTTP " + response.statusCode()
            );
        }

        return response.body();
    }
}
~~~

Jackson handles serializing strings, numbers, and objects into valid JSON. Production requires TLS, timeouts, credentials from a secret manager, error handling, metrics, and scoped index read permissions.

### 14.2. Reading Buckets from the Response

You can parse the response with Jackson `JsonNode`:

~~~java
JsonNode root = objectMapper.readTree(responseBody);
JsonNode buckets = root
    .path("aggregations")
    .path("order_value_ranges")
    .path("buckets");

JsonNode medium = buckets.path("500k_to_2m");
long orderCount = medium.path("doc_count").asLong();
~~~

With `keyed: true`, `buckets` is an object so you can access entries by key. Without `keyed`, `buckets` is an array and you iterate elements or map by `key`.

For `date_histogram`, read `key_as_string` to display dates and `doc_count`/metrics to plot charts. Do not format epoch millis using the server's default time zone; use the agreed business time zone.

### 14.3. Spring Data Elasticsearch

Spring Data Elasticsearch supports aggregations via `NativeQuery` and `ElasticsearchOperations`. General structure:

~~~java
import co.elastic.clients.elasticsearch._types.FieldValue;

NativeQuery query = NativeQuery.builder()
    .withMaxResults(0)
    .withQuery(q -> q
        .term(t -> t
            .field("status")
            .value(FieldValue.of("completed"))
        )
    )
    .withAggregation(
        "orders_per_day",
        Aggregation.of(a -> a
            .dateHistogram(h -> h
                .field("created_at")
                .calendarInterval(CalendarInterval.Day)
                .timeZone("Asia/Ho_Chi_Minh")
            )
        )
    )
    .build();

SearchHits<OrderDocument> result =
    operations.search(query, OrderDocument.class);
~~~

This illustrates the Java API structure of Spring Data/Elasticsearch clients; builder names, interval enums, and how aggregation responses are retrieved can differ by version. Check your project's actual dependency and version documentation before copying into production code. When full control over aggregation DSL or response buckets is required, use the Elasticsearch Java API Client directly.

## 15. Aggregation Performance and Operations

Aggregations process all documents matching the query, not just the hits returned by `size`. Therefore, `size: 0` shrinks the hits payload but does not make aggregations free.

### 15.1. Choose Fields with Proper Mappings

- Use `keyword` for category, status, brand, and codes requiring exact grouping.
- Use numeric fields for `range`/`histogram`.
- Use `date` for `date_range`/`date_histogram`.
- Do not run aggregations directly on `text` when grouping verbatim values; use an appropriate `keyword` subfield.

Doc values support efficient data access for many aggregations. Incorrect field mappings can cause aggregations to fail or force schema/index redesign.

### 15.2. Keep Bucket Counts Within Reasonable Limits

- Too small a histogram `interval` creates too many buckets.
- A per-second `date_histogram` over several years can produce an enormous number of buckets.
- Nesting multiple bucket levels can grow bucket counts exponentially.
- Large `terms.size` or high cardinality can consume significant memory.
- If you need to traverse many buckets, consider `composite` aggregation with `after_key`.

Choose granularity to match dashboard needs. A yearly revenue chart does not need per-second buckets; a few-minute latency chart may need finer buckets.

### 15.3. Filter Early by Business Scope

Place top-level queries/filters restricting tenant, status, category, and time range so aggregations process only necessary documents. Do not use `post_filter` if you intend to constrain aggregations too; `post_filter` affects only hits after aggregations.

Tenant and authorization conditions must be determined by the backend from authenticated identity, never trusting filter values sent by the client directly.

### 15.4. Monitor and Measure

Track:

- Search latency P50/P95/P99.
- CPU, heap, and GC on data nodes.
- Search thread pool queue/rejections.
- Bucket counts and aggregation nesting depth.
- Shard failures and timeouts.
- Response payload sizes.
- Frequency of queries with high-cardinality `terms` or overly fine histogram granularity.

Use the Profile API selectively to investigate slow queries; profiling adds overhead and does not replace benchmarking under representative load.

## 16. Common Pitfalls and Remedies

| Mistake | Consequence | Remedy |
|---|---|---|
| Thinking `to` is inclusive | Boundary documents double-counted or skipped | Remember `from` inclusive, `to` exclusive |
| Unintended gaps in ranges | Some documents belong to no bucket | Check full value domain and boundaries |
| Unintended overlapping ranges | Sum of `doc_count` exceeds unique document count | Verify `from`/`to` pairs |
| Using `range` on dates without time zone | Report boundaries shifted from local day | Use `date_range` and an explicit time zone |
| Confusing `calendar_interval: month` with `fixed_interval: 30d` | Buckets do not match calendar months | Choose based on time semantics |
| Using `24h` to represent calendar days in DST time zones | Day boundaries drift | Use `calendar_interval: day` |
| Setting only `min_doc_count: 0` and expecting out-of-data-range buckets | Dashboard lacks leading/trailing empty days/values | Use `extended_bounds` |
| Thinking `extended_bounds` filters documents | Buckets contain data outside business scope | Add a top-level `range` query/filter |
| Using `missing: 0` for unknown data | Mixes missing values with genuine zeros | Substitute missing only when semantically valid |
| Treating `doc_count` as revenue | Order count mistaken for monetary total | Add a `sum` metric |
| Aggregating on a `text` field | Fielddata error or incorrect grouping | Use a `keyword` subfield |
| Setting `size: 0` and assuming aggregations process 0 documents | Misunderstanding aggregation scope | `size` only limits returned hits |
| Putting a filter in `post_filter` when intending to restrict aggregations | Facets still see the broader document set | Move condition into query/filter |
| Choosing too small a histogram interval | Excessive buckets and higher latency | Match interval to required granularity |
| Nesting too many bucket aggregations | Increased memory and bucket count | Reduce depth or use `composite` |
| Ignoring timeouts/shard failures | Reports may omit data | Inspect `timed_out` and `_shards.failed` |

## 17. Practice Exercises

### Exercise 1 — Order Value Segmentation

Create a `range` aggregation with four ranges: under 500,000, 500,000–1,000,000, 1,000,000–2,000,000, and 2,000,000 and above. Test documents sitting exactly on each boundary and explain the boundary convention.

### Exercise 2 — Campaign Date Ranges

Use `date_range` to split orders into pre-campaign, during-campaign, and post-campaign. Select the Vietnam time zone and nest `sum(total_minor)` and `value_count(order_id)`.

### Exercise 3 — Histogram and Offset

Create a `histogram` on `total_minor` with interval 500,000. Test offsets 0 and 250,000. Compare bucket keys and document counts in each bucket.

### Exercise 4 — Empty Buckets

Create a histogram with `min_doc_count: 0` and `extended_bounds`. Then remove each parameter one at a time to observe how empty buckets disappear. Verify that `extended_bounds` does not filter documents.

### Exercise 5 — Daily and Monthly Revenue

Write two date histograms: one with `calendar_interval: day` and one with `calendar_interval: month`. Nest `sum` of revenue and order counts. Compare buckets across month boundaries.

### Exercise 6 — Calendar vs. Fixed Interval

Run `calendar_interval: day` and `fixed_interval: 24h` in a time zone with daylight saving time. Explain why a calendar day may not equal a 24-hour duration.

### Exercise 7 — Business Day Starting at 06:00

Use `time_zone: Asia/Ho_Chi_Minh` and `offset: +6h`. Create documents at 05:59, 06:00, and 06:01 to verify the business day boundary.

### Exercise 8 — Query Filter and post_filter

Build a category aggregation for completed orders. Compare putting `category` in `bool.filter` vs. `post_filter`. Explain why bucket counts differ even when the final hits may be identical.

### Exercise 9 — Java/Spring Integration

Build an endpoint reporting daily revenue and price segments. Using Jackson/Java API Client or Spring Data, parse bucket keys and handle empty buckets, timeouts, and shard failures. Do not rely on the server's default time zone as the reporting time zone.

## 18. Key Takeaways

- `range` partitions numeric values into custom intervals; `date_range` partitions dates into custom periods.
- `histogram` creates equal-width numeric buckets; `date_histogram` creates calendar or fixed-duration time buckets.
- The boundary convention is **`from` inclusive, `to` exclusive**. Ranges can overlap or have gaps if configured that way.
- Histogram `interval` is a positive number; `offset` shifts bucket boundaries.
- `calendar_interval` follows the calendar; `fixed_interval` follows fixed durations. A calendar month is not equivalent to 30 days, and a calendar day may not equal 24 hours in DST time zones.
- `time_zone` controls how buckets align to local time; use an explicit business time zone.
- `min_doc_count: 0` enables empty buckets; `extended_bounds` extends displayed bucket bounds and does not filter documents.
- `doc_count` counts documents; use `sum`, `avg`, `value_count`, or an appropriate metric to compute business KPIs.
- Top-level queries constrain both hits and aggregations; `post_filter` filters only hits after aggregations.
- Use properly mapped numeric/date/`keyword` fields; control bucket count, nesting depth, and cardinality.
- Read bucket `key`, `key_as_string`, `doc_count`, and metrics according to their true semantics; check timeouts and shard failures before publishing reports.

In Java/Spring Elasticsearch applications, these four bucket aggregations form the foundation for segmentation and time-series reporting. Choose buckets based on business semantics, define boundaries and time zones clearly, and test boundary values to ensure consistent reports.
