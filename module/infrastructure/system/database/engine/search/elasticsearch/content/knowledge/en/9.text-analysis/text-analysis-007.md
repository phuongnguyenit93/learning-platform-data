# Lowercase, asciifolding, Stop Words, and Stemming

## 1. Why Are Token Processing Steps Needed?

When a user searches **"RUNNING café"** while a product title is **"The Running Café"**, Elasticsearch must decide which strings count as equivalent. Indexing verbatim and comparing whole strings will miss many matches. Conversely, overly aggressive normalization can erase important distinctions between words and degrade search quality.

In Elasticsearch, a `text` field typically passes through an **analyzer** to produce **tokens** (lookup units in Lucene). Four common processing categories are:

- **Lowercase:** converts uppercase letters to lowercase, e.g. `Running` → `running`.
- **Asciifolding:** converts many accented or extended Unicode characters to near-equivalent ASCII strings, e.g. `café` → `cafe`.
- **Stop word filtering:** removes tokens belonging to a selected stop word list, such as `the`, `a`, `in` in an English stop word set.
- **Stemming:** reduces inflected forms to an approximate root stem for broader matching, e.g. `running` → `run` with an appropriate English stemmer.

This lesson belongs to the **Text Analysis** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. Understanding these four filters directly impacts mapping design, using `match`, `match_phrase`, and Query DSL, interpreting relevance scoring, and measuring result accuracy. When integrating Java or Spring Data Elasticsearch, most of this behavior is governed by **mappings and analyzers in Elasticsearch**; Java's `String` type does not choose tokenization rules on its own.

After this lesson, you will be able to explain the role, limitations, and ordering of each filter; run `_analyze` yourself to inspect tokens; create an index with multiple analyzers for comparison; run queries; and evaluate impacts on recall, precision, phrase matching, index size, and reindexing costs.

## 2. What Components Make Up an Analyzer?

A **custom analyzer** typically processes text in a pipeline:

~~~mermaid
flowchart LR
    A["Input: The Running in a Café"] --> B["Character filters (if any)"]
    B --> C["Tokenizer: standard"]
    C --> D["lowercase"]
    D --> E["asciifolding"]
    E --> F["stop: English"]
    F --> G["stemmer: English"]
    G --> H["Terms: run, cafe"]
    H --> I["Lucene inverted index"]
~~~

To distinguish each layer properly:

| Component | Role | Example |
|---|---|---|
| **Character filter** | Transforms the string before the tokenizer runs | Pattern/HTML entity replacement when appropriately configured |
| **Tokenizer** | Splits the string into tokens along boundaries | `standard` splits `The Running in a Café` into tokens |
| **Token filter** | Adds, removes, or alters tokens after the tokenizer | `lowercase`, `asciifolding`, `stop`, `stemmer` |
| **Analyzer** | Combines tokenizer, character filters, and token filters | Application-defined `custom` analyzer |
| **Normalizer** | Normalizes a `keyword` field, still outputting a single token | `lowercase` + `asciifolding` on codes/labels when appropriate |

**A token is more than a string.** `_analyze` output usually includes `token`, `start_offset`, `end_offset`, `type`, and `position`. Token positions matter for phrase queries; removing stop words can leave **position gaps** between remaining tokens.

### 2.1. Two Analysis Moments

- **Index-time analysis:** When writing a document, the field's analyzer produces terms to store in the inverted index.
- **Search-time analysis:** When sending a full-text query such as `match`, Elasticsearch analyzes the query text using the field's search analyzer (if present) and constructs a term-based query.

Example with both sides using a compatible analyzer:

~~~text
Index text:   "The Running Café"
  analyzer:   the -> [stop: dropped]
              running -> run
              café -> cafe
  terms:      run, cafe

Search text:  "RUNNING cafe"
  analyzer:   running -> run
              cafe -> cafe
  terms:      run, cafe
~~~

The query can match because indexing and search produce compatible terms. If indexing uses stemming while search uses a very different analyzer, the system can miss documents or increase false positives. The goal is **compatibility**, not necessarily using the exact same analyzer at both times in every case.

### 2.2. Filter Order Matters

For a typical English analyzer:

~~~text
standard tokenizer
  -> lowercase
  -> asciifolding
  -> stop
  -> stemmer
~~~

