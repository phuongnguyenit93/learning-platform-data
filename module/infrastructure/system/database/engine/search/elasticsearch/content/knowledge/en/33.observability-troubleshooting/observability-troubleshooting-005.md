# Diagnosing mapper_parsing_exception and Mismatched Data Types

The `mapper_parsing_exception` error occurs when Elasticsearch cannot convert a value in a document into the data type required by the field's mapping. For example, the `price` field is declared as `double` but the application sends the string `"unknown"`, or the `address` field is mapped as `object` but the request sends a string. Elasticsearch rejects that document because it cannot produce a value matching the defined structure.

To resolve it permanently, identify which field failed, the expected mapping type, the actual value sent, and which component produced that value. Fixing the mapping, fixing the input data, or transforming data in an ingest pipeline must be driven by the root cause. If the current mapping no longer fits valid business data, you will typically need to create a new index with the right mapping and reindex the data.

This lesson belongs to the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches indexing, full-text search, and document analysis—from mapping, analyzers, Query DSL, and relevance scoring to aggregations and vector search—alongside shard administration, query optimization, security, backup, and Java or Spring Data Elasticsearch integration. Within the **Observability and Troubleshooting** chapter, this lesson focuses on reading `mapper_parsing_exception`, comparing mappings against payloads, handling mismatched data types, and preventing recurring failures in the ingest pipeline.

## 1. Understanding mapper_parsing_exception

Mappings specify how Elasticsearch interprets and stores each field. A field can have types such as `keyword`, `text`, `integer`, `long`, `double`, `date`, `boolean`, `object`, `nested`, `geo_point`, or other specialized types. When a document is indexed, Elasticsearch must parse the incoming value according to the corresponding field mapping.

Example mapping:

~~~json
PUT products
{
  "mappings": {
    "properties": {
      "name": {
        "type": "text"
      },
      "price": {
        "type": "double"
      },
      "quantity": {
        "type": "integer"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
~~~

Valid document:

~~~json
POST products/_doc/p-100
{
  "name": "Mechanical Keyboard",
  "price": 89.5,
  "quantity": 12,
  "created_at": "2026-11-29T10:30:00Z"
}
~~~

The following document is invalid under the mapping above because `price` cannot be parsed as a number:

~~~json
POST products/_doc/p-101
{
  "name": "Wireless Mouse",
  "price": "unknown",
  "quantity": 5,
  "created_at": "2026-11-29T10:35:00Z"
}
~~~

The error may appear in a truncated form like:

~~~json
{
  "error": {
    "type": "mapper_parsing_exception",
    "reason": "failed to parse field [price] of type [double] in document with id 'p-101'. Preview of field's value: 'unknown'",
    "caused_by": {
      "type": "number_format_exception",
      "reason": "For input string: \"unknown\""
    }
  },
  "status": 400
}
~~~

This is an illustrative example of error structure; exact wording depends on version and field type. Read all three parts:

- **type:** the error type reported by Elasticsearch. `mapper_parsing_exception` generally indicates an error occurred while parsing a field against its mapping.
- **reason:** describes the field, mapping type, and preview value if provided by Elasticsearch.
- **caused_by:** the deeper cause, such as `number_format_exception` or a date parsing failure. This part typically helps separate data errors from mapping errors.

An error can contain multiple nested `caused_by` layers. Never stop at the `mapper_parsing_exception` string and ignore the underlying cause.

### Distinguishing Parsing Errors from Mapping Conflicts

Two scenarios are easily confused:

- **mapper_parsing_exception:** a single document contains a value that cannot be parsed under the current mapping, e.g., a non-numeric string sent to a `double` field.
- **Mapping conflict across multiple indices:** the same field has different types in different indices—e.g., `price` is `double` in `products-v1` but `keyword` in `products-v2`. Querying across multiple indices may fail or behave inconsistently even though each document indexed cleanly into its own index.

Mapping conflicts are typically detected via the Field Capabilities API or when querying across multiple indices. Distinguish them from single-document parsing failures.

## 2. Reading Errors from the Index API and Bulk API

When submitting a single document, Elasticsearch typically returns HTTP 400 with an `error` section describing the failing field. Applications should log the index, document ID, field name, error type, `caused_by`, and correlation ID for investigation.

With the Bulk API, one request can contain multiple operations, each with its own outcome. The HTTP status of a bulk response must not be treated as sole proof that every document succeeded. Check the `errors` field and every element in `items`.

Example bulk request:

~~~http
POST _bulk
{"index":{"_index":"products","_id":"p-101"}}
{"name":"Wireless Mouse","price":"unknown","quantity":5}
{"index":{"_index":"products","_id":"p-102"}}
{"name":"USB Hub","price":24.9,"quantity":8}
~~~

The truncated response may contain one failed item and one succeeded item:

~~~json
{
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "products",
        "_id": "p-101",
        "status": 400,
        "error": {
          "type": "mapper_parsing_exception",
          "reason": "failed to parse field [price] of type [double]",
          "caused_by": {
            "type": "number_format_exception",
            "reason": "For input string: \"unknown\""
          }
        }
      }
    },
    {
      "index": {
        "_index": "products",
        "_id": "p-102",
        "status": 201,
        "result": "created"
      }
    }
  ]
}
~~~

In this example, document `p-102` is still indexed successfully even though `p-101` failed. Bulk consumers must inspect every item and classify retryable errors versus data errors requiring remediation. Never endlessly retry a document with an invalid data type, as each retry will fail identically.

Build a dead-letter queue (DLQ) or quarantine index to retain failing payloads along with source metadata, timestamp, target index, and failure reason. Preserve enough data to fix and replay while masking or stripping sensitive data from logs and observability systems.

## 3. Comparing Mappings Against Actual Documents

The first step is retrieving the mapping of the failing index:

~~~http
GET products/_mapping
~~~

You can retrieve the mapping for a specific field:

~~~http
GET products/_mapping/field/price
~~~

Compare the field path in the error against the document structure. For nested objects, a field can have a path like `customer.address.zip_code`. Verify each object level and the leaf data type.

Example expected mapping:

~~~json
{
  "properties": {
    "customer": {
      "properties": {
        "address": {
          "properties": {
            "zip_code": {
              "type": "keyword"
            }
          }
        }
      }
    }
  }
}
~~~

Corresponding document:

~~~json
{
  "customer": {
    "address": {
      "zip_code": "700000"
    }
  }
}
~~~

If the application sends `zip_code` as an object or a poorly structured nested array, the error may occur on a child field. Inspect the actual payload after all serialization, enrichment, and transformation steps—not just the in-memory object before sending the request.

### Checking Multiple Indices

If the error occurs when writing or querying through an alias or wildcard pointing to multiple indices, inspect each index's mapping and use the Field Capabilities API:

~~~http
POST products-*/_field_caps?fields=price,created_at,status
~~~

The API returns the field types used across the selected indices, along with `searchable` and `aggregatable` flags where applicable. If a field has multiple types across indices, unify the schema or separate index groups when querying.

Example: `products-2026.10` maps `price` as `double`, whereas `products-legacy` maps `price` as `keyword`. An application querying `products-*` may encounter discrepancies when sorting, aggregating, or running operations that require a uniform data type.

### Inspecting Documents and Payloads

When you know the document ID and index, retrieve the existing document if it has already been indexed:

~~~http
GET products/_doc/p-101
~~~

However, the failing document may not have been written to the index, so `GET` will not return the rejected payload. In that case, obtain the request from application logs, the DLQ, or the ingest system. Avoid logging entire documents in production if payloads contain personal data, secrets, or payment information.

Record at least these minimum details:

- Target index or data stream.
- Document ID or traceable business key.
- Failing field path.
- Field type in the mapping.
- Input type and value after serialization.
- Pipeline or transform that ran.
- Error type, `reason`, `caused_by`, and correlation ID.

## 4. Common Data Type Mismatches

### Numbers Sent as Invalid Strings

`integer`, `long`, `float`, or `double` fields require values convertible to numbers per the field's rules.

Mapping:

~~~json
{
  "properties": {
    "quantity": {
      "type": "integer"
    },
    "price": {
      "type": "double"
    }
  }
}
~~~

Invalid payload:

~~~json
{
  "quantity": "many",
  "price": "free"
}
~~~

Valid payload:

~~~json
{
  "quantity": 3,
  "price": 0.0
}
~~~

If the business needs to represent a state like `"free"`, do not put that string into a numeric field. Use a dedicated field such as `price_type` or `promotion_label`, keeping `price` consistently numeric.

### Numeric Strings and the coerce Option

Some numeric fields allow Elasticsearch to convert numeric strings such as `"12"` into numbers when `coerce` is enabled. Coercion can help with inconsistent sources, but should not be treated as a substitute for type validation in the application.

For integer types, coercion may truncate fractional parts in some cases. For example, passing `12.7` into an `integer` field may become `12` when coercion is enabled. This can silently alter data semantics if the application does not validate proactively.

You can inspect the `coerce` setting at the index or field level. Example setting the index default:

~~~json
PUT products-v2
{
  "settings": {
    "index.mapping.coerce": false
  },
  "mappings": {
    "properties": {
      "quantity": {
        "type": "integer"
      }
    }
  }
}
~~~

Index-level settings can be overridden at the field level if the field type supports it. Enable coercion only when the data contract permits the conversion and edge cases are tested.

### Dates in the Wrong Format

`date` fields only accept values matching one of their configured formats. A date string like `"29/11/2026"` may fail to parse under default formats if no matching pattern is configured.

Explicit format mapping:

~~~json
PUT events-v2
{
  "mappings": {
    "properties": {
      "occurred_at": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis||dd/MM/yyyy"
      }
    }
  }
}
~~~

