# Client Timeouts, Server Timeouts, and Partial Results

**Chapter:** REST API  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Lesson scope:** Designing, executing, and observing Elasticsearch REST API requests under timeouts, shard failures, or incomplete search results. Usage contexts include Java/Spring Data Elasticsearch applications, full-text search systems with mappings, analyzers, Query DSL, relevance scoring, aggregations, and operational tasks across shards, query tuning, security, and backups.

## 1. Why Must Timeouts and Partial Results Be Understood Together?

Suppose a document search service calls Elasticsearch to retrieve the top 20 articles matching “how to configure Spring Data Elasticsearch,” while counting articles per category using an aggregation. In practice, the request may traverse a browser, API gateway, Java service, HTTP client, an Elasticsearch coordinating node, and multiple shards residing on different nodes.

There are at least three distinct outcomes:

1. **Client times out:** the Java application does not receive a response before its deadline and throws a timeout; Elasticsearch might have already finished, still be executing, or have cancelled the task.
2. **Elasticsearch hits its search timeout:** the server may return a response containing only the partial data computed so far, marked with `timed_out`, or return an error depending on the partial-results policy.
3. **One or more shards fail:** the server may return HTTP 200 with results from the remaining shards if partial results are allowed; hit counts, rankings, and aggregations may not reflect the entire dataset.

The core point: **HTTP 200 only states that the request received a successful response at the HTTP layer; it does not guarantee complete search results.** To conclude that a request succeeded from a business perspective, you must also check `timed_out`, `_shards`, and any active result-limiting mechanisms.

### Learning Objectives

After this lesson, learners will be able to:

- Distinguish connection timeouts, client read/socket timeouts, and server-side search execution timeouts.
- Correctly read `took`, `timed_out`, `_shards`, `hits.total.relation`, and `terminated_early`.
- Choose `allow_partial_search_results` based on the completeness requirements of the problem.
- Design end-to-end time budgets across layers and retry strategies that do not further overload the cluster.
- Consistently handle errors and partial results in Java Search APIs or Spring Data Elasticsearch.
- Verify behavior using REST APIs, logs, metrics, and reproducible failure scenarios.

## 2. Lifecycle of a Search Request

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant G as Gateway
    participant A as Search API (Java)
    participant C as Elasticsearch HTTP client
    participant E as Coordinating node
    participant S as Search shards
    U->>G: GET /articles/search?q=...
    G->>A: Forward request with deadline
    A->>C: Send Query DSL
    C->>E: POST /articles/_search
    E->>S: Fan out query
    S-->>E: Hits / aggregations or error / slow
    E-->>C: Full, partial, or error response
    C-->>A: HTTP response or client timeout
    A-->>G: Results / degraded notice / error
    G-->>U: Application response
~~~

Every arrow incurs time cost. Even if Elasticsearch returns results within the expected time, a request can still time out at the gateway or client due to connection establishment, network, TLS, queuing, or JSON processing. Conversely, a client can receive HTTP 200 from Elasticsearch even when one shard failed to contribute results.

Separate two concepts:

- **Client-observed elapsed time (end-to-end elapsed time):** includes connection setup, sending the request, receiving the response, decoding, and application-layer overhead.
- **Elasticsearch `took`:** search processing time reported by Elasticsearch. This is not a complete measurement of user wait time and excludes full network transfer, gateway, and application overhead.

For example, `took: 180` (milliseconds) does not contradict an HTTP client measuring 650 ms from sending the request to receiving the full response.

## 3. Client-Side Timeouts: The Application Decides to Stop Waiting

The client side may be `curl`, a browser, the Java API Client, or the HTTP client used by Spring Data Elasticsearch. Configuration property names vary across libraries and versions, but you should distinguish:

| Limit type | What is being bounded? | When exceeded |
|---|---|---|
| Connect timeout | Time to establish a network connection to the endpoint | Client reports a connection error before receiving an HTTP response |
| Response/read/socket timeout | Time waiting for response data or inactivity between reads, depending on library | Client reports a read timeout; sometimes the server continues processing |
| Total/request deadline | Total time for a single call or overall operation as supported by the library | Client cancels or stops waiting when the budget runs out |
| Gateway/load-balancer timeout | Time an intermediary waits for upstream | Gateway may return 504 or close the connection |
| Business deadline | Total time the service is permitted to serve a user request | Application returns fallback results or an appropriate error |

