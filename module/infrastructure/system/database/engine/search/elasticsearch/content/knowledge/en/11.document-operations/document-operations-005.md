# Deleting Documents and Interpreting Responses When a Document Does Not Exist in Elasticsearch

## 1. Problem Statement and Objectives

In the **Document Operations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, we examine how to delete a document by ID and accurately interpret responses when the document has already been deleted or never existed. Although basic, this operation involves several easily confused scenarios: missing index, missing document, wrong routing, version conflict, unready replicas, or data not yet refreshed for search visibility.

The module covers document indexing and full-text search, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, query optimization, security, backups, and Java/Spring Data Elasticsearch integration. Document deletion should be understood within that broader picture: write operations are routed to the primary shard, replicated to replicas, and affect search visibility under near real-time semantics.

For example, a store has product document `p001` in index `catalog-products`. When the product is discontinued, the application sends:

```http
DELETE /catalog-products/_doc/p001
```

If the document exists, Elasticsearch returns result `deleted`. If the index exists but the ID is absent, the API returns HTTP `404` with `result: not_found`. Both cases share a similar base response structure while carrying distinct business meanings. **HTTP status must be read alongside the response body**, rather than seeing `404` and assuming the entire operation failed due to a system error.

After this lesson, you will be able to:

1. Delete a document with the Document API and interpret metadata fields in the response.
2. Distinguish between a missing document, a missing index, and a request targeting the wrong shard.
3. Explain differences among `DELETE`, `GET`, `HEAD`, `_delete_by_query`, and delete actions in the Bulk API.
4. Use `if_seq_no` and `if_primary_term` to avoid accidentally deleting a newer version.
5. Understand `refresh`, tombstones/soft deletes, routing, and shard states.
6. Handle `not_found`, `version_conflict_engine_exception`, permission errors, and shard errors in applications.

## 2. Delete API: Deleting a Document by ID

Elasticsearch provides the endpoint:

```http
DELETE /<index>/_doc/<id>
```

Example:

```http
DELETE /catalog-products/_doc/p001
```

Where:

- `catalog-products` is the index name or a valid write target.
- `_doc` is the Document API endpoint.
- `p001` is the document's `_id` value.

IDs are scoped to an index. Two different indices can have documents with the same `_id`. The Delete API routes the operation to the shard holding that ID, forwards it to that shard group's primary shard, and replicates the change to replicas if present.

### 2.1. Creating Lab Data

Examples in this lesson use a dedicated index `lab-delete-doc-005`, executed in **Kibana Dev Tools Console**. You need a running cluster and an account permitted to create indices, write, read, and delete documents. One primary shard and zero replicas keep the lab simple on a single-data-node cluster; this is not a recommended fault-tolerant production configuration.

```http
PUT /lab-delete-doc-005
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "active": { "type": "boolean" }
    }
  }
}
```

If this index already exists, inspect existing resources or pick a different lab name. Do not delete an index solely to rerun examples without verifying its data.

Add two documents:

```http
PUT /lab-delete-doc-005/_doc/p001?refresh=wait_for
{
  "product_id": "p001",
  "name": "Bluetooth Headphones",
  "category": "audio",
  "active": true
}

PUT /lab-delete-doc-005/_doc/p002?refresh=wait_for
{
  "product_id": "p002",
  "name": "Mini Bluetooth Speaker",
  "category": "audio",
  "active": true
}
```

`refresh=wait_for` here ensures search examples in the lab see the written documents. In high-throughput ingestion systems, avoid adding `refresh=true` or `refresh=wait_for` to every document unless required by business logic.

Verify:

```http
GET /lab-delete-doc-005/_doc/p001
GET /lab-delete-doc-005/_count
```

Document `p001` exists and `_count` currently returns 2.

## 3. Reading the Response on Successful Deletion

Send:

```http
DELETE /lab-delete-doc-005/_doc/p001
```

An illustrative successful response looks like:

```json
{
  "_index": "lab-delete-doc-005",
  "_id": "p001",
  "_version": 2,
  "result": "deleted",
  "_shards": {
    "total": 1,
    "successful": 1,
    "failed": 0
  },
  "_seq_no": 4,
  "_primary_term": 1
}
```

Version, sequence number, and primary term values in the example are illustrative; they depend on write history and actual shard state.

