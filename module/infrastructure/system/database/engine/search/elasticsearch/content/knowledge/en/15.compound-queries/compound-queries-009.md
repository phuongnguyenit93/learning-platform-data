# Limiting query complexity and preventing resource-intensive queries from user input

A search API typically receives user-supplied inputs: keywords, filter lists, price ranges, dates, sorting options, and requested result counts. If the application translates those inputs verbatim into Query DSL without limits, a single request can generate thousands of clauses, expand wildcards across many terms, run scripts over large document sets, or produce tens of thousands of aggregation buckets. A syntactically valid query can still spike CPU, heap, I/O, and latency across the entire cluster.

This lesson belongs to the **Compound Queries** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. Its goal is designing a **query budget**, validating query structure and input values, restricting resource-intensive operations, and observing and handling overloaded requests. Examples apply to Query DSL, full-text search, relevance scoring, aggregations, vector search, and Java/Spring Data Elasticsearch applications.

Core principle throughout: **the application decides which fields and operations users are permitted to search**. Never let clients submit arbitrary full Query DSL or Query Strings and forward them straight to Elasticsearch. Input validation, query scope restrictions, and resource limits must be enforced at both the application tier and Elasticsearch.

## 1. Why can search inputs cause overload?

A search request can consume heavy resources in several ways:

| Input pattern | Possible query generated | Risk |
| --- | --- | --- |
| Very long strings | `match`, `query_string`, synonym expansion | Many tokens, many clauses, heavy analysis and search CPU |
| Huge ID lists | `terms` query with tens of thousands of values | Large request, costly rewrite and lookups |
| Wildcards starting with `*` | `*phone`, `*abc*` | Must inspect vast numbers of terms, potentially CPU-heavy |
| Complex regex | `regexp` query with broad patterns | Expensive determinization/rewrite and term expansion |
| Overly broad fuzzy search | High `fuzziness`, long prefix or large expansions | Generates many candidate terms |
| Searching all fields | `multi_match` with `fields: ["*"]` or field expansion | Pulls many fields into the query |
| Heavy nested/join usage | `nested`, `has_child`, `has_parent` | Expensive relationship and join processing |
| Scripts over many documents | `script_score`, script queries | CPU scales with candidate document count |
| Deeply nested aggregations | Multiple nested `terms` buckets | Bucket counts and memory grow combinatorially |
| Deep pagination | Large `from` with large `size` | Each shard must buffer many intermediate hits |
| Multi-field sort/highlight | Many sort keys, highlighting long fields | Increases reading, computation, and response cost |

Not every query in this table is dangerous in every situation. Actual cost depends on mappings, document count, shard count, cardinality, caching, hardware, and execution plan. The goal is to **recognize structures whose cost scales rapidly**, then constrain them according to business needs.

### 1.1. A single query can amplify cost across multiple layers

~~~mermaid
flowchart TD
    A["User input"] --> B["API validation"]
    B --> C["Query builder"]
    C --> D["Query DSL"]
    D --> E["Parse / rewrite / expand"]
    E --> F["Shard execution"]
    F --> G["Merge hits and aggregations"]
    G --> H["Serialize response"]
    H --> I["Client"]
    E --> J["Wildcards / fuzzy / many clauses"]
    F --> K["CPU / heap / I/O / queue"]
    G --> L["Buckets / deep pagination"]
    H --> M["Oversized payload"]
~~~

Limiting only a single layer is insufficient. For example, an API capping request body size at 20 KB while still allowing broad wildcards can let a tiny body trigger an expensive query. Conversely, an inexpensive query returning tens of thousands of hits and large fields still strains network and memory.

## 2. Designing a query budget before building Query DSL

A **query budget** is the set of limits a request must obey before being sent to Elasticsearch. The budget should be grounded in product UX and system capacity rather than arbitrary numbers.

A search budget can include:

| Item | Limit to define | Example enforcement |
| --- | --- | --- |
| Keyword length | Maximum characters and tokens | Max 200 characters and 20 tokens after normalization |
| Searchable fields | Permitted field list | Only `name`, `description`, `brand` |
| Filters | Count and types of filters | Max 10 filters; fields must be on an allowlist |
| Terms list | Number of elements in a list | Max 500 IDs or categories |
| Results | Maximum `size` | Max 100 hits for interactive APIs |
| Pagination | Maximum depth | Use `search_after` for long lists |
| Sort | Allowed fields and directions | `price`, `created_at`, `_score` |
| Aggregations | Aggregation count, buckets, and depth | Only pre-defined facets |
| Fuzzy/wildcard/regex | Whether allowed, plus parameter caps | Disabled by default or limited to specific fields |
| Time | API and Elasticsearch deadlines | Timeout aligned with endpoint SLA |
| Concurrency | Active requests per user/tenant | Semaphore or rate limit |
| Response | Payload size and returned fields | Source filtering, highlight caps |

### 2.1. Budget per use case, not one global number

An autocomplete endpoint may need:

- Short queries, debounced in the UI.
- One or two searched fields.
- At most 10–20 results.
- No aggregations or only a tiny aggregation.
- Short timeout.

An admin reporting page may need:

- Wider date ranges.
- Aggregations by date and category.
- No need to return thousands of documents.
- Longer timeout but lower concurrency.

Two use cases should not share the same query budget. Classify endpoints by **interactivity, priority, data size, and deadline**.

### 2.2. Reject invalid input before sending requests

Examples:

- Empty keyword or punctuation only: prompt user to re-enter.
- `size = -1` or `size = 1000000`: reject or clamp to documented limits.
- `price_min > price_max`: business validation error.
- Sort field not on allowlist: reject.
- Wildcard/regex violating policy: reject or require a different search mode.
- ID list exceeding cap: split into controlled batches or ask user to narrow selection.

Do not silently alter invalid inputs in ways that distort search intent. For safely clampable bounds like `size`, the API may clamp and return metadata informing the client of the applied limit; for invalid business conditions, return a clear validation error.

## 3. Never forward client-submitted Query DSL verbatim

A common but risky design:

~~~text
Client sends arbitrary JSON query
       |
       v
API receives body
       |
       v
Forwards body straight into Elasticsearch request
~~~

If clients can freely specify:

- Query types (`wildcard`, `regexp`, `script_score`, `nested`, ...).
- Arbitrary field names.
- Unbounded clause counts.
- Unbounded `size`, `from`, `aggs`, `highlight`, `sort`.
- Scripts or arbitrary query-string syntax.

then the API has handed nearly total control over query cost to the client.

A better design:

~~~mermaid
flowchart TD
    A["Structured Request DTO"] --> B["Validate types and values"]
    B --> C["Check field / operator allowlist"]
    C --> D["Apply query budget"]
    D --> E["Server-side query builder"]
    E --> F["Controlled Query DSL"]
    F --> G["Elasticsearch"]
    B -->|Invalid| H["400 Validation Error"]
    C -->|Not allowed| H
    D -->|Exceeds budget| I["413 / 422 / 429 per API policy"]
~~~

The client only sends business parameters like `keyword`, `category`, `priceRange`, `sort`, and `pageToken`; the server constructs the DSL structure. Field names and operators come exclusively from application allowlists.

### 3.1. Allowlists matter more than blacklists

A blacklist like "ban `script` and `regexp`" easily misses new query types or equivalent workarounds. An allowlist explicitly defines what the API supports:

| Component | Example allowlist |
| --- | --- |
| Search fields | `name`, `description`, `brand` |
| Filter fields | `category`, `status`, `price`, `created_at`, `in_stock` |
| Operators | `match`, `term`, `terms`, `range` per field |
| Sort | `price asc/desc`, `created_at desc`, `_score desc` |
| Aggregations | Predefined `categories`, `brands`, `price_ranges` |
| Page size | 10, 20, 50, max 100 |

Not every field should accept every operator. For instance, `match` suits `text`; `term` suits `keyword`, boolean, or numeric exact matching; `range` applies only to range-capable types with matching semantics.

### 3.2. Field names are not ordinary values

You cannot protect field names merely by escaping values. Field names, sort directions, aggregation types, and query operators are **DSL structure**. Map them from enums or allowlists:

~~~java
enum ProductSort {
    PRICE_ASC,
    PRICE_DESC,
    NEWEST,
    RELEVANCE
}
~~~

The server then translates the enum into fixed field names and sort orders. Never interpolate request-supplied field names into query JSON.

## 4. Restricting potentially resource-intensive queries

Elasticsearch provides a cluster setting:

~~~http
GET /_cluster/settings?include_defaults=true&filter_path=*.search.allow_expensive_queries
~~~

`search.allow_expensive_queries` controls whether queries classified by Elasticsearch as expensive are allowed to run. In a test environment, you can configure:

~~~http
PUT /_cluster/settings
Content-Type: application/json

{
  "persistent": {
    "search.allow_expensive_queries": false
  }
}
~~~

This is a cluster-wide setting and can affect multiple applications sharing the cluster. **Test only in a lab environment or after evaluating all workloads**, since existing queries may be rejected. Reset according to operational policy after testing:

~~~http
PUT /_cluster/settings
Content-Type: application/json

{
  "persistent": {
    "search.allow_expensive_queries": null
  }
}
~~~

This setting does not replace API validation, nor does it block every expensive query. Which queries are affected depends on query type, mapping, and Elasticsearch version; check documentation for your deployed release.

### 4.1. Wildcards and regexp

Wildcard queries accept patterns:

~~~json
{
  "query": {
    "wildcard": {
      "sku": {
        "value": "*phone*"
      }
    }
  }
}
~~~

Patterns starting with `*` or `?` can require scanning vast numbers of terms. Regex can be even heavier:

~~~json
{
  "query": {
    "regexp": {
      "sku": {
        "value": ".*phone.*"
      }
    }
  }
}
~~~

Recommendations:

- Disallow arbitrary wildcards/regex on standard search endpoints.
- Disallow leading wildcards unless genuinely required by the use case.
- Cap pattern length and call frequency.
- Permit only on appropriately designed fields; benchmark with realistic cardinality data.
- Consider `prefix`, `index_prefixes`, `search_as_you_type`, or the `wildcard` field type depending on use case.
- Use `search.allow_expensive_queries` as an extra guardrail, never as the sole defense.

