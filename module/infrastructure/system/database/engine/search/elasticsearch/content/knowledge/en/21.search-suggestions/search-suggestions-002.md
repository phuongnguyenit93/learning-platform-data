# Completion Suggester and Data Structures for Suggestions

## Lesson Objectives

In the **Search Suggestions** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, search interfaces often need to display choices as soon as a user types part of a keyword. For example, when a user types `elas`, the application can suggest “Elasticsearch”, “Elasticsearch Guide”, or “Elastic Stack” before they submit the full query.

Elasticsearch provides the **Completion Suggester** for prefix-based autocomplete. It uses a specialized data structure built when indexing suggestions to return matching completions quickly.

After this lesson, you will be able to:

1. Explain the Completion Suggester and when to use prefix-based autocomplete.
2. Declare a `completion` field in a mapping.
3. Design `input`, `weight`, and metadata for each suggestion.
4. Understand the role of the Finite State Transducer (FST) in completion data structures.
5. Send suggest requests using `prefix` and read options from the response.
6. Rank suggestions by `weight`, limit result counts, and handle duplicate suggestions.
7. Use category contexts and geo contexts to filter suggestions by context.
8. Configure analyzers, fuzzy completion, and input limits.
9. Distinguish the Completion Suggester from edge n-gram, `search_as_you_type`, and phrase/term suggesters.
10. Design indices, update data, and integrate suggestions in Java/Spring Data Elasticsearch.

Examples use the Elasticsearch REST API in Kibana Dev Tools. The Completion Suggester is a specialized autocomplete mechanism; syntax and some options may vary across Elasticsearch versions. Verify against the target cluster before deploying.

## 1. Autocomplete and the Completion Suggester

### 1.1. The Search Experience While Typing

A search box can operate in two steps:

1. As the user types character by character, the UI sends the prefix to the suggestion API.
2. When the user selects a suggestion or presses Enter, the application runs the full search query.

Example flow:

```text
User types: "elas"

Suggestions:
1. Elasticsearch
2. Elasticsearch Guide
3. Elastic Stack
4. Elastic Cloud
5. Elasticsearch in Action
```

Suggestions help users discover available choices and reduce typing effort. They can be backed by product catalogs, people's names, places, article titles, commands, or technical terms.

### 1.2. What Is Prefix Completion?

A prefix is the beginning of an analyzed string. If the input is `elasticsearch guide`, prefixes can start with:

- `e`
- `el`
- `ela`
- `elas`
- `elastic`
- `elasticsearch`

When the user types `elas`, inputs starting with that prefix can be suggested. The Completion Suggester is optimized for finding inputs with matching prefixes.

It is not designed to match substrings in the middle of a word. If a user types `search` expecting to match `elasticsearch` merely because it contains that substring in the middle, standard prefix completion will not satisfy this requirement. Consider edge n-gram, `search_as_you_type`, or full-text queries depending on the UX.

### 1.3. Completion Suggester Is Not a Regular Search Query

A Search Query such as `match` finds documents based on indexed content and relevance scoring. The Completion Suggester queries a dedicated `completion` field and returns complete suggestion choices.

| Criterion | Completion Suggester | Full-text Search |
|---|---|---|
| Goal | Suggestions while typing | Finding documents matching a query |
| Primary match type | Prefix on analyzed input | Token/query semantics |
| Data | `completion` field | `text`/`keyword` and other fields |
| Ranking | `weight` and completion mechanism | Similarity, query score, boosts |
| Response | Suggestion options | Search hits |
| Use case | Fast autocomplete | Search results page |

A production application often uses both: Completion Suggester for the autocomplete dropdown and the Search API for the results page after the user selects or submits a query.

## 2. Data Structures: FST and Completion Fields

### 2.1. Why Does Completion Need a Dedicated Structure?

Autocomplete is typically invoked continuously as the user types. If every keystroke had to scan many documents and match strings in the standard way, latency would increase as the catalog grows.

The Completion Suggester uses a specialized data structure based on a **Finite State Transducer (FST)**. An FST represents input strings and output data in a structure capable of sharing common prefixes, enabling fast prefix lookups.

Example inputs:

```text
elasticsearch
elastic stack
elastic cloud
elastic apm
```

They share the leading segment `elastic`. The FST structure can share the corresponding states and paths instead of storing every prefix as an independent list of strings.

### 2.2. FST Is Not a JSON Field Written by the Application

The application only supplies the mapping and input data. Elasticsearch builds the completion structure during indexing/refresh and manages it alongside index data.

Do not send an FST object from the client. Do not query an FST like an ordinary field. The FST is an internal structure serving completion.

### 2.3. Organizing Input and Output Suggestions

A document can provide multiple equivalent inputs for the same suggestion:

```json
{
  "title": "Elasticsearch",
  "suggest": {
    "input": [
      "elasticsearch",
      "elastic search",
      "es search"
    ],
    "weight": 100
  }
}
```

Inputs can be the primary name, aliases, alternative spellings, or phrases users commonly type. All of them point to that suggestion document.

In the response, the suggestion `text` is usually the matched input; the application can use `_source.title` to display a canonical label. This separates:
- The string the user typed.
- The alias input used for matching.
- The canonical title displayed.
- The target document opened when selected.

Do not stuff entire document contents into completion inputs. Include only phrases users actually need suggested.

### 2.4. What Is Weight?

`weight` is a numeric value used to prioritize suggestions. A higher weight ranks a suggestion higher among matching choices.

Example:

```json
{
  "suggest": {
    "input": ["elasticsearch"],
    "weight": 100
  }
}
```

Another input with weight 50 can rank below an input with weight 100 when both match the prefix. Weight should reflect product signals such as popularity, editorial priority, or importance.

