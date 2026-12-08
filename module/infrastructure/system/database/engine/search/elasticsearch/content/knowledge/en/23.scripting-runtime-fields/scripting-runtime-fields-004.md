# Runtime Fields and Differences from Indexed Fields in Elasticsearch

A sales system stores `revenue` and `cost` for each order. A report needs to find orders with profit above 100,000 VND, sort by profit, and compute the average profit per category. We can compute `profit = revenue - cost` in the application before indexing, or declare a **runtime field** so Elasticsearch computes the value at query time.

A runtime field lets you add a derived field without reindexing all existing data. It can participate in queries, sorting, and aggregations like a regular field. In return, values are computed when running the query, which can consume more CPU and add latency compared to indexed fields.

This lesson belongs to the **Scripting and Computed Fields** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, and document analysis—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search—alongside shard administration, query optimization, security, backup, and Java/Spring Data Elasticsearch integration. This content focuses on the nature of runtime fields, defining them with Painless, using them in the Search API, and choosing between query-time computation and pre-storing values at ingest.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what a runtime field is and how it generates values at query time.
2. Distinguish runtime fields from indexed fields.
3. Differentiate between runtime fields in mappings and `runtime_mappings` in a request.
4. Write Painless scripts using `doc`, `params`, and `emit`.
5. Handle missing fields, `null` values, and multi-valued fields.
6. Use runtime fields in queries, sorting, aggregations, and response `fields`.
7. Distinguish runtime fields from `script_fields`.
8. Evaluate CPU cost, latency, and query impact.
9. Identify when to materialize values at ingest time.
10. Integrate runtime fields into the Java API Client or Spring Data Elasticsearch.

## 2. How Do Indexed Fields Work?

When a document is indexed, Elasticsearch analyzes and stores values according to the mapping. Depending on the field type, data may be placed into an inverted index, doc values, or other appropriate data structures.

Example:

```http
PUT /sales_indexed_demo
{
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "revenue": {
        "type": "double"
      },
      "cost": {
        "type": "double"
      },
      "profit": {
        "type": "double"
      }
    }
  }
}
```

The application calculates `profit` before sending the document:

```json
{
  "order_id": "o-100",
  "category": "headphones",
  "revenue": 500000,
  "cost": 320000,
  "profit": 180000
}
```

`profit` already has a value at index time. Elasticsearch can use the index/doc-value structures defined by the mapping to filter, sort, and aggregate this value without recomputing the subtraction on every request.

Advantages:

- Queries and aggregations are generally more efficient on properly indexed fields.
- Values are computed once at ingest time.
- Easy to reuse across many queries and dashboards.

Costs:

- The application or ingest pipeline must compute the value accurately.
- If the formula changes, old documents may need to be updated/reindexed to recompute.
- Consumes storage space for the derived field.

## 3. What Is a Runtime Field?

A runtime field is a field whose value is computed when Elasticsearch needs to use it while processing a request. Instead of pre-storing derived values in documents, we declare a data type and a Painless script that produces values via `emit(...)`.

Example of a `profit` runtime field:

```json
"profit": {
  "type": "double",
  "script": {
    "source": "if (doc['revenue'].size() != 0 && doc['cost'].size() != 0) { emit(doc['revenue'].value - doc['cost'].value); }"
  }
}
```

The script reads `revenue` and `cost`, calculates the difference, and emits a `double` value. If either field has no value, the script does not call `emit`, so the document has no runtime `profit` value.

Characteristics:

- Does not store runtime values in `_source`.
- Does not require reindexing documents just to add a computed field.
- Can be used in queries, sorting, aggregations, and retrieved in results.
- Values are computed on demand, so cost depends on document count and how often the field is evaluated.
- Runtime fields do not have their own inverted index like indexed fields.

Runtime fields fit flexible calculation logic, infrequently used derived fields, or testing a formula before deciding to materialize it.

## 4. How Do Runtime Fields Differ from Indexed Fields?

