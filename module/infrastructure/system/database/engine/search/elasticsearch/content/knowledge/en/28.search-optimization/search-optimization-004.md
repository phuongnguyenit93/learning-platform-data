# Optimizing Filters, Searched Field Count, and Wildcard Queries

## 1. Why Optimize These Three Areas?

An Elasticsearch query can run slowly even on a moderately sized index if the application:

- Puts filtering conditions in query context, forcing Elasticsearch to compute relevance scores for clauses that do not need ranking.
- Searches across too many fields via `multi_match` or wildcard field expansion.
- Uses leading wildcards starting with `*`, forcing the engine to examine a very broad range of terms.
- Uses the wrong field type, such as exact matching on `text` instead of `keyword`.
- Returns too many fields and too many hits in the response.

The three optimization areas in this lesson are closely connected:

1. **Filters:** narrow the document set using exact conditions without scoring those conditions.
2. **Searched field count:** control how many fields expand into query clauses, analyzers, boosts, and score combinations.
3. **Wildcards:** choose the right field type and string matching strategy to avoid scanning excessive terms.

No single syntax is fastest for every dataset. Optimization must rely on mappings, data distribution, filter reuse rates, shard counts, query types, and measured latency.

This lesson belongs to the **Search Optimization** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module. The module teaches indexing, full-text search, and document analysis—from mappings, analyzers, Query DSL, and relevance scoring to aggregations, vector search, shard management, query optimization, security, and Java/Spring Data Elasticsearch integration.

### Learning Objectives

After this lesson, you will be able to:

1. Choose `filter` or `must` appropriately based on each condition's purpose.
2. Use `term`, `terms`, `range`, and `exists` with appropriate mappings.
3. Understand the query cache, request cache, and cache limitations.
4. Avoid `post_filter` when the goal is reducing aggregation cost.
5. Reduce searched fields and control field expansion.
6. Choose `multi_match` types or `combined_fields` according to search semantics.
7. Use `copy_to` when creating a combined search field makes sense.
8. Understand why leading wildcards are expensive.
9. Choose `prefix`, `index_prefixes`, `edge_ngram`, `search_as_you_type`, or the `wildcard` field type.
10. Measure performance with the Profile API, slow logs, and controlled benchmarks.

## 2. Filter Context vs. Query Context

Elasticsearch distinguishes two execution contexts:

| Context | Purpose | Computes Relevance Score? | Example |
|---|---|---|---|
| Query context | Determine how well a document matches | Yes | `match`, `multi_match` |
| Filter context | Check whether a document satisfies a condition | No | `term`, `range`, `exists` inside `filter` |

When a condition only decides whether a document is included, place it in `bool.filter`. When a condition should influence ranking, place it in `must` or `should` in query context.

### 2.1. Basic Query DSL

Example searching products by text while restricting status, category, price, and stock:

```http
GET products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "wireless keyboard"
          }
        }
      ],
      "filter": [
        { "term": { "status": "active" } },
        { "term": { "category": "accessories" } },
        {
          "range": {
            "price": {
              "gte": 20,
              "lte": 100
            }
          }
        },
        { "term": { "in_stock": true } }
      ]
    }
  }
}
```

In this example:

- `match` searches text content and contributes the relevance score.
- The `filter` clauses strictly exclude ineligible documents.
- A document must satisfy all filters to appear in results.

Moving `status`, `category`, `price`, and `in_stock` into `must` forces Elasticsearch to compute scores for those conditions even though the application does not want them affecting rank. That makes queries more complex and scores harder to explain.

### 2.2. When to Use `must`, `filter`, and `should`

- `must`: mandatory clause, contributes to relevance score.
- `filter`: mandatory clause, does not contribute to relevance score.
- `should`: score-boosting clause or alternative condition depending on `minimum_should_match`.
- `must_not`: excludes documents, does not contribute to relevance score.

A common mistake is adding `should` clauses to a `bool` query that already has `must` or `filter` and expecting at least one `should` to match. When a `bool` query has `must` or `filter`, `minimum_should_match` defaults to `0`. If at least one `should` branch must match, set `minimum_should_match` explicitly.

Example:

```json
{
  "bool": {
    "filter": [
      { "term": { "status": "active" } }
    ],
    "should": [
      { "term": { "brand": "acme" } },
      { "term": { "brand": "contoso" } }
    ],
    "minimum_should_match": 1
  }
}
```

### 2.3. Filter-Only Search

If you only need filtering with no relevance ranking, you can use `constant_score`:

```http
GET products/_search
{
  "query": {
    "constant_score": {
      "filter": {
        "bool": {
          "filter": [
            { "term": { "status": "active" } },
            { "term": { "category": "accessories" } },
            { "range": { "price": { "lte": 50 } } }
          ]
        }
      },
      "boost": 1
    }
  }
}
```

`constant_score` assigns the same score to every matching document. This is useful when results only need to satisfy conditions, such as listing active devices or filtering by processing state.

