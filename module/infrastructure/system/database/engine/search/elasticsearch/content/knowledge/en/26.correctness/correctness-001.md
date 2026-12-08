# Write Consistency, GET by _id, and Near-Real-Time Search

When an application writes a document to Elasticsearch and immediately reads it back, the results can differ depending on which API is used. The write request may already be acknowledged, and the GET-by-`_id` API may return the new document, while a `_search` query still does not find it. This is normal Elasticsearch behavior: GET by ID is real-time, whereas search operates on refreshed segments and is therefore **near-real-time (NRT)**.

To build a correct application, you need to distinguish three stages: Elasticsearch receiving and acknowledging the write, the document being directly readable by ID, and the document becoming available in search results. In addition, the application must handle retries, concurrent writes, and partial results from the Bulk API to avoid lost updates or duplicate data.

## 1. Three Distinct Milestones in a Write Operation

An index/update/delete operation can pass through the following milestones:

1. **Write processed:** the primary shard processes the operation, assigns a sequence number, and coordinates replication to replicas.
2. **Write acknowledged:** the request returns a response. Translog durability configuration and shard state affect how durable the data is after acknowledgement.
3. **Write searchable:** a refresh creates a new searcher that sees the processed changes. From this point on, `_search` returns the document with the newly written content.

```mermaid
sequenceDiagram
    participant App as Application
    participant P as Primary shard
    participant R as Replica shard
    participant S as Searcher
    App->>P: Index / Update / Delete
    P->>P: Process operation and translog
    P->>R: Replicate operation
    P-->>App: Write response
    Note over P,S: Before refresh, GET by _id can read the new data
    App->>P: GET /index/_doc/id
    P-->>App: New document (realtime GET)
    P->>S: Refresh creates new searcher
    App->>S: _search
    S-->>App: Results now include the document
```

Refresh and replication solve two different problems. Replication maintains shard copies; refresh makes data searchable. A document not appearing in `_search` results immediately after a write does not necessarily mean the write request failed.

## 2. Reading a Document by `_id`: Realtime GET

The GET-by-ID API operates in real-time mode by default. It does not need to wait for a refresh and can return the latest processed change, even if that change is not yet visible to the searcher.

Example of writing a document:

```http
PUT orders/_doc/ord-1001
{
  "order_id": "ord-1001",
  "status": "accepted",
  "amount": 1250000
}
```

Immediately after the write request succeeds, it can be read back by ID:

```http
GET orders/_doc/ord-1001
```

The response includes `found: true` and `_source` containing the document content. GET by ID is the right choice when an application needs to confirm the state of a newly written entity or reload a document with a known ID.

Realtime mode can be disabled with `realtime=false`, though this is rarely needed:

```http
GET orders/_doc/ord-1001?realtime=false
```

When custom routing is used at write time, the same routing value must be passed at read time. If routing is omitted, Elasticsearch may look on a different shard and return `404` even though the document exists:

```http
PUT orders/_doc/ord-1002?routing=customer-42
{
  "customer_id": "customer-42",
  "status": "accepted"
}

GET orders/_doc/ord-1002?routing=customer-42
```

This rule also applies when using `_mget` or ID-based operations with custom routing. Store the routing value alongside the ID in the application if the document needs to be read back later.

GET by ID differs from a search query filtering by ID. For example:

```http
GET orders/_search
{
  "query": {
    "ids": {
      "values": ["ord-1001"]
    }
  }
}
```

This is still `_search`, so it only sees refreshed data. Do not use an `ids` or `term` query on `_id` as a substitute for realtime GET when the requirement is to immediately read a newly written document.

## 3. Search Is Near-Real-Time

Elasticsearch does not update the searcher after every individual document. Changes accumulate in memory and the translog; when a refresh occurs, Elasticsearch opens a new searcher so that new segments can participate in search. Consequently, there is a brief window between a successful write and when search queries see the data.

In common configurations, `index.refresh_interval` is typically set to around one second. The actual value depends on the index settings and version. Periodic refresh balances the delay before data appears in search results against the cost of creating segments and searchers.

You can inspect the current refresh setting:

```http
GET orders/_settings?flat_settings=true&include_defaults=true
```

If an application writes a document and immediately runs a search, the first result might not yet contain the new document. After the next refresh, the query will see the change:

```http
GET orders/_search
{
  "query": {
    "ids": {
      "values": ["ord-1001"]
    }
  }
}
```

This also applies to updates and deletes. After a successful delete, realtime GET by ID may report `found: false`, while search may still return the old document until the shard is refreshed.

### Controlling Refresh

There are three common options for the `refresh` parameter on write APIs:

| Value | Behavior | When to use |
|---|---|---|
| `false` (default) | Does not trigger a refresh and does not wait for one | Most normal write operations; prioritizes throughput |
| `wait_for` | Waits for a refresh to make the request's changes searchable | When search must see the data right after the request while still batching refreshes periodically |
| `true` | Explicitly refreshes the affected shard before returning | Only when immediate visibility is genuinely required and the performance cost is understood |

Example of indexing a document and waiting for it to become searchable:

```http
PUT orders/_doc/ord-1003?refresh=wait_for
{
  "order_id": "ord-1003",
  "status": "accepted"
}
```

Once the request returns, a search query on the relevant shard can see the document:

```http
GET orders/_search
{
  "query": {
    "ids": {
      "values": ["ord-1003"]
    }
  }
}
```

`refresh=wait_for` does not ask Elasticsearch to refresh immediately; it waits for the next refresh. Therefore, latency depends on `refresh_interval`. If automatic refresh is disabled via `index.refresh_interval: -1`, a `wait_for` request may have to wait for a refresh triggered manually or by another operation.

`refresh=true` triggers an immediate refresh, which can increase the number of small segments, merge overhead, and I/O pressure when used frequently. Avoid calling refresh after every document in high-volume write flows. For multiple documents, group them into the Bulk API and use `refresh=wait_for` at the request level if you need to wait for the entire batch to become searchable.

You can change the refresh interval for an index:

```http
PUT orders/_settings
{
  "index.refresh_interval": "5s"
}
```

A larger value increases the delay before changes appear in search but reduces refresh frequency. For very heavy ingest workloads, you can temporarily set it to `-1` during a controlled bulk-load phase, then restore the interval and trigger a refresh when needed. Do not leave refresh disabled if the application depends on continuously updated search results.

## 4. What Does a Successful Write Mean?

In a cluster with multiple shard copies, the primary shard coordinates the write operation and forwards it to replicas. Elasticsearch uses sequence numbers and primary terms to track operation ordering and shard history. A write response typically includes fields such as `_seq_no`, `_primary_term`, `_version`, `result`, and `_shards`.

Abbreviated example response of an index operation:

```json
{
  "_index": "orders",
  "_id": "ord-1001",
  "_version": 1,
  "result": "created",
  "_seq_no": 418,
  "_primary_term": 3,
  "_shards": {
    "total": 2,
    "successful": 2,
    "failed": 0
  }
}
```

The values above are illustrative only. Inspect `result`, `_shards.successful`, `_shards.failed`, and error details in the actual response rather than checking only the HTTP status code.

### Replicas and `wait_for_active_shards`

The `wait_for_active_shards` parameter specifies how many shard copies must be active before the write operation begins. The default is typically `1`, meaning the primary shard must be active. You can require waiting for the primary and some or all replicas:

```http
PUT orders/_doc/ord-1004?wait_for_active_shards=all
{
  "order_id": "ord-1004",
  "status": "accepted"
}
```

`wait_for_active_shards=all` can cause requests to wait or fail when a replica is not yet active. However, this is a precondition before starting the operation; it is not an independent guarantee that every copy will always remain alive or that replica failures cannot occur during processing. Read `_shards` in the response and monitor cluster health to know the actual state.

### Translog Durability

Elasticsearch uses a transaction log (translog) to retain recent operations before data is flushed into segments. With `index.translog.durability: request`—the default mode in standard configurations—Elasticsearch fsyncs the translog to storage per write request before acknowledging the request. `async` mode syncs periodically, which can improve throughput at the cost of risking the loss of the most recent operations if a node stops unexpectedly before the next sync.

You can inspect or configure durability:

```http
GET orders/_settings?flat_settings=true&include_defaults=true

PUT orders/_settings
{
  "index.translog.durability": "request"
}
```

Translog durability, replication, and refresh are three distinct mechanisms. Durability concerns the ability to recover operations after a node failure; replication maintains shard copies; refresh determines when search sees changes. Do not treat `refresh=true` as a substitute for backups or durability.

## 5. Handling Concurrent Writes with Optimistic Concurrency Control

Two requests can read the same document and then update it based on the same stale version. If both write without coordination, the later operation can overwrite the earlier operation's changes. This is a lost update.

Elasticsearch provides optimistic concurrency control (OCC) using `_seq_no` and `_primary_term`. When reading a document, save these two values. When updating, pass both back as query parameters. Elasticsearch accepts the operation only if the document is still in the exact state that was read.

Reading the document:

```http
GET orders/_doc/ord-1001
```

Suppose the response returns `_seq_no: 418` and `_primary_term: 3`. Conditional update:

```http
PUT orders/_doc/ord-1001?if_seq_no=418&if_primary_term=3
{
  "order_id": "ord-1001",
  "status": "shipped",
  "amount": 1250000
}
```

If the document was modified by another request, Elasticsearch returns `409 version_conflict_engine_exception`. The application must re-read the new document, re-apply the business rules, and attempt the update using the new sequence number and primary term. Do not blindly retry the old payload indefinitely, as that could overwrite newer data.

OCC is useful when multiple users or multiple services update the same document concurrently. For counter increments or partial updates, consider the Update API with an appropriate script or condition; you must still design how conflicts are handled.

## 6. ID Design and Retries to Avoid Duplicate Documents

When using Elasticsearch auto-generated IDs via `POST /index/_doc`, resending the same event after a timeout can create a second document because each request receives a new ID. If the application has a stable business key, generate a deterministic `_id` so retries target the same document.

Two write approaches have different semantics:

```http
PUT orders/_doc/ord-2001
{
  "order_id": "ord-2001",
  "status": "accepted"
}
```

