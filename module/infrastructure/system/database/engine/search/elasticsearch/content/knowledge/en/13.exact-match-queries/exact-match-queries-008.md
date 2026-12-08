# Fuzzy Queries, Edit Distance, and Candidate Limits in Elasticsearch

## 1. Problem: Users Make Typos Yet Still Expect Relevant Results

In the **Exact Match Queries** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, we explore how Elasticsearch handles approximate queries using the **fuzzy query**. The module covers indexing and full-text search on documents, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, query optimization, security, backups, and Java or Spring Data Elasticsearch integration. Fuzzy matching sits at the boundary between term-level queries and typo-tolerant search experiences.

For example, a catalog has a product named **Quick brown fox**. A user mistypes it as **quikc** by swapping the last two characters. Standard exact queries will not find this term, even though the user almost certainly meant **quick**.

A fuzzy query finds terms within an allowed edit distance. However, allowing too many edits or expanding too many candidates can consume CPU and return irrelevant results. Thus, three aspects must be understood:

1. How **edit distance** measures differences between two terms.
2. How **fuzziness** determines the maximum allowed number of edits.
3. How **candidate expansion** is bounded via prefix length, expansion limits, and rewrite strategies.

After this lesson, you will be able to choose between `fuzzy` queries and `match` with fuzziness, read the key parameters, control candidate counts, and evaluate impacts on relevance and performance.

## 2. Fuzzy Matching Operates on Indexed Terms

Elasticsearch does not compare the query string against raw `_source` like a substring scan. A fuzzy query generates variants of the input term within the edit distance limit, then looks up matching terms in the inverted index.

Example:

```text
Term in index:  quick
User term:      quikc

Transformation:
  quick -> quikc
          ^   ^
          two adjacent characters swapped

If transpositions=true:
  one adjacent transposition counts as one edit
```

Conceptual model:

```mermaid
flowchart TD
    A["Query term: quikc"] --> B["Compute fuzziness limit"]
    B --> C["Generate/scan candidate terms in term dictionary"]
    C --> D["Keep candidates within allowed edit distance"]
    D --> E["Constrain using max_expansions and prefix_length"]
    E --> F["Rewrite into an executable query form"]
    F --> G["Find documents containing matching terms"]
```

**Fuzzy matching looks for similar terms in the term dictionary**, not spell-checking raw `_source` content. Elasticsearch does not rewrite the user's input, modify documents, or guarantee that the closest match ranks first.

## 3. Edit Distance: Insertion, Deletion, Substitution, and Transposition

Edit distance is the minimum number of character operations needed to transform one term into another. Elasticsearch defines fuzziness using **Levenshtein edit distance**, with an option to allow adjacent character transpositions.

| Operation | Meaning | Example | Edits |
|---|---|---|---:|
| **Substitution** | Replace one character with another. | cat → bat | 1 |
| **Insertion** | Insert an extra character. | cat → cart | 1 |
| **Deletion** | Delete a character. | black → lack | 1 |
| **Transposition** | Swap two adjacent characters when `transpositions=true`. | act → cat | 1 |

If transpositions are disabled, swapping two adjacent characters counts as two substitutions in this simple example. The `transpositions` parameter defaults to `true`.

### 3.1. Distance Examples

| Original term | Typed term | Operation | Distance with transpositions enabled |
|---|---|---|---:|
| quick | quikc | Swap k and c at the end | 1 |
| book | boook | Insert one o | 1 |
| phone | fone | Substitute p with f and delete h | 2 |
| cat | cut | Substitute a with u | 1 |
| search | searhc | Transpose c and h | 1 |

Distance does not measure semantic proximity. `car` and `bus` may be related in a transport context yet have a large edit distance; `cat` and `bat` differ by one character yet mean completely different things. Fuzzy queries address term-level typos, not synonym search.

### 3.2. Why Is Only Up to Two Edits Allowed?

Elasticsearch's fuzzy query caps fuzziness at **2**. Allowing more edits causes the number of variants to explode and precision to drop sharply. For short terms, even a single-character difference changes most of the string; therefore, you should not apply the same threshold across all term lengths.

## 4. Fuzziness: Choosing the Allowed Edit Count

The `fuzziness` parameter sets the maximum allowed edit distance:

| Value | Meaning |
|---|---|
| 0 | Exact match; zero edits allowed. |
| 1 | At most one edit allowed. |
| 2 | At most two edits allowed. |
| AUTO | Automatically picks threshold based on term length. |

In most free-text search scenarios, `AUTO` is a sensible starting point because short terms are treated more strictly than long terms.

### 4.1. Default Thresholds of `AUTO`

`AUTO` defaults to `AUTO:3,6`:

| Term length | Fuzziness | Meaning |
|---:|---:|---|
| 0–2 characters | 0 | Must match exactly. |
| 3–5 characters | 1 | Allows one edit. |
| Over 5 characters | 2 | Allows up to two edits. |

Examples:

| Term | Length | `AUTO` allows |
|---|---:|---:|
| id | 2 | 0 edits |
| cat | 3 | 1 edit |
| quick | 5 | 1 edit |
| search | 6 | 2 edits |
| elasticsearch | 13 | 2 edits |

`AUTO:[low],[high]` allows tuning thresholds by term length. Test on real query sets before changing defaults; increasing fuzziness does not automatically improve search quality.

### 4.2. Why Do Short Terms Need Strictness?

Suppose a user enters `id`, `ip`, `db`, or a two-character code. Allowing one edit would turn huge numbers of unrelated terms into candidates. `AUTO` keeps short terms as exact matches to avoid overly broad expansion.

For short business codes, identifiers, or SKUs, usually prefer `keyword` and exact queries. Enable fuzzy matching only after identifying common user typo patterns and preparing tests for those cases.

## 5. `fuzzy` Query vs. `match` with Fuzziness

This is the most important distinction when designing Query DSL.

| Criterion | `fuzzy` query | `match` with fuzziness |
|---|---|---|
| Query type | Term-level query. | Full-text query. |
| Query string analysis | Does not run full-text analyzer like `match`. | Analyzes the string using the field's analyzer or a specified analyzer. |
| Fuzzy scope | A single term provided in `value`. | Fuzzy matching is applied to each term produced after analyzing the query. |
| Best suited for | A single normalized term, `keyword` field, or specific term. | Multi-word names, titles, descriptions. |
| Multi-word logic control | Does not tokenize sentences into terms. | Has `operator`, `minimum_should_match`, and other full-text options. |

### 5.1. `fuzzy` Query: A Specific Term

Example:

```http
GET /products/_search
{
  "query": {
    "fuzzy": {
      "title": {
        "value": "quikc",
        "fuzziness": 1
      }
    }
  }
}
```

The value `quikc` is used as the term to find similar variants. If `title` is `text` and the index-time analyzer lowercased terms, send a value compatible with the stored terms, e.g., `quikc`. A `fuzzy` query does not automatically run the full analyzer pipeline to split sentences and lowercase characters like `match`.

Thus, `fuzzy` works well when you already know the specific term to compare. Do not send a multi-word sentence into `value` expecting Elasticsearch to split and fuzz each word automatically.

### 5.2. `match` Query: Analyze the Sentence Before Fuzzing

Example:

```http
GET /products/_search
{
  "query": {
    "match": {
      "title": {
        "query": "QUikc fox",
        "fuzziness": "AUTO",
        "operator": "and"
      }
    }
  }
}
```

With the standard analyzer, the query string is analyzed into corresponding terms—typically `quikc` and `fox`—and fuzzy matching is generated for each eligible term. `operator: and` requires all analyzed terms to match.

This fits multi-word titles or descriptions. However, fuzziness does not turn the whole sentence into a single edit-distance check. It operates on **individual terms** emitted by the analyzer.

### 5.3. Avoid Confusing with Exact Match

On a `text` field using a lowercase analyzer:

```http
GET /products/_search
{
  "query": {
    "term": {
      "title": "QUICK"
    }
  }
}
```

The `term` query does not run full-text analysis like `match`. If the inverted index stores `quick`, querying `QUICK` may not match. Use `match` if you want the analyzer to normalize case; use `term` when you already know the exact indexed term.

## 6. Parameters Controlling Fuzzy Expansion

A fuzzy query has these key parameters:

| Parameter | Default | Role |
|---|---:|---|
| `value` | Required | Term to look up. |
| `fuzziness` | Depends on query config | Maximum edit distance. |
| `max_expansions` | 50 | Maximum number of variant terms generated/retained for expansion. |
| `prefix_length` | 0 | Number of leading characters that must stay unchanged. |
| `transpositions` | true | Whether swapping two adjacent characters counts as one edit. |
| `rewrite` | `constant_score_blended` | How the multi-term fuzzy query is rewritten for execution. |

### 6.1. `prefix_length`: Preserving the Beginning

`prefix_length` specifies how many leading characters of the term must match identically. Example:

```json
{
  "value": "quikc",
  "fuzziness": 1,
  "prefix_length": 1
}
```

With `prefix_length: 1`, the first character `q` must remain unchanged; edits are only allowed after this prefix.

| Value | Consequence |
|---:|---|
| 0 | No fixed starting characters; can catch typos at the very beginning of the term, though candidate scope is wider. |
| 1 | First character must match; reduces candidate count somewhat. |
| 2 | First two characters must match; reduces candidates further, though typos in the first two characters are missed. |

Increasing `prefix_length` generally reduces expansion work, but can miss results if users mistype the start of a word. There is no single optimal value for all languages and datasets.

### 6.2. `max_expansions`: Capping Candidate Terms

`max_expansions` caps how many variant terms are considered. The default is 50. Higher values allow more similar terms, though they can slow down queries, especially when `prefix_length` is 0.

Example:

```json
{
  "value": "quikc",
  "fuzziness": "AUTO",
  "max_expansions": 25,
  "prefix_length": 1
}
```

Understand `max_expansions` as a limit on **candidate terms**, not returned document counts. One term may appear in many documents; conversely, many candidate terms may point to the same set of documents.

If the cap is too low, some valid terms within the edit distance may be omitted. If too high, rewrite and execution costs rise. Measure on representative datasets and queries.

### 6.3. `transpositions`: Handling Adjacent Swapped Characters

By default, `transpositions` is `true`, so swapping two adjacent characters counts as a single edit:

```http
GET /products/_search
{
  "query": {
    "fuzzy": {
      "title": {
        "value": "quikc",
        "fuzziness": 1,
        "prefix_length": 1,
        "max_expansions": 25,
        "transpositions": true
      }
    }
  }
}
```

Compare with:

```http
GET /products/_search
{
  "query": {
    "fuzzy": {
      "title": {
        "value": "quikc",
        "fuzziness": 1,
        "prefix_length": 1,
        "max_expansions": 25,
        "transpositions": false
      }
    }
  }
}
```

In the `quikc` vs. `quick` example, enabling transpositions allows a single adjacent character swap. When disabled, that swap no longer counts as a single edit; `fuzziness: 1` may be insufficient to match.

### 6.4. `rewrite`: Transforming the Query for Execution

Fuzzy is a form of multi-term query. Lucene does not execute the fuzzy construct directly in its raw form; Elasticsearch must **rewrite** it into simpler structures such as a boolean query or bit set.

`rewrite` affects:

- How relevance scores are computed for matching documents.
- How the query is transformed for execution.
- Which terms are included in the boolean query when using a top-terms rewrite mode.

The default for `fuzzy` queries is `constant_score_blended`. Other options can include `constant_score`, `constant_score_boolean`, `scoring_boolean`, `top_terms_blended_freqs_N`, `top_terms_boost_N`, and `top_terms_N`.

This is an advanced parameter. Changing `rewrite` can impact performance and relevance; stick with the default until measurements show a need to change it.

## 7. Fuzzy Queries Do Not Rank Purely by Edit Distance

A common misconception is that a document with a term 1 edit away will always rank above a document with a term 2 edits away. That is **not guaranteed**.

With the default `constant_score_blended` rewrite, matching documents receive scores based on the query's boost. Thus, a default fuzzy query is not a ranking of “closest spelling first”.

In `match` with fuzziness, the default rewrite differs: `top_terms_blended_freqs_N`, where N comes from `max_expansions`. Scores are influenced by blended term frequencies and similarity. Even then, `_score` is still not simply the inverse of edit distance.

If a product needs spelling suggestions ordered by closest distance, evaluate **Suggesters** or a dedicated ranking pipeline. Do not infer spelling closeness order from fuzzy `_score`.

## 8. Lab: Creating an Index and Test Data