## 3. Choosing the Right Mapping for Filters

Efficient filtering starts with appropriate mappings. Elasticsearch does not automatically treat every string field as an exact value.

| Data Type | Used For | Common Queries |
|---|---|---|
| `keyword` | IDs, statuses, codes, categories, tags | `term`, `terms`, `prefix`, `wildcard` |
| `text` | Natural language content | `match`, `match_phrase`, `multi_match` |
| `integer`, `long`, `double`, `scaled_float` | Quantities, prices, scores | `term`, `range` |
| `date` | Timestamps, time ranges | `range` |
| `boolean` | On/off flags | `term` |
| `ip` | IP addresses and subnets | `term`, `range` |

### 3.1. Do Not Use `term` Queries to Search Analyzed Text

A `text` field is split into tokens by an analyzer. For `Wireless Keyboard`, the analyzer may emit tokens `wireless` and `keyboard`. A `term` query does not analyze the input string, so:

```http
GET products/_search
{
  "query": {
    "term": {
      "title": "Wireless Keyboard"
    }
  }
}
```

often fails to match as the query author expected. Use `match` for full-text search:

```http
GET products/_search
{
  "query": {
    "match": {
      "title": "Wireless Keyboard"
    }
  }
}
```

If exact matching is needed, add a `keyword` multi-field:

```json
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      }
    }
  }
}
```

Then:

- `title` handles full-text search.
- `title.raw` handles sorting, aggregations, and exact filtering.

### 3.2. Normalizer for `keyword`

If you want case-insensitive exact matching, you can use a `keyword` normalizer:

```http
PUT products-normalized
{
  "settings": {
    "analysis": {
      "normalizer": {
        "lowercase_normalizer": {
          "type": "custom",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "brand": {
        "type": "keyword",
        "normalizer": "lowercase_normalizer"
      }
    }
  }
}
```

Query:

```http
GET products-normalized/_search
{
  "query": {
    "term": {
      "brand": "ACME"
    }
  }
}
```

The normalizer is applied at index time and when processing `term` queries on that field. If you change the analyzer/normalizer of a field that already holds data, you typically need to create a new index and reindex so existing documents are normalized consistently.

## 4. Optimizing `term`, `terms`, `range`, and `exists` Filters

### 4.1. `term` Filter

Use `term` for a single exact value:

```json
{
  "term": {
    "status": "published"
  }
}
```

Values such as status, tenant ID, product code, and event type should usually be mapped as `keyword`.

### 4.2. `terms` Filter

Use `terms` when any one of multiple values is accepted:

```json
{
  "terms": {
    "category": ["keyboard", "mouse", "monitor"]
  }
}
```

Do not build multiple individual `should` `term` clauses when the semantics are simply an OR on the same field. `terms` expresses intent clearly and avoids an unnecessary query tree.

Very large term lists still carry request transfer, query construction, and execution costs. Keep lists as small as necessary, deduplicate values, and check the cluster's `index.max_terms_count` limit. For huge or frequently changing lists, consider alternative data modeling or terms lookup if appropriate.

### 4.3. `range` Filter

Example filtering by date and price:

```http
GET products/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "range": {
            "price": {
              "gte": 50,
              "lt": 200
            }
          }
        },
        {
          "range": {
            "created_at": {
              "gte": "2026-01-01T00:00:00Z",
              "lt": "2027-01-01T00:00:00Z"
            }
          }
        }
      ]
    }
  }
}
```

Prefer half-open intervals (`gte` + `lt`) for time boundaries to avoid overlap between adjacent windows. Normalize timezones in the application and use `date` instead of storing timestamps as `text` strings.

### 4.4. `exists` Filter

`exists` checks whether a field has an indexed value:

```json
{
  "exists": {
    "field": "description"
  }
}
```

A field present in the source JSON is not guaranteed to count as existing in the index: `null` values, empty arrays, or fields excluded by mapping may produce no indexed value.

### 4.5. Combining Filters in `bool`

Example:

```http
GET products/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } },
        { "terms": { "region": ["vn", "sg"] } },
        { "range": { "price": { "gte": 10, "lte": 500 } } },
        { "exists": { "field": "sku" } }
      ],
      "must_not": [
        { "term": { "is_deleted": true } }
      ]
    }
  }
}
```

Do not manually reorder filters assuming the first listed clause always runs first. Elasticsearch/Lucene can optimize the execution plan. Write queries with accurate semantics, then measure performance on real data.

## 5. Query Cache and Request Cache

Caching can speed up repeated queries, but not every filter is cached and caching should never be treated as a cure for a poorly designed query.

### 5.1. Node Query Cache

The query cache stores results of certain queries in filter context at the shard/segment level according to Elasticsearch's cache management policies. The cache:

- Is managed automatically per node and segment.
- Uses eviction policies when memory is needed.
- Only caches queries matching the engine's heuristics.
- Can be invalidated when segments change or merge.
- Does not guarantee every filter will be cached.

