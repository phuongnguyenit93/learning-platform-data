# Multi Search, request cancellation, and handling partial results

A search screen may require multiple independent results: a product list, category filters, summary metrics, inventory counts, or suggestions. Sending each query as a separate HTTP request increases round trips between the application and Elasticsearch. The **Multi Search API (`_msearch`)** bundles multiple queries into a single request in NDJSON format while returning separate results for each sub-query.

When a query runs slowly or a user navigates to another screen, the application may need to cancel the pending request. When a shard fails or times out, Elasticsearch can also return incomplete results. This lesson focuses on three tasks: batching queries, stopping unneeded work, and clearly distinguishing complete, partial, and failed results.

This lesson belongs to the **Search Results and Pagination** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It connects Query DSL, mappings, indices/shards, relevance scoring, query optimization, and Java/Spring Boot integration.

After this lesson, you can:
1. Design `_msearch` requests with NDJSON header/body pairs and read results in exact order.
2. Distinguish Multi Search from a single multi-index search and from Async Search.
3. Control concurrent searches and shard requests within a batch.
4. Recognize request-level errors, per-item errors, and partial results caused by shards or timeouts.
5. Use `allow_partial_search_results`, `timeout`, `timed_out`, and `_shards` properly.
6. Cancel queries by closing the HTTP connection or via the Task Management API.
7. Trace requests with `X-Opaque-Id`, handle cancellation, and implement controlled retries.
8. Integrate NDJSON, partial results, and request cancellation into Java/Spring applications.

> **Scope:** REST API examples use Elasticsearch 8.19/9.x syntax. Certain limits and behaviors depend on version, cluster configuration, HTTP client, and security permissions. Cross-check documentation for your running version.

## 1. What problem does Multi Search solve?

Suppose a catalog page needs to display a product list, top categories, in-stock products, and suggestions simultaneously. Sending 4 separate search requests forces the application to manage 4 HTTP calls. With `_msearch`, the application sends those queries in one request:

```text
Application
   |
   | POST /_msearch (one HTTP request)
   v
Elasticsearch coordinating node
   |
   +---- Search #1: product list
   +---- Search #2: category aggregation
   +---- Search #3: in-stock products
   +---- Search #4: suggestions
           |
           v
       responses[0..3]
       (preserves request order)
```

Each element in `responses` corresponds to one sub-search request. They can target different indices, run different queries, and have independent success/error statuses.

**Multi Search reduces HTTP overhead and lets Elasticsearch coordinate multiple searches in one call.** It does not merge queries into a single query, share relevance scores across queries, or guarantee that all sub-queries succeed together.

### 1.1. Distinguishing three search approaches

| Call style | Goal | Result structure |
|---|---|---|
| Single `_search` across multiple indices | Run one query across multiple indices | One shared hit set |
| `_msearch` | Multiple independent queries in one HTTP request | One response per sub-query |
| `_async_search` | Track a long search, read partial results, and poll later | One async search context with an ID |

If you need to search the same phrase across `products-*` and `products-archive-*` and rank them together, a single multi-index `_search` is usually right. If you need an independent product list, stock aggregation, and order stats, `_msearch` fits better. If an analytics query takes a long time and needs early partial results with polling for updates, look at Async Search.

## 2. NDJSON structure of `_msearch`

Endpoint:

```http
POST /_msearch
```

Or specify a default index:

```http
POST /catalog_lab/_msearch
```

The request body uses **Newline Delimited JSON (NDJSON)**. Each search is described by two lines:

1. **Header:** metadata scoping or modifying the next search request. The header can be `{}`.
2. **Body:** the search request content, such as `query`, `size`, `sort`, `aggs`.

Structure:

```text
header line 1
body line 1
header line 2
body line 2
header line 3
body line 3
```

Rules to remember:

- The header and body of each search are two separate JSON objects.
- Each object sits on **one NDJSON line**. Do not pretty-print JSON across multiple lines inside the body.
- The final line must end with a newline. LF or CRLF can be used.
- `Content-Type` must be `application/x-ndjson`.
- A `{}` header uses default metadata from the URL/request.
- The number of header/body pairs determines the number of elements in `responses`.

### 2.1. Header and body serve different roles

The header typically contains:

| Field | Role |
|---|---|
| `index` | Index, data stream, or alias for the next search |
| `routing` | Routing value to restrict shards |
| `preference` | Controls shard selection preference |
| `search_type` | E.g., `query_then_fetch` or `dfs_query_then_fetch` |
| `request_cache` | Enables/disables request cache for the search |
| `ignore_unavailable` | Ignores closed/unavailable indices when allowed |
| `allow_no_indices` | Allows index patterns resolving to zero indices |
| `allow_partial_search_results` | Allows or rejects partial results for that search |
| `max_concurrent_shard_requests` | Caps concurrent shard requests per node for that search |

The body uses Search API properties such as `query`, `post_filter`, `aggs`, `sort`, `from`, `size`, `search_after`, `track_total_hits`, `timeout`, `terminate_after`, `_source`, `fields`, `highlight`, `pit`, and `knn`.

Placing metadata in the header lets each search use a different index or routing without splitting into separate HTTP requests.

## 3. Lab: creating data and running multiple queries

Practice on dedicated lab indices in Kibana Dev Tools. Create index:

```http
PUT /catalog_lab
{
  "mappings": {
    "properties": {
      "product_id": {"type": "keyword"},
      "title": {"type": "text"},
      "category": {"type": "keyword"},
      "price": {"type": "double"},
      "in_stock": {"type": "boolean"},
      "rating": {"type": "float"}
    }
  }
}
```

Add sample data:

```http
POST /catalog_lab/_bulk?refresh=true
{"index":{"_id":"p1"}}
{"product_id":"p1","title":"Máy ảnh mirrorless","category":"camera","price":1250,"in_stock":true,"rating":4.8}
{"index":{"_id":"p2"}}
{"product_id":"p2","title":"Máy ảnh du lịch","category":"camera","price":420,"in_stock":false,"rating":4.2}
{"index":{"_id":"p3"}}
{"product_id":"p3","title":"Ống kính chân dung","category":"lens","price":680,"in_stock":true,"rating":4.9}
{"index":{"_id":"p4"}}
{"product_id":"p4","title":"Chân máy ảnh","category":"accessory","price":95,"in_stock":true,"rating":4.1}
```

Create an orders index as well:

```http
PUT /orders_lab
{
  "mappings": {
    "properties": {
      "order_id": {"type": "keyword"},
      "status": {"type": "keyword"},
      "total": {"type": "double"},
      "created_at": {"type": "date"}
    }
  }
}

POST /orders_lab/_bulk?refresh=true
{"index":{"_id":"o1"}}
{"order_id":"o1","status":"pending","total":1500,"created_at":"2026-11-28T10:00:00Z"}
{"index":{"_id":"o2"}}
{"order_id":"o2","status":"paid","total":420,"created_at":"2026-11-28T11:00:00Z"}
```

### 3.1. Running three searches in one request

```http
POST /_msearch
{"index":"catalog_lab"}
{"query":{"match":{"title":"máy ảnh"}},"size":5,"sort":[{"rating":"desc"}]}
{"index":"catalog_lab"}
{"size":0,"aggs":{"categories":{"terms":{"field":"category"}}}}
{"index":"orders_lab"}
{"query":{"term":{"status":"pending"}},"sort":[{"created_at":"desc"}]}
```

The three header/body pairs respectively search products, count products by category, and find pending orders. The response contains three elements in `responses` in the exact order sent.

### 3.2. Sending with curl

Use `--data-binary` to preserve NDJSON newlines:

```bash
curl -X POST "http://localhost:9200/_msearch" -H "Content-Type: application/x-ndjson" --data-binary @requests.ndjson
```

The `requests.ndjson` file must have each header/body on a single line and a trailing newline:

```text
{"index":"catalog_lab"}
{"query":{"match":{"title":"máy ảnh"}},"size":5}
{"index":"orders_lab"}
{"query":{"term":{"status":"pending"}}}
```

### 3.3. Common formatting errors

| Error | Cause | Fix |
|---|---|---|
| Invalid `Content-Type` | Sending `application/json` or `text/plain` | Use `application/x-ndjson` |
| Parser reports JSON error | Body was pretty-printed across lines | Each header/body must be one single-line JSON object |
| Wrong response count | Missing header or body in a pair | Verify every pair and newline |
| Final request fails to parse as intended | Missing trailing newline | Append a newline after the last body |
| Search targets wrong index | Empty header or unexpected default index | Explicitly specify `index` in header or path |
| One search reports missing index | Index in header missing or closed | Check index expression or intentionally set `ignore_unavailable` |

## 4. Reading responses and preserving order

Overall response:

```json
{
  "took": 18,
  "responses": [
    {
      "took": 7,
      "timed_out": false,
      "_shards": {
        "total": 1,
        "successful": 1,
        "skipped": 0,
        "failed": 0
      },
      "hits": {
        "total": {"value": 2, "relation": "eq"},
        "max_score": 1.4,
        "hits": []
      }
    },
    {
      "took": 3,
      "timed_out": false,
      "_shards": {
        "total": 1,
        "successful": 1,
        "skipped": 0,
        "failed": 0
      },
      "hits": {"total": {"value": 0, "relation": "eq"}, "hits": []},
      "aggregations": {}
    }
  ]
}
```

This is an abbreviated response illustrating structure; `took`, scores, hit counts, and aggregations depend on data.

Key points:

- Outer `took` is the processing time of the entire Multi Search request inside Elasticsearch.
- Each response element has its own `took` and corresponding Search API structure.
- `responses` preserves request order; it is not sorted by completion time.
- The application should maintain metadata mapping request position to use case/index name.
- A `responses` element can be either a normal search result or an error response.
- A search returning `hits.total.value = 0` is still a successful search—just with no matching documents.

### 4.1. Naming queries at the application layer

| Position | Use case name | Index | Expected result |
|---:|---|---|---|
| 0 | `product_hits` | `catalog_lab` | Product list |
| 1 | `category_facets` | `catalog_lab` | Category aggregation |
| 2 | `pending_orders` | `orders_lab` | Pending orders |

Use case names are not automatic `_msearch` metadata. The application should keep a list of request descriptors in the exact serialized order so each response maps back to its corresponding widget or service.

## 5. Controlling concurrency and cluster load

Multi Search reduces HTTP calls, yet a single batch can spawn many search operations and shard requests. Sending overly large batches or running all searches concurrently can still overload the cluster.

| Parameter | Scope | Meaning |
|---|---|---|
| `max_concurrent_searches` | Whole `_msearch` request | Caps sub-searches executed concurrently |
| `max_concurrent_shard_requests` | Per sub-search, per node | Caps concurrent shard requests that search sends to a node |

Example:

```http
POST /_msearch?max_concurrent_searches=4&max_concurrent_shard_requests=2
{"index":"catalog_lab"}
{"query":{"match":{"title":"máy ảnh"}}}
{"index":"catalog_lab"}
{"query":{"term":{"category":"camera"}}}
{"index":"orders_lab"}
{"query":{"term":{"status":"pending"}}}
```

The default for `max_concurrent_searches` is calculated from data node count and search thread pool size; `max_concurrent_shard_requests` defaults to 5. Do not raise these limits arbitrarily because concurrent shard requests can multiply rapidly.

### 5.1. Batching strategy

- Group queries typically displayed on the same screen or in the same workflow.
- Split oversized batches into smaller bounded batches.
- Keep `max_concurrent_searches` aligned with cluster load and resources.
- Use `routing` when data has a routing key and queries can target specific shards.
- Avoid repeating the same expensive query simply due to poorly organized client requests.
- Measure total latency and per-item latency; one slow search can stall the entire response.
- Monitor search thread pool queue/rejections, CPU, heap, and participating shard counts.

## 6. Three error levels to distinguish

```text
Level 1 — Whole-request error
  Invalid NDJSON, invalid request/auth, transport error
  -> no reliable responses array

Level 2 — Single search item error
  One sub-index/query fails
  -> corresponding element in responses has error/status
  -> other elements can still succeed

Level 3 — Search item returns partial result
  Shard timeout/failure or incomplete sub-cluster
  -> hits present, but timed_out / _shards.failed / _clusters report status
```

### 6.1. Whole-request error

Common cases: invalid NDJSON body, missing newline or misaligned header-body pair, missing permissions, connection/TLS/proxy failures, or oversized payloads rejected by a gateway.

These are HTTP/request-level errors. The application must handle HTTP client exceptions/statuses; do not assume `responses` is readable.

### 6.2. Single search item error

For example, one query targets a nonexistent index while the other queries succeed. `_msearch` may return HTTP 200 while one response element contains `error` and `status`:

```json
{
  "took": 12,
  "responses": [
    {
      "took": 5,
      "timed_out": false,
      "_shards": {"total": 1, "successful": 1, "skipped": 0, "failed": 0},
      "hits": {"total": {"value": 2, "relation": "eq"}, "hits": []}
    },
    {
      "error": {
        "type": "index_not_found_exception",
        "reason": "no such index [missing_catalog]"
      },
      "status": 404
    },
    {
      "took": 4,
      "timed_out": false,
      "_shards": {"total": 1, "successful": 1, "skipped": 0, "failed": 0},
      "hits": {"total": {"value": 1, "relation": "eq"}, "hits": []}
    }
  ]
}
```

