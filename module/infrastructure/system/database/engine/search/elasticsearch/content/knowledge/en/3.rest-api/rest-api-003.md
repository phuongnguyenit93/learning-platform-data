# Reading Success Responses, HTTP Status Codes, and Error Structures in the Elasticsearch REST API

## 1. Objectives and Context

In the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, learners work with Elasticsearch to **index, perform full-text search, and analyze document data**, spanning mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shards, performance, security, backups, and Java/Spring Data Elasticsearch integration. When using the REST API, success at the HTTP protocol level is not enough to confirm that the data is correct or that the entire operation succeeded.

This lesson belongs to the **REST API** chapter, focusing on **“Reading Success Responses, HTTP Status Codes, and Error Structures”**. After studying it, you will be able to:

- Read the status line, headers, and JSON body when calling Elasticsearch via Kibana Dev Tools, `curl`, or a Java application.
- Distinguish `200 OK`, `201 Created`, `404 Not Found`, `409 Conflict`, `429 Too Many Requests`, and other status codes based on endpoint context.
- Understand `result`, `found`, `_shards`, `hits`, `timed_out`, `acknowledged`, `errors`, and `items` across each API group.
- Analyze `error.type`, `error.reason`, `error.root_cause`, `caused_by`, and `status` to pinpoint error causes.
- Handle cases where **HTTP succeeds but partial operations fail**, deciding whether to retry, fix the query, or report a business error.

> **Guiding rule:** Check the **HTTP status code first**, then read the **schema of the specific API**, and only then conclude business-level success. Never infer “everything is done” solely from `status = 200`.

The JSON responses below are practical structural illustrations; node names, shard counts, `_score` values, timings, and error contents vary by data, cluster configuration, version, and API.

## 2. Anatomy of an HTTP Response

