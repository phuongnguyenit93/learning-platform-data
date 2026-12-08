# Multi Match with `best_fields`, `most_fields`, and `cross_fields` in Elasticsearch

A customer searches for **"wireless noise cancelling headphones"**. Product details may reside in the title, description, and category name. Another customer searches for **"Will Smith"**, while the document stores `Will` in `first_name` and `Smith` in `last_name`. Both are multi-word searches across multiple fields, yet the right way to combine results differs.

Elasticsearch provides the **`multi_match`** query to search a single string across multiple fields. Three common types are **`best_fields`**, **`most_fields`**, and **`cross_fields`**. The core difference lies in how they combine conditions and scores:

- `best_fields` asks: *Which single field matches the query best?*
- `most_fields` asks: *How many representations/fields match together, and what is their combined signal?*
- `cross_fields` asks: *Can the query words be distributed across multiple fields as parts of the same entity?*

This lesson belongs to the **Full-Text Search** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, and document analysis—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search—alongside hands-on shard management, query optimization, security, backups, and Java/Spring Data Elasticsearch integration. The focus here is choosing the right `multi_match` type, understanding scoring, and evaluating results against real data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the role of `multi_match` and its relationship to single-field `match` queries.
2. Distinguish the **field-centric** approach of `best_fields`/`most_fields` from the **term-centric** approach of `cross_fields`.
3. Describe how `best_fields` uses `dis_max`-like logic and the effect of `tie_breaker`.
4. Explain why `most_fields` sums signals from multiple fields, fitting multi-fields of the same content.
5. Use `cross_fields` when words of a name or entity are split across multiple fields with compatible analyzers.
6. Understand the effects of `fields`, field boosts, `operator`, `minimum_should_match`, and analyzers.
7. Avoid mistakes such as using `best_fields` + `operator: and` for split name fields, or `most_fields` across fields with non-equivalent meanings.
8. Measure search quality using a query suite, expected hits, relevance metrics, latency, and `_explain`/Profile API.

## 2. What Is `multi_match`?

`multi_match` is a full-text query that runs the same search text across **multiple fields**. Conceptually, the query:

```http
GET /products/_search
{
  "query": {
    "multi_match": {
      "query": "wireless headphones",
      "fields": ["title", "description"]
    }
  }
}
```

can be understood as multiple `match` queries created for each field, then combined according to the chosen `type`. What matters is **how they are combined**: one type prioritizes the best field, another sums scores across representations, and a third allows keywords to span across fields.

### 2.1. Basic Structure

```json
{
  "query": {
    "multi_match": {
      "query": "search text",
      "type": "best_fields",
      "fields": [
        "title^3",
        "description",
        "brand"
      ],
      "operator": "or"
    }
  }
}
```

| Property | Role |
|---|---|
| `query` | The text string the user wants to search for |
| `fields` | List of fields to search; boosts like `title^3` can be attached |
| `type` | Chooses the combination strategy, e.g., `best_fields`, `most_fields`, or `cross_fields` |
| `operator` | OR/AND condition between terms according to the query type's semantics |
| `minimum_should_match` | Threshold count/percentage of terms to match, with scope depending on query type |
| `tie_breaker` | Adjusts contribution from fields other than the highest-scoring one in dis_max-based types |
| `analyzer` | Can specify the analyzer used for the query instead of relying solely on field configuration |
| `boost` | Scales the score contribution of the entire query |

Not every property has the same meaning across all `type`s. In particular, `operator` and `minimum_should_match` can produce drastically different results between field-centric and term-centric modes.

### 2.2. Field-Centric vs. Term-Centric

This is the easiest way to remember the distinction:

**Field-centric:** each field receives the query, applies conditions to terms within that field, and then scores/results across fields are combined.

```text
query: "Will Smith"
       |
       +--> match(first_name, "Will Smith")
       |
       +--> match(last_name, "Will Smith")
       |
       +--> combine results according to type
```

**Term-centric:** each term is searched across the selected set of fields, and then conditions are combined per term.

```text
query: "Will Smith"
       |
       +--> term "Will" matches first_name or last_name
       |
       +--> term "Smith" matches first_name or last_name
       |
       +--> combine terms according to operator
```

`best_fields` and `most_fields` belong to the field-centric group. `cross_fields` is designed around a term-centric approach to handle cases where a single entity is split across multiple fields.