**Note:** `read timeout` may be defined as the wait interval between consecutive reads rather than an end-to-end total cap. Some APIs call it `socket timeout`; some `request timeout` settings also include connection-pool wait time. Always verify your client's exact contract instead of equating names blindly.

### 3.1. Illustration with `curl`

~~~bash
curl --silent --show-error \
  --connect-timeout 1 \
  --max-time 4 \
  -H 'Authorization: ApiKey <API_KEY>' \
  -H 'Content-Type: application/json' \
  -X POST \
  'https://es.example.internal:9200/knowledge_articles/_search?allow_partial_search_results=false' \
  --data '{"timeout":"2s","query":{"match":{"title":"elasticsearch"}}}'
~~~

In this example:

- `--connect-timeout 1` caps the connection phase at one second per curl's mechanism.
- `--max-time 4` caps the total transfer duration of the curl invocation at four seconds.
- `"timeout":"2s"` is the **server-side search timeout** parameter in Query DSL, which has different semantics from the two curl flags.
- `allow_partial_search_results=false` instructs Elasticsearch not to accept returning partial search results if a shard fails or times out.

The URL and `<API_KEY>` are illustrative values; use the HTTPS endpoint and authentication method configured for your environment. Never put real keys into source code, shell history, or shared logs.

**Important:** If `curl` exits with a timeout error (such as curl exit code 28), that is a **client-side failure to receive the response in time**. You cannot deduce that Elasticsearch never ran the query, nor can you assume `timed_out=true` on a JSON response the client never received.

### 3.2. Client Timeouts Do Not Automatically Cancel All Server Work

Closing a connection, cancelling a Future, or sending a cancellation signal from the client can inform the server that the work is no longer needed, but whether execution actually stops depends on the task type, timing, and cancellation responsiveness. Do not design systems assuming “if the client timed out, Elasticsearch definitely stopped consuming CPU.”

Consequences:

- Immediate repeated retries on timeout can create duplicate queries and amplify overload.
- For write operations over the REST API, a client timeout does not prove the write failed. Verify state using stable IDs, versioning, or idempotent mechanisms before retrying.
- Propagate a **business deadline** across layers rather than letting each layer start an independent large timeout.

## 4. Server-Side Timeout in the Search API

Elasticsearch provides a `timeout` parameter on the Search API, commonly placed in the request body:

~~~http
GET /knowledge_articles/_search
{
  "timeout": "2s",
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  }
}
~~~

`timeout` bounds wait/processing time for search execution per Elasticsearch's mechanism. **Do not treat it as a hard deadline** capable of instantaneously interrupting every phase, thread, I/O operation, and response transmission. Cancellation/timeout checkpoints, distributed execution, queuing, and multi-shard coordination can cause externally observed durations to exceed the configured value.

When the limit is hit, if the server can return a response, `timed_out` may be `true`; data already processed may still appear in `hits` or `aggregations` depending on execution state and the partial-results policy.

Do not confuse search `timeout` with any of the following concepts:

| Parameter/mechanism | Meaning |
|---|---|
| `timeout` on `_search` | Limit related to search execution; can lead to `timed_out` and incomplete results |
| `allow_partial_search_results` | Controls whether partial responses are allowed when shards fail or time out |
| `terminate_after` | Limits documents collected per shard; can truncate results and set `terminated_early` |
| `track_total_hits` | Controls how total matching documents are counted; `relation: "gte"` does not mean a shard failed |
| `timeout` on write/admin APIs | Typically wait time for active shards, cluster conditions, or acknowledgment; not a search timeout |
| Client/gateway timeouts | Limit on how long an external component is willing to wait for a response |

APIs like `_bulk`, document indexing, index creation, or `_cluster/health` have `timeout` parameters with their own semantics, typically related to waiting for cluster/shard readiness or acknowledgment. Do not take “2s” on one API and assume it guarantees the entire request finishes under two seconds the same way on another API.

