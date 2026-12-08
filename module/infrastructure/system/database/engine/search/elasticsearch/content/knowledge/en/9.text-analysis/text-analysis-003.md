# Using _analyze to Inspect Tokens, Positions, and Offsets in Elasticsearch

## 1. The Problem: Why Does the Same Text Produce Different Search Results?

In the **Text Analysis** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, we learn how to directly inspect the output Elasticsearch generates when processing a text string. The module covers document indexing, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard management, query optimization, security, backups, and Java or Spring Data Elasticsearch integration. Among these, **text analysis** is a crucial link because analysis output determines which terms enter the inverted index and how full-text queries are interpreted.

For example, a user types `Blue Running Shoes`, while the product data contains `blue running shoes!`. A `match` query can find the product because the analyzer converts both strings into compatible tokens. However, for a SKU code requiring exact matching, full-text style analysis may be the wrong choice.

To see which tokens the system actually produces, use the **Analyze API**:

```http
POST /_analyze
{
  "analyzer": "standard",
  "text": "Blue Running Shoes!"
}
```

This API returns the tokens produced after analyzing the string **without creating a document or writing content to an index**. It is an observation and testing tool for analyzers before choosing mappings, evaluating queries, or diagnosing search mismatches.

After this lesson, you will be able to:

1. Run `/_analyze` and `/{index}/_analyze` with a built-in analyzer, field mapping, or custom component chain.
2. Read `token`, `position`, `start_offset`, `end_offset`, and `type` from the response.
3. Distinguish token order from position, and character offsets from UTF-8 byte counts.
4. Observe the effects of lowercasing, stop words, character filters, synonyms, and value arrays.
5. Use `explain: true` to trace processing steps and connect results to `match`, `match_phrase`, highlighting, and index-time/search-time analysis.

## 2. Anatomy of an Analyzer

An analyzer for a `text` field typically consists of three groups of components executed in order:

```mermaid
flowchart LR
    A["Original text"] --> B["Character filter<br/>0 or more"]
    B --> C["Tokenizer<br/>exactly one"]
    C --> D["Token filter<br/>0 or more"]
    D --> E["Token stream<br/>term, position, offset, type"]
```

| Component | Responsibility | Examples | Impact to Observe |
|---|---|---|---|
| **Character filter** | Processes the character string **before tokenization**. | `html_strip`, `mapping`. | Can delete/replace characters; offsets must map back to the original text. |
| **Tokenizer** | Splits text into tokens and records initial positions and offsets. | `standard`, `whitespace`, `keyword`. | Determines word boundaries and token order. |
| **Token filter** | Transforms, removes, or adds tokens after splitting. | `lowercase`, `stop`, `asciifolding`, `synonym_graph`. | Can alter terms, create position gaps, or emit tokens at the same position. |

Analyzers are used at two times:

- **Index time:** analyzes `text` field values when documents are indexed; the resulting terms populate the inverted index.
- **Search time:** analyzes strings in full-text queries such as `match` and `match_phrase` before matching against the index.

Normally both sides should use compatible analysis rules. An incompatible analyzer on either side can cause users to miss documents or get unexpected results even when `_source` contains the exact text searched.

## 3. Analyze API: Common Ways to Call It

Elasticsearch supports `POST` (and `GET`) for the Analyze API. We consistently use **POST** because requests carry a JSON body. In **Kibana Dev Tools Console**:

```http
# Use a built-in analyzer without needing an index yet.
POST /_analyze
{
  "analyzer": "standard",
  "text": "Hello, WORLD!"
}
```

When you need to inspect the analyzer actually attached to a field, use the index-specific endpoint:

```http
POST /lab-text-analysis-003/_analyze
{
  "field": "title",
  "text": "Hello, WORLD!"
}
```