## 3. Comparing the Three Types

| Type | Combination Method | Suitable Scenarios | Main Risk |
|---|---|---|---|
| `best_fields` | Prioritizes the best-matching field's score; can add a portion of other fields via `tie_breaker` | One field typically contains most relevant content, e.g., title or description | `operator: and` can require all terms to reside in the same field |
| `most_fields` | Sums scores from multiple matching fields | Multiple representations of the same content, e.g., original, stemmed, folded text | Overlapping signals can inflate scores and skew ranking |
| `cross_fields` | Combines terms across multiple fields as a single field group | Person names, addresses, or entities split into component fields | Needs compatible analyzers; differing analyzer groups may be handled separately |

### 3.1. Quick Selection Examples

- Product search: keywords usually appear most densely in `title` or `description` → start with `best_fields`.
- Searching the same title across different analyzers like `title`, `title.english`, `title.folded` → consider `most_fields`.
- Finding a person with `first_name = Will` and `last_name = Smith` using query `"Will Smith"` → consider `cross_fields`.

Do not choose a type solely by name. Inspect how real data is split across fields, analyzers, and query conditions.

## 4. Preparing the Practice Index

We create an index containing both split name fields and multi-fields on the title to use throughout the examples. Commands are for **Kibana Dev Tools/Elasticsearch Console** on a dev/test cluster.

### 4.1. Mapping

```http
PUT /multimatch_demo
{
  "settings": {
    "analysis": {
      "analyzer": {
        "folded_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "person_id": { "type": "keyword" },
      "first_name": { "type": "text", "analyzer": "standard" },
      "middle_name": { "type": "text", "analyzer": "standard" },
      "last_name": { "type": "text", "analyzer": "standard" },
      "display_name": { "type": "text", "analyzer": "standard" },
      "title": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "english": {
            "type": "text",
            "analyzer": "english"
          },
          "folded": {
            "type": "text",
            "analyzer": "folded_text"
          }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "english": {
            "type": "text",
            "analyzer": "english"
          }
        }
      },
      "brand": { "type": "keyword" },
      "category": { "type": "keyword" }
    }
  }
}
```

The fields `first_name`, `middle_name`, and `last_name` all use the `standard` analyzer. This matters when testing `cross_fields`: the fields need to be grouped and combined as a compatible set of terms.

`title` is the primary text field. `title.english` is a secondary representation using the English analyzer (applying built-in stemming/stopwords), while `title.folded` applies lowercase + ASCII folding. These subfields ingest the same source `title` value yet store different terms in the inverted index.

### 4.2. Adding Person Documents

```http
PUT /multimatch_demo/_doc/person-1
{
  "person_id": "person-1",
  "first_name": "Will",
  "middle_name": "James",
  "last_name": "Smith",
  "display_name": "Will James Smith",
  "title": "Actor and producer",
  "description": "Performer known for action comedy films",
  "brand": "n/a",
  "category": "person"
}

PUT /multimatch_demo/_doc/person-2
{
  "person_id": "person-2",
  "first_name": "Will",
  "middle_name": "Robert",
  "last_name": "Jones",
  "display_name": "Will Robert Jones",
  "title": "Smith machine operator",
  "description": "Works with industrial equipment",
  "brand": "n/a",
  "category": "person"
}

PUT /multimatch_demo/_doc/person-3
{
  "person_id": "person-3",
  "first_name": "Mary Smith",
  "middle_name": "",
  "last_name": "Brown",
  "display_name": "Mary Smith Brown",
  "title": "Researcher",
  "description": "Studies language and information retrieval",
  "brand": "n/a",
  "category": "person"
}
```

Document `person-1` has `Will` and `Smith` in two separate fields. `person-2` has `Will` in `first_name` and `Smith` in `title`, while `person-3` has `Mary Smith` in `first_name` and `Brown` in `last_name`. This dataset helps distinguish searching words distributed across **name fields** from accidentally matching a word in an unrelated field.

### 4.3. Adding Product Documents

