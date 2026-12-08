# Match Phrase, slop, and Word Order in Sentences

When users search for a phrase such as "tìm kiếm toàn văn", they typically want the words to appear **in the exact order and close together**. A query searching for individual words may return documents containing all the tokens, but in reversed order or far apart. Elasticsearch provides **`match_phrase`** to search by token position; the **`slop`** parameter relaxes the distance requirement and partially allows order changes.

This lesson belongs to the **Full-Text Search** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The content connects mappings, analyzers, Query DSL, relevance scoring, query optimization, index administration, and Java/Spring Data Elasticsearch integration. The focus is on understanding how phrase queries work on a positional inverted index and choosing the right flexibility level for the search intent.

After this lesson, you will be able to:

1. Distinguish individual-term search, `match` with `operator: and`, `match_phrase`, and `match_phrase_prefix`.
2. Explain token positions, distances between tokens, and why word order affects results.
3. Use `slop` to allow intervening words or certain transpositions; understand it as positional edit distance rather than simply the number of extra words allowed in all cases.
4. Analyze the impact of analyzers, stopwords, synonyms, value arrays, and `position_increment_gap`.
5. Recognize that a field must have positional index options for phrase queries to work.
6. Practice Vietnamese queries, evaluate precision/recall, and tune scoring.
7. Integrate phrase queries into Java/Spring Boot applications while controlling latency and input data.

> **Scope:** Examples use Elasticsearch 8.19/9.x and default analyzers. Exact tokens depend on analyzers, plugins, mappings, and version. Always use `_analyze` to verify tokens/positions on your actual cluster before drawing conclusions about results.

## 1. Why Do We Need Phrase Search?

Suppose an index has the following titles:

```text
1. Elasticsearch hỗ trợ tìm kiếm cụm từ
2. Cụm từ tìm kiếm trong Elasticsearch
3. Tìm kiếm nhanh với Elasticsearch
4. Tìm kiếm cụm từ chính xác
```

A user searches for `"tìm kiếm cụm từ"`. There are three different requirement levels:

- **Match any word:** the document contains at least one token from the query.
- **Match all words:** the document contains all tokens, though they can be at any position.
- **Match phrase:** tokens appear in the exact order, at corresponding positions, and within allowed distance.

For instance, the document "Cụm từ tìm kiếm trong Elasticsearch" contains all tokens `cụm`, `từ`, `tìm`, `kiếm`, yet their order differs from the query phrase. If only requiring all words, this document can still appear. With `match_phrase` and `slop: 0`, order and positions are verified.

### 1.1. Comparing Queries

| Query | Main Condition | Enforces Exact Order? | Allows Intervening Words? |
|---|---|---:|---:|
| Default `match` | Matches at least one token (OR) | No | Does not check phrase |
| `match` with `operator: and` | Matches all tokens | No | Does not check phrase |
| `match_phrase`, `slop: 0` | Matches phrase at exact consecutive positions | Yes | No |
| `match_phrase`, `slop > 0` | Matches phrase within positional distance limit | Not strictly; may allow transpositions | Yes |
| `match_phrase_prefix` | Phrase where the last token is a prefix | Yes by position | Can combine with slop |
| `intervals` | Describes flexible, structured distance/order rules | Per rule | Per rule |

`match_phrase` is not a literal substring comparison on `_source`. It analyzes the query into tokens, then searches for the token sequence by position in the inverted index. Therefore, results are affected by analyzers and mappings.

### 1.2. Vietnamese Example: Having All Words Does Not Mean Matching the Phrase

| Document | Main Tokens (Illustrative) | Query `học sinh` |
|---|---|---|
| "Lớp học sinh học lập trình" | `lớp, học, sinh, học, lập, trình` | Phrase can match `học sinh` |
| "Sinh học là môn khoa học" | `sinh, học, là, môn, khoa, học` | Has both `học` and `sinh` but reversed at the beginning |
| "Học trực tuyến cho sinh viên" | `học, trực, tuyến, cho, sinh, viên` | Has both tokens but does not form the phrase `học sinh` |

`match` with `operator: and` can return documents containing both `học` and `sinh` regardless of distance or order. `match_phrase` by default looks only for the positional sequence `học` followed by `sinh`. As `slop` increases, documents with reversed order may start matching; this is a trade-off that must be clearly understood.

