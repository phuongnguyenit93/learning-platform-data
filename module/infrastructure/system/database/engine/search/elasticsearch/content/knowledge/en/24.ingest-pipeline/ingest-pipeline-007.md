# Default Pipeline, Final Pipeline, and Invoking Pipelines on Write in Elasticsearch

When an application sends a document to Elasticsearch, the data often needs normalization, metadata enrichment, or validation before being stored. Ingest pipelines allow running those steps directly on the write path. An index can declare a **default pipeline** to process documents automatically when requests do not specify a pipeline, and a **final pipeline** to apply a mandatory last step to every document indexed.

Applications can also specify a particular pipeline in the Index API or Bulk API. When doing so, the specified pipeline replaces the default pipeline for that request; the index's final pipeline still executes afterward. If a specialized pipeline still needs shared normalization steps, invoke the shared pipeline using a `pipeline` processor.

This lesson belongs to the **Ingest pipeline** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module focuses on indexing, full-text search, and document analytics—from mapping, analyzers, Query DSL, and relevance scoring to aggregations and vector search—alongside hands-on shard administration, query optimization, security, backups, and Java/Spring Data Elasticsearch integration. The content centers on the write-time pipeline lifecycle, per-request pipeline selection, roles of default/final pipelines, and testing processing chains.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain ingest pipelines and processors.
2. Distinguish request pipelines, default pipelines, and final pipelines.
3. Describe the processing order when indexing a document.
4. Configure `default_pipeline` and `final_pipeline` on an index.
5. Invoke a specific pipeline in the Index API and Bulk API.
6. Use the `pipeline` processor to reuse shared pipelines.
7. Understand the meaning of `pipeline=_none`.
8. Simulate pipelines using the Ingest Simulate API.
9. Handle processor errors with `on_failure` and inspect per-item errors in bulk responses.
10. Integrate pipelines into Java applications and operate pipelines safely.

## 2. What is an ingest pipeline?

An ingest pipeline is a sequence of processors executed on a document before the document is indexed. Each processor performs a single operation, for example:

- `set`: adds or modifies a field.
- `remove`: deletes a field.
- `rename`: renames a field.
- `lowercase`/`uppercase`: normalizes string casing.
- `convert`: converts data types.
- `date`: parses date-time strings.
- `script`: runs Painless logic on the ingest document.
- `pipeline`: invokes another pipeline.
- `fail`: intentionally stops processing with an error.

The pipeline receives the document, executes processors in declared order, and passes the processed document to indexing. A pipeline can include `if` conditions, `tag` identifiers for processors, `on_failure` for error handling, and ingest metadata for inspecting processing context.

Ingest pipelines are commonly used to normalize multi-source data, populate ingest timestamps, cast types, compute derived fields, and enforce shared rules before storage.

## 3. Three pipeline types to distinguish

| Type | How is it selected? | When does it run? | Can it be replaced/skipped? |
|---|---|---|---|
| Request pipeline | `pipeline` parameter on write request | When the request specifies a pipeline ID | Replaces the default pipeline for that request |
| Default pipeline | `index.default_pipeline` setting | When the request does not specify another pipeline | Can be bypassed via `pipeline=_none` |
| Final pipeline | `index.final_pipeline` setting | After the request or default pipeline when the earlier stage continues successfully | Cannot be overridden or disabled via `pipeline=_none` by the request |

Default and final pipelines are index configurations. Request pipelines are per-write choices. All three are ordinary ingest pipelines; the difference lies in how Elasticsearch selects and invokes them. If a request/default pipeline fails and the error is unhandled, the document is rejected at that stage and the final pipeline does not continue processing it.

### 3.1. Default pipeline

The default pipeline runs when the Index API/Bulk API does not specify a pipeline and the index configures `index.default_pipeline`.

It suits default processing steps needed by most documents in the index, such as normalizing `category`, converting `amount`, or adding `ingested_at`.

### 3.2. Final pipeline

The final pipeline runs after the pipeline selected by the request or the default pipeline. It fits final rules that every document must pass through, such as:

- Setting `schema_version`.
- Validating required fields.
- Normalizing audit metadata.
- Enforcing consistency rules before indexing.

