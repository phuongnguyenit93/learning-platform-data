# Synonym, synonym_graph, and Managing Synonym Sets

## 1. Why Does Elasticsearch Need Synonyms in Search?

A store has a document titled **"Máy tính xách tay văn phòng"**, yet a user types **"laptop"**. Another customer types "tai nghe BT" while the product name is "Tai nghe Bluetooth". If an analyzer only tokenizes, lowercases, or folds diacritics, lexically different terms still fail to match. Consequently, the system misses relevant documents even though user and merchant are referring to the exact same product type.

A **synonym** is a rule instructing an analyzer to map or expand one phrasing to other phrasings. It handles abbreviations, domain terminology, spelling variants, and multi-word phrases. In Elasticsearch, these rules are typically executed via a **token filter** during text analysis.

Example in a computer catalog context:

| User Input | Phrasing in Document | Rule That Could Be Declared |
|---|---|---|
| `laptop` | `máy tính xách tay` | `laptop, may tinh xach tay` |
| `tai nghe bt` | `tai nghe bluetooth` | `tai nghe bt, tai nghe bluetooth` |
| `smartphone` | `điện thoại thông minh` | `smartphone, dien thoai thong minh` |
| `pc` | `personal computer` | `pc, personal computer` |

These rules are **domain-dependent**. For instance, "pc" can carry different meanings outside computers; "điện thoại" and "smartphone" are not always interchangeable. Do not treat a synonym list as a universal language dictionary safe to apply verbatim to every application.

This lesson belongs to the **Text Analysis** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module. Its concepts connect directly to mappings, analyzers, Query DSL, relevance scoring, and search features in Java/Spring Data Elasticsearch applications. Synonyms also carry operational impact because rule sets often need updates without service disruption.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between the `synonym` and `synonym_graph` token filters.
2. Distinguish single-token vs. multi-token synonyms, and bidirectional vs. directional rules.
3. Choose **search-time** or **index-time** synonym expansion based on requirements.
4. Create and update synonym sets via Elasticsearch APIs, or manage them via files and reload search analyzers.
5. Configure analyzers with the right token filter ordering, and verify with `_analyze` and Query DSL.
6. Manage relevance quality, synonym versioning, rule errors, and operational risks.

## 2. Where Do Synonyms Fit in the Text Analysis Pipeline?

Elasticsearch processes text with an **analyzer**, typically composed of:

1. **Character filters (optional):** transform the character string before tokenization.
2. **Tokenizer:** splits text into tokens.
3. **Token filters:** normalize or transform the token stream, e.g. `lowercase`, `asciifolding`, `stop`, and `synonym_graph`.

```text
                Input string
                       |
                char filters
                       |
                  tokenizer
                       |
                  lowercase
                       |
                 asciifolding
                       |
                 synonym_graph
                       |
           Token stream / token graph
                       |
          Query DSL consumes tokens
```

For example, given `"Máy tính xách tay"`, an analyzer using `standard`, `lowercase`, and `asciifolding` produces unaccented tokens `may`, `tinh`, `xach`, `tay`. With the rule `laptop, may tinh xach tay`, a search-time synonym analyzer can interpret `laptop` as matching a **multi-token path**. This is critical for phrase queries.

`settings.analysis.filter` declares token filters; `settings.analysis.analyzer` combines them into analyzers; `mappings.properties.<field>` assigns analyzers per field.

Not all query types invoke analyzers. `match` and `match_phrase` on `text` fields analyze the query string, whereas `term` does not analyze values the way `match` does. Therefore, adding synonyms does not make `term` queries or `keyword` filters recognize variants automatically.

## 3. Distinguishing `synonym` and `synonym_graph`

Elasticsearch provides two related token filters:

| Criterion | `synonym` | `synonym_graph` |
|---|---|---|
| Purpose | Processes synonym rules in a linear token stream | Processes synonyms and **multi-token phrases** using a token graph |
| One word ↔ one word | Supported | Supported |
| One word ↔ multiple words | Configurable, but limited in representing token structure | Designed to represent multi-token paths accurately |
| Recommended placement | Can be used at index time, or corresponding search cases | **Recommended in the search analyzer** |
| Accuracy with phrase queries | May fail to preserve full positional relationships of multi-word phrases | Preserves multiple paths and token spans to support phrase queries |
| When rules change frequently | Prefer search time to avoid reindexing | Usually the preferred choice for search-time synonyms |

**Key distinction:** `synonym_graph` produces a **token graph**, where one expression can span multiple tokens equivalent to another expression. Elasticsearch can leverage graph information when constructing queries. `synonym_graph` is designed for **search time**; when intentionally applying synonyms at index time, Elasticsearch documentation recommends `synonym`.

