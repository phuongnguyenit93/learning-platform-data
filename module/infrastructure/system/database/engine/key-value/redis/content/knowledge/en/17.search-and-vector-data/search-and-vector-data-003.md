# FT.CREATE, Key Prefixes, and Field Declarations

Redis is commonly introduced as a key-value database: once you know a key, reading or updating it is fast using commands like `GET`, `HGET`, and `HSET`. However, many applications need to search **by content or attributes**: products whose names contain "Redis", prices below a threshold, category "books", stores near a location, or documents whose embeddings resemble a question. In those cases, reading keys one by one and filtering in Java no longer scales for large datasets.

**Redis Search** provides search indexes (*search index*) over Redis Hash or JSON documents. The **`FT.CREATE`** command declares an index, selects **which keys are included** using `ON` and `PREFIX`, and describes **how fields are indexed** using `SCHEMA`. This is the foundational step before using `FT.SEARCH`, `FT.AGGREGATE`, or vector queries.

This lesson belongs to the **Search and Vector** chapter in the Redis module. The goal is not to memorize every query language feature, but to design an index properly: data scope, field types, aliases, search/sort capabilities, HASH/JSON specifics, and controlling initialization, schema changes, and monitoring.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the difference between **source data** (Redis Hash/JSON) and a **search index**.
- Write a complete `FT.CREATE ... ON HASH PREFIX ... SCHEMA ...` command.
- Understand `PREFIX 1`, `PREFIX 2`, unintended prefix matches, and why prefixes are **not wildcards/regex**.
- Choose `TEXT`, `TAG`, `NUMERIC`, `GEO`, and `VECTOR` based on query needs.
- Declare `SORTABLE`, `WEIGHT`, `SEPARATOR`, `NOINDEX`, `AS`, and version-appropriate options.
- Distinguish Hash field names from JSONPath expressions and aliases in JSON documents.
- Inspect indexes with `FT.INFO`, `FT.SEARCH`, handle initial scans, and troubleshoot indexing errors.
- Design suitable indexes for Java applications using Redis as a cache, lookup index, or search store.

## 2. Mental Model: Source Documents and Search Indexes

Example of a product stored as a Redis Hash:

```redis
HSET demo:catalog:product:101 title "Redis Practical Guide" category "books,technology" price 299000 stock 12 status active
```

And another product:

```redis
HSET demo:catalog:product:102 title "Java Backend Handbook" category "books,java" price 450000 stock 8 status active
```

Each Hash is a **document** to Redis Search. When declaring a schema:

```redis
FT.CREATE idx:demo:products ON HASH PREFIX 1 "demo:catalog:product:" SCHEMA title TEXT category TAG SEPARATOR "," price NUMERIC SORTABLE stock NUMERIC status TAG
```

Redis Search can index the fields of Hashes whose names start with `demo:catalog:product:`. When calling:

```redis
FT.SEARCH idx:demo:products "@category:{books}"
```

the search engine looks up the **index**, rather than iterating over Redis keys via `KEYS` or `SCAN` followed by `HGET` in the application.

```mermaid
flowchart LR
    A["Hash: demo:catalog:product:101"] --> I["Index idx:demo:products"]
    B["Hash: demo:catalog:product:102"] --> I
    C["Hash: demo:other:101"] -.->|"Prefix mismatch"| X["Not indexed"]
    I --> Q["FT.SEARCH: TEXT / TAG / NUMERIC"]
    Q --> R["IDs and attributes of matching documents"]
```

Components to distinguish:

| Component | Example | Role |
| --- | --- | --- |
| **Redis key** | `demo:catalog:product:101` | Identifies the source document |
| **Storage type** | `HASH` or `JSON` | Determines how Redis reads source data |
| **Index name** | `idx:demo:products` | Identifies the schema and search structures |
| **Key prefix** | `demo:catalog:product:` | Selects the set of monitored keys |
| **Source field** | `price`, `title` | Where values are read from the document |
| **Indexed field / alias** | `price`, `title` | Name used in queries |
| **Field type** | `NUMERIC`, `TEXT` | How values are analyzed and indexed |

**An index is not a new Redis Hash holding a simple copy of fields.** Redis Search maintains dedicated index structures that carry memory overhead and update costs. Source data continues to be stored and updated via `HSET` or `JSON.SET` according to the document type.

## 3. Environment Prerequisites Before Using FT.CREATE

`FT.CREATE`, `FT.SEARCH`, and `FT.INFO` belong to **Redis Search** capabilities, not the basic String/Hash commands present in every older Redis build.

- **Redis Open Source 8.x** includes integrated search and query capabilities depending on configuration/distribution.
- In **Redis Stack** or Redis 7.x environments, Redis Search is typically provided via the RediSearch module and JSON data via RedisJSON.
- On managed Redis services, Search/JSON support depends on version, product, and service tier configuration.

Verify support on the **actual server the application connects to**:

```redis
PING
INFO server
COMMAND INFO FT.CREATE
```

On module-based systems, you can also check:

```redis
MODULE LIST
```

However, **do not treat an empty `MODULE LIST` as definitive proof that Search is unavailable** on Redis builds with integrated Search features. If `FT.CREATE` returns `unknown command`, inspect the server/distribution, ACL permissions, and Search deployment; do not assume a syntax error right away.

The hands-on examples require a Redis instance with Search support. Commands are meant to be run in a **private test environment**, never against production data.

## 4. FT.CREATE Syntax from Outside In

A minimal template:

```redis
FT.CREATE index_name ON HASH PREFIX 1 "prefix:" SCHEMA field1 TEXT field2 TAG field3 NUMERIC
```

A generalized template with additional options:

```text
FT.CREATE <index_name>
  [ON HASH | ON JSON]
  [PREFIX <count> <prefix-1> ... <prefix-n>]
  [FILTER <expression>]
  [LANGUAGE <language>]
  [SKIPINITIALSCAN]
  SCHEMA
    <source-field> [AS <alias>] <field-type> [field-options...]
    ...
```

The block above illustrates structure; **do not type literal `<...>` or `[...]` brackets** in `redis-cli`. In standard Redis CLI, place the entire command on one line or use line continuations matching your shell's syntax.

### 4.1. Index Name Is Not the Prefix

Example:

```redis
FT.CREATE idx:shop:products ON HASH PREFIX 1 "shop:product:" SCHEMA name TEXT
```

`idx:shop:products` is the **index name**; `shop:product:` is the **Redis key selection condition**. Naming the index identically to the prefix does not turn it into a document-holding key, and naming it differently does not alter the source Hashes.

### 4.2. ON HASH and ON JSON

- `ON HASH`: indexes Redis **Hash** keys, typically reading fields directly by name.
- `ON JSON`: indexes **JSON** documents, using JSONPath to extract values.
- If `ON` is omitted, the default behavior of `FT.CREATE` is **HASH**.

Example:

```redis
FT.CREATE idx:shop:hash-products ON HASH PREFIX 1 "shop:product:" SCHEMA title TEXT
FT.CREATE idx:shop:json-products ON JSON PREFIX 1 "shop:json-product:" SCHEMA $.title AS title TEXT
```

