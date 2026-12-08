# Near Real-Time Search and Consistency Limits You Must Understand

## 1. Why Does a Successful Write Not Show Up in Search Immediately?

Suppose a Spring Boot application saves an order to its business database and simultaneously pushes a search copy of the order to Elasticsearch. The indexing API returns success, yet the user immediately searches by order ID and gets an empty list. A few seconds later, the exact same query returns that order.

This behavior is usually Elasticsearch's **near real-time (NRT)** model, not necessarily data loss. Elasticsearch is optimized for document indexing, full-text search, relevance scoring, aggregations, and vector queries over large volumes of data. To achieve high throughput and search speed, it decouples the moment **a write is acknowledged** from the moment **the change becomes visible to search queries**.

When working with Elasticsearch, you must separate at least four questions:

1. Has the write request been processed and acknowledged as successful by Elasticsearch?
2. Can that change already be read using the get-document-by-ID API?
3. Has that change appeared in `_search`, aggregations, or vector search results yet?
4. What level of data durability has the change reached, and are concurrent operations protected from unintended overwrites?

These four questions are related, yet **they are not synonymous**. NRT primarily explains the third question.

### Lesson Objectives

After completing this lesson, you will be able to explain the `index → refresh → search` cycle; distinguish `refresh`, `flush`, and the translog mechanism; choose `refresh=false`, `refresh=wait_for`, or `refresh=true` appropriately; evaluate consistency limits across shards, replicas, and multiple documents; and design suitable Java/Spring flows when an application both writes and searches data.

## 2. How Does Elasticsearch Turn a Write Operation into Search Results?

An Elasticsearch index usually consists of multiple **primary shards**; each shard is a Lucene index and may have **replica shards**. When writing a document, Elasticsearch routes the request to the appropriate primary shard and performs replication as configured. Written data is processed in the indexing buffer and translog; afterward, a **refresh** operation creates/opens the Lucene segments needed for a new searcher to see the changes.

```text
Application sends INDEX / UPDATE / DELETE
                |
                v
     Primary shard handles write
                |
         +------+------+
         |             |
   Indexing buffer   Translog
         |             |
         +------+------+
                |              Replicate to replicas per write mechanism
                +------------------------------+
                |                              |
       Write response                    Replica shard
                |
         [Can GET by ID]
                |
         REFRESH on shard
                |
    Segment/searcher sees new version
                |
    _search / aggregation / kNN search
```

This diagram is a conceptual model: the translog and replication participate in the write path, while refresh manages searcher visibility. Do not interpret the boxes in the diagram as a rigid synchronous sequence for every implementation detail.

### Key Milestones to Remember

| Milestone | What Happens | What Can Be Observed |
|---|---|---|
| T0 | Client sends `index`, `update`, or `delete` | Request is being processed. |
| T1 | Write is acknowledged in the API response | Write response received; does not imply `_search` sees the new version yet. |
| T2 | Client calls `GET /index/_doc/id` | The GET-by-ID API supports real-time reads by default and can return the newly written version even before a refresh. |
| T3 | Shard completes an appropriate refresh | A new searcher can find the new version, updated version, or no longer see a deleted document. |

The interval T1 → T3 is the **search visibility lag**. Elasticsearch is called *near real-time* because this delay is typically short, though **it is not a hard guarantee that every document will become searchable in exactly one second**.

### Why Can GET See It While Search Still Cannot?

`GET /<index>/_doc/<id>` is a lookup by ID and defaults to real-time mode. It can read recent changes from unrefreshed write state. By contrast, `_search` runs against data snapshots already visible to searchers. `match`, `term`, `range` queries, aggregations, filters, sorting, and vector search are all subject to this visibility rule.

For example, after changing `status` from `PENDING` to `PAID`:

- `GET` by ID can see `PAID` immediately after the write is acknowledged.
- A `term` query searching for `status=PAID` might not return the document yet.
- A query searching for `status=PENDING` might even still see the old version until refresh occurs.

That is the difference between **directly reading a document** and **searching over a searcher snapshot**.

