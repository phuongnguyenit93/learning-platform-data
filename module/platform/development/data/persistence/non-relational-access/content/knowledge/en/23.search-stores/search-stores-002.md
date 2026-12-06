# Distinguishing a Derived Index from the Source of Truth

## 1. An Order Exists, Yet Search Cannot Find It: Where Is the Bug?

Suppose a Java application processes order `O-1024` for tenant `T-01`. `Order Service` saves the `PAID` status into MongoDB and returns success. Immediately afterward, the user searches by product name and does not see the order. A few seconds later, the result appears.

There are at least three distinct states:

1. **Source of truth:** MongoDB has committed the order and holds the authoritative business state.
2. **Derived index:** Elasticsearch or OpenSearch may still hold an older document, not have received the event yet, or not have refreshed the new record for search.
3. **User interface:** search results are a **read model optimized for text queries**, not necessarily an instantaneous mirror of the source.

If a developer sees an order missing from search and **recreates the Order from Elasticsearch data**, the design has inverted data ownership. Conversely, if the developer forces every MongoDB save to wait for an Elasticsearch refresh before returning success, they slow down the command path without actually achieving an ACID transaction across both stores.

**Core message:** *a derived index is a projection built from authoritative data; it may be rebuilt and may temporarily lag behind the source. It does not become the source of truth simply because it makes searching fast.*

This lesson belongs to the **Search Stores** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, where you learn how Java accesses NoSQL models including MongoDB (document), Redis (key–value), Cassandra (wide-column), and Neo4j (graph), while evaluating indexes, consistency, transactions, scaling, error handling, and driver selection. Elasticsearch/OpenSearch serves as an example of a dedicated search store to clarify the boundary between a derived index and a source of truth, **not as a mandatory component of every application**.

**After this lesson, you will be able to:**

- Identify what is the **authoritative source**, what is a **derived index**, and what is a cache/materialized view.
- Explain the **command → source commit → outbox/CDC → indexer → refresh → search** lifecycle.
- Design search documents tailored for search queries while retaining source identifiers and versions.
- Understand **near-real-time search**, refresh lag, projection lag, reindexing, and result freshness.
- Make event replay, out-of-order updates, and deletions **idempotent** and reconcilable.
- Design Java search adapters/indexers, handling bulk failures, pagination, tenant authorization, and observability.
- Rebuild an index from the source when mappings/analyzers change or the index is corrupted without compromising business correctness.

## 2. Distinguishing Four Types of Data Stores

| Role | Nature | System Example | Considered Source of Truth? |
|---|---|---|---|
| **Authoritative source** | Enforces valid states, invariants, and business transactions | Order Service's MongoDB `orders` | **Yes**, when designated as owner by architecture |
| **Derived index** | Optimized for full-text, relevance, facets/filters, search pagination | Elasticsearch/OpenSearch `orders-search` | **No**, when projected from Order |
| **Cache** | Reduces read latency, subject to eviction/TTL/misses | Redis `order:{id}` | **No**, if cache-aside/read-through |
| **Other read models** | Optimized for specific query shapes | Cassandra timelines, Neo4j customer–product graphs | **No**, when derived from Order events |

There is no absolute rule that "MongoDB is always the source and search is always a replica." In a dedicated log/analytics system, a search store can be the source of truth **if the application intentionally designs it that way** with matching retention, backups, write/recovery flows, and consistency contracts. However, once **an owner service stores Orders in MongoDB**, you must not casually shift order authority to the search index.

### 2.1. Signs for Identifying the Source of Truth

Ask:

1. Who has the authority to **create/update/delete** an Order and approve business transitions?
2. From where will the system **recover business state** if one store is lost?
3. Who enforces invariants like "no double payment," "version only advances," and authorization?
4. When two stores disagree, **which store wins** during reconciliation?
5. Which store backs the correctness of `GET /orders/{id}` and `POST /orders`?

If the answer is Order Service/MongoDB, Elasticsearch/OpenSearch is a **derived index**, even if the search document contains full names, prices, and statuses.

## 3. What Does a Search Index Store That the Primary Database Does Not Store the Same Way?

A search document can aggregate data from multiple sources and **denormalize** it for queries:

~~~json
{
  "tenantId": "T-01",
  "orderId": "O-1024",
  "customerId": "C-71",
  "customerDisplayName": "An",
  "status": "PAID",
  "productNames": ["Java Fundamentals", "Cloud Architecture"],
  "searchText": "Java Fundamentals Cloud Architecture",
  "createdAt": "2026-11-29T09:00:00Z",
  "totalAmount": 1250000,
  "currency": "VND",
  "sourceVersion": 8,
  "schemaVersion": 3,
  "indexedAt": "2026-11-29T09:00:03Z"
}
~~~

This document may include `customerDisplayName` and `searchText` **as aggregated or normalized fields**. It serves:

- Keyword search across `productNames` and `searchText`.
- Filtering by `tenantId`, `status`, or time range.
- Sorting by `createdAt` combined with relevance scores.
- Aggregating counts by status/category when data and permissions allow.

Meanwhile, MongoDB `Order` may store line items, payment references, business identifiers, and normalized internal states separately. **There is no need to copy the entire source record** into search; minimizing sensitive fields avoids duplicating secrets and lowers indexing cost.

### 3.1. Search Mapping Is Not the Same as Source Schema

| Field | Search Purpose | Suggested Mapping Type |
|---|---|---|
| `tenantId`, `orderId` | Exact filtering, identity | `keyword` |
| `status`, `currency` | Filtering/aggregation | `keyword` |
| `productNames` | Full-text search | `text`, language-appropriate analyzer |
| `customerDisplayName` | Full-text search and permitted display | `text` or multi-field |
| `createdAt` | Range/sort | `date` |
| `totalAmount` | Filter/range/sort | `long` (minor units) or `scaled_float` with clear rules |
| `sourceVersion` | Reconciliation/ordering | `long` |
| `schemaVersion` | Projection schema versioning | `integer` |

`text` typically uses analyzers/tokenization and relevance scoring; `keyword` serves **exact match, filtering, aggregation, and sorting**. Choices of analyzers, synonyms, normalizers, nested/object types, and multi-fields shape search behavior without **altering business truth**.

If the goal is accented/unaccented Vietnamese search, validate analyzers/normalization on real data. Never promise an analyzer handles every spelling variant, slang, or proper name before measuring it.

## 4. Data Flow: One Owner, Multiple Projections

~~~mermaid
flowchart LR
    API["Java Order API"] --> O[("MongoDB orders / authoritative")]
    O --> X[("Transactional outbox")]
    X --> Relay["CDC/Outbox relay"]
    Relay --> Q["Event broker"]
    Q --> IDX["Search indexer"]
    IDX --> S[("Elasticsearch / OpenSearch")]
    Q --> C[("Redis cache")]
    Q --> T[("Cassandra timeline")]
    Q --> G[("Neo4j graph")]
    SearchAPI["Search API"] --> S
    DetailAPI["Order Detail API"] --> O
~~~

Relationships:

- **Command path:** business operations are validated, written, and committed in the **source owner**.
- **Projection path:** committed events drive **asynchronous** updates to read models.
- **Search path:** the UI queries the index and receives `hits`, which may lag behind the source.
- **Detail path:** when accuracy or authorization checks are required, fetch details from the authoritative service using IDs returned by the index.

In another system, the owner might be PostgreSQL, Cassandra, or DynamoDB. The principle of **a single designated owner and rebuildable indexes** still applies, even though CDC adapters differ.

## 5. Data Contract Between Source and Indexer

A reliable event needs **identity, version ordering, change type, and enough data to rebuild the projection**:

~~~json
{
  "eventId": "evt-2026-00042",
  "aggregateType": "Order",
  "tenantId": "T-01",
  "aggregateId": "O-1024",
  "aggregateVersion": 8,
  "eventType": "OrderPaid",
  "occurredAt": "2026-11-29T09:00:01Z",
  "schemaVersion": 2,
  "payload": {
    "status": "PAID",
    "customerId": "C-71"
  }
}
~~~

**Clear definitions:**

- `eventId`: durable event ID, preserved across retries and redeliveries.
- `aggregateId` + `tenantId`: stable business identifier used to derive the search document ID.
- `aggregateVersion`: version incremented per **single aggregate** at the source, allowing stale events to be discarded.
- `eventType`: upsert/update/delete or meaningful domain fact.
- `schemaVersion`: event payload schema version; **distinct** from Order's aggregate version and the search mapping version.
- `occurredAt`: source timestamp; does not replace strict transaction ordering if clocks can skew.

### 5.1. Document IDs Must Be Deterministic and Tenant-Isolated

