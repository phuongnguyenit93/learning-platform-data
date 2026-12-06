# Bulk Indexing and Checking Per-Document Errors

## Learning Objectives

After this lesson, you will be able to:

- Explain why **bulk indexing** cuts network round trips yet **does not turn multiple documents into an atomic transaction**.
- Construct valid **NDJSON** for the Bulk API (`index`, `create`, `update`, `delete`), distinguishing action metadata lines from payload bodies.
- Read **HTTP status**, the `errors` flag, the `items` array, `status`, `error.type`, and `error.reason` for **each individual operation**.
- Classify outcomes into **success**, **business-level conflict**, **non-retryable data error**, **transient retryable failure**, and **unknown outcome**.
- Write Java code using **Elasticsearch Java API Client** or HTTP to send bulks while preserving exact correlation between input commands and per-item results.
- Build **bounded retry queues, exponential backoff with jitter, dead-letter queues (DLQs), checkpoints**, and reconciliation so no events are lost.
- Distinguish **idempotency**, deterministic `_id`, event ordering, optimistic concurrency/versions, soft deletes, and stale resurrection risks.
- Choose batch sizes by operation count, byte size, flush interval, concurrency, memory, and cluster health; verify **refresh/near-real-time visibility**.
- Design integration and fault-injection tests and monitor search pipelines synced from MongoDB, Redis, Cassandra, or Neo4j.

## 1. Problem Statement: 1 Request Succeeded, 3 Documents Failed

Module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** examines Java access across NoSQL models: document (MongoDB), key-value (Redis), wide-column (Cassandra), and graph (Neo4j), evaluating indexes, consistency, transactions, scaling, and failures. In the **Search Stores** chapter, data is often normalized and projected into a search system like **Elasticsearch** or **OpenSearch** for full-text search, filtering, ranking, and aggregations.

Suppose a commerce platform stores product records in MongoDB and indexes them into Elasticsearch:

~~~text
MongoDB (authoritative source)
    |
    | ProductCreated / ProductUpdated / ProductDeleted
    v
Outbox or CDC -> Message broker -> Java indexer
                                        |
                                        v
                                  Bulk API
                                        |
                         +--------------+--------------+
                         |              |              |
                         v              v              v
                      Product A      Product B       Product C
                      status 201     status 400      status 429
                      succeeded      mapping error   transient overload
~~~

The search API can return **HTTP 200** for the bulk request while reporting **one or more failed items** inside the payload. If Java sees HTTP 200 and commits the Kafka offset or marks the whole batch complete, Products B and C **vanish from the search index** with no recovery path.

> **Core principle:** a bulk request is a **transport unit**, while **the unit of success tracking and retry must be each individual operation/document**. Batch HTTP status never substitutes for per-item status.

### 1.1. Three Data Layers and Three Responsibilities

| Component | Example | Responsibility |
| --- | --- | --- |
| Source of truth | MongoDB `Products`, Cassandra device state, Neo4j graph | Authoritative content and valid versions |
| Search projection | `products-v3` in Elasticsearch/OpenSearch | Fast queries and ranking; may lag |
| Indexer/reconciliation pipeline | Java bulk worker + queues + DLQ | Converge projection, observe, and repair errors |

Here, lagging search results **never prove** the source record does not exist. When a workflow needs instantaneous verification of payment, permissions, or device state, query the authoritative source under its consistency contract.

### 1.2. Example Requirement

~~~text
Source events:
  e-101  product p-01 version 7 -> ACTIVE
  e-102  product p-02 version 3 -> ACTIVE
  e-103  product p-03 version 12 -> DISABLED

Java Bulk Indexer:
  sends 3 operations
  receives 1 HTTP response
  must determine individual outcomes for e-101/e-102/e-103
~~~

A correct consumer cannot simply retry everything blindly, as succeeded operations might re-apply or versions could reorder between attempts.

## 2. What the Bulk API Is—and Is Not

### 2.1. Batching Operations to Reduce Overhead

The Bulk API sends multiple data mutations in one HTTP call instead of:

~~~text
POST /products/_doc/p-01    -> one round trip
POST /products/_doc/p-02    -> one round trip
POST /products/_doc/p-03    -> one round trip
...
~~~

sending:

~~~http
POST /_bulk
Content-Type: application/x-ndjson

<sequence of action lines and source lines>
~~~

Bulk cuts connection, HTTP, and serialization overhead and leverages server-side batching for high-throughput writes.

### 2.2. No All-or-Nothing Batch Atomicity

Within a single bulk request:

- Index A can succeed.
- Create B can fail mapping validation.
- Update C can fail with missing document.
- Index D can be rejected due to shard overload.
- Delete E can be accepted.

The engine **does not roll back the batch** because B or C failed. Individual outcomes return inside `items`. If the HTTP call fails before receiving a body (dropped connection or timeout), the client **does not know which items applied**, requiring idempotency and reconciliation.

### 2.3. Bulk vs. Source-Database Transactions

A MongoDB transaction can commit a product update and an outbox event atomically at the source. That **does not** merge the subsequent Bulk call into the same transaction. Similarly:

- Cassandra LWTs protect only Cassandra conditional writes.
- Redis Lua scripts are atomic inside Redis, never synchronizing Elasticsearch.
- Neo4j managed transactions may retry callbacks; never invoke Bulk API inside a transaction callback expecting rollback.

Choosing **at-least-once delivery + idempotent projection + reconciliation** is far more reliable operationally than pretending cross-store transactions exist.

### 2.4. Elasticsearch vs. OpenSearch

Both engines share Bulk API conventions around **NDJSON, actions, `items`, and `errors`**, though versions, distributions, Java clients, data streams, quotas, security plugins, mappings, and flags vary. This lesson covers the **shared wire protocol** and uses **Elasticsearch Java API Client** in typed Java sections; never swap Java clients across engines without verifying version compatibility.

## 3. NDJSON: Exact Formatting Matters More Than Pretty JSON

### 3.1. An Action Takes One or Two Lines

The Bulk API requires **newline-delimited JSON (NDJSON)**: each line is one self-contained JSON object separated by an actual newline character.

~~~text
{ "index":  { "_index": "products-v3", "_id": "shop-a|p-01" } }
{ "tenantId": "shop-a", "productId": "p-01", "name": "Bơm công nghiệp", "version": 7 }
{ "create": { "_index": "products-v3", "_id": "shop-a|p-02" } }
{ "tenantId": "shop-a", "productId": "p-02", "name": "Van khóa", "version": 1 }
{ "delete": { "_index": "products-v3", "_id": "shop-a|p-03" } }
{ "update": { "_index": "products-v3", "_id": "shop-a|p-04" } }
{ "doc": { "status": "ACTIVE" } }
~~~

Rules:

- `index` and `create` use **metadata line + document source line**.
- `update` uses **metadata line + update body line** (`doc`, `script`, `upsert` per semantics).
- `delete` uses **metadata line only**.
- Every line must be valid single-line JSON; never pretty-print a document across multiple lines.
- **The final line must end with a trailing newline**, even when the last operation is `delete`.
- Set `Content-Type: application/x-ndjson` per server protocol.

### 3.2. Line Count Does Not Equal Operation Count

Above: **4 operations**, **7 NDJSON lines**. If Java splits batches by line count or mispairs actions and bodies, operations corrupt or fail parsing.

Maintain a clean command structure:

~~~text
Operation envelope:
  action (index/create/update/delete)
  target index/alias
  document ID
  optional routing/version/seq_no/primary_term
  optional source/update body
  stable Java-side event/operation ID
~~~

Java's `eventId` is usually not the document `_id`. One product receives many events over time, all targeting the same `_id="shop-a|p-01"`.

### 3.3. cURL Example in an Isolated Lab Environment

Create an `.ndjson` file **in an isolated test environment**:

~~~text
{"index":{"_index":"products-v3","_id":"shop-a|p-01"}}
{"tenantId":"shop-a","productId":"p-01","name":"Bơm công nghiệp","version":7}
{"index":{"_index":"products-v3","_id":"shop-a|p-02"}}
{"tenantId":"shop-a","productId":"p-02","name":"Van khóa","version":1}
~~~

Send (URI, TLS, and credentials configured for the environment):

~~~bash
curl -sS -X POST "https://search.example.test/_bulk?refresh=false" \
  -H "Content-Type: application/x-ndjson" \
  -H "Authorization: ApiKey ${SEARCH_API_KEY}" \
  --data-binary "@products.ndjson"
~~~

`--data-binary` preserves newlines intact; `-d` strips newlines and breaks NDJSON. Never run examples against production endpoints without explicit authorization and test indexes. Never leak API keys into logs or shell history.

### 3.4. Common Formatting Mistakes

| Mistake | Consequence |
| --- | --- |
| Missing trailing newline | Bulk request fails to parse |
| Pretty-printing a document across lines | Parser interprets body lines as new actions |
| Adding a source line after `delete` | Subsequent actions misalign |
| `update` without a body line | Parse/validation error |
| Manual string concatenation for JSON escaping | Breaks Vietnamese text, quotes, and embedded newlines |
| Mixing user-supplied `_index` values | Risk of writing to wrong indexes/tenants |
| Oversized request | HTTP 413 or memory/network pressure |
| Too many concurrent bulk requests | Queue/shard write pressure and HTTP 429 |

In Java, use official client serializers or a proper JSON serializer per line joined with `\n`.

## 4. Bulk Actions and Re-Delivery Semantics

### 4.1. Action Matrix

| Action | Meaning | On Repeated Identical Request |
| --- | --- | --- |
| `index` | Create or **replace entire document** at `_id` | Rewrites same source, yet timestamp/version may change; stale events can overwrite newer |
| `create` | Create only if `_id` does not exist | Replay returns **409 conflict** once created |
| `update` | Partial update, script, or upsert | Arithmetic scripts execute twice—non-idempotent |
| `delete` | Remove document by `_id` | Second delete returns **404 `not_found`**; check business contract |

These describe **search index document behavior**, not proof of exactly-once event processing. Retrying `index` with a deterministic `_id` prevents creating **two documents under two IDs**; it **never stops an older event from overwriting a newer one**.

### 4.2. `index` Can Overwrite a Newer Version

~~~text
Event v8: product p-01 name="Mẫu mới"
Event v7: product p-01 name="Mẫu cũ"

If v8 indexes first and v7 arrives afterward:
  same _id, plain index -> v7 overwrites v8.
