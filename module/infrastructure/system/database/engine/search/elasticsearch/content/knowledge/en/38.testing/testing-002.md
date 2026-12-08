# Testing Analyzers, Normalizers, and Synonym Sets

Analyzers, normalizers, and synonyms determine how Elasticsearch interprets document content and search queries. A small change in a tokenizer, token filter, or synonym rule can alter indexed tokens, the set of matching documents, token positions in phrase queries, and relevance scores. Checking only whether a request returns HTTP 200 still allows many search bugs to slip into production.

Testing should span multiple layers: inspect output tokens with the Analyze API, verify that normalizers produce a single token, check synonym graphs and token positions, and run queries against sample documents to confirm actual search behavior. A test suite should include Vietnamese or target-language text, Unicode diacritics, punctuation, letter casing, compound words, one-way and two-way synonyms, and edge cases.

This lesson belongs to the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, and document analytics—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search—alongside shard administration, query optimization, security, backup, and Java or Spring Data Elasticsearch integration. Within the **Testing** chapter, this lesson focuses on testing analyzers, normalizers, and synonym sets to protect search quality across mapping and analysis configuration changes.

## 1. Testing objectives and scope

The three components serve distinct roles:

- **Analyzer** transforms text into a stream of tokens. It can consist of character filters, a tokenizer, and token filters.
- **Normalizer** normalizes a `keyword` value into a single token, typically used for case-insensitive or accent-insensitive exact matching.
- **Synonym** expands or replaces equivalent words/phrases so a query can match documents using different wording.

An analyzer typically has three stages:

~~~mermaid
flowchart LR
    INPUT[Input text] --> CHAR[Character filters]
    CHAR --> TOKEN[Tokenizer]
    TOKEN --> FILTER[Token filters]
    FILTER --> OUTPUT[Token stream]
~~~

Example input:

**CAFÉ Laptop, wireless keyboard!**

An analyzer with `lowercase` and `asciifolding` can produce tokens:

**cafe**, **laptop**, **wireless**, **keyboard**

A normalizer does not perform word splitting like an analyzer. For the keyword **ÉLECTRO-ÉLITE**, a `lowercase` and `asciifolding` normalizer can produce a single token **electro-elite**, preserving the hyphen within the same value.

A synonym filter can add alternative tokens. With the rule **laptop, notebook**, a query containing `laptop` can be expanded to match documents containing `notebook`, and vice versa.

### Questions tests must answer

1. Which tokens is the input text split into?
2. Do tokens have the right order and positions?
3. Do offsets point to the correct spans in the original text?
4. Are letter casing, Unicode diacritics, and punctuation handled properly?
5. Does the normalizer always emit a single token?
6. Do synonyms expand in the right direction and for the right phrases?
7. Does the search analyzer align with the index analyzer as designed?
8. Do real queries return the right documents without introducing unintended false positives?
9. Are synonym changes applied without reindexing in search-time synonym setups?
10. Are index-time analyzer changes handled via a new index and reindexing workflow?

## 2. Preparing a test index

Use a dedicated test index so you do not alter production analyzers or data. For example, create an index **catalog-analysis-test** with:

- **title:** `text`, using an index-time analyzer and a search analyzer with synonyms.
- **description:** `text`, using a basic analyzer.
- **sku:** `keyword`, using a normalizer for case- and accent-insensitive exact matching.

Create the index:

~~~json
PUT catalog-analysis-test
{
  "settings": {
    "analysis": {
      "filter": {
        "catalog_synonyms": {
          "type": "synonym_graph",
          "synonyms": [
            "laptop, notebook",
            "television, tv",
            "ny, new york"
          ],
          "updateable": true
        }
      },
      "analyzer": {
        "catalog_index": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding"
          ]
        },
        "catalog_search": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding",
            "catalog_synonyms"
          ]
        }
      },
      "normalizer": {
        "sku_normalizer": {
          "type": "custom",
          "filter": [
            "lowercase",
            "asciifolding"
          ]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword",
        "normalizer": "sku_normalizer"
      },
      "title": {
        "type": "text",
        "analyzer": "catalog_index",
        "search_analyzer": "catalog_search"
      },
      "description": {
        "type": "text",
        "analyzer": "standard"
      }
    }
  }
}
~~~

