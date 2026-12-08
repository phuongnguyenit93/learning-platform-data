# Protecting Query Inputs and Limiting Resource-Intensive Requests

## 1. Why Must Search Queries Be Protected?

A search API typically accepts user-supplied values such as keywords, filters, price ranges, dates, sort fields, and result counts. If the backend passes those values straight into arbitrary Query DSL, a small request can force Elasticsearch to scan large amounts of data, expand numerous query branches, run scripts across many documents, or create excessive aggregation buckets.

Risk scenarios:

- A user submits a leading-wildcard pattern starting with an asterisk, forcing the query to inspect many terms.
- A complex regular expression drives up search cost.
- A request asks for tens of thousands of hits or deep pagination via from/size, increasing memory and CPU usage.
- A high-cardinality aggregation generates too many buckets.
- A query executes scripts, joins, or runtime fields across a large document set.
- A tenant alters the index name or omits the tenant filter to search data outside their granted scope.

Query protection combines two layers. The application authenticates callers, validates inputs, and constructs only approved query shapes. Elasticsearch restricts resource-intensive operations, controls memory, and enforces index access privileges.

This lesson explains how to design a search API with explicit boundaries, select safe Query DSL constructs, and monitor requests when the cluster is under load.

### Learning Objectives

After this lesson, you will be able to:

1. Design a search API using allowlists of fields, operators, and sort options.
2. Validate string length, data types, filter counts, and time ranges.
3. Distinguish match, simple_query_string, and query_string.
4. Mitigate risks from wildcard, prefix, fuzzy, regexp, and script queries.
5. Enable or evaluate search.allow_expensive_queries.
6. Bound result sizes, pagination, and aggregation buckets.
7. Properly use timeout, track_total_hits, and max_concurrent_shard_requests.
8. Understand request, parent, and in-flight request circuit breakers.
9. Enforce QPS and concurrency limits at the API gateway or application layer.
10. Isolate tenant data using index privileges, filters, and document-level security.
11. Build search requests using the Elasticsearch Java API Client.
12. Test malicious inputs, heavy load, and timeout scenarios.

## 2. Multi-Layer Protection Model

Browser requests should never go directly to Elasticsearch. The backend must control identity, access rights, and query structure.

```mermaid
flowchart TD
    U["Client / Browser"] --> G["API Gateway<br/>Authentication + Rate Limit"]
    G --> A["Search API"]
    A --> V["Validate DTO<br/>Length / Range / Allowlist"]
    V --> Q["Build fixed Query DSL"]
    Q --> E["Elasticsearch"]
    E --> P["Privileges + Query Limits<br/>Circuit Breakers"]
    P --> R["Bounded Search Response"]
    R --> A
    A --> U
```

| Layer | Responsibility |
| --- | --- |
| API Gateway | Authentication, rate limiting, request body and connection limits |
| Application API | DTO validation, tenant permissions, field and operator checks |
| Query builder | Generates Query DSL from controlled templates |
| Elasticsearch security | Authentication and index privilege boundaries |
| Query settings | Blocks expensive queries, limits buckets and result windows |
| Circuit breakers | Rejects requests risking excessive memory consumption |
| Monitoring | Tracks latency, timeouts, rejections, heap, and slow queries |

No single setting replaces all the layers above. Circuit breakers protect memory but do not know which tenant may view a document; query allowlists prevent arbitrary queries but do not cap requests per second.

## 3. Never Accept Arbitrary Query DSL from Clients

Never design a public endpoint that accepts raw JSON Query DSL and forwards it verbatim to Elasticsearch:

```json
{
  "query": {
    "wildcard": {
      "message": {
        "value": "*"
      }
    }
  },
  "size": 100000,
  "sort": [
    "_script"
  ]
}
```

If an API accepts raw queries, clients can choose indices, fields, query types, scripts, result counts, sorting, aggregations, and pagination.

Instead, define a request DTO with explicit business fields:

```json
{
  "keyword": "wireless keyboard",
  "category": "accessories",
  "minPrice": 20,
  "maxPrice": 150,
  "sort": "newest",
  "page": 0,
  "pageSize": 20
}
```

The backend maps the DTO into a fixed set of Query DSL structures. Users only provide values for permitted parameters.

### 3.1. Allowlists Are Better Than Denylists

An allowlist explicitly specifies what is permitted:

- Searchable fields: name, description.
- Filterable fields: tenant_id, status, category, created_at, price.
- Sort options: newest, price_asc, price_desc, relevance.
- Page size: maximum 50.
- Time range: maximum 90 days for interactive endpoints.
- Operators: match, term, range, and simple_query_string with restricted flags.

Denylists try to strip dangerous strings but easily miss variants, escape syntax, or newly introduced query types.

### 3.2. Separate Values from Structure

Keyword values may come from users after validation. Field names, query types, sort directions, target indices, and script sources must come from backend configuration.

Never assemble JSON or DSL by concatenating raw input strings. Use a JSON serializer or the Java API Client builders to avoid syntax errors and prevent inputs from altering query structure.

## 4. Validating Inputs Before Building Queries

A search DTO needs explicit bounds.

