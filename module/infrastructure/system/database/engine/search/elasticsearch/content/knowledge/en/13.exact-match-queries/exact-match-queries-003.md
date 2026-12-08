# Match All, Match None, and Field Existence Queries

## Lesson Objectives

In the **Exact Match Queries** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, not every query needs to search for a specific keyword. Sometimes an application needs to retrieve all documents within an index scope, sometimes it needs to intentionally return an empty set, and sometimes it needs to check whether a field **has an indexed value or not**.

After this lesson, you will be able to:

1. Explain what needs `match_all`, `match_none`, and `exists` queries solve.
2. Combine `match_all` with `bool.filter` to retrieve all documents satisfying structural conditions.
3. Use `match_none` to represent a query guaranteed to match no documents.
4. Use `exists` to check whether a field has a value that Elasticsearch can query.
5. Distinguish between missing fields, `null`, empty arrays, empty strings, and values ignored by mappings.
6. Combine `exists` with `bool.must_not` to find documents missing a field.
7. Properly handle fields inside `nested` objects and recognize the limitations of `_source` when checking existence.
8. Verify behavior using the REST API and apply it to filters, search APIs, reports, and Java/Spring Data Elasticsearch.

This lesson uses the Elasticsearch REST API in Kibana Dev Tools. Behaviors are explained based on mappings and field indexability; some field types and implementation details may vary across Elasticsearch versions.

## 1. Three Query Types and Three Different Purposes

### 1.1. `match_all` — Match All Documents Within the Search Scope

`match_all` requires no field conditions. It matches all searchable documents in the target index, alias, or data stream that the request hits, subject to access permissions, routing, and request parameters.

```http
GET /products/_search
{
  "query": {
    "match_all": {}
  }
}
```

Example use cases:

- Admin pages that need to list documents in an index.
- Paginating through all data within the permitted scope.
- Combining a baseline query with optional filters.
- Running aggregations over all documents without restricting by search criteria.

By default, `match_all` assigns `_score` equal to 1.0 to hits. If you need to iterate through data in a deterministic order, choose an appropriate sort and paginate using a mechanism suited to your scale; do not rely on arbitrary result ordering.

### 1.2. `match_none` — Match No Documents

`match_none` always returns an empty result set:

```http
GET /products/_search
{
  "query": {
    "match_none": {}
  }
}
```

It is useful when application logic determines that no condition is permitted to return results, for example:

- The user has not selected a valid tenant.
- A mandatory filter has no valid value.
- A query builder branch needs to represent a “no results” state.
- Testing or debugging a complex query by temporarily replacing a subquery with a non-matching query.

`match_none` is not a document deletion command and does not modify data in the index. It only controls the hit set of the current search request.

### 1.3. `exists` — Field Has an Indexed Value

`exists` checks whether a document has **a value indexed by Elasticsearch for the field**:

```http
GET /products/_search
{
  "query": {
    "exists": {
      "field": "sku"
    }
  }
}
```

This is not merely checking whether the property name appears in the source JSON. The mapping and indexing options determine whether a value can be queried.

For example, a field can still appear in `_source` yet not be indexed because:

- Its value is `null` and the mapping does not declare `null_value`.
- Its value is an empty array `[]`.
- Its value is ignored due to `ignore_above`.
- An invalid value is ignored due to `ignore_malformed`.
- The field is configured with neither an inverted index nor doc values.

Therefore, understand `exists` as **the existence of a queryable value according to the mapping**, not a pure JSON property check.

### 1.4. Comparison Table

| Query | Match condition | Typical result | Purpose |
|---|---|---|---|
| `match_all` | No filtering condition | All documents in the search scope | Listing, baseline for filters/aggregations |
| `match_none` | Always false | No hits | Expressing an empty-result state |
| `exists` | Field has an indexed value | Documents having a field value | Checking if a field is queryable |
| `bool.must_not + exists` | Field has no indexed value | Documents missing a value per mapping | Finding missing/incomplete data |

## 2. `match_all` in Query DSL

### 2.1. Retrieving All Documents

Basic request:

```http
GET /products/_search
{
  "query": {
    "match_all": {}
  }
}
```

An illustrative response:

```json
{
  "hits": {
    "total": {
      "value": 3,
      "relation": "eq"
    },
    "hits": [
      {
        "_index": "products",
        "_id": "p01",
        "_score": 1.0,
        "_source": {
          "sku": "ES-001",
          "title": "Elasticsearch căn bản"
        }
      }
    ]
  }
}
```

