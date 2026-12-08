# Retrying After Timeouts with Unknown Outcomes in Elasticsearch

An application sends a document write request to Elasticsearch. The request times out before the client receives a response. That **does not prove the document was not written**: the node may have processed and stored the data, with the response lost on the return path. If the application resends an unsafe operation, the document can be duplicated or an update can be applied twice.

This is an **ambiguous outcome** scenario—the client does not know whether the operation succeeded. Handling it properly begins with designing safely retryable operations, using stable identifiers, reconciling state after timeouts, and bounding retries. Elasticsearch provides mechanisms such as document IDs, create semantics, optimistic concurrency control, and sequence number metadata; the application must pair them with idempotency keys and a sound retry policy.

This lesson belongs to the **Correctness** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, and document analysis—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search—alongside hands-on shard administration, query optimization, security, backups, and Java/Spring Data Elasticsearch integration. This lesson focuses on preserving correctness when writing over unreliable networks and retrying operations with unknown outcomes.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain why a timeout does not mean a write failed.
2. Distinguish client timeouts from Elasticsearch API `timeout` parameters.
3. Identify idempotent vs. non-idempotent write operations.
4. Use stable document IDs to prevent duplicate documents on retry.
5. Distinguish Index API, Create API, Update API, and Delete API behavior during retries.
6. Understand the limits of `retry_on_conflict` and optimistic concurrency control.
7. Handle Bulk API timeouts and per-item failures.
8. Use GET to reconcile state after an ambiguous write.
9. Design exponential backoff, jitter, retry budgets, and dead-letter handling.
10. Implement safe retries with the Java API Client or Spring Data Elasticsearch.

## 2. Why Timeouts Create Unknown Outcomes

A write request passes through multiple steps:

1. The client sends the request over the network.
2. Elasticsearch receives the request and selects the primary shard.
3. The primary executes the write operation.
4. The change is sent to replicas per the replication mechanism.
5. Elasticsearch builds the response.
6. The response travels back over the network to the client.

A timeout can occur at many points. For example, the primary may have written the document, but the connection drops before the response reaches the client. The client observes only a timeout and cannot tell how far the primary got.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary shard
    participant R as Replica shard
    C->>P: Index document
    P->>P: Apply write
    P->>R: Replicate operation
    R-->>P: Acknowledge
    P--xC: Response lost / client timeout
    Note over C: Client does not know if write completed
    C->>P: Retry request
~~~

There are two possibilities after a timeout:

- The request never reached Elasticsearch or was not executed.
- The request was executed, but the client did not receive the response.

Because the client cannot tell these two cases apart from the timeout alone, retries must be designed so they do not corrupt data state if the prior attempt already succeeded.

## 3. Distinguishing Types of Timeouts

Not every parameter named `timeout` means the same thing.

| Type | Origin | Meaning |
|---|---|---|
| Client/network timeout | HTTP client, proxy, load balancer | Client stops waiting for a response after a deadline |
| Elasticsearch API timeout | Specific API parameter | Caps how long to wait for a condition or operation defined by the API |
| Search timeout | Search request | Caps search execution time; response may mark `timed_out` |
| `wait_for_active_shards` | Index/create request | Number of shard copies that must be active before the write proceeds |

For the Index API, the `timeout` parameter applies to waiting for required shard copies to become active per `wait_for_active_shards`. It is not proof that the client received the write result. The client can time out at the HTTP layer while Elasticsearch is still processing.

Example:

~~~http
PUT /orders/_doc/order-100?wait_for_active_shards=all&timeout=5s
{
  "order_id": "order-100",
  "status": "accepted",
  "amount": 250000
}
~~~

The request requires the necessary shard copies to be active before proceeding with the write and waits up to `timeout` for that condition. This setting does not replace the HTTP client timeout and does not turn writes into exactly-once operations.

### 3.1. Refresh Is Not a Retry Confirmation Mechanism

The Index API can use `refresh=wait_for` to wait until the document is searchable after a refresh. That relates to search visibility, not lost responses.

