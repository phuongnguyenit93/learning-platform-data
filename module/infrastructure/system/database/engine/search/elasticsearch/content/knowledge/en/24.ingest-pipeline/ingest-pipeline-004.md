# Foreach, Script, and if Conditions in Processors

## 1. Objectives and context

This lesson belongs to the **Ingest pipeline** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. Elasticsearch can transform documents before writing them to an index through an ingest pipeline. Each pipeline consists of sequentially executed processors; processors can normalize fields, drop redundant data, extract attributes, or enrich a document before it is indexed.

Real-world documents often contain arrays of objects such as `items`, `products`, `events`, or `addresses`; sometimes data is structured as an object map. We need to apply the same transformation to every element, execute a processor only when a condition holds, or apply multi-field logic that built-in processors cannot express.

Three mechanisms in this lesson address those needs:

- **foreach processor** iterates over elements of an array or object and runs a processor on the current element.
- **script processor** runs Painless in the ingest context, allowing you to read and modify the document via the `ctx` variable.
- **if condition** decides whether a processor should run on the current document.

After this lesson, you will be able to:

1. Explain how processors execute sequentially in an ingest pipeline.
2. Use `foreach` for value arrays, object arrays, and object maps.
3. Access the current element via `_ingest._value` and object keys via `_ingest._key`.
4. Use `ignore_missing`, `ignore_failure`, and `on_failure` for their intended purposes.
5. Write Painless scripts in the ingest context to add, modify, or remove fields.
6. Pass `params` and check for `null`, data types, and boundary values.
7. Use `if` to run processors conditionally and understand that `ctx` in conditions is read-only.
8. Combine `foreach`, `script`, and `if` in an order-processing pipeline.
9. Test pipelines using `_simulate` before indexing real data.
10. Evaluate performance, idempotence, security, and Java/Spring Boot integration.

> **Principle:** Use built-in processors for simple operations; use `foreach` to apply that operation to each element; use Painless only when multi-field logic or business branching is required. Write clear conditions, test missing/mistyped data, and measure costs under realistic workloads.

## 2. How does an ingest pipeline process documents?

An ingest pipeline runs before Elasticsearch writes a document to an index or data stream. Processors in the `processors` array execute in the order declared. Downstream processors see the changes made by upstream processors.

~~~mermaid
flowchart TD
    INPUT["Input document"] --> P1["Processor 1"]
    P1 --> P2["Processor 2"]
    P2 --> IF{"if condition"}
    IF -->|true| P3["Conditional processor"]
    IF -->|false| NEXT["Skip processor"]
    P3 --> NEXT
    NEXT --> INDEX["Index transformed document"]
~~~

Example pipeline:

~~~http
PUT _ingest/pipeline/normalize-catalog
{
  "description": "Normalize catalog documents before indexing",
  "processors": [
    {
      "trim": {
        "field": "title",
        "ignore_missing": true
      }
    },
    {
      "lowercase": {
        "field": "brand",
        "ignore_missing": true
      }
    },
    {
      "set": {
        "if": "ctx.status == null",
        "field": "status",
        "value": "active"
      }
    }
  ]
}
~~~

In this example, `trim` removes extra whitespace from `title`, `lowercase` normalizes `brand`, and `set` assigns `status=active` only if the document does not already have a `status`.

Pipelines do not run in the background when users search. They run on the ingest path when a document is indexed or when an operation such as reindex or update-by-query is configured to use a pipeline.

### 2.1. Ingest nodes and privileges

Nodes with the `ingest` role execute pipelines. A cluster needs at least one ingest node to run ingest pipelines. Under heavy ingest loads, consider dedicated ingest nodes to isolate pipeline processing CPU from data/search workloads.

Pipelines are stored in the cluster state. Managing pipelines requires the `manage_pipeline` cluster privilege; simulating pipelines requires appropriate pipeline read privileges.

### 2.2. Pipelines process one document at a time

An ingest pipeline operates on one document at a time. `foreach` only transforms elements inside the current document; it does not split one document into multiple independent documents.

If you need to split one event into multiple documents, use a different design—such as splitting the event into multiple index operations at the application layer or an appropriate pipeline. Do not confuse iterating over an array with creating multiple documents.

## 3. How does the foreach processor work?

`foreach` takes a field name containing an array or object and a processor to execute for each element:

~~~json
{
  "foreach": {
    "field": "field_name",
    "processor": {
      "processor_name": {
        "field": "_ingest._value"
      }
    }
  }
}
~~~

Two required properties:

- **field**: the field containing the array or object to iterate over.
- **processor**: a single processor executed for each element.

Common properties:

| Property | Meaning |
|---|---|
| `ignore_missing` | If `true`, skip when the field is missing or `null` |
| `if` | Condition to run the entire `foreach` |
| `ignore_failure` | Ignore errors per processor configuration |
| `on_failure` | Processors to handle errors when `foreach` fails |
| `tag` | Label to identify the processor in logs/debugging |
| `description` | Description of the processor's purpose |

`ignore_missing` defaults to `false`. It handles missing or `null` fields; it is not a mechanism to coerce a mistyped value into an array.

### 3.1. Current element: _ingest._value

On each iteration, Elasticsearch places the current element's value in the ingest metadata `_ingest._value`.

- For a string array, `_ingest._value` is the current string.
- For an object array, `_ingest._value` is the entire current object, including its child fields.
- For an object map, `_ingest._value` is the value of the current entry.

You can access child fields using dot notation, such as `_ingest._value.sku` or `_ingest._value.name`.

### 3.2. Object key: _ingest._key

When iterating over an object, Elasticsearch places the current key name in `_ingest._key` as a string. This metadata has no equivalent meaning for array elements.

