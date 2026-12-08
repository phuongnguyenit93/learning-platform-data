# Doc Values, Stored Fields, and the Role of `_source`

## Lesson Objectives

In the **Lucene and Storage** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, understanding how a field is stored and retrieved helps you choose the right mapping when using Elasticsearch to **index, perform full-text search, filter, sort, and analyze documents**.

By the end of this lesson, you will be able to:

1. Distinguish **inverted index**, **doc values**, **stored fields**, and **`_source`** by data access direction and intended purpose.
2. Explain why `text` fields suit full-text search but are usually not sorted or aggregated on directly, whereas `keyword`, numeric, and date fields typically use doc values.
3. Understand why `store: true` differs from `_source`, and why enabling stored fields does not by itself improve search capability.
4. Write mappings and Elasticsearch requests to observe `_source`, `stored_fields`, `docvalue_fields`, sorting, and aggregations.
5. Evaluate enabling/disabling `doc_values`, optimizing `_source` retrieval, and the risks of disabling `_source` storage.
6. Connect storage knowledge to Query DSL, relevance scoring, aggregations, query optimization, and Java/Spring Data Elasticsearch applications.

> **Scope:** This article examines Elasticsearch's standard storage model built on Apache Lucene. Implementation details, synthetic `_source` features, supported field types, and defaults can vary across Elasticsearch versions; when experimenting, verify the mapping and API results on an actual cluster.

## 1. A Single Field Can Be Organized in Multiple Ways

Consider a product document:

```json
{
  "sku": "ES-101",
  "title": "Thực hành Elasticsearch với Java",
  "category": "search",
  "price_vnd": 320000,
  "in_stock": true,
  "created_at": "2026-09-10"
}
```

Elasticsearch does not store every field in a single structure and reuse it for every operation. One field can participate in **multiple different data structures** depending on its mapping and requirements.

| Mechanism | Conceptual Access Direction | Primarily Used For | Contains the Full Document? |
|---|---|---|---|
| **Inverted index** | `term → document list` | Word lookup, exact term lookup, text query execution | No |
| **Doc values** | `document → field value` organized for reading across many documents | Sorting, aggregations, some scripts, and field-value retrieval | No |
| **Stored fields** | Retrieve stored field values per document | Returning specific fields during fetch | No, unless you explicitly store every needed field |
| **`_source`** | Retrieve the document's source JSON | Displaying documents, updating via certain APIs, reindexing, and flows needing original content | Normally yes, if enabled |

**Key point:** a single field can simultaneously be indexed for search, have doc values for sorting/aggregations, and exist inside `_source`. These are three ways of using the same data for different needs, not three separate business documents.

For example, with `category: "search"`:

- A `term` query can look up `category`'s index structure to identify documents in the `search` group.
- A `terms aggregation` can use `category`'s doc values to collect/bucket values across documents.
- When returning results, Elasticsearch can extract `category` from `_source`, or via an appropriate field-retrieval mechanism.

```mermaid
flowchart TD
    D["JSON document sent to Elasticsearch"] --> M["Mapping processes each field"]
    M --> INV["Inverted index: term → document"]
    M --> DV["Doc values: per-document values"]
    M --> SF["Stored fields: separately stored fields"]
    D --> SRC["_source: source JSON"]
    Q1["match / term query"] --> INV
    Q2["sort / aggregation"] --> DV
    Q3["stored_fields"] --> SF
    Q4["GET _doc / _source retrieval"] --> SRC
```

The diagram shows only **typical** paths. Lucene also has structures such as points/BKD trees, norms, term vectors, and vector structures. Executing a specific query may use additional or combined structures. Do not assume every filter or every analytics operation uses only a single structure.

## 2. Doc Values: Column-Oriented Data for Efficient Field-Value Reads

### 2.1. The Idea Behind Doc Values

In full-text search, the question is usually: **“Which documents contain term X?”**. The inverted index answers this efficiently with the term's document list.