In the example, **synonym_graph** is placed in the search analyzer. This is the common approach for multi-word synonyms because the token graph preserves the position information needed for phrase queries. **updateable: true** allows the search analyzer to be reloaded through Elasticsearch's supported mechanism when synonym rules change.

Do not use `synonym_graph` inside an index analyzer as if it were an ordinary token filter for indexing all variants. With synonym graphs, search-time usage is standard; if you choose index-time synonyms, understand the consequences for stored tokens and the need to reindex when rules change.

### Index sample documents

~~~json
POST catalog-analysis-test/_bulk?refresh=true
{"index":{"_id":"1"}}
{"sku":"ÉLECTRO-ÉLITE","title":"Portable laptop","description":"Lightweight computer for travel"}
{"index":{"_id":"2"}}
{"sku":"TV-900","title":"Television display","description":"Large screen for home entertainment"}
{"index":{"_id":"3"}}
{"sku":"NY-TRAVEL","title":"New York city guide","description":"Travel guide for the city"}
{"index":{"_id":"4"}}
{"sku":"COFFEE-01","title":"Coffee maker","description":"Kitchen appliance"}
~~~

**refresh=true** is suitable for small test datasets so documents become immediately searchable after bulk indexing. Avoid enabling refresh after every document in production indexing pipelines.

## 3. Testing analyzers with the Analyze API

The Analyze API is the fastest way to see how a string of text is analyzed into tokens. You can test an analyzer by name or test the analyzer bound to a field.

### Testing the analyzer bound to a field

~~~json
POST catalog-analysis-test/_analyze
{
  "field": "title",
  "text": "CAFÉ LAPTOP"
}
~~~

When specifying **field**, Elasticsearch resolves the analyzer configured on that field in the mapping. Here, that is the index analyzer **catalog_index**, so the expected output includes the tokens **cafe** and **laptop**.

Using `field` in tests catches cases where a field mapping points to the wrong analyzer or an index template failed to apply as expected.

### Testing a specific analyzer

~~~json
POST catalog-analysis-test/_analyze
{
  "analyzer": "catalog_search",
  "text": "CAFÉ LAPTOP"
}
~~~

The search analyzer includes `lowercase`, `asciifolding`, and `synonym_graph`. The output can contain the tokens **cafe**, **laptop**, and **notebook**. Alternative tokens may share the same `position` as the original token; do not just check the list of terms—inspect `position` and `positionLength` as well.

### Enabling `explain` to inspect each stage

~~~json
POST catalog-analysis-test/_analyze
{
  "analyzer": "catalog_search",
  "text": "CAFÉ LAPTOP",
  "explain": true
}
~~~

With **explain** enabled, the response provides more detail about the analyzer components and the output at each stage. The exact structure depends on the version, but it typically helps identify which character filter, tokenizer, or token filter added, dropped, or transformed a token.

### Token attributes to verify

| Attribute | Meaning | Bugs that can be caught |
|---|---|---|
| `token` | Token string value | Wrong lowercasing, folding, stemming, or synonym |
| `position` | Token position in the stream | Phrase query mismatch or skewed graph |
| `positionLength` | Path length of the token in the token graph | Multi-word synonym failing to preserve structure |
| `start_offset` | Start offset in the original text | Highlighting or offset drift |
| `end_offset` | End offset in the original text | Highlighting cutting the wrong span |
| `type` | Token type | Tokenizer classifying tokens unexpectedly |

Do not assert only the token count. Two analyzers may return the same number of tokens with different order, positions, or offsets, leading to different query behavior.

## 4. Building an analyzer test suite from realistic data

A good test suite uses a small corpus representative of production data. Each test case has a clear input and expected output.

Example corpus for a basic analyzer:

| Group | Input | What to verify |
|---|---|---|
| Uppercase | `ELASTICSEARCH` | Lowercased to `elasticsearch` |
| French accents | `café` | `asciifolding` produces `cafe` |
| Punctuation | `search, engine!` | Punctuation handled properly by tokenizer |
| Hyphenation | `Wi-Fi` | Tokenization matches product rules |
| Alphanumeric | `Model X200` | Alphanumeric tokens preserved as expected |
| Whitespace | Multiple spaces | No empty tokens created |
| Unicode | `cộng hòa` | Characters are not lost or corrupted |
| Empty string | Empty string | No tokens emitted |
| Punctuation only | `!!!` | No unwanted tokens emitted |
| Long text | Long product description | Token count and analysis time stay within bounds |

For Vietnamese, do not assume the `standard` analyzer automatically segments words according to Vietnamese semantics. For instance, **máy tính xách tay** may be split into tokens at tokenizer boundaries, which does not mean Elasticsearch understands compound words or domain synonyms. If deep linguistic analysis is required, choose an analyzer/plugin compatible with your version and test against a real Vietnamese corpus.

In particular, do not apply `asciifolding` to every Vietnamese field by default. Stripping diacritics can collapse distinct words with different meanings into the exact same token form. Determine whether the product genuinely needs accent-insensitive search, then measure false positives across pairs of words differentiated by diacritics. You can use a dedicated subfield for accent-insensitive search while keeping the original accented field for more precise queries, and compare relevance before rollout.

### Testing character filters

If using **html_strip**, verify HTML is stripped before tokenization:

~~~json
POST _analyze
{
  "char_filter": [
    "html_strip"
  ],
  "tokenizer": "standard",
  "filter": [
    "lowercase"
  ],
  "text": "<p>Wireless <b>Keyboard</b></p>"
}
~~~

Expected output consists of tokens from the text content without HTML tags. Add tests for entities such as **&amp;**, nested tags, and markup-only content.

If using **pattern_replace**, test matching strings, non-matching strings, and regexes that could affect more characters than intended. An overly broad regex can strip characters that distinguish SKUs or product codes.

### Testing tokenizers

The tokenizer defines token boundaries. Run the same input through multiple tokenizers to understand the differences:

- **standard:** suitable for most general text.
- **keyword:** keeps the entire input as a single token.
- **whitespace:** splits on whitespace.
- **ngram** or **edge_ngram:** generates sub-tokens for autocomplete; check `min_gram`/`max_gram` and the resulting token multiplication.

For autocomplete, test input prefixes, very short words, long words, Unicode, and token count limits. Avoid using the same `ngram` analyzer at search time unless intentional, as queries can become overly expanded.

### Testing token filters

Test each filter independently before testing the full analyzer chain:

- **lowercase:** letter casing.
- **asciifolding:** accented and unaccented characters.
- **stop:** stopwords removed at the intended stage.
- **stemmer:** inflected words reduced properly for the language.
- **trim:** whitespace around tokens handled.
- **synonym_graph:** words/phrases expanded while preserving the position graph.

When chaining multiple filters, order matters. For example, `lowercase` and `asciifolding` should usually run before `synonym_graph` so both the text and synonym rules are normalized consistently. Placing a `stop` filter before synonyms can strip words appearing inside rules; test carefully when rules include stopwords.

## 5. Testing normalizers

A normalizer is declared on a `keyword` field. It normalizes the entire value into a single token and does not tokenize into multiple tokens.

In the sample index, **sku** uses **sku_normalizer**. Test it directly:

~~~json
POST catalog-analysis-test/_analyze
{
  "normalizer": "sku_normalizer",
  "text": "ÉLECTRO-ÉLITE"
}
~~~

The expected result is a single token **electro-elite**. Tests should verify:

- Exactly one token is produced.
- The token value equals the expected normalized string.
- Hyphens or meaningful code characters are preserved.
- Null/empty values are handled according to application rules.
- Equivalent Unicode strings are handled as designed.

### Verifying normalizers through real queries

After indexing the sample documents, search using an uppercase, accented value:

~~~json
GET catalog-analysis-test/_search
{
  "query": {
    "term": {
      "sku": "ÉLECTRO-ÉLITE"
    }
  }
}
~~~

