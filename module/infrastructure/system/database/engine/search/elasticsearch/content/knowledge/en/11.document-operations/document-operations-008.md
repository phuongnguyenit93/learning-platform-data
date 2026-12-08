# Default Refresh, `refresh=true`, and `refresh=wait_for` in Elasticsearch

A `PUT /orders/_doc/order-1` request may return HTTP 201, yet immediately afterward a `_search` query does not find the newly created order. By contrast, `GET /orders/_doc/order-1` typically sees the new data right away. This is not necessarily data loss or replica desynchronization: **writing a document** and **making that document visible to a searcher** are two distinct steps in Elasticsearch.

This lesson sits in the **Document Operations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. Module scope covers indexing and full-text search, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard operations, query optimization, security, backups, and Java/Spring Data Elasticsearch integration. This topic focuses on **default refresh, `refresh=true`, and `refresh=wait_for`**, particularly their impact on read-after-write, latency, and indexing throughput.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why **write acknowledgment** does not equal **search visibility**, even when real-time GET already returns the document.
2. Distinguish `refresh=false` (the default on many write APIs), `refresh=true`, and `refresh=wait_for`.
3. Describe the role and limits of `index.refresh_interval`, including `-1` to disable periodic refreshes.
4. Run a verifiable lab observing differences among real-time GET, `_search`, manual refreshes, and per-request refresh parameters.
5. Choose refresh policies for single writes, bulk indexing, status updates, and integration tests.
6. Understand why refresh does not replace **translog durability**, replication, flushes, commits, or snapshots.
7. Identify why `refresh=wait_for` can wait longer, when `wait_for` can trigger a forced refresh, and how to avoid hurting throughput.
8. Apply appropriate policies when calling the Elasticsearch REST API, Java API Client, or Spring Data Elasticsearch.

## 2. Foundational Model: Writes and Search Do Not Share One Timeline

An Elasticsearch shard is built on a Lucene index made of **segments**. When a document is written, Elasticsearch processes the operation on the primary and relevant replicas, updating engine structures and the translog per durability settings. However, searches operate through **searchers/readers** viewing the set of already-refreshed segments and changes.

**Refresh** makes recently indexed changes visible to near real-time search (*near real-time search*). It does not require performing a durable Lucene commit like a flush; these are separate mechanisms.

```text
Client
  |
  | PUT /orders/_doc/order-1 (refresh=false)
  v
Coordinating node
  |
  v
Primary shard -- local write, translog, replication --> relevant replicas
  |
  +----> Write acknowledgment returned
  |
  +----> New change may not appear in searcher yet
                  |
                  | periodic / manual / per-request refresh
                  v
              New searcher
                  |
                  v
            _search sees the data
```

Milestones to keep separate:

- **Write acknowledged:** Elasticsearch completes the required write processing and responds to the client.
- **Visible to real-time GET:** GET by `_id` is real-time by default and can retrieve recent changes prior to refresh.
- **Visible to Search:** the shard's searcher has refreshed to expose the new changes as searchable data.
- **Durable data:** depends on translog, replication, fsync, recovery, and operational policies—not inferred solely from refresh.

> **Principle:** "HTTP 201/200" does not mean "every `_search` sees the document yet", and "refresh succeeded" does not mean "data is backed up".

### 2.1. Why Can GET by ID and `_search` Differ?

The `GET /{index}/_doc/{id}` API is **real-time** by default. Elasticsearch can retrieve the latest document state without waiting for the searcher to reopen. By contrast, `_search` reads a logical snapshot of refreshed data.

Example:

```http
PUT /orders_demo/_doc/order-1?refresh=false
{
  "status": "new",
  "total_vnd": 2450000
}

GET /orders_demo/_doc/order-1

GET /orders_demo/_search
{
  "query": {
    "ids": {
      "values": ["order-1"]
    }
  }
}
```

For a brief interval after the write, GET by ID can return the document while search by ID finds no hits yet. This gap depends on the refresh schedule and actual shard state, so it will not reproduce on every run if the index happened to refresh in between.

Note: `GET /_doc/id` with `realtime=false` behaves differently from default real-time GET. Likewise, **searching on the `_id` field is still a search**, not automatically turned into a real-time GET just because the query targets IDs.

## 3. Three `refresh` Values on a Write Request

The `refresh` parameter on supported write APIs controls **when a request's changes are made visible to search**, without changing the JSON content written.

| Value | Main Behavior | When Does the Request Return? | Trade-off |
|---|---|---|---|
| `refresh=false` | **Neither triggers an immediate refresh nor waits** for one | After normal write processing completes | High throughput; search may not see the document immediately |
| `refresh=true` | **Forces an immediate refresh** on shards touched by the operation | After the affected refresh completes | Search sees it fast, yet incurs searcher/segment overhead; repeating per write strains resources |
| `refresh=wait_for` | **Waits for a refresh** to make changes searchable rather than forcing one normally | Once an appropriate refresh occurs; may wait until the next cycle | Often more efficient than `true` for read-after-write, though adds request wait time and has edge cases |

