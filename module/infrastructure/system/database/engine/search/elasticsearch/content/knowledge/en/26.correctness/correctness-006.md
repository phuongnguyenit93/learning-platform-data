# Idempotency of Ingest, Update, and Delete Operations

**Chapter:** Correctness  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Scope:** Designing safely retryable write operations in Elasticsearch; distinguishing index/create/update/delete; using deterministic document IDs, idempotency keys, and external versioning; controlling concurrent writes with optimistic concurrency control; handling Bulk API, `update_by_query`, `delete_by_query`, and ingest pipelines; building Java/Spring consumers resilient to duplicate delivery.

## 1. Why Idempotency Matters

Elasticsearch often sits behind a message broker, CDC connector, batch importer, or data-sync service. These systems may resend an operation after a timeout, dropped connection, or missing response.

A common scenario:

1. An application sends a request to index a document.
2. The primary shard writes the document successfully.
3. The response is lost in transit.
4. The application does not know whether the operation succeeded.
5. The application retries the same request.
6. If the retry creates a new document or re-runs an addition, data can become duplicated or corrupted.

This is a classic distributed-systems problem: the client cannot always distinguish a request that never reached the server from one that was processed but whose response was lost.

**Idempotency** is the property that allows executing the same operation multiple times while producing the same final state as executing it once.

Given document state `S` and operation `f`, idempotency can be expressed as:

\[
f(f(S)) = f(S)
\]

In this lesson, `f` is an operation applying the same business intent to a document. If resending the same operation keeps altering the document state, that operation is not idempotent.

Examples:

- Setting `status = "paid"` repeatedly: the final state remains `paid`.
- Incrementing `counter = counter + 1` repeatedly: the counter keeps increasing.
- Overwriting a document with a stable ID using the same payload: the final source stays identical.
- Sending a document with an auto-generated ID repeatedly: creates multiple distinct documents.

Idempotency enables building consumers under at-least-once delivery: messages can be delivered more than once, yet the consumer converges on the correct state.

### Learning Objectives

After completing this lesson, you will be able to:

- Explain idempotency and why retries cause duplicates or double-application.
- Distinguish idempotent state from operations producing no additional side effects.
- Choose stable document IDs by entity or by event.
- Distinguish the Index API, Create API, Update API, and Delete API.
- Design retryable partial updates, upserts, and scripted updates.
- Use optimistic concurrency control with `_seq_no` and `_primary_term`.
- Use external versioning when the data source provides monotonically increasing versions.
- Process the Bulk API item-by-item and retry selectively.
- Control `update_by_query` and `delete_by_query` when version conflicts occur.
- Identify ingest pipelines or scripts that break idempotency.
- Design event deduplication, outbox patterns, and Java/Spring consumers.
- Test duplicate delivery, timeouts, concurrent updates, and partial failures.

## 2. Idempotent State Differs from Exactly-Once Delivery

Idempotency does not mean a message is delivered only once. A message broker may deliver the same event multiple times, and clients may retry after timeouts. The goal is that receiving the same intent again does not corrupt state.

| Concept | Meaning | Example |
|---|---|---|
| At-most-once delivery | Messages may be lost but never redelivered | Consumer acks before processing |
| At-least-once delivery | Messages are redelivered until acknowledged | Consumer may receive duplicates |
| Exactly-once effect | Business effect is applied only once | Event IDs are deduplicated |
| Idempotent operation | Resending the operation leaves final state unchanged | Assigning the same status |
| Deduplication | Recognizing already processed events | Tracking applied `event_id`s |

Do not claim a system has exactly-once guarantees simply because Elasticsearch has document IDs. You must define:
- Which events count as the same event?
- Which ID represents the event or entity?
- Where is the event version generated?
- Do retries preserve the same ID, payload, and routing?
- At what point does the consumer acknowledge the message?
- What happens if Elasticsearch succeeds but the consumer crashes before ACKing?

A practical consumer typically pairs at-least-once delivery with deterministic IDs, version checks, or deduplication to achieve an exactly-once effect within the scope of projection documents.

### 2.1. Two Layers of Idempotency

**State idempotency:** after multiple executions, the document ends up with the same `_source` or the same business state.

**Operation idempotency:** beyond final state, repeating the operation avoids unwanted extra effects such as bumping versions, writing audit events, sending notifications, or triggering pipelines that stamp new timestamps.

Elasticsearch's Index API keeps the same `_source` when resending the same ID and payload, yet each index call still increments the version. Thus, it is idempotent at the document-state level for deterministic payloads, though not a true no-op in terms of metadata or processing cost.

### 2.2. Scope of an Idempotent Operation

An operation is idempotent only while its inputs remain unchanged:
- Target index or data stream.
- Document ID.
- Routing value if custom routing is used.
- Payload and pipeline behavior.
- Version/event sequence.
- Concurrency conditions.
- Business meaning of the event.

If a retry uses the same payload but changes the index, routing, or event ID, the operation may affect a different document.

## 3. Choosing Stable Document IDs

Document IDs are the cornerstone of safe retries. If the same entity is always written to the same ID, the Index API replaces that document's source rather than creating a new document.

### 3.1. ID by Entity

For example, a catalog with `product_id`:

~~~http
PUT products/_doc/SKU-1001
{
  "product_id": "SKU-1001",
  "name": "Wireless Keyboard",
  "price": 1299.5,
  "status": "active"
}
~~~

Resending the same request:

~~~http
PUT products/_doc/SKU-1001
{
  "product_id": "SKU-1001",
  "name": "Wireless Keyboard",
  "price": 1299.5,
  "status": "active"
}
~~~

Both writes target document ID `SKU-1001`. The final source is identical, so retrying does not create a duplicate entity.

If using an auto-generated ID:

~~~http
POST products/_doc
{
  "product_id": "SKU-1001",
  "name": "Wireless Keyboard",
  "price": 1299.5
}
~~~

Each request can generate a different ID. When the first response is lost and the client retries, the index can end up with two documents sharing the same `product_id`.

### 3.2. ID by Event

For an immutable event log, the ID should represent the event rather than the entity:

~~~http
PUT order-events/_create/evt-7d5a9f
{
  "event_id": "evt-7d5a9f",
  "order_id": "ORD-1001",
  "event_type": "payment_confirmed",
  "occurred_at": "2026-11-29T08:30:00Z"
}
~~~

If the event is resent, the Create API returns a conflict because the ID already exists. The conflict signals the consumer to check whether the event was already written.

Do not treat a Create conflict as absolute proof that the payloads are identical. A producer bug could reuse an event ID for a different payload. Store a payload hash or identifying fields to verify when duplicates occur.

### 3.3. Generating Deterministic IDs

Common approaches:

- Use the primary key from the source database.
- Use an event UUID generated once by the producer and persisted durably before sending.
- Derive a UUIDv5 from a namespace and a stable business key.
- Construct a composite ID from `tenant_id` and `entity_id` if IDs are unique only per tenant.

Do not generate a fresh random UUID on every retry. The ID must be generated once per logical operation and stored alongside the outbox/event record.

### 3.4. Entity IDs and Event IDs Serve Different Purposes

| Goal | Suitable ID | Result |
|---|---|---|
| Sync product state | `product_id` | One document representing current state |
| Store order status history | `event_id` | One document per event |
| Customer projection | `customer_id` | One aggregated document per customer |
| Deduplicate webhooks | `provider_event_id` | One document per webhook event |
| CDC row projection | Source primary key | One document per current row |

Do not use event IDs to overwrite entity state if you want to keep history. Conversely, do not use entity IDs to index every event if you want to retain the full event log.

## 4. Index API: Overwriting with a Fixed ID

The Index API creates a document if the ID does not exist, or replaces the entire `_source` if the ID already exists.

### 4.1. PUT with a Deterministic ID

~~~http
PUT products/_doc/SKU-1001
{
  "product_id": "SKU-1001",
  "name": "Wireless Keyboard",
  "price": 1299.5,
  "status": "active"
}
~~~

This is a full document replacement. If the old document had a `description` field that the new payload omits, `description` is removed from the new source.

Repeating the same request yields the same final source. However:
- `_version` increments.
- `_seq_no` changes.
- Replication/indexing work still executes.
- An ingest pipeline can produce different output if it uses non-deterministic data.

The Index API does not have `detect_noop` to compare the old and new sources. If you need to skip writes when the source is unchanged, consider the Update API with `doc` and `detect_noop`.

### 4.2. POST with a Fixed ID

`POST /products/_doc/SKU-1001` can also write to a specific ID. When an ID is specified, the default operation is `index`, meaning it overwrites if the document exists.

Using `PUT` by convention for fixed document IDs makes the intent clearer. Using `POST` does not turn the operation into create-only when an ID is present in the path.

### 4.3. Full Replacement Can Drop Fields

Suppose the existing document is:

~~~json
{
  "product_id": "SKU-1001",
  "name": "Wireless Keyboard",
  "price": 1299.5,
  "description": "Mechanical keyboard",
  "tags": ["wireless", "office"]
}
~~~

The client resends a source missing `description`:

~~~http
PUT products/_doc/SKU-1001
{
  "product_id": "SKU-1001",
  "name": "Wireless Keyboard",
  "price": 1299.5,
  "tags": ["wireless", "office"]
}
~~~

After the operation, `description` is gone. If the producer payload is a full snapshot, this is expected. If the producer sends only partial changes, use the Update API.

### 4.4. When Does the Index API Fit?

- The source sends full entity snapshots.
- A stable document ID exists.
- The payload can be reproducibly rebuilt identically on retries.
- Incrementing version when the source is unchanged is acceptable.
- A strategy exists to prevent older events from overwriting newer state.

## 5. Create API: Create Only If the ID Does Not Exist

The Create API creates a document only when the ID is unused. If the ID already exists, Elasticsearch returns a version conflict.

~~~http
PUT order-events/_create/evt-7d5a9f
{
  "event_id": "evt-7d5a9f",
  "order_id": "ORD-1001",
  "event_type": "payment_confirmed",
  "amount": 1299.5
}
~~~

The request can also use the index endpoint with `op_type=create`:

~~~http
PUT order-events/_doc/evt-7d5a9f?op_type=create
{
  "event_id": "evt-7d5a9f",
  "order_id": "ORD-1001",
  "event_type": "payment_confirmed",
  "amount": 1299.5
}
~~~

### 5.1. Retrying After Create Succeeded with a Lost Response

First attempt:
- Elasticsearch creates the document.
- The response is lost.
- The client retries with the same ID.

Second attempt:
- Elasticsearch returns 409 conflict.
- The document still exists.

The client must classify the conflict:
1. GET the document by ID.
2. Compare `event_id` and payload hash/immutable fields.
3. If it is the same logical event with equivalent content, treat the retry as already processed.
4. If the same ID holds a different payload, route to a dead-letter queue or raise a data contract violation alert.

Do not ignore every HTTP 409. Conflicts can also stem from ID collisions or bad data.

### 5.2. Create Is Not Upsert

Create does not update an existing document. If the goal is to create or update current state, use the Index API with a stable ID or the Update API with `upsert`.

### 5.3. Data Streams and Append-Only Semantics

Data streams are designed for append-only data and require `create` operations when indexing. The Index API does not allow overwriting an existing document in a data stream like a regular index, nor is the Update API used to directly modify existing documents via the data stream name. If business rules require updating/deleting already-written data, verify backing-index management and data stream constraints for your Elasticsearch version; for event logs, it is usually better to write a new correction event rather than mutating history.

## 6. Update API: Updating Part of a Document

The Update API reads the current source, applies a partial document or script, and reindexes the modified document. It fits cases where the producer knows only the fields that changed.

### 6.1. Partial `doc` Assigning Deterministic Values

~~~http
POST products/_update/SKU-1001
{
  "doc": {
    "price": 1299.5,
    "status": "active"
  }
}
~~~

Resending the same `doc` sets those fields to the same values. This is source-idempotent if:
- The payload is unchanged.
- No other pipeline or script introduces side effects.
- No other writer interleaves a newer state.
- Assigned fields are absolute values.

The Update API defaults to `detect_noop: true`. If a partial update does not change the source, the response can return `result=noop` without creating a new document version.