~~~

To protect business ordering, combine:

1. A reliable monotonically increasing source sequence/version.
2. **Version-aware indexing** per API support, or per-aggregate serialization.
3. Consumer detection and verified skipping of stale events.
4. Reconciliation from the source of truth to fix drift.

Never use arbitrary wall-clock timestamps from multiple producers as the canonical version.

### 4.3. `create` and 409 Conflicts

~~~text
{"create":{"_index":"products-v3","_id":"shop-a|p-01"}}
{"name":"Bơm công nghiệp"}
~~~

If `_id` already exists, the item returns status **409** with `version_conflict_engine_exception`. For "create-once" events, distinguish two cases:

- **Replay of the exact same operation/payload:** duplicate may be acceptable after reconciling ID/fingerprint/source.
- **Two distinct operations colliding on the same ID:** real conflict requiring investigation or key fixes.

**Never treat every 409 as success** without checking event ID, payload, and version.

### 4.4. `update` Scripts Can Double-Apply Side Effects

~~~text
{"update":{"_index":"products-v3","_id":"shop-a|p-01"}}
{"script":{"source":"ctx._source.views += params.delta","params":{"delta":1}}}
~~~

If retried after an ambiguous timeout post-commit, `views` increments twice. Use operation IDs/deduplication at the source; never rely on the search index as the sole authority for exact counters under replay.

`retry_on_conflict` on `update` handles **server-side optimistic concurrency races**, **not** duplicate business deliveries after network timeouts.

### 4.5. `delete` and Resurrection Risk

~~~text
T1: ProductDeleted(p-01, version=10) -> document deleted.
T2: ProductUpdated(p-01, version=9) arrives late.
T3: plain index re-creates p-01 -> document reappears!
~~~

Prevent stale resurrection using **logical tombstones/generations** in the projection pipeline, version-aware writes, and event ordering; remember internal search-engine deletion version tombstones have bounded retention. Never assume external versioning on physical deletes blocks ancient replays forever.

### 4.6. Data Streams Follow Different Rules

For Elasticsearch **data streams**, Bulk API writes directly into the stream normally allow only **`create`**; updating or deleting existing records targets concrete backing indexes per supported version rules. Never copy mutable product `index`/`update` bulk logic onto a log data stream unchanged.

## 5. Responses: Checking HTTP 200 Alone Is Insufficient

### 5.1. Sample Response with Partial Failure

~~~json
{
  "took": 31,
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "products-v3",
        "_id": "shop-a|p-01",
        "status": 201,
        "result": "created"
      }
    },
    {
      "index": {
        "_index": "products-v3",
        "_id": "shop-a|p-02",
        "status": 400,
        "error": {
          "type": "mapper_parsing_exception",
          "reason": "failed to parse field [price]"
        }
      }
    },
    {
      "index": {
        "_index": "products-v3",
        "_id": "shop-a|p-03",
        "status": 429,
        "error": {
          "type": "es_rejected_execution_exception",
          "reason": "rejected execution of indexing operation"
        }
      }
    }
  ]
}
~~~

This is an **illustrative response**; exact exception names and fields vary by Elasticsearch/OpenSearch release.

Outcomes:

- `p-01`: succeeded.
- `p-02`: content/mapping error; retrying the same payload will not cure it.
- `p-03`: overloaded/queued; eligible for budgeted backoff retry.
- **HTTP 200 + `errors: true`** is completely normal and critical to handle.

### 5.2. Field Meanings

| Location | Meaning |
| --- | --- |
| HTTP status | Status of the **entire HTTP request at transport level** |
| `took` | Server-reported execution time (excludes full queue/network/client time) |
| `errors` | Whether at least one bulk item failed |
| `items[i]` | Outcome of the **i-th operation**, matching input order |
| `items[i].index/create/update/delete` | Action type processed |
| `status` inside item | Operation-specific HTTP-style status code |
| `result` | e.g., `created`, `updated`, `deleted`, `noop`, `not_found` depending on action |
| `_id`, `_index` | Document ID and target index processed |
| `error.type`, `error.reason` | Error classification and diagnostics to drive recovery |

Note that `result=noop` can be valid for `update`, while `delete` `not_found` returns a 404 status. **Acceptance** depends on your domain contract, not just field names.

### 5.3. Positional Correlation Between `items` and Inputs

The Bulk API returns **operation results** in the exact order actions were sent. If input was:

~~~text
Index 0 -> operationId e-101 -> p-01
Index 1 -> operationId e-102 -> p-02
Index 2 -> operationId e-103 -> p-03
~~~

then:

~~~text
items[0] -> e-101
items[1] -> e-102
items[2] -> e-103
~~~

Keep an **immutable ordered list** of `OperationEnvelope`s when building the request. Assert `items.size() == operations.size()` before zipping. Never correlate solely by `_id`, because **one batch can hold multiple operations for the same `_id`** representing different events.

### 5.4. `errors=false` Does Not Mean Immediately Searchable

Bulk ACKs confirm write processing, yet documents **may not appear in `_search`** until near-real-time refresh completes. Section 14 separates **write acknowledgment** from **search visibility**. Never retry a succeeded bulk write merely because an immediate search missed it without checking refresh/consistency.

### 5.5. Two High-Level Processing Branches

~~~mermaid
flowchart TB
    A[Java sends batch] --> B{Valid HTTP response body received?}
    B -->|No| U[Unknown/whole-request failure; classify and reconcile]
    B -->|Yes| C{Did server process bulk request?}
    C -->|No: request-level 4xx/5xx| R[Handle request-level error; do not read items blindly]
    C -->|Yes| D[Inspect errors flag and all items]
    D --> E[Zip items positionally with OperationEnvelopes]
    E --> F[Success -> mark processed]
    E --> G[Permanent failure -> quarantine or DLQ]
    E --> H[Retryable -> bounded subset retry]
    E --> I[Conflict -> version/fingerprint reconciliation]
~~~

**Never assume all items succeeded merely because an HTTP response arrived.**

## 6. Classifying Each Item by Status and Error

### 6.1. Operational Handling Matrix

| Item Status / Signal | Common Cause | Default Action |
| --- | --- | --- |
| `200`, `201` success on `index/create/update` | Write applied | Mark success; never retry |
| `200` with `result=noop` | Update made no changes | Success if domain permits |
| `200` delete success | Deletion applied | Success |
| `404` on `update` | Missing doc; out-of-order event or uninitialized state | Check source and upsert/order policy; do not retry forever |
| `404` on `delete` | Document already absent | Desired-state success if idempotent delete; document contract |
| `400` mapper/validation | Type mismatch, mapping/ingest-pipeline rejection | Quarantine/DLQ; fix data/schema before replay |
| `401`/`403` at request or item level | AuthN/AuthZ error | Halt/alert; never backoff forever |
| `409` version conflict / duplicate create | Failed OCC or uniqueness check | Reconcile version/fingerprint; never treat all 409s as transient |
| `413` whole HTTP request | Payload exceeds server limit | Split batch by bytes keeping operation IDs |
| `429` | Queue/indexing overload/rejection | Retry **failed items only** with backoff + jitter; reduce concurrency |
| `502`/`503`/`504` or transient `5xx` | Node/shard/network glitch | Bounded retry if safe; weigh unknown outcomes |
| HTTP timeout / connection lost, no body | Uncertain which items applied | Use stable IDs/versions, replay-safe retry, or reconcile |

This is a **policy framework**, not a rigid table covering every engine extension. Inspect `error.type`, `caused_by`, scrubbed reasons, and cluster health.

### 6.2. `400` Needs a Root Fix, Not More Retries

Mapping:

~~~json
{
  "properties": {
    "priceMinor": { "type": "long" },
    "createdAt": { "type": "date" },
    "tags": { "type": "keyword" }
  }
}
~~~

Bad document:

~~~json
{
  "productId": "p-02",
  "priceMinor": "không xác định",
  "createdAt": "ngày hôm qua"
}
~~~

If mapping/ingest cannot parse it, resending the identical payload ten thousand times creates a **poison message loop** wasting capacity. Instead:

1. Capture error code/type, operation ID, source reference, and schema version.
2. Route the document to quarantine/DLQ.
3. Alert producer or transformer owners.
4. Fix data at the source or transformer and **replay under control**.

Avoid opening production mappings to `dynamic=true` to mask dirty inputs—that risks mapping explosion, type collisions, and degraded queries.

### 6.3. `429` Requires Shedding Load, Not Amplifying It

Suppose a batch returns:

~~~text
1000 items:
  860 success
  140 status=429
~~~

The consumer must **mark 860 succeeded and enqueue only the 140 failed items for retry**. Resending all 1,000 wastes bandwidth and risks overwriting newer writes with the already-succeeded 860.

Retry delay formula:

\[
\text{delay}_n = \min(\text{maxDelay}, \text{base} \cdot 2^n)
\]

Add **jitter** and enforce an overall **retry budget/deadline**. When rejections climb, decrease in-flight bulks and batch size—creating backpressure—rather than adding workers to "power through."

### 6.4. `409` Is a Decision Signal, Not a Default Retry

Three distinct cases:

1. `create` hits duplicate ID with identical event ID/payload: likely already applied; **reconcile** and mark valid duplicate.
2. `create` hits existing ID with different payload/tenant: **real data conflict**.
3. `index`/`delete` using `if_seq_no`/`if_primary_term` or external version hits a stale version: **skipping the stale event** may be the exact right action rather than forcing an overwrite.

**Never bump `_version`, strip OCC, or mint a new random `_id`** merely to turn a 409 into a 201.

### 6.5. Whole-Request Failures Differ from Per-Item Failures

HTTP 413, auth failures, invalid NDJSON syntax, or gateway errors may return **no `items` array**. Never run positional `items[i]` zipping against an arbitrary error body.

Examples:

~~~text
HTTP 413: batch too large
  -> split batch by bytes, keeping operation IDs

HTTP 400: NDJSON parse_error
  -> fail builder/schema check; do not endlessly retry malformed payload

HTTP timeout/transport failure:
  -> unknown outcome; inspect source/version or run replay-safe retry
~~~

### 6.6. Domain-Level Retry Policies

Model outcomes explicitly:

~~~java
enum Disposition {
    SUCCESS,
    RETRYABLE,
    CONFLICT_RECONCILE,
    PERMANENT_FAILURE,
    UNKNOWN
}
~~~

