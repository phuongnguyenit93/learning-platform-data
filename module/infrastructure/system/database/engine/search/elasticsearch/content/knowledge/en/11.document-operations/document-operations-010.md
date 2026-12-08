# Handling Conflicts, Timeouts, and Retried Requests

**Chapter:** Document Operations  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Lesson scope:** Safely handling document index, update, and delete operations via the Elasticsearch REST API when multiple writers act concurrently, networks drop, clients time out, or requests are retried. Connects optimistic concurrency control, `_seq_no`/`_primary_term`, `retry_on_conflict`, idempotency, the Bulk API, near real-time search, and Java/Spring Data Elasticsearch integration.

## 1. Why Can't Success, Conflict, and Timeout Be Handled the Same Way?

Suppose a product sync service sends a request to decrement inventory:

~~~text
Product SKU-42: stock = 10
Application sends operation: decrement stock by 1
Elasticsearch processes it successfully, yet network drops before app receives response
Application doesn't know whether the operation ran and resends it
If subtraction runs again: stock may become 8 instead of 9
~~~

In another scenario, two services read the same older document version and concurrently write new values. If both write unconditionally, the later operation can overwrite the earlier operation's data.

Two distinct problems must be solved:

1. **Concurrent write conflict:** Someone modified the document since the application read it. You must detect that the write precondition no longer holds, read the latest state, and decide how to proceed.
2. **Ambiguous outcome state:** A request may have reached the server and been applied while the response was lost. You must know whether resending is safe and how to reconcile the outcome.

An **HTTP 409** signals that a conflict precondition was not met; it does not mean Elasticsearch is slow or that you should wait randomly and resend the exact same payload. Conversely, a **client timeout** does not prove the operation failed; never treat it as equivalent to `409`.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish `index`, `create`, `update`, `delete`, and Bulk actions by their overwrite/duplication risks.
- Use `if_seq_no` and `if_primary_term` to guard conditional writes.
- Accurately explain the Update API's `retry_on_conflict` and what it **does not** guarantee.
- Differentiate connect timeouts, response timeouts, Elasticsearch-side `timeout` bounds, and requests applied despite lost responses.
- Design idempotent requests using stable `_id` values, operation IDs, and source versions where appropriate.
- Inspect per-item Bulk API errors, retry only what is appropriate, and avoid duplicate documents.
- Build a Java/Spring Data Elasticsearch layer with deadlines, backoff, observability, and failure-scenario tests.

## 2. Lifecycle of a Document Write Operation

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Java / Spring API
    participant H as HTTP client / gateway
    participant P as Elasticsearch primary shard
    participant R as Replica shard
    C->>H: PUT /catalog/_doc/SKU-42
    H->>P: Forward request
    P->>P: Check write preconditions & apply operation
    P->>R: Replicate operation
    R-->>P: Acknowledge per replication mechanics
    P-->>H: Write outcome + metadata
    H-->>C: HTTP response or lost/timeout
~~~

This conceptual diagram omits internal Elasticsearch steps. The response can be lost **after** the primary has applied the write; some replica failures are also reflected in write metadata. Therefore clearly separate:

- **Request failed to establish connection:** usually not sent over that connection, though check for implicit client retries or alternate network paths.
- **Request sent without receiving a response:** outcome is **unknown**.
- **Received HTTP 2xx with valid payload:** Elasticsearch accepted the operation per API contract; still inspect result fields and shard status.
- **Received HTTP error with payload:** check status code, error type, and operation; not every error is retryable.

### Do Not Conflate Writing with Searching

Elasticsearch is a near real-time search engine. A successful document write **does not guarantee** an immediate `_search` sees the change: search needs an appropriate refresh. Conversely, `GET /{index}/_doc/{id}` supports real-time GET by default and helps inspect a single document's state.

`refresh=wait_for` waits until changes become visible to search; it **does not** make a write request an exactly-once operation, nor is it a backup mechanism or a transaction with an external database.

## 3. Document Operations Have Different Retry Properties

| API / Operation | Meaning | Resending Same Request After Lost Response | Risk |
|---|---|---|---|
| `PUT /index/_doc/{id}` | Index/replace document content by `_id` | Can converge to the same content if no other writer intervenes and payload is unchanged | A late retry can overwrite a newer version |
| `PUT /index/_create/{id}` | Create only when `_id` is absent | Retry may return `409` if the first attempt succeeded | `409` could also mean another record already existed; reconcile |
| `POST /index/_doc` | Create document with auto-generated ID | **Do not retry blindly** without an ID/dedup key | Easily creates duplicate documents |
| `POST /index/_update/{id}` with `doc` | Apply a partial update | May converge to same final state in some cases | Can overwrite concurrent changes; not inherently idempotent |
| `POST /index/_update/{id}` with increment/decrement script | Server-side read-modify-write | **Unsafe to resend raw request after timeout** | Increments/decrements twice if the first attempt applied |
| `DELETE /index/_doc/{id}` | Delete document by ID | Repeating generally converges to absent state | If another writer recreates it in between, retry could delete newer data |
| Bulk `index`, `create`, `update`, `delete` | Multiple operations in one HTTP call | Must evaluate **each item** and its operation safety | Response can partially succeed; losing entire response creates ambiguity |

