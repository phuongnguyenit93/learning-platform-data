# Checking Analyzer Compatibility Before Changes and Reindexing in Elasticsearch

## 1. Objectives and Context

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch is used to index documents, perform full-text search, tune relevance scoring, run aggregations, integrate vector search, and operate a distributed system. The **analyzer** is one of the most consequential decisions in search design: it determines which character sequences become terms in the inverted index and how query strings are analyzed before searching.

This lesson belongs to the **Text Analysis** chapter and addresses **"Checking analyzer compatibility before changes and reindexing"**. A seemingly minor change such as adding `asciifolding`, swapping tokenizers, stripping stop words, or expanding synonyms can increase matched results while also introducing wrong hits, shifting rankings, breaking phrase searches, or breaking compatibility between old and new indexes.

After this lesson, you will be able to:

1. Distinguish **index-time analyzers**, **search-time analyzers**, `search_quote_analyzer`, and `normalizer`.
2. Evaluate compatibility across **terms, positions, offsets, graph tokens**, Query DSL, and business requirements.
3. Use `_analyze`, `_termvectors`, `_mapping`, and `_settings` to inspect how data is actually being processed.
4. Build test suites covering accented/unaccented Vietnamese, phrases, synonyms, abbreviations, typos, and must-not-match cases.
5. Recognize when **reindexing** is required because indexing changed, and when search-time adjustments suffice.
6. Provision a new versioned index, backfill, catch up on changes, verify quality, and perform a controlled read/write alias cutover.
7. Assess impacts on Java/Spring Data Elasticsearch, latency, cost, consistency, and rollback procedures.

> **Core principle:** An analyzer is part of the **search data contract**. Changing an analyzer does more than change configuration: it can alter indexed representations, the definition of a "match", and the ranking users see.

## 2. What Does an Analyzer Do to a Text String?

A custom analyzer usually consists of three component groups executed in sequence:

```mermaid
flowchart LR
    IN["Input string"] --> CF["Char filters"]
    CF --> TK["Tokenizer"]
    TK --> TF["Token filters"]
    TF --> OUT["Tokens: term, position, offsets"]
    OUT --> IDX["Inverted index or query"]
```

- **Character filter (`char_filter`)** transforms characters before tokenization, such as stripping HTML markup or applying character mappings.
- **Tokenizer** splits the character stream into tokens, such as `standard` or `whitespace`; each analyzer has one primary tokenizer.
- **Token filter** transforms, adds, or removes tokens: `lowercase`, `asciifolding`, stop words, stemming, synonyms, `synonym_graph`, and more.

Example string:

```text
"Điện thoại Bluetooth chống ồn"
```

A pipeline using `standard`, `lowercase`, and `asciifolding` can produce lowercased, diacritic-folded terms. However, **never guess exact tokens from an analyzer's name**: behavior with Vietnamese letters, `đ`, punctuation, emoji, compound words, and Lucene internals depends on configuration and version. Always check with `_analyze`.

### 2.1. Index Time and Search Time

| Component | Timing | Role |
|---|---|---|
| `analyzer` on a `text` field | At index time | Generates terms and positions stored in search structures |
| `search_analyzer` | When analyzing full-text queries | Analyzes user text before comparing against indexed terms |
| `search_quote_analyzer` | In supported phrase/quoted query contexts | Can preserve key terms for phrase queries by design |
| Per-query `analyzer` | When executing a query supporting that parameter | Tests an alternate query analysis outside the field default |
| `normalizer` on a `keyword` field | Normalizes keyword values in applicable operations | Differs from analyzers because it must not emit multiple tokens like text |

If the index-time analyzer stores `"điện"` and the query-time analyzer emits `"dien"`, those two strings **do not automatically match as the same term**. Conversely, applying compatible normalization rules at both index and query time improves matching.

**Common misconception:** The search-time analyzer **does not re-read `_source` and re-analyze all documents**. It processes the query string; terms already stored in the inverted index remain unchanged until documents are reindexed.

### 2.2. `text` and `keyword` Need Different Strategies

`text` suits full-text queries like `match`, `multi_match`, and `match_phrase`. `keyword` suits identifiers, statuses, categories, exact filters, and most aggregations. Example:

```json
{
  "title": {
    "type": "text",
    "analyzer": "vi_literal",
    "fields": {
      "raw": { "type": "keyword" }
    }
  }
}
```

`title` can be split into multiple tokens; `title.raw` retains the entire string as a single keyword value (absent a normalizer or length limit). Adding `asciifolding` to the `text` field **does not normalize** `title.raw`. If you need accent-insensitive filtering on keywords, configure an appropriate `normalizer` or additional field and plan to reindex existing data.

## 3. What Does "Analyzer Compatibility" Mean?

Never define compatibility merely by two analyzers sharing a name or tokenizer. Inspect at least three layers:

1. **Token compatibility:** Do indexed data and queries produce terms capable of matching as intended?
2. **Query DSL compatibility:** Do phrases, word distance (`slop`), prefixes, autocomplete, synonyms, and `and`/`or` operators behave accurately?
3. **Product compatibility:** Do result quality, latency, explainability, security, and stability meet SLOs?

Checklist table:

| Change | Potential Impact | Mandatory Tests |
|---|---|---|
| Adding `lowercase` | Unifies case differences | Proper nouns, case-sensitive codes, lowercase queries |
| Adding `asciifolding` | Boosts unaccented recall, may conflate distinct words | `"ca"` vs `"cá"`, `"ma"` vs `"má"`, proper nouns, domain terms |
| Replacing `standard` with a Vietnamese word segmenter | Changes terms and token positions, affecting full-text/phrases | Compound words, diacritics, rare words, phrases, relevance |
| Adding/removing stop words | Changes term counts and positions; impacts queries and phrases | Short queries, phrases, negations, special titles |
| Adding synonyms or `synonym_graph` | Expands phrasings; can boost recall at the cost of context | Multi-word synonyms, phrases, product names/units |
| Stemming | Collapses morphological variants | Homographs, proper nouns, domain terms, false positives |
| Changing `char_filter` | Alters string before tokenizer | HTML, Unicode chars, URLs, hyphens, offsets |
| Changing `keyword` `normalizer` | Alters values for exact match/filtering | `terms` queries, sorting, aggregations, business uniqueness |

### 3.1. Matching Terms Do Not Guarantee Identical Phrases

Tokens typically carry attributes:

- `token`: term text.
- `position`: relative position in the token stream; crucial for phrase/proximity queries.
- `start_offset` and `end_offset`: character span in source text; relevant to highlighting and diagnostics.
- `type` or other metadata: depends on tokenizer/filters and API explain mode.

An analyzer that drops stop words can retain the same term set while altering position gaps; multi-word synonyms can build a **token graph**. If you compare only sets of token strings, you can miss regressions in `match_phrase` or proximity queries.

### 3.2. Analyzers Can Alter Relevance Scoring

Elasticsearch typically uses BM25 for many text search scenarios. Analyzers affect:

- The number and distribution of terms per field.
- Document frequency and scoring statistics.
- Post-analysis field length and indexed token counts.
- The set of matching documents, shifting ranking signals.

Thus after reindexing, `_score` can change even when the raw text in `_source` is identical. **Never use raw `_score` differences across two indexes as your sole metric.** Compare top-k ordering, alignment with search intent, and formal relevance metrics.

## 4. When Does an Analyzer Change Require Reindexing?

### 4.1. Index-Time Analyzer Changes Almost Always Require Reindexing

Suppose the current index uses:

```text
standard tokenizer → lowercase
```

And the new design wants:

```text
standard tokenizer → lowercase → asciifolding
```

Existing documents were analyzed by the first pipeline. **Changing query config does not convert old indexed terms into folded terms.** If all documents need the new indexed representation, you must **reindex the data**: typically by creating a new versioned index with the new mapping and running `_reindex` or re-ingesting from the source.

Elasticsearch **does not allow arbitrarily changing the `analyzer` of an already-indexed `text` field** and expecting the old index to update itself. Mapping/analysis settings have immutable constraints because the inverted index already exists.

### 4.2. Changing `search_analyzer` Does Not Necessarily Require Reindexing, But May Not Suffice

If you only need to change **query analysis**, evaluate updating the field's `search_analyzer` and version-supported configuration options, or passing `analyzer` on supported full-text queries.

Condition: **the new query terms must be compatible with already-indexed terms**. For example, adding a search-time synonym expanding `"máy tính xách tay"` to `"laptop"` works at search time if those target terms already exist in the index. Still test phrases and multi-word synonyms with the right analyzer.

Conversely, if the field stores **accented** tokens, changing only the search analyzer to emit **unaccented** tokens will not match the old accented terms. In that case, reindex or add a re-analyzed subfield.

### 4.3. Changing Analyzers via Close/Open Index?

Certain analysis definitions can be **added** to a closed index and reopened depending on your Elasticsearch version's rules. However, this **does not rewrite tokens on already-indexed documents** and does not mean you can safely swap out an existing field's index-time analyzer in place.

In production, the easier-to-test and safer-to-rollback choice when changing index-time analysis is usually:

- Create a new index with the desired **mappings, analyzers, and shard count**.
- Validate using prepared documents and Query DSL suites.
- Backfill data, sync ongoing updates, and switch the alias once acceptance criteria pass.

Closing a live serving index interrupts search; do not treat close/open as a default migration strategy.

### 4.4. Adding a New Multi-Field

Suppose you add `title.folded` to support unaccented search alongside existing `title`:

```json
{
  "title": {
    "type": "text",
    "fields": {
      "folded": {
        "type": "text",
        "analyzer": "vi_folded"
      }
    }
  }
}
```

Even where adding a field is permitted, **old documents do not automatically receive tokens in the new multi-field**. You must reindex or update/re-ingest existing documents (e.g., via `_update_by_query` if appropriate). Adding a multi-field on a populated production index without backfilling causes queries on the new field to find only newly written documents—a subtle production bug.

Keep the various change types clear:

| Change | Requires Processing Existing Data? | Notes |
|---|---|---|
| Changing index-time analyzer on existing field | **Yes** | Usually create a new index and reindex |
| Changing only search-time analyzer | Not necessarily | Must check term compatibility, Query DSL, and version support |
| Adding a field/multi-field using a new analyzer | **Yes, for old docs to match the new field** | Reindex or update documents |
| Changing normalizer on a populated keyword field | **Yes, if old values need re-normalization** | Usually use a new index |
| Changing search-time synonym list | Not necessarily | Depends on synonym source and version reload/update support |
| Changing index-time tokenizer/stopword/synonym | **Yes** | Alters stored terms and positions |
| Changing only query boosts or operators | No | Still validate relevance and latency |

## 5. Establishing a Baseline Before Making Changes

The baseline reveals **what is actually running in production** before evaluating a new design. Do not trust an analyzer name like `"vi_standard"` alone—names do not guarantee what definition is active in the cluster.

