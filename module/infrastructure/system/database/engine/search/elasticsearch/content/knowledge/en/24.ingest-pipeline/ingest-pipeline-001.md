# Pipeline Structure, Processors, and Execution Order

An ingest pipeline is a sequence of document processing steps executed immediately before Elasticsearch indexes a document. Each step is performed by a **processor**; a subsequent processor receives the document modified by the preceding processor. Therefore, the pipeline structure and processor order determine how the final data is stored, how errors are handled, and even the destination index of the document.

A pipeline can normalize field names, convert data types, parse log strings, generate timestamps, enrich reference information, remove temporary fields, or route documents. Pipelines are stored in the cluster state and run on nodes with the `ingest` role. When ingest load is high, dedicated ingest nodes can be separated to reduce resource contention with data nodes.

This lesson belongs to the **Ingest pipeline** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers document indexing and searching, from mapping, analyzers, Query DSL, and relevance scoring to aggregations, vector search, shard management, query optimization, security, backups, and Java/Spring Data Elasticsearch integration.

After this lesson, you will be able to:

1. Explain the position of an ingest pipeline in the write data flow.
2. Read and create a pipeline definition with metadata and a list of processors.
3. Choose processors and order them according to data dependencies.
4. Use `if` conditions, tags, and the `pipeline` processor to organize processing flows.
5. Distinguish `ignore_failure`, `on_failure`, `drop`, `fail`, and `terminate`.
6. Test a pipeline using the Simulate API before indexing data.
7. Combine request pipelines, `index.default_pipeline`, and `index.final_pipeline`.
8. Monitor errors, latency, and ingest performance in real-world environments.

> The REST API examples use Elasticsearch 8.19/9.x syntax. Some newer parameters may differ between versions; refer to the documentation for your exact cluster version.

## 1. Where does an ingest pipeline sit in the write flow?

The pipeline processes a document after Elasticsearch receives the write request and before the document is stored in a shard. A simplified flow:

```mermaid
flowchart TD
    A["Application / Bulk API"] --> B["Select pipeline to apply"]
    B --> C["Ingest node"]
    C --> D["Processor 1"]
    D --> E["Processor 2"]
    E --> F["Next processor"]
    F --> G["Index transformed document"]
    G --> H["Primary shard and replica"]
```

Pipelines are suitable for transformations that need to be performed consistently on the Elasticsearch side:

- Normalizing field names and data formats.
- Parsing logs or JSON payloads into a document structure.
- Converting numeric/date strings into types compatible with the mapping.
- Adding ingest timestamps, metadata, or enrichment data.
- Removing temporary data or data that does not need to be indexed.
- Routing documents to the appropriate index/data stream.

A pipeline does not replace mapping. Processors can transform the source, but the mapping still determines the data types that Elasticsearch indexes. For example, a processor converts `order.total` from the string `"125.50"` to a double; the mapping should declare this field as numeric so range queries and aggregations work properly.

A pipeline also does not replace every ETL layer. Steps that require calling arbitrary external systems, multi-source transaction processing, or long-lived business logic are usually better suited to the application or stream processing layer. Ingest pipelines are optimized for transforming documents during indexing.

### 1.1. Who executes the pipeline?

Only nodes with the `ingest` role execute ingest processors. A cluster must have at least one ingest node. When `node.roles` is not explicitly declared, Elasticsearch assigns the ingest role by default; if you declare the role list manually, keep this role on at least one node so ingest pipelines can run.

For heavy workloads, consider dedicated ingest nodes. However, the `enrich` processor may need to look up data from another index; Elastic recommends placing the ingest role alongside the data role in certain configurations to reduce remote search overhead. Measure the actual workload before separating roles.

## 2. Pipeline definition structure

A basic pipeline looks like this:

```json
{
  "description": "Normalize incoming order documents",
  "version": 1,
  "_meta": {
    "owner": "search-platform",
    "purpose": "normalize-order-events"
  },
  "processors": [
    {
      "set": {
        "field": "event.source",
        "value": "checkout"
      }
    },
    {
      "lowercase": {
        "field": "customer.email"
      }
    }
  ],
  "on_failure": [
    {
      "set": {
        "field": "ingest.error",
        "value": "Pipeline processing failed"
      }
    }
  ]
}
```

Components:

| Component | Role |
|---|---|
| `description` | Describes the pipeline purpose so operators can quickly understand it |
| `version` | Version number managed by the deployment system; Elasticsearch does not automatically validate the meaning of this number |
| `_meta` | Arbitrary metadata, such as owner, ticket, source schema, or release |
| `processors` | List of processors executed sequentially in the declared order |
| `on_failure` | Pipeline-level error handling flow when a failing processor has no local handler |

`processors` is the core component. Each element of the array typically contains exactly one processor along with its configuration. A processor can accept common options such as `if`, `tag`, `description`, `ignore_failure`, and `on_failure`, in addition to its own parameters.

Create or update a pipeline via the API:

```http
PUT _ingest/pipeline/orders-normalize-v1
{
  "description": "Normalize order events before indexing",
  "version": 1,
  "processors": [
    {
      "set": {
        "field": "event.source",
        "value": "checkout"
      }
    },
    {
      "lowercase": {
        "field": "customer.email",
        "ignore_missing": true
      }
    }
  ]
}
```

If successful, Elasticsearch returns:

```json
{
  "acknowledged": true
}
```

Read a stored pipeline:

```http
GET _ingest/pipeline/orders-normalize-v1
```

List pipelines:

```http
GET _ingest/pipeline
```

Delete a pipeline:

```http
DELETE _ingest/pipeline/orders-normalize-v1
```

The pipeline name is an identifier within the cluster. Name it by domain, dataset, or version so operators recognize its purpose; avoid using a generic name like `pipeline1` across multiple data streams.

## 3. Processor order determines the result

Elasticsearch executes the processors in the `processors` array in the exact order they are declared. Each processor receives the current document, modifies it, and passes the result to the next processor.