## 2. Phrase Queries Rely on Token Positions

### 2.1. Inverted Index Stores Positions

For `text` fields, Elasticsearch analyzes text into tokens and typically stores term frequencies along with token positions. For example, an analyzer produces tokens:

```text
Text: "quick brown fox jumps"

Token:       quick   brown   fox   jumps
Position:       0       1      2      3
```

The query `"quick fox"` is analyzed into:

```text
Token:       quick   fox
Position:       0      1
```

For the phrase to match with `slop: 0`, the positional spacing between tokens must match the query. In the document, `quick` is at position 0 and `fox` is at position 2, whereas the query expects them at positions 0 and 1. Shifting by one positional unit is needed, so `slop: 1` can allow a match.

```text
Document: quick  brown  fox  jumps
Position:   0      1     2     3

Query:      quick         fox
Position:     0            1

Positional distance to relax: 1
```

This is why phrase queries require **positions** data. Storing only document IDs or term frequencies is insufficient to determine whether tokens appear adjacent or how far apart they are.

### 2.2. A Phrase Is Not a Contiguous Character String

Between words there may be punctuation, formatting characters, or tokenization variations. If the analyzer strips punctuation, the string:

```text
"Elasticsearch, tìm kiếm toàn văn"
```

can produce the same positional tokens as:

```text
"Elasticsearch tìm kiếm toàn văn"
```

Thus, phrase queries care about **token positions after analysis**, not necessarily matching exact raw bytes or characters. If an exact string is needed, use a `keyword` field / raw subfield with `term` or an appropriate normalizer; `match_phrase` is not a replacement for exact matching.

### 2.3. Intervening Words and Positional Distance

Suppose the query is `"quick fox"`:

| Document Text | Token Positions | Required `slop` (Illustrative) |
|---|---|---:|
| `quick fox` | `quick:0, fox:1` | 0 |
| `quick brown fox` | `quick:0, brown:1, fox:2` | 1 |
| `quick very brown fox` | `quick:0, fox:3` | 2 |
| `fox quick` | `fox:0, quick:1` | 2 allows transposing two terms |

The table illustrates basic positional distance rules. With multi-term phrases, token graphs, stopwords, and multiple possible shifts, do not calculate slop solely by counting intervening words. Always verify with actual queries.

## 3. `match_phrase` and the `slop` Parameter

Basic syntax:

```http
GET /articles/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "quick brown fox",
        "slop": 0
      }
    }
  }
}
```

Common parameters:

| Parameter | Meaning |
|---|---|
| `query` | Query string analyzed into tokens/positions |
| `slop` | Allowed positional edit distance; defaults to `0` |
| `analyzer` | Analyzer used to analyze the query; if omitted, uses the field's appropriate search analyzer |
| `zero_terms_query` | Behavior when the analyzer removes all tokens, usually `none` or `all` |
| `boost` | Multiplier adjusting the query's score |
| `_name` | Query name for identification in the response when needed |

### 3.1. `slop: 0` — Exact Phrase

```http
GET /articles/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "quick fox"
      }
    }
  }
}
```

When `slop` is omitted, the default value is 0. The query requires tokens at consecutive positions in the exact order of the token stream. It matches `quick fox` but not `quick brown fox`.

### 3.2. `slop: 1` — Allowing One Intervening Position

```http
GET /articles/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "quick fox",
        "slop": 1
      }
    }
  }
}
```

The query can match `quick brown fox` because `brown` occupies one position in between. For multi-term queries, slop is calculated over the total positional movement of terms; it should not simply be interpreted as "slop 1 allows any single word anywhere".

### 3.3. Word Transposition Has a Cost

An easily misunderstood detail: **swapping two adjacent terms has a positional cost of 2** in Lucene's phrase query slop calculation.

For example, query `"quick fox"` against document `"fox quick"`:

- `slop: 0`: does not match because the order is reversed.
- `slop: 1`: insufficient for a transposition.
- `slop: 2`: can match because it allows the two terms to transpose.