The `wildcard` field type is optimized for certain pattern-matching workloads over long machine-generated strings; it does not make every pattern free. Test with exact queries, mappings, and versions.

### 4.2. Prefix queries and autocomplete

Prefix query:

~~~json
{
  "query": {
    "prefix": {
      "name": {
        "value": "blue"
      }
    }
  }
}
~~~

Prefix on a `text`/`keyword` field may need to expand across many terms. If the feature is autocomplete, consider:

- `search_as_you_type` mapping.
- Edge n-grams with bounded `min_gram`/`max_gram`.
- `index_prefixes` on `text` fields where suitable.
- Completion suggester for curated suggestion lists.

Never send a prefix query for an empty string. An empty prefix can equate to matching nearly every term and generate heavy load.

### 4.3. Fuzzy queries

Fuzzy search helps tolerate typos:

~~~json
{
  "query": {
    "fuzzy": {
      "name": {
        "value": "bluetooh",
        "fuzziness": "AUTO",
        "prefix_length": 2,
        "max_expansions": 25
      }
    }
  }
}
~~~

Cost scales with candidate terms and expansion settings. Follow these practices:

- Enable only on appropriate `text` fields.
- Use `AUTO` or low edit distances aligned with language and UX.
- Set bounded `prefix_length` and `max_expansions`.
- Do not enable fuzziness simultaneously across dozens of fields on every request.
- Do not run fuzzy matching when keywords are too short.

Fuzzy queries are not semantic search; they handle character edit distance. Never use them as a substitute for synonyms or vector search.

### 4.4. Query string and simple query string

`query_string` supports rich syntax such as AND/OR, parentheses, wildcards, field scoping, and other operators. This suits advanced search tools but exposes a broad input surface requiring control.

~~~json
{
  "query": {
    "query_string": {
      "query": "name:(bluetooth AND headset) AND price:[100000 TO 2000000]",
      "default_field": "name"
    }
  }
}
~~~

`simple_query_string` has a more forgiving syntax and ignores certain syntax errors instead of throwing exceptions like `query_string`:

~~~json
{
  "query": {
    "simple_query_string": {
      "query": "bluetooth +headset -wired",
      "fields": ["name", "description"],
      "default_operator": "and"
    }
  }
}
~~~

Despite its name, `simple_query_string` can still produce many terms/clauses and expand across many fields. If a product only needs a standard search box, server-constructed `match`/`multi_match` is much easier to bound. If advanced syntax is exposed, limit string length, fields, operators, token counts, and timeouts; never let users specify arbitrary fields.

### 4.5. Multi-match across many fields

`multi_match` conveniently searches one string across multiple fields, yet query complexity grows with field count:

~~~json
{
  "query": {
    "multi_match": {
      "query": "bluetooth headset",
      "fields": ["name^3", "brand", "description"]
    }
  }
}
~~~

Avoid `fields: ["*"]` on public endpoints. Mapping changes can expand the number of queried fields without any client code change. Use an explicit field list and re-test whenever adding multi-fields.

## 5. Limiting clause counts and terms lists

Query DSL allows combining many clauses via `bool`, `terms`, `multi_match`, synonyms, and query rewrites. As clause count climbs, parsing, rewrite, and execution costs rise.

### 5.1. Bool clauses

Example of a client-driven query with thousands of `should` clauses:

~~~json
{
  "query": {
    "bool": {
      "should": [
        { "term": { "tag": "tag-0001" } },
        { "term": { "tag": "tag-0002" } },
        { "term": { "tag": "tag-0003" } }
      ],
      "minimum_should_match": 1
    }
  }
}
~~~

For a handful of values, this structure is reasonable; for thousands or tens of thousands of values, consider a `terms` query or redesigning the API. Even so, `terms` has its own limits and is not a loophole to bypass the query budget.

In modern Elasticsearch versions, Boolean clause limits are calculated dynamically based on node resources and search thread counts; the legacy `indices.query.bool.max_clause_count` setting has changed/been deprecated or no longer applies depending on version. **Do not rely on raising a legacy setting to accept thousands of clauses.** Check version-specific documentation and keep clause counts within predictable application limits.

### 5.2. Terms query and index.max_terms_count

When matching any of multiple values, use `terms`:

~~~json
{
  "query": {
    "terms": {
      "category": ["audio", "accessory", "gaming"]
    }
  }
}
~~~

The number of values in a `terms` query is bounded by the index setting `index.max_terms_count`. A common default is 65,536 values, though you should verify on your exact version and configuration:

~~~http
GET /products/_settings?include_defaults=true&filter_path=*.settings.index.max_terms_count,*.defaults.index.max_terms_count
~~~

Do not raise the limit very high just to accept arbitrary client lists. Enforce a much lower API cap per use case; if querying large ID sets is genuinely needed, split into batches or rethink the data design. `terms lookup` can pull term lists from another document, though list size and cost still need control.

### 5.3. Synonyms and expansion

A single keyword can expand into many alternatives via synonyms, multi-term queries, or fuzzy expansion. If a query has 20 tokens and each expands into multiple variants, the number of query paths multiplies rapidly.

