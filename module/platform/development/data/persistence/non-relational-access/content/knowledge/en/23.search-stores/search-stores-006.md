# Full-Text Queries, Exact Filters, and Sorting

A learner types **"java bao mat"** into a search box, picks **intermediate level**, wants only **published** courses belonging to an authorized organization, and prefers the **most relevant** results first. Another user applies those exact filters but wants **newest courses first**. These two seemingly simple requirements rely on three mechanisms with distinct semantics:

1. **Full-text search**: analyzes text into tokens, matches them, and ranks relevance.
2. **Exact filtering**: selects documents matching required tenant, status, tags, dates, or numeric values without influencing relevance scores.
3. **Sorting**: orders results by relevance score, date, price, popularity, or a composite of keys, handling missing values, ties, and pagination.

In **Elasticsearch/OpenSearch**, the standard pattern is a **bool query** combining **must** for full-text search with **filter** for mandatory conditions, paired with **sort**. Simply calling the right API names is not enough: wrong mappings, unsuitable Vietnamese analyzers, missing sort tie-breakers, or bad pagination can produce incomplete, unstable, or overly expensive queries.

This lesson belongs to the **Search Stores** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The module explores Java access to NoSQL document, key-value, wide-column, and graph models via MongoDB, Redis, Cassandra, and Neo4j, evaluating indexing, consistency, transactions, scaling, and error handling. Here Elasticsearch/OpenSearch acts primarily as a **search index** built from an authoritative data source rather than replacing transactional decision stores or current access control.

After this lesson, you will be able to:

- Select proper **text/keyword/date/numeric** mappings for full-text, exact filters, and sorting.
- Explain analyzers, tokenization, lowercasing, accent folding, and differences among **match**, **match_phrase**, **multi_match**, and **term**.
- Write **bool.must/filter/should/must_not**, identify which clauses affect **_score**, and understand **minimum_should_match**.
- Combine tenant/status/level/tags/time-range filters with multi-field search and sorting.
- Handle **missing** values, tied sort keys, multi-valued fields, scores, and deterministic ordering.
- Distinguish **from/size** from **search_after** and recognize when **point in time (PIT)** applies.
- Build Query DSL in Java from validated DTOs/enums without accepting raw DSL or arbitrary sort expressions.
- Verify correctness, relevance, and performance using Vietnamese data, multiple tenants, and integration tests.

## 1. Three Questions Inside One Search Request

Suppose a catalog API receives:

~~~text
GET /courses/search
  ?q=java%20bao%20mat
  &level=INTERMEDIATE
  &language=vi
  &sort=RELEVANCE
  &size=20
~~~

The application must answer:

| Question | Mechanism | Example |
| --- | --- | --- |
| **Which texts relate to "java bao mat"?** | Full-text query on `text` fields | `title`, `description` |
| **Which documents are allowed to appear?** | Exact filters on `keyword`/`date`/`numeric` | `tenantId`, `status`, `level`, `language` |
| **Which documents come first?** | Relevance score or field sorting | `_score DESC, publishedAt DESC, courseId ASC` |

~~~mermaid
flowchart LR
    A["Search request"] --> B["Authorization + validate DTO"]
    B --> C["Full-text query"]
    B --> D["Exact filters"]
    C --> E["Candidate set + relevance score"]
    D --> E
    E --> F["Sorting"]
    F --> G["Pagination + field projection"]
~~~

This diagram illustrates **API semantics**, not a guarantee that the search engine executes steps in strict sequential order. Query planners apply various index structures and optimizations.

### 1.1. A Search Hit Is Not Always the Latest Source Record

A course may be modified in MongoDB/Cassandra and synced asynchronously via events/outbox/CDC. **Search documents can lag.** A search hit is never proof of authorization to download videos, enroll, or pay. For sensitive actions, the application must verify current permissions and state against the authoritative store.

## 2. Mapping: Choosing Field Types Before Querying

A search document:

~~~json
{
  "tenantId": "org-42",
  "courseId": "course-100",
  "title": "Java và bảo mật ứng dụng",
  "description": "Tìm hiểu xác thực, phân quyền và kiểm thử Java",
  "tags": ["java", "security"],
  "status": "PUBLISHED",
  "level": "INTERMEDIATE",
  "language": "vi",
  "publishedAt": "2026-11-29T09:00:00Z",
  "priceCents": 250000,
  "popularity": 89,
  "revision": 12
}
~~~

Search documents should contain only data needed for searching and display—never blindly copying student emails, internal notes, or payment tokens. Derive search document IDs deterministically from **tenantId + courseId**, not `courseId` alone when `courseId` can collide across tenants.

| Field | Mapping Type | Suitable Queries |
| --- | --- | --- |
| `tenantId`, `courseId` | `keyword` | Exact filter, lookup, tie-breaker |
| `title`, `description` | `text` | Full-text match, relevance |
| `title.raw` | `keyword` | Alphabetical sort/aggregation |
| `tags` | `keyword` | `term`/`terms` filter, facets |
| `status`, `level`, `language` | `keyword` | Exact filter |
| `publishedAt` | `date` | Range queries, chronological sort |
| `priceCents`, `popularity` | `long` | Numeric range/sort |
| `revision` | `long` | Synchronization and reconciliation |

### 2.1. Creating an Index with Analyzer and Mapping

~~~http
PUT /courses_v1
Content-Type: application/json
~~~

~~~json
{
  "settings": {
    "analysis": {
      "analyzer": {
        "vi_folded": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "tenantId": { "type": "keyword" },
      "courseId": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "vi_folded",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "description": { "type": "text", "analyzer": "vi_folded" },
      "tags": { "type": "keyword" },
      "status": { "type": "keyword" },
      "level": { "type": "keyword" },
      "language": { "type": "keyword" },
      "publishedAt": { "type": "date" },
      "priceCents": { "type": "long" },
      "popularity": { "type": "long" },
      "revision": { "type": "long" }
    }
  }
}
~~~

**The two blocks above form a single HTTP request with a JSON body.** Verify compatibility with your exact Elasticsearch/OpenSearch version before production use. **dynamic=strict** rejects unknown fields instead of silently generating mappings. If flexible metadata is required, design explicit bounded schemas.

This sample analyzer combines standard tokenizer, lowercase, and asciifolding. It handles partial unaccented matching, yet is **not a specialized Vietnamese tokenizer**. Compound words, the character **đ**, Unicode variants, and typos must be verified with **_analyze** against a real server.

### 2.2. Consequences of Wrong Mappings

- **`status: text`** instead of `keyword` causes exact `term` filters to miss unexpectedly.
- **`publishedAt: keyword`** sorts as strings instead of timestamps, breaking on inconsistent formats.
- **`priceCents: keyword`** sorts lexicographically rather than numerically.
- **`title` as `text` only** cannot support direct exact sorting; use **`title.raw`** when needed.
- **`description: keyword`** fails to support useful full-text search across paragraphs.

Changing an existing field's analyzer or type generally requires **creating a new index version and reindexing**, not merely editing the query.

## 3. Full-Text Search: Analyzers, Tokens, and Relevance

At index time, the **index analyzer** breaks `title`/`description` into tokens inside the inverted index. At query time, the **search analyzer** processes query text to match tokens. Both sides must remain compatible.

~~~mermaid
flowchart LR
    A["Title: Java và bảo mật"] --> B["Index analyzer"]
    B --> C["Indexed tokens"]
    D["Query: java bao mat"] --> E["Search analyzer"]
    E --> F["Query tokens"]
    C --> G["Matching + relevance"]
    F --> G
~~~

### 3.1. Inspecting Tokens with `_analyze`

~~~http
POST /courses_v1/_analyze
Content-Type: application/json
~~~

~~~json
{
  "analyzer": "vi_folded",
  "text": [
    "Java và bảo mật ứng dụng",
    "java bao mat ung dung",
    "Đào tạo"
  ]
}
~~~

Inspect actual **tokens and positions** in the response rather than assuming asciifolding handles all Vietnamese characters as intended. Test accented/unaccented variants, Unicode combining marks, **đ**, proper names, and compound words.

### 3.2. `match`: Full-Text Search on a Single Field

~~~json
{
  "query": {
    "match": {
      "title": {
        "query": "java bao mat",
        "operator": "and"
      }
    }
  }
}
~~~

`match` analyzes the query into tokens; `operator=and` requires every analyzed token to match under AND semantics, **without requiring them to be adjacent**. `operator=or` typically broadens recall; balance precision and recall for real requirements.

### 3.3. `match_phrase`: Caring About Order and Proximity

~~~json
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "bảo mật ứng dụng",
        "slop": 0
      }
    }
  }
}
~~~