For example `_id = "T-01::O-1024"`. All events for the same Order **must target the same `_id`** so replay never creates duplicate documents. If `tenantId` or `orderId` may contain the delimiter, use unambiguous encoding or a collision-checked canonical hash; **never concatenate strings ambiguously**.

~~~java
record OrderKey(String tenantId, String orderId) {
    String searchDocumentId() {
        return tenantId.length() + ":" + tenantId
            + "|" + orderId.length() + ":" + orderId;
    }
}
~~~

`OrderKey` is only a demo value object. In production, share the exact same encoding library/contract across projector, rebuild, and delete paths. Do not use MongoDB's `ObjectId` alone if a multi-tenant application can have colliding identities across scopes.

### 5.2. One Event Is Not Always Enough to Build a Search Document

An `OrderPaid` event might carry only `status` and `version`, while the search document also needs product or customer names. Two approaches exist:

1. **Event carries projection snapshot:** the outbox stores sufficient data for search, already sanitized for PII and schema compatibility.
2. **Indexer loads canonical snapshot:** from the owner service/source using `(tenantId, orderId)`, then constructs the document from a versioned snapshot.

With approach 2, an event might arrive for v7 while the snapshot read sees v8. The projector must record **the version of the snapshot actually indexed**, rather than stamping `sourceVersion=7` from the envelope onto v8 content. If reading the source requires multiple queries without snapshot isolation, design view construction carefully so versions do not mix.

## 6. Why Dual-Writing from a Command Handler Is Fragile

**Anti-pattern:**

~~~java
// PSEUDOCODE: do not treat as a cross-store transaction.
orderMongoRepository.save(order);
searchIndexClient.index(toSearchDocument(order));
return Success.INSTANCE;
~~~

There are at least four failure windows:

| Situation | MongoDB | Search | Consequence |
|---|---|---|---|
| Mongo commits, JVM crashes before index | Written | Not written | Index missing/stale reads |
| Search writes, response lost | Written | Unknown outcome | Retries may duplicate or mis-order versions |
| Mongo rolls back after search write in a flawed workflow | Not committed | Document exists | Search contains a "ghost item" |
| Prolonged search outage | Mongo healthy | Not updated | Commands become coupled to search availability |

A `try/catch` or retries inside the HTTP handler **do not create an atomic commit across MongoDB and Elasticsearch**. Even if the application returns an error, MongoDB may have already committed; client retries can multiply side effects without command idempotency.

### 6.1. Transactional Outbox: Decoupling Source Commit from Indexing

~~~mermaid
sequenceDiagram
    participant U as User / HTTP
    participant O as Order Service
    participant M as MongoDB
    participant R as Outbox relay
    participant B as Broker
    participant I as Indexer
    participant S as Search store
    U->>O: Pay order O-1024
    O->>M: Transaction: update order + insert outbox event
    M-->>O: Commit successful
    O-->>U: Command accepted/committed at source
    R->>M: Read committed outbox/CDC
    R->>B: Publish event (at-least-once)
    B->>I: Deliver event
    I->>S: Index projection with stable _id/version
    S-->>I: Response
    I->>B: ACK only after effect verified
~~~

In MongoDB, the outbox write and Order update must reside in **the same transaction supported by the deployment**, or use an equivalent atomic pattern (e.g., an embedded outbox if the business/collection model allows). Do not "write order then write outbox in two separate operations" and call it a transactional outbox.

Brokers, CDC, and consumers can deliver events **more than once**. Designing for at-least-once delivery + an idempotent indexer is more realistic than assuming "every event is delivered exactly once system-wide."

### 6.2. When Can Direct Synchronization Be Acceptable?

Small admin tasks, offline imports, or integration tests may update the source and index synchronously if reconciliation/retries exist and the contract permits it. For **critical business commands**, never rely on synchronous dual-write as the sole correctness mechanism. If search visibility is strictly required before returning a response, document the **SLO, wait path, and fallback**, rather than faking a distributed transaction.

## 7. Near-Real-Time Search Differs from Source Commit

Elasticsearch/OpenSearch are built on Lucene, writing documents and updating searchability through **refresh**. A successful indexing request does not guarantee the document is **immediately searchable** via `_search`.

~~~text
T0: MongoDB commits Order v8
T1: Outbox event v8 becomes available
T2: Indexer writes search document v8
T3: Search engine ACKs index operation
T4: Refresh makes v8 visible to search
T5: User search sees v8
~~~

The interval T0→T5 is **end-to-end projection/search visibility latency**, distinct from T2→T3 for a single index call. Actual time also depends on broker backlog, retries, refresh policy, hot shards, and cluster health.

### 7.1. The refresh Parameter Does Not Fix Outbox Lag

In Elasticsearch, Index/Update/Delete/Bulk APIs accept a `refresh` policy:

- Default: does not force an immediate refresh; the document becomes searchable after a scheduled/subsequent refresh.
- `refresh=wait_for`: waits until a refresh makes this request's changes visible, **without forcing an immediate refresh itself**.
- `refresh=true`: triggers an immediate refresh on involved shards, which can be resource-intensive if used indiscriminately.

**However:** if MongoDB committed but the indexer has not received the event yet, `refresh=wait_for` on an unsent call **has nothing to wait on**. Distinguish **projection lag** from **refresh lag**. Never force refresh on every document as a "system-wide consistency fix."

### 7.2. GET by ID and SEARCH Have Different Semantics

Some search engines provide a GET-by-ID API with different real-time behavior than `_search`; thus you can observe "GET `_doc` sees it while `_search` does not" until refresh. Do not treat both APIs as proving identical freshness. In a source-owned architecture, neither replaces **Order Service** for business decisions.

## 8. Out-of-Order Events: The Index Must Know Which Version Is Newer

Brokers and parallel consumers can deliver `OrderPaid v8` to the indexer **before** `OrderCreated v7`. If the indexer blindly overwrites the full document in arrival order, `v7` wipes out `v8`'s `PAID` status.

~~~text
Source Order O-1024:
   v7 = PAYMENT_PENDING
   v8 = PAID

Indexer observes:
   t1: v8 -> search.status=PAID
   t2: v7 -> search.status=PAYMENT_PENDING   ❌
~~~

**Rule:** every projection write must prove **the incoming version is no older than the stored version**. Options include:

1. **Per-aggregate serial processing:** partition the broker by `(tenantId, orderId)`, apply serially in consumers, and retain idempotency/repair on restarts.
2. **Search store external versioning:** reject writes unless the supplied version is higher (requires understanding engine and delete semantics).
3. **Authoritative revision ledger/receipt guard:** store the highest applied version in a state store protected by CAS/transactions.
4. **Read latest snapshot at owner:** events simply trigger reading the latest versioned snapshot to rebuild the document, with load bounds and valid consistency.

Never use `indexedAt` or Java wall-clock time as `sourceVersion`, because separate indexer hosts, network jitter, and retries reorder arrival times relative to business order.

### 8.1. External Versioning in Elasticsearch/OpenSearch

When indexing a document, compatible Elasticsearch/OpenSearch APIs support `version_type=external`. The engine accepts the document only if the **supplied version is strictly greater than the stored version**; equal or older versions return a **version conflict**.

~~~http
PUT /orders-search-v3/_doc/T-01%3A%3AO-1024?version=8&version_type=external
Content-Type: application/json

{
  "tenantId": "T-01",
  "orderId": "O-1024",
  "status": "PAID",
  "sourceVersion": 8
}
~~~

This is an **illustrative REST request**, with the document ID percent-encoded for `T-01::O-1024`. Before using in a specific SDK/cluster, verify server/Java client versions and endpoint compatibility.

If event v7 arrives later:

~~~http
PUT /orders-search-v3/_doc/T-01%3A%3AO-1024?version=7&version_type=external
Content-Type: application/json

{"tenantId":"T-01","orderId":"O-1024","status":"PAYMENT_PENDING","sourceVersion":7}
~~~

The engine returns a conflict because `7 < 8`. **This can be the expected correct outcome** (stale event), not an error to retry forever.

### 8.2. Why Not Use external_gte Indiscriminately?

`version_type=external_gte` allows writes when the incoming version is **equal to or greater than** the stored version. This is safe only when **identical versions guarantee identical normalized content**. If two workers produce different payloads for v8 under `external_gte`, one can overwrite the other incorrectly. Elastic's documentation also warns that misusing `external_gte` can cause data loss.

With strict `external`, replaying the same version returns a conflict; the adapter must distinguish:

- Incoming version < stored → **STALE_EVENT**.
- Incoming version == stored and payload matches after a lost ACK → **ALREADY_APPLIED** after verification.
- Incoming version == stored but checksum/payload differs → **DATA_CONFLICT** requiring reconciliation.