An HTTP response typically has a **status line**, **headers**, a blank line, and a **body**:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "_index": "products",
  "_id": "P001",
  "_version": 1,
  "result": "created",
  "_shards": {
    "total": 2,
    "successful": 1,
    "failed": 0
  },
  "_seq_no": 0,
  "_primary_term": 1
}
```

Meaning:

| Part | How to read | What to remember |
|---|---|---|
| Status line | `201 Created` | Indicates the outcome of the API call at the HTTP level |
| Header | `Content-Type: application/json` | Tells the client the body format; some APIs return plain text, others have no body |
| `_index`, `_id` | Index name and document ID | Confirms the target object operated upon |
| `result` | `created` | Indicates the specific outcome, which may differ even among successful HTTP responses |
| `_version`, `_seq_no`, `_primary_term` | Version / concurrency coordination info | Useful for optimistic concurrency control |
| `_shards` | Shard counts and write status | Reflects shard-level acknowledgment; not proof that other applications can already search the data |

APIs returning JSON normally use the `Content-Type: application/json` header or a media type carrying version compatibility info. `HEAD` APIs return no body; some `_cat` administrative APIs return text by default and can use `?format=json` to return JSON. Clients must rely on **endpoint documentation and Content-Type** rather than always assuming the body is a JSON object.

### Three Verification Levels After Every Call

1. **HTTP:** Did it connect and receive a response? Is the status in the success or error range?
2. **API:** How does the body report `found`, `result`, `errors`, `timed_out`, `_shards.failed`, or `acknowledged`?
3. **Business:** Does the result satisfy actual requirements? For example, an order needs to see the exact price at confirmation time, whereas a search page may tolerate slightly stale data.

## 3. Common HTTP Status Code Table

| Code | General meaning | Example in Elasticsearch | Initial handling |
|---|---|---|---|
| `200 OK` | Request completed per endpoint rules | `GET /_search`; get document; update/delete succeeded; `_bulk` processed batch | Read the body to determine what was found and whether partial errors occurred |
| `201 Created` | Resource/document created successfully | Indexing a new document | Read `result: "created"`, `_id`, and metadata |
| `202 Accepted` | Request accepted for processing | Applies only when a **specific endpoint** defines async acceptance/processing | Check task/status per endpoint contract; do not assume work is finished |
| `204 No Content` | Success with no body | Depends on endpoint/HTTP infrastructure; not the default response for most Elasticsearch operations | Do not attempt to parse JSON from an empty body |
| `400 Bad Request` | Invalid request syntax, parameters, or data | Malformed Query DSL, field type rejected by mapping, request parse failure | Fix request or data based on `error.type` and `reason` |
| `401 Unauthorized` | Missing or invalid credentials | Missing/invalid credential or API key | Check authentication config; do not blindly retry with the same invalid credentials |
| `403 Forbidden` | Authenticated, but lacking permission or blocked by policy | Not permitted to `read`/`write`/`manage` the resource | Check roles/privileges and permission scope |
| `404 Not Found` | Object or resource not found per API semantics | `GET /index/_doc/id` missing document; index does not exist | Distinguish “document missing” from “index does not exist” |
| `409 Conflict` | State or version conflict | `op_type=create` with existing ID; `if_seq_no`/`if_primary_term` mismatch | Read current state, reconcile contention, or adjust logic |
| `413 Content Too Large` | Payload exceeds limit | Bulk request larger than proxy/server limit | Split into smaller batches; check size configuration and limits |
| `429 Too Many Requests` | System rejected/throttled due to load or limits | Rejected write/search, circuit breaker tripped depending on cause | Bounded retry with backoff, reduce concurrency, monitor resources |
| `500 Internal Server Error` | Server-side error | Unhandled internal failure | Record details safely, investigate; retry depends on operation semantics |
| `502 Bad Gateway`, `504 Gateway Timeout` | Proxy/gateway layer error | Proxy did not receive valid response or timed out waiting | Check both proxy and Elasticsearch; operation outcome may be indeterminate |
| `503 Service Unavailable` | Service temporarily unable to respond | Cluster/node/shard or required component not ready | Bounded retry if safe; inspect cluster health |

**Not every API returns every code in this table.** Behavior depends on the endpoint, Elasticsearch version, and infrastructure in front of the cluster. For example, `202` and `204` are standard HTTP codes, but you must not assume a specific Elasticsearch operation returns them without checking the API contract.

Beyond the numeric code, keep in mind:

- `401` concerns **authentication**; `403` usually concerns **authorization** or an access policy. Pinpoint the exact cause before granting additional privileges.
- `429` signals resource pressure or throttling limits; simply increasing timeouts usually does not solve the root cause.
- `500`/`502`/`503`/`504` do not tell you definitively whether a write took effect; retries require **idempotency**.
- `404` can be a normal outcome of an existence check, or a sign of a misconfigured index/alias name.

## 4. Reading Responses for Create, Get, Update, and Delete Document Operations

Assume the `products` index has already been created with an appropriate mapping. You can try these requests in **Kibana Dev Tools → Console**, which uses Console's shorthand HTTP syntax.

### 4.1. Index a New Document: `201` and `result: created`

```http
PUT /products/_doc/P001?refresh=wait_for
{
  "name": "Tai nghe Bluetooth",
  "price": 1590000,
  "in_stock": true
}
```

Example response when `P001` does not yet exist:

```http
HTTP/1.1 201 Created

{
  "_index": "products",
  "_id": "P001",
  "_version": 1,
  "result": "created",
  "_shards": {
    "total": 2,
    "successful": 1,
    "failed": 0
  },
  "_seq_no": 5,
  "_primary_term": 1
}
```

If you send `PUT /products/_doc/P001` again without enabling `op_type=create`, Elasticsearch can **replace the document** with a `200 OK` response and `result: "updated"`. Both the first and subsequent writes can be considered API successes, yet `result` reveals the difference.

- `_id` is the document ID.
- `_version` increments when the document changes under the versioning mechanism.
- `_seq_no` and `_primary_term` can be used to guard concurrent writes via `if_seq_no` and `if_primary_term`.
- `_shards.successful` shows how many shard copies reported success for the operation; evaluate it relative to total and replica settings rather than requiring `successful = total` in all scenarios.
- `refresh=wait_for` waits for an appropriate refresh so newly written content becomes visible in search; it **does not create a distributed transaction** across Elasticsearch and PostgreSQL, nor guarantee that external consumers have finished updating.

### 4.2. GET an Existing Document: `200` and `found: true`

```http
GET /products/_doc/P001
```

```http
HTTP/1.1 200 OK

