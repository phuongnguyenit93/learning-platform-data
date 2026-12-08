# On_failure, ignore_failure, and Managing Failed Documents

## 1. Why do ingest pipelines need an error-handling strategy?

An ingest pipeline transforms documents before Elasticsearch writes them to an index. A pipeline can parse logs, normalize timestamps, convert data types, split fields, enrich metadata, or drop unnecessary data.

In real-world data, inputs are not always clean:

- A log has a malformed timestamp.
- A required field is missing.
- Content does not match a Grok pattern.
- A numeric value contains invalid characters.
- An enrichment pipeline finds no reference data.
- A processor works for most documents but fails on exceptional records.

Without error handling, a failing document can fail its own write operation. With the Bulk API, other documents in the same request may still succeed, so the application must read each item's result.

Elasticsearch provides three key mechanisms:

- `ignore_failure`: ignores an error from one processor and continues the pipeline.
- Processor-level `on_failure`: runs error-handling processors directly on that processor.
- Pipeline-level `on_failure`: handles errors not yet handled within the pipeline.

These mechanisms serve different goals. This lesson explains how to choose a mechanism, record errors, simulate failure cases, and manage failed documents using quarantine indices or a dead-letter queue (DLQ).

This lesson belongs to the **Ingest pipeline** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module. The module covers document indexing, full-text search, and analytics—from mapping, analyzers, Query DSL, and relevance scoring to aggregations, vector search, shard management, query optimization, security, and Java/Spring Data Elasticsearch integration.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish processor errors, pipeline errors, and document write errors.
2. Choose properly between `ignore_failure` and `on_failure`.
3. Handle errors at the processor scope or across the entire pipeline.
4. Read error metadata inside `_ingest`.
5. Use the Simulate API to test success and failure paths.
6. Analyze per-item errors from the Bulk API.
7. Design a quarantine index or application-layer DLQ.
8. Classify retryable errors versus non-retryable data errors.
9. Avoid infinite retries, duplicate documents, and lost error context.
10. Integrate pipelines and monitor errors with Java/Spring.

## 2. Document processing lifecycle

A document write request can pass through the following stages:

```text
Index / Create / Bulk request
          |
          v
   Select ingest pipeline
          |
          v
     Run processors
          |
    +-----+-------------------+
    |                         |
    v                         v
 Success                 Processor error
    |                         |
    |                 +-------+--------+
    |                 |                |
    |                 v                v
    |            ignore_failure     on_failure
    |                 |                |
    |                 v                v
    |             Continue         Run handler
    |                                  |
    +------------------+---------------+
                       |
                       v
               Mapping / validation
                       |
                       v
                 Write to shard
                       |
                       v
                  Item response
```

The diagram shows that ingest error handling only governs errors raised while running processors. Once the pipeline finishes, the document can still be rejected by mapping validation or shard write errors.

### 2.1. Processor errors

For example, the `convert` processor cannot turn the string `"unknown"` into a numeric type. This is an error during pipeline execution. The processor can:

- Ignore the error using `ignore_failure`.
- Run a local handler using `on_failure`.
- Let the error bubble up to the pipeline so pipeline-level `on_failure` handles it.

### 2.2. Pipeline errors

A pipeline fails when a processor throws an error that is neither ignored nor handled locally, or when the error handler itself fails. Pipeline-level `on_failure` can handle errors not resolved by processor-level handlers.

### 2.3. Post-ingest errors

A document can pass ingestion yet fail at the mapping or shard write step. For example, a `price` field is left as a string by the pipeline while the mapping requires `long`. Mapping errors are not processor errors, so ingest pipeline `on_failure` cannot catch them.

This is a critical boundary when designing a DLQ: you must combine pipeline error handling with checking write results from the Index/Bulk API.

## 3. Three error-handling mechanisms

| Mechanism | Scope | Behavior when processor fails | When to use |
|---|---|---|---|
| `ignore_failure: true` | One processor | Ignores error and continues to next processor | Auxiliary steps, optional data |
| Processor `on_failure` | One processor | Runs local handler and then continues pipeline if handler succeeds | When local fallback or error marking is possible |
| Pipeline `on_failure` | Whole pipeline | Catches processor errors not handled at processor level | Standardizing error metadata, routing/quarantining, or shared fallback |

### 3.1. Decision order

For each processor, decide explicitly:

1. Is the error acceptable?
2. If acceptable, should the document be flagged for tracking?
3. If not acceptable, can it recover using a fallback value?
4. If unrecoverable, should the raw payload be preserved and sent to quarantine/DLQ?

Do not enable `ignore_failure` across the board just to stop the pipeline from reporting errors. Doing so can cause documents missing critical fields to be indexed as valid data.

## 4. Using ignore_failure for non-essential steps