**Do not treat every HTTP 409 as an infrastructure failure.**

### 8.3. One Version Must Correspond to One Consistent Snapshot

If Order v8 has a new status while the customer name is fetched from a profile service at a different revision, define what point in time the search snapshot represents. Either include self-sufficient data in source events or track component-level revisions/updates. Do not label a document mixing arbitrary versions as "snapshot v8" merely by stamping `8` onto `sourceVersion`.

## 9. Source Deletion, Index Deletion, and Document Resurrection Risk

When an Order is deleted or becomes ineligible for search, the index must remove its document. Yet event order can invert:

~~~text
Source:  v8 = PAID → v9 = DELETED
Indexer: process v9 DELETE
         process delayed v8 UPSERT
Result without guard: O-1024 reappears! ❌
~~~

### 9.1. Do Not Rely on a Plain DELETE to Block Replays Forever

Search engines may retain **delete tombstone/version metadata** for a bounded window to catch version conflicts. That metadata lifecycle is not an application-managed "never resurrect" ledger. If an old event arrives long after tombstones are garbage-collected, an index call can **recreate the document** without source verification.

Systems requiring strong anti-resurrection guarantees need one of:

- A durable **deletion ledger/receipt** storing `(tenantId, id, deleteVersion)` outside search with suitable retention.
- Projectors querying source snapshots/tombstones before indexing if an event arrives outside the protection window.
- Accepting events only from cursor/progress-protected streams paired with rebuild/repair.
- A minimal soft-delete flag **when security/retention policies allow**, combined with filters and cleanup—never leaving "deleted" PII in the index indefinitely.

### 9.2. Privacy Erasure Requires More Than "Hiding from Results"

For personal data erasure requests:

1. The source owner decides deletion and emits a durable event/receipt.
2. The indexer deletes or transforms the document as required.
3. The document must disappear from all active **aliases/index generations**, not only the current index.
4. Check replicas, snapshots/backups, logs, caches, read replicas, DLQs, and retention schedules per policy.
5. Future rebuilds must **honor the deletion ledger/source tombstones** so deleted data is never brought back.
6. Monitor deletion latency and escalate SLA breaches.

Do not treat `DELETE acknowledged` from the indexer as proof that every replica and snapshot has been purged in all senses; actual erasure scope depends on the engine, cluster, and data retention policies.

### 9.3. Deletion and Search Visibility

A successful DELETE request does not mean search results stop showing the document before a refresh completes. For APIs requiring immediate removal due to access revocation, **do not rely solely on index freshness**: check current authorization/source status when fetching details, or apply an urgent denylist/epoch policy. When permissions are revoked, search must not expose stale restricted data during the lag window.

## 10. Bulk Indexing: One HTTP Request Does Not Mean Every Item Succeeded

The Bulk API reduces network/transport overhead when projecting multiple events. However, a **bulk response can succeed at the HTTP level** while **some inner operations fail** due to version conflicts, invalid mappings, throttling, unavailable shards, or oversized payloads.

~~~http
POST /_bulk
Content-Type: application/x-ndjson

{"index":{"_index":"orders-search-v3","_id":"T-01::O-1024"}}
{"tenantId":"T-01","orderId":"O-1024","status":"PAID","sourceVersion":8}
{"index":{"_index":"orders-search-v3","_id":"T-01::O-1025"}}
{"tenantId":"T-01","orderId":"O-1025","status":"PENDING","sourceVersion":3}
~~~

NDJSON places **one action line + one document line** per index operation, ending every line with a newline. This snippet uses minimal payloads; production requires explicit versioning/concurrency policies rather than blind `index` calls.

### 10.1. Per-Item State Machine

| Item Outcome | Interpretation | Action |
|---|---|---|
| Success | Document/operation accepted | Record progress/ACK per contract |
| Version conflict | Could be stale/duplicate/conflicting event | Check `sourceVersion`, checksum, and event type |
| Mapping/validation error | Incompatible schema | Quarantine/DLQ + fix transform/migration |
| 429 or transient error | Cluster overloaded | Bounded retry, backoff/jitter, admission control |
| Timeout/connection lost | Unknown outcome | Reconcile by `_id`/version, bounded idempotent retry |
| Authorization/missing index | Config/deployment error | Halt/alert; do not loop retries indefinitely |

**Never ACK an entire batch just because HTTP status is 200.** Inspect the `errors` flag and every item response, record successes, retry **only retryable items**, and route permanent errors to a repair workflow without infinite replay. Re-sending an entire unguarded batch can overwrite newer records.

### 10.2. Sizing and Backpressure

An indexer should bound:

- Document count and bytes per batch.
- Number of **in-flight** bulk requests per instance.
- Event buffering time before flush and queue capacity.
- Retry attempts and total retry deadlines.
- Ingestion rate relative to steady-state cluster indexing throughput.

A giant `BulkRequest` is not automatically better than a moderate batch: it can spike heap usage, timeouts, thread-pool rejections, or hotspots. Pick thresholds by benchmarking with real mappings, analyzers, payloads, and shard distributions.

## 11. What Guarantees Do Search Store Queries Provide?

Search engines optimize **information retrieval**, not all business invariants of an Order.

### 11.1. Relevance Score Is Not Chronological Order or Business Priority

A full-text query computes `_score` from matching/analyzers, then applies secondary sorts such as `createdAt`. If the UI needs "newest first," **specify the sort explicitly** rather than expecting `match` to return chronological order. When multiple documents share a timestamp, add a **stable tie-breaker** supported by the index so pagination does not duplicate or skip items.

### 11.2. Filtering and Ranking Have Different Meanings

DSL example:

~~~json
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {"term": {"tenantId": "T-01"}},
        {"terms": {"status": ["PAID", "SHIPPED"]}}
      ],
      "must": [
        {"match": {"productNames": "java"}}
      ]
    }
  },
  "sort": [
    {"createdAt": "desc"},
    {"orderId": "asc"}
  ]
}
~~~

**Explanation:** `term`/`terms` typically suit `keyword` fields, while `match` analyzes queries against `text` fields. This sample filters by tenant and status; if `orderId` is not globally unique across the index, include tenant/canonical ID in the tie-breaker. Mapping must support sorting on non-analyzed fields.

### 11.3. Never Use Search Results to Decide Permissions or Absolute Existence

If a document is not yet indexed due to lag, `hits.total=0` means only **no matching document in the currently observed search state**, not that the Order does not exist at the source. Conversely, if an old document lingers after access revocation, the user is not thereby permitted to view details.

For payments, delivery confirmation, refunds, or PII access, **call the owner service/authorization layer**. Search can supply candidate IDs, but commands must re-verify latest state and invariants at the source.

## 12. Search API Contracts: Distinguishing "Not Found" from "Not Yet Indexed"

A search API can offer varying levels of guarantees:

| Contract | Expectation | Implementation |
|---|---|---|
| **Eventual search** | Results may lag source; works when index is healthy | Query search index; expose freshness if needed |
| **Search-after-accepted-index** | Once indexer ACKs and refresh completes, query sees change | Ack pipeline/refresh policy; does not replace source commit |
| **Read-your-order-write** | User who just edited an Order sees it immediately on detail view | Read directly from Order owner; search may lag |
| **Wait-for-projection-version** | Wait for a specific doc to reach `sourceVersion >= v` | Projector progress/verified GET by ID with bounded deadline |
| **Strong business read** | Decisions based on latest valid state | Read source owner/transaction contract, never search alone |

### 12.1. Responses Can Carry Freshness Metadata

~~~json
{
  "query": "java",
  "results": [
    {"orderId":"O-1024","status":"PAID","sourceVersion":8}
  ],
  "searchAsOf": "2026-11-29T09:00:03Z",
  "projectionLagHintSeconds": 2,
  "consistency": "EVENTUAL"
}
~~~

`searchAsOf` and `projectionLagHintSeconds` are **illustrative API fields**, not an automatic business watermark provided by Elasticsearch. Publishing them requires **source-backed measurement**. An `indexedAt` field inside one document only describes **that document**, not that the entire index has caught up to that timestamp.

### 12.2. What Should the API Do During an Index Outage?

- An optional search feature can return **503/search unavailable** without halting Order write commands.
- Never fall back to **full-collection MongoDB scans** for all users just to avoid 503: that can take down the primary source while the index is already degraded.
- For exact-ID lookups, you may fall back to **GetById on the Order owner**, clearly indicating it is not full-text search.
- Never return an "empty" list pretending zero matches exist when the search backend timed out.

This isolation is a major payoff of **source + projection** architecture, but only holds if the API/SDK truly decouples source availability from the search store.

## 13. Java Adapter: Hiding the Search Engine from the Business Domain

