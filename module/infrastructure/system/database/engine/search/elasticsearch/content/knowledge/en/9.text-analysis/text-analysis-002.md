# Index-Time and Search-Time Analysis in Elasticsearch

When a user enters the keyword **"laptop"**, the application wants to find products titled **"Notebook dành cho sinh viên"** as well. Conversely, for a SKU code `LT-001`, the application usually needs an exact match and does not want the keyword split or expanded. The difference lies in **how Elasticsearch analyzes text** (*text analysis*) and **when that analysis occurs**.

In Elasticsearch, text analysis primarily happens at two points: **index time** (when a document is indexed) and **search time** (when a user submits a query). An accurate, high-quality search system requires deliberately designing both processes rather than assuming the raw data and query string will be compared verbatim.

This lesson belongs to the **Text Analysis** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module scope covers indexing, full-text search, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, query optimization, security, backups, and integration with Java or Spring Data Elasticsearch. The content below focuses on **index-time and search-time analysis**, then connects it to mappings, relevance, configuration updates, and real-world applications.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the path of text from JSON to tokens in the inverted index, and from a query to the tokens used for lookup.
2. Distinguish **character filters**, **tokenizers**, **token filters**, and **analyzers**.
3. Explain the roles of `analyzer`, `search_analyzer`, and `search_quote_analyzer` in a `text` field mapping.
4. Inspect tokens, positions (*position*), and character offsets (*offset*) using `_analyze`, and inspect a document's terms using `_termvectors`.
5. Contrast `match`/`match_phrase` with `term` on `text` fields, and explain how to use `keyword`/`normalizer` for identifiers.
6. Configure **search-time** synonyms with `synonym_graph`; understand the benefits and limitations of index-time synonyms.
7. Identify issues involving Vietnamese text, diacritics, stop words, phrase queries, zero-token queries, and analysis step ordering.
8. Choose a strategy for changing analyzers, testing, and performing a controlled reindex when an index is actively serving an application.

## 2. Why Can't We Just Compare Raw Text?

Document:

```json
{
  "title": "Notebook dành cho sinh viên",
  "description": "Máy tính xách tay gọn nhẹ",
  "sku": "LT-001"
}
```

And the user's query:

```text
laptop
```

If we compare character strings verbatim, the query does not match the title. Even converting to lowercase leaves the result unchanged. The system must define appropriate analysis rules: tokenization, normalization, synonym expansion, diacritic handling, and whether to remove common words.

Not every field should be treated the same way:

| Field | Typical Data Type | Intent |
|---|---|---|
| `title` | `text` | Search by words/phrases, compute relevance |
| `description` | `text` | Search natural language content |
| `sku` | `keyword` | Match exact product code |
| `category` | `keyword` | Filter by controlled labels |
| `price_vnd` | `long` | Numeric filtering/sorting |
| `created_at` | `date` | Time-based filtering |

**Text analysis is a mechanism for searchable text fields**, not a reason to convert every piece of data into `text`. For identifiers, dates, prices, or coordinates, word splitting is usually inappropriate.

## 3. Analyzer Anatomy: Three Core Stages

A custom analyzer can consist of:

1. **Character filters:** process the input string *before* tokenization, such as replacing character patterns or stripping HTML markup when appropriately configured.
2. **Tokenizer:** splits the string into tokens, attaching position and offset information; for example, the `standard` tokenizer.
3. **Token filters:** modify, add, or remove tokens *after* splitting, such as `lowercase`, `asciifolding`, `stop`, `stemmer`, and `synonym_graph`.

```text
               INPUT
       "Notebook Cho Sinh Viên"
                  |
                  v
           Character filter
     (if present, runs in order)
                  |
                  v
             Tokenizer
     ["Notebook","Cho","Sinh","Viên"]
                  |
                  v
          Token filter: lowercase
     ["notebook","cho","sinh","viên"]
                  |
                  v
          Additional token filter
     (e.g., synonym expansion)
                  |
                  v
           OUTPUT TOKENS
```

Not every analyzer includes all three component types: character filters and token filters may be omitted; a tokenizer is the mandatory component of a custom analyzer. Elasticsearch also provides built-in analyzers such as `standard` or `whitespace`.

### 3.1. A Token Is More Than a String

In analysis output, each token can include:

- **token:** the analyzed string, such as `notebook`.
- **position:** position in the token stream; important for phrase searches.
- **start_offset / end_offset:** character positions in the input text; useful for certain highlighting mechanisms and diagnostics.
- **type:** token classification depending on the tokenizer/filter.
- **position length:** when a token graph represents a multi-token phrase, position length helps describe paths in the graph.

