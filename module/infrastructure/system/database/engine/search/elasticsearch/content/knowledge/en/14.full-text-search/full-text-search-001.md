# Match query, operator, and minimum_should_match in Elasticsearch

## 1. Objectives and Context

This lesson belongs to the **Full-Text Search** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. Elasticsearch indexes documents, analyzes text using analyzers, searches via Query DSL, and ranks results by relevance scoring. In Java/Spring Boot applications, three components typically determine the behavior of a full-text query: the **`match` query**, **`operator`**, and **`minimum_should_match`**.

When a user enters "tai nghe bluetooth chống ồn", the system can return documents containing only one of the words, require all words, or require a certain proportion of words to appear. These choices directly affect recall, precision, hit count, and result ordering.

After this lesson, you will be able to:

1. Explain how the `match` query analyzes the query string using the field's search analyzer.
2. Distinguish between `operator: or` and `operator: and`.
3. Configure `minimum_should_match` using integers, percentages, negative numbers, and conditional expressions.
4. Distinguish `minimum_should_match` in a `match` query from the same parameter in a `bool` query.
5. Understand the interaction between `must`, `filter`, `should`, scoring, and mandatory match conditions.
6. Handle stopwords, queries that produce zero tokens, fuzzy matching, and mistyped data.
7. Inspect analyzers, explain queries, and evaluate Vietnamese search quality.
8. Integrate Query DSL into the Elasticsearch Java API Client or Spring Data Elasticsearch.

> **Principle:** `operator` determines how analyzed terms are combined; `minimum_should_match` sets the minimum threshold for optional clauses. The two parameters are related but not synonymous, and must be tested together with the actual analyzer.

## 2. How Does the `match` Query Work?

`match` is a full-text query. Elasticsearch analyzes the `query` value using the analyzer applied to the field, then constructs a query from the resulting tokens. It is suitable for `text` fields such as names, descriptions, article bodies, or titles.

Simple example:

```http
GET /catalog-search/_search
{
  "query": {
    "match": {
      "description": "tai nghe bluetooth"
    }
  }
}
```

By default, Elasticsearch does not compare the entire string `"tai nghe bluetooth"` as a single value. If the analyzer produces the tokens `tai`, `nghe`, and `bluetooth`, the query will be constructed based on those terms.

### 2.1. Processing Flow

```mermaid
flowchart TD
    A["User enters: tai nghe bluetooth"] --> B["Match query"]
    B --> C["Field's search analyzer"]
    C --> D["Tokens: tai / nghe / bluetooth"]
    D --> E["Combine according to operator"]
    E --> F["Apply minimum_should_match"]
    F --> G["Search in inverted index"]
    G --> H["Calculate score and rank"]
    H --> I["Search hits"]
```

Steps to understand:

1. **Select field:** for example, `description`.
2. **Analyze query:** uses `search_analyzer` if declared on the field; otherwise, it typically defaults to the field's analyzer.
3. **Create query from tokens:** `operator` determines OR or AND logic between terms.
4. **Apply threshold:** `minimum_should_match` can require a minimum number of clauses to match.
5. **Search and score:** documents meeting the conditions are scored according to similarity and related factors.

Results also depend on mappings, tokenizers, token filters, synonyms, stopwords, indexed data, shard statistics, and other Query DSL conditions.

### 2.2. How `match` Differs from `term`

| Query | Analyzes query string? | Suitable Use Cases |
|---|---|---|
| `match` | Yes, using the field's analyzer or an analyzer override | Full-text search on `text` fields |
| `match_phrase` | Yes, while also considering token positions | Phrase search or proximity search |
| `term` | Does not analyze query text with a full-text analyzer | Exact matching on indexed terms, typically used with `keyword`, statuses, codes |
| `terms` | Does not analyze values into full-text tokens | Exact matching against one of multiple values |
| `range` | Not full-text analysis | Filtering numbers, dates, or ordered values |

Common misuse example:

```http
GET /catalog-search/_search
{
  "query": {
    "term": {
      "description": "tai nghe bluetooth"
    }
  }
}
```

If `description` is `text`, the string above is not analyzed as a full-text sentence. Normally, `match` should be used. If an exact match on the whole string is needed, design an additional `keyword` subfield and use `term` on that field.

## 3. Preparing the Lab Index

We build a product index with name, description, brand, category, price, and stock availability status. The example uses a basic analyzer to focus on query logic; this is not a specialized Vietnamese analyzer.

### 3.1. Creating the Mapping

