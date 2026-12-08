# Parameters `index`, `doc_values`, `store`, `null_value`, and `ignore_above`

## 1. Objectives and Context

When declaring a mapping for a field in Elasticsearch, choosing `type` only answers **what kind of data this value is**. The next mapping parameters determine whether Elasticsearch builds structures for searching, stores columnar data for sorting/aggregating, stores a separate copy of the field for retrieval, how `null` values are handled, and whether overly long strings are skipped during indexing.

Five core parameters:

- **`index`**: controls whether structures are indexed for lookup/querying.
- **`doc_values`**: controls per-document, column-oriented storage commonly used for sorting, aggregations, and scripts.
- **`store`**: separately stores the field's value in retrievable stored fields.
- **`null_value`**: substitutes explicit `null` with a valid value **at the indexing layer**, without altering the original JSON.
- **`ignore_above`**: skips string values exceeding a character threshold when indexing into structures of supported field types.

This lesson belongs to the **Basic Mappings** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. Across the module, learners build document indexing and search capabilities in Elasticsearch—from mappings, analyzers, Query DSL, and relevance scoring to aggregations, vector search, shard management, query optimization, security, backups, and Java/Spring Data Elasticsearch. These five parameters sit at the boundary between **data semantics**, **queryability**, and **storage cost**.

After studying this lesson, you should be able to:

1. Explain why a field appears in `_source` yet cannot be used for searching or sorting.
2. Choose `index`/`doc_values`/`store` configurations tailored to Query DSL, aggregations, sorting, and fetching needs.
3. Distinguish explicit `null`, missing fields, empty arrays, and strings skipped due to `ignore_above`.
4. Write intentional mappings and predict the behavior of `term`, `exists`, `range`, `sort`, and `stored_fields`.
5. Run REST API labs to prove behavior rather than guessing from the original JSON data.
6. Recognize mapping changes that require reindexing and the risks of over-optimizing storage.

> **Limitation:** Not every parameter is supported by every field type. A `text` field and a `keyword` field have different indexing mechanisms and `doc_values` options. In real deployments, verify against your current mapping and the documentation for your Elasticsearch version.

## 2. Separating the Storage Layers of a Field

A source document:

~~~json
{
  "sku": "SKU-1001",
  "title": "Cà phê rang mộc",
  "price_vnd": 150000,
  "note": "Kiểm tra thủ công"
}
~~~

Elasticsearch does not merely "save the JSON and search inside that JSON." Depending on the mapping, the same value can flow into several distinct structures.

~~~mermaid
flowchart TD
    A["Submitted JSON document"] --> B["Mapping + field analysis"]
    A --> SRC["`_source`: source JSON<br/>if stored"]
    B --> IDX["`index: true`<br/>structures for search"]
    B --> DV["`doc_values: true`<br/>columnar values"]
    B --> ST["`store: true`<br/>separate stored field"]
    IDX --> Q["Full-text query/filter,<br/>term, range depending on field"]
    DV --> AG["Sort / aggregation / script<br/>and certain queries"]
    ST --> FE["`stored_fields` fetch"]
    SRC --> OUT["`_source` fetch"]
~~~

This is a logical model. Physical structures depend on field type and Lucene/Elasticsearch version. For example:

- `text` fields are usually tokenized by an analyzer and stored in an inverted index for full-text search.
- `keyword` fields usually index exact values and have `doc_values` enabled by default for filtering/aggregation/sorting.
- Numeric and date fields use data-type-appropriate search structures while typically also having `doc_values`.
- `_source` keeps the original document (per index configuration and capabilities) for retrieval and other operations; it is **distinct** from search structures.
- `store: true` saves a copy of the field fetchable on its own, which does not mean the field is searchable.

A single field can simultaneously have an inverted/search index, doc values, a stored field, and presence in `_source`. Disabling one structure does not automatically remove the others.

### 2.1. Quick Identification Table

| Question | Relevant Structure / Setting |
|---|---|
| Find documents containing a term in `title`? | `index` on `title`, analyzer, and Query DSL |
| Filter exact `category` as keyword? | Search index of `category`; some fields can query via doc values when unindexed |
| Sort products by `price_vnd`? | `doc_values` of the numeric field |
| Compute `terms` aggregation by `category`? | Typically uses `doc_values` of `keyword` |
| Retrieve document content for display? | `_source` or appropriate fetch options |
| Retrieve a single stored field separately? | `store: true` and `stored_fields` |
| Want users to find documents with `status: null`? | Consider `null_value` with an intentional sentinel |
| Overly long string appears in `_source` but cannot be filtered? | Check `ignore_above` and ignored-value metadata |

## 3. `index`: Should Structures for Querying Be Built?

### 3.1. How to Declare

Example mapping:

~~~json
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "index": true
      },
      "internal_note": {
        "type": "text",
        "index": false
      }
    }
  }
}
~~~

- `title` needs full-text search, so it is indexed.
- `internal_note` only needs to be kept for internal display; if searching on the field is unnecessary, `index: false` can be a sensible choice.

For many common fields, `index` defaults to `true`. However, do not assume every field indexes the same way: `text`, `keyword`, numbers, dates, geo, and vectors have different mechanisms.

### 3.2. Does `index: false` Delete the Value From the Document?

**No.** If `_source` is stored, the field value can still appear in `_source`:

~~~json
{
  "_source": {
    "title": "Cà phê rang mộc",
    "internal_note": "Kiểm tra thủ công"
  }
}
~~~

