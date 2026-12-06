# Change Visibility Latency and Near-Real-Time Semantics

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — examines how Java applications access NoSQL models including document, key-value, wide-column, and graph; practices driver selection and read/write design with MongoDB, Redis, Cassandra, and Neo4j, while evaluating indexes, consistency, transactions, scaling, and error handling.  
> **Chapter:** Search Stores. This lesson focuses on **near-real-time search (NRT)**: after updating data, **how soon do changes appear in search results**, what differs between *write acknowledged*, *read by ID*, and *search query*, and how a Java service must be designed so it never promises stronger consistency than Elasticsearch/OpenSearch can provide.

A seller renames a product from "Bàn phím cơ A" to "Bàn phím cơ A Pro". The MongoDB update API returns `200 OK`. A few hundred milliseconds later, the detail page fetched by ID already shows "A Pro", yet the search bar still returns "A". Assuming the save failed, the seller clicks save again; another worker consumes the duplicate event and updates the index a second time. If Java treats the search index as the source of truth for stock or pricing, the system can even make business decisions from stale data.

Search stores like Elasticsearch or OpenSearch provide **near-real-time search**, not a default guarantee that a search query immediately following an acknowledged index write will see the new content. To handle this properly, you must understand **refresh, searchers, translog, source of truth, ingestion pipelines, retries, and latency contracts**.

**Core thesis:** **"Acknowledged a write" does not mean "every search query already sees that write."** Two layers of latency must be measured: **from the primary data source to the search index** and **from the index receiving the change until search can see it**. NRT is a bounded visibility semantic, **not** a guarantee of distributed transactions, instantaneity, or cross-store snapshot consistency.

## 1. Learning Objectives

After this lesson, learners can:

1. Describe the `source of truth → event/outbox/CDC → index request → refresh → search result` flow and pinpoint where latency arises.
2. Distinguish **index acknowledgment**, **durability**, **refresh/search visibility**, **real-time GET**, **replica lag**, and **UI/application caches**.
3. Explain why Elasticsearch/OpenSearch are called **near-real-time**, rather than "immediately visible to queries once indexed."
4. Use and evaluate `refresh=false`, `refresh=wait_for`, `refresh=true`, `_refresh`, and `index.refresh_interval` per workload.
5. Reason about trade-offs between refresh frequency and indexing throughput, segment counts, merge cost, search latency, and resources.
6. Write Java code using the Elasticsearch Java API Client to index/search documents with proper parameters, stable IDs, timeouts, and business responses.
7. Design **read-your-writes UX** without forcing refreshes on every request or treating a search index as a transactional database.
8. Compute end-to-end latency and measure it via p95/p99 metrics, separating **index lag** from **refresh lag** and cache lag.
9. Handle duplicate events, out-of-order events, updates/deletes, and versions/tombstones when syncing projections from MongoDB/Cassandra/Neo4j/Redis.
10. Test NRT in staging using bounded-deadline visibility polling instead of `Thread.sleep(1000)` or `_refresh` to mask issues.

## 2. A Search Store Is a Read Model, Not Necessarily the Source of Truth

A polyglot Java system can be structured as:

```mermaid
flowchart LR
    U["Java API"] --> M["MongoDB\nProduct source of truth"]
    M --> O["Outbox / CDC"]
    O --> Q["Event transport"]
    Q --> W["Search indexer"]
    W --> S["Elasticsearch / OpenSearch"]
    U --> D["GET product by ID\nfrom source/cache"]
    U --> R["Search API\nfrom search store"]
    R --> S
    S --> R
```

Illustrative roles:

- **MongoDB** holds the product document and transactional price/name updates within its configured scope.
- **Outbox/CDC** supplies a recoverable signal whenever a document changes.
- **Indexer worker** transforms events into search-optimized documents.
- **Search store** optimizes full-text queries, filters, ranking, aggregations, and autocomplete per mappings and engine.
- **Redis** may cache product details; **Cassandra** stores access-pattern tables or event streams; **Neo4j** queries product–category–customer relationships. Each maintains its own consistency boundary.

Once MongoDB commits before the worker receives the event, the search index **is not updated yet**. Once the worker indexes successfully before refresh runs, search **does not necessarily see the update**. Once the search index refreshes while a CDN or browser still holds cache, **users still see stale content**.

No single concept of "synchronized" spans every layer. Always state **which layer** and **which milestone** you mean.

## 3. Timeline: Milestones from Source Write to User Display

Example product rename:

```text
t0  Java updates MongoDB successfully
t1  Outbox/event is consumed by the worker
t2  Elasticsearch acknowledges the index/update request
t3  Refresh opens a searcher that sees the new segment
t4  Search API queries and returns the updated document
t5  UI/browser renders the new result
```

```mermaid
sequenceDiagram
    participant A as Java API
    participant M as MongoDB
    participant W as Indexer
    participant S as Search store
    participant V as Search request
    A->>M: Update product v8
    M-->>A: Commit OK (t0)
    M-->>W: Outbox / CDC event (t1)
    W->>S: Index product v8
    S-->>W: Index acknowledged (t2)
    Note over S: Refresh / open new searcher (t3)
    V->>S: Search products
    S-->>V: Product v8 if queried on right index (t4)
```

Defining three latencies:

\[
L_{\text{pipeline}} = t_2 - t_0
\]

\[
L_{\text{refresh}} = t_3 - t_2
\]

\[
L_{\text{search-visible}} = t_3 - t_0
\]

Including cache/UI:

\[
L_{\text{user-visible}} = t_5 - t_0
\]

These milestones **must be measured via event markers or visibility probes**, not inferred solely from API response times. `t3` does not necessarily expose a direct per-document "just became visible" timestamp; measure it via **bounded polling** or telemetry at designed checkpoints.

### 3.1. Illustrative State Table

| Milestone | Primary Source | Search Index Write | Search Query | What Can Be Answered? |
| --- | --- | --- | --- | --- |
| Before t0 | V7 | V7 | V7 | No change yet |
| After t0, before t1 | V8 | V7 | V7 | Source committed; search not yet synced |
| After t2, before t3 | V8 | V8 received | Likely still V7 | Index ACK does not mean visible |
| After t3 | V8 | V8 | V8 if query scope matches with no other bugs | Change is searchable |
| After t3, browser cache active | V8 | V8 | V8 | UI may still show V7 |

This table assumes V8 arrived in order, targeted the right alias, passed query filters, and no competing writer overwrote backward. In real systems, verify each assumption.

## 4. Why Aren't Elasticsearch/OpenSearch "Immediately Searchable After Write"?

Lucene-based search engines use **write buffers, segments, and searchers**. Writing a change to an index does not automatically expose new documents to currently open searchers.

Conceptual model:

```mermaid
flowchart TD
    W["Index/Update/Delete request"] --> B["Indexing buffers / internal state"]
    B --> A["Write acknowledgment"]
    B --> F["Refresh opens new segment/searcher"]
    F --> Q["Search queries current snapshot/searcher"]
    B --> T["Translog / durability mechanisms"]
    T --> R["Flush / recovery lifecycle"]
```

