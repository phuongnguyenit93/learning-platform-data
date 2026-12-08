# Bulk API with index, create, update, and delete operations

## 1. Why Do We Need the Bulk API?

In the **Bulk Operations** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, we learn how to write and modify multiple documents efficiently. Elasticsearch powers indexing, full-text search, document data analysis, Query DSL, relevance scoring, aggregations, and vector search. All of those capabilities depend on data being ingested accurately and completely.

Imagine an online store that has just imported 50,000 products from an ERP system. If it sends each document in a separate HTTP request, the application pays the cost of connection setup, serialization, authentication, and request coordination repeatedly. The Bulk API allows you to send **multiple write operations in a single HTTP request**, reducing overhead and increasing throughput when batched appropriately.

The Bulk API supports four primary operations:

- **`index`:** creates a new document or replaces the entire document if the ID already exists.
- **`create`:** creates a document only when the ID does not already exist; if it already exists, reports a conflict.
- **`update`:** partially updates a document or runs an update script.
- **`delete`:** deletes a document by ID.

The Bulk API does not turn a batch into a transaction. Each operation has its own result; a failed item does not automatically roll back items that have already succeeded. Therefore, the application must read the response and handle each item individually.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the NDJSON structure of the Bulk API and how action metadata is paired with data lines.
2. Accurately distinguish the behavior of `index`, `create`, `update`, and `delete`.
3. Send a batch of documents using the REST API/cURL and inspect the response.
4. Partially update a document using `doc`, `doc_as_upsert`, or `script`.
5. Read per-item errors, handle partial failures, and design safe retries.
6. Understand routing, optimistic concurrency, refresh, and the impact of batch size.
7. Integrate the Bulk API into an ingest pipeline or a Java/Spring Data Elasticsearch application.

## 2. How Does the Bulk API Work?

Basic endpoint:

```http
POST /_bulk
```

If all operations write to the same index, you can specify the index in the URL:

```http
POST /products/_bulk
```

A Bulk request uses **NDJSON (Newline Delimited JSON)**. Each line is a separate JSON object; the content must not be wrapped in a JSON array.

Actions are represented according to these rules:

| Action | Metadata line | Next line |
| --- | --- | --- |
| `index` | `{"index": {...}}` | Document source JSON |
| `create` | `{"create": {...}}` | Document source JSON |
| `update` | `{"update": {...}}` | Update body JSON |
| `delete` | `{"delete": {...}}` | No data line |

Example of a batch containing four operations:

```ndjson
{"index":{"_index":"products","_id":"p-101"}}
{"name":"Tai nghe Bluetooth","price":1490000,"category":"audio"}
{"create":{"_index":"products","_id":"p-102"}}
{"name":"Bàn phím cơ","price":890000,"category":"accessories"}
{"update":{"_index":"products","_id":"p-101"}}
{"doc":{"price":1390000}}
{"delete":{"_index":"products","_id":"p-099"}}
```

The request above has **seven content lines** and four actions. The `delete` action uses only a single metadata line, so you cannot assume every action has exactly two lines.

### 2.1. Important Formatting Rules

- Every JSON object must fit entirely on a single physical line; do not pretty-print an object across multiple lines.
- Do not wrap the payload in `[ ]` and do not add commas between objects.
- The metadata line must immediately precede the source/update body line for actions that require one.
- The `delete` action has no source line.
- The last line of the payload must end with a newline (`\n` or a compatible line ending such as `\r\n`).
- Use UTF-8 without BOM and set `Content-Type: application/x-ndjson`.
- When passing a file via cURL, use `--data-binary` to preserve exact bytes and line endings.

NDJSON is the format of the **request body**; the Bulk response is a regular JSON object containing an `items` array.

### 2.2. Specify the Index in the URL or in Metadata?

If the URL is `POST /products/_bulk`, the default index is `products`. In that case, `_index` can be omitted from the action metadata:

```ndjson
{"index":{"_id":"p-201"}}
{"name":"Loa Bluetooth","price":790000}
{"delete":{"_id":"p-099"}}
```

If a request needs to write to multiple indices, use `POST /_bulk` and declare `_index` in each action's metadata:

```ndjson
{"index":{"_index":"products","_id":"p-301"}}
{"name":"Chuột không dây","price":350000}
{"index":{"_index":"inventory","_id":"stock-p-301"}}
{"sku":"p-301","warehouse":"HCM","quantity":25}
```

Make sure the target index is clearly identified. If the index does not exist yet, whether it is auto-created depends on cluster configuration, permissions, and auto-create policies; for business data, prepare the mapping/index template before ingesting.

## 3. Preparing the Practice Index

Create the `products-bulk-lab` index with an explicit mapping to avoid field types being inferred from the first document:

```http
PUT /products-bulk-lab
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "category": {
        "type": "keyword"
      },
      "price": {
        "type": "long"
      },
      "stock": {
        "type": "integer"
      },
      "available": {
        "type": "boolean"
      },
      "updated_at": {
        "type": "date"
      }
    }
  }
}
```

