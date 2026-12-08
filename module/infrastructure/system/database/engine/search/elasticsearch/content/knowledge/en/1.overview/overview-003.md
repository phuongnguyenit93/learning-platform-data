# Full-Text Search, Exact Matching, and Data Analytics in Elasticsearch

Elasticsearch is a document-oriented search and analytics engine. Once data is indexed, an application can find documents close to user intent, filter by exact conditions, and aggregate metrics from the matching set of documents. These three needs are related, yet they rely on different data organizations and query constructs.

This lesson belongs to the **Overview** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, mapping, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard management, query optimization, security, backup, and Java/Spring Data Elasticsearch integration. This lesson focuses on the fundamentals to distinguish **full-text search**, **exact matching**, and **data analytics** before diving into advanced techniques.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why `text` and `keyword` fields lead to different search behaviors.
2. Choose among `match`, `multi_match`, `match_phrase`, `term`, `terms`, `range`, and `bool.filter` for practical requirements.
3. Understand the roles of *analyzers*, the *inverted index*, and the relevance score `_score` in full-text search.
4. Use *aggregations* to count by groups, compute metrics, and analyze over time.
5. Recognize common mistakes when combining search, filtering, sorting, and data analytics.

## 2. Three Ways to Ask Questions Over the Same Data

Suppose you are building search functionality for an e-commerce site. A product document has a name, description, SKU, category, price, and creation date.

| Need | Example Question | Primary Mechanism |
|---|---|---|
| Full-text search | “Which products are related to taking photos with a phone?” | Analyze text into tokens; search and rank using `match` or `multi_match` |
| Exact matching | “Which product has SKU `SM-S24-256`?” | Compare indexed identifier values using `term` on a `keyword` field |
| Attribute filtering | “Which phones are priced between 10 and 20 million?” | Combine `term` with `range` in a `filter` context |
| Data analytics | “How many products are in each category, and what is the average price?” | Use `terms` and metric aggregations like `avg` |

**Core point:** full-text search typically answers “which documents are *most relevant*?”, exact matching answers “which values *satisfy the condition*?”, and aggregations answer “what can be *summarized* from the documents?” A complete search request often combines all three.

## 3. How Does Elasticsearch Index Data?

An *index* contains JSON documents; a *mapping* defines data types and how Elasticsearch indexes each field.

For a `text` field, the simplified flow is:

```text
Document JSON
    |
    v
text field -- analyzer --> normalized tokens
    |                           |
    |                           v
    |                    Inverted index
    |                    token -> documents containing token
    v
keyword / numeric / date field
    |
    +--> Search & value filtering structures
    |
    +--> Doc values (common for keyword, numeric, date)
         used for sorting and aggregations
```

The **inverted index** lets Elasticsearch quickly look up documents containing a token rather than scanning every description sequentially. For instance, a token such as `galaxy` points to the documents containing that word. Meanwhile, `doc_values` is an on-disk, column-oriented storage structure commonly used to sort and aggregate compatible fields.

An *analyzer* usually consists of splitting text (*tokenizer*) and transforming tokens (*token filters*), such as lowercasing. Elasticsearch typically analyzes both the data at index time and the full-text query string at search time. Therefore, full-text search results are not equivalent to character-by-character string comparison.

### 3.1. Choosing Field Types by Intended Use

| Mapping Type | Use When | Common Queries or Operations |
|---|---|---|
| `text` | Names, content, descriptions searched by words/phrases | `match`, `match_phrase`, `multi_match` |
| `keyword` | SKUs, status codes, category slugs, normalized labels | `term`, `terms`, `terms aggregation`, sort |
| `long`, `integer`, `double`, `scaled_float` | Prices, quantities, quantitative scores | `range`, `sum`, `avg`, `min`, `max` |
| `date` | Creation, update, or event timestamps | `range`, `date_histogram` |

A single field can be indexed in multiple ways via *multi-fields*: `name` as `text` for word-based search, and `name.raw` as `keyword` for whole-value matching or sorting. Using `keyword` for full-text search generally fails to support word tokenization; conversely, trying to use a `text` field for aggregations or whole-string matching easily produces wrong results or high resource overhead.

## 4. Building a Practice Dataset

The examples below use REST API syntax that can be run in Elasticsearch Dev Tools / Kibana Console. They create a test index named `products_demo` with sample data.

### 4.1. Declaring the Mapping

