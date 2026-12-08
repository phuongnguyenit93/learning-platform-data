# Designing Diacritic-Sensitive, Diacritic-Insensitive, and Original-Text-Preserving Search in Elasticsearch

A customer types **“ca phe sua da”**, while the product name stored in the data is **“Cà phê sữa đá Đà Lạt”**. If the system only performs literal character matching, relevant results may be missed. Conversely, if all diacritics are stripped upon ingestion, the system loses the exact spelling entered by the seller, and words with different meanings such as **“ma”**, **“má”**, and **“mã”** become indistinguishable.

The solution is not choosing one extreme over the other. With Elasticsearch, you can **preserve the original text for display** while building **multiple representations for search**: one analysis branch that preserves diacritics, one branch normalized without diacritics, and, if needed, a `keyword` field for exact full-value matching. Query DSL then combines these branches with appropriate weights.

This lesson belongs to the **Search Language** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module scope covers indexing, full-text search, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard management, query optimization, security, backups, and Java or Spring Data Elasticsearch integration. The focus of this lesson is **designing Vietnamese search that supports both accented and unaccented queries while preserving original text**, from mappings, analyzers, and queries to testing and deployment.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why stripping diacritics improves **recall** but can reduce **precision**, especially with proper nouns and polysemous words.
2. Distinguish **display data in `_source`**, **tokens in the inverted index**, and **values used for sorting/aggregations**.
3. Design multi-fields `title`, `title.folded`, and `title.raw` to preserve diacritics, search without diacritics, and match exact values.
4. Configure `lowercase` and `asciifolding` in the right order at index time and search time; verify behavior with `_analyze`.
5. Write Query DSL combining diacritic-preserving and folded branches, configuring weights, filters, and phrase query logic.
6. Understand the limitations of diacritic normalization with respect to Vietnamese word segmentation, Unicode, `đ/Đ`, proper nouns, SKUs, and synonyms.
7. Display original text, verify result highlighting, and avoid accidentally overwriting user-supplied data with normalized text.
8. Plan analyzer updates, reindexing, and safe alias cutovers; build a test suite to evaluate search quality.

## 2. Formulating the Problem Before Choosing an Analyzer

A Vietnamese search feature typically encounters diverse inputs:

| Original data | User input | Expectation | Risk |
|---|---|---|---|
| `Cà phê sữa đá` | `ca phe sua da` | Still found | Stripping diacritics increases the number of matching documents |
| `Điện thoại Samsung` | `dien thoai samsung` | Still found | A general tokenizer may split only by syllable |
| `Đèn bàn học` | `den ban hoc` | Findable after proper folding | Must verify how `đ/Đ` is handled |
| `Mã giảm giá` | `ma giam gia` | Findable | `ma` has other meanings without diacritics |
| `Cá kho tộ` | `ca kho` | Findable | Can collide with other `ca` phrases |
| `LT-001` | `LT-001` | Exact **code** match | Text analysis may split on hyphens |
| Person or place names | Unaccented version | Depends on business requirements | Different names may collide after normalization |

Two key metrics:

- **Recall:** out of all truly relevant results, how many does the system find?
- **Precision:** out of all results returned by the system, how many are truly relevant?

Adding a diacritic-folded branch helps unaccented queries find accented content, but folded words cannot be treated as **semantically synonymous**. The system should prioritize results closely matching the user's spelling while providing a fallback path across accented/unaccented data.

### 2.1. Three Requirements to Solve Independently

1. **Findability:** the query `ca phe` must match `Cà phê`.
2. **Ranking quality:** accented queries should have the opportunity to prioritize exact-diacritic documents; unaccented queries can match accented documents without arbitrarily discarding other signals.
3. **Original preservation:** results still display `Cà phê sữa đá Đà Lạt`, without turning the name into `ca phe sua da da lat`.

Display policies and search policies must be designed **separately**, rather than stripping diacritics on input and storing only an unaccented copy.

## 3. Data Model: One Original Text, Multiple Indexing Paths

An Elasticsearch document can store:

```json
{
  "product_id": "p-001",
  "title": "Cà phê sữa đá Đà Lạt",
  "description": "Cà phê rang xay, thơm đậm vị",
  "sku": "CF-001",
  "category": "do-uong",
  "price_vnd": 79000
}
```

Elasticsearch stores the original JSON in `_source` under standard configuration, while indexing fields according to the mapping. With a **multi-field**, the same `title` value can be analyzed by multiple analyzers **without requiring the data producer to duplicate folded versions in the JSON payload**.

```text
                 JSON _source
          title = "Cà phê sữa đá Đà Lạt"
                       |
           +-----------+------------+
           |           |            |
           v           v            v
      title (text)  title.folded   title.raw
     accents kept    unaccented     keyword
           |           |            |
           v           v            v
      "cà", "phê"   "ca", "phe"   full string
      "sữa", "đá"   "sua", "da"   (unsplit)
           |           |            |
           +-----------+------------+
                       |
                    Query DSL
                       |
                       v
           _source.title for display
            "Cà phê sữa đá Đà Lạt"
```

| Representation | Purpose | Preserves diacritics when indexed? | API usage |
|---|---|---|---|
| `title` | Word/phrase search with original spelling signal | Yes | `match`, `match_phrase` |
| `title.folded` | Search when either query or document lacks diacritics | No (in folded tokens) | `match`, `multi_match` |
| `title.raw` | Exact full-string match or sorting when appropriate | Yes | `term`, `sort` |
| `_source.title` | Display the exact user-provided data | Yes | `_source`, response rendering |

