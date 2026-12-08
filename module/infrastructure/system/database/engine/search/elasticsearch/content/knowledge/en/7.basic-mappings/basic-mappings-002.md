# Dynamic Mapping, Explicit Mapping, and Strict Mode

## 1. Why Is Mapping an Architectural Decision?

In the **Basic Mappings** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, we examine how Elasticsearch decides how a JSON field is stored and indexed. This is the foundation for full-text search with **analyzers**, **Query DSL** queries, **relevance scoring**, **aggregations**, and later extending to **vector search**.

Imagine an e-commerce system receiving a document:

```json
{
  "sku": "HEADPHONE-101",
  "name": "Tai nghe Bluetooth chống ồn",
  "price": 1490000,
  "category": "audio",
  "available": true,
  "created_at": "2026-11-29"
}
```

The application wants to search `name` by keywords, filter `category` exactly, sort `price` numerically, and compute average prices. If Elasticsearch chooses the wrong data type, one of these operations may fail or return semantically wrong results. For example:

- If `price` is `keyword`, sorting will follow lexicographical order instead of numerical order.
- If `category` is plain `text`, `term` queries or `terms` aggregations will not process it as a whole-value field as the application expects.
- If `name` is plain `keyword`, `match` lacks word-analysis capabilities like a `text` field.
- If `created_at` is an ordinary string, time calculations cannot use dedicated date/time mechanisms.

**Mapping** is the definition of an index's fields and data types, along with options governing how Elasticsearch indexes and retrieves them. There are two main ways a mapping takes shape:

1. **Dynamic mapping:** Elasticsearch automatically detects new fields upon receiving a document and selects types using inference rules.
2. **Explicit mapping:** the designer declares field names, data types, and options upfront.

An additional critical mechanism is **`dynamic: "strict"`**: rejecting documents containing undeclared fields within the corresponding object scope. These three choices govern the flexibility and schema control of your data.

### Learning Outcomes

After this lesson, you can:

- Read and explain `mappings.properties` along with `text`, `keyword`, numeric, date, boolean, and object types.
- Observe how a document generates dynamic mapping and understand the limits of type inference.
- Write explicit mappings tailored to product search requirements.
- Distinguish `dynamic: true`, `false`, `"strict"`, and `"runtime"`.
- Inspect errors when sending undeclared fields, including inside nested objects.
- Choose mapping policies based on data lifecycle, schema stability, accuracy, and operational cost.
- Know when to create a new index and `_reindex` instead of trying to change an existing field's type.

## 2. What Role Does Mapping Play in a Document's Path?

Elasticsearch receives a JSON document via the Index API or Bulk API. During processing, it consults the mapping to choose field types, text analysis, Lucene storage structures, and permitted query operations.

```mermaid
flowchart LR
    A["JSON Document"] --> B{"Field already mapped?"}
    B -->|"Yes"| C["Use declared type and configuration"]
    B -->|"No"| D{"Parent object's dynamic setting"}
    D -->|"true"| E["Infer and add field mapping"]
    D -->|"false"| F["Keep in _source, do not create field mapping"]
    D -->|"strict"| G["Reject document"]
    D -->|"runtime"| H["Create runtime field when applicable"]
    C --> I["Lucene index / store document"]
    E --> I
    F --> I
    H --> I
```

Important terminology:

| Term | Meaning |
| --- | --- |
| `_source` | Original JSON document stored for retrieval, per index configuration; may contain unindexed fields |
| `mappings.properties` | Tree of field declarations and data types |
| `dynamic` | Policy when encountering an **unmapped** field |
| `type` | Elasticsearch type, e.g., `text`, `keyword`, `long`, `date` |
| `analyzer` | How `text` values are analyzed into tokens for full-text search |
| `doc_values` | Column-oriented structure used for sorting, aggregations, or certain field accesses |
| `fields` | Multi-fields: one source value has multiple indexing representations, e.g., `name` as `text` and `name.keyword` as `keyword` |
| `runtime` | Mechanism to evaluate field values at query time rather than requiring the same indexed form at ingest time |

Do not treat mapping as a complete JSON Schema validator. It controls how Elasticsearch interprets and indexes fields, but **does not automatically replace all business rules** such as requiring `sku` to be present, `price` to be positive, or `created_at` not to be in the future. Those rules must be verified by the application, pipeline, or an appropriate data validation mechanism.

## 3. Dynamic Mapping: Letting Elasticsearch Auto-Detect Fields

When an index allows dynamic mapping, the first time Elasticsearch encounters an undeclared field, it attempts to infer the type from the **JSON value** and adds it to the mapping. This is the common default behavior for Elasticsearch indices when no explicit `dynamic` policy is set.

### 3.1. Creating an Index With Dynamic Mapping

Example in Kibana Dev Tools or an equivalent HTTP client:

```http
PUT /products-dynamic-lab
{
  "mappings": {
    "dynamic": true
  }
}
```

Add a document:

```http
PUT /products-dynamic-lab/_doc/101?refresh=wait_for
{
  "sku": "HEADPHONE-101",
  "name": "Tai nghe Bluetooth chống ồn",
  "price": 1490000,
  "category": "audio",
  "available": true,
  "created_at": "2026-11-29",
  "labels": ["bluetooth", "office"],
  "specs": {
    "color": "black",
    "battery_hours": 30
  }
}
```

