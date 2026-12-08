# Filter, Filters, Global, and Missing Aggregations

## 1. Context and Objectives

When building a search page or dashboard, an application often needs document counts by condition: how many products are in stock, how many are out of stock, how many items belong to each status group, or how many documents lack a brand. Sometimes a user searches for a specific phrase while the dashboard still needs an overview metric across the entire index, unrestricted by that phrase.

Elasticsearch provides four bucket aggregations well suited to these scenarios:

- **Filter aggregation:** creates a single bucket containing documents matching a single query/filter; metric or child bucket aggregations can be nested inside.
- **Filters aggregation:** creates multiple buckets based on multiple independent conditions, allowing named buckets and collecting documents matching no condition into an **other** bucket.
- **Global aggregation:** creates a bucket scoped to all documents in the index search context, ignoring the search request's top-level query.
- **Missing aggregation:** creates a bucket containing documents without an indexed value for a specific field.

All of these belong to the **bucket aggregation** family. They group documents and return `doc_count`; if you need averages, sums, min/max, or value distributions, place metric aggregations as child aggregations.

This lesson belongs to the **Basic Aggregations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module guides indexing, full-text search, and document analytics—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search—along with shard management, query optimization, security, backup, and Java/Spring Data Elasticsearch integration.

After this lesson, you will be able to:

1. Use `filter` to aggregate a subset of query results.
2. Use `filters` to create multiple named buckets under different conditions.
3. Understand that documents can appear in multiple buckets when filters overlap.
4. Use `other_bucket` to collect documents matching none of the filters.
5. Use `global` to aggregate across a scope ignoring the top-level query, then re-filter in child aggregations when needed.
6. Use `missing` to inspect documents lacking an indexed value for a field.
7. Distinguish missing fields, `null`, empty arrays, and empty strings under mappings and analyzers.
8. Combine bucket aggregations with metric aggregations and verify responses via the REST API.

> **Scope:** Examples use Elasticsearch Query DSL and the Kibana Dev Tools Console. Index names and documents in the lab are synthetic data. `doc_count` counts documents in the bucket, not the number of occurrences of a term inside content.

## 2. Foundations: Bucket Aggregations and Query Scope

### 2.1. Aggregations Do Not Alter Returned Hits

A search request can return both hits and aggregations:

~~~http
GET /products/_search
{
  "size": 10,
  "query": {
    "match": {
      "title": "coffee grinder"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      }
    }
  }
}
~~~

- `query` selects matching documents for hits.
- `size` controls how many hits are returned, not how many documents aggregations evaluate.
- `aggs` computes statistics over the document set selected by the query.
- Each bucket's `doc_count` reports how many documents fall into that bucket.

If the goal is solely a statistics dashboard, set `"size": 0` to omit hits and reduce payload size:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      }
    }
  }
}
~~~

`size: 0` does not mean aggregations evaluate 0 documents. It only suppresses the hits section in the response; aggregations still run over the document set determined by the query.

### 2.2. Top-Level Query Defines the Default Aggregation Scope

For regular aggregations such as `filter`, `filters`, `missing`, `terms`, or `avg`, Elasticsearch runs aggregations over the documents that passed the top-level query.

Example:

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
    "missing_brand": {
      "missing": {
        "field": "brand"
      }
    }
  }
}
~~~

`missing_brand.doc_count` counts only active products that have no indexed value in the `brand` field. Inactive products were already excluded from the aggregation scope by the top-level query.

This is a key rule for reading dashboards: regular aggregations do not automatically run over the entire index if the search request has a query narrowing the document set.

### 2.3. Bucket Aggregations and Metric Aggregations

Bucket aggregations place documents into groups. Metric aggregations compute over documents belonging to a bucket:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "active_products": {
      "filter": {
        "term": {
          "is_active": true
        }
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price_vnd"
          }
        }
      }
    }
  }
}
~~~

`active_products.doc_count` is the number of active products; `active_products.average_price.value` is the average price across documents in that bucket that have a valid numeric value in `price_vnd`.

Child metrics do not create additional buckets. They summarize the documents selected by their parent bucket. Multiple aggregation levels can be nested when you need to split into groups and compute metrics inside each group.

## 3. `filter` Aggregation: One Bucket for One Condition

### 3.1. Basic Syntax