These are two **distinct** indexes. A JSON document will not automatically be indexed by an index declared `ON HASH` just because its key matches the prefix; likewise, a Hash will not be processed as a JSON document by an `ON JSON` index.

### 4.3. SCHEMA Is Mandatory

`SCHEMA` describes which fields are indexed and how they behave. A key matching `PREFIX` **does not mean every field in the document becomes searchable under Search syntax**.

Example:

```redis
FT.CREATE idx:shop:thin ON HASH PREFIX 1 "shop:product:" SCHEMA title TEXT price NUMERIC
```

If a Hash also has a `privateNotes` field, it does not automatically become a searchable field just because the Hash is indexed. When defining schemas, **choose only the fields actually needed for filtering, searching, and ranking**, rather than indexing every attribute for "convenience."

## 5. PREFIX: Selecting Keys by Name

`PREFIX` limits the set of documents monitored by Redis Search. Syntax:

```text
PREFIX <number-of-prefixes> <prefix-1> ... <prefix-n>
```

Example:

```redis
FT.CREATE idx:catalog ON HASH PREFIX 1 "catalog:product:" SCHEMA title TEXT
```

Matching keys:

```text
catalog:product:101
catalog:product:102
catalog:product:sku-A
```

**Non-matching** keys:

```text
catalog:category:101
cart:product:101
other:catalog:product:101
```

### 5.1. PREFIX Is Not a Glob/Regex

`PREFIX 1 "catalog:product:"` means **keys starting with that exact string**. Do not write:

```redis
FT.CREATE idx:wrong ON HASH PREFIX 1 "catalog:product:*" SCHEMA title TEXT
```

expecting `*` to act as a wildcard matching all products. In `PREFIX`, Redis checks literal string prefixes, not `SCAN`-style glob `MATCH` patterns.

Another mistake:

```redis
FT.CREATE idx:too-wide ON HASH PREFIX 1 "catalog:product" SCHEMA title TEXT
```

This string can also match `catalog:products:summary` or `catalog:productReviews:1`. If keys follow `catalog:product:<id>`, include the trailing delimiter `catalog:product:` to avoid unintended collisions.

### 5.2. Multiple Prefixes: COUNT Counts the Strings

To have a single index track both products and services with compatible schemas:

```redis
FT.CREATE idx:catalog:all ON HASH PREFIX 2 "catalog:product:" "catalog:service:" SCHEMA title TEXT category TAG
```

`PREFIX 2` means **two prefix strings follow**. Common mistakes:

- Declaring `PREFIX 1` while passing two prefixes expecting both to apply.
- Declaring `PREFIX 2` while passing only one prefix.
- Thinking `PREFIX 2` means 2 documents or scanning only 2 keys.

Prefixes are an **OR condition on key names**, not a join relationship across Hashes. When combining multiple entity types into one index, ensure `title`/`category` semantics remain compatible and results can be distinguished by document type.

### 5.3. What If PREFIX Is Omitted?

In `FT.CREATE`, `PREFIX` is optional; when omitted, the default scope is **all keys (`*`)** matching the declared document type. This is a dangerous choice in shared databases:

- The index can ingest unrelated Hashes/JSONs.
- Index creation has to inspect far more keys.
- Documents with colliding field names but different semantics may be indexed unexpectedly.
- Memory and update costs increase with a larger document set.

**Declare PREFIX explicitly** in environments with multiple modules, tenants, or entity types.

### 5.4. Prefix Is a Data-Lookup Rule, Not Access Control

`PREFIX "tenant:42:"` restricts the index to looking at matching keys. It **does not replace** ACLs, user authentication, API tenant checks, or data isolation measures.

Applications must not allow users to freely pick index names or alter prefixes to read another tenant's documents. If multi-tenant data has privacy requirements, design ACLs, databases, schemas, and access control layers aligned with real trust boundaries.

### 5.5. PREFIX with Redis Cluster

Keys are distributed by hash slot in Redis Cluster, whereas prefixes are logical conditions for indexing documents. **Same prefix does not mean same slot**. Do not arbitrarily add `{...}` hash tags to force all products into one slot, as that can create hotspots; hash tag choices should come from multi-key operation needs and load distribution planning.

## 6. SCHEMA: Declaring Sources, Aliases, and Field Types

In the declaration:

```text
<source-field> [AS <search-field-name>] <type> [options]
```

we have three concepts:

| Component | HASH | JSON |
| --- | --- | --- |
| Source field | Hash field name, e.g. `title` | JSONPath, e.g. `$.details.title` |
| Alias | Optional if using the exact field name | Recommended `AS title` for clean queries |
| Type | `TEXT`, `TAG`, `NUMERIC`, `GEO`, `VECTOR`… | Same type family, with JSON mapping rules |

Hash example:

```redis
FT.CREATE idx:books:hash ON HASH PREFIX 1 "books:hash:" SCHEMA title TEXT author TAG price NUMERIC
```

JSON example with nested fields:

```redis
FT.CREATE idx:books:json ON JSON PREFIX 1 "books:json:" SCHEMA $.book.title AS title TEXT $.book.author AS author TAG $.price AS price NUMERIC
```

With JSON, `$.book.title` is the extraction path; `title` after `AS` is the logical field name used in queries, such as `@title:Redis`. Do not use raw JSONPath expressions inconsistently when the application standardizes queries on logical names.

### 6.1. One Source Field Can Be Indexed Two Ways

Suppose `sku` sometimes needs keyword search and sometimes exact matching. Redis Search lets you declare the same source field with different aliases:

```redis
FT.CREATE idx:sku ON HASH PREFIX 1 "demo:sku:" SCHEMA sku AS sku_text TEXT sku AS sku_exact TAG
```

Then:

```redis
FT.SEARCH idx:sku "@sku_exact:{ABC-123}"
```

For codes containing special characters in TAG queries, apply escaping rules or use a client/query builder suited to your dialect. The example above illustrates **aliases and query types**, not a parser handling arbitrary product codes with spaces, brackets, or special symbols.

Indexing a field twice costs more memory/updates than indexing once, so apply it only when query patterns genuinely require both.

### 6.2. Can Undeclared Fields Be Queried?

If a schema only has `title TEXT` and `price NUMERIC`, while the Hash also has `brand`, the application can still read the Hash with `HGET`. However, do not assume Redis Search will allow filtering `@brand` like an indexed field.

Rule of thumb: **fields stored in the document** and **fields declared in the search schema** are two distinct sets.

## 7. TEXT: Word and Language Search

`TEXT` is intended for data queried by **keywords, tokens, and language processing**:

```redis
FT.CREATE idx:articles ON HASH PREFIX 1 "demo:article:" SCHEMA title TEXT WEIGHT 3.0 body TEXT
```

Example:

```redis
HSET demo:article:1 title "Redis Search Tutorial" body "Learn how to index text fields"
FT.SEARCH idx:articles "@title:Redis"
```

Common options:

| Option | Meaning | Notes |
| --- | --- | --- |
| `TEXT` | Tokenizes content for full-text search | Not exact full-ID equality by default |
| `WEIGHT 3.0` | Boosts field weight in relevance scoring | Does not guarantee final rank in every query |
| `NOSTEM` | Disables stemming on the field | Useful when content must not be reduced to root words |
| `SORTABLE` | Optimizes field for `SORTBY` | Increases memory usage |
| `WITHSUFFIXTRIE` | Optimizes suffix/substring queries where supported | Trades off memory and limits on other fields |