```http
PUT /catalog-search-lab
{
  "settings": {
    "number_of_shards": 1,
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
        "search_analyzer": "catalog_text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "catalog_text",
        "search_analyzer": "catalog_text"
      },
      "brand": { "type": "keyword" },
      "category": { "type": "keyword" },
      "price_minor": { "type": "long" },
      "available": { "type": "boolean" }
    }
  }
}
```

`number_of_replicas: 0` is only for convenience when running the lab on a single data node. Production needs replicas chosen based on availability and capacity requirements. Price uses `price_minor` as an integer in the smallest currency unit agreed upon in the data contract.

### 3.2. Indexing Sample Data

```http
PUT /catalog-search-lab/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth chống ồn",
  "description": "Tai nghe không dây có chống ồn chủ động và pin lâu",
  "brand": "Acme",
  "category": "audio",
  "price_minor": 1590000,
  "available": true
}
```

```http
PUT /catalog-search-lab/_doc/P002?refresh=wait_for
{
  "product_id": "P002",
  "name": "Tai nghe có dây",
  "description": "Tai nghe chụp tai dùng jack âm thanh",
  "brand": "SoundPro",
  "category": "audio",
  "price_minor": 490000,
  "available": true
}
```

```http
PUT /catalog-search-lab/_doc/P003?refresh=wait_for
{
  "product_id": "P003",
  "name": "Loa Bluetooth mini",
  "description": "Loa di động kết nối Bluetooth và pin sạc",
  "brand": "Acme",
  "category": "speaker",
  "price_minor": 790000,
  "available": true
}
```

```http
PUT /catalog-search-lab/_doc/P004?refresh=wait_for
{
  "product_id": "P004",
  "name": "Tai nghe Bluetooth thể thao",
  "description": "Tai nghe chống nước dành cho chạy bộ",
  "brand": "RunSound",
  "category": "audio",
  "price_minor": 1190000,
  "available": false
}
```

The dataset is sufficient to illustrate OR queries, AND queries, term count thresholds, filters, and scoring. It is too small to evaluate production performance or relevance.

### 3.3. Checking the Analyzer Before Writing Queries

```http
POST /catalog-search-lab/_analyze
{
  "field": "description",
  "text": "Tai nghe Bluetooth chống ồn"
}
```

Observe `tokens`, `position`, and `start_offset`/`end_offset`. The following examples assume the analyzer produces terms corresponding to the words in the sentence. If a Vietnamese analyzer, synonyms, or stopwords alter the tokens, recalculate the clause count and adjust `minimum_should_match`.

## 4. `operator`: OR and AND

`operator` determines how the tokens generated from the query string are combined.

- `or` is the default: a document can match if it contains at least one term (unless `minimum_should_match` or other logic applies).
- `and`: the document must match all analyzed terms as required clauses, according to the query structure produced by the analyzer.

### 4.1. `operator: or`

```http
GET /catalog-search-lab/_search
{
  "query": {
    "match": {
      "description": {
        "query": "tai nghe bluetooth",
        "operator": "or"
      }
    }
  }
}
```

With the three terms `tai`, `nghe`, and `bluetooth`, a document can be returned if it matches one or more terms. P001 has all three; P002 has `tai` and `nghe`; P003 has `bluetooth`; matching documents will be ranked by score.

OR typically increases **recall**: it is easy to find many partially relevant documents. In return, results can be broad and include documents that only match a single common word.

### 4.2. `operator: and`

```http
GET /catalog-search-lab/_search
{
  "query": {
    "match": {
      "description": {
        "query": "tai nghe bluetooth",
        "operator": "and"
      }
    }
  }
}
```

With independent terms like in this example, a document must match `tai`, `nghe`, and `bluetooth`. P001 matches; P002 lacks Bluetooth and P003 lacks tai/nghe, so they do not satisfy the condition.

AND typically increases **precision** and reduces hit count, but can hurt recall when users omit words, documents use different phrasing, or the analyzer generates more tokens than expected.

### 4.3. Quick Comparison

| Characteristic | `or` | `and` |
|---|---|---|
| Match condition | At least one clause (default) | All clauses required |
| Recall | Generally higher | Generally lower |
| Precision | Can be lower | Generally higher if terms are meaningful |
| Short queries | Can return many results | Easily too strict when missing a word |
| When to use | Free-form search, content discovery | Strict keyword filtering, intentional queries |
| Tuning | Combine with `minimum_should_match` | Usually does not need an extra percentage threshold |