Inspect the mapping Elasticsearch generated:

```http
GET /products-dynamic-lab/_mapping
```

The output may include inferred fields along these lines (this is an **abbreviated illustration**, and actual configurations may vary):

```json
{
  "products-dynamic-lab": {
    "mappings": {
      "dynamic": true,
      "properties": {
        "sku": {
          "type": "text",
          "fields": {
            "keyword": {
              "type": "keyword",
              "ignore_above": 256
            }
          }
        },
        "name": {
          "type": "text",
          "fields": {
            "keyword": {
              "type": "keyword",
              "ignore_above": 256
            }
          }
        },
        "price": { "type": "long" },
        "category": {
          "type": "text",
          "fields": {
            "keyword": {
              "type": "keyword",
              "ignore_above": 256
            }
          }
        },
        "available": { "type": "boolean" },
        "created_at": { "type": "date" },
        "labels": {
          "type": "text",
          "fields": {
            "keyword": {
              "type": "keyword",
              "ignore_above": 256
            }
          }
        },
        "specs": {
          "properties": {
            "color": {
              "type": "text",
              "fields": {
                "keyword": {
                  "type": "keyword",
                  "ignore_above": 256
                }
              }
            },
            "battery_hours": { "type": "long" }
          }
        }
      }
    }
  }
}
```

Key takeaway: Elasticsearch cannot guess that `sku` is a product code needing exact lookup, or that `category` is used mainly for filtering and bucketing. Because they were sent as strings, dynamic mapping typically creates `text` with a `keyword` multi-field. You still have to **pick the right field** when writing queries: `match` on `name`, `term` on `category.keyword`.

### 3.2. Common Type Inference Mechanisms

| First Qualifying JSON Value | Typical Dynamic Type Inferred | Notes |
| --- | --- | --- |
| `"Tai nghe"` | `text` + `keyword` multi-field | Can be overridden with dynamic templates |
| `1200000` | `long` | JSON integer value |
| `12.5` | `float` or floating-point type per version/config dynamic mapping | Do not rely on this inference to decide monetary precision |
| `true` / `false` | `boolean` | The string `"true"` is not a JSON boolean |
| `"2026-11-29"` | Usually `date` if date detection recognizes it | Depends on date format and detection settings |
| `{"color":"black"}` | Object with sub-properties | Not `nested` automatically |
| `["a", "b"]` | Mapped based on first non-null element's value | Elasticsearch has no standalone `array` type |

Exact inferred types for floating-point numbers, date strings, and detection rules depend on the version and settings `date_detection`, `dynamic_date_formats`, and `numeric_detection`. To verify accurately, inspect `GET /<index>/_mapping` on the Elasticsearch version you are running.

**Watch out:** `numeric_detection` is typically disabled by default, so the string `"1200000"` does not automatically become a number just because every character is a digit. When enabled, Elasticsearch can infer numbers from strings, which can corrupt product codes, phone numbers, or identifiers with leading zeros.

### 3.3. How the "First Value" Affects Future Mapping

Suppose the first document creates:

```http
PUT /prices-dynamic-lab/_doc/1
{
  "price": "1,490,000"
}
```

If the index does not exist yet, depending on auto-index creation settings, `price` may be detected as a **string**, not a number. Subsequent documents sending `price` as a JSON number will have to abide by the chosen mapping; you cannot expect dynamic mapping to switch the field type whenever a new value arrives.

As a result, range queries, sorting, or aggregations can fail or behave with unintended semantics. This is why critical fields like currency, timestamps, and IDs should use explicit mapping.

**Lab execution note:** the example above relies on settings permitting auto-creation of indices. To make the exercise reproducible across all environments, it is better to create the index beforehand using `PUT /prices-dynamic-lab`.

### 3.4. `null`, Empty Arrays, and Objects

A field with a `null` value or empty array usually does not provide enough information for Elasticsearch to create a dynamic mapping; the field type may only be decided when the first actual value arrives.

```json
{
  "discount": null,
  "tags": [],
  "specs": {
    "color": "black"
  }
}
```

Meanwhile, the `specs` object can trigger mapping creation for `specs.color`. Arrays of objects **do not automatically** create a `nested` type; if you need to preserve attribute relationships within each array element, you must deliberately declare `nested`.

## 4. Explicit Mapping: Declaring Types From Business Needs

With explicit mapping, the designer defines key fields and how Elasticsearch indexes them upfront. This is usually the right choice for business indices with a relatively stable schema.

### 4.1. Creating a Product Index With Explicit Mapping

```http
PUT /products-explicit-lab
{
  "mappings": {
    "dynamic": false,
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "description": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "price": {
        "type": "long",
        "coerce": false
      },
      "stock": {
        "type": "integer"
      },
      "available": {
        "type": "boolean"
      },
      "created_at": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      },
      "tags": {
        "type": "keyword"
      },
      "specs": {
        "type": "object",
        "dynamic": "strict",
        "properties": {
          "color": {
            "type": "keyword"
          },
          "battery_hours": {
            "type": "integer"
          }
        }
      }
    }
  }
}
```

