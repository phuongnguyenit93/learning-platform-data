# `text` and `keyword` Types: Word Analysis vs. Whole Values

## 1. Why Must Two Mapping Types Be Chosen When Both Are Strings?

In Elasticsearch, **mapping** describes how a field is interpreted, indexed, and queried. Two fields can both contain JSON strings yet serve very different purposes:

- **`text`** is for content intended for **full-text search**: product titles, descriptions, articles, discussions. Values pass through an **analyzer**, typically split into multiple terms that can be looked up independently.
- **`keyword`** is for strings treated as **a single intact value**: product codes, labels, statuses, hostnames, business IDs, brand names used for exact filtering, sorting, or grouping. By default, the string is not split into words; if a **normalizer** is configured, certain characters may be normalized, yet the output remains **a single term**.

This lesson belongs to the **Basic Mappings** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, where learners work with document indexing, analyzers, Query DSL, relevance scoring, aggregations, vector search, and query optimization. Understanding `text` and `keyword` prevents very common errors: searching for a word and getting no match despite its presence, grouping by individual words instead of full brand names, or attempting to sort directly on a full-text field.

**Objectives:**

1. Explain the difference between **analyzing into terms** and **storing one intact term**.
2. Pick the right field for `match`, `match_phrase`, `term`, `terms`, `sort`, and `terms` aggregation queries.
3. Write **multi-fields** mappings so a single string has both `text` and `keyword` representations.
4. Observe analyzers, normalizers, and case-sensitivity behavior.
5. Read experimental results via the REST API, recognize mapping mistakes, and know when reindexing is required.

## 2. Quick Comparison Table

| Aspect | `text` | `keyword` |
|---|---|---|
| Primary purpose | Search content by words/phrases and relevance | Match exact values, filter, group, sort |
| Default indexing behavior | Runs an **analyzer** to produce multiple terms | Keeps entire string as **one term** |
| Example values | `Wireless Bluetooth Headphones` | `SP-001`, `SonicPro`, `paid` |
| Illustrative terms | `wireless`, `bluetooth`, `headphones` with `standard` analyzer | `Wireless Bluetooth Headphones` without a normalizer |
| Suitable queries | `match`, `match_phrase`, full-text queries | `term`, `terms`, exact filters |
| Sort/terms aggregation | Usually not used directly; `fielddata` disabled by default | Used directly via `doc_values` in standard configs |
| Relevance score | Usually central, can use BM25 | Can still have `_score` in query context; often used in filter context |
| Case normalization | Handled by analyzer at index/search time | Handled by **normalizer** if declared |
| Vietnamese analysis | Requires suitable analyzer/tokenizer choices | Fits codes, labels, intact values |
| Can one field be both? | Yes, via **multi-fields** | Can be a subfield of `text` or a separate `keyword` |

**Do not assume:** that `keyword` is an "unsearchable string" or `text` "always loses the original value." Both can be searched; `_source` normally preserves the submitted JSON value. The difference lies in the **term structure used for lookup**, analysis capabilities, and intended operations.

## 3. `text`: Turning Content Into Terms for Full-Text Search

### 3.1. Where Does the Analyzer Run?

An analyzer typically has three groups of components:

1. **Character filters** (optional): preprocess characters before tokenization, e.g., replacing one representation with another.
2. **Tokenizer**: splits the string into tokens.
3. **Token filters**: transform or drop tokens, e.g., lowercase, stemming, synonyms, stop words.

~~~mermaid
flowchart LR
    A["String: Wireless Bluetooth Headphones"] --> B["Analyzer: standard"]
    B --> C["Token: wireless"]
    B --> D["Token: bluetooth"]
    B --> E["Token: headphones"]
    C --> F["Inverted index"]
    D --> F
    E --> F
~~~

With the `standard` analyzer, this example produces lowercase terms:

~~~text
Original value: "Wireless Bluetooth Headphones"
Terms:          ["wireless", "bluetooth", "headphones"]
~~~

Lucene builds an **inverted index** to map each term back to documents containing that term. Depending on mapping, the index also stores token frequency, positions, or offsets; these support relevance scoring and phrase queries. Thus, a query for `bluetooth` can match a longer title containing that word.