These are **indexer workflow states**, not 1:1 HTTP status codes. A `404 delete` can map to `SUCCESS` if desired state is "document absent," whereas a `404 update` typically reads the source rather than mapping to `SUCCESS`.

## 7. Designing `OperationEnvelope` to Preserve Correlation

### 7.1. Store More Than Raw Document JSON

A practical envelope:

~~~java
record IndexCommand(
        String eventId,
        String tenantId,
        String documentId,
        String targetAlias,
        long sourceVersion,
        String operationType,
        String payloadHash,
        String jsonSource) {}
~~~

`sourceVersion` must come from an **authoritative monotonic source** (transaction counter, aggregate sequence, or key-ordered offset). Never use local indexer timestamps assuming global ordering across consumers.

`targetAlias` must come from trusted server config and tenant rules—never from untrusted client inputs.

### 7.2. Preserve Positional Metadata Across the Batch

~~~text
batch:
  0 -> (event=e-101, id=shop-a|p-01, version=7)
  1 -> (event=e-102, id=shop-a|p-02, version=3)
  2 -> (event=e-103, id=shop-a|p-03, version=12)

response.items:
  0 -> index status=201
  1 -> index status=400
  2 -> index status=429
~~~

Java zips results positionally against the **immutable submitted list**. If response item count mismatches or action/ID mismatches occur, treat it as a **protocol/correlation failure**, fail closed, and reconcile—never guess item alignments.

### 7.3. Why Keying Results by `_id` Fails

~~~text
Operation 0: index p-01 version=7
Operation 1: index p-01 version=8
~~~

Two operations share `_id` while representing **two distinct events**. A `Map<_id, status>` overwrites one outcome. Even though coalescing or serializing per document is often wise, always correlate outcomes by **positional index / `eventId`**, never `_id` alone.

### 7.4. Safe Logging

Log:

~~~text
eventId=e-102
targetAlias=products-write
operation=index
status=400
errorType=mapper_parsing_exception
schemaVersion=3
batchId=b-117
attempt=1
~~~

Never log raw `_source` containing emails, addresses, phone numbers, tokens, or sensitive payment values; note that `error.reason` can occasionally echo offending field values. Scrub and truncate strings before logging or emitting metrics.

## 8. Java: Bulk Indexing with the Elasticsearch Java API Client

### 8.1. Example Scope

This section uses **`co.elastic.clients.elasticsearch.*`** from the modern Elasticsearch Java API Client. It is **not** OpenSearch Java client code; classes and signatures differ. Verify **server/client version compatibility** and BOMs in your project.

Assume `ElasticsearchClient` is configured once as a long-lived bean with TLS and auth/API key—never open a new client or connection pool per batch.

### 8.2. DTOs, Immutable Input, and `BulkRequest`

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.BulkRequest;
import co.elastic.clients.elasticsearch.core.BulkResponse;
import co.elastic.clients.elasticsearch.core.bulk.BulkResponseItem;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record ProductSearchDoc(
        String tenantId,
        String productId,
        String name,
        long version) {}

record BulkInput(
        String eventId,
        String documentId,
        ProductSearchDoc document) {}

record BulkItemOutcome(
        BulkInput input,
        int status,
        String errorType,
        String errorReason) {
    boolean success() {
        return status >= 200 && status < 300;
    }
}

final class ProductBulkRepository {
    private final ElasticsearchClient client;
    private final String writeAlias;

    ProductBulkRepository(
            ElasticsearchClient client, String writeAlias) {
        this.client = Objects.requireNonNull(client);
        this.writeAlias = Objects.requireNonNull(writeAlias);
    }

    List<BulkItemOutcome> indexBatch(
            List<BulkInput> input) throws IOException {
        if (input == null || input.isEmpty()) {
            return List.of();
        }

        List<BulkInput> submitted = List.copyOf(input);
        BulkRequest.Builder builder = new BulkRequest.Builder();

        for (BulkInput command : submitted) {
            Objects.requireNonNull(command);
            Objects.requireNonNull(command.document());
            builder.operations(op -> op.index(idx -> idx
                .index(writeAlias)
                .id(command.documentId())
                .document(command.document())));
        }

        BulkResponse response = client.bulk(builder.build());
        if (response.items().size() != submitted.size()) {
            throw new IllegalStateException(
                "Bulk response has unexpected item count");
        }

        List<BulkItemOutcome> outcomes = new ArrayList<>();
        for (int i = 0; i < submitted.size(); i++) {
            BulkResponseItem item = response.items().get(i);
            String type = item.error() == null
                    ? null : item.error().type();
            String reason = item.error() == null
                    ? null : item.error().reason();

            if (!Objects.equals(
                    item.id(), submitted.get(i).documentId())) {
                throw new IllegalStateException(
                    "Bulk response item ID mismatch");
            }

            outcomes.add(new BulkItemOutcome(
                submitted.get(i), item.status(), type, reason));
        }
        return List.copyOf(outcomes);
    }
}
~~~

**Assumptions and limits:**

1. Synchronous demo for a **single bounded batch**, omitting full retry, checkpointing, byte caps, and version-aware ordering.
2. `response.items()` is inspected for **every input**, regardless of `response.errors()`. Callers must classify 4xx/5xx items; this code **never assumes batch success**.
3. If `client.bulk(...)` throws or returns malformed data, **no reliable item list exists**; handle whole-request failure/unknown outcome higher up.
4. `index` uses a deterministic `_id`, yet **does not guard against stale overwrites yet**. Section 12 adds versioning.
5. `ProductSearchDoc` serializes via the client's JSON mapper; verify serialization on custom mappers or library versions.
6. Never build a batch of millions of items in memory; chunk upstream first.

### 8.3. Checking `errors` and Grouping Items

The API exposes:

~~~java
BulkResponse response = client.bulk(request);

if (response.errors()) {
    for (BulkResponseItem item : response.items()) {
        if (item.error() != null) {
            // Record failed item; do not blindly retry everything.
        }
    }
}
~~~

`errors` gives a quick flag, yet production workers need **per-input correlation**, including successes, to checkpoint and ACK accurately.

### 8.4. HTTP 2xx on an Item Still Does Not Prove Business Accuracy

An `index` at version 7 returns 200 even if it just overwrote version 8 when ordering guards are missing:

~~~text
transport success     != projection latest version
document write ack    != immediately searchable
one bulk succeeded    != source of truth synced in all read models
~~~

Enforce **version-aware indexing and reconciliation** instead of treating `success()` here as end-to-end pipeline correctness.

## 9. `BulkIngester`: Automatic Batching and Concurrency Limits

### 9.1. When to Use the Helper

Elasticsearch Java API Client provides `BulkIngester` to:

- Buffer up to a max operation count before flushing.
- Buffer up to a max byte threshold when configured.
- Flush on a time interval when configured.
- Cap concurrent in-flight bulk requests.
- Trigger `beforeBulk`/`afterBulk` listener callbacks.
- Attach a per-item **context** for error correlation.

This is far cleaner than calling `client.bulk()` on every single message.

### 9.2. Listener Example Keyed by Event ID

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._helpers.bulk.BulkIngester;
import co.elastic.clients.elasticsearch._helpers.bulk.BulkListener;
import co.elastic.clients.elasticsearch.core.BulkRequest;
import co.elastic.clients.elasticsearch.core.BulkResponse;
import co.elastic.clients.elasticsearch.core.bulk.BulkResponseItem;
import java.util.List;
import java.util.concurrent.TimeUnit;

BulkListener<String> listener = new BulkListener<>() {
    @Override
    public void beforeBulk(
            long executionId,
            BulkRequest request,
            List<String> contexts) {
        // contexts[i] corresponds to the i-th operation.
    }

    @Override
    public void afterBulk(
            long executionId,
            BulkRequest request,
            List<String> contexts,
            BulkResponse response) {
        if (response.items().size() != contexts.size()) {
            throw new IllegalStateException(
                "Unexpected number of bulk result items");
        }
        for (int i = 0; i < contexts.size(); i++) {
            BulkResponseItem item = response.items().get(i);
            recordResultForCoordinator(
                contexts.get(i), item.status(), item.error());
        }
    }

    @Override
    public void afterBulk(
            long executionId,
            BulkRequest request,
            List<String> contexts,
            Throwable failure) {
        for (String eventId : contexts) {
            recordUnknownOutcome(eventId, failure);
        }
    }
};

BulkIngester<String> ingester = BulkIngester.of(b -> b
    .client(client)
    .maxOperations(500)
    .flushInterval(1, TimeUnit.SECONDS)
    .listener(listener));
~~~

`recordResultForCoordinator` and `recordUnknownOutcome` are **methods you implement**, not built-ins. Listeners must avoid blocking I/O and hand off outcomes to a durable coordinator/queue; a callback that merely logs **does not** provide reliable retries.

Exact `BulkIngester` builder options (byte limits, concurrency defaults) vary by client version; verify against your release.

### 9.3. Adding Operations with Context

~~~java
ingester.add(op -> op.index(idx -> idx
        .index("products-write")
        .id("shop-a|p-01")
        .document(new ProductSearchDoc(
                "shop-a", "p-01", "Bơm", 7))),
        "event-e-101");
~~~

`"event-e-101"` is correlation context; it is not written into `_source` unless explicitly included in the document.

### 9.4. Shutdown and Flush Guarantees

~~~java
ingester.close();
~~~

Closing flushes/awaits buffered operations per library contract. However:

- It **does not turn** failed response items into successes.
- It provides no durability if the JVM crashes while items sit in RAM.
- It does not replace source-event offset checkpoints.
- It never forms an atomic commit between Kafka and Elasticsearch.

Listeners and coordinators must track every item as succeeded, permanently failed, retryable, or unknown before advancing source checkpoints.

### 9.5. When to Build a Custom Batch Coordinator

Build a dedicated coordinator when you need tight control over:

- Strict per-document version ordering.
- Per-Kafka-partition offset tracking without skipping unresolved gaps.
- Durable retry queues and DLQs.
- Per-tenant/per-index quota batching.
- Per-operation deadlines and audit trails.
- Dynamic backpressure tied to cluster load.

You may still use `BulkIngester` as the transport layer underneath a custom state/retry coordinator.

## 10. Subset Retries and Failure Budgets

### 10.1. Never Retry the Whole Batch on Partial Failure

Suppose:

~~~text
Bulk #117 (10 operations):
  0 success
  1 success
  2 mapping error 400
  3 success
  4 overloaded 429
  5 success
  6 version conflict 409
  7 success
  8 overloaded 429
  9 success