## 5. What Are Partial Results?

In distributed search, Elasticsearch fans a query out to multiple shards. If some shards succeed while others fail or time out, the server must decide: **return what is available** or **fail the request**.

The `allow_partial_search_results` parameter controls this choice for the Search API. Default behavior can be influenced by cluster settings; in applications requiring a clear contract, pass the value explicitly on the request.

### 5.1. Allowing Partial Responses

~~~http
GET /knowledge_articles/_search?allow_partial_search_results=true
{
  "timeout": "1500ms",
  "track_total_hits": true,
  "query": {
    "bool": {
      "must": [
        { "multi_match": {
          "query": "elasticsearch",
          "fields": ["title^2", "body"]
        }}
      ],
      "filter": [
        { "term": { "status": "published" } }
      ]
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
~~~

If one shard fails while the others succeed, a condensed illustrative response might look like this:

~~~json
{
  "took": 128,
  "timed_out": false,
  "_shards": {
    "total": 3,
    "successful": 2,
    "skipped": 0,
    "failed": 1,
    "failures": [
      {
        "shard": 2,
        "index": "knowledge_articles_v1",
        "reason": {
          "type": "search_phase_execution_exception",
          "reason": "Illustrative shard failure example"
        }
      }
    ]
  },
  "hits": {
    "total": { "value": 42, "relation": "eq" },
    "hits": [
      {
        "_index": "knowledge_articles_v1",
        "_id": "article-17",
        "_score": 2.4,
        "_source": {
          "title": "Elasticsearch cơ bản",
          "category": "search"
        }
      }
    ]
  },
  "aggregations": {
    "by_category": {
      "buckets": [
        { "key": "search", "doc_count": 30 },
        { "key": "backend", "doc_count": 12 }
      ]
    }
  }
}
~~~

**This is simulated JSON for learning how to read responses, not a guaranteed output of the query above.** In the example, `timed_out=false` yet `_shards.failed=1`, so the result is **incomplete**. `hits.total.relation="eq"` only reflects the counting mode on the parts that returned results; it cannot compensate for the missing shard. Bucket counts can also be lower than reality.

Another response may have `"timed_out": true` even when `_shards.failed=0`. Consequently, you must check **both indicators**.

### 5.2. Disallowing Partial Responses

~~~http
GET /knowledge_articles/_search?allow_partial_search_results=false
{
  "timeout": "1500ms",
  "query": {
    "match": {
      "body": "Elasticsearch"
    }
  }
}
~~~

When a shard failure or timeout occurs under conditions where the Search API determines it cannot return a complete result, Elasticsearch will **return an error** rather than silently returning incomplete data. The specific HTTP code and `error` structure depend on the error type and version, so clients must inspect the status code and actual payload rather than relying on a single fixed error code.

This is the right choice when the problem requires dataset completeness, such as:

- Aggregate reports or metrics used for decision-making.
- Results exported as official data or used for reconciliation.
- Search workflows where missing a document could cause severe business errors.

For exploratory search UIs, partial results **may** be an acceptable option, provided you display an appropriate degradation notice and do not present facets/totals as exact numbers. Never enable partial results just to reduce error counts.

### 5.3. Consequences of Partial Data

| Result component | What can happen when a shard is missing |
|---|---|
| `hits.hits` | Relevant documents missing; the first page is no longer fully representative |
| `hits.total` | Total matching documents may be undercounted even with `relation="eq"` |
| `_score` and ranking | Can be skewed because the candidate set is incomplete; cannot compare mechanically across runs |
| `aggregations` | Buckets and metrics are computed on an incomplete set; unsuitable for accuracy-critical reports |
| Pagination | Subsequent pages may become inconsistent if shard state or data changes |
| Highlighting | Highlights can only be generated for documents actually returned |
| Business decisions | Risk of falsely classifying a document as “not found” even though it exists |

Distinguish **few results** from **incomplete results**: a query returning zero hits on a healthy cluster can be completely accurate. Conversely, a query returning many hits can still be missing data from a failed shard.

## 6. Decoding Fields in a Search API Response

| Field | Operational meaning | Handling |
|---|---|---|
| `took` | Processing duration recorded by Elasticsearch (ms) | Compare against client-measured duration; does not replace end-to-end metrics |
| `timed_out` | Indicates search timed out during execution | If `true`, mark results as degraded/incomplete |
| `_shards.total` | Total shards involved according to the response | Compare with successful/skipped/failed counts |
| `_shards.successful` | Shards executed successfully | Insufficient to prove full completeness if errors/timeouts occurred |
| `_shards.skipped` | Shards legitimately skipped by search optimizations | Do not treat as an error or data loss |
| `_shards.failed` | Number of failed shards | If greater than 0, treat results as incomplete |
| `_shards.failures` | Shard failure details when returned | Log for diagnosis; avoid exposing internal details to end users |
| `hits.total.value` | Total hits under the selected counting mode | Does not equal true cluster-wide total when search is degraded |
| `hits.total.relation` | `eq`: count equals exact computed number; `gte`: lower bound | `gte` usually comes from counting caps, not shard errors |
| `terminated_early` | Search terminated early via mechanisms like `terminate_after` | Depending on business logic, treat result set/counts as potentially truncated |

Pay special attention to three common misconceptions:

1. **`timed_out=false` does not mean “zero shard failures.”** You can still have `_shards.failed > 0`.
2. **`_shards.skipped > 0` does not mean partial results.** Elasticsearch can legitimately skip unnecessary shards.
3. **`hits.total.relation="gte"` does not mean a search timeout.** It can appear because `track_total_hits` only counts accurately up to a configured threshold.

`size: 10` specifies how many hits to return; it does not mean the search result is “partial” in the sense of a shard error. Do not lump all forms of result limiting into the same failure category.

## 7. Designing Time Budgets Across Layers

A system with multiple timeouts must avoid each layer adding several seconds, causing long user waits or accumulating backlogs.

Illustrative time budget for a Search API:

| Stage | Reference design budget |
|---|---:|
| Total processing limit at Java service | 1,500 ms |
| Time allocated to Elasticsearch search | ~900 ms |
| Buffer for network, serialization, and error handling | ~600 ms |

These are **not default parameters or universal recommendations**. Measure your actual cluster, network, and workload before setting thresholds. Elasticsearch timeouts are also best-effort and do not guarantee responses always return before client deadlines.

Design rules:

1. Derive the deadline from business requirements (SLOs, gateway limits, user expectations).
2. Subtract time already consumed in upstream layers; compute remaining budget before each Elasticsearch call.
3. Set a server-side search timeout to bound useful processing work while enforcing an appropriate client total deadline and connect/read timeouts.
4. Enforce concurrency and queue limits in the service calling Elasticsearch; do not allow unbounded slow requests to pile up.
5. Retry only when enough budget remains, the error is recoverable, and the system can absorb additional load.

~~~mermaid
flowchart TD
    A["Receive request and deadline"] --> B{"Time remaining?"}
    B -- No --> C["Return intentional error/degraded response"]
    B -- Yes --> D["Send search with explicit timeout and partial policy"]
    D --> E{"HTTP response received?"}
    E -- No --> F["Client timeout / network error"]
    E -- Yes --> G{"HTTP succeeded?"}
    G -- No --> H["Classify error, record metrics, decide retry"]
    G -- Yes --> I{"timed_out, failed shards, or terminated_early?"}
    I -- Yes --> J["Mark incomplete; apply business policy"]
    I -- No --> K["Return complete result per contract"]
    F --> H
    H --> L{"Safe retry and enough budget?"}
    L -- Yes --> D
    L -- No --> C
~~~

For example, if a request has already spent 1,300 ms out of a 1,500 ms total deadline, retrying the same query is likely futile. Stop, record the cause, and return an appropriate status instead of generating extra load.

## 8. Response Contract in Java/Spring Applications

Decide on the **application server** whether an Elasticsearch response is complete enough to serve to users. Never leave the frontend guessing based on whether the `hits` array is empty or populated.

### 8.1. Result Classification

A Search API can use four business states:

| Internal state | Typical condition | Behavior |
|---|---|---|
| `COMPLETE` | HTTP success; `timed_out=false`; `_shards.failed=0`; no out-of-contract truncation | Return list and facets normally |
| `INCOMPLETE` | Search returned JSON, but timeout, shard failure, or `terminated_early` affects semantics | Return hits with `partial=true` or return error, per business rules |
| `FAILED` | Elasticsearch returned an HTTP error, e.g., unable to execute query | Return application error code, log root cause, do not fabricate results |
| `CLIENT_TIMEOUT` | Application did not receive a response within deadline | Return timeout error; do not assume the search server stopped |

Do not expose `_shards.failures` or internal infrastructure details to end users. You can define an illustrative API contract:

~~~json
{
  "items": [
    {
      "id": "article-17",
      "title": "Elasticsearch cơ bản"
    }
  ],
  "partial": true,
  "warning": "Results may be incomplete, please try again.",
  "total": null,
  "facets": null,
  "requestId": "search-7fb92"
}
~~~

This is an **example application format**, not a native Elasticsearch response. Setting `total` and `facets` to `null` when data is incomplete avoids displaying counts as though they were exact. For business cases requiring complete results, the application should return an error instead of returning a potentially incomplete `items` array.

### 8.2. Illustrative Classification Logic

~~~javascript
// Application-layer pseudocode; not an official Elasticsearch library.
function classifySearchResult(httpStatus, body, clientError) {
  if (clientError === "DEADLINE_EXCEEDED") return "CLIENT_TIMEOUT";
  if (clientError || httpStatus == null || httpStatus >= 400) return "FAILED";
  if (!body || typeof body.timed_out !== "boolean" ||
      !body._shards || typeof body._shards.failed !== "number") {
    return "FAILED"; // Unrecognized response: avoid falsely reporting complete.
  }
  if (body.timed_out || body._shards.failed > 0 ||
      body.terminated_early === true) {
    return "INCOMPLETE";
  }
  return "COMPLETE";
}
~~~

In production code, handle invalid JSON, unexpected 2xx HTTP codes, memory limits, request cancellation, partial reasons tied to enabled features, and client exception structures. In particular, **never classify “zero hits” as COMPLETE if shard status verification metadata is missing**.

### 8.3. Java API Client and Spring Data Elasticsearch

In Java, centralize the following responsibilities in a consistent adapter/search service layer:

- Configure connect/read/request timeouts according to the **HTTP transport version** and client in use; do not confuse these with the Search API `timeout` parameter.
- Pass `timeout` and `allow_partial_search_results` on each search based on business category; how DSL maps to API builders depends on your Elasticsearch Java API Client version.
- Check responses for timeouts or shard failures before mapping to application DTOs; access metadata through the library's response objects.
- Classify transport errors, HTTP errors, and data errors to govern retry decisions.
- Propagate request IDs/correlation IDs in logs and metrics while avoiding logging raw queries containing sensitive user data.

With **Spring Data Elasticsearch**, `ElasticsearchRepository` and `ElasticsearchOperations` simplify indexing and querying but do not eliminate timeout or partial-result concerns. Verify how your exact library version exposes search options and shard metadata. When an abstraction does not surface enough metadata to verify completeness, consider a lower-level client or controlled integration layer for critical endpoints.

## 9. Retrying on Timeouts: When to Retry and When Not To

Retries can recover from transient glitches, yet they can also extend wait times and add load to busy nodes. A sound retry strategy answers four questions:

| Question | What to check |
|---|---|
| Is the failure recoverable? | Brief network drop, transient overload, node leaving cluster; distinguish from bad DSL, missing permissions, or invalid mapping |
| Is there deadline budget left? | Is remaining time enough for a new attempt plus connection/response overhead? |
| Is the operation safe to repeat? | Search is a read; for writes, require IDs/idempotency and handle “client timed out but server committed” |
| Will another attempt risk dangerous load? | Apply max attempt caps, backoff, jitter, circuit breakers, or load shedding |

Do not retry blindly when:

- Query DSL is structurally invalid or permissions are missing; repeating the same request will not fix the root cause.
- The cluster is already overloaded and the system keeps multiplying heavy queries.
- The business deadline has already expired.
- Partial results are acceptable under product policy, while retrying adds more latency than practical benefit.

When receiving HTTP 429 or recoverable overload codes, consider bounded waits and respect system backpressure signals; do not treat every HTTP 5xx code as an unconditional retry trigger. If multiple layers retry simultaneously (gateway, client, service), actual request volume can amplify sharply.

## 10. Hands-On Lab: Observing Complete, Incomplete, and Timed-Out Responses

**Environment:** Elasticsearch with REST API, read/write access to a test index, and Kibana Dev Tools or `curl`. `GET /...` commands below use Dev Tools syntax; complete JSON examples only apply when run against a corresponding cluster and index. Never inject heavy load or kill production nodes to simulate failures.

### Step 1 — Create Index and Test Data

~~~http
PUT /timeout_lab_articles
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "body": { "type": "text" },
      "category": { "type": "keyword" },
      "status": { "type": "keyword" },
      "created_at": { "type": "date" }
    }
  }
}