The `filter` aggregation creates a single bucket containing only documents matching the declared query:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "in_stock": {
      "filter": {
        "term": {
          "in_stock": true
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
    "in_stock": {
      "doc_count": 42
    }
  }
}
~~~

The `in_stock` bucket has `doc_count` equal to 42, meaning 42 documents in the initial aggregation scope satisfy `in_stock=true`.

### 3.2. Filter Aggregation Combined with a Top-Level Query

Suppose the top-level query filters products by the keywords `coffee grinder`, while the aggregation counts only in-stock products:

~~~http
GET /products/_search
{
  "size": 0,
  "query": {
    "match": {
      "title": "coffee grinder"
    }
  },
  "aggs": {
    "matching_in_stock": {
      "filter": {
        "term": {
          "in_stock": true
        }
      }
    }
  }
}
~~~

The bucket scope is the intersection of both conditions:

\[
\text{bucket} = \text{top-level query} \cap \text{filter aggregation}
\]

In other words, a document must both match `coffee grinder` and have `in_stock=true`.

If you want in-stock products across the entire index regardless of `title`, simply omitting a condition from the child filter while keeping the top-level query will not work; consider the `global` aggregation covered later.

### 3.3. Nesting Metric Aggregations Inside a Filter Bucket

Example computing the count of in-stock products and their average price:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "in_stock": {
      "filter": {
        "term": {
          "in_stock": true
        }
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price_vnd"
          }
        },
        "price_range": {
          "stats": {
            "field": "price_vnd"
          }
        }
      }
    }
  }
}
~~~

Response structure:

~~~json
{
  "aggregations": {
    "in_stock": {
      "doc_count": 42,
      "average_price": {
        "value": 1250000.0
      },
      "price_range": {
        "count": 42,
        "min": 250000.0,
        "max": 4800000.0,
        "avg": 1250000.0,
        "sum": 52500000.0
      }
    }
  }
}
~~~

The response numbers are illustrative. In real data, `avg` and `stats` only compute over documents with valid numeric field values; documents missing `price_vnd` can still count toward the bucket's `doc_count` while not contributing to `avg`.

### 3.4. When to Use `filter`?

Use `filter` when you need a single subset, such as:

- Counting in-stock items within search results.
- Computing average revenue on paid orders.
- Counting active documents in a category.
- Computing metrics on a group meeting an extra business condition.

When multiple parallel condition groups are needed, `filters` aggregation is usually cleaner than creating multiple separate `filter` aggregations.

## 4. `filters` Aggregation: Multiple Buckets for Multiple Conditions

### 4.1. Named Filters

The `filters` aggregation accepts a set of queries/filters and creates one bucket per condition. You can use a named object so the response is easy to read:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "availability": {
      "filters": {
        "filters": {
          "in_stock": {
            "term": {
              "in_stock": true
            }
          },
          "out_of_stock": {
            "term": {
              "in_stock": false
            }
          },
          "premium": {
            "term": {
              "brand_tier": "premium"
            }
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
    "availability": {
      "buckets": {
        "in_stock": {
          "doc_count": 42
        },
        "out_of_stock": {
          "doc_count": 8
        },
        "premium": {
          "doc_count": 15
        }
      }
    }
  }
}
~~~

Bucket names are the keys you specify in the request. They appear in the response so clients can map them to labels such as "In Stock", "Out of Stock", or "Premium".

### 4.2. Buckets Can Overlap

Each filter is evaluated independently against the input document set. A document can satisfy multiple filters and appear in multiple buckets.

For instance, an in-stock premium product is counted in both `in_stock` and `premium`. Therefore:

- Do not assume the sum of bucket `doc_count` values equals the input document count.
- Do not sum buckets to compute unique documents if filters can overlap.
- If mutually exclusive groups are needed, design explicit conditions—for example, `premium` and `standard` must be two distinct values of the same field.

This is an important distinction between the `filters` aggregation and a mutually exclusive partitioning.

### 4.3. `other_bucket` Collects Documents Matching No Filter

You can enable `other_bucket` to create an additional bucket for documents matching none of the declared filters:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "availability": {
      "filters": {
        "filters": {
          "in_stock": {
            "term": {
              "in_stock": true
            }
          },
          "out_of_stock": {
            "term": {
              "in_stock": false
            }
          }
        },
        "other_bucket": true,
        "other_bucket_key": "unclassified"
      }
    }
  }
}
~~~

`unclassified` will contain documents matching neither `in_stock=true` nor `in_stock=false`—for example, documents missing `in_stock` or holding another value. It is not a "no category" bucket unless the filters are designed around category.