GET by document ID is real-time by default and is usually the right way to reconcile state after a timeout. If you must verify via a search query, account for refresh behavior and avoid forcing refreshes after every document, which degrades performance.

## 4. Idempotency: The Foundation of Safe Retries

An idempotent operation produces the same final state whether executed once or multiple times with the same input. For instance, setting `status` to `accepted` multiple times still leaves `status` as `accepted`.

A non-idempotent operation can change the outcome on each execution. For example, incrementing a counter by 1: if the first request succeeded and the client retries, the counter increments twice.

| Operation | Safely retryable? | Condition |
|---|---|---|
| Index document with fixed ID and identical content | Usually yes, for document state | Content and pipeline must be deterministic with no side effects |
| POST document with auto-generated ID | Not by default | Each retry can generate a new ID |
| Create with fixed ID | Requires reconciliation on conflict | First attempt may have already created it |
| Update assigning fixed values | Usually yes | Same values and same logic |
| Script incrementing a counter | No | Retry can double-increment |
| Delete with same ID | Final state is usually idempotent | Consider side effects and response semantics |
| Bulk containing mixed operations | Depends on each item | Must preserve IDs and classify each operation |

Idempotency must be evaluated at both the Elasticsearch layer and the business layer. A request might write to the same document ID yet still trigger side effects outside Elasticsearch, such as sending emails, charging payments, or emitting events. Those side effects require their own idempotency controls.

## 5. Use Stable IDs Instead of Auto-Generated IDs

With the Index API, the application can supply the document ID:

~~~http
PUT /orders/_doc/order-100
{
  "order_id": "order-100",
  "event_id": "evt-7f31",
  "status": "accepted",
  "amount": 250000
}
~~~

If the client times out and resends the exact request with the same ID and content, Elasticsearch writes to the same document ID. The document's final state remains that payload rather than creating a second document.

Compare with auto-generated IDs:

~~~http
POST /orders/_doc
{
  "order_id": "order-101",
  "event_id": "evt-7f32",
  "status": "accepted",
  "amount": 300000
}
~~~

If this POST is retried, Elasticsearch can generate a new ID for the retry and create a duplicate document. Therefore, for events requiring deduplication, derive a stable ID from the business key or event ID before sending.

### 5.1. A Stable ID Must Represent a Single Event

Do not use one fixed ID for multiple distinct events of the same entity if each event must be stored separately. For example:

- An order document representing current state can use the order ID.
- An event ledger can use the unique event ID.
- A change history can use a composite ID of entity ID plus business sequence.

Choose the key based on data semantics, not merely to avoid duplicates.

### 5.2. Pipelines Must Also Be Considered

Retrying the same ID and source generally produces the same document state if the pipeline is deterministic. If an ingest pipeline generates a new timestamp, random value, or execution-time field, a retry can write different content.

For operations needing strict idempotency, generate values such as `event_time`, `event_id`, and request timestamps in the application before the first attempt and keep them unchanged across all retries. Avoid using current ingest timestamps as stable business fields.

## 6. Index API vs. Create API During Retries

These two operations have different semantics.

### 6.1. Indexing with a Fixed ID

The Index API creates a document if it does not exist or replaces the content of the document with that ID if it already exists. Example:

~~~http
PUT /orders/_doc/order-100
{
  "order_id": "order-100",
  "event_id": "evt-7f31",
  "status": "accepted",
  "amount": 250000
}
~~~

Resending the same request writes the same source state. This is a straightforward option for state-representation documents when the application can send the full desired document.

Do not blindly retry an Index API request if the payload is regenerated differently on each attempt or contains fields computed at the current timestamp.

A fixed ID does not by itself protect against other writers. If another writer updates the document after the first write, retrying an old PUT can overwrite the newer state. When multiple concurrent writers exist, combine stable IDs with `if_seq_no`/`if_primary_term` or external versioning to prevent stale operations from overwriting newer data.

### 6.2. Create Only Creates If the ID Does Not Exist