~~~

Handling:

~~~text
0,1,3,5,7,9 -> mark success
2           -> DLQ/quarantine + schema/source alert
6           -> compare source version/fingerprint, resolve
4,8         -> retry queue; backoff with jitter
~~~

Only once every event reaches an **explicit policy outcome** (succeeded, resolved conflict, durable quarantine, or persisted retry) may source checkpoints advance. Routing to a DLQ can unblock a stream when allowed, provided **ownership and remediation of failed data remain intact**.

### 10.2. Pure Error Classification Function

~~~java
enum Disposition {
    SUCCESS,
    RETRYABLE,
    CONFLICT,
    PERMANENT
}

final class BulkErrorClassifier {
    static Disposition classify(
            String action, int status, String errorType) {
        if (status >= 200 && status < 300) {
            return Disposition.SUCCESS;
        }
        if (status == 404 && "delete".equals(action)) {
            // Valid only when contract is desired state: doc absent.
            return Disposition.SUCCESS;
        }
        if (status == 409) {
            return Disposition.CONFLICT;
        }
        if (status == 429 || status == 502
                || status == 503 || status == 504) {
            return Disposition.RETRYABLE;
        }
        if (status >= 500) {
            // Also inspect errorType and actual cluster state.
            return Disposition.RETRYABLE;
        }
        return Disposition.PERMANENT;
    }
}
~~~

This is a **policy skeleton**, not an exhaustive classifier for every service/version. `errorType` is included so real implementations can refine classification by error code. An `update` 404 needs ordering inspection; a `400` during index creation/migration may follow different rules. Never retry all 5xx indefinitely.

### 10.3. Enforcing a Retry Budget

~~~java
record RetryContext(
        int attempt,
        long firstSeenEpochMillis,
        long nextEligibleEpochMillis) {}
~~~

Example policy:

- `maxAttempts=6` (including initial try, tuned to SLO).
- `maxAge=15 minutes` for transient retries (longer for migrations).
- `baseDelay=200 ms`, `cap=30 seconds`, full jitter.
- Cap concurrent in-flight bulks per index/tenant.
- Once budget is exhausted, move to a **durable DLQ/quarantine**—never silently drop.

### 10.4. Full-Jitter Backoff

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

static Duration nextDelay(int retryNumber) {
    if (retryNumber < 1) {
        throw new IllegalArgumentException("retryNumber must be >= 1");
    }
    long baseMillis = 200;
    int exponent = Math.min(retryNumber - 1, 15);
    long ceiling = Math.min(
            30_000L,
            baseMillis * (1L << exponent));

    long jitterMillis = ThreadLocalRandom.current()
            .nextLong(ceiling + 1);
    return Duration.ofMillis(jitterMillis);
}
~~~

Computes delay locally. Workers must never block network callbacks or high-throughput event pools with `Thread.sleep`; use bounded delayed queues or schedulers. Honor server retry hints when provided, capped by application deadlines.

### 10.5. Never Retry `mapper_parsing_exception` Infinitely

Proper handling for mapping failures:

~~~text
mark PERMANENT (for current payload)
  -> store event pointer + scrubbed reason
  -> alert schema mismatch
  -> fix mapping / transformer / source
  -> replay with version/cursor
~~~

`PERMANENT` means **stop auto-retrying the exact failing payload**—not deleting source data or ignoring it forever.

## 11. No Response Received: Unknown Outcomes

### 11.1. What Happens During a Timeout?

~~~mermaid
sequenceDiagram
    participant J as Java bulk worker
    participant G as Gateway/Coordinator
    participant S as Search primary shards
    J->>G: POST /_bulk
    G->>S: item A, B, C
    S-->>G: A success, B success, C rejected
    G--xJ: Response lost
    Note over J: Unknown which items applied
~~~

Upon `SocketTimeoutException`, Java **cannot assume 0 documents applied**. Blindly resending the batch with plain `index` risks stale overwrites, and resending `update` increment scripts risks double-counting.

### 11.2. Handling by Command Type

| Command Type | Replay Safety | Required Safeguards |
|---|---|---|
| Full `index` with stable `_id`, no concurrent writers | Safe when payload/version unchanged | Deterministic IDs; add ordering checks if concurrency exists |
| `index` where stale events can arrive later | Unsafe with `_id` alone | Version/sequence guards and source reconciliation |
| `create` with same `_id` | Retry may yield 409 | Check existing doc / receipt / payload hash |
| Scripted `update` (increment/decrement) | Risks double-applying | Source operation deduplication or deterministic full state |
| Desired-state `delete` | Usually safe to replay per contract | Guard against stale events resurrecting doc |

### 11.3. Reconciling Against the Source of Truth

When `p-01`'s state is uncertain:

1. Query **authoritative MongoDB** by `(tenant, productId)`.
2. Read the **current version** and canonical search payload.
3. Compare against version/generation/receipt in search if present.
4. Apply current state via version-aware write rather than guessing past attempt outcomes.
5. If deleted at source, apply deletion/tombstone per version/retention rules.

A `GET /index/_doc/id` after timeout inspects current search state, yet under concurrent writers seeing a document does not prove **your specific operation** won—check version and event ID.

### 11.4. At-Least-Once Protocols and Idempotency Duty

With Kafka, outboxes, and queues, reality dictates:

~~~text
Source events can be redelivered.
Bulks can partially succeed.
Transport responses can vanish.
Indexers can crash prior to source ACK.
~~~

Hence **at-least-once + deduplicated/version-aware projections** are practical while end-to-end exactly-once across separate systems is unrealistic.

## 12. Document Versioning, Ordering, and Conflict Control

### 12.1. Deterministic Document IDs

For products:

~~~text
documentId = tenantId + "|" + productId
~~~

Requirements:

- `tenantId` comes from trusted scope, never client input.
- Escape/encode delimiters to avoid collisions.
- Every event for an aggregate maps to the exact same ID.
- Define policies if an entity changes tenants or business keys.
- Never use `eventId` as `_id` when projecting **one current-state document**.

(For immutable event logs/timelines where every event is its own document, `_id=eventId` is appropriate.)

### 12.2. `if_seq_no` and `if_primary_term`

Elasticsearch supports **optimistic concurrency control (OCC)** via `_seq_no` and `_primary_term`. Bulk `index`/`delete` metadata can require them:

~~~text
{"index":{
  "_index":"products-v3",
  "_id":"shop-a|p-01",
  "if_seq_no":12,
  "if_primary_term":3
}}
{"tenantId":"shop-a","productId":"p-01","name":"Mẫu mới"}
~~~

Metadata is pretty-printed here **solely for readability**; real NDJSON requires all action metadata on **a single line**.

This catches concurrent edits since the last read, yet **does not compare MongoDB source versions** unless combined with application revision checks.

### 12.3. External Versioning

In supporting Elasticsearch/OpenSearch versions, Bulk `index`/`delete` metadata can carry external versions and `version_type`:

~~~text
{"index":{"_index":"products-v3","_id":"shop-a|p-01","version":8,"version_type":"external"}}
{"tenantId":"shop-a","productId":"p-01","name":"Mẫu mới","sourceVersion":8}
~~~

Under standard external versioning, only a version **strictly greater** than the stored version succeeds; v7 arriving after v8 returns 409. Understand the caveats:

- Versions must increase monotonically **per document/aggregate**.
- Zero, missing, reset-on-restore, or mixed-source versions break safety.
- `external_gte` permits **equal versions** to overwrite, risking data corruption if differing payloads share a version.
- Engine tombstone GC affects long-term anti-resurrection guarantees.
- Data streams, Index APIs, and engine versions impose distinct constraints—verify on your deployment.

Never turn on external versioning just to "stop conflicts" without a reliable **source sequence**.

### 12.4. Per-Aggregate Ordering

A solid design:

~~~text
Kafka partition key = tenantId + ":" + productId
     |
     v
Events v7 -> v8 -> v9 ordered within partition
     |
     v
Worker allows at most one in-flight mutation per aggregate
     |
     v
Bulk dispatches different aggregates concurrently
~~~

**However**, ordered source queues alone are insufficient when:

- Consumers hold multiple in-flight bulks and a later batch finishes first.
- Retries from an older bulk arrive after a newer write.
- Two pipelines/migrations write to one alias concurrently.
- Source events lack strictly increasing versions.

Combine per-key concurrency limits with sink-side version guards for defense in depth.

### 12.5. Why a 409 Can Be a Positive Signal

~~~text
Source version v9 is already indexed.
Retry of event v8 -> external version conflict 409.
~~~

After verifying the indexed/source projection holds v9 (≥ v8) for that entity, v8 **can be logged as `STALE_SKIPPED`/`SUPERSEDED`** per policy rather than retried—never misreporting "v8 indexed successfully." For `create` duplicates, verify payload fingerprints.

### 12.6. Deletes and Logical Tombstones

If the source deletes `p-01` at v10, one option indexes a logical tombstone:

~~~json
{
  "tenantId": "shop-a",
  "productId": "p-01",
  "sourceVersion": 10,
  "deleted": true,
  "deletedAt": "2026-11-29T10:00:00Z"
}
~~~

Default search queries must **filter `deleted=false`**, or keep tombstones out of user-facing indexes. This preserves revision state inside the projection, yet retains a logical record. If privacy/retention rules mandate erasing sensitive data, strip all sensitive fields or store minimal tombstone metadata in an authorized ledger outside search.

Logical tombstones never replace physical deletion, backup policies, index lifecycles, or privacy compliance.

## 13. Tuning Batch Size, Bytes, Concurrency, and Backpressure

### 13.1. No Single Batch Size Fits Every Cluster

100 operations might weigh 100 KB or 80 MB depending on document size. A single giant document can fail a 1-item batch.

Variables to tune:

| Parameter | Too Low | Too High |
|---|---|---|
| `maxOperations` | Excessive round trips and overhead | Large responses, long waits, wide blast radius on failure |
| `maxBytes` | Underutilized bandwidth | HTTP 413, heap/GC and memory pressure |
| `flushInterval` | Frequent tiny batches | High indexing lag |
| `maxInFlightBulks` | Low throughput | Indexing saturation, 429s, queue buildup |
| `maxRetryAttempts` | Fails on brief blips | Retry storms and poison loops |
| Queue memory | Premature backpressure | JVM OOM when downstream stalls |