Key terms to distinguish:

- **Indexing:** receiving and processing a document mutation.
- **Refresh:** making indexed changes visible to **search** by updating structures used by searchers. Refresh is lighter than a durable Lucene commit/flush, yet **not free**.
- **Flush:** an operation tied to Lucene commits and transaction log/recovery lifecycles per engine; not synonymous with refresh.
- **Translog:** a durability/recovery mechanism alongside other components; a mutation can be protected under translog rules **before** becoming search-visible.
- **Merge:** combining segments over time to keep index structures efficient; overly frequent refreshes spawn many tiny segments, increasing merge and search overhead.
- **Search:** reads from currently open searchers/segments, thus requiring refresh to observe pending writes.

**Never equate "refresh" with "fsync", "flush", "replication ACK", or "backup".** Refresh governs **search visibility**, whereas durability and failover require their own settings and fault models. Exact parameters and execution mechanics depend on the Elasticsearch/OpenSearch version.

## 5. Real-Time GET by ID Differs from Search Queries

A common surprise:

```http
PUT /products-search/_doc/tenant-a%7CSKU-42
Content-Type: application/json

{
  "tenantId": "tenant-a",
  "sku": "SKU-42",
  "name": "Bàn phím A Pro",
  "sourceVersion": 8
}
```

Immediately after PUT is acknowledged, two read paths can return different results:

```http
GET /products-search/_doc/tenant-a%7CSKU-42?realtime=true
```

and:

```http
POST /products-search/_search
Content-Type: application/json

{
  "query": {
    "term": { "sku": "SKU-42" }
  }
}
```

In Elasticsearch/OpenSearch supporting real-time GET semantics, **GET by document ID** can see newer writes via its dedicated lookup path even before refresh exposes them to `_search`. `_search` queries open searchers/index search views and may still return the prior version. `_mget` also supports real-time behavior per API/options.

**Caveats:** Do not treat real-time GET as an unconditional linearizable read across every topology and failure mode; replica routing, data loss, write policies, and request options still apply. Moreover, `GET /_doc/id` **cannot replace** full-text queries, filters, sorting, or aggregations.

### 5.1. Why "New Detail, Old Search" Can Be Valid Behavior

The UI might load the detail page via MongoDB by ID or search real-time GET, while the search listing uses `_search`. Those two read paths carry different semantics. In search products, explain this explicitly instead of treating **NRT** as an "intermittent bug" just because two views are not instantaneously identical.

### 5.2. Source GET by ID and Search GET by ID Also Differ

`GET product` from MongoDB obeys MongoDB read concerns. `GET _doc` from the search index reads a **projection**, which may not have received the source event yet. A real-time GET in Elasticsearch cannot see **an event that was never indexed**.

## 6. Refresh Interval: The Cadence of Change Visibility

Many search-store deployments execute **scheduled refreshes** or conditional refresh policies. Elasticsearch and OpenSearch vary in defaults and activity-based refresh behavior across versions; roughly 1-second cadences are common for interactive indexes, yet **never assume the entire system always runs at exactly 1,000 ms**.

Example configuration via compatible settings API:

```http
PUT /products-search/_settings
Content-Type: application/json

{
  "index": {
    "refresh_interval": "1s"
  }
}
```

Conceptual meaning: the index schedules refreshes roughly every second under applicable conditions. This is **not** an SLA guaranteeing "every change is always visible within 1 second"; queues, scheduling, CPU/IO load, shard state, refresh execution, caches, and continuous writes all affect actual lag.

### 6.1. Setting Refresh Too Short

Very frequent refreshes can:

- Increase segment/searcher turnover and engine work.
- Add CPU/IO, metadata/memory, and background merge pressure.
- Slow bulk indexing and inflate p95/p99 latency under high traffic.
- Fail to improve **outbox/CDC** lag when the bottleneck sits upstream of search.
- Degrade both write throughput and search response quality.

### 6.2. Setting Refresh Sparse

Increasing the interval can:

- Lower refresh frequency and overhead for write-heavy workloads.
- Improve bulk ingestion throughput under suitable conditions.
- Increase visibility delay for inserts, updates, and deletes.
- Break APIs promising low freshness unless another strategy is used.
- Suit backfill-heavy indexes where high delay is fine until triggering a refresh at import completion.

### 6.3. `refresh_interval = -1`

Some versions/configs allow:

```http
PUT /products-search/_settings
Content-Type: application/json

{
  "index": {
    "refresh_interval": "-1"
  }
}
```

This disables **scheduled refreshes** per supported config—it does **not** mean documents never become visible if manual refreshes or other triggers run. **Critical warning:** `refresh=wait_for` requests may block for a long time without scheduled refreshes; manage timeouts, lifecycles, and explicit refresh plans. Never use this on an interactive index without fully understanding its impact.

## 7. Three Refresh Modes on Write Requests

Index/update/delete/bulk APIs commonly accept a `refresh` parameter. Common semantics in Elasticsearch/OpenSearch:

| Mode | Meaning | Trade-off |
| --- | --- | --- |
| `refresh=false` (typical default) | Does not request an immediate refresh; change becomes visible after a later refresh | High throughput; immediate searches may be stale |
| `refresh=wait_for` | Waits until an eligible refresh makes this write visible | Increases request latency; generally avoids forcing refreshes per call |
| `refresh=true` | Triggers immediate refresh on involved shards so changes are searchable on response | Expensive; creates many small segments |
| `POST /index/_refresh` | Explicitly refreshes target index/shards | Useful for tests/maintenance; costly if called constantly |

### 7.1. `refresh=false`

```http
PUT /products-search/_doc/tenant-a%7CSKU-42?refresh=false
Content-Type: application/json

{
  "tenantId": "tenant-a",
  "sku": "SKU-42",
  "name": "Bàn phím A Pro",
  "sourceVersion": 8
}
```

A success response means the write was processed per index policy—it does **not** assert that searches against the alias/index already see V8 at response time. This is typically right for ingestion pipelines embracing eventual consistency.

### 7.2. `refresh=wait_for`

```http
PUT /products-search/_doc/tenant-a%7CSKU-42?refresh=wait_for
Content-Type: application/json

{
  "tenantId": "tenant-a",
  "sku": "SKU-42",
  "name": "Bàn phím A Pro",
  "sourceVersion": 8
}
```

The server holds the response until the mutation becomes searchable via an eligible refresh. Suitable when callers **genuinely need search-read-after-index** within the same index/shard scope and accept higher latency. However:

- It applies only to a **write that already reached the search index**, never waiting on events still in MongoDB or queues.
- It does not turn writes across multiple indexes into a transaction.
- If scheduled refresh is disabled, callers may wait for a manual refresh or timeout.
- When too many refresh listeners pile up, the engine may force a refresh; never claim `wait_for` *never* causes a refresh.
- Timeouts and retry policies are still required; dropped responses yield unknown outcomes.