**Note:** AND does not mean words must be adjacent or in exact order. If you need positional phrases, use `match_phrase` or a query suited for proximity requirements.

### 4.4. `operator` Does Not Understand User-Typed Boolean Syntax

The query:

```json
{
  "query": {
    "match": {
      "description": "tai AND nghe OR bluetooth"
    }
  }
}
```

does not mean `match` will interpret the string as a Boolean expression like the `query_string` parser. The words `AND` and `OR` may be processed by the analyzer as text tokens. If explicit logical structure is required, build a `bool` query or use `query_string` when its syntax and risks are acceptable.

## 5. `minimum_should_match`: Setting the Minimum Matching Term Threshold

`minimum_should_match` allows requiring a minimum count or percentage of optional clauses to match. It is particularly useful when using `operator: or`: you do not want a single generic word to return a document, yet you also do not want to require every single term like AND.

Example:

```http
GET /catalog-search-lab/_search
{
  "query": {
    "match": {
      "description": {
        "query": "tai nghe bluetooth chống ồn",
        "operator": "or",
        "minimum_should_match": 3
      }
    }
  }
}
```

Assuming the analyzer generates four corresponding terms, the query requires at least three clauses to match. A document containing only `bluetooth` fails the threshold, even though the operator is OR.

`minimum_should_match` is **not a relevance score percentage**, nor does it mean "75% text similarity". It is a threshold on the number of clauses that must match.

### 5.1. Positive Integer

A value of `"3"` requires at least three clauses to match.

```json
{
  "match": {
    "description": {
      "query": "tai nghe bluetooth chống ồn",
      "operator": "or",
      "minimum_should_match": 3
    }
  }
}
```

Use an integer when the desired number of terms is relatively stable. If a query has fewer terms than the threshold, the condition can become overly strict and return zero results.

### 5.2. Negative Integer

A value of `"-2"` means up to two clauses can be missing compared to the total number of clauses, i.e., requiring all minus two.

Example with 5 clauses:

```text
Total clauses:                   5
minimum_should_match:           -2
Allowed missing clauses:         2
Minimum clauses required:        3
```

The negative form is useful when the number of terms varies and you want to allow a fixed number of missing terms.

### 5.3. Positive Percentage

A value of `"75%"` requires 75% of clauses to match. With 4 clauses, 75% corresponds to 3 clauses. With 5 clauses, positive percentage calculation rounds down for the number of required clauses, so 75% of 5 is 3.

```http
GET /catalog-search-lab/_search
{
  "query": {
    "match": {
      "description": {
        "query": "tai nghe bluetooth chống ồn",
        "operator": "or",
        "minimum_should_match": "75%"
      }
    }
  }
}
```

Percentages help scale the threshold with query length, but it must be evaluated against the post-analyzer token count rather than the visible word count in the raw string.

### 5.4. Negative Percentage

A value of `"-25%"` allows 25% of clauses to be missing. With 5 clauses, one clause can be missing (25% of 5 rounded down to 1), thus requiring 4 clauses.

Example configuration on a query:

```http
GET /catalog-search-lab/_search
{
  "query": {
    "match": {
      "description": {
        "query": "tai nghe bluetooth chống ồn pin lâu",
        "operator": "or",
        "minimum_should_match": "-25%"
      }
    }
  }
}
```

The difference between `"75%"` and `"-25%"` is easy to see with 5 clauses:

| Configuration | Clauses Required to Match | Allowed Missing Clauses |
|---|---:|---:|
| `"75%"` | 3 | 2 |
| `"-25%"` | 4 | 1 |

With 4 clauses, both expressions require 3 clauses. Therefore, do not assume `75%` is always equivalent to `-25%`.

### 5.5. Conditional Expressions

The threshold can vary depending on the number of clauses. Example:

```json
{
  "minimum_should_match": "2<-25% 9<-3"
}
```

How to read it:

- If there are **2 or fewer clauses**, require all clauses.
- If there are **3 to 9 clauses**, allow 25% of clauses to be missing.
- If there are **more than 9 clauses**, allow 3 clauses to be missing.

Another example:

```json
{
  "minimum_should_match": "3<90%"
}
```

If there are at most 3 clauses, all must match. If there are more than 3 clauses, require 90% of clauses.

Conditional expressions fit queries of varying lengths: short queries need to be strict, while long queries can ignore a few extra words.

### 5.6. Syntax Summary Table

