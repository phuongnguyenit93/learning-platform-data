# Testing Approximate Aggregations and Acceptable Error Budgets

Elasticsearch provides several aggregations that return approximate results to keep CPU, memory, and network costs manageable on large datasets or across many shards. For example, `terms` can drop less common buckets on individual shards before the coordinator merges results; `cardinality` estimates distinct value counts; `percentiles` approximates quantiles using statistical summaries; and `sampler` analyzes only a sample of documents.

Consequently, testing aggregations should not always compare results against an exact number. You must identify sources of error, create test data with realistic distributions, construct reliable reference values, and define a business-driven **error budget**. A dashboard tolerating a 1% cardinality error might not tolerate a 100 ms p99 latency error in a payment system.

## 1. Distinguishing exact and approximate aggregations

Before writing tests, determine whether the aggregation under test guarantees exact results or returns an estimate:

| Aggregation | High-level mechanism | Common error sources | How to verify |
|---|---|---|---|
| `terms` | Each shard sends candidate buckets; coordinator merges top buckets | Candidates dropped per shard, `size`/`shard_size`, skewed data | Inspect `doc_count_error_upper_bound`, compare with exact baseline |
| `cardinality` | Uses HyperLogLog++ to estimate distinct value counts | Sketch precision and `precision_threshold` | Compare with exact distinct count, measure absolute/relative error |
| `percentiles` | Uses distribution summaries like t-digest or HDR histogram | Compression, skewed distributions, long tails, density around quantiles | Compare with reference quantiles under the same definition and tolerance |
| `sampler` | Takes only top-scoring documents per shard | Non-representative sample, score bias, shard distribution | Evaluate trends/statistics against an error budget rather than exact bucket counts |
| `composite` | Pages through buckets using `after_key` | Not a top-bucket approximation; incomplete only if pagination stops early | Paginate to the end and reconcile all buckets against baseline |

`track_total_hits` controls search hit counting independently of aggregation accuracy. Enabling exact total hits does not make `terms`, `cardinality`, or `percentiles` exact.

## 2. Defining an error budget before testing

A useful test starts from business requirements. Document the reference quantity, allowable error, error calculation formula, and behavior near thresholds.

Two fundamental measurements:

**Absolute error:**

\[
E_{abs} = |estimate - reference|
\]

**Relative error:**

\[
E_{rel} = \frac{|estimate-reference|}{\max(|reference|,\epsilon)}
\]

Where `epsilon` is a small positive value preventing division by zero. For small counts or references near 0, use an absolute error threshold; for high cardinalities, relative error is usually easier to interpret.

Illustrative error budget examples:

| Metric | Reference | Example test threshold | Rationale |
|---|---:|---:|---|
| Top category count | 100,000 documents | Max error 100 documents | Equivalent to 0.1% |
| User cardinality | 500,000 users | Max relative error 1% | Dashboard tracks large-scale trends |
| p95 latency | 250 ms | Max absolute error 5 ms | Used for performance comparison |
| p99 latency | 1,500 ms | Max relative error 3% | Sensitive to distribution tail |
| Sampled category share | 20% | Max absolute error 2 percentage points | Suitable for trend analysis |

These figures are examples only. Real thresholds must come from SLAs/SLOs, business impact, data scale, and resource budgets. Never pick a tolerance after seeing test results just to make a test pass.

## 3. Building test fixtures that expose approximation error

A fixture with only a few documents or a single shard rarely exposes distributed top-bucket issues. Build datasets with production-like characteristics:

- Multiple primary shards to exercise distributed bucket merging.
- Popular categories, mid-tier categories, and a long tail of rare categories.
- Uneven distribution across shards or tenants.
- Low, medium, and very high cardinality.
- Skewed numeric distributions, ties, outliers, and long tails.
- Documents with missing fields or `null` values if real data has them.
- Deterministic seeds and data so tests are repeatable.

Example test index setup:

```http
PUT aggregation-test
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "category": { "type": "keyword" },
      "user_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "latency_ms": { "type": "double" },
      "amount": { "type": "scaled_float", "scaling_factor": 100 },
      "@timestamp": { "type": "date" }
    }
  }
}
```

Generate data with stable IDs and known distributions. For example: 100,000 documents with 5 major categories and thousands of rare categories; `user_id` with 40,000 distinct values; `latency_ms` mostly low with a long tail of outliers. Use a bulk fixture generator with a fixed seed to reproduce the exact same dataset on every run.

After loading fixtures, refresh before running tests:

```http
POST aggregation-test/_refresh
```

