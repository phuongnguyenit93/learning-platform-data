# Percentiles, percentile_ranks, and Interpreting Distributions

## Lesson Objectives

In the **Basic Aggregations** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, metrics such as average and sum can hide behavior in the tail of a distribution. For search systems, APIs, or data processing pipelines, operators often need to know how fast 50%, 90%, 95%, or 99% of requests complete, or what percentage of observations fall below a specific latency threshold.

Elasticsearch provides two complementary metric aggregations:

- **`percentiles`** takes a list of percentiles and returns the corresponding values in the distribution.
- **`percentile_ranks`** takes a list of threshold values and returns the percentile rank of each threshold.

After this lesson, you will be able to:

1. Explain percentile, percentile rank, median, p90, p95, and p99 in business terms.
2. Use `percentiles` to estimate value thresholds at the percentiles being monitored.
3. Use `percentile_ranks` to estimate the proportion of observations at or below a threshold.
4. Distinguish the two query directions: percentile → value and value → percentile rank.
5. Understand the approximate nature of the results and the roles of T-Digest and HDR Histogram.
6. Tune `percents`, `values`, `keyed`, `tdigest.compression`, and `hdr.number_of_significant_value_digits`.
7. Combine percentile aggregations with query filters and bucket aggregations for per-group analysis.
8. Handle missing fields, multi-valued fields, outliers, and skewed distributions.
9. Properly interpret results in dashboards, SLOs, and Java/Spring Data Elasticsearch applications.

Examples use the Elasticsearch REST API in Kibana Dev Tools. Percentile results are estimates; accuracy depends on the algorithm, configuration, data volume, and how data is distributed across shards.

## 1. Why Look at Distributions?

Suppose an API handles 1,000 requests. Most response times fall between 80–200 ms, while a few requests take several seconds. The average may increase, but it fails to show what most users experience and how severe the slow tail is.

Consider two latency sets:

| Set | Illustrative values (ms) | Mean | Characteristics |
|---|---|---:|---|
| A | 90, 100, 110, 120, 130 | 110 | Requests are fairly uniform |
| B | 20, 30, 40, 100, 360 | 110 | Most are fast, with one very slow request |

Both sets share a mean of 110 ms, yet their distributions differ sharply. In operations, we may want to know:

- How fast do 50% of requests finish?
- How fast do 95% of requests finish?
- What percentage of requests have latency no greater than 200 ms?
- How many requests exceed 1,000 ms?

Percentiles and percentile ranks answer those two directions of inquiry.

### 1.1. What Is a Percentile?

The `p`-th percentile is an estimated value such that roughly `p%` of observations lie at or below that value, according to the percentile definition and the algorithm's interpolation method.

For example:

- **P50** is the median in common usage: the midpoint of the distribution.
- **P90** is the point at or below which roughly 90% of observations lie.
- **P95** is the point at or below which roughly 95% of observations lie.
- **P99** is the point at or below which roughly 99% of observations lie.

If P95 latency is 420 ms, you can interpret it as: roughly 95% of requests in the dataset have latency not exceeding 420 ms, while roughly 5% are higher. This is an interpretation of an estimated value, not a guarantee that every measurement window has that exact proportion.

### 1.2. What Is a Percentile Rank?

Percentile rank answers the inverse question: for a given threshold, roughly what percentage of observations fall at or below that threshold?

For example:

- 200 ms has a percentile rank of 70: roughly 70% of requests have latency no greater than 200 ms.
- 500 ms has a percentile rank of 95: roughly 95% of requests have latency no greater than 500 ms.

Reading the distinction carefully is essential:

| Type | Input | Output | Question |
|---|---|---|---|
| Percentile | Percentages like 50, 90, 95, 99 | Value in the field's unit | What is the P95 latency in ms? |
| Percentile rank | Values like 200, 500, 1000 | Percentage | What % of requests have latency ≤ 500 ms? |

### 1.3. Visualizing Both Directions

```text
Percentile:
P95  ───────────────────────►  420 ms

Percentile rank:
500 ms ─────────────────────►  approx. 95%
```

A percentile is not a document count. P95 = 420 ms does not mean there are 95 documents, nor that 95% of documents equal exactly 420 ms. It is a threshold in the distribution.

## 2. Percentiles Aggregation

### 2.1. Basic Syntax

