# _source filtering, fields, docvalue_fields, and stored_fields in Elasticsearch

A product search API might need to return the name, SKU, and price to display in a list. It does not need to send the full long description, internal notes, sync history, or raw payload for every result. Elasticsearch offers several ways to retrieve data during the result-returning stage: filtering `_source` content, using the Fields API, reading doc values directly, or requesting stored fields configured at index time.

These four mechanisms have closely related purposes but are not interchangeable:

- **_source filtering** selects which parts of the original JSON are sent back.
- **fields** returns values according to the mapping, favoring a representation suited to the field type and reading from doc values or `_source`.
- **docvalue_fields** requests values from the doc values structure of supported fields.
- **stored_fields** reads fields explicitly marked `store: true` when creating the mapping.

This lesson belongs to the **Search Results and Pagination** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, and document analysis—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search—alongside practical shard administration, query optimization, security, backup, and Java/Spring Data Elasticsearch integration. The content focuses on choosing the right field retrieval mechanism, understanding response structure, and controlling fetch phase cost.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish raw `_source` data from field values returned in `fields`.
2. Use `_source` `includes`/`excludes` to reduce the payload of each hit.
3. Explain how the Fields API reads data according to the mapping and why returned values are usually arrays.
4. Use `docvalue_fields` for fields that have doc values, including date formatting.
5. Use `stored_fields` properly with fields declared with `store: true`.
6. Understand why `stored_fields` cannot automatically read every field and is not the same as `_source` filtering.
7. Choose a mechanism based on requirements for original data, data types, performance, and storage.
8. Recognize the impact of disabled `_source`, multi-valued fields, nested data, and response filtering.
9. Verify results using the REST API, mappings, profiling, and benchmarks on representative data.

## 2. Query phase and fetch phase

A search request can be viewed in two logical phases:

1. **Query phase:** Elasticsearch evaluates the query on shards, identifies matching documents, and computes rankings/scores.
2. **Fetch phase:** Elasticsearch retrieves the data needed for the selected hits, including `_source` and/or requested fields.

The options in this lesson primarily change **the data returned during the fetch phase**. They do not match additional documents, alter filters, change `_score`, or replace Query DSL.

```mermaid
flowchart TD
    A["Search request"] --> B["Query phase"]
    B --> C["Shards find matching documents and compute scores"]
    C --> D["Coordinator selects hits to return"]
    D --> E["Fetch phase"]
    E --> F["_source filtering"]
    E --> G["fields / docvalue_fields"]
    E --> H["stored_fields"]
    F --> I["Search response"]
    G --> I
    H --> I
```

For example, if a query returns 20 products, `size: 20` determines the maximum number of hits retrieved. `_source`, `fields`, `docvalue_fields`, and `stored_fields` determine which field contents are attached to each of those hits.

## 3. Comparing the four mechanisms

| Mechanism | Data source | Requires special mapping configuration? | Use when |
|---|---|---|---|
| `_source` filtering | Original JSON stored in `_source` | No, if `_source` is enabled | You need to preserve original structure and values while sending only a subset |
| `fields` | Per mapping; uses doc values when appropriate, may read from `_source` | Usually no; depends on field type and `_source` | You want fields retrieved consistently by data type/mapping |
| `docvalue_fields` | Doc values of the field | Field must support and have doc values | You need efficient columnar value retrieval for eligible fields |
| `stored_fields` | Lucene stored fields | Yes, declare `store: true` before indexing | You have a specific need to store a field separately for retrieval |

### 3.1. There is no single best choice for every field

- If you need the original JSON, object structure, and arrays as in `_source`, use `_source`.
- If you need field values interpreted by Elasticsearch according to the mapping, look at the Fields API.
- If you need scalar values from doc values, consider `docvalue_fields`.
- If you have deliberately stored specific fields separately with `store: true`, you can read them via `stored_fields`.

Multiple mechanisms can be combined in a single request. When doing so, understand where each part of the response comes from to avoid confusing raw values with normalized or formatted values.

## 4. Preparing the practice index

