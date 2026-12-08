# Declaring runtime_mappings Per Search Request

## 1. Goal and Context

This lesson belongs to the **Scripting and Computed Fields** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. When indexing data, sometimes we do not yet know all analytical requirements or need to test a derived field before deciding to change mappings and ingest pipelines. A familiar example is calculating order line totals from quantity and unit price, grouping timestamps by day of the week, normalizing legacy values, or extracting attributes from a document structure.

Elasticsearch supports **runtime fields**: fields computed at query time rather than pre-stored in an inverted index or doc values. With the Search API, runtime fields can be declared directly in the **`runtime_mappings`** section of each request. Such a field exists only within the scope of that request, making it ideal for exploring data, testing formulas, or serving an ad-hoc report without altering the index mapping.

This lesson focuses on request-level `runtime_mappings`, writing Painless scripts, checking for missing values, using runtime fields in queries/sorting/aggregations, and evaluating execution cost.

After this lesson, you will be able to:

1. Explain runtime fields and the lifetime of `runtime_mappings` in the Search API.
2. Declare a runtime field with `type`, `script`, `params`, and `emit`.
3. Access fields via doc values and handle documents with missing values.
4. Use runtime fields in queries, sorting, aggregations, and response `fields`.
5. Distinguish request-level `runtime_mappings` from index-level runtime mappings.
6. Compare runtime fields, `script_fields`, and pre-indexed fields.
7. Evaluate Painless cost, script compilation, heap, and latency.
8. Design safe calculation examples with explicit data types.
9. Integrate requests into Java/Spring Boot.
10. Determine when to promote a runtime field to an ingest-time or index-time computed field.

> **Principle:** `runtime_mappings` allows adding a computed field within a single search request. It enables rapid experimentation and avoids altering indices, but the script must run whenever Elasticsearch needs that value. If a field is used frequently for filtering, sorting, or aggregating over large datasets, consider pre-indexing the value.

## 2. What Is a Runtime Field?

A runtime field is a field evaluated at query time. Elasticsearch executes a script for documents requiring the value and emits one or more values matching the declared `type`.

A runtime field can help:

- Create derived fields without reindexing data.
- Test schemas or formulas before promoting them to official mappings.
- Normalize heterogeneous data at search time.
- Override how an existing field is interpreted within the scope of a query.
- Reuse the same computed value across queries, sorting, aggregations, and response `fields`.

For example, a document stores quantity and unit price:

~~~json
{
  "order_id": "ORD-1001",
  "quantity": 3,
  "unit_price": 250000
}
~~~

We can compute the line total:

\[
line\_total = quantity \times unit\_price
\]

If you need to test a report in a single request, there is no need to add `line_total` to every document. Declare a runtime field and let Elasticsearch compute it while running the request.

### 2.1. A runtime field is not an indexed field

Runtime fields are not written to an inverted index like regular keyword/text fields. Values are computed when a query needs them. Therefore:

- It does not increase index size in the way a pre-indexed field does.
- Reindexing is not needed just to add a runtime field definition.
- It can consume CPU and increase latency because the script executes during search.
- It cannot be assumed to match the performance of an indexed field with doc values.
- Runtime values do not appear in the original document's `_source`.

### 2.2. Processing flow

~~~mermaid
flowchart TD
    REQ["Search request"] --> MAP["runtime_mappings"]
    MAP --> SCRIPT["Painless script + params"]
    DOC["Indexed document"] --> INPUT["doc values / _source"]
    INPUT --> SCRIPT
    SCRIPT --> EMIT["emit(value)"]
    EMIT --> USE["query / sort / aggregation / fields"]
    USE --> RESP["Search response"]
~~~

A runtime field is evaluated only when a part of the request needs to read its value. For example, using it in an aggregation may run the script across many matching documents; retrieving the runtime field only in the response for top hits generally has a smaller execution scope.

## 3. runtime_mappings in the Search API

Place `runtime_mappings` at the top level of a search request, alongside `query`, `sort`, `aggs`, `fields`, and `size`.

General structure:

~~~http
GET /my-index/_search
{
  "runtime_mappings": {
    "runtime_field_name": {
      "type": "keyword",
      "script": {
        "source": "emit('calculated-value')"
      }
    }
  },
  "query": {
    "match_all": {}
  },
  "fields": [
    "runtime_field_name"
  ]
}
~~~

A field definition typically includes:

| Component | Role |
|---|---|
| Field name | Name of the runtime field that queries can reference |
| `type` | Data type of emitted values |
| `script.source` | Painless code producing values |
| `script.params` | Request-varying parameters |
| `format` | Format for `date`-typed runtime fields when needed |
| `on_script_error` | Script error handling policy if configured |

In most cases, only `type`, `script.source`, and optionally `script.params` are needed.

### 3.1. Same structure as mapping-level runtime fields

Definitions in a request's `runtime_mappings` use the same field definition format as the `runtime` section in an index mapping. The primary difference is scope:

