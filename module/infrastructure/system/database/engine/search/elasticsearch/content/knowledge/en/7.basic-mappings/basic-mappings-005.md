# `date`, `date_nanos`, Time Formats, and Time Zones in Elasticsearch

In Elasticsearch, time appears across many business domains: document publication dates, log timestamps, access events, transaction histories, sensor readings, and indexing times. Choosing the wrong field type or misinterpreting time zones can cause an event to fall into the wrong day, a time-range filter to miss documents, sorting results to lose precision, or daily statistics not to match business reports.

This lesson belongs to the **Basic Mappings** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It provides the foundation for indexing documents, searching with Query DSL, filtering and sorting results, computing time-based aggregations, analyzing logs, optimizing queries, and integrating Elasticsearch from Java/Spring Data Elasticsearch.

After this lesson, you can:

1. Distinguish `date` and `date_nanos` by precision, value range, memory/cost, and feature limitations.
2. Configure `format` when declaring mappings, and understand `strict_date_optional_time`, `strict_date_optional_time_nanos`, `epoch_millis`, and `epoch_second`.
3. Convert accurately between ISO 8601 strings with offsets, UTC, local time zones, and epoch timestamps.
4. Write `range` queries by local date, understanding `time_zone`, `now`, date math, and half-open intervals `[start, end)`.
5. Use `date_histogram` by day/hour aligned with time zones, and recognize the impact of daylight saving time (DST).
6. Inspect sample data via the REST API and choose suitable date types in Java/Spring Boot.

> **Scope:** Examples are compatible with common Elasticsearch 8.19/9.x APIs on self-managed/Elastic Cloud Hosted. Always verify the version and deployment type you are using. Result numbers in this lesson are expected outcomes for lab data, not performance benchmarks.

## 1. Understanding a "Point in Time" Before Writing a Mapping

An event occurring at **09:30 on 29/11/2026 in Vietnam** can be represented in different ways:

```text
2026-11-29T09:30:00+07:00   -- Vietnam time, with offset
2026-11-29T02:30:00Z        -- Same instant in UTC
2026-11-29T09:30:00         -- Missing timezone info: easily misinterpreted
2026-11-29                  -- Date only, does not specify time of day
```

The letter `Z` means UTC+00:00 offset; `+07:00` means local time is seven hours ahead of UTC. The first two strings describe the **same instant**. The third string lacks an offset/zone; when parsing dates in Elasticsearch, **proactively supply the time zone** when business semantics refer to local time, instead of expecting the parser to guess the zone from where the user sent the request.

Distinguish three concepts:

| Concept | Question Answered | Example | Suitable Storage Approach |
|---|---|---|---|
| **Instant** / absolute point in time | At which moment on the timeline did the event occur? | `2026-11-29T02:30:00Z` | `date` / `date_nanos` |
| **Local date/time** / local calendar time | What did the clock and calendar at that place show? | `2026-11-29 09:30` | Convert to instant with a defined zone/offset; optionally store zone name if needed |
| **Time zone** / timezone rules | How much +/- UTC at that time, and is there a DST transition? | `Asia/Ho_Chi_Minh`, `America/New_York` | Usually stored alongside a zone ID when local calendar reconstruction is needed; `date` itself does not store timezone names |

An **offset** like `+07:00` only tells the difference from UTC at a given moment. An **IANA time zone ID** like `America/New_York` also contains daylight saving/standard time transition rules. If history or appointments need to preserve the meaning "9:00 AM in New York," keeping only a fixed offset may not be enough.

## 2. `date` and `date_nanos`: Both Store Instants, With Different Precision

Elasticsearch does not have a `Date` type in JSON. Date fields accept time strings matching the mapping, or numeric values interpreted according to epoch formats. Elasticsearch normalizes instants to UTC and uses an integer representation to serve filtering, sorting, and analysis.

| Criterion | `date` | `date_nanos` |
|---|---|---|
| Indexing precision | **Milliseconds** (1 ms = 10⁻³ s) | **Nanoseconds** (1 ns = 10⁻⁹ s) |
| Internal representation | `long` integer, milliseconds since Unix epoch | `long` integer, nanoseconds since Unix epoch |
| Time range | Much wider, including before 1970 and far into the future within supported limits | Approximately **1970 to 2262** due to `long` limits at nanosecond resolution |
| Default format | `strict_date_optional_time||epoch_millis` | `strict_date_optional_time_nanos||epoch_millis` |
| 1-nanosecond difference | Does not preserve nanosecond resolution in indexed value | Can represent, filter, and sort at nanosecond resolution |
| Aggregations | Typically processed at millisecond resolution per API definition | **Aggregations remain limited to millisecond resolution**; this limit also affects transforms |
| Typical scenarios | Publication times, orders, application logs, created/updated timestamps | Telemetry, high-rate traces/events, timestamps needing sub-millisecond distinction |

