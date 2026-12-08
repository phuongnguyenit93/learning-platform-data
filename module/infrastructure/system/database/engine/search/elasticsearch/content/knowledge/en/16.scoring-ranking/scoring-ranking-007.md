# Explain API and Interpreting Why a Document Ranks Higher

## 1. When Search Results Look Out of Order

Suppose a user searches `"elasticsearch scoring"` in a technical documentation repository. Search returns three articles:

- Article A has title “Elasticsearch Scoring Explained” and a body focused on BM25.
- Article B has title “Search Performance” and mentions scoring only once in the body.
- Article C has title “Elasticsearch” and repeats the word “scoring” many times in a very long article.

The user expects Article A to rank first. Yet if Article C or B appears ahead of it, the engineering team needs to answer:

- Did the document actually match the query?
- Which terms generated score and which terms did not match?
- Which field did the score come from: `title`, `summary`, or `body`?
- Was the field boost applied?
- How did BM25 evaluate term frequency, IDF, and field length?
- Did a `bool.should` branch, phrase query, or `function_score` alter the rank?
- Is Search sorting by `_score` or by another business field?

The **Explain API** analyzes why a document matched a query and how Elasticsearch computed its score. It is a relevance diagnostic tool, especially valuable when tuning BM25, multi-field search, boosts, and ranking.

This lesson belongs to the **Scoring and Ranking** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module. The module covers indexing and full-text search on documents—from mappings, analyzers, Query DSL, and relevance scoring to aggregations, vector search, shards, security, and Java/Spring Data Elasticsearch integration.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish the single-document Explain API from `explain: true` on the Search API.
2. Read the `matched`, `value`, `description`, and `details` structure.
3. Interpret BM25 components such as term frequency, IDF, field length, and boosts.
4. Identify the clause or field causing one document to rank higher than another.
5. Distinguish scores from `must`/`should` from filtering conditions in `filter`.
6. Recognize when sorting, shard statistics, analyzers, or `function_score` change rankings.
7. Use `_explain`, the Profile API, and systematic diagnostic steps.
8. Integrate relevance diagnostics into internal tools using Java/Spring.

## 2. What Question Does the Explain API Answer?

The Explain API answers the question:

**“If we run this query against a document with a known ID, does Elasticsearch match it and why does it get this score?”**

A request has three parts: the target index containing the document, the document ID to inspect, and the Query DSL to explain.

```http
GET /<index>/_explain/<document-id>
{
  "query": {
    "match": {
      "title": "elasticsearch scoring"
    }
  }
}
```

The response typically contains:

- `matched`: whether the document matched the query.
- `explanation.value`: the computed score value.
- `explanation.description`: description of the operation at the current node.
- `explanation.details`: sub-components contributing to the operation.

`details` forms an explanation tree. A node can contain child nodes for each term, field, boost, similarity, or query clause.

### 2.1. Explain Is Not a Corpus-Wide Ranking Tool

The Explain API explains **one document at a time**. It does not return a list of documents ranked above or below that document, does not replace the Search API, and does not explain every UI-level decision.

To compare two documents:

1. Run the same query via the Search API to observe order and `_score`.
2. Call the Explain API for document A.
3. Call the Explain API for document B.
4. Compare explanation branches and identify the signal creating the gap.

If you need explanations for multiple hits in a single search, use `explain: true` on the Search API. This enlarges responses and increases cost; enable it only for small result sets during investigation.

### 2.2. Explain Does Not Answer Every Cause of Display Order

A higher-scoring document may still not appear first if the Search request sorts by another field. Ordering can also be affected by:

- `sort` by price, timestamp, popularity, or another field.
- `search_after`, PIT, and pagination rules.
- Collapse or post-processing steps in the application.
- Rescoring or a separate reranking layer.
- Filters, aliases, routing, and target indices.

Therefore, review Explain alongside the actual Search request. Do not infer display rank solely from a score number.

## 3. Two Ways to Use Explain

### 3.1. Explain API for a Single Document

```http
GET /articles/_explain/a-1001
{
  "query": {
    "multi_match": {
      "query": "elasticsearch scoring",
      "fields": ["title^4", "summary^2", "body"],
      "type": "best_fields"
    }
  }
}
```

You can use `POST` instead of `GET` when clients or proxies do not handle GET request bodies well:

```http
POST /articles/_explain/a-1001
{
  "query": {
    "match": {
      "title": "elasticsearch scoring"
    }
  }
}
```

