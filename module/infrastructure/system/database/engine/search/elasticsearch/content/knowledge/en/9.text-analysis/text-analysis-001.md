# An Analyzer Consists of Character Filters, a Tokenizer, and Token Filters

**Chapter:** Text Analysis  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Context:** Elasticsearch uses Apache Lucene to index documents, perform full-text search, and score relevance. An analyzer is the bridge between the application's text strings and the terms that Query DSL actually matches against. Understanding analyzers helps you design mappings, improve relevance, control index/search costs, and integrate reliably via the REST API, Java API Client, or Spring Data Elasticsearch.

## 1. From User Input to Searchable Terms

Suppose a lesson search system receives a document:

~~~json
{
  "id": "article-101",
  "title": "<h2>Học Elasticsearch: Tìm kiếm Toàn Văn</h2>",
  "category": "search"
}
~~~

A user enters **"tìm kiếm elasticsearch"**, while the title contains HTML tags, uppercase letters, and punctuation. If we compare the two strings verbatim, they do not match. For effective full-text search, Elasticsearch typically uses an **analyzer** to transform text into a sequence of tokens according to defined rules. Those tokens are used to build the inverted index and to analyze queries.

A custom analyzer typically has the following structure:

~~~mermaid
flowchart LR
    A["Original string: <h2>Học Elasticsearch: Tìm kiếm</h2>"] --> B["Character filter: strip HTML tags"]
    B --> C["Tokenizer: split into tokens"]
    C --> D["Token filter: lowercase, normalize, filter tokens"]
    D --> E["Token stream"]
    E --> F["Lucene inverted index / query analysis"]
~~~

The stages must always be understood in order:

1. **Character filters** process the **character string before tokenization**. There may be zero or many of them; they are applied in the order declared.
2. **Tokenizer** turns the processed string into tokens. A `custom` analyzer has **one tokenizer**.
3. **Token filters** process the **token stream after the tokenizer**: changing case, folding or removing diacritics, removing stop words, generating synonyms, stemming, and so on. They are also applied in order.

**The final output is not a copy of the original string.** An analyzer can alter letters, drop tokens, generate new tokens, or adjust token positions. You must inspect it with `_analyze` to know what a specific configuration actually does.

### Learning Objectives

After this lesson, you will be able to:

- Explain why character filters, the tokenizer, and token filters are three separate stages.
- Compare the `standard`, `whitespace`, and `keyword` tokenizers and choose the right one for a given problem.
- Create a custom analyzer, attach it to a `text` mapping, and use `_analyze` to inspect tokens, positions, and offsets.
- Distinguish the `analyzer` used at index time from the `search_analyzer` used when running full-text queries.
- Explain the roles of `synonym_graph`, `asciifolding`, stop words, stemming, and the impact of token filter ordering.
- Recognize the limitations of basic analyzers with Vietnamese text; determine how to test quality against real data.
- Connect analyzers to Query DSL, BM25, phrase search, highlighting, index size, and reindexing strategies.

## 2. Clearly Distinguishing the Three Components

| Component | Input Received | Output Produced | Examples | What It Is Not Responsible For |
|---|---|---|---|---|
| **Character filter** | Character string | Transformed string, with potential offset correction | `html_strip`, `mapping`, `pattern_replace` | Does not directly produce a list of word tokens |
| **Tokenizer** | String after character filters | Sequence of tokens with metadata | `standard`, `whitespace`, `keyword`, `pattern` | Not a synonym/stemming processor |
| **Token filter** | Token stream | Processed token stream, potentially adding/removing tokens | `lowercase`, `asciifolding`, `stop`, `stemmer`, `synonym_graph` | Does not process text as a raw string before the tokenizer |

**Intuitive example:** With `"<b>Café Search</b>"`, the `html_strip` character filter can remove HTML tags; the `standard` tokenizer splits the text into two tokens; `lowercase` converts uppercase letters to lowercase; `asciifolding` can convert `café` to `cafe`.

An example token result for that pipeline could be:

~~~text
cafe
search
~~~

This is an example for one specific configuration, not a definition that all Elasticsearch analyzers split and normalize in the same way.

## 3. Character Filters: Cleaning the String Before the Tokenizer

### 3.1. `html_strip`

When documents come from a CMS, product descriptions or lessons may contain HTML. The `html_strip` character filter removes markup tags and decodes certain HTML entities so that the tokenizer receives the text content.

~~~http
POST /_analyze
{
  "char_filter": ["html_strip"],
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "<p>Search <strong>Elasticsearch</strong> &amp; Lucene</p>"
}
~~~

