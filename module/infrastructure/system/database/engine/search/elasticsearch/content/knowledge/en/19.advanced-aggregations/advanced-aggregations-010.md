# Validating Aggregation Numbers Against Missing or Skewed Data

## 1. Why must aggregations be validated?

A dashboard might show total products, product counts per category, average price, number of brands, or unique customers. A query succeeding with all expected fields in the response does not mean those numbers accurately reflect business reality.

Aggregation figures can be skewed or misinterpreted for many reasons:

- **Wrong scope:** the top-level query already filtered out a subset of documents; readers interpret the result as index-wide statistics.
- **Missing values:** documents exist, but the field has no indexed value due to omitted keys, `null`, empty arrays, `null_value`, `ignore_above`, or `ignore_malformed`.
- **Different counting units:** `doc_count` counts documents, whereas `value_count` counts indexed values; multi-valued fields make these two numbers diverge.
- **Skewed distributions:** a few very large or very frequent values can make averages, top buckets, and summary metrics misleading.
- **Distributed results:** `terms` aggregation distributes execution across shards; top buckets and document counts can carry approximation error because each shard sends only a subset of candidates.
- **Approximate estimates:** `cardinality` uses an estimation algorithm to count distinct values and is not an exact count in all cases.
- **Document model:** nested documents, duplicate records, or repeatedly ingested events can cause counts to differ from the business entities being measured.

This lesson builds a validation workflow to verify figures before publishing aggregations to dashboards, reports, or business decisions. The focus is on pinpointing denominators, detecting missing data, measuring outlier impact, understanding distributed aggregation limits, and cross-checking results via the REST API.

This lesson belongs to the **Advanced Aggregations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, and document analytics—from mapping, analyzers, Query DSL, and relevance scoring to aggregations and vector search—alongside shard administration, query optimization, security, backups, and Java/Spring Data Elasticsearch integration.

After this lesson, you will be able to:

1. Identify the exact query scope and denominator for every aggregation.
2. Distinguish `doc_count`, `value_count`, metric `count`, and unique business entities.
3. Inspect missing fields, explicit nulls, empty strings, empty arrays, and unindexed values.
4. Detect outliers and skewed distributions using `stats`, `extended_stats`, and `percentiles`.
5. Interpret `doc_count_error_upper_bound`, `sum_other_doc_count`, `size`, and `shard_size` in `terms`.
6. Use `composite` to sequentially scan buckets by key.
7. Understand `cardinality` estimation error and pick an appropriate `precision_threshold`.
8. Establish a validation suite, reconcile figures, and document caveats before releasing dashboards.

> **Scope:** Examples use the Elasticsearch REST API via Kibana Dev Tools Console. Sample response values are illustrative or derived from lab data; actual results depend on mappings, shards, queries, and indexed documents.

## 2. Defining query scope and denominator

### 2.1. Which documents does the aggregation count over?

For standard aggregations, the top-level query determines the input document set. Bucket aggregations narrow that set further using their own conditions; metric aggregations compute over documents or values within each bucket.

~~~http
GET /products/_search
{
  "size": 0,
  "query": {
    "term": {
      "is_active": true
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      }
    },
    "missing_price": {
      "missing": {
        "field": "price_vnd"
      }
    }
  }
}
~~~

Both `by_category` and `missing_price` examine only active products. If a dashboard says "number of products in the entire catalog" while the request filters `is_active=true`, that number is actually the count of active products.

Before interpreting any figure, write down:

- Which index or alias is queried?
- Which top-level queries and filters are active?
- What extra conditions do child aggregations apply?
- Is the counting unit documents, field values, buckets, or business entities?
- Are documents excluded by tenant, status, time range, or ACL?

### 2.2. hits.total, doc_count, and size do not mean the same thing

| Field | Meaning |
|---|---|
| `hits.total` | Number of hits matching the query—exact or a lower bound depending on `track_total_hits` |
| `hits.hits` | Actual returned documents; count capped by `size` |
| `bucket.doc_count` | Number of documents in the bucket |
| `value_count.value` | Total number of indexed values for a field across the document set |
| `avg.count` or `stats.count` | Number of valid values used by the metric |

`size: 0` only asks Elasticsearch not to return the hits list. It does not make aggregations run over 0 documents. Conversely, `size: 10` does not restrict aggregations to the first 10 documents.

### 2.3. Name and record the denominator directly in reports

When publishing a metric, never just write "Missing price = 2". Write "2/11 active products in query scope lack an indexed value for `price_vnd`". The denominator clarifies missingness within the search scope versus across the entire catalog.

If you need ratios, you can use pipeline aggregations like `bucket_script`, but first verify that numerator and denominator share the same query scope and counting unit. A syntactically valid division still produces a wrong ratio if the numerator counts documents while the denominator counts values.

### 2.4. Query scope vs. global scope

The top-level query is part of a metric's definition. If you intentionally use `global` to calculate an index-wide baseline, label that broader scope clearly and re-apply tenant/ACL filters inside the `global` bucket when needed.

In multi-tenant systems, never treat a top-level tenant filter as a security barrier for `global`: `global` ignores the top-level query. Only return numbers after re-enforcing permissions and valid data scopes in child aggregations.

## 3. Checking missing data and counting units

### 3.1. doc_count vs. value_count

A document can hold multiple values in the same field. For instance, a product with two tags `coffee` and `grinder`:

- Contributes 1 to `doc_count`.
- Contributes 2 to `value_count` on `tags`.