These two requests are separate examples. In practice, the `query` block must match the `query` section of the Search request you are investigating.

### 3.2. Explain on the Search API

```http
GET /articles/_search
{
  "size": 5,
  "explain": true,
  "query": {
    "multi_match": {
      "query": "elasticsearch scoring",
      "fields": ["title^4", "summary^2", "body"],
      "type": "best_fields"
    }
  }
}
```

Each hit can include an `_explanation` field alongside its score. This is a convenient way to compare a small group of results within one request.

### 3.3. When to Use Which Tool?

| Need | Appropriate Tool |
|---|---|
| Check whether a specific document matches | Explain API |
| Understand why a document received a given score | Explain API |
| Compare explanations of 3–5 hits in the same query | Search API with `explain: true` |
| Find which query parts take execution time | Profile API |
| Inspect how a query gets rewritten | Validate Query API with `explain=true` |
| Evaluate ranking quality on a labeled query set | Rank Evaluation API |

These APIs complement one another; they do not answer the exact same question.

## 4. Preparing the REST Lab

Commands in this lesson run in Kibana Dev Tools or a REST client against a test cluster. Create a dedicated index `explain-ranking-lab` to avoid touching existing data.

### Step 1 — Create the Mapping

```http
PUT /explain-ranking-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "article_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": { "type": "text", "analyzer": "article_text" },
      "summary": { "type": "text", "analyzer": "article_text" },
      "body": { "type": "text", "analyzer": "article_text" },
      "category": { "type": "keyword" },
      "status": { "type": "keyword" },
      "popularity": { "type": "integer" },
      "published_at": { "type": "date" }
    }
  }
}
```

A single-primary-shard index makes BM25 statistics easier to interpret in the lab. `number_of_replicas: 0` is only for a single-node cluster; production needs replicas per availability requirements.

### Step 2 — Ingest Documents with Varying Relevance

```http
POST /explain-ranking-lab/_bulk?refresh=wait_for
{"index":{"_id":"a-1001"}}
{"title":"Elasticsearch scoring explained","summary":"Understand BM25 and relevance ranking","body":"This article explains term frequency, inverse document frequency, field length normalization and how Elasticsearch calculates scores.","category":"search","status":"published","popularity":90,"published_at":"2026-11-20T09:00:00Z"}
{"index":{"_id":"a-1002"}}
{"title":"Search performance tips","summary":"Improve query latency and cluster throughput","body":"Elasticsearch is mentioned as one tool in a broader discussion about performance. The article focuses on monitoring and infrastructure.","category":"operations","status":"published","popularity":95,"published_at":"2026-11-25T09:00:00Z"}
{"index":{"_id":"a-1003"}}
{"title":"Elasticsearch guide","summary":"A general introduction","body":"Elasticsearch scoring search relevance Elasticsearch scoring search relevance Elasticsearch scoring search relevance Elasticsearch search performance and query tuning.","category":"search","status":"published","popularity":70,"published_at":"2026-10-10T09:00:00Z"}
{"index":{"_id":"a-1004"}}
{"title":"Database backup strategies","summary":"Backup and recovery for relational databases","body":"Plan retention, snapshots, recovery tests and disaster recovery procedures.","category":"database","status":"published","popularity":80,"published_at":"2026-11-01T09:00:00Z"}
{"index":{"_id":"a-1005"}}
{"title":"Elasticsearch scoring explained","summary":"A duplicate title with a shorter body","body":"BM25 scoring.","category":"search","status":"draft","popularity":20,"published_at":"2026-11-28T09:00:00Z"}
```

The Bulk body uses NDJSON, not a JSON array. Each action and source sits on its own line; real requests require a trailing newline. Check `errors` and each element of `items`. `refresh=wait_for` makes documents searchable in the lab.

### Step 3 — Run a Baseline Query

```http
GET /explain-ranking-lab/_search
{
  "size": 10,
  "query": {
    "match": {
      "body": "elasticsearch scoring"
    }
  }
}
```

Observe:

- Which documents match both terms?
- Which documents have relevant `title`/`summary` yet few matches in `body`?
- Which documents repeat a term many times?
- Which documents have a short or long `body`?

Do not assume a fixed order or `_score` beforehand. Scores depend on analyzers, data, field statistics, shards, and version.

## 5. Reading the Explain API Response