**Important:** the analyzer does not "chop up" `_source.title` into three JSON fields. `_source.title` can still hold the original string while the inverted index stores the processed terms.

### 3.2. Index-Time and Search-Time Analysis

There are two phases:

- **Index-time analysis**: when writing a document to a `text` field, Elasticsearch generates terms using the mapping's analyzer.
- **Search-time analysis**: when running an analyzed query like `match`, Elasticsearch analyzes the search query before matching.

With `standard`:

~~~text
Index:  "Wireless Bluetooth Headphones"
        -> wireless | bluetooth | headphones

Search: "WIRELESS headphones"
        -> wireless | headphones

match(..., operator="and") -> finds documents containing both terms
~~~

If index-time and search-time analyzers are **incompatible**, queries can miss results. Elasticsearch allows certain cases to use a `search_analyzer` different from `analyzer`; there must be a clear justification for this, such as query-time synonym handling.

### 3.3. `match` vs. `match_phrase`

With a `text` field `title`:

~~~json
{
  "query": {
    "match": {
      "title": {
        "query": "wireless headphones",
        "operator": "and"
      }
    }
  }
}
~~~

This query requires **both terms** to appear in the title, but does not require them to be adjacent.

~~~json
{
  "query": {
    "match_phrase": {
      "title": "Bluetooth Headphones"
    }
  }
}
~~~

A phrase query cares about **term order/positions**, so it fits when users enter a contiguous phrase. Exact behavior depends on the analyzer, token positions, and the `slop` parameter.

For `match` queries, the default `operator` is **`or`**. If multiple words are entered without setting `and` or `minimum_should_match`, documents containing only a subset of terms can still match; this is not necessarily a mapping bug.

### 3.4. Impact on Relevance Scoring

Full-text queries typically compute `_score` using a similarity model, commonly **BM25**. Term frequency, term rarity across documents, and field length all affect the score. Two documents both containing `bluetooth` do not necessarily get equal scores.

This does not mean `keyword` never gets a `_score`; a `term` query in **query context** can also be scored. However, when checking exact values like `category=audio`, place the condition inside **`bool.filter`** so it does not alter the relevance score of the full-text part.

### 3.5. The `standard` Analyzer Is Not a Dedicated Vietnamese Word Segmenter

For the string "Tai nghe Bluetooth chống ồn", the `standard` analyzer splits on Unicode boundaries and lowercases tokens, but **does not automatically understand all Vietnamese compound phrases** by business meaning. Systems needing strong Vietnamese search should inspect actual tokens and evaluate diacritics handling, synonyms, compound words, accentless input, and environment-appropriate analyzers/plugins.

Analyzer selection also affects inverted index size, write speed, phrase matching, and relevance quality—which is why it must be verified against real data.

## 4. `keyword`: Keeping Values as a Single Unit for Matching

With a `keyword` field `sku`:

~~~json
{
  "sku": "SP-001"
}
~~~

By default, Elasticsearch indexes **the entire `SP-001` as a single term**. It does not split it into `sp` and `001` for full-text queries. Therefore:

~~~json
{
  "query": {
    "term": {
      "sku": "SP-001"
    }
  }
}
~~~

is well suited for finding the exact product code.

Conversely, on that same field:

~~~json
{
  "query": {
    "term": {
      "sku": "SP"
    }
  }
}
~~~

typically **does not match** `SP-001`, because `SP` is a different string. If prefix suggestions are needed, design an appropriate mechanism such as `prefix`, n-grams, or a dedicated field and measure its cost; do not expect `keyword` to tokenize automatically.

### 4.1. Distinguishing Exact Match From Full-Text Search

Consider these fields:

| Business Value | Suitable Mapping | Why |
|---|---|---|
| SKU code `SP-001` | `keyword` | Must preserve hyphens and leading zeros |
| Identifier email | `keyword` | Filter whole value; may need dedicated normalization policy |
| Status code `paid` | `keyword` | Used for filtering, aggregations |
| Brand name for grouping | `keyword` | Do not want `SonicPro` split into separate words |
| Product name for keyword search | `text` | Needs word matching, phrases, relevance |
| Product name both searched and sorted | `text` + `keyword` subfield | Two query structures from one value |
| Long multi-sentence description | `text` | Full-text search; usually no need to sort by full description |

