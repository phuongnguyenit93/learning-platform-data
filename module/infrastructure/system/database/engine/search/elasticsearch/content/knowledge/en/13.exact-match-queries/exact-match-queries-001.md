# Search API and Query DSL Structure

## 1. What Do Search API and Query DSL Solve?

In the **Exact Match Queries** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, we need to understand how to send a search request and describe conditions in JSON. Elasticsearch provides indexing and full-text search capabilities, document analysis, relevance scoring, aggregation, vector search, while also supporting shard management, query optimization, security, and Java/Spring Data Elasticsearch integration.

When an application needs to find a product by SKU, retrieve orders by status, filter records by a time range, or search product names by keyword, it sends a **Search API request** to Elasticsearch. The request body usually contains a **Query DSL** expression to describe the search conditions.

Two related but distinct concepts:

- **Search API** is the HTTP API that receives search requests, specifies the target index, pagination options, sorting, source filtering, timeout, aggregations, and returns the response.
- **Query DSL** is the JSON-based query language placed in the body of the Search API. It describes which documents match and how conditions are combined.
- **Term-level queries** are a group of queries that inspect indexed values based on criteria such as a term, a list of terms, ID, field existence, or value ranges. This group is commonly used for exact lookups and filters.
- **Full-text queries** such as `match` analyze text using an analyzer to find content close to the keywords entered by the user.

For example, an application needs to find the exact SKU `HP-0007/XL` in the `products` index:

```http
POST /products/_search
{
  "query": {
    "term": {
      "sku": "HP-0007/XL"
    }
  }
}
```

The HTTP endpoint `/_search` belongs to the Search API; the `query` and `term` objects belong to Query DSL. Whether the query actually performs an exact match also depends on the **mapping of the `sku` field**, the data sent during indexing, and the normalizer (if any).

### Learning Objectives

After this lesson, you will be able to:

1. Read the structure of a Search API request consisting of the HTTP method, path, query parameters, and JSON body.
2. Distinguish the Search API from Query DSL and the query groups.
3. Write queries for exact matches using `term`, `terms`, `ids`, and the necessary filters.
4. Combine conditions using `bool` with `must`, `filter`, `should`, and `must_not`.
5. Read responses via `hits`, `_score`, `_source`, `_shards`, `timed_out`, and `aggregations`.
6. Use sorting, source filtering, and pagination for the right purpose.
7. Know how to check mappings, validate queries, explain, and profile when a query does not return the expected results.
8. Avoid confusion between exact match, full-text search, query-string syntax, and query security.

## 2. Structure of a Search API Request

A basic REST search request has the form:

```http
POST /<index-or-alias>/_search
{
  "query": {
    "...": {}
  }
}
```

It can be broken down into four parts:

| Component | Example | Role |
| --- | --- | --- |
| HTTP method | `POST` or `GET` | Sends the search request |
| Endpoint | `/products/_search` | Selects the index, alias, or index scope |
| Query parameters | `?routing=tenant-01`, `?allow_partial_search_results=false` | Adjusts how the request is executed |
| Request body | `{"query": {...}, "size": 10}` | Query DSL and search options |

In a practical example:

```http
POST /products/_search?allow_partial_search_results=false
{
  "size": 10,
  "query": {
    "term": {
      "category": "audio"
    }
  }
}
```

The request above finds up to 10 documents whose `category` matches the term `audio`. The parameter `allow_partial_search_results=false` requires the request to fail if it cannot return complete results according to the shard condition; the appropriate policy depends on business requirements.

### 2.1. GET or POST?

The Search API supports both GET and POST in many cases. POST is a common choice when the query has a JSON body because it works well with HTTP clients, proxies, and testing tools. Some clients/proxies do not handle a GET body consistently, even though Elasticsearch may accept a GET request with a body.

POST example:

```http
POST /products/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  }
}
```

Example of GET with a body in Dev Tools:

```http
GET /products/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  }
}
```

For applications, prefer an HTTP method and body-sending approach clearly supported by the client/server/proxy. Do not cram complex Query DSL into the URL via manual string concatenation.

### 2.2. Selecting the Target Index

The Search API can search on a single index:

```http
POST /products/_search
```

Or multiple indices in the same cluster:

```http
POST /products-2025,products-2026/_search
```

Or using a wildcard:

```http
POST /products-*/_search
```

Or an alias:

```http
POST /products-read/_search
```

The index/alias chosen in the URL determines the dataset that can be queried. The same Query DSL run against different indices may return different results due to differences in data, mappings, analyzers, shards, and access permissions.

**Do not confuse multiple indices with the Multi Search API:** `/a,b/_search` runs a single logical search across the selected set of indices; `/_msearch` accepts multiple header/body pairs and returns multiple independent search responses.

### 2.3. Endpoint Without an Index

```http
POST /_search
{
  "query": {
    "match_all": {}
  }
}
```

When no index is specified in the path, the index scope is determined by default rules and the permissions of the user/request. In business applications, you should explicitly specify an index or alias to avoid unexpectedly broad queries.

## 3. Request Body Structure: Where Does Query DSL Live?

A Search API body can contain multiple top-level option groups:

```json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } }
      ]
    }
  },
  "from": 0,
  "size": 10,
  "sort": [
    { "price": "asc" }
  ],
  "_source": ["sku", "name", "price"],
  "track_total_hits": true,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      }
    }
  }
}
```

Common top-level components:

| Top-level component | Purpose |
| --- | --- |
| `query` | Conditions for selecting documents using Query DSL |
| `from` | Starting offset position for offset pagination |
| `size` | Maximum number of hits to return |
| `sort` | Rules for sorting results |
| `_source` | Selects source fields to return |
| `track_total_hits` | Controls counting the total number of hits |
| `aggs` / `aggregations` | Computes statistics, buckets, or metrics |
| `highlight` | Returns text snippets with matching portions highlighted |
| `timeout` | Limits search execution time according to API semantics |
| `post_filter` | Filters hits after aggregations have been calculated in query context |
| `suggest` | Suggests completions/keywords according to configuration |

Not every request needs all of these sections. Send only the options serving your specific requirement; an overly complex body can increase resource usage and make diagnostics harder.

### 3.1. A Query Object Is an Expression Tree

Query DSL has a nested JSON structure. Each query is typically an object with the query name as its key:

```json
{
  "term": {
    "category": "audio"
  }
}
```

A compound query such as `bool` contains child queries:

```json
{
  "bool": {
    "must": [
      {
        "match": {
          "name": "tai nghe"
        }
      }
    ],
    "filter": [
      {
        "term": {
          "category": "audio"
        }
      }
    ]
  }
}
```

You can read it from outside in:

1. `bool` is a compound query.
2. `must` contains full-text conditions that must match and can contribute to the score.
3. `filter` contains mandatory category conditions that do not contribute to the score.
4. A document must satisfy the mandatory conditions to appear in the results.

### 3.2. Query DSL Is Not SQL

Query DSL does not directly use `SELECT ... WHERE ...` syntax. Instead, it expresses conditions as JSON objects. For example:

Conceptually equivalent SQL:

```sql
SELECT *
FROM products
WHERE category = 'audio'
  AND price <= 2000000;
```

Query DSL:

```json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  }
}
```

This is a comparison of data-filtering intent, not a claim that the two engines share the same transactions, joins, null semantics, or execution plans.

## 4. Preparing Mapping So Exact Queries Work Correctly

Exact queries depend on mapping. An identifier string typically needs `keyword`; names/descriptions need `text`; prices and stock need numeric types; dates need `date`.

Create the lab index:

```http
PUT /products-search-lab
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "category": {
        "type": "keyword"
      },
      "brand": {
        "type": "keyword"
      },
      "price": {
        "type": "long"
      },
      "stock": {
        "type": "integer"
      },
      "available": {
        "type": "boolean"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

Create sample documents:

```http
PUT /products-search-lab/_doc/1?refresh=wait_for
{
  "sku": "HP-0007/XL",
  "name": "Tai nghe Bluetooth chống ồn",
  "category": "audio",
  "brand": "Acme Audio",
  "price": 1490000,
  "stock": 12,
  "available": true,
  "created_at": "2026-11-01T09:00:00Z"
}

PUT /products-search-lab/_doc/2?refresh=wait_for
{
  "sku": "HP-0008/XL",
  "name": "Tai nghe chụp tai",
  "category": "audio",
  "brand": "Sound Lab",
  "price": 990000,
  "stock": 8,
  "available": true,
  "created_at": "2026-11-02T09:00:00Z"
}

PUT /products-search-lab/_doc/3?refresh=wait_for
{
  "sku": "KB-0010",
  "name": "Bàn phím cơ không dây",
  "category": "accessories",
  "brand": "Key Works",
  "price": 890000,
  "stock": 5,
  "available": true,
  "created_at": "2026-11-03T09:00:00Z"
}

