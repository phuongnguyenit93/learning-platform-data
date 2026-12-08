# Span queries and Intervals queries for positional word relationships

## Lesson objectives

In the **Compound Queries** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, merely finding all keywords anywhere in a document is sometimes not enough. Users may require words to appear close together, in exact order, near the beginning of the text, or without a specific term intervening. These requirements rely on **token position** information stored in the index.

Elasticsearch provides two query families dedicated to positional relationships:

- **Span queries** are low-level queries that combine terms/spans to express position, distance, and containment relationships.
- **Intervals query** is a higher-level way to describe positional rules, combining match conditions, ordering, distance, alternatives, and relational filters.

After this lesson, you will be able to:

1. Explain why Span and Intervals queries require fields with position data (*positions*).
2. Distinguish finding multiple terms from finding terms in a specific positional relationship.
3. Use `span_term`, `span_near`, `span_first`, `span_not`, `span_or`, and `span_multi`.
4. Use `intervals.match`, `all_of`, `any_of`, and relational filters to express readable positional queries.
5. Distinguish `slop` in Span Near from `max_gaps` in Intervals.
6. Verify token positions using `_analyze`, inspect mappings, and compare results against a reference dataset.
7. Choose the right tool for phrase search, proximity search, ordered terms, and linguistic constraints in Java/Spring Data Elasticsearch applications.

This lesson uses the REST API in Kibana Dev Tools. Exact syntax and rewrite capabilities may vary by version; run examples on a lab index with controlled mappings.

## 1. Why do word positions matter?

Suppose a user searches for the two words `quick` and `fox`. Many documents contain both words:

- `quick brown fox jumps`
- `fox quick brown jumps`
- `quick brown agile fox`
- `quick brown dog and fox`

If you only combine two term conditions with `bool`, every document containing both terms can match, even if the words sit far apart or appear in reverse order.

Search requirements can be more specific:

- "quick" must precede "fox".
- The two words can be separated by at most one token.
- "quick" must appear within the first few positions.
- The phrase "quick fox" must not have the word "red" in between.
- "quick" or its synonym "fast" must appear near "fox".

These requirements describe not just **term presence**, but **relative positions between terms**.

### 1.1. Words are indexed along with positions

With the standard analyzer, the string:

```text
quick brown fox jumps
```

conceptually produces the token stream:

| Token | Position |
|---|---:|
| `quick` | 0 |
| `brown` | 1 |
| `fox` | 2 |
| `jumps` | 3 |

Positions typically start at 0 in simple examples. Token filters can alter position increments, introduce position gaps, or generate branching tokens; therefore, always verify with `_analyze` when using complex analyzers.

Another document:

```text
fox quick brown jumps
```

has positions:

| Token | Position |
|---|---:|
| `fox` | 0 |
| `quick` | 1 |
| `brown` | 2 |
| `jumps` | 3 |

Both documents contain `quick` and `fox`, yet their ordering differs. Span/Intervals queries can capture that difference.

### 1.2. Positions differ from offsets

- **Position** represents the logical index of a token in the token sequence, used for phrase/proximity queries.
- **Offset** represents character start/end positions in the source text, useful for highlighting and certain text-processing operations.

Span and Intervals rely primarily on **positions**. Enabling offsets or storing term vector offsets alone does not replace having positions indexed in postings.

## 2. Mapping prerequisite: the field must store positions

### 2.1. Text fields store positions by default

For regular `text` fields, Elasticsearch indexes the position information needed for phrase/proximity queries by default. A mapping can be declared as:

```json
{
  "properties": {
    "body": {
      "type": "text",
      "analyzer": "standard"
    }
  }
}
```

The `body` field supports Span and Intervals queries.

### 2.2. `index_options` controls positional query capability

The `index_options` property controls what information is stored in postings. For `text` fields, common levels include:

| Value | Primary information stored | Supports positional Span/Intervals? |
|---|---|---|
| `docs` | Only document IDs containing the term | No positions |
| `freqs` | Document IDs and term frequencies | No positions |
| `positions` | Document IDs, frequencies, and term positions | **Yes** |
| `offsets` | Adds character offsets as well | Has both positions and offsets |

If a mapping deliberately sets `index_options: docs` or `freqs`, queries requiring positions may fail with an error because the field lacks position data. For standard `text` fields, keep the default `positions` unless storage optimization is benchmarked and justified.

Example mapping unsuitable for Span/Intervals:

```json
{
  "properties": {
    "body_without_positions": {
      "type": "text",
      "index_options": "docs"
    }
  }
}
```

Do not use this field for proximity queries. Changing `index_options` on an already indexed field generally requires creating a new index and reindexing to rebuild postings with position information.

### 2.3. Keyword fields are not a default choice for proximity

A `keyword` field is typically suited for exact matching, sorting, and aggregations. It does not tokenize strings into positional tokens like an analyzed `text` field; therefore, do not choose `keyword` for word-level Span/Intervals queries.

If an application needs both full-text search and exact match, use a multi-field:

```json
{
  "title": {
    "type": "text",
    "fields": {
      "keyword": {
        "type": "keyword"
      }
    }
  }
}
```

Use `title` for positional queries; use `title.keyword` for exact values, sorting, or aggregations. Do not run Span queries on the `keyword` subfield expecting it to understand individual words in a sentence.