Placing `lowercase` before comparing against a stop word list ensures consistent handling of letter case. If `asciifolding` runs before the stop filter, make sure **the stop word list matches the folded token forms**. Finally, stemming processes the remaining tokens.

There is no single order that works for every language. In systems using synonyms, elisions, context-sensitive stop words, or Vietnamese processing, filter ordering must be tested to ensure it does not break synonym or phrase query behavior.

## 3. Lowercase: Normalizing Letter Case

The `lowercase` filter replaces uppercase characters with lowercase at the token level.

~~~text
Input:   "WiReLeSs HEADPHONES"
Tokens:  "wireless", "headphones"
~~~

As a result, `match title="WIRELESS"` can find documents with `title="Wireless Headphones"` when both index-time and search-time analyzers are compatible.

### 3.1. Lowercasing Is Not Diacritic Removal

~~~text
"CAFÉ" -> "café"     (lowercase)
"café" -> "cafe"     (asciifolding, if applied)
~~~

Lowercasing **does not turn** `café` into `cafe`. These are two independent steps. Nor does it turn `running` into `run`, drop `the`, or interpret product names into business concepts.

### 3.2. Language-Specific Special Cases

Case folding follows Unicode/language rules. Elasticsearch supports configuring the lowercase filter with special language options in certain cases (such as Turkish). Do not assume case conversion in every language behaves identically to ASCII.

If business logic requires case sensitivity (product codes, identifiers, security tokens), **do not** apply lowercasing unconditionally. Those values typically use a `keyword` field without a normalizer, or a normalizer with well-defined business rules.

## 4. Asciifolding: Normalizing Diacritics and Unicode Characters

`asciifolding` is a **token filter** that replaces many non-ASCII characters with approximate ASCII equivalents.

~~~text
"café"    -> "cafe"
"résumé"  -> "resume"
"naïve"   -> "naive"
~~~

In a product search app, users might type `cafe` instead of `café` or vice versa. `asciifolding` increases the chance these two input variants match.

**Semantic caveat:** this is **character normalization**, not translation, accurate transliteration for all languages, or word segmentation. Two distinct words can collapse to the same ASCII form, lowering precision. Especially in Vietnamese, stripping diacritics can merge words of completely different meaning; do not treat `asciifolding` as a complete Vietnamese search solution.

### 4.1. Difference Between Lowercasing and Folding

| Text | After `lowercase` | After `lowercase` + `asciifolding` |
|---|---|---|
| `CAFÉ` | `café` | `cafe` |
| `RÉSUMÉ` | `résumé` | `resume` |
| `NAÏVE` | `naïve` | `naive` |
| `RUNNING` | `running` | `running` |

`RUNNING` has no diacritics to fold, and `asciifolding` does not perform stemming.

### 4.2. Keeping the Original Token with `preserve_original`

The `asciifolding` filter supports the `preserve_original` option. When enabled, the analyzer can emit **both the original token and the folded token**:

~~~json
{
  "type": "asciifolding",
  "preserve_original": true
}
~~~

For instance, `café` can contribute both `café` and `cafe` to the token stream at the same position. This preserves traces of the original word, but it also increases term counts and can affect scoring and phrase queries. Test with `_analyze` and real data rather than guessing.

**When to consider it?** When you want to support both accented and unaccented forms while retaining a distinction for tuning relevance with other fields/subfields. If you only need exact matching on a normalized value, `keyword` with an appropriate normalizer can be simpler.

## 5. Stop Words: Removing Tokens by List

A **stop word** is a token considered less useful for a particular query type and eligible for removal during analysis. For example, a standard English stop word list contains words such as `the`, `a`, `in`, `and`, and `of`.

~~~text
Input:      "The Running in a Café"
After fold: the, running, in, a, cafe
After stop: running, cafe
~~~

### 5.1. Who Decides What a Stop Word Is?

There is no universally "correct" stop word list for all data. In Elasticsearch, you can use:

- A built-in preset like `_english_` when working with English.
- A custom list declared via `stopwords`.
- Externally managed lists outside the analyzer definition (when supported by your environment and deployment mechanism), with version control.

Example filter for a small stop word set:

~~~json
{
  "type": "stop",
  "stopwords": ["the", "a", "and"]
}
~~~

**Do not** copy an English stop list onto Vietnamese text and expect sensible results. Any Vietnamese stop word list must also be verified on real user queries; function words are often crucial for distinguishing meaning.

