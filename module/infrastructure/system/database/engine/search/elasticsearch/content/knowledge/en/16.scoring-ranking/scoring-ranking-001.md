# BM25, Term Frequency, Inverse Document Frequency, and Field Length Normalization

## 1. Why Do Two Matching Documents Have Different Ranks?

Suppose a user searches for `"elasticsearch performance"` in a technical documentation repository. There are three articles:

- Article A: title “Elasticsearch Performance Tuning”, body focused on tuning Elasticsearch.
- Article B: title “Performance tips”, body mentions Elasticsearch only once.
- Article C: title “Elasticsearch”, body very long and repeats the word performance many times.

All three documents may match the query, but which article should rank first? A system that only checks “whether a keyword is present” is not enough to rank well. Elasticsearch needs a scoring model to evaluate the relative relevance between a document and a query.

By default, Elasticsearch uses **Okapi BM25** as the similarity for fields that support scoring. BM25 relies on three primary signals:

1. **Term Frequency (TF):** how many times a query term appears in the document field.
2. **Inverse Document Frequency (IDF):** whether that term is common or rare across the document collection.
3. **Field Length Normalization:** term frequency is adjusted by field length, so a term appearing in a short field can carry more significance than the same number of occurrences in a very long field.

BM25 is a statistical model for **text relevance**. It does not understand semantics like a human, does not inherently know which product sells better, and is not the probability that a document is correct. To combine business signals such as freshness, popularity, or quality, you need to design additional query boosts, function scores, or a reranking step.

This lesson belongs to the **Scoring and Ranking** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module. Its content connects full-text search, analyzers, Query DSL, multi-field scoring, field mapping, shards, and search quality evaluation.

### Learning Objectives

After this lesson, you will be able to:

1. Explain how BM25 combines TF, IDF, and field length.
2. Read and interpret the BM25 formula along with the `k1` and `b` parameters.
3. Understand the role of norms in storing length normalization information.
4. Recognize the impact of analyzers, stop words, synonyms, and mappings on scores.
5. Understand why scores can differ across shards or replicas.
6. Use `_explain`, `profile`, and Term Vectors to diagnose scoring.
7. Tune similarity, field boosts, and business signals in a controlled manner.
8. Build a query evaluation set for relevance instead of inspecting only a few results.

## 2. From Text to Relevance Score

Before BM25 computes scores, Elasticsearch must analyze the query and documents into tokens. For a `text` field, an analyzer typically consists of character filters, a tokenizer, and token filters.

Example:

```text
Document:
"Elasticsearch improves search performance"

Analyzer (illustrative):
elasticsearch
improves
search
performance

Query:
"search performance"

Query analyzer:
search
performance
```

Query tokens are matched against the inverted index. BM25 evaluates each matching term in the field and aggregates them into a score. Therefore, changing the analyzer can change:

- Which tokens are indexed and which tokens are searched.
- Term frequency within a document.
- The number of documents containing that term.
- The field length used in normalization.
- The number of terms contributing to the score.

For example, if an analyzer removes the stop word `the`, that word no longer contributes to BM25. If a synonym filter expands a query into multiple terms/branches, the number of scoring signals can change. If stemming is used, multiple word variants may be normalized into the same token.

**BM25 does not score raw character strings.** It scores the terms produced by analysis and the query clauses constructed by Query DSL.

## 3. The Three Components of BM25

### 3.1. Term Frequency — TF

Term Frequency represents how many times a term appears in a document's field. Common notation:

\[
f(t,d)
\]

Where:

- \(t\): the term under consideration.
- \(d\): the document.
- \(f(t,d)\): the number of times term \(t\) appears in the field of document \(d\).

For example, if the term `elasticsearch` appears:

| Document | Occurrence Count |
|---|---:|
| A | 1 |
| B | 3 |
| C | 12 |

All else being equal, a document with more occurrences of the term usually has a stronger relevance signal. However, BM25 **does not increase the score linearly forever with repetition count**. It uses TF saturation: early occurrences contribute more than subsequent repetitions.

Intuitive example:

- Term appears 1 time: provides a signal.
- Term increases from 1 to 2 times: the score can increase noticeably.
- Term increases from 20 to 21 times: the additional score gain is typically much smaller.

