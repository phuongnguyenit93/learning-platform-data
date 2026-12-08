# Constant Score and separating filtering conditions from ranking in Elasticsearch

## 1. Objectives and context

This lesson belongs to the **Compound Queries** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. A product or document query typically has two distinct groups of conditions:

- **Business conditions that must be satisfied:** right category, in stock, within a price range, belonging to an allowed tenant, within a date range.
- **Ranking conditions:** content close to the question, strong product name match, description containing important terms, or prioritization by a business signal.

If all conditions are placed into the same scoring context, Elasticsearch may compute scores for conditions meant only to filter documents out. Conversely, if the entire query is placed in filter context, we lose the relevance score needed to rank full-text results.

This lesson focuses on **separating filtering from ranking** using `bool.filter`, `must`, `should`, and `constant_score`. After completing it, you will be able to:

1. Distinguish between query context and filter context.
2. Place `term`, `range`, `exists`, boolean, and date conditions in `filter` when only determining whether a document qualifies.
3. Use `must`/`should` for full-text relevance and signals that should contribute to `_score`.
4. Explain how `constant_score` assigns a fixed score to every document matching its filter.
5. Combine BM25 scores with a fixed bonus using `constant_score` inside `bool.should`.
6. Recognize why placing `constant_score` inside `bool.filter` does not boost scores.
7. Inspect `_score`, use `_explain`/`profile`, and choose between sorting by score or by field.
8. Integrate compound queries into Java API Client/Spring Data Elasticsearch while keeping security conditions on the backend.

> **Principle:** Use `filter` for true/false business conditions; use `must` or `should` for signals that should affect relevance. `constant_score` is useful when you want a filter condition to contribute **a fixed score** within a scoring query.

## 2. Query context and filter context

Elasticsearch Query DSL has two primary execution contexts.

### 2.1. Query context: document matches and is scored

In query context, Elasticsearch evaluates how well a document matches the condition and calculates `_score`. Queries such as `match`, `multi_match`, and `match_phrase` are commonly used in this context.

Example:

~~~http
GET /catalog-products/_search
{
  "query": {
    "match": {
      "description": "tai nghe bluetooth chống ồn"
    }
  }
}
~~~

Documents containing more valuable terms, rare terms, or stronger query matches can receive higher scores depending on similarity, analyzers, and query structure. `_score` is a relative ranking score within the context of that query; it is **not a probability** or a percentage of similarity.

### 2.2. Filter context: only checks whether it matches

In filter context, Elasticsearch determines whether a document satisfies the condition without computing a relevance score for it. Filters are suited for fields with structural semantics:

- `category = audio`
- `available = true`
- `price_minor <= 2000000`
- `created_at` within a time range.
- `tenant_id` matching the backend-authenticated tenant.
- Field exists or does not exist.

Example:

~~~http
GET /catalog-products/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } },
        { "range": { "price_minor": { "lte": 2000000 } } }
      ]
    }
  }
}
~~~

A document must satisfy all three filters. These conditions do not contribute relevance scores; when a query contains only filters, results typically have a `_score` of 0.

### 2.3. Comparison table

| Criterion | Query context | Filter context |
|---|---|---|
| Goal | Evaluate degree of relevance | Check true/false conditions |
| Computes `_score` | Yes | No |
| Typically used for | Full-text, phrase, ranking signals | Keyword, boolean, range, date, tenant |
| Example | `match`, `multi_match` in `must` | `term`, `range` in `filter` |
| Can affect hit count | Yes | Yes |
| Can affect relevance ordering | Yes | Not directly |
| Caching capability | Has query caching mechanisms under certain conditions; not every query is cached by default | Many filters may qualify for the node query cache |

Important point: **filters still decide whether a document is returned**. "Not computing a score" does not mean a filter is merely a hint or optional.

## 3. Why separate filtering from ranking?

Suppose a user searches for "tai nghe bluetooth chống ồn" while selecting:

- Category `audio`.
- Maximum price 2,000,000 VND.
- Only show in-stock products.

The text query should decide which products are most relevant. Category, price, and availability merely narrow down the candidate set.

If everything is put inside `must`, the keyword/range conditions also run in query context and can contribute to the score. That rarely produces meaningful ranking: a product should not rank higher just because its price sits near a threshold or because a boolean value was scored.

A cleaner design:

~~~http
GET /catalog-products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "description": "tai nghe bluetooth chống ồn"
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } },
        { "range": { "price_minor": { "lte": 2000000 } } }
      ]
    }
  }
}
~~~

Here:

- `must` requires content to match and contributes to the score.
- `filter` requires documents to satisfy category, stock, and price constraints.
- Elasticsearch ranks the documents that satisfy both content and filters by the scoring query's score.

### 3.1. Separating conditions does not mean always faster on every workload

Filter context is often beneficial because it avoids computing relevance per condition and certain filters can be cached. However, actual performance depends on cardinality, selectivity, shard count, segment size, caching, data distribution, and the rest of the query.

Do not turn "put it in filter" into a blind optimization rule. Get the semantics right first; then measure latency, throughput, and resource usage on real workloads.

## 4. `bool` query: combining ranking and mandatory conditions

The `bool` query is the main tool for coordinating conditions.

| Clause | Must match? | Contributes `_score`? | Semantics |
|---|---|---|---|
| `must` | Yes | Yes | Query must match and can influence ranking |
| `filter` | Yes | No | Structural condition, no relevance computed |
| `should` | Depends on context and `minimum_should_match` | Yes if matched | Additional signal or optional choice |
| `must_not` | Must not match | No | Excludes documents from results |

### 4.1. `must`: mandatory content conditions

~~~http
GET /catalog-products/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe bluetooth" } }
      ]
    }
  }
}
~~~

Documents must match full-text. The score of `match` is used in ranking.

### 4.2. `filter`: mandatory business conditions

~~~http
GET /catalog-products/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } }
      ]
    }
  }
}
~~~

Documents must belong to category `audio` and be in stock. Neither condition is meant to rank results.

### 4.3. `must_not`: exclusion

~~~http
GET /catalog-products/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "description": "tai nghe" } }
      ],
      "must_not": [
        { "term": { "status": "discontinued" } }
      ]
    }
  }
}
~~~

`must_not` runs in filter context. Documents with status `discontinued` are excluded from results, and the exclusion condition neither adds nor subtracts score.

### 4.4. `should`: additional ranking signals

~~~http
GET /catalog-products/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe bluetooth" } }
      ],
      "should": [
        { "term": { "brand": "Acme" } }
      ]
    }
  }
}
~~~

Because the query has `must`, `should` is typically optional by default (`minimum_should_match` defaults to 0). Documents of brand `Acme` receive added score from the `should` clause, while documents of other brands can still be returned if they satisfy `must`.

If a bool query has only `should` and no `must` or `filter`, at least one `should` must match by default. When different semantics are needed, set `minimum_should_match` explicitly.

## 5. What is `constant_score`?

`constant_score` wraps a query in filter context and assigns **a fixed score** to every document matching that filter. The inner query inside `filter` only decides whether a document matches; `constant_score`'s `boost` determines the fixed score assigned.

Structure:

~~~json
{
  "constant_score": {
    "filter": {
      "term": {
        "featured": true
      }
    },
    "boost": 2.0
  }
}
~~~

In this example:

- Documents with `featured: true` match.
- Documents without `true` do not match.
- Every matching document receives a fixed score equal to `boost` (here 2.0).
- This score does not depend on term frequency or inverse document frequency of the `featured` field.

If `boost` is omitted, the default value is 1.0.

### 5.1. Standalone `constant_score`

~~~http
GET /catalog-products/_search
{
  "query": {
    "constant_score": {
      "filter": {
        "term": {
          "category": "audio"
        }
      },
      "boost": 1.5
    }
  }
}
~~~

