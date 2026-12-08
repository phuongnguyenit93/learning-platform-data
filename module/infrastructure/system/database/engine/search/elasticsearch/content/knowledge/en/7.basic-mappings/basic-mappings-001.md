# What Mapping Is and Why Data Types Must Be Defined Before Ingestion

## Lesson Objectives

In the **Basic Mappings** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, defining data types is the design step that determines how Elasticsearch **indexes**, **searches**, **filters**, **sorts**, and **analyzes documents**.

After this lesson, you can:

1. Explain what **mapping** is, and how it differs from a JSON document and from index settings.
2. Choose basic field types: `text`, `keyword`, `integer`, `long`, `float`, `double`, `boolean`, `date`, `object`, and know when `nested` is needed.
3. Distinguish between **explicit mapping** and **dynamic mapping**, and understand the impact of the first document when Elasticsearch infers types automatically.
4. Explain why field types must be defined before ingesting many documents: avoiding incorrect searches, failed aggregations, inconsistent data, and having to reindex.
5. Create an index with proactive mapping, ingest data, inspect the actual mapping, test Query DSL, and check mistyped data.
6. Know how to evolve the schema as business requirements grow without overwriting or breaking data currently in use.

This lesson provides the foundation for analyzers, relevance scoring, aggregations, vector search, shard management, query optimization, security, backup, and Java/Spring Data Elasticsearch integration. The examples use the Elasticsearch REST API in Kibana Dev Tools syntax; detailed behavior of certain field types and settings may depend on the cluster version.

## 1. Mapping Is the Description of Field Structure and Processing

Consider a document sent to Elasticsearch:

```json
{
  "sku": "ES-001",
  "title": "Học Elasticsearch căn bản",
  "category": "search",
  "price_vnd": 250000,
  "in_stock": true,
  "published_at": "2026-09-10"
}
```

The JSON document states **what values are sent**. The **mapping** states **how Elasticsearch will interpret and process each field**. For example:

- `sku` is a product identifier: needs to preserve characters and match exactly → `keyword`.
- `title` is a book title: users want to search by words or phrases → `text` with an appropriate analyzer.
- `category` is a classification label: used for filtering/aggregation → `keyword`.
- `price_vnd` is an integer monetary amount: needs greater/less comparisons, sorting, and sum/average calculations → `long`.
- `in_stock` is a true/false status → `boolean`.
- `published_at` is the publication date: needs filtering by time → `date`.

An illustrative mapping excerpt:

```json
{
  "properties": {
    "sku": { "type": "keyword" },
    "title": { "type": "text" },
    "category": { "type": "keyword" },
    "price_vnd": { "type": "long" },
    "in_stock": { "type": "boolean" },
    "published_at": { "type": "date" }
  }
}
```

In real mappings, configurations may also include analyzers, multi-fields, normalizers, `index`, `doc_values`, `store`, `ignore_above`, and data-type-related parameters. In this introductory lesson, the most important thing is choosing **the right type for the intended meaning and expected queries**.

### 1.1. Mapping, Settings, and `_source` Are Not the Same Thing

| Component | What It Contains | Example |
|---|---|---|
| **Document / `_source`** | Business content sent and kept as source (per index configuration) | `"price_vnd": 250000` |
| **Mapping** | Field definitions and how values are processed for indexing/querying | `"price_vnd": {"type": "long"}` |
| **Index settings** | Operational parameters of the index, including primary/replica shards, refresh, and many other settings | `"number_of_shards": 1` |

When creating an Elasticsearch index, you can declare `settings` and `mappings` in the same request, but they control two different groups of functionality.

### 1.2. How Mapping Relates to Lucene

Elasticsearch builds on **Apache Lucene** to store and search within each shard. The field type determines which appropriate Lucene structures the data is placed into. For example:

- A `text` field passes through an analyzer to produce terms; the inverted index helps find documents containing those terms.
- A `keyword` field keeps a value meant for exact matching; it can have structures used for filtering, sorting, or aggregation.
- Numeric/date fields use index structures and doc values suitable for range queries, sorting, and statistics.
- `_source` helps retrieve the document content; it does not replace the search structures mentioned above.

