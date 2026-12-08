# Combining Weights, Business Filters, and Deduplicating Suggestions

A well-designed search suggestion system must accomplish three things simultaneously: rank relevant suggestions at the top, display only business-permitted choices, and avoid repeating the same option. Elasticsearch provides multiple mechanisms to achieve this, though each solves a different piece of the puzzle.

**Completion suggester** suits prefix-based navigational suggestions and supports ranking via `weight`, filtering/boosting via contexts, and deduplication via `skip_duplicates`. **`search_as_you_type`** suits multi-word text queries, filtering via `bool.filter` clauses, and ranking via relevance scores. When multiple documents represent the same logical item, you can apply `collapse` on a normalized key or deduplicate at the application layer.

This lesson belongs to the **Search Suggestions** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches document indexing and search—from mappings, analyzers, Query DSL, and relevance scoring to aggregations, vector search, shard management, query optimization, security, backups, and Java/Spring Data Elasticsearch integration.

After this lesson, you will be able to:

1. Distinguish the completion suggester, `search_as_you_type`, and spell-correction suggesters.
2. Design mappings and weighted suggestion documents.
3. Combine popularity/priority with category or business contexts.
4. Enforce tenant, visibility status, inventory, and locale conditions.
5. Understand the limits of context filtering and avoid treating contexts as arbitrary `bool` filters.
6. Eliminate duplicate suggestions using `skip_duplicates`, `collapse`, and canonical keys.
7. Combine completion with full-text queries in a single API.
8. Integrate, measure, and test suggestion quality in Java/Spring.

> REST API examples use Elasticsearch 8.19/9.x syntax. Parameters may vary across versions; cross-check against documentation for your running cluster.

## 1. Identifying the Type of Suggestion to Build

Elasticsearch supports multiple ways to power search-as-you-type experiences. Picking the right type early simplifies mapping, ranking, and filtering.

| Mechanism | Purpose | Strengths | Limits to remember |
|---|---|---|---|
| `completion` suggester | Fast prefix suggestions, e.g., typing “tai nghe” | Fast lookup, supports `weight`, `contexts`, and `skip_duplicates` | Completion index lives in memory; business filtering relies mainly on contexts |
| `search_as_you_type` | Find documents matching typed phrases | Prefix/infix, full Query DSL, combines `bool` filters and scoring | Needs appropriate queries and creates extra subfields |
| `term` suggester | Suggest replacement words when users mistype | Finds candidates via edit distance | Token-level suggestions, not a full product list |
| `phrase` suggester | Suggest corrections for an entire phrase | Considers word co-occurrence statistics | Requires n-gram/shingle mapping and more configuration |

Examples:

- User types `"tai nghe son"` and expects “Tai nghe Sony WH-1000XM5” immediately → `completion` or `search_as_you_type`.
- User types `"samsng"` and needs a correction to “samsung” → `term`/`phrase` suggester or fuzzy search.
- User types `"tai nghe"` and may see only active, in-stock products belonging to their tenant → `search_as_you_type` with `bool` filters, or `completion` with backend-enforced business contexts.

**Do not use `term`/`phrase` suggesters to replace `completion`.** Term and phrase suggesters focus on spelling correction; completion focuses on navigating to indexed choices.

## 2. Weight and Business Filter Model

A suggestion can carry many attributes:

| Attribute | Role | Example |
|---|---|---|
| Display text | Content returned to the user | `Tai nghe Sony WH-1000XM5` |
| Popularity | Recent search/selection volume | 920 selections |
| Priority | Merchandising or business priority | Campaign product |
| Tenant | Store/customer data boundary | `shop-42` |
| Locale | Language or market | `vi` |
| Visibility/status | Whether eligible to suggest | `active`, `visible` |
| Availability | Whether in stock or still valid | `in_stock` |
| Canonical key | Content identifier for deduplication | `product:sku-1001` |

Separate two decision groups:

- **Mandatory conditions:** tenant, view permissions, active status, visibility, and stock if required by business rules. Documents failing these conditions must be excluded.
- **Ranking signals:** popularity, featured flag, campaign priority, text match quality. These signals only reorder already-eligible documents.

Never use a huge weight to compensate for missing mandatory conditions. An out-of-stock item or one belonging to another tenant must still be excluded regardless of how high its popularity is.

### 2.1. Two Common Ranking Patterns

With the completion suggester, weights are attached when indexing suggestions:

```text
suggestion score
    = indexed weight
      × matching context boost
```

With full-text queries, relevance scores originate from the query and can be tuned via field boosts, `bool.should`, or `function_score`:

```text
final score
    = text relevance
      + optional business boosts
```

This is a conceptual description, not a universal formula across all query types. Exact score combination depends on query type, `boost`, `score_mode`, and `boost_mode`.

### 2.2. Normalizing the Weight Scale

Do not use unbounded raw search counts directly as weights. A single blockbuster item could overwhelm all other results.