Call Explain for document A:

```http
GET /explain-ranking-lab/_explain/a-1001
{
  "query": {
    "match": {
      "body": "elasticsearch scoring"
    }
  }
}
```

Illustrative response structure:

```json
{
  "_index": "explain-ranking-lab",
  "_id": "a-1001",
  "matched": true,
  "explanation": {
    "value": 1.23,
    "description": "sum of:",
    "details": [
      {
        "value": 0.61,
        "description": "weight(body:elasticsearch in ...), result of:",
        "details": []
      },
      {
        "value": 0.62,
        "description": "weight(body:scoring in ...), result of:",
        "details": []
      }
    ]
  }
}
```

The numbers in this JSON only illustrate response shape. Never compare these numbers against a real cluster; `description` wording and `details` depth vary by query, similarity, and Lucene/Elasticsearch version.

### 5.1. `matched`

- `true`: the document satisfied the query.
- `false`: the document exists but did not satisfy the query.

If the ID does not exist, the Explain API returns a document-not-found error rather than a `matched: false` result.

### 5.2. `explanation.value`

This is the score value explained at the current node. At the root node, it typically corresponds to the document's score for the query sent in the Explain request.

Score is a ranking value, not a probability, percentage correctness, or absolute measure of relevance. A document scoring 8 cannot automatically be interpreted as “twice as relevant” as a document scoring 4.

### 5.3. `explanation.description`

A string describing the calculation at that node. For example, it may show the sum of clauses, Boolean query result, term weight in a field, BM25 computation, or boost/function score.

Do not write production programs that depend on exact string parsing of `description`. It is human-readable diagnostic output and may change across versions.

### 5.4. `explanation.details`

A list of child components. Each component can have its own `value`, `description`, and `details`, forming a tree.

Read from root to leaves:

1. The root node tells how the overall score was combined.
2. Child nodes show which clauses or fields contributed.
3. Deeper nodes describe BM25, term frequency, IDF, norms, or boosts.
4. Compare branches to find the signal lifting one document above another.

Not every query builds the same tree shape. `match`, `multi_match`, `bool`, `function_score`, or queries with synonyms can produce different explanation structures.

## 6. Interpreting BM25 Inside Explanations

For full-text queries on `text` fields, BM25 is normally the default similarity. Explain can expose components corresponding to document term frequency, inverse document frequency, field length, BM25 parameters, and boosts.

A form of the BM25 formula for term \(t\) and document \(d\):

\[
score(t,d)=IDF(t)\cdot
\frac{f(t,d)(k_1+1)}
{f(t,d)+k_1\left(1-b+b\frac{dl}{avgdl}\right)}
\]

Where:

- \(f(t,d)\): how many times the term appears in the field.
- \(IDF(t)\): rarity of the term across documents having the field.
- \(dl\): field length of the document.
- \(avgdl\): average field length.
- \(k_1\): term frequency saturation level.
- \(b\): length normalization strength.

### 6.1. Term Frequency

If a document repeats a query term multiple times, TF can increase the score. Yet BM25 applies saturation, so later occurrences contribute progressively less. Explain helps verify whether term frequency truly caused a document to rank higher.

If document C repeats `elasticsearch scoring` many times yet still ranks below document A, check:

- Did A match additional terms or match in a boosted field?
- Does C have a much longer field penalized by length normalization?
- Does the query have `minimum_should_match`, phrase requirements, or other Boolean clauses?
- Was A boosted via `function_score` or another query clause?

### 6.2. Inverse Document Frequency

IDF is typically higher for rare terms. A word like `elasticsearch` might appear across many technical docs, whereas a specialized phrase appears in only a handful.

Explain reveals the IDF component. When a rare term pulls a document to the top, check whether that term is genuinely discriminative or just a random code/string.

### 6.3. Field Length Normalization

BM25 adjusts TF based on field length. If two documents both contain a term 3 times, yet document A has a 40-token body while document B has a 2,000-token body, 3 occurrences in the short body can be a stronger signal. Explain can expose values related to field length and norm; exact wording depends on Lucene version.

### 6.4. Boost

Boosts can enter from field boosts such as `title^4`, a clause-level query boost, or Boolean/`dis_max`/`function_score` boosts.

When an explanation branch shows a boost applied, identify which field or query clause it belongs to. Do not estimate final scores by multiplying a displayed score by a single factor if the query combines multiple layers.