Thus `value_count` is not the count of documents having the field when the field can be multi-valued. To find how many documents have at least one indexed value, use an `exists` query or subtract the `missing` bucket from total documents in the same query scope.

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "tag_values": {
      "value_count": {
        "field": "tags"
      }
    },
    "missing_tags": {
      "missing": {
        "field": "tags"
      }
    }
  }
}
~~~

Compare `tag_values.value` against the count of documents having tags to detect multi-valued fields. If you need the count of documents with at least one tag, use `exists` in a query or a matching `filter` aggregation; do not use `value_count` as a document denominator.

### 3.2. Metric count vs. bucket doc_count

Suppose a bucket has 100 documents, yet `stats.count` on `price_vnd` is only 92. That means 8 documents in the bucket did not contribute a numeric value to the metric. They may lack the field, hold explicit `null`, hold empty arrays, or contain values omitted from indexing by the mapping.

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "active": {
      "filter": {
        "term": {
          "is_active": true
        }
      },
      "aggs": {
        "price_stats": {
          "stats": {
            "field": "price_vnd"
          }
        },
        "missing_price": {
          "missing": {
            "field": "price_vnd"
          }
        }
      }
    }
  }
}
~~~

Within the same bucket, `active.doc_count` is the document count; `price_stats.count` is the count of numeric values used by the metric; `missing_price.doc_count` counts documents without an indexed value. If the field is single-valued with clean mapping and data, `price_stats.count + missing_price.doc_count` typically equals `active.doc_count`. For multi-valued fields, `value_count` and `stats.count` can exceed the number of documents having the field.

### 3.3. Missing, null, empty array, and empty string

Elasticsearch aggregations rely on indexed values, not simply checking whether `_source` contains a key. For a `keyword` field, common cases are:

| Source data | Typical indexed value | Enters `missing` bucket? |
|---|---|---|
| Property omitted | None | Yes |
| `"brand": null` | None, unless `null_value` is set | Yes if no `null_value` |
| `"brand": []` | No elements | Yes |
| `"brand": ""` | Empty keyword term | No |
| `"brand": ["A", "B"]` | Two keyword values | No |

For `text` fields, an analyzer may strip empty or whitespace-only strings; check the exact analyzer. Do not generalize `keyword` behavior to all field types.

### 3.4. null_value replaces only explicit nulls

A mapping with `null_value` replaces explicit `null` with a substitute indexed value. Documents omitting the property remain missing:

~~~http
PUT /products_null_check
{
  "mappings": {
    "properties": {
      "brand": {
        "type": "keyword",
        "null_value": "UNKNOWN"
      }
    }
  }
}
~~~

If a document sends `brand: null`, the term `UNKNOWN` is indexed. If a document omits `brand`, no term is created. When validating, separate the `missing` bucket from a filter checking sentinel values like `UNKNOWN`.

### 3.5. Mappings can keep _source values out of aggregations

Not everything visible in `_source` can be searched or aggregated:

- `ignore_above` on `keyword` skips strings exceeding the threshold; the document still exists, but the field has no indexed value for that string.
- `ignore_malformed` skips values matching the wrong type instead of rejecting the document; metrics never see skipped values.
- `null_value` replaces explicit `null` with a sentinel, altering `missing` results.
- Analyzers/normalizers can transform or drop tokens; field semantics must come from the actual mapping.

When `missing` counts look unusually high, inspect both the mapping and `_source`. Looking only at raw JSON will miss why a field lacks indexed values.

### 3.6. Cross-checking missing with exists

~~~http
GET /products/_search
{
  "size": 0,
  "query": {
    "bool": {
      "must_not": [
        {
          "exists": {
            "field": "price_vnd"
          }
        }
      ]
    }
  }
}
~~~

`must_not exists` matches documents without an indexed value in hits. `missing` aggregation counts those documents inside the current aggregation scope. Both should give the same count under equivalent query scopes; if they differ, check the top-level query, parent buckets, and mappings.

## 4. Validating skewed distributions and outliers

### 4.1. Averages can mask the bulk of the data

Suppose the prices of 9 products are:

`180,000, 190,000, 200,000, 210,000, 250,000, 720,000, 950,000, 1,750,000, 8,500,000`

The 8,500,000 value is far above the rest. The average is pulled up to roughly 1,438,889, while the median (50th percentile) is 250,000. If a dashboard displays only the average, viewers might assume most products cost around 1.44 million, even though half cost no more than 250,000.

The average is mathematically correct; it is simply sensitive to outliers. Always inspect the distribution rather than a single number.

### 4.2. Using stats and extended_stats

`stats` returns `count`, `min`, `max`, `avg`, and `sum`. `extended_stats` adds standard deviation, variance, and sigma bounds:

~~~http
GET /products/_search
{
  "size": 0,
  "query": {
    "term": {
      "is_active": true
    }
  },
  "aggs": {
    "price_stats": {
      "stats": {
        "field": "price_vnd"
      }
    },
    "price_extended": {
      "extended_stats": {
        "field": "price_vnd",
        "sigma": 2
      }
    }
  }
}
~~~

Read the fields in order:

- `count`: number of field values used by the metric, not necessarily document count.
- `min` and `max`: check the value range and catch obvious outliers.
- `avg`: arithmetic mean, sensitive to extreme values.
- `sum`: useful for totals, provided units and duplicates are verified.
- `std_deviation` and `variance`: describe dispersion; large standard deviation suggests a wide spread or outliers.