```mermaid
flowchart TD
    D["JSON Document"] --> M["Mapping: select field type and properties"]
    M --> TX["text + analyzer: terms"]
    M --> KW["keyword: exact match value"]
    M --> NUM["number / date / boolean"]
    TX --> INV["Lucene inverted index"]
    KW --> INV
    KW --> DV["Doc values for sort/aggregation"]
    NUM --> PT["Data-type-appropriate structures, such as points"]
    NUM --> DV
    D --> SRC["_source used to retrieve JSON"]
```

The diagram illustrates the conceptual path; not every field has all structures, and each version/field type may use different detailed mechanisms.

## 2. Why Define Mapping **Before Ingesting Data**?

Elasticsearch can auto-generate mapping when encountering a new field, but inferring from a single value cannot know all the **business semantics** and the queries the application will need.

### 2.1. Strings Are Not Necessarily the Same Kind of Data With the Same Purpose

The following three values are all JSON strings:

```json
{
  "sku": "001234",
  "title": "Tối ưu truy vấn Elasticsearch",
  "published_at": "2026-09-10"
}
```

Yet they should be processed differently:

| Field | If Chosen Wrongly | Consequence |
|---|---|---|
| `sku` | Using an integer just because it only contains digits | May lose leading `0`s and process inappropriately for an identifier |
| `title` | Using only `keyword` | Lacks word analysis behavior like `text` for normal full-text search |
| `published_at` | Using `keyword` instead of `date` | Cannot leverage date semantics and time operations as intended |

**Principle:** order codes, phone numbers, postal codes, SKUs, and IDs are usually **identifiers**, even if they look numeric. They do not naturally need addition, subtraction, or averaging; choosing `keyword` is usually more appropriate.

### 2.2. Data Types Govern Which APIs Can Be Used

Suppose business requirements need the following:

| Requirement | Appropriate Mapping |
|---|---|
| Find books containing the words “Elasticsearch” and “Java” | `title: text` |
| Find exact SKU `ES-001` | `sku: keyword` |
| Filter books with `price_vnd` under 300,000 | `price_vnd: long` or an appropriate numeric type |
| Count books by group | `category: keyword` |
| Filter books published after a given date | `published_at: date` |
| Filter in-stock items | `in_stock: boolean` |

If all fields are treated as plain text, you may encounter sort/aggregation errors, semantically incorrect range conditions, or an inability to execute queries as designed.

### 2.3. Once a Field Has a Type, It Cannot Be Changed Arbitrarily

Suppose `price_vnd` was initially mapped as `text`; several million documents have been indexed. Later, the application needs to compute the average price and wants to change the field to `long`. Under normal circumstances, Elasticsearch **does not allow directly modifying an existing field's type** in a way that automatically converts old data.

The typical path is:

1. Build a **new index** with the correct mapping.
2. Normalize the source data, especially mistyped values.
3. **Reindex** the data (`_reindex` can be used when the source and permissions are appropriate).
4. Verify document count, queries, aggregations, and data integrity.
5. Switch the application to the new index, typically via an alias or a controlled cutover mechanism.

You can **add new fields** to an active mapping, but existing documents are not automatically re-indexed for every change. For example, adding a multi-field to an existing field does not make historical documents' values automatically appear in the new subfield; backfilling via update-by-query or reindex is needed as appropriate.

### 2.4. Avoiding Inconsistent Schemas Across Multiple Indices

In systems with daily/monthly indices or data streams, the same field name can appear with multiple types across backing indices if templates and mappings are not managed consistently. Queries/searches and Kibana data views across multiple indices may encounter a **field type conflict**.

Therefore, mapping should be designed as a **data contract** between the producer, Elasticsearch, and consumers (application APIs, BI dashboards, or Java clients).

## 3. Basic Field Types and How to Choose

### 3.1. `text`: Full-Text Search

`text` is typically used for sentences, titles, body content, and strings that users want to search by **words**. Elasticsearch uses an **analyzer** to turn text into tokens/terms at index time and in queries like `match`.

```json
"title": {
  "type": "text"
}
```

For example, the value `"Học Elasticsearch căn bản"` can produce terms after normalization and analysis. Specific word splitting depends on the analyzer; for Vietnamese, compound-word and tone-mark requirements need to be checked.

