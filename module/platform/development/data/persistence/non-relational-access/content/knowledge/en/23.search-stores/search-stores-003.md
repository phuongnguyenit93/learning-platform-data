# Field Type Mapping and the Difference Between text and keyword

A Java application synchronizes products from MongoDB to Elasticsearch or OpenSearch to support search. A product has the name **"Điện thoại thông minh"**, SKU `DT-001-Pro`, status `ACTIVE`, and price `12990000` VND. Users want to search for "điện thoại", filter strictly by `status=ACTIVE`, look up an exact SKU without mixing in partial word matches, sort by price, and count products by brand. If every field is declared as `text` or every field as `keyword`, certain features will behave with the wrong semantics, perform poorly, or be rejected.

**Mapping** is the contract defining *how each field in a document is analyzed, indexed, and queried*. In Lucene-based search stores such as Elasticsearch and OpenSearch, the distinction between **`text`** and **`keyword`** is a foundational design decision: `text` is for full-text search analyzed into tokens; `keyword` preserves whole values for exact filtering, grouping, sorting, and identifiers.

This lesson belongs to the **Search Stores** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. The module explores how Java accesses document, key–value, wide-column, and graph models; practices driver selection and read/write design with MongoDB, Redis, Cassandra, and Neo4j; and evaluates indexes, consistency, transactions, scaling, and error handling. A search store is typically a **specialized read model**, synchronized from existing data sources rather than replacing transactions, uniqueness, and ownership in primary systems.

After this lesson, learners can:

- Explain mapping, analyzer, tokenizer, token filter, normalizer, inverted index, `doc_values`, and `_source`.
- Choose `text`, `keyword`, numeric, boolean, date, `object`, and `nested` appropriately for query patterns.
- Use `match`/`match_phrase` for full-text, `term`/`terms` for exact filtering, and sorting/aggregations on properly structured fields.
- Design **multi-fields**: a single string searchable both by analyzed content and exact/sort value, along with a Vietnamese normalization policy.
- Write mappings, documents, and tenant-scoped query DSL, and invoke them from Java without concatenating untrusted data into JSON syntax.
- Handle dynamic mapping, `ignore_above`, nulls, object arrays, migrations/reindexing, asynchronous synchronization, and real token-analysis test cases.

## 1. Mapping Sits Between JSON Data and Search Capabilities

A source document might look like:

```json
{
  "tenantId": "T-1",
  "productId": "P-101",
  "sku": "DT-001-Pro",
  "title": "Điện thoại thông minh",
  "brand": "Sao Viet",
  "description": "Điện thoại chụp ảnh tốt, pin lâu",
  "status": "ACTIVE",
  "priceMinor": 12990000,
  "currency": "VND",
  "available": true,
  "createdAt": "2026-11-29T07:30:00Z"
}
```

Query questions determine the mapping:

| Question to Answer | Field | Suitable Mapping Direction |
| --- | --- | --- |
| Customer searches "điện thoại", "chụp ảnh" | `title`, `description` | `text` with tested analyzer |
| Exact lookup of SKU `DT-001-Pro` | `sku` | `keyword` |
| Restrict data by tenant | `tenantId` | `keyword`, always filtered by authenticated permissions |
| Fetch only ACTIVE status | `status` | `keyword` |
| Sort by price, filter range 10–15M | `priceMinor` | `long` |
| Filter in-stock items | `available` | `boolean` |
| Filter by creation time | `createdAt` | `date` |
| Count products per brand | `brand` | `keyword` or `brand.exact` subfield |
| Display original title | `title` | Value inside `_source` |
| Match two criteria on the same variant | `variants` | May require `nested` |

Do not treat mapping as "just let JSON types be inferred automatically." If the engine guesses `sku` as `text`, hyphenated codes get split into tokens; if `priceMinor` becomes `keyword`, sorting becomes alphabetical (e.g., `"100"` before `"20"`) rather than numeric.

### Two Data Paths to Distinguish

```text
          JSON document
                |
                +------> _source: original content kept for retrieval/reads
                |
                +------> mapping & analysis
                             |
                  +----------+-----------+
                  |                      |
             inverted index          doc_values
                  |                      |
           term/full-text query      sort/aggregation
```

Simplified diagram: actual internal structures depend on field type, index settings, and engine version. `_source` serves document recovery and displaying ingested values; `search` queries do not just scan `_source`. Conversely, a field appearing in `_source` **does not prove** it is indexed for `term` queries or aggregations.

## 2. `text`: Analyzing Content into Tokens for Search

A `text` field typically passes through an **analyzer** at index time. An analyzer can include character filters, a tokenizer, and token filters, each serving a specific role.

Conceptual example with the `standard` analyzer:

```text
Input:
  "Điện thoại thông minh"

Approximate analysis:
  tokenizer -> ["Điện", "thoại", "thông", "minh"]
  lowercase -> ["điện", "thoại", "thông", "minh"]

Inverted index:
  "điện" -> list of document IDs containing that token
  "thoại" -> ...
```

This is a **conceptual illustration**, not an exact token guarantee across all versions, plugins, and Unicode settings. Use the `_analyze` API to inspect **actual output** on the deployed index.

### match Queries

```json
{
  "query": {
    "match": {
      "title": {
        "query": "điện thoại",
        "operator": "and"
      }
    }
  }
}
```

`match` analyzes the input using the field/query's configured analyzer and matches the resulting tokens. `operator=and` requires all analyzed terms to match per query semantics; it **does not mean** an exact raw-string or word-order match.

To match words in order/proximity, use:

```json
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "điện thoại",
        "slop": 0
      }
    }
  }
}
```

`match_phrase` evaluates token positions per query semantics rather than performing a byte-by-byte comparison against raw `title`. Filters such as stopwords, synonyms, and token graphs affect behavior. For Vietnamese text, a standard analyzer's tokenization does not necessarily recognize compound words or linguistic meaning; test against real queries.