To keep it under control:

- Curate synonym dictionaries and review rules before release.
- Avoid overly broad synonyms or hard-to-trace recursive synonym chains.
- Use the Analyze API to inspect token graphs.
- Benchmark queries after updating synonyms.
- Limit which fields and query types combine with synonyms.

## 6. Limiting results, pagination, and responses

Even when query execution is cheap, returning too many results slows down requests and consumes memory.

### 6.1. Limiting size and max_result_window

A query like:

~~~json
{
  "from": 0,
  "size": 100000
}
~~~

can be rejected by `index.max_result_window`. A common default for `max_result_window` is 10,000, though check your index settings:

~~~http
GET /products/_settings?include_defaults=true&filter_path=*.settings.index.max_result_window
~~~

Do not increase `max_result_window` merely to support deep pagination. With large `from`, every shard must collect intermediate hits for all preceding pages plus the current page, and the coordinating node must merge them.

### 6.2. Use search_after for deep pagination

For large result sets, consider `search_after` with deterministic sorting and **Point in Time (PIT)**:

~~~http
POST /products/_pit?keep_alive=1m
~~~

After receiving the PIT ID:

~~~http
POST /_search
Content-Type: application/json

{
  "size": 50,
  "pit": {
    "id": "<PIT_ID>",
    "keep_alive": "1m"
  },
  "sort": [
    { "created_at": "desc" },
    { "_shard_doc": "asc" }
  ],
  "query": {
    "term": {
      "status": "active"
    }
  }
}
~~~

Take the `sort` values of the last hit on the current page and pass them into `search_after` on the next request:

~~~json
{
  "search_after": [
    "2026-11-29T10:00:00Z",
    12345
  ]
}
~~~

This is a structural example; actual sort values must come verbatim from the last hit. PIT holds a consistent data view while open; close the PIT when finished:

~~~http
DELETE /_pit
Content-Type: application/json

{
  "id": "<PIT_ID>"
}
~~~

PIT carries context/segment retention costs; set a short, sufficient `keep_alive` and do not leave PITs open indefinitely. For interactive endpoints, cap page counts or pagination token lifetimes.

### 6.3. Limiting total hits

If the UI only needs to know "whether there are more than 10,000 results", exact total counting is unnecessary:

~~~json
{
  "track_total_hits": 10000,
  "size": 20,
  "query": {
    "match": {
      "name": "bluetooth"
    }
  }
}
~~~

`track_total_hits` accepts `false` or a numeric threshold to cap exact hit-counting work. The response indicates total relation as `eq` or `gte`. The UI must interpret accurately whether the count is exact or a lower bound.

### 6.4. Limiting `_source` and highlighting

Do not return the entire document if the UI only needs a few fields:

~~~json
{
  "_source": ["id", "name", "price", "thumbnail"],
  "size": 20,
  "query": {
    "match": {
      "name": "bluetooth"
    }
  }
}
~~~

Highlighting also needs limits on fields, fragment size, and fragment counts:

~~~json
{
  "highlight": {
    "fields": {
      "description": {
        "fragment_size": 120,
        "number_of_fragments": 1
      }
    }
  }
}
~~~

Do not let clients request highlighting on all fields or return huge fragments. Highlighting large fields or many hits increases processing and response overhead.

## 7. Limiting aggregations and buckets

Aggregations can produce massive outputs, particularly when nesting multiple high-cardinality `terms` aggregations.

Example:

~~~json
{
  "size": 0,
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 100
      },
      "aggs": {
        "categories": {
          "terms": {
            "field": "category",
            "size": 100
          }
        }
      }
    }
  }
}
~~~

With 100 brands and up to 100 categories per brand, bucket counts can grow with the product of sizes across levels (plus parent and other buckets). Adding more levels sharply increases memory usage and reduction time.

### 7.1. search.max_buckets

`search.max_buckets` caps the total number of aggregation buckets in a response. A common default is 65,536, though verify for your version:

~~~http
GET /_cluster/settings?include_defaults=true&filter_path=*.search.max_buckets
~~~

Do not raise this limit simply to let deeply nested queries run. Instead, lower `size` per aggregation, select fields with appropriate cardinality, use `composite` aggregations to paginate large bucket sets, or pre-compute summary reports.

### 7.2. Composite aggregation for large bucket sets

If you need to iterate over many groups, `composite` aggregations support bucket pagination via an `after` key:

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "by_brand_category": {
      "composite": {
        "size": 100,
        "sources": [
          { "brand": { "terms": { "field": "brand" } } },
          { "category": { "terms": { "field": "category" } } }
        ]
      }
    }
  }
}
~~~

If the response returns `after_key`, pass it into `after` on the subsequent request. `composite` aggregations help paginate large bucket sets, though page sizes and request counts still require limits.

### 7.3. Disallow arbitrary aggregations

For a product search API, usually only a few facets like category, brand, and price range are needed. The server should construct fixed aggregations or pull definitions from an allowlist. Avoid letting clients pick hundreds of fields or build arbitrary nested aggregation trees.

## 8. Nested, join, script, and vector search

