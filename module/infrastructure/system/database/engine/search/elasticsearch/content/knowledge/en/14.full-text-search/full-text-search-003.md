# Match Phrase Prefix and Search-As-You-Type

## 1. Context and Objectives

When users type into a search box, they often have not finished typing their query. They might have only entered "máy xay cà...", "wireless head...", or part of a product code. The system must respond quickly, suggest relevant documents, and preserve the phrase semantics as the user finishes typing.

Elasticsearch provides several queries that look similar but have different semantics:

- **`match_phrase`** searches for an ordered sequence of tokens in analyzed content; by default, tokens must occupy adjacent positions.
- **`match_phrase_prefix`** searches for an ordered phrase where the final token is treated as a prefix to expand into matching terms.
- **`prefix`** is a term-level query that finds terms starting with a character string; it does not analyze the query sentence like `match`.
- **`search_as_you_type`** is a field type designed for search-as-you-type, combining automatically generated subfields with a `multi_match` query of type `bool_prefix`.

Choosing the wrong query type can yield missing results, overly broad matches, or excessive resource consumption. For instance, using `prefix` to search a multi-word phrase is not equivalent to a phrase-prefix query; using `match_phrase_prefix` on a very short string can expand many terms and drive up costs.

This lesson belongs to the **Full-Text Search** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, and document analysis with mappings, analyzers, Query DSL, relevance scoring, aggregations, and vector search; alongside hands-on shard administration, query optimization, security, backups, and Java/Spring Data Elasticsearch integration.

After this lesson, you will be able to:

1. Distinguish phrase search, phrase-prefix search, and term-prefix search.
2. Explain tokens, positions, analyzers, and the role of `slop`.
3. Use `match_phrase_prefix` properly when the final token is incomplete.
4. Use `search_as_you_type` and `multi_match` of type `bool_prefix` to build typeahead suggestion boxes.
5. Design debouncing, hit limits, minimum input length, and short-query handling.
6. Evaluate relevance, latency, and indexing cost for each option via the REST API.

> **Scope:** Examples use Elasticsearch Query DSL and Kibana Dev Tools Console. The analyzers in this lesson are illustrative configurations for Vietnamese/Latin data; the default tokenizer does not replace a specialized language analyzer. Test against actual data and your target Elasticsearch version before deployment.

## 2. Fundamentals: Terms, Tokens, and Positions

### 2.1. Full-Text Fields Do Not Store the Whole Sentence as a Single Term

Suppose a document has:

~~~json
{
  "title": "The quick brown fox jumps"
}
~~~

With a simple standard analyzer, the `title` field can be analyzed into tokens:

~~~text
position 0: the
position 1: quick
position 2: brown
position 3: fox
position 4: jumps
~~~

The inverted index stores term-to-document mappings; positional information helps phrase queries determine token order and spacing. Thus, a phrase query does not merely ask "does the document have all these words?" but also considers how close together they appear.

An analyzer typically consists of:

1. **Character filters:** transform text before the tokenizer runs, if configured.
2. **Tokenizer:** splits strings into tokens.
3. **Token filters:** lowercase, asciifolding, stemming, synonyms, or other transformations.

The same string can yield different terms if index-time and search-time analyzers differ. Full-text queries like `match`, `match_phrase`, and `match_phrase_prefix` analyze query text using the appropriate search analyzer. Term-level queries like `prefix` do not tokenize a query sentence that way.

### 2.2. Inspecting Analyzers with the Analyze API

Before guessing why a phrase query matches or does not match, inspect the actual tokens:

~~~http
POST /_analyze
{
  "analyzer": "standard",
  "text": "The quick brown fox"
}
~~~

A shortened response may contain:

~~~json
{
  "tokens": [
    { "token": "the", "position": 0 },
    { "token": "quick", "position": 1 },
    { "token": "brown", "position": 2 },
    { "token": "fox", "position": 3 }
  ]
}
~~~

This is an illustrative example. Actual analyzers, token offsets, and positions depend on configuration. You can call the Analyze API on a specific index and field to run the exact analyzer chosen by the mapping:

~~~http
POST /products_suggest_demo/_analyze
{
  "field": "title",
  "text": "Máy xay cà phê"
}
~~~

If results differ from expectations, check the mapping, analyzer, normalizer, and indexed data. Do not merely tweak Query DSL to compensate for an unsuitable analyzer.

### 2.3. Why Do Positions Matter?

Suppose a document's tokens are:

~~~text
quick(0) brown(1) fox(2)
brown(4) quick(5) fox(6)
~~~

- `match` is typically suitable when words appear in any position according to Boolean/operator semantics.
- `match_phrase` requires a sequence of tokens in corresponding order and positions.
- `match_phrase_prefix` also checks phrase order, with the last token acting as a prefix.
- `slop` allows a certain positional offset, following phrase query semantics.

A document containing all the words "quick", "brown", "fox" does not necessarily match the phrase "quick brown fox". Order and spacing are what make the difference.

