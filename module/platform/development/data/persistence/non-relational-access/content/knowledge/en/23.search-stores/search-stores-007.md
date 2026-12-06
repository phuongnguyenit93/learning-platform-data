# Paginating Large Result Sets and Keeping a Stable Read Context Within Store Capabilities

## 1. Problem: A Search Query Is Not Just Page One

A Java application serving product search, operational logs, or document discovery typically encounters two distinct cases:

- A user enters keywords, views the first 20–50 results, filters, and clicks through a few pages.
- A backend job needs to read **hundreds of thousands or millions** of results to build reports, reconcile data, reindex, or batch-process.

If both use "skip N results then return M results," page 20,000 becomes prohibitively expensive. Furthermore, if documents are inserted, deleted, or updated between requests, the exact same document can appear **twice** or vanish across pages.

For example, a query sorted by descending timestamp:

```text
T0: Page 1, size=3
    [A(10:00), B(09:59), C(09:58)]

T1: Insert X(10:01) at the top of the list

T2: Page 2, from=3, size=3
    [C(09:58), D(09:57), E(09:56)]

C appears on both page 1 and page 2.
```

Conversely, deleting or updating a document shifts rankings so an unread result gets **skipped**. Neither increasing `size` nor lengthening read timeouts solves these issues.

The lesson **"Paginating Large Result Sets and Keeping a Stable Read Context Within Store Capabilities"** belongs to the **Search Stores** chapter of module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. This module covers Java access to NoSQL document, key–value, wide-column, and graph stores—MongoDB, Redis, Cassandra, Neo4j—alongside indexing, consistency, transactions, scaling, and failures. Search stores like Elasticsearch or OpenSearch act as **search/read models** whose pagination mechanics differ from transactional databases.

After this lesson, you will be able to:

1. Distinguish **offset pagination**, **keyset/cursor pagination**, **`search_after`**, **scroll**, and **point in time (PIT)**.
2. Explain why **sorting with a unique tie-breaker** is crucial.
3. Design `search_after` with PIT for deep pagination returning stable results within the captured index view.
4. Determine when to use scroll/batch exports and understand the cluster cost of holding search contexts.
5. Implement Java adapters, next-page tokens, authorization verification, and TTL/cancel/cleanup controls.
6. Compare what Elasticsearch, OpenSearch, Solr, and other NoSQL stores **actually guarantee**.
7. Test concurrent inserts/deletes/updates, refreshes, PIT expiration, shard failures, partial results, and read backpressure.

## 2. Define "Stable Pagination" Before Picking an API

"Pagination must be stable" can refer to several distinct requirements:

| Goal | Meaning | Example |
|---|---|---|
| **Deterministic ordering** | For an unchanged dataset, each doc occupies a fixed slot | Sort `createdAt DESC, id ASC` |
| **No duplicates/omissions across pages** | A traversal never repeats or drops items due to paging | Exporting all events |
| **Consistent index context** | Pages observe the same visible index state at one instant | Search index PIT |
| **Read-your-writes** | User immediately sees the edit they just saved | Right after profile update |
| **Transactional source snapshot** | Data reflects a consistent state of the **source of truth** | Order reconciliation |
| **Current permissions** | Never return docs whose access was revoked | Multi-tenant/PII search |
| **Resumable after failure** | Job resumes from checkpoint without duplicating side effects | Multi-hour reindexing |

Never equate:

> "PIT lets pages read the same **search index** state"

with:

> "The application has a transactional snapshot spanning MongoDB, Redis, Cassandra, Neo4j, and the search index."

PIT **is not** a cross-store transaction. Because search stores usually sync asynchronously via CDC/outbox/events, a PIT can capture a consistent view of an **already lagging projection**.

### 2.1. A Stable Result Set Differs from Always-Fresh Results

When opening a snapshot at T0, a document updated at T1 will not show its new version in subsequent pages. That is **expected snapshot behavior**, not a bug.

Conversely, if the UI demands "always latest results," holding an old snapshot indefinitely is wrong; reset the cursor when users change filters or hit refresh.

### 2.2. Define a Contract per Endpoint

Example API contract:

```text
GET /search/products?q=keyboard&size=25
  -> favors near-latest data for a new search

GET /search/products?cursor=...
  -> resumes with identical query, sort, tenant, and PIT
  -> does not mix in writes arriving after PIT creation

POST /exports/products
  -> dedicated job with checkpoints and reconciliation
  -> does not hold one PIT open all day
```

Contracts must declare cursor expiration, maximum page size, how to restart upon snapshot expiry, and the exact consistency guarantee offered.

## 3. Map of Pagination Strategies

| Mechanism | Strengths | Limitations | Best Suited For |
|---|---|---|---|
| `from + size` / offset | Easy to implement; random jump to early pages | Deep pages cost heap/CPU; shifts when index mutates | First few UI pages |
| `search_after` | Keyset-style; avoids skipping all prior hits | Must keep query/sort and sort values; no snapshot alone | "Load more", long feeds |
| **PIT + `search_after`** | Shared search index view across pages | Consumes resources, has TTL, sequential cursors only | Deep UI or scans needing stability |
| **Scroll** | Holds search context to stream batches | Pins resources; unsuited to interactive UI; complex lifecycle/IDs | Legacy batch/reindex jobs |
| **Solr `cursorMark`** | Stateless cursor from sort values; zero server cursor state | Does not freeze snapshot against concurrent updates | Solr exports sorted with `uniqueKey` |
| Source DB snapshot + keyset | Meets source transactional guarantees | Depends on engine isolation and retention | Authoritative reconciliation |

For modern Elasticsearch and OpenSearch, typical choices are:

- **Shallow UI:** strictly capped `from/size`.
- **Deep UI needing a consistent result set:** `search_after` + PIT.
- **High-volume processing:** PIT + `search_after` in bounded batches with backpressure, or purpose-built scroll/bulk/reindex tooling with checkpoints.
- **Stable order only, tolerating live shifts:** `search_after` + unique sort key, clearly noting no snapshot guarantee.

## 4. `from/size`: Easy to Use, Cost Grows with Depth

Elasticsearch/OpenSearch support:

```http
GET /products/_search
{
  "from": 0,
  "size": 25,
  "query": {
    "match": { "name": "keyboard" }
  },
  "sort": [
    { "createdAt": "desc" },
    { "sku.keyword": "asc" }
  ]
}
```

For page 400 with `size=25`:

```text
from = (400 - 1) × 25 = 9975
size = 25
```

To return 25 hits, the engine must sort and merge enough top hits across shards up to `from + size`. Larger `from` forces every shard to collect and sort increasingly deep priority queues.

In Elasticsearch, `index.max_result_window` commonly defaults to **10,000** hits for `from + size`. That is a **protective guardrail**, not a limit to casually crank into the millions.

### 4.1. Do Not Raise `max_result_window` as Your Main Solution

Raising the window to serve page 200,000 triggers:

- Spiking heap, CPU, and garbage collection.
- Huge top-hit queues collected on every shard.
- High tail latency when users page deeply.
- Contention starving concurrent indexing and searches.
- Higher infrastructure costs without even solving duplicates/skips on refresh.

**Changing the pagination strategy** is usually right instead of raising window limits.

### 4.2. Offset Does Not Freeze a Result Set

Even with a unique tie-breaker, `from=50` at T1 can point to a different document than `from=50` at T0 if items were inserted or deleted earlier in the sort order.

Unique sorting guarantees **deterministic ordering among present documents**; PIT/snapshots freeze **membership across requests**.

### 4.3. When Is Offset Still Appropriate?

A UI covering 3–5 pages of 20–50 items with selective filters, where minor shifts upon stepping back are acceptable, can use offset for simplicity. Avoid adding PIT overhead just for two trivial catalog pages.

## 5. Sorting Must Be Deterministic: Establishing a Total Order

Suppose logs are sorted by `createdAt DESC`:

```text
L1 createdAt=10:00:00.000
L2 createdAt=10:00:00.000
L3 createdAt=10:00:00.000
L4 createdAt=09:59:59.999
```

Sorting solely on `createdAt` leaves the first three tied; their order depends on internal Lucene doc IDs across replicas and can flip across requests.

Without PIT, append a **unique, sortable tie-breaker**:

```json
{
  "sort": [
    { "createdAt": "desc" },
    { "tie_breaker_id": "asc" }
  ]
}
```

In Elasticsearch, `tie_breaker_id` is typically a `keyword` field holding a copy of the business ID/`_id` indexed with **`doc_values`**, rather than sorting directly on `_id` by default.

### 5.1. Why `_id` Is Not the Default Sort Field

`_id` is a metadata identifier rather than a standard `doc_values`-backed sort field. Map a `keyword` field like `tie_breaker_id` populated consistently at ingest time when sorting is needed, rather than assuming `sort: [{"_id":"asc"}]` is always permitted and cheap.

```json
{
  "mappings": {
    "properties": {
      "createdAt": {
        "type": "date"
      },
      "tie_breaker_id": {
        "type": "keyword"
      }
    }
  }
}
```

Every document must hold a non-null, unique `tie_breaker_id`; missing or duplicate values break total ordering.

### 5.2. Unique Sort Keys Must Stay Immutable During Traversal

If `tie_breaker_id` changes during non-PIT pagination, the document moves and can duplicate or skip. Use an immutable business ID—never mutable nicknames, stock counts, or fluctuating popularity scores.

### 5.3. Sort Fields Must Match Types and Mappings

Common pitfalls:

- Sorting on analyzed `text` instead of `keyword` or a sortable type.
- Mixing `date` and `date_nanos` across indexes without normalizing sort output format.
- Omitting consistent `missing` placement rules.
- Mixing numeric and string mappings for the same sort field across indexes.
- Expensive or non-deterministic script sorts.
- Sorting by `now()` or random scores that change between pages.