Common queries: `match`, `match_phrase`, bool queries with full-text conditions. Result ordering can be based on `_score` and a similarity such as BM25, depending on configuration.

**Note:** `text` does not have regular doc values for direct sorting/aggregation. If you need both full-text search and grouping/sorting by the whole title, create a `keyword` multi-field.

### 3.2. `keyword`: Exact Matching, Filtering, Grouping

`keyword` fits product codes, category labels, status codes, emails needing whole-value matching, or tags. Elasticsearch does not split `keyword` into multiple terms using a `text` analyzer.

```json
"sku": {
  "type": "keyword"
}
```

With `sku: "ES-001"`, a `term` query matching `"ES-001"` fits well. By default, `keyword` values are typically case-sensitive unless appropriate normalization is configured.

**Do not assume `keyword` is always the best choice for every string:** a long description using `keyword` will not support word-by-word search like `text`. Conversely, using `text` for an SKU can cause unwanted differences during tokenization.

### 3.3. Multi-Field: Same Value, Multiple Ways to Query

A common example:

```json
"title": {
  "type": "text",
  "fields": {
    "keyword": {
      "type": "keyword",
      "ignore_above": 256
    }
  }
}
```

- `title` is used for `match`.
- `title.keyword` is used for `term` (exact whole-string match), sorting, or `terms` aggregation when the value is indexed.
- `ignore_above` causes strings exceeding the configured threshold not to be indexed into the `keyword` subfield; the value can still remain in `_source`.

A multi-field is not an extra object in the source JSON. When sending a document, you only provide the `title` field; Elasticsearch creates the corresponding indexing representations for `title` and `title.keyword`.

### 3.4. Integers and Floating-Point Numbers

Common types: `byte`, `short`, `integer`, `long`, `float`, `double`, `scaled_float`. Choose based on value range, required precision, and computation needs.

| Data | Example | Recommendation |
|---|---|---|
| Stock quantity | `42` | `integer` if it fits the range |
| Price in VND stored as integer | `250000` | `long`, avoiding floating-point risks for integer currency units |
| Rating score with decimals | `4.75` | `float` or `double` depending on acceptable error |
| Quantity with fixed precision | `12.345` | Consider `scaled_float` if a scaling factor fits |

Monetary values across multiple currencies should have an explicit model: currency, smallest unit, conversion rules, and rounding rules. Choosing `long` does not automatically handle those accounting rules.

Elasticsearch can support **coercion** for certain types, but you should not rely on automatically converting the string `"250000"` into a number in production. Producers should send JSON with the proper types and explicit input validation.

### 3.5. `boolean` and `date`

`boolean` expresses true/false:

```json
"in_stock": {
  "type": "boolean"
}
```

Applications should send JSON boolean `true` or `false`, avoiding ambiguous string conventions like `"yes"`/`"no"`.

`date` is used to store/query points in time:

```json
"published_at": {
  "type": "date",
  "format": "strict_date_optional_time||epoch_millis"
}
```

- `"2026-09-10"` is an ISO date form acceptable under the format above.
- Some applications send timestamps with a timezone, such as `"2026-09-10T09:30:00+07:00"`.
- If using epoch milliseconds, be consistent with **millisecond units**; confusing them with epoch seconds causes wrong times.
- When analyzing daily reports, consider the timezone of queries and aggregations.

### 3.6. `object`, Arrays, and `nested`

A JSON document can contain an object:

```json
{
  "supplier": {
    "name": "Alpha",
    "country": "VN"
  }
}
```

Mapping can define the object and its subfields:

```json
"supplier": {
  "type": "object",
  "properties": {
    "name": { "type": "keyword" },
    "country": { "type": "keyword" }
  }
}
```

Elasticsearch supports **arrays of values** without a separate `array` field type: for example, `tags: ["java", "search"]` can use `type: keyword`. Values within the same array must be compatible with the declared field type; an empty array or one containing only `null` does not fully determine the field type under dynamic mapping.

Pay special attention to **arrays of objects**:

```json
{
  "offers": [
    { "seller": "A", "price": 100 },
    { "seller": "B", "price": 200 }
  ]
}
```

With a normal `object`, Elasticsearch can flatten values inside the array, causing a condition combining `seller = A` and `price = 200` to falsely match across object pairs (because the two values belong to different elements). If you need to preserve relationships between fields within **each array element**, consider `nested` and a `nested` query.

