# Separating Fields by Language and Selecting Corresponding Analyzers

## 1. The Multilingual Search Problem

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch powers document indexing, full-text search, Query DSL, relevance scoring evaluation, aggregations, vector search, and integration from Java or Spring Data Elasticsearch. When a system serves multiple languages, a single product or article may have a Vietnamese version, an English version, and other translations. Each language has distinct word segmentation, stop words, morphological inflection, and orthography. A single analyzer usually cannot handle all content well.

Example product with two title translations:

| Language | Title |
| --- | --- |
| Vietnamese (`vi`) | `Giày chạy bộ nhẹ` |
| English (`en`) | `Lightweight running shoes` |

Users type `running`, `run`, or `giày chạy`. For English, the `english` analyzer provides stemming to connect inflectional variants such as `running` and `run`. For Vietnamese, Elasticsearch does not include a built-in analyzer named `vietnamese` in its standard language analyzer suite; `standard` is a starting point for experimentation, though it generally splits on Unicode word boundaries without fully understanding multi-syllable words like `chạy bộ`.

**Lesson objective:** organize data into **separate fields per language** so each field has an appropriate analyzer; select query fields based on the user's language; design fallbacks, evaluate relevance, and maintain mappings as languages are added.

After this lesson, learners will be able to:

1. Distinguish a document's source language, translation languages, and query language.
2. Design mappings containing `title.vi`, `title.en`, `description.vi`, and `description.en` with corresponding analyzers.
3. Distinguish **fields holding different translations** from **multi-fields applying multiple analyzers to the same value**.
4. Use `_analyze`, `match`, `multi_match`, and `bool` to verify locale-targeted queries.
5. Decide when to search within a single language, query fallbacks, filter by source language, or translate the query.
6. Understand the limits of `standard` on Vietnamese and when custom analyzers, word-segmentation pipelines, or new indices are needed.

## 2. Separating Three “Language” Concepts

In a multilingual system, the following three attributes are not necessarily identical:

| Concept | Example | Used for |
| --- | --- | --- |
| **Source language** (`source_language`) | Author wrote the original content in `vi` | Storing metadata, filtering by original publication source, or applying content policies. |
| **Translation language** | One document has both `title.vi` and `title.en` | Selecting analyzers and choosing the right display version for the reader. |
| **Query language** | User selects `en` UI and types `running shoes` | Selecting which field group to search and how to process the query. |

A document with `source_language: "vi"` can still have a valid `title.en` translation. Therefore, **filtering `source_language=vi` is not equivalent to searching Vietnamese fields**. If the application wants users to find all content translated into Vietnamese, targeting `title.vi`/`description.vi` may suffice; filtering on `source_language` is only needed when business logic intends to prioritize or restrict to original source texts.

Language codes should be normalized by the application (e.g., `vi`, `en`, `fr`; if regional distinction is needed, BCP 47 codes like `pt-BR` can be used in metadata). Field names in examples use a fixed code set to keep mappings controllable. **Never concatenate unvalidated user-supplied locale strings directly into field paths**: validate against an application-supported language whitelist.

## 3. Two Commonly Confused Patterns: Language-Separated Fields vs. Multi-Fields

### 3.1. Different Fields Hold Different Translations

Document:

```json
{
  "product_id": "p-101",
  "source_language": "vi",
  "title": {
    "vi": "Giày chạy bộ nhẹ",
    "en": "Lightweight running shoes"
  }
}
```

Designed mapping:

- `title.vi` is `text`, analyzed by the chosen Vietnamese analyzer.
- `title.en` is `text`, analyzed by `english`.

The values of the two fields **are not identical**; they are two translations. When the application searches in English, it queries `title.en`. When searching in Vietnamese, it queries `title.vi`. A document may have only one translation; the other field is considered absent until translation backfills it.

### 3.2. Multi-Fields Create Multiple Analyses of **the Same** Value

Another example:

```json
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "english": {
            "type": "text",
            "analyzer": "english"
          },
          "raw": {
            "type": "keyword"
          }
        }
      }
    }
  }
}
```