### 2.1. How to Choose

**Choose `date`** when data has millisecond or coarser precision, such as articles, business records, order histories, and update timestamps. This is the default choice for most Java/Spring Data Elasticsearch applications.

**Choose `date_nanos`** when you genuinely need to distinguish events separated only by microseconds or nanoseconds, and timestamps always fall within the range supported by this type. Before choosing, verify **whether the data source actually measures nanoseconds**: appending nine decimal digits to timestamps from a millisecond-resolution clock does not create more accurate information.

**Do not use `date_nanos` just to "be more accurate"** if business requirements do not call for it: narrower date range, large-number handling concerns, aggregation/transform limitations, client compatibility, and management overhead. Calendar/hour grouping operations still follow separate calendar/aggregation rules.

### 2.2. Easily Confused Limitations

- Both `date` and `date_nanos` represent **instants**, and do not automatically retain the original time zone. To display as at the origin, you need the zone ID/offset at the application layer or configured in query/aggregation APIs.
- `_source` normally retains the **input value** of the document, whereas `fields`/sort/doc values can be **reformatted** according to the mapping. Do not infer that Elasticsearch only stores UTC text just because you see an old string in `_source`.
- In a `date_nanos` mapping, an **integer in `epoch_millis` format** is still **milliseconds**, and does not become nanoseconds just because of the field name.
- When retrieving sort values of `date_nanos`, Elasticsearch can return values in **nanoseconds since epoch**, which are very large; JavaScript `Number` may not accurately represent every nanosecond at this scale. When passing through JSON/JS systems, choose a controlled string format or appropriate 64-bit integer handling.
- Elastic documentation warns that **decimal numeric values** for `date_nanos` can lose precision in some cases. Prefer ISO 8601 timestamp strings with 9 fractional second digits when preserving nanoseconds.

## 3. Time Formats and Parsing Rules

### 3.1. Default Formats

When `format` is not declared, Elasticsearch uses:

```json
{
  "date_field": {
    "type": "date",
    "format": "strict_date_optional_time||epoch_millis"
  },
  "nanos_field": {
    "type": "date_nanos",
    "format": "strict_date_optional_time_nanos||epoch_millis"
  }
}
```

This illustrates **field property configurations**, which will be placed inside `mappings.properties` in the lab step.

| Format | Typical Valid Examples | Meaning |
|---|---|---|
| `strict_date_optional_time` | `2026-11-29`, `2026-11-29T09:30:00+07:00` | ISO date/datetime with strict date components; time part may be omitted |
| `strict_date_optional_time_nanos` | `2026-11-29T09:30:00.123456789+07:00` | ISO datetime supporting fractional seconds down to nanosecond resolution |
| `epoch_millis` | `0`, `1000`, `1795948200000` | **Milliseconds** since `1970-01-01T00:00:00Z` |
| `epoch_second` | `0`, `1` | **Seconds** since the same epoch; requires declaring the format for fields accepting seconds |
| Custom pattern | `yyyy/MM/dd HH:mm:ss XXX` | Custom format, e.g. `2026/11/29 09:30:00 +07:00` |

**Do not assume a 10-digit epoch number is milliseconds.** A `179...` timestamp around 10 digits is currently usually epoch **seconds**, whereas around 13 digits is usually epoch **milliseconds**, but digit length is not a guaranteed standard. Enforce the format explicitly at the data source and in the mapping. When a field uses the default format, a JSON number like `1000` is interpreted in **milliseconds**, i.e., `1970-01-01T00:00:01Z`, not the 1000th second.

### 3.2. Multiple Formats Using `||`

`format` can contain multiple options separated by `||`. Elasticsearch tries the formats in order when parsing; the **first format** is also used as the output formatting basis for APIs returning date values based on the mapping.

Example:

```http
PUT /mapping_format_lab
{
  "mappings": {
    "properties": {
      "event_at": {
        "type": "date",
        "format": "strict_date_optional_time||yyyy/MM/dd HH:mm:ss XXX||epoch_millis"
      }
    }
  }
}
```

Values like `2026-11-29T02:30:00Z`, `2026/11/29 09:30:00 +07:00`, and valid epoch milliseconds can all be parsed onto the same timeline. Because the first format is `strict_date_optional_time`, date data returned by formatting APIs can appear in ISO form even if the original document used `/`.

