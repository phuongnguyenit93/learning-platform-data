# Range Queries on Numbers and Dates with Date Math and Timezones

## 1. When Do You Need a Range Query?

In Elasticsearch, a **range query** selects documents whose value for a field falls within an interval. This is a fundamental query type for scenarios such as:

- Finding products priced between 500,000 and 2,000,000 VND.
- Filtering orders created yesterday in the Vietnam timezone.
- Finding events that occurred within the last 24 hours.
- Retrieving records in the current month or a fiscal quarter.
- Filtering data by deadline, expiration date, or update timestamp.
- Combining time conditions with status, customer, category, and pagination.

This lesson belongs to the **Exact Match Queries** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It connects numeric/date mappings with Query DSL, indexing operations, aggregations, query optimization, data management, and Java/Spring Data Elasticsearch integration.

After this lesson, you will be able to:

1. Choose the right numeric and date types in mappings.
2. Use `gt`, `gte`, `lt`, `lte` and understand inclusive/exclusive bounds.
3. Write date math expressions such as `now-7d/d`, `now/M`, and expressions with an anchor date.
4. Distinguish a rolling 24-hour window from a calendar day in a timezone.
5. Convert local time to UTC using `time_zone`.
6. Avoid bugs caused by precision, date formatting, missing date components, and month boundaries.
7. Verify results with the REST API and design stable test suites.

## 2. Structure of a Range Query

A range query has the form:

~~~json
{
  "query": {
    "range": {
      "price_minor": {
        "gte": 500000,
        "lt": 2000000
      }
    }
  }
}
~~~

Four operators:

| Operator | Meaning | Boundary |
|---|---|---|
| `gt` | Greater than | Strictly greater; excludes boundary value |
| `gte` | Greater than or equal | Greater than or equal; includes boundary |
| `lt` | Less than | Strictly less; excludes boundary value |
| `lte` | Less than or equal | Less than or equal; includes boundary |

Example for a price range from 500,000 to below 2,000,000:

~~~json
{
  "range": {
    "price_minor": {
      "gte": 500000,
      "lt": 2000000
    }
  }
}
~~~

A document priced at exactly 500,000 is included; a document priced at exactly 2,000,000 is excluded.

### 2.1. Why Are Half-Open Intervals Easier to Operate?

A **half-open** interval has the form `[start, end)`: inclusive of the start point and exclusive of the end point.

Example:

~~~text
Day 28/11: [2026-11-28 00:00, 2026-11-29 00:00)
Day 29/11: [2026-11-29 00:00, 2026-11-30 00:00)
~~~

Two consecutive intervals do not overlap and do not miss any instant at the boundary. In Query DSL, this is typically expressed as:

~~~json
{
  "range": {
    "created_at": {
      "gte": "2026-11-28T00:00:00",
      "lt": "2026-11-29T00:00:00"
    }
  }
}
~~~

This is a clean way to query by day, month, accounting period, or data partition. Avoid setting `lte` at the end of the day by guessing `23:59:59.999`, because field precision can be milliseconds or nanoseconds and that approach easily drops the tail fraction of the interval.

## 3. Range Queries on Numeric Types

### 3.1. Choosing the Right Mapping

Common numeric types:

| Type | Range/Characteristics | Example |
|---|---|---|
| `byte` | Signed 8-bit integer | Very small flags/counters |
| `short` | 16-bit integer | Small quantities |
| `integer` | 32-bit integer | Quantities, ages |
| `long` | 64-bit integer | Monetary values in minor units, large numeric IDs |
| `unsigned_long` | Unsigned 64-bit integer | Very large non-negative counters |
| `half_float` | 16-bit float | Approximate values, space saving |
| `float` | 32-bit float | Measurements with decimals |
| `double` | 64-bit float | Wider precision than float |
| `scaled_float` | Float stored via a scale factor | Decimal values with fixed agreed precision |

Example product mapping:

~~~json
{
  "mappings": {
    "properties": {
      "price_minor": { "type": "long" },
      "quantity":    { "type": "integer" },
      "rating":      { "type": "scaled_float", "scaling_factor": 100 }
    }
  }
}
~~~

In this example, money is stored in the **smallest unit** (such as VND or cents per system convention) as an integer. `rating=4.75` with `scaling_factor=100` is stored on the corresponding integer scale. When querying, still pass the business value `4.75`; do not multiply by 100 yourself in Query DSL.

### 3.2. Range on Integers