For business IDs, `keyword` keeps `"000123"` distinct from `"123"`. Using an integer type for identifier strings can strip leading zeros and cause wrong matches.

### 4.2. `keyword` Is Case-Sensitive by Default

If two documents are indexed:

~~~json
{"brand": "SonicPro"}
{"brand": "sonicpro"}
~~~

into a `keyword` field `brand` **without a normalizer**, at the term level they are **two distinct values**. `term brand=SonicPro` and `term brand=sonicpro` can return two different groups of documents. When aggregating on `brand`, they produce two separate buckets.

This distinction is often **desirable and useful** for SKUs or case-sensitive codes, though potentially unwanted for brands or inconsistently entered fields.

### 4.3. Normalizer: Standardizing While Keeping One Term

A `normalizer` applies to `keyword`. Unlike an analyzer that produces multiple tokens, a normalizer must emit **a single token**. A custom normalizer can combine:

~~~json
{
  "normalizer": {
    "lower_ascii": {
      "type": "custom",
      "filter": ["lowercase", "asciifolding"]
    }
  }
}
~~~

For example, `SonicPro` becomes `sonicpro`; many accented Latin characters can be folded to ASCII via `asciifolding`. When querying a `keyword` field with a normalizer attached, Elasticsearch also applies matching normalization for lookup.

**Do not attach a normalizer unconditionally to every keyword.** For IDs, serial numbers, case-sensitive codes, or legal names needing exact display/matching, normalization can erase meaningful distinctions. In Vietnamese, stripping diacritics can collapse words with different meanings into the same value; decide based on business requirements.

## 5. Multi-Fields: One String, Multiple Ways to Index

The `title` field needs both keyword search and sorting by full title. Instead of sending two duplicate fields in the document, define **multi-fields**:

~~~json
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      }
    }
  }
}
~~~

Diagram:

~~~mermaid
flowchart TD
    A["Single value _source.title: Wireless Bluetooth Headphones"] --> B["title: text + standard analyzer"]
    A --> C["title.raw: keyword"]
    B --> D["wireless | bluetooth | headphones"]
    C --> E["Wireless Bluetooth Headphones"]
    D --> F["match / match_phrase / BM25"]
    E --> G["term / sort / terms aggregation"]
~~~

With the document:

~~~json
{
  "title": "Wireless Bluetooth Headphones"
}
~~~

you can query:

~~~json
{
  "query": {
    "match": {
      "title": "bluetooth"
    }
  }
}
~~~

or:

~~~json
{
  "query": {
    "term": {
      "title.raw": "Wireless Bluetooth Headphones"
    }
  }
}
~~~

**`title.raw` is a subfield in the mapping; it is not a new `title.raw` object inside `_source`.** Normally, getting the document still returns `"title": "Wireless Bluetooth Headphones"` once. Multi-fields create additional indexing structures with storage/ingest overhead, without forcing the application to duplicate values in business JSON.

The name `raw` is merely a convention. You can use `title.keyword`, `title.exact`, or another team convention. Never assume every `text` field in every index automatically has `.keyword`; inspect the actual mapping.

### 5.1. `ignore_above` on a Keyword Subfield

In the example, `ignore_above: 256` means string values exceeding the threshold will **not be indexed into `title.raw`**. They can still exist in `_source.title` and be found via the `text` field `title`.

Consequences:

- A `term` query on `title.raw` may not find titles longer than the threshold.
- Sorting/aggregating on `title.raw` may treat such documents as **missing the subfield value**.
- Do not confuse skipping the keyword subfield with rejecting the entire document or truncating `_source.title`.

Pick thresholds from real data; short thresholds may suit short identifiers, whereas long document names require evaluating limits and costs. Exact behavior also depends on index type, version, and `_source` configuration.

### 5.2. Do Not Use `fielddata=true` Just to Fix Aggregation Errors

