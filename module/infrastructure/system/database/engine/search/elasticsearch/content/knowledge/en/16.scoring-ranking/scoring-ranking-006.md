# Rescoring a Candidate Set and Latency Trade-Offs in Elasticsearch

## 1. Objectives and Context

This lesson belongs to the **Scoring and Ranking** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. Elasticsearch indexes documents and searches using Query DSL, analyzers, relevance scoring, aggregations, and vector search. When a system holds millions of documents, running a complex ranking computation over every matching document can consume high CPU and increase latency. A common strategy is **two-phase retrieval**: an initial query retrieves a broad candidate set, and then a **rescore** step recalculates scores and refines ordering on a small slice of top candidates.

This lesson focuses on the **Rescore API** and tuning `window_size` to balance ranking quality against latency. You will learn how to:

1. Distinguish retrieval in the query phase from rescoring in the subsequent phase.
2. Understand `window_size` as the number of top documents rescored **per shard**.
3. Use a query rescorer with `match_phrase`, `slop`, `query_weight`, `rescore_query_weight`, and `score_mode`.
4. Design an initial query with high recall, then use a more precise query to improve precision.
5. Recognize the limitation: rescoring cannot find documents outside the candidate set selected by the query phase.
6. Evaluate the impact of shard count, pagination, sorting, and multiple rescore steps.
7. Measure candidate recall, Precision@k, MRR/nDCG, and P50/P95/P99 latency.
8. Integrate rescoring in Java/Spring Boot and operate it safely.

> **Core principle:** The query phase determines which documents become candidates. Rescoring only adjusts the scores/ordering of a top-candidate window on each shard. Too small a window can miss relevant documents; too large a window increases rescoring work and latency.

## 2. Why Is Rescoring Needed?

A product search system might use `multi_match` across name and description, combined with filters for category, inventory, and tenant. The query phase must be fast and broad enough to retrieve most relevant documents.

Then, a more expensive query can evaluate more precisely:

- Are the words in the product name in the right order?
- Are important words close to one another?
- Does the product name match better than the description?
- Should an exact phrase be prioritized over scattered terms?

For example, when a user searches:

~~~text
tai nghe bluetooth chống ồn
~~~

The query phase uses `OR` to find documents containing some matching terms. The rescore phase uses `match_phrase` on `name` to prioritize documents whose phrase is close to the search query.

### 2.1. Two-Phase Retrieval

~~~mermaid
flowchart TD
    Q["User query"] --> FIRST["Query phase: broad, fast query"]
    FIRST --> CAND["Top candidates per shard"]
    CAND --> WINDOW["Limit window_size"]
    WINDOW --> SECOND["Rescore phase: more precise query"]
    SECOND --> MERGE["Coordinator merges results"]
    MERGE --> RANK["Final ranked list"]
    RANK --> OUT["Search response"]
~~~

- **Query phase:** runs the main query, applies analyzers and filters, and computes initial scores.
- **Candidate window:** each shard retains a number of top documents by initial score.
- **Rescore phase:** runs the secondary query over those candidates and combines the new score with the old score.
- **Final ranking:** rescored results enter the merge step and are returned to the client.

Rescoring fits when the secondary query is more expensive than the initial query, yet offers clear value when applied to a small subset.

### 2.2. Comparison with Other Scoring Mechanisms

| Mechanism | Scope | Goal |
|---|---|---|
| Regular query phase | All documents matching the query | Baseline retrieval and scoring |
| `rescore` | Top `window_size` documents per shard | Refine ranking after retrieval |
| `function_score` | Documents matching inner query | Combine score with functions/features |
| `script_score` | Documents matching inner query | Compute score via script; can be resource-heavy |
| `rank_feature` | Documents with indexed feature | Boost/adjust score via ranking signals |
| `constant_score` | Documents matching filter | Assign a fixed score |
| Sort by field | Matched document set | Order by price, time, popularity, or another field |

`rescore` does not replace the query phase. It is a candidate reranking step after retrieval has built the candidate set.

## 3. Candidate Generation: The Query Phase Must Have High Recall

Rescoring can only improve the ranks of documents already inside the candidate window. If the initial query is too strict and fails to include a relevant document in the candidate set, rescoring cannot fetch that document from the index on its own.

Therefore, the query phase should prioritize **candidate recall**:

- Use `match`/`multi_match` with an appropriate `operator` and `minimum_should_match`.
- Put mandatory business conditions in `bool.filter`.
- Avoid requiring an exact phrase in the first stage if the goal is gathering broad candidates.
- Ensure analyzers emit tokens matching how users type queries.
- Verify queries do not accidentally drop documents via filters, tenant, status, or date ranges.

