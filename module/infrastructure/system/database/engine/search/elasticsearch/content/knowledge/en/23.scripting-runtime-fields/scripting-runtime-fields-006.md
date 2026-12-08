# Weighing Ingest-Time, Query-Time, or Application-Side Computation

## 1. Context and Goal

An Elasticsearch document typically contains raw data such as unit price, quantity, timestamps, status, and descriptive attributes. An application may need derived values like line totals, processing durations, normalized labels, or composite scores. The design question is: should those values be computed when writing documents to the index, on every query, or inside the application before sending the data?

No single location is always best. The decision depends on how the value is used, read/write frequency, rule complexity, consistency requirements, and operational costs.

- **Ingest-time computation:** computed once when a document is indexed and stored as a regular field. Search and aggregations read the materialized value.
- **Query-time computation:** retains raw source data and uses runtime fields or scripts at search time. Flexible when experimenting or when avoiding writing extra fields.
- **Application-side computation:** the backend or worker computes values using business rules and sends the results along with the document. Fits when calculations belong to domain logic or must be reused outside Elasticsearch.

This lesson belongs to the **Scripting and Computed Fields** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, and document analysis—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search—alongside shard administration, query optimization, security, backup, and Java/Spring Data Elasticsearch integration.

After this lesson, you will be able to:

1. Distinguish source values, derived values, and runtime fields.
2. Choose among ingest pipelines, runtime fields, script fields, and application-side computation.
3. Write basic Painless scripts in ingest and runtime contexts.
4. Understand how `runtime_mappings` participate in queries, sorting, and aggregations.
5. Distinguish runtime fields from `script_fields`, which only enrich returned hits.
6. Evaluate CPU, latency, storage, and consistency trade-offs for each option.
7. Design backfill and update strategies for derived values when source data changes.
8. Apply script parameterization and access controls to reduce operational risks.

> **Scope:** Examples use the Elasticsearch REST API and Kibana Dev Tools Console. Specific API syntax or features may vary by version. Test on a practice index and cross-check documentation for your exact version before applying in production.

## 2. Three Computation Timings and Related Concepts

### 2.1. Source values and derived values

Suppose each order document has `unit_price_vnd` and `quantity`. The system needs a `line_total_vnd` field equal to unit price multiplied by quantity.

- `unit_price_vnd` and `quantity` are source data.
- `line_total_vnd` is a derived value.
- The rule `line_total_vnd = unit_price_vnd × quantity` is the computation logic.
- Execution can occur in the application, an ingest pipeline, or a runtime field.

Derived values can be stored in `_source` and indexed like regular fields, or computed solely at query time. Both produce similar results on valid data, but differ in costs and lifecycles.

### 2.2. Quick comparison

| Criterion | Ingest-Time Computation | Query-Time Computation | Application-Side Computation |
|---|---|---|---|
| Timing | When indexing document | When searching | Before sending document or during business processing |
| Result persisted | Yes, as a regular field | Optional; runtime fields do not materialize into the index | Can send results into the document |
| Primary cost | Write/indexing and storage | CPU / search latency | Application CPU and logic synchronization |
| Query/aggregation | Reads indexed field | Runtime fields work in supported queries/aggregations | Reads indexed field if saved by application |
| Rule change agility | Requires updating/reprocessing old data | Can change script per request/mapping | Requires deploying app and updating data |
| Reuse outside Elasticsearch | Yes if field is stored | Low; logic lives inside search | High; domain services can share it |
| Best suited for | Frequently read values, stable rules | Secondary fields, experiments, unbackfilled historical data | Complex business rules needing transactional control |

This table reflects general tendencies. Ingest pipelines still carry write-time processing overhead; runtime fields can remain useful on large datasets if queries filter tightly; applications can compute once and persist fields for fast Elasticsearch querying.

### 2.3. Distinguishing runtime fields, script fields, and script queries

Three concepts are often grouped together as "scripts," yet serve different purposes:

- **Runtime field:** declares a field computed at query time. It can participate in compatible operations such as queries, sorting, and aggregations without storing derived values in the index.
- **`script_fields`:** computes extra values for each returned hit. Values serve only the response and do not become fields for queries or aggregations.
- **Script query:** uses a script expression to determine whether a document matches. This is flexible but can be CPU-intensive; prefer standard queries whenever conditions can be expressed natively.

`runtime_mappings` in a search request declares runtime fields solely for that request. Runtime fields can also be declared in the index mapping for reuse across requests.

### 2.4. Painless and script contexts