Weight is not a click probability and does not automatically learn from user behavior. To update popularity, the application must recompute weights according to policy and update the suggestion documents.

### 2.5. Designing Documents for Autocomplete

A suggestion document should keep:
- A stable ID for updates or deletions.
- A display label.
- Inputs and aliases.
- Weight.
- Contexts if filtering by category/location is needed.
- Other business fields used to open results or display metadata.

Example:

```json
{
  "title": "Spring Data Elasticsearch",
  "category": "java",
  "url_key": "spring-data-elasticsearch",
  "suggest": {
    "input": [
      "spring data elasticsearch",
      "spring elasticsearch"
    ],
    "weight": 95,
    "contexts": {
      "category": ["java", "database"]
    }
  }
}
```

The `completion` field supports the suggestion inputs. The remaining fields serve UI and business needs after the user selects a result. The `contexts` portion in the example is valid only when the completion field's mapping declares the corresponding contexts.

## 3. Declaring a Completion Field in Mapping

### 3.1. Minimal Mapping

To use the Completion Suggester, declare a field of type `completion`:

```http
PUT /search-catalog
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "suggest": {
        "type": "completion"
      }
    }
  }
}
```

`title` is a `text` field for normal search or display. `suggest` is a dedicated field for autocomplete.

### 3.2. Important Mapping Options

| Option | Meaning |
|---|---|
| `type: completion` | Declares a completion field |
| `analyzer` | Analyzer applied when indexing input |
| `search_analyzer` | Analyzer applied to prefix/query |
| `preserve_separators` | Preserves separators between tokens |
| `preserve_position_increments` | Preserves token position gaps during analysis |
| `max_input_length` | Limits the length of indexed inputs |
| `contexts` | Declares category/geo contexts for filtering or categorization |

Example mapping with explicit configuration:

```http
PUT /search-catalog
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "suggest": {
        "type": "completion",
        "analyzer": "simple",
        "search_analyzer": "simple",
        "preserve_separators": true,
        "preserve_position_increments": true,
        "max_input_length": 50
      }
    }
  }
}
```

`simple` lowercases text and splits tokens on non-letter characters. The analyzer must suit how users type and what the suggestion data contains. Do not choose an analyzer based solely on English examples; test Vietnamese, diacritics, Unicode characters, product codes, and compound words in your system.

### 3.3. `max_input_length`

`max_input_length` limits the number of input characters indexed for completion. This cap helps control memory and unnecessary data.

If inputs are very long while users only autocomplete the beginning, consider trimming or normalizing data before indexing. Do not raise the limit arbitrarily without measuring its impact on the completion structure.

### 3.4. Preserve Separators and Token Positions

With `preserve_separators: true`, separators between tokens are retained in the completion representation. With `false`, multi-word input matching can change; prefix queries may match across token boundaries differently.

`preserve_position_increments` controls whether token position gaps are preserved during analysis. This option can affect inputs containing stop words or removed tokens.

Test phrases with spaces, hyphens, dots, and stop words using the index's actual analyzer before changing these options.

### 3.5. Checking the Analyzer

Use the Analyze API to inspect actual tokens:

```http
POST /_analyze
{
  "analyzer": "simple",
  "text": [
    "Elasticsearch Guide",
    "Spring Data Elasticsearch",
    "Cơ sở dữ liệu tìm kiếm"
  ]
}
```

Inspect tokens, order, and case handling. If the analyzer produces tokens that differ from how users intend to type, completion may return unexpected results.

## 4. Indexing Suggestions

### 4.1. Writing a Document

```http
POST /search-catalog/_doc/1
{
  "title": "Elasticsearch",
  "suggest": {
    "input": [
      "elasticsearch",
      "elastic search",
      "es search"
    ],
    "weight": 100
  }
}
```

Input data is indexed into the `completion` field. `weight` is stored as a ranking signal for the suggestion.

### 4.2. Single Input or Multiple Inputs

Single input:

```json
{
  "suggest": {
    "input": "kibana",
    "weight": 70
  }
}
```

Multiple inputs:

```json
{
  "suggest": {
    "input": [
      "kibana",
      "elastic kibana",
      "kibana dashboard"
    ],
    "weight": 70
  }
}
```

Multiple inputs are suitable when different phrasings should lead to the same result. Avoid adding overly broad or unrelated aliases, as they cause users to receive unintended suggestions.

### 4.3. Weight per Suggestion Document

Weight belongs to the document's suggestion object. If multiple inputs sit inside the same object, they share that weight.

If each alias requires a different weight, model them as separate suggestion documents or design a dedicated suggestion index as needed. Do not assume each element in an `input` array can carry an independent weight inside the same object.

### 4.4. Updating Suggestions

When the name, aliases, weight, or contexts change, update the document so the completion structure is rebuilt with the new data.

Example updating an entire document:

```http
PUT /search-catalog/_doc/1
{
  "title": "Elasticsearch",
  "suggest": {
    "input": [
      "elasticsearch",
      "elastic search",
      "es search",
      "elastic database search"
    ],
    "weight": 120
  }
}
```

`PUT` replaces the document at that ID. To modify partial fields, you can use the Update API, but ensure the resulting completion object contains all required inputs and contexts. Verify the final data with `GET` and test suggestions after a refresh.

### 4.5. Refresh and Suggestion Availability

Newly indexed data may not appear immediately in Search/Suggest until a refresh occurs. In a lab you can run:

```http
POST /search-catalog/_refresh
```

Production should rely on a refresh policy suited to the workload. Refreshing too frequently increases indexing and segment overhead; do not call manual refresh after every document in high-throughput write streams.