### 6.2. Partial Update vs. Full Replacement

| API | Update mechanism | Fields omitted from payload |
|---|---|---|
| Index API | Replaces entire `_source` | Removed from the new source |
| Update API with `doc` | Merges partial document into existing source | Preserved |
| Update API with `script` | Script decides modifications | Preserved unless removed by script |

To delete a field, use a script that removes it or send an appropriate update structure. Do not assume omitting a field from a partial `doc` deletes it.

### 6.3. `detect_noop`

~~~http
POST products/_update/SKU-1001
{
  "doc": {
    "status": "active"
  },
  "detect_noop": true
}
~~~

`detect_noop` defaults to `true`. Elasticsearch compares the post-update source against the current source; if nothing changed, the result is `noop`.

This optimizes repeated partial updates with identical values. It does not make counter-incrementing or list-appending scripts idempotent.

### 6.4. Upsert

Upsert updates the document if it exists, or creates it from the `upsert` payload if it does not:

~~~http
POST products/_update/SKU-2001
{
  "doc": {
    "price": 49.9,
    "status": "active"
  },
  "upsert": {
    "product_id": "SKU-2001",
    "name": "USB-C Hub",
    "price": 49.9,
    "status": "active"
  }
}
~~~

`doc_as_upsert` uses the `doc` body as the `upsert` document:

~~~http
POST products/_update/SKU-2001
{
  "doc": {
    "product_id": "SKU-2001",
    "name": "USB-C Hub",
    "price": 49.9,
    "status": "active"
  },
  "doc_as_upsert": true
}
~~~

The same payload converges on the same state if the content is deterministic. Note: using ingest pipelines with `doc_as_upsert` is not supported. If a pipeline is needed, design the request/indexing flow accordingly instead of relying on `doc_as_upsert`.

### 6.5. Scripted Updates Can Be Idempotent or Non-Idempotent

Script assigning absolute values:

~~~http
POST products/_update/SKU-1001
{
  "script": {
    "lang": "painless",
    "source": "ctx._source.status = params.status; ctx._source.price = params.price;",
    "params": {
      "status": "active",
      "price": 1299.5
    }
  }
}
~~~

Resending the same params sets `status` and `price` to the same values. This form is easy to retry.

Script incrementing a counter:

~~~http
POST products/_update/SKU-1001
{
  "script": {
    "lang": "painless",
    "source": "ctx._source.view_count += params.delta;",
    "params": {
      "delta": 1
    }
  }
}
~~~

Every execution increments `view_count`. If the client retries after losing the response, the counter increases twice.

Script appending an element:

~~~http
POST products/_update/SKU-1001
{
  "script": {
    "lang": "painless",
    "source": "ctx._source.tags.add(params.tag);",
    "params": {
      "tag": "featured"
    }
  }
}
~~~

Every execution appends an element, even if the tag already exists. This is not idempotent.

### 6.6. Making Appends Conditional

If `tags` has set semantics and should not contain duplicates:

~~~http
POST products/_update/SKU-1001
{
  "script": {
    "lang": "painless",
    "source": "if (ctx._source.tags == null) { ctx._source.tags = []; } if (!ctx._source.tags.contains(params.tag)) { ctx._source.tags.add(params.tag); }",
    "params": {
      "tag": "featured"
    }
  }
}
~~~

The script checks before adding. Resending the same tag does not create duplicates in the document.

However, if two concurrent requests read the same old source, Elasticsearch can encounter a version conflict. Let the Update API handle conflicts or use appropriate concurrency control. Idempotency does not replace concurrent-write control.

## 7. `retry_on_conflict` Is Not Deduplication

The Update API supports `retry_on_conflict` to retry an operation upon version conflict.

~~~http
POST products/_update/SKU-1001?retry_on_conflict=3
{
  "doc": {
    "status": "active"
  }
}
~~~

How it works:
- Two writers read the same version.
- One writer updates first.
- The other writer hits a conflict.
- Elasticsearch retries the update against the new version up to the configured limit.

`retry_on_conflict` resolves internal conflicts during update execution. It does not recognize a new request as a duplicate of an earlier request.

Example:
1. Client sends script `counter += 1`.
2. Elasticsearch updates successfully.
3. The response is lost.
4. Client resends the same request.
5. The new request can increment the counter again.

`retry_on_conflict` does not stop this because from Elasticsearch's perspective, the second request is a brand-new logical request. To deduplicate, use an event ID, source version, or logic checking whether the event was already applied.

## 8. Delete API: Deleting by ID

The Delete API deletes a document by ID:

~~~http
DELETE products/_doc/SKU-1001
~~~

The first call can return `result=deleted`. Resending the same request when the document no longer exists returns 404/`not_found`.

State-wise, both attempts converge on the document not existing. An application can treat `not_found` as the desired state if the intent is "ensure the document is deleted."

### 8.1. Retrying Deletes When Documents Are Recreated

There is a dangerous scenario:

1. Deleting `SKU-1001` succeeds.
2. A new event recreates `SKU-1001`.
3. The old client retries the delete because the first response was lost.
4. The newly created document can be accidentally deleted.

Therefore, deleting by ID is idempotent only if the ID still represents the same entity/generation with no recreation in between. If IDs can be reused, use a version/sequence guard or a business generation ID.

### 8.2. Delete with Optimistic Concurrency

You can use `if_seq_no` and `if_primary_term` to delete only the version that was read:

~~~http
DELETE products/_doc/SKU-1001?if_seq_no=12&if_primary_term=3
~~~

If the document changed since the read, the operation returns a version conflict instead of deleting newer state. The client must re-read and decide whether deletion is still warranted.

### 8.3. Routing Must Be Consistent

If an index uses custom routing, deletes must supply the same routing value used when indexing. Omitting or changing routing can cause Elasticsearch to look on another shard and return `not_found` even though the document exists on its routed shard.

Routing is thus part of the operation's identity. Persist routing alongside event or entity metadata so retries stay accurate.

## 9. Optimistic Concurrency Control with `seq_no` and `primary_term`

Elasticsearch assigns a sequence number to operations on the primary shard. The primary term changes when a primary shard is promoted. The `_seq_no` and `_primary_term` pair lets clients ensure an operation applies only if the document is still at the version the client read.