**Avoid enabling too many unnecessary formats**: they increase the chance of accepting ambiguous inputs and make error explanations harder. For new systems, prefer normalizing to ISO 8601 with offset at the ingest boundary, using one clear format and adding epoch only if genuinely needed.

### 3.3. `yyyy`, `MM`, `dd` Patterns and Common Mistakes

Custom formats are based on Java date-time pattern symbols:

| Symbol | Common Meaning | Example |
|---|---|---|
| `yyyy` | Calendar year (*year-of-era*) | `2026` |
| `MM` | Two-digit month | `11` |
| `dd` | Day of month | `29` |
| `HH` | 24-hour clock hour | `09`, `23` |
| `mm` | Minute | `30` |
| `ss` | Second | `45` |
| `SSS` | Fractional second, three digits | `123` |
| `XXX` | ISO-style UTC offset | `+07:00` or `Z` |

Distinguish **`MM` for month** and **`mm` for minute**. In many cases, `YYYY` relates to **week-based year**, which differs from `yyyy` on days near year boundaries; do not use `YYYY-MM-dd` to represent ordinary calendar dates. For weeks, understand ISO week-year rules and differences between built-in formatters and custom formatters.

**`strict` differs from `lenient`.** The `strict_date_optional_time` format requires date parts to have the expected length/position, reducing the chance of the parser interpreting random numeric strings as years when paired with epoch formats. For system-controlled data, prefer strict formats, reject incomplete values, and route errors back to the data producer.

### 3.4. Time Zone When Input Strings Lack an Offset

The two strings below are **not equivalent** if business logic expects Vietnam time:

```text
2026-11-29T09:30:00Z          -- 09:30 UTC
2026-11-29T09:30:00+07:00     -- 02:30 UTC
```

If you pass `2026-11-29T09:30:00` without an offset into a date field, Elasticsearch cannot know which city's time you mean. Handle this on the producer side (typically using `ZonedDateTime` or `OffsetDateTime`) to convert to an instant/ISO string with offset before indexing.

For date-only values like `2026-11-29`, determine the business meaning. If it is a **birth date** or a calendar date label not tied to an instant, storing a `date` field may work for date-based filtering provided a representation convention is agreed upon; do not automatically assume it means "midnight in every timezone." A separate `business_date` field of type `keyword`/`date` can also be stored as needed to preserve calendar semantics.

## 4. Lab — Creating a Mapping With Both `date` and `date_nanos`

Practice in **Kibana Dev Tools → Console** with an account permitted to create indices, write, and query. Use only the lab indices created below; do not run delete or mapping-change operations on production data.

### 4.1. Create the Event Index

```http
PUT /event_time_lab
{
  "mappings": {
    "properties": {
      "event_id": {
        "type": "keyword"
      },
      "message": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "occurred_at": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      },
      "measured_at_nanos": {
        "type": "date_nanos",
        "format": "strict_date_optional_time_nanos||epoch_millis"
      }
    }
  }
}
```

Explanation:

- `occurred_at` is used for calendar queries, display, and standard aggregations.
- `measured_at_nanos` stores measurement timestamps that may need sub-millisecond comparisons.
- `category` uses `keyword` for `term`/`terms aggregation`; `message` uses `text` for full-text search.
- `format` is explicitly declared to clarify epoch units and ISO string acceptance.

Check the mapping:

```http
GET /event_time_lab/_mapping
```

### 4.2. Write Sample Data Across Two UTC Days and Local Days

```http
PUT /event_time_lab/_doc/1?refresh=wait_for
{
  "event_id": "e1",
  "message": "Sự kiện đầu ngày tại Việt Nam",
  "category": "web",
  "occurred_at": "2026-11-29T00:30:00+07:00",
  "measured_at_nanos": "2026-11-29T00:30:00.123456789+07:00"
}

PUT /event_time_lab/_doc/2?refresh=wait_for
{
  "event_id": "e2",
  "message": "Sự kiện sát nửa đêm UTC",
  "category": "api",
  "occurred_at": "2026-11-28T23:50:00Z",
  "measured_at_nanos": "2026-11-28T23:50:00.000000001Z"
}

PUT /event_time_lab/_doc/3?refresh=wait_for
{
  "event_id": "e3",
  "message": "Sự kiện chiều tại Việt Nam",
  "category": "web",
  "occurred_at": "2026-11-29T18:00:00+07:00",
  "measured_at_nanos": "2026-11-29T18:00:00.000000002+07:00"
}

PUT /event_time_lab/_doc/4?refresh=wait_for
{
  "event_id": "e4",
  "message": "Sự kiện sang ngày kế tiếp tại Việt Nam",
  "category": "api",
  "occurred_at": "2026-11-30T00:30:00+07:00",
  "measured_at_nanos": "2026-11-30T00:30:00.000000003+07:00"
}
```