**Multi-fields do not duplicate `_source.title`**, though they still consume storage for inverted indices/doc values and analysis CPU at write time. The benefits must justify the overhead.

## 4. Understanding `lowercase` and `asciifolding` Correctly

For a `text` field, an analyzer typically consists of **character filters → tokenizer → token filters**. In this lesson, we use the `standard` tokenizer and two token filters:

- `lowercase`: converts uppercase to lowercase, e.g., `Cà` → `cà`.
- `asciifolding`: converts many accented Latin characters to near-ASCII forms, e.g., `cà` → `ca`, `phê` → `phe`, `sữa` → `sua`.

Conceptual flow:

```text
String:     "Cà phê sữa đá"
  |
  | tokenizer: standard
  v
Tokens:      "Cà"  "phê"  "sữa"  "đá"
  |
  | lowercase
  v
Tokens:      "cà"  "phê"  "sữa"  "đá"
  |
  | asciifolding
  v
Tokens:      "ca"  "phe"  "sua"  "da"
```

### 4.1. This Is Not Semantic Translation

`asciifolding` only normalizes characters according to the filter's rules; it does not understand that “xe máy” and “motorbike” are synonyms. Nor does it automatically fix typos such as `laptpo` → `laptop`, segment Vietnamese compound words semantically, or guarantee that every Unicode character worldwide maps to a sensible ASCII equivalent.

Special characters like **`đ/Đ`**, Unicode combining marks, and normalization variants must be verified with `_analyze` on your target Elasticsearch version. Specialized requirements may call for character filters, Vietnamese word segmentation, or appropriate ICU/plugin features instead of assuming a single filter solves everything.

### 4.2. Why Not Put Folding on the Only Field?

If only a single `title` field is indexed with a diacritic-folding analyzer, two distinct original words can collapse into the same token sequence. The search engine loses a signal to prioritize exact-spelling matches. `_source` may still retain diacritics, but the **search index** no longer has an accented branch to distinguish them.

Using both `title` and `title.folded` allows you to:

- Keep the diacritic signal in lexical matching/scoring.
- Expand recall for users typing without diacritics.
- Tune weights between both goals without rewriting the application's source data.

## 5. Creating a Practice Index with Multi-fields

Commands in this section use **Kibana Dev Tools / Elasticsearch Console** syntax on a test cluster with index-creation privileges. Use a dedicated demo name `vi_search_demo`; if it already exists, do not overwrite someone else's data.

### 5.1. Complete Mapping

```http
PUT /vi_search_demo
{
  "settings": {
    "analysis": {
      "filter": {
        "vi_ascii_fold": {
          "type": "asciifolding",
          "preserve_original": false
        }
      },
      "analyzer": {
        "vi_preserve": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        },
        "vi_fold": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "vi_ascii_fold"]
        }
      },
      "normalizer": {
        "vi_lower_keyword": {
          "type": "custom",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "vi_preserve",
        "search_analyzer": "vi_preserve",
        "fields": {
          "folded": {
            "type": "text",
            "analyzer": "vi_fold",
            "search_analyzer": "vi_fold"
          },
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          },
          "sort": {
            "type": "keyword",
            "normalizer": "vi_lower_keyword",
            "ignore_above": 256
          }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "vi_preserve",
        "fields": {
          "folded": {
            "type": "text",
            "analyzer": "vi_fold"
          }
        }
      },
      "sku": { "type": "keyword" },
      "category": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "created_at": { "type": "date" }
    }
  }
}
```

Explanation:

| Setting | Effect |
|---|---|
| `vi_preserve` | Tokenizes and lowercases, **without stripping diacritics** |
| `vi_fold` | Tokenizes, lowercases, then applies ASCII folding |
| `title.search_analyzer` | Analyzes queries for the diacritic-preserving branch |
| `title.folded.search_analyzer` | Analyzes queries for the folded branch |
| `title.raw` | Indexes as `keyword` without a normalizer |
| `title.sort` | Lowercased `keyword` for sorting/specific needs; **still preserves diacritics** |
| `sku` | Product code for exact matching, without a folding analyzer |
| `dynamic: "strict"` | Rejects unmapped fields; prevents accidental mapping creation |

This design uses built-in filters to clearly illustrate the mechanics. Elasticsearch does not ship a single analyzer that “understands all Vietnamese compound words”; true linguistic segmentation requires evaluating tools suited to your deployment, desired quality, and cost.

### 5.2. Indexing Sample Documents

```http
PUT /vi_search_demo/_doc/p-001
{
  "product_id": "p-001",
  "title": "Cà phê sữa đá Đà Lạt",
  "description": "Cà phê rang xay, thơm đậm vị",
  "sku": "CF-001",
  "category": "do-uong",
  "brand": "Lam Dong",
  "price_vnd": 79000,
  "created_at": "2026-11-29T08:00:00Z"
}

PUT /vi_search_demo/_doc/p-002
{
  "product_id": "p-002",
  "title": "Ca phe sua da hòa tan",
  "description": "Đồ uống pha nhanh dùng tại nhà",
  "sku": "CF-002",
  "category": "do-uong",
  "brand": "Thuc Uong",
  "price_vnd": 49000,
  "created_at": "2026-11-28T08:00:00Z"
}

PUT /vi_search_demo/_doc/p-003
{
  "product_id": "p-003",
  "title": "Cá kho tộ miền Nam",
  "description": "Món ăn truyền thống với cá và gia vị",
  "sku": "FOOD-003",
  "category": "mon-an",
  "brand": "Nha Bep",
  "price_vnd": 99000,
  "created_at": "2026-11-25T08:00:00Z"
}

PUT /vi_search_demo/_doc/p-004
{
  "product_id": "p-004",
  "title": "Đèn bàn học LED",
  "description": "Đèn chiếu sáng cho góc học tập",
  "sku": "LIGHT-004",
  "category": "gia-dung",
  "brand": "Anh Sang",
  "price_vnd": 350000,
  "created_at": "2026-11-26T08:00:00Z"
}

POST /vi_search_demo/_refresh
```