**Idempotent** means applying the same operation multiple times yields the same target state as applying it once under specific assumptions. It does **not** mean Elasticsearch guarantees processing the request once, avoids duplicate logs, or prevents intermediate state changes.

## 4. Version Conflicts and Optimistic Concurrency Control

A single document can be modified by many actors: sync services, admins, background jobs, or external webhooks. If two actors read the same value and then write back, **lost updates** can happen.

Example:

~~~text
T0: Product SKU-42 has price_cents=100000 and stock=10
T1: Worker A reads SKU-42
T2: Worker B reads SKU-42
T3: Worker A writes price_cents=90000
T4: Worker B sends the whole old document, changing only stock=9
Result without protection: price_cents may revert to 100000
~~~

Elasticsearch provides **optimistic concurrency control (OCC)** via two metadata fields:

- `_seq_no` (**sequence number**): operation sequence assigned by the primary shard during write management.
- `_primary_term`: primary shard generation, incrementing on relevant primary transitions.

Combining `if_seq_no` and `if_primary_term` ensures a write executes **only if the document remains at the exact version observed by the client**. If it changed, Elasticsearch returns a **version conflict**, typically HTTP `409 Conflict`.

### 4.1. Reading Metadata Before Writing

~~~http
GET /catalog-operations-lab/_doc/SKU-42
~~~

Abbreviated illustrative response:

~~~json
{
  "_index": "catalog-operations-lab",
  "_id": "SKU-42",
  "_version": 1,
  "_seq_no": 7,
  "_primary_term": 1,
  "found": true,
  "_source": {
    "sku": "SKU-42",
    "price_cents": 100000,
    "stock": 10
  }
}
~~~

**The numbers `7` and `1` are illustrative only.** When practicing, take actual `_seq_no` and `_primary_term` values from your response; never copy these numbers onto another cluster.

### 4.2. Conditional Write

~~~http
PUT /catalog-operations-lab/_doc/SKU-42?if_seq_no=7&if_primary_term=1
{
  "sku": "SKU-42",
  "price_cents": 90000,
  "stock": 10
}
~~~

If the current version still matches the precondition, the operation is accepted. If another writer modified the document, Elasticsearch returns a conflict; the client must **re-read the newer version and resolve business rules** rather than arbitrarily swapping in a different `if_seq_no`.

### 4.3. How Does `_version` Differ from `_seq_no`/`_primary_term`?

`_version` reflects the document's version and serves certain update mechanisms, yet for modern concurrent writes, the `_seq_no` + `_primary_term` pair is the recommended OCC mechanism for conditional operations.

For source streams carrying monotonically increasing version numbers, Elasticsearch also supports **external versioning** on certain Index APIs. Use it only when event ordering, version policies, and API constraints are clearly understood. Never confuse MySQL/Kafka external versions with Elasticsearch's internal sequence numbers.

### 4.4. How Should Conflicts Be Handled?

| Business Case | Appropriate Action |
|---|---|
| Admin edits product details | Re-read, show conflict, or perform controlled field merge |
| Syncing full snapshots from a data source | Compare source version; skip stale events or reload latest state |
| Partial update without overwriting other fields | Consider Update API, OCC, and explicit merge rules |
| Non-critical counter without strict exactly-once | Consider script/atomic updates with appropriate retry rules |
| Inventory deduction, payments, quotas | Use a transactional source of truth with proper guarantees; never rely solely on Elasticsearch retries |

Conflicts can signal that the system is **protecting data** rather than suffering an infrastructure failure. A rising 409 rate indicates contention among writers, which should not be masked with infinite retries.

## 5. Update API's `retry_on_conflict`: Useful Yet Limited

The Update API internally reads current state, applies changes, and reindexes the document. If a conflict arises during that window, Elasticsearch can retry the operation **server-side** via `retry_on_conflict`.

~~~http
POST /catalog-operations-lab/_update/SKU-42?retry_on_conflict=3
{
  "script": {
    "source": "ctx._source.views += params.increment",
    "lang": "painless",
    "params": {
      "increment": 1
    }
  }
}
~~~

This query assumes `views` is an existing numeric field. `retry_on_conflict=3` allows Elasticsearch to retry the update upon concurrent write conflicts up to the specified limit. It **does not** mean:

- The client can safely resend this request endlessly after timeouts.
- Elasticsearch deduplicates two HTTP requests with identical bodies.
- Every increment is applied only once if the first response is lost.
- Network failures, missing permissions, bad mappings, or cluster overload are fixed.

**Critical boundary:**

- *Internal retry on conflict:* a single in-flight Update API request re-reads the newer version and re-runs the update to avoid writing over stale state.
- *Client retry after missing response:* this is **a brand-new request**. If the prior attempt already applied, a `+1` script can execute **a second time**.