### Why `term` on `text` Often Causes Logic Bugs

```json
{
  "query": {
    "term": {
      "title": "Điện thoại"
    }
  }
}
```

`term` does not run full-text analysis on the query string the way `match` does. If the index stores tokens `điện` and `thoại` instead of the whole phrase `"Điện thoại"`, this `term` query can fail to find the document even though `_source.title` contains those exact characters. Check the analyzer and actual indexed tokens rather than concluding zero hits means the product does not exist.

**Rule:** for human-language content searched by words/meaning, default to `match` or an equivalent full-text query; for intact codes and labels, use `keyword` and `term`.

## 3. `keyword`: Intact Values for Exact Matching and Categorization

A `keyword` field stores the entire value as a single logical term, optionally passed through a **normalizer** if declared. Example:

```json
{
  "properties": {
    "tenantId": { "type": "keyword" },
    "productId": { "type": "keyword" },
    "sku": { "type": "keyword" },
    "status": { "type": "keyword" },
    "currency": { "type": "keyword" },
    "tags": { "type": "keyword" }
  }
}
```

These fields should not split `T-1` into `t` and `1`, or `DT-001-Pro` into separate words. Proper query:

```json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "T-1" } },
        { "term": { "status": "ACTIVE" } },
        { "term": { "sku": "DT-001-Pro" } }
      ]
    }
  }
}
```

`filter` suits yes/no constraints without computing relevance scores like full-text `must`. Exact does not automatically mean case-insensitive: if `sku` has no normalizer and is indexed as `DT-001-Pro`, querying `dt-001-pro` will not match. Decide case sensitivity based on **business requirements**, not habit.

### Values That Suit keyword

- Business IDs, tenant IDs, order IDs, event IDs, correlation IDs, SKUs.
- Statuses, product categories, country codes, currency codes, exact-meaning tags.
- Normalized email/username **when policy allows** as a lookup key, without conflating them with immutable entity IDs.
- Brand names when the goal is **grouping/sorting** by category rather than searching individual words within the brand.

### When Is `keyword` Inappropriate?

If `description` holds several paragraphs and users want to search for an arbitrary phrase inside it, a single `keyword` only matches the **entire exact value**; it offers no stemming, tokenization, or full-text relevance scoring. Running wildcards on `keyword`, especially leading `*` patterns or very long values, can be very expensive and cannot replace proper full-text design.

## 4. Direct Comparison of text vs. keyword

| Criterion | `text` | `keyword` |
| --- | --- | --- |
| Purpose | Content/language search | Exact filtering, grouping, sorting, codes |
| Index-time analysis | Uses analyzer to emit tokens | May use normalizer but does not split into multiple tokens |
| Common queries | `match`, `match_phrase`, `multi_match` | `term`, `terms`, term-order `range` when appropriate |
| Relevance scoring | Usually applies BM25/full-text scoring | Usually used in non-scoring `filter` context |
| Sort/terms aggregation | Not default; `fielddata` can consume large RAM | Well-suited via `doc_values` enabled by default |
| Values with spaces | Split into tokens per analyzer | Kept as one logical string |
| Case-insensitivity | Depends on lowercase/token filters | Depends on normalizer or query options |
| Example value | `"Điện thoại chụp ảnh tốt"` | `"SKU-DT-001"` |
| Common design mistake | Sorting/aggregating directly on `text`; misusing `term` | Expecting partial sentence matching like full-text |
| When both are needed | Multi-field with `.exact` | Subfield on a `text` field |

**There is no rule that "text is bad, keyword is good"** or vice versa. They serve different access patterns; choose mappings from real APIs and data.

## 5. Multi-Fields: One Value with Both Content Search and Exact Paths

If `title` needs both full-text search and exact sorting over the whole string, do not arbitrarily copy the source property into two disconnected fields. Search stores support **multi-fields** so one property is indexed multiple ways:

```json
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "exact": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      }
    }
  }
}
```

Meaning:

- `title`: used for `match`/`match_phrase` with the `standard` analyzer.
- `title.exact`: used for `term`/`sort`/`terms` aggregation on the intact value if eligible for indexing.
- `title.exact` is an **index-level multi-field**, not necessarily a separate property in `_source`.
- If `title` exceeds `ignore_above`, the `keyword` subfield is skipped from indexing; **the original string still stays in `_source`**, yet exact queries, sorts, and aggregations on that subfield will not see it.

### Querying Both Paths Independently

```json
{
  "query": {
    "match": {
      "title": "điện thoại"
    }
  }
}
```

```json
{
  "query": {
    "term": {
      "title.exact": "Điện thoại thông minh"
    }
  }
}
```

The first matches tokens; the second matches the full string indexed in the `keyword` subfield. Do not mistake the name `.exact` for automatic accent folding or case-insensitivity: normalization must be explicitly declared.

### `ignore_above` Is a Business Decision

If `productName` can be long, setting too low a cutoff drops those items from sorting and aggregations. Do not "fix" this by turning on `fielddata=true` on `text` without analyzing heap impact; instead choose a suitable `keyword` subfield limit or a dedicated sort-key strategy.

## 6. Analyzer vs. Normalizer: Impact on Tokens and Identifiers

An **Analyzer** applies to `text`; it can emit multiple tokens and adjust token values and positions. A **Normalizer** applies to `keyword`, transforming the entire value into a single normalized term using supported character/token filters without splitting into multiple tokens.

Conceptual example:

```json
{
  "settings": {
    "analysis": {
      "normalizer": {
        "lower_folded": {
          "type": "custom",
          "filter": [
            "lowercase",
            "asciifolding"
          ]
        }
      }
    }
  }
}
```