Highly reusable filters like `status=active` or popular `tenant_id` values can benefit. Filters containing constantly changing or nearly unique per-request values yield little reuse.

Do not try to force caching on a high-cardinality filter that almost never repeats. Lookup and cache management overhead may bring no benefit.

### 5.2. Request Cache

The request cache stores search request results at the shard level. It is usually beneficial for repeated aggregation/search requests, particularly requests returning no hits (`size: 0`). The request cache differs from the node query cache:

| Cache | What Does It Cache? | Usually Helpful When |
|---|---|---|
| Node query cache | Filter query results per segment | Same filter is reused across many requests |
| Shard request cache | Full search request result at the shard | Repeated aggregation/dashboard queries on slowly changing data |

The request cache is invalidated when shard data changes. Requests containing dynamic values such as `now` rarely leverage the cache because each request produces a different value.

### 5.3. Inspecting Cache Statistics

```http
GET _nodes/stats/indices/query_cache,request_cache
```

Track hits, misses, memory size, evictions, and cache counts. A low cache hit rate does not automatically mean you need a larger cache; first verify whether queries actually repeat and whether data is continuously changing.

### 5.4. Do Not Confuse Caching With Filter Context

Putting a query in `filter` skips scoring. It does not guarantee the result is cached. The query cache has its own heuristics, while the request cache depends on request and shard characteristics.

## 6. Filtering Before Aggregations vs. `post_filter`

Filters in top-level `query` narrow the document set used for both hits and aggregations. `post_filter` filters hits only after aggregations have already been computed over the initial query set.

For example, suppose a dashboard needs aggregations across all active products, while hits should display only the `keyboard` category:

```http
GET products/_search
{
  "size": 10,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "post_filter": {
    "term": {
      "category": "keyboard"
    }
  },
  "aggs": {
    "categories": {
      "terms": {
        "field": "category"
      }
    }
  }
}
```

The `categories` aggregation still runs over all active products; only the hit list is filtered down to the `keyboard` category.

If your goal is reducing work for both hits and aggregations, place the condition in top-level `query.bool.filter`. Use `post_filter` only when you intentionally need different scopes for aggregations and hits.

## 7. Optimizing the Number of Searched Fields

The number of fields in `multi_match` affects the number of query clauses, text analysis work, and how relevance scores are combined. Searching 50 fields is not automatically better than searching 5 well-chosen fields.

### 7.1. Why Field Expansion Is Expensive

When a query uses:

```json
{
  "multi_match": {
    "query": "wireless keyboard",
    "fields": ["*"]
  }
}
```

Elasticsearch must expand the pattern to every matching field. If the mapping has many fields, multi-fields, nested properties, or dynamic fields, the number of searched fields can explode unexpectedly.

Consequences:

- Larger query tree.
- More field analyzers executed.
- More score contributions to combine.
- Harder to control boosts and semantics across title, description, SKU, and metadata.
- Higher risk of hitting resource or clause complexity limits.

### 7.2. Declare Fields Explicitly

Instead of wildcard field expansion, list only the fields that genuinely need to be searched:

```http
GET products/_search
{
  "query": {
    "multi_match": {
      "query": "wireless keyboard",
      "type": "best_fields",
      "fields": [
        "title^4",
        "brand^2",
        "description"
      ]
    }
  }
}
```

For example:

- `title^4`: title carries a high weight.
- `brand^2`: brand is important but weighted below title.
- `description`: supporting body field.

Do not include `sku`, `status`, or `category` in full-text queries when they require exact filtering. Keeping each field in its proper role keeps queries compact and scores predictable.

### 7.3. Field Wildcards vs. Wildcard Queries

Two concepts are frequently confused:

- `fields: ["title", "description"]` is an explicit list of fields to search.
- `fields: ["*_text"]` is a pattern that expands field names.
- A `wildcard` query with `value: "*phone*"` matches a pattern against terms within a field.

Reducing searched fields addresses field expansion; optimizing wildcard queries addresses pattern matching against terms. Both can occur together, but they are separate problems.

## 8. Choosing `multi_match` Type by Search Semantics

`multi_match` offers multiple types because terms and fields can be combined in different ways. Choosing the wrong type can miss results or produce unpredictable scores.

| Type | How It Combines | Use When |
|---|---|---|
| `best_fields` | Runs query per field, favoring the best-matching field | A single field should contain most of the query |
| `most_fields` | Combines scores across multiple fields | Same content is indexed with multiple analyzers |
| `cross_fields` | Term-centric evaluation across fields with compatible analyzers | Query terms may be spread across multiple fields |
| `phrase` | Phrase query per field | Adjacent phrase matching is required |
| `phrase_prefix` | Phrase prefix query | Trailing phrase autocomplete |
| `bool_prefix` | Match bool prefix across fields | Search-as-you-type |

### 8.1. `best_fields`

`best_fields` fits when you want one field matching well to outweigh scattered matches across fields. For example, a query might match title or description, with title prioritized:

```http
GET products/_search
{
  "query": {
    "multi_match": {
      "query": "wireless mechanical keyboard",
      "type": "best_fields",
      "fields": ["title^4", "description"],
      "tie_breaker": 0.2
    }
  }
}
```

`tie_breaker` lets a fraction of scores from other matching fields contribute as well. Do not tune `tie_breaker` arbitrarily; evaluate ranking on a representative query set.

### 8.2. `most_fields`

Use `most_fields` when the same content is indexed into multiple fields using different analyzers, such as a standard field paired with an unaccented or synonym-expanded field. Scores from multiple fields can accumulate.

Do not use `most_fields` simply because there are many metadata fields. Semantically distinct fields should not necessarily sum their scores.

### 8.3. `cross_fields` and `combined_fields`

Suppose documents have:

- `first_name`: An
- `last_name`: Nguyen

A user searches `An Nguyen`. If the query requires all terms inside the same field, the document may fail to match because each term sits in a different field. `cross_fields` or `combined_fields` solves this term-centric pattern.

`combined_fields` combines multiple text fields into a logical field for AND/OR and BM25 scoring. The fields must share compatible analyzers:

```http
GET people/_search
{
  "query": {
    "combined_fields": {
      "query": "an nguyen",
      "fields": ["first_name^2", "last_name^2", "nickname"],
      "operator": "and"
    }
  }
}
```

Choose `combined_fields` when semantics dictate that terms may appear across any field in the group. Choose `best_fields` when a single field is expected to hold most of the query phrase. Verify analyzers and relevance before changing types.

## 9. Using `copy_to` to Limit Queried Fields

If the application always searches the same group of fields, you can build a combined field using `copy_to`. Elasticsearch indexes values from the source fields into the target field so queries hit a single field.

Example:

```http
PUT products-search
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "copy_to": "search_text"
      },
      "brand": {
        "type": "keyword",
        "copy_to": "search_text"
      },
      "description": {
        "type": "text",
        "copy_to": "search_text"
      },
      "sku": {
        "type": "keyword"
      },
      "search_text": {
        "type": "text"
      }
    }
  }
}
```

Query:

```http
GET products-search/_search
{
  "query": {
    "match": {
      "search_text": {
        "query": "wireless acme compact keyboard",
        "operator": "and"
      }
    }
  }
}
```

`copy_to` lets queries target a single field. Source values remain in their original fields; `copy_to` does not create a combined property inside `_source`.

### 9.1. Trade-offs of `copy_to`

- Reduces the number of fields queried and simplifies Query DSL.
- Can lose per-source-field boosting if querying only the target field.
- Requires defining the analyzer on the target field.
- Indexes the data an extra time into the target field, increasing index size.
- When highlighting or explaining results, you need to know which source field matched.

If `title` requires a higher boost than `description`, use an explicit `multi_match` or design an appropriate field/strategy. `copy_to` is not a universal default optimization.

### 9.2. Keep Exact Fields Separate From `search_text`

Do not copy status, tenant, timestamp, or ID fields into a full-text field just to reduce queried field count. Keep filtering them using appropriately typed fields. Separating search semantics from filter semantics keeps relevance and mappings clean.

## 10. How Do Wildcard Queries Work?

A `wildcard` query matches terms against a pattern:

- `*`: matches zero or more characters.
- `?`: matches any single character.

Example:

```http
GET products/_search
{
  "query": {
    "wildcard": {
      "sku": {
        "value": "KB-10*"
      }
    }
  }
}
```

This query finds SKUs starting with `KB-10`. Wildcard queries do not analyze text like `match`; they match patterns against indexed terms in the field.

### 10.1. Prefix Wildcards vs. Leading Wildcards

Different patterns carry different costs:

| Pattern | Meaning | Notes |
|---|---|---|
| `KB-10*` | Starts with `KB-10` | Has a fixed prefix; generally easier to optimize |
| `*keyboard` | Ends with `keyboard` | No fixed prefix |
| `*board*` | Contains `board` anywhere | May need to examine a very broad range of terms |
| `K?B-10*` | Any second character | More complex than a pure prefix |

Leading wildcards such as `*phone` or `*board*` are typically expensive because they cannot start from a narrow term prefix. On large indices, latency can grow substantially.

### 10.2. Wildcard Queries Do Not Replace Full-Text Search

Do not use wildcard queries to search natural language content on `text` fields as a substitute for `match`. Wildcards operate on indexed terms; they do not understand synonyms, stemming, tokenization, or sentence semantics.

If the goal is searching `wireless keyboard` linguistically, use `match`/`multi_match`. Wildcards are better suited for codes, identifiers, or character patterns.

### 10.3. Expensive Query Setting

A cluster can set `search.allow_expensive_queries: false` to block certain costly queries, including wildcard queries. This is a useful operational guardrail, though it does not replace proper query design.