| Field | Meaning |
|---|---|
| `_index` | Index to which the operation was routed. |
| `_id` | ID of the document requested for deletion. |
| `result` | `deleted` means the document was found and marked deleted; `not_found` means no document was found at the routed target. |
| `_version` | Document version after the write/delete operation per internal versioning. |
| `_seq_no` | Sequence number assigned to the operation, used for ordering and optimistic concurrency control. |
| `_primary_term` | Primary term of the primary shard handling the operation. |
| `_shards.total` | Total shard copies involved per the response. |
| `_shards.successful` | Number of shard copies reporting success. |
| `_shards.failed` | Number of shard copies reporting failure. |
| `_shards.failures` | Details of shard errors if any. |
| `forced_refresh` | May appear when the operation triggers an unexpected refresh to meet API visibility conditions. |

HTTP status is typically `200` when the document is deleted. However, **do not check status alone**: read `result`, `_shards.failed`, and `failures` to understand the outcome and processing health.

Verify after deletion:

```http
GET /lab-delete-doc-005/_count
GET /lab-delete-doc-005/_doc/p001
```

The live business document count is expected to be 1; GET by ID will return a not-found state as shown next.

## 4. When the Document Does Not Exist: `result: not_found`

This is the core topic of the lesson. If the **index still exists yet the ID is absent on the queried shard**, the Delete API returns HTTP `404` with a body structured almost identically to a successful response:

```http
DELETE /lab-delete-doc-005/_doc/does-not-exist
```

Illustrative response:

```json
{
  "_index": "lab-delete-doc-005",
  "_id": "does-not-exist",
  "_version": 1,
  "result": "not_found",
  "_shards": {
    "total": 1,
    "successful": 1,
    "failed": 0
  },
  "status": 404,
  "_seq_no": 5,
  "_primary_term": 1
}
```

Numbers in the response are illustrative only. The API documentation specifies that if the index exists while the document does not, the response has the same structure as a success case except with HTTP status `404` and `result` set to `not_found`.

**Business meaning:** Elasticsearch processed the delete request on the selected shard, but found no document with that ID to delete. This is not evidence that the cluster is broken or the JSON request was malformed.

### 4.1. Deleting the Same ID a Second Time

First attempt:

```http
DELETE /lab-delete-doc-005/_doc/p002
```

If `p002` exists, the response has `result: deleted`, typically HTTP `200`.

Send again:

```http
DELETE /lab-delete-doc-005/_doc/p002
```

The second call typically returns `result: not_found`, HTTP `404`.

This behavior aligns with DELETE semantics: the final state "document no longer exists" is preserved. However, **the first response and subsequent responses differ**, so applications must not assume every repeated delete returns HTTP 200.

If a business API wants an "ensure document is gone" operation to be repeatable and return a uniform success outcome, the application layer can treat `not_found` as having already reached the desired state. Only do so when the API contract explicitly defines deleting an absent resource as a success; still log details if auditing is required.

## 5. Distinguishing Three HTTP 404 Scenarios

Not every `404` shares the same root cause. Read both the response body and the endpoint called.

| Request / Situation | Typical Result | Interpretation |
|---|---|---|
| `DELETE /lab-delete-doc-005/_doc/unknown-id`, index exists | HTTP `404`, `result: not_found` | Valid index; no document at the requested ID/routing. |
| `GET /lab-delete-doc-005/_doc/unknown-id`, index exists | HTTP `404`, `found: false` | Get API did not find the document. |
| `HEAD /lab-delete-doc-005/_doc/unknown-id` | HTTP `404`, no JSON body | Existence check; rely on status code alone. |
| `DELETE /missing-index/_doc/p001` | HTTP `404`, error type `index_not_found_exception` | Target index does not exist. |
| `GET /missing-index/_doc/p001` | HTTP `404`, index missing error | Cannot check document because target index does not exist. |

### 5.1. GET by ID: `found: false`

Call:

```http
GET /lab-delete-doc-005/_doc/p001
```

When the document no longer exists, the Get API returns HTTP `404` with a response containing `found: false`:

```json
{
  "_index": "lab-delete-doc-005",
  "_id": "p001",
  "found": false
}
```

This differs markedly from a missing index error, which has an `error.type` such as `index_not_found_exception`.

The Get API is **real-time** by default: it does not depend on the refresh interval to observe ID-based document changes. This differs from the Search API, which is near real-time.

### 5.2. HEAD: Checking Existence Without a Body

