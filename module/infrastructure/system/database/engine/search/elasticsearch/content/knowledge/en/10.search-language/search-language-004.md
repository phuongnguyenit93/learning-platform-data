# ICU Analysis for Unicode Normalization and Multilingual Processing in Elasticsearch

## 1. Problem Statement and Objectives

In the **Search Language** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, we learn how to handle Unicode text and multilingual data using the **ICU Analysis plugin**. The Elasticsearch module also covers document indexing, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard management, query optimization, security, backups, and Java or Spring Data Elasticsearch integration. ICU analysis is an important tool when data contains multiple writing scripts, tone marks, upper/lowercase variations, and equivalent Unicode representations.

For example, a global product search system contains names such as:

- `Café Việt Nam` and `Cafe Viet Nam`.
- `ＡＢＣ` and `ABC` (full-width and standard Latin characters).
- `東京`, `こんにちは`, `你好`, `สวัสดี`, and various texts differing in how word boundaries are determined.
- Accented personal names, place names, and brand labels that need sorting according to **linguistic rules**, rather than raw Unicode code point order.

If you compare only raw bytes or source characters, closely related variants may fail to match. Conversely, if you fold every diacritic and character style into a single form, genuinely distinct names can become hard to tell apart. Therefore, **proper normalization** does not mean “strip all diacritics,” but rather **choosing the level of equivalence suited to the business domain and language**.

By the end of this lesson, you will be able to:

1. Explain the differences between Unicode normalization, case folding, accent folding, tokenization, transliteration, and collation.
2. Prepare and verify the `analysis-icu` plugin on a self-managed cluster.
3. Use `_analyze` to compare `standard`, `icu_analyzer`, and custom analyzers.
4. Create mappings with `icu_tokenizer`, `icu_folding`, `icu_normalizer`, and `icu_collation_keyword`.
5. Analyze limitations when searching Vietnamese and multiple languages, especially around word segmentation and relevance scoring.
6. Plan testing and reindexing when changing analyzers or upgrading ICU/Elasticsearch versions.

## 2. Unicode and Key Concepts to Distinguish

### 2.1. One Visual Form Can Have Multiple Encodings

Unicode defines **code points** for characters. Text that looks like the same letter can be represented by different code point sequences:

```text
"é" precomposed form:   U+00E9
"é" decomposed form:    U+0065 U+0301
```

In many UIs, both forms look identical. However, when matching strings at the code point level without normalization, they are **different**. Vietnamese uses numerous tone marks and vowel diacritics, so this issue frequently arises when data arrives from keyboards, CSVs, APIs, OCR, or different operating systems.

Beyond code points, there are **grapheme clusters**: a single unit perceived by a reader as one visible character may span multiple code points. In Java, string indices measured in UTF-16 code units do not always align with code point counts or grapheme counts either. When reading offsets from `_analyze` or building highlighting, never treat offsets as UTF-8 byte counts.

### 2.2. Four Unicode Normalization Forms

| Form | Meaning | When to use |
|---|---|---|
| **NFC** | Canonical decomposition followed by composition: converts canonically equivalent sequences into precomposed characters where possible. | When unifying representations while minimizing semantic character changes. |
| **NFD** | Canonical decomposition: splits characters into their canonical base and mark components. | Certain pipelines needing separate mark handling; does not mean stripping diacritics. |
| **NFKC** | Compatibility decomposition followed by composition: additionally merges compatibility differences. | Search accepting presentation variants like full-width/half-width or certain compatibility forms. |
| **NFKD** | Compatibility decomposition, retaining decomposed form. | Specialized processing pipelines; requires testing semantic impact. |

**Canonical equivalence** and **compatibility equivalence** are not identical: compatibility forms sometimes carry important information in product names, technical symbols, or formatting. Applying NFKC blindly to every field without evaluation can erase distinctions users want to keep.

**Case folding** has a separate purpose: normalizing uppercase/lowercase per Unicode rules for case-insensitive matching, which can be more involved than basic `toLowerCase()`. **Accent folding** reduces diacritic differences so users typing without accents still have a chance to match accented content; this is a search choice, not a claim that two words are always synonymous.

### 2.3. Terminology Comparison Table

