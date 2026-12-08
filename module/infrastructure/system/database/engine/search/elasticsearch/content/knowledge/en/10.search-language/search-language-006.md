# Domain-Specific Synonyms and the Risk of Over-Expansion

## Learning Objectives

In the **Search Language** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, synonyms are a technique for improving document findability when users and content authors use **different terms for the same concept**. However, if keyword expansion is uncontrolled, the system can return a flood of off-topic results, eroding search trust and increasing Query DSL cost.

After this lesson, you will be able to:

1. Distinguish **true synonyms**, **abbreviations**, and **domain-specific terms** from **broader–narrower**, **related**, and **co-occurring** relationships.
2. Design a synonym list with defined scope, expansion direction, owner, and test suite.
3. Explain why **search-time** synonyms are often more convenient when vocabulary evolves, and use `synonym_graph` to support multi-token synonyms.
4. Configure two search analyzers on the same index: one **controlled** analyzer and one **overly broad** analyzer; compare `_analyze` and `_search` results.
5. Analyze impacts on **recall**, **precision**, `_score` ranking, latency, and user experience.
6. Propose governance, regression testing, and safe synonym rollout processes for production systems, including Java/Spring Data Elasticsearch applications.

This lesson assumes familiarity with `text` and `keyword` fields, mappings, tokenizers, and analyzers. Examples use the Elasticsearch REST API / Kibana Dev Tools; exact syntax or synonym management/reload features may vary by Elasticsearch version.

## 1. The Problem: One Concept Has Multiple Names

Suppose product data stores:

```json
{
  "sku": "PHONE-001",
  "title": "Điện thoại thông minh Android",
  "category": "phone"
}
```

Users may search for `smartphone` instead of `điện thoại thông minh`. If the title contains only the Vietnamese phrase and the analyzer has no synonyms, a `match` query for `smartphone` may miss the product even though both expressions describe the same device category in this store's context.

Synonyms let the query be analyzed conceptually as:

```text
User enters: "smartphone"
          ↓
Search analyzer
          ↓
Matchable expressions:
"smartphone" or "dien thoai thong minh"
          ↓
Look up terms / phrase in the index
```

However, if the synonym group is declared too broadly as `smartphone ↔ điện thoại`, results can also include:

- **Điện thoại bàn** (desk phone): contains “điện thoại”, but is not a smartphone.
- **Ốp lưng điện thoại** (phone case): mentions “điện thoại” in an accessory description, not a smartphone product.
- Other products mentioning the device as a supported target.

That is **over-expansion**: the system finds more items, but the extra results do not necessarily match user intent.

### 1.1. Synonymy Is Contextual, Not Just Word Pairs

| Term pair | In what context are they equivalent? | Risk if expanded system-wide |
|---|---|---|
| `laptop` ↔ `máy tính xách tay` | Personal computer catalog | Could be confused with `máy tính` (computer) in general |
| `smartphone` ↔ `điện thoại thông minh` | Phone catalog | Expanding to `điện thoại` pulls in desk phones and accessories |
| `ES` ↔ `Elasticsearch` | Technical documentation about Elasticsearch | `ES` can also be a country/language code, internal department, or product name |
| `SSD` ↔ `ổ cứng thể rắn` | Computer hardware | `ổ cứng` (hard drive) in general also includes HDDs |
| `CRM` ↔ `quản lý quan hệ khách hàng` | Enterprise software | Acronyms may mean something else in another industry |
| `giao hàng` ↔ `vận chuyển` | Some logistics queries | Not strictly interchangeable in every query |
| `màu đỏ` ↔ `màu hồng` | Not synonyms | Expansion returns wrong product attributes |
| `áo` ↔ `áo sơ mi` | Broader–narrower relationship | Bidirectional expansion breaks searching for the specific shirt type |

**Principle:** never group two strings as synonyms merely because they frequently appear near each other, belong to the same category, or relate to the same product.

### 1.2. Distinguishing Five Types of Lexical Relationships

| Relationship | Example | Should bidirectional synonyms be used? |
|---|---|---|
| Near-equivalent domain synonyms | `laptop` – `máy tính xách tay` | Possibly, once tested |
| Abbreviation and full name | `CRM` – `quản lý quan hệ khách hàng` | Domain-dependent; unidirectional or bidirectional |
| Broader–narrower terms | `điện thoại` – `điện thoại thông minh` | Usually **should not** be bidirectional synonyms |
| Accessory / product relationship | `ốp lưng` – `điện thoại` | No; use taxonomy or relationship fields |
| Intent-related terms | `chạy bộ` – `giày thể thao` | Not synonyms; requires intent modeling or recommendations |

**Key takeaway:** synonyms operate at the **query language** layer; they do not replace **product categories**, **classification fields**, **knowledge graphs**, or semantic models.

## 2. How Do Synonyms Affect Elasticsearch?

### 2.1. From Source Data to Search Results

Elasticsearch uses mappings and analyzers to build terms in the Lucene index. For `text` fields, when running `match`, the query string is also analyzed. A synonym token filter participates in this process and can add or replace lexical representations.

```mermaid
flowchart TD
    DOC["Document: Điện thoại thông minh Android"] --> INDEX["Index analyzer: lowercase + asciifolding"]
    INDEX --> TERMS["Lucene terms: dien, thoai, thong, minh, android"]
    QUERY["Query: smartphone"] --> SEARCH["Search analyzer + synonym_graph"]
    SEARCH --> GRAPH["Alternatives: smartphone or phrase dien thoai thong minh"]
    TERMS --> MATCH["Query DSL: match"]
    GRAPH --> MATCH
    MATCH --> RESULT["Evaluate matching documents"]
```