- `runtime_mappings`: applies only to the current search request.
- `mappings.runtime`: defines runtime fields in the index mapping, active across queries against that index.

You do not need to modify the index mapping to try a request-level runtime field.

### 3.2. A runtime field sharing a name with an indexed field

A runtime field declared in a request can use the same name as a field in the mapping. In that case, the request's runtime definition takes precedence within the scope of that request and shadows the mapped field's value.

This is useful when testing an alternative interpretation, but it can also cause hard-to-spot bugs. Avoid reusing existing field names in normal business queries. If you intentionally override one, document it clearly in code reviews and tests so it is clear which value the query reads.

## 4. Preparing the Hands-On Index

We will use an orders example. The index stores raw data such as quantity, unit price, status, and creation time. The line total field is not stored yet.

~~~http
PUT /orders-runtime-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "quantity": {
        "type": "long"
      },
      "unit_price": {
        "type": "double"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
~~~

Load sample data:

~~~http
POST /orders-runtime-lab/_bulk?refresh=wait_for
{"index":{"_id":"1"}}
{"order_id":"ORD-1001","tenant_id":"tenant-a","status":"paid","category":"audio","quantity":3,"unit_price":250000,"created_at":"2026-11-01T08:15:00Z"}
{"index":{"_id":"2"}}
{"order_id":"ORD-1002","tenant_id":"tenant-a","status":"paid","category":"computer","quantity":1,"unit_price":12500000,"created_at":"2026-11-02T10:30:00Z"}
{"index":{"_id":"3"}}
{"order_id":"ORD-1003","tenant_id":"tenant-a","status":"pending","category":"audio","quantity":2,"unit_price":790000,"created_at":"2026-11-03T14:20:00Z"}
{"index":{"_id":"4"}}
{"order_id":"ORD-1004","tenant_id":"tenant-b","status":"paid","category":"home","quantity":5,"unit_price":180000,"created_at":"2026-11-04T09:00:00Z"}
{"index":{"_id":"5"}}
{"order_id":"ORD-1005","tenant_id":"tenant-a","status":"paid","category":"audio","quantity":0,"unit_price":500000,"created_at":"2026-11-05T16:45:00Z"}
{"index":{"_id":"6"}}
{"order_id":"ORD-1006","tenant_id":"tenant-a","status":"paid","category":"audio","unit_price":350000,"created_at":"2026-11-06T11:10:00Z"}
~~~

Document `ORD-1006` has no `quantity`. This example tests handling missing fields. Document `ORD-1005` has `quantity` equal to `0`; a value of `0` is distinct from an absent value.

## 5. Writing Painless Scripts and Emitting Values

Runtime field scripts use Painless. In the runtime field context, the script must call `emit` to return values; `return` does not replace `emit`.

Example declaring order line total:

~~~http
GET /orders-runtime-lab/_search
{
  "runtime_mappings": {
    "line_total": {
      "type": "double",
      "script": {
        "source": "if (doc['quantity'].size() != 0 && doc['unit_price'].size() != 0) { emit(doc['quantity'].value * doc['unit_price'].value); }"
      }
    }
  },
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "fields": [
    "line_total"
  ],
  "_source": [
    "order_id",
    "quantity",
    "unit_price"
  ]
}
~~~

For documents containing both fields, the script multiplies `quantity` by `unit_price` and emits a `double`. For documents missing `quantity` or `unit_price`, the script does not call `emit`; no runtime value is produced for that document.

Abbreviated response:

~~~json
{
  "hits": {
    "hits": [
      {
        "_id": "1",
        "_source": {
          "order_id": "ORD-1001",
          "quantity": 3,
          "unit_price": 250000
        },
        "fields": {
          "line_total": [750000.0]
        }
      }
    ]
  }
}
~~~

The runtime result appears in `fields`. It is not written back into `_source` or the index.

### 5.1. Type must match emit

`type` determines which value types `emit` accepts. For example:

| Runtime Type | Typical Emitted Value |
|---|---|
| `keyword` | `String` |
| `long` | `long`-compatible integer |
| `double` | Floating-point number |
| `boolean` | `true` or `false` |
| `date` | Timestamp in a format supported by runtime fields |
| `ip` | Valid IP address |
| `geo_point` | Geographic point in a supported format |

If a script emits the wrong type, the request can fail during the query phase. Declare `type` to match the output data and test against sample documents with complete, missing, and boundary values.

### 5.2. Emitting multiple values is supported

A runtime field can emit multiple values for a single document. This is helpful when generating derived tags or groups:

~~~http
GET /orders-runtime-lab/_search
{
  "runtime_mappings": {
    "order_labels": {
      "type": "keyword",
      "script": {
        "source": "if (doc['status'].size() != 0) { emit(doc['status'].value); } if (doc['category'].size() != 0) { emit(doc['category'].value); }"
      }
    }
  },
  "fields": [
    "order_labels"
  ],
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  }
}
~~~