PUT /timeout_lab_articles/_doc/a-1
{
  "title": "Làm quen Elasticsearch REST API",
  "body": "Tìm kiếm toàn văn và truy vấn theo từ khóa",
  "category": "search",
  "status": "published",
  "created_at": "2026-11-01T00:00:00Z"
}

PUT /timeout_lab_articles/_doc/a-2
{
  "title": "Đo độ trễ truy vấn",
  "body": "Theo dõi tốc độ tìm kiếm và lỗi shard trong Elasticsearch",
  "category": "operations",
  "status": "published",
  "created_at": "2026-11-02T00:00:00Z"
}

POST /timeout_lab_articles/_refresh
~~~

Single-shard, zero-replica settings are solely to keep a single-node lab simple. In production clusters, primary and replica counts must be sized for load and availability. Manual refresh here makes documents immediately searchable for the experiment, not as a default pattern after every write.

### Step 2 — Observe a Complete Response

~~~http
GET /timeout_lab_articles/_search?allow_partial_search_results=false
{
  "timeout": "5s",
  "track_total_hits": true,
  "size": 10,
  "query": {
    "bool": {
      "must": [
        { "match": { "body": "Elasticsearch" } }
      ],
      "filter": [
        { "term": { "status": "published" } }
      ]
    }
  },
  "aggs": {
    "by_category": {
      "terms": { "field": "category" }
    }
  }
}
~~~

