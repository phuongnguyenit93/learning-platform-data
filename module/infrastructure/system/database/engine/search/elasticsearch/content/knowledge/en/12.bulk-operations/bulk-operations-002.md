# Building Valid NDJSON and Reading Per-Item Errors

When an application needs to index, update, or delete hundreds to millions of documents, sending a separate HTTP request for each document typically creates significant network and coordination overhead. Elasticsearch provides the **Bulk API** to group multiple operations into a single request. The request body uses the **NDJSON (Newline Delimited JSON)** format: each line is a JSON object, where an operation descriptor line is paired with its corresponding data line when required.

The Bulk API can increase indexing throughput, but it is not a multi-document transaction. A batch can **partially succeed**: the first document is written, the second fails mapping validation, and the third continues to be processed. Therefore, the application must both build syntactically valid NDJSON and read and handle **each item's individual result**.

This lesson belongs to the **Bulk Operations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It connects the Bulk API with mappings, ingest pipelines, shards, the translog, refresh, security, and Java/Spring Data Elasticsearch integration, while providing retry and reconciliation workflows to prevent data loss or duplicate writes.

## 1. What Problem Does the Bulk API Solve?

Suppose a service synchronizes 10,000 products from a transactional system to Elasticsearch. Calling `PUT /products/_doc/{id}` 10,000 times forces the application to perform thousands of HTTP round trips, connection handshakes, and request dispatches. The Bulk API allows sending multiple operations in a single body:

~~~text
One HTTP request /_bulk
  ├── index document A
  ├── create document B
  ├── update document C
  ├── delete document D
  └── ...

One HTTP response
  ├── result of operation A
  ├── result of operation B
  ├── error of operation C (if any)
  ├── result of operation D
  └── ...
~~~

| Benefit | Trade-off or control needed |
| --- | --- |
| Fewer HTTP round trips | Larger requests; size limits and timeouts must be bounded |
| Higher write throughput | Can increase CPU, I/O, translog, merge, and ingest pipeline load |
| Multiple operation types in one batch | Each type has a distinct NDJSON line structure |
| Per-operation results returned | Must inspect each item rather than checking only the HTTP status |
| Distributes work across shards | No atomic transaction across documents or shards |

**Bulk does not make Elasticsearch write all documents in an ACID transaction.** Each operation is processed independently; a failure in one operation does not automatically roll back operations that succeeded before or after it.

## 2. What Is NDJSON and Why Is Its Format Strict?

**NDJSON** is a format in which each line contains a complete JSON object, terminated by a newline character. For the Bulk API, lines are structured in pairs as follows:

- **Action/metadata line:** specifies the operation type and routing metadata such as index, ID, and routing.
- **Source/body line:** contains the document or update payload for operations that require data.
- **Delete:** requires only an action line, with no following source line.

Example of two `index` operations:

~~~text
{"index":{"_index":"products-bulk-lab","_id":"p-1"}}
{"name":"Tai nghe Bluetooth","price":1290000}
{"index":{"_index":"products-bulk-lab","_id":"p-2"}}
{"name":"Bàn phím không dây","price":890000}
~~~

**Each line must be a standalone JSON object.** This is neither a JSON array nor a single large object wrapping a list of documents.

### 2.1. Mandatory Rules

| Rule | Correct | Incorrect |
| --- | --- | --- |
| Each line is complete JSON | One action object per line | Pretty-printing an object across multiple lines |
| Action and source properly paired | `index` + one source line | Missing source line or interleaving another action |
| No commas separating records | Next line follows immediately after newline | Adding a trailing comma after a JSON object |
| Do not wrap the body in an array | Multiple NDJSON records | `[ {...}, {...} ]` |
| End with a newline | The final line also has a newline character | File ends right after `}` with no newline |
| Use the proper content type | `application/x-ndjson` | Sending NDJSON with an inappropriate content type |
| Text encoding | UTF-8, avoid BOM | Unsupported encoding or BOM causing parser errors |

**A trailing newline at the end of the body is mandatory.** A common bug is generating a file with valid lines but omitting the final newline character; the request may be rejected or the last operation may not be parsed as expected. When generating NDJSON files programmatically, explicitly write `\n` after the final record.

Inside a JSON string value, newline characters belonging to the content must be **escaped** as `\n`; do not place a literal newline between double quotes, as it breaks record boundaries.