`refresh=wait_for` waits for one refresh cycle so documents can be found before running searches. This choice suits a lab; in high-volume ingest streams, waiting for refresh per document can increase write latency.

**Conversion table of sample data:**

| ID | Time in `occurred_at` | Same Instant in UTC | Date in `Asia/Ho_Chi_Minh` |
|---|---|---|---|
| `e1` | `2026-11-29T00:30+07:00` | `2026-11-28T17:30Z` | 29/11 |
| `e2` | `2026-11-28T23:50Z` | `2026-11-28T23:50Z` | 29/11 |
| `e3` | `2026-11-29T18:00+07:00` | `2026-11-29T11:00Z` | 29/11 |
| `e4` | `2026-11-30T00:30+07:00` | `2026-11-29T17:30Z` | 30/11 |

Observation: the first three events fall on **29/11 in Vietnam time**, whereas their UTC dates span both **28/11** and **29/11**. On the same set of timestamps, daily reports can produce different bucket counts when changing time zones.

## 5. Time-Range Queries: `gte`, `lt`, and `time_zone`

### 5.1. Prefer Half-Open Intervals `[start, end)`

In daily reporting, we typically need all events from the start of a day up to **just before the start of the next day**:

\[
\text{start} \le t < \text{end}
\]

Using `gte` and `lt` avoids manually picking the "last minute/second/nanosecond of the day," which depends on `date` vs. `date_nanos` precision.

Example fetching events on **29/11/2026 in Vietnam time**, with explicit offset in the input:

```http
GET /event_time_lab/_search
{
  "query": {
    "range": {
      "occurred_at": {
        "gte": "2026-11-29T00:00:00+07:00",
        "lt": "2026-11-30T00:00:00+07:00"
      }
    }
  },
  "sort": [
    {
      "occurred_at": {
        "order": "asc"
      }
    }
  ]
}
```

**Expected result:** `e1`, `e2`, `e3` in ascending chronological order; **without `e4`**. The corresponding UTC boundary is from `2026-11-28T17:00:00Z` to before `2026-11-29T17:00:00Z`.

### 5.2. Using the `time_zone` Parameter in `range`

When a client sends **local time strings without an offset**, you can specify the zone at the query level:

```http
GET /event_time_lab/_search
{
  "query": {
    "range": {
      "occurred_at": {
        "time_zone": "Asia/Ho_Chi_Minh",
        "gte": "2026-11-29T00:00:00",
        "lt": "2026-11-30T00:00:00"
      }
    }
  }
}
```

The result is also the first three documents. Elasticsearch converts the query time values to UTC according to `time_zone`. You can use `+07:00` offset when appropriate, but an **IANA zone ID** is advantageous in regions with DST because timezone rules change with the calendar.

**Do not apply the offset twice.** If the client already supplies `2026-11-29T00:00:00+07:00`, that bound already specifies an instant. When using `time_zone` to interpret offsetless inputs, standardize the API contract at the application layer and add boundary tests.

### 5.3. `now` and Date Math

Elasticsearch supports expressions such as:

| Expression | How to Read It |
|---|---|
| `now` | Current system instant |
| `now-24h` | 24 hours ago by elapsed duration |
| `now-7d/d` | 7 days ago rounded to day, using the query's zone rules if present |
| `now/d` | Start of current day according to applicable rounding/zone rules |
| `now+1d/d` | Start of next day according to how the expression is rounded |
| `2026-11-29||/d` | Round to day from the given date anchor |

Example fetching the **current day in Vietnam time**:

```http
GET /event_time_lab/_search
{
  "query": {
    "range": {
      "occurred_at": {
        "time_zone": "Asia/Ho_Chi_Minh",
        "gte": "now/d",
        "lt": "now+1d/d"
      }
    }
  }
}
```

**Key point:** `now` always represents the current instant in UTC; the `time_zone` parameter **does not change `now` itself**. However, it **affects how `now/d` is interpreted and rounded** to the day in the specified time zone. A query `gte: "now-24h"` covers the **last 24 hours**, not necessarily "yesterday" on the user's calendar.

In regions with daylight saving time, a calendar day can be **23 or 25 hours** long. To query "today," pick the business time zone and convert the **start of the current day** and **start of the next day** to UTC; do not blindly assume every day has exactly 86,400 seconds.

### 5.4. Omitted Date Components

A value `2026-11` is not equivalent to a complete instant. When using range queries with incomplete dates, Elasticsearch applies rules to **fill missing components** and **round according to `gt`/`gte`/`lt`/`lte`**. These rules can lead to ranges different from what you expect.