| Input | Recommended Rule |
| --- | --- |
| keyword | Max 128 characters; trim whitespace; reject empty strings if required by endpoint |
| category | Accept only category codes present in the catalog |
| minPrice/maxPrice | Finite non-negative numbers; min no greater than max |
| page | Non-negative integer and cap deep pages |
| pageSize | Between 1 and 50 |
| sort | Allowlist enum |
| fromDate/toDate | Valid format, toDate after fromDate, max span per use case |
| filters | Max filter count; each filter strictly typed |
| fields | Never accept free-form field names from clients |

### 4.1. Checking Keyword Length

Query string length affects the parser, token count, and generated query branches. Limit length before calling Elasticsearch.

Do not check byte length alone. With Unicode, also bound code point or character counts according to application rules.

### 4.2. Checking Filter Counts

A single request might include thousands of small filters. Limit the number of filters, values inside a terms filter, and request nesting depth.

Elasticsearch enforces internal limits for several query types, yet applications still need lower limits suitable for public APIs.

### 4.3. Validating Ranges

Date or numeric ranges need valid lower and upper bounds. Never let clients submit an unbounded time window if the use case only needs the last 30 or 90 days.

If an endpoint needs long historical searches, build a dedicated endpoint with its own quotas, privileges, and timeouts.

## 5. Permit Only Searchable Fields

Never accept arbitrary field names:

```json
{
  "field": "some_internal_field",
  "value": "..."
}
```

Replace with an enum or server-side mapping:

```java
enum SearchField {
    NAME,
    DESCRIPTION
}

String[] fieldsFor(SearchField field) {
    return switch (field) {
        case NAME -> new String[] {"name"};
        case DESCRIPTION -> new String[] {"description"};
    };
}
```

For full-text search, select only appropriate text fields. For exact filters, use keyword or appropriately mapped fields. Never search across all fields by default.

### 5.1. Avoid Defaulting to All Fields

Query string queries can rely on index.query.default_field. Default wildcard field patterns can expand across many eligible fields. When mappings contain numerous fields, a simple keyword can generate a wide query.

Explicitly declare fields in the query and in index templates if the application relies on a default field.

### 5.2. Sorting Also Requires an Allowlist

Never accept free-form sort field names. Sorting on fields without doc values or fields with unsuitable cardinality/types can consume heavy resources or fail.

Use an enum like newest, price_asc, price_desc and map each enum value to a verified field.

## 6. Match Query, simple_query_string, and query_string

These three search options offer different levels of control.

| Query | How It Works | Recommendation |
| --- | --- | --- |
| match | Analyzes text into terms and searches via the analyzer | Default choice for simple search boxes |
| simple_query_string | Supports limited syntax, ignores syntax errors | Use when controlled user syntax is desired |
| query_string | Rich, strict syntax parser that errors on invalid syntax | Avoid directly in public search boxes |

### 6.1. Match Query

```http
POST /products-read/_search
{
  "query": {
    "match": {
      "name": {
        "query": "wireless keyboard",
        "operator": "and"
      }
    }
  }
}
```

The client supplies only the keyword string. The backend controls fields, operators, and options.

### 6.2. Simple Query String

If the product needs quoted phrases or basic operators, simple_query_string has a more fault-tolerant parser than query_string:

```http
POST /products-read/_search
{
  "query": {
    "simple_query_string": {
      "query": "wireless keyboard",
      "fields": [
        "name^3",
        "description"
      ],
      "default_operator": "and",
      "flags": "OR|AND|PHRASE"
    }
  }
}
```

Flags allow only a subset of operators. The example above disables prefix, fuzzy, and NOT. Verify flag syntax against your running version.

simple_query_string ignores invalid syntax instead of throwing parse errors. That does not make every input cheap or safe: enabling wildcards, prefixes, or fuzzy matching still allows expensive queries.

### 6.3. Why Avoid query_string in Search Boxes?

query_string supports rich syntax including field selection, boolean operators, wildcards, and ranges. Syntax mistakes cause requests to fail. Elastic does not recommend it for typical search boxes.

If user query syntax is unnecessary, use match or multi_match. If user syntax is needed, prefer simple_query_string and restrict flags, fields, and input length.

### 6.4. Avoid Ambiguity Between the q Parameter and Body Queries

The Search API supports both the q query string parameter and a request body query. If both are sent, q takes precedence. Backend APIs should standardize on one method, typically body Query DSL for strict structural control.

## 7. Protecting Wildcard and Prefix Queries

Wildcard queries support two special characters:

- `*`: matches zero or more characters.
- `?`: matches a single character.

Leading-wildcard patterns like `*phone` can examine many terms and are generally costlier than prefix queries with a fixed prefix.

Risky pattern example:

```json
{
  "query": {
    "wildcard": {
      "sku": {
        "value": "*123*"
      }
    }
  }
}
```

### 7.1. Mitigation Approaches

- Do not allow clients to submit free-form wildcard patterns without a clear use case.
- If prefix lookup is all that is needed, use prefix with a minimum prefix length.
- For search-as-you-type, design mappings with search_as_you_type or index_prefixes.
- For substring search, consider n-grams or the wildcard field type tuned to the workload instead of arbitrary term scans.
- Enforce limits on pattern length and wildcard operator count.

### 7.2. Do Not Confuse the wildcard Field Type with wildcard Queries

The wildcard field type is designed for certain wildcard and regexp patterns. It can make those queries more efficient than other field types, but does not make every pattern zero-cost. Still check pattern shapes, data size, and latency.