```http
PUT /multimatch_demo/_doc/product-1
{
  "person_id": "",
  "first_name": "",
  "middle_name": "",
  "last_name": "",
  "title": "Wireless Noise Cancelling Headphones",
  "description": "Premium over-ear headphones with long battery life and comfortable fit",
  "brand": "acme-audio",
  "category": "headphones"
}

PUT /multimatch_demo/_doc/product-2
{
  "person_id": "",
  "first_name": "",
  "middle_name": "",
  "last_name": "",
  "title": "Wireless Headphones",
  "description": "Noise cancelling audio for travel and daily listening",
  "brand": "sound-lab",
  "category": "headphones"
}

PUT /multimatch_demo/_doc/product-3
{
  "person_id": "",
  "first_name": "",
  "middle_name": "",
  "last_name": "",
  "title": "Noise Cancelling Earbuds",
  "description": "Compact wireless audio with a charging case",
  "brand": "acme-audio",
  "category": "earbuds"
}

POST /multimatch_demo/_refresh
```

In real applications, you usually do not mix person and product fields in the same index; they are placed side by side here for illustration. In production systems, separate indexes by mapping, lifecycle, and query needs when document types have significantly different schemas.

## 5. `best_fields`: Prioritizing the Best-Matching Field

`best_fields` is the default `multi_match` type if `type` is omitted. Logically, it creates a `match` query for each field and combines them via a mechanism similar to `dis_max` (*disjunction max*).

### 5.1. Syntax and Example

```http
GET /multimatch_demo/_search
{
  "query": {
    "multi_match": {
      "query": "wireless noise cancelling headphones",
      "type": "best_fields",
      "fields": [
        "title^4",
        "description^1.5"
      ],
      "operator": "or",
      "tie_breaker": 0.1
    }
  }
}
```

Meaning:

- `title^4` makes title matches carry more weight.
- `description^1.5` can still contribute, at a lower weight.
- `operator: or` allows partial term matching per field's logic.
- `tie_breaker: 0.1` allows fields other than the highest-scoring field to contribute a small fraction.

### 5.2. DisMax and `tie_breaker`

Under a simplified interpretation, if a document matches multiple fields with scores `S1`, `S2`, `S3` where `S1` is the highest, the combined score is roughly:

\[
Score \approx S_1 + tie\_breaker \times (S_2 + S_3)
\]

This is an intuitive formula for understanding the role of `tie_breaker`; actual scores still depend on field boosts, query rewrites, and Elasticsearch/Lucene scoring internals.

- `tie_breaker = 0`: primarily takes the highest score; other fields do not add a tie-breaker component.
- `tie_breaker > 0`: other matching fields supplement the score.
- `tie_breaker = 1`: branch scores are combined roughly as a sum, though query rewrites and scoring structure still apply.

Do not increase `tie_breaker` just to "get more results". It affects **ranking**, not directly the match conditions of individual branches.

### 5.3. Why Does This Fit Titles and Descriptions?

In product search, one document may match strongly in the title even if the description lacks all the words, while another document might contain many words scattered in the description. `best_fields` lets you prioritize the field expressing the core content most accurately, such as the title.

For the query `"wireless noise cancelling headphones"`:

- `product-1` has nearly the entire phrase right in `title`.
- `product-2` has "Wireless Headphones" in `title` and the remaining words in `description`.
- `product-3` has "Noise Cancelling" in `title` and "wireless" in `description`.

Exact scores depend on the corpus and analyzer. Run the query above to observe behavior rather than assuming `product-1` always ranks first on every dataset if mappings, boosts, or term statistics differ.

### 5.4. Pitfall with `operator: and`

Consider:

```http
GET /multimatch_demo/_search
{
  "query": {
    "multi_match": {
      "query": "Will Smith",
      "type": "best_fields",
      "fields": [
        "first_name",
        "last_name"
      ],
      "operator": "and"
    }
  }
}
```

With `best_fields`, each field receives a separate `match` query. `operator: and` requires the query terms to match within **that same field**. `person-1` has `Will` in `first_name` and `Smith` in `last_name`; neither field alone contains both, so the document fails to match as users might expect.

This is not a data bug; it is the field-centric semantics of this query type. If the goal is matching across split name component fields, look at `cross_fields`.

## 6. `most_fields`: Summing Signals from Multiple Representations

`most_fields` also builds per-field queries, but combines scores by summing signals across matching fields. It is useful when **fields contain different representations of the same content**.

For example, `title` holds original text, `title.english` has stemming/stopwords, and `title.folded` removes diacritics to aid recall:

```http
GET /multimatch_demo/_search
{
  "query": {
    "multi_match": {
      "query": "wireless headphones",
      "type": "most_fields",
      "fields": [
        "title^2",
        "title.english",
        "title.folded^0.5"
      ],
      "operator": "or"
    }
  }
}
```

### 6.1. Why Is Summing Scores Helpful?

A document can:

- Match well on the original field with exact spelling.
- Match on the stemmed field even if the query uses another word form.
- Match on the folded field when users omit or alter diacritics.

When these branches represent **meaningful complementary signals**, the summed score can reflect overall relevance better than a single field alone.

### 6.2. Why Not Use `most_fields` for Every Field?

Suppose you query `first_name`, `last_name`, and `description` using `most_fields`. If the same word appears in multiple unrelated places, summed scores can boost a document even when the user wanted a specific person entity. Fields without shared semantics or that do not represent the same underlying content should not have their scores arbitrarily summed.

`most_fields` also does not guarantee a document matches **all** terms. With `operator: or`, each branch can match only partially. If a multi-term condition is needed, design `operator`/`minimum_should_match` intentionally and remember they apply per field in field-centric modes.

### 6.3. Multi-Fields Are Not Separate Documents

`title` and `title.english` are typically subfields of **the same `_source.title` value**. When using `most_fields`, Elasticsearch searches across those fields within the same document; it does not emit one hit per subfield. Branch scores are combined into the document's score.

Multi-fields increase indexing cost and storage because each analyzer builds its own term structures. Only add subfields if there is a concrete query pattern and measurable benefit.

## 7. `cross_fields`: Combining Terms Across Component Fields

`cross_fields` is meant for scenarios where query words may reside in **different fields of the same document**, such as `first_name`, `middle_name`, and `last_name`. It uses a term-centric approach, and for fields sharing the same analyzer, Elasticsearch can blend term statistics (blended term frequencies) so they behave almost like a single field group.

### 7.1. Person Search Example

```http
GET /multimatch_demo/_search
{
  "query": {
    "multi_match": {
      "query": "Will Smith",
      "type": "cross_fields",
      "fields": [
        "first_name",
        "middle_name",
        "last_name"
      ],
      "operator": "and"
    }
  }
}
```

With `operator: and`, each term must match in **at least one field of the group**:

- `Will` can match `first_name`.
- `Smith` can match `last_name`.

`person-1` can therefore match even though no single field contains the full string "Will Smith". This is the key contrast with the earlier `best_fields` + AND example.

### 7.2. How Do Blended Term Statistics Help?

If evaluated per individual field, `Will` in `first_name` and `Smith` in `last_name` may have skewed frequency statistics because each field holds only part of the data. `cross_fields` groups fields with compatible analyzers and blends term statistics so scoring is less distorted by splitting the schema across multiple fields.

This is not a data join like a SQL JOIN. It does not merge different documents, search across other indexes, or establish parent/child relationships. All searched fields still belong to the **same document** being queried.

### 7.3. Compatible Analyzer Requirement

`cross_fields` works best when the grouped fields share the same analyzer. If some fields use a different analyzer, Elasticsearch splits them into separate analyzer groups; the query is no longer a single unified field set as expected. This can alter the semantics of `operator`, scoring, and results.

Check the mapping:

```http
GET /multimatch_demo/_mapping
```

Test the actual analyzers:

```http
POST /multimatch_demo/_analyze
{
  "field": "first_name",
  "text": "Will Smith"
}

POST /multimatch_demo/_analyze
{
  "field": "last_name",
  "text": "Will Smith"
}
```

If name fields need to combine as a group, design a uniform analyzer right in the mapping. Do not rely solely on them all having type `text` and assume their analyzers are guaranteed to match.

### 7.4. Using `minimum_should_match`

Example:

```http
GET /multimatch_demo/_search
{
  "query": {
    "multi_match": {
      "query": "Will James Smith",
      "type": "cross_fields",
      "fields": [
        "first_name",
        "middle_name",
        "last_name"
      ],
      "operator": "or",
      "minimum_should_match": "2"
    }
  }
}
```

This query allows at least two terms to be satisfied across the field group under term-centric semantics. If using `operator: and`, all terms must be satisfied; `minimum_should_match` is no longer a way to relax the condition in the same manner. Choose a clear policy and test with middle names, multi-token names within one field, and repeated words.

## 8. Deep Dive into `operator` and `minimum_should_match`

These two parameters are the most frequent source of confusion.

