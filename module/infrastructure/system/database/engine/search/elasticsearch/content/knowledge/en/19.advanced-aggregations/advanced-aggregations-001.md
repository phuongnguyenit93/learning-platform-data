# Composite Aggregation and Bucket Set Pagination with after_key

## 1. Why is bucket set pagination needed?

In the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, Elasticsearch is used for indexing, full-text search, and document analytics. Aggregations group documents into buckets and compute metrics such as order counts, total revenue, or average prices.

A sales report may need to list every combination of category and month. If an index has hundreds of thousands or millions of combinations, a single large aggregation request can produce a heavy response, consume excessive resources, and be hard to process in batches.

`terms` aggregation is well suited for retrieving the top buckets, not for sequentially paginating through an entire bucket set. Elasticsearch provides **composite aggregation** to build buckets from one or more value sources and retrieve them page by page.

Composite aggregation returns `after_key` as a cursor. The next request passes that cursor in the `after` property to fetch the subsequent buckets.

### Learning objectives

After this lesson, you will be able to:

1. Explain bucket aggregations and composite buckets.
2. Distinguish `composite` from `terms`, `cardinality`, and other aggregation types.
3. Combine multiple sources such as `keyword`, `histogram`, and `date_histogram`.
4. Choose source order and sort direction for composite keys.
5. Read `after_key` and pass the exact value into `after`.
6. Paginate through bucket sets without loading all buckets in a single response.
7. Use `missing_bucket`, sub-aggregations, and filters appropriately.
8. Combine PIT when a consistent dataset view must be preserved across multiple requests.
9. Optimize using doc values, page size, and index sorting.
10. Integrate composite aggregations in Java or Spring Data Elasticsearch.

## 2. Bucket aggregations and composite buckets

Aggregations can be broadly divided into two categories:

- **Metric aggregation:** computes a value over a set of documents, such as `sum`, `avg`, `min`, `max`, and `cardinality`.
- **Bucket aggregation:** partitions documents into groups according to criteria, such as `terms`, `date_histogram`, `range`, or `composite`.

Example `terms` aggregation by category:

```http
POST /orders/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
```

Each bucket has a `key` and `doc_count`. Metric aggregations can be nested inside buckets to compute revenue or average prices.

### 2.1. A bucket can be formed from multiple sources

Composite aggregation constructs bucket keys by combining values from multiple sources. For example:

```json
{
  "category": "audio",
  "month": "2026-11",
  "sales_channel": "online"
}
```

The bucket represents that combination of `category`, `month`, and `sales_channel`. Documents sharing that combination fall into the same bucket.

### 2.2. Composite keys are ordered

The order of entries in the `sources` array matters. Composite aggregation orders buckets by source order, from the first source to the last source; each source can choose `asc` or `desc` direction.

If `sources` lists `category` then `month`, bucket ordering is determined by `category` first, then by `month` within each category. This matters because `after_key` acts as a cursor within that composite key order.

## 3. What problems does composite solve?

Composite aggregation fits when you need to iterate sequentially over many buckets, especially for high-cardinality combinations.

Examples:

- Exporting reports per customer and month.
- Scanning all pairs of category and brand.
- Counting orders by tenant, day, and status.
- Processing groups by device and app version.
- Syncing lists of unique keys to another system.

Each request returns a number of buckets bounded by `composite.size`. The next request uses `after` to resume after the previous cursor.

### 3.1. Composite is not just a terms aggregation with a huge size

`terms` aggregation typically returns top buckets by document count or configured ordering. Composite aggregation traverses buckets by composite key and supports cursor pagination.

Raising `terms.size` very high to fetch every bucket can bloat responses and make distributing candidate buckets across shards expensive. Composite is built to retrieve bucket sets across multiple pages.

### 3.2. Composite does not paginate document hits

`after_key` paginates **aggregation buckets**, not documents in `hits.hits`.

Search After uses the sort values of the last hit on a page. Composite uses the bucket's `after_key` object. The two cursors have different structures and purposes.

## 4. Comparing terms, cardinality, and composite

| Need | Suitable aggregation | Meaning |
| --- | --- | --- |
| Get top 10 categories with the most documents | `terms` | Top buckets by count |
| Estimate unique category count | `cardinality` | A metric estimating distinct values |
| Iterate all combinations of `category` and `month` | `composite` | Multi-dimensional buckets and cursor pagination |
| Compute total revenue across all documents | `sum` | A single metric |
| Compute revenue within each category | `terms` + `sum` | Buckets by category, metric per bucket |
| Scan grouped values in stable key order | `composite` | Avoids loading all buckets at once |

### 4.1. Terms aggregation usually returns top buckets

```http
POST /orders/_search
{
  "size": 0,
  "aggs": {
    "top_categories": {
      "terms": {
        "field": "category",
        "size": 20,
        "order": {
          "_count": "desc"
        }
      }
    }
  }
}
```

This request prioritizes the 20 categories with the highest document counts. It has no standard cursor to continue fetching the next page by key across all categories.

### 4.2. Cardinality is an estimate, not a bucket list

`cardinality` returns an estimated count of distinct values. It does not return a list of keys for the application to process group by group.

### 4.3. Composite is not top-N by metric

Composite orders buckets by composite key. It does not sort all buckets globally by `sum(revenue)` or `doc_count` to return a global top N.

If you need top buckets by metric, consider `terms` aggregation with metric ordering when bucket counts and costs are manageable. If you need to traverse all keys in deterministic order, use `composite`.

## 5. Common composite source types

Composite aggregation can combine multiple value source types:

| Source | Data | Usage example |
| --- | --- | --- |
| `terms` | `keyword` or suitable field values | Category, tenant, brand |
| `histogram` | Numeric | Group prices into fixed intervals |
| `date_histogram` | Date | Group by day, week, month |
| `geotile_grid` | Geo point | Group locations into map tiles |

Each source has its own name in the `sources` array. That name becomes the corresponding key inside bucket objects and `after_key`.

### 5.1. Terms source

```json
{
  "category": {
    "terms": {
      "field": "category",
      "order": "asc"
    }
  }
}
```

Used for grouping by `keyword` or other aggregatable field values.

### 5.2. Histogram source

```json
{
  "price_band": {
    "histogram": {
      "field": "price",
      "interval": 500000,
      "order": "asc"
    }
  }
}
```

With an interval of 500,000, prices are grouped into numeric intervals. The key is the bucket value rounded to the interval.

### 5.3. Date histogram source

```json
{
  "month": {
    "date_histogram": {
      "field": "order_date",
      "calendar_interval": "month",
      "order": "asc",
      "format": "yyyy-MM"
    }
  }
}
```

Used to group dates by calendar month. Timezone, offset, and format can be configured when business logic requires.

### 5.4. Calendar interval and fixed interval

- `calendar_interval` follows calendar units such as day, week, month, or year.
- `fixed_interval` uses fixed durations such as `24h` or `30d`.

A calendar month does not have a fixed length of 30 days. Monthly reports usually match `calendar_interval`; fixed-duration analysis may match `fixed_interval`.

### 5.5. Geotile grid source

If the data has a `geo_point` field, a composite source can combine geographic tiles with other dimensions:

```json
{
  "tile": {
    "geotile_grid": {
      "field": "location",
      "precision": 5
    }
  }
}
```

This source is useful for tile-based spatial analytics. Higher precision creates more buckets, so choose it according to map granularity.

## 6. Preparing the lab index

We will build an order report by category and month. Each document is an order record.

Create the `orders-composite-lab` index:

```http
PUT /orders-composite-lab
{
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "sales_channel": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "order_date": {
        "type": "date"
      },
      "amount": {
        "type": "long"
      },
      "quantity": {
        "type": "integer"
      }
    }
  }
}
```

`category`, `tenant_id`, `sales_channel`, and `status` use `keyword` to keep grouping values intact. `order_date` uses `date`, while `amount` and `quantity` use numeric types for metrics.

### 6.1. Why use keyword for grouping fields?

`text` fields are split into tokens by an analyzer. When grouping by intact values such as `audio`, `home-appliance`, or `online-store`, `keyword` is usually the right choice.

`keyword` and numeric fields have doc values enabled by default in standard configurations, supporting efficient aggregations. Check the mapping if fields are customized.

### 6.2. Index sample data

Use the Bulk API with NDJSON:

```http
POST /orders-composite-lab/_bulk?refresh=wait_for
{"index":{"_id":"o-001"}}
{"order_id":"O-001","tenant_id":"tenant-a","category":"audio","sales_channel":"online","status":"paid","order_date":"2026-01-05T10:00:00Z","amount":1490000,"quantity":1}
{"index":{"_id":"o-002"}}
{"order_id":"O-002","tenant_id":"tenant-a","category":"audio","sales_channel":"store","status":"paid","order_date":"2026-01-18T11:00:00Z","amount":2490000,"quantity":1}
{"index":{"_id":"o-003"}}
{"order_id":"O-003","tenant_id":"tenant-a","category":"home","sales_channel":"online","status":"paid","order_date":"2026-02-02T08:30:00Z","amount":3200000,"quantity":2}
{"index":{"_id":"o-004"}}
{"order_id":"O-004","tenant_id":"tenant-b","category":"audio","sales_channel":"online","status":"paid","order_date":"2026-02-12T09:15:00Z","amount":1790000,"quantity":1}
{"index":{"_id":"o-005"}}
{"order_id":"O-005","tenant_id":"tenant-b","category":"home","sales_channel":"store","status":"pending","order_date":"2026-02-20T13:00:00Z","amount":4100000,"quantity":1}
{"index":{"_id":"o-006"}}
{"order_id":"O-006","tenant_id":"tenant-a","category":"books","sales_channel":"online","status":"paid","order_date":"2026-03-03T15:00:00Z","amount":450000,"quantity":3}
{"index":{"_id":"o-007"}}
{"order_id":"O-007","tenant_id":"tenant-b","category":"audio","sales_channel":"store","status":"paid","order_date":"2026-03-11T10:20:00Z","amount":2190000,"quantity":1}
{"index":{"_id":"o-008"}}
{"order_id":"O-008","tenant_id":"tenant-a","category":"home","sales_channel":"online","status":"paid","order_date":"2026-03-25T16:45:00Z","amount":2800000,"quantity":1}
```

The Bulk API requires each action and source to be on its own NDJSON line. Check the response for failed items before running analytics.

Verify:

```http
GET /orders-composite-lab/_count
GET /orders-composite-lab/_mapping
```

If only the eight sample documents exist and all writes succeeded, the expected count is 8.

## 7. Basic composite aggregation by category

Start with a single grouping dimension:

```http
POST /orders-composite-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "categories": {
      "composite": {
        "size": 2,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          }
        ]
      }
    }
  }
}
```

Meaning:

- `size: 0` at the Search API level omits document hits.
- `composite.size: 2` requests at most two buckets on this page.
- `sources` declares how buckets are formed.
- `category` is both the source name and the key name in each bucket.
- The query selects only orders with `status: "paid"`.

### 7.1. Reading the response

The response may contain:

```json
{
  "hits": {
    "total": {
      "value": 7,
      "relation": "eq"
    },
    "hits": []
  },
  "aggregations": {
    "categories": {
      "after_key": {
        "category": "books"
      },
      "buckets": [
        {
          "key": {
            "category": "audio"
          },
          "doc_count": 4
        },
        {
          "key": {
            "category": "books"
          },
          "doc_count": 1
        }
      ]
    }
  }
}
```

This is an illustrative response based on the lab data. The query excluded the `pending` order so only `paid` orders are counted.

`hits.total` is the number of documents matching the query, while `buckets` is the page of buckets returned by the composite aggregation.

### 7.2. Fetching the next page of buckets

In the next request, pass the `after_key` object from the previous response inside `after`:

```http
POST /orders-composite-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "categories": {
      "composite": {
        "size": 2,
        "after": {
          "category": "books"
        },
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          }
        ]
      }
    }
  }
}
```

In practice, copy the exact `after_key` object from the response. Do not construct the cursor manually from the last key in `buckets`.

### 7.3. Distinguishing after and after_key

- The request sends `after` to indicate which composite key to start after.
- The response returns `after_key` for the client to use in the next request.

The two property names differ. Never send `after_key` in place of the request property.

## 8. Multi-dimensional composite aggregation

Real reports often need multiple dimensions. For example, grouping by `category` and month:

```http
POST /orders-composite-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "category_month": {
      "composite": {
        "size": 3,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          },
          {
            "month": {
              "date_histogram": {
                "field": "order_date",
                "calendar_interval": "month",
                "format": "yyyy-MM",
                "order": "asc"
              }
            }
          }
        ]
      }
    }
  }
}
```

Each bucket key has two components:

```json
{
  "key": {
    "category": "audio",
    "month": "2026-01"
  },
  "doc_count": 2
}
```

Buckets are ordered by `category` first, then by `month`. If a category spans multiple months, that category's monthly buckets appear adjacently in the configured order.

### 8.1. Adding a third source

You can add `sales_channel`:

```json
{
  "sales_channel": {
    "terms": {
      "field": "sales_channel",
      "order": "asc"
    }
  }
}
```

The composite key now comprises `category`, `month`, and `sales_channel`. Each unique combination creates a bucket.

### 8.2. Source order changes bucket order

These two configurations do not produce the same ordering:

- `category` → `month`.
- `month` → `category`.

If the application processes month by month first, place `month` as the first source. If you want to scan a category followed by all months for that category, place `category` first.

Do not change source order after issuing a cursor to a client.

## 9. after_key is a cursor, not a page number

Composite aggregation does not use page numbers. It uses a cursor based on the composite key.

- Page 1 returns buckets up to a certain key.
- The response returns `after_key`.
- Page 2 sends `after` set to that object.
- Page 2 continues after the previous key in composite order.
- The process repeats until no buckets remain.

### 9.1. Do not grab the last bucket key manually as after

`after_key` often matches the last bucket's key, though that is not always guaranteed. Always use the exact `after_key` object returned by the server.

Do not do this:

```text
after = buckets[buckets.length - 1].key
```

Do this instead:

```text
after = response.aggregations.category_month.after_key
```

### 9.2. Preserve the entire cursor object

With multi-dimensional composites, the cursor needs keys for every source:

```json
{
  "category": "audio",
  "month": "2026-02",
  "sales_channel": "online"
}
```

Do not drop a property, change data types, or alter date formatting. Copy the exact JSON value returned by Elasticsearch.

### 9.3. A cursor is valid only with the same aggregation configuration

Across pages, keep identical:

- Query and filters.
- Source list.
- Source names and source order.
- Fields and source types.
- `asc`/`desc` ordering.
- Intervals, time zones, offsets, and formats.
- Any settings affecting the bucket set.

Changing the configuration invalidates the ordering represented by the old cursor.

## 10. Loop pattern to iterate all buckets

An application-side loop can look like:

```text
after = null

while true:
    request = buildCompositeRequest(
        size = pageSize,
        sources = fixedSources,
        after = after
    )

    response = executeSearch(request)
    buckets = response.aggregations.groups.buckets

    if buckets is empty:
        stop

    process(buckets)

    if response.aggregations.groups.after_key is absent:
        stop

    after = response.aggregations.groups.after_key
```

This is pseudocode, not syntax for a specific language.

### 10.1. Do not rely on page numbers

Cursor pagination is sequential. To reach page 20, the application must walk the cursors of preceding pages or resume from a valid cursor saved from an earlier run.

You cannot calculate an `after` key by adding a bucket count to a page number.

### 10.2. Handling the last page

Stop when a page returns an empty `buckets` array or the response no longer includes `after_key`. If the final populated page still returns an `after_key`, the subsequent request may return an empty array; this is not an error.

Do not infer termination solely from `buckets.length < pageSize` if the application must follow the exact cursor contract of your Elasticsearch version.

### 10.3. Saving checkpoints for batch jobs

When exporting reports or syncing data, persist `after_key` after successfully processing each page. If the job stops, it can resume from the checkpoint provided the index view and configuration remain compatible.

If snapshot consistency is required, also store the PIT information and its expiration; once a PIT expires, you cannot assume the old cursor continues over the same snapshot.

## 11. Combining metric sub-aggregations

Composite aggregations can contain metric aggregations inside each bucket.

Example calculating revenue, order count, and average order value by category and month:

```http
POST /orders-composite-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "category_month": {
      "composite": {
        "size": 3,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          },
          {
            "month": {
              "date_histogram": {
                "field": "order_date",
                "calendar_interval": "month",
                "format": "yyyy-MM",
                "order": "asc"
              }
            }
          }
        ]
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        },
        "order_count": {
          "value_count": {
            "field": "order_id"
          }
        },
        "average_order_value": {
          "avg": {
            "field": "amount"
          }
        },
        "total_quantity": {
          "sum": {
            "field": "quantity"
          }
        }
      }
    }
  }
}
```

Each bucket returns:

- `doc_count`: number of documents in the bucket.
- `revenue.value`: sum of `amount`.
- `order_count.value`: count of `order_id` values.
- `average_order_value.value`: mean `amount`.
- `total_quantity.value`: sum of `quantity`.