Certain query types have costs tied directly to data structure and candidate document counts.

### 8.1. Nested queries

A `nested` query searches nested documents and joins nested matches back to parent documents. When documents hold many nested objects, each object adds indexing and query work.

Limits:

- Use `nested` only when element-level correlation across object arrays is required.
- Cap nesting depth and nested objects per document via mapping settings.
- Filter the candidate set before running complex nested queries.
- Never allow clients to specify arbitrary nested paths.

### 8.2. Join fields and has_child/has_parent

Parent-child relationships in Elasticsearch require joining across related documents in the same index. Queries like `has_child` and `has_parent` can be expensive, especially with many children or wide data distribution.

If data is mostly read together, consider denormalizing into documents or maintaining controlled copies. Do not use joins merely because the source database is relational SQL.

### 8.3. Script queries and script_score

Scripts offer flexible calculations, yet they can execute across many documents:

~~~json
{
  "query": {
    "script_score": {
      "query": {
        "match": {
          "name": "bluetooth"
        }
      },
      "script": {
        "source": "doc.containsKey('popularity') && doc['popularity'].size() != 0 ? doc['popularity'].value * params.weight : 0.0",
        "params": {
          "weight": 0.1
        }
      }
    }
  }
}
~~~

Narrow down the candidate set using queries/filters before running scripts. Use stored scripts or tightly controlled script sources, pass inputs through `params`, and never allow clients to supply script code. Check field presence and handle missing values to avoid runtime exceptions.

### 8.4. Vector search and hybrid search

Vector search resource cost depends on vector count, dimensions, ANN structure, and candidate counts. For `knn`, control:

- `k` and `num_candidates` per use case.
- Vector counts and embedding dimensions.
- Pre-/in-kNN filters as supported by your version.
- Shard counts, replicas, and concurrency.
- Embedding size and model inference latency if the application calls an embedding model.

Do not let clients pass arbitrarily large `k` or `num_candidates` values. In hybrid search, budget both lexical and vector queries; if using rerankers or `script_score`, cap the number of candidates entering the reranking phase.

## 9. Timeouts, partial results, and concurrency limits

### 9.1. Search timeout

The Search API supports a `timeout` parameter:

~~~http
GET /products/_search?timeout=2s
Content-Type: application/json

{
  "size": 20,
  "query": {
    "match": {
      "name": "bluetooth"
    }
  }
}
~~~

Timeouts help bound waiting time at the search layer, with important caveats:

- It is not a hard real-time guarantee down to the exact millisecond.
- Elasticsearch may return partial results and set `timed_out: true` depending on `allow_partial_search_results`.
- Clients must inspect `timed_out`, `_shards.failed`, and response status.
- Timeouts do not replace rate limiting, concurrency control, or query budgets.

If an API requires complete results, explicitly define how to handle partial responses: return a retryable error, flag incomplete status, or accept partial data per use case. Never display partial aggregations as exact numbers without warning.

### 9.2. Rate limiting and concurrency at the application layer

Enforce rate limits by:

- User or API key.
- Tenant.
- Endpoint/search profile.
- Query expense tier.
- Overall service concurrency.

A lightweight request may be allowed higher concurrency than a heavy aggregation request. Use token buckets, leaky buckets, or semaphores per endpoint group. When limits are exceeded, return HTTP 429 from the API gateway/service with appropriate retry guidance.

Do not allow a single tenant to send unlimited requests simply because each individual request is valid.

### 9.3. Circuit breakers and backpressure

When Elasticsearch is overloaded or queues grow, the service should shed or slow incoming work:

1. Cap concurrent search requests.
2. Enforce client-side timeouts and cancellation.
3. On HTTP 429/503, apply backoff with jitter; avoid tight retry loops.
4. Prioritize critical interactive endpoints over batch/reporting jobs during protection mode.
5. Use circuit breakers to temporarily stop calling a failing dependency after repeated errors, then recover gradually.

A circuit breaker is not a reason to silently ignore failed results. The API must return a clear status letting callers know search is temporarily unavailable.

## 10. Lab: building a search API with a query budget

Let's create a lab index for products:

~~~http
PUT /products-query-guard-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "brand": { "type": "keyword" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "status": { "type": "keyword" },
      "created_at": { "type": "date" },
      "in_stock": { "type": "boolean" }
    }
  }
}
~~~

Add sample data:

~~~http
POST /products-query-guard-lab/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{"index":{"_id":"p-1"}}
{"product_id":"p-1","name":"Tai nghe Bluetooth chống ồn","brand":"acme","category":"audio","price":1290000,"status":"active","created_at":"2026-11-29T09:00:00Z","in_stock":true}
{"index":{"_id":"p-2"}}
{"product_id":"p-2","name":"Bàn phím không dây","brand":"other","category":"accessory","price":890000,"status":"active","created_at":"2026-11-28T09:00:00Z","in_stock":true}
{"index":{"_id":"p-3"}}
{"product_id":"p-3","name":"Loa Bluetooth mini","brand":"acme","category":"audio","price":590000,"status":"active","created_at":"2026-11-27T09:00:00Z","in_stock":false}
~~~

### Step 1. Define an application-layer request DTO