We create the `product_response_demo` index to demonstrate the four retrieval methods. Commands use Kibana Dev Tools or the Elasticsearch Console on a dev/test cluster.

### 4.1. Mapping

```http
PUT /product_response_demo
{
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "description": {
        "type": "text"
      },
      "price_vnd": {
        "type": "long"
      },
      "status": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      },
      "legacy_code": {
        "type": "keyword",
        "store": true
      },
      "internal_notes": {
        "type": "text"
      },
      "attributes": {
        "properties": {
          "color": { "type": "keyword" },
          "weight_gram": { "type": "integer" }
        }
      },
      "tags": {
        "type": "keyword"
      }
    }
  }
}
```

In the mapping:

- `sku`, `status`, `legacy_code`, and `tags` are keyword fields.
- `title`, `description`, and `internal_notes` are text fields.
- `price_vnd` and `weight_gram` are numeric fields.
- `created_at` is a date field.
- `legacy_code` is declared `store: true`; the other fields use the default `store: false`.
- `attributes` is a regular object, not nested.

Doc values are enabled by default for many field types such as keyword, numeric, and date. Standard text fields do not have doc values; do not enable fielddata just to use `docvalue_fields` on text because fielddata can consume significant heap.

### 4.2. Indexing sample documents

```http
PUT /product_response_demo/_doc/p-1001
{
  "sku": "HP-1001",
  "title": "Wireless Noise Cancelling Headphones",
  "description": "Over-ear headphones with long battery life and a comfortable fit.",
  "price_vnd": 2590000,
  "status": "active",
  "created_at": "2026-11-28T08:30:00Z",
  "legacy_code": "LEGACY-A1001",
  "internal_notes": "Supplier cost and internal sourcing details.",
  "attributes": {
    "color": "black",
    "weight_gram": 245
  },
  "tags": ["wireless", "bluetooth", "noise-cancelling"]
}

PUT /product_response_demo/_doc/p-1002
{
  "sku": "HP-1002",
  "title": "Wireless Earbuds",
  "description": "Compact earbuds with a charging case.",
  "price_vnd": 1290000,
  "status": "active",
  "created_at": "2026-11-29T10:15:00Z",
  "legacy_code": "LEGACY-A1002",
  "internal_notes": "Limited launch allocation.",
  "attributes": {
    "color": "white",
    "weight_gram": 52
  },
  "tags": ["wireless", "portable"]
}

POST /product_response_demo/_refresh
```

In the examples, `internal_notes` is dummy data to illustrate omitting internal fields from client responses. In a real application, do not treat request-level `_source` filtering as an authorization mechanism; security will be revisited at the end of the lesson.

## 5. _source filtering: selecting parts of the original JSON

Each hit usually returns `_source` containing the original document stored during indexing. If unspecified, Elasticsearch generally returns the entire `_source` of each hit when `_source` is enabled on the index.

### 5.1. Retrieving only necessary fields

For example, a list API only needs SKU, title, and price:

```http
GET /product_response_demo/_search
{
  "size": 10,
  "_source": [
    "sku",
    "title",
    "price_vnd"
  ],
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ]
    }
  }
}
```

A hit looks like:

```json
{
  "_index": "product_response_demo",
  "_id": "p-1001",
  "_score": 0.0,
  "_source": {
    "sku": "HP-1001",
    "title": "Wireless Noise Cancelling Headphones",
    "price_vnd": 2590000
  }
}
```

Other fields remain stored in the index and `_source`; they are simply omitted from the response of this request.

### 5.2. Using includes and excludes

When clearer rules are needed, use an object:

```http
GET /product_response_demo/_search
{
  "_source": {
    "includes": [
      "sku",
      "title",
      "price_vnd",
      "attributes.*"
    ],
    "excludes": [
      "attributes.weight_gram"
    ]
  },
  "query": {
    "match": {
      "title": "wireless"
    }
  }
}
```

- `includes` selects fields or paths allowed to appear in the returned `_source`.
- `excludes` removes paths you do not want to send.
- Wildcard paths can be used in supported patterns.
- For nested objects, use paths like `attributes.color`.