`ignore_failure` takes a boolean value. When set to `true`, errors from that processor are ignored and the pipeline continues to the next processor.

Example parsing an `optional_tag` field. This field is optional, so invalid data can be skipped:

```http
PUT _ingest/pipeline/catalog-optional-tag
{
  "processors": [
    {
      "convert": {
        "tag": "convert-optional-tag",
        "field": "optional_tag",
        "type": "integer",
        "ignore_missing": true,
        "ignore_failure": true
      }
    },
    {
      "set": {
        "field": "ingest.processed",
        "value": true
      }
    }
  ]
}
```

If `optional_tag` is missing, `ignore_missing` makes the processor skip per configuration. If the field has a value yet conversion fails, `ignore_failure` allows the pipeline to continue.

### 4.1. When is it appropriate?

- Secondary enrichment that does not affect core correctness.
- Optional descriptive fields that may be omitted.
- Supplementary normalization that can fail while leaving the document usable.
- Pipelines with other logic to handle or disregard the optional field.

### 4.2. Risks of silent skipping

If a processor fails yet the pipeline still indexes the document:

- The target field may not exist or may retain its original value.
- Downstream queries/aggregations may observe inconsistent data.
- There is no clear sign distinguishing fully processed documents from documents where a step was skipped.

For optional steps whose quality still matters, add flags or counters in the application. If you need to record the failure directly on the document, consider processor-level `on_failure` instead of ignoring silently.

### 4.3. Do not use ignore_failure for required validation

Do not use `ignore_failure` for fields such as tenant ID, document ID, payment status, or mandatory business timestamps if downstream logic depends on them. Let invalid documents fail clearly or route them to quarantine with a reason.

## 5. Using on_failure at the processor level

Processor-level `on_failure` lets you handle errors close to where they occur. Processors inside the handler run when the main processor fails. If the handler finishes, the pipeline can continue with the next processor.

Example turning a conversion failure into a status needing review:

```http
PUT _ingest/pipeline/catalog-price-guard
{
  "processors": [
    {
      "convert": {
        "tag": "convert-price",
        "field": "price",
        "type": "long",
        "on_failure": [
          {
            "set": {
              "field": "ingest.error.message",
              "value": "{{ _ingest.on_failure_message }}"
            }
          },
          {
            "set": {
              "field": "ingest.error.processor",
              "value": "{{ _ingest.on_failure_processor_type }}"
            }
          },
          {
            "set": {
              "field": "ingest.status",
              "value": "needs_review"
            }
          }
        ]
      }
    },
    {
      "set": {
        "field": "ingest.processed",
        "value": true
      }
    }
  ]
}
```

If `convert` succeeds, the processors inside `on_failure` do not run. If `convert` fails, the handler records error details and flags the document. The subsequent `set` processor still runs once the handler succeeds.

### 5.1. Why are tags needed?

`tag` helps identify the processor in error metadata. In large pipelines, multiple processors can share the same type, such as multiple `date` or `convert` processors. Tags like `parse-event-time` or `convert-price` make logs and dashboards easier to analyze.

### 5.2. Fallback values

If a valid default exists, the handler can assign a fallback:

```json
{
  "set": {
    "field": "priority",
    "value": 0
  }
}
```

Use fallbacks only when the default value makes business sense. Never replace an invalid price with `0` or an invalid date with the current timestamp merely to avoid errors.

### 5.3. Handlers can also fail

If a processor inside `on_failure` fails, the pipeline can still fail. Keep handlers short, simple, and reliant on processors with minimal dependence on input data. Avoid calling enrichment or complex parsing inside an error handler if those steps could encounter the same failure.

## 6. Using on_failure at the pipeline level

Pipeline-level `on_failure` serves as a shared handler for processor errors not handled locally.

Example:

```http
PUT _ingest/pipeline/orders-normalize
{
  "processors": [
    {
      "date": {
        "tag": "parse-created-at",
        "field": "created_at",
        "formats": ["ISO8601"]
      }
    },
    {
      "convert": {
        "tag": "convert-total",
        "field": "total",
        "type": "double"
      }
    },
    {
      "set": {
        "field": "ingest.status",
        "value": "processed"
      }
    }
  ],
  "on_failure": [
    {
      "set": {
        "field": "ingest.status",
        "value": "failed"
      }
    },
    {
      "set": {
        "field": "ingest.error.message",
        "value": "{{ _ingest.on_failure_message }}"
      }
    },
    {
      "set": {
        "field": "ingest.error.processor_type",
        "value": "{{ _ingest.on_failure_processor_type }}"
      }
    },
    {
      "set": {
        "field": "ingest.error.processor_tag",
        "value": "{{ _ingest.on_failure_processor_tag }}"
      }
    },
    {
      "set": {
        "field": "ingest.error.pipeline",
        "value": "{{ _ingest.on_failure_pipeline }}"
      }
    }
  ]
}
```