The Create API rejects the request if the document ID already exists:

~~~http
PUT /orders/_create/order-100
{
  "order_id": "order-100",
  "event_id": "evt-7f31",
  "status": "accepted",
  "amount": 250000
}
~~~

If the first attempt succeeded but the response was lost, a retry returns HTTP 409 because the ID already exists. Do not immediately treat this 409 as a business failure. GET the document and verify whether `event_id` or the content matches the event being retried.

If the ID already exists for a different event, that is a genuine conflict that must be handled rather than overwritten automatically.

### 6.3. Reconciliation Workflow After a Create Timeout

1. Send Create with a stable ID.
2. If a success response arrives, mark complete.
3. On timeout, mark the outcome as unknown.
4. GET the document by ID.
5. If the document exists and `event_id`/payload hash matches, treat the operation as completed.
6. If the document does not exist, retry Create per the retry policy.
7. If the ID exists with different content, route to a conflict/manual review flow.

GET may return not found if the first request was never executed or has not finished yet. You can retry Create with the same ID; if the first request finishes in the meantime, the next Create will return a conflict and the application must GET and reconcile again. If GET encounters transient errors, continue retrying reconciliation within bounds rather than rushing to send a new write.

## 7. Update API: `retry_on_conflict` Does Not Solve Timeouts

The Update API supports `retry_on_conflict` so Elasticsearch retries an update when an internal version conflict occurs between read and write. This parameter is not a deduplication mechanism for a client-timed-out request.

### 7.1. Update Assigning Fixed Values

~~~http
POST /orders/_update/order-100
{
  "doc": {
    "status": "paid"
  }
}
~~~

Resending the same update keeps `status` as `paid`. With fixed-value assignments, the final state is idempotent provided there are no other side effects.

### 7.2. Incrementing Script

~~~http
POST /orders/_update/order-100
{
  "script": {
    "source": "ctx._source.retry_count += params.increment",
    "params": {
      "increment": 1
    }
  }
}
~~~

If the first request incremented `retry_count` but the response was lost, resending the script can increment it again. This is a non-idempotent operation.

### 7.3. `retry_on_conflict`

~~~http
POST /orders/_update/order-100?retry_on_conflict=3
{
  "script": {
    "source": "ctx._source.status = params.status",
    "params": {
      "status": "paid"
    }
  }
}
~~~

`retry_on_conflict` handles conflicts while Elasticsearch executes an update on a concurrently modified document. It does not know whether the client received a response, does not recognize two requests as the same business operation, and does not prevent an incrementing script from re-running due to a client retry.

Use `retry_on_conflict` only when the update logic can safely re-run on conflicts. For non-idempotent scripts, design event-ID deduplication or change the data model.

## 8. Optimistic Concurrency Control

Elasticsearch provides `_seq_no` and `_primary_term` to guard updates based on the document version. When reading a document, the client can store these two values and pass them as conditions on write.

### 8.1. Reading the Document and Getting the Version Token

~~~http
GET /orders/_doc/order-100
~~~

The response includes metadata such as `_seq_no` and `_primary_term`. Hypothetical example:

~~~json
{
  "_id": "order-100",
  "_seq_no": 12,
  "_primary_term": 3,
  "_source": {
    "order_id": "order-100",
    "status": "accepted"
  }
}
~~~

### 8.2. Conditional Write

~~~http
PUT /orders/_doc/order-100?if_seq_no=12&if_primary_term=3
{
  "order_id": "order-100",
  "status": "paid"
}
~~~

If the document was modified after the read, Elasticsearch returns a conflict rather than overwriting newer changes.

### 8.3. Retrying After a Timeout with Version Conditions

If the client times out after the request above, do not blindly fetch the new token and resend the same change. First GET the document:

- If `_source` already reflects the desired change, the prior operation may have succeeded.
- If `_source` still has the old state and the token is unchanged, you can retry with the old token.
- If the token changed but `_source` does not match the intended state, another writer likely updated it; re-read, merge business logic, and issue a new operation.