| Value | Meaning |
|---|---|
| `3` | At least 3 clauses |
| `-2` | All except at most 2 clauses |
| `"75%"` | At least 75% of clauses, rounded down |
| `"-25%"` | Allow 25% of clauses missing, rounding down the missing count |
| `"2<-25% 9<-3"` | Conditional based on clause count |
| `"3<90%"` | All when at most 3; from 4 upwards require 90% |

The threshold is computed on the number of clauses created after analysis and query construction. Stopwords can reduce the clause count; synonyms can make the query more complex than one term per clause. Therefore, confirm with `_analyze` and real queries.

## 6. Choosing Between OR, AND, and minimum_should_match

A practical selection guide:

| User Intent | Starting Configuration | Reason |
|---|---|---|
| Broad discovery, accepting partial matches | `operator: or` | Increases recall |
| Query with all mandatory keywords | `operator: and` | Every term is necessary |
| Long query, allowing a few missing words | `operator: or` + `minimum_should_match` | Balances recall/precision |
| Short query needing strict matching | `operator: and` or small integer threshold | Prevents overly broad results |
| Exact business filter conditions | `bool.filter` combined with full-text | Do not use tokens to replace structured conditions |

### 6.1. Example of Choosing Thresholds by Length

A user enters either of two phrases:

- `tai nghe bluetooth`
- `tai nghe bluetooth chống ồn pin lâu cho chạy bộ`

If using `minimum_should_match: 3`, the short query requires all three clauses, while the long query also only requires three clauses and may be too broad. If using `75%`, the threshold scales with the clause count, though for long queries it may still skip several words. A conditional expression may be more appropriate, but it must be tested against real data and queries.

There is no single optimal formula for every product. Choose thresholds using real query data, relevance evaluation, and zero-result rate monitoring.

### 6.2. Combining Fields

The `match` query applies to a single field. When searching across multiple fields, you can use `multi_match` or a `bool` query combining multiple `match` queries.

Example prioritizing title over description:

```http
GET /catalog-search-lab/_search
{
  "query": {
    "multi_match": {
      "query": "tai nghe bluetooth chống ồn",
      "fields": ["name^3", "description"],
      "type": "best_fields",
      "operator": "or",
      "minimum_should_match": "75%"
    }
  }
}
```

`name^3` increases the weight of the name field. `minimum_should_match` in `multi_match` can be applied per field depending on `type` and how the query is constructed; do not assume it equates to a threshold over the union of all fields. If specific semantics are needed, use `bool` with separate `match` queries and inspect the results.

## 7. Distinguishing `minimum_should_match` in `match` vs. `bool`

The parameter shares the same name, but it counts clauses at different levels.

- In `match`, the threshold applies to the optional clauses generated from **the analyzed query tokens**.
- In `bool`, the threshold applies to the **sub-queries inside the `should` array**.

### 7.1. `bool` With Only `should`

```http
GET /catalog-search-lab/_search
{
  "query": {
    "bool": {
      "should": [
        { "match": { "name": "tai nghe" } },
        { "match": { "description": "bluetooth" } },
        { "term": { "brand": "Acme" } }
      ]
    }
  }
}
```

When a bool query has only `should` and no `must` or `filter`, at least one `should` clause is required by default. You can set it explicitly:

```json
{
  "minimum_should_match": 2
}
```

That requires at least two out of the three sub-queries to match.

### 7.2. With `must` or `filter`, `should` Is Optional by Default

```http
GET /catalog-search-lab/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "description": "tai nghe" } }
      ],
      "filter": [
        { "term": { "category": "audio" } }
      ],
      "should": [
        { "term": { "brand": "Acme" } },
        { "match": { "name": "bluetooth" } }
      ]
    }
  }
}
```

Here, because `must`/`filter` are present, the `should` clauses only affect scoring by default and do not have to match for a document to be returned. If at least one `should` must match, set:

```json
{
  "minimum_should_match": 1
}
```

This is a very common pitfall: developers add `should` expecting it to act as a mandatory condition, yet the bool query still returns documents that only satisfy `must` and `filter`.

### 7.3. Complete Example: Required Text and Category, Plus Secondary Conditions

```http
GET /catalog-search-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "description": {
              "query": "tai nghe bluetooth",
              "operator": "or",
              "minimum_should_match": "75%"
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
        { "match": { "name": { "query": "chống ồn", "boost": 3 } } },
        { "term": { "brand": "Acme" } }
      ],
      "minimum_should_match": 1
    }
  }
}
```

In this example there are two threshold levels:

- `minimum_should_match: "75%"` inside `match` requires enough tokens from `tai nghe bluetooth` according to the analyzer.
- `minimum_should_match: 1` on `bool` requires at least one of the two `should` sub-queries to match.

The `filter` conditions enforce category, availability, and price without contributing to the relevance score. `must` and `should` can contribute to the score depending on the query configuration.

## 8. How Analyzers Affect Clause Count and Query Semantics

### 8.1. Search Analyzer Determines the Terms

A field can declare different `analyzer` and `search_analyzer` settings. `match` defaults to the search analyzer if configured on the field, or the appropriate analyzer from the mapping. It can be overridden in the query:

```http
GET /catalog-search-lab/_search
{
  "query": {
    "match": {
      "description": {
        "query": "Tai Nghe Bluetooth",
        "analyzer": "standard",
        "operator": "and"
      }
    }
  }
}
```

An override only changes how the query is analyzed, not the tokens already stored in the index. If the new query terms are incompatible with the existing indexed terms, documents may still fail to match.

### 8.2. Stopwords Change the Term Count

Suppose an analyzer removes words like `và`, `của`, `là`. The query `tai nghe và bluetooth` may end up with only three terms. In that case, `minimum_should_match: 3` means all three remaining terms are required, not four words typed by the user.

You can check using `_analyze`:

```http
POST /catalog-search-lab/_analyze
{
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "tai nghe và bluetooth"
}
```

This example has not configured a stopword filter; to test stopwords, declare a custom analyzer/filter in a lab index's settings and call `_analyze` with that field/analyzer.

### 8.3. `zero_terms_query`

If the analyzer removes all words from the query string, `match` may have no terms left to search. By default, `zero_terms_query` is `"none"`: the query returns no results.

It can be configured:

```http
GET /catalog-search-lab/_search
{
  "query": {
    "match": {
      "description": {
        "query": "và của là",
        "zero_terms_query": "all"
      }
    }
  }
}
```

`"all"` turns the zero-terms case into match-all-like behavior. Be very cautious: a query consisting solely of stopwords could return every document satisfying the outer conditions. For most search boxes, `"none"` is safer and more predictable.

### 8.4. Synonyms and Token Graphs

Synonyms can expand a term into multiple alternatives or multiple tokens. For example, if a user enters `laptop`, the analyzer can expand it to `máy tính xách tay`. With multi-word synonyms, a graph-capable analyzer can produce a query more complex than one clause per word.

Therefore:

- Do not treat the word count in the query string as the exact clause count.
- Inspect `_analyze` with both single-word and multi-word synonym examples.
- Test phrase queries and actual search results.
- Evaluate whether `minimum_should_match` makes synonym queries too strict.

## 9. Fuzziness, Prefix, and Handling Input Queries

The `match` query supports several options to help handle typos and imperfect input.

### 9.1. Fuzziness

Example:

```http
GET /catalog-search-lab/_search
{
  "query": {
    "match": {
      "name": {
        "query": "bluetooh",
        "fuzziness": "AUTO",
        "operator": "or"
      }
    }
  }
}
```

`fuzziness: "AUTO"` lets Elasticsearch determine the edit distance threshold based on term length. Specific values like `0`, `1`, or `2` can be used when the trade-offs are well understood.

Fuzzy matching can increase recall for typos, but increases term expansions and creates false positives. Consider `prefix_length`, `max_expansions`, and `fuzzy_transpositions`:

```json
{
  "fuzziness": "AUTO",
  "prefix_length": 1,
  "max_expansions": 50,
  "fuzzy_transpositions": true
}
```

Limiting expansions helps control cost. Do not enable fuzziness on every field and every query by default; proper names, product codes, and short strings generally require separate policies. Fuzziness also has limitations when analyzers emit synonyms or multiple tokens at the same position; verify behavior for your specific version and analyzer.

### 9.2. `lenient`

`lenient: true` can ignore certain format conversion errors, such as querying text against a numeric field in supported contexts. This is sometimes helpful when querying multiple fields of different types, but it can hide data contract bugs and cause queries to silently fail to match.

Do not use `lenient` as a substitute for input validation. If an API accepts prices, quantities, or dates, parse and validate types at the application layer.

### 9.3. Prefix/Autocomplete Is Not the Same as `minimum_should_match`

If suggestions are needed while the user is typing a partial word, design autocomplete using `search_as_you_type`, edge n-grams, or an appropriate prefix query. `minimum_should_match` is not an autocomplete mechanism; it only changes the number of clauses that must match in the generated query.

