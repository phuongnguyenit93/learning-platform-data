# Distinguishing Autocomplete, Spell Correction, and Query Suggestions

## 1. Three Needs Often Grouped Together as “Search Suggestions”

In a search box, users may expect three different types of assistance:

1. **Autocomplete (completion as you type):** the user has only typed part of a keyword, and the system proposes a product name, title, or phrase that can be selected immediately. For example, typing “tai nghe blu” prompts the UI to suggest “Tai nghe Bluetooth chống ồn”.
2. **Spell correction:** the user has entered a misspelled word or phrase, and the system suggests a likely correct spelling. For example, “tai nge bluetooth” can be suggested as “tai nghe bluetooth”.
3. **Query suggestions:** the system proposes complete search queries, usually based on popular queries, trends, categories, or curated editorial lists. For example, typing “tai nghe” causes the UI to suggest “tai nghe bluetooth chống ồn”, “tai nghe gaming không dây”, and “tai nghe cho học online”.

All three features can appear simultaneously in a single search box, but their goals and input data differ. If a single mechanism is used for all three, results often miss expectations: autocomplete does not automatically fix typos; a spell suggester does not know which queries are popular; a query suggestion does not necessarily return matching documents.

Elasticsearch provides multiple implementation options:

- Completion suggester for prefix-based autocomplete optimized for low latency.
- `search_as_you_type` field combined with `multi_match` `bool_prefix` for searching as you type, including prefix and infix matching.
- Term suggester to suggest replacement words by edit distance.
- Phrase suggester to rank corrections for an entire phrase based on n-gram statistics.
- An index of popular or curated queries using a `completion` field or `search_as_you_type` to suggest search queries.
- Fuzzy query to find documents containing similar terms, though this is a document retrieval query rather than an API for generating correction phrases.

This lesson belongs to the **Search Suggestions** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The content connects mapping, analyzers, the suggest API, Query DSL, relevance, query data, security, and Java/Spring Data Elasticsearch integration.

After this lesson, you will be able to:

1. Distinguish between autocomplete, spell correction, and query suggestions.
2. Choose between the completion suggester and `search_as_you_type` for each UX.
3. Design a `completion` field with `input`, `weight`, and `contexts`.
4. Use the term suggester and phrase suggester within their proper scopes.
5. Distinguish the suggest API from fuzzy queries and full-text search.
6. Build a query suggestion index from aggregated data.
7. Control ranking, duplicates, stale suggestions, and query quality.
8. Design suggestions for Vietnamese and multilingual data using appropriate analyzers.
9. Prevent leaking tenant data or sensitive queries.
10. Integrate, test, and measure the latency of a search suggestion endpoint.

**Design principle:** autocomplete completes what the user is typing; spell correction proposes a more likely spelling; query suggestions offer complete queries worth selecting. Choose your index, analyzer, and ranking signals according to that goal.

## 2. Overall Model of a Search Box

A search box can implement multiple suggestion branches:

~~~mermaid
flowchart TD
    A["User types text"] --> B["Normalize input"]
    B --> C["Autocomplete"]
    B --> D["Spell correction"]
    B --> E["Query suggestions"]
    C --> F["Completion / search_as_you_type"]
    D --> G["Term / phrase suggester"]
    E --> H["Query catalog + popularity"]
    F --> I["Merge, rank, and limit"]
    G --> I
    H --> I
    I --> J["Display suggestions"]
    J --> K["User selects or continues typing"]
    K --> L["Run main search query"]
~~~

These branches can run concurrently or conditionally:

- When the input is still too short, run only lightweight prefix autocomplete or do not suggest yet.
- When the input has enough characters, query completion/query catalog.
- When there are no results or signs of a typo, run spell suggestion.
- When the user selects a query suggestion, run the main search query with the complete query string.
- When the user keeps typing, debounce requests and cancel older requests if possible.

There is no need to run every suggester on every keystroke. Search suggestion is a high-frequency endpoint; its latency budget and shard count must be designed specifically for it.

## 3. Distinguishing the Three Feature Types

### 3.1. Autocomplete

Autocomplete returns content that can complete the prefix the user has entered.

Examples:

| Input | Suggestion |
|---|---|
| tai nghe blu | Tai nghe Bluetooth chống ồn |
| sam | Samsung Galaxy |
| lap top | Laptop văn phòng |
| spring da | Spring Data Elasticsearch |

Autocomplete typically draws data from:

- Product names.
- Article titles.
- Brand names.
- Place names.
- API or class names.
- Normalized phrases for the user to select.

Results can be specific documents or text strings. When suggesting product names, the UI usually needs an ID and metadata to open the product page. When suggesting search queries, the UI needs a query string that can be placed into the search box.

### 3.2. Spell Correction

Spell correction receives input that may be misspelled and proposes one or more corrections.

Examples:

| Misspelled input | Correction candidate |
|---|---|
| tai nge bluetooth | tai nghe bluetooth |
| elsticsearch | elasticsearch |
| wireles headphons | wireless headphones |
| spring data elstic | spring data elastic |

Spell correction should not automatically replace every unfamiliar word. Brand names, models, SKUs, proper names, and technical terms may not appear in a general dictionary yet still be valid.

The system should present candidates as “Did you mean …?” or use them as supporting signals depending on confidence. Do not silently rewrite queries that may be identifiers.

### 3.3. Query Suggestions

Query suggestion proposes complete queries that the user might not have thought of yet.

For example, when typing “tai nghe”:

- tai nghe bluetooth chống ồn
- tai nghe gaming không dây
- tai nghe cho học online
- tai nghe dưới 1 triệu

Data sources may include:

- Popular queries aggregated from search logs.
- Queries trending over time.
- Phrases curated or managed by merchandising.
- Queries scoped by category or page context.
- Queries linked to campaigns or prebuilt filters.

Query suggestions should optimize for quality and usefulness, not solely for frequency. A very popular query that is outdated, yields no results, or violates policies should not be suggested.

### 3.4. Comparison Table