This is only an illustrative response snippet; actual document counts, ordering, and contents depend on the index.

If `size` is not specified, Elasticsearch uses the Search API's default page size. Thus, “matches all documents” does not mean a single response returns millions of documents. `hits.total` describes the total hit count according to the counting mode, while `hits.hits` only contains the requested result page.

### 2.2. Using `size: 0` When Only Aggregations Are Needed

If you do not need the document list and only want to compute statistics:

```http
GET /products/_search
{
  "size": 0,
  "query": {
    "match_all": {}
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 20
      }
    }
  }
}
```

`size: 0` does not stop the query from running; it only instructs Elasticsearch not to return the hit list in the response. Aggregations are still executed across the documents matching `match_all`.

### 2.3. Combining `match_all` with `bool.filter`

A query can use `match_all` as the baseline condition and add filters:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match_all": {}
        }
      ],
      "filter": [
        {
          "term": {
            "category": "search"
          }
        },
        {
          "range": {
            "price_vnd": {
              "lte": 300000
            }
          }
        }
      ]
    }
  }
}
```

Logically, this query is equivalent to fetching documents satisfying:

```text
category = "search"
AND price_vnd <= 300000
```

In many cases, you can write the filters directly inside `bool.filter` without `match_all`. Keeping `match_all` inside `must` can be helpful when a query builder needs a uniform baseline clause, though it is not a mandatory Query DSL requirement.

### 2.4. `match_all` and Scoring

`match_all` assigns a default score of 1.0 to every matching document. If the application does not need relevance scoring and only needs filtering, place the conditions in `filter`. If ranking by a business value is needed, you can sort by a field or use an intentional scoring mechanism.

Example sorting by price:

```http
GET /products/_search
{
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "price_vnd": "asc"
    }
  ]
}
```

If multiple documents share the same price, add a deterministic secondary sort criterion, such as `sku` or `_id` if compatible with your mapping and pagination needs. This makes results across pages more predictable.

### 2.5. The Scope of `match_all` Is Not Every Piece of Data in the Cluster

The request `GET /products/_search` only searches the `products` target, not automatically all indices in the cluster. Other constraints can also affect the result set:

- Aliases with filters or routing.
- Data streams and backing indices.
- Routing passed in the request.
- Document-level security or access permissions.
- Parameters such as `pre_filter_shard_size`, preference, and shard state relate to execution and do not turn the query into a cluster-wide scan.

Therefore, when hit counts are lower than expected, verify the target index/alias, routing, and permissions before concluding that data was lost.

## 3. `match_none` in Query DSL

### 3.1. Syntax and Behavior

```http
GET /products/_search
{
  "query": {
    "match_none": {}
  }
}
```

The result contains no hits. `hits.total.value` equals 0 if total hits are returned according to the request's counting mode.

`match_none` does not need to know fields, analyzers, or document values. It is a query that never matches.

### 3.2. When to Use It in a Query Builder?

Suppose an API receives a list of allowed categories. If the list is empty and business rules stipulate that no data may be viewed, the query builder can generate `match_none`:

```json
{
  "query": {
    "match_none": {}
  }
}
```

This clearly expresses the state “no valid conditions, return no data”.

**Distinguish from an empty filter list:** depending on how code constructs `bool`, a bool query with no clauses can have different semantics than expected. If business logic strictly requires no results, use `match_none` explicitly rather than relying on the default behavior of an empty query.

### 3.3. Using `match_none` in a `bool` Branch

Example:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "should": [
        {
          "term": {
            "category": "search"
          }
        },
        {
          "match_none": {}
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

The `match_none` branch contributes no hits. The query can still return documents belonging to the `search` category from the `term` branch.

In practice, there is no need to add `match_none` to every bool query. It is more useful when a query builder needs to substitute a conditional branch or maintain a uniform query structure across multiple states.

### 3.4. `match_none` Does Not Delete or Modify Data

The following operations serve completely different purposes:

- `match_none` in `_search`: returns no hits.
- `DELETE /index/_doc/id`: deletes a document by ID.
- `_delete_by_query`: deletes documents matching a query.

Do not use `match_none` to infer that data has been deleted. If a search request returns empty, the data may still exist and remain readable via the Get API by ID.

## 4. `exists`: Does the Field Have an Indexed Value?

### 4.1. Syntax

```http
GET /products/_search
{
  "query": {
    "exists": {
      "field": "published_at"
    }
  }
}
```

The query returns documents that have an indexed value for `published_at`. The field can be `keyword`, `text`, numeric, date, boolean, or another type that supports existence checks.

`exists` does not analyze query strings like `match`. It does not search for keywords inside text; it checks for the presence of a field value according to the mapping.

### 4.2. Missing Fields and `null` Fields

Consider three documents:

```json
{ "sku": "A-001" }