For example, if the source sends the `customer.email` field with uppercase letters, we must normalize it before using it as a lookup key:

```json
{
  "processors": [
    {
      "lowercase": {
        "field": "customer.email"
      }
    },
    {
      "set": {
        "field": "customer.email_normalized",
        "value": "{{{customer.email}}}"
      }
    }
  ]
}
```

The second processor sees the lowercased value and copies the normalized email to a separate field. If the order were reversed, the normalized field could receive the unnormalized value.

Some common dependencies:

| Earlier step | Later step | Reason |
|---|---|---|
| `json`, `grok`, `dissect` | `rename`, `convert`, `date` | Raw data must be parsed into fields before normalization |
| `rename` | `lowercase`, `trim`, `convert` | Subsequent processors must read the new field name |
| `convert` | Type-dependent logic | Normalized numeric/boolean data is required |
| `date` | `date_index_name` or time-based routing | Parsed timestamp is required |
| `enrich` | `set`, `remove`, or normalization mapping | Enrichment result is needed before selecting fields to keep |
| `remove` | Last processor or end | Do not remove a field still needed by a later processor |

### 3.1. Designing a pipeline in stages

A maintainable order is usually:

1. **Record metadata:** store ingest time, source, or schema version.
2. **Parse:** extract raw strings into structured fields.
3. **Normalize:** rename, lowercase, trim, convert, and standardize formats.
4. **Enrich:** add reference data if needed.
5. **Validate/route:** determine event type, destination index, or data stream.
6. **Clean up data:** remove temporary fields and payloads that do not need to be indexed.

This is an organizational guideline, not a mandatory order enforced by Elasticsearch. The correct order depends on the input data and dependencies between fields.

### 3.2. Conditional processors

Processors support the `if` option using a Painless expression to decide whether to run. The expression accesses the document through the `ctx` variable.

```http
PUT _ingest/pipeline/orders-conditional-v1
{
  "processors": [
    {
      "lowercase": {
        "if": "ctx.customer != null && ctx.customer.email != null",
        "field": "customer.email",
        "tag": "normalize-email"
      }
    },
    {
      "convert": {
        "if": "ctx.order != null && ctx.order.total != null",
        "field": "order.total",
        "type": "double",
        "tag": "convert-order-total"
      }
    }
  ]
}
```

Use conditions to handle optional fields without forcing every document to share the exact same structure. `if` expressions must be tested against `null` values, missing fields, and different data types. Do not write overly complex conditions if they can be split into clearer processors.

### 3.3. Tag and description

`tag` attaches a label to a processor; `description` documents the reason for the processing step. Both fields are especially useful when inspecting pipelines, reading errors, or monitoring processors in node stats.

```json
{
  "set": {
    "tag": "set-ingest-source",
    "description": "Record which application sent the event",
    "field": "event.source",
    "value": "checkout"
  }
}
```

Use stable, searchable tags such as `parse-order-date`, `normalize-email`, or `remove-raw-payload`. Do not confuse a processor tag with a document ID or pipeline ID.

## 4. Common processor groups

Elasticsearch provides many built-in processors. Choose small, single-purpose processors and compose them into a testable chain.

| Group | Processors | Purpose |
|---|---|---|
| Set and modify fields | `set`, `append`, `rename`, `remove` | Set, append, rename, or delete fields |
| String normalization | `lowercase`, `uppercase`, `trim`, `gsub` | Normalize casing and characters |
| Type conversion | `convert`, `bytes` | Convert strings to numbers/booleans or byte units |
| Structure parsing | `json`, `csv`, `kv`, `split` | Parse strings into fields/arrays |
| Log parsing | `grok`, `dissect` | Extract message fields by pattern or delimiter |
| Date processing | `date`, `date_index_name` | Parse timestamps and select time-based indices |
| Data enrichment | `enrich`, `geoip`, `user_agent`, `inference` | Attach reference data or run analysis |
| Control flow | `pipeline`, `drop`, `fail`, `reroute`, `terminate` | Call sub-pipelines, drop documents, fail, route, or stop the pipeline |
| Array/logic processing | `foreach`, `script`, `sort` | Process individual elements, custom logic, or sort arrays |

### 4.1. Set, rename, remove, and append

```http
PUT _ingest/pipeline/customer-fields-v1
{
  "processors": [
    {
      "set": {
        "field": "customer.source",
        "value": "web"
      }
    },
    {
      "rename": {
        "if": "ctx.customer != null && ctx.customer.fullName != null",
        "field": "customer.fullName",
        "target_field": "customer.full_name"
      }
    },
    {
      "append": {
        "field": "labels",
        "value": "normalized"
      }
    },
    {
      "remove": {
        "field": "debug_payload",
        "ignore_missing": true
      }
    }
  ]
}
```

`set` assigns the configured value to a field; by default it can overwrite the current value. Set `override: false` when you want to preserve the source value if it already exists. `rename` moves a field to another name; the target field should not conflict with an existing field. `append` adds a value to an array field (or creates an array if needed). `remove` deletes a field; use `ignore_missing` if the field might not exist.

### 4.2. Convert and string normalization

```http
PUT _ingest/pipeline/normalize-product-v1
{
  "processors": [
    {
      "trim": {
        "field": "product.name",
        "ignore_missing": true
      }
    },
    {
      "lowercase": {
        "field": "product.sku",
        "ignore_missing": true
      }
    },
    {
      "convert": {
        "field": "product.price",
        "type": "double",
        "ignore_missing": true
      }
    }
  ]
}
```

`convert` supports converting to types defined by the processor. Conversion fails when the value cannot be represented in the target type. Data must be validated and errors handled explicitly; `ignore_missing` only handles absent fields, not invalid values.

### 4.3. Grok, dissect, and json

- `grok` uses patterns to extract fields from relatively flexible structured strings, such as web server logs.
- `dissect` splits strings by delimiters and field positions, generally lighter than grok when the format is fixed.
- `json` parses a string field containing JSON into a structured object/array.