## 5. Querying the Completion Suggester

### 5.1. Basic Prefix Request

```http
POST /search-catalog/_search
{
  "size": 0,
  "suggest": {
    "catalog-suggest": {
      "prefix": "elas",
      "completion": {
        "field": "suggest",
        "size": 5
      }
    }
  }
}
```

- `catalog-suggest` is the suggest entry name in the response.
- `prefix` is the string the user is typing.
- `field` points to the `completion` field.
- `size` is the maximum number of suggestion options desired.

Top-level `size: 0` hides search hits; it does not suppress suggest options. `size` inside `completion` controls the number of suggestions requested.

### 5.2. Reading the Response

Illustrative response structure:

```json
{
  "suggest": {
    "catalog-suggest": [
      {
        "text": "elas",
        "offset": 0,
        "length": 4,
        "options": [
          {
            "text": "elasticsearch security",
            "_index": "search-catalog",
            "_id": "9",
            "_score": 110,
            "_source": {
              "title": "Elasticsearch Security"
            }
          },
          {
            "text": "elasticsearch",
            "_index": "search-catalog",
            "_id": "1",
            "_score": 100,
            "_source": {
              "title": "Elasticsearch"
            }
          }
        ]
      }
    ]
  }
}
```

Key parts:

- Entry-level `text` is the processed prefix.
- `options` is the list of suggestions.
- `options[].text` is the suggested input.
- `_id` identifies the source document.
- `_score` reflects the suggestion score, where weight is an important signal.
- `_source` contains business fields if `_source` is enabled and returned.

A document with multiple inputs can appear via different alias texts. If the UI only wants to show each label once, see `skip_duplicates`.

### 5.3. Limiting the Number of Suggestions

`size` should fit the dropdown. Usually only the first few choices are needed; returning too many suggestions clutters the UI and unnecessarily inflates responses.

Example:

```json
{
  "completion": {
    "field": "suggest",
    "size": 8
  }
}
```

Do not confuse `size` inside `completion` with top-level search `size`. They control two different parts of the response.

### 5.4. Coexisting Suggest Requests and Queries

The Search API can include both `query` and `suggest`. `query` returns hits; `suggest` returns autocomplete options.

```http
POST /search-catalog/_search
{
  "size": 5,
  "query": {
    "term": {
      "status": "published"
    }
  },
  "suggest": {
    "catalog-suggest": {
      "prefix": "elas",
      "completion": {
        "field": "suggest",
        "size": 5
      }
    }
  }
}
```

`query` and `suggest` have separate evaluation scopes. Do not assume filters in `query` automatically apply to `suggest`. If you need to restrict suggestions by status, tenant, or category, use contexts or appropriate completion field filtering.

### 5.5. Multi-Word Prefixes

Completion can suggest from multi-token inputs. For example, input `spring data elasticsearch` can be suggested when users type leading prefixes such as `spring` or `spring data`.

To suggest from any arbitrary word in the middle of an input, review your analyzer configuration and autocomplete type. The Completion Suggester is optimized for prefixes; do not use it as a substring search tool.

## 6. Ranking, Duplicates, and Result Control

### 6.1. Weight and Option Ordering

The Completion Suggester uses `weight` to prioritize suggestions. For the same prefix:

| Suggestion | Weight |
|---|---:|
| Elasticsearch Security | 110 |
| Elasticsearch | 100 |
| Elastic Stack | 90 |
| Elasticsearch Guide | 80 |
| Elastic Cloud | 65 |

Suggestions with higher weights generally rank ahead within the matching set. When weights are equal, do not rely on incidental order or index order as a stable business rule.

If an intentional order is needed, design weights and input data explicitly. Do not overload `weight` to encode too many criteria without consistent update rules.

### 6.2. `skip_duplicates`

A document can have multiple inputs, or multiple documents can share the same suggestion text. To avoid repeating text in the response:

```http
POST /search-catalog/_search
{
  "size": 0,
  "suggest": {
    "catalog-suggest": {
      "prefix": "elas",
      "completion": {
        "field": "suggest",
        "size": 10,
        "skip_duplicates": true
      }
    }
  }
}
```

`skip_duplicates: true` removes suggestions with duplicate text from the results. This helps when multiple documents or aliases yield the same label.

This option may require Elasticsearch to examine additional candidates to gather enough unique results. Therefore, do not enable it by default on every request if the data has no duplication issue.

### 6.3. Duplicate Text vs. Duplicate Documents

There are two types of duplication:

- The same document has multiple similar inputs.
- Multiple different documents share an input.

`skip_duplicates` focuses on the suggestion `text` in the result. It does not merge two business documents into a single canonical record, nor does it fix source data.

If two documents share the same name with different IDs, decide on the canonical document at the data or application layer.

### 6.4. Selecting Data Sources for the UI

Suggestions may need to display:
- Canonical label from `_source.title`.
- Result type or category.
- Image/thumbnail or URL key.
- Matched alias to explain why the user found the suggestion.

Use source filtering if the full `_source` is not needed, or store only the fields required by the UI. Never return sensitive data in suggestion responses.

## 7. Context Suggester: Context-Aware Suggestions

### 7.1. Why Are Contexts Needed?

The same prefix can carry different meanings depending on context:
- On a documentation page, prioritize technical docs.
- On a product page, prioritize merchandise categories.
- In a multi-tenant application, suggest only permitted tenant data.
- In a map application, prioritize places near the user.

Completion Context allows attaching metadata to suggestions and sending context filters at query time.

Contexts do not replace authorization. If data is scoped by tenant or user permissions, ensure filters/contexts are derived from trusted server-side identity and enforce proper access policies.