If an object is included by its parent name, the entire object portion may be returned. If only one child field is needed, specify the exact path.

### 5.3. Only excluding fields from the payload

```http
GET /product_response_demo/_search
{
  "_source": {
    "excludes": [
      "internal_notes"
    ]
  },
  "query": {
    "match_all": {}
  }
}
```

This is a way to reduce payload size for a specific request. It **does not delete fields from the index**, does not change the mapping, does not remove data from `_source` stored on disk, and does not prevent callers with other permissions from querying that field.

### 5.4. Disabling _source in the response

```http
GET /product_response_demo/_search
{
  "_source": false,
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ]
    }
  }
}
```

With `_source: false`, hits do not contain the `_source` section. The query can still return `_id`, `_index`, `_score`, and other fields if requested.

Note: `_source: false` in a search request only disables returning `_source` in the response. It is not the same as the mapping setting `_source.enabled: false` when creating an index.

### 5.5. _source filtering is not reading individual columns separately

`_source` is usually stored as a compressed JSON structure. To filter a few paths, Elasticsearch still needs to load and process `_source` content before constructing the subset JSON to return. Therefore:

- Filtering reduces response size and network transfer volume.
- It does not necessarily reduce the amount of data read/decompressed from `_source` proportionally.
- If you only need a few scalar values that have doc values, `docvalue_fields` may be more suitable.
- If you need the original JSON or object/array structures, `_source` filtering remains the natural choice.

## 6. Fields API: retrieving values according to the mapping

The `fields` parameter lets you ask Elasticsearch to return field values according to the mapping. Elasticsearch uses the appropriate retrieval method for the field; it can generally use doc values when available, or read values from `_source` for fields without doc values.

### 6.1. Example of retrieving fields

```http
GET /product_response_demo/_search
{
  "size": 10,
  "_source": false,
  "fields": [
    "sku",
    "price_vnd",
    "status",
    "attributes.color",
    {
      "field": "created_at",
      "format": "strict_date_time"
    }
  ],
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ]
    }
  }
}
```

The response hit may contain:

```json
{
  "_index": "product_response_demo",
  "_id": "p-1001",
  "_score": 0.0,
  "fields": {
    "sku": ["HP-1001"],
    "price_vnd": [2590000],
    "status": ["active"],
    "attributes.color": ["black"],
    "created_at": ["2026-11-28T08:30:00.000Z"]
  }
}
```

### 6.2. Why does fields return arrays?

The Fields API represents values as arrays to consistently handle both single-valued and multi-valued fields. Thus, even if `sku` only has a single value, the response can still be:

```json
"fields": {
  "sku": ["HP-1001"]
}
```

Clients should handle empty arrays, single-element arrays, or multi-element arrays. Do not assume every field has exactly one value.

### 6.3. Fields API is not synonymous with _source filtering

There are several important differences:

- `_source` returns the original JSON structure.
- `fields` returns values according to the mapping and field formatting.
- `fields` generally represents every value as an array.
- `fields` can use doc values when supported by the field, but for fields without doc values like `text`, Elasticsearch may need to read `_source`.
- For dates, you can specify `format` to choose the returned string format.

If you need to compare the indexed payload exactly with the original JSON, use `_source`. If you need field values interpreted by the mapping, `fields` can be clearer and more consistent.

If the mapping disables `_source` and a field lacks doc values, the Fields API cannot reconstruct text values from original JSON that is no longer stored. Check each field's retrievability before disabling `_source` at the mapping level.

### 6.4. Wildcards and nested fields

You can request a group of fields using supported patterns, for example:

```http
GET /product_response_demo/_search
{
  "_source": false,
  "fields": [
    "attributes.*",
    "sku",
    "price_vnd"
  ],
  "query": {
    "match_all": {}
  }
}
```

Wildcards can be convenient when the schema is stable, but they can also return additional fields after a mapping is expanded. For public APIs, use an explicit field allowlist to avoid accidentally sending unexpected data.

## 7. docvalue_fields: reading doc values directly