In this example, `dynamic: false` at the root level allows documents with undeclared **new fields** without adding them to the mapping (they can still remain in `_source`). Meanwhile, the `specs` object sets `dynamic: "strict"` to reject unexpected sub-attributes. This demonstrates that **dynamic policies can differ per object**.

Design rationale:

| Field | Type | Why Chosen |
| --- | --- | --- |
| `sku` | `keyword` | Exact ID/product code lookup; no tokenization needed |
| `name` | `text` + `name.raw` as `keyword` | Full-text search and optional full-string sorting/filtering |
| `description` | `text` | Search inside description using analyzer |
| `category` | `keyword` | Exact filtering, `terms` aggregation grouping |
| `price` | `long` | Filtering/sorting/calculating money in integer units |
| `stock` | `integer` | Filtering stock quantity |
| `available` | `boolean` | Filtering availability status |
| `created_at` | `date` | Time filtering, sorting, `date_histogram` |
| `tags` | `keyword` | Filtering and statistics by label |
| `specs` | `object` with strict dynamic | Controlling the list of technical specifications |

`coerce: false` on `price` instructs Elasticsearch not to coerce inputs using the field's default coercion rules. Thus, the JSON string `"1490000"` is not treated as equivalent to the JSON number `1490000` on this field. This is useful when you want to catch data normalization errors right at ingest time.

**Do not confuse explicit mapping with strict.** Merely declaring `properties` does not make an index automatically reject new fields: if `dynamic` is omitted, adding fields may still occur under default dynamic mapping.

### 4.2. Writing Valid Documents and Querying the Right Fields

```http
PUT /products-explicit-lab/_doc/101?refresh=wait_for
{
  "sku": "HEADPHONE-101",
  "name": "Tai nghe Bluetooth chống ồn",
  "description": "Tai nghe không dây cho môi trường văn phòng",
  "category": "audio",
  "price": 1490000,
  "stock": 12,
  "available": true,
  "created_at": "2026-11-29",
  "tags": ["bluetooth", "office"],
  "specs": {
    "color": "black",
    "battery_hours": 30
  }
}
```

Search by name keywords and filter by category/price:

```http
GET /products-explicit-lab/_search
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe chống ồn"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "audio"
          }
        },
        {
          "range": {
            "price": {
              "lte": 2000000
            }
          }
        },
        {
          "term": {
            "available": true
          }
        }
      ]
    }
  },
  "sort": [
    {
      "_score": "desc"
    },
    {
      "price": "asc"
    }
  ]
}
```

Aggregate by category:

```http
GET /products-explicit-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    },
    "average_price": {
      "avg": {
        "field": "price"
      }
    }
  }
}
```

Explicit mapping lets us **know in advance** that `category` is keyword and `price` is numeric, allowing us to design clear queries and aggregations instead of relying on accidental type inference from the first piece of data.

### 4.3. Mapping Also Determines Storage and Search Costs

Choices around `text`, `keyword`, multi-fields, doc values, analyzers, or indexed fields affect index footprint and query behavior:

- Adding `name.raw` enables full-string filtering/sorting, but also requires additional indexed data.
- `text` fields use analyzers to generate tokens; suitable for full-text search, not the default choice for every identifier.
- `keyword` is useful for term queries, sorting, and aggregations; high-cardinality values can still impose significant aggregation cost.
- Numeric, date, and vector fields need matching mappings to use Lucene's optimal query structures.
- For Vietnamese data, analyzer/word-segmentation quality needs separate design and testing; declaring `type: "text"` alone does not guarantee understanding all Vietnamese phrasing.

## 5. Strict Mode: Rejecting Undeclared Fields

Setting `dynamic: "strict"` on an object instructs Elasticsearch to **reject documents containing undeclared fields** within that scope, rather than automatically adding mappings or silently skipping indexing.

### 5.1. Creating a Strict Index at Root

```http
PUT /orders-strict-lab
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "total_amount": {
        "type": "long"
      },
      "created_at": {
        "type": "date"
      },
      "customer": {
        "type": "object",
        "properties": {
          "id": {
            "type": "keyword"
          },
          "tier": {
            "type": "keyword"
          }
        }
      }
    }
  }
}
```

Send a document containing only declared fields:

```http
PUT /orders-strict-lab/_doc/O-1001?refresh=wait_for
{
  "order_id": "O-1001",
  "status": "paid",
  "total_amount": 1490000,
  "created_at": "2026-11-29T08:30:00Z",
  "customer": {
    "id": "C-05",
    "tier": "silver"
  }
}
```

The operation is expected to succeed, assuming the index was just created and the node is ready.

### 5.2. Unexpected Fields at Root Are Rejected

```http
PUT /orders-strict-lab/_doc/O-1002
{
  "order_id": "O-1002",
  "status": "paid",
  "total_amount": 990000,
  "promo_code": "BLACKFRIDAY"
}
```

`promo_code` has not appeared in `properties`. Elasticsearch will report a strict dynamic mapping error, typically containing `strict_dynamic_mapping_exception` in the response or nested cause. This document is **not accepted**; do not misinterpret the failure as the system merely ignoring `promo_code`.

If the real application needs `promo_code`, design a schema change: add an appropriate explicit field mapping before resending the data.

### 5.3. New Fields in Nested Objects Also Need Control

