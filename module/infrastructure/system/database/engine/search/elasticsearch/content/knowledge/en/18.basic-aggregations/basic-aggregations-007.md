# Calendar Interval, Fixed Interval, Time Zones, and Daylight Saving Time

**Chapter:** Basic Aggregations  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Scope:** Grouping time-series data with `date_histogram`; choosing `calendar_interval` or `fixed_interval`; determining bucket boundaries in UTC or local time zones; handling daylight saving time (DST), offsets, intervals without data, and empty buckets. This lesson uses event, order, and operational metric examples while practicing the REST API, sub-aggregations, and Java/Spring Data Elasticsearch integration.

## 1. The Problem: Daily Charts Must Mean What Users Expect

An e-commerce system stores order creation times in a `created_at` field. A dashboard needs to answer:

- How many orders were placed today?
- What is the daily revenue for the month?
- What is the hourly traffic at the New York office?
- How do sales compare by month, quarter, and year?
- Are there days with zero orders that still need to appear on the chart with a value of 0?

Another system logs server events with UTC timestamps. Operations needs request counts every 5 minutes or every 15 minutes regardless of calendar months or days.

All of these questions involve dividing time into **buckets**. However, not all time buckets have the same duration:

- A month has 28, 29, 30, or 31 days.
- A year has 365 or 366 days.
- A local day can have 23 or 25 hours when daylight saving time changes.
- A 15-minute `fixed_interval` represents 15 minutes of elapsed time; if a DST time zone is applied, you still need to check bucket boundaries around the clock transition.

Elasticsearch provides `date_histogram` to group documents by time. The two primary ways to specify intervals are:

- **Calendar interval:** calendar units such as day, week, month, quarter, year; accounts for time zone and DST rules.
- **Fixed interval:** multiples of fixed time units such as 15 minutes, 6 hours, 24 hours; does not represent calendar months or weeks.

Choosing the wrong interval can shift dates on charts, create unwanted empty buckets, or miscalculate metrics when DST starts or ends.

### Learning Objectives

After this lesson, you will be able to:

- Explain how `date_histogram` rounds timestamps down to bucket boundaries.
- Distinguish `calendar_interval` from `fixed_interval`.
- Choose the right interval for daily/monthly reports versus fixed-duration metrics.
- Use `time_zone` with an IANA time zone or UTC offset.
- Explain 23-hour/25-hour days and skipped or repeated local hours during DST transitions.
- Understand the roles of `offset`, `format`, `min_doc_count`, `extended_bounds`, `hard_bounds`, and `missing`.
- Combine `date_histogram` with query filters and sub-aggregations.
- Read `key`, `key_as_string`, `doc_count`, and metrics in responses.
- Build a lab to test DST and avoid display bugs in charts.
- Integrate the aggregation into Java/Spring Data Elasticsearch.

## 2. How Does Date Histogram Partition Documents into Buckets?

`date_histogram` is a bucket aggregation for `date` or `date_nanos` fields. Elasticsearch reads each document's timestamp value, rounds it down to the nearest bucket boundary, and places the document into that bucket.

Example with UTC daily buckets:

~~~text
Document timestamp: 2026-05-12T17:42:00Z
Calendar interval: 1d
Bucket key:         2026-05-12T00:00:00Z
~~~

Documents falling within the same day interval are grouped into one bucket; each bucket can hold sub-aggregations such as total revenue, order count, average latency, or grouping by category.

~~~mermaid
flowchart TD
    A["Document with timestamp"] --> B["Read date field"]
    B --> C["Convert using time_zone if present"]
    C --> D["Round down to bucket boundary"]
    D --> E["Time-keyed bucket"]
    E --> F["doc_count"]
    E --> G["Sub-aggregations: sum, avg, terms..."]
~~~

Example request:

~~~http
POST /orders/_search
{
  "size": 0,
  "aggs": {
    "orders_by_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "1d"
      }
    }
  }
}
~~~

`size: 0` omits the search hits list; the response focuses on aggregations. If `time_zone` is not declared, bucket rounding defaults to UTC.

### 2.1. Bucket Keys and Results

Each bucket typically includes:

| Field | Meaning |
|---|---|
| `key` | Epoch milliseconds timestamp of the bucket boundary |
| `key_as_string` | The same instant formatted as a date/time string |
| `doc_count` | Number of documents belonging to the bucket |
| Sub-aggregation name | Metric or child bucket results computed over documents in the bucket |

Abbreviated response:

~~~json
{
  "aggregations": {
    "orders_by_day": {
      "buckets": [
        {
          "key_as_string": "2026-05-12",
          "key": 1778544000000,
          "doc_count": 18
        },
        {
          "key_as_string": "2026-05-13",
          "key": 1778630400000,
          "doc_count": 25
        }
      ]
    }
  }
}
~~~

The timestamps and counts above only illustrate structure. `key` is the epoch milliseconds instant; `key_as_string` is the display representation. Do not use the display string as the sole unique time key when DST can cause local hours to repeat.

## 3. Calendar Interval: Grouping by Calendar Units

`calendar_interval` is appropriate when business semantics align with the calendar:

- Each local day.
- Each week.
- Each calendar month.
- Each quarter.
- Each year.

Example:

~~~http
POST /orders/_search
{
  "size": 0,
  "aggs": {
    "sales_by_month": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "1M",
        "format": "yyyy-MM"
      }
    }
  }
}
~~~