Do not leak `ElasticsearchClient`, `SearchResponse`, or Lucene query DSL into domain code. A ports/adapters layout:

~~~mermaid
flowchart TD
    HTTP["SearchController"] --> PORT["OrderSearchPort"]
    PORT --> ADAPTER["ElasticsearchOrderSearchAdapter"]
    ADAPTER --> ES[("Elasticsearch / OpenSearch")]
    COMMAND["OrderCommandService"] --> OWNER["OrderRepository / MongoDB"]
    OWNER --> OUTBOX["Outbox events"]
    OUTBOX --> INDEXER["OrderIndexProjector"]
    INDEXER --> ES
~~~

Port example:

~~~java
import java.util.List;

record SearchOrdersQuery(
    String tenantId,
    String text,
    int limit,
    String cursor
) {}

record OrderSearchHit(
    String orderId,
    String status,
    String productLabel,
    long sourceVersion
) {}

record SearchOrdersPage(
    List<OrderSearchHit> hits,
    String nextCursor,
    boolean eventual
) {}

interface OrderSearchPort {
    SearchOrdersPage search(SearchOrdersQuery query);
}
~~~

**Note:** `cursor` is an opaque API-issued handle; never trust raw client-provided contents. The port does not promise "every created Order is already in the index." A separate `OrderCommandPort` handles payments/updates on the source owner without depending on the search adapter.

### 13.1. Search Document DTO Differs from Domain Order

~~~java
import java.time.Instant;
import java.util.List;

record OrderSearchDocument(
    String documentId,
    String tenantId,
    String orderId,
    String customerId,
    String status,
    List<String> productNames,
    Instant createdAt,
    long sourceVersion,
    int schemaVersion
) {}
~~~

Never index an `Order` domain entity holding payment tokens, private addresses, or internal metadata just because an object mapper can serialize it. **Explicitly whitelist** searchable fields. Sensitive fields require clear classification, encryption/redaction, and authorization policies.

## 14. Java Elasticsearch API Client: Indexing Normalized Projections

Elasticsearch provides the official **Java API Client** under `co.elastic.clients.elasticsearch` with typed requests/responses and builder DSLs. The client branch must **match the running Elasticsearch major/minor version**. OpenSearch provides its own **OpenSearch Java Client** in a different namespace; **do not mix them**, as APIs, transports, authentication, and version compatibility differ.

### 14.1. Writing Documents with Deterministic IDs and sourceVersion

~~~java
import java.io.IOException;
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.VersionType;

final class ElasticsearchOrderProjector {
    private final ElasticsearchClient client;
    private final String writeAlias;

    ElasticsearchOrderProjector(
        ElasticsearchClient client, String writeAlias
    ) {
        this.client = client;
        this.writeAlias = writeAlias;
    }

    void indexSnapshot(OrderSearchDocument document)
        throws IOException {

        if (document.sourceVersion() < 0) {
            throw new IllegalArgumentException("Invalid source version");
        }

        client.index(i -> i
            .index(writeAlias)
            .id(document.documentId())
            .version(document.sourceVersion())
            .versionType(VersionType.External)
            .document(document));
    }
}
~~~

This snippet uses the **Elasticsearch Java API Client** and a **cluster-configured write alias**. Serializing a Java `record` requires a compatible JSON mapper (such as Jackson with record support). The SDK/client **does not automatically create aliases, mappings, or connection credentials** from this code.

**Specific guarantee:** `VersionType.External` requires a version strictly higher than what the index holds. Replaying an already-applied event with the same version can trigger HTTP 409; classify it as `ALREADY_APPLIED` **only after verifying** ID, version, and payload per contract. If the event source uses negative versions or reuses one number across distinct changes, normalize versions rather than forcing the engine to accept bad ordering.

For `DELETED` events, implement a **dedicated delete path** following the section 9 deletion/replay policy. Do not index a full Order document after the source deletes it or when PII retention forbids it.

### 14.2. Reading via Search API: Always Filter by Tenant

~~~java
import java.io.IOException;
import java.util.List;
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;

final class ElasticsearchOrderSearcher {
    private final ElasticsearchClient client;
    private final String readAlias;

    ElasticsearchOrderSearcher(
        ElasticsearchClient client, String readAlias
    ) {
        this.client = client;
        this.readAlias = readAlias;
    }

    List<OrderSearchDocument> search(
        String authorizedTenantId,
        String userText
    ) throws IOException {
        SearchResponse<OrderSearchDocument> response =
            client.search(s -> s
                .index(readAlias)
                .size(20)
                .query(q -> q.bool(b -> b
                    .filter(f -> f.term(t -> t
                        .field("tenantId")
                        .value(authorizedTenantId)))
                    .must(m -> m.match(mm -> mm
                        .field("productNames")
                        .query(userText))))),
                OrderSearchDocument.class);

        return response.hits().hits().stream()
            .map(Hit::source)
            .filter(java.util.Objects::nonNull)
            .toList();
    }
}
~~~

**Security:** `authorizedTenantId` must come from an **authenticated and authorized server-side principal**, never blindly from a client HTTP `tenantId` parameter. Tenant filters in DSL still must pair with backend security (role/index/document-level security where available), resource authorization, and DTO whitelisting. Never claim one filter alone constitutes complete tenant isolation.

This example illustrates typed client usage and **omits pagination, timeouts, field-level redaction, query sanitization, retries, and alias management**, which belong in a full adapter.

### 14.3. Never Call Search Indexing Inside a Command Transaction Callback

~~~java
// ANTI-PATTERN: do not call indexing inside a MongoDB
// transaction callback expecting MongoDB to roll back search.
mongoTransaction(() -> {
    updateOrder();
    elasticsearchProjector.indexSnapshot(snapshot);
});
~~~

`mongoTransaction` and `updateOrder` are illustrative pseudo-APIs. If MongoDB retries or aborts the transaction, side effects in Elasticsearch **do not roll back**. Write to an outbox inside the source transaction, publish post-commit, and invoke the indexer in the projection pipeline.

## 15. Elasticsearch and OpenSearch: Shared Concepts, Different Clients and Implementations

Elasticsearch and OpenSearch share many REST concepts such as `_index`, `_id`, `_search`, `_bulk`, mappings, and aliases. Still, you cannot assume **all APIs, plugins, vector/analysis features, compatibility matrices, and Java SDKs** are identical.

| Aspect | Elasticsearch | OpenSearch |
|---|---|---|
| Primary Java SDK | Elasticsearch Java API Client (`co.elastic.clients...`) | OpenSearch Java Client (`org.opensearch.client.opensearch...`) |
| REST/JSON search DSL | Query DSL per Elasticsearch version | OpenSearch DSL per OpenSearch version |
| Authentication/TLS | Depends on Elastic deployment, API keys/users/roles | Depends on OpenSearch/Security plugin/service, IAM/SigV4 on AWS where applicable |
| Mapping/analyzers | Configured on index/template | Configured on index/template |
| Index refresh/bulk | NRT refresh and bulk per-item results | NRT refresh and bulk per-item results |
| Migration | Verify server/client/feature compatibility | Verify server/client/feature compatibility |

**Do not blindly copy `ElasticsearchClient` imports into an OpenSearch project** or mix artifacts carelessly. Isolate each engine behind an infrastructure adapter implementing the same `OrderSearchPort`/`SearchProjectionPort`. The application layer handles **business results and correctness**, independent of engine-specific DTOs.

### 15.1. Adapters Can Swap Engines, but Results Will Not Be Identical

Even with identical documents, tokenization, BM25 parameters, synonym mappings, Vietnamese tokenizers, scoring, permission plugins, and defaults can yield **different rankings**. Migration requires relevance benchmarks and semantic test cases, not just matching document counts.

### 15.2. Java Dependencies and Client Lifecycle

~~~text
Elasticsearch:
  co.elastic.clients:elasticsearch-java:<compatible-version>

OpenSearch:
  org.opensearch.client:opensearch-java:<compatible-version>
~~~

These are dependency coordinate examples, not executed build commands. Pick server-compatible releases, configure transport/JSON mapper/TLS/auth/timeouts, reuse the client across the service lifecycle, and close resources on shutdown. Never create a new client or socket pool per `GET /search`.

## 16. Reindexing from the Source: The Power of a Derived Index

Because a search index is **derived**, it can be rebuilt when `text`/`keyword` mappings are wrong, a new analyzer is needed, a batch of events was missed, shard counts need changing, or you switch engines. **Rebuildability from the source is a key litmus test:** if you cannot rebuild because original data no longer exists, the index has accidentally become the sole store for some information—fix ownership or backup contracts accordingly.

### 16.1. Blue–Green Index Generations

Suppose the read alias currently points `orders-search-read` → `orders-search-v2` and you want to create `orders-search-v3`.