| Criterion | Autocomplete | Spell correction | Query suggestions |
|---|---|---|---|
| Input | Incomplete prefix | Potentially misspelled word/phrase | Prefix of a complete query |
| Output | Document name or remainder of phrase | More accurately spelled candidate | Complete search query |
| Goal | Reduce typing effort | Recover user intent | Discover useful queries |
| Data | Document/title catalog | Terms and language statistics | Query catalog, popularity, editorial |
| Elasticsearch | `completion` or `search_as_you_type` | `term`/`phrase` suggester | `completion`/`search_as_you_type` on a query index |
| Ranking | Prefix match, weight, context | Edit distance, frequency, n-gram | Popularity, recency, conversion, quality |
| Risk | Overly broad or duplicate suggestions | Miscorrecting proper nouns | Suggesting sensitive or stale queries |

## 4. Autocomplete with Completion Suggester

### 4.1. When to Use Completion?

The completion suggester is designed for low-latency autocomplete. A `completion` field builds a dedicated search structure for indexed inputs. This structure supports fast prefix lookups but carries build and memory costs.

Suitable when:

- Instant suggestions are needed while the user types.
- The candidate list is relatively controlled.
- You want to assign a weight to each input.
- You want to filter or boost by category/geo context.
- You do not need to match a substring starting in the middle of an arbitrary token.

The completion suggester favors prefixes of the input. If you need matches starting in the middle of a title or flexible multi-token matching, consider `search_as_you_type`.

### 4.2. Mapping a Completion Field

Example product index:

~~~http
PUT products-suggest
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "product_suggest": {
        "type": "completion"
      }
    }
  }
}
~~~

The `product_suggest` field has type `completion`. It can store one input or multiple inputs for the same document.

### 4.3. Indexing a Candidate with Multiple Inputs

~~~http
PUT products-suggest/_doc/p-101?refresh=true
Content-Type: application/json

{
  "product_id": "p-101",
  "title": "Tai nghe Bluetooth chống ồn",
  "category": "audio",
  "product_suggest": {
    "input": [
      "Tai nghe Bluetooth chống ồn",
      "Tai nghe chống ồn",
      "Bluetooth noise cancelling headphones"
    ],
    "weight": 120
  }
}
~~~

Meaning:

- `input`: strings that can be completed.
- `weight`: numeric weight signal for ranking candidates.
- Multiple inputs enable suggestions from common aliases, short names, or multilingual names.

Do not index arbitrary variants indiscriminately. Inputs should be normalized, meaningful, and avoid bloating the completion structure.

### 4.4. Querying Completion

~~~http
POST products-suggest/_search
Content-Type: application/json

{
  "suggest": {
    "product-autocomplete": {
      "prefix": "tai nghe blu",
      "completion": {
        "field": "product_suggest",
        "size": 5,
        "skip_duplicates": true
      }
    }
  }
}
~~~

The response resides under `suggest.product-autocomplete`. Each option can contain the suggested text, score, and `_source` or metadata depending on configuration.

`skip_duplicates` helps avoid returning multiple options with identical text in the same result. If multiple documents share an input, determine which document should represent it and whether the UI needs distinct products or just a single suggested phrase.

### 4.5. Completion with Category Contexts

To suggest within a category, configure a context:

~~~http
PUT products-context-suggest
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "product_suggest": {
        "type": "completion",
        "contexts": [
          {
            "name": "category",
            "type": "category"
          }
        ]
      }
    }
  }
}
~~~

Index a candidate with context:

~~~http
PUT products-context-suggest/_doc/p-201?refresh=true
Content-Type: application/json

{
  "product_suggest": {
    "input": [
      "Tai nghe Bluetooth chống ồn"
    ],
    "weight": 100,
    "contexts": {
      "category": [
        "audio"
      ]
    }
  }
}
~~~

Query by context:

~~~http
POST products-context-suggest/_search
Content-Type: application/json

{
  "suggest": {
    "audio-products": {
      "prefix": "tai nghe blu",
      "completion": {
        "field": "product_suggest",
        "size": 5,
        "contexts": {
          "category": [
            "audio"
          ]
        }
      }
    }
  }
}
~~~

Contexts can filter or boost candidates. When a completion field is configured with contexts, the corresponding contexts must be provided at index and query time. Elasticsearch supports `category` and `geo` contexts; each completion field has a limit on the number of context mappings.

**Contexts do not replace authorization.** For multi-tenant data, the backend must enforce contexts and index scope from server-side identity. Never trust an arbitrary category/tenant sent by the client to decide data visibility.

### 4.6. Weight and Ranking

Weight helps prioritize candidates, for example:

| Candidate | Illustrative Weight | Reason |
|---|---:|---|
| Tai nghe Bluetooth chống ồn | 120 | Popular query, key product |
| Tai nghe gaming không dây | 90 | Steady demand |
| Tai nghe adapter hiếm | 10 | Rarely selected |

Weight is not a click probability or a normalized relevance score. Treat it as a ranking signal. If weight is too large, a candidate may appear ahead of others even when its prefix match or context is less appropriate.

Weight can be computed from aggregated signals such as click count, conversion, or editorial priority, then clamped to a range and updated in batches.

### 4.7. Completion Costs and Limits

The completion suggester uses an in-memory structure for fast lookup. This introduces trade-offs:

- Many inputs and variants increase index and memory footprint.
- Frequent updates can increase indexing and refresh costs.
- Overly large candidate lists make responses and UIs harder to use.
- Completion is not ideal for matching substrings at arbitrary positions.
- Duplicate inputs across multiple documents must be handled.

Limit the number of candidates, inputs per document, input length, and number of completion fields. Monitor heap, refresh latency, and search latency after adding completion fields.

## 5. Autocomplete with `search_as_you_type`

### 5.1. When Is `search_as_you_type` Suitable?

`search_as_you_type` is a text field type optimized for queries while the user is typing. Elasticsearch automatically creates subfields with shingle and prefix indexing to support:

- Prefix completion.
- Infix completion, i.e., matches starting at another position in the title.
- Multiple tokens typed in order or flexible order.
- Better relevance when tokens appear close together in order.

Unlike the completion suggester, `search_as_you_type` runs as a query returning document hits. It fits when the UI wants to show document results with title, image, price, or snippet.

### 5.2. Mapping

~~~http
PUT products-as-you-type
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "title_suggest": {
        "type": "search_as_you_type",
        "max_shingle_size": 3
      },
      "category": {
        "type": "keyword"
      }
    }
  }
}
~~~

`max_shingle_size` can range from 2 to 4; the default is 3. Larger values create additional subfields and can increase index size. The default is usually sufficient for autocomplete use cases.

