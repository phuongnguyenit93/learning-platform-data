# Set, Rename, Remove, Convert, and Date Processors

**Chapter:** Ingest pipeline  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Scope:** Normalize documents during ingestion using the `set`, `rename`, `remove`, `convert`, and `date` processors; understand execution order, field paths, conditions, error handling, and pipeline simulation; attach pipelines to the Index/Bulk API; design safe input data and integrate with Java/Spring Data Elasticsearch.

## 1. What problem do ingest pipelines solve?

Data sent to Elasticsearch often comes from multiple sources with varying structures and formats:

- Legacy systems send product codes under `legacy_code`, while new systems expect `product_id`.
- Prices and stock counts arrive as strings such as `"1299.50"` or `"12"`.
- Timestamps may be ISO 8601, Unix seconds, or custom date-time strings.
- Some fields exist only for migration or debugging, or contain information that should not be stored in the index.
- Documents may omit optional fields or contain inconsistent data across sources.

If every application normalizes data in its own way, mappings easily develop conflicts, queries must handle multiple data shapes, and logic is duplicated across services.

An **ingest pipeline** lets Elasticsearch run a sequence of processors on a document before it is indexed. Each processor receives the current document, reads or modifies fields, and passes the result to the next processor.

This lesson focuses on five fundamental processors:

- **set:** assigns a value or creates a field.
- **rename:** renames a field or moves it to another path.
- **remove:** deletes fields that do not need to be stored.
- **convert:** converts data types.
- **date:** parses date-time strings and writes the timestamp to a target field.

These processors are typically combined in order: normalize field names, populate default values, convert types, parse dates, and then remove temporary fields or data that should not be stored.

### Learning objectives

After this lesson, learners will be able to:

- Explain ingest pipelines and processor order.
- Create, read, update, and delete pipelines.
- Use `set`, `rename`, `remove`, `convert`, and `date` for their intended purposes.
- Understand nested field paths and how to handle missing fields.
- Use `if`, `ignore_missing`, `override`, and `on_failure` appropriately.
- Simulate pipelines before writing real data.
- Attach pipelines to the Index API, Bulk API, or index defaults.
- Design mappings compatible with normalized data.
- Integrate pipelines in Java/Spring Data Elasticsearch.
- Control invalid data, sensitive information, and ingest costs.

## 2. How does a pipeline run?

An ingest pipeline is a list of processors executed sequentially on a document before it is written to an index.

~~~mermaid
flowchart TD
    A["Input document"] --> B["Processor 1: set / rename"]
    B --> C["Processor 2: convert"]
    C --> D["Processor 3: date"]
    D --> E["Processor 4: remove"]
    E --> F["Mapping and index document"]
    B -. "Error" .-> X["on_failure / error handling"]
    C -. "Error" .-> X
    D -. "Error" .-> X
~~~

For example, a product management system sends the document:

~~~json
{
  "legacy_code": "SKU-1001",
  "product_name": "Wireless Keyboard",
  "unit_price": "1299.50",
  "stock_count": "12",
  "created_at_raw": "2026-11-20 09:30:00",
  "source_system": "legacy-catalog",
  "temporary_trace": "batch-20261120-01"
}
~~~

The normalized document after the pipeline can become:

~~~json
{
  "product_id": "SKU-1001",
  "product_name": "Wireless Keyboard",
  "price": 1299.5,
  "stock": 12,
  "@timestamp": "2026-11-20T02:30:00Z",
  "source_system": "legacy-catalog"
}
~~~

In this example:

1. `rename` renames `legacy_code` to `product_id`.
2. `convert` converts `unit_price` to double and `stock_count` to integer.
3. `date` parses `created_at_raw` according to the source timezone and writes to `@timestamp`.
4. `remove` deletes source and temporary fields after conversion.

Order matters greatly. If `created_at_raw` is removed before the `date` processor runs, the pipeline will no longer have data to parse. If a field is renamed first and then converted, `convert` must reference the new field name.

### 2.1. Pipelines modify documents before indexing

Processors modify the ingest document within the pipeline context. Mapping is applied to the document after the pipeline completes. Therefore, if `convert` turns a string into a number, the field mapping should be numeric to accept the new value.

Pipelines do not replace mappings:

- `convert` does not automatically alter an existing mapping.
- `rename` does not automatically delete old mappings from the index.
- The `date` processor does not automatically fix a mistyped field mapping.
- If an index already has an incompatible mapping, you must design a new index and reindex according to a migration process.

### 2.2. Processors run sequentially

Each processor sees the results produced by the preceding processor. This is useful when:

- `set` creates a default field, then `convert` casts its type.
- `rename` standardizes a field name, then `date` parses that field.
- `date` creates a standard timestamp, then `remove` deletes the raw field.
- `set` adds metadata, then subsequent processors use that metadata in conditions.

Do not assume processors run in parallel or sort themselves alphabetically.

## 3. Preparing the lab index and data

Create an index for the catalog. The mapping reflects the data types after normalization.

~~~http
PUT /products-ingest-lab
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
      "product_name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      },
      "price": {
        "type": "double"
      },
      "stock": {
        "type": "integer"
      },
      "category": {
        "type": "keyword"
      },
      "source_system": {
        "type": "keyword"
      },
      "active": {
        "type": "boolean"
      },
      "@timestamp": {
        "type": "date"
      },
      "ingest_error": {
        "type": "object",
        "properties": {
          "message": {
            "type": "keyword",
            "ignore_above": 1024
          },
          "processor": {
            "type": "keyword"
          },
          "raw_date": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      }
    }
  }
}
~~~

The fields `legacy_code`, `unit_price`, `stock_count`, and `created_at_raw` are input fields; they will be transformed or removed before indexing. The target index mapping does not need to declare fields that have been removed.