Good practice: to represent a business day or month, have the application **explicitly compute start and end boundaries**, using `gte` for the start of the interval and `lt` for the start of the next interval. When dynamic intervals are needed, test all cases around year boundaries, DST, and different formats.

## 6. Daily Aggregations: UTC Differs From Local Date

`date_histogram` groups documents into time buckets; buckets are computed from timestamps on the UTC timeline, but can be **aligned to a business time zone** using `time_zone`.

### 6.1. Group by UTC Day

```http
GET /event_time_lab/_search
{
  "size": 0,
  "aggs": {
    "events_per_utc_day": {
      "date_histogram": {
        "field": "occurred_at",
        "calendar_interval": "day",
        "time_zone": "UTC"
      }
    }
  }
}
```

Expected: bucket **2026-11-28 UTC** has `doc_count=2` (`e1`, `e2`); bucket **2026-11-29 UTC** has `doc_count=2` (`e3`, `e4`).

### 6.2. Group by Vietnam Day

```http
GET /event_time_lab/_search
{
  "size": 0,
  "aggs": {
    "events_per_vn_day": {
      "date_histogram": {
        "field": "occurred_at",
        "calendar_interval": "day",
        "time_zone": "Asia/Ho_Chi_Minh",
        "format": "yyyy-MM-dd"
      }
    }
  }
}
```

Expected:

| `key_as_string` | `doc_count` | Events |
|---|---:|---|
| `2026-11-29` | 3 | `e1`, `e2`, `e3` |
| `2026-11-30` | 1 | `e4` |

In a bucket, `key` is the bucket start time in epoch milliseconds, while `key_as_string` is the formatted string. `format: "yyyy-MM-dd"` controls **how the date is displayed**, not the underlying timestamp. `time_zone` controls **bucket boundaries**. Running an aggregation does not modify `_source` or indexed data.

### 6.3. `calendar_interval` and `fixed_interval`

| Property | `calendar_interval` | `fixed_interval` |
|---|---|---|
| Purpose | Group by calendar: day, week, month, quarter, year | Group by fixed absolute duration |
| Examples | `day`, `1M`, `week` | `24h`, `12h`, `30m` |
| Length | Can vary by calendar/DST, e.g., 28–31 day months | Fixed duration interval |
| Scenario | Revenue reports by **local day** | Telemetry monitoring in **30-minute** windows |

Do not use `calendar_interval: "2d"` because calendar intervals only support a **single unit** (e.g., `day`); if a fixed 48-hour window is needed, use `fixed_interval: "48h"`. For "each local calendar day," `calendar_interval: "day"` with an IANA zone expresses intent more clearly than `fixed_interval: "24h"`.

Example half-hour buckets:

```http
GET /event_time_lab/_search
{
  "size": 0,
  "aggs": {
    "every_30m": {
      "date_histogram": {
        "field": "occurred_at",
        "fixed_interval": "30m",
        "time_zone": "Asia/Ho_Chi_Minh",
        "min_doc_count": 1
      }
    }
  }
}
```

### 6.4. DST and Special Day Boundaries

Vietnam currently uses `Asia/Ho_Chi_Minh` (UTC+07:00) with no DST transitions, so a typical civil day is 24 hours long. However, `America/New_York` observes DST: the day springing forward to daylight time can be **23 hours**, and the day falling back to standard time can be **25 hours**. Transition dates and statutory rules can change, so use **zone names** for local-calendar business logic.

Example computing reports for New York:

```http
GET /event_time_lab/_search
{
  "size": 0,
  "aggs": {
    "local_day": {
      "date_histogram": {
        "field": "occurred_at",
        "calendar_interval": "day",
        "time_zone": "America/New_York"
      }
    }
  }
}
```

Elasticsearch relies on time zone rules when determining day starts. When debugging, do not naively subtract `key` values between every pair of day buckets and expect the difference to always equal 86,400,000 ms.

## 7. Sorting, Display, and Precision With `date_nanos`

### 7.1. Distinguishing `_source`, `fields`, and Sort Values

```http
GET /event_time_lab/_search
{
  "query": {
    "match_all": {}
  },
  "size": 10,
  "sort": [
    {
      "measured_at_nanos": {
        "order": "asc"
      }
    }
  ],
  "fields": [
    {
      "field": "occurred_at",
      "format": "strict_date_optional_time"
    },
    {
      "field": "measured_at_nanos",
      "format": "strict_date_optional_time_nanos"
    }
  ]
}
```

With the lab data, events are sorted in ascending instant order. Inspect `_source`, `fields`, and `sort` together in the response:

- `_source` usually reflects the original JSON, including the offset strings sent by the client—except under special source configurations like **synthetic `_source`**.
- `fields` retrieves values according to the mapping and requested `format`. `strict_date_optional_time_nanos` displays fractional seconds down to nanoseconds if the value has that precision.
- Numeric `sort` values for `date_nanos` are represented by default at **nanoseconds since epoch** resolution, unlike `epoch_millis` when inputting numbers into the field. Do not confuse these two interfaces.

Try a pair of events separated by exactly **one nanosecond**:

```http
PUT /event_time_lab/_doc/nano-a?refresh=wait_for
{
  "event_id": "nano-a",
  "category": "precision",
  "message": "Sự kiện A",
  "occurred_at": "2026-11-29T10:00:00.123456789+07:00",
  "measured_at_nanos": "2026-11-29T10:00:00.123456789+07:00"
}

PUT /event_time_lab/_doc/nano-b?refresh=wait_for
{
  "event_id": "nano-b",
  "category": "precision",
  "message": "Sự kiện B",
  "occurred_at": "2026-11-29T10:00:00.123456790+07:00",
  "measured_at_nanos": "2026-11-29T10:00:00.123456790+07:00"
}

GET /event_time_lab/_search
{
  "query": {
    "term": { "category": "precision" }
  },
  "sort": [
    {
      "measured_at_nanos": { "order": "asc" }
    }
  ],
  "fields": [
    {
      "field": "measured_at_nanos",
      "format": "strict_date_optional_time_nanos"
    },
    {
      "field": "occurred_at",
      "format": "strict_date_optional_time"
    }
  ]
}
```

**Expected:** `measured_at_nanos` distinguishes the two instants 1 ns apart; `occurred_at` at **millisecond** resolution does not preserve the nanosecond difference between the two input values. Do not rely on `date` to guarantee unique ordering for multiple events within the same millisecond; add a tie-breaker such as ID or sequence if business logic requires it.

### 7.2. Aggregation Limitations on `date_nanos`

Elasticsearch stores `date_nanos` at nanosecond resolution, but official documentation states that **aggregations still process at millisecond resolution**, and transforms are also subject to related limits. Therefore:

- Sorting/ranging on `date_nanos` is suitable when sub-ms precision is required.
- A `date_histogram` by millisecond or by day is **not** a way to prove the system has separate buckets for individual nanoseconds.
- If you need to analyze nanosecond-difference distributions or ultra-fine calculations, identify analysis tools and metrics that actually support this resolution, and test explicitly on the running Elasticsearch version.

## 8. Java/Spring Boot: Avoiding Unit and Temporal Type Errors

Elasticsearch Java API Client and Spring Data Elasticsearch work with JSON, so choosing data types in the Java layer directly affects mapping quality.

| Java Type | Representation | Recommendation |
|---|---|---|
| `Instant` | Absolute moment on the UTC timeline | Best fit for `createdAt`, `occurredAt`, log/event timestamps |
| `OffsetDateTime` | Date-time with a specific offset | Useful when receiving ISO data with offset; normalize to `Instant` when needed |
| `ZonedDateTime` | Date-time with IANA timezone rules | Use when local rules/DST matter |
| `LocalDateTime` | Date-time **without offset/zone** | Do not pass directly into Elasticsearch as an instant if timezone is unknown |
| `LocalDate` | Calendar date only | Fits a "date" business value; requires timezone convention when converting to instant |
| `long` epoch | Integer timestamp | Must explicitly name/contract whether seconds, milliseconds, or nanoseconds |

### 8.1. Converting Vietnam Time to UTC in Java

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

LocalDateTime localEvent = LocalDateTime.of(2026, 11, 29, 9, 30);
ZonedDateTime zoned = localEvent.atZone(businessZone);
Instant occurredAt = zoned.toInstant();
System.out.println(occurredAt); // 2026-11-29T02:30:00Z

LocalDate businessDay = LocalDate.of(2026, 11, 29);
Instant from = businessDay.atStartOfDay(businessZone).toInstant();
Instant until = businessDay.plusDays(1).atStartOfDay(businessZone).toInstant();
// Use [from, until) to query an entire day in the business time zone.
```

In regions with DST, a `LocalDateTime` can be **non-existent** (skipped hour) or **ambiguous** (repeated hour). When a system accepts appointments/local times, establish an explicit policy for those cases rather than relying on library defaults.

### 8.2. Do Not Confuse Epoch Seconds, Millis, and Nanos

```java
Instant timestamp = Instant.parse("2026-11-29T02:30:00Z");
long epochMillis = timestamp.toEpochMilli();
long epochSeconds = timestamp.getEpochSecond();