Example rule:

```text
laptop, may tinh xach tay
```

A query for `laptop` can expand into paths:

```text
       +-------- laptop ---------+
START -+                         +-> END
       +-- may -- tinh -- xach -- tay --+
```

This is a conceptual diagram, **not an exact snapshot of token output** from a specific Elasticsearch version. Fields such as `position` and `positionLength` describe the graph. When using multi-word synonyms, looking only at a flat list of token strings can cause you to miss position and phrase-matching bugs.

### Does Using `synonym_graph` Guarantee Every Query Handles Phrases Properly?

No. Graph behavior also depends on the **query type**, the analyzer actually used at query time, filters before/after the synonym filter, and how Elasticsearch rewrites the query. For instance, `match_phrase` can use valid token paths, while `term` on a `keyword` field still matches verbatim strings. Always test the exact queries users run rather than stopping once `_analyze` emits multiple tokens.

## 4. Synonym Rule Syntax

Elasticsearch supports multiple rule formats, most commonly **Solr format**; some setups also use **WordNet format**. For product catalogs and most business apps, Solr format is generally easier to manage and review.

### 4.1. Equivalent Synonyms: Interchangeable Expressions

Equivalent expressions are separated by commas:

```text
laptop, may tinh xach tay
pc, personal computer
tai nghe bt, tai nghe bluetooth
```

With `expand: true` (the typical default), equivalence rules expand mutually among members of the group. That gives queries using any phrasing a chance to match the others.

However, bidirectional expansion can reduce **precision** if two concepts are merely similar rather than true synonyms. For example, do not merge `laptop`, `computer`, and `server` into one equivalence group simply because all are computing hardware.

### 4.2. Explicit Synonyms: Directional Replacement

The arrow `=>` expresses a directional mapping:

```text
notebook pc => laptop
dien thoai di dong => dien thoai
tai nghe bt => tai nghe bluetooth
```

`notebook pc => laptop` states that the left-hand phrase maps to the right-hand phrase per filter semantics. **The reverse direction is not implied.** If you need both directions, design an explicit rule or equivalence group.

Directional rules are particularly useful for:

- Mapping abbreviations or common misspellings to canonical terms.
- Keeping specific brands, models, or codes from expanding too broadly.
- Controlling which queries expand in order to curb false positives.

### 4.3. `expand`, `lenient`, and Rule Formatting

| Property | Practical Meaning |
|---|---|
| `expand: true` | Expands equivalence groups across all members. |
| `expand: false` | Picks the first item as the canonical representation for an equivalence group; useful for canonicalization, though it changes query behavior. |
| `lenient: true` | Skips unparseable rules instead of failing loading; can silently ignore critical rules. |
| `lenient: false` | Fails on invalid rules per parser semantics; suited for strict validation. |

The default of `lenient` depends on `updateable` and Elasticsearch version; declare it explicitly when predictable behavior is required. In workflows that validate rules before publishing, catching errors early is usually preferable to silently dropping rules.

Never chain multiple `=>` mappings on a single invalid rule line such as `a => b => c`. For large dictionaries, manage each rule with a **stable ID**, an owner, and accompanying test cases.

## 5. Search-Time Synonyms vs. Index-Time Synonyms

Deciding when synonyms apply determines updatability and the semantics of indexed data.

### 5.1. Index-Time: Expanding When Writing Documents

```text
Source: "Laptop học tập"
   |
Index analyzer + synonym
   |
Lucene index stores expanded/normalized tokens
   |
Search analyzer analyzes query
```

Advantages can include simpler queries for certain synonym types without query-time expansion. However, it comes with significant trade-offs:

- Token expansion increases index footprint and can complicate scoring.
- Updating rules **does not modify tokens on already-indexed documents**.
- To bring existing data in line with new rules, you generally must **reindex** or re-ingest documents.
- For multi-token synonyms, index-time `synonym` does not preserve full graph structures the way `synonym_graph` does in a search analyzer.

It is rarely the default choice for business dictionaries that evolve continuously.

### 5.2. Search-Time: Expanding During Query Analysis

```text
Index document:
  title = "Máy tính xách tay"
       |
  basic index analyzer
       |
  tokens: may, tinh, xach, tay

Search:
  query = "laptop"
       |
  search analyzer + synonym_graph
       |
  graph with branches "laptop" / "may tinh xach tay"
       |
  Query DSL searches indexed tokens
```

Search-time synonyms are usually a better fit when:

1. Synonym sets are refined regularly from search logs, new products, or industry terms.
2. Multi-word phrases need support.
3. You want to update rules **without reindexing all documents**.
4. Different fields or queries in the same index need distinct synonym strategies.

The downside is that queries can expand into many branches, increasing analysis, query-rewrite, and CPU overhead or skewing relevance. Cap expansions and benchmark p95/p99 latency rather than piling on rules blindly to chase recall.

### Decision Matrix

| Scenario | Usually Suitable Choice | Reason |
|---|---|---|
| Abbreviations and multi-word phrases in search box | `synonym_graph` in search analyzer | Preserves graph info and is easy to update. |
| Dictionary updated weekly | Managed synonym set + search analyzer | Updates without reindexing stored data. |
| Immutable dictionary with specialized index-time needs | `synonym` in index analyzer after evaluation | Accepts reindexing cost on rule changes. |
| Exact filters on SKU, ID, category | `keyword`/`term`, no arbitrary synonym expansion | Prevents false matches on codes and structured values. |
| Semantic similarity beyond fixed terminology rules | Vector/semantic search or hybrid search | Synonym rules cannot capture arbitrary intent and context. |

## 6. Three Ways to Manage Rule Sources

Elasticsearch can load rules from **inline definitions**, **files**, or the **Synonyms Management API**.

| Approach | Example Config | Pros | Cons |
|---|---|---|---|
| Inline | `"synonyms": ["pc, personal computer"]` | Quick for labs/POCs | Rules coupled to analyzer config; hard to manage large updates. |
| File | `"synonyms_path": "analysis/catalog.txt"` | Can manage files via deployment pipelines | Must distribute file to every node and reload search analyzers; depends on cloud setup. |
| Synonym Set API | `"synonyms_set": "catalog-vi"` | Manage via API/Kibana; updates reload referencing search analyzers automatically | Depends on version, cluster permissions, and synonym set state. |

### 6.1. Inline Rules

Simple filter declaration example:

```json
{
  "analysis": {
    "filter": {
      "catalog_synonyms": {
        "type": "synonym_graph",
        "synonyms": [
          "laptop, may tinh xach tay",
          "tai nghe bt, tai nghe bluetooth"
        ]
      }
    }
  }
}
```

This is a `settings.analysis` fragment inside an index configuration, not a standalone REST request. Suitable for learning, testing, or tiny, rarely changing rule sets.

### 6.2. File-Based Rules

Example file path relative to Elasticsearch's config directory on data nodes:

```text
analysis/catalog-synonyms.txt
```

File contents:

```text
laptop, may tinh xach tay
tai nghe bt, tai nghe bluetooth
smartphone, dien thoai thong minh
```

And filter configuration:

```json
{
  "type": "synonym_graph",
  "synonyms_path": "analysis/catalog-synonyms.txt",
  "updateable": true
}
```

The file must exist on **all relevant data nodes**, including nodes that may receive shards after relocation. After editing the file, reload search analyzers as shown in section 10. Never assume changing the file on one node updates the entire cluster automatically.

### 6.3. Synonym Set API

Since Elasticsearch 8.10, the Synonyms Management API lets you create and edit rule sets; check exact capabilities and limits for your deployment version. On modern Elasticsearch versions, this is usually the most convenient option for search-time synonyms.

Administrative accounts need the `manage_search_synonyms` cluster privilege. Normal application search accounts do not need—and usually should not hold—permission to modify synonyms.

**Mandatory order in labs using managed sets:** create the synonym set **first**, then create the index/analyzer referencing it. Referencing a missing set can leave an index in a broken or non-functional creation state requiring separate recovery.

## 7. REST Hands-On: Creating a Synonym Set and Search Analyzer

This example illustrates a Vietnamese catalog. Run in Kibana Dev Tools on a test cluster supporting the Synonyms API (Elasticsearch 8.10+). Dedicated names `catalog-synonym-lab` and `catalog-vi-synonyms-lab` avoid colliding with existing resources.

### Step 1 — Create a Managed Synonym Set

```http
PUT /_synonyms/catalog-vi-synonyms-lab
{
  "synonyms_set": [
    {
      "id": "computer-laptop",
      "synonyms": "laptop, may tinh xach tay"
    },
    {
      "id": "headphone-bluetooth",
      "synonyms": "tai nghe bt, tai nghe bluetooth"
    },
    {
      "id": "smartphone",
      "synonyms": "smartphone, dien thoai thong minh"
    }
  ]
}
```

The rules are written without diacritics for clarity, and the analyzer below places `asciifolding` **before** the synonym filter. In production, you can store accented rules if the rule-analysis and query-analysis pipelines are designed and tested accordingly.

