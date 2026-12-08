# Painless Language and Execution Contexts

## 1. What is Painless?

Painless is Elasticsearch's default scripting language, designed to execute calculations and data operations within Elasticsearch extension points. Its syntax closely resembles Java, runs on the JVM, and is compiled into bytecode before execution.

Painless is used for many tasks:

- Calculating custom relevance scores during search.
- Creating dynamic field values at query time using runtime fields.
- Returning additional computed values for each hit using script fields.
- Sorting documents using a custom formula.
- Checking conditions using a script query.
- Transforming documents in an ingest pipeline.
- Adding, modifying, or deleting fields via the Update API, Update By Query, and Reindex API.
- Computing metric or pipeline aggregations.
- Writing conditions and transforms for Watcher.

The most important concept when learning Painless is the **execution context**. The same syntax snippet may be valid in one context but invalid in another, because each context defines:

1. Which variables are provided, such as **doc**, **ctx**, **params**, **_score**, and **state**.
2. Which Java classes and methods are allowed to be called.
3. Which data the script is allowed to read or modify.
4. The result type the script must return, such as **boolean**, **double**, **String**, **void**, or values emitted by **emit()**.

For example, a runtime field script must call `emit(value)` to produce a field value; a score script must return a number; a script query must return a boolean; an ingest script modifies the document through `ctx`; an update script modifies `ctx._source`. You cannot take a script from one context and paste it directly into another without checking these rules.

This lesson belongs to the **Scripting and Computed Fields** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The content connects Painless syntax, data types, collections, doc values, `_source`, runtime fields, script fields, scoring, sorting, ingest, update, aggregations, security, performance, and Java/Spring Data Elasticsearch integration.

After this lesson, you will be able to:

1. Describe Painless, its sandbox, compilation, and API allowlist.
2. Read Java-like syntax, `def`, data types, `Map`/`List`, and loops.
3. Distinguish between `doc`, `params['_source']`, and `ctx._source`.
4. Identify the inputs, side effects, and return types of key contexts.
5. Write a runtime field using `emit()` and check for missing field data.
6. Use script fields, script queries, script scores, and script sorts for their intended purposes.
7. Transform documents using ingest pipelines and the Update API.
8. Write bucket scripts and understand the phases of scripted metrics.
9. Use `params` and stored scripts to reuse compiled code.
10. Control script types, script contexts, and expensive queries.
11. Diagnose compile/runtime errors and optimize script cost.
12. Integrate Painless with the Elasticsearch Java API Client and Spring Data Elasticsearch.

**Rule to remember:** the context determines variables, permissions, and return types. Before writing a script, identify where the script runs and read the corresponding context documentation.

## 2. Painless Model and Compilation

### 2.1. From source to bytecode

A Painless script is typically sent inside a JSON request or saved as a stored script. Elasticsearch parses the syntax, checks allowed APIs, compiles the source into bytecode, and executes it within the context of the calling operation.

~~~mermaid
flowchart TD
    A["Script source + params"] --> B["Select execution context"]
    B --> C["Parse and validate syntax"]
    C --> D["Check API allowlist"]
    D --> E["Compile to JVM bytecode"]
    E --> F["Script cache"]
    F --> G["Execute on document / bucket"]
    G --> H["Value, score, or side effect"]
~~~

Elasticsearch caches compiled scripts to avoid recompiling on every request. When the source remains unchanged, requests can reuse the compiled script. Varying input values should be passed via `params` instead of modifying the source.

### 2.2. How is Painless similar to Java?

Painless supports many familiar constructs:

- Typed variables such as `int`, `long`, `double`, `boolean`, and `String`.
- Arithmetic, logical, and comparison expressions.
- `if`, `else`, `for`, `while`, `return`.
- Arrays, `Map`, `List`, and several collection APIs.
- Functions and lambdas within supported scope.
- Java classes allowed by the context.

Example:

~~~java
long quantity = 3L;
double price = 125000.0;
double total = quantity * price;

if (total >= 300000.0) {
    return "bulk";
}

return "single";
~~~

This is Painless syntax used in a context with a return type compatible with `String`, such as a script field. The same code would not be suitable for a `long`-typed runtime field or a score context.

### 2.3. Painless is not all of Java

Painless uses familiar syntax, but it does not expose the entire JVM to scripts. Key differences include:

- Only classes, methods, and fields on the allowlist are permitted.
- Arbitrary reflection is not allowed.
- Arbitrary access to the filesystem, network, processes, or system resources is not allowed.
- Arbitrary execution threads cannot be created.
- Some Java APIs may not be available in one context even if another context supports them.
- Return types and provided variables depend on the context.

The goal is to enable controlled business logic inside Elasticsearch without turning scripts into arbitrary programs running on a node.

### 2.4. Context determines accessibility

Do not assume every variable exists in every script:

| Variable | Common Role | Typical Context |
|---|---|---|
| params | Read-only values passed by the request | Most contexts |
| doc | Field values of the current document via doc values | Search, sort, score, runtime, aggregation |
| params['_source'] | JSON document read as a Map/List | Script field, runtime field, and some search contexts |
| ctx | Mutable Map representing the document/context in some contexts | Ingest, update, update by query, reindex |
| ctx._source | Stored document content, mutable in update contexts | Update, update by query, reindex |
| _score | Current score of the document | Score, sort, and supporting contexts |
| state | Accumulated state of a shard | Scripted metric init/map/combine |
| states | Combine results from shards | Scripted metric reduce |
| emit() | Emits a runtime field value | Runtime field |

A script may only use the variables provided by its specific context. When encountering a `Variable is not defined` error, first check the context and the variable documentation for that context.

## 3. Syntax, Data Types, and Collections

### 3.1. Declaring variables

Types can be declared explicitly:

~~~java
int retryCount = 3;
long amountMinor = 1250000L;
double conversionRate = 0.125;
boolean active = true;
String category = "audio";
~~~

Explicit types improve readability and help catch type conversion errors early. Painless also supports `def` for variables whose type is determined at runtime:

~~~java
def value = params['threshold'];
def source = params['_source'];
~~~

`def` is convenient when working with `Map`/`List` or JSON data with non-fixed structure. However, overusing `def` can cause type errors to surface only when the script executes on real documents.

### 3.2. Type casting and division

Be careful with integer division. If both operands are integers, the fractional part can be truncated.

~~~java
long revenue = 1000L;
long orders = 3L;

double average = (double) revenue / orders;
return average;
~~~

In ratio, percentage, and average formulas, cast one operand to `double` before dividing.

For monetary amounts, store values in the smallest unit (such as dong or cents) as integer/`long` to avoid floating-point precision errors. Only convert to `double` when performing formulas that require decimals and clearly define the rounding rules.

### 3.3. Map and List

Painless supports shorthand syntax for accessing collections:

~~~java
def order = params['order'];
def status = order.status;
def firstItem = order.items[0];
~~~

This syntax is equivalent to accessing a `Map` key or a `List` index in the respective cases. You can use `map['key']` when the key contains dots, special characters, or when you want explicit notation.

In ingest/update contexts, `ctx` and `ctx._source` are `Map`/`List` structures representing JSON. Example:

~~~java
ctx._source.status = "processed";
ctx._source.audit = [
    "actor": params['actor'],
    "reason": params['reason']
];
~~~

Do not confuse the `_source` Map with doc values. `doc` accesses indexed/doc-values fields; `_source` preserves the original JSON structure.

### 3.4. Loops

Example of iterating over a `List`:

~~~java
long total = 0L;

for (value in params['amounts']) {
    total += (long) value;
}

return total;
~~~

Loops are useful for small logic over a bounded collection. Avoid iterating over very large arrays or creating nested loops per document in a search context.

### 3.5. Comparisons and equality

Painless supports familiar operators such as `+`, `-`, `*`, `/`, `%`, `&&`, `||`, `!`, `>`, `>=`, `<`, `<=`.

For objects, `==` typically checks content equality (`equals`) in supported cases. `===` checks identity/reference equality. For strings, use `==` to compare content:

~~~java
if (doc['status'].value == 'published') {
    return true;
}
return false;
~~~

Do not use reference comparison for two strings just because they have the same content.

### 3.6. Functions and expressions

Logic can be extracted into functions to reduce duplication within a script:

~~~java
double marginRate(double revenue, double cost) {
    if (revenue <= 0.0) {
        return 0.0;
    }

    return (revenue - cost) / revenue;
}

return marginRate(params.revenue, params.cost);
~~~

Functions in Painless are still subject to context restrictions. Functions only organize logic; they do not make a script run once instead of per document.

## 4. Reading Data: doc, _source, and ctx._source

This is the most critical aspect when moving scripts across contexts.

### 4.1. doc: reading fields via doc values

In search, sort, score, and many aggregation contexts, `doc` provides the field values of the current document:

~~~java
long price = doc['price_minor'].value;
~~~

Characteristics of `doc`:

- Read-only.
- Accesses fields via indexed data / doc values.
- Suitable for `keyword`, numeric, `date`, and fields with doc values.
- Not the raw JSON tree.
- For multi-valued fields, `.value` retrieves one value; `.get(index)` can retrieve a specific element.
- You must check whether a field has a value before reading `.value`.

Safe check:

~~~java
if (doc['price_minor'].size() == 0) {
    return 0L;
}

return doc['price_minor'].value;
~~~

Accessing a field that does not exist in the mapping or has no doc values can cause an error. For `text` fields, use a `keyword` subfield or appropriate data instead of assuming `doc['title']` can be read as a string.

### 4.2. _source: the original JSON structure

`_source` contains the JSON document sent at index time. In certain search contexts such as script fields/runtime fields, this content can be accessed via:

~~~java
def title = params['_source']['title'];
~~~

`_source` is useful when reading JSON structures or nested objects that doc values do not directly represent. However, reading `_source` is generally more expensive than accessing doc values.

Do not read the entire `_source` in a script if you only need a single numeric field that has doc values.

### 4.3. ctx._source: mutable document

In update contexts, `ctx._source` is a `Map`/`List` containing the mutable document:

~~~java
ctx._source.status = "archived";
ctx._source.archived_at = ctx._now;
~~~

Unlike `doc`, `ctx._source` allows modifying document data in contexts that support side effects, such as update, update by query, or reindex.

In an ingest context, the current document is represented directly by `ctx`:

~~~java
ctx.normalized_title = ctx.title.toLowerCase().trim();
~~~

The ingest context does not need `ctx._source.title`; fields live directly on `ctx`.

### 4.4. Quick comparison table

| Access Method | Data | Read | Modify | When to Use |
|---|---|---:|---:|---|
| doc['field'] | Indexed field values / doc values | Yes | No | Search, score, sort, runtime, aggregation |
| params['_source'] | Original JSON as Map/List | Yes | No | Script field/runtime or supporting contexts |
| ctx | Document in ingest pipeline | Yes | Yes | Transforming before indexing |
| ctx._source | Original JSON in update/reindex | Yes | Yes | Update, update by query, reindex |

Do not replace `doc` with `ctx._source` out of habit. The context may not provide that variable, and the data types of the two access methods differ.

## 5. Execution Context Is the Script Contract

### 5.1. Common contexts table

| Context | Used For | Primary Inputs | Result Type / Side Effect |
|---|---|---|---|
| field | Script fields | doc, params, params['_source'] | Returns Object for the hit |
| runtime | Runtime fields | doc, params, params['_source'] | Calls emit(value), no return value |
| score | Script score / function score | doc, params, _score | Returns non-negative double |
| filter | Script query | doc, params | Returns boolean |
| sort | Script sort | doc, params, _score | Returns double or String matching sort type |
| ingest | Script processor | ctx, params | Modifies document in ctx, no return |
| update | Update API | ctx._source, ctx.op, params | Modifies document or changes operation |
| update_by_query | Update By Query | ctx._source, ctx.op, params | Modifies documents matching query |
| reindex | Reindex API | ctx._source, metadata, and params | Transforms destination document |
| bucket_script | Pipeline aggregation | params containing bucket paths | Returns numeric value |
| bucket_selector | Bucket filtering | params containing bucket paths | Returns boolean |
| scripted_metric | Custom metric aggregation | state, doc, states, params per phase | Aggregated value across phases |

This table is a navigational map. Each context also has its own specific variables and APIs; when implementing, check the context documentation for your running Elasticsearch version.

### 5.2. Why does context matter?

Suppose you have the formula:

~~~java
return doc['gross_minor'].value - doc['cost_minor'].value;
~~~

This formula can be used in a script field because that context allows reading `doc` and returning an `Object`. If moved to a runtime field, it must emit the value via `emit(...)`. If moved to ingest, it must read fields from `ctx` and assign a new field. If moved to update, it must modify `ctx._source`.

The business calculation is the same, but the syntax and execution timing are different.

## 6. Script Fields: Computing Values in the Fetch Phase

### 6.1. What are script fields used for?

`script_fields` add custom values to the `fields` section of each hit after Elasticsearch has selected the documents. They are suitable when the frontend needs a computed value solely for display on a small number of returned hits.

Example calculating margin:

~~~http
POST lab_painless_orders_001/_search
Content-Type: application/json

{
  "size": 5,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "script_fields": {
    "margin_minor": {
      "script": {
        "lang": "painless",
        "source": "if (doc['gross_minor'].size() == 0 || doc['cost_minor'].size() == 0) return null; return doc['gross_minor'].value - doc['cost_minor'].value;"
      }
    }
  }
}
~~~

The script returns `null` if either field is missing. In the response, the script field value appears under `hits.hits[].fields`, typically as an array.

### 6.2. A script field is not a runtime field

Script fields only decorate hits already selected during the fetch phase. They cannot be used as fields to filter documents before selecting hits or to run aggregations.

If a computed field needs to participate in queries/filters, aggregations, sorting, or be retrieved via `fields` using a runtime mapping, consider a runtime field. If the calculation is used frequently and can be materialized, you can store a real field in an ingest pipeline.

### 6.3. Return only what is needed

Script fields should not be used to compute large objects or iterate over unnecessary data. Limit `size`, return only the script fields the client needs, and avoid `_source` when doc values are sufficient.

## 7. Runtime Fields: Fields Computed at Query Time

### 7.1. What is a runtime field?

A runtime field is a field computed when a query runs rather than pre-stored in the inverted index/doc values. Runtime fields can be defined:

- In the index mapping for reuse.
- In `runtime_mappings` of a search request for a specific query.

Runtime fields can participate in queries, filters, aggregations, sorting, and be retrieved via `fields`. They allow adding fields to the schema without reindexing documents, though the computation cost is paid at query time.

### 7.2. Runtime fields use emit()

A runtime field script does not return values using `return`. It calls `emit(value)` to emit one or more values matching the field type.

Example of a mapping-level runtime field calculating margin:

~~~http
PUT lab_painless_orders_001/_mapping
Content-Type: application/json

