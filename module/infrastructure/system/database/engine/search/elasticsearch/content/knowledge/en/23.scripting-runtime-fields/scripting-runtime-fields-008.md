# Testing Scripts Before Using Them in Updates or Ranking

## 1. Why Test Painless Before Running?

Elasticsearch uses Painless for many tasks: updating documents, computing runtime fields, filtering results, and customizing relevance scores. A short script can affect thousands of documents or alter the ranking of all search results.

For instance, a price-update script might apply the wrong discount rate; a scoring script might divide by zero or return a negative number; a script reading a nonexistent field can throw errors on certain documents. These bugs often surface only when real data contains missing values, unexpected data types, or multiple values in the same field.

Elasticsearch provides the **Painless execute API** to test scripts in certain contexts against sample data. For update scripts, additional testing on an isolated test index is required because the execute API does not provide an update context. For ranking scripts, you can verify logic using the `score` context and then run live search queries over representative data.

This lesson belongs to the **Scripting and Computed Fields** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches indexing, full-text search, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, query optimization, security, backup, and Java or Spring Data Elasticsearch integration. This lesson focuses on workflows for testing Painless before using scripts in update or ranking operations.

After this lesson, you will be able to distinguish Painless contexts, use `_scripts/painless/_execute` to validate logic and script scores, test updates on an isolated index, verify outcomes, and roll out changes in controlled stages.

## 2. Painless Contexts Determine What a Script Can Do

Painless does not run with the same set of variables across all operations. The **context** defines:

- Which variables the script is permitted to access.
- How document data is exposed.
- Whether the script may read or modify data.
- The result type the script must return.

Examples:

| Context | Common Variables | Result or Effect |
|---|---|---|
| `painless_test` | `params` | Returns expression value; result is converted to a string. |
| `filter` | `doc`, `params` | Returns a boolean determining whether the document matches. |
| `score` | `doc`, `params`, `_score` | Returns a `double` score. |
| Runtime field | `doc`, `params`, `emit()` | Emits one or more values for a computed field. |
| `update` | `ctx`, `params` | Mutates `ctx._source` or selects operation via `ctx.op`. |
| `ingest` | `ctx`, `params` | Mutates documents inside an ingest pipeline. |

You cannot take an update-context script and paste it directly into a score context. For example, `ctx._source.price` is valid in an update context, whereas a score context uses `doc['price']` to read values via doc values.

Before testing, determine which API or feature will call the script. If the script runs in the wrong context during testing, test results will not reflect production behavior.

## 3. Risk-Based Testing Workflow

A practical workflow increases proximity to production step by step:

1. **Test standalone expressions**: pass values via `params` and verify results.
2. **Test document-aware contexts**: use `filter`, `score`, or runtime field contexts with sample documents.
3. **Integration testing**: run update scripts on a test index with realistic mappings and data.
4. **Live query verification**: measure results, ranking, and response latency on a representative dataset.
5. **Controlled rollout**: limit scope, monitor errors, and verify results after execution.

```mermaid
flowchart TD
    A["Identify context and goal"] --> B["Test logic with params"]
    B --> C["Test document/context"]
    C --> D{"Does script write data?"}
    D -->|No, read-only or scoring| E["Run query on test data"]
    D -->|Yes, update documents| F["Run on isolated index"]
    E --> G["Evaluate results and performance"]
    F --> G
    G --> H["Limited rollout and verification"]
```

Each stage should have defined input data, expected outputs, and stop criteria. A script running without errors is not guaranteed to be business-correct.

## 4. Painless Execute API

The endpoint for testing Painless scripts:

```http
POST /_scripts/painless/_execute
```

The API accepts a script, a context, and optional context setup data. It runs the script in an isolated execution environment and returns the result. For `filter`, `score`, and runtime field contexts, you can supply a sample document along with an index having a compatible mapping.

This API is useful for checking syntax or logic without indexing documents into real indices. However, current API documentation marks the Painless execute API as technical preview/experimental. Check the status for your exact Elasticsearch version and do not depend on a preview API as a mandatory stable interface for production pipelines.

Supported API contexts include:

- `painless_test`: the default context, exposing only `params`.
- `filter`: runs like a script query.
- `score`: runs like `script_score`.
- Runtime field contexts such as `boolean_field`, `date_field`, `double_field`, `geo_point_field`, `ip_field`, `keyword_field`, `long_field`, and `composite_field`.

