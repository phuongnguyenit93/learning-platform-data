# Min, Max, Sum, Avg, Value_Count, and Stats

Elasticsearch not only finds matching documents but can also perform calculations over indexed values. With **metric aggregations**, applications can find the lowest price, highest price, total revenue, average price, value count, or multiple statistics at once without fetching every document back to the service to sum manually.

This lesson belongs to the **Basic Aggregations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It focuses on six commonly used metric aggregations: `min`, `max`, `sum`, `avg`, `value_count`, and `stats`. You will learn how to determine the set of documents being computed, choose fields with appropriate data types, handle missing values and multi-valued fields, read responses, combine metrics with filter/bucket aggregations, and integrate via the Java API Client or Spring Data Elasticsearch.

## 1. What Is a Metric Aggregation?

Aggregations are Elasticsearch's server-side data summarization mechanism. A **metric aggregation** computes one or more numeric values from field values of matching documents.

| Aggregation | Result | Business question |
| --- | --- | --- |
| `min` | Minimum value | What is the price of the cheapest product? |
| `max` | Maximum value | What is the largest order? |
| `sum` | Sum of values | What is the total revenue of the order set? |
| `avg` | Arithmetic mean | What is the average selling price? |
| `value_count` | Number of values read from the field | How many rating values have been recorded? |
| `stats` | Count, min, max, avg, sum | Need a statistical summary of a field |

Metric aggregations typically return a single value or a statistics object. They do not create buckets by group like `terms` aggregations; each metric is computed over the document set received by the aggregation.

~~~mermaid
flowchart TD
    A["Search request"] --> B["Query: select documents"]
    B --> C["Matching document set"]
    C --> D["Read field values"]
    D --> E["Metric aggregations"]
    E --> F["min / max"]
    E --> G["sum / avg"]
    E --> H["value_count"]
    E --> I["stats"]
    F --> J["aggregations in response"]
    G --> J
    H --> J
    I --> J
~~~

For example, given three products priced at 1,290,000, 890,000, and 590,000:

- `min(price)` = 590,000.
- `max(price)` = 1,290,000.
- `sum(price)` = 2,770,000.
- `avg(price)` ≈ 923,333.33.
- `value_count(price)` = 3 if each document has exactly one `price` value.

## 2. Which Document Set Is an Aggregation Computed Over?

In a Search API request, the query determines the input document set for aggregations. If no query is declared, Elasticsearch defaults to `match_all`, meaning aggregations can evaluate all documents in the target index (within access permissions and executing shards).

Example computing only the price of active products:

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "lowest_price": {
      "min": {
        "field": "price"
      }
    }
  }
}
~~~

Here:

- `query` selects only documents with `status = active`.
- `lowest_price` computes only over documents matching the query.
- `size: 0` requests no hits list; the response focuses on aggregations.

### 2.1. Query Filters and Aggregations

If you need to compute metrics over a shared dataset, place the conditions in the query:

~~~json
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } },
        { "term": { "category": "audio" } },
        { "range": { "created_at": { "gte": "2026-01-01", "lt": "2027-01-01" } } }
      ]
    }
  },
  "aggs": {
    "price_stats": {
      "stats": {
        "field": "price"
      }
    }
  }
}
~~~

`price_stats` aggregates only the prices of active products in the `audio` category created in 2026.

If you need metrics with different conditions in the same request, use `filter` aggregations to create separate subsets:

~~~json
{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "all_active_price": {
      "avg": {
        "field": "price"
      }
    },
    "in_stock": {
      "filter": {
        "term": {
          "in_stock": true
        }
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price"
          }
        }
      }
    }
  }
}
~~~

`all_active_price` computes the average across all active products. `in_stock.average_price` computes only over active products that are in stock.

### 2.2. Why Is size Commonly Set to 0?

Aggregations do not need a hits list if the service only displays metrics. Setting `size: 0` avoids returning unnecessary document `_source` payloads and reduces response size.

`size: 0` does not mean Elasticsearch skips reading documents or that aggregations are free. The cluster still executes the query and computes metrics over the relevant values.

## 3. Data Requirements and Mapping