Painless is a scripting language built by Elasticsearch for contexts like ingest, runtime fields, script fields, queries, and aggregations. A script running in a specific context has distinct available variables and permitted APIs.

| Context | Commonly Accessed Data | Script Output |
|---|---|---|
| Ingest processor | `ctx` representing the document passing through pipeline | Mutates `ctx` or ingest metadata |
| Runtime field | `doc` reads indexed/doc values; `params` receives arguments | Calls `emit(...)` to emit field values |
| Script field | `doc`, `params` | `return`s extra value for the hit |
| Script query | `doc`, `params` | Returns boolean match/no match |
| Script score | `doc`, `params`, `_score`, and context APIs | Returns score |

Never copy scripts verbatim across contexts. For instance, `ctx` in an ingest processor is not how runtime fields read data; runtime fields use `doc` and `emit`.

## 3. Ingest-Time Computation: Materializing Derived Values

### 3.1. When should you compute at ingest?

Choose ingest-time when the value:

- Is used frequently in filters, range queries, sorting, or aggregations.
- Has a stable formula determinable solely from the document's data.
- Does not depend on query-time state or external runtime state.
- Should be persisted so different clients read the exact same result.
- Can be computed once on write instead of repeatedly per search.

Examples: order line totals, normalized codes, date parts extracted from timestamps, simple labels, or combining attributes into a search key.

If a value depends on live exchange rates, time-bound discount policies, or the logged-in user's permissions, carefully decide who owns the rule and when results are finalized. Values computed at ingest freeze the result at that moment unless documents are updated or reprocessed.

### 3.2. Ingest pipelines and script processors

An ingest pipeline consists of processors executed before a document is indexed. The `script` processor uses Painless to read or mutate the document via `ctx`.

Create a pipeline computing `line_total_vnd` when data is complete:

~~~http
PUT /_ingest/pipeline/order-total-v1
{
  "description": "Compute line total from unit price and quantity",
  "processors": [
    {
      "script": {
        "lang": "painless",
        "source": "if (ctx.containsKey('unit_price_vnd') && ctx.unit_price_vnd != null && ctx.containsKey('quantity') && ctx.quantity != null) { ctx.line_total_vnd = ctx.unit_price_vnd * ctx.quantity; } else { ctx.remove('line_total_vnd'); }"
      }
    }
  ]
}
~~~

The script checks that fields exist and are non-null before multiplying. If data is missing, it removes any stale derived value to avoid retaining an outdated `line_total_vnd`. In production systems, another policy might apply: reject the document, flag invalid data, or record an uncomputed status. Choose an explicit rule and monitor uncomputed document counts.

### 3.3. Attaching a pipeline to an index

You can set `default_pipeline` in index settings so index requests automatically run a default pipeline:

~~~http
PUT /orders_ingest_demo
{
  "settings": {
    "default_pipeline": "order-total-v1"
  },
  "mappings": {
    "properties": {
      "order_id": { "type": "keyword" },
      "unit_price_vnd": { "type": "long" },
      "quantity": { "type": "integer" },
      "line_total_vnd": { "type": "long" },
      "status": { "type": "keyword" }
    }
  }
}
~~~

Or pass `?pipeline=order-total-v1` on index/bulk requests when selecting a pipeline explicitly. Using `default_pipeline` reduces the chance clients forget to invoke the pipeline; since pipelines can change independently of index settings, manage versions and verify during deployments.

### 3.4. Indexing documents and verifying values

~~~http
POST /orders_ingest_demo/_bulk?refresh=wait_for
{ "index": { "_id": "O-1001" } }
{ "order_id": "O-1001", "unit_price_vnd": 100000, "quantity": 2, "status": "paid" }
{ "index": { "_id": "O-1002" } }
{ "order_id": "O-1002", "unit_price_vnd": 250000, "quantity": 1, "status": "paid" }
{ "index": { "_id": "O-1003" } }
{ "order_id": "O-1003", "unit_price_vnd": 50000, "quantity": 4, "status": "pending" }
{ "index": { "_id": "O-1004" } }
{ "order_id": "O-1004", "unit_price_vnd": 120000, "quantity": 3, "status": "paid" }
{ "index": { "_id": "O-1005" } }
{ "order_id": "O-1005", "quantity": 2, "status": "pending" }
~~~

Document `O-1005` lacks `unit_price_vnd`, so the pipeline does not produce `line_total_vnd`. Values computed for the remaining four documents:

| Order | Unit Price (VND) | Quantity | Line Total (VND) |
|---|---:|---:|---:|
| O-1001 | 100.000 | 2 | 200.000 |
| O-1002 | 250.000 | 1 | 250.000 |
| O-1003 | 50.000 | 4 | 200.000 |
| O-1004 | 120.000 | 3 | 360.000 |
| O-1005 | Missing | 2 | Missing |

Verify the document's `_source`:

~~~http
GET /orders_ingest_demo/_doc/O-1001
~~~

The result must contain `line_total_vnd: 200000`. Inspect `O-1005` as well to confirm the derived field is absent.

### 3.5. Benefits and costs of materialization

**Benefits:**

- Queries, sorting, and aggregations read a regular field, usually cheaper than running scripts on every evaluated document.
- Derived values can be shared across multiple applications and reports.
- Custom mappings, validation, and indexing strategies can be configured for the field.
- Computation runs only on write or reprocessing, not repeatedly on every search.

**Costs and responsibilities:**

- Increases `_source` size, doc values, and potentially overall index size.
- Document writes are slower due to pipeline execution.
- When rules change, existing documents do not automatically recalculate.
- Every write/update path must adhere to the same computation pipeline.
- If inputs change without updating the derived field, data becomes stale.

### 3.6. Updating source data and backfilling

Suppose `unit_price_vnd` or `quantity` changes. `line_total_vnd` must be recalculated. Never update only the source field and leave an outdated derived value behind.

Three common strategies exist:

1. The backend resends documents via index requests routed through the pipeline.
2. Run a controlled reprocess/backfill job to read source data, recompute, and rewrite documents through the pipeline.
3. Use `_reindex` with a destination index configured with the pipeline, verify results, then switch the alias.

Before backfilling, determine the source snapshot, incoming write rate, concurrent update handling, retries, and how to avoid overwriting newer data. For large indices, creating a destination index, syncing concurrent changes during backfill, verifying, and swapping aliases is typically preferred. Exact API details and sync mechanisms should be verified against your version and deployment architecture.

## 4. Query-Time Computation: Runtime Fields and Painless

### 4.1. When should you use runtime fields?

Runtime fields fit when testing a derived field prior to materialization, serving select dashboards, querying historical unbackfilled data, or defining a field for a single request. Runtime fields do not persist results in inverted index/doc values like regular fields; the script runs whenever a query needs the value, offering flexibility at the cost of higher CPU and latency.

### 4.2. Declaring a runtime field in a search request

Example creating runtime field `line_total_calc` from `unit_price_vnd` and `quantity`:

~~~http
GET /orders_ingest_demo/_search
{
  "size": 0,
  "runtime_mappings": {
    "line_total_calc": {
      "type": "double",
      "script": {
        "lang": "painless",
        "source": "if (doc.containsKey('unit_price_vnd') && doc['unit_price_vnd'].size() > 0 && doc.containsKey('quantity') && doc['quantity'].size() > 0) { emit(doc['unit_price_vnd'].value * doc['quantity'].value); }"
      }
    }
  },
  "aggs": {
    "calculated_total": {
      "stats": {
        "field": "line_total_calc"
      }
    },
    "missing_calculated_total": {
      "missing": {
        "field": "line_total_calc"
      }
    }
  }
}
~~~

In the runtime context:

- `doc.containsKey('field')` checks whether the field exists in the shard's mapping.
- `doc['field'].size() > 0` checks whether the current document has an indexed value.
- `doc['field'].value` reads the first value; the example assumes each field is single-valued.
- `emit(value)` outputs the value for the runtime field.
- If the condition is unmet, the script skips `emit` and the document has no runtime field value.

With the lab dataset, four orders have both unit price and quantity. `calculated_total.count` equals `4`; sum is `1,010,000` VND; average is `252,500` VND. `O-1005` emits no value because unit price is missing. Runtime fields in `runtime_mappings` apply only to the current request; other requests must redeclare them unless defined in the mapping.

### 4.3. Using runtime fields in queries and aggregations

~~~http
GET /orders_ingest_demo/_search
{
  "size": 0,
  "runtime_mappings": {
    "line_total_calc": {
      "type": "double",
      "script": {
        "source": "if (doc.containsKey('unit_price_vnd') && doc['unit_price_vnd'].size() > 0 && doc.containsKey('quantity') && doc['quantity'].size() > 0) { emit(doc['unit_price_vnd'].value * doc['quantity'].value); }"
      }
    }
  },
  "query": {
    "range": {
      "line_total_calc": {
        "gte": 200000
      }
    }
  },
  "aggs": {
    "total_stats": {
      "stats": {
        "field": "line_total_calc"
      }
    }
  }
}
~~~