## 3. Refresh, Flush, and Data Durability Are Three Distinct Concepts

### Refresh: Publishing Changes to Searchers

Refresh makes recent indexing changes visible to search, primarily by reopening a searcher so it sees new segments. This operation incurs CPU, I/O, and segment management costs. Refresh **is not** a system-wide commit transaction and **does not replace** write durability mechanisms.

Elasticsearch usually refreshes on a periodic schedule configured by `index.refresh_interval`. On standard Elasticsearch deployments, a common value is `1s` for indexes with recent search activity; periodic refresh behavior can depend on search history, deployment type, and version. Some managed environments have different defaults. Therefore, inspect the actual index configuration and measure latency rather than treating `1s` as an SLA.

### Translog: Supporting Write Recovery

The **transaction log (translog)** records recent operations for crash recovery before they are committed into durable Lucene commits. Depending on the durability setting (`index.translog.durability`) and replication outcomes, write acknowledgment carries specific fault-tolerance guarantees. The default `request` setting fsyncs the translog on every write request; `async` mode trades some durability for throughput.

**Refresh is not synonymous with fsyncing the translog.** Finding a document in search does not prove a multi-system business transaction has been safely committed.

### Flush: Lucene Commit and Translog Management

`_flush` creates a Lucene commit and allows managing/trimming older translog generations no longer needed for recovery. This is a durability and operational maintenance action, **not the primary control knob for making new data visible to search**.

| Operation | Primary Goal | Makes New Changes Immediately Searchable? |
|---|---|---|
| `index/update/delete` | Write a document; return operation result | Not guaranteed before refresh. |
| `_refresh` | Open new search state for relevant shards | Yes, once refresh completes and queries read that state. |
| `_flush` | Lucene commit and translog management | Should not be used as a visibility wait mechanism. |
| `GET _doc/id` | Read document by ID | Real-time by default; normally does not wait for refresh. |
| `_search` | Query content visible to searchers | May see older versions until an appropriate refresh. |

## 4. Controlling When Data Appears in Search

Write APIs such as Index, Update, Delete, and Bulk support the `refresh` parameter. This is an important choice when a business flow requires **read-your-writes via search**.

| Option | Behavior | When Suitable | Trade-offs |
|---|---|---|---|
| `refresh=false` | Does not force refresh during the write request; uses normal schedule | Continuous writes, ingest pipelines, data sync | Search may temporarily miss recent changes. |
| `refresh=wait_for` | Waits until a refresh makes the write visible | After create/update when UI immediately searches for the result | Increases response time; requires a refresh to happen. |
| `refresh=true` | Actively refreshes affected shards right after the write | Tests, rare operations truly needing instant visibility | Many small refreshes increase segment/merge overhead; avoid putting on every write. |

`refresh=wait_for` **does not trigger a refresh after every request** under normal conditions. It waits for the periodic refresh or a manual refresh, so it is usually more resource-efficient than `refresh=true` under concurrent writes. Conversely, if automatic refresh is disabled via `index.refresh_interval=-1` and no manual refresh happens, a `wait_for` request can block for a long time. Under listener pressure, Elasticsearch may also force a refresh to unblock waiting requests; hence `wait_for` should not be considered completely free.

Setting `index.refresh_interval` is an index-level choice:

- Shorter interval: search sees changes sooner, at the cost of higher refresh/merge resource usage.
- Longer interval: lowers frequent refresh overhead while accepting greater visibility lag.
- `-1`: disables periodic refresh, useful during some bulk loads; you must manually refresh or re-enable the interval when search visibility is needed.

Only lower the interval after measuring actual load and latency. For an API that needs to immediately read the exact document just created, `GET` by ID or reading from the transactional source may be better than forcing index-wide refreshes.

## 5. Practice Reproducing NRT in a Controlled Way

The example below uses the Elasticsearch REST API (executable in Kibana Dev Tools). It intentionally disables periodic refresh to distinguish `GET` and `_search` results independent of machine speed. Run it in a learning environment with a non-existing index named `nrt-demo`.

**Step 1 — Create an index with explicit mapping and disable automatic refresh:**