Doc values are a columnar data structure built at index time for many field types. They support operations such as sorting, aggregations, and per-document field value access. `docvalue_fields` asks Elasticsearch to fetch values from this structure in the fetch response.

### 7.1. Example retrieving keywords, numbers, and dates

```http
GET /product_response_demo/_search
{
  "size": 10,
  "_source": false,
  "docvalue_fields": [
    "sku",
    "status",
    "price_vnd",
    {
      "field": "created_at",
      "format": "epoch_millis"
    },
    "tags"
  ],
  "query": {
    "match_all": {}
  }
}
```

The response includes `fields` containing values read from doc values:

```json
{
  "_index": "product_response_demo",
  "_id": "p-1001",
  "_score": 1.0,
  "fields": {
    "sku": ["HP-1001"],
    "status": ["active"],
    "price_vnd": [2590000],
    "created_at": [1795854600000],
    "tags": ["bluetooth", "noise-cancelling", "wireless"]
  }
}
```

The epoch milliseconds value above illustrates per-request date formatting. Verify timestamps against real data and the timezone defined in the application.

### 7.2. Which fields are suitable?

Fields generally suitable for doc values:

- Keyword and numeric types.
- Date.
- Boolean and several other field types that support doc values per the mapping.

Standard `text` fields do not have doc values. If you need to retrieve a long passage from a text field, use `_source` or the Fields API (which can read from `_source`) instead of trying to use `docvalue_fields`.

Do not enable fielddata on `text` just to read via doc values. Fielddata can consume large amounts of heap and is usually not the right solution for returning text.

### 7.3. Date formatting

Dates are stored internally as numeric values. `format` lets you request an appropriate representation:

```http
GET /product_response_demo/_search
{
  "_source": false,
  "docvalue_fields": [
    {
      "field": "created_at",
      "format": "strict_date_time"
    },
    {
      "field": "created_at",
      "format": "epoch_millis"
    }
  ],
  "query": {
    "match_all": {}
  }
}
```

One request can ask for the same field in multiple formats if the application has a clear reason. Standardize timezone and data types at the API layer; avoid letting each client guess time units.

### 7.4. Order of multi-valued fields

Doc values are optimized for retrieval and operations by data type, not for preserving every presentation detail of the original JSON. For multi-valued fields, the returned order may differ from the original array order in `_source` depending on the field type and how doc values are stored. If element order carries business meaning (such as steps in a workflow), read from `_source` or design data with explicit ordering.

## 8. stored_fields: reading only fields marked store: true

By default, fields in a mapping are not stored separately as Lucene stored fields. To retrieve via `stored_fields`, you must declare `store: true` **before indexing documents**.

In the lab mapping, `legacy_code` was declared:

```json
"legacy_code": {
  "type": "keyword",
  "store": true
}
```

### 8.1. Requesting a stored field

```http
GET /product_response_demo/_search
{
  "_source": false,
  "stored_fields": [
    "legacy_code"
  ],
  "query": {
    "bool": {
      "filter": [
        { "term": { "sku": "HP-1001" } }
      ]
    }
  }
}
```

The response may contain:

```json
{
  "_index": "product_response_demo",
  "_id": "p-1001",
  "_score": 0.0,
  "fields": {
    "legacy_code": ["LEGACY-A1001"]
  }
}
```

### 8.2. What if a field does not have store: true?

For example, requesting:

```http
GET /product_response_demo/_search
{
  "_source": false,
  "stored_fields": [
    "title",
    "description",
    "legacy_code"
  ],
  "query": {
    "term": {
      "sku": "HP-1001"
    }
  }
}
```

`legacy_code` can be returned because it was declared `store: true`. `title` and `description` are not stored separately in the lab mapping, so there are no stored values to return. Elasticsearch does not automatically fall back to reading `_source` for `stored_fields`.

### 8.3. Why not enable store: true for every field?

Storing additional fields can increase disk usage and write cost. `_source` already stores the original document; storing a field separately can create an extra copy of the data. Enable `store: true` only when there is a specific retrieval requirement and you have measured the benefit.

