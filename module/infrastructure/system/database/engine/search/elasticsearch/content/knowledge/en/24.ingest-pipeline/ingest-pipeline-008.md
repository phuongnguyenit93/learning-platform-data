# Simulate API and Testing Pipelines with Sample Data

## 1. Why simulate ingest pipelines?

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch supports document indexing, full-text search, Query DSL, relevance scoring, aggregations, vector search, and Java or Spring Data Elasticsearch integration. Ingest pipelines are part of the ingestion flow: they transform documents before documents are written to an index.

A pipeline can contain multiple processors such as `set`, `rename`, `remove`, `convert`, `date`, `grok`, `script`, `geoip`, `enrich`, or `inference`. Processors execute in their declared order. Even a single processor targeting the wrong field or expecting the wrong input format can cause documents to be rejected, lose data, or be indexed with unintended structures.

If you test directly by writing documents to a production index, discovering errors may be too late. The **Simulate API** lets you run a pipeline against sample data and inspect the transformed documents without indexing simulated documents into Elasticsearch. When verbose mode is enabled, the response also reports the output after each individual processor.

This lesson focuses on designing test datasets, simulating pipelines prior to deployment, reading step-by-step results, testing error paths, and validating the behavior of pipelines attached to indices.

After this lesson, learners will be able to:

1. Distinguish simulating a stored pipeline from simulating an inline pipeline definition.
2. Submit multiple sample documents in a single request.
3. Use `verbose=true` to inspect the output after each processor.
4. Test success cases, missing fields, invalid formats, and processor errors.
5. Test `ignore_failure`, processor-level `on_failure`, and pipeline-level `on_failure`.
6. Distinguish `/_ingest/pipeline/{id}/_simulate` from the index-level ingest simulation API.
7. Design test suites with expected outputs and regression tests.
8. Know what the simulate API confirms and what still requires testing against a test index.

## 2. How does the Simulate API work?

### 2.1. Simulating a stored pipeline

Endpoint:

```http
POST /_ingest/pipeline/{pipeline_id}/_simulate
```

Example:

```http
POST /_ingest/pipeline/orders-normalize-v1/_simulate
{
  "docs": [
    {
      "_index": "orders-test",
      "_id": "order-001",
      "_source": {
        "order_id": "order-001",
        "amount": "125.50"
      }
    }
  ]
}
```

Elasticsearch loads the pipeline definition with ID `orders-normalize-v1`, executes it on each document in the `docs` array, and returns the simulated results.

`_index` and `_id` are optional metadata in each document item. `_source` is the required input body. IDs must be unique within the same index when provided.

### 2.2. Simulating an inline pipeline definition

There is no need to save the pipeline beforehand. You can send the pipeline definition directly inside the request:

```http
POST /_ingest/pipeline/_simulate
{
  "pipeline": {
    "description": "Normalize an order document",
    "processors": [
      {
        "set": {
          "field": "ingest.checked",
          "value": true
        }
      },
      {
        "convert": {
          "field": "amount",
          "type": "double"
        }
      }
    ]
  },
  "docs": [
    {
      "_source": {
        "order_id": "order-001",
        "amount": "125.50"
      }
    }
  ]
}
```

Inline simulation fits well when designing or modifying processors. You can adjust the pipeline definition and rerun quickly without creating or overwriting shared pipelines in the cluster.

If a request specifies both a pipeline ID in the URL and an inline `pipeline` definition in the body, the API uses the pipeline specified in the URL. To avoid confusion, choose one way per request.

### 2.3. Simulate does not index documents

`_simulate` executes processors on sample documents and returns the transformed documents. It does not persist sample documents as indexed data. Therefore:

- You can test many input variations without creating junk documents in an index.
- You can observe fields being added, renamed, type-converted, or removed.
- You can verify `on_failure` branches and processor errors.
- You can re-run the same input set after editing the pipeline.

Simulate does not prove that the entire production indexing path will succeed. Mapping validation, ingest node capacity, deployment-dependent resource permissions, and index-bound behaviors must still be checked with appropriate APIs or a test index.

### 2.4. API permissions

Current API documentation requires the `read_pipeline` cluster privilege for the Simulate a pipeline API. Users need appropriate permissions to read stored pipelines; creating or updating pipelines requires corresponding pipeline management privileges.

Do not grant pipeline management privileges to accounts that only need to ingest documents or run searches. Separate pipeline development, pipeline operations, and data ingestion privileges.

## 3. Verbose mode: inspecting results after each processor

### 3.1. Enabling verbose mode

Add the `verbose=true` query parameter:

```http
POST /_ingest/pipeline/orders-normalize-v1/_simulate?verbose=true
{
  "docs": [
    {
      "_source": {
        "order_id": "order-001",
        "amount": "125.50"
      }
    }
  ]
}
```

By default, `verbose` is `false`. When set to `true`, the response includes `processor_results` for each document, detailing the status and document after every processor. This helps identify which processor produced an incorrect value or triggered an error.

Verbose mode enlarges the response because it can hold multiple intermediate copies of the document. Enable it only when debugging or building test fixtures; for large batches, split requests into smaller chunks for readability and to avoid oversized payloads.

### 3.2. Response structure

A normal response contains a `docs` array, where each element describes one simulated document. With verbose enabled, `processor_results` is also included.

Abbreviated example:

```json
{
  "docs": [
    {
      "doc": {
        "_index": "orders-test",
        "_id": "order-001",
        "_source": {
          "order_id": "order-001",
          "amount": 125.5,
          "ingest": {
            "checked": true
          }
        }
      },
      "processor_results": [
        {
          "processor_type": "set",
          "status": "success"
        },
        {
          "processor_type": "convert",
          "status": "success"
        }
      ]
    }
  ]
}
```

This is an illustrative response with auxiliary metadata omitted. Detailed structure and `doc` content may differ by version, processor, and processing state.

Common statuses in `processor_results`:

| Status | Meaning |
| --- | --- |
| `success` | Processor executed successfully. |
| `error` | Processor encountered an unhandled/unrecovered error. |
| `error_ignored` | Error was ignored per error-handling configuration. |
| `skipped` | Processor did not run, e.g. because an `if` condition failed or due to a preceding branch. |
| `dropped` | Document was discarded from the flow by a `drop` processor. |

In addition to `processor_type`, results can include `tag` if the processor was tagged. Tags are helpful when a pipeline contains multiple processors of the same type.

### 3.3. Using tags to identify processors

When a pipeline has multiple `set`, `rename`, or `script` processors, assign meaningful tags:

```json
{
  "processors": [
    {
      "set": {
        "tag": "mark-source",
        "field": "ingest.source",
        "value": "partner-api"
      }
    },
    {
      "convert": {
        "tag": "normalize-amount",
        "field": "amount",
        "type": "double"
      }
    }
  ]
}
```

Tags do not change output data; they help identify processors in logs, verbose responses, and error messages.

### 3.4. Reading results in pipeline order

With verbose enabled, check sequentially:

1. Does the input document have the right structure?
2. Did the first processor create fields or modify values properly?
3. Did the next processor receive the expected output from the prior step?
4. Are renamed or removed fields still referenced by later processors?
5. When a processor fails, are subsequent processors skipped or does the pipeline transition to `on_failure`?
6. Does the final document conform to the contract expected by the index and application?

Do not look solely at the final `_source`. Two processors might produce the same final output while an intermediate step still behaves wrongly or adds unnecessary cost.

## 4. Designing purposeful sample datasets

### 4.1. One sample document is not enough

Pipelines receiving data from multiple producers often encounter variations:

- Fields present with expected types.
- Fields sent as strings while the target requires numbers or dates.
- Optional fields missing or set to `null`.
- Fields containing empty strings or whitespace.
- Timestamps using different formats.
- Missing nested objects.
- Malformed or out-of-range data.
- Documents that passed through a prior pipeline and may be processed repeatedly.

If you only simulate a single ideal document, tests will miss edge-case bugs.

### 4.2. Recommended test matrix

| Case | Input data | Expectation |
| --- | --- | --- |
| Happy path | All fields present, valid formats | All processors succeed, output matches schema. |
| Optional field missing | Missing email or notes | Pipeline still runs if the field is declared optional. |
| Empty value | Empty string or whitespace only | Normalized or rejected per business rules. |
| Type conversion | Numbers sent as strings | Type conversion succeeds or records a clear error. |
| Invalid date | Malformed date string | Triggers the designed error handling. |
| Missing required field | Missing order ID or amount | Halts, quarantines, or marks error status as required. |
| Unexpected nested shape | `customer` is a string instead of an object | Prevent processors from accessing nested fields on wrong structure. |
| Repeated input | Document resubmitted | Check whether pipeline duplicates fields or makes non-idempotent edits. |
| Large input | Large arrays/strings | Check payload, processor limits, and processing time. |

Each case should have an ID, input JSON, expected output or expected failure, and business rationale. This test suite can live alongside application source code or inside a CI pipeline.

## 5. Hands-on: simulating an order normalization pipeline

### 5.1. Defining input and output contracts

Suppose the system receives orders from a partner API. Inputs may include:

| Input field | Rule |
| --- | --- |
| `order_id` | Required, kept as-is. |
| `customer.email` | Optional; moved to lowercase `customer_email`. |
| `amount` | Required; converted to `double`. |
| `created_at` | Required; parsed as ISO 8601 into `@timestamp`. |
| `raw_payload` | Used only for reception debugging; removed after successful processing. |

The pipeline also marks the ingest source and event type. If a processor fails, pipeline-level `on_failure` records the failing processor and error message for investigation.

### 5.2. Creating an inline pipeline to test first

Send the pipeline definition along with sample data in one request:

```http
POST /_ingest/pipeline/_simulate?verbose=true
{
  "pipeline": {
    "description": "Normalize partner order events",
    "processors": [
      {
        "set": {
          "tag": "mark-ingest-source",
          "field": "ingest.source",
          "value": "partner-api"
        }
      },
      {
        "set": {
          "tag": "mark-event-type",
          "field": "event.type",
          "value": "order_created",
          "override": false
        }
      },
      {
        "rename": {
          "tag": "flatten-customer-email",
          "field": "customer.email",
          "target_field": "customer_email",
          "ignore_missing": true
        }
      },
      {
        "lowercase": {
          "tag": "normalize-email",
          "field": "customer_email",
          "ignore_missing": true
        }
      },
      {
        "convert": {
          "tag": "normalize-amount",
          "field": "amount",
          "type": "double",
          "ignore_missing": true
        }
      },
      {
        "date": {
          "tag": "parse-order-time",
          "field": "created_at",
          "target_field": "@timestamp",
          "formats": [
            "ISO8601"
          ],
          "timezone": "UTC"
        }
      },
      {
        "remove": {
          "tag": "remove-raw-payload",
          "field": "raw_payload",
          "ignore_missing": true
        }
      }
    ],
    "on_failure": [
      {
        "set": {
          "tag": "record-pipeline-error",
          "field": "ingest.pipeline_error",
          "value": "{{ _ingest.on_failure_message }}"
        }
      },
      {
        "set": {
          "tag": "record-failed-processor",
          "field": "ingest.failed_processor",
          "value": "{{ _ingest.on_failure_processor_type }}"
        }
      }
    ]
  },
  "docs": [
    {
      "_index": "orders-test",
      "_id": "order-001",
      "_source": {
        "order_id": "order-001",
        "customer": {
          "email": "ALICE@EXAMPLE.COM"
        },
        "amount": "125.50",
        "created_at": "2026-11-28T09:30:00Z",
        "raw_payload": {
          "source_version": "v1"
        }
      }
    },
    {
      "_index": "orders-test",
      "_id": "order-002",
      "_source": {
        "order_id": "order-002",
        "amount": 49.9,
        "created_at": "2026-11-28T10:15:00+07:00"
      }
    },
    {
      "_index": "orders-test",
      "_id": "order-003",
      "_source": {
        "order_id": "order-003",
        "customer": {
          "email": "BOB@EXAMPLE.COM"
        },
        "amount": "one hundred",
        "created_at": "2026-11-28T11:00:00Z"
      }
    },
    {
      "_index": "orders-test",
      "_id": "order-004",
      "_source": {
        "order_id": "order-004",
        "amount": "80.00",
        "created_at": "yesterday"
      }
    }
  ]
}
```

The request contains four documents:

| ID | Scenario | Expectation |
| --- | --- | --- |
| `order-001` | Complete, uppercase email, numeric string amount | Email lowercased; amount numeric; timestamp parsed; `raw_payload` deleted. |
| `order-002` | Optional email missing, numeric amount | Pipeline succeeds; no fake email generated. |
| `order-003` | Amount cannot convert to double | `convert` processor fails; pipeline-level `on_failure` records error details. |
| `order-004` | Malformed timestamp | `date` processor fails; pipeline-level `on_failure` records error details. |

### 5.3. Reading expected outputs

For `order-001`, the final document should reflect these changes:

```json
{
  "order_id": "order-001",
  "customer_email": "alice@example.com",
  "amount": 125.5,
  "created_at": "2026-11-28T09:30:00Z",
  "@timestamp": "2026-11-28T09:30:00.000Z",
  "ingest": {
    "source": "partner-api"
  },
  "event": {
    "type": "order_created"
  }
}
```

Specific timestamp formatting can vary across processors and versions. What matters is verifying that the timestamp parsed to the exact instant and timezone, rather than matching an arbitrary string format.

For `order-002`, the pipeline does not create `customer_email` because the source field does not exist and `rename`/`lowercase` have `ignore_missing: true`. `amount` must remain numeric.

