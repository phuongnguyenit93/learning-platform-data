# Normalizing Keywords with a Normalizer

## 1. Why Normalize a Keyword Field?

In the **Text Analysis** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, we have explored how Elasticsearch turns document data into searchable structures. When studying mappings, analyzers, Query DSL, and relevance scoring, a frequent question arises: **if a field is not full-text prose, how does Elasticsearch normalize its value?**

Consider three product documents:

```json
{"sku":"CF-001","brand":"Cà Phê Việt","category":"ĐỒ UỐNG"}
{"sku":"CF-002","brand":"Ca Phe Viet","category":"đồ uống"}
{"sku":"CF-003","brand":"CÀ PHÊ VIỆT","category":"Đồ Uống"}
```

For the purposes of a product search system, all three `brand` values represent the same brand label, and `category` differs only in letter case. Yet if indexed as ordinary `keyword` strings, they are distinct values:

- `"Cà Phê Việt"` differs from `"Ca Phe Viet"` because of Vietnamese diacritics.
- `"CÀ PHÊ VIỆT"` differs from `"Cà Phê Việt"` because of letter case.
- `"ĐỒ UỐNG"` differs from `"đồ uống"` when matching verbatim against indexed bytes/terms.

We want to filter by canonical label and aggregate statistics **without splitting the brand into separate words**. This is the ideal use case for a **normalizer**.

A **normalizer** is a mechanism that normalizes **a single `keyword` field value into a single token** before indexing and when processing applicable search queries on that field. A normalizer can apply steps such as lowercasing and diacritic folding, but **it does not use a tokenizer to split the string into multiple tokens**.

In the example above, a normalizer can turn:

```text
"Cà Phê Việt"  ─┐
"Ca Phe Viet"   ├──> "ca phe viet"
"CÀ PHÊ VIỆT"  ─┘
```

This changes exact matching, filtering, bucket aggregations, and sorting. At the same time, it can **erase distinctions** between two values that are distinct in the business domain. Therefore, a normalizer must be designed as a **data rule**, not just a trick to reduce failed queries.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish an `analyzer` on a `text` field from a `normalizer` on a `keyword` field.
2. Configure a normalizer under `analysis.normalizer` and attach it in a mapping.
3. Apply `lowercase`, `asciifolding`, and mapping character filters intentionally.
4. Test normalizer output with the Analyze API.
5. Observe the impact on `term` queries, `terms` aggregations, `sort`, and multi-fields.
6. Understand the difference between the value stored in `_source` and the indexed value.
7. Recognize data collisions, Vietnamese limitations, impacts on SKUs/IDs, and mapping migration strategies.
8. Evaluate normalizers in Java/Spring Data Elasticsearch application design.

## 2. Analyzers and Normalizers: Similar Purpose, Different Output

Elasticsearch uses **analysis** to turn input strings into units searchable in the Lucene index. For a `text` field, an analyzer typically consists of these stages:

```mermaid
flowchart LR
    A["Input string"] --> B["Character filters"]
    B --> C["Tokenizer"]
    C --> D["Token filters"]
    D --> E["One or more tokens"]
```

For example, with `"Tai nghe Bluetooth"`, an analyzer that splits words can emit tokens such as `tai`, `nghe`, and `bluetooth`. This fits **full-text search** using `match`, `multi_match`, or queries that evaluate word-level relevance.

A normalizer has a shorter pipeline:

```mermaid
flowchart LR
    A["Single keyword value"] --> B["Character filters (if any)"]
    B --> C["Compatible token filters"]
    C --> D["Exactly one normalized token"]
```

A normalizer **has no custom tokenizer** like an analyzer: the entire value remains one unit. `"Tai nghe Bluetooth"` becomes `"tai nghe bluetooth"`, not three separate tokens.

| Criterion | `analyzer` on `text` | `normalizer` on `keyword` |
| --- | --- | --- |
| Primary purpose | Split and normalize text for full-text search | Normalize the entire value for exact matching and keyword operations |
| Tokenizer | Yes, decides how words are split | No tokenizer declared; must output a single token |
| Output token count | Can be 0, 1, or many tokens | One token for a valid normalizer design |
| Sample input | `"Tai nghe Bluetooth"` | `"Tai nghe Bluetooth"` |
| Sample output | `tai`, `nghe`, `bluetooth` | `"tai nghe bluetooth"` |
| Field mapping | `"type": "text"` | `"type": "keyword"` |
| Typical queries | `match`, `multi_match`, phrase queries | `term`, `terms`, exact filtering, aggregations, sorting |
| Cost & impact | Multi-token inverted index, relevance scoring | Normalized keyword value used for lookup and typically doc values |
| Best suited for | Titles/descriptions searched by word | Categories, brands, tags, statuses, or strings treated as atomic values |

**Do not use a normalizer to solve Vietnamese word segmentation, stemming, stop words, or multi-token synonyms.** Those requirements belong in full-text analyzer design or pre-indexing normalization pipelines.

### 2.1. A Multi-Word Keyword Is Still One Keyword

Suppose `brand = "Cà Phê Việt"` is normalized to `"ca phe viet"`:

- A `term` query with the **entire normalized string** can match.
- A `term` query with only `"phe"` will not match the whole keyword.
- If you need to match the individual word "phê", you must use an appropriate `text` field or a different strategy.

This distinction is critical: **stripping diacritics does not equal full-text search**.

### 2.2. One Document May Need Both Views

A product name `"Tai nghe không dây"` might need:

- `display_name` of type `text` for searching individual tokens.
- `display_name.exact` of type `keyword` with a normalizer for matching/grouping the whole string.

This is why Elasticsearch supports **multi-fields**: a single value in `_source` is indexed in multiple ways depending on query needs.

## 3. When Does a Normalizer Run?

For a `keyword` field with a normalizer, storage and lookup work as follows:

```mermaid
flowchart TB
    IN["JSON: brand = Cà Phê Việt"] --> N["Normalizer: ca phe viet"]
    N --> IDX["Lucene indexed term"]
    N --> DV["Doc values for keyword"]
    IN --> SRC["_source: keeps original JSON value"]
    Q["term query: CÀ PHÊ VIỆT"] --> N2["Normalize query value"]
    N2 --> IDX
    IDX --> H["Return matching documents"]
    SRC --> H
```

Key points:

- **At index time:** the normalizer converts the field value into canonical form for indexing and field-value structures.
- **At search time:** Elasticsearch can also normalize the query value for compatible keyword queries, such as `term` or related query parsers.
- **In `_source`:** the source JSON keeps the value sent by the client, unless an application/ingest pipeline explicitly transforms it or source storage is altered.
- **Aggregations and sorting:** normally operate on the normalized indexed/doc-value representation of the keyword field.
- **Not all queries follow identical normalization rules:** wildcard, regexp, scripts, or external client processing have their own semantics. Test directly on your target version and query types rather than assuming all behave like `term`.

For example, `_source.brand` may remain `"CÀ PHÊ VIỆT"` while a `terms` aggregation bucket key on `brand` is `"ca phe viet"`. This is **expected behavior**, not a sign that Elasticsearch corrupted source data.

## 4. Common Normalization Operations

### 4.1. Lowercasing with `lowercase`

`lowercase` converts supported uppercase letters to lowercase:

```text
"Audio"      -> "audio"
"AUDIO"      -> "audio"
"ĐỒ UỐNG"    -> "đồ uống"
"đồ uống"    -> "đồ uống"
```

Lowercasing **does not strip diacritics**. `"Cà Phê"` and `"Ca Phe"` remain distinct if you only use `lowercase`.

### 4.2. Diacritic Folding with `asciifolding`

`asciifolding` maps many accented or extended Unicode characters to near-equivalent ASCII forms:

```text
"Café"       -> "Cafe"
"Cà Phê"     -> "Ca Phe"
"ÂM THANH"   -> "AM THANH"
```

Combined with `lowercase`:

```text
"CÀ PHÊ"     -> "ca phe"
"Ca Phe"     -> "ca phe"
"Café"       -> "cafe"
```

**Important Vietnamese note:** how special letters such as `đ`/`Đ` are converted must be verified against the actual filter and version; do not assume an arbitrary folding setup transforms every letter according to your business conventions. If you want an explicit `đ → d` and `Đ → D` rule, add a **mapping character filter** as shown below.

### 4.3. Character Filters for Special Cases

A **mapping char filter** replaces specific input character sequences before token filters run:

```text
"Đà Nẵng"  ->  "Da Nang"  ->  "da nang"
  mapping       folding      lowercase
```

Inside a normalizer, any character filter must still respect the requirement to emit **a single token**. Not every filter usable in an analyzer is valid in a normalizer.

### 4.4. Post-Normalization Collisions Are a Data Risk

`asciifolding` can make **words with different meanings** collide:

```text
"ma"  ─┐
"má"  ─┤
"mà"  ─┼──> "ma"
"mạ"  ─┘
```

That may be acceptable for an unaccented search filter, **but unacceptable** for legal identifiers, keywords whose accents distinguish meaning, or values requiring strict accuracy.

**A normalizer is not a business-data validation tool.** Before folding, answer: should two values differing only in diacritics or case genuinely be treated as the exact same entity?

## 5. Creating a Custom Normalizer in Elasticsearch

Let's create a practice index named `products-normalizer-lab`. We define two normalizers for comparison:

- `lower_only`: lowercases only.
- `fold_vi`: maps `đ/Đ` per an explicit rule, lowercases, and folds diacritics with `asciifolding`.

Normalizers are declared under `settings.analysis.normalizer` and referenced by the `normalizer` property of a `keyword` field in the mapping.