You can read or modify `_ingest._key`. Modifying the key renames the entry in the object map; ensure the new key does not overwrite or collide with another entry.

### 3.3. Iteration does not copy the document

The processor wrapped inside `foreach` operates directly on the current element of the field. Once completed, the array/object in the document holds the transformed values.

If the processor fails, behavior depends on `on_failure` and `ignore_failure`; do not assume the entire loop automatically rolls back like a database transaction.

## 4. Foreach with simple value arrays

Suppose a document contains `tags`:

~~~json
{
  "product_id": "P-100",
  "tags": [
    "  AUDIO ",
    "Wireless",
    "Bluetooth"
  ]
}
~~~

We want to normalize each tag to lowercase and strip whitespace.

~~~http
PUT _ingest/pipeline/normalize-tags
{
  "description": "Normalize each tag",
  "processors": [
    {
      "foreach": {
        "field": "tags",
        "ignore_missing": true,
        "processor": {
          "trim": {
            "field": "_ingest._value"
          }
        }
      }
    },
    {
      "foreach": {
        "field": "tags",
        "ignore_missing": true,
        "processor": {
          "lowercase": {
            "field": "_ingest._value"
          }
        }
      }
    }
  ]
}
~~~

Result:

~~~json
{
  "product_id": "P-100",
  "tags": [
    "audio",
    "wireless",
    "bluetooth"
  ]
}
~~~

The two `foreach` processors run one after another. Each `foreach` wraps only a single processor. If you want to perform multiple complex operations inside one loop, you can wrap a `script` processor, or structure the pipeline clearly with separate steps.

### 4.1. Missing fields and empty arrays

- If `tags` does not exist or is `null`, `ignore_missing: true` makes `foreach` skip the field.
- If `tags` is an empty array, there are no elements to process.
- If `tags` has a value that is neither an array nor an object, the request may fail due to an incompatible data type.
- If an element has a type incompatible with the inner processor, handle the error according to your configuration and real data.

Do not use `ignore_missing` to hide schema errors. If a field must always be an array, validate it and flag invalid documents instead of silently skipping.

## 5. Foreach with object arrays

This is a common case for orders, shopping carts, products, and events.

Input document:

~~~json
{
  "order_id": "ORD-2001",
  "items": [
    {
      "sku": " SKU-A01 ",
      "name": "Wireless Headphone",
      "legacy_code": "OLD-01"
    },
    {
      "sku": " SKU-B02 ",
      "name": "USB Microphone",
      "legacy_code": "OLD-02"
    }
  ]
}
~~~

Normalize SKUs and remove the legacy field in each element:

~~~http
PUT _ingest/pipeline/normalize-order-items
{
  "processors": [
    {
      "foreach": {
        "field": "items",
        "ignore_missing": true,
        "processor": {
          "trim": {
            "field": "_ingest._value.sku",
            "ignore_missing": true
          }
        }
      }
    },
    {
      "foreach": {
        "field": "items",
        "ignore_missing": true,
        "processor": {
          "uppercase": {
            "field": "_ingest._value.sku",
            "ignore_missing": true
          }
        }
      }
    },
    {
      "foreach": {
        "field": "items",
        "ignore_missing": true,
        "processor": {
          "remove": {
            "field": "_ingest._value.legacy_code",
            "ignore_missing": true
          }
        }
      }
    }
  ]
}
~~~

After processing, `items` contains trimmed and uppercased SKUs without `legacy_code`.

### 5.1. Why use _ingest._value.sku?

If you use the document-level field `items.sku`, you are targeting the document's field path and may encounter different semantics when the field is an array of objects. Inside a processor wrapped by `foreach`, `_ingest._value.sku` explicitly identifies the child field of the current object.

### 5.2. Missing child fields

`ignore_missing: true` on the child processor skips elements without `sku` or `legacy_code`. However, if a missing SKU is a business violation, record an error or route the document to a separate processing flow. Ignoring an error does not mean the data is valid.

### 5.3. Transformation order

`trim` runs before `uppercase`, so the result has no leading or trailing whitespace and is uppercased. Reversing the order might still produce the same final result in this example, but for other transformations order can change the outcome. Document the pipeline order explicitly as part of the data contract.

## 6. Foreach with object maps

`foreach` can also iterate over object maps, not just arrays.

Example:

~~~json
{
  "products": {
    "widget-01": {
      "display_name": "  Smart Widget ",
      "enabled": true
    },
    "widget-02": {
      "display_name": "USB Widget",
      "enabled": true
    }
  }
}
~~~

Normalize the display name of each entry:

~~~http
PUT _ingest/pipeline/normalize-product-map
{
  "processors": [
    {
      "foreach": {
        "field": "products",
        "processor": {
          "trim": {
            "field": "_ingest._value.display_name",
            "ignore_missing": true
          }
        }
      }
    },
    {
      "foreach": {
        "field": "products",
        "processor": {
          "uppercase": {
            "field": "_ingest._value.display_name",
            "ignore_missing": true
          }
        }
      }
    }
  ]
}
~~~

`_ingest._value` represents the value object of the current entry; `_ingest._key` is the key such as `widget-01`.

### 6.1. Renaming object keys

You can use the `set` processor to set `_ingest._key` from a child field:

```json
{
  "foreach": {
    "field": "products",
    "processor": {
      "set": {
        "field": "_ingest._key",
        "value": "{{_ingest._value.display_name}}"
      }
    }
  }
}
```

This operation changes the entry's key to `display_name`. It is a structural change, not just a value change. If two entries share the same `display_name`, the new keys may collide; guarantee uniqueness before applying.