For a `keyword` field with a normalizer, the `term` query value is normalized using the field's normalizer. Results should contain the document whose SKU was indexed as **electro-elite**.

This test verifies both the mapping and query execution. Calling the Analyze API with the normalizer name alone does not prove the field in the index actually uses that normalizer.

### Limitations to remember

- A normalizer must emit a single token.
- Do not use tokenizers or token filters that produce multiple tokens.
- Do not use synonyms or stemming as a substitute for an analyzer.
- Do not apply a normalizer to a `text` field.
- If you change the normalizer on an existing field, you typically must create a new index and reindex to re-normalize existing data.

For SKUs, emails, country codes, or identifiers, a normalizer must preserve meaningful characters. Do not strip diacritics or delimiters if they distinguish two different business codes.

## 6. Testing `synonym` and `synonym_graph`

Synonyms allow a query for one word or phrase to match documents using another expression. For example:

- **laptop, notebook:** bidirectional; searching `laptop` can match `notebook` and vice versa.
- **television, tv:** bidirectional.
- **laptop => notebook:** unidirectional; `laptop` is replaced by `notebook` per the rule, without inferring the reverse direction.

Distinguish **equivalent rules** using commas from **explicit mapping rules** using arrows. Test both permitted and non-permitted directions.

### Testing single-word synonyms

~~~json
POST catalog-analysis-test/_analyze
{
  "analyzer": "catalog_search",
  "text": "notebook"
}
~~~

With the rule **laptop, notebook**, the token graph should include equivalent alternatives at the corresponding position. Check token terms and positions to confirm the rule is applied.

### Testing multi-word synonyms

With the rule **ny, new york**, the analyzer can produce a token graph with multiple equivalent paths. `position` and `positionLength` are critical because **new york** spans two tokens whereas **ny** is a single token.

~~~json
POST catalog-analysis-test/_analyze
{
  "analyzer": "catalog_search",
  "text": "ny travel"
}
~~~

When testing phrase queries, do not only assert that tokens **new** and **york** exist; verify the graph structure so the query builder can generate valid phrase alternatives. **synonym_graph** is designed to preserve this structure at search time.

### Testing `match` queries

~~~json
GET catalog-analysis-test/_search
{
  "query": {
    "match": {
      "title": "notebook"
    }
  }
}
~~~

With the configured search analyzer, querying `notebook` matches the document whose title contains `laptop`. Tests should assert exact document IDs and confirm unrelated documents are not matched.

### Testing phrase queries

~~~json
GET catalog-analysis-test/_search
{
  "query": {
    "match_phrase": {
      "title": "new york"
    }
  }
}
~~~

Test phrase queries with multi-word synonym phrases to ensure the token graph is interpreted properly. You can also test **auto_generate_synonyms_phrase_query** on `match` queries if the application uses that option; behavior must align with your Elasticsearch version and query type.

### Testing synonym directionality

For a one-way rule **laptop => notebook**, create two tests:

1. Querying `laptop` expands/replaces per the rule to find documents containing `notebook`.
2. Querying `notebook` does not automatically find documents containing only `laptop` if the rule defines no reverse direction.

This is a critical test because writing a rule backward can dramatically inflate or shrink the result set.

## 7. Managing synonym sets and testing rule updates

When a synonym collection is shared across multiple indices, it can be managed centrally using the Synonyms API if supported by your Elasticsearch version. Create the synonym set before creating an analyzer that references it.

Example:

~~~json
PUT _synonyms/catalog-synonyms
{
  "synonyms_set": [
    {
      "id": "laptop-notebook",
      "synonyms": "laptop, notebook"
    },
    {
      "id": "tv-television",
      "synonyms": "tv, television"
    },
    {
      "id": "ny-new-york",
      "synonyms": "ny, new york"
    }
  ]
}
~~~

An analyzer can reference the synonym set:

~~~json
PUT catalog-synonym-set-test
{
  "settings": {
    "analysis": {
      "filter": {
        "catalog_synonyms": {
          "type": "synonym_graph",
          "synonyms_set": "catalog-synonyms",
          "updateable": true
        }
      },
      "analyzer": {
        "catalog_search": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding",
            "catalog_synonyms"
          ]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "standard",
        "search_analyzer": "catalog_search"
      }
    }
  }
}
~~~