{ "sku": "A-002", "optional_note": null }

{ "sku": "A-003", "optional_note": "Giao hàng buổi sáng" }
```

If `optional_note` does not declare `null_value`, the first two documents generally have no indexed value for this field:

- `A-001`: the field is missing.
- `A-002`: the field is present in JSON with value `null`; by default, this creates no indexed value.
- `A-003`: has a string, so it has an indexed value.

An `exists` query on `optional_note` typically returns only `A-003`.

**This is a critical difference from checking JSON:** `_source` of `A-002` may contain the key `optional_note`, yet `exists` still treats the field as having no indexed value.

### 4.3. Empty Arrays, Empty Strings, and Populated Arrays

| Value in `_source` | Default `exists` | Reason |
|---|---|---|
| Field does not appear | No | No value |
| `"note": null` | No | `null` is not indexed as a value by default |
| `"note": []` | No | Array has no elements |
| `"note": [null, null]` | No | No real value to index |
| `"note": ""` | **Yes** | An empty string is still a value |
| `"note": " "` | **Yes** | A whitespace string is a value |
| `"note": ["", "ghi chú"]` | **Yes** | Has at least one indexed value |
| `"note": ["ghi chú", null]` | **Yes** | Has at least one valid value |

For `text` fields, an analyzer might not produce useful terms from certain input strings depending on the tokenizer/filter. For `keyword` fields, an empty string is an indexable value. When precise testing is required, inspect the actual field type and analyzer.

### 4.4. `null_value` Changes `exists` Results

A mapping can configure `null_value` for supported field types, for example:

```json
{
  "properties": {
    "optional_tag": {
      "type": "keyword",
      "null_value": "__NULL__"
    }
  }
}
```

When a document has `"optional_tag": null`, Elasticsearch uses the substitute value `__NULL__` for indexing. Consequently:

- `exists` on `optional_tag` can match that document.
- `term` with `optional_tag: "__NULL__"` can find the substitute value.
- `_source` still retains the original JSON value `null`; `null_value` does not rewrite the source.

`null_value` only handles explicit null values according to field rules; it does not turn missing fields or empty arrays into a value. Verify support for each field type and avoid sentinel strings that could collide with real business data.

### 4.5. Values Ignored Due to Mapping

A field can appear in `_source` without having an indexed value if the mapping ignores that value.

| Configuration | Example | Impact on `exists` |
|---|---|---|
| `ignore_above` on `keyword` | String exceeds character limit | That value is not indexed for the field |
| `ignore_malformed` on numeric/date fields | Unparseable value allowed to be skipped | Invalid value may not create an indexed value |
| `index: false` and `doc_values: false` | Field remains only in source, no query structures | `exists` cannot find an indexed value |
| `index: false` but `doc_values: true` (if supported by type) | No inverted index, yet doc values exist | `exists` may still work via doc values |

Therefore, do not conclude that “`exists` is always equivalent to `index: true`”. Elasticsearch can check values through other supporting structures such as doc values, depending on field type and mapping.

### 4.6. Field Has No Indexed Value Yet Remains in `_source`

Example mapping:

```json
{
  "properties": {
    "external_payload": {
      "type": "keyword",
      "index": false,
      "doc_values": false
    }
  }
}
```

Document:

```json
{
  "sku": "ES-900",
  "external_payload": "RAW-REFERENCE-001"
}
```

If `_source` is enabled, `GET /index/_doc/ES-900` can return `external_payload`. However, the field has neither an inverted index nor doc values, so `exists` has no indexed value to find.

**Do not use `exists` as a JSON payload validation check.** If you need to verify whether a key appears in the raw data, handle it via validation in the application, an ingest pipeline, or an appropriately indexed field model.

## 5. Combining `exists` with `bool`

### 5.1. Finding Documents That Have a Field

```http
GET /products/_search
{
  "query": {
    "exists": {
      "field": "sku"
    }
  }
}
```

This is a common way to retrieve only documents with an indexed identifier value.

### 5.2. Finding Documents Missing a Field Using `must_not`

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must_not": [
        {
          "exists": {
            "field": "published_at"
          }
        }
      ]
    }
  }
}
```