**Limitation:** `nested` creates additional hidden Lucene documents and has storage/query overhead; use it only when business semantics require it, not mechanically for every object.

### 3.7. Other Types Covered Later

- `geo_point`, `geo_shape`: coordinate/geographic data.
- `ip`: IP addresses; should not be treated as plain text strings if IP queries are needed.
- `flattened`: objects with many flexible keys where you do not want to create sub-mappings for each key; has limitations compared to explicitly typed mappings.
- `dense_vector`: embedding representations for similarity search; requires dimensions, similarity, and indexing method appropriate to the version, model, and goal.
- `alias` (field alias): provides an alternative name pointing to a field in certain cases, without changing the original type.

In this lesson, just remember: choose mapping from **query intent and data semantics**, not merely by looking at the shape of the input JSON.

## 4. Dynamic Mapping and Explicit Mapping

### 4.1. How Dynamic Mapping Works

When an index allows `dynamic`, Elasticsearch can automatically add new mappings for undeclared fields when the first document containing them is ingested.

For example, a new field with the value `"2026-09-10"` may be detected as `date` if date detection and matching formats are enabled. Plain strings can generate a `text` mapping with a `keyword` subfield under default dynamic mapping rules. JSON integers can be inferred as `long` and floating-point numbers as `float`; exact decisions depend on the version's mapping rules and dynamic templates.

**Key point:** dynamic mapping cannot read business intent. For the same value `"00123"`, the machine does not know whether it is a customer code that must preserve leading zeros or a quantity for arithmetic.

If documents have inconsistent value types, the first document can lock the mapping to one type, and later documents encounter parse errors or unwanted coercion.

### 4.2. `dynamic` Modes You Should Know

| Mode | Practical Meaning | When to Consider |
|---|---|---|
| `true` | Allows adding new field mappings when encountering data | Controlled data exploration, rapid prototyping |
| `false` | Undeclared fields are not added to mapping and generally not indexed; can still remain in `_source` | Want to keep the source payload but index only known fields |
| `strict` | Rejects documents with undeclared fields within the applicable mapping scope | Clear data contract, preventing unexpected fields |
| `runtime` | Can create dynamic runtime fields instead of indexing as regular fields | Situations needing flexibility with an understanding of query trade-offs |

Do not assume that every unknown field under `dynamic: false` will "disappear from the document": it usually remains in `_source` if enabled. Conversely, `dynamic: strict` can cause write operations to fail, so producers must stay synchronized with the schema and handle errors properly.

### 4.3. Explicit Mapping

Explicit mapping declares fields before indexing data. This approach is beneficial when:

- Data serves applications with a clear contract.
- Range queries, sorting, aggregations, and exact conditions are needed.
- There are numeric-string IDs, dates, or Vietnamese text.
- Field limits need control to avoid mapping explosion.
- Index templates are used to ensure subsequently created indices share a consistent schema.

A real-world system can combine explicit mapping for core fields and controlled dynamic templates for extensible data. Not every index needs `strict`, but schemas should be actively managed.

### 4.4. What Is a Dynamic Template?

**Dynamic templates** allow defining mapping rules for new fields based on field name or inferred data type. For example, an application wants every field whose name ends in `_code` to be mapped as `keyword` instead of the default string rule. This automates a **pre-designed rule**.

When using templates, test rule ordering, patterns, and real document types; an overly broad template can apply the wrong mapping to a field that does not match the business intent.

## 5. Workflow for Designing Mapping Before Ingest

### Step 1 — List Fields and Business Semantics

Write a data table before writing the JSON mapping:

| Field | Example Value | Business Role | Recommended Type |
|---|---|---|---|
| `sku` | `ES-001` | Product identifier | `keyword` |
| `title` | `Học Elasticsearch căn bản` | Word search, possibly title sorting | `text` + `keyword` subfield |
| `description` | `Lập chỉ mục document...` | Full-text search | `text` |
| `category` | `search` | Filter/aggregation | `keyword` |
| `price_vnd` | `250000` | Comparison and statistics | `long` |
| `stock` | `18` | Inventory count | `integer` |
| `in_stock` | `true` | True/false condition | `boolean` |
| `published_at` | `2026-09-10` | Time range query | `date` |
| `tags` | `["search", "java"]` | Multiple exact labels | `keyword` |
| `supplier.name` | `Alpha` | Object attribute | `object` containing `keyword` |

