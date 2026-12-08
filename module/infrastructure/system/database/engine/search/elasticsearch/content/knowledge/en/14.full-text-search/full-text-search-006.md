# Query String, Simple Query String, and User Syntax Handling

**Chapter:** Full-Text Search  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Scope:** Allowing users to search using syntax-based expressions; distinguishing `query_string` from `simple_query_string`; understanding operators, parentheses, phrases, wildcards, fuzziness, ranges, and escaping; restricting queried fields; handling malformed syntax and expensive query risks. This lesson connects analyzers, Query DSL, relevance scoring, and REST API/Java/Spring Data Elasticsearch integration.

## 1. The Problem: Users Want More Flexibility Than a Plain Text Input

A technical documentation portal stores thousands of articles. Users might enter simple or structured strings such as:

- `elasticsearch java`
- `"spring boot"`
- `title:elasticsearch AND status:published`
- `(java OR kotlin) AND spring`
- `title:elast* AND category:search`

These expressions represent distinct needs: searching multiple words, exact phrases, field restrictions, combining conditions, prefix matching, and excluding results. If an application passes the raw string straight into `match`, it will not interpret all of that advanced syntax.

Elasticsearch provides two queries commonly used for this search style:

- **`query_string`**: parses the string using Lucene-based Query String syntax; powerful and flexible, though malformed syntax can cause the entire query to fail.
- **`simple_query_string`**: provides a simpler syntax subset; ignores invalid syntax parts instead of failing strictly on parse errors like `query_string`.

Your query choice must fit the UI:

| UI Type | Suitable Approach |
|---|---|
| General search box where users type natural language | `match` or `multi_match` |
| Search box supporting a few basic operators | `simple_query_string` with a field allowlist and restricted `flags` |
| Advanced search for users familiar with Lucene syntax | `query_string` with documented syntax, validation, and limits |
| Form filters like status, date, price, tenant | Structured Query DSL: `term`, `terms`, `range`, `bool` |

**Never turn every user input into `query_string` by default.** Flexible query syntax helps power users, but also introduces risks of syntax errors, querying unintended fields, or triggering expensive queries.

### Learning Objectives

After this lesson, learners will be able to:

- Explain how `query_string` and `simple_query_string` differ.
- Read and write search expressions with AND, OR, NOT, phrases, grouping, ranges, boosts, wildcards, and fuzziness.
- Know which operators are supported by simple query syntax and how to restrict them with `flags`.
- Escape special characters at both the JSON and query parser layers properly.
- Restrict fields, operators, wildcards, fuzziness, and input sizes.
- Choose `match`, `multi_match`, `term`, `range`, or `bool` when structured Query DSL is safer and clearer.
- Inspect analyzers, parse errors, and performance using `_analyze`, `_validate/query`, `_explain`, and `profile`.
- Design advanced search in Java/Spring Data Elasticsearch without letting users control access boundaries.

## 2. Two Queries Reading Strings, with Different Contracts

| Characteristic | `query_string` | `simple_query_string` |
|---|---|---|
| Syntax set | Broad, following Query String / Lucene syntax | Simpler subset |
| Invalid syntax | Can return a parse error and fail the request | Ignores invalid syntax portions as supported by the parser |
| Field selector in expression | Supports `field:value` and field groups | Should usually specify fields via the `fields` property, not letting input select fields |
| Operators | AND, OR, NOT, `+`, `-`, parentheses, range, wildcard, fuzzy, regex, and others | Simple operators enabled via `flags`, e.g., `+`, `|`, `-`, phrase, prefix, fuzzy, and grouping |
| Flexibility | High | More controlled |
| Syntax error handling | Strict | Forgiving |
| Use case | Advanced search for syntax-aware users | Search boxes with a small supported operator set |

**"Forgiving" does not mean "completely safe".** `simple_query_string` can still build wildcard/fuzzy queries or search across many fields; you still need to control fields, flags, length, and cost.

### Query Selection Flow

~~~mermaid
flowchart TD
    A["Receive search input"] --> B{"Do users need advanced syntax?"}
    B -- "No" --> C["match / multi_match"]
    B -- "Some simple operators" --> D["simple_query_string"]
    B -- "Full Lucene syntax" --> E["query_string"]
    C --> F["Server-controlled fields and filters"]
    D --> G["Whitelist fields + flags + input limits"]
    E --> H["Validate syntax + whitelist + cost limits"]
    F --> I["Query DSL and execution"]
    G --> I
    H --> I
~~~

## 3. Mapping and Analyzers Determine How Strings Are Interpreted

The Query String parser does not replace mappings. After parsing the expression, Elasticsearch still analyzes values using the appropriate field and analyzer.

Example mapping:

~~~http
PUT /fulltext-query-lab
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
      "title": {
        "type": "text",
        "analyzer": "article_text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      },
      "body": {
        "type": "text",
        "analyzer": "article_text"
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "published_at": {
        "type": "date"
      },
      "price_cents": {
        "type": "long"
      }
    }
  }
}
~~~

Here:

- `title` and `body` are `text`, suitable for full-text queries and analyzers.
- `title.raw` is a `keyword` multi-field for exact matching/sorting if needed.
- `category` and `status` are `keyword` for exact value filtering.
- `published_at` is `date`, and `price_cents` is numeric.

For example, `query_string` can search `title:elasticsearch`, where `elasticsearch` is still analyzed per `title`'s configuration. A query on `status:published` is processed according to the keyword mapping.

Inspect the analyzer:

~~~http
POST /fulltext-query-lab/_analyze
{
  "field": "title",
  "text": "Elasticsearch Query String"
}
~~~

The analyzer's output determines which terms can match. If the analyzer lowercases, query terms are processed consistently with the field config; if the mapping changes, the same expression can yield different results.

## 4. Common `query_string` Syntax

Query String syntax is an expression language. You should understand what every symbol means before allowing users to enter it.

### 4.1. AND, OR, and NOT Operators

| Syntax | Meaning | Example |
|---|---|---|
| `AND` | Both sides must match | `java AND spring` |
| `OR` | Either side matches | `java OR kotlin` |
| `NOT` | Excludes the following term/clause | `java NOT legacy` |
| `+` | Following term/clause is required | `+java +spring` |
| `-` | Following term/clause is excluded | `java -legacy` |
| `&&` | Alternate AND form | `java && spring` |
| `||` | Alternate OR form | `java || kotlin` |

Examples:

~~~text
java AND spring
~~~

Finds documents containing both concepts according to the queried field's analyzer.

~~~text
java OR kotlin
~~~

Finds documents containing at least one of the two.

~~~text
+java -legacy
~~~

Requires the term `java` and excludes documents matching `legacy`.

**Precedence note:** When an expression has multiple operators, use parentheses to express intent clearly instead of relying on precedence rules users might forget.

### 4.2. Grouping Conditions with Parentheses

~~~text
(java OR kotlin) AND spring
~~~

Finds documents with `spring` and at least one of `java` or `kotlin`.

You can scope to a field:

~~~text
title:(java OR kotlin) AND body:spring
~~~

The first clause searches `title`; the second searches `body`. Field selectors must stay within the application's allowed field list. Never let users arbitrarily query internal or sensitive fields.

### 4.3. Positional Exact Phrase Search

~~~text
"spring boot"
~~~

Double quotes request a phrase query over the post-analyzer token stream. This is not a byte-for-byte comparison against raw JSON strings; the analyzer may still lowercase, drop stopwords, or transform tokens.

You can allow positional slack:

~~~text
"spring boot"~2
~~~

This is phrase slop, allowing tokens to sit near each other within an appropriate range. It does not mean the raw characters are separated by literally two spaces.

### 4.4. Wildcards and Prefixes

~~~text
elast*
~~~

Matches terms with the prefix `elast`, such as `elasticsearch` if indexed terms match.

~~~text
te?t
~~~

The `?` character represents a single character within a term under wildcard syntax.

Wildcard queries can be expensive, especially when:

- Using leading wildcards such as `*search`.
- The field has high cardinality or very many terms.
- The query expands across many fields.
- Users submit multiple wildcards in the same expression.

Do not enable leading wildcards in general search boxes without a clear need. You can set `allow_leading_wildcard: false` in `query_string`.

### 4.5. Fuzzy Queries

~~~text
elastisearch~1
~~~

Searches for terms close to `elastisearch` within an allowed edit distance. Fuzziness often helps with typos, but can expand into many terms and increase cost. Do not treat fuzziness as a complete spelling correction solution for Vietnamese.

Parameters such as `fuzziness`, `fuzzy_prefix_length`, and `fuzzy_max_expansions` must be bounded appropriately when using the Query String API.

### 4.6. Range Queries

Query String supports ranges with the following syntax:

| Syntax | Meaning |
|---|---|
| `price_cents:[100000 TO 500000]` | Both bounds inclusive |
| `price_cents:{100000 TO 500000}` | Both bounds exclusive |
| `price_cents:[100000 TO 500000}` | Lower bound inclusive, upper bound exclusive |
| `published_at:[2026-01-01 TO 2026-12-31]` | Date range per date mapping |

Example:

~~~text
price_cents:[100000 TO 500000] AND status:published
~~~

For application-generated price/date filter forms, prefer Query DSL `range` instead of forcing users to write range syntax inside a string:

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "range": {
      "price_cents": {
        "gte": 100000,
        "lte": 500000
      }
    }
  }
}
~~~

DSL has stronger type clarity and avoids date/number parsing errors from free-form expressions.

### 4.7. Term Boosting and Phrase Proximity

~~~text
title:elasticsearch^3
~~~