The following steps run in **Kibana Dev Tools Console**. Use a dedicated lab index `lab-fuzzy-search-008`; you need a running cluster and permissions to create indices, write documents, and search. One primary shard and zero replicas keep the lab simple on a single-node cluster and are not a production configuration.

### 8.1. Create the Mapping

```http
PUT /lab-fuzzy-search-008
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "description": { "type": "text" },
      "sku": { "type": "keyword" },
      "category": { "type": "keyword" }
    }
  }
}
```

`title` and `description` are `text`, suitable for full-text analyzers and `match` queries. `sku`, `product_id`, and `category` are `keyword`, suitable for exact matches and aggregations. The lab declares no custom analyzer so learners can observe default behavior.

If the lab index already exists, inspect it first or choose a different name; never delete indices without verifying data.

### 8.2. Write Sample Documents

```http
PUT /lab-fuzzy-search-008/_doc/p001?refresh=wait_for
{
  "product_id": "p001",
  "title": "Quick brown fox",
  "description": "A quick animal jumps over a fence",
  "sku": "FOX-1001",
  "category": "books"
}

PUT /lab-fuzzy-search-008/_doc/p002?refresh=wait_for
{
  "product_id": "p002",
  "title": "Quiet forest",
  "description": "A calm place for outdoor reading",
  "sku": "FOREST-1002",
  "category": "outdoor"
}

PUT /lab-fuzzy-search-008/_doc/p003?refresh=wait_for
{
  "product_id": "p003",
  "title": "Quack stories",
  "description": "Stories about ducks and birds",
  "sku": "DUCK-1003",
  "category": "books"
}

PUT /lab-fuzzy-search-008/_doc/p004?refresh=wait_for
{
  "product_id": "p004",
  "title": "Quick fox guide",
  "description": "A guide to fox behavior",
  "sku": "FOX-1004",
  "category": "books"
}
```

`refresh=wait_for` lets lab search requests see newly written documents. You do not need this parameter on every write in high-throughput ingest systems.

## 9. Running Fuzzy Queries and Comparing Results

### 9.1. Finding a Term with Transposed Characters

```http
GET /lab-fuzzy-search-008/_search
{
  "_source": ["product_id", "title"],
  "query": {
    "fuzzy": {
      "title": {
        "value": "quikc",
        "fuzziness": 1,
        "prefix_length": 1,
        "max_expansions": 25,
        "transpositions": true
      }
    }
  }
}
```

The term `quick` in the inverted index differs from `quikc` by one adjacent character transposition. With the parameters above, documents `p001` and `p004` match because their titles contain the term `quick`.

### 9.2. Disabling Transpositions

```http
GET /lab-fuzzy-search-008/_search
{
  "_source": ["product_id", "title"],
  "query": {
    "fuzzy": {
      "title": {
        "value": "quikc",
        "fuzziness": 1,
        "prefix_length": 1,
        "max_expansions": 25,
        "transpositions": false
      }
    }
  }
}
```

When transpositions are disabled, `quick` is no longer within 1 edit of `quikc` under this configuration. Compare the hit sets between the two requests to see the role of `transpositions`.

### 9.3. Comparing Exact `term` and `fuzzy`

```http
GET /lab-fuzzy-search-008/_search
{
  "query": {
    "term": {
      "title": "quikc"
    }
  }
}

GET /lab-fuzzy-search-008/_search
{
  "query": {
    "fuzzy": {
      "title": {
        "value": "quikc",
        "fuzziness": 1
      }
    }
  }
}
```

The `term` query looks for the exact term `quikc` and typically yields no hits in the sample data. The `fuzzy` query finds similar terms like `quick`. This does not mean `fuzzy` automatically tokenizes sentences or lowercases letters.

## 10. Using `match` with Fuzziness for Multi-Word Titles

For text data, `match` is usually easier to control because the analyzer processes the query string first:

```http
GET /lab-fuzzy-search-008/_search
{
  "_source": ["product_id", "title"],
  "query": {
    "match": {
      "title": {
        "query": "QUikc fox",
        "fuzziness": "AUTO",
        "operator": "and",
        "prefix_length": 1,
        "max_expansions": 25,
        "fuzzy_transpositions": true
      }
    }
  }
}
```

The standard analyzer normalizes letter case and splits the string into terms. Fuzzy matching is generated for eligible analyzed terms. With `operator: and`, both `quikc` and `fox` must find corresponding terms in the document.