### Step 2 — List Read/Write Operations to Be Used

Design from real questions:

- User enters `"Elasticsearch"` in the search box → `match` on `title` or `description`.
- Customer filters `category = "search"` → `term` on `category.keyword` if category is text; better to define `category: keyword` directly.
- Customer selects max price 300,000 VND → `range` on `price_vnd`.
- Dashboard groups product count by category → `terms aggregation` on `category`.
- List sorted by price and newest date → doc values of `price_vnd` and `published_at`.

Working from use cases to mapping avoids the situation where "indexing works initially, then queries fail later."

### Step 3 — Decide Input Data Rules

Check:

1. Which fields are required at the business layer? Elasticsearch mapping **does not automatically replace all validation** of the application API.
2. Is `null` allowed? For many fields, `null` is not indexed as a normal searchable value, except for specific configurations like `null_value` on supported types.
3. What timezone and format do dates use?
4. What unit is used for money? Do leading zeros in ID strings need preservation?
5. Do objects/arrays have relationships that must be preserved via `nested`?
6. Should unknown fields be rejected, kept in `_source` without indexing, or allowed via controlled dynamic mapping?

### Step 4 — Create Mapping and Test With Small Data Before Bulk Ingest

Create a dedicated sample index, ingest a set of documents representing normal and boundary values (empty, null, accented characters, large numbers, different timezones). Verify `_mapping`, `_analyze`, `_count`, sorting, aggregations, and queries before using the Bulk API for large datasets.

### Step 5 — Manage Changes With Versions and Templates

When deploying, manage mappings like versioned configuration code. For multiple indices of the same kind, consider index templates. When changing types or analyzers alters how data is indexed, use a new index + reindex + testing + controlled alias switch. This is especially important when multiple services write data or across multiple environments.

## 6. Hands-On: Creating Explicit Mapping and Verifying

This lab uses **Kibana Dev Tools Console** (or an equivalent HTTP client with properly configured endpoint, TLS, and access permissions).

The illustrative index name is `es-lab-mapping-001`. Practice only on a dedicated index. Check before creating:

```http
HEAD /es-lab-mapping-001
```

If the index already exists, pick a new name and replace it consistently across all requests. Do not delete or overwrite indices containing other people's data.

### 6.1. Create the Index With Defined Mapping

```http
PUT /es-lab-mapping-001
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": { "type": "keyword" },
      "title": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "stock": { "type": "integer" },
      "in_stock": { "type": "boolean" },
      "published_at": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      },
      "tags": { "type": "keyword" },
      "supplier": {
        "type": "object",
        "properties": {
          "name": { "type": "keyword" },
          "country": { "type": "keyword" }
        }
      }
    }
  }
}
```

**Design intent:** `dynamic: "strict"` helps catch misspelled fields or unagreed new fields. `title` has two indexing representations; price, date, and stock fields suit typed queries. `supplier` contains explicitly named subfields.

The lab configures `number_of_replicas: 0` for easy single-node execution; this is not a production fault-tolerance recommendation.

Read the mapping:

```http
GET /es-lab-mapping-001/_mapping
GET /es-lab-mapping-001/_settings
```

Verify that `dynamic` and each field's type match the index creation request.

### 6.2. Ingest Three Valid Documents