{
  "_index": "products",
  "_id": "P001",
  "_version": 1,
  "_seq_no": 5,
  "_primary_term": 1,
  "found": true,
  "_source": {
    "name": "Tai nghe Bluetooth",
    "price": 1590000,
    "in_stock": true
  }
}
```

`found: true` confirms the document existed at the time of the GET call. `_source` holds the original stored data and may be filtered or omitted if the request/mapping is configured otherwise; therefore clients should not assume every GET always contains all original fields.

### 4.3. GET a Non-Existent Document: `404` and `found: false`

```http
GET /products/_doc/UNKNOWN
```

```http
HTTP/1.1 404 Not Found

{
  "_index": "products",
  "_id": "UNKNOWN",
  "found": false
}
```

This can be an **expected business result** (no product `UNKNOWN` exists). The body does not need an `error` object. If the entire `products` index does not exist, the response typically includes `error.type: "index_not_found_exception"`, even though the status code is also `404`.

**Operational takeaway:** Handling `404` must consider the **request path** and **body shape**, not solely the status code.

### 4.4. HEAD to Check Existence: Read Status Only

```http
HEAD /products/_doc/P001
```

- `200`: document exists.
- `404`: document does not exist (or resource is inaccessible per endpoint semantics).
- No JSON body is returned to read `found` or `error`.

Similarly, `HEAD /products` checks whether the index exists. Because there is no body, ensure your Java handler does not unconditionally invoke a JSON parser on every HTTP response.

### 4.5. DELETE or UPDATE: Check `result`

```http
DELETE /products/_doc/P001
```

Example response:

```json
{
  "_index": "products",
  "_id": "P001",
  "_version": 2,
  "result": "deleted",
  "_shards": {
    "total": 2,
    "successful": 1,
    "failed": 0
  },
  "_seq_no": 6,
  "_primary_term": 1
}
```

If the document is already gone, the Delete API can return `404` with `result: "not_found"`. With the Update API, `result` can be `updated`, or `noop` when the system determines no data change is needed. Thus, the HTTP code and `result` value should be examined together.

## 5. Reading Search API Responses

With Query DSL, search results have a different structure from Index/Get APIs. Example:

```http
POST /products/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe" } }
      ],
      "filter": [
        { "term": { "in_stock": true } }
      ]
    }
  },
  "size": 2,
  "aggs": {
    "by_stock": {
      "terms": { "field": "in_stock" }
    }
  }
}
```

Illustrative response:

```http
HTTP/1.1 200 OK