~~~mermaid
flowchart TD
    SOURCE[("MongoDB canonical orders")] --> SNAP["Snapshot scan / backfill"]
    SNAP --> V3[("orders-search-v3")]
    EVENTS["CDC/outbox events since watermark"] --> REPLAY["Replay + version guard"]
    REPLAY --> V3
    V2[("orders-search-v2")] --> ALIAS["orders-search-read alias"]
    V3 -. "After validation, atomic alias swap" .-> ALIAS
    ALIAS --> API["Java Search API"]
~~~

Deployment steps:

1. Create `orders-search-v3` with reviewed **mappings, analyzers, settings, and index templates**; avoid leaving dynamic mapping open to guess every field.
2. Record a reliable source **snapshot/watermark** to bound what events must be replayed.
3. Scan the **authoritative source** in bounded pages/batches; build v3 documents with stable IDs, versions, deletion/retention rules, and exclude deleted records.
4. Concurrently capture new outbox/CDC changes so no gap opens between snapshot start and scan completion.
5. Replay until caught up to the target offset; apply **both updates and deletes**, not only creates.
6. Verify counts per tenant/status, sample IDs/versions, checksums, missing/deleted docs, relevance queries, ACLs, p95/p99 latency, and throughput.
7. Switch the **read alias** atomically with an aliases API add/remove call once the new index is ready.
8. Monitor errors post-cutover; keep v2 around under a rollback plan rather than deleting it immediately.

### 16.2. Why Not Just Call _reindex from the Old Index?

Elasticsearch `_reindex` can **copy documents from an old index to a new one** (given `_source` and compatible target mapping), yet **cannot discover Orders that were never indexed**, fix wrong `sourceVersion` values, or recover data lost from the old index.

When the goal is **rebuild correctness from the source**, read canonical snapshots/event logs. `_reindex` helps in migrations where **the old index is an acceptable valid input**, but does not replace MongoDB reconciliation.

### 16.3. Swapping an Alias Does Not Mean v3 Has Caught Up

~~~http
POST /_aliases
Content-Type: application/json

{
  "actions": [
    {"remove":{"index":"orders-search-v2","alias":"orders-search-read"}},
    {"add":{"index":"orders-search-v3","alias":"orders-search-read"}}
  ]
}
~~~

An alias update atomically switches the **query target** at the metadata level. It does not prove v3 has all documents; backfill, catch-up, and validation must establish that. If the indexer keeps writing only to v2 after the read alias flips to v3, new updates **will be missing**. Coordinate **write aliases, controlled dual-projection, or CDC fan-out** during cutover.

### 16.4. Rollback Also Requires Catch-Up

If v3 receives new events that v2 does not, rolling the read alias back to v2 serves **stale results**. A rollback plan must explain how v2 stays current or catches up, not merely say "flip the alias back." Alias commands are meaningful only after **verifying freshness and invariants** of the target index.

### 16.5. Mapping/Analyzer Changes Usually Require a New Index

For instance, `productNames` was mapped as `keyword` and now needs `text` with a Vietnamese analyzer. Already-built inverted indexes and tokens remain attached to existing documents; not every field type or analyzer change can be applied in-place. **A new index generation + rebuild** enables parallel testing, search quality comparison, and safe rollback.

## 17. Why Snapshot + Change Log Are Needed Instead of Scan-Then-Start-Indexer

Suppose a backfill scans MongoDB for 30 minutes:

~~~text
09:00  Start snapshot scan
09:10  Scan Order O-1024 at version 7
09:12  Source updates Order O-1024 to version 8
09:30  Scan finishes, swap alias to new index
~~~

Without replaying version 8 events emitted since snapshot start, the new index **holds only v7** while MongoDB is at v8. Even a scan that "read every Order" misses **changes occurring during the scan**.

### 17.1. Watermark Protocol

One approach:

1. Capture a reliable **source snapshot/stream offset/watermark** from the source/CDC.
2. Start collecting events from that watermark; ensure retention/resume capacity for the backlog.
3. Scan the source and index versioned snapshots; handle overlapping events with version guards.
4. Replay up to the target offset and verify lag is within SLO.
5. Reconcile/validate and swap the alias; continue consuming after cutover.

**Do not use JVM timestamps as exact stream offsets.** An event can commit after reading a partition while carrying an earlier business timestamp due to clock skew or delay. Use resume tokens, sequences, or transactional watermarks native to MongoDB/outbox/CDC, understanding their snapshot consistency guarantees.

### 17.2. Reindexing Must Have a Resource Budget

- Scan in pages/partitions with resumable checkpoints.
- Limit bulk bytes, in-flight operations, source read rates, and search write throughput.
- Quarantine schema/mapping errors rather than silently dropping documents.
- Track lag, heap, disk I/O, indexing pressure, shard merges, and bulk rejections.
- Prevent rebuild traffic from starving primary search and command paths.

### 17.3. Multi-Source Search Documents Need Clearer Policies

If a search document pulls Order data from MongoDB and product names from another service, an Order-only snapshot **cannot reconstruct the full view at one joint revision**. Options:

- Embed required display fields in owner events/snapshots.
- Consume `ProductRenamed` events and fan out projector updates to affected Orders.
- Track revisions/watermarks per enrichment **component**.
- Fetch secondary data at projection time under an explicitly documented "best available" contract.

When a Product renames while its Order stays unchanged, search documents must still update if users search by the new product name. This is a **projection dependency** requiring explicit ownership, not something an inverted index solves automatically.

## 18. Paginating Results: search_after, PIT, and Snapshot Limits

`from=100000&size=20` is poorly suited for deep pagination: the search engine must track and sort deep windows and enforces configurable result-window limits. Concurrent index updates between pages can also cause duplicates or skipped items.

### 18.1. search_after with Tie-Break Sorting

DSL example:

~~~json
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [{"term": {"tenantId": "T-01"}}],
      "must": [{"match": {"productNames": "java"}}]
    }
  },
  "sort": [
    {"createdAt": {"order": "desc"}},
    {"documentId.keyword": {"order": "asc"}}
  ],
  "search_after": ["2026-11-29T09:00:00Z", "T-01::O-1024"]
}
~~~

This pattern requires `documentId.keyword` or another **unique tie-break field with `doc_values`** within query scope. If the document ID is not stored as a sortable field, sorting directly on `_id` may be inefficient or unsupported depending on engine/version. `search_after` must preserve the **exact sort fields and types** from the last hit without reformatting dates or numbers.

### 18.2. Point-in-Time (PIT) Holds an Index View for Pagination

Elasticsearch and compatible OpenSearch versions support **point-in-time (PIT)** so consecutive `search_after` calls read the same index state briefly. Without PIT, refreshes between pages can shift the result set.

**PIT is not a primary MongoDB snapshot** and does not eliminate projection lag. It reflects the **already-searchable state of the index** when opened, with its own keep-alive, cost, and lifetime. Close/expire PITs via API, cap open PITs, and test behavior across index generation/alias swaps.

### 18.3. Securing Cursors Across Multiple Tenants

An API cursor must not allow clients to tamper with raw PIT IDs, sort values, or `tenantId` to query another tenant. Use signed/opaque handles or server-side storage:

~~~text
Cursor scope = {tenantId, principal/permissions,
                queryHash, sortSpec, indexGeneration,
                pitHandle?, pageSize, issuedAt, expiresAt}
~~~

This is a **logical structure**, not literal wire syntax. Enforce integrity, expiration, and size bounds; never log raw tokens. Cap page counts and total fetched data so long-lived PITs or deep scans cannot exhaust resources.

## 19. Multi-Tenancy, Authorization, and Index Exposure Risks

Because search indexes often store **denormalized data from multiple sources**, they widen the attack surface for leaks. Secure the read, write, reindex, and snapshot paths.

### 19.1. Tenant Filters Are Mandatory but Insufficient Alone

For every Java query, the service must:

1. Authenticate the caller and resolve permitted tenants/resources **at read time**.
2. Inject the tenant filter **from server-side auth context**, never trusting client-supplied `tenantId`.
3. Add role, index, or document-level security supported by your engine/edition/plugins.
4. Return only DTO-allowlisted fields; never serialize raw `_source` containing PII or payment metadata.
5. Re-verify permissions at the **authoritative service** when viewing details or executing commands.

In a shared index, omitting one `tenantId` filter leaks cross-tenant data. Index-per-tenant or cluster-per-tenant models sometimes fit strict isolation requirements, but introduce shard and management overhead—do not assume thousands of separate indexes are free.

### 19.2. Permissions Can Be Revoked Faster Than Projections Update