If the application accepts wildcards from users, validate pattern length, wildcard count, index scope, and timeouts at the application layer. Do not re-enable expensive queries cluster-wide just to support one unoptimized endpoint.

## 11. Use `prefix` Instead of `wildcard` When Possible

If the requirement is simply "starts with string X", use `prefix`:

```http
GET products/_search
{
  "query": {
    "prefix": {
      "sku": "KB-10"
    }
  }
}
```

A `prefix` query expresses the semantics more directly than `KB-10*`. On `keyword` fields, `prefix` can leverage Lucene's term dictionary and prefix optimizations; performance still depends on cardinality, term counts, and mapping.

Do not switch to `prefix` if the business requirement needs substring or suffix matching. Altering semantics solely for speed returns wrong results.

### 11.1. `index_prefixes` for `text` Fields

For some prefix search use cases on `text`, mappings support `index_prefixes`:

```http
PUT product-suggest-prefix
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "index_prefixes": {
          "min_chars": 2,
          "max_chars": 10
        }
      }
    }
  }
}
```

You can then run prefix queries on `title`. Elasticsearch indexes additional prefix structures to speed up prefixes within the configured range, at the trade-off of larger index size and higher ingest cost.

Choose `min_chars`/`max_chars` based on realistic prefix lengths users type. Do not widen the range beyond what is needed on large datasets.

## 12. Autocomplete With `edge_ngram` or `search_as_you_type`

When users type the first few characters and expect suggestions, wildcards are not the first choice. Index prefixes up front on a field dedicated to autocomplete.

### 12.1. `edge_ngram`

`edge_ngram` emits prefix tokens from the start of each token. For example, the token `keyboard` with `min_gram: 2` and `max_gram: 5` produces prefixes such as `ke`, `key`, `keyb`, and `keybo`.

Example mapping:

```http
PUT products-autocomplete
{
  "settings": {
    "analysis": {
      "filter": {
        "title_edge_ngrams": {
          "type": "edge_ngram",
          "min_gram": 2,
          "max_gram": 15
        }
      },
      "analyzer": {
        "title_autocomplete_index": {
          "tokenizer": "standard",
          "filter": ["lowercase", "title_edge_ngrams"]
        },
        "title_autocomplete_search": {
          "tokenizer": "standard",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "autocomplete": {
            "type": "text",
            "analyzer": "title_autocomplete_index",
            "search_analyzer": "title_autocomplete_search"
          }
        }
      }
    }
  }
}
```

Query:

```http
GET products-autocomplete/_search
{
  "query": {
    "match": {
      "title.autocomplete": {
        "query": "wireless key"
      }
    }
  }
}
```

An autocomplete field increases the number of indexed tokens, which increases index size and ingest cost. `max_gram` should fit the maximum prefix length. If a search term exceeds `max_gram`, tokens may fail to match as expected; rather than raising `max_gram` without bound, design the UX and analyzer appropriately.

### 12.2. `search_as_you_type`

`search_as_you_type` is a field type built for search-as-you-type autocomplete. Elasticsearch creates subfields supporting prefixes and shingles.

```http
PUT products-sayt
{
  "mappings": {
    "properties": {
      "title": {
        "type": "search_as_you_type"
      }
    }
  }
}
```

Query:

```http
GET products-sayt/_search
{
  "query": {
    "multi_match": {
      "query": "wireless key",
      "type": "bool_prefix",
      "fields": [
        "title",
        "title._2gram",
        "title._3gram"
      ]
    }
  }
}
```

Use `search_as_you_type` when you need word- and phrase-order-aware autocomplete. Use `edge_ngram` when you need fine-grained control over analyzers, `min_gram`/`max_gram`, or want to reuse prefix indexing on a dedicated field.

### 12.3. Choosing an Autocomplete Strategy

| Requirement | Approach |
|---|---|
| SKU starting with a prefix | `prefix` on `keyword` |
| Prefixes of individual words in a title | `search_as_you_type` or `edge_ngram` |
| Arbitrary substring inside long strings | Consider `wildcard` field type |
| Linguistic content search | `match`/`multi_match` |
| Exact ID or code | `term` on `keyword` |

## 13. The `wildcard` Field Type for Long Strings and Many Patterns

Distinguish clearly between:

- A `wildcard` query, which is a query type using patterns.
- A `wildcard` field type, which is a mapping type optimized for certain pattern-matching use cases on strings.

The `wildcard` field type is designed for long, high-cardinality strings and grep-like queries using wildcard/regexp patterns—for instance, log paths, machine identifiers, or identifier strings queried with varied patterns.

Mapping:

```http
PUT machine-events
{
  "mappings": {
    "properties": {
      "machine_id": {
        "type": "wildcard"
      },
      "message": {
        "type": "text"
      },
      "event_time": {
        "type": "date"
      }
    }
  }
}
```

Substring query:

```http
GET machine-events/_search
{
  "query": {
    "wildcard": {
      "machine_id": {
        "value": "*sensor-42*"
      }
    }
  }
}
```