Optimistic concurrency control protects against lost updates. It does not automatically make a business operation exactly-once.

## 9. External Versioning and Event Sequences

When data has versions managed by a source system, you can use external versioning so Elasticsearch accepts only newer versions.

Example:

~~~http
PUT /orders/_doc/order-200?version=42&version_type=external
{
  "order_id": "order-200",
  "source_version": 42,
  "status": "shipped"
}
~~~

With `version_type=external`, the new version must be strictly greater than the current version. If you retry the same version after the first attempt succeeded, the request will conflict. GET the document and verify `source_version`.

Elasticsearch also supports `external_gte`, allowing a version equal to or greater than the stored version. This can help when retrying the same version, but it is safe only when the same version always represents the exact same payload. If two different payloads share the same version, the later request can overwrite data at that version.

Do not use low-resolution timestamps as versions if multiple events can occur within the same time unit. Use a monotonic sequence or a version managed by the source system.

## 10. Bulk API and Ambiguous Timeouts

The Bulk API processes multiple operations in a single request. When a response arrives, each item has its own status. If the entire request times out with no response, the client may not know which items were written.

### 10.1. Bulk with a Response

Example:

~~~http
POST /_bulk
{"index":{"_index":"orders","_id":"order-301"}}
{"order_id":"order-301","event_id":"evt-301","status":"accepted"}
{"create":{"_index":"orders","_id":"order-302"}}
{"order_id":"order-302","event_id":"evt-302","status":"accepted"}
{"update":{"_index":"orders","_id":"order-303","retry_on_conflict":2}}
{"doc":{"status":"paid"}}
~~~

When a response is received, check:

- `errors` at the bulk response level.
- `items` in the exact request order.
- `status` of each item.
- `result` and `error` of each item.

Retry only failed items that are safe to retry. Do not resend the entire bulk request if some items succeeded, unless every operation in the bulk request is designed to be idempotent.

### 10.2. Bulk Timeout and Lost Response

If the client times out before receiving a bulk response:

1. Retain the list of operations along with IDs, event IDs, and original payloads.
2. Mark the entire batch as unknown outcome—do not mark all items as failed.
3. Reconcile by ID or operation key where possible.
4. For operations with stable IDs and idempotent semantics, retry unverified operations.
5. For non-idempotent update scripts, do not replay blindly; inspect state or use deduplication.
6. Record each operation's result so the batch is never lost track of.

### 10.3. Do Not Rely Simply on Bulk HTTP Status

A bulk response can have a successful HTTP status while `errors=true` and some items failed. Conversely, if the client receives no response, there is no body from which to classify item statuses.

The application must parse the bulk response body and persist item statuses. Do not check only exceptions or request-level HTTP status codes.

## 11. Classifying Errors Before Retrying

Not every error should be retried.

| Scenario | Recommended action |
|---|---|
| Client timeout, connection reset, lost response | Write outcome is unknown; reconcile or retry idempotently |
| HTTP 429 / overload rejection | Retry with backoff and jitter; reduce concurrency if sustained |
| Transient 502/503/504 from proxy or infrastructure | Verify state if the write may have reached the server; retry per policy |
| HTTP 400 from mapping/validation/parsing | Do not retry the same payload; fix data or mapping |
| HTTP 401/403 | Fix authentication/authorization; do not retry continuously |
| HTTP 409 from create/version conflict | Re-read and handle per business semantics |
| Deterministic script or pipeline error | Fix script/data; do not retry blindly |
| Cluster unavailable | Bounded retries after service recovery; preserve operation keys |

A concrete error response usually gives more information than a transport-level timeout. Still, for critical writes receiving 5xx from a proxy or gateway, consider that the request may have been forwarded and partially processed; reconciliation remains the safest choice.

## 12. Exponential Backoff, Jitter, and Retry Budgets

Retrying immediately on failure can overload the cluster further. Use exponential backoff with jitter:

\[
delay_n = random(0, \min(cap,\ base \times 2^n))
\]

