# Multi-Fields and the Relationship Between Main Fields and Subfields

## 1. The Problem: One Value, Multiple Search Patterns

Suppose an e-commerce system uses Elasticsearch to search products. Users want to search by the phrase **“bàn phím”**, filter by the exact name **“Bàn phím cơ không dây”**, sort products by name, and count products by each name.

These operations have different requirements:

- **Full-text search:** analyze the string into tokens, compute relevance scores, and match words/phrases appearing in the name.
- **Exact match:** treat the entire name as one value; query the exact full name rather than individual tokens.
- **Sorting and aggregation:** require a representation suitable for comparing or grouping intact values.
- **Flexible search:** optionally add another text-analysis representation to handle casing or Vietnamese diacritics.

If `name` is only declared as `text`, full-text search generally works well, but using `name` directly for `terms` aggregations or sorting is unsuitable. If `name` is only declared as `keyword`, exact matching and sorting are straightforward, yet `match` across a few words loses the expected full-text behavior.

**Multi-fields** solve this situation: **a single field value in the source document can be indexed into multiple representations**, each with its own field type or analyzer.

```text
_source.name = "Bàn phím cơ không dây"
             |
             | Elasticsearch indexes the same value
             |
             +--> name          (text, standard analyzer)
             |         tokens: bàn, phím, cơ, không, dây
             |
             +--> name.raw      (keyword)
             |         single value: "Bàn phím cơ không dây"
             |
             +--> name.folded   (text, diacritic-folding analyzer)
                       example tokens: ban, phim, co, khong, day
```

The diagram illustrates the differences in search structures. Actual tokens depend on the analyzer and configuration; the example does not represent a specialized Vietnamese word-segmentation algorithm.

This lesson belongs to the **Basic Mappings** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, where the goal is using Elasticsearch for document indexing, Query DSL, relevance scoring, aggregations, and later expanding into vector search or Java/Spring Data Elasticsearch applications. Multi-fields represent a crucial mapping decision because they impact search behavior, index size, performance, and schema evolution workflows.

### Learning Objectives

After this lesson, you can:

1. Explain multi-fields and the relationship between the main field (`main field`) and secondary fields (`subfields`).
2. Design `text` alongside a `keyword` subfield for full-text search, exact matching, sorting, and aggregations.
3. Understand the role of `fields` in mappings and distinguish it from `fields` used to retrieve values in the Search API.
4. Apply different analyzers/normalizers across representations of the same data.
5. Read `_source` results, analyze Query DSL queries, and troubleshoot common errors.
6. Add subfields to an existing index and decide when `_update_by_query` or reindexing is required.

## 2. Basic Structure of Multi-Fields

Multi-fields are declared under the **`fields` parameter of a field mapping**:

```json
{
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      }
    }
  }
}
```

In this schema:

| Name | Type | Purpose |
|---|---|---|
| `name` | `text` | Analyzed into tokens for full-text search and `_score` calculation. |
| `name.raw` | `keyword` | Retains the entire string for exact filters, sorting, or `terms` aggregations. |

The path `name.raw` is the **query name of the subfield**, joining the main field name and subfield name with a dot. In input JSON, the application still only needs to send `"name": "Bàn phím cơ không dây"`.

```http
PUT /products-mf-example/_doc/p-1001
{
  "name": "Bàn phím cơ không dây"
}
```

Elasticsearch uses the mapping to index the value for both `name` and `name.raw`. The snippet above illustrates sending a document, **assuming the `products-mf-example` index has already been created with the matching mapping**.

### Main Field and Subfields Share the Same Source Data

Several points are easily misunderstood:

- **Not a parent–child relationship between two documents.** A subfield is merely another indexed representation of **the same field value**.
- **Not a nested JSON object inside `name`.** The `name` value remains a string, not `{"name": {"raw": "..."}}`.
- **Not an independent copy updated separately.** Rewriting `name` updates the corresponding representations per mapping; the application does not send `name.raw` separately.
- **Not a new field automatically added inside `_source`.** `_source` normally stores the original JSON document, while indexed data in subfields serves queries.
- **Not an index alias.** `name.raw` is a subfield in a mapping; an index alias is a logical name pointing to one or more indices, unrelated to mapping `fields`.