### 5.1. Capturing Current Mappings and Settings

Example index `vi-documents-v1`:

```http
GET /vi-documents-v1/_mapping
```

```http
GET /vi-documents-v1/_settings?include_defaults=true
```

Record and verify:

- `analysis.analyzer.*`: declared tokenizers, character filters, and token filters.
- `analysis.filter.*` and `analysis.char_filter.*`: custom components.
- Field mappings for `title`, `body`, multi-fields, `analyzer`, `search_analyzer`, and `search_quote_analyzer`.
- `index.number_of_shards`, `number_of_replicas`, `refresh_interval`, and allocation settings.
- Index templates that may match new indexes; **simulate templates** and inspect the created index because templates never mutate existing indexes retroactively.

Example simulating templates for a future index name:

```http
POST /_index_template/_simulate_index/vi-documents-v2
```

If a template or plugin used in v1 is absent in v2, index creation can fail or analysis output can change. Record both **Elasticsearch version and analyzer plugins** whenever non-built-in components are used.

### 5.2. Preparing a Gold-Set Query and Document Suite

Build a gold-set table with:

| Query | Expected Documents | Must-Not-Match Documents | Behavior Tested |
|---|---|---|---|
| `dien thoai` | "Điện thoại thông minh" | Unrelated documents | Unaccented query |
| `điện thoại` | "Điện thoại thông minh" | Off-topic documents | Accented query |
| `"máy tính xách tay"` | Docs with that exact phrase | Docs with words scattered apart | `match_phrase`, positions |
| `laptop` | Laptop / máy tính xách tay docs per synonym policy | Unrelated documents | Synonyms, ranking |
| `ca` | Docs for "ca khúc" | "cá cảnh" depending on product rules | False positives from folding |
| `c++` | Docs about C++ | Docs only about C or other symbols | Special symbols |
| `java spring` | Spring for Java docs | JavaScript-only docs | Tokenization, relevance |
| Long query with stop words | Relevant docs matching the phrase | Docs matching only loose words | Stop words and phrases |

The gold set must be signed off by domain and product owners. Never assume "unaccented queries must always find every accented document" if your data includes words differentiated solely by diacritics with distinct meanings: balance recall and precision explicitly.

### 5.3. Result and Performance Baselines

Before changing anything, record:

1. Document counts and sample `_id`/`_source` records, schema version, and data source.
2. Key queries, top-10/top-20 hits, hit counts, result ordering, and score distributions.
3. **Zero-result rate**, accuracy, false positives, and `Precision@k`, `Recall@k`, `MRR`, or `nDCG@k` where labels exist.
4. P50/P95/P99 search latency, indexing throughput, index size, CPU, heap, and merges/refreshes.
5. Shard failures and timeouts; `HTTP 200` is invalid if `timed_out:true` or `_shards.failed>0`.

When comparing v1 and v2, keep **the same dataset**, identical non-analyzer field mappings, equivalent shard/replica counts, and consistent test load. Changing too many variables at once obscures what came from the analyzer.

## 6. Using `_analyze` to Check Token Compatibility

The `_analyze` API is the first tool to reach for on any analyzer change. It reveals tokens at each stage depending on parameters and version.

### 6.1. Testing a Built-In Analyzer

```http
POST /_analyze
{
  "analyzer": "standard",
  "text": [
    "Điện thoại thông minh",
    "dien thoai thong minh"
  ]
}
```

The response typically returns a `tokens` array with `token`, `start_offset`, `end_offset`, `type`, and `position`. Do not read `tokens.length` and assume every token is a meaningful word; multi-syllable Vietnamese words can split differently from linguistic expectations.