The second request **only works after the index exists** with the appropriate field; index creation is in section 8. If you only want to test a processing chain not yet saved to an index, you can pass the components directly:

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "Hello, WORLD!"
}
```

Key parameters:

| Parameter | Meaning | Notes |
|---|---|---|
| `text` | String or array of strings to analyze. | `text` is input data for the analyzer, not Query DSL. |
| `analyzer` | Name of a built-in analyzer or one declared in the index. | For saved custom analyzers, the index-scoped endpoint is usually needed. |
| `field` | Uses the analyzer from a field's mapping. | Must specify an index; an explicit `analyzer` takes precedence over `field`. |
| `tokenizer` | Tokenizer when testing an inline processing chain. | Can be combined with `char_filter` and `filter`. |
| `char_filter` | Character processing steps running before the tokenizer. | Can change the length of the intermediate string. |
| `filter` | Token filters running in the specified order. | Filter order can change the final tokens. |
| `explain` | Returns detailed information about analysis steps. | Response can be large and includes version-dependent attributes. |
| `attributes` | Limits additional token attributes returned when `explain` is enabled. | Does not alter the actual tokens produced. |

If neither an index nor an analyzer is specified, the API uses the default analyzer applicable to that context, typically `standard`. To make lab comparisons unambiguous, **explicitly specify the analyzer** when comparing outputs.

## 4. Reading `token`, `position`, and `offset` Accurately

Run the following request:

```http
POST /_analyze
{
  "analyzer": "standard",
  "text": "Hello, WORLD!"
}
```

For this short ASCII string, the result looks like:

```json
{
  "tokens": [
    {
      "token": "hello",
      "start_offset": 0,
      "end_offset": 5,
      "type": "<ALPHANUM>",
      "position": 0
    },
    {
      "token": "world",
      "start_offset": 7,
      "end_offset": 12,
      "type": "<ALPHANUM>",
      "position": 1
    }
  ]
}
```

Explanation:

| Property | Example Value | How to Interpret |
|---|---|---|
| `token` | `hello` | Term value after analysis; does not necessarily match raw input casing/characters. |
| `position` | `0` | Logical position of the token in the token stream; typically starts at 0. |
| `start_offset` | `0` | Start index of the token relative to the source text. |
| `end_offset` | `5` | **Exclusive end** index of the token relative to the source text. |
| `type` | `<ALPHANUM>` | Token type label assigned by the tokenizer; varies by tokenizer. |

The string `Hello, WORLD!` has character positions:

```text
Chars:       H e l l o ,   W O R L D !
Offset:      0 1 2 3 4 5 6 7 8 9 101112
             |---------|   |---------|
Token:       hello         world
Range:       [0,5)         [7,12)
```

Here the comma at offset 5, space at 6, and exclamation mark at 12 do not become tokens. The two remaining tokens have **positions 0 and 1**. The token `world` keeps offset `[7,12)` from the original string even though it was lowercased.

### 4.1. Offsets Are Character Ranges, Not Token List Indexes

- `position` is used to determine logical order/distance between terms, which is crucial for phrase and proximity queries.
- `start_offset` and `end_offset` tie a token back to a **span of source text**, useful for highlighting and diagnosing character normalization.
- `end_offset` has exclusive semantics: `[start_offset, end_offset)`.
- Do not mistake `start_offset` for the token's index in the JSON result array.

**Unicode note:** Elasticsearch/Lucene reports offsets by character position in the text representation, **not UTF-8 byte count**. When characters fall outside the Basic Multilingual Plane or use Unicode combining marks, do not calculate offsets using byte count or visual grapheme count. In Java, libraries may count length in UTF-16 code units; verify actual string slicing behavior if you use offsets to highlight outside Elasticsearch. The ASCII example above was chosen so there is no representation difference.

### 4.2. Tokens and Displayed Words Are Not Always Identical

The `lowercase` token filter turns `WORLD` into `world`. Stemming can shorten `running` to a shorter stem; synonyms can add extra tokens; stop-word filters can remove tokens. Do not read the `token` field as "a literal copy of a word from `_source`".

## 5. Comparing Tokenizers on the Same Input

Run these sequentially:

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "Hello, WORLD!"
}

POST /_analyze
{
  "tokenizer": "whitespace",
  "filter": ["lowercase"],
  "text": "Hello, WORLD!"
}

POST /_analyze
{
  "tokenizer": "keyword",
  "filter": ["lowercase"],
  "text": "Hello, WORLD!"
}
```

Expected observations:

| Tokenizer | Tokens After `lowercase` | Key Takeaway |
|---|---|---|
| `standard` | `hello`, `world` | Segments words and usually strips boundary punctuation. |
| `whitespace` | `hello,`, `world!` | Splits at whitespace, **keeping punctuation** inside tokens. |
| `keyword` | `hello, world!` | The entire string is **one token**. |

The `keyword` tokenizer here is only a **component of an inline test analyzer**; it differs from the `keyword` field mapping type in Elasticsearch. A `keyword` field typically does not pass through a full-text analyzer and can instead use a **normalizer** to normalize a single term for exact matching.