`match_phrase` checks analyzed token positions and order, **not raw byte-string matching**. `slop` permits positional gaps per query semantics. For free-form user keywords, enforcing strict phrases everywhere can exclude valid matches.

### 3.4. `multi_match`: Multiple Fields with Weights

~~~json
{
  "query": {
    "multi_match": {
      "query": "java bao mat",
      "fields": ["title^4", "description"],
      "type": "best_fields",
      "operator": "or"
    }
  }
}
~~~

`title^4` boosts title relevance relative to `description`. Never let clients supply arbitrary field names or boosts; Java code selects approved fields. Types such as **best_fields, most_fields, cross_fields, and phrase** behave differently, not merely as identical ways to "sum scores."

### 3.5. `_score` Is Not a Probability

Engines commonly use algorithms like **BM25**. `_score=7.8` **does not mean 78% relevant**; it depends on query, fields, corpus token statistics, and index settings. Never compare raw scores across distinct queries as fixed scales, nor set universal score cutoffs without measurement. When documents tie on score, supply a deterministic tie-breaker for pagination.

## 4. Exact Filters: term, terms, range, and exists

Full-text matching scores content relevance, whereas **tenant, publication status, and mandatory selections** belong in exact filters. **bool.filter** contributes nothing to relevance score, fitting "must match, no scoring needed."

| Condition | Appropriate Query | Example |
| --- | --- | --- |
| Authorized tenant | `term` on `keyword` | `tenantId=org-42` |
| Published courses only | `term` on `keyword` | `status=PUBLISHED` |
| One of several levels | `terms` on `keyword` | `BEGINNER` or `INTERMEDIATE` |
| Specific tag | `term` on `keyword` array | `tags=java` |
| Price range | `range` on `long` | `priceCents` 100,000 to 300,000 |
| Date range | `range` on `date` | `publishedAt` in November |
| Has publish date | `exists` | `publishedAt` |

### 4.1. `term` and `terms` Differ from `match`

~~~json
{
  "term": {
    "status": "PUBLISHED"
  }
}
~~~

~~~json
{
  "terms": {
    "level": ["BEGINNER", "INTERMEDIATE"]
  }
}
~~~

`term` matches exact indexed values, suited to `keyword`, numeric, or boolean fields. `terms` expresses set membership; the backend must bound list size and contents. Never run `term` on `title: text` expecting `match`-style tokenization. Keywords are normally **case-sensitive** unless normalized; standardize enum codes across writers and queries.

### 4.2. `range`: Date and Numeric Rules

~~~json
{
  "range": {
    "publishedAt": {
      "gte": "2026-11-01T00:00:00Z",
      "lt": "2026-12-01T00:00:00Z"
    }
  }
}
~~~

`gte` is an inclusive lower bound and `lt` an exclusive upper bound, cleanly representing **[start, end)** across day/month boundaries. If the UI picks dates in **Asia/Ho_Chi_Minh**, compute start-of-day and start-of-next-day in that timezone before converting to UTC `Instant`—never strip timezone offsets and label local midnight as UTC.

~~~json
{
  "range": {
    "priceCents": {
      "gte": 100000,
      "lte": 300000
    }
  }
}
~~~

Store prices as minor integer units (`priceCents`) to avoid string sorting or floating-point rounding bugs. Index prices are only display copies; checkout must validate against the authoritative source.

### 4.3. `exists`, Nulls, and Missing Fields

~~~json
{
  "exists": {
    "field": "publishedAt"
  }
}
~~~

`exists` returns documents holding an indexed value per mapping semantics, which does not automatically mean the source JSON lacked a key. Nulls, `ignore_above`, `ignore_malformed`, `index: false`, and engine settings all influence it. Never treat `exists(publishedAt)` as proof a course is published—`status=PUBLISHED` and authorization checks remain mandatory.

### 4.4. Is Filter Context Always Faster Than Query Context?

Clauses in **filter context** skip scoring and are eligible for engine bitset caching in many scenarios. However, caching is not guaranteed for every filter, and huge `terms` lists or low-selectivity `range` filters can still be costly. Choose `filter` first for **non-scoring mandatory semantics**, then verify performance with profiling and load tests.

## 5. Bool Query: Combining Full-Text and Exact Filters Properly

Core query shape for a multi-criteria search API:

~~~http
POST /courses_v1/_search
Content-Type: application/json
~~~