Payloads accepted under the declared formats:

~~~json
{
  "occurred_at": "2026-11-29T10:30:00Z"
}
~~~

~~~json
{
  "occurred_at": "29/11/2026"
}
~~~

Standardize timezones and time representations in the application. A timestamp lacking a timezone may be interpreted using rules that mismatch business expectations. If source data arrives in multiple formats, normalize to ISO 8601 before indexing or declare formats intentionally.

### Object Sent as a Scalar or Vice Versa

Object mapping:

~~~json
{
  "properties": {
    "address": {
      "type": "object",
      "properties": {
        "city": {
          "type": "keyword"
        },
        "postal_code": {
          "type": "keyword"
        }
      }
    }
  }
}
~~~

Matching document:

~~~json
{
  "address": {
    "city": "Ho Chi Minh City",
    "postal_code": "700000"
  }
}
~~~

Invalid structure:

~~~json
{
  "address": "Ho Chi Minh City"
}
~~~

A field mapped as `object` cannot accept a scalar string in place of an object. Similarly, a field mapped as `keyword` cannot accept a JSON object.

If real data requires storing both a display string and structured address fields, design an explicit schema—such as `address_text` for the display string and `address` for the object.

### Object vs. Nested

Regular `object` fields flatten child values into the same internal document. The `nested` type creates separate hidden nested documents to preserve relationships among objects within an array.

Example `nested` mapping:

~~~json
{
  "properties": {
    "items": {
      "type": "nested",
      "properties": {
        "sku": {
          "type": "keyword"
        },
        "quantity": {
          "type": "integer"
        }
      }
    }
  }
}
~~~

Document:

~~~json
{
  "items": [
    {
      "sku": "SKU-1",
      "quantity": 2
    },
    {
      "sku": "SKU-2",
      "quantity": 1
    }
  ]
}
~~~

If the same field was already created as `object`, you cannot convert it directly to `nested` via a mapping update. When query semantics need to change, you must create a new index with the proper mapping and migrate the data.

### Arrays Containing Mixed Data Types

Elasticsearch does not have a dedicated array type in mappings. A field can accept multiple values of the same type, but every element must be compatible with the mapped type.

For example, a `keyword` field `tags` can accept:

~~~json
{
  "tags": ["database", "search", "observability"]
}
~~~

However, an array mixing objects and strings, or mixing non-numeric strings with numbers, can trigger parse errors or unintended mappings:

~~~json
{
  "quantity": [1, "many", 3]
}
~~~

Normalize arrays in the application, validate element types, and strip or quarantine invalid elements before sending.

### Booleans and Null Values

`boolean` fields require values Elasticsearch can convert according to the field type's rules. Arbitrary strings such as `"enabled"` or `"yes"` should not be sent unless they are in the supported set or normalized beforehand.

`null` values typically produce no indexed value for the field. If you need to distinguish `"no data"`, `"unknown"`, and `false`, design separate schema fields—such as adding `status` or `is_configured`—rather than overloading one field with multiple types.

## 5. Dynamic Mapping and Errors from Unstructured Incoming Data

When dynamic mapping is enabled, Elasticsearch automatically generates a mapping for a new field based on the first value it observes. This is convenient for flexible schemas, but risky if the same field arrives with varying types.

For example, the first document sends:

~~~json
POST events/_doc/1
{
  "response_time": 120
}
~~~

Elasticsearch may auto-map `response_time` as `long`. If a later document sends:

~~~json
POST events/_doc/2
{
  "response_time": "fast"
}
~~~

the second document cannot parse as `long` and triggers a `mapper_parsing_exception`.

This is why you should explicitly declare mappings for important fields before ingest. Never let a business field's type depend on whichever document arrives first.

### Choosing the Right Dynamic Policy

Three common options exist:

| `dynamic` Value | Behavior | When Appropriate |
|---|---|---|
| `true` | Auto-creates mappings for new fields | Controlled schema evolution with trusted data |
| `false` | Does not create mappings for new fields; fields can still remain in `_source` | Want to retain payloads without indexing unknown fields |
| `strict` | Rejects documents containing undeclared fields | Need a strict schema contract |

Example strict mapping:

~~~json
PUT orders-v2
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "total": {
        "type": "double"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
~~~

With `dynamic: "strict"`, unexpected fields will also cause documents to be rejected. This helps detect payload changes early, though the application must handle errors and maintain a schema update workflow.

`dynamic: false` fits cases where you want to keep extra fields in `_source` without adding them to the mapping. If an unknown field later needs to be searchable or aggregatable, add its mapping after evaluation.

### Using Dynamic Templates

Dynamic templates let you determine the mapping type of new fields based on field name or detected data type. For example, mapping all fields ending in `_id` as `keyword`:

~~~json
PUT telemetry-v2
{
  "mappings": {
    "dynamic_templates": [
      {
        "id_fields_as_keyword": {
          "match": "*_id",
          "mapping": {
            "type": "keyword"
          }
        }
      }
    ],
    "properties": {
      "message": {
        "type": "text"
      }
    }
  }
}
~~~

Dynamic templates help control new field groups, but they do not fix mismatched payloads. If `price` is already mapped as `double` and a document sends `"unknown"`, templates do not alter the existing mapping.

## 6. Using Ingest Pipelines to Normalize Data

An ingest pipeline can transform data before Elasticsearch applies mappings. It is the right place to normalize types from known sources—such as converting numeric strings to `double`, standardizing timestamps, or stripping invalid fields under business rules.

Example pipeline converting `price` to `double`. If conversion fails, the pipeline removes `price` from the document and sets a status flag for downstream handling:

~~~json
PUT _ingest/pipeline/normalize-product-price
{
  "description": "Normalize price from upstream payload",
  "processors": [
    {
      "convert": {
        "field": "price",
        "type": "double",
        "ignore_missing": true,
        "on_failure": [
          {
            "remove": {
              "field": "price"
            }
          },
          {
            "set": {
              "field": "price_parse_status",
              "value": "INVALID"
            }
          }
        ]
      }
    }
  ]
}
~~~

The target mapping must declare the marker field:

~~~json
PUT products-normalized
{
  "mappings": {
    "properties": {
      "price": {
        "type": "double"
      },
      "price_parse_status": {
        "type": "keyword"
      }
    }
  }
}
~~~

Before applying the pipeline to production data, test with the Simulate API:

~~~json
POST _ingest/pipeline/normalize-product-price/_simulate
{
  "docs": [
    {
      "_source": {
        "name": "Keyboard",
        "price": "89.5"
      }
    },
    {
      "_source": {
        "name": "Mouse",
        "price": "unknown"
      }
    }
  ]
}
~~~

Simulation output confirms valid documents convert to numbers and invalid documents are flagged per rules. The example above intentionally drops an invalid `price` field; if the business cannot afford to lose that value, route the document to a DLQ or quarantine index instead of ingesting it as if data were complete.

Pipelines should not silently turn invalid data into `0` or arbitrary defaults. Transformations can alter business semantics; maintain rules, metrics, and audits to track how many documents were converted or quarantined.

### Attaching a Pipeline to Index Requests

Invoke the pipeline via a query parameter:

~~~http
POST products-normalized/_doc?pipeline=normalize-product-price
{
  "name": "Keyboard",
  "price": "89.5"
}
~~~

With the Bulk API, you can specify a pipeline at the request level or per operation as supported by the API. Verify the pipeline actually ran by simulating it and sending a test document to a staging index.

## 7. Choosing the Fix That Matches Root Cause

Not every `mapper_parsing_exception` should be solved by changing mappings. Choose remediation based on the data contract.

| Root Cause | Appropriate Fix |
|---|---|
| Application serializes numbers into arbitrary strings | Fix serializer or validate DTO before sending |
| Valid numeric string rejected by current mapping config | Consider controlled `coerce` or normalize via pipeline |
| Date string in wrong format | Standardize timezone/format or explicitly define date formats |
| Object sent as scalar | Fix payload structure and upstream schema |
| Array mixes multiple types | Normalize element types or split fields by meaning |
| Dynamic mapping chose wrong type from first document | Declare explicit mapping/template and create a new index if type is locked |
| Multiple indices share field name with conflicting types | Use Field Capabilities API, standardize schema, or split queries |
| Document has unexpected field under `dynamic: strict` | Update schema contract or strip/handle field prior to indexing |

### When to Fix the Application or Pipeline

If the current mapping matches business requirements, fix the incoming data. For example, if `price` must be numeric, the upstream API must send a number rather than `"free"`. If `"free"` is a promotion status, move it to a separate field.

If multiple sources emit the same field in different formats, use an ingest pipeline to normalize before mapping. Test valid values, `null`, empty strings, out-of-range values, decimal separators, and timezones.

### When You Need a New Index

Once a field's data type is mapped, it cannot be changed directly via `PUT` mapping. For instance, you cannot change `price` from `keyword` to `double` simply by updating `properties`.

Standard procedure:

1. Define the new mapping and test against representative data.
2. Create the destination index with the correct schema.
3. Create an ingest pipeline or transformation script if needed.
4. Reindex from the old index to the new index.
5. Verify document counts, error records, mappings, and queries.
6. Synchronize writes occurring during the migration window.
7. Switch read/write aliases to the new index once verified.
8. Retain the old index per rollback windows and retention policy.

Create the destination index:

~~~json
PUT products-v2
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "name": {
        "type": "text"
      },
      "price": {
        "type": "double"
      },
      "price_parse_status": {
        "type": "keyword"
      },
      "quantity": {
        "type": "integer"
      }
    }
  }
}
~~~

Reindex and apply the normalization pipeline:

~~~json
POST _reindex
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2",
    "pipeline": "normalize-product-price"
  }
}
~~~

Reindex can fail on documents unrelated to the field currently under investigation. Inspect task results, processed document counts, and partial failures. For large datasets, use `wait_for_completion=false` and monitor the task rather than holding a long synchronous request open.

If the application is actively writing during reindex, ensure a change-synchronization mechanism. Options include pausing writes during a cutover window, controlled dual-writes, or replaying events from the source of truth. Switch aliases only after confirming no new writes are lost.

Example alias swap:

~~~json
POST _aliases
{
  "actions": [
    {
      "remove": {
        "index": "products-v1",
        "alias": "products"
      }
    },
    {
      "add": {
        "index": "products-v2",
        "alias": "products",
        "is_write_index": true
      }
    }
  ]
}
~~~