For `order-003` or `order-004`, a failing processor prevents subsequent processors in the main branch from continuing. Pipeline-level `on_failure` runs to add `ingest.pipeline_error` and `ingest.failed_processor`. A document should not be assumed valid merely because the API returned a simulated response; the application must decide how to quarantine or reprocess it.

### 5.4. Pinpointing errors with processor_results

Because the request enabled `verbose=true`, inspect `processor_results` individually per document:

- `order-001`: main processors must have success status.
- `order-002`: `rename` and `lowercase` may be marked skipped because the field does not exist; remaining processors must run.
- `order-003`: inspect tag `normalize-amount` and the error on `convert`.
- `order-004`: inspect tag `parse-order-time` and the error on `date`.

Do not rely on document array ordering in the response if the application alters the input set. Match results to test cases using `_id`.

### 5.5. Storing the pipeline once output meets requirements

After inline simulation achieves expected outputs, save the same definition using the create/update pipeline API:

```http
PUT /_ingest/pipeline/orders-normalize-v1
{
  "description": "Normalize partner order events",
  "processors": [
    {
      "set": {
        "tag": "mark-ingest-source",
        "field": "ingest.source",
        "value": "partner-api"
      }
    },
    {
      "set": {
        "tag": "mark-event-type",
        "field": "event.type",
        "value": "order_created",
        "override": false
      }
    },
    {
      "rename": {
        "tag": "flatten-customer-email",
        "field": "customer.email",
        "target_field": "customer_email",
        "ignore_missing": true
      }
    },
    {
      "lowercase": {
        "tag": "normalize-email",
        "field": "customer_email",
        "ignore_missing": true
      }
    },
    {
      "convert": {
        "tag": "normalize-amount",
        "field": "amount",
        "type": "double",
        "ignore_missing": true
      }
    },
    {
      "date": {
        "tag": "parse-order-time",
        "field": "created_at",
        "target_field": "@timestamp",
        "formats": [
          "ISO8601"
        ],
        "timezone": "UTC"
      }
    },
    {
      "remove": {
        "tag": "remove-raw-payload",
        "field": "raw_payload",
        "ignore_missing": true
      }
    }
  ],
  "on_failure": [
    {
      "set": {
        "tag": "record-pipeline-error",
        "field": "ingest.pipeline_error",
        "value": "{{ _ingest.on_failure_message }}"
      }
    },
    {
      "set": {
        "tag": "record-failed-processor",
        "field": "ingest.failed_processor",
        "value": "{{ _ingest.on_failure_processor_type }}"
      }
    }
  ]
}
```

Once saved, retrieve the definition and simulate the pipeline by ID:

```http
GET /_ingest/pipeline/orders-normalize-v1

POST /_ingest/pipeline/orders-normalize-v1/_simulate?verbose=true
{
  "docs": [
    {
      "_index": "orders-test",
      "_id": "order-001",
      "_source": {
        "order_id": "order-001",
        "customer": {
          "email": "ALICE@EXAMPLE.COM"
        },
        "amount": "125.50",
        "created_at": "2026-11-28T09:30:00Z"
      }
    }
  ]
}
```

This confirms the stored pipeline behaves identically to the inline definition. Once stored, any subsequent source changes must be reviewed and retested before clients continue sending data.

## 6. Testing errors: ignore_failure and on_failure

### 6.1. Distinguishing three error-handling approaches

Processors can fail due to missing fields, wrong types, unparseable data, external dependency failures, or unmet business conditions. Elasticsearch offers several control options:

| Mechanism | Behavior | When suitable |
| --- | --- | --- |
| `ignore_failure: true` | Ignores processor errors and continues the pipeline; does not automatically record the cause on the document. | Errors are acceptable and the field is truly optional. |
| Processor-level `on_failure` | Runs an error-handling processor list right at that processor; if handling succeeds, the pipeline can continue with the next processor in the main flow. | Need a fallback or per-step error flag. |
| Pipeline-level `on_failure` | Runs when a processor fails without local handling; main pipeline stops at the error and transfers to a shared handler branch. | Need standardized error recording, quarantine, or marking the document failed. |

Do not use `ignore_failure` for required fields such as order ID, amount, or timestamp if skipping creates business-invalid documents. An indexed document does not imply valid data.

### 6.2. Processor-level on_failure

Example `date` processor recording its own error flag and removing the invalid source field:

```json
{
  "date": {
    "tag": "parse-optional-event-time",
    "field": "event_time",
    "target_field": "@timestamp",
    "formats": [
      "ISO8601"
    ],
    "on_failure": [
      {
        "set": {
          "field": "ingest.date_parse_failed",
          "value": true
        }
      },
      {
        "set": {
          "field": "ingest.date_error",
          "value": "{{ _ingest.on_failure_message }}"
        }
      },
      {
        "remove": {
          "field": "event_time",
          "ignore_missing": true
        }
      }
    ]
  }
}
```