Multi-fields are a feature of **field mappings**, not created by adding child properties to a business object.

## 3. Relationship Between `_source`, Inverted Index, and Doc Values

View the data across three layers:

1. **`_source`:** Source JSON for retrieving document contents; e.g., `"name": "Bàn phím cơ không dây"`.
2. **Inverted index:** Representations used to determine which documents contain matching terms; `text` fields usually have multiple tokens, while `keyword` fields usually have an intact value normalized per mapping.
3. **Doc values:** Column-oriented data structures, enabled by default for `keyword` and many other field types, used efficiently for sorting, aggregations, and certain field-retrieval tasks.

```text
                      DOCUMENT
          {"name":"Bàn phím cơ không dây"}
                           |
                   Mapping: fields
                   /                \
                  v                  v
          name: text           name.raw: keyword
          tokens/search        exact term/search
                               doc values/sort/agg
                  \                  /
                   \                /
                       same _id
                           |
       GET /_doc/id -> _source.name remains the original string
```

One document has one `_id` in the index; multi-fields do not multiply the document count in `hits.total`. However, **multiple indexed representations carry storage and processing costs**; avoid adding numerous unused subfields.

Example:

```http
GET /products-mf-example/_doc/p-1001
```

The `_source` section will look like:

```json
{
  "name": "Bàn phím cơ không dây"
}
```

It does not automatically gain `"name.raw"` or `"raw"`. To fetch a subfield's value via search, you can use response field parameters such as `fields` or `docvalue_fields` when supported by the field type; that is a **read request** and does not alter `_source`.

### Same Name `fields`, Two Different Contexts

| Context | Location | Meaning |
|---|---|---|
| Multi-fields in mapping | `mappings.properties.name.fields` | Declares **subfields and how to index** the source value. |
| Returning fields in Search API | `_search` body with `"fields": [...]` | Requests Elasticsearch to **return** specific fields in search results. |
| `docvalue_fields` in Search API | `_search` body | Retrieves values from doc values of supported fields, commonly used for date/keyword/numeric. |
| `_source` filtering | `_search` body with `"_source": [...]` | Selects original fields to return from `_source`; does not create new fields. |

Do not mistake `"fields": ["name.raw"]` in the Search API for a mapping directive.

## 4. Choosing Field Types for the Main Field and Subfield

The most common pattern is **main `text` + secondary `keyword`**:

```json
{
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
```

Each representation serves matching use cases:

| Goal | Field | Typical Queries or APIs |
|---|---|---|
| Search “bàn phím” in name | `name` | `match`, `multi_match` |
| Match exact full name | `name.raw` | `term`, `terms` |
| Filter an exact set of names | `name.raw` | `bool.filter` + `terms` |
| Sort by full-string name | `name.raw` | `sort` |
| Count products per name | `name.raw` | `terms` aggregation |
| Highlight full-text matches | `name` | `highlight` |

### Why Not Sort Directly on `text`?

A `text` field is tokenized. By default, its storage layout is not meant for Elasticsearch to sort and aggregate across the whole source string. Using `name.raw` enables sorting/aggregating based on a `keyword` value with doc values.

`fielddata` can be enabled on a `text` field in special cases, but doing so operates on text tokens and can consume substantial JVM heap. It is **not equivalent** to sorting by full product name. For whole-string sorting/aggregating, design a `keyword` subfield.

### What Does `ignore_above` Do?

In the `name.raw` example, `ignore_above: 256` means string values exceeding the configured threshold will not be indexed into **that keyword subfield**. The document can still be indexed into `name` and `_source.name` retains the original value.

Consequence: if a product name is very long and exceeds the threshold, a `match` query on `name` can still find the document, whereas `term`, sorting, or aggregating on `name.raw` may treat the document as **lacking a value**. Choose thresholds based on real data rather than treating `ignore_above` as application-layer length validation.

## 5. Complete Hands-On: Creating an Index With Three Representations of `name`

The following example uses Kibana Dev Tools or a REST client on a learning cluster. Create a new index `products-multifields-lab` so existing data is unaffected.

### Step 1 — Declare Analyzer and Multi-Fields

```http
PUT /products-multifields-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "name_folded_analyzer": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          },
          "folded": {
            "type": "text",
            "analyzer": "name_folded_analyzer"
          }
        }
      },
      "category": {
        "type": "keyword"
      },
      "price_vnd": {
        "type": "long"
      }
    }
  }
}
```