A simple weight formula:

```text
weight = clamp(
    base_priority
    + log1p(recent_selection_count) * popularity_factor
    + campaign_bonus,
    minimum = 1,
    maximum = 1000
)
```

- `base_priority`: baseline score so new suggestions are not buried.
- `recent_selection_count`: selections within a rolling time window.
- `log1p`: dampens extreme differences in popularity.
- `campaign_bonus`: time-bounded boost set by business rules.
- `clamp`: bounds weights within a manageable integer range.

This is an application-layer formula to generate positive integers; it is not a built-in Elasticsearch scoring function. Test on real data and verify that popularity does not overpower prefix relevance.

## 3. Creating a Lab Index for Product Suggestions

The lab uses an index containing:

- `title` of type `search_as_you_type` for multi-word text search.
- `suggest` of type `completion` for prefix suggestions.
- `suggest_scope` holding normalized business scopes.
- `canonical_key` to identify documents representing the same choice.
- Business fields such as tenant, active, visibility, stock, and popularity.

Create the index:

```http
PUT /catalog_suggest_lab
{
  "mappings": {
    "properties": {
      "product_id": {"type": "keyword"},
      "canonical_key": {"type": "keyword"},
      "tenant_id": {"type": "keyword"},
      "locale": {"type": "keyword"},
      "title": {"type": "search_as_you_type"},
      "category": {"type": "keyword"},
      "active": {"type": "boolean"},
      "visible": {"type": "boolean"},
      "in_stock": {"type": "boolean"},
      "is_featured": {"type": "boolean"},
      "popularity": {"type": "long"},
      "suggest_scope": {"type": "keyword"},
      "suggest": {
        "type": "completion",
        "contexts": [
          {
            "name": "scope",
            "type": "category",
            "path": "suggest_scope"
          }
        ]
      }
    }
  }
}
```

Explanation:

- `title` automatically creates `title._2gram`, `title._3gram`, and `title._index_prefix` subfields for search-as-you-type.
- `suggest` stores inputs optimized for completion.
- `suggest_scope` is a `category` context read from the document field via `path`.
- `canonical_key` is a stable key used to collapse records representing the same choice.
- `popularity` is the numeric input used to compute weights or adjust full-text scores.

Completion contexts support only `category` and `geo` types; you cannot directly declare boolean, date, or numeric contexts. We encode the required business conditions into a normalized `category` context string.

## 4. Indexing Data with Weights and Business Scopes

Example of a scope representing an eligible choice:

```text
tenant:shop-42|locale:vi|active:1|visible:1|available:1
```

A single scope can encode multiple condition dimensions. Only documents carrying the exact scope requested by the backend are returned by the completion suggester.

Index sample data:

```http
POST /catalog_suggest_lab/_bulk?refresh=true
{"index":{"_id":"p1"}}
{"product_id":"sku-1001","canonical_key":"product:sku-1001","tenant_id":"shop-42","locale":"vi","title":"Tai nghe Sony WH-1000XM5","category":"headphones","active":true,"visible":true,"in_stock":true,"is_featured":true,"popularity":920,"suggest_scope":["tenant:shop-42|locale:vi|active:1|visible:1|available:1","tenant:shop-42|locale:vi|active:1|visible:1|available:1|featured:1"],"suggest":{"input":["Tai nghe Sony WH-1000XM5","Sony WH-1000XM5"],"weight":92}}
{"index":{"_id":"p2"}}
{"product_id":"sku-1002","canonical_key":"product:sku-1002","tenant_id":"shop-42","locale":"vi","title":"Tai nghe Bluetooth JBL","category":"headphones","active":true,"visible":true,"in_stock":true,"is_featured":false,"popularity":510,"suggest_scope":["tenant:shop-42|locale:vi|active:1|visible:1|available:1"],"suggest":{"input":"Tai nghe Bluetooth JBL","weight":64}}
{"index":{"_id":"p3"}}
{"product_id":"listing-1003","canonical_key":"product:sku-1001","tenant_id":"shop-42","locale":"vi","title":"Tai nghe Sony WH-1000XM5","category":"headphones","active":true,"visible":true,"in_stock":true,"is_featured":false,"popularity":210,"suggest_scope":["tenant:shop-42|locale:vi|active:1|visible:1|available:1"],"suggest":{"input":"Tai nghe Sony WH-1000XM5","weight":38}}
{"index":{"_id":"p4"}}
{"product_id":"sku-1004","canonical_key":"product:sku-1004","tenant_id":"shop-42","locale":"vi","title":"Tai nghe Sony WH-1000XM4","category":"headphones","active":false,"visible":false,"in_stock":true,"is_featured":false,"popularity":1200,"suggest_scope":["tenant:shop-42|locale:vi|active:0|visible:0|available:1"],"suggest":{"input":"Tai nghe Sony WH-1000XM4","weight":100}}
{"index":{"_id":"p5"}}
{"product_id":"sku-1005","canonical_key":"product:sku-1005","tenant_id":"shop-42","locale":"vi","title":"Tai nghe gaming HyperX","category":"headphones","active":true,"visible":true,"in_stock":false,"is_featured":false,"popularity":800,"suggest_scope":["tenant:shop-42|locale:vi|active:1|visible:1|available:0"],"suggest":{"input":"Tai nghe gaming HyperX","weight":80}}
{"index":{"_id":"p6"}}
{"product_id":"sku-2001","canonical_key":"product:sku-2001","tenant_id":"shop-99","locale":"vi","title":"Tai nghe Sony WH-1000XM5","category":"headphones","active":true,"visible":true,"in_stock":true,"is_featured":true,"popularity":1800,"suggest_scope":["tenant:shop-99|locale:vi|active:1|visible:1|available:1","tenant:shop-99|locale:vi|active:1|visible:1|available:1|featured:1"],"suggest":{"input":"Tai nghe Sony WH-1000XM5","weight":100}}
```