Query phase example:

~~~http
GET /catalog-products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "tai nghe bluetooth chống ồn",
            "fields": ["name^3", "description"],
            "type": "best_fields",
            "operator": "or",
            "minimum_should_match": "2<-25% 9<-3"
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } },
        { "range": { "price_minor": { "lte": 3000000 } } }
      ]
    }
  },
  "size": 10
}
~~~

The query above may return many partially relevant documents. That is intentional for candidate generation. A strict phrase query will be used in the rescore step to promote documents with better-matching names.

### 3.1. Filters Must Be in the First Stage

If `category`, `available`, `tenant_id`, or access permissions are mandatory constraints, put them in `bool.filter` of the query phase. Rescore must not be used to replace authorization or business constraints.

The rescore query only evaluates candidates; it does not make a document excluded in the query phase eligible. The backend must construct tenant/owner filters from an authenticated security context.

### 3.2. Candidate Recall and Final Ranking Are Two Different Measurements

- **Candidate Recall@W:** fraction of relevant documents present in the candidate window before rescoring.
- **Final Precision@k / Recall@k:** quality of the list after rescoring.
- **MRR/nDCG:** ordering quality of final results.

If candidate recall is low, making rescoring more complex will not solve the root cause. Fix the query phase or enlarge the candidate window first.

## 4. Rescore API and `window_size`

Rescore is declared at the top level of the Search API, alongside `query`, `sort`, `aggs`, and other search request parameters.

General structure:

~~~json
{
  "query": {
    "match": {
      "description": "tai nghe bluetooth"
    }
  },
  "rescore": {
    "window_size": 100,
    "query": {
      "rescore_query": {
        "match_phrase": {
          "name": "tai nghe bluetooth"
        }
      }
    }
  }
}
~~~

### 4.1. `window_size` Is a Per-Shard Window

`window_size` specifies the number of top documents on **each shard** passed into rescoring. It is neither the cluster-wide total nor the response `size`.

For example, a cluster with 4 shards and `window_size: 100`:

- Each shard can pass up to 100 candidates into rescoring if enough hits exist.
- Cluster-wide, up to roughly 400 candidates can be rescored.
- The coordinator then merges and returns hits according to `from`/`size`.

Actual numbers depend on how many documents match on each shard. This is why you cannot look at `window_size: 100` and assume the whole cluster processes only 100 documents in this step.

### 4.2. `size` and `window_size` Are Different

| Parameter | Meaning |
|---|---|
| `size` | Number of hits the client requests in the response |
| `from` | Starting offset of the result page |
| `window_size` | Number of top candidates per shard that get rescored |

For instance, `size: 10`, `window_size: 100` means the client receives 10 final results while each shard can rescore 100 candidates before the coordinator picks the winners.

If `window_size` is set to 10, the rescore query inspects only a tiny window per shard. Documents with lower initial scores will not be promoted by rescore even if the phrase query matches them very well.

### 4.3. Choosing Too Small or Too Large a Window

| Configuration | Benefit | Risk |
|---|---|---|
| Very small window | Fewer documents rescored, lower cost | Relevant candidates may fall outside the window |
| Moderate window | Balances quality and latency | Needs benchmarking on real data |
| Large window | Higher chance relevant candidates enter rescoring | Higher CPU, memory/work, and latency |
| Overly large window | Little extra benefit once candidate recall saturates | Secondary query runs on far too many documents |

Specify `window_size` explicitly in production to avoid relying on version defaults or accidentally altering behavior on upgrades.

## 5. Query Rescorer: Using `match_phrase` to Refine Ranking

The query rescorer is the common rescore type. It accepts a secondary query in `rescore_query`, along with parameters for score combination.

Example:

~~~http
GET /catalog-products/_search
{
  "query": {
    "multi_match": {
      "query": "tai nghe bluetooth chống ồn",
      "fields": ["name^3", "description"],
      "type": "best_fields",
      "operator": "or"
    }
  },
  "rescore": {
    "window_size": 100,
    "query": {
      "rescore_query": {
        "match_phrase": {
          "name": {
            "query": "tai nghe bluetooth chống ồn",
            "slop": 1
          }
        }
      },
      "query_weight": 0.7,
      "rescore_query_weight": 1.5,
      "score_mode": "total"
    }
  },
  "size": 10
}
~~~

Explanation:

- The initial query retrieves candidates across `name` and `description`.
- `window_size: 100` allows rescoring up to 100 candidates per shard.
- `match_phrase` evaluates the phrase in `name`.
- `slop: 1` permits one token-position shift per phrase query semantics.
- `query_weight: 0.7` scales the original query score.
- `rescore_query_weight: 1.5` scales the rescore query score.
- `score_mode: total` combines weighted scores via addition.

Documents containing the phrase close to the query in the product name can be promoted above documents with scattered terms in the description.

### 5.1. Phrase Query Does Not Mean Exact String

`match_phrase` analyzes the query and inspects token positions. It does not compare the raw JSON string verbatim. Behavior depends on analyzers, stopwords, synonyms, position increments, and `slop`.

If you need an exact match on a code or identifier string, use a `keyword` field and an appropriate query; do not use phrase rescoring in place of exact-value checks.

### 5.2. Choose a Sufficiently Targeted Rescore Query

The rescore query should add signals the query phase did not score strongly. Examples:

- `match_phrase` on `name` to prioritize exact phrases.
- `match_phrase` on `title` with small `slop` to reward nearby terms.
- `multi_match` targeting a higher-priority field.
- `bool` combining phrase, term, and appropriate signals.

Do not repeat the exact same query phase without a clear reason; if both stages evaluate identical signals, rescore may only rescale scores without improving order.

## 6. Weights and `score_mode`

The query rescorer has two key weights:

- `query_weight`: weight applied to the query phase score.
- `rescore_query_weight`: weight applied to the rescore query score.

`score_mode` specifies how the two weighted scores combine.

| `score_mode` | General Meaning | When to Consider |
|---|---|---|
| `total` | Adds weighted scores | Keep base signal and add phrase signal |
| `multiply` | Multiplies scores | Both signals must strongly influence the result |
| `avg` | Averages per API combination rules | Balance two scores |
| `max` | Picks the larger score | Keep the strongest signal |
| `min` | Picks the smaller score | Constrain results by the weaker signal |

`total` example:

~~~json
{
  "query_weight": 0.7,
  "rescore_query_weight": 1.5,
  "score_mode": "total"
}
~~~

If the original query has a high score, it still contributes to the final result. If the rescore query produces a high score with a larger weight, it can substantially reshape rankings.

### 6.1. Do Not Compare Weights While Ignoring Score Scales

`query_weight: 0.7` and `rescore_query_weight: 1.5` do not mean the rescore query is always twice as important as the base query. Raw scores from the two queries can have different distributions. A `match_phrase` can generate larger or smaller scores depending on field length, term frequency, analyzer, and similarity.

Therefore:

1. Collect original and rescored scores on a gold set.
2. Inspect top-k and phrase-match vs. non-phrase-match cases.
3. Test several weights in a controlled manner.
4. Measure NDCG/MRR and latency.
5. Choose configurations by result quality, not raw weight ratios.

### 6.2. When to Use Each `score_mode`?

- **`total`:** usually an intuitive starting point when keeping BM25 and adding a phrase bonus.
- **`multiply`:** check carefully because a very small or zero score can drastically shrink the combined score.
- **`avg`:** helpful when blending two signals via averaging; inspect score scales.
- **`max`:** either strong signal can carry the result.
- **`min`:** the weaker signal caps the final score, typically used only with clear intent.

Verify supported enum values in your Elasticsearch version. Do not assume all rescorer types or plugins share the same `score_mode` set.

## 7. Lab: Comparing Before and After Rescore

### 7.1. Create the Practice Index

~~~http
PUT /catalog-rescore-lab
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "catalog_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "analyzer": "catalog_text",
        "search_analyzer": "catalog_text"
      },
      "description": {
        "type": "text",
        "analyzer": "catalog_text",
        "search_analyzer": "catalog_text"
      },
      "category": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "available": { "type": "boolean" },
      "price_minor": { "type": "long" }
    }
  }
}
~~~

`number_of_replicas: 0` lets the lab run on a single-data-node cluster. Two primary shards help illustrate how `window_size` applies per shard; production must size shards and replicas for capacity, availability, and workload.

### 7.2. Ingest Sample Documents

~~~http
PUT /catalog-rescore-lab/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth chống ồn",
  "description": "Tai nghe không dây có chống ồn chủ động, pin lâu và kết nối ổn định",
  "category": "audio",
  "brand": "Acme",
  "available": true,
  "price_minor": 1590000
}
~~~