When the `date` processor fails to parse `event_time`, the processors in `on_failure` run. If that branch succeeds, the next processor of the main pipeline continues. If the `on_failure` branch also errors, that error can propagate outward to the pipeline-level handler or caller.

Simulate all three cases: valid date, invalid date, and missing field. If missing fields are allowed, add `ignore_missing: true` to the `date` processor; if missing fields are a business error, preserve strict behavior and test the error branch.

### 6.3. Pipeline-level on_failure

Pipeline-level `on_failure` sits at the same level as `processors` in the pipeline definition. Example:

```json
{
  "processors": [
    {
      "convert": {
        "tag": "convert-required-amount",
        "field": "amount",
        "type": "double"
      }
    },
    {
      "date": {
        "tag": "parse-required-time",
        "field": "created_at",
        "target_field": "@timestamp",
        "formats": [
          "ISO8601"
        ]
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
        "field": "ingest.failed_processor",
        "value": "{{ _ingest.on_failure_processor_type }}"
      }
    },
    {
      "set": {
        "field": "ingest.error_message",
        "value": "{{ _ingest.on_failure_message }}"
      }
    }
  ]
}
```

Metadata `_ingest.on_failure_processor_type`, `_ingest.on_failure_processor_tag`, `_ingest.on_failure_message`, and `_ingest.on_failure_pipeline` can be used inside the error branch to record origin details. Store only necessary details; do not expose secrets or sensitive data in error messages without proper safeguards.

### 6.4. Using if to skip processors conditionally

Processors can use a Painless `if` condition:

```json
{
  "set": {
    "if": "ctx.containsKey('customer') && ctx.customer instanceof Map && ctx.customer.containsKey('email')",
    "field": "customer_email",
    "value": "{{{customer.email}}}"
  }
}
```

When the condition is false, the processor is skipped. Use verbose mode to distinguish a skipped processor from a processor that ran successfully without altering the document.

Conditions must be safe against missing or mistyped fields. Never access `ctx.customer.email` before verifying `customer` exists and is an object/map.

## 7. Pipeline simulation vs. index-level ingest simulation

### 7.1. Two APIs solving two different scopes

Elasticsearch has two APIs that are easy to confuse:

| API | Purpose | Scope |
| --- | --- | --- |
| `POST /_ingest/pipeline/{id}/_simulate` | Run one specific pipeline on sample documents | Pipeline ID or inline pipeline; verbose mode inspects per-processor output. |
| `POST /_ingest/{index}/_simulate` | Simulate ingestion into an index | Runs default/final pipelines bound to the index, follows reroutes and subsequent pipelines along the simulated flow; does not write documents. |

The second API is useful for checking index templates, default or final pipelines, and reroute behavior. It is not a drop-in replacement for pipeline `_simulate` across all versions.

This API accepts a `pipeline` query parameter to specify a pipeline instead of the index's default pipeline for that simulation. When testing the index's default configuration, omit this override parameter.

### 7.2. Version status of the simulate ingest API

The index-level ingest simulation API was introduced in Elasticsearch 8.12. Version 8 documentation describes this feature as technical preview; current documentation may still mark it experimental depending on the version. Check the support status in your exact cluster version's documentation before depending on this API in production workflows.

### 7.3. Example simulating an index's default and final pipelines

Suppose `orders-simulate-test` already has default/final pipelines configured in index settings or applied via a template. You can send:

```http
POST /_ingest/orders-simulate-test/_simulate
{
  "docs": [
    {
      "_id": "order-101",
      "_source": {
        "order_id": "order-101",
        "amount": "250.00",
        "created_at": "2026-11-28T12:00:00Z"
      }
    },
    {
      "_id": "order-102",
      "_source": {
        "order_id": "order-102",
        "amount": "invalid",
        "created_at": "2026-11-28T12:30:00Z"
      }
    }
  ]
}
```

The response returns documents after executed pipelines, an `executed_pipelines` list, and any error details. With a `reroute` processor, the simulation API can follow into the destination index and its attached pipelines just like real ingestion, without indexing documents.

### 7.4. Mapping validation and simulation limitations

Index-level ingest simulation can additionally reflect mappings and certain indexing-stage errors, depending on version and API options. Even so, distinguish:

- Pipeline simulation tests processor logic and document transformations.
- Index-level simulation helps test the ingest path bound to an index, pipelines, and mappings within the version's API capabilities.
- A test index verifies real behavior when documents are written, refreshed, searched, and aggregated.