~~~json
{
  "size": 20,
  "track_total_hits": false,
  "_source": [
    "tenantId", "courseId", "title",
    "description", "level", "language", "publishedAt"
  ],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "java bao mat",
            "fields": ["title^4", "description"],
            "type": "best_fields",
            "operator": "or"
          }
        }
      ],
      "filter": [
        { "term": { "tenantId": "org-42" } },
        { "term": { "status": "PUBLISHED" } },
        { "term": { "level": "INTERMEDIATE" } },
        { "term": { "language": "vi" } },
        {
          "range": {
            "publishedAt": {
              "gte": "2026-11-01T00:00:00Z",
              "lt": "2026-12-01T00:00:00Z"
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "_score": { "order": "desc" } },
    {
      "publishedAt": {
        "order": "desc",
        "missing": "_last"
      }
    },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

This is a **complete search request**. When querying via an alias like `courses_read`, point the path at that alias and confirm it resolves to the intended mapping. Sort ordering matters: relevance first, publication date for equal scores, and `courseId` as tie-breaker.

**Breakdown of each component:**

| Component | Effect | Must Not Be Mistaken For |
| --- | --- | --- |
| **must: multi_match** | Full-text criteria and relevance scoring | Exact string equality |
| **filter: tenantId** | Authorized tenant boundary | User authentication |
| **filter: status** | Only PUBLISHED documents in index | Proof source is still PUBLISHED right now |
| **filter: level/language/date** | Exact facet/range filters | Relevance score boosts |
| **sort: _score DESC** | Order by relevance | Quality percentage |
| **sort: publishedAt DESC** | Prefer newer when `_score` ties | Always newest regardless of relevance |
| **sort: courseId ASC** | Deterministic tie-breaker within tenant | Global uniqueness across tenants |
| **size: 20** | Response hit cap | Total internal work bounded to 20 docs |
| **_source** | Restricts returned fields | Full field-level security policy |

### 5.1. `bool.must`, `filter`, `should`, and `must_not`

| Clause | Must Match? | Affects Score? | Typical Use |
| --- | --- | --- | --- |
| **must** | Yes | Yes (query context) | Full-text match |
| **filter** | Yes | No | Tenant/status/level/date |
| **should** | Depends on `minimum_should_match` | Yes when in query context | Prefer courses with matching tag |
| **must_not** | Document must not match clause | No | Exclude approved banned/hidden entries |

A subtle rule: when a `bool` query **contains `must` or `filter`**, `should` clauses default to **`minimum_should_match = 0`**—meaning they only boost score and are not required. When a `bool` query has **only `should`** and no `must`/`filter`, at least one `should` is normally required. Always set `minimum_should_match` explicitly if business logic demands it.

### 5.2. Using `should` to Boost Without Widening Permissions

Boosting documents tagged `security` while keeping tenant and public status strict:

~~~json
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "java" } }
      ],
      "filter": [
        { "term": { "tenantId": "org-42" } },
        { "term": { "status": "PUBLISHED" } }
      ],
      "should": [
        {
          "term": {
            "tags": {
              "value": "security",
              "boost": 2.0
            }
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
~~~

`tags` is a `keyword` array; the `should` boost raises matching items without ever letting PRIVATE courses leak through, because both `filter` clauses stay mandatory. Never put `tenantId` inside `should` when tenant isolation is mandatory—if `minimum_should_match` fails to require it, cross-tenant data leaks.

### 5.3. `must_not` Does Not Replace Authorization

~~~json
{
  "bool": {
    "filter": [
      { "term": { "tenantId": "org-42" } },
      { "term": { "status": "PUBLISHED" } }
    ],
    "must_not": [
      { "term": { "tags": "restricted" } }
    ]
  }
}
~~~

This is **a `bool` query object** placed inside `query`, not a standalone request. If a restriction tag has not been indexed yet or a PRIVATE update is still lagging, `must_not` alone cannot enforce security. Verify business authorization at entrypoints and at the authoritative source for sensitive actions.

### 5.4. When Search Text Is Empty, Avoid Ambiguous `match` Queries

If the UI sends no `q` or only whitespace, switch to **`match_all` within filters** sorted by date or default discovery order—never feed blank strings into `multi_match` expecting intuitive behavior.

~~~json
{
  "size": 20,
  "query": {
    "bool": {
      "must": [
        { "match_all": {} }
      ],
      "filter": [
        { "term": { "tenantId": "org-42" } },
        { "term": { "status": "PUBLISHED" } }
      ]
    }
  },
  "sort": [
    { "publishedAt": { "order": "desc", "missing": "_last" } },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

Without query text, sorting by `_score` is meaningless; use date or popularity per UI contract.

## 6. Choosing Sorting Based on Product Goals

With identical filters, different sort orders serve different user goals:

| UI Sort | DSL Sort | When Suitable |
| --- | --- | --- |
| **RELEVANCE** | `_score DESC, publishedAt DESC, courseId ASC` | Real text query present |
| **NEWEST** | `publishedAt DESC, courseId ASC` | Browsing latest releases |
| **PRICE_LOW_TO_HIGH** | `priceCents ASC, courseId ASC` | Price comparison |
| **POPULARITY** | `popularity DESC, courseId ASC` | Trending discovery |
| **TITLE_A_TO_Z** | `title.raw ASC, courseId ASC` | Alphabetical list by exact keyword |

### 6.1. Relevance Sort

~~~json
{
  "sort": [
    { "_score": { "order": "desc" } },
    { "publishedAt": { "order": "desc", "missing": "_last" } },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

Sorting by `_score` orders hits by query relevance. **`_score` shifts across index versions and analyzer changes**, so never persist it as durable business data. Measure ranking improvements against fixed query sets and labeled ground truth.

### 6.2. Date, Price, and Keyword Field Sorting

~~~json
{
  "sort": [
    { "publishedAt": { "order": "desc", "missing": "_last" } },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

~~~json
{
  "sort": [
    { "priceCents": { "order": "asc", "missing": "_last" } },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

~~~json
{
  "sort": [
    { "title.raw": { "order": "asc", "missing": "_last" } },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

`title.raw` sorts by indexed keyword values, **not Vietnamese linguistic collation**. If the UI expects locale-accurate alphabetical sorting (diacritics, case, `đ`), build a dedicated normalization/collation sort key per product rules and test it thoroughly—do not assume `lowercase`/`asciifolding` on `text` provides collation.

### 6.3. When Sorting by Another Field, Is `_score` Still Computed?

When sorting purely by fields, the engine may skip computing `_score` unless options like `track_scores` are enabled. API code must never assume every hit has a numeric score; **`_score` may be `null`**. If the UI sorts by price yet also displays relevance scores, evaluate `track_scores` and its overhead.

### 6.4. Never Accept Raw Sort Expressions Over HTTP

A query parameter such as `sort=PRICE_LOW_TO_HIGH` should parse into a backend enum selecting **server-declared sort fields and directions**. Never splice client-provided `sortField` strings or scripts into JSON DSL. If a field lacks `doc_values` or proper mapping, fix the schema/query contract rather than enabling `fielddata` or unguarded runtime scripts.

## 7. Missing Fields, Multi-Valued Fields, and Deterministic Ordering

### 7.1. Missing Values

Older courses may lack `publishedAt`. Without an explicit `missing` policy, their placement can surprise users or break UI expectations. Specify explicitly:

~~~json
{
  "publishedAt": {
    "order": "desc",
    "missing": "_last"
  }
}
~~~

`_last` places missing values at the end. If unpublished courses must **never appear at all**, enforce `status=PUBLISHED` filtering and clean projections rather than hiding visibility bugs via `missing`.

### 7.2. Multi-Valued Fields

If a document holds numeric arrays like `pricesByRegion` or `ratings`, sorting directly requires a **sort mode** (`min`, `max`, `avg`) compatible with the field type and engine version:

~~~json
{
  "sort": [
    {
      "ratings": {
        "order": "desc",
        "mode": "max",
        "missing": "_last"
      }
    }
  ]
}
~~~

This **illustrative fragment** assumes `ratings` is mapped numerically; it does not apply to the earlier document lacking `ratings`. `mode=max` picks the highest array element for sorting, not a domain-computed aggregate rating. Often precomputing and indexing `ratingSummary` is cleaner than sorting over large arrays.

### 7.3. Nested Sorting Differs from Object Array Sorting

For arrays of instructor objects, sorting by an instructor's rating matching a specific role/tenant requires **`nested` mapping** plus nested sort/filter clauses—never write flat `instructors.rating` expecting element coupling to hold.

### 7.4. Why Tie-Breakers Are Essential

Suppose two courses share:

~~~text
_score      = 4.87
publishedAt = 2026-11-29T09:00:00Z
~~~

Sorting solely on those two fields leaves their relative order dependent on shard/segment internals and subject to flipping between requests. Append `courseId: keyword` for deterministic ordering within one tenant. When querying across multiple authorized tenants where `courseId` can collide, use an indexed **globally unique sortable key** (e.g., `tenantCourseKey: keyword`) as the tie-breaker.

**Tie-breakers do not freeze a live index.** Added, deleted, or re-scored documents can still shift pages—pagination stability needs its own mechanism.

## 8. Pagination: `from/size`, `search_after`, and PIT

When users browse only the first few pages, `from + size` works well:

~~~json
{
  "from": 20,
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "org-42" } },
        { "term": { "status": "PUBLISHED" } }
      ]
    }
  },
  "sort": [
    { "publishedAt": { "order": "desc", "missing": "_last" } },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

This requests offset 20, size 20. Because the engine must track prior hits up to the offset across shards, **deep pagination costs CPU and heap**. Elasticsearch/OpenSearch enforce configurable limits like `index.max_result_window`; never assume jumping to page 1,000 with `from+size` is fast or permitted.

### 8.1. `search_after` Resumes from the Last Hit's Sort Values

Suppose the last hit in a response is:

~~~json
{
  "_id": "org-42.course-098",
  "_source": {
    "tenantId": "org-42",
    "courseId": "course-098",
    "publishedAt": "2026-11-20T09:00:00Z"
  },
  "sort": [
    1795165200000,
    "course-098"
  ]
}
~~~

**This `sort` array merely illustrates numeric and string representations**; servers/formats return date sort values in various encodings. Never fabricate `search_after` arrays by guessing epochs, timezones, or normalizers from `_source`.

Next-page request:

~~~json
{
  "size": 20,
  "search_after": [
    1795165200000,
    "course-098"
  ],
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "org-42" } },
        { "term": { "status": "PUBLISHED" } }
      ]
    }
  },
  "sort": [
    { "publishedAt": { "order": "desc", "missing": "_last" } },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

Send `search_after` with the **exact same query, filters, and sort**, matching the count, order, and types returned in `hit.sort`. Never let clients tamper with values to cross tenants or expose hidden items. If the first page sorted by `_score, publishedAt, courseId`, continuation must pass **all three** returned sort values.

### 8.2. Why Point in Time (PIT) Matters

On an actively updated index, consecutive search requests see different index states: a title edit changes `_score`, or a new course inserts ahead of page 1. **Tie-breakers and `search_after` alone do not guarantee snapshot stability.**

PIT, where supported, lets paginated searches read one consistent index view for its **`keep_alive` duration**. Conceptual flow:

~~~text
1. Open PIT on permitted index/alias.
2. Query first page with PIT + approved sort.
3. Extract sort values from the last hit.
4. Query next page using the same PIT (or updated PIT ID returned by API).
5. Extend/close PIT per contract; expired tokens fail explicitly.
~~~

**PIT is not a cross-database transactional snapshot** with MongoDB or Cassandra. It consumes cluster resources and must not stay open indefinitely. Exact endpoints, PIT IDs, and implicit tie-breakers like `_shard_doc` depend on Elasticsearch/OpenSearch versions—verify against target documentation. Where PIT is unavailable or too costly, define bounded pagination consistency contracts.

### 8.3. HTTP Continuation Tokens Must Bind to the Query Contract

An application cursor token typically encodes or references:

- Authorized tenant, visibility scope, and user/group constraints.
- Normalized query text plus level/language/range/tags.
- **Sort mode**, `pageSize`, and sort values array.
- Alias/index version and PIT ID if used.
- Expiration, tamper-proof signature, or server-side stored state.

Never treat raw sort arrays or PIT IDs as authorization proofs. Re-verify user/tenant permissions on every page request. Reject tampered, expired, or mismatched tokens with a clear validation error—never silently drop the token and return page 1.

### 8.4. Total Hits Are Not Always Exact

In responses, `hits.total` may include `value` and `relation` (`eq` or `gte`) depending on config/version. Never display "Exactly 10,000 courses" when `relation` is `gte`. When exact counts are mandatory, evaluate `track_total_hits=true` and its cost; when only "next page available" is needed, adjust API semantics accordingly.

## 9. Facets and `post_filter`: Two Result Sets in One Query

A UI may show products filtered by a selected tag while still displaying facet counts across all tags so users can switch selections. Distinguish:

- **`query.filter`**: constraints governing **both hits and aggregations**, such as tenant, status, text query, and permissions.
- **`post_filter`**: filters hits **after aggregations run** per engine semantics, useful when facet counts intentionally exclude a UI-selected facet filter.
- **aggregation filters**: explicitly scope which documents each facet counts.

### 9.1. Example Level Facets with Tag `post_filter` on Hits

~~~json
{
  "size": 20,
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "java" } }
      ],
      "filter": [
        { "term": { "tenantId": "org-42" } },
        { "term": { "status": "PUBLISHED" } }
      ]
    }
  },
  "post_filter": {
    "term": { "tags": "security" }
  },
  "aggs": {
    "levels": {
      "terms": {
        "field": "level",
        "size": 10
      }
    }
  },
  "sort": [
    { "_score": { "order": "desc" } },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

Here `hits` contain only items tagged `security`, while `levels` counts across all items matching `java`, tenant, and status. If the UI expects facet counts reflecting only the `security`-filtered hits, put the `tags` filter inside **`query.filter`** instead.

**Never place tenant or visibility filters only in `post_filter`.** Aggregations would leak existence and counts of restricted/cross-tenant data even though hits were filtered. Security boundaries must govern **both hits and every aggregation**.

### 9.2. Aggregations Are Not Unbounded `GROUP BY`

`terms` aggregations on high-cardinality keyword fields consume significant memory and CPU; `size=10` caps returned buckets rather than making complex aggregations free. To paginate across many unique buckets, use **`composite` aggregations** where supported. For high-precision accounting aggregates, a lagging search index is not authoritative.

### 9.3. Nested Aggregations Must Match Mappings

To count instructors per role/tenant within nested course arrays, use **`nested` mapping** with nested queries/aggregations. Regular object arrays cross-contaminate fields across elements—a semantic bug filters alone cannot fix.

## 10. Tuning Ranking Without Breaking Exact Filters

Not every course mentioning "Java" is equally helpful. UIs often prioritize:

- Title matches over description matches.
- Exact phrases appearing adjacently.
- Newly published courses.
- Higher popularity/ratings, without letting popularity overwhelm text relevance.

### 10.1. Boosting Phrases as a `should` Clause

~~~json
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "java bảo mật",
            "fields": ["title^4", "description"]
          }
        }
      ],
      "should": [
        {
          "match_phrase": {
            "title": {
              "query": "java bảo mật",
              "boost": 3.0
            }
          }
        }
      ],
      "filter": [
        { "term": { "tenantId": "org-42" } },
        { "term": { "status": "PUBLISHED" } }
      ]
    }
  }
}
~~~