### 8.1. With `best_fields` and `most_fields`

These are field-centric types. For query `"Will Smith"` and `operator: and`, the AND condition is enforced inside each individual field's match query. Results do not automatically combine `Will` from one field and `Smith` from another.

With `minimum_should_match`, the threshold applies inside each field query. For instance, a three-term query with `minimum_should_match: 2` may require at least two terms to appear in the same field for that branch to match.

### 8.2. With `cross_fields`

This is a term-centric type. Conditions are evaluated across the compatible field group: one term can be satisfied in one field, another term in another field. This is why `operator: and` works well for component fields.

### 8.3. Illustrative Table

| Document | first_name | last_name | Query `Will Smith` + AND field-centric | Query `Will Smith` + AND cross-fields |
|---|---|---|---|---|
| person-1 | `Will` | `Smith` | Does not match because each field misses one term | Matches because the two terms are distributed across the field group |
| person-2 | `Will` | `Jones` | Does not match | Does not match if Smith is absent from the name group |
| person-3 | `Mary Smith` | `Brown` | Does not match because `first_name` lacks Will and `last_name` lacks both | Does not match because Will is absent from the group |

The illustrative table assumes analyzers produce expected tokens and considers only the two name fields. When real data includes punctuation, compound names, aliases, or duplicate words, expand your test cases.

## 9. Field Boosts and Designing `fields`

Field boosting expresses the relative importance of a field:

```http
GET /multimatch_demo/_search
{
  "query": {
    "multi_match": {
      "query": "wireless headphones",
      "type": "best_fields",
      "fields": [
        "title^5",
        "description^2",
        "brand"
      ]
    }
  }
}
```

`title^5` multiplies the title branch's score by the boost factor according to query scoring rules. Boost is not a probability and does not mean title is strictly five times as important in every scenario. It is a ranking parameter to tune with evaluation data.

### 9.1. Choose Fields Explicitly

Prefer an explicit field list:

```json
{
  "fields": [
    "title^4",
    "subtitle^2",
    "description",
    "brand"
  ]
}
```

Wildcard field patterns can be convenient when a schema has many fields, but carry the risk of expanding to unintended fields as mappings evolve. In production, control the field list and inspect field caps/mappings before adding broad patterns.

### 9.2. Boosts Do Not Replace Filters

If products must belong to category `headphones`, use `filter`:

```http
GET /multimatch_demo/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "wireless headphones",
            "type": "best_fields",
            "fields": ["title^4", "description"]
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "headphones"
          }
        }
      ]
    }
  }
}
```

Boost only adjusts the ranking scores of matching documents. It does not eliminate documents from the wrong category; filters are what restrict the result set.

## 10. Choosing Analyzers and Handling Differences Between Fields

`multi_match` applies query analysis corresponding to the configured field/analyzer. If fields use different analyzers, the same query string can yield different terms.

Example:

- `title` uses standard analyzer: tokenizes and lowercases.
- `title.english` uses English analyzer: may strip stopwords and apply stemming.
- `title.folded` uses lowercase + asciifolding analyzer.

With `most_fields`, this is usually intentional: the same content is represented in multiple ways so queries can match flexibly. With `cross_fields`, differing analyzers can form separate groups, altering how terms are combined.

### 10.1. Do Not Arbitrarily Include Exact Fields in Full-Text Groups

A `keyword` field like `sku` is suited for exact lookups. Avoid adding `sku` to a natural-language `multi_match` just to query every field in one go; keyword analyzers have different semantics, and hyphenated codes or numbers can produce unexpected matches.

Similarly, price, date, boolean, and geo fields are not full-text content. Use `bool.filter`, `range`, `term`, or corresponding specialized queries.

### 10.2. Nested Fields Require a Nested Query

`multi_match` does not automatically cross nested object boundaries as if they were top-level fields. If the target fields sit inside a `nested`-mapped object, wrap `multi_match` inside a `nested query` with the proper `path`.

Structural example:

```http
GET /products/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "multi_match": {
          "query": "seller premium",
          "type": "best_fields",
          "fields": [
            "offers.seller_name",
            "offers.description"
          ]
        }
      }
    }
  }
}
```

This example illustrates nested query syntax. Ensure `offers` is mapped as `nested` and the fields actually exist. If `offers` is a regular object, a nested query cannot be used as shown above.

