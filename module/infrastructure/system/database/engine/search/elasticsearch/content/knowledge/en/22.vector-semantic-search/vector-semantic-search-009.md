# Reciprocal Rank Fusion and Version or License Prerequisites

## 1. The Problem of Merging Multiple Search Approaches

A product search application often has two result sources:

- Keyword search using BM25, suited for product names, SKUs, and user-entered phrases.
- Vector search using embeddings, suited for natural language queries or content close in meaning even without overlapping words.

The two search approaches can return different documents and use different score scales. BM25 might return a score of 12.7, while cosine similarity may lie between 0 and 1. Directly adding these two scores does not produce reliable rankings because they do not share a scale.

**Reciprocal Rank Fusion (RRF)** solves merging using each document's rank position in each list. RRF does not need to compare BM25 scores directly with vector scores. Elasticsearch provides the RRF retriever to execute multiple child retrievers and merge results within a single search request.

This lesson belongs to the **Vector and Semantic Search** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing and full-text search on documents, mapping, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, query optimization, security, backup, and Java or Spring Data Elasticsearch integration. This lesson focuses on RRF and two prerequisites to verify before use: Elasticsearch version and feature entitlement by license/subscription.

After this lesson, you can explain the RRF formula, write hybrid queries combining BM25 with kNN, tune `rank_constant` and `rank_window_size`, verify version/license, and handle cases where the cluster does not yet meet prerequisites.

## 2. What Is RRF?

RRF is a ranking algorithm that merges multiple result lists. Each child retriever produces a list of documents sorted by its own evaluation method. RRF takes the document's rank in each list and sums the corresponding contributions.

For example:

- Retriever A is lexical search, ranked by BM25.
- Retriever B is vector search, ranked by embedding similarity.
- A document appearing high in both lists receives contributions from both sources.
- A document appearing in only one list can still be returned, yet receives contribution only from that list.

RRF fits when retrievers have differing relevance metrics or cannot easily be normalized onto a common scale. It is commonly used for hybrid search, such as combining full-text search with dense kNN or sparse semantic retrieval.

RRF does not generate embeddings, does not replace BM25, and does not alter how each retriever finds candidates. It performs the rank fusion step after child retrievers produce their results.

## 3. The RRF Formula

For document `d`, the RRF score is computed as the sum of reciprocals of the rank constant plus the document's position in each list:

```text
RRF(d) = sum over retrievers r of 1 / (k + rank_r(d))
```

Where:

- `d`: the document being scored.
- `r`: a child retriever.
- `rank_r(d)`: the position of the document in the list returned by retriever `r`, starting from 1.
- `k`: `rank_constant`, a constant tuning the influence of rank.

If a document does not appear in a retriever's list, that retriever contributes zero points to the document.

### 3.1. Scoring Example

Suppose two retrievers return the following ranks:

| Document | BM25 rank | Vector rank |
|---|---:|---:|
| A | 1 | Absent |
| B | 2 | 1 |
| C | 3 | 2 |
| D | Absent | 3 |

Choose `rank_constant = 60`:

| Document | Calculation | Approximate RRF score |
|---|---|---:|
| A | 1 / (60 + 1) | 0.01639 |
| B | 1 / (60 + 2) + 1 / (60 + 1) | 0.03252 |
| C | 1 / (60 + 3) + 1 / (60 + 2) | 0.03200 |
| D | 1 / (60 + 3) | 0.01587 |

The merged ranking is B, C, A, D. Document B ranked second in BM25 and first in vector search, so it received contributions from both lists.

An RRF score is a fusion-step score. It should not be interpreted as a BM25 score or cosine similarity, and should not be compared directly against scores from standalone queries.

## 4. Retrievers in Elasticsearch

A retriever is an abstraction describing how to fetch a top set of documents in the Search API. Retrievers can be nested to build multi-stage retrieval pipelines.

Common types in hybrid search:

| Retriever | Role |
|---|---|
| `standard` | Runs regular Query DSL, such as `match`, `multi_match`, `bool`. |
| `knn` | Returns documents closest to a query vector. |
| `rrf` | Merges ranks from two or more child retrievers. |

The RRF retriever requires at least two child retrievers. Child retrievers execute independently to produce candidate lists; RRF then merges rankings and returns the final list.

With the RRF retriever, the request structure uses the `retriever` property. Do not place top-level `query` or `knn` simultaneously as in a standard search request; declare child queries inside the retriever tree.

