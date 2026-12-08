# Challenges of Vietnamese: Diacritics, Word Segmentation, and Compound Words in Elasticsearch

Vietnamese search presents unique challenges because the writing system uses extensive tone marks and vowel diacritics, spaces generally separate **syllables** rather than necessarily separating **words**, and many concepts are expressed as multi-syllable phrases such as “học sinh”, “điện thoại”, “công nghệ thông tin”, and “bảo hiểm xã hội”. A naive search engine may miss results when users omit diacritics, or return wrong results when splitting sentences into unrelated syllables.

In the **Search Language** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, this lesson lays the foundation for designing mappings, analyzers, Query DSL, relevance scoring, and search quality evaluation. The examples also connect to aggregations, query optimization, index management, Java/Spring Data Elasticsearch, and how to build a search system for lessons or products containing Vietnamese data.

Learning objectives after this lesson:

1. Identify the three main challenges: **diacritics and Unicode**, **syllable/word boundaries**, and **compound words and semantic ambiguity**.
2. Understand the `char_filter → tokenizer → token_filter` pipeline in Elasticsearch and know how to use `_analyze` to verify tokens.
3. Design a **multi-field** that preserves diacritics to improve precision while folding diacritics to improve recall, without destroying the original data.
4. Distinguish `match`, `match_phrase`, `operator: and`, and `multi_match`, along with the limitations of each approach when querying Vietnamese.
5. Know when a dedicated word segmenter is needed, how to handle multi-syllable synonyms, and how to evaluate results on a realistic query set.
6. Practice indexing and searching via the REST API, then integrate the concepts into Java/Spring Boot.

> **Scope:** The labs use built-in analysis components available in Elasticsearch 8.19/9.x. The examples do not require installing plugins, so they can run on environments that support built-in analyzers. The advanced sections describe ICU and Vietnamese word segmenters, without assuming they are always available on every cluster, especially Elastic Cloud Serverless.

## 1. Three Categories of Vietnamese Language Challenges

### 1.1. Diacritics Change Spelling and Sometimes Meaning

Vietnamese uses tone marks (`sắc`, `huyền`, `hỏi`, `ngã`, `nặng`) and vowel diacritics/forms such as `ă`, `â`, `ê`, `ô`, `ơ`, `ư`. The letter `đ` is a distinct letter in the alphabet, not merely a tone mark attached to `d`.

| With diacritics | Commonly typed without diacritics | What is lost when stripping diacritics |
|---|---|---|
| `điện thoại` | `dien thoai` | Distinction between `đ`/`d` and diacritics on vowels |
| `học sinh` | `hoc sinh` | Diacritics on `ọ` and related syllables |
| `bán`, `bàn`, `bạn`, `ban` | `ban` | Four expressions that can carry different meanings |
| `má`, `mà`, `mả`, `mã`, `mạ`, `ma` | `ma` | Multiple spellings/meanings collapse into one string |
| `bảo hiểm xã hội` | `bao hiem xa hoi` | Domain-specific words/phrases lose all diacritics |

In search, **stripping diacritics improves recall** when a user types `dien thoai` while the data stores `điện thoại`. However, if only the diacritic-folded version is indexed, the system loses the signal needed to prioritize exact matches. For example, a query for `bán` could match `bàn` or `ban`.

**Principle:** store the original text with diacritics; if accent-insensitive search is needed, create a **second analyzed representation** for searching, then tune relevance so that accented matches are prioritized when appropriate. Do not strip diacritics in `_source` and do not treat the folded form as the sole canonical text.

### 1.2. Spaces Usually Separate Syllables, Not Words

In many languages, whitespace roughly corresponds to word boundaries. In Vietnamese, a single lexical word can consist of multiple syllables separated by spaces:

- `học sinh`: two syllables, but usually expresses one lexical/semantic unit;
- `công nghệ`, `thông tin`, `điện thoại`, `phần mềm`;
- `trí tuệ nhân tạo`, `bảo hiểm xã hội`.

Elasticsearch's general-purpose tokenizer, such as `standard`, is based on Unicode word boundaries (UAX #29). For typical examples, it splits:

```text
"công nghệ thông tin" → ["công", "nghệ", "thông", "tin"]
"học sinh"           → ["học", "sinh"]
"sinh học"           → ["sinh", "học"]
```

This is **character/general-rule tokenization**, not **context-aware Vietnamese word segmentation**. When “học_sinh” or “sinh_học” is a compound word, a general-purpose tokenizer does not automatically label compound words. If a query only checks that both `học` and `sinh` tokens exist, the phrase `sinh học` may match the query `học sinh` despite having a different meaning.

### 1.3. Compound Words and Semantic Ambiguity

A single syllable can participate in multiple words/phrases with different meanings:

| String | Possible interpretations | Risk in search |
|---|---|---|
| `học sinh` / `sinh học` | Student / biology | Same two tokens in reverse order |
| `bàn học` / `bàn là` | Study desk / clothes iron | `bàn` appears in many contexts |
| `phần mềm` / `phần cứng` | Two types of technology products | A query containing only `phần` has low selectivity |
| `công nghệ thông tin` | A field/industry | Queries need to care about the phrase, not just individual syllables |
| `AI` / `trí tuệ nhân tạo` | Abbreviation / full phrase | Requires multi-token synonym handling |
| `điện thoại` / `smartphone` | Vietnamese expression / loanword | Cannot be solved by diacritic folding alone |

The problem has two layers: **character/token matching** and **meaning understanding**. Analyzers, synonyms, and phrase queries help control the token layer; they do not automatically provide full contextual understanding like a semantic model. For semantic search problems, vector search and lexical search can be combined, though appropriate data and benchmarks are still required.

## 2. Elasticsearch Text Analysis Pipeline

For a `text` field, Elasticsearch can apply analysis at **index time** and **search time**:

```text
Document value / Query string
               |
          Character filters
    (replace or normalize characters)
               |
            Tokenizer
       (determine token boundaries)
               |
           Token filters
   (lowercase, folding, synonyms, ...)
               |
       Token stream + positions
               |
    Inverted index / Search query
```

| Component | Example | Function and limitations |
|---|---|---|
| **Character filter** | `mapping` replacing `đ` → `d` | Transforms the string before the tokenizer runs |
| **Tokenizer** | `standard`, `whitespace`, `icu_tokenizer` if plugin installed | Splits the string into tokens; general tokenizers do not segment Vietnamese compound words by default |
| **Token filter** | `lowercase`, `asciifolding`, `synonym_graph` | Transforms token forms or expands a token graph |
| **Analyzer** | Custom-declared `vi_exact`, `vi_folded` | Combines the components into a pipeline |
| **`search_analyzer`** | Different analyzer for queries | Must be compatible with indexed tokens; differences are commonly used for search-time synonyms/autocomplete |

For example, the string `"Điện thoại cho học sinh"` can be analyzed in two ways:

```text
Preserve diacritics (vi_exact):
  ["điện", "thoại", "cho", "học", "sinh"]

Fold diacritics (vi_folded):
  ["dien", "thoai", "cho", "hoc", "sinh"]
```

These are the expected tokens based on the analyzers we will define in the lab; verify them with `_analyze` on a real server instance. Notably, **both approaches still split `điện thoại` into two tokens**, without resolving compound word boundaries.

### 2.1. The Index Analyzer Must Be Compatible with the Search Analyzer

If a field only stores the token `điện` at index time, but at search time converts the query to `dien`, the two tokens **will not match**. Simply adding `search_analyzer: vi_folded` to a field indexed with diacritics is **not enough** for accent-insensitive search.

A common solution is a **multi-field**: the same `title` string is indexed with two different analyzers:

```text
_source.title = "Điện thoại thông minh"
        |
        +-- title           text / preserve diacritics
        |     ["điện", "thoại", "thông", "minh"]
        |
        +-- title.folded    text / fold diacritics
        |     ["dien", "thoai", "thong", "minh"]
        |
        +-- title.raw       keyword / exact string
              "Điện thoại thông minh"
```

At search time, each subfield analyzes the query accordingly. `multi_match` can combine scores and boost the diacritic-preserving field. `title.raw` is for exact filtering and sorting/aggregations where appropriate; it **does not replace** `text` fields for full-text search.

## 3. Diacritics, Unicode Normalization, and Spelling Variants

### 3.1. NFC and NFD: Identical Visually, Different in Character Sequence

Unicode can represent an accented character as a precomposed character (**NFC**) or a base character plus combining marks (**NFD**). For example, the letter `à` can be a single code point or `a` + combining grave accent. Two strings can look identical while having different bytes/code points.

Some inputs use different orthographical diacritic placements, such as `hòa` and `hoà`; **Unicode NFC does not automatically unify all diacritic placement variants that have the same pronunciation**. For specific words or phrases, language normalization rules or custom synonyms are needed.

Recommended workflow:

1. Normalize Unicode input at the **data boundary** (typically NFC), consistently for both documents and queries.
2. Keep the original version in `_source` if business logic requires it; do not alter display text uncontrollably.
3. Use analyzers to generate both diacritic-preserving and diacritic-folded representations.
4. Handle alternative spellings (`hoà`/`hòa`, abbreviations, loanwords) with tested dictionaries/synonyms.

### 3.2. What Does `asciifolding` Do?

Elasticsearch provides the `asciifolding` token filter to convert non-Basic Latin characters into ASCII equivalents **where rules exist**. For example, `à` → `a`. If the target includes `đ`, verify the actual output; in the lab, we add a character filter to replace `đ`/`Đ` with `d`/`D` so the behavior is clearly observable.