## 11. `cross_fields` Is Not a JOIN and Does Not Fit Every Schema

Misconceptions to avoid:

1. `cross_fields` only searches across fields of the **same document**; it never combines document A with document B.
2. It does not join two indexes, replace SQL JOINs, or handle parent/child relations.
3. It does not automatically infer which field is first name, last name, or address; the designer must pick semantically appropriate fields.
4. It does not automatically normalize inconsistent data. If `first_name` contains the full name and `last_name` repeats the surname, results may receive unwanted signal boosts.
5. Fields using different analyzers may be placed in separate groups; do not assume all fields are automatically merged.

If a person has multiple display names or aliases, consider a controlled composite `full_name` field alongside component fields. You can use `best_fields` on `full_name` and `cross_fields` on component fields, then combine both branches in `bool.should` with evaluated boosts.

## 12. Combining Multiple Strategies in a Single Query

An application may need to match full names while also letting users type name parts:

```http
GET /multimatch_demo/_search
{
  "query": {
    "bool": {
      "should": [
        {
          "multi_match": {
            "query": "Will Smith",
            "type": "best_fields",
            "fields": [
              "display_name^5"
            ]
          }
        },
        {
          "multi_match": {
            "query": "Will Smith",
            "type": "cross_fields",
            "fields": [
              "first_name^2",
              "middle_name",
              "last_name^2"
            ],
            "operator": "and"
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

This example assumes the mapping includes `display_name`; an earlier lab index might omit it if not declared. In a real index, update the mapping before indexing data. The first branch prioritizes the full display name; the second allows terms to distribute across name fields.

`minimum_should_match: 1` at the bool level requires at least one `should` branch to match. It differs from `minimum_should_match` inside each `multi_match`, which governs term counts within that branch's query.

## 13. Inspecting Scores with `_explain`

Do not just look at result ordering and guess why a document ranked first. Use `explain` to observe how the query computes the score for a specific document:

```http
GET /multimatch_demo/_explain/product-1
{
  "query": {
    "multi_match": {
      "query": "wireless headphones",
      "type": "best_fields",
      "fields": [
        "title^4",
        "description^1.5"
      ],
      "tie_breaker": 0.1
    }
  }
}
```

Read the response in order:

1. `matched` indicates whether the document matched the query.
2. `value` and `description` of explain nodes show the score components.
3. Identify which field/term makes the primary contribution.
4. Verify boosts and tie breaker were applied as expected.
5. Compare against another document to see why rankings differ.

`_explain` can produce lengthy responses and extra overhead; use it on selected IDs in test or diagnostic environments rather than enabling it for every hit on the hot path.

## 14. Evaluating Relevance: Don't Pick Types by Gut Feeling

Build a query set with expectations:

| Query | Type to Test | Evaluation Question |
|---|---|---|
| `wireless noise cancelling headphones` | best_fields | Are strong title matches prioritized? |
| `wireless headphones` | most_fields | Do analyzer variants add useful signal? |
| `Will Smith` | cross_fields | Can terms distribute properly across first/last name? |
| `Will Jones` | cross_fields | Does the system avoid mismatching people? |
| `noise cancelling` | best_fields / most_fields | Should title or description matches rank higher? |
| `wireless` | all three in context | Are there too many results and is ranking stable? |

### 14.1. Metrics to Track

- **Precision@K:** among the top K results, how many are relevant.
- **Recall@K:** among known relevant results, how many appear in the top K.
- **MRR:** position of the first relevant result.
- **nDCG@K:** evaluates ranking when relevance has multiple grades.
- **Latency p50/p95/p99:** query execution time under representative load.
- **Index size and indexing throughput:** overhead of adding multi-fields/analyzers.

### 14.2. Fair Benchmarking

1. Use the same corpus, mapping, and query set when comparing query types.
2. Define relevance judgments before viewing results to avoid biased tuning.
3. Record exact configurations for `fields`, boosts, operator, minimum_should_match, analyzer, and tie_breaker.
4. Measure repeatedly after warm-up under representative load.
5. Test easy queries, hard queries, zero-result queries, and multi-word queries.
6. Do not compare absolute scores across different corpora as if they were probabilities.

## 15. Performance and Operational Limits

Every field in `fields` can generate additional query clauses. If an application uses broad wildcards over many fields or creates hundreds of subfields, query rewrite, scoring, and merge costs can grow. Factors to monitor:

| Factor | Impact |
|---|---|
| Field count | More match branches, more query work |
| Different analyzers | Can create multiple analysis groups, especially important for cross_fields |
| Field boost | Changes ranking; does not reduce clause count |
| `most_fields` | Sums multiple signals; can cost more in scoring with many subfields |
| `cross_fields` | Requires compatible analyzer groups and blended statistics |
| Long documents | Affects term frequency, field length, and scoring |
| Nested | Must query within proper nested scope; adds overhead compared to parent fields |
| Wildcard field lists | Can unexpectedly expand as mappings grow |

Profile API in a test environment:

```http
GET /multimatch_demo/_search
{
  "profile": true,
  "query": {
    "multi_match": {
      "query": "Will Smith",
      "type": "cross_fields",
      "fields": [
        "first_name",
        "middle_name",
        "last_name"
      ],
      "operator": "and"
    }
  }
}
```

Profile reveals how the query executes per shard and which components consume time. It incurs overhead and does not fully represent production request latency; use it for analysis, then run normal benchmarks.

## 16. Common Mistakes

**Mistake 1 — Using `best_fields` for split name fields with `operator: and`.** Each field is forced to contain every term; use `cross_fields` if terms are allowed to sit in different name fields.

**Mistake 2 — Using `most_fields` on fields with different semantics.** Summing scores across unrelated fields can distort ranking; use it only when fields are related representations of the same content or intentional signals.

**Mistake 3 — Thinking `cross_fields` is a JOIN.** It does not combine different documents or different indexes.

**Mistake 4 — Failing to check analyzers.** Fields of type `text` can still use different analyzers, causing `cross_fields` to split into groups.

**Mistake 5 — Thinking `tie_breaker` makes queries match more broadly.** It adjusts score contributions from secondary fields; matching conditions come from the query branches.

**Mistake 6 — Setting boosts too high.** Boost is a ranking parameter to evaluate on real corpora; it is not an absolute business weight.

**Mistake 7 — Confusing bool-level `minimum_should_match` with multi_match-level.** One requires a count of `should` branches; the other controls term counts inside branch queries according to the type's semantics.

**Mistake 8 — Putting keyword, date, or numeric fields into text `multi_match`.** Use queries suited to each data type and combine them via `bool`/`filter`.

**Mistake 9 — Overusing wildcard fields.** Mapping changes can cause queries to search unintended fields.

**Mistake 10 — Testing only one successful query.** A query type suited to person names may perform poorly for titles/descriptions; test a representative query suite.

**Mistake 11 — Comparing scores across indexes with different corpora.** BM25 and term statistics vary with corpus, shards, and content.

**Mistake 12 — Not using Explain/Profile when results look surprising.** Hit order alone does not reveal which fields contributed to the score.

## 17. Java API Client and Spring Data Elasticsearch

At the application layer, `multi_match` can be built via the Elasticsearch Java API Client. Illustrative 8.x client example:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.query_dsl.Operator;
import co.elastic.clients.elasticsearch._types.query_dsl.TextQueryType;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;

public class ProductSearchService {
    private final ElasticsearchClient client;

    public ProductSearchService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<ProductDocument> searchProducts(String text)
            throws IOException {
        return client.search(s -> s
                .index("multimatch_demo")
                .size(20)
                .query(q -> q.multiMatch(m -> m
                        .query(text)
                        .type(TextQueryType.BestFields)
                        .fields("title^4", "description^1.5")
                        .operator(Operator.Or)
                        .tieBreaker(0.1))),
                ProductDocument.class);
    }
}
```