`1M` is one calendar month. Uppercase `M` distinguishes months from lowercase `m` (minutes) in time expressions.

### 3.1. Common Calendar Intervals

| Unit | Common values | Boundary |
|---|---|---|
| Minute | `minute` or `1m` | Start of each minute |
| Hour | `hour` or `1h` | Start of each hour |
| Day | `day` or `1d` | Start of day in the selected time zone |
| Week | `week` or `1w` | Start of calendar week |
| Month | `month` or `1M` | Start of month |
| Quarter | `quarter` or `1q` | Start of quarter |
| Year | `year` or `1y` | Start of year |

A calendar interval is a single calendar unit. For example, `calendar_interval: "2d"` is invalid; Elasticsearch does not interpret two calendar days as a calendar interval. If you need buckets every 2 days by fixed duration, consider `fixed_interval: "48h"` and understand the bucket boundaries of that choice.

### 3.2. Months, Quarters, and Years Do Not Have Fixed Lengths

A month cannot always be treated as 30 days:

| Calendar period | Possible lengths |
|---|---|
| February | 28 or 29 days |
| April, June, September, November | 30 days |
| January, March, May, July, August, October, December | 31 days |
| Quarter | 90, 91, or 92 days |
| Year | 365 or 366 days |

If a dashboard displays monthly revenue, use `calendar_interval: "1M"`. Using `fixed_interval: "30d"` produces 30-day slices rather than calendar months.

### 3.3. When to Choose Calendar Interval?

- Financial reports by day/month/quarter/year.
- Sales dashboards by local day.
- Operational metrics viewed by local shift or workday.
- Weekly/monthly reports whose boundaries must follow the organization's calendar.

If a requirement says "per day," clarify whether that means UTC day, store time zone day, or user time zone day. Saying "day" alone is not enough to determine bucket boundaries.

## 4. Fixed Interval: Grouping by Fixed Durations

`fixed_interval` is used when partitioning time into intervals of fixed SI duration:

- 30 seconds.
- 5 minutes.
- 15 minutes.
- 6 hours.
- 24 hours.
- 30 days.

Example grouping requests every 15 minutes:

~~~http
POST /http-logs/_search
{
  "size": 0,
  "aggs": {
    "requests_every_15_minutes": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "15m"
      }
    }
  }
}
~~~

### 4.1. Fixed Interval Units

| Unit | Example | Length |
|---|---|---:|
| Millisecond | `500ms` | 500 ms |
| Second | `30s` | 30 seconds |
| Minute | `5m` | 300 seconds |
| Hour | `6h` | 21,600 seconds |
| Day | `1d` or `24h` | 86,400 seconds |

Fixed intervals support multiples of these duration units. They do not support month/quarter/year units because those periods do not have a fixed number of seconds. Expressions like `2w` are not supported fixed time units in `date_histogram`.

### 4.2. Fixed 24 Hours Is Not a Calendar Day

In UTC, `fixed_interval: "24h"` creates 86,400-second intervals. A calendar day in a DST time zone can span 23 or 25 hours. Therefore:

- "Revenue per local day" generally requires `calendar_interval`.
- "Every 86,400-second window" requires `fixed_interval` and should usually bucket in UTC when exact duration is required.
- "Every 15 minutes by local wall clock" requires careful verification of time zone/DST behavior and how missing or repeated hours should be handled.

When using a `time_zone` with DST, adjusting bucket boundaries to the time zone can still give a bucket near a clock transition a different actual duration from its neighbors. Elasticsearch documentation notes an example where `fixed_interval: "12h"` can produce an 11-hour bucket on the morning DST begins. Thus, when exact elapsed duration is required, bucket in UTC; when local calendar time is required, use `calendar_interval` and test transition days.

### 4.3. When to Choose Fixed Interval?

- Latency or throughput metrics over 5/15/60-minute windows.
- Monitoring requiring comparison across equal-duration windows.
- Event stream analysis at fixed second/minute/hour intervals.
- Rate calculations over fixed-length time windows.

## 5. Calendar vs. Fixed: Choosing by Business Question

| Question | Typical right choice | Reason |
|---|---|---|
| Monthly revenue | `calendar_interval: "1M"` | Follows calendar months |
| Daily orders at New York store | `calendar_interval: "1d"` + store time zone | Follows local days, handles DST |
| Requests every 5 minutes | `fixed_interval: "5m"` | 5-minute windows |
| Average CPU every 15 minutes UTC | `fixed_interval: "15m"` | Fixed duration interval, UTC |
| Total events per quarter | `calendar_interval: "1q"` | Follows calendar quarters |
| Group events into 30-day buckets from fixed anchor | `fixed_interval: "30d"` | 30 days = 720 hours, not a calendar month |

Selection rules:

1. If the unit in the question is calendar day/month/quarter/year, prefer `calendar_interval`.
2. If the unit is seconds/minutes/hours or an exact number of hours/days, prefer `fixed_interval`.
3. If local days are needed, determine the time zone before choosing the interval.
4. If unchanging elapsed duration is needed, bucket in UTC and format in the display layer.
5. Do not change the interval solely so buckets fit on screen without checking metric semantics.