Check `tokens[].token` in the response. With this basic example, the core tokens will include `search`, `elasticsearch`, and `lucene`; do not rely on an exact count of tokens for punctuation or entities without observing the output on the version you are using.

**Note:** `html_strip` only affects **the text used during analysis**. It does not automatically clean `_source`; the application still needs to consider HTML sanitization for safe rendering and handling of source data.

### 3.2. `mapping` Character Filter

`mapping` replaces one character sequence with another **before the tokenizer runs**. It is useful when normalizing specific symbols according to data conventions.

~~~http
POST /_analyze
{
  "char_filter": [
    {
      "type": "mapping",
      "mappings": [
        "æ => ae"
      ]
    }
  ],
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "Encyclopædia Elasticsearch"
}
~~~

With this replacement, words containing `æ` are converted to a form with `ae` before tokenization. The mapping configuration must explicitly reflect the allowed transformations; replacing too many characters can erase important distinctions between codes, proper nouns, or technical terms.

### 3.3. `pattern_replace` Character Filter

`pattern_replace` uses a regular expression to replace strings before the tokenizer. For example, replacing underscores with spaces:

~~~http
POST /_analyze
{
  "char_filter": [
    {
      "type": "pattern_replace",
      "pattern": "_",
      "replacement": " "
    }
  ],
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "Spring_Data Elasticsearch"
}
~~~

The goal is for `Spring_Data` to be analyzed according to the application's word-splitting conventions. Test inputs containing hyphens, underscores, and various technical codes, then inspect the actual tokens.

Complex regexes can consume CPU or alter **offsets** unexpectedly, affecting highlighting. Only use string replacements that are truly necessary; test with long text, Unicode, and edge cases.

### 3.4. Multiple Character Filters in One Analyzer

Character filters run sequentially. For example:

~~~text
Input
  → html_strip
  → mapping
  → tokenizer
  → token filters
~~~

Order can affect the result: one mapping replacement might produce a string that a subsequent filter recognizes differently. Do not treat character filters as a "cosmetic" step; they can change the set of tokens that are indexed and searched.

## 4. Tokenizer: Deciding the Boundaries Between Tokens

The tokenizer is a required stage in a custom analyzer. It typically emits each token along with metadata such as **position**, **start_offset**, and **end_offset**. Lucene uses this metadata in operations such as phrase/proximity search and highlighting.

### 4.1. Comparing Common Tokenizers

| Tokenizer | How It Works | Suitable Scenarios | Risk If Chosen Wrong |
|---|---|---|---|
| `standard` | Unicode text segmentation following word/letter boundaries; handles punctuation algorithmically | General natural language text | Not synonymous with deep semantic word segmentation for every language |
| `whitespace` | Splits on whitespace; most punctuation remains inside tokens | Data with already normalized whitespace | `"search,"` may differ from `"search"` |
| `keyword` | Keeps the entire string as a single token | Cases where you want to process the whole string inside an analyzer | Unsuitable if you need to search individual words |
| `pattern` | Uses a regex to choose token boundaries | Codes or formats with explicit delimiters | Wrong regex or segmentation drops desired tokens |
| `ngram` / `edge_ngram` | Generates substrings or prefixes at the tokenizer stage | Autocomplete and partial-word matching, after careful design | Rapidly increases token count and index size; do not use unconditionally |

**Do not confuse the `keyword` tokenizer with the `keyword` field mapping type.** The tokenizer is a component inside an analyzer; a `keyword` field is a mapping type intended for exact matching and typically does not run a full-text analyzer the way a `text` field does.

### 4.2. Direct Observation with the Analyze API

With the same string, swap the tokenizer:

~~~http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "Spring-Boot: Search API"
}

POST /_analyze
{
  "tokenizer": "whitespace",
  "filter": ["lowercase"],
  "text": "Spring-Boot: Search API"
}

POST /_analyze
{
  "tokenizer": "keyword",
  "filter": ["lowercase"],
  "text": "Spring-Boot: Search API"
}
~~~

Compare the results by **token text and token count**, then inspect positions and offsets:

- `standard` typically splits on word boundaries and punctuation according to Unicode rules.
- `whitespace` relies only on whitespace, so parts with `-` or `:` may remain intact.
- `keyword` produces a single token containing the entire string, after which `lowercase` converts uppercase letters within that whole token.

The key point is that **the same input with different tokenizers can lead to different inverted indexes**. If an analyzer only modifies tokens in the token filter stage, you cannot universally "fix" a mis-split word boundary there; you need to revisit the tokenizer choice or field architecture.

### 4.3. A Token Has More Than Just `token`

Abbreviated sample response from `_analyze`:

~~~json
{
  "tokens": [
    {
      "token": "spring",
      "start_offset": 0,
      "end_offset": 6,
      "type": "<ALPHANUM>",
      "position": 0
    },
    {
      "token": "data",
      "start_offset": 7,
      "end_offset": 11,
      "type": "<ALPHANUM>",
      "position": 1
    }
  ]
}
~~~

This is a **sample response illustrating the metadata structure** of two tokens, not tied to the three tokenizer requests above. Field meanings:

- `token`: the generated term.
- `position`: the logical position in the token stream, especially important for phrase and proximity queries.
- `start_offset`, `end_offset`: character positions of the corresponding text span, supporting highlighting and other operations.
- `type`: token type assigned by the tokenizer.

Character filters can adjust offsets to preserve alignment with the original text. A token filter such as a stop word remover can drop a token while leaving a position gap. Therefore, looking only at `tokens[].token` may not be enough when investigating phrase or highlight issues.

## 5. Token Filters: Transforming the Token Stream After Splitting

After the tokenizer, token filters run in the declared order. Some filters only transform token text; some remove or add tokens; some build a multi-branch token graph. This is where the normalization rules of many analyzers are decided.

| Token Filter | Typical Behavior | Impact When Used |
|---|---|---|
| `lowercase` | Converts tokens to lowercase | `Search` and `search` typically become the same form |
| `asciifolding` | Maps many accented Latin characters to ASCII equivalents | Can improve accent-insensitive matching, but loses diacritic distinctions |
| `stop` | Removes defined stop words | Reduces common tokens, but can lose meaning or affect phrases |
| `stemmer` | Reduces words to morphological base forms for a language | Can conflate word variants; not equivalent to Vietnamese word segmentation |
| `synonym_graph` | Expands/maps synonyms in a token graph | Supports multi-word synonyms in search-time analysis |
| `unique` | Deduplicates tokens as configured | Reduces some duplicate tokens, but requires checking position and semantics |
| `edge_ngram` | Generates token prefixes | Useful for certain autocomplete designs, but increases index size |

### 5.1. Token Filter Order Makes a Difference

Example pipeline:

~~~text
Input text: "Café AND Search"
→ standard tokenizer
→ lowercase
→ asciifolding
→ stop filter (assuming stopword "and" is configured)
→ tokens: "cafe", "search"
~~~

If you place a stop filter with a lowercase word list **before** `lowercase`, `"AND"` may not be removed by the `"and"` list. Similarly, synonym rules must be normalized consistently with the incoming tokens. Therefore, token filter configuration should be treated as an ordered pipeline, not a set of independent flags.

### 5.2. Diacritic Removal and Consequences for Vietnamese

For a word like `"café"`, `asciifolding` typically produces `"cafe"`. However, Vietnamese has tone marks, diacritics, compound words, and many word pairs whose meanings change when diacritics are stripped. Do not assume `asciifolding` is a complete Vietnamese search solution.

In practice, you should test pairs such as:

| Input | Purpose of Check |
|---|---|
| `"cà phê"` / `"ca phe"` | Diacritic folding and query equivalence |
| `"Đà Nẵng"` / `"Da Nang"` | Character normalization and proper nouns |
| `"lập trình"` / `"lap trinh"` | Multi-syllable compound words |
| `"má"` / `"ma"` | Risk of losing semantic distinction when folding diacritics |
| `"Spring Boot"` / `"springboot"` | Technical terms with/without spaces |

For applications with high quality requirements, evaluate appropriate language tokenizers/analyzers, domain-specific synonyms, ranking, and real user query data. Elasticsearch's `standard` analyzer does not include a linguistic Vietnamese word segmentation model by default.

### 5.3. Synonyms and the Token Graph

Suppose a user types `"ES"` while the document stores `"Elasticsearch"`. A `synonym_graph` token filter in the **search analyzer** can help expand the query. For multi-word synonyms, the token graph also helps preserve the positional relationships needed for phrase queries.

Do not expand synonyms by turning every word into every loosely related term. `"java"` can mean the programming language, the island of Java, or coffee; overly broad synonyms can produce wrong results. A synonym set must have an owner, versioning, a testing process, and a clear update workflow.

**Practical recommendation:** Use `synonym_graph` during query analysis, especially for multi-token synonyms. Do not apply `synonym_graph` to an index analyzer unless you understand the limitations of token graphs at index time.

## 6. Designing Custom Analyzers and Mappings for an Index

The lab project is a technical article search service. Requirements:

- `title` and `body` are used for full-text search.
- `category` is used for exact filtering and aggregations.
- `title.raw` preserves the original string for exact matching or sorting as needed.
- Case variations and some Latin diacritics are normalized at search time.
- Search accepts the abbreviation `es` as a synonym for `elasticsearch`.