### 7.1. How Does TEXT Differ from TAG?

If `title` has value `"Redis Search Tutorial"`, full-text query `@title:Redis` can match by token. But if `sku` has value `"RJ-2026-A"`, what is usually needed is **exact code matching**, not tokenization and stemming as natural prose. For SKUs, statuses, type codes, and namespaces, `TAG` is usually more suitable.

### 7.2. Notes for Vietnamese Content

Redis Search has a list of **supported languages/stemmers depending on version**. Do not blindly set:

```text
LANGUAGE vietnamese
```

if your server does not support that language. Vietnamese tokenization (multi-syllable compound words, diacritics, Unicode normalization, unaccented search) may require an application-level normalization or text analysis strategy.

Test directly with real Vietnamese phrases like "bộ nhớ đệm", "cấu hình", "hệ thống", clear Unicode rules, and explicit search quality goals rather than assuming from English examples that the tokenizer handles every language properly.

## 8. TAG: Categorization and Exact Matching

`TAG` is intended for values such as:

- Statuses: `active`, `archived`, `pending`.
- Categories: `books`, `technology`.
- Code-like IDs: `sku-001`.
- Tenants or business labels (alongside separate access controls).

Example:

```redis
FT.CREATE idx:demo:tags ON HASH PREFIX 1 "demo:tagged:" SCHEMA title TEXT category TAG SEPARATOR "," status TAG
HSET demo:tagged:1 title "Redis Handbook" category "books,technology" status active
FT.SEARCH idx:demo:tags "@category:{books}"
FT.SEARCH idx:demo:tags "@status:{active}"
```

### 8.1. SEPARATOR for Hash

For TAG fields in a Redis Hash, the default tag separator is a **comma** (`,`). Example:

```text
category = "books,technology"
→ Two tags: books and technology
```

To use a semicolon:

```redis
FT.CREATE idx:demo:semi ON HASH PREFIX 1 "demo:semi:" SCHEMA categories TAG SEPARATOR ";"
HSET demo:semi:1 categories "books;technology"
```

The `SEPARATOR` parameter takes a single character. Do not change the separator only when writing data while forgetting to update the schema; Redis Search may treat the entire string as a single tag.

### 8.2. CASESENSITIVE

By default, TAGs are typically normalized for case-insensitive matching. `CASESENSITIVE` enforces case distinction, suitable for systems where `ABC` and `abc` are two distinct identifiers.

```redis
FT.CREATE idx:demo:case ON HASH PREFIX 1 "demo:case:" SCHEMA code TAG CASESENSITIVE
```

Before enabling it, understand data sources and query builders: inconsistent casing across services can cause documents not to be found as intended.

### 8.3. TAG Does Not Replace Validation

`TAG` does not enforce that values belong to an approved enum. An application can store `status="unknown"`; Redis indexes whatever content is sent and does not reject invalid business states.

Moreover, TAG has special query syntax for spaces, brackets, hyphens, and separators. In production, use a query API with proper escaping/parameterization rather than directly concatenating user-entered strings into `FT.SEARCH`.

## 9. NUMERIC: Range Filtering and Sorting

`NUMERIC` serves numeric attributes like price, quantity, publication year, and epoch timestamps:

```redis
FT.CREATE idx:demo:prices ON HASH PREFIX 1 "demo:price:" SCHEMA title TEXT price NUMERIC SORTABLE stock NUMERIC
HSET demo:price:1 title "Java Guide" price 250000 stock 3
HSET demo:price:2 title "Redis Guide" price 320000 stock 0
FT.SEARCH idx:demo:prices "@price:[200000 300000]"
```

The query above filters documents with `price` in [200,000, 300,000]. Unlike TEXT, NUMERIC does not tokenize words. If a Hash contains `price="two-hundred"`, numeric indexing may fail or the document may not index as expected; inspect `FT.INFO` and source data.

### 9.1. Use SORTABLE Only When Needed

`SORTABLE` optimizes queries that sort by field value:

```redis
FT.SEARCH idx:demo:prices "*" SORTBY price ASC LIMIT 0 10
```

Costs:

- The index must store additional sorting data.
- With many documents, unnecessary `SORTABLE` fields increase memory usage.
- Numeric sorting differs from string sorting: `"100"` and `"20"` in lexicographical order do not reflect `100 > 20`.

If an application represents prices in the smallest currency unit, store `priceMinor` as an integer within an accurately representable range; use `NUMERIC` for range filtering and rely on exact decimal types in the source system for financial transactions.

### 9.2. Empty or Missing Fields

Do not conflate:

- Field completely **absent**.
- Field present with an **empty** string.
- Field containing **non-NUMERIC** content.
- Field with numeric value `0`.

Redis Search does not index all of these states by default. Versions supporting `INDEXMISSING`/`INDEXEMPTY` provide specific options to query missing/empty fields. If business logic requires a "no price yet" state, define the schema, data, and queries explicitly rather than assuming an empty string equals price 0.

## 10. GEO: Location Fields in Search vs. GEOADD

Redis Search provides the `GEO` field type for geographic radius queries. For Hash documents, values are typically **"longitude,latitude" strings**:

```redis
FT.CREATE idx:demo:locations ON HASH PREFIX 1 "demo:shop:" SCHEMA name TEXT location GEO
HSET demo:shop:1 name "Store A" location "106.700,10.800"
FT.SEARCH idx:demo:locations "@location:[106.700 10.800 5 km]"
```

Meaning:

- String `"106.700,10.800"` in Hash: **longitude first, latitude second**.
- Query `@location:[106.700 10.800 5 km]`: finds documents within a 5 km radius under Redis Search syntax.
- Do not pass `"10.800,106.700"` if your upstream source uses latitude/longitude order.

### 10.1. GEO in FT.CREATE vs. Redis GEO Commands

| Mechanism | Source Data | Write Command | Query Method |
| --- | --- | --- | --- |
| Classic Redis GEO | Sorted Set storing geohash scores | `GEOADD` | `GEOSEARCH`, `GEODIST` |
| Redis Search GEO field | HASH/JSON field | `FT.CREATE ... SCHEMA location GEO` then write docs | `FT.SEARCH ... @location:[...]` |

Both mechanisms serve related goals, but they are not two names for the same command. A GEO field in a search schema does not cause Redis to automatically call `GEOADD` on another ZSet.

## 11. VECTOR: Declaring Vectors in SCHEMA

A `VECTOR` field indexes **embeddings** of text, images, or other objects to serve *nearest-neighbor* and hybrid queries. `FT.CREATE` itself **does not generate embeddings from content**: an ML model/embedding service or application must produce the vectors and write them in the proper format to Redis.

Example document with a 4-dimensional embedding:

```text
documentId: 101
title: "Redis search concepts"
embedding: [0.12, -0.31, 0.07, 0.91]
```

### 11.1. General Structure

```text
<field> VECTOR <algorithm> <attribute-count>
    TYPE <data-type>
    DIM <dimensions>
    DISTANCE_METRIC <metric>
    [more-attributes...]
```