A `brand` keyword using this normalizer can match case and accent variations against the normalized value, depending on actual Unicode/filter behavior. **Never apply the same normalizer to a business ID if two IDs differing only in case or diacritics represent distinct entities.**

### Vietnamese String Example

For `"Điện thoại thông minh"`:

- `standard` analyzer usually splits into tokens and lowercases them, yet **does not promise diacritic removal by default**.
- `asciifolding` converts many accented characters to ASCII approximations; verify Vietnamese edge cases such as `đ`, proper names, and distinct words that collide once stripped of accents.
- Vietnamese stemming, synonyms, and word segmentation may require dedicated analyzers/plugins; never claim a default filter handles every compound phrase properly.

### Verifying Real Tokens via `_analyze`

```http
POST products-search-v1/_analyze
Content-Type: application/json

{
  "field": "title",
  "text": "Điện thoại thông minh"
}
```

The output returns tokens, positions, and offsets under the index's actual configuration. For normalizers, test via your engine/version's normalizer analysis support or index a test document and run a real `term` query. Never rely on hand-written token guesses instead of environment tests.

### Normalization Must Be Intentional

Brand names, person names, and product codes follow very different rules. An accent-folding normalizer aids autocomplete/faceting in some scenarios but can merge values that must stay distinct. If you only need unaccented search, use a **dedicated search/folding subfield** while preserving a canonical `keyword` for identity and aggregations.

## 7. Sample Mapping for a Multi-Tenant Product Store

Assume a search index for products. This is an Elasticsearch/OpenSearch REST example using features common to supporting distributions; verify exact API/version behavior before production.

```http
PUT products-search-v1
Content-Type: application/json

{
  "settings": {
    "analysis": {
      "normalizer": {
        "brand_folded": {
          "type": "custom",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "tenantId": { "type": "keyword" },
      "productId": { "type": "keyword" },
      "sku": { "type": "keyword" },
      "status": { "type": "keyword" },
      "currency": { "type": "keyword" },
      "tags": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "exact": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "standard"
      },
      "brand": {
        "type": "keyword",
        "normalizer": "brand_folded"
      },
      "priceMinor": { "type": "long" },
      "available": { "type": "boolean" },
      "createdAt": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      },
      "variants": {
        "type": "nested",
        "properties": {
          "sku": { "type": "keyword" },
          "color": { "type": "keyword" },
          "size": { "type": "keyword" },
          "stock": { "type": "integer" }
        }
      }
    }
  }
}
```

Meaningful design choices:

1. **`dynamic: strict`:** undeclared fields are rejected, catching schema drift; pipelines/source models must migrate mappings before sending new fields.
2. **`tenantId/productId/sku` as keyword:** keeps values intact for exact lookups; never run linguistic analyzers on keys.
3. **`title` as text + keyword subfield:** one source value serves both full-text search and exact operations.
4. **`brand` as normalized keyword:** fits facets if the business accepts merging folded variants.
5. **`priceMinor` as long:** numeric sorting/ranges in minor currency units; avoid floating-point for exact money.
6. **`createdAt` as date:** ranges over declared date formats rather than sorting timestamps as arbitrary strings.
7. **`variants` as nested:** preserves correlation among fields inside **the same variant**.
8. **`tags` as keyword:** JSON string arrays index naturally as multi-valued keywords with no separate array type needed.

### Indexing a Document

```http
PUT products-search-v1/_doc/T-1%7CP-101
Content-Type: application/json

{
  "tenantId": "T-1",
  "productId": "P-101",
  "sku": "DT-001-Pro",
  "status": "ACTIVE",
  "currency": "VND",
  "tags": ["mobile", "camera"],
  "title": "Điện thoại thông minh",
  "description": "Điện thoại chụp ảnh tốt, pin lâu",
  "brand": "Sao Viet",
  "priceMinor": 12990000,
  "available": true,
  "createdAt": "2026-11-29T07:30:00Z",
  "variants": [
    {
      "sku": "DT-001-Pro-BLK",
      "color": "black",
      "size": "128GB",
      "stock": 5
    },
    {
      "sku": "DT-001-Pro-WHT",
      "color": "white",
      "size": "256GB",
      "stock": 0
    }
  ]
}
```

Document ID `T-1|P-101` is URL-encoded here; in production use unambiguous encoding avoiding delimiter collisions and never let clients pick IDs belonging to another tenant. **Index `_id` does not enforce uniqueness in the MongoDB source**: updating the same business ID in search replaces that projection document, while source authority and revisions must be controlled separately.

`dynamic: strict` rejects unknown fields, including typos. Do not confuse mapping errors with "the search engine is temporarily overloaded"; these are data/schema errors needing upstream fixes.

## 8. Practical Query: Full-Text + Exact Filters + Numeric Sort

Suppose a user in tenant `T-1` searches for "điện thoại", only ACTIVE products, priced under 15M, sorted ascending by price:

```http
POST products-search-v1/_search
Content-Type: application/json

{
  "_source": [
    "tenantId",
    "productId",
    "sku",
    "title",
    "status",
    "brand",
    "priceMinor",
    "currency"
  ],
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "T-1" } },
        { "term": { "status": "ACTIVE" } },
        { "range": { "priceMinor": { "lt": 15000000 } } }
      ],
      "must": [
        {
          "match": {
            "title": {
              "query": "điện thoại",
              "operator": "and"
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "priceMinor": { "order": "asc" } },
    { "productId": { "order": "asc" } }
  ]
}
```

Query mapping table:

| Component | Field | Why? |
| --- | --- | --- |
| `match` | `title` (`text`) | Search words in content |
| `term` | `tenantId`, `status` (`keyword`) | Enforce scope and exact filter |
| `range` | `priceMinor` (`long`) | Numeric comparison |
| `sort` | `priceMinor` and `productId` | Numeric sort with deterministic tie-breaker |
| `_source` | Field list | Avoid returning unnecessary properties |
| `size` | 20 | Caps response rows; does not replace query plan optimization |