Four orders (`O-1001`, `O-1002`, `O-1003`, and `O-1004`) have line totals of `200,000` VND or more; `O-1003` equals the threshold exactly and is included. `total_stats.count` equals `4`. Runtime fields can serve as inputs to queries and aggregations, though Elasticsearch must compute values while evaluating conditions and metrics.

### 4.4. Mapping-level runtime fields

If many requests share a derived field, declare it in the mapping:

~~~http
PUT /orders_runtime_demo
{
  "mappings": {
    "properties": {
      "unit_price_vnd": { "type": "long" },
      "quantity": { "type": "integer" }
    },
    "runtime": {
      "line_total_calc": {
        "type": "double",
        "script": {
          "source": "if (doc.containsKey('unit_price_vnd') && doc['unit_price_vnd'].size() > 0 && doc.containsKey('quantity') && doc['quantity'].size() > 0) { emit(doc['unit_price_vnd'].value * doc['quantity'].value); }"
        }
      }
    }
  }
}
~~~

Mapping-level runtime fields can be reused without repeating scripts in every request. The script and field become part of the mapping contract; review, version, and test them like any other mapping change.

### 4.5. Runtime fields and doc values

Search scripts should generally read `doc['field']` when fields have doc values, especially numeric, `date`, and `keyword` fields. Doc values are columnar structures optimized for field access during search, sorting, and aggregations.

Accessing `_source` inside scripts is usually more expensive because source may need to be loaded and parsed. Only use `_source` when data is unavailable in doc values or original structure is required. For `text`, typically use a `keyword` subfield for aggregations instead of aggregating directly on `text`.

If a query runs across multiple indices with differing mappings, verify field presence per shard/index. `doc.containsKey` avoids accessing unmapped fields; `size()` handles documents lacking values.

### 4.6. Data types and multi-valued fields

The examples above assume unit price and quantity are single-valued. On multi-valued fields, `.value` reads the first value per doc-value semantics, which may not be the intended business value. Do not multiply two arrays positionally unless order and matching lengths are guaranteed. When logic grows complex, compute and store the resulting structure at ingest or in the application.

## 5. Script Fields: Computing Values Solely for Retrieval

### 5.1. When should you use script_fields?

Use `script_fields` when a value only needs to appear in the response of returned hits—for instance, displaying a quick calculation on a detail page or generating a temporary debug label.

~~~http
GET /orders_ingest_demo/_search
{
  "size": 3,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "script_fields": {
    "line_total_preview": {
      "script": {
        "lang": "painless",
        "source": "if (doc.containsKey('unit_price_vnd') && doc['unit_price_vnd'].size() > 0 && doc.containsKey('quantity') && doc['quantity'].size() > 0) { return doc['unit_price_vnd'].value * doc['quantity'].value; } return null;"
      }
    }
  }
}
~~~

Values are returned under `fields.line_total_preview` on each hit. Script fields cannot be used as input fields for queries, sorting, or aggregations within the same request. If those operations are needed, use a runtime field or store a regular field.

### 5.2. A script field is not a runtime field

| Need | Approach |
|---|---|
| Compute field to filter documents | Runtime field or materialized field |
| Compute field to group/aggregate | Runtime field or materialized field |
| Sort by computed value | Runtime field or materialized field |
| Only attach value to response hits | `script_fields` |
| Reuse value across many clients/queries | Materialized field or mapping-level runtime field |

Do not add `script_fields` trying to sidestep declaring a runtime field if queries need to filter by the result. Script fields serve response presentation, not query semantics.

## 6. Application-Side Computation: Placing Logic in the Domain Layer

### 6.1. When should you compute in the application?

Computing in the application fits when the calculation is an official business rule, requires checking permissions or transaction states, depends on data from multiple services, is shared across APIs/events/storage, or demands strict control over rounding, currencies, timezones, taxes, and audit trails.

A line total may be simple, yet an invoice total can involve customer-specific discounts, regional taxes, shipping fees, vouchers, rounding, and effective timestamps. That belongs in application domain logic. Elasticsearch should receive finalized computed results when searching or aggregating on them is required.

### 6.2. Example monetary calculation in Java

For VND stored as integers, use `long` with overflow checks:

~~~java
long lineTotalVnd = Math.multiplyExact(unitPriceVnd, quantity);
~~~