Suppose an admin revokes Order read access at 10:00, and the search index receives the ACL event at 10:05. If the API relies **solely on stale ACL fields in the index**, the user could read restricted data. For security-sensitive reads, perform **authoritative authorization checks** or apply a more synchronous deny/epoch check per your threat model.

**Eventual search freshness never relaxes security or data-protection requirements.**

### 19.3. Securing Writes and Operations

- Grant indexers a service identity/role limited to designated indexes/write aliases; the Search API typically needs read-only access.
- Enforce TLS, certificate validation, key/secret rotation, and separation of admin privileges for alias swaps and delete-by-query.
- Never log raw payloads or search queries with PII, raw auth tokens, or payment details.
- Audit alias swaps, mapping creation, reindexing, and deletions per policy.
- Index snapshots/backups must follow data retention and erasure policies even though the index is derived.

## 20. Reconciliation: Proving Search Stays Aligned with the Source

Indexer batch ACKs do not prove the entire index is accurate; documents can drop on mapping errors, deletes can be missed, or renames may go unapplied.

### 20.1. Verification Layers

| Layer | Checks | Limitations |
|---|---|---|
| **Pipeline** | Last processed offset, retries, DLQ, lag | Does not prove search document contents are right |
| **Per-document** | `_id`, `sourceVersion`, checksum of projected fields | Requires canonical source for comparison |
| **Aggregate** | Counts by tenant/status/time bucket | Matching counts can still hide mismatched identities |
| **Sampling** | Select IDs from MongoDB and compare against search | Can miss rare bugs |
| **Full reconcile** | Compare source snapshot and index at watermark | Resource-intensive; must control retention/load |
| **Search semantics** | Relevance, synonyms, sort/filter, ACLs | Does not substitute for data consistency |

### 20.2. A Checkpointed Reconciliation Loop

~~~text
Input: authoritative source snapshot + deletion ledger
For each (tenantId, orderId) in bounded pages:
    expected = buildSearchDocument(source)
    current = getSearchDocumentByStableId()
    if missing, stale or checksum mismatch:
        enqueue idempotent repair with sourceVersion

For index-only documents:
    verify source deletion/retention/authorization
    enqueue delete or quarantine according to policy

Persist checkpoint, failures and metrics; retry bounded.
~~~

This is **auditing/repair pseudocode**, not a command to blindly delete production data. When finding index-only documents, distinguish **deleted at source**, **wrong tenant query**, and **source read permission/consistency issues** before deleting.

### 20.3. Same Version with Different Payloads Still Indicates a Bug

If two documents both report `sourceVersion=8` yet differ in `status`, matching version numbers alone does not prove consistency. Compare canonical projection signatures/checksums per **schemaVersion**, normalizing timestamps and list ordering to avoid false positives. On conflict, inspect the authoritative source and event lineage rather than trusting whichever document has a newer `indexedAt`.

## 21. Indexer and Search API Errors: Explicit Taxonomy Instead of Catch-All

Search and indexing fail in distinct ways; never simply do `catch (Exception) { return List.of(); }`.

| Error / State | Possible Cause | Action |
|---|---|---|
| Search returns 0 hits | No matching document **in current index** | `EMPTY_SEARCH`; does not prove Order is absent |
| Search timeout | Heavy query, slow cluster, or network fault | `SEARCH_UNAVAILABLE`/`TIMEOUT`; never fake empty |
| Index version conflict | Stale event, replay, payload conflict | Inspect version/receipt; classify |
| Partial bulk failures | Mapping error, throttling, shard unavailable | Retry transient items individually; quarantine permanent errors |
| Mapping parse error | Type/format mismatch, schema drift | Fix transformer/mapping; route to owned DLQ |
| 429/throttling | Indexing/search overload | Backoff, jitter, reduce in-flight, protect SLO |
| Missing cluster/index/alias | Bad rollout or misconfiguration | Halt and alert; do not retry forever |
| Forbidden/unauthorized | Wrong credentials/role | Never retry as a network error |
| Delete processed yet hit remains | Refresh lag or wrong index generation | Check refresh/aliases/retention |
| Source v8 vs. index v7 | Projection lag, missed event, version conflict | Check offsets, DLQ, reconcile |
| Client timeout after index/delete | Unknown outcome | Verify by ID/version, bounded idempotent retry |

### 21.1. Event-Handling Pseudocode

~~~java
// Logic pattern, not standalone compilable Java.
void handleProjectionEvent(OrderEvent event) {
    validateIdentityAndSchema(event);
    SourceSnapshot snapshot = owner.loadCanonical(event.key());

    if (snapshot.isDeleted()) {
        deleteWithVersionOrDeletionLedger(snapshot);
    } else {
        indexWithStableIdAndVersion(
            project(snapshot), snapshot.sourceVersion()
        );
    }

    verifyOrRecordOutcome(event);
    ackEventOnlyAfterSafeOutcome(event);
}
~~~

In this sketch, `OrderEvent`/`SourceSnapshot` and helper methods are **pseudocode APIs**. The key is the decision chain: identity → canonical snapshot/guard → index/delete → outcome classification → ACK. Never ACK "success" if a mapping error caused an event to be dropped, and never retry permanently invalid events endlessly.

### 21.2. Backpressure and Fallbacks When Search Degrades

Strategy:

- **Slow indexer:** keep events in the broker/outbox with adequate retention, lower poll/prefetch/bulk concurrency, and watch backlog.
- **Slow Search API:** enforce timeouts, circuit breakers, or controlled fail-fast; fall back to the owner only for permitted exact-ID lookups.
- **Broken mapping rollout:** pause the projector for that index generation, quarantine events, and avoid sending invalid documents.
- **Long rebuild backlog:** prioritize real-time events or partition capacity; communicate lag/degraded search per SLO.

Never let workers fire 10,000 retries in a few seconds when the cluster returns 429. Likewise, never fall back to scanning the entire primary source on every search request when Elasticsearch is down, or you risk overloading the **authoritative system**.

## 22. Metrics to Measure from Source Commit to Search Visibility

Measuring only `client.index(...)` latency misses most end-to-end delay. A useful dashboard covers the **full pipeline and index health**.

| Suggested Metric | Purpose |
|---|---|
| `source_to_index_lag_seconds` | Source commit to index ACK for an event |
| `source_to_search_visible_lag_seconds` | Delay until document is searchable, when measurable |
| `outbox_oldest_unprocessed_age_seconds` | Detects lagging relay/consumer |
| `projector_processed_events_total` | Throughput broken down by event type |
| `projector_retry_total` | Distinguishes transient retries vs. version conflicts |
| `projector_dlq_count` | Permanent errors requiring action |
| `bulk_item_errors_total` | Partial bulk failures |
| `search_document_version_gap` | Version delta vs. source via sampling/aggregates |
| `search_missing_documents_sampled` | Missing index docs found by reconciliation |
| `search_orphan_documents_sampled` | Index-only docs found by reconciliation |
| `search_request_p95/p99` | Query latency by query shape |
| `search_timeout_total` | Distinguishes timeouts from empty results |
| `search_refresh_wait_seconds` | Cost of waiting on refresh where enabled |
| `search_unauthorized_query_total` | Detects permission bugs or suspicious inputs |
| `reindex_catchup_lag_seconds` | How far v3 lags behind source before cutover |
| `delete_event_sla_breaches_total` | Deletions exceeding latency limits |

These are **application-defined metric names**, not guaranteed built-in metrics from Elasticsearch/OpenSearch. Some metrics like "search visible" require synthetic probes or bounded sampling; **index ACK time does not automatically equal visibility time**.

### 22.1. Separate Query Shapes and Avoid High-Cardinality Labels

Tag metrics with `query_type=product_keyword`, `tenant_tier=large`, `result=success/timeout` instead of turning every `orderId`, email, `customerId`, or raw search string into a Prometheus label. Use trace/correlation IDs, sampling, and redacted logs when debugging individual documents.

### 22.2. A Pragmatic "Freshness SLO"

~~~text
Goal: p99 (source commit -> searchable) < chosen threshold
Report:
  outbox relay lag
  broker pending age
  indexer processing latency
  search engine refresh visibility latency
  DLQ size and oldest unhandled event
  reconcile missing/stale/deleted docs
  projection correctness incidents
~~~

Choose thresholds from product needs and real measurements rather than inventing a universal 100 ms or 5 s SLA for every cluster. Remember that **sampled p99 latency** can hide documents that never get indexed at all; measuring successful latencies alone is insufficient.

## 23. Runbook: "Order Saved, Yet Search Cannot Find It"