This is an illustrative response. The application must inspect every item:

- If `error` is present, mark that search item failed.
- If `error` is absent, continue checking `timed_out`, `_shards`, and `_clusters`.
- Do not discard the entire response just because one item failed, unless business rules require every search to succeed before rendering the page.

### 6.3. Zero results is not an error

A valid response can have `hits.total.value = 0` and `hits.hits = []`. This is a **successful search with 0 hits**. Never retry a query merely because `hits` is empty; retries are only appropriate for transient errors or per business rules where data may change.

## 7. Partial results from shards

A search may receive results from some shards while failing to receive results from every participating shard. Search API responses contain:

| Field | How to read |
|---|---|
| `timed_out` | `true` means search did not finish before timeout; hits may be partial or empty |
| `_shards.total` | Total participating shards |
| `_shards.successful` | Shards returning results successfully |
| `_shards.skipped` | Shards intentionally skipped via optimization/pre-filter |
| `_shards.failed` | Failed shards |
| `_shards.failures` | Details of error, index, shard, node, and reason when present |
| `hits.total.value` | Hit count or lower bound depending on relation and tracking config |
| `hits.total.relation` | `eq` is exact; `gte` is a lower bound |

Example of a search item with partial results:

```json
{
  "took": 1200,
  "timed_out": true,
  "_shards": {
    "total": 5,
    "successful": 4,
    "skipped": 0,
    "failed": 1,
    "failures": [
      {
        "shard": 2,
        "index": "catalog_lab",
        "reason": {
          "type": "node_not_connected_exception",
          "reason": "Node not connected"
        }
      }
    ]
  },
  "hits": {
    "total": {"value": 80, "relation": "gte"},
    "hits": []
  }
}
```

The application must display or log clearly that data is incomplete; never present the hit count as an exact total.

**Note:** `hits.total.relation = gte` alone does not prove a shard failed. It can also appear when `track_total_hits` caps how many hits are counted. Always read `timed_out`, `_shards.failed`, `_shards.failures`, and `track_total_hits` configuration together.

## 8. `allow_partial_search_results`

The Search API allows returning partial results by default when shards time out or fail. Each search header inside `_msearch` can control this behavior:

```http
POST /_msearch
{"index":"catalog_lab","allow_partial_search_results":true}
{"query":{"match":{"title":"máy ảnh"}}}
{"index":"catalog_lab","allow_partial_search_results":false}
{"query":{"match":{"title":"ống kính"}}}
```

- `true`: if some shards time out/fail, the search can return received results along with partial status.
- `false`: that search returns an error when a shard request times out/fails, instead of returning partial hits.
- Default is `true`, unless cluster settings change default behavior.

`allow_partial_search_results` lets you choose between availability and completeness. For content discovery pages, partial results can be helpful if the UI labels them clearly. For reconciliation, auditing, or calculations needing complete data, applications should generally reject partial results and report errors or retry per policy.

Do not confuse `allow_partial_search_results` with a query returning few hits. It controls behavior when a search fails to receive full responses from shards.

## 9. Timeout, terminate_after, and Async Search

### 9.1. Search timeout

You can set `timeout` inside each search body:

```http
POST /_msearch
{"index":"catalog_lab"}
{"query":{"match":{"title":"máy ảnh"}},"timeout":"800ms"}
{"index":"orders_lab"}
{"query":{"term":{"status":"pending"}},"timeout":"2s"}
```

Search API timeout is a per-shard processing threshold starting when the query phase begins on the shard. It is **not an overall deadline for the entire client request lifecycle**, nor does it guarantee network/serialization stages stop at that exact number.

When a timeout occurs, inspect `timed_out` and shard statuses in the response. If the application needs an overall deadline, set timeouts on the HTTP client/gateway and ensure the client genuinely aborts the request / closes the connection on expiration.

### 9.2. `terminate_after` is not a timeout

`terminate_after` caps the number of documents collected per shard. When hit, Elasticsearch stops collecting early and may mark `terminated_early: true`.

This intentionally fetches early results by document limit, distinct from timeouts, partial search policies, and request cancellation. Do not use `terminate_after` as a global timeout mechanism or to guarantee exact hit counts.

### 9.3. When to use Async Search?

Synchronous `_msearch` still waits for the combined response to return. If a long-running search needs to return partial results early and allow the client to poll the same search context for updated results, consider Async Search.