Call:

```http
HEAD /lab-delete-doc-005/_doc/p001
```

- HTTP `200`: document exists.
- HTTP `404`: document does not exist or the queried resource was not found at the target.

HEAD returns no JSON body like GET. It is a good fit when an application only needs to know whether a document exists. However, if you delete afterward, the state may change between the two requests; **HEAD followed by DELETE is not an atomic transaction**.

### 5.3. Missing Index

Try:

```http
DELETE /lab-delete-index-missing-005/_doc/p001
```

The response may contain:

```json
{
  "error": {
    "type": "index_not_found_exception",
    "reason": "no such index [lab-delete-index-missing-005]"
  },
  "status": 404
}
```

Do not confuse `index_not_found_exception` with `result: not_found`: the first means no target index exists to handle the request; the second means the index exists, yet the document does not.

## 6. DELETE, GET, HEAD, and Search Have Different Visibility Timing

Elasticsearch provides **near real-time search**. Once the Delete API processes an operation, Get by ID can reflect the change immediately because Get is real-time by default. Meanwhile, a `_search` query may not see the change until the next **refresh**.

Delete API options:

| `refresh` Parameter | Behavior |
|---|---|
| `false` (default) | Does not trigger an active refresh. Search sees the change on the next automatic refresh. |
| `true` | Refreshes affected shards immediately after the operation so search sees the change sooner. |
| `wait_for` | Waits for an appropriate refresh making the change visible to search. |

Example:

```http
DELETE /lab-delete-doc-005/_doc/p002?refresh=wait_for
```

After the request completes:

```http
GET /lab-delete-doc-005/_doc/p002

GET /lab-delete-doc-005/_search
{
  "query": {
    "term": {
      "product_id": "p002"
    }
  }
}
```

Both Get and search are expected to no longer return the document. With the default `refresh=false`, a search immediately after delete may still return the stale result briefly, even while Get by ID already returns `found: false`.

**Do not trigger manual refreshes after every operation in high-load pipelines** without an immediate visibility requirement. Overly frequent refreshes create many small segments and increase merge overhead. When read-after-write consistency is needed in an application, consider `refresh=wait_for` tailored to the business requirement.

## 7. Deleting Documents with Custom Routing

Elasticsearch hashes `_id` by default to choose a shard. However, if the application supplied **custom routing** when indexing the document, Get/Delete operations must pass the same routing value to reach the right shard.

Indexing example:

```http
PUT /lab-delete-routed-005
{
  "mappings": {
    "_routing": {
      "required": true
    },
    "properties": {
      "tenant_id": { "type": "keyword" },
      "message": { "type": "text" }
    }
  }
}

PUT /lab-delete-routed-005/_doc/order-001?routing=tenant-42
{
  "tenant_id": "tenant-42",
  "message": "Order created"
}
```

Reads and deletes must keep the routing:

```http
GET /lab-delete-routed-005/_doc/order-001?routing=tenant-42

DELETE /lab-delete-routed-005/_doc/order-001?routing=tenant-42
```

If you send:

```http
DELETE /lab-delete-routed-005/_doc/order-001?routing=tenant-99
```

Elasticsearch can route to a different shard and return `not_found`, even though the document truly exists on the shard routed by `tenant-42`. If the mapping sets `_routing.required: true` and a request omits routing, the API rejects it with `routing_missing_exception`.

Therefore, upon seeing an unexpected `not_found`, verify **index, ID, and routing**. Wrong routing does not prove the document was deleted.

## 8. Optimistic Concurrency: Avoiding Unintended Deletion of Newer Versions

Suppose staff member A reads a product document at an older version. Meanwhile, staff member B updates the price. If A sends DELETE without checking version tokens, A can wipe out the document B just updated.

Elasticsearch provides **optimistic concurrency control** via `if_seq_no` and `if_primary_term`. The Get API returns both metadata values. When deleting, pass back the pair you read:

```http
GET /lab-delete-doc-005/_doc/p001
```

Example response containing:

```json
{
  "_index": "lab-delete-doc-005",
  "_id": "p001",
  "_seq_no": 12,
  "_primary_term": 3,
  "found": true
}
```

Delete only if the document still carries that exact metadata:

```http
DELETE /lab-delete-doc-005/_doc/p001?if_seq_no=12&if_primary_term=3
```