From these three requests, you can see that **token count, token values, offsets, and positions depend on the tokenizer**. Therefore, choosing a tokenizer should be based on field semantics: product descriptions, SKUs, paths, emails, URLs, or Vietnamese sentences may each have different requirements.

## 6. `position` Is Not Simply the Array Index in `tokens`

With `standard` on an ordinary sentence, positions may increment `0, 1, 2...`. However, token filters can **remove tokens**, **add tokens at the same position**, or build structures representing multiple paths. Positions can then skip or repeat.

### 6.1. Stop Words Create Position Gaps

Try removing `and`:

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": [
    "lowercase",
    {
      "type": "stop",
      "stopwords": ["and"]
    }
  ],
  "text": "Quick and clever fox"
}
```

The results can be observed in the table:

| Token After Filter | `position` | `start_offset` | `end_offset` |
|---|---:|---:|---:|
| `quick` | 0 | 0 | 5 |
| `clever` | 2 | 10 | 16 |
| `fox` | 3 | 17 | 20 |

The word `and` was removed, yet its slot in the position sequence **was preserved as a gap**. Thus `clever` has position **2** instead of 1. This is why you cannot determine `position` from the element index in `tokens[]`.

In phrase/proximity queries, position distance matters more than seeing "two tokens sitting next to each other in the JSON response". Depending on index- and search-time analyzers, stop-word removal can directly impact phrase matching.

### 6.2. Co-located Tokens and `positionLength`

Some token filters, such as `asciifolding` with `preserve_original: true`, can emit **two token forms** (the original form and the folded form) at the **same position**. With multi-word synonyms, tokens can also form a **token graph**, and extended attributes such as `positionLength` describe a token spanning multiple positions.

Example solely to observe two spellings:

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": [
    "lowercase",
    {
      "type": "asciifolding",
      "preserve_original": true
    }
  ],
  "text": "Café"
}
```

Observe `café` and `cafe` sharing the same position if your current version/filter emits both forms. **Do not treat two tokens at the same position as two adjacent words**; they represent alternative forms at the same slot in the token stream.

To inspect graphs/synonyms in more detail, you can test `synonym_graph` in a lab environment:

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": [
    "lowercase",
    {
      "type": "synonym_graph",
      "synonyms": ["ny, new york"]
    }
  ],
  "text": "NY"
}
```

The resulting tokens and positions can form multiple paths corresponding to `ny` and `new york`. To read this accurately, enable `explain` and inspect the attributes returned by your Elasticsearch version. Production synonym deployment must weigh **index-time vs. search-time** and how token graphs are handled; this lesson uses the example to observe positions, not as a complete synonym design.

## 7. Character Filters: Why Offsets Do Not Match Positions in the Transformed String

Character filters run **before the tokenizer** and can change the length of the text. For example, `html_strip` removes HTML tags:

```http
POST /_analyze
{
  "char_filter": ["html_strip"],
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "<b>Blue</b> shoes",
  "explain": true
}
```

Overview:

```text
Original input:         <b>Blue</b> shoes
After character filter: Blue shoes
Expected tokens:        blue, shoes
Token offsets:          must map back to original input
```

Elasticsearch/Lucene uses *offset correction* to tie tokens back to positions in the text **before character filters altered it**. That is why you should not slice an HTML-stripped string using offsets and expect the indices to align.

Another example is a `mapping` character filter replacing a symbol with a longer string:

```http
POST /_analyze
{
  "char_filter": [
    {
      "type": "mapping",
      "mappings": ["& => and"]
    }
  ],
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "Tom & Jerry",
  "explain": true
}
```

After transformation, the tokenizer sees `Tom and Jerry`, whereas the original text only had the single character `&`. Inspect `detail.charfilters` and token offsets to see the difference. **Character filters can adjust offsets; token filters must not arbitrarily alter token offsets.** String expansion/contraction is one reason to test analyzers before building highlighting against the original string.

## 8. Creating a Custom Analyzer and Inspecting by Field Mapping

To reuse the same configuration in a real application, declare the analyzer in **index settings** and attach it to a field in the **mapping**. For example, create a lab index `lab-text-analysis-003`. The following commands use **Kibana Dev Tools Console**, assuming a healthy cluster and an account permitted to create indexes, write documents, and read mappings.

```http
PUT /lab-text-analysis-003
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "catalog_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "catalog_text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      }
    }
  }
}
```

This is a single-primary, zero-replica lab setup to keep a single-data-node cluster simple; **it is not a fault-tolerant production configuration**. If the index already exists, Elasticsearch will not overwrite it; pick a different lab name instead of deleting an unverified resource.

Analyze using `title`'s mapping:

```http
POST /lab-text-analysis-003/_analyze
{
  "field": "title",
  "text": "Café Running Shoes"
}
```

Under this configuration, normalized tokens are expected to be `cafe`, `running`, and `shoes`; `asciifolding` removes diacritics on supported Latin characters. Read actual positions and offsets from the live response. For example, `Café` becomes `cafe`, **yet its offsets still point to the `Café` span in the input**.

Check the declared analyzer directly by name:

```http
POST /lab-text-analysis-003/_analyze
{
  "analyzer": "catalog_text",
  "text": "Café Running Shoes"
}
```

And inspect mappings/settings to see what configuration the field uses:

```http
GET /lab-text-analysis-003/_mapping
GET /lab-text-analysis-003/_settings
```

### 8.1. Comparing Against a `keyword` Field

`title.raw` and `sku` in the example are `keyword` fields, typically used for exact filtering, sorting, or aggregations. Do not use `_analyze` results with `standard` to infer that a `term` query on `keyword` will tokenize words automatically. **A `term` query does not analyze strings the way a `match` query does.**

For `keyword` fields, you can use a **normalizer** when consistent normalization is needed while preserving a single term; this differs from a full-text analyzer that can emit multiple tokens. Before choosing a field type, confirm whether the business requirement is searching individual words in a title or matching exact codes/labels.

### 8.2. Reading Content After Indexing

```http
PUT /lab-text-analysis-003/_doc/p001?refresh=wait_for
{
  "sku": "SHOE-001",
  "title": "Café Running Shoes"
}