## 7. Why Does Document A Rank Ahead of Document B?

Run the same query on the Search API to inspect actual order:

```http
GET /explain-ranking-lab/_search
{
  "size": 10,
  "query": {
    "multi_match": {
      "query": "elasticsearch scoring",
      "fields": ["title^4", "summary^2", "body"],
      "type": "best_fields"
    }
  }
}
```

Suppose results show A ahead of B. Investigate:

```http
GET /explain-ranking-lab/_explain/a-1001
{
  "query": {
    "multi_match": {
      "query": "elasticsearch scoring",
      "fields": ["title^4", "summary^2", "body"],
      "type": "best_fields"
    }
  }
}

GET /explain-ranking-lab/_explain/a-1002
{
  "query": {
    "multi_match": {
      "query": "elasticsearch scoring",
      "fields": ["title^4", "summary^2", "body"],
      "type": "best_fields"
    }
  }
}
```

Compare the explanation trees:

| Component | Questions to Ask |
|---|---|
| Field match | Did A match `title` while B matched only `body`? |
| Field boost | Did A receive contributions from `title^4` or `summary^2`? |
| Term frequency | Did one document repeat terms more often? |
| IDF | Which term is rare and contributing strongly? |
| Field length | Was a long `body` normalized down more heavily? |
| Boolean logic | Was there a required or optional clause only A matched? |
| Function score | Did popularity/freshness alter the final score? |

Do not stop at concluding “A has a higher score.” The goal is finding an **actionable cause** and checking whether that cause aligns with search intent.

## 8. Reading Explanations of Boolean Queries

Real-world queries frequently use `bool`:

```http
GET /explain-ranking-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "body": "elasticsearch scoring"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "published"
          }
        }
      ],
      "should": [
        {
          "match_phrase": {
            "title": {
              "query": "elasticsearch scoring",
              "boost": 3
            }
          }
        }
      ],
      "must_not": [
        {
          "term": {
            "category": "deprecated"
          }
        }
      ]
    }
  }
}
```

### 8.1. `must`

Documents must match these clauses. Scoring queries inside `must` contribute to `_score`. Explain displays score components for each clause.

### 8.2. `should`

`should` clauses are usually supplementary signals. When `bool` already contains `must` or `filter`, `should` is optional by default and boosts scores of matching documents.

If business logic requires at least one `should` clause to match, use `minimum_should_match`. When reading explanations, check whether that clause is only boosting or actually governing match eligibility.

### 8.3. `filter`

Filters decide whether a document is retained without contributing relevance score. For instance, `status=published`, `active=true`, tenant, or price range belong in filter context.

If a document is excluded by a filter, it will not appear regardless of how high its BM25 score would be. Explain on a non-matching document helps spot which filter failed; read `matched` and the corresponding explanation section.

### 8.4. `must_not`

Excludes documents matching the clause. It is not used to add relevance points. When an expected document is missing, check `must_not` as well rather than inspecting only full-text branches.

## 9. Interpreting Multi-Field Queries and Field Boosts

With the query:

```http
GET /explain-ranking-lab/_search
{
  "query": {
    "multi_match": {
      "query": "elasticsearch scoring",
      "type": "best_fields",
      "fields": [
        "title^5",
        "summary^2",
        "body"
      ],
      "tie_breaker": 0.1
    }
  }
}
```

check which field scored highest, which fields were boosted, whether secondary fields contributed via `tie_breaker`, and whether the query matched across multiple fields or just one.

### 9.1. `best_fields`

`best_fields` prioritizes the highest-scoring field; `tie_breaker` lets remaining fields contribute partially. If `title` matches well, it may drive the main score.

### 9.2. `most_fields`

`most_fields` combines scores across multiple fields. If fields are near-duplicate representations, the same signal can be counted repeatedly. Explain reveals which fields are contributing.

### 9.3. `cross_fields`

`cross_fields` fits when multiple fields represent parts of one logical attribute, typically requiring compatible analyzers. For example, first name and last name together form a person's name. Do not default to `cross_fields` across a short `title` and a long `body` that serve different roles.

### 9.4. Be Careful When Switching Query Types

When switching from `best_fields` to `most_fields` or `cross_fields`, explanation tree structures and score combination change. Compare matched document sets, top-k order, explanation branches, and query latency.

## 10. Explain with Exact Match, Phrases, and Synonyms

Not every clause uses full-text BM25 in the same way.