**Note on relevance:** sorting primarily by price means results **are no longer ordered by highest BM25 score**. If the UI requires relevance first then price, design the sort/query accordingly and test it. Normalizations or analyzers also alter `_score`; never compare scores across index/model versions without calibration.

### Exact SKU Lookup

```json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "T-1" } },
        { "term": { "sku": "DT-001-Pro" } }
      ]
    }
  }
}
```

Do not use `match` on `description` to simulate an exact SKU lookup. SKU is a business identifier; a lookup may return a single document when IDs/pipelines are managed cleanly, yet **search mapping never replaces source-of-truth uniqueness constraints**.

## 9. Aggregations and Sorting: Why keyword Usually Excels

A dashboard needs product counts by brand:

```http
POST products-search-v1/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": { "tenantId": "T-1" }
  },
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 20
      }
    }
  }
}
```

Because `brand` is `keyword`, it usually has `doc_values` supporting aggregations and sorting far more efficiently than default `text`. If `brand` were `text`, direct terms aggregations either fail by default or require enabling `fielddata`, which can load large structures into node heap.

### Why Not Enable fielddata Indiscriminately?

`fielddata` on `text` increases memory and CPU usage while building buckets per **token** rather than the whole `"Sao Viet"` value. Aggregating on `text` would count `"sao"` and `"viet"` separately instead of grouping the brand `"Sao Viet"` as one category. Using `brand` as `keyword` or `brand.exact` is usually the proper solution.

### Cardinality and Top Buckets

`terms` aggregation returns top buckets under distributed aggregation semantics; across multiple shards and high cardinality, counts can incur approximation errors or truncation depending on `size`/`shard_size` configuration. If financial reporting demands exact totals across all brands, evaluate requirements, configure `size`/`shard_size` or composite/validation queries, or query an authoritative aggregate system. `keyword` does not turn every distributed aggregation into an infinitely exact, zero-cost count.

### What About Sorting on Text?

```json
{
  "sort": [
    { "title.exact": "asc" }
  ]
}
```

Sorting by `title.exact` uses a **sortable field type**, yet ordering follows lexical/normalized keyword code-point order, **not Vietnamese linguistic collation** expected by users. If the UI needs locale-specific alphabetical sorting, create a dedicated sort key/field with clear normalization rules and test diacritics and Vietnamese characters thoroughly.

## 10. Other Field Types Also Govern Query Semantics

Do not just learn `text` and `keyword` and make every remaining field a string.

| Type | Typical Data | Query Usage | Anti-Pattern |
| --- | --- | --- | --- |
| `integer` / `long` | Quantities, minor-unit prices, versions | Range, sort, numeric metrics | Storing prices as `keyword` and sorting lexicographically |
| `float` / `double` | Measurements not needing exact precision | Range, metric aggregations | Using floats for accounting money |
| `boolean` | In stock, enabled/disabled | Term filters | Mixing `"yes"`/`"no"` strings |
| `date` | Created/updated timestamps | Date ranges, date histograms | Inconsistent string timestamp formats |
| `ip` | IP addresses | IP CIDR/range lookups | Storing as `text` and searching tokens |
| `geo_point` | Geographic coordinates | Geo distance/bounding box | Untyped lat/long without format/CRS |
| `object` | Simple structured info | Subfield filtering | Confusing object arrays with nested correlation |
| `nested` | Array elements matching together | Nested queries | Forgetting the `nested` query wrapper |
| `keyword` | IDs, enums, tags, brands | Term, sort, aggregations | Full-text searching like `text` |
| `text` | Titles, descriptions | Match, phrase, scoring | Direct exact `term`/sort/aggregations |

Advanced types like `flattened`, `wildcard`, vector/semantic fields, runtime fields, and custom analyzers depend on Elasticsearch/OpenSearch and cluster version. Never copy mappings across distributions without validation tests. The focus here is **query-driven field contracts**, not memorizing every type name.

### Arrays Are Not a Separate CQL/SQL Type

In these search stores, any field can hold multiple values of its declared type without an `array` wrapper. Example:

```json
{
  "tags": ["mobile", "camera", "premium"]
}
```

If `tags` is mapped as `keyword`, each element matches `term`/`terms` under multi-value semantics. Decide whether the application wants "has any tag" vs. "contains all tags"; a single `terms` filter does not express an ALL condition.

## 11. object and nested: Avoiding Cross-Element Attribute Mismatches

Suppose a product has two variants:

```json
{
  "variants": [
    { "color": "black", "size": "128GB", "stock": 5 },
    { "color": "white", "size": "256GB", "stock": 0 }
  ]
}
```

If `variants` is a regular `object`, indexing array objects flattens fields and loses the link between `color` and `size` within **the same element**. A query for `color=black AND size=256GB` falsely matches because `black` appears in element one and `256GB` in element two.

With `variants` mapped as `nested` as in section 7:

```json
{
  "query": {
    "nested": {
      "path": "variants",
      "query": {
        "bool": {
          "filter": [
            { "term": { "variants.color": "black" } },
            { "term": { "variants.size": "256GB" } }
          ]
        }
      }
    }
  }
}
```

Proper semantics: both conditions must match **one nested object**, so the sample document does not match. Searching for `black + 128GB` matches.

**Tradeoff:** `nested` incurs extra indexing/query overhead, creates hidden internal Lucene documents, and hits object/field limits; avoid making all nested data `nested`. Design by access pattern and measure average/P99 variant counts, document size, and update frequency.

### A Case with Complex Relationships

If a product has tens of thousands of independently changing variants, consider indexing **each variant as its own document** with a `productId`, or keeping the source in MongoDB with a dedicated read model rather than stuffing unbounded nested arrays into one search document. For multi-hop graph traversal across entities, Neo4j may fit better than a search index, accounting for synchronization cost.