```http
PUT products_demo
{
  "settings": {
    "analysis": {
      "normalizer": {
        "sku_lowercase": {
          "type": "custom",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "description": { "type": "text" },
      "sku": {
        "type": "keyword",
        "normalizer": "sku_lowercase"
      },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "created_at": { "type": "date" }
    }
  }
}
```

Explanation of mapping decisions:

- `name` and `description` serve content queries; `name.raw` keeps an additional `keyword` value, useful when filtering or sorting by the full name.
- `sku` uses a *normalizer* to lowercase characters during comparison. This handles different casing of the same code; the original value in `_source` is still stored as sent.
- `category` is a stable slug, suitable for filtering and grouping.
- `price_vnd` uses an integer representing VND units, avoiding representation errors when amounts do not need decimal fractions.
- `created_at` is of type `date`, suited for range filtering and monthly grouping.

The `ignore_above: 256` limit means `name.raw` values exceeding that length will not be indexed into that sub-field; `name` can still be indexed as `text`.

### 4.2. Adding Three Documents

```http
PUT products_demo/_doc/1
{
  "name": "Điện thoại Samsung Galaxy S24",
  "description": "Điện thoại chụp ảnh đẹp, màn hình AMOLED",
  "sku": "SM-S24-256",
  "category": "dien-thoai",
  "price_vnd": 18990000,
  "created_at": "2026-01-10T08:00:00Z"
}

PUT products_demo/_doc/2
{
  "name": "Ốp lưng Samsung Galaxy S24",
  "description": "Ốp lưng chống sốc cho Galaxy S24",
  "sku": "CASE-S24-BLK",
  "category": "phu-kien",
  "price_vnd": 250000,
  "created_at": "2026-01-20T08:00:00Z"
}

PUT products_demo/_doc/3
{
  "name": "Điện thoại Xiaomi 14",
  "description": "Điện thoại chụp ảnh sắc nét, màn hình OLED",
  "sku": "XM-14-256",
  "category": "dien-thoai",
  "price_vnd": 14990000,
  "created_at": "2026-02-01T08:00:00Z"
}

POST products_demo/_refresh
```

The final `_refresh` command makes the new documents immediately searchable for the exercise. In production applications, Elasticsearch operates in *near real-time*: a newly written document may have to wait for a refresh before appearing in search results; you should not force a refresh after every write because it increases overhead.

## 5. Full-Text Search: From Intent to Relevance

### 5.1. `match`: Searching Analyzed Content

```http
GET products_demo/_search
{
  "query": {
    "match": {
      "description": {
        "query": "chụp ảnh",
        "operator": "and"
      }
    }
  }
}
```

This query finds descriptions matching both tokens of the phrase “chụp ảnh” after analyzer processing. In the test dataset, products 1 and 3 match, while the phone case has no corresponding content.

When `operator` is `or` (the default for `match`), matching just one of the tokens can be considered. When it is `and`, all analyzed tokens must match; this is still a token-based condition and **does not mean the source string must be identical to the query string**.

### 5.2. `multi_match`: Searching Across Multiple Fields

```http
GET products_demo/_search
{
  "query": {
    "multi_match": {
      "query": "galaxy s24",
      "fields": ["name^3", "description"],
      "type": "best_fields"
    }
  }
}
```

The `^3` operator boosts the weight of `name` relative to `description` during scoring; `best_fields` prioritizes the score from the best-matching field according to this query type's scoring behavior. This fits general search screens where product names are usually more valuable than descriptions.

### 5.3. `match_phrase`: Searching Phrases by Token Position

```http
GET products_demo/_search
{
  "query": {
    "match_phrase": {
      "name": "galaxy s24"
    }
  }
}
```

This query searches for a sequence of tokens in the exact order and relative position after analysis; in the example, both Samsung products contain the phrase “Galaxy S24”. `slop` can be used to allow gaps or positional shifts, though by default it is stricter than `match`.

**Important distinction:** `match_phrase` matches a *sequence of tokens*, not an exact character-by-character comparison of the entire name. To compare the whole name value, you need `name.raw` or an appropriate `keyword` field.

### 5.4. How Analyzers Impact Vietnamese Search Capability

You can inspect tokens with the API:

```http
GET products_demo/_analyze
{
  "field": "name",
  "text": "Điện thoại Samsung Galaxy S24"
}
```