This prevents a document that repeats a keyword hundreds of times from always ranking at the top solely due to high repetition count.

### 3.2. Inverse Document Frequency — IDF

IDF measures how rare a term is across the document collection for the field. A word appearing in nearly every document usually provides little differentiation among results; a rare word can help identify more specific documents.

Notation:

\[
N = \text{number of documents containing the field}
\]
\[
df(t) = \text{number of documents containing term } t
\]

A form of IDF used in Lucene/Elasticsearch BM25:

\[
IDF(t)=\ln\left(1+\frac{N-df(t)+0.5}{df(t)+0.5}\right)
\]

Example in a corpus of 10,000 articles:

- `search` appears in 6,000 articles: fairly common, lower IDF.
- `elasticsearch` appears in 1,500 articles: more selective.
- `shard-allocation-awareness` appears in 12 articles: very rare, higher IDF.

If a query contains both a common word and a rare word, the rare word can contribute heavily to the score of documents matching it. However, **rare does not always mean important**: a typo in an error code appearing in only one document also has high IDF, yet it may not match the user's search intent.

### 3.3. Field Length Normalization

BM25 adjusts the impact of TF based on field length. Notation:

- \(dl\): field length of the current document, measured in indexed tokens.
- \(avgdl\): average field length across the relevant document collection.

If a term appears 3 times in a 5-token title, it can be a very strong signal. Those same 3 occurrences in a 2,000-token description may be less distinctive.

Field length is not the number of JSON bytes or character count in `_source`. It relates to tokens after analysis and the norms information recorded at index time.

Example:

| Document | Field Length | Term Occurrences | Interpretation |
|---|---:|---:|---|
| A | 10 tokens | 2 | Term makes up a relatively large proportion |
| B | 500 tokens | 2 | Term is less prominent in a long field |
| C | 500 tokens | 10 | High TF, still adjusted by length |

Length normalization prevents favoring long documents simply because they have more opportunities to contain terms. It is especially important for long bodies/descriptions, whereas short fields like titles typically have less length variance.

## 4. The BM25 Formula

A common way to write the contribution of a query term \(t\) to document \(d\):

\[
score(t,d)=IDF(t)\cdot
\frac{f(t,d)(k_1+1)}
{f(t,d)+k_1\left(1-b+b\frac{dl}{avgdl}\right)}
\]

For a multi-term query, the overall score can be viewed as the sum of contributions from matching terms, taking query/field boosts and query structure into account:

\[
score(q,d)\approx \sum_{t\in q\cap d} boost_t\cdot score(t,d)
\]

This is an explanatory model for understanding BM25. Complex Query DSL, multi-field queries, phrases, Boolean logic, synonym graphs, function scores, or other query types may combine scores according to their own rules; do not treat the simplified formula as representing every possible query.

### 4.1. Meaning of Each Variable

| Symbol | Meaning | Effect |
|---|---|---|
| \(f(t,d)\) | Term frequency in the document's field | Increasing TF generally raises score, with saturation. |
| \(N\) | Number of documents with the field | Participates in IDF calculation. |
| \(df(t)\) | Number of documents containing the term | Larger values mean a more common term and generally lower IDF. |
| \(dl\) | Document field length | Longer fields can be normalized down more strongly. |
| \(avgdl\) | Average field length | Reference baseline for document length. |
| \(k_1\) | TF saturation parameter | Controls how quickly TF approaches its limit. |
| \(b\) | Length normalization strength | Controls the influence of \(dl/avgdl\). |
| \(boost\) | Weight from field/query | Adjusts the relative contribution of a query clause. |

### 4.2. Two Important Default Parameters

Elasticsearch uses default BM25 with common values:

| Parameter | Default | Role |
|---|---:|---|
| `k1` | 1.2 | Controls term frequency saturation level. |
| `b` | 0.75 | Controls field length normalization strength. |
| `discount_overlaps` | true | Ignores overlapping tokens with position increment 0 when computing norms. |

These values are the defaults of BM25 similarity; an index can configure a different similarity or different parameters per field. Do not change them simply because a formula exposes parameters.

## 5. Understanding `k1`: Term Frequency Saturation

In the formula, the TF component has the form:

\[
TF_{BM25}=
\frac{f(k_1+1)}
{f+k_1\left(1-b+b\frac{dl}{avgdl}\right)}
\]