## 3. Two query families: Span and Intervals

### 3.1. Span queries

Span queries are a low-level family built from span clauses. Each span represents a term or a positional range. Other queries combine these spans to express relationships:

- `span_term`: a specific term.
- `span_near`: multiple spans close to each other, optionally requiring order.
- `span_first`: a span that must occur near the beginning within a position limit.
- `span_not`: excludes spans having a positional relationship with a forbidden span.
- `span_or`: one of multiple spans can match.
- `span_multi`: wraps a multi-term query such as prefix/wildcard/regexp as a span.
- `span_containing` and `span_within`: express containment relationships between spans.

Span queries offer fine-grained control, though the DSL can be verbose and requires understanding exact terms and positions.

### 3.2. Intervals query

Intervals queries describe positional rules in a more readable structure:

- `match`: matches an analyzed string with optional distance and ordering constraints.
- `all_of`: all child intervals must appear following positional rules.
- `any_of`: any one of the child intervals can match.
- `prefix`, `wildcard`, or `fuzzy`: creates intervals from supported term-expansion rules.
- `filter`: constrains intervals using relations such as before/after, containing/contained_by, or overlapping.

Intervals fit when rules have many components and should read like business specifications. It also handles multi-word tokens and complex relations without assembling excessive span clauses manually.

### 3.3. Quick comparison

| Criterion | Span queries | Intervals query |
|---|---|---|
| Abstraction level | Low-level, composes span clauses | Higher-level, describes interval rules |
| Term input | Usually specifies already-indexed terms | `match` can analyze strings via an analyzer |
| Distance | `span_near.slop` | `match.max_gaps` or `all_of.max_gaps` |
| Order | `in_order` | `ordered` |
| Combining alternatives | `span_or` | `any_of` |
| Multi-word phrases | Assemble span clauses and manage positions | `match`/`all_of` can express directly |
| Spatial/positional relations | `span_not`, `span_containing`, `span_within` | `filter` with `containing`/`contained_by`/`before`/`after`/`overlapping` |
| When suitable | Need granular term/span-level control | Need readable positional DSL and composable rules |

Both families can solve some of the same problems, yet **not every `slop`/`max_gaps` configuration or token graph behaves identically**. Verify against a real dataset, especially when analyzers involve synonyms, stopwords, or token graphs.

## 4. Span Term: matching a single term at the positional level

### 4.1. Syntax

```http
GET /articles/_search
{
  "query": {
    "span_term": {
      "body": "quick"
    }
  }
}
```

`span_term` looks up an already-indexed term in the field. It is a term-level query and does not run the analyzer on the query string like `match` does.

If the analyzer lowercased `"Quick"` into `"quick"`, the `span_term` value must be `quick`. If the analyzer performs accent folding or stemming, you must supply the post-analysis term.

### 4.2. Verify terms before writing span queries

Use the Analyze API:

```http
POST /articles/_analyze
{
  "field": "body",
  "text": "Quick brown fox"
}
```

Inspect `tokens[].token` and `tokens[].position`. If tokens differ from expectations, adjust the span query values or the analyzer/mapping.

### 4.3. Span Term is a building block

By itself, `span_term` only identifies a single term. It does not express relationships across multiple words. To express "quick near fox", combine two `span_term` clauses using `span_near`.

## 5. Span Near: terms close to each other

### 5.1. Syntax

```http
GET /articles/_search
{
  "query": {
    "span_near": {
      "clauses": [
        { "span_term": { "body": "quick" } },
        { "span_term": { "body": "fox" } }
      ],
      "slop": 1,
      "in_order": true
    }
  }
}
```

Meaning:

- `clauses`: spans to combine.
- `slop`: maximum positional distance allowed between spans according to Span Near semantics.
- `in_order: true`: spans must appear in the exact declared order.
- `in_order: false`: order is not enforced, though distance is still constrained by `slop`.

For the two terms `quick` and `fox`, `slop: 1` allows one unmatched token position between them in simple cases.

### 5.2. Comparing order

Text:

```text
quick brown fox
fox quick brown
```

With query `quick` then `fox`:

- `in_order: true` matches when `quick` precedes `fox`.
- `in_order: false` also allows `fox` before `quick` if the distance satisfies `slop`.

This is the difference between ordered phrase proximity and unordered co-occurrence within a window.

### 5.3. Distance 0 and distance 1

Given text:

```text
quick fox
quick brown fox
quick brown agile fox
```

- `slop: 0` requires the two spans to be adjacent in the two-term example.
- `slop: 1` allows one unmatched position between them.
- `slop: 2` allows a wider gap.

With multiple span clauses, `slop` applies to the overall positional relationship among spans; do not estimate gaps by naive addition when there are many terms, reversed orders, or token graphs. Build a small test fixture and run the query to confirm exact behavior.

### 5.4. Span Near vs. Match Phrase

`match_phrase` is usually simpler when searching for a phrase analyzed by an analyzer:

```http
GET /articles/_search
{
  "query": {
    "match_phrase": {
      "body": {
        "query": "quick fox",
        "slop": 1
      }
    }
  }
}
```

`span_near` fits when you want to specify individual span terms explicitly and compose them with positional rules. `match_phrase` fits when the input is a text string to be tokenized by an analyzer.