**Do not equate `refresh=false` with "disabling index refresh".** It merely declines to request a refresh for the current call. The index can still be refreshed by its periodic schedule, other requests, or administrative actions.

### 3.1. `refresh=false`: Common Default for Index/Update/Delete

Example:

```http
PUT /orders_demo/_doc/order-2?refresh=false
{
  "status": "new",
  "total_vnd": 1500000
}
```

Many document write APIs default to `refresh=false` behavior when omitted. This lets Elasticsearch batch changes across refresh cycles and avoid extra refresh work per request.

**Consequence:** the write response can succeed before search sees `order-2`. If the business accepts a brief visibility delay, this is usually the best choice for continuous ingestion.

### 3.2. `refresh=true`: Force Visibility Before Returning Response

```http
PUT /orders_demo/_doc/order-3?refresh=true
{
  "status": "new",
  "total_vnd": 1750000
}
```

Once the request completes successfully, a subsequent `_search` targeting the appropriate shard/index will generally see the newly written change. Elasticsearch refreshes **the primary/replica shards involved in the operation**, not necessarily every shard of every index in the cluster.

Notable costs:

- Immediate searchability requires opening new searchers and working with small segments.
- Writing many documents with `refresh=true` on each request creates many small segments, increasing search and merge overhead.
- Increases CPU, I/O, write latency, and cluster pressure under load.

Therefore, choose `refresh=true` only for specific needs—**not as a way to improve data durability**.

### 3.3. `refresh=wait_for`: Wait for an Appropriate Refresh

```http
PUT /orders_demo/_doc/order-4?refresh=wait_for
{
  "status": "new",
  "total_vnd": 2250000
}
```

Instead of forcing an immediate refresh in normal circumstances, the request **waits** for the next refresh that makes the change searchable. Multiple concurrent write requests can share a single refresh, reducing tiny ad-hoc refreshes.

The trade-off is that the client keeps the request open longer, depending on `index.refresh_interval`, cluster health, and triggered refreshes. `wait_for` does not mean "wait exactly 1 second"; it waits for an **actual refresh event**.

**Important exception:** if the number of waiting refresh listeners on a shard hits its limit, Elasticsearch can **force a refresh** instead of queuing another listener for a `wait_for` request. The write response can report this via `forced_refresh: true`. Thus, `wait_for` is a "wait if possible" policy, **not a guarantee that no refresh is ever triggered**.

## 4. Timeline of the Three Policies

Assuming the index has periodic refresh enabled and no network errors:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Elasticsearch write
    participant S as Searcher
    C->>E: PUT doc-A?refresh=false
    E-->>C: Write response
    C->>S: _search doc-A
    S-->>C: May not see doc-A yet
    Note over E,S: Next refresh cycle
    E->>S: Refresh
    C->>S: _search doc-A
    S-->>C: Sees doc-A
    C->>E: PUT doc-B?refresh=true
    E->>S: Refresh affected shards
    E-->>C: Response after refresh
    C->>S: _search doc-B
    S-->>C: Sees doc-B
    C->>E: PUT doc-C?refresh=wait_for
    Note over E,S: Wait for periodic or other refresh
    E->>S: Appropriate refresh
    E-->>C: Response once doc-C is visible