For changes affecting mappings, data streams, routing, aliases, or templates, include integration tests on a dedicated test index. Never use a single `_simulate` call to replace full end-to-end testing.

## 8. Cross-checking pipelines against mappings on a test index

### 8.1. Why verify mappings too?

Pipeline simulation tests how processors transform documents. Yet a transformed document can still be rejected during indexing because:

- Values are incompatible with the field's mapping.
- New fields are disallowed by `dynamic: strict`.
- Data types conflict with existing mappings.
- Timestamps or numbers remain malformed strings.
- Field sizes exceed limits or indexing-step errors occur.

Therefore, once a pipeline yields expected simulation results, verify it further on a test index with production-like mappings.

### 8.2. Creating a final pipeline to mark the last step

Example final pipeline setting a flag after the default pipeline normalizes the document:

```http
PUT /_ingest/pipeline/orders-final-audit-v1
{
  "description": "Mark order after all normalizations",
  "processors": [
    {
      "set": {
        "tag": "mark-final-ingest",
        "field": "ingest.final_processed",
        "value": true
      }
    }
  ]
}
```

### 8.3. Creating a test index with default and final pipelines

```http
PUT /orders-lab-sim-008
{
  "settings": {
    "index.default_pipeline": "orders-normalize-v1",
    "index.final_pipeline": "orders-final-audit-v1"
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "customer": {
        "properties": {
          "email": {
            "type": "keyword"
          }
        }
      },
      "customer_email": {
        "type": "keyword"
      },
      "amount": {
        "type": "double"
      },
      "created_at": {
        "type": "date"
      },
      "@timestamp": {
        "type": "date"
      },
      "event": {
        "properties": {
          "type": {
            "type": "keyword"
          }
        }
      },
      "ingest": {
        "properties": {
          "source": {
            "type": "keyword"
          },
          "pipeline_error": {
            "type": "text"
          },
          "failed_processor": {
            "type": "keyword"
          },
          "final_processed": {
            "type": "boolean"
          }
        }
      }
    }
  }
}
```

This index uses strict mapping to catch out-of-schema fields. Nested objects `customer`, `event`, and `ingest` are declared explicitly. In a learning environment, create the index only if the name does not already exist; if it does, pick another name.

### 8.4. Simulating the index's ingest path

The index-level simulation API runs the index's default and final pipelines:

```http
POST /_ingest/orders-lab-sim-008/_simulate
{
  "docs": [
    {
      "_id": "order-201",
      "_source": {
        "order_id": "order-201",
        "customer": {
          "email": "CAROL@EXAMPLE.COM"
        },
        "amount": "275.00",
        "created_at": "2026-11-28T14:00:00Z"
      }
    }
  ]
}
```

Inspect the response:

- `executed_pipelines` must list the default pipeline and final pipeline in execution order.
- `customer_email` must be lowercase.
- `amount` must be numeric.
- `@timestamp` must be generated.
- `ingest.final_processed` must be `true`.

If the index-level simulation API is unsupported or unstable on your version, use pipeline `_simulate` to test processors and a test index to validate mappings and default/final pipelines.

### 8.5. Indexing a real document into the lab index

After simulation meets requirements, write a valid document into the lab index:

```http
PUT /orders-lab-sim-008/_doc/order-201?refresh=wait_for
{
  "order_id": "order-201",
  "customer": {
    "email": "CAROL@EXAMPLE.COM"
  },
  "amount": "275.00",
  "created_at": "2026-11-28T14:00:00Z"
}
```

Because the index configures `index.default_pipeline` and `index.final_pipeline`, there is no need to specify the `pipeline` query parameter in the request. Read the indexed document:

```http
GET /orders-lab-sim-008/_doc/order-201
```

Compare the actual `_source` against the simulated result. This serves as end-to-end verification that the pipelines and mappings work together properly.

### 8.6. Verifying post-pipeline mapping rejection

Try a document with an invalid `amount` format:

```http
PUT /orders-lab-sim-008/_doc/order-invalid?refresh=wait_for
{
  "order_id": "order-invalid",
  "amount": "not-a-number",
  "created_at": "2026-11-28T15:00:00Z"
}
```

The default pipeline records error details in pipeline-level `on_failure`, yet the original `amount` value remains non-numeric. With a `double` mapping, indexing can be rejected. This demonstrates that pipeline-level error handling does not magically turn invalid data into valid data.

In a real system, explicitly decide on one approach: reject the request, write to a dead-letter index/queue, or keep failed documents in a quarantine area with an appropriate schema. Never let invalid data quietly enter indices serving business queries.

## 9. Turning simulate into regression tests

### 9.1. Managing fixtures and expected outputs

Store sample document sets as fixtures versioned alongside the pipeline. Each fixture should contain:

- Test case ID and scenario description.
- Input `_source`.
- Expected output or expected error.
- Processors/tags expected to run or be skipped.
- Version/deployment conditions if the pipeline relies on environment-dependent processors.

When editing a pipeline, rerun the entire fixture suite rather than only the case that just failed. A small change such as renaming a field can break multiple downstream processors.

### 9.2. Multi-layer verification

| Verification tier | API / method | What to confirm |
| --- | --- | --- |
| Processor | Inline `/_simulate?verbose=true` | Fields transform properly after each step. |
| Stored pipeline | `/{id}/_simulate?verbose=true` | Pipeline in the cluster matches the tested version. |
| Index ingest path | `/_ingest/{index}/_simulate` when supported by version | Default/final pipelines, reroutes, and mapping behavior. |
| End-to-end | Test index + GET/Search | Actual documents conform to mappings and are queryable. |
| Regression | Run fixtures after every change | Previously passing cases do not regress. |

### 9.3. Controlled output comparison

When comparing expected outputs:

- Compare business fields and data types.
- Normalize timestamps to the same timezone/precision if processors emit different formatting.
- Ignore auto-generated metadata outside the contract.
- Verify fields were truly removed, not merely set to empty values.
- For negative cases, verify the exact failing processor/tag and the expected `on_failure` branch.
- Never check HTTP status alone; inspect every document in the response body.

### 9.4. Testing idempotence

If the system might resubmit the same event, verify that the pipeline can run repeatedly without distorting data:

- Does `set` overwrite fields provided upstream?
- Does `rename` handle cases where the source field was already renamed in an earlier pass?
- Does `append` add duplicate elements on rerun?
- Do `split` or `foreach` create unintended nested structures?
- Can `date` re-parse an already-normalized value?
- Is `remove` safe when the field has already been deleted?

Idempotence depends on processors and logic design. Do not assume every pipeline is safe when rerun on the same document.

### 9.5. Submitting multiple documents in one request

The Simulate API accepts a `docs` array, allowing you to batch fixtures to reduce request overhead. However:

- Keep document counts and payload sizes readable and easy to debug.
- Assign distinct `_id` values to match results back to cases.
- Group test suites by functional area when a pipeline has many processors.
- For processors relying on external services or inference, control request volume and model costs.
- When a fixture fails, enable verbose mode or run that fixture in isolation to narrow down the issue.

Do not use huge batches as performance load tests. Simulate is primarily for logic testing; throughput benchmarking requires realistic workloads and dedicated environments.

## 12. Troubleshooting simulate

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| API reports pipeline does not exist | Wrong ID or pipeline not saved yet | Use GET pipeline to check the ID, or pass the definition inline in the body. |
| Inline simulation reports missing pipeline | Missing `pipeline` or `docs` field | Ensure request body includes the pipeline definition and `docs` array. |
| Response lacks `processor_results` | Verbose mode not enabled | Add the `verbose=true` query parameter. |
| Processor marked `skipped` | `if` condition failed or optional field missing | Inspect input and conditions; distinguish skip from success. |
| Processor marked `error` | Wrong type, missing required field, or invalid format | Use tags and verbose mode to find the exact step; fix fixture or processor. |
| Pipeline stops before final processor | Processor failed without an appropriate handler | Inspect processor-level/pipeline-level `on_failure` and the failure point. |
| Output missing field after `rename` | Source field absent or wrong target name | Verify nested structure and `target_field`; check `ignore_missing`. |
| Output has error field yet fails indexing | Pipeline recorded error but mapping rejects original value | Route to quarantine or fix data; error handlers do not fix mistyped fields. |
| Index-level simulate reports unsupported API | Older cluster version or experimental endpoint | Check version and support status; use pipeline simulate plus a test index. |
| Simulate is slow | Large batch, heavy script, enrich/inference, or slow dependencies | Reduce batch size, split test groups, and profile slow processors. |
| Output differs from real indexing | Mapping, default/final pipeline, template, or reroute was not tested end-to-end | Use index-level simulate if supported and integration test on a lab index. |
| Rerunning pipeline alters data further | Non-idempotent processors like `append`, `split`, or accumulating scripts | Add guard conditions, reset fields, or write idempotent logic. |

### 12.1. Checking processor dependencies

Simulate does not write documents to an index, yet processors still execute. Some processors read enrich data, call inference endpoints, invoke models, or consume ingest node resources. Therefore:

- Use endpoints, models, and test data suited to your test environment.
- Do not send massive fixture batches to inference models just to verify simple logic.
- Ensure enrich policies and reference data have been created/refreshed if processors need them.
- Verify processor plugins exist on all necessary nodes.
- Never treat simulate as completely cost-free merely because it does not store documents.