Each `emit` call adds another value to the runtime field. For multi-valued fields, define clear semantics: aggregations count documents per term, while response `fields` may contain multiple values.

## 6. Handling Missing Fields and Invalid Values

The most common mistake in Painless is reading `.value` when a document has no value for that field.

### 6.1. Checking mapping and document values

There are two distinct checks:

- `doc.containsKey('field')`: checks whether the field exists in the mapping/doc-value lookup of the document context. Helpful when querying an alias spanning multiple indices with inconsistent mappings.
- `doc['field'].size() != 0`: checks whether the current document has a value for the field.

If a field is not mapped in one index under an alias, accessing it directly can throw an error. If the field is mapped but the document contains no value, `size()` returns `0`.

Safe pattern:

~~~painless
if (doc.containsKey('quantity') && doc['quantity'].size() != 0) {
    emit(doc['quantity'].value);
}
~~~

### 6.2. Distinguishing missing, zero, and null

For quantity:

- No `quantity` field: `size()` equals `0`.
- `quantity = 0`: `size()` is greater than `0` and `value` equals `0`.
- Positive `quantity`: `size()` is greater than `0` and `value` is greater than `0`.

Do not use `value != 0` in place of a missing check if `0` is valid data.

### 6.3. Never emit null

`emit` does not accept `null`. If data is missing, either skip calling `emit` or apply a business-defined default.

For example, if missing discount means zero discount:

~~~painless
if (doc['unit_price'].size() != 0 && doc['quantity'].size() != 0) {
    double discount = 0.0;
    if (doc['discount_rate'].size() != 0) {
        discount = doc['discount_rate'].value;
    }
    double total = doc['unit_price'].value * doc['quantity'].value;
    emit(total * (1.0 - discount));
}
~~~

Only use a default when business rules explicitly define one. If a missing discount indicates corrupted or incomplete data, skip the document or flag it for review rather than silently treating it as `0`.

## 7. Passing Parameters with params

Do not concatenate variable values into the `source` string. Pass parameters via `params` to keep the script source stable and reduce compilations of distinct scripts.

Example calculating tax-inclusive price with a request-varying `tax_rate`:

~~~http
GET /orders-runtime-lab/_search
{
  "runtime_mappings": {
    "gross_total": {
      "type": "double",
      "script": {
        "source": "if (doc['quantity'].size() != 0 && doc['unit_price'].size() != 0) { emit(doc['quantity'].value * doc['unit_price'].value * params.tax_rate); }",
        "params": {
          "tax_rate": 1.1
        }
      }
    }
  },
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "fields": [
    "gross_total"
  ]
}
~~~

`tax_rate` can be changed to `1.08` in the next request without constructing a new `source` string.

### 7.1. Why use params?

- Keeps the source stable to leverage the script compilation cache.
- Separates calculation logic from input data.
- Reduces the risk of constructing script sources from user input.
- Makes formulas easier to review and test.

### 7.2. Never let clients control arbitrary scripts

Clients should only send allowlisted business parameters, such as a tax rate or classification threshold. The backend validates value ranges before building the request.

Never accept raw Painless source, arbitrary field names, or script bodies from end users. If multiple formulas are needed, select from a backend-defined set of formulas.

## 8. Using Runtime Fields in Queries

After declaring `runtime_mappings`, Query DSL can reference the field like a regular field.

Example finding paid orders with a line total of at least one million:

~~~http
GET /orders-runtime-lab/_search
{
  "runtime_mappings": {
    "line_total": {
      "type": "double",
      "script": {
        "source": "if (doc['quantity'].size() != 0 && doc['unit_price'].size() != 0) { emit(doc['quantity'].value * doc['unit_price'].value); }"
      }
    }
  },
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "tenant_id": "tenant-a"
          }
        },
        {
          "term": {
            "status": "paid"
          }
        },
        {
          "range": {
            "line_total": {
              "gte": 1000000
            }
          }
        }
      ]
    }
  },
  "_source": [
    "order_id",
    "quantity",
    "unit_price"
  ],
  "fields": [
    "line_total"
  ]
}
~~~

The `tenant_id` and `status` filters use indexed fields to narrow the document set first. The `range` on `line_total` evaluates the runtime script on relevant documents.

### 8.1. Combining indexed field queries with runtime fields

Prioritize conditions that can use the inverted index/doc values to shrink the document set before computing runtime fields.

For example:

1. Filter `tenant_id` via `term`.
2. Filter `status` via `term`.
3. Filter `created_at` via `range`.
4. Use a runtime field for the computed condition.

The order inside `bool.filter` is not a guarantee that Elasticsearch executes clauses in the exact written order. The key is designing queries with selective indexed conditions so the engine can prune candidates before evaluating scripts.

### 8.2. A runtime field is not a script query

A script query returns a boolean directly from the script. A runtime field defines a typed field and emits values; queries like `range`, `term`, and `exists` can then reference that field.