### 6.2. Testing a Custom Pipeline Without Writing Data

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": [
    "lowercase",
    "asciifolding"
  ],
  "text": "Điện thoại Bluetooth chống ồn"
}
```

This is useful for evaluating built-in components. However, a real analyzer may include **character filters, synonyms, stop words, or tokenizer plugins**; when comparing accurately against an existing index, call `_analyze` in **the index context** referencing its defined analyzer or field.

### 6.3. Analyzing by Field on an Index

```http
POST /vi-documents-v1/_analyze
{
  "field": "title",
  "text": "Điện thoại thông minh"
}
```

When `field` is given, Elasticsearch uses the field's configured analysis setup per API behavior. To inspect deeper processing steps, try `"explain": true` where supported and check `detail`/token attributes.

**Important:** `_analyze` inspects how **current input** is analyzed; it does not prove old documents were indexed with that same pipeline if the index or ingest pipeline ever changed. Verify against live indexed data and queries.

### 6.4. Inspecting Actually Indexed Terms

`_termvectors` reveals term, frequency, position, or offset data depending on field configuration and API behavior. Example:

```http
GET /vi-documents-v1/_termvectors/doc-001
{
  "fields": ["title"],
  "positions": true,
  "offsets": true,
  "term_statistics": true
}
```

The response can return terms under `term_vectors.title.terms` along with metadata. If term vectors are not pre-stored by the mapping, Elasticsearch may compute certain data from `_source` under specific conditions; understand the behavior and cost for your version.

Use `_termvectors` to investigate individual documents/fields, while basing overall search quality evaluations on **real search queries**, not token inspection alone.

## 7. Lab: Comparing Old and New Analyzers on the Same Data

Lab objective: v1 uses `standard + lowercase`, and v2 uses `standard + lowercase + asciifolding`. We test searching accented document titles using unaccented queries while observing the risk of overly broad matches.

> The following requests create and modify real indexes. Run them in a **practice cluster** with dedicated lab names, avoiding production indexes. Setting `number_of_replicas=0` keeps a single-data-node learning cluster from turning `yellow`; production environments must size replicas per SLOs.

### 7.1. Create v1 with the Old Analyzer

```http
PUT /vi-documents-v1
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "vi_literal": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        },
        "vi_folded": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "doc_id": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "vi_literal",
        "search_analyzer": "vi_literal",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "body": {
        "type": "text",
        "analyzer": "vi_literal"
      },
      "language": { "type": "keyword" },
      "updated_at": { "type": "date" }
    }
  },
  "aliases": {
    "vi-docs-read": {},
    "vi-docs-write": { "is_write_index": true }
  }
}
```

In v1, **two analyzers are defined**, yet `title` and `body` actually index using `vi_literal`. Pre-defining `vi_folded` lets us test query-time overrides—which **does not mean** existing documents have folded tokens in the inverted index.

### 7.2. Index Sample Documents

```http
PUT /vi-docs-write/_doc/doc-001?refresh=wait_for
{
  "doc_id": "doc-001",
  "title": "Điện thoại thông minh",
  "body": "Hướng dẫn chọn điện thoại mới",
  "language": "vi",
  "updated_at": "2026-11-29T09:00:00Z"
}
```

```http
PUT /vi-docs-write/_doc/doc-002?refresh=wait_for
{
  "doc_id": "doc-002",
  "title": "Ca khúc thiếu nhi",
  "body": "Tài liệu về ca hát",
  "language": "vi",
  "updated_at": "2026-11-29T09:05:00Z"
}
```

```http
PUT /vi-docs-write/_doc/doc-003?refresh=wait_for
{
  "doc_id": "doc-003",
  "title": "Cá cảnh nước ngọt",
  "body": "Hướng dẫn chăm sóc cá cảnh",
  "language": "vi",
  "updated_at": "2026-11-29T09:10:00Z"
}
```

Three documents are not enough for an overall quality benchmark; they illustrate accented vs. unaccented queries and a concrete false-positive risk.

### 7.3. Inspect Tokens on v1

```http
POST /vi-documents-v1/_analyze
{
  "analyzer": "vi_literal",
  "text": "Điện thoại thông minh"
}
```

```http
POST /vi-documents-v1/_analyze
{
  "analyzer": "vi_folded",
  "text": "Điện thoại thông minh"
}
```

```http
POST /vi-documents-v1/_analyze
{
  "analyzer": "vi_literal",
  "text": "dien thoai thong minh"
}
```

Record the live term/position tables for each run. Under this setup, v1 stores accented terms from `title`, while the unaccented query generates terms with a different representation. Do not guess from analyzer names: inspect actual outputs, especially for `đ` and composed/decomposed Unicode characters.

### 7.4. Accented and Unaccented Queries on v1

Accented query:

```http
GET /vi-documents-v1/_search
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

Unaccented query:

```http
GET /vi-documents-v1/_search
{
  "query": {
    "match": {
      "title": {
        "query": "dien thoai",
        "operator": "and"
      }
    }
  }
}
```

Under v1's configuration, the unaccented query **misses `doc-001`** because the indexed terms differ. Confirm by checking live tokens and results rather than assuming it as an invariant across every version/tokenizer.

Try overriding the analyzer **at query time only**:

```http
GET /vi-documents-v1/_search
{
  "query": {
    "match": {
      "title": {
        "query": "dien thoai",
        "analyzer": "vi_folded",
        "operator": "and"
      }
    }
  }
}
```

Because `title` was indexed only with `vi_literal`, re-analyzing the query into folded terms **does not make folded terms appear in the index**. This is hands-on proof of the limits of search-time overrides.

### 7.5. Create v2 with the Updated Analyzer

```http
PUT /vi-documents-v2
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "vi_literal": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        },
        "vi_folded": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "doc_id": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "vi_folded",
        "search_analyzer": "vi_folded",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "body": {
        "type": "text",
        "analyzer": "vi_folded"
      },
      "language": { "type": "keyword" },
      "updated_at": { "type": "date" }
    }
  }
}
```

To isolate the analyzer's impact, v2 preserves the shard count, other field schemas, and `title.raw`. In production, replica or capacity adjustments might happen concurrently, though isolating variables makes measuring analyzer impact far clearer.

### 7.6. Compare Tokens in v2 Before Reindexing

```http
POST /vi-documents-v2/_analyze
{
  "field": "title",
  "text": [
    "Điện thoại thông minh",
    "dien thoai thong minh",
    "Cá cảnh nước ngọt",
    "Ca khúc thiếu nhi"
  ]
}
```

This is a **compatibility preflight**: if terms from "Điện thoại" and "dien thoai" converge to a shared representation, unaccented recall improves. Yet if "Cá" and "Ca" also collapse to equivalent terms, the risk of pulling in unrelated documents rises too.

**For Vietnamese:** `standard` + `lowercase` + `asciifolding` is only a simple normalization experiment. It **does not solve** multi-syllable compound segmentation, domain synonyms, typos, or semantics. If your product needs a Vietnamese tokenizer or custom dictionaries, inspect the analyzer plugin/software, version compatibility, and live search quality.

### 7.7. Reindex from v1 to v2

```http
POST /_reindex
{
  "source": {
    "index": "vi-documents-v1"
  },
  "dest": {
    "index": "vi-documents-v2"
  }
}
```