If the same title is used for display and search, you can index the value into both `title` and `title_suggest`; the application must ensure both fields stay synchronized on updates.

### 5.3. `multi_match` `bool_prefix` Query

~~~http
POST products-as-you-type/_search
Content-Type: application/json

{
  "size": 5,
  "_source": [
    "product_id",
    "title",
    "category"
  ],
  "query": {
    "multi_match": {
      "query": "tai nghe blu",
      "type": "bool_prefix",
      "fields": [
        "title_suggest",
        "title_suggest._2gram",
        "title_suggest._3gram"
      ]
    }
  }
}
~~~

`bool_prefix` creates a `match_bool_prefix` query on each field and combines scores. The query can match terms in flexible order; documents where terms appear consecutively or in order within shingle subfields typically rank higher.

If strict phrase-prefix order is required, you can use `match_phrase_prefix` on the root field, though phrase-style queries can be more expensive than `bool_prefix`.

### 5.4. Completion or `search_as_you_type`?

| Requirement | Completion suggester | `search_as_you_type` |
|---|---|---|
| Fast prefix autocomplete | Very suitable | Suitable |
| Infix/middle-token matching | Not the primary goal | Supported |
| Returning document hits | Suggest options | Search hits |
| Per-input weight | Yes | Use query boost/field signals |
| Context filtering | Category/geo contexts | Standard query filters |
| Index structure | In-memory completion structure | Text/shingle/prefix subfields |
| Flexible phrase search | Not the primary goal | `bool_prefix`/phrase queries |
| Best fit | Small phrase candidates, instant autocomplete | Search-as-you-type over a catalog |

Both can be used together: the completion suggester for fast phrase suggestions and `search_as_you_type` to display products matching what is being typed.

## 6. Spell Correction with Term Suggester

### 6.1. How Does the Term Suggester Work?

The term suggester proposes replacement terms based on edit distance. The input is split into tokens by an analyzer; the suggester generates candidates for each token independently.

Example input:

~~~text
tai nge bluetooh
~~~

The term suggester may suggest:

- nge → nghe
- bluetooh → bluetooth

Key point: the term suggester processes each token individually and does not select an optimal full-sentence correction using whole-sentence context. Nor does it use the main `query` clause of the same search request to decide candidates.

Therefore, the term suggester is useful for finding similar words, but the application must decide whether and how to assemble candidates into a full query.

### 6.2. Term Suggester Query

Assuming `title` is an analyzed `text` field:

~~~http
POST products/_search
Content-Type: application/json

{
  "suggest": {
    "text": "tai nge bluetooth",
    "title-spelling": {
      "term": {
        "field": "title",
        "suggest_mode": "missing",
        "size": 3,
        "sort": "score"
      }
    }
  }
}
~~~

Important options:

- `field`: field containing terms to search for candidates.
- `analyzer`: analyzer applied to the suggest text; defaults to the field's search analyzer.
- `size`: maximum number of candidates per token.
- `suggest_mode`: `missing` only suggests for tokens absent from the index; `popular` prefers terms more frequent than the original token; `always` always searches for matching candidates.
- `sort`: `score` prioritizes similarity score first; `frequency` prioritizes document frequency first.

The term suggester is not a query that replaces hits. Correction options are returned under `suggest`, while `hits` still depend on `query` if the request includes one.

### 6.3. Edit Distance and Limits

Edit distance measures the number of character operations needed to turn one string into another, typically insertions, deletions, or substitutions. Candidates with smaller edit distance are closer to the input.

However, character distance does not equal user intent:

- “iphone” and “ipone” may be close.
- A single-character typo in a SKU or model code can become a completely different code.
- A proper name may resemble a common word without being an error.
- Short words often produce many noisy candidates.

Enforce minimum word length, candidate limits, and confidence thresholds. For identifiers, use dedicated exact/prefix matching and avoid general spell correction.

### 6.4. When to Use `suggest_mode`?

| Mode | Behavior | Suitable case |
|---|---|---|
| `missing` | Only suggest if the original token is absent from the index | Detecting clear misspellings |
| `popular` | Candidate must be more frequent than the original token | Preferring common spellings |
| `always` | Always find candidates by edit distance | Spell-check tools or UX that shows alternatives even when the token exists |

A token can exist in the index even when the user mistyped it into another valid word. `missing` will not suggest a replacement for that token. To handle this case, consider the phrase suggester, `always` mode, or controlled application logic.

## 7. Correcting Entire Phrases with Phrase Suggester

### 7.1. Why Is Phrase Suggester Different from Term Suggester?

The term suggester generates candidates independently for each token. The phrase suggester uses candidate generators together with an n-gram language model to rank the entire phrase. It can pick sensible candidate combinations based on co-occurrence frequency.

Example:

~~~text
noble prize
~~~

Term-level candidates may include “nobel” for “noble”. The phrase suggester evaluates the whole phrase and can rank “nobel prize” above other combinations.

The phrase suggester requires an appropriate field mapping/index, typically using shingles (bigrams/trigrams) to supply n-gram statistics.

### 7.2. Creating a Trigram Analyzer

~~~http
PUT spelling-products
Content-Type: application/json

{
  "settings": {
    "analysis": {
      "filter": {
        "suggest_shingle": {
          "type": "shingle",
          "min_shingle_size": 2,
          "max_shingle_size": 3
        }
      },
      "analyzer": {
        "trigram": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "suggest_shingle"
          ]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "trigram": {
            "type": "text",
            "analyzer": "trigram"
          }
        }
      }
    }
  }
}
~~~

The `title.trigram` field is analyzed into shingles for use by the phrase suggester. For multilingual or Vietnamese data, test the analyzer carefully; the `standard` tokenizer does not automatically apply all Vietnamese word segmentation rules.

### 7.3. Phrase Suggester Request

~~~http
POST spelling-products/_search
Content-Type: application/json

{
  "suggest": {
    "text": "tai nge bluetooth",
    "phrase-correction": {
      "phrase": {
        "field": "title.trigram",
        "size": 3,
        "gram_size": 3,
        "direct_generator": [
          {
            "field": "title.trigram",
            "suggest_mode": "always"
          }
        ],
        "highlight": {
          "pre_tag": "<em>",
          "post_tag": "</em>"
        }
      }
    }
  }
}
~~~

The phrase suggester returns candidates for the entire phrase with a model-based score. `highlight` marks the parts that were changed.