Field meanings:

- `sku` and `category` are `keyword` for exact filtering, sorting, or aggregations.
- `name` is `text` for full-text search; `name.keyword` is used when exact whole-string matching or sorting is needed.
- `price` is `long`, and `stock` is `integer` for numeric queries.
- `available` is `boolean`.
- `updated_at` is `date`.
- `dynamic: "strict"` helps the lab detect payloads containing fields outside the mapping.

Add an initial document if you want to observe the difference between creating and updating:

```http
PUT /products-bulk-lab/_doc/p-100?refresh=wait_for
{
  "sku": "HP-0100",
  "name": "Tai nghe có dây",
  "category": "audio",
  "price": 490000,
  "stock": 20,
  "available": true,
  "updated_at": "2026-11-01T09:00:00Z"
}
```

If the index already exists, check its mapping before running the index creation command. Do not delete an index containing existing data just to repeat the lab.

## 4. The `index` Action: Create or Replace the Entire Document

Metadata syntax:

```ndjson
{"index":{"_index":"products-bulk-lab","_id":"p-101"}}
```

Followed by a source line containing the **entire document**:

```ndjson
{"sku":"HP-0101","name":"Tai nghe Bluetooth chống ồn","category":"audio","price":1490000,"stock":12,"available":true,"updated_at":"2026-11-10T10:00:00Z"}
```

Semantics:

- If `p-101` does not exist yet, Elasticsearch creates the document.
- If `p-101` already exists, the old `_source` content is replaced by the newly sent document.
- Old fields not present in the new source will no longer exist in the document after the index operation.
- If you need to update a few fields while keeping the others, use the `update` action.

Bulk example with two `index` actions:

```ndjson
{"index":{"_index":"products-bulk-lab","_id":"p-101"}}
{"sku":"HP-0101","name":"Tai nghe Bluetooth chống ồn","category":"audio","price":1490000,"stock":12,"available":true,"updated_at":"2026-11-10T10:00:00Z"}
{"index":{"_index":"products-bulk-lab","_id":"p-102"}}
{"sku":"KB-0102","name":"Bàn phím cơ","category":"accessories","price":890000,"stock":5,"available":true,"updated_at":"2026-11-10T10:05:00Z"}
```

The `index` action is typically suitable when the application holds the **complete document state** and wants to overwrite by a deterministic ID.

### 4.1. Deterministic IDs Make Retries More Predictable

If you resend an `index` action with the same `_id` and the same source, the document will return to the same desired data state (even though internal version metadata may change). This is usually an easier design to retry than generating a new random ID on every attempt.

However, if each retry generates a different ID, a single logical document may be created as multiple business duplicates. Design stable IDs derived from source keys or business IDs.

## 5. The `create` Action: Create Only When the ID Does Not Exist

Syntax:

```ndjson
{"create":{"_index":"products-bulk-lab","_id":"p-103"}}
{"sku":"MS-0103","name":"Chuột không dây","category":"accessories","price":350000,"stock":30,"available":true,"updated_at":"2026-11-11T08:00:00Z"}
```

`create` means **create-only**:

- If the ID does not exist yet, the document is created.
- If the ID already exists, the action fails with a version conflict, typically item HTTP status `409` and error `version_conflict_engine_exception`.
- The source does not overwrite the existing document.

This is useful when the system requires detecting duplicate submission of an event or duplicate creation with the same ID. For example, an event ID should only be ingested once according to the application contract.

### 5.1. When to Use `index` vs. When to Use `create`?

| Requirement | Action to choose | Reason |
| --- | --- | --- |
| Synchronize current product state by ID | `index` | Can replace the entire state |
| Create a new document and fail if the ID already exists | `create` | Does not overwrite existing data |
| Re-import the same snapshot with stable IDs | Usually `index` | Can be resent to converge to the same source |
| Accept an event only once by event ID | `create` can be used | Duplicate IDs produce a conflict for the application to handle |
| Modify a few fields while keeping the rest | `update` | Partial update |

Neither action automatically creates a **unique constraint on an arbitrary field**. `create` only checks for conflicts on the document ID in the target index; it does not prevent two documents with different IDs from having the same `sku`.

## 6. The `update` Action: Partially Update a Document

The `update` action consists of a metadata line and an update body line. The body may contain `doc`, `script`, `upsert`, or other supported update options.

Example updating only price and stock:

```ndjson
{"update":{"_index":"products-bulk-lab","_id":"p-101"}}
{"doc":{"price":1390000,"stock":15,"updated_at":"2026-11-12T10:00:00Z"}}
```

Other fields such as `sku`, `name`, `category`, and `available` are preserved. For nested objects, partial updates follow object-structure merge semantics; arrays sent in `doc` typically replace the existing array value rather than appending elements automatically. Verify behavior against your actual document structure.

### 6.1. `doc_as_upsert`: Update or Insert

If the document might not exist yet, use `doc_as_upsert`:

```ndjson
{"update":{"_index":"products-bulk-lab","_id":"p-104"}}
{"doc":{"sku":"HP-0104","name":"Tai nghe gaming","category":"audio","price":1290000,"stock":8,"available":true},"doc_as_upsert":true}
```

If `p-104` exists, the `doc` portion is updated; if it does not exist, the contents of `doc` are used to create a new document. This is convenient for upsert-style state synchronization.

### 6.2. Separate `doc` and `upsert`

When creation data differs from update data, use `upsert`:

```ndjson
{"update":{"_index":"products-bulk-lab","_id":"p-105"}}
{"doc":{"stock":18,"updated_at":"2026-11-12T11:00:00Z"},"upsert":{"sku":"HP-0105","name":"Tai nghe văn phòng","category":"audio","price":990000,"stock":18,"available":true}}
```

- If the document exists, only `stock` and `updated_at` are updated.
- If the document does not exist, a document is created using the `upsert` object.

Do not use upsert as a way to mask invalid input data; mapping and validation still apply.

### 6.3. Script Update: Modify Based on Current Values

Example increasing stock by the received quantity:

```ndjson
{"update":{"_index":"products-bulk-lab","_id":"p-101","retry_on_conflict":3}}
{"script":{"source":"ctx._source.stock += params.delta","lang":"painless","params":{"delta":5}}}
```

The script runs against the current document and increases `stock` by 5. `retry_on_conflict` allows retrying the update when a version conflict occurs, up to a bounded number of retries.

**Warning:** increment scripts are not idempotent. If the application does not know whether the previous request was executed and resends the entire action, stock could be incremented twice. For increment/decrement events, you should use an event ID, deduplication mechanism, or record applied markers at the business layer.

### 6.4. `update` Can Be More Expensive Than `index`

The Update API does not patch a few bytes directly inside a Lucene segment. Elasticsearch performs a cycle of reading the document state, applying the change, and indexing a new version. For large documents or very frequent updates, the cost can be high.

If the application already has the **entire new state**, the `index` action can be simpler and more efficient. If only small changes occur and other fields must be preserved, `update` is convenient, but you should benchmark it.

## 7. The `delete` Action: Delete a Document by ID

Syntax:

```ndjson
{"delete":{"_index":"products-bulk-lab","_id":"p-103"}}
```

The `delete` action has only a single metadata line. Do not add a source line after it.

Example combining multiple action types:

```ndjson
{"index":{"_index":"products-bulk-lab","_id":"p-106"}}
{"sku":"KB-0106","name":"Bàn phím không dây","category":"accessories","price":790000,"stock":9,"available":true}
{"update":{"_index":"products-bulk-lab","_id":"p-101"}}
{"doc":{"available":false,"stock":0}}
{"delete":{"_index":"products-bulk-lab","_id":"p-102"}}
```

Results of a delete:

- If the document exists, the item typically returns `status: 200` and `result: "deleted"`.
- If the ID does not exist, the item may return `status: 404` and `result: "not_found"`.
- Repeated deletes behave differently from creating a new state: subsequent attempts may return not found. The application must decide whether not-found is an acceptable outcome or a business error.

Elasticsearch uses Lucene's deletion mechanism and cleans up physical data according to the segment/merge lifecycle; do not expect the document's bytes to disappear immediately from all files on disk.

### 7.1. Parent-Child Deletes Do Not Cascade Automatically

If an index uses a parent-child join field, deleting the parent does not automatically delete all children. The application must find and process child documents using routing, then reconcile relationships. Bulk groups multiple operations together, but it does not create a cascading transaction across the group.

## 8. Sending a Bulk Request Using an NDJSON File

Create the file `products-batch.ndjson`:

```ndjson
{"index":{"_index":"products-bulk-lab","_id":"p-201"}}
{"sku":"HP-0201","name":"Tai nghe Bluetooth","category":"audio","price":1490000,"stock":12,"available":true}
{"create":{"_index":"products-bulk-lab","_id":"p-202"}}
{"sku":"KB-0202","name":"Bàn phím cơ","category":"accessories","price":890000,"stock":5,"available":true}
{"update":{"_index":"products-bulk-lab","_id":"p-101"}}
{"doc":{"stock":25,"updated_at":"2026-11-15T09:00:00Z"}}
{"delete":{"_index":"products-bulk-lab","_id":"p-106"}}
```

The file has seven lines and four actions. Make sure the file ends with a newline.

Send from Linux/macOS:

```bash
curl -sS \
  -H 'Content-Type: application/x-ndjson' \
  --data-binary '@products-batch.ndjson' \
  'http://localhost:9200/_bulk'
```

Send from Windows PowerShell:

```powershell
curl.exe -sS -H "Content-Type: application/x-ndjson" --data-binary "@products-batch.ndjson" "http://localhost:9200/_bulk"
```

If the cluster has security enabled, use HTTPS and the provisioned authentication mechanism. Do not disable security just to run examples, and do not write API keys or passwords into NDJSON files or shell history.