When a processor fails without a local handler or ignore setting, the pipeline-level handler writes the status and error metadata. If the handler succeeds, the document proceeds to indexing. This is a **mark error but keep document in target index** strategy; it is only suitable when the application tolerates failed/quarantined documents inside the same index.

### 6.1. Combining processor-level and pipeline-level handlers

Suppose the price conversion processor has its own handler:

- If `convert` fails, processor-level `on_failure` runs.
- If the local handler succeeds, that error is considered handled; the pipeline continues.
- Pipeline-level `on_failure` catches other errors not handled at the processor level.

This design lets you handle specific optional fields individually while maintaining a centralized place to record general failures.

### 6.2. Pipeline handlers are not transaction rollbacks

Do not assume modifications made to a document before a processor failed will automatically roll back. Design the pipeline so handlers can determine which fields were already created and which are missing. For transformations with significant side effects or critical data, keep a separate raw payload before transforming.

## 7. Reading error metadata in _ingest

Inside an error handler, Elasticsearch provides metadata describing the failure:

| Metadata | Meaning |
|---|---|
| `_ingest.on_failure_message` | Error message |
| `_ingest.on_failure_processor_type` | Type of processor that caused the error |
| `_ingest.on_failure_processor_tag` | Tag of the processor if declared |
| `_ingest.on_failure_pipeline` | Pipeline involved in the error |
| `_ingest.timestamp` | Ingest timestamp |

You can write this metadata into document fields using Mustache templates in a `set` processor. These values are metadata in the ingest context; they are not fields automatically stored in the document after indexing.

### 7.1. Do not confuse metadata with payload

`_ingest.on_failure_message` only exists inside the error-handling context. If you want to search, aggregate, or forward it to a DLQ after indexing, copy the needed values into regular fields such as `ingest.error.message`.

### 7.2. Do not log excessive or overly sensitive error details

Error messages may include part of the input data or field names. Do not store tokens, secrets, passwords, or sensitive payloads inside error messages, logs, or quarantine indices. Restrict read access to error indices and configure appropriate retention policies.

## 8. Choosing post-error behavior

A pipeline can choose one of the following behaviors:

| Behavior | Outcome | When to use |
|---|---|---|
| Ignore | Continues without dedicated error handling | Optional error, safe to skip |
| Mark and continue | Writes status/reason and indexes | Document remains useful but needs review |
| Fallback | Assigns valid default value and continues | When a business-valid fallback exists |
| Quarantine | Routes failed document to separate storage | Do not want invalid data inside the main index |
| Fail request | Fails the item and returns error to caller | Data is required to be valid |

Do not pick a behavior solely to reduce visible error counts. Choose based on post-ingest usability of the data and the risk posed by bad data.

## 9. Testing pipelines with the Simulate API

The Simulate API runs pipelines on sample documents without indexing them. Use it to verify both success and failure cases before attaching a pipeline to production ingestion.

### 9.1. Simulating a stored pipeline

```http
POST _ingest/pipeline/orders-normalize/_simulate?verbose=true
{
  "docs": [
    {
      "_source": {
        "order_id": "o-100",
        "created_at": "2026-05-10T10:00:00Z",
        "total": "125000.50"
      }
    },
    {
      "_source": {
        "order_id": "o-101",
        "created_at": "not-a-date",
        "total": "unknown"
      }
    }
  ]
}
```

`verbose=true` reveals the result after each processor. Check:

- Valid documents have `created_at` and `total` normalized.
- Failed documents have `ingest.status` set to `failed`.
- Error metadata is copied into expected fields.
- Whether the pipeline continues to subsequent processors as intended.

### 9.2. Simulating an inline pipeline

You can pass a pipeline definition directly to test it:

```http
POST _ingest/pipeline/_simulate
{
  "pipeline": {
    "processors": [
      {
        "convert": {
          "tag": "convert-quantity",
          "field": "quantity",
          "type": "integer",
          "on_failure": [
            {
              "set": {
                "field": "ingest.error.message",
                "value": "{{ _ingest.on_failure_message }}"
              }
            }
          ]
        }
      }
    ]
  },
  "docs": [
    {
      "_source": {
        "quantity": "12"
      }
    },
    {
      "_source": {
        "quantity": "twelve"
      }
    }
  ]
}
```

Inline simulation fits well during pipeline design. Once stable, store it with the Put Pipeline API and retest using the stored ID.

### 9.3. Minimum test matrix