If no new write occurred between the two requests, the command succeeds. If the document was updated/deleted or the primary term changed, Elasticsearch returns HTTP `409` with a version conflict error, typically `version_conflict_engine_exception`.

| Status | Meaning | How the Application Should Respond |
|---|---|---|
| `200`, `result: deleted` | Deleted the exact version read earlier. | Confirm the operation. |
| `404`, `result: not_found` | No document at the current target/routing. | Handle per business contract; do not blindly assume a system error. |
| `409`, version conflict | Document changed after the read. | Re-read, re-evaluate the decision, and ask the user for confirmation if needed. |

### 8.1. How Do Version and Sequence Number Differ?

`_version` is the document version number used for versioning; `_seq_no` and `_primary_term` are the recommended metadata pair for operation-level concurrency control. In modern applications, prefer `if_seq_no` + `if_primary_term` to bind a delete to the exact state that was read.

Never take a `_seq_no` from a different document or mix it with an arbitrary `_primary_term`. Both values must come from **the same Get/Index/Update response** for the exact target document and index.

## 9. Conditional Deletion with Delete By Query

When deleting multiple documents matching a condition, use:

```http
POST /<index>/_delete_by_query
{
  "query": {
    "term": {
      "active": false
    }
  }
}
```

Differences from the ID-based Delete API:

- The Delete API identifies **a single document** by `_id`.
- Delete By Query finds a set of documents via Query DSL and deletes them in batches.
- Delete By Query takes a **snapshot** of the data at start time and uses internal versioning. If a document is modified between snapshot acquisition and deletion, a version conflict can occur.
- Batches already deleted successfully are **not rolled back** if a later batch fails.

### 9.1. Inspect the Dataset Before Deleting

For the lab, add a discontinued product:

```http
PUT /lab-delete-doc-005/_doc/p003?refresh=wait_for
{
  "product_id": "p003",
  "name": "Legacy Speaker",
  "category": "audio",
  "active": false
}
```

Before running delete by query, preview the matching documents with the same query:

```http
GET /lab-delete-doc-005/_search
{
  "query": {
    "term": {
      "active": false
    }
  }
}

GET /lab-delete-doc-005/_count
{
  "query": {
    "term": {
      "active": false
    }
  }
}
```

Only after confirming the exact target set should you execute:

```http
POST /lab-delete-doc-005/_delete_by_query?refresh=true
{
  "query": {
    "term": {
      "active": false
    }
  }
}
```

With the lab data, the response may contain:

```json
{
  "took": 35,
  "timed_out": false,
  "total": 1,
  "deleted": 1,
  "batches": 1,
  "version_conflicts": 0,
  "noops": 0,
  "retries": {
    "bulk": 0,
    "search": 0
  },
  "failures": []
}
```

These numbers are illustrative. Read carefully:

| Field | Meaning |
|---|---|
| `total` | Number of documents processed per the snapshot/query. |
| `deleted` | Number of documents deleted successfully. |
| `batches` | Number of search/delete batches processed. |
| `version_conflicts` | Count of version conflicts. |
| `failures` | Unrecoverable errors collected during execution. |
| `timed_out` | Whether any sub-request timed out. |
| `retries` | Retry counts for rejected bulk/search requests. |
| `took` | Total operation duration in milliseconds. |

### 9.2. Zero Query Matches Differs from Missing Document ID

If the query matches no documents, Delete By Query can return HTTP `200`, `total: 0`, `deleted: 0`, `failures: []`. This is a valid delete query over an empty result set, not the `404 result: not_found` response of the ID-based Delete API.

| Situation | Delete by ID | Delete By Query |
|---|---|---|
| ID absent / index exists | HTTP `404`, `result: not_found`. | No single ID concept; empty query usually returns `200`, `deleted: 0`. |
| Index does not exist | HTTP `404`, `index_not_found_exception`. | Index/target error depending on parameters and wildcards. |
| Multiple matching documents | Must send individual IDs or Bulk. | Deletes all matching documents in batches. |
| Concurrent document modification | Can guard with `if_seq_no`/`if_primary_term`. | Can raise version conflicts based on snapshot and internal versioning. |

### 9.3. Handling Version Conflicts and Long-Running Tasks

By default, Delete By Query aborts on a version conflict. You can opt to:

```http
POST /lab-delete-doc-005/_delete_by_query?conflicts=proceed&refresh=true
{
  "query": {
    "term": {
      "active": false
    }
  }
}
```

