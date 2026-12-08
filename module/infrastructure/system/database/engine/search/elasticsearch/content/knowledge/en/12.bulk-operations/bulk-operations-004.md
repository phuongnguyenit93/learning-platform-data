# Selective Retry, Exponential Backoff, and Idempotency

## 1. Context and Objectives

The Elasticsearch Bulk API lets you send multiple write operations in a single HTTP request. This reduces network overhead and increases throughput, but a Bulk request **is not an atomic transaction**: each item is processed independently, so a single request can contain both successes and failures.

When an item fails, reflexively retrying the entire batch can cause duplicate writes, increase cluster load, or overwrite newer data with stale payloads. Conversely, ignoring failures leaves documents missing without the system knowing. Therefore, an ingestion worker needs three capabilities working together:

- **Selective retry:** resend only failed operations that have a chance of succeeding once transient conditions clear.
- **Exponential backoff:** increase the wait interval between attempts and add jitter so multiple workers do not retry in lockstep.
- **Idempotency:** design operations so that retrying them does not introduce unintended business side effects.

This lesson belongs to the **Bulk Operations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, and document analysis—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search—along with hands-on work with shards, query optimization, security, backups, and Java/Spring Data Elasticsearch integration. In data ingestion pipelines, proper retry design preserves completeness without overloading the cluster.

After this lesson, you will be able to:

1. Read Bulk responses at both the HTTP request level and the per-item level.
2. Classify transient errors, permanent data errors, conflicts, and indeterminate outcomes.
3. Build a retry batch containing only eligible items while preserving required metadata and payloads.
4. Compute exponential backoff with jitter, and bound retry attempts and total retry duration.
5. Distinguish operations that are safe to retry from operations that can cause repeated side effects.
6. Use stable IDs, source versions, and deduplication to build idempotent ingestion.
7. Design a dead-letter queue, observe backpressure, and test the retry flow.

> **Scope:** Examples use the Elasticsearch Bulk API via Kibana Dev Tools Console. Specific status codes and error messages depend on version, operation type, mapping, and cluster state. Classify failures based on the **actual root cause** in the response, not solely on a fixed list of status codes.

## 2. The Bulk API Is Not a Transaction

### 2.1. One Request, Many Independent Items

The Bulk API uses the **NDJSON** (newline-delimited JSON) format. Each operation has a metadata line; operations with a body such as `index`, `create`, or `update` include an additional JSON source/doc line. `delete` requires only the metadata line.

~~~http
POST /_bulk
{ "index": { "_index": "products", "_id": "P-101" } }
{ "name": "Máy xay cà phê", "price_vnd": 950000 }
{ "create": { "_index": "products", "_id": "P-102" } }
{ "name": "Hạt cà phê", "price_vnd": 180000 }
{ "delete": { "_index": "products", "_id": "P-103" } }
~~~

The lines above are an illustrative example. An actual request must have a **trailing newline at the very end** and must not wrap the entire body in a JSON array. Use the appropriate header, typically `Content-Type: application/x-ndjson`. Kibana Dev Tools Console handles formatting automatically when you enter Bulk API lines.

The Bulk API can return an HTTP success status even when some items fail. Therefore, **HTTP 200 does not mean every operation succeeded**.

### 2.2. Response Structure

Responses typically look like this:

~~~json
{
  "took": 18,
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "products",
        "_id": "P-101",
        "status": 201,
        "result": "created"
      }
    },
    {
      "create": {
        "_index": "products",
        "_id": "P-102",
        "status": 409,
        "error": {
          "type": "version_conflict_engine_exception",
          "reason": "document already exists"
        }
      }
    },
    {
      "delete": {
        "_index": "products",
        "_id": "P-103",
        "status": 200,
        "result": "deleted"
      }
    }
  ]
}
~~~

The values in this response are examples. Read three main parts:

- `errors`: indicates whether at least one item encountered an error.
- `items`: per-operation results, **in the exact same order as the submitted operations**.
- Each item contains the operation name (`index`, `create`, `update`, `delete`), status, metadata, and optionally `error`.

In this example, the second item failed with `409`; the first and third items already succeeded. If a worker retries all three, it will resend operations that have already completed.


### 2.3. The Retry Unit Is the Item, Not the Whole Batch by Default

Processing flow:

~~~mermaid
flowchart TD
    A["Send Bulk NDJSON"] --> B["Receive HTTP response"]
    B --> C{"Parseable response?"}
    C -->|"Yes"| D["Correlate items by request order"]
    D --> E["Classify each item"]
    E --> F["Success"]
    E --> G["Retry queue<br/>transient error"]
    E --> H["Conflict to resolve"]
    E --> I["Dead-letter / fix data<br/>permanent error"]
    C -->|"No / timeout"| J["Indeterminate outcome"]
    J --> K["Verify or replay<br/>only when safe"]
    G --> L["Backoff + jitter"]
    L --> A
~~~

When a full response is received, the worker can build a retry batch containing only the items that need retrying. It must preserve the exact action metadata, document ID, routing, pipeline, version, or concurrency token needed. Do not keep only the raw JSON source and try to reconstruct the action later without metadata.

If the response is lost due to a timeout or broken connection, the worker may **not know which items committed**. This is a different scenario from a response with `errors=true` and clear per-item statuses. In that case, idempotency or state verification is required before replaying.

## 3. Classifying Errors Before Retrying

### 3.1. Three Core Decision Categories

