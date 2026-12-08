# Combining Vietnamese, Synonyms, and Typo Tolerance

## 1. The Real-World Vietnamese Search Problem

A user might type **"dien thoai samsung"**, **"điện thoại Samsung"**, **"smart phone samsung"**, or mistype **"samsng"**, yet still expect to find the same product group. In mixed-language catalogs, titles also contain English terms, model numbers, abbreviations, and numbers like **"Tai nghe Bluetooth ANC S24"**. A system relying on literal matching misses many relevant items; a system that expands every query too broadly returns many irrelevant ones.

To handle this well, three distinct mechanisms must work together:

- **Vietnamese and multilingual text analysis:** producing consistent tokens across diacritics, diacritic-free text, compound words, and embedded English terms.
- **Synonyms:** expanding a concept to alternative names, such as "điện thoại" and "smartphone".
- **Typo tolerance (fuzzy matching):** finding close terms when a user mistypes a few characters, such as "bluetooh" instead of "bluetooth".

These three mechanisms **do not replace one another**. Diacritic folding is character normalization; synonyms capture business-defined semantic equivalence; fuzziness measures character edit distance. Do not use fuzziness in place of synonyms, or treat diacritic removal as semantic understanding.

This lesson belongs to the **Full-Text Search** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It connects analyzers, mappings, Query DSL, relevance scoring, hybrid search, and operating indexes with Java/Spring Data Elasticsearch applications.

Within the module scope, lexical search can be combined with vector search for a hybrid experience; analyzers, synonyms, and fuzziness here handle the term-based search branch. When running in production, also account for shard load, backend access control, reproducible index backups, and how Java/Spring applications issue queries. Those factors impact search reliability even though they do not change tokenization rules.

After this lesson, you will be able to:

1. Select analyzers suited to Vietnamese and mixed-language data.
2. Verify actual tokens using the Analyze API rather than guessing word segmentation.
3. Declare unidirectional or equivalent synonym rules, including multi-word phrases.
4. Place **`synonym_graph`** in the right position inside a search analyzer.
5. Combine synonyms, folded fields, and typo-tolerant queries without having them cancel each other out.
6. Bound fuzzy expansions and evaluate impacts on precision and latency.
7. Build test suites for diacritics, diacritic-free queries, synonyms, typos, and negative match cases.
8. Safely update synonym sets and analyzers in live search environments.

## 2. Vietnamese Analysis: What Are Tokens and What Does the Tokenizer Not Do?

### 2.1. Vietnamese Uses Spaces Between Syllables

In Vietnamese, many words consist of multiple space-separated syllables:

- **điện thoại**
- **máy tính xách tay**
- **bất động sản**
- **trí tuệ nhân tạo**
- **cà phê**

The **`standard`** tokenizer generally splits strings along Unicode word boundaries. For "điện thoại", you typically get tokens corresponding to individual syllables rather than automatically grouping the compound into a single lexical unit. Therefore, **whitespace/boundary tokenization is not equivalent to Vietnamese word segmentation**.

Conceptual example:

~~~text
Input: "Tôi muốn mua điện thoại thông minh"

A boundary-based analyzer may produce:
["tôi", "muốn", "mua", "điện", "thoại", "thông", "minh"]

A dictionary-based word segmenter may represent it as:
["tôi", "muốn", "mua", "điện_thoại", "thông_minh"]
~~~

These are two **representation strategies**. Actual output depends on the specific tokenizer/plugin; do not treat this conceptual illustration as a golden snapshot for an untested analyzer.

### 2.2. Choosing a Strategy Based on Data and Environment

| Strategy | Strengths | Limits to Check |
|---|---|---|
| **standard + lowercase** | Built-in, simple, handles common Unicode boundaries | Not a specialized Vietnamese lexical word segmenter |
| **standard + lowercase + asciifolding** | Supports some diacritic-free queries | Can merge distinct Vietnamese words; must test case-by-case |
| **Whitespace tokenizer** | Predictable, good testing baseline | Keeps punctuation attached to tokens and ignores compounds |
| **Vietnamese segmentation plugin** | Can recognize compound words via dictionary/algorithms | Version compatibility, dictionary quality, licensing, and deployment support |
| **Strict/folded multi-fields** | Preserves both diacritic-sensitive and broadened paths | Increases index size and write cost |

Elasticsearch provides official analysis plugins such as ICU, Kuromoji, Nori, SmartCN, and others; community plugin listings mention a **Vietnamese Analysis Plugin**. That does not mean the plugin is pre-installed in every cluster or supported by every managed service. Verify version, provider support, node-wide installation, and compatibility before choosing it. [Analysis plugins](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-plugins).

ICU adds Unicode processing, normalization, and support for several Asian scripts. However, the ICU tokenizer should not be described as a full Vietnamese word segmenter; its documentation lists dictionary-based languages such as Thai, Lao, Chinese, Japanese, and Korean. Always test against your own dataset. [ICU analysis plugin](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu).

### 2.3. Do Not Blindly Collapse All Accented Words into Unaccented Forms

Strings such as **ma**, **má**, **mà**, **mã**, and **mạ** carry different meanings. Asciifolding boosts recall for diacritic-free typing, yet can reduce precision when distinct words collapse into the same form.

Therefore, usually maintain at least two search paths:

- **Strict field:** preserves diacritics and analyzes using the selected language analyzer.
- **Folded field:** normalizes diacritics/characters to assist users typing without accents.

During ranking, boost the strict field higher than the folded field. For proper names, SKUs, and identifiers, also retain an exact `keyword` field if needed.