For currencies with decimals, use `BigDecimal` and specify a rounding mode:

~~~java
BigDecimal lineTotal = unitPrice
    .multiply(BigDecimal.valueOf(quantity))
    .setScale(2, RoundingMode.HALF_UP);
~~~

Never use `double` for monetary calculations requiring decimal precision. If Elasticsearch only needs statistics, amounts can be indexed in the smallest unit (minor unit) or at an agreed scale; field names and mappings must clearly document units.

### 6.3. Sending both source data and derived results

The application can precompute and index both:

~~~http
PUT /orders_app_demo/_doc/O-2001
{
  "order_id": "O-2001",
  "unit_price_vnd": 100000,
  "quantity": 2,
  "line_total_vnd": 200000,
  "calculation_version": "order-pricing-v2"
}
~~~

Preserving source data enables auditing and recalculation. `calculation_version` helps trace which rule produced the result. Avoid letting multiple services independently compute the same field under different rule versions; establish a single domain service or unified data contract.

### 6.4. Who owns updates when data changes?

If price or quantity changes, the application must update the derived result within the same write workflow. If logic is shared across multiple writers, version the rules and run reconciliation checks.

If a field depends on external data that changes independently (such as exchange rates), explicitly decide whether it represents a transaction-time snapshot or a live current value. Do not arbitrarily recalculate at search time if those are two distinct business questions.

## 7. How to Choose Where to Compute

### 7.1. Decision matrix by field usage

| Question to Answer | Preferred Choice | Rationale |
|---|---|---|
| Is the value a canonical business rule needed in many places? | Application | Domain layer owns rules and tests |
| Is the value heavily filtered, sorted, or aggregated? | Ingest or application, then materialize | Search reads an indexed field |
| Does the value serve only one query or a rarely used dashboard? | Runtime field | Avoids altering underlying data schema |
| Want to test a formula before backfilling? | Runtime field | Can compare results prior to materialization |
| Only need to attach a number to returned hits? | `script_fields` | Computes only for returned hits |
| Does the value depend on external data or transactions? | Application | Elasticsearch is not a business orchestrator |
| Is the rule stable and computable solely from the document at index time? | Ingest pipeline | Computed once and reused |

A helpful rule of thumb: if a derived value is a core business figure, let the application/domain service own correctness. If the value is a search-oriented attribute, an ingest pipeline can materialize it. If you only need experimentation or ad-hoc queries, a runtime field is a flexible choice.

### 7.2. Decision process

1. Determine whether the derived field needs long-term persistence.
2. Determine whether it participates in filters, sorting, aggregations, or display only.
3. Measure query frequency and document scan counts.
4. Check whether the formula depends on transactions, timestamps, or external data.
5. Choose logic ownership and update policy.
6. Compare results between the canonical formula and derived field on a sample set.
7. Benchmark latency, indexing throughput, storage, and operational cost.
8. Document the formula version and backfill/rollback procedures.

### 7.3. Avoid recomputing the same value across multiple layers

If the application, ingest pipeline, and runtime fields all independently implement `unit_price × quantity`, the three versions can drift whenever one is updated before the others.

Establish one canonical owner of the formula. Other layers should replicate it only for clear purposes, backed by reconciliation tests and explicit versioning. For critical business rules, the application is usually the source of truth; ingest or runtime is merely a mechanism to create search-appropriate representations.

## 8. Performance, Maintainability, and Security

### 8.1. Cost of runtime fields

Runtime cost depends on how many documents the query must inspect, how often the script is invoked, expression complexity, and how many aggregations/sorts reference the field.

To reduce cost:

- Narrow documents with standard queries/filters before applying runtime fields when semantics permit.
- Emit only required values; avoid heavy loops or string operations.
- Prefer `doc`/doc values for numeric, `date`, and `keyword` fields when suitable.
- Avoid chaining nested runtime fields or repeating the same calculation across multiple scripts.
- Request only the `size` of hits needed; avoid `script_fields` over thousands of hits unnecessarily.
- Measure p50/p95 latency and CPU on production-scale data.

Runtime fields can be a solid fit for certain queries, but should not replace materialized fields by default on hot query paths.

### 8.2. Script compilation cache and parameterization

Elasticsearch compiles Painless scripts and caches compiled scripts. When input values vary, pass them via `params` rather than concatenating values into the `source` string. This reuses the source and avoids generating many nearly identical script sources.

Example parameterized script query:

~~~http
GET /orders_ingest_demo/_search
{
  "query": {
    "script": {
      "script": {
        "lang": "painless",
        "source": "doc['unit_price_vnd'].size() > 0 && doc['quantity'].size() > 0 && doc['unit_price_vnd'].value * doc['quantity'].value >= params.minimum_total",
        "params": {
          "minimum_total": 200000
        }
      }
    }
  }
}
~~~

The script query in this example merely illustrates parameter passing; for calculations expressible with a runtime field plus range query or a materialized field, consider those two approaches for clearer intent and better optimization.

Stored scripts centralize source management and allow invocation by ID. They eliminate repeatedly sending source from clients and ease version control; they do not automatically make runtime computation cheaper. You must still measure execution counts and script complexity.

### 8.3. Avoid dynamic scripts from user input

Never concatenate user-supplied text directly into Painless source. Use standard Query DSL and `params` for values. Restrict who can create/update stored scripts and pipelines; grant only necessary permissions.

Painless runs inside a sandbox with per-context allowlists, yet scripts still consume CPU and can slow down searches. Never treat the sandbox as a reason to let anyone submit arbitrary scripts.

### 8.4. Ingest pipelines and data errors

Pipelines can cause index requests to fail if a script throws an error or data has the wrong type. Design explicit error handling:

- Missing fields: omit derived field, attach a status flag, or reject the document.
- `null` values: distinguish `null` from absent fields per business rules.
- Type mismatch / negative values: enforce domain validation.
- Overflow: pick a sufficiently large numeric type or compute in the application with overflow checks.
- Processor failures: inspect Bulk item errors and decide on retry/dead-letter handling.

Do not automatically replace missing data with `0` if `0` carries a different business meaning from "unknown." An omitted field usually reflects missing data more honestly.

### 8.5. Money, time, and precision

- Use integer minor units or `long` for whole-unit currencies like VND.
- Use `BigDecimal` in the application when currencies have fractional parts; specify a rounding mode.
- Never use `double` for monetary calculations requiring decimal precision.
- Standardize timezones and store timestamps according to a clear convention.
- Include units in field names, such as `duration_ms`, `price_vnd`, and `distance_m`.
- Check for overflow and domain bounds before indexing.

### 8.6. Monitoring and change control

Monitor indexing latency, ingest failures, search latency, CPU, script compilation rates/cache behavior, and counts of documents missing derived fields. When modifying scripts or pipelines, version IDs (e.g., `order-total-v2`), test on staging, and plan how historical documents will be handled.

## 9. REST API Lab: Comparing Results Across Three Timings

This lab uses the `orders_ingest_demo` index and `order-total-v1` pipeline created in Section 3. Run requests in Kibana Dev Tools Console. If you have not run the ingest section yet, complete creating the pipeline, index, and bulk load first. Never delete indices containing real data.

### 9.1. Step 1 — Test the pipeline using simulate

~~~http
POST /_ingest/pipeline/order-total-v1/_simulate
{
  "docs": [
    {
      "_source": {
        "order_id": "O-SIM-1",
        "unit_price_vnd": 100000,
        "quantity": 2
      }
    },
    {
      "_source": {
        "order_id": "O-SIM-2",
        "quantity": 2
      }
    }
  ]
}
~~~

The first document must have `line_total_vnd: 200000`; the second document lacks that field. Simulate validates the pipeline without writing documents to an index.

### 9.2. Step 2 — Query and aggregate on the materialized field

~~~http
GET /orders_ingest_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "paid_line_totals": {
      "stats": {
        "field": "line_total_vnd"
      }
    },
    "missing_total": {
      "missing": {
        "field": "line_total_vnd"
      }
    }
  }
}
~~~

In the `paid` group are `O-1001`, `O-1002`, and `O-1004`. Expected result: `count = 3`, `sum = 810,000` VND, `average = 270,000` VND, `missing = 0`. Regular fields allow Elasticsearch to use the mapping and doc values of the indexed field.

### 9.3. Step 3 — Compute the same formula with a runtime field

~~~http
GET /orders_ingest_demo/_search
{
  "size": 0,
  "runtime_mappings": {
    "line_total_calc": {
      "type": "double",
      "script": {
        "source": "if (doc.containsKey('unit_price_vnd') && doc['unit_price_vnd'].size() > 0 && doc.containsKey('quantity') && doc['quantity'].size() > 0) { emit(doc['unit_price_vnd'].value * doc['quantity'].value); }"
      }
    }
  },
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "paid_line_totals": {
      "stats": {
        "field": "line_total_calc"
      }
    },
    "missing_total": {
      "missing": {
        "field": "line_total_calc"
      }
    }
  }
}
~~~