Holding field length equal to the average, the TF component increases with occurrence count while gradually approaching a limit.

### 5.1. When `k1` Is Low

- TF saturates quickly.
- Additional occurrences of a word do not increase the score by much.
- Useful when you want to limit keyword-stuffed documents.

If `k1=0`, the frequency component almost stops differentiating how many times a term repeats in a document; whether the term matches matters more than how many times it appears.

### 5.2. When `k1` Is High

- TF continues to grow meaningfully at higher frequency ranges.
- Documents repeating a term many times can receive noticeably higher scores.
- Need to watch out for keyword stuffing or repetitive content.

### 5.3. Should You Customize `k1`?

Only experiment when you have evidence from an evaluation query set. If product names are short, TF usually varies little; changing `k1` may yield no clear benefit. For long descriptions, saturation can matter more, but relevance evaluation is still required.

There is no single optimal `k1` value for every catalog, language, or dataset. Change one parameter at a time, keep a fixed query set, and compare before and after.

## 6. Understanding `b`: Strength of Length Normalization

In the formula:

\[
1-b+b\frac{dl}{avgdl}
\]

`b` adjusts how strongly the ratio of field length to average length affects scoring.

| `b` Value | Meaning |
|---:|---|
| 0 | No field length normalization. |
| 0.75 | Default BM25 normalization level. |
| 1 | Full normalization according to the field length ratio in the formula. |

Examples:

- Field length equals the average: \(dl/avgdl=1\), so the length normalization factor equals 1 regardless of `b`.
- Field is twice the average length: \(dl/avgdl=2\); the larger `b` is, the more length reduces the TF component.
- Field is half the average length: \(dl/avgdl=0.5\); the larger `b` is, the more pronounced the short-field advantage becomes.

### 6.1. When Should You Adjust `b`?

You can experiment when:

- A field varies widely in length across documents.
- Long content often contains many secondary, unimportant keywords.
- Short fields such as product names behave differently in scoring from body text.
- Relevance evaluation shows short documents are overly favored or long documents are penalized too heavily.

Do not increase `b` by default to “prioritize title”. The right approach is usually to separate fields and use field boosts; `b` only controls length **within a single field**, not weights across fields.

## 7. Norms: Normalization Metadata Stored at Index Time

BM25 needs field length information to perform normalization. Elasticsearch/Lucene stores this information as **norms** for fields that support scoring.

For `text` fields, `norms` is enabled by default. It can be disabled in the mapping:

```json
{
  "mappings": {
    "properties": {
      "tag_text": {
        "type": "text",
        "norms": false
      }
    }
  }
}
```

When norms are disabled:

- Norm information is not stored for that field.
- Length normalization is no longer applied normally for the field.
- Can save some memory/index footprint.
- Scoring can change because long documents are no longer adjusted by field length as before.

Only disable norms when you have verified that the field does not need length normalization or that scoring on that field is unimportant. Do not toggle them arbitrarily on `title`/`description` fields used for ranking.

Norms are scoring metadata generated at index time; they are not something that can be recomputed accurately from a `_source` snippet at query time. If a mapping/norms change does not support in-place updates, you need to design a new index and reindex.

## 8. BM25 Is Applied Per Field

Similarity is configured per field. A `title` field can use BM25, and a `description` field can also use BM25, but each has its own statistics and lengths. This means:

- `title` has a different \(avgdl\) from `description`.
- Term document frequency is computed per field.
- The same word can have different IDFs between `title` and `description`.
- Scores from each field are combined according to the query type.

Example:

```json
{
  "title": "Elasticsearch BM25 ranking",
  "description": "BM25 uses term frequency and document length normalization..."
}
```

If the query `BM25` matches in both `title` and `description`, the total score depends on query type and boosts. Do not compare a `title` score directly against a `description` score as if they were two independent yet equivalent scales.

### 8.1. Field Boost

Query:

```http
GET /articles/_search
{
  "query": {
    "multi_match": {
      "query": "elasticsearch bm25",
      "fields": [
        "title^4",
        "summary^2",
        "body"
      ],
      "type": "best_fields"
    }
  }
}
```

`title^4` increases the weight of the `title` field. The boost is factored into score computation; it does not mean the final score is always exactly four times higher. BM25 still computes IDF, TF, and norms; the query type continues to determine how fields are combined.