~~~mermaid
flowchart TD
    A["Need to group time-series data"] --> B{"Calendar unit?"}
    B -- "Day / week / month / quarter / year" --> C["calendar_interval"]
    B -- "Minutes / hours / 24h / 30d" --> D["fixed_interval"]
    C --> E{"Local clock time?"}
    D --> F{"Exact SI duration needed?"}
    E -- "Yes" --> G["IANA time_zone + test DST"]
    E -- "No" --> H["UTC or business time zone"]
    F -- "Yes" --> I["Bucket in UTC"]
    F -- "No / need local clock" --> J["time_zone + test DST"]
~~~

## 6. Time Zones: Bucket Boundaries Do Not Default to User Time

Elasticsearch stores date-times in UTC. Without `time_zone`, `date_histogram` rounds buckets in UTC.

Example event:

~~~text
2026-05-01T00:30:00Z
~~~

In Vietnam, that instant is 07:30 on 2026-05-01. If a dashboard needs buckets by Vietnam day, specify `time_zone`:

~~~http
POST /events/_search
{
  "size": 0,
  "aggs": {
    "events_by_vietnam_day": {
      "date_histogram": {
        "field": "@timestamp",
        "calendar_interval": "1d",
        "time_zone": "Asia/Ho_Chi_Minh",
        "format": "yyyy-MM-dd"
      }
    }
  }
}
~~~

`time_zone` affects how timestamps are rounded into buckets and how `key_as_string` is formatted; it does not rewrite stored document timestamps.

### 6.1. IANA Time Zones vs. UTC Offsets

You can use:

- IANA time zone IDs: `Asia/Ho_Chi_Minh`, `America/New_York`, `Europe/Berlin`.
- UTC offsets: `+07:00`, `-05:00`, `+01:00`.

Prefer IANA time zones when business logic belongs to a geographic region whose historical or policy-based DST rules may change. A fixed offset only expresses a static difference from UTC; it will not automatically switch from `-05:00` to `-04:00` when DST starts.

Vietnam currently uses UTC+07:00 and does not observe DST. For Vietnamese reports, `Asia/Ho_Chi_Minh` expresses geographic intent more clearly than `+07:00`, especially when configurations are reused across regions.

### 6.2. Aggregation Time Zone Differs from Query Filter Time Zone

Each section has its own responsibility:

- `date_histogram.time_zone`: determines bucket boundaries and rounding during grouping.
- `range.time_zone`: interprets date/time values inside a `range` query in the specified time zone when needed.

If a query filter specifies a UTC instant with suffix `Z` or an explicit offset, the instant is already unambiguous. If the application sends local date-time strings without an offset, configure `time_zone` in the `range` query or convert to UTC instants before sending.

Example filtering May 1 in Vietnam time using a time-zone-aware range query:

~~~http
POST /events/_search
{
  "query": {
    "range": {
      "@timestamp": {
        "gte": "2026-05-01T00:00:00",
        "lt": "2026-05-02T00:00:00",
        "time_zone": "Asia/Ho_Chi_Minh"
      }
    }
  },
  "aggs": {
    "by_local_day": {
      "date_histogram": {
        "field": "@timestamp",
        "calendar_interval": "1d",
        "time_zone": "Asia/Ho_Chi_Minh"
      }
    }
  }
}
~~~

The filter range uses an inclusive lower bound `gte` and exclusive upper bound `lt`. This half-open notation avoids constructing end-of-day timestamps like `23:59:59.999` and is safer when timestamp precision changes.

## 7. Daylight Saving Time (DST): Days May Not Have 24 Hours

Some regions shift clocks seasonally:

- When DST begins, clocks jump forward; an interval of local wall-clock time does not exist.
- When DST ends, clocks fall back; an interval of local wall-clock time occurs twice.

This is not a timestamp bug. It is the time zone's calendar rule.

### 7.1. A 23-Hour Day

In `America/New_York`, DST begins on 2026-03-08. Clocks jump from 01:59:59 EST to 03:00:00 EDT; times from 02:00 to just before 03:00 do not exist on the local clock.

A calendar day in that time zone has an actual elapsed span of 23 hours:

~~~text
Local start: 2026-03-08 00:00 -05:00
Local end:   2026-03-09 00:00 -04:00
Elapsed:     23 hours
~~~

With `calendar_interval: "1d"` and `time_zone: "America/New_York"`, the day bucket still runs from local midnight to local midnight. That bucket contains only 23 hours of UTC time.

### 7.2. A 25-Hour Day

In `America/New_York`, DST ends on 2026-11-01. Clocks roll back from 01:59:59 EDT to 01:00:00 EST; times from 01:00 to 01:59 occur twice.

A calendar day in that time zone has 25 actual hours:

~~~text
Local start: 2026-11-01 00:00 -04:00
Local end:   2026-11-02 00:00 -05:00
Elapsed:     25 hours
~~~

### 7.3. Calendar Hours Can Skip or Repeat Local Hours

When grouping with `calendar_interval: "1h"` in a DST time zone:

- The day DST starts has no bucket for the skipped local hour.
- The day DST ends can have two buckets with the same local hour/minute but different UTC offsets.

Example of two instants:

| UTC instant | New York local time |
|---|---|
| 2026-11-01T05:30:00Z | 01:30 EDT (-04:00) |
| 2026-11-01T06:30:00Z | 01:30 EST (-05:00) |