These four documents let us observe both directions: **accented document, unaccented query**, and **unaccented document, accented query**. `_refresh` is only to make documents immediately searchable in the lab; avoid forcing refreshes after every document in production due to performance cost.

### 5.3. Confirming `_source` Remains Unchanged

```http
GET /vi_search_demo/_doc/p-001
```

In a valid response, `_source.title` remains **“Cà phê sữa đá Đà Lạt”**. Analyzers do not modify the original JSON in `_source`. This holds true as long as no ingest pipeline or application logic intentionally mutates the content before Elasticsearch receives it.

## 6. Verifying Both Branches with the Analyze API

Do not guess how an analyzer behaves from its name. Use `_analyze` to inspect tokens, positions, and offsets.

### 6.1. Diacritic-Preserving Branch

```http
POST /vi_search_demo/_analyze
{
  "analyzer": "vi_preserve",
  "text": "Cà phê sữa đá Đà Lạt"
}
```

Expected output consists of lowercased tokens preserving diacritics:

```text
cà
phê
sữa
đá
đà
lạt
```

### 6.2. Diacritic-Folded Branch

```http
POST /vi_search_demo/_analyze
{
  "analyzer": "vi_fold",
  "text": "Cà phê sữa đá Đà Lạt"
}
```

With the folding behavior of the filter used, expected output includes tokens such as:

```text
ca
phe
sua
da
da
lat
```

Verify actual behavior especially for `Đ/đ` and special Unicode sequences. Elasticsearch returns a `tokens` array containing `token`, `position`, `start_offset`, `end_offset`, and potentially other attributes.

### 6.3. Comparing an Unaccented Query Across Both Analyzers

```http
POST /vi_search_demo/_analyze
{
  "analyzer": "vi_preserve",
  "text": "ca phe sua da"
}

POST /vi_search_demo/_analyze
{
  "analyzer": "vi_fold",
  "text": "ca phe sua da"
}
```

Both can produce `ca`, `phe`, `sua`, `da` for this query. **The difference lies in the stored terms**: `title` of p-001 kept diacritics, whereas `title.folded` holds folded terms for the query to match.

### 6.4. Using `field` and `_termvectors` Appropriately

```http
POST /vi_search_demo/_analyze
{
  "field": "title.folded",
  "text": "Cà phê"
}

GET /vi_search_demo/_termvectors/p-001
{
  "fields": ["title", "title.folded"],
  "term_statistics": false,
  "field_statistics": false,
  "positions": true
}
```

`_analyze` with `field` tests the analyzer attached to that field for indexing; to test a **different search analyzer**, specify that analyzer's name explicitly. `_termvectors` lets you inspect the terms corresponding to a document; vectors can be computed dynamically if the mapping does not pre-store term vectors.

## 7. Designing Queries Combining Accented and Unaccented Branches

You do not have to pick only one branch. `multi_match` can search across multiple fields of the same document:

```http
GET /vi_search_demo/_search
{
  "_source": ["product_id", "title", "description", "sku", "category", "price_vnd"],
  "query": {
    "multi_match": {
      "query": "cà phê sữa đá",
      "type": "best_fields",
      "fields": [
        "title^4",
        "title.folded^1.5",
        "description^2",
        "description.folded"
      ]
    }
  }
}
```

This is the **best-fields** approach: fields can be analyzed differently and matches are combined per the query type's mechanism (typically via disjunction-max). `title^4` gives matches on the diacritic-preserving title higher weight than `title.folded^1.5`.

For an accented query, p-001 benefits from the diacritic-preserving `title` branch. For `"ca phe sua da"`, both p-001 and p-002 can match `title.folded`, while p-002 may also match `title` due to its unaccented title content. **Do not claim absolute ranking just by looking at boosts**: BM25, term statistics, document count, query type, and field settings all influence scoring.

### 7.1. Testing an Unaccented Query

```http
GET /vi_search_demo/_search
{
  "query": {
    "multi_match": {
      "query": "ca phe sua da",
      "type": "best_fields",
      "fields": [
        "title^4",
        "title.folded^1.5",
        "description^2",
        "description.folded"
      ]
    }
  }
}
```

On the sample data, coffee documents are expected to appear. However, multi-token queries use OR semantics by default, so a document containing only a few tokens can enter the candidate set. To restrict results to a “full phrase” intent, consider `operator`, `minimum_should_match`, or phrase queries and test thoroughly.

### 7.2. Combining `bool.should` to Explicitly Control Priority

Example boosting exact-diacritic/positional phrase matches while keeping a folded fallback so results are not missed:

```http
GET /vi_search_demo/_search
{
  "query": {
    "bool": {
      "should": [
        {
          "match_phrase": {
            "title": {
              "query": "cà phê sữa đá",
              "boost": 6
            }
          }
        },
        {
          "match": {
            "title": {
              "query": "cà phê sữa đá",
              "boost": 3
            }
          }
        },
        {
          "match": {
            "title.folded": {
              "query": "cà phê sữa đá",
              "boost": 1.5
            }
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

Here `match_phrase` uses token positions; `match` uses tokens from the corresponding analyzer. Because multiple `should` clauses can match together, scores are combined by the `bool` query structure, unlike `best_fields`. These boost numbers only illustrate policy and are **not pre-tuned production defaults**.

**Note:** applying `minimum_should_match: 1` at the `bool` level means at least one query clause must match; it does not mean every word of the user's query must appear. To control token thresholds, set the parameter on the respective `match`/`multi_match` clause.

### 7.3. Adding Business Filters Without Distorting Relevance

```http
GET /vi_search_demo/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "ca phe",
            "fields": ["title^4", "title.folded^1.5", "description.folded"]
          }
        }
      ],
      "filter": [
        { "term": { "category": "do-uong" } },
        { "range": { "price_vnd": { "lte": 100000 } } }
      ]
    }
  }
}
```

Separate **search intent** from **business constraints**:

- `must` performs lexical matching and can contribute to `_score`.
- `filter` evaluates true/false conditions without contributing to relevance scoring.
- `term` on `category` is designed for `keyword`, without needing the product title's Vietnamese folding.
- `range` on `price_vnd` requires a numeric mapping; do not store prices as `text` strings for searching.

## 8. Matching Exact Values with `keyword`, Bypassing Full-Text Analyzers

Tasks like looking up an exact SKU, checking a warranty code, or filtering a category have different semantics from natural-language name search.

### 8.1. Exact SKU Lookup

```http
GET /vi_search_demo/_search
{
  "query": {
    "term": {
      "sku": "CF-001"
    }
  }
}
```

Because `sku` is mapped as `keyword` without a normalizer, it stores the value intact. Do not pass SKUs through the same folding analyzer as product titles. `CF-001` and `CF-002` are two distinct identifiers, not spelling variants of the same word.

### 8.2. Exact Title Lookup

```http
GET /vi_search_demo/_search
{
  "query": {
    "term": {
      "title.raw": "Cà phê sữa đá Đà Lạt"
    }
  }
}
```

This query matches `title.raw` under exact `keyword` rules. Changing casing or stripping diacritics may prevent matching. It differs from `match_phrase` on `text` because phrase queries evaluate post-analysis token positions rather than the entire character string.

`ignore_above: 256` in the demo mapping means `keyword` values exceeding the threshold may **not be indexed in that subfield**, even though the data still exists in `_source`. Therefore, do not rely solely on `title.raw` to look up very long strings without setting an appropriate threshold.

### 8.3. Sorting and Aggregations

For product names, `title.sort` is a `keyword` with a lowercase normalizer. Example:

```http
GET /vi_search_demo/_search
{
  "query": { "match_all": {} },
  "sort": [
    { "title.sort": { "order": "asc" } }
  ],
  "_source": ["title", "sku"]
}
```

**Lowercasing does not mean sorting naturally in Vietnamese alphabetical order.** Locale-aware sorting/collation has its own requirements; verify availability of ICU analysis/collation or design an appropriate sort field for your version/deployment if true Vietnamese alphabetical order is required. Do not confuse **unaccented search** with **Vietnamese collation sorting**.

## 9. Phrase Search: Handling Diacritics and Word Positions Properly

In Vietnamese, a compound word can consist of multiple space-separated syllables. The `standard` analyzer in the example does not automatically segment all compound words semantically.

Example:

```http
GET /vi_search_demo/_search
{
  "query": {
    "match_phrase": {
      "title.folded": {
        "query": "ca phe sua da",
        "slop": 0
      }
    }
  }
}
```

The query matches **tokens in consecutive positions** after folding. Hence both accented `“Cà phê sữa đá”` and unaccented `“Ca phe sua da”` can match. However, if a document contains those four consecutive syllables in a **different semantic context**, this analyzer cannot recognize the linguistic nuance on its own.

`slop` allows a certain distance/movement in phrase matching; increasing `slop` usually raises recall but can hurt precision. With queries involving stopwords, synonyms, or dedicated Vietnamese tokenizers, positions and `positionLength` can shift and must be re-verified.

### 9.1. When to Use Two Phrase Branches?

A reasonable policy could be:

- Prioritize `match_phrase` on diacritic-preserving `title` when the query contains diacritics.
- Use `match_phrase` on `title.folded` as a secondary option.
- Fall back to `match` or `multi_match` if the phrase does not match but relevant individual words are present.

Test this on real data so long queries without an exact phrase match do not return zero results. Also do not assume `standard` tokenization alone suffices for legal, medical, or specialized Vietnamese search applications.

## 10. Returning Original Text and Highlighting

**Preserving original text** has at least two meanings:

1. **Do not mutate the original field** before indexing; the accented Unicode string is stored in `_source` as provided by the application (unless an ingest pipeline intentionally transforms it).
2. **Do not display folded terms** as the product name; the UI reads `_source.title` or the corresponding source field.

Example retrieving only needed fields:

```http
GET /vi_search_demo/_search
{
  "_source": ["product_id", "title", "description", "sku"],
  "query": {
    "match": {
      "title.folded": "ca phe sua da"
    }
  }
}
```

Document p-001 is returned with accented `_source.title`, even though the match occurred on `title.folded`.

### 10.1. Multi-Field Highlighting Must Be Tested

With a highlighter supporting `matched_fields` such as the **unified highlighter**, you can request combining match signals from the original field and multi-field:

```http
GET /vi_search_demo/_search
{
  "query": {
    "multi_match": {
      "query": "ca phe sua da",
      "fields": ["title^4", "title.folded^1.5"]
    }
  },
  "highlight": {
    "fields": {
      "title": {
        "type": "unified",
        "matched_fields": ["title", "title.folded"],
        "number_of_fragments": 0
      }
    }
  }
}
```

The goal is to receive highlights **on the original text** even when the query matched on the folded branch. However, highlighters have rules regarding source fields, offsets, analyzers, and multi-field combinations that vary by version and configuration. Test with both accented and unaccented queries, verifying whether highlights appear and cover the right spans. **Never treat highlight snippets as the source of truth**; always keep `_source.title` as the display source.

If rendering HTML highlights in a UI, sanitize untrusted data and encode/escape appropriately to prevent XSS. Never concatenate raw user-supplied strings into HTML injected into the DOM without output escaping.

### 10.2. Keeping the Canonical Copy Outside Elasticsearch

A system may sync data from a transactional database into Elasticsearch. In that setup, the source database remains the system of record; Elasticsearch is a search projection. Text updated in the source must be re-synced. For legal or audit requirements, maintain a dedicated retention policy rather than relying on `_source` as immutable storage.

## 11. Vietnamese Unicode: Edge Cases Not to Overlook

Vietnamese has many diacritic combinations and Unicode representations. Visually, two nearly identical strings may be encoded as:

- **Precomposed characters** (*composed*), e.g., a single accented character.
- **Base character + combining marks** (*decomposed*), e.g., a letter followed by one or more combining marks.

Therefore, distinguish five separate concerns:

1. **Unicode normalization** (such as NFC/NFD) to unify encoding representation.
2. **Case folding/lowercasing** to eliminate uppercase/lowercase differences.
3. **Accent folding** to allow matching when diacritics are omitted.
4. **Word segmentation** to identify Vietnamese word boundaries.
5. **Synonym expansion** to connect different ways of expressing the same concept.

These are **five distinct problems**. `asciifolding` is not a catch-all solution for all of them.

### 11.1. Should Unicode Be Normalized Before Indexing?

If data sources produce mixed Unicode forms, a **controlled normalization policy** can be applied at ingest or inside an analyzer, depending on requirements. However, if business rules require preserving every original character verbatim (e.g., legal documents, user drafts), do not overwrite the original string when creating the normalized form. Store the original and index a separate normalized representation.

If using the ICU analysis plugin/normalization filter or a non-default Vietnamese word segmenter, verify version compatibility, deployment availability, mappings, index recovery, and test suites before production rollout. Do not assume plugins are available on every Elasticsearch cluster.

### 11.2. Verifying `đ/Đ` and Combining Marks

A simple check:

```http
POST /vi_search_demo/_analyze
{
  "analyzer": "vi_fold",
  "text": [
    "Đà Nẵng",
    "đèn bàn",
    "Cà phê",
    "Mã số"
  ]
}
```

The Analyze API accepts an array of strings. Record the output on your actual cluster version, especially how `đ` and strings containing combining marks from your data sources are handled. If the result is unsatisfactory, add a verified processing step rather than writing ad-hoc character replacement rules by guesswork.

### 11.3. Proper Nouns Need Different Priority Policies

For a query like `“Hà Nội”`, finding `“Ha Noi”` is helpful. But for personal names like `“Mai”` and `“Mãi”`, diacritic folding merges distinct spellings. When identifying user identities, legal records, or official names, **do not rely on unaccented matches as sole identity proof**. Combine IDs, verified attributes, and business workflows.

## 12. How `preserve_original`, Multi-fields, and Normalizers Differ

Three mechanisms are frequently confused:

### 12.1. `asciifolding.preserve_original: true`

When `asciifolding` sets `preserve_original: true`, the filter can emit both the original token and the folded token per Lucene rules. For instance, `“cà”` can emit both `cà` and `ca` in the same token stream. This helps in certain recall scenarios.

However:

- Extra terms appear at the same position or token combination, requiring verification of phrase/scoring behavior.
- Both forms reside in the **same field**, making it harder to weight accented vs. unaccented matches independently compared to multi-fields.
- Changing the index-time analyzer may require reindexing.

Since this lesson aims to **support both accented and unaccented search while controlling ranking and preserving original text**, multi-fields are a clear starting strategy.

### 12.2. Multi-fields

`title` and `title.folded` are **two indexed representations of the same value**. Each field has its own analyzer, independent scoring, and can be boosted separately in Query DSL. The client still sends only a single `title` key in JSON.

### 12.3. Normalizers for `keyword`

Normalizers apply to `keyword` fields and do not split a value into multiple tokens. You can use a normalizer to lowercase or fold for **normalized exact-match lookups**, without turning it into a multi-term full-text analyzer.

For example, for case-insensitive code lookups, `sku.normalized` can be a `keyword` with a lowercase normalizer. If casing is meaningful in the code, **do not apply normalization** merely for search convenience.

Note: `title.sort` in the demo mapping only lowercases **without stripping diacritics**, so its processed value differs from `title.folded`. Sorting according to Vietnamese linguistic rules is a separate collation problem.

## 13. Combining Synonyms, Fuzzy Matching, and Autocomplete Without Distorting Meaning

Do not conflate four distinct goals:

| Goal | Typical mechanism | Example |
|---|---|---|
| Accent-insensitive matching | Accent folding | `cà phê` ↔ `ca phe` |
| Synonyms | Synonym rules / search-time synonym graph | `điện thoại` ↔ `smartphone` by context |
| Typos | Fuzzy matching and appropriate spell suggestions | `laptpo` ↔ `laptop` |
| Search-as-you-type | Search-as-you-type, prefix/edge n-gram | `dien th` → suggests `điện thoại` |

### 13.1. Synonyms Should Be Scoped by Need

On a folded branch, synonym rules can link `dien thoai` with `smartphone` in an electronics catalog. However, `“máy tính”` can mean different things across tech and other categories. Search-time synonyms allow updating query expansion in some deployments without rewriting terms across all documents, though reload/update mechanics must be verified per version.

For multi-token synonyms, `synonym_graph` is generally preferable at search time over a simple synonym filter for phrase queries. Verify the **order of lowercasing/folding/synonyms**: synonym rules must match the incoming tokens, and stopwords can break multi-word phrases.

### 13.2. Fuzzy Matching Is Not Accent Folding

Fuzzy queries operate on post-analysis token edit distance according to query semantics. They can help catch typos, but:

- They can increase candidate counts and query cost.
- They are not a substitute for diacritic-preserving/folded analyzer design.
- They easily introduce unrelated matches on short folded words.
- They require limiting expansion, thresholds, and testing by term length.

### 13.3. Autocomplete Needs Its Own Analyzer

When indexing prefixes via edge n-grams, **index-time** and **search-time** analyzers should typically differ so the query is not split into multiple prefixes like the stored data. You must also decide whether suggestions support accented/unaccented queries. This is a different problem from traditional full-text search; do not replace the main analyzer just to support autocomplete.

## 14. Quality Evaluation: Testing Both Recall and Precision

Seeing `ca phe` return p-001 is not enough. You need a query set representative of real data and needs:

| Test group | Query | Expected check |
|---|---|---|
| Standard diacritics | `cà phê sữa đá` | Exact-spelling relevant documents are prioritized |
| Unaccented | `ca phe sua da` | Finds accented data without stripping diacritics on display |
| Partial query | `ca phe` | Not too many irrelevant hits from OR across loose tokens |
| Diacritic-sensitive words | `ma`, `má`, `mã` | Evaluate false positives after folding |
| Letter `đ/Đ` | `den ban`, `Đèn bàn` | Folded branch actually handles as expected |
| Uppercase/lowercase | `CA PHE` | Lowercasing branch works |
| Proper nouns | `Đà Lạt`, `Da Lat` | Right entity, no improper identity merging |
| SKU | `CF-001` | Matches only the appropriate code |
| Quoted/phrase query | `"ca phe sua da"` | Check token position and adjacency |
| Combining Unicode | NFC/NFD strings with identical display | Consistent results per normalization policy |
| Typos | `cafe`, `cà fê` | Separate synonym/fuzzy needs from folding |
| Unusual input | Punctuation, emoji, very long strings | No uncontrolled query expansion |

Suggested workflow:

1. Select at least 30–100 queries from logs scrubbed of PII/sensitive data, or construct a synthetic set covering critical cases.
2. Define desired top hits and hits that **must not be returned** for each query.
3. Run the diacritic-preserving-only configuration as a baseline.
4. Run the diacritic-preserving + folded multi-field configuration.
5. Compare **Recall@K**, **Precision@K**, **MRR**, or **nDCG** if relevance judgments exist.
6. Check p50/p95 latency, CPU load, index size, and indexing speed.
7. Tune boosts and rules before deploying.

Do not use a single boost value or BM25 score table from sample data to predict production ranking. Term statistics change as the corpus grows.

## 15. Performance and Operational Design

Multi-fields improve searchability but incur costs:

- **Indexing:** the same string passes through multiple analyzers and writes to multiple inverted fields.
- **Storage:** additional inverted indices/postings; `keyword` subfields may generate doc values for sorting/aggregations.
- **Query:** `multi_match` across multiple fields adds clauses and scoring work.
- **Highlighting:** may require offsets, re-analysis, or reading source fields; measure cost on large result pages.
- **Maintenance:** changing an index-time analyzer may require creating a new index and reindexing.

Guiding principles:

| Issue | Recommendation |
|---|---|
| Query returns too many irrelevant hits | Limit overly broad OR; test phrase/`minimum_should_match`/filters |
| Long queries + many multi-fields | Limit input length and field count, measure latency/profiler |
| Too many analyzed fields | Create only branches that are actively used |
| Documents with extremely long name fields | Consider `keyword.ignore_above`, which does not affect the corresponding `text` field |
| Incorrect Vietnamese sorting | Evaluate collation separately; do not use folding as a sort solution |
| Unaccented queries lower precision | Keep the main accented branch, use reasonable boosts, and evaluate by query group |
| Vietnamese data from multiple sources | Apply verified input normalization, store original text independently |
| Elasticsearch/analyzer upgrades | Re-run `_analyze` suite and regression queries |

### 15.1. Using the Profile and Explain APIs

```http
GET /vi_search_demo/_search
{
  "profile": true,
  "query": {
    "multi_match": {
      "query": "ca phe",
      "fields": ["title^4", "title.folded^1.5"]
    }
  }
}