When rerunning `PUT /_synonyms/<set-id>` to update a set, note that current API semantics replace the entire rule set by default. Do not send just one rule if you intend to keep the others; use the rule-by-ID update API when editing an individual rule.

### Step 2 — Create the Index with Two Different Analyzers

```http
PUT /catalog-synonym-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "filter": {
        "catalog_synonym_graph": {
          "type": "synonym_graph",
          "synonyms_set": "catalog-vi-synonyms-lab",
          "updateable": true,
          "lenient": false
        }
      },
      "analyzer": {
        "catalog_index_analyzer": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        },
        "catalog_search_analyzer": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding",
            "catalog_synonym_graph"
          ]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "title": {
        "type": "text",
        "analyzer": "catalog_index_analyzer",
        "search_analyzer": "catalog_search_analyzer",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "category": {
        "type": "keyword"
      },
      "price_vnd": {
        "type": "long"
      }
    }
  }
}
```

Explanation:

- `catalog_index_analyzer` only tokenizes, lowercases, and folds diacritics. **No synonym expansion at index time.**
- `catalog_search_analyzer` adds `synonym_graph`, expanding expressions at query time.
- `search_analyzer` on `title` selects the default analyzer for most full-text queries on that field.
- `title.raw` handles exact matches/aggregations without synonyms.
- `updateable: true` applies to the filter used **only in the search analyzer**.
- `lenient: false` catches invalid rules during parsing/reloading per its semantics; all lab rules must be valid.
- `number_of_replicas: 0` is solely for a single-node learning environment.

### Step 3 — Verify Each Analyzer with `_analyze`

```http
POST /catalog-synonym-lab/_analyze
{
  "analyzer": "catalog_index_analyzer",
  "text": "laptop"
}

POST /catalog-synonym-lab/_analyze
{
  "analyzer": "catalog_search_analyzer",
  "text": "laptop",
  "explain": true
}
```

Expect the first analyzer to output only `laptop`. The search analyzer is expected to also represent the `may tinh xach tay` path in the synonym graph, with position/length metadata. Inspect the actual response structure rather than assuming a flat list with fixed order.

Test further:

```http
POST /catalog-synonym-lab/_analyze
{
  "analyzer": "catalog_search_analyzer",
  "text": "tai nghe bt"
}

POST /catalog-synonym-lab/_analyze
{
  "analyzer": "catalog_search_analyzer",
  "text": "máy tính xách tay"
}
```

In this configuration, `asciifolding` precedes the synonym graph, so accented input and unaccented rules follow a unified normalization strategy. `_analyze` verifies the pipeline; the next step must verify with Query DSL whether searches actually return the intended hits.

### Step 4 — Index Sample Documents

```http
POST /catalog-synonym-lab/_bulk?refresh=wait_for
{"index":{"_id":"p-1001"}}
{"sku":"LP-1001","title":"Máy tính xách tay văn phòng","category":"computer","price_vnd":14900000}
{"index":{"_id":"p-1002"}}
{"sku":"HP-1002","title":"Tai nghe Bluetooth chống ồn","category":"headphone","price_vnd":1290000}
{"index":{"_id":"p-1003"}}
{"sku":"PH-1003","title":"Điện thoại thông minh màn hình lớn","category":"phone","price_vnd":7990000}
{"index":{"_id":"p-1004"}}
{"sku":"MS-1004","title":"Chuột có dây","category":"accessory","price_vnd":250000}
```

`_bulk` expects **NDJSON**: each action and document is a JSON object on its own line, and the actual payload needs a trailing newline. Inspect `errors` and each `items` entry in the response, because one failed item does not roll back others. `refresh=wait_for` makes successful writes searchable once the request returns.

### Step 5 — Search Using Equivalent Terms

```http
GET /catalog-synonym-lab/_search
{
  "query": {
    "match": {
      "title": "laptop"
    }
  }
}
```

Document `p-1001` ("Máy tính xách tay văn phòng") is the expected hit, even though `"laptop"` never appears in `_source.title`. That works because the query is analyzed by `catalog_search_analyzer` and expands to match the indexed `may tinh xach tay` terms.

Try searching with a multi-token phrase:

```http
GET /catalog-synonym-lab/_search
{
  "query": {
    "match_phrase": {
      "title": "tai nghe bt"
    }
  }
}
```

With `synonym_graph`, the phrase query can match the equivalent `"tai nghe bluetooth"` phrase. Relevance and query construction can vary with analyzers, positions, and version; running the live command and inspecting hits is the final verification.

### Step 6 — Compare Against Exact Matching