### 9.1. Reading the Document and Capturing Metadata

~~~http
GET products/_doc/SKU-1001
~~~

Response may include:

~~~json
{
  "_index": "products",
  "_id": "SKU-1001",
  "_version": 7,
  "_seq_no": 12,
  "_primary_term": 3,
  "found": true,
  "_source": {
    "product_id": "SKU-1001",
    "price": 1299.5,
    "status": "active"
  }
}
~~~

### 9.2. Conditional Update

The client passes the exact metadata pair just read:

~~~http
PUT products/_doc/SKU-1001?if_seq_no=12&if_primary_term=3
{
  "product_id": "SKU-1001",
  "price": 1399.5,
  "status": "active"
}
~~~

If no operation changed the document since the read, the update can succeed. If another writer updated it first, Elasticsearch returns a 409 version conflict.

### 9.3. Conditional Delete

~~~http
DELETE products/_doc/SKU-1001?if_seq_no=12&if_primary_term=3
~~~

Deletes the document only if the current version still matches.

### 9.4. What Does OCC Solve?

OCC prevents a stale writer from overwriting newer changes after reading old state. It does not automatically detect duplicate events.

| Issue | Does OCC solve it? | Complementary mechanism |
|---|---|---|
| Writer overwrites newer version with stale source | Yes, when using `seq_no`/`primary_term` | Re-read and merge |
| Two requests update the same version concurrently | One request conflicts | Bounded retry |
| Client resends an already applied event | Not automatically | Event ID / version deduplication |
| Incrementing script reruns after timeout | No | Event ledger or absolute state |
| Older event arrives after newer event | Not unless source version is checked | External versioning |

### 9.5. Handling 409 Properly

When receiving 409:
1. Read the latest document.
2. Identify what changed.
3. Check the current event/version.
4. Recompute the update from the new source.
5. Send the conditional update with the new `seq_no`/`primary_term`.
6. Cap retry attempts and log failures to converge.

Do not retry indefinitely with the same stale payload. Doing so can cause conflict loops and increase cluster load.

## 10. External Versioning for Syncing from a Source Database

When a source database has a monotonically increasing version per row, you can pass that version with the Index API.

Example where the database has product version 42:

~~~http
PUT products/_doc/SKU-1001?version=42&version_type=external
{
  "product_id": "SKU-1001",
  "name": "Wireless Keyboard",
  "price": 1399.5,
  "source_version": 42
}
~~~

With `version_type=external`, Elasticsearch accepts the incoming version only if it is strictly greater than the stored version.

### 10.1. Out-of-Order Events

Suppose:
- Version 41 was emitted first but arrives at Elasticsearch late.
- Version 42 arrives first and is indexed.
- Version 41 arrives later.

Elasticsearch rejects version 41 because the current version is already higher. State does not regress to older data.

### 10.2. Retrying the Same Version

With `version_type=external`, resending the same version conflicts because the version must be strictly greater than the stored version. The client can:
- GET the document.
- Compare `source_version` and payload hash.
- If version and payload are equivalent, treat the operation as completed.
- If the version matches but the payload differs, report a source-data error.

### 10.3. `external_gte`

`version_type=external_gte` accepts a new version greater than or equal to the current version.

~~~http
PUT products/_doc/SKU-1001?version=42&version_type=external_gte
{
  "product_id": "SKU-1001",
  "name": "Wireless Keyboard",
  "price": 1399.5,
  "source_version": 42
}
~~~

This can prevent conflicts when retrying the same version. However, if two different payloads share the same version, the later payload can overwrite the earlier one. Elasticsearch warns that `external_gte` should be used only in tightly controlled scenarios; misuse can cause data loss.

Use `external_gte` only when the source contract guarantees a single version always represents one deterministic state.

### 10.4. External Version vs. OCC

- External versioning enforces ordering using versions supplied by the source system.
- OCC uses `seq_no` and `primary_term` assigned by Elasticsearch.
- External versioning fits CDC sync from a database with row versions.
- OCC fits interactive updates based on documents read from Elasticsearch.

Do not use randomly generated version numbers or non-monotonic timestamps when update ordering must be preserved.

## 11. Bulk API: Per-Item Retries

The Bulk API combines multiple operations in one request to increase throughput. A Bulk request is not an atomic transaction: each item is processed independently.

~~~http
POST products/_bulk
{"index":{"_id":"SKU-1001"}}
{"product_id":"SKU-1001","price":1299.5,"status":"active"}
{"create":{"_id":"evt-1001"}}
{"event_id":"evt-1001","event_type":"product_created"}
{"update":{"_id":"SKU-1002"}}
{"doc":{"status":"active"}}
{"delete":{"_id":"SKU-1003"}}
~~~

The response includes an `errors` field and individual results per item. An overall successful HTTP status does not mean every operation succeeded.

### 11.1. Classifying Results

| Operation | Result | How to handle |
|---|---|---|
| `index` with fixed ID | `created`/`updated` | Retry with same payload if full state replacement is intended |
| `create` with fixed ID | `created` | On retry conflict, verify duplicate |
| `update` assigning absolute values | `updated`/`noop` | Retry with same payload if no side effects exist |
| `update` incrementing script | `updated` | Do not blindly retry after timeout |
| `delete` | `deleted`/`not_found` | Treat `not_found` as done if no new generation exists |
| Any item | 409 conflict | Re-read/reconcile or apply version policy |
| Any item | 429/5xx transient | Backoff, then retry eligible items |

### 11.2. Never Blindly Retry the Whole Batch

Suppose a Bulk request has 100 items:
- 92 items succeeded.
- 5 items hit 429.
- 2 items conflicted.
- 1 item had a mapping error.

If you resend all 100 items:
- The 92 succeeded items get rewritten.
- Update scripts may execute again.
- Create items may return 409.
- The mapping error still fails.

The client should inspect `items` in the response, classify errors, and retry only operations deemed retryable. For non-idempotent operations, reconcile before resending.

### 11.3. Backoff for Transient Errors

For 429 or transient rejections:
- Use exponential backoff.
- Add jitter so workers do not retry simultaneously.
- Cap the number of retries.
- Reduce concurrency or batch size if the cluster is overloaded.
- Track retry counts and dead-letter items.