## 3. `match_phrase`: Searching for Ordered Phrases

### 3.1. Basic Syntax

~~~http
GET /articles/_search
{
  "query": {
    "match_phrase": {
      "title": "quick brown fox"
    }
  }
}
~~~

Elasticsearch analyzes the query string into tokens and looks for documents with a matching token sequence by order and position. With the default slop of 0, the phrase must match adjacently by post-analysis position.

Examples:

| Title Content | `match_phrase: "quick brown fox"` |
|---|---|
| `The quick brown fox jumps` | Matches |
| `A quick brown fox` | Matches |
| `The brown quick fox` | Does not match |
| `The quick agile brown fox` | Does not match with slop 0 |
| `The quick brown animal and fox` | Does not match |

Phrase queries search for token sequences, not necessarily the exact literal character string in `_source`. Punctuation, lowercasing, stopwords, synonyms, and tokenizers can alter the matched representation.

### 3.2. `slop` Allows Positional Distance

Example:

~~~http
GET /articles/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "quick fox",
        "slop": 1
      }
    }
  }
}
~~~

`slop` allows tokens to deviate in position from the phrase sequence. Roughly speaking, it is a budget for shifting token positions; for certain order swaps, the slop cost is greater than one step. Therefore, do not interpret `slop: 2` as "strictly up to two words inserted" in all cases.

Illustrative examples:

| Document | Slop 0 | Higher Slop |
|---|---:|---:|
| `quick fox` | Matches | Matches |
| `quick brown fox` | No | Can match |
| `fox quick` | No | Can match if budget suffices for transposition |
| `quick agile brown fast fox` | No | Needs larger slop |

Increasing slop makes the phrase more flexible, but can increase candidates and lower semantic precision. Choose a value based on required user behavior rather than setting it high by default.

### 3.3. Phrase Queries with Analyzers and Vietnamese

Sample product data:

~~~json
{
  "title": "Máy xay cà phê mini"
}
~~~

If the search analyzer includes lowercase and asciifolding, the query "may xay ca phe" can normalize to match the indexed tokens of "Máy xay cà phê". However, `asciifolding` only handles diacritics via character conversion; it does not solve all Vietnamese word segmentation, compound word, synonym, or punctuation challenges.

When accurate Vietnamese semantic phrase matching is required:

- Select an analyzer suited to your real data.
- Inspect tokens with `_analyze` for both index and search analyzers.
- Test phrases with/without diacritics, punctuation, numbers, product codes, and stopwords.
- Consider synonym graphs and their impact on phrase positions if synonyms exist.
- Maintain a golden set of sample queries with expected results for regression testing.

### 3.4. When to Use `match_phrase`?

- Searching article/product names by key phrases.
- Searching titles or terminology phrases where word order matters.
- Boosting relevance when words appear close together.
- Building a secondary boost clause to prioritize phrase matches inside a `bool` query combined with broader queries.

Do not use phrase queries exclusively for every search keyword: users may swap word order, omit words, or type partial terms. Typically, a phrase query can be combined as a boost signal alongside `match` or `multi_match` to balance precision and recall.

## 4. `match_phrase_prefix`: Phrases with an Incomplete Final Token

### 4.1. Mechanism

`match_phrase_prefix` is close to `match_phrase`, except **the final token of the query is treated as a prefix**. Elasticsearch searches the index for terms starting with that prefix while enforcing phrase order constraints for preceding tokens.

Example query:

~~~http
GET /articles/_search
{
  "query": {
    "match_phrase_prefix": {
      "title": "quick brown f"
    }
  }
}
~~~

Can match:

- `quick brown fox`
- `quick brown frog`
- `quick brown forest`

Do not expect it to match `quick fox brown` just because all words are present; phrase order still matters.

This is a natural choice as users type sequentially: "quick", "quick brown", "quick brown f". With a single-token query, phrase-prefix essentially becomes prefix expansion of the final term, which can create a wide candidate set if the prefix is short.

### 4.2. `max_expansions` Limits Expansion

The query can be configured:

~~~http
GET /articles/_search
{
  "query": {
    "match_phrase_prefix": {
      "title": {
        "query": "quick brown f",
        "max_expansions": 25,
        "slop": 0
      }
    }
  }
}
~~~

`max_expansions` limits the number of terms considered when expanding the final prefix. Elasticsearch's default is finite (commonly 50); verify against your version's documentation. Setting it too low can miss desired terms if many other terms precede them in the term dictionary; setting it too high increases query cost.

Note: this limit is **not** the number of hits returned to the user. `size` controls the number of hits in the response; `max_expansions` controls term prefix expansion inside the query.

### 4.3. `slop` in phrase-prefix

`match_phrase_prefix` also supports `slop` to allow spacing between tokens. Example:

~~~json
{
  "query": {
    "match_phrase_prefix": {
      "title": {
        "query": "quick bro",
        "slop": 1,
        "max_expansions": 20
      }
    }
  }
}
~~~