## 10. Relevance Scoring and the Impact of Thresholds

### 10.1. `minimum_should_match` Decides the Match Condition, Not the Score

Two documents can both meet the threshold yet receive different scores because:

- Rare terms may contribute more score than common terms.
- Terms appearing multiple times or in boosted fields can alter the score.
- Field length and term statistics affect BM25.
- Queries with `must`, `should`, `boost`, `dis_max`, or other queries form different scoring expressions.

The threshold only decides whether a document matches enough clauses to qualify. Afterward, scoring queries still govern result ordering.

### 10.2. `filter` Does Not Increase Score

Example:

```http
GET /catalog-search-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "description": {
              "query": "tai nghe bluetooth",
              "minimum_should_match": "75%"
            }
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } }
      ]
    }
  }
}
```

`must` performs full-text matching and contributes to the score. `filter` only restricts documents without computing a relevance score. Numeric/keyword conditions should be placed in filter if they are only used for filtering.

### 10.3. Explaining Why a Document Matches or Does Not Match

Use `_explain` on a specific ID:

```http
GET /catalog-search-lab/_explain/P001
{
  "query": {
    "match": {
      "description": {
        "query": "tai nghe bluetooth chống ồn",
        "operator": "or",
        "minimum_should_match": 3
      }
    }
  }
}
```

The response explains whether the query matched the document and the score components. For documents failing the threshold, the explanation can show the unmet clauses. Combine this with `_analyze` to verify the actual term count.

### 10.4. Profiling Queries to Investigate Performance

```http
GET /catalog-search-lab/_search
{
  "profile": true,
  "query": {
    "match": {
      "description": {
        "query": "tai nghe bluetooth chống ồn",
        "operator": "or",
        "minimum_should_match": "75%"
      }
    }
  }
}
```

Profiling reveals the query execution phases per shard, useful for investigating expensive queries. Profiling incurs overhead and does not replace end-to-end benchmarks. Do not enable it on every production request just to gather metrics.

## 11. Validating Queries Before Deploying to Applications

### 11.1. Validate Query API

```http
GET /catalog-search-lab/_validate/query?explain=true
{
  "query": {
    "match": {
      "description": {
        "query": "tai nghe bluetooth",
        "operator": "and"
      }
    }
  }
}
```

This API checks whether the query is valid and can return an explanatory representation. It does not prove that results meet business requirements or have good relevance.

### 11.2. Testing Actual Queries

```http
GET /catalog-search-lab/_search
{
  "track_total_hits": true,
  "query": {
    "match": {
      "description": {
        "query": "tai nghe bluetooth chống ồn",
        "operator": "or",
        "minimum_should_match": "2<-25% 9<-3"
      }
    }
  },
  "highlight": {
    "fields": {
      "description": {}
    }
  },
  "size": 10
}
```

Inspect the response fields:

- `hits.total.value` and `hits.total.relation`: total hit count or lower bound if exact counting is not enabled across all hits.
- `hits.hits[]._id` and `_source`: which documents were actually returned.
- `_score`: relevance ranking, not similarity percentage.
- `highlight`: highlighted text snippets according to highlighter configuration.
- `timed_out` and `_shards.failed`: whether the results are complete.
- `took`: Elasticsearch-side processing time, not end-to-end browser/application latency.

### 11.3. Testing Across Various Query Lengths

Do not test only a single string. Prepare a suite of queries:

| Group | Example | What to Observe |
|---|---|---|
| Single term | `bluetooth` | OR/AND barely differ with a single clause |
| Two terms | `tai nghe` | Integer and percentage thresholds |
| Three terms | `tai nghe bluetooth` | Differences between OR, AND, and 75% |
| Long query | `tai nghe bluetooth chống ồn pin lâu cho chạy bộ` | Conditional minimum |
| With stopwords | `tai nghe và loa` | Clause count after analyzer |
| Diacritics / no diacritics | `điện thoại` / `dien thoai` | Analyzer and Vietnamese search quality |
| Typo | `bluetooh` | Fuzziness and false positives |
| Ambiguous short words | `ca` / `cá` | Risk of diacritic folding reducing precision |

## 12. Evaluating Search Quality

### 12.1. Precision and Recall

- **Precision@k:** among the top-k results, the fraction of documents that are actually relevant.
- **Recall@k:** the fraction of known relevant documents retrieved in the top-k.
- **MRR:** position of the first relevant result.
- **nDCG:** evaluates ranking quality when multi-level relevance labels exist.