`match_phrase` inside `should` acts strictly as a **score boost** when `must`/`filter` are present and `minimum_should_match` is 0. If the product requires the exact phrase, put the phrase condition in `must` rather than boosting it in `should`.

### 10.2. Function Score and Business Signals

Deployments sometimes use `function_score`, `field_value_factor`, date decay, or custom boosts to fold in popularity or freshness. Handle carefully:

- Normalize and scale popularity and age signals properly.
- Prevent high popularity from promoting irrelevant courses to rank 1.
- Never allow user-supplied scripts or unbounded multipliers.
- **Tenant/status/visibility filters stay mandatory** regardless of ranking tweaks.
- Validate on labeled relevance evaluation sets, tracking nDCG@k, precision@k, diversity, and learner experience.

At smaller scale, simple **`multi_match` + title boosts + sorting** is far easier to reason about and debug than elaborate scoring formulas.

## 11. Performance: Proper Mappings, Query Shapes, and Data

| Symptom | Causes to Investigate |
| --- | --- |
| Too many irrelevant results | `operator=or`, overly broad analyzer/fuzziness, unbalanced boosts |
| Accented/unaccented mismatch | Index vs. search analyzer mismatch, mapping, Unicode, missing reindex |
| Title sort fails | Sorting on `text` instead of `keyword` subfield with `doc_values` |
| Very slow high-offset queries | Deep `from/size` pagination |
| High-CPU facets | High cardinality, large bucket counts, nested aggregations |
| Wrong date ranges | `date` mapping, timezone/format mismatch, `[start, end)` bounds |
| Duplicates across pages | Missing sort tie-breaker, live updates without PIT |
| Same `q` changes ranking post-deploy | Mapping/analyzer, index stats, or boost/query shape changes |
| Tenant filter still shows wrong data | Query builder omitted filter, wrong source projection, missing auth check |
| API returns stale hits | CDC/outbox lag, NRT refresh, incomplete reindex catch-up |
| Oversized response payloads | Missing `_source` filter, long descriptions, high `pageSize` |

Engine **profile/explain** APIs pinpoint query execution costs and scoring breakdowns—run them in testing or strictly controlled debugging since profiling adds overhead. Never assume a query fast on 30 local documents scales to millions of documents across multiple shards.

### 11.1. Avoid Unbounded Wildcards, Regexes, and Fuzziness to "Improve Recall"

Leading wildcards, complex regexes, fuzziness on short words, and massive `must`/`should` expansions blow up query cost. Enforce query budgets: max `q` length, token count, `pageSize`, date ranges, operators, and deadlines. For autocomplete, use `search_as_you_type`, edge n-grams, or suggesters tailored to your server rather than wildcards on every request.

### 11.2. Do Filters Guarantee Source-Accurate Results?

**No.** Exact filters on the index are accurate **only relative to indexed document state**. If a course changed from PUBLISHED to PRIVATE in the primary source while the event lags, `bool.filter` `status=PUBLISHED` still returns the stale hit. Content-access APIs must verify live source state; public catalogs must set indexing-lag SLOs, limit projection exposure, and fail closed for sensitive data.

## 12. Java: Building Query DSL Safely from DTOs and Enums

A Java API should never accept raw **Query DSL**, **index names**, **sort fields**, **scripts**, **`query_string` expressions**, or arbitrary clauses from HTTP callers. Declare a strict contract:

~~~text
GET /courses/search?q=java&level=INTERMEDIATE&sort=RELEVANCE&size=20

User identity:
  -> verify permissions
  -> authorizedTenantId = "org-42"

Allowed sort:
  RELEVANCE | NEWEST | PRICE_ASC | POPULAR | TITLE_ASC
Allowed level:
  BEGINNER | INTERMEDIATE | ADVANCED
Allowed language:
  vi | en
Required filter:
  authorized tenantId
  status = PUBLISHED
~~~

### 12.1. Jackson Builder: Server Controls Structure and Fields