A **starting point for benchmarking**, not a universal preset:

~~~text
maxOperations = 500
maxBytes = 5 MiB
flushInterval = 1 second
maxInFlightBulks = 2
retryMaxAttempts = 6
retryDelay = exponential with full jitter
~~~

Measure against real document sizes, ingest pipelines, shards/replicas, disks, write rates, and search traffic. Gateways/proxies may enforce tighter HTTP body caps than Elasticsearch itself—never assume one universal limit.

### 13.2. Batching by Both Operation Count and Bytes

Algorithm:

~~~text
batch = []
batchBytes = 0

for each OperationEnvelope:
  serializedBytes = measureNDJSON(actionLine + sourceLine)
  if serializedBytes > hardMaxBytes:
      quarantine oversize document
      continue

  if batch not empty and
      (batch.size == maxOperations
       or batchBytes + serializedBytes > maxBytes):
      flush(batch)
      batch = []
      batchBytes = 0

  append operation to batch
  batchBytes += serializedBytes

flush remaining batch
~~~

Measure **UTF-8 bytes after serialization**, not Java `String.length()` (UTF-16 code units). Account for action metadata, newlines, and overhead, leaving margin below gateway/server limits.

### 13.3. Bounded Queues and Backpressure

~~~text
Kafka/Event source
       |
       v
Bounded intake queue (capacity 10k events)
       |
       v
Batcher max 500 items / 5 MiB
       |
       v
Semaphore: max 2 in-flight bulks
       |
       +------> Search cluster
       |
       +------> Retry delay queue (bounded/durable)
       |
       +------> DLQ (durable)
~~~

When the cluster slows down, consumers must **throttle intake or persist to durable queues** rather than piling up unbounded futures until JVM OOM. Numbers `10k`, `500`, `5 MiB`, and `2` are illustrative tuning targets.

### 13.4. Do Not Simply Add Threads When Seeing 429s

When `429` rates climb:

1. Lower in-flight bulk concurrency.
2. Check for hot shards and indexing thread-pool pressure.
3. Check CPU-heavy ingest pipelines and disk/merge backlogs.
4. Shrink batch sizes/bytes if requests are too heavy.
5. Retry only failed items with jittered backoff and budgets.
6. Throttle upstream ingestion to match cluster capacity.

Adding more worker threads only worsens 429 overload when the cluster is already saturated.

### 13.5. Index Aliases and Shard Load Distribution

Writes through an alias distribute across primary shards, though hot `_routing` keys or IDs skew load. Never alter a document's routing key post-indexing without **understanding document routing** for updates and deletes—mismatched routing leaves old copies on one shard while creating duplicates on another.

Shard counts, replicas, and mappings affect ingest speed; base tuning on metrics rather than assuming "more shards always means faster."

## 14. `refresh`: Acknowledged Writes Are Not Immediately Searchable

### 14.1. Near-Real-Time Search

Search engines distinguish:

1. **Index operation accepted/acknowledged.**
2. **Document visible via real-time GET (per API/design).**
3. **Document appearing in `_search` queries after refresh.**

Receiving bulk success while an immediate `_search` misses `p-01` **does not mean the Bulk API lost data**.

### 14.2. Common `refresh` Options

| Option | Meaning | Trade-off |
|---|---|---|
| `refresh=false` (typical default) | Request does not force refresh | Best throughput; search visibility lags |
| `refresh=wait_for` | Waits for an eligible refresh to expose the mutation | Higher response latency; depends on refresh interval |
| `refresh=true` | Triggers immediate refresh on involved shards | Spawns many small segments; expensive at high rate |

`refresh=wait_for` waits without forcing immediate refreshes like `true`; if scheduled refresh is disabled or lagging, waits lengthen depending on timeouts and refresh-listener limits.

### 14.3. Avoid `refresh=true` on High-Throughput Bulks

Frequent refreshes cause segment churn, merge pressure, and slower queries/indexing. Async pipelines should use default scheduled refresh policies matching SLOs.

When a test needs deterministic search visibility, use `refresh=wait_for` on **controlled test calls**, never copying that into all production bulk traffic.

### 14.4. ACK, Durability, and Replicas Differ from Search Visibility

`wait_for_active_shards`, replica availability, translog/durability settings, and shard failures are **orthogonal** to refresh. Never assume:

~~~text
refresh=wait_for => every replica synced everything
~~~

or:

~~~text
HTTP 200 => downstream Redis/Neo4j/Cassandra all updated
~~~

Each layer maintains its own acknowledgment, visibility, and durability contracts; document them explicitly.

## 15. Catching Mapping, Ingest Pipeline, and Data Errors Early

### 15.1. Mappings Are Not Only a Query Concern

Example mapping:

~~~json
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "tenantId": { "type": "keyword" },
      "productId": { "type": "keyword" },
      "name": { "type": "text" },
      "status": { "type": "keyword" },
      "priceMinor": { "type": "long" },
      "sourceVersion": { "type": "long" },
      "updatedAt": { "type": "date" }
    }
  }
}
~~~

With `dynamic: strict`, undeclared fields get rejected rather than silently expanding mappings. That **protects schemas**, requiring proper migrations when producers introduce fields.

### 15.2. Sources of Per-Item Errors

- Invalid JSON.
- Wrong field type (`long` receiving non-numeric string).
- Unparseable date format.
- Invalid field name or undeclared field under `strict` mapping.
- Document exceeding internal field/size limits.
- Ingest pipeline processor failure or missing required attribute.
- `script_exception` from a broken `update` script or unexpected type.
- `version_conflict_engine_exception` from optimistic concurrency.
- Shard indexing rejection under load.

Never collapse all failures into `INDEX_FAILED` and retry uniformly; log **error class, schema version, pipeline version**, and route to the right remediation.

### 15.3. Test Mappings Before Large Bulks

Rollout workflow:

1. Create a test index/template with the new mapping version.
2. Run typical documents plus **edge cases** (Unicode, nulls, arrays, nested objects, timestamps, extreme integers).
3. Run ingest pipeline simulate/tests where supported.
4. Bulk 100 representative records and inspect every item outcome.
5. Fix rejected documents in transformers/schemas.
6. Run the full backfill with checkpoints and rollback readiness.

Never discover schema mismatches for the first time during a 10-million-record production bulk.

### 15.4. What Should a DLQ Record Store?

~~~json
{
  "eventId": "e-102",
  "tenantIdHash": "safe-tenant-ref",
  "documentKey": "safe-id-ref",
  "sourceVersion": 3,
  "targetAlias": "products-write",
  "operation": "index",
  "schemaVersion": 4,
  "errorType": "mapper_parsing_exception",
  "retryAttempts": 1,
  "sourcePointer": "outbox/e-102"
}
~~~

Illustrative schema: `sourcePointer` enables authorized re-fetching of the payload after fixing the bug. Never store unencrypted sensitive PII in DLQs without encryption, access control, retention, erasure, and audit policies.

### 15.5. A DLQ Is Not an Unmonitored Graveyard

DLQs need:

- Metrics segmented by error type, index, and transformer version.
- Clear owners and remediation SLAs for poison documents.
- Authorized, rate-limited re-drive tooling.
- Fingerprints/idempotency for safe replay.
- Guards so replaying old DLQ items never overwrites newer live versions.
- Circuit-breaking alerts if schema errors spike massively.

If 100,000 documents fail in one day, that is a **broken mapping rollout**, not 100,000 records for operators to hand-edit.

## 16. Checkpointing and Committing Offsets Under Partial Bulk Failures

### 16.1. Goal: Index Data Without Losing Events

Suppose a Kafka partition holds:

~~~text
offset 100: p-01 version=7
offset 101: p-02 version=3
offset 102: p-03 version=12
offset 103: p-04 version=8
~~~

The worker batches all four into one Bulk call. Results:

~~~text
offset 100: success
offset 101: status 400 (poison data)
offset 102: status 429 (retryable)
offset 103: success
~~~

If the consumer **commits offset 104** immediately upon HTTP 200, offsets 101 and 102 **lose processing accountability**. Conversely, halting the whole partition indefinitely breaks throughput and SLAs.

Proper design requires **persisting durable per-event outcomes before advancing checkpoints**.

### 16.2. Suggested Per-Item State Machine

~~~text
RECEIVED
   |
   v
SUBMITTED
   |
   +-- status 2xx ----------> APPLIED
   |
   +-- status 429/5xx ------> RETRY_PENDING (durable)
   |
   +-- status 400 ---------> QUARANTINED (durable)
   |
   +-- status 409 ---------> RECONCILING -> APPLIED/SUPERSEDED/FAILED
   |
   +-- no response --------> OUTCOME_UNKNOWN -> RECONCILING/RETRY_PENDING
~~~

Source events may be **ACKed** once they reach an accepted terminal state **or durable handoff** to an owned retry/DLQ store. Test crash windows thoroughly—never fire-and-forget `queue.publish(...)` without confirmation before committing Kafka offsets.

### 16.3. Contiguous Offsets and the Gap-Commit Hazard

Kafka commits **one contiguous offset per partition**:

~~~text
100 processed
101 unresolved
102 processed
103 processed
~~~

You cannot commit offset 104 expecting Kafka to redeliver only 101. Two valid strategies:

1. **Block checkpoint** until 101 finishes, using bounded retry caps to avoid permanent stalls.
2. **Persist durable handoff** for 101 (retry queue/DLQ), verify durable write, then advance the partition offset while transferring ownership.

In either strategy, crashes between handoff, ACK, and offset commit trigger replays—**sinks must remain replay-safe**.

### 16.4. Checkpoints at Outbox/CDC Level

With MongoDB Change Streams, RDBMS outboxes, or CDC, the same pattern applies:

~~~text
source cursor/LSN/offset
      |
      v
transform -> bulk operations
      |
      v
per-item outcomes -> durable retry / quarantine
      |
      v
advance source checkpoint when safe
~~~

Resume tokens/offsets only track reader progress, not index convergence. During big backlogs, event-log retention must cover replay duration, backed by snapshot/backfill fallbacks.

### 16.5. Multiple Events for One Document in the Same Batch

If `p-01` gets v7, v8, and v9 in one bulk, responses return individually, yet concurrent bulks still lack cross-batch business order. Safeguards:

- Coalesce events for the same aggregate to **latest state** when event semantics permit.
- Or serialize writes **per aggregate key** through the pipeline.
- Or enforce sink-side versioning so stale writes fail safely.
- When retaining every historical event is mandatory, key by `_id=eventId` in an event index rather than overwriting one current-state doc.