However, `match` on `internal_note` will not work like on an ordinarily indexed `text` field. If a field lacks a supported query structure, Elasticsearch may return an error rather than silently scanning `_source`.

This matters when designing fields like internal notes, diagnostic payloads, auxiliary descriptions, or display-only metadata that never needs querying.

### 3.3. Notable Exception: Doc-Value-Only Fields

For **certain field types that support doc values**—such as `keyword`, numbers, dates, booleans, or IPs—Elasticsearch can support querying **when `index: false` and `doc_values: true`**, usually slower than querying optimized index structures.

Example:

~~~json
{
  "rating": {
    "type": "double",
    "index": false,
    "doc_values": true
  }
}
~~~

`rating` can be used in sorting and aggregations; certain `range` queries can also execute via doc values. This is not a promise that every query type works or that every field is queryable when unindexed.

**Distinction:**

- `index: false` and `doc_values: true`: may still support certain queries, though performance is usually suboptimal for frequent filtering.
- `index: false` and `doc_values: false`: generally leaves no structure for searching/sorting/aggregating on the field, even if the value remains in `_source` or stored fields.
- `index: true` and `doc_values: false`: can still be searched according to field capabilities, but lacks default doc values for sorting/aggregations/scripts.

For conditions frequently used in filters, do not disable `index` just to save a little space without benchmarking.

### 3.4. When to Consider `index: false`

- Data must be returned to users but is **never** used as a search condition.
- Values are used only for sorting or aggregations in a workload that accepts doc-values performance characteristics.
- Large auxiliary payloads kept in `_source` without building term indices, provided overall footprint remains controlled.
- Sensitive data that does not need indexing: omitting the search index limits one access vector, yet **does not replace access control** on `_source`, snapshots, or APIs.

If the goal is to skip parsing/indexing an entire object, mechanisms like `enabled: false` on objects exist where supported. That **differs** from `index: false` on a specific field and should be studied separately.

## 4. `doc_values`: Columnar Storage for Reading Field Values

### 4.1. Why Is Columnar Access Useful?

When searching with an inverted index, we go from **value/term to list of documents**. However, to sort results by price, the engine needs to know **each document's price** in the result set.

Example:

~~~text
Document      price_vnd
P-001         150000
P-002         320000
P-003         85000
~~~

The **doc values** structure serves document/field-oriented access, making it well suited for sorting, aggregations, and reading values from scripts. Structurally, it is column-oriented and persisted on disk alongside related index data.

### 4.2. Defaults and Support Scope

`doc_values` is normally enabled by default for types such as:

- `keyword`;
- numerics: `integer`, `long`, `double`, etc.;
- `date`, `boolean`;
- certain other types depending on mapping capabilities and version.

**Analyzed `text` fields for full-text search do not have `doc_values` under the same mechanism.** To sort/aggregate by exact name or category, usually create a **`keyword` multi-field**:

~~~json
{
  "properties": {
    "name": {
      "type": "text",
      "fields": {
        "raw": {
          "type": "keyword",
          "ignore_above": 256
        }
      }
    }
  }
}
~~~

Then:

- `name` serves `match`, `match_phrase`, and relevance scoring.
- `name.raw` can serve `term`, sorting, and aggregations when values qualify for indexing/doc-values.
- `ignore_above` on `name.raw` limits indexing long strings in the **subfield**, without stripping tokens from `name`.

Do not enable `fielddata` on every `text` field just to aggregate; that feature can consume substantial JVM heap and is usually inappropriate when a `keyword` subfield works.

### 4.3. Enabling/Disabling `doc_values`

~~~json
{
  "mappings": {
    "properties": {
      "category": {
        "type": "keyword",
        "index": true,
        "doc_values": true
      },
      "external_key": {
        "type": "keyword",
        "index": true,
        "doc_values": false
      }
    }
  }
}
~~~

In the mapping above:

- `category` suits filtering, sorting, and aggregations.
- `external_key` can still be looked up exactly by term since `index: true`, but sorting/aggregations relying on doc values will not work as in the default setup.

`doc_values` does not determine whether the document appears in `_source`, nor does it mean the field has `store: true`.

### 4.4. Example Query DSL Using Doc Values

~~~http
GET /products_mapping_demo/_search
{
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "rating": "desc"
    }
  ],
  "_source": ["sku", "title", "rating"]
}
~~~

If `rating` is `double` with `doc_values: true`, Elasticsearch has the basis to fetch values used for sorting even when `index: false`.

~~~http
GET /products_mapping_demo/_search
{
  "size": 0,
  "aggs": {
    "average_rating": {
      "avg": {
        "field": "rating"
      }
    }
  }
}
~~~

Aggregations can also read `rating` via doc values. When only full-text search is needed on `title`, these operations should not be run directly on `text` as if it were keyword/numeric.

### 4.5. Do Doc Values Always Make Search Fast?

**No.** Doc values are optimized for specific value-retrieval patterns, especially sorting/aggregations. They are **not** a general replacement for the inverted index or per-field search structures. For fields frequently used in filters needing low latency, proper indexing can matter far more than having doc values.

Do not confuse `doc_values` (a physical structure) with the `fields` section in a response: a field can be returned via the Fields API without implying `stored_fields` or `_source` is the sole retrieval mechanism.

## 5. `store`: Separately Storing Field Values for Fetching

### 5.1. What Does `store: true` Actually Do?