{
  "took": 8,
  "timed_out": false,
  "_shards": {
    "total": 1,
    "successful": 1,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": {
      "value": 2,
      "relation": "eq"
    },
    "max_score": 1.82,
    "hits": [
      {
        "_index": "products",
        "_id": "P010",
        "_score": 1.82,
        "_source": {
          "name": "Tai nghe Bluetooth",
          "price": 1590000,
          "in_stock": true
        }
      },
      {
        "_index": "products",
        "_id": "P011",
        "_score": 1.21,
        "_source": {
          "name": "Tai nghe có dây",
          "price": 390000,
          "in_stock": true
        }
      }
    ]
  },
  "aggregations": {
    "by_stock": {
      "doc_count_error_upper_bound": 0,
      "sum_other_doc_count": 0,
      "buckets": [
        { "key": 1, "key_as_string": "true", "doc_count": 2 }
      ]
    }
  }
}
```

The numbers and buckets above only illustrate structure. In particular, aggregation `key` and `key_as_string` values depend on field/return types; when writing a client, read according to the actual schema rather than hardcoding display assumptions from examples.

### 5.1. Key Fields

| Field | Meaning | Common mistake |
|---|---|---|
| `took` | Time Elasticsearch spent processing the request, usually in ms | Treating this as end-to-end latency including network, proxy, and application |
| `timed_out` | Whether the query partially or fully timed out at the search processing layer | Checking only HTTP `200` and ignoring this flag |
| `_shards.total` | Number of shards involved in the request | Confusing this with document count or node count |
| `_shards.successful` / `failed` / `skipped` | Execution status across shards | Treating results as complete when shards failed |
| `hits.total.value` | Hit count under the configured tracking setting | Assuming it is always the exact total |
| `hits.total.relation` | `eq` means exact equality; `gte` means at least | Ignoring `relation` when displaying pagination or total counts |
| `hits.hits[]` | List of documents returned per query/size | Confusing returned count with total hit count |
| `_score` | Relevance score of the hit in query context | Treating it as a probability or comparing it absolutely across different queries |
| `_source` | Document content (if returned) | Assuming every field is always present |
| `aggregations` | Computed aggregation results requested | Misbelieving aggregations run only over the `size` returned hits |

**Note on `hits.total`:** Elasticsearch may only count accurately up to an optimization threshold. For example, `"total": {"value": 10000, "relation": "gte"}` means **at least 10,000 hits**, not necessarily exactly 10,000. If the product requires showing an exact total, evaluate `track_total_hits: true` alongside its performance cost.

When you only want aggregation results, you can use `size: 0`; `hits.hits` will be empty even though the total number of matching documents can still be large. When sorting by a field with score tracking disabled, `_score` or `max_score` can be `null`, which is not an error.

### 5.2. HTTP `200` With Problematic Search Results

A search request can return HTTP `200` even if some shards fail, when configured to allow **partial search results**:

```json
{
  "took": 150,
  "timed_out": false,
  "_shards": {
    "total": 3,
    "successful": 2,
    "skipped": 0,
    "failed": 1,
    "failures": [
      {
        "shard": 0,
        "index": "products",
        "node": "node-example",
        "reason": {
          "type": "query_shard_exception",
          "reason": "failed to create query"
        }
      }
    ]
  },
  "hits": {
    "total": { "value": 5, "relation": "eq" },
    "max_score": 1.3,
    "hits": []
  }
}
```

This is a condensed example and must not be used to assume `hits.total` remains strictly reliable after a shard error. If `_shards.failed > 0` or `timed_out: true`, displayed data may be **incomplete**. For systems requiring complete results, consider `allow_partial_search_results=false` and handle errors accordingly; this parameter does not turn a search result into a transaction.

**Proper handling rule:** the client reads `HTTP status`, `timed_out`, `_shards.failed`, and the policy for accepting incomplete results. A search returning 0 hits with `timed_out:false` and `failed:0` is a valid search result, not a `404` error.

### 5.3. Cluster Health Colors Are Not HTTP Status Codes

`GET /_cluster/health` can return HTTP `200 OK` with a body containing `"status": "green"`, `"yellow"`, or `"red"`. This is the **shard/cluster allocation state**, not an HTTP status:

- `green`: primary and replica shards are allocated as expected.
- `yellow`: primary shards are allocated, but some replica shards are unassigned.
- `red`: one or more primary shards are unassigned.

Do not treat `200 OK` as proof of a `green` cluster, nor treat the string `red` as HTTP `500`. Monitor additional related metrics and actual service impact.

## 6. Bulk API: Request-Level Success, Item-Level Errors

`_bulk` is the most important example of why checking only HTTP status is insufficient. A valid bulk request can process some documents while failing on others, and still return **HTTP 200**.

Bulk requests use **NDJSON**: each action line is followed by a source line when the action requires one; the payload needs a trailing newline. In Dev Tools:

```http
POST /_bulk
{ "index": { "_index": "products", "_id": "P020" } }
{ "name": "Tai nghe thể thao", "price": 990000 }
{ "index": { "_index": "products", "_id": "P021" } }
{ "name": "Loa di động", "price": "khong-phai-so" }
```

**Example condition:** the current mapping of `price` is `long`. Document `P021` therefore has an invalid price value.

Condensed response:

```http
HTTP/1.1 200 OK

{
  "took": 19,
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "products",
        "_id": "P020",
        "status": 201,
        "result": "created"
      }
    },
    {
      "index": {
        "_index": "products",
        "_id": "P021",
        "status": 400,
        "error": {
          "type": "document_parsing_exception",
          "reason": "failed to parse field [price] of type [long]"
        }
      }
    }
  ]
}
```

Three things to read:

1. **HTTP status:** `200` indicates the Bulk API received/processed the request at the batch level; it does not prove every item succeeded.
2. **`errors`:** `true` means at least one item failed; `false` means no item errors were reported in the batch response.
3. **`items[]`:** Each element corresponds to an action in request order and contains an object keyed by action name (`index`, `create`, `update`, `delete`), holding `status` and `error` on failure.

When `errors: true`, you must **record and handle the failed items specifically**; do not blindly retry the entire batch. Only retry items with transient reasons and safe-to-repeat operations; `400` mapping/parsing errors require fixing data or mappings. When a batch is rejected completely at the HTTP level, distinguish scenarios where the request did not execute from indeterminate outcomes to choose an idempotent strategy.

Example of bounded retry when an item returns `429`:

```text
for each item in bulk response:
    if status in 200..299:
        mark_success(item)
    else if status in {429, 503} and retry_budget_available:
        enqueue_retry_with_backoff_and_jitter(item)
    else:
        record_failed_item_for_investigation(item)