### 7.3. `refresh=true`

```http
PUT /products-search/_doc/tenant-a%7CSKU-42?refresh=true
Content-Type: application/json

{
  "tenantId": "tenant-a",
  "sku": "SKU-42",
  "name": "Bàn phím A Pro",
  "sourceVersion": 8
}
```

This fits **select admin actions, deliberate tests**, or low-QPS flows demanding instant visibility that have been benchmarked. Never enable it across high-throughput APIs merely to make tests less flaky.

**Note:** "immediate refresh" does not guarantee searches return expected data if mappings/queries are wrong, aliases point elsewhere, filters exclude the doc, newer events overwrote it, application caches are stale, or security restricts it.

## 8. Refresh vs. Commit/Flush/Fsync and Replication

| Concept | Question It Answers | Does Not Guarantee |
| --- | --- | --- |
| Index ACK | How did the engine respond to the mutation? | Current searchers see the document |
| Refresh | Can search queries see index changes? | Backup/durability across all node-loss scenarios |
| Translog/durability policy | How are mutations protected/replayed? | Immediate full-text search visibility |
| Flush/segment commit | How are recovery checkpoints persisted? | Refresh timing within SLA |
| Replica ACK/cluster health | How many replicas acknowledged per policy? | Instant sync with MongoDB/Redis |
| Snapshot/backup | Can we restore after accidental deletion or cluster loss? | Freshness for live queries |
| Outbox/CDC | Do source writes emit recoverable events? | Workers/indexers caught up to all events |

Avoid saying "call `_refresh` so data isn't lost." Disaster recovery requires **snapshots/backups** and tested restore procedures; read-after-write search requires managing refresh and queries. The two goals often need different configurations.

## 9. Insert, Update, and Delete Exhibit Different Stale Symptoms

### 9.1. Insert Not Yet Visible

Right after an `index` response, `_search` may miss the new document. If the UI flips straight to search results to verify "is the new item listed?", it may appear empty despite a successful create.

### 9.2. Update Not Yet Visible

Searching `name:"A Pro"` may return nothing while `name:"A"` still returns the old document. When the source of truth holds V8, search reads may observe V7 throughout the NRT window.

### 9.3. Delete Not Yet Visible

After an acknowledged delete, `_search` may keep returning the document until refresh runs. If the API must **block revoked content immediately**, never treat stale search results as authorization decisions. When opening details, **check permissions and status at a trusted source/policy authority**.

### 9.4. Upserts and Updates Usually Create New Lucene Versions

Document mutations in search indexes typically create updated segment entries and mark older ones invalid upon refresh. Do not assume that because Elasticsearch calls an operation `update`, it mutates in-place and immediately becomes visible to every searcher.

### 9.5. Tombstones for Delete Events in Pipelines

If `DELETE(product V9)` arrives before `UPSERT(product V8)` due to queues or retries, a late V8 consumer can **resurrect the deleted document**. Enforce per-key event ordering or version/tombstone checks. Simply calling `DELETE /_doc` and hoping stale events never arrive is unsafe for async ingestion.

## 10. NRT Is Distinct from Pipeline Eventual Consistency

Staleness stems from two independent sources:

1. **Ingestion lag**: source events have not reached the search index yet.
2. **Refresh lag**: the search index received the change, yet searchers have not refreshed to see it.

Example:

```text
MongoDB commits V8 at t0
Outbox queue backlog: worker consumes at t0 + 15s
Indexer receives ACK at t0 + 16s
Refresh at t0 + 16.7s
Search sees V8 after ~16.7s
```

Lowering `refresh_interval` from 1s to 100 ms saves a tiny fraction when **15 seconds sit in queue backlog**. Measure each segment separately to target the real bottleneck.

### 10.1. Do Not Subtract Timestamps from Unsynchronized Clocks

Java instances, MongoDB, queues, and search nodes can experience clock skew. Subtracting timestamps captured on different machines requires clock synchronization and accounting for error margins. Prefer normalized source event timestamps, end-to-end tracing, or active probes measured on a single observer's monotonic clock.

### 10.2. P95/P99 Matter More Than Averages

If 99% of products appear within 1 second while 1% take 45 seconds, users still run into frustrating tail delays. SLOs must specify **percentiles and measurement definitions**, e.g., "95% of catalog updates searchable within 5 seconds of source commit," rather than vague "near-real-time search."

## 11. Designing Consistency Contracts for APIs and UI

Not every request needs to block on search refresh.

| Use Case | Correctness Requirement | Typical Sound Strategy |
| --- | --- | --- |
| Save product profile then view detail page | Author sees their own write | Return DTO from source/response; GET by ID from source |
| General search listing | Tolerates brief lag | NRT search; display freshness hint if needed |
| Checkout price / inventory | Must satisfy business invariants | Read and validate at source of truth during order creation |
| Search filter after status change | Demands "search sees change once API completes" | Consider `refresh=wait_for` on direct writes, or dedicated sync barrier |
| Backfilling millions of documents | Optimize throughput and cost | Bulk + sparse refresh; refresh at job end |
| Privacy erasure / access revocation | Must block access immediately | Authorization/source check independent of search hits |
| Point-in-time financial reporting | Exact consistent snapshot | Transactional/reporting source with matching semantics |
| Suggestions/autocomplete | Brief staleness fine; low latency key | NRT with dedicated freshness SLO |

### 11.1. Distinguishing "Save Succeeded" from "Search Updated"

An API can return:

```json
{
  "productId": "SKU-42",
  "sourceVersion": 8,
  "saveStatus": "COMMITTED",
  "searchIndexStatus": "PENDING"
}
```

This is an illustrative API response, not an Elasticsearch format. If UX needs to track search catch-up, expose **version/operation-ID status** or display the newly saved product optimistically in the UI until indexed.

Never claim `HTTP 200` from a MongoDB write means `searchIndexStatus=VISIBLE` unless the endpoint explicitly waited for verified search visibility under a clear contract.

### 11.2. Application-Level Read-Your-Writes

A practical pattern:

1. Java commits the change in the source of truth.
2. API returns the updated product DTO with its `version`.
3. UI updates optimistically or opens the detail page via source GET.
4. Search listing may lag; UI shows "updating search" if appropriate.
5. Once the backend verifies the index holds the target version and is visible under the right query scope, update status.
6. On deadline timeout, show pending/failure and trigger retry/reconciliation—never re-run business writes blindly.

This is **application-designed read-your-writes UX**, not a free property of arbitrary Elasticsearch search queries.

## 12. Java Elasticsearch API Client: NRT-Aware Reads and Writes

This example illustrates the typed `co.elastic.clients.elasticsearch.ElasticsearchClient` in compatible Java API Client 8.x/9.x style with common models. Dependencies, transports, auth, TLS, cluster versions, and JSON serialization must match your environment.

### 12.1. Search Document Read Model