A large standard deviation does not by itself prove a value is erroneous. Cross-check against business rules, data sources, and percentiles.

### 4.3. Using percentiles to inspect the distribution

`percentiles` returns percentile milestones. The 50th percentile corresponds to the median; the 95th percentile marks the threshold that roughly 95% of observed values do not exceed:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "price_percentiles": {
      "percentiles": {
        "field": "price_vnd",
        "percents": [50, 75, 90, 95, 99]
      }
    }
  }
}
~~~

The `percentiles` aggregation defaults to the t-digest estimation algorithm in Elasticsearch. Results are approximate; error depends on distribution and compression settings. Do not treat every percentile as exact merely because the response prints decimals.

When checking skewed data, compare median against average, P90/P95/P99 against `max`, and track changes over time. If P99 spikes while the median stays steady, a small group of extreme values may be present.

### 4.4. Percentile ranks answer the inverse question

To find where a specific value sits in the distribution, use `percentile_ranks`:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "price_ranks": {
      "percentile_ranks": {
        "field": "price_vnd",
        "values": [500000, 1000000, 2000000]
      }
    }
  }
}
~~~

Business question example: "What percentage of products are priced at or below 1,000,000 VND?" `percentile_ranks` estimates the share of values less than or equal to the queried thresholds. This remains an estimate, not a strict product classification.

### 4.5. Do not delete outliers just to make averages look nice

When spotting anomalous values, verify first:

1. Are units consistent (VND vs. thousands of VND)?
2. Was there a data type mix-up or decimal parsing issue?
3. Are there duplicate records or repeatedly ingested events?
4. Is the value valid in the business domain (industrial goods, bulk packs, collectibles)?
5. Do outliers originate from a specific source, tenant, category, or time window?

Exclude values only based on confirmed business rules. If you need to report both overall figures and rule-filtered figures, define two clearly named filter buckets and state the exclusion criteria.

### 4.6. Matching metrics to the question

| Question | Metrics to inspect | Caveats to note |
|---|---|---|
| Average price | `avg` | Sensitive to outliers |
| Typical price | `percentiles` at 50 | Median may still not represent every subgroup |
| Upper tail of distribution | P90/P95/P99 | Approximate, can fluctuate |
| Data boundaries | `min`, `max` | Sensitive to a single bad value |
| Spread | `extended_stats` | Standard deviation does not identify causes |
| Total value | `sum` | Must verify units and exclude duplicates |

## 5. Validating terms aggregation across multiple shards

### 5.1. Why can top buckets have error?

`terms` aggregation executes distributedly. Each shard sends its local candidate buckets to the coordinating node, which merges candidates to build the global top buckets.

Under the default descending document count order, a shard might omit a term with a moderate local count on that shard, even if summing across all shards puts that term in the global top list. Returned buckets can therefore miss part of their document count.

This error is not data loss in the index. It stems from per-shard candidate selection designed to reduce inter-node data transfer.

### 5.2. Reading doc_count_error_upper_bound

You can ask Elasticsearch to return the maximum estimated count error per bucket:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "top_categories": {
      "terms": {
        "field": "category",
        "size": 5,
        "show_term_doc_count_error": true
      }
    }
  }
}
~~~

The response can look like:

~~~json
{
  "aggregations": {
    "top_categories": {
      "doc_count_error_upper_bound": 12,
      "sum_other_doc_count": 430,
      "buckets": [
        {
          "key": "coffee-grinder",
          "doc_count": 120,
          "doc_count_error_upper_bound": 3
        }
      ]
    }
  }
}
~~~

The numbers above illustrate the structure:

- `doc_count_error_upper_bound` at the aggregation level is the upper bound on bucket document count error under supported configurations/orderings.
- `doc_count_error_upper_bound` on each bucket gives the error bound specific to that bucket.
- `sum_other_doc_count` is the total document count across buckets omitted due to `size`; it is not the count of missing documents.
- `doc_count` is the merged count for the bucket, which can be a lower count whenever the upper bound is greater than 0.

With multi-valued fields, a document can appear in multiple buckets; thus the sum of returned bucket counts plus `sum_other_doc_count` can exceed the number of unique documents in query scope.

Under default `_count: desc` ordering, Elasticsearch can calculate upper bounds. When sorting buckets by other criteria—such as `_key` or a sub-aggregation—error may not be bounded in the same way; the response may report `-1`. Never interpret `-1` as zero error.

### 5.3. size and shard_size serve two different roles

- `size`: final number of buckets returned to the client.
- `shard_size`: number of candidate buckets each shard sends to the coordinator before merging.

Raising `size` returns more buckets to the client, without necessarily making top bucket counts more accurate. Raising `shard_size` improves the chance each shard sends enough candidates so the coordinator computes more accurate counts, at the cost of extra CPU, heap, and network traffic.

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "top_categories": {
      "terms": {
        "field": "category",
        "size": 10,
        "shard_size": 100,
        "show_term_doc_count_error": true
      }
    }
  }
}
~~~

Increase `shard_size` judiciously while watching error bounds, latency, heap, and shard counts. Do not set an arbitrarily large number across all dashboards.

### 5.4. min_doc_count and shard_min_doc_count

`min_doc_count` applies after shards merge buckets, so it expresses a global document count threshold. `shard_min_doc_count` drops buckets on each shard before sending candidates; if set too high, a term spread thinly across many shards can be dropped from all candidates despite a large global total.