| Criterion | Indexed Field | Runtime Field |
|---|---|---|
| Value generation time | Typically at ingest/index time | When needed by a query |
| Derived value stored in document | Can be stored | Runtime value is not stored in `_source` |
| Inverted index / doc values | Present per mapping and field config | No separate inverted index built for runtime values |
| Query/filter | Leverages appropriate index structures | May need to execute script across evaluated documents |
| Aggregation | Generally more efficient with indexed fields | Can consume CPU when computing many values |
| Sort | Uses indexed field / doc-value structures | Must compute values when sorting |
| Formula changes | May require updating/reindexing data | Can update script in mapping or request |
| Storage | Consumes extra space for stored values | No separate storage for runtime values |
| Flexibility | Lower once data is indexed | High; can be declared per request |

Key point: runtime fields can still be used like fields in Query DSL, but usability does not imply identical performance to indexed fields.

### 4.1. A runtime field is not a lazily indexed field

Runtime fields do not build an inverted index for computed values. When a query uses the field, Elasticsearch must run the script to generate values during execution. Thus, a range query on a runtime field can be costlier than a range query on an indexed numeric field.

### 4.2. Indexed fields are not always fast in absolute terms

Performance also depends on mappings, doc values, cardinality, document counts, shards, caches, and query shapes. However, if a metric is used continuously in filters/sorts/aggregations over large datasets, pre-storing the value is usually easier to optimize.

## 5. Two Ways to Declare a Runtime Field

Elasticsearch supports declaring runtime fields in two primary scopes.

### 5.1. Runtime fields in the mapping

A runtime field is declared in the `runtime` section of a mapping:

```http
PUT /sales_runtime_demo
{
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "revenue": {
        "type": "double"
      },
      "cost": {
        "type": "double"
      },
      "quantity": {
        "type": "integer"
      },
      "order_date": {
        "type": "date"
      }
    },
    "runtime": {
      "profit": {
        "type": "double",
        "script": {
          "source": "if (doc['revenue'].size() != 0 && doc['cost'].size() != 0) { emit(doc['revenue'].value - doc['cost'].value); }"
        }
      }
    }
  }
}
```

The `profit` runtime field is active in the index mapping. Requests against the index can use it without resending the script.

### 5.2. Runtime fields in a Search request

If you only want to test a formula or need the field for a single request, use `runtime_mappings`:

```http
GET /sales_runtime_demo/_search
{
  "size": 0,
  "runtime_mappings": {
    "margin_percent": {
      "type": "double",
      "script": {
        "source": "if (doc['revenue'].size() != 0 && doc['cost'].size() != 0 && doc['revenue'].value != 0) { emit(100.0 * (doc['revenue'].value - doc['cost'].value) / doc['revenue'].value); }"
      }
    }
  },
  "aggs": {
    "average_margin": {
      "avg": {
        "field": "margin_percent"
      }
    }
  }
}
```

`runtime_mappings` creates the field within the scope of the request. The index mapping is unchanged, and subsequent requests must redeclare it if they want to use this field.

### 5.3. Which scope should you choose?

| Scenario | Declaration Method |
|---|---|
| Derived field shared across many applications/queries | Runtime field in mapping |
| Testing a formula or one-off report | `runtime_mappings` |
| A specific group of application requests using custom logic | `runtime_mappings` |
| Stable, frequently used logic | Consider indexed field or mapping runtime field based on load |

Do not update the mapping just to try a short-lived calculation. Conversely, avoid repeating the same script across dozens of requests if the field is a stable part of the data model.

## 6. Painless in Runtime Fields

Runtime fields use Painless scripts. Scripts typically read fields from `doc`, compute a result, and call `emit` to output the value.

### 6.1. doc and doc values

`doc['field']` accesses field values via doc values when the field supports doc values. Numeric and `keyword` fields usually have doc values by default; standard `text` fields do not.

Example:

```painless
if (doc['revenue'].size() != 0) {
    emit(doc['revenue'].value);
}
```

- `doc['revenue'].size()` checks whether the field has a value.
- `doc['revenue'].value` reads a value.
- `emit(...)` emits the value according to the declared runtime field type.

### 6.2. Checking for missing fields

Do not read `.value` before verifying the field has a value. For documents missing the field, `.size()` equals `0`.

```painless
if (doc['revenue'].size() != 0 && doc['cost'].size() != 0) {
    emit(doc['revenue'].value - doc['cost'].value);
}
```

If the script does not call `emit`, the runtime field has no value for that document. This behavior differs from emitting `0`: missing and zero are two distinct states.

### 6.3. Using params

Do not concatenate input values directly into the script source. Passing varying values via `params` keeps the script stable and helps utilize the script compilation cache.

