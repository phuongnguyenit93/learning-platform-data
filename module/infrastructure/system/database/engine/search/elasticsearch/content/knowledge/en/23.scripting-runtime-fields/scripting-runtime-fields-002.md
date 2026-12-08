# Inline Scripts, Stored Scripts, and Safe Parameter Passing

**Chapter:** Scripting and Computed Fields  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Scope:** Writing and running Painless inline scripts; storing, retrieving, updating, and deleting stored scripts; passing dynamic data via `params`; using scripts in `script_fields`, script queries, sorting, scoring, aggregations, and runtime fields; understanding compilation cache, security, input validation, REST API, and Java/Spring Data Elasticsearch integration.

## 1. Why Are Scripts Needed in Elasticsearch?

Query DSL and aggregation DSL address most searching, filtering, ranking, and statistical needs. However, there are cases that require custom rule-based calculations:

- Calculating profit by subtracting cost from selling price.
- Calculating discounted price based on a user-selected discount rate.
- Building a ranking score from multiple signals.
- Filtering documents using a business expression.
- Computing a derived field without modifying the mapping or ingest pipeline yet.
- Reusing the same piece of logic across multiple requests.

Elasticsearch supports scripting, primarily through the **Painless** language. Scripts can run in different contexts such as query, score, sort, aggregation, runtime field, or script field. Each context has its own API, input variables, and return type.

There are two ways to supply a script source:

- **Inline script:** sends the source directly inside the request.
- **Stored script:** stores the source on the cluster under an ID, and requests invoke the script by that ID.

Whether the source is sent inline or stored beforehand, the script still executes in the corresponding context. Stored scripts make source management and reuse convenient; they do not automatically make the calculation cheaper or turn scripts into an authorization mechanism.

A core principle throughout this lesson: **pass dynamic data through `params`, and keep the script source stable**. Never concatenate user input into the `source` string to generate a new script for every request.

### Learning Objectives

After this lesson, learners will be able to:

- Explain Painless and commonly used script contexts.
- Write inline scripts with `params`.
- Store, read, update, and delete stored scripts.
- Invoke stored scripts from the Search API.
- Use `script_fields` to attach computed values to search hits.
- Use runtime fields when needing to query, sort, or aggregate on computed values.
- Use script queries, script sorting, `script_score`, and scripted metrics for their intended purposes.
- Understand the script compilation cache and avoid unnecessary dynamic source generation.
- Check for missing fields, validate data types, and enforce parameter bounds.
- Design secure APIs that prevent users from controlling arbitrary script sources or contexts.
- Integrate scripts using the Elasticsearch Java API Client and Spring Data Elasticsearch.

## 2. Painless and Script Contexts

Painless is a scripting language designed by Elasticsearch to execute inside a controlled environment. It provides Java-like syntax and APIs permitted per context.

A Painless snippet cannot be assumed to behave identically everywhere. For example:

- Script fields typically return a value using `return`.
- Runtime fields typically emit a value using `emit(...)`.
- Script queries return a boolean.
- Script scores return a numeric score.
- Script sorts return a value whose type matches the sort type.
- Scripts in aggregations follow the contract of that specific aggregation.

### 2.1. Common contexts

| Context | Purpose | Result |
|---|---|---|
| script_fields | Add computed fields to each hit | Value displayed in the hit |
| runtime field | Create a computed field at query time | Can be queried, sorted, aggregated, and returned |
| script query | Filter documents using an expression | true/false |
| script sort | Sort by a computed value | Numeric/string sort value |
| script_score | Adjust relevance score | Numeric score |
| metric aggregation script | Compute a metric from fields/params | Metric value |
| update script | Update a document using logic | Mutates document source |

Do not reuse a script snippet in another context without checking its API, available variables, and return type.

### 2.2. Common Painless variables

Depending on the context, Painless may provide:

- `doc`: accesses field values via doc values.
- `params`: parameters passed from the request.
- `ctx`: context object, commonly appearing in update or ingest contexts.
- `_score`: current relevance score in certain contexts.
- `_source`: source document in supporting contexts.

For fields with doc values, a common way to read them is:

~~~java
doc['price'].value
~~~

However, before accessing `.value`, verify the field has a value:

~~~java
if (doc['price'].size() == 0) {
    return null;
}
return doc['price'].value;
~~~

The missing check and return value must fit the context. A runtime field uses `emit` instead of `return`; a script query must return a boolean; `script_score` must return a number.

### 2.3. doc values and _source

Prefer doc values when a script needs to read supported keyword, numeric, or date fields. Accessing via doc values is generally well suited for sorting and aggregations.

`_source` is the stored source document. Reading `_source` inside a script can be more expensive and may not be available in some contexts. Do not default to `_source` for every calculation.

Example reading a numeric doc value:

~~~java
if (doc['price'].size() != 0) {
    return doc['price'].value;
}
return null;
~~~