When avoiding dropped terms in distributed data, be cautious with `shard_min_doc_count`. During validation, start with defaults and measure error before optimizing.

### 5.5. Not all terms sort orders provide useful error bounds

By default `terms` sorts by `_count desc`, the common case for finding top terms. When sorting by `_key`, Elasticsearch can guarantee ordered bucket keys and count error can be zero in supported cases. When sorting by a metric sub-aggregation or `_count asc`, global top buckets can be harder to determine; error bounds may be unavailable or top results may lack the same guarantees.

If the requirement is "find every group and its exact count," do not use top-N `terms` and assume you have all data. Consider `composite` to scan buckets by key.

## 6. Scanning all buckets with composite aggregation

### 6.1. Why terms is not a complete list

`terms` typically returns top-N buckets by `size`. If there are 50,000 categories or customer IDs, the default response will not contain them all. `sum_other_doc_count` shows documents live in omitted buckets, without listing all those keys.

When you need to inspect every group, use `composite` aggregation. Composite builds buckets from one or more key sources and supports pagination with `after`.

### 6.2. First request

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "all_categories": {
      "composite": {
        "size": 2,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category"
              }
            }
          }
        ]
      }
    }
  }
}
~~~

Abbreviated response may look like:

~~~json
{
  "aggregations": {
    "all_categories": {
      "after_key": {
      "category": "coffee-beans"
      },
      "buckets": [
        {
          "key": {
            "category": "accessory"
          },
          "doc_count": 3
        },
        {
          "key": {
            "category": "coffee-beans"
          },
          "doc_count": 4
        }
      ]
    }
  }
}
~~~

This example illustrates structure; key order depends on sort direction and source definitions. Keep the exact `after_key` returned in the response.

### 6.3. Subsequent request

Pass `after` equal to `after_key` from the previous response:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "all_categories": {
      "composite": {
        "size": 2,
        "after": {
          "category": "coffee-beans"
        },
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category"
              }
            }
          }
        ]
      }
    }
  }
}
~~~

Repeat until no buckets remain or `after_key` is absent from the response. Do not construct `after` from the last bucket if the response already returns `after_key`; use the exact server-returned token.

### 6.4. Multi-key composite

You can group by multiple key sources, such as `category` and `brand`:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "category_brand": {
      "composite": {
        "size": 100,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category"
              }
            }
          },
          {
            "brand": {
              "terms": {
                "field": "brand",
                "missing_bucket": true
              }
            }
          }
        ]
      }
    }
  }
}
~~~

`missing_bucket: true` tells `composite` to emit a bucket for documents lacking an indexed value in that source. Without this option, documents missing a source value are omitted from composite buckets—an important difference when reconciling totals.

`composite` is great for exports, reconciliation, and scanning all keys. It is not a direct replacement for top-N by metric: `composite` sorts by key sources, so you cannot directly request "top 10 categories by revenue" as with `terms` ordering. For top-N by metric, use an appropriate aggregation and account for error; for enumerating all keys, `composite` is the right fit.

### 6.5. Composite is not free

Scanning all buckets still costs work proportional to the number of keys and pages. Remember to:

- Pick a page size balancing request count and payload size.
- Keep query, source definitions, and sort order fixed across pages.
- Use `after_key` from responses rather than synthesizing tokens.
- Set timeouts and cap concurrency.
- Use PIT if a stable snapshot is needed while the index changes during traversal.
- Explicitly handle `missing_bucket` for each source.

## 7. Validating cardinality and unique entities

### 7.1. Cardinality is an estimate

`cardinality` aggregation uses HyperLogLog++ to estimate the number of distinct values. This algorithm saves memory compared to storing every unique key, but the output is approximate and can have a small margin of error.

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "unique_customers": {
      "cardinality": {
        "field": "customer_id"
      }
    }
  }
}
~~~

Do not present this result as an exact count if the business requires exact reconciliation. For trend dashboards or large-scale metrics, `cardinality` is very useful; for billing, auditing, or reconciliation requiring exact numbers, choose a different verification method.

### 7.2. Tuning precision_threshold

`precision_threshold` tunes the expected precision versus memory cost of `cardinality`:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "unique_customers": {
      "cardinality": {
        "field": "customer_id",
        "precision_threshold": 10000
      }
    }
  }
}
~~~

In Elasticsearch, the default is typically 3,000 and the supported maximum is 40,000. Higher thresholds improve accuracy—especially at low/medium cardinality—at the expense of higher memory usage. This does not guarantee exactness for every count below the threshold.

Choose the threshold by comparing against a dataset where exact counts are known, measuring real error across distributions, and considering shard counts and concurrent aggregations. Do not blindly set 40,000 on every request.

### 7.3. Cardinality fields must have clean semantics

Counting distinct `customer_id` values is meaningful only if:

- The field has an aggregation-friendly mapping, usually `keyword` or numeric with doc values.
- Customer IDs are consistently normalized (e.g., not mixing `C-001` and `c-001` for the same customer).
- Missing customer IDs are handled intentionally: excluded from distinct counts or grouped into an unidentified bucket.
- IDs are not reused across tenants if counting system-wide customers.

If IDs are only unique per tenant, system-wide distinct customer counts may need a combined tenant + customer ID key. Never count an ambiguous identifier and report it as unique users.

### 7.4. Cross-checking cardinality with composite