Explanation of choices:

- `name` is `text` with the `standard` analyzer for full-text search.
- `name.raw` is `keyword` preserving the value for full-name matching, sorting, or aggregations.
- `name.folded` is `text` using a custom analyzer to lowercase and fold many accented characters to ASCII, supporting accentless queries.
- `sku` and `category` use `keyword` because codes and categories typically need exact matching.
- `price_vnd` uses `long` to support accurate numeric ranges/sorting for integer VND prices.
- `dynamic: "strict"` catches unknown fields in payloads instead of silently creating unintended mappings.
- `1 primary, 0 replica` is only for single-node labs. Production must size shards/replicas for capacity, load, and fault tolerance.

The `name_folded_analyzer` analyzer lives under `settings.analysis`, while `name.folded` merely **references** the analyzer name in `mappings`. This is a key link between the two sections of the Create Index API.

### Step 2 — Inspect the Mapping

```http
GET /products-multifields-lab/_mapping
```

In the response, look for:

```text
properties
  name
    type: text
    analyzer: standard
    fields
      raw
        type: keyword
        ignore_above: 256
      folded
        type: text
        analyzer: name_folded_analyzer
```

Seeing both `raw` and `folded` under `name`'s `fields` confirms the mapping reflects three ways of indexing the same field.

### Step 3 — Test Analyzers With `_analyze`

```http
POST /products-multifields-lab/_analyze
{
  "field": "name",
  "text": "Bàn phím cơ không dây"
}

POST /products-multifields-lab/_analyze
{
  "field": "name.folded",
  "text": "Bàn phím cơ không dây"
}
```

For `name`, tokens retain diacritics per `standard`; for `name.folded`, tokens typically look like `ban`, `phim`, `co`, `khong`, `day`. Vietnamese data with many compound words needs thorough testing: `standard` + `asciifolding` only provides approximate normalization and is **not a complete Vietnamese analyzer**.

### Step 4 — Write Sample Data Using Bulk

```http
POST /products-multifields-lab/_bulk?refresh=wait_for
{"index":{"_id":"p-1001"}}
{"sku":"KB-1001","name":"Bàn phím cơ không dây","category":"keyboard","price_vnd":1290000}
{"index":{"_id":"p-1002"}}
{"sku":"KB-1002","name":"Bàn phím cơ có dây","category":"keyboard","price_vnd":690000}
{"index":{"_id":"p-1003"}}
{"sku":"MS-1003","name":"Chuột không dây","category":"mouse","price_vnd":490000}
{"index":{"_id":"p-1004"}}
{"sku":"KB-1004","name":"Bàn phím mini","category":"keyboard","price_vnd":390000}
```

The Bulk API uses **NDJSON**, meaning each action line and each document line is a standalone JSON object, not wrapped in a JSON array. When sending via an HTTP client, the body must end with a newline character. Inspect `errors` and each element in `items` in the response; a single document failure does not necessarily roll back the whole batch.

`refresh=wait_for` ensures successful writes become searchable once the request completes. In high-throughput ingest pipelines, rely on periodic refreshes without waiting on every batch unless required by business logic.

### Step 5 — Full-Text Query on the Main Field

```http
GET /products-multifields-lab/_search
{
  "query": {
    "match": {
      "name": "bàn phím"
    }
  }
}
```

`match` runs the analyzer to turn the query into tokens. Names containing matching tokens return with different `_score` values; `Bàn phím cơ không dây` and `Bàn phím mini` are both eligible matches. Ranking depends not only on field name, but also BM25, term frequency, document length, shard count, and query clauses.

### Step 6 — Exact Match on `name.raw`

```http
GET /products-multifields-lab/_search
{
  "query": {
    "term": {
      "name.raw": "Bàn phím cơ không dây"
    }
  }
}
```

The expected result is the document with that exact full name. `name.raw` has no normalizer, so matching against indexed keyword values is **sensitive to character differences**, including casing and diacritics. A `term` query with `"bàn phím cơ không dây"` will not match the capitalized value.

Do not use `term` on a `text` field as a way to match exact names: `text` fields contain analyzed tokens, whereas `term` does not analyze the query string like `match`.