The two events share the same local hour/minute label yet are distinct instants. If `format` is only `yyyy-MM-dd HH:mm`, both can display the identical string `2026-11-01 01:00`. To distinguish them, include the UTC offset in `format`, such as `yyyy-MM-dd HH:mm Z`, and always retain the epoch milliseconds `key`.

### 7.4. Do Not Use a Fixed Offset to Simulate DST

If you set `time_zone: "-05:00"` year-round, buckets will always use `-05:00`, even during the months when the region switches to `-04:00`. To follow DST rules, specify an IANA time zone such as `America/New_York`.

### 7.5. Fixed Intervals Also Need Testing Around DST When a Time Zone Is Set

Fixed intervals express fixed SI units and do not understand calendar months or weeks. However, `time_zone` still participates in aligning bucket boundaries. In a DST time zone, a bucket near the transition may have a different actual length from adjacent buckets; Elasticsearch documentation cites an example where `fixed_interval: "12h"` yields an 11-hour bucket when clocks spring forward.

If the problem requires exact time windows in seconds:

- Bucket in UTC.
- Use `fixed_interval`.
- Convert keys to local time in the presentation layer after calculation.

If the problem requires reporting by local calendar day:

- Use `calendar_interval`.
- Use an IANA `time_zone`.
- Accept 23/25-hour day lengths and document them in charts and downstream logic.

## 8. Offset: Shifting Bucket Boundaries

The `offset` parameter shifts the start time of buckets. For example, instead of grouping days from midnight to midnight, a store might want its business day to start at 06:00.

~~~http
POST /orders/_search
{
  "size": 0,
  "aggs": {
    "business_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "1d",
        "time_zone": "Asia/Ho_Chi_Minh",
        "offset": "+6h",
        "format": "yyyy-MM-dd HH:mm"
      }
    }
  }
}
~~~

With this configuration, daily buckets begin at 06:00 in the chosen time zone. `offset` is applied after time zone adjustments.

### 8.1. Offsets Fit Work Shifts and Business Days

Examples:

| Business rule | Suggested configuration |
|---|---|
| Business day starts at 06:00 | `calendar_interval: "1d", offset: "+6h"` |
| Daily report starts at 04:00 | `calendar_interval: "1d", offset: "+4h"` |
| Night shift starts at 20:00 | Can use `offset: "+20h"`, but boundary cases must be tested |

`offset` is not a time zone and does not replace DST. It simply shifts bucket boundaries by a duration.

### 8.2. Large Offsets Can Create Unpredictable Boundaries

An offset longer than the interval can push buckets into another day or month; with calendar intervals of varying month lengths, results need even more careful testing. Do not use large offsets as a makeshift way to define a complex financial calendar when requirements involve business days, holidays, or custom fiscal calendars.

For special fiscal calendars, consider creating a normalized business-date field at ingest time or using a dedicated calendar dimension for clear rules.

## 9. Empty Buckets, Extended Bounds, and Hard Bounds

By default, `date_histogram` returns buckets from the first timestamp with a document to the last timestamp with a document. For time-series dashboards, we often want days without data to still appear with `doc_count: 0`.

### 9.1. `min_doc_count: 0`

~~~http
POST /orders/_search
{
  "size": 0,
  "aggs": {
    "orders_by_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "1d",
        "time_zone": "Asia/Ho_Chi_Minh",
        "min_doc_count": 0
      }
    }
  }
}
~~~

`min_doc_count: 0` allows returning empty buckets between the bounds determined by the data. If the first or last days have no documents, `min_doc_count: 0` alone is not enough to extend the histogram beyond the observed data range.

### 9.2. `extended_bounds` to Generate Leading/Trailing Buckets

~~~http
POST /orders/_search
{
  "size": 0,
  "query": {
    "range": {
      "created_at": {
        "gte": "2026-05-01T00:00:00+07:00",
        "lt": "2026-06-01T00:00:00+07:00"
      }
    }
  },
  "aggs": {
    "orders_by_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "1d",
        "time_zone": "Asia/Ho_Chi_Minh",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-05-01T00:00:00+07:00",
          "max": "2026-05-31T00:00:00+07:00"
        }
      }
    }
  }
}
~~~

With `min_doc_count: 0`, `extended_bounds` can generate empty buckets from the specified start day to end day, even if no documents exist on those days.

**Important:** `extended_bounds` does not filter documents. The `range` query above determines which documents enter the aggregation. `extended_bounds` only extends the range of generated buckets.

### 9.3. `hard_bounds` to Cap Buckets

`hard_bounds` restricts generated buckets to the specified range. It is useful when a query has a wide range or data contains anomalous timestamps, preventing too many buckets outside the reporting window.

~~~json
{
  "date_histogram": {
    "field": "created_at",
    "calendar_interval": "1d",
    "time_zone": "Asia/Ho_Chi_Minh",
    "min_doc_count": 0,
    "extended_bounds": {
      "min": "2026-05-01T00:00:00+07:00",
      "max": "2026-05-31T00:00:00+07:00"
    },
    "hard_bounds": {
      "min": "2026-05-01T00:00:00+07:00",
      "max": "2026-05-31T00:00:00+07:00"
    }
  }
}
~~~

Differences:

| Parameter | Role |
|---|---|
| `extended_bounds` | Extends bucket range even when no documents are present |
| `hard_bounds` | Prevents generating buckets outside the bounded range |
| Query `range` | Filters input documents before the aggregation runs |