## 12. Dynamic Mapping, Nulls, Coercion, and Schema Drift

### 12.1. Dynamic Mapping Can Infer Wrong Types

With dynamic mapping enabled, `"12"` arriving first can map the field as text/keyword, whereas `12` maps as numeric depending on index settings. Subsequent documents with conflicting types may be rejected or silently coerced via `coerce`.

Design bug example:

```json
{ "priceMinor": "12990000" }
```

While another service sends:

```json
{ "priceMinor": 13990000 }
```

Never let "whichever document arrives first" define your pricing contract. Declare `long` explicitly, validate at the source, and block malformed payloads. When dynamic attributes are truly required, evaluate dynamic templates or key-value structures allowed **by your production version**, never leaving raw dynamic mapping wide open to untrusted input.

### 12.2. Null, Absent, Empty String, and Empty Array

Under standard indexing:

- `null` or a missing field normally produces no indexed term/value.
- `[]` normally produces no indexed value.
- `""` may be stored/indexed as an empty string depending on mapping semantics, differing from `null`.
- A field existing in `_source` does not guarantee an indexed value (e.g., due to `ignore_above` or `index: false`).
- `null_value` can substitute an explicit sentinel value for explicit `null` on supported types, yet **does not apply to missing fields**; test actual mapping behavior.

These differences affect `exists` queries, sort `missing` placement, aggregation missing buckets, and how APIs interpret "unset," "empty," or "not applicable."

### 12.3. index, doc_values, store, and _source Are Not Interchangeable

| Setting | General Effect | Risk When Misunderstood |
| --- | --- | --- |
| `index: false` | Skips building standard inverted-index structures | Seeing the field in `_source` and assuming fast `term` queries work |
| `doc_values: false` | Omits columnar doc values where allowed | Sorts/aggregations may fail or perform poorly |
| `store: true` | Stores the field separately where supported | Not equivalent to full `_source` |
| `_source` | Preserves raw document JSON for reads/updates | Does not prove analyzers/term indexing worked |
| `ignore_above` | Skips indexing keyword strings over threshold | Exact filters/aggs/sorts silently drop long values |

Certain field types/versions support limited querying when `index: false` and `doc_values: true`, typically slower than inverted indexes. State accurately "no standard inverted-index search path" rather than claiming a field is unqueryable in every version.

## 13. Java Parameterized Queries: Never Build JSON via String Concatenation

Search APIs receive JSON DSL over HTTP. Even though JSON is not SQL or Cypher, **never concatenate raw user input** into JSON query strings hoping escaping will hold. Use the official Elasticsearch/OpenSearch client or a type-safe JSON serializer.

The example below uses **JDK 17+ `HttpClient` and Jackson `ObjectMapper`** to demonstrate the request structure independent of a specific engine client version. This illustrates the JSON contract; production code can swap in the **version-matched** Elasticsearch Java API Client or OpenSearch Java Client for typed requests, pooling, retries, and built-in auth.

### Bounded Search Repository

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class ProductSearchRepository {
    private static final String SEARCH_PATH =
        "/products-search-read/_search";

    private final HttpClient http;
    private final ObjectMapper json;
    private final URI searchEndpoint;
    private final String apiKey;

    public ProductSearchRepository(
            URI searchBaseUri, String apiKey) {
        Objects.requireNonNull(searchBaseUri);
        if (apiKey == null || apiKey.isBlank()) {
            throw new IllegalArgumentException("Search API key required");
        }

        this.http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();
        this.json = new ObjectMapper();
        this.searchEndpoint = searchBaseUri.resolve(SEARCH_PATH);
        this.apiKey = apiKey;
    }

    public List<ProductHit> search(
            String authorizedTenant,
            String userText,
            int requestedSize)
            throws IOException, InterruptedException {

        if (authorizedTenant == null || authorizedTenant.isBlank()) {
            throw new IllegalArgumentException("Tenant required");
        }
        if (userText == null || userText.isBlank()) {
            throw new IllegalArgumentException("Search text required");
        }

        int size = Math.max(1, Math.min(requestedSize, 50));

        // Field names and query shape are controlled by the server.
        // User text is only a serialized JSON value.
        Map<String, Object> query = Map.of(
            "size", size,
            "_source", List.of(
                "productId", "title", "priceMinor", "currency"),
            "query", Map.of("bool", Map.of(
                "filter", List.of(
                    Map.of("term", Map.of("tenantId", authorizedTenant)),
                    Map.of("term", Map.of("status", "ACTIVE"))),
                "must", List.of(Map.of("match", Map.of(
                    "title", Map.of(
                        "query", userText,
                        "operator", "and"))))
            ))
        );

        HttpRequest request = HttpRequest.newBuilder(searchEndpoint)
            .header("Authorization", "ApiKey " + apiKey)
            .header("Content-Type", "application/json")
            .timeout(Duration.ofSeconds(5))
            .POST(HttpRequest.BodyPublishers.ofString(
                json.writeValueAsString(query),
                StandardCharsets.UTF_8))
            .build();

        HttpResponse<String> response = http.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IOException(
                "Search failed, HTTP status=" + response.statusCode());
        }

        JsonNode hits = json.readTree(response.body())
            .path("hits").path("hits");
        if (!hits.isArray()) {
            throw new IOException("Unexpected search response shape");
        }

        List<ProductHit> items = new ArrayList<>();
        for (JsonNode hit : hits) {
            JsonNode source = hit.path("_source");
            JsonNode id = source.path("productId");
            JsonNode title = source.path("title");
            JsonNode price = source.path("priceMinor");
            JsonNode currency = source.path("currency");
            if (!id.isTextual() || !title.isTextual()
                    || !price.isIntegralNumber()
                    || !price.canConvertToLong()
                    || (!currency.isMissingNode()
                        && !currency.isTextual())) {
                throw new IOException("Invalid required search field types");
            }
            items.add(new ProductHit(
                id.asText(),
                title.asText(),
                price.longValue(),
                currency.isTextual() ? currency.asText() : ""
            ));
        }
        return List.copyOf(items);
    }

    public record ProductHit(
        String productId,
        String title,
        long priceMinor,
        String currency
    ) {}
}
```

**Assumptions:** `products-search-read` is an alias/index created by deployment; `searchBaseUri` is a trusted cluster/proxy URI, never a user-supplied URL. The app runs over TLS with credentials from a secret manager, least-privilege roles, and network policies blocking arbitrary access. Code never logs API keys or raw responses. This example uses Jackson `ObjectMapper` and Java 17 APIs; mTLS, SigV4, or proxies require corresponding auth setup.

### Core Takeaways of the Java Example

- **Authenticated tenant** goes into `filter.term.tenantId`.
- `userText` appears only as the **value** of `match.query`, never altering fields, indexes, or query DSL structure.
- Responses map only needed scalars rather than retaining large graphs or whole documents.
- `size` and timeouts are bounded; never assume a search request cannot fail.
- HTTP 2xx only proves the search request was processed per the response; if `_shards.failures` or partial results occur, check relevant response fields per policy. This compact example omits `_shards.failures` handling, pagination, circuit breakers, backpressure, and retries.
- Missing fields or type mismatches require strict mapper validation in production rather than silently substituting bad values.

### Why Not Share One Java SDK Across Elasticsearch and OpenSearch?

Elasticsearch Java API Client and OpenSearch Java clients differ in dependencies, model classes, HTTP transports, version compatibility, and roadmaps. Do not assume `co.elastic.clients...` imports work verbatim against every OpenSearch version. Choose the client/DSL for your deployment, verify with integration tests, and keep search code behind an application port/adapter.

## 14. Indexing, Refresh, and Synchronizing from NoSQL Sources

Search indexes are typically updated from an authoritative source. Example:

```text
MongoDB (Products, authoritative model)
      |
      +--> Outbox/CDC(eventId, productId, version, payload)
                        |
                        v
                  Java Indexer
             +--> read source / validate schema
             +--> map fields & normalize
             +--> index products-search-write
                        |
                        v
                Search index (read model)
                        |
                        v
                API search / faceting
