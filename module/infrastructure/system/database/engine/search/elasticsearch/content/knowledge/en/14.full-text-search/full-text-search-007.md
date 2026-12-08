# Choosing Analyzers for Queries and Detecting Token Mismatches

Elasticsearch does not search directly over raw text strings the way human eyes read them. For `text` fields, content is typically passed through an **analyzer** to convert it into tokens, and Lucene builds an inverted index from those tokens. When a user searches, the query can also be analyzed into tokens before matching against the index. If these two processes produce incompatible tokens, documents may fail to be found even when the original strings look identical.

This lesson belongs to the **Full-Text Search** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It focuses on choosing the **index analyzer**, **search analyzer**, and **search quote analyzer**, inspecting tokens via the **Analyze API**, detecting token mismatches, and handling discrepancies caused by tokenizers, lowercasing, Vietnamese diacritics, stopwords, stemming, and synonyms. This forms the foundation for designing Query DSL, relevance scoring, multilingual search, and integrating Elasticsearch with Java or Spring Data Elasticsearch.

## 1. How Do Analyzers Affect Search Results?

An analyzer typically comprises three ordered components:

1. **Character filters** (optional): transform text before tokenization, e.g., stripping HTML tags or replacing specific characters.
2. **Tokenizer**: splits strings into initial tokens, e.g., on word boundaries or whitespace.
3. **Token filters**: normalize, remove, or expand tokens, e.g., `lowercase`, `asciifolding`, `stop`, `stemmer`, `synonym_graph`.

~~~mermaid
flowchart LR
    A["Input string"] --> B["Character filters"]
    B --> C["Tokenizer"]
    C --> D["Token filters"]
    D --> E["Token list"]
    E --> F["Inverted index or query"]
~~~

Example with the string `The QUICK Foxes`:

| Stage | Illustrative Output |
| --- | --- |
| Input | `The QUICK Foxes` |
| Standard tokenizer | `The`, `QUICK`, `Foxes` |
| Lowercase | `the`, `quick`, `foxes` |
| English stop filter | `quick`, `foxes` |
| English stemmer | May normalize `foxes` to root `fox` |

Actual tokens depend on the analyzer, filter order, and Lucene version. Never guess results merely from filter names; use the Analyze API to observe them.

### 1.1. Index Analyzer vs. Search Analyzer

Text analysis happens at two distinct times for different purposes:

| Component | When Used | Purpose |
| --- | --- | --- |
| **Index analyzer** (`analyzer`) | When indexing documents | Generates tokens stored in the inverted index |
| **Search analyzer** (`search_analyzer`) | When analyzing query input on the field | Generates tokens to match against indexed tokens |
| **Search quote analyzer** (`search_quote_analyzer`) | When analyzing quoted/phrase queries such as phrase queries | Can apply separate rules for phrase search |

If `search_analyzer` is not configured, Elasticsearch normally uses the field's analyzer as the search analyzer. If configured separately, queries and documents can intentionally be normalized differently, provided the output tokens remain capable of matching.

Example:

~~~json
{
  "type": "text",
  "analyzer": "catalog_index",
  "search_analyzer": "catalog_search",
  "search_quote_analyzer": "catalog_phrase_search"
}
~~~

Not every field needs three distinct analyzers. Start with one consistent analyzer for indexing and searching; only split out a separate search analyzer when clearly needed, such as search-time synonyms, query normalization, or phrase handling.

### 1.2. Why Might Different Analyzers Be Needed at the Two Stages?

Common scenarios:

- **Autocomplete:** indexing generates prefixes via edge n-grams, while search analyzer keeps queries concise.
- **Synonyms:** index stores original tokens, while search analyzer expands synonyms at query time.
- **Stopwords:** stopwords may be stripped during indexing and searching, or retained in phrase queries depending on positional/semantic requirements.
- **Diacritic and case normalization:** compatible rules must apply to both documents and queries.
- **Stemming:** indexing and searching usually need the same rule family so `running` and `run` can match.

Using different analyzers is not automatically a bug. **Token mismatch becomes a problem when the difference breaks matching expected by business logic.**

## 2. Which Queries Analyze Input, and Which Do Not?

One common reason learners suspect an analyzer is broken is using the wrong Query DSL type.