Boosting increases the weight of the `title:elasticsearch` branch relative to unboosted branches, though it does not guarantee a document ranks strictly at the top.

~~~text
"distributed search"~3
~~~

Allows a phrase match with slop. Higher slop can expand more results and affect performance.

### 4.8. Regex

Query String supports regex term matching using slash delimiters:

~~~text
title:/elastic.*/
~~~

Regex over the term dictionary can be very expensive, particularly with complex patterns or patterns expanding to many terms. Do not expose arbitrary regex to general users. If needed, allow only controlled patterns evaluated in staging.

## 5. Properly Escaping Special Characters

The Query String parser reserves several characters for syntax. When searching for those literal characters, escape them at the **query parser layer**.

Common reserved characters:

~~~text
+ - = && || > < ! ( ) { } [ ] ^ " ~ * ? : \ /
~~~

For example, searching for a term with plus signs:

~~~text
C\+\+
~~~

Searching for a string containing a colon:

~~~text
sku\:SKU-001
~~~

When the expression sits inside JSON, backslash is also the JSON escape character. Therefore, the JSON payload must contain **two backslashes** so the Query String parser receives one backslash:

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "query_string": {
      "query": "C\\+\\+",
      "fields": ["title", "body"]
    }
  }
}
~~~

There are two escaping layers:

1. The JSON parser turns two backslashes in the JSON string into one backslash.
2. The Query String parser uses that backslash to escape the `+` sign.

If your application serializes JSON via a library, pass the **expression string already escaped for the Query String parser** into the object and let the JSON serializer handle the JSON layer. Never concatenate JSON strings manually.

### 5.1. Escaping Is Not the Only Way to Handle Identifiers

If users need to search for `C++`, `node.js`, `SKU:001`, emails, or URLs, consider a dedicated `keyword` field and a `term` query. Using Query String to match every special character is usually more fragile than a dedicated field.

### 5.2. Do Not Confuse JSON Injection with Query Syntax Injection

A JSON serializer protects the JSON structure, **but does not strip Lucene syntax meaning** from the string. For instance, input like `foo OR status:private` can still be parsed as an expression if passed verbatim into `query_string`.

Therefore:

- Serialize JSON properly to avoid broken payloads.
- Choose the appropriate query type so plain text input cannot alter query structure.
- Restrict fields and operators.
- If you only need to search user-entered words, use `match`/`multi_match`.

## 6. `query_string`: Configuration and Practical Examples

### 6.1. Querying Across a Specified Field List

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "query_string": {
      "query": "(elasticsearch OR opensearch) AND java",
      "fields": [
        "title^3",
        "body",
        "category"
      ],
      "default_operator": "OR",
      "allow_leading_wildcard": false,
      "lenient": false
    }
  }
}
~~~

Explanation:

- `query`: validated and checked Query String expression from user/application.
- `fields`: allowed fields to search; `title^3` is boosted.
- `default_operator`: default operator between terms lacking an explicit operator. The default is usually OR; here it is stated explicitly for clarity.
- `allow_leading_wildcard: false`: blocks wildcards starting with `*` or `?`.
- `lenient: false`: does not ignore parse/format errors; data errors should surface.

Since the expression already uses explicit AND/OR, `default_operator` does not override those explicit operators.

### 6.2. Field Selectors in Expressions

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "query_string": {
      "query": "title:(elasticsearch OR lucene) AND status:published",
      "fields": ["title", "body", "category", "status"]
    }
  }
}
~~~

Field selectors `title:` and `status:` in the expression should be constrained by `fields` and the mapping. Do not allow users to freely query sensitive fields like `internal_notes`, `tenant_secret`, or non-searchable metadata fields.

If advanced search needs dedicated filter fields, consider turning UI filters into structured DSL rather than requiring users to type `status:published`.

### 6.3. `default_field` and `fields`

If `fields` is omitted, `query_string` uses the `index.query.default_field` setting; in many configurations its default is the wildcard `*`. This can cause an expression to expand over far more fields than the application intended.

Best practices:

- Specify `fields` explicitly on search endpoints.
- Set boosts based on relevance goals, e.g., title higher than body.
- Avoid wildcard field expansion on indexes with many fields.
- Never accept dynamic client-supplied fields without allowlist validation.

### 6.4. Analyzers and the Query Parser

`query_string` accepts `analyzer` to specify the analyzer applied to the query string. If omitted, Elasticsearch uses the appropriate analyzer from the field/default-field config. Inspect actual mappings to avoid index-time vs. search-time mismatches.

Example:

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "query_string": {
      "query": "\"spring boot\"",
      "fields": ["title", "body"],
      "analyzer": "article_text",
      "phrase_slop": 1
    }
  }
}
~~~

`phrase_slop` allows a positional offset within phrases. Only set it if product requirements demand it; large slop can broaden results and hurt performance.