By default, many fields have `store: false`. Elasticsearch can still return values from `_source`. When `store: true` is enabled on a supported field, that field's value is **stored separately** in Lucene stored fields so it can be requested directly.

~~~json
{
  "properties": {
    "sku": {
      "type": "keyword",
      "store": true
    },
    "description": {
      "type": "text",
      "store": false
    }
  }
}
~~~

Not every field should enable `store: true`. If `_source` already covers returning data, storing an extra separate copy increases disk usage without clear benefit.

### 5.2. `store` Is Independent of `index` and `doc_values`

A field may be strictly display-only:

~~~json
{
  "internal_note": {
    "type": "text",
    "index": false,
    "store": true
  }
}
~~~

It is **not indexed for text queries**, yet its value can be retrieved via `stored_fields`. Example:

~~~http
GET /products_mapping_demo/_search
{
  "_source": false,
  "stored_fields": ["internal_note"],
  "query": {
    "term": {
      "sku": "SKU-001"
    }
  }
}
~~~

A typical hit:

~~~json
{
  "_index": "products_mapping_demo",
  "_id": "1",
  "_score": 1.0,
  "fields": {
    "internal_note": ["Đã kiểm tra thủ công"]
  }
}
~~~

Metadata/score fields are illustrative; `_score` depends on the query and index statistics. **Important note:** `stored_fields` can return values inside **arrays**, even when the value in `_source` is a scalar.

### 5.3. How Do `store`, `_source`, and `doc_values` Differ?

| Aspect | `_source` | `store: true` | `doc_values: true` |
|---|---|---|---|
| Value scope | Original JSON document or source representation per index mode | Separately stored field | Column-encoded field values |
| Common goal | Return document, reindex/update per index capability | Fetch a single field separately | Sorting, aggregations, scripts, and certain queries |
| Used for full-text search? | Not directly | No | Not an option for `text` |
| Used for sorting/aggregations? | Not the default structure | Not the default structure | Yes, for supported types |
| Configuration | `_source` and suitable index mode | `store` on field | `doc_values` on field |
| Behavior with `null` | Keeps source value | Depends on actual stored value | Affected by `null_value` at index layer if configured |

**Do not disable `_source` just because `store` is enabled.** `_source` is vital for many Elasticsearch features, reindexing, and updates; source modes and the ability to disable source also depend on index type and version. That optimization must be evaluated independently, not inferred from `store: true`.

### 5.4. When Might `store: true` Be Worth Considering?

- Applications frequently need only a few small fields from documents with very large `_source`.
- There is a need to fetch field values separately in a supported storage configuration.
- Latency/payload gains are measured to outweigh the cost of storing extra data.

Conversely, if you simply want a smaller HTTP response, **`_source` filtering** should be considered first. It selects which fields to return to the client without storing extra stored fields:

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "title"],
  "query": {
    "match_all": {}
  }
}
~~~

Limiting the response alone does not prove reduced disk I/O reading source in every scenario; actual optimization requires benchmarking.

## 6. `null_value`: Creating a Searchable Value for Explicit `null`

### 6.1. Why Is `null` Usually Hard to Query?

On a normally indexed field, these three documents differ in `_source`:

~~~json
{"sku": "SKU-001", "status": "available"}
{"sku": "SKU-002", "status": null}
{"sku": "SKU-003"}
~~~

By default, an explicit `null` **does not create an indexed value**. An absent field creates no value either; therefore, an `exists` query cannot tell these two cases apart from the index structure alone.

`null_value` allows substituting an explicit `null` with a valid **sentinel** at index time:

~~~json
{
  "status": {
    "type": "keyword",
    "null_value": "__NULL__"
  }
}
~~~

When writing:

~~~json
{
  "sku": "SKU-002",
  "status": null
}
~~~

Elasticsearch can record `__NULL__` for `status` in the index/doc values structures, letting you query with:

~~~json
{
  "query": {
    "term": {
      "status": "__NULL__"
    }
  }
}
~~~

**Yet `_source.status` remains `null`**, never converted into the string `"__NULL__"`. That is why the same document can look different when inspecting `_source` versus query results.

### 6.2. `null_value` Does Not Handle Every Form of "No Value"

| Input Data | Handled by `null_value`? | Meaning |
|---|---|---|
| `"status": null` | Yes, if type supports it and configured | Indexes the sentinel |
| Missing `status` key | No | Missing field remains missing |
| `"status": []` | No | Empty array has no elements to index |
| `"status": ["active", null]` | The `null` element may use sentinel | Can have both term `active` and the sentinel |
| `"status": ""` | Not automatically treated as null | Empty string is a distinct value if supported by type |
| `"status": "unknown"` | No | Real string value, distinct from sentinel unless colliding |

Most importantly, distinguish **explicit null** from **missing field**. If business logic must find both missing-field documents and `null` documents, `null_value` alone is insufficient; design data representations at the source or add query logic.

### 6.3. Choosing a Sentinel Intentionally

The sentinel must be a value **valid for the field type**. Example:

~~~json
{
  "properties": {
    "status": {
      "type": "keyword",
      "null_value": "__NULL__"
    },
    "price_vnd": {
      "type": "long",
      "null_value": -1
    }
  }
}
~~~

`-1` is only an example if the system's valid price domain never includes negative prices. If `-1` can also be a real value, term/range/aggregation operations on it cannot distinguish original `null` from original `-1`.

Guidelines:

1. Pick a sentinel that **never collides with valid values** per business rules.
2. Document its meaning in schemas/APIs; never let clients mistake `__NULL__` for a real status.
3. Watch aggregations: the sentinel can appear as a bucket or affect metrics.
4. To distinguish all three states—**missing**, **null**, and **valued**—consider adding a dedicated status field populated by the writer.
5. Do not blindly apply `null_value` to `object`, `nested`, or `text`; check type support.

### 6.4. How Does `exists` Behavior Change?

Suppose `status` has `null_value: "__NULL__"`:

- `"status": "available"`: `exists(status)` matches.
- `"status": null`: `exists(status)` can also match because the sentinel is indexed.
- Document missing `status` completely: `exists(status)` does not match.
- `"status": []`: no value indexed; does not match unless another structure creates a value.

To find documents with explicit null indexed via sentinel, run a `term` query for the sentinel. To find fields **lacking an indexed value**, use `must_not` with `exists`, while remembering other causes of unindexed values—especially `ignore_above` and disabling both `index` and `doc_values`.

## 7. `ignore_above`: Skipping Overly Long Strings During Indexing

### 7.1. Mechanism

For exact-string field types like `keyword`, `ignore_above` specifies the maximum string length accepted for indexing. Example:

~~~json
{
  "properties": {
    "tags": {
      "type": "keyword",
      "ignore_above": 12
    }
  }
}
~~~

If input data contains:

~~~json
{
  "tags": ["coffee", "very-long-tag-value"]
}
~~~

Then:

- `"coffee"` is at or below the threshold → indexed as a `keyword` value.
- `"very-long-tag-value"` exceeds the threshold → skipped in the corresponding index structures.
- Both values remain in `_source` if source is stored.
- A `term` query for `"very-long-tag-value"` on `tags` will **not match** this document based on the ignored value, even though the string sits in source JSON.
- Arrays are evaluated **per string element**; valid elements are not dropped just because another element exceeds the threshold.

**`ignore_above` does not truncate strings to 12 characters.** It decides whether to include the value in index structures at all. Skipping a value can cause `exists` not to match if no other value is indexed.

### 7.2. When Is It Useful?

- `keyword` fields receiving external data where occasional abnormal strings are huge.
- Name/description multi-fields with `text` for full-text and a `keyword` subfield for exact match/sorting.
- Avoiding indexing giant keywords that bring no analytical value yet add overhead or risk Lucene term byte limits.
- Explicitly defining "values too long are ineligible for exact search" and checking business impact.

Multi-field example:

~~~json
{
  "properties": {
    "title": {
      "type": "text",
      "fields": {
        "exact": {
          "type": "keyword",
          "ignore_above": 20
        }
      }
    }
  }
}
~~~

With `title = "Máy xay cà phê cầm tay loại tốt"`:

- Tokens generated by the analyzer on `title` are still indexed for full-text search.
- Because the full string exceeds 20 characters, `title.exact` has no indexed/doc-values entry for it.
- Sorting or aggregating on `title.exact` treats this document as missing a value for that subfield.

This explains why a user can **find** a product via `match` yet not see it in a `terms` aggregation bucket on `title.exact`.

### 7.3. Character Length vs. Lucene Byte Limit

`ignore_above` is normally specified in **character count** of the string value. However, Lucene also enforces a **UTF-8 byte** limit per term (around 32,766 bytes maximum in common versions). A Unicode string can take more bytes than characters.

Therefore:

- Do not set huge thresholds just because Vietnamese text looks short in characters.
- Watch out for emojis or multi-byte UTF-8 characters.
- Choose thresholds based on real query requirements, source data traits, and Elasticsearch/Lucene version.
- If very long whole strings must be matched, revisit the design: use `text` for word search, a normalized hash/ID for exact matching, or another fitting structure. Do not assume every string should become a single keyword term.

### 7.4. Defaults and Dynamic Mapping

In some common dynamic mapping setups, Elasticsearch generates a `keyword` subfield for strings with `ignore_above: 256`. This is a **context/version-specific behavior**, not a reason to assume every explicitly declared `keyword` field defaults to 256.

Always inspect the actual configuration:

~~~http
GET /products_mapping_demo/_mapping
~~~

If you see `title.exact.ignore_above: 20`, understand that values longer than 20 characters may be missing from the exact subfield, even though `title` as `text` remains searchable.

### 7.5. Identifying Ignored Values

In versions and field types that support it, Elasticsearch may report `_ignored` metadata or details like `ignored_field_values` in the Fields API to help diagnose ignored values. Exact representation depends on API/version.

Do not treat the absence of `_ignored` as sole proof that data was indexed. A more reliable verification workflow:

1. Read the mapping and `ignore_above` threshold.
2. Read the document's `_source` to inspect the input value.
3. Verify using `term` or `exists` on the relevant field/subfield.
4. Where available, use ignored-fields metadata per version to assist investigation.

## 8. Comparing the Five Parameters by Scenario

| Parameter | Controls | Typical Impact When Toggled | Modifies Original `_source`? |
|---|---|---|---|
| `index` | Field search index | Disabling removes fast query capability; some types remain queryable via doc values | No |
| `doc_values` | Columnar values | Disabling usually breaks sorting/aggregations/scripts | No |
| `store` | Separate stored field | Enabling lets `stored_fields` fetch the field separately | No |
| `null_value` | Replacement value when indexing explicit `null` | Allows searching sentinel/`exists` via indexed representation | No |
| `ignore_above` | Maximum indexed string length | Values above threshold are excluded from lookup/sort/aggregation in the relevant structure | No |