| Input | Expectation |
|---|---|
| Valid field | Processor succeeds |
| Missing field with `ignore_missing: true` | Processor is skipped |
| Invalid field with `ignore_failure: true` | Pipeline continues without dedicated handler |
| Invalid field with processor-level `on_failure` | Local handler runs |
| Processor without local handler fails | Pipeline-level handler runs |
| Handler fails | Pipeline/request fails |
| Valid document failing target mapping | Ingest may succeed, indexing step fails |

Simulate tests ingest logic; it does not prove mapping or index writes will succeed. Add integration tests writing to an index with realistic mappings.

## 10. Boundaries of on_failure: ingest, mapping, and storage

`on_failure` does not catch every error in an indexing operation. Distinguish the stages:

| Stage | Example | Caught by ingest on_failure? |
|---|---|---|
| Processor execution | Grok no match, invalid convert, date parse failure | Yes, if not previously ignored/handled |
| Error handler execution | Processor inside `on_failure` also fails | Handler can fail the pipeline |
| Mapping parse | String cannot be parsed as target mapping type | No |
| Shard/write | Primary shard unavailable, disk watermark, or write error | No |
| Request construction | Malformed Bulk NDJSON or missing request metadata | Not a processor error |

Thus, pipeline-level `on_failure` can record parse/transform errors, but it does not replace reading the Bulk response. Applications must inspect every item and handle post-ingest write failures separately.

### 10.1. Default pipeline and final pipeline

An index can configure `index.default_pipeline` to apply a default pipeline. Requests can specify a pipeline explicitly. `index.final_pipeline` runs as the final pipeline per index configuration and cannot be bypassed by requests choosing another pipeline.

When debugging, check which pipelines actually ran and their execution order. Avoid accidentally running the same normalization step twice across default, request-level, and final pipelines.

### 10.2. Preserving the original payload

If a pipeline overwrites source fields before hitting an error, original values can be hard to recover. For critical flows, consider storing raw payloads in the source system or a protected field, while retaining a correlation ID for tracing.

## 11. Quarantining failed documents

Quarantine is a separate storage area for documents that cannot enter the business index in a valid state. The goal is to preserve payloads and error information so operators can fix, analyze, or replay them later.

Two common approaches:

1. A pipeline handler changes the target index to a quarantine index when an ingest processor fails.
2. The application reads Bulk item failures and writes failed records to a separate DLQ.

Both approaches can work together. The second approach also covers post-ingest errors such as mapping or shard write failures.

### 11.1. Routing from pipeline-level on_failure

Example pipeline recording errors and switching the target index:

```http
PUT _ingest/pipeline/orders-route-failure
{
  "processors": [
    {
      "date": {
        "tag": "parse-order-date",
        "field": "created_at",
        "formats": ["ISO8601"]
      }
    },
    {
      "convert": {
        "tag": "convert-order-total",
        "field": "total",
        "type": "double"
      }
    }
  ],
  "on_failure": [
    {
      "set": {
        "field": "ingest.original_index",
        "value": "{{{_index}}}"
      }
    },
    {
      "set": {
        "field": "ingest.failure.message",
        "value": "{{ _ingest.on_failure_message }}"
      }
    },
    {
      "set": {
        "field": "ingest.failure.processor",
        "value": "{{ _ingest.on_failure_processor_type }}"
      }
    },
    {
      "set": {
        "field": "ingest.failure.tag",
        "value": "{{ _ingest.on_failure_processor_tag }}"
      }
    },
    {
      "set": {
        "field": "ingest.failure.pipeline",
        "value": "{{ _ingest.on_failure_pipeline }}"
      }
    },
    {
      "set": {
        "field": "_index",
        "value": "orders-quarantine"
      }
    }
  ]
}
```

When a processor fails and the handler completes, the document is routed to the quarantine index per the assigned target index. Pre-create `orders-quarantine` with an appropriate mapping and grant write permissions to the ingest role. Test changing `_index` on your exact cluster version and pipeline chain.

### 11.2. Quarantine indices need their own mapping

Quarantine often needs to hold heterogeneous payloads. You can use a controlled mapping:

```http
PUT /orders-quarantine
{
  "mappings": {
    "dynamic": true,
    "properties": {
      "ingest": {
        "properties": {
          "original_index": { "type": "keyword" },
          "failure": {
            "properties": {
              "message": { "type": "text" },
              "processor": { "type": "keyword" },
              "tag": { "type": "keyword" },
              "pipeline": { "type": "keyword" }
            }
          }
        }
      },
      "source_event_id": { "type": "keyword" },
      "correlation_id": { "type": "keyword" },
      "failed_at": { "type": "date" }
    }
  }
}
```

For arbitrary payloads, consider storing the raw payload under an appropriately mapped object or in durable object storage and keeping only a reference. Avoid letting failed documents explode into thousands of uncontrolled dynamic fields.

### 11.3. Limitations of pipeline quarantine