`dynamic` is inherited by inner objects if the child object does not specify its own policy. Therefore, in the example above, `customer` is also subject to the root's strict policy.

```http
PUT /orders-strict-lab/_doc/O-1003
{
  "order_id": "O-1003",
  "status": "paid",
  "total_amount": 580000,
  "customer": {
    "id": "C-06",
    "tier": "gold",
    "unexpected_flag": true
  }
}
```

`customer.unexpected_flag` is undeclared, so this request fails as well. Strict is an **object-scoped** policy, not just a root-level toggle.

You can override the policy for a child object:

```http
PUT /orders-mixed-lab
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "metadata": {
        "type": "object",
        "dynamic": false,
        "properties": {
          "channel": {
            "type": "keyword"
          }
        }
      }
    }
  }
}
```

In this index:

- `order_id` is declared and can be searched exactly.
- Adding an undeclared field **at the root** is rejected.
- A new field **inside `metadata`** can appear in `_source` without being indexed, because that specific object sets `dynamic: false`.

### 5.4. Strict Is Not Full Business Validation

Strict checks **whether a new field name is permitted**. It does not automatically guarantee that:

- Every required field is present in the document.
- Monetary amounts are non-negative or below business thresholds.
- `status` only takes one of `draft`, `paid`, or `cancelled`.
- A customer code actually exists in another database.
- Data is authorized for access by the right user.

Even values of **declared** fields are governed by the field type's own parsing/coercion rules. To strictly control input types, consider settings like `coerce: false` on numbers and add validation in the application/pipeline. For authorization or protecting sensitive data, configure Elasticsearch security; strict mapping is not a substitute.

## 6. Comparing the Four `dynamic` Policies

Set the policy in the index's `mappings`, or inside an object field with `properties`:

| `dynamic` Value | When a New Field Appears | Adds Mapping for Field? | Searchable Immediately as Indexed Field? | When Appropriate |
| --- | --- | --- | --- | --- |
| `true` | Accepted and type inferred | Yes, typically an indexed field | Yes, subject to type and refresh | Data exploration, prototyping, flexible schemas |
| `false` | Accepts document, skips indexing new field | No | No, though visible in `_source` | Want to index only declared fields |
| `"strict"` | Rejects document with new field | No | No, because document fails | Stable schema, catching data errors early |
| `"runtime"` | Adds new field via dynamic runtime mechanism when type is supported | Can generate runtime field | Queryable via runtime field, typically costs compute at query time | Data exploration when minimizing dynamic field indexing |

Key differences between `false` and `"strict"`:

- `false` **accepts documents** containing new fields. New fields can sit in `_source` without **being indexed for search**.
- `"strict"` **rejects writes** if a new field violates the mapping, catching schema drift right at ingest.
- `true` turns new fields into part of the indexed schema, which can rapidly inflate field counts if data lacks standardization.
- `"runtime"` offers another flexible handling path, but should not be treated as free; computing values at query time can incur CPU cost.

In many business systems, a strong approach is **explicit mapping for key fields** paired with tailored dynamic policies per data region. Not every index needs to be completely strict.

## 7. Hands-On Comparison of the Same Document Across Three Mapping Modes

To observe the differences consistently, use three **separate** indices. These examples run directly in Dev Tools and require no files from other modules.

### 7.1. Create Three Indices

```http
PUT /mapping-demo-true
{
  "mappings": {
    "dynamic": true,
    "properties": {
      "sku": {
        "type": "keyword"
      }
    }
  }
}

PUT /mapping-demo-false
{
  "mappings": {
    "dynamic": false,
    "properties": {
      "sku": {
        "type": "keyword"
      }
    }
  }
}

PUT /mapping-demo-strict
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword"
      }
    }
  }
}
```

### 7.2. Send the Same Payload

```http
PUT /mapping-demo-true/_doc/1?refresh=wait_for
{
  "sku": "P-101",
  "promo_label": "new-arrival"
}

PUT /mapping-demo-false/_doc/1?refresh=wait_for
{
  "sku": "P-101",
  "promo_label": "new-arrival"
}

PUT /mapping-demo-strict/_doc/1?refresh=wait_for
{
  "sku": "P-101",
  "promo_label": "new-arrival"
}
```

Expected:

1. `mapping-demo-true`: succeeds; `promo_label` gets a dynamic mapping added.
2. `mapping-demo-false`: succeeds; `promo_label` is saved in `_source` without becoming an indexed field.
3. `mapping-demo-strict`: fails because `promo_label` is undeclared. To succeed, send only `sku` or expand the explicit mapping.

### 7.3. Inspect Mapping, `_source`, and Searchability

```http
GET /mapping-demo-true/_mapping
GET /mapping-demo-false/_mapping
GET /mapping-demo-strict/_mapping

GET /mapping-demo-true/_doc/1
GET /mapping-demo-false/_doc/1
GET /mapping-demo-strict/_doc/1
```

For the strict index, `GET /mapping-demo-strict/_doc/1` is expected not to find a document because the earlier write failed.

Try an exact search for `promo_label` on the two successful indices:

```http
GET /mapping-demo-true/_search
{
  "query": {
    "term": {
      "promo_label.keyword": "new-arrival"
    }
  }
}

GET /mapping-demo-false/_search
{
  "query": {
    "term": {
      "promo_label.keyword": "new-arrival"
    }
  }
}
```