```

This diagram is a conceptual model. Actual refresh timing, interleaving across concurrent requests, and shard replicas can be more complex; background refreshes may occur while a request is in flight. Therefore, no fixed millisecond figure is guaranteed across all clusters.

### 4.1. Comparing via Business Questions

| Question | Usually Reasonable Choice |
|---|---|
| Data ingested continuously; brief search delay is acceptable? | `refresh=false` |
| Small test needs to find the document before the next assertion? | `refresh=wait_for`, or `refresh=true` if immediate refresh is genuinely required |
| User creates a tag and immediately opens a list filtered by that tag? | `refresh=wait_for` if wait latency fits UX |
| Bulk loading thousands of documents? | Bulk batches with `refresh=false`, or one `refresh=wait_for` bulk when needed immediately after |
| Data requires transactions or higher durability? | Design replication/durability/snapshots separately; **never use refresh as the answer** |
| Need to read a specific record by ID right after writing? | Real-time GET usually suffices; no need to force refresh just for GET |

## 5. `index.refresh_interval`: Background Schedule, Not a Per-Write Parameter

Elasticsearch provides `index.refresh_interval` to control the **periodic refresh interval** of an index when refresh conditions apply. In many self-managed deployments, the default is **about 1 second**, though default behavior depends on index activity and product deployment—for example, serverless environments may use another default (such as 5 seconds).

An easily missed detail: under some default setups, Elasticsearch optimizes by running periodic refreshes only on indices that **received search requests recently** (typically within the last ~30 seconds). When deterministic behavior is required, check settings and your running version/deployment rather than extrapolating from a textbook number.

### 5.1. Reading the Refresh Interval

```http
GET /orders_demo/_settings?include_defaults=true
```

If `index.refresh_interval` is not explicitly set, inspect default settings and environment policies. Never hardcode "always 1 second" into an SLA simply because an example showed that default.

### 5.2. Setting an Explicit Interval

Example on a test index:

```http
PUT /orders_demo/_settings
{
  "index": {
    "refresh_interval": "5s"
  }
}
```

A value of `5s` expresses a desired ~5-second periodic refresh cycle—**not a promise that every request waits exactly 5 seconds**, nor does it control translog durability or replica counts. A write may arrive right before a refresh or wait for most of the interval.

### 5.3. What Does `refresh_interval=-1` Mean?

```http
PUT /orders_demo/_settings
{
  "index": {
    "refresh_interval": "-1"
  }
}
```

`-1` **disables automatic periodic refreshes**. It is useful during controlled bulk loads, yet introduces an important risk:

> When periodic refresh is disabled, a `refresh=wait_for` request can **wait indefinitely** until a refresh is triggered by something else. Do not issue `wait_for` in a sequential step expecting it to finish on its own while the interval is disabled.

To restore periodic refresh on a test index:

```http
PUT /orders_demo/_settings
{
  "index": {
    "refresh_interval": "1s"
  }
}
```

During large loads, if you temporarily disable periodic refresh, document the steps to **re-enable it** and **trigger the needed refresh** in your runbook. Never change production settings merely to try out examples.

## 6. Verifiable Lab: `false` → `true` → `wait_for`

Run on a **dev/test cluster**. Every step targets only the `refresh_modes_lab` index you create. Commands use Kibana Dev Tools syntax; with curl/HTTP clients, supply headers, JSON, and appropriate credentials.

### 6.1. Create an Index with Periodic Refresh Intentionally Disabled

First use `refresh_interval=-1` to observe `refresh=false` with minimal interference from periodic refresh timing:

```http
PUT /refresh_modes_lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "refresh_interval": "-1"
  },
  "mappings": {
    "properties": {
      "status": { "type": "keyword" },
      "message": { "type": "text" },
      "created_at": { "type": "date" }
    }
  }
}
```

One primary and zero replicas allow the lab to run on a single-data-node test cluster; this is **not** a production data redundancy recommendation. If the index already exists, choose another name instead of deleting or overwriting arbitrarily.

### 6.2. Write with `refresh=false`

```http
PUT /refresh_modes_lab/_doc/order-false?refresh=false
{
  "status": "new",
  "message": "Order created without immediate refresh",
  "created_at": "2026-11-29T09:00:00Z"
}
```

Read by ID:

```http
GET /refresh_modes_lab/_doc/order-false
```

Expected result: GET sees `order-false` even without periodic refresh. Next, search:

```http
GET /refresh_modes_lab/_search
{
  "query": {
    "term": {
      "_id": "order-false"
    }
  }
}
```

In this newly created lab index with periodic refresh off and no other refresh triggers, search is expected to return **no hits yet**. This is a visibility observation; it does not mean the write was lost.

### 6.3. Manual Refresh and Search Again

```http
POST /refresh_modes_lab/_refresh

GET /refresh_modes_lab/_search
{
  "query": {
    "term": {
      "_id": "order-false"
    }
  }
}
```

After `_refresh` succeeds, the new search is expected to find `order-false`. Manual refresh is index-scoped and can operate across **all shards of the targeted index**, so do not call it after every document in high-load systems.

### 6.4. Write with `refresh=true` Even While Periodic Refresh Is Disabled

```http
PUT /refresh_modes_lab/_doc/order-true?refresh=true
{
  "status": "new",
  "message": "Order created with immediate refresh",
  "created_at": "2026-11-29T09:01:00Z"
}

GET /refresh_modes_lab/_search
{
  "query": {
    "term": {
      "_id": "order-true"
    }
  }
}
```

Because the write requested an immediate refresh, a search right after the successful response is expected to see `order-true`, **even though periodic refresh is still `-1`**. The request parameter and the interval setting are independent mechanisms.

### 6.5. Re-Enable Periodic Refresh **Before** Testing `wait_for`

This order is mandatory in the lab to avoid blocking indefinitely:

```http
PUT /refresh_modes_lab/_settings
{
  "index": {
    "refresh_interval": "1s"
  }
}
```

After the setting update succeeds, send:

```http
PUT /refresh_modes_lab/_doc/order-wait?refresh=wait_for
{
  "status": "new",
  "message": "Order created after waiting for a refresh",
  "created_at": "2026-11-29T09:02:00Z"
}