Do not use `hard_bounds` as a replacement for a `range` query when you need to restrict source data. A document outside the bounds can still be in the query hits even though it is not represented in the capped buckets.

### 9.4. `missing`: Handling Documents Without Timestamps

By default, documents without a value in the `date` field are skipped by `date_histogram`. You can assign a fallback value:

~~~http
POST /events/_search
{
  "size": 0,
  "aggs": {
    "events_by_day": {
      "date_histogram": {
        "field": "occurred_at",
        "calendar_interval": "1d",
        "missing": "2000-01-01"
      }
    }
  }
}
~~~

Documents missing `occurred_at` will be counted in the bucket containing 2000-01-01. Use this only when the fallback date has business meaning; otherwise, injecting a synthetic date can distort reports.

## 10. Query Filters and Date Histogram Operate Independently

The query selects the document set first. The aggregation then groups those selected documents.

~~~http
POST /orders/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "paid"
          }
        },
        {
          "range": {
            "created_at": {
              "gte": "2026-05-01T00:00:00+07:00",
              "lt": "2026-06-01T00:00:00+07:00"
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "paid_orders_by_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "1d",
        "time_zone": "Asia/Ho_Chi_Minh",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-05-01T00:00:00+07:00",
          "max": "2026-05-31T00:00:00+07:00"
        },
        "aggs": {
          "revenue": {
            "sum": {
              "field": "total_amount"
            }
          },
          "average_order_value": {
            "avg": {
              "field": "total_amount"
            }
          }
        }
      }
    }
  }
}
~~~

Each daily bucket has:

- `doc_count`: number of paid orders.
- `revenue.value`: total order value for the day.
- `average_order_value.value`: average value.

Note: `extended_bounds` can create empty daily buckets, and metrics like `sum`/`avg` on empty buckets typically return `null` or `0` depending on the metric and response; applications should handle them according to metric semantics rather than blindly converting every missing value to `0` if that misrepresents business reality.

## 11. Sub-Aggregations: Further Analysis Inside Each Time Bucket

A `date_histogram` can contain child bucket aggregations or metric aggregations.

### 11.1. Revenue by Day and Category

~~~http
POST /orders/_search
{
  "size": 0,
  "query": {
    "range": {
      "created_at": {
        "gte": "2026-05-01T00:00:00+07:00",
        "lt": "2026-06-01T00:00:00+07:00"
      }
    }
  },
  "aggs": {
    "by_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "1d",
        "time_zone": "Asia/Ho_Chi_Minh"
      },
      "aggs": {
        "by_category": {
          "terms": {
            "field": "category",
            "size": 10
          },
          "aggs": {
            "category_revenue": {
              "sum": {
                "field": "total_amount"
              }
            }
          }
        }
      }
    }
  }
}
~~~

The response structure is:

~~~text
by_day
  buckets[]
    key_as_string
    doc_count
    by_category
      buckets[]
        key
        doc_count
        category_revenue.value
~~~

This example returns revenue per category within each day. Mind the `size` limit on the `terms` sub-aggregation; `size: 10` returns at most 10 category buckets per `terms` rules, not a guarantee of listing every category.

### 11.2. Hourly Latency Metrics

~~~http
POST /http-logs/_search
{
  "size": 0,
  "query": {
    "range": {
      "@timestamp": {
        "gte": "2026-05-01T00:00:00Z",
        "lt": "2026-05-02T00:00:00Z"
      }
    }
  },
  "aggs": {
    "latency_by_hour": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "1h",
        "time_zone": "UTC"
      },
      "aggs": {
        "avg_latency": {
          "avg": {
            "field": "latency_ms"
          }
        },
        "p95_latency": {
          "percentiles": {
            "field": "latency_ms",
            "percents": [95]
          }
        }
      }
    }
  }
}
~~~

This is an example of UTC hourly metrics. In monitoring systems, keep `time_zone` and `interval` consistent across dashboards, alerts, and reports to avoid comparing windows of unequal lengths.

## 12. Formatting and Reading Bucket Results

### 12.1. `format` Controls Display Output

~~~http
POST /orders/_search
{
  "size": 0,
  "aggs": {
    "by_month": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "1M",
        "time_zone": "Asia/Ho_Chi_Minh",
        "format": "yyyy-MM"
      }
    }
  }
}
~~~

`format` changes `key_as_string`; it does not alter the instant or document timestamp. If omitted, Elasticsearch uses the first date format in the field mapping.

### 12.2. Keep `key` for Machine Processing

Recommended practice:

- Use `key` for sorting, matching, and storing stable timestamps.
- Use `key_as_string` for display.
- Use `doc_count` and sub-aggregation values to render data.

When DST ends, two buckets can share the same local hour/minute yet have different `key` values. If the UI only uses a `yyyy-MM-dd HH:mm` string, the two buckets can look identical. Include the time zone offset in `format` or use `key` to differentiate them.

## 13. Lab 1 — Comparing Calendar Interval and Fixed Interval

**Environment:** Development/staging Elasticsearch with permissions to create indices and search. Use Kibana Dev Tools or a REST client. The `events-time-lab` index is solely for this lab.

### Step 1 — Create Index and Mapping

~~~http
PUT /events-time-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "event_id": {
        "type": "keyword"
      },
      "event_type": {
        "type": "keyword"
      },
      "region": {
        "type": "keyword"
      },
      "occurred_at": {
        "type": "date"
      },
      "amount": {
        "type": "double"
      }
    }
  }
}
~~~