### 8.2. Best Fields and Most Fields

- `best_fields` prioritizes the field with the best score; other fields can contribute via `tie_breaker`.
- `most_fields` combines scores from multiple matching fields.
- `cross_fields` treats compatible fields as parts of the same content; suitable when query terms may reside across different fields.

If you use `most_fields` across multiple subfields with nearly identical content, the same term signal may contribute multiple times. This can inflate scores unexpectedly. Choose the query type based on data structure, not merely the number of fields.

## 9. BM25 Is Not a Semantic Understanding Model

BM25 performs well at ranking based on term statistics, but it has limitations:

| Case | Why BM25 May Fall Short | Complementary Approach |
|---|---|---|
| `laptop` and `notebook` | Different tokens; does not inherently know synonyms | Synonym rules or semantic search. |
| User misspells `elastisearch` | Term does not match indexed tokens | Fuzzy query or appropriate search-as-you-type. |
| Newer documents should be prioritized | BM25 does not inherently understand publication time | Function score or freshness sorting. |
| Best-selling products should be boosted | Popularity is not part of the BM25 formula | Field value factor / function score. |
| Broad conceptual intent queries | TF/IDF relies only on term matching | Vector/semantic search or hybrid retrieval. |
| Exact SKU codes | Full-text analyzers may transform codes | Keyword field and exact term query. |

A good search system often uses BM25 as a fast retrieval layer, then combines filters, boosts, or reranking as needed.

## 10. REST Practice: Observing BM25 on a Small Dataset

The following commands run in Kibana Dev Tools or a REST client on a test cluster. A dedicated index `bm25-ranking-lab` is created to avoid affecting other data. A single primary shard is used to minimize statistical differences across shards in the lesson. Setting replicas to 0 is only suitable for a single-node lab.

### Step 1 — Create an Index with Explicit BM25

```http
PUT /bm25-ranking-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "similarity": {
      "catalog_bm25": {
        "type": "BM25",
        "k1": 1.2,
        "b": 0.75
      }
    },
    "analysis": {
      "analyzer": {
        "catalog_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "catalog_text",
        "similarity": "catalog_bm25"
      },
      "description": {
        "type": "text",
        "analyzer": "catalog_text",
        "similarity": "catalog_bm25"
      },
      "category": {
        "type": "keyword"
      },
      "popularity": {
        "type": "integer"
      }
    }
  }
}
```

`catalog_bm25` is a similarity declared in index settings and referenced from the field mapping. The example declares it explicitly so learners can see `k1` and `b`; if no similarity is declared, BM25 is still the default.

### Step 2 — Index Sample Documents

```http
POST /bm25-ranking-lab/_bulk?refresh=wait_for
{"index":{"_id":"1"}}
{"title":"Elasticsearch performance tuning","description":"A practical guide to Elasticsearch search performance and query tuning","category":"search","popularity":90}
{"index":{"_id":"2"}}
{"title":"Performance tips","description":"Elasticsearch appears once in this short article about general performance","category":"engineering","popularity":80}
{"index":{"_id":"3"}}
{"title":"Elasticsearch guide","description":"Elasticsearch search performance query tuning Elasticsearch search performance query tuning Elasticsearch","category":"search","popularity":95}
{"index":{"_id":"4"}}
{"title":"Database backup strategies","description":"Backup and recovery techniques for relational databases","category":"database","popularity":75}
```

The bulk body is NDJSON: each action and source is on its own line, not wrapped in a JSON array. Real HTTP requests require a trailing newline. Check `errors` and each item in `items`; `refresh=wait_for` ensures search sees the documents in the lab.

### Step 3 — Run a Match Query

```http
GET /bm25-ranking-lab/_search
{
  "query": {
    "match": {
      "description": "elasticsearch performance"
    }
  }
}
```

Observe:

- Which documents match both terms?
- Which documents contain a term multiple times?
- Is the word `performance` more common or rarer in this small set?
- Why can a document with a long `description` undergo length normalization?

Exact results depend on the analyzer and actual statistics. Do not hardcode order or score values in the lab because changing data or shards can change scores.

### Step 4 — Use the Explain API

Pick a document:

```http
GET /bm25-ranking-lab/_explain/3
{
  "query": {
    "match": {
      "description": "elasticsearch performance"
    }
  }
}
```

The `explanation` response can display components such as:

- Query/field boost.
- Term IDF.
- TF after saturation and length normalization.
- Term frequency in the document.
- Field length and average field length.
- Sum/combination operations across query clauses.

There is no need to memorize a specific score number. The goal is to understand **which term and which field are pushing a document up or down**.

### Step 5 — Compare Query Boost

```http
GET /bm25-ranking-lab/_search
{
  "query": {
    "multi_match": {
      "query": "elasticsearch performance",
      "fields": [
        "title^4",
        "description"
      ],
      "type": "best_fields"
    }
  }
}
```

Compare with the query searching only on `description`. If `title` contains important terms, field boost can lift that document higher. However, results still depend on IDF, TF, and query type.

### Step 6 — Profile Search When Performance Analysis Is Needed

```http
GET /bm25-ranking-lab/_search
{
  "profile": true,
  "query": {
    "match": {
      "description": "elasticsearch performance"
    }
  }
}
```

Profile provides query execution details per shard. It is useful for investigating slow queries, but it adds overhead and produces large responses; do not enable it by default on all production requests.

## 11. Inspecting Term Statistics with Term Vectors

The Term Vectors API can provide information about terms in a document:

```http
GET /bm25-ranking-lab/_termvectors/3
{
  "fields": ["description"],
  "term_statistics": true,
  "field_statistics": true,
  "positions": true,
  "offsets": true
}
```

Information can include:

- Term frequency within the document.
- Term positions and offsets if requested/available.
- Document frequency and total term frequency when term statistics are enabled.
- Field statistics such as document count and total term frequency.

Term Vectors is useful for learning and diagnosing tokenization. However, **term/field statistics from this API are only useful as relative indicators**, not exact cluster-wide statistics in all cases: they are retrieved from the shard holding the document, deleted documents are not accounted for in the same way, and the numbers may differ from how search scoring executes. Do not use Term Vectors as an absolute statistical reporting API.

## 12. Impact of Shards on BM25 Scoring

Elasticsearch distributes documents across multiple primary shards. By default, each shard can compute scores based on its local term statistics during the query phase.

This can create differences:

- Shard A has many documents containing `elasticsearch`.
- Shard B has few documents containing that word.
- Identical document content can have different local IDFs.
- If queries hit shards/replicas with different statistics, rankings can fluctuate.

The issue is more noticeable when:

- The dataset is very small while the shard count is high.
- Custom routing causes uneven tenant or document-type distribution.
- Searching across multiple indices with different corpora.
- Replicas have differing statistics due to deleted/unmerged documents.

### 12.1. `query_then_fetch`

This is the default search type. Shards compute scores using local term/document frequencies. It is usually faster, though less accurate if statistics skew significantly between shards.

### 12.2. `dfs_query_then_fetch`

You can request global term statistics collection before scoring:

```http
GET /bm25-ranking-lab/_search?search_type=dfs_query_then_fetch
{
  "query": {
    "match": {
      "description": "elasticsearch performance"
    }
  }
}
```

DFS (Distributed Frequency Search) collects statistics from relevant shards and uses the combined statistics to compute scores. This can make scoring more consistent when data distribution is skewed or when an index is small with many shards.

In return, it adds an extra round trip to shards and can slow down queries. **Do not enable DFS on every query just to get more exact scores**; first measure and confirm that the scoring issue truly stems from shard statistics.

### 12.3. Practical Handling

1. Size primary shards appropriately for storage and throughput, avoiding too many small shards.
2. Distribute data relatively evenly if relevance relies on global statistics.
3. Review custom routing and cross-index search usage.
4. Test `dfs_query_then_fetch` on problematic queries and compare relevance and latency.
5. Do not rely on a fixed `_score` value across index/refresh/merge cycles or across different indices.

## 13. Customizing BM25 Per Field

Elasticsearch allows configuring similarities in index settings and assigning them to fields via mappings.

Example:

```http
PUT /catalog-custom-bm25
{
  "settings": {
    "similarity": {
      "title_bm25": {
        "type": "BM25",
        "k1": 1.0,
        "b": 0.3
      },
      "body_bm25": {
        "type": "BM25",
        "k1": 1.5,
        "b": 0.85
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "similarity": "title_bm25"
      },
      "body": {
        "type": "text",
        "similarity": "body_bm25"
      }
    }
  }
}
```