`asciifolding` has a `preserve_original` parameter. When enabled, the token stream can contain both the accented form and the folded form at the same position. This is useful in some designs, but makes scoring and token graphs more complex; this lab uses **two separate subfields**, making weights easier to tune and debug.

Do not treat accent folding as full **Unicode canonical normalization** or a universal normalization solution for all scripts. For deeper Unicode handling, review the `analysis-icu` plugin and its normalization mechanisms.

## 4. Lab 1 — Indexing Vietnamese with Diacritics and Searching Without Diacritics

Run the following requests in **Kibana Dev Tools → Console** on a lab environment with permissions to create indices, write documents, and search. The exercise uses only built-in analysis components without installing plugins. `number_of_replicas: 0` is for a single-node lab; it is not recommended as a default for fault-tolerant production.

### 4.1. Creating Analyzers and Multi-fields

```http
PUT /vi_search_lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "char_filter": {
        "vi_d_to_d": {
          "type": "mapping",
          "mappings": [
            "đ => d",
            "Đ => D"
          ]
        }
      },
      "analyzer": {
        "vi_exact": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        },
        "vi_folded": {
          "type": "custom",
          "char_filter": ["vi_d_to_d"],
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        },
        "vi_segmented": {
          "type": "custom",
          "tokenizer": "whitespace",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "vi_exact",
        "fields": {
          "folded": {
            "type": "text",
            "analyzer": "vi_folded"
          },
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "body": {
        "type": "text",
        "analyzer": "vi_exact",
        "fields": {
          "folded": {
            "type": "text",
            "analyzer": "vi_folded"
          }
        }
      },
      "title_seg": {
        "type": "text",
        "analyzer": "vi_segmented"
      },
      "category": {"type": "keyword"},
      "published_at": {"type": "date"}
    }
  }
}
```

Explanation:

- `title` and `body` preserve accented tokens, useful for **precision** when users type accurately.
- `title.folded` and `body.folded` produce folded tokens, helping **recall** when users omit diacritics.
- `title.raw` preserves the raw string for certain exact/sort operations; do not use full-text `match` on `keyword`.
- `title_seg` illustrates **input already segmented by the application** using the `_` convention in the example. Elasticsearch only uses `whitespace` to keep each segmented token intact, **it does not automatically segment Vietnamese words**.
- `vi_d_to_d` applies only to the folded pipeline; `_source.title` still keeps the exact content sent by the user.

Changing the analyzer of an already-indexed field usually requires creating a new index and reindexing so historical tokens remain consistent. Therefore, store the analyzer configuration and word segmenter version alongside your application configuration.

### 4.2. Verifying with the Analyze API

```http
POST /vi_search_lab/_analyze
{
  "analyzer": "vi_exact",
  "text": "Điện thoại cho học sinh"
}

POST /vi_search_lab/_analyze
{
  "analyzer": "vi_folded",
  "text": "Điện thoại cho học sinh"
}

POST /vi_search_lab/_analyze
{
  "analyzer": "vi_segmented",
  "text": "học_sinh sinh_học công_nghệ_thông_tin"
}
```

Inspect the `tokens` array containing `token`, `start_offset`, `end_offset`, `type`, and `position`. With the declared analyzers, the first two requests are expected to produce the tokens shown in Section 2, while the last request is expected to preserve three tokens:

```text
["học_sinh", "sinh_học", "công_nghệ_thông_tin"]
```

The underscore here is an **internal convention created by the preprocessing pipeline**, not an orthographical rule applied to displayed documents. It is only useful if both **index input and user query** are segmented consistently.

### 4.3. Indexing Sample Documents

```http
PUT /vi_search_lab/_doc/1?refresh=wait_for
{
  "title": "Điện thoại thông minh dành cho sinh viên",
  "body": "Hướng dẫn chọn điện thoại phù hợp với sinh viên.",
  "title_seg": "điện_thoại thông_minh dành cho sinh_viên",
  "category": "technology",
  "published_at": "2026-11-29"
}

PUT /vi_search_lab/_doc/2?refresh=wait_for
{
  "title": "Dien thoai gia re cho hoc sinh",
  "body": "Khuyen mai dien thoai cho hoc sinh.",
  "title_seg": "dien_thoai gia_re cho hoc_sinh",
  "category": "technology",
  "published_at": "2026-11-28"
}

PUT /vi_search_lab/_doc/3?refresh=wait_for
{
  "title": "Máy tính cho học sinh",
  "body": "Phù hợp bài tập trong trường học.",
  "title_seg": "máy_tính cho học_sinh",
  "category": "education",
  "published_at": "2026-11-27"
}

PUT /vi_search_lab/_doc/4?refresh=wait_for
{
  "title": "Sinh học ứng dụng",
  "body": "Tìm hiểu môn sinh học ở nhà trường.",
  "title_seg": "sinh_học ứng_dụng",
  "category": "science",
  "published_at": "2026-11-26"
}

PUT /vi_search_lab/_doc/5?refresh=wait_for
{
  "title": "Bán sách tiếng Việt",
  "body": "Giới thiệu sách bán chạy.",
  "title_seg": "bán sách tiếng_Việt",
  "category": "books",
  "published_at": "2026-11-25"
}

PUT /vi_search_lab/_doc/6?refresh=wait_for
{
  "title": "Bàn học gỗ",
  "body": "Bàn học phù hợp với học sinh.",
  "title_seg": "bàn_học gỗ",
  "category": "furniture",
  "published_at": "2026-11-24"
}
```