| Term | What does it change? | What does it not solve on its own? |
|---|---|---|
| Normalization | Standardizes equivalent Unicode representations. | Does not understand meaning or segment words accurately for all languages. |
| Case folding | Handles uppercase/lowercase differences per Unicode. | Not stemming, synonyms, or language translation. |
| Accent folding | May merge certain diacritic/accented character differences. | Does not guarantee preserving distinct word pairs with different meanings. |
| Tokenization | Splits strings into tokens by word boundaries or specific rules. | Does not guarantee deep morphological or semantic analysis. |
| Transliteration | Converts writing scripts/representations, e.g., Han characters to Latin. | **Not semantic translation**, and not always unambiguous. |
| Collation | Generates locale-aware comparison/sorting orders. | Not equivalent to full-text analyzers or relevance ranking. |

## 3. What Does the ICU Analysis Plugin Add to Elasticsearch?

**ICU** stands for *International Components for Unicode*, a library supporting Unicode and internationalization. The **ICU Analysis** plugin integrates Lucene ICU with Elasticsearch, adding components for text analysis and sorting:

| Component | Config name | Purpose |
|---|---|---|
| Built-in analyzer | `icu_analyzer` | Ready-made pipeline combining ICU normalization, tokenization, and folding. |
| Tokenizer | `icu_tokenizer` | Tokenizes based on Unicode boundaries, with improved support for several Asian scripts. |
| Character filter | `icu_normalizer` | Normalizes text **before** tokenization. |
| Token filter | `icu_normalizer` | Normalizes **each token** after the tokenizer. |
| Token filter | `icu_folding` | Unicode folding per UTR #30, including normalization. |
| Token filter | `icu_transform` | Conversion/transliteration using ICU transform IDs. |
| Field type | `icu_collation_keyword` | Stores collation keys for locale-based sorting. |

Note that **`icu_normalizer` exists as both a character filter and a token filter**, so when reading a configuration check whether it appears under `char_filter` or `filter`. Elastic documentation recommends considering the normalization character filter to normalize before tokenization.

**`icu_folding` already includes Unicode normalization.** You do not necessarily need both `icu_folding` and `icu_normalizer` in every analyzer. Adding extra steps does not automatically make queries “more accurate” and sometimes only adds redundant work or alters semantics.

### 3.1. The `icu_analyzer` Pipeline

The built-in `icu_analyzer` uses:

```mermaid
flowchart LR
    A["Unicode input"] --> B["icu_normalizer<br/>character filter"]
    B --> C["icu_tokenizer"]
    C --> D["icu_folding<br/>token filter"]
    D --> E["Token stream<br/>term / position / offset"]
```

The analyzer parameter `method` accepts `nfc`, `nfkc`, or `nfkc_cf` (default `nfkc_cf`); `mode` supports `compose` (default) and `decompose`. These configure the ICU component, not toggles to enable language “translation” or “stemming”.

## 4. Preparing the Environment and Verifying the Plugin

### 4.1. For Self-Managed Elasticsearch

In self-managed environments, check whether the plugin is already installed on all required nodes. When **not yet installed** and you have administrative access, the plugin tool provides:

```bash
# Run in the Elasticsearch installation directory on each self-managed node.
bin/elasticsearch-plugin install analysis-icu
```

Depending on filesystem permissions, this may need to run as the installation owner or per admin guidelines. The plugin must be installed **on every node in the cluster**, and each node must be **restarted after installation**. For active clusters, use supported maintenance/rolling restart procedures rather than stopping all nodes simultaneously.

The plugin version must be **compatible with the running Elasticsearch version**. For offline installs, use the exact ZIP for that version and verify provenance/integrity. When upgrading Elasticsearch, check and upgrade/reinstall plugins per your deployment version's plugin management rules.

If using Elastic Cloud Hosted, ECK, or a managed platform, enabling plugins depends on the deployment method; **do not assume the shell command above works on a provider-managed cluster**.

In Kibana Dev Tools, inspect plugin metadata:

```http
GET /_nodes/plugins?filter_path=nodes.*.name,nodes.*.plugins.name
```

Verify each relevant node lists `analysis-icu` in its plugin list. You can verify the analyzer with a read-only request:

```http
POST /_analyze
{
  "analyzer": "icu_analyzer",
  "text": "Café"
}
```

If you encounter **unknown analyzer** or **unknown tokenizer/token filter**, verify plugin installation, version, component names, and un-restarted nodes before modifying Query DSL. Subsequent examples assume the plugin is ready.

### 4.2. Lab Prerequisites