Tokens preceding the final prefix are still matched under phrase semantics. Increasing slop can expand the result set and relax phrase strictness.

### 4.4. Limitations to Know

- Only the **final token** is prefix-expanded; this is not an "every word is a prefix" query.
- Very short prefixes such as `a` or `m` can match many terms and consume significant resources.
- Low `max_expansions` can prevent certain terms from being considered.
- Results depend on the analyzer and indexed terms.
- The query does not handle typos/fuzziness automatically; misspellings require a separate fuzzy strategy or suggester.
- When stable search-as-you-type at scale is required, evaluate the `search_as_you_type` field type rather than expanding prefixes over a large text field on every request.

### 4.5. When to Use `match_phrase_prefix`?

- Autocomplete for **ordered phrases** where the last token is incomplete.
- Searching titles/names in word order.
- Short queries with clear phrase semantics.
- When simple phrase-prefix behavior is sufficient without adding multiple subfields for search-as-you-type.

If a user types "brown qu", phrase-prefix fits an ordered phrase like "brown quick...". If they enter a list of words in arbitrary order, `bool_prefix` or `match` with suitable logic is usually better.


## 5. `prefix`: Finding Terms Starting with a Character String

### 5.1. This Is a Term-Level Query

Example:

~~~http
GET /articles/_search
{
  "query": {
    "prefix": {
      "title": {
        "value": "quic"
      }
    }
  }
}
~~~

`prefix` searches **indexed terms** starting with the string `quic`. On an analyzed `text` field, the term dictionary may contain `quick`, so the prefix `quic` matches that term.

Important difference: `prefix` does not run the search analyzer to tokenize the query sentence. Therefore, casing, Vietnamese diacritics, and normalization must match the indexed term. If the indexed term is `quick` and the prefix query sends `Quic`, do not assume the query automatically lowercases it.

### 5.2. Prefix on `text` and `keyword` Has Different Semantics

| Field | Source Value | Indexed Terms | Prefix Query | Meaning |
|---|---|---|---|---|
| `title: text` | `The quick brown fox` | `the`, `quick`, `brown`, `fox` | `quic` | Finds tokens starting with quic |
| `title.raw: keyword` | `The quick brown fox` | Entire string as a single term | `the quick` | Finds source string starting with "the quick" |
| `sku: keyword` | `SKU-100-A` | `SKU-100-A` | `SKU-100` | Finds codes starting with prefix SKU-100 |

With `keyword`, a prefix query can work well for identifiers or normalized names. With `text`, it matches the prefix of **a single token**, not a multi-token phrase. If you need an ordered phrase with an incomplete final token, `match_phrase_prefix` expresses that intent more clearly.

### 5.3. Keyword Mapping with a Normalizer

If you want case-insensitive prefix matching on codes or normalized names, you can declare a normalizer for `keyword`:

~~~http
PUT /catalog_prefix_demo
{
  "settings": {
    "analysis": {
      "normalizer": {
        "folded_keyword": {
          "type": "custom",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      }
    }
  }
}
~~~

Then query:

~~~http
GET /catalog_prefix_demo/_search
{
  "query": {
    "prefix": {
      "sku": {
        "value": "sku-10"
      }
    }
  }
}
~~~

Normalizers apply at index time and during supported term-level queries; verify with real data and your cluster version. Do not use a normalizer to turn a keyword field into a full-text field: it does not split sentences into tokens.

### 5.4. Optimizing Prefix on Text with `index_prefixes`

A prefix query may have to scan the term dictionary to find terms starting with the prefix. For `text` fields with a clear prefix workload, the mapping can configure `index_prefixes`:

~~~http
PUT /articles_prefix_demo
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "index_prefixes": {
          "min_chars": 2,
          "max_chars": 5
        }
      }
    }
  }
}
~~~

`index_prefixes` builds an auxiliary prefix structure in the index for the configured character range, helping supported prefix queries execute more efficiently. The trade-off is larger index size and higher indexing cost. Prefix queries shorter or longer than the configured range still fall back to standard handling, so not "every prefix is free".

`index_prefixes` is an option on `text` fields; it differs from the `._index_prefix` subfield automatically created by `search_as_you_type`.

### 5.5. When to Use `prefix`?

- SKUs, order numbers, or structured identifiers.
- A single token in a title starting with what the user typed.
- Normalized keyword fields requiring prefix string matching.
- Text fields with a specific prefix workload whose mapping is optimized using `index_prefixes`.

Avoid short prefixes on fields with a very large vocabulary without measuring cost. Prefix queries have no phrase semantics, do not handle typos automatically, and are not a complete autocomplete solution for all content types.

## 6. Search-As-You-Type with `search_as_you_type`

### 6.1. Why Is There a Dedicated Field Type?

An autocomplete search box often needs to serve incremental queries:

~~~text
m
ma
may
may x
may xa
may xay
may xay ca
~~~