### 6.1. Declaring Custom Analyzers

~~~http
PUT /text-analysis-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "filter": {
        "tech_synonyms_v1": {
          "type": "synonym_graph",
          "synonyms": [
            "es, elasticsearch"
          ]
        }
      },
      "analyzer": {
        "article_index_v1": {
          "type": "custom",
          "char_filter": ["html_strip"],
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        },
        "article_search_v1": {
          "type": "custom",
          "char_filter": ["html_strip"],
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding", "tech_synonyms_v1"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "article_index_v1",
        "search_analyzer": "article_search_v1",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "body": {
        "type": "text",
        "analyzer": "article_index_v1",
        "search_analyzer": "article_search_v1"
      },
      "category": {
        "type": "keyword"
      },
      "published_at": {
        "type": "date"
      }
    }
  }
}
~~~

**Explanation:**

- `article_index_v1` runs `html_strip → standard → lowercase → asciifolding`; used when indexing `text` fields.
- `article_search_v1` adds `tech_synonyms_v1` after the normalization steps so `es` and `elasticsearch` variants can be expanded at search time.
- `search_analyzer` is used when analyzing applicable full-text queries. `analyzer` is the analyzer used for indexing (and can be used as the default for search if `search_analyzer` is not specified).
- `category` is `keyword`, convenient for `term`, filters, and `terms` aggregations; it does not need a full-text custom analyzer.
- `title.raw` is a `keyword` multi-field with a different representation from `title`: HTML tags or diacritics in the original string can still affect exact matching on `title.raw`.
- `number_of_shards: 1`, `number_of_replicas: 0` is only suitable for a single-node lab environment; production designs must account for fault tolerance and capacity.

The analyzer names `article_index_v1` and `article_search_v1` are intentionally versioned so that changing analysis rules later is easier to manage. They are not built-in Elasticsearch analyzer names.

### 6.2. Why Define Analyzers in Settings First?

The `title` field references the two analyzers by name. When the index is created, Elasticsearch must be able to resolve the referenced analyzer/token filter configurations. If a name does not exist or a synonym configuration is invalid, index creation can fail.

Index templates or component templates in real systems should ensure that **analysis settings and related mappings are applied together** when a new index is created.

## 7. Using `_analyze` to Verify Each Layer

The `_analyze` API is the most important tool during analyzer design. It lets you test an existing analyzer, the analyzer declared on a field, or directly experiment with a combination of character filters, tokenizer, and token filters.

### 7.1. Checking the Index Analyzer

~~~http
POST /text-analysis-lab/_analyze
{
  "analyzer": "article_index_v1",
  "text": "<h2>Café Elasticsearch &amp; Lucene</h2>",
  "explain": true
}
~~~

Verify:

1. Are the HTML tags stripped from the token text?
2. Are uppercase words converted to lowercase?
3. Does `Café` become `cafe`?
4. Are the token boundaries what you want? Which tokens were dropped?
5. Are `start_offset`/`end_offset` and `position` reasonable?

`explain: true` provides more detail about the analysis process depending on the API capabilities and version in use, but it does not by itself guarantee that the analyzer fits the business requirements.

### 7.2. Checking the Search Analyzer

~~~http
POST /text-analysis-lab/_analyze
{
  "analyzer": "article_search_v1",
  "text": "ES",
  "explain": true
}
~~~

When `lowercase` turns `ES` into `es`, `synonym_graph` can add an equivalent token path for `elasticsearch`. Read the actual response to verify the tokens and position graph rather than inferring from the configuration alone.

Compare with:

~~~http
POST /text-analysis-lab/_analyze
{
  "analyzer": "article_index_v1",
  "text": "ES"
}
~~~

The index analyzer has no synonym filter, so it only reflects the basic steps. This difference is intentional: indexed data keeps a simpler set of terms, while queries can expand via synonyms.

### 7.3. Checking by Field Mapping

~~~http
POST /text-analysis-lab/_analyze
{
  "field": "title",
  "text": "Học Elasticsearch"
}
~~~

When specifying `field` within an index, the Analyze API uses the analyzer declared on that field. For systems that define both `analyzer` and `search_analyzer`, you should **explicitly specify the analyzer name** as in the two examples above when comparing index-time and search-time behavior accurately.

### 7.4. Comparing the Design on a Shared Input Set