`stored_fields` is typically useful in selective cases, such as a few fields that need to be read independently without loading the entire `_source`. However, do not assume it is always faster than doc values or source filtering; effectiveness depends on mapping, field count, hit count, cache, and workload.

## 9. Combining multiple mechanisms in one request

One request can request `_source`, `fields`, `docvalue_fields`, and `stored_fields` simultaneously. Example:

```http
GET /product_response_demo/_search
{
  "size": 10,
  "_source": {
    "includes": [
      "sku",
      "title",
      "attributes.color"
    ],
    "excludes": [
      "internal_notes"
    ]
  },
  "fields": [
    "status",
    "attributes.weight_gram"
  ],
  "docvalue_fields": [
    "price_vnd",
    {
      "field": "created_at",
      "format": "epoch_millis"
    }
  ],
  "stored_fields": [
    "legacy_code"
  ],
  "query": {
    "term": {
      "status": "active"
    }
  }
}
```

The response can include both the filtered `_source` and a `fields` object containing values requested through the Fields API, doc values, and stored fields. Do not assume fields across different mechanisms are merged into a single JSON object like `_source`.

### 9.1. Disabling _source while still returning fields

If the API only needs a few field values:

```http
GET /product_response_demo/_search
{
  "_source": false,
  "fields": [
    "sku",
    "status"
  ],
  "docvalue_fields": [
    "price_vnd",
    {
      "field": "created_at",
      "format": "strict_date_time"
    }
  ],
  "stored_fields": [
    "legacy_code"
  ],
  "query": {
    "term": {
      "status": "active"
    }
  }
}
```

This is one way to create a compact response without sending `_source` JSON. However, each mechanism still requires the field to have the corresponding retrievability; disabling `_source` does not turn an unstored field into a stored field.

## 10. Request-level _source vs. mapping-level _source

The two configurations have different effects:

| Configuration | Impact |
|---|---|
| Request `_source: false` | Only omits `_source` from that request's response |
| Request `_source.includes/excludes` | Only filters the returned `_source` |
| Mapping `_source.enabled: false` | Does not store `_source` for documents in the index |

If `_source` is disabled in the mapping, you cannot use source filtering to read the original JSON because the original JSON is not stored via the normal `_source` mechanism. The Fields API can still read fields with suitable doc values; `stored_fields` can read individual fields declared `store: true`. Neither mechanism can arbitrarily reconstruct the entire original structure.

Disabling `_source` significantly affects operational capabilities such as updates, reindexing, debugging, and migrations. Do not disable it simply because one endpoint does not want to return many fields; request-level `_source: false` achieves the response goal while keeping `_source` in the index.

## 11. Objects, nested objects, and multi-valued arrays

### 11.1. Regular objects

With an object mapping:

```json
{
  "attributes": {
    "color": "black",
    "weight_gram": 245
  }
}
```

Source filtering can preserve object structure:

```http
GET /product_response_demo/_search
{
  "_source": [
    "sku",
    "attributes.color"
  ],
  "query": {
    "match_all": {}
  }
}
```

The Fields API can request the `attributes.color` path:

```http
GET /product_response_demo/_search
{
  "_source": false,
  "fields": [
    "attributes.color",
    "attributes.weight_gram"
  ],
  "query": {
    "match_all": {}
  }
}
```

### 11.2. Nested objects

With a `nested` mapping, Elasticsearch stores nested objects as hidden Lucene documents associated with the parent document. When retrieving nested fields, the response and retrieval method depend on the nested path and the API used. Do not assume nested objects are always returned like regular objects.

If you need to return the original nested structure to the client, `_source` is usually easiest to interpret. If you need mapped field values, check the supported syntax for `fields`/`docvalue_fields` in your running Elasticsearch version and test against a real nested mapping.

### 11.3. Arrays with meaningful order

`_source` preserves the original JSON structure, including array element order. Values from doc values are optimized for search/aggregation/sorting and should not be used when the application must preserve array presentation order. For lists with business-significant ordering, return from `_source` or store an explicit order field.