When querying an alias spanning multiple indexes, verify field types and date resolutions match across engine versions so every page interprets sort values identically.

## 6. `search_after`: Continuing from the Last Hit's Sort Values

With `search_after`, instead of "skip 10,000 hits," you ask for "hits **after** this tuple of sort values."

First page:

```http
GET /products/_search
{
  "size": 3,
  "query": {
    "term": { "tenantId": "tenant-A" }
  },
  "sort": [
    { "createdAt": "desc" },
    { "tie_breaker_id": "asc" }
  ]
}
```

Illustrative result:

```json
{
  "hits": {
    "hits": [
      {
        "_id": "P-101",
        "sort": [1795953600000, "P-101"]
      },
      {
        "_id": "P-102",
        "sort": [1795953540000, "P-102"]
      },
      {
        "_id": "P-103",
        "sort": [1795953480000, "P-103"]
      }
    ]
  }
}
```

Next page takes the **exact sort tuple of the last hit**:

```http
GET /products/_search
{
  "size": 3,
  "query": {
    "term": { "tenantId": "tenant-A" }
  },
  "sort": [
    { "createdAt": "desc" },
    { "tie_breaker_id": "asc" }
  ],
  "search_after": [1795953480000, "P-103"]
}
```

### 6.1. Mandatory Rules

1. Keep the **exact same query/filters** across pages.
2. Keep the **exact same sort** field order and ASC/DESC directions.
3. Preserve identical date, numeric, `missing`, and nested sort interpretations.
4. Pass **all sort values** returned on the last hit in `search_after`—never compute them manually.
5. Never combine deep `from` offsets with `search_after`.
6. Enforce current permission/tenant filters; cursors never grant access.
7. Without PIT, accept that live updates and scores can shift between requests.

### 6.2. Sort Values Are Typed

```json
"sort": [1795953480000, "P-103"]
```

The first value may be a Number, formatted date String, or engine-specific representation depending on query/mapping; the second may be a String. **Never stringify all values indiscriminately** when passing them back, or mismatched types break pagination.

### 6.3. Never Substitute `_source.createdAt` for `hit.sort`

The engine may normalize dates, missing sentinels, nested scores, script scores, or hidden tie-breakers. `_source` is the payload, whereas `hit.sort[]` is the **actual evaluated sort key**. Cursor tokens should serialize `hit.sort[]` faithfully with exact JSON types.

## 7. `search_after` Alone Does Not Freeze Data

Suppose after page 1, an older document's `createdAt` updates so it jumps from the tail to the top, or a new document inserts near the cursor boundary.

Even with `search_after`:

- New documents inserted **ahead of** the cursor are never seen in this traversal.
- Previously read documents edited to sort **past** the cursor reappear.
- Unread documents edited to sort **ahead of** the cursor get skipped.
- Deletions shift remaining results past the cursor.
- Relevance score updates or segment refreshes reorder hits.

`search_after` eliminates **deep offset cost**, yet **never guarantees a frozen snapshot**.

That is why Elasticsearch and OpenSearch provide **Point in Time (PIT)** to read one pinned search-index state across multiple pages.

### 7.1. When Is `search_after` Without PIT Still Fine?

- Live UI feeds where dynamic updates are acceptable.
- Mostly immutable datasets with stable sort keys not requiring strict exactly-once traversal.
- Short-lived cursors where snapshot overhead is unjustified.
- Stores or versions lacking PIT, paired with compensating handling and explicit limitations.

Never promise "guaranteed zero duplicates or skips" using `search_after` alone on a continuously written index.

## 8. PIT: Pinning an Index Read Context Across Multiple Requests

A **Point in Time** pins a lightweight view of the search index state at a specific moment. Subsequent searches reference the PIT ID so they read that captured view rather than newer post-refresh states.

```mermaid
sequenceDiagram
    participant App as Java API
    participant ES as Elasticsearch/OpenSearch
    participant Ix as Search index
    App->>ES: Open PIT for products at T0
    ES-->>App: pitId=A
    App->>ES: Search PIT A, sort, size=25
    ES-->>App: page1 + sortLast + pitId=B
    Ix->>Ix: Index refresh at T1 (new/update/delete)
    App->>ES: Search PIT B, search_after sortLast
    ES-->>App: page2 from T0 view
    App->>ES: Close PIT
```

**In Elasticsearch**, a search response may return an **updated PIT ID** different from the one sent. Clients must adopt the **latest PIT ID** for subsequent searches and cleanup.

### 8.1. PIT Pins Segment References, Not Backups

PIT retains references to older segments needed by the search context. It is not:

- A cluster snapshot repository capable of disaster recovery.
- A transactional snapshot of the primary database.
- Proof that MongoDB/Cassandra replicated cleanly.
- A lock stopping writers from updating or deleting documents.
- Long-term storage outliving the job.

While a PIT stays active, old segments cannot be reclaimed, consuming disk, file handles, and node resources. Unclosed PITs during heavy write traffic inflate cluster overhead.

### 8.2. How Does PIT Stabilize Ordering?

In Elasticsearch, searching with a PIT adds an implicit **`_shard_doc` tie-breaker** to every hit. It is unique and immutable within that PIT, serving as the final element of `search_after`.

When business ordering like `createdAt DESC` is needed, keep that sort; `_shard_doc` breaks ties among identical `createdAt` values inside the PIT.

When business ordering is unnecessary, sorting solely by `_shard_doc` with `track_total_hits=false` is optimized for full-set scanning.

### 8.3. PIT Does Not Bypass Query Authorization

A PIT opens over an index, alias, or data stream; it **does not embed** tenant/role filters automatically if a caller submits a different query. Every paginated search must enforce current permissions and prevent cursors from altering queries or filters.

### 8.4. PIT Is an Index View, Not a Frozen Document History

Documents indexed after T0 generally do not appear in PIT T0; documents present at T0 and deleted at T1 remain visible in the old PIT. Therefore **never serve documents whose access was revoked simply because an old PIT still sees them**: enforce application authorization checks independently.

## 9. Elasticsearch REST: Opening a PIT

In Elasticsearch:

```http
POST /products/_pit?keep_alive=1m
```

Illustrative response:

```json
{
  "id": "BASE64_PIT_ID_FROM_SERVER",
  "_shards": {
    "total": 3,
    "successful": 3,
    "failed": 0
  }
}
```

Requirements:

- Target index/alias `products` must exist (or handle missing cleanly).
- Credentials need appropriate read privileges.
- Decide whether partial shards on open **fail closed or proceed** per API/config.
- `keep_alive` only needs to span gaps between requests; each search extends the TTL per engine rules.
- Choose a short, practical TTL rather than holding contexts for hours when UI tabs close unpredictably.

### 9.1. Do Not Confuse OpenSearch and Elasticsearch Endpoints

In OpenSearch versions supporting PIT (e.g., 2.4+), the open endpoint differs from Elasticsearch:

```http
POST /products/_search/point_in_time?keep_alive=1m
```

The response may return `pit_id` instead of `id`. **Never blindly send Elasticsearch's `POST /products/_pit` to OpenSearch**; verify product and version endpoints.

### 9.2. Opening a PIT on an Alias That Later Swaps

Suppose `products-read` points to `v7` when the PIT opens. When reindex cutover flips the alias to `v8`, the open PIT continues referencing the `v7` segments/view pinned at T0.

This keeps that traversal consistent, though old `v7` indexes/segments remain pinned until the PIT closes or expires, delaying cleanup.

Users wanting to search the new index must start a **new search session** and open a fresh PIT.

## 10. Elasticsearch REST: Searching with PIT and `search_after`

First page:

```http
POST /_search
{
  "size": 25,
  "pit": {
    "id": "BASE64_PIT_ID_FROM_SERVER",
    "keep_alive": "1m"
  },
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "tenant-A" } }
      ],
      "must": [
        { "match": { "name": "keyboard" } }
      ]
    }
  },
  "sort": [
    {
      "createdAt": {
        "order": "desc",
        "format": "strict_date_optional_time"
      }
    }
  ],
  "track_total_hits": false
}
```

When using PIT, **omit** the index name from the search path (use `POST /_search`, not `POST /products/_search`), because target indexes are already bound to the PIT.

Response:

```json
{
  "pit_id": "LATEST_PIT_ID",
  "hits": {
    "hits": [
      {
        "_id": "P-101",
        "_source": {
          "sku": "P-101",
          "name": "Keyboard"
        },
        "sort": [
          "2026-11-29T08:00:00.000Z",
          4294967300
        ]
      }
    ]
  }
}
```

The trailing value `4294967300` illustrates the implicit `_shard_doc` tie-breaker. **Never compute this value manually in Java.**

Next page:

```http
POST /_search
{
  "size": 25,
  "pit": {
    "id": "LATEST_PIT_ID",
    "keep_alive": "1m"
  },
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "tenant-A" } }
      ],
      "must": [
        { "match": { "name": "keyboard" } }
      ]
    }
  },
  "sort": [
    {
      "createdAt": {
        "order": "desc",
        "format": "strict_date_optional_time"
      }
    }
  ],
  "search_after": [
    "2026-11-29T08:00:00.000Z",
    4294967300
  ],
  "track_total_hits": false
}
```

### 10.1. Golden Rules

- Always adopt the **latest PIT ID** returned by each response.
- Reuse the **exact `sort` array** from the last hit (including `_shard_doc`).
- Keep query, filters, sort, and mapping semantics unchanged.
- Never pass `index` in the URL/body of a PIT search.
- Isolate cursors per traversal; never share across tabs or tenants.
- If a response reports shard failures or partial timeouts, never treat it as a complete page or advance the cursor silently.