Do not assume the two queries yield identical results in every case; analyzers, synonym graphs, stopwords, and position increments can cause differences.

## 6. Span First: restricting position to the start

`span_first` requires the matching span to end before a specified position limit.

```http
GET /articles/_search
{
  "query": {
    "span_first": {
      "match": {
        "span_term": {
          "body": "quick"
        }
      },
      "end": 3
    }
  }
}
```

This example finds the span `quick` at the beginning of the field, before position limit `3` per Span First rules.

Applications can use this idea when:

- A keyword must appear early in a title or introduction.
- A term must appear in the opening section of a text field.
- A span query must be confined to an opening segment modeled by token positions.

**The limit is a token position, not a character count.** `end: 3` does not mean the first three characters or the first three visible words after punctuation stripping. The analyzer determines actual tokens and positions.

If positional control corresponds to structural sections, consider splitting content into separate fields (e.g., `title`, `summary`, `body`) rather than relying on a fragile position threshold.

## 7. Span Not: excluding spans by positional relationship

`span_not` combines an allowed span (`include`) and an exclusion span (`exclude`). It drops `include` spans that overlap with or fall within the configured `pre`/`post` window around an `exclude` span.

Example:

```http
GET /articles/_search
{
  "query": {
    "span_not": {
      "include": {
        "span_near": {
          "clauses": [
            { "span_term": { "body": "quick" } },
            { "span_term": { "body": "fox" } }
          ],
          "slop": 2,
          "in_order": true
        }
      },
      "exclude": {
        "span_term": {
          "body": "red"
        }
      },
      "pre": 0,
      "post": 0
    }
  }
}
```

Idea: find ordered `quick`–`fox` spans close together, while excluding spans where the term `red` overlaps the evaluated range. In `quick red fox`, `red` sits between the two terms, so that span is excluded.

`pre` and `post` expand the exclusion zone by a number of positions before/after the exclude span. For instance, increasing `post` excludes `include` spans where the `exclude` term appears within that trailing range. Test small values against fixtures with known positions; do not guess solely from surface word order.

**Distinction from `bool.must_not`:** `bool.must_not` excludes an entire document if the sub-query matches anywhere in the document; `span_not` excludes spans by positional overlap inside the field. The two mechanisms operate at different scopes.

## 8. Span Or: any one of multiple spans can match

`span_or` combines multiple span clauses with OR logic:

```http
GET /articles/_search
{
  "query": {
    "span_or": {
      "clauses": [
        { "span_term": { "body": "quick" } },
        { "span_term": { "body": "fast" } }
      ]
    }
  }
}
```

This query finds documents containing either `quick` or `fast`. It is useful when combining known terms that need to participate as a span clause inside a larger positional query.

If the goal is simply matching one of multiple terms without positional constraints, `terms` or `bool.should` can be simpler. Use `span_or` when the result must feed further into a Span query structure.

## 9. Span Multi: bringing prefix/wildcard into Span queries

`span_multi` wraps a multi-term query so its matches can act as a span.

Prefix example:

```http
GET /articles/_search
{
  "query": {
    "span_multi": {
      "match": {
        "prefix": {
          "body": "qui"
        }
      }
    }
  }
}
```

The query can match terms starting with `qui`, such as `quick`. Once wrapped, that span can participate in `span_near` or other span queries.

Example combining prefix with `fox`:

```http
GET /articles/_search
{
  "query": {
    "span_near": {
      "clauses": [
        {
          "span_multi": {
            "match": {
              "prefix": {
                "body": "qui"
              }
            }
          }
        },
        {
          "span_term": {
            "body": "fox"
          }
        }
      ],
      "slop": 1,
      "in_order": true
    }
  }
}
```

Some multi-term queries can expand into a huge number of terms. Broad prefixes/wildcards make queries heavy; avoid very short prefixes and benchmark performance. Rewrite behavior for individual multi-term queries may be constrained by query type and version.

## 10. Containment relations: Span Containing and Span Within

Beyond proximity, Span queries can express one span lying inside another span.

- `span_containing` finds a larger span that contains a smaller span.
- `span_within` finds a smaller span contained inside a larger span.

Conceptual structure:

```json
{
  "span_containing": {
    "big": {
      "span_near": {
        "clauses": [
          { "span_term": { "body": "quick" } },
          { "span_term": { "body": "fox" } }
        ],
        "slop": 3,
        "in_order": true
      }
    },
    "little": {
      "span_term": {
        "body": "brown"
      }
    }
  }
}
```

Meaning: find a large `quick`–`fox` span containing the span term `brown`. This query is helpful when confirming a term occurs within a positional window bounded by other terms.

The keys `big` and `little` denote the roles of the two spans in the relation, not field names. When building complex queries, sketch the span positions of a sample sentence before writing the DSL.

## 11. Intervals Query: higher-level positional rule descriptions

### 11.1. Match rule

Intervals `match` takes a query string and can specify distance and ordering limits:

```http
GET /articles/_search
{
  "query": {
    "intervals": {
      "body": {
        "match": {
          "query": "quick fox",
          "max_gaps": 1,
          "ordered": true
        }
      }
    }
  }
}
```

Explanation:

- `body` is the target field.
- `query` is the string analyzed by the field's appropriate analyzer unless another analyzer is specified.
- `max_gaps` limits how many unmatched positions are allowed between terms in the interval.
- `ordered: true` requires terms to appear in query order.

With simple data in this lesson, the query finds `quick` before `fox` allowing at most one token in between. `max_gaps: 0` is used when terms must be adjacent in position.

### 11.2. Specifying an analyzer

You can specify an analyzer in the `match` rule when the query needs analysis different from the field's default search analyzer:

```json
{
  "intervals": {
    "body": {
      "match": {
        "query": "quick fox",
        "analyzer": "standard",
        "max_gaps": 1,
        "ordered": true
      }
    }
  }
}
```

The analyzer must exist and be compatible with how terms were indexed. If the query analyzer emits tokens differing from the index analyzer, the query may fail to match even when text looks identical.

### 11.3. All Of: every child interval must appear

`all_of` requires all child intervals to match and lets you control gaps and ordering:

```http
GET /articles/_search
{
  "query": {
    "intervals": {
      "body": {
        "all_of": {
          "intervals": [
            { "match": { "query": "quick" } },
            { "match": { "query": "fox" } }
          ],
          "max_gaps": 1,
          "ordered": true
        }
      }
    }
  }
}
```

It expresses "both `quick` and `fox` must appear, `quick` before `fox`, separated by at most one unmatched position" in this simple two-term example.

Difference from a bool filter: `bool` requires a document to have both terms without preserving positional relationships; `all_of` treats them as intervals and enforces order/gap rules.

### 11.4. Any Of: one of the child intervals

`any_of` allows any one of its child rules to match:

```http
GET /articles/_search
{
  "query": {
    "intervals": {
      "body": {
        "any_of": {
          "intervals": [
            { "match": { "query": "quick fox", "max_gaps": 1, "ordered": true } },
            { "match": { "query": "fast fox", "max_gaps": 1, "ordered": true } }
          ]
        }
      }
    }
  }
}
```

The query finds `quick` near `fox` or `fast` near `fox` in order. This is useful for expressing wording variants inside a single positional query structure.

If the list of variants is large or represents synonyms, consider an appropriate synonym analyzer. However, when ordering and distance are core requirements, test token graphs and real Intervals queries carefully.

### 11.5. Filtering by interval relationships

Intervals queries can filter an interval based on its relation to another interval. For example, match interval `fox` only when it sits inside a larger interval matching `quick brown fox jumps`:

```http
GET /articles/_search
{
  "query": {
    "intervals": {
      "body": {
        "filter": {
          "filter": {
            "match": {
              "query": "fox"
            }
          },
          "contained_by": {
            "match": {
              "query": "quick brown fox jumps"
            }
          }
        }
      }
    }
  }
}
```

Supported filter relations include:

| Relation | Conceptual meaning |
|---|---|
| `before` | Filtered interval occurs before reference interval |
| `after` | Filtered interval occurs after reference interval |
| `containing` | Filtered interval contains reference interval |
| `contained_by` | Filtered interval is contained within reference interval |
| `overlapping` | The two intervals share overlapping positions |
| `not_overlapping` | The two intervals do not overlap |
| `not_containing` / `not_contained_by` | Corresponding negated relations |

Relations must be placed inside a `filter` structure matching your version's Intervals syntax. When using complex filters, check requests with the Validate API and run against sample sentences with known positions.

### 11.6. Prefix, wildcard, and fuzzy intervals

Intervals supports rules to generate intervals from term variations, such as `prefix`:

```json
{
  "intervals": {
    "body": {
      "prefix": {
        "prefix": "qui"
      }
    }
  }
}
```

Or `wildcard`:

```json
{
  "intervals": {
    "body": {
      "wildcard": {
        "pattern": "qui*"
      }
    }
  }
}
```

These rules broaden term matching at the expense of evaluating more terms. For broad patterns like `*ing` or very short prefixes, constrain inputs and benchmark. Do not confuse wildcard intervals with substring searches across raw source text.

## 12. Comparing `slop` and `max_gaps`

Both parameters govern distance, yet they belong to two different query models:

| Aspect | Span Near | Intervals Match/All Of |
|---|---|---|
| Parameter | `slop` | `max_gaps` |
| Order | `in_order` | `ordered` |
| Input | Span clauses | Interval rules; can analyze query text |
| Description | Maximum positional distance across spans per Span Near semantics | Maximum unmatched positions allowed between intervals |
| Multiple terms | Assemble span clauses as needed | Use `match`/`all_of` to describe sequences or groups |
| Verification | Span query on known positions | Intervals query with same fixture and expected IDs |

For two simple terms with an analyzer that does not emit token graphs, you can construct two queries targeting similar goals. However, do not claim `slop: 1` is always identical to `max_gaps: 1` in all complex situations.

In particular, with multiple clauses, reversed order, stopwords, multi-token synonyms, or position increments, the semantics of the two query families can diverge. Use test suites to verify the right configuration.

## 13. Hands-on lab: building a dataset to test positional relationships

This lab uses the Kibana Dev Tools Console. Dedicated index: `es-lab-positional-007`. Check before creating:

```http
HEAD /es-lab-positional-007
```

If the index exists, pick another unused name and update it consistently across all requests. Do not delete external data.

### 13.1. Mapping

