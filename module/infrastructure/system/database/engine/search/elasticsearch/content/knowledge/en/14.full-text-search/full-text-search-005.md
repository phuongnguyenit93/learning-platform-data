# Combined Fields and the Meaning of Multi-Field Search

## 1. When a Search Query Spans Multiple Fields

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch supports document indexing, full-text search, Query DSL, relevance scoring, aggregations, vector search, and Java or Spring Data Elasticsearch integration. A document often splits content across multiple fields: `title`, `abstract`, `body`, `author`, `tags`, or `summary`. Yet users enter a single search query and expect words from that query to appear across different fields.

Article example:

| Field | Content |
| --- | --- |
| `title` | `database` |
| `abstract` | `systems` |
| `body` | `Reliable storage for applications` |

A user searches for `database systems`. If the requirement is that **both words must appear somewhere within the group of fields**, this document should be found even though no single field contains the full phrase. This is the problem solved by the **Combined Fields query**.

`combined_fields` treats multiple text fields as if their contents belonged to a single combined field. The query is analyzed into terms; each term can match in any field in the list. This is a **term-centric** approach, differing from common `multi_match` modes like `best_fields` and `most_fields`, which evaluate per field.

After this lesson, learners can:

1. Explain the term-centric semantics of `combined_fields`.
2. Distinguish `combined_fields` from `multi_match` types `best_fields`, `most_fields`, and `cross_fields`.
3. Choose the right `operator`, `minimum_should_match`, and field boosts.
4. Understand requirements on field types, search analyzers, and BM25/BM25F.
5. Use `combined_fields` alongside filters, phrase queries, and business conditions.
6. Verify results via the REST API and know when to choose a different query type.

## 2. How Does Combined Fields Work?

### 2.1. From Query String to Terms

Suppose the query is `database systems`, and the analyzer produces two terms:

```text
database
systems
```

With `operator: "and"`, `combined_fields` requires **every term** to appear in at least one of the specified fields. Example:

```mermaid
flowchart TD
    Q["Query: database systems"] --> T1["Term: database"]
    Q --> T2["Term: systems"]
    T1 --> A["title OR abstract OR body"]
    T2 --> B["title OR abstract OR body"]
    A --> C{"Is term database present?"}
    B --> D{"Is term systems present?"}
    C --> E["Both conditions must hold"]
    D --> E
    E --> F["Document is returned"]
```

One term may appear in `title`, and the other in `abstract`. A single field does not need to contain the entire search string.

DSL example:

```http
GET /articles/_search
{
  "query": {
    "combined_fields": {
      "query": "database systems",
      "fields": ["title", "abstract", "body"],
      "operator": "and"
    }
  }
}
```

The default `operator` is `or`. When omitted, a document only needs to match one of the terms to qualify. Choose `and` when every term is important; choose `or` when you want broader recall and let relevance scoring determine ranking.

### 2.2. Logical and Statistical Merging, Not `_source` String Concatenation

`combined_fields` does not modify documents, concatenate values inside `_source`, or create a new physical field. It provides a way to query and score across multiple fields as one synthetic field at search time.

Therefore:

- No mapping changes are needed to create a combined field.
- No reindexing is needed just to try this query.
- Fields remain independent in mappings and `_source`.
- The query does not turn multiple fields into a single contiguous token position stream; do not assume phrases can run across field boundaries.

If an exact phrase within a single field is needed, use `match_phrase` on that field or `multi_match` with type `phrase` on appropriate fields. `combined_fields` primarily solves cases where **individual terms** are scattered across multiple fields.

## 3. Why Is Term-Centric Search Needed?

A search query is usually entered as a single unit, whereas content is split across multiple fields for storage and presentation. Using the `database systems` example with three documents:

| Document | `title` | `abstract` |
| --- | --- | --- |
| A | `database` | `systems` |
| B | `database systems` | `query planning` |
| C | `distributed systems` | `database engines` |

If the requirement is `database AND systems` across the field group, documents A, B, and C are all valid:

- A has `database` in `title`, `systems` in `abstract`.
- B has both terms in `title`.
- C has `systems` in `title`, `database` in `abstract`.

The key point is that **the AND condition applies across the combined field set**, not separately within each individual field.

## 4. Comparison with `multi_match` Types