GET /refresh_modes_lab/_search
{
  "query": {
    "term": {
      "_id": "order-wait"
    }
  }
}
```

The PUT request may take longer than a `refresh=false` write because it waits for a refresh; once the response succeeds and the refresh has occurred, search is expected to have a hit. Do not try to predict exact latency by subtracting a fixed 1-second mark, as refresh cycles and system load are not synchronized with when you send the request.

### 6.6. Record Observations

| Experiment | Periodic Refresh | Write Policy | Real-Time GET After Write | Search Immediately After Write/Response |
|---|---|---|---|---|
| A | `-1` | `false` | Usually sees document | Usually not yet visible without another refresh |
| B | `-1` | `true` | Sees document | Sees document via write-triggered refresh |
| C | `1s` | `wait_for` | Sees document | Sees document once PUT finishes successfully |
| D | `1s` | `false` | Usually sees document | May not see until next periodic refresh |

Actual results also depend on refreshes triggered by other actors, cluster state, and read timing. In automated tests, define expected behavior from **responses and policies**, rather than asserting that search cannot see a document before a fixed wall-clock duration.

## 7. Updates and Deletes Are Also Affected by Refresh

Refresh applies to more than document creation. Updates and deletes affect what the searcher sees, so a search immediately after a write can reflect a **stale state** or a deleted document until refreshed.

### 7.1. Updating a Status

Suppose `order-wait` currently has status `new`. Update it with `refresh=wait_for`:

```http
POST /refresh_modes_lab/_update/order-wait?refresh=wait_for
{
  "doc": {
    "status": "confirmed"
  }
}

GET /refresh_modes_lab/_search
{
  "query": {
    "term": {
      "status": "confirmed"
    }
  }
}
```

After the success response, a new search is expected to find `order-wait` with `confirmed`. This is not because update "edited one column in place" inside an old segment: at the Lucene layer, Elasticsearch creates a newly indexed version of the document and handles the old version per update/segment lifecycle rules.

If the update used `refresh=false`, real-time GET can already see `confirmed` while search still reads the `new` version until the next refresh.

### 7.2. Deleting a Document

```http
DELETE /refresh_modes_lab/_doc/order-wait?refresh=wait_for

GET /refresh_modes_lab/_doc/order-wait

GET /refresh_modes_lab/_search
{
  "query": {
    "term": {
      "_id": "order-wait"
    }
  }
}
```

After a successful delete and refresh, GET by ID returns not found and subsequent searches no longer return the hit. With `refresh=false`, search can still return the old version during the pre-refresh window; keep this in mind when designing "delete then disappear from list" UX.

**Semantic caution:** refresh does not guarantee immediate physical erasure of every byte on storage or deletion from old snapshots. Retention and data erasure goals require separate policies.

## 8. Bulk Indexing: Choose Refresh per **Batch**, Not per Item

When ingesting many documents, instead of sending 1,000 separate requests with `refresh=true`, consider grouping them into one or more `_bulk` batches. The Bulk API accepts a `refresh` parameter for the whole request:

```http
POST /refresh_modes_lab/_bulk?refresh=wait_for
{"index":{"_id":"bulk-1"}}
{"status":"new","message":"First bulk order","created_at":"2026-11-29T09:03:00Z"}
{"index":{"_id":"bulk-2"}}
{"status":"new","message":"Second bulk order","created_at":"2026-11-29T09:04:00Z"}
```

The bulk body uses **NDJSON**: each action/metadata sits on one line and each document source sits on the following line for index actions. HTTP clients must use `Content-Type: application/x-ndjson` and a proper trailing newline; Kibana Dev Tools supports multiline syntax directly.

When using `refresh=wait_for` with bulk, Elasticsearch waits for refreshes on **the shards that actually received items in the request**, not necessarily every shard of the index. If a bulk touches three shards of a five-shard index, the policy does not imply all five shards are actively refreshed.

### 8.1. Why Is Bulk Beneficial?

- Reduces overhead of many individual requests.
- A batch with `refresh=wait_for` can register one or a few listeners per affected shard instead of massive numbers of listeners from independent requests.
- Lets applications explicitly define "which batch must become searchable before the next step".

However, **Bulk HTTP 200 does not guarantee all items succeeded**. Inspect `errors` in the response and each item's status/error. An item hitting a mapping error, version conflict, or rejection is not "rescued" by refresh.

### 8.2. Common High-Volume Ingestion Workflow

When loading millions of documents that do not need to serve search mid-load:

1. Create the index and appropriate mapping; define visibility SLAs.
2. Benchmark bulk size and concurrency rather than using one giant batch.
3. Use `refresh=false` across ingestion batches.
4. If you intentionally pause/adjust `index.refresh_interval`, include a step to restore the proper setting afterward.
5. After checking per-item write outcomes, issue **one deliberate refresh** or appropriate refresh wait before putting the index into search service.
6. Verify `_count`, sample queries, shard health, and data quality before cutover.

Do not blindly set `index.refresh_interval=-1` in production while active search runs, as data may fail to appear on time and `wait_for` requests may hang waiting.

## 9. `refresh=wait_for`: Refresh Listeners, Wait Times, and Forced Refresh

When a `refresh=wait_for` write finishes writing, Elasticsearch can register a **listener** on the shard to detect when a refresh makes the change searchable. Under normal operation, requests waiting together for a refresh do not each force their own refresh.

Yet listeners and resources are finite:

- Elasticsearch caps waiting listeners per shard via settings such as `index.max_refresh_listeners`.
- Once that cap is reached, a `refresh=wait_for` write can **force a refresh**, similar to `refresh=true`'s visibility guarantee.
- Some write responses include `forced_refresh`; if `true`, understand the operation caused a forced refresh per API/version mechanics rather than assuming wait policy always avoids refreshes.
- Many concurrent HTTP requests waiting for refresh hold open connections, consume resources, and risk client, proxy, or load-balancer timeouts.

### 9.1. The Problem with `index.refresh_interval=-1`

If periodic refresh is disabled:

```text
PUT doc?refresh=wait_for
       |
       v