```http
PUT /nrt-demo
{
  "settings": {
    "index.refresh_interval": "-1"
  },
  "mappings": {
    "properties": {
      "order_id": { "type": "keyword" },
      "status":   { "type": "keyword" },
      "total":    { "type": "double" }
    }
  }
}
```

**Step 2 — Write a document without requesting refresh:**

```http
PUT /nrt-demo/_doc/o-100?refresh=false
{
  "order_id": "o-100",
  "status": "PAID",
  "total": 299000
}
```

A successful response typically includes `result: "created"` along with `_id`, `_seq_no`, and `_primary_term`. These fields describe the write outcome; they do not guarantee that search can already see the document.

**Step 3 — Read by ID and search by an indexed field:**

```http
GET /nrt-demo/_doc/o-100

GET /nrt-demo/_search
{
  "query": {
    "term": {
      "order_id": "o-100"
    }
  }
}
```

`GET` normally returns the document just written. Because automatic refresh is disabled, `_search` has not refreshed yet and typically returns `hits.total.value = 0`. If another actor manually refreshed the index, search results could differ; this experiment assumes only the commands above are running.

**Step 4 — Manually refresh and re-run the same query:**

```http
POST /nrt-demo/_refresh

GET /nrt-demo/_search
{
  "query": {
    "term": {
      "order_id": "o-100"
    }
  }
}
```

Now the document can be found. This directly demonstrates that writing and publishing to searchers are two distinct points in time.

**Step 5 — Re-enable periodic refresh and test `wait_for`:**

```http
PUT /nrt-demo/_settings
{
  "index": {
    "refresh_interval": "1s"
  }
}

PUT /nrt-demo/_doc/o-101?refresh=wait_for
{
  "order_id": "o-101",
  "status": "PAID",
  "total": 150000
}

GET /nrt-demo/_search
{
  "query": {
    "term": {
      "order_id": "o-101"
    }
  }
}
```

Once the write with `refresh=wait_for` returns successfully, the change has been refreshed to become visible to search. This example does not guarantee a fixed wait duration and does not create an atomic cross-shard transaction.

## 6. Consistency Limits Easily Misunderstood

### 6.1. Write Acknowledgment Is Not Immediate Search Consistency

A `201 Created` or `200 OK` response proves the write API processed the request per its semantics. However, replication and shard states, durability settings, per-shard errors, and refresh all carry distinct meanings. Do not turn a write acknowledgment into a promise that every subsequent search query will immediately see the document.

If a business API must guarantee a result is searchable after returning success, design a clear boundary: use `refresh=wait_for` on the relevant write or wait for a confirmed refresh. Avoid using `sleep(1000)` as a guarantee, since refresh has no absolute deadline.

### 6.2. Each Shard and Replica Has Its Own Refresh Schedule

Shards independently manage searchers and refreshes. A query spanning multiple shards or indexes can observe different visibility states within the same search request. Primaries and replicas may also refresh at different moments; Elasticsearch routes queries to shard copies consistent with cluster state.

For instance, an application updates order `o-100` on shard A and line items on shard B. Before both changes are refreshed, a search or aggregation might see the new order alongside stale line items. Writing two documents sequentially **does not create an atomic multi-shard read transaction**.

Completing a refresh request helps expose changes to searchers, but does not add cross-document/cross-shard transactional guarantees.

### 6.3. Bulk Is Not Atomic Across the Entire Batch

`_bulk` batches multiple operations to reduce network overhead and increase throughput. Results report status **per item**; one failed item does not roll back the others. Always inspect `errors` and the `items` array, classify retryable failures, handle duplicates, and keep sync tasks idempotent.

The `refresh=wait_for` parameter on Bulk governs **search visibility of successful writes**; it does not turn the batch into an all-or-nothing transaction.

### 6.4. Refresh Does Not Resolve Concurrent Write Conflicts

Two workers reading the same document and updating it concurrently can overwrite each other's changes depending on processing order. Elasticsearch supports **optimistic concurrency control** via `_seq_no` and `_primary_term`. A client reads both values and passes `if_seq_no` and `if_primary_term` on the write request; if the document has changed in the meantime, Elasticsearch returns a conflict instead of silently overwriting.