GET /lab-text-analysis-003/_search
{
  "query": {
    "match": {
      "title": "cafe shoes"
    }
  }
}
```

With the sample analyzer, document `p001` can typically match both `cafe` and `shoes`. That does not mean `_source.title` was rewritten to `cafe running shoes`: `_source` still preserves the source data as configured. Analysis determines **searchable terms**, not a rewrite of the original text.

## 9. `explain: true`: Looking at Each Processing Step

The default Analyze API response only needs the `tokens` field. When `explain` is enabled, Elasticsearch returns `detail` information about the analyzer and intermediate steps:

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": [
    "lowercase",
    {
      "type": "stop",
      "stopwords": ["and"]
    }
  ],
  "text": "Quick and clever fox",
  "explain": true
}
```

Depending on the analyzer type and version, you may see:

| Response Section | Question It Helps Answer |
|---|---|
| `detail.custom_analyzer` | Is this a custom analyzer composed of separate components? |
| `detail.charfilters` | Was the input string modified before the tokenizer? |
| `detail.tokenizer.tokens` | Which initial tokens, offsets, and positions did the tokenizer emit? |
| `detail.tokenfilters` | After each filter, which tokens were altered, dropped, or added? |
| `detail.analyzer.tokens` | Final analyzer output described in a detailed structure. |
| Additional token attributes | Are attributes such as `keyword`, `positionLength`, or others present? |

**Do not assume the response always includes all of these keys:** the `detail` format differs between built-in and custom analyzers, and the Lucene extra info is documented as subject to change. For diagnostics, inspect the actual response from your cluster.

You can limit the extra attributes list with:

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": ["lowercase"],
  "text": "Hello, WORLD!",
  "explain": true,
  "attributes": ["keyword"]
}
```

`attributes` **does not instruct the analyzer to alter tokens**; it only filters which extra attributes are displayed in explain mode.

### 9.1. A Systematic Step-by-Step Comparison Method

For `"Quick and clever fox"`:

1. Run only `tokenizer: standard` to see initial word boundaries and offsets.
2. Add `lowercase` and compare token text with offsets and positions.
3. Add `stop` removing `and` and observe that the token disappears while `clever`'s `position` still skips forward.
4. Enable `explain` to inspect each filter.
5. Replace `text` with real application sentences and note any unusual tokens.

This workflow is far more concrete than saying "the analyzer doesn't seem to match", because it pinpoints **which step introduced the discrepancy**.

## 10. `position` and Phrase/Proximity Queries

Term positions are used in queries that care about order or distance, such as `match_phrase` and span/proximity queries.

Example with a document:

```http
PUT /lab-text-analysis-003/_doc/p002?refresh=wait_for
{
  "sku": "SHOE-002",
  "title": "Red Running Shoes"
}
```

Analyzing `Red Running Shoes` with `catalog_text` produces `red`, `running`, and `shoes` at consecutive positions `0, 1, 2`.

```http
# Two tokens next to each other in title.
GET /lab-text-analysis-003/_search
{
  "query": {
    "match_phrase": {
      "title": "running shoes"
    }
  }
}