```

This pseudocode only illustrates the principle. In practice, track IDs, actions, minimal payload needed for retries, max attempts, timeouts, dead-letter queues, and duplicate protection. `409` can be an expected conflict on `create`; decide handling based on business logic rather than automatically treating it as a system failure.

## 7. Elasticsearch Error Structure

When a request fails at the API level, the JSON body **usually** has an `error` object along with a `status` code. Example querying a non-existent index:

```http
GET /products_missing/_search
```

```http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "error": {
    "root_cause": [
      {
        "type": "index_not_found_exception",
        "reason": "no such index [products_missing]",
        "resource.type": "index_or_alias",
        "resource.id": "products_missing",
        "index_uuid": "_na_",
        "index": "products_missing"
      }
    ],
    "type": "index_not_found_exception",
    "reason": "no such index [products_missing]",
    "resource.type": "index_or_alias",
    "resource.id": "products_missing",
    "index_uuid": "_na_",
    "index": "products_missing"
  },
  "status": 404
}
```

| Field | Meaning | Usage |
|---|---|---|
| `status` | HTTP code corresponding to the API-level error | Compare with status line; do not confuse with individual Bulk item statuses |
| `error.type` | Categorized error type, e.g., `index_not_found_exception` | Classify errors for logging and control flow design |
| `error.reason` | Short explanation of the cause | Diagnostics; do not treat as a stable text format for parsing |
| `error.root_cause[]` | Root causes reported by Elasticsearch | Identify the specific cause instead of looking only at the outer wrapper error |
| `error.caused_by` | Nested deeper exception cause, if present | Analyze parser, mapping, conversion, or shard errors |
| `error.failed_shards[]` | Information on failed shards, if present | Identify index, shard, node, and reason in search errors |
| Auxiliary fields | E.g., `index`, `resource.id`, `stack_trace` when enabled | Use only when present; do not hardcode one schema for every error type |

**Not all errors have this exact structure.** Some endpoints return `found:false` or `result:not_found` without `error`, Bulk nests errors inside `items[]`, proxy errors may be HTML/text, and `HEAD` has no body. Clients must verify data types and field presence before accessing fields.

### 7.1. Distinguishing `root_cause` from `caused_by`

- `root_cause` is usually an **array**, which can hold one or more primary errors aggregated by Elasticsearch.
- `caused_by` is usually a **nested object** inside an error when a deeper technical cause exists.
- `reason` is an investigative message; its wording varies across versions, inputs, and situations.

For example, a mapping error when sending the wrong type for `price` may be represented as a `document_parsing_exception` whose `caused_by` is a numeric conversion error. When seeing a generic `error.type`, read `caused_by.type` and `caused_by.reason` to identify which field failed.

### 7.2. Error Types to Recognize

| `error.type` / error pattern | Common code | How to interpret |
|---|---|---|
| `index_not_found_exception` | `404` | Wrong index/alias name, not yet created, or deleted |
| `resource_not_found_exception` | `404` | Corresponding task/resource not found, depending on API |
| `parsing_exception`, `x_content_parse_exception` | `400` | Invalid JSON, Query DSL, or parameters |
| `document_parsing_exception`, `mapper_parsing_exception` | `400` | Document data does not match mapping |
| `illegal_argument_exception` | `400` or API-context-specific code | Invalid parameter, operation, or configuration |
| `security_exception` | `401` or `403` depending on cause | Authentication, authorization, or security policy |
| `version_conflict_engine_exception` | `409` | Concurrent update, version/seq_no/primary_term mismatch |
| `es_rejected_execution_exception` | `429` in many scenarios | Node queue/processing capacity is overloaded |
| `circuit_breaking_exception` | Usually `429` | Request exceeds memory protection limit; inspect exact response |
| `unavailable_shards_exception` | Depends on endpoint and cluster state | Required shard unavailable; cluster may need inspection |

The error/code pairs in this table are **common patterns**. Do not build rigid classification based on a single `error.type` alone or expect every Elasticsearch version to return identical error strings. When analyzing incidents, combine **HTTP code + API path + error.type + reason + cluster state**.

### 7.3. Example of `400` from Invalid Query DSL

```http
POST /products/_search
{
  "query": {
    "matchh": {
      "name": "tai nghe"
    }
  }
}
```

A typical error response:

```json
{
  "error": {
    "root_cause": [
      {
        "type": "parsing_exception",
        "reason": "unknown query [matchh]"
      }
    ],
    "type": "parsing_exception",
    "reason": "unknown query [matchh]"
  },
  "status": 400
}
```

Change `matchh` to `match` and check the Query DSL structure. Retrying repeatedly with the same invalid payload will not resolve the error.

### 7.4. Example of `409` from a Write Conflict

```http
PUT /products/_doc/P001?op_type=create
{
  "name": "Tai nghe mới"
}
```

If `P001` already exists, a Create operation by ID can return:

```json
{
  "error": {
    "root_cause": [
      {
        "type": "version_conflict_engine_exception",
        "reason": "[P001]: version conflict, document already exists"
      }
    ],
    "type": "version_conflict_engine_exception",
    "reason": "[P001]: version conflict, document already exists"
  },
  "status": 409
}
```

This can be an **expected** conflict when enforcing unique creation. Depending on business logic, the application may show “product already exists” or read the latest state before deciding to update, rather than overwriting blindly to suppress the error.

## 8. Distinguishing Protocol Errors, API Errors, and Business Errors

A single flow can have multiple failure points:

```mermaid
flowchart TD
    A[Send Elasticsearch request] --> B{HTTP response received?}
    B -->|No| N[Network / TLS / client timeout error]
    B -->|Yes| C{HTTP status}
    C -->|4xx or 5xx| D[Read error or body per endpoint]
    D --> E{Safe to retry?}
    E -->|Yes| F[Bounded backoff, track idempotency]
    E -->|No| G[Fix request, permissions, or business logic]
    C -->|2xx| H[Read API schema]
    H --> I{Bulk errors / shard failed / timed_out?}
    I -->|Yes| J[Handle partial failure or accept conditionally]
    I -->|No| K[Verify business outcome]