{
  "runtime": {
    "margin_minor": {
      "type": "long",
      "script": {
        "source": """
          if (doc['gross_minor'].size() == 0 || doc['cost_minor'].size() == 0) {
            return;
          }

          emit(doc['gross_minor'].value - doc['cost_minor'].value);
        """
      }
    },
    "margin_rate": {
      "type": "double",
      "script": {
        "source": """
          if (doc['gross_minor'].size() == 0 || doc['cost_minor'].size() == 0) {
            return;
          }

          long gross = doc['gross_minor'].value;
          if (gross <= 0) {
            return;
          }

          double rate = (double)(gross - doc['cost_minor'].value) / gross;
          emit(rate);
        """
      }
    }
  }
}
~~~

In the runtime context:

- `emit` is the required method to produce a value.
- `emit` can be called multiple times if the runtime field is multi-valued.
- `emit(null)` must not be called.
- If source fields are missing or invalid, skip calling `emit`.
- The emitted value's type must be compatible with the runtime field's `type`.

### 7.3. Querying a runtime field

After the mapping is updated, the field can be queried like a regular field:

~~~http
POST lab_painless_orders_001/_search
Content-Type: application/json

{
  "size": 10,
  "query": {
    "range": {
      "margin_minor": {
        "gte": 100000
      }
    }
  },
  "fields": [
    "order_id",
    "margin_minor",
    "margin_rate"
  ],
  "_source": [
    "order_id",
    "gross_minor",
    "cost_minor"
  ]
}
~~~

Runtime fields can also be used in aggregations:

~~~http
POST lab_painless_orders_001/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "average_margin_rate": {
      "avg": {
        "field": "margin_rate"
      }
    }
  }
}
~~~

Elasticsearch runs the script to compute the runtime value for documents participating in the aggregation. If the base query is too broad, the cost can be significant.

### 7.4. Request-level runtime mappings

If a field is only needed for a single query, you do not have to modify the mapping:

~~~http
POST lab_painless_orders_001/_search
Content-Type: application/json

{
  "runtime_mappings": {
    "order_size": {
      "type": "keyword",
      "script": {
        "source": """
          if (doc['quantity'].size() == 0) {
            return;
          }

          long quantity = doc['quantity'].value;

          if (quantity == 1) {
            emit('single');
          } else if (quantity <= 3) {
            emit('small');
          } else {
            emit('bulk');
          }
        """
      }
    }
  },
  "size": 10,
  "fields": [
    "order_size"
  ],
  "aggs": {
    "orders_by_size": {
      "terms": {
        "field": "order_size"
      }
    }
  }
}
~~~

A request-level runtime field only exists for that request. It does not permanently change the mapping.

### 7.5. Runtime field or indexed field?

| Criterion | Runtime Field | Indexed/Materialized Field |
|---|---|---|
| Computation time | Query time | Ingest/update time |
| Reindexing old data | Not required to start using | Requires backfill/reindex if new field is needed on old data |
| Index storage | Does not store runtime values in index like a physical field | Consumes index/doc values storage |
| Query/filter/aggregation | Flexible, but incurs script cost | Usually faster |
| When logic changes | Edit script/mapping | Requires updating stored data |
| Best suited for | Data exploration, rarely used logic, gradual transitions | Fields frequently queried, filtered, sorted, or aggregated |

A practical strategy is to use runtime fields to validate logic and explore data. Once the formula stabilizes and is used frequently, materialize the field via ingest or backfill.

## 8. Score Context: Customizing Relevance

### 8.1. What does a score script do?

The score context is used in `script_score` or `function_score` to compute a new score for documents selected by the sub-query. The context provides `doc`, `params`, and `_score`.

The script must return a non-negative `double`. A negative score causes an error.

Example boosting score by popularity:

~~~http
POST lab_painless_orders_001/_search
Content-Type: application/json

{
  "size": 10,
  "query": {
    "script_score": {
      "query": {
        "bool": {
          "must": [
            {
              "match": {
                "title": "tai nghe"
              }
            }
          ],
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
            }
          ]
        }
      },
      "script": {
        "source": """
          double baseScore = _score;
          long popularity = doc['popularity'].size() == 0
            ? 0L
            : doc['popularity'].value;

          return baseScore * (1.0 + Math.log(1.0 + popularity) * params.factor);
        """,
        "params": {
          "factor": 0.05
        }
      }
    }
  }
}
~~~

The sub-query filters documents by content, tenant, and status. The script only adjusts the score of documents that pass the sub-query.

### 8.2. Do not replace Query DSL with scripts when Query DSL suffices

If you need a simple condition like `price_minor >= 500000`, use a `range` query. If you need text matching, use a `match` query. If you need keyword filtering, use a `term` query.

Script scoring is suitable for custom formulas that Query DSL or built-in function scores cannot express. Running scripts over too large a document set can slow down search because the script must run on many candidates.

### 8.3. Use _score carefully

If the script uses `_score`, that is the score calculated by the sub-query. You can multiply, add, or transform the score, but the result must remain non-negative.

Do not assume the new score is on the same scale as BM25 or scores from other models. When combining multiple signals, evaluate ranking quality using a labeled query set.

## 9. Filter Context: Script Query Returning Boolean

### 9.1. Script query

A script query lets you write a custom condition that returns `true` or `false`:

~~~http
POST lab_painless_orders_001/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "tenant_id": "tenant-a"
          }
        },
        {
          "script": {
            "script": {
              "source": """
                if (doc['gross_minor'].size() == 0) {
                  return false;
                }

                return doc['gross_minor'].value >= params.minimum;
              """,
              "params": {
                "minimum": 500000
              }
            }
          }
        }
      ]
    }
  }
}
~~~

Filter context does not produce a relevance score; the script only determines whether a document satisfies the condition.

### 9.2. Script queries have a cost

A script query can run across many documents and is generally considered an expensive query. Whenever a condition can be expressed using `term`/`range`/`exists` queries, use native Query DSL.

Script queries are useful when a condition depends on a multi-field formula or logic that Query DSL cannot express. Narrow the document set using native filters before executing the script.

## 10. Sort Context: Sorting by Formula

### 10.1. Script sort

The sort context requires the script to return a `double` or `String` according to the `type` of the script sort.

Example sorting by margin:

~~~http
POST lab_painless_orders_001/_search
Content-Type: application/json

{
  "size": 10,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "sort": [
    {
      "_script": {
        "type": "number",
        "order": "desc",
        "script": {
          "lang": "painless",
          "source": """
            if (doc['gross_minor'].size() == 0 || doc['cost_minor'].size() == 0) {
              return 0.0;
            }

            return (double)(doc['gross_minor'].value - doc['cost_minor'].value);
          """
        }
      }
    }
  ]
}
~~~

### 10.2. Script sort and runtime fields

If the same formula is used for queries, aggregations, and sorting, a runtime field helps reuse the logic. If only sorting an ad-hoc query, a script sort may suffice.

When a field is always used for sorting, an indexed field with doc values is usually more appropriate because Elasticsearch can use pre-built data structures instead of recalculating the formula for every document.

## 11. Ingest Context: Transforming Documents Before Indexing

### 11.1. Script processor

An ingest pipeline runs processors sequentially before a document is written into an index. The `script` processor uses Painless in the ingest context and receives the document via `ctx`.

In the ingest context:

- `ctx` is a `Map`/`List` containing the document's fields.
- `params` contains values passed into the pipeline.
- The script can add, modify, or delete fields.
- The script does not return a value; mutating `ctx` is the side effect.
- `ctx['_index']` can be modified to change the destination index when the use case permits.

Example pipeline creating a `margin_minor` field and normalizing `title`:

~~~http
PUT _ingest/pipeline/lab_order_enrichment
Content-Type: application/json

{
  "description": "Create derived field and normalize title",
  "processors": [
    {
      "script": {
        "lang": "painless",
        "params": {
          "default_status": "pending"
        },
        "source": """
          if (ctx.title != null) {
            ctx.normalized_title = ctx.title.toLowerCase().trim();
          }

          if (ctx.gross_minor != null && ctx.cost_minor != null) {
            ctx.margin_minor = ctx.gross_minor - ctx.cost_minor;
          }

          if (ctx.status == null) {
            ctx.status = params.default_status;
          }
        """
      }
    }
  ]
}
~~~

### 11.2. Testing pipelines with _simulate

Before applying a pipeline to a live ingest stream, use simulate:

~~~http
POST _ingest/pipeline/lab_order_enrichment/_simulate
Content-Type: application/json

{
  "docs": [
    {
      "_source": {
        "order_id": "o-100",
        "title": "  Tai Nghe Bluetooth  ",
        "gross_minor": 1200000,
        "cost_minor": 800000
      }
    }
  ]
}
~~~

The expected result includes:

- `normalized_title`: `tai nghe bluetooth`.
- `margin_minor`: `400000`.
- `status`: `pending`.

Simulate helps test scripts and output structures without writing documents to an index.

### 11.3. When to compute at ingest?

Computing at ingest is suitable when:

- The value is frequently used in search/filter/sort/aggregation.
- The logic is relatively stable.
- You want to reduce repeated computation cost at query time.
- Storing an additional field is acceptable.
- A backfill plan exists for old documents if the formula changes.

If the formula changes, materialized fields do not automatically update. You must reprocess data or use Update By Query/Reindex according to plan.

## 12. Update Context: Modifying Stored Documents

### 12.1. Update API

The update context lets you modify a document via `ctx._source`. The context also provides metadata such as `ctx._id`, `ctx._index`, `ctx._version`, `ctx._now`, `ctx._routing`, and `ctx.op` depending on context access permissions.

Example marking an order as reviewed:

~~~http
POST lab_painless_orders_001/_update/o-001
Content-Type: application/json

{
  "script": {
    "lang": "painless",
    "source": """
      ctx._source.reviewed = true;
      ctx._source.reviewed_at = ctx._now;
    """
  }
}
~~~

`ctx._source` is the data being modified. `ctx._now` is the current timestamp in milliseconds.

### 12.2. Using params instead of hard-coded values

~~~http
POST lab_painless_orders_001/_update/o-001
Content-Type: application/json

{
  "script": {
    "source": """
      if (ctx._source.quantity == null) {
        ctx._source.quantity = 0;
      }

      ctx._source.quantity += params.increment;
    """,
    "params": {
      "increment": 2
    }
  }
}
~~~

If many documents need to be updated with the same logic, Update By Query may be more appropriate.

### 12.3. ctx.op

In the update context, `ctx.op` controls the operation:

- `index`: reindex the modified document (default).
- `none`: skip the document, creating no update.
- `delete`: delete the current document.

Example updating only if the document has not been reviewed:

~~~java
if (ctx._source.reviewed == true) {
    ctx.op = 'none';
} else {
    ctx._source.reviewed = true;
}
~~~

Use `none` when the script determines the document does not need changes. Do not use `delete` without a clear business condition.

## 13. Update By Query and Reindex Contexts

### 13.1. Update By Query

Update By Query finds documents matching a query, then executes a script in the update-by-query context on each document. Example transitioning `pending` orders to `expired`:

~~~http
POST lab_painless_orders_001/_update_by_query
Content-Type: application/json

{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "pending"
          }
        },
        {
          "term": {
            "tenant_id": "tenant-a"
          }
        }
      ]
    }
  },
  "script": {
    "lang": "painless",
    "source": """
      ctx._source.status = params.new_status;
      ctx._source.status_changed_at = ctx._now;
    """,
    "params": {
      "new_status": "expired"
    }
  }
}
~~~

The query determines which documents are updated; the script determines how each document is modified.

Update By Query can impact a large number of documents, generate indexing/merge load, and encounter version conflicts. Filter tightly, test on a small set, and configure appropriate concurrency/throttling.

### 13.2. Reindex context

The Reindex API reads documents from a source index and writes them to a destination index. A script can modify `ctx._source` or metadata before writing.

Example migrating an old field name to a new field name:

~~~http
POST _reindex
Content-Type: application/json

{
  "source": {
    "index": "orders-v1"
  },
  "dest": {
    "index": "orders-v2"
  },
  "script": {
    "lang": "painless",
    "source": """
      if (ctx._source.containsKey('legacy_total')) {
        ctx._source.gross_minor = ctx._source.remove('legacy_total');
      }
    """
  }
}
~~~

This illustrates a migration example. Before running on production data, verify the destination mapping, document count, rollback capability, and resource impact. A reindex script does not replace schema design.

## 14. Aggregation Contexts

### 14.1. Bucket script

`bucket_script` is a pipeline aggregation that uses metrics already computed within a bucket to produce a derived value.

Example calculating revenue minus cost by category:

~~~http
POST lab_painless_orders_001/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "gross_minor"
          }
        },
        "cost": {
          "sum": {
            "field": "cost_minor"
          }
        },
        "margin": {
          "bucket_script": {
            "buckets_path": {
              "revenue_value": "revenue",
              "cost_value": "cost"
            },
            "script": "params.revenue_value - params.cost_value"
          }
        }
      }
    }
  }
}
~~~

In the bucket script context, `params` includes values mapped via `buckets_path`. The script returns a numeric value.

### 14.2. Bucket selector

`bucket_selector` uses metric results to decide which buckets are retained:

~~~json
{
  "bucket_selector": {
    "buckets_path": {
      "margin_value": "margin"
    },
    "script": {
      "source": "params.margin_value > params.minimum",
      "params": {
        "minimum": 100000
      }
    }
  }
}
~~~

The script must return a boolean. `bucket_selector` is a pipeline aggregation that runs after the required aggregations have finished computing; it filters bucket results but does not eliminate the cost of initially building the buckets.

### 14.3. Scripted metric aggregation

Scripted metric aggregation allows building custom map/reduce calculations across four phases:

1. `init_script`: initializes `state` once per shard.
2. `map_script`: runs for each matching document on a shard and updates `state`.
3. `combine_script`: gathers local `state` into a shard result.
4. `reduce_script`: merges shard results into the final result.

Example computing total margin:

~~~http
POST lab_painless_orders_001/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "total_margin": {
      "scripted_metric": {
        "init_script": "state.total = 0L",
        "map_script": """
          if (doc['gross_minor'].size() != 0 && doc['cost_minor'].size() != 0) {
            state.total += doc['gross_minor'].value - doc['cost_minor'].value;
          }
        """,
        "combine_script": "return state.total",
        "reduce_script": """
          long total = 0L;

          for (shard_total in states) {
            total += shard_total;
          }

          return total;
        """
      }
    }
  }
}
~~~

`state` is shard-local data used by the map and combine scripts. `states` is the list of results from shards in the reduce phase.

Scripted metrics are powerful, but they can consume significant memory, especially when `state` holds large lists or objects. If `sum`, `avg`, `min`, `max`, `value_count`, or `bucket_script` solves the problem, prefer built-in aggregations.