- An Elasticsearch cluster with the ICU Analysis plugin installed and permissions for the Analyze API, index creation, writes, and search.
- Kibana Dev Tools Console or curl connected to the target cluster.
- A dedicated index named `lab-icu-search-004` that does not already exist; never create/delete on production data.
- A single primary shard with zero replicas solely for single-data-node practice; production settings must satisfy fault-tolerance requirements.

## 5. Using `_analyze` to Observe Unicode Normalization

### 5.1. Testing `standard` and `icu_analyzer`

```http
POST /_analyze
{
  "analyzer": "standard",
  "text": "Café ＡＢＣ"
}

POST /_analyze
{
  "analyzer": "icu_analyzer",
  "text": "Café ＡＢＣ"
}
```

Place both responses side by side and compare `tokens[].token`, `position`, `start_offset`, and `end_offset`. With ICU folding, you will commonly see tokens close to `cafe` and `abc` (verify on your exact version). Do not predict exact offsets or token structures for multi-script text without checking actual output.

Test `"CAFÉ"`, `"cafe"`, and `"Ｃａｆｅ"` in **separate requests**:

```http
POST /_analyze
{
  "analyzer": "icu_analyzer",
  "text": "CAFÉ"
}

POST /_analyze
{
  "analyzer": "icu_analyzer",
  "text": "cafe"
}

POST /_analyze
{
  "analyzer": "icu_analyzer",
  "text": "Ｃａｆｅ"
}
```

Question to answer: do the different inputs converge onto the same queryable term? If so, remember that is a result **of the chosen pipeline**, not Elasticsearch inherently understanding all spellings as equivalent.

### 5.2. Comparing NFC and NFKC_CF with a Character Filter

To observe normalization alone **before the tokenizer**, configure `icu_normalizer` explicitly:

```http
POST /_analyze
{
  "char_filter": [
    {
      "type": "icu_normalizer",
      "name": "nfc"
    }
  ],
  "tokenizer": "keyword",
  "text": "Ｃａｆｅ"
}

POST /_analyze
{
  "char_filter": [
    {
      "type": "icu_normalizer",
      "name": "nfkc_cf"
    }
  ],
  "tokenizer": "keyword",
  "text": "Ｃａｆｅ"
}
```

The `keyword` tokenizer keeps the whole string as **one token**, isolating the effect of normalization. `nfc` mainly addresses canonical equivalence, whereas `nfkc_cf` adds compatibility folding and case folding; on the full-width Latin example, the difference becomes clear.

To compare two visually identical strings with different Unicode code point sequences:

```http
POST /_analyze
{
  "char_filter": [
    { "type": "icu_normalizer", "name": "nfc" }
  ],
  "tokenizer": "keyword",
  "text": "Café"
}

POST /_analyze
{
  "char_filter": [
    { "type": "icu_normalizer", "name": "nfc" }
  ],
  "tokenizer": "keyword",
  "text": "Café"
}
```

In the second request, `é` is **e + combining acute accent**, not the precomposed `é` character. If an editor or input system auto-normalizes text before sending, both requests might become identical; inspect source code points when rigorous testing is needed.

### 5.3. Reading Offsets When Normalization Alters Strings

`_analyze` responses return `token`, `position`, `start_offset`, and `end_offset`; offsets map back to the source string and may be adjusted by character filters when string lengths change. **Offsets are not UTF-8 byte offsets.** When a token is transformed from multiple code points into fewer code points, `token` length does not necessarily equal `end_offset - start_offset`.

In Java, extracting substrings by offset requires attention to UTF-16 representation and how Elasticsearch/Lucene tracks offsets; never slice UTF-8 bytes directly using these indices. When testing emoji or combining marks, verify highlighting on real data.

## 6. ICU Tokenizer and Multilingual Word Segmentation

`icu_tokenizer` is based on **Unicode Text Segmentation (UAX #29)** and adds techniques suited to several Asian languages. It uses dictionary-based segmentation for languages such as **Thai, Lao, Chinese, Japanese, and Korean**; the documentation also notes special rules for Myanmar and Khmer.

Compare both tokenizers while keeping filters comparable:

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "東京大学で検索"
}

POST /_analyze
{
  "tokenizer": "icu_tokenizer",
  "filter": ["icu_folding"],
  "text": "東京大学で検索"
}

POST /_analyze
{
  "tokenizer": "icu_tokenizer",
  "filter": ["icu_folding"],
  "text": "你好世界"
}