The response includes tokens along with position and character offset info; exact tokens depend on the analyzer configured for `name`. In the sample mapping, no custom analyzer was declared, so the `text` field uses Elasticsearch's default analyzer.

For Vietnamese, splitting tokens by whitespace does not always reflect compound word boundaries such as “điện thoại” or “công nghệ thông tin”. If the system needs deeper linguistic analysis, inspect `_analyze` output and evaluate an appropriate segmentation, normalization, synonym pipeline, or Vietnamese tokenizer. Do not assume that stripping diacritics or lowercasing is equivalent to understanding semantics; for example, “ma”, “má”, and “mã” carry different meanings.

## 6. Exact Matching and Structured Filtering

### 6.1. `term` on `keyword`

```http
GET products_demo/_search
{
  "query": {
    "term": {
      "sku": "sm-s24-256"
    }
  }
}
```

Because `sku` has a lowercase normalizer, this query matches document 1 even though the code was stored in uppercase in `_source`. `term` is a term-level query: the input string is not tokenized into multiple words like `match`; the `keyword` field's normalization rules still apply where configured.

Filtering by category:

```http
GET products_demo/_search
{
  "query": {
    "term": {
      "category": "dien-thoai"
    }
  }
}
```

The query returns products 1 and 3. To accept any one of multiple identifier values, use `terms`:

```http
GET products_demo/_search
{
  "query": {
    "terms": {
      "category": ["dien-thoai", "phu-kien"]
    }
  }
}
```

Do not use `term` on `description` to search for the entire sentence “Điện thoại chụp ảnh đẹp” because `description` is analyzed into tokens; the whole sentence may not exist as a single term. Similarly, `term` on `name.raw` evaluates the full name value, respecting case and diacritics according to the current configuration.

### 6.2. `range` on Numbers and Dates

```http
GET products_demo/_search
{
  "query": {
    "range": {
      "price_vnd": {
        "gte": 10000000,
        "lte": 20000000
      }
    }
  }
}
```

`gte` means greater than or equal to, and `lte` means less than or equal to. The test data returns products 1 and 3. For `date` fields, `range` follows the same principle but compares timestamps.

### 6.3. `bool`: Combining Relevance with Required Conditions

A typical scenario: a user searches for “chụp ảnh”, selects only the phone category, and filters for prices between 10 and 20 million.

```http
GET products_demo/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "description": "chụp ảnh"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "dien-thoai"
          }
        },
        {
          "range": {
            "price_vnd": {
              "gte": 10000000,
              "lte": 20000000
            }
          }
        }
      ]
    }
  }
}
```

- `must` requires sub-queries to match and typically contributes to `_score` if the sub-query is scored.
- `filter` requires true/false conditions and **does not directly contribute to `_score`**. This is the right place for categories, price ranges, statuses, and access conditions; Elasticsearch can also cache certain filters.
- `should` expresses conditions that should match to boost the score, or act as a minimum threshold when `minimum_should_match` is configured; do not assume every `should` clause is mandatory by default.
- `must_not` excludes documents matching the condition.

Placing the same condition in `must` versus `filter` can alter scoring and execution. For hard constraints like “only active products”, prefer `filter` when relevance scoring is not needed for that condition.

## 7. Relevance Scoring: Why Does One Result Appear Before Another?

When running a full-text query in a scoring context, Elasticsearch uses a relevance model, usually **BM25** for `text` fields. Results contain `_score`; this score is used to compare fitness *within the context of a single query*, not as an exact percentage.

Factors that commonly influence the score include:

- **Term frequency** within the field.
- **Inverse document frequency** across the document set: rarer terms generally provide stronger distinguishing signals.
- **Field length** and length normalization.
- **Boosts** configured by the application, such as prioritizing `name^3`.
- **Query types and combination structure** inside `bool`.

For example, searching “Galaxy S24” can prioritize a document containing the phrase in its name over one mentioning it briefly in the description, especially when the name is boosted. However, **do not guess fixed rankings or `_score` values** because they also depend on analyzers, the dataset, document counts, mappings, and execution details.

If the requirement is “ascending price” rather than “most relevant”, the application can sort by a numeric field:

```http
GET products_demo/_search
{
  "query": {
    "term": {
      "category": "dien-thoai"
    }
  },
  "sort": [
    { "price_vnd": "asc" }
  ]
}
```