`refresh=wait_for` allows documents to become searchable after an appropriate refresh; avoid forcing manual refreshes per document during high-volume ingestion. In production, bulk indexing typically uses dedicated mechanisms to control throughput and data freshness.

### 4.4. Searching Exact Accented Text

```http
GET /vi_search_lab/_search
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

Document `1` containing `Điện thoại` is expected to match. Document `2`, written without diacritics (`Dien thoai`), **will not necessarily match** the diacritic-preserving field because the tokens differ. The `title` field is still analyzed with `vi_exact` and does not strip diacritics.

### 4.5. Searching Without Diacritics on the Subfield

```http
GET /vi_search_lab/_search
{
  "query": {
    "match": {
      "title.folded": {
        "query": "dien thoai",
        "operator": "and"
      }
    }
  }
}
```

This is expected to match both documents `1` and `2`; both are indexed with tokens `dien` and `thoai` in `title.folded`. If the query has diacritics (`điện thoại`), the subfield's pipeline also folds the query to unaccented tokens.

**Trade-off:** Searching for `"ban"` in `title.folded` can match both `Bán sách` and `Bàn học`. This is a consequence of **losing diacritic distinctions**. Do not treat the folded result set as semantic confirmation of word meaning.

### 4.6. Combining Both Subfields and Prioritizing Accented Matches

```http
GET /vi_search_lab/_search
{
  "query": {
    "multi_match": {
      "query": "điện thoại",
      "type": "most_fields",
      "fields": [
        "title^3",
        "title.folded"
      ],
      "operator": "and"
    }
  }
}
```

`most_fields` is suitable when **the same content is indexed with multiple analyzers**. Scores from the fields are combined. The `title^3` boost expresses the intent to prioritize accented tokens when they match, while keeping the accent-insensitive path on `title.folded`.

**Do not hard-code result ordering** solely based on boost values: `_score` also depends on BM25, term frequency, field length, document count, and corpus content. Measure with a representative query set and tune weights accordingly; when adding `body`/`body.folded`, verify whether the boosts and AND/OR conditions remain reasonable.

## 5. Lab 2 — Syllable Splitting, Compound Words, and `match_phrase`

### 5.1. Default `match` with OR Can Be Too Broad

Standard query:

```http
GET /vi_search_lab/_search
{
  "query": {
    "match": {
      "title.folded": "hoc sinh"
    }
  }
}
```

`match` defaults to `operator: or`; matching a single token may be enough to return a document. Therefore, `Sinh học ứng dụng`, `Máy tính cho học sinh`, and many titles containing either `học` or `sinh` can appear. This increases recall but tends to reduce precision.

Setting `operator: and`:

```http
GET /vi_search_lab/_search
{
  "query": {
    "match": {
      "title.folded": {
        "query": "hoc sinh",
        "operator": "and"
      }
    }
  }
}
```

Both `hoc` and `sinh` tokens must match within the field, **but not necessarily in order**. Therefore `Sinh học ứng dụng` can still match, even though the user searched for `học sinh`.

### 5.2. `match_phrase` Checks Token Order and Position

```http
GET /vi_search_lab/_search
{
  "query": {
    "match_phrase": {
      "title.folded": {
        "query": "hoc sinh",
        "slop": 0
      }
    }
  }
}
```

Under the tokenization in this lab, this query requires `hoc` to appear immediately before `sinh` by token position. It is expected to match `Máy tính cho học sinh` (document `3`) and `Dien thoai gia re cho hoc sinh` (document `2`), but **not** `Sinh học ứng dụng` (document `4`) because the order is reversed.

`slop: 0` requires adjacent positions; increasing `slop` allows gaps or reordering under phrase query rules, which can broaden results unexpectedly. Phrase queries partially address **token order**, but **do not turn two syllables into a single word** or understand Vietnamese semantics.

### 5.3. When True Compound Word Segmentation Is Needed

A further step is to use an appropriate **Vietnamese word segmenter** for context-aware segmentation, for example:

```text
Original input:       "Sinh viên học công nghệ thông tin"
Illustrative output:  "Sinh_viên học công_nghệ_thông_tin"