Example with `FLAT` algorithm and 4-dimensional vector:

```redis
FT.CREATE idx:demo:vector ON HASH PREFIX 1 "demo:vector:doc:" SCHEMA title TEXT embedding VECTOR FLAT 6 TYPE FLOAT32 DIM 4 DISTANCE_METRIC COSINE
```

Explanation:

| Component | Value | Meaning |
| --- | --- | --- |
| `embedding` | Field name | Where to read the vector in the document |
| `VECTOR` | Field type | Used for vector similarity queries |
| `FLAT` | Algorithm | Exact search over candidate vectors |
| `6` | Count of attribute tokens following | Three name-value pairs, **not 6 dimensions** |
| `TYPE FLOAT32` | Vector element type | Each component is a 32-bit float |
| `DIM 4` | Vector dimensionality | Every vector must have exactly 4 elements |
| `DISTANCE_METRIC COSINE` | Metric | Closeness/distance based on cosine distance |

A common mistake is thinking `VECTOR FLAT 6` means "6-dimensional vector." **The number 6 counts paired attributes**, while dimensionality is determined by `DIM`.

Common distance metrics include `L2`, `IP`, and `COSINE`. You must use the same definition when creating the index and when generating/querying embeddings. Changing the metric can alter result rankings and application relevance.

### 11.2. FLAT vs. HNSW

| Algorithm | Characteristics | When to Consider |
| --- | --- | --- |
| `FLAT` | Exact search over indexed vectors | Small/medium datasets, exact match quality needed, testing |
| `HNSW` | Graph-based approximate nearest neighbors | Large datasets, prioritizing latency/speed at the expense of memory and recall |

HNSW example:

```redis
FT.CREATE idx:demo:hnsw ON HASH PREFIX 1 "demo:hnsw:doc:" SCHEMA title TEXT embedding VECTOR HNSW 10 TYPE FLOAT32 DIM 384 DISTANCE_METRIC COSINE M 16 EF_CONSTRUCTION 200
```

Here `10` represents **five parameter pairs**: `TYPE`, `DIM`, `DISTANCE_METRIC`, `M`, and `EF_CONSTRUCTION`. `M`/`EF_CONSTRUCTION` are algorithm parameters affecting memory, index build time, and search quality. Do not copy HNSW settings blindly to every workload without evaluating dataset size, recall, latency, and memory.

Other algorithms or vector data types (such as compressed vector mechanisms and SVS-VAMANA on supported versions) may appear in newer Redis releases; verify the capabilities of the **actual server**. This lesson focuses on foundational schema forms and does not assume every version supports the same option set.

### 11.3. HASH and JSON Store Embeddings Differently

With `ON HASH`, `FLOAT32` vectors are typically sent as **binary blobs** containing floating-point components in the format/endianness required by Redis Search; you cannot write:

```redis
HSET demo:vector:doc:1 embedding "0.12,-0.31,0.07,0.91"
```

and assume Redis Search will parse the CSV string into four floats. That string is not a valid FLOAT32 blob. Java clients need a codec/serializer packing `float[]` into bytes with the right order, width, and endianness.

With `ON JSON` on supported versions, a JSON numeric array can be indexed:

```redis
FT.CREATE idx:demo:json-vectors ON JSON PREFIX 1 "demo:json-vector:" SCHEMA $.title AS title TEXT $.embedding AS embedding VECTOR FLAT 6 TYPE FLOAT32 DIM 4 DISTANCE_METRIC COSINE
JSON.SET demo:json-vector:1 $ '{"title":"Redis search concepts","embedding":[0.12,-0.31,0.07,0.91]}'
```

Declaring `DIM 4` requires every indexed vector to have exactly four elements. For a 384-dimensional embedding model, the schema must specify `DIM 384` and actual data must also have 384 elements. Never mix embeddings from different models into the same field just because they are numeric arrays.

### 11.4. VECTOR Fields Are Not Security or Semantic Verification Features

Redis Search can find nearby vectors, but it cannot verify whether an embedding was generated by the right model, whether the data is authorized for access, or whether the content is safe/accurate. For RAG or internal document search, always enforce document permissions when building indexes and before returning results; prefixes are not security boundaries.

## 12. ON JSON: JSONPath and AS Aliases

Unlike flat Redis Hashes, JSON documents can contain nested objects or arrays:

```json
{
  "sku": "BK-101",
  "title": "Redis Search Essentials",
  "details": {
    "price": 299000,
    "stock": 12
  },
  "tags": ["books", "redis"]
}
```

Redis Search does not automatically index every node in a JSON tree. You must explicitly specify JSONPaths and aliases:

```redis
FT.CREATE idx:demo:json-catalog ON JSON PREFIX 1 "demo:json-catalog:" SCHEMA $.sku AS sku TAG $.title AS title TEXT $.details.price AS price NUMERIC SORTABLE $.details.stock AS stock NUMERIC $.tags AS tags TAG
```

Then:

```redis
JSON.SET demo:json-catalog:101 $ '{"sku":"BK-101","title":"Redis Search Essentials","details":{"price":299000,"stock":12},"tags":["books","redis"]}'
FT.SEARCH idx:demo:json-catalog "@tags:{redis}"
FT.SEARCH idx:demo:json-catalog "@price:[0 300000]"
```

In the schema:

- `$.sku` is the path to `sku` in JSON; its alias is `sku`.
- `$.details.price` is a nested path; alias `price` makes queries shorter.
- `$.tags` points to the tags array; array mapping rules are defined by Redis Search per field type and version.
- `ON JSON` requires the corresponding RedisJSON capability.

### 12.1. When to Use `$.tags` vs. `$.tags[*]`?

JSONPath can target **the whole array** or **elements inside the array**. Support and interpretation depend on field type:

- `TAG` can often work with JSON string arrays.
- `TEXT` can index text extracted from multiple positions according to engine rules.
- `VECTOR` usually expects a numeric array of fixed `DIM`.
- `NUMERIC` may require targeting the exact path to the number to index.

Do not write every JSONPath as `$.field[*]` out of habit. Test with real data and consult Redis Search JSON mapping documentation, especially when a path can match multiple values or contain `null`.

### 12.2. HASH or JSON for Search?

| Criterion | HASH | JSON |
| --- | --- | --- |
| Structure | Flat field-value | Nested objects/arrays |
| Source field declaration | Field name, e.g. `price` | JSONPath, e.g. `$.details.price` |
| Vector values | Binary blob for HASH | Can use JSON numeric array |
| Data writes | `HSET`, `HDEL` | `JSON.SET`, RedisJSON commands |
| Nested access | Usually manually encoded/flattened | More natural |
| Design focus | Compact flat model, field updates | Structured documents, nested data |

Choose a storage format based on **source data structure, update patterns, and client ecosystem**, not because JSON values all become searchable automatically. Both types require proper schemas and prefixes.

## 13. Field Options: SORTABLE, NOINDEX, WEIGHT, INDEXEMPTY, INDEXMISSING

When designing a schema, ask for each field whether it is used for **searching, filtering, sorting, display, or all of them**:

| Option | Effect | Trade-off |
| --- | --- | --- |
| `SORTABLE` | Prepares values for more efficient `SORTBY` | Increases index memory |
| `NOINDEX` | Excludes field from search indexing | Field cannot be used as an indexed filter/search field |
| `WEIGHT n` | Scales `TEXT` relevance weight | Must evaluate actual ranking |
| `NOSTEM` | Disables stemming on a TEXT field | Affects matching word variants |
| `SEPARATOR x` | Splits TAG in HASH by a single character | Must match source data |
| `CASESENSITIVE` | Case-sensitive TAG matching | Queries must match casing |
| `INDEXEMPTY` | Indexes empty strings for TEXT/TAG in supported versions | Enables empty queries with corresponding cost |
| `INDEXMISSING` | Enables querying absent fields in supported versions | Adds index metadata |

Example illustrating a field needed only for sorting and not content search:

```redis
FT.CREATE idx:demo:sort-only ON HASH PREFIX 1 "demo:sort-doc:" SCHEMA title TEXT displayOrder NUMERIC SORTABLE NOINDEX
```

`displayOrder` can serve sorting, but should not be assumed to work as an indexed NUMERIC field for range filtering. If both filtering and sorting are needed, omit `NOINDEX`.

### 13.1. Why Not Mark Everything SORTABLE?

`SORTABLE` creates extra sorting structures. If a product has dozens of long TEXT fields but only sorts by `price` and `publishedAt`, restrict `SORTABLE` to the fields actually sorted.

If full-text search is needed on `description` but you never call `SORTBY description`, marking `description TEXT SORTABLE` wastes memory unnecessarily.

### 13.2. INDEXEMPTY and INDEXMISSING Are Not Available in Every Version

`INDEXEMPTY` and `INDEXMISSING` were introduced in RediSearch **2.10**. An older server may reject an `FT.CREATE` command containing these options.

Two distinct states:

```text
Hash A: HSET demo:1 color ""
Hash B: color field absent
Hash C: HSET demo:3 color "red"
```

- `INDEXEMPTY` handles indexing **empty values** for supported field types.
- `INDEXMISSING` allows querying **completely missing fields** under corresponding syntax/versions.

Do not use them to replace required data validation at the API: the business schema must still specify which fields may be missing, empty, or `null`.

### 13.3. Index-Wide Options vs. Field Options

`FT.CREATE` also has **index-level** options such as `LANGUAGE`, `STOPWORDS`, `NOOFFSETS`, `NOHL`, `NOFREQS`, `SKIPINITIALSCAN`, `FILTER`, and `INDEXALL` (on supported versions).

Do not confuse `NOOFFSETS` (which affects highlighting/exact phrase search) with `NOINDEX` (which skips creating an inverted index for a field). Options that drop metadata save memory at the cost of losing certain query or presentation capabilities.

## 14. Complete CLI Example: Creating an Index Before Writing Data

To make results easy to verify, create an index on a dedicated test prefix:

### 14.1. Declaration

```redis
FT.CREATE idx:demo:catalog:v1 ON HASH PREFIX 1 "demo:catalog:v1:product:" SCHEMA title TEXT WEIGHT 3.0 category TAG SEPARATOR "," brand TAG price NUMERIC SORTABLE stock NUMERIC status TAG
```

If successful, Redis returns:

```text
OK
```

If an index with the same name already exists, Redis returns an error rather than overwriting the existing schema. Do not respond to "Index already exists" by immediately dropping a production index.

### 14.2. Writing Three Source Hashes

```redis
HSET demo:catalog:v1:product:101 title "Redis Practical Guide" category "books,technology" brand "ExamplePress" price 299000 stock 12 status active
HSET demo:catalog:v1:product:102 title "Java Backend Handbook" category "books,java" brand "ExamplePress" price 450000 stock 8 status active
HSET demo:catalog:v1:product:103 title "Redis Cookbook" category "books,technology" brand "OtherPress" price 390000 stock 0 status archived
```

Add one Hash **outside the prefix**:

```redis
HSET demo:catalog:v1:category:books title "Books Category" category "books" price 100 stock 1
```

The last key is not indexed by `idx:demo:catalog:v1` because its key name does not start with `demo:catalog:v1:product:`.

### 14.3. Testing Query Types

**Full-text TEXT:**

```redis
FT.SEARCH idx:demo:catalog:v1 "@title:Redis"
```

On the sample data, products whose titles contain Redis are `101` and `103`.

**TAG by category:**

```redis
FT.SEARCH idx:demo:catalog:v1 "@category:{technology}"
```

**NUMERIC by price range:**

```redis
FT.SEARCH idx:demo:catalog:v1 "@price:[250000 400000]"
```

**Combining multiple conditions:**

```redis
FT.SEARCH idx:demo:catalog:v1 "@category:{books} @status:{active} @price:[0 400000]" SORTBY price ASC LIMIT 0 10
```

This query selects products in category `books`, status `active`, price at most 400,000, sorted by ascending price. Among the three example Hashes, `product:101` matches; `102` exceeds the price threshold, and `103` has status `archived`.

This tests **schema semantics**, not a comprehensive lesson on the `FT.SEARCH` parser. When passing field names, tags, or queries containing special characters, use appropriate escaping/query dialect syntax.

### 14.4. Inspecting Indexed Data via FT.INFO

```redis
FT.INFO idx:demo:catalog:v1
```

Notable sections to inspect:

- **index_definition**: `ON HASH`, prefix, and related configuration.
- **attributes**: source fields, aliases, types, and options.
- **num_docs**: count of currently indexed documents.
- **indexing / percent_indexed** (when present): indexing progress over pre-existing source data.
- **hash_indexing_failures** or equivalent error metrics (version-dependent).
- Memory consumed by indexes, dictionaries, and field/sorting structures.

Not all versions are guaranteed to return the exact same field keys in `FT.INFO` output; read according to your running server version.

### 14.5. Testing Updates and Deletions

```redis
HSET demo:catalog:v1:product:101 price 350000 status archived
FT.SEARCH idx:demo:catalog:v1 "@status:{active} @price:[0 400000]"
DEL demo:catalog:v1:product:103
FT.SEARCH idx:demo:catalog:v1 "@title:Cookbook"
```

With a healthy index and properly functioning system, Redis Search updates results when source Hashes are modified or deleted. However, that is no reason to skip write error handling or assume every replica/failover has strict strong consistency.

## 15. Creating an Index When Documents Already Exist: Initial Scan

This is a critical distinction between creating an index on an empty database and creating one over data accumulated over months.

Suppose hundreds of thousands of Hashes with prefix `shop:product:` already exist before running:

```redis
FT.CREATE idx:shop:products ON HASH PREFIX 1 "shop:product:" SCHEMA title TEXT price NUMERIC
```

Redis Search typically needs to **scan and index existing documents**; this process can run asynchronously in the background, so `FT.CREATE` returning `OK` **does not mean all historical data is immediately searchable**.

```mermaid
flowchart TD
    A["FT.CREATE succeeds"] --> B["Index is defined"]
    B --> C["Scan existing HASH/JSON keys"]
    C --> D["Index according to SCHEMA"]
    D --> E["FT.INFO: inspect progress and errors"]
    E --> F{"Sufficient data and no critical errors?"}
    F -->|"Not yet"| C
    F -->|"Ready"| G["Allow application to use new index"]
```