The final pipeline is configured via `index.final_pipeline`. Requests cannot swap out the final pipeline for another pipeline, nor can `pipeline=_none` disable it.

### 3.3. Request pipeline

A request pipeline is passed as a query parameter on a write operation:

- `pipeline=orders-partner-v1` selects that pipeline.
- When a request specifies a pipeline, the default pipeline does not run automatically.
- The final pipeline still runs after the request pipeline if the index configures a final pipeline.

If a specialized pipeline needs shared normalization steps, invoke the shared pipeline from the specialized pipeline using the `pipeline` processor. Do not rely on the default pipeline running automatically before a request pipeline.

## 4. Execution order

Pipeline selection rules can be represented as follows. The final pipeline runs after the previous stage if that stage completes successfully or recovers from errors to allow continuation:

```mermaid
flowchart TD
    A["Index or Bulk request"] --> B{"Request specifies pipeline?"}
    B -- "Yes" --> C["Run request pipeline"]
    B -- "No" --> D{"Index has default_pipeline?"}
    D -- "Yes" --> E["Run default pipeline"]
    D -- "No" --> F["Skip default stage"]
    C --> G{"Index has final_pipeline?"}
    E --> G
    F --> G
    G -- "Yes" --> H["Run final pipeline"]
    G -- "No" --> I["Index document"]
    H --> I
```

Examples:

| Request | Pipeline run before final | Final pipeline |
|---|---|---|
| No `pipeline` param, index has default | Default pipeline | Yes, if configured |
| `pipeline=orders-partner-v1` | Request pipeline `orders-partner-v1` | Yes, if configured |
| `pipeline=_none` | Skips default pipeline | Yes, if configured |
| Index has no default and request specifies none | No pipeline at this stage | Yes, if configured |

If a request pipeline is specified, Elasticsearch does not additionally run the index's default pipeline. This is an important detail when designing source-specific pipelines.

## 5. Preparing the index and sample data

Let's build an `orders` index with order fields:

- `order_id`: order identifier.
- `category`: category.
- `amount`: order amount.
- `ingest_source`: data ingestion source.
- `ingested_at`: ingest timestamp.
- `priority`: priority level.
- `schema_version`: post-processing schema version.

### 5.1. Creating a shared normalization pipeline

The `orders-common-v1` pipeline normalizes `category`, converts `amount` to numeric, and adds the ingest timestamp. It also sets a default `ingest_source` if the document lacks one.

```http
PUT /_ingest/pipeline/orders-common-v1
{
  "description": "Normalize common order fields before indexing",
  "processors": [
    {
      "lowercase": {
        "field": "category",
        "ignore_missing": true,
        "tag": "normalize-category"
      }
    },
    {
      "convert": {
        "field": "amount",
        "type": "double",
        "ignore_missing": true,
        "tag": "convert-amount"
      }
    },
    {
      "set": {
        "field": "ingested_at",
        "value": "{{_ingest.timestamp}}",
        "override": false,
        "tag": "set-ingested-at"
      }
    },
    {
      "set": {
        "field": "ingest_source",
        "value": "default",
        "override": false,
        "tag": "set-default-source"
      }
    }
  ]
}
```

### 5.2. Creating a partner-specific pipeline

The `orders-partner-v1` pipeline invokes the shared pipeline first, then sets the source and assigns `priority` based on `amount`. This is clean composition: the specialized pipeline explicitly calls the shared steps.

```http
PUT /_ingest/pipeline/orders-partner-v1
{
  "description": "Partner-specific order processing with common normalization",
  "processors": [
    {
      "pipeline": {
        "name": "orders-common-v1",
        "tag": "run-common-normalization"
      }
    },
    {
      "set": {
        "field": "ingest_source",
        "value": "partner-api"
      }
    },
    {
      "set": {
        "if": "ctx.amount != null && ctx.amount >= 1000000",
        "field": "priority",
        "value": "high",
        "tag": "mark-high-value-order"
      }
    },
    {
      "set": {
        "if": "ctx.amount == null || ctx.amount < 1000000",
        "field": "priority",
        "value": "normal",
        "tag": "mark-normal-order"
      }
    }
  ]
}
```