Original input:       "Học sinh tìm hiểu sinh học"
Illustrative output:  "Học_sinh tìm_hiểu sinh_học"
```

Tokens with underscores are **illustrative examples produced by a segmenter**, not default Elasticsearch output. Different word segmenters have different conventions, interfaces, and accuracy. Segmentation quality also depends on the domain, training data, new words, proper nouns, and chat-style text.

In the lab mapping, `title_seg` uses the `whitespace` tokenizer: if the application indexes `"học_sinh"`, but at search time sends `"học sinh"` **without applying the same segmentation**, the query produces two tokens `học` and `sinh` and may miss `học_sinh`. The application needs to:

1. Normalize Unicode and diacritics using consistent rules.
2. Run the **same segmenter tool and version** at both index time and search time, or explicitly design a compatibility mechanism.
3. Store the original text for display, highlighting, and quality inspection.
4. Use a separate field for segmented data rather than overwriting the original title.
5. Use a realistic query set to evaluate ambiguous compounds, proper nouns, English words, and typos.

To test the segmented field in the lab, use a query with the corresponding token:

```http
GET /vi_search_lab/_search
{
  "query": {
    "term": {
      "title_seg": "học_sinh"
    }
  }
}
```

Document `3` is expected. Document `2` uses unaccented `hoc_sinh`, so it **does not match** the diacritic-preserving `title_seg` field; to support both, design a dedicated segmented-and-folded subfield and apply the same rule to queries. A `term` query does not run an analyzer, so the example passes the exact indexed token.

## 6. ICU Plugin and Dedicated Word Segmentation Solutions

### 6.1. ICU Helps with Unicode, Not Automatically with Vietnamese Compound Words

Elastic provides the `analysis-icu` plugin with `icu_normalizer`, `icu_folding`, `icu_tokenizer`, and related components. It supports Unicode normalization/case folding and improves segmentation for **several Asian languages**.

According to the `icu_tokenizer` documentation, it relies on Unicode Text Segmentation and dictionary segmentation specifically for **Thai, Lao, Chinese, Japanese, and Korean**, along with special rules for Myanmar/Khmer. That list **does not guarantee** segmentation of Vietnamese compound words like `học_sinh` and `sinh_học`. Therefore:

- Use ICU when broader Unicode normalization/folding and appropriate plugin features are needed.
- Do not advertise `icu_tokenizer` as a dedicated Vietnamese word segmenter without measuring actual quality.
- If compound word segmentation is needed, use a Vietnamese word segmenter in the ingest/query pipeline or an appropriate plugin of the **exact compatible version**.
- Verify plugin installation eligibility in each environment; on self-managed clusters, plugins require version compatibility and must generally be installed on all relevant nodes. Cloud and Serverless environments have their own constraints.

Example **for use only when `analysis-icu` is installed**:

```http
POST /_analyze
{
  "tokenizer": "icu_tokenizer",
  "filter": ["icu_folding"],
  "text": "Điện thoại thông minh, công nghệ thông tin"
}
```

Inspect the actual `tokens` to see whether the tokenizer segments appropriately. Do not assume the output will contain a single token `"điện_thoại"` or `"công_nghệ_thông_tin"`.

### 6.2. Third-Party Plugins Have Operational Requirements

Community Vietnamese analysis plugins can provide specialized tokenizers/analyzers. When evaluating a plugin, check its license, supported Elasticsearch versions, API compatibility, security updates, ability to install on every node, and Vietnamese handling quality for your domain. A plugin that is improperly installed or incompatible during a cluster upgrade can prevent indices from opening or break analysis requests.

For architectures with multiple data sources and stable segmentation requirements, a dedicated preprocessing service is also an option: Java/Spring Boot sends text to a segmenter service or local library before indexing, and queries pass through the same pipeline. Version the segmentation model/dictionary as part of the **search schema version**.

## 7. Synonyms, Abbreviations, and Loanwords

Accent folding does not resolve `AI` ↔ `trí tuệ nhân tạo`, `điện thoại` ↔ `smartphone`, `sv` ↔ `sinh viên`, or `CNTT` ↔ `công nghệ thông tin`. This requires **synonym expansion**.

Elasticsearch provides the `synonym_graph` token filter to handle **multi-token synonyms** properly as a token graph at **search time**. It is designed for **search analyzers**; do not use `synonym_graph` as an index-time synonym filter. Token filter order and the analyzer used to parse synonym rules also matter.

Illustrative **configuration snippet to be included when creating a new index**, since the analyzer names and settings differ from the current lab:

```json
{
  "settings": {
    "analysis": {
      "filter": {
        "vi_domain_synonyms": {
          "type": "synonym_graph",
          "synonyms": [
            "smartphone, điện thoại",
            "sv, sinh viên",
            "ai, trí tuệ nhân tạo"
          ]
        }
      },
      "analyzer": {
        "vi_search_with_synonyms": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "vi_domain_synonyms"]
        }
      }
    }
  }
}
```

This is a truncated `settings` snippet, **not a complete create-index request**. Integrate it with the new index's analyzers and mappings, use a field indexed with a compatible analyzer, and then configure `search_analyzer` or specify the analyzer on the query. Do not send this fragment directly to `PUT /{index}/_settings` on an open index and assume everything takes effect.

**When using synonyms:**

- Synonym rules must align with the domain and the token forms produced by preceding filters. Test accent folding/normalization together with synonyms so a rule never fails to match.
- Multi-token phrases should use `synonym_graph` at search time. Query parsers can generate phrase queries for multi-word synonyms.
- Do not treat every synonym pair as unconditionally interchangeable: `điện thoại` and `smartphone` differ in some contexts, and `AI` could collide with another acronym.
- Manage rule sets centrally, version them, and build tests before reloading. Large synonym sets have memory overhead.
- Abbreviations, product names, typos, and English spellings should be evaluated separately.

## 8. Relevance Scoring: Balancing Precision and Recall

Two goals must be measured independently:

- **Precision:** out of the returned results, how many are actually relevant?
- **Recall:** out of all relevant results in the corpus, how many did the system find?

Accent folding can increase recall but lower precision. Phrase queries can improve precision for multi-syllable phrases but may miss phrasing variations. Dedicated word segmentation can improve compound word matching, but may also mis-segment new words or unaccented sentences.

### 8.1. Combining Multiple Signals with Priority Ordering

Example query using `bool.should` to reward accented phrase matches alongside broader matching clauses:

```http
GET /vi_search_lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "điện thoại",
            "type": "most_fields",
            "fields": [
              "title^3",
              "title.folded",
              "body",
              "body.folded"
            ]
          }
        }
      ],
      "should": [
        {
          "match_phrase": {
            "title": {
              "query": "điện thoại",
              "boost": 5
            }
          }
        }
      ]
    }
  }
}
```

`must` ensures a matching path exists; `should` boosts the score if the diacritic-preserving title contains the exact phrase. Scores depend on BM25/corpus statistics and boost values; benchmark the result ordering rather than assuming this query is always optimal for every dataset. When filtering by category, place it inside `bool.filter` so filtering conditions do not alter `_score`.

Category filter example:

```http
GET /vi_search_lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "dien thoai",
            "type": "most_fields",
            "fields": ["title", "title.folded"]
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "technology"
          }
        }
      ]
    }
  }
}
```

### 8.2. Common Pitfalls When Tuning Scoring

| Action | Potential benefit | Risk |
|---|---|---|
| Boost diacritic-preserving fields | Prioritizes exact matches | Can push irrelevant documents too high if boosted excessively |
| Use diacritic-folded fields | Supports unaccented queries | Confuses words with different meanings that share the same unaccented form |
| `operator: and` | Limits results with too few matching tokens | Misses long queries, abbreviations, or queries missing a token |
| `match_phrase` | Preserves word order and position | Misses inserted words or differently segmented compound words |
| Synonyms | Expands abbreviations/equivalents | Expands to wrong semantics, increases query complexity |
| Fuzziness | Handles some typing errors | Easily confuses short syllables, increases search cost |
| Edge n-gram/autocomplete | Suggestions while typing | Increases index size and can reduce selectivity |
| Vector/semantic search | Can find semantically similar sentences | Inference/storage cost; requires quality measurement and lexical pairing |

**Fuzziness does not fix all Vietnamese errors.** It relies on token edit distance and does not understand tone marks or compound words. With very short tokens, fuzziness can cause many unrelated words to match each other. When using `fuzziness: AUTO`, measure on real data and control expensive queries.

## 9. Testing Vietnamese Search Quality

A Vietnamese search system needs an **evaluation dataset** consisting of realistic queries and a list of labeled relevant documents. Do not infer production-ready quality from a handful of results displayed in Kibana.

### 9.1. Recommended Test Matrix

| Group | Sample query | What to observe |
|---|---|---|
| Full diacritics | `điện thoại` | Are diacritic-preserving fields prioritized? |
| Unaccented | `dien thoai` | Are `Điện thoại` documents found? |
| Different diacritics and meanings | `bán sách`, `bàn học` | Does folding produce false positives? |
| Reversed-syllable compounds | `học sinh` and `sinh học` | Does `match_phrase` reduce wrong matches? |
| Multi-word phrases | `công nghệ thông tin` | Does the segmenter handle the phrase consistently? |
| Abbreviations | `CNTT`, `AI`, `sv` | Are synonyms domain-accurate? |
| Loanwords | `smartphone` vs `điện thoại` | Is expansion contextually appropriate? |
| Typos | `dien thoia` | Does typo tolerance improve recall without excessive noise? |
| Composed/decomposed Unicode | `cà`, `ca\u0300` | Is normalization consistent between index and query? |
| Proper nouns | `Đà Nẵng`, `Hồ Chí Minh` | Do not break nicknames, spelling variants, or place names |
| Special characters | `C++`, `C#`, `AI/ML` | Does the tokenizer strip domain-critical symbols? |
| Mixed Vietnamese/English | `Spring Boot cơ bản` | Does the analyzer handle both English and Vietnamese stably? |