| Query | Analyzes input using the field's search analyzer? | When to Use |
| --- | --- | --- |
| `match` | Yes | Full-text search |
| `match_phrase` | Yes | Phrase search by token position |
| `multi_match` | Yes, per the relevant fields' analyzers or query config | Searching across multiple text fields |
| `query_string` / `simple_query_string` | Analyzes text portions per corresponding config, alongside dedicated syntax | Queries with operators/syntax |
| `term` | **No** | Exact matching of indexed values |
| `terms` | **No** | Exact matching against one of several values |
| `prefix` | Does not tokenize input like `match` | Prefix matching against indexed terms |
| `wildcard` | Does not run full-text analyzer on patterns | Character pattern matching on appropriate fields |

For instance, if `title` is `text` and the index analyzer turns `Bluetooth` into `bluetooth`, a `match` query with `"BLUETOOTH"` can match because the search analyzer lowercases the query. However, `term` with `"BLUETOOTH"` does not automatically lowercase; it checks for the exact term `"BLUETOOTH"` in the index.

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "title": "BLUETOOTH"
    }
  }
}
~~~

Compare with:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "term": {
      "title": "BLUETOOTH"
    }
  }
}
~~~

A `term` query on a `text` field is rarely the right choice for general word search. When exact matching is needed, use a `keyword` field or a multi-field like `title.raw`; for full-text search, use `match`.

## 3. Choosing an Analyzer Based on Language and Search Goals

There is no single best analyzer for all content types. You must evaluate language, text format, query type, and normalization tolerance.

| Data | Analyzer Strategy | What to Verify |
| --- | --- | --- |
| Ordinary English | `english` analyzer or custom analyzer | Stopwords, stemming, proper nouns, and technical terms |
| Vietnamese | `standard` combined with appropriate normalization rules; consider specialized word segmentation | Diacritics, `đ`, multi-syllable compounds, and diacritic-free user input |
| Product codes / SKUs | Usually `keyword`, optionally with a normalizer | Hyphens, casing, leading zeros, and exact-match rules |
| Logs and machine-generated strings | `keyword`, `wildcard`, or format-specific analyzer | Delimiters, paths, IPs, timestamps, and patterns |
| Multilingual text | Separate fields per language or multi-fields | Per-document language and matching analyzer |
| Autocomplete | `search_as_you_type`, edge n-grams, or completion suggester | Word order, prefixes, index size, and latency |
| Synonym search | Search-time `synonym_graph` or suitable mechanism | Synonyms, phrases, and token positions |

### 3.1. Language Analyzers May Apply Stemming and Stopwords

Elasticsearch ships built-in language analyzers for many languages. Example:

~~~http
POST /_analyze
Content-Type: application/json

{
  "analyzer": "english",
  "text": "The foxes are running quickly"
}
~~~

The `english` analyzer combines a tokenizer with language filters such as lowercasing, stopwords, and stemming. Inspect the actual token stream via the response.

**Do not choose an analyzer merely because the language name sounds close.** The `english` analyzer is unsuitable for Vietnamese text; nor does any language analyzer automatically handle all proper nouns, product codes, or mixed-language content.

### 3.2. Vietnamese: Diacritics, the Letter `đ`, and Word Segmentation

Vietnamese has characteristics requiring dedicated testing:

- Casing: `ĐIỆN THOẠI` and `điện thoại`.
- Tone marks and vowels: `dien thoai` and `điện thoại`.
- The letter `đ`/`Đ`: do not assume every ASCII folding step converts them according to your application's expectations.
- Multi-syllable compounds: `máy tính xách tay`, `điện thoại di động`.
- Abbreviations, SKU codes, brand names, and English words mixed into Vietnamese sentences.

The standard tokenizer splits text by Unicode rules and separators; it is **not a dictionary-based Vietnamese lexical segmenter**. For example, space-separated syllables become separate tokens. If the application needs to treat a compound like `máy tính` as a single lexical unit, evaluate a word segmenter at the ingest/search layer or a suitable analysis plugin.

A diacritic-free normalization approach may include:

1. Keeping an original diacritics-preserved field to retain data fidelity and support exact search.
2. Creating a normalized multi-field to support diacritic-free queries if required by business logic.
3. Applying **compatible normalization rules** at both index and search time.
4. Explicitly testing `đ`, `Đ`, decomposed/composed Unicode characters, tone marks, proper names, and words that collide when stripped of diacritics.

