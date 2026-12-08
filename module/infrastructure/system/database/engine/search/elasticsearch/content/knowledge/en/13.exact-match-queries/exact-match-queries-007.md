# Prefix, Wildcard, Regexp, and Term Expansion Costs

## 1. When Do You Need Pattern Matching Instead of Exact Full-Value Matching?

In the **Exact Match Queries** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, we use `term` and `terms` to look up a specific keyword value. However, in real-world applications, users do not always know the full code or string they want to find.

For example, a product management system has these SKUs:

```text
HP-0007/XL
HP-0008/XL
HP-0100/L
KB-0010
KB-0011
MS-0020
```

Users may want to find all SKUs starting with `HP-`, codes containing `0007` in the middle, or codes following a pattern of two letters, a hyphen, four digits, and a size suffix. An observability system may also need to search for substrings in URLs, file paths, or logs.

These are **pattern matching** problems. Elasticsearch provides three common queries:

- **Prefix query:** finds terms starting with a given prefix.
- **Wildcard query:** finds terms matching a pattern with `*` and `?` wildcards.
- **Regexp query:** finds terms matching a regular expression based on Lucene's automaton syntax.

These belong to **multi-term queries**: a single pattern can match many terms in Lucene's term dictionary. Consequently, cost depends not only on the number of returned documents, but also on the number of terms inspected, how the query is rewritten, and how many postings must be read.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish exact matching via `term` from `prefix`, `wildcard`, and `regexp`.
2. Predict when a query may expand into many terms.
3. Explain why short prefixes and leading wildcards are usually expensive.
4. Read Lucene regexp syntax and distinguish it from PCRE/JavaScript regex.
5. Use `index_prefixes`, `search_as_you_type`, or the `wildcard` field type when appropriate.
6. Understand query rewrite, constant score, and the `search.allow_expensive_queries` setting.
7. Measure cost using the Profile API, node stats, and controlled benchmarks.
8. Select the right search strategy for SKUs, product names, URLs, logs, and machine-generated data.

## 2. Term Dictionary and the Concept of Term Expansion

Lucene stores indexed terms in a per-segment dictionary structure. A `keyword` field typically treats the entire value as a single term; a `text` field can produce multiple terms after the analyzer tokenizes the text.

Example terms for the `sku` field:

```text
HP-0007/XL
HP-0008/XL
HP-0100/L
KB-0010
KB-0011
MS-0020
```

A `term` query for `HP-0007/XL` targets **one term value**. By contrast, a `prefix` query for `HP-` can match three terms. The query must identify matching terms and combine their corresponding postings to locate documents.

### 2.1. How Multi-Term Queries Operate at a High Level

```mermaid
flowchart TB
    Q["Prefix / Wildcard / Regexp pattern"] --> A["Build automaton / pattern representation"]
    A --> D["Scan or intersect with term dictionary"]
    D --> T["Matching term set"]
    T --> P["Read postings for matching terms"]
    P --> R["Matching document set"]
    R --> W["Rewrite / scoring / fetch"]
```

This is a conceptual diagram. Implementation details depend on query type, Lucene, and Elasticsearch version. The key takeaway is that **one pattern can match very many terms**, even when the final result contains only a few documents.

- Prefix `HP-` can expand into SKUs starting with `HP-`.
- Wildcard `HP-00*` can also match multiple terms.
- Wildcard `*0007*` lacks a fixed prefix, making it difficult to narrow the range of terms to inspect.
- Regexp `HP-[0-9].*` can match a large set of terms starting with `HP-`.

### 2.2. Cost Is Not Just the Hit Count

A query returning 10 documents can still be expensive if it must inspect hundreds of thousands of terms. Conversely, a long, rare prefix can be fast even if it returns slightly more hits.

Factors affecting cost:

- **Length and selectivity of the pattern:** more specific prefixes typically narrow down terms further.
- **Field cardinality:** number of distinct term values.
- **Term distribution:** many terms sharing the same prefix or pattern.
- **Shard/segment count:** the query executes across relevant shards and can repeat work per segment.
- **Rewrite strategy:** how the term set is converted into an internal query.
- **Matching document count and postings:** volume of documents processed after locating terms.
- **Concurrent load:** CPU, heap, thread pools, caches, and I/O may be under contention.

Never judge a query solely by `hits.total` or the timing of a single isolated request.

## 3. How Exact Match, Prefix, Wildcard, and Regexp Differ

| Query | Meaning | Example pattern | Illustrative result |
| --- | --- | --- | --- |
| `term` | Matches exactly one term | `HP-0007/XL` | Only the exact full-string code |
| `prefix` | Term starts with a string | `HP-` | HP codes |
| `wildcard` | Term matches a pattern with `*`/`?` | `HP-00*` | HP-00... codes |
| `regexp` | Term matches an automaton expression | `HP-[0-9]{4}/(XL|L)` | Codes following the regex structure |