Record `took`, `timed_out`, `_shards.total`, `_shards.successful`, `_shards.failed`, and `hits.total`. On a healthy cluster with small data, expect `timed_out=false` and `_shards.failed=0`; exact outcomes and timings depend on the environment.

### Step 3 — Verify Result-Count Caps Are Not Partial Failures

~~~http
GET /timeout_lab_articles/_search?allow_partial_search_results=false
{
  "size": 1,
  "track_total_hits": 1,
  "query": {
    "match_all": {}
  }
}
~~~

This query may return only one hit due to `size: 1`, even though multiple documents match. When the total exceeds the configured `track_total_hits` threshold, observe `hits.total.relation`. This is an example of **deliberately limiting returned/counted information**, unlike a shard failure.

### Step 4 — Compare Client-Side and Server-Side Timeouts

Use the `curl` command from section 3.1 against `timeout_lab_articles`, varying curl's `--max-time` and `"timeout"` in the body to compare. With very small data, the query normally finishes before either limit, so **there is no guarantee** that simply setting `timeout: "1ms"` will trigger `timed_out=true`.

For repeatable timeout testing, use a staging environment with controlled network/client fault injection or a representative test workload. Never run scripts designed to exhaust CPU or disrupt a cluster to force timeouts on a user-facing environment.