For example, `asciifolding` handles many accented characters by converting them to ASCII equivalents, yet you should not assume it covers every Vietnamese rule as desired. Explicit mapping char filters for `đ`/`Đ` may be needed, as shown in the lab.

**Diacritic folding increases recall at the risk of collisions.** Never discard diacritics from the original source data or keep only a folded field if business requirements must distinguish proper names and exact values.

## 4. Common Forms of Token Mismatch

Token mismatch occurs when documents and queries are transformed into incompatible tokens. Below are the main causes to inspect.

### 4.1. Casing Mismatch

Index analyzer:

~~~text
Input: "Bluetooth"
lowercase
Token: "bluetooth"
~~~

Search analyzer without lowercase:

~~~text
Input: "BLUETOOTH"
Token: "BLUETOOTH"
~~~

The term `BLUETOOTH` differs from `bluetooth`, so the query can fail to match. The fix is compatible lowercasing in the search analyzer, or keeping a `keyword` field with a normalizer if exact matching should be case-insensitive.

### 4.2. Diacritics / ASCII Folding Mismatch

Index analyzer with `asciifolding`:

~~~text
Input: "café"
Token: "cafe"
~~~

Search analyzer without folding:

~~~text
Input: "café"
Token: "café"
~~~

A query for `café` may not match the indexed term `cafe`. To support both with and without diacritics, apply compatible normalization at both stages or maintain separate fields with distinct purposes.

### 4.3. Stopword Mismatch

Index analyzer drops `the`, while search analyzer keeps it:

~~~text
Index:  "the quick fox" -> quick, fox
Search: "the quick fox" -> the, quick, fox
~~~

With `match` using default OR, the document can still match via `quick` and `fox`; with `operator: and`, the query may require the token `the` which does not exist in the index. With phrase queries, stopword positions also affect token distance calculations. Thus, you cannot assume all stopword differences behave identically; examine query type, operator, and token positions.

### 4.4. Stemming Mismatch

Index analyzer uses a stemmer:

~~~text
running -> run
foxes   -> fox
~~~

Search analyzer does not use a stemmer:

~~~text
running -> running
foxes   -> foxes
~~~

Querying `running` can fail to match `run` if the search analyzer does not normalize it to the same root. Stemming is not always desirable for proper nouns, SKUs, or domain jargon; use separate fields/multi-fields when both exact and linguistic search are needed.

### 4.5. Tokenizer and Word-Boundary Mismatch

For instance, an analyzer using the `standard` tokenizer splits:

~~~text
wi-fi -> wi, fi
~~~

While another analyzer keeps `wi-fi` as a single token or splits differently on hyphens. Phrase, `match`, and exact term queries can yield different results.

Cases to test explicitly:

- Hyphens: `wi-fi`, `x-100`, `node.js`.
- Emails and URLs.
- Numbers with dots/commas: `1.250,50`, `1,250.50`.
- Identifiers containing `/`, `_`, `-`.
- Chinese, Japanese, Korean, or text without spaces between words.

### 4.6. Synonym Mismatch

If the index analyzer expands synonyms while the search analyzer does not (or vice versa in incompatible ways), synonym queries may not match as expected. A common strategy is storing original tokens in the index and applying `synonym_graph` at search time to support multi-word synonyms, though phrase queries and token graphs must still be tested.

Synonyms are not merely adding a replacement word. Rules can be bidirectional equivalents or unidirectional mappings; misconfiguration can over-expand queries or alter word order/phrases.

### 4.7. N-Gram and Token-Length Mismatch

If the index analyzer generates edge n-grams from 2 to 10 characters while the search analyzer emits a 12-character token, that query token will not exist in the index. This is a gram-generation limit rather than a lowercasing or tokenizer bug.

When using n-grams, check `min_gram`, `max_gram`, input tokens, and query types. See the lesson on n-grams/edge n-grams in the Text Analysis chapter.

## 5. Analyze API: The First Tool for Inspecting Tokens

The **Analyze API** lets you send text into an analyzer and inspect the resulting token list. It is the fastest way to verify what an analyzer is actually doing.

Syntax with a built-in analyzer:

~~~http
POST /_analyze
Content-Type: application/json

{
  "analyzer": "standard",
  "text": "Tai nghe Bluetooth chống ồn"
}
~~~

Or with an analyzer declared inside an index:

~~~http
POST /products/_analyze
Content-Type: application/json

{
  "analyzer": "product_search",
  "text": "TAI NGHE Bluetooth"
}
~~~

The response returns a list of `tokens`, usually containing:

| Property | Meaning |
| --- | --- |
| `token` | The token string |
| `start_offset` | Start character offset in the input string |
| `end_offset` | End character offset |
| `position` | Token position in the token stream |
| `type` | Token type assigned by the tokenizer/filter |

With `explain: true`, the API returns step-by-step details from character filters, tokenizer, and token filters. Exact structure varies by version, yet it is invaluable for pinpointing which stage dropped or altered a token.

### 5.1. Comparing Index and Search Analyzers via the Analyze API

Never inspect just one analyzer. Send the **exact same input** to both analyzers:

~~~http
POST /products/_analyze
Content-Type: application/json

{
  "analyzer": "product_index",
  "text": "Café BLUETOOTH"
}
~~~

~~~http
POST /products/_analyze
Content-Type: application/json

{
  "analyzer": "product_search",
  "text": "Café BLUETOOTH"
}
~~~

Compare:

- Do the tokens have identical text?
- Were any tokens removed by a stop filter?
- Were any tokens transformed by stemming or folding?
- Does the token count differ?
- Do `position` and `position_increment` alter phrase semantics?
- Is the token graph expanded by a synonym filter?

If two analyzers intentionally differ, document **which differences are expected** and which queries remain compatible with those differences.

### 5.2. Using `explain` to Inspect Each Stage

~~~http
POST /products/_analyze
Content-Type: application/json

{
  "analyzer": "product_search",
  "text": "Café BLUETOOTH",
  "explain": true
}
~~~

Detailed output helps spot:

1. Which characters a character filter replaced or removed.
2. Where the tokenizer placed word boundaries.
3. How lowercase/asciifolding/stemmer altered tokens.
4. Which tokens the stop filter removed.
5. How the synonym filter expanded tokens or the token graph.

If not referencing a registered index analyzer, ensure the request accurately mirrors the component chain and filter order being tested. Do not use `explain` as a substitute for inspecting the field's actual mapping.

## 6. Verifying the Actual Analyzer Attached to a Field

An analyzer having the right name does not guarantee the field actually uses it. Inspect the mapping:

~~~http
GET /products/_mapping
~~~

Locate the target field:

~~~json
{
  "properties": {
    "title": {
      "type": "text",
      "analyzer": "product_index",
      "search_analyzer": "product_search"
    }
  }
}
~~~

Also inspect index settings to confirm the analyzers and filters exist:

~~~http
GET /products/_settings?filter_path=*.settings.index.analysis
~~~

Points to verify:

- Whether the field is actually `text` or `keyword`.
- Whether `analyzer`, `search_analyzer`, or `search_quote_analyzer` are declared.
- Whether referenced analyzer names match definitions in `index.analysis`.
- Whether multi-fields have separate analyzers; whether the query accidentally targets `.raw`, `.folded`, or `.autocomplete`.
- Whether an index alias points to a different index version than the one you inspected.
- Whether the document was indexed into the right index, right mapping, and refreshed if testing via Search API.

**Identical field names do not guarantee identical mappings across multiple indexes.** When searching through an alias spanning multiple indexes, mappings/analyzers can differ; verify every target index and consider field capabilities.

## 7. Distinguishing Analyzer Issues from Query DSL Issues

A query returning no results can stem from multiple layers:

| Layer | Question to Verify | Tool |
| --- | --- | --- |
| Source data | Was the document written properly to the right index? | Get API, `_source` |
| Mapping | Does the field have the right type and analyzer? | `_mapping`, `_settings` |
| Index analysis | Which tokens were generated from the document? | `_analyze` with index analyzer |
| Search analysis | Which tokens were generated from the query? | `_analyze` with search analyzer |
| Query semantics | Are `match`, `term`, `phrase`, and `operator` correct? | Query DSL, `_validate/query` |
| Search visibility | Has the document been refreshed so search sees it? | `_refresh`, refresh interval |
| Relevance | Did the document match but rank too low? | `_explain`, Profile API |