### Step 7 — Accentless Search on a `text` Subfield With Another Analyzer

```http
GET /products-multifields-lab/_search
{
  "query": {
    "match": {
      "name.folded": "ban phim co"
    }
  }
}
```

The `name.folded` subfield can match documents containing “Bàn phím cơ” even when the query omits diacritics. This demonstrates one source value serving **two full-text search modes** without adding `name_no_diacritics` to business JSON.

Note that this analyzer normalizes diacritics within the scope of `asciifolding`, but does not automatically solve typos, word segmentation, synonyms, or semantic intent. For semantic/vector search, another suitable mechanism is needed.

### Step 8 — Sorting and Aggregating With the `keyword` Subfield

```http
GET /products-multifields-lab/_search
{
  "size": 10,
  "query": {
    "match_all": {}
  },
  "sort": [
    { "name.raw": { "order": "asc" } },
    { "sku": { "order": "asc" } }
  ],
  "aggs": {
    "products_by_name": {
      "terms": {
        "field": "name.raw",
        "size": 10
      }
    }
  }
}
```

Sorting on `keyword` follows the order of keyword values; it is **not natural Vietnamese alphabetical collation**. If products must sort close to Vietnamese dictionary expectations, define a sort-key strategy, suitable normalizer/collation (if available), and test against real data.

`terms` aggregation groups by the intact values of `name.raw`, not by individual tokens of `name`. With many distinct names, account for `terms.size`, `shard_size`, bucket memory, and approximation across multi-shard indices.

### Step 9 — Fetching `_source` and Subfields via the Search API