### 2.2. HTTP Endpoints and Content-Type

The Bulk API has two endpoint forms:

~~~http
POST /_bulk
Content-Type: application/x-ndjson

...
~~~

Or specifying a default index:

~~~http
POST /products-bulk-lab/_bulk
Content-Type: application/x-ndjson

...
~~~

With `/_bulk`, each action typically must declare `_index` in its metadata. With `/{index}/_bulk`, the index in the URL acts as the default; individual actions can still override the target as supported by the API. If a batch targets multiple indices, use the cluster-wide endpoint and declare `_index` explicitly for each operation.

When sending from a terminal with curl, use `--data-binary` to preserve exact bytes and newlines in the file:

~~~bash
curl --request POST \
  --header "Content-Type: application/x-ndjson" \
  --data-binary "@bulk.ndjson" \
  "https://localhost:9200/_bulk"
~~~

The example above requires adding authentication and CA/TLS settings appropriate for your environment. In PowerShell, invoke `curl.exe` explicitly if `curl` is aliased to another cmdlet. When using Kibana Dev Tools, keep each JSON object on a single line and do not wrap the body in an array.

## 3. Four Operation Types in the Bulk API

The Bulk API supports the following primary actions:

| Action | Has a following source line? | Meaning |
| --- | --- | --- |
| `index` | Yes | Creates a new document or replaces an existing document with the same ID |
| `create` | Yes | Creates only if the ID does not exist; conflicts if it already exists |
| `update` | Yes | Performs a partial update, runs a script, or upserts per configuration |
| `delete` | No | Deletes a document by ID |

### 3.1. Index: Create or Replace

~~~text
{"index":{"_index":"products-bulk-lab","_id":"p-1"}}
{"name":"Tai nghe Bluetooth","price":1290000}
~~~

If `p-1` does not exist, the operation creates the document. If the ID already exists, `index` **replaces the document content** with the submitted source. Old fields omitted from the new source will no longer exist in the replaced document.

Choose `index` when the application owns the **complete document representation** and wants to write the full state.

### 3.2. Create: Create Only If Absent

~~~text
{"create":{"_index":"products-bulk-lab","_id":"p-2"}}
{"name":"Bàn phím không dây","price":890000}
~~~

If the ID already exists, the operation returns a conflict error, typically **HTTP 409** with `version_conflict_engine_exception`. This behavior is useful when you want to detect duplicate data rather than accidentally overwriting it.

### 3.3. Update: Partial Update or Script Execution

~~~text
{"update":{"_index":"products-bulk-lab","_id":"p-1"}}
{"doc":{"price":1190000,"in_stock":true}}
~~~

The `update` body is not a raw document source; it is an object describing the update, such as `doc`, `script`, `upsert`, or `doc_as_upsert`.

Upsert using a partial document:

~~~text
{"update":{"_index":"products-bulk-lab","_id":"p-3"}}
{"doc":{"name":"Loa Bluetooth mini","price":590000},"doc_as_upsert":true}
~~~

If the document does not exist yet, Elasticsearch uses the contents of `doc` to create it; if it already exists, it updates the specified fields. A script can be used when transforming based on current values, but idempotency must be evaluated before retrying.

### 3.4. Delete: Action Line Only

~~~text
{"delete":{"_index":"products-bulk-lab","_id":"p-old"}}
~~~

Do not add a JSON source line after a `delete` action. If you add one, the Bulk parser may interpret that line as the metadata of the next operation and misalign every subsequent action/body pair.

## 4. Action Metadata: Index, ID, and Write Conditions

Action metadata can contain information telling Elasticsearch the target and execution conditions:

~~~json
{
  "index": {
    "_index": "products-bulk-lab",
    "_id": "p-1",
    "routing": "tenant-a"
  }
}
~~~

| Metadata field | Purpose |
| --- | --- |
| `_index` | Target index for the document |
| `_id` | Application-specified document ID |
| `routing` | Routing value; must match how the document was written/routed |
| `if_seq_no` and `if_primary_term` | Optimistic concurrency control conditions on supported operations |
| `version`, `version_type` | Version control according to supported API modes |
| `retry_on_conflict` | Number of retries on update version conflict within supported update semantics |

Not all metadata fields are valid for every action. For example, `retry_on_conflict` belongs to update semantics; check the API documentation and your version before adding options to each action type.