When only filters and price sorting are used, relevance score is no longer an important ranking signal. When combining both, you can sort by `_score` first and use price or a stable identifier as a secondary tie-breaker.

## 8. Aggregations: Analytics Directly from the Document Set

Search returns matching documents (*hits*); **aggregations** return groups (*buckets*) and statistics (*metrics*) computed from the documents satisfying the query. Elasticsearch allows nesting metric aggregations inside bucket aggregations.

### 8.1. Counting by Category and Computing Average Price

```http
GET products_demo/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price_vnd"
          }
        },
        "highest_price": {
          "max": {
            "field": "price_vnd"
          }
        }
      }
    }
  }
}
```

With the three sample documents, the conceptual result is:

| `category` Bucket | `doc_count` | `average_price.value` | `highest_price.value` |
|---|---:|---:|---:|
| `dien-thoai` | 2 | 16.990.000 | 18.990.000 |
| `phu-kien` | 1 | 250.000 | 250.000 |

`size: 0` at the query level means no hit list needs to be included in the response; it **does not disable aggregations**. Conversely, `size: 10` inside `terms` limits how many buckets are returned. When data has many categories, `terms` does not necessarily return every unique value by default; keep bucket limits and distributed behavior in mind when interpreting `doc_count`.

Common metrics:

| Aggregation | Meaning | Example Use |
|---|---|---|
| `sum` | Sum | Total indexed value |
| `avg` | Average | Average price by category |
| `min` / `max` | Minimum / maximum value | Price range |
| `stats` | Set of count, min, max, avg, sum | Summary statistics table |
| `cardinality` | Estimate of distinct value count | Unique SKUs or customers; result may be approximate |

Note: `avg` on `price_vnd` reflects the **average price of existing documents**, and does not automatically imply revenue, units sold, or transaction value. Business meaning depends on the input data model.

### 8.2. Time-Based Analysis

```http
GET products_demo/_search
{
  "size": 0,
  "aggs": {
    "products_by_month": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "month"
      }
    }
  }
}
```

With the sample data, January 2026 has 2 documents and February 2026 has 1 document. `date_histogram` fits charting by day, week, month, or year. Consider time zones and period boundaries when aggregating real data; timestamps in the example are recorded in UTC (denoted by `Z`).

### 8.3. Combining Query with Aggregations

```http
GET products_demo/_search
{
  "size": 0,
  "query": {
    "range": {
      "price_vnd": {
        "gte": 10000000
      }
    }
  },
  "aggs": {
    "categories": {
      "terms": {
        "field": "category",
        "size": 10
      }
    },
    "average_price": {
      "avg": {
        "field": "price_vnd"
      }
    }
  }
}
```

Because `query` filters documents priced at 10 million or more, both aggregations compute only over products 1 and 3. Only the `dien-thoai` bucket remains with 2 documents; the average price is 16,990,000 VND. This illustrates an important rule: **aggregations normally operate on the document set selected by the query**, unless a mechanism such as `global` aggregation is used to change scope.

### 8.4. Facets: Displaying Filters in the Search UI

On a results page, an application often wants to display “Phones (1), Accessories (1)” for products matching the keyword “Samsung”, while the hit list only shows the category the user selected. `post_filter` supports this case:

```http
GET products_demo/_search
{
  "query": {
    "match": {
      "name": "samsung"
    }
  },
  "aggs": {
    "available_categories": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  },
  "post_filter": {
    "term": {
      "category": "dien-thoai"
    }
  }
}
```

Here, `query` defines the scope for the aggregations, while `post_filter` further filters **hits** after aggregations are computed. Thus, the buckets still reflect both categories matching “Samsung”, while hits only contain Samsung phones. Facet scoping should be designed intentionally so users do not misinterpret the counts.

## 9. Scenario-Based Query Design

| User Requirement | Appropriate Implementation | What to Avoid |
|---|---|---|
| “Find products describing photo capabilities” | `match` on `description` | `term` with the full sentence on `text` |
| “Find Galaxy S24 in name or description” | `multi_match`, boost name if needed | Requiring all fields to match |
| “Find the exact phrase Galaxy S24” | `match_phrase` on `name` | Treating this as byte-to-byte matching |
| “Get exact SKU SM-S24-256” | `term` on `sku` of type `keyword` | `match` on an identifier code |
| “Only phones from 10 to 20 million” | `bool.filter` + `term` + `range` | Using score to express price conditions |
| “Count products per category” | `terms aggregation` on `category` | Aggregating directly on `text` |
| “View document count trends by month” | `date_histogram` on `created_at` | Grouping directly on unstandardized date strings |
| “Category filter does not hide other facets” | Combine `query`, `aggs`, and `post_filter` purposefully | Applying a global filter without considering facet scope |