### 10.2. `keep_alive` Is Not Total Job Duration

If each page takes a few seconds, `keep_alive=1m` suffices because each search extends the TTL per engine semantics. A 30-minute export does not need a 30-minute initial `keep_alive`.

If an application pauses between pages longer than the TTL, the PIT expires and **the prior context cannot be resumed cleanly**.

### 10.3. Is `track_total_hits=false` Always Right?

No. If the UI must show "Found exactly 27,341 results," enable exact tracking matching accuracy and cost needs. If only "Load more" or an uncounted export is needed, disabling total-hit tracking saves work.

Never read `hits.total.value` as an exact count when tracking is disabled or when `relation` is `gte`/estimated.

## 11. Sort Keys and PIT Must Be Used Consistently

A UI sort spec:

```json
[
  { "_score": "desc" },
  { "publishedAt": "desc" }
]
```

If documents tie on both `_score` and `publishedAt`, PIT supplies `_shard_doc` automatically in Elasticsearch. Without PIT, add an explicit unique tie-breaker (like `tie_breaker_id`) and accept live index shifts across pages.

### 11.1. Relevance Scores Can Shift

Search scores depend on analyzers, term statistics, query expansion, vector search, and re-ranking. Re-running a query against a refreshed index changes scores and reorders hits.

PIT pins an index context to stabilize scores during that traversal. Never reuse the same cursor for a **different query** or ranking model—start a new search.

### 11.2. Geo-Distance Sorting Has Special Requirements

Sorting nearby stores by distance from GPS coordinates breaks if the center coordinates drift between page loads.

Bind the cursor to the **exact center, radius, and filters** of that search. For privacy, never embed raw user coordinates inside unprotected cursors or public logs.

### 11.3. Sorting Nested Fields and Missing Values

When sorting on nested prices, arrays, or optional fields, keep nested filters, sort modes (`min`/`max`), `missing` policies, and mappings fixed. Never synthesize sort keys from `_source` when the server already computes exact values in `hit.sort`.

## 12. Why PIT Is Not Free

Holding a PIT keeps older segments alive despite ongoing merges, updates, and deletes. Costs show up as:

- Increased disk usage and open file handles.
- Exhausting open search context limits.
- Heap/metadata overhead tracking deleted documents.
- Elevated search load when every user holds a dedicated PIT.
- Delayed reclamation of old indexes after rollover/reindexing.
- Higher risk of node/shard loss mid-traversal.

### 12.1. Lifecycle Management

A clean lifecycle:

```mermaid
flowchart TD
    A["First page: validate auth/query"] --> B["Open PIT"]
    B --> C["Search page with PIT + sort"]
    C --> D{"Has more + within deadline?"}
    D -->|Yes| E["Issue signed cursor with latest PIT ID"]
    E --> C
    D -->|No| F["Close PIT"]
    C -->|Error/cancel| G["Try close PIT and record outcome"]
    G --> H["Return error / resume policy"]
```

Explicitly close the PIT via API when done; TTL is a **last-resort leak safeguard**, not an excuse to skip cleanup.

### 12.2. Never Open Multi-Hour PITs for Every UI Request

10,000 users each holding a 1-hour PIT retain massive search context overhead, especially if tabs close silently. Use the shortest practical TTL, enforce per-user quotas, run cleanup/reapers, and monitor open context metrics.

### 12.3. Never Ignore Shard Failures

A PIT opened across partial shards yields an **incomplete snapshot**. Exports and reconciliations needing full completeness must **fail closed** rather than emitting partial results as successful.

If a shard fails after opening a PIT, the context may become unusable. Opening a new PIT starts a **fresh read**, requiring job restart/deduplication—never splice old `search_after` values onto a new PIT pretending it continues the same snapshot.

## 13. Java Elasticsearch Client: Defining a Clear Port Contract

The modern Elasticsearch Java API Client lives in `co.elastic.clients.elasticsearch`. Match client versions strictly to your deployed server; never blindly copy Java 8.x Elastic code to OpenSearch or incompatible server lines.

Clean adapter boundary:

```java
public record SearchItem(
    String id,
    String title,
    java.time.Instant createdAt
) {}

public record SearchPage(
    java.util.List<SearchItem> items,
    String nextCursor,
    boolean hasMore
) {}

public interface ProductSearchPort {
    SearchPage search(
        String tenantId,
        String keywords,
        int size,
        String cursor
    );
}
```

This contract exposes an **opaque `nextCursor`**, avoiding arbitrary `pageNumber` jumps for deep pagination. REST endpoints can route shallow page numbers via a separate bounded path.

### 13.1. Index Entities Differ from Source Entities

Primary records in MongoDB/Cassandra sync into search projections:

```text
MongoDB order / Cassandra event / Neo4j graph
      |
  outbox / CDC / event processor
      v
Elasticsearch / OpenSearch projection
      |
Java ProductSearchPort
```

A `SearchItem` may omit primary fields and invariants. Never feed search projection results straight into source-of-truth mutations without version checks.

### 13.2. Queries Must Bind Tenant Scope

```json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "tenant-A" } }
      ],
      "must": [
        { "match": { "title": "keyboard" } }
      ]
    }
  }
}
```

`tenantId` must originate from an **authenticated server principal**, never trusting client-supplied parameters or unverified cursor claims. Re-apply tenant filters on every page, even with an existing PIT, and block cursors from changing indexes or query shapes.

## 14. Java: Opening, Reading, and Closing a PIT

This uses **Elasticsearch Java API Client 8.x** APIs (not OpenSearch Java Client); verify exact dependencies and overloads for your client version.

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch._types.SortOrder;

import java.io.IOException;
import java.util.List;

public final class PitProductScanner {
    private final ElasticsearchClient client;

    public PitProductScanner(ElasticsearchClient client) {
        this.client = client;
    }

    public void scanAll(String tenantId) throws IOException {
        String pitId = client.openPointInTime(o -> o
            .index("products-read")
            .keepAlive(k -> k.time("1m"))
        ).id();

        List<FieldValue> lastSort = null;
        try {
            while (true) {
                final String requestPitId = pitId;
                final List<FieldValue> requestSort = lastSort;

                SearchResponse<ProductDocument> response =
                    client.search(s -> {
                        s.pit(p -> p
                            .id(requestPitId)
                            .keepAlive(k -> k.time("1m"))
                        );
                        s.size(500);
                        s.query(q -> q.bool(b -> b
                            .filter(f -> f.term(t -> t
                                .field("tenantId")
                                .value(tenantId)
                            ))
                        ));
                        s.sort(so -> so.field(f -> f
                            .field("createdAt")
                            .order(SortOrder.Asc)
                        ));
                        s.trackTotalHits(t -> t.enabled(false));
                        if (requestSort != null) {
                            s.searchAfter(requestSort);
                        }
                        return s;
                    }, ProductDocument.class);

                // Production: before processing hits, inspect
                // timed_out, failed shards, and partial results.
                if (response.pitId() != null) {
                    pitId = response.pitId();
                }

                List<Hit<ProductDocument>> hits =
                    response.hits().hits();

                if (hits.isEmpty()) {
                    break;
                }

                for (Hit<ProductDocument> hit : hits) {
                    process(hit.id(), hit.source());
                }

                lastSort = hits.get(hits.size() - 1).sort();

                if (hits.size() < 500) {
                    break;
                }
            }
        } finally {
            try {
                final String latestPitId = pitId;
                client.closePointInTime(c -> c.id(latestPitId));
            } catch (IOException cleanupError) {
                // Log safely; PIT TTL still expires as fallback.
                // Never swallow primary exceptions in production.
            }
        }
    }

    private void process(String id, ProductDocument doc) {
        // Write/forward to an idempotent consumer.
    }