Choose `dissect` when the input format is stable; choose `grok` when logs have multiple variations with clear patterns; use `json` when the payload is already JSON but sent as a string.

### 4.4. Date processor

`date` parses one or more input formats and writes the result to a target field, commonly `@timestamp`.

```http
PUT _ingest/pipeline/parse-event-date-v1
{
  "processors": [
    {
      "date": {
        "field": "event.time",
        "target_field": "@timestamp",
        "formats": ["ISO8601"],
        "timezone": "UTC"
      }
    }
  ]
}
```

The input field must match one of the declared formats. If the source sends Unix epoch milliseconds, declare the appropriate format such as `UNIX_MS`; do not assume all numeric timestamps are in milliseconds. Verify timezone and formats against real data before indexing.

### 4.5. Enrich and specialized processors

`enrich` looks up data from a prepared enrich policy and adds reference fields to the document—for example, attaching a store name or product category from a key code. Enrich is suitable for reference data that changes infrequently; it should not be used to fetch real-time transactional data.

`geoip` enriches geographic information from an IP address. `user_agent` parses a User-Agent string. `inference` invokes a configured machine learning model to classify or tag data. These processors have their own deployment requirements and costs; benchmark them before putting them into a high-throughput ingest flow.

## 5. End-to-end example: normalizing an order event

Suppose the application sends the document:

```json
{
  "order": {
    "id": "ORD-1001",
    "total": "125.50",
    "created_at": "2026-11-29T08:30:00Z"
  },
  "customer": {
    "name": "  Nguyen Van An  ",
    "email": "AN@example.com"
  },
  "raw_payload": "temporary source payload"
}
```

Pipeline goals:

- Record the time Elasticsearch receives the document into `event.ingested`.
- Normalize the customer name and email.
- Convert the order total to a double.
- Parse the order creation date into `@timestamp`.
- Record dedicated error information if `convert` or `date` fails.
- Keep the pipeline running after errors handled at the processor level.

Create the pipeline:

```http
PUT _ingest/pipeline/orders-normalize-v1
{
  "description": "Normalize order events before indexing",
  "version": 1,
  "processors": [
    {
      "set": {
        "tag": "capture-ingest-time",
        "field": "event.ingested",
        "value": "{{{_ingest.timestamp}}}",
        "override": false
      }
    },
    {
      "trim": {
        "tag": "trim-customer-name",
        "if": "ctx.customer != null && ctx.customer.name != null",
        "field": "customer.name"
      }
    },
    {
      "lowercase": {
        "tag": "normalize-customer-email",
        "if": "ctx.customer != null && ctx.customer.email != null",
        "field": "customer.email"
      }
    },
    {
      "convert": {
        "tag": "convert-order-total",
        "if": "ctx.order != null && ctx.order.total != null",
        "field": "order.total",
        "type": "double",
        "on_failure": [
          {
            "set": {
              "field": "ingest.error.stage",
              "value": "convert-order-total"
            }
          },
          {
            "set": {
              "field": "ingest.error.message",
              "value": "{{{_ingest.on_failure_message}}}"
            }
          }
        ]
      }
    },
    {
      "date": {
        "tag": "parse-order-created-at",
        "if": "ctx.order != null && ctx.order.created_at != null",
        "field": "order.created_at",
        "target_field": "@timestamp",
        "formats": ["ISO8601"],
        "timezone": "UTC",
        "on_failure": [
          {
            "set": {
              "field": "ingest.error.stage",
              "value": "parse-order-created-at"
            }
          },
          {
            "set": {
              "field": "ingest.error.message",
              "value": "{{{_ingest.on_failure_message}}}"
            }
          }
        ]
      }
    },
    {
      "remove": {
        "tag": "remove-raw-payload",
        "field": "raw_payload",
        "ignore_missing": true
      }
    }
  ]
}
```

The `trim` processor is placed before `lowercase` and subsequent steps so normalized values are used consistently. `convert` and `date` have their own handlers: when parsing fails, the pipeline records the stage and message, then continues with the remaining processors. A failing document can still be indexed; the application must decide based on the `ingest.error` field whether to accept the document or move it to a quarantine flow.

Both handlers write to `ingest.error.stage` and `ingest.error.message`; if a document fails at both steps, the later handler overwrites the earlier information. For a production pipeline that needs to retain multiple errors, write each error to a stage-specific field or use an appropriate array structure.

For a valid sample document, the processed source generally looks like this:

```json
{
  "order": {
    "id": "ORD-1001",
    "total": 125.5,
    "created_at": "2026-11-29T08:30:00Z"
  },
  "customer": {
    "name": "Nguyen Van An",
    "email": "an@example.com"
  },
  "event": {
    "ingested": "2026-11-29T..."
  },
  "@timestamp": "2026-11-29T08:30:00Z"
}
```

The actual timestamp of `event.ingested` is generated by Elasticsearch when the request is received. `@timestamp` is the time the event occurred according to the source data. These two timestamps serve different purposes; do not overwrite event time with ingest time if the business needs to measure processing latency.

## 6. Testing pipelines with the Simulate API

You should not wait until writing production data to discover a processor targeting the wrong field or running in the wrong order. The Simulate API executes a pipeline on sample documents and returns the transformed result without indexing the data.

Run a stored pipeline with `verbose=true`:

```http
POST _ingest/pipeline/orders-normalize-v1/_simulate?verbose=true
{
  "docs": [
    {
      "_index": "orders-lab",
      "_id": "1001",
      "_source": {
        "order": {
          "id": "ORD-1001",
          "total": "125.50",
          "created_at": "2026-11-29T08:30:00Z"
        },
        "customer": {
          "name": "  Nguyen Van An  ",
          "email": "AN@example.com"
        },
        "raw_payload": "temporary source payload"
      }
    }
  ]
}
```

`verbose=true` tells the response to include the output of each processor. This helps identify which processor created a field, which modified a value, and which step produced an error. If intermediate output is not needed, omit `verbose=true` for a more compact response.

You can also simulate an inline pipeline without storing it in the cluster:

```http
POST _ingest/pipeline/_simulate
{
  "pipeline": {
    "description": "Temporary normalization test",
    "processors": [
      {
        "trim": {
          "field": "customer.name"
        }
      }
    ]
  },
  "docs": [
    {
      "_source": {
        "customer": {
          "name": "  Nguyen Van An  "
        }
      }
    }
  ]
}
```

### 6.1. Testing both valid and invalid data

A pipeline test suite should cover multiple scenarios:

| Input | What to verify |
|---|---|
| Complete document with valid types | Fields are normalized properly |
| Missing optional field | Conditional processors or `ignore_missing` handle it properly |
| Invalid numeric string | `convert` enters the handler or fails the request as designed |
| Malformed date | `date` enters the handler or rejects the document |
| Field with `null` | `if` condition does not cause an access error |
| Unexpected array/object shape | `foreach`, `json`, `grok`, or script behaves in a controlled way |

Do not test only the final output. Inspect intermediate outputs with verbose mode to verify order and catch unintended field overwrites.

### 6.2. Simulate does not replace integration tests

The Simulate API does not write documents to an index. It is great for verifying processor logic, but it does not prove that the target mapping accepts the entire output, that ingest privileges are configured correctly, or that index templates and default/final pipelines are set up accurately.

After simulating, try indexing a document into a lab index with a production-like mapping. Read the document back to verify data types and the final source.

## 7. Error handling: ignore_failure and on_failure

By default, if a processor encounters an error, the pipeline stops at that step and the document index request fails. Elasticsearch offers three common ways to handle this:

- Ignore the error of a specific processor with `ignore_failure`.
- Run a processor-level handler with `on_failure`.
- Declare a pipeline-level handler to catch errors from processors without their own handler.

### 7.1. ignore_failure

`ignore_failure: true` ignores the error from that processor and continues with the remaining processors. This is suitable when the step is optional and skipping the error does not make the document meaningless.