### 8.1. Typical Configurations

**Lookup by product code + group by category:**

~~~json
{
  "sku": {
    "type": "keyword",
    "index": true,
    "doc_values": true
  },
  "category": {
    "type": "keyword",
    "index": true,
    "doc_values": true
  }
}
~~~

**Full-text search and sort by exact name:**

~~~json
{
  "title": {
    "type": "text",
    "fields": {
      "raw": {
        "type": "keyword",
        "ignore_above": 256
      }
    }
  }
}
~~~

**Display-only value:**

~~~json
{
  "internal_note": {
    "type": "text",
    "index": false,
    "store": true
  }
}
~~~

**Statistics on a score, rarely filtered:**

~~~json
{
  "rating": {
    "type": "double",
    "index": false,
    "doc_values": true
  }
}
~~~

**Status distinguishing explicit null:**

~~~json
{
  "status": {
    "type": "keyword",
    "null_value": "__NULL__"
  }
}
~~~

These snippets illustrate **field** configurations, not complete `PUT index` bodies. When deploying, place them under `mappings.properties` per the Elasticsearch schema.

## 9. REST API Lab: Seeing the Same Value Across Different Structures

The lab uses a test Elasticsearch environment via **Kibana Dev Tools Console** or a compatible HTTP client. Permissions to create indices, write, and read documents are required. Numbers like `took`, `_score`, or execution times are illustrative only and need not match across runs.

### 9.1. Step 1 — Create Mapping With All Five Parameters

~~~http
PUT /products_mapping_demo
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword",
        "index": true,
        "doc_values": true,
        "store": true
      },
      "title": {
        "type": "text",
        "index": true,
        "fields": {
          "exact": {
            "type": "keyword",
            "ignore_above": 20
          }
        }
      },
      "status": {
        "type": "keyword",
        "null_value": "__NULL__"
      },
      "tags": {
        "type": "keyword",
        "ignore_above": 12
      },
      "rating": {
        "type": "double",
        "index": false,
        "doc_values": true
      },
      "internal_note": {
        "type": "text",
        "index": false,
        "store": true
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
~~~

**Design rationale:**

- `dynamic: "strict"` catches undeclared fields in the lab instead of auto-creating unintended mappings.
- `sku` is indexed, has doc values, and is stored for comparison.
- `title` searches by tokens; `title.exact` has a 20-character limit to demonstrate ignored values.
- `status` distinguishes explicit null from missing using a sentinel.
- `tags` uses a low 12-character threshold to make test cases easy to trigger.
- `rating` has doc values without a search index.
- `internal_note` is unindexed yet stored separately for fetching.
- `created_at` is a standard date, illustrating a typical range/sort field.

In production, 12 and 20 are **intentionally tiny for testing**, not general product recommendations. Choose thresholds suited to your data and queries.

### 9.2. Step 2 — Add Four Documents

~~~http
PUT /products_mapping_demo/_doc/1?refresh=true
{
  "sku": "SKU-001",
  "title": "Cà phê rang mộc",
  "status": "available",
  "tags": ["coffee", "very-long-tag-value"],
  "rating": 4.2,
  "internal_note": "Đã kiểm tra thủ công",
  "created_at": "2026-01-10T08:00:00Z"
}
~~~

~~~http
PUT /products_mapping_demo/_doc/2?refresh=true
{
  "sku": "SKU-002",
  "title": "Máy xay cà phê cầm tay loại tốt",
  "status": null,
  "tags": ["appliance"],
  "rating": 4.6,
  "internal_note": "Chưa duyệt ảnh mô tả",
  "created_at": "2026-01-11T09:00:00Z"
}
~~~

~~~http
PUT /products_mapping_demo/_doc/3?refresh=true
{
  "sku": "SKU-003",
  "title": "Ấm pha cà phê",
  "tags": [],
  "rating": 3.9,
  "internal_note": "Hàng chưa niêm yết",
  "created_at": "2026-01-12T10:00:00Z"
}
~~~

~~~http
PUT /products_mapping_demo/_doc/4?refresh=true
{
  "sku": "SKU-004",
  "title": "Bình giữ nhiệt",
  "status": "available",
  "tags": ["coffee"],
  "rating": 4.8,
  "internal_note": "Được phép hiển thị",
  "created_at": "2026-01-13T11:00:00Z"
}
~~~

Expected in `_source`:

| ID | `status` | `title.exact` | `tags` |
|---|---|---|---|
| 1 | `available` | Has indexed value since shorter than 20 characters | `coffee` indexed; long string not indexed |
| 2 | Explicit `null` | No indexed value since title exceeds 20 | `appliance` indexed |
| 3 | Field missing | Has indexed value | Empty array creates no terms |
| 4 | `available` | Has indexed value | `coffee` indexed |

In this lab, `refresh=true` makes documents searchable right after each request. This is a demo choice; firing continuous refreshes in production write streams can hurt throughput and resource consumption.

### 9.3. Step 3 — Inspect `_source` to Confirm Original Data

~~~http
GET /products_mapping_demo/_doc/2
~~~

You will see:

~~~json
{
  "_source": {
    "sku": "SKU-002",
    "title": "Máy xay cà phê cầm tay loại tốt",
    "status": null,
    "tags": ["appliance"],
    "rating": 4.6,
    "internal_note": "Chưa duyệt ảnh mô tả",
    "created_at": "2026-01-11T09:00:00Z"
  }
}
~~~

The JSON snippet shows only the `_source` branch. An actual `GET` also includes metadata like `_index`, `_id`, `_version`, `_seq_no`, `_primary_term`, or other fields depending on the request.

Notice that `status` remains `null` despite the mapping having `null_value: "__NULL__"`. This is the core point.

### 9.4. Step 4 — Find Explicit Null Using the Sentinel

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "status"],
  "query": {
    "term": {
      "status": "__NULL__"
    }
  }
}
~~~