### 2.4. Always Inspect the Analyzer on Real Fields

The Analyze API shows tokens after each stage:

~~~http
POST /products/_analyze
Content-Type: application/json

{
  "field": "title",
  "text": "Điện thoại Samsung Galaxy S24"
}
~~~

Or invoke a named analyzer:

~~~json
{
  "analyzer": "vi_index",
  "text": "CÀ PHÊ sữa đá"
}
~~~

Read **tokens[*].token**, **position**, **start_offset**, and **end_offset**. If using a segmentation plugin, save reviewed output as a golden fixture. Whenever upgrading Elasticsearch, Lucene, ICU, or plugins, re-run the test suite to catch token changes.

## 3. Synonyms: Modeling Linguistic and Business Relationships

### 3.1. Synonyms Are Not Guesswork

Synonym rules express terms that **the business confirms are equivalent in the search context**.

Device catalog examples:

| Concept | Potentially Equivalent Terms |
|---|---|
| Phone | **điện thoại**, **smartphone**, **smart phone** |
| Laptop | **máy tính xách tay**, **laptop**, **notebook** |
| Headphones | **tai nghe**, **headphone**, **headphones**, **headset** |
| Coffee | **cà phê**, **coffee** in an appropriate catalog |

Not every related term is interchangeable. For instance, "máy tính" (computer) is not always "laptop"; "tai nghe" (headphones) and "loa" (speaker) both belong to audio, yet are not synonyms. Putting them in an equivalence rule causes queries to over-expand wrongly.

### 3.2. Two Common Rule Types

**Equivalent synonyms** use commas; expressions are considered equivalent and expand bidirectionally by default:

~~~text
điện thoại, smartphone, smart phone
máy tính xách tay, laptop, notebook
tai nghe, headphone, headphones, headset
~~~

With the first rule, querying any variant expands to match the others.

**Explicit mapping** uses **`=>`** to map the left side to the canonical form on the right:

~~~text
điện thoại cũ, máy cũ => điện thoại đã qua sử dụng
~~~

This is directional mapping; the reverse direction is not expanded by default. Pick rule types based on business rules: are the terms genuinely interchangeable both ways, or are you normalizing variants to one canonical term?

### 3.3. Multi-Word Synonyms

A rule can include multi-token phrases:

~~~text
điện thoại, smartphone, smart phone
máy tính xách tay, laptop
chống ồn, noise cancelling
~~~

With a plain synonym filter, multi-word synonyms may fail to preserve positional relationships. For search analyzers, **`synonym_graph` is designed to handle multi-word synonyms via a token graph**. For example, the query "smart phone" expands to a token path corresponding to "điện thoại". [Synonym graph token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-synonym-graph-tokenfilter).

When using **`match`**, Elasticsearch defaults to generating phrase queries for multi-word synonyms via **`auto_generate_synonyms_phrase_query: true`**. Disabling this option changes how multi-token alternatives are interpreted. [Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query).

### 3.4. Synonym Graphs Should Be Used at Search Time

A common architecture:

~~~text
Index-time:
  document title
    -> tokenizer
    -> lowercase
    -> inverted index

Search-time:
  query
    -> tokenizer
    -> lowercase
    -> synonym_graph
    -> query graph
    -> search inverted index
~~~

Benefits:

- Synonym rules can be updated without reindexing all documents when using supported synonym sets / search analyzers.
- Avoids multiplying every synonym variant into terms stored in the inverted index.
- Business rules are managed independently from raw source data.
- Easier to test and roll back synonym updates.