Here `title`, `title.english`, and `title.raw` are all generated from **the exact same `_source.title` value**, not different translations. This is useful when testing two analyzer strategies or adding a `keyword` subfield for sorting/aggregations. It **does not** automatically translate `"Giày chạy bộ"` into `"Running shoes"`. Applying the `english` analyzer to Vietnamese text does not turn it into English either.

| Requirement | Appropriate structure |
| --- | --- |
| Have both Vietnamese and English translations | Two independent fields `title.vi` and `title.en`. |
| Same English content needs stemmed search and exact match | Multi-field `title.en` (`text` + `english`) and `title.en.raw` (`keyword`). |
| Multiple translations, each needing both full-text and exact sort | Use language-separated fields, then add a `keyword` subfield under each field needing sort/group. |
| Want automatic query or content translation | Requires a translation pipeline or dedicated cross-lingual retrieval; multi-fields/analyzers do not translate. |

### 3.3. Language-Separated Field Model

```mermaid
flowchart TD
    D["Product document"] --> V["title.vi<br/>standard / Vietnamese analyzer"]
    D --> E["title.en<br/>english"]
    D --> VD["description.vi<br/>standard"]
    D --> ED["description.en<br/>english"]
    Q["Query + locale"] --> R{"Supported locale?"}
    R -->|"vi"| V
    R -->|"en"| E
    R -->|"other"| F["Controlled fallback"]
    V --> S["_search and field-level scoring"]
    E --> S
    VD --> S
    ED --> S
```

The diagram depicts only **field routing**. Elasticsearch itself does not detect languages, translate content, or convert a Vietnamese query into English simply because a mapping defines multiple fields.

## 4. Choosing an Analyzer for Each Language

Analyzers determine the terms generated from text. Index-time and search-time analyzers must be compatible so queries match indexed terms.

| Language / data type | Starting choice | Rationale and limitations |
| --- | --- | --- |
| Natural English | `english` | Provides English stop words/stemming; finds word inflections, though it may conflate domain terms meant to stay distinct. |
| French | `french` | Analysis components tailored to French; test on real data and proper nouns. |
| German | `german` | Handles German morphological variants; inspect compound words, technical terms, and brand names. |
| Vietnamese | `standard` as baseline | Preserves diacritics and splits on Unicode boundaries, but may break multi-syllable compounds into multiple tokens. Evaluate a dedicated Vietnamese tokenizer if requirements are high. |
| Product codes, country codes, category codes, `source_language` | **`keyword` mapping** | Preserves exact values for filtering, sorting, and aggregations; no stemming needed. |
| Translation needing both full-text and sorting | `text` with language analyzer, plus `keyword` subfield | Separates word-level search from full-string operations. |

**Note for Vietnamese:** `"học máy"`, `"máy học"`, and `"điện thoại"` illustrate why word boundaries cannot be inferred purely from spaces. ASCII folding can also merge words that differ only by diacritics. Never blindly strip diacritics, apply automatic translation, or run English stemming across Vietnamese content. If using tokenizer plugins or external NLP services, manage versioning, quality, cost, and reindex reproducibility.

### 4.1. Using `_analyze` to Test Before Creating an Index

```http
POST /_analyze
{
  "analyzer": "standard",
  "text": "Giày chạy bộ nhẹ"
}

POST /_analyze
{
  "analyzer": "english",
  "text": "Lightweight running shoes"
}

POST /_analyze
{
  "analyzer": "standard",
  "text": "Introduction to machine learning"
}

POST /_analyze
{
  "analyzer": "english",
  "text": "Introduction to machine learning"
}
```

Inspect the response `tokens` array, especially `token` and `position`. For example, with `english`, `running` is typically stemmed to `run`; with `standard`, `running` remains `running`. Exact tokens must be verified on your running Elasticsearch version; never substitute assumptions from analyzer names for actual execution.

## 5. Building a Mapping with Vietnamese and English Translations

Create the index `lab_search_lang_005` in a learning environment. Before running `PUT`, check if the index already exists; if someone else uses the same name, pick a distinct lab name and apply it consistently across all requests below.