### 7.2. Category Context in Mapping

Declare a context named `category`:

```http
PUT /context-catalog
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "suggest": {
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
```

Context names are part of the mapping. Once the mapping is created, the application must index the corresponding contexts alongside suggestions.

### 7.3. Indexing a Category Context

```http
POST /context-catalog/_doc/1
{
  "title": "Elasticsearch",
  "suggest": {
    "input": ["elasticsearch", "elastic search"],
    "weight": 100,
    "contexts": {
      "category": ["database", "search"]
    }
  }
}
```

A suggestion can belong to multiple categories. Category contexts are application-defined strings; keep spelling, casing, and taxonomy consistent.

### 7.4. Querying by Category Context

```http
POST /context-catalog/_search
{
  "size": 0,
  "suggest": {
    "search-category": {
      "prefix": "elas",
      "completion": {
        "field": "suggest",
        "size": 5,
        "contexts": {
          "category": ["search"]
        }
      }
    }
  }
}
```

Only suggestions with matching category contexts are included in the results. Multiple categories can be supplied if the UI needs to combine several groups.

### 7.5. Boosting Contexts Instead of Only Filtering

Category contexts can be used to filter or boost. When combining multiple groups, queries can specify context values and corresponding boosts according to the syntax supported by your version.

Illustrative example:

```json
{
  "contexts": {
    "category": [
      {
        "context": "search",
        "boost": 3
      },
      {
        "context": "database",
        "boost": 1
      }
    ]
  }
}
```

Boost prioritizes one context higher in ranking. Verify context boost syntax and multi-context combination behavior on your running cluster version; do not treat boost as an access restriction.

### 7.6. Geo Context

Completion also supports geo contexts to prioritize suggestions near a location. The mapping can declare:

```json
{
  "suggest": {
    "type": "completion",
    "contexts": [
      {
        "name": "location",
        "type": "geo",
        "precision": 5
      }
    ]
  }
}
```

At index time, attach coordinates to the context. At query time, pass the user's coordinates and appropriate precision/scope:

```json
{
  "contexts": {
    "location": [
      {
        "lat": 10.7769,
        "lon": 106.7009,
        "precision": 5
      }
    ]
  }
}
```

Geo context helps categorize/prioritize by geographic cell. It does not compute exact route distances like a mapping system and does not replace geo queries for general spatial searches. Choose precision according to the application's coverage and geographic scale.

## 8. Fuzzy Completion

### 8.1. When Users Make Typos

Users may omit or mistype characters—for example, `elastc` instead of `elastic`. Fuzzy completion enables finding approximate prefixes by edit distance.

Example:

```http
POST /search-catalog/_search
{
  "size": 0,
  "suggest": {
    "fuzzy-suggest": {
      "prefix": "elastc",
      "completion": {
        "field": "suggest",
        "size": 5,
        "fuzzy": {
          "fuzziness": 1,
          "min_length": 3,
          "prefix_length": 1,
          "transpositions": true
        }
      }
    }
  }
}
```

Options:
- `fuzziness`: number of edits allowed, or automatic if supported by the version.
- `min_length`: minimum length before applying fuzziness.
- `prefix_length`: number of leading characters that must match exactly.
- `transpositions`: whether swapping two adjacent characters counts as a single edit.

Fuzziness can increase candidate counts and processing costs. Use appropriate thresholds; do not enable fuzziness on very short prefixes because it can produce many irrelevant suggestions.

### 8.2. Fuzzy Does Not Replace Synonyms/Aliases

Fuzziness handles near-match typing errors. An alias is an intentional alternative name. For example, `es` is an alias for Elasticsearch, not a typo; index aliases explicitly instead of relying on fuzziness.

### 8.3. Fuzziness and Language

With accented Vietnamese, users may type with or without diacritics. Fuzziness does not replace a sound language normalization policy. If the product needs to support both, design appropriate analyzers/aliases and test Unicode, tone marks, and combining characters.

## 9. Analyzers, Inputs, and Suggestion Quality

### 9.1. Normalizing Data Before Indexing

Suggestion data can come from:
- Managed catalogs.
- Content titles.
- Product names.
- Aggregated search history.
- Curated aliases.

Before indexing, you should:
- Normalize whitespace.
- Drop empty inputs.
- Normalize letter casing per policy.
- Remove unrelated aliases.
- Enforce length limits.
- Deduplicate inputs within the same document when appropriate.
- Compute weights from clear signal sources.

Do not index raw search history without filtering spam, personal data, or sensitive queries.

### 9.2. Unicode and Vietnamese

Vietnamese has accented and unaccented text. Clarify what the UX requires:
- Match accented only.
- Match unaccented only.
- Support both forms.

You can index two aliases, such as `cơ sở dữ liệu` and `co so du lieu`, or use an appropriate analyzer/normalizer. Completion analyzers must be tested against real inputs and prefixes. Do not assume fuzziness will automatically handle all diacritic differences.

### 9.3. Stop Words and Token Positions

If an analyzer removes stop words, `preserve_position_increments` can affect how completion handles gaps between tokens. For example, phrases with common words removed may exhibit unexpected prefix behavior.

Use the Analyze API with the real analyzer and test inputs containing stop words. If completion matters for multi-word titles, do not strip important tokens from proper names or technical terms.

### 9.4. Input Aliases Need Rules

For example, a single suggestion might have:
- Primary name: `Spring Data Elasticsearch`.
- Alias: `Spring Elasticsearch`.
- Abbreviation alias: `SDE`.

Abbreviation aliases should be indexed when users actually use them. Do not automatically generate acronym aliases from every initial letter if doing so causes collisions or misleading suggestions.

