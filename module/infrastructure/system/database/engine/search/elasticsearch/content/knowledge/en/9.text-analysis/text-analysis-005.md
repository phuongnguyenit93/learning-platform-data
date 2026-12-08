# Creating Custom Analyzers and Configuring search_analyzer

## Lesson Objectives

In the **Text Analysis** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, an analyzer determines how text strings are turned into **terms** before entering the Lucene index and before most full-text queries execute. Configuring the right analyzer directly affects document recall, result relevance, index footprint, and Query DSL behavior.

After this lesson, you will be able to:

1. Describe the **character filter → tokenizer → token filters** pipeline and distinguish tokens from source text.
2. Create a **custom analyzer** via `settings.analysis` by combining built-in Elasticsearch components.
3. Assign `analyzer` to a `text` field for indexing and `search_analyzer` to that field for query analysis.
4. Explain when the index-time analyzer and search-time analyzer should match, and when there is good reason for them to differ.
5. Configure `synonym_graph` at **search time** to expand synonyms without injecting synonyms into every document at index time.
6. Verify every step with `_analyze`, `_mapping`, `_search`, and distinguish `match` from `term`.
7. Recognize common pitfalls with Vietnamese diacritics, token positions, `keyword` fields, analyzer changes, and synonym management.

This lesson uses the Elasticsearch REST API in Kibana Dev Tools. The knowledge applies directly to Java or Spring Data Elasticsearch development and forms the foundation for Query DSL, relevance scoring, aggregations, vector search, and query optimization. It does not assume a single specific version; when using tokenizer plugins or version-specific synonym features, verify documentation for your actual Elasticsearch version.

## 1. Why Not Search Directly on Raw JSON Strings?

Suppose an application indexes a document:

```json
{
  "sku": "BOOK-001",
  "title": "Học Elasticsearch Căn Bản",
  "category": "search"
}
```

Meanwhile, users search for:

- `elasticsearch`, in lowercase.
- `ES`, an abbreviation within the application's product domain.
- `hoc elasticsearch`, without diacritics.
- `Elasticsearch căn bản`, a phrase.

If we only compare strings verbatim, many queries fail even though the user is looking for the exact same content. Elasticsearch provides **text analysis** to normalize text into terms searchable via the inverted index.

For example, with an analyzer that lowercases and strips diacritics, `"Học Elasticsearch Căn Bản"` can become:

```text
Input:  Học Elasticsearch Căn Bản
Terms: hoc | elasticsearch | can | ban
```

This illustrates a specific pipeline, not a guarantee that every analyzer produces this list. The chosen tokenizer and token filters determine the actual terms.

At index time, those terms are stored in Lucene's search structures. During a `match` query, Elasticsearch also analyzes the user's string with the appropriate analyzer and searches for matching terms.

**Key takeaway:** An analyzer creates **representations for searching**; it does not alter the original string in `_source`. An application can match via `hoc` while still displaying accented `"Học"` in results.

## 2. Structure of an Analyzer

An analyzer combines steps in order:

1. **Character filters (optional):** process the character string before splitting into tokens, such as stripping HTML markup or replacing character patterns.
2. **Tokenizer (required for a standard custom analyzer):** splits the string into tokens while recording token positions and offsets.
3. **Token filters (optional):** transform, filter, or add tokens after tokenization, such as `lowercase`, `asciifolding`, stop words, stemming, or synonyms.

```mermaid
flowchart LR
    INPUT["Source string"] --> CHAR["Character filters (optional)"]
    CHAR --> TOK["Tokenizer"]
    TOK --> FIL["Token filters in configured order"]
    FIL --> TERM["Terms, positions, offsets"]
    TERM --> IDX["Lucene inverted index / search queries"]
```

| Component | Examples | Effect | Misconceptions to Avoid |
|---|---|---|---|
| Character filter | `html_strip`, `mapping` | Cleans/transforms strings before tokenization | Does not emit independent tokens |
| Tokenizer | `standard`, `whitespace`, `keyword` | Splits text into tokens by rule | The `keyword` tokenizer creates one token for the entire input |
| Token filter | `lowercase` | Converts tokens to lowercase | Not stemming or Vietnamese word segmentation |
| Token filter | `asciifolding` | Maps many accented characters to ASCII forms | Can merge words that carry different meanings |
| Token filter | `stop` | Removes configured stop words | Can alter search and phrase query results |
| Token filter | `stemmer` | Reduces words to root forms per language algorithm | Not a universal processor for all languages |
| Token filter | `synonym_graph` | Expands/replaces tokens with synonym relations, supporting multi-token phrases | Usually used at query time; constrained by filter order |