PUT /products-search-lab/_doc/4?refresh=wait_for
{
  "sku": "HP-0007/XL-B",
  "name": "Tai nghe Bluetooth phiên bản màu đen",
  "category": "audio",
  "brand": "Acme Audio",
  "price": 1590000,
  "stock": 0,
  "available": false,
  "created_at": "2026-11-04T09:00:00Z"
}
```

In the lab, `refresh=wait_for` makes documents immediately searchable after writing. When ingesting large volumes of production data, you should not force a refresh after every document.

### 4.1. Check the Mapping Before Writing Queries

```http
GET /products-search-lab/_mapping
```

Verify:

- `sku`, `category`, `brand` are `keyword`.
- `name` is `text`, while `name.keyword` is a `keyword` subfield.
- `price` is `long` and `stock` is `integer`.
- `available` is `boolean`.
- `created_at` is `date`.

If `category` was dynamically mapped as `text`, an exact query might need to use `category.keyword` (if the mapping created that subfield). However, a better solution for a stable business schema is to declare an explicit mapping from the start.

### 4.2. `_source` and Indexed Value Are Two Separate Concepts

`_source` holds the original document content stored according to index settings. The inverted index, doc values, and Lucene structures serving queries have their own representations.

For example, a keyword field with a normalizer can be indexed in lowercase while `_source` still retains uppercase letters. Therefore, an exact match compares against the **indexed term and mapping rules**, not necessarily a byte-for-byte comparison with the JSON source.

## 5. Query Context and Filter Context

Elasticsearch distinguishes two important contexts:

- **Query context:** evaluates how well a document matches; results can receive a `_score` for ranking.
- **Filter context:** evaluates whether a document satisfies a condition or not; no relevance score is calculated from that condition.

Example: find names containing the words “tai nghe” and only include products in the audio category:

```http
POST /products-search-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "audio"
          }
        }
      ]
    }
  }
}
```

`match` inside `must` creates a full-text condition and participates in score calculation. `term` inside `filter` restricts results by category without adding relevance points.

### 5.1. When Should You Use Filter?

Conditions such as:

- `tenant_id` or `customer_id`.
- `status` or `category`.
- Price range, time range.
- In-stock status.
- Country code or document type.

are typically mandatory filtering conditions rather than relevance signals. Therefore, `filter` is usually appropriate.

Filter context may be cached when conditions and workload meet caching criteria, but **there is no guarantee that every filter is always cached**. Do not use `filter` solely expecting a query to certainly be faster; measure it.

### 5.2. When Should You Use Query Context?

Use query context when the degree of match carries ranking meaning:

- Product name matches keywords.
- Description contains relevant content.
- Words appear close together or carry different weights.
- A search signal should contribute to `_score`.

An exact term query can still be placed in query context, but if you only need a yes/no condition and do not need a score, placing it in `filter` is usually clearer in intent.

## 6. `bool`: Combining Conditions

`bool` is an essential compound query for combining multiple conditions.

| Clause | Meaning | Affects score? |
| --- | --- | --- |
| `must` | Document must match the child query | Yes |
| `filter` | Document must match the child query | No |
| `should` | Child query should match; can boost score or become mandatory depending on context | Possibly |
| `must_not` | Document must not match the child query | No |

### 6.1. Example Combining must and filter

Find products whose name contains “bluetooth”, category is audio, price is at most 2,000,000, and in stock:

```http
POST /products-search-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "bluetooth"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "audio"
          }
        },
        {
          "range": {
            "price": {
              "lte": 2000000
            }
          }
        },
        {
          "term": {
            "available": true
          }
        }
      ]
    }
  }
}
```

Results must satisfy all three filters and the full-text query. Documents `1` and `4` have matching names, category audio, and prices within the threshold; however, `4` is out of stock and is excluded. The expected result contains only document `1`.

### 6.2. `should` and minimum_should_match

`should` can be used to express preferred conditions:

```http
POST /products-search-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "audio"
          }
        }
      ],
      "should": [
        {
          "term": {
            "brand": "Acme Audio"
          }
        },
        {
          "range": {
            "price": {
              "lte": 1200000
            }
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

With `minimum_should_match: 1`, a document must match at least one query in `should`. If this setting is omitted, the default depends on whether `bool` has `must`/`filter`: when one of those clauses is present, `should` usually acts only as an optional score booster; when only `should` is present, at least one condition must match.

When business logic requires “must satisfy one of conditions A/B”, set `minimum_should_match` explicitly to avoid broader results than intended.

### 6.3. `must_not` to Exclude Documents

For example, find audio products while excluding out-of-stock products:

```http
POST /products-search-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "audio"
          }
        }
      ],
      "must_not": [
        {
          "term": {
            "available": false
          }
        }
      ]
    }
  }
}
```

`must_not` operates in filter context. If a field may be missing or null, clarify the business semantics: `must_not term false` may include documents that do not have the `available` field at all.

## 7. Term-Level Queries: Searching by Indexed Values

**Term-level queries** are suitable for values that need to be matched by term such as keywords, IDs, statuses, codes, or numbers. This group does not automatically analyze strings into words the way full-text queries typically do.

### 7.1. `term`: A Single Exact Value

```http
POST /products-search-lab/_search
{
  "query": {
    "term": {
      "sku": {
        "value": "HP-0007/XL"
      }
    }
  }
}
```

The expected result is only document `1`. Hyphens, slashes, and leading zeros are part of the SKU string; the `keyword` mapping preserves them as a single value.

Shorthand syntax can be used:

```http
POST /products-search-lab/_search
{
  "query": {
    "term": {
      "category": "audio"
    }
  }
}
```

The object form `{"value": ...}` is useful when adding query options such as `boost`. The shorthand form works well for simple conditions.

**Caution with `text`:** do not use `term` to search for a word on a `text` field unless you understand what terms the analyzer produced. For instance, `name` is analyzed into tokens, whereas `name.keyword` holds the full keyword string. If you need full-text search, use `match` on `name`; if you need an exact match of the entire name, use `term` on `name.keyword`.

### 7.2. `terms`: Matching One of Multiple Values

```http
POST /products-search-lab/_search
{
  "query": {
    "terms": {
      "sku": [
        "HP-0007/XL",
        "KB-0010"
      ]
    }
  }
}
```

This query matches documents whose SKU equals either of the two values. `terms` acts as an “OR” across terms on the same field; it does not analyze each value into words.

For large lists, you need to limit the number of elements and request size as needed. If the list comes from the result of another query or document, you can explore terms lookup as supported by the API/version, but you must manage permissions and reference data size.

### 7.3. `terms_set`: Requiring a Minimum Number of Terms

When a document contains an array of keywords and business rules require matching at least N values from a list, `terms_set` can be suitable. For example, a product has a list of features:

```json
{
  "features": ["bluetooth", "noise-cancelling", "wireless"]
}
```

The `terms_set` query supports checking the number of matching terms against a fixed threshold or a threshold taken from a field in the document. Detailed syntax should be designed according to the specific mapping and requirements; do not use `terms` if the problem genuinely requires counting matching values.

### 7.4. `ids`: Searching by Elasticsearch Document ID

```http
POST /products-search-lab/_search
{
  "query": {
    "ids": {
      "values": ["1", "3"]
    }
  }
}
```

`ids` searches by the document's `_id`. Note the distinction:

- `_id` is the document identifier within the index.
- `sku` is the product code in the business data.
- Two documents can share the same SKU if the application does not enforce uniqueness, yet they still have different `_id` values.

Do not assume `_id` is automatically the SKU or database primary key. Any such convention must be implemented by the application.

## 8. Other Queries Supporting Exact Filtering

### 8.1. `exists`: Does a Field Have an Indexed Value?

```http
POST /products-search-lab/_search
{
  "query": {
    "exists": {
      "field": "brand"
    }
  }
}
```

`exists` checks whether a field has a value present in the index according to Elasticsearch semantics. It does not simply check whether the key appears in the source JSON. A field may be considered non-existent in the index if its value is null, an empty array, ignored by the mapping, or not indexed.

Example filtering documents that have the `stock` field:

```http
POST /products-search-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "exists": {
            "field": "stock"
          }
        }
      ]
    }
  }
}
```

### 8.2. `range`: Filtering by Value Range

```http
POST /products-search-lab/_search
{
  "query": {
    "range": {
      "price": {
        "gte": 900000,
        "lte": 1500000
      }
    }
  }
}
```

Commonly used operators:

| Operator | Meaning |
| --- | --- |
| `gt` | Greater than |
| `gte` | Greater than or equal to |
| `lt` | Less than |
| `lte` | Less than or equal to |

Range queries suit numbers, dates, and field types that support ranges. Do not compare numbers by storing them as keywords and expecting lexicographical order to match numerical order.

Example filtering by time:

```http
POST /products-search-lab/_search
{
  "query": {
    "range": {
      "created_at": {
        "gte": "2026-11-01T00:00:00Z",
        "lt": "2026-12-01T00:00:00Z"
      }
    }
  }
}
```

Using a half-open interval `[gte, lt)` helps avoid boundary overlap when partitioning by month. Timezones and date formats must be consistent between the application and the index.

### 8.3. `prefix`: Values Starting with a String

```http
POST /products-search-lab/_search
{
  "query": {
    "prefix": {
      "sku": {
        "value": "HP-0007"
      }
    }
  }
}
```

`prefix` is suitable when users enter the beginning part of a code. It is not a full-string exact match. On large datasets, prefix queries incur costs depending on the index, term dictionary, and settings; you should benchmark and consider prefix optimization or dedicated autocomplete designs.

### 8.4. `wildcard` and `regexp`: Pattern Queries

```http
POST /products-search-lab/_search
{
  "query": {
    "wildcard": {
      "sku": {
        "value": "HP-0007*"
      }
    }
  }
}
```

Wildcard allows patterns such as `*` and `?`. Patterns with a leading wildcard or complex regexp may have to scan many terms and consume significant CPU. Some of these queries are considered expensive queries and may be restricted depending on cluster configuration.

If the requirement is simply an exact lookup, use `term`; do not use wildcard just because it “can find” the string.

## 9. Distinguishing Exact Match from Full-Text Search

These two query types have different semantics:

| Requirement | Appropriate mapping | Appropriate query |
| --- | --- | --- |
| SKU equals exact `HP-0007/XL` | `keyword` | `term` |
| Category is `audio` or `accessories` | `keyword` | `terms` |
| Name contains words related to “tai nghe” | `text` | `match` |
| Description contains an approximate phrase | `text` | `match_phrase` |
| Price from 900,000 to 1,500,000 | Numeric type | `range` |
| Created date in November | `date` | `range` |
| Document has field `brand` | Appropriate field | `exists` |

Example of the same `name` value having two fields:

```http
POST /products-search-lab/_search
{
  "query": {
    "term": {
      "name.keyword": "Tai nghe Bluetooth chống ồn"
    }
  }
}
```

The query above searches the full keyword string if the subfield exists and the value is indexed. Meanwhile:

```http
POST /products-search-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe"
    }
  }
}
```

This query uses the analyzer of `name` to analyze the text. It can return documents whose names contain matching tokens without requiring the entire string to be identical.

### 9.1. How Does a Normalizer Affect Exact Match?

A keyword field with a normalizer can normalize values at index time and when processing compatible term-level queries. Thus, an exact match matches against the **normalized term representation**, not necessarily distinguishing every difference in casing or diacritics.

For example, if `category` has a lowercase normalizer, a `term` query with `"AUDIO"` can match the indexed term `"audio"`. If you need to distinguish exact original values, keep a field without a normalizer or design an appropriate auxiliary field.

Do not confuse a normalizer with an analyzer: a normalizer keeps the entire keyword as a single token, whereas an analyzer for text can split it into multiple tokens.

## 10. Sorting and Source Filtering

The Search API does not only select documents. It also lets you control how results are sorted and which fields are returned.

### 10.1. Sorting Results

```http
POST /products-search-lab/_search
{
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "sort": [
    {
      "price": {
        "order": "asc"
      }
    },
    {
      "sku": {
        "order": "asc"
      }
    }
  ]
}
```

Results are sorted by ascending price; SKU serves as a secondary key to create a more deterministic order among documents with the same price.

A few notes:

- Fields used for sorting need an appropriate type and mapping, typically keyword, numeric, or date with doc values.
- Sorting on `text` is usually unsuitable; use a `keyword` subfield if you need to sort by the full string.
- Sorting by relevance score uses `"_score"`.
- When sorting by a field, the score may not be computed/returned as you expect; use `track_scores` if you genuinely need scores alongside field sorting.
- If sort values can collide, include a unique/deterministic tie-breaker key so pagination does not duplicate or skip results.

### 10.2. Returning Only Needed Fields

```http
POST /products-search-lab/_search
{
  "_source": [
    "sku",
    "name",
    "price"
  ],
  "query": {
    "term": {
      "category": "audio"
    }
  }
}
```

`_source` filtering reduces the amount of JSON returned when documents have many fields. It does not replace field-level security; a user with index read permission can still query permitted fields via other APIs if roles do not restrict them appropriately.

You can use `_source: false` when only metadata is needed, or include/exclude syntax supported by the Search API. Consider display needs, debugging, and security before returning sensitive data.

## 11. Aggregations in the Search API

The Search API can simultaneously return hits and compute statistics. For example, find audio products and count documents by brand:

```http
POST /products-search-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "by_brand": {
      "terms": {
        "field": "brand",
        "size": 10
      }
    },
    "average_price": {
      "avg": {
        "field": "price"
      }
    }
  }
}
```

`size: 0` requests not returning the hits list, while still returning aggregations. The query filters the input data for both hits and aggregations.

### 11.1. Difference Between `query` and `post_filter`

`post_filter` filters hits after aggregations have already been computed under the query context. This is useful in some faceted navigation UIs: a user selects a facet to filter the product list while wanting to preserve the original facet counts.

Example:

```http
POST /products-search-lab/_search
{
  "query": {
    "match_all": {}
  },
  "post_filter": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "all_categories": {
      "terms": {
        "field": "category"
      }
    }
  }
}
```

Hits only include the audio category, while the `all_categories` aggregation is computed over the document set of the `match_all` query. If the category filter were placed in `query` instead of `post_filter`, the aggregation would also see only audio documents.

This is an important distinction when building a search page with filters and facet statistics.

## 12. Reading a Search API Response

A search response typically has the structure:

```json
{
  "took": 8,
  "timed_out": false,
  "_shards": {
    "total": 1,
    "successful": 1,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": {
      "value": 1,
      "relation": "eq"
    },
    "max_score": 0.0,
    "hits": [
      {
        "_index": "products-search-lab",
        "_id": "1",
        "_score": 0.0,
        "_source": {
          "sku": "HP-0007/XL",
          "name": "Tai nghe Bluetooth chống ồn",
          "category": "audio",
          "price": 1490000
        }
      }
    ]
  }
}
```

This is a shortened illustrative response. Meaning of the fields:

| Field | Meaning |
| --- | --- |
| `took` | Search processing time on the Elasticsearch side, in milliseconds |
| `timed_out` | Indicates whether the request timed out |
| `_shards` | Total participating, successful, skipped, and failed shards |
| `hits.total.value` | Reported hit count |
| `hits.total.relation` | `eq` if exact count; `gte` if lower bound |
| `hits.max_score` | Highest score among the returned hits |
| `hits.hits` | Array of matching documents |
| `_index` | Index containing the document |
| `_id` | Document ID within the index |
| `_score` | Relevance score, if applicable |
| `_source` | Source data returned according to configuration |

### 12.1. Why Can `total` Be `gte`?

Counting the exact total number of hits can consume extra resources. Depending on the `track_total_hits` setting, Elasticsearch may return a lower bound instead of an exact total when counts are large. If the application requires an exact number for business purposes, request appropriate tracking and evaluate the cost.

Do not assume `hits.total.value` is always an exact total without checking `relation`.

### 12.2. A Score of 0 Does Not Mean the Query Failed

Queries in filter context do not compute a relevance score. Therefore, the response may show `_score: 0` or a score without useful ranking meaning. If the application is only doing exact filtering, that can be a normal result.

Conversely, full-text queries in query context usually generate scores to rank relevance. Do not use `_score` as a probability or business metric unless you have designed a dedicated scoring model.

### 12.3. Checking Partial Results

A request can return results even when a shard fails if policy allows partial results. Check `timed_out` and `_shards.failed`; if complete results are required, consider `allow_partial_search_results=false` and handle errors in the application.

HTTP success does not automatically mean every shard returned data successfully.

## 13. Pagination: `from`/`size` and `search_after`

### 13.1. Simple Pagination with `from` and `size`

```http
POST /products-search-lab/_search
{
  "from": 0,
  "size": 10,
  "sort": [
    { "created_at": "desc" },
    { "sku": "asc" }
  ],
  "query": {
    "match_all": {}
  }
}
```

Next page:

```json
{
  "from": 10,
  "size": 10
}
```

`from` is the number of hits skipped at the start, and `size` is the number of hits to retrieve. This approach is simple for the first page and shallow pages, but very deep pages force shards to collect and the coordinator to process many more candidates.

Elasticsearch enforces a depth limit for `from + size` (commonly controlled by `index.max_result_window`). You should not raise this limit arbitrarily just to support deep pagination.

### 13.2. Using `search_after` for Deep Pagination

`search_after` continues from the sort values of the last hit on the previous page. The query must have a deterministic sort, and each page uses the exact sort values returned.

Example first page:

```http
POST /products-search-lab/_search
{
  "size": 2,
  "sort": [
    { "created_at": "asc" },
    { "sku": "asc" }
  ],
  "query": {
    "match_all": {}
  }
}
```

Suppose the last hit on the page returns `"sort": ["2026-11-02T09:00:00.000Z", "HP-0008/XL"]`. Next page:

```http
POST /products-search-lab/_search
{
  "size": 2,
  "search_after": [
    "2026-11-02T09:00:00.000Z",
    "HP-0008/XL"
  ],
  "sort": [
    { "created_at": "asc" },
    { "sku": "asc" }
  ],
  "query": {
    "match_all": {}
  }
}
```

`search_after` values must be taken from the `sort` array of the last hit in the actual response, not computed manually from `_source`. Sort fields need to create a sufficiently deterministic order; if two documents share identical values across all sort fields, add an appropriate tie-breaker.

### 13.3. Point in Time (PIT) When Data Changes Continuously

If data changes while a client is paginating, page results can shift. **Point in Time (PIT)** preserves a consistent view for an allowed duration, combined with `search_after` for more stable pagination.

Open a PIT:

```http
POST /products-search-lab/_pit?keep_alive=1m
```

Then use the PIT ID returned by the response:

```http
POST /_search
{
  "size": 2,
  "pit": {
    "id": "<PIT_ID_FROM_RESPONSE>",
    "keep_alive": "1m"
  },
  "sort": [
    { "created_at": "asc" },
    { "sku": "asc" }
  ],
  "query": {
    "match_all": {}
  }
}
```

Subsequent pages pass `search_after` using the sort values of the last hit. If the response provides a new PIT ID, use the latest ID according to the API documentation for your running version. When finished, close the PIT using the Close Point in Time API:

```http
DELETE /_pit
{
  "id": "<LATEST_PIT_ID>"
}
```

A PIT retains resources tied to the referenced segments; set `keep_alive` appropriately and always close it when done. Syntax and compatibility details should be verified against your specific Elasticsearch version.

## 14. Search API with Routing and Scope Limiting

If an index uses custom routing, you can specify routing in a query parameter so the Search API sends the request to the appropriate shard:

```http
POST /orders/_search?routing=tenant-01
{
  "query": {
    "term": {
      "tenant_id": "tenant-01"
    }
  }
}
```

Routing can reduce the number of shards that must be queried, but **it is not an authorization mechanism**. The user still needs an appropriate role; a tenant condition in Query DSL also does not replace server-tier security controls.

If routing does not match how the document was indexed, results may be missing. The application must use the same routing key for both write and search operations.

## 15. Distinguishing Query DSL from Query String Syntax

The Search API can accept a URL parameter `q` or use the `query_string` query to parse an expression string. This is a different syntax from JSON Query DSL.

Query string example:

```http
GET /products-search-lab/_search?q=category:audio
```

Conceptually equivalent in Query DSL:

```http
POST /products-search-lab/_search
{
  "query": {
    "term": {
      "category": "audio"
    }
  }
}
```

`query_string` supports advanced syntax, where characters like `:`, `+`, `-`, `(`, `)`, `"`, and wildcards can carry special meaning. Directly concatenating user input into a query string can cause syntax errors, broaden the search scope, or generate resource-intensive queries.

For SKUs, emails, and IDs, use structured Query DSL:

```json
{
  "query": {
    "term": {
      "sku": "HP-0007/XL"
    }
  }
}
```

Values are passed as JSON data rather than concatenated into a text query language. You still must validate allowed query fields, input length, and access permissions.

## 16. Troubleshooting a Query That Returns No Results

When a query returns 0 hits, do not immediately conclude the data does not exist. Check from the mapping to the request.

### 16.1. Inspect Document and Mapping

```http
GET /products-search-lab/_doc/1
GET /products-search-lab/_mapping
```

Confirm the document was written and the field has the expected type. If `sku` is `text` while you are using an exact term query, inspect the analyzer/subfield or mapping.

### 16.2. Check with the Analyze API

For text fields or keyword fields with a normalizer, use `_analyze` to see how a string is transformed:

```http
POST /products-search-lab/_analyze
{
  "field": "name",
  "text": "Tai nghe Bluetooth"
}
```

For keyword `sku` without a normalizer:

```http
POST /products-search-lab/_analyze
{
  "field": "sku",
  "text": "HP-0007/XL"
}
```

The expected result for a keyword is a single token preserving the value. If the field has a normalizer, the token may be normalized according to its configuration.

### 16.3. Validate the Query Before Running

```http
POST /products-search-lab/_validate/query?explain=true
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "audio"
          }
        },
        {
          "range": {
            "price": {
              "lte": 1500000
            }
          }
        }
      ]
    }
  }
}
```

The Validate API helps verify validity and can explain how the query is interpreted. A valid query can still return 0 hits if the value does not exist or the mapping/data differs from expectations.

### 16.4. Explain a Specific Document

```http
GET /products-search-lab/_explain/1
{
  "query": {
    "term": {
      "category": "audio"
    }
  }
}
```

Explain helps clarify why a specific document matches or does not match and how its score is calculated. It is not a tool to run in bulk across all traffic.

### 16.5. Profile Slow Queries

```http
POST /products-search-lab/_search
{
  "profile": true,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "audio"
          }
        },
        {
          "range": {
            "price": {
              "lte": 1500000
            }
          }
        }
      ]
    }
  }
}
```

Profile provides shard-level query execution details, useful when investigating complex queries. It carries overhead and does not represent full end-to-end latency such as network, queuing, fetching, and serialization. Do not enable profiling on every production request.

## 17. Common Pitfalls with the Search API and Query DSL

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `term` does not match a value visible in `_source` | Field is text, has a normalizer, exceeds `ignore_above`, or is not indexed | Check mapping, settings, and `_analyze` |
| Query returns 0 hits | Wrong index, wrong field/value, not refreshed yet, or another filter excludes all results | Test a minimal query and inspect documents |
| `match` returns more documents than expected | Analyzer splits string into tokens | Use `keyword`/`term` if exact match is needed |
| `term` on text does not match | Query value is not an indexed token | Use `match` or a keyword subfield |
| Bool query returns too many results | `should` is optional when `must`/`filter` is present | Set `minimum_should_match` appropriately |
| Score is not as expected | Condition is inside `filter` or sort does not use score | Check query context and `track_scores` |
| Total hits is only a lower bound | Total-hit tracking does not require an exact count | Check `hits.total.relation` and `track_total_hits` |
| Search response has hits but is missing data | Timeout or shard failure/partial results | Check `timed_out` and `_shards` |
| Deep pagination is slow | `from`/`size` forces processing many results | Use `search_after` and PIT when appropriate |
| Incorrect numeric sort order | Field is mapped as keyword | Change mapping to numeric type via migration |
| Wildcard query slows down the cluster | Broad pattern, leading wildcard, many terms | Design prefix/search field or restrict query |
| URL query parsed incorrectly | Special characters and encoding | Use structured POST body Query DSL |
| Routed search misses documents | Routing key differs from routing at index time | Keep routing consistent across write and search |

## 18. Comprehensive Lab: Exact Lookup, Filters, and Aggregations

This lab uses the `products-search-lab` index from section 4. If the index already exists, check its mapping before re-running.

### Exercise A — Exact SKU Lookup

```http
POST /products-search-lab/_search
{
  "query": {
    "term": {
      "sku": "HP-0007/XL"
    }
  }
}
```

Expected: one hit with `_id` `1`. Replace with `HP-0007` and observe the result: an exact term is not a prefix.

### Exercise B — Filter Multiple Category Values

```http
POST /products-search-lab/_search
{
  "query": {
    "terms": {
      "category": ["audio", "accessories"]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Expected: all four documents because each document belongs to one of the two categories. Explain why `terms` on `category` differs from `match` on `name`.

### Exercise C — Combining Conditions

Find audio products with price at most 1,500,000 and in stock:

```http
POST /products-search-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "lte": 1500000 } } },
        { "term": { "available": true } }
      ]
    }
  },
  "sort": [
    { "price": "asc" }
  ],
  "_source": ["sku", "name", "price", "stock"]
}
```

Expected: documents `1` and `2`. Document `4` is excluded because `available=false` and its price exceeds the threshold. Try removing each filter one by one to see the effect of each condition.

### Exercise D — Full-Text Combined with Exact Filters

```http
POST /products-search-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "audio"
          }
        },
        {
          "term": {
            "available": true
          }
        }
      ]
    }
  },
  "highlight": {
    "fields": {
      "name": {}
    }
  }
}
```

Observe `_score` and `highlight`. Replace `must` with `filter` and compare: when relevance scoring is not needed, conditions can be placed in filter context.

### Exercise E — Aggregations by Category and Brand

```http
POST /products-search-lab/_search
{
  "size": 0,
  "aggs": {
    "categories": {
      "terms": {
        "field": "category",
        "size": 10
      }
    },
    "brands": {
      "terms": {
        "field": "brand",
        "size": 10
      }
    },
    "average_price": {
      "avg": {
        "field": "price"
      }
    }
  }
}
```

Expected: category audio has three documents, accessories has one document; brand Acme Audio has two documents. The average price result is calculated across four documents. If the lab data has been modified, verify against the actual state rather than assuming these numbers.

### Exercise F — Reading the Response and Evaluating Completeness

For each request, record:

| Attribute | Question |
| --- | --- |
| `took` | How long did the server take to process? |
| `timed_out` | Did the request time out? |
| `_shards.failed` | Did any shard fail? |
| `hits.total.relation` | Is the total hit count exact or only a lower bound? |
| `hits.hits` | Do the returned documents have the right index/ID/source? |
| `_score` | Does the query use relevance scoring or only filtering? |
| `aggregations` | Were the statistics calculated over the right set of documents? |

Do not just record the hit count; explain why that set of documents matches the mapping and Query DSL.

## 19. Integrating Search API in Java and Spring Data Elasticsearch

In Java, applications can use the Elasticsearch Java API Client or Spring Data Elasticsearch. Both approaches build Search API requests and Query DSL; they differ in how builders, entity mappings, and index lifecycles are expressed.

An illustrative example with Spring Data Elasticsearch:

```java
@Document(indexName = "products-search-lab")
public class ProductDocument {

    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    @Field(type = FieldType.Text)
    private String name;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Long)
    private Long price;

    @Field(type = FieldType.Boolean)
    private Boolean available;

    // Constructor/getter/setter per application design.
}
```

Conceptual example using a query builder:

```java
// Pseudocode: builder/API names depend on the Spring Data Elasticsearch version.
Criteria criteria = new Criteria("sku").is("HP-0007/XL");
Query query = new CriteriaQuery(criteria);