**Selection rule:** if you know the full value, use `term`. If you only know the start of the string, prefer `prefix`. Only use `wildcard` or `regexp` when business requirements truly demand more flexible patterns.

A more flexible query is not automatically better. Each extra degree of flexibility typically broadens the set of candidate terms and makes cost less predictable.

## 4. Preparing the Lab Index

Let's create the `sku-pattern-lab` index with `sku` as `keyword` to preserve codes intact, and `product_name` and `description` as `text` to demonstrate full-text search.

```http
PUT /sku-pattern-lab
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "product_name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "description": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

Ingest sample data:

```http
PUT /sku-pattern-lab/_doc/1?refresh=wait_for
{
  "sku": "HP-0007/XL",
  "product_name": "Tai nghe Bluetooth chống ồn",
  "description": "Tai nghe không dây cho văn phòng",
  "category": "audio",
  "created_at": "2026-11-01"
}

PUT /sku-pattern-lab/_doc/2?refresh=wait_for
{
  "sku": "HP-0008/XL",
  "product_name": "Tai nghe chụp tai",
  "description": "Tai nghe có đệm tai mềm",
  "category": "audio",
  "created_at": "2026-11-02"
}

PUT /sku-pattern-lab/_doc/3?refresh=wait_for
{
  "sku": "HP-0100/L",
  "product_name": "Tai nghe gaming",
  "description": "Tai nghe có micro cho chơi game",
  "category": "audio",
  "created_at": "2026-11-03"
}

PUT /sku-pattern-lab/_doc/4?refresh=wait_for
{
  "sku": "KB-0010",
  "product_name": "Bàn phím cơ",
  "description": "Bàn phím có switch cơ học",
  "category": "accessories",
  "created_at": "2026-11-04"
}

PUT /sku-pattern-lab/_doc/5?refresh=wait_for
{
  "sku": "KB-0011",
  "product_name": "Bàn phím không dây",
  "description": "Bàn phím Bluetooth nhỏ gọn",
  "category": "accessories",
  "created_at": "2026-11-05"
}

PUT /sku-pattern-lab/_doc/6?refresh=wait_for
{
  "sku": "MS-0020",
  "product_name": "Chuột không dây",
  "description": "Chuột quang cho máy tính",
  "category": "accessories",
  "created_at": "2026-11-06"
}
```

In the lab, `refresh=wait_for` makes data visible to queries immediately after writing. When ingesting many documents in production, do not force a refresh on every document.

Check mapping and data:

```http
GET /sku-pattern-lab/_mapping
GET /sku-pattern-lab/_count
```

If the index contains only the six sample documents and all requests succeeded, the expected count is 6.

## 5. Prefix Query: Finding Terms Starting with a String

A prefix query finds terms whose beginning matches a specified value:

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "prefix": {
      "sku": {
        "value": "HP-"
      }
    }
  }
}
```

Expected results are documents `1`, `2`, and `3`. Shorthand syntax can be used:

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "prefix": {
      "sku": "HP-"
    }
  }
}
```

### 5.1. Prefix Matches Term Beginnings, Not Substrings

| Pattern | Does `HP-0007/XL` match? | Reason |
| --- | --- | --- |
| `HP-` | Yes | Term starts with `HP-` |
| `HP-0007` | Yes | Term starts with this entire prefix |
| `0007` | No | `0007` is not at the start of the term |
| `XL` | No | `XL` is at the end of the term |
| `HP-0007/XL` | Yes | A prefix equal to the full term also matches |

If a user types a substring from the middle, `prefix` will not match. Consider wildcard, n-gram, a `wildcard` field, or a dedicated search field; do not treat `prefix` as contains search.

### 5.2. Prefix on `text` vs. `keyword` Fields

A prefix query is a term-level query. It operates on indexed terms:

- On `keyword`, this is typically the entire value after any normalizer.
- On `text`, it checks tokens generated by the analyzer, not the original full sentence.

For instance, `product_name` is analyzed into tokens `tai`, `nghe`, `bluetooth`. A prefix `blu` can match the token `bluetooth`; that does not mean the product name starts with `blu`.

If you need autocomplete across words or by position in a sentence, use a `search_as_you_type` model or an appropriate analyzer, rather than assuming a prefix on `text` always carries full-string prefix semantics.

### 5.3. Case Sensitivity and Normalizers

The `sku` field has no normalizer, so `prefix` with `hp-` does not match `HP-0007/XL` by default. You can design a separate lowercased field or use `case_insensitive` in supported versions/queries.

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "prefix": {
      "sku": {
        "value": "hp-",
        "case_insensitive": true
      }
    }
  }
}
```

`case_insensitive` handles letter-case differences within query/version semantics; it does not strip Vietnamese diacritics, perform full Unicode normalization, or turn an identifier field into a canonical key. Verify compatibility for your running version.

## 6. Prefix Queries and Term Expansion Cost

A prefix query needs to find terms in the dictionary starting with a given prefix. A specific prefix can narrow the scope faster than a very short prefix:

```text
"HP-0007/"  -> narrower term scope
"HP-"       -> broader scope
"H"         -> can be very broad
```

In a large index, prefix `H` can match very many terms. Cost grows when:

- Many SKUs or codes share a prefix.
- The prefix is too short or very common.
- The field has high cardinality and many similar terms.
- The query executes across many shards.
- There are many segments and concurrent query load.
- Results require scoring/rewriting or fetching many documents.

You cannot conclude a long prefix is always fast solely from character count: what matters is **actual selectivity in the term dictionary**.

### 6.1. Are Prefix Queries Always Expensive?

No. A prefix query can be quite efficient when the prefix is selective enough and the index fits well. However, a very short prefix on a field with millions of distinct terms can be costly.

Some configurations/versions allow optimizing prefixes via `index_prefixes`. Without suitable optimization, a prefix query may be treated as an expensive query when `search.allow_expensive_queries=false`. Verify actual behavior by version and mapping.

## 7. Optimizing Prefixes with `index_prefixes`

For `text` fields with frequent prefix queries, the `index_prefixes` mapping parameter can build an auxiliary structure storing prefixes within a configured length range. Prefix queries within the indexed range can use that structure instead of expanding terms across the entire field.

Example code field using the `keyword` analyzer to keep the entire string as one term:

```http
PUT /sku-prefix-optimized-lab
{
  "mappings": {
    "properties": {
      "sku_prefix": {
        "type": "text",
        "analyzer": "keyword",
        "index_prefixes": {
          "min_chars": 2,
          "max_chars": 10
        }
      }
    }
  }
}
```

Index a document:

```http
PUT /sku-prefix-optimized-lab/_doc/1?refresh=wait_for
{
  "sku_prefix": "HP-0007/XL"
}
```

Prefix query:

```http
POST /sku-prefix-optimized-lab/_search
{
  "query": {
    "prefix": {
      "sku_prefix": {
        "value": "HP-00"
      }
    }
  }
}
```

Because `sku_prefix` uses the `keyword` analyzer, the string is treated as a single term. `index_prefixes` adds auxiliary data for prefixes between `min_chars` and `max_chars`; specific bounds should be chosen according to common pattern lengths.

### 7.1. Trade-offs of `index_prefixes`

Advantages:

- Prefix queries within the configured range can be optimized.
- Can avoid expanding across the entire term dictionary in appropriate cases.
- Useful when autocomplete/prefix search is a frequent workload.

Trade-offs:

- Increases index size by storing additional prefix terms.
- Increases ingest and merge cost.
- Prefixes shorter than `min_chars` or longer than the optimized range may not benefit as expected.
- Does not solve substring matching in the middle of a string.
- Does not turn a `text` field into an exact `keyword` field with full doc values/sort semantics.

Do not add `index_prefixes` to every field. Use it only when workload and benchmarks show prefix queries are a genuine requirement.

### 7.2. When to Use `search_as_you_type`?

For product names or titles requiring word-based autocomplete, the `search_as_you_type` field type generates subfields supporting prefixes and token order, commonly queried with `multi_match` of type `bool_prefix`.

```http
PUT /product-autocomplete-lab
{
  "mappings": {
    "properties": {
      "name": {
        "type": "search_as_you_type"
      }
    }
  }
}
```

Query:

```http
POST /product-autocomplete-lab/_search
{
  "query": {
    "multi_match": {
      "query": "tai nghe blu",
      "type": "bool_prefix",
      "fields": [
        "name",
        "name._2gram",
        "name._3gram"
      ]
    }
  }
}
```

This differs from a prefix query on a keyword SKU. `search_as_you_type` suits multi-word text suggestions; identifiers that must stay intact typically need a separate design.

## 8. Wildcard Query: Using `*` and `?` for Patterns

The wildcard query supports two primary wildcards:

- `*`: matches zero or more characters.
- `?`: matches exactly one character.

Example:

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "wildcard": {
      "sku": {
        "value": "HP-00*"
      }
    }
  }
}
```

The query is expected to match `HP-0007/XL` and `HP-0008/XL`. You can use `?`:

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "wildcard": {
      "sku": {
        "value": "HP-000?/XL"
      }
    }
  }
}
```

Here `?` represents exactly one character. The pattern can match any SKU with any single character at that position.

### 8.1. Leading Wildcards Are Usually Expensive

Compare:

```text
"HP-00*"   -> has a fixed prefix "HP-00"
"*0007*"   -> has no fixed prefix
"*XL"      -> only the suffix is known
```

With `HP-00*`, the system can leverage the fixed beginning to bound candidate terms. With `*0007*`, virtually any term is a potential candidate because the string can start with any character. This can force the query to scan a very broad set of terms.

Therefore, **leading wildcards** are among the patterns most prone to high cost on high-cardinality keyword fields. A short pattern like `*a*` can be especially broad.