If `display_name` is empty and the processor sets the key to an empty string, the behavior may remove the entry from the object according to `foreach` semantics. Test this case with `_simulate` before using it in production.

## 7. Nesting foreach and handling multi-level structures

Documents can contain nested arrays—for example, an order has `items`, and each item has `discounts`:

~~~json
{
  "order_id": "ORD-3001",
  "items": [
    {
      "sku": "SKU-A",
      "discounts": [
        {
          "code": "SUMMER",
          "amount_minor": 10000
        },
        {
          "code": "VIP",
          "amount_minor": 5000
        }
      ]
    }
  ]
}
~~~

You can iterate over `items`, and then use a nested `foreach` on a child field of the current element:

~~~json
{
  "foreach": {
    "field": "items",
    "processor": {
      "foreach": {
        "field": "_ingest._value.discounts",
        "ignore_missing": true,
        "processor": {
          "uppercase": {
            "field": "_ingest._value.code",
            "ignore_missing": true
          }
        }
      }
    }
  }
}
~~~

In the outer loop, `_ingest._value` represents the current item. The inner loop targets `discounts` of that item; inside the inner loop's processor, `_ingest._value` represents the current discount.

Deeply nested structures make pipelines harder to read and error handling harder to manage. If the logic becomes too complex, consider a single `script` processor with clear type/null checks or normalizing the data at the application layer before sending it to Elasticsearch.

## 8. Script processor and the Painless ingest context

The `script` processor executes an inline script or stored script against the incoming document. The default language is Painless and the script runs in the ingest processor context.

Common properties:

| Property | Role |
|---|---|
| `source` | Inline script content |
| `id` | ID of a stored script |
| `lang` | Script language; defaults to Painless |
| `params` | Input parameters for the script |
| `if` | Condition to run the script |
| `tag` | Label for debugging |
| `description` | Purpose description |
| `ignore_failure` | Ignore errors per configuration |
| `on_failure` | Processor error handling |

Example creating a `full_name` field from `customer` information:

~~~http
PUT _ingest/pipeline/build-customer-name
{
  "processors": [
    {
      "script": {
        "lang": "painless",
        "source": """
          if (ctx.customer != null) {
            def firstName = ctx.customer.first_name;
            def lastName = ctx.customer.last_name;

            if (firstName != null && lastName != null) {
              ctx.customer.full_name =
                firstName.toString().trim() + ' ' +
                lastName.toString().trim();
            }
          }
        """
      }
    }
  ]
}
~~~

The script reads fields via `ctx` and assigns the result to `ctx.customer.full_name`. The new field becomes part of the indexed document.

The `script.source` examples in Kibana Console use triple-quoted strings for readability. When sending requests through an HTTP client or serializing JSON in an application, convert the script content into a valid JSON string and escape newlines properly.

### 8.1. ctx is the document map

In the ingest script context, `ctx` holds the JSON document as a Map/List structure and primitive types. You can access it using map notation:

~~~painless
ctx['customer']
ctx['status']
ctx['customer']['first_name']
~~~

Or dot notation:

~~~painless
ctx.customer
ctx.status
ctx.customer.first_name
~~~

The `script` processor does not use `ctx['_source']['field']` or `ctx._source.field`. In the ingest context, `ctx` already represents the document structure to read and modify.

### 8.2. params is read-only

You can pass parameters from the processor configuration:

~~~http
PUT _ingest/pipeline/normalize-message
{
  "processors": [
    {
      "script": {
        "params": {
          "max_length": 160,
          "fallback_language": "vi"
        },
        "source": """
          if (ctx.message != null &&
              ctx.message.length() > params.max_length) {
            ctx.message =
              ctx.message.substring(0, params.max_length);
          }

          if (ctx.language == null) {
            ctx.language = params.fallback_language;
          }
        """
      }
    }
  ]
}
~~~

`params` is a read-only Map. Scripts can read `params.max_length`, but should not modify `params`. Keep the script `source` constant and pass varying values via `params` rather than generating different source strings.

### 8.3. Ingest scripts do not use doc or emit

Different Painless contexts have different variables and side effects:

- The ingest processor context uses `ctx` to read/modify the document.
- The runtime field context uses `doc` or `_source` and `emit` to compute query-time values.
- Script query/score contexts have their own APIs.

In an ingest script, do not use `emit()` to return fields. Assign directly to `ctx`. The `script` processor does not require a return value; the context has a `void` return type.

### 8.4. Null and data type checks

JSON data can omit fields, contain `null`, or carry unexpected types. Check before calling methods or casting:

~~~painless
if (ctx.price != null && ctx.quantity != null) {
    if (ctx.price instanceof Number &&
        ctx.quantity instanceof Number) {
        ctx.line_total =
          ((Number) ctx.price).doubleValue() *
          ((Number) ctx.quantity).doubleValue();
    }
}
~~~

Do not assume the mapping has already converted data types in `ctx`. For example, `"250000"` from JSON will still be a string at the ingest stage if the input sent a string. Mappings are applied during indexing, after the pipeline; scripts must handle the actual source data types.

## 9. Combining foreach, script, and if in an order pipeline

Let's build an illustrative pipeline for order documents. Goals:

1. Assign a default currency if missing.
2. Normalize the SKU of each item.
3. Calculate line total and subtotal from quantity and unit price.
4. Count invalid lines so downstream systems can inspect them.

Sample document:

~~~json
{
  "order_id": "ORD-4001",
  "status": "paid",
  "items": [
    {
      "sku": " SKU-A01 ",
      "quantity": 2,
      "unit_price_minor": 250000
    },
    {
      "sku": " SKU-B02 ",
      "quantity": 1,
      "unit_price_minor": 790000
    },
    {
      "sku": "SKU-C03",
      "quantity": "unknown",
      "unit_price_minor": 100000
    }
  ]
}
~~~