Example JSON accepted by the API:

~~~json
{
  "keyword": "bluetooth",
  "categories": ["audio"],
  "minPrice": 500000,
  "maxPrice": 2000000,
  "inStock": true,
  "sort": "PRICE_ASC",
  "pageSize": 20
}
~~~

The API **does not accept** an arbitrary `query` object. The server validates:

| Field | Validation |
| --- | --- |
| `keyword` | Max 200 characters; max 20 tokens after normalization; non-empty |
| `categories` | Max 20 items; each item belongs to valid categories |
| `minPrice`, `maxPrice` | Non-negative; min does not exceed max |
| `inStock` | Boolean |
| `sort` | Enum `PRICE_ASC`, `PRICE_DESC`, `NEWEST`, `RELEVANCE` |
| `pageSize` | Default 20, max 100 |

### Step 2. Server builds controlled Query DSL

~~~http
GET /products-query-guard-lab/_search
Content-Type: application/json

{
  "size": 20,
  "track_total_hits": 10000,
  "_source": [
    "product_id",
    "name",
    "brand",
    "category",
    "price",
    "created_at",
    "in_stock"
  ],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": {
              "query": "bluetooth",
              "operator": "and"
            }
          }
        }
      ],
      "filter": [
        { "term": { "status": "active" } },
        { "terms": { "category": ["audio"] } },
        { "range": { "price": { "gte": 500000, "lte": 2000000 } } },
        { "term": { "in_stock": true } }
      ]
    }
  },
  "sort": [
    { "price": "asc" },
    { "product_id": "asc" }
  ]
}
~~~

The query uses only server-permitted fields and operators. `size`, `track_total_hits`, source fields, and sort are likewise server-controlled. In real applications, do not hardcode a filter value like `audio`; the server pulls validated values from the request and serializes safely.

### Step 3. Test inputs that must be rejected

| Input | Reason for rejection or normalization |
| --- | --- |
| `pageSize = 100000` | Exceeds result size limit |
| `sort = "_script"` | Sort field not on allowlist |
| `categories` with 50,000 values | Exceeds terms-list budget |
| `keyword` 50,000 characters long | Exceeds length limit |
| Client sends `script_score` | Query type disallowed by API |
| Client sends `query: {"wildcard": ...}` | API rejects arbitrary Query DSL |
| `minPrice = 2000000`, `maxPrice = 500000` | Invalid price range |

### Step 4. Test expensive query control in the lab

Check the setting:

~~~http
GET /_cluster/settings?include_defaults=true&filter_path=*.search.allow_expensive_queries
~~~

In a dedicated lab cluster, you can temporarily set `search.allow_expensive_queries` to `false` and test query types classified as expensive by your current version. Note the errors and check which queries still run. After the exercise, reset the setting to its inherited value using `null` if no persistent setting was previously configured.

Never make cluster-wide changes in production solely to run lesson experiments.

### Step 5. Test bucket and pagination budgets

Try bounded facet aggregations:

~~~http
GET /products-query-guard-lab/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "categories": {
      "terms": {
        "field": "category",
        "size": 20
      }
    },
    "brands": {
      "terms": {
        "field": "brand",
        "size": 20
      }
    }
  }
}
~~~

These are two independent aggregations with capped bucket counts. When nesting `terms` across multiple fields, calculate expected total buckets and check `search.max_buckets`.

Test deep pagination with a large `from` to observe `max_result_window` limits; then design `search_after` with deterministic sorting and PIT for long pagination flows.

## 11. Java example: validating requests and building queries via allowlists

A request DTO can be validated before calling Elasticsearch:

~~~java
public record ProductSearchRequest(
    String keyword,
    List<String> categories,
    Long minPrice,
    Long maxPrice,
    Boolean inStock,
    ProductSort sort,
    Integer pageSize
) {}

public enum ProductSort {
    PRICE_ASC,
    PRICE_DESC,
    NEWEST,
    RELEVANCE
}
~~~

Example service-layer validation:

~~~java
void validate(ProductSearchRequest request) {
    if (request.keyword() == null || request.keyword().isBlank()) {
        throw new IllegalArgumentException("keyword is required");
    }
    if (request.keyword().length() > 200) {
        throw new IllegalArgumentException("keyword is too long");
    }
    if (request.categories() != null && request.categories().size() > 20) {
        throw new IllegalArgumentException("too many categories");
    }
    if (request.minPrice() != null && request.minPrice() < 0) {
        throw new IllegalArgumentException("minPrice must be non-negative");
    }
    if (request.maxPrice() != null && request.maxPrice() < 0) {
        throw new IllegalArgumentException("maxPrice must be non-negative");
    }
    if (request.minPrice() != null && request.maxPrice() != null
            && request.minPrice() > request.maxPrice()) {
        throw new IllegalArgumentException("invalid price range");
    }
    if (request.pageSize() != null
            && (request.pageSize() < 1 || request.pageSize() > 100)) {
        throw new IllegalArgumentException("pageSize must be between 1 and 100");
    }
}
~~~

In production code, use Bean Validation or a dedicated validator to standardize error responses. Also cap the **token count** after normalizing/tokenizing the keyword, not just character length; a short string can still yield many tokens via tokenizers or synonyms.