### 2.1. Why Does Token Filter Order Matter?

Example:

```text
Input:           "HỌC Elasticsearch"
standard:        ["HỌC", "Elasticsearch"]
lowercase:       ["học", "elasticsearch"]
asciifolding:    ["hoc", "elasticsearch"]
```

If you place a synonym filter after `lowercase` and `asciifolding`, synonyms in the rule list should match against the normalized token forms. Changing the order or inserting a token-dropping filter can cause synonym rules to be interpreted differently, trigger configuration errors, or yield unexpected queries.

Elasticsearch executes an analyzer as a **declared pipeline**. Two analyzers containing the same list of components in different orders do not necessarily behave the same.

### 2.2. Tokens, Terms, Positions, and Offsets

A token can include:

- `token`: analyzed string, e.g., `elasticsearch`.
- `position`: logical position of the token in the sentence, used by phrase queries.
- `start_offset` and `end_offset`: character span in the input, useful for highlighting and diagnostics.
- `type`: token type assigned by the tokenizer/filter.

These values can be inspected directly via `_analyze`. A token filter such as synonyms can produce multiple token paths at the same position or across multiple positions; in that case, results cannot be explained as a simple flat list of words.

## 3. Distinguishing `analyzer` and `search_analyzer`

In a `text` field mapping, Elasticsearch lets you define:

```json
{
  "title": {
    "type": "text",
    "analyzer": "title_index_analyzer",
    "search_analyzer": "title_search_analyzer"
  }
}
```

The two parameters govern different moments.

| Parameter | When Used | What Is Analyzed | Purpose |
|---|---|---|---|
| `analyzer` | When indexing the `text` field | Incoming document field value | Determines terms and position info written to the index |
| `search_analyzer` | When full-text queries need to analyze text | User's search string | Determines tokens/terms the query looks up |
| `search_quote_analyzer` | When a separate analyzer is needed for quoted segments in queries that handle quoted text | Strings treated as quoted segments | Refines analysis of quoted phrases in supported contexts |

`search_analyzer` does not alter the structure of already-indexed documents. It affects **how queries are interpreted**. Conversely, changing `analyzer` on a field that already holds data usually requires reindexing into an index with the updated mapping.

### 3.1. How Are Defaults Chosen?

Conceptually:

- If a field defines `search_analyzer`, Elasticsearch uses it when a query requires search-time analysis.
- If `search_analyzer` is absent, search normally uses the field's `analyzer`.
- If a field declares no explicit analyzer, it uses the effective default analyzer in the index/field context.
- Some queries allow specifying a per-query analyzer directly in the DSL; the effective analyzer follows the rules of that specific query type.

The key rule is to **verify which analyzer is actually applied**, rather than guessing from the field name or whether documents contain accents.

### 3.2. When Should You Use the Same Analyzer?

For most basic full-text search cases, using identical normalization rules at index and search time is the most predictable choice:

```text
Document: "Cà phê Việt Nam"
Index:    ca | phe | viet | nam

Query:    "ca phe"
Search:   ca | phe
→ Can match the indexed terms cleanly.
```

If indexing preserves diacritics while search strips them, normalized queries may fail to match accented indexed terms. Conversely, if indexing strips diacritics while search keeps them, accented queries may fail to match unaccented indexed terms.

### 3.3. When Should You Use Different Ones?

An application may have intentional reasons to analyze queries differently from documents:

- **Search-time-only synonyms:** a user types abbreviation `ES`, and the query expands to include `elasticsearch` without indexing multiple synonyms into every document.
- **Autocomplete with n-grams/edge n-grams:** indexing needs to store prefix tokens, while search uses a simpler analyzer so queries are not chopped into excessive prefixes.
- **Specific stop word or phrase policies:** distinguishing how user input is handled versus source content.

However, **making them differ is an intentional design decision**. Every divergence needs counter-examples and testing for both recall (finding enough) and precision (returning accurate hits).

## 4. Design Example: Index-Time Diacritic Folding, Search-Time Synonyms

Suppose a technical book catalog application has these requirements:

- Users typing either `elasticsearch` or `ES` want books about Elasticsearch.
- Users typing `ca phe` want to find titles containing `Cà phê`.
- `sku` needs exact code matching without splitting into words.
- `category` is used for exact-label filtering and aggregations.

We create **two analyzers** for the `title` field:

**Index analyzer** — `title_index_analyzer`:

- Tokenizer: `standard`.
- Token filters: `lowercase`, then `asciifolding`.
- Expected output: normalized text producing searchable terms.

**Search analyzer** — `title_search_analyzer`:

- Tokenizer: `standard`.
- Token filters: `lowercase`, `asciifolding`, then `title_synonyms` of type `synonym_graph`.
- When a user searches `ES`, the analyzer can generate both `es` and `elasticsearch` options for the query.

```mermaid
flowchart TD
    DOC["Document title: Học Elasticsearch căn bản"] --> INDEX["title_index_analyzer"]
    INDEX --> IT["hoc, elasticsearch, can, ban"]
    IT --> LUCENE["Lucene index"]
    Q["Query: ES"] --> SEARCH["title_search_analyzer"]
    SEARCH --> QT["es OR elasticsearch (synonym branches)"]
    QT --> MATCH["match query"]
    LUCENE --> MATCH
    MATCH --> HITS["Matching documents"]
```

The diagram illustrates **query semantics**. `synonym_graph` can produce a token graph; the exact JSON structure and branch ordering in `_analyze` output do not literally read `es OR elasticsearch`.

### 4.1. Why Use `synonym_graph` at Search Time?

A synonym can be a single word or a multi-word phrase, such as `"ny"` and `"new york"` in a location app. For multi-token phrases, `synonym_graph` represents synonym relationships as a token graph, helping position/phrase-aware queries work more accurately than treating tokens as a flat list.

Usually `synonym_graph` belongs in the **search analyzer**. A Lucene index does not preserve arbitrary branches of a token graph at write time the same way a search query does. Index-time and search-time synonym filters carry different trade-offs; choose a clear strategy.

In this lab, we use only a simple single-word pair `"es, elasticsearch"` to observe the mechanics without introducing multi-word phrase complexity yet.

### 4.2. Limitations of This Vietnamese Example

The `standard` tokenizer splits sentences into token units and `asciifolding` handles many diacritic normalizations, but **that does not mean it fully understands Vietnamese compound words**. For example, `"cơ sở dữ liệu"` may be split into individual syllable tokens whereas the application may want to treat it as one concept. Word segmentation, punctuation, proper nouns, domain synonyms, and typos require separate design and testing.

Removing diacritics improves unaccented search recall but can merge words with different meanings. Words differentiated only by tone marks sometimes collapse to the same ASCII form. In domains where diacritics distinguish meaning, consider multi-fields or a hybrid accented/unaccented search strategy.

## 5. Hands-On: Creating Custom Analyzers from Scratch

This lab uses **Kibana Dev Tools Console**; requests can be adapted to any HTTP client or cURL once endpoint, TLS, and credentials are configured. No extra plugins are required to run the built-in components used here.

Lab index name: `es-lab-analysis-005`. Before creating it:

```http
HEAD /es-lab-analysis-005
```

If the index already exists, pick a different practice name and replace it consistently across all requests. Do not delete indexes holding someone else's data.

### Step 1 — Create the Index and Two Analyzers