### Step 2 — Index Events Around Both DST Transitions

In New York, DST in 2026 starts on March 8 and ends on November 1. The data below stores UTC timestamps:

~~~http
POST /events-time-lab/_bulk
{"index":{"_id":"spring-1"}}
{"event_id":"spring-1","event_type":"purchase","region":"ny","occurred_at":"2026-03-08T06:30:00Z","amount":100}
{"index":{"_id":"spring-2"}}
{"event_id":"spring-2","event_type":"purchase","region":"ny","occurred_at":"2026-03-08T07:30:00Z","amount":150}
{"index":{"_id":"spring-3"}}
{"event_id":"spring-3","event_type":"refund","region":"ny","occurred_at":"2026-03-08T08:30:00Z","amount":20}
{"index":{"_id":"fall-1"}}
{"event_id":"fall-1","event_type":"purchase","region":"ny","occurred_at":"2026-11-01T05:30:00Z","amount":200}
{"index":{"_id":"fall-2"}}
{"event_id":"fall-2","event_type":"purchase","region":"ny","occurred_at":"2026-11-01T06:30:00Z","amount":250}
{"index":{"_id":"fall-3"}}
{"event_id":"fall-3","event_type":"refund","region":"ny","occurred_at":"2026-11-01T07:30:00Z","amount":30}
~~~

Check the Bulk response and refresh:

~~~http
POST /events-time-lab/_refresh
GET /events-time-lab/_count
~~~

Expect six documents if all items succeeded.

### Step 3 — Group by New York Calendar Day on DST Start Day

~~~http
POST /events-time-lab/_search
{
  "size": 0,
  "query": {
    "range": {
      "occurred_at": {
        "gte": "2026-03-08T00:00:00-05:00",
        "lt": "2026-03-09T00:00:00-04:00"
      }
    }
  },
  "aggs": {
    "by_local_day": {
      "date_histogram": {
        "field": "occurred_at",
        "calendar_interval": "1d",
        "time_zone": "America/New_York",
        "format": "yyyy-MM-dd HH:mm Z"
      }
    }
  }
}
~~~

The interval from midnight on March 8 to midnight on March 9 in New York is 23 hours long. All three spring documents fall into one local day bucket.

### Step 4 — Group by New York Calendar Hour on DST Start Day

~~~http
POST /events-time-lab/_search
{
  "size": 0,
  "query": {
    "range": {
      "occurred_at": {
        "gte": "2026-03-08T00:00:00-05:00",
        "lt": "2026-03-09T00:00:00-04:00"
      }
    }
  },
  "aggs": {
    "by_local_hour": {
      "date_histogram": {
        "field": "occurred_at",
        "calendar_interval": "1h",
        "time_zone": "America/New_York",
        "format": "yyyy-MM-dd HH:mm Z",
        "min_doc_count": 0
      }
    }
  }
}
~~~

Observe the buckets:

- `spring-1` at 01:30 EST falls in the `01:00 -0500` bucket.
- `spring-2` at 03:30 EDT falls in the `03:00 -0400` bucket.
- There is no `02:00` hour bucket because that local hour does not exist on the DST transition day.

### Step 5 — Group by New York Calendar Day on DST End Day

~~~http
POST /events-time-lab/_search
{
  "size": 0,
  "query": {
    "range": {
      "occurred_at": {
        "gte": "2026-11-01T00:00:00-04:00",
        "lt": "2026-11-02T00:00:00-05:00"
      }
    }
  },
  "aggs": {
    "by_local_day": {
      "date_histogram": {
        "field": "occurred_at",
        "calendar_interval": "1d",
        "time_zone": "America/New_York",
        "format": "yyyy-MM-dd HH:mm Z"
      }
    }
  }
}
~~~

This local day spans 25 hours. All three fall documents fall into the same day bucket.

### Step 6 — Observe the 01:00 Hour Appearing Twice

~~~http
POST /events-time-lab/_search
{
  "size": 0,
  "query": {
    "range": {
      "occurred_at": {
        "gte": "2026-11-01T00:00:00-04:00",
        "lt": "2026-11-02T00:00:00-05:00"
      }
    }
  },
  "aggs": {
    "by_local_hour": {
      "date_histogram": {
        "field": "occurred_at",
        "calendar_interval": "1h",
        "time_zone": "America/New_York",
        "format": "yyyy-MM-dd HH:mm Z",
        "min_doc_count": 0
      }
    }
  }
}
~~~

The two `01:00` buckets have different offsets:

- `01:00 -0400`: the first hour (EDT).
- `01:00 -0500`: the second hour (EST).

Their epoch milliseconds `key` values differ. If `format` omits the time zone offset, the UI could show two buckets with identical labels and cause confusion.

### Step 7 — Test Fixed Interval in UTC

~~~http
POST /events-time-lab/_search
{
  "size": 0,
  "query": {
    "range": {
      "occurred_at": {
        "gte": "2026-03-08T00:00:00-05:00",
        "lt": "2026-03-09T00:00:00-04:00"
      }
    }
  },
  "aggs": {
    "fixed_6h_utc": {
      "date_histogram": {
        "field": "occurred_at",
        "fixed_interval": "6h",
        "time_zone": "UTC",
        "format": "yyyy-MM-dd HH:mm Z"
      }
    }
  }
}
~~~