## 12. Performance: reducing payload and reducing read work are two different things

No single option is always the fastest. Distinguish the costs:

| Mechanism | Costs to consider |
|---|---|
| Full `_source` | May need to load/decompress large JSON content; large response payload |
| `_source` filtering | Smaller payload, but may still need to read/decompress and process `_source` |
| `fields` | Mapping-aware; uses doc values when suitable, may need `_source` for other fields |
| `docvalue_fields` | Good retrieval for fields supporting doc values; unsuitable for original text or arbitrary JSON structures |
| `stored_fields` | Reads separately stored fields; increases storage/indexing cost when `store` is configured |

### 12.1. Practical optimization techniques

- Return only the fields needed for the current screen.
- Do not return long descriptions or blob content in result list pages if the client does not need them.
- For scalar keyword/number/date fields, benchmark `fields` and `docvalue_fields`.
- Use `stored_fields` only when there is a clear mapping design reason.
- Use `_source: false` for endpoints that only need metadata/field values.
- Limit `size`, because fetch cost grows with hit count and data volume per hit.
- Measure response payload, fetch latency, CPU, heap, disk I/O, and indexing/storage overhead.

### 12.2. Measuring on representative workloads

Compare requests with the same query, `size`, shards, and document set:

1. Return full `_source`.
2. Filter `_source` down to three fields.
3. Use `fields` for keyword/numeric/date.
4. Use `docvalue_fields` for supported fields.
5. Use `stored_fields` for stored fields.

Measure multiple times after warm-up and record P50/P95/P99. If a request returns fewer bytes but fetch CPU does not drop proportionally, that is not necessarily a bug: source filtering may still have to process the original JSON.

### 12.3. Profile API

The Profile API can help analyze query/fetch execution in diagnostic environments:

```http
GET /product_response_demo/_search
{
  "profile": true,
  "_source": false,
  "docvalue_fields": [
    "sku",
    "price_vnd"
  ],
  "query": {
    "match_all": {}
  }
}
```

Profiling adds overhead and does not fully represent normal latency. Use it to understand execution components, then benchmark requests without `profile` enabled.

## 13. filter_path is not source filtering

Elasticsearch supports the URL parameter `filter_path` to filter **paths in the JSON response**:

```http
GET /product_response_demo/_search?filter_path=hits.hits._id,hits.hits.fields
{
  "_source": false,
  "fields": ["sku", "status"],
  "query": {
    "match_all": {}
  }
}
```

Differences:

- `_source` filtering controls which part of the JSON document is returned in `_source`.
- `fields`/`docvalue_fields`/`stored_fields` request field data from the index.
- `filter_path` filters the JSON structure of the entire response after Elasticsearch builds it.

`filter_path` does not replace source filtering and is not a field security mechanism. It can strip metadata such as `took`, `_shards`, or `hits.total` from the response if the pattern does not retain them.

## 14. Security: response filtering is not field access control

A client sending `_source.excludes: ["internal_notes"]` is only asking the server not to return that field in that request. The client can send another request omitting `excludes` if API permissions allow.

For sensitive data:

- Apply document-level security and field-level security where features/licenses apply.
- Use roles/API keys with least privilege.
- Build queries and field lists server-side according to the user's permissions.
- Do not treat `_source` filtering, `fields`, or `filter_path` as authorization.
- Avoid storing sensitive data in request/response logs or traces.

If a field must not be exposed to a group of users, block it using security policies in Elasticsearch or a trusted application layer; do not rely on the UI hiding the field.

## 15. Choosing a mechanism by scenario

| Requirement | Starting choice | Reason |
|---|---|---|
| Return JSON closely matching the indexed document | `_source` | Preserves original structure and values |
| List page needing only a few document paths | `_source` includes | Easy to configure, small payload |
| Retrieve values per mapping, wanting explicit date format | `fields` | Mapping-aware, normalized per-field response |
| Retrieve scalar keyword/number/date without source | `docvalue_fields` | Reads doc values directly |
| Read a field stored separately with `store: true` | `stored_fields` | Retrieves the exact stored value |
| Avoid returning document JSON | `_source: false` combined with appropriate fields | Eliminates source in response |
| Preserve order of arrays/objects | `_source` | Preserves original JSON structure |
| Protect sensitive fields | Field-level/document-level security | Response filtering is not access control |