Runtime fields are generally easier to reuse within the same request across queries, sorting, aggregations, and `fields`. However, they still incur query-time computation cost.

## 9. Using Runtime Fields in Aggregations

A major strength of runtime fields is their usability in aggregations without reindexing data.

Example computing total amount statistics and grouping orders by day of the week:

~~~http
GET /orders-runtime-lab/_search
{
  "size": 0,
  "runtime_mappings": {
    "line_total": {
      "type": "double",
      "script": {
        "source": "if (doc['quantity'].size() != 0 && doc['unit_price'].size() != 0) { emit(doc['quantity'].value * doc['unit_price'].value); }"
      }
    },
    "created_day": {
      "type": "keyword",
      "script": {
        "source": "if (doc['created_at'].size() != 0) { emit(doc['created_at'].value.dayOfWeekEnum.toString()); }"
      }
    }
  },
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "total_stats": {
      "stats": {
        "field": "line_total"
      }
    },
    "orders_by_day": {
      "terms": {
        "field": "created_day",
        "size": 7
      }
    }
  }
}
~~~

`created_day` uses the day-of-week value from the `date` doc value. `line_total` computes the order line total. Both are evaluated solely within this request.

### 9.1. Aggregations can trigger script execution over many documents

When an aggregation needs runtime values for the entire matching document set, the script may be evaluated across very many documents. Even a `size: 0` request can be resource-intensive if the aggregation spans a large set.

Restrict input data using indexed filters, limit bucket counts, and measure latency against realistic cardinality.

### 9.2. Metric and bucket aggregations

Numeric runtime fields can be used in `avg`, `sum`, `stats`, `min`/`max`, and other compatible aggregations. `keyword` runtime fields can be used in `terms` or `composite` aggregations where the field type and aggregation support it.

Do not assume runtime fields automatically match the performance or full capabilities of indexed fields. Verify mappings, query types, and costs on your deployed Elasticsearch version.

## 10. Using Runtime Fields for Sorting and Returning Fields

### 10.1. Sorting by computed value

Example sorting orders by line total:

~~~http
GET /orders-runtime-lab/_search
{
  "runtime_mappings": {
    "line_total": {
      "type": "double",
      "script": {
        "source": "if (doc['quantity'].size() != 0 && doc['unit_price'].size() != 0) { emit(doc['quantity'].value * doc['unit_price'].value); }"
      }
    }
  },
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "sort": [
    {
      "line_total": {
        "order": "desc",
        "missing": "_last"
      }
    }
  ],
  "fields": [
    "line_total"
  ]
}
~~~

Sorting on a runtime field requires computing values for the documents participating in the sort. With large result sets, this can be a significant cost.

### 10.2. Returning runtime values via fields

Runtime fields are not added to `_source`. To read their values, request them in `fields`:

~~~json
{
  "fields": [
    "line_total",
    "created_day"
  ]
}
~~~

In each hit, `fields` typically returns values as arrays, even when a field has only a single value:

~~~json
{
  "fields": {
    "line_total": [
      750000.0
    ],
    "created_day": [
      "SUNDAY"
    ]
  }
}
~~~

If you only want to return runtime values for top hits, use `fields` and source filtering to limit payload size. Do not expect to find `line_total` inside `_source` because runtime fields do not modify original documents.

## 11. Reading Data from Doc Values and _source

Painless runtime field scripts can access data via `doc` and `_source`. Choose the appropriate source.

### 11.1. Prefer doc values when possible

Doc values are columnar structures stored to serve queries and aggregations. Access via `doc` is generally suitable for `keyword`, numeric, `date`, and fields with doc values.

Example:

~~~painless
if (doc['unit_price'].size() != 0) {
    emit(doc['unit_price'].value);
}
~~~

`text` fields do not have doc values by default. If you need exact tokens/values for computation, use an appropriate `keyword` multi-field such as `title.keyword` or consider `_source` when original content is truly needed.

Do not enable `fielddata` on `text` fields merely to avoid proper field modeling; `fielddata` can consume substantial heap memory.

### 11.2. Reading _source when raw structure is needed

Example document with a `customer` object:

~~~json
{
  "customer": {
    "first_name": "An",
    "last_name": "Nguyen"
  }
}
~~~

Runtime field producing `full_name`:

~~~http
GET /customers/_search
{
  "runtime_mappings": {
    "full_name": {
      "type": "keyword",
      "script": {
        "source": "def customer = params['_source']['customer']; if (customer != null && customer['first_name'] != null && customer['last_name'] != null) { emit(customer['first_name'] + ' ' + customer['last_name']); }"
      }
    }
  },
  "fields": [
    "full_name"
  ],
  "query": {
    "match_all": {}
  }
}
~~~

Reading `_source` is flexible, though typically more expensive than doc values because source must be fetched and deserialized. For aggregations over many documents, benchmark carefully.

### 11.3. Nested fields and arrays of objects