| Category | Examples | Handling strategy |
|---|---|---|
| **Transient / retryable** | HTTP 429, overload rejections, certain temporarily unavailable shard errors, gateway 502/503/504 | Back off, reduce load, bounded retry |
| **Permanent / do not retry as-is** | Mapping parse error, wrong field type, oversized document, malformed request, insufficient permissions | Route to DLQ; fix data, configuration, or permissions before reprocessing |
| **Conflict / requires business logic** | Duplicate ID on `create` 409, optimistic concurrency conflict 409 | Re-read, deduplicate, merge, or verify version; do not retry blindly |

There is no blanket rule like "retry all 5xx" or "drop all 4xx." Some 5xx errors reflect server-side configuration or mapping problems; some 404 errors indicate a wrong index/alias, whereas deleting a non-existent document may be an acceptable outcome depending on the contract. Use error type, operation, root cause, and system state to decide.

### 3.2. HTTP 429: A Critical Backpressure Signal

When Elasticsearch is overloaded, items can be rejected with `429 Too Many Requests` and an error type such as `es_rejected_execution_exception`. This is a classic case requiring a retry after waiting.

Do not merely wait longer—the worker should also **reduce the load it generates**:

- Reduce the number of concurrent Bulk requests in flight.
- Reduce the action count or total bytes per batch.
- Throttle consumer/producer intake speed.
- Respect resource and queue limits.
- Monitor 429 rate, latency, CPU, heap, thread pools, and indexing pressure.

If you keep concurrency too high and continuously retry, workers can trigger a self-amplifying loop: the more overloaded the cluster becomes, the more retry requests arrive, driving load even higher.

### 3.3. Mapping and Parsing Errors Do Not Heal Themselves

For example, suppose `price_vnd` has a `long` mapping, but the payload sends a non-parseable string:

~~~json
{
  "price_vnd": "khong-phai-so"
}
~~~

If the item returns `mapper_parsing_exception` with status 400, resending the exact same payload after 1 second, 10 seconds, or 10 minutes will still fail. You must:

1. Record the ID, action, index, error type, and a sanitized/controlled payload reference.
2. Route the item to a dead-letter queue (DLQ) or error store.
3. Fix the transform, data source, or mapping through the proper change process.
4. Replay in a controlled manner after fixing and testing.

Never silently drop a failing field or coerce it to a default value if doing so corrupts business semantics.

### 3.4. A 409 Conflict Is Not a Generic Transient Error

Two common cases:

- **Duplicate ID on `create`:** the document already exists. If this is a duplicate event, check the event ID/payload/version and potentially mark it as already processed. If the payload differs, investigate.
- **Optimistic concurrency conflict:** another writer modified the document after the worker read it. Read the latest state and merge/recompute, or discard the stale write per version rules; retrying with the stale token will just conflict again.

Do not put every 409 into a retry queue with the unchanged request. Distinguish `version_conflict_engine_exception` from create-only calls versus conflicts from `if_seq_no`/`if_primary_term` or concurrent updates.

### 3.5. Situations Requiring Special Handling

| Situation | Analysis | Suggested action |
|---|---|---|
| HTTP 413 / request entity too large | Batch exceeds proxy/server limit | Split into smaller batches; do not resend the same batch |
| HTTP 401/403 | Authentication/authorization failure | Stop or trip circuit breaker; fix credentials/roles; do not retry continuously |
| HTTP 404 | Wrong index/alias, missing resource, or delete on missing doc | Decide based on endpoint and operation |
| HTTP 408 / gateway timeout | Client/proxy did not receive the result in time | Outcome may be unknown; requires idempotency/reconciliation |
| HTTP 502/503/504 | Possible transient gateway/service error | Retry with backoff; check system health and cap total duration |
| Shard unavailable | May be temporary during recovery | Bounded retry and monitor cluster health |
| Script error / validation error | Buggy logic or invalid data | Route to DLQ and fix the root cause |
| Version conflict | Concurrent data modification or duplicate ID | Resolve via business/version rules |

A Bulk request typically holds many items. An error on one item does not mean all other items failed; conversely, a timeout does not tell you which items succeeded. Keep these two cases strictly separate in code.


## 4. Exponential Backoff and Jitter

### 4.1. Why Not Retry Immediately?

Suppose the cluster is overloaded and returns 429 to many workers. If every worker immediately resends, they all contend for resources before the cluster can recover. This is a **retry storm**.

Exponential backoff increases the wait interval across attempts:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Where `d_0` is the base wait duration, `n` is the retry attempt index (starting at 0), and `d_max` is the maximum wait duration.

Example with a 200 ms base and a 5-second cap:

| Retry attempt | Wait interval before jitter |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1,600 ms |
| 5 | 3,200 ms |
| 6 onward | Capped at 5,000 ms |

With a deterministic formula alone, workers that fail at the same instant can still retry in synchronized waves. Therefore, add **jitter** (randomness).

### 4.2. Full Jitter

A widely used approach is **full jitter**:

\[
wait_n \sim Uniform(0, d_n)
\]

On each attempt, choose a random wait time between 0 and the corresponding exponential cap. For example, when the third retry cap is 800 ms, one worker might wait 123 ms while another waits 690 ms.

Some systems use equal jitter or decorrelated jitter. The key goal is preventing hundreds of workers from resending requests at the exact same timestamp.

### 4.3. Bounding Retries

Backoff must not continue indefinitely. Define:

- `max_attempts`: maximum number of retries after the initial attempt.
- `max_elapsed_time`: total time an item is permitted to remain in the retry loop.
- `max_delay`: maximum wait duration per retry.
- **Business deadline:** e.g., an inventory update must reach the search index within a specific SLA.
- **Queue retention:** once retry budget expires, move the item to a DLQ or an operator-intervention state.