Or pass `refresh=wait_for` on the final write operation. Do not run tests before documents are searchable, or refresh-timing discrepancies will be mistaken for aggregation error.

## 4. Testing `terms` aggregations across multiple shards

`terms` is commonly used for top categories, statuses, or brands. In a multi-shard cluster, each shard sends only a limited list of candidate buckets to the coordinator. If a category has substantial overall volume but uneven shard distribution, it might miss the candidate cutoff on some shards, causing the merged count to be lower than actual.

Example request:

```http
POST aggregation-test/_search
{
  "size": 0,
  "aggs": {
    "top_categories": {
      "terms": {
        "field": "category",
        "size": 20,
        "shard_size": 100,
        "show_term_doc_count_error": true
      }
    }
  }
}
```

Key response fields:

| Field | Meaning |
|---|---|
| `buckets[].key` | Bucket category value |
| `buckets[].doc_count` | Document count recorded for the returned bucket |
| `doc_count_error_upper_bound` | Upper bound on bucket count error in ordering modes where Elasticsearch can compute it |
| `sum_other_doc_count` | Total documents belonging to buckets omitted from the returned list |
| `buckets[].doc_count_error_upper_bound` | Per-bucket error bound when `show_term_doc_count_error` is enabled and supported by the sort mode |

Abbreviated example response:

```json
{
  "aggregations": {
    "top_categories": {
      "doc_count_error_upper_bound": 12,
      "sum_other_doc_count": 840,
      "buckets": [
        {
          "key": "electronics",
          "doc_count": 42000,
          "doc_count_error_upper_bound": 4
        },
        {
          "key": "books",
          "doc_count": 18000,
          "doc_count_error_upper_bound": 2
        }
      ]
    }
  }
}
```

Values only illustrate how to read the response. `sum_other_doc_count` is not a per-bucket error; it counts documents in buckets excluded from the returned list. `doc_count_error_upper_bound` is an upper bound, not the guaranteed number of missed documents. Under some bucket orderings, Elasticsearch cannot compute this bound and may return `-1`; in such cases, compare directly against an exact baseline.

### Effect of `size` and `shard_size`

- `size` determines the final number of buckets returned by the coordinator.
- `shard_size` determines how many candidate buckets each shard sends to the coordinator.
- Increasing `shard_size` generally improves top-bucket accuracy at the cost of memory, network, and merge work.
- `min_doc_count` filters buckets by total document count after merging.
- `shard_min_doc_count` filters buckets on each shard; setting it too high can drop buckets that should appear in the final result.

Tests should compare multiple `shard_size` settings—such as default, 2x, and 5x `size`—recording both error and cost. Do not assume raising `shard_size` arbitrarily is always good; find the point that satisfies the error budget at reasonable cost.

### Ordering affects error bounds

`terms` ordered by `_count` descending is the standard case where Elasticsearch provides error bounds. Ordering by `_key` ascending has different semantics; some `_count` ascending or sub-aggregation orderings may not provide useful error bounds or guarantee global top buckets in the way users expect.

If the goal is to list every category by key with exact counts, use a `composite` aggregation to paginate through all buckets instead of forcing `terms` into a full enumeration.

## 5. Creating an exact baseline for `terms`

Do not use the output of an approximate aggregation itself as ground truth. Build the baseline from the canonical source data or use a `composite` aggregation to iterate through every key in Elasticsearch.

Example `composite` aggregation:

```http
POST aggregation-test/_search
{
  "size": 0,
  "aggs": {
    "all_categories": {
      "composite": {
        "size": 500,
        "sources": [
          {
            "category": {
              "terms": { "field": "category" }
            }
          }
        ]
      }
    }
  }
}
```

The response returns `buckets` and potentially an `after_key`. Repeat requests passing `after` set to `after_key` until no buckets remain. Once exhausted, build a `category -> doc_count` map to compare against the `terms` result.

`composite` is not the cheapest option for a top-category dashboard because it requires paginating across requests. It fits test baselines or tasks requiring complete enumeration. Another option is computing `GROUP BY category` on the source database with the same filter criteria and snapshot.

### Assertions for `terms`

A good test can check:

1. Top buckets match expected keys and required ordering.
2. Per-bucket errors stay within the error budget.
3. `doc_count_error_upper_bound` stays within threshold when the response provides a meaningful bound.
4. When the error bound is `-1`, compare directly against the baseline.
5. `sum_other_doc_count` aligns with the number of documents in buckets truncated by `size`.
6. The request has no timeouts or shard failures.

Do not assert `sum_other_doc_count == 0` when `size` is intentionally capping to top N buckets. Likewise, do not assert every `doc_count` equals the exact baseline when testing an approximate aggregation on a distributed dataset.