```http
PUT /products-normalizer-lab
{
  "settings": {
    "analysis": {
      "char_filter": {
        "vi_d_mapping": {
          "type": "mapping",
          "mappings": [
            "Đ => D",
            "đ => d"
          ]
        }
      },
      "normalizer": {
        "lower_only": {
          "type": "custom",
          "filter": ["lowercase"]
        },
        "fold_vi": {
          "type": "custom",
          "char_filter": ["vi_d_mapping"],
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
      "brand": {
        "type": "keyword",
        "normalizer": "fold_vi",
        "fields": {
          "case_only": {
            "type": "keyword",
            "normalizer": "lower_only"
          },
          "verbatim": {
            "type": "keyword"
          }
        }
      },
      "category": {
        "type": "keyword",
        "normalizer": "lower_only"
      },
      "display_name": {
        "type": "text",
        "fields": {
          "exact": {
            "type": "keyword",
            "normalizer": "fold_vi",
            "ignore_above": 256
          }
        }
      },
      "price": {
        "type": "long"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

### 5.1. Design Rationale

| Field | Mapping | Intent |
| --- | --- | --- |
| `sku` | `keyword`, no normalizer | Preserves exact product code for exact lookup |
| `brand` | `keyword` with `fold_vi` | Enables filtering/grouping brands regardless of case and many diacritic variations |
| `brand.case_only` | `keyword` multi-field with `lower_only` | Case-insensitive while preserving diacritics |
| `brand.verbatim` | `keyword` multi-field, no normalizer | Exact match on the raw entered value |
| `category` | `keyword` with `lower_only` | Groups category labels differing only in case |
| `display_name` | `text` | Full-text search using an analyzer |
| `display_name.exact` | `keyword` multi-field with `fold_vi` | Filters/sorts on the full normalized product name |
| `price` | `long` | Numeric filtering and aggregations; no normalizer |
| `created_at` | `date` | Time filtering/sorting; no normalizer |

The same `brand` string is indexed in **three ways**. We do not have to send three separate fields in `_source`. In exchange, each multi-field adds indexed data and storage overhead. Only create variants that are actually queried.

`dynamic: "strict"` merely keeps the lab schema clean: unmapped fields are rejected. It is independent of normalizer functionality.

### 5.2. Why Do Normalizers Attach to `keyword` Rather Than `text`?

If `display_name` is `text`, the `analyzer` property configures text analysis. Do not declare `normalizer` directly on a `text` `display_name`.

Instead, add a `display_name.exact` subfield of type `keyword` and reference the normalizer. This preserves both needs: word search and exact whole-string operations.

### 5.3. Can Built-In Normalizers Be Used?

Some Elasticsearch setups support built-in normalizers such as `lowercase`. However, this example **defines named custom normalizers** so you can clearly see the pipeline, add character filters, and test output. For your specific version, always verify supported normalizers and filters rather than assuming every analyzer token filter works inside a normalizer.

## 6. Testing with the Analyze API Before Ingestion

`_analyze` is essential when working with text analysis. For a normalizer declared on an index, call:

```http
POST /products-normalizer-lab/_analyze
{
  "normalizer": "fold_vi",
  "text": "CÀ PHÊ VIỆT"
}
```

The expected result is **one token** shaped like:

```json
{
  "tokens": [
    {
      "token": "ca phe viet",
      "start_offset": 0,
      "end_offset": 11,
      "type": "word",
      "position": 0
    }
  ]
}
```

The offset/type/position fields above **only illustrate response structure**; exact offset values must be read from your live Elasticsearch response and may differ. What to verify is that `tokens` contains **one token** whose value is `ca phe viet`.

Check the lowercase-only mode:

```http
POST /products-normalizer-lab/_analyze
{
  "normalizer": "lower_only",
  "text": "CÀ PHÊ VIỆT"
}
```

Here the expected token is `"cà phê việt"`: lowercased **without stripping diacritics**.

Test the `Đ` character example:

```http
POST /products-normalizer-lab/_analyze
{
  "normalizer": "fold_vi",
  "text": "ĐÀ NẴNG"
}
```

If the character filter and folding apply properly, the expected token is `"da nang"`.

### 6.1. Testing by Mapped Field

You can tell the Analyze API to use the analysis configuration of a mapped field:

```http
POST /products-normalizer-lab/_analyze
{
  "field": "brand",
  "text": "CÀ PHÊ VIỆT"
}
```

`brand` is mapped as `keyword` with `fold_vi`, so the expected output remains `"ca phe viet"`. Similarly:

```http
POST /products-normalizer-lab/_analyze
{
  "field": "brand.case_only",
  "text": "CÀ PHÊ VIỆT"
}
```

The expected token is `"cà phê việt"`.

**Testing tip:** if the output produces multiple tokens or an unexpected token, hold off on indexing data. Inspect the normalizer, character filters, field name, and Elasticsearch version. Maintaining a suite of `input → expected token` test pairs prevents data consistency bugs later.

### 6.2. Recommended Test Cases Table

| Input | `lower_only` | `fold_vi` | Meaning |
| --- | --- | --- | --- |
| `AUDIO` | `audio` | `audio` | Case conversion |
| `CÀ PHÊ VIỆT` | `cà phê việt` | `ca phe viet` | Case conversion and diacritic folding |
| `Ca Phe Viet` | `ca phe viet` | `ca phe viet` | Matches accented form |
| `ĐÀ NẴNG` | `đà nẵng` | `da nang` | Explicit rule for `Đ/đ` |
| `ma` and `má` | `ma` and `má` | Both become `ma` | Post-folding collision |
| `CF-001` | `cf-001` | `cf-001` | Unsuitable if SKUs must remain case-sensitive |

This table reflects expectations for **the custom configuration defined here**, not a promise that default normalizers across all Elasticsearch versions behave identically.

## 7. Ingesting Documents to Observe Live Results

After creating `products-normalizer-lab`, write four documents:

```http
PUT /products-normalizer-lab/_doc/1?refresh=wait_for
{
  "sku": "CF-001",
  "brand": "Cà Phê Việt",
  "category": "ĐỒ UỐNG",
  "display_name": "Cà phê phin truyền thống",
  "price": 45000,
  "created_at": "2026-11-01"
}
```

```http
PUT /products-normalizer-lab/_doc/2?refresh=wait_for
{
  "sku": "CF-002",
  "brand": "Ca Phe Viet",
  "category": "đồ uống",
  "display_name": "Cà phê rang mộc",
  "price": 89000,
  "created_at": "2026-11-02"
}
```

```http
PUT /products-normalizer-lab/_doc/3?refresh=wait_for
{
  "sku": "CF-003",
  "brand": "CÀ PHÊ VIỆT",
  "category": "Đồ Uống",
  "display_name": "CÀ PHÊ PHA MÁY",
  "price": 65000,
  "created_at": "2026-11-03"
}
```

```http
PUT /products-normalizer-lab/_doc/4?refresh=wait_for
{
  "sku": "CF-004",
  "brand": "Cà Phê Việt Nam",
  "category": "ĐỒ UỐNG",
  "display_name": "Cà phê nguyên chất",
  "price": 95000,
  "created_at": "2026-11-04"
}
```

`refresh=wait_for` makes the lab wait until new writes are refreshed and searchable; it is not the optimal default for all production writes. For large ingestions, consider the Bulk API and an appropriate refresh strategy.

Count documents:

```http
GET /products-normalizer-lab/_count
```

If the index is fresh with only these four documents and all four writes succeeded, `count` is expected to be **4**.

### 7.1. Is `_source` Rewritten Without Diacritics?

```http
GET /products-normalizer-lab/_doc/1
GET /products-normalizer-lab/_doc/3
```

In document 1, `_source.brand` is still `"Cà Phê Việt"`. In document 3, `_source.brand` is still `"CÀ PHÊ VIỆT"`. A `keyword` normalizer **does not modify `_source` content by default**.

This is the distinction between **display value** and **indexed value**. When building the UI, decide clearly whether to display the raw string, a canonical business-managed label, or a preferred name from a brand dictionary.

## 8. `term` Queries: Exact Matching on Normalized Keywords

### 8.1. A Single `term` Query Matches Three Documents

```http
GET /products-normalizer-lab/_search
{
  "query": {
    "term": {
      "brand": "CÀ PHÊ VIỆT"
    }
  }
}
```

With `brand` mapped to `fold_vi`, the variants in the first three documents are normalized to the same keyword `ca phe viet`. Expected hits are `_id` **1, 2, 3**; document 4 does not match because `"ca phe viet nam"` is a different string.

Try an unaccented query:

```http
GET /products-normalizer-lab/_search
{
  "query": {
    "term": {
      "brand": "ca phe viet"
    }
  }
}
```

The expected result is the same set of three documents. On a `keyword` field with a normalizer, the `term` query value is normalized accordingly.

**Do not confuse with full-text `match`:** `term` does not split `"ca phe viet"` into three separate words; it looks up the whole normalized keyword value.

### 8.2. Lowercase Only: `brand.case_only`

```http
GET /products-normalizer-lab/_search
{
  "query": {
    "term": {
      "brand.case_only": "cà phê việt"
    }
  }
}
```

Expected to match documents 1 and 3, but not document 2 because `"ca phe viet"` lacks diacritics. This is useful when business logic wants **case-insensitive matching while preserving Vietnamese diacritics**.

### 8.3. Verbatim Matching: `brand.verbatim`

```http
GET /products-normalizer-lab/_search
{
  "query": {
    "term": {
      "brand.verbatim": "CÀ PHÊ VIỆT"
    }
  }
}
```

Expected to match only document 3 because `brand.verbatim` has no normalizer. Applications can use this field when matching the exact original input.

### 8.4. Can Case-Insensitive Queries Replace Normalizers?

Some Elasticsearch keyword queries support case-insensitive options such as `case_insensitive` in supported contexts and versions. However:

- It is not equivalent to **a canonical index-time data normalization rule**.
- It does not automatically strip diacritics or map `Đ/đ` per business conventions.
- Aggregations and sorting on the original field will still see distinct unnormalized variants.
- Do not assume all query types share the same parameter or semantics.

If you need **search, filtering, aggregations, and sorting** to agree on a canonical form, a mapping-level normalizer is usually better than adding per-query workarounds.

## 9. `terms` Aggregations: Normalizers Change How Buckets Group

On normalized `brand`:

```http
GET /products-normalizer-lab/_search
{
  "size": 0,
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 10
      }
    }
  }
}
```

With the four sample documents, the expected buckets look like:

```json
{
  "aggregations": {
    "brands": {
      "buckets": [
        {
          "key": "ca phe viet",
          "doc_count": 3
        },
        {
          "key": "ca phe viet nam",
          "doc_count": 1
        }
      ]
    }
  }
}
```

This is an abbreviated snippet, not the full response; metadata and exact ordering can vary as data changes.

If we switch the aggregation to `brand.verbatim`:

```http
GET /products-normalizer-lab/_search
{
  "size": 0,
  "aggs": {
    "brands_as_entered": {
      "terms": {
        "field": "brand.verbatim",
        "size": 10
      }
    }
  }
}
```

`"Cà Phê Việt"`, `"Ca Phe Viet"`, and `"CÀ PHÊ VIỆT"` become separate buckets because the field is unnormalized. This is a simple way to verify a normalizer's impact on group-by operations.

### 9.1. Why Bucket Keys May Not Be Suitable for Display

`"ca phe viet"` works well as a unified key for filtering, but it is not a polished or properly formatted brand label for a UI. Never assume an aggregation key should be shown directly as the official brand name.

Better design patterns:

- Store a stable **brand ID** as the grouping key and look up display labels from master brand data.
- Maintain a **canonical display name** in the application domain.
- Use a representative document's `_source` only for illustration, rather than treating an arbitrary string in the data as canonical.
- If you need to report on spelling variants, aggregate on the unnormalized field instead of the folded field.

### 9.2. Normalizers Can Reduce Cardinality, but Are Not Free

Merging distinct strings into one key reduces unique terms and bucket counts. However, index-time normalization still has processing cost, and adding multiple multi-fields increases Lucene/doc-values storage. At scale, measure cardinality, index size, latency, and business accuracy.

## 10. Sorting and the Scope of Normalization

Try sorting by brand:

```http
GET /products-normalizer-lab/_search
{
  "size": 10,
  "query": {
    "match_all": {}
  },
  "sort": [
    { "brand": { "order": "asc" } },
    { "sku": { "order": "asc" } }
  ]
}
```

On `brand`, sorting uses the normalized keyword value, so all three `"Cà Phê Việt"` variants sit together in the same value group. `sku` acts as a secondary sort key for deterministic ordering among documents with equal brands.

If you sort on `brand.verbatim`, the order is based on unnormalized raw strings and can differ.

**Do not confuse lexicographical sorting on normalized strings with natural language collation.** `a, â, b` ordering, uppercase rules, Vietnamese diacritics, and locale conventions are not solved by `lowercase + asciifolding`.

If business requirements demand **locale-aware collation** (such as Vietnamese alphabetical sorting), design an appropriate sort key or use collation features supported by your Elasticsearch environment. Plugins such as ICU, when available and properly installed, are one option to explore. Do not treat diacritic stripping as a complete Vietnamese sorting algorithm.

### 10.1. Sorting on a Normalized Multi-Field

```http
GET /products-normalizer-lab/_search
{
  "sort": [
    { "display_name.exact": { "order": "asc" } }
  ],
  "_source": ["sku", "display_name", "brand"]
}
```

This query sorts by the **entire normalized `display_name` string**, not by BM25 score. The `text` field `display_name` remains available for full-text queries in Query DSL.

## 11. Multi-Fields: Avoiding Information Loss When Multiple Match Modes Are Needed

In the lab example, `brand` has three representations:

```text
_source.brand = "Cà Phê Việt"
        │
        ├── brand            → "ca phe viet"  (folded + lowercase)
        ├── brand.case_only  → "cà phê việt"  (lowercase)
        └── brand.verbatim   → "Cà Phê Việt"  (unnormalized)