```text
GET /orders/_doc/o-100
-> Read _seq_no and _primary_term from the response

PUT /orders/_doc/o-100?if_seq_no=<read_seq_no>&if_primary_term=<read_primary_term>
-> Write only if the document has not been modified by another operation
```

Upon receiving `409 version_conflict_engine_exception`, re-read the state and apply a retry/merge strategy per business rules. `refresh=wait_for` **does not prevent lost updates**, and lowering `refresh_interval` cannot replace concurrency control.

### 6.5. Pagination and Consistent Reads Across Multiple Requests

Fetching page 1 and then page 2 while the index is being updated can produce duplicates, skipped items, or shifting order—especially with relevance-scored data or changing sort fields. **Point in Time (PIT)** combined with `search_after` helps maintain a more stable search view across a pagination sequence.

PIT captures the state **already visible when the PIT was opened**. It does not flush unrefreshed writes sitting in the indexing buffer, does not turn multiple writes into a distributed transaction, and does not guarantee subsequent pages will include newer updates. Use PIT for result-set stability, not as a substitute for read-your-writes guarantees.

### 6.6. Search, Aggregations, and Vector Search All Experience Visibility Lag

If a new document has not refreshed yet, an aggregation by order status may exclude it; a full-text query will not match the newly added description; metadata filters or kNN vector searches may omit the newly written vector. The cause lies in visibility of indexed data, not necessarily in mappings, analyzers, Query DSL, or relevance scoring.

When diagnosing “no results found”, inspect both write/refresh timing and query construction. Only after confirming refresh should you investigate analyzers, field types, tokenization, keywords, filters, and search criteria further.

## 7. Designing Applications Around Consistency Needs

There is no single optimal refresh mode for every flow. Choose based on the behavior users need to observe:

| Need | Typically Suitable Solution | Reason |
|---|---|---|
| View details of a newly created document by ID | `GET /index/_doc/id` or read from primary data source | Avoids forcing refreshes for a simple ID lookup. |
| Newly created item must immediately appear in search box | Write with `refresh=wait_for` when latency is acceptable | Responds after relevant refresh, avoiding “created but not found”. |
| Import millions of documents | Bulk in batches, use longer refresh interval or disable temporarily; refresh when ready to search | Reduces frequent refresh cost; inspect per-item errors and restore settings. |
| Dashboard tolerating short lag | Periodic refresh and show last-updated timestamp | Optimizes throughput, avoids refreshing per event. |
| Stable pagination over large result sets | PIT + `search_after` | Minimizes view drift between pages. |
| Multiple writers updating the same document | `if_seq_no` + `if_primary_term` or appropriate versioning | Protects against lost updates under contention. |
| Money transfer, inventory deduction, or multi-record transactions | Use a transactional database as source of truth; sync to Elasticsearch | Elasticsearch is a search/analytics engine and does not provide multi-document ACID transactions like an RDBMS. |

### Java API Client Integration Example

With the Elasticsearch Java API Client, an indexing operation can request waiting for refresh as follows:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Refresh;

// client is a configured ElasticsearchClient;
// order is the object to index.
var response = client.index(i -> i
    .index("orders")
    .id("o-100")
    .document(order)
    .refresh(Refresh.WaitFor)
);