`text` fields do not have doc values enabled by default. If you need to read/sort by exact term values, create a `keyword` multi-field or design the mapping accordingly.

## 3. Preparing the Lab Index

We will use a product index containing selling price, cost, status, and category.

~~~http
PUT /products-script-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "price": {
        "type": "double"
      },
      "cost": {
        "type": "double"
      },
      "stock": {
        "type": "integer"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
~~~

Load the data:

~~~http
POST /products-script-lab/_bulk
{"index":{"_id":"p-101"}}
{"product_id":"p-101","name":"Laptop Pro","category":"laptop","status":"active","price":1500.0,"cost":1100.0,"stock":8,"created_at":"2026-11-20T08:00:00Z"}
{"index":{"_id":"p-102"}}
{"product_id":"p-102","name":"Laptop Air","category":"laptop","status":"active","price":1200.0,"cost":900.0,"stock":15,"created_at":"2026-11-21T08:00:00Z"}
{"index":{"_id":"p-103"}}
{"product_id":"p-103","name":"Laptop Draft","category":"laptop","status":"draft","price":1000.0,"cost":950.0,"stock":0,"created_at":"2026-11-22T08:00:00Z"}
{"index":{"_id":"p-201"}}
{"product_id":"p-201","name":"Monitor 27","category":"monitor","status":"active","price":450.0,"cost":300.0,"stock":20,"created_at":"2026-11-23T08:00:00Z"}
{"index":{"_id":"p-202"}}
{"product_id":"p-202","name":"Monitor 24","category":"monitor","status":"active","price":220.0,"cost":160.0,"stock":0,"created_at":"2026-11-24T08:00:00Z"}
{"index":{"_id":"p-301"}}
{"product_id":"p-301","name":"Keyboard","category":"keyboard","status":"active","price":90.0,"cost":45.0,"stock":50,"created_at":"2026-11-25T08:00:00Z"}
~~~

Check the Bulk response, then refresh:

~~~http
POST /products-script-lab/_refresh
GET /products-script-lab/_count
~~~

Six documents are expected if all Bulk items succeed.

## 4. Inline Scripts: Sending Source Directly in Requests

Inline scripts are suitable when:
- The logic is short and used only in a few requests.
- You are experimenting or benchmarking.
- The source is managed inside the application and does not need an ID registered on the cluster.
- Logic changes need to roll out in a controlled manner via application releases.

Example calculating margin:

~~~http
POST /products-script-lab/_search
{
  "size": 10,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "script_fields": {
    "margin": {
      "script": {
        "lang": "painless",
        "source": "if (doc['price'].size() == 0 || doc['cost'].size() == 0) return null; return doc['price'].value - doc['cost'].value;"
      }
    }
  },
  "_source": [
    "product_id",
    "name",
    "price",
    "cost"
  ]
}
~~~

Painless reads `price` and `cost` via doc values. If either field is missing, the script returns `null`; if both exist, it returns the difference between price and cost.

### 4.1. Inline script with params

Do not embed the discount rate directly into the source. Pass it via `params`:

~~~http
POST /products-script-lab/_search
{
  "size": 10,
  "script_fields": {
    "discounted_price": {
      "script": {
        "lang": "painless",
        "source": "if (doc['price'].size() == 0) return null; return doc['price'].value * (1.0 - params.discount);",
        "params": {
          "discount": 0.10
        }
      }
    }
  },
  "_source": [
    "product_id",
    "name",
    "price"
  ]
}
~~~

The application can pass discounts of `0.05`, `0.10`, or `0.15` without altering the script source.

Benefits:
- Keeps the source stable.
- Avoids concatenating input strings into code.
- Allows Elasticsearch to reuse the compiled script cache when source/lang/context match.
- Makes it easy to validate and bound input values at the application layer.

### 4.2. Passing multiple params

~~~http
POST /products-script-lab/_search
{
  "size": 10,
  "script_fields": {
    "adjusted_price": {
      "script": {
        "lang": "painless",
        "source": "if (doc['price'].size() == 0) return null; return (doc['price'].value - params.discount_amount) * params.tax_factor;",
        "params": {
          "discount_amount": 20.0,
          "tax_factor": 1.08
        }
      }
    }
  }
}
~~~

The script uses two dynamic values:
- `discount_amount`: the discount amount.
- `tax_factor`: the tax multiplier.

Validate that `discount_amount` is non-negative and within valid bounds; `tax_factor` must fall within the business domain. Painless `params` do not automatically validate domain rules.

### 4.3. Passing a list in params

Painless can receive collections or arrays in `params`:

~~~http
POST /products-script-lab/_search
{
  "size": 10,
  "query": {
    "script": {
      "script": {
        "lang": "painless",
        "source": "doc['category'].size() != 0 && params.allowed_categories.contains(doc['category'].value)",
        "params": {
          "allowed_categories": [
            "laptop",
            "monitor"
          ]
        }
      }
    }
  }
}
~~~

This example illustrates passing a list; if the condition is merely filtering by category, standard `term`/`terms` queries are usually more efficient and easier to optimize than a script query. Use scripts only when logic cannot be cleanly expressed with Query DSL.

## 5. Stored Scripts: Saving Source on the Cluster and Calling by ID

Stored scripts are appropriate when:
- Multiple applications or requests share the same logic.
- You want a stable script ID managed centrally.
- You want to reduce request payload size.
- You want to deploy scripts independently of API-calling code with version control.

### 5.1. Saving a stored script

Create a script that calculates discounted price:

~~~http
PUT /_scripts/discounted-price
{
  "script": {
    "lang": "painless",
    "source": "if (doc['price'].size() == 0) return null; return doc['price'].value * (1.0 - params.discount);"
  }
}
~~~

The ID is `discounted-price`. The source is still Painless and uses `params.discount`.

### 5.2. Reading a stored script

~~~http
GET /_scripts/discounted-price
~~~

The API returns the saved script. Reading it helps verify the ID and source registered on the cluster.

### 5.3. Invoking a stored script in the Search API

~~~http
POST /products-script-lab/_search
{
  "size": 10,
  "script_fields": {
    "discounted_price": {
      "script": {
        "id": "discounted-price",
        "params": {
          "discount": 0.15
        }
      }
    }
  },
  "_source": [
    "product_id",
    "name",
    "price"
  ]
}
~~~

The request does not resend the source. It only sends the ID and the specific `params` for this execution.

### 5.4. Updating a stored script

Reuse `PUT` with the same ID to update the source:

~~~http
PUT /_scripts/discounted-price
{
  "script": {
    "lang": "painless",
    "source": "if (doc['price'].size() == 0) return null; return Math.max(0.0, doc['price'].value * (1.0 - params.discount));"
  }
}
~~~

The updated example guarantees a non-negative result. In production environments, modifying a stored script requires review, testing, and a controlled rollout because every caller sharing that ID will receive the new logic.

A good convention is using versioned IDs or explicit migration management, such as `discounted-price-v1` and `discounted-price-v2`, then switching callers according to plan.

### 5.5. Deleting a stored script

~~~http
DELETE /_scripts/discounted-price
~~~

Delete only after confirming no requests or applications still call that ID. Deleting a script currently in use will cause future requests to fail.

### 5.6. Inline vs. stored: differing in source distribution

| Criterion | Inline Script | Stored Script |
|---|---|---|
| Where source resides | Inside the request | Stored on the cluster |
| Execution request | Sends source and params | Sends ID and params |
| Reuse | Application resends stable source | Multiple callers share the same ID |
| Management | With application code/config | Via script lifecycle on the cluster |
| Updates | Release new source from caller | PUT stored script or new versioned ID |
| Compilation cache | Can be cached | Can also be cached |
| Security | Must control source and script permissions | Must control source, admin permissions, and callers |
| Computation performance | Depends on source/context/data | Not automatically faster than inline with same source |

Stored scripts primarily improve governance, reuse, and payload reduction. They are not an automatic optimization mechanism for calculations.

## 6. Safe Params: The Most Important Rule

### 6.1. Never concatenate input into source

A dangerous approach is building the source via string concatenation:

~~~java
String source = "doc['price'].value * " + userProvidedFactor;
~~~

If input is uncontrolled, the application may inadvertently allow altering script logic. Generating a new source per input also degrades compilation cache reuse and can cause compilation pressure.

The right way is keeping the source fixed and passing data via `params`:

~~~java
String source = "doc['price'].value * params.factor";
Map<String, Object> params = Map.of("factor", validatedFactor);
~~~

### 6.2. Dynamic data should be values, not code

`params` are suited for:
- Monetary amounts, rates, thresholds.
- Bounded lists of IDs or categories.
- Time ranges.
- Flags toggling a logic branch.
- Validated configuration values.

Do not use `params` to:
- Pass a snippet of Painless source.
- Pass arbitrary operators or expressions to concatenate into code.
- Bypass access control checks.
- Select arbitrary fields or indices without an allowlist.

If the application needs to choose among several computed fields, map the external choice to a predefined script ID or configuration. Do not let clients send arbitrary script names if the endpoint should only allow a fixed set of logic.

### 6.3. Validate types and value ranges

For example, an API accepting `discount`:
- Numeric type.
- Value between 0 and 0.5.
- Reject `NaN` or `Infinity`.
- Reject `null`.
- Enforce rate limits if the request is expensive.

Java example:

~~~java
public record DiscountRequest(double discount) {
    public DiscountRequest {
        if (!Double.isFinite(discount) || discount < 0.0 || discount > 0.5) {
            throw new IllegalArgumentException("discount must be between 0 and 0.5");
        }
    }
}
~~~

Painless should still check for missing fields and required conditions. Application-side validation does not replace in-script data checks, as older documents may be missing fields.

### 6.4. Params do not replace authorization

A request containing a `tenant_id` param does not mean the script guarantees tenant isolation. Access permissions must be enforced via server-side filters/authorization, and all query paths must adhere to the same policy.

Do not let clients supply arbitrary script sources, script IDs, field names, or security query filters. The API layer must allowlist permitted operations.

## 7. Scripts Across Different Contexts

### 7.1. script_fields: adding values to each hit

`script_fields` computes a value for each returned hit. It is suitable for displaying derived information without modifying documents.

~~~http
POST /products-script-lab/_search
{
  "size": 10,
  "script_fields": {
    "margin": {
      "script": {
        "lang": "painless",
        "source": "if (doc['price'].size() == 0 || doc['cost'].size() == 0) return null; return doc['price'].value - doc['cost'].value;"
      }
    }
  }
}
~~~

The value appears inside `fields` of each hit and does not become an indexed field. `script_fields` results cannot be used as stored fields to filter before hits are selected.

### 7.2. script query: filtering by expression

~~~http
POST /products-script-lab/_search
{
  "query": {
    "script": {
      "script": {
        "lang": "painless",
        "source": "doc['price'].size() != 0 && doc['stock'].size() != 0 && doc['price'].value < params.max_price && doc['stock'].value > params.min_stock",
        "params": {
          "max_price": 500.0,
          "min_stock": 0
        }
      }
    }
  }
}
~~~

A script query returns `true` or `false` for each evaluated document. It can be more expensive than regular `term`/`range` queries because it must execute the expression per document.

If a condition can be expressed using `bool`/`filter`, `term`, `range`, `exists`, or other native queries, prefer Query DSL so Elasticsearch can leverage index structures better.

### 7.3. script sort: sorting by computed value

~~~http
POST /products-script-lab/_search
{
  "size": 10,
  "sort": [
    {
      "_script": {
        "type": "number",
        "order": "asc",
        "script": {
          "lang": "painless",
          "source": "if (doc['price'].size() == 0 || doc['cost'].size() == 0) return Double.MAX_VALUE; return doc['price'].value - doc['cost'].value;"
        }
      }
    },
    {
      "product_id": "asc"
    }
  ],
  "_source": [
    "product_id",
    "name",
    "price",
    "cost"
  ]
}
~~~

Sorts by margin ascending, then `product_id` as a tie-breaker. Use an intentional fallback value for documents missing fields; understand how that value affects sort placement.

Script sort runs over documents requiring ranking. For large workloads, consider precomputing and indexing the derived field if the value can be updated at ingest/update time.

### 7.4. script_score: modifying relevance scores

~~~http
POST /products-script-lab/_search
{
  "query": {
    "script_score": {
      "query": {
        "match": {
          "name": "laptop"
        }
      },
      "script": {
        "lang": "painless",
        "source": "_score * params.boost",
        "params": {
          "boost": 1.2
        }
      }
    }
  }
}
~~~

Script score takes the original score from the sub-query and multiplies it by `boost`. This is a simple example; the score must be a valid non-negative numeric value per scoring requirements. Do not use `script_score` as a replacement for all built-in relevance features.

### 7.5. Metric aggregations with scripts

Metrics can be computed from multiple fields:

~~~http
POST /products-script-lab/_search
{
  "size": 0,
  "aggs": {
    "average_margin": {
      "avg": {
        "script": {
          "lang": "painless",
          "source": "if (doc['price'].size() == 0 || doc['cost'].size() == 0) return null; return doc['price'].value - doc['cost'].value;"
        }
      }
    }
  }
}
~~~

~~~http
POST /products-script-lab/_search
{
  "size": 0,
  "aggs": {
    "documents_with_price_and_cost": {
      "filter": {
        "bool": {
          "filter": [
            { "exists": { "field": "price" } },
            { "exists": { "field": "cost" } }
          ]
        }
      },
      "aggs": {
        "average_margin": {
          "avg": {
            "script": {
              "lang": "painless",
              "source": "doc['price'].value - doc['cost'].value"
            }
          }
        }
      }
    }
  }
}
~~~

The `filter` aggregation excludes documents missing `price` or `cost` before the script is evaluated, allowing the script to read `.value` safely. The script is evaluated on the remaining documents. If the formula is simple and computable at ingest, storing a `margin` field generally makes queries faster.

## 8. Runtime Fields: Computed Fields You Can Query and Aggregate

A runtime field is a field computed at query time instead of being stored as a regular indexed field. Runtime field scripts use `emit` to output values for the runtime field.

### 8.1. Declaring a runtime field in a request

~~~http
POST /products-script-lab/_search
{
  "size": 10,
  "runtime_mappings": {
    "margin": {
      "type": "double",
      "script": {
        "lang": "painless",
        "source": "if (doc['price'].size() != 0 && doc['cost'].size() != 0) { emit(doc['price'].value - doc['cost'].value); }"
      }
    }
  },
  "fields": [
    "margin"
  ],
  "_source": [
    "product_id",
    "name",
    "price",
    "cost"
  ]
}
~~~

Syntax differences:
- `script_fields` typically `return` a value.
- Runtime fields use `emit(value)`.
- Runtime fields have a declared `type`.

### 8.2. Querying on a runtime field

~~~http
POST /products-script-lab/_search
{
  "runtime_mappings": {
    "margin": {
      "type": "double",
      "script": {
        "source": "if (doc['price'].size() != 0 && doc['cost'].size() != 0) emit(doc['price'].value - doc['cost'].value);"
      }
    }
  },
  "query": {
    "range": {
      "margin": {
        "gte": 100
      }
    }
  },
  "fields": [
    "margin"
  ]
}
~~~

Runtime fields can be used in queries, sorts, aggregations, and response `fields`. However, computing a runtime field carries query-time cost; it is not the same as a field indexed with regular inverted index/doc values.

### 8.3. Aggregating on a runtime field

~~~http
POST /products-script-lab/_search
{
  "size": 0,
  "runtime_mappings": {
    "margin": {
      "type": "double",
      "script": {
        "source": "if (doc['price'].size() != 0 && doc['cost'].size() != 0) emit(doc['price'].value - doc['cost'].value);"
      }
    }
  },
  "aggs": {
    "average_margin": {
      "avg": {
        "field": "margin"
      }
    }
  }
}
~~~

This separates the derived field definition from the aggregation. Runtime fields can be declared in the mapping or in the request; their scopes and management approaches differ.

### 8.4. Differences between script_fields and runtime fields

| Criterion | script_fields | Runtime Field |
|---|---|---|
| Goal | Attach values to hits | Emulate a field during query execution |
| Use in query filter | Not directly | Yes |
| Use in aggregation | Not directly | Yes |
| Use in sort | Not as a normal sortable field | Yes |
| Output syntax | `return` | `emit` |
| Type | No runtime field type declared | Declares `type` |
| Cost | Evaluated on returned hits | May be evaluated over documents examined by query/agg/sort |
| Best suited for | UI needing a few extra values | Needing to query/agg on an unindexed field |

Do not pick a runtime field merely for syntax convenience. If a derived field is used frequently over a large corpus, consider materializing it when ingesting or updating documents.

## 9. Stored Scripts Across Different Contexts

Stored scripts are not limited to `script_fields`. They can be invoked in any context that supports script IDs.

Example storing a price-checking script:

~~~http
PUT /_scripts/is-price-below
{
  "script": {
    "lang": "painless",
    "source": "doc['price'].size() != 0 && doc['price'].value < params.max_price"
  }
}
~~~

Invoking in a script query:

~~~http
POST /products-script-lab/_search
{
  "query": {
    "script": {
      "script": {
        "id": "is-price-below",
        "params": {
          "max_price": 500.0
        }
      }
    }
  }
}
~~~

A script can be stored for use in `script_score`:

~~~http
PUT /_scripts/boost-base-score
{
  "script": {
    "lang": "painless",
    "source": "_score * params.boost"
  }
}
~~~

Invoking the stored script:

~~~http
POST /products-script-lab/_search
{
  "query": {
    "script_score": {
      "query": {
        "match": {
          "name": "laptop"
        }
      },
      "script": {
        "id": "boost-base-score",
        "params": {
          "boost": 1.15
        }
      }
    }
  }
}
~~~

A stored script source must still conform to its context. A script written for `script_fields` with a `return` value will not automatically work as-is in a runtime field context requiring `emit`.

## 10. Compilation Cache and Performance

### 10.1. Why is script compilation cached?

Elasticsearch compiles Painless source into executable form. Compiling source on every request would be costly. Elasticsearch maintains a script compilation cache to reuse compiled scripts.

A stable source with changing `params` generally reuses the cache far better than many different sources generated from inputs.

### 10.2. Params do not change the source

Two requests:

~~~json
{
  "source": "doc['price'].value * params.factor",
  "params": {
    "factor": 1.05
  }
}
~~~

and

~~~json
{
  "source": "doc['price'].value * params.factor",
  "params": {
    "factor": 1.10
  }
}
~~~

use the exact same source and only differ in runtime param values. This is a cache-friendly design.

Conversely, if an application constructs a new source like:

~~~java
String source = "doc['price'].value * " + factor;
~~~

each `factor` can generate a different source, increasing compile churn and risking hitting the compilation rate limit.

### 10.3. Are stored scripts faster than inline scripts?

Do not assume so. With the same source, language, and context, both inline scripts and stored scripts can use the compilation cache. Stored scripts primarily:
- Reduce request size.
- Centralize source management.
- Allow multiple callers to share an ID.
- Establish a centralized versioning/release process.

Script execution time still depends on document count, context, field access, and logic complexity.

### 10.4. Avoiding expensive scripts

- Do not run large loops per document when native aggregations/queries can be used.
- Do not access `_source` when doc values meet the requirement.
- Do not generate dynamic sources.
- Do not pass overly large collections via `params`.
- Limit hit count and time ranges.
- Consider precomputing derived fields if used continuously.
- Benchmark p95/p99 on production-like data.

### 10.5. Monitoring compilation

Node script stats can be checked with:

~~~http
GET /_nodes/stats/script
~~~

Observe metrics such as compilations, cache evictions, and compilation limit events if your cluster version provides them. If compile counts or evictions rise rapidly, check whether sources are generated dynamically, whether there are too many distinct script IDs/sources, or whether cache settings are undersized.

Settings related to the script cache and compilation rate are node/cluster configurations; changes require administrative processes and evaluation in a test environment. Do not arbitrarily raise the compilation rate to mask source churn.

## 11. Script Security and Governance

### 11.1. The Painless sandbox does not replace application controls

Painless restricts allowed APIs and executes in a controlled context. Even so:
- Scripts still consume CPU and memory.
- Scripts can slow down queries if evaluated over many documents.
- Users permitted to save/update stored scripts can alter logic invoked by applications.
- Clients must not be allowed to submit arbitrary script sources.

### 11.2. Permission management

Separate permissions:
- Runtime applications only need appropriate search/index permissions.
- Script deployment pipelines need permissions to manage stored scripts.
- Cluster operators manage allowed script types/contexts and cluster settings.
- Do not grant stored script management permissions to every search client.

Cluster settings such as `script.allowed_types` and `script.allowed_contexts` can restrict permitted script types or contexts. Exact names and configurability depend on the Elasticsearch version; changing them is a cluster administration responsibility.

### 11.3. Allowlisting script IDs

If an API only needs to compute discounted price and margin, the server should invoke only two known IDs:
- `discounted-price-v1`
- `product-margin-v1`

Do not accept arbitrary script IDs from clients. Likewise, do not accept source, language, or context defined by end users.

### 11.4. Controlling params

- Validate data types.
- Validate range/min/max.
- Limit list element counts.
- Limit string lengths.
- Disallow unnecessarily deeply nested objects.
- Do not let `params` control fields/indices outside an allowlist.
- Do not use `params` to construct queries that bypass tenant/ACL boundaries.
- Enforce timeouts/rate limits for endpoints with heavy scripts.

### 11.5. Stored scripts are reviewable artifacts

Stored scripts should be managed like code:
- Clear IDs.
- Versioning or release conventions.
- Code reviews and tests.
- Dedicated update/delete permissions.
- Rollback plans.
- Inventory of callers depending on each ID.
- Never update a shared source without impact assessment.

## 12. Inline Scripts and Stored Scripts in Java

### 12.1. Params in the Elasticsearch Java API Client

REST JSON is an easy-to-inspect contract. With the Elasticsearch Java API Client, scripts can be constructed using typed builders. Conceptual example:

~~~java
import co.elastic.clients.elasticsearch._types.Script;
import co.elastic.clients.json.JsonData;

import java.util.Map;

Map<String, JsonData> params = Map.of(
    "discount", JsonData.of(0.10)
);

Script inlineScript = Script.of(s -> s.inline(i -> i
    .lang("painless")
    .source("if (doc['price'].size() == 0) return null; return doc['price'].value * (1.0 - params.discount);")
    .params(params)
));
~~~

This illustrates packaging source and `params`. Generated builders/overloads may vary by Elasticsearch Java API Client version; verify against actual dependencies and compile with your IDE/compiler.

### 12.2. Stored script reference

Pseudocode:

~~~java
// PSEUDOCODE: stored script builder depends on Java API Client version.
Script storedScript = Script.of(s -> s.stored(st -> st
    .id("discounted-price")
    .params(params)
));
~~~

The application sends the ID and `params`, not the source. The ID must be server-allowlisted and the script must exist on the cluster.

### 12.3. Building a SearchRequest

Pseudocode:

~~~java
// PSEUDOCODE: script_fields builder depends on client version.
SearchRequest request = buildSearchRequest(
    "products-script-lab",
    "discounted_price",
    storedScript
);

SearchResponse<ProductDocument> response =
    elasticsearchClient.search(request, ProductDocument.class);
~~~

The snippet illustrates architecture rather than copy-pasteable compiling API code. Builders for `script_fields` and response fields vary across generated client versions.

### 12.4. Spring Data Elasticsearch

Spring Data Elasticsearch provides `ElasticsearchOperations`, `NativeQuery`, and search abstractions. For advanced scripting, you can use `NativeQuery` or the Elasticsearch Java API Client directly depending on the version.

A suitable service structure:

1. Controller receives business request, such as `discount`.
2. Validator checks values and permissions.
3. Service selects an allowlisted script ID or fixed source from code.
4. Query builder passes validated `params`.
5. Elasticsearch client executes the request.
6. Response mapper reads `fields`/runtime values.
7. DTO returns computed values along with required source data.

Do not let controllers accept Painless source and forward it straight to Elasticsearch.

## 13. Lab 1 — Inline Scripts and Params

### Step 1 — Create index and load data

Run the mapping and bulk data from Section 3. Verify count equals six.

### Step 2 — Calculate margin

~~~http
POST /products-script-lab/_search
{
  "size": 10,
  "script_fields": {
    "margin": {
      "script": {
        "lang": "painless",
        "source": "if (doc['price'].size() == 0 || doc['cost'].size() == 0) return null; return doc['price'].value - doc['cost'].value;"
      }
    }
  }
}
~~~

Verify `p-101` has margin `400` and `p-201` has margin `150`.

### Step 3 — Vary discount via params

Run the same source with discounts `0.05`, `0.10`, and `0.20`. Compare `discounted_price` without changing the source.

### Step 4 — Test missing fields

Index an additional lab document missing `cost`, or create separate test data. Confirm the script returns `null` per logic instead of accessing `.value` when the field is absent.

### Step 5 — Compare script query with range query

If the condition is just `price` less than 500, run:
- a script query using `params.max_price`.
- a `range` query with `price.lt`.

Compare results and explain why a native range query is usually the better choice.

## 14. Lab 2 — Stored Script Lifecycle

### Step 1 — Save script

~~~http
PUT /_scripts/discounted-price-lab
{
  "script": {
    "lang": "painless",
    "source": "if (doc['price'].size() == 0) return null; return doc['price'].value * (1.0 - params.discount);"
  }
}
~~~

### Step 2 — Read script

~~~http
GET /_scripts/discounted-price-lab
~~~

Verify the ID and source.

### Step 3 — Invoke stored script

~~~http
POST /products-script-lab/_search
{
  "size": 10,
  "script_fields": {
    "discounted_price": {
      "script": {
        "id": "discounted-price-lab",
        "params": {
          "discount": 0.10
        }
      }
    }
  }
}
~~~

### Step 4 — Versioned update

Create ID `discounted-price-lab-v2` or update the existing ID following a reviewed process. Run regression requests with the same `params` and compare results.

### Step 5 — Delete lab scripts

~~~http
DELETE /_scripts/discounted-price-lab
DELETE /_scripts/discounted-price-lab-v2
~~~

Only delete the second ID if you created it. Never delete production or shared stored scripts.

## 15. Lab 3 — Runtime Fields and Aggregations

### Step 1 — Create runtime field margin

~~~http
POST /products-script-lab/_search
{
  "size": 0,
  "runtime_mappings": {
    "margin": {
      "type": "double",
      "script": {
        "lang": "painless",
        "source": "if (doc['price'].size() != 0 && doc['cost'].size() != 0) emit(doc['price'].value - doc['cost'].value);"
      }
    }
  },
  "aggs": {
    "average_margin": {
      "avg": {
        "field": "margin"
      }
    }
  }
}
~~~

### Step 2 — Filter by margin

~~~http
POST /products-script-lab/_search
{
  "runtime_mappings": {
    "margin": {
      "type": "double",
      "script": {
        "source": "if (doc['price'].size() != 0 && doc['cost'].size() != 0) emit(doc['price'].value - doc['cost'].value);"
      }
    }
  },
  "query": {
    "range": {
      "margin": {
        "gte": 100
      }
    }
  },
  "fields": [
    "product_id",
    "margin"
  ]
}
~~~

### Step 3 — Compare with a materialized field

Design an additional `margin` field computed at ingest or document update. Compare:
- Index/update cost.
- Query cost.
- Filter/sort/aggregation capabilities.
- Delay when changing the formula.
- Consistency between source data and derived values.

There is no single best choice for every scenario. Runtime fields are convenient when logic is rarely used or changes rapidly; materialized fields fit frequent queries needing predictable performance.

## 16. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Script compiles repeatedly | Source changes on every request | Keep source fixed, use `params` |
| Compilation rate limit hit | Too many distinct sources/contexts | Find source churn, reuse scripts, monitor stats |
| Script fails on missing field | Accessing `.value` without checking size | Check `doc[field].size()` |
| Slow script query | Using script for conditions with native queries | Use `term`/`range`/`exists`/`bool` when possible |
| `script_fields` unusable in filter | Values added to hits only after query | Use runtime field or indexed field |
| Slow runtime field aggregation | Evaluated over many documents per request | Filter early or materialize field |
| Stored script not found | Wrong ID or not deployed on cluster | GET script and verify deployment |
| Callers suddenly get different results | Shared stored script ID was updated | Version IDs, review, and roll out cleanly |
| Params cause type error | Value has invalid type/range | Validate at API and check in script |
| User data controls script | Concatenated input string into source | Use `params`, allowlist script IDs |
| Wrong sort on missing field | Improper fallback value | Define explicit missing behavior |
| Invalid score | Script score returned invalid/negative value | Check formula and score bounds |
| Cannot access text field | Field lacks doc values | Use `keyword` subfield or suitable mapping |
| Stored script fails in another context | Script uses different `return`/`emit` contract or context API | Write source fitting each context |
| Script runs but consumes high CPU | Complex logic over many documents | Optimize query, narrow doc set, or precompute |

## 17. Pre-Production Checklist

- [ ] Script uses Painless and the appropriate context.
- [ ] Source is stable; dynamic data is passed via `params`.
- [ ] User input is never concatenated into source.
- [ ] Params are validated for type, range, length, and element count.
- [ ] Field access checks for missing data before reading value.
- [ ] Doc values are preferred where appropriate.
- [ ] `script_fields` is used only for display values on hits.
- [ ] Runtime fields are used when needing query/sort/aggregation on computed values.
- [ ] Native Query DSL is used whenever it can replace a script.
- [ ] Stored script IDs are allowlisted and versioned.
- [ ] Stored script management permissions are separated from runtime search permissions.
- [ ] Scripts do not replace tenant/ACL authorization.
- [ ] Compile/cache stats measured and source churn avoided.
- [ ] Latency/CPU/heap benchmarked on production-like data.
- [ ] Review, regression tests, and rollback plan exist for stored script changes.
- [ ] Materializing the field considered if the script runs frequently over a large corpus.

## 18. Self-Check Questions

1. What is Painless and why does Elasticsearch use it?
2. How does an inline script differ from a stored script in how source is distributed?
3. Is a stored script automatically faster than an inline script with the same source?
4. How do `params` help reuse the compilation cache?
5. Why should user input never be concatenated into source?
6. How do `script_fields` differ from runtime fields in query/aggregation capabilities?
7. Why do runtime fields use `emit` while `script_fields` typically use `return`?
8. How do doc values differ from `_source` when read inside a script?
9. What return type must a script query produce?
10. How does `script_score` receive `_score` and `params`?
11. When is a native range query better than a script query?
12. Why must `doc[field].size()` be checked before reading `.value`?
13. How should stored script IDs be managed and versioned?
14. What roles do `script.allowed_types` and `script.allowed_contexts` play?
15. Do `params` replace authorization?
16. When should a field be materialized instead of computed at runtime?
17. Can the same script source be used in every context? Why or why not?
18. What problems can monitoring compilation/cache stats help detect?
19. Why can updating a stored script affect multiple callers?
20. What API design prevents clients from sending arbitrary Painless sources?

### Case Study Exercise

An e-commerce platform needs to compute discounted price, margin, product priority score, and filter products using custom formulas. Several formulas are shared across services; discount rates are passed per request. Documents may lack `cost` or `stock`. The system is multi-tenant and prohibits clients from executing arbitrary scripts.

Design:
1. Mapping for `price`, `cost`, `stock`, `status`, and computed fields.
2. Inline scripts for experimental formulas and stored scripts for shared logic.
3. `params` for discount, tax factor, and stock threshold.
4. Type/range validation at the API layer.
5. `script_fields` for display values and runtime fields for queries/aggregations.
6. Native Query DSL for conditions expressible directly.
7. Script ID allowlisting, versioning, deployment, and rollback.
8. Server-side tenant/ACL filtering.
9. Monitoring for compilation/cache, latency, and CPU.
10. Decisions on which fields to materialize as workload grows.

Explain why `params` are safer than source interpolation, why stored scripts are not an authorization mechanism, and why `script_fields` cannot replace an indexed field across all queries.

## 19. References

- [Painless scripting language](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-language-specification) — Painless syntax, data types, and language specification.
- [Scripting](https://www.elastic.co/docs/explore-analyze/scripting/modules-scripting) — scripting overview, inline, and stored scripts.
- [Run scripts](https://www.elastic.co/docs/explore-analyze/scripting/modules-scripting-using) — how to invoke scripts in the Search API.
- [Stored scripts](https://www.elastic.co/docs/explore-analyze/scripting/modules-scripting-stored-scripts) — saving, reading, updating, and deleting stored scripts.
- [Script fields](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrieve-selected-fields#script-fields) — returning computed values in search hits.
- [Runtime fields](https://www.elastic.co/docs/manage-data/data-store/mapping/runtime-fields) — fields computed at query time.
- [Script settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/script-maximum-compilations-rate) — compilation rate and related configuration.
- [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java) — typed Java client for the Search API.

**Completion Criteria:** Learners can write inline Painless scripts and pass data via `params`; save, read, invoke, version, and delete stored scripts; choose the right context among `script_fields`, runtime fields, script queries, sorting, scoring, and aggregations; explain the compilation cache and security restrictions; validate input data without concatenating user input into source; and integrate script requests into Java/Spring Data Elasticsearch following allowlist and least-privilege principles.