The example intentionally sets different parameters to illustrate per-field similarity:

- Short title with low length variance: lower `b`.
- Long body with wide length variance: higher `b`.
- `k1` controls TF saturation independently per field.

This is not a recommended value set for every application. You must evaluate with a real query set and real data.

### 13.1. When Should You Change Similarity?

Only consider it when:

- Analyzer, mapping, and query correctness have been verified.
- You have inspected explain output and know whether scores come from TF, IDF, or norms.
- You have a query set and relevance labels for comparison.
- You have tried field boosts, query structure, and filters first.
- You can reindex if changes require updating mappings/norms or storage layout.

Default BM25 is usually already suitable. Other similarities such as Boolean, DFR, DFI, IB, or Language Model can be used in specialized cases, but you must understand the algorithm and test thoroughly before switching.

## 14. Combining BM25 with Business Signals

BM25 evaluates textual relevance. In product or article search, systems may also need popularity, freshness, rating, or quality.

### 14.1. Function Score with Popularity

Example:

```http
GET /bm25-ranking-lab/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "description": "elasticsearch performance"
        }
      },
      "field_value_factor": {
        "field": "popularity",
        "modifier": "log1p",
        "factor": 0.2,
        "missing": 0
      },
      "boost_mode": "sum",
      "score_mode": "sum"
    }
  }
}
```

`log1p` dampens the effect of large popularity values. `boost_mode` decides how the function score combines with the BM25 score; `score_mode` combines multiple functions if present. Parameters must be tuned to the actual value scale.

In applications, avoid letting popularity overwhelm relevance: a popular yet irrelevant product should not consistently outrank a product matching the user's intent.

### 14.2. Decay Functions for Freshness

Scores can decay gradually based on publication or update time. Decay functions such as `gauss`, `exp`, and `linear` help model decay over time distance. Example:

```http
GET /articles/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": "elasticsearch scoring"
        }
      },
      "gauss": {
        "published_at": {
          "origin": "now",
          "scale": "30d",
          "offset": "3d",
          "decay": 0.5
        }
      },
      "boost_mode": "multiply"
    }
  }
}
```

This is an example of how to incorporate freshness, not an optimal configuration for all content types. Foundational technical documentation can remain accurate even when old; freshness should be used when the business genuinely values newer content more.

## 15. Evaluating Relevance Systematically

Tuning BM25 by looking at one query and a few top hits is insufficient. You need a representative query set and repeatable evaluation.

### 15.1. Creating a Query Set

Example for a catalog:

| Query | Expected Relevant Documents | Signals to Evaluate |
|---|---|---|
| `elasticsearch` | Foundational Elasticsearch docs | IDF, title boost |
| `bm25 scoring` | Articles on BM25 scoring | TF/IDF and phrase |
| `search performance` | Search optimization | Multi-term match |
| `shard allocation awareness` | Deep dive on shards | Rare term IDF |
| `elasticsearch introduction` | Introductory article | Title/summary relevance |

For each query, assign relevance labels to several documents, for example:

- 0: not relevant.
- 1: slightly relevant.
- 2: relevant.
- 3: highly relevant.

### 15.2. Common Metrics

| Metric | Meaning |
|---|---|
| Precision@k | How many relevant results are in the top k? |
| Recall@k | Out of known relevant results, how many are found in the top k? |
| MRR | Position of the first relevant result. |
| NDCG@k | Quality of ranking order, accounting for graded relevance. |

You do not need to use every metric from day one. Choose metrics reflecting product goals: finding the right document first, improving top-10 quality, or reducing zero-result queries.

### 15.3. Rank Evaluation API

Elasticsearch provides the Rank Evaluation API to evaluate a set of queries and labeled relevant documents:

```http
POST /articles/_rank_eval
{
  "requests": [
    {
      "id": "query-bm25",
      "request": {
        "query": {
          "match": {
            "title": "bm25 scoring"
          }
        }
      },
      "ratings": [
        { "_index": "articles", "_id": "a-1001", "rating": 3 },
        { "_index": "articles", "_id": "a-1002", "rating": 1 },
        { "_index": "articles", "_id": "a-1003", "rating": 0 }
      ]
    }
  ],
  "metric": {
    "dcg": {
      "k": 10,
      "normalize": true
    }
  }
}
```