Two analyzers can produce the same set of **token strings** while assigning different **positions**, leading to differences when running phrase queries. Therefore, looking only at the list of words when testing an analyzer is not enough.

### 3.2. What Does the Inverted Index Receive?

For a `text` field `title`, tokens from the index analyzer are written into Lucene's search structures. Simplified model:

```text
Document 1: "Notebook dành cho sinh viên"
      |
      v
Index analyzer (standard tokenizer + lowercase)
      |
      +--> notebook --> doc 1
      +--> dành     --> doc 1
      +--> cho      --> doc 1
      +--> sinh     --> doc 1
      +--> viên     --> doc 1

Inverted index:
  term       -> postings (doc IDs and possibly positions/frequencies)
  notebook   -> [doc 1]
  sinh       -> [doc 1]
  viên       -> [doc 1]
```

At search time, the query analyzer generates tokens used to look up in the inverted index. Elasticsearch does not have to read all of `_source` to compare raw strings on every search request.

## 4. Two Analysis Moments: Index Time and Search Time

### 4.1. Index-Time Analysis

When receiving a document containing a `text` field, Elasticsearch uses the field's **index analyzer** to turn the input into tokens stored in the index.

```text
PUT /products/_doc/1
             |
             v
  title: "Notebook Cho Sinh Viên"
             |
             v
     INDEX ANALYZER
        tokenizer
       + filters
             |
             v
    notebook / cho / sinh / viên ...
             |
             v
  Lucene postings and token positions
```

This is a **write-time process**. Once terms have been indexed one way, changing the search configuration later does not automatically rewrite the stored terms into another form.

### 4.2. Search-Time Analysis

When a user sends a full-text query such as `match`, Elasticsearch uses the field's **search analyzer** (or an analyzer explicitly specified in the query where supported) to generate query tokens.

```text
GET /products/_search
 query: match title = "laptop"
             |
             v
     SEARCH ANALYZER
        tokenizer
       + filters
       + synonyms?
             |
             v
       laptop / notebook
             |
             v
     Look up inverted index
             |
             v
     Matching document set
             |
             v
   Compute _score and return hits
```

The search analyzer can differ from the index analyzer. For example, we can store the term `notebook` at index time and **expand "laptop" to "laptop or notebook" only at search time**, allowing old documents to be found with new synonyms without reindexing the entire dataset.

### 4.3. Direct Comparison

| Aspect | Index Time | Search Time |
|---|---|---|
| When it runs | When adding/updating documents and reindexing | When executing a full-text query |
| Input | Field value in the document | Text sent by the user in the query |
| Primary output | Tokens written to search structures | Query tokens/graph used to look up search structures |
| Primary setting | `analyzer` | `search_analyzer`, or query-level analyzer when supported |
| Cost | Incurred on write/reindex | Incurred per search |
| Does changing config affect old documents? | Changing indexed terms usually requires reindexing | Query analysis can change without rewriting postings, depending on configuration |
| Synonyms | Can increase indexed terms and require reindexing when rules change | Enables flexible query expansion; requires controlling scoring and graph behavior |

**Both sides must produce compatible tokens.** If the index stores `notebook` while the query only produces `laptop`, postings will not match even though the two words are close in meaning. Conversely, index and search analyzers do not have to be identical: search-time synonyms are an intentional case where they differ.

## 5. Mapping Configuration for Two Separate Analyzers

Let's build a practice index `text_analysis_demo`:

- The index analyzer only tokenizes and lowercases.
- The search analyzer does the same, then uses `synonym_graph` to expand `laptop` and `notebook`.
- The search quote analyzer keeps basic analysis for strings enclosed in double quotes inside `query_string`.
- The SKU code remains `keyword` for exact code lookup.

### 5.1. Creating the Index