### 10.1. Exact Keyword Match

```http
GET /products/_explain/p-1001
{
  "query": {
    "term": {
      "sku": {
        "value": "KB-1001",
        "boost": 10
      }
    }
  }
}
```

`term` on a `keyword` field is exact matching. Explain confirms whether the clause matched and whether the boost participated. Do not interpret it as full-text BM25 on a `text` field.

### 10.2. Phrase Query

```http
GET /articles/_explain/a-1001
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "elasticsearch scoring",
        "slop": 0,
        "boost": 3
      }
    }
  }
}
```

Phrase queries care about token order and positions. If a phrase does not match, inspect analyzers, token positions, stop words, and synonym graphs. Explain shows that the document failed to match, while `_analyze` is usually the complementary step to see which tokens the query and source produced.

### 10.3. Synonym Graph

When a search analyzer uses `synonym_graph`, queries can expand into multiple token paths. Explain reflects the query constructed from the analyzer and may show multiple term/phrase branches. Do not try to reconstruct an entire synonym rule from a single description string; inspect `_analyze` first, then match against the explanation tree.

## 11. Explain When Using `function_score`

Suppose a system needs to combine text relevance with popularity:

```http
GET /explain-ranking-lab/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "body": "elasticsearch scoring"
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

When calling the Explain API with the same query, the explanation tree reveals the original query score, the value from `field_value_factor`, the transformed result such as `log1p`, and how `score_mode`/`boost_mode` combined them.

If popular documents rank first despite weaker textual relevance, inspect whether the popularity branch contributes too much.

### 11.1. Distinguishing `score_mode` and `boost_mode`

- `score_mode`: combines multiple function scores when several functions exist.
- `boost_mode`: combines the function score with the base query score.

Modes like `sum`, `multiply`, `avg`, `max`, `min`, or `replace` produce distinct behaviors. Explain exposes the components, yet you need to understand the request configuration to interpret the combination operation.

### 11.2. Script Score and Decay

`script_score` and decay functions can inject business signals into scores. They also make explanations more complex and can increase CPU cost. Use them only when signals carry clear value, bound candidate scope, and measure performance.

Never let clients supply arbitrary Painless scripts. Scripts should be owned, reviewed, and tested by the service.

## 12. Sorting Can Make Display Order Differ from Score

Suppose a Search request is:

```http
GET /explain-ranking-lab/_search
{
  "sort": [
    { "popularity": "desc" }
  ],
  "query": {
    "match": {
      "body": "elasticsearch scoring"
    }
  }
}
```

Results are ordered by `popularity`, not `_score` as the primary criterion. When sorting by a field, Elasticsearch does not necessarily track scores unless requested; `track_scores: true` can return scores on hits, yet **does not change the sort order**.

To put relevance first and use popularity only as a tie-breaker:

```http
GET /explain-ranking-lab/_search
{
  "track_scores": true,
  "sort": [
    { "_score": "desc" },
    { "popularity": "desc" }
  ],
  "query": {
    "match": {
      "body": "elasticsearch scoring"
    }
  }
}
```

When users report “a low-scoring document still ranks first,” check `sort` before adjusting BM25. Display order might be governed by a field sort rather than relevance.

## 13. Analyzers and Mappings: Source of Many Surprises

Explain only explains the analyzed and executed query. If input tokens are not what you expect, inspect analyzers.

### 13.1. Using `_analyze`

```http
POST /explain-ranking-lab/_analyze
{
  "field": "body",
  "text": "Elasticsearch scoring"
}
```

Check which tokens the query splits into, how casing and diacritics are handled, whether stop-word/stemming/synonym filters exist, and whether `search_analyzer` differs from index-time `analyzer`.

### 13.2. Inspecting Mappings

```http
GET /explain-ranking-lab/_mapping