If you want to keep source data for auditing, choose a separate raw field with explicit mapping instead of deleting everything. For example, you might keep `created_at_raw` in a raw archival index while omitting it from a search-facing index.

## 4. Set processor: creating or assigning values

The `set` processor assigns a value to a field. This is a straightforward way to:

- Create metadata such as `source_system`.
- Assign a default status.
- Create a fixed field to distinguish document types.
- Copy a value using a template from existing document fields.
- Populate a fallback value when a field is not yet present.

### 4.1. Assigning static values

~~~http
PUT /_ingest/pipeline/products-set-lab
{
  "description": "Set metadata and default product status",
  "processors": [
    {
      "set": {
        "field": "source_system",
        "value": "legacy-catalog",
        "override": false
      }
    },
    {
      "set": {
        "field": "status",
        "value": "pending_review",
        "override": false
      }
    }
  ]
}
~~~

Explanation:

- `field` is the path to write to.
- `value` is the assigned value.
- `override: false` preserves the existing value if the field already exists.
- `override` defaults to `true`; declaring `override` explicitly makes the pipeline's intent easier to read.

With `override: false`, the processor does not overwrite existing data. This is the appropriate choice when you only want to assign defaults.

### 4.2. Conditional set

You can use the `if` option to run the processor only when a condition is true. Conditions are written in Painless and can access the document context via `ctx`.

~~~http
PUT /_ingest/pipeline/products-set-conditional
{
  "processors": [
    {
      "set": {
        "if": "ctx.status == null",
        "field": "status",
        "value": "pending_review"
      }
    },
    {
      "set": {
        "if": "ctx.category == 'clearance'",
        "field": "review_required",
        "value": true
      }
    }
  ]
}
~~~

If the document already has a `status`, the first processor skips. If `category` is `clearance`, the second processor creates `review_required`.

The `if` condition only decides whether the processor runs. It is not a query filter on the index and does not replace authorization.

### 4.3. Setting values from another field with Mustache templates

The `set` processor supports templates to pull values from the document:

~~~http
PUT /_ingest/pipeline/products-set-template
{
  "processors": [
    {
      "set": {
        "field": "display_name",
        "value": "{{product_name}}"
      }
    },
    {
      "set": {
        "field": "audit.source",
        "value": "{{source_system}}"
      }
    }
  ]
}
~~~

Templates are rendered in the ingest context. If the source field is missing, the result may be empty; check an existence condition before using a template if the value is required.

Do not insert user-controlled strings into template structures or pipeline definitions. Input data should consist of validated document values.

### 4.4. Setting nested fields

Field paths can use dot notation:

~~~json
{
  "set": {
    "field": "metadata.ingest_source",
    "value": "partner-api"
  }
}
~~~

If `metadata` does not exist yet, Elasticsearch can create the required object path. If part of the path is currently a scalar instead of an object, the processor may fail due to a structural conflict.

### 4.5. Copying fields

The `set` processor supports `copy_from` to take a value from another field instead of a Mustache template:

~~~json
{
  "set": {
    "field": "normalized_name",
    "copy_from": "product_name",
    "override": false
  }
}
~~~

`copy_from` and `value` are two ways to supply data to `set`; do not configure both in the same processor. Verify support on your cluster version if the pipeline must be compatible across multiple versions.

## 5. Rename processor: normalizing field names

The `rename` processor moves a value from a source field to a target field. It is useful when multiple sources use different field names but the index requires a unified schema.

### 5.1. Basic field renaming

~~~http
PUT /_ingest/pipeline/products-rename-lab
{
  "processors": [
    {
      "rename": {
        "field": "legacy_code",
        "target_field": "product_id"
      }
    },
    {
      "rename": {
        "field": "unit_price",
        "target_field": "price"
      }
    }
  ]
}
~~~

After renaming:

- `legacy_code` is no longer at its old path.
- `product_id` receives the value of `legacy_code`.
- `unit_price` is moved to `price`.

`rename` does not convert data types. If `unit_price` is a string, `price` remains a string after renaming; a separate `convert` is needed if the target mapping is `double`.

### 5.2. Renaming nested fields

~~~json
{
  "rename": {
    "field": "customer.legacy_id",
    "target_field": "customer.customer_id"
  }
}
~~~

Dots represent object paths. Source and target fields must be compatible with the existing object structure.

### 5.3. When the target field already exists

By default, `rename` does not overwrite an existing target field. You can configure `override: true` if the intent is to replace the target value:

~~~json
{
  "rename": {
    "field": "legacy_code",
    "target_field": "product_id",
    "override": true
  }
}
~~~

If both source and target have values, `override: true` replaces the target with the source value. Define data precedence rules explicitly; do not apply `override: true` mechanically, as it can overwrite a canonical ID generated by an earlier system.

### 5.4. ignore_missing

If a document might not contain the source field, you can use `ignore_missing: true`:

~~~json
{
  "rename": {
    "field": "legacy_code",
    "target_field": "product_id",
    "ignore_missing": true
  }
}
~~~

When the field does not exist, the processor skips instead of failing the pipeline. Use `ignore_missing` only when the field is genuinely optional. If the field is required by the data contract, let the pipeline fail so upstream schema violations are caught.

## 6. Remove processor: dropping fields not meant for indexing

The `remove` processor deletes a field from the ingest document. Use it when:

- Removing temporary data after conversion.
- Dropping sensitive fields that should not be stored in the search index.
- Removing debug fields, large payloads, or metadata only relevant upstream.
- Standardizing the output schema.

### 6.1. Removing a single field

~~~http
PUT /_ingest/pipeline/products-remove-lab
{
  "processors": [
    {
      "remove": {
        "field": "temporary_trace"
      }
    }
  ]
}
~~~