Java 17+ example building a Jackson JSON AST rather than concatenating raw user strings into Query DSL:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.time.Instant;

public final class CourseSearchQueryBuilder {
    public enum Sort {
        RELEVANCE, NEWEST, PRICE_ASC, POPULAR, TITLE_ASC
    }

    public enum Level {
        BEGINNER, INTERMEDIATE, ADVANCED
    }

    public record Input(
        String queryText,
        Level level,
        String language,
        Instant publishedFrom,
        Instant publishedTo,
        Sort sort,
        int pageSize
    ) {}

    private final ObjectMapper mapper;

    public CourseSearchQueryBuilder(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public ObjectNode firstPage(
            String authorizedTenantId, Input input) {

        if (authorizedTenantId == null
                || authorizedTenantId.isBlank()
                || input == null || input.sort() == null) {
            throw new IllegalArgumentException(
                "Missing tenant or query contract");
        }
        if (input.pageSize() < 1 || input.pageSize() > 50) {
            throw new IllegalArgumentException("pageSize 1..50");
        }

        String text = input.queryText() == null
            ? ""
            : input.queryText().trim();
        if (text.length() > 200) {
            throw new IllegalArgumentException("Query too long");
        }
        if (input.sort() == Sort.RELEVANCE
                && text.isBlank()) {
            throw new IllegalArgumentException(
                "Relevance sort requires keywords");
        }

        if (input.language() != null
                && !input.language().equals("vi")
                && !input.language().equals("en")) {
            throw new IllegalArgumentException(
                "Unsupported language");
        }

        Instant from = input.publishedFrom();
        Instant to = input.publishedTo();
        if (from != null && to != null
                && !from.isBefore(to)) {
            throw new IllegalArgumentException(
                "Invalid date range");
        }

        ObjectNode root = mapper.createObjectNode();
        root.put("size", input.pageSize());
        root.put("track_total_hits", false);

        ArrayNode source = root.putArray("_source");
        source.add("tenantId");
        source.add("courseId");
        source.add("title");
        source.add("publishedAt");
        source.add("priceCents");

        ObjectNode bool =
            root.putObject("query").putObject("bool");
        ArrayNode filters = bool.putArray("filter");

        filters.addObject().putObject("term")
            .put("tenantId", authorizedTenantId);
        filters.addObject().putObject("term")
            .put("status", "PUBLISHED");

        if (input.level() != null) {
            filters.addObject().putObject("term")
                .put("level", input.level().name());
        }
        if (input.language() != null) {
            filters.addObject().putObject("term")
                .put("language", input.language());
        }
        if (from != null || to != null) {
            ObjectNode range = filters.addObject()
                .putObject("range")
                .putObject("publishedAt");
            if (from != null) {
                range.put("gte", from.toString());
            }
            if (to != null) {
                range.put("lt", to.toString());
            }
        }

        if (!text.isBlank()) {
            ObjectNode multi = bool.putArray("must")
                .addObject().putObject("multi_match");
            multi.put("query", text);
            multi.put("type", "best_fields");
            ArrayNode fields = multi.putArray("fields");
            fields.add("title^4");
            fields.add("description");
        }

        ArrayNode sorts = root.putArray("sort");
        switch (input.sort()) {
            case RELEVANCE -> {
                sorts.addObject().putObject("_score")
                    .put("order", "desc");
                fieldSort(sorts, "publishedAt", "desc");
            }
            case NEWEST -> fieldSort(
                sorts, "publishedAt", "desc");
            case PRICE_ASC -> fieldSort(
                sorts, "priceCents", "asc");
            case POPULAR -> fieldSort(
                sorts, "popularity", "desc");
            case TITLE_ASC -> fieldSort(
                sorts, "title.raw", "asc");
        }
        fieldSort(sorts, "courseId", "asc");
        return root;
    }

    private static void fieldSort(
            ArrayNode sorts, String field, String direction) {
        sorts.addObject().putObject(field)
            .put("order", direction)
            .put("missing", "_last");
    }
}
~~~

**What this illustrative Java adapter protects:**

- `tenantId` comes from the `authorizedTenantId` contract and is always placed in `bool.filter`; the entrypoint must perform actual authorization.
- `status=PUBLISHED` is always enforced, unmodifiable by HTTP clients.
- `level` is an enum; `language` is allowlisted; `pageSize` is 1..50; `q` has a max length.
- `publishedFrom`/`To` are `Instant`s checked for valid order.
- Only **five backend-defined sort shapes** exist; no raw sort fields.
- **Query text** is serialized by Jackson as a JSON value, preventing DSL field injection.
- Blank query text drops `must` (matching all within filters) and rejects `RELEVANCE` sort.

**What it does not do alone:** verify caller authorization (a caller bypassing security could still pass any string), enforce rate limits or timeouts, handle continuation cursors, decode responses, predict ranking quality, or check client/server API compatibility. Furthermore, 200 characters does not equal token count or query cost; large systems may add token/clause limits.

### 12.2. Calling the Builder

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Instant;

var builder = new CourseSearchQueryBuilder(
    new ObjectMapper());

var request = new CourseSearchQueryBuilder.Input(
    "java bảo mật",
    CourseSearchQueryBuilder.Level.INTERMEDIATE,
    "vi",
    Instant.parse("2026-11-01T00:00:00Z"),
    Instant.parse("2026-12-01T00:00:00Z"),
    CourseSearchQueryBuilder.Sort.RELEVANCE,
    20
);

var body = builder.firstPage("org-42", request);
System.out.println(body.toPrettyString());
~~~

This snippet assumes Java/Jackson dependencies in an app or test. `"org-42"` is an example; real APIs must authorize the tenant before passing it to the builder. Choosing `NEWEST` keeps identical filters and `q` while sorting purely by date and `courseId`.

### 12.3. HTTP Request to the Index Alias

Send the builder's JSON via the official **Elasticsearch Java API Client**, **OpenSearch Java Client**, or an HTTP adapter with TLS, auth, and timeouts. Wire request:

~~~http
POST /courses_read/_search
Content-Type: application/json
~~~

The body is the JSON from `builder.firstPage`. The `courses_read` alias must be deployment-configured and point to an index with the right mapping. Never take hosts, index names, or raw URLs from user query parameters, risking wrong-index access, privilege bypass, or SSRF.

**Elasticsearch and OpenSearch clients are not always interchangeable.** Pin versions, verify DSL features (PIT, analyzers, query options), TLS/auth, and integration-test against your deployed server version. Jackson is used here to show the DSL independent of SDK.

### 12.4. Illustrative Java HTTP Transport

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class SearchGateway {
    private final HttpClient http;
    private final ObjectMapper mapper;
    private final URI endpoint;

    public SearchGateway(
            HttpClient http, ObjectMapper mapper,
            URI trustedSearchEndpoint) {
        this.http = http;
        this.mapper = mapper;
        // Example: https://search.example/courses_read/_search
        this.endpoint = trustedSearchEndpoint;
    }

    public String execute(ObjectNode queryBody)
            throws IOException, InterruptedException {
        String body = mapper.writeValueAsString(queryBody);
        HttpRequest request = HttpRequest.newBuilder()
            .uri(endpoint)
            .header("Content-Type", "application/json")
            .timeout(Duration.ofSeconds(4))
            .POST(HttpRequest.BodyPublishers.ofString(
                body, StandardCharsets.UTF_8))
            .build();

        HttpResponse<String> response = http.send(
            request,
            HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));

        int status = response.statusCode();
        if (status == 429 || status >= 500) {
            throw new IllegalStateException(
                "Search backend unavailable: HTTP " + status);
        }
        if (status < 200 || status >= 300) {
            throw new IllegalArgumentException(
                "Search rejected: HTTP " + status);
        }
        return response.body();
    }
}
~~~

**Not yet production-grade transport**: lacks auth (basic/API key/OIDC/SigV4), explicit TLS verification, connect timeout, pooling/retry budgets, typed exceptions, response size caps, async handling, log redaction, and circuit breakers. URLs must come from trusted config, never HTTP inputs. Managed services requiring AWS SigV4 are not signed automatically by plain `HttpClient`.