This diagram is a conceptual model. `synonym_graph` can represent multiple paths in the token stream; never treat synonym branches as a flat list of disconnected terms or assume identical scoring.

### 2.2. Bidirectional vs. Unidirectional Synonyms

An equivalence group in synonym filter syntax:

```text
laptop, may tinh xach tay
```

Commas indicate expressions in an **equivalent synonym group**. When the application allows searching via either expression, this is a reasonable starting point provided the context is sound.

A directional rule:

```text
dt => dien thoai thong minh
```

The arrow specifies transforming **from left to right** when processing tokens per configuration. It does not automatically create a symmetric reverse transformation. Unidirectional rules are useful for normalizing slang or abbreviations into a canonical phrasing.

**Do not equate directionality with business quality.** Even with unidirectional expansion, if the source token is ambiguous or the target phrase is too broad, results will still be wrong.

### 2.3. Why Multi-Token Phrases Require Attention

The pair `smartphone` and `điện thoại thông minh` have different token counts:

```text
smartphone                   → 1 token
dien thoai thong minh        → 4 tokens
```

If you simply inject `dien`, `thoai`, `thong`, and `minh` as completely independent tokens, a query could match documents lacking the intended phrase. `synonym_graph` represents multi-position structures, allowing graph-aware queries to construct proper phrase queries.

For example, in `match`, Elasticsearch typically includes `auto_generate_synonyms_phrase_query` (commonly enabled by default) to generate phrase queries for multi-token synonyms. Disabling it can significantly change how tokens are combined.

**Not every Query DSL query uses synonyms the same way**:

- `match` and many full-text queries analyze the string using the field's analyzer unless overridden.
- `match_phrase` inspects token positions and order; test specifically with token graphs.
- `term` operates at the indexed-term level and **does not run a search analyzer** to expand synonyms like `match`.
- `query_string`/`simple_query_string` follow their own parser syntax and analysis rules; never copy `match` expectations blindly to all query types.

## 3. Index-Time vs. Search-Time Synonyms

You can expand/rewrite terms before indexing or while analyzing queries. Both strategies carry distinct benefits and costs.

| Criterion | Index-time synonyms | Search-time synonyms |
|---|---|---|
| Timing | When documents are indexed | When users submit queries |
| Lucene data | Writes extra/replaced terms per synonym rules | Keeps indexing stable; expands query terms |
| Updating the synonym list | Historical data usually needs reindexing for consistency | Can update search behavior without reindexing, **if** infra/config supports updates |
| Query complexity | Can be simpler in some cases | Can increase query clauses and query cost |
| Context control | Less flexible if one index serves multiple domains | Can choose different analyzers/fields per search intent |
| Token position impact | Requires special care for multi-word synonyms | `synonym_graph` is specifically designed for query-time graphs |
| Rollback | Usually harder because data is already indexed | Often easier if config/rules are managed cleanly |

**Recommendation for this lesson:** use one simple index analyzer and two search analyzers to compare synonym rules. This is not a claim that search-time is always superior for every workload, but rather an easier setup to test and iterate when domain vocabulary changes frequently.

### 3.1. Not Every Search Synonym Change Takes Effect Immediately

Distinguish three layers:

1. **Analyzer definition** in the index's `settings.analysis`.
2. **Synonym rule source** (inline, managed file on nodes, or a synonyms set mechanism if supported by your version).
3. **Reload/update capabilities** of the active configuration.

Inline `synonyms` at index creation make labs reproducible, **but do not mean** editing a line via `PUT _settings` on an open index updates all shards live. In production, use the update/reload workflow supported by your version, verify the active analyzer, or create a new index when needed.

## 4. Scoping Synonyms by Business Domain

Synonyms should be designed around **intent and document type**. The same word can make sense in a phone catalog yet be inappropriate in customer support tickets or system logs.

### 4.1. Scoping by Field

Suppose an application has these fields:

| Field | Type | Should search synonyms be applied? | Reason |
|---|---|---|---|
| `title` | `text` | Yes, with domain-specific rules | Supports alternative product names |
| `description` | `text` | Possibly, but check higher noise levels | Descriptions often contain incidental context |
| `sku` | `keyword` | Usually no | Identifiers require exact matching |
| `category` | `keyword` | Usually no; use taxonomy/category codes | Filters/aggregations need stable values |
| `brand` | `keyword` | Usually avoid ambiguous expansion | Prevents mixing distinct brands |
| `price_vnd` | `long` | No | Numeric ranges and sorting are not synonym problems |

Configuring synonyms on `title` does not apply them to `category` or `sku`. A search request spanning multiple fields must explicitly control which fields undergo analysis and which act as business filters.

### 4.2. Scoping by Industry or Catalog

Suppose `ES` denotes Elasticsearch in programming tutorials. In a multi-industry catalog, `ES` could mean something else entirely. Handle this via:

- Separate search analyzers for domain-specific fields/indices.
- `category` filters or query intent classification before selecting a strategy.
- Separately managed synonym lists with per-domain test suites.
- Separating synonym expansion from related-product recommendations.

What not to do: put `es, elasticsearch` into **every** analyzer across all data just because they are equivalent in an Elasticsearch course.

### 4.3. Scoping by User Intent

A user typing `điện thoại` may want the entire phone category; a user typing `smartphone` usually wants a narrower subset. In many applications, **unidirectional expansion** or structured classification filters solve the need better than bidirectional synonym groups.