The `pipeline` processor invokes another pipeline by name. Processors in the called pipeline execute at the position of the `pipeline` processor in the parent chain; once the sub-pipeline finishes, the parent chain continues to the next processor. Keep dependencies unidirectional and avoid circular calls between pipelines.

### 5.3. Creating a final pipeline

The final pipeline sets `schema_version` and validates required fields. If `order_id` or `amount` is missing, the `fail` processor fails the document index operation.

```http
PUT /_ingest/pipeline/orders-final-v1
{
  "description": "Enforce final order document requirements",
  "processors": [
    {
      "set": {
        "field": "schema_version",
        "value": 1,
        "tag": "set-schema-version"
      }
    },
    {
      "fail": {
        "if": "ctx.order_id == null",
        "message": "order_id is required",
        "tag": "require-order-id"
      }
    },
    {
      "fail": {
        "if": "ctx.amount == null",
        "message": "amount is required",
        "tag": "require-amount"
      }
    }
  ]
}
```

Do not configure `on_failure` to swallow validation errors if the final pipeline's purpose is to reject invalid documents. If the pipeline catches the error and proceeds to indexing, mandatory enforcement is defeated.

### 5.4. Creating an index and attaching default/final pipelines

Create the pipelines first, then create the index with mappings and settings:

```http
PUT /orders
{
  "settings": {
    "index": {
      "default_pipeline": "orders-common-v1",
      "final_pipeline": "orders-final-v1"
    }
  },
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "amount": {
        "type": "double"
      },
      "ingest_source": {
        "type": "keyword"
      },
      "ingested_at": {
        "type": "date"
      },
      "priority": {
        "type": "keyword"
      },
      "schema_version": {
        "type": "integer"
      }
    }
  }
}
```

The index merely references pipeline IDs; the mapping defines the data types of fields after processing.

## 6. Indexing documents without specifying a pipeline

Because the `orders` index has a `default_pipeline`, requests without a `pipeline` parameter run `orders-common-v1`. Then `orders-final-v1` runs to apply the final rules.

```http
PUT /orders/_doc/o-100
{
  "order_id": "o-100",
  "category": "HEADPHONES",
  "amount": "1250000"
}
```

Processing flow:

1. Request does not select a specific pipeline.
2. Elasticsearch chooses the default pipeline `orders-common-v1`.
3. `category` is converted to lowercase.
4. `amount` is converted from string to double.
5. `ingested_at` is populated with the ingest timestamp if absent.
6. `ingest_source` is set to `default` if absent.
7. Final pipeline `orders-final-v1` sets `schema_version` and checks `order_id`/`amount`.
8. The processed document is indexed.

Read the document:

```http
GET /orders/_doc/o-100
```

Fields to verify include `category` as `headphones`, `amount` as numeric, `ingest_source` as `default`, `ingested_at` populated, and `schema_version` equal to `1`.

## 7. Invoking a specific pipeline on write

When a source needs custom processing, the request can specify a pipeline via query parameter.

```http
PUT /orders/_doc/o-200?pipeline=orders-partner-v1
{
  "order_id": "o-200",
  "category": "SPEAKERS",
  "amount": "2500000"
}
```

Processing flow:

1. Request specifies `orders-partner-v1`.
2. Default pipeline `orders-common-v1` does not run automatically.
3. `orders-partner-v1` explicitly calls `orders-common-v1` via the `pipeline` processor.
4. The shared pipeline normalizes `category`, `amount`, and `ingested_at`.
5. The partner pipeline sets `ingest_source` to `partner-api` and `priority` to `high`.
6. Final pipeline `orders-final-v1` still runs.
7. The document is indexed if it passes final checks.

Read the document:

```http
GET /orders/_doc/o-200
```

The result should show `category` as `speakers`, `amount` as numeric, `ingest_source` as `partner-api`, `priority` as `high`, and `schema_version` equal to `1`.

### 7.1. Request pipelines do not automatically inherit the default pipeline

This is a common design pitfall. When calling:

```http
PUT /orders/_doc/o-201?pipeline=orders-partner-v1
{
  "order_id": "o-201",
  "category": "EARBUDS",
  "amount": "450000"
}
```

Elasticsearch runs the specified pipeline in place of the default pipeline. Because `orders-partner-v1` invokes `orders-common-v1`, the document is still normalized. If a custom pipeline failed to invoke the shared pipeline, the `lowercase`, `convert`, and `set ingested_at` steps in the default pipeline would not run.