## 10. Completion Suggester vs. Other Autocomplete Options

| Mechanism | Match type | Strengths | When to consider |
|---|---|---|---|
| Completion Suggester | Prefix completion on a dedicated field | Optimized for suggestion dropdowns, weights, and contexts | Well-defined suggestion catalog requiring fast responses |
| Edge n-gram | Token prefixes via token n-grams | Integrates into full-text queries, customizable analyzers | Standard search queries needing prefix support |
| `search_as_you_type` | Search-as-you-type with auto-generated subfields | Supports multi-token matching and approximate order | Searching while typing over text content |
| Phrase Suggester | Suggests replacement phrases using a phrase model | Useful for correcting phrases | Suggesting alternative spellings/phrases |
| Term Suggester | Suggests replacement terms | Useful for spelling correction | Fixing misspelled words in queries |

### 10.1. Completion and Edge N-gram

Edge n-gram generates tokens from the start of words—for example, `elastic` can emit `e`, `el`, `ela`, `elas`, etc. Full-text queries then search those tokens.

The Completion Suggester uses a dedicated structure for autocomplete. Edge n-gram is more flexible when leveraging Query DSL, but it can inflate index size due to generating many tokens.

### 10.2. Completion and `search_as_you_type`

`search_as_you_type` is a field type built for searching as the user types. It creates subfields for token and order-aware matching. It suits cases where users search general content rather than choosing solely from a curated suggestion list.

Completion is better suited when the application has a well-defined set of suggestions, needs aliases/weights/contexts, and requires fast prefix responses.

### 10.3. Completion and Phrase/Term Suggesters

Phrase/term suggesters aim to correct or propose words/phrases based on dictionaries and corpus statistics. Completion aims to return pre-indexed inputs by prefix.

If a user mistypes a product name, fuzzy completion can tolerate minor typos; if you want to suggest a better spelling for a longer query, the phrase suggester may be more suitable.

## 11. Performance, Memory, and Operations

### 11.1. FST and Memory

Completion structures are kept in memory to serve fast queries. Therefore, input count, input length, context count, and shard count all impact resource usage.

Control measures:
- Index only valuable suggestions.
- Cap `max_input_length`.
- Avoid duplicate or useless aliases.
- Use a single completion field for a clear use case.
- Measure heap and warm-up/recovery time on representative data.
- Do not dump entire document bodies into completion inputs.

### 11.2. Shards and Replicas

Suggestions are processed across the index's shards and coordinated to return the response. More shards increase request fan-out and require managing completion structures across more shards.

Do not create excessive small shards solely to increase autocomplete throughput. Size primary shards based on capacity and scalability; replicas can increase read throughput but also consume resources for shard copies.

### 11.3. Refresh, Merge, and Recovery

After indexing/updating, completion data must be refreshed for queries to see new inputs. Refresh and segment lifecycles affect both availability and memory overhead.

When a node restarts or a shard recovers, completion structures must be reloaded from indexed data. Benchmark recovery time and how long suggestions take to reach target latency after restart/relocation.

### 11.4. Application-Level Caching

Prefix autocomplete receives many repeated queries. The application can cache popular results briefly, provided it:
- Includes tenant/context/language in the cache key.
- Invalidates when suggestions/weights/contexts change.
- Never shares cached entries across different permission scopes.
- Limits TTL and cache size.

### 11.5. Rate Limiting and Debouncing

The frontend does not need to fire a request immediately on every keystroke. It can debounce briefly, call only when the prefix meets a minimum length, cancel older requests as the user keeps typing, and cap result counts.

This is an application-layer optimization; it complements FST performance rather than replacing proper index configuration.

### 11.6. Observing Suggestion Quality

Monitor:
- Suggest latency p50/p95/p99.
- Rate of requests with zero options.
- Suggestion selection rate.
- Top-1 suggestion selection rate.
- Rate of ignoring suggestions and continuing to type.
- Input/context counts and index size.
- Heap, GC, refresh, merge, and recovery.

Weights can be tuned from aggregated usage signals, while guarding against feedback loops: top-ranked suggestions naturally get more clicks simply due to position.

## 12. Hands-On Lab: Building an Autocomplete Catalog

This lab uses the Kibana Dev Tools Console. Use a dedicated index `es-lab-completion-002`. Check before creating:

```http
HEAD /es-lab-completion-002
```

If the index already exists, pick a new name and substitute it consistently across all requests. Do not delete or overwrite indices holding other data.

### 12.1. Creating a Mapping with Category Context

```http
PUT /es-lab-completion-002
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "suggest": {
        "type": "completion",
        "analyzer": "simple",
        "search_analyzer": "simple",
        "preserve_separators": true,
        "preserve_position_increments": true,
        "max_input_length": 50,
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
```

The `category` field is used for business filtering/display. The `category` context in the `completion` field is metadata dedicated to the Completion Suggester; both can share values, but their mappings and purposes differ.

### 12.2. Indexing 12 Suggestion Documents