~~~http
PUT /catalog-rescore-lab/_doc/P002?refresh=wait_for
{
  "product_id": "P002",
  "name": "Tai nghe Bluetooth thể thao",
  "description": "Tai nghe chống nước dành cho chạy bộ, kết nối ổn định",
  "category": "audio",
  "brand": "RunSound",
  "available": true,
  "price_minor": 1190000
}
~~~

~~~http
PUT /catalog-rescore-lab/_doc/P003?refresh=wait_for
{
  "product_id": "P003",
  "name": "Loa Bluetooth mini",
  "description": "Loa di động kết nối Bluetooth và pin sạc",
  "category": "speaker",
  "brand": "Acme",
  "available": true,
  "price_minor": 790000
}
~~~

~~~http
PUT /catalog-rescore-lab/_doc/P004?refresh=wait_for
{
  "product_id": "P004",
  "name": "Tai nghe có dây",
  "description": "Tai nghe chụp tai dùng jack âm thanh",
  "category": "audio",
  "brand": "SoundPro",
  "available": false,
  "price_minor": 490000
}
~~~

This small dataset only demonstrates query mechanics. To test `window_size`, add more documents ensuring cases with strong phrase matches, scattered term matches, description-only matches, and irrelevant documents.

### 7.3. Run Query Phase Without Rescore

~~~http
GET /catalog-rescore-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "tai nghe bluetooth chống ồn",
            "fields": ["name^3", "description"],
            "type": "best_fields",
            "operator": "or"
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } }
      ]
    }
  },
  "size": 10
}
~~~

Record IDs, `_score`, and top-10 order. This is the baseline for comparison.

### 7.4. Re-Run with Rescore

~~~http
GET /catalog-rescore-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "tai nghe bluetooth chống ồn",
            "fields": ["name^3", "description"],
            "type": "best_fields",
            "operator": "or"
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } }
      ]
    }
  },
  "rescore": {
    "window_size": 50,
    "query": {
      "rescore_query": {
        "match_phrase": {
          "name": {
            "query": "tai nghe bluetooth chống ồn",
            "slop": 1
          }
        }
      },
      "query_weight": 0.7,
      "rescore_query_weight": 1.5,
      "score_mode": "total"
    }
  },
  "size": 10
}
~~~

Compare against the baseline:

- Which documents moved up?
- Did the phrase query match product names as expected?
- Did description-only matches drop too far?
- Were any relevant documents dropped already during the query phase?
- Did scores shift too sharply due to rescore weights?

With a tiny lab dataset, all hits may fit in the window; to observe differences between window 10 and 50, generate a larger dataset distributed across multiple shards.

### 7.5. Experiment with Multiple `window_size` Values

Run the same query with windows:

~~~text
window_size = 10
window_size = 25
window_size = 50
window_size = 100
window_size = 200
~~~

For each setting, record:

| Configuration | Candidate Recall@W | NDCG@10 | P95 latency | CPU/query |
|---|---:|---:|---:|---:|
| 10 | Measure | Measure | Measure | Measure |
| 25 | Measure | Measure | Measure | Measure |
| 50 | Measure | Measure | Measure | Measure |
| 100 | Measure | Measure | Measure | Measure |
| 200 | Measure | Measure | Measure | Measure |

Do not fill the table with guessed estimates; measure on a cluster and representative dataset. Find the point where quality begins to plateau while latency remains within the SLO.

## 8. Per-Shard Rescoring and Impact of Shard Count

### 8.1. Why Is the Window Calculated Per Shard?

The query phase executes on shards. Each shard produces its own top-candidate set. Rescoring runs on that window before the coordinator merges results.

If an index has 5 shards and `window_size: 100`, each shard can rescore up to 100 documents. Total processed candidates can reach roughly 500 documents if each shard has enough hits.

Therefore:

- Increasing shard count can increase total rescored candidates when keeping the same window.
- A shard with few hits may not fill the entire window.
- Skewed data distribution can force one shard to process more candidates than others.
- Changing shard count can alter the candidate set and final ordering.

### 8.2. Shard Skew

If one tenant or category concentrates heavily on a single shard, that shard's rescore window holds more competing documents. Monitor document distribution, shard sizes, routing, and query workloads. Do not merely tune global window size when the root cause is shard skew.

### 8.3. Score Statistics Across Shards

BM25 uses term and field statistics. In sharded data, statistics can differ across shards; both the query phase and rescoring are affected by search configuration and data distribution. If relevance issues occur across shards, inspect routing, shard distribution, and consider an appropriate search type such as `dfs_query_then_fetch` when measurements demonstrate clear benefit. DFS incurs an extra round trip and does not replace sound shard design.