```http
PUT _ingest/pipeline/orders-tolerant-v1
{
  "processors": [
    {
      "convert": {
        "field": "order.optional_score",
        "type": "double",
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

`ignore_missing` and `ignore_failure` serve different purposes. `ignore_missing` handles missing or `null` fields as supported by the processor; `ignore_failure` handles exceptions thrown during processor execution. Ignoring an error does not automatically record the failure reason, so use it only when losing that step is safe.

### 7.2. Processor-level on_failure

Declare `on_failure` directly inside a processor to handle errors right at that step:

```json
{
  "convert": {
    "field": "order.total",
    "type": "double",
    "on_failure": [
      {
        "set": {
          "field": "ingest.error.stage",
          "value": "convert-order-total"
        }
      },
      {
        "set": {
          "field": "ingest.error.message",
          "value": "{{{_ingest.on_failure_message}}}"
        }
      }
    ]
  }
}
```

The processors inside `on_failure` run sequentially. After the handler completes, Elasticsearch continues with the remaining processors of the pipeline, even if the `on_failure` list is empty. This is an important difference compared to a pipeline-level handler.

Inside a failure handler, metadata is available:

- `_ingest.on_failure_message`: the error message.
- `_ingest.on_failure_processor_type`: the type of processor that caused the error.
- `_ingest.on_failure_processor_tag`: the tag of the processor that caused the error.
- `_ingest.on_failure_pipeline`: the pipeline being processed when the error occurred.

These values are only available inside `on_failure`. You can use Mustache templates to write them into audit fields:

```json
{
  "set": {
    "field": "ingest.error.details",
    "value": "Processor {{{_ingest.on_failure_processor_type}}} ({{{_ingest.on_failure_processor_tag}}}) failed: {{{_ingest.on_failure_message}}}"
  }
}
```

### 7.3. Pipeline-level on_failure

If a failing processor does not declare `on_failure`, Elasticsearch uses the pipeline-level `on_failure` as a fallback. The pipeline-level handler runs sequentially, and then the pipeline does not continue running the remaining processors in the main list.

```http
PUT _ingest/pipeline/orders-strict-v1
{
  "processors": [
    {
      "convert": {
        "field": "order.total",
        "type": "double",
        "tag": "convert-total"
      }
    },
    {
      "date": {
        "field": "order.created_at",
        "target_field": "@timestamp",
        "formats": ["ISO8601"],
        "tag": "parse-created-at"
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
        "value": "{{{_ingest.on_failure_message}}}"
      }
    },
    {
      "set": {
        "field": "ingest.error.processor",
        "value": "{{{_ingest.on_failure_processor_type}}}"
      }
    }
  ]
}
```

If `convert` or `date` fails, the pipeline-level handler records the error status. The final `set` processor in the main list does not run because the main flow stopped at the failing processor. If you need to continue processing after a recoverable error, place `on_failure` on that processor or use `ignore_failure` deliberately.

If the processors in the handler complete, the document can still be indexed with `ingest.status: failed`; the handler only marks the error and does not automatically reject the document. If business rules require rejecting the document, let the exception propagate or intentionally raise an error inside the handler using the `fail` processor.

### 7.4. Distinguishing drop, fail, and terminate

| Processor | Behavior |
|---|---|
| `drop` | Drops the document from ingest without throwing an error |
| `fail` | Throws an exception with a message; the document index operation fails if not caught by a handler |
| `terminate` | Stops the remaining processors of the current pipeline; the document still proceeds to indexing if there are no other errors |

Example of keeping only production environment events:

```json
{
  "drop": {
    "if": "ctx.environment == 'test'"
  }
}
```

Example of rejecting a document missing an order ID:

```json
{
  "fail": {
    "if": "ctx.order == null || ctx.order.id == null",
    "message": "Required order.id is missing"
  }
}
```

Example of stopping the current pipeline when the document has a skip flag:

```json
{
  "terminate": {
    "if": "ctx.skip_enrichment == true",
    "tag": "skip-remaining-processors"
  }
}
```

`terminate` only ends the current pipeline. If the current pipeline was invoked from another pipeline via the `pipeline` processor, the outer calling pipeline can still continue its own processors. `drop` is the choice when you do not want to index the document; `terminate` only skips the remaining steps and lets the document continue through the write flow.

## 8. Calling sub-pipelines and modular pipeline organization

When multiple datasets share normalization steps, split pipelines into smaller pieces and invoke them using the `pipeline` processor.

Example sub-pipeline for normalizing customer information:

```http
PUT _ingest/pipeline/customer-common-v1
{
  "description": "Common customer normalization",
  "processors": [
    {
      "trim": {
        "if": "ctx.customer != null && ctx.customer.name != null",
        "field": "customer.name"
      }
    },
    {
      "lowercase": {
        "if": "ctx.customer != null && ctx.customer.email != null",
        "field": "customer.email"
      }
    }
  ]
}
```

The parent pipeline invokes the sub-pipeline before continuing:

```http
PUT _ingest/pipeline/orders-composed-v1
{
  "description": "Order pipeline composed from reusable pipelines",
  "processors": [
    {
      "pipeline": {
        "name": "customer-common-v1"
      }
    },
    {
      "set": {
        "field": "event.dataset",
        "value": "orders"
      }
    }
  ]
}
```

The `pipeline` processor executes the sub-pipeline right at its declared position. When the sub-pipeline finishes successfully, the parent pipeline continues to the next processor. You can attach `if` to the `pipeline` processor to invoke the sub-pipeline only when the document meets a condition; `ignore_missing_pipeline` can allow ignoring a sub-pipeline that does not yet exist in intentional deployment scenarios.

Modularizing pipelines helps reuse logic, but do not split them too finely to the point where execution order and failure paths become hard to trace. Use meaningful pipeline names and tags on processors in both parent and child pipelines.

## 9. Routing and selecting destination indices

Some pipelines need to send documents to different indices or data streams based on their content. You can use the `reroute` processor or `_index` metadata in appropriate situations.

Example of routing events by dataset:

```http
PUT _ingest/pipeline/route-events-v1
{
  "processors": [
    {
      "reroute": {
        "if": "ctx.event != null && ctx.event.dataset == 'security'",
        "destination": "events-security"
      }
    }
  ]
}
```

`reroute` can route to an explicit destination index/data stream via `destination`, or use `dataset`/`namespace` to route following data stream naming conventions. When this processor runs, the current pipeline stops immediately: remaining processors and the current destination's final pipeline are skipped. If the current pipeline was called from a `pipeline` processor, the outer calling pipeline also stops. The document is processed by the pipeline of the new destination; only one reroute executes per document in a flow. Therefore, configure index templates and pipelines for the new destination and test the final destination as well using the Simulate API.

Another approach is using `set` to modify `_index` metadata inside the pipeline. Be especially cautious because changing the destination index can send the document into a different mapping or lifecycle policy. `index.final_pipeline` is not permitted to modify `_index`; attempting to do so causes the index request to fail.

Do not use routing to bypass tenant isolation or authorization. Destination index values must be determined from trusted server-side logic.

## 10. Application order of request, default, and final pipelines

Elasticsearch has three main ways to select a pipeline for an index operation:

1. **Request pipeline:** specified on the request or in Bulk API action metadata.
2. **Default pipeline:** configured with `index.default_pipeline`, executed when the request does not specify its own pipeline.
3. **Final pipeline:** configured with `index.final_pipeline`, executed after the request/default pipeline unless the flow was ended by a `reroute` processor.

With `index.default_pipeline`, the precedence order for selecting the request-stage pipeline is:

1. `pipeline` in individual Bulk action metadata.
2. The `pipeline` query parameter of the index/bulk request.
3. The index's `index.default_pipeline`.

`_none` in a request disables the default pipeline for that operation. If the index has a final pipeline, the final pipeline still runs after the request/default pipeline. Exception to remember: when a `reroute` processor executes, it stops the current pipeline and skips the original destination's final pipeline; the document continues through the pipelines attached to the new destination.

### 10.1. Configuring default and final pipelines

Create the final pipeline first:

```http
PUT _ingest/pipeline/orders-final-audit-v1
{
  "description": "Apply common audit fields to every order",
  "processors": [
    {
      "set": {
        "field": "ingest.finalized",
        "value": true
      }
    }
  ]
}
```

Then configure settings for the lab index:

```http
PUT /orders_lab
{
  "settings": {
    "index.default_pipeline": "orders-normalize-v1",
    "index.final_pipeline": "orders-final-audit-v1"
  },
  "mappings": {
    "properties": {
      "order": {
        "properties": {
          "id": {"type": "keyword"},
          "total": {"type": "double"},
          "created_at": {"type": "date"}
        }
      },
      "customer": {
        "properties": {
          "name": {"type": "text"},
          "email": {"type": "keyword"}
        }
      },
      "event": {
        "properties": {
          "ingested": {"type": "date"}
        }
      },
      "@timestamp": {"type": "date"},
      "ingest": {
        "properties": {
          "finalized": {"type": "boolean"},
          "error": {"type": "object"}
        }
      }
    }
  }
}
```

In this example, the request does not specify a pipeline, so Elasticsearch runs `orders-normalize-v1` followed by `orders-final-audit-v1`. The `ingest.finalized` field is added in the final step.

### 10.2. Specifying a pipeline in requests and the Bulk API

Call a pipeline directly:

```http
POST /orders_lab/_doc/1001?pipeline=orders-normalize-v1
{
  "order": {
    "id": "ORD-1001",
    "total": "125.50",
    "created_at": "2026-11-29T08:30:00Z"
  },
  "customer": {
    "name": "  Nguyen Van An  ",
    "email": "AN@example.com"
  }
}
```

A Bulk action can also specify its own pipeline:

```http
POST /_bulk
{"index":{"_index":"orders_lab","_id":"1002","pipeline":"orders-normalize-v1"}}
{"order":{"id":"ORD-1002","total":"99.90","created_at":"2026-11-29T09:00:00Z"},"customer":{"name":"Tran Thi B","email":"B@example.com"}}
```

The Bulk body is NDJSON; each action/source must be on its own line and the request must end with a newline. Do not pretty-print individual objects across multiple lines in an NDJSON payload.

If you want to skip the default pipeline for a request:

```http
POST /orders_lab/_doc/1003?pipeline=_none
{
  "order": {
    "id": "ORD-1003",
    "total": "10.00",
    "created_at": "2026-11-29T10:00:00Z"
  }
}
```

If the index has `index.final_pipeline`, the final pipeline is still applied. This illustrates the distinction between a default pipeline that can be overridden and a final pipeline that always runs per index configuration.

### 10.3. Applying pipelines via index templates and data streams

For auto-created indices or data streams, declare `index.default_pipeline` and `index.final_pipeline` in an index template or component template. That way, new backing indices inherit the same configuration on rollover.

Do not attach a pipeline solely to a single backing index if the goal is to apply it across the entire future data stream. Verify which template has the highest precedence and check the final settings of the created index.

## 11. Accessing source, metadata, and ingest metadata

Processors work with three distinct groups of data:

- **Source fields:** document data sent by the application, such as `customer.email` or `order.total`.
- **Document metadata:** values such as `_index`, `_id`, `_routing`, and dynamic templates.
- **Ingest metadata:** internal information of the ingest process, accessed through the `_ingest` namespace.

### 11.1. Reading and writing source fields

You can reference fields using regular paths:

```json
{
  "set": {
    "field": "customer.normalized_email",
    "value": "{{{customer.email}}}"
  }
}
```

You can use the `_source.` prefix in some field paths to distinguish source fields from metadata. Do not confuse a source field whose name starts with `_ingest` with ingest metadata; if the actual source contains this key, use the `_source._ingest` path to access it.

### 11.2. Using the ingest timestamp

Pipelines have default `_ingest.timestamp` metadata, which is the time Elasticsearch receives the index request. You can copy this timestamp into the source for querying and latency measurement:

```http
PUT _ingest/pipeline/add-event-ingested-v1
{
  "processors": [
    {
      "set": {
        "field": "event.ingested",
        "value": "{{{_ingest.timestamp}}}",
        "override": false
      }
    }
  ]
}
```

Ingest metadata is not indexed by default. Only when a processor writes the value to a source field such as `event.ingested` is that field stored with the document and queryable/aggregatable according to its mapping.

### 11.3. Referencing document metadata

Processors can read/write metadata fields such as `_index` and `_routing`. For example, routing can be assigned from a normalized field:

```json
{
  "set": {
    "field": "_routing",
    "value": "{{{customer.id}}}"
  }
}
```

Routing affects the target shard and how documents are queried. Change routing only when the application has designed queries, updates, and deletes consistently with that value. Do not use routing as an access control mechanism.

## 12. Integrating Java and Spring applications

Applications can call the Ingest API to manage pipelines, then send documents via the Index API or Bulk API with configured pipelines. The examples below use Spring `WebClient` to keep the REST requests easy to inspect; in production applications, you can use the Elasticsearch Java API Client matching your server version.

The examples use Java text blocks, requiring Java 15 or newer; modern Spring Boot projects typically run Java 17 or newer.

### 12.1. Creating a pipeline from Java

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

String pipelineJson = """
{
  "description": "Normalize customer email before indexing",
  "processors": [
    {
      "lowercase": {
        "if": "ctx.customer != null && ctx.customer.email != null",
        "field": "customer.email"
      }
    },
    {
      "set": {
        "field": "event.ingested",
        "value": "{{{_ingest.timestamp}}}",
        "override": false
      }
    }
  ]
}
""";

WebClient elasticsearch = WebClient.builder()
    .baseUrl("http://localhost:9200")
    .build();

Mono<String> createPipeline = elasticsearch.put()
    .uri("/_ingest/pipeline/customer-normalize-v1")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(pipelineJson)
    .retrieve()
    .bodyToMono(String.class);
```