`percentiles` is a metric aggregation taking a numeric field and a list of percentiles to compute:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [50, 90, 95, 99]
      }
    }
  }
}
```

Explanation:

- `size: 0`: do not return a hits list, only aggregations.
- `field`: numeric field used to compute the distribution.
- `percents`: list of percentiles to retrieve.
- `latency_percentiles`: aggregation name chosen by the request author.

The response may look like:

```json
{
  "aggregations": {
    "latency_percentiles": {
      "values": {
        "50.0": 180.0,
        "90.0": 500.0,
        "95.0": 800.0,
        "99.0": 1200.0
      }
    }
  }
}
```

The numbers above illustrate the response structure only, not guaranteed results for every dataset. In practice, Elasticsearch estimates the values using the chosen percentile algorithm.

### 2.2. Choosing Which Percentiles to Track

A commonly used set of percentiles:

| Percentile | Common operational meaning |
|---|---|
| P50 | Midpoint experience of the distribution |
| P75 | Boundary of the slower 25% group |
| P90 | Where the tail starts becoming clearer |
| P95 | Popular tail latency indicator |
| P99 | Slow tail of the system |
| P99.9 | Very far tail; requires lots of data and accuracy control |

You do not need to request all percentiles on every dashboard. Choose based on goals: P50/P95 for service dashboards, P99 when tracking tail latency, or other percentiles if an SLO requires them.

P99.9 on a very small set is statistically unstable. Ensure enough observations and a meaningful time window before interpreting it.

### 2.3. Customizing the percents List

You can specify custom marks:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [25, 50, 75, 90, 95, 99, 99.9]
      }
    }
  }
}
```

The percentile list can include decimals. Key names in a keyed response are typically formatted as numeric strings, such as `"99.9"`.

### 2.4. Keyed and Non-Keyed Responses

By default, percentile responses are typically returned as an object keyed by percentile:

```json
{
  "values": {
    "50.0": 180.0,
    "95.0": 800.0
  }
}
```

If you prefer an array response, set `keyed: false`:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [50, 95],
        "keyed": false
      }
    }
  }
}
```

The array response has a structure like:

```json
{
  "values": [
    { "key": 50.0, "value": 180.0 },
    { "key": 95.0, "value": 800.0 }
  ]
}
```

`keyed: false` is helpful when a client wants to iterate over a key/value list rather than reading dynamic property names. Regardless of format, handle cases where there is no valid data; do not assume every `value` is always a number.

## 3. Percentile Ranks Aggregation

### 3.1. Basic Syntax

`percentile_ranks` takes threshold values and returns the corresponding percentile ranks:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "latency_ranks": {
      "percentile_ranks": {
        "field": "latency_ms",
        "values": [100, 200, 500, 1000]
      }
    }
  }
}
```

Illustrative response:

```json
{
  "aggregations": {
    "latency_ranks": {
      "values": {
        "100.0": 8.0,
        "200.0": 52.0,
        "500.0": 91.0,
        "1000.0": 98.0
      }
    }
  }
}
```

Interpretation:

- Roughly 8% of observations have latency no greater than 100 ms.
- Roughly 52% of observations have latency no greater than 200 ms.
- Roughly 91% of observations have latency no greater than 500 ms.
- Roughly 98% of observations have latency no greater than 1,000 ms.

Percentages in the example only illustrate how to read the output. Actual values are estimated and depend on the data and algorithm.

### 3.2. Choosing Thresholds Based on SLA/SLO

If a service objective requires 95% of requests to complete within 500 ms, percentile rank can answer directly:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "within_latency_budget": {
      "percentile_ranks": {
        "field": "latency_ms",
        "values": [500]
      }
    }
  }
}
```

If the result is around 93, the 95% objective is not met in the measured dataset. If around 97, the dataset appears above target. Interpret using the same time window, filters, successful-request definition, and service scope used by the SLO.

### 3.3. Non-Keyed Response

Just like `percentiles`, you can set `keyed: false`:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "latency_ranks": {
      "percentile_ranks": {
        "field": "latency_ms",
        "values": [200, 500, 1000],
        "keyed": false
      }
    }
  }
}
```

The array response helps applications iterate through each threshold and its corresponding percentage. Do not confuse `values` in `percentile_ranks` with `percents` in `percentiles`:

- `percents` specifies the percentages for which to retrieve values.
- `values` specifies the threshold values for which to retrieve percentages.

## 4. T-Digest and Approximate Accuracy

### 4.1. Why Are Percentiles Estimated?

In a distributed system, data may reside across multiple shards. Computing exact percentiles by collecting and sorting every value can consume excessive memory and resources. Elasticsearch uses summary data structures to estimate distributions and then merges information from the shards.

The default algorithm commonly used is **T-Digest**. It groups observations into centroids to describe the distribution and supports percentile estimation with lower memory than retaining all sorted values.

Consequences:

- Results do not necessarily equal exact percentiles computed over the full dataset.
- Error depends on data volume, distribution, shard count, and configuration.
- Extreme tails such as P99.9 can be more sensitive to precision.
- Two runs on different datasets or shard layouts may exhibit small differences.

For dashboards and trend monitoring, approximations are generally useful. For decisions requiring exact numbers, choose a suitable verification method rather than treating the percentile aggregation as an exact full-dataset sort.

### 4.2. Compression