| Input to Test | Index Analyzer | Search Analyzer | What to Verify |
|---|---|---|---|
| `"<p>Elasticsearch</p>"` | Strips HTML, generates tokens from text | Same, then applies synonyms | No tokens created from HTML tag names |
| `"Café"` | Normalizes case and diacritics | Same | Trade-off between accented/unaccented matching |
| `"ES"` | Token `es` | `es` and synonym path | Abbreviation query can find the right document |
| `"Spring Boot"` | Split by tokenizer | Split similarly | Two tokens do not automatically match `springboot` |
| `"Đà Nẵng"` | Depends on Unicode tokenizer/filter | Same | Test on Vietnamese empirically; do not guess |
| `"R&D"` | Boundaries depend on tokenizer | Same | Do not accidentally lose technical codes |

Every time you change a filter, save the analysis output for sample queries to compare. A change that improves the `"Café"` case but breaks accented product codes or proper nouns must also be recorded.

## 8. Observing the Impact on Indexing and Query DSL

### 8.1. Creating Sample Documents

~~~http
PUT /text-analysis-lab/_doc/article-101
{
  "title": "<h2>Học Elasticsearch Cơ Bản</h2>",
  "body": "Tìm hiểu cách xây dựng index và sử dụng Query DSL.",
  "category": "search",
  "published_at": "2026-11-10T10:00:00Z"
}

PUT /text-analysis-lab/_doc/article-102
{
  "title": "Café và tìm kiếm toàn văn",
  "body": "Phân tích văn bản giúp xử lý chữ hoa, dấu và token.",
  "category": "analysis",
  "published_at": "2026-11-11T10:00:00Z"
}

POST /text-analysis-lab/_refresh
~~~

Calling `_refresh` here makes the lab easy to reproduce. In production, do not force a refresh after every document because it can reduce throughput and create many small segments.

### 8.2. `match` Uses the Field's Analyzer

~~~http
GET /text-analysis-lab/_search
{
  "query": {
    "match": {
      "title": {
        "query": "ES"
      }
    }
  },
  "highlight": {
    "fields": {
      "title": {}
    }
  }
}
~~~

Because `title` has a search analyzer containing the synonym `es, elasticsearch`, the query `"ES"` can find document `article-101`, which contains `Elasticsearch`. If the results differ from expectations, check the output of `_analyze`, the effective mapping, and the executed query.

### 8.3. `term` on `keyword` vs. `match` on `text`

~~~http
GET /text-analysis-lab/_search
{
  "query": {
    "term": {
      "category": {
        "value": "search"
      }
    }
  }
}
~~~

The query above filters on an exact keyword. Do not arbitrarily use `term` directly on `title` as a replacement for `match`, because `term` does not analyze the query string the way full-text `match` does. For example, `term` with `"Elasticsearch"` may not match the `"elasticsearch"` term in a lowercased `text` field.

If you want to match a title verbatim, you can query `title.raw` as a keyword (subject to appropriate `ignore_above` limits):

~~~http
GET /text-analysis-lab/_search
{
  "query": {
    "term": {
      "title.raw": {
        "value": "<h2>Học Elasticsearch Cơ Bản</h2>"
      }
    }
  }
}
~~~

`title.raw` stores the raw keyword string; hence the sample with HTML tags is used here to illustrate the difference between text analysis and exact matching. To avoid depending on user-entered HTML, real-world applications typically include a source-data/field normalization step before indexing.

### 8.4. How Do Analyzers Affect Scoring?

BM25 and relevance algorithms use term information, frequencies, and field lengths. When an analyzer collapses multiple variants into one term, **document frequency** and **term frequency** for those terms can change; ranking results can shift.

For example, if an analyzer removes `"java"` as a stop word in a programming search engine, queries about Java can lose an important signal. If a synonym expands `"spring"` into unrelated meanings, the result set broadens excessively.

Therefore, analyzer quality must be measured using a representative query set and relevance labels, along with metrics such as Precision@k and NDCG@k when evaluation data is available. **You cannot conclude an analyzer is good just because one `_analyze` example returns reasonable tokens.**

## 9. Index-Time vs. Search-Time Analyzers

These two moments are not the same:

~~~mermaid
flowchart TB
    subgraph INDEX["Index time"]
      I1["Document JSON"] --> I2["Field mapping: analyzer"]
      I2 --> I3["Token stream"]
      I3 --> I4["Lucene inverted index"]
    end
    subgraph SEARCH["Search time"]
      S1["User enters query"] --> S2["Query DSL: search_analyzer"]
      S2 --> S3["Query terms / token graph"]
      S3 --> S4["Match against inverted index"]
    end
    I4 --> S4
    S4 --> R["Hits + _score"]
~~~