On `text`, `terms` aggregations and direct sorting are normally rejected because **`fielddata` is disabled by default**. `fielddata` can be enabled in specialized cases, but it loads query-time data into **JVM heap**, risking higher memory usage and latency. Moreover, aggregating directly on `text` groups by **analyzed tokens**, not by full product names.

For grouping and sorting by whole strings, prefer:

~~~text
title       -> text     -> match / match_phrase
title.raw   -> keyword  -> sort / terms aggregation
brand       -> keyword  -> exact filter / terms aggregation
brand.ci    -> keyword + normalizer -> case-insensitive filter/aggregation
~~~

In newer Elasticsearch versions, `text` has a `doc_values` option for retrieval/ES|QL; that **does not turn `text` into a standard sort/aggregation field**. Always verify against the actual API and version.

## 6. Hands-On REST API With Products

This lab uses a **test index**, requiring no cluster changes or deletion of application data. Examples use Bash + `curl`. On Windows PowerShell, adapt environment variable syntax or run inside WSL/Git Bash. In Elastic Cloud Serverless, certain index options and admin permissions may be restricted by the service; `text`/`keyword` principles still apply, though supported APIs should be checked.

Prepare the HTTPS endpoint and API key:

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_text_keyword_003"
~~~

These are placeholders. Never commit API keys, embed keys in code, store them in logs, or share real credentials. Use an account with only the permissions needed for the lab index.

### Step 1. Create Mapping With `text`, `keyword`, and Normalizer

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "analysis": {
        "normalizer": {
          "lower_ascii": {
            "type": "custom",
            "filter": ["lowercase", "asciifolding"]
          }
        }
      }
    },
    "mappings": {
      "properties": {
        "title": {
          "type": "text",
          "analyzer": "standard",
          "fields": {
            "raw": {
              "type": "keyword",
              "ignore_above": 256
            }
          }
        },
        "brand": {
          "type": "keyword",
          "fields": {
            "ci": {
              "type": "keyword",
              "normalizer": "lower_ascii"
            }
          }
        },
        "sku":       { "type": "keyword" },
        "category":  { "type": "keyword" },
        "available": { "type": "boolean" },
        "price":     { "type": "long" }
      }
    }
  }'
~~~

Mapping breakdown:

| Field | Type | Role |
|---|---|---|
| `title` | `text` with `standard` | Word/phrase search |
| `title.raw` | `keyword` | Intact title for sort/filter/aggregation |
| `brand` | Default `keyword` | Case-sensitive brand matching |
| `brand.ci` | `keyword` with `lower_ascii` | Normalized brand for filtering or grouping |
| `sku` | `keyword` | Intact SKU code |
| `category` | `keyword` | Category filter |
| `available` | `boolean` | Availability filter |
| `price` | `long` | Price ranges, numeric sorting |

Running `PUT /{index}` when the index already exists will not automatically replace its mapping. If `lab_text_keyword_003` already exists, check the owner and pick another lab name; **do not delete an existing index just to re-run the example**.

### Step 2. Use the Analyze API to Inspect Tokens

Check the `standard` analyzer assigned to `title`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "field": "title",
    "text": "Wireless Bluetooth Headphones"
  }'
~~~

Observe the `tokens` array in the JSON response. With `standard`, expected `token` values:

~~~json
["wireless", "bluetooth", "headphones"]
~~~

This is an **abbreviated token list** for learning; the actual response contains objects with `token`, `start_offset`, `end_offset`, `type`, and `position`.

To see whole-string preservation, use the built-in `keyword` analyzer:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "analyzer": "keyword",
    "text": "Wireless Bluetooth Headphones"
  }'
~~~

The abbreviated result has only **one token**:

~~~json
["Wireless Bluetooth Headphones"]
~~~

The `keyword` **analyzer** in this example is a tool illustrating non-splitting, whereas a `keyword` mapping uses the keyword field mechanism with an optional `normalizer`.

Test the `normalizer` defined in settings:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "normalizer": "lower_ascii",
    "text": "SonicPro"
  }'
~~~

Abbreviated result:

~~~json
["sonicpro"]
~~~

Compare `standard` **splitting words**, `keyword` analyzer **preserving the string**, and normalizer `lower_ascii` **normalizing while keeping one value**.