A good design principle is to identify three layers of requirements up front: **conditions that must be true**, **signals that should increase relevance**, and **metrics to aggregate**. Then map them respectively to filters, scoring queries, and aggregations.

## 10. Common Mistakes and How to Handle Them

**1. Using `term` to search for a sentence on a `text` field.** Because text is split into tokens by an analyzer, the whole sentence usually does not exist as a single term. Use `match`/`match_phrase`, or add a `keyword` sub-field if whole-string matching is truly needed.

**2. Using `match` to check exact identifiers.** Identifier fields need to be stable and generally should not be tokenized. Use `keyword` combined with `term`, explicitly defining casing rules via a normalizer if needed.

**3. Aggregating/sorting directly on `text`.** `text` fields normally do not have `doc_values`; enabling `fielddata` can consume large amounts of memory. Use a `keyword` field or a multi-field like `name.raw`.

**4. Assuming every matching result means the same thing.** Full-text search returns degrees of relevance; `_score` depends on content and query. If you want a true/false check, use an appropriate filter condition.

**5. Misreading aggregated metrics.** An aggregation on a filtered subset answers a different question than an aggregation over the entire index. Always clarify document scope, metric units, time windows, and the fact that `cardinality` can be approximate.

**6. Assuming writes are immediately searchable.** Elasticsearch is near real-time; you must understand refresh cycles. In exercises you can call `_refresh`, while in production choose an appropriate refresh policy.

**7. Ignoring dataset size and characteristics.** `terms` has a `size` and bucket limits; with very large group counts requiring full traversal, consider `composite aggregation`. For deep pagination, learn `search_after` and *point in time (PIT)* instead of raising `from`/`size` too high. Avoid overly broad wildcard/regexp queries without measurement.

**8. Treating hit counts as exact totals without checking.** The `hits.total` response includes both `value` and `relation`; when `relation` is `gte`, the number is a lower bound. If an exact count is intentionally needed, consider `track_total_hits: true` and its associated cost.

**9. Expecting the default analyzer to handle all Vietnamese specifics.** Test with real compound words, diacritics, proper nouns, and typos; evaluate with a test query set before deciding on a custom analyzer, synonyms, or another search approach.

## 11. Practice Exercises

1. **Change the operator:** run `match` on `description` with `operator: "or"` and then switch to `"and"`. Compare the result sets after changing keywords; explain the difference based on tokens.
2. **Test exact matching:** search `sku` using uppercase and lowercase, then compare with a `term` query on `name.raw` with differing letter cases. Explain the role of `normalizer`.
3. **Combine filtering and scoring:** search for the keyword “galaxy” in the name, filter `category = "dien-thoai"`, and then remove the filter. Observe the hit counts and `_score`.
4. **Change aggregation scope:** compute the average `price_vnd` across the entire index and then only for the `dien-thoai` category. Explain why the two numbers differ.
5. **Build facets:** search for “samsung”, display buckets by category, select the phone category via `post_filter`, and verify why the accessories bucket still appears.

### Self-Check Questions

- Why does `text` support word-based search yet is not the default choice for aggregating by full values?
- When is `match_phrase` still not considered “exact matching”?
- Why should a category condition be placed in `bool.filter` when the goal is only to restrict results?
- If `query` only selects products costing more than 10 million, which documents will an aggregation on `category` see?
- What is the difference between `_score` and `doc_count`?

## 12. Connecting to Upcoming Topics

From these three foundational capabilities, you can move on to choosing analyzers and multi-fields in **mappings**, optimizing **Query DSL** expressions, explaining and tuning **BM25/relevance**, designing dashboards with **aggregations**, extending into **vector search** for semantic queries, and checking latency when distributing data across **shards**. Java or Spring Data Elasticsearch applications ultimately still have to decide the same questions: how each field is indexed, which query searches, which condition filters, and which metrics are aggregated.

Practical takeaway to remember: **choose mappings according to each field's purpose; use full-text queries to assess relevance, term/range filters to enforce conditions, and aggregations to answer statistical questions over a well-defined dataset.**