### 8.1. Sending Directly to a Single Index

If every action belongs to `products-bulk-lab`, you can use:

```bash
curl -sS \
  -H 'Content-Type: application/x-ndjson' \
  --data-binary '@products-batch.ndjson' \
  'http://localhost:9200/products-bulk-lab/_bulk'
```

When the URL already specifies a default index, `_index` can be omitted from individual action metadata. If the file contains actions targeting multiple indices, use `/_bulk` and declare each target explicitly.

### 8.2. Why Use `--data-binary`?

`--data-binary @file` sends file contents in binary form, preserving exact bytes such as the newlines required for NDJSON. If the sending method strips the trailing newline or alters the payload, the server may report a parse error or Bulk formatting error.

Do not use a JSON array, do not put the whole file into a single JSON string with escaped newlines, and do not use a form upload instead of an NDJSON request body.

## 9. Reading the Bulk Response: Checking Every Item

A successful response may look like this:

```json
{
  "took": 24,
  "errors": false,
  "items": [
    {
      "index": {
        "_index": "products-bulk-lab",
        "_id": "p-201",
        "status": 201,
        "result": "created"
      }
    },
    {
      "create": {
        "_index": "products-bulk-lab",
        "_id": "p-202",
        "status": 201,
        "result": "created"
      }
    },
    {
      "update": {
        "_index": "products-bulk-lab",
        "_id": "p-101",
        "status": 200,
        "result": "updated"
      }
    },
    {
      "delete": {
        "_index": "products-bulk-lab",
        "_id": "p-106",
        "status": 200,
        "result": "deleted"
      }
    }
  ]
}
```

Meanings:

- `took` is the time Elasticsearch spent processing the request, in milliseconds; it is not the client's full end-to-end latency.
- `errors` indicates whether any item failed.
- `items` contains one result per action, **in the exact order of the actions in the request**.
- Each item has a key matching `index`, `create`, `update`, or `delete`.
- `status` and `result` show the individual outcome; on error, the item typically includes an `error` object.

**Do not look only at the outer HTTP status of the request.** Bulk can commonly return HTTP 200 even when some actions inside `items` failed. Always check `errors` and iterate through every item if you need to know which documents were not written.

### 9.1. Partial Failure Example

Suppose a batch has two successful operations and one `create` operation with a duplicate ID:

```json
{
  "took": 19,
  "errors": true,
  "items": [
    {
      "index": {
        "_id": "p-301",
        "status": 201,
        "result": "created"
      }
    },
    {
      "create": {
        "_id": "p-302",
        "status": 409,
        "error": {
          "type": "version_conflict_engine_exception",
          "reason": "document already exists"
        }
      }
    },
    {
      "delete": {
        "_id": "p-099",
        "status": 404,
        "result": "not_found"
      }
    }
  ]
}
```

This example illustrates two different outcomes:

- `409`: the ID already exists when using `create`.
- `404`: the target document for `delete` does not exist.

Other `index` items can still succeed. There is no batch-wide rollback.

### 9.2. Classifying Errors Before Retrying

| Error type | Common cause | Recommended handling |
| --- | --- | --- |
| `400` / parse error | Invalid NDJSON, missing source line, malformed JSON | Fix the payload before resending |
| `400` / mapping exception | Wrong data type or field rejected by strict mapping | Fix data or mapping; do not retry as-is |
| `404` | Index/document does not exist, depending on action | Verify business semantics; not a default transient error |
| `409` | Duplicate ID on `create` or version conflict | Check duplicate/concurrency; choose appropriate strategy |
| `429` | Overload or queue rejection | Reduce concurrency, backoff with jitter, bounded retry |
| `5xx` or timeout | Infrastructure/node/shard error or unknown request outcome | Check state and verify idempotency before retrying |
| Request body too large | Batch exceeds limit or consumes too many resources | Split batches by bytes and benchmark |

A request can also fail at the **request level** before an `items` array exists—for example, if the payload cannot be parsed. In that case, handle the request error separately instead of applying per-item retry logic as if you knew which items succeeded.

## 10. Safe Retries and Idempotency

**Idempotency** is the property where resending the same request does not cause unintended business side effects compared to sending it once. Bulk has multiple actions with different retry safety profiles.

| Action | Behavior on resend | Key considerations |
| --- | --- | --- |
| `index` with same `_id` and same source | Usually converges to the same document content | If the ID changes every time, duplicate records can be created |
| `create` with same `_id` | First attempt may succeed, subsequent attempts usually `409` | Must determine whether conflict means already processed or an error |
| `update` setting fixed values via `doc` | Usually converges to the same field values | Can still conflict with other concurrent updates |
| `update` using increment/decrement script | Re-running may apply side effects again | Do not retry blindly; requires event ID/deduplication |
| `delete` | First attempt deletes, subsequent attempts may return `404` | Determine whether not-found is treated as business success |

### 10.1. Retry Only the Items That Actually Need Retrying

A good retry workflow:

1. Store the original payload along with the action index, business ID, and target index.
2. Read the Bulk response and separate items into successes, transient failures, and data errors.
3. Build a new request containing only the items eligible for retry; preserve the exact metadata/body pairs.
4. Use exponential backoff with jitter, a maximum retry count, and a total time limit.
5. Reduce batch size or concurrent requests when encountering `429`.
6. Route persistent failures to a dead-letter queue or error table for handling rather than silently ignoring them.
7. Reconcile document state after timeouts with unknown outcomes.

Do not blindly resend the entire batch: operations that already succeeded may execute again; increment scripts may produce repeated side effects; and `create` may generate new conflicts.

### 10.2. Optimistic Concurrency Control

When multiple workers update the same document, you can use `if_seq_no` and `if_primary_term` to guard the operation based on the version that was read:

```ndjson
{"update":{"_index":"products-bulk-lab","_id":"p-101","if_seq_no":12,"if_primary_term":3}}
{"doc":{"stock":18}}
```

The two values in the example are illustrative only; the application must obtain them from a document read response or appropriate API. If the document has changed since it was read, the operation may be rejected with a conflict. This prevents overwriting newer changes with an update based on stale data.

For the `update` action, `retry_on_conflict` is another option in certain cases. It does not replace designing for idempotency or resolving business conflicts.

## 11. Routing, Pipelines, and Per-Action Metadata

The Bulk API supports many of the same metadata fields as single-document write APIs. For example:

```ndjson
{"index":{"_index":"products-bulk-lab","_id":"p-401","routing":"tenant-01"}}
{"sku":"HP-0401","name":"Tai nghe doanh nghiệp","category":"audio","price":1790000}
```

`routing` matters if the index is designed with custom routing or uses a parent-child join field. When writing child documents, routing must follow the rule that places them on the same shard as their parent. Failing to pass the right routing can cause routing-scoped queries or relationships to behave unexpectedly.

Other metadata fields can be used depending on the action and version:

- `_index`: target index.
- `_id`: document ID.
- `routing`: routing key.
- `if_seq_no` and `if_primary_term`: optimistic concurrency.
- `version`/`version_type`: versioning according to supported mechanisms.
- `retry_on_conflict`: option for update conflicts.
- `pipeline`: ingest pipeline when configured via supported API/metadata.

Not every metadata field has the same meaning or is supported for every action. Check the API reference for your exact Elasticsearch version and test against a lab index before using in a production pipeline.

### 11.1. Ingest Pipelines During Bulk Ingestion

Bulk can be combined with an ingest pipeline to normalize, enrich, or transform data prior to indexing. For instance, a pipeline can reshape source data into the desired mapping structure.

However, pipelines consume CPU and can increase ingest latency. If all documents in a batch use the same pipeline, request-level configuration is usually easier to manage; if individual actions have different requirements, verify how pipelines are specified in your version and client.

A pipeline should not silently alter IDs or drop critical fields. Test input data, output documents, and pipeline errors before increasing batch size.

## 12. Refresh, Replicas, and Availability During Bulk Operations

### 12.1. Refresh Is Not Required for a Write to Succeed

The Bulk API accepts a `refresh` parameter:

- `refresh=false` (typical default): does not trigger an immediate refresh for the request.
- `refresh=wait_for`: waits for a refresh to make the changes searchable.
- `refresh=true`: forces an immediate refresh, which can create extra segments and degrade performance if used too frequently.

Lab example:

```bash
curl -sS \
  -H 'Content-Type: application/x-ndjson' \
  --data-binary '@products-batch.ndjson' \
  'http://localhost:9200/_bulk?refresh=wait_for'
```

Use `refresh=wait_for` when you need to verify results immediately in practice labs. In large ingest pipelines, let refresh run on an appropriate periodic interval rather than forcing a refresh on every small batch.

Distinguish between **Bulk item write succeeded** and **document is visible in search**. Elasticsearch search is near real-time; immediately after a write, the Get API can read the new state while search may not see it yet until a refresh occurs.

### 12.2. Replicas and `wait_for_active_shards`

The `wait_for_active_shards` parameter controls how many shard copies must be active before a write operation proceeds. The default typically requires the primary shard to be active; higher settings can make requests wait for replicas.

This is a topology-dependent availability/latency and durability trade-off. It does not replace checking per-item results or taking snapshots. If a node/replica is not active, requests may wait until timeout or fail depending on conditions.

Do not raise active shard requirements mechanically if your lab environment has only a single node and replicas cannot be allocated.

## 13. Batch Size and Concurrency

The Bulk API reduces HTTP overhead, but **an overly large request** can put pressure on heap, network, ingest pipelines, indexing buffers, merges, and queues. Conversely, batches that are too small make request overhead dominate.

There is no single fixed optimal size for every cluster. You should:

1. Start with a moderate batch size and measure actual document count and byte size.
2. Gradually increase batch size in a test environment until throughput stops improving noticeably or latency/heap/queues start degrading.
3. Limit the number of concurrent Bulk requests; increase concurrency incrementally with backpressure.
4. Monitor `429` rates, rejections, GC, disk I/O, merges, and p95/p99 latency.
5. Size batches by **bytes** rather than document count alone, because documents vary greatly in size.
6. When a batch fails, selectively retry items; do not double concurrency while the cluster is overloaded.

### 13.1. Choosing Batches by Byte Size

For example, 1,000 small metadata documents may be lighter than 100 documents containing long descriptions, large JSON payloads, or vector embeddings. Document count does not fully reflect request size.

A client strategy may flush on one or more conditions:

- Reaching the action count threshold.
- Total bytes exceeding a threshold.
- Reaching a flush timeout.
- Application preparing to shut down or needing to drain remaining items.

Thresholds must be measured and configured for your specific workload. Do not buffer an unbounded batch in application RAM or allow producers to outpace the cluster without backpressure.

### 13.2. Bulk Requests and Shard Count

Each action may route to a different shard. A batch targeting many shards can create significant fan-out and coordination work. Primary shard count, routing, and document distribution affect write efficiency.

If using custom routing, avoid a hot routing key that funnels all documents onto a single shard. Conversely, overly wide fan-out also has overhead. Index and shard design should be based on expected ingest rate and data size.

## 14. Bulk API with Data Streams and Aliases

### 14.1. Writing Through an Alias

Applications can send Bulk requests to an alias instead of a physical index so they can swap index generations without modifying client code. However, if an alias points to multiple indices, a write index must be explicitly configured for write operations. For safety-critical systems, you can require the target to be an alias using the `require_alias` option supported by the API to avoid accidentally creating a direct index.

Example path:

```http
POST /products-write/_bulk
```

Here, `products-write` must be an alias with a valid write index configured. Bulk does not guess which index to write to by business rules if the alias is ambiguous.

### 14.2. Data Streams Have Their Own Write Rules

Data streams are designed for append-only event data. When using Bulk with a data stream, write actions must follow data stream requirements, typically `create`. Direct updates and deletes have different restrictions compared to regular indices; check the API documentation for your exact version before designing a pipeline that modifies or deletes event data.

If you need to modify previously written event data, you may have to use query-based APIs or operate on backing indices according to supported administrative workflows. Do not treat a data stream like an ordinary alias for every action.

## 15. Common Errors When Implementing Bulk

| Error | Possible cause | Resolution |
| --- | --- | --- |
| `The bulk request must be terminated by a newline` | Missing trailing newline | Append LF/CRLF at the end of the file |
| `Malformed action/metadata line` | Invalid JSON metadata or invalid action | Inspect each metadata line |
| `Unexpected end of JSON input` | Missing source/update body for an action | Re-pair metadata and body lines |
| `delete` causes parse errors afterward | Extra source line after delete | Remove the extra line; the next action starts immediately after delete |
| `mapper_parsing_exception` | Value does not match mapping | Normalize data or update target mapping |
| `strict_dynamic_mapping_exception` | New field not present in strict mapping | Add a valid field or drop out-of-contract fields |
| `version_conflict_engine_exception` | ID already exists for `create`, or concurrency conflict | Inspect ID/version and retry per strategy |
| `429 Too Many Requests` | Cluster overloaded or queue full | Reduce batch size/concurrency and back off |
| HTTP succeeded but some items failed | Bulk partial failure | Read `errors` and every element of `items` |
| Search does not see new documents yet | Not yet refreshed | Wait for refresh or use `refresh=wait_for` in labs |
| Wrong index or unintended auto-creation | Incorrect URL/action metadata/auto-create config | Clarify index, alias, template, and permissions |

### 15.1. Ordered Investigation Workflow

1. Verify that the request has the right Content-Type, trailing newline, and valid NDJSON syntax.
2. Count actions and match the number of metadata/source/update lines.
3. Read HTTP-level errors; if a Bulk response is present, check `errors`.
4. Iterate through every `items[i]` and map it back to the source action by position.
5. Classify mapping/data errors, conflicts, not-found responses, and transient errors.
6. Inspect cluster health, shard allocation, indexing pressure, thread pools, and disk I/O if overload is suspected.
7. Only retry eligible items after assessing idempotency.

Do not delete an index/volume or recreate a cluster just to fix a malformed Bulk request; read the specific error first.

## 16. Monitoring and Measuring Bulk Performance

Useful APIs:

```http
GET /_cluster/health?pretty
GET /_cat/indices/products-bulk-lab?v
GET /_cat/shards/products-bulk-lab?v
GET /_nodes/stats/indices/indexing,merges,refresh,flush,thread_pool,jvm,fs?pretty
GET /_nodes/stats/indexing_pressure,thread_pool?pretty
```

Metric groups to monitor:

| Group | Metrics / meaning |
| --- | --- |
| Ingest throughput | Documents and bytes indexed per second |
| Bulk latency | Client-side p50/p95/p99 and server-side `took` |
| Item errors | Error rate by action type and status |
| Rejections | Requests/actions rejected due to overload |
| JVM/heap/GC | Memory pressure during serialization, processing, and indexing |
| Indexing pressure | Memory and write work currently queued/in-flight |
| Merge | Segment merges, bytes read/written, and duration |
| Refresh/flush | Frequency and cost of making data searchable/committed |
| Disk I/O | Throughput, IOPS, latency, and free disk space |
| Shard distribution | Is write load skewed toward specific shards/nodes? |

Exact metric names and support depend on the Elasticsearch version. The CAT API is suitable for manual inspection; JSON node stats are suited for automated monitoring and analysis systems.

### 16.1. Bulk Should Not Run at Full Throttle Regardless of Search

If a cluster serves both ingest and search queries, pushing write throughput higher can increase search latency due to CPU, heap, disk I/O, and merge contention. Set limits on producers, schedule heavy ingest separately if needed, or allocate resources and shards appropriately. The goal is **sustainable throughput within SLA**, not the highest possible document count in a single benchmark run.

## 17. Integrating Bulk with Java and Spring Data Elasticsearch

In Java applications, you can use the Elasticsearch Java API Client or Spring Data Elasticsearch to group multiple operations. Exact APIs depend on the library/server version, but the general workflow matches REST:

1. Build each operation with the required index/create/update/delete type, index, ID, and routing.
2. Serialize the payload via the client to avoid manually concatenating malformed NDJSON.
3. Send batches bounded by action count, byte size, and concurrency.
4. Read the response for each operation; do not check only request-level success.
5. Perform selective retries with backpressure when the cluster returns transient errors.
6. Emit structured logs without logging full documents containing PII or secrets.

Pseudocode:

```java
// Pseudocode: actual builder APIs depend on client version.
BulkRequest.Builder bulk = new BulkRequest.Builder();

bulk.operations(op -> op
    .index(idx -> idx
        .index("products-bulk-lab")
        .id("p-501")
        .document(productDocument)
    )
);

bulk.operations(op -> op
    .update(up -> up
        .index("products-bulk-lab")
        .id("p-101")
        .action(action -> action
            .doc(Map.of("stock", 20))
        )
    )
);

// Send request using the Elasticsearch Java API Client,
// then inspect each item in the response.
```

The snippet above illustrates the conceptual structure, not complete code guaranteed to compile across all versions. For a specific client, check document generic types, how update actions are constructed, and how per-item errors are read for your API version.

In Spring Data Elasticsearch, operations/repository APIs and bulk operations are available depending on the version. Calling a repository to save entities sequentially one by one may fail to leverage batching benefits. For heavy ingest, consider dedicated bulk APIs while preserving visibility into per-operation outcomes.

### 17.1. Controlling IDs and Routing at the Service Layer

The service layer should receive normalized data and clearly know:

- Are document IDs stable?
- Should `index` or `create` be used?
- Is custom routing or a parent-child relationship required?
- Is the update idempotent?
- When an item fails, can that individual item be retried?
- Does the data contain PII that must be masked in logs?

Do not let individual controllers manually assemble NDJSON strings via string concatenation. Use tested serializers/client builders, and manage mappings/index templates as part of deployment.

## 18. Comprehensive Lab

This lab uses the `products-bulk-lab` index created in Section 3. If you ran earlier examples, inspect its current state to understand why `create` may conflict or `delete` may return not found.

### Step 1 — Create a Mixed Batch

Create the file `bulk-practice.ndjson`:

```ndjson
{"index":{"_index":"products-bulk-lab","_id":"p-601"}}
{"sku":"HP-0601","name":"Tai nghe du lịch","category":"audio","price":1190000,"stock":10,"available":true}
{"create":{"_index":"products-bulk-lab","_id":"p-602"}}
{"sku":"KB-0602","name":"Bàn phím văn phòng","category":"accessories","price":650000,"stock":15,"available":true}
{"update":{"_index":"products-bulk-lab","_id":"p-601"}}
{"doc":{"stock":12,"updated_at":"2026-11-20T10:00:00Z"}}
{"delete":{"_index":"products-bulk-lab","_id":"p-100"}}
```

### Step 2 — Send and Analyze the Response

```bash
curl -sS \
  -H 'Content-Type: application/x-ndjson' \
  --data-binary '@bulk-practice.ndjson' \
  'http://localhost:9200/_bulk?refresh=wait_for'
```

Inspect the four elements in `items`:

- `index p-601`: creates a new document or replaces the entire source.
- `create p-602`: succeeds only if the ID does not already exist.
- `update p-601`: updates `stock` and `updated_at`, preserving remaining fields.
- `delete p-100`: result depends on whether document `p-100` still exists.

### Step 3 — Verify Document State

```http
GET /products-bulk-lab/_doc/p-601
GET /products-bulk-lab/_doc/p-602
GET /products-bulk-lab/_count
```

