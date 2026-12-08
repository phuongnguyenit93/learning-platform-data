# Validating Queries with the Validate API and Golden Test Datasets

## Lesson Objectives

In the **Exact Match Queries** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, a syntactically valid query does not guarantee it returns the right documents intended by business rules. When building Query DSL, two distinct aspects must be verified:

- **Validate API** confirms that Elasticsearch can parse the query and check it against the index mapping.
- **Golden test dataset** (*tập dữ liệu đối chứng*) confirms that the query actually returns the expected set of documents, including cases that must not match.

After this lesson, you will be able to:

1. Call `_validate/query` to check the structure and executability of Query DSL before running an actual search.
2. Use `explain`, `rewrite`, and `all_shards` to inspect how a query is interpreted and checked across shards.
3. Distinguish a **valid query** from a **business-correct query**, and a query returning results from a query returning the exact right result set.
4. Design a golden dataset containing positive cases, negative cases, boundary values, and expected result IDs.
5. Write test cases for `term`, `terms`, `range`, `exists`, and `bool`.
6. Compare actual IDs against expected IDs, verifying order, counts, and regression cases.
7. Organize a Query DSL verification workflow in Java/Spring Data Elasticsearch applications and CI.

The examples use the Elasticsearch REST API in Kibana Dev Tools. Response details, rewrite behavior, and supported parameters may vary by cluster version; verify the API corresponding to your running version.

## 1. Why Are Both the Validate API and a Golden Dataset Needed?

Suppose an application needs to find products in the `search` category, with status `published`, and price at most 300,000 VND.

Query DSL:

```json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "term": { "status": "published" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ]
    }
  }
}
```

At least three questions must be answered:

1. **Is the syntax valid?** Do Elasticsearch parsers accept the JSON and Query DSL?
2. **Is the mapping compatible?** Do the fields exist, and do their data types support the queries being used?
3. **Are the results business-correct?** Does it return the permitted products and properly exclude ineligible ones?

The Validate API primarily addresses the first question and part of the second. It **does not execute a search to prove the hit set is right**. The third question requires a labeled dataset and running the real Search API.

| Tool | What does it check? | What does it NOT prove? |
|---|---|---|
| `_validate/query` | Whether the query is valid per parser/mapping and can be rewritten | Does not prove hits exist or are business-correct |
| `_mapping` | Field types, analyzers, and mapping attributes | Does not prove the query builder emits the right conditions |
| `_analyze` | Tokens emitted by an analyzer | Does not prove the final query returns the right documents |
| Search API | Actual hit set, total count, ordering, aggregations | Does not know on its own which result set is business-correct |
| Golden dataset + assertions | Compares actual results against predefined expectations | Does not replace performance testing at production scale |
| Integration test/CI | Verifies query behavior when code or mappings change | Does not replace production monitoring and data evaluation |

**Proper workflow:** validate query structure, run against a golden dataset, compare results, and only then evaluate performance and deploy.

## 2. What Is the Validate API?

### 2.1. Endpoint

The Validate API has the endpoint:

```http
POST /products/_validate/query
{
  "query": {
    "term": {
      "category": "search"
    }
  }
}
```

The API validates the query in the context of the specified index. You can call it before `_search` to catch structural bugs or mapping/query mismatches.

A successful response can look like:

```json
{
  "_shards": {
    "total": 1,
    "successful": 1,
    "failed": 0
  },
  "valid": true
}
```

Detailed fields depend on request parameters and version. The key field to inspect is `valid`.

- `valid: true`: the query is confirmed valid within the checked scope.
- `valid: false`: the query is invalid in the checked context; inspect `explanations` when `explain` is enabled.
- HTTP/JSON errors or request parsing errors may still be returned directly; read both the status code and response body.

**`valid: true` does not mean the query returns documents.** A query looking up a non-existent category can still be valid and return zero hits.

### 2.2. Validate API Does Not Run Search to Fetch Hits

Example:

```http
POST /products/_validate/query?explain=true
{
  "query": {
    "term": {
      "category": "category-does-not-exist"
    }
  }
}
```

This query can be valid even when no document carries that category. The Validate API does not return a hit list to prove the category exists.

To know whether data matches, run:

```http
POST /products/_search
{
  "query": {
    "term": {
      "category": "category-does-not-exist"
    }
  }
}
```

Only the Search API returns `hits.total` and `hits.hits` for you to compare against expectations.