### 7.4. Important Parameters

| Parameter | Meaning |
|---|---|
| `field` | Field containing n-gram statistics |
| `gram_size` | Maximum n-gram size; Elasticsearch can infer it from a shingle analyzer |
| `size` | Number of candidate phrases returned |
| `direct_generator` | Candidate source for each token |
| `confidence` | Threshold relative to the input phrase's score |
| `max_errors` | Number/percentage of tokens allowed to be considered errors in a candidate |
| `real_word_error_likelihood` | Likelihood that a real word is still a spelling error |
| `smoothing` | N-gram probability smoothing model |
| `highlight` | Marks parts of the candidate that differ from the input |

Do not raise `max_errors` or `size` too high just to fetch more candidates. Many candidates can slow down the suggest phase and produce less relevant choices. Start with a small `size` and measure on real queries.

### 7.5. Smoothing Models

The phrase suggester supports smoothing models to combine n-gram statistics:

- **`stupid_backoff`:** when a higher-order n-gram lacks statistics, backs off to a lower order with a discount factor.
- **`laplace`:** adds a constant to counts to avoid zero probabilities.
- **`linear_interpolation`:** combines unigram, bigram, and trigram using user-supplied weights.

There is no single best smoothing model for every corpus. Evaluate using a query set with ground truth, especially for product names, domain terminology, and languages with complex word segmentation.

## 8. Fuzzy Query Is Not Spell Suggestion

A fuzzy query uses edit distance to expand terms and find documents with similar terms. It can make searches typo-tolerant, but it does not necessarily return a candidate phrase to display as “Did you mean…?”.

Example:

~~~http
POST products/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "title": {
        "query": "tai nge bluetooth",
        "fuzziness": "AUTO",
        "prefix_length": 1,
        "max_expansions": 25
      }
    }
  }
}
~~~

Differences:

- Fuzzy query returns document hits.
- Term/phrase suggesters return candidate corrections in the `suggest` response.
- Autocomplete returns candidates starting with a prefix.
- Query suggestions return curated or selected queries from a query catalog.

Fuzzy matching can serve as a fallback when search returns no results, but it should not be enabled broadly across every field without measuring term expansions, latency, and quality. With `bool_prefix` search-as-you-type, `fuzziness` does not apply to the prefix query generated from the last token; only preceding term queries can accept `fuzziness`.

## 9. Query Suggestions from Popular Queries

### 9.1. Why Maintain a Dedicated Query Catalog?

A query suggestion index stores normalized and evaluated queries. Example document:

~~~json
{
  "query_id": "q-001",
  "query_text": "tai nghe bluetooth chống ồn",
  "normalized_query": "tai nghe bluetooth chống ồn",
  "popularity": 1200,
  "last_seen_at": "2026-11-28T10:00:00Z",
  "category": "audio",
  "active": true
}
~~~

From search logs, a pipeline can:

1. Remove empty, overly short, or meaningless queries.
2. Normalize letter case, whitespace, and Unicode.
3. Group equivalent variants according to appropriate rules.
4. Aggregate frequencies over a time window.
5. Compute click, conversion, or success rate signals.
6. Filter out stale queries, spam, sensitive data, or policy violations.
7. Index eligible candidates into the suggestions index.

Never index raw search logs verbatim into a completion field. Search logs may contain emails, phone numbers, personal information, sensitive questions, or tenant data. Only use data filtered and aggregated in compliance with privacy and retention policies.

### 9.2. Query Catalog Mapping

~~~http
PUT query-suggestions
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "query_id": {
        "type": "keyword"
      },
      "query_text": {
        "type": "text"
      },
      "normalized_query": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "popularity": {
        "type": "long"
      },
      "last_seen_at": {
        "type": "date"
      },
      "query_suggest": {
        "type": "completion"
      },
      "active": {
        "type": "boolean"
      }
    }
  }
}
~~~

### 9.3. Indexing a Query Suggestion with Weight

~~~http
PUT query-suggestions/_doc/q-001?refresh=true
Content-Type: application/json

{
  "query_id": "q-001",
  "query_text": "tai nghe bluetooth chống ồn",
  "normalized_query": "tai nghe bluetooth chống ồn",
  "category": "audio",
  "popularity": 1200,
  "last_seen_at": "2026-11-28T10:00:00Z",
  "active": true,
  "query_suggest": {
    "input": [
      "tai nghe bluetooth chống ồn"
    ],
    "weight": 120
  }
}
~~~

Weight can be computed from popularity, recency, and business quality. For instance, log-transform click counts to dampen dominant queries, then clamp to an integer range suitable for completion weight.

Do not rank solely by raw frequency: a high-frequency query with no clicks or conversions may be a low-quality query.

### 9.4. Querying Phrase Suggestions

~~~http
POST query-suggestions/_search
Content-Type: application/json

{
  "suggest": {
    "popular-queries": {
      "prefix": "tai nghe",
      "completion": {
        "field": "query_suggest",
        "size": 6,
        "skip_duplicates": true
      }
    }
  }
}
~~~

The response returns complete queries. When the user selects an option, the frontend sends the normalized query to the main search endpoint. The backend still enforces tenant scope, authorization, filters, and query policies; never treat a suggestion option as an access grant.

### 9.5. Category-Scoped Suggestions

If the query catalog has a category context, results can be filtered or boosted by the current page. For example, a user on the audio page prioritizes audio queries.

However:

- Category context is a suggestion signal, not access control.
- Tenant scope must be determined by the backend.
- Candidates with no remaining matching products/results should have their weight reduced or be removed from the index.
- Query suggestions need an expiration or freshness policy to avoid displaying outdated phrases.

## 10. Combining Autocomplete, Spell Correction, and Query Suggestions

### 10.1. Phased Execution

A sensible strategy:

| Input state | Action |
|---|---|
| 0–1 characters | Do not call, or show only permitted personal history |
| Sufficient prefix length | Completion or `search_as_you_type` |
| Popular candidates exist | Add query suggestions |
| No results | Run term/phrase suggestion |
| High-confidence correction candidate | Show “Did you mean…” |
| User selects suggestion | Run main search |

Character thresholds must suit the language. In Vietnamese, users may type syllables with or without diacritics; do not hardcode a threshold without UX testing.

### 10.2. Combining in One Search API Request