```

**A network error does not mean the server did not execute the write.** For example, Elasticsearch may have received and written the document while the client timed out before reading the response. Retrying with a new random ID can duplicate data. Therefore, use stable IDs, appropriate update/create rules, and deduplication mechanisms when designing ingestion pipelines.

Practical decision table:

| Scenario | Priority action | Should you auto-retry? |
|---|---|---|
| `400` bad Query DSL or mapping | Fix query/payload/mapping; may need reindexing | No, while input is unchanged |
| `401` invalid credentials | Check API key, token, or auth config | No, while the same credentials remain invalid |
| `403` missing permissions | Check roles/privileges and index aliases | No, unless permissions have been updated |
| `404` document does not exist | Return “not found” if business-valid | Not needed, unless sync lag is expected |
| `404` index does not exist | Check deployment config and aliases | Do not auto-create indices in code unless intended |
| `409` version conflict | Read current version, reconcile changes | Retry only per explicit concurrency policy |
| `429` or transient `503` | Reduce load, exponential backoff with jitter, monitor | Yes, bounded and idempotency-safe |
| `502`/`504`/client timeout on write | Check state by ID or idempotent replay | Conditionally; outcome may be indeterminate |
| Bulk HTTP `200`, `errors:true` | Classify each item, retry transient failures, store permanent failures | Only eligible items |
| Search HTTP `200`, `failed>0` or `timed_out:true` | Alert/reject incomplete results per SLA | Depends on completeness policy and retry budget |

## 9. Safe Error Reading Practice in Java

A Java/Spring Boot application can use the **Elasticsearch Java API Client** or **Spring Data Elasticsearch** to receive typed models/exceptions. Nevertheless, understanding the raw REST structure helps when debugging thrown client exceptions or unexpected results.

The snippet below illustrates using **Java 17 `HttpClient`** and **Jackson `ObjectMapper`** to read a **Search API** response. This illustrates the HTTP layer; in a full Spring Boot application, you can leverage the official Elasticsearch client and its exception mapping capabilities.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class SearchResponseExample {
    public static void main(String[] args) throws Exception {
        String endpoint = System.getenv("ELASTICSEARCH_SEARCH_URL");
        String apiKey = System.getenv("ELASTICSEARCH_API_KEY");

        if (endpoint == null || apiKey == null) {
            throw new IllegalStateException("Missing Elasticsearch configuration");
        }

        // Use HTTPS and securely managed API keys in production environments.
        String payload = """
            {
              "query": {
                "match": {
                  "name": "tai nghe"
                }
              },
              "size": 10
            }
            """;

        HttpRequest request = HttpRequest.newBuilder(URI.create(endpoint))
            .header("Authorization", "ApiKey " + apiKey)
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(payload))
            .build();

        HttpClient client = HttpClient.newHttpClient();
        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        int httpStatus = response.statusCode();
        String responseText = response.body();
        ObjectMapper mapper = new ObjectMapper();

        JsonNode json = responseText == null || responseText.isBlank()
            ? mapper.createObjectNode()
            : mapper.readTree(responseText);

        if (httpStatus >= 400) {
            JsonNode error = json.path("error");
            String type = error.path("type").asText("unknown");
            String reason = error.path("reason").asText("no reason provided");

            // In practice: separate retryable vs permanent error classification.
            throw new IllegalStateException(
                "Elasticsearch HTTP " + httpStatus
                    + ", type=" + type
                    + ", reason=" + reason
            );
        }

        if (httpStatus < 200 || httpStatus >= 300) {
            throw new IllegalStateException("Unexpected HTTP status: " + httpStatus);
        }

        boolean timedOut = json.path("timed_out").asBoolean(false);
        int failedShards = json.path("_shards").path("failed").asInt(0);

        if (timedOut || failedShards > 0) {
            throw new IllegalStateException("Search result may be incomplete");
        }

        JsonNode hits = json.path("hits").path("hits");
        for (JsonNode hit : hits) {
            System.out.println(
                hit.path("_id").asText()
                    + " -> "
                    + hit.path("_source").path("name").asText()
            );
        }
    }
}
```