Try changing `operator: and` to `or` to observe the difference. `or` can increase recall, though it returns additional documents matching only part of the query. If you need control over how many terms are required, explore `minimum_should_match`.

### 10.1. Fuzzy Across Multiple Fields with `multi_match`

```http
GET /lab-fuzzy-search-008/_search
{
  "_source": ["product_id", "title", "description"],
  "query": {
    "multi_match": {
      "query": "quikc fox",
      "type": "best_fields",
      "fields": ["title^3", "description"],
      "fuzziness": "AUTO",
      "prefix_length": 1,
      "max_expansions": 25
    }
  }
}
```

`title^3` boosts the weight of the title field relative to the description. `best_fields` searches each field and prioritizes the score of the best-matching field. Fuzzy matching helps tolerate typos in the query terms.

### 10.2. `multi_match` Types That Do Not Support Fuzziness

Not every `multi_match` type accepts `fuzziness`:

| `type` | Fuzziness |
|---|---|
| `best_fields` | Supported. |
| `most_fields` | Supported. |
| `phrase` | Not supported. |
| `phrase_prefix` | Not supported. |
| `cross_fields` | Not supported. |
| `bool_prefix` | Fuzziness can apply to terms producing term queries, but does not apply to the prefix query of the final term. |

If business requirements call for exact phrases or prefix autocomplete, pick the appropriate query instead of trying to enable fuzziness everywhere.

## 11. Performance Limits and `search.allow_expensive_queries`

A fuzzy query must look up similar terms in the term dictionary, generate or traverse expansions, and rewrite the query for execution. Cost depends on:

- Term length and allowed edit count.
- How many starting characters `prefix_length` keeps fixed.
- How many candidate terms `max_expansions` permits.
- Number of terms in the query when using `match` or `multi_match`.
- Term dictionary size, shard count, and data structure.
- Rewrite method and other combined queries.

**Do not arbitrarily set a high `max_expansions` together with `prefix_length: 0`.** Elastic documentation warns that such configurations can cause poor performance due to evaluating many variants.

### 11.1. When a Cluster Disables Expensive Queries

If a cluster sets:

```yaml
search.allow_expensive_queries: false
```

Fuzzy queries will not execute. `match` queries with fuzziness also return an error when fuzzy matching needs to run; setting `lenient: true` may cause the field to match no documents instead of throwing the usual error.

This is a cluster-level control to curb costly queries. Do not enable this setting in production just to make a fuzzy request work. Review the requirement, candidate limits, prefix, query design, and operational policies.

### 11.2. Strategies to Reduce Candidate Counts

| Approach | Benefit | Trade-off |
|---|---|---|
| Use `AUTO` | Keeps short terms stricter. | Long terms can still allow two edits. |
| Increase `prefix_length` | Eliminates terms with mismatched prefixes. | Typos at the very start of a word may be missed. |
| Decrease `max_expansions` | Caps expanded term count. | May miss valid terms. |
| Limit fields via `multi_match.fields` | Avoids fuzzing across every field. | Must select fields carefully per business need. |
| Reduce query token count | Reduces child fuzzy queries generated. | Requires suitable UX or query preprocessing logic. |
| Exact match first, fuzzy fallback second | Common queries take a cheaper path. | Requires a two-stage design and result handling. |

### 11.3. Using Filters to Narrow the Document Set

You can combine fuzziness with business filter conditions:

```http
GET /lab-fuzzy-search-008/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "quikc",
              "fuzziness": "AUTO",
              "prefix_length": 1,
              "max_expansions": 25
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "books"
          }
        }
      ]
    }
  }
}
```

Filters constrain documents by structural conditions such as category, tenant, or status. They do not change the edit distance of the fuzzy query, but can make results align better with business boundaries.

## 12. Analyzers, Normalization, and Fuzzy Matching

Fuzzy matching compares terms in the inverted index. Therefore, you must understand how the analyzer transformed strings:

```text
_source.title: "QUICK Brown Fox"
        |
        v
standard analyzer
        |
        +--> quick
        +--> brown
        +--> fox
```

With `match`, the analyzer also processes the query string before fuzzy matching. With a direct `fuzzy` query, there is no equivalent full-text analysis step; the value must be compatible with indexed terms.