Certain relationships belong in Query DSL rather than synonyms:

- `category = "phone"`: hard category filter.
- `brand = "..."`: exact-match filter.
- `device_compatibility`: compatibility relationship, not synonymy.
- `accessory_for`: product/accessory relationship, not another name for the same item.

## 5. Practice: Comparing Domain-Accurate vs. Over-Expanded Synonyms

We will build an index of six products. All six share the same index-time analyzer so we can compare **only differences in the search analyzer**. This verifies why a specific synonym set outperforms an overly broad one.

Requests use **Kibana Dev Tools Console** syntax. With another HTTP client, add the appropriate endpoint, TLS, and authentication; practice only in environments where index creation is authorized.

### 5.1. Dataset and Ground-Truth Business Labels

| ID | Title | Category | Relevant to `smartphone`? | Relevant to `laptop`? |
|---|---|---|---|---|
| `p01` | Điện thoại thông minh Android | `phone` | Yes | No |
| `p02` | Điện thoại bàn văn phòng | `office` | No | No |
| `p03` | Ốp lưng điện thoại | `accessory` | No | No |
| `p04` | Máy tính xách tay cho sinh viên | `laptop` | No | Yes |
| `p05` | Laptop văn phòng | `laptop` | No | Yes |
| `p06` | Bàn phím máy tính | `accessory` | No | No |

These are **fixed evaluation labels for this lab**, defining user intent per case. In real products, gather labels from users/domain experts and establish formal evaluation criteria.

We will test three modes:

1. **Baseline:** lowercasing and diacritic folding only, no synonym expansion.
2. **Safe:** `smartphone ↔ điện thoại thông minh`; `laptop ↔ máy tính xách tay`.
3. **Broad:** `smartphone ↔ điện thoại`; `laptop ↔ máy tính`, intentionally over-expanded.

### 5.2. Step 1 — Verify the Index Does Not Exist

The lab index uses the name `es-lab-synonyms-006`:

```http
HEAD /es-lab-synonyms-006
```

If it already exists or you lack permissions, do not overwrite or delete someone else's index. Choose an unused name and apply it consistently across all commands below.

### 5.3. Step 2 — Declare Three Analyzers and the Mapping

```http
PUT /es-lab-synonyms-006
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "filter": {
        "safe_domain_synonyms": {
          "type": "synonym_graph",
          "synonyms": [
            "smartphone, dien thoai thong minh",
            "laptop, may tinh xach tay"
          ]
        },
        "broad_domain_synonyms": {
          "type": "synonym_graph",
          "synonyms": [
            "smartphone, dien thoai",
            "laptop, may tinh"
          ]
        }
      },
      "analyzer": {
        "title_index_analyzer": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding"
          ]
        },
        "title_safe_search": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding",
            "safe_domain_synonyms"
          ]
        },
        "title_broad_search": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding",
            "broad_domain_synonyms"
          ]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "title_index_analyzer",
        "search_analyzer": "title_safe_search",
        "fields": {
          "keyword": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" }
    }
  }
}
```

**Design analysis:**

- `title_index_analyzer` fixes how terms are written: `standard` → `lowercase` → `asciifolding`.
- `title_safe_search` and `title_broad_search` differ **only in the synonym set**, not in tokenizer or diacritic normalization.
- `synonym_graph` is placed after `lowercase`/`asciifolding`; synonym entries in this example are written unaccented and lowercase for easy alignment.
- `title` defaults to `title_safe_search` via `search_analyzer`. We can override `analyzer` inside a `match` query to run baseline or broad modes without changing index configuration.
- `sku` and `category` are `keyword`; synonyms do not interfere with exact-match or aggregation fields.
- `number_of_replicas: 0` is for a single-data-node lab; production must choose replica counts suited to fault tolerance.

In a single-node environment, the index can show `green` if the primary is active and no replicas await allocation. This index's status does not imply overall cluster health is `green`.

Inspect the configuration:

```http
GET /es-lab-synonyms-006/_mapping
GET /es-lab-synonyms-006/_settings
```

Verify `title.analyzer` is `title_index_analyzer`, `title.search_analyzer` is `title_safe_search`, and both `synonym_graph` filters appear in settings. If index creation fails, fix settings/analyzers before ingesting data.

### 5.4. Step 3 — Inspect Token Streams with `_analyze`

**Baseline, no synonyms:**

```http
GET /es-lab-synonyms-006/_analyze
{
  "analyzer": "title_index_analyzer",
  "text": "smartphone"
}
```

Expected output is only the token `smartphone`.

**Controlled search analyzer:**

```http
GET /es-lab-synonyms-006/_analyze
{
  "analyzer": "title_safe_search",
  "text": "smartphone"
}
```

Expected token stream represents alternatives `smartphone` and the phrase `dien thoai thong minh`; positions/`positionLength` reflect a graph structure rather than a simple sequential four-token list.

**Over-expanded search analyzer:**

```http
GET /es-lab-synonyms-006/_analyze
{
  "analyzer": "title_broad_search",
  "text": "smartphone"
}
```

Expected token stream includes alternatives for `smartphone` and the broader phrase `dien thoai`. Dropping the two qualifiers `thong minh` is what expands the matchable document set.

Test `laptop` with both analyzers as well:

```http
GET /es-lab-synonyms-006/_analyze
{
  "analyzer": "title_safe_search",
  "text": "laptop"
}

GET /es-lab-synonyms-006/_analyze
{
  "analyzer": "title_broad_search",
  "text": "laptop"
}
```