```

The same input value maps to three term views serving three distinct business requirements. This is far cleaner and more predictable than having the application guess how to rewrite strings for every query.

### 11.1. Multi-Fields Do Not Add Properties to `_source`

When reading:

```http
GET /products-normalizer-lab/_doc/1
```

do not expect to see `brand.case_only` or `brand.verbatim` as separate keys inside `_source`. They are **secondary indexed subfields** derived from `brand`, not JSON properties submitted by the client.

If you need to inspect the normalized values in a search response for debugging, check the `fields` parameter on supported field types or run `_analyze` directly. Retrieval and display of doc values depend on field types and version; do not conflate `_source` with inverted index/doc-values contents.

### 11.2. Why Keep an Unnormalized Field for IDs?

For instance, `sku` is an identifier. Folding diacritics or case can make two distinct IDs collide on lookup, especially when codes follow case-sensitive conventions.

Never attach a normalizer by default to:

- `_id` or business keys simply to make manual typing easier.
- Auth tokens, secret keys, or hashes.
- Identifiers that are case- or diacritic-sensitive by contract.
- Access-control fields or tenant IDs unless you have proven normalization cannot cause collisions.

If you want forgiving SKU lookup for user input, create a **secondary search field** with explicit rules while keeping the primary key strictly exact.

## 12. Normalizers, Analyzers, and Character Filters in Vietnamese

Vietnamese data introduces specific considerations:

1. **Tone marks** carry semantic differences. Folding diacritics boosts recall at the cost of precision.
2. **Letters `đ` and `Đ`** should not be handled by unverified assumptions; if converting them to `d/D`, declare the mapping explicitly and test it.
3. **Spaces** are not necessarily word boundaries. A keyword normalizer keeps the entire string as one unit and does not perform compound word segmentation.
4. **Unicode normalization (NFC/NFD):** visually identical characters can be encoded as different code point sequences. Folding or character filters may behave differently; normalize input Unicode per application policy and test against real datasets.
5. **Spelling variants and synonyms** do not vanish with lowercasing and folding alone. `"ĐTDĐ"` and `"điện thoại di động"` remain two completely different keywords.
6. **Data contract issues:** if one system sends `"TP.HCM"` and another sends `"Thành phố Hồ Chí Minh"`, a simple normalizer cannot infer they denote the same city.

### 12.1. Avoid Applying One Normalizer to Every Field

| Field | Strategy to Consider | Reason |
| --- | --- | --- |
| `brand` | Keyword with normalizer, plus raw field or brand ID | Consolidates spelling/case variants within safe bounds |
| `category` | `lowercase` keyword or canonical business category code | Stable filtering/aggregations |
| `name` | `text` with suitable analyzer, plus `name.exact` if needed | Full-text and exact match serve different purposes |
| `city` | Canonical keyword/ID from a controlled location dictionary | Abbreviations cannot be resolved by folding |
| `sku` | Unfolded keyword or secondary search subfield | Preserves identifier integrity |
| `price` | Numeric type | Normalizer not applicable |
| `created_at` | Date type | Normalizer not applicable |
| `embedding` | Appropriate vector field type for your version | Keyword normalizers do not apply to vectors |

A normalizer is one piece of mapping design; it does not replace query analysis, business normalization pipelines, or master data governance.

## 13. Common Mistakes and How to Diagnose Them

| Symptom | Common Cause | How to Verify / Fix |
| --- | --- | --- |
| `term` on `brand` fails to match as expected | Field has no normalizer or normalizer misses a specific variant | `GET /_mapping`, `POST /_analyze` |
| Query `"phe"` fails to match `"ca phe viet"` | `keyword` remains a single token | Use a `text` field for full-text search |
| Aggregation shows multiple buckets for the same brand | Data varies in diacritics/case; agg targets raw field | Target the normalized field or canonical brand ID |
| Aggregation merges two different names | Folding is too aggressive, causing semantic collision | Switch to lowercase-only or group by ID |
| Sort order does not follow Vietnamese alphabet | Normalizers do not provide locale-aware collation | Design a dedicated sort key/collation |
| `_source` still shows accents/uppercase | Normalizers only affect the indexed representation | Expected behavior; use a canonical display label |
| Tried attaching a normalizer to a `text` field | Wrong field type | Use an analyzer or a `keyword` multi-field |
| Tried using a tokenizer inside a normalizer | Violates the single-token requirement | Use only supported character/token filters |
| Changed normalizer, yet old data stays unchanged | Index was already indexed under the old mapping | Create a new index and reindex systematically |
| `SKU` values collide unexpectedly | Normalizer stripped case/diacritic distinctions | Keep the primary key raw; separate search fields |
| Input from two clients behaves differently | Differing Unicode forms, whitespace, or ingest pipelines | Inspect source bytes, Analyze API, and pre-ingest data |
| After adding a multi-field, old docs lack values there | Existing docs are not automatically reindexed | Reindex or run update-by-query as planned |

### 13.1. Reading Back Live Mappings and Settings

```http
GET /products-normalizer-lab/_mapping
GET /products-normalizer-lab/_settings
```

Verify that:

- `brand.normalizer` is `fold_vi`.
- `brand.case_only.normalizer` is `lower_only`.
- `brand.verbatim` is `keyword` with no normalizer.
- `settings.analysis.normalizer.fold_vi` uses the expected character and token filters.
- No dynamic template is altering fields unexpectedly.

### 13.2. Avoid Jumping Straight to Complex Queries When Debugging Normalization

When debugging, isolate layers sequentially:

1. Run `_analyze` to verify the emitted token.
2. Check `_mapping` and `_source`.
3. Run a direct `term` query on the target field.
4. Run a `terms` aggregation to inspect buckets.
5. Only then test `bool`, multi-index searches, or complex queries.

If step 1 already emits an unexpected token, adding boosts, scripts, or changing query types will not fix the root cause.

## 14. Never Arbitrarily Change a Normalizer on an Existing Populated Field

Mappings govern how data is indexed. Once a `keyword` field has a normalizer and holds indexed data, **you cannot treat changing the normalizer as a trivial config edit** and assume existing indexed terms update automatically.

For example, if an old index uses:

```json
{
  "brand": {
    "type": "keyword"
  }
}
```

and the new index requires:

```json
{
  "brand": {
    "type": "keyword",
    "normalizer": "fold_vi"
  }
}
```

the safe, controllable path is to **create a new index with the right settings/mapping and reindex the data**, rather than attempting in-place analysis changes on a populated field.

### 14.1. Index Migration Workflow

```mermaid
flowchart LR
    OLD["products-v1: raw brand"] --> COPY["_reindex / ingest pipeline"]
    COPY --> NEW["products-v2: normalized brand"]
    NEW --> QA["Compare mapping, counts, term queries, buckets"]
    QA --> SWAP["Switch read/write aliases per plan"]
    SWAP --> APP["Search application"]