`other_bucket` is disabled by default. `other_bucket_key` lets you name the extra bucket; if omitted, Elasticsearch uses the default name `other`.

### 4.4. Unnamed Filter Array Form

The `filters` aggregation can also accept an array of filters:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "price_groups": {
      "filters": {
        "filters": [
          {
            "range": {
              "price_vnd": {
                "lt": 500000
              }
            }
          },
          {
            "range": {
              "price_vnd": {
                "gte": 500000,
                "lt": 2000000
              }
            }
          },
          {
            "range": {
              "price_vnd": {
                "gte": 2000000
              }
            }
          }
        ]
      }
    }
  }
}
~~~

With the array form, the response uses positional bucket keys like `0`, `1`, `2` instead of business labels. If an API needs human-readable keys, named filters are generally more convenient.

### 4.5. `filters` Can Contain Sub-Aggregations

Each bucket can compute its own metrics. Example:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "availability": {
      "filters": {
        "filters": {
          "in_stock": {
            "term": {
              "in_stock": true
            }
          },
          "out_of_stock": {
            "term": {
              "in_stock": false
            }
          }
        }
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price_vnd"
          }
        }
      }
    }
  }
}
~~~

In the response, each bucket has `doc_count` and `average_price`. This is helpful when a dashboard needs to compare average prices between in-stock and out-of-stock groups.


## 5. `global` Aggregation: Bypassing the Top-Level Query

### 5.1. Scope of the Global Bucket

The `global` aggregation creates a bucket containing all documents within the search request's target index scope, without applying the request's top-level query. Thus, hits and a `global` aggregation can count two different document sets:

- `hits` still obeys the query.
- The `global` bucket ignores that query and starts from the full index/search context document scope.
- Child aggregations inside the `global` bucket can re-filter the document set according to what needs to be aggregated.

For example, a user searches for "coffee grinder", while the dashboard wants to compare active product counts across the entire index:

~~~http
GET /products/_search
{
  "size": 10,
  "query": {
    "match": {
      "title": "coffee grinder"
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

In the response:

- `hits.total` counts documents matching "coffee grinder".
- `aggregations.all_products.doc_count` counts all documents in the global scope.
- `aggregations.all_products.active_products.doc_count` counts all active products, including products that do not match "coffee grinder".

This is useful when a single page displays search results alongside a broader catalog overview widget.

### 5.2. Global Does Not Automatically Preserve Query Filters

Suppose the top-level query includes both keywords and a tenant condition:

~~~json
{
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
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "is_active": true } }
      ]
    }
  }
}
~~~

A `global` aggregation ignores the entire top-level query, including filters inside a `bool` query. If you need statistics for the current tenant or only active products, you must reapply those conditions in child aggregations:

~~~http
GET /products/_search
{
  "size": 0,
  "query": {
    "match": {
      "title": "coffee grinder"
    }
  },
  "aggs": {
    "all_products": {
      "global": {},
      "aggs": {
        "tenant_products": {
          "filter": {
            "term": {
              "tenant_id": "tenant-a"
            }
          },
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
  }
}
~~~

In multi-tenant setups, never rely on a top-level tenant filter to protect a `global` aggregation: `global` ignores that filter. The backend must reapply tenant/ACL scope inside child aggregations, or avoid exposing `global` aggregations on that request. This is a critical security requirement.

### 5.3. Global Can Only Be Used at the Root Aggregation Level

`global` is a top-level bucket and can only be declared at the root of `aggs`. Do not place `global` inside a bucket such as `filter`, `filters`, or `terms`.

Valid structure:

~~~json
{
  "aggs": {
    "all_documents": {
      "global": {},
      "aggs": {
        "active_only": {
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

If you are already inside a parent bucket and want to compute over a different document set, revisit your aggregation tree structure or split it into an independent root aggregation; `global` is not a mechanism to escape a parent bucket at arbitrary depths.

### 5.4. When to Use Global?

- Displaying full catalog counts alongside query-filtered search results.
- Comparing current query hit counts with total index documents.
- Computing an index-wide baseline and placing child `filter` buckets inside for comparison.
- Dashboards needing global metrics while still returning keyword-matched hits.

Do not use `global` casually. Because it bypasses the top-level query, the aggregation can scan far more documents and bypass business filters if they are not reapplied. Always evaluate tenant/ACL boundaries before returning figures.

## 6. `missing` Aggregation: Counting Documents Without Field Values

### 6.1. Basic Syntax

The `missing` aggregation creates a single bucket for documents lacking an indexed value in the chosen field:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "missing_brand": {
      "missing": {
        "field": "brand"
      }
    }
  }
}
~~~

Abbreviated response:

~~~json
{
  "aggregations": {
    "missing_brand": {
      "doc_count": 12
    }
  }
}
~~~

`doc_count` is the number of documents in the aggregation scope with no indexed value for `brand`. If the top-level query narrows the document set, the `missing` bucket also evaluates only those documents unless placed inside a `global` bucket.

### 6.2. Missing Fields, Null, and Empty Arrays

Aggregations operate on indexed values rather than simply checking whether JSON `_source` contains a key. Common cases:

| Data in `_source` | Typical behavior with `keyword` |
|---|---|
| `brand` property absent | No indexed value; counted in `missing` bucket |
| `"brand": null` | By default no value indexed; counted in `missing` bucket |
| `"brand": []` | No elements to index; counted in `missing` bucket |
| `"brand": ""` | Empty string is a valid `keyword` term; NOT counted as missing |
| `"brand": ["Acme", "RoastCo"]` | Has values; document does not belong to `missing` bucket |

A common pitfall is that an empty string is not `null`. With `keyword`, an empty string can be indexed as a term; if you want to treat it as "not entered", handle it during ingestion or filter separately for empty strings.

With `text` fields, an analyzer may produce no tokens from empty or whitespace-only strings. Check your actual analyzer and mapping; the table above describes typical `keyword` behavior.

### 6.3. `null_value` Changes Explicit Null Handling

You can declare `null_value` in the mapping to replace explicit `null` values with a substitute term:

~~~http
PUT /products_null_demo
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

Index documents:

~~~http
POST /products_null_demo/_bulk?refresh=wait_for
{ "index": { "_id": "1" } }
{ "brand": "Acme" }
{ "index": { "_id": "2" } }
{ "brand": null }
{ "index": { "_id": "3" } }
{}
~~~

Semantic outcome:

- Document 1 has term `Acme`.
- Document 2 has term `UNKNOWN` because the mapping substituted explicit `null`.
- Document 3 lacks the `brand` field and remains missing.

Query counting missing values:

~~~http
GET /products_null_demo/_search
{
  "size": 0,
  "aggs": {
    "missing_brand": {
      "missing": {
        "field": "brand"
      }
    },
    "explicit_null_replaced": {
      "filter": {
        "term": {
          "brand": "UNKNOWN"
        }
      }
    }
  }
}
~~~

In this example, the `missing` bucket counts document 3; `explicit_null_replaced` counts document 2. `null_value` replaces explicit `null`, not absent properties.

### 6.4. Missing Aggregation vs. Exists Query

You can use an `exists` query inside `must_not` to select documents lacking an indexed value:

~~~http
GET /products/_search
{
  "size": 0,
  "query": {
    "bool": {
      "must_not": [
        {
          "exists": {
            "field": "brand"
          }
        }
      ]
    }
  }
}
~~~

The two approaches serve different goals:

- `missing` aggregation returns a bucket `doc_count` and can hold sub-aggregations.
- `must_not exists` query filters the hits set itself and the scope of regular aggregations.

If you need to count documents missing a field while keeping hits for the original query, use `missing` aggregation. If you want hits to return only documents missing the field, use `exists` in the query.

### 6.5. When to Use Missing?

- Monitoring the proportion of products lacking a brand or description.
- Detecting documents missing timestamps, classification codes, or required attributes.
- Building data-quality dashboards by ingest source.
- Placing child metrics to analyze documents missing a field by category or status.

The `missing` aggregation does not automatically detect "invalid business values." For example, `UNKNOWN`, `N/A`, or empty strings may still be indexed values. To treat them as missing data, define explicit filters or normalization.


## 7. REST API Lab: Filter, Filters, Global, and Missing

This lab creates an index `basic_aggregations_scope_demo` with six products to observe query scope, bucket overlap, `other_bucket`, global scope, and missing-data cases. Use Kibana Dev Tools Console on a practice cluster. If the index already exists, pick a new name and replace it consistently across requests; do not delete indices holding real data.

### 7.1. Step 1 — Create the Mapping

~~~http
PUT /basic_aggregations_scope_demo
{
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
      "price_vnd": { "type": "long" }
    }
  }
}
~~~

`brand` is `keyword` and replaces explicit `null` with `UNKNOWN`. `in_stock` is `boolean` for true/false grouping; documents lacking this field will go into the other bucket when `other_bucket` is enabled.

### 7.2. Step 2 — Index Sample Documents

~~~http
POST /basic_aggregations_scope_demo/_bulk?refresh=wait_for
{ "index": { "_id": "P-101" } }
{ "product_id": "P-101", "title": "Coffee grinder mini", "category": "coffee-grinder", "brand": "Acme", "is_active": true, "in_stock": true, "price_vnd": 950000 }
{ "index": { "_id": "P-102" } }
{ "product_id": "P-102", "title": "Coffee grinder pro", "category": "coffee-grinder", "brand": null, "is_active": true, "in_stock": false, "price_vnd": 1750000 }
{ "index": { "_id": "P-103" } }
{ "product_id": "P-103", "title": "Coffee beans roasted", "category": "coffee-beans", "brand": "RoastCo", "is_active": true, "in_stock": true, "price_vnd": 180000 }
{ "index": { "_id": "P-104" } }
{ "product_id": "P-104", "title": "Coffee grinder archived", "category": "coffee-grinder", "is_active": false, "in_stock": false, "price_vnd": 500000 }
{ "index": { "_id": "P-105" } }
{ "product_id": "P-105", "title": "Coffee grinder travel", "category": "coffee-grinder", "brand": "", "is_active": true, "price_vnd": 680000 }
{ "index": { "_id": "P-106" } }
{ "product_id": "P-106", "title": "Coffee grinder artisan", "category": "coffee-grinder", "brand": [], "is_active": true, "in_stock": true, "price_vnd": 1100000 }
~~~

Intentional data characteristics:

- `P-102` sends `brand: null`, which the mapping indexes as `UNKNOWN`.
- `P-104` omits `brand`.
- `P-105` has an empty string for `brand`; with `keyword`, this is an indexed empty term.
- `P-106` has `brand: []`, producing no indexed value for the field.
- `P-105` omits `in_stock`, to test `other_bucket`.
- `P-103` is coffee beans, so it does not match the phrase "coffee grinder" while still being active.

### 7.3. Step 3 — Count One Bucket with filter Aggregation

~~~http
GET /basic_aggregations_scope_demo/_search
{
  "size": 0,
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
    "matching_in_stock": {
      "filter": {
        "term": {
          "in_stock": true
        }
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price_vnd"
          }
        }
      }
    }
  }
}
~~~

The top-level query selects `P-101`, `P-102`, `P-105`, and `P-106`. The `filter` aggregation counts only `P-101` and `P-106` because those two documents have `in_stock=true`. `P-103` is excluded for not matching `title`; `P-104` is excluded for being inactive.

### 7.4. Step 4 — Create Multiple Buckets with filters Aggregation

~~~http
GET /basic_aggregations_scope_demo/_search
{
  "size": 0,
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
    "availability": {
      "filters": {
        "filters": {
          "in_stock": {
            "term": {
              "in_stock": true
            }
          },
          "out_of_stock": {
            "term": {
              "in_stock": false
            }
          }
        },
        "other_bucket": true,
        "other_bucket_key": "unknown_stock"
      }
    }
  }
}
~~~