### 5.2. Benefits and Costs of Stop Words

**Potential benefits:** fewer ultra-common terms in the inverted index, less noise from overly frequent words, and shifted term discrimination in search queries.

**Risks:** stop-word-only queries can become **zero-token queries**; phrase queries can be affected by position gaps; removing negation or determiner words can invert or alter meaning. For instance, English phrases like "to be or not to be", brand names, or titles that depend on stop words may need them preserved.

With `match`, when all query tokens are stripped, the default `zero_terms_query: none` typically returns **zero hits**. You can set `zero_terms_query: all` where appropriate, though doing so turns an emptied query into **match-all**, easily surprising users and consuming resources if enabled indiscriminately. Choose per application behavior rather than enabling globally.

### 5.3. Stop Filters and Phrase Matching

A stop filter usually preserves **position gap information** so phrase queries still reflect relative spacing between remaining terms. For instance, `"running in a cafe"` and `"running cafe"` can yield different position graphs after removing stop words.

You cannot assume those two phrases will match identically just because both end up with the tokens `run, cafe`. Inspect `position` in `_analyze` and test `match_phrase`/`slop` on your actual mapping.

## 6. Stemming: Grouping Inflected Forms Under One Base Form

**Stemming** uses language algorithms to reduce word variants to a **stem** for search matching. With a suitable English stemmer:

~~~text
running     -> run
connected   -> connect
connections -> connect
~~~

The goal is not to produce valid dictionary headwords. A stem might not be a valid spelled word, and some related morphological forms may not collapse to the same stem. This differs from **lemmatization** (reducing to dictionary lemmas using morphological/contextual knowledge).

### 6.1. When Is Stemming Helpful?

Applications searching English articles or products usually want `running` and `run` connected. Stemming can increase **recall**: users type one form and retrieve documents containing inflected variants.

The trade-off is **over-stemming**: two words that should stay distinct collapse to the same stem, lowering precision; or **under-stemming**: two related forms remain separate. Choose lighter or stronger algorithms based on relevance targets.

For example, English stemmers can offer several aggressiveness levels such as `english`, `light_english`, or `minimal_english` depending on languages/variants supported by your Elasticsearch version. Never assume "stronger stemming is always better".

### 6.2. Stemming Is Language-Dependent

An English stemmer **is unsuitable for direct application to Vietnamese**. Vietnamese has different morphology, compound words, and word segmentation rules. More important concerns for Vietnamese are diacritic handling, word segmentation, proper nouns, abbreviations, and contextual synonyms. For multilingual data, consider per-language fields/subfields or indexes, or choosing analyzers from verified language metadata.

### 6.3. Protecting Tokens That Should Not Be Stemmed

Brand names, product codes, technical jargon, and acronyms sometimes must avoid stemming. You can use a `keyword` field for exact codes or a **keyword marker token filter** in stemmed analyzers to protect specified tokens.

Conceptual example:

~~~json
{
  "type": "keyword_marker",
  "keywords": ["running"]
}
~~~

In a chain placing `keyword_marker` **before the stemmer**, the token `running` is marked so the stemmer skips it. This is not the same as a `keyword` field: it is simply **a filter inside a `text` field's pipeline** protecting specific tokens.

## 7. Designing an Analyzer Combining All Four Filters

A suitable pipeline for **experimenting with English**:

~~~json
{
  "settings": {
    "analysis": {
      "filter": {
        "english_stop": {
          "type": "stop",
          "stopwords": "_english_"
        },
        "english_stem": {
          "type": "stemmer",
          "language": "english"
        }
      },
      "analyzer": {
        "english_main": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding",
            "english_stop",
            "english_stem"
          ]
        }
      }
    }
  }
}
~~~

**What each line in `filter` does:**

1. `lowercase`: `The` → `the`; `Running` → `running`.
2. `asciifolding`: lowercased `café` becomes `cafe`.
3. `english_stop`: removes `the`, `in`, and `a` if included in the stop word set.
4. `english_stem`: reduces `running` to `run`.

For **"The Running in a Café"**, the expected final tokens are **`run` and `cafe`**; exact positions and offsets should be read from the Analyze API. This example illustrates the pipeline; exact output always depends on the analyzer and version in use.

### 7.1. Why Not Just Use the Built-In `english` Analyzer?