Labels should reflect **user intent**: a user searching for `bàn học` considers `Bàn học gỗ` relevant and `Bán sách tiếng Việt` noise, even though both share the token `ban` after folding.

### 9.2. Useful Metrics

- **Precision@k:** proportion of relevant documents in the top `k` results (e.g., `k = 5, 10`).
- **Recall@k:** out of all labeled relevant documents, how many appear in the top `k` results?
- **MRR:** based on the rank of the first relevant result; useful when users typically want one primary answer.
- **NDCG@k:** evaluates ranking with graded relevance levels (highly relevant, fairly relevant, irrelevant).
- **Zero-result rate:** proportion of queries returning no hits; break down by accented, unaccented, and abbreviated queries.
- **Latency p95/p99:** cost of returning results under load; measure alongside error/timeout rate, not just server `took`.

Test incrementally from the `vi_exact` baseline, adding `vi_folded`, phrase boost, synonyms, and word segmentation. Keep the corpus and query set fixed when comparing, then analyze improved and regressed queries. Changing analyzers typically changes the inverted index, so benchmarks must record the version and index state.

## 10. Java/Spring Boot Integration

### 10.1. Normalizing Unicode Before Sending

Java provides `java.text.Normalizer` to convert Unicode to NFC:

```java
import java.text.Normalizer;

public final class VietnameseText {
    private VietnameseText() {}

    public static String nfc(String input) {
        if (input == null) {
            return null;
        }
        return Normalizer.normalize(input, Normalizer.Form.NFC);
    }
}
```