Example with base 100 ms, cap 5 seconds:

| Retry attempt | Max delay before jitter |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1,600 ms |
| 5 | 3,200 ms |
| 6 onward | Max 5,000 ms |

Jitter prevents multiple clients from retrying in lockstep. A practical policy should include:

- Maximum retry count.
- Maximum total retry duration.
- Increasing backoff with a cap.
- Random jitter.
- Retry budget per service or queue.
- Circuit breaker on sustained failures.
- Concurrency reduction when rejections occur.

Avoid retrying at multiple layers simultaneously. If the HTTP client, repository, and service each retry three times, one operation can trigger far more requests than intended. Designate one primary layer to coordinate retries and propagate remaining deadlines across layers.

## 13. Idempotency Keys and Application-Layer Deduplication

For business operations that cannot be safely expressed by overwriting the same ID, the application should maintain an idempotency key or stable event ID.

Example payment event:

~~~json
{
  "event_id": "payment-evt-9001",
  "order_id": "order-9001",
  "operation": "capture",
  "amount": 250000,
  "created_at": "2026-11-29T10:30:00Z"
}
~~~

Design:

1. Generate `event_id` once before the first send.
2. Persist the operation in an outbox or durable queue.
3. Every retry reuses the exact `event_id` and immutable payload.
4. Use `event_id` as the document ID or an appropriate deduplication key.
5. On duplicate/conflict, re-read state and verify `event_id`.
6. Mark the outbox/queue entry complete only after verifying the result.

If business logic needs to aggregate multiple events, store an event ledger with per-event IDs and build aggregated state via an idempotent consumer. Do not rely solely on an incrementing script on a summary document if clients can retry after timeouts.

Exactly-once processing is not guaranteed by HTTP request retries alone. In practice, systems combine at-least-once delivery with idempotent consumers, deduplication, and durable operation state.

## 14. Read-After-Timeout: Reconciling State

After a write timeout, GET by ID is a simple way to inspect the document state:

~~~http
GET /orders/_doc/order-100
~~~

Compare:

- Does `_id` match the operation being retried?
- Does `event_id` or the idempotency key match?
- Does `_source` contain the expected business state?
- Does `source_version` equal the event's version?
- Does the payload hash match, if the application stores a hash?

Do not check only whether the document exists. The same ID might have been used by another operation, or another writer might have updated the document after the first request.

If the document does not exist:

- The request may not have executed.
- The request may still be in progress or may not have reached the primary.
- GET itself may fail due to cluster instability.

Therefore, apply a retry budget to reconciliation and record an unknown state if it cannot be resolved before the deadline. Do not treat a single GET 404 as absolute proof that no write is in flight.

## 15. Java API Client: Timeout Handling with Reconciliation

With the Java API Client, a transport-layer `IOException` can occur when the client receives no response. In that case, never assume the request failed. The example below demonstrates writing with a stable ID and then using GET to reconcile.

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.GetResponse;
import co.elastic.clients.elasticsearch.core.IndexResponse;
import java.io.IOException;

public class OrderWriteService {
    private final ElasticsearchClient client;

    public OrderWriteService(ElasticsearchClient client) {
        this.client = client;
    }

    public void save(OrderDocument order) throws IOException {
        try {
            IndexResponse response = client.index(request -> request
                    .index("orders")
                    .id(order.orderId())
                    .document(order));

            // Inspect response.result() and persist operation completion.
        } catch (IOException transportFailure) {
            // No reliable response was received. The write outcome is unknown.
            GetResponse<OrderDocument> current = client.get(request -> request
                    .index("orders")
                    .id(order.orderId()),
                    OrderDocument.class);

            if (current.found()
                    && current.source() != null
                    && order.eventId().equals(current.source().eventId())) {
                // The intended event is already present; mark it completed.
                return;
            }

            // If absent, retry the same deterministic ID and immutable payload
            // using a bounded retry policy. If another event owns the ID,
            // raise a conflict for business reconciliation.
            throw transportFailure;
        }
    }
}
~~~