```http
POST /es-lab-completion-002/_bulk
{"index":{"_id":"p01"}}
{"title":"Elasticsearch","category":"database","status":"published","suggest":{"input":["elasticsearch","es search"],"weight":100,"contexts":{"category":["database","search"]}}}
{"index":{"_id":"p02"}}
{"title":"Elasticsearch Guide","category":"database","status":"published","suggest":{"input":["elasticsearch guide","guide elasticsearch"],"weight":80,"contexts":{"category":["database","search"]}}}
{"index":{"_id":"p03"}}
{"title":"Elasticsearch in Action","category":"book","status":"published","suggest":{"input":["elasticsearch in action"],"weight":60,"contexts":{"category":["book"]}}}
{"index":{"_id":"p04"}}
{"title":"Elastic Stack","category":"platform","status":"published","suggest":{"input":["elastic stack"],"weight":90,"contexts":{"category":["search","platform"]}}}
{"index":{"_id":"p05"}}
{"title":"Kibana","category":"observability","status":"published","suggest":{"input":["kibana"],"weight":70,"contexts":{"category":["observability"]}}}
{"index":{"_id":"p06"}}
{"title":"Kubernetes","category":"platform","status":"published","suggest":{"input":["kubernetes"],"weight":75,"contexts":{"category":["platform"]}}}
{"index":{"_id":"p07"}}
{"title":"Spring Data Elasticsearch","category":"java","status":"published","suggest":{"input":["spring data elasticsearch","sde"],"weight":95,"contexts":{"category":["java","database"]}}}
{"index":{"_id":"p08"}}
{"title":"OpenSearch","category":"search","status":"published","suggest":{"input":["opensearch"],"weight":85,"contexts":{"category":["search"]}}}
{"index":{"_id":"p09"}}
{"title":"Elasticsearch Security","category":"security","status":"published","suggest":{"input":["elasticsearch security"],"weight":110,"contexts":{"category":["security"]}}}
{"index":{"_id":"p10"}}
{"title":"Elastic APM","category":"observability","status":"published","suggest":{"input":["elastic apm"],"weight":55,"contexts":{"category":["observability"]}}}
{"index":{"_id":"p11"}}
{"title":"Search Relevance","category":"search","status":"published","suggest":{"input":["search relevance"],"weight":50,"contexts":{"category":["search"]}}}
{"index":{"_id":"p12"}}
{"title":"Elastic Cloud","category":"cloud","status":"published","suggest":{"input":["elastic cloud"],"weight":65,"contexts":{"category":["cloud"]}}}
```

The Bulk API expects NDJSON: each action line is paired with a document line, and the payload ends with a trailing newline. Verify `errors: false` and each `items[].index`; HTTP 200 does not guarantee every item succeeded.

Refresh and count:

```http
POST /es-lab-completion-002/_refresh
GET /es-lab-completion-002/_count
```

Expect `count: 12`. If the count differs from 12 or any bulk item failed, resolve ingestion before running suggest queries.

### 12.3. T01 — Basic Prefix Completion

```http
POST /es-lab-completion-002/_search
{
  "size": 0,
  "suggest": {
    "product-suggest": {
      "prefix": "elas",
      "completion": {
        "field": "suggest",
        "size": 10
      }
    }
  }
}
```

Expected document IDs in descending weight order:
The fixture uses one input matching the `elas` prefix per document so expected IDs do not duplicate when a single document has multiple matching aliases.

```text
p09 (110)
p01 (100)
p04 (90)
p02 (80)
p12 (65)
p03 (60)
p10 (55)
```

All seven inputs start with the prefix `elas` after analysis. `p07` does not appear because its inputs start with `spring` or `sde`; having `Elasticsearch` at the end of the title does not make the input a prefix match.

### 12.4. T02 — Category Context Filter

```http
POST /es-lab-completion-002/_search
{
  "size": 0,
  "suggest": {
    "search-only": {
      "prefix": "elas",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "category": ["search"]
        }
      }
    }
  }
}
```

Expected IDs in descending weight order: **`p01`, `p04`, `p02`**. Other suggestions with matching prefixes lack the `search` context and are excluded.

### 12.5. T03 — Security Category Context

```http
POST /es-lab-completion-002/_search
{
  "size": 0,
  "suggest": {
    "security-only": {
      "prefix": "elas",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "category": ["security"]
        }
      }
    }
  }
}
```

Expected ID: **`p09`**. This test confirms contexts filter results based on indexed metadata.

### 12.6. T04 — Prefix via Alias

```http
POST /es-lab-completion-002/_search
{
  "size": 0,
  "suggest": {
    "alias-suggest": {
      "prefix": "es",
      "completion": {
        "field": "suggest",
        "size": 10
      }
    }
  }
}
```

The expected suggestion has input text `es search` pointing to document `p01`. This demonstrates that an alias can be suggested even when the canonical display title does not begin with `es`.

### 12.7. T05 — Fuzzy Completion for Typos

```http
POST /es-lab-completion-002/_search
{
  "size": 0,
  "suggest": {
    "fuzzy-suggest": {
      "prefix": "elastc",
      "completion": {
        "field": "suggest",
        "size": 5,
        "fuzzy": {
          "fuzziness": 1,
          "min_length": 3,
          "prefix_length": 1,
          "transpositions": true
        }
      }
    }
  }
}
```

Observe the returned inputs close to `elastic`/`elasticsearch`. Specific candidates can depend on the analyzer, version, and fuzzy options; do not assert a rigid order in this lab.

### 12.8. T06 — Skipping Duplicate Suggestion Text

To demonstrate duplicate text, index an additional document with input `elasticsearch`:

```http
POST /es-lab-completion-002/_doc/p13
{
  "title": "Elasticsearch Handbook",
  "category": "book",
  "status": "published",
  "suggest": {
    "input": ["elasticsearch", "elasticsearch handbook"],
    "weight": 120,
    "contexts": {
      "category": ["book", "database"]
    }
  }
}
POST /es-lab-completion-002/_refresh
```

Without `skip_duplicates`, the same text `elasticsearch` can appear from multiple documents. Run:

```http
POST /es-lab-completion-002/_search
{
  "size": 0,
  "suggest": {
    "with-duplicates": {
      "prefix": "elas",
      "completion": {
        "field": "suggest",
        "size": 10,
        "skip_duplicates": false
      }
    },
    "without-duplicates": {
      "prefix": "elas",
      "completion": {
        "field": "suggest",
        "size": 10,
        "skip_duplicates": true
      }
    }
  }
}
```