NFC handles canonical composition/decomposition; it **does not strip diacritics, fix spelling errors, or normalize all Vietnamese tone-placement variants**. Apply the same policy in both index and query pipelines. Avoid overwriting text needed for display or legal retention; keep the original and use the normalized form for search.

### 10.2. Elasticsearch Java API Client Example

The following Java snippet illustrates sending a `multi_match` query to the index from a configured client (with valid TLS and credentials):

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;

String query = VietnameseText.nfc(userInput);

SearchResponse<Article> response = client.search(
    s -> s.index("vi_search_lab")
          .query(q -> q.multiMatch(mm -> mm
              .query(query)
              .fields("title^3", "title.folded", "body", "body.folded"))),
    Article.class
);

// Article is a DTO/record matching the JSON _source.
// Iterate response.hits().hits(), read hit.source() and hit.score() if needed.
```

The example assumes `ElasticsearchClient client`, `userInput`, and the `Article` class already exist; it is not a standalone Java program. In a real application, add timeouts, query size limits, pagination, authentication, logging that does not leak sensitive data, and monitoring.

With Spring Data Elasticsearch, you can use `ElasticsearchOperations` or a repository matching a compatible release train to build the corresponding query. If fine-grained control over analyzers/`multi_match` is needed, choose how to construct a native query based on the API of your Spring Data version. Avoid accepting arbitrary index names from user requests; use managed aliases and least-privilege `read` permissions.

### 10.3. Production Analyzer Update Workflow

1. Version the analysis configuration and word segmenter/dictionary version alongside your code.
2. Create a new index with the updated mappings/analyzers; Elasticsearch does not automatically reanalyze documents already in an old index when analyzer logic changes.
3. Reindex the data source, regenerate segmented fields, and synchronize writes occurring during cutover.
4. Compare the labeled query set, latency, index size, CPU/heap, parse errors, and accented/unaccented results.
5. Switch the read alias in a single request after data verification; retain a rollback plan in case ranking degrades.

Do not grant end-user services `manage` permissions on mappings or plugin installation. Manage cluster authorization and TLS separately; analyzer logic does not replace security controls.

## 11. Troubleshooting and Design Decisions

| Symptom | Common cause | Resolution |
|---|---|---|
| `dien thoai` does not find `Điện thoại` | Query/index goes only to a diacritic-preserving field | Use `title.folded` indexed with a diacritic-folding analyzer |
| `bán` returns `bàn` | Folding removes word distinctions | Prioritize diacritic-preserving fields, phrase boost, evaluate query intent |
| `học sinh` returns `sinh học` | Query matches syllables regardless of order | Try `match_phrase` or word segmentation |
| `học_sinh` does not match `hoc sinh` | Segmentation and folding pipelines are inconsistent | Align index/query analysis, add a segmented-folded field |
| `match` returns partial query matches | `operator: or` is the default | Tune `operator`/`minimum_should_match` based on requirements |
| A phrase splits into multiple tokens even with ICU installed | ICU tokenizer is not a dedicated Vietnamese compound word segmenter | Test the tokenizer, consider a dedicated word segmenter |
| Exact keyword fails due to casing/diacritics | `keyword` is not analyzed like `text` | Use a normalizer or dedicated field when required by business logic |
| `synonym_graph` does not expand phrases | Rules do not match post-analyzer tokens, wrong config/filter, or missing plugin/permissions | Inspect `_analyze`, token positions, and search analyzer |
| Fuzzy returns too many unrelated results | Short tokens and overly wide edit distance | Restrict fuzziness, query class, and benchmark |
| New queries rank differently after reindex | BM25, tokenization, synonyms, shard count, and corpus changed | Compare analyzers, `_explain`/`_profile`, measure NDCG |
| Typing combining marks yields different results | Unicode normalization differs between source and query | Normalize to NFC on both sides, test composed/decomposed |
| Plugin-dependent segmenter fails to start after upgrade | Plugin is incompatible with the Elasticsearch version | Check compatibility/installation before upgrading, test on staging |

Useful commands for investigation:

```http
GET /vi_search_lab/_mapping
GET /vi_search_lab/_settings