POST /_analyze
{
  "tokenizer": "icu_tokenizer",
  "filter": ["icu_folding"],
  "text": "สวัสดีประเทศไทย"
}
```

Do not hard-code expected token counts in instructional checks: ICU dictionaries and algorithms can be refined across versions. Inspect exact tokens, positions, and offsets on your cluster and evaluate **searchability** rather than token count alone.

**`icu_tokenizer` is not a comprehensive morphological analyzer for every language.** Japanese, Korean, or Chinese may require specialized plugins/analyzers for stemming, reading forms, decomposition, or domain segmentation. For Vietnamese, spaces separate **syllables** rather than necessarily separating **compound words**: ICU helps handle Unicode but does not automatically turn `điện thoại` into a single semantic token.

### 6.1. Vietnamese: Is “Unaccented” Truly Equivalent?

Example:

```http
POST /_analyze
{
  "tokenizer": "icu_tokenizer",
  "filter": ["icu_folding"],
  "text": "Điện thoại ở Hà Nội"
}

POST /_analyze
{
  "tokenizer": "icu_tokenizer",
  "text": "Điện thoại ở Hà Nội"
}
```

Compare both token streams to evaluate accented vs. unaccented forms. **Do not claim every Vietnamese character converts to unaccented Latin the way users type it**: ICU folding follows its own Unicode rules; for example, the letter `đ` should not be assumed to always fold to `d` across every configuration. If business rules require `dien thoai` to match `điện thoại` reliably, build a test suite with `đ`, tone marks, and combining Unicode forms, then add appropriate handling.

Unaccented search can raise recall while lowering precision. For instance, `má`, `mà`, `mả`, and `ma` can collapse at the diacritic level; this helps users omitting accents but also introduces unwanted hits.

## 7. Designing Custom ICU Analyzers and Multi-Field Mappings

Let's create the lab index `lab-icu-search-004` with two analysis strategies: one **broad folding** search field, one **canonical normalization field preserving more diacritics**, and a multi-field for **locale-based sorting**.

```http
PUT /lab-icu-search-004
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "char_filter": {
        "normalize_nfc": {
          "type": "icu_normalizer",
          "name": "nfc"
        }
      },
      "analyzer": {
        "catalog_icu_fold": {
          "type": "custom",
          "tokenizer": "icu_tokenizer",
          "filter": ["icu_folding"]
        },
        "catalog_icu_nfc": {
          "type": "custom",
          "char_filter": ["normalize_nfc"],
          "tokenizer": "icu_tokenizer"
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "analyzer": "catalog_icu_fold",
        "fields": {
          "raw": {
            "type": "keyword"
          },
          "sort_vi": {
            "type": "icu_collation_keyword",
            "language": "vi",
            "country": "VN",
            "index": false
          }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "catalog_icu_nfc"
      },
      "brand": {
        "type": "keyword"
      }
    }
  }
}
```

In this mapping:

- `name`: uses `icu_tokenizer + icu_folding`, prioritizing searchability insensitive to certain case/diacritic differences.
- `name.raw`: `keyword` type, suitable for exact full-value matching when the application needs to distinguish spellings.
- `name.sort_vi`: `icu_collation_keyword` type, storing Vietnamese locale sort keys; `index: false` because the example only sorts using doc values and does not query this field.
- `description`: applies an NFC char filter before ICU tokenization, retaining diacritic/case distinctions better than broad folding.
- `product_id` and `brand`: `keyword`, avoiding word-splitting like descriptive text.

**Never create indices directly on production just to experiment with analyzers.** A separate lab name does not replace access control policies or cluster isolation. If the index already exists, do not run `DELETE` to reset it without verifying data ownership.

### 7.1. Checking Analyzers by Field

```http
GET /lab-icu-search-004/_mapping
GET /lab-icu-search-004/_settings

POST /lab-icu-search-004/_analyze
{
  "field": "name",
  "text": "Café Việt Nam"
}

POST /lab-icu-search-004/_analyze
{
  "field": "description",
  "text": "Café Việt Nam"
}
```

Run both Analyze API requests on the **same string** to compare token differences. Do not infer one field's output from another field's analyzer. Because they use different normalization settings, querying the wrong field may behave unexpectedly.

## 8. Hands-On Indexing, Searching, and Comparing Results

Add sample data:

```http
PUT /lab-icu-search-004/_doc/p001?refresh=wait_for
{
  "product_id": "p001",
  "name": "Café Việt Nam",
  "description": "Hạt cà phê rang xay tại Hà Nội",
  "brand": "Demo Brand"
}