This is an illustrative skeleton showing the principle, not a full retry framework. In production, separate transport errors from Elasticsearch error responses, handle `IOException` during the reconciliation GET as well, apply backoff/jitter, and persist operation state durably.

Do not catch every exception and retry. Mapping, validation, authorization, or business conflicts must be classified from their specific responses.

## 16. Spring Data Elasticsearch

Spring Data Elasticsearch provides repositories and `ElasticsearchOperations` for saving documents. Retries are typically placed in the service/application layer so the service controls:

- Stable document IDs.
- Event IDs / idempotency keys.
- Immutable payloads across retries.
- Exception types and unknown states.
- Document reconciliation after timeouts.
- Retry budgets and logging.

Do not wrap every repository call in unconditional retries. If a repository invokes the Index API with an auto-generated ID, retries can create duplicates. If it runs an incrementing update script, retries can apply the increment twice.

For critical operations, you can use the Elasticsearch Java API Client directly whenever explicit control over Index/Create/Update requests, sequence numbers, primary terms, or response metadata is required, while still using Spring Data for mappings and standard CRUD.

## 17. Observing and Logging Retries

Every operation should carry enough metadata for tracing:

- `operation_id` or `event_id`.
- Document ID and target index/data stream.
- Attempt number.
- Send timestamp and deadline.
- Error/exception type.
- HTTP status, if a response arrived.
- Reconciliation status.
- Final outcome: `completed`, `retrying`, `conflict`, or `dead-letter`.

Avoid logging entire documents if they contain sensitive data. Log sufficient metadata to trace a single operation across retries.

Metrics to monitor:

- Write timeout rate.
- Retry success rate.
- Average and percentile attempt counts.
- 429 / rejected execution rate.
- Number of operations in `outcome unknown` state.
- Duplicates/conflicts resolved by reconciliation.
- Queue depth and dead-lettered operation count.

If retries climb alongside CPU, thread pool rejections, or indexing pressure, reduce concurrency and inspect cluster health instead of merely raising retry counts.

## 18. Testing Timeout Scenarios

Create tests that reproduce these states:

1. Send an index request with a fixed ID and confirm the document exists.
2. Simulate the client losing the response after the server processes the write.
3. Retry the same request and verify only one document ID exists.
4. Send a POST with an auto-generated ID, simulate a post-write timeout, and observe the duplicate risk.
5. Test Create with the same ID: retry receives a conflict, then GET verifies the event ID.
6. Test an incrementing update script: demonstrate that blind retry can apply twice.
7. Test a fixed-value assignment update and compare.
8. Test `if_seq_no`/`if_primary_term` with a concurrent writer.
9. Send a multi-item Bulk request, simulate a lost response, and reconcile each item.
10. Trigger 429 in a load test environment and observe backoff/jitter.
11. Verify deadlines and retry budgets are not exceeded.
12. Confirm operation state persists across application restarts.

Do not use production environments to deliberately drop responses or induce overload. Perform fault injection on a test cluster with disposable data.

## 19. Common Mistakes

**Mistake 1 — Treating a timeout as a failed write.** The request may have been processed by the primary; treat the outcome as unknown.

**Mistake 2 — Retrying a POST with an auto-generated ID.** Each attempt can create a new document.

**Mistake 3 — Generating a new timestamp on every retry.** The same operation can write a different source; generate timestamps/event IDs before the first send.

**Mistake 4 — Blindly retrying incrementing scripts.** An already succeeded write can be applied a second time.

**Mistake 5 — Assuming `retry_on_conflict` handles timeouts.** That parameter handles internal Update API conflicts, not client deduplication.

**Mistake 6 — Retrying every HTTP 4xx.** Mapping, validation, and authorization errors require fixing the root cause, not resending the same payload.

**Mistake 7 — Checking only the HTTP status of the Bulk API.** You must inspect `errors` and each individual item's result.

**Mistake 8 — Retrying the entire bulk batch after a partial response.** Retry only failed items that are safe to retry.