### 13.1. When Is the `wildcard` Field Useful?

- Strings can be long and have many distinct values.
- Users need to match patterns in the middle or end of strings.
- Data is identifier/log-like rather than natural language.
- Wildcard/regexp queries are a core use case and have been benchmarked.

### 13.2. When Should You Avoid It?

- Exact match is the primary query: `keyword` is usually better.
- Sorting or aggregations are required on the values: check field type capabilities and consider a separate `keyword` multi-field.
- Content requires full-text analysis: use `text`.
- Only prefix matching is needed: use `prefix` or an autocomplete field.

The `wildcard` field type is not free. It uses a different index structure with storage, indexing, and query trade-offs. Do not replace all `keyword` fields with `wildcard`.

## 14. Optimizing Wildcard Queries

When wildcards are a genuine business requirement, minimize the scope of work:

1. Place selective conditions such as tenant, status, and time range in `bool.filter`.
2. Query only the exact field needing pattern matching.
3. Limit `size` and `_source`.
4. Enforce pattern length and wildcard count limits at the API layer.
5. Prefer a fixed prefix if business logic allows.
6. Consider the `wildcard` field type for long/high-cardinality strings.
7. Benchmark with production-like term distributions and data.

Example combining filters with a wildcard:

```http
GET machine-events/_search
{
  "size": 20,
  "_source": ["machine_id", "event_time"],
  "query": {
    "bool": {
      "filter": [
        { "term": { "environment": "production" } },
        {
          "range": {
            "event_time": {
              "gte": "2026-11-01T00:00:00Z",
              "lt": "2026-12-01T00:00:00Z"
            }
          }
        },
        {
          "wildcard": {
            "machine_id": {
              "value": "*sensor-42*"
            }
          }
        }
      ]
    }
  }
}
```

The other filters narrow the candidate document set for the query. However, do not assume the order filters are declared guarantees the wildcard runs last or short-circuits in JSON order; the engine optimizes execution automatically.

### 14.1. Validating User-Supplied Patterns

Wildcard endpoints need validation:

- Reject empty patterns or patterns consisting solely of wildcards.
- Cap pattern length.
- Limit the number of `*` and `?` characters.
- Require a fixed prefix when substring matching is unnecessary.
- Restrict index/tenant/time range scope.
- Enforce timeouts and rate limits at the application layer.

Never interpolate arbitrary user strings directly into Query DSL without validation. An overly broad pattern can exhaust cluster resources.

## 15. Optimizing Responses and Pagination

Search cost is not limited to the query phase. The fetch phase and serialization can dominate when responses return many hits or large sources.

### 15.1. Limiting `_source`

Return only the fields the application needs:

```http
GET products/_search
{
  "size": 20,
  "_source": [
    "sku",
    "title",
    "price",
    "brand"
  ],
  "query": {
    "term": {
      "status": "active"
    }
  }
}
```

Source filtering reduces returned payload and serialization volume. If the application only needs a few scalar fields, consider `docvalue_fields` for fields with doc values; not every field is suitable.

### 15.2. `track_total_hits`

By default, Elasticsearch can stop counting exact total hits after a threshold to save work. If the UI only displays the first few pages, exact counting across all results is unnecessary:

```json
{
  "track_total_hits": false
}
```

If business logic requires an exact total document count, enable tracking accordingly. `track_total_hits: true` can make queries more expensive on large result sets.

### 15.3. Avoiding Deep Pagination With `from`/`size`

`from` and `size` suit the first page and shallow pages. When offsets grow large, Elasticsearch must retain many results from shards before discarding the leading items, raising memory and CPU cost.

For deep pagination, use `search_after` with a stable sort. If you need a consistent snapshot while data changes, use Point in Time (PIT):

```http
POST products/_pit?keep_alive=1m
```

Then:

```http
POST /_search
{
  "size": 100,
  "pit": {
    "id": "PIT_ID",
    "keep_alive": "1m"
  },
  "sort": [
    { "created_at": "desc" },
    { "_shard_doc": "asc" }
  ],
  "search_after": [
    "2026-11-20T10:00:00Z",
    12345
  ],
  "query": {
    "term": {
      "status": "active"
    }
  }
}
```

The next page's `search_after` values must come from the sort values of the last hit on the previous page. Do not compute offsets manually. Close the PIT when finished:

```http
DELETE /_pit
{
  "id": "PIT_ID"
}
```

## 16. Measuring and Explaining Query Cost

Do not assume a query is faster simply because its JSON is shorter. Measure on the same data and under the same load.

### 16.1. Profile API

Enable `profile` to inspect query execution timing on each shard:

```http
GET products/_search
{
  "profile": true,
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "wireless keyboard" } }
      ],
      "filter": [
        { "term": { "status": "active" } },
        { "term": { "category": "accessories" } }
      ]
    }
  }
}
```