For small datasets or offline audits, you can use `composite` to iterate through all unique keys and count the returned buckets. Example:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "customer_keys": {
      "composite": {
        "size": 500,
        "sources": [
          {
            "customer": {
              "terms": {
                "field": "customer_id"
              }
            }
          }
        ]
      }
    }
  }
}
~~~

Paginate through all pages using `after_key` and count the returned buckets. This takes multiple requests and requires snapshot handling if data changes; it is better suited for offline reconciliation than synchronous dashboard requests.

Do not sum `doc_count` across buckets to get unique customer count: one customer can have multiple documents. Count the unique keys, or use `cardinality` and clearly label it as an estimate.

## 8. Checking the document model and duplicates

### 8.1. One document does not always equal one business entity

Elasticsearch counts documents. If each order has multiple line items indexed as separate documents, `doc_count` counts line items rather than orders. If events are ingested twice under different IDs, aggregations count duplicates as well.

Before naming a metric, verify whether the indexed entity is a product, order, order line, event, or nested child. If you need unique orders while storing multiple documents per order, use an order identifier field and count distinct values (`cardinality` estimate or an exact audit process).

### 8.2. Nested documents have their own counting unit

Use this example only when `offers` is mapped as `nested`. Nested aggregations execute on nested documents, so `doc_count` inside a nested scope counts nested children rather than parent documents. To return to counting parents, use `reverse_nested`:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "offers": {
      "nested": {
        "path": "offers"
      },
      "aggs": {
        "by_seller": {
          "terms": {
            "field": "offers.seller_id"
          },
          "aggs": {
            "parent_products": {
              "reverse_nested": {}
            }
          }
        }
      }
    }
  }
}
~~~

`offers.by_seller.buckets[*].doc_count` counts nested offer documents per seller. `parent_products.doc_count` in each bucket counts the parent products having at least one offer from that seller. The two figures answer two different questions.

### 8.3. Checking for duplicates before trusting counts

Common checks include:

- Comparing total document count against distinct business IDs.
- Looking for the same event ID or external ID appearing multiple times.
- Checking idempotency keys and `_id` rules at ingest.
- Comparing totals across source, tenant, and time window.
- Using `terms` or `composite` on IDs to spot keys with `doc_count > 1` on manageable audit sets.

Never delete duplicates automatically just because two documents share similar fields. Confirm identifier keys and business rules before modifying data.

## 9. Validation workflow before publishing metrics

A practical workflow should follow this sequence:

1. **Confirm the business question:** are we counting documents, values, groups, or unique entities?
2. **Lock the scope:** index/alias, tenant, time window, status, and query filters.
3. **Inspect the mapping:** field types, doc values, analyzers/normalizers, `null_value`, `ignore_above`, `ignore_malformed`.
4. **Check missingness:** compare `doc_count`, metric `count`, `value_count`, `missing`, and `exists`.
5. **Check distribution:** inspect `min`, `max`, `avg`, median, and percentiles.
6. **Check buckets:** inspect error bounds, `sum_other_doc_count`, `size`, and `shard_size`; use `composite` when all keys must be read.
7. **Check uniqueness:** label `cardinality` as an estimate; cross-check exact counts on samples or batch audits when needed.
8. **Check entity model:** verify duplicates, nested children, and parent counts.
9. **Independent reconciliation:** pick a sample that can be hand-computed or compared against a system of record / SQL warehouse using the same snapshot and filters.
10. **Document caveats:** data timestamp, query scope, mapping version, approximate algorithms, and accepted tolerances.

## 10. REST API lab: validating missingness, skew, terms, and cardinality

This lab creates the `aggregation_validation_demo` index with three primary shards and 12 mock products. The data includes explicit `null`, absent fields, empty strings, empty arrays, multi-valued tags, repeated customer IDs, and one very large price. Run on a practice cluster; if the index name already exists, pick a new name and use it consistently across all requests without deleting any index containing real data.

### 10.1. Step 1 — Create mapping and shards

~~~http
PUT /aggregation_validation_demo
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "brand": {
        "type": "keyword",
        "null_value": "UNKNOWN"
      },
      "is_active": { "type": "boolean" },
      "in_stock": { "type": "boolean" },
      "price_vnd": { "type": "long" },
      "customer_id": { "type": "keyword" },
      "tags": { "type": "keyword" }
    }
  }
}
~~~

Three primary shards help demonstrate distributed aggregation behavior. `number_of_replicas: 0` keeps a local lab simple; production requires replicas matching availability needs.

### 10.2. Step 2 — Index intentional test data