## 15. Params, Inline Scripts, and Stored Scripts

### 15.1. Why use params?

Do not embed varying values into the source:

~~~json
{
  "script": {
    "source": "doc['price_minor'].value * 1.1"
  }
}
~~~

Instead:

~~~json
{
  "script": {
    "source": "doc['price_minor'].value * params.multiplier",
    "params": {
      "multiplier": 1.1
    }
  }
}
~~~

If `multiplier` changes, the source stays the same, allowing Elasticsearch to reuse the compiled script. This reduces compile churn and makes scripts more reusable.

Do not concatenate arbitrary user input into the source. Pass data as `params` and validate types/values at the application layer.

### 15.2. Inline scripts

An inline script sends the source directly inside the request. Suitable when experimenting or when logic is tied to a specific request.

### 15.3. Stored scripts

A stored script saves the source in cluster state so multiple requests can reference it by ID:

~~~http
PUT _scripts/order-margin-v1
Content-Type: application/json

{
  "script": {
    "lang": "painless",
    "source": """
      if (doc['gross_minor'].size() == 0 || doc['cost_minor'].size() == 0) {
        return 0.0;
      }

      return (double)(doc['gross_minor'].value - doc['cost_minor'].value);
    """
  }
}
~~~

Using it in a request:

~~~http
POST lab_painless_orders_001/_search
Content-Type: application/json

{
  "size": 10,
  "script_fields": {
    "margin_minor": {
      "script": {
        "id": "order-margin-v1"
      }
    }
  }
}
~~~

Stored scripts are useful when logic needs versioning, review, and reuse. When changing the source, follow a testing process similar to application code changes.

### 15.4. Script cache and compilation rate

Elasticsearch caches compiled scripts. If an application generates many different sources just by changing a number, the cache can churn and the compilation rate limit may be hit.

Ways to reduce risk:

- Use a stable source and pass variables via `params`.
- Reuse stored scripts for shared logic.
- Avoid generating dynamic sources from user input.
- Monitor compilations, cache evictions, and compilation errors.
- Adjust cache/rate settings only when metrics show current settings are inadequate.

Scripting setting names and default values may vary across versions. Check the documentation for your running cluster before making changes.

## 16. Painless Security

### 16.1. Sandbox and API allowlist

Painless runs inside a sandbox with an allowlist controlling which classes and methods can be accessed. Scripts cannot freely access the filesystem, network, or execute OS processes.

This is a protective layer; it does not mean every script is harmless. A valid script can still consume excessive CPU or memory if executed over too many documents or using an expensive algorithm.

### 16.2. Restricting script types

Elasticsearch provides the `script.allowed_types` setting to limit inline/stored scripts. Common values include:

- `inline`: allows inline scripts.
- `stored`: allows stored scripts.
- `none`: blocks script types.

Example configuration allowing only inline scripts:

~~~yaml
script.allowed_types: inline
~~~

Only use settings appropriate for running features. Kibana or pipelines may require a specific script type.

### 16.3. Restricting execution contexts

`script.allowed_contexts` allows restricting where scripts can run.

Example:

~~~yaml
script.allowed_contexts: score, update
~~~

This example configuration allows only the listed contexts. If the system also uses ingest, runtime fields, or aggregation scripts, the required contexts must be included in the allowlist.

Do not set `none` or restrict too tightly if applications depend on blocked contexts.

### 16.4. Restricting scripted metrics

Scripts allowed in scripted metric aggregations can be restricted using `search.aggs.only_allowed_metric_scripts`, `search.aggs.allowed_inline_metric_scripts`, and `search.aggs.allowed_stored_metric_scripts`.

This is useful when users have permissions to run searches/aggregations but should not be allowed to submit arbitrary heavy scripted metrics.

### 16.5. Never accept raw scripts from clients

An application API should not accept raw Painless source from end users and forward it to Elasticsearch.

Instead:

- Define reviewed scripts on the backend.
- Allow clients to select only pre-approved business operations.
- Pass dynamic values via `params` after validation.
- Enforce limits on input size, document count, and timeouts.
- Separate permissions for the Update API, Update By Query, Reindex, and ingest pipelines.
- Log script ID/version and context without logging unnecessary sensitive data.

## 17. Performance and Choosing the Right Tool

### 17.1. Where does the script run and how many times?

| Mechanism | Execution Scope | Primary Impact |
|---|---|---|
| Script field | Fetched hits | Computes extra values for returned results |
| Runtime field in query | Documents requiring runtime field evaluation | Can affect filter, sort, aggregation, and fetch |
| Script query | Documents evaluated by script query | CPU cost proportional to checked documents |
| Script score | Documents selected by sub-query for scoring | CPU cost proportional to candidate set |
| Script sort | Documents requiring sorting | May need to compute values for many documents |
| Ingest script | Each document passing through pipeline | Increases indexing CPU |
| Update script | Each updated document | Creates a new document version |
| Scripted metric map | Each document in aggregation scope | Can consume CPU and state memory |

The same formula can be cheap when running on 10 hits but expensive across millions of documents.

### 17.2. Prefer native queries and aggregations

If logic can be expressed using Query DSL or built-in aggregations, prefer those mechanisms:

- `term`, `range`, `exists` instead of simple script queries.
- `sum`, `avg`, `min`, `max` instead of simple scripted metrics.
- Sort by a field with doc values instead of script sort.
- Built-in `function_score` functions when sufficient.
- Indexed fields instead of runtime fields if queried frequently.

Painless should be used when custom logic is genuinely required.

### 17.3. Doc values are usually better than _source for search scripts

In search contexts, `doc['field']` accesses columnar data prepared for searching, sorting, and aggregations. `_source` requires reading/parsing the original JSON and usually adds overhead.

Use `doc` when:

- The field has an appropriate mapping.
- Only a few scalar values are needed.
- Many documents need to be processed.
- Filtering, scoring, sorting, or aggregating is required.

Use `_source` when the JSON structure or data not present in doc values is genuinely needed.

### 17.4. Avoid heavy looping scripts

Avoid:

- Nested loops over large collections.
- Complex regexes on long strings.
- Creating large `Map`/`List` objects per document.
- Repeated conversion calls.
- Accessing the entire `_source` when only one field is needed.
- Scripted metrics storing all document values when accumulating a scalar suffices.
- Runtime fields over wide query scopes when indexed fields can filter first.

### 17.5. Runtime fields and expensive queries

Runtime fields are flexible, but queries on runtime fields are considered expensive in Elasticsearch. If `search.allow_expensive_queries` is `false`, Elasticsearch may reject runtime field queries. Script queries and certain script-based operations are also subject to corresponding expensive-query restrictions.

Do not enable expensive queries merely to make an unoptimized endpoint work. Identify the necessary query, narrow the document scope, and consider materializing the field.

### 17.6. Script cache

If the script cache has high evictions or compilations are rising rapidly:

- Check whether the source is constantly changing.
- Move dynamic values to `params`.
- Use stored scripts for shared logic.
- Check cache size and compilation rate.
- Review how many distinct scripts actually need to run concurrently.

## 18. Testing and Debugging Painless

### 18.1. Identify the context before debugging

When a script fails, record:

- The API/aggregation calling the script.
- The context name.
- Allowed variables.
- Required return type.
- Field mappings.
- The sample document causing the error.
- Actual `params`.

Do not debug Painless as if it were a standalone Java class. Scripts depend on the context and data provided by Elasticsearch.