This query returns documents **without an indexed value** for `published_at`. Depending on the mapping, the result set can include missing fields, default null fields, empty arrays, or ignored values.

If the field has `null_value`, an explicit null may be treated as existing. Therefore, read the mapping before interpreting the result as “JSON lacks the key”.

### 5.3. Combining Field Existence with Other Conditions

For example, find products that have a publication date and are in stock:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "exists": {
            "field": "published_at"
          }
        },
        {
          "term": {
            "in_stock": true
          }
        }
      ]
    }
  }
}
```

Place conditions inside `filter` when they only decide whether a document is selected and do not need to contribute to the relevance score.

### 5.4. Finding Documents Missing Any of Several Required Fields

```http
GET /products/_search
{
  "query": {
    "bool": {
      "should": [
        {
          "bool": {
            "must_not": [
              {
                "exists": {
                  "field": "sku"
                }
              }
            ]
          }
        },
        {
          "bool": {
            "must_not": [
              {
                "exists": {
                  "field": "category"
                }
              }
            ]
          }
        },
        {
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
      ],
      "minimum_should_match": 1
    }
  }
}
```

`minimum_should_match: 1` requires at least one “missing field” branch to be true. The result consists of documents missing at least one of the three fields. If business rules require **missing all** of the fields, the logic must change; do not confuse OR with AND.

### 5.5. Combining `match_all` and `exists`

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match_all": {}
        }
      ],
      "filter": [
        {
          "exists": {
            "field": "sku"
          }
        },
        {
          "exists": {
            "field": "price_vnd"
          }
        }
      ]
    }
  }
}
```

This is a “get all documents having both SKU and price” query. In many query builders, you can omit the `match_all` clause and keep only the filters. The example is written explicitly to illustrate the role of a baseline query.

## 6. `exists` with `object`, `nested`, and Multi-Fields

### 6.1. Subfields in a Regular `object`

With the mapping:

```json
{
  "supplier": {
    "type": "object",
    "properties": {
      "name": { "type": "keyword" },
      "country": { "type": "keyword" }
    }
  }
}
```

You can check a subfield:

```http
GET /products/_search
{
  "query": {
    "exists": {
      "field": "supplier.name"
    }
  }
}
```

This checks the indexed value of `supplier.name`. It does not require all other subfields of `supplier` to exist as well.

### 6.2. Fields Inside `nested` Must Use a `nested` Query

If `offers` is mapped as `nested`, its elements are stored as nested Lucene documents. To find parent documents that have at least one offer containing the `seller` field, you must wrap `exists` inside a `nested` query:

```http
GET /products/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "exists": {
          "field": "offers.seller"
        }
      },
      "score_mode": "none"
    }
  }
}
```

The result is parent documents having at least one nested offer with an indexed value for `offers.seller`. Placing `exists` on a nested field directly in the root context does not perform the join from nested documents back to the parent with the intended semantics.

If you need to find parent documents that **do not have any nested offer containing seller**, use `bool.must_not` at the parent level wrapping the positive `nested` query:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must_not": [
        {
          "nested": {
            "path": "offers",
            "query": {
              "exists": {
                "field": "offers.seller"
              }
            }
          }
        }
      ]
    }
  }
}
```

### 6.3. Multi-Field: Parent Field Can Exist While Subfield Does Not

Suppose the mapping is:

```json
{
  "title": {
    "type": "text",
    "fields": {
      "keyword": {
        "type": "keyword",
        "ignore_above": 10
      }
    }
  }
}
```

A document has `title` set to `"Elasticsearch căn bản"`. The original value still exists and the `title` field can be analyzed into terms, but the string length exceeds `ignore_above`, so `title.keyword` may have no indexed value.

Therefore:

- `exists` on `title` can match.
- `exists` on `title.keyword` may not match.
- `_source.title` still keeps the original string.

Specify the exact full field name when checking, especially with multi-fields, field aliases, and multi-level mapping structures.

## 7. Hands-On Lab: Verifying `match_all`, `match_none`, and `exists`

This lab uses the Kibana Dev Tools Console. A dedicated index is named `es-lab-exact-003`; you need permissions to create indices, write documents, and search. Before creating it, check:

```http
HEAD /es-lab-exact-003
```

If the index already exists, pick a new name and substitute it consistently across requests. Do not delete or overwrite data that does not belong to the lab.

### Step 1 — Create a Mapping Demonstrating Different Existence Cases

```http
PUT /es-lab-exact-003
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "price_vnd": {
        "type": "long"
      },
      "optional_note": {
        "type": "keyword"
      },
      "explicit_null": {
        "type": "keyword",
        "null_value": "__NULL__"
      },
      "long_code": {
        "type": "keyword",
        "ignore_above": 5
      },
      "unindexed_code": {
        "type": "keyword",
        "index": false,
        "doc_values": false
      },
      "offers": {
        "type": "nested",
        "properties": {
          "seller": {
            "type": "keyword"
          },
          "price_vnd": {
            "type": "long"
          }
        }
      }
    }
  }
}
```

Special fields designed for verification:

- `optional_note`: has no `null_value`; missing, null, empty array, and empty string will produce different `exists` results.
- `explicit_null`: uses `null_value: "__NULL__"` so explicit nulls are indexed as a sentinel.
- `long_code`: `ignore_above: 5` skips indexing strings longer than 5 characters.
- `unindexed_code`: disables both inverted index and doc values; the value may still sit in `_source`.
- `offers`: nested field to practice checking existence in a nested context.

Inspect the mapping after creation:

```http
GET /es-lab-exact-003/_mapping
GET /es-lab-exact-003/_settings
```

### Step 2 — Ingest Five Representative Documents

`_bulk` accepts NDJSON: each action line is followed by a document line. The trailing newline at the end of the payload must be preserved.

```http
POST /es-lab-exact-003/_bulk
{"index":{"_id":"p01"}}
{"sku":"ES-001","title":"Elasticsearch căn bản","category":"search","price_vnd":250000,"explicit_null":null,"long_code":"TOO-LONG-CODE","unindexed_code":"SRC-1","offers":[{"seller":"alpha","price_vnd":100000},{"seller":"beta","price_vnd":300000}]}
{"index":{"_id":"p02"}}
{"sku":"DB-002","title":"SQL thực chiến","category":"database","price_vnd":180000,"optional_note":"","explicit_null":"ready","long_code":"A12","unindexed_code":"SRC-2","offers":[]}
{"index":{"_id":"p03"}}
{"sku":"ES-003","title":"Elasticsearch nâng cao","category":"search","price_vnd":390000,"optional_note":null,"explicit_null":null,"long_code":"XYZ","unindexed_code":"SRC-3","offers":[{"seller":"gamma","price_vnd":260000}]}
{"index":{"_id":"p04"}}
{"sku":"JV-004","title":"Java và Spring Data","category":"application","price_vnd":310000,"optional_note":["","ghi chú"],"long_code":"C44","unindexed_code":"SRC-4"}
{"index":{"_id":"p05"}}
{"sku":"TS-005","title":"Thiết kế hệ thống","category":"architecture","price_vnd":220000,"optional_note":[],"explicit_null":[],"unindexed_code":"SRC-5","offers":[]}

