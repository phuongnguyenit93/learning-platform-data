# Named queries and identifying matched conditions

**Chapter:** Compound Queries  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Scope:** Naming clauses in Query DSL using `_name`, reading `matched_queries` in each search hit, distinguishing matched conditions from relevance scores, and using those results to explain why a document appeared. This lesson focuses on bool queries, `filter`, `should`, named query scores, naming conventions, REST APIs, and Java/Spring Data Elasticsearch integration.

## 1. The problem: we found the document, but why was it returned?

A knowledge portal may search documents across multiple conditions:

- The title must contain `elasticsearch`.
- The status must be `published`.
- The body may mention `distributed search`.
- The category may be `database` or `search`.
- Internal documents must be excluded from results.

A bool query can combine these conditions. However, when an application receives a hit, looking only at `_source` and `_score` does not necessarily tell you **which clauses in the query matched**. This matters when you need to:

- Display why a document appeared, such as "Matched title" or "Tagged Search".
- Investigate why a document failed to appear or ranked low.
- Evaluate whether `should` branches are contributing to results.
- Record matching signals to refine ranking.
- Debug a query dynamically assembled from multiple business rules.

Elasticsearch supports **named queries**: assigning a name to a query clause via the `_name` property. For each hit, the response can include `matched_queries` listing the named queries that matched that document.

Named queries are a mechanism for **identifying matched clauses**—they are not a new query type, do not create filters on their own, do not replace bool logic, and do not fully explain how BM25 computes scores.

### Learning objectives

After this lesson, learners will be able to:

- Attach `_name` to query clauses in Query DSL.
- Read `matched_queries` on each hit and map names to displayable reasons.
- Distinguish mandatory `must`, filtering `filter`, optional `should`, and exclusion `must_not` conditions.
- Understand why a named query can match without contributing points to `_score`.
- Use `include_named_queries_score` when individual named query scores are genuinely needed.
- Avoid duplicate names, unstable names, and misusing matched query results as an authorization mechanism.
- Combine named queries with `_explain`, `profile`, analyzers, and nested queries.
- Design advanced search in REST APIs and Java/Spring Data Elasticsearch.

## 2. What is a named query?

A query clause can be named using `_name`:

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "match": {
      "title": {
        "query": "elasticsearch",
        "_name": "title_contains_elasticsearch"
      }
    }
  }
}
~~~

If a document matches the clause above, the search hit may contain:

~~~json
{
  "_id": "article-1",
  "_source": {
    "title": "Elasticsearch for Java"
  },
  "matched_queries": [
    "title_contains_elasticsearch"
  ]
}
~~~

The response is abbreviated for illustration. Elasticsearch returns `matched_queries` only when a hit matches one or more named queries. If no named query matched, this field may be absent or an empty list depending on response/version/context.

### 2.1. Naming a query does not change query conditions

The two queries below have identical match conditions:

~~~json
{
  "match": {
    "title": {
      "query": "elasticsearch"
    }
  }
}
~~~

~~~json
{
  "match": {
    "title": {
      "query": "elasticsearch",
      "_name": "title_match"
    }
  }
}
~~~

Adding `_name` does not automatically:

- Turn a query into `must`, `filter`, or `should`.
- Make a query mandatory or optional.
- Change analyzers or mappings.
- Increase or decrease the clause's boost.
- Enforce access control or exclude documents.

It attaches a label to the query so the clause can be identified in results. Match conditions and scores still depend on query type, position in the bool tree, mapping, and data.

### 2.2. Names can be placed at multiple levels

You can attach `_name` both to a child query and to the enclosing compound query:

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "bool": {
      "_name": "article_search_rule",
      "must": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "title_match"
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": {
              "value": "published",
              "_name": "published_filter"
            }
          }
        }
      ]
    }
  }
}
~~~

When the bool query and its child clauses match, the hit can contain both the parent query's name and the child queries' names in `matched_queries`. This lets you label both a composite rule and individual component signals. Test directly on your Elasticsearch version and assign unique names to each query.

## 3. Named queries inside bool queries

A bool query has four clause groups:

| Clause | Semantics | Contributes to `_score`? |
|---|---|---|
| `must` | Must match | Yes, per the sub-query's scoring |
| `filter` | Must match | No; filter context does not score |
| `should` | Optional branch or extra requirement depending on `minimum_should_match` | Yes, if the sub-query is in scoring context |
| `must_not` | Must not match | No; used to exclude documents |

`_name` can be placed on any applicable query clause in the Query DSL tree. A name appearing in `matched_queries` indicates that the named query matched the document during evaluation.

### 3.1. Named query in `must`

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "required_title_match"
            }
          }
        }
      ]
    }
  }
}
~~~

A document is returned only if the title query matches. Because the clause sits in the `must` scoring context, the sub-query's score can contribute to `_score`.

### 3.2. Named query in `filter`

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "elasticsearch"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": {
              "value": "published",
              "_name": "published_only"
            }
          }
        }
      ]
    }
  }
}
~~~

Hits must satisfy `status=published`. When the named filter matches, `published_only` can appear in `matched_queries`, yet the filter **adds no relevance points** to `_score`.

This is a useful pattern: the application can verify that a document satisfied the `published_only` rule without letting publication status influence ranking.

### 3.3. Named query in `should`

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "elasticsearch"
          }
        }
      ],
      "should": [
        {
          "match": {
            "body": {
              "query": "distributed search",
              "_name": "body_distributed_search",
              "boost": 2
            }
          }
        },
        {
          "term": {
            "category": {
              "value": "database",
              "_name": "category_database",
              "boost": 1.5
            }
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
~~~

Because the bool query has `must`, `should` is optional by default. We write `minimum_should_match: 0` explicitly to show intent: `title` is mandatory; `body`/`category` are bonus signals.

If a document matches `body` or `category`, the corresponding name appears in `matched_queries`. `should` branches in scoring context can contribute to `_score`.

### 3.4. Named query in `must_not`

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "elasticsearch"
          }
        }
      ],
      "must_not": [
        {
          "term": {
            "visibility": {
              "value": "internal",
              "_name": "exclude_internal"
            }
          }
        }
      ]
    }
  }
}
~~~

The `must_not` clause excludes documents with `visibility=internal`. This is a negative condition, not a positive signal explaining why a hit was returned. Documents matching the exclusion condition do not appear in normal results; therefore, you cannot rely on `matched_queries` of remaining hits to tell which documents were excluded by which rule.

If you need counts of documents excluded by a rule, build a separate verification query or an appropriate evaluation/aggregation workflow rather than trying to infer from post-exclusion hits.

## 4. Default `minimum_should_match` and what query names mean

A common source of confusion is that `should` can act as a mandatory condition or purely a score boost depending on bool structure:

| Bool structure | Default `minimum_should_match` |
|---|---:|
| Only `should`, no `must` or `filter` | 1 |
| `must` or `filter` present alongside `should` | 0 |

Example with only `should`:

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "bool": {
      "should": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "title_signal"
            }
          }
        },
        {
          "match": {
            "body": {
              "query": "distributed search",
              "_name": "body_signal"
            }
          }
        }
      ]
    }
  }
}
~~~

Here at least one `should` branch must match by default. If you add `filter` or `must`, the default switches to 0. Therefore, in production queries, declare `minimum_should_match` explicitly whenever business logic depends on it.

**Named queries do not change this rule.** Naming a `should` clause does not make it mandatory; naming a `filter` clause does not make the filter contribute to score.

## 5. Reading `matched_queries` in the search response

### 5.1. Default: list of matched query names