Example runtime field with a threshold:

```http
GET /sales_runtime_demo/_search
{
  "runtime_mappings": {
    "profit_band": {
      "type": "keyword",
      "script": {
        "source": "if (doc['revenue'].size() == 0 || doc['cost'].size() == 0) return; double profit = doc['revenue'].value - doc['cost'].value; if (profit >= params.minimum_profit) { emit('high'); } else { emit('standard'); }",
        "params": {
          "minimum_profit": 100000
        }
      }
    }
  },
  "size": 0,
  "aggs": {
    "by_profit_band": {
      "terms": {
        "field": "profit_band"
      }
    }
  }
}
```

The `minimum_profit` parameter can vary without generating a new script source per threshold. Verify Painless syntax on your running cluster version if extending the script with further logic.

### 6.4. Emitting one or multiple values

A runtime field can emit multiple values for a single document if the field type and semantics allow it. For example, a document can produce multiple derived keyword tags.

```painless
if (doc['category'].size() != 0) {
    emit(doc['category'].value);
}
if (doc['brand'].size() != 0) {
    emit(doc['brand'].value);
}
```

With multi-valued fields, clearly decide whether to emit each value or only a representative value. Do not assume `.value` represents the entire list.

## 7. Building Hands-On Data

The `sales_runtime_demo` index already has the `profit` runtime mapping. Let's add several orders to test queries, aggregations, and sorting.

```http
PUT /sales_runtime_demo/_doc/o-001
{
  "order_id": "o-001",
  "category": "headphones",
  "revenue": 500000,
  "cost": 320000,
  "quantity": 2,
  "order_date": "2026-11-01"
}

PUT /sales_runtime_demo/_doc/o-002
{
  "order_id": "o-002",
  "category": "headphones",
  "revenue": 300000,
  "cost": 180000,
  "quantity": 1,
  "order_date": "2026-11-02"
}

PUT /sales_runtime_demo/_doc/o-003
{
  "order_id": "o-003",
  "category": "earbuds",
  "revenue": 150000,
  "cost": 90000,
  "quantity": 3,
  "order_date": "2026-11-03"
}

PUT /sales_runtime_demo/_doc/o-004
{
  "order_id": "o-004",
  "category": "speakers",
  "revenue": 900000,
  "cost": 650000,
  "quantity": 1,
  "order_date": "2026-11-04"
}

PUT /sales_runtime_demo/_doc/o-005
{
  "order_id": "o-005",
  "category": "accessories",
  "revenue": 80000,
  "cost": 95000,
  "quantity": 5,
  "order_date": "2026-11-05"
}

PUT /sales_runtime_demo/_doc/o-006
{
  "order_id": "o-006",
  "category": "accessories",
  "revenue": 200000,
  "quantity": 4,
  "order_date": "2026-11-06"
}

POST /sales_runtime_demo/_refresh
```

Document `o-006` lacks `cost`; the runtime field `profit` will not emit a value for it. Document `o-005` has negative profit, helping test both negative values and filter conditions.

Calculated `profit` values:

| Order | Revenue | Cost | Profit |
|---|---:|---:|---:|
| o-001 | 500.000 | 320.000 | 180.000 |
| o-002 | 300.000 | 180.000 | 120.000 |
| o-003 | 150.000 | 90.000 | 60.000 |
| o-004 | 900.000 | 650.000 | 250.000 |
| o-005 | 80.000 | 95.000 | -15.000 |
| o-006 | 200.000 | missing | Not emitted |

## 8. Using Runtime Fields in Queries

Runtime fields can be referenced by queries compatible with their declared data type.

### 8.1. Range query on profit

```http
GET /sales_runtime_demo/_search
{
  "query": {
    "range": {
      "profit": {
        "gte": 100000
      }
    }
  },
  "fields": [
    "order_id",
    "profit"
  ],
  "_source": [
    "order_id",
    "revenue",
    "cost"
  ]
}
```

The query finds orders with `profit` of at least 100,000. In the lab dataset, `o-001`, `o-002`, and `o-004` satisfy the condition.

The runtime field `profit` is computed during query execution. There is no need to add `profit` to the document's `_source`.

### 8.2. Querying on a runtime keyword

You can create a runtime field that buckets revenue:

```http
GET /sales_runtime_demo/_search
{
  "runtime_mappings": {
    "revenue_band": {
      "type": "keyword",
      "script": {
        "source": "if (doc['revenue'].size() == 0) return; if (doc['revenue'].value >= 500000) { emit('high'); } else { emit('normal'); }"
      }
    }
  },
  "query": {
    "term": {
      "revenue_band": "high"
    }
  },
  "_source": [
    "order_id",
    "revenue"
  ]
}
```

Runtime fields are not just for numbers. You can declare `keyword`, `date`, `boolean`, or any runtime type supported by Elasticsearch, provided the script emits values of the matching type.

## 9. Using Runtime Fields in Aggregations

Runtime fields can serve as inputs for metric and bucket aggregations.

### 9.1. Calculating average profit

```http
GET /sales_runtime_demo/_search
{
  "size": 0,
  "aggs": {
    "average_profit": {
      "avg": {
        "field": "profit"
      }
    },
    "by_category": {
      "terms": {
        "field": "category"
      },
      "aggs": {
        "average_profit": {
          "avg": {
            "field": "profit"
          }
        }
      }
    }
  }
}
```

Elasticsearch computes runtime `profit` for the required documents and feeds those values into `avg`. Document `o-006` does not emit `profit`, so it does not contribute to the average metric.

### 9.2. Terms aggregation on a runtime field

```http
GET /sales_runtime_demo/_search
{
  "size": 0,
  "runtime_mappings": {
    "profit_band": {
      "type": "keyword",
      "script": {
        "source": "if (doc['revenue'].size() == 0 || doc['cost'].size() == 0) return; double value = doc['revenue'].value - doc['cost'].value; if (value >= 100000) { emit('high'); } else if (value >= 0) { emit('positive'); } else { emit('negative'); }"
      }
    }
  },
  "aggs": {
    "orders_by_profit_band": {
      "terms": {
        "field": "profit_band"
      }
    }
  }
}
```

The `profit_band` runtime keyword creates `high`, `positive`, or `negative` buckets. This lets you test grouping schemes without creating a new field in every document.

### 9.3. Distinguishing doc_count from runtime values

A bucket's `doc_count` counts the number of documents placed in that bucket. It is not the sum of profits or the number of times the script called `emit`. With multi-valued runtime fields, a single document can emit multiple terms and affect how it is counted across buckets; design the schema and interpret counts accordingly.

## 10. Using Runtime Fields for Sorting and Retrieving Values

### 10.1. Sorting by profit

```http
GET /sales_runtime_demo/_search
{
  "size": 10,
  "sort": [
    {
      "profit": {
        "order": "desc",
        "missing": "_last"
      }
    }
  ],
  "_source": [
    "order_id",
    "revenue",
    "cost"
  ],
  "fields": [
    "profit"
  ]
}
```

Documents are sorted by `profit` computed at query time. `missing: _last` places documents without a runtime `profit` at the end.

Sorting by a runtime field may require computing the value for the set of documents being sorted. If queries frequently sort across millions of documents, consider pre-storing the `profit` field.

### 10.2. Retrieving runtime fields in the response

Runtime fields can be requested via `fields`:

```http
GET /sales_runtime_demo/_search
{
  "size": 3,
  "fields": [
    "profit"
  ],
  "_source": [
    "order_id",
    "category"
  ]
}
```

Values in `fields` are typically returned as arrays, even for single-valued fields. Runtime fields do not appear as stored properties in `_source`.

## 11. Runtime Fields in Mappings vs. Request runtime_mappings

The two declaration approaches have different usage semantics:

| Criterion | Mapping `runtime` | Request `runtime_mappings` |
|---|---|---|
| Scope | Index mapping | A single Search request |
| Reuse | Requests against the index | Only the declaring request |
| Modification | Update mapping `runtime` | Change request payload |
| Purpose | Shared derived field | Experimentation or query-specific logic |
| Reindex | Usually not needed just to add a runtime field | Not needed |

### 11.1. Updating a runtime field in the mapping

Runtime fields can be added or updated in a mapping via the mapping API:

```http
PUT /sales_runtime_demo/_mapping
{
  "runtime": {
    "revenue_per_item": {
      "type": "double",
      "script": {
        "source": "if (doc['revenue'].size() != 0 && doc['quantity'].size() != 0 && doc['quantity'].value != 0) { emit(doc['revenue'].value / doc['quantity'].value); }"
      }
    }
  }
}
```