```

Steps:

1. **Audit existing values:** identify pairs that will collide after folding and decide if any collision is dangerous.
2. **Create the new index:** configure normalizers and mappings before writing documents.
3. **Reindex data:** use `_reindex` or an equivalent ingest pipeline. Monitor mapping/type errors, document counts, and CPU/memory.
4. **Verify search behavior:** compare exact queries, aggregations, sorting, unaccented queries, and accented data.
5. **Handle concurrent writes:** a one-shot reindex does not sync updates occurring after the source read snapshot; plan dual-writes, CDC, or a cutover checkpoint.
6. **Controlled alias switch:** update read/write paths, monitor result quality, and keep a rollback plan.
7. **Delete the old index only** after confirming integrity and retention requirements.

Example reindex call (assuming both indexes exist and destination mapping is ready):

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

`_reindex` will not create `fold_vi` in the destination if you forgot to configure the destination index. Nor does it verify that two values colliding after normalization actually refer to the same business entity. Reindexing can be resource-intensive and must be controlled in production.

### 14.2. Using Aliases to Decouple Physical Index Names

Applications can target an alias `products-read` instead of `products-v1` directly. After preparing `products-v2` and verifying its data, use the Alias API to switch the alias to the new index.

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

This assumes `products-read` already exists and points to `products-v1`. For systems under continuous writes, design write aliases, change-capture sync, and the cutover window explicitly; an alias swap alone does not make the whole migration atomic at the data layer.

## 15. Designing for Java and Spring Data Elasticsearch Applications

In Java/Spring Boot, normalizers should be part of the **mapping contract** deployed via index templates or index initialization. Do not merely lowercase strings in the UI and assume the server handles everything identically.

### 15.1. Application Layer: Separating Canonical Data and Display Data

A clean data model might look like:

```json
{
  "brand_id": "brand-007",
  "brand": "Cà Phê Việt",
  "sku": "CF-001",
  "category_id": "beverages",
  "display_name": "Cà phê phin truyền thống"
}
```

Where:

- `brand_id` and `category_id` are stable codes for filtering, application-level joins, and aggregations.
- `brand` is the display label, supplemented with normalized multi-fields for fast lookup.
- `sku` is an exact identifier without automatic folding.
- `display_name` has a text analyzer for full-text search and a keyword subfield for sorting/exact matching.

Prefer canonical IDs when the system requires **business consistency across indexes, clusters, or languages**. Normalizers are great for handling free-form input variations, but they do not replace a master data dictionary.

### 15.2. Spring Data Elasticsearch: Mapping Considerations

In Spring Data Elasticsearch, `Keyword` fields and normalizer names can be expressed via annotations or mapping configuration, though **exact APIs, attribute names, and settings generation depend on the library version**. Illustrative example:

```java
@Document(indexName = "products-normalizer-lab")
public class ProductDocument {

    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    // Ensure the server-side mapping attaches the "fold_vi" normalizer.
    @Field(type = FieldType.Keyword)
    private String brand;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Text)
    private String displayName;

    @Field(type = FieldType.Long)
    private Long price;

    // Constructors/getters/setters per application design
}
```

The snippet illustrates field types and **does not generate the full normalizer settings in Elasticsearch by itself**. A simple class annotation is not enough to reproduce the full `char_filter`, `normalizer`, and multi-fields configuration from section 5. In real projects:

- Manage settings/mapping JSON as part of deployment migrations or index templates.
- Verify the actual mapping after index creation.
- Do not assume editing an annotation updates mappings on an existing populated index.
- Target the exact field in Query DSL (`brand`, `brand.case_only`, or `brand.verbatim`).
- Test with Vietnamese strings and collision cases before release.

### 15.3. What Should Integration Tests Verify?

An integration test suite against real Elasticsearch (container/lab, not just mocked clients) should confirm:

1. The index is created with the expected normalizers.
2. `_analyze` returns the single token `"ca phe viet"` for `"CÀ PHÊ VIỆT"`.
3. `term` on `brand` matches all three brand variants.
4. `term` on `brand.case_only` does not merge accented and unaccented data.
5. `term` on `brand.verbatim` matches only the exact raw string.
6. `terms` aggregation merges the four sample documents into two buckets.
7. `_source.brand` preserves the original spelling.
8. `sku` is not altered by any unintended normalizer.
9. With Vietnamese settings, NFC/NFD inputs and `Đ/đ` follow the chosen policy.

For large data volumes, also measure index size, ingest throughput, search latency, and cache behavior rather than relying solely on correctness over a handful of lab documents.

## 16. Workflow for Choosing a Normalizer in Real Systems

Answer in order:

1. **What is the field used for?** Full-text search, exact match, filtering, sorting, aggregation, ID, or display label?
2. **Does it need tokenization?** If yes, that is a `text` analyzer problem, not a keyword normalizer.
3. **Is case-insensitivity allowed?** If yes, `lowercase` is usually the simple starting point.
4. **Is diacritic stripping allowed?** If yes, `asciifolding` and Unicode rules must be tested thoroughly on real data.
5. **Does the value define identity?** For SKUs, tenant IDs, primary keys, or sensitive fields, avoid folding unless proven collision-free.
6. **Are multiple match strictness levels needed?** Design multi-fields, e.g., `brand` / `brand.case_only` / `brand.verbatim`.
7. **Is a canonical display label needed?** Maintain a brand ID or label dictionary at the business layer rather than using bucket keys as brand names.
8. **Does the index already hold data?** If indexed normalization must change, plan a migration/reindex.
9. **Are you querying across multiple indexes/clusters?** Ensure every source applies the same normalizer rules if merging results or aggregations consistently.
10. **Have you tested Vietnamese cases?** Include accented, unaccented, `Đ/đ`, mixed case, Unicode forms, and collision-prone pairs.

### Quick Decision Table

| Requirement | Recommendation |
| --- | --- |
| Search descriptions by word with BM25 relevance | `text` + appropriate analyzer |
| Case-insensitive category filtering | `keyword` + `lowercase` normalizer, or canonical category code |
| Grouping accented/unaccented brand variants | `keyword` + folding normalizer, after collision review |
| Exact match on raw string | `keyword` without normalizer |
| Sort by whole normalized label | `keyword` normalizer (accepting non-locale-collated order) |
| Sort by Vietnamese alphabetical rules | Validated dedicated sort key or collation |
| Filtering SKUs/IDs or authorization fields | Canonical identifier, exact comparison, no arbitrary folding |
| Both word search and whole-string matching | Multi-field `text` + normalized `keyword` |
| Schema change when index already has data | Create new index, reindex, verify, and swap alias |

## 17. Practice Exercises and Self-Check Questions

### Exercise A — Writing a Category Normalizer

Create index `category-normalizer-lab` with a `keyword` field `category` using only the `lowercase` normalizer. Ingest three documents with `"Electronics"`, `"ELECTRONICS"`, and `"electronics"`.

Tasks:

1. Run a `term` query with `"ELECTRONICS"`.
2. Run a `terms` aggregation on `category`.
3. Inspect `_source` for all three documents.
4. Explain why filtering and aggregation results agree while `_source` still differs.

### Exercise B — Custom Design for Vietnamese

Given `"Đà Nẵng"`, `"DA NANG"`, `"ĐÀ NẴNG"`, and `"Đà NẴng"`, design a policy that groups them into the same keyword when business rules allow.

Specify:

- Required character filters and token filters.
- Expected token after normalization.
- Cases that could accidentally be merged.
- Why the same policy should not be applied to all ID fields.

### Exercise C — Distinguishing `term` and `match`

You index `display_name = "Tai nghe Bluetooth"` with a `text` field and a lowercased `keyword` subfield.

Compare:

- `match` on `display_name` with `"Bluetooth"`.
- `term` on `display_name.exact` with `"tai nghe bluetooth"`.
- `term` on `display_name.exact` with `"bluetooth"`.

Explain why the outcomes differ even though the normalizer provides case-insensitivity.

### Exercise D — Detecting Loss of Data Distinction

A business has two labels `"ma"` and `"má"` representing two distinct product codes or meanings. If `asciifolding` is configured on the label field, what happens to a `terms` aggregation? Design a model using a stable ID that preserves business distinction while still allowing forgiving search input.

### Exercise E — Migrating a Normalizer

Index `products-v1` has a `brand` field of type `keyword` with no normalizer and already contains data. A new requirement asks to fold case and diacritics when filtering brands.

Plan the migration:

1. Identify pairs of existing values that will collide after normalization.
2. Create `products-v2` and a mapping with the normalizer.
3. Reindex, monitor errors, verify counts and terms.
4. Ensure updates occurring during reindexing are not lost.
5. Switch the alias, monitor, and prepare a rollback.

### Review Questions

1. What is the most important difference between a normalizer and an analyzer?
2. Does a normalizer support splitting a string into multiple words like a tokenizer?
3. Why is a normalized `keyword` field still unsuitable for searching a single word inside a phrase?
4. Does `lowercase` automatically strip Vietnamese diacritics?
5. Why should `Đ/đ` be tested explicitly when designing folding?
6. Does `_source.brand` automatically become an unaccented string after indexing?
7. Why can `terms` aggregation buckets differ from display labels in `_source`?
8. Does using a case-insensitive query automatically merge aggregation buckets by case?
9. Why should you not normalize all `sku`/`tenant_id` fields by default?
10. When a normalizer must be changed on a field that already has data, what is the safe solution?

**Key takeaway:** A `normalizer` is meant for `keyword` fields when you need to normalize **the entire value into a single token**. It keeps exact filtering, aggregations, and sorting consistent across case or diacritic variations, without replacing `text` analyzers or solving all business data rules. Choose normalization levels per field semantics, keep raw data when needed, test Vietnamese cases, and manage mapping changes through a controlled reindexing workflow.