### 4.1. Using an Alias Instead of a Physical Index

In systems using a write alias such as `products-write`, Bulk requests can be sent to the alias:

~~~http
POST /products-write/_bulk?require_alias=true
Content-Type: application/x-ndjson

{"index":{"_id":"p-2001"}}
{"name":"Tai nghe mới","price":1490000}
~~~

The `require_alias=true` parameter rejects requests when the target is not an alias in supported APIs, preventing typos from accidentally creating or writing directly to a physical index. With the cluster-wide `/_bulk` endpoint, specify the index or alias in each action's metadata and apply the corresponding API safeguards.

**An alias does not imply an unambiguous write index in every situation.** If an alias points to multiple indices, exactly one must be designated with `is_write_index`; writes through the alias route to that designated index. Alias filters and routing must also be clearly understood before using them for tenants.

### 4.2. Custom Routing

If a document was indexed with `routing=tenant-a`, corresponding update, delete, and get operations must use the same routing. In Bulk, routing is placed in each action's metadata:

~~~text
{"update":{"_index":"tenant-products","_id":"p-1","routing":"tenant-a"}}
{"doc":{"status":"active"}}
{"delete":{"_index":"tenant-products","_id":"p-2","routing":"tenant-a"}}
~~~

Omitting routing can cause the operation to miss the document or be rejected if the mapping requires routing. **Routing is not an authorization mechanism**; tenant isolation must be enforced independently at the authentication/authorization layer.

## 5. Building a Complete NDJSON Batch

We use a test index `products-bulk-lab`. Create the mapping beforehand to avoid dynamic mapping inferring unexpected types:

~~~http
PUT /products-bulk-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "in_stock": { "type": "boolean" },
      "updated_at": { "type": "date" }
    }
  }
}
~~~

Then send a batch mixing multiple operation types:

~~~http
POST /_bulk
Content-Type: application/x-ndjson

{"index":{"_index":"products-bulk-lab","_id":"p-1"}}
{"name":"Tai nghe Bluetooth","category":"audio","price":1290000,"in_stock":true,"updated_at":"2026-11-29T10:00:00Z"}
{"create":{"_index":"products-bulk-lab","_id":"p-2"}}
{"name":"Bàn phím không dây","category":"accessory","price":890000,"in_stock":false,"updated_at":"2026-11-29T10:01:00Z"}
{"update":{"_index":"products-bulk-lab","_id":"p-1"}}
{"doc":{"price":1190000,"in_stock":true}}
{"delete":{"_index":"products-bulk-lab","_id":"p-obsolete"}}
~~~

In an actual request, every line above must end with a newline, **including the final line**. Do not add commas between records. Each source line must immediately follow its action line; `delete` has no source line.

The illustrative batch contains:

1. `index p-1`: creates or replaces the document.
2. `create p-2`: creates only if it does not already exist.
3. `update p-1`: updates price and stock status, preserving other fields.
4. `delete p-obsolete`: deletes the document by ID; if it does not exist, the result may report `not_found`.

Note: performing `index p-1` followed by `update p-1` in the same batch illustrates structure. In production, establish clear ordering and idempotency guarantees, and do not rely on Bulk as an atomic transaction.

### 5.1. Pretty-Printed JSON Is Not Valid for an NDJSON Body

The following snippet is a valid standalone JSON object, but it is **not a valid NDJSON action record** when sent across multiple lines to the Bulk parser:

~~~text
{
  "index": {
    "_index": "products-bulk-lab",
    "_id": "p-1"
  }
}
{"name":"Tai nghe"}
~~~

Serialize each object onto **a single compact line**:

~~~text
{"index":{"_index":"products-bulk-lab","_id":"p-1"}}
{"name":"Tai nghe"}
~~~

Another common mistake is building the body as a JSON array:

~~~json
[
  {"index":{"_index":"products-bulk-lab","_id":"p-1"}},
  {"name":"Tai nghe"}
]
~~~

This is valid JSON, but **not a valid Bulk API body format**. Do not send square brackets or array commas.

## 6. Reading the Bulk Response Structure

A Bulk response generally contains three key parts:

- **`took`**: time Elasticsearch spent processing the request, in milliseconds.
- **`errors`**: boolean indicating whether at least one operation encountered an error.
- **`items`**: array of results, each corresponding to one operation in the request, preserving the **original operation order**.