### 8.2. Wildcard on `text` Fields

If the `description` field is `text`, a wildcard query operates on **terms produced by the analyzer**, not directly on the entire raw `_source` content.

For example, wildcard `blu*` can match the token `bluetooth`. However, wildcard `*bluetooth*` is not a general way to match substrings in arbitrary raw sentences, because punctuation, tokenization, casing, and analyzer rules have already acted beforehand.

If you need pattern matching across an entire string, use an appropriate `keyword` field or a field type dedicated to pattern search.

### 8.3. Case-Insensitive Wildcards

Some versions support the `case_insensitive` option:

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "wildcard": {
      "sku": {
        "value": "hp-00*",
        "case_insensitive": true
      }
    }
  }
}
```

This option enables case insensitivity within the query's semantics. It does not replace a normalizer for aggregations/sorting and does not automatically handle Unicode folding or language-specific rules.

### 8.4. Wildcard Queries Can Be Restricted

Wildcard queries are often classified as expensive queries. When a cluster sets `search.allow_expensive_queries=false`, the query may be rejected. This is a resource-protection guardrail, not a syntax error.

Do not disable this limit cluster-wide just so one search screen using `*substring*` can run. Review the index model, patterns, field types, and workload first.

## 9. The `wildcard` Field Type for Machine-Generated Data

For logs, URLs, paths, stack traces, or machine-generated strings with high cardinality and flexible pattern needs, Elasticsearch provides the `wildcard` field type.

This field type is designed for grep-like queries over long strings/many distinct values. Internally it uses an n-gram structure to filter candidates and then verifies against the full value; exact implementation details depend on version.

Example mapping:

```http
PUT /application-logs-lab
{
  "mappings": {
    "properties": {
      "service": {
        "type": "keyword"
      },
      "message": {
        "type": "wildcard"
      },
      "timestamp": {
        "type": "date"
      }
    }
  }
}
```

Index a log entry:

```http
PUT /application-logs-lab/_doc/1?refresh=wait_for
{
  "service": "checkout",
  "message": "Request failed: upstream timeout at /api/v2/orders",
  "timestamp": "2026-11-20T10:30:00Z"
}
```

Search for a substring:

```http
POST /application-logs-lab/_search
{
  "query": {
    "wildcard": {
      "message": {
        "value": "*upstream timeout*"
      }
    }
  }
}
```

### 9.1. When Is the `wildcard` Field Useful?

- Long log/message fields with many nearly unique values.
- Operators need to search for substrings or patterns in logs.
- Wildcard/regexp queries on ordinary `keyword` fields have become a bottleneck.
- You do not need to use the field like a regular `keyword` for sorting/`terms` aggregations.

### 9.2. Do Not Replace `keyword` with `wildcard` Everywhere

`wildcard` is not the default choice for SKUs, categories, statuses, or fields needing ordinary aggregations/sorting. For exact lookups, `keyword` is usually better. For full-text search, a `text` analyzer is the right tool.

An index can store two fields for the same data if needed:

- `message_text` of type `text` for word-based search.
- `message_pattern` of type `wildcard` for string/pattern search.

Duplicating fields increases storage size and ingest cost; create both only when the workload genuinely requires both semantics.

## 10. Regexp Query: Regular Expressions in Lucene

The regexp query lets you describe more complex patterns than wildcard. For example, find SKUs shaped as two letters, a hyphen, four digits, and a `/XL` or `/L` suffix:

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "regexp": {
      "sku": {
        "value": "[A-Z]{2}-[0-9]{4}/(XL|L)"
      }
    }
  }
}
```

In the sample dataset, this pattern matches the three HP SKUs: `HP-0007/XL`, `HP-0008/XL`, and `HP-0100/L`. Both KB SKUs do not match because they lack the `/XL` or `/L` suffix.

### 10.1. Lucene Regexp Is Not PCRE

Elasticsearch uses regexp syntax based on **Lucene automata**, not full PCRE, JavaScript, or Java Pattern syntax.

Some common operators:

| Symbol | General meaning in Lucene regexp syntax |
| --- | --- |
| `.` | Any single character |
| `?` | 0 or 1 occurrence of the preceding expression |
| `*` | 0 or more occurrences |
| `+` | 1 or more occurrences |
| `{n}` | Exactly n occurrences |
| `{n,m}` | From n to m occurrences |
| `[abc]` | One character from the set |
| `[0-9]` | One digit |
| `(a|b)` | One of the branches |
| `~` | Complement in automaton syntax |
| `&` | Intersection in automaton syntax |

The table covers basic operators; full syntax has its own rules. Do not assume Lucene regexp supports lookahead, lookbehind, backreferences, or all PCRE extensions.

### 10.2. Regexp Matches the Entire Term

A regexp query is evaluated against the **entire term**, not automatically searching for a substring at any position.