`multi_match` has multiple modes because multi-field search problems vary. Choose according to business intent.

| Query | Perspective | When Is It Appropriate? |
| --- | --- | --- |
| `combined_fields` | Term-centric; each term can match in any field in the group; scored via a BM25F combination model | A search query can span `title`, `abstract`, `body`. |
| `multi_match` + `best_fields` | Field-centric; searches each field then prioritizes the highest-scoring field (typically via dis_max) | Want a single field to contain most/many query terms, e.g., title or description. |
| `multi_match` + `most_fields` | Field-centric; searches multiple fields and sums scores across matching fields | The same content indexed into multiple fields with different analyzers or variants of one field. |
| `multi_match` + `cross_fields` | Term-centric; groups fields with the same analyzer and distributes terms across fields | Queries can span short fields such as `first_name` and `last_name`. |
| `multi_match` + `phrase` | Searches phrases within each field | Word order and token distance within a field are needed. |

### 4.1. best_fields: Conditions Typically Apply Per Field

Example:

```http
GET /articles/_search
{
  "query": {
    "multi_match": {
      "query": "database systems",
      "type": "best_fields",
      "fields": ["title", "abstract"],
      "operator": "and"
    }
  }
}
```

With `operator: "and"`, a single field must satisfy all query terms to produce a match in that field. Document A has `database` in `title` and `systems` in `abstract`, so neither field has both words; hence it fails to match in the term-centric way users might expect.

`best_fields` fits when you want to favor a complete match in one field, such as a product name matching better than a description. The `tie_breaker` parameter can add a fraction of scores from other fields, but does not convert matching into term-centric logic.

### 4.2. most_fields: Summing Scores Across Representations

Example:

```http
GET /articles/_search
{
  "query": {
    "multi_match": {
      "query": "database systems",
      "type": "most_fields",
      "fields": ["title", "title.stemmed", "title.synonyms"]
    }
  }
}
```

This mode works well when the same value is indexed multiple times across multi-fields with different analyzers. Each field contributes to the result score. It is not meant for combining `title` and `body` as a single logical field.

### 4.3. cross_fields: Also Term-Centric, Different Scoring Model

`cross_fields` in `multi_match` also allows terms to appear in different fields. Fields sharing the same analyzer are grouped; if multiple analyzer groups exist, the query can pick the best score across groups. Its approach to combining statistics and scores differs from `combined_fields`.

`combined_fields` provides cleaner scoring based on the BM25F model and is generally the first option to try for combining multiple text fields sharing the same search analyzer. `cross_fields` remains useful in scenarios requiring `multi_match` features or behaviors not provided by `combined_fields`.

### 4.4. Expected Results Table for the A/B/C Example

With query `database systems`, `operator: and`:

| Document | `combined_fields` | `best_fields` with `operator: and` |
| --- | --- | --- |
| A: terms in two different fields | Match | No match |
| B: both terms in `title` | Match | Match |
| C: terms in two different fields | Match | No match |

This is the most important difference to verify when choosing a query. Do not pick `best_fields` just because it also accepts multiple fields; the field count is the same, yet the match semantics differ.

## 5. Mapping and Analyzer Requirements

`combined_fields` has specific requirements:

1. Only supports **`text`** fields.
2. All fields in `fields` must have the **same search analyzer**.
3. The query string is analyzed before searching.
4. The query currently supports only BM25 similarity; custom similarities or per-field similarities are not supported.

### 5.1. Same Search Analyzer Is Mandatory

Valid example:

```json
{
  "properties": {
    "title": {
      "type": "text",
      "analyzer": "standard"
    },
    "abstract": {
      "type": "text",
      "analyzer": "standard"
    },
    "body": {
      "type": "text",
      "analyzer": "standard"
    }
  }
}
```

If `title` uses search analyzer `standard` while `body` uses search analyzer `english`, `combined_fields` cannot treat them as a compatible group. Elasticsearch returns an error when a query uses fields that violate this requirement.

Do not just look at the `analyzer` name in the mapping and draw conclusions: a field may declare a `search_analyzer` different from its index-time analyzer. Check the **search-time analyzer** of every field. Also design index-time analyzers so indexed terms remain compatible with terms produced by the search analyzer.