### 18.2. Using the Painless Execute API

The `POST /_scripts/painless/_execute` API supports testing scripts in several contexts.

Example testing filter context:

~~~http
POST _scripts/painless/_execute
Content-Type: application/json

{
  "script": {
    "source": "doc['gross_minor'].value >= params.minimum",
    "params": {
      "minimum": 500000
    }
  },
  "context": "filter",
  "context_setup": {
    "index": "lab_painless_orders_001",
    "document": {
      "gross_minor": 750000
    }
  }
}
~~~

The Execute API helps test scripts with simulated documents in supported contexts. It does not replace integration tests on real indices, because mappings, field values, shards, and production data may differ.

### 18.3. Checking for missing fields

A common mistake:

~~~java
return doc['discount_minor'].value;
~~~

If a document lacks a `discount_minor` value, reading `.value` can cause an error. Write safely:

~~~java
if (doc['discount_minor'].size() == 0) {
    return 0L;
}

return doc['discount_minor'].value;
~~~

For runtime fields, skip calling `emit` when no value exists. Do not emit `null`.

### 18.4. Distinguishing compile errors from runtime errors

| Error | Common Cause | How to Check |
|---|---|---|
| Unknown variable | Using a variable not present in context | Read the context reference |
| Cannot cast / type mismatch | Value has wrong type | Check mapping, params, and casts |
| Field not found | Field is unmapped or misspelled | GET mapping and verify field path |
| No value for field | Document is missing the field | Check `.size()` before `.value` |
| Wrong return type | Context requires a different type | Score needs number, filter needs boolean, runtime needs emit |
| emit null | Runtime field emitted null | Emit only when a value exists |
| Method not allowed | API not in allowlist/context | Check API/context allowlist |
| Script compilation rate exceeded | Too many unique scripts | Use params, stored scripts, and inspect cache |
| Expensive query rejected | Cluster disallows expensive queries | Optimize query or check cluster policy |

### 18.5. Profiling and benchmarking

Use the Profile API when identifying slow query/aggregation branches, keeping in mind that profiling adds overhead. Benchmark separately:

- Native query without script.
- Query with script.
- Script running on a small set.
- Script running on a large set.
- Warm cache vs cold cache.
- Realistic concurrency.

Measure p50/p95/p99, CPU, heap, compilations/evictions, and the number of documents evaluated by the script.

## 19. REST Lab: Painless Across Core Contexts

This lab uses a dedicated index with synthetic order data. You need an HTTPS Elasticsearch endpoint and an API key with permissions to create indices, bulk index, search, update, and create ingest pipelines.

### 19.1. Setup

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_painless_contexts_001"
~~~

These values are placeholders. Do not commit API keys or expose secrets in URLs/logs. If an index with the same name already exists, pick a different lab name; do not delete indices whose ownership is unclear.

### 19.2. Create mapping

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "order_id": { "type": "keyword" },
        "tenant_id": { "type": "keyword" },
        "title": { "type": "text" },
        "category": { "type": "keyword" },
        "status": { "type": "keyword" },
        "gross_minor": { "type": "long" },
        "cost_minor": { "type": "long" },
        "quantity": { "type": "integer" },
        "popularity": { "type": "long" },
        "created_at": { "type": "date" },
        "tags": { "type": "keyword" }
      }
    }
  }'
~~~

### 19.3. Index sample data

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_bulk?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @- <<'NDJSON'
{"index":{"_id":"o-001"}}
{"order_id":"o-001","tenant_id":"tenant-a","title":"Tai nghe Bluetooth chống ồn","category":"audio","status":"paid","gross_minor":1200000,"cost_minor":800000,"quantity":2,"popularity":150,"created_at":"2026-11-01T10:00:00Z","tags":["bluetooth","sale"]}
{"index":{"_id":"o-002"}}
{"order_id":"o-002","tenant_id":"tenant-a","title":"Tai nghe có dây Basic","category":"audio","status":"paid","gross_minor":300000,"cost_minor":180000,"quantity":1,"popularity":80,"created_at":"2026-11-02T10:00:00Z","tags":["wired"]}
{"index":{"_id":"o-003"}}
{"order_id":"o-003","tenant_id":"tenant-a","title":"Bàn phím cơ","category":"accessories","status":"paid","gross_minor":950000,"cost_minor":600000,"quantity":1,"popularity":120,"created_at":"2026-11-03T10:00:00Z","tags":["keyboard"]}
{"index":{"_id":"o-004"}}
{"order_id":"o-004","tenant_id":"tenant-a","title":"Chuột không dây","category":"accessories","status":"pending","gross_minor":450000,"cost_minor":260000,"quantity":3,"popularity":70,"created_at":"2026-11-04T10:00:00Z","tags":["wireless"]}
{"index":{"_id":"o-005"}}
{"order_id":"o-005","tenant_id":"tenant-a","title":"Loa Bluetooth mini","category":"audio","status":"paid","gross_minor":780000,"cost_minor":500000,"quantity":2,"popularity":60,"created_at":"2026-11-05T10:00:00Z","tags":["bluetooth"]}
{"index":{"_id":"o-006"}}
{"order_id":"o-006","tenant_id":"tenant-b","title":"Tai nghe Bluetooth Studio","category":"audio","status":"paid","gross_minor":2000000,"cost_minor":1100000,"quantity":4,"popularity":300,"created_at":"2026-11-06T10:00:00Z","tags":["bluetooth","premium"]}
NDJSON
~~~

The bulk response should report zero errors and 6 successful operations. The `tenant-b` document is added to test tenant filtering in the examples.

### 19.4. Mapping-level runtime field

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_mapping" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "runtime": {
      "margin_minor": {
        "type": "long",
        "script": {
          "source": "if (doc['\''gross_minor'\''].size() == 0 || doc['\''cost_minor'\''].size() == 0) return; emit(doc['\''gross_minor'\''].value - doc['\''cost_minor'\''].value);"
        }
      }
    }
  }'
~~~

### 19.5. Reading runtime fields and aggregation

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 10,
    "query": {
      "range": {
        "margin_minor": {
          "gte": 200000
        }
      }
    },
    "fields": ["order_id", "margin_minor"],
    "_source": ["order_id", "gross_minor", "cost_minor"]
  }'
~~~

The runtime margin is computed at query time. Orders for `tenant-a` with a margin of 200,000 or more include `o-001`, `o-003`, and `o-005`; `o-006` belongs to `tenant-b` and also has a large margin, but since this request does not filter by tenant, the results may include it. Add a tenant filter if the endpoint serves only `tenant-a`.

Aggregation by category:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 0,
    "query": {
      "term": {
        "tenant_id": "tenant-a"
      }
    },
    "aggs": {
      "by_category": {
        "terms": {
          "field": "category"
        },
        "aggs": {
          "average_margin": {
            "avg": {
              "field": "margin_minor"
            }
          }
        }
      }
    }
  }'
~~~

### 19.6. Script field in the fetch phase

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 5,
    "query": {
      "term": {
        "tenant_id": "tenant-a"
      }
    },
    "script_fields": {
      "margin_rate": {
        "script": {
          "source": "if (doc['\''gross_minor'\''].size() == 0 || doc['\''cost_minor'\''].size() == 0 || doc['\''gross_minor'\''].value <= 0) return null; return (double)(doc['\''gross_minor'\''].value - doc['\''cost_minor'\''].value) / doc['\''gross_minor'\''].value;"
        }
      }
    }
  }'
~~~