## 5. Version Prerequisites: From Preview to GA

Distinguish when the retriever API first appeared from when the feature reached General Availability (GA).

| Elasticsearch version | Retriever API milestone | How to apply |
|---|---|---|
| Before 8.14.0 | No retriever abstraction in the new syntax | Do not use `retriever.rrf` as shown in this lesson. |
| 8.14.0 | Retriever abstraction introduced | May be in preview status; check release notes and version-specific preview policy. |
| 8.15.x | Retriever remains pre-GA | Do not treat as a GA milestone for production. |
| 8.16.0 and later | Retriever abstraction reaches GA | This is the baseline milestone to choose for production deployments using the retriever API. |
| 9.2.0 and later | Current docs mark weight support for child retrievers in RRF as GA | Use weighted RRF syntax only if the cluster genuinely supports this version. |

These milestones describe the retriever API and corresponding syntax. They do not automatically confirm that a given license is permitted to use RRF hybrid ranking.

From 8.16.0, the older RRF style using `sub_searches` with `rank.rrf` is marked deprecated. For new implementations, prefer `retriever.rrf` and check documentation for your exact cluster version.

Do not look solely at the version of your Java client or application library. The Elasticsearch server executes the Search API. The client must be compatible with the server, yet upgrading the client cannot add features missing from the cluster.

## 6. Checking Cluster Version

Use the Cluster Info API:

```http
GET /
```

In the response, inspect the fields:

- `version.number`: reported Elasticsearch version.
- `version.build_flavor`: build flavor, such as `default` or `serverless`.
- `version.build_hash`: build identifier to aid investigation if needed.

Shortened example response from a self-managed cluster:

```json
{
  "name": "es-node-01",
  "cluster_name": "search-prod",
  "version": {
    "number": "8.16.2",
    "build_flavor": "default",
    "build_type": "docker",
    "build_hash": "example-build-hash"
  }
}
```

Values above only illustrate response structure, not a mandatory version for every environment.

### 6.1. Note on Elastic Cloud Serverless

Serverless does not follow a fixed version release model like self-managed or Elastic Cloud Hosted. According to Cluster Info API documentation, `version.number` in Serverless may reflect the next target Elasticsearch version at request time rather than an actual deployed version number determining feature availability.

If the response has `version.build_flavor: "serverless"`, check your project's feature tier and add-ons in Cloud Console along with Serverless docs. Do not use `version.number` alone to conclude a feature is available.

### 6.2. Checking the Entire Cluster During Upgrades

During a rolling upgrade, nodes may temporarily run different versions. Complete the upgrade procedure per Elastic guidelines, confirm cluster stability, and only then promote queries relying on new APIs to production.

In particular, when moving from pre-8.16 to a GA retriever version, run integration tests after the upgrade completes. Do not treat a single node's response as proof that every node in the cluster is ready.

## 7. Checking License or Subscription

A sufficiently new version still does not guarantee account entitlement to use the feature. Elastic distinguishes foundational features, subscription-based features, and per-deployment feature tiers.

According to Elastic's current Pricing FAQ, **hybrid ranking combining retrieval methods via RRF belongs to the full Elasticsearch Relevance Engine (ESRE) suite, listed for Platinum or Enterprise**. The FAQ also lists a subset under Standard, including storing and searching dense vectors with third-party generated embeddings. Therefore, having access to dense vectors does not imply default access to built-in RRF hybrid ranking.

Tier names depend on deployment type:

| Environment type | How to check |
|---|---|
| Self-managed | License applies at cluster level. Check license type and corresponding feature matrix. |
| Elastic Cloud Hosted | Check deployment subscription level and Cloud feature matrix. |
| Elastic Cloud Serverless | Project features depend on feature tier and add-ons; organization subscription primarily determines support level. |
| Trial | Check status and expiry date; feature entitlements may change when the trial ends. |

The self-managed subscriptions page currently shows Basic, Platinum (for existing customers only), and Enterprise. Cloud tier names can differ, such as Standard. Cross-check against your exact deployment and active contract instead of translating tier names across products.

## 8. Reading the License via API

On self-managed or deployments supporting the license API, send:

```http
GET /_license
```

This API requires the `monitor` cluster privilege. Key fields in the response:

- `license.type`: license type, such as `basic`, `standard`, `platinum`, `enterprise`, or `trial`.
- `license.status`: status such as `active`, `valid`, `invalid`, or `expired`.
- `license.expiry_date`: expiration timestamp if applicable.
- `license.issued_to` and `license.issuer`: licensee and issuer details.

Shortened example response:

```json
{
  "license": {
    "status": "active",
    "type": "platinum",
    "expiry_date": "2027-01-15T00:00:00.000Z",
    "issued_to": "Example Organization",
    "issuer": "Elastic"
  }
}
```

This is mock data for illustration. When checking a real cluster, do not share `uid`, organization details, or full license responses publicly.

A license with `status: active` only indicates the license is currently valid. You must also read `type` and check the feature matrix to determine RRF entitlement. The API is not a single check returning “RRF is enabled” across all deployment types.

### 8.1. Expired Licenses

On a self-managed cluster, when a paid license expires, the cluster reverts to Basic and Platinum or Enterprise features become unavailable. Consequently, an RRF query working during a trial may stop working after the trial ends.

Track `expiry_date`, renewal schedules, and license replacement procedures. Do not wait until production requests start failing to check subscriptions.

### 8.2. Distinguishing Basic Status From Feature Entitlement

`GET /_license/basic_status` only answers whether the cluster is eligible to start a Basic license. It does not confirm permission to use RRF.

Similarly, seeing an API in documentation or Kibana Dev Tools does not prove your current license permits using that feature.

## 9. Hybrid Search Example with the RRF Retriever

Suppose the `products` index has:

- `title` and `description` as text fields.
- `embedding` as an indexed `dense_vector` field.
- `status` and `tenant_id` as keyword fields.

Example query combining BM25 and vector search:

```http
POST /products/_search
{
  "size": 10,
  "retriever": {
    "rrf": {
      "retrievers": [
        {
          "standard": {
            "query": {
              "multi_match": {
                "query": "máy lọc không khí cho phòng ngủ",
                "fields": [
                  "title^3",
                  "description"
                ]
              }
            },
            "filter": [
              {
                "term": {
                  "status": "active"
                }
              },
              {
                "term": {
                  "tenant_id": "tenant-42"
                }
              }
            ]
          }
        },
        {
          "knn": {
            "field": "embedding",
            "query_vector": [0.12, -0.08, 0.31, 0.77],
            "k": 50,
            "num_candidates": 100,
            "filter": [
              {
                "term": {
                  "status": "active"
                }
              },
              {
                "term": {
                  "tenant_id": "tenant-42"
                }
              }
            ]
          }
        }
      ],
      "rank_constant": 60,
      "rank_window_size": 50
    }
  }
}
```

The four-dimensional vector is merely a syntax placeholder. In real applications, `query_vector` must have the exact dimensions and share the same embedding space as the `embedding` field.

### 9.1. Reading the Query

- `size: 10`: final number of hits returned.
- `retriever.rrf`: enables the rank fusion step.
- `standard`: keyword search branch using `multi_match`.
- `knn`: nearest-vector search branch.
- `k: 50`: target kNN result count.
- `num_candidates: 100`: candidates evaluated per shard for kNN.
- `rank_constant: 60`: RRF constant.
- `rank_window_size: 50`: top results from each branch entering fusion.

Both branches carry `status` and `tenant_id` filters. When adding a new retriever, review and apply the exact same authorization and business conditions to that branch. A branch missing a filter can inject out-of-scope documents into the merged results.

## 10. How Does rank_constant Affect Results?

`rank_constant` adjusts positional penalty within each list:

- Smaller values sharpen differences among top positions.
- Larger values slow the decay of lower positions, letting deeper documents in the list carry relatively more weight.
- Value must be greater than or equal to 1; default is 60.

There is no single optimal value for all corpora. Start from the default, then measure on a query set with relevance labels. When changing `rank_constant`, compare nDCG@k, MRR, and cases where important documents drop in rank.

Do not raise `rank_constant` just to make `_score` look nicer. The goal is improving the ranking users actually see.

## 11. rank_window_size and Candidate Counts

`rank_window_size` determines how many top documents each child retriever supplies to the fusion step. Larger windows can bring more relevant documents into RRF, yet increase processing cost.

Key rules:

- `rank_window_size` must be greater than or equal to `size`.
- Value must be at least 1.
- If omitted, `rank_window_size` defaults to the request's `size`.
- If kNN's `k` exceeds `rank_window_size`, the kNN list is truncated at the RRF window.
- If `k` is smaller than `rank_window_size`, the kNN branch supplies at most `k` documents for fusion.
- kNN's `num_candidates` is an internal candidate parameter within the vector branch; it does not replace `rank_window_size`.

For example, `size=10`, `rank_window_size=50`, `k=50` allows RRF to fuse up to 50 top documents from each branch and then slice the final list to 10 hits.

Measure latency and relevance when increasing the window. Overly large windows can consume CPU, memory, and inter-shard coordination time without meaningful quality gains.

## 12. Combining More Than Two Retrievers

RRF is not limited to one lexical branch and one vector branch. You can merge multiple sources if they serve distinct roles, such as:

- BM25 on title and description.
- Sparse semantic retrieval via ELSER.
- Dense kNN on embeddings generated by an external model.
- A specialized lexical query for product codes or attributes.

Each branch should add distinct signals. If two retrievers have nearly identical configurations and return the same result set, adding both can raise cost with little relevance improvement.

Example three-branch RRF skeleton:

```json
{
  "retriever": {
    "rrf": {
      "retrievers": [
        {
          "standard": {
            "query": {
              "multi_match": {
                "query": "máy lọc không khí",
                "fields": ["title", "description"]
              }
            }
          }
        },
        {
          "knn": {
            "field": "dense_embedding",
            "query_vector": [0.12, 0.34, 0.56, 0.78],
            "k": 50,
            "num_candidates": 100
          }
        },
        {
          "standard": {
            "query": {
              "sparse_vector": {
                "field": "content_tokens",
                "inference_id": "my-elser-endpoint",
                "query": "thiết bị lọc bụi cho không gian ngủ"
              }
            }
          }
        }
      ],
      "rank_constant": 60,
      "rank_window_size": 50
    }
  }
}
```

This is an illustrative skeleton. The sparse branch requires an appropriately configured field and inference endpoint. Using ELSER and ESRE components also requires separate subscription checks.

## 13. Weighted RRF and Version Prerequisites

Basic RRF weights child retrievers equally. Some newer versions support assigning weights to increase a specific retriever's influence.

Current API documentation marks weight support for child retrievers in RRF as GA starting in Elasticsearch 9.2.0. On older versions, do not assume weighted syntax is available.

Illustrative weighted syntax example on supported versions:

```json
{
  "retriever": {
    "rrf": {
      "retrievers": [
        {
          "retriever": {
            "standard": {
              "query": {
                "match": {
                  "title": "máy lọc không khí"
                }
              }
            }
          },
          "weight": 2.0
        },
        {
          "retriever": {
            "knn": {
              "field": "embedding",
              "query_vector": [0.12, 0.34, 0.56, 0.78],
              "k": 20,
              "num_candidates": 50
            }
          },
          "weight": 1.0
        }
      ]
    }
  }
}
```

A larger weight gives that retriever greater influence in the final RRF score. Only use this syntax after verifying version support and feature entitlement. This example is not a backward-compatible configuration across the entire 8.x line.

Do not substitute weights by multiplying raw BM25 or cosine scores and adding them directly. That is a different score-combination approach requiring separate normalization and evaluation.

## 14. Known Limitations of the RRF Retriever

The RRF retriever supports several Search API capabilities such as aggregations, `from`, suggesters, highlighting, collapse, and profiling. Current documentation also lists several limitations:

- Does not support `scroll`.
- Does not support `sort` at the search request level.
- Does not support traditional `rescore`; review appropriate retrievers when building a rerank pipeline.
- Compound retrievers do not support `search_after`.
- Avoid passing a separate point-in-time (PIT) in the request because RRF creates a shared PIT for its child retrievers automatically.

If the application needs sorting by price or date, distinguish relevance ranking from business sorting. Adding `sort` may invalidate the RRF request; design retrieval and ranking organization to fit requirements.

If reranking results after RRF using a cross-encoder model is needed, check the `text_similarity_reranker` retriever, version, and license. Do not assume the traditional `rescore` parameter works directly alongside the RRF retriever.

## 15. RRF Is Neither Score Addition Nor a Semantic Reranker

RRF uses list rank positions, not raw branch scores. Thus, it fits when scores across retrievers are on incomparable scales.