    public static final class ProductDocument {
        public String tenantId;
        public String title;
        public java.time.Instant createdAt;
    }
}
```

**Scope note:** this Java skeleton focuses on the PIT lifecycle; production code must add exception/cleanup handling, date codecs, partial shard-failure checks, bounded memory, and durable checkpoints. Always adopt `response.pitId()` when updated by the server rather than clinging to the initial ID.

### 14.1. Why Omit `index("products-read")` in `SearchRequest`?

The target index/alias was bound when opening the PIT. PIT searches must pass only `pit.id` without specifying an index target; Elasticsearch rejects requests combining both.

### 14.2. Why Omit Explicit `_shard_doc` in the Java Example?

When searching with PIT in Elasticsearch, `_shard_doc` is appended implicitly. `hit.sort()` already returns the full sort tuple needed by `searchAfter(...)`. You may include it explicitly if your API/version requires custom placement.

### 14.3. Turning a Long Scan into Short-Lived Web Pages

`scanAll` loops in one thread. Web APIs should instead **fetch one page and return a cursor**, letting clients pull subsequent pages. Each HTTP request:

1. Validates auth, size, query, and cursor.
2. Opens a PIT if starting, or extracts the PIT ID from state.
3. Fetches one page.
4. Serializes final sort values + latest PIT ID into the cursor.
5. Closes the PIT when finished, cancelled, or expired.
6. Returns the JSON page.

Never hold live Java sessions or `ResultSet`s in controller heap between HTTP calls—pods can restart anytime; persist **opaque cursors + PIT references** instead.

## 15. Java Cursor Tokens: Never Expose Raw PIT IDs as the Entire Contract

A next-page token must capture the **query context**, not `last_sort` alone.

**Internal** structure before encryption/signing:

```json
{
  "v": 1,
  "engine": "elasticsearch",
  "pitId": "LATEST_PIT_ID",
  "queryFingerprint": "sha256-of-canonical-query",
  "tenantId": "tenant-A",
  "sortSpec": [
    ["createdAt", "asc"]
  ],
  "sortAfter": [
    "2026-11-29T08:00:00.000Z",
    4294967300
  ],
  "pageSize": 25,
  "expiresAtEpochSeconds": 1795953900
}
```

**Never send raw JSON like this as a trusted cursor.** Callers could alter `tenantId`, `pitId`, or `sortAfter`. Instead use:

- Encrypted and authenticated opaque tokens, or
- Server-side cursor state behind a random handle and ACLs, or
- Properly keyed **HMAC/AEAD** payloads with TTL and versioning.

Note that HMAC signing without encryption leaves the payload readable; PIT IDs and query filters can be sensitive. Use AEAD or server-side state when confidentiality matters.

### 15.1. Fields to Bind in the Token

| Field | Purpose |
|---|---|
| `version` | Safe cursor format upgrades |
| `pitId`/snapshot handle | Preserves search context |
| `lastSort` | Next starting position |
| `queryFingerprint` | Prevents reusing cursor on a different query/filter |
| `tenant/subject/role fingerprint` | Blocks transferring cursors across accounts |
| `sortSpec` | Fixes order and sort-value types |
| `pageSize` | Prevents arbitrary page-size tampering |
| `expiresAt` | Rejects stale cursors |
| `index/alias identity` | Prevents applying cursor to a mismatched dataset |

With PIT, the index is already encoded inside the PIT ID; binding alias/schema metadata still guards API context, auditing, and versioning.

### 15.2. Canonical Fingerprints Must Be Deterministic

Never hash a JSON object with arbitrary key ordering so identical queries look different. Canonicalize:

- Normalized query text and analyzer/version if applicable.
- Effective tenant/roles and filters.
- Sort fields, directions, `missing` rules, and nested settings.
- Time anchors such as `now`/as-of timestamps.
- Dataset/index alias and schema version.
- Page size if locked across pages.

Whenever the user changes price, category, GPS coordinates, or keywords, **start a new search** rather than mutating an existing token.

### 15.3. Trust Only Current Permission Policies

Issuing a cursor while a user had access to `tenant-A` does not grant access forever after revocation. Re-verify current session, identity, and tenant permissions on every subsequent page request.

If a pinned snapshot still contains a document whose access was revoked, block displaying it **at response time** or enforce short TTLs and source re-checks depending on sensitivity. PIT is not access control.

### 15.4. Cursors Do Not Support "Jump Straight to Page 5"

`search_after` advances **sequentially from a sort boundary**, not by page offset. If the UI needs a "Back" button, retain a **stack of prior page cursors** in the client or server session while the PIT stays alive.

Never guess page 5's `sortAfter` from page numbers alone without having read prior pages.

## 16. What to Do When a PIT Expires or Is Lost

Scenario:

```text
T0: API opens PIT and returns page-1 cursor
T1: User switches tabs and goes idle
T2: keep_alive expires
T3: User clicks Next with the stale PIT ID
```

The search engine errors because the PIT/search context is gone.

**Never** silently open a new PIT, attach the old `search_after`, and pretend traversal continued seamlessly. In a new PIT:

- Underlying data has mutated.
- `_shard_doc` from the old PIT is **meaningless** in the new PIT.
- Mappings or aliases may have shifted.
- Relevance scores and sort orders may have changed.

Return an explicit response such as:

```json
{
  "error": "SEARCH_CONTEXT_EXPIRED",
  "message": "Search context expired. Please start a new search.",
  "restartRequired": true
}
```

HTTP status can be `410 Gone` or another clear client contract. Always distinguish **expired cursor** from **end of results** or **invalid query**.

### 16.1. Next-Page Reads Can Fail When Shards Become Unavailable

PIT does not survive every node or shard failure. Handle missing-shard exceptions (`NoShardAvailableActionException`) and shard failure flags explicitly. Jobs needing complete datasets must stop and restart a clean snapshot/reconciliation run rather than skipping failed pages.

### 16.2. Never Mix a New PIT with an Old Cursor

Invariant:

```text
PIT_ID + QUERY + SORT + SEARCH_AFTER
form an indivisible context.
```

Losing the PIT loses the snapshot. Long-running exports needing resumability must track a **business checkpoint** on immutable keys/boundaries rather than mixing `_shard_doc` tokens across PITs.

### 16.3. Cursors Can Be Reused Concurrently

If two browser tabs or retries submit the same cursor, both calls return the same page. For interactive UIs, that is usually fine. For export jobs triggering downstream writes, enforce idempotency keyed by **`documentId + indexGeneration + jobId`** to prevent duplicate side effects.

Never treat a read cursor as an at-most-once queue message; it is purely a read position.

## 17. Closing PITs and Preventing Resource Leaks

Elasticsearch REST:

```http
DELETE /_pit
{
  "id": "LATEST_PIT_ID"
}
```

OpenSearch REST uses a different endpoint:

```http
DELETE /_search/point_in_time
{
  "pit_id": "LATEST_PIT_ID"
}
```

The OpenSearch snippet illustrates shape for supporting versions; confirm exact endpoints, JSON bodies, and permissions on your running version instead of defaulting to Elasticsearch paths.

### 17.1. Cleanup Beyond Single-Request `finally` Blocks

In stateless backends, page 1 and page 2 hit different pods, and users often close tabs without cancelling. Beyond single-call `try/finally`:

- Keep PIT TTLs relatively short.
- Expose a cancel-search endpoint where useful.
- Track ownership/expiry in a server-side cursor registry when needed.
- Monitor open context counts and trigger cleanup if quotas are approached.
- Never log raw PIT IDs into public logs or tracing labels.
- On cleanup failure, log cleanly and rely on TTL expiration rather than crashing an already completed request.

### 17.2. PIT IDs Can Rotate Across Pages

Update the cursor with the latest `pitId` on each response, and pass the **most recent ID** when closing. If parallel requests hit the same session, synchronize or scope PIT updates cleanly so clients do not receive stale IDs.

### 17.3. Preventing Leaks When Users Abandon Tabs

Enforce at most N open PITs per user, cap TTLs, reject new PITs above quota, and run async cleanup/reapers as needed. Never let a search endpoint open a new PIT on every page-1 reload without lifecycle controls.

## 18. `scroll`: When Does It Fit Batch Processing?

Scroll creates a search context bound to an initial query to stream consecutive batches. In Elasticsearch, scroll targets heavy batch extraction—not real-time interactive UIs.

Initialization:

```http
POST /products/_search?scroll=1m
{
  "size": 500,
  "sort": ["_doc"],
  "query": {
    "term": { "tenantId": "tenant-A" }
  }
}
```

The response returns `_scroll_id`, passed to fetch subsequent batches:

```http
POST /_search/scroll
{
  "scroll": "1m",
  "scroll_id": "LATEST_SCROLL_ID"
}
```

Loop until hits return empty, then delete the scroll context:

```http
DELETE /_search/scroll
{
  "scroll_id": ["LATEST_SCROLL_ID"]
}
```

### 18.1. Scroll vs. PIT + `search_after`

| Feature | Scroll | PIT + `search_after` |
|---|---|---|
| Read context | Search context bound to initial query | PIT decoupled from query; caller supplies matching query/sort |
| Next page | `scroll_id` | Last sort values + PIT ID |
| Typical use | Legacy batch exports, reindexing | Deep UI and cursor-based scans |
| Snapshot | Index view at scroll start per engine | Index view when PIT opened |
| Resources | Open scroll context | Open PIT context, pinned segments |
| Page retry | Scroll cursor state may advance on read | `search_after` can safely replay the same cursor (consumer dedups) |
| Termination | Clear scroll | Close PIT |

OpenSearch notes that scroll binds to a query and **advances state on each call**; if a page response drops on the wire, retrying may jump to the next page instead of replaying the lost one. Do not assume scroll supports arbitrary page replay.

### 18.2. When Is Scroll Unsuitable?

- Interactive "page 1/2/3" UIs with many users idling.
- Browser tabs resting 20 minutes before loading more.
- Flows changing queries or sorts between pages.
- Random access to page 999.
- Jobs needing durable checkpoints surviving cluster restarts/node loss.
- Whenever PIT + `search_after` fits better on modern engine versions.

### 18.3. `_doc` Is Internal Storage Order, Not Business Order

Scroll optimizes `_doc` scanning when order does not matter. `_doc` does not promise meaningful or stable ordering across snapshots—never expose it as a "newest" contract to users.

### 18.4. Never Hold Scroll Contexts Indefinitely

Scroll also pins segments, files, and memory. Always clear scrolls and cap TTLs, page counts, per-client contexts, and write load. Mid-batch errors do not justify keeping contexts open for hours.

## 19. Java Batch Exports: Backpressure and Idempotent Consumers

At 2 million hits and `size=500`:

\[
2{,}000{,}000 / 500 = 4{,}000\ \text{pages}
\]

This excludes retries, shard failures, or shifting counts if PIT is omitted.

Instead of:

```java
List<ProductDocument> everything = new ArrayList<>();
while (hasNextPage()) {
    everything.addAll(fetchPage());
}
sendEverythingToDownstream(everything);
```

use:

```java
for (;;) {
    Page<ProductDocument> page = fetchNextPage(cursor);

    for (ProductDocument doc : page.items()) {
        sink.writeIdempotent(jobId, doc.id(), doc);
    }

    sink.flushOrCheckpoint();
    cursor = page.nextCursor();

    if (cursor == null) {
        break;
    }
}
```

This is **Java pseudocode** (`Page` and `sink` are project-defined types). Process **bounded batches**, checkpoint only after durable downstream writes, and never materialize whole datasets on the JVM heap.

### 19.1. Checkpoints Must Reflect Durable Downstream Processing

Saving the cursor after fetching a page but before writing to the sink risks **losing** that page on crash.

Saving the cursor after durable sink writes means a crash right before checkpointing causes **replay** of that page. Therefore the sink must be idempotent—e.g., upserting by `documentId + indexGeneration + jobId` or transactional checkpointing.

### 19.2. Snapshots Do Not Guarantee Exactly-Once Downstream Side Effects

PIT guarantees a stable hit set for its lifetime, not that downstream receives each hit once across crashes. Business exactly-once requires sink deduplication and checkpointing.

### 19.3. Never Keep a PIT Alive All Day with Infinite Heartbeats

Multi-hour exports holding a PIT inflate disk/file-handle pressure and risk node failures. Prefer:

- Partitioning into time-bucketed batches with independent checkpoints.
- An authoritative source ingestion watermark.
- Rebuilding projections from event logs/CDC.
- Native reindex/transform APIs where appropriate.
- Source snapshot + post-watermark event replay.
- Full job restart or immutable-key scans if a PIT drops.

Match the recovery design to RPO/RTO and correctness requirements rather than assuming one long PIT survives every fault.

## 20. You Cannot "Jump Straight to Page 10,000" with `search_after`

Keyset pagination progresses sequentially:

```text
cursor0 -> page1 -> cursor1
cursor1 -> page2 -> cursor2
...
cursor9999 -> page10000
```

To jump straight to page 10,000, you must either:

- Pre-save checkpoints/cursors at intervals.
- Use shallow offsets if depth fits SLAs.
- Partition by domain ranges/buckets for direct access.
- Replace page numbers in the UI with **Next/Previous**, "Load more," or "Jump to date."

Never simulate page 10,000 via `page * size`—that reverts to offset pagination and forfeits `search_after` gains.

### 20.1. Previous-Page Navigation Needs State

Maintain a stack of page-start cursors in browser state or server session. Reverse paging is possible by inverting sort directions with boundary cursors, though it requires careful testing of inclusivity and ordering—never simply reverse `search_after` values without flipping sort clauses.

### 20.2. Knowing When to Stop Without Tracking Total Hits

With page size 25:

- 0 hits returned: reached the end.
- Fewer than 25 hits on a healthy complete response: normally reached the end.
- Exactly 25 hits: more may follow; requires another query unless using lookahead.
- `timed_out` or partial shards: never declare end of results.

Fetching `size + 1` establishes `hasMore` immediately in some flows, though with PIT + `search_after` be careful **to take the cursor boundary from the last returned item (`size - 1`)**, not the extra lookahead hit.

## 21. UI Policies for `total hits`

Search pages commonly display:

```text
About 10,000+ results
or
Found 12,351 results
```

In Elasticsearch, `hits.total` includes `relation: "eq"` or `"gte"` per tracking configuration. Under `track_total_hits=false`, exact totals are unavailable.

Never display "Exactly 10,000 results" when the engine only checked up to a 10,000 threshold (`relation: "gte"`).

### 21.1. Exact Counts Have a Cost

For interactive search, exact totals on expensive queries are rarely worth the overhead; approximate counts or "Load more" often suffice.

For reconciliation/auditing, exact counts may be mandatory—ensure **point-in-time counts** and **multi-page exports** run against the same snapshot/watermark for meaningful comparisons.

### 21.2. Facets/Aggregations Differ from Paged Hits

Pages displaying category/price facets typically aggregate across the entire matching query, not just the 25 hits on the page. PIT + `search_after` preserves index state across requests; decide whether to recompute facets on every page or cache/compute on page 1 only.

In Elasticsearch, `scroll` only evaluates aggregations on the initial request, not on subsequent scroll pages.

## 22. Silent Truncation: HTTP 200 Can Still Return Incomplete Pages

Search responses can contain:

- `timed_out=true`.
- `_shards.failed > 0`.
- `_shards.failures` detailing shard errors.
- Partial results enabled per request or cluster settings.
- Lost PIT shard context.
- Authorization filtering removing hits mid-traversal.

Checking only HTTP 200 before issuing the next cursor silently drops data in exports.

### 22.1. Outcome Classification

| Situation | Suggested Outcome | Action |
|---|---|---|
| Complete page | `PAGE_OK` | Return hits and cursor |
| Zero hits, complete response | `END_OF_RESULTS` | Close PIT |
| Missing/expired PIT | `CURSOR_EXPIRED` | Reset/restart; never reuse old cursor |
| Invalid cursor signature | `INVALID_CURSOR` | Reject without hitting search engine |
| Tenant/query fingerprint mismatch | `CURSOR_SCOPE_MISMATCH` | Reject; require new search |
| Shard failure / partial result | `INCOMPLETE_PAGE` | Safe retry or restart per policy |
| Search timeout | `RETRYABLE_OR_FAILED` | Bounded retry preserving cursor if valid |
| Cluster overload | `UNAVAILABLE` | Backoff/jitter, concurrency cap |
| Parse/mapping error | `SCHEMA_ERROR` | Never silently skip critical documents |
| Auth revoked | `FORBIDDEN` | Halt reading PIT immediately |

### 22.2. Never Advance Checkpoints Until the Page Is Safely Processed

If a page is partial, or a consumer crashes after writing 80 of 100 docs, committing the cursor for hit 100 loses 20 docs. Separate **read cursor position** from **durable processing checkpoint**.

### 22.3. Retrying the Same Request Can Return Duplicate Pages

With PIT + `search_after`, retrying an identical PIT, query, sort, and `lastSort` returns the same slice (while the context remains healthy). Allow safe idempotent request retries; downstream consumers deduplicate side effects.

## 23. OpenSearch: Shared Concepts, Distinct Endpoints and Versions

OpenSearch offers equivalent pagination tools:

- `from/size` for shallow pages.
- `search_after` for deep paging without snapshots.
- Scroll search for batch context scanning.
- **PIT + `search_after`** for stable snapshot paging.

PIT arrived in OpenSearch 2.4; verify exact APIs and quotas on your cluster or managed service release.

### 23.1. Endpoint Differences

| Action | Elasticsearch | OpenSearch |
|---|---|---|
| Open PIT | `POST /products/_pit?keep_alive=1m` | `POST /products/_search/point_in_time?keep_alive=1m` |
| Search with PIT | `POST /_search` with `pit` body | `GET/POST /_search` with `pit` body per API |
| Receive PIT ID | `id` on open, `pit_id` on search | `pit_id` per API response |
| Delete PIT | `DELETE /_pit` | `DELETE /_search/point_in_time` |

Elasticsearch Java API Client (`co.elastic.clients.elasticsearch`) and OpenSearch Java Client **cannot be interchanged by swapping imports**. Serialization, models, and version compatibility differ. Isolate each behind engine-specific adapters or contract-tested REST clients rather than lumping them under "Elastic."

### 23.2. OpenSearch PIT Contexts Can Drop on Cluster/Node Failure

OpenSearch documentation notes that PITs bind to cluster segments/contexts; node or cluster failures can drop active PITs. Never treat a PIT as durable like an event log or backup.

Jobs losing a PIT must **restart** and deduplicate; old `search_after` values do not align cleanly with a fresh snapshot.

### 23.3. OpenSearch Scroll Risks Page Loss on Errors

Because scroll binds to a query and advances cursor state on read, if a page response drops on the network, retrying may advance to the subsequent page rather than replaying the lost one. This makes PIT + `search_after` preferable for interactive deep paging and retryable cursor jobs.

### 23.4. PIT Limits Are Operational Quotas

OpenSearch exposes settings such as node-level `search.max_open_pit_context` and cluster-level `point_in_time.max_keep_alive`; defaults and exact names vary by version. Never hardcode quotas from newer docs onto older clusters.

Monitor open contexts, pinned segments, and quota rejections, and enforce per-tenant rate limits/quotas.

## 24. Apache Solr: `cursorMark` Is a Logical Cursor, Not a Snapshot

Apache Solr offers basic `start/rows` analogous to `from/size`. For deep pagination, Solr provides `cursorMark`:

First page:

```http
GET /solr/products/select?q=keyboard&rows=100&sort=createdAt%20asc,id%20asc&cursorMark=*
```

The response returns `nextCursorMark`, passed as `cursorMark` on the next call. Traversal normally finishes when `cursorMark` **equals** `nextCursorMark`, assuming no partial results and stable sorting.

### 24.1. Requires `uniqueKey` in the Sort

Solr requires `cursorMark` sorts to include the schema's **`uniqueKey` field** (such as `id`):

```text
sort=createdAt asc,id asc
```

Without a unique key, tied `createdAt` values leave Solr unable to determine where to resume.

### 24.2. Solr `cursorMark` Holds No Server-Side Snapshot

`cursorMark` is a **stateless logical bookmark derived from sort values**, not a server-pinned snapshot context. Concurrent index mutations shift results—a crucial difference from PIT.

If a job demands an immutable snapshot, use replica/searcher isolation or source-backed checkpoints compatible with your Solr setup; never call `cursorMark` "Solr's PIT."

### 24.3. Beware `NOW` and `score`

Solr recommends fixing relative `NOW` date math across pages so sort keys stay consistent. Sorting by `score` across replicas can also vary due to per-replica term stats, causing duplicates or skips; configure routing/preference per Solr guidance.

### 24.4. Partial Results Invalidate Termination Checks

If a Solr response flags `partialResults=true` due to `timeAllowed`, seeing `nextCursorMark == cursorMark` does not prove completion. Retry or fail cleanly rather than marking exports complete.

## 25. MongoDB: `skip/limit` vs. Keyset and Snapshot Reads

MongoDB `find` supports `skip/limit`:

```javascript
db.products.find({ tenantId: "tenant-A" })
  .sort({ createdAt: -1, _id: 1 })
  .skip(100000)
  .limit(100)