Both alias actions are sent in a single request so they take effect atomically together. Verify the alias points to the expected index before reopening writes.

## 8. Finding and Replaying Failed Documents

After fixing a mapping or pipeline, handle previously rejected documents. Elasticsearch does not automatically store failed documents for retries. If the application does not persist failing payloads, data can be lost from the ingest stream.

A DLQ should store:

- Original payload or a version with sensitive data masked.
- Target index and document ID.
- Failure timestamp and source system.
- Error type, `reason`, `caused_by`.
- Schema or pipeline version active when the error occurred.
- Processing state and retry count.

Replay workflow:

1. Confirm the new mapping and pipeline are deployed.
2. Select a small, representative batch of failed documents.
3. Run pipeline `_simulate` or index into a test index.
4. Replay using stable IDs to avoid creating duplicates.
5. Check every item's result in the Bulk API response.
6. Mark DLQ records as processed only after documents are successfully indexed and verified.
7. Gradually increase batch size while monitoring errors, throughput, and cluster health.

Do not delete DLQ records immediately upon resending a request. Delete or archive records only after confirmed success and as permitted by retention policies.

## 9. Preventing Recurring Errors at the Application Layer

Mappings act as a data contract between the application and Elasticsearch. Keep that contract in a verifiable, versioned location.

In the application:

- Use strongly typed DTOs instead of arbitrary `Map` structures for business fields.
- Validate numbers, dates, booleans, objects, and arrays before serialization.
- Standardize timezones and units of measurement.
- Distinguish missing fields, `null`, empty strings, and default values.
- Never reuse one field name for multiple meanings or types.
- Log schema versions and correlation IDs for traceability.

In Elasticsearch:

- Use explicit mappings for critical fields.
- Manage index templates so new indices share identical schemas.
- Use `dynamic: "strict"` where a strict contract is required.
- Use dynamic templates for field groups with clear naming rules.
- Use ingest pipelines to normalize heterogeneous upstream sources.
- Monitor bulk item failures and DLQ rates.
- Use the Field Capabilities API to detect mapping conflicts across indices.

### Versioning Schemas

When changing a field's type, create a new index version such as `products-v2` instead of trying to mutate the old field. Point applications at stable aliases so index transitions do not force every client to rename targets immediately.

Index templates apply mappings automatically to new indices:

~~~json
PUT _index_template/products-template
{
  "index_patterns": ["products-*"],
  "template": {
    "mappings": {
      "dynamic": "strict",
      "properties": {
        "name": {
          "type": "text"
        },
        "price": {
          "type": "double"
        },
        "quantity": {
          "type": "integer"
        },
        "created_at": {
          "type": "date"
        }
      }
    }
  }
}
~~~

Test templates before creating an index:

~~~http
POST _index_template/_simulate_index/products-2026.11
~~~

Updating a template affects only newly created or recreated indices matching the template; it does not alter field types in existing indices.

## 10. Monitoring Ingest and Mapping Errors

To detect errors before users report them, collect metrics in both the application and Elasticsearch.

Useful metrics:

- Total documents sent and successfully indexed.
- Count of bulk requests with `errors=true`.
- Failed item count by error type and index.
- Ratio of `mapper_parsing_exception` to total documents.
- DLQ record count and age of the oldest record.
- Retry counts and retry success rate.
- Ingest pipeline failure counts.
- Bulk processing time, indexing pressure, CPU, and disk I/O.
- Mapping field count and field-count growth rate.

Avoid using document IDs or payload values as high-cardinality metric labels. Use index name, pipeline, error type, and normalized ingest source. Detailed logs must enforce access controls and mask sensitive fields.

Check ingest pipeline statistics:

~~~http
GET _nodes/stats/ingest
~~~

Periodically verify mappings and field capabilities:

~~~http
GET products/_mapping
~~~

~~~http
POST products-*/_field_caps?fields=price,quantity,created_at
~~~

If error rates spike right after a release, compare the new release's schema version, serializer, templates, and pipelines against the previous version. Search by correlation ID to link application requests with bulk errors and Elasticsearch logs.

## 11. Practical Diagnostic Workflow