```http
GET /catalog-synonym-lab/_search
{
  "query": {
    "term": {
      "title.raw": "laptop"
    }
  }
}
```

Queries on `title.raw` **are not expanded** by `title`'s search synonym analyzer. Since no sample document has the exact title `"laptop"`, this typically returns 0 hits. This is a clean test for separating **full-text query analysis** from **exact keyword filters**.

### Step 7 — Inspect Mappings and Settings

```http
GET /catalog-synonym-lab/_mapping

GET /catalog-synonym-lab/_settings

GET /_synonyms/catalog-vi-synonyms-lab
```

From the responses, verify `search_analyzer`, `synonyms_set` name, and the active rules. Do not assume a filter name is active merely because it appears in settings; confirm which analyzer the field and query point to.

## 8. Token Filter Order Defines Rule Meaning

An analyzer runs filters **in list order**. Elasticsearch also runs filters positioned *before* the synonym filter when parsing the sides of each rule. Thus, placing `lowercase`, `asciifolding`, `stemmer`, `stop`, `ngram`, or `word_delimiter_graph` before or after synonyms genuinely changes results.

### 8.1. `lowercase` and `asciifolding` Before Synonyms

Example:

```json
{
  "filter": [
    "lowercase",
    "asciifolding",
    "catalog_synonym_graph"
  ]
}
```

Advantage: `"Laptop"` normalizes to `laptop`; rules can be written in lowercase; accented Vietnamese words normalize consistently. However, overly strong normalization can merge unrelated words or hurt precision. Evaluate on real query suites.

### 8.2. Stop Words Before or After Synonyms

If `stop` sits **before** the synonym filter, stop words can be stripped even when they are part of a multi-token rule. A rule such as `"state of the art"` can change structure or become invalid when `of` and `the` are removed.

If `stop` sits **after** the synonym filter, tokens emitted by synonym expansion may get stripped afterward, altering query results. With `lenient:false`, invalid rules can break reloads or index opening; with `lenient:true`, rules get silently skipped, unexpectedly reducing recall.

**There is no universal stop/synonym order for all domains.** Inspect `_analyze` and key queries, especially when rules include multi-word phrases or brand names.

### 8.3. Multi-Token Filters and Stacked Position Errors

Token filters such as `ngram`, `word_delimiter_graph`, or `multiplexer` can emit multiple tokens at the same position; when applied before a synonym filter, rule parsing can fail or behave unexpectedly. Do not stack every available filter into one analyzer hoping they compose cleanly.

If you need both synonyms and n-gram/word-delimiter variants, consider **separate fields or subfields with distinct analyzers**, or investigate branching filters like `multiplexer` per your version's docs. Benchmark query quality and index/search overhead for each branch.

## 9. Distinguishing Synonyms from Stemming, Typo Tolerance, and Semantic Search

| Technique | Core Problem Solved | Example |
|---|---|---|
| Lowercase / asciifolding | Case and diacritic differences | `Laptop` ↔ `laptop`; `phím` ↔ `phim` |
| Stemming / lemmatization | Inflected forms of one word | `running` ↔ `run` in English |
| Synonym rules | Different phrasings, abbreviations, equivalent terms | `laptop` ↔ `máy tính xách tay` |
| Fuzzy query | Character typos | `lapotp` close to `laptop` |
| Prefix / edge n-gram | Matching partial words while typing | `lap` suggests `laptop` |
| Vector / semantic search | Similar meaning beyond explicit rules | "portable work computer" close to laptop documents |

Do not create thousands of synonym rules just to fix typos or substitute for semantic search. These techniques can complement each other in a hybrid strategy, while keeping **controlled recall expansion** distinct from **semantic inference**.

## 10. Updating and Reloading Synonyms in Production

### 10.1. Synonym Sets Managed via API

Once the lab index references `catalog-vi-synonyms-lab`, you can update **a single rule** by ID:

```http
PUT /_synonyms/catalog-vi-synonyms-lab/computer-laptop
{
  "synonyms": "laptop, may tinh xach tay, notebook pc"
}
```

With the Synonyms Management API on supported versions, updating a set or rule **automatically reloads referencing search analyzers**. Modern versions provide a `refresh` parameter that defaults to triggering reload before returning, though details vary by version. Check the API response and verify with `_analyze` and searches; never infer query quality solely from an HTTP success status.

When updating **the entire set** via `PUT /_synonyms/catalog-vi-synonyms-lab`, include all rules you wish to keep if your API version replaces the whole set. Stable rule IDs make change reviews and rollbacks much easier.

### 10.2. File-Based Synonyms Require Explicit Reload

With `synonyms_path`, the standard workflow is:

1. Edit and validate file contents in version control.
2. Distribute the exact same file version to **all data nodes**, including nodes eligible to host shards later.
3. Ensure the synonym filter is in a **search analyzer** with `updateable: true`.
4. Call the Reload Search Analyzers API.
5. Clear relevant request caches if needed to avoid stale cached responses.
6. Run `_analyze`, regression queries, and monitor error rates and latency.

```http
POST /catalog-synonym-lab/_reload_search_analyzers

POST /catalog-synonym-lab/_cache/clear?request=true
```

These two commands illustrate **file-based scenarios**; in the managed-set lab above, updates via the Synonyms API reload automatically. Neither command substitutes for properly distributing files across nodes beforehand.

The Reload Search Analyzers API runs on nodes holding shards of the index; counts in the response do not always map 1:1 to primary/replica shards intuitively. Inspect `reload_details` and errors rather than glancing only at shard counts.

### 10.3. Why Is Reindexing Not Needed at Search Time?

When updating only `search_analyzer` rules, existing documents remain indexed under the same `index_analyzer` as before. New queries expand using the updated rules, so **reindexing is not needed solely for search-time synonym changes**.

Conversely, if synonyms were baked into the **index analyzer**, tokens already in Lucene do not automatically update when a file or set changes. Applying new index-time rules to old data requires planning a reindex.

### 10.4. Versioning and Rollback

Track every update as a reviewed change:

```text
synonym-set: catalog-vi
revision: 2026-11-29-r3
owner: search-team
changes:
  - added notebook pc to laptop group
validation:
  - query "laptop" must find laptop products
  - query "notebook pc" must find the same group
  - query "điện thoại" must not expand to laptop
rollout:
  - test -> staging -> canary -> production
rollback:
  - restore previously verified rule revision
```

This is a **process note template**, not an Elasticsearch API request body. If a rollout introduces regressions, restore the validated rules and verify the analyzer afterward. Avoid deleting a synonym set still referenced by live indexes; check dependencies before cleanup.

## 11. Designing High-Quality Synonym Sets

Curating synonyms is a **product and data task**, not just editing JSON:

1. **Gather signals:** search logs, zero-result queries, support tickets, product taxonomy, internal abbreviations.
2. **Define scope:** category, language, country, field type, customer segment, catalog version.
3. **Classify rules:** bidirectional equivalence, canonical directional mapping, brand nicknames, spelling variants.
4. **Avoid false equivalence:** do not merge "loosely related" concepts when doing so pulls in wrong documents.
5. **Write test cases:** each rule needs queries that should match and queries that **must not** match.
6. **Measure before/after:** zero-result rate, recall, precision@k, NDCG/MRR if relevance labels exist, conversion or click-through as appropriate.
7. **Monitor operations:** query latency, expansion branch count, analyzer/reload errors, and search cache stability.

### Before/After Evaluation Template

| Query | Before Update | Expected After Update | Risk to Check |
|---|---|---|---|
| `laptop` | Only docs containing `laptop` token | Also includes "máy tính xách tay" | Does it pull in unrelated laptop accessories? |
| `tai nghe bt` | Possibly few hits | Also includes "tai nghe Bluetooth" | Does it over-expand to Bluetooth speakers? |
| `notebook pc` | Few or zero hits | Laptop group | Are paper notebooks/stationery affected? |
| `smartphone` | Only docs containing `smartphone` | Also includes "điện thoại thông minh" | Does it pollute feature-phone queries? |

More hits do not equal higher quality. Over-expanding queries floods users with less relevant products.

### Handling Multiple Tenants or Domains

Do not dump tenant-specific dictionaries from different tenants into one shared synonym set if terms mean different things across tenants. Separate analyzers/subfields, synonym sets, or indexes per domain and apply tailored search policies. However, more analyzers and sets increase operational complexity, requiring clear versioning and access controls.

## 12. Performance and Scaling Limits

Synonym graphs boost recall at the potential cost of query overhead:

- A query expanding into many phrasings generates larger Boolean/phrase trees.
- Multi-token synonyms create complex graphs, especially when combined with other filters.
- `match_phrase` and scoring queries perform extra work.
- Large dictionaries raise management, testing, reload, and operational costs.
- Rules can shift scores because token counts, term statistics, and rewritten queries change.

Do not cram hundreds of variants into one equivalence group just to "match as much as possible". Cap branching per quality targets and benchmark on real data.

Rule limits per managed set vary across Elasticsearch versions; modern v9 releases document higher default limits than earlier v8 releases. Check API docs for your exact server version before designing massive sets, and split by domain when appropriate.

What to track:

| Metric | Why Monitor |
|---|---|
| Zero-result rate | Are synonyms helping users find documents? |
| Precision@k / NDCG or manual eval | Are newly surfaced hits actually relevant? |
| p50/p95/p99 search latency | Is expansion slowing queries down? |
| Query volume per rule | Is the rule used or just adding maintenance cost? |
| Query profile and slow logs | Which query components consume resources? |
| Reload failures | Are rules failing to parse or nodes out of sync? |
| Rule count and set revision | Can changes be audited and rolled back? |

## 13. Java and Spring Data Elasticsearch Integration

Synonyms are configured **server-side in index settings and mappings**. Neither the Java API Client nor Spring Data Elasticsearch implements synonym logic merely because an app sends a `match` query. The client must target the right **field** and declared analyzer.

### Java API Client: Searching with Synonyms

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;

// client is a configured ElasticsearchClient and Product matches
// _source of catalog-synonym-lab.
SearchResponse<Product> response = client.search(s -> s
        .index("catalog-synonym-lab")
        .size(10)
        .query(q -> q.match(m -> m
            .field("title")
            .query("laptop"))),
    Product.class
);

response.hits().hits().forEach(hit -> {
    System.out.println(hit.id() + " score=" + hit.score());
    System.out.println(hit.source());
});
```

This snippet uses `match` on `title`, which is configured with `search_analyzer: catalog_search_analyzer`. Switching to `term` on `title.raw` would bypass synonym expansion.

### Spring Data Elasticsearch

With Spring Data Elasticsearch, apps use `ElasticsearchOperations` or repositories to run queries. Mapping annotations like `@Field` can express some analyzer references, while synonym sets, managed sets, lifecycles, and admin permissions belong in controlled provisioning/migration pipelines.

Illustrative entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

@Document(indexName = "catalog-synonym-lab", createIndex = false)
public class Product {
    @Id
    private String id;

    @Field(
        type = FieldType.Text,
        analyzer = "catalog_index_analyzer",
        searchAnalyzer = "catalog_search_analyzer"
    )
    private String title;

    // Other fields, constructors, getters, and setters
}
```

The example sets `createIndex = false` because the index and Synonyms API set were provisioned ahead of time via REST. If the app auto-creates the index before the managed synonym set exists, index initialization can fail. Provision sets, analyzers, and indexes in order before starting the application.

In systems using read/write aliases, configure logical alias names in the app; updating synonym sets happens in Elasticsearch, and referencing indexes reload without redeploying Java services.

## 14. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `_analyze` returns only original token | Used index analyzer by mistake, filter missing from search analyzer, or wrong set name | Pass search analyzer to `_analyze`; check settings and mapping. |
| `match` ignores synonyms | Field uses another analyzer or query hits a `keyword` field | Check `search_analyzer`, target field, and active pipeline. |
| `term` does not expand | `term` does not analyze queries like `match` | Use a full-text query or normalize values before exact filtering. |
| Multi-word phrase matches out of order | Used `synonym` or pipeline broke graph structure | Prefer `synonym_graph` at search time; test `_analyze` and `match_phrase`. |
| Index creation fails referencing set | Synonym set does not exist yet | Create set first; follow index recovery steps if left half-created. |
| Reload does not pick up file changes | Node lacks new file, filter lacks `updateable`, placed in index analyzer, or reload API failed | Distribute file to all data nodes; check `reload_details`. |
| Set update succeeded, yet old rules disappeared | Replaced entire set while sending only new rules | Restore full rule set or update individual rules by ID. |
| Rules silently skipped | `lenient:true` or incompatible rules/token filters | Check logs/parsing; test with `lenient:false` in CI/staging. |
| Stop words drop part of a phrase | `stop` placed awkwardly before/after synonym filter | Inspect live tokens and redesign filter ordering. |
| Search gets more hits, yet relevance drops | Over-broad expansion linking non-equivalent terms | Narrow rules, use directional `=>`, measure precision@k. |
| Index-time rules changed, yet old docs unchanged | Tokens were already stored in Lucene | Reindex / re-ingest if index-time changes are truly needed. |

### Repeatable Diagnostic Workflow

1. **Check settings/mappings**: which analyzer is used at index time, and which at search time?
2. **Check loaded rules**: is `GET /_synonyms/<set>` or the deployed file on the right version?
3. **Analyze step by step**: run `_analyze` on the original query, replacement terms, and multi-word phrases.
4. **Test the exact Query DSL**: how do `match`, `match_phrase`, `text` fields, and `keyword` fields behave differently?
5. **Check data/refresh**: were documents indexed successfully and made searchable?
6. **Measure relevance/latency**: look beyond hit existence to rankings and false positives.
7. **Verify rollout**: did the managed set auto-reload cleanly, or did file-based reload complete across all nodes?