GET /explain-ranking-lab/_settings
```

Verify that the queried field is actually `text`, `analyzer`/`search_analyzer` names are correct, which `similarity` is assigned, whether `norms` are disabled, and whether field boosts target the intended fields.

### 13.3. When Term Vectors Are Needed

```http
GET /explain-ranking-lab/_termvectors/a-1001
{
  "fields": ["body"],
  "term_statistics": true,
  "field_statistics": true,
  "positions": true,
  "offsets": true
}
```

Term Vectors helps inspect tokens, in-document frequencies, and some term/field statistics. It is a supplementary diagnostic tool, not a replacement for Explain. Returned statistics can be specific to the shard holding the document and do not always reflect cluster-wide statistics.

## 14. Shard Statistics and Differences Between Explain and Search

In distributed search, scores can be affected by per-shard term statistics. With `query_then_fetch`, each shard generally computes scores using local statistics. If document distribution across shards is skewed, IDFs can differ.

### 14.1. When Does This Become Noticeable?

- An index has many small shards.
- A term is common on one shard yet rare on another.
- Custom routing creates uneven tenant or document-type distributions.
- Search runs across multiple indices with differing corpora.

### 14.2. Trying `dfs_query_then_fetch`

```http
GET /explain-ranking-lab/_search?search_type=dfs_query_then_fetch
{
  "query": {
    "match": {
      "body": "elasticsearch scoring"
    }
  }
}
```

DFS collects term statistics from participating shards before computing scores, which can yield more consistent scores when local statistics skew. It adds an extra round trip and can raise latency.

When investigating a document, compare the Explain API and Search request under identical target, routing, and search type conditions. If Search uses DFS while Explain runs in single-shard context, do not expect every score number to match identically.

### 14.3. Do Not Compare `_score` as a Global Scale

Score depends on the analyzed query and terms, index/shard/corpus statistics, similarity/mapping/analyzer, boosts/Boolean logic, and `function_score`/rescoring.

Therefore, do not set thresholds like `_score > 5` to claim a result is “definitely relevant” across arbitrary queries/indices. If a business threshold is needed, calibrate it for the specific query set and use case.

## 15. How Do Explain, Profile, and Validate Query Differ?

| Tool | Primary Question | Not Used For |
|---|---|---|
| Explain API | Why did this document match and get this score? | Measuring exact cluster-wide query execution time. |
| Search `explain: true` | Why did each hit in a search response get its score? | Enabling by default on every production request. |
| Profile API | Which components did the query execute and where was time spent? | Replacing relevance explanations. |
| Validate Query API | Is the query valid and how is it rewritten? | Explaining a specific document's score. |
| Rank Evaluation API | Did query changes improve ranking on a labeled set? | Replacing single-document root-cause analysis. |

### 15.1. Profile API

```http
GET /explain-ranking-lab/_search
{
  "profile": true,
  "query": {
    "multi_match": {
      "query": "elasticsearch scoring",
      "fields": ["title^4", "summary^2", "body"]
    }
  }
}
```

Profile returns detailed per-shard query execution timings. It is useful when search is slow, though profiling adds overhead and produces large responses. Use it in investigative environments or on representative sample requests.

### 15.2. Validate Query API

```http
GET /explain-ranking-lab/_validate/query?explain=true
{
  "query": {
    "multi_match": {
      "query": "elasticsearch scoring",
      "fields": ["title^4", "summary^2", "body"]
    }
  }
}
```

Validate verifies query validity and reveals query rewriting. It does not explain why one specific document ranks ahead of another.

### 15.3. Rank Evaluation API

When changing boosts or query types, evaluate across a query set with relevance labels. Rank Eval computes metrics such as DCG/NDCG or precision/recall depending on metric configuration. Explain diagnoses a single case; Rank Eval measures changes across a suite of cases.

## 16. Workflow for Investigating “Why Does Document A Rank First?”

When receiving an anomalous ranking report, proceed in order:

1. **Capture the exact Search request:** query, target, routing, `sort`, search type, rescore, collapse, and pagination.
2. **Verify the result set:** confirm documents truly matched and whether ordering is controlled by `_score` or a field sort.
3. **Run Explain on the higher-ranked document:** inspect clauses, fields, and score components.
4. **Run Explain on the lower-ranked document:** use the exact same query and target/routing conditions.
5. **Check analyzers:** run `_analyze` on the query and inspect field mappings.
6. **Check BM25:** TF, IDF, norms, field lengths, and similarity.
7. **Check Boolean logic:** `must`, `should`, `filter`, `must_not`, `minimum_should_match`.
8. **Check boosts/`function_score`:** field boost, query boost, popularity, freshness, or `script_score`.
9. **Check shard statistics:** consider `dfs_query_then_fetch` if skewed statistics are suspected.
10. **Propose a small change:** vary one knob at a time, e.g., `title` boost or `should` clause.
11. **Re-evaluate:** run the query set, Rank Eval, and latency benchmarks.
12. **Document findings:** save request, document IDs, explanations, and tested changes for reproducibility.

### Diagnostic Record Table

| Field | Information to Record |
|---|---|
| Query ID | Query name or request correlation ID |
| Query DSL | Normalized search body |
| Target | Index/alias and routing |
| Documents A/B | `_index`, `_id`, score, and rank |
| Match status | `matched` true/false |
| Main explanation | Major contributing branches |
| Analyzer | Query and field tokens |
| Sort | `_score` or another field |
| Root cause | Field boost, TF, IDF, norms, filter, function score, etc. |
| Change | Query/mapping/similarity change |
| Evaluation | Before/after relevance metrics and latency |

## 17. Java API Client Integration

### 17.1. Explaining a Single Document

Example using the Elasticsearch Java API Client:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.ExplainResponse;
import java.io.IOException;

public class SearchDiagnostics {
    private final ElasticsearchClient client;

    public SearchDiagnostics(ElasticsearchClient client) {
        this.client = client;
    }

    public void explainArticle(String articleId) throws IOException {
        ExplainResponse<Article> response = client.explain(e -> e
            .index("explain-ranking-lab")
            .id(articleId)
            .query(q -> q.match(m -> m
                .field("body")
                .query("elasticsearch scoring")
            ))
        , Article.class);

        System.out.println("matched=" + response.matched());
        if (response.matched() && response.explanation() != null) {
            System.out.println("score=" + response.explanation().value());
            System.out.println("reason=" + response.explanation().description());
        }
    }
}
```