The `temporary_trace` field will no longer appear in the indexed document if the processor runs successfully.

### 6.2. Removing multiple fields

To remove multiple paths, declare a `remove` processor for each field:

~~~json
{
  "processors": [
    {
      "remove": {
        "field": "temporary_trace",
        "ignore_missing": true
      }
    },
    {
      "remove": {
        "field": "debug_payload",
        "ignore_missing": true
      }
    },
    {
      "remove": {
        "field": "internal_note",
        "ignore_missing": true
      }
    }
  ]
}
~~~

Each `remove` processor deletes a field path. Separating each field into its own processor keeps the order and `ignore_missing` policy clear.

### 6.3. Removing nested fields

~~~json
{
  "remove": {
    "field": "customer.personal_phone",
    "ignore_missing": true
  }
}
~~~

If the last field inside an object is removed, an empty object structure may remain depending on the document and processor. If you need to remove the entire object, remove the corresponding object path.

### 6.4. Do not use remove as a substitute for input data protection policies

The `remove` processor only deletes a field from the indexed document. It does not remove data from:

- Source systems.
- Upstream logs or dead-letter queues.
- Other indices.
- Existing snapshots/backups.
- Message queues or analytics systems.

If a sensitive field should not pass through Elasticsearch, it is best to strip or minimize it at the source and in transit. Pipelines are an additional defense layer, not an entire privacy strategy.

## 7. Convert processor: converting data types

The `convert` processor converts a field's value type to be compatible with mappings and queries. Examples:

- String `"1299.50"` to `double`.
- String `"12"` to `integer`.
- String `"true"` to `boolean`.
- Numeric ID to `string` if required by the schema.

### 7.1. Converting string to double

~~~http
PUT /_ingest/pipeline/products-convert-lab
{
  "processors": [
    {
      "convert": {
        "field": "unit_price",
        "target_field": "price",
        "type": "double"
      }
    },
    {
      "convert": {
        "field": "stock_count",
        "target_field": "stock",
        "type": "integer"
      }
    }
  ]
}
~~~

With input:

~~~json
{
  "unit_price": "1299.50",
  "stock_count": "12"
}
~~~

The output contains numeric values:

~~~json
{
  "unit_price": "1299.50",
  "price": 1299.5,
  "stock_count": "12",
  "stock": 12
}
~~~

When `target_field` differs from the source field, the pipeline places the converted value at the target. The source field remains until it is removed. This is useful when you want to retain raw data for another processing step or for debugging.

### 7.2. Converting types in place on the source field

If `target_field` is not specified, `convert` replaces the value at the specified field:

~~~json
{
  "convert": {
    "field": "stock_count",
    "type": "integer"
  }
}
~~~

After the processor, `stock_count` becomes an integer. If the target mapping expects the field name `stock`, combine with `rename` or use `target_field`.

### 7.3. Common conversion types

Common types include:

| type | Result | Example input |
|---|---|---|
| integer | 32-bit integer | `"12"` |
| long | 64-bit integer | `"9000000000"` |
| float | Single-precision floating point | `"12.5"` |
| double | Double-precision floating point | `"1299.50"` |
| boolean | Boolean | `"true"` |
| string | String | `123` |
| ip | Valid IP address | `"192.0.2.10"` |
| auto | Automatically infer type from value | `"12"` |

Supported types and conversion details depend on the Elasticsearch version. Check the documentation for your version, especially for `auto` and `ip`. Do not assume every string can be converted to `boolean` or numeric types.

### 7.4. Converting arrays

If a field holds an array of values of the same type, `convert` can convert compatible elements. Test with real data for:

- Arrays containing `null` elements.
- Arrays mixing strings and numbers.
- Empty strings.
- Values outside numeric bounds.
- Non-convertible types.

Do not assume a single invalid element will automatically be skipped. A conversion error can cause the processor/pipeline to fail unless `ignore_failure` or `on_failure` is configured.

### 7.5. ignore_missing

~~~json
{
  "convert": {
    "field": "stock_count",
    "target_field": "stock",
    "type": "integer",
    "ignore_missing": true
  }
}
~~~

If the field does not exist or is `null` per processor semantics, `ignore_missing: true` allows skipping that case. A value that exists but cannot be converted is still a conversion error; do not use `ignore_missing` to hide format errors.

### 7.6. Convert does not replace business validation

The string `"999999999999999999999"` can exceed `integer` bounds. A price of `"0"` may convert successfully yet be invalid in business terms. `convert` only performs type conversion; you still need to check:

- Min/max bounds.
- Negative/positive values.
- NaN/Infinity if permitted by the type or source.
- Currency precision.
- Currency units.
- Other domain rules.

For currency, choose mapping and precision deliberately. Do not treat `double` as an exact representation for money; consider `scaled_float` with `scaling_factor` or representing minor units as `long` depending on requirements.

## 8. Date processor: parsing date and time

The `date` processor reads a date-time string or value from a source field, parses it using one or more formats, and writes the normalized timestamp into a target field. It is commonly used to generate `@timestamp` for events, logs, or historical data.

### 8.1. Basic syntax

~~~http
PUT /_ingest/pipeline/events-date-lab
{
  "processors": [
    {
      "date": {
        "field": "created_at_raw",
        "target_field": "@timestamp",
        "formats": [
          "ISO8601"
        ]
      }
    }
  ]
}
~~~

- `field` is the field containing the input date-time.
- `target_field` is the field receiving the parsed timestamp; the default is typically `@timestamp`.
- `formats` is the list of formats attempted to parse the value.

The `date` processor does not automatically fix mappings. The target field should have a `date` or `date_nanos` mapping depending on the required precision.

### 8.2. Multiple input formats

If sources send inconsistent timestamps, multiple formats can be declared:

~~~http
PUT /_ingest/pipeline/events-date-multi-format
{
  "processors": [
    {
      "date": {
        "field": "event_time",
        "target_field": "@timestamp",
        "formats": [
          "ISO8601",
          "yyyy-MM-dd HH:mm:ss",
          "UNIX",
          "UNIX_MS"
        ]
      }
    }
  ]
}
~~~

Elasticsearch tries the declared formats to parse the value. Keep the format list concise and aligned with the data source contract. An overly broad list can cause malformed data to accidentally parse under an unintended format.

Common special formats:

- `ISO8601`: ISO 8601 timestamp.
- `UNIX`: seconds since the Unix epoch.
- `UNIX_MS`: milliseconds since the Unix epoch.
- `UNIX_NANOS`: nanoseconds since the Unix epoch.
- Custom patterns using Java date format syntax.

### 8.3. Custom patterns

For example, a source sends date-times in day-month-year and 24-hour format:

~~~json
{
  "date": {
    "field": "created_at_raw",
    "target_field": "@timestamp",
    "formats": [
      "dd/MM/yyyy HH:mm:ss"
    ]
  }
}
~~~

The pattern must match the source data exactly. Distinguish:

- `MM` is month.
- `mm` is minute.
- `dd` is day of month.
- `HH` is hour 00–23.
- `hh` is hour 01–12 and typically requires an AM/PM marker.

Do not use an approximate pattern without testing it with simulate first.

### 8.4. Timezone

Sources may send local time without an offset. In that case, configure `timezone` so the parser interprets the instant correctly:

If `timezone` is not declared, the `date` processor uses UTC. Do not rely on the default timezone when the source actually sends local time.

~~~http
PUT /_ingest/pipeline/events-date-vietnam
{
  "processors": [
    {
      "date": {
        "field": "created_at_raw",
        "target_field": "@timestamp",
        "formats": [
          "yyyy-MM-dd HH:mm:ss"
        ],
        "timezone": "Asia/Ho_Chi_Minh",
        "locale": "ENGLISH"
      }
    }
  ]
}
~~~

For example, the input `"2026-11-20 09:30:00"` in `Asia/Ho_Chi_Minh` corresponds to `"2026-11-20T02:30:00Z"`. Elasticsearch stores instants as UTC epochs; when returned, `date` fields are typically serialized in ISO 8601 UTC format.

If the input already includes an explicit timezone offset, the offset in the input determines the instant. The `timezone` option mainly helps interpret inputs without a zone/offset. Do not add or subtract the offset a second time in the application after the parser has already handled it.

### 8.5. Locale

`locale` is needed when timestamps contain language-dependent month or day names:

The default locale is `ENGLISH`; declare `locale` explicitly when date-time strings depend on another language.

~~~json
{
  "date": {
    "field": "date_text",
    "target_field": "@timestamp",
    "formats": [
      "dd MMM yyyy"
    ],
    "locale": "ENGLISH"
  }
}
~~~

For example, `"20 Nov 2026"` relies on the locale to parse the month abbreviation. Choose a locale matching the source. For multilingual data, consider separate pipelines per source/locale instead of a single ambiguous parser.

### 8.6. Date processor and date mapping

The `date` processor parses data before indexing. The `date` mapping of the target field still needs to be compatible with the output value. If you need nanosecond precision, consider `date_nanos` and an appropriate format/source.

The `date` processor does not turn an arbitrary field into a `date` mapping. If a field is already mapped as `keyword` in the current index, having a pipeline write a timestamp there does not change the mapping and may cause a mapping conflict.

### 8.7. Handling invalid timestamps

An unparseable timestamp can fail the pipeline. You can use processor-level `on_failure` to flag the document and preserve the raw value:

~~~http
PUT /_ingest/pipeline/events-date-resilient
{
  "processors": [
    {
      "date": {
        "field": "created_at_raw",
        "target_field": "@timestamp",
        "formats": [
          "ISO8601",
          "yyyy-MM-dd HH:mm:ss"
        ],
        "timezone": "Asia/Ho_Chi_Minh",
        "on_failure": [
          {
            "set": {
              "field": "ingest_error.message",
              "value": "{{_ingest.on_failure_message}}"
            }
          },
          {
            "set": {
              "field": "ingest_error.raw_date",
              "copy_from": "created_at_raw"
            }
          }
        ]
      }
    }
  ]
}
~~~

Inside the handler, `_ingest.on_failure_message` contains the processor's error message. You can record the raw date for later remediation. Ensure proper mapping for `ingest_error` and a retention policy; do not dump full sensitive raw payloads into error fields.

## 9. Combining the five processors into a complete pipeline

Let's build a pipeline for the legacy catalog:

1. Assign `source_system` if not sent by upstream.
2. Rename `legacy_code` to `product_id`.
3. Convert `unit_price` to `price` and `stock_count` to `stock`.
4. Parse `created_at_raw` into `@timestamp` using `date`.
5. Remove source fields and `temporary_trace`.

~~~http
PUT /_ingest/pipeline/products-normalize-v1
{
  "description": "Normalize legacy product documents before indexing",
  "processors": [
    {
      "set": {
        "if": "ctx.source_system == null",
        "field": "source_system",
        "value": "legacy-catalog"
      }
    },
    {
      "rename": {
        "field": "legacy_code",
        "target_field": "product_id",
        "ignore_missing": false
      }
    },
    {
      "convert": {
        "field": "unit_price",
        "target_field": "price",
        "type": "double"
      }
    },
    {
      "convert": {
        "field": "stock_count",
        "target_field": "stock",
        "type": "integer"
      }
    },
    {
      "date": {
        "field": "created_at_raw",
        "target_field": "@timestamp",
        "formats": [
          "yyyy-MM-dd HH:mm:ss",
          "ISO8601"
        ],
        "timezone": "Asia/Ho_Chi_Minh"
      }
    },
    {
      "remove": {
        "field": "legacy_code",
        "ignore_missing": true
      }
    },
    {
      "remove": {
        "field": "unit_price",
        "ignore_missing": true
      }
    },
    {
      "remove": {
        "field": "stock_count",
        "ignore_missing": true
      }
    },
    {
      "remove": {
        "field": "created_at_raw",
        "ignore_missing": true
      }
    },
    {
      "remove": {
        "field": "temporary_trace",
        "ignore_missing": true
      }
    }
  ]
}
~~~