- `HP-[0-9]{4}/XL` describes the entire term matching this structure.
- `.*HP.*` allows characters before and after `HP`, so it can match strings containing `HP`.
- `HP.*` finds terms starting with `HP`.

This is crucial when porting expressions from other languages to Lucene. If you write regexes out of a “find substring” habit, double-check how the pattern spans the full term.

### 10.3. Additional Pattern Examples

Codes with prefix `ORD:` and a numeric part:

```http
POST /orders/_search
{
  "query": {
    "regexp": {
      "order_code": {
        "value": "ORD:[0-9]{6}"
      }
    }
  }
}
```

Codes with one of two suffixes:

```http
POST /products/_search
{
  "query": {
    "regexp": {
      "sku": {
        "value": "HP-[0-9]{4}/(XL|L)"
      }
    }
  }
}
```

These examples assume the field is mapped as `keyword` and terms match the format of the expression. If a field has an analyzer or normalizer, term representations may differ from input; inspect the mapping and Analyze API.

### 10.4. Regexp Can Be Very Expensive

A regexp pattern is compiled into an automaton to locate matching terms. The more complex or broader the pattern, the more CPU and memory determining the term set can consume.

```text
.*              -> can match nearly every term
.*abc.*         -> no fixed prefix, broad scope
HP-.*           -> fixed prefix, typically more selective
HP-[0-9]{4}/XL  -> more specific pattern
```

It is not true that long regexps are always expensive or short regexps are always cheap. You must consider **the language described by the pattern** and the field's cardinality.

### 10.5. Limiting Automaton Complexity

The regexp query has a `max_determinized_states` parameter to cap the number of automaton states after determinization. This limit protects against expressions of excessive complexity; raising the limit simply to make a query run is not a default optimization measure.

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "regexp": {
      "sku": {
        "value": "HP-[0-9]{4}/(XL|L)",
        "max_determinized_states": 10000
      }
    }
  }
}
```

The value in the example illustrates a common bound; check the defaults and supported limits in your specific version. If an expression exceeds the threshold, simplify the pattern or change the search design before raising the limit.

## 11. Query Rewrite: How Does a Pattern Become an Internal Query?

Prefix, wildcard, and regexp are multi-term queries. After matching terms are identified, the query is **rewritten** into an internal execution representation.

Some common rewrite strategies:

| Strategy | Idea |
| --- | --- |
| `constant_score` | Matching document set receives a fixed score, without computing individual scores per expanded term |
| `scoring_boolean` | Converts terms into a scored Boolean query |
| `constant_score_blended` | Combines constant score characteristics with blended term statistics handling where appropriate |
| `top_terms_N` | Selects only the top N terms per supported rewrite rules |
| `top_terms_boost_N` | Uses the top N terms with corresponding boosts |

Available rewrite mode names and behavior depend on query type and version. Not every strategy fits every scenario.

Example using constant score:

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "constant_score": {
      "filter": {
        "prefix": {
          "sku": "HP-"
        }
      },
      "boost": 1.0
    }
  }
}
```

`constant_score` is helpful when the pattern is only used as a filtering condition and individual expanded terms do not need to contribute differing relevance. However, this wrapper **does not eliminate the cost of finding the matching term set**; it changes how matching documents are scored.

### 11.1. Why Scoring May Be Unnecessary

When a user enters a SKU prefix, the goal is usually to find codes starting with that string. If three SKUs match, there is rarely a clear reason for one expanded term to score higher than another solely because of Lucene term statistics.

You can place the query in filter context or use constant score. If results need to be ordered by date, price, or SKU, use an explicit `sort`.

### 11.2. Top-Terms Rewrite Can Alter Results

Some top-terms rewrites keep only a limited number of terms. This can be helpful in some scoring queries, yet it may **not cover every matching term**. If business requirements demand returning every SKU starting with a prefix, do not choose a term-limiting rewrite without understanding its impact.

Do not change rewrite modes to “make a query faster” before confirming results remain complete and semantically accurate.

## 12. `search.allow_expensive_queries` and Cluster Protection

Elasticsearch has the `search.allow_expensive_queries` setting to block certain queries capable of heavy resource consumption. When set to `false`, queries such as wildcard, regexp, or unoptimized prefix queries may be rejected.

Inspect cluster settings:

```http
GET /_cluster/settings?include_defaults=true&flat_settings=true
```

If administratively permitted and needing to test in a lab, you can configure temporarily:

```http
PUT /_cluster/settings
{
  "transient": {
    "search.allow_expensive_queries": false
  }
}
```

Perform this only in a test environment with admin privileges. In production, toggling this is a cluster-level decision that affects other applications.

### 12.1. When Can Prefix Still Run?

A prefix query can be optimized using `index_prefixes`. In cases where the mapping supports this optimization, prefix queries may still execute even when expensive queries are restricted. Exact behavior should be verified against your version and indexed prefix range.

### 12.2. Is a Rejected Wildcard/Regexp a Mapping Error?