**Expected:** document `2` matches, because `status: null` was represented as the sentinel in the index.

Try an existence query:

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "status"],
  "query": {
    "exists": {
      "field": "status"
    }
  }
}
~~~

**Expected:** documents `1`, `2`, `4`. Document `3` lacks `status` and does not match. This demonstrates that `exists` checks indexable values, not just key presence in source JSON.

Find missing fields:

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "status"],
  "query": {
    "bool": {
      "must_not": [
        {
          "exists": {
            "field": "status"
          }
        }
      ]
    }
  }
}
~~~

**Expected:** `SKU-003`. Do not confuse this case with `SKU-002`, which has an explicit `null`.

### 9.5. Step 5 — Prove `ignore_above` Does Not Truncate Source Content

Query on `tags`:

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "tags"],
  "query": {
    "term": {
      "tags": "coffee"
    }
  }
}
~~~

**Expected:** `SKU-001` and `SKU-004`.

However:

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "tags"],
  "query": {
    "term": {
      "tags": "very-long-tag-value"
    }
  }
}
~~~

**Expected:** no hits, because the value exceeds `ignore_above: 12`.

Read back:

~~~http
GET /products_mapping_demo/_doc/1
~~~

You will see `"very-long-tag-value"` still intact inside `_source.tags`. Elasticsearch skips it in the corresponding index structures rather than editing the source string.

### 9.6. Step 6 — Multi-Field With Different Searchability

Test:

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "title"],
  "query": {
    "exists": {
      "field": "title.exact"
    }
  }
}
~~~

**Expected:** documents `1`, `3`, `4`. For `2`, the title exceeds 20 characters so `title.exact` has no indexed value.

Next, run a `match` query on the main `title` field:

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "title"],
  "query": {
    "match": {
      "title": "máy xay cà phê"
    }
  }
}
~~~

Document `2` remains an eligible match for full-text search, because `ignore_above` was only set on `title.exact`. The default analyzer can affect Vietnamese tokenization, so use `_analyze` whenever you need to verify exact generated terms.

### 9.7. Step 7 — Sorting/Aggregating on a Field With Doc Values

`rating` in the mapping has `index: false` and `doc_values: true`.

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "rating"],
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "rating": {
        "order": "desc"
      }
    }
  ]
}
~~~

Expected descending rating order: `SKU-004`, `SKU-002`, `SKU-001`, `SKU-003`.

~~~http
GET /products_mapping_demo/_search
{
  "size": 0,
  "aggs": {
    "avg_rating": {
      "avg": {
        "field": "rating"
      }
    }
  }
}
~~~

The average is computed over `4.2, 4.6, 3.9, 4.8`, around `4.375`. Floating-point values may show closely equivalent numeric representations depending on client/engine.

To see a supported **doc-value-only query** on a numeric type, try:

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "rating"],
  "query": {
    "range": {
      "rating": {
        "gte": 4.5
      }
    }
  }
}
~~~

Expected: `SKU-002` and `SKU-004`. That the query works **does not mean** `index: false` is optimal for frequent range filters. Benchmark performance on large datasets against `index: true`.

### 9.8. Step 8 — Fetching Stored Fields Separately

~~~http
GET /products_mapping_demo/_search
{
  "_source": false,
  "stored_fields": ["internal_note", "sku"],
  "query": {
    "term": {
      "sku": "SKU-001"
    }
  }
}
~~~

Illustrative hit:

~~~json
{
  "_id": "1",
  "fields": {
    "internal_note": ["Đã kiểm tra thủ công"],
    "sku": ["SKU-001"]
  }
}
~~~

- `internal_note` has `store: true` despite `index: false`.
- `sku` is searchable due to `index: true` and fetchable as a stored field due to `store: true`.
- `fields` returns arrays in stored-field responses; applications must handle that structure properly.
- Do not infer that `internal_note` is searchable via `match` just because it was returned.

For comparison, fetch again using `_source` filtering:

~~~http
GET /products_mapping_demo/_search
{
  "_source": ["sku", "internal_note"],
  "query": {
    "term": {
      "sku": "SKU-001"
    }
  }
}
~~~

Now data comes from the `_source` section of the response, typically in scalar form matching the source JSON; that is a different retrieval path from `stored_fields`.

### 9.9. Step 9 — Inspect Mapping Instead of Guessing

~~~http
GET /products_mapping_demo/_mapping
~~~

Verify:

- `title.exact.ignore_above = 20`.
- `tags.ignore_above = 12`.
- `status.null_value = "__NULL__"`.
- `rating.index = false` and `rating.doc_values = true`.
- `internal_note.index = false` and `internal_note.store = true`.
- `sku.index = true`, `sku.doc_values = true`, `sku.store = true`.

Then compare `_search`, `_doc`, `stored_fields`, `exists`, and aggregation outputs. The same document offers different "views" depending on which structures are accessed.

## 10. Common Misconceptions and Configuration Mistakes