Record:

1. Was JSON received from Elasticsearch?
2. If yes, what were the HTTP status and `timed_out`?
3. What were `_shards.failed` and `_shards.failures`?
4. How much did client-observed total time differ from `took`?
5. Should the application return `COMPLETE`, `INCOMPLETE`, `FAILED`, or `CLIENT_TIMEOUT`?

### Step 5 — Unit-Test Simulated Scenarios in the Application Layer

Because a single-shard lab index cannot easily produce multi-shard partial results, write unit tests for your classifier function using these mocked responses:

| HTTP/transport | `timed_out` | `_shards.failed` | `terminated_early` | Expected |
|---|---|---:|---|---|
| HTTP 200, valid JSON | `false` | 0 | absent | `COMPLETE` |
| HTTP 200, valid JSON | `true` | 0 | absent | `INCOMPLETE` |
| HTTP 200, valid JSON | `false` | 1 | absent | `INCOMPLETE` |
| HTTP 200, valid JSON | `false` | 0 | `true` | `INCOMPLETE` if business logic requires full set |
| HTTP 5xx, error JSON | not applicable | not applicable | not applicable | `FAILED` |
| Client reports deadline exceeded | not received | not received | not received | `CLIENT_TIMEOUT` |
| HTTP 200, JSON missing required metadata | unknown | unknown | unknown | `FAILED`/never report complete |