Do not retry immediately in a tight loop, which worsens cluster overload.

### 11.4. Example Response to Inspect

~~~json
{
  "took": 12,
  "errors": true,
  "items": [
    {
      "index": {
        "_id": "SKU-1001",
        "status": 200,
        "result": "updated"
      }
    },
    {
      "create": {
        "_id": "evt-1001",
        "status": 409,
        "error": {
          "type": "version_conflict_engine_exception"
        }
      }
    },
    {
      "update": {
        "_id": "SKU-1002",
        "status": 429,
        "error": {
          "type": "es_rejected_execution_exception"
        }
      }
    }
  ]
}
~~~

In this example:
- `SKU-1001` was processed.
- `evt-1001` may be a duplicate event; verify it.
- `SKU-1002` was transiently rejected; retry after backoff if the update semantics are safe.

## 12. Update by Query and Delete by Query

These two APIs operate across multiple documents matching a query. They use an initial snapshot and internal versioning to detect documents that change while the request runs.

### 12.1. Update by Query with Absolute Assignment

~~~http
POST products/_update_by_query?conflicts=proceed
{
  "query": {
    "term": {
      "category": "keyboard"
    }
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.catalog_version = params.version; ctx._source.review_required = true;",
    "params": {
      "version": 3
    }
  }
}
~~~

The script assigns fixed `catalog_version` and `review_required` values. Re-running the same operation converges documents to the same values if no other writer changes state.

### 12.2. Incrementing Scripts Are Unsafe to Rerun

~~~http
POST products/_update_by_query
{
  "query": {
    "term": {
      "category": "keyboard"
    }
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.migration_count += 1;"
  }
}
~~~

If the request runs partially and fails, resending the whole request can increment `migration_count` again on documents that already succeeded in earlier batches. Update by query does not roll back completed batches.

Do not use an increment to track a globally retryable migration. Assign a fixed `migration_version` or query only documents not yet marked.

### 12.3. Query Only Unprocessed Documents

~~~http
POST products/_update_by_query?conflicts=proceed
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "keyboard"
          }
        }
      ],
      "must_not": [
        {
          "term": {
            "migration_version": 3
          }
        }
      ]
    }
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.migration_version = params.version;",
    "params": {
      "version": 3
    }
  }
}
~~~

The query excludes documents that already have `migration_version=3`. On rerun, already processed documents are no longer in the result set.

However, if another writer changes `migration_version` or creates new matching documents while the job runs, you still need to evaluate concurrency and run post-migration verification.

### 12.4. `conflicts=proceed` Does Not Mean Every Document Succeeded

Update by query and delete by query default to aborting on version conflicts. With `conflicts=proceed`, the request continues and counts conflicts rather than stopping immediately.

Inspect the response:
- `total`.
- `updated`/`created`/`deleted`.
- `noops`.
- `version_conflicts`.
- `failures`.
- `retries`.
- `timed_out`.

If version conflicts exist, the corresponding documents may not have been updated or deleted. Do not declare a migration complete merely because the request returned 200.

### 12.5. Delete by Query

~~~http
POST products/_delete_by_query?conflicts=proceed
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "deleted"
          }
        },
        {
          "range": {
            "deleted_at": {
              "lt": "2026-01-01T00:00:00Z"
            }
          }
        }
      ]
    }
  }
}
~~~

Delete by query is state-retryable if the query is deterministic and deleted documents no longer match. But if a document is recreated or updated to match the query, a subsequent run can delete the new document. Use a generation/version or explicit business condition when IDs can be reused.

### 12.6. Running Asynchronously and Monitoring Tasks

For large datasets, run with `wait_for_completion=false` and receive a task ID:

~~~http
POST products/_update_by_query?wait_for_completion=false&requests_per_second=500
{
  "query": {
    "term": {
      "status": "pending_review"
    }
  },
  "script": {
    "source": "ctx._source.status = 'reviewed';"
  }
}
~~~

Monitor the task:

~~~http
GET _tasks?detailed=true&actions=*byquery
~~~

You can inspect a specific task, throttle it, or cancel it via the Task API. Cancellation does not roll back completed batches. On resume/retry, ensure the query and script are safe to re-execute.

## 13. Ingest Pipelines Can Break Idempotency

An ingest pipeline runs every time a document is sent through it. A pipeline is safe only when transformations are deterministic or designed for repeated execution.

### 13.1. Deterministic Transformations

Steps that are generally repeatable for identical inputs:
- Converting numeric strings to numbers.
- Normalizing field names.
- Setting a field to a fixed value.
- Parsing an input timestamp with an explicit format and timezone.
- Removing temporary fields.

Example:

~~~json
{
  "set": {
    "field": "source_system",
    "value": "catalog-v1"
  }
}
~~~

Identical inputs produce identical outputs.

### 13.2. Non-Deterministic Values

Example setting a timestamp to ingest time:

~~~json
{
  "set": {
    "field": "ingested_at",
    "value": "{{{_ingest.timestamp}}}"
  }
}
~~~

Each retry can produce a new timestamp. If `ingested_at` is purely "last processed time" metadata, that may be acceptable. If the field is used as a business timestamp or included in a payload hash, it breaks idempotency.

### 13.3. Scripts and Random Values

Pipelines with scripts generating random UUIDs, appending to arrays, or incrementing counters produce different outputs on re-execution. If stable IDs are needed, the producer should supply fixed event IDs or the pipeline must derive them from deterministic inputs.

### 13.4. Rename and Remove on Retry

`rename` can fail if the source field was already moved in an earlier pass or the target already exists. `remove` can fail if the field was already removed and `ignore_missing` is off.

Designing retry-safe pipelines:
- Define the input schema clearly.
- Enable `ignore_missing` only for genuinely optional fields.
- Define target-collision behavior.
- Never mix raw and normalized documents without a schema version.
- Test running the pipeline repeatedly on both raw payloads and normalized outputs.

### 13.5. Deterministic Pipelines and Event Time

If an event carries `occurred_at` generated by the producer, use that value as the business timestamp. `ingested_at` can change per ingest attempt and should be kept separate.