All audio products satisfy the condition and receive the same fixed score. Without another scoring query, results are not ranked by text relevance. Ordering among tied documents may depend on internal tie-breaking or an explicit sort.

Use this when you want to find a set of documents by a condition and intentionally give all matching documents an identical score.

### 5.2. `constant_score` does not replace `bool.filter`

If you only want to restrict documents by category, `bool.filter` is normally used:

~~~http
GET /catalog-products/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } }
      ]
    }
  }
}
~~~

Use `constant_score` when you genuinely want a filter condition to produce a fixed score. If the goal is purely filtering and no score is needed, `bool.filter` is more direct (hits typically have `_score` equal to 0). Use standalone `constant_score` when downstream consumers require a constant non-zero score for every matched hit, even though that score does not reflect text relevance.

## 6. Combining BM25 with a fixed bonus using `constant_score`

A useful pattern is keeping results ranked by full-text relevance while giving featured products a fixed bonus.

Suppose the mapping has a boolean `featured` field. Query:

~~~http
GET /catalog-products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": {
              "query": "tai nghe bluetooth chống ồn",
              "operator": "or"
            }
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } },
        { "range": { "price_minor": { "lte": 2000000 } } }
      ],
      "should": [
        {
          "constant_score": {
            "filter": {
              "term": {
                "featured": true
              }
            },
            "boost": 2.0
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
~~~

How to read this:

1. `must` requires the product name to match the query and contributes relevance score.
2. `filter` restricts category, stock availability, and price.
3. `should` contains `constant_score`; featured products receive a fixed 2.0 bonus when the condition is true.
4. `minimum_should_match: 0` makes clear that `featured` is only a priority signal, not a mandatory requirement.

In a bool query, scores from matching scoring clauses are combined according to bool query rules (typically summed). Thus the final score reflects both full-text relevance and the fixed bonus. Inspect actual scores and tune `boost` against evaluation data.

### 6.1. When should a fixed bonus be used?

Appropriate when:

- There is a business-managed `featured` flag and you want to add a consistent priority boost.
- There are editorially curated/official documents needing an explicit bonus.
- A true/false condition should influence ranking without computing term-based relevance.

Inappropriate when:

- The signal has continuous degrees, such as popularity rising continuously with purchase counts.
- You want time or distance decay.
- Multiple features with differing distributions need to be combined.
- Too large a fixed bonus could push poorly relevant documents above truly relevant ones.

For more complex cases, consider `function_score`, `rank_feature`, rescore, or a dedicated reranking system; evaluate additional cost and stability carefully.

### 6.2. Why not put `constant_score` in `filter` to add score?

Example:

~~~http
GET /catalog-products/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe bluetooth" } }
      ],
      "filter": [
        {
          "constant_score": {
            "filter": {
              "term": {
                "featured": true
              }
            },
            "boost": 10.0
          }
        }
      ]
    }
  }
}
~~~

Here the entire `filter` clause runs in filter context. The score of the inner `constant_score` is ignored by its enclosing context; the `boost` of 10.0 is not added to the final `_score`. To apply a bonus, place `constant_score` inside `should` or `must` in a scoring context depending on semantics. For an optional bonus, `should` is usually clearer.

## 7. Lab: catalog with full-text and structural conditions

### 7.1. Create the index

~~~http
PUT /catalog-compound-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "price_minor": { "type": "long" },
      "available": { "type": "boolean" },
      "featured": { "type": "boolean" },
      "created_at": { "type": "date" }
    }
  }
}
~~~

Zero replicas is suitable only for a single-data-node lab. In production, choose replicas according to availability and capacity.

### 7.2. Ingest sample documents

~~~http
PUT /catalog-compound-lab/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth chống ồn",
  "description": "Tai nghe không dây có chống ồn chủ động",
  "category": "audio",
  "brand": "Acme",
  "price_minor": 1590000,
  "available": true,
  "featured": true,
  "created_at": "2026-11-20T09:00:00Z"
}
~~~