~~~mermaid
flowchart TD
    A["User cannot find Order O-1024"] --> B{"Did MongoDB owner commit?"}
    B -- "No" --> C["Fix source error/latency; do not patch search first"]
    B -- "Yes" --> D{"Outbox event exists and relayed?"}
    D -- "No" --> E["Check transaction, CDC resume, relay lag"]
    D -- "Yes" --> F{"Indexer processed and safely ACKed?"}
    F -- "No" --> G["Check queue, DLQ, mapping, bulk per-item errors"]
    F -- "Yes" --> H{"Document ID / sourceVersion correct?"}
    H -- "No" --> I["Reconcile key/version/replay/delete"]
    H -- "Yes" --> J{"Search alias/mapping/refresh/query/ACL correct?"}
    J -- "No" --> K["Check index generation, refresh, analyzer, filters"]
    J -- "Yes" --> L["Verify domain eligibility requirements"]
~~~

**Investigation sequence:**

1. Using `tenantId/orderId`, verify state in the **owner service**, not search.
2. Check `eventId`, `aggregateVersion`, outbox commit, and relay offset.
3. Verify whether the consumer received the event, or hit bulk per-item errors, DLQ, or pending retries.
4. Inspect the stable `_id` and `sourceVersion` in the write index/alias, checking for wrong index generations.
5. If the index holds the new document yet `_search` misses it, inspect **refresh visibility, mappings, analyzers, filters, auth, and sorting**.
6. If present in the old index but missing in v3, inspect **rebuild watermarks, catch-up, and deletes**.
7. Fix via idempotent logged pipelines/reconciliation rather than ad-hoc manual indexing that leaves the root cause broken.

### 23.1. Do Not Use "Sleep 2 Seconds and Retry" as a Core Contract

~~~java
// ANTI-PATTERN.
source.save(order);
Thread.sleep(2000);
return search.search(order.getProductName());
~~~

A fixed `sleep` both increases latency and **provides no guarantee** that the indexer and refresh ran; whenever backlog exceeds 2 seconds, reads are still stale. When workflows must wait on a projection, use **authoritative progress tracking with bounded timeouts**; when current Order state is needed immediately, read from the owner.

## 24. Integration Testing and Distributed Fault Testing

### 24.1. What Unit Tests Can Prove

- `OrderSearchDocument` includes only whitelisted fields and a stable `_id`.
- `sourceVersion` is preserved without substituting `indexedAt`.
- Mappers/normalizers build tenant-scoped queries and distinguish `text` vs. `keyword`.
- The projector classifies replays, stale events, and unknown outcomes.
- Ports distinguish `EMPTY_SEARCH`, `SEARCH_UNAVAILABLE`, and `STALE_PROJECTION`.

Unit tests **cannot prove** NRT refresh behavior, transactional outbox delivery, real Elasticsearch/OpenSearch mappings, or partial bulk errors on a real cluster.

### 24.2. Integration Test Matrix

| Case | What Must Be Proven |
|---|---|
| Source commits while indexer paused | Command succeeds; search may temporarily lag |
| Index event v8 then v7 | Status does not regress |
| Event v8 delivered twice | Single document at stable ID; no duplicate side effects |
| Same v8 with different payload | Classified as conflict/reconcile |
| Index response ACK lost | Write is not assumed definitely failed |
| MongoDB transaction aborts | No ghost search document created |
| Broker redelivers after crash pre-ACK | Indexer handles idempotently |
| Event DELETE v9 then late v8 | Document does not resurrect |
| Delete beyond tombstone retention | Ledger/reconciliation still protects |
| Source privacy deletion | Search, aliases, generations, and restores do not re-expose |
| Bulk 100 items, 3 failures | Retry only eligible 3 items; do not ACK whole batch |
| Mapping changes String → Number | Quarantined and migrated, not silently cast |
| Search right after index ACK pre-refresh | May not appear yet; contract honored |
| `refresh=wait_for` | Waits on this request's refresh; does not fix outbox lag |
| Query missing tenant filter | Test fails / security policy blocks cross-tenant access |
| Permission revoked before index updates | API does not leak PII thanks to owner/deny check |
| Backfill during live updates | No lost events between snapshot and CDC |
| Blue–green alias swap | Queries flip v2→v3 and indexer keeps writing correctly |
| Rollback when v2 lags behind v3 | Does not blindly assume v2 is fresh |
| PIT/`search_after` | No duplicates/gaps from missing tie-breakers in test set |
| Search cluster outage | Source commands keep running; search fails explicitly |
| Source→index reconciliation | Detects missing, stale, and orphan docs |

### 24.3. Testing with Realistic Data and Compatible Versions

In Java, run integration tests against the deployed Elasticsearch/OpenSearch version, real mappings, index aliases, and analyzers. A **single-node test with 10 records** fails to exercise shards, replication, bulk throttling, failover, parallel consumers, or refresh lag under load.

In QA:

1. Seed datasets with Vietnamese Unicode, multiple tenants, duplicate IDs, and colliding timestamps.
2. Inject controlled consumer redeliveries and out-of-order events.
3. Pause and restart the indexer, broker, and cluster.
4. Run synthetic updates/deletes to verify zero resurrection.
5. Compare results against MongoDB canonical snapshots using watermarks.
6. Measure p95/p99 freshness and permanent error counts, not only peak throughput.

Never run `DELETE index`, `delete-by-query`, destructive bulk jobs, or network chaos on production without explicit authorization and strict blast-radius limits.

## 25. Hands-On Exercises: Order Search and the Source of Truth

**Context:** Java Order Service stores Orders in MongoDB, uses Redis for caching, Cassandra for timelines, Neo4j for relationship graphs, and Elasticsearch/OpenSearch as a full-text index. Users search orders by product/customer name and filter by status/date. Outbox events can arrive multiple times, out of order, and the indexer occasionally lags.

### Exercise A — Identifying Ownership

An Order `O-1024` payment succeeds in MongoDB. The Search API still shows `O-1024` as `PENDING`. Developers propose:

1. "Write `status=PAID` directly into search and treat the order as fixed."
2. "Roll back MongoDB because Elasticsearch doesn't show PAID yet."
3. "Read current status from the Order owner, let the indexer catch up, and publish a freshness contract."

**Task:** pick the right option, explain authoritative ownership, transactions, read-your-writes, and when the Search API may return eventual results. Design the API response when the search backend is unavailable while the Order owner remains healthy.

### Exercise B — Mapping Source → Index

Diagram `Order Service → MongoDB transaction + outbox → relay → broker → indexer → search index`. Specify:

- Where are events created and when may they be published?
- When does the consumer ACK?
- What happens if it crashes after Elasticsearch commits but before ACK?
- If MongoDB rolls back, may the index hold the new document?
- How does a Product rename affect indexed Orders?

### Exercise C — Out-of-Order Events and Version Conflicts

Events for the same Order:

~~~json
[
  {"eventId":"e8","tenantId":"T-01","orderId":"O-42","sourceVersion":8,"status":"PAID"},
  {"eventId":"e7","tenantId":"T-01","orderId":"O-42","sourceVersion":7,"status":"PENDING"},
  {"eventId":"e8","tenantId":"T-01","orderId":"O-42","sourceVersion":8,"status":"PAID"}
]
~~~

**Tasks:**

1. Compute the deterministic document ID.
2. Apply `version_type=external` and classify each outcome.
3. Why can a replay of `e8` return 409 even when the document is correct?
4. If the third `e8` event carries `CANCELLED` instead of `PAID`, should it be ignored as a duplicate?
5. Compare strict `external` vs. `external_gte`, noting data-loss risks.

### Exercise D — DELETE Followed by Document Resurrection

The source deletes an Order at v9. The indexer processes DELETE v9, then later receives UPSERT v8.

**Task:** explain why relying on search delete tombstones/version metadata alone is risky long-term; design a deletion ledger or authoritative snapshot check, retention policy, and safeguards so reindexing does not re-expose deleted data.

### Exercise E — Partial Bulk Indexing Failures

A bulk request has 100 actions; HTTP succeeds, yet the response reports 2 mapping errors, 1 throttle, and 3 version conflicts.

**Tasks:**

- May the entire batch be ACKed?
- Which items should be retried with backoff, which routed to DLQ/repair, and which verified for version/payload?
- How do you prevent retry amplification while the search cluster is throttled?
- If the broker cannot ACK individual items within one batch message, how should event/commit units be structured?

### Exercise F — Reindexing with a Vietnamese Analyzer

Search index v2 stores `productNames` as `keyword`; v3 must support accented/unaccented search and synonyms.

**Task:** design and test mappings/analyzers, create v3, snapshot MongoDB, run CDC catch-up, validate, swap aliases, and plan rollback. Explain why running `_reindex` from v2 alone **cannot recover data missing from v2**.

### Exercise G — When Users Create an Order and Search Immediately

The UI wants newly created Orders visible immediately while search may lag.