Simplified example response with one success and one duplicate-ID `create` error:

~~~json
{
  "took": 18,
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "products-bulk-lab",
        "_id": "p-1",
        "status": 201,
        "result": "created"
      }
    },
    {
      "create": {
        "_index": "products-bulk-lab",
        "_id": "p-2",
        "status": 409,
        "error": {
          "type": "version_conflict_engine_exception",
          "reason": "[p-2]: document already exists"
        }
      }
    }
  ]
}
~~~

Actual responses may include `_version`, `_seq_no`, `_primary_term`, `_shards`, `result`, `forced_refresh`, and other fields depending on the action and version. The example above keeps only the fields needed to understand how to read it.

### 6.1. `errors=false` Does Not Mean Every Document Was Newly Created

An `index` operation can return `result: "created"` when creating a new document or `result: "updated"` when replacing an existing document with the same ID. An `update` can return `result: "updated"` or `"noop"` if nothing changed. A `delete` can return `"deleted"` or `"not_found"` depending on document state.

Therefore:

- `errors: false` means no item reported an error in the response, not that all operations created new documents.
- `status` is the HTTP status code **for each individual item**, not just the overall request's HTTP status.
- `result` indicates the outcome type when present.
- `found` is not a universal field across all actions; inspect the exact schema for each response type.

### 6.2. Why Can HTTP 200 Still Contain Errors?

A Bulk request that is accepted and processed can return **HTTP 200** even when one or more items fail. For example, one document with an invalid `price` type can return a 400 mapping error while all other items succeed.

**Never write logic that checks only for HTTP 2xx and marks the entire batch successful.** Always inspect `errors` and iterate through `items`.

### 6.3. Reading Each Item in Order

Suppose a request submits 4 operations:

| Request position | Action | Response object to check |
| ---: | --- | --- |
| 0 | `index p-1` | `items[0].index` |
| 1 | `create p-2` | `items[1].create` |
| 2 | `update p-3` | `items[2].update` |
| 3 | `delete p-4` | `items[3].delete` |

Each `items[i]` has a key matching its action. A general processing pattern:

~~~text
for i from 0 to request_operations.length - 1:
    submitted = request_operations[i]
    item = response.items[i]
    action_result = item[submitted.action]

    if action_result.error exists:
        record failure(submitted, action_result.status, action_result.error)
    else:
        record success(submitted, action_result.result, action_result.status)
~~~

**Maintain the correlation between request and response** using position, ID, index, and action type. Do not match solely by `_id`, because a single batch can touch the same ID across multiple indices or run multiple operations on the same document.

## 7. Request-Level Errors vs. Item-Level Errors

These are two distinct error classes that must be handled separately:

| Error class | Symptoms | Is `items[]` available? | How to handle |
| --- | --- | --- | --- |
| Request rejected | HTTP 400/401/403/413/5xx, timeout, or connection failure | May lack reliable item responses | Fix request, authentication, format, size, and apply conditional retry |
| Item operation failed | `errors: true`, item has its own `error` and `status` | Yes | Classify and handle only the failed items |
| Item unchanged or missing | `result: "noop"` or `"not_found"` depending on action | Yes | Reconcile against business rules; do not blindly treat all cases as retryable errors |

NDJSON syntax errors, malformed JSON, or unpaired action/source lines can cause the **entire request to be rejected by the parser** before it is processed as a valid batch. In contrast, a document with an invalid field type inside a valid action typically produces an **error on that specific item**. Do not confuse these two situations.

### 7.1. Common Item Error Groups

| HTTP status / error type | Common cause | Suggested action |
| --- | --- | --- |
| 400 – `mapper_parsing_exception` | Value does not match mapping, e.g., a string in a numeric field | Fix/normalize the data or mapping, then resend the item |
| 400 – `document_parsing_exception` | Malformed JSON/source or invalid document content | Inspect the payload and schema |
| 409 – `version_conflict_engine_exception` | Duplicate ID on `create`, optimistic concurrency mismatch, or update conflict | Read current state and reconcile per business logic; do not retry infinitely |
| 404 – `document_missing_exception` | Update requires the document to exist, but the ID is absent | Verify the ID, `upsert` behavior, or creation policy |
| 429 – `es_rejected_execution_exception` | Thread pool/queue rejected execution due to high load | Slow down, split batches, retry with backoff |
| 401/403 | Missing authentication or privileges | Fix credentials/roles; do not retry continuously |
| 413 – Payload Too Large | Body exceeds request size limit | Use smaller batches and check HTTP limits |