## 8. Protecting Regexp and Fuzzy Queries

Regexp queries use Lucene regular expressions. Patterns with many branches, wildcards, or complex structures can drive up search cost.

Example:

```json
{
  "query": {
    "regexp": {
      "product_code": {
        "value": ".*(abc|def|ghi).*"
      }
    }
  }
}
```

Never accept arbitrary regexps from clients. If the product genuinely requires pattern matching, design a smaller syntax, validate patterns, limit length, and allow only designated fields.

### 8.1. Fuzzy Queries

Fuzzy queries find terms within an edit distance. Higher fuzziness and term expansion counts raise cost.

If enabling fuzzy matching via simple_query_string, limit fuzzy_max_expansions, prefix length, and edit distance as needed. Never let clients choose unbounded expansions.

### 8.2. Regex in Painless Differs from regexp Queries

Painless has separate limits for regular expressions inside scripts. Do not confuse script regex limits with regexp queries over the term dictionary. They serve different purposes and use different settings.

## 9. Blocking Expensive Queries at the Cluster Level

Elasticsearch provides the `search.allow_expensive_queries` setting.

When set to `false`, Elasticsearch blocks several queries classified as expensive. The current list includes:

- Script queries.
- Fuzzy queries.
- Regexp queries.
- Prefix queries in cases without suitable optimizations.
- Wildcard queries when not targeting a wildcard field.
- Range queries on text and keyword fields.
- Joining queries.
- Queries on runtime fields.
- Certain per-document expensive queries such as script_score and percolate.

Exceptions depend on field types and mapping configurations; verify against documentation for your current version.

### 9.1. Dynamic Configuration

On Elastic Stack deployments supporting this setting:

```http
PUT /_cluster/settings
{
  "persistent": {
    "search.allow_expensive_queries": false
  }
}
```

This setting updates dynamically without restarting. Changing it requires the cluster manage privilege.

### 9.2. Checking Current Value

```http
GET /_cluster/settings?include_defaults=true&flat_settings=true
```

Look for search.allow_expensive_queries under persistent, transient, or defaults.

### 9.3. Not All Deployments Allow Configuring It

Elastic Cloud Serverless does not permit configuring search.allow_expensive_queries. When running on Serverless, rely on query allowlists, access controls, input limits, and proper index design.

### 9.4. Test Before Enabling

Some use cases may depend on fuzzy, wildcard, script, or join queries. Inventory queries, test on staging, and address affected APIs before rolling this setting out to production.

## 10. Script Queries and script_score

Script queries execute scripts to decide whether documents match. Scripts may run across many documents and incur heavy cost.

Example:

```json
{
  "query": {
    "script": {
      "script": {
        "source": "doc['price'].value < params.max_price",
        "params": {
          "max_price": 100
        }
      }
    }
  }
}
```

Whenever possible, use a range query on an indexed field:

```json
{
  "query": {
    "range": {
      "price": {
        "lt": 100
      }
    }
  }
}
```

### 10.1. Never Accept Script Source from Clients

Clients may pass parameter values only. Script sources must be managed, reviewed, and deployed by the backend. Stored scripts centralize script sources but do not make an expensive script free.

### 10.2. Use params Instead of String Concatenation

Pass variable values via params. This avoids generating distinct script sources per value and improves script compilation caching.

### 10.3. Prefer Mappings and Specialized Queries

When conditions can be expressed with term, range, exists, or bool filters on indexed fields, prefer native queries over scripts. Runtime fields and script_score must also fit within latency budgets.

## 11. Limiting Result Counts and Pagination

The Search API defaults to returning 10 hits. The `index.max_result_window` index setting typically defaults to 10,000.

`from` and `size` are convenient for shallow pagination:

```http
POST /products-read/_search
{
  "from": 0,
  "size": 20,
  "query": {
    "match": {
      "name": "keyboard"
    }
  }
}
```

For deep pages, however, each shard must retain hits for the current page plus all preceding pages to coordinate results. This increases memory and CPU usage.

### 11.1. Set a Maximum Page Size

For example, the API allows pageSize from 1 to 50 and a maximum page of 10. Specific thresholds should reflect UX and benchmarks.

Do not raise index.max_result_window to hundreds of thousands just to support deep pagination. Doing so makes requests resource-intensive.

### 11.2. Use search_after for Deep Pagination

search_after uses sort values from the last hit of the previous page to fetch the next page. Query and sort must remain identical.

First page example:

```http
POST /products-read/_search
{
  "size": 50,
  "query": {
    "match": {
      "name": "keyboard"
    }
  },
  "sort": [
    {
      "created_at": "desc"
    },
    {
      "product_id": "asc"
    }
  ]
}
```

Each hit in the response includes a sort array. Pass the last hit's sort array in the subsequent request:

```json
{
  "search_after": [
    "2026-11-29T10:00:00Z",
    "product-0099"
  ]
}
```

Sorting needs a stable, unique tie-breaker. Do not rely on Lucene internal doc IDs, as order can differ across replicas.

### 11.3. Combine with Point in Time

If the index changes while a user pages through results, hits can duplicate or disappear. Point in Time (PIT) preserves a consistent snapshot for a short period.

General flow:

1. Open a PIT for the backend-selected index/alias.
2. Search the first page using the PIT and sort.
3. Extract sort values from the last hit.
4. Send the next search using the same query, sort, PIT, and search_after.
5. Extend keep_alive while paging.
6. Close the PIT when finished or when the session ends.

Do not let clients pick index paths or hold PITs indefinitely. Limit concurrent PITs and keep_alive durations.

## 12. Limiting Aggregation Buckets

Aggregations can generate many buckets, especially terms aggregations on high-cardinality fields or deeply nested aggregations.

The `search.max_buckets` setting limits buckets in a single response. The current default value is 65,536.

Example setting a lower cluster-wide cap:

```http
PUT /_cluster/settings
{
  "persistent": {
    "search.max_buckets": 20000
  }
}
```

Choose thresholds based on memory, shard count, aggregation shapes, and SLAs. This setting is a guardrail; it does not replace sound aggregation design.

### 12.1. Cap terms Size

Never allow clients to pass terms.size of tens of thousands when the endpoint only needs top 10 or top 20.

```json
{
  "size": 0,
  "aggs": {
    "top_categories": {
      "terms": {
        "field": "category.keyword",
        "size": 20
      }
    }
  }
}
```

### 12.2. Use Composite Aggregations to Paginate Many Buckets

When business logic needs to iterate through all buckets, composite aggregations support pagination with after_key instead of producing one massive response.

### 12.3. Restrict Nested Aggregations

Each aggregation level multiplies bucket counts. For example, 100 categories × 100 brands × 100 regions can create up to one million potential buckets before nested metrics run.

Design endpoints to return only necessary analytical dimensions. If users need drill-downs, issue bounded sequential requests rather than building huge aggregation trees.

### 12.4. Bound top_hits and cardinality

Cap top_hits.size, returned fields, and metrics per bucket. Cardinality aggregations can consume significant memory; do not expose unbounded precision thresholds to clients.

## 13. Limiting Terms and Regex Inputs

Useful index-level limits:

| Setting | Meaning | Common Default |
| --- | --- | ---: |
| index.max_terms_count | Maximum terms in a terms query | 65,536 |
| index.max_regex_length | Regex/prefix length in supported contexts | 1,000 |
| index.max_result_window | Limit on from + size | 10,000 |
| index.max_inner_result_window | Limit on inner hits/top hits in applicable contexts | 100 |

Values represent current documentation defaults and may vary by version and actual index settings. Applications should impose tighter limits tailored to each endpoint.

### 13.1. Terms Queries Are Not Unbounded Lists

If clients pass tens of thousands of IDs, large request bodies and query expansion increase cost. Cap ID counts at the API layer and consider bulk lookups or an appropriate ingest model.

### 13.2. Do Not Rely on Regex Length Alone

A short pattern can still be complex. Length limits are just one layer; also bound query types, pattern shapes, fields, and execution time.

## 14. Timeouts and Partial Results

The Search API accepts a timeout parameter. Example:

```http
POST /products-read/_search?timeout=250ms
{
  "size": 20,
  "query": {
    "match": {
      "name": "keyboard"
    }
  }
}
```

Search timeout applies per shard during the query phase. It is not an end-to-end deadline spanning the API gateway, application, and response serialization.

If a shard does not finish within the time limit, the response may return partial results with:

```json
{
  "timed_out": true,
  "_shards": {
    "total": 5,
    "successful": 4,
    "skipped": 0,
    "failed": 0
  }
}
```

### 14.1. Handling timed_out

The backend must inspect timed_out and shard status. If a business API requires complete results, do not silently serve partial results as though the search completed.

You can set allow_partial_search_results=false on requests to fail on shard timeouts or failures rather than accepting incomplete results.

### 14.2. Cluster Default Timeout

Stack deployments can configure search.default_search_timeout as a fallback timeout. This provides a default for new search requests; per-request timeouts can still be set per endpoint.

```http
PUT /_cluster/settings
{
  "persistent": {
    "search.default_search_timeout": "1s"
  }
}
```

Do not pick an overly aggressive timeout merely to lower latency numbers. Too short a timeout causes many requests to fail during busy cluster periods.

### 14.3. Application and Gateway Timeouts

Layer deadlines consistently:

- Gateway timeout greater than or equal to the application budget.
- Application budget leaves time for validation, calling Elasticsearch, and serializing responses.
- Elasticsearch shard timeout is smaller than the total application budget.
- Retries stay within the overall deadline without extending requests indefinitely.

## 15. terminate_after Is Not a Timeout

`terminate_after` limits how many documents are collected per shard before stopping early.

Example:

```http
POST /products-read/_search
{
  "size": 20,
  "terminate_after": 1000,
  "query": {
    "term": {
      "status": "active"
    }
  }
}
```

This setting imposes no time limit. It also applies per shard, and Elasticsearch collects documents before sorting.

If a request requires accurate sorted top-N results, terminate_after can alter results because early termination happens before sorting the full match set. Use cautiously and do not substitute terminate_after for timeout.

## 16. Reducing Search Request Cost

Several Search API options help bound cost:

| Parameter | Purpose | Notes |
| --- | --- | --- |
| size | Number of hits returned | Bounded per endpoint |
| track_total_hits | Whether to count exact total hits | Use false or a numeric cap when exact totals are unnecessary |
| timeout | Bounds query phase duration per shard | Can return partial results |
| max_concurrent_shard_requests | Limits concurrent shard requests per node for one search | Not a global API rate limit |
| batched_reduce_size | Limits shard results reduced per batch on coordinating node | Helpful when searches fan out to many shards |
| allow_partial_search_results | Allows or rejects partial results | Choose per endpoint semantics |

### 16.1. Do Not Count Exact Total Hits Unless Needed

```http
POST /products-read/_search
{
  "size": 20,
  "track_total_hits": false,
  "query": {
    "match": {
      "name": "keyboard"
    }
  }
}
```

If the UI only needs next/previous buttons, exact hit totals may be unnecessary. If exact counts are required, consider a finite threshold or a separate quota-protected count endpoint.

### 16.2. Limiting Shard Concurrency

The max_concurrent_shard_requests parameter caps how many shard requests a single search executes concurrently per node. The current default is typically 5.

```http
POST /products-read/_search?max_concurrent_shard_requests=3
{
  "size": 20,
  "query": {
    "term": {
      "status": "active"
    }
  }
}
```

This limits the burst impact of a single wide fan-out search, but does not cap total concurrent requests sent by many clients.

### 16.3. Limiting Shard Fan-Out

A search targeting too many indices or shards consumes CPU and memory even when each shard query is simple. Use specific aliases, date ranges, proper routing, and `action.search.shard_count.limit` when supported by the deployment. That setting caps how many shards one search request can hit and rejects requests exceeding the limit.

Never let clients search across wildcards or all indices.

## 17. Memory-Protecting Circuit Breakers

Elasticsearch uses multiple circuit breakers to prevent operations from consuming excessive memory. When a breaker trips, Elasticsearch rejects the operation instead of allocating more memory.

| Breaker | Purpose |
| --- | --- |
| Parent breaker | Tracks total accounted memory across child breakers |
| Request breaker | Bounds per-request data structures, such as aggregation memory |
| In-flight requests breaker | Bounds estimated memory of requests currently being received over HTTP/transport |
| Fielddata breaker | Prevents fielddata loading from exceeding limits |
| Script compilation breaker | Caps inline script compilation rate |

Circuit breakers do not track all memory inside Elasticsearch. They are protective guardrails, not guarantees that a node can never hit OutOfMemoryError.

### 17.1. Parent Breaker

Key settings:

- indices.breaker.total.use_real_memory
- indices.breaker.total.limit

In current default configurations, the parent breaker typically uses real memory with a default threshold of 95% of JVM heap. If real memory tracking is disabled, the default limit is typically 70% of heap. Never alter breaker limits without understanding the memory profile and child breakers.

### 17.2. Request Breaker

The request breaker tracks estimated memory for per-request data structures such as aggregations.

indices.breaker.request.limit typically defaults to 60% of JVM heap. When exceeded, requests fail with a circuit breaking exception.

Reducing aggregation buckets, shard fan-out, and response sizes is usually more effective than raising breaker limits.

### 17.3. In-Flight Request Breaker

This breaker estimates memory of requests currently arriving at the HTTP or transport layer based on content length and overhead.

network.breaker.inflight_requests.limit defaults are typically bounded by the parent breaker. Very large request bodies can be rejected before queries even execute.

### 17.4. Fielddata Breaker

Fielddata can consume large heap amounts when sorting or aggregating on unsuitable text fields. Use keyword fields with doc values for aggregations and sorting instead of enabling fielddata on text fields unless there is a clear reason and benchmark.

### 17.5. Script Compilation Breaker

Never generate different script source strings for each request value. Place dynamic values in params, reuse script sources, and consider stored scripts. This reduces compilation churn.

## 18. Monitoring Circuit Breakers and JVM Pressure

Read breaker stats:

```http
GET /_nodes/stats/breaker
```

Monitor JVM stats:

```http
GET /_nodes/stats/jvm
```

Monitor the search thread pool and rejected tasks:

```http
GET /_nodes/stats/thread_pool
```

Monitor index search slow logs when pinpointing slow queries. Combine latency, took, timeouts, rejected counts, and memory pressure to identify load-inducing endpoints.

### 18.1. Do Not Look Only at Instantaneous Heap Usage

JVM heap percentage fluctuates with garbage collection. Track JVM memory pressure, old generation usage, and GC overhead over time.

Elastic recommends investigating when JVM memory usage persistently exceeds 85%. This is an operational signal to find the cause, not a breaker threshold or hard limit.

### 18.2. Classifying Errors

| Error | Meaning | Action |
| --- | --- | --- |
| circuit_breaking_exception | Memory estimate exceeded breaker | Reduce request/aggregation complexity or concurrency |
| search_phase_execution_exception | Failure during query phase | Inspect query, shard failures, and nested causes |
| timed_out: true | Shard query phase timed out | Check latency, shard fan-out, query shape |
| HTTP 429/rejected | System rejected request due to processing overload | Reduce concurrency, retry with backoff |
| HTTP 400 | Invalid input/query or query blocked by settings | Fix DTO/query builder |
| HTTP 403 | Lacking index/cluster privileges | Check roles and privileges |

Do not turn every error into a generic HTTP 500. The backend should log with a correlation ID and return appropriate status codes to clients.

## 19. Rate Limiting and Concurrency at the Application Layer