`ProductDocument` is an application-defined DTO matching `_source`. The example focuses on query configuration; verify enums, packages, and builders against your project's exact Java API Client version.

### 17.1. Choosing Type by Use Case

- Product search services can use `best_fields` with title boosted higher than description.
- Person-name search services can use `cross_fields` on first/middle/last name if mappings/analyzers are compatible.
- Services searching titles across multiple analyzers can use `most_fields`.

With Spring Data Elasticsearch, build native queries or use version-appropriate query builders to send the `multi_match` structure. Do not force business logic into one fixed type across every screen; each use case should have its own query and relevance tests.

### 17.2. Controlling Inputs and Field Lists

- Limit query length and the number of searched fields.
- Use application-managed field lists; never accept arbitrary field names from clients.
- Do not concatenate untrusted input directly into `query_string` when special query syntax is unnecessary.
- Separate authorization/tenant/status conditions into controlled filters.
- Log query configuration and latency needed for evaluation, without storing sensitive content contrary to policy.

## 18. Practice Exercises

### Exercise 1 — Comparing `best_fields` and `cross_fields`

Run the query `"Will Smith"` on `first_name` and `last_name` with `best_fields + operator: and`, then run `cross_fields + operator: and`. Record which documents match and explain the difference.

**Expected outcome:** understand that term-centric matching allows terms to distribute across a field group.