# red and shoes separated by running.
GET /lab-text-analysis-003/_search
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "red shoes",
        "slop": 0
      }
    }
  }
}
```

For `p002`, `running shoes` can match as a phrase; `red shoes` with `slop: 0` **does not match as an adjacent phrase** because `running` sits between them. Increasing `slop` appropriately allows that gap. This is why **two queries with the same terms but different spacing/positions can yield different results**.

To verify in practice, compare `match` and `match_phrase` on the same input. `match` focuses on term presence via boolean/scoring logic; `match_phrase` additionally requires order and positional proximity.

### 10.1. String Arrays and `position_increment_gap`

Elasticsearch supports `text` fields containing multiple strings, for example:

```json
{
  "title": ["red running", "shoes sale"]
}
```

By default, Elasticsearch inserts an **artificial position gap** between string elements of an analyzed field. The mapping parameter `position_increment_gap` typically defaults to **100** to prevent most phrase queries from accidentally spanning across separate array elements.

Try:

```http
POST /lab-text-analysis-003/_analyze
{
  "field": "title",
  "text": [
    "red running",
    "shoes sale"
  ]
}
```

Observe `position` between `running` and `shoes`: they are no longer adjacent tokens from the same string. Do not assume two elements in `text[]` automatically concatenate into one continuous sentence. When using a phrase query with a very large `slop`, crossing the artificial gap **can still happen**; to change this behavior, understand and configure `position_increment_gap` appropriately.

## 11. How Do Offsets Relate to Highlighting?

Highlighting needs to locate the source text span corresponding to a matched term. `start_offset`/`end_offset` from `_analyze` show why a normalized token can still map back to a span with uppercase letters, Vietnamese diacritics, or HTML characters in the original content.

However, **`_analyze` does not prove the index stored offsets in postings or term vectors**. Storing positions/offsets at index time is a separate mapping concern:

- `index_options: positions` supports term position data for phrase/proximity queries in many indexing modes.
- `index_options: offsets` can additionally store start/end offsets in postings to support certain highlighting modes.
- `term_vector: with_positions_offsets` can store per-document term vectors to serve certain highlighters, at the trade-off of disk space.

You do not need to enable all of those settings just to run the Analyze API. To debug **tokenization**, use `_analyze`; to inspect terms actually tied to **a stored document**, check the **Term Vectors API**; to debug **why a document scored or matched**, use `_explain` or query profiling in the appropriate context.

Each API answers a different question:

| API | Question Answered |
|---|---|
| `POST /_analyze` | *Into which tokens, positions, and offsets will the analyzer split this string?* |
| `POST /index/_analyze` with `field` | *How does the analyzer mapped to this field in this index process the string?* |
| `GET /index/_termvectors/id` | *How can the terms and positions/offsets of a stored document be retrieved?* |
| `GET /index/_explain/id` | *Does a specific query match this document and why was it scored that way?* |
| `GET /index/_search` + `highlight` | *Which text snippets are highlighted in an actual search query?* |

## 12. Vietnamese Text: Read Tokens Before Concluding "Semantic Accuracy"

An example for Vietnamese data:

```http
POST /_analyze
{
  "analyzer": "standard",
  "text": "Điện thoại thông minh ở Hà Nội"
}
```

This is a useful test to see `standard` split on Unicode boundaries and normalize case. However, **do not assume every generated token is a meaningful Vietnamese word or phrase**. For example, `điện thoại` is a multi-syllable concept; a general analyzer may split it at whitespace/component boundaries without recognizing it as a unified linguistic unit.

Take note of:

- How many tokens does the analyzer produce, and does it preserve diacritics and case?
- At which positions do tokens of a compound word appear?
- Do offsets point accurately to the original text spans, especially with Unicode diacritics?
- Is the user's query analyzed in a way that is **compatible** with the indexed text?
- Does using `asciifolding` reduce the ability to distinguish words or place names with different meanings?

Example testing token-level diacritic stripping:

```http
POST /_analyze
{
  "tokenizer": "standard",
  "filter": [
    "lowercase",
    "asciifolding"
  ],
  "text": "Hà Nội, Café"
}
```

Compare the tokens with a request without `asciifolding`. Do not treat this configuration as a complete **Vietnamese word segmenter**: Vietnamese word segmentation, synonyms, proper-noun handling, and relevance require dedicated solutions/analysis and testing on real data. Certain characters, combining marks, or Unicode normalization forms can produce unexpected outputs; evaluate accuracy against a real lexical test suite.

## 13. Calling the Analyze API with curl and Integrating into Dev Workflows

**Kibana Dev Tools** is convenient for manual experiments; **curl** is suited for reproducing requests from a terminal or CI pipeline. Below is an example for Bash/Zsh using an HTTPS Elasticsearch endpoint and an authorized API key:

```bash
ES_URL='https://localhost:9200'
ES_CA='./http_ca.crt'