Metric aggregations require fields with compatible data types. For `min`, `max`, `sum`, `avg`, and `stats`, common examples are numeric fields:

| Mapping type | Example | Common metrics |
| --- | --- | --- |
| `integer` | Product quantity | `min`, `max`, `sum`, `avg`, `value_count`, `stats` |
| `long` | Price in minor units, view counts | Numeric metrics |
| `float` / `double` | Rating score, coefficients | Numeric metrics |
| `scaled_float` | Scaled price or ratio | Numeric metrics |
| `keyword` | Codes, labels, tags | `value_count` to count values |

`min`, `max`, `sum`, `avg`, and `stats` require values that can be processed arithmetically. You cannot take a meaningful average over a plain `text` string. `value_count` is broader: it counts values read from the field, though the field must still support appropriate access/aggregation.

### 3.1. Numeric Mapping Example

~~~http
PUT /orders-metrics-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "total_amount": {
        "type": "long"
      },
      "tax_rate": {
        "type": "scaled_float",
        "scaling_factor": 10000
      },
      "item_count": {
        "type": "integer"
      },
      "rating": {
        "type": "float"
      }
    }
  }
}
~~~

In this example:

- `total_amount` uses `long` to store monetary amounts in the business's smallest unit, such as VND or cents.
- `tax_rate` uses `scaled_float` to store decimal values using the chosen scale.
- `item_count` is an integer.
- `rating` is a floating-point number.

For currency, define a consistent storage unit. Using integers in minor units typically avoids binary floating-point representation errors. If using `scaled_float`, choose an appropriate `scaling_factor` and understand that values are stored scaled.

### 3.2. Doc Values and Aggregatability

Elasticsearch typically uses **doc values** for efficient field value access during sorting and aggregations. Doc values are enabled by default for most compatible field types such as numeric, `keyword`, and `date`; `text` fields generally do not have doc values by default.

Check mapping:

~~~http
GET /orders-metrics-lab/_mapping
~~~

Notes:

- Numeric fields are generally suitable for metric aggregations.
- A `keyword` field can be used with `value_count`, but cannot be used with `avg` to compute an arithmetic mean.
- `text` is designed for full-text search, not metric aggregations.
- Do not enable `fielddata` on `text` just to perform numeric aggregations; it can consume heap memory and does not turn strings into numbers.
- If you need to compute over a value currently stored as a string, design the mapping/ingest pipeline properly or create a separate numeric field.

## 4. Min Aggregation

`min` returns the smallest value of the field across documents evaluated by the aggregation.

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "minimum_price": {
      "min": {
        "field": "price"
      }
    }
  }
}
~~~

Illustrative response:

~~~json
{
  "aggregations": {
    "minimum_price": {
      "value": 590000.0
    }
  }
}
~~~

`value` is the lowest price found. Elasticsearch may represent numeric results as floating-point numbers in the response even when the source field is `long`.

### 4.1. Min with a Filter

Find the lowest price among audio products in stock:

~~~json
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "in_stock": true } }
      ]
    }
  },
  "aggs": {
    "minimum_audio_price": {
      "min": {
        "field": "price"
      }
    }
  }
}
~~~

A metric does not inherently understand the business condition "in stock"; the condition must live in a query/filter or a filter aggregation.

### 4.2. No Values Present

If the document set has no valid values for the field, `min` may return `value: null`. Handle `null` in your application rather than treating it as 0. A lowest price of 0 and having no values are two different states.

## 5. Max Aggregation

`max` returns the largest value:

~~~http
GET /orders/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "largest_order": {
      "max": {
        "field": "total_amount"
      }
    }
  }
}
~~~

Response:

~~~json
{
  "aggregations": {
    "largest_order": {
      "value": 85000000.0
    }
  }
}
~~~

Applications commonly use `max` to:

- Find the order with the highest total amount.
- Find the highest rating score.
- Find the largest stock quantity.
- Check whether measured values exceed a threshold.

### 5.1. Combining Min and Max

If you need both ends of a price range:

~~~json
{
  "size": 0,
  "aggs": {
    "price_min": {
      "min": {
        "field": "price"
      }
    },
    "price_max": {
      "max": {
        "field": "price"
      }
    }
  }
}
~~~

A single request can execute multiple metric aggregations over the same document set. There is no need to send two separate requests when they share the same query scope.

## 6. Sum Aggregation

`sum` adds all values of the field across the document set:

~~~http
GET /orders/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "paid_revenue": {
      "sum": {
        "field": "total_amount"
      }
    }
  }
}
~~~

Response:

~~~json
{
  "aggregations": {
    "paid_revenue": {
      "value": 125000000.0
    }
  }
}
~~~

Here `sum` adds only `total_amount` values from documents with `status = paid`.

### 6.1. Sum with Multi-Valued Fields

If a document has an array numeric field:

~~~json
{
  "daily_sales": [100, 200, 300]
}
~~~

the metric aggregation operates on the indexed values of the field. `sum` includes all three values, giving a total of 600. It does not automatically pick a single representative value per document.

Therefore, confirm whether a field is single-valued or multi-valued before interpreting business results. An array of ratings cannot be treated as a single rating per document.

### 6.2. Sum and Numeric Precision

With a `long` field, the source values are integers, yet metric responses are often represented as floating-point numbers. For very large datasets or strict financial precision requirements, understand numeric representation limits in Elasticsearch, JSON, and your client language.

Recommendations:

- Store money in minor units as integers/longs.
- Avoid converting to `float` in the application layer unnecessarily.
- Check value ranges to avoid overflow in downstream systems.
- Format currency units in the business/UI layer rather than attributing currency semantics to the `sum` aggregation.

## 7. Avg Aggregation

`avg` computes the arithmetic mean of field values:

\[
\mathrm{avg} = \frac{\mathrm{sum\ of\ values}}{\mathrm{count\ of\ values}}
\]

Example:

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "average_price": {
      "avg": {
        "field": "price"
      }
    }
  }
}
~~~

If the three values are 1,290,000, 890,000, and 590,000:

\[
\frac{1,290,000 + 890,000 + 590,000}{3}
= 923,333.33\ldots
\]

Illustrative response:

~~~json
{
  "aggregations": {
    "average_price": {
      "value": 923333.3333333334
    }
  }
}
~~~

Actual decimals may have minor discrepancies due to numeric types and floating-point representation. Round for display according to business rules in the application layer.

### 7.1. Avg Ignores Documents Missing the Field

By default, documents without a value for the aggregated field do not contribute to the denominator. Example:

| Document | `rating` |
| --- | ---: |
| A | 4 |
| B | 5 |
| C | Missing |

The average is:

\[
\frac{4 + 5}{2} = 4.5
\]

It is not divided by 3. If the business treats missing ratings as 0, define that explicitly and use `missing` appropriately or normalize data at ingest time; do not assume Elasticsearch treats missing as 0.

### 7.2. Avg on Multi-Valued Fields

If one document has `rating: [4, 5]` and another has `rating: [3]`, `avg` averages across all three values: `(4 + 5 + 3) / 3 = 4`. It does not average per document first and then average across documents.

If the business needs "average rating per product, then average across products", you must model or compute this in two appropriate steps; you cannot derive that calculation from a single `avg` over an array.

## 8. Value Count Aggregation

`value_count` counts **the number of values read from the field**, not the number of distinct values and not necessarily the number of documents.

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "number_of_price_values": {
      "value_count": {
        "field": "price"
      }
    }
  }
}
~~~

Response:

~~~json
{
  "aggregations": {
    "number_of_price_values": {
      "value": 3
    }
  }
}
~~~

### 8.1. Value Count Differs from Document Count

Suppose there are three documents:

| Document | `tags` |
| --- | --- |
| A | `["audio", "wireless"]` |
| B | `["audio"]` |
| C | Field missing |

`value_count(tags)` is 3: two values in A and one value in B. The number of documents with at least one `tags` value is 2. The total number of documents in the query set is 3.

Therefore:

- `value_count` counts values.
- A `terms` bucket's `doc_count` counts documents belonging to that bucket.
- `hits.total` counts documents matching the query according to the `track_total_hits` policy.

