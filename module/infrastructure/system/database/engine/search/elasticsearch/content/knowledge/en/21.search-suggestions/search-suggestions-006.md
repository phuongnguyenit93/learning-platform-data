# Comparing `completion`, Edge N-gram, and `search_as_you_type` in Elasticsearch

When a user types a query into a search box, the application often wants to display suggestions before they finish typing. There are three common ways to build this experience in Elasticsearch: **Completion Suggester**, **edge n-gram**, and **`search_as_you_type`**. All three support search-as-you-type, yet they differ in indexing strategy, query type, word ordering, ranking, scalability, and storage cost.

- **Completion Suggester** uses a dedicated completion structure optimized for retrieving suggestion lists starting with a prefix.
- **Edge n-gram** emits prefix tokens at index time, then searches using standard text queries.
- **`search_as_you_type`** is a dedicated field type built for searching while typing, generating shingle and prefix subfields to pair with `multi_match` `bool_prefix`.

This lesson belongs to the **Search Suggestions** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers full-text indexing and document analysis—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search—alongside shard management, query optimization, security, backups, and Java/Spring Data Elasticsearch integration. This content focuses on selecting the right autocomplete strategy for product catalogs and application search boxes.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the Completion Suggester, edge n-gram, and `search_as_you_type`.
2. Explain whether each strategy processes prefixes at index time or query time.
3. Build mappings and analyzers for edge n-gram.
4. Use the Completion Suggester to return weighted suggestion choices.
5. Use `multi_match` with `bool_prefix` on `search_as_you_type` subfields.
6. Understand the impact of word order, leading-string prefixes, and last-token prefixes.
7. Recognize `max_gram` limits, index overhead, and memory costs.
8. Choose a strategy based on latency, relevance, typo tolerance, and context filtering requirements.
9. Combine autocomplete with queries/filters to enforce tenant, status, and category scopes.
10. Design benchmarks and test suggestion quality with representative data.

## 2. What Does Autocomplete Need to Solve?

Suppose a catalog has these products:

| Product | Suggestion keywords |
|---|---|
| Wireless Noise Cancelling Headphones | wireless, noise, cancelling, headphones |
| Wireless Earbuds | wireless, earbuds |
| Noise Cancelling Earbuds | noise, cancelling, earbuds |
| Bluetooth Portable Speaker | bluetooth, portable, speaker |
| Studio Monitor Headphones | studio, monitor, headphones |

Users might type:

- `wire`: wants suggestions starting with Wireless.
- `wireless noi`: wants products containing Wireless and Noise.
- `head`: wants titles containing a token starting with Head.
- `bluetooth spe`: wants Bluetooth Speaker.

A good autocomplete design must clarify:

- Must suggestions start with a prefix of the entire phrase, or can they match prefixes of any token?
- Does word order matter?
- Should popular or curated products be prioritized?
- Is typo tolerance like `wirless` required?
- Must results filter by category, status, language, or permissions?
- Should it return a dedicated suggestion list or full search hits?

Answers to these questions determine which mechanism to choose.

## 3. Quick Comparison of the Three Strategies

| Criterion | Completion Suggester | Edge n-gram | `search_as_you_type` |
|---|---|---|---|
| Primary goal | Prefix suggestion list | Token prefix matching via inverted index | Multi-token search while typing |
| Preparation | `completion` field and completion inputs | Analyzer generates prefix tokens at index time | Dedicated field type generates shingle/prefix subfields |
| Querying | `completion` suggester under `suggest` | `match` or text queries on the edge field | `multi_match` with `bool_prefix` |
| Prefix at start of whole input | Very suitable | Can also match prefixes of other tokens | Supports prefix on the query's final token |
| Matching mid-title tokens | Not natural; requires alternate inputs | Matches prefixes of any indexed token | Matches multiple tokens in flexible order |
| Ranking | Completion `weight` and suggester scoring | Text query relevance scoring | Relevance scoring combining field/shingles |
| Typo tolerance | Dedicated completion `fuzzy` option | Can combine with fuzzy queries, mindful of cost | `bool_prefix` does not support `fuzziness` directly; needs supplemental strategy |
| Context filtering | `category`/`geo` contexts | Standard query/filter clauses | Standard query/filter clauses |
| Main cost | Dedicated in-memory completion structure | More terms in the inverted index | Additional subfields and indexed data |
| Best fit | Search boxes suggesting popular phrases/products | Flexible token autocomplete needing Query DSL | Multi-word search-as-you-type with strong relevance |