~~~http
PUT /catalog-compound-lab/_doc/P002?refresh=wait_for
{
  "product_id": "P002",
  "name": "Tai nghe Bluetooth thể thao",
  "description": "Tai nghe chống nước dành cho chạy bộ",
  "category": "audio",
  "brand": "RunSound",
  "price_minor": 1190000,
  "available": true,
  "featured": false,
  "created_at": "2026-11-21T09:00:00Z"
}
~~~

~~~http
PUT /catalog-compound-lab/_doc/P003?refresh=wait_for
{
  "product_id": "P003",
  "name": "Loa Bluetooth mini",
  "description": "Loa di động kết nối Bluetooth và pin sạc",
  "category": "speaker",
  "brand": "Acme",
  "price_minor": 790000,
  "available": true,
  "featured": true,
  "created_at": "2026-11-22T09:00:00Z"
}
~~~

~~~http
PUT /catalog-compound-lab/_doc/P004?refresh=wait_for
{
  "product_id": "P004",
  "name": "Tai nghe có dây",
  "description": "Tai nghe chụp tai dùng jack âm thanh",
  "category": "audio",
  "brand": "SoundPro",
  "price_minor": 490000,
  "available": false,
  "featured": false,
  "created_at": "2026-11-23T09:00:00Z"
}
~~~

### 7.3. Filter only

~~~http
GET /catalog-compound-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } },
        { "range": { "price_minor": { "lte": 2000000 } } }
      ]
    }
  }
}
~~~

Expected results include P001 and P002. P003 is excluded due to category `speaker`; P004 is excluded because it is not `available`. Hits are not ranked by full-text relevance because the query contains only filters.

### 7.4. Full-text plus filters

~~~http
GET /catalog-compound-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "description": {
              "query": "tai nghe bluetooth chống ồn",
              "operator": "or"
            }
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } },
        { "range": { "price_minor": { "lte": 2000000 } } }
      ]
    }
  }
}
~~~

P001 has more relevant terms than P002 in the sample data and may rank higher. Actual results depend on analyzers and scoring; do not use a small sample to assert a fixed ranking across all versions.

### 7.5. Adding a fixed bonus for featured

~~~http
GET /catalog-compound-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "description": {
              "query": "tai nghe bluetooth chống ồn",
              "operator": "or"
            }
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } },
        { "range": { "price_minor": { "lte": 2000000 } } }
      ],
      "should": [
        {
          "constant_score": {
            "filter": {
              "term": {
                "featured": true
              }
            },
            "boost": 2.0
          }
        }
      ]
    }
  }
}
~~~

Compare the `_score` of P001 and P002 before and after adding `constant_score`. P001 receives the bonus because `featured=true`; P002 does not. Both must still satisfy `must` and `filter`.

### 7.6. Constant score only, without full-text relevance

~~~http
GET /catalog-compound-lab/_search
{
  "query": {
    "constant_score": {
      "filter": {
        "bool": {
          "filter": [
            { "term": { "category": "audio" } },
            { "term": { "available": true } }
          ]
        }
      },
      "boost": 1.25
    }
  }
}
~~~

Every in-stock audio document receives the same score of 1.25. If products need ordering by update date or price, declare an explicit sort rather than expecting `constant_score` to create meaningful ordering.

## 8. Filters, caching, and performance

### 8.1. The node query cache does not cache every filter

Elasticsearch maintains a node query cache for certain queries executed in filter context. The cache is managed per segment and uses policies/heuristics to decide which queries qualify and are worthwhile to cache.

Do not claim that:

- Every `term`/`range` filter is cached.
- A filter stays cached forever regardless of segment merges or refreshes.
- Caching always makes queries faster in every scenario.
- `constant_score` automatically creates a separate cache per request.