Pipeline:

~~~http
PUT _ingest/pipeline/normalize-order
{
  "description": "Normalize order items and calculate totals",
  "processors": [
    {
      "set": {
        "if": "ctx.currency == null",
        "field": "currency",
        "value": "VND",
        "tag": "default-currency"
      }
    },
    {
      "foreach": {
        "field": "items",
        "ignore_missing": true,
        "if": "ctx.items != null && ctx.status != 'cancelled'",
        "processor": {
          "trim": {
            "field": "_ingest._value.sku",
            "ignore_missing": true
          }
        },
        "tag": "trim-item-skus"
      }
    },
    {
      "foreach": {
        "field": "items",
        "ignore_missing": true,
        "if": "ctx.items != null && ctx.status != 'cancelled'",
        "processor": {
          "uppercase": {
            "field": "_ingest._value.sku",
            "ignore_missing": true
          }
        },
        "tag": "uppercase-item-skus"
      }
    },
    {
      "script": {
        "if": "ctx.items != null && ctx.items.size() > 0 && ctx.status != 'cancelled'",
        "params": {
          "currency_default": "VND"
        },
        "source": """
          long subtotal = 0;
          int invalidLineCount = 0;

          for (def item : ctx.items) {
            if (item == null ||
                !(item.quantity instanceof Number) ||
                !(item.unit_price_minor instanceof Number)) {
              invalidLineCount++;
              continue;
            }

            long quantity = ((Number) item.quantity).longValue();
            long unitPrice =
              ((Number) item.unit_price_minor).longValue();

            if (quantity < 0 || unitPrice < 0) {
              invalidLineCount++;
              continue;
            }

            long lineTotal = quantity * unitPrice;
            item.line_total_minor = lineTotal;
            subtotal += lineTotal;
          }

          ctx.subtotal_minor = subtotal;
          ctx.invalid_line_count = invalidLineCount;

          if (ctx.currency == null) {
            ctx.currency = params.currency_default;
          }
        """,
        "tag": "calculate-order-totals"
      }
    }
  ]
}
~~~

Main output:

~~~json
{
  "order_id": "ORD-4001",
  "status": "paid",
  "currency": "VND",
  "items": [
    {
      "sku": "SKU-A01",
      "quantity": 2,
      "unit_price_minor": 250000,
      "line_total_minor": 500000
    },
    {
      "sku": "SKU-B02",
      "quantity": 1,
      "unit_price_minor": 790000,
      "line_total_minor": 790000
    },
    {
      "sku": "SKU-C03",
      "quantity": "unknown",
      "unit_price_minor": 100000
    }
  ],
  "subtotal_minor": 1290000,
  "invalid_line_count": 1
}
~~~

The line with a mistyped `quantity` is counted as invalid and excluded from `subtotal`. The pipeline still processes valid lines. In a real system, explicitly decide whether to allow indexing orders with invalid lines, route the document to a failure flow, or reject the request.

### 9.1. Role of each mechanism

- `foreach` normalizes each `sku` independently.
- `script` performs calculations requiring reading multiple fields in each item and updates the order total.
- `if` on `set`, `foreach`, and `script` determines whether each step executes.
- `params` holds configuration values without hard-coding them into logic.

### 9.2. Conditions on foreach vs. conditions on the inner processor

The `if` on `foreach` decides whether to start iterating over the document. An `if` placed on the wrapped processor decides whether the inner processor runs for the current iteration.

When a condition depends on individual elements, place it on the inner processor and verify the exact ingest context of that processor. Do not put a condition on `foreach` assuming it is evaluated individually for each item.

### 9.3. Why use minor currency units?

The example uses `unit_price_minor` and `line_total_minor` as `integer`/`long` to avoid floating-point precision errors in monetary calculations. Units must be defined consistently (such as VND dong or the smallest unit of the corresponding currency) and stored alongside the currency code.

If taxes, discounts, or exchange rates are needed, clearly define rounding rules and precision per business requirements before writing scripts.

## 10. if conditions in processors

Every processor supports an optional `if` property. It is a Painless script returning a boolean. The processor runs only when the condition evaluates to `true`.

Example normalizing `network` only if the document has `network.name`:

~~~http
PUT _ingest/pipeline/normalize-network
{
  "processors": [
    {
      "lowercase": {
        "if": "ctx.network?.name != null",
        "field": "network.name"
      }
    },
    {
      "set": {
        "if": "ctx.network?.name == 'guest'",
        "field": "network.access",
        "value": "restricted"
      }
    }
  ]
}
~~~

The first condition avoids calling `lowercase` when `network.name` does not exist. The second assigns `access` only for networks named `guest`.

### 10.1. ctx inside if is read-only

Condition scripts run in the Painless ingest processor context, where `ctx` can only be read. Do not modify the document inside an `if` condition. If you need to transform the document, use processors such as `set`, `remove`, `foreach`, or `script`.

Incorrect intent:

~~~json
{
  "script": {
    "if": "ctx.status = 'active'",
    "source": "ctx.processed = true"
  }
}
~~~

Correct:

~~~json
{
  "script": {
    "if": "ctx.status == 'active'",
    "source": "ctx.processed = true"
  }
}
~~~

Use the equality operator `==` in conditions. Field modifications belong inside the processor that runs after the condition returns `true`.

### 10.2. Null-safe operator

Documents can omit parent objects. Accessing `ctx.network.name` when `ctx.network` is `null` can throw an error.

Use safe navigation:

~~~painless
ctx.network?.name == 'guest'
~~~