OR typically admits more documents into the candidate set, potentially increasing recall at the expense of precision. AND narrows the result set, potentially increasing precision while missing documents that use different wording. `minimum_should_match` allows tuning the balance point.

### 12.2. Gold Set

Create a labeled query set, for example:

| Query | Relevant Documents | Irrelevant Documents |
|---|---|---|
| `tai nghe bluetooth` | P001, P004 | P003 if headphones are required |
| `tai nghe có dây` | P002 | P003 |
| `loa bluetooth` | P003 | P001, P002 |
| `chống ồn` | P001, P004 | P002 |
| `tai nghe thể thao` | P004 | P003 |

Labels are just examples based on the lab data. Real systems need domain experts to define relevance levels and unacceptable false results.

### 12.3. Comparing Configurations

Run the same gold set with:

1. `operator: or`.
2. `operator: and`.
3. `operator: or` + `minimum_should_match: "75%"`.
4. `operator: or` + conditional expression.
5. Combining `bool.filter` and `bool.should`.

Record precision/recall, MRR/nDCG, zero-result rate, P95/P99, and the number of expensive queries. Do not pick a configuration solely because one sample query looks good.

## 13. Java and Spring Boot Integration

### 13.1. Elasticsearch Java API Client

The example below illustrates a `match` query with `operator` and `minimum_should_match`. Class/package names and methods must match your project's Elasticsearch Java API Client version.

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch._types.query_dsl.Operator;

import java.io.IOException;

public class CatalogSearchService {
    private final ElasticsearchClient client;

    public CatalogSearchService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<ProductDocument> search(String userQuery)
            throws IOException {
        if (userQuery == null || userQuery.isBlank()) {
            throw new IllegalArgumentException("Query must not be blank");
        }

        return client.search(s -> s
            .index("catalog-search-read")
            .query(q -> q
                .match(m -> m
                    .field("description")
                    .query(userQuery)
                    .operator(Operator.Or)
                    .minimumShouldMatch("75%")
                )
            )
            .size(20),
            ProductDocument.class
        );
    }
}
```

Here:

- The index is accessed via the `catalog-search-read` alias.
- `Operator.Or` allows partial token matching.
- `minimumShouldMatch("75%")` scales the threshold according to post-analyzer clause count.
- Input validation in Java prevents empty/blank strings if the product forbids contentless queries.
- The application must check `timedOut`, shard failures, and empty results per its policy.

If AND is desired, use `Operator.And`. If a conditional threshold is desired, pass a string like `"2<-25% 9<-3"` after testing with real queries.

### 13.2. Spring Data Elasticsearch

With Spring Data Elasticsearch, you can build queries using `NativeQuery` / the version-appropriate query API and invoke `ElasticsearchOperations`. Conceptual structure example:

```java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q
        .match(m -> m
            .field("description")
            .query("tai nghe bluetooth")
            .operator(Operator.Or)
            .minimumShouldMatch("75%")
        )
    )
    .withMaxResults(20)
    .build();

SearchHits<ProductDocument> hits =
    elasticsearchOperations.search(query, ProductDocument.class);