With the sample data, expected counts are:

- `in_stock`: `P-101` and `P-106`, `doc_count` equals 2.
- `out_of_stock`: `P-102`, `doc_count` equals 1.
- `unknown_stock`: `P-105` missing `in_stock`, `doc_count` equals 1.

The three buckets in this example are mutually exclusive because of the true/false boolean filters and the `other` bucket catching documents matching neither. Adding a `premium` filter to the same `filters` aggregation could overlap with `in_stock` or `out_of_stock`.

### 7.5. Step 5 — Use global to Aggregate Beyond the Query

~~~http
GET /basic_aggregations_scope_demo/_search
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
          },
          "aggs": {
            "availability": {
              "filters": {
                "filters": {
                  "in_stock": {
                    "term": {
                      "in_stock": true
                    }
                  },
                  "out_of_stock": {
                    "term": {
                      "in_stock": false
                    }
                  }
                },
                "other_bucket": true,
                "other_bucket_key": "unknown_stock"
              }
            }
          }
        }
      }
    }
  }
}
~~~

`hits` contains only active products matching "coffee grinder" (`P-101`, `P-102`, `P-105`, `P-106`). The `all_products` bucket contains all six documents because `global` ignores the query. The child bucket `active_products` counts five active documents, including `P-103` (coffee beans) which did not match the title search. That is the core behavior to observe in the response.