Or explicit null checks:

~~~painless
ctx.network != null && ctx.network.name != null
~~~

Do not call methods on a result that could be `null` without checking. For example, `'guest'.equalsIgnoreCase(ctx.network?.name)` is safer than `ctx.network?.name.equalsIgnoreCase('guest')` because the left side is always a non-null string.

### 10.3. Conditions must be valid JSON strings

In standard JSON requests, the `if` value must be a valid string, usually written on a single line:

~~~json
{
  "set": {
    "if": "ctx.status == 'paid' && ctx.total_minor != null",
    "field": "payment.review_required",
    "value": false
  }
}
~~~

Kibana Dev Tools Console supports triple-quoted string syntax for writing and debugging long conditions. When sending via plain HTTP clients, serialize into valid JSON and escape newlines properly.

### 10.4. Avoiding regexes and overly complex conditions

Regexes in conditions can only be used when the cluster setting `script.painless.regex.enabled` permits them. Expensive regexes or complex conditional expressions can slow down ingestion. Prefer field comparisons, null checks, and simple boolean logic.

## 11. Using if for pipeline branching

You can place `if` on multiple processors to create branches based on document type.

Example selecting a sub-pipeline by service:

~~~http
PUT _ingest/pipeline/route-events
{
  "processors": [
    {
      "pipeline": {
        "if": "ctx.service?.name == 'apache_httpd'",
        "name": "apache-httpd-pipeline"
      }
    },
    {
      "pipeline": {
        "if": "ctx.service?.name == 'syslog'",
        "name": "syslog-pipeline"
      }
    },
    {
      "fail": {
        "if": "ctx.service?.name != 'apache_httpd' && ctx.service?.name != 'syslog'",
        "message": "Unsupported service.name"
      }
    }
  ]
}
~~~

Conditions for sub-pipelines are evaluated independently in order. If the service does not match either supported type, the `fail` processor raises a clear ingest error.

### 11.1. Choosing drop or fail?

- `drop` removes the document from the ingest flow without creating a normal indexing error.
- `fail` actively fails the pipeline with a message.
- `terminate` stops the current pipeline and skips subsequent processors.
- `if` only decides whether a processor runs; it does not modify the document itself.

Choose behavior based on business logic. For example, heartbeat logs that do not need storage can use `drop`; required data missing an identifier should `fail` or go to an error flow for handling.

### 11.2. if does not replace validation

A condition only decides whether a processor runs. It does not prove the document is valid. If required fields are missing, use `fail`, `on_failure`, or dedicated validation mechanisms to record the reason clearly.

## 12. Script processor: organizing logic and stability

### 12.1. Use built-in processors first

Operations like `lowercase`, `uppercase`, `trim`, `set`, `remove`, `rename`, `append`, `convert`, `date`, `dissect`, `grok`, `json`, and `uri_parts` already have dedicated processors.

Built-in processors are easier to read, configure, and are usually more optimized than custom scripts for common operations. Switch to `script` only when you need:

- Reading multiple fields and combining logic.
- Iterating over collections with custom conditions.
- Multi-step calculations.
- Structural normalization that cannot be expressed cleanly with built-in processors.
- Computing derived fields based on multiple attributes.

### 12.2. Keeping script source constant

The `script` processor uses a script cache to avoid recompiling the same script for every document. Keep `source` constant and pass variables via `params`. Do not concatenate document data or request values into the `source` string.

Example:

~~~json
{
  "script": {
    "params": {
      "default_status": "pending"
    },
    "source": """
      if (ctx.status == null) {
        ctx.status = params.default_status;
      }
    """
  }
}
~~~

### 12.3. Do not overuse scripts

A long script can pack many operations into a single processor, making it hard to see which step failed. Split logic by responsibility:

- Built-in processors for simple field normalization.
- `foreach` for iterative operations.
- `script` for multi-field calculations.
- `if` for execution conditions.
- `on_failure` for recoverable errors.

Attach `tag` and `description` to important processors to make logs, simulations, and statistics easier to read.

## 13. Error handling: ignore_failure, on_failure, and foreach errors

By default, an ingest pipeline stops when a processor errors. There are three common ways to handle errors.

### 13.1. ignore_failure

If `ignore_failure: true`, Elasticsearch ignores the processor error and continues to the next processor. There is no explicit handler to record the cause unless you add one.

Use it when the error can truly be ignored and the document remains valid. Do not enable it indiscriminately because it can hide data or configuration errors.

### 13.2. Processor-level on_failure

You can declare processors to run immediately after a processor fails:

~~~http
PUT _ingest/pipeline/parse-optional-date
{
  "processors": [
    {
      "date": {
        "field": "event_time",
        "formats": [
          "ISO8601"
        ],
        "on_failure": [
          {
            "set": {
              "field": "ingest.status",
              "value": "invalid_event_time"
            }
          },
          {
            "set": {
              "field": "error.message",
              "value": "{{_ingest.on_failure_message}}"
            }
          }
        ],
        "tag": "parse-event-time"
      }
    },
    {
      "set": {
        "field": "event.processed",
        "value": true
      }
    }
  ]
}
~~~

When a processor has `on_failure`, Elasticsearch runs the handler and then continues with the remaining processors in the pipeline. Metadata such as `_ingest.on_failure_message`, `_ingest.on_failure_processor_type`, `_ingest.on_failure_processor_tag`, and `_ingest.on_failure_pipeline` can be used inside the error-handling block.

### 13.3. Pipeline-level on_failure

You can declare `on_failure` at the pipeline level as a fallback handler for processors without their own handler. When the pipeline-level handler is triggered, the remaining processors in the pipeline do not run.

Example:

~~~json
{
  "processors": [
    {
      "convert": {
        "field": "quantity",
        "type": "integer",
        "tag": "convert-quantity"
      }
    }
  ],
  "on_failure": [
    {
      "set": {
        "field": "ingest.status",
        "value": "pipeline_error"
      }
    },
    {
      "set": {
        "field": "error.message",
        "value": "{{_ingest.on_failure_message}}"
      }
    }
  ]
}
~~~

### 13.4. Special considerations with foreach

If a processor wrapped inside `foreach` fails without an appropriate `on_failure`, `foreach` may stop iterating silently and leave the entire array/object value as-is according to processor semantics.

If a handler is attached to the processor inside `foreach`, elements processed prior to the error may still retain their modifications. Do not treat `foreach` as a transaction with automatic rollback.

For important data arrays:

- Use `ignore_missing` for genuinely optional child fields.
- Use conditions or validation to detect mistyped data.
- Attach `on_failure` at the right level to handle errors.
- Record tags and error information so source data can be fixed.
- Test error cases at the beginning, middle, and end of the array.

### 13.5. Pipeline errors and mapping errors are different

Ingest pipeline `on_failure` handles errors during processor document transformation. Errors occurring afterward during indexing, such as mapping conflicts, are a different category of error and require appropriate mechanisms such as a failure store or the system's ingest error workflow.

Do not assume every mapping error flows through pipeline `on_failure`.

## 14. Testing pipelines with the simulate API

Do not deploy a new pipeline to production and only discover script errors afterward. Elasticsearch provides `_simulate` to run pipelines on sample documents without indexing data.

### 14.1. Simulating a created pipeline

~~~http
POST _ingest/pipeline/normalize-order/_simulate?verbose=true
{
  "docs": [
    {
      "_source": {
        "order_id": "ORD-5001",
        "status": "paid",
        "items": [
          {
            "sku": " sku-a01 ",
            "quantity": 2,
            "unit_price_minor": 250000
          },
          {
            "sku": "sku-b02",
            "quantity": 1,
            "unit_price_minor": 790000
          }
        ]
      }
    }
  ]
}
~~~

`verbose=true` returns the result after each processor, helping identify which step ran, was skipped, or caused an error.

### 14.2. Simulating an inline pipeline

You can send the pipeline definition directly in the request without creating a named pipeline:

~~~http
POST _ingest/pipeline/_simulate?verbose=true
{
  "pipeline": {
    "processors": [
      {
        "foreach": {
          "field": "tags",
          "ignore_missing": true,
          "processor": {
            "lowercase": {
              "field": "_ingest._value"
            }
          }
        }
      }
    ]
  },
  "docs": [
    {
      "_source": {
        "tags": [
          "ELASTIC",
          "SEARCH"
        ]
      }
    }
  ]
}
~~~

### 14.3. Minimum test suite

For pipelines containing `foreach` and `script`, test:

| Case | Data | What to verify |
|---|---|---|
| All fields present | Valid object array | All elements are processed |
| Missing field | No `items` | `ignore_missing` works properly |
| Null | `items: null` | Behavior follows `ignore_missing` |
| Empty array | `items: []` | No error raised |
| Mistyped field | `items` is a string | Pipeline reports error or handler handles properly |
| Element missing field | Item missing `sku` | Processor skips or flags per policy |
| Wrong numeric type | `quantity` is a string | Script does not miscast |
| Negative value | Negative `quantity` or `price` | Validation records it |
| Cancelled document | `status` `cancelled` | Conditional processors are skipped |
| Error mid-array | One failing item | Verify `on_failure`/partial update semantics |

Do not check only the final response. Inspect `processor_results`, tags, error reasons, and the document after each processor with verbose enabled.

## 15. Attaching pipelines to index and bulk operations

After testing, you can invoke the pipeline in indexing requests.

### 15.1. Indexing a single document

~~~http
POST orders-ingest-lab/_doc/ORD-6001?pipeline=normalize-order
{
  "order_id": "ORD-6001",
  "status": "paid",
  "items": [
    {
      "sku": " sku-x01 ",
      "quantity": 2,
      "unit_price_minor": 100000
    }
  ]
}
~~~

### 15.2. Bulk indexing

~~~http
POST orders-ingest-lab/_bulk?pipeline=normalize-order
{"index":{"_id":"ORD-6002"}}
{"order_id":"ORD-6002","status":"paid","items":[{"sku":" sku-y01 ","quantity":3,"unit_price_minor":120000}]}
{"index":{"_id":"ORD-6003"}}
{"order_id":"ORD-6003","status":"pending","items":[{"sku":" sku-z01 ","quantity":1,"unit_price_minor":50000}]}
~~~

Maintain proper NDJSON formatting: separate action lines and source lines, each line ending with a newline.

### 15.3. Default pipeline and final pipeline

An index can configure **index.default_pipeline** to automatically apply a pipeline when requests do not specify a pipeline. **index.final_pipeline** runs after the request/default pipeline and is applied as the final step per the index configuration.

If an endpoint passes the `pipeline` query parameter, clearly understand its interaction with the default pipeline. The final pipeline retains its separate role. Check index settings and templates before debugging cases where documents appear transformed multiple times.

### 15.4. Reindex and existing documents

Changing a pipeline definition does not automatically modify already-indexed documents. To apply new logic to older data, you need a reindex or update-by-query with an appropriate pipeline and a plan to check mappings, aliases, target capacity, and rollback capabilities.

## 16. Idempotence and processor order

Ingest can be re-invoked when applications retry, reindex, or replay data. Pipelines should be designed to run repeatedly without producing corrupted data.

### 16.1. Idempotence