T-Digest provides a `compression` parameter:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [50, 90, 95, 99, 99.9],
        "tdigest": {
          "compression": 200
        }
      }
    }
  }
}
```

`compression` controls the granularity of the digest:

- Increasing compression generally improves estimation accuracy.
- In return, the digest may use more memory and increase processing overhead.
- Lowering compression saves resources but can increase error.

Do not pick the maximum compression "just to be safe." Compare results against a reference dataset, measure resource usage, and select a level that meets requirements.

### 4.3. Compression Is Not a Percentile Count

`compression: 200` does not mean 200 percentiles, 200 documents, or 200% accuracy. It is a parameter controlling the size/granularity of the digest.

Nor should you assume that doubling compression cuts error exactly in half. The relationship between compression and error depends on the distribution and percentile position.

## 5. HDR Histogram

### 5.1. HDR Mode

In addition to T-Digest, percentile aggregations can use HDR Histogram:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [50, 90, 95, 99, 99.9],
        "hdr": {
          "number_of_significant_value_digits": 3
        }
      }
    }
  }
}
```

`number_of_significant_value_digits` controls the significant precision of the histogram. Higher values preserve finer accuracy at the cost of increased memory.

HDR Histogram fits measurement workloads with well-defined value ranges and precision needs, particularly non-negative measurements like latency. Evaluate value range limits and memory overhead before choosing it.

### 5.2. Comparing T-Digest and HDR

| Criterion | T-Digest | HDR Histogram |
|---|---|---|
| Default | Usually the default choice | Must be selected explicitly |
| Tuning | `compression` | `number_of_significant_value_digits` |
| Characteristics | Distribution-adaptive digest | Histogram with configurable significant precision |
| Memory | Scales with compression and digests/shards | Depends on value range and configured precision |
| Best suited for | General distributions, diverse numeric data | Measurement workloads with suitable value range, typically non-negative |
| Must verify | Error at key percentiles | Value range, precision, and memory |

There is no single best algorithm for all cases. If data includes negative numbers or a range unsuitable for HDR, choose T-Digest or another appropriate method. Do not switch algorithms just because a percentile on a dashboard looks unexpected; check your fixture and percentile definition first.

### 5.3. Do Not Configure Both Methods Simultaneously

Within one aggregation, configure only the algorithm you are using. Do not send both `tdigest` and `hdr` expecting Elasticsearch to blend them into a hybrid digest. To compare them, run two separate requests on the same data and compare differences.

## 6. Interpreting P50, P90, P95, and P99

### 6.1. P50 — Midpoint of the Distribution

P50 is typically close to the median. Half of observations lie at or below this value and half lie at or above it under quantile interpretation. With an even number of observations, an exact median may average the two middle values; an approximate percentile aggregation may use different interpolation or algorithmic behavior.

P50 is useful for tracking typical experience, though it does not reflect the slow tail.

### 6.2. P90/P95 — Tail Worth Watching

P90 and P95 are commonly used to monitor service quality. If P95 spikes while P50 remains stable, the system may have issues affecting a small subset of requests: heavy queries, cache misses, queueing, slow downstream services, or resource contention.

Do not interpret P95 as "95% of users are satisfied." It only describes the metric distribution within the request set fed into the aggregation.

### 6.3. P99/P99.9 — Tail Latency

P99 provides deeper visibility into the slowest requests. P99.9 can be valuable for high-volume systems, but on small datasets it fluctuates sharply.

For example, with only 1,000 requests, P99 corresponds roughly to the slowest 10 requests. P99.9 corresponds roughly to the single slowest request. A few outliers or traffic shifts can move these percentiles noticeably.

### 6.4. Do Not Compare Percentiles Across Different Windows

A 5-minute P95 cannot be directly compared to a 24-hour P95 if traffic, peak hours, request types, and error rates differ. Dashboards should fix:

- Time window.
- Environment/region/service filters.
- Definition of an observation.
- Measurement unit.
- How failed or timed-out requests are excluded.
- Percentile algorithm and configuration.

If ingestion or filtering changes, annotate the change on the dashboard to prevent misreading trends.

## 7. Percentiles Inside Bucket Aggregations

### 7.1. Percentiles per Service

You can place a percentile metric inside a `terms` bucket to compare distributions across services:

```http
GET /api-metrics/_search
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
        "latency_percentiles": {
          "percentiles": {
            "field": "latency_ms",
            "percents": [50, 95, 99]
          }
        }
      }
    }
  }
}
```

Each service bucket gets its own P50/P95/P99. The query filter restricts the data prior to aggregation; the `terms` bucket splits the remaining data by service.

### 7.2. Percentile Ranks per Group

Similarly, you can compute the proportion of requests within thresholds per service:

```http
GET /api-metrics/_search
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
        "within_budget": {
          "percentile_ranks": {
            "field": "latency_ms",
            "values": [200, 500, 1000]
          }
        }
      }
    }
  }
}
```

The result helps answer which service has a higher share of requests within the latency budget. When comparing, inspect the observation count in each bucket; a service with very few requests can show volatile percentiles.

### 7.3. Filter Aggregations and Multiple Condition Windows