The example illustrates the typed client. Builder names or response types may vary across Java API Client versions; use dependencies compatible with your project's Elasticsearch server.

### 17.2. Search with Explain

```java
var response = client.search(s -> s
        .index("explain-ranking-lab")
        .size(5)
        .explain(true)
        .query(q -> q.match(m -> m
            .field("body")
            .query("elasticsearch scoring")
        )),
    Article.class
);

response.hits().hits().forEach(hit -> {
    System.out.println(hit.id() + " score=" + hit.score());
    System.out.println(hit.explanation());
});
```

Search with explain suits internal debugging tools. Do not enable it on public traffic because responses can become large and expose internal ranking details.

## 18. Spring Data Elasticsearch

Spring Data Elasticsearch can execute searches via `ElasticsearchOperations` or the Java API Client. When specialized Explain API calls are needed, you can invoke the configured Java API Client in the application; repository abstractions do not necessarily expose every Elasticsearch diagnostic endpoint.

Example service using the Java API Client inside a Spring application:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.ExplainResponse;
import org.springframework.stereotype.Service;
import java.io.IOException;

@Service
public class SearchExplainService {
    private final ElasticsearchClient client;

    public SearchExplainService(ElasticsearchClient client) {
        this.client = client;
    }

    public ExplainResponse<Article> explain(String index, String id)
            throws IOException {
        return client.explain(e -> e
            .index(index)
            .id(id)
            .query(q -> q.match(m -> m
                .field("body")
                .query("elasticsearch scoring")
            ))
        , Article.class);
    }
}
```

In production, never accept arbitrary `index`, field names, or raw Query DSL from external callers. Whitelist debuggable indices, restrict permissions, and audit usage. Explanations can reveal fields, query structure, and internal ranking signals.

## 19. Common Errors and Fixes

| Symptom | Possible Cause | Fix |
|---|---|---|
| Explain returns `matched: false` | Document failed the query | Check query, filters, `must_not`, and analyzers. |
| Explain reports document not found | Wrong index/ID or missing routing | Verify `_index`, `_id`, and custom routing. |
| Explain score differs from Search score | Different query/target/routing/search type or shard stats | Use identical query and conditions; check DFS and shards. |
| Document ranks first despite low text relevance | Sort field, `function_score`, or another boost | Check Search request, `sort`, and scoring branches. |
| Field boost has no expected effect | Query type, field mapping, or field did not match | Use Explain and `_analyze`; confirm right field. |
| A term is missing from explanation | Analyzer dropped/transformed term or document lacks token | Run `_analyze`, inspect mapping and Term Vectors. |
| Explanation is huge | Many fields/clauses or large synonym expansion | Shrink query and number of documents debugged. |
| Query is slow but Explain shows no timing | Explain explains score, not execution performance | Use the Profile API and metrics. |
| Profile runs slower than normal | Profiling adds overhead | Enable only for investigation requests, never broadly. |
| Scores fluctuate across shards | Local term statistics or skewed data distribution | Inspect routing/shards; test DFS if justified. |
| `filter` does not increase score | Filter context contributes no score | Put boostable signals in scoring clauses, mandatory rules in filters. |
| `_score` mismatches UI order | UI sorts by another field or reranks externally | Inspect `sort` and post-Elasticsearch application logic. |

## 20. Pre-Change Ranking Checklist

**Request**

- Has the exact production Search request been captured?
- Does the target point to the right index/alias?
- Do routing, search type, and `sort` match production?
- Is there any rescore, collapse, or post-search reranking logic?

**Document**

- Are `_index` and `_id` confirmed?
- Does Explain report `matched: true`?
- Was the same query run for both the higher-ranked and lower-ranked documents?

**Scoring**

- Which fields contribute score?
- Do TF/IDF/norms explain the score difference?
- Are boosts, `should`, phrases, and `function_score` behaving as intended?
- Is a filter being mistaken for a scoring signal?

**Mapping and Distribution**

- Do analyzers produce the expected tokens?
- Are similarity/norms configured properly?
- Do shard statistics or routing cause differences?

**Change and Evaluation**

- Are you changing only one variable per experiment?
- Do you have a query set and relevance labels?
- Have Rank Eval and latency been compared?
- Is the previous configuration recorded for rollback?

## 21. Practice Exercises and Self-Check Questions

### Exercise 1 — Explaining Two Documents

In `explain-ranking-lab`, run the same `elasticsearch scoring` query for `a-1001` and `a-1002`.

1. Compare `matched`.
2. Compare `explanation.value`.
3. Locate the term frequency and IDF branches.
4. Identify which field generated most of the score.
5. Write a short explanation of why the higher document ranked first.

### Exercise 2 — Title Boost

Run `multi_match` with `title^1`, then `title^5`. Run Explain on the same document before and after. Record changes in score and top-k rank.

### Exercise 3 — `filter` or `should`?

Create two queries:

- `active=true` inside `filter`.
- A boosted `should` branch for `active=true`.

Compare hit sets and scores. Explain why status conditions usually belong in `filter` rather than merely a boost.

### Exercise 4 — Function Score

Add `field_value_factor` on `popularity`. Explain two documents with different text relevance and different popularity. Identify when popularity overwhelms BM25.

### Exercise 5 — Sort and Score

Run a query sorted by `popularity`, then re-run sorting by `_score` before `popularity`. Explain why the order changes even though the query did not change.

### Questions

1. How does the Explain API differ from `explain: true` on the Search API?
2. How does `matched: false` differ from a document-not-found error?
3. What do `explanation.value`, `description`, and `details` represent?
4. Why should you not parse `description` strings for production logic?
5. How does BM25 factor TF, IDF, and field length into the score?
6. Why does `filter` not increase `_score`?
7. When is `should` optional and when is `minimum_should_match` needed?
8. Why does Explain not necessarily explain display order if a field sort is active?
9. How does the Profile API differ in purpose from the Explain API?
10. When should you test `dfs_query_then_fetch`?
11. Why must you check analyzers before adjusting boosts?
12. Why should Explain/Profile be restricted to internal diagnostic tools?

## 22. Official References

- [Explain API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-explain): explains whether a document matches a query and how its score is calculated.
- [Explain search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/explain-search-results): enabling explanations on Search API hits.
- [Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile): analyzing query execution timing.
- [BM25 similarity](https://www.elastic.co/docs/reference/elasticsearch/index-settings/similarity): `k1`, `b`, and similarity configuration.
- [Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query): searching across multiple fields and combining scores.
- [Bool query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query): `must`, `should`, `filter`, `must_not`.
- [Rank Evaluation API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-rank-eval): evaluating ranking quality across a labeled query set.
- [Consistent scoring](https://www.elastic.co/docs/solutions/search/full-text/search-relevance/consistent-scoring): impact of shard statistics and DFS.

**Key Takeaway:** The Explain API answers why a document matched and received its score. Read the `explanation` tree from the root down to terms, fields, boosts, and functions; compare two documents using the exact same query; and inspect analyzers, filters, sorting, and shard statistics. Explain clarifies relevance, Profile breaks down execution cost, and Rank Evaluation measures quality on a labeled query set. Picking the right tool for the right question lets you tune rankings on evidence rather than guessing boosts.