No single strategy is best for every application. Completion fits when the UI needs a dedicated suggestion list. Edge n-gram fits when you want full control over analyzers and full-text queries. `search_as_you_type` is convenient when matching multiple words in titles without designing multiple analyzers/subfields manually.

## 4. Preparing the Hands-On Index

We create index `catalog_suggest_demo` using all three indexing approaches on the same product names for direct comparison.

### 4.1. Mapping and Analyzers

```http
PUT /catalog_suggest_demo
{
  "settings": {
    "index": {
      "max_ngram_diff": 18
    },
    "analysis": {
      "filter": {
        "title_edge_ngram": {
          "type": "edge_ngram",
          "min_gram": 2,
          "max_gram": 20
        }
      },
      "analyzer": {
        "title_autocomplete_index": {
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "title_edge_ngram"
          ]
        },
        "title_autocomplete_search": {
          "tokenizer": "standard",
          "filter": [
            "lowercase"
          ]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text",
        "fields": {
          "edge": {
            "type": "text",
            "analyzer": "title_autocomplete_index",
            "search_analyzer": "title_autocomplete_search"
          },
          "sayt": {
            "type": "search_as_you_type",
            "max_shingle_size": 3
          }
        }
      },
      "title_suggest": {
        "type": "completion"
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "popularity": {
        "type": "integer"
      }
    }
  }
}
```

The mapping includes three fields for the three strategies:

- `title_suggest`: `completion` field for the Completion Suggester.
- `title.edge`: `text` multi-field indexed with the edge n-gram analyzer.
- `title.sayt`: `search_as_you_type` field with subfields generated by Elasticsearch.

`max_ngram_diff` is set to 18 because `max_gram - min_gram = 20 - 2`. Clusters/indices enforce a maximum n-gram difference; if picking another range, adjust this setting according to your Elasticsearch version.

### 4.2. Indexing Sample Data

```http
PUT /catalog_suggest_demo/_doc/p-001
{
  "product_id": "p-001",
  "title": "Wireless Noise Cancelling Headphones",
  "title_suggest": {
    "input": [
      "Wireless Noise Cancelling Headphones",
      "Wireless Headphones"
    ],
    "weight": 100
  },
  "category": "headphones",
  "status": "active",
  "popularity": 950
}

PUT /catalog_suggest_demo/_doc/p-002
{
  "product_id": "p-002",
  "title": "Wireless Earbuds",
  "title_suggest": {
    "input": [
      "Wireless Earbuds"
    ],
    "weight": 90
  },
  "category": "earbuds",
  "status": "active",
  "popularity": 880
}

PUT /catalog_suggest_demo/_doc/p-003
{
  "product_id": "p-003",
  "title": "Noise Cancelling Earbuds",
  "title_suggest": {
    "input": [
      "Noise Cancelling Earbuds"
    ],
    "weight": 80
  },
  "category": "earbuds",
  "status": "active",
  "popularity": 760
}

PUT /catalog_suggest_demo/_doc/p-004
{
  "product_id": "p-004",
  "title": "Bluetooth Portable Speaker",
  "title_suggest": {
    "input": [
      "Bluetooth Portable Speaker"
    ],
    "weight": 70
  },
  "category": "speakers",
  "status": "active",
  "popularity": 690
}

PUT /catalog_suggest_demo/_doc/p-005
{
  "product_id": "p-005",
  "title": "Studio Monitor Headphones",
  "title_suggest": {
    "input": [
      "Studio Monitor Headphones",
      "Monitor Headphones"
    ],
    "weight": 60
  },
  "category": "headphones",
  "status": "active",
  "popularity": 520
}

PUT /catalog_suggest_demo/_doc/p-006
{
  "product_id": "p-006",
  "title": "Wireless Gaming Mouse",
  "title_suggest": {
    "input": [
      "Wireless Gaming Mouse"
    ],
    "weight": 50
  },
  "category": "accessories",
  "status": "inactive",
  "popularity": 430
}

POST /catalog_suggest_demo/_refresh
```