If `_source` contains objects or arrays, the script must check for `null` and structural types before accessing fields. Do not assume every document has the exact same shape.

When nested data has `nested` semantics, distinguish root documents from nested documents and their query/aggregation contexts. A runtime script does not automatically alter `nested` relationships in a mapping.

## 12. Multiple Indices and Heterogeneous Mappings

An alias or data stream can point to multiple indices created at different times. Some indices may have a `quantity` field while others do not.

Use `doc.containsKey` to check whether the field is mapped before accessing it:

~~~painless
if (doc.containsKey('quantity') && doc['quantity'].size() != 0) {
    emit(doc['quantity'].value);
}
~~~

However, `containsKey` does not resolve all schema differences. If the same field name has different types across indices, scripts may still error or encounter incompatible semantics. Standardize mappings with index templates or handle each index appropriately.

### 12.1. Runtime fields can shadow mapped fields

A search request can define a runtime field with the same name as a mapped field, and the runtime definition takes precedence within that request. This allows temporarily changing how data is interpreted, such as reading a legacy value and emitting a new type.

Use this feature cautiously. Two queries referencing the same field name can yield different results if only one request declares `runtime_mappings`.

### 12.2. Checking field capabilities

Before querying across a multi-index alias, inspect mappings and field capabilities to verify field types and doc value availability. If schemas differ, handle them explicitly instead of assuming all indices are identical.

## 13. Request-Level runtime_mappings vs. Other Approaches

| Approach | Scope | Queryable/Filterable? | Sortable/Aggregatable? | Requires Reindex? |
|---|---|---|---|---|
| Request `runtime_mappings` | One search request | Yes | Yes | No |
| Mapping-level runtime field | Index mapping | Yes | Yes | Not just to add a runtime definition |
| `script_fields` | Hit return values | Not usable as a regular query field | Not usable as a regular aggregation field | No |
| Script query | Query boolean condition | Yes | Does not create a reusable field | No |
| Indexed field | Pre-indexed value | Yes | Yes | Usually requires ingest/reindex for backfill |

### 13.1. When to use request-level runtime_mappings

Use when:

- Testing a calculation in a single report.
- One endpoint needs a dedicated derived field.
- Exploring data or temporarily adjusting interpretation.
- You do not want to alter shared mappings yet.
- Validating impact before materializing a field.

### 13.2. When to use mapping-level runtime fields

Use when multiple requests need the same runtime field definition and you want to manage it as part of the index schema. The definition lives in `mappings.runtime` and can be used by any search request.

Mapping-level runtime fields are still computed at query time; placing the definition in the mapping does not turn it into an indexed field.

### 13.3. When to use script_fields

`script_fields` fits when you only need to return a computed value for already-selected hits. It does not offer the same query, sort, and aggregation capabilities as a runtime field.

If you need to filter or group by the computed value, a runtime field is generally more appropriate.

### 13.4. When to materialize a field

If a derived field is frequently used for filtering, sorting, or aggregating across large document volumes, consider:

- Computing it in the application before indexing.
- Using an ingest pipeline.
- Creating an indexed field with doc values.
- Backfilling existing data via reindex/update-by-query as appropriate.

Ingest and storage costs increase, but queries avoid recomputing the formula on every document.

## 14. Performance and Operational Limits

### 14.1. Cost scales with documents requiring computation

Runtime scripts do not run once per request and cache like a pre-indexed value. When a query, sort, or aggregation requires the runtime field across many documents, the script may execute many times.

Impact depends on:

- Number of documents entering the query phase.
- Number of documents requiring sorting or aggregation.
- Script complexity.
- Data source: doc values versus `_source`.
- Number of runtime fields in the request.
- Number of shards and request fan-out.

### 14.2. Filter with indexed fields first

Keep selective filters like `tenant_id`, `status`, `timestamp`, and `category` as indexed fields. Use runtime fields only for calculations that cannot be directly expressed with existing fields.

For example, filter by tenant and time range before computing `line_total`. Never replace all basic conditions with runtime scripts when indexed fields already fit.

### 14.3. Script compilation cache

Elasticsearch compiles Painless scripts and caches eligible scripts. If `source` changes continuously due to embedding values into the string, script variants proliferate and compilation overhead increases.

Keep script sources stable, pass variables via `params`, and monitor script compilation/cache metrics.

### 14.4. Expensive queries

Runtime fields lack their own index for direct lookups like indexed fields. Elasticsearch classifies queries on runtime fields as expensive operations. If the cluster sets `search.allow_expensive_queries=false`, runtime field queries may be rejected.

Verify cluster settings and test requests in a matching environment. Never enable expensive queries in production just to make a runtime query pass without assessing load and authorization.

### 14.5. Enforcing request limits

- Bound time ranges and data windows permitted by endpoints.
- Limit `size`, bucket counts, and concurrency levels.
- Prohibit clients from submitting arbitrary script sources.
- Apply application-level timeouts and cancellation.
- Monitor P50/P95/P99, CPU, heap, search thread pools, timeouts, and shard failures.
- Benchmark on snapshots and workloads close to production.