```java
public record ProductSearchDocument(
    String tenantId,
    String sku,
    String name,
    boolean active,
    long sourceVersion
) {
    public String documentId() {
        return tenantId + "|" + sku;
    }
}
```

- Document IDs must be **deterministic** per entity and tenant so retries do not create duplicates.
- Never use `name` as the ID because names change.
- `sourceVersion` diagnoses projection lag and detects stale events, though **storing it in JSON alone never blocks out-of-order overwrites**.
- Map `tenantId`/`sku` as `keyword` for term/exact-match filtering and `name` as `text` with a suitable analyzer.
- Authorization attributes may be indexed for filtering, yet search results still pass through access policies where needed.

### 12.2. Illustrative Mapping Creation

```http
PUT /products-search
Content-Type: application/json

{
  "settings": {
    "index": {
      "refresh_interval": "1s"
    }
  },
  "mappings": {
    "properties": {
      "tenantId": { "type": "keyword" },
      "sku": { "type": "keyword" },
      "name": { "type": "text" },
      "active": { "type": "boolean" },
      "sourceVersion": { "type": "long" }
    }
  }
}
```

Typical syntax; verify version, permissions, and index templates before running. Provision/migrate indexes upfront rather than creating indexes per request. If using aliases for reindexing, point reads and writes at managed aliases.

### 12.3. Indexing Documents with Refresh Options

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Refresh;
import co.elastic.clients.elasticsearch.core.IndexResponse;

public final class ProductSearchWriter {
    private final ElasticsearchClient client;

    public ProductSearchWriter(ElasticsearchClient client) {
        this.client = client;
    }

    public IndexResponse indexAndWaitForRefresh(
            ProductSearchDocument document) throws Exception {

        return client.index(i -> i
            .index("products-search")
            .id(document.documentId())
            .document(document)
            .refresh(Refresh.WaitFor)
        );
    }

    public IndexResponse indexForBulkLikeIngestion(
            ProductSearchDocument document) throws Exception {

        return client.index(i -> i
            .index("products-search")
            .id(document.documentId())
            .document(document)
            .refresh(Refresh.False)
        );
    }
}
```

**Analysis:**

- `indexAndWaitForRefresh` uses `Refresh.WaitFor` for direct writes needing search visibility, risking added latency if scheduled refreshes are disabled or the cluster is busy.
- `indexForBulkLikeIngestion` uses `Refresh.False` to prioritize throughput and accept NRT semantics.
- `IndexResponse` reports write outcome; it does not prove "MongoDB/Redis committed jointly" or "queries on another alias see the doc."
- Client method/enum signatures vary across versions; **pin dependencies and test against your exact cluster version**, and never mix OpenSearch clients into Elasticsearch-packaged code.
- Exceptions after dispatch leave unknown outcomes; reconcile by document ID/version on retry.

Never add `refresh=true` to every import event just to make an integration test turn green.

### 12.4. Searching with a Tenant Filter

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.util.List;

public List<ProductSearchDocument> searchActiveProducts(
        ElasticsearchClient client, String tenantId) throws Exception {

    SearchResponse<ProductSearchDocument> response =
        client.search(s -> s
            .index("products-search")
            .query(q -> q.bool(b -> b
                .filter(f -> f.term(t -> t
                    .field("tenantId").value(tenantId)))
                .filter(f -> f.term(t -> t
                    .field("active").value(true)))
            ))
            .size(20),
            ProductSearchDocument.class
        );

    return response.hits().hits().stream()
        .map(hit -> hit.source())
        .filter(java.util.Objects::nonNull)
        .toList();
}
```

This assumes `tenantId` comes from an authenticated identity, `tenantId` is mapped as `keyword`, `active` is Boolean, and JDK supports `Stream.toList()`. Real applications add query text, sort/pagination, bounded sizes, timeouts, logging, and authorization; never accept raw index names or raw JSON/Cypher queries from clients.

**What must not be inferred:** Calling `searchActiveProducts` right after `indexForBulkLikeIngestion` can return stale results. That gap is the point of this lesson; define explicitly when stale responses are acceptable.

### 12.5. Reading a Document by ID

```java
import co.elastic.clients.elasticsearch.core.GetResponse;

GetResponse<ProductSearchDocument> response =
    client.get(g -> g
        .index("products-search")
        .id("tenant-a|SKU-42"),
        ProductSearchDocument.class
    );

if (response.found()) {
    ProductSearchDocument doc = response.source();
    // GET by ID uses real-time lookup semantics per API.
}
```

GET by ID differs from `_search`, yet still reads only the **search projection**. Before checkout or inventory decisions, consult the transactional source rather than trusting `doc.active` as a security or stock invariant.

## 13. OpenSearch and Client/Version Differences

OpenSearch shares **near-real-time visibility, refresh intervals, index/bulk, and search/GET** at a usage level. Still:

- OpenSearch's Java client uses its own packages/dependencies (e.g., `org.opensearch.client.opensearch.*` in modern lines); you cannot simply rename packages in an Elasticsearch project expecting identical models.
- Defaults, APIs, option names, idle-index behavior, refresh listeners, and Lucene optimizations vary by engine/version.
- Cloud/managed services impose distinct permissions, limits, and plugin sets; manual refresh or index-setting APIs may be restricted by policy.
- Mappings, analyzers, aliases, and routing directly affect whether queries find documents.

**Verify the exact documentation and cluster behavior** of your deployed engine before committing to SLOs or parameters. This lesson teaches shared principles alongside concrete Elasticsearch Java API Client examples rather than fabricating a unified SDK.

## 14. Bulk Indexing and Refresh Frequency: Batch vs. Single Operations

A pipeline importing one million products sends bulk requests to maximize indexing throughput rather than making each individual write immediately visible.

Sample request:

```http
POST /_bulk?refresh=false
Content-Type: application/x-ndjson

{"index":{"_index":"products-search","_id":"tenant-a|SKU-42"}}
{"tenantId":"tenant-a","sku":"SKU-42","name":"Bàn phím A Pro","active":true,"sourceVersion":8}
{"index":{"_index":"products-search","_id":"tenant-a|SKU-43"}}
{"tenantId":"tenant-a","sku":"SKU-43","name":"Chuột B","active":true,"sourceVersion":3}
```

The Bulk body is **NDJSON**, not a JSON array, and requires proper newlines. Responses report **per-item** statuses and can return `errors: true` even when the HTTP call succeeded, so **inspect per-item statuses/errors**, applying the same partial-failure discipline as other NoSQL batch APIs.

### 14.1. Bulk Response Success Does Not Mean Every Document Indexed

A bulk batch can have some items succeed while others hit mapping, validation, or throttling errors. Advancing the source checkpoint solely on HTTP 200 silently drops failed projections.

Separate two states:

1. **Indexed ACK:** each bulk item acknowledged by the engine.
2. **Search visible:** the item passed an eligible refresh and is discoverable by properly scoped search queries.