Document `p-006` has `status: inactive` to illustrate result filtering. The `popularity` field is merely a synthetic number for this lesson; completion `weight` is set inside the completion input and is not automatically derived from `popularity`.

## 5. Completion Suggester

The Completion Suggester is a specialized mechanism for returning a suggestion list as users type prefixes. Elasticsearch builds a completion structure from indexed inputs, using an in-memory FST optimized for low-latency prefix lookup.

### 5.1. Completion Mapping

A basic `completion` field:

```json
"title_suggest": {
  "type": "completion"
}
```

A document can provide a string, an array of strings, or an object with `input`, `weight`, and related metadata:

```json
"title_suggest": {
  "input": [
    "Wireless Noise Cancelling Headphones",
    "Wireless Headphones"
  ],
  "weight": 100
}
```

- `input`: phrases eligible for suggestion.
- `weight`: weight used to prioritize suggestions.
- Multiple synonyms or alternative phrasings can be added for the same document.

### 5.2. Prefix Query

```http
POST /catalog_suggest_demo/_search
{
  "size": 0,
  "suggest": {
    "product-title": {
      "prefix": "wire",
      "completion": {
        "field": "title_suggest",
        "size": 5,
        "skip_duplicates": true
      }
    }
  }
}
```

The completion suggester returns `suggest.product-title` with an `options` list. Each option can contain:

- `text`: suggestion content.
- `_id`, `_index`, and `_source` if the response is configured to return those metadata fields.
- `_score`: suggestion score influenced by `weight` and completion scoring.

The result is a list of suggestions, not standard search hits. Therefore, clients read the array inside `suggest`, not `hits.hits`.

### 5.3. Where Is the Prefix Matched?

The Completion Suggester matches prefixes starting at the beginning of a suggestion input. For input `Wireless Noise Cancelling Headphones`:

- `wire` matches.
- `wireless noi` matches as the prefix continues along the input string.
- `head` does not automatically match that input because `head` is the final token, not the start of the input.

To support `head` for the same product, add an alternate input such as `Headphones Wireless Noise Cancelling` or a separate completion input suited to user queries. Watch the number of inputs since they increase completion storage.

### 5.4. Weights and Suggestion Order

Completion inputs can carry a `weight` to prioritize phrases. Use `weight` for editorial or popularity signals computed by the application, such as:

- Best-selling products.
- Popular search queries.
- Preferred brands.
- Editor-curated suggestions.

Do not treat `weight` as a general relevance formula. If ranking must combine dynamic signals like stock, price, permissions, or time-decaying revenue, you may need regular search queries or application-layer ranking.

### 5.5. Fuzzy Completion

The Completion Suggester supports a `fuzzy` option to tolerate minor typos:

```http
POST /catalog_suggest_demo/_search
{
  "suggest": {
    "product-title": {
      "prefix": "wirless",
      "completion": {
        "field": "title_suggest",
        "size": 5,
        "fuzzy": {
          "fuzziness": "AUTO"
        }
      }
    }
  }
}
```

Fuzzy matching adds cost and can produce unwanted suggestions if configured too broadly. Test against common typos, cap option counts, and avoid enabling fuzziness by default if exact prefixes suffice.

### 5.6. Context Suggester

A `completion` field can configure `category` or `geo` contexts to filter suggestions contextually—for example, suggesting only products in the current category. Contexts must be declared in the mapping and supplied alongside completion inputs; this is specific to the Completion Suggester.

Example `category` context mapping:

```json
"title_suggest": {
  "type": "completion",
  "contexts": [
    {
      "name": "product_category",
      "type": "category"
    }
  ]
}
```

When indexing inputs, attach the context:

```json
"title_suggest": {
  "input": ["Wireless Earbuds"],
  "weight": 90,
  "contexts": {
    "product_category": ["earbuds"]
  }
}
```

And query:

```http
POST /catalog_suggest_demo/_search
{
  "suggest": {
    "product-title": {
      "prefix": "wire",
      "completion": {
        "field": "title_suggest",
        "contexts": {
          "product_category": ["earbuds"]
        },
        "size": 5
      }
    }
  }
}
```

Context filtering helps with categorization or location, but ensure contexts are indexed accurately and never rely on client-sent contexts as a security boundary. Security constraints must still be enforced by the application layer or Elasticsearch security.

Contexts must be declared in the `completion` field's mapping before indexing data. The mapping snippet in this section is an alternative configuration for `title_suggest` in a new index; you cannot simply append the context JSON to an existing `completion` field and expect old data to gain contexts. When changing context design, create the updated mapping and reindex the data.

## 6. Edge N-gram

Edge n-gram generates prefix tokens from each token in text at index time. For token `wireless`, `min_gram: 2` and `max_gram: 6` emit:

`wi`, `wir`, `wire`, `wirel`, `wirele`.

When the user types `wire`, the search analyzer preserves the token `wire`; a `match` query on the edge field locates the indexed term.

Inspect actual tokens with the Analyze API:

```http
POST /catalog_suggest_demo/_analyze
{
  "analyzer": "title_autocomplete_index",
  "text": "Wireless Noise"
}
```

The response shows the prefix tokens generated for each word. This is a fast way to verify `min_gram`, `max_gram`, and `lowercase` before debugging search queries.

### 6.1. Why Use Two Analyzers?

Typically two analyzers are needed:

- **Index analyzer:** lowercases and generates edge n-grams.
- **Search analyzer:** lowercases without generating n-grams.

If n-grams are also generated at search time, the query expands into unnecessary tokens and alters match semantics.

In the hands-on mapping, two analyzers were declared:

```json
"analyzer": {
  "title_autocomplete_index": {
    "tokenizer": "standard",
    "filter": ["lowercase", "title_edge_ngram"]
  },
  "title_autocomplete_search": {
    "tokenizer": "standard",
    "filter": ["lowercase"]
  }
}
```

### 6.2. Querying Edge N-gram

```http
GET /catalog_suggest_demo/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ],
      "must": [
        {
          "match": {
            "title.edge": {
              "query": "wireless noi",
              "operator": "and"
            }
          }
        }
      ]
    }
  }
}
```

With `operator: and`, both query tokens must match. Because edge n-grams are emitted per token, the prefix `noi` matches token `Noise` even though it is not at the very beginning of the title.

### 6.3. Edge N-gram Can Match Mid-Title Tokens

This is a key difference from the Completion Suggester. If a title is `Studio Monitor Headphones`, querying `head` matches `title.edge` because the analyzer emitted prefixes for `Headphones`.

This makes edge n-gram well suited for autocomplete where users can start from any word in the title. In exchange, the index stores more terms.

### 6.4. `max_gram` and Long Queries

Edge n-gram generates prefixes only up to `max_gram`. If `max_gram` is 20 and a user enters a token longer than 20 characters, the search analyzer emits the full token longer than 20 characters, which will not exist in the edge field.

Handling strategies:

- Choose `max_gram` to fit real token lengths and index constraints.
- Use `match_bool_prefix` on a `search_as_you_type` field or a `prefix` query on a properly designed `keyword` subfield as a fallback for long tokens. A standard `title` field with a regular analyzer only matches complete tokens, not token prefixes.
- Design the UI to transition from autocomplete to full-text search once the user types long enough.

Do not inflate `max_gram` arbitrarily: every extra prefix increases term count and inverted index size.

### 6.5. Token Filter vs. Tokenizer

The lesson's example uses the `edge_ngram` token filter after the `standard` tokenizer. You can use the `edge_ngram` tokenizer instead; the tokenizer adds `token_chars` to choose which character classes stay inside tokens. Pick one approach based on tokenization requirements and test with punctuation, digits, product codes, and real language inputs.

For Vietnamese, default analyzers do not automatically solve every Vietnamese word-segmentation case. Test accented and unaccented phrases, hyphens, SKU codes, and real user typing; if deep Vietnamese word segmentation is needed, evaluate appropriate analyzers/plugins and check cluster compatibility.