`slop` is therefore neither Levenshtein character edit distance nor fuzzy matching. It controls **positional movement of terms**. The query `"quik fox"` will not automatically match `"quick fox"` just by increasing slop; spelling typos are a separate issue.

### 3.4. High Slop Broadens Phrases

Increasing slop too much causes the query to match many documents where words appear far apart or in swapped order. That boosts recall but can hurt precision, especially with common words:

```http
GET /articles/_search
{
  "query": {
    "match_phrase": {
      "body": {
        "query": "học sinh",
        "slop": 8
      }
    }
  }
}
```

A long body may contain `học` and `sinh` in unrelated contexts. A slop of 8 allows a wide positional gap, which does not mean the content is actually about "học sinh". Choose slop based on language and user behavior, then measure false positives on a test set.

## 4. Lab 1 — Creating an Index and Inspecting Positions

Run in **Kibana Dev Tools → Console** on a dedicated lab index. The commands use the built-in `standard` analyzer and require no plugins.

### 4.1. Creating the Mapping

```http
PUT /phrase_lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "standard"
      },
      "body": {
        "type": "text",
        "analyzer": "standard"
      },
      "segments": {
        "type": "text",
        "analyzer": "standard"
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
```

`text` indexes positions by default, so the mapping above supports phrase queries. `number_of_replicas: 0` is only so a single-node lab does not turn yellow from unassigned replicas; production needs replicas selected according to fault-tolerance requirements.

### 4.2. Checking the Analyzer and Positions

```http
POST /phrase_lab/_analyze
{
  "analyzer": "standard",
  "text": "Elasticsearch hỗ trợ tìm kiếm cụm từ"
}
```

Observe `token`, `position`, `start_offset`, and `end_offset` in the response. Exact tokenization can depend on version and Unicode rules; do not hard-code an unverified expectation.

Try another sentence with punctuation:

```http
POST /phrase_lab/_analyze
{
  "analyzer": "standard",
  "text": "Elasticsearch, tìm kiếm toàn văn!"
}
```

If commas/exclamation marks do not produce separate tokens, the phrase query relies on the remaining word tokens. This demonstrates that phrases are evaluated on the token stream, not the raw character string.

### 4.3. Indexing Sample Documents

```http
PUT /phrase_lab/_doc/1?refresh=wait_for
{
  "title": "Elasticsearch hỗ trợ tìm kiếm cụm từ",
  "body": "Tìm kiếm toàn văn cần xét vị trí và thứ tự token.",
  "segments": ["tìm kiếm", "toàn văn"],
  "category": "search",
  "published_at": "2026-11-29"
}

PUT /phrase_lab/_doc/2?refresh=wait_for
{
  "title": "Tìm kiếm cụm từ chính xác trong Elasticsearch",
  "body": "Phrase query kiểm tra vị trí của các từ.",
  "segments": ["Elasticsearch", "tìm kiếm cụm từ"],
  "category": "search",
  "published_at": "2026-11-28"
}

PUT /phrase_lab/_doc/3?refresh=wait_for
{
  "title": "Cụm từ tìm kiếm trong Elasticsearch",
  "body": "Các từ xuất hiện đủ nhưng có thể khác thứ tự.",
  "segments": ["cụm từ", "tìm kiếm"],
  "category": "search",
  "published_at": "2026-11-27"
}

PUT /phrase_lab/_doc/4?refresh=wait_for
{
  "title": "Tìm kiếm nhanh trong Elasticsearch",
  "body": "Tối ưu tìm kiếm theo nội dung.",
  "segments": ["tìm kiếm", "nhanh"],
  "category": "performance",
  "published_at": "2026-11-26"
}

PUT /phrase_lab/_doc/5?refresh=wait_for
{
  "title": "Lớp học sinh học lập trình",
  "body": "Học sinh thực hành Java.",
  "segments": ["lớp", "học sinh", "học lập trình"],
  "category": "education",
  "published_at": "2026-11-25"
}

PUT /phrase_lab/_doc/6?refresh=wait_for
{
  "title": "Sinh học là môn khoa học",
  "body": "Sinh học nghiên cứu thế giới sống.",
  "segments": ["sinh học", "khoa học"],
  "category": "science",
  "published_at": "2026-11-24"
}
```