```http
PUT /es-lab-mapping-001/_doc/p01?refresh=wait_for
{
  "sku": "ES-001",
  "title": "Học Elasticsearch căn bản",
  "description": "Lập chỉ mục và tìm kiếm dữ liệu document với Elasticsearch.",
  "category": "search",
  "price_vnd": 250000,
  "stock": 18,
  "in_stock": true,
  "published_at": "2026-09-10",
  "tags": ["search", "java"],
  "supplier": {
    "name": "Alpha",
    "country": "VN"
  }
}

PUT /es-lab-mapping-001/_doc/p02?refresh=wait_for
{
  "sku": "DB-002",
  "title": "SQL và cơ sở dữ liệu",
  "description": "Truy vấn quan hệ, tối ưu câu lệnh SQL.",
  "category": "database",
  "price_vnd": 180000,
  "stock": 0,
  "in_stock": false,
  "published_at": "2026-09-12",
  "tags": ["sql", "database"],
  "supplier": {
    "name": "Beta",
    "country": "VN"
  }
}

PUT /es-lab-mapping-001/_doc/p03?refresh=wait_for
{
  "sku": "ES-003",
  "title": "Elasticsearch thực hành với Java",
  "description": "Tìm kiếm toàn văn, aggregation và tích hợp Java.",
  "category": "search",
  "price_vnd": 390000,
  "stock": 7,
  "in_stock": true,
  "published_at": "2026-10-01",
  "tags": ["search", "java"],
  "supplier": {
    "name": "Alpha",
    "country": "VN"
  }
}
```

`refresh=wait_for` lets subsequent search requests see changes once the refresh completes. In the lab, separate commands make observation easy; in high-write-load systems, you should not default to waiting for refresh after every document.

Verify the count:

```http
GET /es-lab-mapping-001/_count
```

If the index is completely new and all three requests succeeded, `count` is expected to be **3**. Re-running `PUT` with the same `_id` updates the document with that ID rather than creating a new ID.

### 6.3. Test Full-Text Search on `text`

```http
GET /es-lab-mapping-001/_search
{
  "_source": ["sku", "title"],
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  }
}
```

Expected results include documents `p01` and `p03`. `match` uses the analyzer configured on `title`; with this data/field, the word “Elasticsearch” in both titles makes both documents match. `_score` should not be treated as a fixed value across all configurations and versions.

Inspect the analyzer in use:

```http
GET /es-lab-mapping-001/_analyze
{
  "field": "title",
  "text": "Học Elasticsearch căn bản"
}
```

The `tokens` response shows the terms after analysis. For Vietnamese, tokenization results also depend on the analyzer; this lesson does not yet require designing an analyzer optimized for compound words.

### 6.4. Test Exact Matching and Numeric Filtering

Search by SKU:

```http
GET /es-lab-mapping-001/_search
{
  "query": {
    "term": {
      "sku": "ES-001"
    }
  }
}
```

The expected result is `p01`. Since `sku` is `keyword`, the query fits the need for exact product-code matching.

Filter by category and price:

```http
GET /es-lab-mapping-001/_search
{
  "_source": ["sku", "price_vnd", "category"],
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ]
    }
  }
}
```

The expected result is only **`p01`**: `p03` belongs to category `search` but its price 390,000 is greater than 300,000; `p02` has a lower price but its category is `database`.

### 6.5. Test Sorting and Aggregation to See the Benefits of Mapping

Sort by price:

```http
GET /es-lab-mapping-001/_search
{
  "size": 3,
  "_source": ["sku", "price_vnd"],
  "query": { "match_all": {} },
  "sort": [
    { "price_vnd": "asc" }
  ]
}
```

Expected order: **`p02` → `p01` → `p03`** with corresponding prices 180,000, 250,000, and 390,000 VND.

Aggregation by category:

```http
GET /es-lab-mapping-001/_search
{
  "size": 0,
  "aggs": {
    "products_per_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
```

Expected logical result:

| `category` | `doc_count` |
|---|---:|
| `search` | 2 |
| `database` | 1 |

Because `category` is `keyword`, it is suitable for aggregation by full value. If you try sorting or terms aggregation directly on the `text` field `title`, Elasticsearch typically rejects it or requires fielddata; the right way in the lab mapping is to use `title.keyword` when full title values are needed.

### 6.6. Test Schema-Violating Documents — Expected Errors

**Scenario A: undeclared field.** With `dynamic: "strict"`, the following request is expected to **fail** because `color` is not in the mapping:

```http
PUT /es-lab-mapping-001/_doc/p99
{
  "sku": "ES-099",
  "title": "Sách demo",
  "category": "search",
  "price_vnd": 200000,
  "stock": 1,
  "in_stock": true,
  "published_at": "2026-09-15",
  "color": "blue"
}
```

Elasticsearch typically returns an error related to `strict_dynamic_mapping_exception` or the mapper upon detecting a disallowed field; exact messages/codes depend on the version.