The list of contexts may vary across versions. Consult the API reference for your exact version before use.

## 5. Testing Standalone Expressions with painless_test

The default context is `painless_test`. It provides only `params`, making it suitable for calculations that do not access documents.

Example computing discounted price:

```http
POST /_scripts/painless/_execute
{
  "script": {
    "source": "params.price * (1.0 - params.discount)",
    "params": {
      "price": 250000.0,
      "discount": 0.12
    }
  }
}
```

Expected output:

```json
{
  "result": "220000.0"
}
```

In `painless_test`, the result is converted to a string. Do not compare this response's data type with the return types of `filter` or `score` contexts.

Edge cases can be tested by varying `params`:

| Case | Input | Result to Verify |
|---|---|---|
| No discount | `discount = 0` | Discounted price equals original price. |
| Full discount | `discount = 1` | Price equals 0 if permitted by business rules. |
| Excessive discount | `discount > 1` | Must be rejected or handled per business rules. |
| Negative price | `price < 0` | Must be rejected if negative prices are invalid. |
| Very large price | Price near type limit | Check for overflow or floating-point rounding errors. |

Do not test only a single "happy path" example. Test invalid, missing, and boundary data as well.

## 6. Testing Filter Scripts with Sample Documents

Prepare an index with mappings for the fields used in the `filter`, runtime field, and `score` examples:

```http
PUT /products-test
{
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "stock": { "type": "integer" },
      "price": { "type": "double" },
      "popularity": { "type": "integer" }
    }
  }
}

PUT /products-test/_doc/product-001?refresh=wait_for
{
  "title": "Máy lọc không khí cho phòng ngủ",
  "stock": 12,
  "price": 100.0,
  "popularity": 8
}
```

This index serves as the test environment for the following examples.

When a script reads document fields, select the `filter` context. The API requires:

- `context: "filter"`.
- `context_setup.index`: an index with a compatible mapping.
- `context_setup.document`: a temporary sample document used for this script execution.
- `params`: business parameters.

Example checking whether stock is sufficient to fulfill an order:

```http
POST /_scripts/painless/_execute
{
  "script": {
    "source": "doc['stock'].size() != 0 && doc['stock'].value >= params.min_stock",
    "params": {
      "min_stock": 5
    }
  },
  "context": "filter",
  "context_setup": {
    "index": "products-test",
    "document": {
      "stock": 12
    }
  }
}
```

Expected output:

```json
{
  "result": true
}
```

The script verifies the field has a value before reading `value`. If the field does not exist or lacks doc values, the expression returns `false` instead of accessing an empty value.

The index in `context_setup` must exist and have a mapping compatible with the sample document. The supplied document is only indexed temporarily in memory for that execution and is not persisted as a real document in the index.

## 7. Testing Runtime Fields with emit

A runtime field script emits values via `emit()`. The runtime field's data type determines the emit signature.

Example producing tax-inclusive price as a `double`:

```http
POST /_scripts/painless/_execute
{
  "script": {
    "source": "if (doc['price'].size() != 0) { emit(doc['price'].value * (1.0 + params.tax_rate)); }",
    "params": {
      "tax_rate": 0.08
    }
  },
  "context": "double_field",
  "context_setup": {
    "index": "products-test",
    "document": {
      "price": 100.0
    }
  }
}
```

The result is a list of emitted `double` values. If no input value exists, the script does not call `emit`.

Principles:

- `emit(null)` is invalid.
- A script can call `emit` multiple times to emit multiple values.
- The runtime field context must match the declared field type.
- Result ordering across field contexts is not guaranteed.

Test both documents missing fields and multi-valued documents to confirm logic behaves properly.

## 8. Testing script_score with the score Context

The `score` context simulates scripts executed inside `script_score`. The script can read `doc`, `params`, and `_score`. The returned value must be a valid score.

Example computing a score from product popularity:

```http
POST /_scripts/painless/_execute
{
  "script": {
    "source": "doc['popularity'].size() == 0 ? 0.0 : doc['popularity'].value / params.max_popularity",
    "params": {
      "max_popularity": 10.0
    }
  },
  "context": "score",
  "context_setup": {
    "index": "products-test",
    "document": {
      "popularity": 8
    }
  }
}
```

Expected output:

```json
{
  "result": 0.8
}
```