`refresh=wait_for` makes each document searchable after a refresh. With high ingest throughput, you should not force every document to wait for refresh; use bulk operations and a batch refresh strategy instead.

## 5. Lab 2 — Comparing match, AND, and phrase

### 5.1. Default `match` (OR)

```http
GET /phrase_lab/_search
{
  "query": {
    "match": {
      "title": "tìm kiếm cụm từ"
    }
  }
}
```

By default, `match` uses OR: documents with one or more query tokens can be returned. Documents containing "tìm kiếm", "cụm", or "từ" may appear, depending on tokenization and score.

### 5.2. `match` with `operator: and`

```http
GET /phrase_lab/_search
{
  "query": {
    "match": {
      "title": {
        "query": "tìm kiếm cụm từ",
        "operator": "and"
      }
    }
  }
}
```

AND requires all analyzed tokens to be present in the field, but **does not require them to be adjacent or in order**. Document `3` can match if it contains all the tokens, even though their order differs from the query. This filters for all words present, not an exact phrase.

### 5.3. `match_phrase` with Default Slop of 0

```http
GET /phrase_lab/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "tìm kiếm cụm từ"
      }
    }
  }
}
```

Expect documents `1` and `2` because they contain the token sequence `tìm → kiếm → cụm → từ` in consecutive order. Document `3` has the words but starts with `cụm → từ → tìm → kiếm`, so it does not match the exact phrase.

### 5.4. Allowing One Intervening Word

```http
GET /phrase_lab/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "tìm kiếm từ",
        "slop": 1
      }
    }
  }
}
```

Documents `1` or `2` can match because the token `cụm` sits between `kiếm` and `từ`. Retry with `slop: 0` to observe the difference.

### 5.5. Testing Word Order Reversal

```http
GET /phrase_lab/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "học sinh",
        "slop": 0
      }
    }
  }
}
```

Document `5` contains the phrase `học sinh` so it matches; document `6` has `sinh học` in reverse order so it does not match with slop 0.

Try increasing slop:

```http
GET /phrase_lab/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "học sinh",
        "slop": 2
      }
    }
  }
}
```

Document `6` can appear because the two terms are allowed to transpose at a positional cost of 2. This example shows how higher slop can produce semantic false positives: "sinh học" (biology) is a different concept from "học sinh" (student). If business requirements demand precision, keep slop low and evaluate additional phrase/context rules.

### 5.6. Filtering Category Without Affecting Score

```http
GET /phrase_lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match_phrase": {
            "title": {
              "query": "tìm kiếm cụm từ",
              "slop": 0
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "search"
          }
        }
      ]
    }
  }
}
```

`must` contains the phrase query so documents must match it; `filter` restricts the category without participating in relevance scoring. When `must` or `filter` is present, `should` clauses typically act only as optional/boosting signals unless `minimum_should_match` is set. This is an important point when designing queries that combine multiple signals.

## 6. `slop` Is Not Fuzzy Matching or Prefix Search

| Feature | What Does It Relax? | Example |
|---|---|---|
| `slop` in `match_phrase` | Token positions / spacing / order | `quick brown fox` matches `quick fox` with suitable slop |
| `fuzziness` in `match` | Character edit distance within a term | `quik` can match `quick` |
| `prefix` query | Term value starting with a given string | `elas` matches token `elasticsearch` if applicable |
| `match_phrase_prefix` | Last token of the phrase can be a prefix | `"quick bro"` can match `quick brown` |
| `synonym_graph` | Expands a token/phrase into synonyms | `"ai"` ↔ `"trí tuệ nhân tạo"` |
| `intervals` | More complex ordering and distance rules | Token A before B within a distance limit |

### 6.1. `match_phrase_prefix`

When users are typing, the query may still be incomplete:

```http
GET /phrase_lab/_search
{
  "query": {
    "match_phrase_prefix": {
      "title": {
        "query": "tìm kiếm cụm",
        "max_expansions": 20
      }
    }
  }
}
```

The final token `cụm` is used as a prefix under phrase-prefix semantics; `max_expansions` limits the number of expanded terms. This is an option for phrase autocomplete in certain cases, though not the same as a standard phrase query. Overly broad prefix expansion can increase query cost.