## 9. Pagination, Sorting, and Usage Limits

### 9.1. Pagination Requires a Sufficiently Large Window

Rescoring applies only to top candidates per shard. When using `from` and `size`, if later pages should also be rescored, the window must be large enough to cover the returned page range.

Example:

~~~http
GET /catalog-rescore-lab/_search
{
  "from": 20,
  "size": 10,
  "query": {
    "match": {
      "description": "tai nghe bluetooth"
    }
  },
  "rescore": {
    "window_size": 50,
    "query": {
      "rescore_query": {
        "match_phrase": {
          "name": "tai nghe bluetooth"
        }
      }
    }
  }
}
~~~

With `from: 20` and `size: 10`, a window of 50 is an illustrative size large enough to cover the page range on each shard. During pagination, keep `window_size` consistent across requests of the same query flow and check documentation for your Elasticsearch version.

Deep pagination with large `from` can require huge windows, driving rescoring cost sharply higher. Limit pagination depth or design appropriate UX/`search_after` flows; do not combine rescore with `search_after` or scroll without verifying support and semantics in your deployed version.

### 9.2. Rescore and Field Sorting

Rescore is designed to refine ordering based on `_score`. If a request sorts purely by a field like `price_minor` or `created_at`, score adjustments will not control the primary field sort order. Use rescore when score-based ranking is the objective; if sorting by a field, consider another strategy or include `_score` in `sort` with explicit priority if your API/version supports it.

### 9.3. Small `size` Does Not Mean Cheap Rescoring

A `size: 10` response can still require rescoring 100 candidates per shard. Cost depends on `window_size`, shard count, rescore query complexity, fields, analyzers, and data. Never use response `size` as a proxy for rescored document count.

## 10. Multiple Rescore Steps

Elasticsearch supports configuring multiple sequential rescore steps in versions supporting list syntax. Each step can refine the output of the preceding step.

Conceptual example:

~~~json
{
  "rescore": [
    {
      "window_size": 100,
      "query": {
        "rescore_query": {
          "match_phrase": {
            "name": "tai nghe bluetooth"
          }
        },
        "score_mode": "total"
      }
    },
    {
      "window_size": 20,
      "query": {
        "rescore_query": {
          "term": {
            "brand": "Acme"
          }
        },
        "score_mode": "total"
      }
    }
  ]
}
~~~

The first step applies a phrase query on product name across a wider window. The second step applies a brand signal over a smaller window. This example illustrates structure; verify appropriate queries/fields and syntax supported by your deployed version.

Multiple steps can add latency per stage. Only add a step when evidence shows a relevance gain large enough to justify the cost.

## 11. Rescore Cannot Rescue an Excluded Candidate

This is the most critical limitation when designing two-phase retrieval.

~~~mermaid
flowchart TD
    ALL["All documents in index"] --> QUERY["Query phase + filters"]
    QUERY --> MATCH["Documents matching query phase"]
    MATCH --> TOP["Top window_size per shard"]
    TOP --> RESCORE["Rescore query"]
    RESCORE --> FINAL["Final ranking"]
    OUTSIDE["Documents outside query result/window"] -. "Not rescored" .-> FINAL
~~~

There are two reasons a document is not rescored:

1. The document did not match the query phase or was excluded by a filter.
2. The document matched the query phase yet fell outside the shard's top window.

In either case, the rescore query cannot retrieve that document on its own. If a relevant document is missing, review:

- Analyzers/indexed terms.
- Operators and `minimum_should_match`.
- Query fields/boosts.
- Filters or access permissions.
- Candidate window and shard distribution.
- Data skew or query phase scores.

### 11.1. Measure Candidate Recall Before Tuning Rescore

On a gold set, collect top candidates from the query phase prior to rescoring. Mark whether relevant documents appear inside each shard's candidate window. Compute Candidate Recall@W. Only then evaluate NDCG@k after rescoring.

If candidate recall at window 50 is already high and NDCG@10 plateaus, window 100/200 may offer little return. If candidate recall is low, you likely need a broader query phase or a larger window.

## 12. Latency Trade-Offs and How to Benchmark

### 12.1. Factors That Slow Down Rescoring

- Large `window_size`.
- High shard count.
- Rescore queries with many clauses or complex phrases/slop.
- Long fields, many tokens, or expensive analyzers.
- High concurrency, CPU/heap/disk contention.
- Query phase already slow before rescoring starts.
- Multiple chained rescore steps.