Search APIs should not rely on Elasticsearch as a per-user QPS limiter. Throttle requests before they reach the cluster.

Common mechanisms:

- Token bucket or leaky bucket at the API gateway.
- Quotas per API key, user, or tenant.
- Semaphores limiting concurrent search requests inside the application.
- Bounded queues for heavy search tasks.
- Service-level circuit breakers to pause requests when Elasticsearch repeatedly errors.
- Bulkheads isolating interactive search traffic from reporting/export workloads.

### 19.1. Per-Tenant Rate Limits

Example policy:

| Group | Illustrative Limit |
| --- | --- |
| Anonymous search | 10 requests/second/IP |
| Authenticated user | 20 requests/second/user |
| Standard tenant | 100 requests/second/tenant |
| Export/report | 2 concurrent tasks/tenant |

These numbers are illustrative for benchmark design. Determine actual quotas from capacity testing and real SLAs.

### 19.2. Concurrency Limits Differ from Rate Limits

Rate limits control requests over a time window. Concurrency limits control requests executing simultaneously.

A slow 2-second search request can exert heavy pressure even at low QPS. Therefore, use both mechanisms together.

### 19.3. Retries with Backoff

When receiving overload or 429 errors from gateway/service layers, clients can retry with exponential backoff and jitter if operations have safe semantics. Never retry HTTP 400, 403, or queries blocked by search.allow_expensive_queries.

Cap total retries and overall deadlines to avoid load amplification.

## 20. Isolating Data by Tenant

Never trust a tenant_id sent by clients inside a query. Tenants must be derived from a verified authentication context.

Example query builder always injecting a tenant filter:

```http
POST /products-read/_search
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "tenant_id": "tenant-from-auth-context"
          }
        },
        {
          "term": {
            "status": "active"
          }
        }
      ],
      "must": [
        {
          "match": {
            "name": "keyboard"
          }
        }
      ]
    }
  }
}
```

The string tenant-from-auth-context is retrieved by the backend from the authenticated principal/token. Clients must never override this filter.

### 20.1. Index Privileges

Service accounts should hold only read permissions on needed aliases/indices. Never grant all or manage to a search service merely because code calls _search.

### 20.2. Document-Level Security

Document-level security (DLS) can attach a query limiting which documents a role may read. This serves as an extra defense layer when multi-tenant models need enforcement inside Elasticsearch.

DLS/FLS is designed for read-only accounts; Elastic documentation notes not to perform write operations on indices/data streams protected by DLS/FLS. Verify role semantics, aliases, and cross-cluster search behavior for your deployment version.

### 20.3. Field-Level Security

Field-level security (FLS) limits which fields a user can read. For example, a support role may read product name and status, but not internal cost fields.

DLS/FLS do not replace tenant checks in the application. The API must still authenticate, authorize, and test cross-tenant access.

### 20.4. Never Let Clients Pick Arbitrary Indices

The backend maps tenants to configured aliases or data scopes. Never concatenate tenant_id or index_name directly from requests into Elasticsearch URLs.

## 21. Protecting Aggregation and Export Endpoints

Aggregations and exports have different workload profiles than interactive search.

Design separate endpoints with:

- Dedicated permissions and quotas.
- Bounded time ranges.
- Caps on bucket counts and top_hits.
- Longer timeouts paired with lower concurrency.
- Async jobs for large exports.
- PIT/search_after or scroll matching the use case.
- File size and result retention limits.

Never let clients submit arbitrary aggregation DSL through a public search endpoint.

### 21.1. Large Exports Should Run Asynchronously

1. Verify export permissions.
2. Validate filters and time range.
3. Enqueue job under tenant quota.
4. Worker reads data in batches.
5. Write output file to appropriate storage.
6. Update status and download expiration.
7. Cap concurrent export jobs and total storage.

## 22. Building a Search API with the Java API Client

The example below shows the backend constructing queries from validated inputs. Fields and indices are fixed in the service; the tenant ID comes from the security principal.

```java
public record ProductSearchRequest(
    @Size(max = 128) String keyword,
    String category,
    @Min(1) @Max(50) int pageSize,
    ProductSort sort
) {}

public enum ProductSort {
    NEWEST,
    PRICE_ASC,
    PRICE_DESC,
    RELEVANCE
}
```

Query builder:

```java
public SearchResponse<Product> searchProducts(
        String authenticatedTenantId,
        ProductSearchRequest request) {

    int size = Math.min(Math.max(request.pageSize(), 1), 50);

    Query query = Query.of(q -> q.bool(b -> {
        b.filter(f -> f.term(t -> t
            .field("tenant_id")
            .value(FieldValue.of(authenticatedTenantId))));

        b.filter(f -> f.term(t -> t
            .field("status")
            .value(FieldValue.of("active"))));

        if (request.category() != null) {
            b.filter(f -> f.term(t -> t
                .field("category")
                .value(FieldValue.of(request.category()))));
        }

        if (request.keyword() != null
                && !request.keyword().isBlank()) {
            b.must(m -> m.multiMatch(mm -> mm
                .query(request.keyword())
                .fields("name^3", "description")));
        }

        return b;
    }));

    SearchRequest searchRequest = SearchRequest.of(s -> s
        .index("products-read")
        .size(size)
        .trackTotalHits(t -> t.enabled(false))
        .timeout("250ms")
        .maxConcurrentShardRequests(3)
        .query(query));

    return client.search(searchRequest, Product.class);
}
```