```

In this architecture:

- MongoDB maintains Product uniqueness and business transactions.
- The search store provides fast retrieval; it never forms a joint transaction with MongoDB, Redis, Cassandra, or Neo4j.
- `eventId` and `version` help the indexer detect replays, discard stale updates, and rebuild indexes.
- Indexing has lag until documents become searchable due to **refresh/near-real-time** cycles; never equate write/index API success with immediate visibility across all searches.
- When read-your-write visibility in the index is required for a narrow flow, `refresh=wait_for` or an equivalent option waits for refresh on the target shard per engine/version semantics; it **does not** eliminate MongoDB-to-index lag or create cross-store ACID transactions.

### Bulk Indexing Also Has Partial Failures

```http
POST _bulk
Content-Type: application/x-ndjson

{"index":{"_index":"products-search-write","_id":"T-1|P-101"}}
{"tenantId":"T-1","productId":"P-101","sku":"DT-001-Pro","title":"Điện thoại thông minh","status":"ACTIVE","priceMinor":12990000}
{"index":{"_index":"products-search-write","_id":"T-1|P-102"}}
{"tenantId":"T-1","productId":"P-102","sku":"DT-002","title":"Tai nghe không dây","status":"ACTIVE","priceMinor":990000}
```

`_bulk` uses **NDJSON**, placing each action and document on separate lines and normally requiring a trailing newline. This request carries two actions and is **not an all-or-nothing transaction**. Responses can return `errors: true` with **per-item** statuses/errors, so the indexer must separate retryable from permanent errors (like mapping rejections), checkpoint by operation/item ID, and reconcile on timeouts.

**Note on `dynamic: strict`:** the index in section 7 declares mappings for the fields in this bulk call; omitting valid optional fields is fine. If the source sends an **undeclared field**, `dynamic: strict` rejects that document. Never "fix" this by switching unconditionally to `dynamic: true`.

### Replay and Deletion

If a Product is deleted in MongoDB, the indexer must delete/tombstone the search document by key and version; dropping delete events leaves vanished products searchable. If an update at version 8 arrives after version 9, sharing `_id` alone does not ensure the newer version wins; use supported version protocols/external versioning or idempotent source/projection checks and reconcile. Never use ingest timestamps as the sole business ordering key.

## 15. Changing Mappings: Index Versioning, Reindexing, and Aliases

Certain field settings can be added or updated via API, yet **you cannot arbitrarily change an already-indexed field from `text` to `keyword` in-place on an active index**. The safe path is building a new index and repopulating data.

Suppose `products-search-v1` previously mapped `brand` as `text`, and now exact brand aggregation is required.

Process:

1. **Define schema `products-search-v2`** with `brand` as `keyword` or a proper multi-field, and tested analyzers/normalizers.
2. **Create the new index** with explicit settings/mappings rather than dynamic inference.
3. **Backfill/reindex** from the source, or from the old index when its data is complete and transformations are valid.
4. **Sync changes occurring during backfill** via event replay/CDC, versions, checkpoints, or controlled dual-writes.
5. **Validate data, counts, query relevance, and tenant isolation** on the new index; verify exact sorts/aggregations against the source.
6. **Swap the read alias** atomically to the new index per API semantics while ensuring the write alias/indexer points to the right target.
7. **Monitor after cutover**, keeping a rollback plan; delete the old index only after verification and retention requirements are met.

Diagram:

```text
Products source + event stream
            |
            +--> products-search-v1 (old mapping)
            |
            +--> products-search-v2 (new mapping, backfill + catch-up)
                          |
                       validate
                          |
                 atomic read-alias swap
                          |
              products-search-read -> v2