Do not set only an attempt count while omitting a deadline: an item could linger too long even with few retries. Conversely, setting only a deadline without an attempt cap can produce rapid-fire retries when failures return quickly.

If a response includes a `Retry-After` header from a proxy, gateway, or intermediary layer, the client may consider respecting valid values while still enforcing its own deadline and upper bounds. Do not assume individual Bulk item responses carry per-item retry headers.

### 4.4. Reducing Concurrency on 429

A retry queue is not the only lever. Workers should throttle the load source:

1. Reduce the number of concurrent bulk requests in flight.
2. Reduce batch size (both in bytes and action count).
3. Pause or slow message consumption.
4. Ramp concurrency back up gradually after a stable period, within limits.
5. Monitor rejections, indexing pressure, thread pools, CPU, heap, disk, and latency.

Adding delay alone while keeping thousands of requests queued in-flight can still overload the cluster. An adaptive concurrency limiter or semaphore is often more effective than an isolated retry loop.

### 4.5. Distinguishing Client Retries from Internal API Retries

Some operations like the Update API support a `retry_on_conflict` parameter so Elasticsearch retries the update internally if a version conflict occurs during update execution. This is an **internal Update API mechanism**, not equivalent to the client resending a Bulk request after a timeout or 429.

Do not set `retry_on_conflict` high and assume all item failures are handled. Mapping errors, script errors, permission errors, and many other failures cannot be resolved by retrying conflicts.

## 5. Idempotency: Retries Without Repeated Side Effects

### 5.1. Defining Idempotency by Business Effect

An operation is idempotent if executing it once or repeating it multiple times yields **the same final state** under the defined contract.

Example:

~~~text
SET product P-101 price = 950000
SET product P-101 price = 950000
~~~

If both writes set the same full state for the same ID, the final result is unchanged.

In contrast:

~~~text
INCREMENT product P-101 sold_count by 1
INCREMENT product P-101 sold_count by 1
~~~

If the second attempt runs because the client missed the first response, the counter may be incremented twice. This operation is **non-idempotent** unless guarded by an event ID or deduplication.

Idempotency must be evaluated at the **business semantics level**, not merely by HTTP syntax.

### 5.2. Retry Behavior by Bulk Action

| Bulk action | Replay behavior | Conditions and risks |
|---|---|---|
| `index` with stable ID, same full source | Usually idempotent regarding final state | An older version arriving late can overwrite a newer version; needs versioning/ordering |
| `create` with stable ID | Does not overwrite; replay after initial success usually returns 409 | Must verify the conflict comes from the same event/payload rather than assuming every 409 is already processed |
| `delete` with stable ID | Repeated deletes normally do not resurrect the document | A delayed delete can delete a newly recreated version; needs ordering/versioning |
| `update` setting fixed field values | Can be idempotent if logic is identical and independent of prior state | Scripts, upserts, and concurrent updates can alter semantics |
| `update` incrementing counters or appending elements | Usually non-idempotent | Replay may increment or append multiple times |
| `POST /_doc` with auto-generated ID | Not idempotent under retry | Each submission can create a duplicate document |

This table reflects design principles, not universal guarantees across every pipeline. Routing, aliases, versions, ingest pipelines, and external side effects must also be considered.

### 5.3. Stable IDs for Events and Entities

Common strategies:

- **Entity state:** use a stable business key as `_id`, such as `product_id`. Workers send full document snapshots.
- **Event log:** use an immutable `event_id` as `_id`; the Create API detects whether the same event has already been written.
- **Tenant-scoped entity:** the ID can combine tenant and business ID or use tenant-based routing; keep this consistent across all operations.
- **Historical versions:** the ID can combine entity ID and source version if each version is stored as an independent document.

Do not use auto-generated IDs when deduplication relies on business IDs. However, stable IDs alone still do not prevent **out-of-order version overwrites**.

### 5.4. External Versioning Against Out-of-Order Events

Suppose the source database provides a monotonically increasing version:

~~~text
P-101 version 104: price_vnd = 950000
P-101 version 105: price_vnd = 920000
~~~

If version 105 is indexed first and a stale retry of version 104 arrives afterward, the worker can use external versioning:

~~~http
PUT /products/_doc/P-101?version=105&version_type=external
{
  "product_id": "P-101",
  "price_vnd": 920000,
  "source_version": 105
}
~~~

With `version_type=external`, Elasticsearch only accepts an external version strictly greater than the stored version. Event 104 arriving late triggers a conflict rather than overwriting 105. This protects entity state when a reliable source version exists.

Verify how same-version retries, deletes, bulk action metadata, and your specific Elasticsearch version behave. `external_gte` permits equal versions, which can overwrite documents with the same version; use it only when identical versions are guaranteed to carry identical content.

### 5.5. Deduplication for Non-Idempotent Update Scripts

A counter-increment script:

~~~json
{
  "script": {
    "source": "ctx._source.sold_count += params.amount",
    "params": {
      "amount": 1
    }
  }
}
~~~

If the same event runs twice, the value increases twice. One option is storing processed event IDs inside document state and applying the update only if the ID has not been seen. However, that bloats document size, increases read/write cost, and has history retention limits; for high-volume event streams, consider deduplicating at the stream/database layer or recomputing aggregates from keyed events.

Another option is **recomputing the absolute value** from the source of truth and indexing the full source with external versioning instead of sending "+1" commands. State snapshots are generally far safer to retry than cumulative delta commands.