Elasticsearch includes built-in language analyzers, including `english`, with language-appropriate pipelines. You can use a built-in analyzer instead of building one from scratch when its behavior meets your needs. Here we use a custom analyzer to **make each filter's role visible**, adjust one filter independently, and inspect query impact.

Do not assume the sample pipeline `lowercase → asciifolding → stop → stemmer` is **identical** to the built-in `english` analyzer. The built-in one may include additional steps such as possessive handling or different stop/stem lists. If replacing a built-in analyzer, compare live tokens rather than relying on the name.

### 7.2. `keyword` Fields and Normalizers vs. Custom Text Analyzers

If `brand` is `keyword`, do not apply a multi-token analyzer like the one above. A normalizer can use supported transformations such as `lowercase` and `asciifolding`, **but the output must remain a single token**. Do not put `stop` or `stemmer` into keyword fields expecting text-like behavior.

For example, SKUs `RU-001` and `ru-001` may represent the same code or two distinct codes depending on business rules. Normalization is a **data contract decision**, not purely a search tuning choice.

## 8. Hands-On Lab Using the REST API

This lab creates an index with multiple analyzers to compare each step and observe Query DSL behavior. It requires Elasticsearch supporting index creation, settings, and `_analyze` APIs; managed or Serverless offerings may restrict certain settings, privileges, or APIs, so check your environment's capabilities.

### 8.1. Preparation

Examples use **Bash and `curl`**. On PowerShell, run via WSL/Git Bash or adapt environment variables, line continuations, and quoting accordingly.

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_text_analysis_007"
~~~

Use an HTTPS endpoint and a least-privilege API key. Never commit real secrets into Git, docs, logs, or shared screens. The index in this example is strictly for lab use; if an index with that name already exists, check it first and pick another lab name.

### 8.2. Step 1 — Create an Index with Multiple Analyzers for Comparison

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "analysis": {
        "filter": {
          "english_stop": {
            "type": "stop",
            "stopwords": "_english_"
          },
          "english_stem": {
            "type": "stemmer",
            "language": "english"
          },
          "fold_preserve": {
            "type": "asciifolding",
            "preserve_original": true
          }
        },
        "analyzer": {
          "only_lower": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": ["lowercase"]
          },
          "fold_only": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": ["lowercase", "asciifolding"]
          },
          "fold_preserve_demo": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": ["lowercase", "fold_preserve"]
          },
          "english_main": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": [
              "lowercase",
              "asciifolding",
              "english_stop",
              "english_stem"
            ]
          }
        }
      }
    },
    "mappings": {
      "properties": {
        "title": {
          "type": "text",
          "analyzer": "english_main",
          "fields": {
            "folded": {
              "type": "text",
              "analyzer": "fold_only"
            },
            "raw": {
              "type": "keyword",
              "ignore_above": 256
            }
          }
        },
        "category": { "type": "keyword" },
        "lang": { "type": "keyword" }
      }
    }
  }'
~~~

**Explanation:**

- `only_lower`: tokenizes + lowercases, keeps diacritics, no stop words, no stemming.
- `fold_only`: adds `asciifolding`, still keeps stop words and inflections.
- `fold_preserve_demo`: emits both original and folded forms during analysis.
- `english_main`: combines all four processing categories from the lesson title.
- `title`: primary `text` field using `english_main`.
- `title.folded`: **multi-field** on the same value, applying only lower + fold to preserve unstemmed word forms for comparison.
- `title.raw`: `keyword` keeping the entire string for exact match/sorting when needed.

`title.folded` and `title.raw` are mapping subfields; document JSON only needs to send `"title"` once. Elasticsearch builds separate index structures for each subfield automatically.

### 8.3. Step 2 — Run the Analyze API for Each Analyzer

First, test **only_lower**:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "only_lower",
    "text": "The Running in a Café"
  }'
~~~

Reading `tokens[*].token`, expected output:

~~~json
["the", "running", "in", "a", "café"]
~~~

Next, test **fold_only**:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "fold_only",
    "text": "The Running in a Café"
  }'
~~~

Abbreviated result:

~~~json
["the", "running", "in", "a", "cafe"]
~~~

Now, test **english_main**:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "english_main",
    "text": "The Running in a Café"
  }'
~~~

Expected abbreviated result:

~~~json
["run", "cafe"]
~~~

To observe the effect of **`preserve_original`**:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "fold_preserve_demo",
    "text": "Café"
  }'