When receiving a `mapper_parsing_exception`, follow this sequence:

1. **Determine scope:** did the error come from the Index API or Bulk API; one index or many; one field or many?
2. **Read `caused_by`:** locate the deepest cause such as `number_format_exception` or date parse failure.
3. **Inspect mapping:** use `GET index/_mapping` or `GET index/_mapping/field/field_name`.
4. **Inspect payload:** extract the document from request logs or the DLQ and verify actual serialized types.
5. **Inspect pipelines:** check whether a pipeline transformed or modified the field; test with `_simulate`.
6. **Check peer indices:** use `_field_caps` when an alias or wildcard spans multiple indices.
7. **Pick the fix:** fix upstream, normalize via pipeline, adjust dynamic policy, or create a new index.
8. **Test with representative data:** verify valid values, `null`, empty strings, numeric boundaries, and malformed data.
9. **Replay failed documents:** process the DLQ in small batches and inspect every item.
10. **Monitor post-fix:** track error rates, ingest throughput, and mapping conflicts to confirm resolution.

Scenario example:

An application writes orders to an `orders` index. After deploying a new version, bulk requests start failing on multiple items at the `total` field. The mapping defines `total` as `double`, but the new release serializes monetary values as strings containing currency labels like `"1,250 USD"`.

Investigation reveals `caused_by` is a string-to-number conversion failure. The right fix is normalizing the amount to a numeric value in the application and storing the currency unit in a separate field like `currency`. Do not change `total` to `keyword` just to make new requests succeed, as that breaks numeric sorting and aggregations across the dataset.

After releasing the updated serializer, pull failed records from the DLQ, normalize them, replay in batches, and check each bulk item. Monitor `total` errors on new requests to confirm the error does not recur.

## 12. Common Handling Mistakes

- **Fixing only one sample document:** other payloads may still contain invalid types or formats.
- **Changing numeric fields to `keyword` to suppress errors:** sacrifices arithmetic, range queries, and numeric aggregations.
- **Enabling `coerce` globally without testing:** can silently distort data semantics, especially when decimals land in `integer` fields.
- **Using `ignore_malformed` on every field:** some fields support this setting, but it can drop invalid values and leave documents incomplete. Use only when accepted by business rules and monitored.
- **Letting dynamic mapping guess critical field types:** the first incoming document may lock in a type incompatible with future data.
- **Trying to update mapping to change an existing field's type:** Elasticsearch disallows changing types in place; a new index and data migration are required.
- **Ignoring Bulk API errors:** a single request can contain both succeeded and failed items.
- **Infinitely retrying malformed documents:** retries will never fix parsing causes.
- **Deleting DLQ records right after resending:** data can be lost if the replay also fails.
- **Failing to check mapping conflicts across indices:** queries over aliases or wildcards can encounter mismatched field types.

## 13. Checklist for Preventing mapper_parsing_exception

- [ ] Mappings for critical business fields are explicitly declared.
- [ ] DTO data types match Elasticsearch mappings.
- [ ] Date formats and timezones are standardized.
- [ ] Objects, nested fields, and arrays maintain consistent structures.
- [ ] Dynamic mapping policy matches desired schema strictness.
- [ ] Dynamic templates have clear rules and are tested.
- [ ] `coerce` is enabled only when conversions are semantically valid.
- [ ] Ingest pipelines are simulated with both valid and invalid inputs.
- [ ] Bulk consumers inspect `errors` and each item result.
- [ ] DLQ preserves enough metadata to fix and replay failures.
- [ ] Mapping conflicts across indices are checked via `_field_caps`.
- [ ] A new-index, reindex, and alias-swap workflow exists for field type changes.
- [ ] Error logs never expose sensitive payloads.
- [ ] Dashboards and alerts track ingest error rates.

`mapper_parsing_exception` signals that data sent to Elasticsearch violates the mapping contract at index time. By tracing the field, mapping, payload, and `caused_by`, you can clearly decide whether to fix the data source, normalize in a pipeline, or redesign the schema. Controlling data types across the application, templates, and ingest pipelines reduces recurring errors while preserving data quality for search and aggregations.