Do not substitute ingest time for event time when deduplication or business ordering is needed.

## 14. Idempotency Design Patterns by Workload

### 14.1. Syncing Entity State from a Database

The source sends a full row snapshot:
- `_id` = source primary key.
- Use the Index API.
- Use external versioning via `row_version` if events can arrive out of order.
- Payload must represent the complete state.
- Retries with the same version/payload must be reconciled on conflict.

This pattern fits CDC projections.

### 14.2. Immutable Event Log

The source emits events:
- `event_id` is generated and persisted durably once.
- `_id = event_id`.
- Use the Create API or `op_type=create`.
- On conflict, verify duplicate payloads.
- Do not mutate old events; corrections are written as new events.

This pattern preserves history and blocks duplicate events by ID.

### 14.3. Counters or Aggregates

Counters are additive and therefore not idempotent if only deltas are sent:
- Never blindly retry an incrementing script after a timeout.
- Store applied `event_id`s or sequences/versions.
- Alternatively, let the source database compute the absolute aggregate and overwrite state using a stable ID.
- Bound the size of any dedup ledger if storing event IDs inside the document.

At high event volumes, storing every `processed_event_ids` entry inside a single document causes unbounded document growth and hot spots. Consider a separate event ledger or projecting from an event log.

### 14.4. Webhook Consumers

- Use the provider event ID as the document ID or dedup key.
- Create the processing record with Create.
- On 409, verify the event is already saved.
- ACK the webhook only after Elasticsearch or a durable outbox confirms.
- Maintain a dead-letter path for matching event IDs with differing payloads.

### 14.5. Search Projections

When Elasticsearch is a read model from a database:
- The database is the source of truth.
- Write domain changes and the outbox entry in the same transaction.
- The outbox publisher delivers events at least once.
- The consumer indexes with deterministic IDs and source versions.
- A reconciliation job compares the database against Elasticsearch.

Elasticsearch does not replace distributed transactions between a database and a broker. The outbox bridges the gap between database commit and event publishing; an idempotent consumer handles duplicate delivery.

## 15. Java and Spring Data Elasticsearch

### 15.1. Java API Client: Indexing with a Stable ID

~~~java
// PSEUDOCODE: verify builders for your Elasticsearch Java API Client version.
IndexRequest<ProductDocument> request = IndexRequest.of(i -> i
    .index("products")
    .id(product.getProductId())
    .document(product)
);

IndexResponse response = client.index(request);
~~~

The ID is taken from a stable business key. Retrying the same product snapshot does not create a new document.

### 15.2. Java API Client: Create-Only Events

~~~java
// PSEUDOCODE: opType/Create builder depends on client version.
IndexRequest<OrderEvent> request = IndexRequest.of(i -> i
    .index("order-events")
    .id(event.getEventId())
    .opType(OpType.Create)
    .document(event)
);

IndexResponse response = client.index(request);
~~~

If the event already exists, handle the version conflict as a duplicate candidate and verify the payload.

### 15.3. Update with Upsert

~~~java
// PSEUDOCODE: typed UpdateRequest builder depends on client version.
UpdateRequest<ProductDocument, ProductDocument> request =
    UpdateRequest.of(u -> u
        .index("products")
        .id(productId)
        .doc(partialProduct)
        .docAsUpsert(true)
    );

client.update(request, ProductDocument.class);
~~~

Use partial documents with absolute values whenever possible. Do not use incrementing scripts if requests can be resent without event deduplication.

### 15.4. Spring Data Elasticsearch

Spring Data Elasticsearch provides repositories and `ElasticsearchOperations`:
- Entities should map `@Id` to a deterministic document ID.
- `save` typically has index/replace semantics for an ID-identified document.
- `UpdateQuery`/`operations.update` fits partial updates where supported by the abstraction.
- For OCC, external versioning, or advanced request options, you may need the Java API Client directly.
- Never allow entity IDs to be randomly generated each time a consumer deserializes the same event.
- Distinguish snapshot `save` from partial `update`; do not accidentally substitute one for the other.

Consumer pseudocode:

~~~java
@Service
public class ProductProjectionConsumer {
    private final ElasticsearchOperations operations;

    public ProductProjectionConsumer(ElasticsearchOperations operations) {
        this.operations = operations;
    }

    public void onProductChanged(ProductChanged event) {
        ProductDocument document = ProductDocument.from(event);
        document.setId(event.productId());
        operations.save(document);
    }
}
~~~

This snippet illustrates the concept. Check `@Id` declarations, mappings, index coordinates, and actual client version behavior. If events carry source versions, add external versioning or OCC via the appropriate API instead of assuming `save` handles event ordering automatically.

### 15.5. ACKing Messages After Writing

A common order:
1. Receive the event.
2. Validate event ID and schema.
3. Write or verify the document in Elasticsearch.
4. Handle duplicate conflicts if any.
5. ACK the message only after confirming the required durable state.
6. On transient errors, do not ACK so the broker retries or routes to a retry topic.

Define explicit handling for timeouts with unknown outcomes: use deterministic IDs and versions so subsequent retries converge safely.

## 16. Lab 1 — Demonstrating Distinct Semantics of Index/Create/Update/Delete

### Step 1 — Create a Lab Index

~~~http
PUT /idempotency-lab
{
  "mappings": {
    "properties": {
      "entity_id": { "type": "keyword" },
      "event_id": { "type": "keyword" },
      "version": { "type": "long" },
      "status": { "type": "keyword" },
      "counter": { "type": "integer" },
      "tags": { "type": "keyword" }
    }
  }
}
~~~

### Step 2 — Send Index API Twice

~~~http
PUT idempotency-lab/_doc/product-1
{
  "entity_id": "product-1",
  "status": "active",
  "counter": 0,
  "tags": ["office"]
}
~~~

Resend the exact request. Compare:
- `_id` and `_source` remain the same.
- `_version` increments.
- `_seq_no` increments.

Conclusion: state replacement is stable, though every write is still a new operation.

### Step 3 — Send Create API Twice

~~~http
PUT idempotency-lab/_create/event-1
{
  "event_id": "event-1",
  "status": "created"
}
~~~