```http
HEAD /lab_search_lang_005
```

If it does not exist, create the index with an explicit mapping:

```http
PUT /lab_search_lang_005
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "category": { "type": "keyword" },
      "source_language": { "type": "keyword" },
      "title": {
        "type": "object",
        "dynamic": "strict",
        "properties": {
          "vi": {
            "type": "text",
            "analyzer": "standard",
            "fields": {
              "raw": { "type": "keyword", "ignore_above": 256 }
            }
          },
          "en": {
            "type": "text",
            "analyzer": "english",
            "fields": {
              "raw": { "type": "keyword", "ignore_above": 256 }
            }
          }
        }
      },
      "description": {
        "type": "object",
        "dynamic": "strict",
        "properties": {
          "vi": { "type": "text", "analyzer": "standard" },
          "en": { "type": "text", "analyzer": "english" }
        }
      }
    }
  }
}
```

Explanation of key design decisions:

- `title` and `description` are objects holding translations; each child field has **an explicit index-time analyzer**. Values enter Lucene according to the mapping of the field they belong to.
- `title.vi.raw` and `title.en.raw` store exact strings for exact sorting/aggregations, without automatically providing locale-aware alphabetical ordering; linguistic sorting may require dedicated normalizers/ICU collation.
- `product_id`, `category`, and `source_language` are `keyword` for `term` filters or aggregations.
- `dynamic: strict` catches typos like `title.vn` or undeclared language codes, reducing the risk of creating hundreds of uncontrolled fields.
- `number_of_replicas: 0` is suitable only for a single-node example. Production requires replicas and availability settings matched to requirements.

When adding a language such as `fr`, new fields can be added under `title.properties` and `description.properties` via the Update Mapping API, provided there are no conflicts with existing fields. However, already-indexed documents **do not automatically gain translations**; real translation data and backfill/upserts are needed. Changing the analyzer of a field that already has indexed data typically requires a new index and reindexing.

## 6. Indexing Sample Data with Multiple Translations

The three documents below include both title/description translations while varying in `source_language`, verifying the independence of source language and translations:

```http
PUT /lab_search_lang_005/_doc/p-101?refresh=wait_for
{
  "product_id": "p-101",
  "category": "shoes",
  "source_language": "vi",
  "title": {
    "vi": "Giày chạy bộ nhẹ",
    "en": "Lightweight running shoes"
  },
  "description": {
    "vi": "Giày dành cho người tập chạy mỗi sáng",
    "en": "Comfortable shoes for everyday runners"
  }
}

PUT /lab_search_lang_005/_doc/p-102?refresh=wait_for
{
  "product_id": "p-102",
  "category": "shoes",
  "source_language": "en",
  "title": {
    "vi": "Giày đi bộ nữ",
    "en": "Walking shoes for women"
  },
  "description": {
    "vi": "Thiết kế êm cho đi bộ",
    "en": "Comfortable walking sneakers"
  }
}

PUT /lab_search_lang_005/_doc/c-201?refresh=wait_for
{
  "product_id": "c-201",
  "category": "course",
  "source_language": "vi",
  "title": {
    "vi": "Hướng dẫn học máy",
    "en": "Introduction to machine learning"
  },
  "description": {
    "vi": "Khóa học phân tích dữ liệu",
    "en": "An introductory course on machine learning"
  }
}
```

Fixed IDs allow re-running without creating duplicate documents. `refresh=wait_for` waits for a refresh so queries immediately see new data, suitable for small tests; avoid forcing waits on every request in high-throughput ingest workloads unless business logic requires it.

Verify:

```http
GET /lab_search_lang_005/_count

GET /lab_search_lang_005/_mapping
```

`_count.count = 3` is expected on the newly created lab index. If the index already contained prior data, do not apply this assertion, and do not delete indices without verifying ownership.

## 7. Verifying the Analyzer Attached to Each Field

After creating the mapping, call `POST /{index}/_analyze` with the specific field name:

```http
POST /lab_search_lang_005/_analyze
{
  "field": "title.vi",
  "text": "Giày chạy bộ nhẹ"
}

POST /lab_search_lang_005/_analyze
{
  "field": "title.en",
  "text": "Lightweight running shoes"
}

POST /lab_search_lang_005/_analyze
{
  "field": "description.en",
  "text": "Comfortable shoes for everyday runners"
}
```

Inspect each field's tokens, checking specifically whether Vietnamese diacritics are preserved or altered and whether English stop words/stemming behave as expected. Note that `title.vi.raw` is a `keyword` subfield for exact strings; do not expect its analysis output to match `title.vi`.

**Practical rule:** verify **both sides**: terms produced at index time and terms produced at search time. Changing `search_analyzer` without updating the index-time analyzer can produce terms absent from the index, causing false negatives. Changing `analyzer` to “fix” an already-populated field usually requires a new index/reindexing, because existing Lucene terms are not automatically reanalyzed.

## 8. Selecting Search Fields by Query Language

### 8.1. User Searches in English

```http
GET /lab_search_lang_005/_search
{
  "query": {
    "match": {
      "title.en": {
        "query": "run"
      }
    }
  }
}
```

Document `p-101` is expected to be found: `running` in the English title is stemmed by the `english` analyzer to a form compatible with `run`. Document `p-102` is about `walking` and does not match `run` alone. Inspect `_id` and `_score` rather than comparing raw full JSON text.

### 8.2. User Searches in Vietnamese

```http
GET /lab_search_lang_005/_search
{
  "query": {
    "match": {
      "title.vi": {
        "query": "giày chạy",
        "operator": "and"
      }
    }
  }
}
```

On the sample data, `p-101` contains both `giày` and `chạy`. `p-102` has `giày` without `chạy`, so it does not match under `operator: "and"`. This reduces noise in the lab, **not as a replacement for Vietnamese compound-word handling**; on a large corpus, monitor the zero-result rate when choosing `and`.

### 8.3. Searching Multiple Fields of **the Same Language**

```http
GET /lab_search_lang_005/_search
{
  "query": {
    "multi_match": {
      "query": "walking",
      "fields": [
        "title.en^3",
        "description.en"
      ],
      "type": "best_fields"
    }
  }
}
```

`title.en^3` prioritizes matches in the English title; `description.en` carries lower weight. `best_fields` uses scoring appropriate when a query may match in one of several fields. On sample data, `p-102` is the matching candidate for `walking`.

Boost factors like `^3` must be measured using a labeled query set. Never interpret them as literally “three times as relevant” in an absolute linear sense, since BM25 and other factors also contribute to the score.

### 8.4. Filtering Only Documents with a Specific **Source Language**

If business rules require **only content originally written in Vietnamese**, add a metadata filter:

```http
GET /lab_search_lang_005/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title.vi": "giày"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "source_language": "vi"
          }
        }
      ]
    }
  }
}
```

In the lab, `p-101` is returned; `p-102`, despite having a `title.vi` translation, has source `en` and is filtered out. This is correct **only when** filtering by original language is intended. If the goal is to find all products with a Vietnamese display version, **omit** this filter.

## 9. When Users Select Another Locale: Fallbacks and Cross-Language Queries

Applications usually know the locale from the UI or user profile. A sound routing flow:

```mermaid
flowchart TD
    A["Receive query and locale"] --> B["Normalize/validate locale against whitelist"]
    B --> C{"Does locale have supported fields?"}
    C -->|"Yes"| D["Query title.{lang}, description.{lang}"]
    C -->|"No"| E["Select configured fallback locale"]
    D --> F["Check hit count, relevance, fallback need"]
    E --> F
    F --> G{"Need to expand across other languages?"}
    G -->|"Yes"| H["Low-boost fallback query / translate query / semantic search"]
    G -->|"No"| I["Return results for primary locale"]
    H --> I
```

Example expanding **the same query string** across Vietnamese and English:

```http
GET /lab_search_lang_005/_search
{
  "query": {
    "multi_match": {
      "query": "giày chạy",
      "fields": [
        "title.vi^4",
        "description.vi^2",
        "title.en",
        "description.en"
      ],
      "type": "best_fields"
    }
  }
}
```