## 15. Testing and Debugging Painless Scripts

### 15.1. Step-by-step verification

When a runtime field fails:

1. Confirm the index contains the expected source fields.
2. Check mappings and types of source fields.
3. Use `size()` to check for value presence.
4. Ensure `emit` outputs the right type.
5. Inspect script `source` and `params`.
6. Test on a small subset of documents.
7. Only then add complex queries, sorting, or aggregations.

### 15.2. Error from using return instead of emit

The runtime field context requires `emit` to output values. The following is incorrect:

~~~painless
return doc['quantity'].value * doc['unit_price'].value;
~~~

Fix it to:

~~~painless
if (doc['quantity'].size() != 0 && doc['unit_price'].size() != 0) {
    emit(doc['quantity'].value * doc['unit_price'].value);
}
~~~

`return` may appear in other Painless contexts, or by itself to exit early, but never use it to return a runtime field's value.

### 15.3. Errors from missing fields or type mismatches

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `all shards failed` | Script failed on a document or type mismatch | Inspect `root_cause` and test simpler scripts incrementally |
| `No field found for [x]` | Field does not exist in index/shard mapping | Check mapping, use `containsKey` if needed |
| `A document doesn't have a value` | Document missing a value | Check `size` before reading `value` |
| `Cannot cast ... to void` | Script used `return` instead of `emit` | Call `emit` with the right type |
| Runtime field absent from `_source` | Runtime fields are not written into source | Retrieve via `fields` |
| Query rejected as expensive | `search.allow_expensive_queries=false` | Evaluate indexed fields or cluster policy |
| Unexpected results | Runtime field shadowed a mapped field of the same name or wrong default | Rename field and verify logic |

### 15.4. Inspecting detailed errors

Do not stop at reading `"all shards failed"`. Inspect `error.root_cause`, `phase`, and `reason` to distinguish compile errors, runtime exceptions, mapping conflicts, and expensive query rejections.

Elastic documentation covers debugging runtime field exceptions and `return`/`emit` mistake examples in the references at the end of this lesson.

## 16. Java and Spring Boot Integration

### 16.1. Building request bodies with Map and Jackson

Java 17 example using `HttpClient` and Jackson. This keeps the JSON DSL clear and avoids manual string concatenation:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;

public class RuntimeOrderSearchClient {
    private final HttpClient httpClient;
    private final ObjectMapper objectMapper;
    private final String elasticsearchUrl;
    private final String apiKey;

    public RuntimeOrderSearchClient(
            ObjectMapper objectMapper,
            String elasticsearchUrl,
            String apiKey
    ) {
        this.httpClient = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();
        this.objectMapper = objectMapper;
        this.elasticsearchUrl = elasticsearchUrl;
        this.apiKey = apiKey;
    }

    public String findLargePaidOrders(
            String tenantId,
            double minimumTotal
    ) throws Exception {
        Map<String, Object> lineTotal = Map.of(
            "type", "double",
            "script", Map.of(
                "source",
                "if (doc['quantity'].size() != 0 && doc['unit_price'].size() != 0) { emit(doc['quantity'].value * doc['unit_price'].value); }"
            )
        );

        Map<String, Object> body = Map.of(
            "size", 20,
            "runtime_mappings", Map.of(
                "line_total", lineTotal
            ),
            "query", Map.of(
                "bool", Map.of(
                    "filter", java.util.List.of(
                        Map.of("term", Map.of("tenant_id", tenantId)),
                        Map.of("term", Map.of("status", "paid")),
                        Map.of("range", Map.of(
                            "line_total",
                            Map.of("gte", minimumTotal)
                        ))
                    )
                )
            ),
            "sort", java.util.List.of(
                Map.of("line_total", Map.of("order", "desc"))
            ),
            "fields", java.util.List.of("line_total"),
            "_source", java.util.List.of(
                "order_id",
                "quantity",
                "unit_price",
                "status"
            )
        );

        String json = objectMapper.writeValueAsString(body);
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                elasticsearchUrl + "/orders-runtime-lab/_search"
            ))
            .timeout(Duration.ofSeconds(3))
            .header("Authorization", "ApiKey " + apiKey)
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8
            ))
            .build();

        HttpResponse<String> response = httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IllegalStateException(
                "Runtime search failed: HTTP " + response.statusCode()
            );
        }

        return response.body();
    }
}
~~~

In Spring Boot, register `HttpClient` and Elasticsearch clients as shared beans instead of creating new connections per request. Store URLs and credentials in secure configuration / a secret manager; never hard-code API keys in source code.

### 16.2. Using the Elasticsearch Java API Client

The Elasticsearch Java API Client provides typed models for search requests and runtime mappings. Builder names and `RuntimeField` representations can vary across client versions. When using the typed client:

1. Check the `elasticsearch-java` version in the dependency tree.
2. Use `SearchRequest.Builder`/`runtimeMappings` matching your exact version's API.
3. Verify `script.source` and `params` serialize to the expected JSON.
4. Read runtime values from `response.fields`.
5. Never assume runtime fields exist in `hit.source`.

If the DSL changes frequently, you can serialize a request body with Jackson and send it through the application's configured transport. Avoid instantiating a new HTTP client per call or per request.

### 16.3. Spring Data Elasticsearch

Spring Data Elasticsearch provides `ElasticsearchOperations` and `NativeQuery` for complex Query DSL. For request-level `runtime_mappings`, verify whether your Spring Data version's builder API fully supports runtime fields and `params`. If not, send raw search requests via the configured Java API Client/REST client and map responses to DTOs.

Avoid scattering script logic across multiple repository methods. Separate:
- Runtime field definition builders.
- Authorized query filter builders.
- Search execution clients.
- Mappers reading `fields` and aggregation responses.
- Metrics/logging free of sensitive data.

### 16.4. Reading runtime values from responses

Runtime values are returned under `fields`. Example parsing with Jackson:

~~~java
JsonNode root = objectMapper.readTree(responseBody);
JsonNode hits = root.path("hits").path("hits");

for (JsonNode hit : hits) {
    String orderId = hit.path("_source")
        .path("order_id")
        .asText();

    JsonNode totals = hit.path("fields").path("line_total");
    if (!totals.isMissingNode() && !totals.isEmpty()) {
        double lineTotal = totals.get(0).asDouble();
        // Map orderId and lineTotal into DTO.
    }
}
~~~

Verify the field exists and is non-empty before calling `get(0)`. Documents missing source fields may not have runtime values.

## 17. Security and Reliability

Painless executes inside Elasticsearch's sandbox, but that does not make every input script safe or cheap.

- Only the backend defines reviewed script sources.
- Clients pass only allowlisted `params`.
- Do not let clients pick arbitrary field names if those fields could exceed business scope.
- Enforce tenant authorization in queries using the authenticated security context.
- Do not allow runtime fields to override security-relevant mapped fields.
- Do not pass secrets, tokens, or personal data in script `params` unnecessarily.
- Bound query ranges, `size`, aggregation buckets, and concurrency.
- Treat timeouts, shard failures, and script exceptions as request errors; do not silently turn errors into empty results without observability.
- Log script ID/version and request type; avoid logging raw sensitive data.

Runtime fields do not replace document-level security or authorization. A script can compute derived values from document data a user is unauthorized to view; queries must restrict the document set from the start.

## 18. Common Pitfalls and Fixes

| Pitfall | Consequence | Fix |
|---|---|---|
| Declaring `runtime_mappings` at wrong level | Invalid search request | Place at top-level alongside `query`/`aggs` |
| Omitting `type` | Cannot determine output value type | Declare `type` explicitly |
| Using `return` instead of `emit` | Script compile/runtime error | Use `emit(value)` |
| Reading `.value` when field is missing | Document causes request failure | Check `containsKey` and `size` |
| Treating zero as missing | Drops valid values | Distinguish `size()` and `value` |
| Emitting `null` | Runtime field exception | Skip `emit` or apply business default |
| Emitting wrong `type` | Type conversion error | Align `type` with emitted script value |
| Using `text` field via doc values | No doc values or requires `fielddata` | Use `keyword` multi-field or controlled `_source` |
| Concatenating params into `source` | Many script sources and high compilation | Use `script.params` |
| Using runtime fields for all filters | Slow queries on large sets | Prefer indexed fields for filtering |
| Expecting runtime field in `_source` | Application fails to read value | Request via `fields` |
| Using `script_fields` for aggregations | Cannot group/filter like a runtime field | Switch to `runtime_mappings` |
| Unnoticed field name collision | Runtime value shadows mapped value | Use a distinct name or verify intentional override |
| Aggregating over too broad a set | Increased CPU/latency | Filter indexed fields and bound buckets |
| Runtime query blocked | Request rejected when expensive queries disabled | Use indexed field or adjust design per policy |
| Client sending arbitrary scripts | Security and resource risks | Backend manages scripts, client sends only `params` |

## 19. Design Workflow and Materialization Decisions

When a new computed field is needed, follow this process:

1. **Business specification:** define formula, units, null/missing semantics, and boundary values.
2. **Inspect mapping:** verify types, doc values, and cross-index differences.
3. **Create `runtime_mappings`:** use a distinct field name, explicit `type`, and stable script source.
4. **Test the script:** test complete fields, missing fields, zero, `null`, and extreme values.
5. **Test query usage:** verify `fields`, queries, sorting, and aggregations for the actual use case.
6. **Measure performance:** use a representative data snapshot, filters, concurrency, and workload.
7. **Assess frequency:** determine whether the field is used across many endpoints.
8. **Decide:** keep request-level, promote to mapping-level runtime, or materialize as an indexed field.
9. **Monitor:** track latency, errors, timeouts, script compilations, and data changes.