```http
PUT /text_analysis_demo
{
  "settings": {
    "analysis": {
      "filter": {
        "laptop_equivalence": {
          "type": "synonym_graph",
          "synonyms": [
            "laptop, notebook"
          ]
        }
      },
      "analyzer": {
        "catalog_index": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        },
        "catalog_search": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "laptop_equivalence"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "catalog_index",
        "search_analyzer": "catalog_search",
        "search_quote_analyzer": "catalog_index",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "catalog_index",
        "search_analyzer": "catalog_search"
      },
      "sku": {
        "type": "keyword"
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

This is an example in Elasticsearch supporting `synonym_graph` and custom analyzer declarations. In this lesson, the rule has only a single-token word pair so it is easy to observe. With large synonym sets, real-world systems can use a synonym set management mechanism appropriate to their version and deployment.

**Role of the three properties:**

| Property | Usage |
|---|---|
| `analyzer` | Specifies the analyzer used **when indexing** the `text` field, and also serves as the search default if no override is configured. |
| `search_analyzer` | Overrides the analyzer used for **full-text queries** on that field. |
| `search_quote_analyzer` | Separate override for **quoted text** in queries with quote semantics, especially `query_string` with double quotes. |

`search_quote_analyzer` should not be misunderstood as "every `match_phrase` query always runs a different analyzer": each query type has its own analyzer usage and semantics. In the exercises below, we use `query_string` to clearly observe the difference.

### 5.2. Indexing Three Documents

```http
PUT /text_analysis_demo/_doc/1
{
  "title": "Notebook dành cho sinh viên",
  "description": "Máy tính xách tay nhỏ gọn",
  "sku": "LT-001",
  "category": "may-tinh",
  "price_vnd": 13900000
}

PUT /text_analysis_demo/_doc/2
{
  "title": "Laptop gaming mạnh mẽ",
  "description": "Máy tính chơi game với màn hình lớn",
  "sku": "LT-002",
  "category": "may-tinh",
  "price_vnd": 24900000
}

PUT /text_analysis_demo/_doc/3
{
  "title": "Tai nghe không dây",
  "description": "Phụ kiện âm thanh di động",
  "sku": "AUDIO-001",
  "category": "phu-kien",
  "price_vnd": 790000
}