### 6.2. When More Complex Rules Are Needed: Intervals Query

The Intervals query describes relationships between terms/phrases such as ordering, distance, nesting, and exclusion. Example:

```http
GET /phrase_lab/_search
{
  "query": {
    "intervals": {
      "title": {
        "all_of": {
          "ordered": true,
          "max_gaps": 1,
          "intervals": [
            {"match": {"query": "tìm kiếm"}},
            {"match": {"query": "cụm từ"}}
          ]
        }
      }
    }
  }
}
```

Interval structures can express more rules than phrase slop, though you must understand how the tokenizer and sub-rules produce intervals. Use `match_phrase` for simple, readable requirements; switch to intervals only when the business case genuinely demands fine-grained control over term relationships.

## 7. Analyzer, search_analyzer, and Token Positions

Phrase queries are only accurate when token positions at index time and query time have compatible semantics.

### 7.1. Index-Time vs. Search-Time Analyzers

```text
Document:
"Elasticsearch hỗ trợ tìm kiếm cụm từ"

Index analyzer:
  elasticsearch@0
  hỗ_trợ@1 (illustrative if using a custom segmenter)
  tìm@2
  kiếm@3
  cụm@4
  từ@5

Query:
"tìm kiếm cụm từ"

Search analyzer:
  tìm@0
  kiếm@1
  cụm@2
  từ@3

Phrase query compares positional relationships across the two token streams.
```

If the index analyzer produces a single token `hỗ_trợ` while the search analyzer produces two tokens `hỗ` and `trợ`, the phrase query may be incompatible. For Vietnamese, generic tokenizers usually split syllables by whitespace; if using a specialized word segmenter, apply the same policy at both index and search time.

Mapping can declare:

```json
{
  "properties": {
    "title": {
      "type": "text",
      "analyzer": "vi_index_analyzer",
      "search_analyzer": "vi_search_analyzer"
    }
  }
}
```

Using different analyzers is possible, but the token/position graphs must be designed to be compatible. Do not change the analyzer of a field that already holds data and expect old documents to be re-analyzed automatically; analysis changes generally require reindexing.

### 7.2. Stopwords and Position Increments

A stopword filter can remove tokens like "và", "là", "của". Removed tokens can leave **positional gaps** because the filter preserves position increments. Example:

```text
Original sentence: "tìm kiếm trong Elasticsearch"

After removing stopword "trong":
  tìm@0, kiếm@1, Elasticsearch@3

A gap at position 2 can still exist.
```

This means a phrase query `"tìm kiếm Elasticsearch"` with slop 0 will not necessarily match the original sentence unless the query analyzer creates the same gap. Inspect both the index analyzer and search analyzer with `_analyze`; do not guess from the displayed text.

If both index and query analyzers handle stopwords consistently, phrase queries can preserve positional semantics. When changing a stopword list, reindex if token positions in the index have changed.

### 7.3. Multi-Word Synonyms and Token Graphs

`synonym_graph` can build a token graph for multi-token synonym phrases. For example, `"ai"` ↔ `"trí tuệ nhân tạo"`. Phrase queries can work with token graphs generated by an appropriate search analyzer. Configure the filter at search time according to the rules, inspect with `_analyze`, and test queries. Do not treat synonym graphs as a substitute for word segmentation or semantic understanding models.

## 8. Text Arrays and `position_increment_gap`

A text field can hold multiple values:

```json
{
  "segments": [
    "tìm kiếm",
    "toàn văn"
  ]
}
```

Elasticsearch inserts a positional gap between array values so phrase queries do not by default join the last word of the first element with the first word of the second element. For text fields, the default `position_increment_gap` is **100**.

Therefore, the query `"kiếm toàn"` typically does not match across the boundary of the two values with `slop: 0`. This is an intentional safeguard: if an array holds independent paragraphs, phrases should not accidentally bridge them into a single sentence.

The gap can be customized in the mapping:

```json
{
  "properties": {
    "segments": {
      "type": "text",
      "position_increment_gap": 100
    }
  }
}
```