| Need | Choice |
|---|---|
| Multiple independent queries for one page | `_msearch` |
| One query searching across multiple indices with unified ranking | Multi-index `_search` |
| One long query needing early partial results and later polling | `_async_search` |
| Stopping an in-flight search | Abort HTTP request or Task Management API |

## 10. Cancelling requests via HTTP client

Elasticsearch automatically cancels search requests when the client's HTTP connection closes. Therefore, when a user switches pages, changes filters, closes a screen, clicks Cancel, or an application deadline expires, the HTTP client must **genuinely abort the request or close the connection**.

Simply stopping awaiting the result in code while leaving the HTTP request open does not guarantee Elasticsearch stops working.

### 10.1. Example with Fetch and AbortController

```javascript
const controller = new AbortController();

const request = fetch("/_msearch", {
  method: "POST",
  headers: {
    "Content-Type": "application/x-ndjson"
  },
  body: ndjsonBody,
  signal: controller.signal
});

request
  .then(response => response.json())
  .then(data => renderSearchResults(data.responses))
  .catch(error => {
    if (error.name === "AbortError") {
      // User cancelled the request.
      return;
    }
    reportSearchFailure(error);
  });

// When user clicks Cancel or leaves screen:
controller.abort();
```

`AbortController.abort()` instructs the browser to cancel the fetch. Whether transport closes the connection all the way to Elasticsearch depends on proxies/gateways and network setup; verify real behavior via task tracking in staging.

### 10.2. Rules when the UI sends rapid sequential searches

An autocomplete box or filter panel may fire a new request on every input change. Hold a handle to the in-flight request, cancel the old request on new input, send the new request with a fresh request ID, and render only responses belonging to the current request.

Cancellation is not always instant. An older response can still arrive right as a new request starts; the UI must prevent stale responses from overwriting newer results.

## 11. Cancelling searches with the Task Management API

You can inspect running tasks:

```http
GET /_tasks?actions=*search&detailed=true
```

Search tasks usually have actions like `indices:data/read/search`. Notable fields:

- `node` and `id`: task identifier.
- `action`: running operation type.
- `description`: search identifying information.
- `running_time_in_nanos`: elapsed running time.
- `cancellable`: whether the task can be cancelled.
- `cancelled`: whether a cancellation command has been processed.
- `headers`: may contain `X-Opaque-Id` sent by the client.

Cancel only tasks matching the request to stop and having `cancellable: true`.

### 11.1. Attaching `X-Opaque-Id` for tracking

When sending a request, attach a correlation ID:

```http
POST /_msearch
X-Opaque-Id: catalog-page-req-8f31
Content-Type: application/x-ndjson

{"index":"catalog_lab"}
{"query":{"match":{"title":"máy ảnh"}}}
{"index":"orders_lab"}
{"query":{"term":{"status":"pending"}}}
```

`X-Opaque-Id` is placed by Elasticsearch into headers/task metadata to help identify requests. Use random IDs or system correlation IDs; never embed access tokens, personal data, or sensitive query text in this value.

Check tasks:

```http
GET /_tasks?actions=*search&detailed=true&group_by=none
```

Locate tasks whose `headers.X-Opaque-Id` matches the request ID and confirm `cancellable` is `true`. One `_msearch` can spawn multiple search tasks; do not assume there is always a single task ID for the entire batch.

### 11.2. Sending the cancel command

Task IDs have the format `<node_id>:<task_number>`. Example:

```http
POST /_tasks/oTUltX4IQMOUUVeiohTt8A:464/_cancel
```

The API may report that the task received the cancellation command. Tasks do not necessarily stop the instant the command arrives: Elasticsearch must wait for a safe stopping point and may still have related work to wrap up.

After sending the command, re-check the task list to observe `cancelled` and confirm the task disappears once finished. Permissions usually require `monitor` to list tasks and cluster-scope `manage` to cancel tasks.

The Task Management API carries beta/subject-to-change notices in API docs; check your exact version and cluster privileges. Avoid calling `POST /_tasks/_cancel` unfiltered in shared environments as it can target more tasks than intended.

## 12. Combining cancellation, timeout, and retry

These three mechanisms have distinct purposes:

| Mechanism | Who initiates? | Meaning |
|---|---|---|
| Client abort | Browser / application | User or deadline no longer needs results |
| Task cancel | Application / admin via Task API | Asks Elasticsearch to stop a specific task |
| Search timeout | Search body or cluster setting | Caps shard-side search processing time |