```http
PUT /es-lab-positional-007
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "doc_type": {
        "type": "keyword"
      },
      "body": {
        "type": "text",
        "analyzer": "standard"
      },
      "body_no_positions": {
        "type": "text",
        "index_options": "docs"
      }
    }
  }
}
```

The `body` field uses the `standard` analyzer and stores positions by default. `body_no_positions` deliberately disables positions to demonstrate a field unsuitable for Span/Intervals.

### 13.2. Ingest nine reference documents

```http
POST /es-lab-positional-007/_bulk
{"index":{"_id":"d01"}}
{"doc_type":"ordered-one-gap","body":"quick brown fox jumps","body_no_positions":"quick brown fox jumps"}
{"index":{"_id":"d02"}}
{"doc_type":"ordered-one-gap","body":"quick red fox jumps","body_no_positions":"quick red fox jumps"}
{"index":{"_id":"d03"}}
{"doc_type":"reversed","body":"fox quick brown jumps","body_no_positions":"fox quick brown jumps"}
{"index":{"_id":"d04"}}
{"doc_type":"ordered-two-gaps","body":"quick brown agile fox","body_no_positions":"quick brown agile fox"}
{"index":{"_id":"d05"}}
{"doc_type":"leading-token","body":"the quick brown fox","body_no_positions":"the quick brown fox"}
{"index":{"_id":"d06"}}
{"doc_type":"far-apart","body":"quick brown dog and fox","body_no_positions":"quick brown dog and fox"}
{"index":{"_id":"d07"}}
{"doc_type":"repeated-term","body":"quick brown fox is quick","body_no_positions":"quick brown fox is quick"}
{"index":{"_id":"d08"}}
{"doc_type":"alternative-term","body":"fast brown fox jumps","body_no_positions":"fast brown fox jumps"}
{"index":{"_id":"d09"}}
{"doc_type":"adjacent","body":"quick fox jumps","body_no_positions":"quick fox jumps"}

```

The Bulk API uses NDJSON: each action line pairs with a document line, and the payload ends with a newline. Check `errors: false` and each item in `items`; HTTP 200 does not guarantee all nine operations succeeded.

Refresh so Search sees the fixtures:

```http
POST /es-lab-positional-007/_refresh
GET /es-lab-positional-007/_count
```

Expect `count: 9`. If the count differs, resolve ingest errors before comparing results.

### 13.3. Inspect positions with the Analyze API

```http
POST /es-lab-positional-007/_analyze
{
  "field": "body",
  "text": "quick brown fox jumps"
}
```

Expected output:

| Token | Position |
|---|---:|
| `quick` | 0 |
| `brown` | 1 |
| `fox` | 2 |
| `jumps` | 3 |

Check the reversed sentence:

```http
POST /es-lab-positional-007/_analyze
{
  "field": "body",
  "text": "fox quick brown jumps"
}
```

`fox` is at position 0, `quick` at position 1. This fixture verifies `in_order` and `ordered`.

### 13.4. T01 — Span Near: quick before fox, at most one gap