The sample data intentionally covers edge cases:

- `p1` and `p3` share the same suggestion text and canonical key, yet are two separate listing documents.
- `p4` has high popularity but is inactive/hidden.
- `p5` is out of stock.
- `p6` belongs to another tenant.

Within `shop-42`'s scope, `p4`, `p5`, and `p6` must not be suggested. Their exclusion must happen before rendering to the user.

## 5. Using Weights to Rank Completion Suggestions

Completion suggestions allow each input to carry a weight. Weight is a positive integer (or a string representing a positive integer) used to rank suggestions.

A document can declare multiple inputs with distinct weights:

```json
{
  "suggest": [
    {
      "input": "Tai nghe Sony WH-1000XM5",
      "weight": 92
    },
    {
      "input": "Sony WH-1000XM5",
      "weight": 70
    }
  ]
}
```

The object-array form allows assigning individual weights per input. The shorthand form with a string list does not support per-input weights.

### 5.1. Basic Completion Query

```http
POST /catalog_suggest_lab/_search
{
  "_source": [
    "product_id",
    "canonical_key",
    "title",
    "category",
    "popularity"
  ],
  "suggest": {
    "product_suggest": {
      "prefix": "tai nghe",
      "completion": {
        "field": "suggest",
        "size": 10
      }
    }
  }
}
```

Each returned option contains `text`, `_index`, `_id`, `_score`, and by default can include `_source`. With the completion suggester, `_score` reflects the indexed weight (along with any matching context boosts if the query passes contexts).

Do not confuse `weight` with automatic popularity. Elasticsearch does not read `popularity` and convert it into completion `weight`. The application or ingest pipeline must compute `weight` and write it to the `completion` field.

### 5.2. Returning Minimal `_source`

Completion suggestions can return the document's entire `_source` by default. For large documents, this increases disk fetches and network payloads.

Use source filtering in the Search API:

```http
POST /catalog_suggest_lab/_search
{
  "_source": [
    "product_id",
    "canonical_key",
    "title",
    "category"
  ],
  "suggest": {
    "product_suggest": {
      "prefix": "tai nghe",
      "completion": {
        "field": "suggest",
        "size": 8
      }
    }
  }
}
```

Return only fields the frontend needs for display or navigation. Never expose internal fields such as cost price, moderation notes, or unnecessary tenant metadata in the response.

## 6. Filtering by Business Context

By default, the completion suggester considers all documents in the index. To restrict suggestions to a subset or boost by business criteria, declare context mappings on the `completion` field.

When a `completion` field declares contexts, you must index contexts with every suggestion and supply corresponding contexts in queries.

In the lab, the `scope` mapping is declared as a `category` context. Because the mapping specifies `path: "suggest_scope"`, Elasticsearch reads the context from `suggest_scope` when indexing documents.

Query allowing only `shop-42`'s scope:

```http
POST /catalog_suggest_lab/_search
{
  "_source": [
    "product_id",
    "canonical_key",
    "title",
    "category"
  ],
  "suggest": {
    "product_suggest": {
      "prefix": "tai nghe",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "scope": [
            "tenant:shop-42|locale:vi|active:1|visible:1|available:1"
          ]
        }
      }
    }
  }
}
```

Results consider only suggestions indexed with the matching context. Inactive `p4`, out-of-stock `p5`, and cross-tenant `p6` lack this scope and are excluded.

### 6.1. Why Use a Composite Scope?

A category context accepts one or more values. When querying with multiple category values inside the same context, values combine with **OR**: a suggestion matches if it carries at least one requested context value.

Passing separate values:

```json
{
  "scope": [
    "tenant:shop-42",
    "locale:vi",
    "active:1",
    "available:1"
  ]
}
```

cannot express `AND` semantics the way a standard `bool` filter does. Context values are treated as alternatives.

Therefore, when mandatory conditions must all hold simultaneously, construct a composite context value:

```text
tenant:shop-42|locale:vi|active:1|visible:1|available:1
```

The backend builds this value from authenticated identity and business rules. Only documents meeting all conditions are indexed with that composite value.

Standardize scope encoding in the application layer: enforce fixed field order, escape delimiters, or serialize deterministically. Do not concatenate strings naively if tenant or locale values could contain the delimiter character.

This approach has a trade-off: if too many dimensions change independently, the number of scope combinations grows rapidly. When conditions are dynamic or complex, Search API queries using `bool.filter` are much easier to manage.

### 6.2. Contexts Do Not Replace Access Control

- Never accept tenant IDs, scopes, or visibility permissions directly from untrusted browser input.
- The backend must derive tenant/role from the authenticated identity and construct context queries itself.
- Do not grant clients direct access to Elasticsearch where they could pick arbitrary contexts.
- For strong data isolation requirements, consider per-tenant indices/aliases or dedicated credentials.
- Whenever active/stock status changes, update both the document and its context field; stale contexts will keep returning outdated suggestions until updated and refreshed.

Completion context is a candidate filtering/boosting mechanism for the suggester, not a security boundary replacing application-layer authorization.

## 7. Boosting by Context and Combining with Weight

A category context can both filter and boost. For example, all eligible suggestions carry the base scope, while featured suggestions carry an extra scope value:

```json
{
  "suggest_scope": [
    "tenant:shop-42|locale:vi|active:1|visible:1|available:1",
    "tenant:shop-42|locale:vi|active:1|visible:1|available:1|featured:1"
  ]
}
```

A query can request the base scope and boost the featured scope:

```http
POST /catalog_suggest_lab/_search
{
  "suggest": {
    "product_suggest": {
      "prefix": "tai nghe",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "scope": [
            {
              "context": "tenant:shop-42|locale:vi|active:1|visible:1|available:1",
              "boost": 1
            },
            {
              "context": "tenant:shop-42|locale:vi|active:1|visible:1|available:1|featured:1",
              "boost": 2
            }
          ]
        }
      }
    }
  }
}
```

Both values in the query remain a disjunction. Every suggestion with the base scope qualifies; featured suggestions also match the second scope and receive an extra boost.

If a suggestion entry matches multiple contexts, Elasticsearch takes the **highest score** among matching contexts rather than summing all boosts. The context boost multiplies the suggestion `weight`. For example, weight 90 and boost 2 yield a score of 180 for that context.

Do not add a huge context boost solely to patch faulty popularity data. Keep both `weight` and `boost` on a calibrated scale and evaluate the resulting order.

### 7.1. Category Context for Content Types

Another use case is suggesting multiple entity types such as products, categories, and brands. You can use a `category` context `kind` to filter/boost by type:

This is a second context in a different mapping; `kind` must be declared under `suggest.contexts` and indexed with matching values before using this illustrative query.

```json
{
  "contexts": {
    "kind": [
      {"context": "product"},
      {"context": "brand", "boost": 1.5}
    ]
  }
}
```

Multiple values inside the same context combine via OR. If you need “tenant A AND active AND brand”, do not pass three separate context values; use a composite scope for mandatory conditions and reserve context boosts for well-designed ranking signals.

## 8. When True `bool` Filters Are Needed: `search_as_you_type`

Completion contexts support only `category` and `geo` contexts. They are not an arbitrary filter capable of directly evaluating `term`, `range`, `exists`, `nested`, or permission queries.

When filtering requires multiple dynamic business rules per request, use `search_as_you_type` and Query DSL.

In a `_search` request containing both `query` and `suggest`, the `bool` query selects documents in `hits`; completion options are evaluated solely from the suggester's `prefix` and `contexts`. Do not assume `bool.filter` automatically filters completion options.

The `title` field in the lab mapping already created subfields:

- `title`
- `title._2gram`
- `title._3gram`
- `title._index_prefix`

The standard query is `multi_match` with `type: bool_prefix`:

```http
GET /catalog_suggest_lab/_search
{
  "_source": [
    "product_id",
    "canonical_key",
    "title",
    "category",
    "popularity"
  ],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "tai nghe son",
            "type": "bool_prefix",
            "fields": [
              "title^3",
              "title._2gram^2",
              "title._3gram"
            ]
          }
        }
      ],
      "filter": [
        {"term": {"tenant_id": "shop-42"}},
        {"term": {"locale": "vi"}},
        {"term": {"active": true}},
        {"term": {"visible": true}},
        {"term": {"in_stock": true}}
      ],
      "should": [
        {
          "term": {
            "is_featured": {
              "value": true,
              "boost": 2
            }
          }
        },
        {
          "term": {
            "category": {
              "value": "headphones",
              "boost": 1.3
            }
          }
        }
      ],
      "minimum_should_match": 0
    }
  },
  "size": 10
}
```

Meaning:

- `must` requires text matching and contributes relevance score.
- `filter` enforces mandatory conditions without adding to score.
- `should` boosts featured/category matches when satisfied.
- `minimum_should_match: 0` keeps `should` clauses as optional score boosts.

When a `bool` query already has `must` or `filter`, `should` defaults to optional unless `minimum_should_match` is set. Writing `0` explicitly makes clear to readers that these are boosts rather than mandatory conditions.

`bool_prefix` can match query terms out of order, though shingle subfields rank documents with ordered terms higher. If strict phrase prefix order is needed, consider `match_phrase_prefix`, noting that phrase queries can be more expensive.

### 8.1. Incorporating Popularity with `function_score`

If `popularity` is a continuous numeric signal, you can use `function_score` with `field_value_factor`, evaluated only over filtered documents:

```http
GET /catalog_suggest_lab/_search
{
  "query": {
    "function_score": {
      "query": {
        "bool": {
          "must": [
            {
              "multi_match": {
                "query": "tai nghe son",
                "type": "bool_prefix",
                "fields": [
                  "title^3",
                  "title._2gram^2",
                  "title._3gram"
                ]
              }
            }
          ],
          "filter": [
            {"term": {"tenant_id": "shop-42"}},
            {"term": {"locale": "vi"}},
            {"term": {"active": true}},
            {"term": {"visible": true}},
            {"term": {"in_stock": true}}
          ]
        }
      },
      "functions": [
        {
          "field_value_factor": {
            "field": "popularity",
            "factor": 0.2,
            "modifier": "log1p",
            "missing": 0
          }
        },
        {
          "filter": {
            "term": {
              "is_featured": true
            }
          },
          "weight": 2
        }
      ],
      "score_mode": "sum",
      "boost_mode": "sum",
      "max_boost": 8
    }
  },
  "size": 10
}
```

- `field_value_factor` reads `popularity`, multiplies by `factor`, and applies `log1p`.
- The `weight` function applies only to documents matching the `is_featured` filter.
- `score_mode: sum` sums the function scores.
- `boost_mode: sum` adds the function score to the query score.
- `max_boost` caps the maximum contribution from functions.

`popularity` must be non-negative to suit `log1p`. Tune `factor`, `weight`, and `max_boost` on real data; never assume `popularity` sits on the same scale as BM25.

## 9. Removing Duplicate Suggestions with `skip_duplicates`

The completion suggester offers a `skip_duplicates` parameter, defaulting to `false`. Setting it to `true` filters out duplicate suggestions originating from different documents:

```http
POST /catalog_suggest_lab/_search
{
  "_source": [
    "product_id",
    "canonical_key",
    "title"
  ],
  "suggest": {
    "product_suggest": {
      "prefix": "tai nghe sony",
      "completion": {
        "field": "suggest",
        "size": 10,
        "skip_duplicates": true,
        "contexts": {
          "scope": [
            "tenant:shop-42|locale:vi|active:1|visible:1|available:1"
          ]
        }
      }
    }
  }
}
```

In the lab data, `p1` and `p3` both have input “Tai nghe Sony WH-1000XM5”. `skip_duplicates: true` prevents returning multiple options with identical text from those documents.

### 9.1. Cost of `skip_duplicates`

To collect top N non-duplicate suggestions, Elasticsearch may need to inspect more candidates. Elastic documentation notes that `skip_duplicates: true` can slow down queries.

Therefore:

- Enable it only when the UI genuinely requires unique suggestion text.
- Do not enable it by default on all queries if data has minimal duplication.
- Measure latency as `size` and the number of documents sharing inputs grow.
- Proactively normalize and consolidate data during ingestion to reduce duplicates at the source.

`skip_duplicates` deduplicates suggestion text in completion results. It cannot tell whether two differently worded names represent the same product—for example, “Sony WH-1000XM5” and “Tai nghe Sony WH-1000XM5” share `canonical_key` yet remain two distinct strings.

## 10. Using Canonical Keys and `collapse` for Query Results

With `search_as_you_type`, every document is a standard hit. If multiple documents represent the same suggestion, use `collapse` on a single-valued `keyword` field.

The mapping already defines `canonical_key` as `keyword`. Query:

```http
GET /catalog_suggest_lab/_search
{
  "_source": [
    "product_id",
    "canonical_key",
    "title",
    "category",
    "popularity"
  ],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "tai nghe sony",
            "type": "bool_prefix",
            "fields": [
              "title^3",
              "title._2gram^2",
              "title._3gram"
            ]
          }
        }
      ],
      "filter": [
        {"term": {"tenant_id": "shop-42"}},
        {"term": {"active": true}},
        {"term": {"visible": true}},
        {"term": {"in_stock": true}}
      ]
    }
  },
  "collapse": {
    "field": "canonical_key"
  },
  "sort": [
    {"_score": "desc"},
    {"popularity": "desc"}
  ],
  "size": 10
}
```

Elasticsearch picks the highest-ranked document for each `canonical_key`. Thus, two records sharing a key yield only one representative in the top hits.