### 11.1. Metrics inside buckets do not alter the cursor

Sub-aggregations only calculate additional metrics for each bucket. The cursor still relies on the composite key from `sources`, not on revenue or averages.

Hence, composite pagination iterates by key rather than sorting all buckets by an internal metric.

### 11.2. top_hits inside a composite bucket

You can add `top_hits` to retrieve a few representative documents per bucket:

```json
{
  "sample_orders": {
    "top_hits": {
      "size": 2,
      "sort": [
        {
          "amount": {
            "order": "desc"
          }
        }
      ],
      "_source": [
        "order_id",
        "amount",
        "order_date"
      ]
    }
  }
}
```

Use a small limit. Fetching many documents per bucket causes responses to grow rapidly when page size is large.

### 11.3. Pipeline aggregations require special care

Composite aggregation is designed to return buckets page by page. Pipeline calculations that need to inspect multiple buckets or the entire bucket set may not work properly across independent pages.

If you need to rank all buckets by a global metric, consider `terms` aggregation with metric ordering when bucket counts are bounded, or write aggregated output to a reporting index and query that index.

Never assume a pipeline running on one page of a `composite` response has visibility into every bucket across the full dataset.

## 12. Query filters and bucket scope

The Search API top-level query determines which documents enter aggregations.

Example selecting only `paid` orders in the first quarter of 2026:

```http
POST /orders-composite-lab/_search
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
            "order_date": {
              "gte": "2026-01-01",
              "lt": "2026-04-01"
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "by_category": {
      "composite": {
        "size": 100,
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
```

Buckets contain only documents satisfying both `status` and `order_date` range.

### 12.1. Filter aggregation vs. query filter

- Query filters restrict the entire document set seen by both search and aggregations.
- `filter` aggregations create a dedicated sub-scope inside the aggregation tree.
- `composite` aggregations create buckets over the document scope they receive.

Place filters according to the desired scope. If all metrics and buckets need only `paid` orders, placing the filter at the query level is usually clearest.

### 12.2. Tenant filters are mandatory data conditions

If a report belongs to one tenant, the tenant filter must be built on the backend from an authenticated identity. Never let clients pass arbitrary tenant IDs if doing so could expose another tenant's data.

Composite aggregation only groups data; it is not an authorization mechanism.

## 13. Missing buckets and null values

By default, documents missing a value for a source do not enter a bucket for that source. To place documents missing a field into a separate group with key `null`, enable `missing_bucket`:

```http
POST /orders-composite-lab/_search
{
  "size": 0,
  "aggs": {
    "by_channel": {
      "composite": {
        "size": 20,
        "sources": [
          {
            "sales_channel": {
              "terms": {
                "field": "sales_channel",
                "missing_bucket": true,
                "order": "asc"
              }
            }
          }
        ]
      }
    }
  }
}
```

When documents lack `sales_channel`, composite aggregation can emit a bucket with key `null` for that source.

### 13.1. Missing is not the same as an empty string

- Field absent or has no indexed value: missing.
- Field holds an empty string: an empty `keyword` value.
- Field holds `"unknown"`: a normal value.

Do not conflate these cases if reporting needs to distinguish unprovided data from explicitly labeled values.

### 13.2. Missing buckets inside cursors

If a composite key contains a `null` source, `after_key` may include a `null` value for that source. Preserve the exact cursor object returned by Elasticsearch; do not strip `null` keys.

### 13.3. Normalizing missing values at ingest

If the business requires a label such as `not_set`, you can normalize it in the application or an ingest pipeline. Only do this when that label cannot collide with valid user-supplied values.

## 14. Multi-valued fields and combination counts

Composite sources are usually used with single-valued fields like `category` or `tenant_id`. If a source field holds multiple values in one document, that document can contribute to multiple bucket keys.

Example:

```json
{
  "category": ["audio", "electronics"],
  "sales_channel": ["online", "partner"]
}
```

When using both fields as composite sources, one document can generate the corresponding value combinations. The number of combinations grows with the product of the value counts across sources.

### 14.1. Beware of combinatorial expansion

If a single document has 5 categories and 4 channels, it can contribute to many combinations. This expands the bucket set more than expected, and `doc_count` reflects documents appearing in multiple buckets per multi-value semantics.

Before creating composites over multi-valued fields:

- Confirm the field truly needs to be multi-valued.
- Clarify whether a document should belong to multiple groups.
- Check average and maximum value counts per document.
- Estimate how many combinations can arise.
- Consider separate relational documents if different semantics are needed.

## 15. Date histogram: time zones, offsets, and calendars

Monthly reports usually follow a business time zone. A UTC timestamp can fall into a different day or month when viewed in local time.

Example `date_histogram` in Vietnam time:

```json
{
  "month": {
    "date_histogram": {
      "field": "order_date",
      "calendar_interval": "month",
      "time_zone": "+07:00",
      "format": "yyyy-MM",
      "order": "asc"
    }
  }
}
```

### 15.1. Choose a consistent time zone

If reporting uses Vietnam time, specify the time zone explicitly rather than relying on client defaults. Use the same time zone setting across all composite pages.

### 15.2. Offsets for custom reporting periods

Some businesses use accounting periods that do not start on the first of the month. `date_histogram` supports `offset` to shift bucket boundaries. Clarify reporting periods and test boundary timestamps carefully.

### 15.3. Changing time zones between pages invalidates the cursor

Time zones and offsets affect bucket keys. Never alter them while continuing with the same `after_key`.

## 16. Paginating with after_key: multi-dimensional example

First page request:

```http
POST /orders-composite-lab/_search
{
  "size": 0,
  "track_total_hits": false,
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
            "order_date": {
              "gte": "2026-01-01",
              "lt": "2027-01-01"
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "category_month": {
      "composite": {
        "size": 2,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          },
          {
            "month": {
              "date_histogram": {
                "field": "order_date",
                "calendar_interval": "month",
                "order": "asc"
              }
            }
          }
        ]
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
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
```

The response may return a page of two buckets and `after_key`:

```json
{
  "aggregations": {
    "category_month": {
      "after_key": {
        "category": "audio",
        "month": 1769904000000
      },
      "buckets": [
        {
          "key": {
            "category": "audio",
          "month": 1767225600000
          },
          "doc_count": 2,
          "revenue": {
            "value": 3980000
          },
          "orders": {
            "value": 2
          }
        },
        {
          "key": {
            "category": "audio",
            "month": "2026-02"
          },
          "doc_count": 1,
          "revenue": {
            "value": 1790000
          },
          "orders": {
            "value": 1
          }
        }
      ]
    }
  }
}
```

Pass the exact `after_key` object in the next page request:

```http
POST /orders-composite-lab/_search
{
  "size": 0,
  "track_total_hits": false,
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
            "order_date": {
              "gte": "2026-01-01",
              "lt": "2027-01-01"
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "category_month": {
      "composite": {
        "size": 2,
        "after": {
          "category": "audio",
          "month": 1769904000000
        },
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          },
          {
            "month": {
              "date_histogram": {
                "field": "order_date",
                "calendar_interval": "month",
                "order": "asc"
              }
            }
          }
        ]
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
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
```

Both requests keep the exact same query, sources, and sub-aggregations; only `after` is added to the second request. In real applications, read the cursor object from the actual response rather than hard-coding examples.

## 17. Combining Point In Time when snapshot consistency is required

If the index continues receiving new documents or updates while a pagination job runs, the bucket set can shift between requests. New buckets might appear ahead of the cursor, or metrics in already-processed buckets might change.

PIT maintains a consistent view of the index during processing. Composite aggregations can be sent inside Search API requests using PIT so all bucket pages inspect the same snapshot.

### 17.1. Open a PIT

```http
POST /orders-composite-lab/_pit?keep_alive=2m
```

Save the PIT ID from the response.

### 17.2. Send composite aggregation via PIT

When using PIT, send requests to `/_search` without specifying an index in the URL path:

```http
POST /_search
{
  "size": 0,
  "pit": {
    "id": "<PIT_ID>",
    "keep_alive": "2m"
  },
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "by_category": {
      "composite": {
        "size": 100,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          }
        ]
      }
    }
  }
}
```

### 17.3. Combining latest PIT ID and after_key

Each subsequent page requires:

- The latest PIT ID if the response returns a new PIT ID.
- The latest `after_key` from the aggregation response.
- The same query and composite sources.
- An appropriately renewed `keep_alive`.

PIT preserves the document snapshot; `after_key` tracks position in the bucket order. Both values play distinct roles and should be saved together in checkpoints.