Given a query with multiple named clauses:

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "title_required"
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": {
              "value": "published",
              "_name": "published_only"
            }
          }
        }
      ],
      "should": [
        {
          "match": {
            "body": {
              "query": "distributed search",
              "_name": "body_signal"
            }
          }
        },
        {
          "term": {
            "category": {
              "value": "search",
              "_name": "search_category"
            }
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
~~~

A hit might contain:

~~~json
{
  "_id": "article-1",
  "_source": {
    "title": "Elasticsearch for Java",
    "status": "published",
    "category": "search"
  },
  "matched_queries": [
    "title_required",
    "published_only",
    "body_signal",
    "search_category"
  ]
}
~~~

The list above is an illustrative response. A document must genuinely match each clause to receive the corresponding name; exact output depends on lab data.

An application can map these names to user-facing labels:

| Technical name | User-friendly reason |
|---|---|
| `title_required` | Matched title |
| `published_only` | Published |
| `body_signal` | Body mentions topic |
| `search_category` | In Search category |

Technical names should be stable, readable in logs, and easily mapped by the application to localized messages.

### 5.2. Retrieving scores for each named query

You can ask Elasticsearch to return the score of each named query via a search parameter:

~~~http
GET /articles-named-lab/_search?include_named_queries_score=true
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "title_match"
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": {
              "value": "published",
              "_name": "published_filter"
            }
          }
        }
      ],
      "should": [
        {
          "match": {
            "body": {
              "query": "distributed search",
              "_name": "body_match"
            }
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
~~~

When `include_named_queries_score=true` is enabled, `matched_queries` is returned as an object mapping query names to scores rather than a plain list of names:

~~~json
{
  "matched_queries": {
    "title_match": 1.23,
    "published_filter": 0.0,
    "body_match": 0.74
  }
}
~~~

These numbers illustrate structure only; actual scores depend on the corpus, shards, similarity, analyzers, queries, and data. Named queries in filter context can report a score of 0 because filters do not compute scores.

### 5.3. Named query scores are not necessarily exact contributions to `_score`

This is an important distinction when building an explanation UI:

- `_score` is the score of the entire query in its execution context.
- Scores attached to individual named queries are scores from evaluating each sub-query against the document.
- A query inside `filter` does not contribute to `_score`, even though its name can appear as a matched condition.
- Sub-queries may be re-evaluated to produce named-query scores; returned scores are not guaranteed to be direct additive shares of the final total score.
- Queries inside negative contexts should not be interpreted as positive relevance signals.

Therefore, do not manually sum `matched_queries` scores to reconstruct `_score`, and do not treat them as sole proof explaining ranking.

### 5.4. Cost of `include_named_queries_score`

To compute scores for each named query, Elasticsearch may have to re-run named queries against each hit. This can incur significant overhead if:

- There are many named queries.
- Sub-queries involve expensive wildcards, fuzzy queries, regex, or nested logic.
- The search returns many hits.
- Many concurrent requests enable this parameter.

Enable it only when per-clause scores are genuinely needed. If the UI only needs match reasons, the default list of names is much lighter and simpler.

## 6. Query naming conventions

Query names become part of the contract between the query builder, search responses, logs, and UI. Treat them like rule IDs.

### 6.1. Unique names within a query tree

Each named query in a request should have a unique name. Reusing names can lead to ambiguous `matched_queries` results or overwrites/confusion during aggregation. Do not give two independent clauses the same name merely because they map to the same display message.

Avoid:

~~~json
{
  "bool": {
    "should": [
      {
        "match": {
          "title": {
            "query": "java",
            "_name": "matched"
          }
        }
      },
      {
        "match": {
          "body": {
            "query": "java",
            "_name": "matched"
          }
        }
      }
    ]
  }
}
~~~

Prefer:

~~~json
{
  "bool": {
    "should": [
      {
        "match": {
          "title": {
            "query": "java",
            "_name": "title_java_match"
          }
        }
      },
      {
        "match": {
          "body": {
            "query": "java",
            "_name": "body_java_match"
          }
        }
      }
    ]
  }
}
~~~

### 6.2. Use stable names, free of user input

Suggestions:

- `title_contains_query`
- `body_contains_query`
- `category_is_database`
- `published_status_filter`
- `boost_recent_document`
- `tag_match_java`

Avoid embedding emails, usernames, tokens, tenant secrets, or raw search text in `_name`. Names can appear in responses, logs, or traces; use non-sensitive rule IDs.

### 6.3. Naming by semantics vs. positional index

Semantic names are much more useful:

| Poor name | Clear name |
|---|---|
| `q1` | `title_match` |
| `filter2` | `published_only` |
| `rule_a` | `category_database` |
| `should_3` | `body_topic_signal` |

Do not embed dynamically generated sequence numbers into names if it prevents the UI from mapping them reliably. If a query builder creates multiple rules of the same type, use rule IDs managed in application configuration.

## 7. Named queries in other query structures

### 7.1. Named queries with `constant_score`

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "constant_score": {
      "filter": {
        "term": {
          "category": {
            "value": "database",
            "_name": "database_category"
          }
        }
      },
      "boost": 1.0,
      "_name": "database_constant_rule"
    }
  }
}
~~~

`constant_score` gives matching documents the same fixed score. The named query on the child filter identifies the category condition; the name on the parent query identifies the overall constant-score rule. Do not confuse the parent query's fixed score with the child filter's score.

### 7.2. Named queries inside `function_score`

You can name the base query inside `function_score` to identify documents matching the base query. Scoring functions have their own configurations, and not every function is a query clause that can be named the same way as `match`.

Example:

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": {
            "query": "elasticsearch",
            "_name": "title_match"
          }
        }
      },
      "functions": [
        {
          "filter": {
            "term": {
              "category": "database"
            }
          },
          "weight": 2
        }
      ],
      "score_mode": "sum",
      "boost_mode": "multiply"
    }
  }
}
~~~