This is an illustrative example for the Elasticsearch Java API Client; imports, generic types, and builders may require adjustments for your dependency version.

### 22.1. Enum-Based Sorting

Map sort from an enum:

```java
switch (request.sort()) {
    case NEWEST -> sortBy("created_at", SortOrder.Desc);
    case PRICE_ASC -> sortBy("price", SortOrder.Asc);
    case PRICE_DESC -> sortBy("price", SortOrder.Desc);
    case RELEVANCE -> sortByScore();
}
```

This is an illustrative snippet; `sortBy` and `sortByScore` are internal helpers returning predefined sort configurations. Never pass raw field names or script sorts from clients.

### 22.2. Catching and Mapping Errors Properly

The backend should distinguish:

- Validation errors: HTTP 400.
- Authentication/authorization errors: HTTP 401/403.
- Search timeouts: return an appropriate status and indicate results may be incomplete.
- Circuit breakers or overload: return HTTP 503/429 depending on API semantics.
- Mapping/query errors caused by backend bugs: log fully and treat as server errors.

Never return stack traces or internal cluster details to users.

## 23. Lab: Building a Bounded Search Endpoint

The lab creates a product endpoint supporting only keyword, category, price range, and fixed sort options.

### Part A — Define the API Contract

Valid request:

```json
{
  "keyword": "wireless keyboard",
  "category": "accessories",
  "minPrice": 20,
  "maxPrice": 150,
  "sort": "newest",
  "page": 0,
  "pageSize": 20
}
```

Rules:

- Keyword max 128 characters.
- Category in allowlist.
- Non-negative prices and minPrice no greater than maxPrice.
- Sort accepts only newest, price_asc, price_desc, or relevance.
- Page size max 50.
- Page offset does not exceed the chosen cap.

### Part B — Construct Fixed Query DSL

```http
POST /products-read/_search?max_concurrent_shard_requests=3
{
  "size": 20,
  "track_total_hits": false,
  "timeout": "250ms",
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "tenant_id": "tenant-a"
          }
        },
        {
          "term": {
            "category": "accessories"
          }
        },
        {
          "range": {
            "price": {
              "gte": 20,
              "lte": 150
            }
          }
        }
      ],
      "must": [
        {
          "match": {
            "name": {
              "query": "wireless keyboard",
              "operator": "and"
            }
          }
        }
      ]
    }
  },
  "sort": [
    {
      "created_at": "desc"
    },
    {
      "product_id": "asc"
    }
  ]
}
```

In a real application, tenant-a must come from the security context, never from the body.

### Part C — Test Invalid Inputs

Test these cases:

- Keyword exceeding the limit.
- Unknown sort field.
- Page size of 100000.
- Min price greater than max price.
- Date range exceeding the limit.
- Category list with thousands of values.
- Index name with wildcards.
- Raw Query DSL sent instead of the DTO.

The API must reject these before calling Elasticsearch.

### Part D — Test Resource-Intensive Queries

In a lab environment, test wildcard, regexp, fuzzy, and script queries. If the Stack cluster has search.allow_expensive_queries=false configured, blocked query types will return errors rather than executing.

Do not run this test on a production cluster or large indices without approval and load limits.

### Part E — Test Pagination

- Request the first page with from/size.
- Try a page exceeding index.max_result_window.
- Switch to search_after with stable sorting.
- Open a PIT to verify consistent results while the index refreshes.
- Close the PIT when finished.

### Part F — Test Aggregations

Create a terms aggregation with a small size, then test a large size and nested aggregations. Observe search.max_buckets and the request breaker.

### Part G — Controlled Overload Test

Send concurrent requests in staging with gradually increasing concurrency. Record:

- Requests per second.
- Concurrent requests.
- p50/p95/p99 latency.
- Timeouts and rejected requests.
- Circuit breaker trips.
- JVM memory pressure.
- Search thread pool queue/rejected counts.

Stop the test once configured guardrails are exceeded. Never continue ramping load solely to induce failures.

### Part H — Record Results

| Test | Results to Record |
| --- | --- |
| Oversized keyword | HTTP status and validation message |
| Invalid sort field | HTTP status |
| Different tenant | No out-of-tenant documents readable |
| Wildcard/regexp | Allowed or blocked |
| Deep page | Results or limit error |
| Large aggregation | Bucket limit/breaker response |
| Timeout | timed_out and partial result semantics |
| High concurrency | Rate limit, queue, and rejections |
| Circuit breaker | Breaker name and request shape |
| After load drops | Recovery time and latency |