The `margin_rate` value is computed only for fetched hits and cannot be used for queries/filters/aggregations like a runtime field.

### 19.7. Script query in filter context

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "bool": {
        "filter": [
          { "term": { "tenant_id": "tenant-a" } },
          {
            "script": {
              "script": {
                "source": "doc['\''gross_minor'\''].size() != 0 && doc['\''gross_minor'\''].value >= params.minimum",
                "params": {
                  "minimum": 500000
                }
              }
            }
          }
        ]
      }
    }
  }'
~~~

Results must belong to `tenant-a` and have `gross_minor` of 500,000 or greater. A script query returns a boolean.

### 19.8. Script score by popularity

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 5,
    "query": {
      "script_score": {
        "query": {
          "bool": {
            "must": [
              { "match": { "title": "tai nghe bluetooth" } }
            ],
            "filter": [
              { "term": { "tenant_id": "tenant-a" } },
              { "term": { "status": "paid" } }
            ]
          }
        },
        "script": {
          "source": "double base = _score; long popularity = doc['\''popularity'\''].size() == 0 ? 0L : doc['\''popularity'\''].value; return base * (1.0 + Math.log(1.0 + popularity) * params.factor);",
          "params": {
            "factor": 0.05
          }
        }
      }
    }
  }'
~~~

The script uses the original `_score` from the match query and `popularity` to adjust ranking. The resulting score must be non-negative.

### 19.9. Script sort by margin

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 5,
    "query": {
      "term": {
        "tenant_id": "tenant-a"
      }
    },
    "sort": [
      {
        "_script": {
          "type": "number",
          "order": "desc",
          "script": {
            "source": "if (doc['\''gross_minor'\''].size() == 0 || doc['\''cost_minor'\''].size() == 0) return 0.0; return (double)(doc['\''gross_minor'\''].value - doc['\''cost_minor'\''].value);"
          }
        }
      }
    ]
  }'
~~~

Script sort calculates margin for documents in the query set. When this field is used frequently, consider materializing `margin_minor`.

### 19.10. Scripted metric aggregation

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 0,
    "query": {
      "term": {
        "tenant_id": "tenant-a"
      }
    },
    "aggs": {
      "total_margin": {
        "scripted_metric": {
          "init_script": "state.total = 0L",
          "map_script": "if (doc['\''gross_minor'\''].size() != 0 && doc['\''cost_minor'\''].size() != 0) { state.total += doc['\''gross_minor'\''].value - doc['\''cost_minor'\''].value; }",
          "combine_script": "return state.total",
          "reduce_script": "long total = 0L; for (shard_total in states) { total += shard_total; } return total;"
        }
      }
    }
  }'
~~~

The scripted metric demonstrates `state` across phases. For a simple sum calculation, the built-in `sum` aggregation is more suitable and efficient.

### 19.11. Creating an ingest pipeline and simulating

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/_ingest/pipeline/lab_painless_enrich_001" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "description": "Calculate margin and normalize title",
    "processors": [
      {
        "script": {
          "lang": "painless",
          "source": "if (ctx.title != null) { ctx.normalized_title = ctx.title.toLowerCase().trim(); } if (ctx.gross_minor != null && ctx.cost_minor != null) { ctx.margin_minor = ctx.gross_minor - ctx.cost_minor; }"
        }
      }
    ]
  }'
~~~

Simulate:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/_ingest/pipeline/lab_painless_enrich_001/_simulate" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "docs": [
      {
        "_source": {
          "order_id": "o-100",
          "title": "  Tai Nghe Bluetooth  ",
          "gross_minor": 1200000,
          "cost_minor": 800000
        }
      }
    ]
  }'
~~~

The expected result has `normalized_title` = `tai nghe bluetooth` and `margin_minor` = `400000`.

### 19.12. Updating a document with Painless

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_update/o-001" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "script": {
      "source": "ctx._source.reviewed = true; ctx._source.reviewed_at = ctx._now;"
    }
  }'
~~~

This is the update context: the script modifies `ctx._source` and does not use `emit()` or return a score.

### 19.13. Testing a script with the Painless Execute API

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/_scripts/painless/_execute" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "script": {
      "source": "doc['\''gross_minor'\''].value >= params.minimum",
      "params": {
        "minimum": 500000
      }
    },
    "context": "filter",
    "context_setup": {
      "index": "lab_painless_contexts_001",
      "document": {
        "gross_minor": 750000
      }
    }
  }'
~~~

The Execute API supports several contexts and requires the corresponding `context_setup`. It is useful for testing small logic before placing a script into a query or pipeline.

### 19.14. Stored script

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/_scripts/lab-margin-v1" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "script": {
      "lang": "painless",
      "source": "if (doc['\''gross_minor'\''].size() == 0 || doc['\''cost_minor'\''].size() == 0) return 0L; return doc['\''gross_minor'\''].value - doc['\''cost_minor'\''].value;"
    }
  }'
~~~

Once saved, requests can reference `id` = `lab-margin-v1` in script fields or contexts supporting stored scripts.

### 19.15. Lab cleanup

Delete the lab index, pipeline, and script only after confirming you created them and no longer need them:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/_ingest/pipeline/lab_painless_enrich_001" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/_scripts/lab-margin-v1" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

These deletion commands are solely for lab resources. Do not run them on production indices, pipelines, or stored scripts.

## 20. Java and Spring Data Elasticsearch Integration

### 20.1. Distinguishing Java application and Painless

The Java application runs in your service and calls Elasticsearch via a client. Painless runs inside Elasticsearch in the context chosen by the API.

- Use Java to validate inputs, enforce authorization, choose script IDs, and pass `params`.
- Use Painless for calculations that need to run close to the data or access documents inside Elasticsearch.
- Do not move complex business logic into Painless when a Java service or ingest processor is more suitable.
- Do not accept raw Painless source from end clients.

### 20.2. Passing scripts and params via Java API Client

Illustrative example using the Elasticsearch Java API Client. Exact builder syntax depends on the client version:

~~~java
Map<String, JsonData> params = Map.of(
    "minimum", JsonData.of(500_000L)
);

Script painlessScript = Script.of(script -> script
    .inline(inline -> inline
        .lang("painless")
        .source("doc['gross_minor'].size() != 0 && doc['gross_minor'].value >= params.minimum")
        .params(params)
    )
);
~~~

The application constructs reviewed scripts and passes dynamic values via `params`. Do not concatenate user input into the `source` string.

### 20.3. DTO for runtime values

Original data and derived values can be separated in the response model:

~~~java
public record OrderSearchHit(
    String orderId,
    String title,
    Long grossMinor,
    Long costMinor,
    Long marginMinor,
    Double marginRate
) {}
~~~

`marginMinor` and `marginRate` can be returned from runtime fields or pre-stored in the index. Which approach to choose depends on usage frequency and latency requirements.

### 20.4. Spring Data Elasticsearch

Spring Data Elasticsearch provides abstractions for queries, repositories, and `SearchHits`. Specific scripting features depend on the Spring Data and Elasticsearch Java API Client versions.

When advanced contexts or Query DSL features are needed:

- Use `NativeQuery` or compatible APIs to build script queries/scores/sorts.
- Use runtime field mappings at the index or request level.
- Use ingest pipelines through `IndexRequest`/pipeline options.
- Use the Update API for document modifications.
- Parse script fields/runtime fields from the `fields` section of `SearchHit`.
- Inspect the actual generated JSON request when builder APIs change across versions.

Do not assume `CriteriaQuery` or derived repository methods automatically construct the proper Painless context.