Rescoring can cut costs compared to running an expensive query over all matching documents, yet it still adds a processing phase and does not guarantee lower latency than a simple query.

### 12.2. Benchmarks Must Hold Equivalent Conditions

When comparing without rescore vs. with rescore:

1. Use the same dataset and mapping.
2. Keep query phase, filters, `from`, `size`, and `sort` fixed.
3. Change one variable at a time: window, query weight, rescore query, or `score_mode`.
4. Run sufficient warm-up and multiple measurement iterations.
5. Apply concurrency close to production load.
6. Record P50/P95/P99, throughput, CPU, heap, rejected requests, and shard failures.
7. Evaluate relevance with gold labels, not just request duration.

### 12.3. Benchmark Results Table

| Experiment | Window/shard | Candidate Recall@W | NDCG@10 | MRR@10 | P95 | P99 |
|---|---:|---:|---:|---:|---:|---:|
| Baseline, no rescore | — | — | — | — | — | — |
| Rescore A | 20 | — | — | — | — | — |
| Rescore B | 50 | — | — | — | — | — |
| Rescore C | 100 | — | — | — | — | — |
| Rescore D | 200 | — | — | — | — | — |

Fill in real measured numbers. Pick the smallest window that satisfies relevance targets and latency SLOs, not the largest window simply for a tiny NDCG bump.

### 12.4. Profile and Slow Logs

`profile: true` helps inspect query execution phases per shard, though it adds overhead. Use profile in labs or controlled investigations; compare end-to-end latency in separate benchmarks.

Example:

~~~http
GET /catalog-rescore-lab/_search
{
  "profile": true,
  "query": {
    "match": {
      "description": "tai nghe bluetooth chống ồn"
    }
  },
  "rescore": {
    "window_size": 50,
    "query": {
      "rescore_query": {
        "match_phrase": {
          "name": "tai nghe bluetooth chống ồn"
        }
      }
    }
  }
}
~~~

Also monitor slow logs, node stats, search thread pools, and application metrics. Never draw conclusions from a single request's `took` time.

## 13. Rescore vs. Other Ranking Strategies

### 13.1. Rescore vs. `function_score`

`function_score` combines query scores with one or more functions for matching documents. It fits when computing signals like popularity, freshness decay, distance, or business boosts across the result set according to designed logic.

`rescore` fits when running a more expensive secondary query over a top-candidate window. The two mechanisms can serve different layers of a pipeline; they are not mutually exclusive, though you must avoid double-counting the same signal.

### 13.2. Rescore vs. `script_score`

`script_score` computes scores via a script for documents matching an inner query. Over a large candidate set, costs can be high. Rescoring can restrict an expensive ranking step to a window; however, verify which rescorer types and integrations are supported in your specific version.

### 13.3. Rescore vs. `rank_feature`

`rank_feature` suits indexable features like popularity or quality scores, enabling efficient scoring via dedicated mappings/queries. If a signal already exists as a numeric/`rank_feature` field, do not default to phrase rescoring or scripting.

### 13.4. Rescore vs. Sort

Sorting by price or timestamp orders strictly by field values. Rescoring refines order by `_score`. If the business wants “relevance first, then price,” use `_score` as primary sort and the field as tie-breaker; if it wants “lowest price first regardless of relevance,” sort by price and do not expect rescoring to change the primary order.

## 14. Java and Spring Boot

### 14.1. Sending the Search API with Java `HttpClient`

To avoid depending on builder APIs that vary across client versions, the example below uses Java 17 `HttpClient` to send JSON directly to the Search API. In real applications, configure endpoints, TLS, API keys, and timeouts via secret/configuration management.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class CatalogRescoreClient {
    private final HttpClient httpClient;
    private final String baseUrl;
    private final String apiKey;

    public CatalogRescoreClient(String baseUrl, String apiKey) {
        this.baseUrl = baseUrl;
        this.apiKey = apiKey;
        this.httpClient = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();
    }

    public String search(String userQuery) throws Exception {
        if (userQuery == null || userQuery.isBlank()) {
            throw new IllegalArgumentException("Query must not be blank");
        }

        String escapedQuery = userQuery
            .replace("\\", "\\\\")
            .replace("\"", "\\\"");

        String body = """
            {
              "query": {
                "multi_match": {
                  "query": "%s",
                  "fields": ["name^3", "description"],
                  "type": "best_fields",
                  "operator": "or"
                }
              },
              "rescore": {
                "window_size": 100,
                "query": {
                  "rescore_query": {
                    "match_phrase": {
                      "name": {
                        "query": "%s",
                        "slop": 1
                      }
                    }
                  },
                  "query_weight": 0.7,
                  "rescore_query_weight": 1.5,
                  "score_mode": "total"
                }
              },
              "size": 10
            }
            """.formatted(escapedQuery, escapedQuery);

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(baseUrl + "/catalog-products-read/_search"))
            .timeout(Duration.ofSeconds(5))
            .header("Authorization", "ApiKey " + apiKey)
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                body, StandardCharsets.UTF_8
            ))
            .build();

        HttpResponse<String> response = httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IllegalStateException(
                "Elasticsearch search failed: HTTP " + response.statusCode()
            );
        }

        return response.body();
    }
}
~~~