Results must match with `count = 3`, `sum = 810,000` VND, and `average = 270,000` VND. Both approaches produce identical values on this sample, but the runtime field recalculates at search time. On large indices, measure latency and CPU differences instead of extrapolating performance from a small lab.

### 9.4. Step 4 — Use script_fields for response only

~~~http
GET /orders_ingest_demo/_search
{
  "size": 3,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "script_fields": {
    "line_total_preview": {
      "script": {
        "lang": "painless",
        "source": "if (doc.containsKey('unit_price_vnd') && doc['unit_price_vnd'].size() > 0 && doc.containsKey('quantity') && doc['quantity'].size() > 0) { return doc['unit_price_vnd'].value * doc['quantity'].value; } return null;"
      }
    }
  }
}
~~~

Compare `fields.line_total_preview` with `_source.line_total_vnd` on each hit. Script fields only enrich the response and cannot participate in filters or aggregations.

### 9.5. Step 5 — Compare results and record observations

| Method | Value for O-1001 | Can Filter/Aggregate? | Stored as Regular Field? |
|---|---:|---|---|
| Ingest pipeline | 200.000 | Yes | Yes |
| Runtime field | 200.000 | Yes, per runtime field support | No |
| Script field | 200.000 in response | No | No |
| Application | 200.000 | Yes if field is sent to index | Yes if application persists it |

Record query latency, indexing latency, CPU, Bulk errors, and counts of documents missing data. On small datasets, matching values only confirm sample logic; production decisions require benchmarking and verifying updates/backfills.

## 10. Common Pitfalls and Troubleshooting

### 10.1. Runtime field has no value

**Cause:** source field lacks an indexed value, field is unmapped on an index, script failed to call `emit`, or field name is wrong.

**Fix:** inspect mappings, run an `exists` query on source fields, and check `doc.containsKey` and `doc['field'].size()` before reading `.value`. Confirm the script uses the proper runtime context.

### 10.2. Slow runtime field queries

**Cause:** query evaluates the script over many documents, script contains heavy loops/operations, or multiple aggregations reference the field.

**Fix:** narrow query scope with standard filters, simplify the script, benchmark on production-like data, and consider materializing the field if the query runs frequently.

### 10.3. Runtime value differs from stored field

**Cause:** two formulas differ in version, one handles `null`/multi-values differently from the other, or source data changed without updating the derived field.

**Fix:** compare identical document IDs on the same source snapshot; version formulas; test `null`, missing, zero, negative values, and overflow; run reconciliation before migrating to materialized fields.

### 10.4. Pipeline does not create derived field

**Cause:** index request did not execute the expected pipeline, wrong `default_pipeline`, script error, or document lacked input fields.

**Fix:** verify pipeline ID and index settings; call simulate; inspect per-item errors in Bulk responses; inspect `_source` after indexing. Do not look only at the overall HTTP status of a Bulk request.

### 10.5. Derived field becomes stale after updates

**Cause:** update paths bypassed the computation logic or a writer updated only source fields.

**Fix:** standardize write paths; recalculate in the application or route documents through the pipeline via supported APIs; run controlled backfills on historical data. Reconcile derived fields against the formula on a sample.

### 10.6. Scripts compile repeatedly or too many distinct sources

**Cause:** application builds dynamic sources by concatenating values into script strings.

**Fix:** keep source stable, pass variables via `params`, use stored scripts for centralized management, and monitor script compilation/cache metrics.

### 10.7. Script field cannot filter documents

**Cause:** `script_fields` computes values only for returned hits post-query; it does not create a queryable field.

**Fix:** move logic to `runtime_mappings` or materialize the field into the index.

### 10.8. Wrong monetary amounts from precision or rounding

**Cause:** using floating point for currency, inconsistent minor units, rounding modes, or currency scales.

**Fix:** compute in the application using integers/`BigDecimal`, define a rounding policy, and store values in a consistent unit/scale.

## 11. Self-Check Exercises

### Exercise 1 — Choosing where to compute line total

A store has 20 million orders. A dashboard continuously filters and aggregates by line total; the formula is simply unit price times quantity.

**Answer:** Compute and materialize at ingest or in the application, storing a numeric field. A runtime field can validate the formula, but recomputing over millions of documents per query is rarely optimal for hot query paths.

### Exercise 2 — Only displaying a secondary value

A detail page only displays a secondary calculation for three returned hits; no filtering or grouping on that value is needed.