When writing documents into the **destination**, Elasticsearch uses v2's mappings and analyzers to generate new terms. This is the core reason to reindex: identical `_source` produces a different inverted index.

Key reminders:

- `_reindex` **does not copy settings or mappings** from the source; we created v2 ahead of time.
- `_reindex` copies available source documents, **not ongoing** creates, updates, or deletes occurring afterward.
- Ensure enough disk space for both v1 and v2, segment merge overhead, replicas, recovery, and cluster load.
- For indexes with custom routing, parent-child joins, or complex aliases, verify **routing, `_id`, and document relationships** in the destination; do not assume destination routing derives automatically from `tenant_id`.
- If `_source` is disabled or lacks enough data to rebuild documents, re-ingest from the source of truth.

For large datasets without blocking the client, run asynchronously:

```http
POST /_reindex?wait_for_completion=false
{
  "source": {
    "index": "vi-documents-v1"
  },
  "dest": {
    "index": "vi-documents-v2"
  }
}
```

The response returns task info; poll the task using its ID:

```http
GET /_tasks/<task-id>
```

`<task-id>` is a **placeholder** from the live response—replace it with the actual ID. When running asynchronously, do not switch aliases simply because the start request returned success; wait for task completion, check `failures`, and verify actual document counts.

### 7.8. Refresh and Evaluate v2 Results

After reindexing finishes in the lab:

```http
POST /vi-documents-v2/_refresh
```

Test the unaccented query:

```http
GET /vi-documents-v2/_search
{
  "query": {
    "match": {
      "title": {
        "query": "dien thoai",
        "operator": "and"
      }
    }
  }
}
```

And the accented query:

```http
GET /vi-documents-v2/_search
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

Check for false positives caused by diacritic loss:

```http
GET /vi-documents-v2/_search
{
  "query": {
    "match": {
      "title": "ca"
    }
  }
}
```

Inspect `doc-002` and `doc-003`. Under a diacritic-folded setup, words differing only by tone marks become hard to tell apart. This is why an analyzer upgrade can never be judged solely by higher hit counts.

## 8. Reading Results: What Must Be Compared Between v1 and v2?

### 8.1. Differences in Search Responses

For every query in the gold set, record:

| Field | How to Use in Comparison |
|---|---|
| `hits.total.value` and `relation` | Shows hit count gain/drop; `gte` is not an exact total |
| `hits.hits[]._id` | Compares the returned document set |
| Top-k ordering | Evaluates ranking alignment with business expectations |
| `_score` | Clue for scoring investigation; do not compare raw scores across indexes/queries |
| `highlight` | Verifies snippet offsets when the UI displays highlights |
| `timed_out` and `_shards.failed` | Exclude incomplete results from quality evaluations |
| `took` and end-to-end latency | Separates Elasticsearch processing time from client/network delay |
| Aggregations (if present) | Checks whether changed document matches skew facets or stats |

A `match` query returning more hits is not automatically better. If false positives surge, users struggle to find relevant results in the top 10.

### 8.2. Measuring Relevance Against Expected Labels

Appropriate metrics:

- **Precision@k:** fraction of top-k results judged relevant.
- **Recall@k:** fraction of known relevant documents captured in top-k.
- **MRR@k:** rank position of the first relevant result.
- **nDCG@k:** checks whether ordering prioritizes more relevant documents when graded labels exist.
- **Zero-result rate:** fraction of queries returning zero hits; separate genuinely absent content from analyzer-induced misses.
- **Per-group false-positive rate:** e.g., unaccented queries vs. diacritic-sensitive Vietnamese proper nouns.

If gold labels do not exist yet, start with domain-curated queries and incrementally annotate them; never treat raw hit counts as the main relevance metric.

### 8.3. Phrases, Autocomplete, and Synonyms

Do not test only `match`. Regression suites should include:

```http
GET /vi-documents-v2/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "điện thoại thông minh",
        "slop": 0
      }
    }
  }
}
```

Also test boosted `multi_match` across title/body, phrase queries with stop words, dedicated autocomplete fields, single- and multi-word synonyms, and queries with punctuation.

If using `edge_ngram` for autocomplete, **separate index-time and query-time analyzers**. Running the same n-gram analyzer on queries generates unwanted terms. For multi-word synonyms, `synonym_graph` generally belongs at search time in supported designs, while checking graph/position behavior and filter limits upon rollout.

### 8.4. Inspecting Query Explanations

`_explain` shows how a specific document was scored for a query:

```http
GET /vi-documents-v2/_explain/doc-001
{
  "query": {
    "match": {
      "title": "dien thoai"
    }
  }
}
```

You can also use `profile` in search to investigate expensive query phases:

```http
GET /vi-documents-v2/_search
{
  "profile": true,
  "query": {
    "match": {
      "title": "dien thoai"
    }
  }
}
```

Profiling is suited for technical debugging, **not end-to-end latency benchmarking**; profiling adds overhead and skews timing. Enable it only in controlled environments or isolated queries.

## 9. Technical Checklist Before Production Reindexing

### 9.1. Data and Schema Readiness

- Captured current `_mapping`, `_settings`, templates, and analyzer definitions from the active index.
- Created destination index beforehand with full mappings, right tokenizers/filters, normalizers, and plugins.
- Verified whether `_source` suffices for `_reindex` or whether re-ingestion from PostgreSQL/object storage is required.
- Sized shards, replicas, refresh intervals, and disk headroom for both indexes coexisting.
- Identified which fields change index-time analyzers, which change only search analyzers, and which stay `keyword`.
- Verified custom routing, join/nested fields, `_id`, and upsert/delete semantics to prevent unexpected document corruption.
- Tested critical queries, filters, aggregations, missing fields, and mapping conflicts.

### 9.2. Operational Readiness

- Valid snapshot/restore readiness and verified access to the authoritative data source.
- Throttling/batching plan for `_reindex` if the cluster is serving live traffic.
- Dashboards tracking reindex rate, parse/mapping errors, CPU, heap, merges, disk watermarks, and production search latency.
- Baseline metrics and acceptance thresholds for precision, recall, nDCG, zero-result rate, and P95/P99 latency.
- Plan for **new creates, updates, and deletes** arriving while copying historical data.
- Abort criteria if validation fails and post-cutover verification checks.
- Practical rollback plan if writes have already started hitting v2.

### 9.3. Quality Criteria Before Cutover

Never switch an alias merely because `_reindex` returned HTTP `200`. Verify at least:

1. The reindex task completed with zero unhandled `failures`.
2. Source/destination document counts reconcile, with any intentional filtering/deletions accounted for.
3. Random and high-risk spot checks of `_id`, `_source`, routing, and recently updated documents pass.
4. Gold-set queries show no regressions beyond acceptable thresholds.
5. Searches and aggregations show no abnormal shard failures or timeouts.
6. Resources and latency meet SLOs over a representative soak window.
7. Change-capture sync has caught up to the latest application **checkpoint/watermark**.

**Warning:** `_count(v1) == _count(v2)` is only a sanity check—**it does not prove identical document IDs or contents**. Missing document A and extra document B yield the same total count.

## 10. Switching Read/Write Aliases with Changing Data

### 10.1. Why Are Aliases Useful?

Java/Spring Boot applications should target logical names, for example:

```text
vi-docs-read  -> vi-documents-v1
vi-docs-write -> vi-documents-v1
```

Once v2 is populated and validated, aliases can point to v2 without changing endpoints across application code.

However, **switching aliases only updates request routing metadata**; it does not synchronize documents between v1 and v2.

### 10.2. Data Flow During Transition

```mermaid
flowchart LR
    APP["Java/Spring Boot"] --> DB[("RDBMS / source of truth")]
    DB --> EVT["Outbox / CDC"]
    EVT --> IDX["Indexer + analyzer-compatible document"]
    IDX --> V1[("vi-documents-v1")]
    IDX -. "Controlled catch-up / dual-index" .-> V2[("vi-documents-v2")]
    APP --> RA["Read alias"]
    RA --> V1
    RA -. "Cutover" .-> V2