Compare the options of the two suggest entries. With `skip_duplicates: true`, duplicate text is removed from the list. Because `p13` has weight 120, it may be chosen over `p01` for `elasticsearch`; the test's goal is observing unique text rather than guaranteeing a specific ID when duplicates exist.

### 12.9. T07 — Limiting Suggestion Count

```http
POST /es-lab-completion-002/_search
{
  "size": 0,
  "suggest": {
    "top-three": {
      "prefix": "elas",
      "completion": {
        "field": "suggest",
        "size": 3
      }
    }
  }
}
```

Before indexing `p13`, the expected top 3 are `p09`, `p01`, and `p04`. After indexing `p13`, `p13` has weight 120 and may rank first; run tests against the current data state and note when fixtures were loaded.

### 12.10. T08 — Multi-Word Testing

```http
POST /es-lab-completion-002/_search
{
  "size": 0,
  "suggest": {
    "multiword-suggest": {
      "prefix": "spring",
      "completion": {
        "field": "suggest",
        "size": 5
      }
    }
  }
}
```

Expected ID: **`p07`** with input `spring data elasticsearch` or `spring elasticsearch`. Inspect `options[].text` to see which input alias matched.

## 13. Lab Notes and Expected Behavior

| Test | Goal | Expected behavior |
|---|---|---|
| T01 | Prefix `elas` | 7 initial documents, ordered by weight |
| T02 | Context `search` | `p01`, `p04`, `p02` |
| T03 | Context `security` | `p09` |
| T04 | Alias prefix `es` | `p01` via input `es search` |
| T05 | Misspelled fuzzy prefix | Candidates near the prefix; inspect actual response |
| T06 | Duplicate text | `skip_duplicates` removes duplicate text |
| T07 | Size limit | Up to 3 options; top changes if `p13` was added |
| T08 | Multi-word prefix | `p07` |

T01–T05 and T07–T08 use the initial 12-document fixture; T06 adds `p13`. Re-running T01 after T06 changes the top results and option count because `p13` has a higher weight. To repeat from scratch, use a new index per the preflight instructions rather than deleting indices arbitrarily.

## 14. Security and Quality of Suggestion Data

### 14.1. Never Put Sensitive Data into Suggestions

Suggestions often appear directly in the UI before the user opens any document. If you index emails, phone numbers, personal names, secret codes, or internal content into completion inputs, that data can leak through the dropdown.

Only index data permitted to be displayed in the current user's context. Enforce authorization at the API layer and build context filters from trusted sources.

### 14.2. Contexts Are Not Access Control

Category/geo contexts help filter and boost suggestions. They are not a full authorization mechanism. Users must never be allowed to pick a context to bypass permissions. The server must verify tenant, role, and access scope before constructing the request.

### 14.3. Preventing Junk Suggestion Data

Search history can contain:
- Spam and bot traffic.
- Personal information entered by users.
- Error strings or unusual characters.
- One-off queries with no value.
- Malicious keywords or inappropriate content.

Establish aggregation, spam filtering, frequency thresholds, moderation, and TTL policies before turning search history into suggestions.

### 14.4. Controlling Weights

Do not let clients submit weights that alter suggestion ordering. Weights should be calculated on the backend or come from an authorized administrative source. Clamp the weight range so a single outlier record cannot monopolize top suggestions.

## 15. Common Errors and Diagnostics

| Symptom | Possible cause | Fix |
|---|---|---|
| Suggest returns no results | Field is not `completion` or prefix does not match input | Check mapping, inputs, analyzer, and prefix |
| Newly indexed data missing from suggestions | Not refreshed yet | Check refresh policy or refresh in the lab |
| Accented prefixes fail to match | Index analyzer differs from query analyzer | Use Analyze API and unify normalization |
| Suggestions starting mid-string do not appear | Completion is prefix-oriented | Use aliases, edge n-gram, or `search_as_you_type` |
| Alias does not appear | Alias not indexed into `input` | Add valid alias inputs |
| Unexpected ordering | Weights unsuitable or tied | Design weights with clear rules |
| Multiple suggestions with same text | Duplicate inputs/documents | Deduplicate data or enable `skip_duplicates` |
| Context filter returns empty | Mismatch among context mapping, indexed values, or query context | Verify context names and indexed values |
| Context does not filter as expected | Missing context data or malformed context query | Check mapping and document `_source` |
| Fuzzy returns too many results | High fuzziness or short prefix | Increase `min_length`/`prefix_length` or lower fuzziness |
| Heap grows after adding aliases | Larger FST and completion data | Reduce inputs, aliases, and `max_input_length` |
| Slow suggestions after restart | Completion structures must reload | Benchmark recovery/warm-up and allocate heap |
| Suggestions expose inappropriate data | Sensitive data indexed or missing authorization | Filter data and enforce permissions on the backend |
| Geo context too broad or narrow | Inappropriate `precision` | Adjust `precision` and test geographic cells |

### Checklist Before Enabling Autocomplete in Production

```text
[ ] Does the completion field have the right mapping?
[ ] Do inputs contain only names/aliases users actually need suggested?
[ ] Have analyzer and search_analyzer been verified?
[ ] Have Vietnamese, Unicode, diacritics, and aliases been tested?
[ ] Do weights have clear sources and update rules?
[ ] Do context mappings and context values match?
[ ] Are contexts generated server-side and not used as authorization?
[ ] Are minimum prefix length and option count appropriate for the UX?
[ ] Is skip_duplicates actually needed?
[ ] Is fuzzy enabled only where needed with measured cost?
[ ] Is max_input_length appropriate?
[ ] Have heap, refresh, merge, and recovery been benchmarked?
[ ] Do cache keys include tenant/context/language?
[ ] Are suggestions free of sensitive data?
[ ] Are metrics in place for latency, zero-result rate, and selection rate?
```