The `revenue_per_item` field is added to the mapping. Existing documents can immediately use this runtime field because values are computed from existing fields; no reindexing is needed solely to produce derived values.

### 11.2. Inspecting the mapping

```http
GET /sales_runtime_demo/_mapping
```

Verify that the runtime field appears under `runtime`, not inside `properties`.

## 12. How Do Runtime Fields Differ from script_fields?

Both mechanisms can use scripts to produce values, but their purposes differ:

| Criterion | Runtime Field | `script_fields` |
|---|---|---|
| Objective | Add a virtual field to the search model | Compute extra values for each returned hit |
| Query/filter | Usable | Not usable as a regular query field |
| Aggregation | Usable | Not usable directly as an aggregation input field |
| Sort | Usable | Not usable as a runtime field for sorting |
| Response | Via `fields` | Via `fields` of the hit |
| Scope | Mapping or request | Search request |

Example of `script_fields`:

```http
GET /sales_runtime_demo/_search
{
  "size": 5,
  "script_fields": {
    "profit_preview": {
      "script": {
          "source": "doc['revenue'].size() != 0 && doc['cost'].size() != 0 ? doc['revenue'].value - doc['cost'].value : null"
      }
    }
  }
}
```

`profit_preview` is merely an extra value in hit results. It cannot be used as a field for range filtering, terms grouping, or sorting like a runtime field.

Choose:

- **Runtime field** if the value must participate in search/aggregation logic.
- **`script_fields`** if you only need to compute a value for display on hits already found.

## 13. Use _source or Doc Values?

In Painless, `doc` accesses doc values when a field supports them. For numeric and `keyword` fields, doc values are usually an efficient way to read values.

Some fields, especially standard `text` fields, do not have doc values by default. If you need to process text content:

- Consider using a `keyword` multi-field if raw values are needed for sorting/aggregations.
- Consider an analyzer or ingest normalization if the logic is text normalization.
- Read `_source` in scripts only when necessary and after measuring cost.

Reading `_source` can be costlier because Elasticsearch has to load and decode source contents. Avoid using runtime scripts that scan large objects or arrays from source on high-traffic queries when fields can be properly modeled.

## 14. Performance and Limitations

Runtime fields provide flexibility, but shift part of the work to query time.

### 14.1. Runtime field queries can be slower

With indexed fields, inverted indices or doc values help Elasticsearch locate and sort efficiently. Runtime fields have no separate inverted index for computed values, so the script may need to execute across many documents in the evaluated set.

Cost is especially noticeable when:

- Querying a runtime field over most documents in an index.
- Runtime field aggregations create many buckets or compute metrics over large sets.
- Sorting by a runtime field over many results.
- A single request uses multiple runtime fields and scripts.
- High concurrency exists.

### 14.2. Narrow the document set first

Place conditions on indexed fields inside `bool.filter` to reduce the document set before the runtime script needs to run:

```http
GET /sales_runtime_demo/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "headphones"
          }
        },
        {
          "range": {
            "order_date": {
              "gte": "2026-11-01",
              "lt": "2026-12-01"
            }
          }
        },
        {
          "range": {
            "profit": {
              "gte": 100000
            }
          }
        }
      ]
    }
  }
}
```

The `category` and `order_date` conditions use indexed fields to restrict the document set. The `profit` condition evaluates the runtime field on the remaining documents. This is generally a better design than querying the runtime field across the entire index.

### 14.3. Script compilation cache

Elasticsearch compiles Painless scripts and caches compiled scripts. To benefit from the cache:

- Keep script sources stable.
- Pass varying values via `params`.
- Avoid generating distinct sources per request through dynamic string concatenation.
- Monitor compilation rates and script errors under heavy workloads.

### 14.4. Script constraints

Painless executes within controlled script contexts. Scripts may be restricted by API permissions, execution limits, and cluster configurations. Do not treat Painless as an unconstrained arbitrary code runtime.

Never accept arbitrary script sources from end users. Define scripts on the server side, control permissions and input parameters, and avoid placing untrusted data directly into source.

## 15. When Should You Use a Runtime Field?

Runtime fields are typically useful in scenarios such as:

- Testing a derived field before changing ingest pipelines.
- Adding a computed field to old indices without wanting to reindex yet.
- Infrequently run reports requiring flexible formulas.
- Simple-logic fields used only on small, pre-filtered document sets.
- Needing temporary per-request fields.
- Input data already exists, but the derived metric has not been materialized yet.

Examples:

| Need | Suitable Option |
|---|---|
| Test computing profit from revenue and cost | Runtime field |
| Daily dashboard computing profit over hundreds of millions of orders | Indexed/materialized `profit` |
| Ad-hoc query needing grouping by computed label | `runtime_mappings` |
| Displaying a secondary calculation for top 10 hits only | `script_fields` |
| Queries frequently filtering/sorting by derived value | Consider indexed field |

There is no fixed document count threshold for deciding. Query frequency, selectivity, shard count, script complexity, latency SLAs, and cluster resources all matter.

## 16. When Should You Materialize Fields at Ingest?

If a formula is stable and used frequently, computing values before indexing is usually more appropriate.

### 16.1. Computing in the application

The application can produce:

```json
{
  "order_id": "o-100",
  "revenue": 500000,
  "cost": 320000,
  "profit": 180000
}
```

Elasticsearch stores `profit` as a regular numeric field. Queries, sorting, and aggregations can leverage index/doc values.

### 16.2. Computing via an ingest pipeline

Example pipeline computing `profit` before a document is indexed:

```http
PUT /_ingest/pipeline/calculate-profit
{
  "processors": [
    {
      "script": {
        "lang": "painless",
        "source": "if (ctx.revenue != null && ctx.cost != null) { ctx.profit = ctx.revenue - ctx.cost; }"
      }
    }
  ]
}
```

Create an index with `profit` mapped as numeric, then send a document through the pipeline:

```http
PUT /sales_materialized_demo
{
  "mappings": {
    "properties": {
      "order_id": { "type": "keyword" },
      "revenue": { "type": "double" },
      "cost": { "type": "double" },
      "profit": { "type": "double" }
    }
  }
}

PUT /sales_materialized_demo/_doc/o-100?pipeline=calculate-profit
{
  "order_id": "o-100",
  "revenue": 500000,
  "cost": 320000
}
```

The pipeline computes `profit` once at ingest. If `revenue` or `cost` changes, `profit` must be updated via the corresponding pipeline or application logic.

### 16.3. Comparing computation timing

| Approach | Timing | Advantage | Cost |
|---|---|---|---|
| Runtime field | Query time | Flexible, no reindex needed to add computed field | CPU/latency on every use |
| Application | Before sending to index | Controlled, easy to unit test business rules | Must keep logic consistent across producers |
| Ingest pipeline | Ingest time | Centralized logic in Elasticsearch | Increases ingest cost; logic changes may require updating old data |

## 17. Java API Client and Spring Data Elasticsearch Integration

The Java API Client supports declaring runtime mappings in Search requests. Illustrative example:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.query_dsl.Query;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;

public class SalesSearchService {
    private final ElasticsearchClient client;