- A large gap makes it harder for phrase queries to cross array boundaries.
- A small gap makes it easier for phrase queries to connect separate values.
- Setting the gap to 0 can make the last word of one element and the first word of the next appear adjacent; only do this when it is genuinely one text stream split for storage purposes.
- Sufficiently large `slop` can bridge the gap; therefore, avoid wide slop on array fields if you do not want phrases matching across values.

If array entries are independent titles/paragraphs, keep the default gap or model separate fields according to business semantics.

## 9. Phrase Queries Require Positions in the Inverted Index

`text` mappings default to `index_options: positions`, which stores token positions. However, if a field is configured with `index_options: docs` or `freqs`, positional data is no longer available for phrase queries.

Example mapping unsuitable for phrases:

```http
PUT /no_positions_lab
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "index_options": "docs"
      }
    }
  }
}
```

Common `index_options` levels:

| Value | Stored Index Information | Phrase Query |
|---|---|---|
| `docs` | Document IDs | No positions |
| `freqs` | Document IDs and term frequency | No positions |
| `positions` | Document IDs, frequency, and positions | Yes |
| `offsets` | Positions plus character offsets | Yes; additionally useful for certain highlighting |

On a field indexed without positions, a phrase query may throw an error stating that the field was indexed without position data. You cannot enable positions on already-indexed data and automatically recover the missing data by updating the mapping; you must create a new index with `index_options: positions` and reindex.

`term_vector` is not required to run `match_phrase`. Term vectors can be useful for certain analysis/highlighting tasks, whereas positions in the inverted index are the core requirement for phrase queries.

## 10. Relevance Scoring and Combining Queries

Phrase queries are not just true/false filters; they participate in relevance scoring. Documents matching the exact phrase can be prioritized over documents that merely contain scattered terms.

### 10.1. Using a Phrase as a Boosting Signal

For example, returning results matching the words while boosting titles containing the exact phrase:

```http
GET /phrase_lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "tìm kiếm cụm từ",
              "operator": "and"
            }
          }
        }
      ],
      "should": [
        {
          "match_phrase": {
            "title": {
              "query": "tìm kiếm cụm từ",
              "slop": 0,
              "boost": 4
            }
          }
        }
      ]
    }
  }
}
```

In this structure:

- `must` requires all tokens to be present.
- `should` rewards documents when the tokens form the exact phrase.
- `boost` adjusts the score contribution, rather than guaranteeing an absolute ordering.

If `must` or `filter` is present in a bool query, `should` is optional by default when `minimum_should_match` is unset. This is why `should` is used for boosting without accidentally excluding documents that only satisfy `must`.

### 10.2. Using a Phrase as a Mandatory Condition

```http
GET /phrase_lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match_phrase": {
            "title": {
              "query": "tìm kiếm cụm từ",
              "slop": 0
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "search"
          }
        }
      ]
    }
  }
}
```

This narrows the results, though it may miss documents with phrasing variations or intervening words. Clarify whether users want an **exact phrase appearance** or simply **relevant content**.

### 10.3. Highlighting Phrase Matches

```http
GET /phrase_lab/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "tìm kiếm cụm từ",
        "slop": 0
      }
    }
  },
  "highlight": {
    "fields": {
      "title": {}
    }
  }
}
```

Highlighting displays relevant text snippets according to highlighter configuration. It is not proof that the entire document contains only that exact phrase; highlighters have their own rules and may need fragment size / number of fragments adjusted for long fields.

## 11. Performance and Slop Selection Strategy

Phrase queries must inspect positions of multiple terms and can be more expensive than a simple term query. Cost depends on field length, term frequency, token popularity, slop, shard count, candidate document count, and analyzer.

Some guiding principles:

1. Use the smallest slop that satisfies user requirements; the default of 0 is the clear choice for exact phrases.
2. Do not set very high slop for all queries; common terms can generate many phrase candidates.
3. Filter using `bool.filter` on keyword/date fields when possible to narrow the document scope before ranking.
4. Prefer title or short fields for phrase boosts if targeting names/product titles; phrase queries on very long body fields can be costlier.
5. Enforce query length and response size limits in the application API.
6. Measure p50/p95/p99 latency, timeouts, and rejections under production-like workloads.
7. Use `_profile` to understand expensive query parts, keeping in mind profiling has overhead.
8. Do not replace phrase queries with wildcard/regexp when the requirement is simply word order.