### 17.4. Close PIT when finished

```http
DELETE /_pit
{
  "id": "<LATEST_PIT_ID>"
}
```

Close the PIT when the job completes or is canceled. Do not hold a PIT open longer than necessary because old segments may have to be retained while the PIT remains active.

### 17.5. Expired PIT

If a PIT expires, you cannot guarantee continuing over the same snapshot using only the old `after_key`. Opening a new PIT starts on a new index view; if an export requires an exact point-in-time result, restart the job or use dedicated staging snapshots/data.

## 18. Consistency without PIT

If data does not change during pagination, or the report tolerates near-real-time figures, composite aggregation can be used without PIT.

However, when the index changes:

- New documents can create new buckets.
- Updates can move documents from one bucket to another.
- Deletes can lower `doc_count` and metrics.
- Metric values in already-processed buckets can change.
- The cursor can miss newly inserted keys ahead of the current position.

A composite cursor does not create a snapshot on its own. Explicitly decide the consistency requirement of the report.

### 18.1. Choosing a strategy by use case

| Use case | Approach |
| --- | --- |
| Near-real-time dashboard tolerating shifting figures | Composite without PIT may suffice |
| Export needing a consistent snapshot | Composite + PIT |
| Very long job outliving PIT lifetime | Create a snapshot/reporting index or partition batches by time |
| Periodic aggregation over closed books | Run over an immutable index or PIT |
| Incremental sync | Use business watermarks/versions and dedicated checkpoints |

PIT has a finite `keep_alive` and consumes resources. For jobs lasting hours, never keep a PIT open that long by default without assessing cluster impact.

## 19. Performance and page size

Composite aggregation is designed to scan buckets page by page, yet each page still consumes CPU, memory, and network bandwidth.

### 19.1. Choosing composite size

`composite.size` is the maximum number of buckets in a single response, not the number of documents and not top-level search `size`.

- Small page size: lighter responses, more requests.
- Large page size: fewer round trips, larger responses and higher memory pressure.
- With sub-aggregations: each bucket carries extra metrics, enlarging the response.
- With `top_hits`: payload and fetch work can grow significantly.

Benchmark page sizes with realistic bucket widths and sub-aggregations.

### 19.2. Set track_total_hits false when hit counts are unneeded

For aggregation-only requests, commonly set:

```json
{
  "size": 0,
  "track_total_hits": false
}
```

If total matching document counts are unneeded, disabling exact hit counting saves work. Composite bucket pagination does not require total hits to advance.

### 19.3. Prefer fields with doc values

Source fields should typically be `keyword`, numeric, or `date` fields with doc values. Avoid script sources when the same value can be represented by an indexed field.

If runtime fields or scripts are unavoidable, measure cost on representative data and bound complexity.

### 19.4. Index sorting can optimize composite

If index sorting is configured in the same field order and sort direction as the composite sources, Elasticsearch can leverage index order to reduce bucket-scanning work in certain scenarios.

Example creating an index sorted by `category` and `tenant_id`:

```http
PUT /events-composite-sorted
{
  "settings": {
    "index": {
      "sort.field": [
        "category",
        "tenant_id"
      ],
      "sort.order": [
        "asc",
        "asc"
      ]
    }
  },
  "mappings": {
    "properties": {
      "category": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "event_type": {
        "type": "keyword"
      }
    }
  }
}
```

Matching composite sources:

```json
{
  "sources": [
    {
      "category": {
        "terms": {
          "field": "category",
          "order": "asc"
        }
      }
    },
    {
      "tenant": {
        "terms": {
          "field": "tenant_id",
          "order": "asc"
        }
      }
    }
  ]
}
```

For the optimization to apply, source order and sort direction must be compatible with the index sort. Applicability also depends on version and aggregation structure.

### 19.5. Trade-offs of index sorting

Index sorting must be configured when creating the index; it cannot simply be toggled on at runtime for an existing populated index.

It can increase ingest and merge costs because documents must be sorted when writing segments. Use it only when query/aggregation workloads are frequent enough to justify write overhead.

### 19.6. Avoid overly heavy sub-aggregations

Simple metrics such as `sum`, `avg`, `min`, `max`, and `value_count` are more predictable. Complex sub-aggregations or large `top_hits` can make each bucket page heavy.

Optimize by:

- Computing only needed metrics.
- Bounding `top_hits` size.
- Using query filters to narrow documents.
- Keeping page size moderate.
- Measuring latency and response bytes.
- Avoiding unnecessary scripts.

## 20. Composite is not top-N by metric

Composite aggregation sorts buckets by composite key. It does not sort all buckets globally by total revenue to return a global top N.

If you want the top 10 categories by revenue, use `terms` aggregation with metric ordering when bucket counts and costs permit:

```http
POST /orders-composite-lab/_search
{
  "size": 0,
  "aggs": {
    "top_categories_by_revenue": {
      "terms": {
        "field": "category",
        "size": 10,
        "order": {
          "revenue": "desc"
        }
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

On distributed data, ordering `terms` by a sub-aggregation carries specific cost and accuracy trade-offs. Benchmark and check distributed bucket selection.

If you need all categories sorted globally by a metric, another approach is running `composite` to build a summary table in the application or a reporting index, then sorting over that aggregated summary.

### 20.1. Choosing the right tool for the desired ordering

- Want top buckets by count: `terms` ordered by `_count`.
- Want top buckets by metric: `terms` metric ordering when suitable.
- Want to scan all keys in deterministic order: `composite`.
- Want an approximate count of unique keys: `cardinality`.
- Want to process buckets in batches: `composite` `after_key`.

## 21. Error handling and checkpoints

A batch job should advance its checkpoint only after a page has been processed successfully.

### 21.1. Do not update after_key when a request fails

If a request times out, encounters shard failures, or errors out, do not advance the cursor. Retain the last successfully processed `after_key` for retry.

### 21.2. Partial results

If a report requires completeness, set `allow_partial_search_results=false` on the Search API request. When a shard is unavailable, the request fails loudly instead of silently processing an incomplete bucket set.

Even when partial results are permitted, check `_shards.failed` and `timed_out` before committing a checkpoint.

### 21.3. Handling downstream write failures

If a bucket page was read successfully but writing to a database or file fails, a retry may re-process the same page. Downstream writes should therefore be idempotent—such as upserting by composite key rather than blindly appending.

A composite key can be built from `category + month + tenant`. Use that key to prevent duplicate writes on retries.

### 21.4. Persisting checkpoints

A checkpoint can include:

- Index or alias name.
- Query/filter version.
- Composite source definition/version.
- Latest processed `after_key`.
- PIT ID and expiration if using PIT.
- Job start timestamp.
- Page number and processing status.
- Aggregated data schema version.

Never store `after_key` alone without storing the corresponding aggregation configuration.

## 22. Java and Spring Data Elasticsearch integration

The Elasticsearch Java API Client can construct composite aggregations via builders. Class names and methods vary by library version, so the example below illustrates structure.

Pseudocode:

```java
// Pseudocode: exact builders depend on the Java API Client version.
Map<String, JsonData> after = null;