This pipeline assumes price, stock, and date fields are required to be valid. If the source may omit them or send invalid values, explicitly design `ignore_missing`/`on_failure` instead of silently discarding bad data.

### 9.1. Why this order?

| Order | Processor | Reason |
|---:|---|---|
| 1 | set | Populate metadata when missing |
| 2 | rename | Standardize identifier names |
| 3 | convert | Produce numeric values with the right types |
| 4 | date | Produce standard timestamps |
| 5 | remove | Delete source fields after they have been consumed |

If `remove` runs before `convert`/`date`, the source data is no longer available for conversion. If a field is renamed to another name, subsequent processors must use the new name.

### 9.2. Sample input

~~~json
{
  "legacy_code": "SKU-1001",
  "product_name": "Wireless Keyboard",
  "unit_price": "1299.50",
  "stock_count": "12",
  "category": "keyboard",
  "created_at_raw": "2026-11-20 09:30:00",
  "temporary_trace": "batch-20261120-01"
}
~~~

### 9.3. Expected output

~~~json
{
  "product_id": "SKU-1001",
  "product_name": "Wireless Keyboard",
  "price": 1299.5,
  "stock": 12,
  "category": "keyboard",
  "source_system": "legacy-catalog",
  "@timestamp": "2026-11-20T02:30:00Z"
}
~~~

The timestamp value is normalized to the corresponding UTC instant. Source fields have been converted or removed.

## 10. Error handling: ignore_failure, on_failure, and ignore_missing

A pipeline must distinguish three situations:

- The field does not exist.
- The processor encounters an error while processing an existing value.
- An error can be handled and the pipeline continues according to policy.

### 10.1. ignore_missing

`ignore_missing` is commonly available on processors that reference a source field, such as `rename`, `remove`, `convert`, or `date`. When enabled, missing fields are skipped according to the processor's semantics.

Example:

~~~json
{
  "remove": {
    "field": "debug_payload",
    "ignore_missing": true
  }
}
~~~

Use it when the field is optional. Do not use it to mask upstream omissions of a required field.

### 10.2. ignore_failure

`ignore_failure: true` skips errors from the processor and continues to the following processors:

~~~json
{
  "convert": {
    "field": "optional_rank",
    "type": "integer",
    "ignore_failure": true
  }
}
~~~

Be cautious: if conversion fails, the field may retain its original value and later processors may receive data of the wrong type. Use `ignore_failure` only when downstream logic accepts this state or another validation step is in place.

### 10.3. Processor-level on_failure

Errors can be handled right at the processor:

~~~json
{
  "convert": {
    "field": "unit_price",
    "target_field": "price",
    "type": "double",
    "on_failure": [
      {
        "set": {
          "field": "ingest_error.processor",
          "value": "convert_price"
        }
      },
      {
        "set": {
          "field": "ingest_error.message",
          "value": "{{_ingest.on_failure_message}}"
        }
      }
    ]
  }
}
~~~

Processor `on_failure` runs when that processor fails. Once the handler finishes, the pipeline can continue with the next processor. If the document needs to be flagged for inspection, set an explicit status field and map it.

### 10.4. Pipeline-level on_failure

You can declare `on_failure` outside the `processors` list to handle errors not caught by local handlers:

~~~http
PUT /_ingest/pipeline/products-with-error-handler
{
  "processors": [
    {
      "convert": {
        "field": "unit_price",
        "target_field": "price",
        "type": "double"
      }
    },
    {
      "date": {
        "field": "created_at_raw",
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
        "field": "ingest_error.message",
        "value": "{{_ingest.on_failure_message}}"
      }
    },
    {
      "set": {
        "field": "ingest_error.processor",
        "value": "{{_ingest.on_failure_processor_type}}"
      }
    }
  ]
}
~~~

Pipeline-level `on_failure` handles errors raised in the pipeline that were not handled by processor-level handlers. The handler should retain enough information to observe and fix the data, but should not write entire sensitive documents into error metadata.

### 10.5. Do not equate ignore_missing with ignore_failure

| Option | Scenario | Meaning |
|---|---|---|
| ignore_missing | Field does not exist | Skip missing field per processor |
| ignore_failure | Processor raises an error | Ignore error and continue |
| on_failure | Processor or pipeline fails | Run the defined handler chain |

A field may exist yet have an unparseable value. `ignore_missing` does not resolve that case. Conversely, `ignore_failure` can hide conversion errors that the system needs to detect.

## 11. Processor conditions and Mustache templates

### 11.1. if condition

Processors supporting the `if` option can run conditionally using a Painless expression:

~~~json
{
  "convert": {
    "if": "ctx.unit_price != null",
    "field": "unit_price",
    "target_field": "price",
    "type": "double"
  }
}
~~~

Conditions can be used to handle multiple source schemas:

~~~json
{
  "rename": {
    "if": "ctx.legacy_code != null && ctx.product_id == null",
    "field": "legacy_code",
    "target_field": "product_id"
  }
}
~~~

Conditions should be short, clear, and avoid complex logic. If a pipeline has many large branches, consider separate pipelines per source or clearly documented pipeline structures.