### 11.1. When to Use `intervals` Instead of Large Slop?

If the requirement is "A appears before B", "phrase X within 3 positions of phrase Y", or "contains term A without term C in between", an intervals query expresses intent more clearly than a broad general slop. It avoids expanding all phrase permutations when only a specific relationship is permitted.

### 11.2. Checking Scoring with `_explain`

```http
GET /phrase_lab/_explain/1
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "tìm kiếm cụm từ",
        "slop": 0
      }
    }
  }
}
```

`_explain` returns why a document matched or did not match and its score components. Use it to compare documents with exact phrases against those matching only individual terms.

### 11.3. Using `_profile` When Query Analysis Is Needed

```http
GET /phrase_lab/_search
{
  "profile": true,
  "query": {
    "match_phrase": {
      "title": {
        "query": "tìm kiếm cụm từ",
        "slop": 1
      }
    }
  }
}
```

Profile shows the breakdown of query execution on shards. Do not enable profiling permanently on every user request; it adds overhead and large outputs. Use it only in staging or controlled investigations.

## 12. Java and Spring Data Elasticsearch Integration

### 12.1. Elasticsearch Java API Client

A Java example with a configured `ElasticsearchClient`:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;

SearchResponse<Article> response = client.search(
    s -> s.index("phrase_lab")
          .query(q -> q.matchPhrase(mp -> mp
              .field("title")
              .query("tìm kiếm cụm từ")
              .slop(1))),
    Article.class
);