```

Check `errors` in the Bulk response and each `items[].index`. An HTTP 200 at the request level does not guarantee all five documents succeeded. If there are errors, read `items[].index.error` before continuing.

Refresh so Search can see the data:

```http
POST /es-lab-exact-003/_refresh
GET /es-lab-exact-003/_count
```

If the index is new and all five operations succeeded, the expected `count` is **5**.

### Step 3 — Use `match_all` to Retrieve All Documents

```http
GET /es-lab-exact-003/_search
{
  "size": 10,
  "query": {
    "match_all": {}
  }
}
```

Expect five hits: `p01`, `p02`, `p03`, `p04`, and `p05`. Each hit typically has `_score: 1.0` because `match_all` does not distinguish relevance.

Try counting only without returning hits:

```http
GET /es-lab-exact-003/_search
{
  "size": 0,
  "query": {
    "match_all": {}
  }
}
```

The total hit count is still expected to be 5; `hits.hits` is an empty array due to `size: 0`.

### Step 4 — Use `match_none` to Return an Empty Set

```http
GET /es-lab-exact-003/_search
{
  "query": {
    "match_none": {}
  }
}
```

Expect `hits.total.value` to be 0 and no hits. Run `match_all` again to confirm the documents still exist; `match_none` does not delete data.

### Step 5 — Find `optional_note` Fields with an Indexed Value

```http
GET /es-lab-exact-003/_search
{
  "_source": ["sku", "optional_note"],
  "query": {
    "exists": {
      "field": "optional_note"
    }
  }
}
```

Expected results:

- `p02` has an empty string `""` — still treated as a value.
- `p04` has an array containing an empty string and `"ghi chú"` — has at least one indexed value.

**Expected result: `p02` and `p04`.**

Non-matching documents:

- `p01`: field is missing.
- `p03`: field is `null` and has no `null_value`.
- `p05`: field is an empty array `[]`.

This directly verifies that `exists` is not equivalent to “the key appears in JSON”.

### Step 6 — Find Documents Missing `optional_note`

```http
GET /es-lab-exact-003/_search
{
  "_source": ["sku", "optional_note"],
  "query": {
    "bool": {
      "must_not": [
        {
          "exists": {
            "field": "optional_note"
          }
        }
      ]
    }
  }
}
```

Expected result: **`p01`, `p03`, and `p05`**. They illustrate a missing field, a default null, and an empty array, respectively.

### Step 7 — Test the Effect of `null_value`

```http
GET /es-lab-exact-003/_search
{
  "_source": ["sku", "explicit_null"],
  "query": {
    "exists": {
      "field": "explicit_null"
    }
  }
}
```

Expected results include **`p01`, `p02`, and `p03`**:

- `p01`, `p03`: source value is `null`, but the mapping substitutes `__NULL__` when indexing.
- `p02`: has value `ready`.
- `p04`: field is missing.
- `p05`: empty array, creates no indexed value.

Verify the sentinel:

```http
GET /es-lab-exact-003/_search
{
  "_source": ["sku", "explicit_null"],
  "query": {
    "term": {
      "explicit_null": "__NULL__"
    }
  }
}
```

Expect `p01` and `p03`. In `_source`, their values remain `null`; the sentinel is only how they are represented when indexed.

### Step 8 — Test `ignore_above`

```http
GET /es-lab-exact-003/_search
{
  "_source": ["sku", "long_code"],
  "query": {
    "exists": {
      "field": "long_code"
    }
  }
}
```

Expected results include **`p02`, `p03`, and `p04`**:

- `p01` has `"TOO-LONG-CODE"` which is longer than 5 characters, so the value is not indexed into `long_code`.
- `p02` has `"A12"`, `p03` has `"XYZ"`, `p04` has `"C44"`, all within the limit.
- `p05` lacks the field.

Even though `p01` has a `long_code` value in `_source`, `exists` does not match that field because the value was ignored during indexing.

### Step 9 — Field Remaining Only in `_source`

```http
GET /es-lab-exact-003/_search
{
  "_source": ["sku", "unindexed_code"],
  "query": {
    "exists": {
      "field": "unindexed_code"
    }
  }
}
```

With a mapping that disables both `index` and `doc_values`, no document has an indexed value queryable through this field. The expected result is **empty**, even though all five documents contain `unindexed_code` in `_source`.

Fetch a document directly by ID:

```http
GET /es-lab-exact-003/_doc/p01
```

The Get response can still show `_source.unindexed_code = "SRC-1"`. This illustrates why you should not use `exists` to check for the presence of a key in the source JSON.

### Step 10 — Check Field Existence in a Nested Path

Find parent documents that have at least one offer containing `seller`:

```http
GET /es-lab-exact-003/_search
{
  "_source": ["sku", "offers"],
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "exists": {
          "field": "offers.seller"
        }
      },
      "score_mode": "none"
    }
  }
}
```

Expected results:

- `p01`: has two offers, both with a seller.
- `p03`: has one offer with seller gamma.

**Correct result: `p01` and `p03`.** Documents `p02` and `p05` have empty arrays; `p04` has no offers.

### Step 11 — Combine `match_all`, `exists`, and Business Filters

For example, retrieve all products in the `search` category, priced at most 300,000, and having an indexed `explicit_null`:

```http
GET /es-lab-exact-003/_search
{
  "size": 10,
  "_source": ["sku", "category", "price_vnd", "explicit_null"],
  "query": {
    "bool": {
      "must": [
        {
          "match_all": {}
        }
      ],
      "filter": [
        {
          "term": {
            "category": "search"
          }
        },
        {
          "range": {
            "price_vnd": {
              "lte": 300000
            }
          }
        },
        {
          "exists": {
            "field": "explicit_null"
          }
        }
      ]
    }
  }
}
```

In the lab dataset:

- `p01` is in the search category, priced at 250,000, and has the indexed value `__NULL__` for `explicit_null`.
- `p03` is in the search category but priced at 390,000, failing the range condition.
- The other documents do not belong to the search category.

Expected result contains only **`p01`**.

## 8. Summary Table of Expected Lab Results

| Query | Expected document IDs | Meaning |
|---|---|---|
| `match_all` | `p01, p02, p03, p04, p05` | All documents |
| `match_none` | Empty | No documents |
| `exists(optional_note)` | `p02, p04` | Empty string is still a value |
| `must_not exists(optional_note)` | `p01, p03, p05` | Missing, default null, or empty array |
| `exists(explicit_null)` | `p01, p02, p03` | Null replaced with sentinel |
| `term(explicit_null = "__NULL__")` | `p01, p03` | Find indexed substitute null value |
| `exists(long_code)` | `p02, p03, p04` | `p01` ignored due to `ignore_above` |
| `exists(unindexed_code)` | Empty | Neither index nor doc values |
| `nested + exists(offers.seller)` | `p01, p03` | Has nested offer containing seller |
| `match_all + category/search + price + exists` | `p01` | Combining baseline query and filters |

If your results differ from the table, check in this order:

1. Did Bulk return `errors: false`?
2. Is `_count` equal to 5?
3. Does the mapping have the right `null_value`, `ignore_above`, `index`, and `doc_values`?
4. Was the index refreshed after Bulk?
5. Are the field names and nested path correct?
6. Is the request targeting the right index and access permissions?

## 9. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| `match_all` fetches all documents in the cluster | It only fetches documents in the request's target index/alias/data stream and within access scope |
| `match_all` always returns every document in one response | `size` and pagination mechanisms still limit the returned hits |
| `match_none` deletes data | It only causes the query to return no hits |
| `exists` checks if the key is in `_source` | It checks whether the field has an indexed value per the mapping |
| A `null` field always exists for `exists` | By default, null creates no indexed value; `null_value` can change that |
| An empty string is equivalent to null | An empty string is a value and is usually indexed for `keyword` |
| An empty array counts as an existing field | An empty array produces no values to index |
| `index: false` always makes `exists` fail to match | If doc values remain enabled and the field supports it, `exists` may use doc values |
| `ignore_above` removes the value from source JSON | It skips the value in the corresponding index field; `_source` may still keep the string |
| `must_not exists` finds strictly JSONs without the key | It finds documents without an indexed value; may include nulls/empty arrays/ignored values |
| `exists` on a nested field can be placed directly at root | Needs a `nested` query to inspect nested documents and join back to the parent |
| `exists` replaces application validation | It only reflects queryability per mapping, not business rule validation |

## 10. When to Use Each Query in an Application?

### 10.1. Using `match_all`

- Admin pages with a default listing before any keyword is entered.
- Aggregate reports across all documents in an index/tenant.
- Query builders needing to start from the full document set and apply structural filters.
- Quickly inspecting document counts or contents in a lab index.

For large indices, do not use `match_all` with a large `size` to load all data at once. Use pagination as needed, `search_after` with deterministic sorting, or an appropriate export mechanism.

### 10.2. Using `match_none`

- No valid tenant/role/condition exists.
- A mandatory filter has no selection.
- A query builder wants to express a branch that cannot match.
- Testing empty responses without creating dummy data.

If the system has authorization requirements, do not rely on the client sending `match_none` to protect data. Access rights must be enforced on the server/Elasticsearch security layer; users could alter the request if they have direct query access.

### 10.3. Using `exists` and `must_not exists`

- Filtering products that have images, publication dates, identifiers, or metadata.
- Finding documents missing mandatory fields for data cleanup.
- Detecting incomplete records before state transitions.
- Identifying documents with analyzable values before aggregations.
- Checking that nested items have a required field.

If the goal is “does the JSON have the key or not”, design validation or store an explicit flag field; do not infer it from `exists` when the mapping actively ignores values.

## 11. Notes on Java / Spring Data Elasticsearch Integration

These queries can be constructed using the Elasticsearch Java API Client or Spring Data Elasticsearch. Regardless of the Java API differences, the final semantics are still governed by Query DSL and the mapping on the cluster.

- `match_all` usually corresponds to a query retrieving all documents in the index scope, combinable with filters and sorts.
- `match_none` should be explicitly generated when business logic determines there are no results.
- `exists` uses the field name from the Elasticsearch mapping, which does not necessarily match the Java property name if custom field names are used.
- `must_not exists` is useful for querying incomplete data, but you must understand `null_value`, `ignore_above`, and settings that skip values.
- For `nested`, the query builder must construct a `nested` query with the appropriate path; creating an `exists` query at the root alone will not preserve the right semantics.
- If you need to distinguish missing fields from explicit null fields, store an additional status or inspect source data; a `null_value` mapping could cause them or explicit nulls to produce a sentinel indexed value when configured.
- Write integration tests for missing fields, nulls, empty strings, empty arrays, and values ignored due to mapping.

Do not treat Java annotations/entities as sole proof of `exists` behavior. Read the actual mapping and verify requests/responses against the cluster.

## 12. Self-Check Questions

1. How do `match_all` and `match_none` differ in their matching document sets?
2. Why does `match_all` not guarantee returning every document in a single response?
3. Does `match_none` delete documents from an index?
4. Does `exists` check properties in `_source` or indexed values?
5. Do a missing field and a `null` field produce the same default `exists` result?
6. Why is an empty string `""` usually treated as existing, whereas an array `[]` is not?
7. How does `null_value` affect `exists` and `_source`?
8. A keyword field with `ignore_above: 5` receives a 10-character string. Does the value remain in `_source`? Does `exists` match?
9. If `index: false` yet `doc_values: true`, can we conclude `exists` is always false?
10. Why does `index: false` combined with `doc_values: false` make a field unfindable by `exists`?
11. Which query finds documents missing `published_at`?
12. When checking the `offers.seller` field in a nested mapping, what structure must wrap the query?
13. In the lab, why do `p02` and `p04` match `exists(optional_note)`?
14. Why do `p01` and `p03` match `term(explicit_null = "__NULL__")` even though `_source` contains null?
15. When needing all documents but only returning results belonging to category `search` and having an SKU, which queries should be combined?
16. When should application-level validation be used instead of `exists`?

**Suggested Answers:**

1. `match_all` matches all documents in the request scope; `match_none` matches no documents.
2. Because `size`, pagination, and response limits still apply.
3. No, it only controls the results of the search request.
4. Indexed values according to the mapping.
5. Not necessarily; by default, both missing and null create no indexed value.
6. An empty string is still a value; an empty array has no elements to index.
7. Null is replaced with the sentinel when indexed; `_source` keeps null.
8. The string remains in `_source` but is skipped in the keyword field; `exists` does not match that field.
9. No; doc values can supply values for `exists` if the field type supports it.
10. Because there is neither an inverted index nor doc values to query the value.
11. `bool.must_not` containing `exists(published_at)`.
12. A `nested` query with `path: offers`.
13. `p02` has an empty string; `p04` has an array containing an empty string and a note.
14. The `null_value` mapping indexes the sentinel `__NULL__` for explicit nulls.
15. `match_all` combined with `bool.filter` containing `term(category)` and `exists(sku)`.
16. When you need to verify whether a key is in the source JSON, distinguish null/missing, or enforce business rules outside indexing semantics.

## 13. Key Takeaways

**`match_all` selects all documents within the search scope; `match_none` selects no documents; `exists` selects documents with an indexed value for the specified field.** These are three simple yet essential tools when building query builders, data filters, admin pages, and document quality checks.

When using `exists`, always read the mapping before interpreting results: missing fields, nulls, empty arrays, empty strings, `null_value`, `ignore_above`, `ignore_malformed`, `index`, and `doc_values` can all alter the matching document set. For nested fields, place `exists` inside the proper `nested` query. When integrating with Java/Spring Data Elasticsearch, testing these edge cases ensures the API returns accurate results against actual data rather than merely matching the visible JSON structure.