### 7.1. Match Query Returns Zero Hits

Diagnostic workflow:

1. Get the document by ID to confirm `_source` contains expected content.
2. Read the field's mapping.
3. Run the Analyze API with the index analyzer on the document text.
4. Run the Analyze API with the search analyzer on the query string.
5. Compare tokens, positions, and filter steps.
6. Test a simple `match` query on that exact field.
7. If it still fails to match, use `_explain` or `_validate/query?explain=true` to inspect conditions.

`_validate/query` example:

~~~http
GET /products/_validate/query?explain=true
Content-Type: application/json

{
  "query": {
    "match": {
      "title": "BLUETOOTH"
    }
  }
}
~~~

The Validate API confirms query validity and returns an explanation of the rewritten query. It **does not replace the Analyze API** when inspecting exact token output.

### 7.2. Match Has Hits, Yet the Document Is Not in Top Results

This may not be an analyzer error. If a document matches but scores low, check:

- How `must`/`should` clauses and boosts are weighted.
- Whether another field is boosted excessively.
- Whether the search analyzer produces extra synonyms or tokens that broaden matches.
- Whether BM25 term statistics and field length affect scoring.
- Whether results are sorted by a field instead of `_score`.
- Whether `post_filter`, filters, or `minimum_should_match` eliminate documents after matching.

Use `_explain` on the specific document and Profile API when execution breakdown is needed. Never alter an analyzer merely because a document ranked low; first determine whether the failure is **no match** or **matched but ranked low**.

## 8. Lab: Configuring Consistent Analyzers and Reproducing Token Mismatch

We create a test index with:

- `title`: consistent lowercase + asciifolding for both index and search.
- `title_mismatch`: index uses asciifolding while search omits it, intentionally demonstrating mismatch.
- `title_synonym`: index retains original tokens, search expands synonyms with `synonym_graph`.
- `title.raw`: keyword multi-field for exact matching.

### Step 1. Create the Index and Custom Analyzers

~~~http
PUT /fulltext-analyzer-lab
Content-Type: application/json

{
  "settings": {
    "analysis": {
      "char_filter": {
        "vietnamese_d_mapping": {
          "type": "mapping",
          "mappings": [
            "đ => d",
            "Đ => D"
          ]
        }
      },
      "filter": {
        "catalog_synonyms": {
          "type": "synonym_graph",
          "synonyms": [
            "tv, television",
            "laptop, notebook"
          ]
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
            "asciifolding"
          ]
        },
        "catalog_search_no_fold": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase"
          ]
        },
        "catalog_search_synonym": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding",
            "catalog_synonyms"
          ]
        },
        "vietnamese_folded": {
          "type": "custom",
          "char_filter": [
            "vietnamese_d_mapping"
          ],
          "tokenizer": "standard",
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
      "title": {
        "type": "text",
        "analyzer": "catalog_index",
        "search_analyzer": "catalog_search",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      },
      "title_mismatch": {
        "type": "text",
        "analyzer": "catalog_index",
        "search_analyzer": "catalog_search_no_fold"
      },
      "title_synonym": {
        "type": "text",
        "analyzer": "catalog_index",
        "search_analyzer": "catalog_search_synonym"
      },
      "title_vi_folded": {
        "type": "text",
        "analyzer": "vietnamese_folded",
        "search_analyzer": "vietnamese_folded"
      },
      "sku": {
        "type": "keyword"
      }
    }
  }
}
~~~

This lab uses `synonym_graph` at search time. In real environments, verify rule syntax, language behavior, and scalability; large synonym sets can impact query analysis latency and reload behavior.

### Step 2. Inspect Index and Search Analyzer Tokens

~~~http
POST /fulltext-analyzer-lab/_analyze
Content-Type: application/json

{
  "analyzer": "catalog_index",
  "text": "Café BLUETOOTH"
}
~~~

~~~http
POST /fulltext-analyzer-lab/_analyze
Content-Type: application/json

{
  "analyzer": "catalog_search",
  "text": "Café BLUETOOTH"
}
~~~

The two analyzers are designed to be compatible, so expected primary tokens are `cafe` and `bluetooth`. If actual output differs, inspect the analyzer configuration and version.