Internal write succeeds
       |
       v
Wait for refresh ............. ?
       |
       +-- No periodic refresh -> may wait very long
       |
       +-- POST /index/_refresh from another request -> can unblock
       |
       +-- Refresh forced by another mechanism -> can unblock
```

**Do not issue sequentially** a `wait_for` request followed by `POST /_refresh` in the same synchronous thread: the second step cannot execute until the first returns. Enable periodic refresh beforehand, or coordinate a refresh from an independent thread only deliberately with risks understood.

### 9.2. A Timeout Does Not Tell You Whether the Write Occurred

If a client times out waiting on `refresh=wait_for`, the write **may have already applied successfully** on the server. A timeout does not prove the document was not written, and blind retries can cause duplicate side effects or overwrite newer edits.

Safeguards:

- Use a stable `_id` or appropriate idempotency key to identify business commands.
- For unique creations, consider `op_type=create` and handle 409 per policy.
- For concurrent updates, use `if_seq_no`/`if_primary_term` or source versions where appropriate.
- Read actual state before deciding to retry; distinguish network/timeout errors from mapping, permission, or conflict errors.
- Set reasonable client request timeouts, yet **do not treat increasing timeouts as a fix for all refresh issues**.

## 10. Refresh Is **Not** Flush, Commit, Fsync, Replication, or Snapshot

A common misconception treats `refresh=true` as a promise that data is "safely written to disk" and recoverable from any disaster. That is false.

| Mechanism | Question It Addresses | Related Concepts |
|---|---|---|
| **Refresh** | Can searchers see the recent changes yet? | Search visibility, Lucene readers/segments |
| **Translog + durability policy** | Under what policy are recent operations protected against crashes? | Translog, fsync, `index.translog.durability` |
| **Flush / Lucene commit** | How are segment commits and translog lifecycle managed? | Segment commit, translog generation |
| **Replication** | How many shard copies retain/recover data? | Primary, in-sync replicas, shard availability |
| **Snapshot** | Is there an independent data copy for restoring lost indices/clusters? | Repository, snapshot/restore |

Elasticsearch maintains appropriate translog durability settings to protect acknowledged writes, which is **separate** from refresh. Switching from `false` to `true` does not increase replica counts, alter transactional database commit guarantees, create backups, or turn multi-document batches into atomic transactions.

### 10.1. `wait_for_active_shards` Is Not Refresh Either

`wait_for_active_shards` controls **active shard copies required before starting a write**, whereas `refresh=wait_for` controls **search visibility after a write**. Both names contain `wait_for`, yet they wait on completely different conditions.

Example:

```http
PUT /refresh_modes_lab/_doc/order-policy?wait_for_active_shards=1&refresh=wait_for
{
  "status": "new",
  "message": "Wait for shard availability and search visibility",
  "created_at": "2026-11-29T09:05:00Z"
}
```

In a single-primary, zero-replica lab, `wait_for_active_shards=1` requires the primary to be active before proceeding; `refresh=wait_for` waits for changes to become searchable afterward. The two conditions are independent, and neither **replaces snapshots**.

## 11. When Read-After-Write Is Needed, Identify **Which API Is Reading**

Not every "write then read immediately" feature requires refresh:

| Application Behavior | Read Via | Suggestion |
|---|---|---|
| Create order then open detail page by ID | `GET /_doc/id`, real-time by default | `refresh=false` can suffice if only ID lookup is needed |
| Create order then open filtered status list | `_search` | Consider `refresh=wait_for` if immediate visibility is needed |
| Save form edit then verify via GET | Real-time GET | Do not force refresh just for ID verification |
| Save then run a fresh aggregation | `_search` + aggregations | If new changes must be included, wait for appropriate refresh |
| Batch write then surface new data on dashboard | Bulk + search | Wait for refresh at batch boundaries or cutover, not per item |
| Query using scroll/PIT opened before write | Old search context snapshot | **May not** see new writes even after refresh; must open a new search context |
| Finalize order or deduct official inventory | Transactional source of truth | Never rely on search visibility for transactional guarantees |

**Pitfall:** Point-in-time (PIT) or scroll contexts preserve a view of data from when the search context was opened. Subsequent refreshes do not retroactively expose new documents inside an already-open context. So before suspecting a refresh failure, confirm the search request uses a fresh context.

### 11.1. Full-Text Search and Relevance

Analyzers, BM25, Query DSL, filters, and sorting only operate on documents visible to the current searcher. If a document is not yet searchable because it has not refreshed, raising boosts or changing `match` to `term` **will not fix** visibility.

Conversely, if a refresh already happened and the query still misses the document, check mappings, analyzers, indexed values, target index/alias, routing, permissions, and filters. Refresh does not guarantee a document matches **every query**.

## 12. Java API Client and Spring Data Elasticsearch Applications

The Java API Client lets you pass refresh policies on supported calls. The example below assumes an `ElasticsearchClient client` connected to a cluster with `refresh_modes_lab` ready.

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Refresh;
import co.elastic.clients.elasticsearch.core.IndexResponse;
import java.io.IOException;
import java.util.Map;

public class OrderSearchWriter {
    private final ElasticsearchClient client;

    public OrderSearchWriter(ElasticsearchClient client) {
        this.client = client;
    }

    public IndexResponse writeAndWaitForSearch() throws IOException {
        Map<String, Object> order = Map.of(
            "status", "new",
            "message", "Created from Java client",
            "created_at", "2026-11-29T09:06:00Z"
        );

        return client.index(i -> i
            .index("refresh_modes_lab")
            .id("java-order-1")
            .refresh(Refresh.WaitFor)
            .document(order)
        );
    }
}
```