```http
PUT /es-lab-analysis-005
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "filter": {
        "title_synonyms": {
          "type": "synonym_graph",
          "synonyms": [
            "es, elasticsearch"
          ]
        }
      },
      "analyzer": {
        "title_index_analyzer": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding"
          ]
        },
        "title_search_analyzer": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding",
            "title_synonyms"
          ]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "title": {
        "type": "text",
        "analyzer": "title_index_analyzer",
        "search_analyzer": "title_search_analyzer",
        "fields": {
          "keyword": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "title_index_analyzer"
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

- `analysis.filter.title_synonyms` defines a named reusable token filter.
- `synonyms: ["es, elasticsearch"]` defines an equivalence group: searching for one expands to include the other.
- `title_index_analyzer` stores lowercased, diacritic-folded terms **without injecting synonyms into the index**.
- `title_search_analyzer` appends `synonym_graph` at the end of the pipeline to expand queries.
- `title.keyword` is for exact matching, sorting, or aggregations on the whole title when indexed; it does not use `title`'s analyzer.
- `description` uses the same normalization rules at index and search time since no separate `search_analyzer` is declared.
- `category` and `sku` use `keyword`, suited for `term` queries and exact aggregations.

If index creation fails, read the error code and message carefully, especially if a tokenizer/filter configuration is unrecognized. Do not ignore the error and proceed to ingest data; subsequent commands might hit a different index or auto-create an unexpected dynamic mapping.

### Step 2 — Read Back the Applied Configuration

```http
GET /es-lab-analysis-005/_settings
GET /es-lab-analysis-005/_mapping
```

Verify:

| Path | Expected Value |
|---|---|
| `settings.index.analysis.analyzer.title_index_analyzer` | Custom analyzer with `standard`, `lowercase`, `asciifolding` |
| `settings.index.analysis.analyzer.title_search_analyzer` | Also includes `title_synonyms` |
| `settings.index.analysis.filter.title_synonyms.type` | `synonym_graph` |
| `mappings.properties.title.type` | `text` |
| `mappings.properties.title.analyzer` | `title_index_analyzer` |
| `mappings.properties.title.search_analyzer` | `title_search_analyzer` |
| `mappings.properties.title.fields.keyword.type` | `keyword` |

The APIs may return extra default settings or Elasticsearch-generated fields. Check the relevant properties rather than doing a line-by-line JSON diff.

## 6. Testing Each Analyzer with `_analyze`

**`_analyze` is the most important tool before ingesting data in bulk.** It shows which tokens an analyzer emits, at which positions, and with which offsets. You can run it against an analyzer defined on the index or pass a tokenizer/filter configuration inline in the request.

### 6.1. Testing the Index Analyzer

```http
GET /es-lab-analysis-005/_analyze
{
  "analyzer": "title_index_analyzer",
  "text": "Học Elasticsearch Căn Bản"
}
```

With the declared analyzer, `tokens[].token` is expected to contain:

```text
hoc
elasticsearch
can
ban
```

`position`, `start_offset`, and `end_offset` are also returned. Exact offsets and token types should be read from the live response, especially when using character filters or complex analyzers.

You can also specify `field` to test the analyzer attached to a field at index time:

```http
GET /es-lab-analysis-005/_analyze
{
  "field": "title",
  "text": "Học Elasticsearch Căn Bản"
}
```

In this lab, calling by `field` shows how the field analyzes text at index time. To accurately inspect the **search-time** pipeline, specify `"analyzer": "title_search_analyzer"` as in the next example; do not assume a `field`-based request tests all search-analyzer synonym rules.

### 6.2. Testing the Search Analyzer with an Abbreviation

```http
GET /es-lab-analysis-005/_analyze
{
  "analyzer": "title_search_analyzer",
  "text": "ES"
}
```

With `"es, elasticsearch"`, the token output is expected to show both `es` and `elasticsearch` (potentially sharing the same position, with graph/position metadata depending on the token stream). Contrast this with the index analyzer:

```http
GET /es-lab-analysis-005/_analyze
{
  "analyzer": "title_index_analyzer",
  "text": "ES"
}
```

The index analyzer has no synonyms, so it only normalizes to `es`. The search analyzer expands options so queries can match documents whose original title used `Elasticsearch`.

### 6.3. Testing Unaccented Search

```http
GET /es-lab-analysis-005/_analyze
{
  "analyzer": "title_index_analyzer",
  "text": "Cà phê và dữ liệu"
}
```

In this example, expected tokens are `ca`, `phe`, `va`, `du`, and `lieu`. Simply put, `asciifolding` converts many accented characters to ASCII after the tokenizer and `lowercase` process the text.

Test next:

```http
GET /es-lab-analysis-005/_analyze
{
  "analyzer": "title_search_analyzer",
  "text": "ca phe"
}
```

The query produces `ca` and `phe`, matching the terms indexed from `Cà phê`. Actual output must be verified via `_analyze`; do not assume all Vietnamese proper nouns or syllable combinations match semantically just because `asciifolding` is enabled.

### 6.4. Testing HTML Input with a Standalone Example

If source data contains HTML markup, you can use the `html_strip` character filter. Inline test example:

```http
GET /_analyze
{
  "char_filter": ["html_strip"],
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "<p>Learn <b>Elasticsearch</b></p>"
}
```

Expected tokens include `learn` and `elasticsearch` instead of `p` and `b` tags. This is only a **demo of a different pipeline**; `es-lab-analysis-005` above does not configure `html_strip`. If production data actually contains HTML, add the character filter to the designed analyzer when creating the index and test its impact on offsets and highlighting.

## 7. Ingesting Sample Documents and Observing Search Results

### Step 1 — Ingest Four Documents with Fixed IDs

```http
POST /es-lab-analysis-005/_bulk
{"index":{"_id":"p01"}}
{"sku":"ES-001","title":"Học Elasticsearch căn bản","description":"Tìm kiếm toàn văn và Lucene","category":"search","price_vnd":250000}
{"index":{"_id":"p02"}}
{"sku":"JV-002","title":"Java và Spring Data","description":"Tích hợp ứng dụng Java","category":"application","price_vnd":310000}
{"index":{"_id":"p03"}}
{"sku":"LF-003","title":"Cà phê và dữ liệu","description":"Phân tích dữ liệu sản phẩm","category":"lifestyle","price_vnd":180000}
{"index":{"_id":"p04"}}
{"sku":"SR-004","title":"Kiến trúc tìm kiếm","description":"Mô hình tìm kiếm phân tán","category":"search","price_vnd":420000}