The Search API can contain both `query` and `suggest`:

~~~http
POST products/_search
Content-Type: application/json

{
  "size": 5,
  "query": {
    "match": {
      "title": "tai nge bluetooth"
    }
  },
  "suggest": {
    "spelling": {
      "text": "tai nge bluetooth",
      "phrase": {
        "field": "title.trigram",
        "size": 2,
        "direct_generator": [
          {
            "field": "title.trigram",
            "suggest_mode": "always"
          }
        ]
      }
    }
  }
}
~~~

The response has two independent sections:

- `hits`: documents matching the query.
- `suggest.spelling`: phrase correction candidates.

You can run autocomplete on one index and spelling on another if the architecture requires it; in that case, consider fan-out, latency, and consistency. If suggesting across multiple indices in the same request, fields used by the suggester should have compatible analysis chains.

### 10.3. Do Not Blindly Merge All Candidates

A candidate may come from multiple branches:

- Product autocomplete returns a product name.
- Query catalog returns a popular query.
- Phrase suggester returns a spelling correction.

If texts are identical, they can be deduplicated in display while preserving suggestion type and source metadata. Otherwise, the UI could present a query as if it were a product name.

An application response can be normalized as:

~~~json
{
  "suggestions": [
    {
      "text": "Tai nghe Bluetooth chống ồn",
      "type": "product",
      "target_id": "p-101",
      "source": "completion"
    },
    {
      "text": "tai nghe bluetooth chống ồn",
      "type": "query",
      "target_id": "q-001",
      "source": "query_catalog"
    },
    {
      "text": "tai nghe bluetooth",
      "type": "correction",
      "target_id": null,
      "source": "phrase_suggester"
    }
  ]
}
~~~

This is an application response contract, not Elasticsearch's default response.

## 11. Analyzers and Vietnamese

### 11.1. Same Input, Different Analyzers Can Yield Different Results

Autocomplete, term suggester, and phrase suggester depend on how text is tokenized. For Vietnamese:

- Many compound words consist of multiple space-separated syllables.
- Brand names, models, and technical terms may mix letters and digits.
- Users may type with or without diacritics.
- Letter casing and Unicode normalization can create variants.
- The `standard` analyzer does not automatically perform full Vietnamese word segmentation.

Verify the analyzer using the Analyze API before indexing a large corpus:

~~~http
POST products/_analyze
Content-Type: application/json

{
  "field": "title",
  "text": "Tai nghe Bluetooth chống ồn"
}
~~~

Inspect tokens, offsets, and positions to see which units the term suggester operates on. If using a Vietnamese analysis plugin or custom analyzer, test both index-time and search-time behavior, including diacritic and non-diacritic queries.

### 11.2. Diacritic-Free Normalization

If the product needs to support users typing without diacritics, consider adding a separate normalized/folded field using `asciifolding` or an appropriate transliteration step. Do not assume all Vietnamese characters and tone marks are handled perfectly by a single simple filter; test characters `ă`, `â`, `đ`, `ê`, `ô`, `ơ`, `ư` and tone marks.

Keep the original field for display. The normalized field is only for matching; never return a stripped string in place of the real title.

### 11.3. Do Not Lose Token Meaning in the Phrase Suggester

The phrase suggester relies on n-gram statistics. If the analyzer creates shingles over unsuitable tokens, candidate phrases may be wrong even with low edit distance.

Especially for product names and terminology:

- Preserve model codes when needed.
- Do not strip stopwords if they are meaningful in names.
- Do not merge tokens across field boundaries.
- Evaluate candidates using real queries and a labeled true/false test set.
- Maintain a do-not-autocorrect list for SKUs, models, and brands.

## 12. Ranking and Suggestion Quality

### 12.1. Ranking Signals for Autocomplete

You can combine:

- Prefix match quality.
- Completion weight.
- Category context.
- Popularity.
- Product availability.
- Editorial priority.
- Freshness.

Do not let popularity overwhelm prefix relevance. A popular candidate that does not match what the user typed creates a poor UX.

### 12.2. Ranking Signals for Query Suggestions

An illustrative application formula:

~~~text
query_quality =
    log(1 + qualified_search_count)
    × click_through_factor
    × conversion_factor
    × freshness_factor
~~~

This is an illustrative business scoring formula, not a built-in Elasticsearch algorithm. Normalize and clamp each signal to prevent rare queries with accidental conversions from dominating top positions.

Track:

- Suggest impressions.
- Suggest selection/click-through.
- Search success rate.
- Conversion or downstream task completion.
- No-result rate.
- Query reformulation rate.
- Latency p50/p95/p99.

### 12.3. Confidence for Spell Correction

The first candidate is not always right. You can use:

- Phrase suggester confidence.
- Score gap between the top candidate and subsequent candidates.
- Term frequency.
- Whether the original query has results.
- Whether the corrected query yields good results.
- A protected list of proper nouns/do-not-correct terms.

If confidence is low, show the candidate as an option. If confidence is high and the original query has zero results, suggest it more prominently. Do not silently rewrite the query if doing so might cause confusion.

## 13. Security and Governance of Suggestion Data

### 13.1. Query Logs Can Contain Sensitive Data

Never feed raw search logs into the suggestion catalog without controls. The pipeline must:

- Remove or mask PII such as emails, phone numbers, addresses, and identifiers.
- Exclude queries containing confidential information or tenant data.
- Enforce retention and deletion policies.
- Aggregate frequencies before indexing.
- Require a minimum threshold of distinct users/sessions before a query becomes public.
- Review or blocklist candidates per policy.
- Remove expired or no longer relevant candidates.

### 13.2. Tenant Isolation

Completion contexts can support filtering/boosting by category or geo, but they are not a security boundary. For tenant-specific suggestion data:

- Use per-tenant indices/aliases or appropriate server-side filters.
- Never allow clients to supply their own tenant context.
- Verify permissions before querying suggestions.
- Never put personal queries into a global catalog.
- Test cross-tenant isolation with fixture data.

### 13.3. Abuse and Spam

Malicious actors may repeatedly issue queries to inflate popularity or pollute suggestions. Implement:

- Rate limiting on log ingestion sources.
- Bot traffic filtering.
- Deduplication by normalized query.
- Per-user/session contribution caps.
- Moderation for inappropriate query content.
- Fast candidate kill-switch/disable capability.
- Monitoring for spikes in weight and candidate counts.