Map sort enums to fixed DSL:

~~~java
switch (request.sort()) {
    case PRICE_ASC -> sortBy("price", SortOrder.Asc);
    case PRICE_DESC -> sortBy("price", SortOrder.Desc);
    case NEWEST -> sortBy("created_at", SortOrder.Desc);
    case RELEVANCE -> sortByScoreDescending();
}
~~~

`sortBy` here is an illustrative method on the application's query builder layer. The key takeaway is that **clients cannot supply arbitrary field names or script sorts**.

With Java API Client or Spring Data Elasticsearch:

- Build Query DSL from validated DTOs.
- Use typed builders and pass values via API methods, never string concatenation of JSON.
- Only reference field names on allowlists.
- Cap `size`, `track_total_hits`, aggregations, and highlighting.
- Set client and Search API timeouts matching endpoint deadlines.
- Emit metrics on query profiles, errors, and latency without logging sensitive data.

## 12. Observing resource-intensive queries

You cannot control load effectively without knowing which requests cause it.

### 12.1. Slow logs

Elasticsearch supports shard-level search slow logs. Thresholds can be configured for query phase and fetch phase in index settings per your version. Slow logs help surface:

- Long-running queries.
- Indices/shards with abnormal latency.
- Repeated endpoints or query patterns causing load.
- Queries with expensive aggregations or sorts.

Do not set thresholds too low in production, as log volume can spike sharply. Correlate logs with request IDs, pseudonymized tenant IDs, and endpoint names; never log raw queries containing PII or secrets.

### 12.2. Profile API

The Profile API reveals execution time across query components:

~~~http
GET /products-query-guard-lab/_search
Content-Type: application/json

{
  "profile": true,
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "bluetooth" } }
      ],
      "filter": [
        { "term": { "status": "active" } },
        { "term": { "in_stock": true } }
      ]
    }
  }
}
~~~

Profile adds overhead and produces large detailed output; use it selectively for diagnostics rather than enabling it on every request.

### 12.3. Cluster and thread pools

Useful APIs:

~~~http
GET /_cluster/health
GET /_cat/nodes?v
GET /_cat/thread_pool/search?v
GET /_nodes/stats/jvm,thread_pool,indices,breaker
GET /_cat/indices?v
~~~

Monitor:

- Search thread pool queue and rejections.
- CPU, heap, garbage collection, and memory pressure.
- Circuit breaker trips.
- Search latency, indexing/merge activity, and disk I/O.
- Shard counts, shard sizes, and load distribution.

A single expensive request pattern can back up queues across multiple nodes; correlate endpoints, query classes, and load spikes.

### 12.4. Application-layer logging

Each request should record observability metadata:

- Request ID/correlation ID.
- Endpoint and search profile.
- Keyword character count/token count.
- Filter count, terms count, page size, and aggregation count.
- Time spent building the query, Elasticsearch execution time, and response serialization time.
- Returned hit/bucket counts, timeouts, and errors.

You do not need to log entire raw queries or `_source`. Protect logs like production data and keep only the metadata needed for cost analysis.

## 13. Distinguishing Elasticsearch limits

No single setting guards against every form of expensive query. The following limits protect different resources:

| Setting/parameter | Scope | Protects what | Notes |
| --- | --- | --- | --- |
| `search.allow_expensive_queries` | Cluster | Blocks certain query types classified as expensive | Does not block every expensive query; depends on query/mapping/version |
| `index.max_terms_count` | Index | Number of terms in a `terms` query | APIs should enforce lower budgets per use case |
| `search.max_buckets` | Cluster | Total aggregation buckets in a response | Reduce buckets/depth before raising the limit |
| `index.max_result_window` | Index | Combined `from` + `size` search window | Use `search_after` for deep pagination |
| `index.max_inner_result_window` | Index | Window for inner hits and nested result windows | Check when using nested/inner hits |
| `index.max_regex_length` | Index | Regexp pattern length | Does not replace pattern complexity limits |
| `max_determinized_states` | Query parameter | State limit when compiling regex to an automaton | Available in regexp queries; do not raise arbitrarily |
| `timeout` | Search request | Wait time cap at the search layer | May return partial results; not a hard deadline |
| `track_total_hits` | Search request | Cost of exact total hit counting | Clients must distinguish `gte` vs. `eq` |
| `size` | Search request | Number of hits requested | Enforce API max rather than relying solely on cluster settings |
| Query clause limit | Query execution | Number of clauses allowed after rewrite | Calculation/settings vary by version |

Default values can change across Elasticsearch releases. Before altering any setting, check `include_defaults`, documentation for your deployed version, and current workloads. **Do not raise all limits at once** just to make a rejected request pass.