### 5.6. A `create` Conflict Can Be Either a Valid Duplicate or Bad Data

When the Create API returns 409 after a timeout, at least two possibilities exist:

1. The first request succeeded, the response was lost, and the retry hit the document with the same event ID.
2. Another event or a different payload already claimed the same ID.

Reliable handling:

- `GET` the document using the exact index and routing.
- Compare `event_id`, source version, or a normalized payload checksum.
- If it is the same event and same content, mark the retry as already processed.
- If it has the same ID but different content, route it to conflict/DLQ and investigate.

Do not assume every 409 is an "idempotent success" without verifying.


## 6. Selective Retry Algorithm

### 6.1. Retain Full Context for Each Item

Before sending a Bulk request, the worker should maintain an envelope per operation:

~~~text
RetryEnvelope
  operation       index | create | update | delete
  target          index or alias
  document_id     _id if present
  routing         routing if present
  source/action   original normalized metadata and body
  source_version  business version if present
  attempt         retry attempt count
  first_seen_at   timestamp when item was first received
  deadline        processing expiration timestamp
  correlation_id  key for log/queue correlation
~~~

Response `items` preserve request order. Therefore, the worker must retain a matching list of request items and correlate by **batch index position** before splitting successes and failures. Never sort the response or retry list by ID and attempt to match by old indices.

In the Bulk API, a single logical operation may span two NDJSON lines (metadata and source). When building a retry batch, reconstruct the exact line count and action cleanly, never omitting the source line for `index`/`create`/`update`.

### 6.2. Response-Handling Pseudocode

~~~text
function handleBulkResponse(requestItems, response):
    if response has no usable item list:
        handleUnknownBatchOutcome(requestItems, response)
        return

    assert response.items.length == requestItems.length

    retryItems = []
    conflictItems = []
    deadLetterItems = []

    for i from 0 to requestItems.length - 1:
        item = requestItems[i]
        result = response.items[i][item.operation]

        if result.status is success for this operation:
            markCompleted(item)
            continue

        decision = classify(item, result)

        if decision == RETRYABLE and item.withinDeadline:
            retryItems.add(item.withAttemptIncremented())
        else if decision == CONFLICT:
            conflictItems.add(item.withError(result.error))
        else:
            deadLetterItems.add(item.withError(result.error))

    enqueueRetry(retryItems)
    resolveConflicts(conflictItems)
    writeDeadLetter(deadLetterItems)
~~~

This pseudocode illustrates the flow. In production code, also handle responses missing items, malformed JSON, request-level HTTP errors, cancellations, and failures when writing to the retry queue or DLQ.

### 6.3. Do Not Assume Identical Success Statuses Across All Operations

Common statuses:

- `200` or `201` for successful items; `result` may be `created`, `updated`, `deleted`, or `noop` depending on the operation.
- Deleting a non-existent document can return `not_found` while still being a processed operation response; the application must decide whether "already in desired state" counts as complete.
- Duplicate ID on `create` returns `409` and must be handled per create-only contract.
- `update` can return `404` if the document does not exist and no upsert option is configured.
- Failed items contain `error.type` and `error.reason`; classify by those fields rather than status alone.

In the Bulk API, a `delete` action can return `not_found` without necessarily being a retryable failure. If the business goal is "ensure the document no longer exists," the desired state is already achieved. However, if a delete must prove a specific ID/tenant/routing existed or emit an audit event, validate the relevant preconditions.

### 6.4. Backoff Calculation Pseudocode

~~~text
function retryDelay(attempt):
    exponential = min(maxDelay, baseDelay * (2 ^ attempt))
    return randomDuration(0, exponential)   // full jitter

function scheduleRetry(item, now):
    if item.attempt >= maxAttempts:
        sendToDeadLetter(item, "retry limit exceeded")
        return

    delay = retryDelay(item.attempt)

    if now + delay > item.deadline:
        sendToDeadLetter(item, "deadline exceeded")
        return

    enqueueAt(item, now + delay)
~~~

Illustrative starting test configuration (not mandatory defaults for every cluster):

| Parameter | Illustrative value |
|---|---:|
| `baseDelay` | 200 ms |
| `maxDelay` | 5 seconds |
| `maxAttempts` | 6 retries after initial attempt |
| `maxElapsedTime` | 2 minutes |
| `batchMaxBytes` | 5 MB |
| `maxConcurrentBulk` | Tuned to load/cluster, bounded by semaphore |

If a valid `Retry-After` header is present, the client can adjust the retry time accordingly while still honoring deadlines and limits. Do not adopt these sample numbers blindly without benchmarking and tracking error rates.

### 6.5. Retry Only Failed Items and Preserve Metadata

Suppose the original request had three actions:

~~~text
0: index P-101 -> 201 success
1: index P-102 -> 429 transient
2: create P-103 -> 409 conflict
~~~

Only P-102 enters the retry queue. When constructing the retry NDJSON, preserve `_index`, `_id`, routing, pipeline, version, and other conditions from the original action. Do not include P-101 since it already succeeded; do not auto-retry P-103 because a `create` conflict is not a transient error.

If the action is an `update` with an accumulation script, verify idempotency or event deduplication before retrying. Filtering solely by error status is not enough to guarantee safe replay.

### 6.6. Handling Oversized Batches

If the server or proxy returns `413`, shrink the batch size:

1. Split the batch into smaller chunks by **total bytes**, not just document count.
2. If a single individual document is still too large, move it to dedicated handling or a DLQ per business limits.
3. Log the size, item count, and root cause to adjust batch targets.
4. Never resend an unchanged `413` batch.