Profile reveals breakdowns of query components, rewrites, and collectors depending on the query. It is useful for spotting which component takes the most time, though it incurs significant overhead and is not an end-to-end latency metric. It does not fully represent networking, queuing, coordination, fetch serialization, or client processing.

Enable Profile only while investigating and turn it off once sufficient evidence is gathered.

### 16.2. Search Slow Log

Slow logs record queries or fetches exceeding index-level thresholds:

```http
PUT products/_settings
{
  "index.search.slowlog.threshold.query.warn": "2s",
  "index.search.slowlog.threshold.query.info": "1s",
  "index.search.slowlog.threshold.fetch.warn": "1s"
}
```

Choose thresholds based on latency SLOs and workload. Setting them too low can grow logs rapidly and add disk I/O. Slow logs help identify slow requests in live operations; pair them with application traces/correlation IDs to trace the request origin.

### 16.3. Controlled Benchmarking

When comparing two queries or two mappings:

1. Use the same data snapshot and identical shard/replica counts.
2. Keep hardware, JVM, refresh interval, and concurrency unchanged.
3. Warm up before measuring if the goal is steady state.
4. Run enough iterations across representative queries.
5. Compare p50, p95, p99, throughput, CPU, heap, and cache statistics.
6. Test both warm-cache and low-repeat workloads if production exhibits both.
7. Change one factor at a time so you know what drove the improvement.

Elasticsearch Rally can run repeatable benchmarks, store tracks, and compare configurations. Avoid judging an entire system from a single request run.

## 17. Optimized Composite Query Pattern

Suppose a product search endpoint needs to:

- Search content across `title`, `brand`, and `description`.
- Prioritize `title` over `brand` and `description`.
- Include only active products in VN/SG regions.
- Filter by price and update timestamp.
- Return only the fields needed for the results page.

```http
GET products/_search
{
  "size": 20,
  "track_total_hits": false,
  "_source": [
    "sku",
    "title",
    "brand",
    "price"
  ],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "wireless compact keyboard",
            "type": "best_fields",
            "fields": [
              "title^4",
              "brand^2",
              "description"
            ]
          }
        }
      ],
      "filter": [
        { "term": { "status": "active" } },
        { "terms": { "region": ["vn", "sg"] } },
        {
          "range": {
            "price": {
              "gte": 20,
              "lte": 150
            }
          }
        },
        {
          "range": {
            "updated_at": {
              "gte": "2026-01-01T00:00:00Z"
            }
          }
        }
      ],
      "must_not": [
        { "term": { "is_deleted": true } }
      ]
    }
  }
}
```

Why this structure makes sense:

- Full-text runs only across the three semantically searchable fields.
- Boosts express the priority of `title` and `brand`.
- Status, region, price, and date are non-scoring filters.
- Deleted-product exclusion sits in `must_not`.
- The response returns only required fields.
- Exact total hit counting is skipped if the UI does not require it.

This is a starting point for benchmarking, not a universal optimum for every catalog. Tune fields, boosts, filters, and parameters against real data.

## 18. Common Mistakes and Fixes

| Symptom | Possible Cause | Fix |
|---|---|---|
| Exact-match filter returns no results | `term` query on analyzed `text` field | Use a `keyword` subfield or `keyword` mapping |
| Query scores are hard to explain | Status/range conditions placed in `must` | Move non-scoring clauses to `filter` |
| Low cache hit rate | Continuously changing filters or ineligible queries | Inspect reuse patterns; do not force caching |
| Aggregations still process many documents | Using `post_filter` instead of top-level query filter | Move filter to `query.bool.filter` if aggregations should also narrow |
| Search slows down as fields are added | `multi_match` expanding too many fields | List fields explicitly; consider `copy_to` |
| Terms span multiple fields but query misses | Using `best_fields` with `operator: and` | Consider `cross_fields` or `combined_fields` |
| `*text*` wildcard is very slow | Leading wildcard expands a wide term range | Use `prefix`/ngram/`wildcard` field or narrow the dataset |
| Wildcard query rejected | `search.allow_expensive_queries` is `false` | Redesign query; only change setting after assessing risk |
| Autocomplete misses longer words | `edge_ngram.max_gram` lower than search term | Adjust `max_gram` and analyzer for UX needs |
| Prefix query still slow | High cardinality or missing index strategy | Benchmark `index_prefixes`, autocomplete field, or `wildcard` field |
| Slow response despite fast query profile | Fetch, source serialization, network, or coordination | Reduce `_source`, `size`; check slow logs and application traces |
| Deep pages consume heavy resources | Large `from` offset | Use `search_after` and PIT |
| Query profile shows high time differing from user latency | Profile adds overhead and omits end-to-end steps | Cross-check with end-to-end benchmarks and slow logs |

## 19. Pre-Production Optimization Checklist

**Filters and Mappings**

- Do exact values use `keyword` or appropriate typed fields?
- Does full-text search use `match`/`multi_match` instead of `term`?
- Are non-scoring conditions inside `bool.filter`?
- Are `terms` lists kept reasonably sized?
- Do date ranges have clear timezones and boundaries?
- Is `post_filter` avoided when the goal is reducing aggregation work?