### Step 3. Intentionally Reproduce a Token Mismatch

~~~http
POST /fulltext-analyzer-lab/_analyze
Content-Type: application/json

{
  "analyzer": "catalog_index",
  "text": "Café"
}
~~~

~~~http
POST /fulltext-analyzer-lab/_analyze
Content-Type: application/json

{
  "analyzer": "catalog_search_no_fold",
  "text": "Café"
}
~~~

Illustrative output:

| Analyzer | Expected Token |
| --- | --- |
| `catalog_index` | `cafe` |
| `catalog_search_no_fold` | `café` |

The two tokens are not equal. This causes queries on `title_mismatch` to miss even when the input looks identical on screen. This is an example of **normalization mismatch**, not a missing document.

### Step 4. Index a Document

~~~http
PUT /fulltext-analyzer-lab/_doc/p-1?refresh=wait_for
Content-Type: application/json

{
  "title": "Café Bluetooth tai nghe",
  "title_mismatch": "Café Bluetooth tai nghe",
  "title_synonym": "Smart television and laptop accessories",
  "title_vi_folded": "Đặng bán điện thoại",
  "sku": "AUD-001"
}
~~~

### Step 5. Compare Queries on the Valid Field vs. the Mismatched Field

Valid field:

~~~http
GET /fulltext-analyzer-lab/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "title": "CAFÉ"
    }
  }
}
~~~

Intentionally mismatched field:

~~~http
GET /fulltext-analyzer-lab/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "title_mismatch": "CAFÉ"
    }
  }
}
~~~

On `title`, the search analyzer applies folding just like the index analyzer, so the query matches `cafe`. On `title_mismatch`, the query analyzer only lowercases and emits `café`, while the index stores `cafe`; the query fails to match. Confirm via the Analyze API and actual search responses.

### Step 6. Test Search-Time Synonyms

~~~http
POST /fulltext-analyzer-lab/_analyze
Content-Type: application/json

{
  "analyzer": "catalog_search_synonym",
  "text": "TV laptop"
}
~~~

The analyzer expands tokens per the declared rules. Test a search query:

~~~http
GET /fulltext-analyzer-lab/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "title_synonym": "TV"
    }
  }
}
~~~

Given the sample document containing `television`, querying `TV` matches via search-time synonyms. This illustrates equivalent synonyms; unidirectional synonyms and phrases need separate verification.

### Step 7. Test Vietnamese Normalization

~~~http
POST /fulltext-analyzer-lab/_analyze
Content-Type: application/json

{
  "analyzer": "vietnamese_folded",
  "text": "Đặng bán điện thoại"
}
~~~

The analyzer applies the char filter converting `đ`/`Đ`, followed by lowercase and asciifolding. Expected tokens resemble `dang`, `ban`, `dien`, `thoai`; inspect the actual tokens rather than relying solely on this description. In real systems, preserve an original field and evaluate collisions before routing all queries through a folded field.

## 9. Phrase Queries and Token Positions

`match_phrase` checks not only token presence but also **token positions and order**. Consequently, two analyzers emitting the same token set with different positions can yield different phrase query results.

Example:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "match_phrase": {
      "description": "tai nghe bluetooth"
    }
  }
}
~~~

If the index analyzer removes stopwords, it may preserve positional gaps depending on the filter's position increment behavior. The search analyzer must handle stopwords and positions compatibly. When debugging phrase queries, inspect `position` and `position_increment` in Analyze API `explain` output, not merely token strings.

`search_quote_analyzer` can apply a separate analyzer to phrase queries—for instance, keeping certain stopwords to preserve exact phrasing. Yet if misconfigured incompatibly with the index analyzer, phrase queries may stop matching. Always maintain test cases for `match`, `match_phrase`, and phrases containing stopwords.

## 10. Synonym Graphs and Synonyms

With multi-word synonyms such as:

~~~text
tv, television
wireless headset, bluetooth headset
~~~

do not simply join tokens with a naive synonym filter that ignores order and positions. **`synonym_graph`** is designed to represent synonym alternatives as a token graph, particularly helpful for search-time synonyms and phrase queries.

Key points to keep in mind:

- Place lowercasing/normalization before the synonym filter so rules and queries share the same form.
- Equivalent rules (`a, b`) differ from explicit one-way mappings (`a => b`).
- Multi-word synonyms can emit alternate token paths; inspect `explain: true` and phrase behavior.
- Avoid over-broad synonym expansion, as it raises recall while degrading precision.
- Updating synonyms may require reloading search analyzers or updating index/config per version and filter type.

If synonyms are applied at **index time**, modifying rules does not automatically rewrite existing tokens in the inverted index; applying new rules typically requires reindexing. Using search-time synonyms is usually more flexible, though latency and cluster-wide consistency must be managed.

## 11. Multi-Field: One Source Value, Multiple Ways to Search

A single field does not have to serve every use case with one analyzer. Multi-fields allow indexing the same value in multiple ways:

~~~json
{
  "title": {
    "type": "text",
    "analyzer": "product_text",
    "fields": {
      "raw": {
        "type": "keyword"
      },
      "folded": {
        "type": "text",
        "analyzer": "product_folded"
      },
      "autocomplete": {
        "type": "text",
        "analyzer": "product_edge_index",
        "search_analyzer": "product_search"
      }
    }
  }
}
~~~

| Field | Goal | Typical Queries |
| --- | --- | --- |
| `title` | Full-text relevance | `match`, `match_phrase` |
| `title.raw` | Exact match, sorting, aggregations | `term`, `terms`, sort |
| `title.folded` | Search insensitive to certain diacritics/variants | `match` |
| `title.autocomplete` | Prefix/autocomplete | `match` or queries designed for edge n-grams |

These build separate inverted indexes for the same source data, thus **increasing storage footprint and indexing cost**. Only add multi-fields when justified by actual needs and benchmarks.

## 12. Changing Analyzers After Data Already Exists

An analyzer is part of the search schema. Changing an index analyzer does not retroactively modify existing tokens in the inverted index. Updating settings does not automatically re-analyze older documents.

~~~mermaid
flowchart LR
    A["Index v1 + old analyzer"] --> B["Create index v2 + new analyzer"]
    B --> C["Analyze API and query tests"]
    C --> D["Reindex data"]
    D --> E["Sync concurrent changes"]
    E --> F["Reconcile relevance and data"]
    F --> G["Switch read/write aliases"]
~~~

Notes:

- **Index analyzers** applied to existing data cannot simply be swapped in settings hoping old tokens regenerate; reindexing is needed to build a fresh inverted index.
- Some search-time properties can be updated independently depending on API/version, but verify updateability and test queries before deploying.
- Reindex does not copy all mappings, settings, and aliases automatically; create the target index with the new analyzer beforehand.
- During reindexing, concurrent create/update/delete operations must be synchronized via write-pause windows, CDC/outbox, or controlled dual-writes.
- Switch aliases only after verifying document counts, IDs, deltas, query outputs, and latency.

## 13. Workflow for Detecting Token Mismatches in Production

When users report "this string is in the document, yet search cannot find it", follow this sequence:

**Step 1 — Verify the document and index.**

~~~http
GET /products/_doc/p-1001
~~~

Check `_index`, `_id`, `_source`, routing, and document state. If Get cannot find it, investigate ID/index/routing before blaming the analyzer.

**Step 2 — Inspect mapping and settings.**

~~~http
GET /products/_mapping
GET /products/_settings?filter_path=*.settings.index.analysis
~~~

Confirm the exact field, multi-field, analyzer, and search analyzer. If an alias points to multiple indexes, check mappings across all of them.

**Step 3 — Run the Analyze API on the document content.**

~~~http
POST /products/_analyze
Content-Type: application/json

{
  "analyzer": "product_index",
  "text": "Original content inside the document"
}
~~~

**Step 4 — Run the Analyze API on the query.**

~~~http
POST /products/_analyze
Content-Type: application/json

{
  "analyzer": "product_search",
  "text": "User-entered query text"
}
~~~

**Step 5 — Compare tokens.**

Build a comparison table:

| Index Token | Query Token | Observation |
| --- | --- | --- |
| `bluetooth` | `bluetooth` | Matches |
| `cafe` | `café` | Folding mismatch |
| `run` | `running` | Stemming mismatch |
| Absent `the` | Present `the` | Stopword mismatch; check operator/phrase |

**Step 6 — Check the query type.**