**Never catch all exceptions and return an empty list**: a valid 0-hit response is a normal business result, whereas timeouts, 429s, 503s, 403s, and mapping failures must be distinctly reported.

## 13. Mapping Responses and Preserving Sort Continuation Accurately

A sample search hit:

~~~json
{
  "_index": "courses_v1",
  "_id": "org-42.course-100",
  "_score": 5.21,
  "_source": {
    "tenantId": "org-42",
    "courseId": "course-100",
    "title": "Java và bảo mật ứng dụng",
    "publishedAt": "2026-11-29T09:00:00Z",
    "priceCents": 250000
  },
  "sort": [
    5.21,
    1795942800000,
    "course-100"
  ]
}
~~~

This **illustrative hit** carries three sort values. Never assume dates always return as epoch millis or `_score` is always numeric when sorting by other fields.

Suitable Java DTOs and decoder:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public record CourseHit(
    String courseId,
    String title,
    Instant publishedAt,
    Double score
) {}

public record CourseHitsPage(
    List<CourseHit> items,
    JsonNode lastSort
) {}

public final class CourseHitDecoder {
    private final ObjectMapper mapper;

    public CourseHitDecoder(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public CourseHitsPage decode(
            String json, String authorizedTenant)
            throws IOException {
        JsonNode root = mapper.readTree(json);
        JsonNode hits = root.path("hits").path("hits");
        if (!hits.isArray()) {
            throw new IllegalStateException(
                "Invalid search response");
        }

        List<CourseHit> results = new ArrayList<>();
        JsonNode lastSort = null;
        for (JsonNode hit : hits) {
            JsonNode source = hit.path("_source");
            if (!authorizedTenant.equals(
                    source.path("tenantId").asText())) {
                throw new IllegalStateException(
                    "Cross-tenant search contract violated");
            }
            JsonNode score = hit.path("_score");
            Double scoreValue = score.isNumber()
                ? score.asDouble()
                : null;

            JsonNode dateNode = source.path("publishedAt");
            Instant date = dateNode.isTextual()
                ? Instant.parse(dateNode.asText())
                : null;

            results.add(new CourseHit(
                source.path("courseId").asText(),
                source.path("title").asText(),
                date,
                scoreValue
            ));

            JsonNode sort = hit.path("sort");
            lastSort = sort.isArray()
                ? sort.deepCopy()
                : null;
        }
        return new CourseHitsPage(
            List.copyOf(results), lastSort);
    }
}
~~~

**Key point:** the decoder preserves the raw **`JsonNode` sort values** from the response instead of reconstructing timestamp strings or rounding doubles. Validate response shapes and mappings per contract; this sketch simplifies missing title/courseId checks and omits signed cursor encoding.

In a complete API, return a continuation token only when a next page may exist per contract; a `sort` array on the last hit alone does not prove more hits follow. You can fetch `pageSize + 1` hits and return `pageSize`, or manage `search_after`/PIT windows appropriately.

**The decoder's tenant check is a contract-violation safety net**, not a substitute for pre-query authorization and query filters—an un-filtered query has already scanned unauthorized documents before the decoder catches it.

## 14. Tenants, Access Control, and Sensitive Data

Multi-organization applications store multiple tenants' courses in one search index. A `tenantId` filter is mandatory, yet does not establish which organization an HTTP caller belongs to.

~~~text
Request: /orgs/org-B/courses/search?q=java
Authenticated user: member of org-A

WRONG:
  tenantId = route param org-B
  -> query filter tenantId=org-B
  -> search returns org-B data.

RIGHT:
  authenticate user
  -> authorize permission to view org-B catalog
  -> only if permitted, build query with tenantId=org-B
  -> add status/visibility filters
  -> search + map DTO.
~~~

Tenant scoping applies not only to main hits: **autocomplete, suggest, related courses, facets, total hits, aggregations, exports, multi-search, pagination tokens, PIT, and vector/hybrid search** all need identical boundaries. Putting `tenantId` only in `post_filter` filters hits while still **aggregating across other tenants**.

### 14.1. Never Return Raw Documents Unnecessarily

Restricting `_source` fields trims payloads, yet **does not create access control** if credentials can read an index holding sensitive records. Keep unnecessary PII out of search projections. For field/document-level security, check license/edition/version support in your Elasticsearch/OpenSearch deployment rather than assuming it exists by default.

### 14.2. Indexing Lag and Current Permissions

Suppose a course flips from PUBLISHED to PRIVATE at 10:00 while events lag. At 10:00:02, `status=PUBLISHED` filtering still returns the stale hit. Therefore:

1. Search APIs return only metadata allowed under visibility policies.
2. Endpoints for video streaming, enrollment, or payment must check **authoritative state and current authorization**.
3. Indexers must handle delete/private events, revisions, and out-of-order delivery to avoid resurrecting hidden records.
4. For sensitive content, keep a public index containing solely public items and fail closed when strong freshness is needed.

**Syntactically valid exact filters do not eliminate indexing lag.** Consistency and authorization are independent requirements.

## 15. Troubleshooting and Operational Optimization

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| "bao mat" misses "bảo mật" | Index vs. search analyzer mismatch | Check `_analyze`; reindex if mapping changed |
| `term` on `title` misses | `title` is analyzed `text` | Use `match` or a `keyword` subfield |
| Status filter case mismatch | Unnormalized `keyword` | Standardize enum casing across writers and queries |
| Title sort fails | Sorting on `text` without sortable subfield | Use `title.raw` or dedicated sort key |
| Prices sort wrong | Price mapped as `keyword` | Map as numeric (`long`) |
| PRIVATE appears in results | Event lag or missing filter | Verify source/permissions and pipeline |
| Duplicate hits across pages | Missing tie-breaker / live mutations | Add deterministic sort tie-breaker, `search_after`/PIT |
| Null `publishedAt` sorts first | Missing `missing` policy | Set `missing=_last`; backfill data where needed |
| Facets leak other tenants | Tenant placed only in `post_filter`/agg scope | Move tenant filter into shared query context |
| Score is `null` when sorting by price | Engine skips scoring on field sorts | Handle nulls or evaluate `track_scores` |
| Very slow search | Wildcards/fuzziness, deep offsets, wide facets | Enforce query budgets and benchmark |
| Blank `q` errors | Query builder lacks browse mode | Switch to filter-only + NEWEST sort |
| Old docs fail unaccented search | Changed analyzer without reindex | Build v2 index, backfill, swap alias |

### 15.1. Do Not Treat All Search Errors as 0 Hits

| Outcome / Error | Handling Path |
| --- | --- |
| **0 hits with valid response** | Empty list per contract |
| **400 query DSL/mapping** | Fix code/validation/index; never retry infinitely |
| **401/403** | Fix credentials/authorization; never fall back to admin |
| **404 index/alias** | Deployment or configuration bug |
| **429/503 transient** | Bounded retries with backoff/jitter and concurrency caps |
| **Timeout** | Retry reads only within budget; never mask error |
| **Response mapping error** | Alert on schema contract drift; never fake 0 hits |
| **Indexing lag** | Track freshness SLO/reconcile source; never infer auth |

If SDK, service, and gateway each retry independently, attempts multiply during cluster overload. Enforce **end-to-end deadlines, retry budgets, backpressure**, and circuit breakers. Never log raw queries or responses holding emails/PII; log query-shape IDs, duration, status, and `traceId`.

## 16. Testing Every Semantic Against a Real Search Server

Java mocks prove only that code emits expected JSON—**never proving analyzers, scoring, `doc_values` sorts, PIT, or nested mappings behave properly**. Run integration tests against Elasticsearch/OpenSearch matching production's version and config.

### 16.1. Purposeful Test Dataset

| ID | Tenant | Title | Status | Level | Date | Price |
| --- | --- | --- | --- | --- | --- | --- |
| C1 | `org-A` | Java và bảo mật ứng dụng | PUBLISHED | INTERMEDIATE | 29/11/2026 | 250000 |
| C2 | `org-A` | Kỹ thuật Java căn bản | PUBLISHED | BEGINNER | 28/11/2026 | 100000 |
| C3 | `org-A` | Bảo mật hạ tầng | PRIVATE | INTERMEDIATE | 27/11/2026 | 200000 |
| C4 | `org-B` | Java và bảo mật chuyên sâu | PUBLISHED | INTERMEDIATE | 29/11/2026 | 90000 |
| C5 | `org-A` | Thiết kế hệ thống Java | PUBLISHED | INTERMEDIATE | *missing* | 300000 |
| C6 | `org-A` | Java và bảo mật ứng dụng | PUBLISHED | INTERMEDIATE | 29/11/2026 | 180000 |

Dates above are shorthand for readability; store valid ISO timestamps when indexing against `date` mappings. **C1/C6** share nearly identical score and date, exercising the `courseId` tie-breaker. **C4** must be excluded for `org-A` users; **C3** must never appear in public results despite matching text.

### 16.2. Test Matrix

| Test Case | Expected Behavior |
| --- | --- |
| `q=java, tenant=org-A` | Excludes C4 and C3 |
| `q=bao mat` | Matches per real analyzer; tests accented/unaccented |
| `level=INTERMEDIATE` | Excludes C2 |
| `NEWEST` | Sorts date DESC, `courseId` tie-breaker; missing last |
| `PRICE_ASC` | Numeric sort, not lexicographic |
| `RELEVANCE` | Score first, tie-breaker second |
| Empty `q` + `NEWEST` | Valid browse mode |
| Empty `q` + `RELEVANCE` | Builder rejects per contract |
| Unknown sort field | Rejected at enum/DTO before hitting DB |
| HTTP tenant unauthorized | Authorization rejects before query |
| Title longer than `ignore_above` | `title.raw` omitted from index |
| Null `publishedAt` | Missing placement per contract |
| `term` on `title: text` | Differs from analyzed `match` |
| `term` on `status: keyword` | Exact per case/normalization |
| Level facet with tag `post_filter` | Counts stay tenant/status-scoped without leakage |
| Multi-page `search_after` | Zero duplicates/gaps on static dataset |
| Expired PIT | Token rejected or restarted per contract |
| Backend 503 | Never returns HTTP 200 + `[]` |

### 16.3. Java Builder Unit Tests

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class CourseSearchQueryBuilderTest {
    private final CourseSearchQueryBuilder builder =
        new CourseSearchQueryBuilder(new ObjectMapper());

    @Test
    void alwaysScopesTenantAndStatus() {
        var input = new CourseSearchQueryBuilder.Input(
            "java bảo mật",
            CourseSearchQueryBuilder.Level.INTERMEDIATE,
            "vi", null, null,
            CourseSearchQueryBuilder.Sort.RELEVANCE, 20);

        JsonNode root = builder.firstPage("org-A", input);
        JsonNode filters = root.path("query")
            .path("bool").path("filter");
        assertEquals("org-A", filters.get(0)
            .path("term").path("tenantId").asText());
        assertEquals("PUBLISHED", filters.get(1)
            .path("term").path("status").asText());
        assertEquals(20, root.path("size").asInt());
    }

    @Test
    void inputWithQuotesRemainsQueryData() {
        String text = "O'Reilly { \"term\": \"PRIVATE\" }";
        var input = new CourseSearchQueryBuilder.Input(
            text, null, null, null, null,
            CourseSearchQueryBuilder.Sort.RELEVANCE, 10);
        JsonNode q = builder.firstPage("org-A", input);
        assertEquals(text, q.path("query")
            .path("bool").path("must").get(0)
            .path("multi_match").path("query").asText());
        assertTrue(q.path("query")
            .path("bool").path("filter").isArray());
    }

    @Test
    void badPageSizeAndEmptyRelevanceAreRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> builder.firstPage("org-A",
                new CourseSearchQueryBuilder.Input(
                    "java", null, null, null, null,
                    CourseSearchQueryBuilder.Sort.NEWEST, 1000)));
        assertThrows(IllegalArgumentException.class,
            () -> builder.firstPage("org-A",
                new CourseSearchQueryBuilder.Input(
                    "", null, null, null, null,
                    CourseSearchQueryBuilder.Sort.RELEVANCE, 20)));
    }

    @Test
    void newestUsesTieBreaker() {
        JsonNode root = builder.firstPage("org-A",
            new CourseSearchQueryBuilder.Input(
                "", null, null, null, null,
                CourseSearchQueryBuilder.Sort.NEWEST, 10));
        JsonNode sorts = root.path("sort");
        assertEquals("desc", sorts.get(0)
            .path("publishedAt").path("order").asText());
        assertEquals("asc", sorts.get(1)
            .path("courseId").path("order").asText());
    }
}
~~~