If business logic needs exactly-once semantics per event, implement **durable tracking of processed event identifiers**; never rely solely on `retry_on_conflict`.

### 5.1. Partial Updates and Lost Update Risk

~~~http
POST /catalog-operations-lab/_update/SKU-42
{
  "doc": {
    "price_cents": 90000
  }
}
~~~

A partial update modifies only specified fields (per Update API merge semantics), which is safer than resending the whole document when only changing a price. Still, two actors modifying **the same field** need a conflict, timestamp, or version policy.

Using `doc_as_upsert` or `upsert` when a document is absent must be designed carefully: it turns a missing-document error into document creation rather than acting as a general conflict resolution tool.

### 5.2. Comparing Two Layers of Retries

| Retry Type | Who Executes It? | When Appropriate? | Does Not Solve |
|---|---|---|---|
| `retry_on_conflict` | Elasticsearch inside one Update API call | Write contention on one document where the update safely reapplies onto a fresh copy | Duplicate HTTP requests sent after timeouts |
| Java client HTTP retry | Application / transport | Transient failures, safe-to-replay actions, remaining deadline | Exactly-once for scripts with side effects |
| Bulk per-item retry | Application after reading item responses | Individual items hitting transient failures safe to replay | Ambiguous items when the whole Bulk response was lost |
| Gateway / broker retry | Infrastructure outside app | Per system contract | Can multiply call attempts if uncoordinated |

## 6. Client-Side Timeouts vs. Elasticsearch-Side Timeouts

Multiple clocks govern the write path:

~~~mermaid
flowchart LR
    A["Business deadline"] --> B["Gateway timeout"]
    B --> C["HTTP client: connect/response timeout"]
    C --> D["Elasticsearch write API: ?timeout=..."]
    D --> E["Shard availability / cluster coordination"]
~~~

These timers are not equivalent:

| Mechanism | What It Bounds | On Expiration |
|---|---|---|
| Client connect timeout | Time to establish TCP/TLS connection to endpoint | Client reports connection error |
| Client read/response timeout | Time waiting for response data per library semantics | Client receives no response; write outcome may be unknown |
| Application total deadline | Total time the user/business workflow can wait | Stop continuing/retrying once budget is spent |
| Gateway/load-balancer timeout | Time intermediary waits on upstream | May return HTTP 504 or close connection |
| Index/Update/Delete API `timeout` | Server-side wait for specific conditions such as active shards or cluster metadata per API | May return an error; **not** a byte-by-byte total request cap |
| `wait_for_active_shards` | Number of active shard copies required before starting write | Waits up to `timeout` or fails if unmet |
| `refresh=wait_for` | Wait for refresh making change searchable | Can prolong request duration; does not replace transactions/dedup |

In the Search API, `timeout` also relates to search execution and can produce partial results. **Never apply `_search` timeout semantics to `PUT /_doc` or the Bulk API.**

### 6.1. Example Using curl

~~~bash
curl --silent --show-error \
  --connect-timeout 2 \
  --max-time 5 \
  -X PUT \
  -H 'Authorization: ApiKey <API_KEY>' \
  -H 'Content-Type: application/json' \
  'https://es.example.internal:9200/catalog-operations-lab/_doc/SKU-42?timeout=3s&wait_for_active_shards=1' \
  --data '{"sku":"SKU-42","price_cents":100000,"stock":10,"views":0}'
~~~

In this example:

- `--connect-timeout 2` and `--max-time 5` belong to **curl**, not Elasticsearch.
- `timeout=3s` is an **Elasticsearch write-API parameter**, not a hard ceiling for the entire HTTP call.
- `wait_for_active_shards=1` requires the primary shard to be active before proceeding; it does not mean all replicas finished or data is backed up.
- If curl terminates with a timeout, **never conclude** the document definitely was not created/overwritten.

`<API_KEY>` and domain are placeholders. Use proper authentication/TLS and avoid leaking real API keys into shell history or logs.

### 6.2. Write Succeeds Yet a Replica Fails

The Index API can return `_shards` metadata showing how many shard copies succeeded or failed. Check `result`, `_seq_no`, `_primary_term` (when present), and `_shards` in the response to assess status per API contract.

A primary succeeding while a replica fails **does not mean** the primary lacks the document. Replica recovery and durability/availability guarantees must be monitored independently from individual write status.

## 7. Unknown State When a Response Is Lost

This is the most dangerous scenario for clients with automatic retries:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as Elasticsearch
    C->>E: POST _update/SKU-42 (views += 1)
    E->>E: Updated views to 11
    E--xC: Response lost on network
    Note over C,E: Client times out, unsure whether write applied
    C->>E: Retry same script (views += 1)
    E->>E: views becomes 12
    E-->>C: HTTP 200
    Note over C,E: Two mutations from one user intent
~~~

Applications must treat this outcome as **UNKNOWN**, never defaulting to `FAILED`. Below are three design patterns:

### 7.1. Writing Full State with a Deterministic `_id`