```

`_bulk` uses **NDJSON**: each action and document is on its own line, and the payload ends with a trailing newline. Do not convert this example into a JSON array.

**Success condition:** The Bulk response reports `errors: false` and each `items[].index` succeeded. An HTTP 200 status does not guarantee every item succeeded; inspect `items[].index.error` if failures occur.

On a brand-new index, these four IDs correspond to four logical documents. Resending an `index` action with the same ID updates the existing document. To make data searchable immediately in the lab:

```http
POST /es-lab-analysis-005/_refresh
GET /es-lab-analysis-005/_count
```

Expected `count: 4`. In high-throughput write applications, forcing refreshes after writes increases segment overhead; use it here only for reproducible lab observations.

### Step 2 — Search by Full Name

```http
GET /es-lab-analysis-005/_search
{
  "_source": ["sku", "title"],
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  }
}
```

With the sample data, **`p01`** is expected. `match` analyzes the query with `title_search_analyzer` and matches against indexed terms in `title`.

### Step 3 — Search with Abbreviation `ES`

```http
GET /es-lab-analysis-005/_search
{
  "_source": ["sku", "title"],
  "query": {
    "match": {
      "title": "ES"
    }
  }
}
```

Expected to still find **`p01`**, even though `"ES"` does not appear in `p01`'s title. Reason: the query was normalized `ES → es` and synonym-expanded to include `elasticsearch`, which is present in the index.

Do not assume any product containing substring `es` inside a longer word will match automatically. This is tokenizer-based **token** analysis, not arbitrary substring search.

### Step 4 — Search Without Diacritics

```http
GET /es-lab-analysis-005/_search
{
  "_source": ["sku", "title"],
  "query": {
    "match": {
      "title": {
        "query": "ca phe",
        "operator": "and"
      }
    }
  }
}
```

Expected: **`p03`**. `operator: "and"` requires both `ca` and `phe` terms to match according to the generated query; it confirms both syllables appear in the hit. With diacritic normalization on both sides, `Cà phê` in the title is found by `ca phe`.

**Do not confuse this with phrase matching.** With `operator: "and"`, the two terms do not need to be adjacent or in the same order. To match a phrase by position, use `match_phrase` and carefully inspect positions in the token stream.

### Step 5 — Comparing `match` and `term`

```http
GET /es-lab-analysis-005/_search
{
  "query": {
    "term": {
      "title": "ES"
    }
  }
}
```

A `term` query does not analyze `"ES"` with `title_search_analyzer` the way `match` does. The `title` index has no literal `ES` term, so on the sample data this query **does not** find `p01`.

Even:

```http
GET /es-lab-analysis-005/_search
{
  "query": {
    "term": {
      "title": "Elasticsearch"
    }
  }
}
```

is inappropriate: the term was lowercased to `elasticsearch` in the index. Using exact lowercase `elasticsearch` would match `p01`, yet it remains a term-level lookup that bypasses the query analysis pipeline.

To look up an exact product code:

```http
GET /es-lab-analysis-005/_search
{
  "query": {
    "term": {
      "sku": "ES-001"
    }
  }
}
```

`sku` is `keyword`, so `term` is appropriate and expected to find `p01`. Matching the exact title string can use `title.keyword` when indexed, though `title.keyword` does not apply synonyms or behave like full-text `match`.

### Step 6 — Phrase Search and Inspecting Token Positions

```http
GET /es-lab-analysis-005/_search
{
  "query": {
    "match_phrase": {
      "title": "Học Elasticsearch"
    }
  }
}
```

For `p01`, the query is normalized and the terms appear adjacent in `title`, so it is expected to match. Phrase queries are much more sensitive to token positions than ordinary term combinations; whenever adding stop words, stemming, multi-word synonyms, or token graphs, test `match_phrase` behavior specifically.

To inspect the indexed terms of a document:

```http
GET /es-lab-analysis-005/_termvectors/p01
{
  "fields": ["title"],
  "positions": true,
  "offsets": true,
  "term_statistics": false,
  "field_statistics": false
}
```

`_termvectors` lets you inspect a document's terms and metadata; data may come from stored term vectors or be computed on the fly depending on mapping and field capabilities. This is a lab diagnostic tool, not something to invoke on every production query.

### Step 7 — Verifying Aggregations Are Not Affected by the Text Analyzer

```http
GET /es-lab-analysis-005/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
```

With the four sample documents, expected buckets are:

| `category` | `doc_count` |
|---|---:|
| `search` | 2 |
| `application` | 1 |
| `lifestyle` | 1 |

`category` is `keyword`; the aggregation operates on indexed category values per its own mapping rather than `title_search_analyzer`. This shows that analyzers are bound **per field and query purpose**, not globally applied from `title` to the entire document.

## 8. Rules for Designing Search Analyzers in Real Systems

### 8.1. Separating Index Semantics and Query Semantics

When designing a field, explicitly answer two questions:

- **Index time:** Which terms should be stored for stable lookup? Should diacritics, case, compound words, or identifier labels be preserved?
- **Search time:** How might users enter queries? Should we expand synonyms, handle abbreviations, or strip query-specific tokens?

For the product title field in our lab, index time only lowercases and folds diacritics. Search time adds synonyms so searching `ES` finds `Elasticsearch` documents. Adding hundreds of synonyms to the index-time analyzer would alter index size and scoring and require reindexing to apply consistently.

### 8.2. Managing Synonyms as Versioned Data

Inline `synonyms` lists work for small examples. In production with thousands of synonyms, follow a disciplined workflow:

1. Scope which business domain each synonym belongs to, avoiding ambiguous abbreviations.
2. Validate rules before rollout: tokenization, filter ordering, bidirectional vs. directional rules, stop words, diacritics, and case.
3. Use a synonym management method appropriate for your Elasticsearch version and infrastructure: the Synonym Set API or synonym files on nodes if supported.
4. Test with `_analyze`, real queries, and negative ("must-not-match") cases before release.
5. Control search-analyzer updates and reloads per version documentation; do not assume editing a file makes all shards pick up new rules immediately.

Synonym sync/reload mechanisms depend on filter declarations and version. Some configurations support updateable search analyzers; others require creating a new index or specific management operations. Do not edit analyzer settings directly on an open index and assume immediate effect on all documents.

### 8.3. More Synonyms Are Not Always Better

If `ES` means Elasticsearch in a tech bookstore, `"es, elasticsearch"` makes sense for that field/product set. Elsewhere, `ES` might mean a market code, personal initials, or a common word. Over-expansion increases recall at the cost of precision: queries pull in irrelevant documents.

Consider specialized fields or context-specific analyzers combined with boosting and relevance scoring to keep quality high. Always evaluate against a query suite with expected hits.

### 8.4. When Do You Need Multiple Fields?

If users need both **diacritic-sensitive** and **diacritic-insensitive** search, one option is creating a multi-field with different analyzers rather than folding everything into a single field.

Conceptual mapping example (mapping fragment only; the analyzers must be defined in settings first):

```json
{
  "title": {
    "type": "text",
    "analyzer": "vi_sensitive_analyzer",
    "fields": {
      "folded": {
        "type": "text",
        "analyzer": "vi_folded_analyzer"
      },
      "keyword": {
        "type": "keyword"
      }
    }
  }
}
```

At search time, `multi_match` can query both `title` and `title.folded` with different boosts depending on desired ranking. This snippet illustrates the architecture—it **will not run directly** unless both analyzers are defined in `settings.analysis`.

### 8.5. Stop Words and Phrase Queries

Dropping stop words at index time removes those terms from the inverted index, creating differences when matching phrases containing stop words. Dropping them only at query time can yield empty queries or unexpected position gaps. Therefore:

- Test both single-word and phrase queries.
- Check position increments after filtering.
- Use `match_phrase` and quoted queries to detect side effects.
- Only add a stop word filter when backed by a language- and domain-specific test suite.

Never assume a single stop word list fits all Vietnamese corpora.

### 8.6. Autocomplete as an Intentional Case for Different Analyzers

Prefix-based autocomplete often uses index-time `edge_ngram` to store word prefixes, while the search analyzer simply tokenizes and normalizes the query. Running edge n-grams on both sides often splits queries into too many tokens and produces confusing matches.

When testing `edge_ngram`, check `min_gram`, `max_gram`, and settings like `index.max_ngram_diff`; too small a max prefix can prevent long queries from matching as expected. This is an advanced topic and does not replace the core full-text and synonym setup in this lab.

## 9. Changing Analyzers After an Index Already Has Data

### 9.1. Changing the Index Analyzer Affects Existing Data

Suppose an older index stored accented terms and the application wants to switch to an index analyzer with `asciifolding`. Already-indexed documents **do not automatically regenerate their terms** when you merely alter future analyzer settings.

Typically you need to:

1. Create a new index with the designed settings, mappings, and analyzers.
2. Re-ingest from the source of truth or use `_reindex` when `_source` and permissions allow.
3. Verify `_analyze`, document counts, accented/unaccented queries, and result quality.
4. Perform a controlled cutover of aliases or application traffic.
5. Handle concurrent writes occurring during migration; a single `_reindex` does not automatically capture simultaneous updates.

```mermaid
flowchart LR
    OLD["Index v1: old analyzer"] --> NEW["Create index v2: new analyzer"]
    NEW --> RE["Reindex data"]
    RE --> TEST["Compare tokens, queries, relevance"]
    TEST --> CUT["Switch alias / application"]