## 14. Common mistakes when protecting search endpoints

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Letting clients send arbitrary Query DSL | Clients control query structure and cost | Use request DTOs and server-side query builders |
| Only capping HTTP body bytes | Small payloads can still expand into many terms/clauses | Limit tokens, fields, operators, and query classes |
| Blacklisting query types | Easy to miss alternate syntax or query types | Allowlist fields and operators |
| Allowing `fields: ["*"]` | Adding fields to mapping silently expands queries | Maintain explicit field lists |
| Allowing `*term*` wildcards everywhere | Forces scanning vast numbers of terms | Disable by default; restrict fields/patterns |
| Raising `max_result_window` for pagination | High memory and CPU cost at deep `from` | `search_after` + PIT |
| Raising `search.max_buckets` for dashboards | Aggregations can consume excessive heap | Lower cardinality, use `composite` and bucket pagination |
| Setting timeout without checking `timed_out` | Displays partial results as complete results | Inspect timeout flags and shard failures |
| Retrying 429 immediately | Triggers overload feedback loops | Use backoff, jitter, and reduce concurrency |
| Relying solely on `search.allow_expensive_queries` | Cheap individual queries can still overload via volume | Combine query budgets, rate limits, and timeouts |
| Enabling Profile API on every request | Adds overhead and bloats payloads | Profile selectively |
| Using scores to protect access rights | Unauthorized documents can still appear | Separate authorization/security filters |

## 15. Search endpoint design checklist

Before deploying an endpoint to production, verify:

- [ ] Clients send only schema-bound request DTOs, never arbitrary Query DSL.
- [ ] Search fields, filter fields, sort fields, and aggregations use allowlists.
- [ ] Keyword length, token count, and terms lists are bounded.
- [ ] Broad wildcard/regexp/script/fuzzy queries are disallowed unless required by business logic.
- [ ] `size`, pagination, highlighting, and `_source` are bounded.
- [ ] Deep pagination uses `search_after` and PIT where appropriate.
- [ ] Aggregations cap bucket counts and nesting depth.
- [ ] Timeouts and partial-result handling policies are defined.
- [ ] Rate limits/concurrency distinguish tenants and query expense tiers.
- [ ] HTTP 429/503 responses are handled with backoff, never tight retries.
- [ ] Mappings and queries are benchmarked against near-production data.
- [ ] Slow logs, metrics, and correlation IDs are in place for investigation.
- [ ] PII, credentials, and full `_source` are never logged.
- [ ] Query budgets are regression-tested whenever new fields, synonyms, or aggregations are added.

## 16. Self-check questions

1. Why doesn't capping HTTP body size at 20 KB guarantee a cheap query? Give three examples of small queries that can be resource-intensive.
2. Design an allowlist for a product search API: which fields may be matched, filtered, sorted, and aggregated? Why avoid `fields: ["*"]`?
3. A client sends a `terms` filter with 40,000 IDs. Which Elasticsearch limit and which API-tier limit would you check?
4. When can `search.allow_expensive_queries=false` cause an existing query to fail? Why doesn't this setting replace rate limiting?
5. A reporting page nests two levels of `terms` aggregations, each with `size: 1000`. Estimate potential bucket counts and propose ways to reduce load.
6. Why is raising `index.max_result_window` a poor way to let users jump to page 500?
7. Design pagination using PIT + `search_after`. Why are deterministic sorting and closing the PIT necessary?
8. A `script_score` query runs across 5 million documents. How do you narrow the candidate set and constrain inputs?
9. If the Search API returns `timed_out: true` with partial hits, how should the application avoid displaying partial data as complete?
10. When receiving HTTP 429 from Elasticsearch, why can immediate loop retries worsen the outage? Design backoff and concurrency controls.
11. Distinguish query validation, query timeouts, `search.allow_expensive_queries`, and circuit breakers. What resource layer does each protect?
12. Write a request DTO and query builder pseudocode for an API accepting keyword, category, price range, sort, and page size; list which inputs must be rejected.

## 17. Summary

Resource-intensive queries typically stem from **unbounded query expansion, unrestricted fields, deep pagination, high-bucket aggregations, scripts, or concurrency exceeding cluster capacity**. A syntactically valid query is not automatically safe to expose on a public API.

Define a **query budget** per use case; use request DTOs, validation, and allowlists so the server builds Query DSL; restrict wildcards, regex, fuzzy, `terms`, clause counts, result windows, buckets, highlighting, and scripts; use `search_after`/PIT for deep pagination; and enforce timeouts, rate limits, concurrency caps, and backpressure. On the Elasticsearch side, combine `search.allow_expensive_queries` and index/cluster limits with monitoring of slow logs, the Profile API, thread pools, heap, and circuit breakers.

When limits are designed coherently across both the application and the cluster, the system delivers flexible search while minimizing the risk that an abnormal input degrades requests for everyone else. This is essential for running Elasticsearch safely, reliably, and at scale.

### References

- [Elasticsearch – Search settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/search-settings)
- [Elasticsearch – Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search)
- [Elasticsearch – Query and filter context](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-filter-context)
- [Elasticsearch – Query DSL](https://www.elastic.co/docs/reference/query-languages/querydsl)
- [Elasticsearch – Terms query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-terms-query)
- [Elasticsearch – Search pagination](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results)
- [Elasticsearch – Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation)
- [Elasticsearch – Search profiling](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile)
- [Elasticsearch – Search slow log](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/slow-logs)
- [Elasticsearch – Circuit breaker settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/circuit-breaker-settings)