Therefore, extract shared normalization into a pipeline with a stable name, then call it from specialized pipelines that need that shared logic.

## 8. Invoking pipelines with the Bulk API

The Bulk API can select a single pipeline for the entire request via the `pipeline` query parameter. Every index/create operation in the bulk request uses the specified pipeline, after which the target index's final pipeline still runs if present.

```http
POST /_bulk?pipeline=orders-partner-v1
{"index":{"_index":"orders","_id":"o-301"}}
{"order_id":"o-301","category":"HEADPHONES","amount":"1800000"}
{"index":{"_index":"orders","_id":"o-302"}}
{"order_id":"o-302","category":"EARBUDS","amount":"350000"}
```

This bulk request uses `orders-partner-v1` for the index operations in the request. That pipeline invokes the shared pipeline, then applies custom logic; the final pipeline still executes at the end for each document.

### 8.1. Bulk API and default pipelines

If the Bulk API does not specify a pipeline, each target index can use its own default pipeline. If the Bulk API specifies a pipeline, the request pipeline replaces the default pipelines of the target indices.

In a bulk request writing to multiple indices, be careful when choosing a single shared pipeline: the pipeline may assume fields or mappings that do not exist across all target indices. It is best to keep operations within a bulk request compatible with the chosen pipeline.

### 8.2. Reading bulk results

The Bulk API can return HTTP success for the overall request while individual items fail. Always check:

- `errors`: indicates whether any item failed.
- `items`: status of each operation.
- `error.type` and `error.reason`: error classification and processor/pipeline information.
- `status` of each item.

Never treat HTTP 200 as proof that all documents were indexed successfully.

## 9. Bypassing the default pipeline with _none

The parameter `pipeline=_none` tells Elasticsearch to skip the index's default pipeline for that request:

```http
PUT /orders/_doc/o-400?pipeline=_none
{
  "order_id": "o-400",
  "category": "HEADPHONES",
  "amount": 900000,
  "ingest_source": "manual"
}
```

In this request:

- `orders-common-v1` is skipped.
- `category` is not lowercased by the default pipeline.
- `amount` is not converted by the default pipeline.
- `ingested_at` is not set by the default pipeline.
- `orders-final-v1` still runs, setting `schema_version` and checking required fields.

Because the final pipeline still executes, `pipeline=_none` is not a way to turn off all ingest processing. It only skips the default pipeline.

Allow applications to use `_none` only when genuinely necessary and after understanding which normalization steps are bypassed. If data must conform to a shared schema, restrict bypassing the default pipeline.

## 10. Configuring and updating pipelines on an index

You can view settings:

```http
GET /orders/_settings?include_defaults=true
```

To change the default or final pipeline of an existing index, update index settings per your Elasticsearch version's API and support status:

```http
PUT /orders/_settings
{
  "index": {
    "default_pipeline": "orders-common-v1",
    "final_pipeline": "orders-final-v1"
  }
}
```

Changing the setting only affects subsequent writes. Already-indexed documents do not re-run the pipeline automatically. To reprocess older data, perform an appropriate reindex or update operation after evaluating its impact.

### 10.1. Clearing the default pipeline

You can set `default_pipeline` to `_none` so there is no default pipeline:

```http
PUT /orders/_settings
{
  "index": {
    "default_pipeline": "_none"
  }
}
```

The final pipeline, if still configured, continues to run. Restore `default_pipeline` only when incoming documents require the shared normalization flow again.

## 11. Simulating pipelines before writing

The Ingest Simulate API lets you send test documents through a pipeline without indexing them into the target index.

### 11.1. Simulating the shared pipeline

```http
POST /_ingest/pipeline/orders-common-v1/_simulate?verbose=true
{
  "docs": [
    {
      "_index": "orders",
      "_id": "test-1",
      "_source": {
        "order_id": "test-1",
        "category": "HEADPHONES",
        "amount": "1250000"
      }
    }
  ]
}
```

With `verbose=true`, the response shows results after each processor. Check `category`, `amount`, `ingested_at`, and `ingest_source`.

### 11.2. Simulating the specialized pipeline