The query cache is an internal optimization mechanism; write semantically accurate queries first, then observe cache hits/misses and latency if optimization is needed.

### 8.2. Node query cache vs. request cache

| Mechanism | Scope / Meaning |
|---|---|
| Node query cache | Caches results of eligible queries/filters per segment on a node |
| Shard request cache | Caches search request results at the shard level under suitable conditions; typically useful for aggregation queries with `size: 0` |
| Application cache | Cache managed by the application, requiring explicit handling of keys, invalidation, permissions, and freshness |

Do not confuse `filter context` with `request_cache=true`. The two mechanisms have different purposes and operating conditions.

### 8.3. Selectivity and condition order

You do not need to manually reorder elements inside the `filter` array by selectivity to force Elasticsearch to execute in a specific sequence. The query optimizer can alter execution order. Focus instead on:

- Fields having proper mappings (`keyword`, numeric, date, boolean).
- Filters having accurate semantics without unintended type conversions.
- Avoiding overly broad queries or expensive wildcards when a better mapping solution exists.
- Reasonable shard counts and data distribution.
- Measuring real workloads instead of guessing intuitively.

### 8.4. Filters can reduce scoring cost

If a condition is purely "price below threshold", placing it in `filter` avoids calculating scores for that condition. However, the main scoring query still has to run over the qualifying documents. Overall benefit depends on selectivity, mapping, and query structure.

## 9. `post_filter` and aggregations: a distinction worth knowing

In queries with faceted navigation, you sometimes want aggregations to display counts across the entire base search result set, while hits are further filtered by a user's selection.

- `query.bool.filter` restricts both hits and aggregations.
- `post_filter` filters hits only after aggregations have already been computed over the query's matching document set.

Conceptual example:

~~~http
GET /catalog-compound-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe"
    }
  },
  "aggs": {
    "categories": {
      "terms": {
        "field": "category"
      }
    }
  },
  "post_filter": {
    "term": {
      "brand": "Acme"
    }
  }
}
~~~

The `categories` aggregation reflects the result set of the `match` query before `post_filter`; the final hits are further restricted to brand `Acme`. If brand were placed in `query.bool.filter`, the aggregation would also be restricted to that brand. Choose whichever matches the product's desired facet UX.

Never use `post_filter` as a security mechanism: if an aggregation exposes data outside a user's permissions, filtering hits after aggregation does not protect that data.

## 10. Sort, `_score`, and constant score

### 10.1. Sorting by relevance

If no sort is specified, Elasticsearch typically sorts by `_score` descending. In a compound query, the score may combine scoring clauses like `match` with bonuses from `constant_score` placed in `should`.

### 10.2. Sorting by field

Example:

~~~http
GET /catalog-compound-lab/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe" } }
      ],
      "filter": [
        { "term": { "available": true } }
      ]
    }
  },
  "sort": [
    { "price_minor": "asc" }
  ]
}
~~~

When sorting by a field, order is governed by price rather than `_score` first. If you want relevance first with price as a tie-breaker, declare:

~~~json
{
  "sort": [
    { "_score": "desc" },
    { "price_minor": "asc" }
  ]
}
~~~

Do not expect `constant_score` to alter ordering if the query sorts by another field without `_score` in the sort list.

### 10.3. Tie-breakers when multiple documents share the same score

If only `constant_score` is used, every matching document has the same score. Ordering among them conveys no relevance. You can add sorting by `created_at`, `price_minor`, or another stable field per product requirements.

For deep pagination, consider `search_after` with a deterministic tie-breaker sort. Do not rely on `_score` as a unique cursor since multiple documents can tie on score.

## 11. Explaining and profiling queries

### 11.1. `_explain`

Use `_explain` to see which query clauses a specific document matched and how its score was constructed:

~~~http
GET /catalog-compound-lab/_explain/P001
{
  "query": {
    "bool": {
      "must": [
        { "match": { "description": "tai nghe bluetooth chống ồn" } }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } }
      ],
      "should": [
        {
          "constant_score": {
            "filter": {
              "term": { "featured": true }
            },
            "boost": 2.0
          }
        }
      ]
    }
  }
}
~~~

Compare P001 (featured) with P002 (not featured). The explanation confirms whether the bonus contributed to the score and whether filters were satisfied.

### 11.2. `_profile`

~~~http
GET /catalog-compound-lab/_search
{
  "profile": true,
  "query": {
    "bool": {
      "must": [
        { "match": { "description": "tai nghe bluetooth chống ồn" } }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } }
      ]
    }
  }
}
~~~

Profile shows the query execution phases per shard, which is useful when investigating slow queries. It introduces overhead and does not replace end-to-end benchmarks; do not enable it for all production requests.

### 11.3. Reading the response

Check:

- `hits.total.value` and `hits.total.relation`.
- `hits.hits[]._id`, `_source`, `_score`.
- `timed_out` and `_shards.failed`.
- `took` and end-to-end application latency.
- Whether aggregations use the pre-filter or post-filter document set as intended.
- Whether sorting prioritizes `_score` or a business field.

HTTP 200 does not guarantee complete results if `timed_out: true` or shards failed.

## 12. Security and correctness of filter conditions

A filter can restrict results by tenant, owner, or access rights, yet **putting a tenant condition in Query DSL does not by itself make authorization secure** if clients are allowed to modify queries freely.

For example, the backend must obtain the tenant from an authenticated security context:

~~~http
GET /tenant-documents/_search?routing=tenant-a
{
  "query": {
    "bool": {
      "must": [
        { "match": { "content": "hợp đồng" } }
      ],
      "filter": [
        { "term": { "tenant_id": "tenant-a" } }
      ]
    }
  }
}
~~~

`tenant-a` in the example must be determined by the backend after authentication/authorization, never trusted directly from user parameters. Routing only optimizes which shard is queried; it is not a security boundary. Enforce permissions at the application layer and/or via appropriate Elasticsearch security mechanisms.

Similarly, filters for `status`, `owner_id`, or `visibility` must be applied server-side across every endpoint capable of returning data. Do not let an export or aggregation endpoint bypass permission filters that the main search endpoint enforces.

## 13. Java and Spring Boot integration

### 13.1. Elasticsearch Java API Client

The example below illustrates a query with full-text search, structural filters, and a `constant_score` bonus. Builder methods may vary across client versions; check your project dependencies before use.

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch._types.query_dsl.Operator;

import java.io.IOException;

public class CatalogSearchGateway {
    private final ElasticsearchClient client;

    public CatalogSearchGateway(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<ProductDocument> search(String userQuery)
            throws IOException {
        if (userQuery == null || userQuery.isBlank()) {
            throw new IllegalArgumentException("Query must not be blank");
        }

        return client.search(s -> s
            .index("catalog-products-read")
            .query(q -> q.bool(b -> b
                .must(m -> m.match(mm -> mm
                    .field("name")
                    .query(userQuery)
                    .operator(Operator.Or)
                ))
                .filter(f -> f.term(t -> t
                    .field("category")
                    .value(FieldValue.of("audio"))
                ))
                .filter(f -> f.term(t -> t
                    .field("available")
                    .value(FieldValue.of(true))
                ))
                .filter(f -> f.range(r -> r.number(n -> n
                    .field("price_minor")
                    .lte(2000000.0)
                )))
                .should(sh -> sh.constantScore(cs -> cs
                    .filter(f -> f.term(t -> t
                        .field("featured")
                        .value(FieldValue.of(true))
                    ))
                    .boost(2.0f)
                ))
            ))
            .size(20),
            ProductDocument.class
        );
    }
}
~~~

Corresponding separation in the code:

- `must`: content that must match and contribute score.
- `filter`: category, availability, and price only restrict the result set.
- `should`: featured is a fixed-score boost signal.
- Alias: the gateway does not depend on physical index names.

Real applications must pull tenant/owner from the security context, cap query length, set timeouts, handle shard failures, and record metrics without logging sensitive data.

### 13.2. Spring Data Elasticsearch

With Spring Data Elasticsearch, `NativeQuery` and `ElasticsearchOperations` can be used to construct Query DSL. The example below illustrates builder structure; exact APIs/imports depend on the Spring Data version:

~~~java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q
        .bool(b -> b
            .must(m -> m
                .match(mm -> mm
                    .field("name")
                    .query("tai nghe bluetooth")
                )
            )
            .filter(f -> f
                .term(t -> t
                    .field("category")
                    .value("audio")
                )
            )
            .filter(f -> f
                .term(t -> t
                    .field("available")
                    .value(true)
                )
            )
        )
    )
    .withMaxResults(20)
    .build();