```http
GET /products-multifields-lab/_search
{
  "size": 2,
  "_source": ["sku", "name"],
  "docvalue_fields": ["name.raw"],
  "query": {
    "match_all": {}
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Observe the two separate sections in each hit:

- `_source.name` holds the source string, e.g., `"Bàn phím cơ không dây"`.
- `fields` in the response can include `name.raw` due to `docvalue_fields`, typically as an array of values.

This **does not create a `raw` key inside `_source`**. `name.raw` is how Elasticsearch indexes/reads one representation of the same value, while `_source` remains the source payload.

## 6. Searching Multiple Representations Simultaneously With `multi_match`

If users may type with or without diacritics, the application can query both the main field and subfield:

```http
GET /products-multifields-lab/_search
{
  "query": {
    "multi_match": {
      "query": "ban phim co",
      "fields": [
        "name^3",
        "name.folded"
      ],
      "type": "best_fields"
    }
  }
}
```

Meaning:

- `fields` in `multi_match` lists the fields to **query**.
- `name^3` is a boost factor giving signals from the main field higher weight.
- `name.folded` provides accentless matching signals.
- `best_fields` focuses on the best-matching field with corresponding score combination, suitable when fields are alternative representations of the same information.

### How Do `best_fields` and `most_fields` Differ?

| Type | General Meaning | When to Consider |
|---|---|---|
| `best_fields` | Focuses on the highest-scoring field, combining others according to parameters | Alternative representations of the same name, e.g., accented and folded. |
| `most_fields` | Combines score contributions from multiple matching fields | Content indexed with complementary analyses where matching across more representations should be rewarded. |
| `cross_fields` | Treats matching fields as a group supporting cross-field matching, with analyzer constraints | Often better for person names split into first/last name; requires analyzer consistency considerations. |

No mode guarantees the best ranking for every dataset. Content appearing across multiple multi-fields can **accumulate or inflate relevance signals** depending on query settings. Measure ranking quality on real queries, avoiding excessive boosts or unintended double-scoring of one name.

### Main Field and Subfield Can Use Different Analyzers

As another example, an English project might use:

```json
{
  "description": {
    "type": "text",
    "analyzer": "english",
    "fields": {
      "standard": {
        "type": "text",
        "analyzer": "standard"
      },
      "raw": {
        "type": "keyword",
        "ignore_above": 256
      }
    }
  }
}
```

Here `description` is processed with the `english` analyzer, `description.standard` uses `standard`, and `description.raw` keeps a `keyword` representation. This JSON snippet **illustrates a mapping for a different index**, not something to add to the `dynamic: strict` lab index.

In principle, the application picks fields per query type, and subfields do not have to be `keyword`. However, not every field type/option supports every `fields` combination; check support for your actual Elasticsearch version and field types.

## 7. Designing `keyword` Subfields: Casing, Diacritics, and Sort Keys

`name.raw` preserves the indexed string verbatim. If products are named `"Laptop Pro"` and `"laptop pro"`, those two keyword values are distinct without a normalizer.

If business logic wants case-insensitive exact matching, define a **normalizer**:

```json
{
  "settings": {
    "analysis": {
      "normalizer": {
        "lowercase_keyword": {
          "type": "custom",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": {
          "lower": {
            "type": "keyword",
            "normalizer": "lowercase_keyword"
          }
        }
      }
    }
  }
}
```

With this normalizer, `name.lower` holds a lowercased representation, supporting normalized exact term queries and sorting. A normalizer differs from an analyzer in that it must produce a single token suitable for `keyword`; it does not split sentences into multiple tokens.

**Distinguish three different goals:**

1. **Case-sensitive exact match:** `name.raw` with no normalizer.
2. **Case-insensitive exact match:** `keyword` subfield with a lowercase normalizer or suitable query option.
3. **Accentless full-text search:** a `text` subfield using an analyzer with `asciifolding`, like `name.folded`.

Names like `raw`, `lower`, and `folded` are not mandated by Elasticsearch; they are project conventions. What matters is that each name accurately conveys its semantics and is used consistently across REST APIs, Java DTOs, and dashboards.

### Should You Add Many Subfields to Optimize Every Scenario?

Each subfield can increase:

- Inverted index or doc values data and segment size on disk.
- CPU cost during document indexing/updates.
- Number of mapped fields the cluster must manage.
- Query DSL complexity and risk of relevance double-counting.

Only create representations with clear query requirements and measurable value. Avoid blindly adding 5–10 subfields with different analyzers to every string field.

## 8. Multi-Fields vs. `object`, `nested`, `copy_to`, and Runtime Fields

The following mechanisms share similar syntax or field concepts, yet solve different problems:

| Mechanism | Purpose | Does It Replace Multi-Fields? |
|---|---|---|
| `fields` (multi-fields) | Indexes **one source value** into multiple representations | This is the main topic. |
| `object` | Organizes multiple child fields in a JSON object, e.g., `manufacturer.name` and `manufacturer.country` | No; each field holds its own data. |
| `nested` | Preserves relationships between attributes inside the same object array element | No; needed when querying paired conditions on the same object. |
| `copy_to` | Combines values from multiple fields into one target field for unified search | Complementary, not equivalent: data flows **many sources → one field**. |
| Runtime field | Computes values at query time from source/other fields depending on capability and config | Adds flexibility in certain cases at performance cost; does not create indexed multi-fields. |

Example `copy_to`:

```json
{
  "mappings": {
    "properties": {
      "first_name": {
        "type": "text",
        "copy_to": "full_name"
      },
      "last_name": {
        "type": "text",
        "copy_to": "full_name"
      },
      "full_name": {
        "type": "text"
      }
    }
  }
}
```

`copy_to` feeds data from **two source fields** (`first_name`, `last_name`) into one search field `full_name`. By contrast, multi-fields use **one source field `name`** to create representations `name.raw` and `name.folded`. Neither creates a separate JSON property inside `_source` just because the target field is indexed.

With JSON objects, a key like `name.raw` represents a different field path; do not construct a child object `raw` under `name` if `name` is already a string.

## 9. Adding a Subfield to an Index That Already Contains Data

This is a critical scenario when a schema is already running in production. Suppose an index has `name: text` and two subfields `name.raw`, `name.folded` as in the lab. Later, the product team wants to add `name.sort` as `keyword` for a dedicated sort key.

### 9.1. Update the Mapping

Elasticsearch supports adding a new multi-field to an existing field's mapping when the update is valid:

```http
PUT /products-multifields-lab/_mapping
{
  "properties": {
    "name": {
      "type": "text",
      "fields": {
        "sort": {
          "type": "keyword",
          "ignore_above": 256
        }
      }
    }
  }
}
```

This requests **adding** subfield `name.sort`. It does not remove or modify existing subfields. Next, run:

```http
GET /products-multifields-lab/_mapping
```

to confirm existing fields remain intact and `name.sort` now appears.

### 9.2. Why Do Old Documents Lack Values in the New Subfield?

**Updating a mapping does not automatically reindex old documents.** Documents indexed before `name.sort` existed do not automatically gain indexed data for `name.sort`. Hence, sorting, exact queries, or aggregations on the new subfield may temporarily skip those documents or treat them as missing values.

To populate the new subfield, documents must pass through reindexing. You can use `_update_by_query` so Elasticsearch reprocesses existing documents under the new mapping:

```http
POST /products-multifields-lab/_update_by_query?refresh=true
{
  "query": {
    "match_all": {}
  }
}
```

In a small lab, this suffices to observe the behavior. On large indices, `_update_by_query` consumes CPU/I/O, risks version conflicts, impacts write load, or runs slowly; plan for `slices`, `requests_per_second`, monitoring `_tasks`, handling version conflicts, and scheduling execution.

If changes affect incompatible data/mappings, **creating a new index and reindexing** is usually preferable to modifying mappings in place.

### 9.3. Things That Cannot Be Modified Arbitrarily

| Change | Typically Possible Directly? | Resolution |
|---|---|---|
| Add new `name.sort` | Yes, if mapping update is valid | Update mapping + reprocess old documents. |
| Add a new `brand` field | Yes | Update mapping + index data for the new field as needed. |
| Change existing `name.raw` from `keyword` to `long` | No | Create new index / reindex. |
| Change analyzer of indexed `name` to a different tokenizer | Cannot be treated as a simple retroactive fix | Create new index and reindex data. |
| Change `name` from `text` to `object` | No | Redesign mapping and reindex. |
| Enable a new subfield without reindexing old documents | Mapping can be added, but old data lacks subfield values | Update by query or reindex as needed. |

Do not treat `PUT /_mapping` like a SQL `ALTER TABLE` statement that transforms all already-indexed structures instantaneously.

### 9.4. Switching Index Versions via Alias for Major Changes

For systems with SLAs, the standard approach is:

1. Create `products-v2` with the new mapping and required analyzers.
2. Ingest data from the source or `_reindex` from `products-v1`.
3. Handle concurrent changes during ingest via event logs/catch-up or business-designed synchronization.
4. Compare document counts, test queries/sorting/aggregations, and verify relevance on v2.
5. Switch read/write aliases to v2 once ready; clean up v1 only after confirming results.

Aliases switch the logical name to the new index without clients changing endpoints. **Aliases do not transfer data automatically**; reindexing and event synchronization must still be handled separately.

## 10. Dynamic Mapping and the Default `.keyword` Subfield

In many Elasticsearch configurations, when dynamic mapping infers a string field, the generated mapping may be `text` with a `keyword` subfield, commonly named `<field>.keyword`. For instance, a dynamic field `title` might get:

```json
{
  "title": {
    "type": "text",
    "fields": {
      "keyword": {
        "type": "keyword",
        "ignore_above": 256
      }
    }
  }
}
```

**Never assume every index automatically has `title.keyword`.** Actual mappings depend on dynamic mapping rules, index templates, `dynamic` settings, declared mappings, and Elasticsearch version/deployment.

For example:

- If `title` is declared with only `"type": "text"` and no `fields`, `title.keyword` will not exist.
- If `dynamic: "strict"`, sending an unknown field `title` will be rejected.
- If a custom dynamic template maps strings directly to `keyword`, there is no reason for `title.keyword` to exist.
- If a schema uses `title.raw` per team convention, querying `title.keyword` will be wrong just because you saw that default in another index.

Always run:

```http
GET /<index-name>/_mapping
```

to verify **actual field names**. Replace the `<index-name>` placeholder with the specific index name before executing.

## 11. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Inspection and Fix |
|---|---|---|
| `match` on `name` finds hits, but `term` on `name.raw` returns 0 hits | Value fails exact match/casing/diacritics or exceeds `ignore_above` | Read `_source`, inspect mapping, and adjust exact term query. |
| `Fielddata is disabled on [name]` on sort/aggregation | Sorting/aggregating directly on `text` field | Switch to `name.raw` if mapping has a keyword subfield. |
| `No mapping found for [name.raw]` | Subfield does not exist or misspelled | `GET /<index>/_mapping` and align query with actual schema. |
| Added `name.sort` but old documents lack sort values | New mapping does not auto-reindex prior data | Run `_update_by_query` or planned reindex. |
| Accentless query fails to match accented words | Searching `name` instead of `name.folded` or analyzer unsuitable | Test `_analyze` per field and target the right field. |
| `_source` lacks `name.raw` | It is an index representation, not a source JSON field | Use `fields`/`docvalue_fields` to read subfields, or read `_source.name`. |
| Sorting by `name.raw` differs from Vietnamese alphabetical order | Sorts by keyword codepoints without suitable collation | Design a sort key and test with language data. |
| Searching across multiple multi-fields yields confusing scores | Boosts and score combination add/mix signals for the same text | Evaluate `best_fields`/`most_fields`, boosts, and `_explain`. |
| Index size grows sharply after adding subfields | Each representation builds extra index/doc values structures | Measure footprint, drop unused fields, and tune mapping. |

To verify searchability step by step:

1. `GET /<index>/_mapping`: does the field exist with the right type and analyzer?
2. `POST /<index>/_analyze`: what tokens do the main field and subfield emit?
3. `GET /<index>/_doc/<id>`: what value is actually in `_source`?
4. Run `term` on the keyword subfield with intact value; run `match` on the text subfield with an analyzed query.
5. Check refresh timing, Bulk results, and shard status if the document was just written.
6. If the field was newly added, verify whether older documents were updated/reindexed.

### Note on Refresh and Search Results

Multi-fields are indexed during the same document write operation, yet `_search` results still follow Elasticsearch's **near real-time** model. A newly written document might not appear in searches on either `name` or `name.raw` until a refresh completes. Do not conclude a multi-field bug immediately if `GET` by ID returns the document while `_search` does not yet find it.

## 12. Applying in Java and Spring Data Elasticsearch

### Java API Client: Querying the Right Subfield

The Elasticsearch Java API Client sends requests to the cluster; choosing the field is the application's responsibility. Example:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;

// client is already configured; Product is a business class matching _source.
SearchResponse<Product> response = client.search(s -> s
    .index("products-multifields-lab")
    .query(q -> q.term(t -> t
        .field("name.raw")
        .value("Bàn phím cơ không dây")
    )),
    Product.class
);

response.hits().hits().forEach(hit -> {
    System.out.println(hit.id());
    System.out.println(hit.source());
});
```