```http
POST /_ingest/pipeline/orders-partner-v1/_simulate?verbose=true
{
  "docs": [
    {
      "_index": "orders",
      "_id": "test-2",
      "_source": {
        "order_id": "test-2",
        "category": "SPEAKERS",
        "amount": "2500000"
      }
    }
  ]
}
```

Simulation runs the specified pipeline, including the sub-pipeline `orders-common-v1`. The final output of the specialized pipeline should have `ingest_source` `partner-api` and `priority` `high`.

### 11.3. Pipeline simulation does not automatically run the index's final pipeline

When calling the endpoint to simulate a specific pipeline, the API simulates only that specified pipeline. It does not automatically infer and execute `index.default_pipeline` or `index.final_pipeline` from the target index settings.

Therefore:

- Simulate `orders-common-v1` to verify shared steps.
- Simulate `orders-partner-v1` to verify composition.
- Simulate `orders-final-v1` to verify final validation.
- Use a test index configured with default/final settings to verify the complete end-to-end write path before rollout.

Example simulating the final pipeline:

```http
POST /_ingest/pipeline/orders-final-v1/_simulate?verbose=true
{
  "docs": [
    {
      "_index": "orders",
      "_id": "test-3",
      "_source": {
        "order_id": "test-3",
        "amount": 250000
      }
    }
  ]
}
```

### 11.4. Testing validation failures

Test a document missing `order_id`:

```http
POST /_ingest/pipeline/orders-final-v1/_simulate
{
  "docs": [
    {
      "_source": {
        "amount": 250000
      }
    }
  ]
}
```

The pipeline will report an error from the `fail` processor. This is the expected result because the final pipeline enforces required fields.

## 12. Error handling in pipelines

A processor can fail due to mistyped data, missing fields, script errors, or unmet business rules. By default, errors fail document ingestion. Two common mechanisms exist:

- `ignore_failure`: ignores errors from that processor and continues the pipeline.
- `on_failure`: runs error-handling processors when the current processor fails.

A pipeline can also declare `on_failure` at the pipeline level to handle errors not handled at the processor level.

### 12.1. Using on_failure to attach error metadata

Example pipeline attempting to convert `amount` to `double`. If conversion fails, attach error information to the document:

```http
PUT /_ingest/pipeline/orders-convert-safe-v1
{
  "processors": [
    {
      "convert": {
        "field": "amount",
        "type": "double",
        "tag": "convert-amount",
        "on_failure": [
          {
            "set": {
              "field": "ingest_error",
              "value": "{{ _ingest.on_failure_message }}"
            }
          },
          {
            "set": {
              "field": "ingest_status",
              "value": "needs_review"
            }
          }
        ]
      }
    }
  ]
}
```

When `on_failure` handles the error, the pipeline can continue with subsequent processors. This is appropriate if business rules permit storing the document in a review state. If data must be valid to be indexed, allow the error to propagate or use a `fail` processor in the final pipeline.

### 12.2. Ingest error metadata

Inside `on_failure`, you can reference metadata values such as:

- `_ingest.on_failure_message`.
- `_ingest.on_failure_processor_type`.
- `_ingest.on_failure_processor_tag`.
- `_ingest.on_failure_pipeline`.

Do not store full internal details or sensitive data inside documents unnecessarily. Choose error fields sufficient for operations and tracing.

### 12.3. Pipeline errors in the Bulk API

If a document inside a bulk request encounters an ingest error:

- The corresponding item returns an error.
- Other items can still be processed.
- The bulk response may have `errors=true`.
- The application must inspect every item and decide whether to retry, dead-letter, or raise an error.

Only retry transient errors. Mapping errors, invalid data, or validation failures generally require fixing the data before resubmitting.

## 13. Pipeline management and versioning

Pipelines are cluster resources with IDs. The `PUT` API creates or updates a pipeline under the same ID. Therefore, avoid modifying a pipeline currently shared by multiple applications without testing and change management.

### 13.1. Reading pipelines

```http
GET /_ingest/pipeline/orders-common-v1

GET /_ingest/pipeline/orders-partner-v1

GET /_ingest/pipeline/orders-final-v1
```

### 13.2. Listing pipelines

```http
GET /_ingest/pipeline
```

### 13.3. Versioning pipeline IDs