### 6.5. `minimum_should_match`

For multi-term queries with OR, you can require a minimum count or ratio of clauses to match:

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "query_string": {
      "query": "java spring elasticsearch",
      "fields": ["title", "body"],
      "default_operator": "OR",
      "minimum_should_match": "2"
    }
  }
}
~~~

This example requires at least two of the generated terms/clauses to match. Exact semantics depend on how the parser builds clauses and the expression structure; when exact mandatory logic is needed for forms, build a `bool` query rather than relying on a free-form expression.

### 6.6. `lenient` Is Not an "Ignore All Errors" Mode

`lenient: true` can ignore certain data-type conversion errors, such as an unparseable query value against a numeric/date field. It does not make arbitrary invalid Lucene syntax valid and can also mask mapping or input errors that the application should report to users.

Keep `lenient: false` when issues must be detected clearly; if enabling lenient, have a clear rationale, logging, and tests.

## 7. `simple_query_string`: A Simpler Syntax Subset

### 7.1. Basic Operators

Simple Query String supports a simpler operator set. Common operators:

| Symbol | Meaning |
|---|---|
| `+` | AND / required term |
| `|` | OR |
| `-` | NOT / exclude term |
| `"` | Phrase |
| `*` | Prefix wildcard at the end of a term |
| `~N` | Fuzzy term or phrase proximity |
| `()` | Expression grouping |
| Backslash (`\`) | Escape special characters |

Examples:

~~~text
java +spring -legacy
~~~

Requires `spring`, searches `java` per expression logic, and excludes `legacy` per enabled operators. When designing a search box, document clearly in user help what `+`, `|`, and `-` mean.

~~~text
"spring boot" | "quarkus"
~~~

Matches either phrase.

~~~text
(java | kotlin) + backend
~~~

Matches `backend` and at least one of `java` or `kotlin`.

### 7.2. REST API Example

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "simple_query_string": {
      "query": "\"spring boot\" | elasticsearch -legacy",
      "fields": ["title^3", "body"],
      "default_operator": "or",
      "flags": "AND|OR|NOT|PREFIX|PHRASE|PRECEDENCE|ESCAPE|FUZZY|NEAR"
    }
  }
}
~~~

In this example, `fields` defines the search scope; `flags` restricts which operators are enabled. Verify flag names against your Elasticsearch version and specific features; do not enable `ALL` purely for convenience if the UI only needs a small operator set.

### 7.3. `flags` Constrains the Expression Language

`simple_query_string` has a `flags` property to select enabled operators. Common flag names include:

- `AND`, `OR`, `NOT`: logical operators.
- `PREFIX`: prefix wildcard.
- `PHRASE`: phrases.
- `PRECEDENCE`: grouping with parentheses.
- `ESCAPE`: escaping special characters.
- `FUZZY`, `NEAR`: fuzziness and phrase proximity.

Enable only operators the UI actually supports. When flags are restricted, users might still type unsupported symbols; the parser does not necessarily throw errors like `query_string`. Document this behavior in the UI and test edge-case inputs.

### 7.4. Default Operator and minimum_should_match

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "simple_query_string": {
      "query": "java spring elasticsearch",
      "fields": ["title^3", "body"],
      "default_operator": "and",
      "minimum_should_match": "2"
    }
  }
}
~~~

`default_operator: "and"` requires terms to combine with AND by default. When AND is already used, `minimum_should_match` is not a substitute for relaxing the condition; inspect the generated query structure using validate/explain. In UIs, typically pick one clear policy (OR or AND) so users can predict results.

### 7.5. Invalid Syntax

`simple_query_string` is designed not to fail merely because part of the syntax is invalid; the parser can ignore invalid parts and continue with the remainder. This helps public search boxes, but carries a risk: users may think their whole condition was applied when part of it was silently dropped.

Therefore:

- Display syntax hints and examples.
- Record normalized/validated inputs without logging sensitive data.
- If a filter is mandatory for security or business rules, build it as a separate Query DSL filter, **never inside the user's string**.
- For advanced search that needs to report exact syntax errors to users, validate the expression and return appropriate error messages.

## 8. Choosing Between Query String and Structured Query DSL

Query String is convenient for user-entered expressions, yet not every filter belongs inside a single string.

### 8.1. Same Requirement via Query String

~~~text
title:(elasticsearch OR lucene) AND status:published AND price_cents:[100000 TO 500000]
~~~

### 8.2. Same Requirement via Query DSL

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "query_string": {
            "query": "elasticsearch OR lucene",
            "fields": ["title^3", "body"]
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "published"
          }
        },
        {
          "range": {
            "price_cents": {
              "gte": 100000,
              "lte": 500000
            }
          }
        }
      ]
    }
  }
}
~~~

This is generally the better design for products:

- Users control only the free-text portion.
- The application controls status, access permissions, dates, prices, and tenant via separate clauses.
- User query strings cannot alter or bypass security filters.
- Full-text scoring/boosting can be tuned independently of filters.

### 8.3. Using `simple_query_string` for the Text Portion

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "simple_query_string": {
            "query": "\"distributed search\" | elasticsearch",
            "fields": ["title^3", "body"],
            "default_operator": "and",
            "flags": "AND|OR|PHRASE|PREFIX|PRECEDENCE|ESCAPE"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "published"
          }
        }
      ]
    }
  }
}
~~~

In this example, the `status=published` filter is server-generated and cannot be overridden by user input such as `-status:published`.

## 9. Analyzers, Phrase Queries, and Multi-Fields

### 9.1. Phrase Queries Still Use Analyzers

The expression:

~~~text
title:"spring boot"
~~~

requests a phrase over the field's token stream. If the analyzer lowercases and normalizes, the phrase is analyzed accordingly. If the analyzer removes stopwords or generates synonyms, token positions can affect phrase matching.

Do not treat phrase queries as raw character-string comparisons. If an exact title match is needed, use `title.raw` (`keyword`) with an appropriate term-level query.

### 9.2. Quoted Field Suffix

In some multi-field designs, `quote_field_suffix` can specify a field suffix used for quoted phrases. For example, if `title` has a `title.exact` subfield, quoted searches can be directed to that field when the mapping and use case suit it.

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "query_string": {
      "query": "\"Elasticsearch Search\"",
      "fields": ["title", "body"],
      "quote_field_suffix": ".exact"
    }
  }
}
~~~

This example only works if the relevant fields actually define a `.exact` subfield with an appropriate mapping. Without that subfield, it does not automatically create an exact field.

### 9.3. Nested Fields

`query_string` does not automatically replace `nested` query semantics for data mapped as `nested`. When searching inside nested objects where attributes must belong to the same nested object, use the `nested` Query DSL and place sub-queries inside it.

Structural example:

~~~http
GET /orders/_search
{
  "query": {
    "nested": {
      "path": "items",
      "query": {
        "bool": {
          "must": [
            { "term": { "items.sku": "SKU-001" } },
            { "range": { "items.quantity": { "gte": 2 } } }
          ]
        }
      }
    }
  }
}
~~~

The `orders` index and nested mapping must exist. This illustrates choosing Query DSL when structural semantics matter more than a flat expression string.

## 10. Handling User Input: Syntax, Security, and Performance

### 10.1. Do Not Let Users Control the Entire Query

Users should never arbitrarily choose:

- Internal or sensitive fields.
- Which index/alias to query.
- Tenant ID or security filters.
- Scripts, runtime fields, or cluster options.
- Unbounded field counts, wildcards, or regexes.

The application should build queries against a fixed field allowlist and apply authorization filters independently.

### 10.2. Match the Query Type to the Input Type

| Input | Recommended Query |
|---|---|
| Ordinary text string | `match` / `multi_match` |
| Phrase | `match_phrase` |
| Exact code | `term` on `keyword` |
| List of exact values | `terms` |
| Date/price range | `range` |
| Simple expression with operators | `simple_query_string` |
| Advanced Lucene expression | `query_string` with validation/limits |

Do not force users to type `price_cents:[100000 TO 500000]` if the UI already provides min/max price inputs; a Query DSL `range` is clearer and safer.

### 10.3. Input Limits

Enforce policies at the application layer:

- Cap string length, term count, and field count.
- Limit wildcard, fuzzy, regex, and phrase slop usage.
- Disallow leading wildcards in general interfaces.
- Enforce result size caps, timeouts, and concurrency limits.
- Validate syntax beforehand if advanced search needs clear error messages.
- Reject empty or symbol-only queries.
- Enable only `flags` corresponding to product features.

### 10.4. Wildcards, Fuzziness, and Regex Can Be Expensive

Queries such as:

~~~text
*search
title:/.*elastic.*/
elasticsearch~2
~~~

can expand across many terms. Cost depends on the term dictionary, fields, shards, and query rewriting. `allow_leading_wildcard: false` is a useful guardrail for `query_string`, though not a substitute for comprehensive limits.

The `search.allow_expensive_queries` setting can block certain expensive query types depending on feature and version; do not rely on this setting as your sole defense. Endpoint design, allowlists, rate limiting, and observability remain essential.

### 10.5. Do Not Use `lenient` to Mask Mapping Errors

If a numeric field receives unparseable text, `lenient: true` can cause that condition to be ignored. Users may then receive broader results than intended. For critical filters, parse types in the application and construct typed Query DSL.

### 10.6. Handling Invalid Syntax and UI Feedback

With `query_string`:

- Catch parse errors returned by Elasticsearch.
- Return understandable messages, e.g., invalid symbol/position if safely extractable from the response.
- Never expose raw stack traces or cluster internals.
- Optionally suggest supported syntax.

With `simple_query_string`:

- Do not assume requests fail when syntax is invalid.
- Invalid portions may be ignored; state clearly in the UI that it uses a simplified parser.
- If a condition must always be enforced, separate it into a server-constructed filter.

## 11. Validating and Diagnosing Queries

### 11.1. Validate Query

~~~http
GET /fulltext-query-lab/_validate/query?explain=true
{
  "query": {
    "query_string": {
      "query": "title:(java AND spring",
      "fields": ["title", "body"]
    }
  }
}
~~~

The expression intentionally omits a closing parenthesis to illustrate syntax checking. The Validate API catches invalid queries before full search execution. Check exact behavior/response format for your version; never use validate as a substitute for permission or performance testing.

### 11.2. Comparing with Simple Query String

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "simple_query_string": {
      "query": "title:(java AND spring",
      "fields": ["title", "body"]
    }
  }
}
~~~

`simple_query_string` is designed to ignore invalid syntax parts and continue parsing valid portions. The results should not be assumed to reflect all of the user's original intent.

### 11.3. Explain and Profile

`_explain`:

~~~http
GET /fulltext-query-lab/_explain/article-1
{
  "query": {
    "query_string": {
      "query": "elasticsearch AND java",
      "fields": ["title^3", "body"]
    }
  }
}
~~~

Explains the score of a specific document, useful when investigating why a document matched/did not match or received a particular score.

`profile`:

~~~http
GET /fulltext-query-lab/_search
{
  "profile": true,
  "query": {
    "simple_query_string": {
      "query": "elasticsearch java",
      "fields": ["title", "body"]
    }
  }
}
~~~

Profile provides execution timing for query parts on shards. It carries overhead and produces large responses; use it for targeted investigations, never enabled on every production request.

### 11.4. Inspecting the Analyzer Independently

~~~http
POST /fulltext-query-lab/_analyze
{
  "field": "title",
  "text": "Elasticsearch Java Search"
}
~~~

If a query string finds no results, compare document tokens against query tokens. Pay close attention to lowercasing, stemming, synonyms, stopwords, Unicode, and multi-fields.

## 12. Hands-On Lab: Building Advanced Search for Technical Articles

**Prerequisites:** Run on a development/staging Elasticsearch cluster with index creation and search permissions. The name `fulltext-query-lab` is for this lab only.

### Step 1 — Create Index and Mapping

~~~http
PUT /fulltext-query-lab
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
      "title": {
        "type": "text",
        "analyzer": "article_text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      },
      "body": {
        "type": "text",
        "analyzer": "article_text"
      },
      "category": { "type": "keyword" },
      "status": { "type": "keyword" },
      "published_at": { "type": "date" },
      "price_cents": { "type": "long" }
    }
  }
}
~~~

### Step 2 — Index Sample Documents

~~~http
POST /fulltext-query-lab/_bulk
{"index":{"_id":"article-1"}}
{"title":"Elasticsearch Query String","body":"Hướng dẫn tìm kiếm toàn văn bằng Lucene syntax trong Java.","category":"search","status":"published","published_at":"2026-11-01T10:00:00Z","price_cents":120000}
{"index":{"_id":"article-2"}}
{"title":"Spring Boot Search","body":"Tích hợp Spring Data Elasticsearch và multi_match query.","category":"java","status":"published","published_at":"2026-10-15T10:00:00Z","price_cents":150000}
{"index":{"_id":"article-3"}}
{"title":"Kotlin Backend","body":"Xây dựng backend service và REST API.","category":"java","status":"draft","published_at":"2026-09-10T10:00:00Z","price_cents":90000}
{"index":{"_id":"article-4"}}
{"title":"Lucene and Distributed Search","body":"Phrase query, wildcard, fuzzy matching và relevance scoring.","category":"search","status":"published","published_at":"2026-11-10T10:00:00Z","price_cents":200000}
~~~

Check the Bulk response, then refresh:

~~~http
POST /fulltext-query-lab/_refresh
GET /fulltext-query-lab/_count
~~~

Expect four documents if all Bulk items succeeded.

### Step 3 — Test query_string AND/OR

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "query_string": {
      "query": "(elasticsearch OR lucene) AND java",
      "fields": ["title^3", "body"]
    }
  }
}
~~~

Observe which documents matched, which fields contained the terms, and the scores. Do not just look at the hit count; explain why each document matched.

### Step 4 — Test Phrases

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "query_string": {
      "query": "\"spring data\"",
      "fields": ["title", "body"]
    }
  }
}
~~~

Try replacing with `"distributed search"` and observe the difference. Phrases rely on token positions, not raw string matching.

### Step 5 — Test Wildcards and Fuzziness

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "query_string": {
      "query": "elast*",
      "fields": ["title", "body"],
      "allow_leading_wildcard": false
    }
  }
}
~~~

Fuzzy:

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "query_string": {
      "query": "elastisearch~1",
      "fields": ["title", "body"],
      "fuzziness": "AUTO",
      "fuzzy_max_expansions": 25
    }
  }
}
~~~

Compare hit counts, timings, and results. Do not expand fuzziness/wildcards without limits just to get more hits.

### Step 6 — Test simple_query_string

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "simple_query_string": {
      "query": "\"spring data\" | elasticsearch -legacy",
      "fields": ["title^3", "body"],
      "default_operator": "or",
      "flags": "AND|OR|NOT|PREFIX|PHRASE|PRECEDENCE|ESCAPE|FUZZY|NEAR"
    }
  }
}
~~~

Try entering an intentionally malformed expression and compare with `query_string`. Note which parts are ignored and why the UI must clearly describe supported syntax.

### Step 7 — Separate Full-Text from Security/Business Filters

~~~http
GET /fulltext-query-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "simple_query_string": {
            "query": "java | kotlin",
            "fields": ["title", "body"],
            "default_operator": "or"
          }
        }
      ],
      "filter": [
        { "term": { "status": "published" } },
        { "terms": { "category": ["java", "search"] } },
        {
          "range": {
            "published_at": {
              "gte": "2026-10-01T00:00:00Z"
            }
          }
        }
      ]
    }
  }
}
~~~

Draft documents are excluded by the server-generated filter. If the application uses tenants or ACLs, add corresponding filters derived from the authenticated identity rather than accepting them from the user's query string.

### Step 8 — Validate Syntax

~~~http
GET /fulltext-query-lab/_validate/query?explain=true
{
  "query": {
    "query_string": {
      "query": "title:(java AND spring",
      "fields": ["title", "body"]
    }
  }
}
~~~

Observe the validation result. Then fix the parenthesis and re-run. This is a practical way to compare strict and simple parsers.

### Step 9 — Clean Up the Lab Index

~~~http
DELETE /fulltext-query-lab
~~~

Delete only the lab index you created in a development environment after confirming no data needs to be kept.

## 13. Java/Spring Data Elasticsearch Integration

### 13.1. When to Use Repository Queries?

For general text search, repository methods or query annotations may suffice. For advanced search, clearly decide:

- Should users be allowed syntax or only plain text?
- Will you use `simple_query_string` or `query_string`?
- Which field lists, flags, boosts, and filters are server-managed?
- How will parse errors be validated and handled?

Never allow a repository to accept a completely free-form JSON/DSL string from an HTTP client.

### 13.2. Query Annotation Example (Version-Dependent)

~~~java
import org.springframework.data.elasticsearch.annotations.Query;
import org.springframework.data.elasticsearch.repository.ElasticsearchRepository;

public interface ArticleRepository
        extends ElasticsearchRepository<ArticleDocument, String> {

    @Query("""
        {
          "query": {
            "simple_query_string": {
              "query": "?0",
              "fields": ["title^3", "body"],
              "default_operator": "and"
            }
          }
        }
        """)
    List<ArticleDocument> searchSimpleExpression(String expression);
}
~~~

This is a **Java/Spring Data version-dependent example** of annotations and parameter substitution. Verify how your framework version escapes/serializes `?0`; never assume placeholders sanitize Query String syntax. When accepting user input, you must still validate expressions and fields before calling the repository.

### 13.3. When Tighter Control Is Needed

With the Elasticsearch Java API Client, you can construct `SearchRequest` using query builders. Pseudocode:

~~~java
// PSEUDOCODE: illustrative structure, not a builder API guaranteed to compile on every version.
SearchRequest request = SearchRequest.of(s -> s
    .index("fulltext-query-lab")
    .query(q -> q
        .bool(b -> b
            .must(m -> m
                .simpleQueryString(sq -> sq
                    .query(validatedExpression)
                    .fields("title^3", "body")
                )
            )
            .filter(f -> f
                .term(t -> t
                    .field("status")
                    .value("published")
                )
            )
        )
    )
);
~~~

`validatedExpression` must be validated against the UI's permitted syntax; `status=published` and the field list are decided by the server. Builder names/overloads vary across Java API Client versions. Inspect the generated API and final JSON sent to the cluster.

### 13.4. Separating Parsing from the HTTP Controller Layer

A clean application architecture:

1. Controller receives the search string and enforces length limits.
2. Search expression validator checks characters/operators against a published grammar.
3. Search service selects the query type and field allowlist.
4. Query builder constructs structured Query DSL.
5. Security layer adds tenant/ACL filters.
6. Repository/client executes, catches parse/timeout errors, and returns safe results.

Never pass a raw URL string straight to Elasticsearch without policy enforcement.

## 14. Advanced Search Design Checklist

Before shipping the feature to production, verify:

- [ ] Do users know the supported operators and syntax examples?
- [ ] Are `match`/`multi_match` used for ordinary text?
- [ ] If using `simple_query_string`, are `flags` restricted to actual needs?
- [ ] If using `query_string`, are parse errors and escaping handled?
- [ ] Is the field allowlist explicit, avoiding arbitrary wildcard field expansion?
- [ ] Are tenant/ACL/status filters enforced independently by the server?
- [ ] Are there limits on input length, term count, wildcards, fuzziness, regex, and phrase slop?
- [ ] Are deadlines, rate limits, and concurrency limits enforced?
- [ ] Are analyzers and queries tested on Vietnamese, Unicode, and special characters?
- [ ] Are query latency, timeouts, parse errors, and zero-result rates monitored?
- [ ] Are regression tests in place for mapping/analyzer/Elasticsearch version changes?

## 15. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Query String returns parse error | Missing parenthesis, quote, or unescaped special character | Validate expressions and return friendly syntax errors |
| Simple query string returns broad results | Parser ignored malformed syntax portion | Restrict grammar and document supported syntax |
| `title:...` does not work | Field missing from allowlist/mapping or syntax mismatch | Check fields and mappings |
| Query searches too many fields | `fields` omitted, broad default field expansion | Specify `fields` explicitly |
| `term`/range in Query String throws type error | Value cannot parse per mapping | Use typed DSL for filters |
| Phrase query returns no results | Token positions/analyzer mismatch | Check `_analyze`, phrase slop, and mapping |
| Wildcard query is slow | Leading wildcard or large expansion | Block leading wildcards, limit patterns, consider prefix/ngram fields |
| Fuzzy query returns too many hits | Excessive fuzziness/expansions | Limit fuzziness and `fuzzy_max_expansions` |
| Input `C++` parses incorrectly | `+` is an operator | Escape at the right layer or use a keyword exact field |
| User bypasses status/tenant filter | Filter embedded in user string | Separate server-generated security filters |
| `lenient=true` hides errors | Unparseable values are ignored | Use typed Query DSL and validation logging |
| Query String on nested field fails | Query not wrapped in nested context | Use a `nested` query |

## 16. Self-Check Questions

1. Why can `query_string` fail on invalid syntax while `simple_query_string` typically ignores invalid portions?
2. When should `match` be used instead of either query string query?
3. What are the meanings of AND, OR, NOT, `+`, `-`, and parentheses in Query String?
4. How does a phrase query with `"spring boot"~2` differ from an exact string match?
5. How does wildcard `elast*` differ from fuzzy `elastisearch~1`?
6. Why can leading wildcards and regexes create expensive queries?
7. How must the `+` character in `C++` be escaped in the query parser and in JSON?
8. Why is explicitly specifying `fields` better than leaving the default field wildcard on large indexes?
9. What is `simple_query_string.flags` used for?
10. Why should `lenient=true` not be used as a workaround for mapping errors?
11. Why must tenant/ACL filters be built on the server instead of inside the query string?
12. When should Query DSL `range` be used instead of range syntax in a query string?
13. Does `query_string` automatically handle nested object semantics?
14. When investigating a broken query, when would you use `_analyze`, `_validate/query`, `_explain`, and `profile`?

### Scenario Exercise

A knowledge portal serves two user groups: general readers and technical administrators. Readers only type keywords/phrases; administrators want AND/OR operators, field selectors, and wildcards. Every document must also obey tenant and ACL constraints.

Design:

1. Two search endpoints with appropriate query types for each group.
2. Field lists and boosts for title/body/tags.
3. The grammar/flags allowed in advanced search.
4. How to handle codes such as `C++`, `node.js`, and `SKU:001`.
5. How to apply tenant/ACL filters so users cannot bypass them.
6. Limits on wildcards/fuzziness/regex, input length, timeouts, and concurrency.
7. Tests for malformed syntax, empty queries, Vietnamese Unicode, invalid fields, expensive queries, and nested data.
8. A dashboard tracking parse errors, query latency, timeouts, hit counts, and rejected queries.

Explain why a syntactically valid query can still be unsafe or unsuitable to execute in production.

## 17. References

- [Query string query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-query-string-query) — Lucene syntax, fields, operators, wildcards, fuzziness, ranges, and parameters.
- [Simple query string query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-simple-query-string) — simpler syntax set, flags, and syntax-error-ignoring behavior.
- [Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query) — general full-text search.
- [Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query) — multi-field search and boosting.
- [Bool query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query) — combining must/filter/should/must_not.
- [Validate query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-validate-query) — validating queries before searching.
- [Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile) — analyzing query execution costs.

**Completion criteria:** Learners distinguish `query_string` from `simple_query_string`, read and write search expressions, escape special characters at the right layer, choose controlled fields/flags, handle malformed syntax, and separate security filters from user input. An advanced search feature is production-ready only once syntax, access control, cost limits, and result quality are all thoroughly tested.