Elasticsearch recommends **`synonym_graph`** in search analyzers; if applying synonyms at index time, use the **`synonym`** filter accordingly rather than placing **`synonym_graph`** in an index-time analyzer. Changing index-time synonyms generally requires reindexing to update existing terms. [Search with synonyms](https://www.elastic.co/docs/solutions/search/full-text/search-with-synonyms).

### 3.5. Token Filter Ordering Affects Synonym Rules

Analyzer example:

~~~json
{
  "tokenizer": "standard",
  "filter": [
    "lowercase",
    "vi_synonyms"
  ]
}
~~~

Filters placed before the synonym filter are also applied when Elasticsearch parses the synonym rules. Therefore:

- Placing **lowercase** beforehand lets rules have inconsistent casing and still normalize through the same pipeline.
- Placing **asciifolding** beforehand requires checking how accented rules get transformed; synonym entries pass through preceding filters as well.
- Placing a stop filter before synonyms can strip words inside rules, causing errors or altering meaning.
- Placing a stemmer before synonyms stems the rule tokens too; only do this if the synonym dictionary uses the same stemmed forms.
- Certain token filters emitting multiple tokens may be incompatible when parsing synonym maps; check documentation and test with the Analyze API before deploying.

Specifically, never place **ngram**, **word_delimiter_graph**, or multi-variant token filters before `synonym_graph` carelessly. When complex branches are needed, consider **multiplexer** and test the resulting graph thoroughly. [Synonym graph: token filter ordering](https://www.elastic.co/docs/reference/text-analysis/analysis-synonym-graph-tokenfilter).

## 4. Typo Tolerance: What Does Fuzzy Matching Do?

### 4.1. Edit Distance

Fuzzy matching locates close terms based on edit distance. A single edit can be:

- **Substitution:** replacing one character, e.g., **cat → bat**.
- **Insertion:** adding one character, e.g., **bluetooth → bluetoooth**.
- **Deletion:** removing one character, e.g., **bluetooth → bluetooh**.
- **Transposition:** swapping two adjacent characters, e.g., **samsnug → samsung**.

Elasticsearch uses edit distance to generate term variants. This is character-level approximate matching; it does not understand which concept the user meant. [Fuzzy query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-fuzzy-query).

### 4.2. Using Fuzziness in a `match` Query for Full-Text

**`match`** analyzes query text before building the query and supports the **`fuzziness`** option. Example:

~~~json
{
  "query": {
    "match": {
      "title.typo": {
        "query": "bluetooh",
        "fuzziness": "AUTO",
        "prefix_length": 1,
        "max_expansions": 25,
        "fuzzy_transpositions": true
      }
    }
  }
}
~~~

Meaning:

- **fuzziness: AUTO:** Elasticsearch selects edit distance based on term length.
- **prefix_length: 1:** keeps the first character exact when generating variants.
- **max_expansions: 25:** caps the number of expanded candidate terms evaluated.
- **fuzzy_transpositions: true:** treats swapping two adjacent characters as a single edit.

Do not raise **max_expansions** indefinitely. Generating many variants—especially with **prefix_length=0**—can make queries expensive. Fuzzy matching is also classified as an expensive query; if **`search.allow_expensive_queries=false`**, Elasticsearch rejects fuzzy queries. [Fuzzy query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-fuzzy-query).

### 4.3. Fuzziness Is Not Spell Correction

A fuzzy query **finds documents with similar terms**; it does not rewrite the user's input into a corrected spelling string for display. If the UI needs "Did you mean...?" prompts, build a dedicated suggester feature and display suggestions only above an acceptable confidence threshold.

Do not automatically replace the user's original query with the first fuzzy term without context. A misspelled word can be close to several valid words; fuzzy results are just candidate matches.

### 4.4. Fuzziness Does Not Replace Synonym Graphs

Suppose a user types **smartphone**, while documents contain **điện thoại**. Those two words are nowhere near each other in edit distance, so fuzziness cannot bridge them. You need a synonym rule.

Conversely, if a user types **bluetooh** and documents have **bluetooth**: the two terms differ by one deletion/insertion, so fuzziness helps; a synonym dictionary should not have to list every conceivable typo.

### 4.5. Fuzziness Does Not Apply to Every Token in Synonym Queries

An important detail: when **`match`** analyzes a query and builds a synonym query for tokens having synonyms or multiple tokens at the same position, **fuzzy expansion is not applied to those terms**. Consequently, do not combine `synonym_graph` and `fuzziness` inside one analyzer expecting every synonym to also receive fuzzy expansion.

The practical solution is creating a **separate `typo` subfield** with a plain analyzer free of `synonym_graph`, and using a dedicated query branch for typos. The main field uses `synonym_graph` for alternative phrasing; the typo subfield uses fuzziness for character typos. [Match query — Fuzziness and synonyms](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query).

## 5. Separating Search Goals into Dedicated Fields

A product document can use a mapping like:

| Field | Purpose |
|---|---|
| **title** | Full-text search with search-time `synonym_graph` |
| **title.typo** | Standard full-text analyzer for fuzzy fallback |
| **title.folded** | Supports diacritic-free queries after validating folding |
| **title.exact** | Exact match / sorting on the full string |
| **sku** | Exact code lookup via `keyword` |
| **category** | Exact filtering / aggregations |

The single **`title`** value in **`_source`** can be indexed across multiple subfields. You do not need to duplicate `title` keys in business JSON payloads; multi-fields handle multiple indexing strategies automatically.

### 5.1. Why Separate the `typo` Field?

If you attach `synonym_graph` to **`title`** and turn on **`fuzziness`** on that same query, fuzzy expansion will not run on synonym branches per `match` query rules. Separating **`title.typo`** allows:

- **title:** matching concepts via synonyms.
- **title.typo:** matching closely misspelled terms.
- **title.folded:** supporting diacritic-free input.
- **title.exact:** comparing the intact string.

Not every application needs all four fields. Every subfield adds indexing, storage, and write overhead. Only add them when backed by clear query patterns and benchmarks showing real benefit.

### 5.2. Designing a Ranking Strategy

Results can be prioritized in order:

1. Strict title matches via tokens and synonyms.
2. Folded title matches if queries lack diacritics.
3. Fuzzy title matches if queries contain typos.
4. Use category/brand/availability as filters, preventing unrelated metadata from skewing relevance.

A common pattern is **two-pass search**:

- Pass 1 runs strict + synonyms + folded under normal latency limits.
- If zero results or too few results return, run a fallback pass with fuzziness and a small **`max_expansions`**.
- Merge or display fallback results with appropriate labels so primary results remain unpolluted.

Multiple branches can also be combined in a single **`bool.should`**, provided boosts and relevance are verified so fuzzy matches never outrank exact matches.

## 6. REST API Lab: Creating a Synonym Set and Test Index

This lab uses synthetic product data. You need an Elasticsearch cluster supporting the Synonyms API, index creation, Analyze API, and Search API. Some managed/Serverless deployments restrict how synonyms are loaded; check your service docs before relying on file-based or inline rules.

### 6.1. Preparing Endpoints

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_vi_synonyms_typo_008"
export SYNONYM_SET="vi-catalog-synonyms-008"
~~~

These values are placeholders. Never commit API keys or put secrets in URLs, logs, or public documentation. If an index or synonym set with the same name already exists, verify ownership and pick another lab name; never delete unfamiliar data.

### 6.2. Creating the Synonym Set Before the Index

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/_synonyms/$SYNONYM_SET" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "synonyms_set": [
      {
        "id": "phone",
        "synonyms": "điện thoại, dien thoai, smartphone, smart phone"
      },
      {
        "id": "laptop",
        "synonyms": "máy tính xách tay, may tinh xach tay, laptop, notebook"
      },
      {
        "id": "headphones",
        "synonyms": "tai nghe, headphone, headphones, headset"
      },
      {
        "id": "coffee",
        "synonyms": "cà phê, ca phe, coffee"
      }
    ]
  }'