### 2.3. Validate API Does Not Evaluate Relevance Either

The Validate API is no substitute for inspecting `_score`, ranking, or top-K quality. A query can be valid yet:

- Use the wrong field.
- Use the wrong value due to letter case differences.
- Omit a mandatory filter.
- Use `should` with an incorrect `minimum_should_match` setting.
- Return more or fewer documents than expected.
- Have query expansion that changes ranking.

Those bugs require a golden dataset and assertions on the Search API.

## 3. Useful Validate API Parameters

### 3.1. `explain=true`

Add `explain=true`:

```http
POST /products/_validate/query?explain=true
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ]
    }
  }
}
```

The response can include `explanations` showing how the query is interpreted on the inspected shard. Explanations may display the internal Lucene/query structure after conversion.

Use `explain` to:

- Verify query clauses are recognized.
- Observe how the query is converted into an executable structure.
- Detect queries rewritten in unexpected ways.
- Aid debugging when mappings, field types, or query parsers affect interpretation.

Explanation content is diagnostic technical output; do not depend on exact internal string formatting as a stable API contract across versions.

### 3.2. `rewrite=true`

Add `rewrite=true` to ask the Validate API to show the query after rewriting:

```http
POST /products/_validate/query?explain=true&rewrite=true
{
  "query": {
    "term": {
      "category": "search"
    }
  }
}
```

Rewriting is helpful when a query can be lowered into a more primitive or specific structure before execution. For instance, queries using `prefix`, `wildcard`, `fuzzy`, or multi-term logic may be rewritten depending on query type, settings, and mapping.

Distinguish:

- **Rewrite** is the step transforming the query representation for execution.
- **Search execution** is the step running the query over data and collecting hits.
- **Search scoring/explain** analyzes why a document received a particular score.

`rewrite=true` does not return search results and is not a benchmarking tool.

### 3.3. `all_shards=true`

By default, the Validate API typically checks only a single selected shard. You can request checking across all shards:

```http
POST /products/_validate/query?explain=true&all_shards=true
{
  "query": {
    "term": {
      "category": "search"
    }
  }
}
```

This parameter is helpful when the target is an alias or index set with differing mappings, or when observing validation results across multiple shards. The response may contain explanations corresponding to inspected shards/indices.

Do not interpret `all_shards=true` as testing all business data. It widens the scope of **shard-level validation**, not a substitute for running Search and comparing expected IDs.

### 3.4. Combining Parameters

Example of a more thorough validation request:

```http
POST /products/_validate/query?explain=true&rewrite=true&all_shards=true
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "term": { "status": "published" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ]
    }
  }
}
```

Read the response in order:

1. HTTP status and request errors if any.
2. Overall `valid`.
3. `_shards.successful` and `_shards.failed`.
4. `explanations[]` to inspect how each shard interprets the query.
5. If valid, run the exact same query through `_search` on the golden dataset.

If one shard fails validation, do not ignore it just because other shards are valid. Inspect mappings, shard states, target indices/aliases, and the specific error reason.

## 4. Validate API vs. Other Debugging Tools

Elasticsearch offers several tools with similar names that answer different questions.

| Tool | How to call | Question |
|---|---|---|
| Validate API | `POST /index/_validate/query` | Is the query valid in the index context? |
| Search API `explain` | `POST /index/_search` with `"explain": true` | Why did a specific hit get that `_score`? |
| Profile API | `"profile": true` in Search request | Which parts of the query spent execution time? |
| Analyze API | `POST /index/_analyze` | Which tokens is a string split and normalized into? |
| Mapping API | `GET /index/_mapping` | What types and attributes do fields have? |
| Field capabilities | `_field_caps` | Does a field have consistent types/capabilities across multiple indices? |

Example Search API score explanation:

```http
POST /products/_search
{
  "explain": true,
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  }
}
```

`explain: true` in a Search response can include per-hit scoring explanations. This **differs** from `explain=true` in the Validate API, which explains the query at validation/rewrite time.

Example Profile API:

```http
POST /products/_search
{
  "profile": true,
  "query": {
    "term": {
      "category": "search"
    }
  }
}
```

Profile provides detailed execution timing, though enabling it incurs overhead and should not be on by default for all production requests. Nor does it verify business correctness of the query.

## 5. What Is a Golden Test Dataset?

### 5.1. Definition

A golden test dataset is a small, structured set of documents with controlled content used to test a query. Each test case predefines:

- **Input query:** Query DSL under test.
- **Expected IDs:** list of document IDs that must be returned.
- **Forbidden IDs:** IDs that must not appear.
- **Expected count:** expected total hit count.
- **Boundary cases:** values right on the threshold, just below, and just above.
- **Reason:** why each document must match or not match.

A good golden dataset does not need to be large. It needs to **distinguish the query bugs likely to occur**.

For example, to test the filter `price_vnd <= 300000`, you need:

- A document priced at 300000: must match.
- A document priced at 299999: must match.
- A document priced at 300001: must not match.
- A document missing the price field: must have clearly defined behavior.

If you only had a single document priced at 100000, queries using `lte`, `lt`, or even omitting the range filter altogether would all return the same result. That dataset lacks discriminatory power to catch bugs.

### 5.2. Positive and Negative Cases

| Type | Meaning | Example |
|---|---|---|
| Positive case | Document must definitely match | `category = search` on a search product |
| Negative case | Document must not match | `category = database` |
| Boundary case | Value at or adjacent to a threshold | `price_vnd = 300000` with `lte: 300000` |
| Missing-field case | Field is absent or null | Document lacking `published_at` |
| Case-sensitivity case | Value differing in letter case | `Search` vs. keyword `search` |
| Combined-condition case | Must satisfy multiple filters simultaneously | Category `search` AND status `published` |
| Regression case | Result that previously passed in an earlier version | Query preserved after a mapping fix |

**Do not test only documents that must be present.** Verifying documents that must be excluded catches missing filters, wrong fields, or overly broad results.

### 5.3. Expected IDs Must Be Deterministic

Use fixed IDs in the dataset, such as `p01` through `p05`. Avoid time-varying data such as current prices, dynamic timestamps, or random IDs in tests requiring repeatable outcomes.

If checking order, declare an explicit sort. Never rely on default Search API ordering or incidental shard order.

## 6. Hands-On Lab: Creating a Golden Dataset for Exact-Match Queries

This lab uses Kibana Dev Tools Console or an equivalent HTTP client. The dedicated index is `es-lab-validate-009`. You need permissions to create indices, index documents, and run validate/search.

Check before creating:

```http
HEAD /es-lab-validate-009
```

If the index already exists, pick an unused name and replace it consistently across requests. Never delete or overwrite indices holding other data.

### Step 1 — Create an Intentional Mapping

```http
PUT /es-lab-validate-009
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "price_vnd": {
        "type": "long"
      },
      "stock": {
        "type": "integer"
      },
      "published_at": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      },
      "tags": {
        "type": "keyword"
      }
    }
  }
}
```

Mappings are chosen by semantics:

- `sku`, `category`, `status`, `tags` are `keyword` for exact matches/aggregations.
- `title` is `text` for full-text queries if needed; this lab does not use it for exact-match assertions.
- `price_vnd` is `long` for numeric ranges/sorting.
- `stock` is `integer`.
- `published_at` is `date` with an explicit format.

Verify the mapping after creation:

```http
GET /es-lab-validate-009/_mapping
```

Do not proceed if field types differ from expectations; otherwise subsequent tests may reflect unintended mappings.

### Step 2 — Ingest Five Documents with Fixed IDs

Data is designed to provide positive, negative, and boundary outcomes:

```http
POST /es-lab-validate-009/_bulk
{"index":{"_id":"p01"}}
{"sku":"ES-001","title":"Elasticsearch căn bản","category":"search","status":"published","price_vnd":250000,"stock":12,"published_at":"2026-10-10","tags":["elasticsearch","java"]}
{"index":{"_id":"p02"}}
{"sku":"ES-002","title":"Lucene thực hành","category":"search","status":"draft","price_vnd":300000,"stock":0,"published_at":"2026-10-11","tags":["lucene","search"]}
{"index":{"_id":"p03"}}
{"sku":"DB-003","title":"SQL và cơ sở dữ liệu","category":"database","status":"published","price_vnd":299999,"stock":8,"published_at":"2026-10-12","tags":["sql","database"]}
{"index":{"_id":"p04"}}
{"sku":"ES-004","title":"Elasticsearch nâng cao","category":"search","status":"published","price_vnd":450000,"stock":3,"published_at":"2026-10-13","tags":["elasticsearch","search"]}
{"index":{"_id":"p05"}}
{"sku":"API-005","title":"API tích hợp","category":"application","status":"archived","price_vnd":250000,"stock":5,"published_at":"2026-10-14"}

```