### 19.1. When should you materialize?

Consider an indexed field if:
- The runtime field is used in most requests.
- Queries require high-selectivity filtering on the derived value.
- Aggregations frequently scan millions of documents.
- Latency SLOs are strict.
- The formula is stable and computable at ingest.
- Storage/indexing costs and backfill workflows are acceptable.

Keep a runtime field if:
- It is only used in infrequent reports.
- You are exploring or experimenting with schemas.
- The formula varies per request.
- The document set is small or tightly pre-filtered.
- You need to avoid reindexing during validation.

### 19.2. Migrating from runtime to indexed fields

Once the formula is finalized:
1. Add the field to the mapping/index template.
2. Compute the field in the application or an ingest pipeline.
3. Backfill historical documents via planned reindex or update-by-query.
4. Compare indexed values against the runtime field on a sample.
5. Switch queries over to the indexed field.
6. Monitor latency and consistency post-rollout.

Keep the runtime formula as a comparison oracle during migration if helpful, then remove it once data is verified.

## 20. Hands-On Exercises

### Exercise 1 — Computing `line_total`

On `orders-runtime-lab`, declare `line_total = quantity × unit_price`. Return `line_total` via `fields` and test documents missing `quantity`.

### Exercise 2 — Distinguishing missing and zero

Add a document with `quantity` equal to `0`, a document without `quantity`, and a document with positive `quantity`. Write a script that emits only when fields are present, then record the outcome for each case.

### Exercise 3 — Passing `params`

Create a `gross_total` runtime field taking `tax_rate` from `params`. Run two requests with different `tax_rate` values while keeping the script source unchanged.

### Exercise 4 — Querying on a runtime field

Use a `range` query to filter `line_total` >= 1,000,000. Combine with `tenant_id`, `status`, and `created_at` as indexed filters.

### Exercise 5 — Aggregating on a runtime field

Compute `stats` on `line_total` and a `terms` aggregation on a runtime `keyword` field. Measure latency as document count scales from 1,000 to 100,000.

### Exercise 6 — Sorting by a runtime field

Sort orders descending by `line_total`. Compare latency against a pre-indexed `total_amount` field.

### Exercise 7 — Doc values and `_source`

Create a runtime `keyword` field from `title.keyword`, then create another reading from `_source`. Compare script complexity and latency.

### Exercise 8 — Multi-index mappings

Create two indices with differing schemas: one has `quantity`, the other lacks the field. Use an alias and `doc.containsKey` to prevent errors during queries.

### Exercise 9 — Materialization decision

Measure the same workload using runtime `line_total` versus indexed `total_amount`. Compare indexing cost, index size, CPU, P95/P99, and operational complexity. Write a justified decision on whether to keep runtime or materialize.

## 21. Key Concepts to Remember

- `runtime_mappings` declares a runtime field for a single search request; the definition is not saved into the index mapping.
- Field definitions specify `type` and `script`; Painless runtime fields must call `emit` to output values.
- Runtime fields can be used in queries, sorting, aggregations, and `fields` responses.
- Runtime values do not appear in `_source`; retrieve them via `fields`.
- `doc.containsKey` checks whether the field is in the mapping context; `size()` checks whether the current document has a value.
- Never emit `null`; `type` must match emitted values.
- Use `params` instead of concatenating values into script sources to keep scripts stable and reduce compilation overhead.
- Prefer doc values; read `_source` only when raw structure is genuinely needed and cost has been measured.
- Request runtime fields can shadow mapped fields of the same name within that request.
- Runtime fields save index storage and avoid reindexing, but increase query-time cost.
- Filter using indexed fields first; avoid runtime scripts over broad document sets when candidates can be narrowed.
- `script_fields` only returns values on hits; runtime fields can participate in queries/sorting/aggregations.
- If a runtime field is used frequently and requires low latency, consider computing at ingest/index time.
- Protect script sources, `params`, tenant filters, and sensitive data on the backend.

`runtime_mappings` adds a flexible computation layer directly inside the Search API. Use it to experiment and address scoped requirements, then measure performance and transition to indexed fields once formulas become a regular part of your workload.

## 22. References

- [Define runtime fields in a search request](https://www.elastic.co/docs/manage-data/data-store/mapping/define-runtime-fields-in-search-request)
- [Runtime fields](https://www.elastic.co/docs/manage-data/data-store/mapping/runtime-fields)
- [Map a runtime field](https://www.elastic.co/docs/manage-data/data-store/mapping/map-runtime-field)
- [Use Painless scripts in runtime fields](https://www.elastic.co/docs/reference/scripting-languages/painless/use-painless-scripts-in-runtime-fields)
- [Painless runtime fields context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-runtime-fields-context)
- [Debug runtime field exceptions](https://www.elastic.co/docs/explore-analyze/scripting/painless-runtime-field-exceptions)
- [Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search)