## 14. REST Lab: Autocomplete, Spell Correction, and Query Suggestions

This lab uses an isolated index with synthetic data. You need an HTTPS Elasticsearch endpoint and an API key with permissions to create indices, write documents, and search.

### 14.1. Setup

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_search_suggestions_001"
~~~

Do not commit API keys or expose secrets in URLs/logs. If an index with the same name already exists, choose another lab name; do not delete data whose ownership is unclear.

### 14.2. Creating Mapping and Analyzers

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "analysis": {
        "filter": {
          "suggest_shingle": {
            "type": "shingle",
            "min_shingle_size": 2,
            "max_shingle_size": 3
          }
        },
        "analyzer": {
          "trigram": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": ["lowercase", "suggest_shingle"]
          }
        }
      }
    },
    "mappings": {
      "properties": {
        "product_id": { "type": "keyword" },
        "title": {
          "type": "text",
          "fields": {
            "trigram": {
              "type": "text",
              "analyzer": "trigram"
            }
          }
        },
        "title_suggest": {
          "type": "search_as_you_type"
        },
        "category": { "type": "keyword" },
        "product_suggest": {
          "type": "completion",
          "contexts": [
            {
              "name": "category",
              "type": "category"
            }
          ]
        },
        "query_text": { "type": "text" },
        "query_suggest": { "type": "completion" },
        "query_weight": { "type": "integer" }
      }
    }
  }'
~~~

### 14.3. Indexing Product Candidates

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_bulk?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @- <<'NDJSON'
{"index":{"_id":"p-001"}}
{"product_id":"p-001","title":"Tai nghe Bluetooth chống ồn","title_suggest":"Tai nghe Bluetooth chống ồn","category":"audio","product_suggest":{"input":["Tai nghe Bluetooth chống ồn","Tai nghe chống ồn"],"weight":120,"contexts":{"category":["audio"]}}}
{"index":{"_id":"p-002"}}
{"product_id":"p-002","title":"Tai nghe Bluetooth thể thao","title_suggest":"Tai nghe Bluetooth thể thao","category":"audio","product_suggest":{"input":["Tai nghe Bluetooth thể thao"],"weight":90,"contexts":{"category":["audio"]}}}
{"index":{"_id":"p-003"}}
{"product_id":"p-003","title":"Tai nghe gaming không dây","title_suggest":"Tai nghe gaming không dây","category":"gaming","product_suggest":{"input":["Tai nghe gaming không dây"],"weight":100,"contexts":{"category":["gaming"]}}}
{"index":{"_id":"p-004"}}
{"product_id":"p-004","title":"Loa Bluetooth mini","title_suggest":"Loa Bluetooth mini","category":"audio","product_suggest":{"input":["Loa Bluetooth mini"],"weight":80,"contexts":{"category":["audio"]}}}
{"index":{"_id":"q-001"}}
{"query_text":"tai nghe bluetooth chống ồn","query_suggest":{"input":["tai nghe bluetooth chống ồn"],"weight":120},"query_weight":120}
{"index":{"_id":"q-002"}}
{"query_text":"tai nghe gaming không dây","query_suggest":{"input":["tai nghe gaming không dây"],"weight":100},"query_weight":100}
{"index":{"_id":"q-003"}}
{"query_text":"tai nghe bluetooth thể thao","query_suggest":{"input":["tai nghe bluetooth thể thao"],"weight":90},"query_weight":90}
NDJSON
~~~

The bulk response must report no errors. The first four documents are product candidates; the next three are query suggestions. The lab mixes them in one index to demonstrate independent fields; in production, separate the product catalog and query suggestion index to manage lifecycles, permissions, and refresh independently.

### 14.4. Autocomplete with Completion Suggester

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "suggest": {
      "product-autocomplete": {
        "prefix": "tai nghe blu",
        "completion": {
          "field": "product_suggest",
          "size": 5,
          "skip_duplicates": true,
          "contexts": {
            "category": ["audio"]
          }
        }
      }
    }
  }'
~~~

Expected audio candidates include “Tai nghe Bluetooth chống ồn” and “Tai nghe Bluetooth thể thao”. Gaming candidates are excluded from the `audio` context. Higher weights can be prioritized when multiple candidates match.

### 14.5. Autocomplete with `search_as_you_type`

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 5,
    "_source": ["product_id", "title", "category"],
    "query": {
      "multi_match": {
        "query": "tai nghe blu",
        "type": "bool_prefix",
        "fields": [
          "title_suggest",
          "title_suggest._2gram",
          "title_suggest._3gram"
        ]
      }
    }
  }'
~~~

Expected product hits related to Bluetooth headphones are prioritized. Because this runs a search hit query on a lab index mixing query documents, production systems should use separate indices or filter by document type.

### 14.6. Query Suggestions from the Query Catalog

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "suggest": {
      "popular-queries": {
        "prefix": "tai nghe",
        "completion": {
          "field": "query_suggest",
          "size": 5,
          "skip_duplicates": true
        }
      }
    }
  }'
~~~

Expected queries starting with “tai nghe” are suggested by weight: noise-cancelling, gaming, and sports. The completion response contains only query candidates; the backend can extract the normalized query and invoke the main search endpoint when selected.

### 14.7. Term Suggester

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "suggest": {
      "text": "tai nge bluetooth",
      "term-correction": {
        "term": {
          "field": "title",
          "suggest_mode": "missing",
          "size": 3,
          "sort": "score"
        }
      }
    }
  }'
~~~

Inspect options per token. With a small corpus, candidates might not appear if term frequency or edit distance is insufficient; expand fixture data and check the analyzer before concluding the suggester does not work.

### 14.8. Phrase Suggester

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "suggest": {
      "text": "tai nge bluetooth",
      "phrase-correction": {
        "phrase": {
          "field": "title.trigram",
          "size": 3,
          "gram_size": 3,
          "direct_generator": [
            {
              "field": "title.trigram",
              "suggest_mode": "always"
            }
          ],
          "highlight": {
            "pre_tag": "<em>",
            "post_tag": "</em>"
          }
        }
      }
    }
  }'
~~~

Expected candidate phrases close to “tai nghe bluetooth”. Scores and ordering depend on actual n-gram statistics; do not hardcode absolute scores.