```http
POST /es-lab-positional-007/_search
{
  "size": 20,
  "_source": ["doc_type", "body"],
  "query": {
    "span_near": {
      "clauses": [
        { "span_term": { "body": "quick" } },
        { "span_term": { "body": "fox" } }
      ],
      "slop": 1,
      "in_order": true
    }
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

Expected IDs: **`d01`, `d02`, `d05`, `d07`, `d09`**.

Explanation:

- `d01`: `quick` 0, `fox` 2, one token between them.
- `d02`: `quick` 0, `fox` 2, one token between them.
- `d05`: `quick` 1, `fox` 3, one token between them.
- `d07`: `quick` 0, `fox` 2, one token between them.
- `d09`: `quick` 0, `fox` 1, adjacent terms.
- `d03` is excluded because `fox` precedes `quick`.
- `d04` is excluded because two tokens sit between `quick` and `fox`.
- `d06` is excluded because the two terms are farther apart than the limit.
- `d08` does not contain `quick`.

### 13.5. T02 — Span Near without ordering requirement

```http
POST /es-lab-positional-007/_search
{
  "size": 20,
  "_source": ["doc_type", "body"],
  "query": {
    "span_near": {
      "clauses": [
        { "span_term": { "body": "quick" } },
        { "span_term": { "body": "fox" } }
      ],
      "slop": 1,
      "in_order": false
    }
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

Expected IDs: **`d01`, `d02`, `d03`, `d05`, `d07`, `d09`**. Compared to T01, `d03` is added because the two terms are close together even though they appear in reversed order.

### 13.6. T03 — Span Near with slop 0

```http
POST /es-lab-positional-007/_search
{
  "size": 20,
  "_source": ["doc_type", "body"],
  "query": {
    "span_near": {
      "clauses": [
        { "span_term": { "body": "quick" } },
        { "span_term": { "body": "fox" } }
      ],
      "slop": 0,
      "in_order": true
    }
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

Expected IDs: **`d09`** — the only document in the fixture with the two terms adjacent in exact order.

### 13.7. T04 — Intervals Match matching T01's goal

```http
POST /es-lab-positional-007/_search
{
  "size": 20,
  "_source": ["doc_type", "body"],
  "query": {
    "intervals": {
      "body": {
        "match": {
          "query": "quick fox",
          "max_gaps": 1,
          "ordered": true
        }
      }
    }
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

Expected IDs in this simple fixture: **`d01`, `d02`, `d05`, `d07`, `d09`**. This tests an equivalent positional goal to T01; if another version/analyzer produces different results, inspect actual token positions and interval semantics before drawing conclusions.

### 13.8. T05 — Intervals Match without ordering requirement

```http
POST /es-lab-positional-007/_search
{
  "size": 20,
  "_source": ["doc_type", "body"],
  "query": {
    "intervals": {
      "body": {
        "match": {
          "query": "quick fox",
          "max_gaps": 1,
          "ordered": false
        }
      }
    }
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

Expected IDs in this simple fixture: **`d01`, `d02`, `d03`, `d05`, `d07`, `d09`**. `d03` is included because the query allows reversed order.

### 13.9. T06 — Intervals Any Of: quick or fast near fox

```http
POST /es-lab-positional-007/_search
{
  "size": 20,
  "_source": ["doc_type", "body"],
  "query": {
    "intervals": {
      "body": {
        "any_of": {
          "intervals": [
            {
              "match": {
                "query": "quick fox",
                "max_gaps": 1,
                "ordered": true
              }
            },
            {
              "match": {
                "query": "fast fox",
                "max_gaps": 1,
                "ordered": true
              }
            }
          ]
        }
      }
    }
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

Expected IDs: **`d01`, `d02`, `d05`, `d07`, `d08`, `d09`**. `d08` is added via the `fast fox` branch; documents having only one of the two terms or violating gap/order rules are not returned.

### 13.10. T07 — Span Or: quick or fast

```http
POST /es-lab-positional-007/_search
{
  "size": 20,
  "_source": ["doc_type", "body"],
  "query": {
    "span_or": {
      "clauses": [
        { "span_term": { "body": "quick" } },
        { "span_term": { "body": "fast" } }
      ]
    }
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

Expected IDs: **`d01` through `d09`** — every document has either `quick` or `fast`. Unlike T06, this query does not require `fox` to be nearby; it only checks whether one of the two span terms appears.

### 13.11. T08 — Span First: term near the beginning

```http
POST /es-lab-positional-007/_search
{
  "size": 20,
  "_source": ["doc_type", "body"],
  "query": {
    "span_first": {
      "match": {
        "span_term": {
          "body": "quick"
        }
      },
      "end": 2
    }
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

This query restricts the span `quick` to the opening positions based on `end: 2`. When checking, cross-reference the position of `quick` in each document using the Analyze API. Do not interpret `end` as character count; if position boundaries are critical in an application, keep explicit tests for position 0, position 1, and right on the `end` boundary.

### 13.12. T09 — Span Not: excluding spans with intervening term red

```http
POST /es-lab-positional-007/_search
{
  "size": 20,
  "_source": ["doc_type", "body"],
  "query": {
    "span_not": {
      "include": {
        "span_near": {
          "clauses": [
            { "span_term": { "body": "quick" } },
            { "span_term": { "body": "fox" } }
          ],
          "slop": 2,
          "in_order": true
        }
      },
      "exclude": {
        "span_term": {
          "body": "red"
        }
      },
      "pre": 0,
      "post": 0
    }
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

Meaning: find ordered `quick`–`fox` spans within the allowed distance, then drop spans overlapping with the term `red`. In the fixture, `d02` has `red` between `quick` and `fox`, so it must be excluded. Remaining documents are evaluated by the `include` condition and distance.

For complex `span_not` queries, verify your cluster version's output with minimal fixtures containing and omitting the excluded term; do not extrapolate from a single sentence to all position combinations.

### 13.13. T10 — Span Multi with prefix

```http
POST /es-lab-positional-007/_search
{
  "size": 20,
  "_source": ["doc_type", "body"],
  "query": {
    "span_near": {
      "clauses": [
        {
          "span_multi": {
            "match": {
              "prefix": {
                "body": "qui"
              }
            }
          }
        },
        {
          "span_term": {
            "body": "fox"
          }
        }
      ],
      "slop": 1,
      "in_order": true
    }
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

This query uses prefix `qui` as the first span term, then requires `fox` to follow within `slop`. On the lab dataset, the target result matches T01 because `quick` is the only term starting with `qui` in the fixture.

### 13.14. T11 — Verify field without positions

```http
POST /es-lab-positional-007/_search
{
  "query": {
    "span_near": {
      "clauses": [
        { "span_term": { "body_no_positions": "quick" } },
        { "span_term": { "body_no_positions": "fox" } }
      ],
      "slop": 1,
      "in_order": true
    }
  }
}
```

The `body_no_positions` field is mapped with `index_options: docs`. Queries requiring positions may fail with an error indicating the field was indexed without position data. This is a negative test proving that mapping is a prerequisite.

If the request returns an error, that is the expected outcome of this negative test. Do not use this field for production queries; create a new index with `index_options: positions` or default text mapping and reindex the data.

## 14. Reference results table

| Test | Query | Expected IDs |
|---|---|---|
| T01 | Span Near, ordered, slop 1 | `d01, d02, d05, d07, d09` |
| T02 | Span Near, unordered, slop 1 | `d01, d02, d03, d05, d07, d09` |
| T03 | Span Near, ordered, slop 0 | `d09` |
| T04 | Intervals match, ordered, max_gaps 1 | `d01, d02, d05, d07, d09` |
| T05 | Intervals match, unordered, max_gaps 1 | `d01, d02, d03, d05, d07, d09` |
| T06 | Intervals any_of quick/fast near fox | `d01, d02, d05, d07, d08, d09` |
| T07 | Span Or quick or fast | `d01–d09` |
| T08 | Span First quick before end position 2 | Verify against actual positions |
| T09 | Span Not excluding spans containing red | `d02` must be excluded from the include set |
| T10 | Span Multi prefix qui near fox | Target matches T01 |
| T11 | Span Near on field without positions | Expect mapping/query error |

The table distinguishes cases with fixed expected IDs from cases requiring observation of position semantics or intentional errors. For T08/T09/T11, record actual responses and cross-check against your Elasticsearch version.

## 15. Validate, Explain, and Profile

### 15.1. Validate API

Verify whether a query is valid for the mapping:

```http
POST /es-lab-positional-007/_validate/query?explain=true&rewrite=true
{
  "query": {
    "span_near": {
      "clauses": [
        { "span_term": { "body": "quick" } },
        { "span_term": { "body": "fox" } }
      ],
      "slop": 1,
      "in_order": true
    }
  }
}
```

The Validate API does not return expected IDs. It only checks whether the query can be parsed/rewritten within the index context. Follow up by running the Search API on fixtures.

### 15.2. Search Explain

```http
POST /es-lab-positional-007/_search
{
  "explain": true,
  "query": {
    "intervals": {
      "body": {
        "match": {
          "query": "quick fox",
          "max_gaps": 1,
          "ordered": true
        }
      }
    }
  }
}
```

Explain helps investigate why a hit received a specific score. For positional problems, prioritize verifying positions and the ID set; scores do not replace true/false assertions on word relationships.

### 15.3. Profile API

```http
POST /es-lab-positional-007/_search
{
  "profile": true,
  "query": {
    "intervals": {
      "body": {
        "match": {
          "query": "quick fox",
          "max_gaps": 1,
          "ordered": true
        }
      }
    }
  }
}
```

Profile provides shard-level execution details and carries overhead. Use it when investigating slow queries, especially with prefix/wildcard or complex intervals rules; do not enable it by default on every production request.

## 16. Performance and design notes

### 16.1. Positions increase index storage

Storing positions adds data to postings compared to storing only document IDs. For regular `text` fields, this is a necessary trade-off for phrase and proximity queries.

Do not disable positions to save disk space if the use case requires Span or Intervals. If a field never needs proximity search, you can evaluate leaner mappings, provided other query features are checked.

### 16.2. Wider distances can match far more combinations

Larger `slop` or `max_gaps` values generally allow more term pairs to match. This can:

- Increase the number of matching documents.
- Reduce semantic precision of results.
- Increase query processing work.
- Shift rankings if the query contributes to score.

Select thresholds based on language, corpus, and search intent. Do not set a huge `slop` "to avoid missing anything" without precision/recall test datasets.

### 16.3. Prefixes and wildcards can expand into many terms

`span_multi` and Intervals prefix/wildcard rules may have to examine many terms. Very short prefixes or broad patterns increase rewrite and execution costs.

Recommendations:

- Use sufficiently long prefixes grounded in real data.
- Constrain wildcard patterns.
- Evaluate expanded term counts and p95/p99 latency.
- Use the Profile API when latency degrades.
- Avoid combining multiple broad prefixes/wildcards in one proximity query without benchmarking.

### 16.4. Analyzers dictate positions

Stopword filters can strip tokens and leave position gaps; synonym graphs can create multiple token paths; stemming alters terms. All of these affect Span and Intervals.

When a query fails to return expected results:

1. Run `_analyze` on the source text.
2. Run `_analyze` on the query string.
3. Compare tokens and positions.
4. Check `index_options` on the field.
5. Verify the query with the Validate API.
6. Run Search against fixtures with expected IDs.

### 16.5. Do not confuse proximity with semantic similarity

Span and Intervals only examine analyzed terms and positional relationships. They do not understand that two sentences share similar meaning if they use completely different words.

For example, `"học máy"` and `"machine learning"` may be semantically equivalent without matching via proximity. To expand synonyms, use suitable analyzers/synonyms; to find deeper semantic similarity, evaluate vector or hybrid search. Those techniques solve different problems.

## 17. Common errors and troubleshooting

| Symptom | Possible cause | Fix |
|---|---|---|
| Span query reports field lacks positions | `index_options` is `docs`/`freqs` or field does not store positions | Check mapping; create a new index with positions and reindex |
| `span_term` does not match capitalized words | `span_term` is not analyzed like `match` | Use the exact indexed token; inspect via `_analyze` |
| Bool finds both terms, but Span Near does not match | The two terms violate distance or order requirements | Inspect positions and adjust `slop` carefully |
| `in_order: true` skips documents with reversed words | Query enforces strict order | Set `false` if business logic permits reversed order |
| `slop: 0` fails on phrases with an intervening word | Slop 0 requires adjacency in simple cases | Choose an appropriate `slop`/`max_gaps` |
| `span_first` returns fewer hits than expected | `end` threshold is a position, not character count | Check term positions with the Analyze API |
| `span_not` excludes too many or too few documents | Overlap and `pre`/`post` semantics misunderstood | Build a minimal fixture and inspect include/exclude spans |
| `span_multi` or wildcard query is slow | Prefix/pattern expands to too many terms | Restrict patterns, profile, and benchmark |
| Intervals and Span return different results | `slop`/`max_gaps`, analyzer, or token graph semantics differ | Inspect token positions and test each query separately |
| Intervals query fails to parse | Invalid rule structure or version differences | Run Validate API, read errors and version-specific docs |
| Phrase query matches, but `span_term` does not | Analyzer produces a different token than supplied to `span_term` | Run `_analyze` and use the normalized token |
| Right terms match, wrong gap distance | Stopwords/position increments introduced gaps | Inspect positions instead of counting visible surface words |
| Using a `keyword` field for proximity | Field lacks word-level token positions | Use a `text` field or `text` multi-field |

## 18. Java / Spring Data Elasticsearch integration

When a Java application needs phrase or proximity search, ensure the client/framework API supports the corresponding query and the mapping stores positions.

Principles:

- Use `match_phrase` when you only need analyzed phrase matching with simple configuration.
- Use Span queries when composing term-level spans with order, distance, or specific span exclusions.
- Use Intervals when expressing complex positional rules in a readable structure.
- Never build Span/Intervals queries against `keyword` fields or `text` fields with positions disabled.
- Version analyzers and mappings; changing index-time analyzers or positions typically requires reindexing.
- Write integration tests covering ordered terms, reversed terms, adjacent terms, single/multiple token gaps, and excluded terms.
- Assert against expected IDs and negative cases; do not merely assert that at least one hit was returned.

Class names, builders, and support for specific queries depend on your Elasticsearch Java API Client or Spring Data Elasticsearch version. Fall back to native Query DSL if higher-level abstractions cannot express Span/Intervals adequately. Check your actual dependencies before selecting an API.

## 19. Self-check questions

1. Why do Span and Intervals queries require position information?
2. How does a position differ from an offset?
3. Why is a default `text` field better suited than a `keyword` field for proximity queries?
4. Does `index_options: docs` store enough data for Span Near?
5. Does `span_term` analyze the query string like `match`?
6. What do `slop` and `in_order` control in `span_near`?
7. What is the difference between `in_order: true` and `false`?
8. Does `span_first` limit by character count or token position?
9. How does `span_not` differ from `bool.must_not` in processing scope?
10. When is `span_or` more useful than `bool.should`?
11. What is `span_multi` used for?
12. What relationships do `span_containing` and `span_within` express?
13. How does Intervals `match` differ from `all_of` and `any_of`?
14. Are `max_gaps` and `slop` always equivalent?
15. Why is it important to check token positions with `_analyze`?
16. If a proximity query returns wrong results after adding a stopword filter, what should you investigate?
17. Why can prefixes/wildcards inside proximity queries degrade performance?
18. When should `match_phrase` be preferred over Span/Intervals?
19. Do Span/Intervals automatically understand semantically synonymous phrases?
20. In Java/Spring Data Elasticsearch, what integration test cases are needed for proximity search?

**Guided answers:**

1. Because the query must compare relative token positions inside the field.
2. Position is the logical token index; offset is the character span in the source string.
3. Text fields are tokenized and store positions; keyword fields usually store a single exact value.
4. No; `docs` stores only document IDs, without positions.
5. No; `span_term` searches for an already-indexed term.
6. `slop` caps distance; `in_order` governs clause ordering.
7. `true` enforces clause order; `false` permits reversed order within the distance limit.
8. Token position.
9. Span Not excludes positional ranges; `bool.must_not` excludes documents.
10. When the alternatives must continue participating inside a Span query structure.
11. Wrapping multi-term queries such as prefix/wildcard so they act as a span.
12. One span containing another span, or a smaller span lying inside a larger span.
13. `match` analyzes a query string; `all_of` requires all child intervals; `any_of` allows any one child interval.
14. No; they belong to different models and semantics can differ in complex cases.
15. Because the analyzer determines the actual tokens and positions.
16. Stripped tokens, position increments, gaps, and the query analyzer.
17. They can expand into many terms, making queries resource-intensive.
18. When you only need analyzed phrase matching without assembling fine-grained span clauses.
19. No; synonym analyzers or semantic techniques are required.
20. Adjacent phrases, one gap, multiple gaps, reversed order, excluded terms, prefixes, fields without positions, and expected IDs.

## 20. Key takeaways

**Span and Intervals queries search based on token positions, not merely word presence.** Span provides low-level building blocks such as `span_term`, `span_near`, `span_first`, `span_not`, `span_or`, and `span_multi`. Intervals provides higher-level positional rule descriptions via `match`, `all_of`, `any_of`, and relational filters.

Before using them, confirm the field stores positions, inspect the analyzer with `_analyze`, write reference sentences with expected ordering and gaps, and compare expected IDs via the Search API. Choose `match_phrase` for straightforward phrase needs, Span when granular span control is required, and Intervals for readable structured positional rules. These techniques complement Query DSL, analyzers, synonyms, relevance scoring, and Java/Spring Data Elasticsearch applications in search scenarios where relationships between words matter more than mere co-occurrence in a document.