An idempotent transformation produces the same result for the same input whether run once or multiple times.

Commonly idempotent examples:
- `lowercase`/`uppercase` on a string.
- Trimming whitespace.
- Setting a field to a deterministic value.
- Recalculating `line_total` from quantity and unit price.

Examples prone to non-idempotence:
- Appending the same tag to an array on every run.
- Adding onto an old subtotal value.
- Concatenating a suffix onto a string on every run.
- Generating a new timestamp when business rules require a fixed source time.

Recalculate derived fields from source fields rather than accumulating onto previous results.

### 16.2. Do not append repeatedly without conditions

If using the `append` processor, check whether the element already exists or design a normalization/deduplication step. Retrying the same document should not create repeated duplicates in an array.

### 16.3. Pipeline order is a data contract

Example:
1. Parse JSON.
2. Normalize strings.
3. Convert data types.
4. `foreach` item processing.
5. `script` computing derived fields.
6. Validate/route document.

If order changes, processors may receive different types or structures. Document dependencies between steps and test the entire pipeline after every change.

## 17. Performance and operations

### 17.1. Built-in processors vs. Painless

Built-in processors should be the first choice for common operations. Scripts are more flexible, yet they execute custom logic and add ingest overhead.

A `foreach` running over a very large array also incurs cost proportional to the number of elements. If scripts nest multiple loops, process regexes, or parse large structures, ingest time can increase significantly.

### 17.2. Keeping the script cache efficient

The `script` processor uses a script cache to avoid recompiling scripts per document. Keep `source` constant, use `params` for configuration variables, and monitor script cache/compilation metrics. Never generate a distinct `source` per document.

### 17.3. Avoiding expensive regexes

Regexes in `script` or `if` can slow ingestion, especially when executed on every document. Use dedicated processors like `grok`/`dissect` when appropriate, or simple comparisons before regexes.

### 17.4. Monitoring ingest stats

Use the Node Stats API:

~~~http
GET _nodes/stats/ingest?filter_path=nodes.*.ingest
~~~

Monitor:

- Number of ingested documents.
- Number of failed documents.
- Total and current time of processors.
- Which processors have high processing time.
- Error rate by pipeline/tag.
- CPU and queues on ingest nodes.

If a pipeline becomes a bottleneck, review processor counts, scripts, array sizes, regexes, and the option of separating dedicated ingest nodes.

### 17.5. Do not use simulate as a load benchmark

`_simulate` is meant for verifying logic and debugging on small samples. It does not represent a production throughput benchmark. Measure on realistic indexing workloads with document sizes, concurrency, refresh intervals, and topology close to the deployment environment.

## 18. Security and data quality

Painless runs inside a sandbox, yet custom scripts can still consume excessive CPU or corrupt data. Pipeline configuration privileges must be tightly controlled.

- Only authorized users/roles with pipeline management privileges should modify processors.
- Never accept Painless `source` from clients or external data.
- Pass configurations via allowlisted and validated `params`.
- Do not write secrets or tokens into error fields or logs.
- Bound array sizes and string lengths before running heavy logic.
- Check data types and boundary values.
- Use tags to trace failing processors.
- Do not use `ignore_failure` to hide errors that must be handled.
- Have a failure flow or dead-letter strategy for invalid documents.
- Test permissions and pipelines in staging before deployment.

Pipelines cannot arbitrarily read or aggregate across other documents. If you need to look up supplementary data from an index, consider the `enrich` processor and enrich policy workflow; do not assume a `script` processor can run arbitrary searches.

## 19. Java and Spring Boot integration

### 19.1. Index requests with pipelines using the Java API Client

The Java API Client supports specifying a pipeline in `IndexRequest`. Example:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.IndexRequest;
import co.elastic.clients.elasticsearch.core.IndexResponse;

public class OrderIngestionService {
    private final ElasticsearchClient client;

    public OrderIngestionService(ElasticsearchClient client) {
        this.client = client;
    }

    public IndexResponse index(OrderDocument order) throws Exception {
        IndexRequest<OrderDocument> request =
            new IndexRequest.Builder<OrderDocument>()
                .index("orders-ingest-lab")
                .id(order.orderId())
                .pipeline("normalize-order")
                .document(order)
                .build();

        return client.index(request);
    }
}
~~~

`pipeline("normalize-order")` instructs Elasticsearch to run the pipeline with that name before indexing the document. Exact builder names must match the `elasticsearch-java` version in your project.

### 19.2. Spring Boot dependency injection

Register a shared `ElasticsearchClient` bean in the application context and inject it into services. Do not instantiate a new client per document. Configure endpoints, TLS, and credentials via environment configuration or a secret manager.

If using Spring Data Elasticsearch, you can use `ElasticsearchOperations` for standard repository operations. When you need to specify an ingest pipeline for a particular index operation, check your Spring Data version's API; if the abstraction does not expose the pipeline parameter, use the configured Java API Client to send an `IndexRequest` with `.pipeline(...)`.

### 19.3. Bulk indexing

For bulk ingestion, specify the pipeline on the request or operation per the appropriate API/version. Prefer bulk over individual document requests when loading large volumes of data; tune batch size and measure ingest latency.

Even if a bulk request returns HTTP success, always inspect `errors` and individual item responses. Some documents can fail while others are indexed.

### 19.4. Observability and retries

Applications should classify errors:
- Data/validation errors: do not retry indefinitely; route to an error topic or dead-letter flow.
- Transient errors such as node unavailable: retry with backoff and a limit.
- Pipeline/script errors: log the pipeline name, processor tag, and reason; fix the pipeline or data before replaying.

Retries must be paired with idempotent pipelines so arrays are not appended or values accumulated repeatedly.