Retrying is a separate decision from cancellation. Never retry a request after the user cancelled it; nor continuously retry an overly expensive query unchanged.

### 12.1. Controlled retries

Retry when an error is likely transient, indices/shards have recovered, the query still matters to the user, and the deadline has not elapsed. Applications should retry only the failed search item rather than resending the whole batch when other items already succeeded.

Apply exponential backoff with jitter, max retry attempts, and an overall deadline. Search is a read operation, yet retries still multiply cluster load; retry storms are another form of overload.

### 12.2. Do not mask partial results with infinite retries

A search item with `timed_out: true` or `_shards.failed > 0` should be recorded as partial/failed per policy. If one retry succeeds, you can replace it with the fresh result. If it still fails, return an explicit status to the caller.

Do not mix hits from a partial run with hits from a retried run as if they came from the same snapshot. Each search can observe data at different points in time; if pagination or aggregation consistency is required, consider Point in Time and suitable snapshot design.

## 13. Application result status model

Normalize statuses per search item instead of passing raw Elasticsearch responses across all layers.

| Application status | Detection criteria | Handling |
|---|---|---|
| `COMPLETE` | No error, no timeout, no shard/cluster failure | Display as complete results |
| `EMPTY` | Search completed, `hits.total.value = 0` | Display empty-results state |
| `PARTIAL` | Has hits, yet `timed_out`, shard failure, or cluster partial | Display with incomplete-data label |
| `FAILED` | Response item has `error/status`, or whole request failed | Display error and allow appropriate retry |
| `CANCELLED` | Client aborted or task received cancellation | Stop loading; do not report search success |
| `TIMED_OUT` | Deadline/timeout elapsed | May keep partial hits if policy allows, but must surface timeout |

`EMPTY` is a special success state, not an error. `PARTIAL` differs from `FAILED`: partial may contain useful yet incomplete data. If business rules disallow partial results, the application can treat partial as unusable and trigger a retry or error state.

### 13.1. Evaluation flow for each response item

```text
Receive responses[i]
      |
      v
Has error/status?
   | Yes -> FAILED
   |
   No
      |
      v
timed_out = true
or _shards.failed > 0
or _clusters.partial/failed > 0?
   | Yes -> PARTIAL / TIMED_OUT
   |
   No
      |
      v
hits.total.value = 0?
   | Yes -> EMPTY
   |
   No -> COMPLETE
```

This logic is illustrative. When using Cross-Cluster Search, also check `_clusters`. If `track_total_hits` is capped, `relation: gte` only indicates the hit count is a lower bound, without automatically turning the search into partial.

### 13.2. Displaying partial results

A good UI preserves results from completed search items, flags when part of the data is unavailable, shows dedicated status for failed widgets, and lets users retry individual widgets as needed. Never display partial aggregations as complete figures in financial/reconciliation reports.

Log correlation ID, index, query use case, `took`, `timed_out`, shard failures, and final status. Never treat `hits.total.value` as an absolute count when `relation` is `gte`.

## 14. Spring Boot integration example with WebClient

Below is how to send NDJSON using Spring WebFlux `WebClient`. This preserves the NDJSON body and provides a subscription handle for cancelling requests.

### 14.1. Building the NDJSON body

```java
String ndjson = String.join("\n",
    "{\"index\":\"catalog_lab\"}",
    "{\"query\":{\"match\":{\"title\":\"máy ảnh\"}},\"size\":5}",
    "{\"index\":\"orders_lab\"}",
    "{\"query\":{\"term\":{\"status\":\"pending\"}},\"size\":10}"
) + "\n";
```

The final line has a newline. Do not serialize this entire string as a quoted JSON string; the HTTP body must be raw NDJSON.

### 14.2. Sending the request and handling the response

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.Disposable;
import reactor.core.publisher.Mono;

WebClient elasticsearch = WebClient.builder()
    .baseUrl("http://localhost:9200")
    .defaultHeader("X-Opaque-Id", "catalog-page-req-8f31")
    .build();

Mono<JsonNode> responseMono = elasticsearch.post()
    .uri("/_msearch")
    .contentType(MediaType.parseMediaType("application/x-ndjson"))
    .bodyValue(ndjson)
    .retrieve()
    .bodyToMono(JsonNode.class);