### 11.2. Mustache in set

The `set` processor supports Mustache templates to pull data from the context:

~~~json
{
  "set": {
    "field": "audit.message",
    "value": "Imported product {{product_id}} from {{source_system}}"
  }
}
~~~

Do not treat Mustache as a replacement for validation. If a field is missing, the rendered content may not match expectations. Use `if` or prior validation steps.

### 11.3. Pipeline parameterization

Pipelines can receive dynamic values through ingest metadata or appropriate API context mechanisms. Do not create a new pipeline definition for each document just to change a small value. For logic that varies by request, consider:

- Placing values inside the document under a controlled schema.
- Using processor `if` conditions to select branches.
- Using separate pipeline IDs per source or version.
- Using a `script` processor only when the logic genuinely requires scripting.

Keeping pipeline definitions stable makes administration, testing, and rollback easier.

## 12. Simulate API: verifying pipelines before indexing

Do not push a new pipeline to production without checking its output. The Simulate API lets you run a pipeline against sample documents without writing them to an index.

### 12.1. Simulating a stored pipeline

~~~http
POST /_ingest/pipeline/products-normalize-v1/_simulate?verbose=true
{
  "docs": [
    {
      "_source": {
        "legacy_code": "SKU-1001",
        "product_name": "Wireless Keyboard",
        "unit_price": "1299.50",
        "stock_count": "12",
        "category": "keyboard",
        "created_at_raw": "2026-11-20 09:30:00",
        "temporary_trace": "batch-20261120-01"
      }
    }
  ]
}
~~~

`verbose: true` shows the result after each processor, which is useful for pinpointing which step created an incorrect field or dropped data.

### 12.2. Simulating an inline pipeline

You can pass a pipeline definition directly to the simulate API:

~~~http
POST /_ingest/pipeline/_simulate
{
  "pipeline": {
    "processors": [
      {
        "set": {
          "field": "source_system",
          "value": "manual-test"
        }
      },
      {
        "convert": {
          "field": "stock_count",
          "target_field": "stock",
          "type": "integer"
        }
      }
    ]
  },
  "docs": [
    {
      "_source": {
        "stock_count": "15"
      }
    }
  ]
}
~~~

Inline simulation is useful when testing a small pipeline before creating a stored pipeline.

### 12.3. Testing multiple cases

A test suite should include:

- Valid document with all fields.
- Missing optional field.
- Missing required field.
- Valid numeric string.
- Invalid numeric string.
- ISO 8601 timestamp.
- Custom-pattern timestamp.
- Malformed timestamp.
- Target field already existing.
- Source field already renamed from a prior processing pass.

Do not test only a "happy" document. Production data often contains edge cases that ideal samples do not expose.

### 12.4. Simulate does not fully check target mappings

Simulate verifies processor behavior and document output. It does not replace testing real mappings, the Index API, or the Bulk API. After simulating:

1. Check the target mapping.
2. Index a few test documents into a staging index.
3. Check for mapping conflicts and inspect responses.
4. Only then roll out the pipeline to real workloads.

## 13. Attaching pipelines to the Index API and Bulk API

### 13.1. Calling a pipeline per request

~~~http
POST /products-ingest-lab/_doc?pipeline=products-normalize-v1
{
  "legacy_code": "SKU-2001",
  "product_name": "USB-C Hub",
  "unit_price": "49.90",
  "stock_count": "30",
  "category": "accessory",
  "created_at_raw": "2026-11-21 10:00:00"
}
~~~

The `pipeline` parameter specifies the ingest pipeline to execute for the request. The pipeline runs before the document is indexed.

### 13.2. Bulk API

~~~http
POST /products-ingest-lab/_bulk?pipeline=products-normalize-v1
{"index":{"_id":"SKU-2002"}}
{"legacy_code":"SKU-2002","product_name":"USB-C Cable","unit_price":"12.50","stock_count":"100","category":"accessory","created_at_raw":"2026-11-21 11:00:00"}
{"index":{"_id":"SKU-2003"}}
{"legacy_code":"SKU-2003","product_name":"Wireless Mouse","unit_price":"25.00","stock_count":"40","category":"accessory","created_at_raw":"2026-11-21 12:00:00"}
~~~

The `pipeline` query parameter applies to eligible operations in the bulk request. Check item-level errors in the Bulk response; the HTTP request can return success while individual items still fail.

### 13.3. Default pipeline

You can configure the `index.default_pipeline` index setting so a pipeline runs automatically when the request does not specify a pipeline:

~~~http
PUT /products-default-pipeline-lab
{
  "settings": {
    "index.default_pipeline": "products-normalize-v1"
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "price": { "type": "double" },
      "stock": { "type": "integer" },
      "@timestamp": { "type": "date" }
    }
  }
}
~~~

If a request specifies another pipeline, the request pipeline can override the default pipeline. The value `pipeline=_none` skips the default pipeline for that request; the final pipeline, if configured, still runs.

### 13.4. Final pipeline

`index.final_pipeline` specifies the last pipeline to run after the pipeline chosen by the request/default pipeline. The final pipeline is always applied per the index setting and cannot be skipped by setting `pipeline=_none`.

The final pipeline is useful for mandatory normalization or control steps that callers must not bypass arbitrarily. However, be cautious because every ingest request to the index is affected; changing the final pipeline can impact all producers.

### 13.5. Reading and deleting pipelines

Read a pipeline:

~~~http
GET /_ingest/pipeline/products-normalize-v1
~~~

List pipelines:

~~~http
GET /_ingest/pipeline
~~~

Delete a lab pipeline:

~~~http
DELETE /_ingest/pipeline/products-normalize-v1
~~~

Delete a pipeline only after confirming that no index settings or producers still reference that ID.