A batch of 500 small documents can be far lighter than 20 documents carrying huge payloads. Track both action count and byte count.

## 7. Indeterminate Outcomes: Timeouts, Disconnects, and Safe Replay

### 7.1. Why Is a Timeout Riskier Than a 429 Response?

With a complete `items` response, the worker knows exactly which items succeeded and which failed. When a client times out or the connection drops before receiving a response:

- The server may never have received the request.
- The server may have received and processed part of it.
- The server may have written all items, with the response lost in transit.
- A proxy may have closed the connection while Elasticsearch is still processing.

The Bulk API does not roll back succeeded items merely because the client missed the response. Hence, a timeout is an **ambiguous outcome**, not proof that "nothing was written."

### 7.2. Deciding by Idempotency

| Operation / payload | Replay after timeout |
|---|---|
| `index` full source with stable ID, same payload/version | Usually safe for final state; must prevent older snapshots from overwriting newer ones |
| `create` with stable event ID | May encounter 409 if the first attempt succeeded; GET/reconcile to verify it matches the same event |
| `delete` with stable ID/routing | Usually safe for existence state, but ensure delayed deletes do not remove newly recreated documents |
| `update` setting absolute field values | Can be safe if no state-dependent script is used and versioning is controlled |
| `update` incrementing counters/appending | Do not replay blindly; may apply the effect twice |
| `POST` auto-generated ID | Do not replay blindly; can create duplicate documents |

If an operation is non-idempotent, inspect source/destination state, use idempotency keys, deduplicate events, or redesign the operation before replaying.

### 7.3. Checking State Alone Is Not Always Enough

Doing a `GET` by ID can help confirm whether an item was written, but:

- You must use the exact index/alias and routing.
- Another writer may have modified the document after the initial operation.
- Matching payloads alone do not prove the event ID/owner/version matches without business metadata.
- A successful `GET` does not prove external side effects (sending email, billing, emitting events) happened only once.

Store event IDs, source versions, or normalized payload hashes in appropriate document metadata for reconciliation. Do not log full sensitive data purely to support retries.

### 7.4. Versioning Contract for Entity State

A robust design for a search read model:

1. The transactional source emits events carrying `entity_id` and a monotonically increasing `source_version`.
2. The worker builds a **full snapshot** of the latest state.
3. The Index API writes with a stable ID and external versioning.
4. If an older event arrives late, Elasticsearch rejects the lower version.
5. The worker distinguishes stale-version conflicts from other errors and can verify that the target already holds a higher version.
6. Deletes are represented by versioned events and tombstones/retention rules so stale upserts cannot resurrect deleted documents.

This is a data-lifecycle design pattern; simply adding a `source_version` field to JSON without enforcing it in write rules provides no guarantee.

## 8. Dead-Letter Queue and Replayability

### 8.1. When Should an Item Go to the DLQ?

A DLQ (dead-letter queue) stores items that cannot be processed automatically under current policies, such as:

- Exhausted retry attempts or exceeded deadlines.
- Mapping/parse/validation errors requiring data fixes.
- Unresolved conflicts that cannot be auto-resolved.
- Missing permissions or misconfigured index/alias requiring operator action.
- Oversized payloads or schema incompatibilities.
- Timed-out items whose outcome cannot be safely verified.

Do not send every 429 straight to the DLQ on the first failure; transient errors belong in the retry queue first. Conversely, do not leave permanent mapping errors looping in the retry queue, where they waste resources without any chance of self-healing.

### 8.2. Information to Store

A DLQ envelope might include:

| Field | Purpose |
|---|---|
| `event_id` / `correlation_id` | Identify and correlate the item |
| Operation + target | Know the original action and index/alias |
| `_id` + routing | Replay to the exact document and shard |
| Payload or payload reference | Reconstruct the request |
| Error type/status/reason | Diagnose the root cause |
| Attempt count + timestamps | Track retry history and deadlines |
| Source version | Detect stale vs. newer versions |
| Schema/transform version | Know which logic generated the payload |
| Replay status/owner | Track remediation workflow |

Protect the DLQ like production data: payloads can contain PII, tokens, or sensitive business information. Apply encryption, access control, retention limits, and masking as appropriate. For oversized payloads, store a reference to a secured object store rather than duplicating raw blobs everywhere.

### 8.3. Replay Must Be Controlled

Before replaying from a DLQ:

1. Identify and fix the root cause.
2. Verify target mappings, aliases, permissions, and schemas.
3. Check whether the item is still valid or has been superseded/deleted at the source.
4. Compare source versions so stale data does not overwrite newer state.
5. Select the right action: `create`, `index`, `update`, or `delete`.
6. Test on a small sample and inspect every item response.
7. Monitor results and mark items as replayed.

Never dump an entire DLQ back at full speed right as a cluster recovers; doing so can trigger another overload wave. Apply rate limiting and batch sizing just like regular ingestion.


## 9. REST API Lab: Observing Partial Failures and Building a Retry Batch

This lab creates a new index `bulk_retry_demo`. You need permissions to create indices, write, search, and manage documents in a practice environment. Errors are triggered intentionally for learning; never run this on production indices.

### 9.1. Step 1 — Create a Mapping with Numeric Fields

~~~http
PUT /bulk_retry_demo
{
  "mappings": {
    "properties": {
      "event_id": { "type": "keyword" },
      "product_id": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "source_version": { "type": "long" }
    }
  }
}
~~~

### 9.2. Step 2 — Pre-Create an ID to Test a `create` Conflict