| Technique | Data used for ranking | Role |
|---|---|---|
| BM25 | Tokens, term frequency, and document length | Ranks lexical search. |
| Vector similarity | Vector distance/similarity | Ranks vector retrieval. |
| RRF | Document rank across multiple lists | Merges retrievers. |
| Cross-encoder reranker | Relevance between query and document text evaluated jointly by a model | Reranks a small candidate set semantically. |

RRF can improve hybrid retrieval without running an inference model during the fusion step. However, RRF does not re-read document content. If both retrievers miss an important document, RRF cannot discover that document on its own.

## 16. Pre-Flight Checklist Before Enabling RRF

Execute in order in development or staging environments:

1. **Verify deployment:** self-managed, Elastic Cloud Hosted, or Serverless.
2. **Read version/build:** call `GET /`, inspect `version.number` and `build_flavor`.
3. **Check API milestone:** for the RRF retriever, use Elasticsearch 8.16.0+ as the GA baseline; check additional features such as weighted RRF per version.
4. **Read license:** call `GET /_license` if the deployment supports it and the account has `monitor` privilege.
5. **Check feature matrix:** confirm your actual tier covers hybrid ranking/RRF. For Serverless, check project feature tier and add-ons.
6. **Verify data:** vector fields exist, are indexed, and have exact dimensions; text fields have suitable mappings and analyzers.
7. **Run each branch independently:** confirm lexical and vector both return quality results.
8. **Run RRF:** start with two retrievers, a moderately sized window, and identical filters.
9. **Evaluate:** compare BM25-only, vector-only, and hybrid on the same query set.
10. **Deploy:** promote to production only once version, license, permissions, and quality are all verified.

Do not treat a successful request during a trial as proof that the current production license holds the same entitlement.

## 17. Reading Errors and Identifying Root Causes

| Symptom | What to check | Action |
|---|---|---|
| Elasticsearch reports unrecognized `retriever` | Server version too old or syntax mismatches API version. | Call `GET /`, cross-check retriever milestones and version docs. |
| RRF request rejected due to feature/subscription | License or project tier lacks entitlement for the feature. | Call `GET /_license`, check feature matrix and contract. |
| License API returns 403 | Missing `monitor` cluster privilege or restricted permissions. | Grant appropriate role to operator or ask administrator to check. |
| RRF request returns child retriever error | Invalid child structure or invalid retriever. | Run each retriever separately then reassemble. |
| Only one child retriever | RRF requires at least two retrievers. | Add a second retriever with a distinct objective. |
| `rank_window_size` smaller than `size` | Invalid window. | Set `rank_window_size >= size`. |
| kNN returns no results | Wrong vector dimensions, unindexed field, or filter excludes all docs. | Check mapping, query vector, and filters. |
| Results drop relevant documents | Window too small or child retriever has low recall. | Increase window/candidates carefully and re-measure. |
| Query errors when adding sort, scroll, or rescore | Feature unsupported by RRF retriever in current request form. | Redesign pipeline within retriever constraints. |
| Trial expired, previously working query fails | Cluster reverted to Basic or feature entitlement changed. | Check `status`, `type`, `expiry_date`, and active subscription. |

Not every 403 error is a license error. Distinguish API permissions, index read permissions, inference invocation permissions, and subscription entitlements. Always read the full error response before changing licenses or configurations.

## 18. When Built-In RRF Is Not Entitled

If your version or subscription does not meet requirements, do not keep sending built-in RRF requests treating the error as a syntax issue.

Valid paths include:

- Upgrade Elasticsearch to a version with GA RRF retriever per organizational upgrade policies.
- Select a subscription/project feature tier covering hybrid ranking with RRF if required by the product.
- Design an alternative search pipeline using features permitted by your current license.
- If considering running independent queries and merging results in the application, evaluate cost, consistency, pagination, security, and deployment terms of use before choosing that architecture.

Do not view client-side result merging as an automatic drop-in equivalent to built-in RRF. The application becomes responsible for candidate fetching, rank fusion, permission filtering, deduplication, and pagination.

## 19. Evaluating Hybrid Ranking Quality

RRF does not guarantee better results in every case. Quality depends on candidate recall and signal complementarity across retrievers.

Prepare a representative query set containing:

- Exact keywords and identifiers.
- Natural questions phrased differently from documents.
- Short queries, long queries, and multilingual queries.
- Queries with tenant, status, category, or access permission filters.
- Queries with no matching documents.

Evaluate three configurations on the same data:

1. Lexical search alone.
2. Vector search alone.
3. Hybrid search with RRF.

Metrics to monitor:

- **Recall@k**: whether relevant candidates are found.
- **Precision@k**: proportion of relevant results in top k.
- **MRR**: position of the first relevant result.
- **nDCG@k**: ranking quality with graded relevance.
- **Latency p50/p95/p99**: response times at percentiles.
- **Error rate** and CPU/heap cost when increasing candidates or rank window.

Change one parameter at a time. Start from defaults, then adjust `rank_constant`, `rank_window_size`, `k`, and `num_candidates`. Archive the query set, relevance labels, and configurations to enable comparisons across upgrades.

## 20. Practice Exercises

**Exercise 1 — Objective.** Why is RRF useful when combining BM25 with vector similarity?

*Answer:* The two systems can produce scores on different scales. RRF merges based on rank, avoiding directly adding raw scores.

**Exercise 2 — Formula.** A document ranks 1st in two retrievers and `rank_constant=60`. What is its RRF score?

*Answer:* (1/(60+1) + 1/(60+1)), approximately 0.03279.

**Exercise 3 — Retriever count.** A request has only one child retriever inside `rrf.retrievers`. What happens?

*Answer:* The request is invalid because RRF requires at least two child retrievers.

**Exercise 4 — Versions.** In which version was the retriever abstraction introduced and in which did it reach GA?

*Answer:* Introduced in 8.14.0 and reached GA in 8.16.0.

**Exercise 5 — Legacy syntax.** How should `sub_searches` with `rank.rrf` be handled in new code?

*Answer:* This is legacy syntax marked deprecated as of 8.16.0; prefer `retriever.rrf`.

**Exercise 6 — License.** A cluster already runs dense vector search. Can you conclude built-in RRF hybrid ranking is entitled?

*Answer:* No. You must check RRF entitlement against your subscription/project tier. Elastic lists RRF hybrid ranking in full ESRE, Platinum, or Enterprise per current Pricing FAQ.

**Exercise 7 — Checking via API.** Which command returns the license type and status of a self-managed cluster?

*Answer:* `GET /_license`, provided the account has the `monitor` cluster privilege.

**Exercise 8 — Serverless.** Why should `version.number` from `GET /` not be used alone to determine feature availability in Serverless?

*Answer:* Serverless may return the next target version rather than the actual deployed version. Identify `build_flavor: serverless` and check project feature tier/add-ons.

**Exercise 9 — Window.** A request has `size=20` and `rank_window_size=10`. How must it be fixed?

*Answer:* Increase `rank_window_size` to at least 20.

**Exercise 10 — Evaluation.** Hybrid RRF has higher latency than lexical search. Should RRF be dropped immediately?

*Answer:* Not yet. Compare quality and latency on a labeled query set; tune candidates/windows, check retriever count, and decide whether relevance gains justify the cost.

## 21. References

- [Elastic — Reciprocal rank fusion](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion): RRF formula, parameters, examples, and limitations.
- [Elastic — Retrievers overview](https://www.elastic.co/docs/solutions/search/retrievers-overview): 8.14.0 introduction, 8.16.0 GA milestone, and retriever types.
- [Elastic — RRF retriever](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrievers/rrf-retriever): syntax, child retrievers, rank windows, and version-specific weights.
- [Elastic — Elastic pricing FAQ](https://www.elastic.co/pricing/faq): subscription conditions for the Elasticsearch Relevance Engine suite and RRF hybrid ranking.
- [Elastic — Self-managed subscriptions](https://www.elastic.co/subscriptions): feature matrix by subscription for self-managed.
- [Elastic — Get license information API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-license-get): reading license type, status, and expiration.
- [Elastic — Get cluster info API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-info): reading build and version info; specific notes for Serverless.
- [Elastic — Manage your license in a self-managed cluster](https://www.elastic.co/docs/deploy-manage/license/manage-your-license-in-self-managed-cluster): expired licenses and license management.

**Key takeaway:** RRF merges results by rank rather than adding BM25 directly to cosine similarity. For the built-in RRF retriever, use the retriever API from the 8.16.0 GA milestone onward and verify subscription/feature tier entitlement separately. `GET /` checks build/version; `GET /_license` reads licenses on clusters supporting the API. Enable RRF in production only after version, entitlement, security filters, and retrieval quality have all been confirmed.