## 7. `search_as_you_type`

`search_as_you_type` is an Elasticsearch field type designed for search-while-typing. Mapping a field with this type makes Elasticsearch automatically create subfields supporting shingles and prefixes.

For `title.sayt` with `max_shingle_size: 3`, the key subfields are:

- `title.sayt`: root field.
- `title.sayt._2gram`: two-token shingles.
- `title.sayt._3gram`: three-token shingles.
- `title.sayt._index_prefix`: prefix subfield created to optimize prefix queries on the final token.

No manual edge n-gram analyzer definition is needed for this field.

### 7.1. Querying with `multi_match` `bool_prefix`

```http
GET /catalog_suggest_demo/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ],
      "must": [
        {
          "multi_match": {
            "query": "wireless noi",
            "type": "bool_prefix",
            "operator": "and",
            "fields": [
              "title.sayt",
              "title.sayt._2gram",
              "title.sayt._3gram"
            ]
          }
        }
      ]
    }
  }
}
```

`bool_prefix` constructs a match-bool-prefix query: terms before the final term are matched as regular terms, while the final term is matched as a prefix. Shingle subfields boost sequences of words appearing close together and in order.

### 7.2. Word Order and Relevance

`search_as_you_type` can match query words in flexible order under `bool` query semantics. Shingle subfields help results with contiguous, ordered phrase matches rank higher.

Examples:

- `wireless noi` matches `Wireless Noise Cancelling Headphones`.
- `noise wireless` can still match documents containing both words if the query operator allows it.
- Consecutive ordered phrases receive higher scores via shingle subfields.

If all tokens must appear, use `operator: and`. If partial token matches are acceptable, choose another operator and evaluate result quality.

### 7.3. Prefix of the Last Token

`search_as_you_type` is tailored to incremental typing: completed words match as terms, while the last token can be a prefix. Subfield `_index_prefix` accelerates that prefix lookup.

Do not confuse this mechanism with the Phrase suggester. It does not auto-correct spelling or understand query semantics; it performs matching and scoring over indexed terms.

### 7.4. Customizing `max_shingle_size`

`max_shingle_size` determines the largest shingle created. The default is 3; you can choose 2, 3, or 4 depending on field settings and version support. Larger shingles can boost longer phrases at the cost of larger indices. Change it only when real queries and benchmarks prove a benefit.

## 8. Same Prefix, Three Query Types

### 8.1. Completion Suggester

```http
POST /catalog_suggest_demo/_search
{
  "suggest": {
    "title-suggest": {
      "prefix": "wireless",
      "completion": {
        "field": "title_suggest",
        "size": 5
      }
    }
  }
}
```

The result is a list of suggestions starting with `wireless`, ranked by completion scoring/weights.

### 8.2. Edge N-gram

```http
GET /catalog_suggest_demo/_search
{
  "query": {
    "match": {
      "title.edge": {
        "query": "wireless",
        "operator": "and"
      }
    }
  }
}
```

The result consists of standard search hits ranked by query relevance scoring.

### 8.3. `search_as_you_type`

```http
GET /catalog_suggest_demo/_search
{
  "query": {
    "multi_match": {
      "query": "wireless",
      "type": "bool_prefix",
      "fields": [
        "title.sayt",
        "title.sayt._2gram",
        "title.sayt._3gram"
      ]
    }
  }
}
```

The result consists of standard search hits combining prefix matches and shingle signals for ranking.

The three requests can return different result sets because their semantics differ. Do not compare hit/suggestion counts without aligning search goals and query context.

## 9. Filtering Results by Status, Category, and Permissions

The Completion Suggester can use `contexts` if declared in the mapping. Edge n-gram and `search_as_you_type` use regular query/filter clauses.

With the two full-text strategies:

```http
GET /catalog_suggest_demo/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } },
        { "term": { "category": "headphones" } }
      ],
      "must": [
        {
          "multi_match": {
            "query": "head",
            "type": "bool_prefix",
            "fields": [
              "title.sayt",
              "title.sayt._2gram",
              "title.sayt._3gram"
            ]
          }
        }
      ]
    }
  }
}
```