// Article is the DTO corresponding to _source.
// Iterate over response.hits().hits() to get source and score.
```

`slop(1)` is set on the MatchPhrase query builder. Specific builder structures and metadata retrieval may vary across Java API Client versions; compile against your project's dependency version. The example assumes the client, TLS, and credentials are already configured.

### 12.2. Spring Data Elasticsearch

Spring Data Elasticsearch can build native queries via `ElasticsearchOperations`/`NativeQuery` depending on the release train. If the DSL API version lacks the exact builder needed, construct a native query or call the Java API Client directly. Equivalent query JSON:

```json
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "tìm kiếm cụm từ",
        "slop": 1
      }
    }
  }
}
```

Do not hard-code arbitrary slop in repositories for every screen. Configure it per use case: exact product title phrases use slop 0; sentence search in body allowing one intervening word uses slop 1; semantic search should not rely solely on phrases.

### 12.3. API Contract and Query Safeguards

The backend should control:

- Allowed queryable fields, never letting clients arbitrarily choose internal fields.
- Limits on query length, token count, and maximum slop per use case.
- Index/tenant access permissions and mandatory user-scoped filters.
- Timeout, `track_total_hits`, page size, and response fields.
- Logging query templates and latency, while avoiding logging sensitive search content.
- Distinguishing malformed phrase queries from zero results and cluster errors.

## 13. Common Issues and Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `match_phrase` fails despite all words being visible | Words are not adjacent, out of order, or analyzer produces different tokens | Run `_analyze` on both document and query |
| `slop: 1` still does not match reversed order | Transposing two terms has a positional cost of 2 | Try slop 2 and verify whether business logic accepts reversed order |
| Phrase matches too many documents | High slop, common terms, or query analyzer strips tokens | Lower slop, check positions/stopwords, and test precision |
| `match` AND returns non-phrase results | AND only requires all tokens, not order/adjacency | Use `match_phrase` |
| `match_phrase` reports field lacks positions | Field was indexed with `index_options: docs` or `freqs` | Create a new index with `positions` and reindex |
| Phrase query bridges two array values | Slop is large enough to cross `position_increment_gap` | Check mapping gap and reduce slop / change model |
| Stopword removal breaks phrase | Index/search analyzer position increments differ | Inspect tokens and positions via `_analyze` |
| Multi-word synonyms fail to match | Token graph / synonym rule / analyzer incompatibility | Check `synonym_graph` and search analyzer |
| Typo query fails even with high slop | Slop only shifts positions, not characters | Consider separate limited fuzzy matching |
| Phrase prefix is too slow | Last prefix expands to too many terms | Reduce `max_expansions`, design dedicated autocomplete |
| Score does not prioritize phrase as expected | Low/high boost, BM25, and corpus effects | Use `_explain`, relevance label sets, and tuning |
| Mapping updated with positions yet phrase still errors | Old documents were indexed under the prior mapping | Create a new index and reindex |

### 13.1. Short Debugging Workflow

1. Inspect the actual mapping: `GET /{index}/_mapping`.
2. Run `_analyze` using the field's exact analyzer.
3. Compare tokens and positions of the source sentence against the query.
4. Check whether `index_options` stores positions.
5. Check stopwords, synonyms, array gaps, and the search analyzer.
6. Start at slop 0; increase in small increments and observe newly appearing documents.
7. Use `_explain` to inspect scoring; use `profile` if cost analysis is required.
8. Re-evaluate precision/recall before changing production defaults.

## 14. Self-Check Questions

**Question 1.** Does `match` with `operator: and` guarantee tokens appear in exact order and adjacent?  
*Answer:* No. It requires all tokens to be present, without checking phrase relationships.

**Question 2.** What is the default `slop` value of `match_phrase`?  
*Answer:* 0, meaning the phrase matches exact positions/order.

**Question 3.** What is the minimum slop needed for query `quick fox` to match document `quick brown fox` in a simple example?  
*Answer:* 1, because there is one intervening token position.

**Question 4.** Why does query `quick fox` need slop 2 to match `fox quick`?  
*Answer:* Transposing two adjacent terms incurs a positional cost of 2.

**Question 5.** Does slop fix a typo like `quik` into `quick`?  
*Answer:* No. Slop controls token positions; typo tolerance is a separate concern.

**Question 6.** Why does `match_phrase` require positions?  
*Answer:* It must know token order and spacing within the document.

**Question 7.** What is the default `position_increment_gap` between values in a text array?  
*Answer:* 100; this prevents ordinary phrase queries from joining independent array elements.

**Question 8.** What can affect a phrase query on a `text` field with a stopword filter?  
*Answer:* Removed tokens can leave position gaps; index and search analyzers must be compatible.

**Question 9.** When should `match_phrase_prefix` be used?  
*Answer:* When the final token of a phrase is incomplete, such as in autocomplete.

**Question 10.** If a field was indexed with `index_options: docs`, can positions be enabled simply by updating the mapping?  
*Answer:* Old positions cannot be recovered; a new index with positions and reindexing are required.

**Question 11.** Is a `should` phrase boost in a bool query always required to match?  
*Answer:* No if `must`/`filter` are already present; by default it typically only boosts the score unless `minimum_should_match` is set.

**Question 12.** When more complex ordering/spacing rules are needed beyond a phrase slop, which query should be considered?  
*Answer:* The Intervals query.

## 15. Official References

1. [Match phrase query — Elasticsearch Query DSL](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query-phrase).
2. [Match query — operator, analyzer, and minimum_should_match](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query).
3. [Match phrase prefix query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query-phrase-prefix).
4. [Intervals query — term position rules](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-intervals-query).
5. [Index options — docs, freqs, positions, offsets](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/index-options).
6. [Position increment gap in text field mapping](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/position-increment-gap).
7. [Analyzer — char filter, tokenizer, token filter pipeline](https://www.elastic.co/docs/reference/text-analysis/analyzer).
8. [Analyze API — inspect tokens and positions](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze).
9. [Stop token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-stop-tokenfilter).
10. [Synonym graph token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-synonym-graph-tokenfilter).
11. [Boolean query — must, should, filter, minimum_should_match](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query).
12. [Highlighting search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/highlighting).
13. [Explain API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-explain).
14. [Search profile](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile).
15. [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java).
16. [Spring Data Elasticsearch Reference](https://docs.spring.io/spring-data/elasticsearch/reference/).

Elastic documents under `/docs/reference` generally reflect current releases. During implementation, always verify against your actual cluster version and Java/Spring Data release train; token positions and phrase query results should be verified against your application's data.

## 16. Cleaning Up Lab Data

Delete the indexes only after completing practice in your isolated lab environment:

```http
DELETE /phrase_lab
DELETE /no_positions_lab
```

These commands delete the indexes along with all their documents. Never run them against production indexes or shared data.