This is an illustrative request example. In real applications, configure TLS, credentials, timeouts, retries, and connection pools via centralized configuration; do not hard-code credentials or production URLs in source code.

`Mono` is a lazy publisher: the request is executed only when the publisher is subscribed to or composed into the reactive chain of a controller/service. In a WebFlux application, return the publisher to the caller rather than subscribing directly and losing composability and backpressure.

### 12.2. Indexing documents through a pipeline

```java
String orderJson = """
{
  "order": {
    "id": "ORD-2001",
    "total": "75.00"
  },
  "customer": {
    "email": "BUYER@example.com"
  }
}
""";

Mono<String> indexOrder = elasticsearch.post()
    .uri("/orders_lab/_doc/ORD-2001?pipeline=customer-normalize-v1")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(orderJson)
    .retrieve()
    .bodyToMono(String.class);
```

If `index.default_pipeline` is already configured, the application can send normal index requests without repeating the pipeline ID in every request. With the Bulk API, build valid NDJSON and ensure each action specifies the appropriate pipeline if using per-action pipelines.

### 12.3. Role of Spring Data Elasticsearch

Spring Data Elasticsearch focuses on repositories, entity mapping, and data operations. Ingest pipelines remain an Elasticsearch-side configuration. You can manage pipelines using the Elasticsearch Java API Client or a configured REST client in the application, then use repositories/index operations to write data into indices that have default/final pipelines.

Do not assume entity annotations will automatically generate the entire ingest pipeline. Manage pipeline definitions as versioned deployment artifacts, test them with simulate, and keep them synchronized with mappings and index templates.





## 13. Performance and operations

Every processor adds work to the ingest path. If a pipeline has many parsing, script, or enrich steps, increased CPU and latency can cause a backlog in the write/ingest thread pool.

### 13.1. Processors that require thorough benchmarking