When an Elasticsearch record is a projection of a trusted source, each sync should send the **current full state snapshot** using a deterministic `_id`:

~~~http
PUT /catalog-operations-lab/_doc/SKU-42
{
  "sku": "SKU-42",
  "price_cents": 90000,
  "stock": 10,
  "views": 11
}
~~~

If no other writer intervenes and content is unchanged, resending converges to the same desired state. However, if a newer operation updated `views=12` in between, retrying an old payload can **revert data backwards**. Therefore, snapshot idempotency needs **source ordering/versioning** or proper OCC.

### 7.2. Using `op_type=create` or `_create` for Immutable Events

When every event has a unique ID and must never be overwritten, use `_create`:

~~~http
PUT /catalog-operations-lab/_create/event-2026-001
{
  "sku": "SKU-42",
  "event_type": "PRICE_CHANGED",
  "price_cents": 90000
}
~~~

If the first response was lost, retrying the same ID may return HTTP 409 because the document already exists. **This can indicate the event was already written**, yet you must confirm the existing document belongs to that exact event (comparing hashes/payload/operation ID) rather than blindly treating all 409s as success.

Immutable event documents help with auditing or basic deduplication, though creating an event in Elasticsearch does not create an atomic transaction with MySQL, a broker, or external systems.

### 7.3. Reconciling via Query After Timeout

~~~http
GET /catalog-operations-lab/_doc/SKU-42
~~~

Real-time GET usually observes new states sooner than search. Still, seeing `stock=9` does not prove **your timed-out request** wrote that value: a concurrent request could also have produced the same value. For strong guarantees, attach an **operation ID**, source version, or durable audit log.

A well-structured sync payload:

~~~json
{
  "sku": "SKU-42",
  "price_cents": 90000,
  "stock": 10,
  "source_revision": 184,
  "last_sync_event_id": "product-42-rev-184"
}
~~~

`source_revision` and `last_sync_event_id` are **application-defined fields**, not automatic Elasticsearch metadata. They help investigate retried requests, yet still require write preconditions and ordering rules so stale records cannot overwrite newer ones.

## 8. Designing Retries by Error Class, Not Gut Feeling

| Signal | Typical Meaning | Recommended Behavior |
|---|---|---|
| Valid HTTP 2xx | Operation accepted per response | Inspect `result`, metadata, and `_shards` as needed |
| HTTP 400 | Invalid request, mapping, or data type | Fix request/data; do not retry same payload endlessly |
| HTTP 401/403 | Unauthenticated or unauthorized | Fix auth/permissions; do not increase attempt counts |
| HTTP 404 | E.g. Update/Delete targeting missing document | Distinguish business cases: missing, deleted, wrong index/ID |
| HTTP 409 | Conflict from `_create` or OCC/version | Reconcile ID/version; re-read and merge/resolve if needed |
| HTTP 429 | Resource throttled or rejected due to overload per endpoint | Bounded retry with backoff/jitter, reduce concurrency; only if safe to repeat |
| HTTP 5xx | Transient server/gateway error **or** other failure | Inspect error type and state; never blindly retry every 5xx |
| HTTP 502/503/504 at gateway | Upstream error or timeout | May have reached Elasticsearch; verify idempotency before retrying |
| Connect/response timeout | Client did not receive timely reply | Assess certainty of transmission; treat ambiguous state as UNKNOWN |
| Bulk HTTP 200 with `errors=true` | Some Bulk items failed | Inspect `items`, classify per item, selectively retry |

**Three-question checklist before every retry:**

1. **Is it safe if the operation already ran?** Crucial for increments, decrements, scripts with side effects, or auto-generated IDs.
2. **Is the error recoverable?** Bad mappings, missing permissions, and business conflicts do not heal by waiting.
3. **Are deadline and retry budget still available?** If not, stop, return a clear status, and record for reconciliation.

### 8.1. Backoff, Jitter, and Attempt Caps

An illustrative policy for requests **proven safe to replay**:

- At most 2–3 total attempts including the initial try, based on deadline and priority.
- Exponential backoff with jitter to avoid thundering herds.
- Limit concurrent requests, connection pools, and in-flight Bulk items.
- Avoid stacking retries simultaneously across **gateway, HTTP client, service, and message broker** without accounting for multiplicative amplification.
- Respect server retry hints within application policy bounds.

For example, 3 layers each retrying 3 times multiplies actual call volume dramatically. Maintain a **retry budget at the orchestrating layer**.

### 8.2. Pseudocode for Java Applications

~~~java
// PSEUDOCODE: not compilable code or a specific client version's API.
WriteOutcome writeWithBoundedRetry(WriteCommand command, Deadline deadline) {
    int maxAttempts = 3;
    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        if (deadline.expired()) {
            return WriteOutcome.deadlineExceeded();
        }

        try {
            WriteResponse response = client.send(command, deadline.remaining());
            if (response.isSuccess()) {
                return WriteOutcome.applied(response.metadata());
            }

            if (response.status() == 409) {
                return WriteOutcome.conflict(response.error());
            }

            if (!response.isTransientFailure() || !command.isSafeToReplay()) {
                return WriteOutcome.failed(response.error());
            }
        } catch (ResponseTimeoutOrConnectionLost ex) {
            // The server may already have applied the operation.
            if (!command.isSafeToReplay()) {
                return WriteOutcome.unknown(ex);
            }
        }

        if (attempt < maxAttempts) {
            backoffWithJitterWithinDeadline(attempt, deadline);
        }
    }
    return WriteOutcome.retryBudgetExhausted();
}
~~~