Each case should verify UI rendering, metrics, and logs together. For UIs allowing partial results, the notice must clearly state that lists/facets may be incomplete. For numeric reports, partial results must be rejected or flagged invalid.

### Step 6 — Clean Up Lab Resources

~~~http
DELETE /timeout_lab_articles
~~~

Delete only the lab index you created in a test environment. Double-check the index name before running if the environment is shared.

## 11. Real-World Observability and Troubleshooting

When receiving reports of “intermittent search” or “unexpectedly few results,” trace along the chain: **client → gateway → application → coordinating node → shard**.

| Symptom | Evidence to collect | Investigation path |
|---|---|---|
| Client times out yet Elasticsearch logs show query succeeded | App deadline, `took`, network latency, gateway | Connection latency, queues, large responses, gateway limits |
| HTTP 200 but missing documents | `timed_out`, `_shards.failed`, `_shards.failures` | Shard errors, search timeouts, shard allocation |
| Missing aggregation buckets | Shard metadata, filters/queries, aggregation algorithm | Input filtered or partial; `terms.size` limits |
| Searches frequently hit timeout | Query DSL, profile, slow logs, p95/p99, CPU/heap/disk | Analyzer/mapping, expensive queries, shard sizing, index/search load |
| Fails only during traffic spikes | Thread pool rejections, 429, queue depth, heap, GC | Concurrency, retry amplification, backpressure |
| High rate of 504 errors | Gateway logs, upstream timings, client traces | Gateway timeout vs. server timeout and total deadline |
| Data missing after recent updates | Index state, refresh, sync pipeline, bulk errors | Near real-time, indexing lag, refresh policy; do not jump to timeouts |

Consider emitting custom application metrics:

- `search_request_duration_ms`: application-side latency, broken down by p50/p95/p99.
- `search_client_timeout_total`: count of client deadline expirations.
- `search_server_timed_out_total`: count of responses received with `timed_out=true`.
- `search_partial_result_total`: count of responses classified as `INCOMPLETE`.
- `search_shard_failure_total`: total observed shard failures.
- `search_retry_total`: retry counts, grouped by reason.

These are **suggested application metric names**, not built-in Elasticsearch metrics. Monitor cluster health, shard allocation, disk watermarks, JVM heap/GC, search/indexing thread pools, slow logs, and snapshot status to separate infrastructure causes from query issues.

To correlate a request across tiers, use a consistent request ID and Elasticsearch request tracking features such as the `X-Opaque-Id` header when supported. Never put auth tokens, sensitive info, or full user search terms into high-cardinality metric labels.

### Incident Response Steps

1. **Confirm the failure mode:** client received no JSON, HTTP error, or HTTP 200 with abnormal `timed_out`/`_shards.failed`.
2. **Isolate the scope:** one index/query or many; one node or entire cluster; correlated with traffic spikes or recent deployments.
3. **Verify data and query:** correct alias/index, mappings, analyzers, authorization filters, `size`, `track_total_hits`, `terminate_after`.
4. **Inspect resources:** unassigned shards, heap, disk, CPU, search queues, connection pool limits, or oversized responses.
5. **Remediate and re-measure:** eliminate expensive queries, tune concurrency/retries, optimize mappings and shard sizing; re-measure p95/p99 and partial rates after changes.