These three concepts are not interchangeable in all cases.

If a field is single-valued and always present on every document in the query set, `value_count(field)` may equal that document count. That is a property of the data, not a general guarantee of the aggregation.

### 8.2. Value Count Is Not Cardinality

`value_count` counts every occurrence of a value, including duplicates. `cardinality` estimates the number of **distinct** values using an approximation algorithm.

Example:

| Document | `brand` |
| --- | --- |
| A | `acme` |
| B | `acme` |
| C | `other` |

`value_count(brand)` = 3, while `cardinality(brand)` is approximately 2 distinct values. With array fields, the difference is even more pronounced.

### 8.3. Value Count on Keyword Fields

You can use `value_count` to count tags, codes, or `keyword` values:

~~~json
{
  "size": 0,
  "aggs": {
    "tag_values": {
      "value_count": {
        "field": "tags"
      }
    }
  }
}
~~~

If the field does not exist in a document, that document contributes no value. Check your mapping and field accessibility via doc values.

## 9. Stats Aggregation

`stats` combines five basic statistics for a field into a single aggregation:

- `count`
- `min`
- `max`
- `avg`
- `sum`

Example:

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "price_summary": {
      "stats": {
        "field": "price"
      }
    }
  }
}
~~~

Illustrative response:

~~~json
{
  "aggregations": {
    "price_summary": {
      "count": 3,
      "min": 590000.0,
      "max": 1290000.0,
      "avg": 923333.3333333334,
      "sum": 2770000.0
    }
  }
}
~~~

`stats` is convenient when a dashboard needs multiple metrics for the same field. Instead of declaring five separate metrics, you only need one `stats` aggregation.

### 9.1. What Is count in stats?

`stats.count` is the number of values evaluated by the aggregation. If a document has an array field with two values, both contribute to `count`. Documents without the field do not contribute unless a `missing` policy is configured.

Therefore, `stats.count` typically corresponds to `value_count` on the same field and data scope. It does not automatically equal the number of documents matching the query.

### 9.2. Stats on Fields with Missing Data

If some documents do not have the field:

- `count` counts only existing values.
- `min`, `max`, and `avg` are based only on evaluated values.
- `sum` adds evaluated values.

If there are no values at all, `count` is 0; `min`, `max`, and `avg` have no finite values and may be represented as `null` in the response; `sum` typically returns 0. Handle the empty case explicitly in the application layer.

### 9.3. Stats or Multiple Separate Metrics?

| Need | Choice |
| --- | --- |
| Need all of count, min, max, avg, sum on the same field | `stats` |
| Only need min and max | Two separate metrics |
| Need metrics across different fields | Declare the corresponding aggregations |
| Need variance, standard deviation, and extended statistics | `extended_stats` |

`extended_stats` is another metric aggregation that additionally provides variance, standard deviation, and bounds. It is beyond the six core calculations in this lesson, but is the next step when analyzing numeric distributions.

## 10. Missing Values and the missing Parameter

Documents lacking a field or lacking an indexed value for the field are normally skipped by metric aggregations. This matters because `avg`, `sum`, and `count` can produce different results if the business treats missing as 0.

Some metric aggregations support the `missing` parameter to substitute a value for documents without the field:

~~~json
{
  "size": 0,
  "aggs": {
    "average_discount_with_zero": {
      "avg": {
        "field": "discount",
        "missing": 0
      }
    }
  }
}
~~~

With `missing: 0`, a document without `discount` is counted as having value 0 in this aggregation. Count and average then change in a way that carries a different business meaning.

Example:

| Document | Discount |
| --- | ---: |
| A | 100 |
| B | Missing |
| C | 50 |

Without `missing`:

\[
\mathrm{avg} = \frac{100 + 50}{2} = 75
\]

With `missing: 0`:

\[
\mathrm{avg} = \frac{100 + 0 + 50}{3} = 50
\]

Not every missing field should be replaced with 0. For instance, an unrated item is different from a rating of 0; an unknown price is different from a free price. Choose `missing` according to the data definition, not merely to avoid `null`.