Specific exception names and status codes depend on the root cause and version. Inspect `error.type`, `error.reason`, and `error.caused_by` when present; do not classify solely by status code.

### 7.2. A Mapping Error Example

Suppose the mapping declares `price` as `long`, but the batch sends:

~~~text
{"index":{"_index":"products-bulk-lab","_id":"p-invalid"}}
{"name":"Sản phẩm lỗi","price":"không phải số"}
~~~

The corresponding item may return:

~~~json
{
  "index": {
    "_index": "products-bulk-lab",
    "_id": "p-invalid",
    "status": 400,
    "error": {
      "type": "mapper_parsing_exception",
      "reason": "failed to parse field [price] of type [long]"
    }
  }
}
~~~

Do not simply discard this item if `price` is a required business field. Send it to a dead-letter queue or error table with enough context to fix and replay it; avoid logging raw payloads containing PII or secrets.

## 8. Safe Retries: Resend Only What Is Necessary

When a batch of 100 operations has 5 failed items, **do not reflexively resend all 100 items**. The other 95 operations may have already succeeded; resending the full batch can overwrite newer data, trigger conflicts, or execute scripts twice.

Recommended workflow:

1. Retain the original operation list along with index, ID, routing, action, version, and required data.
2. Read the response in order and extract only the failed items.
3. Classify each failure: permanent, conflict requiring reconciliation, transient requiring retry, or unknown outcome due to disconnect.
4. Build a new batch containing only retry-eligible items after addressing the root cause.
5. Apply backoff and jitter so multiple workers do not retry simultaneously and overload the cluster.
6. Cap the retry count; items still failing past the threshold must be recorded for manual intervention or sent to a dead-letter queue.

### 8.1. Retry Classification

| Scenario | Retry immediately? | Reason |
| --- | --- | --- |
| Mapping 400 | No | The payload remains invalid unless fixed |
| Missing permissions 401/403 | No | Authentication/authorization must be corrected |
| Duplicate create 409 | Not blindly | The document may already have been created by a prior attempt or another source |
| Version conflict 409 | Only after reading and reconciling | Need to decide whether to overwrite, merge, or discard |
| Rejected execution 429 | Conditionally | Reduce rate and retry with exponential backoff |
| Service unavailable 503 | Conditionally | Retry only once the system recovers and the operation is safe |
| Timeout/disconnect after send | Unknown outcome | The server may have executed part or all of the batch |

Backoff example:

~~~text
delay = min(max_delay, base_delay * 2^attempt) + random_jitter
wait(delay)
retry only eligible failed items
~~~

This is pseudocode, not a universal configuration value. Choose `base_delay`, `max_delay`, retry limits, and concurrency based on actual load, application deadlines, and cluster feedback.

### 8.2. Disconnects: Outcomes May Be Indeterminate

If the client sends a Bulk request and loses connection before receiving a response, you cannot infer that none of the operations ran. Elasticsearch may have processed part or all of the request. This is an **ambiguous outcome**.

The application must design for reconciliation:

- Use a stable `_id` from the source system instead of an auto-generated ID whenever business rules allow.
- Record batch ID, operation ID, and processing state at the application layer.
- For ordered updates, use versioning or appropriate optimistic concurrency control.
- After a timeout, read/reconcile state before replaying non-idempotent operations.

### 8.3. Idempotency by Action Type

| Action | When resending the same payload | Risks to know |
| --- | --- | --- |
| `index` with same ID | Usually converges to the same final source if payload is identical | May overwrite a newer update from another system |
| `create` with same ID | First attempt may create, subsequent attempt may return 409 | A conflict alone does not prove the first creation came from this specific batch |
| `update` with fixed `doc` | Usually updates to the same submitted field values | May overwrite newer data or hit a version conflict |
| `update` with increment script | Each execution can increment again | Not idempotent without an event key or guard condition |
| `delete` | Once deleted, subsequent attempts may return not found | Decide whether not-found counts as business success or requires reporting |

Script example:

~~~text
{"update":{"_index":"products-bulk-lab","_id":"p-1"}}
{"script":{"source":"ctx._source.view_count += params.inc","params":{"inc":1}}}
~~~

If this operation is retried after a lost response, `view_count` may be incremented twice. For counter-increment events, use an idempotency key or store applied event state; do not rely on Bulk itself for deduplication.

## 9. Concurrency Control and Update Ordering

When multiple workers write to the same document, lost updates or version conflicts can occur. Bulk metadata supports optimistic concurrency conditions for appropriate actions:

~~~text
{"index":{"_index":"products-bulk-lab","_id":"p-1","if_seq_no":12,"if_primary_term":3}}
{"name":"Tai nghe bản cập nhật","price":1250000}
~~~

The operation is accepted only if the current sequence number and primary term match the condition. If the document has already changed, the item may return **409 conflict**. The application must read the new state, merge data, or discard the update according to business rules.

Key notes:

- **Do not reuse stale version/sequence numbers** after another write has succeeded.
- For `update`, `retry_on_conflict` can instruct Elasticsearch to retry on conflict within supported API semantics, but it does not replace business reconciliation logic.
- Do not assume Bulk is a transaction or provides a consistent snapshot across multiple documents.
- If multiple operations in the same batch target the same ID, design explicit ordering and test it. Do not infer transaction isolation from response order.
- When syncing data from a source database, use an outbox/CDC pattern or ordered replay mechanism; Bulk is only the transport mechanism for delivering operations to Elasticsearch.

## 10. Batch Size and Performance

Larger batches reduce per-request overhead, but **bigger is not always better**. An overly large batch can:

- Consume excessive memory on the client, coordinating node, and processing nodes.
- Produce large requests/responses, increasing timeouts and serialization/deserialization costs.
- Funnel bursts of work to many shards, filling thread pool queues and causing 429 rejections.
- Lengthen single-request duration, making retries and reconciliation harder.

### 10.1. Sizing Batches by Bytes

Measure the **actual NDJSON byte size** rather than just counting documents. 1,000 documents of a few hundred bytes each behave completely differently from 1,000 documents carrying multi-kilobyte payloads.

Starting workflow:

1. Start with batches of **a few MB** as a baseline, if workload and request limits permit.
2. Increase batch size and concurrency incrementally.
3. Observe throughput, p95/p99 latency, CPU, heap, I/O, merges, queue/rejections, and item errors.
4. Stop increasing when throughput plateaus or latency/rejections rise noticeably.
5. Stay well below the cluster's HTTP request limit. Default limits and configuration depend on version; check `http.max_content_length` as well as proxies and load balancers.

There is no single optimal batch number for every cluster. **Byte size, send rate, and concurrent requests** must be benchmarked together.

### 10.2. Limiting Concurrency and Handling 429

Sending too many concurrent Bulk requests can fill the write thread pool queue. When a node rejects work under load, the response may contain 429 item errors or request-level errors depending on where rejection occurs. The application should:

- Reduce concurrency when receiving 429/rejected execution errors.
- Retry eligible items with exponential backoff + jitter.
- Never retry immediately in a tight hot loop.
- Monitor write thread-pool queues and heap/CPU pressure on data nodes.
- Isolate heavy bulk workloads from latency-sensitive interactive tasks where possible.

### 10.3. Refresh and Ingest Pipelines

The Bulk API supports the `refresh` parameter:

| Value | Meaning |
| --- | --- |
| `refresh=false` or omitted | Does not request a special refresh for this request |
| `refresh=wait_for` | Waits for a refresh to make the request's changes searchable |
| `refresh=true` | Refreshes affected shards immediately after the operation |

For large imports, avoid `refresh=true` on every batch unless immediate search visibility is required. You can adjust the refresh interval temporarily on a planned schedule and restore it after loading; always weigh read freshness and user latency.

If an entire request needs to pass through an ingest pipeline, the Bulk API provides a `pipeline` parameter; pipelines can increase CPU usage and processing time. Monitor ingest processors, parse errors, and generated fields. Do not treat Bulk as pure I/O: **every document still goes through mappings, analyzers, and relevant pipelines**.

### 10.4. Measuring Performance After a Batch

Useful monitoring APIs:

~~~http
# Index statistics and storage size
GET /_cat/indices/products-bulk-lab?v