Disposable inFlight = responseMono.subscribe(
    response -> {
        JsonNode responses = response.path("responses");
        for (int i = 0; i < responses.size(); i++) {
            JsonNode item = responses.get(i);
            if (item.has("error")) {
                // Mark search item i as failed.
                continue;
            }

            boolean timedOut = item.path("timed_out").asBoolean(false);
            int failedShards = item.path("_shards")
                .path("failed").asInt(0);

            if (timedOut || failedShards > 0) {
                // Handle PARTIAL per application policy.
            } else {
                // Handle complete results.
            }
        }
    },
    error -> {
        // HTTP, transport, or response parsing error.
    }
);

// When user clicks Cancel or component is disposed:
inFlight.dispose();
```

The example uses `JsonNode` to focus on classifying responses. In production, map each item to its corresponding DTO/use case, record correlation IDs, and handle errors per widget.

`Disposable.dispose()` cancels the Reactive subscription. For Elasticsearch to auto-cancel the search, the HTTP connector must propagate cancellation down to transport and close/abort the request. Verify with your actual HTTP connector (e.g., Reactor Netty), reverse proxies, and cluster task lists; cancelling an application-level publisher is no substitute for verifying network behavior.

### 14.3. Splitting responses into business results

A DTO can contain:

```java
public record SearchPartResult<T>(
    String name,
    SearchPartStatus status,
    T data,
    String errorMessage,
    long tookMillis,
    int failedShards
) {}