Buckets are split on 6-hour UTC boundaries rather than New York midnight. This is the right choice when fixed elapsed-time windows are wanted.

### Step 8 — Test Offset for Business Day

~~~http
POST /events-time-lab/_search
{
  "size": 0,
  "aggs": {
    "business_day": {
      "date_histogram": {
        "field": "occurred_at",
        "calendar_interval": "1d",
        "time_zone": "Asia/Ho_Chi_Minh",
        "offset": "+6h",
        "format": "yyyy-MM-dd HH:mm"
      }
    }
  }
}
~~~

Observe buckets starting at 06:00 Vietnam time. Because the lab data originates from New York, this is only a configuration illustration; in production, time zone and offset must match the source's business calendar.

### Step 9 — Clean Up the Lab Index

~~~http
DELETE /events-time-lab
~~~

Delete only a test index you created in a development environment after confirming no data needs to be kept.

## 14. Java and Spring Data Elasticsearch Integration

### 14.1. Entities Should Declare Date Fields with the Proper Type

Example entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

import java.time.Instant;

@Document(indexName = "events")
public class EventDocument {
    @Id
    private String id;

    @Field(type = FieldType.Date)
    private Instant occurredAt;

    @Field(type = FieldType.Keyword)
    private String eventType;

    @Field(type = FieldType.Double)
    private Double amount;

    // constructors/getters/setters omitted
}
~~~

`Instant` represents an absolute point on the timeline. If the domain needs to preserve the user's original time zone or offset, store an additional zone ID or separate metadata; do not expect `Instant` to retain a local time zone.

### 14.2. Sending Date Histograms with the Elasticsearch Java API Client

The REST request structure remains a clear reference:

~~~json
{
  "size": 0,
  "aggs": {
    "events_by_day": {
      "date_histogram": {
        "field": "occurred_at",
        "calendar_interval": "1d",
        "time_zone": "Asia/Ho_Chi_Minh",
        "format": "yyyy-MM-dd"
      }
    }
  }
}
~~~

With the Java API Client, aggregation builders can express the same structure:

~~~java
// PSEUDOCODE: enum/builder names depend on the Elasticsearch Java API Client version.
DateHistogramAggregation histogram = DateHistogramAggregation.of(h -> h
    .field("occurred_at")
    .calendarInterval(CalendarInterval.Day)
    .timeZone("Asia/Ho_Chi_Minh")
    .format("yyyy-MM-dd")
);

SearchRequest request = SearchRequest.of(s -> s
    .index("events")
    .size(0)
    .aggregations("events_by_day", Aggregation.of(a -> a.dateHistogram(histogram)))
);
~~~

This Java snippet is illustrative pseudocode, not guaranteed to compile verbatim across all versions. Enum names, how `DateHistogramAggregation` is created, `CalendarInterval` types, and how responses are read depend on the generated client version. Verify the API of your project's dependency and the serialized JSON request.

### 14.3. Spring Data Elasticsearch

Spring Data Elasticsearch provides `ElasticsearchOperations`, `NativeQuery`, and aggregation abstractions. How date histograms are built and bucket responses are read changes across Spring Data and Elasticsearch Java Client versions.

A clean architecture:

1. Service receives date range, time zone, and interval type from business logic.
2. Validator permits only intervals on an allowlist (e.g., `1d`, `1M`, `15m`, `1h`).
3. Query builder constructs a `range` filter with clear time boundaries.
4. Aggregation builder constructs `date_histogram` with the matching calendar/fixed interval and time zone.
5. Response mapper reads `key`, `key_as_string`, `doc_count`, and sub-aggregations.
6. API response converts buckets into DTOs for charts.

Never accept arbitrary time zones, intervals, or index names from clients if they could cause overly wide queries or out-of-scope data access.

### 14.4. DTO for Charts

Example application-defined DTO:

~~~java
import java.time.Instant;
import java.math.BigDecimal;

public record TimeBucket(
    Instant key,
    String label,
    long documentCount,
    BigDecimal metricValue
) {}
~~~

Keep `key` as an `Instant` for machine processing; `label` is the string formatted in the UI time zone. With DST, `label` should include an offset or enough information to distinguish repeated hours.

## 15. Performance and Operations

### 15.1. Bound the Time Range

A per-minute `date_histogram` over one year can create hundreds of thousands of buckets if bounds are expanded indiscriminately. Therefore:

- Filter the time range with a `range` query.
- Choose an interval suited to the data span.
- Do not set overly wide `extended_bounds` when `min_doc_count: 0`.
- Set `hard_bounds` when you need to cap generated buckets.
- Watch `search.max_buckets` and the total bucket count of the entire aggregation tree.

### 15.2. Match Interval to Chart Resolution

There is no need to return per-minute buckets for a 12-month chart if the UI is only a few hundred pixels wide. Choose a larger interval or use `auto_date_histogram` when letting Elasticsearch pick intervals automatically to cap bucket counts is acceptable. If exact calendar semantics (such as each calendar month) are needed, keep an explicit `calendar_interval` instead of auto selection.

### 15.3. Avoid Scripts When Mappings Suffice

If a field already has type `date` and time zones/boundaries can be handled by `date_histogram`, do not write runtime scripts just to split dates or hours. Scripts can increase cost and complicate caching and governance. Use runtime fields only when purposeful data transformation is genuinely needed and changing mappings/ingestion immediately is not feasible.