On `mapping-demo-true`, typical dynamic string mapping creates a `promo_label.keyword` multi-field, so the document can be found. On `mapping-demo-false`, that field **does not exist in the mapping**, so there will be no hits from this condition. This directly illustrates the difference between **data present in `_source`** and **data searchable via the index**.

### 7.4. Post-Lab Expectation Table

| Check | `dynamic: true` | `dynamic: false` | `dynamic: "strict"` |
| --- | --- | --- | --- |
| Write payload with `promo_label` | Succeeds | Succeeds | Fails |
| `_source` contains `promo_label` | Yes | Yes | No document |
| `_mapping` contains `promo_label` | Yes | No | No |
| `term` on `promo_label.keyword` finds hit | Typically yes after refresh | No | No document to search |
| Primary purpose | Auto-expand schema | Keep indexed schema fixed | Catch unexpected fields |

## 8. How Can Dynamic Mapping Cause "Mapping Explosion"?

A log ingestion system receives objects like:

```json
{
  "request_id": "R-101",
  "custom_metrics": {
    "metric_user_101": 10,
    "metric_user_102": 20,
    "metric_user_103": 30
  }
}
```

If every request introduces a new field name, dynamic mapping can cause the number of fields to grow rapidly. This is commonly called **mapping explosion**.

Consequences can include:

- Increased mapping/cluster state size, adding memory pressure and coordination overhead.
- More fields and index structures, complicating ingest and operations.
- Exceeding the index field limit, causing new documents to fail.
- Difficulty building shared queries, dashboards, common schemas, and consistent upgrades.

Solutions must fit the nature of the data:

- **Declare explicit properties** for fields that genuinely need filtering, searching, or aggregation.
- Use `dynamic: false` on flexible metadata sections if keeping content in `_source` suffices.
- Use **`flattened`** for key-value objects with very large or unstable key sets, if its query semantics meet requirements.
- Use **runtime fields** when certain fields need query-time interpretation without full indexing of each dynamic field.
- Normalize data in the pipeline so keys do not accidentally encode variable values like user IDs or session IDs.
- Set and monitor mapping field limits based on real needs rather than blindly raising limits indefinitely and ignoring the root cause.

Note: `flattened` does not provide all semantics of an object with separately typed fields; queries/sorting/ranges must be designed around this data type. Runtime fields also carry query-time cost. Choose based on real queries.

## 9. Dynamic Templates: Automatic Yet Rule-Driven

A middle ground between letting Elasticsearch infer everything and manually listing every field is **dynamic templates**. Templates let you set rules when Elasticsearch detects a new field—for example, mapping every string in a data region as `keyword`.

```http
PUT /events-template-lab
{
  "mappings": {
    "dynamic": true,
    "dynamic_templates": [
      {
        "strings_as_keywords": {
          "match_mapping_type": "string",
          "mapping": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      }
    ],
    "properties": {
      "event_id": {
        "type": "keyword"
      },
      "occurred_at": {
        "type": "date"
      }
    }
  }
}
```

Add a document:

```http
PUT /events-template-lab/_doc/1?refresh=wait_for
{
  "event_id": "E-01",
  "occurred_at": "2026-11-29T10:00:00Z",
  "service": "catalog",
  "region": "ap-southeast"
}
```

Verify:

```http
GET /events-template-lab/_mapping
```

Per the template, new string fields `service` and `region` are mapped as `keyword` instead of `text` with `keyword` as in the default example. Templates apply only to **newly discovered** fields matching the condition, and do not retroactively convert existing field mappings.

**Watch out:** dynamic templates do not replace controlling field counts. If data produces thousands of new field names, templates can still generate thousands of mapped fields. The ordering and match conditions of multiple dynamic templates also affect results, so test with sample data.

## 10. Nested Objects: How Strict Inherits and When `nested` Is Needed

### 10.1. Dynamic Policy Is Scoped Per Object

Consider the mapping:

```http
PUT /catalog-objects-lab
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "attributes": {
        "type": "object",
        "dynamic": true,
        "properties": {
          "brand": {
            "type": "keyword"
          }
        }
      },
      "compliance": {
        "type": "object",
        "properties": {
          "approved": {
            "type": "boolean"
          }
        }
      }
    }
  }
}
```

Here:

- Root is strict: `unknown_root` will be rejected.
- `attributes` has `dynamic: true`: new fields like `attributes.screen_size` can be auto-mapped.
- `compliance` omits `dynamic`: it inherits strict from the root; `compliance.unknown_flag` is rejected.

Illustrative document:

```http
PUT /catalog-objects-lab/_doc/1
{
  "sku": "LAPTOP-101",
  "attributes": {
    "brand": "ExampleBrand",
    "screen_size": 14
  },
  "compliance": {
    "approved": true
  }
}
```

The write succeeds if no other errors occur. Adding `compliance.unknown_flag` to the document will cause the operation to be rejected.

### 10.2. `object` and `nested` Solve Two Different Problems

`dynamic` answers: *is a new field allowed to appear?* `object` and `nested` answer: *how should nested JSON structures be represented to query relationships across attributes?*

Example:

```json
{
  "sku": "SHIRT-01",
  "variants": [
    {"color": "red", "size": "L"},
    {"color": "blue", "size": "S"}
  ]
}
```