POST /vi_search_lab/_analyze
{
  "field": "title.folded",
  "text": "Điện thoại thông minh"
}

GET /vi_search_lab/_explain/1
{
  "query": {
    "match": {
      "title.folded": "dien thoai"
    }
  }
}
```

`_explain` shows how a score is computed for a document and query; `profile` breaks down execution time across Query DSL parts, but adds overhead and does not reflect all network/coordinator time. Use them for diagnostics rather than drawing performance conclusions from a single request.

## 12. Review Questions

**Question 1.** Why does `asciifolding` help search `điện thoại` using `dien thoai`, yet cause ambiguity between `bán` and `bàn`?  
*Hint:* It increases matchability by discarding diacritic information; precision may decrease.

**Question 2.** The strings `học sinh` and `sinh học` share the same two syllables. Is `operator: and` enough to tell them apart?  
*Hint:* No. It only requires all tokens to be present; `match_phrase` checks order and position.

**Question 3.** Does `match_phrase` completely solve Vietnamese compound word segmentation?  
*Hint:* No. It uses the analyzer's token positions and does not infer word boundaries by itself.

**Question 4.** Why can simply setting `search_analyzer: vi_folded` on a field indexed with `vi_exact` cause searches to fail?  
*Hint:* The query produces unaccented tokens, while the inverted index only contains accented tokens.

**Question 5.** When using an external word segmenter outside Elasticsearch, where must the pipeline be applied?  
*Hint:* At both index time and search time; synchronize the segmenter version.

**Question 6.** Does the ICU tokenizer automatically understand Vietnamese compound words like a dedicated NLP word segmenter?  
*Hint:* There is no such guarantee; you must test it.

**Question 7.** To make `AI` match `trí tuệ nhân tạo`, which component should you look at?  
*Hint:* `synonym_graph` at search time with multi-word synonym rules, verifying token analysis.

**Question 8.** When adding `title.folded` to an index that already has data, are existing documents automatically indexed into the new field?  
*Hint:* No; backfill via update-by-query or an appropriate reindex.

**Question 9.** Why should you measure NDCG/Precision@k alongside zero-result rate?  
*Hint:* More results do not mean the **right** results appear at the top.

## 13. Official References

1. [Standard analyzer and Unicode word boundaries](https://www.elastic.co/docs/reference/text-analysis/analysis-standard-analyzer).
2. [ASCII folding token filter, preserve_original](https://www.elastic.co/docs/reference/text-analysis/analysis-asciifolding-tokenfilter).
3. [Mapping character filter](https://www.elastic.co/docs/reference/text-analysis/analysis-mapping-charfilter).
4. [Analyze API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-analyze).
5. [Multi-fields — indexing the same content with multiple analyzers](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/multi-fields).
6. [Index and search analysis — compatible analyzers](https://www.elastic.co/docs/manage-data/data-store/text-analysis/index-search-analysis).
7. [search_analyzer — configuring a search-time analyzer](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-analyzer).
8. [Match query and operator/fuzziness](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query).
9. [Match phrase query and slop](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query-phrase).
10. [Multi-match query — most_fields and boost](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query).
11. [Synonym graph token filter — multi-word synonyms](https://www.elastic.co/docs/reference/text-analysis/analysis-synonym-graph-tokenfilter).
12. [ICU analysis plugin](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu), [ICU tokenizer](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-tokenizer), and [ICU folding](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu-folding).
13. [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java) and [Spring Data Elasticsearch](https://docs.spring.io/spring-data/elasticsearch/reference/).
14. [Search explain API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-explain) and [Search Profile API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile).

These reference pages may describe the current Elasticsearch release. For Vietnamese analysis plugins, segmentation algorithms, and synonyms, verify against your **exact cluster version** and real data before deploying.

## 14. Cleaning Up Lab Data

Once you have finished practicing in an **isolated lab environment**, you can delete the sample index:

```http
DELETE /vi_search_lab
```

This command deletes the index and all documents inside it. Do not run it on production resources or shared indices.