**Scenario B: mistyped price.** A string that cannot be interpreted as an integer for `price_vnd: long` will cause a parse error:

```http
PUT /es-lab-mapping-001/_doc/p98
{
  "sku": "ES-098",
  "title": "Dữ liệu lỗi",
  "category": "search",
  "price_vnd": "khong-ro",
  "stock": 1,
  "in_stock": true,
  "published_at": "2026-09-15"
}
```

If both requests fail as expected, they do not add valid documents. Verify again:

```http
GET /es-lab-mapping-001/_count
```

The result remains **3** if the index only contained the three previous documents. The examples intentionally trigger errors to demonstrate schema protection; do not send mistyped requests in production data pipelines.

### 6.7. Adding a New Field to Mapping Without Changing Existing Fields

If business adds an integer rating label `ranking`, you can add a new field:

```http
PUT /es-lab-mapping-001/_mapping
{
  "properties": {
    "ranking": { "type": "integer" }
  }
}
```

The command adds a designed field to the existing mapping; `dynamic: strict` does not forbid using the new field once it has been declared.

Verify:

```http
GET /es-lab-mapping-001/_mapping
```

Existing documents `p01`, `p02`, and `p03` **do not automatically gain `ranking` in `_source`** just because the mapping added the field. If values are wanted on old data, documents must be updated/backfilled via an appropriate process.

**Do not try changing `price_vnd` from `long` to `text` in an existing index and expect data to convert in place.** That kind of change typically requires a new index/reindex.

## 7. When Mapping Needs to Change After Data Exists

### 7.1. What Can Usually Be Changed, and What Requires Reindexing?

| Need | Appropriate Handling | Key Consideration |
|---|---|---|
| Add a new, non-existent field | Update mapping with new `properties` | Old documents do not yet have values for the new field |
| Add a multi-field to an existing field | Can update mapping when supported | Old documents need updating/reindexing to populate the new subfield |
| Change `price_vnd` from `text` to `long` | Create a new index and reindex | Must transform data and check invalid values |
| Change the analyzer used to index `title` | Usually requires a new index and reindex if indexing changes | Old term structures are not automatically rewritten |
| Change number of replicas | Update index settings within cluster limits | This is a setting, not a field mapping change |
| Change number of primary shards | Use reindex/split/shrink when conditions are met | Cannot update directly via the mapping API |

An index receiving continuous queries/writes requires a planned migration process. When using `_reindex`, Elasticsearch reads data from the source index and creates documents in the destination index; it **does not automatically copy source mappings/settings** to the destination as you intend. The destination index should be created with the appropriate mapping beforehand.

### 7.2. Example Workflow for Migrating From Old to New Mapping

Suppose the old index is `catalog-v1` and needs a new price mapping for `catalog-v2`. Conceptual workflow:

```mermaid
flowchart LR
    OLD["catalog-v1: current data"] --> PREP["Verify schema, normalize values"]
    PREP --> NEW["Create catalog-v2 with correct mapping"]
    NEW --> COPY["Reindex / ingest into catalog-v2"]
    COPY --> QA["Check count, queries, sort, aggregation"]
    QA --> CUT["Switch alias / application in a controlled manner"]
```

Note on continuous writes: running `_reindex` once may not include changes occurring during migration. Real systems need a synchronization plan or write pause/routing to ensure destination data is complete before cutover.

## 8. Common Mapping Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Making `sku` or phone numbers numeric | Loses leading zeros, breaks identifier semantics | Use `keyword` and input validation |
| Using only `text` for fields needing aggregation | Sort/terms aggregation hits fielddata issues | Use `keyword` or multi-field |
| Using `keyword` for long descriptions | Word-by-word search does not work as expected | Use `text` with an appropriate analyzer |
| Using `keyword` for prices or dates | Typed queries/time aggregations miss intent | Use number/date |
| Trusting dynamic mapping to understand data semantics | Type gets locked by the first document | Explicit mapping and sample data testing |
| Using `object` for arrays of objects needing per-element correlation | Combined field conditions can match wrong elements | Consider `nested` + nested query |
| Enabling dynamic on data with many uncontrolled keys | Mapping explosion, metadata/heap growth | Limit fields, use templates/`flattened` when appropriate |
| Not defining null/missing rules | Filtering, inventory, and reporting logic become inconsistent | Define explicit absence conventions and validation |
| Changing field type post-ingest via `PUT _mapping` | Elasticsearch disallows direct type conversion | Create a new index and reindex |
| Treating mapping as complete business validation | Data can still violate business rules | Validate at source/API and check during ingest |
| Lacking template management across indices | Same field name has different types; cross-index queries fail | Version mappings and index templates |