### Step 3. Write Three Documents With Different Casing

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/1?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Wireless Bluetooth Headphones",
    "brand": "SonicPro",
    "sku": "SP-001",
    "category": "audio",
    "available": true,
    "price": 1290000
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/2?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Bluetooth Speaker Mini",
    "brand": "sonicpro",
    "sku": "SP-002",
    "category": "audio",
    "available": true,
    "price": 890000
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/3?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Noise Cancelling Headphones",
    "brand": "Acme",
    "sku": "AC-001",
    "category": "audio",
    "available": true,
    "price": 1790000
  }'
~~~

These requests intentionally use `refresh=false` to avoid forcing refresh per document. Before running searches, trigger a refresh **only on the lab index**:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_refresh" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_count?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

When all three PUTs and the refresh succeed, `_count` is expected to be **3**. If different, check write responses, index name, and mapping errors before proceeding.

### Step 4. `match` on `text`: Searching by Term

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title": "BLUETOOTH"
      }
    },
    "_source": ["title", "brand", "sku"]
  }'
~~~

Even though the user typed **`BLUETOOTH`** in uppercase, the `standard` analyzer lowercases the query to `bluetooth` and matches the lowercased terms indexed earlier. Expect **ID 1 and ID 2**. Ordering and `_score` values may differ; do not depend on specific scores in a small example.

Try matching two terms at once:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "match": {
        "title": {
          "query": "WIRELESS headphones",
          "operator": "and"
        }
      }
    }
  }'
~~~

Expect only **ID 1**, because ID 3 contains `headphones` but not `wireless`. This matches **terms**; they do not have to be adjacent.

### Step 5. `term` on `keyword`: Exact Whole-String Matching

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": {
        "title.raw": "Wireless Bluetooth Headphones"
      }
    }
  }'
~~~

Expect only **ID 1**. Standalone `"Wireless"` or `"Bluetooth"` **will not match** `title.raw` via `term`, since that subfield stores the entire title as a single term.

Cross-check further:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": {
        "sku": "SP-001"
      }
    }
  }'
~~~

Expect only **ID 1**. This demonstrates that `keyword` fits exact IDs/codes.

### Step 6. Pitfall: `term` on `text` and Uppercase

Intentionally try `term` on `title`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": {
        "title": "Bluetooth"
      }
    }
  }'
~~~

Expect **0 hits** with the current mapping, because `term` does not lowercase the query in this case, whereas the index holds `bluetooth`.

If replaced with `"bluetooth"`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": {
        "title": "bluetooth"
      }
    }
  }'
~~~

it can match **ID 1 and ID 2**, because **`bluetooth` is indeed an indexed term**.

**Exact conclusion:** `term` on `text` is not "always 0 hits," yet it is **highly error-prone** when applications pass natural-language queries expecting text analysis. Use `match` for full-text and `term` for intact values on `keyword`.

### Step 7. Comparing Aggregations on `keyword` vs. Normalized `keyword`

Count products by brand with `brand` **preserving case**:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 0,
    "aggs": {
      "brands_exact": {
        "terms": {
          "field": "brand",
          "size": 10
        }
      }
    }
  }'
~~~

Conceptual buckets:

~~~json
[
  { "key": "Acme", "doc_count": 1 },
  { "key": "SonicPro", "doc_count": 1 },
  { "key": "sonicpro", "doc_count": 1 }
]
~~~

With `brand.ci` **having a normalizer**:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 0,
    "aggs": {
      "brands_normalized": {
        "terms": {
          "field": "brand.ci",
          "size": 10
        }
      }
    }
  }'
~~~

Expected buckets:

~~~json
[
  { "key": "sonicpro", "doc_count": 2 },
  { "key": "acme", "doc_count": 1 }
]
~~~

**Bucket ordering** depends on document counts and tie-breaking sort rules of `terms` aggregations, so the JSON lists above illustrate **values and counts**, not mandatory order. `_source.brand` of ID 1 remains `"SonicPro"` under standard `_source` storage.

### Step 8. Sorting by Keyword Subfield

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": { "match_all": {} },
    "sort": [
      { "title.raw": "asc" }
    ],
    "_source": ["title", "sku"],
    "size": 10
  }'