System.out.println(response.result());
```

`Refresh.WaitFor` is useful when a “create order → search order” flow requires the data to be visible immediately after the API returns. For background ingest pipelines, periodic refresh is usually preferable. When using Spring Data Elasticsearch, verify how your library/version passes the refresh policy down to Elasticsearch rather than assuming `repository.save()` makes documents searchable immediately.

### When Syncing from a Transactional Database

A common architecture stores business data in PostgreSQL/MySQL and emits sync events to index into Elasticsearch. Two types of lag must be distinguished:

1. **Synchronization lag:** from when the database transaction commits until Elasticsearch receives the write operation.
2. **Refresh lag:** from when Elasticsearch processes the write until searchers see the change.

`refresh=wait_for` only affects the second stage. It cannot fix delayed events, failed consumers, bad mappings, or failed writes. If the application must avoid missing changes, consider a transactional outbox, consumer retries with backoff, stable document IDs, and data reconciliation. Business APIs can temporarily read the primary database to show a newly created order while Elasticsearch serves general search boxes.

## 8. Observing and Troubleshooting NRT Issues

When users report “write succeeded but search can’t find it”, verify in order:

1. **Right document and right index?** Check ID, alias, routing (if used), actual index name, and write response. Use `GET` by ID to confirm document existence, but do not infer from GET that search has refreshed.
2. **Did the write truly succeed?** Inspect HTTP status, write errors, per-item status in `_bulk`, and shard errors.
3. **What refresh policy is active?** Check `index.refresh_interval`; try a controlled `POST /index/_refresh` in a test environment to isolate the cause.
4. **Does the query match the mapping?** After confirming refresh, check `term` vs `match`, `text` vs `keyword` fields, analyzers, filters, and access permissions.
5. **Is there load or pipeline lag?** Monitor ingest, refresh, indexing, merge, and search timings; measure from write timestamp to when results become visible.

Useful inspection commands:

```http
GET /nrt-demo/_settings?filter_path=*.settings.index.refresh_interval

GET /nrt-demo/_stats/refresh,segments,merge,translog

GET /nrt-demo/_doc/o-100
```

Metrics such as `refresh.total`, `refresh.total_time_in_millis`, segment counts, merge activity, and translog stats put the behavior into performance context. No single metric uniquely represents “time from write to search visibility”; for systems with strict requirements, measure end-to-end from successful write API completion until the target query returns the expected result.

**Do not** run cluster-wide `POST /_refresh` on every request, call `sleep(1000)` as a consistency promise, set an ultra-tiny refresh interval without measuring cost, or use `_flush` to try to fix visibility issues. Each of those confuses distinct guarantees.

## 9. Applied Scenario

An e-commerce site has these requirements: after staff update an order status `PENDING → PAID`, the detail page must show the new status immediately; the “Paid orders” filter should update promptly; the revenue dashboard may lag by a few seconds.

A suitable design could be:

- **Detail page:** read from the transactional record or call GET by ID; do not depend on search refresh.
- **Order filter:** if the status transition leads straight to a search list that must show it, use `refresh=wait_for` on that update or surface a clear “syncing” state.
- **Revenue dashboard:** accept periodic refresh and display the latest data timestamp; do not force refreshes per order.
- **Database-to-Elasticsearch sync:** use a queue/outbox, retries, and idempotency; monitor sync lag and refresh lag separately.
- **Two staff editing the same order:** enforce concurrency control at the transactional source; if writing Elasticsearch documents directly, use `_seq_no` and `_primary_term` per API semantics.

The key principle is that each screen needs **a data freshness contract** matched to business needs. “Elasticsearch is fast” does not automatically mean “every query reads the latest state at the instant of write”.

## 10. Self-Check Knowledge

1. Why might `PUT /orders/_doc/1` succeed while `_search` right afterward still does not see the document? Distinguish the GET and search read paths.
2. How does `refresh=wait_for` differ from `refresh=true`? Why can `wait_for` block for a long time if `refresh_interval=-1`?
3. Why do `_flush` and translog durability not substitute for `_refresh`?
4. If a Bulk request has 100 operations—2 fail and 98 succeed—does `refresh=wait_for` turn the batch into a transaction?
5. What problem does pagination via `search_after` with PIT solve? Does it guarantee seeing every newly written, unrefreshed document?
6. When two workers edit the same document concurrently, why are `if_seq_no`/`if_primary_term` needed even if both use `refresh=wait_for`?

**Conclusion:** Elasticsearch delivers near real-time search using refresh to balance indexing throughput and search visibility. Sound design separates **write acknowledgment**, **data durability**, **search visibility**, **concurrent write control**, and **multi-document consistency**. Only by clarifying each boundary can you make reliable guarantees for APIs, dashboards, event sync, and search features in Java/Spring applications.