## 24. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Accepting raw Query DSL from clients | Clients choose query types, fields, and indices | Use DTOs and allowlists |
| Using query_string for search boxes | Syntax errors fail requests and too many operators exposed | Use match or bounded simple_query_string |
| Allowing free-form wildcards/regexps | Increases term expansion cost | Restrict query types and patterns |
| Allowing client script sources | Loss of logic and cost control | Manage scripts in backend, pass inputs via params |
| Searching across all fields | Queries expand unpredictably | Explicitly specify fields |
| Allowing huge page sizes | High memory and network usage | Cap size |
| Raising max_result_window for deep pagination | High memory/CPU per shard | Use search_after and PIT |
| Counting exact total hits on every request | Unnecessary overhead | track_total_hits false or bounded |
| Unbounded aggregation buckets | Request breaker trips and heap pressure | search.max_buckets and aggregation design |
| Treating timeout as total request deadline | Requests still consume time at other layers | Enforce deadlines at gateway/application |
| Using terminate_after instead of timeout | Results may no longer be accurate top-N | Use timeout and understand early termination |
| Relying solely on circuit breakers | Does not prevent QPS or tenant abuse | Rate limits and concurrency limits |
| Trusting client-supplied tenant_id | Cross-tenant access | Derive tenant from principal and add DLS |
| Retrying all 429/400/403 errors | Amplifies load or loops permanent errors | Classify errors, use backoff and deadlines |
| Using text fields for sorting/aggregations | Fielddata consumes heap | Use keyword/doc values appropriately |
| Letting clients choose index wildcards | Search fan-out and data leaks | Server-fixed aliases/index scopes |

## 25. Pre-Production Search API Checklist

- [ ] API requires authentication and authorization.
- [ ] Search service holds only required index read privileges.
- [ ] Clients send DTOs, not raw Query DSL.
- [ ] Keywords and request bodies have size limits.
- [ ] Fields, query types, sorting, and aggregations are allowlisted.
- [ ] Tenant is resolved from security context.
- [ ] Backend adds tenant filters to all relevant queries.
- [ ] DLS/FLS evaluated when an extra isolation layer is needed.
- [ ] Script sources are never accepted from clients.
- [ ] query_string is not used directly in public search boxes.
- [ ] simple_query_string enables only necessary operators.
- [ ] Wildcard, prefix, fuzzy, and regexp queries are bounded.
- [ ] search.allow_expensive_queries is evaluated for the deployment.
- [ ] Page size and result windows are bounded.
- [ ] Deep pagination uses search_after/PIT.
- [ ] Aggregation sizes and bucket counts are capped.
- [ ] Timeouts and partial-result semantics are defined.
- [ ] track_total_hits is enabled only when truly necessary.
- [ ] max_concurrent_shard_requests and shard fan-out are evaluated.
- [ ] Gateway enforces per-user/tenant rate limits.
- [ ] Application enforces concurrency limits and bounded queues.
- [ ] Retries use backoff, jitter, and deadlines.
- [ ] Circuit breaker stats, JVM pressure, and search slow logs are monitored.
- [ ] Load testing validates quotas and operational thresholds.
- [ ] Stack traces and cluster internals are never returned to clients.

## 26. Self-Check Questions

1. Why should raw Query DSL never be accepted from clients?
2. How does an allowlist differ from a denylist?
3. Why must field names and sort options be controlled?
4. How does a match query suit simple search boxes?
5. How does query_string differ from simple_query_string?
6. Why does simple_query_string still need flag restrictions?
7. What risk does a leading-wildcard query pose?
8. How can fuzzy and regexp queries consume excessive resources?
9. Which query types does search.allow_expensive_queries block?
10. Why does Serverless require different protections than the expensive query setting?
11. Why should script sources never be accepted from clients?
12. What does index.max_result_window protect?
13. Why does deep from/size pagination consume memory?
14. What problem do search_after and PIT solve?
15. What does search.max_buckets limit?
16. When is a composite aggregation appropriate?
17. At what scope does a search timeout apply?
18. How should timed_out and partial results be handled?
19. How does terminate_after differ from timeout?
20. What benefit does track_total_hits false provide?
21. What does max_concurrent_shard_requests limit?
22. How do the request breaker and in-flight breaker differ?
23. Do circuit breakers protect all memory?
24. Why are both rate limits and concurrency limits needed together?
25. How can tenants be prevented from accessing another tenant's data?
26. Do DLS/FLS replace application-level authorization?
27. When should large exports move to async jobs?
28. Which metrics should be monitored when a search API is overloaded?

**Key takeaway:** Keep Query DSL structure, fields, sorting, indices, and tenant scope under backend control. Bound inputs, query types, page sizes, aggregation buckets, and concurrency before requests reach the cluster. Use search.allow_expensive_queries, timeouts, circuit breakers, and search shard limits as additional guardrails. Use search_after with PIT for deep pagination; place per-user/tenant rate limits at the gateway or application. Always test partial results, overload behavior, and access controls before production.

## References

- [Query DSL reference — Limit expensive queries](https://www.elastic.co/docs/reference/query-languages/querydsl)
- [Simple query string query — Elasticsearch Reference](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-simple-query-string-query)
- [Query string query — Elasticsearch Reference](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-query-string-query)
- [Search API — Elasticsearch API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-search)
- [Paginate search results — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results)
- [Search settings — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/search-settings)
- [Circuit breaker settings — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/circuit-breaker-settings)
- [High JVM memory pressure — Elastic Troubleshooting](https://www.elastic.co/docs/troubleshoot/elasticsearch/high-jvm-memory-pressure)
- [Search shard routing and concurrency — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-shard-routing)
- [Document and field level security — Elastic Docs](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/controlling-access-at-document-field-level)
- [Elasticsearch privileges — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/security-privileges)
- [General index settings — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules)

Default values, available settings and query restrictions can differ by Elasticsearch version and deployment type. Verify the actual cluster configuration before applying limits in production.