### 14.9. Fuzzy Query for Comparison

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 5,
    "_source": ["product_id", "title"],
    "query": {
      "match": {
        "title": {
          "query": "tai nge bluetooth",
          "fuzziness": "AUTO",
          "prefix_length": 1,
          "max_expansions": 25
        }
      }
    }
  }'
~~~

This request finds documents matching fuzzy-expanded terms. It does not return a correction phrase in the `suggest` section. Compare `hits` with `phrase-correction` options to see how the two APIs serve different purposes.

### 14.10. Checking the Analyzer

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "field": "title",
    "text": "Tai nghe Bluetooth chống ồn"
  }'
~~~

Check the token stream and positions. If using a custom Vietnamese analyzer, swap the corresponding field/analyzer and compare diacritic and non-diacritic inputs.

### 14.11. Cleaning Up the Lab Index

Run only when you confirm the index was created by you and is no longer needed:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

This command deletes the entire lab index. Do not run it on production or shared indices.

## 15. Java and Spring Data Elasticsearch Integration

### 15.1. Separating the Suggestion Endpoint from the Main Search Endpoint

A suggestion API typically needs low latency and a compact payload:

~~~text
GET /api/search/suggestions?q=tai%20nghe
~~~

The backend can perform:

1. User authentication and tenant/security context extraction.
2. Input normalization and length limits.
3. Autocomplete/query suggestion branch selection.
4. Conditional spell correction only when criteria are met.
5. Candidate merging, deduplication, and top-N limiting.
6. Returning a normalized response DTO.

The main search endpoint handles filters, pagination, ranking, and document retrieval after the user chooses a suggestion or submits a query.

### 15.2. Suggestion DTOs

~~~java
public enum SuggestionType {
    PRODUCT,
    QUERY,
    CORRECTION
}

public record SearchSuggestion(
    String text,
    SuggestionType type,
    String targetId,
    String source,
    double score
) {}

public record SuggestionResponse(
    String normalizedInput,
    List<SearchSuggestion> suggestions,
    boolean spellingCorrectionAvailable
) {}
~~~

These DTOs are an illustrative application contract. Do not return raw internal Elasticsearch responses if the frontend does not need them.

### 15.3. Orchestrating the Branches

Pseudocode:

~~~java
public SuggestionResponse suggest(
    String rawInput,
    SearchContext context
) {
    String input = normalize(rawInput);

    validateLength(input);

    var products = productAutocomplete(input, context);
    var queries = querySuggestions(input, context);

    var corrections = shouldCheckSpelling(input)
        ? phraseCorrections(input, context)
        : List.<SearchSuggestion>of();

    var merged = mergeAndDeduplicate(
        products,
        queries,
        corrections
    );

    return new SuggestionResponse(
        input,
        limit(merged, 8),
        !corrections.isEmpty()
    );
}
~~~

This pseudocode describes orchestration, not a complete implementation. Calls to Elasticsearch require dedicated timeouts, concurrency limits, and metrics.

### 15.4. Spring Data Elasticsearch and Java API Client

Spring Data Elasticsearch provides abstractions for repositories, queries, and `SearchHits`. The completion suggester and suggest API may require native queries or API builders depending on the version in use. If the abstraction cannot express the full suggest section, use the Elasticsearch Java API Client directly inside a dedicated repository adapter or service.

Verify:

- Compatibility between Spring Data and Elasticsearch Java API Client versions.
- Completion field mapping and contexts.
- Prefix and size.
- `suggest` response parsing.
- Term/phrase suggester field and analyzer.
- Timeouts, shard failures, and latency.
- Tenant context created on the backend.
- DTOs not leaking query logs or sensitive metadata.

Do not assume a repository method like `findByTitleContaining` automatically implements completion suggester or phrase correction.

### 15.5. Caching

Suggestions are often called repeatedly with identical prefixes. Short-lived caching can key on:

- Normalized input.
- Tenant/context.
- Locale/language.
- Suggestion type.
- Index/catalog version.

Never cache tenant-specific results under a key lacking the tenant ID. When the query catalog or product catalog changes, use invalidation/versioning or a short TTL. Do not allow caches to keep serving disabled candidates.

## 16. Performance and Operations

### 16.1. Debounce and Minimum Input Length

The frontend should debounce keystrokes to avoid firing a request on every single character in all cases. For example, wait a short interval after the last keystroke while maintaining a responsive feel.

Minimum input length should fit the language and data type. With a one-character prefix, candidates can be overly broad. For product codes, fewer characters may be needed than for natural-language queries.

### 16.2. Limiting Size and Fan-Out

- Keep completion `size` small, typically a few candidates.
- `search_as_you_type` should return only a few hits and display fields.
- Call term/phrase suggesters only when the input is long enough or search yields no results.
- Limit the number of participating indices and shards.
- Avoid running multiple phrase suggesters with large sizes on every keystroke.
- Cancel older requests when new input has been sent.

### 16.3. Completion Memory and Indexing Cost

Completion fields use an in-memory structure for lookup. Monitor:

- Heap pressure.
- Number of inputs per document.
- Number of suggestion documents.
- Refresh/indexing latency.
- Suggest latency p95/p99.
- Duplicate rate and candidate count.

Do not add a `completion` field to every text field. Create them only on fields serving a specific autocomplete UX.

### 16.4. Query Catalog Freshness

Log-based query suggestions require periodic updates:

- Short windows to detect emerging trends.
- Long windows to avoid excessive oscillation.
- Decay weight when a query has not been selected for a while.
- Disable candidates with no remaining products or results.
- Maintain curated candidates independently of popularity if needed.

### 16.5. Monitoring Quality

| Metric | Meaning |
|---|---|
| Suggest latency p50/p95/p99 | Speed of autocomplete |
| Suggest requests/sec | Keystroke-driven load |
| Empty suggestion rate | Proportion with no candidates |
| Suggest click-through rate | Proportion of users selecting a suggestion |
| Search success rate | Whether selected queries produce useful results |
| Correction acceptance rate | Whether users select the suggested correction |
| Correction rejection rate | Incorrect or irrelevant correction candidates |
| Duplicate rate | Repeated suggestions |
| No-result rate after suggestion | Whether suggestions lead to empty search results |
| Candidate freshness | Proportion of stale candidates |
| Heap/refresh metrics | Cost of completion structures |

Do not optimize click-through rate in isolation. A curiosity-inducing suggestion may have high CTR without helping the user complete their task.