## 16. Common mistakes

**Mistake 1 — Thinking `_source` filtering only reads a few columns.** Elasticsearch may still need to load and process `_source`; the clearest benefit is payload reduction.

**Mistake 2 — Thinking `fields` always reads from doc values.** The Fields API can use `_source` for fields without doc values, such as text fields.

**Mistake 3 — Using `docvalue_fields` for standard text fields.** Text has no doc values by default; use `_source` or the Fields API.

**Mistake 4 — Calling `stored_fields` on fields without `store: true`.** There is no stored value to return; Elasticsearch does not fall back to `_source`.

**Mistake 5 — Enabling `store: true` for all fields.** It can increase storage and indexing costs with no practical benefit.

**Mistake 6 — Assuming the Fields API returns scalars.** Values in `fields` are usually represented as arrays, even for single-valued fields.

**Mistake 7 — Assuming doc values preserve array order.** Data is optimized by field type; if order matters, read from `_source`.

**Mistake 8 — Confusing request `_source: false` with mapping `_source.enabled: false`.** One only hides source in the response; the other affects whether source is stored in the index.

**Mistake 9 — Thinking source filtering is security.** Authorized callers can still omit `includes`/`excludes`; use security controls.

**Mistake 10 — Confusing `filter_path` with source filtering.** It filters the JSON response, not which fields are retrieved from documents.

**Mistake 11 — Disabling `_source` just to shrink responses.** Use request-level `_source: false` if the goal is only to omit source; disabling it in the mapping impacts reindexing/updates/debugging.

**Mistake 12 — Comparing performance by response size alone.** Measure fetch latency, CPU, I/O, index storage, and throughput.

## 17. Java and Spring Data Elasticsearch integration

At the Java layer, the Search API Client provides options corresponding to source configuration, fields, docvalue fields, and stored fields in the search request. When building requests, verify method names against the version of the Java API Client in use; the REST requests above serve as the direct reference for semantics.

Illustrative example with Elasticsearch Java API Client 8.x:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch._types.FieldAndFormat;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;

public class ProductSearchReader {
    private final ElasticsearchClient client;