## 16. Java / Spring Data Elasticsearch Integration

In a Java application, the Completion Suggester is part of a Search request. You can use the Elasticsearch Java API Client directly or Spring Data Elasticsearch abstractions, depending on library version.

A typical implementation flow includes:

1. Creating a mapping with a `completion` field and contexts if needed.
2. Building a suggestion DTO containing ID, title, inputs, weight, and contexts.
3. Normalizing aliases on the backend prior to indexing.
4. Indexing or updating suggestion documents via repositories/operations or the Java API Client.
5. Constructing the suggest request from a validated prefix.
6. Limiting `size`, fuzziness, and contexts per UX.
7. Reading `options` and mapping them to lightweight DTOs for the frontend.
8. When the user selects an option, using the stable ID or key to open the canonical result.
9. Verifying document access permissions when fetching the actual content.

A response DTO can include:
- `text`: suggested input.
- `documentId`: source document ID.
- `displayText`: canonical label.
- `category`: suggestion type if permitted to display.
- `score`: score/weight for debugging or analytics.
- `urlKey`: navigation key validated by the backend.

Do not return the raw `_source` if only a few display fields are needed. Use source filtering or map responses to an allowlisted DTO.

### 16.1. Separating the Suggestion Index from the Content Index

For large systems, you can separate:
- Content index: holds full documents for full-text search.
- Suggestion index: holds labels, aliases, weights, contexts, and reference IDs.

The benefit is updating suggestions independently, keeping mappings lean, and optimizing autocomplete data. In return, the application must synchronize IDs, deletions/updates, and documents whose permissions were revoked.

If sharing one index, the schema is simpler, but the `completion` field shares the content document lifecycle. Choose based on data volume and governance requirements.

### 16.2. Integration Testing

Integration tests should cover:
- Exact prefixes and multi-word prefixes.
- Aliases.
- Weight ordering.
- Category/geo contexts.
- Duplicates and `skip_duplicates`.
- Fuzziness with typos.
- Unicode/Vietnamese analyzers.
- Refresh visibility.
- Deleted documents or changed permissions.
- Responses when no suggestions match.

Do not test only one English prefix query; autocomplete bugs frequently surface in aliases, Vietnamese diacritics, and contexts.

## 17. Self-Check Questions

1. What UX problem does the Completion Suggester solve?
2. How does prefix completion differ from substring search?
3. Why does Elasticsearch use an FST for completion?
4. Is an FST a field that the application sends directly?
5. What type must be declared in the mapping for a completion field?
6. Can `input` contain multiple aliases?
7. How does `weight` affect ranking?
8. Why should you not index entire document contents as inputs?
9. Where do `prefix` and `size` sit inside a suggest request?
10. Is top-level search `size` the same as completion `size`?
11. Which kind of duplication does `skip_duplicates` handle?
12. How must a category context be declared in the mapping and document?
13. What scenarios use a geo context?
14. Does a context replace authorization?
15. When is fuzzy completion helpful, and what is its cost?
16. Why does fuzziness not replace aliases?
17. How does the Completion Suggester differ from edge n-gram/`search_as_you_type`?
18. What does `max_input_length` help control?
19. Why do FSTs and aliases impact heap usage?
20. When integrating with Java/Spring Data Elasticsearch, which cases should be tested?

**Suggested Answers:**

1. Displaying suggestions while the user is typing.
2. Prefix matches from the start of the input; substring search can match inside the string.
3. FSTs represent inputs/prefixes compactly and support fast completion lookups.
4. No; Elasticsearch builds and manages the internal structure.
5. `completion`.
6. Yes; multiple inputs can point to the same suggestion document.
7. Higher weights are generally prioritized first.
8. Because it bloats the structure and produces low-value suggestions.
9. `prefix` sits on the suggest entry; `size` sits inside completion options.
10. No; top-level `size` controls hits, whereas completion `size` controls suggestion options.
11. Duplicate suggestion text in the result list.
12. Declare `contexts` in the mapping, index context values with the suggestion, and pass contexts in the query.
13. Suggesting places near a coordinate.
14. No; access permissions must be enforced on the backend.
15. When tolerating near-match typos; fuzziness can increase candidate counts and cost.
16. An alias is an intentional alternative name, not a character-edit typo.
17. Completion uses an FST and dedicated inputs; edge n-gram/`search_as_you_type` serve full-text prefix/multi-token matching differently.
18. The length of indexed inputs.
19. Because every input and context adds to the completion data retained to serve queries.
20. Prefixes, aliases, weights, contexts, duplicates, fuzziness, Unicode, refresh, and authorization.

## 18. Key Takeaways

**The Completion Suggester is built for prefix autocomplete over a curated set of inputs.** The application declares a `completion` field, indexes inputs/aliases along with weights and contexts, and sends suggest requests with a `prefix`. Elasticsearch uses an FST to serve fast suggestions; weights prioritize results, while category/geo contexts narrow or boost by context.

Autocomplete quality depends primarily on input data, analyzers, aliases, weights, and contexts. Bound your inputs, measure heap and recovery, use fuzziness selectively, and never treat contexts as authorization. In Java/Spring Data Elasticsearch, return lean DTOs with IDs and canonical labels, verify permissions when the user opens a result, and measure both latency and suggestion adoption rate.