For example, configure `ELASTICSEARCH_SEARCH_URL` to `https://your-es-host:9200/products/_search` (a placeholder value, not a live endpoint). Production applications must configure SSL/TLS and trust stores properly; never disable certificate validation as a “quick fix” for connectivity.

**Limitations of this example:**

- Handles only the **Search API**; does not inspect Bulk `errors`/`items` or Get API `found`.
- If a server/proxy returns HTML or an invalid response, `readTree` throws a parse exception; production apps must separately classify **parse/transport errors** before inspecting JSON.
- Putting `reason` directly into exception messages can expose query data in logs. Production applications must sanitize logged information, redact credentials and PII, and cap message lengths.
- You should add connect/request timeouts, retry/backoff with jitter, appropriate circuit breakers, and metrics; do not blindly retry every error.
- When using the official Java API Client, prefer reading **HTTP status and typed errors/exceptions** per the chosen library version; do not couple tightly to message strings for classification.

## 10. Logging, Monitoring, and Troubleshooting

When integrating Elasticsearch, a useful log record should include:

- **Request context:** HTTP method, endpoint category (`_search`, `_bulk`, `_doc`), log-safe index/alias name, request ID/correlation ID, end-to-end duration.
- **HTTP outcome:** status code, whether a transport error occurred, which layer timed out.
- **API outcome:** `error.type`, Bulk item error codes, `errors`, `timed_out`, failed shard count, and `created`/`updated`/`deleted`/`noop` results when present.
- **Operational metrics:** retry count, queue backlog, indexing latency, mapping error count, `429`/`5xx` response rate, user impact.

Never log raw API keys, Authorization headers, passwords, or full `_source` containing sensitive data. `error.reason` and stack traces may include field names, input values, or internal details: retain them only at appropriate access levels and retention periods.

Symptoms to distinguish during investigation:

1. **HTTP 200 but search misses new document:** Check `refresh` and sync latency from the source data store. GET by ID and Search can exhibit different visibility behavior.
2. **HTTP 200 but Bulk dropped some documents:** Check `errors:true`, each `items[].status`, error queues, and retry logic.
3. **HTTP 404:** Confirm the exact target index/alias and whether it is `found:false` or `index_not_found_exception`.
4. **Sudden spike in HTTP 429:** Inspect Bulk sending rate, concurrency, memory pressure, indexing/search thread pools, and cluster resources.
5. **Search returns unexpectedly few results:** Check `timed_out`, `_shards.failed`, analyzer/mapping, Query DSL, and total-hit settings. Do not assume missing results are always due to relevance scoring.
6. **HTTP 200 from health API but `status:red`:** Investigate shard allocation and availability; separate cluster health from HTTP request success.

When testing the REST API, do not let `filter_path` or automated response-trimming tools strip away `status`, `errors`, `items`, `_shards`, and `timed_out` needed to evaluate results.

## 11. Hands-On Exercises

### Exercise 1 — Classify Responses

Explain each scenario below and propose an action:

| Scenario | Observed data |
|---|---|
| A | `GET /products/_doc/P009` → HTTP `404`, `found:false` |
| B | `GET /products_missing/_search` → HTTP `404`, `error.type:index_not_found_exception` |
| C | `POST /products/_search` → HTTP `200`, `timed_out:false`, `_shards.failed:0`, `hits.total.value:0` |
| D | `POST /_bulk` → HTTP `200`, `errors:true`, one item `429` |
| E | `PUT /products/_doc/P001?op_type=create` → HTTP `409` |
| F | `GET /_cluster/health` → HTTP `200`, body `status:"yellow"` |

*Verification hint:* A/C can be valid business outcomes; B requires checking the index/alias; D is handled per item; E is a conflict; F reflects replica allocation, not an HTTP error.

### Exercise 2 — Read Search JSON

Given a response with `hits.total.value=10000`, `hits.total.relation="gte"`, `hits.hits.length=10`, and `took=12`. Answer:

1. Is it guaranteed that the system has exactly 10,000 matching documents?
2. Why does `hits.hits` contain only 10 items?
3. Does `took=12` mean the request from the browser took exactly 12 ms?
4. Which parameter requests Elasticsearch to count total hits accurately, and at what cost?

### Exercise 3 — Inspect Request Errors

Create an index `products` with `price` of type `long`. Send a test document with `price: "khong-phai-so"`. Identify the HTTP status, `error.type`, `reason`, and `caused_by` (if present). Fix the payload and retry with a fixed ID.

### Exercise 4 — Bulk with Partial Errors

Create three Bulk actions: one valid document, one document failing mapping, and another valid document. Confirm why the batch can return HTTP `200` while `errors:true`. Write a table listing `_id`, `status`, `error.type`, and the retry or data-fix decision for each item.

### Exercise 5 — Error Handling in Java/Spring Boot

Design an error classifier with three groups: **invalid request**, **business conflict / not found**, and **transient retryable error**. Describe specific handling for `429`, `503`, `409`, `404`, Bulk `errors:true`, and network timeouts. Explain how stable IDs reduce duplicate writes after retries.

### Exercise 6 — Evaluate Search Reliability

Given a search request returning HTTP `200`, `timed_out:true`, `_shards.failed=1`. Design two handling strategies: one for a product discovery UI that allows incomplete results with a warning, and one for a compliance report requiring complete data. Explain why the policy must be decided at the business layer.

## 12. Takeaways for Building an Elasticsearch Client

A safe REST handler must **read responses according to the endpoint**. For the Get API, inspect `found`; for Write APIs, inspect `result` and metadata; for the Search API, inspect `timed_out`, `_shards`, `hits`, and `aggregations`; for the Bulk API, inspect `errors` and each `items[]`; for API-level errors, inspect `status`, `error.type`, `root_cause`, and `caused_by` when present.

Use HTTP status for initial classification, but always combine endpoint-specific fields before confirming success. This is the foundation for properly integrating Java/Spring Data Elasticsearch, diagnosing Query DSL/mapping errors, operating stable shards, and designing controllable retry strategies in real systems.