This is a component score from `popularity`. When running real searches, the script can combine it with `_score` from the sub-query:

```painless
double baseScore = _score;
double popularity = doc['popularity'].size() == 0
  ? 0.0
  : doc['popularity'].value;
return baseScore * (1.0 + popularity / params.max_popularity);
```

Do not assume the `score` context shares variables with the `update` context. `ctx._source` is not how fields are read in `script_score`; use `doc['field']`.

## 9. Checking Valid Score Conditions

The final score of `script_score` must not be negative. Calculations that can yield invalid values include:

- Division by 0.
- `Math.log(0)` or log of a negative number.
- Operations producing `NaN`.
- Overflow producing infinity.
- Missing data causing calculations to produce unintended values.

Unsafe example:

```painless
return Math.log(doc['price'].value) * doc['rating'].value;
```

If `price` is 0, `Math.log(0)` returns negative infinity. If `price` is negative, the result is `NaN`. Either can cause `script_score` to fail or return invalid scores.

Guarded version:

```painless
if (doc['price'].size() == 0 || doc['rating'].size() == 0) {
  return 0.0;
}

double price = doc['price'].value;
double rating = doc['rating'].value;

if (price <= 0.0 || rating < 0.0) {
  return 0.0;
}

double score = Math.log1p(price) * rating;
if (Double.isNaN(score) || Double.isInfinite(score)) {
  return 0.0;
}
return Math.max(0.0, score);
```

Choosing a fallback such as `0.0` must fit business rules. In some cases, documents missing data should be excluded by a filter rather than given a score of `0`. Decide explicitly before deployment.

## 10. Running script_score on Live Queries

Once a script passes `score`-context checks, run it on a test index to inspect interactions with queries, mappings, and document sets.

```http
GET /products-test/_search
{
  "explain": true,
  "query": {
    "script_score": {
      "query": {
        "bool": {
          "filter": [
            {
              "term": {
                "status": "active"
              }
            }
          ],
          "must": [
            {
              "match": {
                "title": "máy lọc không khí"
              }
            }
          ]
        }
      },
      "script": {
        "source": "double popularity = doc['popularity'].size() == 0 ? 0.0 : doc['popularity'].value; return _score * (1.0 + popularity / params.max_popularity);",
        "params": {
          "max_popularity": 10.0
        }
      }
    }
  }
}
```

`explain: true` helps inspect score explanations for results. Use it when diagnosing on small sets; avoid enabling it indiscriminately on all production queries because responses grow large and computing explanations adds overhead.

Script scores are computed for documents returned by the sub-query. Therefore, narrow the candidate set with filters/queries before executing costly calculations.

## 11. Testing the Update Context Requires a Separate Step

The Painless execute API currently lists contexts such as `painless_test`, `filter`, `score`, and runtime field contexts. It does not provide an `update` context to directly simulate mutating `ctx._source`.

Therefore, testing a formula in `painless_test` only verifies pure math. It does not verify that:

- Source fields exist in `ctx._source`.
- Actual data types convert cleanly.
- `ctx.op` is configured properly.
- The update script interacts properly with mappings, versions, and real documents.

To test updates, use an isolated index with a compatible mapping and representative data. Run the actual Update API on that index, then read the document back to verify changes.

## 12. Creating a Test Index for Updates

Create a dedicated index to avoid impacting application data:

```http
PUT /orders-script-test
{
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "price": {
        "type": "double"
      },
      "discounted_price": {
        "type": "double"
      },
      "discount_applied": {
        "type": "boolean"
      },
      "status": {
        "type": "keyword"
      }
    }
  }
}
```

Index a sample document:

```http
PUT /orders-script-test/_doc/order-001?refresh=wait_for
{
  "order_id": "order-001",
  "price": 250000.0,
  "discount_applied": false,
  "status": "pending"
}
```

Read back the data before updating:

```http
GET /orders-script-test/_doc/order-001
```

Confirm the document holds the expected input values. If the script relies on other fields, add them to the mapping and sample document for testing.

## 13. Executing an Update Script on the Test Index

Example applying a 10% discount and setting a confirmation flag:

```http
POST /orders-script-test/_update/order-001?refresh=wait_for
{
  "script": {
    "lang": "painless",
    "source": """
      if (ctx._source.containsKey('price') == false || ctx._source.price == null) {
        ctx.op = 'none';
      } else {
        ctx._source.discounted_price =
          ctx._source.price * (1.0 - params.discount_rate);
        ctx._source.discount_applied = true;
      }
    """,
    "params": {
      "discount_rate": 0.10
    }
  }
}
```