## 14. Java and Spring Data Elasticsearch

### 14.1. Creating pipelines with the Elasticsearch Java API Client

The Java API Client provides requests for ingest pipelines. Conceptual example:

~~~java
// PSEUDOCODE: generated builders and models differ by Elasticsearch Java API Client version.
PutPipelineRequest request = PutPipelineRequest.of(p -> p
    .id("products-normalize-v1")
    .description("Normalize legacy product documents")
    .processors(List.of(
        setProcessor("source_system", "legacy-catalog"),
        renameProcessor("legacy_code", "product_id"),
        convertProcessor("unit_price", "price", "double"),
        convertProcessor("stock_count", "stock", "integer"),
        dateProcessor(
            "created_at_raw",
            "@timestamp",
            List.of("yyyy-MM-dd HH:mm:ss", "ISO8601"),
            "Asia/Ho_Chi_Minh"
        ),
        removeProcessor(List.of(
            "legacy_code",
            "unit_price",
            "stock_count",
            "created_at_raw",
            "temporary_trace"
        ))
    ))
);

client.ingest().putPipeline(request);
~~~

This is pseudocode illustrating structure. Processor model names, generated builders, configuration map creation, and `putPipeline` overloads depend on the client version. Use REST JSON as the reference contract and inspect the actual JSON request before deployment.

### 14.2. Indexing documents through a pipeline

Pseudocode with the Java API Client:

~~~java
// PSEUDOCODE: verify index/pipeline builders against your client version.
IndexRequest<ProductInput> request = IndexRequest.of(i -> i
    .index("products-ingest-lab")
    .id("SKU-2001")
    .pipeline("products-normalize-v1")
    .document(input)
);

IndexResponse response = client.index(request);
~~~

The application sends the raw document and specifies the pipeline ID. Elasticsearch normalizes the document before indexing.

### 14.3. Spring Data Elasticsearch

Spring Data Elasticsearch provides `ElasticsearchOperations` and repository abstractions. For ingest pipelines:

- Create pipelines via the Elasticsearch Java API Client or an appropriate management API.
- When indexing, pass the pipeline ID via the request options/API supported in your Spring Data version.
- If the current abstraction does not expose the pipeline parameter, use the Elasticsearch Java API Client directly for that index operation.
- Do not duplicate the exact same normalization logic in both the application and the ingest pipeline without a clear contract; doing so can lead to converting or renaming twice.

A service typically follows this structure:

1. Validate the input request at the application boundary.
2. Select a pipeline ID from an allowlist based on source type.
3. Send the raw document via the Index/Bulk API.
4. Inspect item-level errors.
5. Map responses and correlation IDs for observability.

### 14.4. Pipeline IDs must not be freely chosen by clients

Do not accept arbitrary pipeline IDs from end users. The API should map a source type or schema version to preconfigured pipeline IDs. This prevents clients from invoking pipelines outside business scope and avoids creating dependencies on internal pipeline names.

## 15. Designing pipelines for long-term operation

### 15.1. Idempotence and retries

Bulk requests may be retried after timeouts or network errors. Pipelines should behave stably when the same document is submitted again:

- `set` with `override: false` if only adding defaults.
- `rename` with `ignore_missing: true` if the source might already be normalized, while handling target collisions.
- `convert` can be repeated on a value already in the target type if the processor supports that conversion.
- `remove` with `ignore_missing: true` prevents retries from failing when the field has already been removed.
- `date` parsers must accept the actual input format and avoid misparsing already-normalized timestamps.

Do not assume every pipeline is automatically idempotent. Design retries around the data contract and test simulating multiple times using the output of the previous pass.

### 15.2. Versioning pipelines

Use clear IDs such as:

- `products-normalize-v1`
- `products-normalize-v2`
- `events-normalize-v1`

Change workflow:

1. Create a new version ID.
2. Simulate both existing and new test suites.
3. Test indexing into staging.
4. Compare document outputs and mappings.
5. Switch producers/index settings to the new version.
6. Monitor ingest errors and latency.
7. Retain the old version for the required rollback window.
8. Delete the old version once no callers remain.

`PUT` on the same ID updates the existing pipeline; callers may immediately experience the new logic once the change is applied. Using separate version IDs reduces the risk of unexpected rollouts.

### 15.3. Separating pipelines by source

If source A sends ISO 8601 and source B sends dates in `dd/MM/yyyy` format, avoid creating a single pipeline with too many ambiguous branches. You can use separate pipelines per source contract, or one main pipeline with clear conditions.

### 15.4. Choosing which fields to keep

Every field should serve a purpose:

- Normalized fields for querying/aggregations.
- Raw fields needed for auditing or replay.
- Temporary fields used only for conversion.
- Sensitive fields to be removed or reduced in precision.

Do not delete raw fields before confirming the target values are created successfully if the source data is needed for recovery.

### 15.5. Observability and error monitoring

Monitor:

- Bulk item failure rate.
- Processor errors by type/tag.
- Number of documents going through `on_failure`.
- Ingest latency and throughput.
- Mapping conflicts.
- Rate of documents missing normalized fields.
- Count of invalid fields by source system/schema version.

Use processor `tag`/`description` to identify steps in logs and errors. Avoid storing raw payloads or personal information in error fields.