    public SalesSearchService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<SaleDocument> findProfitableOrders(
            double minimumProfit) throws IOException {
        Query query = Query.of(q -> q.range(r -> r
                .number(n -> n
                        .field("profit")
                        .gte(minimumProfit))));

        return client.search(s -> s
                .index("sales_runtime_demo")
                .size(20)
                .runtimeMappings("margin_percent", rm -> rm
                        .double_(d -> d.script(script -> script
                                .inline(i -> i.source(
                                        "if (doc['revenue'].size()!=0 && doc['cost'].size()!=0 && doc['revenue'].value!=0) { emit(100.0 * (doc['revenue'].value-doc['cost'].value)/doc['revenue'].value); }"
                                )))))
                .query(query),
                SaleDocument.class);
    }
}
```

This example demonstrates attaching a runtime mapping and querying a runtime field already declared in the index. Builders/types may vary by Java API Client version; compile against your project's actual dependency and inspect the generated JSON request.

With Spring Data Elasticsearch, you can use `NativeQuery`/`NativeQueryBuilder` or `ElasticsearchOperations` to construct native search requests depending on version. If the abstraction used does not fully support `runtime_mappings`, use the Java API Client directly for that query and map results to a DTO.

### 17.1. Separating DTOs from entities

A runtime field is a search-oriented field, not necessarily a persisted property of an entity. The result DTO may contain:

- `orderId`.
- `revenue` and `cost`.
- runtime `profit`.
- runtime `marginPercent`.

Do not write runtime fields back onto the entity and accidentally treat them as data stored in the index.

## 18. Runtime Field Testing Workflow

When a runtime field returns incorrect results or runs slowly, check in order:

1. Verify the mapping and data type of source fields.
2. Check whether documents contain the required source values.
3. Run the Painless script against a representative document.
4. Test missing, `null`, `zero`, and negative values.
5. Use `fields` to inspect runtime values on several hits.
6. Run the query, aggregation, and sort separately to isolate the failing step.
7. Compare results against an independent calculation in the application.
8. Benchmark with wide filters and narrow filters.
9. Compare against an indexed/materialized field if this is a frequent workload.

Specifically test edge cases:

- Missing `revenue` or `cost`.
- `revenue` equal to 0.
- `cost` greater than `revenue`.
- Multi-valued fields.
- Documents with older or inconsistent data.

## 19. Common Mistakes

**Mistake 1 — Assuming runtime fields are saved into `_source`.** Runtime fields are computed on demand and are not written into a document's source.

**Mistake 2 — Assuming runtime fields have their own inverted index.** Runtime fields do not build a separate inverted index for script-generated values.

**Mistake 3 — Using `.value` without checking `.size()`.** Documents missing fields can trigger errors or unexpected behavior.

**Mistake 4 — Treating missing as zero.** Skipping `emit` differs from `emit(0)`; the two states have different business meanings.

**Mistake 5 — Reading `text` fields via default doc values.** `text` fields typically lack doc values; consider a `keyword` multi-field or another modeling approach.

**Mistake 6 — Using `_source` for all calculations.** Reading source in scripts can be costlier than accessing doc values.

**Mistake 7 — Using `script_fields` to filter or aggregate.** `script_fields` only attach values to hits, not query fields.

**Mistake 8 — Using runtime fields for high-load dashboards without benchmarking.** Scripts may execute over many documents and increase CPU/latency.

**Mistake 9 — Generating different script sources per request.** Use `params` to reuse the script compilation cache.

**Mistake 10 — Adding a runtime field to the mapping while forgetting request scope.** Mapping fields are shared; `runtime_mappings` apply only to the declaring request.

**Mistake 11 — Changing formulas without reconciling historical data.** Runtime fields compute using the current script, whereas materialized indexed fields may still reflect old formulas.

**Mistake 12 — Using runtime fields to replace all derived fields.** For stable metrics used often in filters/sorts/aggregations, materializing at ingest is usually easier to optimize.

## 20. Self-Check Questions

1. What is a runtime field?
2. At what time does a runtime field compute its values?
3. Which data structures can indexed fields use?
4. Why don't runtime fields have their own inverted index?
5. What is the difference between `runtime` in a mapping and `runtime_mappings` in a request?
6. What does Painless use `emit` for?
7. What does `doc['field'].size()` check?
8. Why must missing fields be checked before reading `.value`?
9. Which queries can use a runtime field?
10. Can runtime fields be used in aggregations and sorting?
11. Which request parameter retrieves runtime fields in the response?
12. How do runtime fields differ from `script_fields`?
13. Why are doc values usually preferable to `_source` when scripts read numeric/keyword fields?
14. Can a runtime field emit multiple values for one document?
15. How do `params` improve script reusability?
16. Which workloads can make runtime fields slow?
17. How do you narrow the document set before running a runtime script?
18. When should a field be materialized at ingest time?
19. If an indexed field's formula changes, how must old data be handled?
20. What factors should be benchmarked before deploying a runtime field?

## 21. Key Takeaways

A runtime field is a field computed via Painless when Elasticsearch needs it during a query. It can be declared permanently in the `runtime` section of a mapping or temporarily in `runtime_mappings` of a Search request. Runtime fields can participate in queries, sorting, aggregations, and response `fields`, without storing values in `_source` or building a separate inverted index.

Indexed fields are generally better suited for frequent filtering, sorting, and aggregation workloads on large datasets. Runtime fields fit flexible logic, experimentation, or infrequently run queries. Check for missing values, prefer doc values, use `params` for dynamic values, filter data early, and benchmark. When a formula stabilizes and sees heavy usage, consider computing it in the application or an ingest pipeline to materialize the field.