To compare several fixed groups in the same request, use the `filters` aggregation:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "environment_groups": {
      "filters": {
        "filters": {
          "production": {
            "term": {
              "environment": "prod"
            }
          },
          "staging": {
            "term": {
              "environment": "staging"
            }
          }
        }
      },
      "aggs": {
        "latency_p95": {
          "percentiles": {
            "field": "latency_ms",
            "percents": [95]
          }
        }
      }
    }
  }
}
```

Each filter bucket gets its own percentile. This is useful when a dashboard needs to compare known groups rather than generating dynamic `terms` buckets.

### 7.4. Percentiles Over Time

You can combine a `date_histogram` with a `percentiles` sub-aggregation to monitor tail latency across time intervals:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "per_minute": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "1m"
      },
      "aggs": {
        "latency_percentiles": {
          "percentiles": {
            "field": "latency_ms",
            "percents": [50, 95, 99]
          }
        }
      }
    }
  }
}
```

Each minute bucket forms its own distribution. If a minute has only a few requests, P99 can be unstable. You can increase the interval or add observation counts so readers know the reliability of each bucket.

## 8. Missing Fields, Multi-Valued Fields, and Anomalous Data

### 8.1. Missing Fields

Documents without a value for the percentile field normally contribute no observation to the calculation. For example, an event lacking `latency_ms` is not treated as 0 latency.

You can specify `missing` if the business genuinely wants to substitute a number for missing values:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "missing": 0,
        "percents": [50, 95]
      }
    }
  }
}
```

In this example, documents missing latency are treated as having 0 latency for the aggregation. This is only valid if a missing value truly means 0. For unmeasured latencies, substituting 0 artificially improves metrics and distorts business reality.

To distinguish missing values from valid ones, also compute a missing count via a `filter`/`exists` aggregation or a separate bucket.

### 8.2. Multi-Valued Fields

If a document contains an array numeric field, such as:

```json
{
  "latency_ms": [100, 120, 180]
}
```

Indexed numeric values for the field can enter the aggregation as separate observations. Consequently, percentiles on a multi-valued field may be weighted by element count rather than each document contributing exactly one observation.

If the goal is one observation per request/event, store one latency value per document. If the goal is analyzing multiple measurements embedded in one document, remember that every element in the array contributes to the distribution.

### 8.3. Outliers

A latency of 60,000 ms could be a real outage, wrong units, or a timed-out request. Percentiles help reveal the tail, but they do not automatically determine whether a value is valid.

Before filtering out outliers:

- Verify units (ms, µs, or ns).
- Verify whether timeouts are recorded as measured values or as a separate status.
- Check for ingestion and parsing bugs.
- Transparently compare percentiles before and after filtering.
- Do not delete outliers just because they make a dashboard look bad.

An extreme value may barely move P50 yet heavily impact P99/P99.9. That is often the exact signal needing investigation.

### 8.4. Negative Values and HDR

Some metrics can be negative, such as temperature, offset, or net change. Do not default to HDR Histogram for every numeric field; check the value range and algorithm requirements. T-Digest is typically more appropriate when distributions include negative numbers or do not meet HDR constraints.

### 8.5. Field Types and Units

Percentile aggregations require compatible numeric fields. If latency is stored as a `keyword` string like `"250ms"`, the aggregation will not treat it as a numeric calculation. Store numbers and manage units separately or normalize to a single consistent unit.

Example mapping:

```json
{
  "properties": {
    "latency_ms": {
      "type": "long"
    },
    "payload_kb": {
      "type": "double"
    },
    "environment": {
      "type": "keyword"
    },
    "service": {
      "type": "keyword"
    },
    "@timestamp": {
      "type": "date"
    }
  }
}
```

Before computing percentiles, verify the mapping with `_mapping` and inspect sample data with the Search API.

## 9. Practice: Analyzing Latency with Percentiles and Percentile Ranks

This lab uses the Kibana Dev Tools Console. The dedicated index is `es-lab-percentiles-004`. Check before creating:

```http
HEAD /es-lab-percentiles-004
```

If the index already exists, pick a new name and replace it consistently across all requests. Do not delete or overwrite indices holding other data.

### 9.1. Create the Mapping

```http
PUT /es-lab-percentiles-004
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
      "latency_ms": {
        "type": "long"
      },
      "payload_kb": {
        "type": "double"
      },
      "@timestamp": {
        "type": "date"
      }
    }
  }
}
```

`latency_ms` uses `long` because the unit is whole milliseconds. `payload_kb` uses `double` to allow decimal values. `service` and `environment` use `keyword` for filtering and grouping.

Verify the mapping:

```http
GET /es-lab-percentiles-004/_mapping
```

### 9.2. Load Reference Data

The dataset has 12 production latency observations, one document missing latency, and one staging document with a very high latency to illustrate filter impact:

```http
POST /es-lab-percentiles-004/_bulk
{"index":{"_id":"c01"}}
{"service":"catalog","environment":"prod","latency_ms":80,"payload_kb":12.5,"@timestamp":"2026-11-01T10:00:00Z"}
{"index":{"_id":"c02"}}
{"service":"catalog","environment":"prod","latency_ms":100,"payload_kb":15.0,"@timestamp":"2026-11-01T10:01:00Z"}
{"index":{"_id":"c03"}}
{"service":"catalog","environment":"prod","latency_ms":120,"payload_kb":18.0,"@timestamp":"2026-11-01T10:02:00Z"}
{"index":{"_id":"c04"}}
{"service":"catalog","environment":"prod","latency_ms":150,"payload_kb":20.0,"@timestamp":"2026-11-01T10:03:00Z"}
{"index":{"_id":"c05"}}
{"service":"catalog","environment":"prod","latency_ms":180,"payload_kb":24.0,"@timestamp":"2026-11-01T10:04:00Z"}
{"index":{"_id":"c06"}}
{"service":"catalog","environment":"prod","latency_ms":200,"payload_kb":26.0,"@timestamp":"2026-11-01T10:05:00Z"}
{"index":{"_id":"s01"}}
{"service":"search","environment":"prod","latency_ms":120,"payload_kb":30.0,"@timestamp":"2026-11-01T10:06:00Z"}
{"index":{"_id":"s02"}}
{"service":"search","environment":"prod","latency_ms":180,"payload_kb":35.0,"@timestamp":"2026-11-01T10:07:00Z"}
{"index":{"_id":"s03"}}
{"service":"search","environment":"prod","latency_ms":250,"payload_kb":40.0,"@timestamp":"2026-11-01T10:08:00Z"}
{"index":{"_id":"s04"}}
{"service":"search","environment":"prod","latency_ms":300,"payload_kb":45.0,"@timestamp":"2026-11-01T10:09:00Z"}
{"index":{"_id":"s05"}}
{"service":"search","environment":"prod","latency_ms":500,"payload_kb":55.0,"@timestamp":"2026-11-01T10:10:00Z"}
{"index":{"_id":"s06"}}
{"service":"search","environment":"prod","latency_ms":1200,"payload_kb":80.0,"@timestamp":"2026-11-01T10:11:00Z"}
{"index":{"_id":"s07"}}
{"service":"search","environment":"prod","payload_kb":28.0,"@timestamp":"2026-11-01T10:12:00Z"}
{"index":{"_id":"st01"}}
{"service":"search","environment":"staging","latency_ms":9999,"payload_kb":100.0,"@timestamp":"2026-11-01T10:13:00Z"}