Requirements for `collapse`:

- The field must be `keyword` or numeric.
- The field must have `doc_values`.
- The collapse field must be single-valued per document.
- `collapse` affects only top hits; aggregations and total hit counts do not turn into unique group counts.

Sorting by `_score` then `popularity` picks each group's representative in that sort order. If you prefer keeping the newest representative, sort by timestamp first, ensuring the ranking goal is clear.

### 10.1. Canonical Key vs. Display Text

| Display text | Canonical key |
|---|---|
| Tai nghe Sony WH-1000XM5 | `product:sku-1001` |
| Sony WH-1000XM5 | `product:sku-1001` |
| WH1000XM5 | `product:sku-1001` |
| Tai nghe Sony WH-1000XM4 | `product:sku-1004` |

If the goal is collapsing multiple phrasings of the same product, deduplicate by canonical key. If the goal is removing two suggestions with identical text, use `skip_duplicates` or a canonical text key.

Never strip Vietnamese diacritics blindly to build canonical keys. “ma” and “má” are distinct words. Use Unicode normalization, locale-aware whitespace/case normalization, and business-verified aliases. An entity's canonical ID is far more reliable than inferring identity solely from text strings.

## 11. Merging Completion and Full-Text Suggestions

An API can combine two sources:

1. Completion suggester returning popular navigational suggestions with weights/contexts.
2. `search_as_you_type` returning dynamic text matches with full `bool` filters.

The two sources have different response structures. The backend must normalize them into a shared DTO before returning to the frontend:

```json
{
  "items": [
    {
      "id": "product:sku-1001",
      "text": "Tai nghe Sony WH-1000XM5",
      "kind": "product",
      "source": "completion",
      "score": 184
    },
    {
      "id": "category:headphones",
      "text": "Tai nghe",
      "kind": "category",
      "source": "query",
      "score": 12.4
    }
  ]
}
```

Merging workflow:

1. Run completion with the prefix, business scope, and a small `size`.
2. Run `search_as_you_type` when mid-string matching or complex filters are needed.
3. Convert every result into the common DTO carrying `canonical_key`.
4. Merge by canonical key or entity ID.
5. If the same key appears from multiple sources, choose the representative via explicit priority rules.
6. When two sources use different score scales, never compare raw scores directly.
7. Apply a final normalized business ranking, then truncate to top N.

For instance, you can place exact-prefix completion results in the first few slots and backfill with full-text results. If blending scores across retrievers accurately is required, use proper score normalization/ranking methods instead of adding completion weights directly to BM25 scores.

## 12. Analyzers and Vietnamese Language Handling

Vietnamese suggestions require careful inspection of how analyzers handle diacritics, casing, punctuation, and whitespace.

`completion` fields default to the `simple` analyzer. It performs basic normalization, but does not automatically understand all Vietnamese linguistic rules or business aliases. `search_as_you_type` defaults to the index analyzer, usually `standard` unless configured otherwise.

Recommendations:

- Keep display text accurately accented.
- Decide explicitly whether unaccented queries are supported.
- If supporting unaccented aliases, index normalized alias inputs/fields rather than altering display text.
- Inspect tokens with `_analyze` for both accented and unaccented words.
- Test uppercase/lowercase, hyphens, model codes, and special characters.
- Apply identical normalization logic at index and query time to avoid mismatches.
- Never strip diacritics as a canonical key if it conflates words with different meanings.

Example analyzer check:

```http
POST /catalog_suggest_lab/_analyze
{
  "field": "title",
  "text": "Tai nghe Sony WH-1000XM5"
}
```

Output depends on the mapping's actual analyzer. Never infer tokens solely from how a string looks.

## 13. Performance and Operations

### 13.1. Completion Index Lives in Memory

The completion suggester uses a lookup-optimized structure stored in memory. This yields fast lookups while increasing heap requirements as inputs and contexts grow.

- Index only inputs genuinely useful for autocomplete.
- Cap the number of aliases/inputs per document.
- Set `max_input_length` according to business content.
- Monitor completion field size via index stats.
- Context mappings increase index size; a single `completion` field supports at most 10 context mappings, so avoid unnecessary context dimensions.
- Multi-shard completion queries require a fetch phase across shards; a single-shard index can be faster in some cases, though never force all data onto one shard if it risks heap exhaustion.

### 13.2. `search_as_you_type` Also Has Index Costs

`search_as_you_type` generates shingle and prefix subfields. Raising `max_shingle_size` improves multi-word sequence matching but enlarges the index. The default is usually sufficient for most use cases.

### 13.3. Debouncing and Client-Side Query Limits

Avoid firing a request on every keystroke when users type rapidly. On the frontend/backend:

- Debounce inputs over a short interval suited to UX.
- Skip querying when the input is too short unless required by the product.
- Cap the number of returned suggestions.
- Cancel prior in-flight requests when new input arrives.
- Render only responses belonging to the latest request.
- Short-term cache popular prefixes where data permits.
- Monitor p50/p95/p99 latency, request rate, heap, query rejections, and response sizes.