IDs and ratings in the example are illustrative data; replace them with real documents and queries. Rank Eval helps compare query or boost changes against a labeled evaluation set instead of relying on gut feel.

### 15.4. Repeatable Tuning Workflow

1. Save the query set and relevance labels as a baseline.
2. Verify mappings/analyzers to ensure queries tokenize properly.
3. Use `_explain` on misranked documents.
4. Change one variable at a time: boost, `k1`, `b`, or query structure.
5. Re-run Rank Eval and compare metrics.
6. Check search latency and cluster resources.
7. Roll out changes through staging/canary before broad adoption.
8. Keep previous configurations so you can roll back if relevance drops.

## 16. Common Misconceptions When Reading BM25

| Misconception | Reality | How to Verify |
|---|---|---|
| Words appearing many times always rank first | TF has saturation; IDF and field length also affect score | Use `_explain` to inspect TF/IDF/norms. |
| Rare words are always important | High IDF does not guarantee the term matches intent | Review query set and false positives. |
| Long documents benefit because they contain more keywords | Length normalization adjusts TF by field length | Compare \(dl\), \(avgdl\), and `b`. |
| `_score` is a relevance probability | Score is a relative ranking value, not a probability | Do not interpret score as a percentage. |
| Boost 4 means final score is multiplied by 4 | Boost combines with BM25 and query type | Use explain to see effective boost. |
| Scores can be compared across all queries | Different queries have different terms, IDFs, and structures | Compare rankings within the same use case/query. |
| Every shard must return identical scores | Local statistics and replicas can differ | Try DFS and check shard distribution. |
| Disabling norms only saves space | It also changes length normalization | Evaluate relevance before/after. |
| BM25 understands synonyms | BM25 relies on matching tokens | Use synonyms or semantic search. |
| Raising `k1`/`b` always improves results | Tuning depends on corpus and queries | Evaluate offline before rollout. |

## 17. Java and Spring Data Elasticsearch Integration

### 17.1. Java API Client: Reading Score and Hit

Java API Client example:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;

public class ArticleSearchService {
    private final ElasticsearchClient client;

    public ArticleSearchService(ElasticsearchClient client) {
        this.client = client;
    }

    public void search(String text) throws IOException {
        SearchResponse<Article> response = client.search(s -> s
                .index("articles")
                .size(10)
                .query(q -> q.match(m -> m
                    .field("title")
                    .query(text)
                )),
            Article.class
        );

        response.hits().hits().forEach(hit -> {
            System.out.println("id=" + hit.id());
            System.out.println("score=" + hit.score());
            System.out.println("article=" + hit.source());
        });
    }
}
```

`hit.score()` returns the score from the search response. Applications usually only need scores to sort and display results; do not tie business logic to fixed score thresholds without validation.

### 17.2. Explain API for Debugging

You can call the Explain API via the Java API Client to inspect why a document matched and how its score was computed. This API should be used in debug/admin tools or investigation flows, not enabled on all user search requests due to large responses and overhead.

### 17.3. Spring Data Elasticsearch

Spring Data Elasticsearch can run queries through `ElasticsearchOperations` or repositories. Conceptual example:

```java
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.SearchHits;
import org.springframework.data.elasticsearch.client.elc.NativeQuery;

public class ArticleSearch {
    private final ElasticsearchOperations operations;

    public ArticleSearch(ElasticsearchOperations operations) {
        this.operations = operations;
    }