public enum SearchPartStatus {
    COMPLETE,
    EMPTY,
    PARTIAL,
    FAILED,
    CANCELLED,
    TIMED_OUT
}
```

The list of request descriptors must maintain the exact order of NDJSON pairs. When reading `responses[i]`, use descriptor `i` to know which widget/service the result belongs to. Do not rely on internal execution order or `took` to match results.

## 15. Protection and operational observability

An `_msearch` endpoint can allow clients to submit many queries to the cluster. The backend must enforce:

- Allowed indices/aliases; never let clients search arbitrary indices.
- Allowed fields and query shapes; cap query complexity, wildcards, and aggregations.
- Maximum search items per batch.
- `size`, page size, `track_total_hits`, `timeout`, and concurrency.
- Mandatory tenant filters/routing; never let clients bypass data scopes.
- Index `read` permissions and Task API privileges granted only to services that need them.
- `X-Opaque-Id` for request tracing, without placing sensitive info in headers.

### 15.1. Metrics to monitor

| Metric | Meaning |
|---|---|
| `_msearch` request count | Batch traffic volume |
| Search items/request | Average and high-percentile batch size |
| Total and per-item `took` | Spot a single sub-search slowing the batch |
| `responses[i].error` rate | Independent failures by use case |
| `timed_out` and `_shards.failed` rate | Partial results |
| Client-aborted request count | Cancellation demand and wasted queries |
| Search thread pool queue/rejections | Search execution pressure |
| Retry count and retry success | Recovery quality, retry storm risk |
| Response size | Serialization/network cost and app memory |

An `_msearch` with high total `took` might consist of one very slow query and many fast ones; looking solely at total time is insufficient to locate the cause. Measure per-item latency by use case/index.

## 16. Common errors and fixes

| Symptom | Possible cause | Resolution direction |
|---|---|---|
| `_msearch` returns 400 | Invalid NDJSON, body not in header/body pairs, missing newline | Check every line and trailing newline |
| HTTP 200 yet one element errors | Individual search item failed | Check `responses[i].error` and `status` |
| Response count does not match expected search count | Header/body mismatch or bad serialization | Count NDJSON pairs before sending |
| Response assigned to wrong widget | App failed to preserve request order | Keep descriptor list matching NDJSON order |
| Hits returned yet data is incomplete | `timed_out` or shard failure | Check `timed_out`, `_shards.failed`, `failures` |
| `hits.total.relation` is `gte` | Hit count capped or lower bound only | Check `track_total_hits`; do not infer shard failure from relation alone |
| One slow search item slows the page | Synchronous `_msearch` waits for full batch response | Cut query cost, split independent widgets, or consider Async Search |
| UI cancelled yet task keeps running | HTTP connection not aborted/closed or server not yet at safe stop point | Check connector, `X-Opaque-Id`, task list, and `cancelled` status |
| Cancelled task does not vanish immediately | Elasticsearch must finish related work before stopping | Re-check tasks; avoid endlessly spamming cancel |
| Cluster overloaded when batch grows | Too many concurrent searches / shard requests | Reduce batch, `max_concurrent_searches`, `max_concurrent_shard_requests` |
| Retries spike cluster load | Retrying without backoff or retrying whole batch | Retry only failed items with limits, exponential backoff, and jitter |
| Task not found to cancel | Search finished quickly, task gone, bad filter, or missing privilege | Check `GET /_tasks?actions=*search&detailed=true`, `monitor` privilege |
| Partial data shown as complete | App ignored shard/timeout metadata | Normalize `COMPLETE/PARTIAL/FAILED` status before rendering |
| Missing index silently ignored | Inappropriate `ignore_unavailable`/`allow_no_indices` | Check headers and index expressions; ignore only intentionally |

### 16.1. Debug checklist

1. Verify the count of NDJSON header/body pairs and trailing newline.
2. Check `Content-Type: application/x-ndjson`.
3. Check whole-request HTTP status.
4. Count `responses` elements and match by exact request order.
5. For each item, inspect `error`, `status`, `timed_out`, `_shards`, and `_clusters`.
6. If partial, check shard failure reasons, node health, and timeouts.
7. If cancellation is needed, verify the client aborts the connection and the task has `cancellable: true`.
8. Use `X-Opaque-Id` to correlate requests with tasks/logs.
9. Measure per-item latency, concurrency, queue/rejections, and response size.
10. Retry failed items only when the request still matters and the cluster can recover.

## 17. Self-check questions

**Q1.** What body format does `_msearch` use?  
*Answer:* NDJSON, consisting of header/body pairs; each JSON object on a single line and the final line ending with a newline.

**Q2.** What must `Content-Type` be set to?  
*Answer:* `application/x-ndjson`.

**Q3.** Does `_msearch` response preserve request order?  
*Answer:* Yes. Element `responses[i]` corresponds to the `i`-th search sent.

**Q4.** Does an `error` in one response item mean the entire `_msearch` failed?  
*Answer:* Not necessarily. Other search items can still succeed.

**Q5.** Does HTTP 200 guarantee all search items completed fully?  
*Answer:* No. Check every item, `timed_out`, `_shards`, and `_clusters`.

**Q6.** Is `hits.total.value = 0` an error?  
*Answer:* No. It is a successful search with no matching documents.

**Q7.** What does `timed_out: true` indicate?  
*Answer:* The search did not complete before timeout; hits may be partial or empty.

**Q8.** How does `_shards.failed` differ from `_shards.skipped`?  
*Answer:* `failed` counts failed shards; `skipped` counts shards skipped by optimization/pre-filter mechanisms.

**Q9.** Does `hits.total.relation = gte` always mean a shard failure?  
*Answer:* No. It can result from `track_total_hits` capping the count.

**Q10.** What does `allow_partial_search_results: false` do?  
*Answer:* Causes the search to return an error instead of partial results when shard requests time out or fail.

**Q11.** What does `max_concurrent_searches` control?  
*Answer:* The number of sub-searches `_msearch` executes concurrently.

**Q12.** How do you make Elasticsearch automatically cancel a search on client abort?  
*Answer:* The client must genuinely close/abort the HTTP connection; Elasticsearch auto-cancels searches when the connection closes.

**Q13.** Why is `X-Opaque-Id` useful?  
*Answer:* Correlates requests with tasks/logs for tracing and locating tasks to cancel.

**Q14.** Does task cancellation stop immediately?  
*Answer:* Not guaranteed. Elasticsearch stops when safe and may need to finish related work.

**Q15.** When should Async Search be used instead of `_msearch`?  
*Answer:* When a single long search needs to return early partial results and allow polling the same search context for updated results.

## 18. Official references

1. [Run multiple searches — Multi Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-msearch).
2. [The Search API — timeout, partial results, and search cancellation](https://www.elastic.co/docs/solutions/search/the-search-api).
3. [Run a search — partial search results, timeout, and response fields](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search).
4. [Get all tasks — Task Management API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-tasks-list).
5. [Cancel a task — Task Management API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-tasks-cancel).
6. [Run an async search — Async Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-async-search-submit).
7. [Search thread pool settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/thread-pool-settings).
8. [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java).
9. [Spring WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html).
10. [Elasticsearch security privileges](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/controlling-access-at-the-document-field-level).

When implementing, check the API versions of your cluster, Java client, and Spring release train. Specifically verify HTTP connector abort behavior, Task API privileges, and cluster partial results configuration.

## 19. Lab data cleanup

Run delete commands only after completing practice on your dedicated lab indices and when the data is no longer needed:

```http
DELETE /catalog_lab
DELETE /orders_lab
```

These commands delete the indices and all documents inside them. Never run them on production or shared indices.