~~~http
PUT /bulk_retry_demo/_create/P-200?refresh=wait_for
{
  "event_id": "evt-P-200-v1",
  "product_id": "P-200",
  "price_vnd": 160000,
  "source_version": 1
}
~~~

Document P-200 now exists. The upcoming bulk `create` for the same ID will return a conflict.

### 9.3. Step 3 — Send a Bulk Request Containing Both Successes and Failures

In Dev Tools, send valid NDJSON:

~~~http
POST /bulk_retry_demo/_bulk?refresh=wait_for
{ "index": { "_id": "P-100" } }
{ "event_id": "evt-P-100-v1", "product_id": "P-100", "price_vnd": 950000, "source_version": 1 }
{ "index": { "_id": "P-101" } }
{ "event_id": "evt-P-101-v1", "product_id": "P-101", "price_vnd": "not-a-number", "source_version": 1 }
{ "create": { "_id": "P-200" } }
{ "event_id": "evt-P-200-v2", "product_id": "P-200", "price_vnd": 140000, "source_version": 2 }
{ "index": { "_id": "P-102" } }
{ "event_id": "evt-P-102-v1", "product_id": "P-102", "price_vnd": 220000, "source_version": 1 }
~~~

Expected outcomes:

| ID | Result | Classification |
|---|---|---|
| P-100 | Success | Complete, do not retry |
| P-101 | Numeric parse error, typically 400 | Data error, DLQ / fix payload |
| P-200 | Duplicate create, 409 | Conflict; inspect event/payload |
| P-102 | Success | Complete, do not retry |

The Bulk response will typically report `errors: true` and `items` for all four actions, while the outer HTTP status can still be 200. Inspect every item to confirm the exact output on your running version.

### 9.4. Step 4 — Build a Retry Batch Containing Only Retryable Items

In the batch above **no 429 item occurred**, so do not resend P-100 or P-102. P-101 has a permanent data error and P-200 is a conflict, so neither should be retried unchanged.

Suppose under load another item returned 429 with metadata:

~~~json
{
  "index": {
    "_index": "bulk_retry_demo",
    "_id": "P-103",
    "status": 429,
    "error": {
      "type": "es_rejected_execution_exception",
      "reason": "rejected execution due to temporary load"
    }
  }
}
~~~

Then the retry batch contains only P-103:

~~~http
POST /bulk_retry_demo/_bulk?refresh=wait_for
{ "index": { "_id": "P-103" } }
{ "event_id": "evt-P-103-v1", "product_id": "P-103", "price_vnd": 320000, "source_version": 1 }
~~~

This is a simulated response illustrating the retry branch. Never intentionally overload a production cluster to trigger 429s. In a real worker, the retry batch must also preserve routing, pipeline, version, and any other metadata from the original action.

### 9.5. Step 5 — Reconcile Documents After Processing

~~~http
GET /bulk_retry_demo/_search
{
  "query": {
    "match_all": {}
  },
  "sort": [
    { "product_id": "asc" }
  ]
}
~~~

Verify:

- P-100 and P-102 are present.
- P-101 is absent due to the invalid payload type.
- P-200 still holds the original document with `evt-P-200-v1` and `price_vnd=160000`; `create` v2 did not overwrite it.
- P-103 appears only after the simulated retry action succeeds.

Do not declare a retry successful simply because resending the request did not throw an exception; read the item response and verify state.

### 9.6. Step 6 — Practice Creating a DLQ Record

An illustrative DLQ record for P-101:

~~~json
{
  "event_id": "evt-P-101-v1",
  "target": "bulk_retry_demo",
  "operation": "index",
  "document_id": "P-101",
  "source_version": 1,
  "error_type": "mapper_parsing_exception",
  "status": 400,
  "attempt": 1,
  "resolution": "pending_data_correction"
}
~~~

This record is an example schema, not a required Elasticsearch API structure. DLQs are commonly implemented using a Kafka topic, message queue, database, or dedicated operational store. Once the price is corrected to a valid number, replay the item using its original ID/version and verify the item response.

### 9.7. Step 7 — Test Idempotency with the Same ID

Resend the same full-source Index API request for P-100:

~~~http
PUT /bulk_retry_demo/_doc/P-100?refresh=wait_for
{
  "event_id": "evt-P-100-v1",
  "product_id": "P-100",
  "price_vnd": 950000,
  "source_version": 1
}
~~~

The final state of P-100 remains the same payload, even though re-indexing increments the internal version. This demonstrates **final-state idempotency** when payloads are identical. If an event version 2 had already been written first and version 1 replayed later, the state could regress without external versioning or ordering.

## 10. Implementation Example in an Application Worker

### 10.1. End-to-End Pseudocode

~~~text
while worker is running:
    batch = collectUntil(maxItems, maxBytes, flushInterval)

    try:
        response = bulkClient.send(batch)
    catch timeoutOrDisconnect:
        for item in batch:
            if item.isSafeToReplay:
                scheduleWithBackoff(item)
            else:
                enqueueForReconciliation(item)
        continue

    retryItems = []
    conflictItems = []
    failedItems = []

    for position, itemResult in response.items:
        original = batch[position]

        if isSuccessful(original.operation, itemResult):
            markDone(original)
        else:
            decision = classify(original, itemResult)

            if decision == RETRYABLE:
                retryItems.add(original.withAttemptIncremented())
            else if decision == CONFLICT:
                conflictItems.add(original.withError(itemResult.error))
            else:
                failedItems.add(original.withError(itemResult.error))

    scheduleRetryWithJitter(retryItems)
    resolveConflictByBusinessRule(conflictItems)
    writeToDeadLetterQueue(failedItems)