```

Deep `skip` scans and discards skipped entries even with indexes, and concurrent writes shift pages. Prefer keyset conditions on **sort keys**:

```javascript
db.products.find({
  tenantId: "tenant-A",
  $or: [
    { createdAt: { $lt: ISODate("2026-11-29T08:00:00Z") } },
    {
      createdAt: ISODate("2026-11-29T08:00:00Z"),
      _id: { $gt: ObjectId("...") }
    }
  ]
}).sort({ createdAt: -1, _id: 1 }).limit(100)
```

This matches `sort({ createdAt: -1, _id: 1 })`. Support it with a compound index on `(tenantId, createdAt, _id)` and verify via `explain`.

### 25.1. Keyset Is Not Automatically a MongoDB Snapshot

Sequential MongoDB queries at T0 and T1 observe intervening edits. `_id` breaks ties cleanly, yet a document updating `createdAt` still jumps across the cursor.

MongoDB supports snapshot read concerns, sessions, and transactions depending on topology/version, yet **independent HTTP page calls do not share one automatically**. If a source snapshot is required, manage appropriate read-concern/transaction lifecycles within resource and time limits.

### 25.2. MongoDB Atlas Search Pagination Tokens

Atlas Search versions offer pagination tokens (`searchSequenceToken`, `searchAfter`/`searchBefore`). APIs, sort constraints, and token stability depend on release and feature setup. Never equate Atlas Search tokens with MongoDB `ObjectId`s or assume they freeze an immutable snapshot across updates.

### 25.3. MongoDB Change Streams Serve a Different Purpose

Change stream resume tokens continue a **stream of mutation events**, not pages of a full-text query. Initial snapshots + CDC replay rebuild search indexes, requiring clear source watermarks and guarantees.

## 26. DynamoDB, Cassandra, Neo4j, Redis: Cursors Do Not Share Identical Semantics

`DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` spans heterogeneous NoSQL stores. Terms like "cursor" or "paging state" never guarantee PIT-style snapshots across them.

| Store | Typical Traversal Mechanism | Automatic Multi-Request Immutable Snapshot? |
|---|---|---|
| **DynamoDB** | `Query/Scan` with `LastEvaluatedKey`, `ExclusiveStartKey` | **No**; even `ConsistentRead=true` per call is not a cross-page snapshot |
| **Cassandra** | Java Driver paging state / `fetchNextPage`, clustering-key ranges | **Not by default**; replicas, TTLs, and tombstones affect reads |
| **Neo4j** | Cypher `ORDER BY` + keyset, transactions/sessions | Bookmarks provide causal consistency, not cross-HTTP-page snapshots |
| **Redis** | `SCAN` / `HSCAN` cursor | **No**; keys may duplicate or drift during scan |
| **MongoDB** | Keyset / driver cursor / optional snapshot read | Depends on transaction/read concern and lifecycle |
| **Elasticsearch/OpenSearch** | PIT + `search_after` | **Yes, for the search index** within PIT scope and TTL |
| **Solr** | `cursorMark` with `uniqueKey` | No server-side snapshot |

### 26.1. DynamoDB `LastEvaluatedKey`

`Query` returns `LastEvaluatedKey` when more items remain; pass it as `ExclusiveStartKey` on the next request. It is a **traversal bookmark**, not a snapshot.

Crucially, `Limit` caps items **evaluated**, while `FilterExpression` filters afterward. Thus a response can return `Items=[]` alongside a non-null `LastEvaluatedKey` → **you must keep paging**.

DynamoDB GSIs offer eventual consistency only (`ConsistentRead=true` is invalid on GSIs). Never treat an empty or partial GSI scan page as proof of completion without checking `LastEvaluatedKey`.

### 26.2. Cassandra Paging State

The Java Driver returns a paging state to fetch subsequent pages. It binds tightly to query, serialization, protocol/version, and server—treat it as opaque and secure it against tampering. Cassandra paging is not a transactional snapshot; TTL expirations, compactions/tombstones, concurrent writes, and consistency levels affect page contents.

For stable exports, partition by immutable time buckets with watermarks and idempotent sinks rather than treating paging state as a global snapshot.

### 26.3. Neo4j Bookmarks Are Not Pagination Cursors

Neo4j bookmarks ensure **causal visibility of prior transactions' writes**. They do not bookmark a position in a sorted list. Graph pagination still requires deterministic `ORDER BY` + keyset or explicit transaction scopes.

### 26.4. Redis `SCAN` Does Not Traverse a Snapshot

`SCAN` iterates keyspaces in small batches to avoid blocking, yet keys added or removed mid-scan can duplicate or skip; cursor `0` returning at completion never proves a point-in-time keyset existed simultaneously. Never run `KEYS *` on millions of production keys, and never claim `SCAN` is an exactly-once snapshot export.

## 27. Search Indexes Are Projections: Where Must Snapshots Live for Business Correctness?

Suppose MongoDB stores authoritative Orders and Elasticsearch indexes searchable fields:

```mermaid
flowchart LR
    CLIENT["Order service"] --> M[("MongoDB source")]
    M --> OUT["Outbox / CDC"]
    OUT --> IDX[("Elasticsearch search index")]
    IDX --> API["Search API PIT + search_after"]
    API --> USER["User / export job"]