| Aspect | Index-Time Analyzer | Search-Time Analyzer |
|---|---|---|
| Text source | Document field value | Query string, depending on Query DSL type |
| Where declared | `analyzer` on `text` field and index settings | `search_analyzer` on field or certain query options |
| Output | Terms written into the index structure | Terms/graph used to look up in the index |
| Changing after documents exist | Usually requires a new index and reindexing to replace old tokens | Some configurations can be changed via mapping update or an appropriate synonym mechanism, subject to version checks |
| Risk | Dropping or conflating words loses stored search data | Over-expanding queries reduces precision or increases cost |

**Core condition:** The terms produced by the search analyzer must be able to match the terms already indexed. If the index analyzer strips diacritics while the search analyzer keeps them, or one side stems and the other does not, queries may fail to find data.

### When Should Index Analyzer Differ from Search Analyzer?

Common intentional cases:

- **Search-time synonyms:** updating query synonyms without reindexing the entire dataset, if the synonym/version management mechanism supports it.
- **Autocomplete:** a field may generate edge n-grams at index time while the search analyzer only analyzes normal input words, avoiding generating every prefix again at search time.
- **Normalization adjustments:** choosing appropriate normalization levels between documents and queries, while verifying term compatibility.

Do not create two different analyzers just because two properties exist in the mapping. Without a clear reason, using the same analyzer on both sides reduces the risk of losing recall.

### Changing the Index Analyzer and Reindexing

Tokens already written into Lucene do not automatically change when configuration is edited. For an existing field, changing the indexing analyzer usually requires creating a new index, configuring the new mapping/analyzer, reindexing, and switching the application alias. Some settings or search analyzers have separate update mechanisms, which must be checked against the documentation of the running version.

General procedure:

1. Build `article_index_v2` and `article_search_v2` on a test index.
2. Run `_analyze` against Vietnamese cases, abbreviations, typos, and strings with HTML.
3. Reindex data into the new-version index and sync ongoing changes.
4. Compare `match`, `match_phrase`, filters, aggregations, ranking, and latency.
5. Switch the read alias once the new index has complete data, verify access permissions, and keep a rollback plan.

## 10. Keyword Normalizers vs. Text Analyzers

A `text` field needs a tokenizer and typically produces multiple terms for full-text search. A `keyword` field uses the whole value for filtering, sorting, and aggregations. If you want a keyword to be case-insensitive, Elasticsearch provides **normalizers** for appropriate keyword fields.

Example in a separate index:

~~~http
PUT /text-normalizer-lab
{
  "settings": {
    "analysis": {
      "normalizer": {
        "lowercase_norm": {
          "type": "custom",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "code": {
        "type": "keyword",
        "normalizer": "lowercase_norm"
      },
      "description": {
        "type": "text",
        "analyzer": "standard"
      }
    }
  }
}
~~~

**A normalizer has no tokenizer** and must produce a single token for the keyword value. It can use supported character/token filters, but not all analyzer token filters are valid in a normalizer. For instance, `stop` or graph synonyms cannot be arbitrarily added to a keyword normalizer.

Differences:

| Requirement | Usually Suitable Design |
|---|---|
| Searching words in titles or descriptions | `text` + analyzer |
| Matching case-sensitive IDs or codes | `keyword` |
| Matching codes case-insensitively under standard rules | `keyword` + normalizer |
| One field needing both full-text search and sorting/aggregation | Multi-field `text` and `keyword` |
| Prefix search or typeahead suggestions | Tested autocomplete design; do not misuse full-text analyzers |

Do not enable `fielddata=true` on every text field to solve ordinary sorting/aggregation needs; that configuration can put pressure on heap memory. A `keyword` multi-field with doc values is generally better suited for exact sorting and aggregations.

## 11. Analyzers and Vietnamese: Decisions Requiring Testing

Vietnamese has tone marks, diacritics, multi-syllable compound words, and technical terms mixed with English. Whitespace splitting can produce tokens that differ from meaningful word units.

For example, the query `"cơ sở dữ liệu"` may be split into separate syllables; whether it needs to match as a single concept or be analyzed broadly depends on the product. Similarly, `"bảo mật"`, `"lập trình"`, `"Đà Nẵng"`, and product names with codes like `"AB-123"` must be verified against real data.

Questions to answer before choosing an analyzer:

- Do we need to support **unaccented queries** while preserving the ability to distinguish accented words?
- Which domain phrases should be treated as units, have synonyms, or be boosted on exact matches?
- Does the data contain many English names, Java packages/classes, URLs, product codes, or logs?
- Do we need typo tolerance, autocomplete, prefix matching, or only full-text search?
- Do filters and aggregations need the original value or a normalized form?

### Multi-Field Design to Preserve Multiple Signals

One approach is using the primary field for text signals and a subfield for a normalized version. Below is an illustrative mapping snippet for a **new** index where `article_index_v1` is defined:

~~~json
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "folded": {
            "type": "text",
            "analyzer": "article_index_v1"
          },
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      }
    }
  }
}
~~~