POST /text_analysis_demo/_refresh
```

The final `_refresh` only serves to make the documents immediately visible in the lab. Elasticsearch uses a *near real-time* search model; on write-heavy systems, you should not automatically refresh after every document because of segment and searcher overhead.

## 6. Verification with the Analyze API

There is no need to guess what an analyzer did. The `_analyze` API lets you observe tokens along with details such as position and offset.

### 6.1. Inspecting the Index Analyzer

```http
POST /text_analysis_demo/_analyze
{
  "analyzer": "catalog_index",
  "text": "Notebook Cho Sinh Viên"
}
```

With the sample analyzer, the expected tokens are:

```text
notebook
cho
sinh
viên
```

This illustrative example uses the `standard` tokenizer and `lowercase` filter, so uppercase initials are converted to lowercase. Positions and offsets should be read directly from the response if used to analyze phrase queries or highlighting.

You can use `field` to request the index analyzer attached to a field:

```http
POST /text_analysis_demo/_analyze
{
  "field": "title",
  "text": "Notebook Cho Sinh Viên"
}
```

This checks the analysis configuration bound to `title` at index time. If you pass a specific analyzer directly, verify that analyzer explicitly instead of inferring from the field name.

### 6.2. Inspecting the Search Analyzer

```http
POST /text_analysis_demo/_analyze
{
  "analyzer": "catalog_search",
  "text": "laptop"
}
```

With the `"laptop, notebook"` rule, the output is expected to include paths representing both equivalent words, including `laptop` and `notebook`. They may share the same logical position; exact token ordering and `type`/`positionLength` attributes depend on the filter and version. The goal is to **observe search-time expansion**, not rely on a hard-coded output snippet.

Compare with:

```http
POST /text_analysis_demo/_analyze
{
  "analyzer": "catalog_index",
  "text": "laptop"
}
```

The index analyzer has no synonym filter, so it only produces `laptop`. To inspect `notebook`, run both analyzers against the text `"notebook"`.

### 6.3. Inspecting Indexed Terms with the Term Vectors API

```http
GET /text_analysis_demo/_termvectors/1
{
  "fields": ["title"],
  "positions": true,
  "offsets": true,
  "term_statistics": false,
  "field_statistics": false
}
```

The response can show that terms such as `notebook`, `dành`, `cho`, `sinh`, and `viên` are associated with document 1. By default, term vectors **can be computed on demand when requested** if the field does not store term vectors; this does not mean the mapping enabled storing `term_vector` on disk.

This is a useful observation: document 1 does not need the term `laptop` in the inverted index to match a `laptop` query **if query time adds a `notebook` branch**.

## 7. Hands-On: Same Query, Different Analysis

### 7.1. `match` Uses the Field's Search Analyzer

```http
GET /text_analysis_demo/_search
{
  "query": {
    "match": {
      "title": "laptop"
    }
  }
}
```

Because `title.search_analyzer = catalog_search` and includes `synonym_graph`, the `laptop` query can match:

- Document 2, because `title` contains the term `laptop`.
- Document 1, because `title` contains the term `notebook`, expanded from `laptop` by the search analyzer.

Document 3 has neither term, so it is excluded by this illustrative query.

**Do not assume fixed ordering or `_score` values:** relevance also depends on BM25, term statistics, synonym query rewriting, document count, boosts, and version. Query expansion changes the candidate set and can change ranking; it must be evaluated with a business test suite.

### 7.2. `term` Does Not Analyze Query Text Like `match`

```http
GET /text_analysis_demo/_search
{
  "query": {
    "term": {
      "title": "laptop"
    }
  }
}
```

With the sample index analyzer having stored `laptop` for document 2 and `notebook` for document 1, this `term` query matches only document 2. `term` searches for the exact input term rather than passing through the search analyzer to expand synonyms.

If you change the query to `"Laptop"` with an uppercase letter, it may fail to match because tokens in the inverted index were lowercased. This is why `term` should generally not be used to search natural-language words or sentences on a `text` field, though it is occasionally appropriate for an intentional technical term check.

### 7.3. Quoted Phrase Query with `query_string`

```http
GET /text_analysis_demo/_search
{
  "query": {
    "query_string": {
      "default_field": "title",
      "query": "\"laptop\""
    }
  }
}
```

This wraps the word `laptop` in **double quotes of the `query_string` query language**. When `search_quote_analyzer = catalog_index` is used for the quoted text portion, synonyms do not expand; the quoted `"laptop"` query is expected to match document 2 and not match document 1 via synonyms.

Compare with:

```http
GET /text_analysis_demo/_search
{
  "query": {
    "query_string": {
      "default_field": "title",
      "query": "laptop"
    }
  }
}
```

In the unquoted query, the search analyzer applies synonym rules, so it can return both documents. The example illustrates the difference between **quote semantics** and **query expansion**; it does not prove that quotes everywhere automatically disable synonyms.

**Caution:** `query_string` has its own syntax, including control characters and operators. For free-form user input, prefer `match`/`multi_match` or an application-constructed query structure rather than interpolating unsanitized user strings into a `query_string` expression.

### 7.4. `match_phrase` Uses Token Positions

```http
GET /text_analysis_demo/_search
{
  "query": {
    "match_phrase": {
      "description": "máy tính"
    }
  }
}
```

Both document 1 and document 2 descriptions contain the phrase `máy tính`. With the sample analyzer, consecutive tokens of this phrase have matching positions, so `match_phrase` can match.

`match_phrase` matches **token positions after analysis**, not a full-string character or byte comparison. When changing the tokenizer, stop filter, `synonym_graph`, or `slop` parameter, the meaning and result set of a phrase query can change. For fields requiring verbatim matching, consider `keyword` or a multi-field.

### 7.5. `operator`, `minimum_should_match`, and Zero Terms

A multi-token `match` query usually uses OR semantics by default, for example:

```http
GET /text_analysis_demo/_search
{
  "query": {
    "match": {
      "title": {
        "query": "notebook sinh viên",
        "operator": "and"
      }
    }
  }
}
```

`operator: "and"` requires the analyzed query components to match; `minimum_should_match` lets you configure a threshold on compatible query types. When a synonym graph is present, the final expression may contain multiple synonym branches, so thinking in terms of "AND every raw input word" is insufficient.

If the analyzer removes all tokens (for example, due to stop words), `match` defaults to returning no documents. Depending on business requirements, you can configure `zero_terms_query`, but **`zero_terms_query: "all"` can turn a query into match-all**, which can easily cause surprises and consume excessive resources if used carelessly.

## 8. Synonyms at Index Time vs. Search Time

Synonyms are the clearest example of why index analyzers and search analyzers differ.

### 8.1. Index-Time Synonyms

If synonyms are expanded **at index time**, a document containing `notebook` may emit both `notebook` and `laptop` into the inverted index, depending on filter configuration and synonym type.

Pros:

- Query time can be simpler for certain types of synonyms.
- May fit when rules are stable and you want to precompute some expansion during ingestion.

Cons:

- When adding or editing synonym pairs, **old terms do not automatically change**; affected data must be reindexed.
- Increases stored terms/postings and can alter scoring signals.
- Multi-word synonyms complicate positions and graphs at index time.

### 8.2. Search-Time Synonyms

If synonyms are expanded **at search time**, data is indexed with the original tokens; the query is expanded to match equivalent expressions.

Pros:

- Does not necessarily require reindexing documents when adjusting query rewriting or synonyms, provided analyzer/search synonym updates are properly configured and deployed.
- Rules can be separated for different search features or user groups.
- `synonym_graph` represents multi-token synonyms better at search time than non-graph-aware synonym filters.

Cons:

- Queries can expand into many branches, consuming resources, increasing recall, and potentially reducing precision.
- Overly broad synonyms like "phone = device" can pull in unwanted results.
- Requires testing scoring and query types: match, phrase, query_string, autocomplete.

### 8.3. Why Is `synonym_graph` Usually Placed in the Search Analyzer?

Synonyms can be multi-word phrases, such as in an e-commerce context:

```text
fast charger <=> quick charger
```

Both phrases contain multiple tokens. An analyzer must represent **valid paths across token positions** rather than treating each word as an independent item. `synonym_graph` serves this representation at search time. Do not put `synonym_graph` directly into an index analyzer and assume Lucene preserves the token graph intact so phrase queries behave the same as during analysis.

In this lesson's example, `"laptop, notebook"` consists of single words so the behavior is easy to observe. To expand to multi-word phrases, test with the Analyze API using `explain` and run real queries, especially checking phrases and relevance.

### 8.4. Updating Synonym Sets Without Breaking the Index

Synonyms can be configured inline, via file, or via the Synonym Set API depending on the Elasticsearch version and deployment. Some mechanisms allow **reloading search analyzers** or updating a synonym set so new search rules take effect without reindexing. However:

- Not all analyzers/filters are reloadable.
- How synonym filters are configured and how `updateable`/synonym sets work vary by version.
- An invalid synonym rule can prevent an analyzer or index from initializing as intended; validation, rollout, and rollback are required.
- Updating search-time synonyms does not replace reindexing if **the index analyzer generated the wrong terms** or source-text processing must change.

In production, version-control your synonym sets, maintain an evaluation query suite, and prepare a configuration rollback plan before deployment.

## 9. Vietnamese: Word Segmentation, Diacritics, and Orthography

Vietnamese is characterized by many multi-syllable words separated by spaces, such as **"điện thoại"**, **"máy tính"**, and **"công nghệ thông tin"**. A tokenizer based on spaces or general rules may treat syllables as separate tokens without fully capturing Vietnamese semantic word boundaries.

Example testing the default analyzer:

```http
POST /text_analysis_demo/_analyze
{
  "analyzer": "catalog_index",
  "text": "Điện thoại thông minh, máy tính xách tay"
}
```

In the sample analyzer, tokens usually correspond to syllables such as `điện`, `thoại`, `thông`, `minh`, `máy`, `tính`, `xách`, and `tay`. That can still serve many queries, but it can also create false positives or reduce scoring quality when users expect to search by *compound words*.

### 9.1. Do Not Assume Stripping Diacritics Is Always Good

`asciifolding` can normalize many accented characters to unaccented Latin equivalents. It is helpful when users frequently type without diacritics, but it can introduce ambiguity:

- `ma`, `má`, `mã` correspond to completely different meanings.
- Personal names, brand names, and place names may need diacritics preserved.
- Specific characters or transformation rules must be verified with `_analyze` rather than assuming enabling a filter makes all Vietnamese cases work.

One design direction is keeping a **primary accented field** for accurate ranking while adding a **multi-field** or normalized query branch for unaccented search. When doing so, evaluate precision/recall of both branches and tune boosts so the unaccented field does not overpower exact spelling matches.

### 9.2. Synonyms in a Vietnamese Context

For example, "điện thoại" and "smartphone" may be near-synonyms in certain categories, though not everywhere. A commerce application must scope synonyms by product category, context, and search intent. If a synonym applies across all fields, it can corrupt searches for SKUs, brands, or technical names.

A minimal Vietnamese test suite should include:

| Group | Example Queries | What to Observe |
|---|---|---|
| Accented / unaccented | `dien thoai`, `điện thoại` | Recall and precision |
| Compound words | `máy tính xách tay` | Token splitting and phrases |
| Uppercase / lowercase | `GALAXY`, `Galaxy` | Lowercasing and proper nouns |
| Synonyms | `laptop`, `notebook` | Reasonable expansion |
| Short words / stop words | `cho`, `của` | Are all query tokens stripped? |
| Punctuation | `USB-C`, `S24/256GB` | Splitting of technical codes and symbols |
| Typos | `laptpo` | Requires fuzzy matching or dedicated spell suggestion |

**An analyzer is not a full semantic understanding model.** If you need to retrieve documents phrased with different vocabulary but the same meaning, explore combining lexical search with semantic/vector search; the two techniques play complementary roles.

## 10. Normalizers for `keyword` vs. Analyzers for `text`

A `keyword` field keeps the value intact for matching and grouping by value. For requirements such as case normalization while still keeping **a single token**, use a **normalizer** instead of a full-text analyzer.

Example in a separate index:

```http
PUT /keyword_normalizer_demo
{
  "settings": {
    "analysis": {
      "normalizer": {
        "sku_lowercase": {
          "type": "custom",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword",
        "normalizer": "sku_lowercase"
      }
    }
  }
}

PUT /keyword_normalizer_demo/_doc/1?refresh=wait_for
{
  "sku": "LT-001"
}

GET /keyword_normalizer_demo/_search
{
  "query": {
    "term": {
      "sku": "lt-001"
    }
  }
}
```

With the lowercase normalizer, `lt-001` can match `LT-001` according to the field's normalization rule. A normalizer operates on monolithic `keyword` values and is restricted so the output remains **a single token**, whereas a `text` analyzer can produce multiple tokens.

The `title.raw` subfield in section 5 remains a `keyword` **without a normalizer**; it is used for verbatim matching or sorting. Do not expect queries on `title.raw` to automatically use `title`'s synonyms.

## 11. Stop Words, Phrase Positions, and Filter Order

Adding or removing tokens is not a harmless edit. Suppose an analyzer has a filter that removes common words, turning `"điện thoại cho sinh viên"` into a shorter token sequence.

If a stop filter removes `cho`, watch **position increments**: the remaining words may retain position gap information. This affects `match_phrase`, `slop`, and exact phrase matching. Removing stop words at index time while keeping them at search time (or vice versa) can cause phrase queries to behave confusingly.

Some guidelines:

- Use stop words tailored to **language and context**; do not take an English stop-word list as-is and apply it to all Vietnamese content.
- Configure filters in the **right order**, because earlier steps determine the input tokens for later steps. For example, lowercase synonym rules must align with a lowercase filter.
- With multi-word synonyms and stop words, inspect the resulting graph; dropping a component inside a phrase can alter how synonym rules apply.
- Maintain a test set for queries with punctuation, proper nouns, and stop-word-only queries.
- With autocomplete or edge n-grams, typically separate index and search analyzers so queries are not unnecessarily chopped into many prefixes.

Quick test example:

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": ["lowercase", "stop"],
  "text": "The laptop is on the desk"
}
```

This example uses the default stop filter, suitable for observing the mechanism—**do not use it as a Vietnamese rule**. Inspect the actual tokens and positions in the response to see which words were removed. Changing an analyzer can improve one group of queries while breaking another; only make changes based on evaluation.

## 12. How Do Analyzers Relate to Relevance Scoring?

Elasticsearch typically uses **BM25** to rank lexical search results on `text` fields. Analyzers determine the set of stored terms and the terms used during querying, thereby affecting:

1. **Recall:** Does the query find the relevant documents?
2. **Precision:** Among the retrieved documents, how many are truly accurate?
3. **Term frequency / field length:** Tokenization and adding/removing tokens can change BM25 signals.
4. **Document frequency:** Expanding synonyms or merging spelling variants can change term prevalence.
5. **Phrase proximity:** Token positions and synonym graphs affect phrase matching.

Adding broader synonyms can increase recall but also pull in less relevant documents. A search that **matches more** is not necessarily **better**. Measure ranking quality using a query suite with clear expectations, such as:

| Query | Minimum Expectation | Risk |
|---|---|---|
| `laptop` | Finds products with `laptop` or `notebook` | Overly broad synonyms pull accessories into top results |
| `LT-001` | Exact SKU | String splitting or case breaks exact match |
| `tai nghe không dây` | Prioritizes the right product category | Stop word removal or wrong phrase behavior broadens matches |
| `máy tính xách tay` | Returns genuinely relevant results | Syllable tokenization creates false positives |
| `"laptop"` in `query_string` | Applies clear quoted-text policy | Users assume quotes mean absolute exact byte matching |

When changing an analyzer, record the hit set, result ordering, relative scores, and any degraded queries. You can use `_explain`/`explain: true` to inspect a hit, but do not treat raw absolute scores as the sole metric across different indexes or configurations.

## 13. Changing an Analyzer on an Index That Already Has Data

Here a clear distinction is needed: **changing how queries are analyzed** and **changing already-indexed tokens** are not the same.

### 13.1. Changing the Index Analyzer Usually Requires a New Index and Reindexing

If an index already stored tokens using `catalog_index`, changing the `title` field's desired mapping/analyzer does not transform existing postings. For substantive index-analyzer changes, the safe procedure is usually:

1. Create a **new-version index** with the target analyzers and mappings.
2. Reindex data from the canonical source, or use `_reindex` if `_source` is complete and logic permits.
3. Verify document counts, analyzers, search results, and regression queries.
4. Sync any changes occurring during the transition.
5. Switch the application **alias** to the new index while keeping rollback capability.

### 13.2. Changing the Search Analyzer Can Be More Flexible

Some `search_analyzer` changes on an existing field can be applied via the **Update Mapping API** when the referenced analyzer already exists and mapping update rules allow it. Certain search-time synonym mechanisms support reloading/updating depending on the version.

However:

- Changing `search_analyzer` does not regenerate old indexed terms.
- Adding a new analyzer or modifying certain analyzer/filter settings can be restricted by index state and setting mutability.
- Non-reloadable filters do not automatically update just because an external file changed.
- Do not change production directly without regression tests and rollback.

**Rule of thumb:** if you want to change already-indexed terms, reindex. If you only want to change how queries are interpreted, consider flexible search-analyzer/synonym strategies, while verifying version and deployment constraints.

### 13.3. Example: Switching an Alias to Test a New Analyzer

Suppose the system currently has `catalog-v1` and alias `catalog-search`. When an analyzer change is needed, create `catalog-v2` with the new mapping, copy data, and verify before switching the alias:

```http
POST /_reindex
{
  "source": {
    "index": "catalog-v1"
  },
  "dest": {
    "index": "catalog-v2"
  }
}
```

This command **is only the document copy step**, assuming both indexes already exist and the destination index has the right mapping and analyzers. It does not automatically copy the source index's mappings/settings, coordinate active writers, or resolve events occurring during reindexing.

After testing and finalizing data, update the alias in a single request:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "catalog-v1",
        "alias": "catalog-search"
      }
    },
    {
      "add": {
        "index": "catalog-v2",
        "alias": "catalog-search"
      }
    }
  ]
}
```

In real environments, verify the existing alias, permissions, data completeness, applications referencing concrete indexes, and the rollback plan. **Do not delete `catalog-v1` immediately** if you may still need it for comparison or recovery.

## 14. Common Mistakes and How to Diagnose Them

| Symptom | Possible Cause | Check / Resolution |
|---|---|---|
| `match` fails to find synonyms | Search analyzer does not expand, or index stores different terms | Run `_analyze` on both analyzers; check mapping |
| `term` on `text` returns few results | Does not run text analysis on query input | Use `match` or a `keyword` field for exact matching |
| SKU lookup matches too broadly | Using a `text` field or synonyms for an identifier | Use `keyword`/normalizer per code policy |
| Phrase query matches incorrectly | Token positions, stop words, graph/quote analyzer | Inspect positions/`positionLength` and test `match_phrase`/`query_string` |
| Stop-word-only query returns nothing | Analyzer stripped all tokens | Check `_analyze` and `zero_terms_query` behavior |
| Updated synonyms but results unchanged | Search analyzer not reloaded, or synonyms are at index time | Check update/reload mechanism and indexed data |
| Poor unaccented Vietnamese search | No diacritic normalization policy | Test `_analyze`, multi-field/boosts with measurement |
| Vietnamese compound words split apart | General tokenizer does not recognize compound words | Evaluate Vietnamese tokenizer/analyzer and test query suite |
| Changed index analyzer but old docs differ | Old tokens remain in prior postings | Create a new index and reindex |
| Relevance drops after synonym expansion | Overly broad synonyms alter query graph/statistics | Run precision/recall evaluation and revise rules |
| Increased query latency | Many term/phrase branches, too many clauses | Profile query, keep rule count reasonable |
| Cannot update mapping analyzer in place | Constraints on existing field mappings/settings | Plan a new index and alias cutover |

### 14.1. Diagnostic Trio

```http
GET /text_analysis_demo/_mapping