### 13.4. Refresh and Suggestion Updates

Completion suggestions are near real-time. After indexing/updating documents, new suggestions appear only after a refresh. Avoid `refresh=true` on individual production writes unless immediate visibility is mandatory; tune refresh intervals and batch indexing.

When active status, visibility, or stock changes, update both the document and its context field. If stale context values persist, outdated suggestions continue appearing until updated and refreshed.

## 14. Java and Spring Boot Integration

You can call the Search API via the Elasticsearch Java API Client or an existing HTTP client. The example below uses Spring `WebClient` and Jackson to send completion requests while keeping the Search API JSON structure intact.

The example uses Java text blocks (Java 15+); modern Spring Boot projects typically target Java 17 or newer.

### 14.1. Sending Completion Suggestions

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

ObjectMapper objectMapper = new ObjectMapper();

JsonNode requestBody = objectMapper.readTree("""
{
  "_source": ["product_id", "canonical_key", "title", "category"],
  "suggest": {
    "product_suggest": {
      "prefix": "tai nghe",
      "completion": {
        "field": "suggest",
        "size": 8,
        "skip_duplicates": true,
        "contexts": {
          "scope": [
            "tenant:shop-42|locale:vi|active:1|visible:1|available:1"
          ]
        }
      }
    }
  }
}
""");

WebClient elasticsearch = WebClient.builder()
    .baseUrl("http://localhost:9200")
    .build();

Mono<JsonNode> response = elasticsearch.post()
    .uri("/catalog_suggest_lab/_search")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(requestBody)
    .retrieve()
    .bodyToMono(JsonNode.class);
```

In production applications, the backend must resolve `shop-42` from the authenticated principal/session, never from browser request payloads. Also configure TLS, credentials, and timeouts appropriate for your deployment environment.

### 14.2. Reading Options and Merging by Canonical Key

The completion response sits under `suggest.product_suggest[0].options`. You can normalize and deduplicate by canonical key:

```java
import com.fasterxml.jackson.databind.JsonNode;
import java.util.LinkedHashMap;
import java.util.Map;