Not necessarily. The mapping may be correct while the cluster is blocking expensive queries. Check the error response, cluster settings, and field type before changing mappings.

Enabling `search.allow_expensive_queries=true` globally just to make one screen work is discouraged. Instead, adjust the pattern, optimize the field, or use a different search structure.

## 13. Comparing Solutions for Optimizing Prefix and Pattern Search

| Mechanism | Best suited for | Trade-offs |
| --- | --- | --- |
| `index_prefixes` | Frequent prefix queries on a `text` field | Increases index size and ingest cost; bounded prefix length range |
| `search_as_you_type` | Multi-word text autocomplete | Creates multiple subfields/terms; requires `bool_prefix` query |
| Edge n-gram analyzer | Custom autocomplete/prefixes | Increases token count and index size; requires matching search analyzer |
| `wildcard` field type | Pattern/substring search on logs or machine strings | Does not replace keyword/text for all use cases; dedicated storage/index cost |
| Keyword + prefix query | Identifiers starting with a string | Effective when prefix is selective; depends on cardinality |
| Keyword + wildcard/regexp | Flexible patterns across full terms | Can expand many terms and consume CPU |
| Normalized auxiliary search field | Searches following canonical rules | Increases mapping/storage; must preserve source semantics |

### 13.1. Edge N-Gram: Trading Index-Time Work for Faster Queries

Edge n-gram generates token prefixes at index time. For example, from the token `bluetooth`, min gram 2 and max gram 5 can generate `bl`, `blu`, `blue`, `bluet`, and other valid prefixes.

This mechanism helps autocomplete but increases the number of indexed terms. You must configure separate index and search analyzers so regular queries are not unintentionally broken into n-grams.

Do not use n-grams on every field just because it makes autocomplete easy; storage and merge costs can be substantial.

### 13.2. Substring Search with N-Grams Differs from Prefix

Prefix cares about the **start of the string**. N-grams can generate character slices at any position, suiting contains search. However, substring search typically has high indexing cost and requires minimum-length controls to avoid excessive matches.

If users need to search for `0007` in the middle of a SKU, clarify whether that is a frequent workflow or a rare support utility. A leading `*` wildcard query should never become the default for every request.

## 14. Choosing Queries by Data Type

| Data | Requirement | Suggestion |
| --- | --- | --- |
| Full SKU | Look up exact code | `keyword` + `term` |
| Partial SKU (first few characters) | Prefix suggestions | `keyword` + `prefix`; consider `index_prefixes`/search field |
| SKU needing middle substring search | Contains search | `wildcard` field or n-grams after benchmarking |
| Full email | Exact lookup | `keyword` + `term`, explicit casing policy |
| Product name | Word search | `text` + analyzer + `match` |
| Autocomplete title | Multi-word suggestions | `search_as_you_type` + `bool_prefix` |
| Long logs | Substring/pattern search | `wildcard` field or log search design |
| Formatted codes | Shape/pattern matching | `regexp` when needed; input validation should still run in the app |
| Dates/numbers | Value intervals | `date`/numeric type + `range` |

Regexp in Elasticsearch is a term-querying tool, **not the sole validation tool**. If you need to reject malformed SKUs on write, validate in the application or ingest pipeline; do not wait until query time to discover them.

## 15. Measuring Cost with the Profile API

The Profile API provides details of query execution on shards. You can use it to observe prefix/wildcard/regexp behavior in a lab environment.

Profile prefix:

```http
POST /sku-pattern-lab/_search
{
  "profile": true,
  "query": {
    "prefix": {
      "sku": {
        "value": "HP-"
      }
    }
  }
}
```

Profile wildcard:

```http
POST /sku-pattern-lab/_search
{
  "profile": true,
  "query": {
    "wildcard": {
      "sku": {
        "value": "*0007*"
      }
    }
  }
}
```

Profile regexp:

```http
POST /sku-pattern-lab/_search
{
  "profile": true,
  "query": {
    "regexp": {
      "sku": {
        "value": "HP-[0-9]{4}/(XL|L)"
      }
    }
  }
}
```

### 15.1. Profile Is Not End-to-End Latency

Profile focuses on shard-level query execution. It does not measure full network transit, client queues, serialization, all fetch operations, or user-perceived latency. Profile also adds overhead, so enable it only for targeted diagnostics.

Combine with:

- Client latency p50/p95/p99.
- Elasticsearch `took`.
- Participating shard and segment counts.
- CPU, heap, GC, and search thread pool metrics.
- Query profile breakdown.
- Timeout/rejection rates.
- Actual term set and matching document counts.

### 15.2. Inspecting Node Stats and Thread Pools

```http
GET /_nodes/stats/indices/search,thread_pool,jvm,fs?pretty
GET /_cat/nodes?v&h=name,cpu,heap.percent,ram.percent
GET /_cat/thread_pool/search?v
```

These APIs help identify busy nodes, search queues/rejections, and memory pressure. Exact metric names and structures may differ across versions. Use deltas of counters over time rather than looking at a single cumulative value.