`Deadline`, `WriteCommand`, `isSafeToReplay`, and `WriteOutcome` are **illustrative application-designed types**. Do not copy verbatim to compile. In real code, inspect parsed transport exceptions, HTTP codes, API responses, and library cancellation hooks.

Architectural takeaway: **safety to retry is a property of the operation and data contract**, not a default flag on an HTTP client.

## 9. Bulk API: Check Each Item, Not Just the HTTP Status

Bulk is used for high-volume indexing via Java clients, ingestion pipelines, or reindexing. One Bulk request is **not an all-or-nothing transaction** across documents.

Example:

~~~http
POST /_bulk
{"index":{"_index":"catalog-operations-lab","_id":"SKU-42"}}
{"sku":"SKU-42","price_cents":90000,"stock":10,"views":11}
{"create":{"_index":"catalog-operations-lab","_id":"SKU-99"}}
{"sku":"SKU-99","price_cents":220000,"stock":3,"views":0}
{"update":{"_index":"catalog-operations-lab","_id":"SKU-42","retry_on_conflict":2}}
{"doc":{"price_cents":89000}}
{"delete":{"_index":"catalog-operations-lab","_id":"SKU-old"}}
~~~

Bulk payloads are **NDJSON**; every action needs a metadata line and, except `delete`, a matching source/update line. Actual payloads must end with a newline and set `Content-Type: application/x-ndjson` in REST clients. Each item succeeds or fails independently.

Abbreviated illustrative response:

~~~json
{
  "took": 18,
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "catalog-operations-lab",
        "_id": "SKU-42",
        "status": 200,
        "result": "updated"
      }
    },
    {
      "create": {
        "_index": "catalog-operations-lab",
        "_id": "SKU-99",
        "status": 409,
        "error": {
          "type": "version_conflict_engine_exception",
          "reason": "Document already exists; illustrative text only"
        }
      }
    },
    {
      "update": {
        "_index": "catalog-operations-lab",
        "_id": "SKU-42",
        "status": 200,
        "result": "updated"
      }
    },
    {
      "delete": {
        "_index": "catalog-operations-lab",
        "_id": "SKU-old",
        "status": 404,
        "result": "not_found"
      }
    }
  ]
}
~~~

**This is mock JSON for learning how to read per-item results**, not a guaranteed output of the payload above. Delete's `404` status may be interpreted as having reached the desired "document absent" state in some workflows, though watch out for concurrent writers recreating it.

### 9.1. Bulk Retry Rules

1. **Valid Bulk response received:** check `errors`, then iterate `items` matched in order against original actions/payloads to identify failed items.
2. **Transient 429/503 on an item:** retry only items safe to repeat, using backoff and concurrency caps.
3. **400 mapping error:** fix the data or mapping rather than endlessly resending the same item.
4. **409 on `create`:** reconcile whether the document exists from an earlier attempt or due to an invalid/colliding ID.
5. **Non-idempotent script update:** never enqueue automatically for retry on transient errors without deduplication or state verification.
6. **Entire Bulk response lost:** you do not know which items succeeded; reconcile by ID/version/operation metadata or rebuild from authoritative source snapshots.

### 9.2. Do Not Arbitrarily Mix Retry Semantics in One Batch

A batch could mix relatively safe snapshot `index` commands, immutable event `create` commands, increment `update` commands, and `delete` commands. When a response is lost, **each group needs a different reconciliation strategy**. In critical systems, split batches by operation type and retryability, or attach sufficient business metadata to differentiate them.

### 9.3. `retry_on_conflict` in Bulk Updates

In Bulk, `retry_on_conflict` is set on the `update` **action metadata line**, for example:

~~~http
POST /_bulk
{"update":{"_index":"catalog-operations-lab","_id":"SKU-42","retry_on_conflict":3}}
{"doc":{"stock":9}}
~~~

It handles conflicts during execution of that Update API item; it does not make the entire Bulk request idempotent after a timeout.

## 10. Retries in Large-Scale Operations: `_update_by_query` and `_delete_by_query`

These two APIs scan many documents and apply updates/deletes across query matches. While running, concurrent writers can modify documents, causing version conflicts.

Example for test environments only:

~~~http
POST /catalog-operations-lab/_update_by_query?conflicts=proceed
{
  "query": {
    "term": {
      "status": "legacy"
    }
  },
  "script": {
    "source": "ctx._source.status = 'archived'",
    "lang": "painless"
  }
}
~~~