~~~

This is a logic skeleton, not copy-pasteable code. The Java API Client, Spring Data Elasticsearch, and message consumer frameworks expose different response types and retry primitives. Always inspect per-item results rather than only catching request-wide exceptions.

### 10.2. Keep the Retry Queue Separate from the Main Queue

A useful topology:

- **Main queue:** new events arriving in source order.
- **Retry queue:** transient failures scheduled with an eligible retry timestamp.
- **Conflict queue:** items requiring re-read, merge, or version reconciliation.
- **DLQ:** items that cannot be auto-processed or have exhausted their retry budget.

If items for the same entity require strict ordering, retrying an older item may need to block newer items for the same key or use source versions to protect ordering. Not every system needs global FIFO; usually ordering **per entity key** or an equivalent version rule is what matters.

### 10.3. Do Not Let Retries Break Ordering

Example:

~~~text
Event P-101 v10: price = 100
Event P-101 v11: price = 90

v10 gets 429, enters retry queue.
v11 succeeds immediately.
v10 retry succeeds later.
~~~

With an unversioned Index API, the final state reverts to price 100. Ways to prevent this:

- External versioning with monotonically increasing source versions.
- Indexing only the latest snapshot on retry rather than the stale event payload.
- Serializing processing per entity key.
- Discarding stale events after inspecting the current version.

Choose the approach matching your ordering and throughput requirements; never assume exponential backoff automatically preserves data ordering.

### 10.4. Observability for the Retry Pipeline

Track at least:

| Metric / log | Used for |
|---|---|
| Bulk request count, actions/request, bytes/request | Monitoring batch sizes and throughput |
| Item success/failure by operation/status/error type | Separating data errors from cluster errors |
| 429 rate, rejections, retry queue depth | Detecting backpressure |
| Retry attempts and elapsed time | Seeing how long items stay stuck |
| DLQ count/age and replay results | Tracking errors requiring intervention |
| Timeout/unknown outcome count | Measuring replay risk exposure |
| Version conflicts and duplicate creates | Checking ordering and deduplication |
| Indexing latency and end-to-end lag | Evaluating search freshness SLAs |

Logs should include correlation ID, event ID, index/alias, operation, ID/routing where permitted, status, and error type. Mask or strip PII, credentials, and sensitive payloads. Do not use document IDs or event IDs as unbounded-cardinality metric labels; keep fine-grained IDs in logs/traces and use bounded labels for metrics.


## 11. Designing a Retry Policy by Workload

### 11.1. Sample Decision Table

| Signal | Default decision | Conditions to verify |
|---|---|---|
| Item succeeded 2xx | Mark complete | Did the operation result achieve the desired state? |
| Item 429/rejected | Retry with backoff + jitter | Lower concurrency/batch size, deadline still valid |
| 502/503/504 at request level | Outcome may be unknown | Idempotency, commit state, retry budget |
| Timeout/disconnect | Unknown outcome | Do not replay unsafe operations before reconciling |
| 400 mapping/parse | DLQ | Fix source/transform/mapping before replay |
| 401/403 | Stop automatic retries or trip circuit breaker | Credentials, roles, target |
| 409 duplicate create | Resolve conflict | GET and compare event ID/version/payload |
| 409 optimistic concurrency | Re-read and merge/recompute | Fresh token and business write rules |
| 413 payload too large | Split batch / adjust payload | By byte size; handle oversized documents separately |
| Delete not found | May count as complete per desired state | Is auditing or owner/routing verification required? |

This is a starting policy. Production systems should allow tuning by operation, error type, and SLA targets. Do not write a single blanket rule like `if status >= 500 then retry` for every item.

### 11.2. Retry Budget and Circuit Breaker

A **retry budget** caps total resources spent on retries—for example, the ratio of retry requests to fresh requests or retry bytes within a time window. During cluster incidents, retries must not consume all capacity and starve new traffic.

A client/worker-side **circuit breaker** can pause outgoing requests when error rates or latency cross a threshold, wait briefly, and probe recovery in a controlled manner. This protects both client and cluster; do not confuse it with Elasticsearch's internal memory circuit breakers.

A strong policy combines:

- Per-item max attempts and deadline.
- Bounded retry queues and pending item counts.
- Rate/concurrency limits covering both fresh requests and retries.
- A circuit breaker for widespread outages.
- Gradual ramp-up after recovery to avoid post-outage traffic spikes.

### 11.3. Batch Sizing and Retry Granularity

Bulk size should be tuned based on throughput, bytes, processing time, and error rate:

- Batches too small: higher HTTP and metadata overhead.
- Batches too large: memory/heap pressure, high latency, timeouts, and costly retries.
- Batches with very large documents: byte size grows even when action count is low.
- Retrying entire batches: risks repeating operations that already succeeded.

One common implementation accumulates items until hitting `maxActions`, `maxBytes`, or `flushInterval`. On `413`, split the batch; when `429` rises, reduce concurrency or batch size. Tune using real workload measurements rather than hardcoding one size for every cluster.

### 11.4. Preserving Per-Entity Ordering When Business Rules Require It

Not every item is independent. If two events update the same product, retrying an older event after a newer one can regress state. Approaches include:

- Partitioning messages by entity ID to keep per-partition ordering.
- External versioning driven by source versions.
- Dropping stale events and indexing the latest snapshot from the source.
- Blocking later events for the same entity until the earlier event resolves.