```

A PIT opened at 10:00 captures documents **already indexed and refreshed** before snapshot creation. If outbox events from 09:59 have not yet reached Elasticsearch at 10:00, PIT cannot magically include missing MongoDB orders.

### 27.1. Defining a Watermark

If an export requires "all orders up to sequence N," establish a **verified watermark** proving the search projection applied all events ≤ N before opening the PIT. Depending on architecture, this needs:

- Monotonic source/outbox sequences or versions.
- Durable ingestion checkpoints.
- Search index refresh visibility barriers.
- Confirmation of zero unapplied backlog prior to the watermark.
- Post-export reconciliation and duplicate handling.

Never grab `Instant.now()` arbitrarily and assume Elasticsearch has ingested every record up to that timestamp.

### 27.2. Separating Data Consistency from Display Consistency

- **Source consistency:** what business data did MongoDB/Cassandra commit?
- **Projection freshness:** which source version has the search index reached?
- **Pagination snapshot:** do all pages view the exact T0 index state?
- **Authorization freshness:** is the caller still permitted to view the doc at response time?

These four questions have separate answers and require distinct SLOs and monitoring.

### 27.3. When Search Is Not the Source of Truth

If a projection corrupts or a PIT drops, rebuild the index from the source. Never treat a "search export" as an authoritative backup of business orders without proving completeness, retention, and reconciliation.

## 28. Semantic, Vector, and Hybrid Search: Keyset Requires Extra Care

Full-text relevance sorts cleanly by `_score`. Vector/ANN search and hybrid ranking introduce:

- Approximate nearest neighbor (ANN) algorithms.
- External ML re-ranking models.
- User-personalized scoring.
- Top-K candidate truncation per stage.
- Dynamic multi-stage search pipelines.

If an API asks for "top 100 vector neighbors" per page, re-executing approximate search across calls does not inherently form a **deterministic total order** merely because `search_after` is supplied.

### 28.1. Prerequisites to Verify

Before enabling deep vector/hybrid pagination, confirm:

1. Does your engine/version support `search_after` on that exact query/vector type?
2. Is PIT supported across that query and re-ranking pipeline?
3. Are sort keys and scores deterministic within that context?
4. Do embeddings, query vectors, filters, and rescorers stay constant across pages?
5. Is the candidate pool (`k`/top-K) large enough to span the pages offered?
6. Are model/index upgrades blocked or version-pinned during traversal?

Without those guarantees, cap UI discovery to a bounded top-K set or use a purpose-built retrieval flow rather than promising "page through millions of vector matches" with arbitrary cursors.

### 28.2. Equal Scores Still Need Deterministic Order

When candidates tie on score, attach a unique tie-breaker. Never sort by `_score DESC` alone assuming distributed search returns identical replica/refresh tie order.

## 29. Designing the Java Search API

Clean orchestration types:

```java
public record SearchRequest(
    String keywords,
    int requestedSize,
    String cursor
) {}

public record ProductView(
    String productId,
    String title,
    double relevance
) {}

public record SearchResponsePage(
    java.util.List<ProductView> hits,
    String nextCursor,
    boolean stableSnapshot
) {}
```

`stableSnapshot` is optional: if an API supports both `LIVE` and `SNAPSHOT` modes, it signals guarantees clearly—never set `stableSnapshot=true` for `search_after` without PIT.

### 29.1. Recommended Orchestration Flow

```mermaid
flowchart TD
    IN["GET /search/products"] --> AUTH["Authenticate + resolve tenant"]
    AUTH --> VAL["Validate size/query/cursor"]
    VAL --> C{"Cursor present?"}
    C -->|No| PIT["Open PIT or choose live mode"]
    C -->|Yes| VER["Verify signature, scope, expiry"]
    PIT --> BUILD["Build canonical query and sort"]
    VER --> BUILD
    BUILD --> SEARCH["Execute one page"]
    SEARCH --> HEALTH{"Full response? No shard failure?"}
    HEALTH -->|No| ERR["Return explicit incomplete/expired error"]
    HEALTH -->|Yes| NEXT{"More results?"}
    NEXT -->|Yes| SIGN["Sign cursor incl. latest PIT and sort"]
    NEXT -->|No| CLOSE["Close PIT"]
    SIGN --> RESP["Return page"]
    CLOSE --> RESP