Compare the **phrase `may tinh xach tay`** (narrow meaning) against **`may tinh`** (broad meaning). Synonym rules are parsed through the analyzer pipeline, so using accented or unaccented source forms must be verified rather than guessed.

### 5.5. Step 4 — Bulk Index Six Documents

`_bulk` requires **NDJSON**: one action line and one document line per operation, ending with a trailing newline after the final line.

```http
POST /es-lab-synonyms-006/_bulk
{"index":{"_id":"p01"}}
{"sku":"PHONE-001","title":"Điện thoại thông minh Android","category":"phone","price_vnd":4200000}
{"index":{"_id":"p02"}}
{"sku":"OFFICE-002","title":"Điện thoại bàn văn phòng","category":"office","price_vnd":560000}
{"index":{"_id":"p03"}}
{"sku":"ACC-003","title":"Ốp lưng điện thoại","category":"accessory","price_vnd":120000}
{"index":{"_id":"p04"}}
{"sku":"LAP-004","title":"Máy tính xách tay cho sinh viên","category":"laptop","price_vnd":12500000}
{"index":{"_id":"p05"}}
{"sku":"LAP-005","title":"Laptop văn phòng","category":"laptop","price_vnd":15900000}
{"index":{"_id":"p06"}}
{"sku":"ACC-006","title":"Bàn phím máy tính","category":"accessory","price_vnd":430000}

```

An HTTP 200 for the overall Bulk request does not guarantee every item succeeded. Check `errors: false` and `items[].index` for all six items; if errors occur, inspect `items[].index.error`.

In the lab, refresh search visibility:

```http
POST /es-lab-synonyms-006/_refresh
GET /es-lab-synonyms-006/_count
```

If the index was newly created and all six items succeeded, `_count` should return **6 documents**. Re-running Bulk with the same `_id` overwrites the logical document with that ID; it will not duplicate documents unless new IDs are used.

### 5.6. Step 5 — Query `smartphone` with the Baseline

```http
GET /es-lab-synonyms-006/_search
{
  "size": 10,
  "_source": ["sku", "title", "category"],
  "query": {
    "match": {
      "title": {
        "query": "smartphone",
        "analyzer": "title_index_analyzer"
      }
    }
  }
}
```

Here we **explicitly override the query analyzer** to bypass the default `title_safe_search`. None of the titles contain the token `smartphone`, so **zero hits** are expected. This demonstrates missing results when queries and documents use different terminology.

### 5.7. Step 6 — Query `smartphone` with Controlled Synonyms

```http
GET /es-lab-synonyms-006/_search
{
  "size": 10,
  "_source": ["sku", "title", "category"],
  "query": {
    "match": {
      "title": "smartphone"
    }
  }
}
```

`title` defaults to `title_safe_search`. Under this lesson's mapping, data, and `match` graph phrase handling, the expected result contains **`p01`** — the product with `Điện thoại thông minh`.

There is no reason for `p02` (desk phone) or `p03` (phone case) to match `smartphone`, as they lack the full phrase `dien thoai thong minh` and do not contain `smartphone`.

**Why is “controlled” better here?** The synonym rule preserves the distinguishing modifier `thông minh`, instead of collapsing a specialized concept onto the entire `điện thoại` group.

### 5.8. Step 7 — Query `smartphone` with Over-Expanded Synonyms

```http
GET /es-lab-synonyms-006/_search
{
  "size": 10,
  "_source": ["sku", "title", "category"],
  "query": {
    "match": {
      "title": {
        "query": "smartphone",
        "analyzer": "title_broad_search"
      }
    }
  }
}
```

With the overly broad rule `smartphone, dien thoai` and our sample data, the expected IDs are:

- `p01` — Điện thoại thông minh Android (**correct**).
- `p02` — Điện thoại bàn văn phòng (**wrong intent**).
- `p03` — Ốp lưng điện thoại (**wrong intent**).

The result can return **3 hits instead of 1**, even though only one product matches user intent per the lab labels.

**Note on ranking:** Elasticsearch may rank `p02` or `p03` in various positions depending on `_score`, term statistics, and how queries are generated from the token graph. This lab evaluates **the hit ID set and business correctness**, rather than predicting fixed scores or rank order.

### 5.9. Step 8 — Repeating the Verification for `laptop`

Baseline:

```http
GET /es-lab-synonyms-006/_search
{
  "size": 10,
  "_source": ["sku", "title", "category"],
  "query": {
    "match": {
      "title": {
        "query": "laptop",
        "analyzer": "title_index_analyzer"
      }
    }
  }
}
```

Expected: **`p05`**, since that title contains the term `laptop`.

Safe:

```http
GET /es-lab-synonyms-006/_search
{
  "size": 10,
  "_source": ["sku", "title", "category"],
  "query": {
    "match": {
      "title": "laptop"
    }
  }
}
```

Expected: **`p04` and `p05`**: one title uses `máy tính xách tay`, and the other uses `laptop`.

Broad:

```http
GET /es-lab-synonyms-006/_search
{
  "size": 10,
  "_source": ["sku", "title", "category"],
  "query": {
    "match": {
      "title": {
        "query": "laptop",
        "analyzer": "title_broad_search"
      }
    }
  }
}
```

Expected to match **`p04`, `p05`, and `p06`**. `p06` is a computer keyboard, not a laptop; it gets pulled in by the overly broad synonym from `laptop` to `may tinh`.

### 5.10. Step 9 — Using a Category Filter to Limit Drift

In an e-commerce app with reliable categories, full-text queries can be paired with filters:

```http
GET /es-lab-synonyms-006/_search
{
  "size": 10,
  "_source": ["sku", "title", "category"],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "smartphone",
              "analyzer": "title_broad_search"
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "phone"
          }
        }
      ]
    }
  }
}
```

On the sample data, only `p01` matches both the query and `category: phone`. This applies control via a **structured attribute**, not via synonyms.

However, filters are **not a silver bullet**:

- Users may not have selected a category.
- Categories may be inaccurate or missing.
- Some queries span multiple product types, so strict filters can hurt recall.
- Broad synonyms still increase query cost and need testing.

A better approach is to **design semantically accurate synonyms from the start**, then layer filters when business rules genuinely have category constraints.

## 6. Quality Evaluation: Precision and Recall

You cannot declare a synonym set good based solely on hit count. Larger result sets increase the chance of including relevant documents (**recall**), while simultaneously increasing irrelevant documents and hurting **precision**.

### 6.1. Simple Definitions

- **Precision** = number of returned relevant results / total number of returned results.
- **Recall** = number of returned relevant results / total number of relevant documents in the evaluation dataset.

When zero hits are returned, precision is undefined by formula due to a zero denominator; evaluation reports may adopt a reporting convention. Recall remains 0 if relevant documents exist that the query failed to retrieve.

Formulae:

\[
\mathrm{Precision}=\frac{|\mathrm{Retrieved}\cap\mathrm{Relevant}|}{|\mathrm{Retrieved}|},
\qquad
\mathrm{Recall}=\frac{|\mathrm{Retrieved}\cap\mathrm{Relevant}|}{|\mathrm{Relevant}|}.
\]

### 6.2. Comparing Across Both Sample Queries

Given ground-truth `smartphone` relevant only to `p01`, and `laptop` relevant to `p04` and `p05`:

| Query | Mode | Expected ID set | Correct / returned | Precision | Recall |
|---|---|---|---|---:|---:|
| `smartphone` | Baseline | Empty | 0/0 | Undefined | 0% |
| `smartphone` | Safe | `p01` | 1/1 | 100% | 100% |
| `smartphone` | Broad | `p01, p02, p03` | 1/3 | ~33.3% | 100% |
| `laptop` | Baseline | `p05` | 1/1 | 100% | 50% |
| `laptop` | Safe | `p04, p05` | 2/2 | 100% | 100% |
| `laptop` | Broad | `p04, p05, p06` | 2/3 | ~66.7% | 100% |

These numbers represent **expectations derived from the dataset and configuration described**, not direct outputs from your live cluster. Always cross-check against actual responses and vetted ground-truth labels.

**Interpretation:** both Safe and Broad improve recall over the baseline, but Broad introduces false positives. If you track only “number of hits found”, Broad looks better; once precision is measured, the flaw becomes clear.

### 6.3. Expanding Evaluation Criteria in Production

In production systems, evaluate across many queries and by **ranking**:

| Metric | What question does it answer? | Why it helps |
|---|---|---|
| Precision@K | Out of the top K results, how many are correct? | Users typically view only the first page |
| Recall@K | Out of relevant docs, how many appear in the top K? | Detects relevant results buried too deep |
| MRR | At what rank does the first relevant result appear? | Critical for single-target navigational queries |
| nDCG@K | Does ranking prioritize higher-relevance items? | Useful with graded relevance levels |
| Zero-results rate | What percentage of queries return no results? | Monitors basic findability |
| Latency p95/p99 | How slow are the slowest typical queries? | Tracks expansion overhead |
| CTR/Conversion | Do users engage and convert? | Behavioral signal, though noisy |

**Warning:** high CTR does not prove synonyms are semantically right; display rank, promotions, thumbnails, and many variables influence clicks. Combine human-vetted relevance labels with product metrics.

## 7. Risks of Uncontrolled Synonym Expansion

### 7.1. Semantic Drift from Broader–Narrower Confusion

Confusing `điện thoại` with `điện thoại thông minh`, or `máy tính` with `laptop`, fills results with wrong product types. This cannot be fixed merely by flipping `OR` to `AND`: you must separate **concept granularity** from **search intent**.

### 7.2. Polysemous Abbreviations

`ES` may mean Elasticsearch in a technical guide, yet mean something different in a language course or another catalog category. `CRM`, `UI`, and `API` can similarly be technical terms, product SKUs, or internal names depending on context.

If a single filter applies across a multi-domain index, search-time synonyms can mis-expand short queries. Be especially careful with 1–2 character source terms.

### 7.3. Near-Synonyms That Are Not Interchangeable

For example, `“giá rẻ”` (cheap) and `“giảm giá”` (discounted) are related but not synonymous:

- `Giá rẻ` describes the absolute price level.
- `Giảm giá` describes a promotional policy or reduction from a prior price.

Equating them causes queries for cheap items to match expensive items advertised as “on sale”. In e-commerce, price constraints belong in numeric fields and business rules.

### 7.4. Homographs, Vietnamese Diacritics, and Normalization

Depending on the tokenizer and `asciifolding`, words with different diacritics can fold to the same ASCII term. Applying synonyms after folding can amplify ambiguity and collisions.

For example, when a system must distinguish an accented proper name from a common noun, lossy normalization lowers precision. A solid strategy keeps a diacritic-sensitive field and a folded field with tuned weights.

### 7.5. Token Graphs, Phrases, and Multiple Expansion Branches

For multi-token synonyms, `synonym_graph` emits branches that queries must interpret. When rule lists grow too large, overlap, or contain many variants, queries can bloat into numerous matching branches, impacting CPU, caches, and latency.