If you need to distinguish documents without the field from documents with value 0, add a `filter` aggregation with `exists` or use appropriate metrics/logic to measure data coverage.

## 11. Multi-Valued Fields and Nested Data

### 11.1. Numeric Arrays

A numeric field can hold a single value or an array:

~~~json
{
  "product_id": "p-1",
  "ratings": [4.0, 5.0, 4.5]
}
~~~

Metric aggregations operate on the field's values. With `ratings` above:

- `min` = 4.0.
- `max` = 5.0.
- `sum` = 13.5.
- `avg` = 4.5.
- `value_count` = 3.
- `stats.count` = 3.

If each document has multiple values, metrics are weighted by the number of values rather than each document necessarily having equal weight.

### 11.2. Nested Fields

If data is mapped as `nested`, values reside in nested documents. To aggregate over nested fields, you generally need a `nested` aggregation to switch scope to the nested documents:

~~~json
{
  "size": 0,
  "aggs": {
    "items": {
      "nested": {
        "path": "items"
      },
      "aggs": {
        "average_item_price": {
          "avg": {
            "field": "items.price"
          }
        }
      }
    }
  }
}
~~~

The `average_item_price` metric is computed over nested item values within the `items` scope. If the field is a regular `object` (not `nested`), indexing behavior and semantics differ; verify the mapping before choosing an aggregation.

## 12. Combining Multiple Metrics in One Request

A dashboard may need the lowest price, highest price, average price, and total price. Declare them together:

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "price_min": {
      "min": {
        "field": "price"
      }
    },
    "price_max": {
      "max": {
        "field": "price"
      }
    },
    "price_sum": {
      "sum": {
        "field": "price"
      }
    },
    "price_avg": {
      "avg": {
        "field": "price"
      }
    },
    "price_count": {
      "value_count": {
        "field": "price"
      }
    },
    "price_stats": {
      "stats": {
        "field": "price"
      }
    }
  }
}
~~~

Each aggregation has an application-defined name. The response places results under `aggregations` using those exact names.

You do not need to declare both the five separate metrics and `stats` on the same field if `stats` already provides everything needed. The example above intentionally includes both for comparison so learners can see that `stats.count`, `stats.min`, `stats.max`, `stats.avg`, and `stats.sum` correspond to the individual metrics.

## 13. Metric Aggregations Inside Bucket Aggregations

Metrics can be placed inside buckets to compute statistics per group. Example computing average and maximum price by category:

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price"
          }
        },
        "maximum_price": {
          "max": {
            "field": "price"
          }
        },
        "price_stats": {
          "stats": {
            "field": "price"
          }
        }
      }
    }
  }
}
~~~

Abbreviated response:

~~~json
{
  "aggregations": {
    "by_category": {
      "buckets": [
        {
          "key": "audio",
          "doc_count": 12,
          "average_price": {
            "value": 1150000.0
          },
          "maximum_price": {
            "value": 2500000.0
          },
          "price_stats": {
            "count": 12,
            "min": 350000.0,
            "max": 2500000.0,
            "avg": 1150000.0,
            "sum": 13800000.0
          }
        }
      ]
    }
  }
}
~~~

Inside each bucket:

- `doc_count` is the number of documents in the category bucket.
- `average_price` is the average of `price` values in that bucket.
- `maximum_price` is the highest price in the bucket.
- `price_stats` is the field's statistics in the bucket.

`doc_count` and `price_stats.count` can differ if some documents lack `price` or if the field is multi-valued.

### 13.1. Metrics Inside a Filter Bucket

Example computing total revenue specifically for paid orders:

~~~json
{
  "size": 0,
  "aggs": {
    "paid_orders": {
      "filter": {
        "term": {
          "status": "paid"
        }
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "total_amount"
          }
        },
        "order_amount_stats": {
          "stats": {
            "field": "total_amount"
          }
        }
      }
    }
  }
}
~~~

The filter bucket returns its own `doc_count`, and child metrics compute only over documents inside the bucket.

## 14. Reading Responses and Handling Them in Applications

Metric aggregations typically produce responses like:

~~~json
{
  "aggregations": {
    "minimum_price": {
      "value": 590000.0
    },
    "price_summary": {
      "count": 3,
      "min": 590000.0,
      "max": 1290000.0,
      "avg": 923333.3333333334,
      "sum": 2770000.0
    }
  }
}
~~~

Handling notes:

- Read results by the aggregation name declared by the application.
- Check whether `value` is `null` before casting to primitive types.
- Distinguish a metric's `count` from a bucket's `doc_count`.
- Format currencies, percentages, and units in the application layer.
- Do not assume `avg` has a fixed number of decimal places.
- If the query response reports shard failures or timeouts, aggregation numbers may not represent the entire dataset.

### 14.1. Java API Client

Example with the Elasticsearch Java API Client, assuming `client` is configured:

~~~java
var response = client.search(s -> s
        .index("products")
        .size(0)
        .aggregations("price_stats", a -> a
            .stats(st -> st
                .field("price")
            )
        )
        .aggregations("price_count", a -> a
            .valueCount(vc -> vc
                .field("price")
            )
        ),
    ProductDoc.class
);

var stats = response.aggregations()
    .get("price_stats")
    .stats();

double min = stats.min();
double max = stats.max();
double avg = stats.avg();
double sum = stats.sum();
long count = stats.count();

var valueCount = response.aggregations()
    .get("price_count")
    .valueCount()
    .value();
~~~

This snippet illustrates the modern Java API Client builder style; exact packages, imports, and accessors depend on the client version. In production code, verify aggregation keys and variant types before calling accessors, and handle response errors, timeouts, and shard failures.

When individual metrics are needed:

~~~java
.aggregations("min_price", a -> a.min(m -> m.field("price")))
.aggregations("max_price", a -> a.max(m -> m.field("price")))
.aggregations("sum_price", a -> a.sum(s -> s.field("price")))
.aggregations("avg_price", a -> a.avg(v -> v.field("price")))
~~~

### 14.2. Spring Data Elasticsearch

Spring Data Elasticsearch lets you build native aggregations through its query abstraction and read results from `SearchHits` or the aggregation container depending on the version. A representative example:

~~~java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.term(t -> t
        .field("status")
        .value("active")
    ))
    .withAggregation("price_stats",
        Aggregation.of(a -> a.stats(s -> s.field("price")))
    )
    .withMaxResults(0)
    .build();

SearchHits<ProductDoc> hits =
    operations.search(query, ProductDoc.class);
~~~

Builder names, overloads, and how aggregation results are retrieved vary across Spring Data Elasticsearch versions. Check your project's dependency version and use the corresponding aggregation container; when full control over the Elasticsearch response is needed, you can call the Java API Client directly.

## 15. Lab: Product Price and Rating Statistics

Let's create a test index with price, ratings, and discount:

~~~http
PUT /products-metrics-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "price": {
        "type": "long"
      },
      "ratings": {
        "type": "float"
      },
      "discount": {
        "type": "long"
      },
      "tags": {
        "type": "keyword"
      }
    }
  }
}
~~~

Add three documents:

~~~http
POST /products-metrics-lab/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{"index":{"_id":"p-1"}}
{"name":"Tai nghe Bluetooth","category":"audio","status":"active","price":1290000,"ratings":[4.5,5.0],"discount":100000,"tags":["wireless","noise-canceling"]}
{"index":{"_id":"p-2"}}
{"name":"Tai nghe có dây","category":"audio","status":"active","price":890000,"ratings":[4.0],"tags":["wired"]}
{"index":{"_id":"p-3"}}
{"name":"Loa Bluetooth mini","category":"audio","status":"inactive","price":590000,"ratings":[],"discount":50000,"tags":["wireless"]}
~~~

### Step 1. Compute min, max, sum, and avg

~~~http
GET /products-metrics-lab/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "min_price": {
      "min": {
        "field": "price"
      }
    },
    "max_price": {
      "max": {
        "field": "price"
      }
    },
    "total_price": {
      "sum": {
        "field": "price"
      }
    },
    "average_price": {
      "avg": {
        "field": "price"
      }
    }
  }
}
~~~