~~~http
POST /aggregation_validation_demo/_bulk?refresh=wait_for
{ "index": { "_id": "P-101" } }
{ "product_id": "P-101", "title": "Coffee grinder mini", "category": "grinder", "brand": "Acme", "is_active": true, "in_stock": true, "price_vnd": 950000, "customer_id": "C-1", "tags": ["coffee", "grinder"] }
{ "index": { "_id": "P-102" } }
{ "product_id": "P-102", "title": "Coffee grinder pro", "category": "grinder", "brand": null, "is_active": true, "in_stock": false, "price_vnd": 1750000, "customer_id": "C-1", "tags": ["coffee", "premium"] }
{ "index": { "_id": "P-103" } }
{ "product_id": "P-103", "title": "Coffee grinder compact", "category": "grinder", "brand": "Acme", "is_active": true, "in_stock": true, "price_vnd": 720000, "customer_id": "C-2", "tags": ["coffee", "compact"] }
{ "index": { "_id": "P-104" } }
{ "product_id": "P-104", "title": "Coffee beans roasted", "category": "beans", "brand": "RoastCo", "is_active": true, "in_stock": true, "price_vnd": 180000, "customer_id": "C-3", "tags": ["coffee", "beans"] }
{ "index": { "_id": "P-105" } }
{ "product_id": "P-105", "title": "Coffee beans daily", "category": "beans", "is_active": true, "in_stock": true, "price_vnd": 190000, "customer_id": "C-3", "tags": ["coffee", "beans"] }
{ "index": { "_id": "P-106" } }
{ "product_id": "P-106", "title": "Coffee beans organic", "category": "beans", "brand": "", "is_active": true, "in_stock": true, "price_vnd": 210000, "customer_id": "C-4", "tags": ["beans", "organic"] }
{ "index": { "_id": "P-107" } }
{ "product_id": "P-107", "title": "Coffee grinder industrial", "category": "grinder", "brand": "Acme", "is_active": true, "in_stock": true, "price_vnd": 8500000, "customer_id": "C-5", "tags": ["industrial", "grinder"] }
{ "index": { "_id": "P-108" } }
{ "product_id": "P-108", "title": "Coffee accessory filter", "category": "accessory", "brand": "Other", "is_active": true, "in_stock": true, "price_vnd": 250000, "customer_id": "C-6", "tags": ["accessory"] }
{ "index": { "_id": "P-109" } }
{ "product_id": "P-109", "title": "Coffee accessory brush", "category": "accessory", "brand": "Other", "is_active": true, "in_stock": true, "price_vnd": null, "customer_id": "C-6", "tags": ["accessory", "coffee"] }
{ "index": { "_id": "P-110" } }
{ "product_id": "P-110", "title": "Coffee accessory scoop", "category": "accessory", "brand": "Other", "is_active": true, "in_stock": true, "tags": [] }
{ "index": { "_id": "P-111" } }
{ "product_id": "P-111", "title": "Coffee grinder archived", "category": "grinder", "brand": "Acme", "is_active": false, "in_stock": false, "price_vnd": 1100000, "customer_id": "C-7", "tags": ["coffee", "grinder"] }
{ "index": { "_id": "P-112" } }
{ "product_id": "P-112", "title": "Coffee beans espresso", "category": "beans", "brand": "RoastCo", "is_active": true, "in_stock": true, "price_vnd": 200000, "customer_id": "C-8", "tags": ["coffee", "beans"] }
~~~

Intentional data properties:

- `P-102` sends `brand: null`; mapping replaces explicit `null` with term `UNKNOWN`.
- `P-105` omits the `brand` property; this is a true missing field.
- `P-106` has `brand` as an empty string; for `keyword`, this is an indexed term.
- `P-109` has `price_vnd: null`; `P-110` omits price; neither has an indexed price value.
- `P-110` has `tags: []`; no tags are indexed and `customer_id` is also omitted.
- `P-101` and `P-102` share customer `C-1`; `P-104` and `P-105` share `C-3`; `P-108` and `P-109` share `C-6`.
- `P-107` has price 8,500,000 VND to create an outlier; `P-111` is inactive to test query scope.

### 10.3. Step 3 — Count denominator and missing values in the same scope

~~~http
GET /aggregation_validation_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "is_active": true
    }
  },
  "aggs": {
    "active_products": {
      "filter": {
        "match_all": {}
      },
      "aggs": {
        "price_stats": {
          "stats": {
            "field": "price_vnd"
          }
        },
        "missing_price": {
          "missing": {
            "field": "price_vnd"
          }
        },
        "missing_brand": {
          "missing": {
            "field": "brand"
          }
        },
        "missing_tags": {
          "missing": {
            "field": "tags"
          }
        },
        "tag_value_count": {
          "value_count": {
            "field": "tags"
          }
        }
      }
    }
  }
}
~~~

With the sample data, `active_products` has 11 documents. Price has 9 indexed values, so `price_stats.count` is 9 and `missing_price.doc_count` is 2 (`P-109`, `P-110`). `missing_brand.doc_count` is 1 (`P-105`); `P-102` is not missing because explicit `null` was replaced by `UNKNOWN`. `missing_tags.doc_count` is 1 (`P-110`). `tag_value_count.value` is 19 because `tags` is multi-valued and a document can contribute two terms.

This is a key cross-check: 11 documents does not mean 11 price values or 11 tag values.

### 10.4. Step 4 — Compare average against median and outlier

~~~http
GET /aggregation_validation_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "is_active": true
    }
  },
  "aggs": {
    "price_stats": {
      "extended_stats": {
        "field": "price_vnd",
        "sigma": 2
      }
    },
    "price_percentiles": {
      "percentiles": {
        "field": "price_vnd",
        "percents": [50, 75, 90, 95, 99]
      }
    }
  }
}
~~~

Active prices have 9 values totaling 12,950,000 VND; the average is roughly 1,438,889 VND, whereas the median is 250,000 VND. The wide gap comes from `P-107` priced at 8,500,000 VND. Inspect P90/P95/P99 and `max` to understand the upper tail; do not remove `P-107` until confirming it is a business error.

### 10.5. Step 5 — Check top categories and error metadata

~~~http
GET /aggregation_validation_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "is_active": true
    }
  },
  "aggs": {
    "top_categories": {
      "terms": {
        "field": "category",
        "size": 2,
        "show_term_doc_count_error": true
      }
    }
  }
}
~~~