Inside the `availability` bucket under `active_products`, expect `in_stock` to have three documents (`P-101`, `P-103`, `P-106`), `out_of_stock` to have one document (`P-102`), and `unknown_stock` to have one document (`P-105`).

### 7.6. Step 6 — Count Documents Missing brand

~~~http
GET /basic_aggregations_scope_demo/_search
{
  "size": 0,
  "query": {
    "match": {
      "title": "coffee grinder"
    }
  },
  "aggs": {
    "missing_brand": {
      "missing": {
        "field": "brand"
      }
    },
    "explicit_null_replaced": {
      "filter": {
        "term": {
          "brand": "UNKNOWN"
        }
      }
    },
    "empty_brand": {
      "filter": {
        "term": {
          "brand": ""
        }
      }
    }
  }
}
~~~

Within the documents matching `title`:

- `missing_brand` counts `P-104` and `P-106`.
- `explicit_null_replaced` counts `P-102` because explicit `null` was mapped to `UNKNOWN`.
- `empty_brand` counts `P-105` because an empty string is a `keyword` term.

Thus `missing_brand.doc_count` equals 2 in this request.

`P-104` lacks the `brand` property; `P-106` has an empty array; neither has an indexed value.

### 7.7. Step 7 — Nest Child Metrics Inside a Missing Bucket

You can break down documents missing `brand` by category:

~~~http
GET /basic_aggregations_scope_demo/_search
{
  "size": 0,
  "aggs": {
    "missing_brand": {
      "missing": {
        "field": "brand"
      },
      "aggs": {
        "by_category": {
          "terms": {
            "field": "category"
          }
        }
      }
    }
  }
}
~~~

The `missing_brand` bucket holds `P-104` and `P-106`; the child `by_category` aggregation splits those two documents by category. This structure is helpful for data quality dashboards.

### 7.8. Step 8 — Cross-Check with an exists Query

~~~http
GET /basic_aggregations_scope_demo/_search
{
  "size": 10,
  "query": {
    "bool": {
      "must_not": [
        {
          "exists": {
            "field": "brand"
          }
        }
      ]
    }
  }
}
~~~

The query returns documents with no indexed value for `brand`. Compare the hits against `missing_brand.doc_count` from the previous request; remember that if the top-level query differs, the counting scope also differs.


## 8. Choosing Aggregations and Organizing Query Scope

### 8.1. Comparing the Four Aggregations

| Aggregation | Bucket count | Document scope | When to use |
|---|---:|---|---|
| **filter** | One | Top-level query ∩ child filter | Need metrics for a single subset |
| **filters** | One per filter, plus optional `other` | Top-level query ∩ each filter | Need to compare multiple conditions in parallel |
| **global** | One root bucket | Ignores search request's top-level query | Need a baseline broader than the hits set |
| **missing** | One | Top-level query ∩ documents missing indexed value | Auditing field completeness |

Quick selection guide:

- Exactly one extra condition? Use `filter`.
- Multiple conditions to aggregate simultaneously? Use `filters`.
- Need to bypass the current query to aggregate a broader scope? Use `global`, then reapply required filters.
- Need to count documents lacking a field value? Use `missing`.

### 8.2. Use a Top-Level Query When All Aggregations Share a Condition

If all aggregations require only active documents, placing `is_active=true` in the top-level query is cleaner and more efficient:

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
    "missing_brand": {
      "missing": {
        "field": "brand"
      }
    },
    "availability": {
      "filters": {
        "filters": {
          "in_stock": {
            "term": {
              "in_stock": true
            }
          },
          "out_of_stock": {
            "term": {
              "in_stock": false
            }
          }
        }
      }
    }
  }
}
~~~

Both `missing_brand` and `availability` automatically evaluate only active documents. If each aggregation needs a different condition, keep the shared query at the top level and add child `filter`/`filters` per target.

### 8.3. Avoid Unnecessarily Repeating the Same Filter

If the top-level query already enforces `is_active=true`, do not repeat this filter in every child aggregation unless you intentionally create a different scope. Repeating it does not necessarily break results, but it bloats the DSL and risks accidental divergence when one place is updated and another is not.