If fields are in different languages, such as `title.vi` with a Vietnamese analyzer and `title.en` with `english`, do not lump them into the same `combined_fields` query. Group fields by locale or use a query suited to heterogeneous analyzers.

### 5.2. Do Not Put Keyword, Numeric, or Date Fields in `fields`

Semantically invalid example:

```json
{
  "combined_fields": {
    "query": "database 2026",
    "fields": ["title", "category", "published_at"]
  }
}
```

If `category` is `keyword` and `published_at` is `date`, they do not belong to the field types supported by `combined_fields`. Combine queries instead:

- `combined_fields` for text fields.
- `term` or `terms` for category, status, code.
- `range` for dates, numbers, or value intervals.

Example combining full-text and filters:

```http
GET /articles/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "combined_fields": {
            "query": "database systems",
            "fields": ["title", "abstract", "body"],
            "operator": "and"
          }
        }
      ],
      "filter": [
        { "term": { "status": "published" } },
        {
          "range": {
            "published_at": {
              "gte": "2026-01-01"
            }
          }
        }
      ]
    }
  }
}
```

This keeps roles clear: `combined_fields` searches content, while filters enforce structural conditions without contributing relevance scores like clauses in `must`.

## 6. Controlling the Number of Matching Terms

### 6.1. operator

`operator` determines how query terms are interpreted:

| Value | Meaning |
| --- | --- |
| `or` (default) | Only one term needs to appear in the field group. |
| `and` | All terms must appear, each potentially in a different field. |

Example:

```http
GET /articles/_search
{
  "query": {
    "combined_fields": {
      "query": "distributed database systems",
      "fields": ["title", "abstract", "body"],
      "operator": "and"
    }
  }
}
```

A document needs `distributed`, `database`, and `systems` somewhere across the three fields. All three do not need to be in `title`.

### 6.2. minimum_should_match

If a query has many terms and you do not want to require all of them, use `minimum_should_match`:

```http
GET /articles/_search
{
  "query": {
    "combined_fields": {
      "query": "distributed database systems search",
      "fields": ["title", "abstract", "body"],
      "minimum_should_match": 3
    }
  }
}
```

In this example, a document must match at least three of the four terms. This parameter helps when queries are long, contain less important words, or when users enter broad keywords.

Percentages like `75%` or advanced expressions supported by Elasticsearch can be used. Test results on queries with different term counts because percentage rounding can affect the minimum required terms. Avoid overly high percentages for short queries, as they may leave users with zero results.

`operator` and `minimum_should_match` both govern the term-centric condition. When `operator: and`, all terms are already required; setting a lower `minimum_should_match` should not be treated as a way to relax AND. If partial term matching is desired, use `minimum_should_match` with appropriate OR logic.

### 6.3. Stopwords and zero_terms_query

If the search analyzer removes all query terms—for example, a query consisting solely of stopwords—the default `zero_terms_query: "none"` returns no documents. You can set `"all"` for `match_all`-like behavior, though that easily causes an empty query to return the entire dataset. Only enable it when business logic truly wants this behavior and proper pagination/access controls are in place.

## 7. Relevance Scoring and Field Boost Semantics

`combined_fields` does more than merge match conditions. It also combines term and collection statistics across fields to score as though the fields were a single combined field. Scoring is based on a simplified **BM25F** formula.

### 7.1. Intuitive View of BM25F

BM25F extends the BM25 concept across multiple fields. When computing relevance, the system considers:

- How often a term appears in each field.
- Whether the term is common or rare across the document collection.
- Field length and length normalization.
- Different weights among title, abstract, and body.

For instance, a term occurring in `title` usually carries a different signal weight than a term occurring repeatedly in `body`. `combined_fields` blends statistics to prevent short fields and long fields from being evaluated in total isolation.

However, this is a BM25F **approximation**; scores are not guaranteed to follow theoretical BM25F identically. Evaluate rankings on a real query suite instead of treating `_score` as a true probability.

### 7.2. Field Boost

Field weights can be increased with the `^` notation:

```http
GET /articles/_search
{
  "query": {
    "combined_fields": {
      "query": "distributed consensus",
      "fields": ["title^2", "abstract", "body"],
      "operator": "and"
    }
  }
}
```

Boosting `title^2` gives terms in the title stronger weight within the combined field. This is not a post-query multiplication of a single field's overall `_score`; the boost is interpreted inside the combined field scoring model.