## 17. Common Pitfalls

| Symptom | Possible cause | Fix |
|---|---|---|
| Completion returns no candidates | Field not mapped as `completion` or prefix mismatch | Check mapping, indexed inputs, and prefix |
| Candidate from wrong category | Missing context or wrong query context | Check context at index and suggest time |
| Duplicate candidates | Multiple documents share the same input | Use `skip_duplicates` or curate the catalog |
| Completion misses middle substrings | Prefix suggester used for infix matching | Use `search_as_you_type` |
| `search_as_you_type` index grows rapidly | Many shingle subfields | Keep `max_shingle_size` to what is needed |
| Term suggester fixes individual words into an awkward sentence | Term suggester does not rank phrases | Use phrase suggester or application logic |
| Phrase suggester returns no candidates | Missing shingle field or corpus too small | Check analyzer, `gram_size`, and data |
| Fuzzy query returns hits but no correction | Fuzzy query is a document search query | Use term/phrase suggester |
| Model names get miscorrected | Spell correction unaware of identifiers | Protect identifier fields/tokens; use exact matching |
| Inconsistent Vietnamese diacritic/non-diacritic suggestions | Unsuitable analyzer/normalization | Test with Analyze API and normalized fields |
| Stale query suggestions | Query catalog not updated | Use freshness windows and disable stale candidates |
| Sensitive queries appear in suggestions | Raw logs indexed unfiltered | Aggregate, redact, apply retention, and moderate |
| Cross-tenant suggestion leaks | Context treated as authorization | Enforce scope in backend or separate indices |
| Slow suggest endpoint | Running all suggesters on every keystroke | Stage execution, limit size, and reduce fan-out |
| Popular queries overshadow prefix relevance | Weight too high | Clamp weights and evaluate prefix relevance |
| Users see poor corrections | Candidate score does not reflect intent | Suggest only above high confidence; allow skipping |

### 17.1. Diagnostic Sequence

1. Identify whether the issue is autocomplete, correction, or query suggestion.
2. Check field mapping and indexed candidate data.
3. Use the Analyze API to confirm tokenization.
4. Check prefix, analyzer, completion contexts, and `size`.
5. For phrase suggester, verify the shingle field, `gram_size`, and corpus.
6. Compare candidates against a labeled true/false query set.
7. Read the `suggest` response separately from `hits`.
8. Check tenant isolation, privacy, and candidate freshness.
9. Measure latency, heap, and request rate per keystroke.
10. Reduce fan-out or move correction branches to a fallback if needed.

## 18. Self-Check Exercises

1. How does autocomplete differ from query suggestion in its output goal?
2. Why is the completion suggester not a spell-correction tool?
3. How does a `completion` field store `input` and `weight`?
4. When is `search_as_you_type` more suitable than the completion suggester?
5. What is the effect of `bool_prefix` combining the root field and shingle subfields?
6. At what level does the term suggester propose candidates?
7. Why can the term suggester fail to pick the optimal full-sentence correction?
8. What does the phrase suggester use shingle/n-gram statistics for?
9. How do `suggest_mode` values `missing`, `popular`, and `always` differ?
10. How does a fuzzy query differ from the phrase suggester?
11. Why should query suggestions have a separate index/catalog?
12. What pitfall must be avoided when computing weights from popularity and recency?
13. How do you prevent sensitive queries from search logs from appearing as suggestions?
14. Why do completion contexts not replace tenant authorization?
15. For Vietnamese, what should be verified before using term/phrase suggesters?
16. Design an API returning product autocomplete, query suggestions, and corrections as three distinct types.
17. When should the phrase suggester be called to avoid increasing latency on every keystroke?
18. Propose metrics for measuring suggestion quality beyond click-through rate.

## 19. Production Readiness Checklist

- [ ] Clarified whether the endpoint serves autocomplete, spell correction, or query suggestions.
- [ ] Selected `completion` or `search_as_you_type` based on prefix/infix needs and UX.
- [ ] Completion fields contain only normalized, meaningful inputs.
- [ ] Weights are computed, clamped, and tested.
- [ ] Context mappings are supplied at both index and query time.
- [ ] Contexts are not used in place of authorization.
- [ ] `search_as_you_type` fields use an appropriate `max_shingle_size`.
- [ ] `bool_prefix` queries target root and shingle subfields matching the mapping.
- [ ] Term suggester uses an appropriate analyzer and field.
- [ ] Phrase suggester has a shingle field and a corpus with sufficient statistics.
- [ ] Fuzzy queries are not confused with correction suggestions.
- [ ] Query catalog is deduplicated and refreshed for freshness.
- [ ] Search logs are scrubbed of PII and sensitive data prior to indexing.
- [ ] Tenant isolation is tested.
- [ ] Proper nouns, SKUs, and model codes have a no-autocorrect policy.
- [ ] Sample query set and true/false candidate labels exist.
- [ ] Responses distinguish product, query, and correction suggestions.
- [ ] Debounce, minimum input length, timeouts, and cancellation are designed.
- [ ] Suggest `size` is small and shard fan-out is bounded.
- [ ] Heap, refresh latency, and suggest latency are monitored.
- [ ] Mechanism exists to disable stale or inappropriate candidates.

## 20. Official References

- [Elasticsearch — Suggester examples](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters): term, phrase, completion suggesters, options, and responses.
- [Elasticsearch — Completion field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/completion): completion mapping, `input`, `weight`, `contexts`, and limits.
- [Elasticsearch — Search-as-you-type field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-as-you-type): subfields, shingles, prefix, and `bool_prefix` query.
- [Elasticsearch — Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query): `bool_prefix` and combining fields.
- [Elasticsearch — Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query): `fuzziness` and match options.
- [Elasticsearch — Match phrase query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query-phrase): phrase matching and analyzers.
- [Elasticsearch — Analyzer mapping parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/analyzer): index/search analyzers.
- [Elasticsearch — Search UI autocomplete configuration](https://www.elastic.co/docs/reference/search-ui/api-core-configuration): autocomplete UX and query suggestion examples.

**Takeaway:** `completion` and `search_as_you_type` help complete inputs; term and phrase suggesters propose corrections; a query catalog provides popular or curated queries. Choose the right mechanism, verify analyzers, limit candidates, protect query data, and evaluate quality using real search behavior.