With a Vietnamese query, English fields still receive **that exact Vietnamese string** and analyze it with the English analyzer; this **is not query translation**. The pattern can help if the corpus mixes languages or shares identical keywords, but it will not find documents that **only** have an English version. For true cross-language fallback, add one of these strategies:

- Generate a query translation (e.g., `"giày chạy"` → `"running shoes"`) and search `en` fields, clearly marking translated results and controlling error.
- Index complete content translations before searching in that language.
- Use an appropriate multilingual semantic/vector search method evaluated per language, combined with lexical search if needed.

**Display fallback** also differs from search fallback. If a document matches via `title.en` and lacks `title.vi`, the UI can display the English text with a language badge or trigger translation; Elasticsearch does not generate `title.vi` automatically.

### 9.1. Should You Use `best_fields` or `cross_fields`?

`multi_match` supports several types. `best_fields` is straightforward when each field is an independent content unit with distinct boosts. `cross_fields` treats multiple fields as a blended group so terms can span across fields, but its grouping/query behavior depends on analyzers. Fields with different analyzers like `title.vi` and `title.en` cannot simply be treated as **one unified field with identical analysis**. Before using `cross_fields` or `combined_fields`, check analyzer/version constraints and test on real data; never adopt them by default for multilingual search.

Similarly, `most_fields` helps when **the same text** is indexed into multiple fields with different analyzers, but summing scores across translations can unfairly favor documents simply for having more translations rather than being more relevant.

### 9.2. When Is an `exists` Filter Needed?

If the application only wants documents that already have a Vietnamese translation, add an `exists` filter on `title.vi`:

```http
GET /lab_search_lang_005/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title.vi": "giày" } }
      ],
      "filter": [
        { "exists": { "field": "title.vi" } }
      ]
    }
  }
}
```

`exists` checks whether a field contains an indexed value as Elasticsearch understands it; for plain `text` fields this is straightforward. It **does not replace** a data-layer policy verifying “approved translation available”. To track translation review status, store explicit metadata such as `translation_status.vi` instead of inferring it from field presence.

## 10. Alternative Index Organization Patterns

| Pattern | When appropriate | Trade-offs |
| --- | --- | --- |
| **Single index, fields split by language** (as in lab) | Each document has multiple translations; shared filtering/aggregations and locale-routed queries | Mapping grows with language count and field types; needs conventions/whitelists. |
| **One index per language**: `catalog_vi`, `catalog_en` | Independent ingest pipelines, retention, permissions, analyzers, or update schedules per locale | Data duplication across indices, harder global aggregations; requires aliases/routing and translation version sync. |
| **One document per translation** with `lang` and `content` | Independent translation lifecycles, adding/deleting individual translations | Needs `canonical_id` linking, result collapsing to avoid duplicate items, and matching analyzer selection. |
| **Nested translations** (array of `{lang, title}`) | Need to preserve `lang/title` pair correlation in a multi-translation array | Nested preserves field-pair integrity, **does not switch analyzers dynamically by `lang` value** within a single `title` field. |

Example with two translations in an object array:

```json
{
  "translations": [
    { "lang": "vi", "title": "Giày chạy bộ nhẹ" },
    { "lang": "en", "title": "Lightweight running shoes" }
  ]
}
```

If `translations` is mapped as `object` and a query asks for `lang=vi` and `title=running`, Elasticsearch can match across two different array elements because object arrays are flattened at index time. Use `nested` and a `nested` query when both conditions must hold within **the same** translation entry. However, `translations.title` still has only one analyzer across all values unless extra fields/mechanisms are arranged; adding `nested` alone does not select analyzers by language.

For systems supporting a small, stable set of languages, one index with `title.vi`/`title.en` is usually straightforward to manage. With dozens of languages or markedly different per-locale pipelines, consider separate per-language indices; never design mappings that dynamically create arbitrary fields when users send new locales, as that risks **mapping explosion**.

## 11. Managing Analyzer Changes and Adding Languages

When the product team adds French `fr`:

1. Confirm whether **real French translations** or a reliable translation source exists.
2. Add `title.fr` and `description.fr` as `text` with analyzer `french` to the mapping or index template for new indices.
3. Backfill translations into existing documents; verify `_analyze` and queries before exposing the locale to users.
4. Update the query-routing whitelist and UI fallback in the Java/Spring Data Elasticsearch application.
5. Monitor zero-hit queries, latency, index size, and relevance drift per language.

If only adding **new fields**, an existing mapping can be updated via `PUT /{index}/_mapping`, provided there are no conflicts. Example on the lab index:

```http
PUT /lab_search_lang_005/_mapping
{
  "properties": {
    "title": {
      "properties": {
        "fr": { "type": "text", "analyzer": "french" }
      }
    },
    "description": {
      "properties": {
        "fr": { "type": "text", "analyzer": "french" }
      }
    }
  }
}
```

This adds the French field mappings **without creating `fr` translations in `_source`** of existing documents. Translation/backfill must run separately. If changing the index-time analyzer of `title.vi` from `standard` to a new Vietnamese word segmenter, do not assume a mapping update rewrites indexed terms: you typically need a new index, reindexing/re-ingesting data, and switching the application alias after verification.

During migrations with concurrent writes, handle updates and deletes occurring while copying data using dual-write, delta-sync, or a controlled write pause. Alias cutover alone does not copy data or eliminate race conditions.

### 11.1. What Does a Change Require in Java/Spring Data Elasticsearch?

When adding `title.fr`, do not just edit a DTO:

- Update the document schema and controlled mapping/template (or index migration).
- Verify serializers write the expected language-keyed JSON structure.
- Update the query-building layer: locale whitelist → explicit field names, boosts, and fallback policy.
- Update UI/response mapping to extract the title matching the locale and handle missing translations.
- Add integration tests with two- or three-language documents; verify analyzers, searched fields, source filtering, IDs, `_score`, and pagination.

Application-layer pseudocode:

```java
String language = supportedLanguages.contains(requestedLanguage)
    ? requestedLanguage
    : "vi";

String titleField = "title." + language;
String descriptionField = "description." + language;

// Use the Java / Spring Data Elasticsearch client to build multi_match
// on titleField and descriptionField; never inject arbitrary locales
// directly into Query DSL field names.
```

This pseudocode illustrates **the field-selection decision**, without coupling to a specific Elasticsearch Java Client or Spring Data Elasticsearch API version. When implementing, use type-safe builders and a client version compatible with your cluster.

## 12. Evaluating Multilingual Search Quality

Routing to the right field is the technical step; evaluating results determines whether the system works well.

| Criterion | What to ask | How to test |
| --- | --- | --- |
| **Per-locale precision** | Are Vietnamese/English results genuinely relevant? | Label top-k results for each language and topic. |
| **Recall** | Are word inflections and compound words found? | Query `run/running`, `học máy`, `chạy bộ`, and accented/unaccented variants. |
| **Zero-hit rate** | Are too many queries returning no results due to missing translations? | Count zero-hit rates by locale and translation coverage. |
| **Cross-language behavior** | When searching Vietnamese with only English available, what happens? | Verify UI fallback and any designed translation/semantic flow. |
| **Score calibration** | Are documents with more translations unfairly boosted? | Compare rankings between single-field and boosted multi-field queries. |
| **Phrase/proximity** | Do multi-syllable Vietnamese phrases create false positives? | Run a phrase query set on easily confused word pairs. |
| **Performance** | What overhead do extra fields/analyzers add? | Track index size, P95 latency, and ingest throughput. |

A practical evaluation should separate `vi`, `en`, and other language test sets. Test short queries, proper nouns, domain terminology, typos, and long queries. Measure precision@k, nDCG, or MRR with labeled judgments; for Vietnamese compound words, compare the `standard` baseline against dedicated tokenizers on the exact same corpus before deciding.

## 13. Common Design Mistakes

**“Having a `title.en` field means Elasticsearch automatically translates `title.vi` to English.”** Incorrect. Mappings only describe how submitted values are indexed. Translation must happen in the data layer or a dedicated service.