Resend the same request. The second call returns 409 because the ID already exists. GET the document and verify `event_id`/payload.

### Step 4 — Send Partial Update Twice

~~~http
POST idempotency-lab/_update/product-1
{
  "doc": {
    "status": "active"
  }
}
~~~

Resend it. The second call can return `noop` because the source did not change.

### Step 5 — Test Incrementing Script

~~~http
POST idempotency-lab/_update/product-1
{
  "script": {
    "source": "ctx._source.counter += 1;"
  }
}
~~~

Send it twice and observe `counter` incrementing twice. Explain why blind retries are unsafe.

### Step 6 — Test Delete API Twice

~~~http
DELETE idempotency-lab/_doc/product-1
DELETE idempotency-lab/_doc/product-1
~~~

Observe `deleted` on the first call and `not_found` on the second. Explain why a consumer can treat an absent document as a completed state if IDs are never reused.

## 17. Lab 2 — OCC and External Versioning

### Step 1 — Read the Document

~~~http
GET idempotency-lab/_doc/product-2
~~~

If the document does not exist yet, create it first with the Index API. Record `_seq_no` and `_primary_term`.

### Step 2 — Conditional Update

~~~http
PUT idempotency-lab/_doc/product-2?if_seq_no=0&if_primary_term=1
{
  "entity_id": "product-2",
  "status": "active",
  "version": 1
}
~~~

Use the actual `seq_no` and `primary_term` returned by your cluster. Do not copy illustrative numbers if the document has already changed.

### Step 3 — Resend Stale Metadata

Resend the request with the old `seq_no`/`primary_term`. Expect a version conflict because the first operation modified the document.

### Step 4 — Test External Version

~~~http
PUT idempotency-lab/_doc/product-3?version=10&version_type=external
{
  "entity_id": "product-3",
  "version": 10,
  "status": "active"
}
~~~

Send version 9 afterward. Expect a conflict because version 9 is older than version 10.

Resending version 10 with strict `external` will conflict. Read the document to verify the stored state.

### Step 5 — Test `external_gte` in an Isolated Lab Index

~~~http
PUT idempotency-lab/_doc/product-4?version=10&version_type=external_gte
{
  "entity_id": "product-4",
  "version": 10,
  "status": "active"
}
~~~

Resend the exact payload and version. Then try sending a different payload still carrying version 10 and observe the overwrite risk. Do not use `external_gte` unless the source guarantees identical payloads for the same version.

## 18. Lab 3 — Bulk Retries and `update_by_query`

### Step 1 — Send Multi-Operation Bulk Request

~~~http
POST idempotency-lab/_bulk
{"index":{"_id":"product-10"}}
{"entity_id":"product-10","status":"active","counter":0}
{"create":{"_id":"event-10"}}
{"event_id":"event-10","status":"created"}
{"update":{"_id":"product-10"}}
{"doc":{"status":"active"}}
~~~

### Step 2 — Inspect Item-Level Response

Check `errors` and every element in `items`. Record which items succeeded, conflicted, or hit transient errors.

### Step 3 — Retry Selectively

Resend only operations needing retry. For create conflicts, GET the event and compare payloads. For status-assignment updates, resending the same value is safe. Do not replay incrementing scripts without deduplication.

### Step 4 — Update by Query with Assignment

~~~http
POST idempotency-lab/_update_by_query?conflicts=proceed
{
  "query": {
    "term": {
      "status": "active"
    }
  },
  "script": {
    "source": "ctx._source.version = params.version;",
    "params": {
      "version": 2
    }
  }
}
~~~

Re-run it and confirm the source stays at version 2. Inspect `version_conflicts` and `failures` in the response.

### Step 5 — Delete by Query

~~~http
POST idempotency-lab/_delete_by_query?conflicts=proceed
{
  "query": {
    "term": {
      "status": "obsolete"
    }
  }
}
~~~

Re-run the same query. If no new matching documents were created, the second run deletes no previously removed documents.

### Step 6 — Clean Up Lab Index

~~~http
DELETE /idempotency-lab
~~~

Delete only the index you created after confirming no needed data remains.

## 19. Testing Idempotency in Real Systems

Good tests simulate failure windows rather than merely calling an API twice under normal conditions.

### 19.1. Duplicate Delivery

- Send the same event ID multiple times.
- Verify only one event document exists.
- If Create returns 409, verify the payload hash.
- Verify consumer ACK timing.

### 19.2. Lost Response

- Let Elasticsearch receive and process the request.
- Make the client time out or drop the response.
- Retry the same request.
- Verify final state and version behavior.

### 19.3. Concurrent Writers

- Have two workers read the same `seq_no`/`primary_term`.
- Both send conditional updates.
- Verify one request conflicts.
- Conflicted worker re-reads and reconciles.

### 19.4. Out-of-Order Events

- Send version 12 before version 11.
- Verify version 11 does not overwrite state 12.
- Test duplicate version 12 and handle conflict/reconciliation.

### 19.5. Partial Bulk Failure

- Build a batch with a succeeding item, a 429, and a mapping error.
- Verify the client does not retry the whole batch.
- Verify only retryable items are retried.
- Route permanent errors to a dead-letter queue.

### 19.6. Non-Deterministic Pipeline

- Run the same input multiple times through a pipeline using current ingest timestamps.
- Compare outputs.
- Replace with a fixed event timestamp.
- Verify outputs remain stable.

### 19.7. Delete and Entity Recreation

- Delete an entity.
- Create a new generation under the same business key.
- Retry the old delete.
- Verify the new generation is not accidentally deleted when version/generation guards are used.