**Answer:** `script_fields` can be used. If range queries or aggregations are later needed, migrate to a runtime field or materialize the field.

### Exercise 3 — Historical data lacking derived field

An index already holds many documents and cannot be backfilled immediately. An internal dashboard needs to preview computed values in a few queries.

**Answer:** Declare `runtime_mappings` in the request to test the formula and verify results. Once stabilized and used frequently, consider backfilling as a regular field.

### Exercise 4 — Rules depending on taxes and vouchers

An invoice total depends on delivery address, effective time, customer tier, and vouchers.

**Answer:** Let the application/domain service own the logic because it depends on multiple business inputs and requires auditing. If searching on finalized totals is needed, index the computed result and `calculation_version` into Elasticsearch.

### Exercise 5 — Why don't stored fields update when the pipeline changes?

A new pipeline version updates the formula, yet old documents still retain old values.

**Answer:** Pipelines only execute on index requests where the pipeline is applied; they do not automatically re-run on existing documents. Controlled reprocessing/backfill or reindexing is required.

### Exercise 6 — Why can't script_fields be used in a range query?

You declared `script_fields.line_total_preview`, then added a `range` query on that field, and found zero documents.

**Answer:** Script fields only attach values to response hits after the query selects documents. Use a runtime field in `runtime_mappings` or materialize the field in the index.

### Exercise 7 — How does missing differ from zero?

An order lacks a unit price; the application substitutes `0` as line total so the pipeline always yields a number.

**Answer:** `0` can mean free or an actual zero value, whereas missing means data is unavailable for calculation. Only use zero if that is a confirmed business rule.

## 12. Pre-Deployment Checklist

- [ ] Distinguished source data from derived values.
- [ ] Identified the owner of the canonical business rule.
- [ ] Checked whether the value requires filtering, sorting, aggregation, or display only.
- [ ] Compared ingest-time, runtime field, and application-side computation.
- [ ] Runtime fields verify field mappings and missing indexed values.
- [ ] Scripts use the right context: `ctx`, `doc`, `emit`, or `return`.
- [ ] Numeric/date/keyword fields are read via doc values where suitable.
- [ ] Multi-valued fields have clear semantics.
- [ ] Explicit policies exist for `null`, missing, zero, wrong types, negative values, and overflow.
- [ ] Scripts use `params` rather than concatenating inputs into source.
- [ ] Untrusted users are blocked from submitting arbitrary Painless sources.
- [ ] Pipeline IDs and scripts are versioned.
- [ ] All write/update paths consistently update derived fields.
- [ ] A backfill/reindex plan exists for historical data.
- [ ] Measured indexing throughput, query latency, CPU, and storage on representative data.
- [ ] Monitored per-item errors in Bulk responses.
- [ ] Reconciled derived fields against canonical formulas.
- [ ] Rollback plans exist for pipeline or mapping changes.

## 13. Key Takeaways

Ingest-time computation suits stable values queried frequently that require efficient filtering, sorting, and aggregations. Runtime fields fit experimentation, querying unbackfilled historical data, or calculations used in select requests; they offer flexibility while paying script cost at search time. `script_fields` only enriches returned hits and does not participate in queries. Application-side computation fits domain logic, transactions, rounding, permissions, and rules spanning multiple data sources.

Pick one canonical owner for each formula, define missing/null and update policies, version scripts/pipelines, test against identical datasets, and benchmark at realistic scale. When a derived value sits on a hot query path, consider materializing it; when only a temporary value is needed, runtime fields avoid modifying source data.

## Official References

- [Elasticsearch — Ingest pipelines](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/ingest-pipelines): pipelines processing documents prior to indexing.
- [Elasticsearch — Script processor](https://www.elastic.co/docs/reference/enrich-processor/script-processor): using Painless to modify documents in ingest pipelines.
- [Elasticsearch — Runtime fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/runtime): declaring query-time computed fields for use in queries/aggregations.
- [Elasticsearch — Painless contexts](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-contexts): variables and APIs available in each script context.
- [Elasticsearch — Script fields](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrieve-selected-fields#script-fields): computing supplementary fields in search responses.
- [Elasticsearch — Painless scripting](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-scripting): the Painless language and usage.
- [Elasticsearch — Default pipeline setting](https://www.elastic.co/docs/reference/elasticsearch/index-settings/default-pipeline): configuring a default pipeline on an index.
- [Elasticsearch — Reindex API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-reindex): creating a destination index from existing data and applying reindex workflows.