# ES_API_KEY must be supplied from your environment's secret store before running.
curl --cacert "$ES_CA" \
  --request POST "$ES_URL/_analyze" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header 'Content-Type: application/json' \
  --data-binary '{
    "analyzer": "standard",
    "text": "Hello, WORLD!"
  }'
```

For Elasticsearch clusters not using API keys, use the authentication method supported by the cluster. In Bash, `curl --user elastic` typically prompts interactively for the Basic authentication password if no password is passed on the command line. Use `--cacert` to verify the CA in self-managed TLS environments; do not default to `--insecure`.

To check the field analyzer after creating an index:

```bash
curl --cacert "$ES_CA" \
  --request POST "$ES_URL/lab-text-analysis-003/_analyze" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header 'Content-Type: application/json' \
  --data-binary '{
    "field": "title",
    "text": "Café Running Shoes"
  }'
```

In a Java/Spring Data Elasticsearch application, treat the analyzer as part of the **mapping contract**. `_analyze` tests can serve as checks during design or after index deployment: if the same test string suddenly produces different tokens, inspect mappings, settings, Elasticsearch/plugin versions, and the analysis pipeline before changing Query DSL. **Do not call `_analyze` for every document in a production write path just to generate tokens**: indexing a `text` field already applies the mapped analyzer automatically.

## 14. Common Mistakes and How to Diagnose Them

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `_analyze` returns 404 when calling `/index/_analyze` | Index does not exist or name is wrong. | Check `GET /_cat/indices?v` and the actual index name. |
| Analyzer is declared, but API says not found | Calling global `/_analyze` instead of `/{index}/_analyze`, or analyzer name is misspelled. | Call the index-scoped endpoint and inspect `_settings`. |
| Analysis with `standard` differs from live query results | Field uses a custom analyzer or a different `search_analyzer`. | Inspect mapping/settings and test the right analyzer for index/search time. |
| String with punctuation yields unexpected token count | Using `whitespace` instead of `standard`, or a character filter is present. | Compare the two tokenizers and enable `explain`. |
| Positions jump unexpectedly | Stop filter dropped tokens, or multi-value field gap. | Inspect each filter stage and `position_increment_gap`. |
| Two tokens share the same position | Synonym or filter emits alternative forms. | Enable `explain`, inspect token graph/attributes. |
| Offsets do not match file byte indexes | Offsets are not UTF-8 byte offsets, or Unicode/character filters are present. | Compare against source string and inspect character filters. |
| Phrase query fails even though all words exist | Order, position distance, analyzer, or `slop` mismatch. | Compare `match`, `match_phrase`, and positions from `_analyze`. |
| `term` query on `text` field misses original text | `term` does not run text analysis like `match`. | Use `match` for full text, `keyword` for exact match. |
| Very long request generates too many tokens | Analyzer generates bulk tokens via n-grams/synonyms or huge input. | Shrink test data, check `index.analyze.max_token_count`; avoid testing unbounded payloads. |
| HTTP 401/403 | Invalid credentials or missing API privileges. | Use appropriate credentials and check auth configuration. |

**Resource note:** The Analyze API enforces a limit on generated tokens to avoid excessive memory usage; on endpoints without an index context, current documentation typically specifies a limit of **10,000 tokens**. Do not test `_analyze` with a massive document or a tokenizer that explodes combinations indiscriminately. Break test data into small, targeted cases.

### 14.1. A Repeatable Debugging Workflow

1. Save the exact **source string** and **query string** that failed, not just a screenshot of search results.
2. Fetch `GET /index/_mapping` and `GET /index/_settings`; verify whether the field is `text`, `keyword`, or a multi-field.
3. Run `POST /index/_analyze` with `field` on the source string; if a separate `search_analyzer` exists, also test it on the query string.
4. Compare tokens, positions, and offsets; add `explain: true` to trace which filter caused the difference.
5. Run minimal `match` or `match_phrase` queries against the exact field, then add conditions incrementally.
6. Only after confirming analysis is right should you evaluate scoring, boosting, synonym policies, n-grams, or mapping changes. Changing an index analyzer on a field that already has indexed documents usually requires **a new index and reindexing**.

## 15. Exercises for Observing Tokens, Positions, and Offsets

**Exercise 1 — Reading offsets yourself.** Run `standard` on `text: "Hello, WORLD!"`. Why does `world` have `start_offset: 7` even though `position: 1`?

*Answer:* `position` is the logical token order; offset 7 points to the span of `WORLD` in the original string after the comma and space.

**Exercise 2 — Counting positions with gaps.** Run `standard → lowercase → stop(and)` on `Quick and clever fox`. What is the position of `clever` and why?

*Answer:* `position: 2`. The token `and` at position 1 was removed, but its position slot was preserved.

**Exercise 3 — Comparing three tokenizers.** Run `standard`, `whitespace`, and `keyword` on `Hello, WORLD!`. Where does the punctuation end up?

*Answer:* `standard` usually removes boundary punctuation; `whitespace` keeps punctuation inside tokens; `keyword` keeps the entire string as a single token.

**Exercise 4 — Observing character filters.** Run `html_strip` on `<b>Blue</b> shoes` with `explain` enabled. What should you compare?

*Answer:* Compare the original input, `detail.charfilters`, tokens after the tokenizer, and offsets mapped back to the input.

**Exercise 5 — Checking a mapped analyzer.** Create the lab index from section 8. Analyze `Café Running Shoes` using `field: title` and then `analyzer: standard`. Why can the first term differ?

*Answer:* `catalog_text` adds `asciifolding` to produce `cafe`, whereas `standard` is not configured the same way.

**Exercise 6 — Distinguishing tokens from relevance.** Can two documents produce the same token `shoes` yet receive different `_score` values?

*Answer:* Yes. Analyzers produce terms for lookup; scores also depend on term frequency, field length, shard statistics, similarity, and query details.

**Exercise 7 — `text` arrays.** With `title: ["red running", "shoes sale"]`, why doesn't `match_phrase` usually treat `running shoes` as adjacent?

*Answer:* `position_increment_gap` inserts an artificial gap between elements, typically defaulting to 100.

**Exercise 8 — Testing Vietnamese.** Compare `standard` and `standard + lowercase + asciifolding` on `Hà Nội, Café`. Is there enough evidence to claim this analyzer solves all Vietnamese compound words?

*Answer:* No. Inspecting tokens is a first step; you need tests for word segmentation, synonyms, Unicode diacritics, and search quality on a real dataset.

## 16. References

- [Elastic — Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze): `_analyze` syntax, field-based analysis, `explain`, and token attributes.
- [Elastic — Anatomy of an analyzer](https://www.elastic.co/docs/manage-data/data-store/text-analysis/anatomy-of-an-analyzer): character filters, tokenizers, and token filters.
- [Elastic — Index and search analysis](https://www.elastic.co/docs/manage-data/data-store/text-analysis/index-search-analysis): relationship between index-time and search-time analysis.
- [Elastic — Specify an analyzer](https://www.elastic.co/docs/manage-data/data-store/text-analysis/specify-an-analyzer): rules for selecting analyzers on fields and queries.
- [Elastic — Stop token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-stop-tokenfilter): stop word removal and filter configuration.
- [Elastic — Position increment gap](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/position-increment-gap): token positions between array string values.
- [Elastic — Index options](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/index-options): position and offset storage in postings.
- [Elastic — Term vectors](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/term-vector): per-document term/position/offset data.

**Practical rule:** when encountering strange search behavior, inspect **the token stream before modifying the query**. `token` shows which term will be matched, `position` shows logical order and spacing, and `start_offset`/`end_offset` tie terms back to the original text. Combining `/_analyze`, `explain`, and the actual mapping lets you diagnose text analysis issues accurately instead of guessing from JSON strings in `_source`.