PUT /lab-icu-search-004/_doc/p002?refresh=wait_for
{
  "product_id": "p002",
  "name": "Cafe Viet Nam",
  "description": "Sản phẩm cho người yêu cà phê",
  "brand": "Demo Brand"
}

PUT /lab-icu-search-004/_doc/p003?refresh=wait_for
{
  "product_id": "p003",
  "name": "Áo thể thao",
  "description": "Trang phục hoạt động ngoài trời",
  "brand": "Demo Wear"
}
```

`refresh=wait_for` only ensures search sees the data during the lab; avoid using it as a default for every document in high-volume ingest pipelines.

Full-text search on `name`:

```http
GET /lab-icu-search-004/_search
{
  "_source": ["product_id", "name"],
  "query": {
    "match": {
      "name": "cafe"
    }
  }
}
```

With a compatible folding pipeline, both `p001` and `p002` are expected to match `cafe`. However, actual hit counts and `_score` ordering depend on generated tokens, indexed data, term statistics, and query conditions.

Compare with an exact match query on `name.raw`:

```http
GET /lab-icu-search-004/_search
{
  "query": {
    "term": {
      "name.raw": "Café Việt Nam"
    }
  }
}
```

Here `p001` matches the exact value indexed in `name.raw`; `p002` is not matched merely because `Cafe` resembles `Café`. A `term` query on `keyword` does not invoke `name`'s full-text analyzer.

Notice that **`_source` is not replaced with folded text**. Elasticsearch uses analyzers to index terms; the original JSON string continues to be stored per the index's `_source` settings.

### 8.1. When Must Index-Time and Search-Time Analyzers Align?

Usually `match` uses an analyzer compatible with the field's mapping at search time. If using a different `search_analyzer`, verify **token stream compatibility**. For instance, folding only at query time while indexing original forms can cause search terms not to exist in the inverted index. Conversely, strong folding on both sides improves recall but increases false-positive risk.

When two behaviors are needed, prefer **multi-fields**:

```text
name          -> broad search with ICU folding
name.raw      -> exact match on full label
name.sort_vi  -> sort names using Vietnamese rules
```

For more complex requirements, you can add language-specific analyzer fields or synonym pipelines, but avoid forcing a single analyzer across every field and every language.

## 9. ICU Collation: Locale Sorting Differs from Searching

Sorting strings by raw bytes or Unicode code points can violate a language's alphabetical order. **Collation** uses locale rules to build comparison order, such as when sorting personal names, place names, or product titles.

In the ICU plugin, the **`icu_collation_keyword`** field type is recommended for generating sort keys. This is preferred over the **`icu_collation` token filter, which is deprecated**. Never treat collation keys as human-readable full-text tokens.

Example on the index we created:

```http
GET /lab-icu-search-004/_search
{
  "_source": ["product_id", "name"],
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "name.sort_vi": {
        "order": "asc"
      }
    },
    {
      "product_id": {
        "order": "asc"
      }
    }
  ]
}
```

Observe the order of `_source.name` returned without needing to decode internal `sort` keys. Collation supports parameters such as `language`, `country`, `strength`, `decomposition`, and `numeric`. Locale sorting differs from full-text `_score` ranking:

| Question | Appropriate tool |
|---|---|
| “Which document is most relevant to query `cafe`?” | `match`, analyzers, and relevance scoring. |
| “Which name comes first in Vietnamese alphabetical order?” | Sort on `icu_collation_keyword` for the chosen locale. |
| “Does the name match `Café Việt Nam` verbatim?” | `keyword` or a dedicated exact-match strategy. |

### 9.1. Collation Strength (`strength`)

Common levels are `primary`, `secondary`, `tertiary`, `quaternary`, and `identical`:

- `primary`: prioritizes base character differences per locale; some diacritic or case differences may be ignored.
- `secondary`: typically considers secondary differences such as accents when defined by the locale.
- `tertiary`: typically considers case/character-variant differences per collation rules.
- Higher levels provide finer distinctions according to ICU.

**This is not a fixed description for every language.** Exact rules depend on locale, Unicode collation tailoring, and ICU version. If `numeric: true` is used, strings containing numbers can sort by numeric value rather than single-digit lexical order; test on sample data like `model-9` and `model-21`.

Do not choose `strength` merely to make sorting “look nice”: it also affects which values compare as equal. Test against native names and product requirements.

## 10. Transliteration with `icu_transform`

**Transliteration** converts one writing script/representation into another, such as Han, Cyrillic, or kana into Latin characters. The plugin provides the `icu_transform` token filter accepting `id` as an ICU transform rule string.

Illustrative analyzer example using the `keyword` tokenizer to easily inspect the whole string:

```http
PUT /lab-icu-transform-004
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "filter": {
        "any_latin_ascii": {
          "type": "icu_transform",
          "id": "Any-Latin; NFD; [:Nonspacing Mark:] Remove; NFC"
        }
      },
      "analyzer": {
        "transliterate_demo": {
          "type": "custom",
          "tokenizer": "keyword",
          "filter": ["any_latin_ascii"]
        }
      }
    }
  }
}