~~~

Expected to return both **`café`** and **`cafe`** tokens. Compare `position` in the output: both forms can sit at the **same position**, allowing matches against either spelling of the same word.

Summary table:

| Analyzer | Output Tokens for "The Running in a Café" | What Changed? |
|---|---|---|
| `only_lower` | `the, running, in, a, café` | Lowercase normalization only |
| `fold_only` | `the, running, in, a, cafe` | `café` folded to `cafe` |
| `english_main` | `run, cafe` | Stop words dropped; `running` stemmed |
| `fold_preserve_demo` on "Café" | `café, cafe` | Preserves both original and folded forms |

Do not check only token arrays; also inspect `position` and `start_offset`/`end_offset`, since they affect phrase matching and highlighting.

### 8.4. Step 3 — Inspect Analyzers by Actual Mapped Field

Once the mapping exists, you can let Elasticsearch look up the field's analyzer automatically:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "field": "title",
    "text": "Running in the Café"
  }'

curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "field": "title.folded",
    "text": "Running in the Café"
  }'
~~~

On `title`, stopping and stemming apply; on `title.folded`, `running` and `the` are kept. This is a practical diagnostic check whenever a query yields unexpected results: inspect the **field mapping and tokens** before adjusting Query DSL.

### 8.5. Step 4 — Index Sample Documents

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/1?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "The Running Café",
    "category": "lifestyle",
    "lang": "en"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/2?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Running without Shoes",
    "category": "sports",
    "lang": "en"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/3?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Coffee at the Cafe",
    "category": "food",
    "lang": "en"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/4?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "The Running Club",
    "category": "sports",
    "lang": "en"
  }'
~~~

Make the data searchable with **a single refresh**:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_refresh" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_count?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

If all four PUTs succeeded and no other writes occurred, `_count=4`. Do not pass `refresh=true` on individual documents in high-volume write pipelines without evaluating refresh/segment overhead.

### 8.6. Step 5 — Verify Lowercasing and Stemming

Search `RUNNING` on `title`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title": "RUNNING"
      }
    },
    "_source": ["title", "category"],
    "size": 10
  }'
~~~

Expect **IDs 1, 2, and 4**. At index time, `running` was stemmed to `run`; at search time, `RUNNING` is lowercased and stemmed to `run`.

Try `match` with `"run"`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title": "run"
      }
    },
    "_source": ["title"],
    "size": 10
  }'
~~~

Expect **the same set of IDs 1, 2, and 4** in this lab. `_score` and ordering can vary due to BM25 and analyzer details; observing the **matching result set** is the primary goal.

Compare against `title.folded`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title.folded": "run"
      }
    },
    "size": 10
  }'
~~~

Expect **zero hits**, because `title.folded` keeps `running` without producing `run`. Same `_source.title`, different analyzer, different result set.

### 8.7. Step 6 — Verify Asciifolding

Search unaccented `cafe`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title": "cafe"
      }
    },
    "_source": ["title"],
    "size": 10
  }'
~~~

Expect **ID 1 and ID 3**: document 1 contains `Café`, document 3 contains `Cafe`, and both produce the term `cafe`.

Next try `"CAFÉ"`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title": "CAFÉ"
      }
    },
    "_source": ["title"],
    "size": 10
  }'
~~~

Expect the same IDs 1 and 3, thanks to lowercasing combined with folding. This illustrates **two normalization steps working together** in search results.

### 8.8. Step 7 — Verify the Effect of Stop Words

Send a query containing only a stop word:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title": "the"
      }
    },
    "size": 10
  }'
~~~

Expect **0 hits** because `the` is removed by the query analyzer, leaving zero terms in the query. On `title.folded`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title.folded": "the"
      }
    },
    "size": 10
  }'
~~~

Expect **IDs 1, 3, and 4**: all three titles contain `the`, and `fold_only` has no stop filter. This clearly demonstrates the **recall/precision trade-off and search intent**: for some apps, querying `the` is noise; for song or book titles, the word carries meaning.

If you need `zero_terms_query: all`, apply it deliberately to a specific query type and verify its impact on pagination and aggregations; do not make it a global default.

### 8.9. Step 8 — `term` Queries Do Not Analyze Like `match`

Try `term` on `title`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": {
        "title": "running"
      }
    },
    "size": 10
  }'
~~~