```

### 29.2. Request Limits and Load Shedding

Example policy:

```text
min size = 1
default size = 25
max UI size = 100
export batch size = 500 (separate job)
PIT keep_alive = 1m (workload-dependent)
max open searches per tenant = per capacity tests
```

These are **policy examples**, not fixed service caps. Tune from benchmarks, resource budgets, user behavior, and SLAs.

### 29.3. Never Accept Arbitrary JSON Queries from Browsers

If clients supply raw query bodies or PIT IDs, they can bypass tenant filters, force expensive sorts, or trigger DoS. Build queries strictly on the backend from allowlisted parameters (keywords, categories, bounded ranges), enforce auth, and block expensive query types.

### 29.4. Signed Cursors Do Not Make Clusters Stateless

A signed token frees the app tier from storing query state, yet the PIT remains a **server-side resource inside the search cluster**. If your backend must proactively close PITs for abandoned tabs, add a server-side registry/quota or accept TTL-based cleanup—weighing stateful registry complexity against leak risk.

## 30. Security and Privacy with Long-Lived Snapshots

An open search context continues referencing old documents even after the source updates or deletes them.

Risks:

- User loses permissions while an old cursor still runs.
- Stolen cursor replayed by another tenant.
- Tampered token alters filters/queries to probe restricted data.
- PIT retains deleted content past privacy/retention deadlines.
- Logs leak raw PIT IDs, query params, or sensitive document IDs.
- One user opens excessive PITs causing resource exhaustion.

### 30.1. Minimum Safeguards

1. Authenticate and verify tenant/ACL permissions on **every** page request.
2. Sign/encrypt cursors or store server-side cursor state with short expirations.
3. Prevent cursors from altering indexes, queries, or sorts outside allowlists.
4. Enforce per-user and per-tenant PIT quotas and rate limits.
5. Project only required fields instead of returning full `_source`.
6. Redact PII at field level.
7. Invalidate active search sessions when auth/roles change where feasible.
8. Evaluate data erasure/privacy implications of pinned snapshot segments.
9. Enforce TLS and least-privilege credentials between Java and search nodes.
10. Audit bulk exports and high-volume scans.

### 30.2. PIT Is Not Legal Data Retention

Search snapshots serve transient read pagination only. Never keep PITs open as a makeshift "audit archive"—use verifiable archival storage, backups, and retention systems.

### 30.3. Policy for Documents Revoked Mid-Traversal

If a user loses access to a document between T0 and T1, PIT still returning it does not authorize display when policies enforce current permissions. Re-authorize hits before serializing responses or apply security layers.

Note that filtering hits out post-query can yield **fewer hits than `pageSize`** even when more matching docs follow; define clear page-filling rules using **scanned cursor boundaries** rather than only displayed hits to avoid skips or infinite loops.

## 31. Performance: Query Cost, Resources, and Backpressure

Metrics to monitor:

| Group | Signal | Purpose |
|---|---|---|
| Query latency | P50/P95/P99 by search mode | Shallow vs. deep SLAs |
| Heap/CPU | Search thread-pool queues/rejections | Catch deep-paging overload |
| Shards | Failed/`timed_out` shards, coordinator load | Prevent serving incomplete pages |
| PIT | Open PIT count, age, quota errors | Detect context leaks |
| Scroll | Open scroll contexts, close failures | Cleanup health |
| Segments | Retained segments, disk/file handles | Snapshot overhead |
| Fetch | Page size, bytes/page, time/page | Throughput/backpressure tuning |
| Cursor | Invalid, tampered, expired, restarted counts | UX and security signals |
| Business | Job duplicates/skips, sink retries | End-to-end correctness |
| Projection | CDC/outbox lag, watermark age | Index freshness |
| Access control | Forbidden cursor reuse, cross-tenant attempts | Isolation enforcement |

Exact metric names depend on Elasticsearch/OpenSearch versions, exporters, and managed providers. Measure on real deployments rather than copying dashboards blindly across engines.

### 31.1. Page Size Trade-Offs

- Too small: excessive round trips and overhead.
- Too large: bloated payloads, heap/GC spikes, slow queries, costly retries.
- Too deep: `from/size` cost grows sharply with offset.
- Batch exports: optimal throughput combines **bounded concurrency** with sink backpressure.

Cap concurrent in-flight pages/partitions and buffer sizes per job. When downstream sinks slow down, apply backpressure rather than prefetching until the JVM runs out of memory.

### 31.2. Cluster-Wide PIT Limits, Not Per-Pod Alone

With multiple application pods, per-pod caps do not bound total open PITs across the cluster. Use global/shared quotas or admission control when user counts scale.

### 31.3. Never Measure Performance by Page Latency Alone

Returning a page in 20 ms while silently dropping 1% of records due to partial shards is broken. Track throughput **alongside correctness metrics**: total eligible docs, unique IDs seen, duplicates, missing docs, source watermark, completion status, and retry cost.

## 32. Pagination and Snapshot Test Matrix

| Scenario | Must Verify |
|---|---|
| `from/size` first 3 pages | Correct results and enforced size cap |
| Offset past result window | Clean validation error; limit not silently bumped |
| Tied timestamps in sort | Total order via tie-breaker/PIT |
| Unmapped sort field | Fails explicitly; never silently skipped |
| `search_after` without PIT during writes | Documented duplicate/skip behavior understood |
| PIT + `search_after` with inserts | New documents do not enter T0 snapshot |
| PIT + `search_after` with deletes | Continues reading T0 view per semantics |
| PIT + `search_after` with sort-field edits | Position stays pinned within PIT |
| Rotated PIT ID in response | Client adopts latest ID |
| Search request combining index + PIT | Rejected by server / blocked by adapter |
| `search_after` omitting `_shard_doc` | Never drops PIT's tie-breaker |
| Altered query/filter with old cursor | Rejected as cursor scope mismatch |
| Altered tenant/role with old cursor | Forbidden; zero cross-tenant leak |
| Tampered/bad-signature cursor | Rejected before calling search engine |
| Expired cursor | 410/restart; never pairs new PIT with old sort values |
| PIT closed at end of pages | Open context count drops properly |
| User abandons tab without closing | TTL quotas/reapers reclaim resources |
| Open PIT with partial shards | Fails closed for completeness-critical jobs |
| Shard lost mid-traversal | Clear error/restart handling |
| Elasticsearch vs. OpenSearch endpoints | Verified against target engine/version |
| Solr `cursorMark` lacking `uniqueKey` | Query rejected cleanly |
| Solr `partialResults` | Export never marked complete |
| DynamoDB `LastEvaluatedKey` with empty `Items` | Traversal continues while key is present |
| Cassandra paging state + TTL | Never promises immutable snapshot |
| Redis `SCAN` during mutations | Consumer deduplicates; never claims snapshot |
| Export crashes post-fetch | Does not drop unprocessed page |
| Export crashes pre-checkpoint | Idempotent sink prevents duplicates |
| Ranking/model version changes | Resets cursor via query fingerprint |
| ACL revoked mid-traversal | Protected document withheld |
| Multi-store projection lag | Watermark and freshness SLO verified |

### 32.1. Testing PIT Against a Real Search Cluster

Pseudocode:

```text
1. Seed A, B, C with identical createdAt and unique IDs
2. Refresh index
3. Open PIT
4. Fetch page 1, save latest PIT ID and last sort tuple
5. Insert X, update B, delete C
6. Refresh index
7. Fetch remaining pages using saved PIT and exact query/sort
8. Assert seen IDs/versions match the T0 PIT snapshot
9. Close PIT
10. Start a fresh search; verify live view reflects X, updated B, and deleted C
```

Never rely on mocked search clients to claim PIT snapshot stability. Mocks test API wiring; integration tests prove cluster behavior.

### 32.2. Testing Dropped Page Responses

```text
1. Fetch page 25; server succeeds
2. Proxy drops response; Java sees timeout
3. Retry same cursor while PIT remains alive
4. Consumer processes page idempotently
5. Persist checkpoint only before advancing cursor
```

Verify **zero lost side effects** and ensure cursors never advance prior to durable sink commits.

### 32.3. Testing Resource Leaks

Open N traversals and simulate clients abandoning them without sending Next. After TTL plus grace period, open PIT counts and retained segment usage must return to baseline. Unbounded growth signals broken cleanup or missing quotas.

## 33. Scenario Exercises

### Exercise A: 50,000 Pages of Search Results

A UI requests page 50,000 with `size=20` in Elasticsearch using `from = page * size`.

**Task:** explain the cost and propose an alternative API design.

**Hint:** deep shard offsets burn CPU/heap; switch to `search_after` + PIT and replace random page numbers with `nextCursor` or time/bucketed navigation.

### Exercise B: `search_after` Still Produces Duplicates

An app sorts by `createdAt DESC` with `search_after` and no PIT; many documents share `createdAt` while writes continue.

**Task:** identify two causes of duplicates/skips.

**Hint:** non-total ordering (ties) and mutating dataset/scores between calls. Add a unique tie-breaker and PIT when snapshots are required.

### Exercise C: Expired PIT ID

A user leaves a tab open for 10 minutes while PIT `keep_alive` is 1 minute, then clicks Next with the old cursor.

**Task:** how must the API respond?

**Hint:** return cursor-expired/restart-required; never open a fresh PIT and pass `search_after` containing `_shard_doc` from the expired PIT.

### Exercise D: Alias Reindex Mid-Pagination

A PIT opens while `products-read` points to `v1`; after page 1, an admin swaps the alias to `v2`.

**Task:** which snapshot does page 2 read, and when do users see `v2`?

**Hint:** the active PIT keeps reading `v1`'s pinned view per context rules; users must start a new search to see `v2`. Context cleanup and retention affect cutover.

### Exercise E: Exporting 2 Million Hits with a Slow Sink

A job uses batch `size=500`, fetching 100 pages/s while the sink processes 10 pages/s.

**Task:** prevent JVM OOM and lost checkpoints.

**Hint:** bounded queues, backpressure, persist cursor **after** durable sink ACKs, idempotent writes, and avoid buffering all results in memory.

### Exercise F: Solr `cursorMark` and Tied Sorts

Solr uses `sort=createdAt asc` without `uniqueKey` `id`.

**Task:** fix the query and state limitations under live updates.

**Hint:** `sort=createdAt asc,id asc`; `cursorMark` holds no server snapshot, so another strategy is needed if full-run consistency is mandatory.

### Exercise G: DynamoDB Query Returns Empty `Items`

A `Query` with `FilterExpression` returns `Items=[]` alongside a present `LastEvaluatedKey`.

**Task:** may traversal stop?

**Hint:** no; the key indicates unevaluated partitions/items remain. Stop only per API token/`LastEvaluatedKey` completeness rules.

### Exercise H: PIT Holds a Recently Revoked Document

A document existed in PIT T0, then its owner revoked access at T1 while a user pages with the old cursor.

**Task:** handle security properly.

**Hint:** re-check auth/tenant/roles on every page; PIT does not grant permissions. Enforce redaction/revalidation or reset search rather than returning sensitive content from an old snapshot.

### Exercise I: Displaying Exact Total Hits

An app sets `track_total_hits=false`, yet tells users "Exactly 1,000,000 results."

**Task:** identify the bug.

**Hint:** exact totals are absent from the response; run an appropriate count/tracking setting aligned with the same PIT/watermark when exactness is needed.

### Exercise J: OpenSearch Scroll Drops a Page

An OpenSearch scroll response for page 2 drops on the network; retrying the scroll request returns page 3.

**Task:** prevent data loss.

**Hint:** never assume scroll replays lost pages; design idempotent restarts or switch to PIT + `search_after` with checkpoints, testing retry behavior on your engine/version.

## 34. Anti-Patterns and Fixes

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| Raising `index.max_result_window` enormously | High deep-offset resource drain | Use `search_after` + PIT |
| Sorting solely on non-unique timestamps | Nondeterministic page order | Add unique tie-breaker or PIT `_shard_doc` |
| Using `search_after` without PIT and promising snapshots | Concurrent writes cause duplicates/skips | Add PIT or advertise live semantics |
| Building `searchAfter` manually from `_source` | Type/format mismatches | Pass raw `hit.sort[]` verbatim |
| Sending index path alongside PIT search | Rejected request / conflicting context | Specify index only when opening PIT |
| Reusing initial PIT ID forever | Misses rotated latest PIT ID | Always update from each search response |
| Setting multi-hour PIT TTLs for every tab | Retained segments and resource leaks | Short TTLs, explicit closes, reapers, quotas |
| Using old `sortAfter` on a new PIT after expiry | Invalid `_shard_doc` context | Restart cleanly per policy |
| Using scroll for interactive UIs | High cost and fragile retries | PIT + `search_after` or shallow offsets |
| Checking only HTTP 200 | Ignores partial shard failures | Inspect `timed_out` and `_shards` |
| Unsigned Base64 cursors | Clients tamper with tenant/PIT/sort | Use HMAC/AEAD or server-side state |
| Changing query/filters mid-cursor | Cursor misaligned with result set | Bind query fingerprint; reject/reset |
| Assuming PIT enforces ACLs | Old snapshots expose revoked items | Re-authorize before returning responses |
| Buffering all hits into a `List` | JVM OOM | Bounded pages + streaming + checkpoints |
| Saving cursor before sink ACK | Crashes drop data | Checkpoint only after durable write |
| Non-idempotent retries | Duplicate downstream side effects | Upsert/dedup by doc ID + job ID |
| Treating DynamoDB `LastEvaluatedKey` as snapshot | Data mutates mid-scan | Source design / watermarks |
| Treating Redis `SCAN` as consistent list | Duplicates/omissions on keyspace edits | Deduplicate; use durable sources for snapshots |
| Equating search PIT with MongoDB snapshot | Ignores projection lag | CDC watermarks and reconciliation |
| Vector ANN top-K claiming exhaustive paging | Lacks deterministic global order | Verify semantics; cap UI depth |

## 35. Pre-Deployment Review Checklist

1. Is the endpoint **shallow UI**, **deep UI**, or **bulk export**?
2. Does the SLO demand a pinned snapshot or allow live shifting results?
3. Are **no duplicates / no omissions** required across the entire traversal?
4. Does sorting include a **unique, immutable tie-breaker**?
5. Do sort fields have proper mappings and `doc_values`?
6. Do all indexes under an alias share compatible sort types and date resolutions?
7. Are you avoiding deep offsets in favor of `search_after`?
8. Without PIT, are duplicate/skip risks explicitly documented?
9. With PIT, is the index bound only when opening PIT and omitted on searches?
10. Does the client adopt the **latest PIT ID** from every response?
11. Does `search_after` preserve exact sort value types, order, and tie-breakers?
12. Do query, filters, sort, and page size stay fixed across pages?
13. Is PIT `keep_alive` long enough for page gaps without being excessive?
14. Are PITs explicitly closed on completion/cancel/error with TTL fallback?
15. Are per-tenant/per-user quotas and open-context metrics enforced?
16. Are cursors protected by **HMAC/AEAD/server-side state** rather than unsigned Base64?
17. Do cursors bind expiration, version, query fingerprint, and tenant/user/role?
18. Are authentication and authorization checked on **every** page request?
19. Is there a policy handling documents whose permissions were revoked mid-traversal?
20. Are cursors rejected whenever query or sort parameters change?
21. Do expired PITs restart cleanly rather than mixing old/new PIT contexts?
22. Are `timed_out`, shard failures, and partial responses checked before issuing cursors?
23. Is `hits.total.relation` respected before displaying hit counts?
24. Are page size, bytes, context counts, concurrency, and timeouts bounded?
25. Are scroll cursors cleanly distinguished from PIT cursors?
26. For Solr, does `cursorMark` include `uniqueKey` and check `partialResults`?
27. For MongoDB/DynamoDB/Cassandra, are non-snapshot paging limits understood?
28. For Redis `SCAN`, are deduplication and non-snapshot limits accounted for?
29. How far can the search index trail the source of truth, and is a watermark tracked?
30. Do batch jobs checkpoint **after durable sink ACKs** with idempotency?
31. Are inserts, updates, and deletes tested mid-pagination?
32. Are PIT expiration, shard failures, alias rollovers, and job restarts tested?
33. Are vector/hybrid top-K semantics evaluated separately?
34. Are endpoints and limits verified against exact engine/client versions?
35. Are **pagination snapshots**, **source snapshots**, **fresh ACLs**, and **read-your-writes** clearly separated?

## 36. Key Takeaways

- **Offset pagination (`from/size` or `start/rows`) is simple yet costly at depth**, shifting whenever underlying data changes.
- **`search_after` is a keyset cursor on sort values**; keep queries/sorts identical and reuse raw `hit.sort[]` verbatim.
- **Unique tie-breakers** ensure deterministic order among live docs, yet **cannot** freeze a continuously updated index.
- **PIT + `search_after`** provides stable deep pagination in modern Elasticsearch/OpenSearch, at the cost of pinned segments and open search contexts.
- **PIT IDs can rotate across calls**, so always keep the latest ID; omit target index paths on PIT searches.
- **PITs expire by TTL and can fail on node/shard outages**; on expiry, restart cleanly without reusing old `_shard_doc` values.
- **Scroll targets batch scans rather than interactive UIs**, with different cursor, retry, and cleanup behavior than PIT.
- **Solr `cursorMark` needs `uniqueKey` sorting without pinning a server snapshot**; DynamoDB `LastEvaluatedKey`, Cassandra paging state, and Redis `SCAN` likewise provide no cross-request snapshot.
- **Neo4j bookmarks enforce causal ordering, not pagination cursors.**
- **A search snapshot reflects only projection state**, not proof that MongoDB/Cassandra synced up to the same watermark.
- **Snapshots never guarantee live permissions or downstream exactly-once**; authorize every page and use idempotent sinks with post-write checkpoints.
- **Partial shard results, timeouts, and cursor tampering must fail explicitly**, never silently masquerading as end-of-results.

## 37. References by Engine and Version

APIs, limits, and endpoints vary across Elasticsearch, OpenSearch, Solr, and Java client releases. Always verify directly against your deployed cluster before copying code or committing to SLOs:

- [Elasticsearch — Paginate search results: `from/size`, `search_after`, PIT, scroll](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results)
- [Elasticsearch — Open point in time API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-open-point-in-time)
- [Elasticsearch — Java API Client reference](https://www.elastic.co/docs/reference/elasticsearch/clients/java)
- [OpenSearch — Pagination options](https://docs.opensearch.org/latest/search-plugins/searching-data/paginate/)
- [OpenSearch — Point in Time and `search_after`](https://docs.opensearch.org/latest/search-plugins/searching-data/point-in-time/)
- [OpenSearch — PIT API and limits](https://docs.opensearch.org/latest/api-reference/search-apis/point-in-time-api/)
- [Apache Solr — Pagination of Results and `cursorMark`](https://solr.apache.org/guide/solr/latest/query-guide/pagination-of-results.html)
- [DynamoDB — Working with Query and pagination](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Query.Pagination.html)
- [MongoDB — Cursor methods, sort, skip and snapshot reads](https://www.mongodb.com/docs/manual/reference/method/cursor.skip/)
- [DataStax/Apache Cassandra Java Driver — paging](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/paging/)
- [Redis — `SCAN` family](https://redis.io/docs/latest/commands/scan/)
- [Neo4j Java Driver — Bookmarks and causal consistency](https://neo4j.com/docs/java-manual/current/bookmarks/)

This Knowledge lesson covers pagination choices and stability guarantees across stores. Version-specific details—especially Java client APIs, vector/hybrid queries, PIT lifecycles, and error contracts—must be verified on real deployments. Academic verification and deep refactoring follow in the Content QA phase.