Synonyms API syntax and capabilities depend on the Elasticsearch version. If the cluster does not support synonym sets yet, use inline synonyms or file-based synonyms according to the mechanism supported by that version.

### Testing after updating a synonym set

After updating rules:

1. Read back the synonym set to verify contents and rule IDs.
2. Run the Analyze API using the analyzer referencing the set.
3. Verify the token graph for both new and existing terms.
4. Run queries against a fixed document set.
5. Verify existing rules still work.
6. Check synonym parsing error metrics and search latency.
7. Confirm all nodes/shards are using the new analyzer according to the version's reload mechanism.

A search analyzer using a synonym set can be updated without reindexing documents because synonyms are applied at query time. Whether reload happens automatically or requires an explicit call depends on the synonym source type and version; with file-based synonyms, calling reload search analyzers is typically required after updating the file:

~~~http
POST catalog-synonym-set-test/_reload_search_analyzers
~~~

Do not assume a synonym update request has immediately taken effect across all nodes. Verify with the Analyze API and search behavior after changes before concluding the rollout.

### Inline synonyms vs. file-based synonyms

| Management approach | Advantages | What to test |
|---|---|---|
| Inline rules in index settings | Simple, easy to reproduce in tests | Settings changes usually require a new index or appropriate workflow |
| Synonyms API set | Centralized management, convenient rule updates | Version support, reload behavior, and rule IDs |
| File-based synonyms | Files managed outside index config | File sync across nodes, read permissions, reload, and consistency |

Whichever approach you choose, version-control synonym rules within your deployment workflow. A synonym change can impact ranking, hit counts, and search experience just like a code change.

## 8. Testing end-to-end search behavior

The Analyze API checks the token stream, but the ultimate test is which documents a query returns.

With the sample index:

- Query **notebook** must find the document titled **Portable laptop**.
- Query **tv** must find the document titled **Television display**.
- Query **ny** must find the document titled **New York city guide**.
- Query **coffee** must find the coffee maker document.
- Unrelated queries must not match the documents above.

Test request:

~~~json
GET catalog-analysis-test/_search
{
  "query": {
    "match": {
      "title": {
        "query": "notebook",
        "operator": "and"
      }
    }
  }
}
~~~

Use **operator: and** to require query tokens to match together according to `match` query semantics. When synonyms generate multiple token alternatives, verify results on sample data to avoid assuming everyday AND/OR behavior.

### Testing false positives and false negatives

**False negative:** a document that should be found does not appear. Causes can include a missing rule direction, incompatible index/search analyzers, or a filter dropping a token.

**False positive:** an irrelevant document still appears. Causes can include overly broad synonyms, an inverted one-way rule, stopwords, or tokenization making queries match too easily.

Every important synonym should have at least:

- Positive tests for each valid phrasing.
- Negative tests for similar-looking but non-equivalent terms.
- Directionality tests for the rule.
- Phrase tests when multi-word expressions are involved.
- Unicode/case tests if rules contain special characters.
- Regression tests for existing popular queries.

### Checking actual mappings

Retrieve the mapping to confirm fields use the intended analyzer and normalizer:

~~~http
GET catalog-analysis-test/_mapping
~~~

Do not inspect only configuration files in source control. An existing index might have been created from an old template or stale mapping. Integration tests must verify actual mappings inside the test cluster.

## 9. Testing filter order and analyzer interactions

Filters are not independent when their order changes. For example:

- `lowercase` before synonyms keeps rules case-insensitive.
- `asciifolding` before synonyms ensures accented rules and unaccented input normalize consistently.
- `stop` before synonyms can strip tokens that appear inside rules.
- `stemmer` before synonyms can alter the word form received by the synonym parser.

Test small configurations first, then test the composite analyzer. If synonym rules include multiple words, inspect the token graph rather than only checking the final token set.

An ordering test matrix:

| Filter chain | What to verify |
|---|---|
| `lowercase` → `asciifolding` | Case and diacritic normalization |
| `lowercase` → `asciifolding` → `synonym_graph` | Synonym rules receive normalized tokens |
| `lowercase` → `stop` → `synonym_graph` | Whether rules containing stopwords are altered unintentionally |
| `lowercase` → `stemmer` | Inflected words reduced accurately per language |
| `lowercase` → `asciifolding` → `stemmer` | Interaction between folding and stemming |

There is no single filter order that fits every language. Choose the order based on data semantics and verify with a real corpus.

## 10. Designing a golden test corpus

A golden corpus is a fixed set of inputs paired with expected outputs used to detect regressions when analyzers or synonyms change.

Each record can contain:

- Test case ID.
- Analyzer or normalizer under test.
- Input text.
- Expected token list.
- Critical positions/offsets.
- Expected query.
- Document IDs that must match.
- Document IDs that must not match.
- Synonym rules version.

Example test table:

| Case | Input/query | Expected output |
|---|---|---|
| A01 | CAFÉ | token `cafe` |
| A02 | Wireless Keyboard | tokens `wireless`, `keyboard` |
| N01 | SKU ÉLECTRO-ÉLITE | single token `electro-elite` |
| S01 | query `notebook` | matches document with `laptop` |
| S02 | query `tv` | matches document with `television` |
| S03 | query `ny` | matches document with `new york` |
| S04 | reverse query on explicit rule | no match if reverse direction is undefined |
| P01 | phrase `new york` | phrase semantics preserve token graph |

Manage the golden corpus as versioned test data. When intentionally changing synonyms, update expected outputs in the same pull request and document the business reason. Never modify expected outputs just to make tests pass without checking user impact.

## 11. Automating tests

Tests can be divided into three layers:

### Unit tests for configuration and rules

Verify analyzer configurations, synonym rule lists, mapping models, and test fixtures. Unit tests can catch missing settings or malformed rules before calling Elasticsearch, but they do not replace real analyzer testing because tokenization runs server-side.

### Integration tests against real Elasticsearch

Use an isolated Elasticsearch instance pinned to the deployment version. Tests should:

1. Start the test cluster.
2. Create indices and analyzers.
3. Run the Analyze API.
4. Index golden documents.
5. Refresh indices in tests.
6. Run `match`, phrase, and `term` queries.
7. Assert IDs, token positions, and results.
8. Delete indices after tests.

These can run via Testcontainers, Docker Compose, or a dedicated test cluster. Never run destructive tests against production indices.

### Regression tests during version upgrades

Analyzer behavior, plugins, and synonym parsing can change across Elasticsearch or plugin versions. Before upgrading:

- Run the golden corpus on the current version.
- Re-run it on the target version.
- Compare token streams, positions, and search results.
- Verify plugin compatibility.
- Verify synonym sets and reload behavior.
- Measure search latency with a representative corpus.
- Roll out only after any discrepancies are explained and accepted.

Do not mock Elasticsearch to verify tokenization. Mocks can test that the application sends the right request, but they do not execute the actual server-side analyzer.

## 12. When is reindexing needed?

Distinguish between index-time and search-time changes:

| Change | Impact | Action typically needed |
|---|---|---|
| Index analyzer | Tokens stored in the inverted index | Create new index and reindex |
| `keyword` field normalizer | Normalized keyword values at index time | Create new index and reindex |
| Search analyzer | Query analysis at search time | Check mapping/settings update support by version |
| Search-time synonym set | Query expansion at search time | Update set and verify reload; usually no reindex needed |
| Index-time synonym | Tokens stored in the index | Reindex when rules change |
| Index-time character filter/tokenizer | Stored token boundaries | Create new index and reindex |

Changing search-time synonyms usually avoids reindexing because documents retain their original tokens. However, if you change an index analyzer or normalizer, already indexed tokens/terms are not automatically regenerated. You must create a new index with the new settings, reindex the data, and switch aliases after verification.

## 13. Measuring performance impact

Analyzers and synonyms can increase query processing or indexing costs.

Monitor:

- Average token count per field.
- Inverted index size.
- Indexing throughput and ingest latency.
- Search latency p50/p95/p99.
- Query clause count after synonym expansion, where observable.
- Heap, CPU, and search thread pool.
- Synonym parsing or reload error rates.
- Result rates and click-through by query if the product has telemetry.

Bidirectional or multi-phrase synonyms can expand queries substantially. Avoid overly broad rules—such as grouping loosely related terms together—when users expect precise results.

Benchmarks must use the same index, dataset, query set, and load. Measure both common queries and queries with heavy synonym expansion. Do not benchmark a single simple word and extrapolate performance to the entire search workload.

## 14. Common testing mistakes

- **Checking only HTTP 200:** a successful request does not prove tokens and search results are right.
- **Asserting only token lists:** ignoring `position`, `positionLength`, and offsets can break phrase queries.
- **Testing custom analyzers while ignoring field mappings:** the actual field may be using a different analyzer.
- **Using `synonym_graph` at the wrong stage:** multi-word token graphs must be handled properly at search time.
- **Inverting explicit synonym rules:** causes false positives or false negatives.
- **Not checking rules after `lowercase`/`asciifolding`:** the synonym parser may interpret rules differently than expected.
- **Updating synonyms without verifying reload:** nodes may not yet share the updated rules.
- **Changing index analyzers without reindexing:** existing data retains old token streams.
- **Using a normalizer to split words:** normalizers emit only a single token.
- **Using an overly small corpus:** misses Unicode, punctuation, compound words, and dirty data.
- **Writing only positive tests:** fails to catch overly broad synonyms.
- **Mocking Elasticsearch to test analyzers:** mocks do not execute server-side analyzers.
- **Not pinning Elasticsearch/plugin versions:** test results become non-reproducible across environments.

## 15. Pre-release testing workflow

1. Lock down business goals for analyzers, normalizers, and each synonym group.
2. Create a test index with the intended mapping configuration.
3. Run the Analyze API for every analyzer and normalizer.
4. Check tokens, `position`, `positionLength`, offsets, and `explain`.
5. Test single-word, multi-word, bidirectional, and unidirectional synonyms.
6. Index golden documents and run `match`/phrase/`term` queries.
7. Check false positives, false negatives, and filter ordering.
8. Update a test synonym set and verify reload behavior.
9. Measure latency and token counts on representative data.
10. Run regressions on the target Elasticsearch version.
11. Identify changes requiring reindexing and prepare alias cutover if needed.
12. Archive test results alongside mapping, analyzer, and synonym rule versions.

## 16. Analyzer, normalizer, and synonym regression checklist

- [ ] Analyzers are bound to the right fields in the mapping.
- [ ] Character filters and tokenizers handle representative data properly.
- [ ] `lowercase` and `asciifolding` produce expected results.
- [ ] Stopwords and stemmers are tested per language.
- [ ] Tokens, `position`, `positionLength`, and offsets match expected output.
- [ ] Normalizers always emit one token and preserve required business characters.
- [ ] `term` queries on `keyword` fields normalize accurately.
- [ ] Bidirectional and explicit unidirectional synonyms have dedicated tests.
- [ ] Multi-word synonyms are verified with token graphs and phrase queries.
- [ ] Filter ordering does not unintentionally alter synonym rules.
- [ ] Synonym sets are versioned and tested after updates.
- [ ] Search analyzer reload behavior is verified on the live version.
- [ ] Search results are verified with positive and negative document IDs.
- [ ] Golden corpus covers Unicode, punctuation, compound words, and edge cases.
- [ ] Integration tests run against real Elasticsearch, not mocks alone.
- [ ] Index analyzer/normalizer changes include a reindexing plan.
- [ ] Performance and search relevance are compared before and after changes.

Testing analyzers, normalizers, and synonyms requires verifying both token streams and real query outcomes. The Analyze API reveals each analysis step; the golden corpus protects critical language cases; integration tests confirm mappings and search behavior work together. By versioning synonyms, measuring performance, and clearly separating search-time from index-time changes, teams can improve search quality while keeping regressions and reindexing plans under control.