Never coalesce **non-commutative** operations or audited histories unless confirmed valid by the source contract.

## 17. Java: A Coordinator Checking Outcomes and Splitting Retry Subsets

### 17.1. Keep Per-Document Retry Policies Out of HTTP Handlers

Domain layers should consume structured item outcomes:

~~~text
List<BulkItemOutcome> from adapter
        |
        v
Policy classifier by action/status/error/aggregate version
        |
        +--> success
        +--> conflict reconciliation
        +--> retry pending
        +--> quarantine
        |
        v
Durable outcome + source checkpoint
~~~

Clean separation lets you swap **Elasticsearch Java API Client** for **OpenSearch Java Client** or HTTP while preserving application retry policies.

### 17.2. Enum-Driven Outcome Planning

~~~java
import java.util.ArrayList;
import java.util.List;

record ClassifiedBatch(
        List<BulkItemOutcome> succeeded,
        List<BulkItemOutcome> retryable,
        List<BulkItemOutcome> conflicted,
        List<BulkItemOutcome> permanent) {}

final class BulkOutcomePlanner {
    static ClassifiedBatch classify(
            List<BulkItemOutcome> input) {
        List<BulkItemOutcome> success = new ArrayList<>();
        List<BulkItemOutcome> retry = new ArrayList<>();
        List<BulkItemOutcome> conflict = new ArrayList<>();
        List<BulkItemOutcome> permanent = new ArrayList<>();

        for (BulkItemOutcome outcome : input) {
            // Section 8's ProductBulkRepository uses "index".
            Disposition disposition = BulkErrorClassifier.classify(
                    "index", outcome.status(), outcome.errorType());
            switch (disposition) {
                case SUCCESS -> success.add(outcome);
                case RETRYABLE -> retry.add(outcome);
                case CONFLICT -> conflict.add(outcome);
                case PERMANENT -> permanent.add(outcome);
            }
        }
        return new ClassifiedBatch(
            List.copyOf(success),
            List.copyOf(retry),
            List.copyOf(conflict),
            List.copyOf(permanent));
    }
}
~~~

This snippet covers the `"index"` operations from section 8; generalized coordinators carry `action`, `sourceVersion`, and contract rules per `BulkInput` so `delete 404`, `update 404`, and `create 409` classify accurately.

### 17.3. Re-Queuing Only Retryable Items

~~~java
ClassifiedBatch plan = BulkOutcomePlanner.classify(outcomes);

List<BulkInput> retryInputs = plan.retryable().stream()
        .map(BulkItemOutcome::input)
        .toList();

// A durable coordinator handles:
// 1. Recording successes by eventId.
// 2. Persisting retryInputs to a confirmed delayed queue.
// 3. Routing permanent errors to DLQ.
// 4. Reconciling conflicts/unknowns against source versions.
// 5. Advancing source checkpoints only when safe.
~~~

This illustrates outcome routing; actual durable queues and checkpoints depend on Kafka, RabbitMQ, or outbox storage.

### 17.4. What About Responses Where `errors=false`?

When `response.errors() == false`, most operations follow the fast success path. Production code should still verify item counts and correlations before checkpointing per event—missing items, malformed JSON, or action mismatches indicate **protocol errors** rather than full success.

### 17.5. Avoiding Subtle Async Callback Bugs

In async Java, bulk callbacks can arrive **out of submission order**:

~~~text
Batch A has p-01 v7 -> sent first
Batch B has p-01 v8 -> sent second

Response B arrives before Response A
~~~

Never treat callback completion order as business order. Enforce per-aggregate serialization or version guards. Never share an unsynchronized mutable `ArrayList` across concurrent callbacks; use immutable contexts and thread-safe coordinators.

## 18. Low-Level Java HTTP: Building NDJSON and Reading Every Item

### 18.1. Why Understand the Wire Format Even When Using a Java Client?

Client abstractions evolve across releases. Understanding NDJSON and JSON responses helps you:

- Debug line-alignment mistakes.
- Verify per-item error capture when client helpers lack proper listeners.
- Integrate with compatible search proxies/gateways.
- Write contract tests and inspect network-level statuses.

In production, still prefer supported official clients with standard TLS, auth, pooling, and retries.

### 18.2. Building NDJSON with a JSON Serializer

**Jackson** + JDK 17 example:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import java.util.Map;

final class NdjsonEncoder {
    private final ObjectMapper mapper = new ObjectMapper();

    String encode(
            String targetIndex,
            List<ProductSearchDoc> products) throws Exception {
        StringBuilder out = new StringBuilder();

        for (ProductSearchDoc product : products) {
            String docId =
                    product.tenantId() + "|" + product.productId();

            Map<String, Object> action = Map.of(
                "index", Map.of(
                    "_index", targetIndex,
                    "_id", docId));

            out.append(mapper.writeValueAsString(action))
                    .append('\n');
            out.append(mapper.writeValueAsString(product))
                    .append('\n');
        }
        return out.toString();
    }
}
~~~

`ObjectMapper` escapes quotes, Vietnamese characters, and embedded newlines cleanly inside single-line JSON strings rather than inserting raw newlines that would split an NDJSON line.

This sketch omits byte caps and collision-safe doc-ID encoding; validate tenants and IDs from trusted sources.

### 18.3. Sending HTTP with Timeout and `Content-Type`

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

final class RawBulkHttp {
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    HttpResponse<String> send(
            URI bulkEndpoint,
            String ndjson,
            String authorizationHeader) throws Exception {

        if (!ndjson.endsWith("\n")) {
            throw new IllegalArgumentException(
                    "Bulk NDJSON must end with newline");
        }

        HttpRequest request = HttpRequest.newBuilder(bulkEndpoint)
                .timeout(Duration.ofSeconds(15))
                .header("Content-Type", "application/x-ndjson")
                .header("Authorization", authorizationHeader)
                .POST(HttpRequest.BodyPublishers.ofString(
                        ndjson, StandardCharsets.UTF_8))
                .build();

        return http.send(
                request, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));
    }
}
~~~

This is a **protocol illustration**, not a recommendation to replace SDK security, retries, and connection pooling with raw `HttpClient`. Fetch `authorizationHeader` from a credential provider/secret manager, never hardcode it, and enforce TLS, endpoint allowlists, payload caps, and index permissions.

### 18.4. Parsing Every Item in the JSON Response

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import java.util.Map;

record RawItemStatus(
        String eventId,
        String action,
        String documentId,
        int status,
        String errorType) {}

final class BulkJsonResponseReader {
    private final ObjectMapper mapper = new ObjectMapper();

    List<RawItemStatus> parse(
            int httpStatus,
            String responseBody,
            List<IndexCommand> submitted) throws Exception {

        if (httpStatus < 200 || httpStatus >= 300) {
            throw new IllegalStateException(
                    "Request-level failure: " + httpStatus);
        }

        JsonNode root = mapper.readTree(responseBody);
        JsonNode items = root.path("items");
        if (!items.isArray()
                || items.size() != submitted.size()
                || !root.path("errors").isBoolean()) {
            throw new IllegalStateException(
                    "Malformed bulk response");
        }

        var outcomes = new java.util.ArrayList<RawItemStatus>();
        for (int i = 0; i < items.size(); i++) {
            JsonNode wrapper = items.get(i);
            IndexCommand command = submitted.get(i);
            String action = command.operationType();
            JsonNode item = wrapper.path(action);

            if (!item.isObject()
                    || !item.path("status").isInt()) {
                throw new IllegalStateException(
                    "Action/status mismatch at item " + i);
            }

            String id = item.path("_id").asText();
            if (!id.equals(command.documentId())) {
                throw new IllegalStateException(
                    "Document ID mismatch at item " + i);
            }

            String errorType = item.path("error")
                    .path("type").asText(null);
            outcomes.add(new RawItemStatus(
                    command.eventId(), action, id,
                    item.path("status").asInt(), errorType));
        }
        return List.copyOf(outcomes);
    }
}
~~~

Key practices shown:

- **Never** skip correlation checking before checkpointing just because `errors == false`.
- **Never** rely on JSON key ordering; look up by the exact expected `action` key.
- **Never** assume a request-level error body contains `items`.
- **Never** trust caller-altered target indexes.
- **Never** expose raw `error.reason` directly to end users.

Production parsers should also verify `_index`, metadata options, error schemas, and duplicate-action contexts. If HTTP returns 2xx yet JSON parsing fails, classify as **unknown/protocol failure** rather than checkpointing success.

## 19. Aliases, Migrations, and Safe Reindexing

### 19.1. Do Not Hardcode All Writes to a Physical Index

Design:

~~~text
products-write (write alias) -> products-v3
products-read  (read alias)  -> products-v3
~~~

When changing mappings/analyzers/schemas requires a new index:

~~~text
products-v3 -> current production
products-v4 -> new mapping, backfill in progress
~~~

Write to a configured alias with write privileges; if multiple backing indexes sit under an alias, designate **exactly one write index** per engine rules so bulk writes always know their target.

### 19.2. Multi-Step Reindexing Process

1. Provision `products-v4` with explicit mappings and analyzers (no accidental dynamic mapping).
2. Run sample transform/index tests checking per-item statuses and search accuracy.
3. Backfill from the **source of truth** using checkpointed, bounded batches.
4. Capture concurrent outbox/change events with versions/sequences.
5. Reconcile late events, deletions, duplicates, and version conflicts.
6. Verify counts (accounting for deletes), sampled checksums/versions, and query relevance.
7. Cut over read/write aliases under a rollback-ready plan, checking permissions, routing, and refreshes.
8. Monitor errors, lag, stale docs, and rollback readiness.
9. Retire the old index only after source/cursor/backup/retention policies allow.

### 19.3. Why `errors=false` During Backfill Is Not Enough

Even with zero bulk errors:

- Cursor bugs may have fed only 80% of source records.
- Mispointed aliases may have routed writes into the old index.
- Missed delete events may leave stale hits.
- GSI/CDC/outbox lag may drop tail events.
- Unguarded v3 backfill docs may overwrite live v4 updates.
- All HTTP calls succeeded while the transformer mis-mapped a field.

Verify **completeness, freshness, mapping correctness, and query relevance**, not just zero Bulk API errors.

### 19.4. Switching an Alias Does Not Freeze the Write Pipeline