Read the document back:

```http
GET /orders-script-test/_doc/order-001
```

Expected result:

- `discounted_price` equals `225000.0`.
- `discount_applied` equals `true`.
- `price` remains `250000.0`.
- `status` remains `pending`.

The script uses `ctx._source` because this is the update context. If `price` is absent, the script sets `ctx.op = 'none'` to skip updating the individual document. Test both the data-present branch and the missing-data branch.

## 14. Testing noop, delete, and upsert

In the update context, `ctx.op` determines the action:

| Value | Meaning |
|---|---|
| `index` | Default behavior: write the document after the script executes. |
| `none` | Perform no operation in the Update API. |
| `delete` | Delete the current document. |

With Update by Query, supported operations are `index`, `noop`, and `delete`. Do not assume every `ctx.op` value has identical semantics across all APIs.

If using upsert, test both existing-document and non-existing-document cases separately. `scripted_upsert` controls whether the script runs when a document does not yet exist. Never deploy upsert logic to production without testing both branches.

A well-written update script should have deterministic behavior when data is missing or already in the target state. This prevents unnecessary repeated updates.

## 15. Testing update_by_query Before Bulk Execution

`_update_by_query` applies a script to documents matching a query. It is a bulk write operation with no guaranteed dry-run mode that merely simulates without modifying documents.

Before running it, execute the exact filter query via `_search`:

```http
POST /orders/_search
{
  "size": 20,
  "_source": [
    "order_id",
    "price",
    "status",
    "discount_applied"
  ],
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
            "discount_applied": false
          }
        }
      ]
    }
  }
}
```

Inspect document counts, value distributions, and sample documents. A query preview confirms the selection scope, but does not execute the script on documents. You still must test the script on a test index.

After validating on staging, you can run a bounded batch:

```http
POST /orders/_update_by_query?conflicts=abort
{
  "max_docs": 100,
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
            "discount_applied": false
          }
        }
      ]
    }
  },
  "script": {
    "lang": "painless",
    "source": """
      if (ctx._source.containsKey('price') == false || ctx._source.price == null) {
        ctx.op = 'noop';
      } else {
        ctx._source.discounted_price =
          ctx._source.price * (1.0 - params.discount_rate);
        ctx._source.discount_applied = true;
      }
    """,
    "params": {
      "discount_rate": 0.10
    }
  }
}
```

`max_docs` limits how many documents are processed; it is not a dry-run mode. `conflicts=abort` is the default behavior and halts the task upon encountering a version conflict. Use `conflicts=proceed` only when business requirements allow skipping conflicting documents and a follow-up handling process exists.

Update by Query processes in batches. If a later batch fails, earlier successful updates remain persisted; the entire request does not roll back as a single transaction. Consider snapshots/backups, staging verification, and recovery plans before running across large datasets.

## 16. Testing Optimistic Concurrency When Updating a Single Document

The Update API supports `if_seq_no` and `if_primary_term`. These two values ensure a document is updated only if it has not been modified since the application read it.

Read the document and extract `_seq_no` and `_primary_term`:

```http
GET /orders-script-test/_doc/order-001
```

Then pass both returned values as query parameters:

```http
POST /orders-script-test/_update/order-001?if_seq_no=SEQ_NO_VALUE&if_primary_term=PRIMARY_TERM_VALUE
{
  "script": {
    "source": "ctx._source.status = params.next_status",
    "params": {
      "next_status": "approved"
    }
  }
}
```

Replace the placeholders with actual values from the `GET` response. If the document has changed, Elasticsearch returns a version conflict instead of applying the update over stale data.

This mechanism does not replace logic testing. It protects consistency when multiple processes update the same document concurrently.

## 17. Testing Scripts on Boundary Data

A useful test suite should cover at least these categories:

| Data Category | Example | What to Verify |
|---|---|---|
| Normal | Complete fields, right types | Result matches formula. |
| Missing field | Missing `price` or `popularity` | Never accesses `value` when field is empty. |
| Null | Source contains `null` | Fallback or noop branch behaves properly. |
| Empty | Empty list | Never assumes a first element exists. |
| Multi-valued | Field holds multiple values | Explicitly handles first element vs. all values. |
| Numeric boundaries | 0, negative, very large numbers | No division by 0, `NaN`, `Infinity`, or overflow. |
| Time boundaries | Exact start/end timestamps | Explicit timezone and inclusive/exclusive handling. |
| Unexpected types | String instead of number | Mappings and source data stay consistent. |
| Repeated runs | Re-running script on already-processed docs | Does not add, subtract, or multiply twice unintentionally. |

For update scripts, verify both before and after `_source`. For score scripts, inspect scores of representative documents and ranking order, not just a single returned script value.

## 18. Evaluating Ranking Scripts and Explaining Scores

After verifying in the `score` context, run the query against a test dataset and enable `explain` when analysis is needed:

```http
GET /products-test/_search
{
  "explain": true,
  "query": {
    "script_score": {
      "query": {
        "match": {
          "title": "máy lọc không khí"
        }
      },
      "script": {
        "source": """
          double baseScore = _score;
          double popularity = doc['popularity'].size() == 0
            ? 0.0
            : doc['popularity'].value;
          return baseScore * (1.0 + popularity / params.max_popularity);
        """,
        "params": {
          "max_popularity": 10.0
        }
      }
    }
  }
}
```

Compare:

- Which documents the sub-query selected.
- Initial BM25 scores in `_score`.
- Field values used for boosting.
- Final scores after script execution.
- Which documents changed rank and why.

If one document ranks at the top solely due to an extreme `popularity` value, check capping and field normalization. Ranking should serve search goals rather than allowing one signal to overwhelm all others.

## 19. Performance and Script Caching

Elasticsearch caches compiled scripts to avoid recompiling identical sources across executions. Keep sources stable and pass varying values via `params`.

Do:

- Reuse the same script source across requests.
- Pass thresholds, rates, or weights through `params`.
- Narrow the document set using queries/filters before running script scores.
- Avoid large loops and costly per-document operations.
- Prefer built-in queries, field value factors, or decay functions when they satisfy business needs.
- Measure latency and CPU on representative data.

Do not generate a new `source` string for every user value. That increases script compilations and degrades cache efficiency.

Good example:

```json
{
  "script": {
    "source": "doc['price'].value * params.factor",
    "params": {
      "factor": 1.1
    }
  }
}
```

Poor example:

```text
source = "doc['price'].value * 1.1"
source = "doc['price'].value * 1.2"
source = "doc['price'].value * 1.3"
```

Keeping `source` fixed and varying `factor` via `params` allows reusing the compiled script.

## 20. Security When Testing and Deploying Scripts

Painless has a sandbox and API allowlists, yet that does not make every script business-safe or cheap.

Principles:

- Never accept arbitrary raw Painless source from end users.
- Allow only reviewed templates/scripts.
- Pass data via `params`; never concatenate input strings into source.
- Restrict index write permissions for accounts executing updates.
- Separate read/script-testing permissions from production update permissions.
- Never log tokens, secrets, or personal data inside `params` or logs.
- Check script contexts and allowlists against cluster policies.
- Monitor compile errors, runtime errors, and execution times.

Update scripts can modify or delete documents via `ctx.op`. Score scripts affect rankings visible to users. Review both execution permissions and business outcomes.

## 21. Pre-Production Checklist for Scripts

| Check | Passing Criterion |
|---|---|
| Context | Script tested in the proper context or via compensating integration tests. |
| Mapping | Fields and data types match the script. |
| Missing fields | Explicit handling when fields are absent or have no values. |
| Params | Parameter names, types, and bounds are defined. |
| Numeric results | Cannot produce negative scores, `NaN`, `Infinity`, or division by 0. |
| Update | Executed on a test index and `_source` read back to verify. |
| Bulk update | Scope query previewed with search; script tested on staging. |
| Version conflict | Appropriate `abort`/`proceed` policy and concurrency control in place. |
| Performance | Measured on representative data and candidates/documents bounded. |
| Security | Source never comes directly from users; index permissions scoped. |
| Rollback | Verified snapshot/backup or recovery plan available. |
| Observability | Errors, update/noop counts, and latency are tracked. |

Never mark a script ready merely because it compiles successfully. Verify logic, context, data, side effects, and execution cost.