If using `term` on a `text` field, try `match` to verify full-text semantics. If using `match_phrase`, inspect token positions and stopword behavior. If using `prefix` or `wildcard`, check field type and indexed terms.

**Step 7 — Check visibility and relevance.**

If the document was just written, the Search API may need a refresh. If the query returns hits yet the document is not near the top, use `_explain` and check sorting/boosts/filters instead of continuing to tweak the analyzer.

## 14. Common Mistakes

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| `match` fails on accented strings | Index and search folding differ | Compare `_analyze` on both sides |
| Uppercase fails to match | Missing lowercase on one analyzer | Normalize consistently |
| Plurals/word variants fail to match | Stemming only on one side or wrong language | Inspect stemmer and field type |
| Phrase query fails to match | Token positions/stopwords differ | Inspect positions and `search_quote_analyzer` |
| `term` fails to find words in a text field | Query is not analyzed | Use `match` or an appropriate keyword field |
| Synonyms have no effect | Filter not attached to search analyzer or malformed rules | Run `_analyze` with synonym analyzer and verify mapping |
| Query finds hits but top results are poor | Relevance/boost/sort issue, not token error | Use `_explain`, evaluate ranking |
| Newly written document not found | Search index not yet refreshed | Check refresh and near-real-time semantics |
| Diacritic-free Vietnamese still misses | Incomplete handling of `đ`, tone marks, or segmentation | Test Unicode handling and dedicated normalization |
| Mapping looks right yet alias returns mixed results | Alias targets multiple indexes with inconsistent analyzers/mappings | Inspect every index and standardize schemas |

## 15. Self-Check Practice Exercises

1. Create two analyzers: index uses `lowercase` + `asciifolding`, search uses only `lowercase`. Feed `Café BLUETOOTH` to both and record the differing tokens.
2. Query the same `text` field with an uppercase string using `match` and `term`. Explain why the outcomes differ.
3. Configure a stop filter only on the index analyzer, then test `match` with OR, AND, and `match_phrase`. What changes?
4. Build an analyzer with a stemmer at index time but none at search time. Test `running`/`run` and explain the token mismatch.
5. Configure `synonym_graph` for `tv, television`, index a document containing `television`, and query `TV`. Inspect the token graph via the Analyze API.
6. Use `explain: true` to pinpoint which filter drops a token or alters its position.
7. Test Vietnamese with `Đặng`, `đặng`, `dang`, `điện thoại`, `dien thoai`. Write test cases for `đ` and tone marks.
8. Create a `text` field `title` with a `keyword` multi-field `title.raw`. Compare `match` and `term` for their respective purposes.
9. An alias points to two indexes with different search analyzers. Explain why the same query can yield inconsistent results and propose how to standardize the schema.
10. Write a debugging checklist for when a user reports a document appears in `_source` but cannot be found via `match_phrase`.

## 16. Summary

The **index analyzer** determines which tokens are written to the inverted index; the **search analyzer** determines which tokens are generated from the query; the **search quote analyzer** can apply separate rules to phrase queries. Analyzers do not need to be identical, but differences must be intentional and verified so query tokens remain compatible with indexed document tokens.

When troubleshooting search failures, check in order: **document → mapping → index tokens → query tokens → query semantics → refresh → relevance**. The Analyze API, especially with `explain: true`, is the central tool for finding where tokens diverge. For Vietnamese, test diacritics, `đ`, Unicode, and word segmentation; for synonyms, stopwords, stemming, and n-grams, check both token positions and query semantics.

Choosing the right analyzer makes full-text results stable, explainable, and aligned with product requirements. It also provides the foundation for relevance scoring, multilingual search, autocomplete, and Elasticsearch integration in Java/Spring Data Elasticsearch.

### References

- [Elasticsearch – Index and search analysis](https://www.elastic.co/docs/manage-data/data-store/text-analysis/index-search-analysis)
- [Elasticsearch – Analyzer](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/analyzer)
- [Elasticsearch – Search analyzer](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-analyzer)
- [Elasticsearch – Search quote analyzer](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-quote-analyzer)
- [Elasticsearch – Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze)
- [Elasticsearch – Synonym graph token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-synonym-graph-tokenfilter)
- [Elasticsearch – Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query)
- [Elasticsearch – Term query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-term-query)