// Preserve full nanosecond part with Instant; do not blindly multiply milliseconds.
Instant precise = Instant.parse("2026-11-29T02:30:00.123456789Z");
System.out.println(precise.getNano()); // 123456789
```

In REST JSON, if the mapping uses `epoch_millis`, pass `epochMillis`; if a partner system sends seconds, convert with integer overflow checks or explicitly declare `epoch_second`. Do not pass `getEpochSecond()` directly into a default `date` field and expect it to be interpreted as seconds.

### 8.3. Spring Data Elasticsearch Tips

With Spring Data Elasticsearch, fields holding business instants typically use `Instant` and explicit mapping declarations, for example:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

@Document(indexName = "learning_events")
public class LearningEvent {
    @Id
    private String id;

    @Field(type = FieldType.Date)
    private Instant occurredAt;

    // Constructors/getters/setters omitted to focus on mapping.
}
```

When `date_nanos` is needed, check the Spring Data version, support for `FieldType.Date_Nanos` (if available), and serializer/converter formats matching the actual dependencies. In production, consult the Spring Boot/Spring Data/Elasticsearch compatibility matrix, confirm output JSON has the right offset/unit, and run integration tests against a real running cluster to verify round-trips.

## 9. Changing Mapping After Data Has Been Indexed

Field types generally **cannot be changed directly** on an existing field, such as from `date` to `date_nanos` or vice versa via `PUT /{index}/_mapping`. When type, format, or semantics must change, you normally must:

1. Create a next-generation index with the exact mapping.
2. Normalize or convert source data; for ISO values missing offsets, resolve the business zone.
3. `_reindex` into the new index (optionally with an ingest pipeline/transformation script as required).
4. Compare document counts and **contents**, boundary queries, sorting, and `date_histogram` across multiple time zones.
5. Sync new data written during reindexing; check consistency before switching aliases.
6. Switch read/write aliases via the **Aliases API**, then monitor errors and results; keep a tested rollback/recovery plan.

`_reindex` **does not automatically copy all mappings/settings** to the destination index. Switching an alias can be an atomic cluster-state update, but it **does not guarantee** that writes occurring during migration have been fully transferred.

Example creating a new index with nanosecond resolution:

```http
PUT /event_time_lab_v2
{
  "mappings": {
    "properties": {
      "event_id": { "type": "keyword" },
      "message": { "type": "text" },
      "category": { "type": "keyword" },
      "occurred_at": {
        "type": "date_nanos",
        "format": "strict_date_optional_time_nanos||epoch_millis"
      }
    }
  }
}
```

**Note:** If old data in `occurred_at` was indexed as `date`, the original nanoseconds may no longer exist in normalized data (depending on `_source` and the source pipeline). Switching to `date_nanos` does not automatically restore lost precision. Records with timestamps outside 1970–2262 may be incompatible with the target type.

## 10. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `mapper_parsing_exception` when indexing a time string | String does not match `format`, invalid date, or missing required part | Inspect input, use ISO 8601 with offset, verify against `GET /{index}/_mapping` |
| Searching by Vietnam date misses start-of-day records | Query uses **UTC midnight** boundaries instead of Vietnam midnight | Compute `start/end` in `Asia/Ho_Chi_Minh` or use `range.time_zone` |
| Timestamp shifted by 7 hours | Local time string interpreted as UTC, or zone conversion applied twice | Normalize producer with `ZonedDateTime/OffsetDateTime`, inspect `Z` and `+07:00` |
| Date is 29/11 in `_source`, but histogram bucket falls on 28/11 UTC | Bucketed in UTC while input data has local offset | Add `date_histogram.time_zone` matching the business zone |
| Numeric epoch yields 1970 or far-future dates | Confused **seconds** and **milliseconds** | Verify unit at source and `epoch_millis/epoch_second` mapping |
| `date_nanos` rejects very old timestamps | Outside roughly 1970–2262 | Use `date` if wide date range matters more than nanosecond precision |
| Two events 1 ns apart share the same timestamp in `date` | `date` only has millisecond resolution | Use `date_nanos` or a sequence ID when genuinely needed |
| Aggregations on `date_nanos` do not distinguish individual nanoseconds | Millisecond resolution limit of aggregations | Use another analysis approach and test the limitation |
| `YYYY-MM-dd` produces odd results at year end | `YYYY` is week-based year in many patterns | Use `yyyy-MM-dd` for ordinary calendar dates |
| "Yesterday" calculation fails on DST transition | Subtracted 24h instead of computing calendar boundaries in the zone | Compute two start-of-day bounds using an IANA time zone |
| Cannot update `date` → `date_nanos` via PUT mapping | Cannot directly change an existing field's type | Create new index, reindex/sync, switch alias |
| JavaScript mishandles sort values of `date_nanos` | Epoch nanoseconds exceed `Number` integer precision | Use ISO strings, BigInt/appropriate codec, and standardize serialization |