~~~http
POST /products/_search
Content-Type: application/json

{
  "query": {
    "range": {
      "price_minor": {
        "gte": 500000,
        "lt": 2000000
      }
    }
  }
}
~~~

Common examples:

~~~json
{
  "query": {
    "range": {
      "quantity": {
        "gt": 0,
        "lte": 100
      }
    }
  }
}
~~~

~~~json
{
  "query": {
    "range": {
      "rating": {
        "gte": 4.5
      }
    }
  }
}
~~~

Range queries on floating-point numbers require attention to floating-point representation. If business rules demand exact comparisons for money or decimal thresholds, prefer **integers in minor units** or `scaled_float` with an agreed scaling factor. Do not rely on float comparisons to enforce financial rules requiring absolute precision.

### 3.3. Combining Multiple Numeric Ranges

Example: find in-stock products with price in range and rating meeting a threshold:

~~~json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "available": true } },
        {
          "range": {
            "price_minor": {
              "gte": 500000,
              "lt": 3000000
            }
          }
        },
        {
          "range": {
            "rating": {
              "gte": 4.5
            }
          }
        }
      ]
    }
  }
}
~~~

Conditions inside `bool.filter` must all hold and do not participate in relevance score calculation. This is the right choice for filtering price, quantity, age, dates, or temporal statuses.

### 3.4. Values Not Treated as Numbers

If a numeric value is mapped as `keyword` or `text`, a range query may operate in lexicographical order under some configurations, **not numerical comparison**.

Example string comparison:

~~~text
"100" < "20"   (can be true lexicographically)
100   > 20     (true numerically)
~~~

Do not store prices, quantities, ratings, or timestamps as strings just because the input JSON happens to have quotes. Verify mappings with `GET /{index}/_mapping` and actual field types.

## 4. Range Queries on Dates

### 4.1. How Does Elasticsearch Store Dates?

A `date` field accepts date strings matching the mapping format or epoch millisecond values. During indexing, the value is converted into an integer representing **milliseconds since the Unix epoch**, in UTC. When querying and displaying, Elasticsearch converts values according to the requested format and timezone.

Example:

~~~json
{
  "created_at": "2026-11-29T10:30:00+07:00"
}
~~~

This instant corresponds to:

~~~text
2026-11-29T03:30:00Z
~~~

Both representations are **the exact same instant**. A timezone is merely a way of displaying an instant; it does not change the stored instant.

### 4.2. `date` and `date_nanos` Types

| Type | Precision | When appropriate |
|---|---|---|
| `date` | Millisecond | Orders, update history, creation dates, most application events |
| `date_nanos` | Nanosecond | Data needing to distinguish very close events, certain high-resolution telemetry/logs |

Do not choose `date_nanos` merely because it is “more accurate”. It has a restricted representable date range and different storage/indexing costs; use it only when the data source and queries truly require that resolution. If two events are microseconds apart on a `date` field, they may be rounded to the same millisecond.

### 4.3. Explicit Date Mapping

~~~json
{
  "mappings": {
    "properties": {
      "created_at": {
        "type": "date"
      },
      "updated_at": {
        "type": "date"
      },
      "event_time_nanos": {
        "type": "date_nanos"
      }
    }
  }
}
~~~

The common default for `date` accepts `strict_date_optional_time||epoch_millis`. If a system uses a custom format, declare it explicitly and send matching values. Do not mix arbitrary date strings, epoch seconds, and epoch milliseconds without a strict convention.

**Important note:** a JSON number sent into a `date` field is typically interpreted as **epoch milliseconds**, not a calendar year. If you want to query the year 2026, send the string `"2026"` per a compatible format rather than the number `2026` expecting it to mean the year.

## 5. Date Math: Querying Relative Time

Date math lets you express timestamps relative to `now` or a fixed anchor date.

### 5.1. Syntax

There are two main forms:

~~~text
now-7d/d
2026-11-01||+1M/M
~~~

- `now`: the current instant used by Elasticsearch, in UTC.
- A fixed anchor date must end with `||` before appending operations.
- `+`: add time.
- `-`: subtract time.
- `/`: round down to the time unit.

Examples:

| Expression | Meaning |
|---|---|
| `now` | Current instant |
| `now-24h` | 24 hours back from now |
| `now-7d` | 7 days back from now |
| `now/d` | Round down to the start of the current day |
| `now-1d/d` | Subtract one day, then round down to the start of that day |
| `now/M` | Start of the current month |
| `now-1M/M` | Start of the previous month |
| `now+1d/d` | Start of the next day after adding one day and rounding |
| `2026-11-01||+1M/M` | Take anchor date 2026-11-01, add one month, then round to month start |