Expected results across the two active documents:

| Metric | Value |
| --- | ---: |
| Min | 890,000 |
| Max | 1,290,000 |
| Sum | 2,180,000 |
| Avg | 1,090,000 |

### Step 2. Count Rating Values

~~~http
GET /products-metrics-lab/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "rating_values": {
      "value_count": {
        "field": "ratings"
      }
    },
    "rating_stats": {
      "stats": {
        "field": "ratings"
      }
    }
  }
}
~~~

Expected results:

- `rating_values.value = 3`.
- `rating_stats.count = 3`.
- `rating_stats.min = 4.0`.
- `rating_stats.max = 5.0`.
- `rating_stats.sum = 13.5`.
- `rating_stats.avg = 4.5`.

There are two active documents, yet three rating values because `p-1` contains two ratings. This is an essential distinction between value count and document count.

### Step 3. Handling Missing Discounts

Without replacing missing values:

~~~http
GET /products-metrics-lab/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "discount_stats": {
      "stats": {
        "field": "discount"
      }
    }
  }
}
~~~

Only `p-1` and `p-3` have a discount; `count` is 2, `sum` is 150,000, and `avg` is 75,000.

If the business defines a missing discount as 0:

~~~http
GET /products-metrics-lab/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "discount_stats_with_zero": {
      "stats": {
        "field": "discount",
        "missing": 0
      }
    }
  }
}
~~~

Now `p-2` is counted as having a discount of 0: `count` is 3, `sum` remains 150,000, and `avg` is 50,000. Explain why both results are valid yet represent two different business definitions.

### Step 4. Compute Metrics by Category

~~~http
GET /products-metrics-lab/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "price_stats": {
          "stats": {
            "field": "price"
          }
        }
      }
    }
  }
}
~~~

Notice that `doc_count` of the `audio` bucket is 3, while `price_stats.count` is also 3 because every document has one price. If you omit `price` on one document, those two numbers will differ.

### Step 5. Compare Total Hits with value_count

~~~http
GET /products-metrics-lab/_search
Content-Type: application/json

{
  "track_total_hits": true,
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "rating_value_count": {
      "value_count": {
        "field": "ratings"
      }
    }
  }
}
~~~

Results:

- `hits.total.value = 2` active documents.
- `rating_value_count.value = 3` rating values.

Explain why `value_count` cannot be used in place of total document count.

## 16. Performance and Operational Notes

Metric aggregations are generally efficient when fields are mapped properly and query scope is appropriately bounded. However, computing over very large document sets still consumes resources.

Principles:

- Use `size: 0` when hits are not needed.
- Set a query/filter to restrict the document set to the exact business scope.
- Use numeric fields with appropriate doc values.
- Avoid complex runtime scripts if the metric can be computed from indexed fields.
- Do not repeat multiple individual aggregations on the same field when `stats` suffices.
- Limit nesting metrics under many high-cardinality buckets.
- Measure latency and memory on production-like data.
- Check for shard failures/timeouts before publishing aggregated figures.

### 16.1. Metric Aggregations and Shards

Elasticsearch distributes data across multiple shards. Each shard computes its portion of a metric, and results are then reduced to produce the final answer. For `sum`, partial sums are combined across shards; for `min`/`max`, extrema are selected from shard results; `avg` and `stats` combine counts and sums appropriately.

If a shard fails while the request permits partial results, the aggregation response may exclude that shard's data. Never treat a partial figure as a complete index-wide total. Check `timed_out`, `_shards.failed`, and `failures` before using metrics for critical reporting.

### 16.2. Floating-Point Representation and Rounding

`avg`, `sum`, and other metric results may be represented as floating-point numbers. Numbers like `0.1` do not always have an exact finite binary representation; responses may show more decimal digits than expected.

Practical rules:

- Store monetary data as integers in minor units whenever possible.
- Round only when displaying or at defined business boundaries.
- Do not use formatted strings (such as `"1.290.000 đ"`) as fields for numeric aggregations.
- Do not use `float` in the application for monetary amounts when `long` or `BigDecimal` is more appropriate.
- Verify conversion from JSON numbers to application data types.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `avg` on a `text` field | Cannot compute a valid arithmetic mean | Map the field as numeric |
| Enabling `fielddata` on `text` just to aggregate | Consumes heap and still has wrong data semantics | Create proper numeric/`keyword` fields |
| Using `value_count` to count documents | Counts values, which can exceed document count | Use `hits.total` or bucket `doc_count` as appropriate |
| Treating `value_count` as distinct count | Duplicate values are counted multiple times | Use `cardinality` when a distinct estimate is needed |
| Assuming missing means 0 | Average/sum is misinterpreted | Define the missing policy explicitly |
| Forgetting array fields | Metrics are weighted per value | Check single-valued vs. multi-valued |
| Computing `avg` on an array while expecting equal weight per document | Result differs from expectations | Remodel or aggregate in two steps |
| Treating `stats.count` as document count | `count` is the number of field values | Compare against `doc_count`/`hits.total` |
| Aggregating the entire index when only active items are needed | Metrics include irrelevant data | Set query/filter scope |
| Forgetting `size: 0` | Response includes unnecessary hits | Return only aggregations if the UI does not need documents |
| Using `sum` on uncontrolled floating-point money | Unclear precision/rounding errors | Use integer minor units or `scaled_float` |
| Ignoring shard failures | Publishing incomplete metrics as complete | Inspect response metadata |
| Nesting metrics under overly large buckets | Increases bucket count and reduce cost | Limit buckets/cardinality |

## 18. Self-Check Exercises

1. Given three price values 100, 200, and 500, compute `min`, `max`, `sum`, `avg`, and `stats`.
2. Distinguish `value_count`, `hits.total`, and `doc_count`.
3. One document has `ratings: [4, 5]`, and another has `ratings: [3]`. What do `value_count` and `avg` return?
4. Why does `avg` skip documents without the field? When does `missing: 0` produce a more accurate result?
5. When should you use `stats` instead of five separate metric aggregations?
6. A monetary field is mapped as `keyword`. Why are `sum`/`avg` inappropriate? How should the data model be changed?
7. Why can `stats.count` differ from a bucket's `doc_count`?
8. How do you compute the average price only for active, in-stock products?
9. Write a request with two filter buckets: paid orders and cancelled orders; each bucket has `sum` and `avg` on `total_amount`.
10. If a shard fails while computing `sum`, should the application publish that figure as system-wide total revenue? Explain.
11. For a nested field `items.price`, which aggregation is needed before calling `avg`?
12. Describe how to store and format currency to minimize rounding errors when summing and averaging.

## 19. Summary

`min`, `max`, `sum`, `avg`, `value_count`, and `stats` are foundational metric aggregations for computing over field values of matching documents. `min`/`max` find extrema; `sum` adds values; `avg` computes the mean over present values; `value_count` counts values; `stats` returns `count`, `min`, `max`, `avg`, and `sum` together.

To get accurate results, verify query scope, numeric/`keyword` mappings, doc values, missing values, multi-valued fields, and nested paths. In particular, never confuse field value counts with document counts or distinct value counts. For dashboards and reports, use `size: 0`, limit bucket counts, check for shard failures, and format numbers in the application layer.

Once you understand how metric aggregations read and combine field values, you can build price, revenue, rating, and operational analytics dashboards directly in Elasticsearch while safely integrating results via the Java API Client or Spring Data Elasticsearch.

### References

- [Elasticsearch – Aggregations](https://www.elastic.co/docs/explore-analyze/query-filter/aggregations)
- [Elasticsearch – Min aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-min-aggregation)
- [Elasticsearch – Max aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-max-aggregation)
- [Elasticsearch – Sum aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-sum-aggregation)
- [Elasticsearch – Average aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-avg-aggregation)
- [Elasticsearch – Value count aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-valuecount-aggregation)
- [Elasticsearch – Stats aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-stats-aggregation)
- [Elasticsearch – Doc values](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values)
- [Elasticsearch – Numeric field types](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/number)
- [Spring Data Elasticsearch – Search operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html)