**Mistake 9 — Treating a single GET 404 as final proof.** The request may still be in flight or the cluster may be unstable.

**Mistake 10 — Retrying at multiple layers.** Nested retries multiply request volume and can overload the cluster.

**Mistake 11 — Unbounded retries.** Infinite retries hold resources, build backlogs, and prolong outages.

**Mistake 12 — Relying only on document IDs while ignoring business semantics.** The same ID does not guarantee side effects outside Elasticsearch happen only once.

## 20. Practice Exercises

### Exercise 1 — Indexing with a Fixed ID

Index the same document twice with the same ID and payload. Read the document back.

**Expected result:** the final state remains under a single document ID.

### Exercise 2 — Auto-Generated IDs

Send two POST requests with identical content without specifying an ID. Compare document counts.

**Expected result:** observe the duplicate risk when retrying requests with auto-generated IDs.

### Exercise 3 — Create and Reconciliation

Create a document with a fixed ID, then resend it. On conflict, GET the document and check `event_id`.

**Expected result:** distinguish same-event duplicates from genuine ID collisions.

### Exercise 4 — Idempotent vs. Non-Idempotent Updates

Compare an update assigning `status` with a counter-incrementing script. Resend each request.

**Expected result:** see that fixed assignment can be retried safely compared to increments.

### Exercise 5 — Optimistic Concurrency

GET a document, capture `_seq_no`/`_primary_term`, and update with those values. Modify the document from another writer and retry.

**Expected result:** receive a conflict and recognize the need to re-read and merge.

### Exercise 6 — Bulk Item Failures

Send a bulk request with valid items and one item with invalid mapping. Inspect `errors` and per-item responses.

**Expected result:** reprocess only the appropriate failed items.

### Exercise 7 — Backoff and Jitter

Simulate 429 errors in a test environment. Log retry timestamps and cap attempts.

**Expected result:** retries space out rather than creating tight request bursts.

### Exercise 8 — Java Reconciliation

Write a service that saves orders with stable IDs and event IDs. Simulate an `IOException` after writing, then GET to reconcile.

**Expected result:** the service neither marks failure prematurely nor resends blindly while the outcome is unknown.

## 21. Self-Check Questions

1. Why does a client timeout not prove Elasticsearch failed to write the document?
2. What is an ambiguous outcome?
3. How does a client timeout differ from the Index API `timeout` parameter?
4. What role does `wait_for_active_shards` play?
5. What problem does `refresh=wait_for` solve?
6. What is an idempotent operation?
7. Why is POST with an auto-generated ID dangerous on retry?
8. What are the semantics of indexing with the same ID and same payload?
9. Under what circumstances can a Create retry return 409?
10. Which fields should be verified after a Create timeout?
11. Why is an incrementing script unsafe for blind retries?
12. What kind of conflict does `retry_on_conflict` handle?
13. What do `if_seq_no` and `if_primary_term` protect against?
14. How does external versioning enforce event ordering?
15. Why does `external_gte` require deterministic payloads per version?
16. Which fields in a Bulk response must be inspected?
17. When a bulk request times out with no response, what is the status of its items?
18. What do exponential backoff and jitter accomplish?
19. What problem does a retry budget prevent?
20. Why can exactly-once not rely solely on HTTP retries?

## 22. Key Takeaways

A client timeout only tells you the client did not receive a response in time; the write operation may have succeeded. Treat write timeouts as **unknown outcomes**, using stable IDs/event IDs, immutable payloads, and reconciliation before deciding to retry. Indexing with a fixed ID generally fits document state; Create requires handling conflicts through reconciliation; incrementing update scripts must not be blindly retried.

`retry_on_conflict` handles internal Update API conflicts, while `if_seq_no`/`if_primary_term` enforces optimistic concurrency. For the Bulk API, read per-item statuses when a response arrives; if the entire response is lost, reconcile each operation. Use exponential backoff, jitter, retry budgets, and durable operation state. Design idempotency at the business layer so retries never create duplicates or apply side effects multiple times.