response.subscribe(responseNode -> {
    Map<String, JsonNode> unique = new LinkedHashMap<>();

    JsonNode options = responseNode
        .path("suggest")
        .path("product_suggest")
        .path(0)
        .path("options");

    for (JsonNode option : options) {
        JsonNode source = option.path("_source");
        String canonicalKey = source.path("canonical_key").asText();

        if (!canonicalKey.isBlank()) {
            unique.putIfAbsent(canonicalKey, option);
        }
    }
    // Convert unique.values() into DTOs to return to the caller.
});
```

`LinkedHashMap` preserves Elasticsearch's first-seen option order. If the same key arrives from multiple sources or records with differing scores, select the representative with a business comparator rather than always keeping the first item.

### 14.3. Using `search_as_you_type` with `bool` Filters

When business conditions require full `bool` semantics, the backend can send Query DSL:

```java
JsonNode filteredQuery = objectMapper.readTree("""
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "tai nghe son",
            "type": "bool_prefix",
            "fields": [
              "title^3",
              "title._2gram^2",
              "title._3gram"
            ]
          }
        }
      ],
      "filter": [
        {"term": {"tenant_id": "shop-42"}},
        {"term": {"active": true}},
        {"term": {"visible": true}},
        {"term": {"in_stock": true}}
      ]
    }
  },
  "collapse": {
    "field": "canonical_key"
  },
  "size": 10
}
""");
```

`filteredQuery` can be sent via the same `WebClient`. Response DTOs for query hits differ from completion options; map both to a unified business DTO in the service layer.

## 15. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| High-popularity suggestions always top irrelevant prefixes | Weight too high or unnormalized input | Clamp weights, check prefixes, and evaluate ranking |
| Completion returns inactive products | Business scope not indexed/updated properly | Build scope from valid states and update when status changes |
| Another tenant appears in suggestions | Backend used client-sent context or wrong index scope | Derive tenant from principal; verify scope and index permissions |
| `bool.filter` does not filter completion options | Completion suggester has its own candidate/context flow | Use contexts or a `search_as_you_type` query |
| Passing multiple context values gives overly broad results | Values within one category context combine via OR | Use composite contexts for AND conditions |
| Featured boost has no effect | Context missing from index or query uses wrong name/value | Check mapping, document contexts, and query |
| Duplicate suggestions with identical text | `skip_duplicates` defaults to `false` | Enable `skip_duplicates` or normalize input data |
| Same product appears under two names | Different texts share the same entity | Deduplicate by canonical key/entity ID at ingest or application |
| `skip_duplicates` increases latency | Elasticsearch inspects more candidates | Reduce `size`, minimize duplicate data, and benchmark |
| `collapse` throws mapping error | Field is not `keyword`/numeric, is multi-valued, or lacks `doc_values` | Use a single-valued `keyword`/numeric field with `doc_values` |
| `collapse` reports total hits larger than returned items | Total hits do not reflect unique group count | Do not use total hits as the count of canonical suggestions |
| `search_as_you_type` misses mid-phrase matches | Wrong query type or missing subfields | Use `multi_match` type `bool_prefix` across root and shingle fields |
| Unaccented aliases fail to match | Inconsistent analyzer/index aliases | Normalize at both index and query time; check `_analyze` |
| New suggestions do not appear yet | Index not refreshed | Check refresh interval and ingestion policy |
| Completion heap increases | Too many inputs, contexts, or documents | Monitor completion size, trim aliases/contexts, and partition data |

### 15.1. Ranking Verification Checklist

1. Verify indexed suggestion inputs and actual weights.
2. Verify business scope is built from the right tenant/locale/status.
3. Confirm the query passes the right context name and value.
4. Check whether context boosts match.
5. Compare completion `_score` against indexed weights.
6. For query-based suggestions, inspect `must`, `filter`, `should`, and `minimum_should_match`.
7. Use `_explain` on a specific document to inspect full-text scoring.
8. Verify canonical keys and deduplication rules.
9. Measure latency with `skip_duplicates` or `collapse` enabled.
10. Test across states: active, inactive, in-stock, out-of-stock, and multiple tenants.

## 16. Self-Check Questions

**Question 1.** What scenario suits the Completion suggester?  
*Answer:* Fast prefix suggestions for navigating to indexed choices.

**Question 2.** What does `weight` mean on a completion suggestion?  
*Answer:* A positive integer indexed alongside the input and used to rank suggestions.

**Question 3.** Which context types does the Context suggester support?  
*Answer:* `category` and `geo`.

**Question 4.** Can a category context both filter and boost?  
*Answer:* Yes. Query contexts can supply context values and corresponding boosts.

**Question 5.** How are multiple category values in the same context combined?  
*Answer:* By OR/disjunction; a suggestion matches if it has at least one matching context value.

**Question 6.** How do you enforce `tenant AND active AND in-stock` in completion contexts?  
*Answer:* Encode the combination as a composite category context value generated by the backend; if conditions are complex/dynamic, use `bool` filters in the Search API.

**Question 7.** How does context boost combine with weight?  
*Answer:* Boost multiplies the suggestion weight. If an entry matches multiple contexts, the final score takes the highest score among matching contexts.

**Question 8.** Is `skip_duplicates` enabled or disabled by default?  
*Answer:* Disabled (`false`).

**Question 9.** How can enabling `skip_duplicates` affect performance?  
*Answer:* It can slow down search because Elasticsearch must examine extra candidates to find top N unique items.

**Question 10.** Does `skip_duplicates` merge two differently worded aliases for the same product?  
*Answer:* Not guaranteed. Use a canonical key/entity ID to merge identical entities.

**Question 11.** What field types does `collapse` require?  
*Answer:* A single-valued `keyword` or numeric field with `doc_values`.

**Question 12.** Does `collapse` change total hits to the number of unique groups?  
*Answer:* No. Total hits still reflect the number of matching documents before collapsing.

**Question 13.** Which query type typically queries `search_as_you_type`?  
*Answer:* `multi_match` with `type: bool_prefix` on the root field and shingle subfields.

**Question 14.** Why does `bool.filter` not affect relevance scores?  
*Answer:* Filter context only decides whether a document is kept; scores come from scoring clauses.

**Question 15.** Why should tenant IDs never come directly from the client to construct scopes?  
*Answer:* Users can tamper with submitted values; the backend must derive the tenant from authenticated identity to prevent cross-tenant data leaks.

## 17. Official References

1. [Suggester examples — completion, contexts, and skip duplicates](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters).
2. [Search-as-you-type field type — subfields and bool_prefix](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-as-you-type).
3. [Boolean query — must, should, and filter](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query).
4. [Function score query — field_value_factor, score_mode, and boost_mode](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-function-score-query).
5. [Collapse search results — grouping results by field](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/collapse-search-results).
6. [Multi-match query — field boosting and bool_prefix](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query).
7. [Troubleshoot search relevance — inspecting boosting and explain](https://www.elastic.co/docs/troubleshoot/elasticsearch/troubleshooting-search-relevance).
8. [Spring Data Elasticsearch Reference](https://docs.spring.io/spring-data/elasticsearch/reference/).

Cross-check documentation for your exact Elasticsearch and Spring Data Elasticsearch versions, especially regarding completion contexts, analyzers, and Java API Client builders.

## 18. Cleaning Up Lab Data

Run the delete command only after finishing hands-on practice on your isolated lab index and confirming the data is no longer needed:

```http
DELETE /catalog_suggest_lab
```

This command deletes the index and all documents inside it. Never run it on production or shared indices.