In this example, `title_match` identifies the base query. Function filters affect the score via `weight` without automatically becoming named queries; if you need to explain individual scoring rules, attach names to query clauses where the structure supports it and verify the actual response. `_explain` remains the right tool for inspecting how function scores combine in detail.

### 7.3. Nested query

For a `nested` field mapping, queries must be placed inside a `nested` query:

~~~http
GET /orders-named-lab/_search
{
  "query": {
    "nested": {
      "path": "items",
      "_name": "order_has_matching_item",
      "query": {
        "bool": {
          "must": [
            {
              "term": {
                "items.sku": {
                  "value": "SKU-001",
                  "_name": "item_sku_001"
                }
              }
            },
            {
              "range": {
                "items.quantity": {
                  "gte": 2,
                  "_name": "item_quantity_at_least_two"
                }
              }
            }
          ]
        }
      },
      "inner_hits": {}
    }
  }
}
~~~

The query above requires a single nested item to have both the matching SKU and quantity of at least 2, since both conditions sit inside the same nested context. `_name` on the nested query and child queries identifies both the rule and individual conditions. `inner_hits` returns the matching nested objects; it is distinct from `matched_queries`.

Only run this example on an index whose `items` field is mapped as `nested`. If `items` is only a regular `object`, semantics differ and the query must match the actual mapping.

### 7.4. Named queries do not replace `inner_hits`

The two features answer different questions:

| Feature | Question |
|---|---|
| `matched_queries` | Which named query clauses matched the document? |
| `inner_hits` | Which specific nested/child documents matched the query? |

If the UI needs to display the exact matching sub-products, order line items, or comments, `matched_queries` is not enough; you need `inner_hits` or a dedicated query.

## 8. Using named queries to explain search results

A common application pattern:

~~~mermaid
flowchart LR
    A["Query builder"] --> B["Bool Query + named clauses"]
    B --> C["Elasticsearch"]
    C --> D["Search hits"]
    D --> E["matched_queries"]
    E --> F["Rule ID mapping"]
    F --> G["Reasons displayed in UI"]
    D --> H["_score"]
    H --> I["Relevance ordering"]
~~~

Example mapping:

~~~json
{
  "title_match": "Matched title",
  "body_match": "Matched content",
  "published_only": "Published",
  "category_database": "In Database topic"
}
~~~

The object above is illustrative application configuration. Elasticsearch only returns technical names; the application is responsible for translating names into suitable wording, locale, and icons.

### 8.1. Do not display all matched queries the same way

A hit can match several clauses:

- Mandatory conditions: the document is eligible to appear in results.
- Filters: the document meets business criteria.
- Should clauses: the document has additional matching signals.
- Parent queries: a composite condition group matched.

The UI can categorize reasons into:

1. **Filter criteria:** status, category, date range.
2. **Relevance signals:** title, body, tags.
3. **Composite rules:** e.g., matched topic group.

Do not display `published_only` as a reason a document is "more relevant" when it is strictly a filter.

### 8.2. Named queries are not natural-language explanations