### 5.2. Time Units Are Case-Sensitive

| Symbol | Unit |
|---|---|
| `y` | Year |
| `M` | Month |
| `w` | Week |
| `d` | Day |
| `h` or `H` | Hour |
| `m` | Minute |
| `s` | Second |

**Specifically:** uppercase `M` is month, while lowercase `m` is minute. Confusing these two symbols can skew queries vastly from what was intended.

### 5.3. Order of Operations

Date math is evaluated from left to right:

~~~text
now-1d/d
  1. Take now
  2. Subtract one day
  3. Round down to start of day
~~~

It is not equivalent to rounding the current day first and then subtracting one day at every instant or boundary (especially around DST). To cleanly express a calendar day, use `now-1d/d` and specify the appropriate timezone.

### 5.4. Rolling Duration Differs from Calendar Window

These two needs are different:

**Last 24 hours:**

~~~json
{
  "range": {
    "created_at": {
      "gte": "now-24h",
      "lt": "now"
    }
  }
}
~~~

This is a sliding window 24 hours back from the current instant.

**From the start of yesterday to the start of today:**

~~~json
{
  "range": {
    "created_at": {
      "gte": "now-1d/d",
      "lt": "now/d"
    }
  }
}
~~~

This is a calendar-day interval, with boundaries rounded according to the query's timezone. If `time_zone` is omitted, rounding defaults to UTC. For applications displaying dates in local time, specify the timezone explicitly.

## 6. Timezones in Range Queries

### 6.1. UTC and Local Time

Elasticsearch normalizes date-time values to UTC. For example:

~~~text
2026-11-29 00:00:00 in Vietnam (UTC+07:00)
=
2026-11-28 17:00:00 UTC
~~~

If an application sends `2026-11-29T00:00:00` without a timezone, you must know which timezone Elasticsearch will use to interpret the query value. The default is UTC; this can create a 7-hour offset relative to the local day.

There are two clear ways to express it:

**Approach 1 — include the offset directly in the timestamp:**

~~~json
{
  "range": {
    "created_at": {
      "gte": "2026-11-29T00:00:00+07:00",
      "lt": "2026-11-30T00:00:00+07:00"
    }
  }
}
~~~

**Approach 2 — send local time without an offset and declare `time_zone`:**

~~~json
{
  "range": {
    "created_at": {
      "time_zone": "+07:00",
      "gte": "2026-11-29T00:00:00",
      "lt": "2026-11-30T00:00:00"
    }
  }
}
~~~

Both approaches identify the same local day in the example. Pick one consistent convention at the API layer; avoid both attaching an offset to every value and converting again in the application.

### 6.2. What Does `time_zone` Accept?

You can use:

- UTC offsets, such as `+07:00`, `-05:00`.
- IANA timezone names, such as `Asia/Ho_Chi_Minh`, `America/Los_Angeles`.

If a timezone observes daylight saving time (DST), prefer an **IANA zone ID** so the right offset is applied for the queried date. A fixed offset like `-05:00` does not automatically switch to `-04:00` in summer. For Vietnam, which consistently uses UTC+07:00, either `Asia/Ho_Chi_Minh` or `+07:00` can be used.

### 6.3. Does `time_zone` Change `now`?

No. The value `now` is always the current instant according to **UTC system time**. `time_zone` does not make the current clock run in a different timezone.

However, `time_zone` **does affect converting date values and rounding date math**. Therefore:

~~~json
{
  "range": {
    "created_at": {
      "time_zone": "Asia/Ho_Chi_Minh",
      "gte": "now/d",
      "lt": "now+1d/d"
    }
  }
}
~~~

This query retrieves documents in the **current calendar day in Asia/Ho_Chi_Minh**: from local midnight today to local midnight the next day. Boundary values are converted to UTC to compare against the stored date field.

Do not interpret this as “from start of UTC day to start of next UTC day”. If `time_zone` is omitted, day boundaries will be rounded in UTC.

### 6.4. Yesterday in Local Time

~~~json
{
  "query": {
    "range": {
      "created_at": {
        "time_zone": "Asia/Ho_Chi_Minh",
        "gte": "now-1d/d",
        "lt": "now/d"
      }
    }
  }
}
~~~