```

Builder APIs and imports can vary across Spring Data Elasticsearch versions. Verify your actual dependencies before copying examples into a project.

### 13.3. Never Concatenate User Strings into Queries

Avoid directly concatenating user strings into JSON or raw Query DSL text. Use the builder API or a serializer for proper escaping, while also bounding query length, field count, fuzzy expansions, and access permissions. If using `query_string`, handle special syntax characters and provide clear error messages.

## 14. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking `match` matches the literal whole sentence | Unexpected query behavior | Inspect the analyzer via `_analyze` |
| Using `term` for sentences on a `text` field | Does not analyze query as full-text | Use `match` or an appropriate keyword subfield |
| Thinking `or` requires matching everything | Results too broad | Use AND or `minimum_should_match` |
| Using AND for queries where users omit words | Zero-result rate increases | Try OR + threshold and evaluate against a gold set |
| Setting `minimum_should_match` by visible word count | Threshold mismatches actual clause count | Calculate from analyzer output and synonyms |
| Thinking `75%` always equals `-25%` | Wrong threshold for odd clause counts | Verify rounding with a 5-clause example |
| Confusing `match.minimum_should_match` with `bool.minimum_should_match` | Sub-queries unintentionally required/optional | Identify whether the parameter counts tokens or sub-queries |
| Having `must` plus `should` and thinking `should` is required | Documents not matching `should` are still returned | Set bool-level `minimum_should_match` |
| Treating `minimum_should_match` as a score percentage | Misinterpreting relevance | Understand it is a clause-count threshold |
| Ignoring stopwords / zero terms | Stopword-only queries return surprising results | Check analyzer, consider `zero_terms_query` |
| Enabling `zero_terms_query: all` indiscriminately | Can return too many documents | Only use intentionally with safe filters |
| Enabling fuzziness on all fields | Increases cost and false positives | Limit by field, term length, and expansions |
| Using `lenient` to hide input errors | Mistyped queries silently fail | Validate data at the API layer |
| Looking at `took` once | Unreliable performance assessment | Benchmark P50/P95/P99 distributions |
| Not checking `_shards.failed` | Trusting incomplete results | Handle timeouts and shard failures |

## 15. Practice Exercises

### Exercise 1 — Analyzing OR and AND

Using P001–P004 from the lab data, run the query `tai nghe bluetooth` with `operator: or` and then `operator: and`.

- Which documents can match?
- Why can P003 appear under OR but fail AND?
- How can an analyzer change the answer?

### Exercise 2 — Calculating minimum_should_match

A post-analyzer query produces 5 independent clauses. Calculate the minimum number of clauses for:

- `3`
- `-2`
- `75%`
- `-25%`
- `2<-25% 9<-3`

Explain why `75%` and `-25%` differ at 5 clauses.

### Exercise 3 — Variable-Length Queries

Design `minimum_should_match` for queries ranging from 1 to 15 terms. Compare `"75%"`, `"-25%"`, and `"2<-25% 9<-3"`. Identify which query lengths risk being too strict or too broad.

### Exercise 4 — Distinguishing Two Levels of minimum_should_match

Write a query that has:

- A `match` query with 4 terms and `minimum_should_match: "75%"`.
- A `bool.should` containing 3 sub-queries and `minimum_should_match: 2`.

Explain what the inner threshold inside `match` counts and what the outer threshold on `bool` counts.

### Exercise 5 — Fixing a bool.should Bug

A query has `must` for text search, `filter` to restrict category, and two `should` clauses to boost brand/product name. The author expects at least one `should` clause to match, but omitted the threshold.

- What happens by default?
- Which parameter should be added to the bool query?
- If `should` is only meant to boost scores, what needs to change?

### Exercise 6 — Stopwords and Zero Terms

Create an analyzer that removes `và`, `của`, `là`. Run `_analyze` on the query `và của là`, then test `zero_terms_query: none` and `all`.

Explain the risks of choosing `all` for a public search box.

### Exercise 7 — Quality Evaluation

Create a gold set of 30 queries for a product catalog. Compare OR, AND, and OR + `minimum_should_match`. Compute Precision@10, Recall@10, zero-result rate, and measure P95. Propose configurations per query group rather than necessarily forcing a single threshold for all queries.

### Exercise 8 — Java/Spring Integration

Write a search service using the Java API Client or Spring Data Elasticsearch. The service must:

- Validate empty queries and enforce length limits.
- Load `operator` and `minimum_should_match` from configuration.
- Use filters for category/available/price.
- Handle timeouts and shard failures.
- Include integration tests covering queries with diacritics, without diacritics, short queries, and long queries.

## 16. Key Takeaways

- **`match`** analyzes the query string using the field's search analyzer and searches indexed terms.
- **`operator: or`** typically increases recall; **`operator: and`** requires clauses to combine with AND and is usually stricter.
- **`minimum_should_match`** sets the minimum count or percentage of optional clauses that must match; it supports integers, negative numbers, percentages, and conditional expressions.
- **`match.minimum_should_match`** counts token-derived clauses; **`bool.minimum_should_match`** counts sub-queries in `should`.
- In a bool query with `must` or `filter`, `should` is optional by default; if matching is required, set a bool-level minimum.
- Analyzers, stopwords, and synonyms determine the actual clause count. Inspect `_analyze` before inferring from the raw word count.
- The match threshold is not a relevance score percentage. Scoring still depends on BM25, boosts, fields, and statistics.
- Choose configurations using a gold set, precision/recall, zero-result rate, and latency rather than a few illustrative queries.

In Elasticsearch Java/Spring Data applications, treat `match`, `operator`, and `minimum_should_match` as part of your **search contract**. Whenever analyzers or user query patterns change, re-test tokens, match logic, result ordering, and performance before deploying.