~~~

This sorts by the **full value of `title.raw`**, not by per-token relevance. If you want **relevance** ranking, do not specify sorting by `title.raw` and still expect `_score` ordering to take priority. For case-insensitive collation/comparison, design a `keyword` subfield with a suitable normalizer.

Trying to sort directly on `title` typically produces a `fielddata is disabled` error under this configuration. The right fix for sorting by whole string is **`title.raw`**, not arbitrarily enabling fielddata.

### Step 9. Combining `text` Search and `keyword` Filters

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "bool": {
        "must": [
          { "match": { "title": "bluetooth" } }
        ],
        "filter": [
          { "term": { "category": "audio" } },
          { "term": { "available": true } }
        ]
      }
    },
    "size": 10,
    "aggs": {
      "by_brand": {
        "terms": { "field": "brand.ci", "size": 10 }
      }
    }
  }'
~~~

Expected:

- **ID 1 and ID 2** match `match title=bluetooth`.
- `category=audio` and `available=true` sit in **filter context**, contributing nothing to the full-text query's `_score`.
- Aggregation `by_brand` has bucket `sonicpro` with **`doc_count=2`**.
- This is the classic Query DSL pattern for e-commerce applications: **full-text search + exact filters + label aggregation**.

### Step 10. Inspect Mapping and Field Capabilities

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_mapping?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_field_caps?fields=title,title.raw,brand,brand.ci,sku&pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

`_field_caps` inspects **field types**, `searchable`, and `aggregatable` capabilities across the index/mapping. When a query fails, **check the actual mapping** instead of assuming a field is keyword just because its name looks like a code or label.

### Step 11. Clean Up Lab Index

Once sure `lab_text_keyword_003` was created by you and its data is no longer needed:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

`DELETE /{index}` deletes the **entire index**, not just three documents. Do not run it if the index name was changed to data currently in use.

## 7. Interpreting Results: Why Picking the Wrong Field Gives Wrong Answers

Expected table for **exactly three documents** and the lab mapping:

| Question | Field + Query DSL | Expected Result |
|---|---|---|
| Title contains Bluetooth? | `match title="BLUETOOTH"` | ID 1, 2 |
| Contains both terms wireless and headphones? | `match title`, `operator=and` | ID 1 |
| Exact full title equals "Wireless Bluetooth Headphones"? | `term title.raw` | ID 1 |
| Find exact code SP-001? | `term sku="SP-001"` | ID 1 |
| Use `term title="Bluetooth"`? | Unanalyzed term query with uppercase | 0 hits |
| Use `term title="bluetooth"`? | Matches indexed term | ID 1, 2 |
| Count brands by original value | `terms agg brand` | SonicPro:1; sonicpro:1; Acme:1 |
| Count brands case-insensitively | `terms agg brand.ci` | sonicpro:2; acme:1 |
| Sort by full title | `sort title.raw asc` | String order of full titles |
| Filter category while scoring title relevance | `bool.must match title` + `bool.filter term category` | Filtered hits; score driven mainly by text query |

If the response differs, check in order: PUT statuses, `_count`, refresh activity, index name, mapping, analyzer, token list, and filters. Never conclude "Elasticsearch searched wrong" before verifying field types and query context.

## 8. Crucial Mapping Pitfalls

### 8.1. Dynamic Mapping Does Not Replace Schema Design

When mapping is omitted, Elasticsearch uses **dynamic mapping** to detect new fields. In many common configurations, a string may generate a `text` field with a `keyword` subfield, but **do not rely on this across all versions, index modes, and templates**.

For instance, an index with an existing template declaring `status` as `text` will cause errors or unintended behavior if the application runs a `terms` aggregation on `status`. Define explicit schemas for key business fields from the start.

Dynamic mapping can also lead to **mapping explosion** if documents continuously introduce new field names; large field counts impact memory, operations, and index management.

### 8.2. Do Not Arbitrarily Change `text` to `keyword` on a Populated Field

A field already mapped as `text` generally **cannot be changed directly** to `keyword` via the Update Mapping API. Safe steps when a primary type change is needed:

1. Identify the old field, dependent APIs/queries, and desired new mapping.
2. Create a destination index with the right mapping (including analyzers/normalizers).
3. Use `_reindex` or a suitable ingestion pipeline.
4. Compare document counts, search quality, and filter/sort/aggregation results.
5. Switch aliases or endpoints per cutover plan; keep a rollback option if needed.

**Lighter-weight case:** you can add a new **multi-field** to an existing field's mapping when supported. However, **existing documents do not automatically receive indexed data for the new subfield**; run `_update_by_query` or reindex as appropriate to populate values. Creating a subfield does not automatically rewrite historical data.

### 8.3. `_source` and Terms Are Not the Same

`_source` is the stored/restored document representation per index configuration; a term is Lucene's lookup unit. Seeing `"SonicPro"` in `_source.brand` does not guarantee `term brand.ci="SonicPro"` will match uppercase or yield a `SonicPro` bucket; `brand.ci` has a normalizer altering the indexed value.

Similarly, you cannot look at `_source.title` and guess every token. Use **`_analyze`** with the actual field analyzer.

### 8.4. `keyword` Does Not Suit Every Fuzzy/Full-Text Style

Query DSL options like `prefix`, `wildcard`, or `regexp` can apply to keyword in permitted cases, though performance and support depend on configuration. Matching arbitrary substrings in long strings, keystroke suggestions, or typo tolerance **should not** be solved solely by firing wildcards at every keyword field.

For autocomplete requirements, consider dedicated structures like n-grams, `search_as_you_type`, completion suggester, or a secondary index, after benchmarking on a real workload.

### 8.5. `keyword` and Security

A `keyword` field `tenant_id` can filter accurately by tenant, yet **Query DSL filtering does not replace authorization**. Applications must verify the caller's tenant, control index/role access, and never let users drop filters to view another tenant's documents.

## 9. Testing Search Quality and Performance

To compare schemas in a real environment, build a representative sample document set and query suite:

| Check | Goal | Measurement |
|---|---|---|
| Word search | `text` returns relevant documents | Precision/recall or manual relevance evaluation |
| Phrase search | `match_phrase` respects term positions | True/false hit counts |
| Code lookup | `keyword` preserves characters and leading zeros | Exact match accuracy |
| Category/brand filter | Does not select wrong values | Correctness and latency |
| Brand aggregation | Does not fragment buckets by casing | Bucket count, `doc_count` |
| Title sorting | Uses keyword subfield with appropriate order | Check ordering, missing values |
| Resources | Cost of multi-fields | Index size, indexing throughput, heap, query latency |

Enabling an extra `keyword` subfield increases index size and write work. In return, sorting and terms aggregations use proper structures. Conversely, enabling `fielddata` on `text` as a "quick fix" can create unwanted heap pressure and group by individual tokens.

In systems combining **full-text and vector search**, `text` still handles lexical queries, `keyword` typically handles metadata filters, while embeddings use `dense_vector` or version-appropriate vector fields. Do not store embeddings inside `text` or `keyword` expecting automatic kNN capabilities.

## 10. Tips for Java and Spring Data Elasticsearch

When writing Java/Spring Boot applications, a common mistake is guessing the Elasticsearch mapping from Java field types. **Java's `String` type does not decide whether an Elasticsearch field is `text` or `keyword`.** That is determined by mappings/index templates and indexing configuration.

For example, a business DTO has:

~~~java
public record ProductDocument(
    String title,
    String brand,
    String sku,
    String category,
    boolean available,
    long price
) {}
~~~

`title`, `brand`, `sku`, and `category` are all `String` in Java, yet they have different query requirements. The index/schema management layer must set `title` as `text` with a `keyword` subfield, and `brand`, `sku`, `category` as `keyword` per business decisions.

When using **Spring Data Elasticsearch**, you can define mappings via annotations or manage mappings explicitly via API/schema deployment. Check annotations and client APIs against your **actual Spring Data Elasticsearch version**; before running the app, verify `GET /{index}/_mapping` output. Do not assume the mapping is right just because the code compiles.

A product search repository should express requirements clearly:

~~~text
searchProducts(text, category, brand, page)
  -> match title [text]
  -> term  category [keyword]
  -> term  brand.ci [normalized keyword] if case-insensitive requested
  -> sort  title.raw [keyword] if sorting by title