Retry only eligible failed items **by error class and idempotency policy**, never retrying mapping rejections forever.

### 14.2. Backfill and Refresh

For large backfills:

- Size batches and concurrency by bytes, mapping complexity, shard count, heap, and throttling.
- Consider temporarily lengthening `refresh_interval` or pausing scheduled refreshes under an operational runbook.
- Re-enable normal intervals and trigger an explicit refresh once backfilling finishes before serving queries.
- Use index aliases/reindexing so users do not search half-loaded indexes when contracts forbid it.
- Benchmark the whole pipeline: indexing throughput + merges + query p99 + time to desired search freshness.
- Never disable replicas or durability in production to chase speed without evaluating data-loss risk.

### 14.3. Refreshing Every Bulk Request Creates Heavy Load

If dozens of concurrent clients send 100-doc bulks with `refresh=true`, refresh operations spike dramatically. A well-tuned bulk strategy **batches changes**, relies on scheduled refreshes, confirms ingestion checkpoints, and reserves visibility waits strictly for narrow flows that require read-after-search.

## 15. NRT Across Shards, Replicas, and Aliases

Search indexes split across shards and may maintain replicas. Queries fan out across shards/replicas and merge hits. Keep in mind:

- Refresh/searchers operate within shard-copy scope per engine mechanics; they **do not create an ACID snapshot across the primary database and other indexes**.
- Queries executing while shards/replicas ingest and refresh at slightly different times can observe mixed freshness depending on routing and consistency behavior.
- `refresh=wait_for` applies to the involved mutation/shards, not a barrier for queued events or the whole read-model alias.
- Replication, failover, and cluster health shape availability and freshness beyond `refresh_interval` alone.
- Aliases can point across indexes or transition during cutovers; Java must distinguish **write aliases** from **read aliases** and validate mappings, filters, and routing.

### 15.1. A Misconfigured Read Alias Is Not Refresh Lag

```text
Indexer writes: products-v2
Search API reads: products-v1
Indexer refreshes v2: succeeds
Search API still sees stale data in v1
```

Raising refresh frequency **cannot fix** querying the wrong target. When debugging stale search, check `concrete index, alias, routing, tenant filter, document ID, sourceVersion`, and response metadata first.

### 15.2. Search Pagination Does Not Freeze a Cross-Request Snapshot

`from/size` or `search_after` over a changing index can produce duplicates or gaps across pages. **Point-in-time (PIT)** APIs stabilize search views on supported versions, yet a PIT opened after a refresh sees only documents **already visible at snapshot creation**—it does not pull in unindexed or unrefreshed events.

Never use PIT to "fix" source-to-index lag; it solves **search pagination stability**, a different concern.

## 16. Event Ordering, Duplicate Delivery, and Projection Versioning

Async pipelines can deliver or replay events out of order:

```text
t0: MongoDB Product version=7, name="A"
t1: MongoDB Product version=8, name="A Pro"
t2: event V8 arrives at indexer and is indexed
t3: event V7 arrives late and overwrites index
t4: Refresh -> search returns V7
```

Refresh worked fine; **the projection regressed**. Lowering `refresh_interval` fixes nothing—the bug is **event ordering/versioning**.

### 16.1. Deterministic Document IDs

```text
documentId = tenantId + "|" + productId
```

Benefit: writes for the same entity update one document ID, preventing retry duplicates under random IDs. However, **a stable ID alone never stops older events from overwriting newer ones**.

### 16.2. A Version Inside JSON Is Only Data

Model:

```json
{
  "tenantId": "tenant-a",
  "sku": "SKU-42",
  "name": "Bàn phím A Pro",
  "sourceVersion": 8
}
```

If an indexer handling V7 merely does:

```text
GET search doc -> sees V8
if event.version < current.version: skip
```

without atomic server-side protection, two concurrent workers still race between GET and INDEX. Enforce **server-side concurrency control/versioning**, serialize per aggregate key, or guard versions via an atomic ledger/state store. Elasticsearch provides optimistic concurrency (`if_seq_no`/`if_primary_term`) and external versioning; verify exact semantics, especially around deletes and tombstones.

### 16.3. Delete Arriving Before an Older Update

```text
V9: DELETE product SKU-42
V8: UPSERT product SKU-42 (arrives late)
```

If V9 deletes the document without retaining version/tombstone state long enough, V8 resurrects it. Defenses against resurrection:

- Keep logical tombstones (`deleted=true, sourceVersion=9`) in the projection for a retention window and filter them out of queries.
- Maintain a source/indexer version ledger with atomic per-aggregate checks.
- Partition streams by key to preserve ordering, ensuring recovery/replays maintain order.
- Use engine external versioning/conditional writes where deletion GC and version rules align.
- Periodically reconcile against the source of truth.

Never assume queue "at-least-once" delivery equals "exactly-once" business side effects.

### 16.4. Check Authorization at the Source When It Matters

NRT delete lag can leave a revoked document visible in search listings briefly. To protect sensitive data, APIs serving restricted payloads must re-check permissions/visibility against the authoritative state before returning details. Search filters are defense-in-depth, not the sole boundary.

## 17. Measuring Search Freshness by Version, Not Product Name

A flawed test:

```text
index name="A Pro"
sleep 1000 ms
search "A Pro"
assert hit found
```

This depends on refresh scheduling, analyzers, cluster load, clocks, query mappings, and fixtures—and does not even prove **which version** matched if `"A Pro"` existed earlier.

### 17.1. Use `sourceVersion` as the Verification Marker

With a deterministic document ID:

```text
Expected:
  id=tenant-a|SKU-42
  sourceVersion >= 8
  visible in scoped tenant-a/active query
```

Run a **real search query** with production-aligned filters and assert `hit._source.sourceVersion`. Using real-time GET by ID measures **GET visibility**, not **search visibility**.

### 17.2. Bounded-Deadline Polling Instead of Fixed Sleeps

Pseudocode:

```text
deadline = now + 5 seconds
while now < deadline:
    response = SEARCH filter docId/tenant
    if hit exists and hit.sourceVersion >= expectedVersion:
        return SEARCH_VISIBLE
    sleep backoff_with_jitter(50..250ms)
return TIMEOUT / SEARCH_NOT_YET_VISIBLE
```

Thresholds are illustrative; tune per test/SLO. Never turn polling into a busy loop overloading the cluster—especially if 1,000 user requests wait concurrently. At scale, use batch/synthetic probes or indexer confirmation events rather than per-request search polling loops.

#### 17.2.1. Java: Checking Whether SEARCH Sees `sourceVersion`

Example using synchronous Java API Client and an `ids` query (this runs a **search**, not real-time GET). Returns `false` if the target version is not observed within budget:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