## 6. Testing `cardinality` and HyperLogLog++

`cardinality` estimates the distinct count of values in a field. It suits dashboards tracking unique users, sessions, products, or IPs over large datasets.

Example:

```http
POST aggregation-test/_search
{
  "size": 0,
  "aggs": {
    "unique_users": {
      "cardinality": {
        "field": "user_id",
        "precision_threshold": 3000
      }
    }
  }
}
```

Elasticsearch uses HyperLogLog++ for estimation. `precision_threshold` trades off accuracy against memory. The default is typically 3,000, and the maximum supported threshold is 40,000; higher values are clamped to the maximum. When cardinality is below the threshold, estimates are usually very close to exact, though the threshold should not be interpreted as a guarantee of exactness for all values underneath it.

### Testing across multiple precision levels

Run the same fixture under multiple configurations:

```http
POST aggregation-test/_search
{
  "size": 0,
  "aggs": {
    "unique_users": {
      "cardinality": {
        "field": "user_id",
        "precision_threshold": 100
      }
    }
  }
}
```

Then repeat with `precision_threshold` values of 1,000, 3,000, 10,000, and 40,000. Record the estimate, absolute error, relative error, and latency. Higher precision generally improves accuracy at higher memory and CPU cost; do not assert monotonic error reduction on every individual fixture because estimation algorithms do not guarantee monotonicity per sample.

### Ground truth for `cardinality`

Obtain the exact distinct count from the source database or use a `composite` aggregation to paginate through all distinct values:

```http
POST aggregation-test/_search
{
  "size": 0,
  "aggs": {
    "all_users": {
      "composite": {
        "size": 1000,
        "sources": [
          { "user": { "terms": { "field": "user_id" } } }
        ]
      }
    }
  }
}
```

Count buckets across all `after_key` pages to get the exact unique count over the queried documents. Handle missing/`null` values consistently: `cardinality` ignores documents lacking the field by default; if the baseline counts `null` or sentinel values, results will not be directly comparable.

### Setting tolerances

For example, if ground truth is 250,000 users and the error budget is 1%:

\[
E_{rel} \leq 0.01
\]

If cardinality is only 8 users, relative error can swing widely; add an absolute error bound, such as at most 1 user. Tests should include cardinalities both below and above `precision_threshold` to verify both behavioral regimes.

## 7. Testing `percentiles`

The `percentiles` aggregation estimates quantiles of a numeric field. It is commonly used for p50/p95/p99 latency, processing time, request size, or transaction values.

Example using t-digest:

```http
POST aggregation-test/_search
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

T-digest compresses the distribution into a compact sketch for approximate percentiles. `compression` controls the accuracy-vs.-memory/CPU trade-off; higher compression generally improves accuracy at greater cost. Tail percentiles like p99.9 are more sensitive to sample size and distribution shape than p50.

Elasticsearch also supports HDR histograms in versions offering that API:

```http
POST aggregation-test/_search
{
  "size": 0,
  "aggs": {
    "latency_percentiles": {
      "percentiles": {
        "field": "latency_ms",
        "percents": [50, 95, 99, 99.9],
        "hdr": {
          "number_of_significant_value_digits": 3
        }
      }
    }
  }
}
```

HDR fits cases needing precision control by significant digits with a known bounded value range. Choosing t-digest vs. HDR depends on distribution shape, range, required percentiles, and Elasticsearch version.

### Building percentile references

From a small fixture, you can fetch all `latency_ms` values, sort them in the test runner, and compute percentiles under a chosen definition—for example, nearest-rank:

\[
rank = \lceil p \times N \rceil
\]

where `p` is in `[0,1]` and `N` is the value count. However, statistical libraries may use different interpolation methods. Choose a single reference percentile definition and apply it consistently; otherwise, interpolation differences may be mistaken for algorithm bugs.

For large datasets, compute references with an independent statistics engine or craft fixtures with analytically known quantiles. Never use the `percentiles` aggregation under test as its own expected value.

### Setting tolerances for percentiles

For p99 latency with a 1,000 ms reference, you might allow an absolute error up to 20 ms or relative error of 2%, depending on SLOs. For a 20 ms p50, a relative tolerance might be overly strict; a 1 ms absolute error can be more practical.

Test across multiple distributions:

- Uniform: verifies baseline behavior.
- Normal-like: concentrated around a central region.
- Skewed/log-normal: many small values and few very large values.
- Heavy-tail: includes outliers and a long tail.
- Repeated values: many documents sharing identical latency.
- Sparse/missing: documents missing the field or holding `null`.

Do not test only p50; test business-critical percentiles and confirm estimates do not degrade anomalously in the presence of outliers.

## 8. Testing `sampler` and `diversified_sampler`

`sampler` limits the number of documents passed to sub-aggregations, typically taking top-scoring documents per shard. It speeds up representative analysis on huge datasets, but outputs are not exact statistics over the entire index.

Example:

```http
POST aggregation-test/_search
{
  "size": 0,
  "query": {
    "match": {
      "category": "electronics"
    }
  },
  "aggs": {
    "sample": {
      "sampler": {
        "shard_size": 200
      },
      "aggs": {
        "top_users": {
          "terms": {
            "field": "user_id",
            "size": 10
          }
        }
      }
    }
  }
}
```

Because `sampler` selects documents by score, samples can skew toward higher-scoring documents. With a `match_all` query, scores may not offer meaningful differentiation. Clarify what subset `sampler` represents and whether it fits the analytical question.

`diversified_sampler` caps the number of documents sampled per value of a field, preventing a single user, host, or session from dominating the sample:

```http
POST aggregation-test/_search
{
  "size": 0,
  "aggs": {
    "diverse_sample": {
      "diversified_sampler": {
        "field": "user_id",
        "shard_size": 200,
        "max_docs_per_value": 1
      },
      "aggs": {
        "categories": {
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

The diversification field requires a suitable type and doc values, usually a `keyword` or numeric field. Due to per-shard limits and data distribution, the global sample count does not necessarily equal `shard_size`.

### How to test samplers

- Compare overall trends against aggregations run over the full dataset.
- Measure proportional errors or rankings of major groups rather than demanding exact counts.
- Test the impact of shard distribution and score bias.
- Test multiple `shard_size` values to find the right balance.
- For `diversified_sampler`, verify that a field value never exceeds `max_docs_per_value` under per-shard semantics.

If the business requires exact counts across every user or category, do not use `sampler` as the primary data source.

## 9. Testing via the Java API Client

The Java API Client returns aggregations as the union type `Aggregate`. When reading results, access the variant matching the declared aggregation.

Example reading `cardinality`:

```java
SearchResponse<Void> response = client.search(s -> s
        .index("aggregation-test")
        .size(0)
        .aggregations("unique_users", a -> a
            .cardinality(c -> c
                .field("user_id")
                .precisionThreshold(3000)
            )
        ),
    Void.class
);

double estimate = response.aggregations()
    .get("unique_users")
    .cardinality()
    .value();
```

Example helper checking relative error:

```java
static double relativeError(double estimate, double reference) {
    double denominator = Math.max(Math.abs(reference), 1.0);
    return Math.abs(estimate - reference) / denominator;
}

assertThat(relativeError(estimate, exactUserCount))
    .isLessThanOrEqualTo(0.01);
```

`exactUserCount` must come from the fixture or an independent baseline. When the expected count is 0 or very small, add an absolute error assertion rather than relying on relative error alone.

Example verifying the search response has no missing shards:

```java
assertThat(response.timedOut()).isFalse();
assertThat(response.shards().failed()).isZero();
```

Never allow a test to pass when a response timed out or suffered shard failures, unless testing partial-result handling is the explicit goal.

## 10. Organizing the test suite

Separate tests by purpose so failures are easy to localize:

| Test type | Data/configuration | What to verify |
|---|---|---|
| Error-budget unit test | No Elasticsearch needed | Absolute/relative error formulas and boundaries are accurate |
| `terms` integration test | Multi-shard, skewed category distribution | Buckets, count error bounds, and `shard_size` |
| `cardinality` integration test | Small/large unique counts and multiple precision thresholds | Relative/absolute errors stay within budget |
| `percentiles` integration test | Uniform, skewed, heavy-tail, and outlier distributions | p50/p95/p99 errors within tolerance |
| `sampler` integration test | Varying scores and shard distributions | Sample bias is understood and acceptable |
| Regression test | Fixed fixtures and versioned queries | Mapping/cluster/client changes do not push errors past budget |
| Performance test | Production-like dataset, concurrent load | Latency, memory, CPU, and error budget all met |

Integration tests should run against real Elasticsearch at the production-aligned version. Mock responses only test response-parsing code; they do not test distributed algorithms, shard candidate selection, or real sketch error.

## 11. Workflow for testing approximate aggregations

A workflow you can apply to any aggregation:

1. **Define the goal:** does the aggregation serve a dashboard, alert, or business decision?
2. **Classify the algorithm:** exact, distributed top buckets, sketch, percentile digest, or sample.
3. **Set an error budget:** choose absolute/relative tolerances and thresholds per business requirements.
4. **Create fixtures:** deterministic data, multi-shard, skew, long tail, and missing values.
5. **Compute references:** SQL distinct/group-by, `composite` pagination, or offline statistics.
6. **Run the aggregation:** record the request, Elasticsearch version, settings, and accuracy parameters.
7. **Inspect metadata:** error bounds, `sum_other_doc_count`, timed out, shard failures, and bucket counts.
8. **Measure error:** compare estimate against reference under identical filters and definitions.
9. **Tune:** experiment with `shard_size`, `precision_threshold`, `compression`, HDR precision, or sampler `shard_size`.
10. **Measure cost:** latency, CPU, heap, response size, and impact on concurrent workloads.
11. **Finalize configuration:** select parameters meeting the error budget at acceptable cost.
12. **Add to regression:** archive fixtures, queries, and tolerances to catch shifts during upgrades.

## 12. Common factors that break tests

| Issue | Consequence | Prevention |
|---|---|---|
| Testing only on one shard | Misses distributed top-bucket merge errors | Use multi-primary-shard indices |
| Overly uniform datasets | Fails to expose long tails and shard skew | Include skewed distributions, rare categories, and large tenants |
| Using approximate output as expected value | Test merely validates the algorithm against itself | Build an independent baseline |
| Not refreshing after bulk indexing | Aggregation sees incomplete docs due to visibility timing | Call refresh or use `refresh=wait_for` |
| Comparing percentiles with mismatched definitions | Interpolation differences mistaken for bugs | Standardize quantile conventions |
| Checking only averages | Masks errors in p99/p99.9 | Test percentiles aligned with SLOs |
| Ignoring `doc_count_error_upper_bound` | Misses that top buckets may undercount | Read error metadata and compare against baseline |
| Mistaking `sum_other_doc_count` for count error | Misjudges bucket quality | Understand it counts excluded buckets' documents |
| Ignoring shard failures/timeouts | Tests pass on incomplete results | Assert `timed_out=false` and zero failed shards |
| Raising precision without measuring cost | Better accuracy at excessive memory/latency cost | Benchmark multiple configuration tiers |
| Using `sampler` for metrics needing exactness | Dashboards or alerts draw wrong conclusions | Use exact aggregations or full baselines |

## 13. Stabilizing tests in CI

Approximate aggregations can shift slightly across Elasticsearch versions, shard layouts, document counts, and data distributions. For meaningful tests:

- Pin the Elasticsearch version in integration tests and log it in reports.
- Use deterministic fixtures, fixed IDs, and fixed seeds.
- Recreate clean indices before each suite or use isolated index namespaces.
- Fix mappings, shard counts, and analyzers.
- Wait for refresh before running aggregations.
- Do not run tests in parallel on the same index if tests mutate data.
- Use explicit tolerances instead of exact floating-point equality.
- Separate correctness thresholds from performance thresholds.
- When upgrading Elasticsearch, re-run baselines and review error changes before updating tolerances.

Never loosen an error budget automatically just to make CI green. If error increases, determine whether the cause is data, mapping, shard distribution, algorithm, configuration, or a version change.

## 14. Production and regression checklist

- [ ] Identified whether the aggregation is exact or approximate.
- [ ] Documented business goals and error budgets.
- [ ] Fixtures include multiple shards, skewed distributions, long tails, and appropriate outliers.
- [ ] Ground truth is generated independently of the aggregation under test.
- [ ] `terms` tests inspect buckets, error bounds, and `sum_other_doc_count`.
- [ ] `cardinality` tests cover multiple precision thresholds and unique-count scales.
- [ ] `percentiles` tests cover p50/p95/p99 and skewed/heavy-tail distributions.
- [ ] `sampler` tests evaluate sample bias and representativeness.
- [ ] Tests assert against timeouts and shard failures.
- [ ] Latency, CPU, heap, and response size are measured when tuning parameters.
- [ ] CI pins the Elasticsearch version and uses deterministic fixtures.
- [ ] Regression tests re-run on mapping changes, query changes, or cluster upgrades.
- [ ] Error budgets change only via reviewed business/engineering decisions.

Testing approximate aggregations requires measuring both output quality and the cost of producing it. `terms` requires attention to distributed bucket error; `cardinality` balances `precision_threshold` against memory; `percentiles` requires tolerances matched to the distribution and quantile; `sampler` requires evaluating representativeness. With multi-shard fixtures, independent ground truth, and predefined error budgets, tests will catch both excessive error and overly expensive configurations.