Conversely, inside a `global` aggregation, the top-level query is ignored; any condition that must hold—such as tenant, query-level ACLs, status, or category—must be reapplied inside the `global` bucket.

### 8.4. Query Filter and Filter Aggregation Live in Different Places

The same query filter type can appear in two places:

- `bool.filter` inside `query`: excludes documents from hits and from regular aggregations.
- `filter` aggregation inside `aggs`: creates a child bucket while preserving a broader search scope for hits or sibling aggregations.

For example, if hits should include all products matching the title while the dashboard also needs the in-stock count, use a `filter` aggregation. If both hits and all aggregations should show only in-stock products, place the condition in top-level `bool.filter`.

### 8.5. Controlling Aggregation Cost

- Use `size: 0` when only aggregations are needed, avoiding unnecessary hit serialization.
- Narrow the scope via a top-level query when all aggregations share conditions.
- Do not create excessive named filters with complex logic when the dashboard only needs a few groups.
- Limit deep bucket nesting and generated bucket counts; large bucket counts increase memory and processing time.
- Use `global` only when bypassing the top-level query is genuinely required.
- Use `missing` on fields with clear mappings and semantics; do not treat it as a full document quality audit.
- Monitor search latency, aggregation time, heap, and response size on production-like data.

## 9. Common Issues and Diagnostics

### 9.1. `doc_count` Lower Than Total Hits

**Cause:** The `filter` aggregation has an additional condition, or the aggregation runs inside a scope already constrained by the top-level query.

**How to check:** Compare the query, child filter, and `doc_count`; confirm whether documents actually satisfy the bucket's condition.

### 9.2. Sum of Buckets Exceeds Total Documents

**Cause:** Filters inside `filters` aggregation overlap; a document can be counted in multiple buckets.

**Resolution:** Check whether filters are mutually exclusive. If a unique total is required, design mutually exclusive groups or count unique documents with appropriate logic.

### 9.3. `other_bucket` Is 0 Despite Documents Missing the Field

**Possible causes:** The top-level query already excluded those documents; another filter still matched; or the field has an indexed value produced by the mapping/normalizer.

**How to check:** Run the request over the full target set, check `exists` and the mapping, and compare against each filter in the `filters` aggregation.

### 9.4. Global Aggregation Returns Larger Numbers Than Expected

**Cause:** `global` ignores the top-level query, including query filters used to constrain tenant or status.

**Resolution:** Add the required conditions inside child aggregations under the `global` bucket. For multi-tenant data, verify ACL and tenant scope before returning statistics.

### 9.5. Missing Aggregation Does Not Count Explicit Null as Expected

**Cause:** The mapping defines `null_value`, causing explicit `null` to be indexed under the substitute value; or an ingest pipeline populated the field.

**Resolution:** Inspect the mapping and document `_source`, query the substitute term, and distinguish absent fields from explicit `null`. `null_value` does not apply to documents lacking the property.

### 9.6. Empty Strings Do Not Appear in the Missing Bucket

**Cause:** With `keyword`, an empty string can be an indexed term, so the document is not considered missing.

**Resolution:** Use a separate filter for empty values, or normalize empty strings to `null`/missing in an ingest pipeline if that is the desired data rule. For `text`, check the analyzer since empty strings may produce no tokens.

### 9.7. Child Metric Has No Value

**Cause:** Documents belong to the bucket but lack the metric field, the field has an incompatible type, or it has no indexed values.

**Resolution:** Compare the bucket's `doc_count` with the metric's `count` (e.g., in `avg`/`stats`); inspect mappings and numeric data. A non-empty bucket does not guarantee every child metric has a non-zero denominator.

## 10. Self-Check Exercises

### Exercise 1 — Choose `filter` or `filters`?

A dashboard needs to count in-stock and out-of-stock products within search results.

**Answer:** Use `filters` aggregation with two named filters `in_stock` and `out_of_stock`. If you only need to count one subset such as in-stock items, use `filter` aggregation.

### Exercise 2 — Why Does Bucket Count Differ from Hits Total?

Top-level query searches for "coffee grinder"; `filter` aggregation counts only `in_stock=true` documents.

**Answer:** The bucket counts only the intersection of the query set and the filter condition. Documents matching the title that are out of stock or missing `in_stock` are excluded from the bucket.

### Exercise 3 — Do `filters` Buckets Add Up to the Total?