`article_index_v1` must be defined in `settings.analysis` of the new index; this is only a mapping snippet, not a complete standalone index creation request.

When searching, you can try:

~~~http
GET /your-index-with-multifield/_search
{
  "query": {
    "multi_match": {
      "query": "ca phe",
      "fields": ["title^3", "title.folded"]
    }
  }
}
~~~

`your-index-with-multifield` is a placeholder: only run this once you have created an index with the matching mapping. `title` preserves signals analyzed with `standard`, `title.folded` supports accent-insensitive search via the custom analyzer, and `title.raw` handles exact match and sorting. The `title^3` boost is only an experiment; evaluate quality before putting it into production.

**There is no "one-size-fits-all" Vietnamese analyzer.** Build a labeled query set, measure recall and precision, test tokenizers/plugins for your version, and verify stability when upgrading Elasticsearch.

## 12. Operational Costs and Security Considerations for Analyzers

Analyzers directly affect the number of terms in the inverted index, segment size, and the number of tokens processed at search time. When designing, monitor:

| Change | Expected Benefit | Risk / What to Measure |
|---|---|---|
| Strip HTML with character filter | Terms reflect reader-visible text | Offset/highlighting issues, unintended text alteration |
| `lowercase` | Increases case-insensitive matching | Loses distinction if case-sensitive codes exist |
| `asciifolding` | Supports unaccented variants | Merges words with different meanings, increasing false positives |
| `stop` | Removes very frequent words | Loses meaningful words in short queries; affects phrase/proximity |
| `stemmer` | Merges morphological variants | Over-stemming across meanings, especially if wrong language is chosen |
| `synonym_graph` at search time | Expands queries with abbreviations/synonyms | Many token graph paths, complex queries, lower precision |
| `edge_ngram` at index time | Prefix autocomplete | Increases term count, disk usage, and indexing time |

Measurements should cover:

1. **Quality:** Do real queries return relevant results in top-k? Are false positives introduced?
2. **Performance:** p50/p95/p99 search latency, indexing speed, bulk throughput, and CPU?
3. **Storage:** Index size, term/segment count, and merge impact?
4. **Data correctness:** Is the analyzer compatible with mappings, synonyms, index versions, and active read aliases?
5. **Security:** Source content may contain sensitive data; `_analyze` and debug logs should not log sensitive full text indiscriminately. Stripping HTML is not an authorization mechanism or a substitute for application-level malicious content sanitization.

Do not change analyzers to "cure" every slow query. A search can be slow due to Query DSL, shard count, deep pagination, heap, I/O, or cluster conditions even when the analyzer is properly configured.

## 13. Diagnostic Workflow When Search Results Are Wrong

When users report "typing without accents does not find accented articles" or "searching an abbreviation returns no documents", diagnose in order:

1. **Verify the concrete index and alias** the application is querying. The alias may still point to index v1 instead of v2 where the analyzer was changed.
2. **Read the actual mapping** using `GET /{index}/_mapping` to verify whether the field is `text` or `keyword`, along with its analyzer and search analyzer.
3. **Read the actual settings** using `GET /{index}/_settings` to verify analyzer and filter names.
4. **Call `_analyze`** on the indexed text and the query string, comparing tokens, positions, and offsets.
5. **Inspect documents in `_source`** and check whether the ingest pipeline normalizes, strips HTML, or alters encoding before indexing.
6. **Check the Query DSL**: `match`, `multi_match`, `match_phrase`, and `term` behave differently; check which fields are queried and what boosts are applied.
7. **Measure and compare relevance** with `_explain` or profiling when needed, alongside evaluating a labeled query set.
8. **Check the index lifecycle**: if mappings or analyzers changed, have old documents been reindexed; were refresh and alias switches done properly?

Useful commands:

~~~http
GET /text-analysis-lab/_mapping
GET /text-analysis-lab/_settings

GET /text-analysis-lab/_termvectors/article-101
{
  "fields": ["title"],
  "positions": true,
  "offsets": true,
  "term_statistics": true
}

GET /text-analysis-lab/_explain/article-101
{
  "query": {
    "match": {
      "title": "ES"
    }
  }
}
~~~

`_termvectors` can help inspect terms and metadata for a document depending on whether term vectors are stored or generated for the field; `_explain` explains how a query scores a specific document. These APIs have overhead; use them for targeted investigation, not on every user request.