**Task:** propose at least two UI paths: a **source-backed detail view** and **eventual full-text search**. When waiting on the index, distinguish `refresh=wait_for` from outbox/CDC progress; design deadlines and fallbacks so command paths never block indefinitely.

### Exercise H — Queries and Authorization

An index holds data for tenants T-01 and T-02. A client calls `GET /search?tenantId=T-02&q=java`, while their JWT allows only T-01.

**Task:** identify where the tenant filter must come from, index permissions and DTO whitelisting, PII leakage risks when revocation outpaces index lag, and when the owner service must be queried before returning details.

### Exercise I — PIT and Cursors

A UI pages through 200,000 hits ordered by `createdAt DESC` while new Orders are continuously indexed.

**Task:** explain why deep offset pagination breaks, use `search_after`, tie-breakers, PIT, and expiring cursors. Clarify why PIT **does not prove** all MongoDB changes are included.

### Exercise J — Java Ports and Adapters

Design `OrderSearchPort` for queries and `OrderSearchProjectorPort` for index/delete operations. May the domain layer import `ElasticsearchClient`? If migrating to OpenSearch, which classes change? Write a test simulating `SEARCH_TIMEOUT` and assert the controller does not return an empty list masquerading as success.

### Reference Solutions

| Exercise | Key Takeaways |
|---|---|
| A | MongoDB Order owner decides state; search is only a lagging read model |
| B | Commit source + outbox atomically; delivery can repeat; consumer must be idempotent with safe ACK policy |
| C | Stable `_id`, strict external version; 409 can be stale/replay; same version with differing payload is a conflict |
| D | Requires deletion ledger/source tombstone; never depend solely on short-lived search tombstones against old replays |
| E | Per-item bulk handling; retry transient items, quarantine validation errors, inspect conflicts; never blindly ACK batch |
| F | Blue–green v3 from source, CDC catch-up, verify relevance & ACLs; conditional alias swap |
| G | Owner reads for read-your-writes; `refresh=wait_for` does not advance the outbox |
| H | Derive tenant from server-side principal; check detailed permissions at owner when required |
| I | PIT/`search_after` stabilizes pagination over index state, not a MongoDB snapshot |
| J | Domain knows only ports/DTOs/outcomes; Elasticsearch/OpenSearch adapters are swappable structurally, though relevance needs testing |

## 26. Decision Matrix: Which Store Answers Which Question?

| Question / Task | Where to Ask First | Index Needed? |
|---|---|---|
| "Has this payment completed?" | Authoritative Order/Payment owner | Never use search as decision authority |
| "Find all orders with products matching 'java'" | Elasticsearch/OpenSearch | **Yes**, for full-text/relevance |
| "Look up Order O-1024 by exact ID needing fresh data" | Order owner | Not necessarily |
| "Last 20 events for an Order" | Cassandra timeline (if designed read model) | Unrelated to full-text |
| "Which customers bought related products?" | Neo4j graph projection | Search may assist finding names first |
| "Fast temporary status read" | Redis cache, falling back to owner | Search is not a cache replacement |
| "Create/update Order" | Command owner + transaction | Indexer runs post-commit |
| "Index is missing a day of data" | Outbox/source snapshot + reconcile/reindex | Index is the artifact repaired/rebuilt |
| "Erase personal data from every copy" | Owner coordinating deletion policy + projections | Search must execute and prove deletion |
| "Find highest-relevance matches" | Search engine with tested analyzer/scoring | Yes, though ranking is not business truth |

**Principle:** pick stores based on **query shape and consistency requirements**, not by routing every question to a single store simply because it holds a copy of the data.

## 27. Production Design and Review Checklist

1. **Owner:** is it documented which system owns create/update/delete for each aggregate?
2. **Derivation:** can the search index be rebuilt from reliable sources if completely lost?
3. **Field selection:** are only search-needed fields indexed, excluding unnecessary secrets/PII?
4. **Query inventory:** are full-text/filter/sort/facet/pagination patterns defined with SLOs and tenant scope?
5. **Document identity:** is `_id` stable per tenant+aggregate, collision-free, and invariant across retries?
6. **Version:** does each document carry owner-issued `aggregateVersion`/`sourceVersion`, distinct from `indexedAt` and search's internal `_version`?
7. **Event contract:** are `eventId`, `aggregateId`, `eventType`, `schemaVersion`, timestamps, and identity explicitly specified?
8. **Outbox:** are source commit + outbox atomic on the owner, and does CDC support resume/checkpoints?
9. **At-least-once:** do consumers handle replays/redeliveries without duplicating records or side effects?
10. **Out-of-order:** is v7 prevented from overwriting v8, even across concurrent workers?
11. **Version conflicts:** are stale events, identical-payload replays, and same-version payload conflicts distinguished?
12. **Delete:** are deletes, tombstone lifetimes, old replays, and verifiable privacy deletions handled?
13. **NRT:** are index ACKs, refresh visibility, and total source→search lag clearly separated?
14. **Strong reads:** are critical details and commands verified at the owner rather than relying solely on search?
15. **API contract:** are empty search results prevented from being interpreted as source non-existence?
16. **Availability:** do search outages avoid rolling back source transactions or scanning the entire owner under load?
17. **Bulk:** are per-item errors inspected, with backoff retries and an owned DLQ?
18. **Capacity:** are batches, in-flight requests, queues, and timeouts bounded to prevent retry storms?
19. **Java boundary:** does the domain depend only on search ports/DTOs while engine SDKs stay in infrastructure?
20. **Client compatibility:** do Java client versions match the cluster, with proper TLS/auth/transport/mapper lifecycles?
21. **Index schema:** are mappings, analyzers, settings, and templates versioned and tested for Vietnamese relevance?
22. **Reindex:** does migration use snapshot/watermark + CDC catch-up rather than blindly copying from a potentially flawed old index?
23. **Aliases:** are read/write aliases, atomic swaps, rollback/catch-up, and writer routing designed?
24. **Pagination:** are `search_after`/PIT/cursors bound to query, tenant, sort, lifetime, and index generation?
25. **Authorization:** are server-side tenant auth, document/field security, revocation propagation, and detail owner checks enforced?
26. **Retention:** do search indexes, snapshots, logs, DLQs, and reindexes avoid re-exposing deleted data?
27. **Reconciliation:** are source snapshots compared to the index by IDs, versions, checksums, and orphan/delete checks?
28. **Observability:** are source→search visibility, lag, retries, DLQs, bulk errors, p95/p99, and missing docs tracked?
29. **Testing:** have replays, out-of-order delivery, missing events, partial bulk failures, alias cutover, and failovers been tested?
30. **Rollout:** are migration steps, capacity, rollback, owner review, and staleness alerts established?

## 28. Key Takeaways

**The source of truth** is the authority deciding business state and invariants. **A derived index** is a query-optimized projection that may **lag, miss data, require rebuilding, or change mappings**. Even a search document holding every display field **never automatically becomes authoritative data**.

In Java, process commands at the owner and use **transactional outbox/CDC** to build search projections post-commit. Combine **stable document IDs, `sourceVersion`, replay/out-of-order handling, deletion ledgers, per-item bulk error handling, bounded retries, and reconciliation**. Search APIs must advertise eventual consistency, separate `EMPTY_SEARCH` from `SEARCH_UNAVAILABLE`, and never treat `_search` misses as proof an Order does not exist.

When mappings or analyzers change, **build a new index generation from the source**, sync CDC until caught up, verify, and swap aliases under control. Use PIT and `search_after` for pagination, remembering **PIT is not a primary-source snapshot**. Access permissions, personal data erasure, and business decisions must always be enforced by their authoritative owners.

A reliable polyglot NoSQL system does not try to make every piece of data appear everywhere instantaneously. It **defines who owns truth, how projections stay updated, what lag is acceptable, and how discrepancies are detected and repaired**.

### Official References

- [Elastic — Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java)
- [Elastic — Indexing single documents with Java](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/indexing)
- [Elastic — Searching for documents with Java](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/searching)
- [Elastic — Index API and external versioning](https://www.elastic.co/docs/api/elasticsearch/operation/operation-index)
- [Elastic — Refresh parameter and search visibility](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter)
- [Elastic — Aliases](https://www.elastic.co/docs/manage-data/data-store/aliases)
- [Elastic — Reindex documents](https://www.elastic.co/docs/api/elasticsearch/operation/operation-reindex)
- [OpenSearch — Java Client](https://docs.opensearch.org/latest/clients/java/)
- [OpenSearch — Bulk API](https://docs.opensearch.org/latest/api-reference/document-apis/bulk/)
- [OpenSearch — Index document and refresh/versioning](https://docs.opensearch.org/latest/api-reference/document-apis/index-document/)