Use versioned IDs like `orders-common-v1` and `orders-common-v2` to:

- Know which logic an application is using.
- Test new pipelines in parallel.
- Roll back by switching settings or requests back to the old ID.
- Avoid unexpected behavior changes for producers that have not been updated yet.

When introducing a new version:

1. Create the new pipeline.
2. Simulate with both valid and invalid data.
3. Test sub-pipelines and final pipelines.
4. Test on a staging index.
5. Switch requests or settings to the new version.
6. Monitor ingest errors and document outputs.
7. Delete the old version only when no indices or applications depend on it.

### 13.4. Deleting pipelines

```http
DELETE /_ingest/pipeline/orders-common-v1
```

Do not delete a pipeline that is still referenced by `default_pipeline`, `final_pipeline`, or another `pipeline` processor. Check dependencies before deleting.

## 14. Permissions and security

Users who create/manage ingest pipelines need administrative privileges for pipelines and index settings. Applications writing documents need index write privileges and permission to use pipelines according to cluster security settings.

Principles:

- Do not allow untrusted clients to choose arbitrary pipelines if those pipelines could alter data out of scope.
- Do not accept arbitrary Painless `source` from user requests.
- Restrict pipeline management permissions to the appropriate operations team.
- Validate tenants and sensitive fields before indexing.
- Do not treat ingest pipelines as the sole authorization mechanism.
- Avoid writing tokens, personal data, or secrets into `ingest_error`.

Final pipelines are useful for enforcing shared rules at the index tier, yet proper mappings, roles, and access policies are still necessary.

## 15. Performance and operations

Every processor adds work along the ingest path. Long pipelines or heavy scripts can reduce throughput and increase write latency.

### 15.1. Keep processors simple

- Prefer built-in processors for common normalization operations.
- Use `script` only when built-in processors cannot meet requirements.
- Avoid large loops or unnecessary deep nested access.
- Never call external services synchronously for every document.
- Only add fields genuinely needed for search or reporting.

### 15.2. Reusing pipelines

Use the `pipeline` processor to invoke a shared pipeline instead of duplicating the same logic across multiple pipelines. When modifying shared logic, test all dependent pipelines before switching versions.

### 15.3. Monitoring errors and throughput

Monitor:

- Bulk item failure rate.
- Processors/pipelines causing errors.
- Ingest throughput and latency.
- Script processing time.
- Document size after enrichment.
- Percentage of documents marked `needs_review`.

### 15.4. Pipelines do not re-run on older documents

Changing default/final pipelines affects only subsequent writes. To apply new logic to existing documents, use `reindex` or `update-by-query` with an appropriate pipeline design and test on a small dataset first.

## 16. Java API Client and Spring Data Elasticsearch

With the Java API Client, an `IndexRequest` can specify a pipeline using the `.pipeline(...)` builder method. Example:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.IndexResponse;
import java.io.IOException;
import java.util.Map;

public class OrderIngestService {
    private final ElasticsearchClient client;

    public OrderIngestService(ElasticsearchClient client) {
        this.client = client;
    }