### 15.1. SKIPINITIALSCAN

`SKIPINITIALSCAN` instructs Redis Search **not to scan documents already existing at index creation time**:

```redis
FT.CREATE idx:demo:skip ON HASH PREFIX 1 "demo:skip:" SKIPINITIALSCAN SCHEMA title TEXT
```

This option is useful when intentionally indexing only new data or following a separate backfill plan, but easily causes the bug "document exists in Redis yet `FT.SEARCH` cannot find it."

Do not use `SKIPINITIALSCAN` merely to make `FT.CREATE` return faster in production if the application expects all old data to be searchable. Updating/rewriting a matching document later can trigger indexing it; therefore during backfills, follow a deterministic procedure that checks counts and errors.

### 15.2. A Single Field Indexing Failure Can Cause Missing Results

Example:

```redis
FT.CREATE idx:demo:numeric-errors ON HASH PREFIX 1 "demo:numeric-error:" SCHEMA price NUMERIC
HSET demo:numeric-error:1 price 150000
HSET demo:numeric-error:2 price "one hundred"
FT.INFO idx:demo:numeric-errors
```

The second Hash contains a string that cannot be parsed as a number; Search may report an error indexing the document rather than converting it into a valid number. Inspect error metrics and adjust data/schema.

**An index whose `num_docs` is lower than the count of keys matching the prefix is not necessarily missing data due to a bug:** some keys might have the wrong data type, missing/invalid fields, expired via TTL, an incomplete initial scan, or be excluded by `FILTER`.

## 16. Managing Index Lifecycle and Schema Changes

### 16.1. FT.INFO and Verifying the Actual Schema

When deploying a new application version, do not merely check "does the index exist"; verify:

- Is `ON HASH/JSON` correct?
- Does `PREFIX` match the environment, tenant, and entity type?
- Do field lists, aliases, and types match expectations?
- Are fields needing `SORTABLE` declared accordingly?
- Are there indexing errors or an incomplete initial scan?

If the actual schema is incompatible with the application, searches may return incomplete or wrong results without throwing exceptions on individual queries.

### 16.2. Adding Fields with FT.ALTER

Redis Search provides `FT.ALTER` to extend schemas by **adding fields** in supported versions:

```redis
FT.ALTER idx:demo:catalog:v1 SCHEMA ADD rating NUMERIC SORTABLE
```

Do not treat `FT.ALTER` as a way to arbitrarily alter properties of existing fields, such as changing `price TEXT` to `NUMERIC` without rebuilding the index. Major changes to types, prefixes, vector algorithms, vector dimensions, and data layout typically require a **new index** with a backfill/migration plan.

### 16.3. Versioning and Switching Aliases on Deploy

A safer process for major changes:

```text
idx:products:v1    (old schema, serving traffic)
          |
          | build and verify in parallel
          v
idx:products:v2    (new schema, data indexed)
          |
          | switch stable alias
          v
products:search    (logical index name queried by app)
```

Redis Search supports alias management commands such as `FT.ALIASADD` and `FT.ALIASUPDATE` depending on version. Instead of forcing all clients to change physical index names immediately, point a stable alias to the new index after verifying data and performance.

Do not delete `v1` right after `FT.CREATE v2` returns `OK`; wait for initial indexing to finish, run representative test queries, and maintain a rollback path.

### 16.4. Caution with FT.DROPINDEX DD

```redis
FT.DROPINDEX idx:demo:catalog:v1
```

The command above **deletes the index**, normally **without deleting source Hashes/JSONs**.

In contrast:

```redis
FT.DROPINDEX idx:demo:catalog:v1 DD
```

The `DD` option requests deletion of **the indexed source documents**. This is a dangerous operation on real data, especially when an index has a broad prefix or indexing is in progress. Never use `DD` as an automated index cleanup step when the goal is only changing schemas.

When removing only a test index, omit `DD`. If you also want to remove demo data, tightly scope and verify the exact test keys to delete.

## 17. Java Example: Creating a Hash Index with Jedis

The example below follows modern Jedis APIs recommended by Redis, using `RedisClient`, `FTCreateParams`, and `SchemaField`. Depending on Jedis version, signatures and imports may vary; use the version pinned in your project dependencies.

```java
import redis.clients.jedis.RedisClient;
import redis.clients.jedis.search.*;
import redis.clients.jedis.search.schemafields.*;

import java.util.Map;

public final class ProductSearchIndexExample {
    public static void main(String[] args) {
        RedisClient jedis = RedisClient.create("redis://localhost:6379");
        try {
            SchemaField[] schema = {
                TextField.of("title"),
                TagField.of("category"),
                NumericField.of("price")
            };

            String result = jedis.ftCreate(
                "idx:java:products",
                FTCreateParams.createParams()
                    .on(IndexDataType.HASH)
                    .addPrefix("demo:java:product:"),
                schema
            );

            System.out.println("Created index: " + result);

            jedis.hset(
                "demo:java:product:101",
                Map.of(
                    "title", "Redis Practical Guide",
                    "category", "books",
                    "price", "299000"
                )
            );

            SearchResult found = jedis.ftSearch(
                "idx:java:products",
                "@category:{books} @price:[0 300000]"
            );
            System.out.println("Matching documents: " + found.getTotalResults());
        } finally {
            jedis.close();
        }
    }
}
```

Meaning:

1. `FTCreateParams.on(IndexDataType.HASH)` corresponds to `ON HASH`.
2. `addPrefix("demo:java:product:")` corresponds to `PREFIX 1 "demo:java:product:"`.
3. `TextField.of`, `TagField.of`, and `NumericField.of` declare field types.
4. `ftCreate` is a **schema initialization** operation, not a command to invoke on every request.
5. `hset` creates a source document matching the prefix, and Search tracks updates.
6. `ftSearch` uses the **index name**, not a product Redis key as the index name.

This example assumes the index does not yet exist. If rerun, `FT.CREATE` with the same name may fail stating the index already exists. In real systems, use a **migration/deployment step** with explicit permissions to create/modify indexes, while the request path only reads/writes documents and executes queries. Never run `FT.DROPINDEX` as a "quick fix" whenever encountering an index-already-exists error.

### 17.1. Controlling Connections and Permissions

The connection URL is for local demonstration only. Production requires configuring:

- Proper authentication and TLS;
- Command-appropriate timeouts/retries;
- ACLs separating index creation/deletion permissions from query permissions;
- `RedisClient` and connection lifecycle management per library recommendations;
- Never logging passwords, sensitive vector payloads, or queries containing personal data.

When assigning permissions, `FT.CREATE` is an administrative index operation that must be restricted; do not grant every API user permission to create arbitrary indexes.

## 18. Testing Schemas and Prefixes

### 18.1. Testing Correct Type and Prefix

Create index:

```redis
FT.CREATE idx:test:products ON HASH PREFIX 1 "test:product:" SCHEMA title TEXT price NUMERIC
```

Write data:

```redis
HSET test:product:1 title "Redis Essentials" price 100
HSET test:category:1 title "Redis Essentials" price 100
SET test:product:2 "Redis Essentials"
```

Expected once the index has full data:

- `test:product:1` has the **correct prefix and type HASH**, and can be found by `title`.
- `test:category:1` is type HASH but has the **wrong prefix**, so it does not appear in the index.
- `test:product:2` has the right prefix but is type **STRING**, so it is not processed as a Hash document.

```redis
FT.SEARCH idx:test:products "@title:Redis"
```

With this dataset, the matching document is `test:product:1`.

### 18.2. Testing Indexed vs. Undeclared Fields

```redis
HSET test:product:1 privateNote "internal-only"
FT.SEARCH idx:test:products "@privateNote:internal-only"
```

Do not expect a targeted query on `privateNote` to work as a schema-defined field: it was not declared in `SCHEMA`. The application can still read the source field with `HGET` if authorized, but that is distinct from indexed search.

### 18.3. Testing Wrong NUMERIC Type

```redis
HSET test:product:3 title "Invalid Price" price "not-a-number"
FT.INFO idx:test:products
```

Inspect indexing error statistics rather than assuming the third document is definitely present. After fixing `price` to a valid number, verify that the document is indexed and properly matched by price range queries.

### 18.4. Testing Initial Scan

Scenario:

1. Create some `test:backfill:...` Hashes first.
2. Create a new index `ON HASH PREFIX 1 "test:backfill:"`.
3. Monitor `FT.INFO` until initial indexing of pre-existing data completes.
4. Confirm queries find the pre-existing data.
5. Create another index with `SKIPINITIALSCAN` and compare behavior with old/unmodified Hashes.

Do not mark a migration successful simply because the server returned `OK` when `FT.CREATE` was accepted. If an index initializes over a large dataset, backfill duration can be substantial.

### 18.5. Testing JSONPath and Aliases

Create a JSON document with `details.price`, define schema `$.details.price AS price NUMERIC`, then run:

```redis
FT.SEARCH idx:demo:json-catalog "@price:[0 300000]"
```

Verify the `price` alias points to the nested field and results update when `JSON.SET` changes the price. If most documents lack `details`, do not assume missing documents default to `price=0`.

### 18.6. Testing Vector Schemas

For a `VECTOR ... TYPE FLOAT32 DIM 4 DISTANCE_METRIC COSINE` field, verify:

- Exactly **4-dimensional** vectors are indexed.
- Undersized/oversized vectors are caught by server/client error behavior.
- Binary blobs for HASH and numeric arrays for JSON are encoded properly.
- Vector queries use the agreed dimensionality, data type, and model.
- Changes to the embedding model or metric have a plan for creating a new index and evaluating rankings.

You do not need to run a large ML model just to test `FT.CREATE` syntax; small vectors suffice in isolated integration tests.

## 19. Troubleshooting: Why Does FT.SEARCH Miss a Document?

When a document exists in Redis yet does not appear in search results, investigate in order:

1. **Right server and index name?** Avoid querying the wrong database, namespace, or index in another environment.
2. **Does `FT.INFO` show the index?** If not, verify schema creation and ACLs.
3. **`ON HASH` or `ON JSON`?** `TYPE key` distinguishes Hash keys from Strings; for JSON use the corresponding RedisJSON commands.
4. **Does the prefix match literally?** Check `:` delimiters, tenant/environment prefixes, and typos.
5. **Does the document have the fields declared in the schema?** Are JSONPath aliases accurate, or are nested fields/arrays empty?
6. **Are values validly typed?** Does `NUMERIC` receive valid numbers, `GEO` valid coordinates, `VECTOR` valid blob/dim/type?
7. **Has the initial scan finished?** Does `FT.INFO` report active indexing, or was `SKIPINITIALSCAN` used?
8. **Does the query match the field type?** TAG uses `@field:{value}`, NUMERIC uses ranges, TEXT applies tokenization/stemming.
9. **Did the key expire via TTL or get deleted/evicted?** Once source data disappears, the index removes the document.
10. **Is there a `FILTER` rule or other index constraint?** The prefix may match while a filter excludes the document.

### 19.1. Easily Masked Errors

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `unknown command 'FT.CREATE'` | Server lacks Search or wrong permissions/config | Server version, features, ACLs |
| `Index already exists` | Migration rerun | Inspect existing schema, versioning |
| Search finds keys outside entity type | Overly broad PREFIX or omitted PREFIX | `FT.INFO` index_definition |
| `@status` field cannot filter | Field missing from schema, wrong type, or alias | `FT.INFO` attributes |
| NUMERIC misses several Hashes | Field data unparseable as a number | Check fields and indexing failures |
| JSON nested field returns nothing | Wrong JSONPath/AS | Inspect actual document, schema, and alias |
| VECTOR index reports errors | `DIM`/TYPE/bytes mismatch | Check embedding and client codec |
| Existing data missing right after FT.CREATE | Initial scan incomplete | Monitor progress via `FT.INFO` |
| Vietnamese query misses expectations | Tokenization, Unicode, stemming, query dialect | Test with real Vietnamese dataset |
| Redis RAM grows after index creation | Inverted/sort/vector index structures use memory | `FT.INFO`, load tests, and memory budget |

## 20. Performance, Safety, and Operations Design

### 20.1. Broader Indexes Consume More Resources

An index covering every Hash in a database increases both initial indexing time over existing data and write overhead when new documents are updated. For `SORTABLE` and `VECTOR` fields, memory costs can be especially substantial.

Practical rules:

- Set a **narrow PREFIX** per entity type, namespace, and search need.
- Declare only fields used in important queries.
- Use `SORTABLE` only for fields requiring sorting, not across the entire schema.
- Choose `FLAT` vs. `HNSW` based on vector count, recall, latency, and memory.
- Measure write speed before/after creating the index, especially for frequently modified Hashes.
- Monitor backfill progress, indexing errors, index memory, and P95/P99 query latency.

### 20.2. Multiple Indexes Over the Same Data

A single Hash can match the prefix of **multiple indexes**. Each index maintains separate search structures and can increase write/memory cost. Avoid creating multiple duplicate indexes for individual endpoints when one well-structured schema suffices.

Conversely, combining every document type into an overly broad index can corrupt field semantics and complicate authorization. Balance query needs, tenancy, data volume, and index lifecycles.

### 20.3. Schemas Are Not Data Validation Mechanisms

`FT.CREATE` declares how Search interprets fields; it **does not turn Redis Hashes into relational tables with foreign keys, unique constraints, and business validation**. For example, a `price NUMERIC` schema does not guarantee producers will never send negative prices. Those constraints must be enforced in the application or authoritative data source.

### 20.4. Redis Search Does Not Enforce Document Viewing Permissions

A single query returns IDs of documents that may contain sensitive data. If users may only view products/orders belonging to their tenant, never rely solely on a client-supplied prefix string.

Recommended practices:

- Enforce tenant authorization on queries at the server/API layer.
- Use Redis ACLs and proper isolation.
- Restrict which fields `RETURN` sends back to the client.
- Do not place confidential personal info into unauthorized vectors/metadata.
- Never allow untrusted input to dictate administrative commands like `FT.CREATE` or `FT.DROPINDEX`.

### 20.5. Indexes and System Reliability