The example queries `name.raw`, yet the `Product` object normally only needs a `name` field in the Java data model, because JSON `_source` does not hold `name.raw` as a standalone property. To use `name.raw` for sorting/aggregating, simply reference the exact field name in the request.

### Spring Data Elasticsearch: Declaring Multi-Fields

In Spring Data Elasticsearch versions supporting `@MultiField` and `@InnerField`, a `text` + `keyword` mapping can be expressed as:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.annotations.InnerField;
import org.springframework.data.elasticsearch.annotations.MultiField;

@Document(indexName = "products-multifields-lab", createIndex = false)
public class Product {
    @Id
    private String id;

    @MultiField(
        mainField = @Field(type = FieldType.Text),
        otherFields = {
            @InnerField(suffix = "raw", type = FieldType.Keyword)
        }
    )
    private String name;

    // constructors/getters/setters per application
}
```

This snippet focuses on illustrating annotations, not a complete production class. Since the lab index also declared `name.folded`, the abbreviated annotation above **does not describe the entire mapping**. In real systems, align schemas managed by migrations/provisioning with Spring Data annotations and analyzer configs; do not let two sources generate conflicting schemas.

`createIndex = false` in the example illustrates that the index was already created via REST with an explicit mapping before the application starts. Annotation syntax and mapping APIs should be checked against your exact Spring Data Elasticsearch version.

**Important implementation note:** if the backend hardcodes `name.keyword` in Query DSL while the Java mapping uses suffix `raw`, queries will target the wrong field. Standardize subfield naming as part of the schema contract shared across services, index templates, and reports/aggregations.

## 13. Choosing Multi-Fields Based on Usage Needs

Not every string field needs both `text` and `keyword`. Use this decision table:

| Data | Recommended Mapping | Explanation |
|---|---|---|
| Product name searched by words and filtered by full name | `text` + `keyword` subfield | Combines relevance with exact lookup/sorting. |
| Long description needing full-text only | `text` only; add subfield only with clear use case | Keyword on long descriptions adds little value and wastes storage. |
| SKU, status, country code | `keyword` only | Exact term/filter/aggregation is the primary need. |
| Person name searched with multiple spellings | `text` with `text` subfields using different analyzers | Handles accented/accentless queries or differing tokenization strategies. |
| Money, timestamps | Appropriate `long`/`date` | Do not create text/keyword multi-fields just because values display as strings. |
| Vector embeddings | Model-appropriate `dense_vector` | Use dedicated vector search; text/keyword multi-fields do not replace embeddings. |

When designing for production, also consider:

- **Versioned schemas:** new analyzers or changing existing field types usually leads to creating a new index and reindexing.
- **Data volume:** multi-fields enlarge index/doc values footprint; measure disk, indexing throughput, and merge costs.
- **Relevance requirements:** multiple `text` subfields with different analyzers can boost recall but require evaluating scoring impact.
- **Vietnamese content:** test tokenization on real sentences, compound words, and diacritics; simple normalizers/analyzers do not solve every linguistic issue.
- **Security and business rules:** do not rely on multi-fields for access control or transactional integrity. Document access rights are governed by the security layer and authoritative data sources.

## 14. Practice Exercises and Self-Check Questions

### Exercise 1 — Keywords vs. Full-Text

For a document with `"name": "Bàn phím cơ không dây"`, explain why:

1. `match` on `name` with `"bàn phím"` can return the document.
2. `term` on `name.raw` with `"Bàn phím cơ không dây"` can return the document.
3. `term` on `name.raw` with `"bàn phím"` does not behave like `match`.
4. `match` on `name.folded` with `"ban phim"` can find the accented name.

### Exercise 2 — Designing Purposeful Subfields

A system has an `author_name` field requiring word search, case-insensitive exact filtering, and display-name sorting. Propose a mapping:

- What type and analyzer should the main field use?
- Are both `author_name.raw` and `author_name.lower` needed simultaneously?
- If sort order must follow Vietnamese dictionary rules, why might `keyword` + lowercase still be insufficient?

### Exercise 3 — Changing Mapping

An index has 2 million documents and `title: text`, with no keyword subfield yet. A new requirement asks to sort by title. Describe the workflow for adding the subfield, checking old documents, planning `_update_by_query` or reindexing, minimizing risk during concurrent writes, and verifying results.

### Questions

1. Do multi-fields increase the number of documents Elasticsearch stores by `_id`? Which costs still increase?
2. Why does `_source.name` lack `_source.name.raw` even though querying `name.raw` works?
3. How do `fields` in a mapping differ from `fields` in the Search API?
4. What three needs do `text`, `keyword`, and `normalizer` solve?
5. When should `name.raw` be used for aggregations? When might aggregation buckets be incomplete due to `ignore_above`?
6. Does adding `name.sort` to the mapping automatically make old documents searchable/sortable by that subfield?
7. Why can using `most_fields` across multiple representations of the same content significantly alter scores?
8. How do multi-fields differ from `copy_to` and `nested`?

## 15. Official References

- [Multi-fields — Elasticsearch mapping reference](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/multi-fields): declaring subfields, querying each representation, and adding multi-fields to existing fields.
- [Text field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/text): characteristics of full-text analyzed fields.
- [Keyword field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword): exact lookup, normalizers, doc values, and `ignore_above`.
- [Analyze API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-analyze): inspecting analyzer tokens.
- [Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query): querying multiple fields and score combination types.
- [Update by query API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update-by-query): reprocessing documents when updated mappings need indexed data.
- [Mapping](https://www.elastic.co/docs/manage-data/data-store/mapping): managing schemas, mappings, and compatible changes.

**Takeaway:** Multi-fields let **one source value** serve multiple search patterns via separately indexed representations. The main field and subfields share `_source` data, yet **can have different field types, analyzers, and query purposes**. Choose `text` for full-text, `keyword` for exact/sort/aggregation, add `text` subfields only when another analysis strategy is genuinely needed, and remember that **adding a new subfield does not automatically reindex old documents**. Understanding this relationship supports stable mapping design, high-quality queries, and controlled Elasticsearch scaling in Java/Spring applications.