`matched_queries` does not generate sentences like "This document is relevant because...". It only returns query names. To build explanations:

- Define metadata for each rule in the application.
- Map names to localizable messages.
- Display reasons suited to each clause type.
- Do not infer claims not supported by the query.
- When detailed score explanations are needed, run `_explain` on a specific document.

### 8.3. Do not use named queries as an authorization mechanism

A query name appearing in `matched_queries` is not a permission check. An ACL filter can be named for debugging, yet access rights must be enforced server-side based on authenticated identity and policy. Never allow clients to supply or strip authorization clauses.

## 9. Named queries and relevance diagnostic tools

### 9.1. Named queries answer "which clauses matched?"

This is a fast way to see which signals in a query tree matched each hit. It suits:

- Rule-based explanations.
- Inspecting `should` branches.
- Testing query builders.
- Analyzing search responses at the application layer.

### 9.2. `_explain` answers "why does this document have this score?"

~~~http
GET /articles-named-lab/_explain/article-1
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "title_match",
              "boost": 3
            }
          }
        }
      ],
      "should": [
        {
          "match": {
            "body": {
              "query": "distributed search",
              "_name": "body_match"
            }
          }
        }
      ]
    }
  }
}
~~~

`_explain` returns a structured breakdown of document matching and score computation for the query. It is heavier than a normal search and is typically used to inspect a few specific documents.

### 9.3. `profile` returns query execution details

~~~http
GET /articles-named-lab/_search
{
  "profile": true,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "title_match"
            }
          }
        }
      ],
      "should": [
        {
          "wildcard": {
            "title.raw": {
              "value": "elastic*",
              "_name": "title_prefix_signal"
            }
          }
        }
      ]
    }
  }
}
~~~

Profile helps investigate shard-level cost of query parts; it is not a user-friendly business explanation tool. Profiling adds overhead, so do not enable it for all production requests.

### 9.4. Quick comparison

| Tool | Primary output | Purpose |
|---|---|---|
| `matched_queries` | Names of matching queries | Rule/clause explanation |
| `include_named_queries_score` | Names and scores of each named query | Comparing sub-query signals |
| `_explain` | Score calculation tree for one document | Investigating relevance of a specific hit |
| `profile: true` | Execution timing of query parts per shard | Performance optimization |
| `_analyze` | Analyzer token stream | Investigating tokenization |

Do not use one tool for every question. Pick the tool matching the question you need answered.

## 10. Performance impact and operational notes

### 10.1. Naming alone does not make a query drastically more expensive

The `_name` attribute is a metadata label on a query clause; naming itself does not alter query structure or add a separate business search. However, having very many named clauses enlarges the `matched_queries` response and complicates the query tree.

The most notable cost comes from enabling `include_named_queries_score=true`: Elasticsearch may re-evaluate named queries for each hit to gather individual scores. With many expensive queries and many hits, the overhead can grow substantially.

### 10.2. Limit the number of named queries

There is no universal optimal count across all applications. Follow these practices:

- Only name clauses that need observation or explanation.
- Avoid naming hundreds of auto-generated clauses if the UI does not consume them.
- Cap search `size` when collecting matched query details.
- Enable named-query scores only on endpoints or debug sessions where needed.
- Measure latency and payload size before and after enabling.

### 10.3. Do not use dynamic query names containing user input

Avoid:

~~~text
{
  "_name": "search_" + "raw_user_input"
}
~~~

This is invalid pseudocode in JSON. Query names should be server-defined rule IDs, never concatenated arbitrary input. This prevents leaking personal data in responses/logs and avoids unstable names.

### 10.4. Avoid using matched queries to deduce why a query did not match

If a document does not appear in hits, there is no `matched_queries` entry to explain which conditions succeeded. Search responses contain only returned hits. To analyze an excluded document:

- Run `_explain` on the document ID if known.
- Run targeted queries for the conditions under investigation.
- Check filters, mappings, analyzers, and permissions.
- Check whether `must_not` excluded the document.

## 11. Hands-on lab: explaining results with named queries

**Environment:** development/staging Elasticsearch with permissions to create indices and search. Use Kibana Dev Tools or a REST client. Do not use this lab index name for production data.