Expected **0 hits**, because `title` only contains the stem `run` for `running`, while `term` does not pass through the analyzer to turn `running` into `run`.

Try changing the literal to `run`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": {
        "title": "run"
      }
    },
    "size": 10
  }'
~~~

Expect **IDs 1, 2, 4**, because `run` matches the actual indexed term.

**Do not conclude "a `term` query on `text` always returns 0".** It can match when the request literal matches the exact indexed term. However, for natural language search, `match` is the right choice because it runs search-time analysis.

To match an unanalyzed full title string, use the `keyword` field `title.raw`:

~~~json
{
  "query": {
    "term": {
      "title.raw": "The Running Café"
    }
  }
}
~~~

Expected result is only **ID 1**. Declaring a `keyword` multi-field helps preserve exact matching alongside full-text search.

### 8.10. Step 9 — Combining Search and Filters in Query DSL

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "bool": {
        "must": [
          { "match": { "title": "running" } }
        ],
        "filter": [
          { "term": { "category": "sports" } },
          { "term": { "lang": "en" } }
        ]
      }
    },
    "_source": ["title", "category", "lang"],
    "size": 10
  }'
~~~

Expect **ID 2 and ID 4**: `match title=running` matches terms stemmed to `run`, while `category=sports` and `lang=en` are exact filters on `keyword` fields.

Inside `bool.must`, full-text clauses contribute to relevance scoring; `bool.filter` clauses do not contribute to `_score`. In applications combining vector search, analyzers remain essential for lexical/full-text retrieval and metadata filters, though they **do not replace** embedding generation.

### 8.11. Step 10 — Checking Mappings and Cleaning Up Lab Data

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_mapping?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_settings?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

When observing unexpected results, inspect `settings.analysis` and `mappings.properties.title`, test `_analyze` against that exact field, and confirm document counts after refresh.

Delete only if this index was created by you for the lab and holds no data you need to keep:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

`DELETE /{index}` deletes **the entire index**; never run it on business indexes.

## 9. Variations and Pitfalls to Watch For

### 9.1. Do Not Apply One Analyzer to All Fields

| Field | Query Goal | Design Direction |
|---|---|---|
| `product_title_en` | English full-text search | Tested English analyzer with stop/stem |
| `product_title_vi` | Vietnamese full-text search | Appropriate Vietnamese analyzer/word segmenter; do not attach an English stemmer |
| `brand` | Exact brand name filtering | `keyword` or normalizer per policy |
| `sku` | Exact lookup, code preservation | Unnormalized `keyword` if codes are sensitive |
| `description` | Long-form full-text | Dedicated analyzer; may differ from title |
| `category_id` | Exact filter/aggregation | `keyword` |
| `synonym_expanded` | Hits via synonyms | Index/search-time synonym design |

Some fields can use **multi-fields** to retain both heavily analyzed and closer-to-raw representations. This increases indexing work and storage, so measure whether it is worth the cost.

### 9.2. Do Not Treat `asciifolding` as Complete Vietnamese Processing

For example, `ma`, `má`, and `mà` carry different meanings. Mapping all of them to one unaccented form can make queries match far more broadly than intended. Vietnamese text also involves tone marks, `đ`, multi-syllable word segmentation, proper nouns, slang, and typos. Always **verify `asciifolding` output on specific characters using the Analyze API**.

One commonly considered pattern uses two subfields:

~~~text
title.vi_strict  -> analyzer preserving diacritics, suitable tokenizer/segmentation
title.vi_folded  -> analyzer supporting unaccented queries, verified with token tests
~~~

At search time, boost the diacritic-preserving field higher to favor exact matches while using the folded field for recall. Base this decision on a Vietnamese relevance test suite, because folding can introduce many false positives.

### 9.3. Watch Out for Stop Words in Specific Domains

In emails, medical codes, legal text, song titles, product names, or queries with negation, stop words can be critical. For instance, a product titled "The One" loses `the` if a matching stop filter is applied. Never drop stop words by default without empirical evidence of benefit.

Beyond changing hit sets, stop words affect **token positions** and can alter `match_phrase`, highlighting, synonyms, and phrase-based suggestions. Run tests with explicit expected results.

### 9.4. Stemming Can Cause Over-Stemming

In a specialized catalog, morphologically similar words can carry distinct technical meanings. If a stemmer collapses them to the same stem, hit counts rise while semantic accuracy drops. Consider lighter stemmers, an unstemmed comparison field, or a protection list via `keyword_marker`.