POST /text_analysis_demo/_analyze
{
  "analyzer": "catalog_search",
  "text": "laptop"
}

GET /text_analysis_demo/_search
{
  "explain": true,
  "query": {
    "match": {
      "title": "laptop"
    }
  }
}
```

**Mapping** tells you which analyzer a field uses; the **Analyze API** tells you how queries and documents are split into tokens; **explain** helps show why a document matched and how it was scored. In large systems, use explain selectively because responses are verbose and add overhead; do not enable it indiscriminately on hot production paths.

## 15. Guided Practice Exercises

### Exercise 1 — Observing Both Analysis Moments

**Task:** Using `text_analysis_demo`, run `_analyze` for `catalog_index` and `catalog_search` on `"laptop"` and `"notebook"`. Record the tokens, positions, and where synonyms appear.

**Expected:** The index analyzer only lowercases and tokenizes; the search analyzer also expands the `laptop`/`notebook` equivalence.

### Exercise 2 — Comparing `match`, `term`, and Quoted `query_string`

**Task:** Search for `laptop` in `title` using all three queries, recording `_id` lists and `_score` (if present). Explain why document 1 is returned by the synonym-expanding full-text query but not by `term title=laptop`.

**Expected:** Understand how query type and analyzer select tokens; do not predict scores as constants.

### Exercise 3 — Testing Phrase Queries

**Task:** Try `match_phrase` on `description` with `máy tính`, then reverse the order to `tính máy` and experiment with different `slop` values. Use `_analyze` to inspect positions.

**Expected:** Understand that phrase queries depend on post-analysis token positions and distance constraints.

### Exercise 4 — Designing Unaccented Vietnamese Search

**Task:** Propose how to find `điện thoại` when a user types `dien thoai`, while limiting confusion with proper nouns or words of different meaning. You can use a normalized multi-field as a separate ranking branch; compare index-time and search-time normalization options.

**Expected:** Explain the impact on precision, recall, scoring, and reindexing requirements when stored terms change.

### Exercise 5 — Synonyms Evolving Over Time

**Task:** Add a new technical synonym pair to the search analyzer in a **separate test index / new version** (or via a synonym set update mechanism if supported by your environment). Check whether old documents can be found using the new term and when reindexing is still required.

**Expected:** Distinguish updating query interpretation from changing already-indexed terms.

### Exercise 6 — Building a Regression Dataset

**Task:** Create at least 20 realistic search queries divided into accented Vietnamese, unaccented Vietnamese, compound words, SKU codes, quoted queries, synonyms, and typos. For each query, record the expected top hits and results that must be excluded. Re-evaluate before and after analyzer changes.

**Expected:** Base analyzer changes on a verifiable query suite rather than a single example.

## 16. Review Questions

1. When do the index analyzer and search analyzer run, and how do their inputs and outputs differ?
2. What is the significance of the ordering of character filters, tokenizer, and token filters?
3. Why can `match` find `notebook` when the user types `laptop`, whereas `term` cannot?
4. How does a `text` field differ from a `keyword` field in analysis and matching?
5. What three needs do `analyzer`, `search_analyzer`, and `search_quote_analyzer` address?
6. Why does a quoted query not necessarily mean a full byte-string match?
7. How do token positions affect `match_phrase`?
8. Why is `synonym_graph` suitable for search-time synonyms, especially with multi-word phrases?
9. Why does changing synonyms at index time usually require reindexing existing documents?
10. Why can removing Vietnamese diacritics both increase recall and decrease precision?
11. For a query consisting only of stop words, why can `zero_terms_query: "all"` be dangerous?
12. When should you use a normalizer on `keyword` instead of an analyzer on `text`?
13. In what ways do analyzers affect BM25 and ranking?
14. Which APIs help inspect mappings, tokens, and why a hit matched?
15. Why does changing the index analyzer of a field that already has data require planning a new index, reindexing, and an alias cutover?

## 17. Key Takeaways and Next Steps

**Index time decides which terms are written into the index; search time decides which terms or token graphs a query is turned into for lookup.** They can use the same analyzer or differ intentionally, as in the case of search-time synonym expansion. Understanding analyzers means understanding token strings, positions, and the semantics of each Query DSL type.

When building search in Java or Spring Data Elasticsearch, the application typically sends `match`, `multi_match`, `match_phrase`, or filters. The mappings and analyzers in Elasticsearch determine how those queries are interpreted. From this foundation, you can explore custom Vietnamese analyzers, synonyms, autocomplete, multi-fields, relevance tuning, BM25, n-grams, semantic/vector search, reindex/alias workflows, and query quality testing. Always tie analyzer choices to **data language, query intent, and real result evaluation suites**.