    public SearchHits<Article> search(String text) {
        var query = NativeQuery.builder()
            .withQuery(q -> q.match(m -> m
                .field("title")
                .query(text)
            ))
            .build();

        return operations.search(query, Article.class);
    }
}
```

The example illustrates building a `NativeQuery` and receiving `SearchHits`; package and builder APIs may vary depending on your Spring Data Elasticsearch version. BM25 similarity mapping is configured on the Elasticsearch index, not computed by the repository itself.

If you need custom similarity configuration, create indices/settings/mappings through a controlled provisioning workflow before the application writes documents. Do not let multiple application instances auto-create the index concurrently with differing configurations.

## 18. Checklist When Investigating or Optimizing Ranking

**Data and Analyzers**

- Is the searched field the right type (`text` or `keyword`)?
- Are index-time and search-time analyzers compatible?
- Do stop words, stemming, or synonyms alter tokens/term frequencies?
- Does the field have appropriate norms and doc values for its purpose?

**BM25 and Query DSL**

- Which terms have high/low IDF?
- Does term frequency saturate as expected?
- Are there large field length differences?
- Do `k1` and `b` genuinely need customization?
- Do boosts and query types cause unintended score addition/duplication?
- Are filters separated from scoring clauses?

**Shards and Relevance**

- Are there too many small shards or skewed tenant distribution?
- Could replica/index statistics cause fluctuating rankings?
- Does `dfs_query_then_fetch` help, and is its cost acceptable?
- Is there a query/label set to measure relevance before and after?

**Operations**

- Are p95/p99 latency and CPU/heap monitored?
- Are explain/profile used selectively?
- Are similarity configurations and rollback procedures saved?
- Are benchmarks run on representative data rather than a few-document lab?

## 19. Practice Exercises and Self-Check Questions

### Exercise 1 — Analyzing TF, IDF, and Length Normalization

In `bm25-ranking-lab`:

1. Run the query `elasticsearch performance` on the `description` field.
2. Use `_explain` for documents 1 and 3.
3. Identify term frequency, IDF, field length, and average field length.
4. Explain why a document with many term repetitions does not necessarily rank first.

### Exercise 2 — Comparing `k1` and `b`

Create two indices with the same data:

- Index A: `k1=1.2`, `b=0.75`.
- Index B: `k1=0.5`, `b=0.2`.

Run the same query set and compare the top 10. Explain which changes come from TF saturation and which come from length normalization.

### Exercise 3 — Field Boost

Create a query across `title^4` and `description`. Try changing the boost to `title^1` and `title^8`. Use the Explain API to inspect effective boosts and rankings.

### Exercise 4 — Shard Scoring

Create a multi-shard index and skew data distribution with routing. Compare `query_then_fetch` with `dfs_query_then_fetch`. Measure both score differences and latency.

### Exercise 5 — Rank Evaluation

Create at least 5 queries and assign relevance labels to relevant documents. Change one BM25 parameter or boost and run Rank Eval to compare NDCG@10.

### Questions

1. How does TF differ from document frequency?
2. Why do rare terms have higher IDF?
3. Why does BM25 not increase scores linearly with word repetition count?
4. How does \(dl/avgdl\) affect the TF component?
5. Which two different aspects do `k1` and `b` control?
6. How does disabling norms affect length normalization?
7. Why is BM25 configured per field?
8. Why is `_score` not a probability, and why should it not be compared directly across different queries?
9. When is `dfs_query_then_fetch` useful?
10. Why do you need a query set and relevance labels before tuning?

## 20. Official References

- [Similarity settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/similarity) — Default BM25, `k1`, `b`, `discount_overlaps`, and other similarities.
- [Similarity mapping parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/similarity) — Assigning similarity to `text` or `keyword` fields.
- [Text field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/text) — Norms, analyzer, search analyzer, and mapping properties.
- [Troubleshoot search relevance](https://www.elastic.co/docs/troubleshoot/elasticsearch/troubleshooting-search-relevance) — Reading Explain API, IDF, TF, and boosts.
- [Consistent scoring](https://www.elastic.co/docs/solutions/search/full-text/search-relevance/consistent-scoring) — Shard statistics and `dfs_query_then_fetch`.
- [Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile) — Profiling queries and DFS statistics.
- [Term Vectors API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-termvectors) — Inspecting term frequencies and statistics per document/shard.
- [Rank Evaluation API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-rank-eval) — Evaluating rankings with query sets and relevance labels.

**Key Takeaway:** BM25 ranks documents based on **term frequency, term rarity, and field length**. `k1` controls TF saturation; `b` controls length normalization; norms store the information needed for scoring. `_score` is a relative ranking signal, not a probability. When results are out of order, inspect analyzers, mappings, TF/IDF/norms, and shard statistics with Explain/Profile before customizing similarity. Every change should be evaluated on a labeled query set while measuring both quality and performance.