### 10.1. “If it's in `_source`, it's definitely searchable”

**False.** `_source` is the source representation, not a complete map of indexed terms. Fields may have `index: false`, long values may exceed `ignore_above`, or `null` creates no index entry without `null_value`—while the data still sits in source JSON.

**How to verify:** mapping → analyzer/type → `null_value`/`ignore_above` conditions → matching query.

### 10.2. “`index: false` removes all ways to read the field”

**False.** Data can still be read from `_source` or stored fields. Some types with `doc_values: true` also support sorting, aggregations, and certain queries. Understand performance characteristics and support per field type.

### 10.3. “`doc_values: true` enables full-text search”

**False.** `text` normally uses an inverted index built from analyzer terms. `doc_values` does not replace token positions, analyzers, relevance scoring, or full-text Query DSL.

### 10.4. “To return a field, `store: true` must be enabled”

**False.** By default, applications can return fields from `_source`. Stored fields are an extra structure for specific needs. Enabling `store: true` on every field inflates index size without guaranteeing faster reads.

### 10.5. “`null_value` rewrites JSON to the sentinel”

**False.** `null_value` replaces values for **indexing purposes**, while `_source` normally preserves the original `null`. Discrepancies easily arise between API-viewed payloads and aggregation metrics.

### 10.6. “`null_value` also handles missing fields”

**False.** Missing fields, `[]`, and explicit `null` are distinct cases. To separate them cleanly, the writer must define explicit schemas/states.

### 10.7. “`ignore_above` truncates the string and indexes the prefix”

**False.** For supported `keyword` fields, strings beyond the threshold are skipped from index/doc values. Never treat a shortened substring as a searchable term. `_source` still retains the long string if source is stored.

### 10.8. “Using a field in an aggregation guarantees bucket counts are complete”

**False.** If a keyword field has `ignore_above`, long values can be absent from aggregations despite remaining in `_source`. If the mapping uses `null_value`, the sentinel can appear as a bucket. Additionally, certain distributed aggregations carry accuracy trade-offs or limits.

### 10.9. “Disabling both `index` and `doc_values` still lets `exists` work as before”

**Do not assume so.** `exists` relies on recognizing indexed values; if a field lacks both structures, query behavior/availability will differ from defaults. When determining whether a value actually exists in source JSON, choose appropriate data modeling and field types.

### 10.10. “Parameters can be changed freely and old data updates automatically”

**False.** Changes affecting index/doc values/stored field structures or term processing **do not automatically transform already-indexed documents**. Many settings cannot be altered directly on existing fields or apply only to newly indexed documents. Plan new indices, reindexing, and alias cutovers whenever changes affect historical data.

## 11. Practical Mapping Design for Real Applications

### 11.1. From API Requirements to Per-Field Decisions

Suppose an e-commerce system needs:

- Keyword search across product names/descriptions.
- Filtering by SKU, category, and status.
- Sorting by price and creation date.
- Displaying internal notes to authorized staff.
- No searching or statistics on a long diagnostic payload.
- Distinguishing "undetermined" status from "missing field."
- Preventing index bloat from abnormal keyword strings.

A sensible mapping typically has:

| Field | Suggested Type | Search Index | Doc Values | Store | Notes |
|---|---|---|---|---|---|
| `title` | `text` | Yes | Not for `text` | As needed | Analyzer suited to Vietnamese |
| `title.raw` | `keyword` | Yes | Yes | Usually no | `ignore_above` per needs |
| `sku` | `keyword` | Yes | Yes if sort/agg needed | Optional | Uniqueness constraints enforced at business source |
| `price_vnd` | `long` | Yes if range-filtered | Yes | Unneeded | Integer currency unit, avoiding float error |
| `category` | `keyword` | Yes | Yes | Unneeded | Used for filtering/aggregation |
| `status` | `keyword` | Yes | Yes | Unneeded | Sentinel `null_value` only if truly required |
| `internal_note` | `text` | No if display-only | No | Optional | Enforce permissions in API |
| `debug_payload` | Can keep outside index | No if unqueried | No | Unneeded | Consider storing elsewhere |

Do not copy this table blindly as a "best practice for every system." Data requirements, reconciliation needs, and real string lengths will change the choices.

### 11.2. Avoiding Optimizing One Field in Ways That Break Operations

Space-saving mapping parameters can hamper incident investigation:

- Disabling `index` leaves support tools unable to filter by that field.
- Disabling `doc_values` breaks aggregation dashboards.
- Setting `ignore_above` too small drops tags/categories from buckets.
- Using a sentinel that collides with business values corrupts counts or mixes null with real values.
- Relying solely on stored fields while dropping original source recovery complicates reindexing/migrations.

Before applying, document **which queries must continue working**, what the source of truth is, rollback capability, and how the new index is reconciled.

### 11.3. Mapping Changes and Reindexing

A basic plan:

1. Assess the current mapping, document count, and real query set.
2. Create `products_v2` with the updated mapping (e.g., new `ignore_above` or storage layout).
3. Re-read source documents, reindex/backfill from system of record or a suitable source index; handle concurrent changes occurring during copy.
4. Verify document counts, `term`/`exists`/`range` queries, sorting, aggregations, and fetches on both versions.
5. Test edge cases: `null`, missing fields, `[]`, long strings, Vietnamese diacritics, malformed inputs.
6. Switch read/write aliases through a controlled workflow with a rollback plan.
7. Delete the old index only after meeting recovery/reconciliation criteria.