## 22. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `Unknown variable [ctx]` | Running an update script in a context without `ctx`. | Use the right Update API or extract pure logic to test with `params`. |
| `Unknown variable [doc]` | Using `doc` in a context without document access. | Pick an appropriate `filter`/`score`/runtime context. |
| `No field found for [x]` | Context index lacks required field mapping. | Inspect the mapping of the index in `context_setup`. |
| Error reading `.value` | Field has no value in the document. | Check `doc['field'].size()` before reading. |
| Script score rejected | Negative score, `NaN`, infinity, or invalid value. | Check data bounds and ensure finite, non-negative scores. |
| Update runs but source unchanged | Script chose `noop` or reassigned the old value. | Inspect `ctx.op`, conditional branches, and update response. |
| Update by query fails mid-way | Version conflict or batch error. | Inspect `failures`; remember earlier successful updates remain persisted. |
| Painless execute returns string | Using `painless_test` context. | Default behavior; other contexts return their own types. |
| Slow script query | Script runs on too many documents or complex source. | Narrow query, use doc values, consider built-in fields/functions. |
| Script compiles continuously | Source varies per request. | Keep source stable; move variations into `params`. |

## 23. Practice Exercises

**Exercise 1 — Context.** Why cannot a script using `ctx._source.price` run unchanged in a score context?

*Answer:* Update context provides `ctx` to mutate source; score context provides `doc`, `params`, and `_score` to read fields and return a score.

**Exercise 2 — Test API.** What is the default context of `_scripts/painless/_execute`, and which variable is available?

*Answer:* `painless_test`; only `params` is available. The result is converted to a string.

**Exercise 3 — Filter.** Why must `doc['stock'].size()` be checked before reading `.value`?

*Answer:* A document may lack a value for the field. Checking size prevents accessing a nonexistent value.

**Exercise 4 — Update.** Does the Painless execute API directly simulate `ctx._source` in the update context?

*Answer:* No. The API currently lists test, filter, score, and runtime field contexts; updates require integration testing on a test index.

**Exercise 5 — Score.** Why can `Math.log(price)` cause `script_score` to fail when `price` equals 0?

*Answer:* The logarithm of 0 is negative infinity. Final scores must be non-negative and finite.

**Exercise 6 — Runtime field.** Is calling `emit(null)` allowed?

*Answer:* No. Skip calling `emit` if the source field has no value.

**Exercise 7 — Bulk update.** Is `max_docs: 10` in `update_by_query` a dry-run?

*Answer:* No. It caps the number of processed documents; those documents are still updated.

**Exercise 8 — Partial failure.** If `update_by_query` fails after some batches succeed, does Elasticsearch roll back everything?

*Answer:* No. Updates that already succeeded remain persisted. A recovery plan is needed before running bulk updates.

**Exercise 9 — Cache.** Why pass discount rates via `params` instead of concatenating them directly into the script source?

*Answer:* Keeping source stable allows reusing compiled scripts and reduces compilation counts.

**Exercise 10 — Ranking.** How can you inspect score components for a result when testing `script_score`?

*Answer:* Run the query with `explain: true` on a test set and compare sub-query scores with post-script scores.

## 24. References

- [Elastic — Run a script API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-scripts-painless-execute): Painless test endpoint, contexts, context setup, and results.
- [Elastic — Painless execute API examples](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-api-examples): test, filter, score, and runtime field contexts; technical preview status.
- [Elastic — Painless contexts](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-contexts): variables and access permissions by context.
- [Elastic — Update context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-update-context): `ctx._source`, `ctx.op`, and update script behavior.
- [Elastic — Update a document](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/update-document): scripted updates, noop, upsert, and optimistic concurrency.
- [Elastic — Update by query API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update-by-query): queries, scripts, `max_docs`, conflicts, batches, and response failures.
- [Elastic — Script score query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-script-score-query): script scores, field access, and non-negative score requirement.
- [Elastic — Debug script score calculation errors](https://www.elastic.co/docs/explore-analyze/scripting/painless-script-score-calculation-errors): `NaN`, `Infinity`, logarithm, and division-by-zero errors.

**Key takeaway:** Identify the proper Painless context before testing. `_scripts/painless/_execute` helps test logic, filters, scores, and runtime fields without writing documents; it does not simulate the update context. Update scripts must be run on an isolated index with `_source` verified afterward. With `_update_by_query`, query previews are not dry-runs, `max_docs` still writes data, and successful batches do not automatically roll back if the request encounters an error.