```

Scenarios that must be solved:

- **New creates during reindex:** does v2 receive those documents?
- **Updates during reindex:** can v2 accidentally overwrite newer changes with stale copies?
- **Deletes during reindex:** might v2 reindex a document just deleted from the source?
- **Out-of-order events:** how are sequence/version numbers and idempotent handling enforced?
- **In-flight alias writes during cutover:** requests already in flight may complete on v1; how are those deltas captured?
- **Post-cutover rollback:** how are writes made to v2 replayed back to v1?

This is a data synchronization problem—**it cannot be solved by a single `_aliases` request alone**.

### 10.3. Switching Aliases After Resolving Write Races

Once v1 uses `vi-docs-read` and `vi-docs-write` as in the lab and v2 is fully verified, switch both atomically:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "vi-documents-v1",
        "alias": "vi-docs-read"
      }
    },
    {
      "add": {
        "index": "vi-documents-v2",
        "alias": "vi-docs-read"
      }
    },
    {
      "remove": {
        "index": "vi-documents-v1",
        "alias": "vi-docs-write"
      }
    },
    {
      "add": {
        "index": "vi-documents-v2",
        "alias": "vi-docs-write",
        "is_write_index": true
      }
    }
  ]
}
```

The alias actions in this request apply as an atomic metadata update. **They do not provide transactions spanning RDBMS, event queues, v1/v2 indexes, or in-flight requests.** Use an explicit cutover and checkpoint mechanism, monitor trailing traffic, and verify consistency afterward.

Read back state:

```http
GET /_alias/vi-docs-read
GET /_alias/vi-docs-write
GET /vi-documents-v2/_settings
GET /vi-documents-v2/_mapping
```

If a read alias temporarily points to both v1 and v2 during testing, **queries can return documents from both indexes**, causing duplicate counts or skewed rankings. Even with identical `_id` across two indexes, they count as two distinct hits from two indexes. Only do this if the application intentionally handles deduplication for evaluation.

### 10.4. Practical Rollback Strategy

Rollback is not just flipping the alias back to v1. Once v2 receives new writes, v1 can fall behind. A rollback plan requires:

1. Clear criteria for halting rollout or rolling back.
2. Event logs, snapshots, or checkpoints to replay post-cutover changes.
3. A method to sync or rebuild v1 before pointing aliases back.
4. Confirmation that v1's analyzer still meets minimum requirements during rollback.
5. Retaining v1 long enough to verify v2 stability, balanced against retention and cost.

Never delete v1 immediately after v2 serves a few successful requests.

## 11. Analyzer Compatibility in Java and Spring Data Elasticsearch

Java/Spring Boot applications typically define search models via Spring Data Elasticsearch or use the **Elasticsearch Java API Client**. Analyzers reside in **index mappings and settings**, while query construction and serialization in app code must remain aligned.

### 11.1. Separating Schema Provisioning from Query Logic

Common mistakes:

- App code creates indexes with stale mappings on every deploy while Elasticsearch hosts a newer index with a different analyzer.
- Repositories hardcode physical index names like `vi-documents-v1` in annotations/configs, making alias cutovers ineffective.
- Mixing up `match` and `term`; `term` on a `text` field does not analyze text like `match`.
- DTOs keep `title` while dropping required fields or routing metadata, breaking reindex/catch-up.
- Using `_score` for strict business/legal decisions without evaluating relevance or error margins.
- Editing analyzer config in Java code **without creating a new index** or running the corresponding data migration.

A clean architecture:

```mermaid
flowchart TD
    API["REST Controller"] --> SRV["Search Service"]
    SRV --> Q["Query builder (match, phrase, filters)"]
    Q --> G["Elasticsearch Gateway / Java Client"]
    G --> ALIAS["Read alias"]
    ALIAS --> V2["Versioned index + analyzer"]
    SRC["Data source"] --> IDX["Indexer / CDC worker"]
    IDX --> WRITE["Write alias"]
    WRITE --> V2
```

Applications should manage alias names and schema versions via deployment config, with startup/health checks alerting on mapping incompatibilities rather than silently assuming existing indexes are valid.

### 11.2. Sample Code to Inspect Analyzers with Java HttpClient

Simple example using **Java 17 `HttpClient`** and Jackson `ObjectMapper` to extract term lists. This illustrates HTTP-layer inspection in a learning setup; production apps can use the official Elasticsearch client matching their cluster version.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

public class AnalyzerInspection {
    private static final ObjectMapper JSON = new ObjectMapper();

    public static void main(String[] args) throws Exception {
        String baseUrl = System.getenv("ES_BASE_URL");
        String apiKey = System.getenv("ES_API_KEY");

        if (baseUrl == null || apiKey == null) {
            throw new IllegalStateException("Missing Elasticsearch settings");
        }

        List<String> before = tokens(
            baseUrl, apiKey, "vi-documents-v1", "title",
            "Điện thoại thông minh"
        );
        List<String> after = tokens(
            baseUrl, apiKey, "vi-documents-v2", "title",
            "Điện thoại thông minh"
        );

        System.out.println("v1 terms: " + before);
        System.out.println("v2 terms: " + after);
    }

    private static List<String> tokens(
        String baseUrl, String apiKey, String index, String field,
        String sample
    ) throws Exception {
        String body = JSON.writeValueAsString(
            java.util.Map.of("field", field, "text", sample)
        );

        // baseUrl e.g. https://your-es-host:9200 ; no trailing slash
        URI uri = URI.create(baseUrl + "/" + index + "/_analyze");

        HttpRequest request = HttpRequest.newBuilder(uri)
            .header("Authorization", "ApiKey " + apiKey)
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(body))
            .build();