When run on any day, the interval spans from **00:00 yesterday to before 00:00 today in Vietnam time**. This is a common pattern for daily revenue reports, yesterday's order count, or daily user activity in local time.

If you need a historical report that can be re-run with identical results, pass fixed start/end dates from the application rather than relying on `now`.

## 7. Rounding Rules for `gt`/`gte`/`lt`/`lte` with Date Math

This is an easy source of confusion when range queries use date-only values or expressions with rounding.

Elasticsearch handles date rounding according to the operator:

| Operator | Behavior when value uses rounding |
|---|---|
| `gt` | Rounds up to the first millisecond outside the rounded interval |
| `gte` | Rounds down to the first millisecond of the interval |
| `lt` | Rounds down to the last millisecond before the rounded point |
| `lte` | Rounds up to the last millisecond within the interval |

Example using a month boundary:

~~~json
{
  "range": {
    "created_at": {
      "gte": "2026-11-15||/M",
      "lt": "2026-12-15||/M"
    }
  }
}
~~~

- `gte` rounds the November anchor date down to the **start of November**.
- `lt` rounds the December anchor date down to the **start of December**, then takes the last millisecond before that point.
- The result includes all of November and excludes December.

With the same November anchor date:

~~~text
gt: 2026-11-15||/M
  -> 2026-12-01T00:00:00.000

gte: 2026-11-15||/M
  -> 2026-11-01T00:00:00.000

lt: 2026-11-15||/M
  -> 2026-10-31T23:59:59.999

lte: 2026-11-15||/M
  -> 2026-11-30T23:59:59.999
~~~

This behavior feels counterintuitive if you only read greater-than/less-than operators while ignoring **date rounding**. For day/month queries, the easiest approach to reason about is usually `gte` at the start of the interval and `lt` at the start of the next interval.

## 8. Date Formats and Missing Components

### 8.1. Mapping Format and Query Format

A `date` field can declare formats:

~~~json
{
  "mappings": {
    "properties": {
      "created_at": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      },
      "legacy_date": {
        "type": "date",
        "format": "yyyy-MM-dd HH:mm:ss"
      }
    }
  }
}
~~~

The range query supports a `format` parameter to explicitly specify the format used to parse date values in the query. If omitted, Elasticsearch uses the field mapping's format.

Example:

~~~json
{
  "range": {
    "legacy_date": {
      "format": "yyyy-MM-dd HH:mm:ss",
      "gte": "2026-11-01 00:00:00",
      "lt": "2026-12-01 00:00:00"
    }
  }
}
~~~

Do not send ISO timestamps to a field that only accepts a custom format if the format lacks a compatible option. Check both the mapping and input data.

### 8.2. Avoiding Incomplete Dates

Elasticsearch has default rules for filling in missing date components in range queries. Missing components can be filled with defaults such as month 01, day 01, and end-of-day times depending on which components are missing; the outcome sometimes differs from how a human reader interprets the string.

For example, a year-month value like `2099-12` can be expanded with default components per parser rules. When combined with `gt`, `gte`, `lt`, `lte`, the result also undergoes corresponding rounding.

**Best practice:** pass complete timestamps or explicit date math expressions. If you want to query an entire month, use the starts of the two months:

~~~json
{
  "range": {
    "created_at": {
      "gte": "2026-12-01T00:00:00Z",
      "lt": "2027-01-01T00:00:00Z"
    }
  }
}
~~~

### 8.3. Epoch Seconds and Epoch Milliseconds

A common Unix timestamp in applications may be in **seconds**, whereas Elasticsearch `date` by default interprets numeric values as **milliseconds**. For example:

~~~text
Unix seconds:      1795910400
Unix milliseconds: 1795910400000
~~~

The two numbers differ by a factor of 1,000. If you send epoch seconds into a `date` field without converting, the date can land in 1970 instead of the intended year.

Name variables clearly with units such as `createdAtEpochMillis`; convert in one place and test with known dates. Do not guess units from digit length if the system has multiple data sources.

## 9. Lab: Numeric Ranges, Date Math, and Timezones

This lab uses a dedicated index with synthetic data. Fixed dates enable repeatable result checks; `now` date math is tested separately to check dynamic windows. You need an HTTPS endpoint and an API key with permissions to create indices, write, search, and read mappings/settings.

### 9.1. Setup

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_range_time_005"
~~~