`conflicts=proceed` means **skip conflicted documents and continue processing remaining ones**, not auto-retry until all documents succeed. Inspect `version_conflicts`, `failures`, `updated`, `noops`, `total`, and related statistics in the response.

For `_delete_by_query`, the same holds: with `conflicts=proceed`, some matching documents may remain undeleted due to version conflicts. Never treat HTTP 200 as proof every intended document was processed.

If the client times out during a long-running operation, inspect async task mechanisms, task IDs, and job status via the Tasks API. Avoid restarting the whole job without checking how far the previous run got. For async tasks, manage task result retention and access privileges per policy.

## 11. Lab: Creating Conflicts and Testing Safe Retry Behavior

**Environment:** development/staging Elasticsearch where you have permission to create and delete a test index; use Kibana Dev Tools or a REST client. Never use production systems to force conflicts, timeouts, or network drops.

### Step 1 — Create the Test Index

~~~http
PUT /catalog-operations-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "price_cents": { "type": "long" },
      "stock": { "type": "integer" },
      "views": { "type": "long" },
      "status": { "type": "keyword" },
      "source_revision": { "type": "long" },
      "last_sync_event_id": { "type": "keyword" }
    }
  }
}

PUT /catalog-operations-lab/_doc/SKU-42?refresh=wait_for
{
  "sku": "SKU-42",
  "price_cents": 100000,
  "stock": 10,
  "views": 0,
  "status": "active",
  "source_revision": 1,
  "last_sync_event_id": "init-1"
}
~~~

One primary / zero replicas is a single-node lab configuration, not a production default.

### Step 2 — Read the `_seq_no`/`_primary_term` Pair

~~~http
GET /catalog-operations-lab/_doc/SKU-42
~~~

Record the **actual** `_seq_no` and `_primary_term` values from the response, calling them `S` and `T`. This is the reference version for the test.

### Step 3 — Simulate Two Writers Using the Same Version

First, substitute your real `S`/`T` values into the URL below:

~~~http
PUT /catalog-operations-lab/_doc/SKU-42?if_seq_no=<S>&if_primary_term=<T>
{
  "sku": "SKU-42",
  "price_cents": 90000,
  "stock": 10,
  "views": 0,
  "status": "active",
  "source_revision": 2,
  "last_sync_event_id": "price-2"
}
~~~

`<S>`/`<T>` are placeholders; **do not send them literally**. The first request succeeds assuming no other writer intervened. Next, resend **the same S/T pair** with different content:

~~~http
PUT /catalog-operations-lab/_doc/SKU-42?if_seq_no=<S>&if_primary_term=<T>
{
  "sku": "SKU-42",
  "price_cents": 100000,
  "stock": 9,
  "views": 0,
  "status": "active",
  "source_revision": 3,
  "last_sync_event_id": "stock-3"
}
~~~

The second request is expected to return **409 version conflict**, because S/T is no longer current. Do not change the second request into an unconditional write if your goal is protecting `price_cents=90000`.

### Step 4 — Handle the Conflict Deliberately

~~~http
GET /catalog-operations-lab/_doc/SKU-42
~~~

Fetch the new version and inspect current price, stock, and `source_revision`. Decide by business logic whether to deduct inventory on the **new state** or reject the change; then use the new OCC tokens or Update API with proper conditions.

**Do not copy an old `_source` and overwrite the whole document** unless you want to wipe out the other writer's changes.

### Step 5 — Test Update API and `retry_on_conflict`

~~~http
POST /catalog-operations-lab/_update/SKU-42?retry_on_conflict=3
{
  "script": {
    "source": "ctx._source.views += params.delta",
    "lang": "painless",
    "params": {
      "delta": 1
    }
  }
}

GET /catalog-operations-lab/_doc/SKU-42
~~~

Observe `views` increase by 1. If you resend the exact same request once more, `views` increases by another 1: **this illustrates the non-idempotency of addition**, not an Elasticsearch bug.

### Step 6 — Test `_create` with a Stable ID

~~~http
PUT /catalog-operations-lab/_create/event-demo-001
{
  "sku": "SKU-42",
  "status": "active",
  "last_sync_event_id": "event-demo-001"
}
~~~

Send the exact same request again. The second call should return **409** because the ID already exists. Run:

~~~http
GET /catalog-operations-lab/_doc/event-demo-001
~~~

Compare the event ID and source content. In real idempotency designs, a `_create` conflict is accepted as "event already applied" **only after verifying** the stored document represents the exact same intent.

### Step 7 — Safely Experiment with Client Timeouts

In a staging REST client, configure a tight client deadline to simulate missing a response, or use network-layer fault injection. **Do not assume a tiny write will always time out just by setting `timeout=1ms` in Elasticsearch.**

For observation, use a snapshot write with a deterministic `_id` (avoid increment/decrement scripts in lost-response tests). After the timeout:

1. Classify the client error: connect, read, total deadline, or gateway.
2. Call `GET /catalog-operations-lab/_doc/SKU-42` to inspect content and `last_sync_event_id`.
3. Classify as `UNKNOWN` if unconfirmed rather than declaring `FAILED`.
4. Retry only when the operation is safe across concurrent writers.
5. Keep a correlation ID to trace logs from the initial attempt.