Settings like `auto_generate_synonyms_phrase_query` substantially affect accuracy. Treating a synonym phrase as an ordered phrase is much stricter than allowing its words anywhere in the document.

**You cannot evaluate with `_analyze` alone.** A valid token stream does not guarantee the generated query, ranking, and final business results are right.

### 7.6. Impact on BM25 and Ranking

Synonyms alter the terms matched by queries. Elasticsearch/Lucene relies on term statistics such as frequency and corpus rarity to score relevance (e.g., BM25 under standard similarity).

Expanding `smartphone` to overly general `điện thoại` lets documents containing the broad term accidentally accumulate score. Which terms are chosen, how the query is structured, and how scoring aggregates can flip rankings; **synonyms do not simply “keep scores fixed and append a few hits”**.

### 7.7. Over-Broad Queries and User Experience

An automatically over-broad query can cause:

- Users scrolling further or repeatedly rephrasing queries.
- Result-driven category/facet counts drifting away from intent.
- Product recommendations downstream acting on polluted search results.
- Higher search CPU, network payload, and API post-processing overhead.

Therefore, synonym evaluation must cover downstream **aggregations**, **ranking**, and **UI** impacts, not just title matching.

## 8. Designing a Governable Synonym List

A production synonym set is more than a flat file of word lines. It needs governance explaining **why a rule exists**, who owns it, and what evidence proves it helps.

### 8.1. Synonym Registry Schema

| Attribute | Example | Purpose |
|---|---|---|
| `rule_id` | `CAT-PHONE-001` | Track a stable rule identifier |
| Scope / domain | Mobile device catalog | Prevent leaking into unrelated domains |
| Field / analyzer | `products.title`, `title_safe_search` | Document where the rule applies |
| Source term | `smartphone` | Term typed by users |
| Target term | `điện thoại thông minh` | Phrasing stored in data |
| Direction | Bidirectional or unidirectional | Control expansion semantics |
| Rationale | Equivalent names in catalog | Prevent arbitrary rule additions |
| Counter-examples | Desk phone, phone case | Protect precision |
| Status | Testing / approved / deprecated | Manage rollout lifecycle |
| Owner | Search/catalog team | Accountability when rules cause bugs |
| Version / date | `rules-v3`, release date | Enable rollback and reproducibility |

In this exercise, we only author Markdown documentation without generating external management files. The table above is a **conceptual knowledge template**, not an instruction to write extra project files.

### 8.2. Rules for Writing Testable Synonyms

- Normalize casing, Unicode, and diacritics according to **the exact analyzer in use**.
- Distinguish single-word from multi-word entries; for multi-word entries, verify `position`/`positionLength` and phrase queries.
- Avoid long chains grouping loosely related concepts.
- Use directional rules when two expressions are not truly symmetric.
- Never encode pricing, device compatibility, security, or permissions via synonyms.
- Create at least one **positive test** and one **negative test** for every critical rule.

### 8.3. Counter-Example Test Suite

Example for `smartphone ↔ điện thoại thông minh`:

| Test type | Query | Document | Expected |
|---|---|---|---|
| Positive | `smartphone` | Điện thoại thông minh Android | Match |
| Positive | `điện thoại thông minh` | Điện thoại thông minh Android | Match |
| Negative | `smartphone` | Điện thoại bàn văn phòng | No match |
| Negative | `smartphone` | Ốp lưng điện thoại | No match |
| Exact field | `sku: PHONE-001` | Matching SKU | Independent of title synonyms |
| Category | `category: accessory` | Accessories | Not silently rewritten to phone |

Rules without negative tests easily slip past review purely on higher hit counts. On each synonym update, re-run existing tests and add new counter-examples discovered from query logs or user feedback.

## 9. Safe Rollout and Updating of Synonyms

### 9.1. Configuration Sources You May Encounter

Elasticsearch supports different synonym configurations depending on version and deployment features:

- **Inline rules** in `settings.analysis.filter.*.synonyms`: convenient for labs and small rule sets.
- **Synonym files** on nodes or platform-managed file distribution: suitable for some clusters, requiring proper sync, validation, and reload.
- **Synonyms sets / management APIs** in supported versions: provide centralized rule lifecycles and corresponding update mechanisms.

Do not assume every mechanism exists in your cluster version. Before production deployment, verify your version, license/feature entitlements, permissions, and search analyzer configuration.

### 9.2. Recommended Change Workflow

```mermaid
flowchart TD
    A["Detect queries missing results"] --> B["Identify business intent and context"]
    B --> C["Propose synonym + positive/negative tests"]
    C --> D["Inspect analyzer via _analyze"]
    D --> E["Compare queries and relevance on eval set"]
    E --> F{"Precision/recall/latency meet standards?"}
    F -->|No| G["Narrow rule or change strategy"]
    G --> C
    F -->|Yes| H["Approve, version, deploy with controls"]
    H --> I["Monitor zero-result, precision proxies, latency"]
    I --> J["Roll back if degradation occurs"]
```

Manage synonyms like **product-behavior-altering configuration changes**:

1. Require a change request, reviewer approval, and impact scope.
2. Test in a staging environment with a benchmark query set.
3. Use deployment mechanics compatible with your synonym source and version.
4. Maintain a rollback plan and post-release monitoring.
5. Never allow end users to pass arbitrary synonym rules into cluster analyzers.

### 9.3. Changing the Search Analyzer Does Not Rewrite the Index

If you only adjust search-time query expansion, already-indexed source data does not necessarily require reindexing. However, if you:

- Change tokenizers or token filters **at index time**,
- Change field mappings,
- Move from query-time rules to injecting terms at ingest time,

then evaluate whether existing data must be rebuilt via reindexing into a new index.

`_reindex` does not automatically copy all source mappings, settings, and analyzers. Create the destination index with the proper configuration before migrating data, verify results, and coordinate concurrent writes during cutover.

## 10. Complementary Techniques Before Adding Synonyms

Not every zero-hit query is caused by a missing synonym. Before adding rules, diagnose the root cause:

| Symptom | Check first | Potentially better approach |
|---|---|---|
| Casing mismatch | Is `lowercase` in both index and search analyzers? | Case normalization |
| Vietnamese diacritic mismatch | `asciifolding` and diacritic-retention policy | Accented + folded multi-fields |
| Misspellings | Typo rate and word length | Bounded fuzzy queries or spell correction |
| Product code lookup | `sku` field, code formatting | `keyword` + `term`, avoid fuzzy/broad synonyms |
| Broad/narrow category search | Taxonomy/category | Filters, controlled category expansion |
| Finding compatible accessories | Accessory–device relationship | Compatibility fields, lookups, or recommendations |
| Semantically similar wording with different terms | Lexical search misses intent | Consider semantic/vector search or hybrid retrieval |
| Slow queries after adding many synonyms | Term/branch count, search profile | Trim rules, enforce limits, and benchmark |

### 10.1. Fuzzy Queries Differ from Synonyms

Fuzzy matching handles string-level typos such as missing, extra, or substituted characters. It does not know `laptop` and `máy tính xách tay` refer to the same concept, nor does it reliably resolve acronyms or domain jargon.

Conversely, synonyms are not a spell-checker. Stuffing typo variants into synonym lists bloats rule sets and is harder to control than dedicated typo-tolerance strategies.

### 10.2. Vector Search Does Not Replace Synonym Governance

Vector search can retrieve semantically close documents without shared terms, but a model's semantic similarity does not guarantee business-exact equivalence — especially when items are merely related rather than interchangeable. An embedding model may still rank smartphones, desk phones, and cases close together.

In **hybrid search**, test lexical synonyms, vector similarity, and fusion/reranking independently. Never throw careless synonyms in expecting vector search to automatically “clean up” bad matches.

## 11. Performance and Query Safety Considerations

### 11.1. Extra Branches Are Not Free

Synonym expansion increases clause counts and per-shard work. With overlapping synonym groups, multi-word queries can spawn many branches, affecting:

- CPU usage and shard execution time.
- Temporary memory allocations and result merging.
- Cache efficiency depending on query structure.
- Relevance statistics and top-hit ordering.
- Aggregation latency as the matched document set grows.

Benchmark with representative queries, monitoring p95/p99 latency, the `_profile` API where needed, search slow logs, and cluster resources. Never assume synonyms are production-safe from a single unloaded request.

### 11.2. Limiting Unnecessary Fan-Out

Narrow search scope when business logic allows:

- Target exact needed fields rather than expanding across `description` if `title` suffices.
- Use `category`/`tenant_id` or authorization filters to prune eligible documents.
- Limit returned hits with `size`; note this does not eliminate all scoring work.
- Cap query complexity, expansion rule counts, and input length per system policy.
- For sensitive queries, enforce access control independently of synonyms; **synonyms must never substitute for authorization**.

### 11.3. Never Build Arbitrary Query DSL Strings by Concatenation

In Java/Spring Data Elasticsearch or backend REST APIs, use controlled query/JSON builders to pass user input as values rather than concatenating input into `query_string` syntax where operators could alter query structure unexpectedly.

Users should never have permissions to alter cluster analyzers or synonym sets; those are system-level configurations impacting everyone querying the affected fields.

## 12. Integration with Java / Spring Data Elasticsearch

Java applications typically send Query DSL via the Elasticsearch Java API Client or Spring Data Elasticsearch. Regardless of client API, **the Elasticsearch server executes the index's analyzers and mappings**.

A sound flow:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Java / Spring Data API
    participant E as Elasticsearch
    U->>A: Enters "smartphone"
    A->>A: Determine valid fields, category, and params
    A->>E: match(title, "smartphone") + optional filters
    E->>E: title.search_analyzer -> synonym_graph
    E->>E: Execute Lucene query and score _score
    E-->>A: Hits + metadata
    A-->>U: Relevant products