With `variants` mapped as `object`, values can be flattened such that a query combining `color=red` and `size=S` matches even though **no single variant** has both values.

If business logic needs to preserve color-size pairs within each element, declare `variants` as `nested` and use a `nested` query. This is a mapping decision that must be made upfront; enabling strict on `variants` does not turn an `object` into `nested`.

```http
PUT /shirts-nested-lab
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "variants": {
        "type": "nested",
        "properties": {
          "color": {
            "type": "keyword"
          },
          "size": {
            "type": "keyword"
          }
        }
      }
    }
  }
}
```

When querying, you must use the `nested` query type:

```http
GET /shirts-nested-lab/_search
{
  "query": {
    "nested": {
      "path": "variants",
      "query": {
        "bool": {
          "filter": [
            { "term": { "variants.color": "red" } },
            { "term": { "variants.size": "S" } }
          ]
        }
      }
    }
  }
}
```

To run this in practice, add the `SHIRT-01` document to the index first. With the sample data shown, the `red + S` query rightly **does not match** when using nested, because they belong to two separate elements.

## 11. Dynamic Runtime Mapping: Flexible Yet Evaluated at Query Time

Elasticsearch also supports `dynamic: "runtime"` in versions providing that feature. When a new field has a recognized type, Elasticsearch can add a **runtime field** instead of a regular indexed field.

```http
PUT /events-runtime-lab
{
  "mappings": {
    "dynamic": "runtime",
    "properties": {
      "event_id": {
        "type": "keyword"
      }
    }
  }
}
```

Add data:

```http
PUT /events-runtime-lab/_doc/1?refresh=wait_for
{
  "event_id": "E-1001",
  "service": "checkout",
  "latency_ms": 57
}
```

Inspect the mapping to check which fields were added under `runtime`:

```http
GET /events-runtime-lab/_mapping
```

Unlike `dynamic: false`, declared runtime fields can be used in suitable queries/aggregations. However, they typically evaluate values at query time; for large datasets and frequently executed filters, cost can be higher than equivalent indexed fields.

**Do not assume** runtime fields support the exact same options as regular indexed fields. Supported types, syntax, and limits depend on Elasticsearch version and query type. A common design uses indexed fields for hot search criteria and runtime fields for flexible metadata queried occasionally.

## 12. How Much Can Mapping Change After an Index Has Data?

An Elasticsearch mapping is not a schema whose types can be freely swapped after data is indexed. Some changes are supported, but an **existing field's type** generally cannot be changed directly on the same index.

### 12.1. Intentionally Adding New Fields

Suppose `products-explicit-lab` already exists and we want to add `brand`:

```http
PUT /products-explicit-lab/_mapping
{
  "properties": {
    "brand": {
      "type": "keyword"
    }
  }
}
```

Adding a valid field mapping is generally supported. Because the root uses `dynamic: false`, documents carrying `brand` before the mapping update may have stored the value in `_source` without indexing it.

**Adding a mapping does not automatically reindex old values** sitting only in `_source`. To make old documents searchable by `brand`, reprocess/reindex those documents via an appropriate workflow.

### 12.2. Do Not Arbitrarily Change Field Types

If `price` was created as `keyword`, you cannot simply call:

```http
PUT /products-explicit-lab/_mapping
{
  "properties": {
    "price": {
      "type": "long"
    }
  }
}
```

Such a type-changing request will be rejected if the existing field is already another type. Build a new index with the right mapping, then migrate the data.

### 12.3. New Index + Reindex + Alias Workflow

General illustration:

```mermaid
flowchart LR
    V1["products-v1: old mapping"] --> R["_reindex / transformation pipeline"]
    R --> V2["products-v2: new mapping"]
    V2 --> QA["Verify count, sample data, queries, aggregations"]
    QA --> SW["Switch read alias"]
    SW --> C["Application uses stable alias name"]
```

Steps:

1. Create `products-v2` with the new mapping and analyzers, optionally backed by an appropriate index template.
2. Reindex data from `products-v1` to `products-v2`. If field formats change, **transform the data** to match the new types.
3. Verify document counts, reindex errors, sample records, Query DSL, aggregations, and performance.
4. If the source is still receiving writes, design **syncing for ongoing changes** during reindex (dual-write, CDC, or an appropriate mechanism); a single reindex pass does not automatically handle concurrent writes.
5. Switch read/write aliases according to a controlled plan; monitor errors and keep a rollback plan ready if needed.

Illustration of the reindex API when source/destination have compatible data:

```http
POST /_reindex
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
```

This command only illustrates the mechanism. It **does not automatically create the right mapping for `products-v2`**, does not automatically turn invalid price strings into numbers, and does not guarantee synchronization of concurrent writes while running. Reindexing can consume substantial resources, requiring monitoring and testing in an appropriate environment.