In the sample data, global counts are `grinder = 4`, `beans = 4`, `accessory = 3`. With `size: 2`, the response returns two buckets of count 4 and `sum_other_doc_count` of 3 for the omitted `accessory` bucket. Because the sample is small, error bounds may be 0; that does not prove `terms` is always exact at scale. Check metadata and test a larger distributed dataset when evaluating shard candidate errors.

### 10.6. Step 6 — Scan all categories with composite

~~~http
GET /aggregation_validation_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "is_active": true
    }
  },
  "aggs": {
    "all_categories": {
      "composite": {
        "size": 2,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category"
              }
            }
          }
        ]
      }
    }
  }
}
~~~

The data has three keys: `accessory` (3), `beans` (4), `grinder` (4). Take `after_key` from the response and send the next request with `after` inside `composite`. Continue until no buckets remain; do not assume one page contains all categories.

### 10.7. Step 7 — Compare cardinality against distinct keys

~~~http
GET /aggregation_validation_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "is_active": true
    }
  },
  "aggs": {
    "estimated_unique_customers": {
      "cardinality": {
        "field": "customer_id",
        "precision_threshold": 10000
      }
    },
    "missing_customer": {
      "missing": {
        "field": "customer_id"
      }
    },
    "customer_document_counts": {
      "terms": {
        "field": "customer_id",
        "size": 20
      }
    }
  }
}
~~~

In the sample data, customer IDs with indexed values are `C-1`, `C-2`, `C-3`, `C-4`, `C-5`, `C-6`, and `C-8`; `cardinality` is expected to be around 7, and `missing_customer` is 1 (`P-110`). `customer_document_counts` shows `C-1`, `C-3`, and `C-6` each have two documents. Documents with a customer ID total 10, while unique customers total 7.

`cardinality` is an estimate; a small sample lets you observe semantics, not prove zero error at scale.

### 10.8. Step 8 — Separate query scope from global scope

~~~http
GET /aggregation_validation_demo/_search
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "coffee grinder"
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  },
  "aggs": {
    "all_products": {
      "global": {},
      "aggs": {
        "active_products": {
          "filter": {
            "term": {
              "is_active": true
            }
          }
        }
      }
    }
  }
}
~~~

Hits contain only the four active grinders (`P-101`, `P-102`, `P-103`, `P-107`). The `global` bucket starts from all 12 documents; its child `active_products` counts 11. This demonstrates two distinct denominators inside one response.

Do not change multiple factors at once. When numbers diverge, isolate the cause across query scope, mapping, distribution, shards, or entity model, then re-run the same validation suite.

## 11. Common errors and diagnostics

### 11.1. Metric count is smaller than bucket doc_count

**Cause:** documents belong to the bucket, but the metric field lacks an indexed value—due to omission, explicit `null`, empty array, `ignore_above`, or `ignore_malformed`.

**Resolution:** run `missing` aggregation and `exists` query in the same query scope; inspect mapping and `_source`; confirm whether the field is single-valued or multi-valued before reconciling counts.

### 11.2. value_count is greater than document count

**Cause:** fields contain multiple values per document.

**Resolution:** use `doc_count` when the question asks for documents; use `value_count` when it asks for indexed values. Never use `value_count` as a document denominator.

### 11.3. Unusually high average

**Cause:** outliers, mismatched units, duplicates, or skewed distributions.

**Resolution:** compare median/P50, P90/P95/P99, `min`/`max`, and `extended_stats`; segment by source or category to isolate the skewing group. Exclude values only per confirmed business rules.

### 11.4. Terms bucket counts differ from reference source

**Cause:** truncated shard candidates, sort order lacking useful error bounds, `shard_min_doc_count` too high, or the two sources do not share the same snapshot/query scope.

**Resolution:** read `doc_count_error_upper_bound` and `sum_other_doc_count`; retain default descending count order when error bounds are needed; raise `shard_size` carefully; use `composite` to scan all keys and reconcile.

### 11.5. Sum of terms buckets does not equal total documents

**Cause:** response only includes top-N, documents can hold multiple field values, fields are missing, or filter/query scopes differ.

**Resolution:** check `size`, `sum_other_doc_count`, `missing` buckets, and multi-valued fields. Do not sum bucket `doc_count` values if a document can appear under multiple keys.

### 11.6. Cardinality differs from manual count

**Cause:** `cardinality` is an estimate; keys may lack normalization or reference samples may have a different scope.

**Resolution:** verify the ID field, tenant, missing-value policy, and query scope; tune `precision_threshold` based on benchmarks; use `composite` scans or exact reference sources for audit batches.

### 11.7. Global aggregation returns larger numbers than expected

**Cause:** `global` ignores the entire top-level query, including tenant, status, and ACL filters.

**Resolution:** re-apply authorized conditions inside child aggregations or avoid `global`. Verify security controls before returning metrics.

### 11.8. Nested count mistaken for parent count

**Cause:** nested aggregations count nested documents.

**Resolution:** use `reverse_nested` to return to the parent scope when the business question asks for parent documents; name metrics to distinguish child counts from parent counts.

## 12. Self-check exercises

### Exercise 1 — Denominator of missing

A top-level query selects 500 active products. A `missing` aggregation on `brand` returns `doc_count = 25`.

**Answer:** The missing brand rate is 25/500 = 5% within active products. Do not report this as 5% of the entire index unless the query includes all products.

### Exercise 2 — Doc count and value count