Filters restrict the document set without contributing to relevance scores. For the Completion Suggester, `contexts` categorize suggestions by category/geo, but they do not replace authorization. Always validate tenant and permissions server-side; never trust client-supplied contexts as a security boundary.

## 10. Typo Tolerance and Synonyms

Prefix autocomplete and spell correction are two separate requirements:

- Completion Suggester has a dedicated `fuzzy` option.
- Edge n-gram can pair with fuzzy queries on appropriate fields, though fuzzy expansion can be resource-intensive.
- `search_as_you_type`'s `bool_prefix` does not support `fuzziness` directly; you can add a fuzzy branch on a regular `text` field if needed.

Synonyms also require separate design. With edge n-gram, an index-time synonym filter multiplies token counts and inflates the index; search-time synonyms are often easier to adjust when the analyzer and filter type support the required semantics. With completion, you can index multiple alternate inputs. With `search_as_you_type`, use suitable analyzers or supplemental queries depending on version and requirements.

Do not add both fuzziness and synonyms simultaneously without measuring quality. Combining both can overly broaden result sets, degrade suggestion precision, and increase latency.

## 11. Relevance and Weights

The three strategies rank differently:

| Strategy | Primary ranking signal |
|---|---|
| Completion | Completion `weight` and suggester scoring |
| Edge n-gram | BM25/text relevance, field boosts, and query clauses |
| `search_as_you_type` | Relevance on root field and shingle subfields; phrase matches can be boosted |

With edge n-gram and `search_as_you_type`, you can combine `function_score`, `rank_feature`, or field boosts to incorporate popularity into ranking. With completion, `weight` is a priority signal attached to inputs; if complex per-request ranking calculations are needed, consider search hits or application-layer post-processing.

Never boost weight/popularity while ignoring prefix relevance. A very popular product that does not match the prefix should not top the suggestions.

## 12. Performance and Index Size

### 12.1. Completion Suggester

- Optimized for prefix queries and fast suggestion responses.
- Completion structures stay in memory to serve queries.
- Input count, input length, and shard count affect memory footprint.
- Adding many alternate inputs enlarges the completion structure.
- Context filtering adds data and corresponding overhead.

### 12.2. Edge N-gram

- Every token generates multiple prefix terms.
- Larger `max_gram` produces more terms.
- Index size, indexing throughput, and merge costs can increase.
- Queries use standard inverted index lookups and text scoring.
- Suitable when analyzer control and multi-token prefix matching are needed.

### 12.3. `search_as_you_type`

- Elasticsearch generates multiple subfields/shingles and prefix support.
- Index size is larger than a simple `text` field.
- Queries typically combine multiple fields, so limit queried fields and set sensible boosts.
- Convenient for multi-token matching without hand-crafting edge n-gram analyzers.

### 12.4. How to Benchmark

Run the same dataset, same prefixes, and same filters; measure:

- P50, P95, and P99 latency.
- Useful suggestions/hits in the top 5 or top 10.
- Accuracy of suggestions in top K.
- Index size and term count.
- Indexing throughput and merge duration.
- Heap, CPU, and concurrent request throughput.

Benchmark short prefixes (`wi`), medium prefixes (`wireless no`), and long multi-token queries. A strategy that is fast on a single-token prefix may not be best for multi-token queries.

## 13. Choosing a Strategy by Use Case

| Product need | Starting choice | Reason |
|---|---|---|
| Dropdown of popular phrases when typing from the start | Completion Suggester | Dedicated inputs and weights, returns suggestions directly |
| Typing any word in a title and matching that token's prefix | Edge n-gram | Prefixes indexed for every token |
| Multi-word search box prioritizing ordered phrases | `search_as_you_type` | Provides shingle subfields and `bool_prefix` |
| Suggestions scoped by category/geo context | Completion Suggester | Context suggester supported directly |
| Need Query DSL, filters, `function_score`, and full-text ranking | Edge n-gram or `search_as_you_type` | Returns search hits and supports flexible query composition |
| Need dedicated prefix typo tolerance | Completion `fuzzy` | Has built-in `fuzzy` option |
| Need deep custom analyzer control | Edge n-gram | Full control over tokenizers and filters |