### Step 8 — Test Bulk and Inspect Item Responses

~~~http
POST /_bulk
{"index":{"_index":"catalog-operations-lab","_id":"SKU-50"}}
{"sku":"SKU-50","price_cents":50000,"stock":4,"views":0}
{"create":{"_index":"catalog-operations-lab","_id":"event-demo-001"}}
{"sku":"SKU-42","last_sync_event_id":"event-demo-001"}
{"update":{"_index":"catalog-operations-lab","_id":"SKU-42","retry_on_conflict":2}}
{"doc":{"status":"active"}}
~~~

Expect the `create` item to conflict because `event-demo-001` was created in step 6, while `index` and `update` can succeed. Check `errors`, each `items[].status`, and `items[].error`; never assume the entire Bulk failed because one item errored.

### Step 9 — Clean Up Test Resources

~~~http
DELETE /catalog-operations-lab
~~~

Delete only the lab index you created, after confirming no business data needs to be kept. Never run destructive commands or simulate node failures on a production cluster.

## 12. Java and Spring Data Elasticsearch Integration Design

At the Java layer, provide a unified **write adapter layer** distinguishing:

- **Business conflict:** e.g., record edited by someone else. Return a meaningful business error or conditionally merge; never hide 409 behind infinite retries.
- **Transport uncertainty:** request may have applied while response was lost. Return `UNKNOWN`, enqueue reconciliation, or perform conditional replay.
- **Transient overload:** wait and retry if the operation is safe to repeat within the remaining deadline.
- **Permanent invalid request:** bad mapping, validation/permission failure. Log and fix data or configuration.

### 12.1. Separate Source-System DTOs from Elasticsearch Commands

A product API should prevent retried requests from mutating state unexpectedly:

~~~json
{
  "operation_id": "catalog-sync-184",
  "document_id": "SKU-42",
  "source_revision": 184,
  "expected_result": {
    "sku": "SKU-42",
    "price_cents": 90000,
    "stock": 10
  }
}
~~~

This is an **illustrative application contract**, not a raw Index API payload. The adapter translates it into an Elasticsearch request per OCC policy and tracks metadata for reconciliation.

### 12.2. When Should a Java Client Enable Automatic Retries?

Inspect the **specific version and behavior of your transport/client**:

- Are default retries active at the HTTP, load-balancer, or gateway layer?
- Which connection errors trigger retries? Could the request already have been sent?
- Is the exact same body re-sent on retry, and is that body safe to repeat?
- Is an overall deadline enforced?
- Are `429` / Elasticsearch backpressure signals handled?

Do not read a library method named `retry()` and assume it understands business idempotency. In Spring Data Elasticsearch, abstractions like `ElasticsearchOperations` and repositories simplify document calls, yet **do not automatically resolve conflicts when an external source changed**.

### 12.3. Syncing from a Relational DB and Message Broker

Elasticsearch fits best as a **read/search projection**, not the authoritative transactional store for inventory, payments, or balances.

A sound architecture:

~~~mermaid
flowchart LR
    DB["Transactional DB"] --> O["Outbox / CDC event with ID & revision"]
    O --> W["Indexing worker"]
    W --> V{"Event newer than applied version?"}
    V -- No --> S["Skip/log duplicate or stale event"]
    V -- Yes --> E["Elasticsearch index with stable _id"]
    E --> A["Search alias"]
    A --> API["Spring Search API"]
~~~

To implement the revision-check branch safely under multiple writers, you need **atomic conditional writes** or key-ordered routing; a simple unconditional `GET` then `PUT` **is not enough**, as another event can interleave between the two calls.

Prefer pipelines partitioned in order by document ID, while still accounting for late retries and proper versioning. When transactional data invariants must be protected, enforce them in the authoritative source rather than relying solely on Elasticsearch indexing.

## 13. Observability: Measuring the Right Failure Modes

| Suggested Application Metric Name | Meaning |
|---|---|
| `es_document_write_total{outcome="applied"}` | Operations receiving successful responses |
| `es_document_conflict_total` | Classified 409 conflicts |
| `es_document_unknown_total` | Operations with unknown outcomes from lost response/timeout |
| `es_document_retry_total{reason="..."}` | Retry attempts by reason |
| `es_document_request_duration_ms` | Latency observed from the application |
| `es_bulk_item_failure_total{status="..."}` | Per-item Bulk failures |
| `es_reconciliation_pending` | Operations awaiting reconciliation |

These are **suggested application metric names**, not built-in Elasticsearch metrics.

Log structured, non-sensitive details:

- Correlation/request ID, operation ID, operation type `index`/`update`/`delete`/`bulk`.
- Index/alias, document ID (where permitted by data policy), source revision, or hashed key.
- Dispatch time, deadline, wait duration, attempt count, HTTP status, and error type.
- `_seq_no`/`_primary_term` metadata or `_shards` state when available.
- For Bulk: total items, successes, failures by reason, total retries, and UNKNOWN operations.