The example uses the `Refresh.WaitFor` enum in compatible Elasticsearch Java API Client versions; check package/method names against your project's client version. The snippet **does not initialize the client** and focuses purely on the write's refresh policy.

### 12.1. At Which Layer Should You Choose the Policy?

- **Data-writing repository/service:** default to fast writes, avoiding forced refreshes on every operation.
- **Use cases needing immediate search results:** apply `wait_for` specifically to that request/batch.
- **Integration test layer:** use `wait_for` or controlled refreshes so assertions do not depend on polling or hardcoded sleeps.
- **High-volume ingestion pipelines:** manage batches, throughput, and search visibility timing as part of operational procedures.

With Spring Data Elasticsearch, refresh policy configuration may live on operations/templates or requests depending on library version. Check your version's supported APIs rather than assuming every `repository.save(...)` directly sets `refresh=wait_for`.

### 12.2. Never Rely on `Thread.sleep(1000)` as a Guarantee

Anti-pattern:

```java
repository.save(order);
Thread.sleep(1000); // Does not guarantee refresh in every environment
// search and assume order is definitely visible
```

Assuming "sleeping one second" suffices can fail if the interval differs, the index is idle from searches, the cluster is slow, periodic refresh is disabled, or the request landed right after a cycle. It also slows tests unnecessarily. Use a refresh policy/explicit refresh, or poll with clear timeouts and error diagnostics when genuinely testing system convergence.

## 13. Observing and Diagnosing Refresh Latency

Useful APIs on a test index:

```http
GET /refresh_modes_lab/_settings?include_defaults=true

GET /refresh_modes_lab/_stats/refresh,segments,indexing,search?pretty

GET /_cluster/health/refresh_modes_lab?pretty

GET /_cat/shards/refresh_modes_lab?v=true&h=index,shard,prirep,state,node
```

`_stats` reveals counters and timings for refreshes and other operations; `_settings` shows intervals; health/shard APIs check shard status. Observe **trends over time** rather than over-interpreting a single metric snapshot.

| Symptom | Hypothesis to Check | Resolution |
|---|---|---|
| Write 201 yet `_search` has no hit | Not refreshed yet, or query/filter mismatch | Check real-time GET, mappings, and refresh policy |
| Real-time GET sees new status, search shows old | Searcher has not seen updated version yet | Wait for refresh / apply policy where truly needed |
| Delete succeeded yet search still has hit | Not refreshed or stale search context | Run fresh search after refresh; check PIT/scroll |
| `wait_for` waits too long | Long interval, `-1`, or slow shard/load | Inspect settings, shard health, and latency; adjust policy |
| Many `forced_refresh: true` | High waiting load, listener cap hit, or request-forced refresh | Batch via bulk, reduce concurrent waits, review policy frequency |
| Indexing throughput drops when each write uses `true` | Too many refreshes and small segments | Use `false`/`wait_for` as needed; batch writes |
| Flaky tests after `refresh=false` | Tests depend on background refresh timing | Use `wait_for`/explicit refresh instead of sleeps |
| Bulk returns HTTP 200 yet documents missing | Some items failed, or not refreshed yet | Check `errors` and item statuses before addressing visibility |
| Search still misses after `wait_for` | Wrong index/alias, filter, analyzer, permissions, stale PIT, or failed write | Inspect write response and query target; don't just tweak intervals |