```

Elasticsearch has no simple mapping update to swap out any existing field's index analyzer in place and rewrite stored index data automatically. In particular, `_reindex` does not copy settings or mappings; you must create the destination first.

### 9.2. Does Changing Only `search_analyzer` Require Reindexing?

In principle, changing **query analysis** does not require rewriting indexed terms, provided the new analyzer produces query tokens compatible with existing terms. Elasticsearch allows updating a field's `search_analyzer` via Update Mapping under supported conditions; the referenced analyzer must exist and be valid.

However, do not confuse that with freely editing any analyzer component on a live index. Creating or altering analyzer definitions or synonym filters is subject to index settings constraints and version rules. Search-time changes can also noticeably alter search results, so regression testing is always required.

### 9.3. When Should Relevance Be Re-evaluated?

Adding synonyms can broaden the result set, change which terms participate in scoring, and shift `_score`/rankings. With multi-term synonyms, phrase/graph queries can increase query cost. Higher recall does not automatically mean better search quality.

Prepare an evaluation suite covering:

- Queries that **must match**, e.g. `ES` → Elasticsearch book, `ca phe` → Cà phê book.
- Queries that **must not match** due to misleading synonyms.
- Phrase queries with punctuation, capitalization, and compound words.
- Latency, hit count, and ranking stats across representative cases.

## 10. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `match` misses a document even though the text is visible in `_source` | Index/search analyzers emit incompatible terms, or wrong field/path | `_mapping`, `_analyze` on both sides, `_termvectors`, and `_source` |
| Unaccented query fails to match accented text | Only one side folds diacritics, or tokenizer behaves unexpectedly | Run `_analyze` on both indexed value and query |
| `ES` does not expand to `Elasticsearch` | `search_analyzer` not applied to field, synonym misnormalized, or query bypasses analysis | Inspect mapping, test search analyzer with `_analyze`, use `match` |
| `term` query ignores synonyms | `term` does not analyze queries like `match` | Use `match` for full-text; `term` for `keyword` |
| Sorting/aggregation on `text` `title` errors or consumes excessive heap | `text` fields lack regular doc values | Use `title.keyword` or a dedicated `keyword` field |
| Creating analyzer fails with unknown token filter | Misspelled filter name, missing plugin, or invalid settings | Read create-index error, inspect analysis settings and installed plugins |
| Multi-word synonym fails in phrase queries | Token graph/positions or filter ordering mismatch | Use `synonym_graph` at search time, test `_analyze` and `match_phrase` |
| Query becomes empty after stopword filtering | All query tokens were removed | Check `_analyze`, stopword config, and `zero_terms_query` behavior |
| Diacritic folding returns wrong documents | Words with different meanings folded to the same form | Add an accented field, adjust boosts, measure precision |
| Changed analyzer settings, yet old documents still hold old terms | Old data was not reindexed | Create a new index and reindex/backfill properly |
| Synonym set updated, yet results stay stale | Rules not applied/reloaded properly | Check declaration, reload mechanism, and version-specific analyzer behavior |
| Search latency rises after adding synonyms | Too many query branches and terms evaluated | Limit synonyms, profile queries, benchmark |
| Vietnamese "compound word" search lacks precision | Standard tokenizer splits tokens without linguistic segmentation | Evaluate specialized tokenizer/plugin/language analyzer, improve dictionary and tests |

### Recommended Diagnostic Sequence

```mermaid
flowchart TD
    A["Wrong or missing query results"] --> B["GET /index/_mapping"]
    B --> C["Check if field is text or keyword"]
    C --> D["GET /index/_analyze with index analyzer"]
    D --> E["GET /index/_analyze with search analyzer"]
    E --> F{"Do terms/tokens overlap as expected?"}
    F -->|No| G["Check tokenizer, filter order, synonyms, diacritics"]
    F -->|Yes| H["Check Query DSL, refresh, data, and scoring"]
    G --> I["Fix design and test on lab index"]
    H --> I