`conflicts=proceed` continues and counts conflicts; that **does not mean all documents were deleted**. Inspect `version_conflicts`, `deleted`, and `failures`, and re-verify the target set.

For large operations, you can throttle speed with `requests_per_second`, parallelize with `slices`, or run asynchronously:

```http
POST /lab-delete-doc-005/_delete_by_query?wait_for_completion=false&requests_per_second=200
{
  "query": {
    "term": {
      "active": false
    }
  }
}
```

With `wait_for_completion=false`, the response returns a task ID. Track it via the Tasks API:

```http
GET /_tasks/<task_id>
```

A Delete By Query task can be cancelled via the Tasks Cancel API. When using `slices`, subtasks can appear separately; inspect both overall and per-subtask status when needed. Never pick arbitrary rates or slice counts on a busy cluster.

**Warning:** Never run `match_all` on a production index without a retention plan and verified scope. `_delete_by_query` is not an all-or-nothing transactional operation; batches already deleted remain deleted if the request stops partway through.

## 10. Deleting in the Bulk API

When you have a list of IDs to delete, the Bulk API groups multiple operations into a single request:

```http
POST /_bulk
{ "delete": { "_index": "lab-delete-doc-005", "_id": "p001" } }
{ "delete": { "_index": "lab-delete-doc-005", "_id": "unknown-id" } }
```

Bulk uses **NDJSON**: each action is one JSON line; a `delete` action **has no trailing source line**. The body must end with a newline. When calling via curl, use `Content-Type: application/x-ndjson` or `application/json`.

Bulk responses typically have HTTP `200` at the request level while including an `errors` flag and individual status per item:

```json
{
  "took": 12,
  "errors": false,
  "items": [
    {
      "delete": {
        "_index": "lab-delete-doc-005",
        "_id": "p001",
        "result": "deleted",
        "status": 200
      }
    },
    {
      "delete": {
        "_index": "lab-delete-doc-005",
        "_id": "unknown-id",
        "_version": 1,
        "result": "not_found",
        "status": 404
      }
    }
  ]
}
```

This is an abbreviated example following the Bulk API response format: **a delete item with `result: not_found` and status `404` can still accompany `errors: false`**. The `errors` boolean should not be inferred by merely checking whether any item has status >= 300.

- The outer HTTP `200` only indicates the Bulk request was processed at the request level; you must still inspect every item.
- `result: not_found` is the specific outcome of a delete operation when the ID is absent in the target index/routing. Official Bulk API responses illustrate this case with `errors: false`.
- When an operation genuinely fails—such as `update` on a non-existent ID hitting `document_missing_exception`—`errors` becomes `true` and the item includes an `error` field.
- Inspect every element in `items`, especially `status`, `result`, and `error`; never rely on `errors` alone to judge whether an ID was deleted.
- A delete item returning not-found should still be distinguished from a successful deletion, even though it does not necessarily flip `errors` to `true`.

Bulk is suited for deleting many known IDs. If you only have Query DSL criteria, consider Delete By Query; the two APIs have different semantics.

## 11. Deleting Documents in a Data Stream

Data streams are designed for append-only time-series data backed by managed indices. **Do not send an ID-based Delete API request directly to a data stream name.** To delete a specific document, target the backing index holding that document; or, if appropriate for the business case, use Delete By Query against the data stream.

This differs from a regular index:

| Target | Delete by ID | Delete By Query |
|---|---|---|
| Regular index | Supported directly. | Supported. |
| Alias pointing to valid index | Supported per write index/routing rules. | Supported per targets and corresponding permissions. |
| Data stream | Not supported directly via ID-based Delete API. | Can target the data stream. |
| Backing index of a data stream | Usable once the exact backing index and ID/routing are identified. | Can target a backing index if appropriate. |

For log/event data, retention policies or index lifecycle management should typically drop expired backing indices instead of deleting individual documents. Delete a single document inside a backing index only when business rules require it and the exact index containing the record is confirmed.

## 12. Deleting a Document Does Not Immediately Free Files

When the Delete API succeeds, Elasticsearch renders the document **logically invalid**. At the Lucene layer, segments are immutable; the old document is marked deleted/soft-deleted and physical bytes can remain until an appropriate merge cleans them up.