**Constraint:** field boosts in `combined_fields` must be greater than or equal to `1.0`. Fractional boosts can be used as long as they are at least `1.0` (e.g., `1.2`). If you need to down-weight a field below 1, consider an appropriate `bool`/`should` structure instead of using a boost under 1 in `combined_fields`.

Do not set boosts excessively high simply because title seems important. Create a labeled query set and compare top-k, precision/recall, or nDCG before and after tuning.

### 7.3. Clause Limits

The clause count of `combined_fields` is calculated as **number of fields multiplied by number of terms** in the query. Elasticsearch enforces a Boolean query clause limit, with `indices.query.bool.max_clause_count` typically defaulting to 4096. A long query across hundreds of fields can exceed this limit.

Do not expand wildcard fields unboundedly. Search only meaningful fields, avoiding queries over the entire mapping or uncontrolled dynamic fields.

## 8. Hands-On Lab: Searching Terms Across title, abstract, and body

This lab uses a dedicated index `lab_combined_fields_005`. Run the `HEAD` request in step 1 first. Only run `PUT` if `HEAD` confirms the index does not already exist; if the name is in use, choose another name and update all requests consistently. Create/delete commands should only run in a learning environment.

### Step 1 — Create Mapping

```http
HEAD /lab_combined_fields_005

PUT /lab_combined_fields_005
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "article_id": { "type": "keyword" },
      "status": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "standard"
      },
      "abstract": {
        "type": "text",
        "analyzer": "standard"
      },
      "body": {
        "type": "text",
        "analyzer": "standard"
      }
    }
  }
}
```

All three text fields use the `standard` analyzer, meeting `combined_fields`'s search analyzer requirement. `article_id` and `status` are keywords for identification and filtering; omit them from `fields`.

### Step 2 — Index Three Documents

```http
PUT /lab_combined_fields_005/_doc/a?refresh=wait_for
{
  "article_id": "a",
  "status": "published",
  "title": "database",
  "abstract": "systems",
  "body": "Reliable storage for applications"
}

PUT /lab_combined_fields_005/_doc/b?refresh=wait_for
{
  "article_id": "b",
  "status": "published",
  "title": "database systems",
  "abstract": "query planning",
  "body": "Storage engines for modern applications"
}

PUT /lab_combined_fields_005/_doc/c?refresh=wait_for
{
  "article_id": "c",
  "status": "draft",
  "title": "distributed systems",
  "abstract": "database engines",
  "body": "Consensus and replication"
}
```

Documents A and C intentionally split the two terms across two fields. Document B has both terms in `title`.

### Step 3 — Run combined_fields with AND

```http
GET /lab_combined_fields_005/_search
{
  "query": {
    "combined_fields": {
      "query": "database systems",
      "fields": ["title", "abstract", "body"],
      "operator": "and"
    }
  },
  "sort": [
    { "article_id": "asc" }
  ]
}
```

Expect all three documents A, B, and C to be returned:

- A: `database` in title, `systems` in abstract.
- B: both terms in title.
- C: `systems` in title, `database` in abstract.

`_score` ordering may vary by statistics and field length; the point of this step is that all three satisfy the match condition.

### Step 4 — Compare with best_fields

```http
GET /lab_combined_fields_005/_search
{
  "query": {
    "multi_match": {
      "query": "database systems",
      "type": "best_fields",
      "fields": ["title", "abstract", "body"],
      "operator": "and"
    }
  },
  "sort": [
    { "article_id": "asc" }
  ]
}
```

Expect only document B to match because a single field must contain both terms. A and C have terms scattered across fields, failing per-field AND.

### Step 5 — Use OR and minimum_should_match

```http
GET /lab_combined_fields_005/_search
{
  "query": {
    "combined_fields": {
      "query": "database systems replication",
      "fields": ["title", "abstract", "body"],
      "operator": "or",
      "minimum_should_match": 2
    }
  }
}
```

Documents must match at least two of the three terms in any field. Given the three sample documents:

- A has `database` and `systems`.
- B has `database` and `systems`.
- C has `database`, `systems`, and `replication`.

Thus all three can match. Try changing `minimum_should_match` to `3` to observe that only the document containing all three terms remains.