### Common Failure Modes Table

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| Unaccented query fails to match accented text | Index/search analyzers normalize differently | `_analyze` both sides, check mapping and actual data |
| Abbreviation query returns no results | Missing synonym, wrong filter order, or query bypasses search analyzer | `_analyze` search analyzer and verify `match` query |
| `term` on a text field returns empty | Query term is unanalyzed; indexed terms are lowercased/stemmed | Try `match` on text or `term` on keyword |
| Phrase query fails | Token positions shifted by stop/synonym or tokenizer | Inspect position graph and `match_phrase` |
| Odd highlight snippets | Character filter shifted offsets or source contains HTML | Compare `start_offset`/`end_offset` and original content |
| Aggregation on `title` errors/uses high RAM | Text fields are unsuitable for direct faceting/sorting | Use `title.raw` or a dedicated keyword field |
| Results unchanged after editing analyzer | Old index not reindexed; app still points to old alias | Check settings/mapping on the actual index |
| Index size grows too rapidly | N-grams, index-time synonyms, or redundant data | Measure term count, index size, write/merge rates |

## 14. Reinforcement Lab Exercises

Perform on `text-analysis-lab` created in section 6:

1. Call `_analyze` with `"Café"`, `"Đà Nẵng"`, `"Spring-Boot"`, `"ES"`, and an HTML string; record tokens, positions, and offsets for both analyzers.
2. Temporarily change the tokenizer in a `/_analyze` request from `standard` to `whitespace` and then `keyword`. Explain why the token set changes.
3. Try adding a `stop` token filter in an inline analyzer request without changing the index mapping, to observe dropped tokens and shifted positions.
4. Run `match` for `title: "ES"`; explain the role of `synonym_graph` in the search analyzer.
5. Compare `match` on `title` with `term` on `title.raw`. Why can `<h2>...</h2>` affect exact match results?
6. Build a suite of 10–20 technical/Vietnamese queries with expected results and record at least three cases the current analyzer does not yet satisfy.
7. Design `article_index_v2` on a separate index, experiment with folding or tokenization changes, and compare ranking and latency before and after.

**Completion criteria:** Do not just observe a few hits. Learners must identify which tokens are indexed, which tokens are produced at search time, why they match or fail to match, and the implications for relevance, storage, and mapping updates.

### Cleaning Up Test Data

~~~http
DELETE /text-analysis-lab
DELETE /text-normalizer-lab
~~~

Only run this on **lab indexes you created** in a test environment after verifying the names and confirming no needed data remains. This is not a procedure for deleting production indexes.

## 15. Self-Check Questions

1. What is the order of the three stages in a custom analyzer? Can a tokenizer be replaced by two chained tokenizers?
2. How do the `html_strip` character filter and the `lowercase` token filter differ in their inputs and outputs?
3. Why does the same string `"Spring-Boot: Search API"` produce different tokens with the `standard`, `whitespace`, and `keyword` tokenizers?
4. What kinds of queries and display features rely on `position` and `offset`?
5. Why can placing `stop` before `lowercase` produce different results when stop words are declared in lowercase?
6. Why can we not assume `asciifolding` is a comprehensive solution for Vietnamese search?
7. When should `synonym_graph` be used in a search analyzer? What is the risk of overly broad synonym expansion?
8. How do a `text` field with an analyzer and a `keyword` field with a normalizer differ?
9. If you change the index-time analyzer of `title`, why do existing documents usually need to be reindexed?
10. A `term` query fails to match `"Elasticsearch"` on a field that indexed `"elasticsearch"`. What could be the cause?
11. Through which mechanisms does an analyzer affect BM25 and index size?
12. Which APIs and metrics would you check before concluding that an analyzer is the cause of slow searches?

### Scenario Exercise

A programming tutorial website has 200,000 articles containing Vietnamese text, English technology names, HTML snippets, and abbreviations such as `ES`, `JVM`, and `API`. Users often type without diacritics, and the development team wants to add autocomplete. After broadly enabling `edge_ngram` on all fields, index size grew significantly and some short queries produced poor rankings.

Write a design proposal covering: index/search analyzers for `title`, `body`, and a dedicated autocomplete multi-field; a controlled synonym strategy; how to test accented/unaccented Vietnamese; a before/after evaluation query suite; metrics for index size, merges, p95 search latency, and indexing throughput; and a procedure for testing a v2 index, reindexing, and switching the alias. Explain why generating too many tokens or folding all variants into a single field can degrade result quality.

**Lesson completion criterion:** You can independently create a custom analyzer consisting of **character filter → tokenizer → token filter**, verify it with `_analyze`, accurately explain the difference between index analyzer and search analyzer, and apply validated mappings/Query DSL on a test dataset. The effectiveness of any analyzer strategy must be evaluated against your specific Elasticsearch version, language, and business data before moving to production.