The snippet escapes backslashes and double quotes for readability, yet production code should use a JSON serializer like Jackson to encode queries safely instead of string concatenation. Production code should also check `timed_out`, `_shards.failed`, query length limits, logging, and timeouts per SLO.

### 14.2. Using the Elasticsearch Java API Client

The Elasticsearch Java API Client provides builders for the Search API and rescoring in corresponding versions. Overload/class names can change across versions; verify your dependencies before using them. Structurally, the request needs:

- `query`: candidate generation query.
- `rescore`: `window_size` and query rescorer.
- `rescore_query`: e.g., `match_phrase`.
- `query_weight`, `rescore_query_weight`, `score_mode`.
- `size` and appropriate pagination parameters.

Do not convert rescoring into an ordinary `bool.should` query if the intent is restricting an expensive query to a candidate window; `bool.should` runs in the query phase and may be evaluated over a much broader set of documents.

### 14.3. Spring Boot: Separating the Search Gateway from Business Services

A clean design:

~~~java
public interface CatalogSearchGateway {
    SearchPage search(String query, CatalogFilters filters);
}

public record CatalogFilters(
    String category,
    Boolean available,
    Long maxPriceMinor
) {}

public record SearchPage(
    List<ProductHit> items,
    long totalHits,
    boolean timedOut
) {}
~~~

The business service normalizes queries and validates filters; the gateway builds Search API requests with rescoring; the adapter layer parses hits and records metrics. `window_size` should come from benchmarked configuration, never letting clients pass arbitrary large values.

### 14.4. Managing Configuration Per Workload

Example configurations separable by query type:

~~~yaml
search:
  catalog:
    rescore:
      enabled: true
      window-size: 100
      query-weight: 0.7
      rescore-query-weight: 1.5
      score-mode: total
      phrase-slop: 1
~~~

This is an example application configuration. Validate `window-size`, upper bounds, weight values, and enable/disable controls. Rescoring can be disabled via a feature flag if latency spikes or quality degrades.

## 15. Operations and Observability

### 15.1. Metrics to Monitor

- Search latency P50/P95/P99 for queries with and without rescoring.
- Throughput and concurrency.
- CPU/heap on data nodes.
- Search thread pool queues/rejections.
- Participating shard count and shard failures.
- Candidate window and actual hit counts per query type.
- Timeout rate and zero-result rate.
- Periodic Candidate Recall@W, NDCG@10, MRR@10 on gold sets.
- Share of queries rescored vs. queries falling back without rescore.

### 15.2. Feature Flags and Fallbacks

If rescoring pushes latency past SLOs, the application can use a feature flag to fall back temporarily to a simpler query phase. When designing fallbacks:

1. All filters and authorization constraints must remain intact.
2. Record which queries ran on fallback.
3. Never use fallback to bypass tenant/owner filters.
4. Alert when fallback rates climb.
5. After investigation, re-enable only when benchmarks confirm safety.

### 15.3. Do Not Change Window Continuously Across Pages

If pages of the same search session use different `window_size` values, order can shift and users may see duplicate or skipping results across pages. Keep configuration consistent throughout a query session; if ranking config changes, treat it as a fresh query and reset pagination per product policy.