// Execute the query via ElasticsearchOperations appropriate for the version.
SearchHits<ProductDocument> hits =
    operations.search(query, ProductDocument.class);
```

This is a conceptual example; verify imports and APIs against your actual library version. The key point is that the `sku` field must be mapped as `keyword` so exact lookups have the intended semantics.

### 19.1. Integration Principles

- Use builders/serializers to construct JSON; do not concatenate Query DSL strings from user input.
- Separate exact lookup methods from full-text search to avoid mixing semantics.
- Verify the actual mapping on the server after creating the index.
- Set appropriate `size` limits, timeouts, and pagination depths.
- Use `_source` filtering to reduce returned data when needed.
- Check timeouts, shard failures, and total-hit relations.
- Enforce index/field authorization on the server; tenant filters in queries do not replace authorization.
- Log necessary metadata while avoiding logging sensitive data from `_source`.

## 20. Process for Designing a Search API Request

When building a search endpoint in an application, you can follow this sequence:

1. **Identify the index/alias:** where does the data live and what scope is the user allowed to access?
2. **Read the mapping:** is the field keyword, text, numeric, date, nested, or vector?
3. **Choose the query type:** exact term-level, full-text, range, existence, prefix, or a combination?
4. **Choose the context:** which conditions need scoring, and which are purely filters?
5. **Combine with `bool`:** clearly define `must`/`filter`/`should`/`must_not` and `minimum_should_match`.
6. **Limit results:** `size`, `sort`, source filtering, and pagination.
7. **Add aggregations/highlighting if needed:** request only what serves the UI/business requirements.
8. **Evaluate completeness:** timeouts, partial shard results, total hits.
9. **Test and observe:** validate, explain, profile, client latency, and cluster resources.
10. **Security:** authentication, authorization, field/query controls, and protecting sensitive data.

Not every request needs a complex query. An exact SKU lookup usually only needs a `term` query on a `keyword` field and an appropriate `size` limit. A product search page may need to combine full-text, filters, sorting, pagination, and aggregations.

## 21. Self-Check Questions

1. How do the Search API and Query DSL differ?
2. Why can the Search API body contain `query`, `sort`, `aggs`, and `_source` together?
3. When should you use `term` instead of `match`?
4. Why is a `keyword` mapping important for SKUs and statuses?
5. How do `must` and `filter` differ in terms of scoring?
6. When `bool` has a `filter`, is `should` mandatory to match by default?
7. How do `terms` and `ids` differ in the type of values they check?
8. Does `exists` check the field in the index or only check the key in the JSON source?
9. Why does `range` require fields with appropriate numeric/date types?
10. What does `hits.total.relation = gte` mean?
11. Why does HTTP success with hits not guarantee that all shards succeeded?
12. When should you use `search_after` instead of `from`/`size`?
13. How does PIT help when paginating over changing data?
14. Why should `query_string` not be used to directly concatenate a SKU from user input?
15. Why does a tenant filter in Query DSL not replace authorization?
16. Does `_source` filtering remove sensitive data from the index?
17. When should `profile` be used, and why should it not stay enabled continuously?

**Key Takeaways:** The Search API is the HTTP gateway receiving search requests; Query DSL is the JSON expression tree describing which documents to find and how conditions are combined. For exact queries, mappings must match the meaning of the data: use `keyword` for SKUs/statuses/IDs, numbers and dates for corresponding comparisons, and choose `term`/`terms`/`ids` in filter context when you only need to determine whether a document matches. Always read the response and verify mappings, shards, timeouts, pagination, and access permissions so the Search API returns accurate and secure results.