# Indexing, refresh, merge, and translog statistics
GET /products-bulk-lab/_stats/indexing,refresh,merge,translog,store

# Shard status
GET /_cat/shards/products-bulk-lab?v

# Thread pool statistics
GET /_cat/thread_pool/write?v
~~~

Thread pool names and stat fields may vary by version or deployment type. Use the Nodes Stats/Thread Pool Stats APIs when structured JSON data is needed for automated monitoring.

## 11. Special Considerations When Working with Data Streams

Data streams fit append-oriented data such as logs, metrics, or time-series events. When writing to a data stream, document creation generally must use **`create`**, because the data stream manages backing indices and does not allow arbitrary writes like a regular index.

Example:

~~~text
{"create":{"_index":"logs-app-default"}}
{"@timestamp":"2026-11-29T10:30:00Z","message":"request completed","status":200}
~~~

The data stream name is the target in metadata; Elasticsearch resolves the current write backing index. Do not assume `index` or `update` can be used on a data stream like a regular CRUD index. If document updates are ever required, understand the capabilities, IDs, backing indices, and rules of your specific version and data model.

Data streams are typically paired with index templates, lifecycle policies, and rollover. Bulk only helps send multiple event-creation operations; it does not replace retention, rollover, or snapshot policies.

## 12. Integrating the Bulk API in Java and Spring Data Elasticsearch

### 12.1. Java API Client

With the **Elasticsearch Java API Client**, the application builds a `BulkRequest` from a list of normalized operations. Conceptual example:

~~~java
BulkRequest.Builder bulk = new BulkRequest.Builder();

bulk.operations(op -> op.index(idx -> idx
    .index("products-bulk-lab")
    .id("p-501")
    .document(productDocument)
));

bulk.operations(op -> op.update(update -> update
    .index("products-bulk-lab")
    .id("p-2")
    .action(action -> action
        .doc(Map.of("price", 890000, "in_stock", true))
    )
));

BulkResponse response = client.bulk(bulk.build());

if (response.errors()) {
    for (BulkResponseItem item : response.items()) {
        if (item.error() != null) {
            // Record action, index, id, status, and error.
        }
    }
}
~~~

This follows the Java API Client builder style; exact DTO types, imports, and signatures depend on your client version. In production code, maintain a positional mapping between **each input operation and the response item at the same index**, even when two operations share the same ID. Do not just check `BulkResponse.errors()` and ignore the details in `items()`.

### 12.2. Spring Data Elasticsearch

Spring Data Elasticsearch provides abstractions such as `ElasticsearchOperations` and bulk operation types for sending multiple documents. Exact APIs vary by Spring Data and Elasticsearch client version; you can choose:

- **Bulk index** for create/replace document operations.
- **Bulk update** for partial updates.
- **Bulk delete** for a list of IDs.
- The Elasticsearch Java API Client directly when fine-grained control over action metadata or item-level response classification is needed.

When using repositories, do not assume `saveAll` is optimal for every workload or that it automatically handles item-level retries according to business policy. Inspect the implementation and responses for your version, and benchmark with realistic data.

### 12.3. Application-Layer Rules

Build a dedicated layer responsible for:

1. Converting DTOs into properly structured action/source pairs.
2. Validating data and checking schema/mapping compatibility before sending.
3. Batching by byte size and limiting concurrency.
4. Attaching stable IDs, routing, and version conditions when needed.
5. Reading every item response and classifying errors.
6. Performing controlled retries or routing failed items to a dead-letter queue.
7. Emitting metrics for operation successes, failures, retries, throughput, and latency.

## 13. Security and Operations

A single Bulk request can write or delete many documents at once. Therefore, access permissions should follow least privilege:

- Grant index/update/delete privileges only on the indices or aliases the application actually uses.
- Use write aliases and `require_alias=true` where appropriate to reduce accidental writes to physical indices.
- Enforce TLS, protect API keys/credentials, and never log secrets.
- Validate source data prior to bulk ingestion: unexpected fields, oversized payloads, malicious content, or sensitive fields.
- Store bounded error summaries; avoid logging entire `_source` bodies if they contain PII, tokens, private addresses, or sensitive data.
- Maintain a dead-letter queue or failed-item store so data is not lost on partial batch failures.
- Manage snapshots and restores independently; a successful Bulk write does not mean the data is backed up.