## 16. Controlled Pattern Query Benchmarking

A useful benchmark compares patterns on the same dataset and configuration:

| Test group | Query | Question |
| --- | --- | --- |
| Exact baseline | `term: HP-0007/XL` | Baseline for exact lookup |
| Long prefix | `prefix: HP-0007` | How does a selective prefix perform? |
| Short prefix | `prefix: H` | How much larger is the expanded term set? |
| Prefixed wildcard | `HP-00*` | How does a fixed prefix bound the scope? |
| Leading wildcard | `*0007*` | What is the cost without a fixed prefix? |
| Specific regexp | `HP-[0-9]{4}/XL` | Is a specific automaton efficient? |
| Broad regexp | `.*` | Why must overly broad patterns be avoided? |

### 16.1. Benchmark Data Must Be Representative

Six lab documents are only for checking correctness. For benchmarking, generate a larger dataset reflecting:

- Actual field cardinality.
- Ratio of common vs. rare prefixes.
- String lengths.
- Shard/segment counts and node count.
- Read/write ratios, refreshes, and merges.
- Concurrent load and response sizes.

Do not cite assumed millisecond figures in conclusions. Record real measurements, iteration counts, warm/cold state, configuration, and version.

### 16.2. Measure Percentiles Rather Than Single Runs

A suggested procedure:

1. Run warm-up iterations to stabilize JIT/caches if targeting steady state.
2. Send an equal number of requests per query.
3. Collect client latency and `took` for each run.
4. Compute p50, p95, p99, and throughput.
5. Monitor CPU, heap/GC, queues, timeouts, and rejections.
6. Repeat while ingest or merges are running if production has concurrent write workloads.
7. Compare result accuracy and completeness, not just speed.

Do not attempt to drop OS caches on shared hosts to simulate cold benchmarks; doing so affects other processes and can skew representativeness.

## 17. Common Mistakes and How to Handle Them

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Using `*term*` wildcard for every search | Can inspect a very broad set of terms | Clarify whether prefix or substring is truly needed |
| Using regexp thinking more flexibility is always better | Complex automaton and large term expansion | Use the simplest pattern meeting business needs |
| Running prefix on a `text` field thinking it matches full-sentence prefix | Query runs on tokens, not source string | Use `keyword` or `search_as_you_type` per goal |
| Using `term` for product names needing full-text | Misses token/analyzer semantics | Use `match` on `text` |
| Enabling expensive queries cluster-wide to fix one screen | Increases resource risk for all apps | Optimize mapping/query and access scope |
| Raising `max_determinized_states` arbitrarily | Allows heavier resource-consuming patterns | Simplify regexp and benchmark |
| Using `wildcard` field for every keyword | Increases index cost and can lose needed features | Keep `keyword` for exact/sort/aggregations |
| Adding `index_prefixes` to every field | Increases disk size and ingest cost | Optimize only fields with clear prefix workloads |
| Using n-grams without separating index/search analyzers | Wrong query semantics, overly broad matches | Design separate analyzers and test `_analyze` |
| Judging queries solely by `hits.total` | Ignores inspected term counts and latency | Use profile and metrics |
| Pasting PCRE regex directly into a `regexp` query | Unsupported syntax or different semantics | Convert to Lucene regexp syntax |
| Using pattern search as data validation | Bad data still gets indexed | Validate on ingest in app/pipeline |
| Leaving pattern input unbounded | Users submit overly broad or complex queries | Restrict length, characters, fields, and timeouts |

### 17.1. Designing Safe Search APIs

If an application exposes a SKU search endpoint:

- Separate exact, prefix, and contains modes into explicit choices.
- Enforce a minimum prefix length based on real data and requirements.
- Restrict wildcard/regexp or expose them only to authorized roles.
- Never allow clients to arbitrarily pick any field or index.
- Use builders/serializers to build Query DSL rather than string concatenation.
- Set timeouts, page size limits, and monitor rejections.
- Avoid leaking sensitive data in responses/logs.

An API can require a minimum number of characters before running a prefix search to prevent overly broad patterns; the exact threshold must be determined from data distribution and benchmarks.

## 18. Java and Spring Data Elasticsearch Integration

Java applications can build queries with the Elasticsearch Java API Client or Spring Data Elasticsearch. It is important to clearly separate exact, prefix, wildcard, and regexp modes in the service layer.

Pseudocode:

```java
// Pseudocode: exact builder/API depends on the client version.
Query exactSku(String sku) {
    return termQuery("sku", sku);
}

Query skuPrefix(String prefix) {
    return prefixQuery("sku", prefix);
}

Query skuPattern(String pattern) {
    return wildcardQuery("sku", pattern);
}

Query skuFormat(String luceneRegexp) {
    return regexpQuery("sku", luceneRegexp);
}
```

This is pseudocode illustrating the concept, not literal SDK helper methods. When implementing:

- Use the exact builder/query variant for your client version.
- Bound inputs, lengths, and permissions for pattern queries.
- Verify field mappings are `keyword`/`wildcard`/`text` as appropriate.
- Do not pass JavaScript/Java regex directly to Lucene regexp without checking syntax.
- Inspect cluster errors, especially when expensive queries are blocked.
- Measure latency and results on a representative index size.

In Spring Data Elasticsearch, Query objects can be built with Criteria/NativeQuery depending on version. If the Criteria API cannot express all regexp or rewrite options needed, use a native query/builder as appropriate. Never let controllers assemble raw JSON strings; build queries in validated and tested services/repositories.

## 19. Comprehensive Lab

This lab uses the `sku-pattern-lab` index from section 4. First confirm:

```http
GET /sku-pattern-lab/_count
GET /sku-pattern-lab/_mapping
```

### Exercise A — Exact Baseline

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "term": {
      "sku": "HP-0007/XL"
    }
  }
}
```

Expect document `1`. This serves as the exact-lookup baseline.

### Exercise B — Long and Short Prefixes

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "prefix": {
      "sku": "HP-00"
    }
  }
}
```

Then change the prefix to `H`. Compare hit counts and profiles on a larger dataset if evaluating performance. With a tiny lab, do not draw conclusions about production latency.

### Exercise C — Prefixed Wildcard vs. Leading Wildcard

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "wildcard": {
      "sku": "HP-00*"
    }
  }
}

POST /sku-pattern-lab/_search
{
  "query": {
    "wildcard": {
      "sku": "*0007*"
    }
  }
}
```

The two queries can return different result sets. Explain why the second query cannot easily leverage a fixed prefix.

### Exercise D — Format-Based Regexp

```http
POST /sku-pattern-lab/_search
{
  "query": {
    "regexp": {
      "sku": {
        "value": "HP-[0-9]{4}/(XL|L)"
      }
    }
  }
}
```

Expect the three HP SKUs in the sample data. Test the pattern `.*` in the lab and explain why it should never be allowed in a public endpoint.

### Exercise E — Testing the Expensive Query Guard

In a lab environment with administrative access, view the cluster setting:

```http
GET /_cluster/settings?include_defaults=true&flat_settings=true
```

If testing `search.allow_expensive_queries=false`, record which queries are accepted or rejected under your current version/mapping. Restore the setting to its original configuration after testing; never modify shared clusters without permission.

### Exercise F — Comparing Optimization Strategies

Create a `text` field with `index_prefixes` and compare prefix queries before/after. If product-name autocomplete is needed, create a `search_as_you_type` lab index and use `bool_prefix`. For long logs, try the `wildcard` field type. Measure index size and ingest throughput, not just query latency.

### Exercise G — Recording Evidence

| Query | Hit count | Client p50/p95 | Server took | CPU/heap | Conclusion |
| --- | ---: | --- | --- | --- | --- |
| exact term | … | … | … | … | … |
| long prefix | … | … | … | … | … |
| short prefix | … | … | … | … | … |
| prefixed wildcard | … | … | … | … | … |
| leading wildcard | … | … | … | … | … |
| specific regexp | … | … | … | … | … |

Fill in actual measurements from the cluster. Record document count, shard count, Elasticsearch version, mapping, and cache state so others can reproduce the findings.

## 20. Self-Check Questions

1. How does `prefix` differ from `term` in the number of terms it can match?
2. Why does a prefix query on a `text` field operate on tokens rather than the full `_source`?
3. What advantage does the pattern `HP-00*` have over `*0007*`?
4. What do the wildcards `*` and `?` mean in a wildcard query?
5. Why are leading wildcards usually expensive?
6. Does Elasticsearch's regexp query use PCRE or Lucene automaton syntax?
7. Does a regexp query match a substring or the entire term?
8. What does `max_determinized_states` limit?
9. How can query rewrite affect scoring and completeness?
10. Does `constant_score` eliminate the cost of term expansion?
11. How does `search.allow_expensive_queries=false` protect the cluster?
12. How does `index_prefixes` speed up prefixes and what are its trade-offs?
13. When is `search_as_you_type` more suitable than a prefix query on `keyword`?
14. What types of data is the `wildcard` field type designed for?
15. Why should you not use a `wildcard` field for every SKU/category?
16. What parts can the Profile API measure, and what can it not measure?
17. Which queries should be benchmarked before allowing contains search in production?

**Key Takeaways:** Prefix, Wildcard, and Regexp are all pattern-matching tools operating on indexed terms. Prefix fits when the beginning is known, wildcard supports `*`/`?` patterns, and regexp expresses complex rules in Lucene syntax. Cost depends on expandable term sets, cardinality, shards/segments, and rewrites; short patterns or leading wildcards carry higher risk. Prefer exact queries when full values are known, optimize prefixes with appropriate structures, reserve wildcard/regexp for controlled needs, and measure on representative data before deploying to production.