while (true) {
    CompositeAggregation composite =
        buildCompositeAggregation(
            pageSize,
            fixedSources,
            after
        );

    SearchResponse<Void> response =
        executeAggregationSearch(
            "orders-composite-lab",
            fixedQuery,
            composite
        );

    if (response.timedOut() || hasShardFailures(response)) {
        throw new IncompleteAggregationPageException();
    }

    List<CompositeBucket> buckets =
        readBuckets(response, "category_month");

    if (buckets.isEmpty()) {
        break;
    }

    processIdempotently(buckets);

    after = readAfterKey(response, "category_month");

    if (after == null) {
        break;
    }
}
```

This is pseudocode, not code guaranteed to compile verbatim. Type names and APIs for reading buckets/`after_key` depend on client version.

### 22.1. Storing after_key with JSON types intact

A composite key can contain:

- Strings.
- Numbers.
- Date values represented as formatted strings or epoch millis.
- `null` when using `missing_bucket`.

Do not coerce every value to a string. Preserve JSON types and serialize/deserialize according to the source schema.

### 22.2. Spring Data Elasticsearch

Spring Data Elasticsearch provides abstractions such as `NativeQuery` and `ElasticsearchOperations` to construct Search API requests. Composite aggregations and `after_key` handling may require native aggregation builders or the direct API client depending on version.

When integrating:

- Check your Spring Data and Elasticsearch Java API Client versions.
- Verify how aggregation responses and `after_key` are extracted.
- Do not rely on method names from other versions.
- Persist cursors with accurate data types.
- Keep queries and sources fixed across pages.
- Enforce tenant filters on the backend.
- Use idempotent processing for batch outputs.

If the abstraction does not cleanly expose `after_key`, call the Java API Client directly for the composite pagination flow while keeping entity/mapping concerns in Spring Data.

## 23. Comprehensive lab

This lab uses the `orders-composite-lab` index created in Section 6.

### Task A — Group by category and month

Run a composite aggregation with `category` and `month` sources, page size 2. Record bucket keys and `doc_count`.

### Task B — Continue with after_key

Take `after_key` from the first response and pass it in `after` of the next request. Verify there are no duplicate buckets across pages.

### Task C — Change source order

Try `month` before `category`. Compare bucket ordering. Explain why an old `after_key` cannot be reused with the new source order.

### Task D — Add metrics

Add `sum` of `amount`, `avg` of `amount`, and `sum` of `quantity` inside each bucket. Verify metrics are calculated over documents belonging to each bucket.

### Task E — Add sales_channel

Add a third source. Count the resulting combinations and check whether the page size remains suitable.

### Task F — Missing bucket

Create a document missing `sales_channel` in a new lab index or update sample data appropriately. Enable `missing_bucket` and verify the `null` bucket.

### Task G — Compare terms and composite

Run a `terms` aggregation for top categories by count and a `composite` aggregation scanning categories by key. Document differences in intent and response.

### Task H — Combine with PIT

Open a PIT, run the first composite page, read `after_key`, and fetch the next page using the latest PIT ID. Meanwhile, index a new document. Verify the new document does not appear in the old PIT snapshot, though it appears when opening a new PIT.

### Task I — Test checkpointing

Simulate a downstream write failure after one page. Retry with the last confirmed `after_key` and ensure written records are not duplicated.

### Task J — Record results

| Page | Bucket count | `after_key` | Documents processed | Status |
| --- | ---: | --- | ---: | --- |
| 1 | … | … | … | … |
| 2 | … | … | … | … |
| 3 | … | … | … | … |

Record actual responses from your cluster. Do not guess `after_key` or `doc_count`.

## 24. Common mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Passing `after_key` in the request | Confusing response vs. request property names | Send using `after` |
| Using last bucket's key as cursor | `after_key` is not guaranteed to equal last key | Use the exact `after_key` returned by the server |
| Changing sources between pages | Cursor no longer matches ordering | Keep source definitions identical |
| Thinking `composite.size` is document count | Confusing bucket page size with hits size | Remember `composite.size` is bucket count |
| Using `terms` to fetch all buckets | `terms` targets top buckets and has limits | Use `composite` for sequential scans |
| Using `composite` for top buckets by revenue | Composite sorts by key | Consider `terms` metric ordering or a reporting index |
| Stripping `null` values from cursor | `missing_bucket` can produce `null` keys | Keep the entire `after_key` intact |
| Coercing date keys to another type | Cursor no longer matches server representation | Copy JSON types verbatim |
| Using multi-valued fields unchecked | Combination counts grow sharply | Normalize data or evaluate cardinality |
| Omitting PIT when snapshot is needed | Buckets can shift between pages | Combine with PIT or run on immutable data |
| Advancing checkpoint on partial results | Job skips unreturned buckets | Commit checkpoints only after complete pages |
| Downstream retries cause duplicates | Batch processing is not idempotent | Upsert by composite key |
| Page size too large | Heavy responses and resource pressure | Benchmark and tune page size |
| Overly heavy sub-aggregations | Each bucket adds CPU/memory cost | Compute only required metrics |
| Ignoring index sort | Misses potential optimization | Align index sort and source order when appropriate |

## 25. Production deployment checklist

- [ ] Clearly identified the data dimensions for bucketing.
- [ ] Selected fields with suitable mappings and doc values.
- [ ] Named sources stably and clearly.
- [ ] Chose source order and `asc`/`desc` intentionally.
- [ ] Set `composite.size` appropriate for payload size.
- [ ] Pass `after` using the exact response `after_key`.
- [ ] Never infer cursors from the last bucket.
- [ ] Keep query, filters, sources, and intervals constant across pages.
- [ ] Handle `missing_bucket` and multi-valued fields.
- [ ] Use PIT when snapshot consistency is required.
- [ ] Save PIT ID and `after_key` in checkpoints if needed.
- [ ] Advance checkpoints only after successful pages.
- [ ] Make downstream writes idempotent.
- [ ] Close PIT when finished.
- [ ] Measure latency, CPU, heap, and response size.
- [ ] Consider index sorting when workloads warrant it.
- [ ] Use `terms` for top buckets by count/metric and `composite` for key-ordered bucket scans.
- [ ] Enforce authorization and tenant filters on the backend.

## 26. Self-check questions

1. What problem does composite aggregation solve compared to `terms` aggregation?
2. How is a composite bucket key constructed from multiple sources?
3. How does `composite.size` differ from top-level Search API `size`?
4. Does the request use `after` or `after_key`?
5. Why should you use the server-returned `after_key` instead of grabbing the last key yourself?
6. How does source order affect bucket order?
7. How does a `terms` source differ from a `histogram` source?
8. How does `calendar_interval` differ from `fixed_interval`?
9. What does `missing_bucket` do?
10. Can a document with multi-valued fields generate multiple bucket combinations?
11. Do sub-aggregations change `after_key`?
12. Why doesn't composite automatically sort buckets by total revenue?
13. When should `terms` aggregation be used instead of `composite`?
14. When is `cardinality` more suitable than `composite`?
15. How does PIT help when paginating buckets?
16. What happens if a PIT expires mid-batch job?
17. Why must query and source definitions stay constant across pages?
18. How can index sorting help composite aggregation?
19. Why are checkpoints and idempotent processing needed?
20. Which metrics should be measured when choosing a composite page size?

**Takeaway:** Composite aggregation builds buckets from one or more sources and iterates through them page by page via a cursor. Responses return `after_key`; subsequent requests pass that object in `after`. Always use the exact `after_key` returned by Elasticsearch, keep query and source definitions constant, and combine with PIT when snapshot consistency is required. Composite fits scanning many buckets by key; `terms` fits top buckets by count or metric. Bound page size, control sub-aggregations, and persist checkpoints after each successfully processed page.
# Composite Aggregation and Bucket Set Pagination with after_key

## 1. Why is composite aggregation needed?

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch supports document indexing, full-text search, Query DSL, relevance scoring, aggregations, vector search, and Java or Spring Data Elasticsearch integration. Aggregations such as `terms` are very useful for retrieving the most popular groups. However, a report may need to traverse **all bucket combinations** across multiple dimensions, such as:

- Revenue by region and category.
- Order counts by day and store.
- Event counts by month, event type, and application.
- Device counts by geographic region and device type.

If there are thousands or millions of combinations, requesting every bucket in a single response can place heavy pressure on heap, network, and coordinating nodes. The `composite` aggregation solves this by creating buckets from multiple value sources and letting you retrieve them page by page.

Unlike `terms`, which typically returns a set of top buckets by document count, `composite` is designed to **paginate through a bucket set by composite key**. The pagination cursor is returned in the `after_key` field.

After this lesson, learners can:

1. Explain composite buckets and value sources.
2. Combine multiple sources such as `terms`, `histogram`, `date_histogram`, and `geotile_grid`.
3. Understand source ordering and how composite keys are sorted.
4. Paginate with `after` and `after_key` without skipping or duplicating buckets due to incorrect manual cursor construction.
5. Use `missing_bucket` and `missing_order` for documents with missing values.
6. Combine metric sub-aggregations with each composite bucket.
7. Distinguish `composite` from `terms`, `multi_terms`, and document pagination via `search_after`.
8. Evaluate costs, index sorting, and limitations of composite aggregations.

## 2. What is a composite bucket?

Composite aggregation creates buckets from **combinations of values across multiple sources**. Each source has a unique name and a value source type. A composite bucket has a `key` object containing one value for each source.

Example sales data with two dimensions:

- `region`: sales region.
- `category`: product category.

Composite aggregation can produce combinations:

| region | category | Meaning |
| --- | --- | --- |
| east | books | Book orders in the east region |
| north | books | Book orders in the north region |
| north | electronics | Electronics orders in the north region |
| south | electronics | Electronics orders in the south region |

One bucket represents **one key combination**, not an individual field. If 3 regions and 5 categories actually co-occur, the number of buckets is the number of combinations that have documents—not necessarily 3 × 5, because some combinations may have no documents.

Composite keys are built from values extracted for each document. If a document has multiple values in one or more source fields, it can contribute to multiple bucket combinations. This can cause bucket counts to grow quickly.

## 3. Request structure and value sources

Composite aggregation is declared inside `aggs`:

```http
GET /sales/_search
{
  "size": 0,
  "aggs": {
    "sales_by_region_category": {
      "composite": {
        "size": 100,
        "sources": [
          {
            "region": {
              "terms": {
                "field": "region",
                "order": "asc"
              }
            }
          },
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          }
        ]
      }
    }
  }
}
```

Components:

| Component | Meaning |
| --- | --- |
| `sales_by_region_category` | Application-defined aggregation name. |
| `composite` | Bucket aggregation type that builds composite keys. |
| `size` | Maximum number of composite buckets returned per page; defaults to 10. |
| `sources` | List of value sources forming the composite key. |
| `region`, `category` | Unique names for each source; they become property names inside `key` and `after_key`. |
| `terms` | Value source type extracting values from a field. |
| `order` | Sort direction for the source, `asc` or `desc`. |

Source names must be unique. Element order in the `sources` array is preserved in composite keys and determines how buckets are compared.

### 3.1. Supported value source types

Composite supports the following value source types:

| Value source | Use when | Example |
| --- | --- | --- |
| `terms` | Grouping by discrete values | region, category, status, product |
| `histogram` | Grouping by uniform numeric intervals | `amount` in intervals of 100,000 |
| `date_histogram` | Grouping by time intervals | day, week, month |
| `geotile_grid` | Grouping geographic locations into tiles | device location at a zoom level |

You can mix source types in the same composite aggregation. For example, grouping by month then by store:

```http
GET /sales/_search
{
  "size": 0,
  "aggs": {
    "monthly_store_sales": {
      "composite": {
        "sources": [
          {
            "month": {
              "date_histogram": {
                "field": "created_at",
                "calendar_interval": "month",
                "time_zone": "+07:00",
                "order": "desc"
              }
            }
          },
          {
            "store": {
              "terms": {
                "field": "store_id",
                "order": "asc"
              }
            }
          }
        ]
      }
    }
  }
}
```

Each bucket key contains month and store. The first source is `month`, so months are compared first; if two buckets share the same month, the `store` source breaks ties.

### 3.2. Terms source

The `terms` source extracts field values similarly to a `terms` aggregation:

```json
{
  "product": {
    "terms": {
      "field": "product.keyword",
      "order": "asc"
    }
  }
}
```

It does not support all parameters of a standalone `terms` aggregation. Do not assume you can set `size`, `shard_size`, or sort buckets by `_count` as in a regular `terms` aggregation. The goal of `composite` is scanning buckets by key, not picking top terms by count.

Fields generally need an aggregatable type such as `keyword` or numeric. For `text` fields, use a `keyword` multi-field where appropriate instead of enabling `fielddata` just to build buckets.

### 3.3. Histogram source

Use a `histogram` source to include numeric intervals in composite keys:

```json
{
  "amount_band": {
    "histogram": {
      "field": "amount",
      "interval": 500000,
      "order": "asc"
    }
  }
}
```

The key value is the start of the histogram bucket. For example, an interval of 500,000 can emit keys 0, 500,000, 1,000,000 depending on data. You can combine `amount_band` with `category` to analyze revenue by price bracket and category.

### 3.4. Date histogram source

Use a `date_histogram` source when one dimension of the composite key is time:

```json
{
  "month": {
    "date_histogram": {
      "field": "created_at",
      "calendar_interval": "month",
      "time_zone": "+07:00",
      "format": "yyyy-MM",
      "order": "desc"
    }
  }
}
```

Choose `calendar_interval` or `fixed_interval` based on report semantics. `calendar_interval: month` follows calendar month boundaries; `fixed_interval: 30d` is a fixed span, not equivalent to a calendar month. Time zone and format affect how keys are generated and displayed, so keep them constant while paginating.

### 3.5. Geotile grid source

For `geo_point` data, you can build composite buckets by geographic tile:

```json
{
  "tile": {
    "geotile_grid": {
      "field": "location",
      "precision": 6,
      "order": "asc"
    }
  }
}
```

`precision` sets the tile grid resolution. Higher values produce smaller tiles and more potential buckets. If analyzing only one region, constrain tiles with suitable bounds to narrow scope.

## 4. Composite key ordering

Composite buckets are sorted in the natural order of their sources. By default, each source sorts ascending. With multiple sources, Elasticsearch compares the first source first; if equal, it compares the next source.

Example:

```json
{
  "sources": [
    {
      "region": {
        "terms": {
          "field": "region",
          "order": "asc"
        }
      }
    },
    {
      "created_day": {
        "date_histogram": {
          "field": "created_at",
          "calendar_interval": "day",
          "order": "desc"
        }
      }
    }
  ]
}
```

The ordering means:

1. Compare `region` ascending.
2. Within the same `region`, compare `created_day` descending.

This ordering is by **composite key**, not by `doc_count` or child metrics. You cannot use `composite` to fetch the top 10 highest-revenue combinations by ordering on a metric like `terms` does. When top buckets by metric are needed and bucket count is small, consider `terms` or `multi_terms`; when scanning all combinations by key, use `composite`.

Source order matters for both results and cursors. While continuing pagination, preserve source names and order, field names and source types, `order` directions, and key-affecting options such as interval, time zone, format, offset, and missing behavior.

## 5. Paginating buckets with after_key

This is the core capability of composite aggregation. Rather than requesting all buckets in one response, you request a small `size` page and use the cursor returned by Elasticsearch.

### 5.1. First page

```http
GET /sales/_search
{
  "size": 0,
  "aggs": {
    "sales_by_region_category": {
      "composite": {
        "size": 2,
        "sources": [
          {
            "region": {
              "terms": {
                "field": "region",
                "order": "asc"
              }
            }
          },
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          }
        ]
      }
    }
  }
}
```

With `size: 2`, the response contains at most two composite buckets. An illustrative response:

```json
{
  "aggregations": {
    "sales_by_region_category": {
      "after_key": {
        "region": "north",
        "category": "books"
      },
      "buckets": [
        {
          "key": {
            "region": "east",
            "category": "books"
          },
          "doc_count": 1
        },
        {
          "key": {
            "region": "north",
            "category": "books"
          },
          "doc_count": 1
        }
      ]
    }
  }
}
```

`after_key` is the cursor to request the next page. It is an object mapping source names to their values, not a page number or offset.

### 5.2. Passing after_key for the next page

Take the exact `after_key` object from the previous page's response and place it in `composite.after`:

```http
GET /sales/_search
{
  "size": 0,
  "aggs": {
    "sales_by_region_category": {
      "composite": {
        "size": 2,
        "sources": [
          {
            "region": {
              "terms": {
                "field": "region",
                "order": "asc"
              }
            }
          },
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          }
        ],
        "after": {
          "region": "north",
          "category": "books"
        }
      }
    }
  }
}
```

The value in this example is an illustrative cursor from the previous response. In real applications, copy the exact `after_key` object that Elasticsearch just returned.

The next page returns only buckets whose composite key follows the cursor in the declared order. Do not increment keys manually, do not use offsets, and do not construct `after` from the last item on the page.

### 5.3. Do not derive after_key from the last bucket

`after_key` often matches the key of the final bucket in the response, but **it is not guaranteed to always match**. Therefore:

- Always use the `after_key` field from the response.
- Do not use `buckets[buckets.length - 1].key` as the cursor.
- Do not change date or number value types yourself.
- Do not rename or reorder sources between pages.
- Do not synthesize cursors by incrementing key values.

Following this rule prevents missing or duplicating buckets while paginating.

### 5.4. When to stop?

Continue requesting as long as the response returns buckets and an `after_key` cursor to advance. Stop when a page returns no buckets. On the last populated page, the bucket count may be less than `size`.

An application loop can be written as:

```text
after = null
do:
    request = composite_query(size, sources, after)
    response = search(request)
    process(response.buckets)
    after = response.after_key