An application can combine strategies: Completion Suggester for a fast dropdown, and `search_as_you_type` for the results page when the user presses Enter. Only maintain two indexing paths if the UX improvement justifies the storage and operational overhead.

## 14. Common Mistakes

**Mistake 1 — Using Completion Suggester while expecting prefixes to match middle tokens.** Completion matches from the start of the input; add alternate inputs if other words must match.

**Mistake 2 — Using edge n-gram in both index and search analyzers.** Usually emit n-grams at index time and use a standard analyzer at search time.

**Mistake 3 — Setting `max_gram` too small.** Query tokens longer than `max_gram` fail to match indexed terms.

**Mistake 4 — Increasing `max_gram` unchecked.** Many prefix terms inflate index size and raise ingest/merge costs.

**Mistake 5 — Forgetting `max_ngram_diff`.** The span `max_gram - min_gram` can exceed the index/cluster allowed limit.

**Mistake 6 — Querying prefixes on a plain `text` field without checking the analyzer.** Use a field/subfield with autocomplete semantics.

**Mistake 7 — Using `search_as_you_type` while querying the wrong subfields.** `bool_prefix` queries should generally target the root field plus the generated shingle subfields.

**Mistake 8 — Assuming `bool_prefix` automatically fixes typos.** `fuzziness` is not supported directly by `bool_prefix`; add a separate strategy if needed.

**Mistake 9 — Omitting status/category filters.** Suggestions can return inactive or out-of-context products.

**Mistake 10 — Treating Context Suggester as authorization.** Contexts filter suggestions by metadata; they do not replace security.

**Mistake 11 — Ranking solely by popularity.** Popular suggestions that fail to match the prefix degrade UX.

**Mistake 12 — Benchmarking only one prefix.** Measure across prefix lengths, token counts, concurrency, and top-K quality.

## 15. Java API Client and Spring Data Elasticsearch Integration

The Elasticsearch Java API Client provides distinct APIs for suggest requests and Query DSL. The Completion Suggester is configured in the `suggest` section of a Search request; edge n-gram and `search_as_you_type` are queried via Query DSL.

Example `search_as_you_type` query with Java API Client 8.x:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch._types.query_dsl.Operator;
import co.elastic.clients.elasticsearch._types.query_dsl.TextQueryType;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;
import java.util.List;

public class ProductAutocompleteService {
    private final ElasticsearchClient client;