```

`_bulk` accepts NDJSON: each action line is paired with a document line and the payload ends with a trailing newline. Check `errors: false` and each `items[].index`; HTTP 200 does not guarantee every item succeeded.

Refresh and count:

```http
POST /es-lab-percentiles-004/_refresh
GET /es-lab-percentiles-004/_count
```

Expected total count is **14 documents**, of which:
- 12 production documents have `latency_ms`.
- Production document `s07` is missing `latency_ms`.
- `st01` is staging with latency 9999 ms.

### 9.3. Compute P50, P90, P95, and P99 for Production

```http
POST /es-lab-percentiles-004/_search
{
  "size": 0,
  "query": {
    "term": {
      "environment": "prod"
    }
  },
  "aggs": {
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [50, 90, 95, 99]
      }
    }
  }
}
```

There are 13 production documents, but only 12 have valid latencies contributing to percentiles. The expected result follows non-decreasing order:

```text
P50 <= P90 <= P95 <= P99
```

With this small fixture, do not assert a fixed decimal percentile value because the algorithm is approximate. Observe the values and verify they lie within the data range, increase monotonically across percentiles, and reflect the tail values of 500/1200 ms.

### 9.4. Compute Percentile Ranks at Thresholds

```http
POST /es-lab-percentiles-004/_search
{
  "size": 0,
  "query": {
    "term": {
      "environment": "prod"
    }
  },
  "aggs": {
    "latency_ranks": {
      "percentile_ranks": {
        "field": "latency_ms",
        "values": [100, 200, 500, 1000]
      }
    }
  }
}
```

With 12 valid production values, the exact empirical proportions counted using `<= threshold` are:

| Threshold | Observations ≤ threshold | Empirical proportion |
|---:|---:|---:|
| 100 ms | 2/12 | 16.7% |
| 200 ms | 8/12 | 66.7% |
| 500 ms | 11/12 | 91.7% |
| 1,000 ms | 11/12 | 91.7% |

`percentile_ranks` returns estimated results, so values may differ slightly from direct count ratios, especially on a small fixture. The table above is a logical sanity check for interpretation, not a guarantee that the response will match every decimal digit.

### 9.5. Compare Two Services Using Percentile Sub-Aggregations

```http
POST /es-lab-percentiles-004/_search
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
        "latency_percentiles": {
          "percentiles": {
            "field": "latency_ms",
            "percents": [50, 95, 99]
          }
        },
        "latency_ranks": {
          "percentile_ranks": {
            "field": "latency_ms",
            "values": [200, 500, 1000]
          }
        }
      }
    }
  }
}
```

Expect two buckets:

- `catalog`: six latencies of 80, 100, 120, 150, 180, 200 ms. All six values are at most 200 ms.
- `search`: six latencies of 120, 180, 250, 300, 500, 1200 ms; five out of six are at most 500 ms and five out of six are at most 1000 ms.

Document `s07` is missing latency and does not contribute to the metrics; `st01` is excluded by the `prod` environment filter.

### 9.6. Compare Production and Staging

```http
POST /es-lab-percentiles-004/_search
{
  "size": 0,
  "aggs": {
    "by_environment": {
      "terms": {
        "field": "environment",
        "size": 5
      },
      "aggs": {
        "latency_percentiles": {
          "percentiles": {
            "field": "latency_ms",
            "percents": [50, 95, 99]
          }
        },
        "sample_count": {
          "value_count": {
            "field": "latency_ms"
          }
        }
      }
    }
  }
}
```

This aggregation shows staging has a single 9999 ms observation. The `staging` bucket only has one value, so its percentiles do not represent a stable distribution. Do not conclude staging is slower than production from a single document; ensure sufficient observations and consistent traffic definitions.

### 9.7. Demonstrating Missing Values

Re-run percentiles substituting 0 for missing values:

```http
POST /es-lab-percentiles-004/_search
{
  "size": 0,
  "query": {
    "term": {
      "environment": "prod"
    }
  },
  "aggs": {
    "latency_percentiles_with_missing_zero": {
      "percentiles": {
        "field": "latency_ms",
        "missing": 0,
        "percents": [50, 95]
      }
    }
  }
}
```

Now `s07` is treated as a 0 ms latency observation. P50 and other percentiles may drop compared to the previous request. This is a technical demonstration; for unmeasured latencies, do not substitute 0 in operational reports because doing so distorts actual service quality.

### 9.8. Testing T-Digest Compression

```http
POST /es-lab-percentiles-004/_search
{
  "size": 0,
  "query": {
    "term": {
      "environment": "prod"
    }
  },
  "aggs": {
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [50, 90, 95, 99],
        "tdigest": {
          "compression": 200
        }
      }
    }
  }
}
```

Compare with default T-Digest. With 12 values, differences may be negligible or unclear. Evaluating `compression` requires a large dataset whose distribution has both a substantial body and tail.

### 9.9. Testing HDR Histogram on Non-Negative Data

```http
POST /es-lab-percentiles-004/_search
{
  "size": 0,
  "query": {
    "term": {
      "environment": "prod"
    }
  },
  "aggs": {
    "latency_percentiles_hdr": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [50, 90, 95, 99],
        "hdr": {
          "number_of_significant_value_digits": 3
        }
      }
    }
  }
}
```

Compare results with T-Digest on the same fixture. With a small dataset, this only tests configuration and response structure; it is insufficient to conclude which algorithm performs better or is more accurate.

### 9.10. T10 — Per-Minute Percentiles

```http
POST /es-lab-percentiles-004/_search
{
  "size": 0,
  "query": {
    "term": {
      "environment": "prod"
    }
  },
  "aggs": {
    "per_minute": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "1m"
      },
      "aggs": {
        "latency_percentiles": {
          "percentiles": {
            "field": "latency_ms",
            "percents": [50, 95]
          }
        },
        "latency_count": {
          "value_count": {
            "field": "latency_ms"
          }
        }
      }
    }
  }
}
```

Each minute in the fixture has only one document, so each bucket's percentiles reflect a single value or none if the field is missing. This illustrates the `date_histogram` structure, not a recommended production interval. Choose a time interval large enough to gather a meaningful observation count.

## 10. Reading Results and Avoiding Misinterpretation

### 10.1. Percentile Is Not Average

P95 latency of 500 ms does not mean the average latency is 500 ms. The average could be 220 ms while the tail contains much slower requests.

Use percentiles to understand distribution thresholds. Use `avg` to understand the arithmetic mean. Both metrics complement each other.

### 10.2. A Lower P95 Does Not Always Mean a Better System

P95 can drop because:

- The system genuinely got faster.
- Slow requests timed out and were not recorded in the metric.
- Traffic shifted and heavy requests became rarer.
- A filter or ingest pipeline accidentally dropped data.
- The time window had fewer observations.

Always monitor sample count, error rate, timeouts, and event definitions alongside percentiles.

### 10.3. Percentile Rank Is Not a Document's Rank

If `percentile_ranks` returns 90 for the 500 ms threshold, it means roughly 90% of observed values are at or below 500 ms. It does not mean a document is ranked 90th, nor that 90% of documents have a value equal to 500.

### 10.4. Percentage Is Not Count

If the percentile rank is 95 and there are 10,000 requests, you can estimate roughly 9,500 requests did not exceed the threshold under those data conditions. However, percentile rank is an estimated ratio and does not replace exact counts when absolute numbers are needed.

To find the exact number of requests meeting a condition, use a filter + count or an appropriate bucket/filter aggregation. Use percentile rank to understand proportions in a distribution.

### 10.5. Do Not Compare Percentiles Across Different Datasets

P95 of service A and service B are only meaningfully comparable when they share the same:
- Time window.
- Environment and region.
- Event definition.
- Units and ingestion method.
- Timeout/error exclusion policy.
- Filter conditions and data quality.

If one service has 100 requests and another has 10 million requests, display the sample count and consider percentile stability.

## 11. Performance and Operations

### 11.1. Bucket Count Increases Cost

A percentile metric inside a bucket must maintain a summary structure. When combined with many buckets (`terms`, `date_histogram`, `filters`), the number of digests/histograms can grow substantially.

For example, a per-second date histogram over 30 days creates a huge number of buckets, each holding its own percentiles. Choose sensible intervals, bound bucket counts, and check the cluster's bucket aggregation limits.

### 11.2. Multiple Percentiles in One Aggregation

Requesting P50, P90, P95, and P99 in a single `percentiles` aggregation is generally better than sending four separate aggregations on the same field just to obtain four marks. Elasticsearch can share the summary structure across that percentile list.

Do not create duplicate aggregations when one aggregation can return all required marks.

### 11.3. Raising Compression and Shard Count

T-Digest is built during aggregation on shards and merged during the reduce phase. High `compression` settings can increase memory cost. More shards/buckets also increase the number of structures to aggregate.

When percentiles shift slightly after reindexing or changing shard counts, check whether that is due to approximation error and reduce differences. Do not interpret minor differences as real system changes when the dataset and algorithm remain unchanged.

### 11.4. Tracking Sample Count

Percentile dashboards should include the corresponding observation count. You can add `value_count`:

```http
GET /api-metrics/_search
{
  "size": 0,
  "aggs": {
    "latency_count": {
      "value_count": {
        "field": "latency_ms"
      }
    },
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [50, 95, 99]
      }
    }
  }
}
```

`value_count` counts indexed values of the field. For multi-valued fields, it counts values rather than necessarily documents. If you need document count, use a bucket's `doc_count` or an appropriate counting method.

### 11.5. When Exact Percentiles Are Required

If a problem requires exact percentile values under a specific statistical definition, consider:

- Exporting the relevant dataset and computing with a dedicated statistical tool.
- Using a batch process capable of sorting/counting all values.
- Comparing Elasticsearch's approximation against the exact reference on a sample set.
- Documenting the reference percentile/interpolation definition.

Do not use an approximate percentile figure as a legal, accounting, or billing settlement number if the business requires absolute precision.

## 12. Common Issues and Diagnostics

| Symptom | Possible cause | Fix |
|---|---|---|
| Percentile returns `null` | No valid numeric values in the bucket scope | Check mapping, filters, and missing data |
| P95 abnormally low | Missing field, timeouts not ingested, wrong unit, or overly broad filter | Compare count, error rate, mapping, and fixture |
| P99 fluctuates wildly | Low sample count or shifting tail | Widen time window, display count, and monitor multiple windows |
| Percentile rank differs from count ratio | Approximate algorithm, small data, or ties | Compare with fixture and exact count; understand error |
| P50 higher than P95 | Misread key or response | Verify percentile keys and ordering |
| T-Digest differs slightly across environments | Different compression, shard topology, or data distribution | Standardize config and compare on the same dataset |
| HDR unsuitable | Data has negative values or incompatible range | Choose T-Digest or inspect HDR limits |
| High aggregation memory | Too many buckets and percentile digests | Reduce buckets, increase interval, drop unnecessary percentiles |
| `missing` lowers percentiles | Improper use of `missing: 0` | Remove missing override or separate missing bucket |
| Multi-valued values push count above document count | Each array element enters the metric | Define observation unit and proper schema |
| Staging/prod results hard to compare | Different traffic, sample count, or filters | Standardize window, environment, and query conditions |
| Percentile has wrong units | Mixed ms, µs, ns, or string data | Normalize at ingest and use consistent numeric fields |

### Pre-Publish Percentile Checklist

```text
[ ] Does the percentile field have the right numeric mapping?
[ ] Are units and ingestion methods consistent?
[ ] Are time window and query filters defined?
[ ] Is sample count shown alongside percentiles?
[ ] Are missing values handled properly for the business?
[ ] Are multi-valued fields intentionally multiple observations?
[ ] Are P50/P90/P95/P99 interpreted correctly?
[ ] Is it understood that percentile aggregations are approximate?
[ ] Is compression or HDR precision chosen with justification?
[ ] Have outlier and tail impacts been checked?
[ ] Are bucket counts and aggregation memory within limits?
[ ] Does the dashboard avoid comparing groups under different conditions?
```

## 13. Java / Spring Data Elasticsearch Integration

In Java applications, `percentiles` and `percentile_ranks` are typically implemented as metric sub-aggregations in a Search request. The Elasticsearch Java API Client and Spring Data Elasticsearch represent requests/responses differently depending on version, though aggregation semantics match the REST API.

Principles:

- Use `percentiles` when you need P50/P95/P99 over a numeric field.
- Use `percentile_ranks` when you have SLA thresholds and need the proportion within them.
- Always apply query filters to match the intended data scope before comparing.
- Nest percentiles inside `terms`/`date_histogram` to analyze by service, region, or time.
- Read aggregation responses separately from hits; `size: 0` is appropriate when document lists are not needed.
- Display sample counts next to percentiles so users understand metric stability.
- Handle `null`/empty values and numeric types when deserializing responses.
- Record algorithm/compression settings alongside dashboards or query versions for reproducibility.
- Write integration tests with a fixed dataset and assert estimated results within an appropriate tolerance rather than hard-coding brittle decimals.

If framework abstractions cannot express `tdigest`, `hdr`, or `keyed`, use the native aggregation/query builders from the Elasticsearch Java API Client for your version. Verify mappings and real responses on a compatible cluster.

### 13.1. Result DTOs Should Keep Both Percentiles and Sample Count

A dashboard response DTO might contain:

- Service/region or bucket key.
- Count of documents with valid latency.
- P50, P95, P99.
- Percentile ranks at SLA thresholds.
- Time window and unit.
- Metric configuration/version.

Do not store only a bare `p95` field while losing the unit and sample count. `P95 = 500` means very different things depending on whether the unit is ms or µs.

## 14. Self-Check Questions

1. What question does a percentile answer? What question does a percentile rank answer?
2. How do P50, P90, P95, and P99 differ?
3. Why does P95 = 500 ms not mean average latency is 500 ms?
4. If the percentile rank of 500 ms is 95, how should it be interpreted?
5. How do `percents` and `values` differ between the two aggregations?
6. Why are Elasticsearch percentile aggregations approximate?
7. What does `compression` control in T-Digest?
8. What is the trade-off of increasing `compression`?
9. What does `number_of_significant_value_digits` control in HDR Histogram?
10. When should you be cautious with HDR Histogram?
11. Why is P99.9 unstable on small datasets?
12. Can you nest `percentiles` inside `terms` or `date_histogram`?
13. Are documents missing latency treated as 0 latency by default?
14. How does `missing: 0` alter the calculation, and when is it dangerous?
15. How do array latency fields affect percentiles?
16. Why should sample counts be shown alongside P95/P99?
17. Does percentile rank replace exact counts?
18. If P95 drops while error rate rises, can you conclude the system improved?
19. When should you compute exact percentiles using another statistical tool?
20. In Java/Spring Data Elasticsearch, which cases should you test?

**Guided answers:**

1. Percentile: percentage → value; percentile rank: threshold value → percentage.
2. They are different points in the distribution; higher percentiles look further into the tail.
3. Percentile is a distribution threshold, not an arithmetic mean.
4. Roughly 95% of observations fall at or below 500 ms.
5. `percents` are percentages to resolve into values; `values` are thresholds to resolve into percentages.
6. Because the algorithms use summary digests/histograms rather than sorting all values exactly.
7. The granularity/size of the digest.
8. Accuracy may improve, while memory and processing costs increase.
9. The significant-digit precision of the histogram.
10. When data contains negative values or an incompatible value range.
11. Because the extreme tail represents very few observations.
12. Yes; use metric aggregations as sub-aggregations.
13. No; by default, documents missing the field contribute no value.
14. It treats missing fields as 0; dangerous when missing means unmeasured.
15. Each element in the array can contribute as an observation.
16. To convey stability and data volume behind the percentile.
17. No; use count/filter aggregations when exact quantities are required.
18. No; inspect error rates, timeouts, sample counts, and data definitions.
19. When the business requires a strictly exact percentile definition.
20. Numeric mappings, missing values, outliers, multi-valued fields, buckets, null responses, algorithms, and tolerances.

## 15. Takeaways

**Percentiles go from percentage to value; percentile ranks go from threshold value to percentage.** P50 describes the midpoint, P95/P99 illuminate the tail, and percentile ranks directly answer what share of data stays within a budget such as 200 or 500 ms.

Elasticsearch estimates percentiles using T-Digest or HDR Histogram; compression and histogram precision represent resource trade-offs. When building dashboards, fix filters and time windows, display sample counts, handle missing values per business semantics, and avoid reading percentiles as averages or counts. In Java/Spring Data Elasticsearch applications, testing against fixtures with known distributions and preserving units/configurations alongside results turns P95/P99 metrics into reliable operational signals rather than hard-to-explain numbers.