## 16. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| `rename` fails because field does not exist | Source did not send required field | Check schema or use `ignore_missing` deliberately |
| `rename` reports target already exists | Target field has a value and `override` is false | Define which source takes priority; use `override: true` only when needed |
| `convert` reports parse error | String is not a valid number/boolean | Validate upstream, use `on_failure`, or apply a quarantine policy |
| Mapping conflict after `convert` | Target mapping has the wrong type | Verify mapping before indexing |
| `date` processor fails to parse | Format or timezone does not match | Check formats, locale, and simulate |
| Timestamp offset by hours | Local time interpreted under wrong timezone | Declare the source's IANA timezone |
| Raw field still remains | Missing `remove` or wrong path in `remove` | Check order and field path |
| Field removed before `convert` | `remove` processor placed too early | Move `remove` toward the end of the pipeline |
| Pipeline fails when optional field is missing | `ignore_missing` not enabled | Enable according to data contract |
| Conversion error is hidden | Uncontrolled use of `ignore_failure` | Record error or use `on_failure` |
| Bulk returns HTTP 200 but some documents fail | Bulk item-level errors | Inspect `response.errors` and every item |
| Request does not run expected pipeline | Wrong pipeline ID or different default/request setting | Check `pipeline` parameter and index settings |
| New pipeline affects all producers | Updated the same shared pipeline ID | Version IDs and roll out with control |
| Repeated pipeline execution loses data | `rename`/`set`/`remove` not idempotent with schema | Test retries and handle target collisions |
| Simulate passes but indexing fails | Mapping or ingest/index integration mismatch | Test on a staging index with real mappings |
| Ingest latency increases | Too many processors/scripts or complex parsing | Measure each step, reduce logic, and normalize at the source |

## 17. Pre-production checklist

- [ ] Input and output schemas are defined.
- [ ] Target index mapping matches data types after the pipeline.
- [ ] Processors run in the correct dependency order.
- [ ] `set` has the appropriate `override` setting.
- [ ] `rename` handles target collisions and missing fields.
- [ ] `remove` deletes only fields that are no longer needed.
- [ ] `convert` checks value ranges and data types.
- [ ] `date` formats match all valid source formats.
- [ ] Timezone and locale are determined by source.
- [ ] `on_failure`/`ignore_failure` reflect the error policy.
- [ ] Simulated with verbose mode and tested with invalid data as well.
- [ ] Tested Bulk item-level errors.
- [ ] Pipeline IDs are managed/versioned.
- [ ] Default/final pipelines are clearly understood.
- [ ] Retries do not cause data loss or uncontrolled errors.
- [ ] Sensitive fields are handled according to privacy policy.
- [ ] Ingest throughput and latency have been measured.
- [ ] Rollback plan and pipeline owner are defined.

## 18. Self-check questions

1. At what point in the document indexing lifecycle does an ingest pipeline run?
2. Do processors run in parallel or sequentially?
3. How does `set` differ in behavior from `rename`?
4. What does `override: false` mean for `set`?
5. Does `rename` automatically convert field types?
6. When `target_field` already exists, how does `rename` behave?
7. How does `ignore_missing` differ from `ignore_failure`?
8. How can the `remove` processor delete multiple fields?
9. What error cases need attention when converting strings to `double`?
10. Does `convert` automatically change the mapping?
11. What information does the `date` processor need to parse a timestamp?
12. How does `timezone` affect timestamps without an offset?
13. When the input already has an offset, should the application add a timezone offset again?
14. Why must raw fields be removed after conversion rather than before?
15. What issues does the Simulate API help uncover, and which checks does it not replace?
16. How does a default pipeline differ from a final pipeline?
17. Why does HTTP 200 from the Bulk API not guarantee all items succeeded?
18. What error metadata can `on_failure` record?
19. Why should pipeline IDs be versioned?
20. How should a pipeline be designed to withstand retries?

### Scenario exercise

A catalog system receives data from three sources:

- Legacy system sends `legacy_code`, `unit_price` as a string, and `created_at` in Vietnam time.
- Partner API sends `productCode`, `price` as numeric, and ISO 8601 timestamps with offset.
- Batch import sends `stock_count` as a string, may omit `category`, and includes `temporary_trace`.

Design:

1. A unified target mapping.
2. Pipelines for each source contract or one clear conditional pipeline.
3. `set` for default `category`/source metadata where permitted.
4. `rename` for product codes to `product_id`.
5. `convert` for price and stock.
6. `date` parsing with accurate formats/timezones.
7. `remove` for `temporary_trace` and raw fields after conversion.
8. `on_failure` for conversion/date errors.
9. Simulate tests with missing data, wrong formats, and target collisions.
10. Versioning, Bulk API rollout, and rollback.
11. Checks for mapping conflicts, privacy, and ingest latency.

Explain why `ignore_failure` should not be used for every processor and why mappings must be designed around the final output of the pipeline.

## 19. References

- [Ingest pipelines](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/ingest-pipelines) — pipeline concepts, processors, simulate, and usage.
- [Set processor](https://www.elastic.co/docs/reference/enrich-processor/set-processor) — assigning values to fields.
- [Rename processor](https://www.elastic.co/docs/reference/enrich-processor/rename-processor) — moving fields and handling target collisions.
- [Remove processor](https://www.elastic.co/docs/reference/enrich-processor/remove-processor) — deleting fields from documents.
- [Convert processor](https://www.elastic.co/docs/reference/enrich-processor/convert-processor) — converting data types.
- [Date processor](https://www.elastic.co/docs/reference/enrich-processor/date-processor) — parsing date-time strings, formats, timezone, and locale.
- [Simulate pipeline API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ingest-simulate) — simulating pipelines on sample documents.
- [Index API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-index) — indexing documents and selecting pipelines.
- [Bulk API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk) — ingesting multiple documents and inspecting item-level errors.

**Completion criteria:** Learners can build ingest pipelines using `set`, `rename`, `remove`, `convert`, and `date` in the proper order; handle missing fields, target collisions, mistyped data, and multi-format timestamps; simulate pipelines before indexing; attach pipelines to the Index/Bulk API or default/final pipelines; and design controlled mappings, error handling, versioning, retries, and Java/Spring Data Elasticsearch integrations.