    public ProductAutocompleteService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<ProductDocument> suggest(String prefix)
            throws IOException {
        return client.search(s -> s
                .index("catalog_suggest_demo")
                .size(10)
                .query(q -> q.bool(b -> b
                        .filter(f -> f.term(t -> t
                                .field("status")
                                .value(FieldValue.of("active"))))
                        .must(m -> m.multiMatch(mm -> mm
                                .query(prefix)
                                .type(TextQueryType.BoolPrefix)
                                .operator(Operator.And)
                                .fields(List.of(
                                        "title.sayt",
                                        "title.sayt._2gram",
                                        "title.sayt._3gram"
                                )))))),
                ProductDocument.class);
    }
}
```

The snippet illustrates a full-text query returning search hits. The Completion Suggester uses dedicated suggest builders, and results must be read from the `suggest` section of the response. Builder names may vary across Java API Client versions; verify compilation and JSON payloads against your project's exact dependency version.

With Spring Data Elasticsearch, you can use `NativeQuery` or `ElasticsearchOperations` to construct queries. Separate autocomplete services from ordinary CRUD repositories because suggestion responses and search hits have different shapes.

### 15.1. DTOs and API Responses

A dropdown API can return:

- `text`: suggestion text.
- `productId`: ID to open the product page.
- `score` or `weight`: ranking signal if needed for display/debugging.
- `category`: classification context.

Do not return the entire product `_source` if the UI needs only title and ID. Limit response payloads and verify access rights before returning suggestions.

## 16. Autocomplete Testing Workflow

Test across these groups:

1. Leading input prefixes: `wire`, `wireless`.
2. Multi-token prefixes: `wireless noi`.
3. Mid/trailing token prefixes: `head`, `speaker`.
4. Reordered words: `noise wireless`.
5. Short prefixes: `wi`, to assess result volume and noise.
6. Tokens longer than `max_gram`.
7. Letter case, punctuation, and special characters.
8. Typos: `wirless`.
9. Status/category/tenant filters.
10. Data with multiple synonym inputs or varying completion weights.

Evaluate against an anonymized real query set. Verify whether the top K results match user intent rather than merely checking that the query returns at least one hit.

## 17. Practice Exercises

### Exercise 1 — Completion Prefix

Run the Completion Suggester with `wire`, `wireless`, and `head`. Observe the difference between the original input and alternate inputs.

**Expected outcome:** understand that prefixes match from the start of completion inputs.

### Exercise 2 — Completion Weight

Change weights on `p-001` and `p-002`, and re-run the same prefix.

**Expected outcome:** observe how weight impacts suggestion order.

### Exercise 3 — Fuzzy Completion

Run prefix `wirless` with and without `fuzzy`. Compare results and latency.

**Expected outcome:** understand the benefits and costs of typo tolerance.

### Exercise 4 — Edge N-gram

Run `match` on `title.edge` with `wire`, `noi`, and `head`. Compare leading tokens and mid-title tokens.

**Expected outcome:** observe that edge n-gram creates prefixes for every token.

### Exercise 5 — `max_gram`

Change `max_gram`, reindex the data, and test a query token longer than the limit.

**Expected outcome:** understand indexed prefix limits and fallback strategies.

### Exercise 6 — `search_as_you_type`

Run `multi_match` `bool_prefix` with `wireless noi`, then try `noise wireless`. Test `operator: and` and `or`.

**Expected outcome:** understand token matching, trailing prefix matching, and operator effects.

### Exercise 7 — Comparing Relevance

Run the same query set across all three strategies. Record the top 5 and judge whether results match user intent.

**Expected outcome:** choose a mechanism by top-K quality, not merely hit count.

### Exercise 8 — Filtering by Category and Status

Suggest only `active` products in the selected category. Test query filters with full-text search and `contexts` with completion.

**Expected outcome:** understand both context-limiting approaches and the role of authorization.

### Exercise 9 — Java Integration

Write an autocomplete service using the Java API Client for `search_as_you_type`; build a separate endpoint for the Completion Suggester.

**Expected outcome:** distinguish `suggest` responses from `hits` and map to clean DTOs.

## 18. Self-Check Questions

1. What kind of UX does the Completion Suggester fit?
2. At what stage does edge n-gram create prefixes?
3. Which subfields does `search_as_you_type` create automatically?
4. Why does the Completion Suggester match from the start of the input?
5. How can mid-title token prefixes be supported with the Completion Suggester?
6. Why does edge n-gram need separate index and search analyzers?
7. What do `min_gram` and `max_gram` control?
8. What role does `max_ngram_diff` play?
9. What happens when a query token exceeds `max_gram`?
10. Why can edge n-gram increase index size?
11. How does `multi_match` `bool_prefix` handle the final term?
12. How do shingle subfields improve relevance?
13. Why does `bool_prefix` not natively support `fuzziness`?
14. How does completion `weight` differ from a regular `popularity` field?
15. Does Context Suggester replace authorization?
16. When should you use Completion instead of `search_as_you_type`?
17. When is edge n-gram a better choice?
18. Which metrics should be measured when benchmarking autocomplete?
19. Why test both short prefixes and long tokens?
20. Why should suggestion APIs return dedicated DTOs?

## 19. Key Takeaways

**Completion Suggester** excels at suggestion lists starting with a prefix, offering alternate inputs, weights, fuzziness, and contexts. **Edge n-gram** generates prefix terms per token at index time, giving flexibility for mid-title tokens at higher index storage and indexing cost. **`search_as_you_type`** builds a root field alongside shingle/prefix subfields and is typically queried via `multi_match` `bool_prefix`, making it suitable for multi-word search while typing.

Choose based on real typing behavior, word-order needs, typo tolerance, contextual filtering, relevance, and operational cost. Test the same prefix suite on representative data, measure top-K quality and latency, and only then decide whether to maintain multiple autocomplete strategies side by side.