### Step 6 — Add Boost on title and a Status Filter

```http
GET /lab_combined_fields_005/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "combined_fields": {
            "query": "database systems",
            "fields": ["title^2", "abstract", "body"],
            "operator": "and"
          }
        }
      ],
      "filter": [
        { "term": { "status": "published" } }
      ]
    }
  },
  "explain": true
}
```

The filter excludes document C because its status is `draft`. The title boost affects scoring; `explain: true` reveals how `_score` is calculated, though it produces larger responses and should not be enabled routinely in production queries.

### Step 7 — Inspect Mapping and Clean Up the Lab

```http
GET /lab_combined_fields_005/_mapping
GET /lab_combined_fields_005/_count
```

Once you confirm the index holds only practice data and is no longer needed:

```http
DELETE /lab_combined_fields_005
```

This command deletes the entire lab index. Do not use wildcards, do not delete application indexes, and do not delete data directories or Docker volumes to clean up a lab.

## 9. Phrase Search and Combining Advanced Conditions

### 9.1. Searching Phrases Within a Field

`combined_fields` allows terms to distribute across multiple fields, but does not build a physical contiguous token position sequence for phrase queries to cross field boundaries. If users need the phrase `database systems` in exact order inside `title` or `abstract`, use `multi_match` of type `phrase`:

```http
GET /articles/_search
{
  "query": {
    "multi_match": {
      "query": "database systems",
      "type": "phrase",
      "fields": ["title^3", "abstract", "body"]
    }
  }
}
```

Each field is checked for the phrase separately. If the first term is in `title` and the second is in `abstract`, this phrase query does not treat them as a continuous phrase.

You can combine `combined_fields` in `must` with a phrase query in `should` to require the terms while prioritizing intact phrases:

```http
GET /articles/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "combined_fields": {
            "query": "database systems",
            "fields": ["title", "abstract", "body"],
            "operator": "and"
          }
        }
      ],
      "should": [
        {
          "multi_match": {
            "query": "database systems",
            "type": "phrase",
            "fields": ["title^3", "abstract^2", "body"]
          }
        }
      ]
    }
  }
}
```

In a structure with `must`, `should` only contributes to scoring by default unless bool-level `minimum_should_match` is set. Therefore, the phrase acts as a boosting signal; it does not exclude documents matching scattered terms. If the phrase must be mandatory, place it in `must` or set an appropriate `minimum_should_match`.

### 9.2. Combining Exact Filters, Ranges, and Full-Text

Do not place keyword, numeric, or date fields into `combined_fields`. Use `bool` to combine:

- `must`: text content that must match and contribute to score.
- `filter`: category, status, date, access permissions; no scoring needed.
- `should`: boosting signals or alternative options.
- `must_not`: exclude matching documents.

Example:

```http
GET /articles/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "combined_fields": {
            "query": "distributed database",
            "fields": ["title^2", "abstract", "body"],
            "operator": "and"
          }
        }
      ],
      "filter": [
        { "term": { "status": "published" } },
        { "term": { "category": "engineering" } },
        {
          "range": {
            "published_at": {
              "gte": "2026-01-01"
            }
          }
        }
      ],
      "must_not": [
        { "term": { "visibility": "private" } }
      ]
    }
  }
}
```

## 10. Limitations and Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Error when querying multiple fields | A field is not `text` | Only put text fields in `fields`; move keyword/date/number to separate filters. |
| Incompatible analyzer error | Fields do not share the same search analyzer | Split queries by analyzer group or design unified mappings for same-language content. |
| Query returns no results even though each word appears somewhere | Used `best_fields` with `operator: and` | Use `combined_fields` or `cross_fields` if term-centric matching is intended. |
| Results too broad | Default `operator: or` or `minimum_should_match` too low | Increase term requirement, try AND, or an appropriate minimum percentage. |
| Zero results | Analyzer stripped all tokens | Check analyzer/stopwords; review `zero_terms_query`, avoid uncontrolled `all`. |
| Unexpected scores | Field length, term statistics, or boosts | Use `explain`, compare against a labeled query set, and tune boosts. |
| Too many fields/terms in query | Exceeded Boolean clause limit | Reduce fields, cap query length, and avoid wide mapping wildcards. |
| `combined_fields` similarity error | Custom similarity or per-field similarity | Use default BM25 as required by the query or select a different query type. |
| Need phrases spanning multiple fields | `combined_fields` does not create cross-field contiguous positions | Run phrase queries per field or create a combined content field at ingest time. |