```text
Before delete:
  Segment: [p001 live] [p002 live] [p003 live]

After DELETE p002:
  Segment: [p001 live] [p002 deleted] [p003 live]

After an appropriate merge:
  New segment: [p001 live] [p003 live]
  Old segment files are freed once no longer referenced
```

Consequently:

- The Delete API returning `result: deleted` does not mean disk usage drops immediately.
- `_count` and search reflect live documents according to refresh timing.
- Lucene's `docs.deleted` need not equal the number of Delete API calls; it also reflects updates, segment timing, and internal documents.
- Merges run in the background and consume temporary disk space. Do not force merge an actively written index just because many documents were deleted.

This is the distinction between **logical deletion** and **physical space reclamation**. When reclaiming disk space, look at retention, index lifecycle, segment merges, and disk watermarks rather than expecting a single DELETE API call to free disk immediately.

## 13. Security, Permissions, and Common Errors

When Elasticsearch Security is enabled, the ID-based Delete API requires the `delete` index privilege (or higher appropriate privilege). Delete By Query requires read privileges to match documents plus corresponding delete/write privileges. Bulk deletes likewise require delete/write privileges on the target.

| HTTP Status / Error | Common Meaning | Handling |
|---|---|---|
| `200`, `result: deleted` | Document was deleted. | Confirm per business contract. |
| `404`, `result: not_found` | Index exists, yet ID was not found at target routing. | Check ID, index, and routing; handle idempotency if appropriate. |
| `404`, `index_not_found_exception` | Target index does not exist. | Check index name, alias, and environment. |
| `404`, `found: false` from GET | Get API did not find the document. | Normal existence query result, not a cluster error. |
| `409`, `version_conflict_engine_exception` | Document changed relative to expected sequence number/primary term or version. | Re-read and make a new decision; do not retry blindly. |
| `400`, `routing_missing_exception` | Mapping requires routing, yet request omitted it. | Send the exact routing used when indexing the document. |
| `403`, `security_exception` | Credentials authenticated, but lack permission. | Grant appropriate least privilege or use the right API key. |
| `401` | Missing or invalid authentication credentials. | Verify credentials/tokens. |
| `400`, request parsing error | Invalid endpoint, parameters, or body. | Inspect `error.type`, `error.reason`, and check the URL. |
| `429` or overload error | Node/shard temporarily rejecting or resource-constrained. | Check load, retry with backoff, and throttle concurrency. |
| `503` or shard/primary unavailable | Required shard not ready or cluster experiencing issues. | Check shard allocation and cluster health. |

### 13.1. Checklist for Unexpected `not_found`

1. Is the index name targeting the right cluster and environment?
2. Does the ID have the right encoding/value, untouched by the application layer?
3. Was the document already deleted earlier or written under a different ID?
4. If indexed with custom routing, is the delete using the exact same routing?
5. Is the target a regular index, an alias, or a data stream?
6. Are you calling Delete API, Get API, Bulk, or Delete By Query? Each has a different response shape.
7. If the operation relies on a prior read, are sequence number and primary term still current?

Do not automatically treat `not_found` as a server error. Conversely, do not ignore every HTTP `404`: distinguish `result: not_found` from `index_not_found_exception` and routing errors.

## 14. Java and Spring Data Elasticsearch Integration Examples

### 14.1. Elasticsearch Java API Client

With the Java API Client, an ID-based delete can be expressed as:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.DeleteResponse;

public DeleteResponse deleteProduct(
        ElasticsearchClient client,
        String productId) throws Exception {

    return client.delete(d -> d
        .index("lab-delete-doc-005")
        .id(productId)
    );
}
```

The snippet illustrates the API client; how the client handles HTTP `404` can depend on client version and transport/error handling configuration. When you need to accurately distinguish `deleted` from `not_found`, inspect the returned response/result or exception rather than assuming every response is a simple success object.

To use optimistic concurrency:

```java
DeleteResponse response = client.delete(d -> d
    .index("lab-delete-doc-005")
    .id("p001")
    .ifSeqNo(12L)
    .ifPrimaryTerm(3L)
);
```

The `ifSeqNo`/`ifPrimaryTerm` pair must come from the Get/Index/Update response of that exact document. If the version has changed, handle the conflict per business logic.

### 14.2. Spring Data Elasticsearch

With a repository:

```java
public interface ProductRepository
        extends ElasticsearchRepository<ProductDocument, String> {
}
```

The application can call:

```java
productRepository.deleteById("p001");
boolean exists = productRepository.existsById("p001");
```

Repository methods are convenient, but `deleteById` does not always expose the Delete API's exact HTTP status and `result` in the service contract. If business logic must distinguish **deleted** from **not found**, use the API client/operations appropriate for your version to inspect the concrete response and handle exceptions.

Example rule at the service layer:

```text
DELETE productId
  ├── result=deleted   -> return DELETED status
  ├── result=not_found -> return NOT_FOUND or ALREADY_ABSENT per contract
  ├── version conflict -> require re-read / concurrency handling
  └── permission/shard/network error -> return appropriate technical error