while response.buckets is not empty
```

This pseudocode illustrates the flow; applications must inspect actual responses and handle network errors, retries, or checkpoints appropriately.

### 5.5. Cursors are multi-dimensional objects

With three sources `month`, `region`, and `category`, the cursor holds all three values:

```json
{
  "month": 1793491200000,
  "region": "north",
  "category": "electronics"
}
```

Date values may be returned as epoch milliseconds or strings depending on format and value source. Do not convert or round cursors. Store and resend the exact JSON object returned.

## 6. Missing buckets

By default, documents without a value for a source are omitted from composite buckets. To include documents missing the field, set `missing_bucket: true` inside the value source:

```http
GET /sales/_search
{
  "size": 0,
  "aggs": {
    "by_region": {
      "composite": {
        "sources": [
          {
            "region": {
              "terms": {
                "field": "region",
                "missing_bucket": true,
                "missing_order": "last"
              }
            }
          },
          {
            "category": {
              "terms": {
                "field": "category",
                "missing_bucket": true
              }
            }
          }
        ]
      }
    }
  }
}
```

`missing_bucket: true` creates a `null` key for documents lacking the corresponding source value. You can control the position of the null bucket with `missing_order`:

| missing_order | Null bucket position |
| --- | --- |
| `first` | First |
| `last` | Last |
| `default` or omitted | Follows source sort order |

If the source `order` is `asc`, the null bucket defaults to first; if `desc`, it defaults to last. If you do not need to analyze documents with missing values, leave `missing_bucket: false` to avoid generating extra `null` combinations.

## 7. Sub-aggregations inside composite

Composite aggregations can contain sub-aggregations to compute metrics or create child buckets per composite bucket. Example computing total and average revenue by region/category:

```http
GET /sales/_search
{
  "size": 0,
  "aggs": {
    "sales_by_region_category": {
      "composite": {
        "size": 100,
        "sources": [
          {
            "region": {
              "terms": {
                "field": "region"
              }
            }
          },
          {
            "category": {
              "terms": {
                "field": "category"
              }
            }
          }
        ]
      },
      "aggs": {
        "total_amount": {
          "sum": {
            "field": "amount"
          }
        },
        "average_amount": {
          "avg": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

Each bucket on the page includes `total_amount.value` and `average_amount.value`. Metrics are computed over the documents belonging to that composite bucket.

Sub-aggregations let the application receive metrics alongside buckets in one search pass. However, if logic needs to compare or accumulate across the **entire bucket list**, remember each page is only a slice of the full bucket set.

### 7.1. Pipeline aggregations are currently incompatible

Composite aggregation is currently **incompatible with pipeline aggregations**. Pipeline aggregations typically process the list of buckets after the parent buckets have been generated. Because `composite` splits buckets across pages, a logical series can be split across pages, causing pipelines to see only the buckets on a single page and produce wrong calculations.

For instance, do not place `derivative`, `moving_fn`, `cumulative_sum`, or other pipelines inside `composite` expecting them to compute across all pages.

If you need calculations across all buckets:

- Collect each page in the application and compute after finishing.
- Persist bucket results to an appropriate store and run further analysis.
- Design a separate `histogram`/`date_histogram` aggregation if a pipeline across a complete bucket series is needed and the bucket count stays within limits.

## 8. Composite vs. terms, multi_terms, and search_after

| Mechanism | Unit paginated/retrieved | Purpose |
| --- | --- | --- |
| `terms` | Top-N bucket set | Retrieve the most common values by count or supported metric. |
| `multi_terms` | Buckets from multiple fields | Retrieve top combinations ordered by metric/count; suitable when only top combinations are needed. |
| `composite` | Key-ordered composite bucket set | Traverse all bucket combinations across multiple pages. |
| `search_after` | Document hits | Paginate document lists by sort values; does not paginate aggregation buckets. |
| Scroll/PIT | Document hits or search snapshot | Iterate documents; does not replace composite bucket cursors. |

Choose by goal:

- Need top 10 brands by product count: use `terms`.
- Need top 20 region/category pairs by order count: consider `multi_terms`.
- Need to export all region/category combinations to a report: use `composite` and `after_key`.
- Need to export individual documents: use `search_after` or an appropriate document-scanning mechanism.

Composite does not order buckets by child metrics or document counts. Composite order is strictly governed by the sources in the key.

## 9. Performance and index sorting

Elastic cautions that composite aggregation is an expensive operation. Load-test with production-like data, cardinality, source counts, and page sizes before deploying.

### 9.1. Choosing page size

`size` sets how many composite buckets are returned per response; default is 10. When scanning all buckets, a moderate page size such as 100 or 1,000 buckets is often used, while measuring:

- Search duration and total time to scan all pages.
- Response size and application memory.
- CPU, heap, and coordinating node load.
- Stability under concurrent pagination requests.

Do not pick an enormous page size solely to cut request count. Huge pages bloat responses and raise memory pressure. Overly small pages increase round-trip overhead.

### 9.2. Reducing total-hit counting cost

If total matching document count is not needed, set `track_total_hits: false`:

```http
GET /sales/_search
{
  "size": 0,
  "track_total_hits": false,
  "aggs": {
    "all_sales": {
      "composite": {
        "size": 500,
        "sources": [
          {
            "region": {
              "terms": {
                "field": "region"
              }
            }
          }
        ]
      }
    }
  }
}
```

Total hit count is separate from composite bucket count. If you need total matching documents, you can request it on the first call and skip recalculating it on subsequent pages.

### 9.3. Index sorting can enable early termination

Composite can take advantage of index sorting when the index's sort fields and directions match a leading prefix of the composite `sources` list. When aligned, Elasticsearch can terminate scanning earlier in certain cases.

Example creating an index sorted by `region` ascending then timestamp descending:

```http
PUT /sales_sorted
{
  "settings": {
    "index": {
      "sort.field": [
        "region",
        "created_at"
      ],
      "sort.order": [
        "asc",
        "desc"
      ]
    }
  },
  "mappings": {
    "properties": {
      "region": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

Matching composite sources:

```json
{
  "sources": [
    {
      "region": {
        "terms": {
          "field": "region",
          "order": "asc"
        }
      }
    },
    {
      "created_day": {
        "date_histogram": {
          "field": "created_at",
          "calendar_interval": "day",
          "order": "desc"
        }
      }
    }
  ]
}
```

In this example, `region` and `created_day` match the prefix and direction of the index sort. To optimize:

- Align source order with the index sort prefix.
- Match `asc`/`desc` directions.
- If the use case allows, place higher-cardinality fields earlier.
- Place multi-valued fields last because they do not support the same early termination.
- Consider `track_total_hits: false` when total hits are unneeded.

Index sorting can slow indexing because documents must be sorted during writes, refreshes, and merges. It is set at index creation and is not a switch you can toggle freely once data is indexed. Adopt it only after benchmarking both write and read throughput on real workloads.

## 10. REST API practice: paginating revenue by region and category

This lab uses a dedicated index `lab_composite_agg_001`. Run the `HEAD` request in Step 1 first. Only run `PUT` if the index does not exist; if that name is already taken by someone else, choose another name and use it consistently in all requests. Create/delete operations are for learning environments only.

### Step 1 — Check and create the index

```http
HEAD /lab_composite_agg_001
```

If the index does not exist:

```http
PUT /lab_composite_agg_001
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "region": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "amount": {
        "type": "long"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

The lab uses one primary shard and zero replicas to run on a single-node environment. Production requires shard/replica planning based on load and availability requirements.

### Step 2 — Index eight orders

```http
PUT /lab_composite_agg_001/_doc/o-001?refresh=wait_for
{
  "order_id": "o-001",
  "region": "north",
  "category": "electronics",
  "status": "paid",
  "amount": 1200000,
  "created_at": "2026-11-01T09:00:00+07:00"
}

PUT /lab_composite_agg_001/_doc/o-002?refresh=wait_for
{
  "order_id": "o-002",
  "region": "north",
  "category": "books",
  "status": "paid",
  "amount": 250000,
  "created_at": "2026-11-01T10:00:00+07:00"
}

PUT /lab_composite_agg_001/_doc/o-003?refresh=wait_for
{
  "order_id": "o-003",
  "region": "north",
  "category": "electronics",
  "status": "shipped",
  "amount": 800000,
  "created_at": "2026-11-02T11:00:00+07:00"
}

PUT /lab_composite_agg_001/_doc/o-004?refresh=wait_for
{
  "order_id": "o-004",
  "region": "north",
  "category": "home",
  "status": "paid",
  "amount": 600000,
  "created_at": "2026-11-03T12:00:00+07:00"
}

PUT /lab_composite_agg_001/_doc/o-005?refresh=wait_for
{
  "order_id": "o-005",
  "region": "south",
  "category": "books",
  "status": "paid",
  "amount": 150000,
  "created_at": "2026-11-04T13:00:00+07:00"
}

PUT /lab_composite_agg_001/_doc/o-006?refresh=wait_for
{
  "order_id": "o-006",
  "region": "south",
  "category": "electronics",
  "status": "paid",
  "amount": 1400000,
  "created_at": "2026-11-05T14:00:00+07:00"
}

PUT /lab_composite_agg_001/_doc/o-007?refresh=wait_for
{
  "order_id": "o-007",
  "region": "south",
  "category": "electronics",
  "status": "cancelled",
  "amount": 500000,
  "created_at": "2026-11-06T15:00:00+07:00"
}

PUT /lab_composite_agg_001/_doc/o-008?refresh=wait_for
{
  "order_id": "o-008",
  "region": "east",
  "category": "books",
  "status": "paid",
  "amount": 300000,
  "created_at": "2026-11-07T16:00:00+07:00"
}
```

Fixed IDs let you rerun write requests without creating duplicate documents. `refresh=wait_for` makes data immediately available for the lab's search steps; never force refreshes after every single document in production ingest workloads.

### Step 3 — Request the first page

Use two sources ordered by `region` then `category`, page size 2:

```http
GET /lab_composite_agg_001/_search
{
  "size": 0,
  "aggs": {
    "sales_by_region_category": {
      "composite": {
        "size": 2,
        "sources": [
          {
            "region": {
              "terms": {
                "field": "region",
                "order": "asc"
              }
            }
          },
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          }
        ]
      },
      "aggs": {
        "total_amount": {
          "sum": {
            "field": "amount"
          }
        },
        "average_amount": {
          "avg": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

Keys sort ascending by `region`, then `category`. With the lab data, combinations that contain documents are:

1. `east` / `books`
2. `north` / `books`
3. `north` / `electronics`
4. `north` / `home`
5. `south` / `books`
6. `south` / `electronics`

The first page returns up to the first two buckets. Record the entire `aggregations.sales_by_region_category.after_key` object from the response.

### Step 4 — Request the next page

Copy the exact `after_key` value received into `after`. For example, if the response returned:

```json
{
  "region": "north",
  "category": "books"
}
```

then the next page request is:

```http
GET /lab_composite_agg_001/_search
{
  "size": 0,
  "aggs": {
    "sales_by_region_category": {
      "composite": {
        "size": 2,
        "sources": [
          {
            "region": {
              "terms": {
                "field": "region",
                "order": "asc"
              }
            }
          },
          {
            "category": {
              "terms": {
                "field": "category",
                "order": "asc"
              }
            }
          }
        ],
        "after": {
          "region": "north",
          "category": "books"
        }
      },
      "aggs": {
        "total_amount": {
          "sum": {
            "field": "amount"
          }
        },
        "average_amount": {
          "avg": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

The `after` value in the example is illustrative; use the exact `after_key` from your actual response. The next page is expected to contain `north`/`electronics` and `north`/`home`.

### Step 5 — Continue until all buckets are read

Repeat the process:

1. Read `after_key` from the current page.
2. Send the exact same search request and composite sources.
3. Place that object in `after`.
4. Process the returned buckets.
5. Stop when the response has no remaining buckets.

With the lab data, expected pages are:

| Page | Buckets |
| ---: | --- |
| 1 | `east/books`; `north/books` |
| 2 | `north/electronics`; `north/home` |
| 3 | `south/books`; `south/electronics` |

Expected aggregated figures:

| region | category | doc_count | total_amount |
| --- | --- | ---: | ---: |
| east | books | 1 | 300,000 |
| north | books | 1 | 250,000 |
| north | electronics | 2 | 2,000,000 |
| north | home | 1 | 600,000 |
| south | books | 1 | 150,000 |
| south | electronics | 2 | 1,900,000 |

### Step 6 — Add missing buckets

If a document lacks `region` or `category`, by default it does not appear in composite combinations requiring both sources. You can try:

```json
{
  "sources": [
    {
      "region": {
        "terms": {
          "field": "region",
          "missing_bucket": true,
          "missing_order": "last"
        }
      }
    },
    {
      "category": {
        "terms": {
          "field": "category",
          "missing_bucket": true
        }
      }
    }
  ]
}
```

To observe the result, index an extra lab document missing `category` or `region`, then rerun the aggregation from the first page. During testing, leave mappings unchanged and do not modify real application data.

### Step 7 — Verify and clean up the lab

Verify document count and mapping:

```http
GET /lab_composite_agg_001/_count
GET /lab_composite_agg_001/_mapping
```

Only delete after confirming the index contains only your practice data and is no longer needed for verification:

```http
DELETE /lab_composite_agg_001
```

This command deletes the entire index, orders, and mapping. Never use wildcards, and never delete application indices or data directories / Docker volumes to clean up a lesson.

## 11. Common mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Only receives one page | Forgot to pass `after` or read `after_key` | Loop requests with the returned cursor. |
| Buckets duplicated or skipped | Built cursor from last bucket or changed source order | Use exact `after_key`; keep composite definitions unchanged. |
| Next page request throws error | Source names or data types in `after` do not match | Copy the cursor object verbatim. |
| Some documents do not appear | Source lacks values and `missing_bucket` is false | Enable `missing_bucket` if `null` buckets are desired. |
| Cannot sort by revenue | Composite sorts by key, not child metrics | Use `terms`/`multi_terms` for top metrics or post-process metrics after scanning buckets. |
| Pipeline aggregation reports unsupported | Composite is currently incompatible with pipeline aggregations | Compute after collecting buckets or choose another aggregation. |
| Bucket count grows unexpectedly | Many sources, high cardinality, or multi-valued fields | Reduce dimensions, filter data, assess combinations and page size. |
| Slow query or huge response | Page size too large or composite is resource-heavy | Benchmark and choose a moderate page size. |
| Subsequent pages differ from earlier pages | Data changed during traversal | Stabilize dataset or use a snapshot strategy suited to consistency needs. |
| Index sorting gives no speedup | Source order or sort direction mismatches index sort prefix | Check mappings/index settings and benchmark; index sorting also carries write overhead. |

## 12. Pagination design checklist

Before shipping composite aggregations into an application, verify:

1. Do you really need to scan all buckets, or only top-N buckets from `terms`?
2. Do sources have unique names and suitable aggregatable fields?
3. Does source order reflect the desired pagination order?
4. Is `size` small enough for stable responses yet large enough to minimize round trips?
5. Does the application preserve the exact `after_key` object from responses?
6. Do all pages keep the exact same query, filters, sources, order, time zone, and key-shaping options?
7. Are final pages, empty responses, timeouts, and retries handled?
8. Are `null` buckets needed and is `missing_order` explicitly chosen?
9. Are any sub-aggregations needed inside each bucket?
10. Have incompatible pipeline aggregations been avoided?
11. Is total matching document count needed; if not, have you considered `track_total_hits: false`?
12. Have heap, CPU, latency, response size, and page count been benchmarked on production-like data?

If data changes while users paginate, the bucket set can shift over time. For reports requiring a consistent snapshot, design an appropriate snapshot/PIT reading strategy compatible with your Elasticsearch version and report lifetime; never assume `after_key` freezes data by itself.

## 13. Reinforcement exercises

1. **Two dimensions:** build a composite by `region` and `category` with page size 2. Record buckets per page and explain the key ordering.
2. **Three dimensions:** add a monthly `date_histogram` as the first source. Predict the `after_key` structure and test pagination.
3. **Flip sort direction:** set `region` `desc` and `category` `asc`. Explain why bucket order changes and why old cursors are no longer valid.
4. **Missing buckets:** index a document missing `category`; compare `missing_bucket` false vs. true, then test `missing_order` `first`/`last`.
5. **Sub-aggregations:** add `sum` and `avg` per bucket. Reconcile against totals computed manually from sample documents.
6. **Terms vs. composite:** for top 5 categories by count, which aggregation do you choose? For exporting every region/category pair, which aggregation do you choose?
7. **Pipelines:** try adding `derivative` inside `composite` and observe the limitation. Propose how to compute across all buckets after pagination.
8. **Index sort:** design an index sort matching a composite source prefix; measure indexing and search times before and after.
9. **Multi-valued sources:** index documents with multiple tags and categories; explain why one document can appear in multiple composite buckets.
10. **Application:** design a pagination loop with cursor checkpoints, retries, and stop conditions; explain how to prevent reusing old cursors after changing source definitions.

**Completion criteria:** learners can build composite keys from multiple value sources, paginate through all buckets using actual `after_key` values from responses, explain source ordering accurately, handle missing values, combine metric sub-aggregations, and recognize pipeline and performance limitations.

## 14. Official references

- [Elastic — Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation)
- [Elastic — Aggregations](https://www.elastic.co/docs/explore-analyze/query-filter/aggregations)
- [Elastic — Index sorting](https://www.elastic.co/docs/reference/elasticsearch/index-settings/sorting)
- [Elastic — Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search)

Composite aggregation carries significant cost and pagination behavior depends on source definitions. Cross-check documentation for your **running Elasticsearch version**, preserve server-returned cursors intact, and load-test before using it for large production reports.