        HttpResponse<String> response = HttpClient.newHttpClient().send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IllegalStateException(
                "Analyze failed with HTTP " + response.statusCode()
            );
        }

        JsonNode json = JSON.readTree(response.body());
        List<String> result = new ArrayList<>();
        for (JsonNode token : json.path("tokens")) {
            result.add(token.path("token").asText());
        }
        return result;
    }
}
```

**Example limitations:** it compares only **term text**, ignoring positions, offsets, token graphs, relevance, phrases, and missed queries. Production code needs timeouts, TLS trust stores, concurrency bounds, proper HTTP/transport error handling, and must avoid logging API keys or sensitive text. Endpoints and credentials must come from trusted configuration.

### 11.3. What to Do When an Analyzer Must Change Before a Full Reindex Is Possible?

You can evaluate interim measures **once verified**:

- Use query-time synonyms or a query-time analyzer if the target terms already exist in the index.
- Add a new field/multi-field, then **backfill old documents** via appropriate updates/reindexing.
- Create a new index for new content and temporarily run cross-version search with deduplication and score-difference handling.
- Route data streams by version and converge the alias onto one stable target once migration completes.

Never leave a temporary dual-analyzer split across two indexes as a permanent default: score merging, ranking, aggregations, and user experience become inconsistent.

## 12. Common Mistakes When Changing Analyzers

| Mistake | Consequence | Resolution |
|---|---|---|
| Renaming an analyzer and assuming old data updated | Inverted index retains old terms | Reindex whenever index-time analysis changes |
| Changing only `search_analyzer` from accented to unaccented | New terms do not exist in old index | Verify tokens on both sides; design aligned analyzers |
| Enabling `asciifolding` without testing homographs | Higher false positives, lower precision | Include `ca`/`cá` and domain terms in gold set |
| Altering stop words without testing phrases | Broken `match_phrase` and token gaps | Check positions, `match_phrase`, and synonym graphs |
| Adding a multi-field without backfilling | Old documents have no indexed terms in the new field | Reindex or update existing documents |
| Declaring success based only on `_analyze` | Right tokens, yet live queries/ranking fail | Run query regression, gold labels, and P95/P99 checks |
| Switching alias before reindex completes | Missing hits and incomplete data | Monitor task status, failures, counts, and spot-check IDs |
| Checking only `_count` between v1 and v2 | Missing docs and extra docs can cancel out | Compare IDs, `_source`, updates/deletes, and queries |
| Ignoring writes arriving during backfill | v2 misses writes or overwrites newer versions | Use CDC/outbox, checkpoints, and version/idempotency |
| Pointing read alias to both v1 and v2 carelessly | Duplicate hits, incomparable scores | Isolate test environments and aliases |
| Installing an analyzer plugin on one node only | Shards/indexes behave inconsistently or fail to open | Ensure identical plugins and versions on all nodes |
| Forgetting to update Java/repository configuration | Code still hits v1 or wrong fields | Route via aliases; add mapping/query integration tests |
| Deleting v1 immediately after alias cutover | No safe rollback path | Retain old index through verification window with snapshots |
| Ignoring `timed_out` or shard failures in benchmarks | Mistaking incomplete searches for low analyzer recall | Inspect full responses; re-measure valid runs only |
| Logging raw queries and PII documents | Sensitive data leakage during debugging | Mask/redact sensitive data and restrict log access |

## 13. Practice Exercises

### Exercise 1 — Explaining Analyzer Compatibility

Index v1 uses `standard + lowercase`; users search `dien thoai` for `"Điện thoại thông minh"`.

1. Use `_analyze` to inspect terms from `title` on v1 and from the query.
2. Explain why a `match` query fails to find the document.
3. Try `analyzer: vi_folded` at query time only. What remains unchanged in index v1?
4. Propose index v2 to solve the problem and note false-positive risks.

### Exercise 2 — Designing a Vietnamese Regression Test Suite

Create at least 20 queries covering: accented/unaccented, compound words, tone-ambiguous words when folded, tech names, strings with symbols, single-word synonyms, multi-word synonyms, phrases, and stop-word queries.

Specify **documents required in top-k**, documents **that must not match**, how Precision@10 is calculated, and the rollback threshold if quality drops.

### Exercise 3 — Inspecting Tokens and Positions

Run `_analyze` on:

```text
"Học lập trình Java với Spring Boot"
"Máy tính xách tay siêu nhẹ"
"Điện thoại và phụ kiện"
```

Compare a lowercase-only analyzer against one with hypothetical stop words or synonyms. Record terms, positions, and expected impact on `match_phrase`. If using multi-word synonyms, explain why inspecting the token graph is necessary.

### Exercise 4 — Reindexing While the Source Receives Writes

Suppose v1 holds 1 million documents and `_reindex` takes several hours while creates, updates, and deletes occur concurrently. Design:

1. How to create v2 and backfill without overloading the cluster.
2. A mechanism to catch up on late and out-of-order events.
3. Verification criteria confirming v2 has complete data.
4. How to switch read/write aliases.
5. A rollback plan if missing documents are discovered after cutover.

### Exercise 5 — Adding a New Field

An index already has a `text` field `title`; the team wants to add `title.folded` for unaccented search without changing `title`.

- Show the appropriate mapping addition.
- Explain why old documents cannot yet be found via `title.folded`.
- Describe two backfill approaches and how to choose between them based on volume and load.
- Propose a `multi_match` query with sensible boosts for `title` and `title.folded`.

### Exercise 6 — Interpreting Post-Rollout Metrics

After changing an analyzer, the zero-result rate drops from 18% to 9%, while Precision@10 on proper-noun queries drops from 0.90 to 0.65 and P95 search latency rises 25%.

Evaluate pros and cons, identify query groups to investigate, specify token/phrase checks, and state rollout abort criteria. Explain why a drop in zero-result rate **is not enough** to prove the new analyzer is better.

### Exercise 7 — Java/Spring Boot Integration

Design a `SearchGateway` querying via `vi-docs-read` and an `Indexer` writing via `vi-docs-write`. Explain how to manage:

- Schema/mapping versions and analyzer names.
- DTOs and serializers.
- Timeouts, retries, and shard-failure monitoring.
- Testing Search API results before and after alias cutover.
- Sensitive-data logging controls and access permissions.

### Exercise 8 — Hybrid Retrieval After an Analyzer Change

A system combines **BM25 full-text search** with **vector kNN** to retrieve guide articles. When changing the Vietnamese analyzer:

1. Why can the full-text branch change results even though embeddings did not change?
2. How can fused/reranked results shift?
3. Do embeddings need to be regenerated if only the text analyzer changed? What condition would change that answer?
4. Design a benchmark comparing retrieval quality, latency, and cost before and after reindexing.

## 14. Summary

A safe analyzer change should follow this workflow:

```mermaid
flowchart TD
    A["Capture mapping/settings and baseline"] --> B["Design new analyzer"]
    B --> C["Compare _analyze: terms, positions, offsets"]
    C --> D["Gold set: match, phrase, relevance, false positives"]
    D --> E{"Meets criteria?"}
    E -->|No| B
    E -->|Yes| F["Create versioned index"]
    F --> G["Reindex + catch up creates/updates/deletes"]
    G --> H["Verify IDs/source, quality, P95/P99"]
    H --> I{"Data complete and SLOs met?"}
    I -->|No| G
    I -->|Yes| J["Controlled alias cutover"]
    J --> K["Monitor, keep rollback path ready"]
```

- **Analyzer compatibility** must be verified at both **token** and **query result** levels.
- **A new search analyzer cannot fix terms indexed by an old analyzer**.
- **Reindexing** is the standard way to apply a new index-time analyzer to existing data; the destination needs its mappings and settings defined upfront.
- **Alias migration** swaps logical names used by applications, while concurrent writes during backfill must be managed explicitly.
- **Vietnamese Elasticsearch** setups require carefully weighing unaccented recall against false positives, word segmentation quality, phrases, and synonyms.
- **Java/Spring Data Elasticsearch** applications must keep aliases, analyzers, and query contracts aligned with the index version.

Whenever proposing an analyzer change, answer three questions before deploying: **How will stored and queried terms change? By what metric do user results improve? How will all data migrate to the new index and roll back safely if a regression appears?**