```

Do not swallow every exception into "not found": 403, 409, 429, or 503 errors must retain their true meaning so the application can retry, request confirmation, or alert operations.

## 15. Practice Exercises

Run on the `lab-delete-doc-005` lab index:

**Exercise 1 — Successful Delete.** Send `DELETE /lab-delete-doc-005/_doc/p001`. Note the HTTP status and `result`. Then verify with GET.

*Expected answer:* if the document existed, HTTP `200`, `result: deleted`; subsequent Get API returns `found: false`.

**Exercise 2 — Delete Non-Existent ID.** Send `DELETE /lab-delete-doc-005/_doc/unknown-id`. Explain why this is HTTP 404 yet not necessarily a cluster error.

*Answer:* the index exists, yet there is no document at the target ID/routing; the response has `result: not_found`.

**Exercise 3 — Distinguish Missing Index.** Send a Delete API request to `missing-index-005`. Compare `error.type` with `result: not_found`.

*Answer:* a missing index returns `index_not_found_exception`; a missing document in an existing index returns `result: not_found`.

**Exercise 4 — GET and HEAD.** Check a deleted ID using GET and HEAD. Compare `found: false` with a bodyless 404 status.

*Answer:* GET returns JSON metadata and `found: false`; HEAD returns only the status code.

**Exercise 5 — Refresh.** Write/delete a document without passing refresh, then immediately call Get and Search. Observe the difference and repeat with `refresh=wait_for`.

*Answer:* Get by ID is real-time; Search is near real-time and may wait for automatic refresh if no refresh is requested.

**Exercise 6 — Routing.** Create a document with `routing=tenant-42`; try deleting with a different routing. Why can the response be `not_found` even though the ID is right?

*Answer:* different routing selects a different shard; the operation finds no document on the selected shard.

**Exercise 7 — Concurrent Delete.** Read `_seq_no`/`_primary_term`, update the document, then send DELETE using the stale pair. Analyze the HTTP 409.

*Answer:* the delete is rejected because the document changed; re-read and make a fresh decision.

**Exercise 8 — Bulk.** Send two delete actions, one real ID and one non-existent ID. Why can the HTTP request return 200 even when `errors: true`?

*Answer:* the outer status applies to the Bulk request; each item carries its own status. A non-existent item has `status: 404`, `result: not_found`.

**Exercise 9 — Delete By Query.** Count documents with `active=false`, inspect a sample, then delete with the same query. Compare `total`, `deleted`, and `version_conflicts`.

*Answer:* Delete By Query returns counts processed per snapshot and batches; if no documents match, normally `total=0`, `deleted=0`, with no errors.

## 16. References

- [Elastic — Delete a document API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete): `deleted`/`not_found` responses, HTTP status, routing, version, and concurrency.
- [Elastic — Get a document API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-get): real-time Get, `found` response, and routing.
- [Elastic — Check a document API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-exists): HEAD existence check and 200/404 status.
- [Elastic — Delete documents by query](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete-by-query): snapshots, batches, conflicts, throttling, slicing, and tasks.
- [Elastic — Bulk API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk): NDJSON, delete actions, and checking per-item errors.
- [Elastic — Segment API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cat-segments): `docs.deleted` and merge cleanup of deleted documents.
- [Elastic — Force merge API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-forcemerge): merging segments and reclaiming space after deletes.

**Remember:** when deleting a document, read both the **HTTP status** and the **body**. `result: deleted` confirms deletion; `result: not_found` with HTTP 404 indicates the index exists but the requested ID/routing found no document; `index_not_found_exception` means the target index does not exist; and `409` typically indicates a concurrency conflict. Understanding these cases helps applications handle idempotency, data synchronization, and operational errors accurately.