### 10.1. Field Boost Smaller Than 1

`combined_fields` requires field boosts of `1.0` or higher. A value like `title^0.5` is invalid for this query. If you need to reduce a field's influence, you can:

- Omit less important fields from the list.
- Split the query into multiple `should` clauses inside `bool` and set appropriate clause boosts.
- Build an evaluation query set to identify which fields genuinely improve ranking.

### 10.2. Custom Similarity

`combined_fields` currently only supports BM25 and does not support per-field similarities. If an index configures a custom similarity or a field overrides similarity, the query may error. Before adopting `combined_fields`, check field similarities and scoring requirements in the index.

## 11. Selection Criteria in Production Systems

| Scenario | Starting Choice | Reason |
| --- | --- | --- |
| Users enter a phrase whose terms may sit across title/abstract/body | `combined_fields` | Term-centric; AND applies across the field group. |
| Need a single field to contain most of the query | `best_fields` | Field-centric; prioritizes the best-matching field. |
| Same text indexed with multiple analyzers | `most_fields` | Can sum signals across different analyses. |
| Searching person names across `first_name` and `last_name` with the same analyzer | `cross_fields` or `combined_fields` | Both are term-centric; compare scoring behavior and needed features. |
| Fields have different search analyzers | Appropriate `multi_match` or separate queries per analyzer group | `combined_fields` requires the same search analyzer. |
| Need to match both text and codes/categories | `bool` combining `combined_fields` with term/filter | `combined_fields` only accepts text fields. |
| Need exact phrases | `match_phrase` or `multi_match` of type `phrase` | Phrases are evaluated per field. |

A sound query-selection process:

1. Determine whether users want each word in any field or a single field containing the phrase.
2. Check mappings and search analyzers of the fields.
3. Use three test documents with terms scattered across fields to verify term-centric vs. field-centric behavior.
4. Compare `combined_fields`, `best_fields`, and `cross_fields` on the same query suite.
5. Measure precision@k, recall, nDCG/MRR, or product-specific metrics.
6. Monitor scores, query latency, field count, and term count; avoid adding fields just to complicate the query.

## 12. Consolidation Exercises

1. **Predict matches:** create three fields `title`, `abstract`, `body`; put `distributed` in title, `database` in abstract, `systems` in body. Compare `combined_fields` AND with `best_fields` AND.
2. **Tune recall:** use a four-term query and test `operator: or`, `operator: and`, `minimum_should_match: 2`, and `75%`. Record document counts and explain differences.
3. **Field boost:** compare `title^1`, `title^2`, and `title^4`; observe how `_score` and top-k change. Why is boost not a relevance probability?
4. **Analyzer mismatch:** create one field with a different `search_analyzer` from the rest. Test `combined_fields`, record the error, and propose splitting queries by analyzer.
5. **Phrase:** place `database` in title and `systems` in abstract. Compare `combined_fields` with `multi_match` type `phrase`; why does the phrase query not match just because both words appear in the document?
6. **Similarity:** inspect a mapping with custom similarity, describe why `combined_fields` requires BM25, and choose an alternative if custom scoring is mandatory.
7. **Production design:** for an article index containing title, subtitle, summary, body, tags, and published_at, classify which fields belong in `combined_fields`, which use filters/phrase queries, and which need multi-fields.

**Completion criteria:** learners can explain term-centric matching, accurately predict differences from `best_fields`, pick analyzer-compatible text fields, control `operator`/`minimum_should_match`, understand BM25F/boosts, and combine this query with phrases/filters without putting incompatible field types in the list.

## 13. Official References

- [Elastic — Combined fields query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-combined-fields-query)
- [Elastic — Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query)
- [Elastic — Full text queries](https://www.elastic.co/docs/reference/query-languages/query-dsl/full-text-queries)
- [Elastic — Text field mapping](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/text)
- [Elastic — Boolean query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query)

Requirements around field types, analyzers, similarities, clause limits, and scoring behavior must be checked against your **running Elasticsearch version**. Test queries on representative data before applying boosts or changing search behavior in production.