    public ProductSearchReader(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<ProductDocument> findActiveProducts()
            throws IOException {
        return client.search(s -> s
                .index("product_response_demo")
                .size(20)
                .source(src -> src.filter(f -> f
                        .includes("sku", "title", "price_vnd")
                        .excludes("internal_notes")))
                .fields(FieldAndFormat.of(f -> f.field("status")))
                .docvalueFields(FieldAndFormat.of(f -> f
                        .field("created_at")
                        .format("epoch_millis")))
                .storedFields("legacy_code")
                .query(q -> q.term(t -> t
                        .field("status")
                        .value(FieldValue.of("active")))),
                ProductDocument.class);
    }
}
```

`ProductDocument` is an application-defined DTO for the `_source` portion. Values returned in `fields` still need to be read from hit fields rather than assuming they automatically populate properties on the `_source` DTO. Builders may vary slightly between client versions; keep the REST request as the benchmark to verify actual behavior.

A service should usually define response profiles per use case:

| Use case | Requested data |
|---|---|
| Product card | `sku`, `title`, `price_vnd`, `status` |
| Product detail | `_source` containing public information needed for display |
| Report export | Numeric/date/keyword fields via `fields` or `docvalue_fields` |
| Admin migration | Full `_source` or selected fields for reconciliation |
| Internal audit | Authorized fields only, potentially using stored fields when mapping is explicitly designed |

With Spring Data Elasticsearch, you can use native queries or corresponding search APIs to set source filters and field retrieval options. Do not rely on a default repository method if an endpoint needs granular control over the response payload. Test the actual JSON response because DTO types and `fields` mapping can differ from `_source`.

### 17.1. Designing DTOs separate from _source

You do not have to map every hit response directly into the storage entity. You can create separate DTOs for:

- Result lists containing only public fields.
- Product details with required nested/object structures.
- Reports with date/number values formatted per API contracts.

Separating DTOs keeps the API from accidentally coupling to the entire internal index schema and avoids sending unnecessary fields.

## 18. Practice exercises

### Exercise 1 — Filtering _source

Run a search returning full `_source`, then include only `sku`, `title`, and `price_vnd`. Compare JSON structure and response size.

**Expected result:** understand that source filtering changes the payload without deleting data from the index.

### Exercise 2 — Includes and excludes

Request `attributes.*` while excluding `attributes.weight_gram`. Verify the returned object contains only the expected fields.

**Expected result:** know how to use object paths and controlled wildcards.

### Exercise 3 — Fields API

Disable `_source`, request `sku`, `price_vnd`, `created_at`, and `attributes.color`. Observe the `fields` structure and value types.

**Expected result:** understand that the Fields API returns values per mapping and usually uses arrays.

### Exercise 4 — Doc values

Request `sku`, `price_vnd`, and `created_at` using `docvalue_fields`; test two date formats. Then try the text field `title` and explain why it is unsuitable.

**Expected result:** distinguish fields supporting doc values from text fields.

### Exercise 5 — Stored fields

Request `legacy_code`, then request `title` via `stored_fields`. Check the mapping and explain why only `legacy_code` is returned.

**Expected result:** understand the `store: true` requirement at index time.

### Exercise 6 — Combining all four mechanisms

In a single search request, use `_source` filtering, `fields`, `docvalue_fields`, and `stored_fields`. Identify which mechanism produced each part of the response.

**Expected result:** read responses without confusing original values with mapped values.

### Exercise 7 — Measuring performance

Using the same query and size, compare full `_source`, source filtering, `fields`, and `docvalue_fields`. Record response bytes, p50/p95 latency, and related resource metrics.

**Expected result:** choose field retrieval methods based on workload rather than assumptions.

### Exercise 8 — Protecting data

Design an endpoint that only returns public fields and describe how to prevent clients from requesting `internal_notes` on their own.

**Expected result:** distinguish response shaping from field-level authorization.

## 19. Self-check questions

1. What type of data does `_source` store and return?
2. Does source filtering change data in the index or only the response?
3. Why might source filtering still require reading/decompressing `_source`?
4. How does the Fields API differ from `_source`?
5. Why does `fields` usually return arrays even for single-valued fields?
6. When can the Fields API read values from `_source`?
7. What orientation of data structure are doc values?
8. Which field types are typically suitable for `docvalue_fields`?
9. Why cannot standard text fields use `docvalue_fields`?
10. When must `store: true` be declared?
11. Does `stored_fields` automatically fall back to `_source`?
12. Why should you not enable `store` for every field?
13. How does request `_source: false` differ from mapping `_source.enabled: false`?
14. Why does disabling `_source` in the mapping affect reindexing/updates?
15. When should you keep data from `_source` to preserve array order?
16. How does `filter_path` differ from `_source` filtering?
17. Is source filtering a field security mechanism?
18. Can `fields`, `docvalue_fields`, and `stored_fields` be combined in the same request?
19. Which metrics should be measured when comparing fetch strategies?
20. Why should search result DTOs be separated from the full `_source` entity?

## 20. Key takeaways

Start from the data the API actually needs. Use **_source filtering** when you need part of the original JSON; use **fields** when you want mapping-based values; use **docvalue_fields** for fields with doc values that need direct retrieval; and use **stored_fields** when the mapping deliberately stores specific fields separately via `store: true`.

The mechanisms can be combined, but they do not share the same data source or cost. Request-level `_source: false` only hides source from the response; mapping-level disabling of `_source` affects long-term operability. Response filtering is also not authorization. When integrating with Java/Spring Data Elasticsearch, design DTOs per use case and benchmark the fetch phase on representative data before optimizing production.