These unit tests check only JSON generation and validation. Integration tests must create an index with real mappings, ingest records, perform controlled refresh, execute queries, and inspect analyzers, filters, sort arrays, and responses. Never use unbounded sleeps. Test PIT/`search_after` on your target API version, and never run fault/load tests as admin against production clusters.

## 17. Measuring Relevance Instead of Tuning by Gut Feel

Queries can be **syntactically valid** yet perform poorly:

- Users search `"bảo mật Java"` and an unrelated course ranks first due to excessive popularity boost.
- Unaccented queries miss accented courses.
- Title matches well, yet description repeats tokens and outscores title.
- OR matching returns noisy clutter while AND matching drops useful results.
- Overly high phrase boosts let one short phrase eclipse overall match quality.

Evaluation workflow:

1. Collect **anonymized** real query samples stratified by length, language, and user group.
2. Build a relevance-labeled corpus reviewed by domain experts.
3. Measure **precision@k**, **recall@k**, **nDCG@k**, search success rate, or click satisfaction.
4. Compare query variants against the **exact same document snapshot and index version** so corpus churn does not masquerade as ranking gains.
5. Evaluate accented/unaccented Vietnamese, compound words, proper names, and course codes separately.
6. Track latency, CPU/heap, and overhead from fuzziness, boosts, and aggregations.
7. When changing analyzers, create a new index version, reindex, and validate alias cutover/rollback.

**`_score` is only a technical signal**, not a substitute for learner outcomes. One hand-tested query returning good hits proves nothing across all tenants and millions of documents.

## 18. Checklist for a Search Endpoint

- Are **source of truth**, projection, and freshness SLO clearly defined?
- Do **text/keyword/date/numeric** mappings match access patterns?
- Has the Vietnamese analyzer been checked via `_analyze` on accented/unaccented text and Unicode?
- Do only server-approved fields and boosts participate in full-text scoring?
- Is `tenantId` authorized and always placed inside **`query.filter`**?
- Are `status`/`visibility` mandatory filters, never merely sort keys or `post_filter`?
- Do exact filters use **`term`/`terms`/`range`** on the right field types?
- Do date ranges convert local timezones properly using `[start, end)` bounds?
- Do empty queries switch cleanly to a valid browse mode?
- Are sort modes parsed from enums without raw fields, directions, or scripts?
- Does sorting include a **unique, deterministic tie-breaker** within query scope?
- Are missing fields, `ignore_above`, null scores, and multi-valued sorts contracted?
- Are `pageSize` and `from/size` capped, and does `search_after` reuse exact response sort values?
- If PIT is used, are TTL, token verification, resource caps, and server compatibility handled?
- Do facets, suggestions, total hits, and `post_filter` enforce identical access scopes?
- Does `_source` project only needed display fields without confusing projection with authorization?
- Are 0-hit responses separated from 400/403/429/5xx backend errors?
- Are timeouts, bounded retries, rate limits, and query-shape metrics implemented?
- Are both Java query-builder unit tests and version-matched server integration tests present?
- Are relevance benchmarks and load tests executed prior to analyzer/ranking changes?

## 19. Common Misconceptions

**"Full-text `match` and exact `term` are the same string comparison."** No. `match` runs token analysis whereas `term` looks up exact indexed values per field mapping.

**"Mapping `title` as `keyword` is enough for full-text search."** No. `keyword` handles intact values; `title` needs `text` with a suitable analyzer for full-text.

**"A `status` `term` filter is always case-insensitive."** No. `keyword` is case-sensitive unless normalized explicitly.

**"`match` with `operator=and` searches for an exact phrase."** No. AND requires all tokens to appear anywhere; adjacency requires `match_phrase`.