`_bulk` accepts NDJSON: each action line is paired with a document line and the payload must end with a newline character. HTTP 200 does not guarantee all items succeeded; check `errors: false` and each `items[].index`. If there are errors, inspect `items[].index.error` before running tests.

Refresh so Search sees the data:

```http
POST /es-lab-validate-009/_refresh
GET /es-lab-validate-009/_count
```

Expect `count: 5`. If it does not equal 5, fix the cause first; never use a dataset missing documents as a golden dataset.

### Step 3 — Build the Expected IDs Table Before Running Queries

| Test | Condition | Expected IDs | Forbidden IDs |
|---|---|---|---|
| T01 | `term category=search` | `p01, p02, p04` | `p03, p05` |
| T02 | `terms status in [published, draft]` | `p01, p02, p03, p04` | `p05` |
| T03 | Category search AND status published | `p01, p04` | `p02, p03, p05` |
| T04 | `price_vnd <= 300000` | `p01, p02, p03, p05` | `p04` |
| T05 | Category search AND price ≤ 300000 AND stock > 0 | `p01` | `p02, p03, p04, p05` |
| T06 | `exists(tags)` | `p01, p02, p03, p04` | `p05` |
| T07 | `term category=Search` | Empty | All documents |
| T08 | `published_at >= 2026-10-12` | `p03, p04, p05` | `p01, p02` |

This table is the **oracle** of the lab: before executing queries, you have defined which documents are right and why. If a query returns a different ID set, the test must fail even if the query has `valid: true`.

## 7. Checking Queries with the Validate API

### 7.1. T01 — Term Query on Keyword

```http
POST /es-lab-validate-009/_validate/query?explain=true&rewrite=true
{
  "query": {
    "term": {
      "category": "search"
    }
  }
}
```

Expect `valid: true`. The explanation can show how the term query is interpreted after rewriting. The Validate API has not checked the three IDs `p01`, `p02`, `p04` yet; that step will be verified with the Search API.

### 7.2. T02 — Terms Query

```http
POST /es-lab-validate-009/_validate/query?explain=true
{
  "query": {
    "terms": {
      "status": ["published", "draft"]
    }
  }
}
```

Expect a valid query. `terms` matches documents having **at least one** value from the provided list. For the single-valued `status` field in the lab, the result consists of documents in `published` or `draft` status.

### 7.3. T03 — Bool Filter with Multiple Conditions

```http
POST /es-lab-validate-009/_validate/query?explain=true&rewrite=true&all_shards=true
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "search"
          }
        },
        {
          "term": {
            "status": "published"
          }
        }
      ]
    }
  }
}
```

Expect `valid: true`. `filter` has AND semantics: both `category` and `status` must hold on the parent document.

### 7.4. T04 — Range Query on a Numeric Field

```http
POST /es-lab-validate-009/_validate/query?explain=true
{
  "query": {
    "range": {
      "price_vnd": {
        "lte": 300000
      }
    }
  }
}
```

Expect valid. However, the Validate API does not prove whether 300000 is included as intended; you need boundary case `p02` priced at exact 300000 and `p04` priced at 450000 in the test set.

### 7.5. T05 — Query Combining Category, Range, and Stock

```http
POST /es-lab-validate-009/_validate/query?explain=true
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } },
        { "range": { "stock": { "gt": 0 } } }
      ]
    }
  }
}
```

Expect valid. The test dataset has:

- `p01`: search, price 250000, stock 12 → matches.
- `p02`: search, price 300000, stock 0 → does not match because out of stock.
- `p04`: search, price 450000, stock 3 → does not match because over price limit.

This example shows why a syntactically valid query still needs **negative cases** to prove all conditions are included.

### 7.6. T06 — Exists Query

```http
POST /es-lab-validate-009/_validate/query?explain=true
{
  "query": {
    "exists": {
      "field": "tags"
    }
  }
}
```

Expect valid. This query checks the indexed value of `tags`, not general JSON key presence. In the lab, `p05` lacks the `tags` field and serves as the negative case.

### 7.7. T07 — Exact Match with Mismatched Letter Case

```http
POST /es-lab-validate-009/_validate/query?explain=true
{
  "query": {
    "term": {
      "category": "Search"
    }
  }
}
```

The query is still **valid** even though uppercase `S` does not match the indexed keyword `search`. This is the most important test case for understanding the difference between validation and semantics:

- `valid: true`: syntax and field reference are accepted.
- Expected Search IDs: empty.
- If the application expects case insensitivity, design the corresponding normalizer/analyzer/mapping rather than waiting for the Validate API to catch it.

### 7.8. T08 — Range Query on Date

```http
POST /es-lab-validate-009/_validate/query?explain=true
{
  "query": {
    "range": {
      "published_at": {
        "gte": "2026-10-12"
      }
    }
  }
}
```

Expect valid. Search testing will verify documents `p03`, `p04`, and `p05` are returned. If the date format is incompatible with the mapping, the Validate API may report a parse error depending on query and version.

### 7.9. Testing an Invalid Query

A query using a non-existent query type:

```http
POST /es-lab-validate-009/_validate/query?explain=true
{
  "query": {
    "unknown_query_type": {
      "field": "category"
    }
  }
}
```

This request is expected **not to be validated as valid**. Depending on version and error type, the API may return `valid: false` with explanations or return an HTTP/parser error directly. Read both the status code and response body; do not assume all errors share a single response schema.

Then fix the query to a valid `term` and re-run. A good verification workflow must demonstrate both catching invalid queries and accepting valid ones.

## 8. Running the Search API and Comparing Against Expected IDs

The Validate API has confirmed the queries can be interpreted. Now send the same queries via `_search` to check against actual data.

For deterministic ordering, the examples use `sort` on the `keyword` field `sku`. Do not rely on default shard order or relevance when tests simply need to compare ID sets.

### 8.1. T01 — Category Search