Pipeline quarantine only handles errors that enter the handler. If the handler fails, the quarantine index's mapping is incompatible, or the quarantine shard cannot be written, the item still fails. Applications must check Bulk responses and maintain a durable DLQ outside the primary write path for such cases.

## 12. Application-layer dead-letter queue

A DLQ stores items that could not be processed successfully so they can be repaired and replayed later. A DLQ can be a dedicated index, message broker, database, or object storage. Choose storage based on durability, capacity, replayability, and access control.

A DLQ record should contain:

| Field | Meaning |
|---|---|
| `source_system` | Originating system |
| `source_event_id` | Stable ID of the original event |
| `target_index` | Intended destination index |
| `document_id` | Document ID |
| `raw_payload` or `payload_ref` | Original payload or reference |
| `pipeline_id` | Invoked pipeline |
| `pipeline_version` | Version/revision of ingest logic |
| `error_type` | Error classification |
| `error_reason` | Sanitized error details |
| `http_status` | Item status if available |
| `attempt_count` | Number of attempts |
| `first_failed_at` | Timestamp of first failure |
| `last_attempt_at` | Timestamp of most recent attempt |
| `correlation_id` | End-to-end tracing ID |
| `state` | `pending`, `retrying`, `resolved`, or `discarded` |

The DLQ must hold enough details to reconstruct the request, without becoming an unnecessary repository of secrets or sensitive data.

### 12.1. Why is an application-layer DLQ needed?

Pipeline-level `on_failure` can handle processor errors and route to quarantine. However, mapping errors, shard errors, timeouts, or failures writing to the quarantine index itself can happen afterward. The application sees these item errors through the Bulk response.

An application-layer DLQ is the last line of defense ensuring failed items are not lost once the upstream message has been acknowledged.

### 12.2. Processing workflow

```text
Bulk request
    |
    v
Read per-item responses
    |
    +----------------------+
    |                      |
    v                      v
Item succeeded         Item failed
    |                      |
    v                      v
ACK source          Classify error
                           |
              +------------+-----------+
              |                        |
              v                        v
        Retryable                 Permanent
              |                        |
              v                        v
       Bounded retry              Write DLQ
              |                        |
              v                        v
         Succeeded?                Review/fix
              |                        |
              v                        v
          ACK source                 Replay
```

Do not ACK or delete the source message until you know the item was indexed successfully or durably persisted to the DLQ.

## 13. Classifying errors and retry policies

Not every error should be retried.

| Error group | Examples | Action |
|---|---|---|
| Invalid data | Malformed date, unparseable number, missing required field | Do not retry as-is; quarantine/DLQ and fix data |
| Pipeline definition | Misconfigured processor, missing pipeline | Stop retrying, fix configuration, then replay |
| Mapping conflict | String incompatible with field type or object/scalar conflict | Fix mapping or transform, then replay |
| Transient cluster errors | Rejected execution, shard relocation, node unavailable | Retry with backoff and cap |
| Infrastructure/network | Timeout, connection reset, gateway unavailable | Idempotent retry; determine whether write may already have committed |
| Quota/resource | Disk watermark, circuit breaker, full thread pool queue | Throttle rate, fix root cause, then retry |
| Authorization | Expired credentials or missing privileges | Fix credentials/roles; do not retry continuously without changing conditions |

### 13.1. Exponential backoff and jitter

A common retry policy:

```text
delay = min(max_delay, base_delay * 2^attempt) + random_jitter
```

For example, progressively waiting 1s, 2s, 4s, 8s up to a cap. Jitter prevents multiple workers from retrying simultaneously right as the cluster recovers.

Cap the number of retries and retention window. Once limits are exceeded, move to the DLQ for operator review.

### 13.2. Do not retry data errors infinitely

If `created_at` contains `yesterday-ish` while the pipeline only accepts ISO8601, retrying the exact same payload will fail repeatedly. Fix the data or adjust parser logic before replaying.

### 13.3. Handling ambiguous timeouts

When a client times out, the server may have already written the document while the response was lost. Retrying with a random ID can create duplicates. Use stable IDs from the source or an idempotency key; select `index`/`create` semantics matching business rules.

## 14. Bulk API: inspect every single item

The Bulk API processes multiple operations in one request. Some items can succeed while others fail. The HTTP status of the overall request is insufficient to conclude all items succeeded.

Example:

```http
POST /_bulk?pipeline=orders-normalize
{"index":{"_index":"orders","_id":"o-100"}}
{"order_id":"o-100","created_at":"2026-05-10T10:00:00Z","total":"125000.50"}
{"index":{"_index":"orders","_id":"o-101"}}
{"order_id":"o-101","created_at":"not-a-date","total":"unknown"}
{"index":{"_index":"orders","_id":"o-102"}}
{"order_id":"o-102","created_at":"2026-05-11T10:00:00Z","total":"500.00"}
```