**Searched Field Count**

- Is the field list explicit and concise?
- Have you avoided `fields: ["*"]` on large mappings?
- Do boosts reflect business priority?
- Does `multi_match` type match how terms distribute across fields?
- Have `combined_fields` or `copy_to` been considered where appropriate?
- Are filter fields separated from full-text fields?

**Wildcards and Autocomplete**

- Can exact `term` or `prefix` replace a wildcard?
- Do patterns contain leading wildcards?
- Is the `wildcard` field type appropriate for long/high-cardinality strings?
- Is autocomplete better served by `search_as_you_type` or `edge_ngram`?
- Are input pattern lengths, `size`, and query scope constrained?

**Performance and Operations**

- Have query cache/request cache stats been checked?
- Have profiles been used for investigation and slow logs for operations?
- Have p50/p95/p99 been benchmarked under production-like concurrency?
- Are `_source`, `size`, and total hit tracking constrained?
- Does deep pagination use `search_after`/PIT?
- Have CPU, heap, segments, shards, and fetch costs been inspected?

## 20. Practice Exercises and Self-Check Questions

### Exercise 1 — Moving Scoring Clauses to Filters

Create a product index with `title` as `text` and `status`, `category`, and `price` with appropriate types. Write a query placing all clauses in `must`, then move status/category/price into `filter`. Compare scores and Profile API output.

### Exercise 2 — Comparing Cache Behavior

Run the same popular filter repeatedly, then run filters with a random user ID each time. Monitor node query cache hits/misses/evictions. Explain why the two filters differ in reuse.

### Exercise 3 — Reducing Field Expansion

Create a `multi_match` query across many fields, then restrict it to `title`, `brand`, and `description`. Compare query profiles and relevance. Try `best_fields`, `most_fields`, and `combined_fields` on queries with terms spread across `first_name`/`last_name`.

### Exercise 4 — Wildcards and Prefixes

Index a large SKU dataset. Compare `prefix` against wildcard `KB-10*`, then compare `*10*` on `keyword` vs. the `wildcard` field type. Record latency, CPU, and index size.

### Exercise 5 — Autocomplete

Create two indices: one using `edge_ngram` and one using `search_as_you_type`. Run the same prefix query set and measure speed, accuracy, and index size.

### Exercise 6 — Controlled Benchmark

Use Elasticsearch Rally or a benchmark script to run a representative query set. Keep hardware, dataset, and concurrency constant. Report p50/p95/p99 before and after optimization.

### Questions

1. How does filter context differ from query context?
2. Why doesn't a non-scoring filter guarantee every filter is cached?
3. How does the node query cache differ from the shard request cache?
4. When should you use `post_filter`?
5. Why does `term` on a `text` field often fail to return expected results?
6. How does `best_fields` differ from `combined_fields`?
7. When should you use `copy_to`?
8. Why are wildcards starting with `*` typically expensive?
9. How does `prefix` differ from `edge_ngram` and `search_as_you_type`?
10. When is the `wildcard` field type appropriate?
11. Why shouldn't you use Profile as an end-to-end benchmark?
12. Why is `search_after` better suited for deep pagination than `from`/`size`?

## 21. Official References

- [Query and filter context](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-filter-context): distinguishing scoring and filtering.
- [Bool query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query): combining `must`/`filter`/`should`/`must_not`.
- [Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query): strategies for searching across multiple fields.
- [Combined fields query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-combined-fields-query): searching terms across a group of text fields.
- [copy_to](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/copy-to): indexing multiple source fields into a target field.
- [Wildcard query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-wildcard-query): pattern matching and query cost.
- [Wildcard field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword#wildcard-field-type): mapping for pattern-matched/high-cardinality strings.
- [Index prefixes](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/index-prefixes): accelerating prefix queries on `text`.
- [Search as you type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-as-you-type): autocomplete field type.
- [Edge n-gram tokenizer](https://www.elastic.co/docs/reference/text-analysis/analysis-edgengram-tokenizer): generating prefix tokens.
- [Node query cache](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/node-query-cache-settings): caching filter queries.
- [Shard request cache](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/shard-request-cache): caching search request results.
- [Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile): analyzing query execution.
- [Search slow log](https://www.elastic.co/docs/reference/elasticsearch/index-settings/slow-log): logging slow queries/fetches.
- [Paginate search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results): `from`/`size`, `search_after`, and PIT.

**Key takeaway:** Place non-ranking conditions in filter context, choose proper mappings for exact/full-text/range fields, and search only the fields genuinely needed. Use `prefix` or autocomplete indexing when requirements allow; reserve `wildcard` for genuine pattern matching and constrain leading wildcards. Measure queries with Profile for diagnosis and slow logs plus benchmarks for operational evaluation. Every change must be compared on identical data, identical workloads, and result quality.