```http
POST /es-lab-validate-009/_search
{
  "size": 10,
  "_source": ["sku", "category", "status"],
  "query": {
    "term": {
      "category": "search"
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Expected IDs in SKU order: `p01`, `p02`, `p04`. Expected total hits: **3**.

### 8.2. T02 — Status Published or Draft

```http
POST /es-lab-validate-009/_search
{
  "size": 10,
  "_source": ["sku", "status"],
  "query": {
    "terms": {
      "status": ["published", "draft"]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Expected: `p01`, `p02`, `p03`, `p04`; total **4** hits. `p05` has status `archived` and must not appear.

### 8.3. T03 — Category Search and Status Published

```http
POST /es-lab-validate-009/_search
{
  "size": 10,
  "_source": ["sku", "category", "status"],
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "term": { "status": "published" } }
      ]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Expected: **`p01` and `p04`**; total 2 hits. `p02` is `draft` and excluded; `p03` is `published` yet in category `database`, so excluded.

### 8.4. T04 — Price Not Exceeding 300000

```http
POST /es-lab-validate-009/_search
{
  "size": 10,
  "_source": ["sku", "price_vnd"],
  "query": {
    "range": {
      "price_vnd": {
        "lte": 300000
      }
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Expected: `p01`, `p02`, `p03`, `p05`; total 4 hits. `p02` proves an exact price of 300000 is included by `lte`; `p04` at 450000 must be excluded.

### 8.5. T05 — Search, Eligible Price, and In Stock

```http
POST /es-lab-validate-009/_search
{
  "size": 10,
  "_source": ["sku", "category", "price_vnd", "stock"],
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } },
        { "range": { "stock": { "gt": 0 } } }
      ]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Expected solely: **`p01`**. `p02` is excluded due to stock 0; `p04` is excluded due to exceeding the price limit.

### 8.6. T06 — Documents Having Tags

```http
POST /es-lab-validate-009/_search
{
  "size": 10,
  "_source": ["sku", "tags"],
  "query": {
    "exists": {
      "field": "tags"
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Expected: `p01`, `p02`, `p03`, `p04`; total 4 hits. `p05` has no `tags`.

### 8.7. T07 — Wrong Case on Keyword Yet Query Still Valid

```http
POST /es-lab-validate-009/_search
{
  "size": 10,
  "_source": ["sku", "category"],
  "query": {
    "term": {
      "category": "Search"
    }
  }
}
```

Expected: **0 hits**. Combined with Validate API `valid: true` in the previous step, this clearly demonstrates that validation does not verify business results.

### 8.8. T08 — Published Date From 12/10/2026

```http
POST /es-lab-validate-009/_search
{
  "size": 10,
  "_source": ["sku", "published_at"],
  "query": {
    "range": {
      "published_at": {
        "gte": "2026-10-12"
      }
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Expected: `p03`, `p04`, `p05`; total 3 hits. `p01` and `p02` have dates before the threshold.

## 9. Defining Assertions for the Golden Dataset

### 9.1. Compare ID Sets, Not Just Hit Counts

A test that only checks `hits.total.value == 3` can still miss bugs: the query might return `p01`, `p02`, `p03` instead of `p01`, `p02`, `p04`. The count matches, yet the content is wrong.

Verify all of these simultaneously:

1. `valid == true` from Validate API.
2. `hits.total.value` equals expected count.
3. Returned `_id` set equals expected IDs.
4. No forbidden IDs appear.
5. If order matters, compare order against a deterministic sort.
6. If aggregations are present, compare expected buckets and counts.

Example test T01:

```text
Expected IDs = {p01, p02, p04}
Actual IDs   = {p01, p02, p04}

PASS when:
- Validate API valid = true
- total hits = 3
- Actual IDs == Expected IDs
- Forbidden IDs {p03, p05} do not appear
```

### 9.2. Set Membership and Order Are Two Separate Assertions

If the requirement is merely “find these exact documents”, hit order may not matter. You can compare two ID sets after normalizing order in the test runner.

If the requirement is “cheapest product first”, order is part of the contract and must be verified strictly. In that case, the query must declare a sort, and the test must compare ordered lists rather than converting to sets and ignoring order.

### 9.3. Testing Counts and Total Hits

With small datasets, `hits.total` can usually be compared directly. In real environments, note the `track_total_hits` setting and `eq`/`gte` relation in the response. If you only need to know at least one match exists, you do not always need to require exact total counting, as it can add cost.

For a small golden dataset, you can set:

```json
{
  "track_total_hits": true,
  "size": 10
}
```

to receive an exact total hit count for small tests. Do not assume this setting must be enabled on every production query.

### 9.4. Negative Assertions

For T05, do not only assert that `p01` is present; also assert:

- `p02` does not appear because `stock = 0`.
- `p03` does not appear because `category` is not `search`.
- `p04` does not appear because price exceeds the threshold.
- `p05` does not appear because `category` is not `search`.

Negative assertions catch queries missing a filter, mistakenly using `should`, or accidentally changing AND/OR logic.

## 10. Using the Validate API When Targets Span Multiple Shards/Indices

### 10.1. Why Can One Shard Be Insufficient?

A single index normally has a uniform mapping across the whole index, yet an alias can point to multiple indices created at different times. Those indices can contain fields with the same name but differing mappings.

For example:

- `catalog-v1` has `price_vnd` as `long`.
- `catalog-v2` has `price_vnd` as `keyword` due to a historical mapping.
- Alias `catalog-read` points to both.

A range query on `price_vnd` might be interpreted differently or fail on one index/shard. When a target spans multiple indices, use `all_shards=true` to widen the validation scope:

```http
POST /catalog-read/_validate/query?explain=true&all_shards=true
{
  "query": {
    "range": {
      "price_vnd": {
        "gte": 200000
      }
    }
  }
}
```

Results should be examined alongside each index's mapping. The Validate API does not replace unifying schemas, using `_field_caps`, or redesigning aliases.

### 10.2. Checking Field Capabilities

You can inspect field capabilities across multiple indices:

```http
POST /catalog-read/_field_caps?fields=price_vnd,category
```

This API reports the types/capabilities of fields in the target. If the same field name has multiple types, resolve mapping conflicts before expecting a uniform query to behave consistently.

### 10.3. Limitations of `all_shards=true`

`all_shards=true` verifies the query across all shards of the target under the Validate API, but:

- Does not prove every document on every shard is matched accurately.
- Does not replace testing data across each index with differing mappings.
- Does not check real latency under load.
- Does not guarantee application aliases/filters/routing are configured properly for business logic.

For multi-index aliases, maintain a representative golden dataset for each schema/version and run the real Search API across the alias after validation.

## 11. Organizing a Query DSL Test Suite

### 11.1. What Should a Test Case Contain?

You can store test cases in application code or a test harness with a conceptual structure:

```json
{
  "id": "T05",
  "name": "Search products under price limit and in stock",
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } },
        { "range": { "stock": { "gt": 0 } } }
      ]
    }
  },
  "expected_ids": ["p01"],
  "forbidden_ids": ["p02", "p03", "p04", "p05"],
  "expected_total": 1
}
```

This is an application-defined test structure, not an official Elasticsearch schema. Its purpose is separating the **query**, **expectations**, and **business description** so reviewers understand what the test protects.

### 11.2. Suggested Test Pipeline

```mermaid
flowchart TD
    A["Create test index with fixed mapping"] --> B["Ingest golden dataset"]
    B --> C["Refresh index"]
    C --> D["Validate API: is query valid?"]
    D --> E{"valid = true?"}
    E -->|No| F["Mark test fail, save explanation"]
    E -->|Yes| G["Run Search API query"]
    G --> H["Collect IDs, count, order, aggregations"]
    H --> I["Compare expected and forbidden"]
    I --> J{"All assertions pass?"}
    J -->|No| K["Fail, save request/response and test ID"]
    J -->|Yes| L["Pass"]
```

Retain condensed request and response payloads alongside the test ID on failure. This pinpoints whether the failure lies in validation, mapping, fixture data, query builder, or assertions.

### 11.3. Testing Before and After Mapping Changes

When changing:

- `keyword` to `text` or vice versa.
- Analyzers or normalizers.
- Date/numeric fields.
- Multi-fields.
- Nested paths.
- Aliases or index templates.

Re-run the test suite because an old query can remain valid yet return different results. The Validate API catches only a subset of changes; expected IDs serve as the application's behavioral contract.

### 11.4. Do Not Let Tests Depend on Changing Production Data

A golden dataset should:

- Be created in an isolated test environment or isolated test index name.
- Have fixed IDs.
- Have static date/price values.
- Be cleaned up/recreated via an explicit process.
- Never use real documents containing personal or confidential data.
- Never run index deletion commands unless the target is confirmed to be a test index belonging to the suite.

A repeatable test must yield identical results given the same mapping, fixture, and cluster version.

## 12. Notes on Java / Spring Data Elasticsearch Integration

In Java applications, queries are typically built using the Elasticsearch Java API Client, Spring Data Elasticsearch query abstractions, or repository methods. Regardless of how a query is constructed, test it on a cluster with the corresponding mapping.

A test flow can consist of:

1. Creating a test index with the mapping version supported by the application.
2. Loading fixtures via the Bulk API.
3. Waiting for refresh or explicitly refreshing the test index.
4. Sending the query through the Validate API to verify structure if needed.
5. Sending the same query through the Search API.
6. Extracting hit IDs as a set and comparing against expected IDs.
7. Verifying negative cases, counts, and sort order.
8. Tearing down the test index/fixtures using the test environment's safe cleanup mechanism.

Principles:

- **Do not unit-test query objects alone:** query JSON can look right structurally yet violate mappings or semantics.
- Unit tests for query builders are still helpful to verify the code builds the right clauses.
- Integration tests are what verify real behavior across client, mapping, analyzer, and cluster.
- For repository methods, verify the generated query type: `term`, `match`, `exists`, or `range`.
- Never use the Validate API to claim results are right; run the Search API and assertions.
- Watch version compatibility across Spring Data Elasticsearch, Elasticsearch Java Client, and the server cluster.

If a query builder has multiple conditional branches depending on inputs, add tests for every state: no filters, single filter, multiple filters, empty list, malformed value, and negation conditions. Those states uncover logic bugs far better than a single sample query.

## 13. Common Errors and Diagnostics

| Symptom | Possible cause | Resolution |
|---|---|---|
| Validate returns `valid: true` but Search returns no hits | Query is valid but no documents match or value does not exist | Run against golden dataset, inspect expected IDs and mapping |
| Validate `true` but wrong business results | Missing filter, wrong field/value, wrong AND/OR | Add negative cases and assertions |
| Validate returns `false` | Invalid query syntax/type/mapping in target | Enable `explain`, read explanation, check mapping |
| Validate returns HTTP error instead of `valid: false` | Request/parse/endpoint error or version-specific error | Read status and body, fix request before concluding |
| Query only valid on one shard | Differing target mappings/indices or shard issue | Use `all_shards`, inspect mappings and shard state |
| Explanation is hard to read | Query was rewritten into internal Lucene structures | Cross-reference with original DSL, mapping, and Search results |
| Rewrite differs from expectation | Multi-term query or rewrite config affects expansion | Check query type, field mapping, and version |
| Result count matches but IDs are wrong | Only asserted count | Compare ID sets and forbidden IDs |
| Hit order is unstable | No sort declared or sort is non-unique | Add a deterministic sort and compare ordered lists |
| Boundary test fails | Confused `lt`/`lte` or `gt`/`gte` | Include fixtures right on the threshold and both sides |
| Flaky test failures | Overlapping fixtures, refresh incomplete, shared data | Isolated index, fixed IDs, explicit refresh |
| Alias validation misses issues across targets | Forgot `all_shards` or misunderstood API scope | Use `all_shards` and inspect each index/mapping |
| Test queries run slow | Heavy query or unrepresentative fixture | Use Profile API, dedicated benchmark; Validate is not a perf test |
| Integration tests pass yet production fails | Test dataset lacks real edge cases or production mapping differs | Version mappings, add edge cases, and monitor production |

### Pre-Merge Checklist for Query Builders

```text
[ ] Query DSL accepted by the Validate API?
[ ] Mappings checked for all queried fields?
[ ] Positive cases included?
[ ] Negative cases included?
[ ] Boundary cases included for ranges?
[ ] Expected IDs recorded before running tests?
[ ] Comparing ID sets, not just total hits?
[ ] When order matters, does the query have a deterministic sort?
[ ] Tested across aliases/multi-index if the app uses aliases?
[ ] Tested across mapping/version changes?
[ ] Checked latency with appropriate tools if query is complex?
[ ] Test fixtures isolated and reproducible?
```

## 14. Self-Check Questions

1. Which question does the Validate API answer, and which question does it not answer?
2. Why does `valid: true` not prove a query returns documents?
3. How does `explain=true` in the Validate API differ from `"explain": true` in the Search API?
4. What information does `rewrite=true` provide? Why does it not replace the Search API?
5. When should `all_shards=true` be used?
6. Why can `term category=Search` be valid yet return 0 hits when the field is `keyword` and stored data is `search`?
7. What types of test cases should a golden dataset include?
8. Why is comparing `hits.total.value` alone insufficient?
9. For `price_vnd <= 300000`, which boundary values are needed?
10. Why must test cases include forbidden IDs?
11. When should you verify hit ordering instead of only comparing ID sets?
12. What two different things do `_analyze` and the Validate API inspect?
13. If an alias points to multiple indices with different mappings, which tools should be paired with the Validate API?
14. Why must integration tests run against mappings and clusters compatible with production?
15. What test cases are needed for a query builder accepting an empty filter list?
16. If the Validate API reports `valid: false` on one shard yet `true` on another, what should you investigate?
17. Why should the Validate API not be used as a performance benchmark?
18. How do you keep a golden dataset deterministic and independent of production data?

**Suggested Answers:**

1. Checks whether a query is valid within the target context; does not verify the hit set is right.
2. A query can be valid while the value does not exist or conditions are too strict.
3. Validate explain explains query/rewrite; Search explain explains a hit's score.
4. The query after rewriting; it does not execute to return a hit list.
5. When validation across every shard of the target is needed, especially aliases/multi-index targets.
6. Keyword exact match is case-sensitive; `Search` differs from `search`.
7. Positive, negative, boundary, missing-field, case-sensitivity, combined-condition, and regression.
8. Two different ID sets can have the exact same count.
9. 299999, 300000, and 300001; optionally missing/null as well.
10. To catch queries that return extra unwanted documents.
11. When order is part of the contract, such as lowest price first.
12. `_analyze` inspects tokens; Validate API checks whether the query is valid/rewritable.
13. Mapping API, `_field_caps`, and Search API on golden datasets for each schema.
14. Because client, mapping, analyzer, and server version all affect query behavior.
15. No filters, one filter, multiple filters, empty list, invalid value, and unauthorized states.
16. Per-index/shard mappings, alias targets, field type conflicts, and shard state.
17. Because it does not run the full search workload and does not measure real Search latency.
18. Fixed IDs, static data, isolated indices, explicit setup/cleanup, and never copying mutable production data.

## 15. Key Takeaways

**The Validate API checks whether a query is valid; a golden dataset checks whether a query is accurate.** Both steps complement each other: a query can be valid yet return zero hits, extra documents, or miss required documents. Therefore, never stop at `valid: true`.

When developing Query DSL, define expected IDs, positive/negative cases, and boundary values upfront; validate queries with `_validate/query`, then run the Search API against the golden dataset and compare IDs, counts, ordering, and aggregations if any. In Java/Spring Data Elasticsearch applications, keep these tests alongside your query builders and mapping versions so changes never silently break search behavior.