### Step 1 — Create the index

~~~http
PUT /articles-named-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "article_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": { "type": "text", "analyzer": "article_text" },
      "body": { "type": "text", "analyzer": "article_text" },
      "category": { "type": "keyword" },
      "status": { "type": "keyword" },
      "visibility": { "type": "keyword" },
      "tags": { "type": "keyword" },
      "published_at": { "type": "date" }
    }
  }
}
~~~

### Step 2 — Ingest documents

~~~http
POST /articles-named-lab/_bulk
{"index":{"_id":"article-1"}}
{"title":"Elasticsearch for Java","body":"Build distributed search systems with Lucene and Java.","category":"search","status":"published","visibility":"public","tags":["java","elasticsearch"],"published_at":"2026-11-10T10:00:00Z"}
{"index":{"_id":"article-2"}}
{"title":"Spring Data Elasticsearch","body":"Integrate Spring Boot applications with search repositories.","category":"java","status":"published","visibility":"public","tags":["spring","java","elasticsearch"],"published_at":"2026-11-11T10:00:00Z"}
{"index":{"_id":"article-3"}}
{"title":"Elasticsearch Security","body":"Secure internal clusters and restrict access to sensitive data.","category":"security","status":"published","visibility":"internal","tags":["elasticsearch","security"],"published_at":"2026-11-12T10:00:00Z"}
{"index":{"_id":"article-4"}}
{"title":"Lucene Fundamentals","body":"Understand indexing, distributed search and scoring.","category":"search","status":"published","visibility":"public","tags":["lucene","search"],"published_at":"2026-11-13T10:00:00Z"}
~~~

Check the Bulk response, `errors`, and each item. Then run:

~~~http
POST /articles-named-lab/_refresh
GET /articles-named-lab/_count
~~~

Expect four documents if all items succeeded.

### Step 3 — Required title, published filter, and two optional signals

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "title_required"
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": {
              "value": "published",
              "_name": "published_only"
            }
          }
        }
      ],
      "must_not": [
        {
          "term": {
            "visibility": {
              "value": "internal",
              "_name": "exclude_internal"
            }
          }
        }
      ],
      "should": [
        {
          "match": {
            "body": {
              "query": "distributed search",
              "operator": "and",
              "_name": "body_distributed_search"
            }
          }
        },
        {
          "term": {
            "category": {
              "value": "search",
              "_name": "category_search"
            }
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
~~~

Expect `article-1` and `article-2` to be returned because their titles contain Elasticsearch, their status is `published`, and their visibility is not `internal`. `article-1` additionally matches `body` (both terms `distributed` and `search`) and `category`; `article-2` matches only the required `title` and `published` conditions.

`article-3` matches `title` and `published` but is excluded due to `visibility: internal`. `article-4` does not match the mandatory `title` condition.

Inspect `matched_queries` on each hit:

- `title_required`: appears on hits satisfying the title condition.
- `published_only`: appears when the status filter matches.
- `body_distributed_search`: appears only if `body` matches.
- `category_search`: appears only if `category` is `search`.
- `exclude_internal`: documents with `visibility: internal` are excluded, so this name does not appear on returned hits.

Do not expect a `must_not` clause's name to appear as a positive reason on a hit. That condition exists to exclude documents.

### Step 4 — Request scores for each named query

~~~http
GET /articles-named-lab/_search?include_named_queries_score=true
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "title_required"
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": {
              "value": "published",
              "_name": "published_only"
            }
          }
        }
      ],
      "should": [
        {
          "match": {
            "body": {
              "query": "distributed search",
              "_name": "body_signal"
            }
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
~~~

Compare `matched_queries` with the parameter toggled on and off. Verify that the filter score is 0 and explain why it does not increase `_score`.

### Step 5 — Try changing `minimum_should_match`

Re-run the query from step 3, but set:

~~~json
"minimum_should_match": 1
~~~

Now, in addition to `title` and `published`, a document must match at least one of the `body`/`category` branches. Compare hit counts and `matched_queries`. This illustrates that named queries merely report which clauses matched; `minimum_should_match` is what enforces how many `should` branches are required.

### Step 6 — Try naming both parent and child queries

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "bool": {
      "_name": "published_elasticsearch_rule",
      "must": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "title_elasticsearch"
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": {
              "value": "published",
              "_name": "status_published"
            }
          }
        }
      ]
    }
  }
}
~~~