Do not put real API keys in source code, Git, or logs. If an index with the same name already exists, verify ownership and choose a different lab name; do not delete indices of unknown origin.

### 9.2. Create Mapping

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "product_id": { "type": "keyword" },
        "price_minor": { "type": "long" },
        "quantity": { "type": "integer" },
        "rating": {
          "type": "scaled_float",
          "scaling_factor": 100
        },
        "created_at": { "type": "date" },
        "event_time": { "type": "date_nanos" },
        "status": { "type": "keyword" }
      }
    }
  }'
~~~

### 9.3. Write Fixed Data

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-101?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-101",
    "price_minor": 1290000,
    "quantity": 12,
    "rating": 4.75,
    "created_at": "2026-11-29T00:15:00+07:00",
    "event_time": "2026-11-29T00:15:00.123456789+07:00",
    "status": "paid"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-102?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-102",
    "price_minor": 890000,
    "quantity": 3,
    "rating": 4.20,
    "created_at": "2026-11-28T23:50:00+07:00",
    "event_time": "2026-11-28T23:50:00.987654321+07:00",
    "status": "pending"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-103?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-103",
    "price_minor": 450000,
    "quantity": 0,
    "rating": 3.90,
    "created_at": "2026-11-28T00:00:00+07:00",
    "event_time": "2026-11-28T00:00:00.000000001+07:00",
    "status": "cancelled"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-104?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-104",
    "price_minor": 1990000,
    "quantity": 5,
    "rating": 4.95,
    "created_at": "2026-11-29T23:59:59.999+07:00",
    "event_time": "2026-11-29T23:59:59.999999999+07:00",
    "status": "paid"
  }'

curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_refresh" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

If all four write operations succeed, `_count` is expected to be 4. The documents store times with the `+07:00` offset; Elasticsearch converts them to UTC for storage and comparison.

### 9.4. Range on Price

Find prices from 500,000 to below 1,500,000:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "range": {
        "price_minor": {
          "gte": 500000,
          "lt": 1500000
        }
      }
    },
    "_source": ["product_id", "price_minor"],
    "sort": [{"price_minor": "asc"}]
  }'
~~~

Expect **p-101 and p-102**. p-103 is below the threshold; is p-104 greater than or equal to 1,500,000? p-104's price is 1,990,000, so it is excluded.

Test exact boundaries:

~~~json
{
  "query": {
    "range": {
      "price_minor": {
        "gte": 890000,
        "lte": 1290000
      }
    }
  }
}
~~~

Expect p-101 and p-102 because both values sit right on the inclusive endpoints of the interval.

### 9.5. Range on Time: November 28 in UTC+7

Use complete local instants in the query:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "range": {
        "created_at": {
          "gte": "2026-11-28T00:00:00+07:00",
          "lt": "2026-11-29T00:00:00+07:00"
        }
      }
    },
    "_source": ["product_id", "created_at"],
    "sort": [{"created_at": "asc"}]
  }'
~~~

Expect **p-102 and p-103**. p-102 is at 23:50 on Nov 28, p-103 is at exactly 00:00 on Nov 28; p-101 is at the start of Nov 29 so it is outside the interval. p-104 also belongs to Nov 29.

### 9.6. Same Query Using `time_zone`

Replace timestamps with offsets by local times without offsets and specify `time_zone`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "range": {
        "created_at": {
          "time_zone": "Asia/Ho_Chi_Minh",
          "gte": "2026-11-28T00:00:00",
          "lt": "2026-11-29T00:00:00"
        }
      }
    },
    "_source": ["product_id", "created_at"],
    "sort": [{"created_at": "asc"}]
  }'
~~~

The result must match step 9.5: **p-102 and p-103**. If not, check the ingested timestamps, timezone, field mapping, and whether the client converted values before sending.

### 9.7. Try Date Math for Local Day

Current day in Vietnam timezone:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "range": {
        "created_at": {
          "time_zone": "Asia/Ho_Chi_Minh",
          "gte": "now/d",
          "lt": "now+1d/d"
        }
      }
    },
    "_source": ["product_id", "created_at"]
  }'
~~~

Results change depending on the day it is executed. Do not hardcode hit counts of `now` queries into golden tests. Verify the interval was calculated accurately according to the timezone and inspect documents sitting near both boundaries.

Because this interval covers the **entire calendar day**, it can also include documents carrying future timestamps scheduled later in the day. If business rules only want data from the start of the day up to the exact moment the query runs, replace the upper bound with `lte: "now"`; do not use `lt: "now+1d/d"` for that goal.