SearchHits<ProductDocument> hits =
    elasticsearchOperations.search(query, ProductDocument.class);
~~~

If `constant_score` is needed, build the query using the version-appropriate native Query DSL/builder. Do not move all conditions into `must` merely because the builder code is easier to write.

## 14. Anti-patterns and fixes

| Anti-pattern | Problem | Fix |
|---|---|---|
| Putting category, boolean, or range into `must` just to filter | Non-relevance conditions participate in scoring | Move them to `filter` |
| Putting full-text `match` into `filter` | Loses text relevance scores | Place in `must` or `should` as required |
| Using `constant_score` for all full-text queries | Every matching document gets the same score, losing BM25 ranking | Keep full-text queries in scoring context |
| Putting `constant_score` inside `bool.filter` expecting a boost | Filter context ignores the child clause's score | Place in `should`/`must` if it needs to contribute score |
| Setting a `constant_score` boost too high | Featured but irrelevant documents can outrank relevant results | Evaluate boost against a gold set and top-k |
| Using `should` as a mandatory condition without a threshold | When `must`/`filter` is present, `should` can become optional | Set bool-level `minimum_should_match` |
| Letting clients pass tenant filters directly | Users can tamper with conditions and read unauthorized data | Build filters from server-side security context |
| Assuming every filter is cached | Wrong performance expectations | Measure query cache and real workloads |
| Confusing node query cache with request cache | Choosing the wrong optimization mechanism | Understand the scope and conditions of each cache |
| Sorting by price while expecting `_score` to lead | Field sort dictates ordering | Add `_score` to sort if needed |
| Looking only at `_score` and calling it a probability | Misinterpreting relevance | Use relevance metrics and evaluation labels |
| Using a filter to hide data in aggregations without checking permissions | Facets/exports can leak data | Enforce server-side authorization for both hits and aggs |

## 15. Application query design workflow

A practical workflow:

1. List which conditions are **mandatory** and which are only **preferred/prioritized**.
2. Classify fields: `text`, `keyword`, boolean, numeric, date, vector.
3. Put full-text relevance into `must` or `should`.
4. Put category, price, status, tenant, and date ranges into `filter`.
5. Use `must_not` for exclusion conditions.
6. Only use `constant_score` when a true/false condition needs to contribute a fixed score.
7. Check `should` defaults and set `minimum_should_match` when required.
8. Decide whether to sort by `_score`, a field, or both.
9. Check whether aggregations should be affected by filters; consider `post_filter` if facets need a different set.
10. Evaluate relevance, latency, and access control before deploying.

### 15.1. Quick decision matrix

| Question | Usually appropriate choice |
|---|---|
| User needs to find content close to a query? | `match` in `must` |
| Price must be below a threshold? | `range` in `filter` |
| Only retrieve active documents? | `term` in `filter` |
| Exclude deleted documents? | `must_not` in bool |
| Brand is preferred but not mandatory? | `should` |
| `featured` flag adds an exact fixed score? | `constant_score` in `should` |
| All documents passing a filter receive the same score? | Top-level `constant_score` |
| Condition restricts hits only while aggregations need a wider set? | `post_filter` |
| Tenant/owner condition enforces access rights? | Server-side authorization + proper filter; never trust client |