A premium product is also in stock. Two named filters `premium` and `in_stock` both match that document.

**Answer:** The document is counted in both buckets. Total `doc_count` can exceed the number of unique documents.

### Exercise 4 — What Does `other_bucket` Contain?

Two filters are `in_stock=true` and `in_stock=false`.

**Answer:** `other_bucket` contains documents matching neither filter, such as documents missing `in_stock` or holding a non-boolean value if permitted by mapping.

### Exercise 5 — Does `global` Ignore Query Filters?

The top-level query filters `tenant_id=tenant-a`, but an aggregation uses `global`.

**Answer:** `global` ignores the top-level query, including the request's tenant filter. You must reapply tenant scope inside the `global` aggregation or avoid using `global` for that request.

### Exercise 6 — How Does `null_value` Affect `missing`?

A `keyword` mapping has `null_value: "UNKNOWN"`. Document A has `brand: null`; document B omits the `brand` field.

**Answer:** A is indexed with term `UNKNOWN`, so it does not belong to the `missing` bucket; B has no indexed value, so it belongs to the `missing` bucket.

### Exercise 7 — Is an Empty String Missing?

A document has `brand: ""` with a `keyword` mapping.

**Answer:** No. An empty string is a valid `keyword` term; a separate filter is needed to count empty values as unpopulated data.

### Exercise 8 — `missing` Aggregation or `exists` Query?

You want to keep keyword search hits while adding a count of documents missing `brand`.

**Answer:** Keep the top-level search query and add a `missing` aggregation. If you want hits to contain only documents missing `brand`, use `must_not` with `exists`.

### Exercise 9 — Metric Count Differs from Bucket `doc_count`?

A bucket has 20 documents, yet `avg(price_vnd)` has a `count` of 17.

**Answer:** Three documents in the bucket lack an indexed numeric value in `price_vnd`; bucket count and metric count measure different scopes.

## 11. Implementation Checklist

- [ ] Determined whether the aggregation needs one bucket, multiple buckets, global scope, or missing fields.
- [ ] Understood that the top-level query restricts the scope of regular aggregations.
- [ ] `filter` aggregation contains only the necessary extra condition.
- [ ] `filters` aggregation has clear bucket names and each filter is tested independently.
- [ ] Confirmed whether `filters` overlap or are mutually exclusive.
- [ ] Enabled `other_bucket` only when documents matching no filter need to be grouped.
- [ ] `global` aggregation is placed at the root of `aggs`.
- [ ] `global` aggregation re-verifies tenant/ACL and required business filters.
- [ ] `missing` is interpreted based on indexed values, mapping, and analyzer.
- [ ] Checked `null_value`, empty arrays, empty strings, and absent fields.
- [ ] Compared bucket `doc_count` with metric `count` when fields may be missing.
- [ ] Used `size: 0` when only aggregations are needed.
- [ ] Verified JSON responses and expected numbers with the REST API lab.
- [ ] Measured aggregation cost with production-like data and concurrency.

## 12. Key Takeaways

`filter` creates one bucket for documents matching an extra condition within the top-level query scope. `filters` creates multiple parallel buckets; buckets can overlap, and `other_bucket` collects documents matching none of the filters.

`global` creates a root-level bucket that ignores the top-level query, so any tenant/ACL or business conditions that must remain enforced have to be reapplied in child aggregations. `missing` counts documents lacking an indexed value for a field; explicit `null`, empty arrays, and empty strings can behave differently depending on mapping and analyzer. `null_value` replaces explicit `null` but does not populate absent fields.

Choose the aggregation matching the data scope you need to summarize, read `doc_count` within the proper query scope, verify mappings, and validate with the REST API before using figures for dashboards or business decisions.

## Official References

- [Elasticsearch — Filter aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-filter-aggregation): creating a single bucket by filter and sub-aggregations.
- [Elasticsearch — Filters aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-filters-aggregation): named filters, array filters, and `other_bucket`.
- [Elasticsearch — Global aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-global-aggregation): aggregations bypassing the top-level query and restricted to root level.
- [Elasticsearch — Missing aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-missing-aggregation): buckets of documents lacking indexed values.
- [Elasticsearch — Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search): queries, hits, aggregations, and responses.
- [Elasticsearch — Exists query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-exists-query): determining whether a field has indexed values.
- [Elasticsearch — Keyword field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword): `keyword` values, normalizers, and `null_value`.