If workers hardcode `products-v3`, flipping the read alias to `products-v4` leaves writers stranded on v3. Clarify:

- Do workers target an **alias** or concrete physical index?
- Which target do pre-cutover retry subsets point to?
- Could stale retries replay into the new index post-cutover?
- Is controlled dual-write or catch-up event replay active?

If a pre-cutover retry redirects to the new index, **re-evaluate against source version** and migration rules rather than blindly swapping `_index` in stale payloads.

### 19.5. Reindexing Is Not a Transaction Across Two Indexes

Source index, target index, and event logs commit separately, leaving crash windows. Use checkpoints, deterministic IDs, versions, tail replay, count audits, and rollback plans—never call a migration "zero downtime" solely because the alias swap call itself is atomic.

## 20. Multi-Tenant Security in Bulk Indexing

### 20.1. Tenant-Scoped Document IDs

~~~text
documentId = encode(tenantId, productId)
~~~

If multiple tenants share product IDs, using `_id=productId` alone causes **cross-tenant overwrites**. Encode safely without collisions and validate both ID and tenant.

### 20.2. Blocking Index Injection

Never trust payloads like:

~~~json
{
  "tenant": "shop-a",
  "targetIndex": "sensitive-payments-index",
  "source": {
    "name": "..."
  }
}
~~~

End-user HTTP requests must never choose `_index`, `_routing`, pipeline names, or `delete` permissions. Java workers select targets from server config and authenticated consumer/principal identities, backed by strict IAM/RBAC index privileges.

### 20.3. PII in Sources and Error Logs

Bulk errors can expose:

- Offending malformed field values.
- Payload snippets.
- Script/transform internals.
- Index names and identifying document IDs.

Never do `logger.error("{}", response)` on raw `BulkResponse` in production. Log error classes and safe references, scrub messages, cap lengths, encrypt DLQs, and enforce retention.

### 20.4. Never Rely on the Search Index as Final Authorization

Search indexes lag behind sources. If product/device access is revoked at the source while still indexed briefly, trusting `allowed=true` in the projection exposes data.

Always:

- Enforce strict tenant filters in queries.
- Exclude unapproved sensitive fields from projections.
- Re-check authoritative permissions before returning sensitive data or executing critical actions.
- Set tight deletion/permission-change SLOs and invalidation paths.

## 21. Observability and SLOs for Bulk Indexing

### 21.1. Measure More Than HTTP Request Counts

| Metric | Meaning |
|---|---|
| `bulk_requests_total` | Bulk HTTP batches sent |
| `bulk_operations_submitted_total` | Total logical operations sent |
| `bulk_operations_success_total` | Total items succeeded |
| `bulk_operations_failed_total{class}` | Item failures by error class |
| `bulk_request_http_error_total{status}` | Whole-request HTTP errors |
| `bulk_unknown_outcomes_total` | Indeterminate outcomes |
| `bulk_retry_scheduled_total` | Operations scheduled for retry |
| `bulk_retry_exhausted_total` | Operations exhausting retry budget |
| `bulk_dlq_pending` | Unresolved permanent error backlog |
| `bulk_lag_seconds` | Source event to index processing lag |
| `bulk_visibility_lag_seconds` | Source event to search visibility (when probed) |
| `bulk_inflight_requests` | Concurrent in-flight bulk requests |
| `bulk_batch_operations` | Batch operation count distribution |
| `bulk_batch_bytes` | Batch payload byte distribution |
| `bulk_latency_seconds` | p50/p95/p99 bulk call latency |
| `indexing_rejections_total` | 429 / queue overload rejections |
| `search_index_doc_version_lag` | Sampled version delta behind source |

Never put `_id`, `eventId`, or `tenantId` into high-cardinality metric labels. Use low-cardinality labels like action, error class, alias group, schema version, or tenant tier.

### 21.2. Sample SLO

~~~text
Hypothetical Product Management System SLO:
  99% of ProductUpdated events have searchable projections within 30 seconds.
  Zero events lose processing accountability after checkpoint.
  All permanent failures route to an owned, monitored DLQ.
  429 retry budgets never exceed 6 attempts.
~~~

This is a **design example**, not an Elasticsearch/OpenSearch default commitment. Tune for business SLAs, data sensitivity, traffic, cluster sizing, and event sources.

### 21.3. When to Alert

- Sudden spike in `errors=true`.
- `mapper_parsing_exception` clustered on a newly released schema version.
- Sustained 429s paired with rising retries.
- Consumer lag approaching source event-log retention limits.
- Growing unacknowledged DLQ backlog.
- Abnormal `version_conflict_engine_exception` spikes post-migration.
- Bulk response item-count mismatches or malformed bodies.
- Search visibility lag breaching SLOs.
- Unexpected doc counts or alias pointers post-cutover.

### 21.4. Shedding Load Under Pressure

When ingestion slows down search queries:

1. Lower concurrent in-flight bulk requests.
2. Adjust operation counts/bytes based on measurements.
3. Inspect hot shards, merge pressure, disk, CPU, and indexing buffers.
4. Review heavy ingest pipelines and mappings.
5. Isolate batch backfills from real-time traffic with rate limits.
6. Jitter retries so bursts do not slam the cluster simultaneously.
7. Revisit cluster capacity and index layout if sustained load exceeds design.

## 22. Correctness and Failure Test Matrix

### 22.1. Pure Java Unit Tests

| Scenario | Assertion |
|---|---|
| 3 input ops | NDJSON line count matches actions; trailing newline present |
| Quotes/newlines/Vietnamese in doc | Serializes onto one valid JSON line |
| HTTP 200 `errors=false` 3 items | 3 successes, zero retries |
| HTTP 200 `errors=true`, 1×400, 1×429 | Item 400 to DLQ; only item 429 retried |
| Response has 2 items for 3 inputs | Rejected as malformed; no success checkpoint |
| Two actions sharing `_id` | Distinguished by position/`eventId` |
| Delete 404 | Classified per desired-state contract |
| Update 404 | Not misclassified as delete 404 |
| `create` 409 | Triggers fingerprint/version reconciliation |
| HTTP 413 | Splits batch by bytes rather than retrying intact |
| HTTP timeout | Classified as unknown outcome, not definitely failed |
| Retries exhausted | Persisted to durable DLQ without dropping |
| DLQ replay same `eventId` | Preserves idempotency and source version |
| Multi-tenant inputs | Never mixes indexes or IDs |

### 22.2. Unit Testing Status Classification

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class BulkErrorClassifierTest {
    @Test
    void temporaryRejectionMustRetry() {
        assertEquals(
            Disposition.RETRYABLE,
            BulkErrorClassifier.classify(
                "index", 429, "es_rejected_execution_exception"));
    }

    @Test
    void mappingErrorMustNotRetrySamePayload() {
        assertEquals(
            Disposition.PERMANENT,
            BulkErrorClassifier.classify(
                "index", 400, "mapper_parsing_exception"));
    }

    @Test
    void conflictRequiresBusinessDecision() {
        assertEquals(
            Disposition.CONFLICT,
            BulkErrorClassifier.classify(
                "create", 409, "version_conflict_engine_exception"));
    }

    @Test
    void deleteMissingMayMeetDesiredState() {
        assertEquals(
            Disposition.SUCCESS,
            BulkErrorClassifier.classify(
                "delete", 404, "document_missing_exception"));
    }
}
~~~

These tests verify the **policy skeleton** from section 10, not real Elasticsearch/OpenSearch server errors under every condition.

### 22.3. Integration Tests Against a Real Search Engine

In an isolated environment, verify:

1. Create test index with `dynamic: strict`.
2. Bulk two valid docs and one invalid `priceMinor`.
3. Assert `errors=true` and per-item mapping failure.
4. Bulk `create` twice on the same `_id`; observe conflict.
5. Bulk `update` on missing doc; observe 404 vs. upsert behavior.
6. Bulk `delete` twice; check per-item statuses/results.
7. Send v8 then v7 with external version guard; v7 is blocked/skipped as stale.
8. Write then search pre/post-refresh per policy; separate ACK from visibility.
9. Send UTF-8 doc containing embedded newlines; verify NDJSON parsing.
10. Verify write-alias targets and new-index migrations.
11. Verify least-privilege auth allowing indexing while blocking unauthorized deletes/aliases.
12. Restart producer/worker mid-flight and verify replay from uncheckpointed offsets.

**Never** run destructive index tests or overload production clusters. Use dedicated test indexes/tenants—never `DELETE /_all` or shared templates to reset fixtures.

### 22.4. Fault Injection and Cluster Tests

- Drop connection after Bulk submission.
- Partial HTTP 429 rejections.
- Temporary node/shard unavailability.
- Read-only index triggered by disk watermarks/locks.
- Mapping update rejecting incoming document types.
- Consumer crash before vs. after durable retry handoff.
- Delayed-retry worker restart.
- Two concurrent in-flight bulks carrying different versions of one document.
- Delete event arriving before an older update event.
- Alias cutover happening while retries sit pending.

Assert **final state convergence of source and projection**, not merely exception throwing.

### 22.5. Memory and Throughput Benchmarks

With representative datasets:

~~~text
Document sizes:
  p50 = 2 KiB
  p95 = 20 KiB
  p99 = 250 KiB
  outlier = several MiB (separate policy)

Load:
  1000 operations/s
  5000 operations/s
  10000 operations/s

Measure:
  batch bytes and ops
  heap/GC
  in-flight requests
  p95/p99 bulk latency
  429/5xx item rates
  retry backlog
  source-to-search lag
~~~

These are illustrative benchmark design targets; never assume a cluster sustains 10,000 ops/s until measured.

## 23. Case Study: Syncing Devices from MongoDB to a Search Store

### 23.1. Context

Factory monitoring platform:

| Component | Role |
|---|---|
| MongoDB | Device profiles, ownership, approval state |
| Cassandra | Millions of time-series telemetry events |
| Redis | Device cache and short-lived alerts |
| Neo4j | Device–site–technician relationships |
| Elasticsearch/OpenSearch | Search devices by name, tag, model, site, and status |
| Java indexer | Reads outbox/events, normalizes payloads, calls Bulk API, inspects items |

Search API:

~~~text
GET /tenants/me/devices/search?q=pump&status=ACTIVE
~~~

Sample projection document:

~~~json
{
  "tenantId": "factory-a",
  "deviceId": "pump-07",
  "name": "Bơm tuần hoàn số 07",
  "model": "PUMP-X2",
  "status": "ACTIVE",
  "siteId": "site-2",
  "tags": ["production", "cooling"],
  "sourceVersion": 42,
  "deleted": false
}
~~~

### 23.2. Four Events in One Bulk Batch

~~~text
e-201  pump-07 v42 index -> status 200
e-202  pump-11 v15 index -> status 400 mapper_parsing_exception
e-203  pump-09 v09 index -> status 429 rejected
e-204  pump-07 v41 index -> status 409 conflict external version
~~~

**Target handling:**

- `e-201`: mark applied.
- `e-202`: send to quarantine/DLQ, store source pointer, inspect malformed field.
- `e-203`: delayed jittered retry within attempt and in-flight caps.
- `e-204`: reconcile against source/`sourceVersion=42`; confirm stale v41, audit as superseded, never overwrite v42.

Likewise, if an earlier `status=DISABLED` update arrives late with a lower `sourceVersion`, it must **never** re-enable the device merely because indexing lagged.

### 23.3. Rebuilding After Complete Search Index Loss

Never just replay one old bulk log:

1. Provision a new physical index with the right schema.
2. Snapshot/backfill from authoritative stores per access pattern.
3. Write deterministic document IDs and versions.
4. Track concurrent CDC/outbox events during backfill.
5. Apply deletes (tombstones/versions).
6. Compare source counts and sample document fingerprints.
7. Cut over aliases once freshness meets SLO.
8. Retain old index/rollback plan per policy.

Bulk success counts measure **what the worker sent**, not whether the worker read **the complete source**.

### 23.4. When Access Permissions Change

Suppose a device moves from `PUBLIC` to `RESTRICTED`:

~~~text
MongoDB authoritative permission changed.
Search index not yet updated.
User searches during the lag window.
~~~

Never let index lag open a data leak. Enforce tenant filters plus authoritative permission checks before returning restricted data; prioritize deletion/permission-change events with tight SLOs and fail-closed checks.

### 23.5. Success Criteria

A production-grade pipeline tracks more than:

~~~text
bulk HTTP success rate = 99.9%
~~~

It also tracks:

~~~text
per-item success rate
permanent error/DLQ rate
retry recovery rate
version conflict resolution rate
source-to-search lag
missing/stale document reconciliation rate
tenant/permission leakage checks
cost per million indexed operations
~~~

## 24. Hands-On Exercises and Solutions

### 24.1. Reading a Response and Deciding Actions

A bulk request sends five operations:

~~~text
0 index p-01 -> 201
1 index p-02 -> 400 mapper_parsing_exception
2 index p-03 -> 429 rejected
3 create p-04 -> 409 version_conflict_engine_exception
4 delete p-05 -> 404 not_found
~~~

**Question:** How many operations need immediate retry? Which needs source data inspection? Which can count as desired state?

**Suggested answer:**

- **None** should retry instantaneously; route `p-03` to delayed jittered retry.
- `p-02` goes to DLQ to fix transform/mapping/payload.
- `p-04` reconciles duplicate `create` via event ID/fingerprint.
- `p-05` counts as desired-state success **if** the goal is "document absent."
- `p-01` succeeded and needs no resend.

### 24.2. HTTP 200 with `errors=true`

**Question:** Why can't we commit all Kafka offsets solely on HTTP 200?

**Answer:** Bulk HTTP status does not mean every item succeeded; `errors=true` flags item failures. Committing past unresolved offsets drops events unless persisted to durable retry/DLQ stores. Classify every item before advancing source checkpoints safely.

### 24.3. Request Timeout

**Question:** Can Java conclude "0 documents were written" if no response returns?

**Answer:** No. Some or all operations may have committed. Rely on stable event IDs, deterministic document IDs, version-aware writes, and unknown-outcome reconciliation.

### 24.4. Choosing `index` vs. `create`

**Case A:** Index the latest state of product `p-01`. **Case B:** Write an immutable event search doc for `event-e-201` once.

**Answer:** Case A uses `index` with deterministic product `_id` and version guards; Case B can use `create` with `_id=eventId`, reconciling 409 duplicates by fingerprint. Using `create` for current-state products blocks future updates.

### 24.5. Why Incrementing via `update` Is Hazardous

~~~text
update script counter += 1
request timeout
retry same operation
~~~

**Answer:** Can increment twice. Track exact counters at the source with event-ID deduplication, or index deterministic full aggregate state by version—never assume a timed-out request had zero effect.

### 24.6. Why `refresh=true` Is Usually Avoided on Every Batch

**Answer:** Frequent refreshes spike segment/merge/search costs. Use `refresh=wait_for` or explicit controlled refreshes in narrow tests; avoid forcing refresh on every bulk in high-throughput production pipelines.

### 24.7. 500-Item Batch, 140 Failures

**Question:** How should the retry queue be constructed?

**Answer:** Keep the 140 failed `OperationEnvelope`s, separating 429/5xx from permanent/conflict items; re-queue only retryable ones. Mark the 360 successes done; never resend all 500. Cap attempts/age/deadlines and advance source checkpoints only once unresolved items are durably persisted.

### 24.8. Alias Migration Receiving a Late Event

~~~text
products-v4 is receiving ProductUpdated v12.
An old retry ProductUpdated v10 arrives.
~~~

**Answer:** Use source/external versions or serialized per-key updates so v10 is rejected/skipped as stale; without guards, reconcile current source state rather than blindly forwarding v10.

### 24.9. Why Positional Order of `items` Must Be Preserved

**Answer:** One batch can hold two events sharing `_id` with different actions. `items[i]` maps to input `i`; keying by `_id` drops events, misclassifies successes/failures, and corrupts checkpoints.

### 24.10. Presenting a Production Design

Diagram the pipeline from **outbox/CDC** to the Bulk API showing:

1. Immutable operation envelopes (`eventId`, `documentId`, `version`).
2. Batching by `maxOperations`, `maxBytes`, and flush interval.
3. In-flight concurrency cap.
4. Per-item classifier/status/error handling.
5. Delayed retry queue and DLQ with checkpoints.
6. Source offset commits gated on terminal state or durable handoff.
7. Version-aware writes and deletion handling.
8. Source-to-search lag metrics and reconciliation.

**Grading criterion:** a single `try/catch` around `client.bulk(...)` is **not** a safe bulk indexing pipeline.

## 25. Java Bulk Indexing Implementation Checklist

1. **Clarify role:** is the search index primary or projection? Name the source of truth.
2. **Pick right actions:** `index`, `create`, `update`, `delete` with matching idempotency contracts.
3. **Valid NDJSON:** single-line JSON objects, mandatory trailing newline.
4. **No pretty-printing** of NDJSON payloads, and preserve newlines in cURL/HTTP.
5. **Check HTTP status and response body**, separating whole-request failures.
6. **Always inspect `errors` and every `items[i]`**, never trusting HTTP 200 alone.
7. **Correlate inputs and results positionally and by `eventId`**, not `_id` alone.
8. **Verify `items.size()` and action/id/index metadata**, failing closed on mismatches.
9. **Never retry succeeded items** on partial failures.
10. **Classify 400, 404, 409, 429, and 5xx by action and business context.**
11. **Route mapping/permanent errors to DLQ**, avoiding infinite poison loops.
12. **Enforce retry budgets, jittered backoff, and concurrency caps for 429/5xx.**
13. **Treat timeouts/lost responses as unknown outcomes**, never assuming zero writes.
14. **Use deterministic `_id` and source versions**, never minting random IDs on retries.
15. **Avoid plain `index` without version guards** when late events can occur.
16. **Never blindly retry non-idempotent update scripts.**
17. **Guard deletes against stale resurrection** via ordering/versions/tombstones.
18. **Size batches by operation count and serialized UTF-8 bytes** within memory bounds.
19. **Enforce bounded backpressure** from cluster back to consumers/sources.
20. **Never block callbacks or store "durable" queues strictly in JVM RAM.**
21. **Respect partition contiguity in Kafka/outbox checkpoints**, never committing past unresolved gaps.
22. **Separate bulk ACKs from search visibility**; understand refresh settings.
23. **Avoid frequent `refresh=true`** unless benchmarked and required.
24. **Test mappings and ingest pipelines** before large backfills.
25. **Log safe error metadata and source pointers**, scrubbing PII.
26. **Manage write aliases, schema migrations, and versioned late-event replays.**
27. **Enforce TLS, index privileges, and tenant scope**; never accept `_index` from HTTP callers.
28. **Reconcile against the primary source**, not bulk success counts alone.
29. **Monitor error rates, DLQ backlog, retries, lag, bytes/ops, p95/p99, and 429s.**
30. **Run integration tests against real Elasticsearch/OpenSearch versions** with fault injection and multi-tenant isolation.

## Conclusion

**Bulk indexing** enables high-throughput synchronization from MongoDB, Redis, Cassandra, or Neo4j into Elasticsearch/OpenSearch by batching many operations per request. However, **each document/action keeps an independent outcome**, with zero batch-level all-or-nothing atomicity. Reliable Java pipelines read **`errors` and every `items` entry**, correlate positionally with input operations, **retry only the retryable subset**, quarantine permanent errors in a DLQ, and reconcile unknown outcomes. Deterministic `_id`s must pair with **source versions, event ordering, idempotency, and tombstone/deletion policies** to stop stale events from overwriting newer state. Bound **batch bytes/counts, concurrency, and retry budgets**, separate **write ACKs from refresh visibility**, measure source-to-search lag, and verify via fault injection. A successful bulk call is only an intermediate step—true reliability means **every event reaches an explicit outcome and the search projection converges faithfully toward its authoritative source**.

## Reference Documentation

- [Elasticsearch Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk): NDJSON, actions, per-item responses, versioning, and refresh.
- [Elasticsearch Java API Client — Bulk indexing](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/indexing-bulk): `BulkRequest`, `BulkResponse`, `BulkIngester`, listeners, and contexts.
- [Elasticsearch refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter): `false`, `true`, `wait_for`, and search visibility.
- [OpenSearch Bulk API](https://docs.opensearch.org/latest/api-reference/document-apis/bulk/): request/response format, action types, item errors, and parallel workloads.
- [Elasticsearch optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control): `_seq_no`, `_primary_term`, and conditional writes.
- [Elasticsearch indexing speed guidance](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/indexing-speed): batch sizing, refresh tuning, and indexing pressure.