- `grok` with complex patterns can be CPU-intensive; parse only the required fields and test patterns on real data.
- `script` is flexible, but should be used only when built-in processors cannot meet the requirement. Keep scripts short and avoid large loops and unnecessary logic.
- `foreach` has cost proportional to the number of elements in the array/object; bound the input data size.
- `enrich` may need to look up reference data; it is better suited for infrequently changing data and should be benchmarked under realistic load.
- `inference` or model-based processors have their own costs; measure throughput, latency, and resources before placing them in a synchronous pipeline.

Prefer built-in processors like `set`, `rename`, `convert`, `date`, `lowercase`, or `remove` when they meet the requirements. Only add complex parsing/enrichment steps when there is clear business value.

### 13.2. Monitoring ingest nodes and processor statistics

View ingest statistics across nodes:

```http
GET _nodes/stats/ingest
```

The output includes execution counts, failure counts, and processing times per pipeline/processor on each node. Use this to detect processors with high failure rates or abnormal execution times.

List available processors on the cluster:

```http
GET _nodes/ingest?filter_path=nodes.*.ingest.processors
```

If using processors from a plugin, the corresponding plugin must be installed on every node that can execute pipelines. A missing plugin can prevent the pipeline from being created or running on the handling node.

### 13.3. When are dedicated ingest nodes needed?

If ingest consumes high CPU or competes for resources with search/index workloads, consider nodes with a dedicated role:

```yaml
node.roles: [ ingest ]
```

Only use this configuration when the cluster has sufficient required roles on other nodes. If you declare `node.roles` manually, Elasticsearch assigns only the roles listed; omitting the ingest role on all nodes leaves pipelines with nowhere to run.

### 13.4. Pipeline definitions and cluster state

Pipelines are stored in the cluster state and distributed across the cluster. Do not create thousands of nearly identical pipelines if a single shared pipeline with `if` conditions or `pipeline` processors can handle branching. Pipeline updates should be managed like cluster configuration changes and deployed in sync with applications, mappings, and index templates.

## 14. Versioning, security, and deployment

### 14.1. Managing versions and conditional updates

You can attach `version` and `_meta` to a pipeline definition so the deployment system tracks releases, owners, and corresponding schemas. Elasticsearch does not automatically interpret the meaning of the version number inside the pipeline body; it is metadata for governance processes.

When updating, the API supports `if_version` to replace the pipeline only if the current version matches the expected value. This prevents overwriting changes from another deployment system. Read the pipeline back after updating and record the new version in your artifact/configuration management system.

### 14.2. Access permissions

When security is enabled:

- Creating, updating, or deleting a pipeline requires the `manage_pipeline` cluster privilege.
- Simulating a pipeline requires appropriate pipeline read privileges.
- Indexing documents still requires index privileges corresponding to the write operation.
- Do not grant pipeline management privileges to applications whose only job is writing documents unless necessary.

Separating pipeline deployment privileges from runtime ingest privileges reduces the risk of a data-writing application altering cluster-wide processing logic.

### 14.3. Safe deployment workflow

A deployment workflow can follow this order:

1. Manage pipeline definitions in source control.
2. Validate JSON, field names, processors, and order.
3. Run the Simulate API with sample documents covering valid data, missing fields, and malformed formats.
4. Inspect both final and intermediate outputs.
5. Create or update the pipeline in a test environment.
6. Index into a lab index with a production-like mapping.
7. Measure latency and failure rate using representative data.
8. Update index templates and default/final pipelines when needed.
9. Monitor Bulk responses, node ingest stats, and errors after rollout.
10. Have a plan to roll back to the previous pipeline version if outputs are incorrect.

When changing field logic, check the impact on mappings, queries, dashboards, and downstream consumers. A pipeline can cause new documents to differ in schema from older documents in the same index.



## 15. Common errors and troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| Pipeline does not run | Request does not specify a pipeline and the index has no default pipeline | Check query parameters, Bulk metadata, and index settings |
| Default pipeline is skipped | Request specifies another pipeline or `_none` | Check pipeline precedence order |
| Index request reports missing pipeline | Default/final/request pipeline references a wrong ID or pipeline is not deployed yet | Use `GET _ingest/pipeline` and verify rollout order |
| Processor reports missing field | Processor runs before parse/rename step or optional field is missing | Reorder processors, use `if` or `ignore_missing` appropriately |
| Convert fails | Source value cannot be converted to target type | Validate data, use processor-level `on_failure`, or reject |
| Date processor fails | Format/timezone does not match source data | Check actual formats and declare the correct format |
| Field gets overwritten | `set` overrides existing values by default or pipeline runs multiple times | Consider `override: false` and idempotent design |
| Document is dropped without error | A `drop` processor matched a condition | Check processor conditions and tags |
| Subsequent processors do not run | Unhandled error or `terminate` executed | Check `on_failure`, `ignore_failure`, `terminate`, and verbose simulate |
| Pipeline is slow | Heavy grok/script/foreach/enrich or oversized payloads | Profile workload, reduce steps, and check node stats |
| Simulate succeeds but indexing fails | Mapping conflict, privileges, or wrong index template | Test indexing into a lab index with target mapping/settings |
| Bulk response has some failed items | Pipeline can fail individually per document | Inspect `errors` and each item in `items`, not just the HTTP status |

### 15.1. Distinguishing ingest failures from indexing failures

An ingest pipeline runs before a document is indexed. `on_failure` inside a pipeline handles errors raised while processors transform the document, such as parsing a date or converting a number.

If a document passes the pipeline but fails during indexing due to a mapping conflict or shard error, that is an indexing failure; the ingest pipeline cannot catch and handle it. With data streams, you can use a failure store if supported by your version and configuration to save documents that failed indexing for later reprocessing.

### 15.2. Investigation checklist

1. Retrieve the applied pipeline with `GET _ingest/pipeline/<id>`.
2. Confirm which request/default/final pipeline the request actually used.
3. Run `_simulate?verbose=true` with the exact failing document.
4. Check the tag and processor type in the failure metadata.
5. Check the data types and mapping of the target index.
6. For the Bulk API, inspect `errors` and every item in the response.
7. View `GET _nodes/stats/ingest` to compare count, failed, and time.
8. Check ingest role, processor plugins, and security permissions.
9. If using sub-pipelines, inspect the definition and execution order of each pipeline.
10. Verify that pipeline changes do not cause new documents to diverge from the schema expected by consumers.