If using only `match_phrase_prefix`, you must manage the trailing prefix and expansion limits; if using only `prefix`, you lack multi-token phrase logic. The `search_as_you_type` field type is built for this query pattern, creating subfields for tokens/shingles and trailing prefixes.

Declaration:

~~~http
PUT /products_suggest_demo
{
  "mappings": {
    "properties": {
      "title": {
        "type": "search_as_you_type",
        "max_shingle_size": 3
      },
      "description": {
        "type": "text"
      },
      "sku": {
        "type": "keyword"
      },
      "is_active": {
        "type": "boolean"
      }
    }
  }
}
~~~

For `title`, Elasticsearch automatically creates subfields such as:

- `title`: the root field with the search_as_you_type analyzer.
- `title._2gram`: two-token shingles.
- `title._3gram`: three-token shingles when `max_shingle_size` permits.
- `title._index_prefix`: prefix structure serving the final token.

Do not manually declare these auto-generated subfields. You can configure `analyzer`/`search_analyzer` and `max_shingle_size` as needed; larger shingles increase storage and indexing overhead.

### 6.2. Indexing Sample Documents

~~~http
POST /products_suggest_demo/_bulk?refresh=wait_for
{ "index": { "_id": "P-101" } }
{ "title": "Máy xay cà phê mini", "description": "Thiết bị xay hạt tại nhà", "sku": "MAY-101", "is_active": true }
{ "index": { "_id": "P-102" } }
{ "title": "Máy pha cà phê tự động", "description": "Pha espresso và cappuccino", "sku": "MAY-102", "is_active": true }
{ "index": { "_id": "P-103" } }
{ "title": "Cà phê rang mộc", "description": "Hạt cà phê nguyên chất", "sku": "CAFE-103", "is_active": true }
{ "index": { "_id": "P-104" } }
{ "title": "Máy xay sinh tố", "description": "Máy xay trái cây", "sku": "MAY-104", "is_active": false }
~~~

In production applications, documents can be indexed through pipelines and aliases; this example creates a small dataset to test queries. The field's default analyzer may handle casing, while folding Vietnamese diacritics requires configuring an appropriate analyzer if required by the product.

### 6.3. Recommended Query: `multi_match` with `bool_prefix`

~~~http
GET /products_suggest_demo/_search
{
  "query": {
    "multi_match": {
      "query": "máy xay cà",
      "type": "bool_prefix",
      "fields": [
        "title",
        "title._2gram",
        "title._3gram"
      ]
    }
  }
}
~~~

`bool_prefix` builds matching logic for query tokens: complete tokens are matched normally, and the final token is treated as a prefix. On shingle fields, the query leverages word order and phrases to improve relevance. However, **this is not a strict phrase query**: completed tokens can match via Boolean semantics and do not strictly preserve order like `match_phrase_prefix`.

In practice:

- `match_phrase_prefix`: preserves phrase order, with the final token as a prefix.
- `multi_match` of type `bool_prefix`: well-suited for search-as-you-type, more flexible when words are typed out of order or tokens are missing.
- Shingle subfields help properly ordered token sequences score more prominently.

If the product requires strict phrases, a phrase query can be added as a boost branch. If users may type words in any order, `bool_prefix` is usually more suitable.

### 6.4. Returning Only Needed Fields and Limiting Hit Count

Typeahead suggestions usually only need a few results:

~~~http
GET /products_suggest_demo/_search
{
  "size": 8,
  "_source": ["title", "sku"],
  "query": {
    "multi_match": {
      "query": "máy xay cà",
      "type": "bool_prefix",
      "fields": [
        "title",
        "title._2gram",
        "title._3gram"
      ]
    }
  },
  "highlight": {
    "fields": {
      "title": {}
    }
  }
}
~~~

`size` limits returned hits, not the number of terms expanded in phrase-prefix. `_source` filtering reduces response size; highlighting helps the UI mark matched fragments, though output should be checked per analyzer and sanitized before rendering HTML.

Business filters like `is_active=true` or tenant scope can be added to `bool.filter`. Security filters must be enforced on a trusted backend rather than relying on a client-supplied tenant ID.

### 6.5. Comparison with `match_bool_prefix`

When searching only a single field, you can use:

~~~http
GET /products_suggest_demo/_search
{
  "query": {
    "match_bool_prefix": {
      "title": {
        "query": "máy xay cà"
      }
    }
  }
}
~~~

`match_bool_prefix` analyzes the query, creating `match` clauses for preceding tokens and a `prefix` query for the final token. It fits incremental queries on a single field. `multi_match` with `bool_prefix` extends this concept across multiple fields, especially useful with the shingle subfields of `search_as_you_type`.

## 7. UX and Operations for Search-As-You-Type Boxes

### 7.1. Debouncing to Avoid Firing Requests on Every Keystroke

If a user quickly types 10 characters, sending 10 concurrent requests creates unnecessary load and can cause older responses to arrive after newer ones. The UI should:

1. Wait briefly after the last keystroke (**debounce**).
2. Skip overly short or whitespace-only queries per product policy.
3. Cancel in-flight requests if the client supports it, or track request sequences to discard stale responses.
4. Limit returned hit counts and fields.
5. Only render results for the latest query.

For example, a 150–300 ms debounce is often a starting point for experimentation, not a fixed rule. On mobile, slow networks, or large datasets, measure latency and perceived responsiveness to adjust.

### 7.2. Minimum Input Length

Single-character prefixes often yield too many candidates. Common strategies:

- Only trigger search-as-you-type from 2 or 3 characters upwards.
- For SKUs or codes with distinctive prefixes, fewer characters may be allowed.
- For Vietnamese, examine how the tokenizer creates terms and whether users type with or without diacritics.
- For very short inputs, show search history, popular searches, or category suggestions instead of querying the entire index.

This decision depends on language, vocabulary size, shard count, and SLA; do not apply the exact same character count blindly across all fields.

### 7.3. Limiting Responses and Filtering

Autocomplete typically only needs 5–10 suggestions. You should:

- Set a small `size`.
- Use `_source` filtering to return only title, ID, image, or UI-required fields.
- Add `bool.filter` for visibility status, tenant, or category scope.
- Set an appropriate timeout for suggestion requests.
- Disable exact `track_total_hits` if the UI only needs the top few hits.
- Avoid heavy aggregations, script sorting, and highlighting across huge fields unless necessary.

Example:

~~~http
GET /products_suggest_demo/_search
{
  "size": 6,
  "track_total_hits": false,
  "timeout": "150ms",
  "_source": ["title", "sku"],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "máy xay",
            "type": "bool_prefix",
            "fields": [
              "title",
              "title._2gram",
              "title._3gram"
            ]
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  }
}
~~~

The `is_active` field must be declared in the mapping and populated if using this example. `timeout` does not guarantee all work halts instantaneously; monitor timeouts/partial results and decide how the UI responds.

### 7.4. Handling Out-of-Order Responses

Example:

~~~text
Request #10: query "may"
Request #11: query "may x"
Request #12: query "may xay"

Response #12 arrives first.
Response #10 arrives later.
~~~

If the UI renders every response in arrival order, stale results for "may" can overwrite the newer suggestions for "may xay". Clients should track a request ID/sequence or compare against the current input before rendering. Canceling stale requests reduces work, but does not replace response verification because client-side cancellation does not necessarily stop server-side processing immediately.

### 7.5. Search-As-You-Type vs. Completion Suggester

| Criterion | `search_as_you_type` | Completion Suggester |
|---|---|---|
| Goal | Search documents by text being typed | Suggest pre-prepared items/suggestions |
| Content | Document text fields, supporting multiple words | Input/output suggestions, typically in a dedicated suggestion structure |
| Query | `multi_match` with `bool_prefix` | `suggest` with completion field |
| Multi-word / document context search | Better suited | Better suited for short navigational suggestions |
| Resources | Inverted index, shingle, and prefix subfields | Dedicated completion structure, typically heap-intensive |
| When to use | Product/article search boxes | Category names, brands, curated popular queries |

Do not treat the completion suggester as a direct drop-in replacement for full-text search; nor is completion mandatory just because a UI has an input box. Choose based on how suggestions are generated, ranking requirements, and the data to return.

## 8. Combining Phrase and Prefix for Ranking
### 8.1. Phrase Match as a Boosting Signal

Search-as-you-type can prioritize results containing the complete phrase. Example:

~~~http
GET /products_suggest_demo/_search
{
  "query": {
    "bool": {
      "should": [
        {
          "match_phrase": {
            "title": {
              "query": "máy xay cà phê",
              "boost": 4
            }
          }
        },
        {
          "multi_match": {
            "query": "máy xay cà",
            "type": "bool_prefix",
            "fields": [
              "title",
              "title._2gram",
              "title._3gram"
            ],
            "boost": 1
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
~~~

The phrase boost branch promotes documents with the correctly ordered phrase once enough words are typed. The bool-prefix branch continues expanding results while the final token is incomplete. The `boost` values are illustrative; evaluate relevance using a labeled query set.

If `filter` or `must` is added, understand `minimum_should_match`: in a bool query with `must`/`filter`, `should` clauses may be optional by default. Explicitly set `minimum_should_match` when at least one suggestion branch must match.

### 8.2. Avoiding Over-Expansion in Queries

Several techniques can be combined, but should not all be enabled simultaneously:

- `match_phrase_prefix` with bounded `max_expansions`.
- `prefix` on codes or keywords.
- `search_as_you_type` for titles/names.
- `fuzzy` for typos, if the query is long enough and cost has been evaluated.
- Synonyms for equivalent terms.
- Completion suggester for curated suggestions.

Running many broad branches on every keystroke can drive up query latency and candidate counts. Start with a simple query covering most cases, then add boost branches backed by measured data.

### 8.3. Fuzzy Is Not Prefix

Prefix handles cases where the user **has not finished typing a token**: `coff` can expand to `coffee`. Fuzzy handles cases where the user **mistyped some characters**: `cofee` can find `coffee` depending on fuzziness settings.

Two distinct needs:

- Incomplete typing: prefix query, phrase-prefix, or search-as-you-type.
- Misspellings: fuzzy query, spell correction, or suggester.
- Out-of-order words: bool-prefix or appropriate Boolean queries.
- Strict word order phrase: phrase/phrase-prefix.

Do not use fuzzy matching to substitute for prefix matching, as it generates extra candidates and unnecessary computational cost.
## 9. REST API Lab: Comparing Four Query Types

This lab creates an index with phrase, prefix, and search-as-you-type fields so you can run the queries sequentially. Use Kibana Dev Tools Console on a practice cluster; the index name `full_text_typeahead_demo` should not already exist.

### 9.1. Step 1 — Create Analyzer and Mapping

~~~http
PUT /full_text_typeahead_demo
{
  "settings": {
    "analysis": {
      "analyzer": {
        "folded_text": {
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      },
      "normalizer": {
        "folded_keyword": {
          "type": "custom",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "folded_text",
        "fields": {
          "raw": {
            "type": "keyword",
            "normalizer": "folded_keyword",
            "ignore_above": 256
          }
        }
      },
      "title_suggest": {
        "type": "search_as_you_type",
        "analyzer": "folded_text",
        "max_shingle_size": 3
      },
      "sku": {
        "type": "keyword",
        "normalizer": "folded_keyword"
      },
      "is_active": { "type": "boolean" }
    }
  }
}
~~~

The `folded_text` analyzer improves character-level compatibility between queries with and without diacritics. It still uses the standard tokenizer, so it does not fully address Vietnamese compound word segmentation. The lab aims to compare Query DSL; for production, replace the analyzer after evaluating real Vietnamese query sets.

### 9.2. Step 2 — Index Sample Documents

~~~http
POST /full_text_typeahead_demo/_bulk?refresh=wait_for
{ "index": { "_id": "P-101" } }
{ "product_id": "P-101", "title": "Máy xay cà phê mini", "title_suggest": "Máy xay cà phê mini", "sku": "MAY-101", "is_active": true }
{ "index": { "_id": "P-102" } }
{ "product_id": "P-102", "title": "Máy pha cà phê tự động", "title_suggest": "Máy pha cà phê tự động", "sku": "MAY-102", "is_active": true }
{ "index": { "_id": "P-103" } }
{ "product_id": "P-103", "title": "Cà phê rang mộc", "title_suggest": "Cà phê rang mộc", "sku": "CAFE-103", "is_active": true }
{ "index": { "_id": "P-104" } }
{ "product_id": "P-104", "title": "Máy xay sinh tố", "title_suggest": "Máy xay sinh tố", "sku": "MAY-104", "is_active": false }
~~~

Duplicating content into `title` and `title_suggest` is intentional: `title` serves the phrase/prefix demos, while `title_suggest` serves search-as-you-type. In applications, both fields can be populated from a single source attribute in a pipeline.

### 9.3. Step 3 — Phrase Query

~~~http
GET /full_text_typeahead_demo/_search
{
  "_source": ["product_id", "title"],
  "query": {
    "match_phrase": {
      "title": "may xay ca phe"
    }
  }
}
~~~

Expect P-101. Because the analyzer folds diacritics and preserves token order, a diacritic-free query can match a phrase with diacritics based on post-analysis tokens.

### 9.4. Step 4 — Phrase-Prefix Query

~~~http
GET /full_text_typeahead_demo/_search
{
  "_source": ["product_id", "title"],
  "query": {
    "match_phrase_prefix": {
      "title": {
        "query": "may xay ca",
        "max_expansions": 20
      }
    }
  }
}
~~~

Expect P-101 because the final token `ca` is a prefix of `cafe` (or folded `ca`) after analysis. P-104 has "may xay", but the next token is "sinh", so it does not match the phrase prefix "may xay ca".

### 9.5. Step 5 — Prefix Query on a Text Term

~~~http
GET /full_text_typeahead_demo/_search
{
  "_source": ["product_id", "title"],
  "query": {
    "prefix": {
      "title": {
        "value": "may"
      }
    }
  }
}
~~~

Expect documents containing a token starting with `may`, such as P-101, P-102, and P-104. This is a token prefix in a text field, not the phrase "máy xay".

### 9.6. Step 6 — Prefix Query on Keyword SKU

~~~http
GET /full_text_typeahead_demo/_search
{
  "_source": ["product_id", "sku"],
  "query": {
    "prefix": {
      "sku": {
        "value": "MAY-10"
      }
    }
  }
}
~~~

Expect P-101, P-102, and P-104 because their original SKUs begin with `MAY-10`. This matches the prefix of the entire keyword term, useful for structured codes.

### 9.7. Step 7 — Search-As-You-Type with bool_prefix

~~~http
GET /full_text_typeahead_demo/_search
{
  "size": 10,
  "_source": ["product_id", "title"],
  "query": {
    "multi_match": {
      "query": "may xay ca",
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

Expect P-101 to be the most relevant result for "máy xay cà". P-104 may appear because the tokens "máy" and "xay" matched even though the final token "cà" did not; inspect actual scoring and query behavior. This illustrates how bool-prefix is more flexible than strict phrase-prefix.

### 9.8. Step 8 — Adding a Status Filter

~~~http
GET /full_text_typeahead_demo/_search
{
  "size": 5,
  "_source": ["product_id", "title"],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "may xay",
            "type": "bool_prefix",
            "fields": [
              "title_suggest",
              "title_suggest._2gram",
              "title_suggest._3gram"
            ]
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  }
}
~~~

P-104 is excluded from the results because `is_active=false`. In multi-tenant systems, add backend-controlled tenant/ACL filters; never rely solely on client-sent values for authorization.

### 9.9. Step 9 — Inspecting Tokens and Mapping

~~~http
POST /full_text_typeahead_demo/_analyze
{
  "field": "title",
  "text": "Máy xay cà phê"
}
~~~

~~~http
GET /full_text_typeahead_demo/_mapping
~~~

Inspect `title_suggest` and its auto-generated subfields. Compare token output against user-typed phrases; if results differ from expectations, review the analyzer before increasing `max_expansions` or slop.


## 10. Common Pitfalls and Diagnostics

### 10.1. `match_phrase` Does Not Match Even Though the Document Has All Words

Possible causes:

- Words appear out of order.
- Another token sits between the words while `slop=0`.
- Index and search analyzers produce different tokens.
- Stopwords are removed or synonyms alter positions.
- Data has not refreshed yet, so search cannot see the new document.

How to check: GET the document to confirm `_source`, call `_analyze` with the exact field analyzer, inspect the mapping, and test a minimal phrase query before increasing slop.

### 10.2. `match_phrase_prefix` Returns Too Many or Too Few Results

**Too many:** trailing prefix is too short, the vocabulary has many terms starting with that prefix, or `max_expansions`/slop is too wide.

**Too few:** low expansion limit, wrong query tokens due to analyzer, user-typed input did not produce the expected token, or phrase order mismatch.

How to fix: require more characters before issuing the query, inspect tokens, adjust `max_expansions` with measurements, and compare against `search_as_you_type`.

### 10.3. `prefix` Does Not Fold Diacritics or Lowercase Automatically

`prefix` is a term-level query. If indexed terms are stored in lowercase/asciifolding form but the query value is not normalized accordingly, results may not match. Check the analyzer/normalizer and use `_analyze` or mapping inspection to see the actual terms.

Do not assume `prefix` on a `text` field behaves like `match`; it does not tokenize a multi-word query string.

### 10.4. `search_as_you_type` Does Not Have Expected Subfields

Check:

- Whether the field actually has type `search_as_you_type`.
- Subfield names `field._2gram`, `field._3gram`, and `field._index_prefix` in the mapping.
- What `max_shingle_size` is configured to.
- Whether query `fields` point to the exact subfield names.
- Whether documents were indexed after the mapping was created/updated.

Adding fields/subfields to a mapping does not retroactively index existing data. If an analyzer or mapping change affects index structures, older documents may need reindexing.

### 10.5. Typing More Characters Produces Worse Results

This can happen if the UI sends requests too frequently, stale responses overwrite newer ones, bool-prefix queries are too broad, scoring is untuned, or the trailing prefix is too short. Check request sequencing, debouncing, filters, field boosts, and a representative query suite.

### 10.6. Confusing `size` and `max_expansions`

- `size` limits the number of returned hits.
- `max_expansions` limits the number of prefix terms expanded in `match_phrase_prefix`.

These two parameters solve different problems. Increasing `size` does not cause the query to consider more prefix terms; increasing `max_expansions` does not mean returning more hits.

### 10.7. Prefix Queries Are Slow on Large Vocabularies

Broad prefix queries can be resource-intensive. Consider:

- Is prefix search genuinely needed on this field?
- Should the field be `keyword` or `text`?
- Can `index_prefixes` be used for a text field?
- Is `search_as_you_type` more suitable?
- Can minimum input length be raised or request frequency reduced?

Measure latency on representative data. Do not use leading wildcards like `*coffee` to replace prefixes; leading wildcard queries have different cost characteristics and are usually unsuitable for autocomplete.

## 11. Self-Check Exercises

### Exercise 1 — Phrase or Phrase-Prefix?

Document:

~~~json
{ "title": "the quick brown fox" }
~~~

Predict the results:

1. `match_phrase` query `quick brown`.
2. `match_phrase` query `brown quick`.
3. `match_phrase_prefix` query `quick bro`.
4. `match_phrase_prefix` query `quick fox` with default slop.

**Answer:** (1) matches; (2) does not match due to wrong order; (3) matches because `bro` is a prefix of `brown`; (4) does not match because token `brown` sits between `quick` and `fox` while default slop is 0.

### Exercise 2 — What Does a Prefix Query Search For?

Field `title` is `text`, the document has `"The quick brown fox"`, and the analyzer generates tokens `the`, `quick`, `brown`, `fox`.

- Prefix `qui` on `title` searches for token `quick`.
- Prefix `the qui` is not equivalent to a phrase prefix because it is a term-level query and does not tokenize into two terms with phrase semantics.
- If the ordered phrase "the quick" is needed where the last token may be incomplete, consider `match_phrase_prefix`.

### Exercise 3 — Choosing a Query for a Search Box

Users type sequentially `"máy"`, `"máy xay"`, `"máy xay cà"`. Choose between `match_phrase_prefix` and `search_as_you_type`.

**Hint:** If strict phrase order is required, phrase-prefix may fit. If flexible multi-word search-as-you-type using shingle subfields to improve scoring is desired, choose `search_as_you_type` + `multi_match bool_prefix`. Check both word order and false positives.

### Exercise 4 — Why Do Diacritic-Free Queries Fail to Match?

The mapping has `title: text` with no analyzer/normalizer handling diacritics. Users type `ca phe` while documents contain `cà phê`.

**Answer:** The analyzer can produce different terms; an appropriate analyzer must be designed for both index and search time, then verified with `_analyze`. Merely switching the query to `prefix` will not resolve term differences.

### Exercise 5 — Distinguishing `size` and `max_expansions`

A `match_phrase_prefix` query returns fewer results than expected even though `size=100`.

**Answer:** Term expansion may be capped by `max_expansions` or restricted by analyzer/phrase semantics. `size` only controls the maximum number of hits returned; it does not expand additional prefix terms.

### Exercise 6 — Designing Autocomplete UX

Propose debounce timing, minimum input length, max suggestions, status filtering, and handling stale responses when users type quickly.

**Criteria:** do not fire requests on every keystroke; only render results for the latest query; limit hits/fields; measure latency and empty-result rate.

## 12. Implementation Checklist

- [ ] Determined whether users need phrase order or only token prefixes.
- [ ] Verified analyzer / index analyzer / search analyzer via `_analyze`.
- [ ] Distinguished `match_phrase`, `match_phrase_prefix`, and term-level `prefix`.
- [ ] Chosen appropriate slop, avoiding excessive phrase expansion.
- [ ] Set `max_expansions` intentionally for phrase-prefix.
- [ ] If using `search_as_you_type`, verified mapping and auto-generated subfields.
- [ ] Evaluated `multi_match` of type `bool_prefix` against out-of-order and missing-token queries.
- [ ] Configured debounce, minimum input length, size, and source filtering.
- [ ] Handled out-of-order responses and timeouts in UI/API.
- [ ] Added status/tenant/ACL filters on a trusted backend.
- [ ] Benchmarked prefix workloads and additional indexing costs.
- [ ] Built golden queries for Vietnamese with/without diacritics, product codes, and phrases.
- [ ] Measured latency and relevance quality before release.

## 13. Key Takeaways

`match_phrase` searches for tokens in order and by position; `slop` allows offsets while making the query more flexible. `match_phrase_prefix` keeps phrase semantics and expands the **final token** as a prefix; `max_expansions` controls how many terms are evaluated. `prefix` is a term-level query finding terms starting with a character string, without tokenizing sentences like a full-text query.

For multi-word incremental search boxes, `search_as_you_type` combined with `multi_match` of type `bool_prefix` is a dedicated option worth evaluating. Shingle and prefix subfields assist matching/scoring, while the UI still requires debouncing, hit limits, filtering, and stale-response handling.

Choose queries based on **search intent**: exact-order phrase, incomplete final token, single-term prefix, or navigational suggestions. Then verify analyzers, mappings, relevance, and latency on real data.

## Official References

- [Elasticsearch — Match phrase query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query-phrase): phrase order, positions, and slop.
- [Elasticsearch — Match phrase prefix query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query-phrase-prefix): trailing prefix token and max expansions.
- [Elasticsearch — Prefix query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-prefix-query): term-level prefix query and optimization.
- [Elasticsearch — Search as you type field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-as-you-type): subfields, shingles, and bool-prefix queries.
- [Elasticsearch — Match bool prefix query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-bool-prefix-query): semantics of a trailing prefix token.
- [Elasticsearch — Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query): multi-field querying.
- [Elasticsearch — Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze): inspecting tokens and analyzers.
- [Elasticsearch — Index prefixes](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/index-prefixes): optimizing prefixes on text fields.
- [Elasticsearch — Completion suggester](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters): autocomplete by suggestion input.