## 20. Common errors and fixes

| Error | Cause | Resolution |
|---|---|---|
| Foreach field missing | Field does not exist or is `null` | Use `ignore_missing` if the field is truly optional |
| Foreach field wrong type | Field is not an array/object | Validate schema or convert beforehand |
| Processor cannot find child field | Used document path instead of `_ingest._value` | Access `_ingest._value.child` |
| No `_ingest._key` | Iterating over an array instead of an object map | Use keys only with objects |
| Changing object key causes overwrite | New keys are not unique | Verify uniqueness before renaming |
| Script throws null pointer | Accessing missing parent object or field | Use null checks or safe navigation |
| Script does not modify document | Wrong context or only returned a value | Assign fields through `ctx` in the ingest context |
| Script uses `_source` wrongly | Ingest context does not use `ctx._source` | Access fields directly via `ctx` |
| `if` condition throws error | Parent object may be `null` | Use `?.` and null checks |
| `if` condition modifies document | `ctx` in `if` is read-only | Move assignments into a processor or `script` |
| Script compiles repeatedly | `source` varies by input data | Keep `source` constant and pass `params` |
| Foreach stops mid-way | Inner processor failed | Check `on_failure`, tags, and failing elements |
| Pipeline silently skips errors | `ignore_failure` is enabled | Record errors and ignore only intentionally |
| Old documents unchanged | Pipelines run only at ingest time | Reindex or update-by-query to backfill |
| Index mapping conflict | Error occurs after ingest processors | Inspect mappings and failure store |
| Bulk partial failure | Some items could not be indexed | Inspect `errors` and each item response |
| Slow ingest | Heavy script/regex/large array or under-resourced nodes | Use built-in processors, profile, and scale ingest nodes |

## 21. Practice exercises

### Exercise 1 — Normalizing a string array

Create a document with `tags` containing uppercase letters and spaces. Use `foreach` combined with `trim`/`lowercase`. Simulate missing fields, `null`, and empty arrays.

### Exercise 2 — Normalizing an object array

Create orders containing `items`. Use `foreach` to normalize `sku`, remove `legacy_code`, and test an element missing `sku`.

### Exercise 3 — Iterating an object map

Create a `products` map keyed by internal codes. Use `_ingest._value` to normalize `display_name` and `_ingest._key` to rename keys. Test duplicate keys.

### Exercise 4 — Script calculating order totals

Write a Painless script reading `quantity` and `unit_price_minor` to compute `line_total_minor` and `subtotal_minor`. Test missing fields, wrong types, zero, and negative values.

### Exercise 5 — Conditional if by status

Compute subtotal only when `status` is `paid` or `processing`. Skip `cancelled`. Test null-safe conditions when `status` is absent.

### Exercise 6 — Errors inside foreach

Create an element that causes the inner processor to fail. Test without `on_failure`, with processor-level `on_failure`, and with `ignore_failure`. Observe elements processed beforehand.

### Exercise 7 — Branching pipeline

Based on `service.name`, invoke two different sub-pipelines. For unsupported services, use `fail` and inspect error metadata.

### Exercise 8 — Simulate and bulk

Run `_simulate?verbose=true` with at least 10 documents mixing valid and invalid data. Then bulk index and inspect every item response.

### Exercise 9 — Benchmark

Compare a pipeline using built-in processors against a pipeline using a single `script` processor for the same transformation. Measure ingest throughput, CPU, processor time, and error rate under the same workload.

## 22. Key takeaways

- Ingest processors run sequentially before documents are indexed.
- `foreach` iterates over an array or object and wraps one processor per element.
- `_ingest._value` is the current element; `_ingest._key` is the current key when iterating an object map.
- `ignore_missing` handles missing/`null` fields; it does not fix mistyped fields.
- The `script` processor runs Painless in the ingest context; use `ctx` to read and modify the document.
- `params` is read-only; keep `source` constant to leverage the script cache.
- Ingest scripts do not use `emit`; assign results directly to `ctx`.
- Every processor can have an `if` condition; conditions use Painless and `ctx` inside `if` is read-only.
- Use the null-safe operator and type checks before invoking methods or casting.
- `ignore_failure` ignores errors; `on_failure` runs a handler. Processor-level and pipeline-level handlers have different pipeline continuation semantics.
- `foreach` has its own failure rules; test failing elements at multiple positions.
- Prefer built-in processors for simple operations; reserve `script` for genuinely necessary logic.
- `_simulate?verbose=true` shows results after each processor without indexing documents.
- Pipelines do not automatically update older documents; use reindex or update-by-query when backfilling.
- Design pipelines to be idempotent so retries/replays do not create duplicates or misaccumulate values.
- Monitor ingest stats, script cache, processor time, CPU, and error rates.
- Protect pipeline modification privileges and never accept arbitrary script sources from clients.

`foreach`, `script`, and `if` form a flexible toolkit for handling documents with repetitive structures and conditional logic right before indexing. Pipeline quality depends on choosing the right processors, handling missing or mistyped data, simulating thoroughly, and keeping transformations safely repeatable.

## 23. References

- [Foreach processor](https://www.elastic.co/docs/reference/ingest-processor/foreach-processor)
- [Script processor](https://www.elastic.co/docs/reference/ingest-processor/script-processor)
- [Painless ingest processor context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-ingest-processor-context)
- [Conditionally run a processor](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/ingest-pipelines#conditionally-run-a-processor)
- [Ingest pipeline error handling](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/error-handling)
- [Simulate a pipeline API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-ingest-simulate)
- [Ingest processor reference](https://www.elastic.co/docs/reference/ingest-processor)
- [Ingest node statistics](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats)