```

### Adding a Subfield Does Not Re-Index Existing Documents

Some versions allow adding a new multi-field to an existing mapping. However, **older documents are not automatically re-analyzed or indexed into the new subfield just by updating the mapping**; `update_by_query` or a reindex/rewrite workflow is required. Before relying on `title.exact` across all records, test documents created both before and after migration.

### Analyzers and Normalizers Are Part of the API Contract

Changing an analyzer alters tokens and positions, affecting `match`, `phrase`, highlights, and scoring. Changing a normalizer can merge previously distinct brands into single buckets. Maintain versioned relevance tests rather than checking document counts alone.

## 16. Performance, Safety, and Observability

### Signals to Measure

| Signal | What It Verifies |
| --- | --- |
| `_analyze` tokens/positions | Analyzer matches Vietnamese and diacritic contract |
| Query profile / execution time | Term filters and match queries use efficient execution paths |
| Heap/`fielddata` usage | No accidental sorting/aggregating on `text` |
| `doc_values` / sort behavior | Keyword/numeric fields are used properly |
| Search latency P50/P95/P99 | Relevance, size, filters, and aggregations under real load |
| Shard count, segment size, refresh cost | Index/store overhead and impact on freshness |
| Per-item bulk failures / rejections | Mapping drift, throttling, hotspots, invalid data |
| Projection lag and watermarks | How far search trails the source |
| Zero-result rate / hit counts | Mappings/analyzers are not dropping valid matches |
| Aggregation cardinality/buckets | Brands/categories group cleanly without unintended merges |
| Tenant isolation audits | Zero cross-tenant leakage |
| Index alias version | API serves from the intended mapping version |

Avoid putting `tenantId`, `productId`, raw queries, emails, or tokens into high-cardinality metric labels. In logs/traces, record query template IDs, index version, latency, status, and sanitized correlation IDs; never log credentials or full `_source` payloads with sensitive data.

### Common Symptoms and Root-Cause Fixes

| Symptom | Likely Root Cause to Check | Fix at the Right Layer |
| --- | --- | --- |
| Searching "điện thoại" misses `title` | Using `term` on `text`, unexpected analyzer | `match` and `_analyze` |
| `term sku` returns 0 despite visible SKU | Field mapped as `text`, case/normalizer mismatch, wrong value | `keyword` mapping, exact query, verify source |
| Brand aggregation fails or spikes heap | `brand` is `text` | Use `keyword`/`brand.exact` instead of enabling `fielddata` |
| Price sorts 100 before 20 | Price mapped as string/keyword | Use numeric type and migrate |
| Query `black + 256GB` matches product lacking that combo | `variants` is a plain object array | `nested` mapping and nested query |
| Document update rejected | `dynamic: strict` saw undeclared/wrong-type field | Schema migration or fix producer |
| Field in `_source` cannot be filtered | `ignore_above`, `index: false`, mapping drift | Check mapping/field caps; reindex if needed |
| Alias swapped yet queries see old data | Indexer still writes v1, incomplete backfill, wrong alias | Versioned cutover and read/write aliases |
| Stale results right after MongoDB commit | Async projection or refresh lag | Freshness SLO, watermarks, source fallback reads |
| Results from another tenant | Missing tenant filter or trusting client input | Authorization + tenant-scoped queries |
| Bulk HTTP 200 yet items missing | Ignored per-item errors | Inspect every bulk item; retry/repair |
| Keyword sort violates Vietnamese alphabetical order | Relies on lexicographic byte order | Dedicated sort key or collation strategy |

## 17. Testing Mappings and Queries on Representative Data

A Java unit test checking that a JSON string contains `"type":"text"` does not prove the index analyzes, searches, sorts, or aggregates correctly. Test against an Elasticsearch/OpenSearch instance matching **production's version and distribution**.

| Scenario | Sample Data | Must Verify |
| --- | --- | --- |
| Title match | `"Điện thoại thông minh"`, query `"điện thoại"` | Matches expected tokens |
| Exact SKU | `"DT-001-Pro"` | `term` matches strictly; case policy consistent |
| Wrong query on field | `term title:"Điện thoại"` | Demonstrates why matches miss |
| Match phrase | `"Điện thoại thông minh"` vs. reordered words | Follows token positions/`slop` |
| Vietnamese diacritics | `"điện"` vs. `"dien"` | Folding matches requirements without merging distinct brands wrongly |
| Exact title cap | Title longer than `ignore_above` | `_source` retained; `.exact` subfield unindexed |
| Status filter | `ACTIVE` vs. `INACTIVE` | Strict filtering without distorting scores |
| Numeric price | 20, 100, 12990000 | Numeric sort and range ordering |
| Brand aggregation | 2 `Sao Viet` and 1 `SAO VIET` | Buckets follow chosen normalizer |
| Nested variants | `black/128GB` and `white/256GB` | Does not falsely match `black+256GB` |
| Null/absent | `null`, `[]`, `""`, missing field | `exists`/sort/missing behavior exact |
| Dynamic strict | Producer sends `price_minor` instead of `priceMinor` | Index rejects explicitly; no new field created |
| Multi-field migration | Docs created before adding `.exact` | Reindex/`update_by_query` before relying on subfield |
| Partial bulk error | One valid item, one wrong-type item | Valid item succeeds; item error detected |
| Refresh timing | Query immediately after index | Freshness matches refresh model; never promise instant sync |
| Tenant isolation | T-1 and T-2 share SKU | Only authorized tenant returned |
| Query injection | Input containing JSON/Cypher-like syntax | Stays inside parameter value; query shape unaltered |
| Source/projection lag | MongoDB updates Product before index catches up | API/metrics reflect projection lag |
| Alias rollback | v1 and v2 differ in analyzer | Versioned cutover and tested rollback |
| High-cardinality aggregation | Many brands/categories | Measure buckets, latency, and error bounds |

### Minimum Test Dataset

```json
[
  {
    "tenantId": "T-1", "productId": "P-101",
    "sku": "DT-001-Pro", "title": "Điện thoại thông minh",
    "brand": "Sao Viet", "status": "ACTIVE", "priceMinor": 20
  },
  {
    "tenantId": "T-1", "productId": "P-102",
    "sku": "DT-002", "title": "Ốp lưng điện thoại",
    "brand": "SAO VIET", "status": "ACTIVE", "priceMinor": 100
  },
  {
    "tenantId": "T-2", "productId": "P-101",
    "sku": "DT-001-Pro", "title": "Điện thoại khác",
    "brand": "Sao Viet", "status": "INACTIVE", "priceMinor": 30
  }
]
```

This dataset is **tailored for testing text/keyword, tenant isolation, and sorting**, not a complete document payload for the `dynamic: strict` mapping if other fields are required by an exercise. Undeclared fields must not be added arbitrarily; declared fields left out may be omitted depending on schema contract. When testing normalized brand aggregation, `Sao Viet` and `SAO VIET` are expected to merge if the normalizer works as configured—run the actual query rather than inferring from the normalizer name.

### PASS, FAIL, and INCONCLUSIVE

- **PASS:** mappings and queries execute against a real configured index, match expected oracle records/buckets/sorts, leak no tenant data, and stay within performance budgets.
- **FAIL:** dropped records due to bad mapping, wrong-type sorting, token contract violation, cross-tenant exposure, or out-of-sync alias/indexer cutover.
- **INCONCLUSIVE:** insufficient data, wrong engine version, incomplete refresh, fault injection failing to trigger partial errors, or missing watermarks to verify freshness.

Never run cluster-wide reindexes or swap shared production aliases just for demos. Test on authorized indexes/clusters with resource caps.

## 18. Capstone Exercise: Java Product Search with text, keyword, and MongoDB Sync

An e-commerce platform uses MongoDB as the authoritative Product store, Redis for price/availability caching, Cassandra for history, and Neo4j for customer–product relationships. Elasticsearch/OpenSearch serves search and filtering on a read model.

Required APIs:

```text
GET /products/search?q=dien%20thoai&brand=Sao%20Viet&maxPrice=15000000
GET /products/by-sku/{sku}
GET /products/facets?category=mobile
```

Data characteristics:

- `tenantId`, `productId`, and `sku` must preserve exact identity per tenant.
- `title` and `description` are Vietnamese text, potentially requiring accented/unaccented search per contract.
- `brand`, `status`, `currency`, and `tags` are categorical fields.
- `priceMinor` is an integer, `available` is boolean, `createdAt` is a date.
- `variants` is an array of objects with `color`/`size`/`stock`; filters must match within the same variant.
- MongoDB emits versioned outbox events; the search index may lag and requires mapping migration when analyzers change.

**Hands-on tasks:**

1. Build a **field → type → analyzer/normalizer → query → sort/aggregation → null policy** table for the full schema.
2. Create `products-search-v1` with explicit mapping and `dynamic: strict`; justify `keyword` for IDs, `text` for `title`, and `long` for prices.
3. Add `title.exact` as a `keyword` subfield. Write a `match` query on `title` and a `term` query on `title.exact`; show why `term` directly on `title` is an anti-pattern.
4. Use `_analyze` to inspect `"Điện thoại thông minh"`, `"dien thoai"`, brand names, and Unicode diacritics; formalize the Vietnamese policy from test output.
5. Write a `bool` query combining tenant filter, status filter, price range, title `match`, and numeric price sort. Explain filtering vs. relevance scoring.
6. Write a brand aggregation, evaluate normalizers, and contrast `keyword` buckets against `text` tokens.
7. Write a `nested` query for `black + 256GB`; verify it **does not** match the sample `black/128GB + white/256GB` product.
8. Write a Java repository using the engine-appropriate client/serializer, binding inputs as **values**, mapping JSON responses to DTOs with type checks, size caps, and timeouts.
9. Propose a v2 reindex strategy changing `brand` from `text` to `keyword`, using read/write aliases and event replay/checkpoints without losing updates.
10. Write tests for partial bulk errors, refresh lag, titles exceeding `ignore_above`, nulls/arrays/strict mapping, and cross-tenant queries; measure P95/P99, heap/`fielddata`, and projection lag.

**Reference checkpoints:**

- `tenantId/productId/sku/status` are `keyword`; `title/description` are `text`; `title.exact` is a `keyword` subfield; `priceMinor` is `long`, `available` is `boolean`, `createdAt` is `date`.
- `match` runs analysis for content search; `term` targets exact `keyword` values. Phrase or unaccented matching requires choosing appropriate analyzers/normalizers and inspecting real tokens.
- `terms` aggregations/sorting on `keyword` brands generally outperform `text`; `doc_values` do not replace the primary source and `fielddata` is not a free fix.
- Multi-variant object arrays need `nested` to keep attributes coupled per element; regular objects cross-match falsely.
- Dynamic mapping can mis-infer types; explicit mappings and migrations prevent producer/consumer drift.
- Bulk indexing can partially succeed; refresh is near-real-time and MongoDB projection is asynchronous. Never treat a search hit as proof of a synchronized commit across MongoDB, Redis, Cassandra, and Neo4j.

**Key takeaway:** **mapping defines query semantics**. `text` tokenizes strings for full-text search, whereas `keyword` preserves intact values for exact filtering, sorting, and aggregations; multi-fields combine both when needed. Choose analyzers and normalizers around language and business identity, verify with `_analyze` and integration tests, and operate the index as a versioned read model with refresh lag, reindex/alias workflows, and reconciliation against the authoritative source.