### 9.8. Comparing Rolling 24 Hours with Calendar Day

Rolling 24 hours:

~~~json
{
  "query": {
    "range": {
      "created_at": {
        "gte": "now-24h",
        "lt": "now"
      }
    }
  }
}
~~~

Yesterday's calendar day in Vietnam:

~~~json
{
  "query": {
    "range": {
      "created_at": {
        "time_zone": "Asia/Ho_Chi_Minh",
        "gte": "now-1d/d",
        "lt": "now/d"
      }
    }
  }
}
~~~

The two queries can return different document counts. One starts exactly 24 hours before execution time; the other starts at local midnight yesterday.

### 9.9. Range on `date_nanos`

The `event_time` field in the lab has nanosecond precision. You can search a narrow interval:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "range": {
        "event_time": {
          "gte": "2026-11-29T00:15:00.123456000+07:00",
          "lt": "2026-11-29T00:15:00.123457000+07:00"
        }
      }
    },
    "_source": ["product_id", "event_time"]
  }'
~~~

Expect p-101 to fall inside this one-microsecond interval. Do not apply millisecond precision assumptions to `date_nanos`; also verify output formatting and precision preserved by JSON/Java clients.

### 9.10. Check Mapping and Clean Up Index

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_mapping?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_count?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Only delete when you are sure this is the lab index you created and no data needs to be kept:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

`DELETE /{index}` deletes the entire index. Do not run on business indices.

## 10. Combining Range with `bool`, `sort`, and Aggregations

### 10.1. Filtering Price and Time Together

~~~json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "paid" } },
        {
          "range": {
            "price_minor": {
              "gte": 500000,
              "lt": 2000000
            }
          }
        },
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
  "sort": [
    { "created_at": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

This pattern filters paid orders within a price range and within November UTC. If a report requires November in local time, replace both timestamps with local points including offsets or declare `time_zone`.

### 10.2. Range Filter Combined with Full-Text

~~~json
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "tai nghe bluetooth"
          }
        }
      ],
      "filter": [
        {
          "range": {
            "price_minor": {
              "gte": 500000,
              "lte": 3000000
            }
          }
        },
        { "term": { "available": true } }
      ]
    }
  }
}
~~~

The `match` part participates in relevance; the range and term conditions in `filter` only narrow the document set. This is a standard approach for product search with price filters.

### 10.3. Date Histogram with Timezone

When aggregating order counts by local day, `date_histogram` also needs a timezone:

~~~json
{
  "size": 0,
  "aggs": {
    "orders_per_local_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "day",
        "time_zone": "Asia/Ho_Chi_Minh"
      }
    }
  }
}
~~~

`calendar_interval: day` buckets by calendar day; `time_zone` determines bucket boundaries. If `fixed_interval: 24h` is used instead, that is a fixed duration interval, which can differ from a calendar day in regions with DST. When reporting by business calendar, typically choose `calendar_interval` and the business timezone.

## 11. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Today's query is off by 7 hours | Sent local time but Elasticsearch assumed UTC | Use ISO offset or `time_zone` |
| Data at exact 00:00 is missed | Used `gt` instead of `gte` at interval start | Use half-open interval `gte` + `lt` |
| End-of-day data is missing | Manually set `lte 23:59:59.999` on a nanosecond field | Use `lt` start of next day |
| Month query is wrong | Confused `M` and `m` or misunderstood rounding | Verify symbols and `gt`/`gte`/`lt`/`lte` rules |
| Date query lands in 1970 | Sent epoch seconds instead of milliseconds | Standardize timestamp units |
| Year-month-only date query returns strange results | Missing date/time components filled with parser defaults | Send complete timestamps or explicit date math |
| Price 1,000,000 does not match | Field mapping is keyword/text | Change schema via new index/reindex to numeric type |
| Float boundary comparison fails | Used float for money or exact thresholds | Use long minor units or `scaled_float` |
| `now/d` query hits wrong local day | Missing `time_zone`, rounded in UTC | Set business timezone |
| `now` results vary between two test runs | `now` is evaluated at request time | Use fixed anchor dates in regression tests |
| Date sort unstable on ties | Missing tie-breaker | Add a unique field to `sort` |
| `date_nanos` query loses sub-second fraction | Client/format preserves only milliseconds | Check serializer precision and mapping |

### 11.1. Sorting and Pagination by Time