### 13.1. Distinguishing Refresh Issues from Routing/Replica Issues

If an index has multiple primaries/replicas, writes route to the document's shard group. If search hits a different alias, uses constrained routing, or experiences shard failures, results may diverge from expectations. **Refresh only makes written changes visible within the relevant shards**; it does not fix picking the wrong index or guarantee all shards are healthy.

If `_search` reports shard failures or timeouts, inspect `_shards`, cluster health, and error responses before blaming refresh.

## 14. Performance Design: Total Time Is Not Just Write Latency

A typical user flow looks like:

```text
Client clicks Save
       |
       v
Elasticsearch write ----> (indexing/replication)
       |
       +-- refresh=false    -> earlier response, search may wait
       |
       +-- refresh=true     -> refresh immediately, response after refresh
       |
       +-- refresh=wait_for -> wait for next refresh, response when visible
       |
       v
Subsequent search/aggregation
       |
       v
UI displays results
```

If a use case requires **search to see the change before the UI finishes saving**, optimize **end-to-end time from Save until the query sees the data**, rather than looking only at P50 index-command latency. For example, `refresh=false` returns faster on the write, yet forcing the app to poll search can yield a worse overall experience than `wait_for`.

Conversely, for log/telemetry pipelines ingesting tens of thousands of events per second, making every event wait for refresh is wasteful if dashboards tolerate a few seconds of lag. Set visibility SLAs per flow instead of forcing one policy across the entire service.

### 14.1. Signals Worth Benchmarking

- Writes/sec rate, open `wait_for` requests, and forced refresh count.
- P50/P95/P99 write latency per refresh policy.
- Refresh total/time, segment count, merge cost, CPU/I/O, and search latency.
- Index size, shard count, replica count, and concurrent ingest/search load.
- Time from write acknowledgment until business queries locate the record.

For fair benchmarks, use representative data, proper warm-up, identical cluster conditions, batch sizes, and shard counts. Never benchmark a single document in a lab and conclude `true` or `wait_for` is universally faster.

## 15. Quick Decision Rules

| Requirement | Starting Policy | Check Before Choosing |
|---|---|---|
| Continuous log and metrics ingestion | `refresh=false` | How much dashboard lag is acceptable? |
| Bulk import then publish a dataset | `false` during ingest, refresh/wait at end | Were all item errors handled and interval restored? |
| Create document then immediately **search** with filters | `refresh=wait_for` | Interval, latency, and concurrent request count |
| Create document then immediately **GET by ID** | `refresh=false` usually suffices | Are any searches/aggregations running in between? |
| Single test needing immediate results without periodic refresh | `refresh=true` or explicit `_refresh` | Scope strictly to the test |
| Update status then reload search dashboard | `refresh=wait_for` on critical actions | Multiple writers or different UX policies? |
| Admin tool requiring all shards of index refreshed | `POST /index/_refresh` with caution | Impact scope and resource load |
| Need durable data surviving crashes | Not solved by refresh | Replication, translog, snapshots, restore |

## 16. Common Pitfalls

**Pitfall 1 — "HTTP 201 means search already sees it."** Write success and search visibility are separate milestones.

**Pitfall 2 — "GET by ID sees it while search doesn't, so a replica was lost."** Check refresh and read API type first; real-time GET uses a different path than search.

**Pitfall 3 — "`refresh=false` means the index never refreshes."** Periodic refreshes or other refreshes can still run.

**Pitfall 4 — "`refresh=true` makes data more durable."** Refresh relates to searchers; it does not replace durability, replication, or snapshots.

**Pitfall 5 — "`refresh=wait_for` always waits exactly 1 second."** It waits for an actual refresh; intervals, environment, and load make wait times vary.

**Pitfall 6 — "`wait_for` never triggers a refresh."** Listener limits can force a refresh.

**Pitfall 7 — "Disable periodic refresh and use `wait_for` everywhere."** Requests can block indefinitely if nothing else triggers a refresh.

**Pitfall 8 — "Using `refresh=true` on every bulk item is best."** Opening searchers constantly wastes indexing/search resources; design per batch.

**Pitfall 9 — "`Thread.sleep(1000)` guarantees search visibility."** No such SLA exists when intervals, search activity, and cluster load vary.

**Pitfall 10 — "One refresh updates all older search contexts."** Already-open PIT/scroll contexts retain their pre-refresh view.