```

Integration principles:

- Manage mappings, index analyzers, and search analyzers as versioned configuration; do not assume Java annotations alone model every domain analysis rule.
- The backend may pick fields or analyzers per scenario, constrained to an allowlist.
- Keep `match` (full-text) separate from `term` (IDs, categories, and exact filters).
- Never convert `category` or `sku` into synonym-analyzed fields just to simplify query construction.
- Log zero-hit queries, frequent query reformulations, and user feedback to uncover genuine synonym gaps.
- When updating synonyms, test search hits, hit-dependent aggregations, and display/ranking APIs.

If your application spans multiple languages or verticals, consider separating indices, fields, or analyzers by domain, or adding an intent-routing layer before querying. One “universal” synonym list applied across all document types rarely stays maintainable.

## 13. Common Errors and Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| `smartphone` fails to find `điện thoại thông minh` | Missing synonym, search analyzer not applied, or index/search tokenization mismatch | Inspect `_mapping` and `_analyze` on both sides |
| Synonym query returns many accessories / wrong items | Over-broad synonym group mixing broader–narrower concepts | Narrow rules and add negative tests |
| `laptop` returns computer keyboards | Rule `laptop ↔ máy tính` is too broad | Use `laptop ↔ máy tính xách tay` |
| Multi-word synonyms return wrong matches | Token graph, phrase query, or filter ordering issue | Use `synonym_graph` at search time and test `match_phrase` |
| `term` does not expand synonyms | `term` does not analyze queries like `match` | Use `match` for full-text queries |
| Syntactically readable rule fails analyzer creation | Wrong tokenizer/filter ordering, synonym syntax error, or rule tokenization error | Read settings error and test via `_analyze` |
| New synonyms do not take effect | Rules not updated/reloaded properly per source type | Verify active version/reload mechanism and run `_analyze` |
| Previously working queries break after update | Overlapping/ambiguous rules or untested regression | Roll back rule version, run regression suite |
| Query fast in dev but slow under load | Expansion creates excessive branches and larger match sets | Benchmark under concurrency, cap rules, and profile |
| Search matches wrong category despite matching title word | Using synonyms instead of taxonomy or missing category filter | Separate category/intent logic from synonyms |
| Unaccented Vietnamese queries produce many false matches | Folding merges words with different meanings | Use accented/folded multi-fields and tune boosts |
| Cannot alter existing mapping/analyzer in place | Index-time analyzer baked immutable terms into Lucene | Create a new index and reindex with testing |

### Short Diagnostic Checklist

```text
[ ] Have query context and intent been clearly defined?
[ ] Is the queried field text or keyword?
[ ] Does the mapping specify the right search_analyzer name?
[ ] Do _analyze outputs for index and search produce the expected terms/graph?
[ ] Do rules avoid broader-narrower, accessory, and ambiguous acronym traps?
[ ] Is Query DSL actually using the tested analyzer?
[ ] Do both positive and negative tests pass?
[ ] Did precision/recall and ranking improve after the update?
[ ] Are latency and resource usage acceptable after expansion?
[ ] Are version, owner, and rollback plan documented?
```

## 14. Self-Check Questions

1. In what domain are `laptop` and `máy tính xách tay` valid synonyms? Why is `laptop` and `máy tính` a risky rule?
2. Why should `ốp lưng điện thoại` never be treated as a synonym for `smartphone`?
3. In what domain is `ES ↔ Elasticsearch` reasonable, and why should it not apply to every index?
4. How do `a, b` and `a => b` differ in processing direction?
5. Why is `synonym_graph` preferred for multi-token synonyms at search time?
6. When changing index-time synonyms after ingesting large datasets, why is reindexing often needed?
7. In the lab, why did baseline `smartphone` return zero hits while safe returned `p01`?
8. Why did broad `smartphone` also return `p02` and `p03`?
9. In the lab, which IDs are expected for `laptop` under safe vs. broad modes?
10. Compute precision and recall for `smartphone` when broad returns `p01, p02, p03` but only `p01` is relevant.
11. Why does an increase in hit count fail to prove better query quality?
12. Does adding `filter category = phone` eliminate the need to design accurate synonyms?
13. Why should a `term` query never be used to test `match` synonym expansion?
14. When updating search-time synonyms, is reindexing always required? Can every inline edit be reloaded live?
15. Why are both negative tests and rank-aware metrics like Precision@K essential?
16. With Vietnamese data, what trade-off does `asciifolding` introduce?
17. When a Java client sends `match(title, "smartphone")`, which component performs synonym expansion?
18. If synonym expansion causes p95 latency to spike, which potential causes should be inspected?

**Reference answers:**

1. Laptop/notebook catalog; `máy tính` is a broader concept covering many non-laptop devices.
2. It is a phone accessory, not a type of phone.
3. Elasticsearch technical documentation; `ES` is polysemous across domains.
4. `a, b` declares equivalence; `a => b` maps directionally from left to right.
5. Graphs preserve multi-position token relationships so graph-aware queries retain phrase semantics.
6. Already-indexed terms in Lucene do not automatically update when rules change.
7. Baseline lacks the `smartphone` term; safe expands to `dien thoai thong minh` present in `p01`.
8. Broad expands to `dien thoai`, which appears in desk phone and phone case titles.
9. Safe: `p04, p05`; broad: `p04, p05, p06`.
10. Precision = `1/3 ≈ 33.3%`; recall = `1/1 = 100%`.
11. Additional hits may be off-intent false positives.
12. No; filters only narrow results when categories are reliable and scoped appropriately.
13. `term` does not analyze the query string through the analyzer like `match`.
14. Reindexing is not necessarily required for search-time-only updates, though live update/reload capability depends on configuration and version.
15. To catch false positives and measure top-K ranking quality rather than mere hit volume.
16. Improves unaccented findability at the risk of merging distinct words and lowering precision.
17. The field's analyzer on the Elasticsearch server, not Java string logic guessing synonyms.
18. Query branch count, overlapping synonym rules, broad match sets, shard work, resource pressure, and concurrency.

## 15. Summary

**Synonyms must be defined by business domain and search intent, not surface-level word similarity.** For `smartphone`, expanding to `điện thoại thông minh` solves missing results; expanding further to `điện thoại` pulls in desk phones, accessories, and off-intent documents. Increasing recall must always be evaluated alongside precision, relevance, latency, and governance.

When implementing, follow the lifecycle **define semantics → restrict scope → choose direction and search analyzer → verify with `_analyze` → evaluate positive/negative queries → measure precision/recall/ranking → roll out with versioning and rollback**. This forms the foundation for combining Query DSL, BM25/relevance scoring, aggregations, vector search, query optimization, access control, and Java/Spring Data Elasticsearch applications while preserving consistent search quality.