### 12.1. Casing and Diacritics

If the analyzer lowercases, the indexed term is `quick`, not `QUICK`. A direct `fuzzy` query sending `QUICK` may fail to match `quick` because the query does not run the lowercase analyzer. A `match` query analyzes the input with the corresponding analyzer.

Similarly, fuzzy does not automatically consider two words with different diacritics equivalent. If an analyzer uses `asciifolding` or ICU folding, indexed terms may already be normalized. Check `_analyze` before tuning fuzziness.

### 12.2. Stop Words and Synonyms

Fuzziness in `match` is not applied to terms with synonyms or cases where an analyzer produces multiple tokens at the same position. Those cases are handled by specialized synonym queries and do not support fuzzy expansion in the same way.

If a pipeline includes synonyms, test the analyzer and Query DSL using small examples. Do not assume every emitted token receives identical fuzzy behavior.

### 12.3. Do Not Use Fuzzy to Replace Stemming

Fuzzy handles character typos, such as `runing` close to `running`. Stemming handles morphological relationships like `running`, `runs`, and `ran` via linguistic algorithms. The two problems differ:

| Need | Typically suitable tool |
|---|---|
| Single-character typing error | Fuzzy query. |
| Missing diacritics or Unicode variants | Appropriate analyzer/normalizer. |
| Inflected forms of a word | Language-specific stemming or lemmatization. |
| Synonyms | Synonym filter/query. |
| Searching by semantic similarity | Semantic/vector search. |
| Prefix matching while typing | Prefix, edge n-gram, or `search_as_you_type`. |

## 13. Fuzzy Is Not Autocomplete, Wildcard, or Semantic Search

| Mechanism | Question it answers | Example |
|---|---|---|
| Exact term | Is this exact term present? | `quick` |
| Fuzzy | Is there a term differing by one/a few characters? | `quikc` → `quick` |
| Prefix | Is there a term starting with the input string? | `qui` → `quick` |
| Wildcard | Is there a term matching a character pattern? | `qu*ck` |
| Phrase | Do terms appear in order/close together? | `quick brown` |
| Semantic/vector | Is the content close in meaning? | `fox` finding content about similar animals |

Do not use fuzzy to search arbitrary substrings or replace autocomplete. When users have only typed the first few characters, `prefix` or `search_as_you_type` is usually better. When they type misspelled words, `fuzzy` can be appropriate.

## 14. Inspecting Relevance and Query Execution

To inspect why a document matched, you can add `explain: true` to the Search API:

```http
GET /lab-fuzzy-search-008/_search
{
  "explain": true,
  "query": {
    "match": {
      "title": {
        "query": "quikc",
        "fuzziness": "AUTO"
      }
    }
  }
}
```

The response can include a lengthy explanation for each hit. Use it to understand subterms/subqueries and scores, but do not enable `explain` on all production queries because explanations increase cost and response size.

Some principles:

- Fuzzy queries do not rank directly by edit distance.
- Fuzzy `match` uses scoring based on rewritten terms and similarity.
- Field boosts can make `title` carry more weight than `description`.
- Filters bound context without replacing analyzers.
- Hit sets and ordering should be evaluated using real queries, not just a single typo example.

## 15. Implementation Pattern: Exact-First, Fuzzy Fallback

A search experience can operate in two steps:

1. Run an ordinary exact/full-text query first.
2. If too few results are returned, run a fuzzy query with `AUTO`, bounded `prefix_length`, and bounded `max_expansions`.

Conceptual flow:

```mermaid
flowchart TD
    A["User submits query"] --> B["Normalize and analyze query"]
    B --> C["Exact / match search"]
    C --> D{"Enough results?"}
    D -->|Yes| E["Return results"]
    D -->|No| F["Bounded fuzzy fallback"]
    F --> G["Merge and deduplicate results"]
    G --> H["Rank / return results"]
```

The advantage is that most correctly spelled queries do not pay the cost of fuzzy expansion. However, you must clearly define:

- What threshold counts as “enough results”.
- Whether the fuzzy fallback applies the exact same filters/tenant/permissions.
- Whether exact matches rank above fuzzy matches.
- Whether documents are deduplicated across both passes.
- Time and result count limits.

This is an application strategy, not automatic Elasticsearch behavior.