Observe whether the hit includes both the parent rule name and child clause names. This enables both high-level and granular explanation layers.

### Step 7 — Run Explain for a document

~~~http
GET /articles-named-lab/_explain/article-1
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "title_match",
              "boost": 3
            }
          }
        }
      ],
      "should": [
        {
          "match": {
            "body": {
              "query": "distributed search",
              "_name": "body_match"
            }
          }
        }
      ]
    }
  }
}
~~~

Compare Explain details with `matched_queries`: one reports which named clauses matched, while the other explains the document's score calculation process.

### Step 8 — Clean up the lab index

~~~http
DELETE /articles-named-lab
~~~

Only delete test indices you created in a development environment after confirming no data needs to be kept.

## 12. Java and Spring Data Elasticsearch integration

### 12.1. Creating named queries with the Java API Client

In the Elasticsearch Java API Client, query builders typically expose a `queryName` property corresponding to `_name` in JSON DSL. Structural example:

~~~java
// PSEUDOCODE: illustrates structure; verify generated API for your exact version.
Query titleQuery = MatchQuery.of(m -> m
    .field("title")
    .query("elasticsearch")
    .queryName("title_required")
)._toQuery();

Query statusQuery = TermQuery.of(t -> t
    .field("status")
    .value("published")
    .queryName("published_only")
)._toQuery();

SearchRequest request = SearchRequest.of(s -> s
    .index("articles-named-lab")
    .query(q -> q
        .bool(b -> b
            .must(titleQuery)
            .filter(statusQuery)
        )
    )
);
~~~

This snippet is illustrative pseudocode. Builder names, `_toQuery()` calls, generic types, and overloads may vary across Java API Client versions. Check your project dependencies and verify that the serialized JSON includes the `_name` field.

### 12.2. Reading `matched_queries` from search hits

In the REST response, each hit contains `matched_queries`. The application can map this into a set of rule IDs:

~~~java
// PSEUDOCODE: response type depends on the Java API Client version.
for (SearchHit<ArticleDocument> hit : response.hits().hits()) {
    Set<String> matchedRuleIds = extractMatchedQueryNames(hit);
    List<String> explanations = matchedRuleIds.stream()
        .map(ruleCatalog::getDisplayText)
        .filter(Objects::nonNull)
        .toList();

    renderArticle(hit.source(), hit.score(), explanations);
}
~~~

`extractMatchedQueryNames` and `ruleCatalog` represent application logic rather than built-in APIs. For your specific client/version, check how the library exposes `matched_queries`; if the abstraction omits this field, inspect the raw JSON response or transport layer as appropriate.

### 12.3. Spring Data Elasticsearch

Spring Data provides repositories, `ElasticsearchOperations`, and `NativeQuery` for building Query DSL. For named queries, build queries using the Elasticsearch Java API Client builders or a JSON query template if your Spring Data version supports it.

Example JSON DSL inside a query template:

~~~json
{
  "bool": {
    "must": [
      {
        "match": {
          "title": {
            "query": "elasticsearch",
            "_name": "title_required"
          }
        }
      }
    ],
    "filter": [
      {
        "term": {
          "status": {
            "value": "published",
            "_name": "published_only"
          }
        }
      }
    ]
  }
}
~~~

This is a query object snippet passed into the corresponding query mechanism, not a standalone configuration file. Check your Spring Data Elasticsearch/Java API Client version and how response hits expose `matched_queries`. Repository abstractions do not automatically generate UI explanation text.

### 12.4. Designing a rule catalog

An application can maintain:

~~~json
{
  "title_required": {
    "labelKey": "search.reason.title",
    "kind": "RELEVANCE"
  },
  "published_only": {
    "labelKey": "search.reason.published",
    "kind": "FILTER"
  },
  "category_search": {
    "labelKey": "search.reason.category",
    "kind": "FILTER"
  },
  "body_signal": {
    "labelKey": "search.reason.body",
    "kind": "RELEVANCE"
  }
}
~~~