    public IndexResponse indexPartnerOrder(
            String orderId,
            Map<String, Object> order) throws IOException {
        return client.index(request -> request
                .index("orders")
                .id(orderId)
                .pipeline("orders-partner-v1")
                .document(order));
    }
}
```

This request specifies `orders-partner-v1`. That pipeline calls `orders-common-v1`; the final pipeline configured on the `orders` index still runs afterward.

If `.pipeline(...)` is omitted, `index.default_pipeline` is used. If you need to skip the default pipeline, specify `.pipeline("_none")`, though the final pipeline still runs.

With Spring Data Elasticsearch, you can use `IndexQuery`/`ElasticsearchOperations` or the version-appropriate API to write documents. If the abstraction does not expose the needed `pipeline` parameter, use the Elasticsearch Java API Client directly for that write operation. Verify that actual outgoing requests carry the intended pipeline ID.

### 16.1. Bulk in applications

When sending bulk requests, select the pipeline at the Bulk request level if all items share one pipeline. If groups of documents require different logic, split into separate bulk requests per pipeline or design an orchestrating pipeline with clear conditions.

After a bulk call, always read item errors instead of relying solely on request exceptions. For ingest failures, preserve the IDs and reasons of failed items for safe reprocessing.

## 17. End-to-end testing workflow

Before rolling a pipeline out to production:

1. Inspect the mapping and confirm output field types.
2. Create the shared pipeline and simulate with valid documents.
3. Simulate specialized pipelines calling the shared pipeline.
4. Simulate the final pipeline with complete documents.
5. Simulate the final pipeline with documents missing required fields.
6. Create a staging index configured with `default_pipeline` and `final_pipeline`.
7. Write a document without specifying a pipeline.
8. Write a document with a request pipeline.
9. Write a document with `pipeline=_none` and confirm the final pipeline still runs.
10. Send a bulk request with multiple items, including one intentionally invalid item.
11. Inspect GET document results and bulk item responses.
12. Measure ingest throughput before and after enabling the pipelines.

Isolate test cases to verify clearly which pipelines executed. Use fields like `ingest_source`, `priority`, and `schema_version` in the lab to observe outcomes.

## 18. Practice exercises

### Exercise 1 — Default pipeline

Create a pipeline normalizing `category`, converting `amount`, and setting `ingested_at`. Attach it as the default pipeline and index a document without a `pipeline` parameter.

**Expected result:** the document is normalized automatically.

### Exercise 2 — Final pipeline

Create a final pipeline setting `schema_version` and failing if `order_id` is missing. Index both a valid document and a document missing `order_id`.

**Expected result:** valid document is indexed; invalid document is rejected.

### Exercise 3 — Request pipeline

Create a partner-specific pipeline and pass it in the Index API. Confirm the default pipeline does not run automatically.

**Expected result:** understand that a request pipeline replaces the default pipeline.

### Exercise 4 — Pipeline processor

Update the partner pipeline to call the common pipeline using the `pipeline` processor.

**Expected result:** reuse shared logic while keeping specialized processing.

### Exercise 5 — pipeline=_none

Index a document with `pipeline=_none`. Verify that the default pipeline is skipped while the final pipeline still runs.

**Expected result:** distinguish skipping the default pipeline from disabling the final pipeline.

### Exercise 6 — Bulk API

Send two documents via the Bulk API with the `pipeline` query parameter. Make one document miss a required field so the final pipeline rejects it.

**Expected result:** inspect `errors` and each item's status.

### Exercise 7 — Simulate

Run simulate on the common, partner, and final pipelines with valid and invalid data.

**Expected result:** inspect every processor without writing data to an index.

### Exercise 8 — Java integration

Write a service indexing partner orders via the Java API Client with a pipeline ID. Try omitting the `pipeline` parameter to observe the default pipeline.

**Expected result:** understand how application requests select pipelines.

## 19. Self-check questions

1. What is an ingest pipeline?
2. What role do processors play?
3. Under what conditions is the default pipeline chosen?
4. When does the final pipeline run?
5. Does a request pipeline replace the default pipeline?
6. Does a request pipeline bypass the final pipeline?
7. What does `pipeline=_none` do?
8. How do you invoke a shared pipeline from a specialized pipeline?
9. Does processor order inside a pipeline matter?
10. Where are `index.default_pipeline` and `index.final_pipeline` configured?
11. Does changing pipeline settings reprocess older documents?
12. Does the Simulate API write documents to an index?
13. Does simulating a specific pipeline automatically run the index's final pipeline?
14. How do `on_failure` and `ignore_failure` differ?
15. Why should final validation not swallow errors?
16. Where does the Bulk API report ingest errors?
17. Why does HTTP 200 not guarantee all bulk items succeeded?
18. How does the `pipeline` processor reduce duplication?
19. How should pipeline IDs be versioned?
20. What cases should be tested before production?

## 20. Key takeaways

The default pipeline runs when a request does not specify another pipeline. A request pipeline replaces the default pipeline for that request. The final pipeline runs after the selected pipeline and cannot be overridden or skipped by a request using `pipeline=_none`. If a specialized pipeline needs shared normalization steps, invoke the shared pipeline via the `pipeline` processor.

Simulate each pipeline before writing, check per-item errors in the Bulk API, version pipeline IDs, and measure ingest costs. Pipeline changes affect only subsequently written documents; applying changes to older data requires a controlled reindex or update process.