### 15.4. Clock Synchronization

Ingestion hosts, applications, and Elasticsearch nodes must synchronize time using a reliable NTP source. Clock skew can place events into wrong buckets, especially when data arrives from multiple regions or is processed by event time.

### 15.5. Event Time vs. Ingestion Time

Distinguish:

- **Event time:** when the event actually occurred.
- **Ingestion time:** when Elasticsearch received/indexed the document.

If a dashboard measures business activity, usually use event time. If a dashboard measures ingestion delay or pipeline health, you may need both fields. Do not reuse a single timestamp field for both meanings.

## 16. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Orders fall into the previous day | Aggregation is using UTC | Set `time_zone` to the store's or user's time zone |
| Monthly report has sliding 30-day buckets | Used fixed `30d` instead of calendar month | Use `calendar_interval: "1M"` |
| `calendar_interval: "2d"` is rejected | Calendar interval supports only single calendar units | Use `fixed_interval` if 48h is needed |
| DST day has 23/25 hours | Local time zone rules | Use `calendar_interval` for calendar days and test DST |
| Missing `02:00` hour on DST start day | That local hour does not exist | Keep UTC timestamps and understand time zone transitions |
| Two `01:00` buckets appear on DST end day | Local hour repeats twice | Format with UTC offset and keep bucket `key` |
| Fixed interval has unusual bucket near DST | DST time zone affects boundaries | If exact elapsed time is required, bucket in UTC |
| Missing leading/trailing empty buckets | `extended_bounds` not configured | Use `min_doc_count: 0` and `extended_bounds` |
| Buckets still contain documents outside bounds | Mistook `extended_bounds` for a filter | Add a `range` query; use `hard_bounds` if capping buckets is needed |
| Daily buckets start at the wrong hour | Missing or wrong `time_zone`/`offset` | Check `time_zone` and `offset` |
| Two hours share the same chart label | Format omitted UTC offset during repeated DST hour | Include offset in label or use epoch `key` |
| Documents without a date disappear from aggregation | Missing values skipped by default | Check ingestion or use `missing` purposefully |
| Too many buckets or aggregation rejected | Wide bounds, overly small interval, deep sub-aggregations | Restrict range, widen interval, simplify aggregation tree |

## 17. Self-Check Questions

1. What does `date_histogram` do to a timestamp before assigning the document to a bucket?
2. How does `calendar_interval: "1M"` differ from `fixed_interval: "30d"`?
3. Why is `calendar_interval: "2d"` invalid?
4. When should you use `fixed_interval: "15m"`?
5. If `time_zone` is omitted, which time zone does Elasticsearch round in?
6. How does an IANA time zone differ from a fixed UTC offset?
7. Does `date_histogram.time_zone` modify the timestamp stored in documents?
8. How many hours can a DST start day contain? How many hours can a DST end day contain?
9. Why can `01:30` occur twice in a time zone?
10. How do you distinguish two buckets that share the same local hour label?
11. Why do fixed intervals with a DST time zone still require testing around clock changes?
12. How does `offset` change bucket boundaries?
13. What are the roles of `min_doc_count: 0` and `extended_bounds`?
14. Why does `extended_bounds` not replace a `range` query?
15. How does `hard_bounds` differ from `extended_bounds`?
16. In what situation can `missing` distort a report?
17. How are query `range` time zone and `date_histogram` aggregation `time_zone` two separate settings?
18. Why should dashboards retain epoch milliseconds `key` alongside `key_as_string`?

### Scenario Exercise

A retail system has stores in Vietnam, New York, and Berlin. The dashboard needs to display:

- Revenue by each store's local day.
- Revenue by calendar month.
- Average request latency over 5-minute UTC windows.
- Hourly traffic comparison in New York on DST start/end days.
- Days with zero orders must still appear with value 0.

Design:

1. Mapping for `created_at`, `event_time`, `ingested_at`, and `amount`.
2. Calendar/fixed interval for each chart.
3. IANA time zones for the three regions.
4. Range filters using inclusive lower bound and exclusive upper bound.
5. `min_doc_count`, `extended_bounds`, and `hard_bounds` for the monthly chart.
6. Label format with offset to distinguish repeated hours.
7. Rules for handling 23/25-hour days when computing rates/averages.
8. Test data around DST and missing timestamps.
9. Bucket and time-range limits to protect the cluster.

Explain why you cannot use the same `fixed_interval` for all reports and assume every day has 24 hours.

## 18. References

- [Date histogram aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-datehistogram-aggregation) — calendar/fixed intervals, time zones, DST, offsets, bounds, `missing`, and bucket keys.
- [Date field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/date) — how dates are stored and parsed.
- [Date range query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-range-query) — filtering by time and time zone.
- [Histogram aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-histogram-aggregation) — understanding `min_doc_count`, `extended_bounds`, and `hard_bounds` in bucket aggregations.
- [Time units](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/api-conventions#time-units) — duration units used in the API.

**Completion criteria:** Learners choose `calendar_interval` for calendar units and `fixed_interval` for fixed durations; configure `time_zone`/`offset` properly; explain how DST creates 23/25-hour days and skipped/repeated local hours; use bounds and empty buckets; run the REST API lab independently; and design Java/Spring DTOs that preserve both instants and local labels without losing time zone information.