**"`bool.should` is always mandatory."** No. When `must` or `filter` is present, `should` defaults to `minimum_should_match=0`.

**"Putting `tenantId` in `should` protects tenant isolation."** False. Tenant isolation is a hard boundary requiring `filter` and authorization.

**"Sorting by `_score` alone is enough for stable pagination."** False. Tied scores cause unstable order; add a tie-breaker and consider PIT snapshots.

**"Sorting by `publishedAt` prevents duplicates while data changes."** No. Deterministic sorting does not freeze a mutating dataset.

**"`title.raw` sorts in Vietnamese dictionary order."** Not by default. Keyword sorting follows indexed byte/code-point order; locale collation needs dedicated design.

**"Prices or popularity stored as String still sort numerically."** No. Numeric ordering requires numeric mappings.

**"`size=20` means the engine inspects only 20 documents."** No. Matching, sorting, and aggregations evaluate larger candidate sets.

**"`_source` filtering prevents unauthorized access to other fields."** No. It only trims the returned payload, not index permissions.

**"Facets don't need tenant filters because hits already filter them."** False. Unscoped aggregations leak cross-tenant counts.

**"A hit with `status=PUBLISHED` proves the course is still public at the source."** False whenever indexing lags.

**"Using Jackson JSON builder guarantees every query is safe."** Insufficient. You also need field/operator allowlists, authorization, and resource budgets.

**"A 503 backend failure should return an empty list so the UI stays clean."** False. Distinguish outages from valid zero-match responses.

## 20. Scenario Exercises

**Question 1 — Mapping.** A screen needs keyword search on `title` plus A–Z title sorting. Should `title` be `text` only or `keyword` only? Propose a mapping.

**Question 2 — `match` vs. `term`.** A user types `"bảo mật"`, and code builds a `term` query on `title: text`. Why can results fail to match expectations?

**Question 3 — AND vs. Phrase.** Querying `title` with `operator=and` for `"java bảo mật"` matches a document where the two words sit far apart. Why, and what replaces it when adjacency is needed?

**Question 4 — Vietnamese Analyzer.** Index contains `"Lập trình Java"`, yet `q="lap trinh java"` misses. What should be checked before changing the query?

**Question 5 — Exact State.** `status` was mapped as `text`, and the team runs `term status=PUBLISHED`. Describe the failure and the fix.

**Question 6 — Tenant.** An API takes `tenantId` from the route without checking permissions, putting it inside `bool.filter`. Is it secure?

**Question 7 — `should`.** A `bool` query has `must match title` and `should term tag=security`. Will every hit carry the `security` tag?

**Question 8 — `must_not`.** A PRIVATE document lacks the `restricted` tag while `must_not` excludes only `restricted`. How do you ensure private items never appear?

**Question 9 — Ranking.** Two courses share identical `_score` and `publishedAt`. What happens during multi-page reads if sorting uses only those two fields?

**Question 10 — Keyword Sort.** Does sorting `title.raw ASC` guarantee Vietnamese alphabetical order for accented letters and `đ`? What is needed if the product requires it?

**Question 11 — Date Range.** The UI filters courses published on Nov 29 in `Asia/Ho_Chi_Minh`. Can the backend simply query `2026-11-29T00:00Z` to `2026-11-30T00:00Z`?

**Question 12 — Missing.** A course lacking `publishedAt` appears at the top of the newest-first list. What should the query specify?

**Question 13 — Numeric Sort.** Prices `100`, `20`, and `3` were stored as `keyword`. Why might results fail to sort `3, 20, 100`?

**Question 14 — Deep Pagination.** Frontend wants page 1200 via `from/size`. What are the risks and solutions?

**Question 15 — `search_after`.** The client reconstructs sort values from `_source` rather than reusing `hit.sort`. What can break?

**Question 16 — PIT.** `search_after` has a tie-breaker while the index updates continuously. Can no-duplicate/no-skip paging be promised without a snapshot?

**Question 17 — Facets.** Filters place `tenantId` only in `post_filter` while running a `terms` aggregation on `level`. What data can leak?

**Question 18 — Empty `q`.** Java builder still picks `RELEVANCE` sort and builds `multi_match` with an empty string. How should this be handled?

**Question 19 — Stale Visibility.** A course flipped to PRIVATE in the primary DB before the event reached the index. Is using the search hit to grant video playback valid?

**Question 20 — Java DTO.** Clients are allowed to submit `sortField`, `sortDirection`, and raw Query DSL directly. Which controls are missing?

**Question 21 — Backend Failure.** The search server returns 503. The adapter catches the exception and returns `[]`. What operational and UX issues arise?

**Question 22 — Quality.** The team bumps `title` boost from 4 to 100 because one query looked better. What must be measured and tested before deployment?

### Suggested Answers

1. Map `title: text` for full-text search and `title.raw: keyword` for exact sorting, or add a collation sort key if locale ordering is needed.
2. `term` does not analyze queries like `match`; the `text` field was tokenized/folded, so exact phrase matching via `term` lacks natural search semantics.
3. AND requires only that tokens appear anywhere; use `match_phrase` with `slop` when position and order matter.
4. Inspect mapping, index/search analyzers, `_analyze` tokens, Unicode, folding, compound words, and whether reindexing occurred.
5. `status` should be `keyword`; standardize `PUBLISHED` enums and reindex/migrate mappings if needed.
6. No. Authenticate the user and authorize tenant access before binding `tenantId`; filters are not authorization.
7. Not necessarily. Alongside `must`/`filter`, `should` only boosts unless `minimum_should_match` requires it.
8. Add an explicit `filter status=PUBLISHED`, tenant/visibility checks, and authorization rather than relying on `must_not` tags alone.
9. Relative order between tied hits is nondeterministic across requests, risking duplicates or skips; add `courseId` or a global unique tie-breaker.
10. Not by default. Keyword ordering is not locale collation; build and test product-defined normalization/collation keys.
11. No. Convert **local start-of-day** and **local start-of-next-day** into UTC `Instant`s using `[start, end)`.
12. Set `missing=_last` or filter via `exists` per contract, and repair missing projection data if unexpected.
13. Keyword sorting is lexicographic string order, not numeric; map `priceCents: long`.
14. Deep `from/size` incurs high CPU/heap cost and hits window limits; switch to `search_after` with deterministic sorting and PIT when needed/supported.
15. Formats and types in `sort` can differ from `_source` (epoch millis, numeric mode, score); always pass back exact `hit.sort` values.
16. No. Document edits or score shifts between pages can duplicate or skip hits; use PIT or a bounded snapshot/checkpoint workflow.
17. Aggregations evaluate across multiple tenants even when hits are post-filtered, leaking counts. Keep tenant filters in the shared query context.
18. Switch to browse mode (**filter-only + NEWEST**) or reject with a validation error if `RELEVANCE` requires query text, per contract.
19. No. Live source of truth and authorization decide content access; search hits are only candidates.
20. Missing field/sort allowlist enums, size/query bounds, tenant authorization, query templates, removal of raw DSL/scripts, deadlines, and rate limits.
21. Masks an outage as "no courses found," breaking alerts and misleading users; return a dependency error or documented degraded mode.
22. Evaluate across labeled query sets (precision/nDCG/recall), multiple languages/tenants, track latency/cost, and run A/B or canary tests with rollback.

## Key Takeaways

**Full-text search, exact filtering, and sorting are three distinct decisions coordinating inside one search API.** In Elasticsearch/OpenSearch, use **`text` + `match`/`multi_match`** for content, **`keyword`/`date`/`numeric` + `bool.filter`** for mandatory criteria, and **`sort` on `_score` or suitable fields** for ordering. Mappings, Vietnamese analyzers, boosts, `missing` rules, and tie-breakers determine result quality and stability. For multi-page reads, prefer **`search_after`** (with PIT when needed/supported) carrying exact response sort values rather than deep offsets. In Java, build Query DSL from **validated DTOs/enums**, enforce **tenant/visibility**, bound resource budgets, and separate 0 hits from backend failures. Finally, verify with integration tests, relevance benchmarks, and authoritative checks before actions needing current state or permissions.