There are 10 documents. Six have one tag, two have three tags, and two have no tags.

**Answer:** `doc_count` of the set is 10; `value_count` of `tags` is 6 + 2×3 = 12; `missing` tags is 2. Do not treat 12 as the number of tagged documents.

### Exercise 3 — Explicit null with null_value

A keyword mapping has `null_value = UNKNOWN`. Document A sends `brand: null`; Document B omits `brand`.

**Answer:** A is indexed with `UNKNOWN` and does not enter `missing`; B has no indexed value and enters `missing`. To count replaced explicit nulls, filter for term `UNKNOWN`.

### Exercise 4 — Outliers affecting average

Nine values are 180,000, 190,000, 200,000, 210,000, 250,000, 720,000, 950,000, 1,750,000, and 8,500,000.

**Answer:** Average is approximately 1,438,889; median is 250,000. The largest value pulls the average up; inspect percentiles and verify business rules before excluding it.

### Exercise 5 — Terms and shard_size

`terms` returns the top 5 buckets. `sum_other_doc_count` is large and `doc_count_error_upper_bound` is nonzero.

**Answer:** Documents exist in omitted buckets, and top bucket counts have an error upper bound. Check `size`, `shard_size`, and query scope; do not treat the top 5 as an exhaustive list.

### Exercise 6 — Composite or terms?

A report needs to iterate over all 80,000 customer IDs and count documents per ID.

**Answer:** Use `composite` pagination by customer ID, looping with `after_key` until complete. Top-N `terms` does not guarantee returning all keys. `composite` does not sort directly by metric count.

### Exercise 7 — Cardinality

`cardinality` on `customer_id` returns 9,980. The business needs exact counts for invoice reconciliation.

**Answer:** Do not treat 9,980 as exact because `cardinality` is an estimate. Use an appropriate exact/batch audit process, such as a `composite` scan over a snapshot reconciled against a system of record.

### Exercise 8 — Nested counts

One product has four offers. A nested aggregation counts 4; `reverse_nested` counts 1.

**Answer:** There are four nested offer documents belonging to one parent product. If the dashboard needs product counts, use the `reverse_nested` count.

## 13. Pre-publication validation checklist

- [ ] Metric clearly documents the entity and counting unit.
- [ ] Index/alias, query scope, tenant, status, and time window are recorded.
- [ ] Denominator and numerator share the same query scope.
- [ ] `hits.total`, `doc_count`, `value_count`, and metric `count` are distinguished.
- [ ] Missing fields, explicit nulls, empty arrays, and empty strings are checked.
- [ ] `null_value`, `ignore_above`, `ignore_malformed`, and analyzers/normalizers are checked.
- [ ] Single-valued vs. multi-valued field behavior is confirmed.
- [ ] `min`, `max`, `avg`, median, and percentiles are inspected for skewed distributions.
- [ ] Outliers are business-verified before any exclusion.
- [ ] `terms` aggregations have `doc_count_error_upper_bound` and `sum_other_doc_count` checked.
- [ ] `size`, `shard_size`, `min_doc_count`, and `shard_min_doc_count` are chosen intentionally.
- [ ] `composite` is used when all keys must be scanned.
- [ ] `cardinality` is labeled as an estimate; `precision_threshold` is benchmarked.
- [ ] Duplicates, nested children, and parent counts are separated.
- [ ] Figures are reconciled on the same snapshot against an independent source when needed.
- [ ] Error margins, data timestamp, mapping version, and metric caveats are documented.

## 14. Key takeaways

An aggregation returning a valid response does not guarantee the numbers answer the business question accurately. Define the query scope and denominator first; separate document counts from value counts; verify missingness against indexed values and mappings; and inspect medians and percentiles when data is skewed.

`terms` aggregation can carry count error in multi-shard clusters and returns only top-N buckets. Inspect error bounds, `sum_other_doc_count`, `size`, and `shard_size`; use `composite` when scanning all keys is required. `cardinality` is an estimate—tune `precision_threshold` and reconcile when exactness is mandatory. For nested data or duplicates, clarify which documents represent the target business entity.

Publish numbers only after checking query scope, missing data, distribution, shard behavior, and counting units; document caveats so readers know precisely what each figure measures.

## Official references

- [Elasticsearch — Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation): `size`, `shard_size`, `min_doc_count`, error bounds, and `sum_other_doc_count`.
- [Elasticsearch — Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation): bucket pagination with `after_key` and `missing_bucket`.
- [Elasticsearch — Cardinality aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-cardinality-aggregation): HyperLogLog++, `precision_threshold`, and estimation error.
- [Elasticsearch — Percentiles aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-percentile-aggregation): percentiles and t-digest.
- [Elasticsearch — Extended stats aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-extendedstats-aggregation): variance, standard deviation, and sigma bounds.
- [Elasticsearch — Value count aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-valuecount-aggregation): counting indexed values.
- [Elasticsearch — Missing aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-missing-aggregation): bucketing documents without indexed values.
- [Elasticsearch — Exists query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-exists-query): checking whether a field has indexed values.
- [Elasticsearch — Nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-nested-aggregation): aggregating over nested documents.
- [Elasticsearch — Reverse nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-reverse-nested-aggregation): returning from nested scope to parent documents.
- [Elasticsearch — Keyword field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword): `null_value`, `ignore_above`, and keyword indexing.
- [Elasticsearch — Mapping numeric fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/number): numeric mapping and `ignore_malformed`.