When errors occur, always record the **Elasticsearch version**, actual mapping, raw JSON input value, response `error.type`/`error.reason`, source system zone, and how clients serialize `Instant`. Do not "fix" issues by disabling date validation or changing `time_zone` arbitrarily.

## 11. Pre-Deployment Time-Handling Checklist

- [ ] Know whether data represents an **instant**, a **calendar date**, or a **local time** tied to a specific time zone.
- [ ] Standardize on ISO 8601 inputs with offset/Z or explicit epoch units, never mixing seconds with millis.
- [ ] Choose `date` or `date_nanos` based on the **actual precision of the source** and required date range.
- [ ] Define `format` explicitly and normalize legacy variants before ingest.
- [ ] Date-range queries use **`gte start` and `lt nextStart`**, rather than hardcoding "23:59:59.999".
- [ ] `date_histogram` specifies `time_zone` when local-calendar statistics are required.
- [ ] Tested timestamps near UTC midnight, local midnight, month-end, leap years, and DST if applicable.
- [ ] Java/Spring Data serializes `Instant`/`OffsetDateTime` properly; logs/API keys are secured without leaking personal data.
- [ ] When changing mapping, planned new index + reindex + alias and full data reconciliation.

## 12. Self-Check Questions

**Question 1.** Do `2026-11-29T09:30:00+07:00` and `2026-11-29T02:30:00Z` describe two different events?  
*Answer:* No. They represent the exact same instant.

**Question 2.** Can a `date` field preserve a 1-nanosecond difference between two documents?  
*Answer:* No. `date` has millisecond resolution; if nanoseconds are needed, consider `date_nanos`.

**Question 3.** Why is `date_nanos` unsuitable for timestamps from the year 1900?  
*Answer:* The supported range of `date_nanos` is limited to roughly 1970–2262 due to its 64-bit `long` integer representation at nanosecond resolution.

**Question 4.** Which UTC boundaries should a query for "all events on 29/11 in Vietnam time" use?  
*Answer:* `gte 2026-11-28T17:00:00Z` and `lt 2026-11-29T17:00:00Z`.

**Question 5.** Why does `now-24h` differ from "yesterday" in New York?  
*Answer:* `now-24h` is a sliding 24-hour window; calendar days can be 23 or 25 hours during DST transitions and depend on the current time.

**Question 6.** Should `date_histogram` use `calendar_interval: day` or `fixed_interval: 24h` for local-day reporting?  
*Answer:* Typically choose `calendar_interval: day` with an IANA zone to bucket by local calendar days.

**Question 7.** If timestamps are stored using `date_nanos`, are aggregations automatically accurate to the nanosecond?  
*Answer:* Not yet. Elastic documentation notes that aggregations remain limited to millisecond resolution.

**Question 8.** When designing a Java entity for absolute events, should you prefer `Instant` or `LocalDateTime`?  
*Answer:* `Instant`; `LocalDateTime` lacks offset/zone, easily creating ambiguity if not yet interpreted with a zone.

**Question 9.** To change `occurred_at` from `date` to `date_nanos` on an active index, can the mapping be modified in place?  
*Answer:* No. A new index, data migration/reindex strategy, and alias switch are required.

## 13. Official References

1. [Date field type — resolution and default formats](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/date).
2. [Date nanoseconds field type — 1970–2262 range, precision, aggregation limits](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/date_nanos).
3. [Date format — built-in and custom date patterns](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-date-format).
4. [Range query — `time_zone`, date math, and handling missing date parts](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-range-query).
5. [Date histogram aggregation — calendar/fixed interval, time zone, DST](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-datehistogram-aggregation).
6. [Elasticsearch date math expressions](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/common-options#date-math).
7. [Search API — sorting, `fields`, and `_source`](https://www.elastic.co/docs/api/elasticsearch/operation/operation-search).
8. [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java).
9. [Spring Data Elasticsearch reference](https://docs.spring.io/spring-data/elasticsearch/reference/).
10. [Reindex API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-reindex) and [Aliases API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-update-aliases).

## 14. Cleaning Up Lab Data When Finished

Run the following commands only after confirming the indices were created in a **dedicated test environment** and contain no data that must be kept:

```http
DELETE /event_time_lab
DELETE /event_time_lab_v2
DELETE /mapping_format_lab
```

These commands delete the indices and all data inside them. Do not run them against real application indices or shared indices.