**“A `title.english` multi-field is an English translation.”** Incorrect. Multi-fields receive the same source value and analyze it in multiple ways; they do not produce translations.

**“Because the source language is `vi`, I can only search documents where `source_language=vi`.”** True only if business rules restrict to originals; an English-origin document can have a Vietnamese translation searchable via `title.vi`.

**“Just use the `english` analyzer for all fields.”** Incorrect. English stemming and stop words do not replace Vietnamese or French analysis and can even corrupt proper nouns.

**“Selecting `multi_match` across multiple fields gives cross-lingual search.”** Incorrect. Each field analyzes the query string separately, without translating words across languages.

**“The `standard` analyzer understands all Vietnamese compound words.”** Incorrect. Test with phrases, compounds, and a real corpus; a specialized tokenizer may be needed.

**“Changing an analyzer after indexing automatically reindexes old data.”** Incorrect. Existing Lucene terms must be reindexed when index-time analysis changes.

**“Nested fields automatically select analyzers based on each element's `lang`.”** Incorrect. Nested preserves per-element field correlation; analyzers remain statically configured per field in the mapping.

## 14. Environment Cleanup and Exercises

After finishing the lesson, first verify that `lab_search_lang_005` was created by you and does **not** contain someone else's data:

```http
GET /lab_search_lang_005/_count
GET /lab_search_lang_005/_mapping
```

Once confirmed as your test index and no longer needed:

```http
DELETE /lab_search_lang_005
```

This deletes **all** documents, settings, and mappings in the index. Do not use wildcards, delete shared indices, or remove Docker volumes just to clean up a lab. To rerun, start from creating the index.

**Exercises:**

1. **Field distinction:** given a document with `title.vi` and `title.en`, explain why their values can differ; contrast with the `title`/`title.english` multi-field sharing `_source.title`.
2. **Analyzer verification:** run `_analyze` on `"Lightweight running shoes"` with `english` and `standard`; record differing terms and predict which field a `run` query matches.
3. **Locale routing:** add a `fr` branch to your field-selection logic (in the lab only), update the mapping, index a document with a French translation, and query via `title.fr`.
4. **Filter or field?** Explain why filtering `source_language=vi` excludes `p-102` even though it has a `title.vi` translation.
5. **Fallback:** add a document with **only** `title.en`, and write a display and search policy when a user queries in Vietnamese. Specify when query translation or semantic search is needed.
6. **Choosing a model:** with five fixed languages sharing a data lifecycle, choose locale-separated fields; with 70 languages having independent pipelines, compare against per-language indices or one document per translation.
7. **Relevance evaluation:** build 10 Vietnamese and 10 English queries with labeled documents. Compare single-field `match` against boosted `multi_match`; explain cases where quality degrades.

**Completion criteria:** learners can design language-separated mappings, select appropriate index-time/search-time analyzers, distinguish translations from multi-fields, query by locale without confusing it with source-language filtering, explain cross-language fallback limitations, and plan reindexing when analyzers change.

## 15. Official Documentation

- [Elastic — Text analysis overview](https://www.elastic.co/docs/manage-data/data-store/text-analysis)
- [Elastic — Built-in analyzer reference](https://www.elastic.co/docs/reference/text-analysis/analyzer-reference)
- [Elastic — Language analyzers](https://www.elastic.co/docs/reference/text-analysis/analysis-lang-analyzer)
- [Elastic — Standard analyzer](https://www.elastic.co/docs/reference/text-analysis/analysis-standard-analyzer)
- [Elastic — Specify an analyzer](https://www.elastic.co/docs/manage-data/data-store/text-analysis/specify-an-analyzer)
- [Elastic — Multi-fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/multi-fields)
- [Elastic — Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze)
- [Elastic — Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query)
- [Elastic — Nested field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/nested)
- [Elastic — Update mapping API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-put-mapping)

Built-in analyzers, mapping parameters, and query behavior should be verified against your **running Elasticsearch version**. This document provides a reproducible lab design; production decisions must rest on your corpus, labeled query set, translation rules, and operational requirements.