Indexes may need to be rebuilt after configuration changes, schema updates, or data recovery. Plan backups/restores, failover tests, versioned migrations, and source-data reconciliation. If Redis acts as an index cache, identify which database is the source of truth and how to rebuild the index when needed.

## 21. Exercises and Review Questions

### Exercise 1 — Distinguishing Index Name and Prefix

Given:

```redis
FT.CREATE idx:books ON HASH PREFIX 1 "shop:book:" SCHEMA title TEXT
```

**Question:** What roles do `idx:books` and `shop:book:` play?

**Answer:** `idx:books` is the index name; `shop:book:` is the prefix string selecting source Hash keys. The two values are not interchangeable.

### Exercise 2 — Unintended Prefix Matches

Which keys besides `user:1` might `PREFIX 1 "user"` accidentally index?

**Reference answer:** `users:summary`, `username:1`, or `userSettings:1`, if they have the right data type. Use a prefix with an explicit delimiter like `user:`.

### Exercise 3 — Multiple Prefixes

Write the `PREFIX` clause to index both `shop:product:` and `shop:service:`.

**Answer:** `PREFIX 2 "shop:product:" "shop:service:"`.

### Exercise 4 — Choosing the Right Types

A product has `name`, `sku`, `price`, `category`. Choose types for searching by name, exact SKU lookup, price range filtering, and category filtering.

**Answer:** `name TEXT`, `sku TAG`, `price NUMERIC`, `category TAG`. If efficient `SORTBY price` is needed, add `SORTABLE` to `price`.

### Exercise 5 — JSONPath and Aliases

A JSON document has `{"details":{"price":199000}}`. Declare the field so it can be queried via `@price`.

**Answer:** `$.details.price AS price NUMERIC` inside `SCHEMA`.

### Exercise 6 — Vector

`FT.CREATE ... embedding VECTOR FLAT 6 TYPE FLOAT32 DIM 384 DISTANCE_METRIC COSINE`: how do `6` and `384` differ?

**Answer:** `6` is the number of vector attribute tokens declared (three name-value pairs); `384` is the embedding dimensionality.

### Exercise 7 — Data Outside the Prefix

Index `ON HASH PREFIX 1 "product:"`, while a document is at `cart:product:123` with schema-valid `title` field. Is it indexed?

**Answer:** No. The key does not start with `product:`.

### Exercise 8 — Pre-Existing Data

After creating an index on a database containing one million Hashes, `FT.CREATE` returns `OK`. Are all documents guaranteed immediately searchable?

**Answer:** No. The initial scan can run asynchronously; monitor `FT.INFO` and verify completion before shifting production traffic.

### Exercise 9 — SKIPINITIALSCAN

An application needs all legacy data indexed, yet the migration adds `SKIPINITIALSCAN` to make index creation faster. What can happen?

**Answer:** Pre-existing documents are not backfilled at creation time, causing missing search results. Remove the option or run a separate backfill procedure.

### Exercise 10 — NOINDEX and SORTABLE

What is `displayOrder NUMERIC SORTABLE NOINDEX` good for? Should it be used for range filtering with `@displayOrder:[0 10]`?

**Answer:** Suitable when sorting by the field without needing NUMERIC search/filter indexing; do not expect range filters to work like an indexed field.

### Exercise 11 — FT.DROPINDEX

What is the difference between `FT.DROPINDEX idx` and `FT.DROPINDEX idx DD`?

**Answer:** The first drops the index while keeping source documents by default; the command with `DD` requests deleting the indexed source documents as well. Do not use `DD` when merely changing schemas.

### Exercise 12 — Choosing Vector Storage Model

An application wants to store embeddings as JSON numeric arrays and query similarity. Should it declare `ON HASH` or `ON JSON`? Why?

**Hint:** `ON JSON` allows mapping a JSONPath to a vector numeric array on supported versions. With HASH, embeddings usually must be packed into binary blobs matching the index TYPE/DIM format.

## 22. Checklist Before Bringing FT.CREATE to Production

- [ ] The server in use supports Redis Search and, if needed, RedisJSON.
- [ ] `ON HASH`/`ON JSON` matches the storage type of source documents.
- [ ] Index name has proper namespace/versioning and does not collide with an old schema.
- [ ] `PREFIX` is explicitly declared with sufficient delimiters and not confused with wildcards.
- [ ] Overlapping/crossing prefixes have been reviewed for index cost and sensitive data exposure.
- [ ] Fields are classified by query patterns: `TEXT`, `TAG`, `NUMERIC`, `GEO`, `VECTOR`.
- [ ] For JSON, `JSONPath` and `AS alias` are accurate, including nested fields/arrays.
- [ ] For TAG, separator and case-sensitivity rules are agreed upon.
- [ ] For TEXT, language, Unicode, tokenization, and `WEIGHT` have been tested.
- [ ] For NUMERIC, source data is validated and `SORTABLE` is used only when needed.
- [ ] For VECTOR, `TYPE`, `DIM`, distance metric, and HASH/JSON serialization match.
- [ ] `VECTOR FLAT 6` is not mistaken for a 6-dimensional embedding.
- [ ] `FT.INFO` has been inspected post-creation: definition, progress, doc count, indexing errors.
- [ ] `SKIPINITIALSCAN` is not used when historical data is still needed without a backfill plan.
- [ ] RAM, CPU, write speed, and query latency costs of indexing multiple fields have been accounted for.
- [ ] A migration/versioning/alias plan is ready for major schema changes.
- [ ] `FT.DROPINDEX ... DD` is avoided unless deleting source documents is intended.
- [ ] ACLs, tenant isolation, index create/drop permissions, and sensitive data are controlled.
- [ ] Wrong types, wrong prefixes, wrong JSONPaths, wrong vector DIMs, timeouts, and re-initialization have been tested.

**Takeaway:** `FT.CREATE` defines **a search index**, not source documents. `ON` specifies the document type; `PREFIX` selects which Redis keys are indexed; `SCHEMA` determines which fields are indexed and with what types. Investing properly in prefixes and schemas from the outset makes Redis search more reliable, lowers index overhead, and prevents hard-to-spot bugs where documents exist in Redis yet cannot be found via `FT.SEARCH`.

## References

- [Redis — FT.CREATE: syntax, PREFIX, and SCHEMA](https://redis.io/docs/latest/commands/ft.create/)
- [Redis — Schema definition: HASH, JSON, AS aliases, and multiple prefixes](https://redis.io/docs/latest/develop/ai/search-and-query/indexing/schema-definition/)
- [Redis — Field and type options](https://redis.io/docs/latest/develop/ai/search-and-query/indexing/field-and-type-options/)
- [Redis — Indexing JSON documents and vectors](https://redis.io/docs/latest/develop/ai/search-and-query/indexing/)
- [Redis — Vector search concepts, FLAT and HNSW](https://redis.io/docs/latest/develop/ai/search-and-query/vectors/)
- [Redis — Index management best practices](https://redis.io/docs/latest/develop/ai/search-and-query/best-practices/index-mgmt-best-practices/)
- [Redis — FT.DROPINDEX: notes on the DD option](https://redis.io/docs/latest/commands/ft.dropindex/)
- [Redis — Jedis: index and query HASH/JSON documents](https://redis.io/docs/latest/develop/clients/jedis/queryjson/)