**Pitfall 11 — "Bulk HTTP 200 means every document is written and searchable."** Check every item before even considering visibility.

**Pitfall 12 — "If search doesn't see a document, just refresh harder."** Check query, mapping, analyzer, alias, routing, permissions, and shard errors.

## 17. Practice Exercises

### Exercise 1 — Prove GET Differs from `_search`

Create `refresh_modes_lab` with periodic refresh disabled; write `order-false` with `refresh=false`, then call real-time GET and search by `_id` before refreshing. Next call `POST /_refresh` and search again.

**Expected result:** understand why GET sees it earlier than search; refresh updates searchability without recreating the document.

### Exercise 2 — `refresh=true` Independent of Periodic Refresh

Keep `index.refresh_interval=-1` and write `order-true` with `refresh=true`. Search right after the response; note latency and state.

**Expected result:** separate request policy from periodic interval settings, and explain why `true` should not be used per item in massive ingestion.

### Exercise 3 — `wait_for` Needs a Refresh to Wait On

Set `index.refresh_interval=1s` first; write `order-wait` with `refresh=wait_for`, then search right after. Explain why you should not run this sequential experiment while periodic refresh is `-1`.

**Expected result:** understand what event `wait_for` waits on and the risk of hanging requests.

### Exercise 4 — Observing Updates and Deletes

Update `order-wait`'s `status` to `confirmed` with `refresh=wait_for`, then search by status. Delete the document with `refresh=wait_for` and test both GET by ID and `_search`.

**Expected result:** distinguish search visibility of old vs. new states before and after refresh.

### Exercise 5 — Checking the Bulk API

Send two valid items via `_bulk?refresh=wait_for` and one intentionally invalid mapping item in a test environment. Inspect `errors`, per-item statuses, and hit counts after bulk returns.

**Expected result:** learn that refresh policies do not validate failed items and bulk can partially succeed.

### Exercise 6 — Choosing Policies by Workload

For three flows—ingesting 20,000 log events/sec, saving an order then opening its ID detail page, and creating a tag then immediately filtering a list view—select policies and define visibility SLAs.

**Expected result:** avoid one-size-fits-all refresh policies; clarify when real-time GET suffices vs. when search must wait.

### Exercise 7 — Controlled Performance Measurement

On a test cluster, run equal-sized batches comparing `false`, `true`, and `wait_for`. Collect refresh statistics, segment counts, throughput, p95 latency, and search visibility latency.

**Expected result:** explain trade-offs with measured data rather than a single run or fixed sleep times.

## 18. Self-Check Questions

1. Why is a successful index response insufficient to confirm `_search` sees the document?
2. How does real-time GET differ from search?
3. Does `refresh=false` affect one request or disable the index's periodic refresh?
4. What does `refresh=true` actively do before returning a response?
5. What condition does `refresh=wait_for` wait for? Does it always avoid forced refreshes?
6. How does `index.refresh_interval` differ from the `refresh` parameter on writes?
7. Why shouldn't default interval values be treated as a one-second SLA?
8. What can happen when `refresh_interval=-1` and a request uses `refresh=wait_for`?
9. When should you use manual `POST /index/_refresh`?
10. Why can `refresh=true` on every document impact segments and merges?
11. What situation can `refresh=false` on updates and deletes create for search?
12. Why does Bulk HTTP 200 not mean all items succeeded?
13. Why are `wait_for_active_shards` and `refresh=wait_for` not the same condition?
14. If a client times out waiting on `wait_for`, can you conclude the document was not written?
15. Why can an already-open PIT/scroll miss data even after a refresh completes?
16. Does refresh replace translog, fsync, replication, flush, or snapshots?
17. In a save-then-GET-by-ID flow, why isn't `wait_for` strictly necessary?
18. When search still returns no hits after a refresh, what other factors should you check?
19. Why is sending a single bulk request usually better than thousands of individual `wait_for` requests?
20. Which metrics should you measure to evaluate refresh policies under a production-like workload?

## 19. Summary and Next Steps

**`refresh=false`** fits most write pipelines because it requests no extra refresh and does not block writes on searchers. **`refresh=true`** actively refreshes affected shards before completing the request, useful in low-write cases needing immediate visibility. **`refresh=wait_for`** waits for an actual refresh to make changes searchable, often striking a solid balance for read-after-write via `_search`, though interval, listener limits, and open waiting requests must be considered.

When combining document operations with Query DSL, aggregations, BM25, vector search, or dashboards, remember **search only evaluates data visible in the active searcher**. Yet refresh does not govern query correctness, mappings, shard routing, or data durability. From here, explore translog/flushes, Lucene segments, primary–replica replication, bulk indexing, refresh interval tuning, and testing search latency with Java or Spring Data Elasticsearch. The goal is choosing a policy **accurate enough for user experience, economical enough for the cluster, and verifiable by experiment**.