Run `_analyze` on actual domain vocabulary rather than checking only textbook examples like `running`/`run`.

### 9.5. Changing an Analyzer May Require Reindexing

Terms are generated **when documents are indexed**. Editing analyzers or mappings later **does not automatically re-analyze** already-stored documents. In particular, the index-time analyzer of an existing field usually cannot be changed arbitrarily on an open, populated index.

A practical migration path:

1. Create a new index `products-v2` with the target analyzers and mappings.
2. Reindex from a trusted source of truth or from the old index if suitable, verifying required fields.
3. Run the benchmark query suite on `products-v1` and `products-v2`, measuring relevance, latency, throughput, and disk usage.
4. Switch the search alias to the new index once verified.
5. Maintain an appropriate rollback/retention plan; delete the old index only after it is no longer needed.

Some **`search_analyzer`** settings can be adjusted via Update Mapping in supported versions; that affects **query analysis only** and does not rewrite already-indexed terms. Understand the impact on both sides before deploying.

### 9.6. Search API Results Can Differ from Word-by-Word Analyze API Checks

`_analyze` proves **tokenization** and token positions; Search API results also depend on:

- Query DSL structure (`match`, `match_phrase`, `multi_match`, `term`, `minimum_should_match`).
- `operator` and how the query constructs Boolean clauses.
- BM25, field length, term frequency, and `_score`.
- Filters, sorting, index refreshes, mappings, and actual indexed data.
- Synonyms, phrase positions, and search-time analyzer settings.

Thus, **an analyzer emitting the expected tokens** is a necessary condition for queries to work as intended, not sufficient proof of good relevance.

## 10. Quality and Performance Testing

When choosing between a lightly normalized pipeline and one with all four filters, build a representative dataset and query suite rather than checking a few easy-to-match English sentences.

| Test Category | Examples | What to Evaluate |
|---|---|---|
| Case variation | `RUNNING`, `Running`, `running` | Does lowercasing reduce missed matches? |
| Accent variation | `café`, `cafe` | How much does recall improve, and are there false positives? |
| Stop word only | `the`, `a` | Is an empty result right for the product? |
| Stop word in phrase | `running in a cafe` | Do phrase positions and `slop` still behave properly? |
| Morphological variation | `running`, `run` | Does the English stemmer group the desired inflections? |
| Domain-specific terms | Brand names, technical terms, SKUs | Are any folded or stemmed erroneously? |
| Vietnamese accents | Proper nouns and tone-differentiated homographs | Semantic loss after folding |
| Mixed language | Vietnamese sentences containing English product names | Are multi-fields or language routing needed? |
| Search workload | Top 20 hits + filters + sort | p95/p99 latency, throughput, heap, disk |
| Index workload | Bulk 100k documents | Write speed, index size, segment/merge cost |

A systematic measurement approach:

- **Recall@k:** among known labeled relevant documents, what fraction appear in the top `k`?
- **Precision@k:** within the top `k`, what fraction are genuinely relevant?
- **MRR/NDCG:** evaluates ranking quality when graded relevance labels exist.
- **Search p95/p99:** track tail latency, not just averages.
- **Index size and ingest throughput:** analyze the cost of additional terms and subfields.
- **Zero-result rate** and stop-word-only query volume: monitor systemic side effects.

Compare at least two analyzers on **the exact same dataset and query suite**, recording configs, mappings, versions, and measurement conditions. If results improve on English queries while degrading Vietnamese text, separate policies by language instead of forcing one pipeline on everything.

## 11. Connection to Java and Spring Data Elasticsearch

At the Java/Spring Boot layer, applications send documents and Query DSL via the Elasticsearch Java API Client or Spring Data Elasticsearch. Analyzers live in **index mappings and settings**; a DTO like:

~~~java
public record ArticleDocument(
    String title,
    String category,
    String language
) {}
~~~

gives no indication whether `title` is analyzed with `standard`, an English stemmer, or another analyzer. That must be verified from the live mapping.

Recommended deployment workflow:

1. Version-control index templates, settings, and analyzer JSON alongside application releases.
2. When deploying a new schema, create the corresponding index and verify `_mapping` and `_settings`.
3. Use `_analyze` and sample search tests to catch analyzer mistakes early.
4. In application code, use `match`/`match_phrase` for `text` fields and `term` for `keyword` filters.
5. When changing an index-time analyzer, create a new index, reindex, and perform a controlled alias switch.
6. Monitor empty queries, query latency, indexing throughput, and data consistency across refreshes.