GET /vi_search_demo/_explain/p-001
{
  "query": {
    "multi_match": {
      "query": "ca phe",
      "fields": ["title^4", "title.folded^1.5"]
    }
  }
}
```

`profile` reveals query components and execution timings; `_explain` shows how a document matched and how its score was computed. Both tools add overhead and do not replace real benchmarks. If p-001 does not match, `_explain` can also help indicate which terms/branches were involved in the query context.

## 16. Changing Analyzers: Why Reindexing Is Sometimes Required

Documents previously indexed under an old analyzer will **not automatically acquire new terms** if you change an index-time analyzer. For instance, if an index initially had only diacritic-preserving `title`, adding `title.folded` to the existing mapping does not automatically index old documents into the new subfield.

### 16.1. Safe Path: Create a Versioned New Index

1. Inspect current mappings/settings and identify fields to change.
2. Create `vi_products_v2` with the new multi-field mapping.
3. Run reindex or rebuild data from the authoritative source.
4. Verify document count, sample `_source`, `_analyze`, accented/unaccented search, sorting, and aggregations.
5. Handle writes occurring during reindexing: control writers, sync deltas, or replay versioned events.
6. Switch the logical alias to the new index in a single request, monitoring latency and error rates.
7. Retain rollback capability before applying retention/deletion of the old index per runbook.

An example `_reindex` call **only when source and destination indices are properly prepared**, in a test environment:

```http
POST /_reindex?wait_for_completion=true
{
  "source": {
    "index": "vi_products_v1"
  },
  "dest": {
    "index": "vi_products_v2"
  }
}
```

`_reindex` copies documents via API; it **does not automatically copy all mappings/settings** and does not guarantee zero lost updates if writers are still active. Configure the destination index **first** and manage consistency during cutover.

### 16.2. Switching the Read Alias

Assuming alias `vi_products_search` points to `vi_products_v1`, and `vi_products_v2` has been verified:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "vi_products_v1",
        "alias": "vi_products_search"
      }
    },
    {
      "add": {
        "index": "vi_products_v2",
        "alias": "vi_products_search"
      }
    }
  ]
}
```