## 16. Practice exercises

### Exercise 1 — Classify query clauses

For a catalog search, classify the following conditions into `must`, `filter`, `should`, or `must_not`:

- Product name is relevant to "tai nghe bluetooth".
- Category is `audio`.
- Price is at most 2,000,000.
- Only in-stock products.
- Exclude `discontinued` products.
- Prefer brand `Acme`.
- Featured products get a fixed bonus.

Explain which conditions affect `_score`.

### Exercise 2 — Compare query context and filter context

Write two queries equivalent in document set:

1. Using `bool.must` with `term category=audio`.
2. Using `bool.filter` with the same condition.

Inspect `_score` and explain why `filter` is better when category is strictly a business condition.

### Exercise 3 — Standalone constant score

Create a `constant_score` query filtering in-stock `audio` products with boost 1.5. Check the score of every hit. Then add a sort on `price_minor` and explain why ordering no longer follows the score.

### Exercise 4 — Featured bonus

Write a query with `must match name`, filters for category/available/price, and `should constant_score` for `featured=true` with boost 2.0. Compare `_score` between featured and non-featured documents; use `_explain` to verify the bonus.

### Exercise 5 — Misplaced constant_score

Put `constant_score` inside `bool.filter` with boost 10.0. Inspect the final `_score` and explain why the bonus is not added. Move the clause to `should` and run again.

### Exercise 6 — Default `should`

Create a bool query with `must`, `filter`, and two `should` clauses. Omit `minimum_should_match`, then verify that documents matching no `should` can still be returned. Next set `minimum_should_match: 1` and compare.

### Exercise 7 — Facets and post_filter

Create an aggregation counting categories for a text query. Compare placing a brand filter in `bool.filter` versus `post_filter`. Explain which document set is used to compute the aggregation in each case.

### Exercise 8 — Relevance evaluation

Build a gold set of at least 30 queries. Compare:
- Full-text + filter.
- Full-text + filter + constant-score featured bonus.
- Full-text + filter + brand boost via `should`.

Measure Precision@10, MRR/nDCG, P95/P99, and result counts. Determine a boost level that avoids pushing less relevant results too high.

### Exercise 9 — Java/Spring integration

Design `CatalogSearchGateway` with a full-text query, tenant/category/price filters, featured bonus, and relevance sorting. Describe how to obtain tenant from the security context, check shard failures, cap query inputs, and write integration tests.

## 17. Key takeaways

- **Query context** both determines matching documents and computes `_score`; suited for full-text relevance.
- **Filter context** only determines whether a document qualifies; suited for category, boolean, tenant, range, and date conditions.
- `bool.must` and `bool.should` can contribute score; `bool.filter` and `must_not` do not contribute score.
- **`constant_score`** runs its sub-query in filter context and assigns a fixed score to matching documents.
- To make a filter condition add a fixed bonus to ranking, place `constant_score` inside `bool.should` or an appropriate scoring context.
- Putting `constant_score` inside `bool.filter` discards its score; the boost is not added to the final score.
- When a bool has `must`/`filter`, `should` is optional by default; use `minimum_should_match` when matching is mandatory.
- The node query cache does not cache every filter and is not the same as the shard request cache.
- `post_filter` affects hits after aggregations; understand this clearly when designing facets and access controls.
- Sorting by a field overrides relevance order; include `_score` in `sort` if relevance should take precedence first.
- A tenant filter in a query does not replace authorization; the backend must derive data scope from an authenticated identity.

In Java/Spring Data Elasticsearch applications, cleanly separate **filtering conditions**, **ranking signals**, and **access permissions**. When these three groups are modeled accurately, Query DSL becomes easier to read, scores become more meaningful, and search behavior becomes easier to test and operate.