## 15. Design Scenario

A search service holds 2 million products across three categories: computers, audio, and phones. Customer support frequently receives complaints about these queries:

- `"laptop"` fails to find titles with `"máy tính xách tay"`;
- `"tai nghe bt"` fails to find `"tai nghe Bluetooth"`;
- `"notebook"` returns paper notebooks when the target is computers;
- after adding synonyms for `"phone"`, many unrelated accessories and products appear.

A possible design approach is:

1. **Scope rules by catalog/domain:** `"notebook"` does not necessarily mean laptop in stationery/office supplies.
2. **Use search-time `synonym_graph`:** handles multi-word phrases and allows updates without reindexing all 2 million documents.
3. **Use directional rules where appropriate:** map unambiguous abbreviations to canonical forms, avoiding bidirectional expansion of ambiguous words.
4. **Apply category filters when business context knows the scope:** do not use a single `"phone"` synonym to fix taxonomy problems.
5. **Test relevance:** build a sample query/hit set and monitor recall, precision, zero-result rate, and p95 latency before and after rollout.
6. **Version and rollback:** update individual rules by ID inside a managed set, with peer review and a negative-case checklist.

This example shows that **synonym quality depends on understanding business semantics**, beyond configuring the token filter syntax correctly.

## 16. Self-Check Questions and Exercises

### Knowledge Questions

1. How do `synonym` and `synonym_graph` differ when encountering multi-token phrases?
2. Why is `synonym_graph` typically placed in `search_analyzer` and kept separate from the index-time analyzer?
3. How does `laptop, may tinh xach tay` differ from `laptop => may tinh xach tay`?
4. In `_search`, why can `match` on `title` use synonyms while `term` on `title.raw` does not?
5. Why does changing only an index-time synonym rule not give already-indexed documents the new tokens?
6. Why can misplacing `stop` or `ngram` relative to a synonym filter cause errors?
7. What are the benefits of a managed synonym set compared to a file? What must be done for file-based rules to reload consistently?
8. A rule increases hit counts by 30% while precision@10 drops. How would you evaluate and adjust the rule?
9. Why must you create the synonym set before creating an index that references `synonyms_set`?
10. How does replacing an entire set differ from updating a single rule by ID in terms of the risk of losing rules?

### Hands-On Exercises

**Exercise 1 — Token analysis:** Run `_analyze` for `laptop`, `máy tính xách tay`, and `tai nghe bt` with the lab's index and search analyzers. Record tokens, positions, and conclusions about synonym paths.

**Exercise 2 — Phrase testing:** Run `match_phrase` with equivalent expressions; try switching one rule to directional form and predict match direction before running.

**Exercise 3 — Controlled update:** Add a rule with its own ID for a new abbreviation via the Synonyms API, verify the analyzer reloaded, and run one positive-case query and one negative-case query.

**Exercise 4 — Performance comparison:** On a representative dataset, compare p95 latency of a search analyzer without synonyms vs. one with synonyms; monitor hit counts, relevance, and CPU/query complexity increases.

**Exercise 5 — Operations:** Describe how to roll back when a bad rule causes many false positives; contrast rollback steps for managed sets vs. file-based rules.

## 17. Official References

- [Synonym token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-synonym-tokenfilter) — rule syntax, `synonym`, and parameters.
- [Synonym graph token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-synonym-graph-tokenfilter) — token graphs, multi-word synonyms, and search-time constraints.
- [Create or update a synonym set](https://www.elastic.co/docs/api/elasticsearch/operation/operation-synonyms-put-synonym) — managing rule sets via API.
- [Create or update a synonym rule](https://www.elastic.co/docs/api/elasticsearch/operation/operation-synonyms-put-synonym-rule) — updating a single rule by ID.
- [Reload search analyzers](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-reload-search-analyzers) — reloading file-based dictionaries when filters support reload.
- [Analyze API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-analyze) — inspecting tokens and pipelines.
- [Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query) — how full-text queries invoke analyzers.

**Key takeaway:** Both `synonym` and `synonym_graph` expand phrasings, but **`synonym_graph` handles multi-word phrases better and is designed for the search analyzer**. For business dictionaries that change regularly, separate the index analyzer from the search analyzer, use managed synonym sets or files with a proper reload workflow, verify token filter ordering, evaluate both recall and precision, and maintain versioned rules with rollback support. A well-crafted synonym set helps Elasticsearch surface the exact documents users expect while keeping relevance, performance, and operational risk under control.