A batch combining both index and delete actions requires careful control. A wrong index, incorrect routing, or mistaken action can affect many documents before an operator notices. For broad-scope operations, test on a lab index, restrict permissions, and design confirmation workflows at the business layer.

## 14. Common Mistakes When Building NDJSON and Handling Responses

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Missing trailing newline in body | Parser may fail to recognize the final record properly | Always end the file/body with a newline |
| Pretty-printing an action across multiple lines | Breaks NDJSON record boundaries | Serialize every JSON object onto a single line |
| Wrapping the body in `[]` | Invalid Bulk NDJSON | Send records directly without an enclosing array |
| Adding commas between records | Invalid JSON line / parser failure | Each line is standalone JSON with no connecting commas |
| Omitting the source line for `index`/`create`/`update` | Subsequent record is misinterpreted as action/body | Verify exact line count per action type |
| Adding a source line after `delete` | Parser misaligns subsequent records | `delete` has only a single action line |
| Using `application/json` for an NDJSON body | May be rejected or mishandled due to wrong content type | Use `application/x-ndjson` |
| Checking only HTTP 200 | Failed items are silently ignored | Check `errors` and every element in `items` |
| Retrying the entire batch | Repeats succeeded operations, overwrites data, or double-increments counters | Retry only eligible failed items |
| Retrying 400 mapping errors | Repeats an error that cannot resolve itself | Fix the data or mapping first |
| Retrying 429 continuously without delay | Worsens queue saturation and cluster overload | Use exponential backoff, jitter, and lower concurrency |
| Correlating responses solely by ID | Mixes up identical IDs across indices or multiple actions | Match by position + index + ID + action |
| Inconsistent routing | Document not found or routed to the wrong shard | Persist and send consistent routing |
| Oversized batches | Timeouts, 413 errors, higher heap usage and latency | Cap by bytes and benchmark |

## 15. Comprehensive Practice Lab

Run this on a **test cluster** using the `products-bulk-lab` index:

1. Create the index and mapping as shown in Section 5.1.
2. Send a batch containing two `index` actions, one `create`, one `update`, and one `delete`; inspect every item.
3. Resend the `create` action with an already-existing ID. Observe the 409 error and explain why `errors` for the batch becomes `true`.
4. Send a document whose `price` is a non-numeric string. Identify which item fails mapping and verify whether the remaining items are rolled back.
5. Create a batch containing a `delete` action but intentionally add a source line after it. Observe the parser error and fix the NDJSON.
6. Create a valid NDJSON file and remove the final newline; inspect the error. Then restore the newline and retry.
7. Write a small program or mock script to parse responses: pair each `items[i]` with its input operation and separate 400, 409, 429, and success outcomes.
8. Retry only the 429 items with backoff. Do not retry 400 mapping items until the payload is corrected.
9. Simulate a timeout after sending a request but before receiving the response. Design ID and state reconciliation to avoid running a counter-increment script twice.
10. Measure throughput with a smaller batch and a larger batch; record p95/p99 latency, CPU, queues/rejections, primary store size, and merge time.

## 16. Summary

**The Bulk API accepts NDJSON, not a JSON array.** Each action is a JSON object on a single line; `index`, `create`, and `update` are followed by a source/body line, while `delete` has only an action line. The body must end with a trailing newline and use `Content-Type: application/x-ndjson`.

**Reading the Bulk response at the item level is mandatory.** HTTP 200 does not guarantee all operations succeeded; check `errors`, iterate through `items[]` in request order, and classify `status` and `error`. Bulk does not roll back succeeded operations when other items fail.

For resilient execution, size batches by bytes, limit concurrency, retry with backoff, and resend only safe items. Design stable IDs, consistent routing, and appropriate optimistic concurrency; monitor mappings, ingest, refreshes, the translog, and shards. When these principles are applied, the Bulk API becomes an effective foundation for syncing data from Java/Spring Data Elasticsearch applications while maintaining error control and data correctness.

### References

- [Elasticsearch – Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk)
- [Elasticsearch – Index documents](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/index-document)
- [Elasticsearch – Update documents](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/update-document)
- [Elasticsearch – Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Elasticsearch – Data streams](https://www.elastic.co/docs/manage-data/data-store/data-streams)
- [Elasticsearch Java API Client – Bulk](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/bulk)