## 20. Common Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Retries create duplicate documents | POST with auto-generated ID | Use deterministic IDs |
| Create retry returns 409 | Event may already be written | GET and verify event/payload |
| PUT with same payload still increments version | Index API writes a new operation | Use Update API `detect_noop` if no-op writes must be avoided |
| Old fields vanish after retry | Using Index API with partial payload | Use partial Update API |
| Counter doubles | Incrementing script was resent | Event dedup/versioning or absolute state |
| Array has duplicate elements | Append script lacks check | Check `contains` before adding or model as a set |
| Stale writer overwrites newer writer | Missing OCC/version ordering | `seq_no`/`primary_term` or external version |
| 409 ignored improperly | Confusing conflict with duplicate | GET and verify state/payload |
| `retry_on_conflict` fails to block double increment | Client resent a new request after timeout | Deduplicate the logical event |
| Entire bulk batch re-run | Ignoring `errors`/`items` | Retry per item |
| Bulk HTTP 200 yet items missing | Not inspecting item-level statuses | Classify `items` |
| `update_by_query` rerun increments numbers | Non-idempotent script and prior batches committed | Assign fixed version; query only unprocessed docs |
| Delete retry deletes new entity | Business ID was reused | Generation ID or conditional delete |
| Delete returns `not_found` | Document already absent or wrong routing | Verify routing and state |
| Stale event overwrites newer event | No source version check | External versioning |
| `external_gte` writes wrong payload | Two different payloads share same version | Guarantee unique state per version or use strict `external` |
| Pipeline output changes on retry | Using ingest timestamp/random/append | Use deterministic inputs |
| Consumer ACKs too early | ACKing before durable write | ACK after write/verification succeeds |
| Dedup ledger grows unboundedly | Storing every event ID in one document | Separate ledger with retention or version checkpoint |

## 21. Production Checklist

- [ ] Identified whether operations represent entity state or immutable events.
- [ ] Document IDs are stable and generated once per logical operation.
- [ ] Producer retries preserve ID, payload, routing, and version.
- [ ] Index API is used only when payloads are full snapshots.
- [ ] Create API is used for create-only/ID-deduplicated events.
- [ ] Update API uses partial `doc` when modifying only part of `_source`.
- [ ] `detect_noop` behavior is properly understood.
- [ ] Scripts avoid increments/appends without deduplication.
- [ ] Upsert semantics have been verified.
- [ ] OCC uses `seq_no`/`primary_term` for stale-write protection.
- [ ] External versions come from a monotonically increasing source.
- [ ] `external_gte` is used only when identical versions guarantee identical payloads.
- [ ] Delete retries handle `not_found` according to business semantics.
- [ ] Deletes include generation/version guards if IDs can be reused.
- [ ] Bulk clients inspect `errors` and each item.
- [ ] Retries use backoff, jitter, retry limits, and dead-letter handling.
- [ ] `update_by_query`/`delete_by_query` calls are checked for conflicts/failures.
- [ ] Pipeline transformations are deterministic or safe for repeated runs.
- [ ] Consumers ACK only after confirming the operation is durable.
- [ ] Tests cover lost responses, duplicate delivery, out-of-order events, and concurrency.
- [ ] Reconciliation exists between source of truth and Elasticsearch projections.

## 22. Self-Check Questions

1. What formula expresses idempotency?
2. Why does idempotency not equal exactly-once delivery?
3. How does state idempotency differ from operation idempotency?
4. Why is POST with an auto-generated ID dangerous on retry?
5. Does the Index API with a deterministic ID create a new version when `_source` is unchanged?
6. How does the Create API handle duplicate IDs?
7. When Create returns 409, why must you compare payloads?
8. How do Index API and Update API differ regarding fields omitted from the payload?
9. What does `detect_noop` do?
10. Why is the script `counter += 1` not idempotent?
11. What kind of error does `retry_on_conflict` resolve?
12. Why does `retry_on_conflict` not deduplicate client requests?
13. What results can a Delete API retry return?
14. Why can retrying a delete accidentally remove a recreated entity?
15. How do `seq_no` and `primary_term` protect updates?
16. Does OCC prevent duplicate events?
17. How does external versioning handle out-of-order events?
18. What risk does `external_gte` carry?
19. Why must Bulk API retries be performed per item?
20. Does `update_by_query` roll back completed batches?
21. Why does `conflicts=proceed` not mean all documents were processed?
22. How can an ingest timestamp break pipeline idempotency?
23. What gap does the outbox pattern close?
24. When should a consumer ACK a message?
25. Which failure windows should be tested before production?

### Case Study Exercise

An e-commerce system syncs `Product` and `Order` from PostgreSQL to Elasticsearch via Kafka. Producers may deliver events at least once; events can arrive out of order; a Bulk request can partially succeed; clients can time out after the primary shard has written.

Design:

1. Document IDs for `Product` state and `Order` events.
2. Rules for generating stable `event_id`s and payload hashes.
3. Whether to use Index API or Create API for each data type.
4. External versioning using `Product`'s `row_version`.
5. Update API and upserts when partial state updates are needed.
6. OCC for user edits updating documents based on previously read state.
7. Handling for 409 create conflicts and version conflicts.
8. Per-item Bulk retries with exponential backoff.
9. Deduplication for counter-increment or history-append events.
10. Delete semantics when a `Product` is deleted and later recreated.
11. Outbox, ACK timing, retry topics, and dead-letter queues.
12. A reconciliation job to detect projection drift from the source.

Explain why deterministic IDs, external versioning, and OCC solve three distinct problems, and design tests proving that resending the same event never corrupts final state.

## 23. References

- [Index API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-index) — writing or replacing documents, document IDs, `op_type`, and external versioning.
- [Create API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-create) — create-only semantics and handling existing IDs.
- [Update API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/update-document) — partial updates, `detect_noop`, upserts, and scripted updates.
- [Delete API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete) — deleting documents by ID.
- [Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control) — `seq_no`, `primary_term`, and conditional writes.
- [Bulk API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk) — bulk operations, versioning, and item-level responses.
- [Update by query](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update-by-query) — version conflicts, retries, slicing, and task execution.
- [Delete by query](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete-by-query) — snapshot semantics, conflict handling, and partial success.
- [Update by query examples](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/update-by-query-api) — scripted updates, noops, task monitoring, and cancellation.

**Completion criteria:** The learner distinguishes state idempotency from exactly-once effects; chooses proper document IDs and Index/Create/Update/Delete semantics; designs retry-safe partial updates and scripts; uses OCC or external versioning to protect write order; handles Bulk API responses item-by-item; controls `update_by_query`/`delete_by_query` and ingest pipelines; and builds Java/Spring consumers with clear deduplication, ACK timing, backoff, dead-letter handling, and reconciliation.