~~~

Separating query fields clearly simplifies maintenance when changing analyzers or adding filters. For schema migrations, keep index versions/aliases and reindex plans separate from controller logic.

## 11. Self-Check Questions and Exercises

1. Why does the string `Wireless Bluetooth Headphones` produce multiple terms in `text` but only one term in a default `keyword`?
2. What is the difference between an **`analyzer`** and a **`normalizer`**? Give an example needing `lowercase` and an example where uppercase must strictly be preserved.
3. `term title="Bluetooth"` returned 0 hits, while `term title="bluetooth"` returned 2 hits in the lab. What does this say about index-time vs. query-time analysis?
4. When you need both keyword search and sorting by full name on products, how would you design the mapping for `title`?
5. Why is a direct `terms` aggregation on `text` usually unreasonable, even when `fielddata` can be enabled?
6. Two documents have `brand="SonicPro"` and `brand="sonicpro"`. Which field type would you choose to separate them into two buckets, and which to merge them?
7. With `title.raw` having `ignore_above:256`, can a document with a title longer than the threshold still be found on `title`? Why might an aggregation on `title.raw` miss that document?
8. A system already has millions of documents with `status` mapped as `text`; the team wants to switch it to `keyword`. Why is merely modifying the existing mapping usually insufficient? Outline a migration plan.
9. Write a Query DSL combining `match title`, `term category`, `range price`, and `terms` aggregation on `brand.ci`. Explain which parts contribute to relevance and which only filter.
10. Why does choosing `keyword` for `tenant_id` not automatically guarantee users only see data from their own tenant?

## 12. Mapping Selection Checklist

- [ ] Know whether a field is **content searched by words/phrases** or an **intact business value**.
- [ ] Use `text` for full-text; choose an analyzer suited to the language and data.
- [ ] Use `keyword` for codes, labels, exact filters, terms aggregations, and sorting.
- [ ] Use **multi-fields** if the same string needs both full-text search and exact/sort/aggregation.
- [ ] Explicitly decide whether or not to attach a **normalizer** for fields needing case/diacritic normalization.
- [ ] Check `ignore_above` and its impact on long values.
- [ ] Do not arbitrarily enable `fielddata` on `text` as a substitute for a `keyword` subfield.
- [ ] Verify `_mapping`, `_analyze`, `_field_caps`, and actual Query DSL results.
- [ ] Have a **`reindex`/`update_by_query`** strategy if mappings change on a populated index.
- [ ] Evaluate Vietnamese data, synonyms, missing values, and real access queries.
- [ ] Ensure schemas are declared consistently between Elasticsearch and the Java/Spring Data app.

## 13. Official References

- [Elasticsearch — Text field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/text): text, analyzers, fielddata, and sort/aggregation limitations.
- [Elasticsearch — Keyword type family](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword): keyword fields, normalizers, `ignore_above`, and doc values.
- [Elasticsearch — Multi-fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/multi-fields): using one value with multiple indexing methods; notes on adding subfields to populated indices.
- [Elasticsearch — Normalizers](https://www.elastic.co/docs/reference/text-analysis/normalizers): configuring single-token keyword normalization.
- [Elasticsearch — Standard analyzer](https://www.elastic.co/docs/reference/text-analysis/analysis-standard-analyzer): tokenizer and lowercase behavior of the default analyzer.
- [Elasticsearch — Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze): inspecting tokens by analyzer/normalizer.
- [Elasticsearch — Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query): full-text query, `operator`, and analysis.
- [Elasticsearch — Term query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-term-query): exact term query and caveats for text fields.
- [Elasticsearch — Manage mapping](https://www.elastic.co/docs/manage-data/data-store/mapping): mapping design, field-type modification limits, and mapping explosion risks.

**Takeaway:** `text` analyzes strings into terms for content search and relevance. `keyword` preserves the whole value as one term for exact matching, sorting, and grouping; a `normalizer` can standardize it without splitting words. When one value requires both behaviors, declare **multi-fields**, query the exact field name, and verify using `_analyze`, `_mapping`, and real search outputs.