Enforcing global ordering across an entire stream hurts throughput; usually ordering **per aggregate/entity key** is enough. Match the mechanism to consistency requirements without introducing unnecessary global locks.

## 12. Self-Check Exercises

### Exercise 1 — Selecting Items to Retry

A Bulk response has four items:

| Item | Operation | Status | Error |
|---|---|---:|---|
| A | index | 201 | None |
| B | index | 429 | temporary rejection |
| C | create | 409 | document already exists |
| D | index | 400 | mapper parsing error |

**Question:** Which item goes straight into the retry queue?

**Answer:** B. A already succeeded. C requires duplicate/conflict verification. D requires fixing the payload or mapping before replay.

### Exercise 2 — Why Not Retry the Entire Batch?

A batch of 100 items has 97 successes and 3 items with 429. What are the risks of resending all 100 items?

**Answer:** Resending already-succeeded items wastes load and can trigger duplicate side effects on updates/creates/deletes or regress versions. Retry only the 3 transient failures when full per-item responses are available.

### Exercise 3 — Computing Backoff

Given `baseDelay=250ms` and `maxDelay=4s`, calculate the pre-jitter delay bounds for the first four retries.

**Answer:** 250 ms, 500 ms, 1,000 ms, and 2,000 ms. Full jitter picks a random duration from 0 up to each bound. Later retries are capped at 4,000 ms.

### Exercise 4 — Timeout After a Bulk Request

A worker sends 50 items and times out before receiving a response. Should it immediately resend all 50?

**Answer:** Not automatically. The outcome could be unprocessed, partially processed, or fully processed. Rely on stable IDs/versioning/idempotency; for unsafe operations, reconcile state before replaying.

### Exercise 5 — `create` Returns 409 After Timeout

Event `evt-900` is sent via the Create API with `_id=evt-900`. The client times out, retries, and gets 409.

**Question:** Can the event immediately be marked complete?

**Answer:** Not yet. `GET` the document with the proper index and routing, then compare event ID, source version, and payload/checksum. Treat it as a valid duplicate only if it matches the exact same event; if payloads differ, route to conflict/DLQ.

### Exercise 6 — Counter Updates

A script incrementing `sold_count += 1` is resent due to a timeout. Why could it increment twice? Propose a safer alternative.

**Answer:** The first request may have committed even though the client never saw the response. Use an event ID with deduplication, versioning, and applied-event tracking; or recompute the absolute value from the source of truth and write a full versioned snapshot.

### Exercise 7 — Retry Causing Version Regression

Version 21 of a product is already in Elasticsearch. A retry of version 20 later succeeds because no version check was used.

**Answer:** State regressed. Use external versioning or per-entity ordering rules, reject stale events, and handle conflicts as an explicit branch.

### Exercise 8 — How Does 413 Differ from 429?

**Answer:** 429 signals backpressure/temporary rejection and can be retried after backoff and load reduction. 413 indicates the request/payload is too large; you must split batches or handle oversized documents separately. Resending an unchanged 413 request will not help.

## 13. Pre-Production Retry Pipeline Checklist

- [ ] Read `errors` and every element of `items`, never relying on HTTP 200 alone.
- [ ] Correlate item responses with request operations in exact positional order.
- [ ] Retry only classified transient failures; route conflicts through business logic.
- [ ] Preserve original operation metadata, ID, routing, version, and required payload in retry batches.
- [ ] Enforce exponential backoff, jitter, max attempts, and deadlines.
- [ ] Lower concurrency/batch size on 429s; prevent retry storms.
- [ ] Use stable IDs or idempotency keys for replayable operations.
- [ ] Enforce versioning/ordering so stale retries cannot overwrite newer state.
- [ ] Distinguish timeouts/unknown outcomes from responses containing item errors.
- [ ] Maintain a retry queue, DLQ, remediation workflow, and controlled replay process.
- [ ] Protect payloads, credentials, and sensitive data in logs and DLQs.
- [ ] Measure 429 rates, per-item errors, queue age, retry attempts, DLQ depth, indexing lag, and latency.
- [ ] Test partial success, duplicate creates, timeouts, out-of-order events, and mapping failures.

## 14. Key Takeaways

The Bulk API processes multiple operations in a single request, **without creating an atomic batch transaction**. One response can simultaneously contain successes, failures, and conflicts. Consequently, workers must classify each item individually, retry only recoverable failures, and preserve all required metadata.

**Exponential backoff + jitter** relieves pressure on an overloaded cluster; **retry budgets, deadlines, and concurrency caps** prevent workers from triggering retry storms. **Idempotency, stable IDs, and versioning** protect data integrity across retries, timeouts, and out-of-order delivery. **Conflict resolution and DLQs** ensure unretryable cases are handled transparently.

A reliable pipeline is not the one that retries the most; it is the one that knows **which items succeeded, which need retrying, which require fixing, and which have indeterminate commit states**.

## Official References

- [Elasticsearch — Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk): NDJSON, action metadata, and per-item responses.
- [Elasticsearch — Tune for indexing speed](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/indexing-speed): batch size, concurrency, and indexing optimization.
- [Elasticsearch — Index API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-index): IDs, versioning, and document writes.
- [Elasticsearch — Create API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-create): create-only semantics and conflicts when an ID exists.
- [Elasticsearch — Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control): sequence numbers and primary terms.
- [Elasticsearch — Update API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-update): partial updates and `retry_on_conflict`.
- [Elasticsearch — Error handling in clients](https://www.elastic.co/docs/reference/elasticsearch/clients): client guidance and library-specific error handling.