### 8.1. Which APIs to Diagnose With?

| Symptom | API to Check | Question to Answer |
|---|---|---|
| `term` query for product code fails | `GET /index/_mapping` and `GET /index/_doc/id` | Is the field `text` or `keyword`? Is the source value right? |
| `match` cannot find a word | `GET /index/_analyze`, `GET /index/_mapping` | Does the analyzer produce the expected terms? |
| Sort/aggregation error | `GET /index/_mapping` | Does the field have an appropriate type and doc values? |
| Bulk has some failed documents | `_bulk` response: `errors` and `items[].error` | Which field failed parsing, which document was rejected? |
| Newly written data not visible in `_search` | `_refresh` and check index/routing | Is it simply not refreshed yet? |
| New field missing from old documents | `GET /index/_mapping` and `_source` | Was mapping added without updating old data? |
| Multiple indices share field name with different types | Mappings of related indices and field caps API | Do schemas need alignment and reindexing? |

## 9. Self-Check Questions

1. How do mapping and `_source` differ? Why does Elasticsearch need both?
2. Should `customer_code: "000123"` use `keyword` or `long`? Explain.
3. Why is `title: text` suitable for full-text search while `title.keyword` is suitable for sorting/aggregating by whole title?
4. If the first document sends `price_vnd: "250000"` as a string under dynamic mapping, what can happen later when range filtering is needed?
5. With `dynamic: strict`, what happens if a client writes an undeclared field `color`?
6. With `dynamic: false`, is an undeclared field guaranteed to disappear from `_source`?
7. What is the difference between an `object` field containing one object and an array of objects needing per-element correlated queries?
8. If millions of documents have been indexed with `price_vnd: text`, can you simply send `PUT _mapping` to change it to `long`? What workflow do you need?
9. In the lab, which document does the filter query `category = search` and `price_vnd <= 300000` return?
10. In the lab, after adding `ranking` to the mapping, does `p01` automatically receive a `ranking` value?
11. What types of queries do `stock`, `price_vnd`, and `published_at` need, and what role does mapping play?
12. Why must templates/mappings be synchronized across time-based indices in the same system?

**Suggested Answers:**

1. Mapping describes how Elasticsearch processes fields; `_source` retains document content when enabled.
2. `keyword`, because it is an identifier needing leading zeros preserved and exact matching.
3. `text` is analyzed into terms; `keyword` preserves the whole value for grouping/sorting.
4. Dynamic mapping may lock the field as a string type, causing range queries to lack numeric semantics or causing mapping issues.
5. The request is rejected because the field is undeclared within the strict scope.
6. No; the field can still remain in `_source` even though it is not added to the mapping/indexed.
7. A flat array of objects can lose per-element correlation; use `nested` when querying multiple fields simultaneously within the same element.
8. No. You need to create a new index with the proper mapping, normalize data, reindex, verify, and switch the application.
9. Only `p01`.
10. No; mapping does not automatically backfill values into historical data.
11. Numeric range/sort/aggregation and date filter/histogram; mapping ensures these operations use the right data structures.
12. To avoid field type conflicts and ensure cross-index queries behave consistently.

## 10. Takeaways and Connection to the Next Lesson

**Mapping is the technical contract for each field:** what the field name is, what type it has, and by which mechanism it is indexed and read back. **Choosing data types before ingesting** prevents Elasticsearch from inadvertently deciding the schema in place of business logic, reduces search errors, and saves reindexing costs once data grows large.

When building applications with **Java or Spring Data Elasticsearch**, keep mappings and DTO/entity data types consistent; application code should send proper JSON types. For **Query DSL, relevance scoring, and aggregations**, mapping determines which searches and statistics are meaningful. For **vector search**, you will have to define suitable vector structures; for **shard management, query optimization, security, and backups**, mapping is also part of data design that must be versioned and verified across the index lifecycle.