Reading the response:

- The top-level `errors` field indicates whether at least one item failed.
- The `items` array contains per-operation results.
- Each item includes `status`, `index`, `id`, and `error` if it failed.
- An item marked by pipeline-level `on_failure` and indexed into quarantine may still appear as a write-level success; check status fields or target index to distinguish valid business data from quarantined documents.

### 14.1. Example response classification

| Item | Result | Action |
|---|---|---|
| `o-100` | Written to `orders` successfully | ACK |
| `o-101` | Unhandled processor failure | Store in DLQ, fix payload/pipeline |
| `o-102` | Written successfully | ACK |

If the pipeline routed `o-101` to quarantine and the quarantine write succeeded, the item response may report success. The application must still read status metadata or the target index to record that this was a quarantined failure document.

### 14.2. Do not check only errors

When `errors` is `true`, iterate over every item to identify which ones failed. Do not blindly resend the entire Bulk request; items that already succeeded would be rewritten or trigger duplicate side effects.

When `errors` is `false`, still verify business status if your pipeline uses a mark-and-continue or quarantine routing strategy.

## 15. Java API Client integration

The Java API Client returns a `BulkResponse` containing an overall error flag and the list of items. Applications should maintain a mapping between source IDs and payloads so the right document can be written to the DLQ.

Example:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.BulkResponse;
import java.io.IOException;
import java.util.List;
import java.util.Map;

public class OrderIngestService {
    private final ElasticsearchClient client;
    private final FailedDocumentStore failedDocumentStore;

    public OrderIngestService(
            ElasticsearchClient client,
            FailedDocumentStore failedDocumentStore) {
        this.client = client;
        this.failedDocumentStore = failedDocumentStore;
    }

    public void ingest(
            List<OrderEvent> events,
            Map<String, OrderEvent> payloadById) throws IOException {

        BulkResponse response = client.bulk(b -> {
            b.pipeline("orders-normalize");
            for (OrderEvent event : events) {
                b.operations(op -> op.index(index -> index
                    .index("orders")
                    .id(event.id())
                    .document(event)
                ));
            }
            return b;
        });

        if (response.errors()) {
            for (var item : response.items()) {
                if (item.error() != null) {
                    OrderEvent original = payloadById.get(item.id());
                    failedDocumentStore.store(
                        item.id(),
                        item.index(),
                        item.status(),
                        item.error().type(),
                        item.error().reason(),
                        original
                    );
                }
            }
        }
    }
}
```

This illustrates a bulk flow. For multi-event batches, build operations from the full batch and retain an ID → original payload map. Ensure DLQ writes are durable before ACKing source messages. If the DLQ itself fails, hold the source message or fall back to another durable store; never drop payloads.

### 15.1. Distinguishing quarantined failures from failed items

If the pipeline routes documents to a quarantine index, the Bulk item may succeed because the document was written to an index. The application must inspect the target index or attached failure status to update quarantine metrics.

If an unhandled processor failure, mapping error, or shard write error fails the item, persist the item to the application DLQ. Do not infer every failure solely from `response.errors()`, nor assume every succeeding item represents valid business data.

## 16. Structuring Spring services and replay workers

In a Spring Boot application, separate responsibilities so the ingest flow and recovery flow can be tested independently:

- `IngestPipelineService`: selects pipelines and dispatches Index/Bulk requests.
- `BulkResponseHandler`: iterates over items and classifies errors.
- `FailedDocumentRepository`: persists the DLQ durably.
- `RetryPolicy`: decides which errors are retryable and defines backoff schedules.
- `ReplayWorker`: reads the DLQ and replays records after pipelines/mappings are fixed.
- `IngestMetrics`: records metrics and correlation IDs.

Example service structure:

```java
@Service
public class FailedDocumentReplayService {
    private final FailedDocumentRepository repository;
    private final RetryPolicy retryPolicy;
    private final OrderIngestService ingestService;

    public FailedDocumentReplayService(
            FailedDocumentRepository repository,
            RetryPolicy retryPolicy,
            OrderIngestService ingestService) {
        this.repository = repository;
        this.retryPolicy = retryPolicy;
        this.ingestService = ingestService;
    }