Verify that `p-601.stock` is 12, `p-601.name` is still present, and `p-602` exists. If `p-100` was deleted successfully, the Get API for that ID will return not found.

### Step 4 — Intentionally Trigger a Partial Failure

Resend the same `create` action for `p-602`:

```ndjson
{"create":{"_index":"products-bulk-lab","_id":"p-602"}}
{"sku":"KB-0602","name":"Bàn phím khác","category":"accessories","price":700000,"stock":3,"available":true}
```

The expected result is a `409` item conflict because the ID already exists. Verify that the old document remains with its original contents. This demonstrates how `create` differs from `index`.

### Step 5 — Test a Mapping Error

Send an undeclared field:

```ndjson
{"index":{"_index":"products-bulk-lab","_id":"p-603"}}
{"sku":"HP-0603","name":"Tai nghe thử nghiệm","category":"audio","price":"không rõ","unexpected_field":"x"}
```

Because `price` is `long` and strict mapping disallows unknown fields, the action may fail. Read the `error` object inside the item to identify the cause; do not retry the payload as-is until the data or mapping is fixed.

### Step 6 — Test an Upsert Update

```ndjson
{"update":{"_index":"products-bulk-lab","_id":"p-604"}}
{"doc":{"sku":"HP-0604","name":"Tai nghe thể thao","category":"audio","price":1090000,"stock":7,"available":true},"doc_as_upsert":true}
```

If `p-604` does not exist yet, the document is created. Resending the same update with the same `doc` values preserves the desired field state, unlike an increment script.

### Step 7 — Record Experimental Results

| Operation | Item result | Item HTTP status | Observed behavior |
| --- | --- | ---: | --- |
| Index p-601 | … | … | … |
| Create p-602 | … | … | … |
| Update p-601 | … | … | … |
| Delete p-100 | … | … | … |
| Duplicate create p-602 | … | … | … |
| Type-mismatch index p-603 | … | … | … |
| Upsert update p-604 | … | … | … |

Do not fill predicted numbers into the lab report; record the exact responses returned by your running cluster.

## 19. Exercises and Self-Check Questions

### Exercise A — Convert Single Operations into Bulk

A pipeline needs to:

1. Create product `p-701`.
2. Create product `p-702` only if the ID does not exist yet.
3. Update stock for `p-701`.
4. Delete product `p-699`.

Write the complete NDJSON and count the number of lines. Explain why the `delete` action has no body line.

### Exercise B — Choose the Right Action

Choose `index`, `create`, or `update` for each scenario:

- Synchronizing a complete product snapshot by SKU.
- Ingesting an event accepted only once by event ID.
- Incrementing a counter whenever an event is received.
- Changing price while keeping name, description, and stock unchanged.
- Creating a document if it does not exist, or updating a few fields if it does.

For each choice, describe the risk if the request times out and is retried.

### Exercise C — Partial Failure

A Bulk request contains 100 actions; the response has `errors: true`, with 96 actions succeeding, 2 returning `429`, 1 failing mapping with `400`, and 1 duplicate `create` returning `409`.

Design a classification and retry strategy. Why should you not resend all 100 actions?

### Exercise D — Update Concurrency

Two workers concurrently read a document with stock 10. Worker A sets it to 12; Worker B sets it to 8 based on the stale read. Explain how `if_seq_no`/`if_primary_term` help detect concurrent overwrites and why `retry_on_conflict` does not replace business rules.

### Exercise E — Batch Tuning

In a continuous ingest system, increasing concurrent Bulk requests initially increases throughput, but later `429` errors appear and search p95 rises sharply.

Propose how to measure and tune batch size, bytes/request, concurrency, backoff, refresh, merges, and disk I/O. Explain why the goal is not simply to send as many requests as possible.

### Review Questions

1. Does the Bulk API use a JSON array? Why or why not?
2. How does `index` differ from `create` when an ID already exists?
3. Why does `update` require an additional body line, while `delete` does not?
4. Does a Bulk HTTP 200 guarantee every item succeeded?
5. When `errors: true`, which fields should the application read and how should errors be mapped back?
6. How does `doc_as_upsert` differ from a separate `upsert`?
7. Why can a stock-increment script be unsafe under blind retries?
8. How does `refresh=wait_for` differ from `refresh=true`?
9. Why must batch size consider bytes rather than just document count?
10. How does custom routing affect shard selection?
11. Does Bulk provide batch-wide transactional rollback?
12. Why is a `create` conflict not always a system error?
13. When should `if_seq_no` and `if_primary_term` be used?
14. Why should mappings and index templates be verified before running large-scale ingestion?

**Key takeaway:** The Bulk API lets you send multiple write operations in a single request, but each action retains its own semantics and outcome. `index` replaces the entire source by ID, `create` creates only new documents, `update` modifies existing documents or upserts per configuration, and `delete` takes only a metadata line. To operate Bulk reliably, generate properly formatted NDJSON, use consistent IDs and routing, inspect per-item errors, retry selectively with control, and tune batch sizes and concurrency according to cluster health.