This updates the alias mapping and **does not delete the old index**. If the alias is also used for writes, design a separate write target and `is_write_index` properly; do not assume switching a read alias automatically solves concurrent writes.

### 16.3. When Can Only the Search Analyzer Be Changed?

Changing **query analysis** can be more flexible than changing indexed terms. Certain versions/configurations allow updating `search_analyzer` within mapping constraints or managing search-time synonyms via reload mechanisms. However, new analyzers/filters, synonym sets, and reload features have specific constraints; do not apply a single assumption across all clusters.

**Rule:** to change *actually indexed terms*, you need a reindex strategy. To change *query-time interpretation*, verify update/reload capabilities for your exact version and always run regression tests.

## 17. Java and Spring Data Elasticsearch Integration

On the application side, preserve the **original text entered by the user** and send the same query to Elasticsearch; the analyzer is selected by each field's mapping.

Elasticsearch Java API Client builder example (illustrative for compatible 8.x lines):

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;

public class VietnameseSearchService {
    private final ElasticsearchClient client;

    public VietnameseSearchService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<ProductDocument> search(String userText) throws IOException {
        String query = userText == null ? "" : userText.strip();
        if (query.isEmpty() || query.length() > 200) {
            throw new IllegalArgumentException("Search text is empty or too long");
        }

        return client.search(s -> s
                .index("vi_search_demo")
                .size(20)
                .query(q -> q.multiMatch(m -> m
                        .query(query)
                        .fields("title^4", "title.folded^1.5",
                                "description^2", "description.folded"))),
                ProductDocument.class);
    }
}
```

`ProductDocument` is an application-defined DTO whose fields match `_source`; create this class in your project when implementing. Dependencies, HTTP transport, and method names may vary by Java client or Spring Data Elasticsearch version.

Key principles:

- **Do not strip diacritics from `title` before indexing the document** if you want to preserve original text. Multi-fields perform normalization in the index.
- Do not write a Java utility to strip diacritics from the user query and send only the folded query, as you lose the signal that “the user typed exact diacritics”.
- Enforce input validation, query length limits, and allowed query types; never concatenate untrusted input into an arbitrary `query_string` expression.
- If logging queries for evaluation, apply privacy policies, retention limits, and mask sensitive data.
- With Spring Data Elasticsearch, use version-compatible Query DSL/native queries to target `title`/`title.folded`; business logic does not need to know Lucene posting details.

When search results drive critical transactional decisions, re-verify business attributes against the authoritative data source; full-text search does not provide the transactional guarantees of the source database.

## 18. Common Design Mistakes

**Mistake 1 — Overwriting the original name with an unaccented name.** You cannot later display `“Cà phê sữa đá”` properly if only `“ca phe sua da”` was saved without another original copy.

**Mistake 2 — Using only a single folded field while expecting accurate-spelling ranking.** You lose the diacritic distinction signal in the text field. Use separate branches and benchmark boosts.

**Mistake 3 — Confusing `_source` with the inverted index.** `_source` retains JSON for retrieval, whereas analyzers produce terms for search. Keeping `_source` does not mean every spelling variant will automatically match.

**Mistake 4 — Using `term` on `text` to search Vietnamese phrases.** `term` does not perform text analysis like `match`; use the right query and mapping.

**Mistake 5 — Using a diacritic-folding text analyzer for SKUs and IDs.** Identifiers must be handled as exact data or with an intentional normalizer.

**Mistake 6 — Treating diacritic folding as synonym matching or typo correction.** Accent folding does not understand sentence meaning, nor does it replace synonyms, fuzziness, linguistic tokenizers, or semantic search.

**Mistake 7 — Forgetting to test `đ/Đ` and combining Unicode.** Untested transformations on real data can cause two spellings to become incompatible.

**Mistake 8 — Using `minimum_should_match` at the wrong level.** `bool.minimum_should_match: 1` means one `should` clause must match, not a percentage of tokens across every field.

**Mistake 9 — Tuning boosts on a dataset of just a few documents.** BM25 depends on corpus statistics; ranking with millions of documents can differ.

**Mistake 10 — Expecting `_source` to be transformed by analyzers.** Multi-fields do not write `title.folded` into the source JSON. If the app needs to output an unaccented name, normalize at the display layer or appropriate mechanism while keeping original data.

**Mistake 11 — Assuming adding a multi-field immediately applies to existing documents.** Old indices must be updated/reindexed to populate terms in the new subfield.

**Mistake 12 — Skipping highlight verification.** Matching on a folded subfield does not guarantee every highlighter highlights the original text in every configuration; verify and provide a fallback.

**Mistake 13 — Using the unaccented branch as proof of identity.** Personal names, place names, identifiers, and ambiguity-sensitive data require stricter matching/verification policies than general product search.

## 19. Hands-On Exercises

### Exercise 1 — Verifying Original Text

Create `vi_search_demo` as in Section 5, index document p-001, then call `GET /_doc/id`. Inspect `_source.title` and compare it with `_analyze` output for `vi_fold`.

**Expected outcome:** original text retains diacritics; unaccented search tokens are built in a separate index representation without altering stored JSON.

### Exercise 2 — Bidirectional Queries

Run `multi_match` for both `“cà phê sữa đá”` and `“ca phe sua da”`. Record `_id`, hit order, and scores. Adjust boosts on `title` and `title.folded` and observe differences.

**Expected outcome:** documents are found even when diacritics differ between query and data; scores depend on multiple signals, not just boosts.

### Exercise 3 — Measuring False Positives

Add test documents containing `ma`, `má`, `mã` in different contexts. Query with both accented and unaccented queries, comparing the diacritic-preserving branch and the folded branch.

**Expected outcome:** clearly describe how higher recall can mix results sharing folded tokens; propose boost/filter adjustments.

### Exercise 4 — Checking Exact SKU

Compare `term sku=CF-001` and `match title=ca phe`. Try stripping diacritics/changing characters on the SKU and observe the result. Explain why the same analyzer is not used for both.

**Expected outcome:** distinguish exact lookup from full-text search.

### Exercise 5 — Phrase and Highlighting

Search for `“ca phe sua da”` on `title.folded` using `match_phrase`; then add `matched_fields` for highlighting. Check whether the highlighted snippet preserves diacritics and highlights the expected span.

**Expected outcome:** understand token positions, the difference between matching and display output, and highlighter limitations requiring testing.

### Exercise 6 — Unicode and `đ`

Test `_analyze` on `“Đà Nẵng”`, `“đèn bàn”`, and `“Mã số”` across both analyzers, adding Unicode variants from a test source. Record exact output on your Elasticsearch version.

**Expected outcome:** confirm folding behavior rather than assuming, and propose a normalization policy where needed.

### Exercise 7 — Query Benchmarking

On a sufficiently large test dataset with relevance judgments, compare querying only `title` against combining `title.folded`. Collect Recall@K, Precision@K, p95 latency, and index size.

**Expected outcome:** justify multi-field decisions using both search quality **and** operational cost, rather than a single successful query.

### Exercise 8 — Reindex Plan with Rollback

Assume production currently only has a diacritic-preserving analyzer. Plan adding multi-fields, creating a new versioned index, reindexing, testing accented/unaccented search, syncing concurrent writers during cutover, and switching aliases.

**Expected outcome:** clearly explain why you cannot just update the mapping and expect existing documents to have folded terms.

## 20. Self-Check Questions

1. Why are accent-insensitive search and preserving original text two distinct requirements?
2. How does `_source.title` differ from `title` and `title.folded` in the Lucene index?
3. How do the goals of `lowercase` and `asciifolding` differ?
4. Why should you avoid using only a single folded field if you want to prioritize original spelling?
5. Do multi-fields cause `_source` JSON to contain an extra `title.folded` field?
6. Why can the unaccented query `“ca phe”` find the document `“Cà phê”`?
7. Why can the query `“cà phê”` rank differently from `“ca phe”`?
8. How do `term title.raw` and `match title.folded` differ in purpose?
9. What information beyond the token strings does `match_phrase` depend on?
10. Why are `“ma”`, `“má”`, and `“mã”` important examples when evaluating precision?
11. What are the pros and cons of `asciifolding` with `preserve_original: true` compared to multi-fields?
12. Why does `keyword.normalizer` not replace a full-text analyzer?
13. Does accent folding fix typos and match synonyms?
14. Why is Vietnamese word segmentation a different problem from diacritic stripping?
15. When highlighting on a folded field, what must be verified?
16. Why should `đ/Đ` and combining Unicode representations be tested explicitly?
17. When adding a multi-field after data is already indexed, why is reindexing usually necessary?
18. How do you migrate an old index to a new mapping while keeping a rollback path?
19. Why must both relevance and query latency be measured when adding multiple fields?
20. In which business cases must unaccented matching never be used as sole proof of identity?

## 21. Summary and Next Steps

A reliable Vietnamese search design **never trades away original text for accent-insensitive search**. Instead, store the original string in `_source`, index using both a diacritic-preserving `text` branch and a folded `text` branch, use `keyword` for values requiring exact matching, and combine fields in Query DSL with tested weights.

From this lesson, you can explore deeper topics including **Vietnamese analyzers**, token graphs, domain-specific synonyms, search-as-you-type, fuzzy matching, BM25/relevance scoring, highlighting, reindexing and alias cutover, and combining lexical search with vector search when semantic understanding is required. Whether implemented via REST, the Java API Client, or Spring Data Elasticsearch, the success criterion remains: **find the right content with or without diacritics, never lose the original text, and maintain measurable performance and result quality**.