```

When data or queries behave unexpectedly, **capturing the actual token stream** is usually far more productive than randomly tweaking queries. Even when tokens overlap, a document can still fail to match if the query requires all terms, phrase positions, or additional filters.

## 11. Self-Check Questions

1. What stages make up a custom analyzer? How do character filters differ from token filters?
2. With `standard → lowercase → asciifolding`, what terms are expected from `"Học Elasticsearch"`?
3. Why must the index-time `analyzer` and search-time `search_analyzer` be compatible?
4. In the lab, why can a `match` query for `"ES"` find `p01` even though `title` does not contain the literal string "ES"?
5. Why is a `term` query on `title` with `"ES"` not equivalent to `match`?
6. In the lab, to find exact SKU `ES-001`, which field and query type should you use?
7. If `category` requires `terms` aggregations, should `category` use `title_search_analyzer`?
8. Why is `synonym_graph` placed at the end of the search analyzer pipeline in the example?
9. If indexing preserves diacritics while search strips them, what problem arises? What is the trade-off of enabling folding on both sides?
10. Do `match` with `operator: "and"` and `match_phrase` mean the same thing?
11. If you change an index-time analyzer after ingesting one million documents, what must you do to make existing data's terms consistent?
12. Does changing a field's `search_analyzer` necessarily require reindexing all documents? Why?
13. When adding the synonym `es, elasticsearch`, is relevance quality guaranteed to improve?
14. What two different diagnostic aspects do `_analyze` and `_termvectors` reveal?
15. Why is an analyzer built with `standard` and `asciifolding` not a complete solution for Vietnamese search?

**Guided Answers:**

1. Character filters (optional), tokenizer, token filters; character filters process the raw string before tokenization, while token filters process tokens afterward.
2. `hoc` and `elasticsearch`.
3. Because queries must emit terms compatible with indexed terms; normalization mismatches easily drop valid results.
4. The search analyzer has synonym expansion from `es` to `elasticsearch`.
5. `term` does not run query analysis like `match`; it matches the provided term literally.
6. Use `term` on `sku: keyword`.
7. No; use `keyword`, which is suited for exact matching and aggregations.
8. So synonyms match tokens that have already been lowercased and folded, while running at query time.
9. Unaccented queries can miss accented indexed terms; folding both sides boosts recall but can hurt precision.
10. No; `and` only requires all terms to be present, whereas `match_phrase` also checks positions and order.
11. Create a new index with the right analyzer, reindex/re-ingest, and test thoroughly.
12. Not necessarily; a search-time analyzer changes query interpretation without rewriting indexed terms. Ensure the analyzer is valid and queries remain compatible.
13. No; synonyms can introduce false matches, shift rankings, and add query cost.
14. `_analyze` shows how strings are turned into tokens; `_termvectors` shows the terms of a specific document/field when stored or reconstructed by the API.
15. Because basic tokenization and diacritic folding do not fully capture Vietnamese compound words or semantics.

## 12. Key Takeaways

A **custom analyzer** lets you control how Elasticsearch splits and normalizes text into terms. On a `text` field, `analyzer` governs indexing while `search_analyzer` governs queries that perform analysis. Use identical pipelines when straightforward term matching suffices; use a distinct search pipeline only with a clear goal such as search-time synonym expansion, while measuring the impact on accuracy and relevance.

Before loading large datasets into Elasticsearch, verify **mapping → settings.analysis → `_analyze` on both sides → small sample ingest → `match` / `match_phrase` / `term` → expected results**. When integrating Java or Spring Data Elasticsearch, client APIs still rely on the cluster's mappings and analyzers; Java-side logic never replaces validating the actual token stream. These principles also underpin deeper topics in Query DSL, BM25, aggregations, performance tuning, security, shard operations, and hybrid vector search.