Elasticsearch supports the `X-Opaque-Id` header to correlate requests with logs/traces when configured and authorized. Never put API keys, raw documents holding sensitive data, passwords, or PII into metric labels.

**Alerting signals:** spikes in 409 rates, 429/rejections, growing unreconciled UNKNOWN requests, rising average retries, p95/p99 write latency, Bulk errors by category, replication/shard degradation, and sync lag from the source.

## 14. Common Pitfalls

| Misconception | Why It Is Dangerous | Correct Practice |
|---|---|---|
| "HTTP timeout means the write failed" | Server may have finished processing | Classify as UNKNOWN, reconcile, and replay safely |
| "On HTTP 409, just retry the raw request" | Preconditions/version already changed | Re-read, resolve conflict, check business rules |
| "`retry_on_conflict=3` allows unlimited client retries" | Does not deduplicate separate HTTP calls | Separate Update's internal retries from client replay |
| "`PUT` with the same ID is always idempotent" | Late retries can overwrite newer edits | Use revisions/OCC or ordered routing |
| "Running an increment script twice still counts once" | Can add/subtract twice | Use operation IDs and proper exactly-once controls |
| "Bulk HTTP 200 means every item succeeded" | Each item has its own status/error | Inspect `errors` and `items` |
| "If one item fails, resend the entire Bulk" | Can duplicate already-succeeded items | Retry selectively by error type and idempotency |
| "`create` conflict always means my previous request wrote it" | ID may have existed earlier with different data | Verify event ID/hash against authoritative source |
| "`conflicts=proceed` guarantees every document updated" | It skips conflicted documents | Inspect `version_conflicts` and reconcile |
| "`refresh=wait_for` guarantees exactly-once" | Refresh governs search visibility only | Separate visibility, durability, and deduplication |
| "Raising timeouts fixes all write errors" | Mapping, permission, and contention errors persist | Classify errors and fix root causes |
| "Retrying DELETE is always harmless" | Can delete a record recreated by another writer | Use OCC/coordination under concurrency |
| "GET after timeout proves my request ran" | Another writer could have produced the same state | Use operation IDs, source revisions, and audit records |

## 15. Self-Check Questions

1. Why is a client timeout insufficient to conclude a write failed?
2. How do `PUT /_doc/{id}` and `PUT /_create/{id}` differ on retry?
3. Why does `POST /_doc` with auto-generated IDs risk creating duplicate documents when a response is lost?
4. How do `_seq_no` and `_primary_term` work together to protect writes?
5. Why should a 409 conflict normally trigger re-reading the document instead of merely raising the retry count?
6. How does Update API's `retry_on_conflict` differ from client-side HTTP retries?
7. If a `views += 1` script is sent twice due to a lost response, what can happen?
8. When can repeating a `DELETE` produce the wrong outcome even though deletion converges in final state?
9. Why is the Index API's `timeout=3s` not equivalent to curl's 3-second hard deadline?
10. Why does `wait_for_active_shards=1` not guarantee all replicas are healthy or snapshots are safe?
11. On a Bulk HTTP 200, why inspect both `errors` and every `items[].status`?
12. When receiving `409` on a `create` with a deterministic event ID, what must you verify before treating it as a valid duplicate?
13. Does `conflicts=proceed` in `_update_by_query` retry conflicted documents?
14. Why does a CDC stream with increasing revisions still need atomic conditional writes or per-key ordering?
15. Which metrics and log fields help separate business conflicts, overload, and network timeouts?

### Scenario Exercise

An e-commerce platform uses PostgreSQL as its source of truth and Elasticsearch as its search index. The message broker delivers events with *at-least-once delivery*; workers can restart at any time. Events occasionally arrive out of order, and some Bulk requests end with client timeouts. The business cannot tolerate stale prices overwriting newer prices, wants zero duplicate products, and needs accurate sync success-rate reporting.

Design:

1. An event schema including `event_id`, `sku`, `source_revision`, and corresponding state snapshot.
2. Deterministic Elasticsearch `_id` selection, stale-event handling, and duplicate-event handling.
3. OCC or ordering coordination strong enough to prevent late retries from reverting data.
4. Per-item Bulk retry strategies for `429`, `409`, mapping errors, and lost whole responses.
5. Policies for deadlines, backoff, jitter, concurrency caps, and a reconciliation queue.
6. Metrics, structured logs/correlation IDs, dashboards, and alerts when UNKNOWN operations accumulate.
7. A test suite covering concurrent writers, lost responses, stale revisions, duplicate events, and recovery after restarts.

**Lesson completion criteria:** Learners can accurately distinguish version conflicts, infrastructure errors, and ambiguous outcomes; use `if_seq_no`/`if_primary_term` to prevent lost updates; state the exact boundaries of `retry_on_conflict`; and design conditional requests, item-level Bulk inspection, and safe post-timeout reconciliation. Every example should be tested against your actual Elasticsearch and Java client versions before deployment.