**Note:** the standard `_reindex` API fetches document sources and indexes them using the destination mapping. If source lacks a field, or sentinel/`ignore_above` handling differs in the new index, the indexed term set will change. Thus, identical source JSON can yield different query results after reindexing—which may be the goal of the mapping change, yet must be verified.

### 11.4. Performance and Cost Must Be Measured

Evaluate configurations by measuring:

- Footprint of index, doc values, and stored fields under a representative workload.
- Write/indexing throughput, refresh, and merge cost under load.
- p95/p99 latency of critical queries, especially doc-value-only queries.
- Accuracy of sorting/aggregations and rate of values ignored due to `ignore_above`.
- Counts of documents with explicit null, missing fields, sentinels, and anomalous values.
- Snapshot/restore costs and reindexability.

A field that saves disk space can consume more query CPU/I/O; conversely, storing doc values on unused fields wastes resources. There is no optimal configuration without knowing the workload.

### 11.5. Security and Sensitive Data

If a field holds sensitive data, setting `index: false` only reduces certain query vectors. The field can still reside in `_source`, `stored_fields`, snapshots, or data replicas. Apply data-minimization policies, field/document-level access control where appropriate, and secure client/replication paths. Never use `store: false` or `ignore_above` as a security redaction tool.

## 12. Self-Check Exercises

### Exercise 1 — Distinguishing Querying and Fetching

Mapping:

~~~json
{
  "properties": {
    "memo": {
      "type": "text",
      "index": false,
      "store": true
    },
    "priority": {
      "type": "integer",
      "index": true,
      "doc_values": false
    }
  }
}
~~~

Answer:

1. Can `memo` be retrieved with `stored_fields`?
2. Should you expect `match` on `memo` to behave like an indexed `text` field?
3. Can `priority` be used in numeric filter queries?
4. Do sorting/aggregations on `priority` still work as when `doc_values: true`?

**Suggested answers:** (1) Yes; (2) No; (3) Yes, queryable via `index: true`; (4) Cannot rely on default sorting/aggregations via doc values, as they are disabled.

### Exercise 2 — Null or Missing?

Mapping:

~~~json
{
  "status": {
    "type": "keyword",
    "null_value": "__NULL__"
  }
}
~~~

Data:

~~~text
A: { "status": null }
B: { "status": "open" }
C: {}
D: { "status": [] }
~~~

Question: What does `term(status, "__NULL__")` match? What does `exists(status)` match?

**Answer:** `term` matches A; `exists` matches A and B. C lacks the field and D has an empty array, so neither produces an indexed value.

### Exercise 3 — Long Strings and Multi-Fields

Mapping:

~~~json
{
  "title": {
    "type": "text",
    "fields": {
      "raw": {
        "type": "keyword",
        "ignore_above": 10
      }
    }
  }
}
~~~

Document:

~~~json
{
  "title": "Elasticsearch nâng cao"
}
~~~

Question: Why can `match` on `title` still find the document while `term` on `title.raw` with the full string does not?

**Answer:** `title` generates tokens for full-text; `title.raw` is a keyword subfield with a 10-character limit, so the full string exceeding that limit is skipped when indexing the subfield.

### Exercise 4 — Choosing Storage for Metrics

An application uses `latency_ms` to sort a dashboard, compute percentiles, and occasionally run range filters. Propose a mapping and state the trade-offs of `index:false, doc_values:true` versus enabling both.

**Hint:** `long` or suitable numeric type; `doc_values: true` is crucial for sorting/aggregations; `index: true` is worth considering for frequent low-latency range filtering. Benchmark both at realistic scale.

### Exercise 5 — Explaining Unexpected `exists` Results

A `keyword` field `tag` has `ignore_above: 8`. The document is:

~~~json
{
  "tag": "long-value-of-tag"
}
~~~

`_source` contains `tag` yet `exists(tag)` does not match. Is this a data-loss bug?

**Answer:** Not necessarily. The value may remain intact in `_source` while being skipped at indexing due to exceeding the threshold. Check the mapping, `_source`, and queries before concluding data was lost.

## 13. Key Takeaways

- `index` governs search structures; `index: false` does not delete source data, and some fields remain queryable via doc values with performance trade-offs.
- `doc_values` primarily serves columnar access for sorting, aggregations, and scripts; `text` does not have doc values like `keyword`.
- `store: true` allows fetching individual fields via `stored_fields`; it is not required for values to appear in `_source`.
- `null_value` converts explicit `null` into a sentinel **at the index layer**, without altering `_source` or automatically handling missing fields or empty arrays.
- `ignore_above` skips overly long strings during indexing **without truncating the source string**. With multi-fields, a keyword subfield may lack a value even while the text field remains searchable.
- These parameters form the **query and storage contract** of a field; changing them requires re-evaluating indexed data, reindexing, and regression testing.

To understand why a document "has data yet cannot be found," inspect **field type → mapping parameters → analyzer → `_source` data → Query DSL**, instead of looking only at the initial JSON.

## Official References

- [Elasticsearch — `index` mapping parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-index)
- [Elasticsearch — `doc_values`](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values)
- [Elasticsearch — `store` mapping parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-store)
- [Elasticsearch — `null_value` mapping parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/null-value)
- [Elasticsearch — `ignore_above` mapping parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/ignore-above)
- [Elasticsearch — Retrieve selected fields from a search](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrieve-selected-fields)