This is application-managed metadata. `labelKey` can be localized per locale, and distinguishing filter vs. relevance kinds prevents misrepresenting match meanings. Do not expose the entire rule catalog to clients if it contains internal details.

## 13. Common mistakes

| Symptom | Possible cause | Fix |
|---|---|---|
| `matched_queries` is missing | Document didn't match any named clause or query lacks `_name` | Check query JSON and data |
| Only parent query name appears | Child clauses didn't match or names weren't placed on children | Inspect each branch and analyzer |
| Filter appears with score 0 | Filter context does not compute scores | Expected behavior; not a bug |
| Named `should` clause matches without enforcing other branches | `minimum_should_match` defaults to 0 when `must`/`filter` is present | Declare threshold explicitly |
| Two clauses share a name and are indistinguishable | Duplicate named query names | Use unique names |
| `include_named_queries_score` slows down queries | Elasticsearch re-scores named clauses per hit | Enable only when needed; limit named clauses/hits |
| UI claims "high relevance" because a filter matched | Confusing filter match with score contribution | Classify rule names by FILTER vs. RELEVANCE |
| Cannot explain why a document was excluded | `matched_queries` appears only on returned hits | Run separate queries or `_explain` by ID |
| Using named queries as authorization | Query names are not an access control mechanism | Enforce server-side ACL/tenant filters and test access control |
| Expecting nested objects from `matched_queries` | Named queries only list clause names, not nested hits | Use `inner_hits` |
| Cannot read query names from Java hit | Abstraction/client version does not expose the field | Inspect raw response and version-specific APIs |

## 14. Self-check questions

1. Which property declares a named query in Query DSL?
2. At what level in the search response does `matched_queries` appear?
3. Does adding `_name` alter match conditions or relevance scores?
4. Distinguish named queries inside `must`, `filter`, and `should`.
5. When a bool has `must` and `should`, what is the default `minimum_should_match`?
6. Why can a filter appear in `matched_queries` with a score of 0?
7. How does `include_named_queries_score=true` change the structure of `matched_queries`?
8. Why is a named query's score not necessarily equal to its contribution to total `_score`?
9. Why should query names be unique and stable?
10. If a document is excluded by `must_not`, why doesn't the remaining hit list fully explain exclusions?
11. How do named queries differ from `inner_hits`?
12. When should `_explain` be used instead of merely reading `matched_queries`?
13. Why must matched query names never be used as an authorization mechanism?
14. At which layer should an application map rule names to UI messages?

### Scenario exercise

A document search portal has three groups of rules: access constraints (tenant, ACL, publication status), relevance signals (`title`, `body`, `tags`), and bonus signals (recency, preferred category). Users want to see at most three concise reasons beneath each result.

Design:

1. A bool query with unique named clauses for each rule.
2. How security filters are separated from scoring queries.
3. Explicit `minimum_should_match` configuration for relevance branches.
4. Mapping rules from `matched_queries` to UI labels and prioritizing up to three reasons.
5. Handling cases where a hit has no query names or matched only filters.
6. Testing `include_named_queries_score` to evaluate its cost.
7. An investigation workflow when a document is missing using `_explain`, targeted queries, and ACL checks.

Explain why `matched_queries` is only an indicator of which clauses matched, rather than a full relevance explanation or proof of access authorization.

## 15. References

- [Named queries](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-named-queries) — `_name` attribute, `matched_queries`, and `include_named_queries_score`.
- [Bool query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query) — `must`/`filter`/`should`/`must_not` and `minimum_should_match`.
- [Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query) — full-text queries and analyzers.
- [Term query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-term-query) — exact term matching.
- [Explain API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-explain) — explaining a single document's score.
- [Search profile](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile) — profiling query execution cost.
- [Inner hits](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/inner-hits) — retrieving specific matched nested/child hits.

**Completion criteria:** Learners can attach names to query clauses, read `matched_queries`, distinguish named query matches from scoring and filter semantics, design unique names, build the REST lab, and integrate responses into Java/Spring Data Elasticsearch. The system should display match reasons only when mapped properly by the application and never mistake match information for access permissions or a complete BM25 explanation.