    public void replayPending() {
        for (FailedDocument failed : repository.findPendingBatch()) {
            if (!retryPolicy.canReplay(failed)) {
                repository.markNeedsReview(failed.id());
                continue;
            }

            try {
                ingestService.replay(failed);
                repository.markResolved(failed.id());
            } catch (Exception error) {
                repository.recordAttempt(
                    failed.id(),
                    error.getClass().getSimpleName(),
                    retryPolicy.nextAttemptAt(failed)
                );
            }
        }
    }
}
```

This skeleton illustrates responsibilities. In production implementations, replay must update attempt counts atomically and use leases/locks or claim states so multiple workers do not process the same record concurrently. Only mark resolved after confirming the target item succeeded or was quarantined per policy.

### 16.1. Pipeline versioning

Pipelines may change after the DLQ has accumulated many documents. Store pipeline ID and version/revision inside DLQ records. When replaying, explicitly decide:

- Use the current pipeline after it has been fixed.
- Use a pipeline version compatible with older events.
- Pass payloads through a migration step before replaying.

Do not blindly replay the entire DLQ through a new pipeline if the source schema has changed without assessing impact.

### 16.2. Idempotency and duplicates

Use stable document IDs or event IDs so replays do not create duplicates. If every retry generates a new ID, the same event can be indexed multiple times.

Distinguish `index` and `create`: `index` overwrites a document with the same ID, whereas `create` fails if the ID already exists. Choose based on business semantics and handle ambiguous timeout outcomes.

## 17. Observing and operating ingest failures

Do not count failed requests alone. Also track success rates, processing times, failing processor types, and DLQ age.

View ingest node statistics:

```http
GET _nodes/stats/ingest
```

Statistics typically include execution count, processing time, current in-flight count, and failure counts per pipeline/processor. Exact structures vary by Elasticsearch version.

### 17.1. Metrics to collect

| Metric | Meaning |
|---|---|
| `ingest_documents_total` | Total documents sent to ingest |
| `ingest_processor_failures_total` | Number of processor failures |
| `ingest_pipeline_failures_total` | Number of pipeline failures |
| `ingest_quarantine_total` | Number of documents routed to quarantine |
| `bulk_item_failures_total` | Number of Bulk items failed after processing |
| `dlq_pending_total` | Number of pending DLQ records |
| `dlq_oldest_age_seconds` | Age of the oldest DLQ record |
| `dlq_replay_attempts_total` | Number of replay attempts |
| `dlq_replay_resolved_total` | Number of recovered records |
| `ingest_latency_seconds` | Ingest processing duration |

These example metric names are application-level names, not default Elasticsearch metric names.

### 17.2. Essential alerts

- Sudden spike in pipeline failure rate.
- Specific processor failing continuously after deploying a new pipeline.
- Pending DLQ count exceeding threshold or oldest age too high.
- Quarantine index growing abnormally.
- Retry rate climbing while resolved rate does not.
- Ingest latency or Bulk item rejections rising.

### 17.3. Traceable logging

Log at minimum:

- Correlation ID and source event ID.
- Document ID and target index.
- Pipeline ID/version.
- Processor type/tag if available.
- Error type and sanitized error reason.
- Attempt count and retry decision.

Do not log full raw payloads if payloads contain PII, secrets, or sensitive business data. Store a reference to a secure vault if investigation is needed.

## 18. Security and lifecycle management for quarantine/DLQ

Quarantine indices and DLQs often hold unnormalized failed payloads. They can contain sensitive or unvalidated data, so protect them just like source data.

- Grant quarantine read privileges only to authorized operations teams.
- Separate DLQ write access from DLQ read access where appropriate.
- Do not grant direct replay permissions to end users.
- Define clear retention and deletion policies.
- Encrypt data per platform requirements.
- Redact secrets and sensitive fields from error messages.
- Audit who views, downloads, edits, or replays records.
- Validate payloads before replaying into business indices.

Do not use quarantine as a long-term archive replacing source systems. Define resolution SLAs, remediation workflows, and audited discard rules.

## 19. Common errors and troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| Pipeline does not stop even though `convert` fails | Processor has `ignore_failure: true` | Check if the error truly needs to fail; remove ignore on required fields. |
| Pipeline-level `on_failure` does not run | Processor was ignored or handled by a local handler | Check configuration on the specific processor and pipeline order. |
| Document indexed yet missing fields | Handler marked and continued, or error was ignored | Define quarantine/review status and exclude from business queries. |
| Error message not saved | `_ingest` metadata was not copied to document fields | Use `set` inside the handler to store needed metadata. |
| `on_failure` handler also fails | Handler depends on missing fields or complex processors | Simplify handler, use stable fields, and test independently. |
| Mapping error bypasses pipeline `on_failure` | Mapping runs after ingest | Read Bulk item errors and handle in application DLQ. |
| Bulk HTTP succeeds yet items fail | Bulk processes operations independently | Check top-level `errors` and each item in `items`. |
| Replay creates duplicates | New ID generated on each retry | Use stable event ID/document ID and idempotent operations. |
| DLQ grows continuously | Permanent data error or wrong pipeline version | Separate permanent/transient errors and fix root cause before replay. |
| Quarantine index also fails | Quarantine mapping, permissions, or shards have issues | Pre-create mapping/permissions, check responses, and keep another durable DLQ. |
| Retries overload the cluster | Multiple workers retry simultaneously | Use exponential backoff, jitter, concurrency limits, and batch sizing. |
| Error logs expose sensitive data | Logged raw payloads or unfiltered error messages | Redact fields, restrict access, and use safe payload references. |

## 20. Pre-release pipeline checklist

**Error-handling design**

- Which processors are allowed to ignore errors?
- Which processors need local handlers?
- Does the pipeline have a catch-all `on_failure`?
- Could the handler itself fail?
- Are raw payloads/correlation IDs preserved?
- Could mark-and-continue documents be queried as valid data?

**Testing**

- Simulated both valid and invalid inputs?
- Enabled verbose mode to inspect each processor?
- Tested processor-level and pipeline-level `on_failure`?
- Tested handler failures?
- Integration tested mapping and shard writes?
- Tested Bulk requests mixing succeeding and failing items?

**Quarantine/DLQ**

- Does the quarantine index have proper mappings and permissions?
- Does the DLQ preserve payload/reference, error type, pipeline version, and correlation ID?
- Are retry limits, backoff, and jitter configured?
- Are replays idempotent?
- Is failure to write to the DLQ store handled?
- Are `pending`/`retrying`/`resolved`/`discarded` states tracked?

**Operations and security**

- Are processor/pipeline failure metrics collected?
- Are alerts set for DLQ backlog and oldest age?
- Could error payloads contain secrets or PII?
- Are read and replay permissions restricted?
- Are retention, auditing, and discard procedures in place?

## 21. Practice exercises and self-check questions

### Exercise 1 — Comparing ignore_failure and on_failure

Create a pipeline converting `quantity` to integer. Send three documents: a valid value, a missing field, and an unconvertible value. Run three variants:

1. No handler configured.
2. Using `ignore_failure`.
3. Using processor-level `on_failure`.

Compare simulation results and explain which fields are retained.

### Exercise 2 — Pipeline-level error handler

Create a pipeline parsing `created_at` and converting `total`. Deliberately break each field. Record `ingest.error.message`, processor type/tag, and pipeline name. Determine which errors are handled locally and which reach the pipeline handler.

### Exercise 3 — Quarantine routing

Create a quarantine index with an appropriate mapping. Use pipeline-level `on_failure` to record metadata and change `_index`. Confirm failed documents land in quarantine while valid documents enter the main index.

### Exercise 4 — Bulk item failures

Send a Bulk request with three items: one succeeding, one unhandled ingest error, and one mapping error. Inspect every item response and store the two failed items in the DLQ. Do not replay the item that already succeeded.

### Exercise 5 — Retries and idempotency

Simulate a transient error and a permanent data error. Design backoff with jitter, a retry cap, and DLQ states. Replay using stable IDs, then verify no duplicates are created.

### Exercise 6 — Monitoring

Collect ingest node stats, quarantine counts, pending DLQ count, and oldest age. Create alerts for rising pipeline failures or aging DLQ backlogs.

### Questions

1. How does `ignore_failure` differ from processor-level `on_failure`?
2. Which errors does pipeline-level `on_failure` catch?
3. Why are mapping errors not caught by ingest `on_failure`?
4. When should mark-and-continue be used?
5. Why should handlers be simple with minimal dependence on input?
6. Are `_ingest.on_failure_*` metadata fields automatically persisted onto the document?
7. How does the Simulate API differ from integration testing against a real index?
8. Why must every Bulk item be inspected?
9. When should documents be routed to a quarantine index?
10. What metadata should a DLQ retain for replay?
11. Which errors should not be retried unchanged?
12. What problems do exponential backoff and jitter solve?
13. Why are stable IDs needed when replaying?
14. How should quarantine/DLQ storage be protected?

## 22. Official references

- [Ingest pipelines](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/ingest-pipelines): pipeline structure and operations.
- [Handling pipeline failures](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/ingest-pipelines#handling-pipeline-failures): `ignore_failure` and `on_failure`.
- [Simulate pipeline API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ingest-simulate): simulating pipelines.
- [Put pipeline API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ingest-put-pipeline): creating and updating pipelines.
- [Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk): processing multiple operations and reading item responses.
- [Ingest node stats](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats): monitoring node statistics including ingest.
- [Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java): Bulk API integration from Java.

**Remember:** `ignore_failure` ignores a single processor's error; processor-level `on_failure` handles errors locally; pipeline-level `on_failure` catches unhandled processor errors. Ingest handlers do not catch mapping or shard-write failures, so inspect every Bulk item. Preserve original payloads, record error metadata, quarantine or DLQ per policy, retry within limits using backoff and jitter, use stable IDs on replay, and protect DLQs like source data.