POST /lab-icu-transform-004/_analyze
{
  "analyzer": "transliterate_demo",
  "text": "你好"
}

POST /lab-icu-transform-004/_analyze
{
  "analyzer": "transliterate_demo",
  "text": "こんにちは"
}
```

Elastic documentation examples show Latinizing `你好` to something close to `ni hao`; exact output depends on ICU rules and data in your current version.

**Transliteration is not semantic translation.** Two names in different scripts can produce the same Latin form; one name can also have multiple valid Romanizations. Keep the original text, use auxiliary fields when needed, and never overwrite legal or brand names solely with transliterated forms.

Use cases include:

- Improving retrievability when users type in Latin while data is in another script.
- Adding a dedicated search field for international place or brand names.
- Supporting cross-script lookup in catalogs fed by multiple data sources.

Do not assume every language has equal transliteration quality; test on real names and follow organizational display policies.

## 11. When Should You Not “Fold Everything”?

Broad folding increases **recall** but can reduce **precision**. Considerations:

1. **Personal and place names:** diacritics, casing, and special characters can be part of identity.
2. **SKUs, model numbers, legal codes:** usually require exact matching; use `keyword` and intentional normalizers rather than full-text analyzers.
3. **Languages where diacritics distinguish meaning:** stripping diacritics can make distinct words collide.
4. **Multi-script data:** transliteration is not a one-to-one mapping and loses nuances.
5. **Compound words:** character folding does not solve stemming, segmentation, stop words, or synonyms.

The multi-field pattern is a pragmatic choice:

```text
product.name          # ICU full-text, broad queries
product.name.raw      # Original keyword, exact match
product.name.sort_vi  # ICU collation key, Vietnamese sort
```

You can also create separate fields per language (`title.vi`, `title.ja`, `title.ko`) with dedicated analyzers when reliable language metadata exists and higher relevance is needed. Avoid forcing all multilingual documents into one strategy without measurement.

### 11.1. Does ICU Replace Language-Aware Analyzers?

Not completely. ICU provides strong Unicode handling, normalization, tokenization, and collation across many scripts; **morphological analysis**, stemming, synonyms, compound-word splitting, or domain dictionary segmentation remain separate requirements. High search quality may require:

- Language-specific analyzers, such as specialized plugins for Japanese/Korean/Chinese.
- Controlled synonym rules and search-time analysis.
- `multi_match` across weighted or locale-separated fields.
- Search relevance evaluation on real queries, not just `_analyze` snippets.

Especially for **Vietnamese**, test syllables, compound words, tone marks, the letter `đ`, abbreviations, and loanwords. Do not claim the default ICU tokenizer automatically resolves Vietnamese word segmentation or semantics.

## 12. Impact on Query DSL, Relevance, Aggregations, and Java

### 12.1. `match` Results Depend on the Analyzer

A `match` query analyzes text using the field's analyzer at search time. When ICU folding maps two spellings to the same term, documents can match; **however, `_score` still depends on BM25/similarity, term frequency, field length, shard statistics, and query structure**. “Identical tokens” does not mean every document ranks equally.

Conversely, `term` on a `text` field does not run the analyzer like `match`; exact queries on `keyword` should be used for raw labels or identifiers.

### 12.2. Aggregations Need Appropriate Field Types

To group products by brand, `brand: keyword` is usually more appropriate than `name: text`. Do not enable fielddata on every `text` field just to aggregate by name. To group by normalized names, design an intentional `keyword`/normalizer field or key strategy; whether `Café` and `Cafe` merge into one bucket is a **modeling decision**, not a forced side effect of enabling an ICU search analyzer.

### 12.3. Vector Search Does Not Automatically Use ICU Like the Inverted Index

With `dense_vector`, data consists of model-generated embeddings; ICU does not automatically turn vectors into an equivalent multilingual space. An embedding pipeline may have its own input normalization, which must match the model and must not be assumed to follow `text` field analyzer settings.

### 12.4. Spring Data Elasticsearch

Java applications can send documents via the Elasticsearch Java API Client or Spring Data Elasticsearch. Regardless of client library, actual analysis is governed by the **index settings/mappings** on the cluster. Code annotations do not immediately change existing field types; verify mappings via:

```http
GET /lab-icu-search-004/_mapping
GET /lab-icu-search-004/_settings
```

If an already-indexed field needs a new ICU analyzer, many index-time analyzer changes **require creating a new index and reindexing**. Use stable read/write aliases for the application when rolling out new schema/analyzer versions, and account for concurrent writes to avoid data loss during cutover.

## 13. ICU Version Changes: Compatibility Testing

ICU updates alongside Unicode and refines segmentation and collation. Updates can add characters, change word splitting, or alter **sort orders**. Because Elasticsearch indices persist analyzed terms and stored collation keys, when upgrading ICU/Elasticsearch versions, index-time outputs from older versions may not stay fully compatible with newer search-time analyzers or collation rules.

Impacts to watch for:

| Component | Upgrade risk | How to verify |
|---|---|---|
| Normalization/folding | Some characters produce different terms than before. | Compare `_analyze` across Unicode regression tests. |
| ICU tokenizer | Token boundaries may shift for specific words/scripts. | Compare tokens, positions, and offsets on a multilingual corpus. |
| Collation | Sort keys and locale ordering may differ. | Compare sorted canonical name lists before/after upgrade on staging. |
| Query DSL | Search-time terms are not fully compatible with indexed terms. | Run benchmark queries and check recall/precision. |
| Mapping and plugins | Plugin missing on some nodes or version mismatch. | Verify plugins on all nodes, startup logs, mappings/settings. |

Elastic warns that certain ICU/Elasticsearch upgrades may require **reindexing** to ensure accurate search results and sort ordering. Not every upgrade requires reindexing every index; decide based on release compatibility notes and actual test results.

### 13.1. Safe Upgrade Workflow

1. Record the current Elasticsearch version, plugin version, and analyzer settings.
2. Maintain a test suite covering accented Latin, decomposed forms, full-width, emoji, Vietnamese, and critical scripts in your data.
3. Run `_analyze`, search, and sort checks on **staging** before upgrading.
4. Compare results by token/position, hit sets, sort order, and relevance metrics.
5. If index analyzers or collation changed, create a new versioned index, reindex, verify data, and cut over aliases cleanly.
6. Maintain snapshots, capacity headroom, rollback plans, and monitor plugin errors during rollout.

**A tiny difference in `_analyze` can have a major impact** if the field is a primary search key or powers widely used dashboards/filters.

## 14. Common Errors and Troubleshooting

| Symptom | Likely cause | Resolution |
|---|---|---|
| `unknown analyzer [icu_analyzer]` | Plugin not installed or nodes not restarted; wrong cluster endpoint. | Check `_nodes/plugins`, versions, and endpoint. |
| `unknown tokenizer [icu_tokenizer]` | Plugin missing or misconfigured. | Confirm plugin on all nodes, verify tokenizer name. |
| `Café` does not match `cafe` | Field/search uses an unexpected analyzer, or index was not reindexed. | Check `GET _mapping`, `GET _settings`, and `_analyze` on both sides. |
| `điện` and `dien` do not match as desired | ICU folding does not share the app's Vietnamese transliteration assumptions. | Build tests with `đ`; design custom character replacements/fields if needed. |
| Search results have many false positives | Aggressive folding erases semantic distinctions. | Add an original-preserving field, reduce folding, or rerank by business logic. |
| `term` query on `name.raw` misses unaccented input | `keyword` does not use `name`'s full-text analyzer. | Use `match` on the `text` field or configure an intentional normalizer. |
| Name sorting looks “alphabetically wrong” | Sorting on plain `keyword`, wrong locale, or stale collation keys. | Use `icu_collation_keyword` and test locale/version. |
| Japanese/Thai search misses expected words | Segmentation does not fit domain dictionary/context. | Inspect ICU tokens, consider language-specific analyzers. |
| Added `icu_normalizer` after `icu_folding` with no improvement | Folding already includes normalization; redundant pipeline not addressing root cause. | Simplify pipeline, measure on real test suite. |
| Sort order changed after upgrade | ICU collation data/rules changed between versions. | Run regression comparison, plan reindex if needed. |

### 14.1. Concise Debugging Workflow

1. **Verify plugin:** check all nodes and the Elasticsearch version.
2. **Read configuration:** `GET /index/_mapping` and `GET /index/_settings`.
3. **Analyze source and query:** run `POST /index/_analyze` with `field`, then test explicit analyzers.
4. **Compare tokens:** inspect `token`, `position`, `start_offset`, `end_offset`; find which step merges or splits unexpectedly.
5. **Check query type:** distinguish `match` from `term`; verify the right `text`, `keyword`, or `icu_collation_keyword` field is targeted.
6. **Compare results:** inspect hit sets, scoring, sorting, and original data; when updating analyzers, test on a new index rather than mutating production directly.

## 15. Self-Check Exercises

**Exercise 1 — Unicode canonical equivalence.** Why can two strings displaying “é” fail a code-point comparison, and what does NFC do?

*Hint:* `U+00E9` and `U+0065 U+0301` have different representations; NFC brings canonically equivalent forms to a consistent comparable form.

**Exercise 2 — NFC vs. NFKC_CF.** In the `Ｃａｆｅ` example, why does `nfkc_cf` transform the string more noticeably than `nfc`?

*Hint:* `nfkc_cf` also folds compatibility and case differences; NFC primarily handles canonical equivalence.

**Exercise 3 — Does `icu_folding` always require `icu_normalizer` before it?**

*Hint:* No; ICU folding already includes normalization. Only combine them with a clear purpose and test verification.

**Exercise 4 — Three goals, three fields.** For the name `Café Việt Nam`, assign fields for broad search, exact match, and Vietnamese sorting.

*Hint:* `name` uses ICU folding; `name.raw` is `keyword`; `name.sort_vi` uses `icu_collation_keyword`.

**Exercise 5 — Is transliteration the same as translation?** When ICU transforms `你好` into `ni hao`, has it translated the meaning?

*Hint:* No; that is script/representation conversion. Preserve original text when legally or semantically significant.

**Exercise 6 — Unaccented Vietnamese.** Why are enabling `icu_tokenizer` and `icu_folding` alone insufficient to guarantee every unaccented query matches Vietnamese words?

*Hint:* Must check `đ`, combining diacritics, compound words, and actual segmentation rules; folding is not semantic processing.

**Exercise 7 — Upgrades.** An index built on an older ICU version sorted names properly. After an upgrade, a few names change order. Can this be fixed by modifying Query DSL without touching the index?

*Hint:* Check collation keys and versions; reindexing may be necessary, tested on staging with alias cutover.

**Exercise 8 — Comparing two queries.** Why can `match` on `name` match `cafe` against `Café`, while `term` on `name.raw` does not?

*Hint:* The `text` field uses an analyzer; the `keyword` field stores the exact term and `term` does not run a text analyzer.

## 16. References

- [Elastic — ICU Analysis plugin](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu): features, installation, version compatibility, and reindex considerations.
- [Elastic — ICU analyzer](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-analyzer): structure and parameters of `icu_analyzer`.
- [Elastic — ICU tokenizer](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-tokenizer): Unicode word segmentation and support for Asian scripts.
- [Elastic — ICU normalization character filter](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-normalization-charfilter): `nfc`, `nfkc`, `nfkc_cf`, and `mode`.
- [Elastic — ICU normalization token filter](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-normalization): token-level normalization.
- [Elastic — ICU folding token filter](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-folding): Unicode-aware folding and `unicode_set_filter`.
- [Elastic — ICU transform token filter](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-transform): transliteration and transform IDs.
- [Elastic — ICU collation keyword field](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-collation-keyword-field): locale-based sorting and collation settings.
- [Elastic — ICU collation token filter](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-collation): deprecated status and replacement path.
- [Elastic — Manage self-managed plugins](https://www.elastic.co/docs/deploy-manage/plugins-and-custom-configuration-files/self-managed/manage-plugins): managing plugin installation and versions.

**Conclusion:** ICU Analysis helps Elasticsearch handle Unicode and multiple writing systems more effectively, but you must distinguish **normalization**, **folding**, **tokenization**, **transliteration**, and **collation**. Design mappings per field purpose, verify with `_analyze` and realistic queries, preserve original data when required, and test compatibility across version upgrades before applying to a multilingual search system.