In sorting or aggregations, the question is usually: **“What is the value of field X for the matching documents?”**. When retrieving `price_vnd`, `category`, or `created_at` across thousands of documents to sort, compute an average, or build buckets, storage oriented around documents and fields is a better fit.

Lucene provides **doc values**, an *on-disk, column-oriented* data structure. Elasticsearch leverages this structure for many sorting, aggregation, and scripting operations.

Conceptual illustration (the IDs below are readable labels, not Lucene's actual internal doc IDs):

| Document | `category` | `price_vnd` |
|---|---|---:|
| D1 | search | 320000 |
| D2 | database | 180000 |
| D3 | search | 450000 |

When sorting by price ascending, the engine needs to compare `180000`, `320000`, `450000`. When aggregating by category, it needs to know which `category` each document belongs to. Doc values support that access pattern.

### 2.2. Types of Doc Values in Lucene

Lucene provides multiple doc values representations depending on field type and data layout:

| Conceptual Group | Examples | Purpose |
|---|---|---|
| Numeric doc values | `long`, `double`, numeric and date-related representations | Numeric sorting/computation/aggregations |
| Sorted doc values | Single-valued fields such as certain `keyword` fields | Accessing ordered values for grouping/sorting |
| Sorted-set doc values | Multi-valued fields like `tags: ["java", "search"]` | Handling sets of values per document |
| Sorted-numeric doc values | Multi-valued numeric fields | Handling multiple numbers per document |

This is a Lucene-based conceptual classification; in Elasticsearch you configure **field types** and `doc_values`, rather than directly picking Lucene classes like `SortedDocValues` or `SortedSetDocValues`.

Doc values are optimized for this access pattern, though that does not mean the data always stays pinned in RAM. The structure is stored on disk and benefits from the filesystem cache; aggregations can still require additional heap, buffers, and structures such as global ordinals depending on implementation.

### 2.3. Which Fields Have Doc Values by Default?

In common Elasticsearch mappings, fields such as `keyword`, `long`, `integer`, `double`, `boolean`, `date`, and several structured types typically have **doc values enabled by default**. Full-text `text` fields **do not** have doc values under that mechanism.

| Field in Mapping | Typical Behavior | Appropriate Usage |
|---|---|---|
| `title: text` | Analyzed into terms, no standard doc values | `match`, `match_phrase`, relevance |
| `title.keyword: keyword` | Has exact-match terms and doc values | Sorting/grouping by exact title string |
| `category: keyword` | Has terms and doc values | `term` filter, `terms` aggregation |
| `price_vnd: long` | Supports numeric queries and doc values | Range query, sort, min/max/avg |
| `created_at: date` | Has structures for date queries and doc values | Date range filter, sort, date histogram |
| `in_stock: boolean` | Filterable and usable as structured values | `term` filter, statistics |

**Do not sort or aggregate directly on `text` by default.** Elasticsearch normally disallows operations requiring fielddata on `text` when `fielddata` is disabled; enabling fielddata can consume large amounts of heap and requires careful thought. A far more common approach is declaring a **multi-field**:

```json
{
  "title": {
    "type": "text",
    "fields": {
      "keyword": {
        "type": "keyword"
      }
    }
  }
}
```

Thus `title` serves full-text search while `title.keyword` serves sorting or aggregations. Note that `keyword` can have limits on indexed value length due to settings such as `ignore_above`; for long strings, verify the mapping and real data.

### 2.4. `doc_values` and `index` Are Two Separate Settings

Some field types support disabling doc values with `"doc_values": false`. This can reduce storage footprint if the field is only searched/filtered and never needs sorting, aggregations, or column-oriented access.

Conceptual configuration example for `lookup_code`:

```json
{
  "lookup_code": {
    "type": "keyword",
    "index": true,
    "doc_values": false
  }
}
```

- `index: true` enables indexing for querying by `lookup_code`.
- `doc_values: false` omits the column-oriented structure for this field, so sorting, aggregations, or direct doc-values retrieval are no longer supported.
- If the application later needs to sort on this field, you will need to redesign the mapping and likely create a new index / reindex data.

Conversely, some fields like `keyword` or numbers can set `index: false` while retaining doc values; certain queries on those fields remain supported via a slower path. **Do not treat doc values as an efficient drop-in replacement for the inverted index or point index across all queries.**

Exact parameter support depends on the field type and version. Not every field type allows arbitrary combinations of `index` and `doc_values`.

## 3. Stored Fields: Saving Field Values Separately for Fetch

### 3.1. What Does `store: true` Mean?

In a mapping, you can ask Elasticsearch to store a field separately as a **stored field** using `store: true` if the field type supports it:

```json
{
  "title": {
    "type": "text",
    "store": true
  }
}
```

When fetching documents, clients can request stored fields using the `stored_fields` parameter. Stored fields serve value retrieval; they **do not add search capability**, do not give `text` doc values, and do not turn a field into a key suitable for sorting/aggregations.

In Lucene, stored fields are organized for per-document retrieval and compressed/packed by Lucene's storage layer. They differ from doc values, which are optimized for column-oriented access.

### 3.2. Why Do Stored Fields Differ from `_source`?

Most Elasticsearch documents are kept in `_source` by default. If `title` is already inside `_source`, setting `store: true` typically **stores an extra copy of that field's value** in stored fields. Its benefit must be weighed against the added storage cost.

Setting `store: false` (the default for many standard fields) **does not remove the field from `_source`**, nor does it mean the field is unindexed or lacks doc values.

| Mapping of `title` | Does `match` search `title`? | Retrieved from `_source.title`? | Retrieved via `stored_fields: ["title"]`? |
|---|---|---|---|
| Default `text`, `_source` enabled | Yes | Yes | Usually no, since the field is not stored separately |
| `text` with `store: true`, `_source` enabled | Yes | Yes | Yes |
| `text` with `store: true`, `_source` disabled | Yes | Cannot retrieve original `_source` | Yes |
| `text` with `index: false`, `store: true` | Not searchable via this field's index | Yes if `_source` enabled | Yes |

This table covers basic properties; search behavior via runtime fields, `copy_to`, or specialized configurations is excluded from this simplified example.

### 3.3. When Should You Consider `store: true`?

One scenario where it can help is when an application frequently needs to return only a few relatively small fields, while the document's `_source` is very large and fetching the entire source payload is expensive. Stored fields can allow retrieving specific fields from separate storage.

However, **there is no guarantee every query using stored fields will be faster than reading `_source`**: latency also depends on data volume, compression, caching, hit count, and access patterns. Benchmark on realistic volume before adding many `store: true` entries to a mapping.

In typical cases, keeping `_source` and using source filtering when returning results is simpler and adds less to index size.

### 3.4. Note on Multi-Valued Fields

If a field holds multiple values, the representation and order returned by stored fields may differ from the original JSON. In particular, field-retrieval APIs may normalize results into arrays or not preserve the exact original JSON object/array structure.

When an application needs to faithfully reconstruct a business document with complex nested objects/arrays, **`_source` is usually a more suitable source** than stitching together individual stored fields.

## 4. `_source`: Document Content for Retrieval and Updates

### 4.1. What Is `_source`?

Normally, when a document is sent to Elasticsearch, the original JSON is preserved in the **`_source`** metadata field so applications can retrieve the written content. For example:

```http
GET /products/_doc/p01
```

A typical response contains `_index`, `_id`, `found`, and `_source` holding the business fields. `_id` is Elasticsearch metadata; it **does not automatically become a field inside `_source`** unless the client explicitly sent a field with that name.

Elasticsearch does not scan every document's `_source` as its primary mechanism to execute a `match` query. Search uses index structures built from fields; `_source` primarily participates in the **fetch phase**, when returning document content to the client.

### 4.2. Storing Source Does Not Mean Indexing Everything

Suppose a mapping contains:

```json
{
  "internal_note": {
    "type": "text",
    "index": false
  }
}
```

With `_source` enabled, `internal_note` still appears in the returned document even though that field has no inverted index structure for direct search. This demonstrates that **fetchability** and **searchability** are two separate properties.

Additionally, `_source` holds the fields submitted by the application; mappings, dynamic mapping, and processing rules determine how each field is indexed or queried.

### 4.3. What Operations Use `_source`?

| Operation | Role of `_source` |
|---|---|
| `GET /index/_doc/id` | Returns document content |
| `_search` | Fetches JSON of matching hits when requested |
| Partial updates via `_update` | Typically reads source content to apply changes and reindex the document |
| `_update_by_query` | Needs reconstructible content to modify documents matching a query |
| `_reindex` | Reads source documents to build a destination index with a new mapping |
| Testing, debugging, display | Compares originally submitted data against search results |
| Data rebuild workflows | Uses source documents to rebuild index structures under different mappings |

In the standard source storage model, Elasticsearch retains the original content to perform the operations above. Some versions/modes support **synthetic `_source`**, reconstructing `_source` from stored or indexed values, subject to limitations on fields, representations, features, or licenses. Therefore, do not assert that every Elasticsearch setup stores a verbatim JSON copy in the exact same way.

### 4.4. Source Filtering: Reducing Returned Payload

During search, you can request only specific fields:

```http
GET /products/_search
{
  "_source": {
    "includes": ["sku", "title", "price_vnd"],
    "excludes": ["description"]
  },
  "query": {
    "match_all": {}
  }
}
```

You can also request:

```http
GET /products/_search
{
  "_source": false,
  "query": {
    "match_all": {}
  }
}
```

`_source: false` **at the request level** only tells Elasticsearch not to return `_source` in that response; it does not delete stored source content from the index. Source filtering shrinks the JSON payload sent to the client, though because source is stored compressed per document, selecting a few fields does not necessarily avoid server-side reading and decompression of `_source`.

**Do not treat source filtering as data access security.** If users have permission to run other requests to retrieve documents, they can request the fields hidden in the current query. To restrict who can read sensitive fields, enforce proper authorization—such as field-level security where supported by your environment and license, or designing an API layer that only returns permitted data.

### 4.5. Risks of Disabling `_source` Storage in the Mapping

A classic mapping can configure:

```json
{
  "_source": {
    "enabled": false
  }
}
```

**Do not use this setting by default for business indices.** It can break normal operation of features requiring source documents, such as `_update`, `_update_by_query`, and `_reindex` from that index, while also hindering debugging and other capabilities.

You cannot assume fields in the inverted index or doc values allow reconstructing the **exact original JSON structure**: analyzers can alter tokens, and doc values can normalize values, drop formatting details, and omit full object structures.

Disabling `_source` at index creation is a decision to weigh carefully before ingesting data. Flipping a flag back on later cannot recover original JSON payloads that were never retained.

> **Important distinction:** `_source: false` in a `_search` request means do not return source for that query; `"_source": {"enabled": false}` in a mapping means do not store source under the standard mechanism. The consequences of the two configurations are completely different.

## 5. Comparing by Query Scenario

A document contains these fields:

```json
{
  "title": "Học Elasticsearch",
  "category": "search",
  "price_vnd": 350000
}
```

Different operations typically rely on different structures:

| Task | API / Query DSL Example | Primary Structures Involved |
|---|---|---|
| Search for text “Elasticsearch” | `match` on `title` | Inverted index, postings, statistics, and relevance components |
| Exact category lookup | `term` on `category` | Term index / `keyword` search structures |
| Sort price low to high | `sort` on `price_vnd` | Doc values |
| Compute average price | `avg` aggregation on `price_vnd` | Doc values |
| Count by category | `terms` aggregation on `category` | Doc values and bucket/ordinals mechanisms |
| Return full product details | Fetch `_source` | Source content |
| Retrieve only separately stored title | `stored_fields` containing `title` | Stored fields, requiring `store: true` |
| Retrieve indexed price values | `docvalue_fields` containing `price_vnd` | Doc values |

Overall optimization depends on the **actual query flow**: a single request can search via the inverted index, compute aggregations with doc values, and fetch `_source` for top hits. If the fetch phase is slow, changing `title`'s analyzer will not necessarily fix it; if a high-cardinality aggregation is slow, trimming `_source` will not directly fix that computation either.

## 6. Hands-On Practice on a Dedicated Index

Examples use **Kibana Dev Tools Console** syntax. With cURL or an HTTP client, target your Elasticsearch endpoint and configure TLS/authentication for your cluster. The lab assumes you have permissions to create indices, index documents, and search.

The sample index name is **`es-lab-storage-006`**. Check before creating:

```http
HEAD /es-lab-storage-006
```

If the index already exists, switch to a unique name and replace it consistently across all requests. Do not delete or overwrite an index used by someone else.

### Step 1 — Create a Mapping Using Different Storage Mechanisms

```http
PUT /es-lab-storage-006
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "title": {
        "type": "text",
        "store": true,
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "description": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "price_vnd": {
        "type": "long"
      },
      "in_stock": {
        "type": "boolean"
      },
      "created_at": {
        "type": "date"
      },
      "lookup_code": {
        "type": "keyword",
        "index": true,
        "doc_values": false
      }
    }
  }
}
```

Intentional choices:

- `title` is `text` for full-text search and `store: true` to test stored field retrieval.
- `title.keyword` is a `keyword` multi-field suited for sorting/aggregations on titles.
- `category`, `price_vnd`, `in_stock`, and `created_at` have doc values by default for these common field types.
- `description` is plain `text` without `store: true`; it is still retained in `_source` by default.
- `lookup_code` has `index: true` but `doc_values: false` to demonstrate that exact-term queries and doc-values retrieval are independent.

`number_of_replicas: 0` fits a single-node lab; production requires replicas and node distribution for fault tolerance. The number of primary shards is chosen at index creation and cannot simply be increased/decreased directly via normal settings updates.

### Step 2 — Add Three Documents

```http
PUT /es-lab-storage-006/_doc/p01?refresh=wait_for
{
  "sku": "ES-101",
  "title": "Thực hành Elasticsearch với Java",
  "description": "Giới thiệu lập chỉ mục, tìm kiếm toàn văn và phân tích sản phẩm.",
  "category": "search",
  "price_vnd": 320000,
  "in_stock": true,
  "created_at": "2026-09-10",
  "lookup_code": "L001"
}

PUT /es-lab-storage-006/_doc/p02?refresh=wait_for
{
  "sku": "DB-102",
  "title": "Cơ sở dữ liệu quan hệ",
  "description": "Hướng dẫn SQL, giao dịch và truy vấn quan hệ.",
  "category": "database",
  "price_vnd": 180000,
  "in_stock": false,
  "created_at": "2026-09-11",
  "lookup_code": "L002"
}

PUT /es-lab-storage-006/_doc/p03?refresh=wait_for
{
  "sku": "ES-103",
  "title": "Elasticsearch nâng cao",
  "description": "Phân tích dữ liệu bằng aggregation và Query DSL.",
  "category": "search",
  "price_vnd": 450000,
  "in_stock": true,
  "created_at": "2026-09-12",
  "lookup_code": "L003"
}
```

Using `refresh=wait_for` in the lab ensures subsequent search requests see changes once refreshed; do not apply it to every write request by default when tuning production systems. With three distinct IDs in a new index, you have three logical documents. Re-running each `PUT` with the same ID reindexes the document rather than creating duplicate records with the same ID.

Verify:

```http
GET /es-lab-storage-006/_count
GET /es-lab-storage-006/_mapping
```

Expect `count: 3`; the mapping should show `title.store: true` and `lookup_code.doc_values: false`. The mapping response may omit default properties, so do not expect every field to explicitly display `doc_values: true` in the returned JSON.

### Step 3 — Retrieve Source Documents via `_source`

```http
GET /es-lab-storage-006/_doc/p01
```

Inspect `_source.title`, `_source.description`, `_source.price_vnd`, and `_source.lookup_code`. Even though `lookup_code` disabled doc values and `description` does not have `store: true`, **both fields are still present in `_source`**.

Request only specific fields during search:

```http
GET /es-lab-storage-006/_search
{
  "size": 3,
  "_source": ["sku", "title", "price_vnd"],
  "query": {
    "match_all": {}
  },
  "sort": [
    { "price_vnd": "asc" }
  ]
}
```

Expect three hits in ascending price order: `p02` (180000), `p01` (320000), `p03` (450000). Each hit returns only the selected source fields; the remaining source content stays stored in the index.

### Step 4 — Return Separately Stored Fields

```http
GET /es-lab-storage-006/_search
{
  "size": 3,
  "_source": false,
  "stored_fields": ["title"],
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

The expected result has one hit with `fields.title` holding `p01`'s title value, because `title` was declared with `store: true`. Because the request set `_source: false`, the hit omits the `_source` JSON.

Try requesting `description` — a field without `store: true`:

```http
GET /es-lab-storage-006/_search
{
  "size": 3,
  "_source": false,
  "stored_fields": ["description"],
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

Under this mapping, `description` is not stored separately, so `stored_fields` does not return its value. Nevertheless, `description` still appears in `_source` when you call `GET /.../_doc/p01`. This demonstrates that `stored_fields` **is not an alias for `_source`**.

### Step 5 — Read Values via Doc Values

```http
GET /es-lab-storage-006/_search
{
  "size": 3,
  "_source": false,
  "docvalue_fields": [
    "sku",
    "category",
    "price_vnd",
    "in_stock",
    {
      "field": "created_at",
      "format": "yyyy-MM-dd"
    },
    "title.keyword"
  ],
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

The expected response includes `fields` with `sku`, `category`, `price_vnd`, `in_stock`, `created_at`, and `title.keyword` for `p01`. Retrieved field values are typically represented as **arrays**, even when a document holds a single value.

Things to observe:

- You can read price via `docvalue_fields: ["price_vnd"]`.
- `title.keyword` has doc values per the `keyword` mapping and storage; the `text` field `title` does not have standard doc values.
- Fetching `created_at` with `format` can render the date in a format different from its internal stored representation.
- `lookup_code` is omitted from `docvalue_fields` because the mapping disabled doc values for that field.

When a field has doc values disabled or does not support retrieval in the requested form, check the actual API response and behavior; do not assume the system will automatically fall back to `_source` inside `docvalue_fields`.

### Step 6 — Sorting and Aggregations Use Doc Values

Sort by `price_vnd`:

```http
GET /es-lab-storage-006/_search
{
  "size": 3,
  "_source": ["sku", "price_vnd"],
  "query": {
    "match_all": {}
  },
  "sort": [
    { "price_vnd": { "order": "desc" } }
  ]
}
```

Expected order: `p03` (450000), `p01` (320000), `p02` (180000).

Aggregate by category and compute average price:

```http
GET /es-lab-storage-006/_search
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
        "field": "price_vnd"
      }
    }
  }
}
```

Expect:

- `by_category` contains buckets `search: 2` and `database: 1`.
- `average_price.value` equals \((320000 + 180000 + 450000)/3 = 316666.666\ldots\) VND. The displayed value is floating-point; do not expect the JSON string to match one fixed decimal representation.

Remember that aggregations operate on documents matching the query and indexed field values, and are not duplicated by the number of replica shards.

### Step 7 — Contrast `term` Query with Disabled Doc Values

```http
GET /es-lab-storage-006/_search
{
  "_source": ["sku", "lookup_code"],
  "query": {
    "term": {
      "lookup_code": "L001"
    }
  }
}
```

Even though `lookup_code.doc_values` is disabled, document `p01` still matches because `lookup_code.index` is enabled. If you need sorting/aggregations on `lookup_code`, the current design will not work; this test proves that **term lookup** and **doc-values reading/sorting** are two distinct capabilities.

### Step 8 — Using the `fields` API Without Confusing It with `docvalue_fields`

Elasticsearch also has the `fields` option:

```http
GET /es-lab-storage-006/_search
{
  "size": 1,
  "_source": false,
  "fields": ["title", "sku", "price_vnd"],
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

This is a high-level API to request fields according to the mapping, which can draw from doc values and other sources depending on the field and configuration, including reading from `_source` when appropriate. **A value appearing in `fields` does not prove that the field is stored via doc values or `store: true`.**

To observe one specific structure in this lab, use `docvalue_fields` for doc values and `stored_fields` for fields with `store: true`, and compare them against `_source`.

## 7. Performance and Disk Trade-Offs

### 7.1. Keep Doc Values Enabled on Fields Needed for Sorting/Aggregations

**Sensible:** `price_vnd`, `created_at`, and `category` are commonly sorted/aggregated on; default doc values support those operations.

**Worth considering:** if a field like `lookup_code` is strictly used for `term` filtering and never for sorting, aggregations, or column access, you can consider `doc_values: false` if the field type allows it. Actual space savings should be measured; dropping doc values limits future extensibility.

If you need to sort by `title`, prefer `title.keyword` or an appropriate `keyword` field rather than hastily enabling `fielddata` on `text` just to bypass an error.

### 7.2. Stored Fields Are Not a “Free” Optimization

Adding `store: true` to hundreds of fields can increase index size because data is saved separately alongside `_source`. When queries return few hits, the cost of fetching `_source` may already be acceptable. Only add stored fields when you have clear read characteristics and benchmarks showing a real benefit.

### 7.3. Keep `_source` for Operability

Elasticsearch typically retains `_source` to support updates, reindexing, and data inspection. In real systems, changing a `text` field's mapping or analyzer often requires **reindexing**; if `_source` was disabled and no external source exists, rebuilding the index becomes difficult.

If documents have large payloads, first consider separating unnecessary large fields, returning minimal fields in application APIs, tuning data loading, or using features supported by your version. Never disable `_source` solely because request payloads look large.

### 7.4. Multi-Shard Reads Follow the Same Mechanism

Each shard copy is a Lucene index with its own segments, index structures, doc values, and stored fields. When a search spans multiple primary shard groups, Elasticsearch executes the query on an eligible shard copy of each group and merges the results:

```mermaid
sequenceDiagram
    participant App as Java / REST client
    participant ES as Elasticsearch
    participant L as Lucene in shard copy
    App->>ES: _search + sort + _source
    ES->>L: Execute query by field
    L-->>ES: Matching doc IDs / scores
    ES->>L: Read doc values for sort/aggs
    L-->>ES: Field values to compute
    ES->>L: Fetch _source / stored fields
    L-->>ES: Data for hits to return
    ES-->>App: Hits, fields, and aggregations
```

This diagram is a conceptual model: actual execution order and parallelism across phases depend on the query, shard coordination, Lucene/Elasticsearch optimizations, and features used.

### 7.5. Which Structure to Inspect When Monitoring Performance?

| Symptom | What to Investigate |
|---|---|
| Slow sorting over many hits | Sorted field, doc values, hit count, shard count, memory/resources |
| Heavy `terms` aggregation on a high-cardinality field | Cardinality, bucket count, global ordinals, memory, and shard distribution |
| Slow top-hit fetch despite fast query phase | Returned hit count, `_source` size, decompression, network, stored fields, and source filtering |
| Slow `match` search | Analyzer, query structure, inverted index, relevance, shard count, caches, and distributed execution |
| Error sorting on a `text` field | Mapping, `keyword` multi-field, fielddata, and data type |
| Need to change analyzer or field structure | Ability to reindex from `_source` and new index design |

No single mapping flag solves every category of issue. For deep diagnosis, use the profile API, search slow logs, node/shard stats, OS metrics, and benchmarks on representative queries.

## 8. Common Misconceptions

| Statement | Accurate Understanding |
|---|---|
| “Elasticsearch only stores one JSON copy and searches by scanning JSON.” | Search primarily relies on indexed structures; `_source` is used mainly during the fetch phase. |
| “Inverted index and doc values are the same thing.” | The inverted index locates documents by term; doc values provide per-document field values. |
| “`store: false` makes a field impossible to retrieve.” | The field can still appear in `_source` if source storage is enabled. |
| “`store: true` makes `match` queries faster.” | Stored fields serve fetch, not primary search execution. |
| “`doc_values: false` means the field cannot be searched with `term`.” | It can still be searched if indexed with `index: true` and supported by the field type. |
| “`text` has doc values by default just like `keyword`.” | `text` typically has no doc values; use a `keyword` multi-field for sorting/aggregations. |
| “`_source: false` in a query disables source storage on the index.” | It only suppresses returning `_source` in that query response. |
| “Everything in `docvalue_fields` matches the original JSON verbatim.” | Values may be normalized and formatted per field rules, usually returned as arrays. |
| “Disabling `_source` always saves resources with no downside.” | It can break updates, reindexing, and workflows needing source documents; weigh carefully. |
| “`fields` and `docvalue_fields` are always equivalent.” | `fields` is a high-level retrieval API; returned values can come from various sources depending on field/mapping. |
| “Replicas double business document counts in aggregations.” | Search/aggregations run on one eligible copy per shard group, not summing duplicate replicas. |

## 9. Self-Check Questions

1. Explain the difference between `term → document` and `document → field value` access directions. Which Lucene structure typically serves each?
2. Why can `title: text` be used with `match` yet normally should not be used directly for `terms` aggregations?
3. In the lab, `description` does not have `store: true`. Why does `GET /es-lab-storage-006/_doc/p01` still retrieve `description`?
4. Does setting `store: true` on `title` automatically give `title` doc values or make it a `keyword` field?
5. Field `lookup_code` is configured with `index: true, doc_values: false`. Can a `term` query find `L001`? Is sorting on this field appropriate?
6. Given three prices `320000`, `180000`, `450000`, what are the descending sort order and average price?
7. If a `_search` request sets `_source: false`, is the index's source data deleted? How is this different from setting `"_source": {"enabled": false}` in the mapping?
8. Why is source filtering insufficient as a permission mechanism to hide sensitive fields?
9. Does `docvalue_fields` returning `created_at` in a requested format necessarily preserve the exact JSON string format sent at index time?
10. When you need to change the analyzer of a field that already holds many documents, how does retaining `_source` help?
11. Which structures can a query combining `match`, price `sort`, and returning `_source` pass through?
12. Why should you not enable `store: true` on every field without measuring performance and index size?

**Reference Answers:**

1. Inverted index serves finding documents from a term; doc values serve accessing values by document.
2. `text` is analyzed into tokens and lacks standard doc values; use `title.keyword` or an appropriate `keyword` field.
3. `description` is still present in `_source`.
4. No; `store`, `index`, field type, and `doc_values` are separate attributes with distinct purposes.
5. It can be found via `term` thanks to the inverted index; that mapping is unsuitable for sorting/aggregations needing doc values.
6. Descending: `p03`, `p01`, `p02`; average approximately `316666.67` VND.
7. No; that is a response-rendering option. Disabling `_source` in the mapping affects storing source documents.
8. Because authorized users can still request the resource/field via other queries; an access-control mechanism is required.
9. No; the API can format/normalize dates.
10. You have the original data to reindex into a new index with the updated mapping/analyzer.
11. Inverted index or suitable query structure, doc values for sorting, and `_source`/stored fields for fetching.
12. It incurs separate storage overhead and is not guaranteed to be faster.

## 10. Takeaways for Practice

**The inverted index answers “which documents match?”, doc values answer “what is each document's field value when sorting or aggregating?”, stored fields retrieve individually stored fields, and `_source` retrieves the original source document content.**

These four mechanisms explain why a single document's mapping often combines `text` for full-text search, `keyword` for exact matching and aggregations, numeric/date fields with doc values, and `_source` kept enabled by default for applications. As you study **Query DSL, relevance scoring, aggregations, vector search, query optimization, security, backups, and Java/Spring Data Elasticsearch**, first identify **which index structure you are querying, which doc values you are computing on, and which fetch mechanism returns the data**.