### Exercise 2 — Experimenting with `tie_breaker`

Run product queries with `best_fields` at `tie_breaker = 0`, `0.1`, and `0.5`. Observe how documents matching multiple fields change rank.

**Expected outcome:** explain that tie_breaker affects scoring, not match conditions.

### Exercise 3 — Comparing `most_fields` with Multi-Fields

Use `title`, `title.english`, and `title.folded`. Run queries with word variants or different diacritics, comparing top hits using only `title` versus using `most_fields`.

**Expected outcome:** identify which complementary signals help and when scores get over-summed.

### Exercise 4 — `minimum_should_match`

Construct a three-term query across three name fields; test `operator: or` combined with `minimum_should_match: 2` under `best_fields` and `cross_fields`.

**Expected outcome:** explain the scope of the threshold under both strategies.

### Exercise 5 — Analyzer Groups

Change the analyzer of `last_name` in a new test index, then run `cross_fields`. Observe how results change; restore a shared analyzer mapping and compare.

**Expected outcome:** understand that `cross_fields` works best when fields share compatible analyzers.

### Exercise 6 — Ranking Evaluation

Prepare at least 20 queries and relevance judgments for product search. Compare the three query types, various boosts, and tie breakers. Compute Precision@5 or MRR, and measure p95 latency.

**Expected outcome:** choose a strategy backed by measurable quality and performance metrics.

### Exercise 7 — Building a Java Service

Write one method for product search using `best_fields` and one method for person search using `cross_fields`. Add input limits, category filtering, and response tests.

**Expected outcome:** separate queries by business intent without letting clients control the field list arbitrarily.

## 19. Self-Check Questions

1. What need does `multi_match` solve that single-field `match` does not address directly?
2. At what unit of combination do `best_fields`, `most_fields`, and `cross_fields` differ?
3. Why is `best_fields` considered field-centric?
4. How does `dis_max` combine scores from multiple fields?
5. Does `tie_breaker` change the score or the match condition?
6. When is `most_fields` appropriate for multi-fields?
7. Why should scores not be summed arbitrarily across title, SKU, and description?
8. Why can `best_fields + operator: and` fail to find a person whose first and last names are in two separate fields?
9. How does `cross_fields` handle terms distributed across fields?
10. What is the purpose of blended term statistics?
11. What happens when fields in `cross_fields` use different analyzers?
12. Do `operator` and `minimum_should_match` share the exact same scope across all types?
13. How does `bool.minimum_should_match` differ from `multi_match.minimum_should_match`?
14. Why is `cross_fields` not a SQL JOIN?
15. Why should keyword/date/number fields usually be excluded from full-text `multi_match`?
16. When should a `nested query` wrapping `multi_match` be used?
17. Does field boost carry probabilistic meaning or is it just a ranking coefficient?
18. What problems do `_explain` and Profile API help diagnose?
19. Which metrics can be used to compare relevance and performance?
20. Why should separate queries exist for product search, person names, and multi-analyzer titles?

## 20. Key Takeaways

Choose `multi_match.type` according to how your data is structured: **`best_fields`** when one field should hold most of the signal and you want to prioritize the best field; **`most_fields`** when multiple fields are complementary representations of the same content whose scores should be summed; **`cross_fields`** when terms can span component fields of the same entity. Field boosts, `operator`, `minimum_should_match`, and analyzers collectively determine actual results, so they must be tested together.

In the Elasticsearch module, `multi_match` is part of Query DSL and relevance scoring. When combining it with mappings, analyzers, nested data, filters, aggregations, and Java/Spring Data Elasticsearch, start from user query patterns, pick the right fields, measure result quality, and monitor costs on a representative corpus. **There is no single best type for every query; the right type is the one that faithfully reflects your data structure and search intent.**