## 16. Principles for maintainable pipeline design

- Each processor should have a single clear purpose.
- Use `tag` and `description` for error-prone or business-critical steps.
- Order processors according to data dependencies, not arbitrarily.
- Use `if` for optional fields; use `ignore_missing` when skipping a missing field is valid.
- Use `ignore_failure` only if it is acceptable for the document to proceed without that step's result.
- Use `on_failure` to record the root cause and explicitly decide whether the document continues to indexing.
- Do not confuse `drop`, `fail`, and `terminate`; they have different impacts on the document.
- Keep mappings synchronized with pipeline outputs.
- Avoid complex scripts, grok, or enrich if built-in processors can solve the problem.
- Test with real data and measure performance before rollout.
- Manage pipelines, index templates, and mappings as versioned artifacts.
- Do not treat pipelines as a security boundary or a replacement for application-level validation.

## 17. Self-check questions

**Question 1.** At what stage does an ingest pipeline run?  
*Answer:* After Elasticsearch receives the write operation and before the document is indexed into a shard.

**Question 2.** What is the core component of a pipeline?  
*Answer:* The `processors` array, along with optional metadata such as `description`, `version`, `_meta`, and `on_failure` handlers.

**Question 3.** In what order do processors execute?  
*Answer:* Sequentially in the order they appear in the `processors` array; each processor receives the output of the preceding step.

**Question 4.** What is `if` used for in a processor?  
*Answer:* It uses a Painless expression on `ctx` to decide whether to execute the processor.

**Question 5.** Why is `tag` useful?  
*Answer:* It identifies processors during debugging, error reporting, and statistics monitoring.

**Question 6.** How does `ignore_missing` differ from `ignore_failure`?  
*Answer:* `ignore_missing` handles missing or `null` fields as supported by the processor; `ignore_failure` ignores exceptions thrown while the processor executes.

**Question 7.** Does a processor-level `on_failure` continue the pipeline?  
*Answer:* Yes. After the handler finishes, subsequent processors in the main pipeline still execute.

**Question 8.** How does a pipeline-level `on_failure` differ?  
*Answer:* It is a fallback handler for processors without their own handler; after the handler runs, the remaining processors in the main list do not execute.

**Question 9.** How do `drop`, `fail`, and `terminate` differ?  
*Answer:* `drop` discards the document without an error; `fail` throws an exception; `terminate` stops the current pipeline while the document can still be indexed.

**Question 10.** Does the Simulate API index actual documents?  
*Answer:* No. The API executes the pipeline on sample documents and returns the simulated result.

**Question 11.** How does `verbose=true` help in the Simulate API?  
*Answer:* It returns the output of each processor to inspect ordering and intermediate changes.

**Question 12.** In what precedence order is a request pipeline selected?  
*Answer:* `pipeline` in Bulk action metadata, then the request query parameter, and then `index.default_pipeline`.

**Question 13.** When does `index.final_pipeline` run?  
*Answer:* After the request/default pipeline, and it still runs even when the request does not specify a pipeline.

**Question 14.** Does `pipeline=_none` disable the final pipeline?  
*Answer:* No. It can bypass the request's default pipeline; the final pipeline is still applied if configured on the index.

**Question 15.** Why must mappings match pipeline outputs?  
*Answer:* A pipeline only transforms the source; the mapping still decides how data types are indexed. Type mismatches can cause indexing failures.

**Question 16.** Why is the `ingest` node role required?  
*Answer:* Ingest nodes execute processors. A cluster must have at least one node with this role.

**Question 17.** Can `on_failure` handle a post-ingest mapping conflict?  
*Answer:* No. Mapping conflicts occur at the indexing step after the pipeline; they must be handled through mapping/data validation or an appropriate failure store.

## 18. Official references

1. [Elasticsearch ingest pipelines — concepts, creating pipelines, default/final, and errors](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/ingest-pipelines).
2. [Ingest processor reference — list and configuration of processors](https://www.elastic.co/docs/reference/ingest-processor).
3. [Create or update a pipeline API — definition, version, and on_failure](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ingest-put-pipeline).
4. [Simulate a pipeline API — testing documents and verbose output](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ingest-simulate).
5. [General index settings — index.default_pipeline and index.final_pipeline](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules).
6. [Pipeline processor — calling nested pipelines](https://www.elastic.co/docs/reference/ingest-processor/pipeline-processor).
7. [Reroute processor — routing documents to another index/data stream](https://www.elastic.co/docs/reference/ingest-processor/reroute-processor).
8. [Node roles — ingest role and dedicated nodes](https://www.elastic.co/docs/deploy-manage/distributed-architecture/clusters-nodes-shards/node-roles).
9. [Node statistics API — monitoring ingest processors](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats).
10. [Bulk API — NDJSON and per-request/action pipelines](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk).
11. [Ingest error handling — processor failures and indexing failures](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/error-handling).

Cross-check documentation for your exact Elasticsearch deployment version, especially regarding new processors, data stream rerouting, and failure stores.

## 19. Cleaning up lab data

After completing the exercises and when the lab index is no longer needed, you can delete the index:

```http
DELETE /orders_lab
```

If the lab pipelines are no longer needed, delete each pipeline individually:

```http
DELETE _ingest/pipeline/orders-normalize-v1
DELETE _ingest/pipeline/orders-final-audit-v1
DELETE _ingest/pipeline/orders-tolerant-v1
DELETE _ingest/pipeline/orders-strict-v1
DELETE _ingest/pipeline/customer-common-v1
DELETE _ingest/pipeline/orders-composed-v1
DELETE _ingest/pipeline/route-events-v1
DELETE _ingest/pipeline/customer-normalize-v1
```

Only run delete commands in the lab environment you created. Deleting an index removes all documents inside it; deleting a pipeline can cause requests still referencing that pipeline to fail.