### 20.5. Error handling

The application should distinguish between:

- Compile error: invalid syntax or calling disallowed APIs.
- Runtime error: missing field, invalid cast, or arithmetic error.
- Context mismatch: inappropriate variable or return type.
- Script disabled: script type/context not on the allowlist.
- Expensive query rejected: cluster disallows that operation.
- Update conflict: document was modified concurrently.
- Timeout/resource pressure: script ran over too many documents.

Do not catch all exceptions and return an empty response. Log the context, script ID/version, endpoint, and error type; avoid logging sensitive document data or params.

## 21. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| doc does not exist | Script runs in ingest/update context | Use `ctx` or `ctx._source` per context |
| ctx does not exist | Script runs in search context | Use `doc`, `params`, or context variables |
| .value throws error | Field lacks a value | Check `.size()` first |
| Cannot read text field via doc | Field lacks doc values | Use a keyword subfield or `_source` if needed |
| Runtime field returns no value | Forgot `emit()` or emitted null | Emit value of right type, skip when missing |
| Runtime field returns unexpected multiple values | Called `emit` multiple times | Check cardinality and field semantics |
| Script field fails to filter documents | Script field runs only in fetch phase | Use runtime field or script query |
| Script query return type error | Script returned number/string | Return boolean |
| Score script error | Negative score or non-numeric type | Return non-negative double |
| Script sort error | Return type mismatches `type` | Return `double` for number, `String` for string |
| Update script does not alter document | Modified local variable instead of `ctx._source` | Mutate the document Map directly |
| Ingest script cannot see field | Mistakenly used `ctx._source` | Access fields directly via `ctx` |
| Bucket script missing params | `buckets_path` has wrong metric name | Check path and param names |
| Scripted metric consumes memory | State holds too much data | Accumulate scalars or use built-in aggregations |
| Compile rate exceeded | Source changes constantly | Use `params` and stored scripts |
| API rejected | Script type/context blocked | Check `allowed_types`/`allowed_contexts` |
| Runtime query rejected | Expensive queries disabled | Optimize query and check cluster policy |
| Search slows down after adding script | Script runs on too many documents | Filter first, narrow scope, materialize field |
| Script fails after version upgrade | API/context allowlist changed | Check version docs and retest |

### 21.1. Diagnostic workflow

1. Identify the API calling the script.
2. Identify the execution context.
3. Check the context's variables and return type.
4. Inspect field mappings and document data.
5. Check `.size()` before reading `.value`.
6. Distinguish `doc`, `params['_source']`, `ctx`, and `ctx._source`.
7. Test small logic using the Painless Execute API if the context is supported.
8. Inspect `params`, script cache, and compilation errors.
9. Measure the number of documents/buckets the script must process.
10. Check allowed script types/contexts and expensive-query settings.
11. Run integration tests on a lab index with missing/null/multi-valued data.
12. Benchmark before scaling to production workloads.

## 22. Self-Check Exercises

1. What is Painless and why is it not all of Java?
2. What does an execution context determine?
3. Why can the same script run in a score context but not in a runtime field context?
4. How does `def` differ from `long` or `double`?
5. How does `doc['field'].value` differ from `params['_source']['field']`?
6. When should you use `ctx` versus `ctx._source`?
7. Why must `.size()` be checked before `.value`?
8. What does a runtime field use `emit()` for?
9. In which phase do script fields differ from runtime fields, and how do their query capabilities compare?
10. What type must a script query return?
11. What type must the score context return, and what restriction applies?
12. How does script sort differ from script score?
13. How does an ingest script modify a document?
14. How can the update context control the operation via `ctx.op`?
15. How do Update By Query and Reindex differ in purpose?
16. How does a bucket script retrieve data from `buckets_path`?
17. What are the four phases of scripted metric?
18. Why should changing values be passed through `params`?
19. How do stored scripts help with governance and reuse?
20. How do `script.allowed_types` and `script.allowed_contexts` differ?
21. Why can script queries and runtime fields make queries expensive?
22. When should a runtime field be replaced by a field materialized at ingest?
23. Design a script to calculate margin for an order while safely handling missing gross/cost.
24. Write both a runtime field and a script field that calculate margin, then compare their usage scopes.
25. Design a script score combining BM25 and popularity with a non-negative score.
26. Propose test cases for an update script with `noop`/`delete` conditions.
27. Outline a strategy for monitoring the compilation cache and script latency.

## 23. Pre-Production Checklist

- [ ] Correct execution context identified.
- [ ] Context variable list and return type reviewed.
- [ ] Distinguished `doc`, `params['_source']`, `ctx`, and `ctx._source`.
- [ ] Checked `.size()` before reading `.value`.
- [ ] Runtime field uses `emit()` with the right type and never emits `null`.
- [ ] Script query returns a boolean.
- [ ] Score script returns a non-negative number.
- [ ] Sort script returns a type matching the `number`/`string` setting.
- [ ] Update/ingest script mutates the proper document Map.
- [ ] Dynamic values are passed via `params`.
- [ ] Source is never constructed from raw user input.
- [ ] Script cache and compilation rate are monitored.
- [ ] Stored scripts are reviewed and versioned as needed.
- [ ] Script types and contexts are properly allowlisted.
- [ ] Scripted metric is used only when built-in aggregations do not suffice.
- [ ] Runtime fields are benchmarked on realistic document scopes.
- [ ] Indexed fields are prioritized for frequent filters/sorts.
- [ ] Tested with missing/null/multi-valued fields.
- [ ] Tested for compile errors, runtime errors, and context mismatches.
- [ ] Measured latency, CPU, and memory under concurrency.
- [ ] Update By Query/Reindex operations are scoped and have rollback plans.
- [ ] Checked compatibility with Elasticsearch and Java client versions.

## 24. Official References

- [Elasticsearch — Painless language specification](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-language-specification): syntax, data types, operators, and differences from Java.
- [Elasticsearch — Painless contexts](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-contexts): context list, variables, APIs, and return types.
- [Elasticsearch — Runtime fields context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-runtime-fields-context): emit, doc, params, and runtime scripts.
- [Elasticsearch — Field context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-field-context): script fields and fetch phase.
- [Elasticsearch — Score context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-score-context): `_score`, `doc`, and score return.
- [Elasticsearch — Sort context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-sort-context): script sort and sort keys.
- [Elasticsearch — Ingest processor context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-ingest-processor-context): `ctx` and document transformation.
- [Elasticsearch — Update context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-update-context): `ctx._source`, `ctx.op`, and metadata.
- [Elasticsearch — Bucket script aggregation context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-bucket-script-agg-context): `buckets_path` and numeric result.
- [Elasticsearch — Script security](https://www.elastic.co/docs/explore-analyze/scripting/modules-scripting-security): sandbox, allowed script types, and contexts.
- [Elasticsearch — Scripts, caching, and search speed](https://www.elastic.co/docs/explore-analyze/scripting/scripts-search-speed): params, compilation cache, and performance.
- [Elasticsearch — Painless execute API](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-api-examples): testing scripts in supported contexts.

**Key takeaway:** Painless has Java-like syntax, but always executes within a specific execution context. `doc` reads field values, `params['_source']` reads the original JSON in supporting contexts, and `ctx`/`ctx._source` are used for document transformations. Runtime fields emit values with `emit()`, score/filter/sort have specific return types, and ingest/update produce side effects. Use `params`, prefer native queries/aggregations when sufficient, control script contexts, and benchmark over realistic document scopes.