## 16. Common Pitfalls and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Setting `window_size` too small | Relevant candidates outside the window never get promoted | Measure Candidate Recall@W, raise window in controlled steps |
| Setting window too large | CPU and latency spike | Find the quality saturation point |
| Mistaking window for cluster-wide total candidates | Underestimating actual cost | Remember window applies per shard |
| Query phase too strict | Relevant documents never enter the candidate set | Improve recall in the query phase |
| Using phrase query as the sole query phase | Misses differently phrased documents | Use broad query first, phrase rescore second |
| Thinking rescore adds new documents | Misplaced recall expectations | Rescore only reranks existing candidates |
| Picking weights purely by intuition | Heavily skewed rankings | Benchmark score distributions and gold sets |
| Using `score_mode: multiply` without checking 0 scores | Combined scores can plummet | Verify semantics and score ranges of both queries |
| Running rescore while sorting by field | Score changes do not alter field-sorted primary order | Sort by `_score` if reranking is desired |
| Using large `from` with small window | Later pages are not properly rescored | Window must cover the evaluated page range |
| Increasing shard count while keeping window and ignoring total candidates | Rescoring load rises | Benchmark at actual shard count |
| Changing window during pagination | Ordering inconsistent across pages | Keep ranking config fixed per search session |
| Using a single `_explain` to infer full rescore behavior | Does not reproduce candidate window or final order | Run full Search API, compare responses/profiles |
| Measuring latency once | Unreliable conclusions | Warm-up, realistic concurrency, P95/P99 distributions |
| Ignoring shard failures/timeouts | Evaluating ranking on incomplete results | Check `timed_out` and `_shards.failed` |

## 17. Hands-On Exercises

### Exercise 1 — Designing Two-Phase Retrieval

Create a catalog with at least 1,000 documents. Write a query phase using `multi_match` with `OR` and category/availability filters. Then use `match_phrase` on `name` as the rescore query. Explain why the first query needs high recall.

### Exercise 2 — Measuring `window_size` Impact

Run the same query with windows of 10, 25, 50, 100, and 200. Measure Candidate Recall@W, NDCG@10, P95, and P99. Pick the smallest window meeting quality and latency targets.

### Exercise 3 — Tuning Score Weights

Compare `query_weight` and `rescore_query_weight` pairs: 1/1, 0.7/1.5, 1/2, and 1.5/0.5. Observe score distributions, top-k, and MRR. Explain why weights do not directly translate to percentage influence.

### Exercise 4 — Comparing `score_mode`

Run `total`, `multiply`, `avg`, `max`, and `min` on the same dataset. Find example documents with high base score but low phrase score, and vice versa. Explain which mode suits your chosen ranking policy.

### Exercise 5 — Shard Analysis

Create 1-shard, 2-shard, and 5-shard indices with comparable data. Hold `window_size` constant and compare rescored candidate counts, top-k results, and latency. Test skewed distribution by tenant.

### Exercise 6 — Pagination

Use `from`/`size` across multiple pages. Test windows smaller and larger than `from + size`, observing ordering. Propose pagination depth limits and ways to keep ranking configuration consistent.

### Exercise 7 — Candidate Recall

Build a gold set containing relevant documents matching only in `description`, phrase matches in `name`, and relevant documents with low initial scores. Measure Candidate Recall@W before rescoring and NDCG@10 after rescoring. Identify cases requiring query phase fixes rather than higher weights.

### Exercise 8 — Java/Spring Boot

Build a `CatalogSearchGateway` sending rescore queries. Load `window-size` from configuration, validate bounds, measure latency, handle timeouts/shard failures, and implement a feature-flag fallback. Write integration tests with accented, unaccented, phrase, and long queries.

### Exercise 9 — Rollout and Observability

Roll out rescoring to a canary traffic slice. Compare rescore vs. no-rescore cohorts on P95/P99, NDCG, zero-result rate, and timeout rate. Define thresholds to trip the feature flag off automatically on SLO breaches.

## 18. Key Takeaways

- **Rescore** is a step that reranks a candidate window after the query phase.
- **The query phase must have high enough recall**; rescoring cannot retrieve documents absent from the candidate set.
- `window_size` is the number of top documents rescored **per shard**, not cluster-wide total or response `size`.
- A query rescorer can use `match_phrase` to prioritize tighter phrase matches after broad initial retrieval.
- `query_weight`, `rescore_query_weight`, and `score_mode` govern score combination; calibrate them with relevance data.
- Shard count, routing, shard skew, and pagination all affect candidate counts and final order.
- Too small a window misses relevant documents; too large a window raises CPU and latency.
- Candidate Recall@W and NDCG@k measure two distinct stages; monitor both.
- Benchmarks must measure P50/P95/P99, throughput, resources, and top-k quality under representative load.
- Keep `window_size` and ranking configs consistent across pages; check version support when combining rescoring with advanced pagination.
- Java/Spring Boot applications should manage rescoring via a gateway/configuration with window bounds, metrics, and fallback.

In the Elasticsearch module, rescoring is an important technique for balancing **ranking precision** against **query cost**. Design broad candidate generation, pick an appropriately sized window, measure quality with gold sets, and control latency before rollout.