static boolean awaitSearchVersion(
    ElasticsearchClient client,
    ProductSearchDocument expected,
    Duration budget
) throws Exception {
    if (budget.isNegative() || budget.isZero()
            || budget.compareTo(Duration.ofSeconds(30)) > 0) {
        throw new IllegalArgumentException("Invalid polling budget");
    }

    long deadline = System.nanoTime() + budget.toNanos();

    while (System.nanoTime() < deadline) {
        SearchResponse<ProductSearchDocument> result =
            client.search(s -> s
                .index("products-search")
                .query(q -> q.ids(ids ->
                    ids.values(expected.documentId())))
                .size(10),
                ProductSearchDocument.class
            );

        boolean visible = result.hits().hits().stream()
            .filter(hit -> expected.documentId().equals(hit.id()))
            .map(hit -> hit.source())
            .anyMatch(doc -> doc != null
                && expected.tenantId().equals(doc.tenantId())
                && doc.sourceVersion() >= expected.sourceVersion());

        if (visible) {
            return true;
        }

        long delayMs = ThreadLocalRandom.current()
            .nextLong(50, 151);
        TimeUnit.MILLISECONDS.sleep(delayMs);
    }

    return false; // SEARCH_VISIBLE not observed within budget.
}
```

This illustrates a **test or bounded synchronous worker helper**, not a polling loop for arbitrary HTTP requests. Set **per-call timeouts** smaller than remaining budget, cap concurrency, support cancellation, and handle shard/timeout errors separately. Checking `_id` and `sourceVersion` alone also does not prove the document matches full-text analyzers or business filters—when testing `active=false`, deletions, or analyzed search, assert against the **actual target query contract**.

### 17.3. Visibility Checks Must Match Target Query Semantics

When a document flips to `active=false`, a query filtering `active=true` **will exclude it** once visible. Verifying a **delete or filter exclusion** requires asserting both the **absence of the old version**, source state, and query behavior, not merely "found V9."

For an inactive product, query by `sku` without the `active` filter to confirm `active=false` is visible while verifying the active listing returns no hit. For hard deletes, pair with an operation ledger to distinguish "never existed" from "deletion became visible."

## 18. Change Visibility Latency SLOs

Sample contract:

> **Illustrative SLO:** 99% of product name updates committed in the source of truth are findable via tenant-scoped catalog search within 10 seconds under healthy cluster and normal operating conditions.

Measuring this SLO requires defining:

- **Start point:** source commit timestamp or outbox event commit?
- **End point:** index ACK, refresh, query seeing target version, or UI rendering?
- **Scope:** all products, active only, specific tenants or regions?
- **Change types:** inserts, updates, deletes (deletes often warrant their own metric).
- **Percentiles:** p50, p95, p99, max/budget, sampling strategy, and measurement window.
- **Error accounting:** DLQ events, dead indexers, wrong aliases, timeouts, outliers.
- **Backlog accounting:** queue age dashboards—never exclude stuck events that never reached the index just to make averages look clean.

### 18.1. Three Metrics That Cannot Substitute for Each Other

| Metric | What It Measures | Limitation |
| --- | --- | --- |
| `source_to_index_ack_ms` | Source commit to index ACK | Misses search visibility delay |
| `index_ack_to_search_visible_ms` | Index ACK to query visibility | Needs properly scoped probes/queries |
| `source_to_search_visible_ms` | True end-to-end NRT lag | Must capture both backlog and refresh |
| `ui_cache_age_ms` | Cache/UI staleness | Not search refresh lag |
| `event_pending_age_ms` | Age of oldest unindexed event | Detects stuck queues, not Lucene refresh |
| `search_query_p95_ms` | Query execution speed | Fast queries can still serve stale data |

**Warning:** `search_query_p95=20ms` does not mean product edits become searchable in 20 ms; those are completely orthogonal measurements.

## 19. Observing Elasticsearch/OpenSearch and the Java Application

Useful telemetry points:

| Component | Signal | Question |
| --- | --- | --- |
| Outbox/CDC | oldest event age, retry count, gaps/replays | Are changes reaching the indexer? |
| Indexer | events/s, index ACK/s, failed IDs, DLQ | Which documents failed indexing? |
| Bulk | per-item errors, retryable statuses, queue depth | Are partial failures being overlooked? |
| Search index | refresh count/duration, segments, merges | How expensive is refresh? |
| Search query | latency p50/p95/p99, timeouts, shard failures | Are shards healthy and targets right? |
| Version probe | expected vs. visible `sourceVersion` | Is search keeping pace with source? |
| Cache | TTL, invalidation success, age | Where is the UI getting stale data? |
| Cluster | health, recovery/relocations, disk pressure | Are infra issues inflating lag? |
| Aliases/routing | concrete indexes, write alias, read alias | Are indexer and Search API aligned? |
| Security | tenant filter misses/denials | Is staleness leaking restricted data? |

Engine metric names and stats APIs vary across versions; do not assume identical metric paths across every Elasticsearch/OpenSearch deployment. Emit **application-layer metrics** for end-to-end freshness, since the search engine does not know when MongoDB committed.

### 19.1. Useful Logging Without Leaking Sensitive Data

```text
eventId=e-9003
aggregateType=Product
aggregateIdHash=...
sourceVersion=8
sourceCommitAt=...
indexAckAt=...
searchVisibleAt=...
writeAlias=products-write
readAlias=products-read
retryAttempt=1
result=VISIBLE
```

Never log full product descriptions/PII, credentials, or raw tenant IDs as high-cardinality metric labels. Use correlation/trace IDs to link MongoDB outbox, Kafka/queues, workers, and Search API logs.

## 20. Issues Commonly Misdiagnosed as Refresh Lag

| Symptom | Possible Root Cause | How to Distinguish |
| --- | --- | --- |
| Search misses insert | Not indexed yet, unrefreshed, wrong query | Check outbox, index ACK, search query, and alias |
| GET by ID sees V8, search sees V7 | Pending refresh or query hitting different copy | Compare on same index/ID and inspect refresh |
| Search stuck on V7 even after refresh | V7 overwrote V8, wrong alias, cache | Check `sourceVersion`, concrete index, routing |
| Search misses inactive item | `active=true` filter working properly | Run unfiltered query to verify version |
| Document exists yet search term misses | Analyzer/tokenizer or field mapping | Check `keyword` vs. `text` and query type |
| Query empty in tenant B | Correct tenant filter or mislabeled data | Verify auth/tenant mapping; never remove filter |
| Item lingers in UI post-delete | Pending refresh, app cache, or CDN | Check each layer/TTL; verify auth at source before showing |
| Search returns two copies of entity | Random document IDs or overlapping reindex aliases | Check deterministic IDs and aliases |
| API returns stale doc from Redis | Incomplete cache invalidation | Do not "fix" via Elasticsearch refresh |
| Search queries very slow | Shards, segments, fan-out, heap overload | Profile query/refresh metrics, not CDC alone |
| `refresh=wait_for` hangs | Scheduled refresh disabled or busy cluster | Check settings, listeners, deadlines |
| Bulk HTTP 200 yet products missing | Ignored per-item errors | Inspect `errors` and each item outcome |
| "Lowered refresh to 100 ms, still 15 s lag" | Queue/indexer backlog | Measure source→ACK and ACK→visible separately |
| Search shows new version yet checkout misprices | Using search instead of source of truth | Fix transactional validation, not refresh |

Never guess "restart the cluster" when search appears stale. A structured check of **ID, alias, version, timestamps, and queue state** almost always pinpoints the cause without downtime.

## 21. Runbook for Investigating a Missing Change

Suppose `tenant-a|SKU-42` committed version 8:

1. **Check source:** does MongoDB hold version 8 committed, with a matching outbox event?
2. **Check transport:** was the event published/consumed, or is it in DLQ/retries/backlog? Check timestamps/event IDs.
3. **Check indexer:** did the worker send the index API call with the right ID, version, and target? What did the item response say?
4. **Check targets:** do write and read aliases resolve to the right concrete index/shards?
5. **Compare GET vs. search:** does GET by ID see V8? Does the search query use the right tenant/SKU/mapping?
6. **Check refresh:** inspect `refresh_interval`, refresh stats, index pressure, and any blocked `wait_for` calls.
7. **Check ordering:** did an older V7 arrive after V8 and overwrite it? Check tombstones/deletes.
8. **Check caches:** are API/browser/CDN layers serving cached search results?
9. **Verify consistency expectation:** does the use case accept NRT or require a read-your-writes barrier?
10. **Remediate root cause:** replay the right event, fix mappings/aliases, clear backlog, or tune refresh cleanly—never rely on continuous manual refreshes.

After fixing, test with a fresh versioned document and measure real **source-to-visible** latency. If projection data was lost, reconcile from the source of truth by tenant/partition.

## 22. Integration Testing: Proving NRT Without Blind Sleeps

Run integration tests against an Elasticsearch/OpenSearch instance matching production's version, with explicit mappings and real Java clients. Avoid assuming refreshes always tick on an exact 1-second boundary.

| Scenario | Setup | Expected Outcome |
| --- | --- | --- |
| Index `refresh=false` | Write V8, query immediately | Search may lag; never assert staleness is mandatory |
| Index `refresh=wait_for` | Write V8, wait for response | Scoped search sees V8 upon success |
| Index `refresh=true` | Write V8 in test | Search sees V8 without fixed sleep |
| Scheduled refresh | Intentional interval | Eventual visibility; measure timing distribution |
| Disable scheduled refresh | `refresh_interval=-1` in test | `wait_for` must not be assumed to finish quickly |
| Real-time GET vs. search | Write without explicit refresh | Verify divergent lookup vs. search visibility |
| Update V7→V8 | Change name/field | Search post-refresh finds V8 and drops old name |
| Delete | Delete document | Search post-refresh hides item; auth API does not wait on refresh |
| Inactive filter | `active=false` | Zero hits under `active` filter; verify version via unfiltered query |
| Pipeline backlog | Pause consumer briefly | Source commits quickly; source-to-ACK increases |
| Out-of-order events | V8 then V7 | Atomic version gate blocks regression |
| Duplicate event | Deliver V8 twice | Single document; no duplicate external effects |
| Delete then late V8 | Tombstone V9 | Deleted item does not resurrect |
| Partial bulk failure | One item mapping error | Indexer does not checkpoint entire batch |
| Wrong alias | Indexer v2, search v1 | Detects target mismatch rather than endlessly refreshing |
| Shard failure | One shard query errors | Classifies partial results; never claims full data |
| Client timeout | Index ACK dropped | Reconciles ID/version and retries safely |
| TTL/app cache | Cache holds V7 | Separates cache lag from search refresh lag |
| Excessive refresh | Bulk + `refresh=true` | Measures throughput, segments, p99 degradation |
| PIT pagination | Index mutates across pages | PIT holds only docs already visible at open time |
| Tenant isolation | Tenant B data present | Tenant A search leaks zero tenant B records |

### 22.1. Version-Polling Test Instead of Fixed Sleep

```text
Given:
  documentId = "tenant-a|SKU-42"
  expected sourceVersion = 8
  tenantId/sku mapped as keyword