Query DSL sent from Java carries the exact same semantics as the REST API:

~~~json
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "RUNNING CAFE",
              "operator": "and"
            }
          }
        }
      ],
      "filter": [
        { "term": { "category": "lifestyle" } }
      ]
    }
  }
}
~~~

Indexing `title` as `text` through an English pipeline can reduce `RUNNING CAFE` to `run` and `cafe`; filtering `category` as `keyword` requires an exact value match. Do not have Java manually lowercase or stem values using a different algorithm when Elasticsearch already owns those steps; inconsistent distributed processing breaks queries.

## 12. Self-Check Questions and Exercises

1. Distinguish a tokenizer from a token filter. Why are `lowercase`, `asciifolding`, `stop`, and `stemmer` typically placed after the tokenizer?
2. For `"The Running in a Café"`, list the tokens after each filter and explain the differences.
3. Does `lowercase` strip diacritics automatically? Does `asciifolding` perform stemming? Give examples.
4. Why can `preserve_original: true` increase recall while changing index size and relevance?
5. Stop words only make sense for a specific language or domain. Propose two scenarios where `the` should not be removed.
6. With the lab mapping, why does `match title="RUNNING"` return hits while `term title="running"` can return zero hits?
7. Why does `match title.folded="run"` fail to match documents containing `Running`?
8. When a query contains only stop words, what does `zero_terms_query` control?
9. Test `match_phrase` with `"running in a cafe"` and `"running cafe"`. Compare token positions and explain why results may differ.
10. Why should an English stemmer not be used on Vietnamese content? Propose a subfield design that prioritizes accented matches while still supporting unaccented queries.
11. If you need to modify the English stemmer on an index already holding millions of documents, why do you need a new-index and reindex plan?
12. Build a test suite of at least 15 labeled queries to measure precision@10 and recall@10 before changing an analyzer.

## 13. Analyzer Adoption Checklist

- [ ] Clearly identify **language, content type, domain, and query patterns**.
- [ ] Have a clear rationale for every filter: lowercase, asciifolding, stop, or stemmer.
- [ ] Do not apply English stop words or stemming to Vietnamese just because they are built in.
- [ ] Verify tokens with `_analyze` on actual fields and analyzers.
- [ ] Inspect token **positions** after stop filters if using phrase queries.
- [ ] Maintain a list of critical terms protected from folding/stemming, or add an exact subfield.
- [ ] Verify `text` vs. `keyword` mappings, and `match` vs. `term` queries.
- [ ] Maintain a relevance query suite covering case variations, accented/unaccented text, stop words, and inflections.
- [ ] Measure accuracy, zero-result rate, indexing throughput, index size, and search latency.
- [ ] Plan reindexing and alias cutover if changing an index-time analyzer.
- [ ] Check API and analyzer constraints of your Elasticsearch environment.
- [ ] Ensure Java/Spring Data Elasticsearch does not apply inconsistent client-side analysis algorithms.

## 14. Official References

- [Elasticsearch — Custom analyzer](https://www.elastic.co/docs/reference/text-analysis/analysis-custom-analyzer): combining tokenizers, character filters, and token filters.
- [Elasticsearch — Lowercase token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-lowercase-tokenfilter): lowercase normalization.
- [Elasticsearch — ASCII folding token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-asciifolding-tokenfilter): Unicode character folding, `preserve_original`.
- [Elasticsearch — Stop token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-stop-tokenfilter): stop word sets and custom configuration.
- [Elasticsearch — Stemmer token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-stemmer-tokenfilter): language-based stemming.
- [Elasticsearch — Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze): inspecting tokens and positions.
- [Elasticsearch — Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query): query-time analysis and zero terms.
- [Elasticsearch — Search analyzer](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-analyzer): specifying a query-time analyzer when needed.

**Key takeaway:** **lowercase** normalizes letter case, **asciifolding** handles partial diacritic/character differences, **stop** removes listed tokens, and **stemming** reduces inflections to a stem. They are composable steps that do not substitute for one another. Inspect `_analyze` first, validate with Query DSL next, and choose pipelines based on real search quality for your language and business domain.