Never “fix” a bad query by raising timeouts indefinitely. Adding time may hide surface errors while tying up resources longer and degrading responsiveness for other requests.

## 12. Decision Scenarios

### Scenario A — Article Recommendation Interface

Search helps users explore documentation. In some designs, showing available hits with a warning is preferable to an empty error screen. The application may use `allow_partial_search_results=true`, provided it:

- Sets `partial=true` when the response is incomplete and avoids presenting totals/facets as exact figures.
- Retains mandatory server-side authorization filters and verifies permissions on returned documents.
- Does not cache degraded results as canonical results.
- Lets users retry when needed; tracks partial rates to surface cluster issues.

### Scenario B — Document Count Report by Category

The report determines published article counts or drives business workflows. Missing one shard skews figures. Use `allow_partial_search_results=false`, check HTTP/timeout errors, and publish counts only when completeness holds. Where stricter point-in-time consistency across concurrent updates is needed, also consider data snapshot designs, cutoff timestamps, and Elasticsearch's near real-time characteristics.

### Scenario C — Multi-Shard Search with Relevance Scoring

Missing one shard can drop the most relevant article out of the top 10. Even when the server returns 10 hits and `timed_out=false`, `_shards.failed > 0` still requires handling. Relevance quality, vector search, and hybrid ranking can only be evaluated properly when you know which candidate shards were successfully queried; hit count cannot substitute for completeness metadata.

### Scenario D — Bulk Write Suffers Client Timeout

Do not assume the entire bulk batch failed simply because the client did not receive a response. Some documents may have been written while others failed. Use stable IDs, re-read necessary state, reconcile against source data, and perform controlled partial retries. If you **have** a bulk response, inspect `errors` and `items`; if you have **no** response due to a client timeout, treat the state as indeterminate rather than assuming nothing was written.

## 13. Common Mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| “HTTP 200 means all data was searched” | Search can return partial results | Check `timed_out`, `_shards.failed`, and explicit caps |
| “Client timeout means the server stopped” | Server cancellation is not always instantaneous | Use deadlines, cancellation where supported, measure load, and cap retries |
| “`timed_out=false` means all shards succeeded” | Shard failures can still occur | Inspect `_shards` on every response |
| “`hits.total.relation=gte` means the cluster errored” | It may be a lower bound from counting mode | Separate `track_total_hits` from shard metadata |
| “Raising timeouts improves relevance” | Timeouts do not fix mappings, analyzers, or scoring | Diagnose queries and data quality |
| “The UI got 10 hits so aggregations are exact” | Both hits and facets can miss failed shards | Enforce partial-result policy per business need |
| “Retry every error after a timeout” | Can multiply load on an overloaded cluster | Bounded retries, backoff, deadlines, and idempotency |
| “All timeouts mean the same thing” | Different APIs define timeout limits differently | Read each endpoint and HTTP client contract |

## 14. Self-Check Questions

1. Why does `took: 200` not guarantee the client receives results within 200 ms?
2. Elasticsearch returns HTTP 200, `timed_out=false`, `_shards.failed=1`. Can the result be considered complete? Why?
3. With `allow_partial_search_results=false`, how should the application behave if one shard fails?
4. What is the difference between `track_total_hits: 1`, `size: 1`, and `terminate_after: 1`?
5. Why is `hits.total.relation="eq"` insufficient to trust the hit count as exact when a shard failed?
6. When a Bulk API call hits a client timeout, can you conclude that none of the documents were written?
7. How should an accuracy-critical aggregation report and a document discovery UI choose their partial-results policies?
8. Why can retrying at both the gateway and Java client slow Elasticsearch down further?
9. When search returns empty results, what causes besides timeouts and shard failures should be investigated?
10. Which fields and metrics would you record to distinguish network errors, server timeouts, and shard failures?

### Completion Criteria

Learners meet the objectives when they can implement a Search API with deliberately configured client and server timeouts, choose `allow_partial_search_results` appropriately for the business domain, accurately classify complete/incomplete/error responses, and demonstrate verification through logs, metrics, and mocked failure tests. In real deployments, all timeout, client, and API settings must be verified against the specific Elasticsearch and Java/Spring Data Elasticsearch versions in use.