## 16. Common Pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| Fuzzy query misses a term differing by 1 character | Low fuzziness, mismatched prefix, or term query does not match indexed form. | Check analyzer/mapping, `prefix_length`, `transpositions`. |
| `quikc` does not match `quick` with fuzziness 1 | `transpositions` disabled or unsuitable prefix constraint. | Enable `transpositions: true` and check prefix. |
| Short words return too many results | Fixed fuzziness too broad. | Use `AUTO` or exact match for short terms. |
| Fuzzy query is slow | High `max_expansions`, low `prefix_length`, many terms or fields. | Reduce candidates, limit fields, and measure performance. |
| Fuzzy query rejected | `search.allow_expensive_queries` is disabled. | Check cluster policy and design an alternative query. |
| Direct `fuzzy` misses uppercase words | Value form differs from indexed term; term-level query skips full analyzer. | Use `match` fuzziness or pass normalized terms. |
| Fuzzy fails to find synonyms | Edit distance does not measure semantic relationships. | Use synonyms or semantic search. |
| `multi_match` reports invalid `fuzziness` parameter | Selected `phrase`, `phrase_prefix`, or `cross_fields`. | Choose a supported type or redesign the query. |
| Results not ordered by spelling closeness | Default rewrite does not rank strictly by edit distance. | Use suggesters/custom ranking if needed. |
| Low `max_expansions` misses desired results | Candidate term count was capped. | Measure and increase carefully; consider prefixes. |

## 17. Hands-On Exercises

Perform on `lab-fuzzy-search-008`:

**Exercise 1 — Count edits.** Calculate the number of edits to turn `quick` into `quikc` with transpositions allowed.

*Answer:* one adjacent transposition of two characters.

**Exercise 2 — AUTO.** How many edits does default `AUTO` allow for terms of length 2, 4, and 8 characters?

*Answer:* 0, 1, and 2 edits, respectively.

**Exercise 3 — Prefix.** If `prefix_length: 2`, can a user who mistypes the first character be found by fuzzy search?

*Answer:* no, because the prefix must stay unchanged; fuzzy expansion only modifies characters after the prefix.

**Exercise 4 — Expansion.** Why can `max_expansions: 500` combined with `prefix_length: 0` make a query expensive?

*Answer:* the number of candidate term variants evaluated can be large, increasing expansion and rewrite cost.

**Exercise 5 — Fuzzy vs. match.** Send a `fuzzy` query with `value: QUikc` on a lowercased field and compare with `match` using fuzziness. Why do the results differ?

*Answer:* `match` analyzes the query using the analyzer; `fuzzy` is a term-level query and does not run the full analyzer.

**Exercise 6 — Multi-match.** Test `best_fields` and `phrase` with fuzziness. Which type supports it?

*Answer:* `best_fields` supports it; `phrase` does not support fuzziness.

**Exercise 7 — Expensive query.** If `search.allow_expensive_queries` is false, what happens?

*Answer:* the `fuzzy` query will not execute; `match` with fuzziness also errors in normal circumstances.

**Exercise 8 — Quality evaluation.** Create a list of 20 real typos and record recall, false positives, and latency across `AUTO`, `prefix_length` 0/1, and `max_expansions` 25/50.

*Answer:* there is no single universal optimal setting. Select the configuration based on measured quality and performance on real data.

## 18. References

- [Elastic — Fuzzy query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-fuzzy-query): edit distance, expansion, `max_expansions`, `prefix_length`, `transpositions`, `rewrite`.
- [Elastic — Fuzziness](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/common-options#fuzziness): values 0, 1, 2, `AUTO`, and term-length thresholds.
- [Elastic — Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query): analyzers, per-term fuzziness, rewrite, and limitations with synonyms.
- [Elastic — Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query): `best_fields`, `most_fields`, `phrase`, `cross_fields`, `bool_prefix`, and fuzziness support.
- [Elastic — Rewrite parameter](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-term-rewrite): rewrite methods and impact on score/performance.

**Key Takeaways:** A fuzzy query searches for similar terms within a character edit distance limit. Choose fuzziness suited to term length, constrain candidates with `prefix_length` and `max_expansions`, understand the impact of `transpositions` and `rewrite`, and distinguish term-level `fuzzy` from full-text `match` with fuzziness. Fuzzy matching should only be enabled after result quality and query cost have been tested on real data.