If the application uses a `products-read` alias currently pointing to `products-v1` and both indices are ready, you can switch the alias in a single request:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "products-v1",
        "alias": "products-read"
      }
    },
    {
      "add": {
        "index": "products-v2",
        "alias": "products-read"
      }
    }
  ]
}
```

This is a single-request alias update; the application must verify write synchronization, permissions, and rollback procedures. Do not delete the old index before completing verification.

## 13. Mapping and Query Quality: Practical Consequences

### 13.1. Analyzers Affect Full-Text Search

A `text` field `name` is processed by an analyzer into tokens for indexing and querying. For Vietnamese, tokenization, case folding, diacritics, and synonyms all affect the ability to match phrases like "tai nghe không dây".

Default dynamic mapping does not know that an application's data is Vietnamese or which analysis rules are needed. When search quality is a core requirement, proactively define appropriate mappings and analyzers, then measure relevance against a real query set.

### 13.2. Query DSL Must Match the Field Type

| Goal | Suitable Field | Typical Queries |
| --- | --- | --- |
| Search by product name | `name` as `text` | `match`, `multi_match` |
| Exact SKU lookup | `sku` as `keyword` | `term` |
| Category filter | `category` as `keyword` | `term`/`terms` |
| Price below threshold | `price` as numeric | `range` |
| Filter by date | `created_at` as `date` | `range` |
| Aggregate by category | `category` as `keyword` | `terms aggregation` |
| Semantic search by embedding | Explicitly declared vector field | kNN/vector query per version |

A query targeting the wrong field sometimes **reports no error** and simply returns 0 results or unexpected matches. Always inspect `_mapping` and write tests aligned with search requirements.

### 13.3. Mapping Affects Cluster Resources

Uncontrolled dynamic mapping can cause excessive fields and a large cluster state. Unnecessary multi-fields increase indexing/storage overhead. Runtime fields can raise query compute cost; fielddata on `text` can pressure JVM heap. Mapping rules are part of **performance optimization**, not just "formatting JSON properly."

In multi-shard, multi-index, distributed clusters, inconsistent mappings also complicate unified search: having `price` as numeric in index A and text/keyword in index B prevents queries/aggregations from sharing consistent semantics.

## 14. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Letting dynamic mapping infer all business fields | Data type locked by first document | Declare explicit mappings for key fields |
| Assuming explicit `properties` automatically enables strict | New fields still appear if `dynamic` remains true | Set `dynamic` policy explicitly |
| Assuming `dynamic: false` rejects new fields | Data is accepted, but unmapped fields cannot be searched | Choose `"strict"` if rejection is needed |
| Assuming strict enforces required fields | Documents missing `sku` can still pass mapping | Validate in application/pipeline |
| Using `term` on `text` for whole-value matching | Results do not match exact keyword filtering | Use the corresponding `keyword` field |
| Using `match` on SKU codes | Analyzer may transform the value unexpectedly | Map as `keyword` and use `term` query |
| Sending `"1490000"` as string for numbers without coercion control | May be coerced or fail depending on mapping | Normalize JSON numbers; use `coerce: false` when needed |
| Letting dynamic keys become field names | Mapping explosion | Use appropriate objects, `flattened`, or redesign data |
| Assuming adding a mapping updates old documents | Old values still lack index entries for the new field | Reprocess/reindex old documents |
| Trying to convert `keyword` to `long` on an existing field | Elasticsearch rejects incompatible change | Create new index, transform, and reindex |
| Enabling `fielddata=true` on many `text` fields | Heap usage can spike | Use `keyword` multi-fields where appropriate |
| Treating strict as an authorization mechanism | Sensitive data can still be stored/returned in valid fields | Use authentication, authorization, and data policies |

### 14.1. Diagnosing Bulk API Item Failures

The Bulk API may return HTTP success even when certain write operations are rejected due to strict mapping or mistyped fields. Inspect `errors` and each `items[i].<action>.error` to see **which document** failed. Never rely solely on the top-level HTTP status.

An undeclared-field error is a **data/schema** error and usually should not be retried blindly: fix the payload or update the mapping after reviewing the schema change. Transient resource errors like `429` require a different retry strategy. These two categories must be clearly separated.

### 14.2. Type Errors Even When the Field Is Declared

For example, `price` is declared `long` with `coerce: false`:

```http
PUT /products-explicit-lab/_doc/102
{
  "sku": "HEADPHONE-102",
  "name": "Tai nghe cho phòng họp",
  "price": "không rõ",
  "category": "audio"
}
```

The operation typically fails because `price` cannot be parsed into the declared numeric type. This error **does not stem from strict or dynamic**, but from the field's data-type parser.

To represent "price unavailable," agree on a data model such as omitting the field, using `null` appropriately, or a separate status field; do not stuff descriptive strings into numeric fields and expect the mapping to adapt.

## 15. Java and Spring Data Elasticsearch Integration

In Java/Spring Boot applications, mappings typically align with domain data types and serialization rules. You can use the **Elasticsearch Java API Client** to create indices/mappings, or **Spring Data Elasticsearch** with annotations and index management APIs depending on the version.

Conceptual example of a document class in Spring Data Elasticsearch (illustrative syntax; check exact imports and APIs against your library version):

```java
@Document(indexName = "products-explicit-lab")
public class ProductDocument {

    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    @Field(type = FieldType.Text)
    private String name;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Long)
    private Long price;

    @Field(type = FieldType.Date)
    private Instant createdAt;

    // Constructors/getters/setters per application design
}
```

Key takeaways:

- Application annotations and existing server-side mappings **must be compatible**. Editing annotations does not automatically alter the mapping of an index containing data.
- If multiple services write to the same index, establish a shared **schema contract** and unified field-change governance instead of letting whichever service writes first dictate the mapping.
- Under a strict model, ingestion APIs must explicitly validate field names, types, semantics, and schema versions before Bulk/Index calls.
- For zero-downtime schema changes, use index versioning, reindexing, and aliases alongside a data transformation workflow.
- Mapping determines which Query DSL clauses, aggregations, and vector searches clients can use effectively; mapper/serializer choices directly affect outgoing payloads.

## 16. Criteria for Choosing Dynamic, Explicit, and Strict in Projects

No single policy is optimal for every index. Base your decision on **schema volatility**, **query criticality**, and **unexpected-data handling**.

| Data Category | Starting Point to Consider | Rationale |
| --- | --- | --- |
| Product catalogs, orders, searchable accounts | Explicit mapping + strict or false per data contract | Prevents wrong mappings and silent schema bugs |
| Log data with core stable fields and variable metadata | Explicit core fields + objects with dynamic false/`flattened`/runtime | Protects core fields from mapping explosion |
| Prototypes, notebooks, exploratory datasets | Controlled dynamic mapping | Fast iteration, while inspecting `_mapping` regularly |
| Events with new string attributes mostly used for exact match | Dynamic templates for controlled fields | Automates field types by rule |
| Documents with specs varying across categories | Separate core typed fields from flexible region | Preserves key queries while allowing metadata growth |
| High-completeness/high-accuracy datasets | Strict combined with business validation | Fails fast on unexpected fields, easy ingest monitoring |

A practical design process:

1. List business queries: full-text, exact filters, sorting, aggregations, vectors, time conditions.
2. Mark fields needing stable indexed structures; pick suitable types, analyzers, multi-fields, and doc values.
3. Specify which regions may accept new fields, configuring `dynamic` **per object**.
4. Decide how to react to unexpected fields: accept, store unindexed, or reject.
5. Create a test index, ingest representative data, and **read back `_mapping`**.
6. Test queries, aggregations, parse/coerce errors, performance, and field limits.
7. Manage mappings through versioning/templates/reindexing instead of ad-hoc production edits.

## 17. Practice Exercises and Self-Check Questions

### Exercise A — Predict Dynamic Mapping

Create a default index and send this document:

```json
{
  "sku": "000123",
  "price": 199000,
  "discount": null,
  "labels": ["sale", "new"],
  "created_at": "2026-11-29"
}
```

Predict the mapping of `sku`, `price`, `discount`, `labels`, and `created_at`. Then query `_mapping` to verify. Explain why `sku` should not be turned into a number even though it consists only of digits.

### Exercise B — Compare Three Policies

Using the lab from Section 7, carry out three tasks:

1. Send the document with `promo_label` to all three indices.
2. Read `_source` and `_mapping` after writing.
3. Search using `term` on `promo_label.keyword` and explain why one index returns a hit, one returns none, and one rejects the write.

### Exercise C — Strict at Root, Flexible in Child Object

Design an event index with these requirements:

- `event_id` and `event_type` are keyword.
- `occurred_at` is date.
- Reject new fields at root.
- Inside `metadata`, many unexpected keys may appear, but they only need to be saved in `_source` without being searchable yet.

Write the mapping and test sending a document with `metadata.request_id`; then add `unknown_root` and observe the error.

### Exercise D — Mapping Evolution

An index currently stores `price` as keyword, while the system needs range queries and average aggregations. Outline a migration plan:

1. Check whether source data can be parsed as numbers.
2. Create a new index with numeric `price` and currency unit rules.
3. Reindex with necessary data transformations.
4. Verify counts, values, and queries.
5. Switch aliases and handle writes arriving during the transition.

Explain why you should not try updating the old field's type directly on the live search index.

### Exercise E — Identifying `object` and `nested` Pitfalls

A document contains a list of variants `[{"color":"red","size":"L"},{"color":"blue","size":"S"}]`. Explain why an `object` mapping can yield false matches when combining `color=red` with `size=S`, and write a `nested` mapping to preserve per-element relationships.

### Review Questions

1. Does dynamic mapping automatically recognize `sku` as an ID code and `category` as a business keyword?
2. How do explicit mapping and `dynamic: "strict"` differ?
3. Under `dynamic: false`, does a new field appear in `_source`? Can it be filtered like an indexed field?
4. When strict is set at root, how does a child object without its own `dynamic` setting handle new fields?
5. Can a field already mapped as `keyword` be changed directly to `long`? What is the alternative?
6. Why can dynamic templates still cause mapping explosion?
7. Does strict mode require a document to contain every declared field?
8. Why must Bulk responses be checked per item even when the outer HTTP request succeeds?
9. Does adding an explicit field to a mapping automatically index historical values sitting in `_source`?
10. When should `flattened` or runtime fields be used instead of many dynamic fields?

**Takeaway:** Dynamic mapping lets you start fast, but inferred types follow sample data and cannot easily enforce a schema contract. Explicit mapping provides full control over how fields are stored, searched, and analyzed. `dynamic: "strict"` catches unexpected fields at write time, whereas `dynamic: false` retains source data without indexing new fields. Choose policies based on query requirements, data stability, and your system's mapping-evolution workflow.