~~~

These are bidirectional equivalence rules. Diacritic-free variants are declared explicitly so unaccented queries expand to accented forms in the rules. In production, include only catalog-verified pairs; never add generic terms merely because they are loosely related.

**Create the synonym set before the index.** An index referencing a nonexistent **`synonyms_set`** can end up partially initialized and fail to operate properly; ensure the set exists before creating the mapping. [Configure synonyms](https://www.elastic.co/docs/solutions/search/full-text/search-with-synonyms).

### 6.3. Creating an Index with Separate Index-Time and Search-Time Analyzers

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "analysis": {
        "filter": {
          "vi_synonyms": {
            "type": "synonym_graph",
            "synonyms_set": "vi-catalog-synonyms-008",
            "updateable": true
          }
        },
        "analyzer": {
          "vi_index": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": ["lowercase"]
          },
          "vi_search_synonyms": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": ["lowercase", "vi_synonyms"]
          },
          "vi_folded": {
            "type": "custom",
            "tokenizer": "standard",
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
          "analyzer": "vi_index",
          "search_analyzer": "vi_search_synonyms",
          "fields": {
            "typo": {
              "type": "text",
              "analyzer": "vi_index",
              "search_analyzer": "vi_index"
            },
            "folded": {
              "type": "text",
              "analyzer": "vi_folded",
              "search_analyzer": "vi_folded"
            },
            "exact": {
              "type": "keyword",
              "ignore_above": 256
            }
          }
        },
        "sku": { "type": "keyword" },
        "brand": { "type": "keyword" },
        "category": { "type": "keyword" },
        "available": { "type": "boolean" }
      }
    }
  }'
~~~

Explanation:

- **vi_index:** index-time analyzer using the standard tokenizer and lowercase.
- **vi_search_synonyms:** search-time analyzer adding `synonym_graph` to expand queries.
- **vi_folded:** subfield normalizing lowercase/asciifolding, with no synonyms and no fuzziness.
- **title.typo:** subfield using a plain analyzer so fuzzy matching can apply to tokens.
- **title.exact:** preserves the entire title as a keyword.
- **sku**, **brand**, **category:** exact metadata without full-text synonyms.

Synonym sets created via the API are used only by search-time analyzers. Setting **`updateable: true`** lets the analyzer pick up synonym set updates through the supported mechanism. [Synonym graph token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-synonym-graph-tokenfilter).

**Note on folding:** asciifolding is a character transformation, not a Vietnamese semantic engine. Run the Analyze API on accented letters—especially **`đ`**, proper nouns, and homophones—then verify whether a folded field is appropriate. Never assume every Vietnamese character folds to your desired ASCII character automatically.

### 6.4. Inspecting Tokens on the Main Field

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "field": "title",
    "text": "ĐIỆN THOẠI Samsung"
  }'
~~~

Calling `_analyze` with **`field: "title"`** invokes the index-time **`vi_index`** analyzer per the field mapping; it shows tokens stored in the index without applying search-time `synonym_graph`.

To inspect the search synonym analyzer directly:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "vi_search_synonyms",
    "text": "smart phone"
  }'
~~~

When `synonym_graph` emits multiple token paths, inspect **`position`**, **`positionLength`**, and graph attributes if returned. Do not merely compare a flat array of tokens and assume phrase queries will work; verify with the Search API using **`match`** and real documents.

### 6.5. Inspecting the Folded Analyzer

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "vi_folded",
    "text": "Cà phê sữa đá"
  }'
~~~

Record the actual output tokens. Characters supported by ASCII folding convert to ASCII equivalents. If a specific character like **`đ`** is not converted as expected by the application, handle it explicitly with verified mapping rules or synonym variants; never guess.

## 7. Indexing a Test Corpus and Running Queries

### 7.1. Indexing Sample Documents

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-101?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-101",
    "title": "Điện thoại Samsung Galaxy S24",
    "sku": "SS-S24-001",
    "brand": "Samsung",
    "category": "phones",
    "available": true
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-102?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-102",
    "title": "Smartphone Samsung Galaxy S24 Ultra",
    "sku": "SS-S24U-002",
    "brand": "Samsung",
    "category": "phones",
    "available": true
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-103?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-103",
    "title": "Tai nghe Bluetooth chống ồn",
    "sku": "AU-BT-003",
    "brand": "AudioLab",
    "category": "audio",
    "available": true
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-104?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-104",
    "title": "Headphones Bluetooth noise cancelling",
    "sku": "AU-BT-004",
    "brand": "SoundLab",
    "category": "audio",
    "available": true
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-105?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-105",
    "title": "Cà phê sữa đá rang xay",
    "sku": "CF-005",
    "brand": "RoastHouse",
    "category": "coffee",
    "available": true
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-106?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-106",
    "title": "Máy tính xách tay Lenovo ThinkPad",
    "sku": "LN-TP-006",
    "brand": "Lenovo",
    "category": "computers",
    "available": true
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-107?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-107",
    "title": "Laptop Lenovo ThinkPad",
    "sku": "LN-TP-007",
    "brand": "Lenovo",
    "category": "computers",
    "available": true
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-108?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-108",
    "title": "Điện thoại cũ đã qua sử dụng",
    "sku": "USED-008",
    "brand": "Generic",
    "category": "phones",
    "available": false
  }'

curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_refresh" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

After refreshing, **`_count`** is expected to be 8 if all write operations succeeded.

### 7.2. Synonym Search: "điện thoại" Matches "smartphone"

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title": {
          "query": "điện thoại",
          "operator": "and",
          "auto_generate_synonyms_phrase_query": true
        }
      }
    },
    "_source": ["product_id", "title", "category"],
    "size": 10
  }'
~~~

Expect **p-101, p-102, and p-108**:

- p-101 contains the exact phrase "điện thoại".
- p-102 has "Smartphone", matched via synonym expansion.
- p-108 contains "Điện thoại".

To return only in-stock items, add **`term available=true`** inside **`bool.filter`**; do not alter synonym rules to enforce business availability constraints.

### 7.3. Searching with the English Term

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title": {
          "query": "smart phone",
          "operator": "and"
        }
      }
    },
    "_source": ["product_id", "title"],
    "size": 10
  }'
~~~

Expect **p-101 and p-102** thanks to the multi-word rule equating **smart phone** with **điện thoại**. Elasticsearch can generate phrase paths for multi-word synonyms. Changing **`auto_generate_synonyms_phrase_query`** to **`false`** alters how the query is built; re-measure the hit set instead of assuming identical results.

### 7.4. Finding "máy tính xách tay" Using "notebook"

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title": "notebook"
      }
    },
    "_source": ["product_id", "title"],
    "size": 10
  }'
~~~

Expect **p-106 and p-107** per the rule **máy tính xách tay, may tinh xach tay, laptop, notebook**. Synonyms operate only in the search analyzer of **`title`**; **`title.typo`** has no `synonym_graph`.

### 7.5. Finding Typo "bluetooh" Using Fuzzy Fallback

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title.typo": {
          "query": "bluetooh",
          "fuzziness": "AUTO",
          "prefix_length": 1,
          "max_expansions": 25,
          "fuzzy_transpositions": true
        }
      }
    },
    "_source": ["product_id", "title"],
    "size": 10
  }'
~~~

Expect **p-103 and p-104**, since both titles contain **bluetooth**, which is close to the typo **bluetooh**. The fuzzy query runs on **`title.typo`** without `synonym_graph`, thereby avoiding fuzzy-expansion restrictions on synonym tokens.

### 7.6. Searching Without Diacritics Using the Folded Field

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title.folded": {
          "query": "ca phe sua da",
          "operator": "and"
        }
      }
    },
    "_source": ["product_id", "title"],
    "size": 10
  }'
~~~

With matching folded tokens, expect **p-105**. Verify the Analyze API output of **`vi_folded`** before treating this expected result as a regression contract; if a specific character does not fold as desired, use verified mapping rules or a dedicated analyzer.

### 7.7. Combining Strict, Folded, and Metadata Filters

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "bool": {
        "should": [
          {
            "match": {
              "title": {
                "query": "dien thoai",
                "boost": 4
              }
            }
          },
          {
            "match": {
              "title.folded": {
                "query": "dien thoai",
                "boost": 2
              }
            }
          }
        ],
        "minimum_should_match": 1,
        "filter": [
          { "term": { "category": "phones" } },
          { "term": { "available": true } }
        ]
      }
    },
    "_source": ["product_id", "title", "category", "available"],
    "size": 10
  }'
~~~

This pattern allows matching via synonyms on the primary field and folded text on the secondary field, while strictly filtering category and availability. Boosts **4** and **2** are illustrative starting values; evaluate relevance against a labeled query set. Do not assume higher scores always imply better results.

### 7.8. When to Run Fuzzy Fallback?

An application can run fuzziness after the primary search returns too few hits. Example flow:

~~~mermaid
flowchart TD
    A["User query"] --> B["Strict + synonyms + folded search"]
    B --> C{"Enough results per UX?"}
    C -->|Yes| D["Return results"]
    C -->|No| E["Fuzzy fallback on title.typo"]
    E --> F["Merge candidates, deduplicate, and rank"]
    F --> D
~~~

Not every query should trigger fuzziness. Brand names, SKUs, model numbers, and very short queries can generate excessive false positives; consider enabling fallback only when the query is long enough, is not an identifier, and strict search yields insufficient hits.

## 8. Search-As-You-Type Differs from Typo Tolerance

A user typing **sams** expecting **Samsung** is a **prefix completion** use case. A user typing **samsnug** expecting **Samsung** is **typo tolerance**. Both cases require different techniques.

Elasticsearch provides the **`search_as_you_type`** field type, generating shingle and prefix subfields for completion. Queries typically use **`multi_match`** with type **`bool_prefix`** across the root field and **`_2gram`**, **`_3gram`** subfields. This mechanism does not automatically fix typos. [Search-as-you-type field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-as-you-type).

Additional mapping example:

~~~json
{
  "mappings": {
    "properties": {
      "title_suggest": {
        "type": "search_as_you_type",
        "max_shingle_size": 3
      }
    }
  }
}
~~~

Prefix query:

~~~json
{
  "query": {
    "multi_match": {
      "query": "sams g",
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

This is an autocomplete example; if you need simultaneous support for accented and unaccented Vietnamese, inspect the analyzer attached to the `search_as_you_type` field and verify actual prefix behavior.

## 9. Designing a Test Suite for Vietnamese, Synonyms, and Typos

### 9.1. Golden Tests for Analyzers

For each analyzer, record:

- Test ID and language group.
- Exact input, including Unicode code points if necessary.
- Analyzer name and version/config hash.
- Ordered list of expected tokens.
- `position` / `positionLength` when `synonym_graph` is active.
- Offsets when highlighting depends on them.
- Cases permitted to change across versions.

Fixture example:

~~~yaml
id: VI-SYN-01
field: title
analyzer: vi_search_synonyms
input: "smart phone"
expected_semantics:
  equivalent_phrases:
    - "điện thoại"
    - "dien thoai"
assert:
  query_matches:
    - "p-101"
    - "p-102"
severity: high
~~~

This is a semantic specification example. Exact token graph outputs must be captured from the Analyze API on the real analyzer and reviewed, never fabricated from illustrative examples.

### 9.2. Essential Query Test Matrix

| Category | Query | Behavior to Verify |
|---|---|---|
| Accented Vietnamese | **điện thoại** | Matches Vietnamese titles and declared synonyms |
| Diacritic-free | **dien thoai** | Matches via verified unaccented/folded rules |
| English synonym | **smartphone** | Finds documents containing **điện thoại** |
| Multi-word synonym | **smart phone** | Phrase expansion preserves positions |
| Compound word | **máy tính xách tay** | Matches **laptop/notebook** rule |
| Deletion typo | **bluetooh** | Fuzzy fallback finds **bluetooth** |
| Transposition typo | An adjacent character swap variant | Checks transpositions |
| Many wrong characters | String very distant from term | Does not return excessive false positives |
| Short words | **tv**, **pc** | Restrict fuzziness to avoid accidental collisions |
| SKU | **SS-S24-001** | Exact keyword match, never fuzzed arbitrarily |
| Unrelated word | **xe đạp** | Does not match via over-broad synonyms |
| Stopword-only query | Against an analyzer with stop filter | Zero-terms behavior matches defined policy |
| Mixed language | **tai nghe noise cancelling** | Checks tokens and synonyms across both languages |
| Proper names | Brand names with diacritics/casing | Not distorted by folding or stemming |

### 9.3. Evaluate Quality, Not Just Hit Count

A well-chosen synonym rule increases recall, yet reduces precision if equivalents do not fit the context. Similarly, fuzziness can retrieve close terms that violate user intent.

Measure over a labeled query set:

- **Precision@k:** among the top k results, how many are relevant?
- **Recall@k:** among labeled relevant documents, how many appear in the top k?
- **NDCG@k/MRR:** do relevant results appear at appropriate ranks?
- **Zero-result rate:** fraction of queries returning no hits.
- **False-positive rate:** irrelevant queries matching due to synonyms/folding/fuzziness.
- **Fallback rate:** fraction of queries requiring fuzzy fallback.
- **Latency p95/p99:** do fuzziness and synonyms slow queries down?

Compare at least three configurations: strict baseline, baseline + synonyms, and baseline + synonyms + fuzzy fallback. Keep the corpus, shards, mapping, and query set equivalent to isolate causes of change.

## 10. Updating Synonyms and Safe Operations

### 10.1. Synonym Sets via API

Managing synonym sets via the API/Kibana provides a flexible way to update search-time synonyms. With the Synonym Sets API, associated analyzers reload automatically through the supported mechanism. Re-test core queries after every update, because rule changes alter hit sets and rankings even when documents stay unchanged. [Configure synonyms in Elasticsearch](https://www.elastic.co/docs/solutions/search/full-text/search-with-synonyms).

Updating a rule:

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/_synonyms/$SYNONYM_SET" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "synonyms_set": [
      {
        "id": "phone",
        "synonyms": "điện thoại, dien thoai, smartphone, smart phone"
      },
      {
        "id": "laptop",
        "synonyms": "máy tính xách tay, may tinh xach tay, laptop, notebook"
      },
      {
        "id": "headphones",
        "synonyms": "tai nghe, headphone, headphones, headset"
      },
      {
        "id": "coffee",
        "synonyms": "cà phê, ca phe, coffee"
      },
      {
        "id": "television",
        "synonyms": "tivi, tv, television"
      }
    ]
  }'
~~~

This example resends the entire synonym set with an added rule; do not assume it performs an automatic append. Verify your deployed version's API contract and maintain versioned rule sources in your governance process.

### 10.2. File-Based Synonyms

If using **`synonyms_path`**, the file must be deployed identically across all relevant nodes. For search analyzers marked **`updateable: true`**, after updating the file on all nodes, invoke the Reload Search Analyzers API:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_reload_search_analyzers" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

After reloading, Elastic documentation notes that the request cache should be cleared to prevent serving responses produced by the older analyzer version. This reload mechanism applies to eligible synonym files in search analyzers; it does not update index-time synonyms already stored as terms in Lucene. [Reload search analyzers API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-reload-search-analyzers).

### 10.3. Checking Synonym Rules Before Release

- Confirm all referenced synonym sets already exist.
- Verify rules parse cleanly with the tokenizer/filter chain.
- Never place a stop filter before `synonym_graph` without testing its impact.
- Never chain multiple `synonym_graph` filters; use a single filter referencing multiple sets if needed.
- Review bidirectional equivalence rules versus unidirectional mapping rules.
- Test multi-word queries and negative test cases.
- Run the relevance suite before and after changes.
- Enforce versioning, audit trail, reviewer sign-off, and a rollback plan.

Synonym sets have cluster-configured rule limits; excessively large sets increase memory consumption and loading pressure. Avoid building one giant synonym set spanning every domain when splitting by domain/index is feasible.

## 11. Common Issues and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Analyze API reports synonym rule parse error | Rule incompatible with preceding tokenizer/filters | Inspect analyzer chain, simplify rule, check dictionary |
| Index stuck or fails to open | Referenced synonym set does not exist | Create set first, then recreate or close/open per Elastic guide |
| **điện thoại** does not find **smartphone** | Search analyzer lacks `synonym_graph` or wrong mapping | Inspect `search_analyzer` and Analyze API |
| Multi-word synonyms match in wrong order | Wrong synonym filter or broken phrase positions | Use `synonym_graph`, inspect graph and `match` query |
| Fuzziness fails to match terms with synonyms | Fuzziness does not apply to synonym query branches | Use a separate `typo` subfield without `synonym_graph` |
| Fuzziness returns too many hits | Short terms, high `max_expansions`, low `prefix_length` | Restrict query length, raise `prefix_length`, lower expansions |
| Diacritic-free query still misses | Folding does not transform specific character as expected | Run Analyze API, add synonym variant or dedicated field |
| Vietnamese compound words split improperly | Analyzer lacks suitable lexical segmentation | Evaluate plugin/segmenter, build golden fixtures |
| Search latency spikes | Overly broad synonym set, large fuzzy expansions, many fields | Profile queries, trim rules/expansions, benchmark |
| New synonyms have no effect | Incomplete reload, stale cache, filter not `updateable` | Check config, reload eligible analyzers, clear request cache |
| SKUs match wrongly due to fuzziness | Fuzziness applied to identifiers | Use exact `keyword` field and separate query path |
| Distinct words get merged | Over-broad folding or synonyms | Add negative tests, narrow rules, boost strict field |

### 11.1. Diagnostic Sequence

1. Read **`GET /{index}/_mapping`** to verify fields and search analyzers.
2. Read **`GET /{index}/_settings`** to verify tokenizers/filters and synonym sets.
3. Run the Analyze API on both index-time and search analyzers.
4. Check token positions/graphs for multi-word synonyms.
5. Run a non-fuzzy `match` query first.
6. Run the fuzzy query separately on the `typo` field.
7. Check **`search.allow_expensive_queries`**, **`max_expansions`**, `prefix_length`, and latency.
8. Compare returned hit IDs against golden query cases and negative tests.
9. Modify analyzers or synonym rules only after isolating the true root cause.

## 12. Java and Spring Data Elasticsearch Integration

At the application layer, separate responsibilities:

- **Search document/mapping:** define strict, folded, typo, and exact fields along with their analyzers.
- **Synonym management:** version rules and update via the Synonyms API or deployed file mechanisms.
- **Query builder:** construct strict/synonym, folded, and bounded fuzzy fallback branches.
- **Relevance evaluation:** log query ID, hit IDs, latency, and feedback.
- **API layer:** never allow clients to submit synonym rules or enable unbounded fuzziness.

Example DTO:

~~~java
public record ProductSearchDocument(
    String productId,
    String title,
    String sku,
    String brand,
    String category,
    boolean available
) {}
~~~

A DTO does not capture Elasticsearch analyzer definitions. Mappings must be managed in index templates/schema deployments and verified with **`GET /{index}/_mapping`**.

### 12.1. Search Strategy Pseudocode

~~~java
SearchResult search(String userQuery, SearchFilters filters) {
    // Pass 1: full-text with synonym graph + folded field.
    SearchResult primary = searchStrictAndFolded(userQuery, filters);

    if (primary.hasEnoughResults()) {
        return primary;
    }

    // Pass 2: only when needed, run fuzziness on dedicated typo field.
    SearchResult fallback = searchWithLimitedFuzziness(
        userQuery,
        filters,
        "AUTO",
        1,   // prefix_length
        25   // max_expansions
    );

    return mergeDeduplicateAndRank(primary, fallback);
}
~~~

This is **pseudocode**, not directly compilable Java API code. Enforce query length limits, exclude SKUs/IDs, set timeouts, and emit fallback metrics. Avoid running fuzzy fallback on every request unnecessarily.

### 12.2. Verification Checklist for Spring Data

- Do mapping annotations match the actual index template?
- Does the search request target **`title`**, **`title.typo`**, or **`title.folded`** appropriately?
- Does the query builder pass **`fuzziness`**, **`prefix_length`**, and **`max_expansions`** properly?
- Is `synonym_graph` placed strictly inside the search analyzer?
- When updating synonym sets, does the application need to clear any application-level cache?
- Are there integration tests hitting the exact Elasticsearch/client version running in deployment?

Java/Spring Data APIs evolve across releases; use the lab's REST requests as a verifiable contract before wrapping them in repositories or query builders.

## 13. Performance, Security, and Guardrails

### 13.1. Controlling Fuzziness

Fuzzy queries generate many term expansions; cost grows with vocabulary size, query length, **`max_expansions`**, **`prefix_length`**, and shard count. Ensure you:

- Limit query length and number of fuzzy tokens.
- Never apply fuzziness to SKUs, emails, IDs, or exact-match codes.
- Choose conservative `max_expansions`.
- Set `prefix_length` suited to your data.
- Enable fallback only when strict search yields insufficient results.
- Measure p95/p99 and monitor fallback rates.
- Check the cluster's `search.allow_expensive_queries` setting.

### 13.2. Controlling Synonyms

- Never accept arbitrary synonym rules directly from user requests.
- Manage rules through pipelines with review, versioning, and audit logs.
- Bound rule count and size per set.
- Avoid overly broad synonyms that distort meaning or generate excessive query branches.
- Never place private or sensitive data into synonym dictionaries.
- Split sets by domain where appropriate for maintainability.

### 13.3. Do Not Confuse Query Parsers with Full-Text Search

**`query_string`** permits operator syntax, parentheses, and field syntax; never pass raw user input straight to `query_string` without proper parsing/escaping. For typical search boxes, **`match`**, **`multi_match`**, **`bool`**, and filters built from validated parameters are far easier to control.

### 13.4. Fuzziness and Synonyms Do Not Replace Security

**`tenant_id`**, **`owner_id`**, and access-control filters must be enforced by a trusted backend. Users must never be able to strip filters or target internal fields. Search relevance and typo tolerance are not authorization mechanisms.

## 14. Self-Check Exercises

1. Why does the `standard` tokenizer not automatically treat "điện thoại" as a single word?
2. What is the difference between an equivalent synonym rule **`A, B`** and an explicit mapping **`A => B`**?
3. Why is `synonym_graph` more suitable than a plain synonym filter when rules contain multi-word phrases?
4. Why is `synonym_graph` usually placed in the search analyzer instead of the index analyzer?
5. If a stop filter is placed before `synonym_graph`, how can rules be affected?
6. Why might updating a search-time synonym set avoid reindexing, whereas changing an index-time synonym usually requires reindexing?
7. Why does fuzzy matching not solve the query "smartphone" when documents only contain "điện thoại"?
8. Why is fuzzy expansion not applied to tokens analyzed into synonym queries?
9. Design a multi-field mapping containing **`title`**, **`title.typo`**, **`title.folded`**, and **`title.exact`**; explain each field's responsibility.
10. Write Query DSL to search for "bluetooh" with fuzziness `AUTO`, `prefix_length` 1, and `max_expansions` 25.
11. Why should fuzziness not be enabled on SKU **`SS-S24-001`**?
12. Create three negative tests for the synonym "điện thoại" to ensure it does not expand to "máy tính", "máy tính bảng", or "loa".
13. For Vietnamese data, how do you verify whether **`đ`** folds to **`d`** in a specific analyzer?
14. Distinguish prefix autocomplete for "sams" from typo handling for "samsnug"; which technique fits each?
15. Propose how to measure precision@10, recall@10, NDCG, fallback rate, and p95 latency before and after enabling synonyms/fuzziness.

## 15. Pre-Release Checklist

- [ ] Selected an analyzer/tokenizer suited to Vietnamese and mixed-language data.
- [ ] Inspected tokens on data with diacritics, without diacritics, compounds, English, numbers, and codes.
- [ ] Distinguished strict, folded, typo, and exact fields.
- [ ] Reviewed synonym rules for bidirectional vs. unidirectional semantics.
- [ ] Multi-word rules use `synonym_graph` in the search analyzer.
- [ ] Synonym sets exist before creating indexes that reference them.
- [ ] Verified filter ordering, especially lowercase, folding, stop, and stemming.
- [ ] Fuzziness runs on a field without `synonym_graph` when fuzzy expansion is required.
- [ ] Enforced limits on `max_expansions`, `prefix_length`, query length, and timeouts.
- [ ] SKUs/IDs/emails are excluded from fuzziness and unintended folding.
- [ ] Built both positive and negative tests for synonyms/folding/fuzziness.
- [ ] Built golden analyzer tests and search integration tests.
- [ ] Evaluated precision, recall, NDCG, zero-result rate, and false positives.
- [ ] Measured p95/p99 and fallback rate under representative load.
- [ ] Synonym updates have versioning, audit trails, validation, and rollback.
- [ ] Verified plugin support on the actual target deployment.
- [ ] Prepared a reindex plan if changing index-time analyzers or plugins.
- [ ] Tenant/permission filters are enforced by the backend independently of the search query.

## 16. Official References

- [Elasticsearch — Analysis plugins](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-plugins): official and community text analysis plugins.
- [Elasticsearch — ICU analysis plugin](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu): Unicode, normalization, and multilingual analysis support.
- [Elasticsearch — Synonym graph token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-synonym-graph-tokenfilter): multi-word synonyms, graphs, rule parsing, and token filter ordering.
- [Elasticsearch — Configure synonyms](https://www.elastic.co/docs/solutions/search/full-text/search-with-synonyms): creating synonym sets, search-time/index-time, and update mechanisms.
- [Elasticsearch — Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query): full-text analysis, synonym expansion, and fuzziness.
- [Elasticsearch — Fuzzy query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-fuzzy-query): edit distance, expansions, prefix length, and cost.
- [Elasticsearch — Search-as-you-type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-as-you-type): prefix/infix completion and bool_prefix.
- [Elasticsearch — Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze): inspecting token streams.
- [Elasticsearch — Reload search analyzers](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-reload-search-analyzers): reloading eligible synonym files.

**Key takeaway:** strong Vietnamese search requires separating three concerns cleanly: analyzers handle tokens, synonyms expand business-approved phrasing, and fuzziness tolerates character typos. Use `synonym_graph` at search time for multi-word phrases, isolate a `typo` field so fuzziness is not blocked by synonym queries, retain exact fields for codes, and evaluate relevance against a labeled query set. Never select an analyzer simply because its name sounds right; verify tokens, hit IDs, and ranking quality on real data.