When:
  Index event V8 with refresh=false
  Poll SEARCH with proper query up to 5s deadline
Then:
  If V8 visible before deadline -> PASS
  If not visible -> report timing/latency and FAIL SLO
  Never use real-time GET as proof of search visibility
  Never require search to be strictly stale immediately after index
```

NRT refreshes **can happen faster than the scheduled interval**, making "assert search does NOT see it immediately" inherently flaky. Tests should assert **eventual visibility within deadline**, or use `refresh=wait_for` when deterministic visibility of a test write is required.

### 22.2. End-to-End Pipeline Test

```text
Given:
  MongoDB product V7, search projection V7

When:
  Source commits V8 + outbox event
  Worker consumes V8 and indexes
  Search query polls by ID/tenant/version

Then:
  Measure sourceCommit -> indexAck
  Measure indexAck -> searchVisible
  Measure sourceCommit -> searchVisible
  If worker crashes, event recovers/retries
  Never report COMPLETED on source commit or index ACK alone
```

### 22.3. Out-of-Order Event Test

```text
Given:
  product V8 is indexed and visible
When:
  consumer receives V7 again
Then:
  Atomic version gate prevents V7 from overwriting V8
  Emit stale-event-skipped log/metric
  Query still returns version >= 8
```

If Java checks `sourceVersion` in memory and fires an unconditional index, running 2 concurrent workers exposes the race—proving why atomic server-side or per-key ordered guards are essential.

## 23. Hands-On Exercises

**Context:** A Java app uses MongoDB as Product source, Elasticsearch/OpenSearch as search read model, Redis for detail caching, Cassandra for event/read tables, and Neo4j for Product–Category relationships. Product `SKU-42` updates name, price, and status at peak traffic.

### Exercise A — Timeline Breakdown and Latency Classification

Given milestones:

```text
t0: source commit = 00:00.000
t1: worker receives event = 00:04.000
t2: index ACK = 00:04.200
t3: search sees V8 = 00:05.000
t4: UI cache expires = 00:12.000
```

Compute `pipeline lag`, `refresh lag`, `search-visible lag`, and `user-visible lag`. Select the right Search API SLO boundary and explain why shrinking `refresh_interval` does not fix the first 4 seconds.

### Exercise B — Refresh Settings Across Three Workloads

Propose settings/strategies for:

1. Continuous product search reads with a few hundred updates/minute.
2. Backfilling one million documents followed by an alias cutover.
3. Low-QPS "edit profile, must find immediately in search" screen.

Compare `refresh=false`, `wait_for`, `true`, scheduled intervals, and explicit refreshes. Analyze latency, throughput, resources, and when UX changes should avoid forcing refreshes.

### Exercise C — Java API Client

Implement a repository:

```text
indexProduct(document, refreshPolicy)
searchProducts(tenantId, query, limit)
getById(documentId)
waitUntilSearchSeesVersion(documentId, expectedVersion, deadline)
```

Requirements: deterministic IDs, `tenantId` keyword filter, explicit refresh policy, clear DTO/result types, bounded polling+backoff, and typed timeout errors. Never use `Thread.sleep(1000)` as a freshness check in integration tests.

### Exercise D — Divergent GET and SEARCH

Write V8 with `refresh=false`. Immediately call:

- `GET /index/_doc/id`.
- `POST /index/_search` by `sku`/`tenantId`.

Explain why GET can observe V8 before search does. Then test `refresh=wait_for` or an explicit test refresh to observe when search catches up. Never claim refresh equals fsync/durability.

### Exercise E — Stale Deletes and Security

A Product is removed from the catalog and read access is revoked in MongoDB. Search keeps returning the hit for a few seconds.

- Should users be allowed to open details via the stale hit?
- What checks must run against the source/policy?
- If DELETE V9 arrives before UPDATE V8, how do you stop resurrection?
- Design tombstones/`sourceVersion`/ledgers and cleanup retention.

### Exercise F — Measuring SLOs

Target illustrative SLO: "p99 source-to-search-visible under 10 seconds." Capture:

```text
sourceCommitAt
outboxPublishedAt
eventConsumedAt
indexAckAt
searchVisibleAt
sourceVersion
searchVersion
queueOldestEventAge
indexerRetryCount
refreshTime
searchQueryP95/P99
cacheAge
```

Build a dashboard separating pipeline lag from refresh lag, alerting on DLQ entries or mispointed aliases. Explain why 30 ms query latency does not imply 30 ms freshness.

### Exercise G — Bulk Ingestion and Alias Cutover

Design rebuilding `products-v2` while `products-v1` keeps serving queries. Cover backfill, per-item bulk error handling, catching up new events, refresh, sample/version validation, read-alias swap, and rollback. Distinguish **index finished loading**, **index is search-visible**, and **alias cut over**.

**Grading criteria:** answers must pinpoint the **source of truth**, separate **index ACK from search-visible**, explain refresh mechanics, measure per-layer latency, handle updates/deletes/ordering, and provide NRT tests free of fixed sleeps.

## 24. Misconceptions to Avoid

1. **"Index returned 200 so search sees it immediately."** False under `refresh=false`/NRT.
2. **"Waiting 1 second is always enough."** Refresh is not a hard SLA deadline.
3. **"GET by ID and SEARCH share identical semantics."** Real-time GET uses a different lookup path.
4. **"Refresh guarantees durability/fsync."** Refresh and durability address different goals.
5. **"`refresh=true` is free."** It costs CPU, I/O, segment churn, and search p99.
6. **"`wait_for` always forces an immediate refresh."** Normally waits for scheduled refresh, with listener-pressure caveats.
7. **"`wait_for` waits on the MongoDB event queue too."** It applies only after the write reaches the search store.
8. **"Shrinking `refresh_interval` clears pipeline backlog."** It cannot speed up unindexed queued events.
9. **"Once search-visible, browsers see it immediately."** Caches and CDNs can remain stale.
10. **"Search is the source of truth for price/stock."** Transactional validation must hit an authoritative store.
11. **"Same document ID stops V7 from overwriting V8."** Requires proper ordering/version gates.
12. **"Reading version then writing unconditionally is CAS."** Races remain between read and write.
13. **"An earlier delete event always beats a late update."** Requires tombstone/version policies.
14. **"Bulk HTTP 200 means every item succeeded."** Inspect per-item errors.
15. **"PIT makes unrefreshed events visible."** PIT stabilizes pagination over already-visible documents.
16. **"Refreshing an index fixes a mispointed alias."** Always verify target indexes.
17. **"A query with `LIMIT 20` cannot be expensive."** Indexes, mappings, shards, and traversals still incur cost.
18. **"Fast search query latency equals good freshness."** Query speed and projection age are unrelated metrics.
19. **"An unbounded polling loop is a fine way to wait on indexing."** Risks load spikes and retry storms.
20. **"NRT is a fixed exact delay."** No global clock guarantees a uniform lag bound.
21. **"If the user can't find a product, re-write it to the source."** It may simply be projection lag.
22. **"Search visibility is distributed ACID."** No shared transaction spans heterogeneous stores.

## 25. Production Readiness Checklist for NRT Search

- [ ] Defined whether the search store is primary or projection; named authoritative sources for price/stock/auth.
- [ ] Pinpointed source commit, event publish, index ACK, and search-visible milestones.
- [ ] Separated ingestion lag, refresh lag, and cache lag in metrics and logs.
- [ ] API never treats write success as search-visible when using `refresh=false`.
- [ ] Team understands real-time GET vs. `_search` and measures visibility with the right API.
- [ ] `refresh_interval` chosen from throughput/freshness SLOs and benchmarks.
- [ ] `refresh=wait_for` restricted to narrow flows with deadlines and disabled-refresh safeguards.
- [ ] Avoided habitual `refresh=true` on bulk writes.
- [ ] Never confused refresh with flush, translog, replication, snapshots, or backups.
- [ ] Bulk indexer inspects **every item response**, enforces classified retries, and uses a DLQ.
- [ ] Document IDs are deterministic per tenant/entity; retries never create duplicates.
- [ ] Events include source versions/operation IDs; out-of-order overwrites blocked atomically or by strict per-key order.
- [ ] Deletes/tombstones retain state long enough to prevent old-event resurrection.
- [ ] Read/write aliases, concrete indexes, routing, and mappings are strictly managed.
- [ ] Tenant filters, authorization, and field projections verified; stale search never exposes revoked data.
- [ ] UI provides read-your-writes flows or displays indexing-pending indicators.
- [ ] Search queries and polling cap size, concurrency, deadlines, and backoff.
- [ ] NRT tests never rely on `Thread.sleep(1000)` as an oracle.
- [ ] Integration tests cover insert/update/delete, `refresh=false/true/wait_for`, GET/search, partial bulk, and wrong aliases.
- [ ] Fault tests cover event backlogs, lost ACKs, duplicate/out-of-order events, and failovers in allowed environments.
- [ ] Monitor p95/p99 `source-to-search-visible`, not query latency alone.
- [ ] Index rebuilds, completeness checks, alias cutovers, source backups, and reconciliation are planned.
- [ ] All Java client/engine parameters verified against pinned dependency and cluster versions.
- [ ] Stale-search runbook inspects IDs, aliases, versions, and event queues instead of blind refreshes/restarts.

**Completion criterion:** Whenever a user reports "I just saved, yet search still shows old data," you must be able to identify **(1)** which write committed at the source of truth, **(2)** whether the event reached the indexer and earned an ACK from the search engine, **(3)** whether refresh exposed the new version to properly scoped search queries, **(4)** how aliases, filters, caches, or event ordering could skew results, and **(5)** what freshness SLO Java guarantees and proves through tests and telemetry. Mastering these boundaries is foundational to using **near-real-time** search stores safely in a Java NoSQL platform.