`PUT /_doc/{id}` creates or replaces the document with that ID. If you need create-only semantics that reject writes when the ID already exists, use `op_type=create`:

```http
PUT orders/_create/ord-2001
{
  "order_id": "ord-2001",
  "status": "accepted"
}
```

Or use `?op_type=create` on the index endpoint. If the document already exists, Elasticsearch returns a `409` conflict. The application can treat the conflict as a sign that the event was already processed, but only if the ID truly represents the same event and the business logic allows treating it as a duplicate retry.

With the Bulk API, each action can succeed or fail independently. The HTTP response for the overall request is not sufficient to conclude that all documents were written successfully:

```http
POST orders/_bulk
{ "create": { "_id": "ord-2002" } }
{ "order_id": "ord-2002", "status": "accepted" }
{ "index": { "_id": "ord-2003" } }
{ "order_id": "ord-2003", "status": "accepted" }
```

The application must iterate over the `items` array, classify errors per action, and retry only items with transient errors. Mapping errors, malformed data, or business conflicts need to be handled according to their own rules. Bulk is not a transaction: some items can succeed even if others fail.

## 7. Common Read-After-Write Patterns

| Application requirement | Implementation | Reason |
|---|---|---|
| Must return the newly saved document right after writing | Write, then call `GET /index/_doc/{id}` | Realtime GET does not need to wait for refresh |
| Must search immediately after writing to update a UI screen | Write with `refresh=wait_for`, then search | Waits for changes to become searchable |
| Write multiple documents, then run an aggregation query | Bulk with `refresh=wait_for` if immediate visibility is required | Waits for refresh once per batch instead of per document |
| High-throughput writes, NRT delay acceptable | Use default `refresh=false` | Avoids synchronous refresh overhead |
| Multiple services updating the same document | OCC with `_seq_no` and `_primary_term` | Detects updates based on stale versions |
| Producer retries an event after timeout | Stable ID and `create` or idempotent operation | Avoids generating a new document for the same event |

Example of a business endpoint that needs to confirm an order is saved and visible in a search list:

1. The application writes the document with a deterministic order ID and `refresh=wait_for`.
2. If the write succeeds, the application runs the search with the business filters.
3. If the response contains errors, the application distinguishes transient errors, conflicts, and data errors, retrying only appropriate cases.
4. If the UI only needs to show the details of the newly created order, the search step can be skipped in favor of GET by ID to reduce overhead.

Avoid using `refresh=true` on every request merely to mask the difference between GET and search. Choosing the API that matches the user flow preserves stable throughput and latency.

## 8. Operational Correctness Checks

When investigating a case where the application reports a successful write but the document is missing, check in this order:

1. **Inspect the write response:** check `result`, `_id`, `_index`, `_seq_no`, `_primary_term`, and `_shards`. For Bulk, inspect every entry in `items` and the `errors` field.
2. **Read directly by ID:** call realtime GET with the exact index/alias, ID, and routing. Check `found` and `_source`.
3. **Verify search visibility:** run `_search` after a refresh or use `refresh=wait_for` on a test write to distinguish NRT delay from a write failure.
4. **Inspect shards and cluster:** check cluster health, shard allocation, replicas, and write errors. Confirm the request hit the intended index or data stream.
5. **Check mapping and ingest pipeline:** some documents may be rejected due to mapping conflicts or processor failures; read the specific error rather than looking only at total request counts.
6. **Check concurrency and retries:** look for `409` conflicts, unbounded retries, auto-generated IDs, or multiple producers updating the same document.

Useful APIs:

```http
GET _cluster/health/orders?v
GET _cat/shards/orders?v
GET orders/_stats/indexing,refresh,translog?level=shards
GET orders/_settings?flat_settings=true&include_defaults=true
```

When testing, use a deterministic ID and record the response at each step: write, GET by ID, search before refresh, and search after refresh. This clearly reproduces the difference between the written state and the state indexed for search.

## 9. Misconceptions to Avoid

- **"HTTP 200 means search sees it right away."** Acknowledging a write request does not mean a refresh has happened.
- **"GET by ID and search by ID are the same."** The GET API is realtime by default; `_search` still depends on refresh.
- **"Refresh makes data more durable."** Refresh makes data searchable; translog durability and snapshots address different aspects of data durability.
- **"`wait_for_active_shards=all` is a transaction across all replicas."** It is a precondition on the number of active shard copies before starting; you still need to check shard results and cluster state.
- **"Bulk success means every item succeeded."** You must inspect the result of each individual item.
- **"Retrying the same request is always safe."** Auto-generated IDs can create duplicate documents; updates based on stale state can overwrite newer changes.
- **"Clones or replicas replace backups."** Replicas support shard availability; snapshots are the mechanism for backup and restore.

Designing for correctness in Elasticsearch starts with identifying whether the application needs to read by ID or search, when new data must become visible, and what level of write risk is acceptable. When those three requirements are reflected clearly in the API choice, refresh policy, concurrency control, and retry strategy, the application can handle concurrent reads and writes consistently while maintaining appropriate performance.