When multiple documents share the same `created_at`, sorting solely by date can make their relative order non-deterministic. Add a unique field as a tie-breaker:

~~~json
{
  "sort": [
    { "created_at": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

For deep pagination, consider `search_after` with a deterministic sort instead of increasing `from` too far. If using `date_nanos`, preserve the full precision of the sort value when forwarding `search_after` values.

## 12. Optimization and Operations

### 12.1. Put Ranges in Filter Context

Ranges used to filter price, date, or quantity usually belong in `bool.filter`. They do not need to contribute relevance scores; this expresses the query's intent accurately and can leverage appropriate caching mechanisms.

Do not assume every range query is always cached. Caching depends on the query, segments, cardinality, configuration, and system state.

### 12.2. `now` and the Query Cache

Ranges using `now` change on every execution, so they typically do not share the same caching characteristics as fixed time intervals. For finalized daily reports, compute day boundaries in the application and send fixed timestamps; this makes repeated queries more stable and easier to test.

Do not round days solely for caching if business logic genuinely requires a rolling 24-hour window. Data correctness matters more than forcing a query into the cache.

### 12.3. Avoid Range Queries on `text`/`keyword`

Ranges on `text` or `keyword` compare by term/lexicographical order and can be treated as expensive queries. If you want to filter prices or dates, use properly mapped numeric/date fields. Do not store `"price": "1000000"` as `keyword` and expect range to have numeric meaning.

### 12.4. Index Sort and Time-Series Data

For date-based read workloads, consider appropriate index/data stream organization, rollover, and lifecycle management. Index sorting can help certain query patterns, though it increases indexing cost and must be designed at index creation time. Do not change shard counts or index sorting based on a single isolated range query; benchmark on real data.

### 12.5. A Range Query Is Not a Range Field

Distinguish:

- **Range query:** filters scalar values of fields like `long`, `date`, etc., falling within a range.
- **Range field type:** a field that itself stores an interval, such as `integer_range`, `date_range`, `ip_range`.

Example `date_range` mapping:

~~~json
{
  "mappings": {
    "properties": {
      "booking_window": {
        "type": "date_range"
      }
    }
  }
}
~~~

A document can store:

~~~json
{
  "booking_window": {
    "gte": "2026-11-01T00:00:00Z",
    "lt": "2026-12-01T00:00:00Z"
  }
}
~~~

Range queries on range fields can use `relation`:

- `INTERSECTS`: document range intersects query range (default).
- `CONTAINS`: document range contains the entire query range.
- `WITHIN`: document range lies completely within the query range.

`relation` is for **range field types**, not ordinary scalar `date` fields. Range fields also have specific aggregation limitations; use them only when the domain truly stores an interval such as booking durations, contract validity periods, or IP ranges.

## 13. Java and Spring Data Elasticsearch

In Java, align three things:

1. The `date` field in Elasticsearch has an explicit mapping.
2. Time values in the application have an explicit timezone/instant.
3. Range queries use the exact boundary rules published by the API.

Prefer representing absolute instants with `Instant`; represent business local time with `ZonedDateTime` or `OffsetDateTime` and convert intentionally. Avoid using `LocalDateTime` alone for moments needing an exact instant because it carries no offset/timezone.

Example converting a local business date into two instants:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

LocalDate businessDate = LocalDate.of(2026, 11, 28);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = businessDate.atStartOfDay(zone).toInstant();
Instant end = businessDate.plusDays(1).atStartOfDay(zone).toInstant();
~~~

Then pass `start` and `end` into the range query with `gte` and `lt`. This properly handles calendar days in the timezone, even when the timezone observes DST rules. Do not hardcode adding 86,400 seconds to find the next day in timezones with DST.

Example Query DSL that the Java client/Spring Data should produce equivalently:

~~~json
{
  "range": {
    "created_at": {
      "gte": "2026-11-27T17:00:00Z",
      "lt": "2026-11-28T17:00:00Z"
    }
  }
}
~~~

This is the interval for November 28, 2026 in Vietnam time. In Spring Data Elasticsearch, specific builder APIs vary by library version; inspect the actual query JSON sent and the index mapping. Do not assume Java annotations automatically handle business timezones if a query builder passes offset-less strings.

### 13.1. Java Tests You Should Have

- Exact lower-bound price is included when using `gte`.
- Exact upper-bound price is excluded when using `lt`.
- A timestamp at exact local midnight belongs to the new day, not the previous day.
- Local dates convert to UTC with the correct offset.
- DST days are computed via `ZoneId`, not by hardcoding 24 hours.
- Epoch seconds are not mistakenly sent as epoch milliseconds.
- `date_nanos` does not lose precision during serialization.
- Two documents with identical timestamps have a deterministic sort tie-breaker.

## 14. Self-Check Questions and Exercises

1. What is the difference between `gt`, `gte`, `lt`, and `lte`? Why is `[start,end)` convenient for time pagination?
2. A product has price exactly 2,000,000. Does `gte:500000, lt:2000000` match that document?
3. Why should `float` not be used to store monetary prices requiring exact comparisons?
4. Is a numeric value sent to a `date` field interpreted as epoch seconds or epoch milliseconds?
5. In what order is the expression `now-1d/d` evaluated?
6. Distinguish `now-24h` and `now-1d/d`. When is each used?
7. Why is `M` month while `m` is minute?
8. What does `time_zone: "Asia/Ho_Chi_Minh"` affect in `now/d`? Does it change the instant of `now`?
9. A local day starting at 00:00 UTC+7 corresponds to what UTC instant?
10. Why should an IANA timezone be used instead of a fixed offset for a region with DST?
11. Explain the rounding behavior of `gt` and `gte` when a query includes `/M`.
12. Why can an end-of-day timestamp using `lte 23:59:59.999` miss `date_nanos` data?
13. When should a `date_range` field be used instead of a scalar `date` and range query?
14. Design a Query DSL filtering orders with status `paid`, created last month in Vietnam time, and with amount from 1,000,000 to under 5,000,000.
15. Write a Java test converting `LocalDate` into two instants `start` and `end` in `Asia/Ho_Chi_Minh`; explain why `gte` + `lt` is used.

## 15. Production Checklist for Range Queries

- [ ] Fields are mapped to the proper numeric/date/`date_nanos` types; never use text/keyword for numerically compared data.
- [ ] Price and timestamp units are explicitly documented in the data contract.
- [ ] Monetary values use integers in minor units or `scaled_float` with a fixed convention.
- [ ] Use `gte`/`lt` for half-open intervals where appropriate for business logic.
- [ ] Rolling durations are distinguished from calendar days.
- [ ] Date math uses the correct units, paying attention to `M` vs. `m`.
- [ ] `time_zone` is an offset or IANA ID matching business requirements.
- [ ] Understood that `now` is always the current UTC instant; timezone affects conversions and rounding.
- [ ] Ingested timestamps include explicit offsets or queries specify `time_zone`.
- [ ] Incomplete date strings are avoided unless default parser rules are controlled.
- [ ] Epoch seconds are never confused with epoch milliseconds.
- [ ] Lower bounds, upper bounds, midnight, month-end, and DST (if applicable) have been tested.
- [ ] `date_nanos` is used only when needed and clients preserve its precision.
- [ ] Range filters are placed inside `bool.filter` when not used for relevance scoring.
- [ ] Sorts include a tie-breaker when deterministic pagination is needed.
- [ ] Regression tests use fixed anchor dates; hit counts for `now` are never hardcoded.
- [ ] Actual mappings and query JSON have been verified on the exact Elasticsearch and Spring Data versions.

## 16. Official References

- [Elasticsearch — Range query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-range-query): operators, date math, format, timezone, and rounding.
- [Elasticsearch — Date field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/date): date formats, epoch milliseconds, and UTC storage.
- [Elasticsearch — Date nanos field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/date_nanos): nanosecond precision and range.
- [Elasticsearch — Numeric field types](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/number): numeric types and `scaled_float`.
- [Elasticsearch — Date math](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/common-options): anchors, addition/subtraction, and time units.
- [Elasticsearch — Date range aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-daterange-aggregation): date math, timezones, and half-open bucket intervals.
- [Elasticsearch — Date histogram aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-datehistogram-aggregation): calendar interval, fixed interval, and timezones.
- [Elasticsearch — Range field types](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/range): `integer_range`, `date_range`, and `relation`.

**Key Takeaways:** Writing correct range queries is not just putting down `gte` and `lte`. You must choose the right mapping, explicitly define inclusive/exclusive bounds, distinguish sliding intervals from calendar days, and handle timezones consistently. For day-based queries, the `gte` start-of-interval + `lt` start-of-next-interval pattern is usually easier to verify and avoids boundary bugs compared to constructing end-of-day timestamps manually.