### 12.2. Using error_trace for extra detail

When stack traces are needed for errors, some APIs support the `error_trace=true` query parameter. Enable it only during investigation because responses can be long and expose internal details. Do not log full stack traces or return them in error messages to end users unnecessarily.

## 13. Pre-release pipeline checklist

### Design and input contract

1. Are required fields, optional fields, and data types defined?
2. Are fixtures present for happy paths, missing fields, `null`, empty strings, and malformed inputs?
3. Are missing or mistyped nested objects tested?
4. Are timezones, date formats, and numeric conversions verified?
5. Are limits set on document sizes, arrays, and input strings?

### Processors and errors

1. Do processors execute in the proper order and target the right field paths?
2. Do processors have tags easy to identify when debugging?
3. Is `ignore_failure` restricted strictly to genuinely ignorable errors?
4. Does processor-level `on_failure` provide valid fallbacks and allow the pipeline to continue as expected?
5. Does pipeline-level `on_failure` record sufficient error types and failing processors?
6. Are failed documents quarantined or rejected per business rules?
7. Have processors that can `drop`, `reroute`, or call other pipelines been verified?

### Simulate and mappings

1. Was the inline pipeline tested before storing?
2. Was verbose mode enabled and `processor_results` inspected?
3. Were the same fixtures re-run against the stored pipeline?
4. Were default/final pipelines and reroutes tested where needed?
5. Does the target index mapping accept the entire output?
6. Has an integration test been run on a dedicated index?

### Operations and regression

1. Are fixtures and expected outputs versioned alongside pipelines?
2. Are regression tests run after every change?
3. Has idempotence been checked for retries or event replays?
4. Have costs of heavy processors like `enrich`, `inference`, and `script` been measured?
5. Are ingest errors, throughput, and processing times monitored post-release?
6. Is there a plan to roll back pipelines or revert to an earlier version?

## 14. Reinforcement exercises

1. **Inline simulation:** build a pipeline with `set`, `rename`, and `convert`; simulate three documents in a single request.
2. **Verbose:** enable verbose mode, tag each processor, and inspect the output after every step.
3. **Optional field:** test a document missing `email` and a document with `email: null`; compare `ignore_missing` with `if` conditions.
4. **Type error:** send a non-numeric `amount`. Inspect `processor_results` and write an expected failure test.
5. **Date parsing:** test ISO8601 timestamps, timestamps with offsets, and malformed strings. Verify the UTC instant after parsing.
6. **Processor-level on_failure:** build a `date` processor that sets an error flag and allows subsequent processors to continue. Confirm status in the verbose response.
7. **Pipeline-level on_failure:** build a pipeline with a required `convert` and a handler recording `failed_processor`/`error_message`. Explain why subsequent processors do not run.
8. **Stored pipeline:** save the pipeline after inline simulation, then run simulate by pipeline ID. Compare outputs.
9. **Index simulation:** if supported by your version, create an index with default/final pipelines and inspect `executed_pipelines`.
10. **Mapping validation:** simulate a document through a pipeline and then index it under `strict` mapping. Identify which errors belong to the pipeline and which belong to the mapping.
11. **Idempotence:** run the same fixture twice with `append`, `rename`, and `remove`. Evaluate which processors need protection against repeated execution.
12. **Regression:** build a 5–10 document fixture suite and a workflow to re-run it after every pipeline update.

**Completion criteria:** learners can simulate inline and stored pipelines, interpret verbose `processor_results`, test diverse inputs and failure branches, distinguish pipeline simulation from index-level simulation, and validate outputs against mappings and test indices.

## 15. Official references

- [Elastic — Simulate a pipeline API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ingest-simulate)
- [Elastic — Simulate data ingestion API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-simulate-ingest)
- [Elastic — Ingest pipelines](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/ingest-pipelines)
- [Elastic — Error handling in ingest pipelines](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/error-handling)
- [Elastic — Create or update a pipeline API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ingest-put-pipeline)
- [Elastic — Ingest processor reference](https://www.elastic.co/docs/reference/ingest-processor)
- [Elastic — Reroute processor](https://www.elastic.co/docs/reference/ingest-processor/reroute-processor)
- [Elastic — Troubleshoot ingest pipelines](https://www.elastic.co/docs/troubleshoot/elasticsearch/troubleshoot-ingest-pipelines)

The Simulate API has been stable since earlier Elasticsearch versions; index-level simulate ingest has version-specific conditions and support status. Always consult documentation for your exact version, maintain fixtures with expected outputs, validate target index mappings, and run integration tests before releasing pipelines.
