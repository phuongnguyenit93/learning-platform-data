# Building Derived Search Indexes and Rebuildability

A derived search index is a representation built from business data to answer a set of search queries. It may omit unneeded fields, normalize text, and combine fields for display. Because index data is a copy, the design must answer two questions: how does the copy stay caught up with the source, and how do we rebuild it after data loss or indexing changes?

This lab uses a Java application managing a product catalog. MongoDB holds authoritative source data; another MongoDB collection serves as the derived search index. Redis can cache search results. Cassandra or Neo4j participate only if additional access patterns exist; they are not required for this search flow.

Using MongoDB for both source and projection keeps focus on synchronization and rebuild protocols rather than introducing another search engine into lab scope. Source and projection still keep separate data boundaries, versions, indexes, and lifecycles. You can swap the search adapter later if query needs outgrow this option.

## 1. Distinguishing Three Concepts Often Lumped Together as "Indexes"

| Concept | Example | Who maintains it? | Where does it recover from if lost? |
|---|---|---|---|
| Database index | B-tree on `tenantId, status, priceMinor` | Database engine updates alongside matching writes | From the underlying collection or table |
| Search projection | `product_search_g2` holding normalized text and search fields | Application or consumer built from source | From source state and change stream |
| Search result cache | Redis key storing product ID list for a query | Application caching layer | Re-running the query against the projection |

A derived collection still requires its own physical indexes. Rebuilding a text index on the derived collection does not restore lost documents inside that collection. Conversely, restoring documents while forgetting to build indexes preserves data while causing severe latency spikes.

Rebuildability encompasses data, transformations, index definitions, read routing, and sync checkpoints. A copy without a tested recovery procedure does not qualify as rebuildable.

## 2. Lock Down the Search Contract Before Indexing

Lab contract:

- Each query belongs to exactly one `tenantId` and one `locale`.
- Search returns only products currently permitted for public catalog visibility.
- Match terms in normalized name and description; return up to 20 candidates ranked by relevance score.
- The baseline version supports only page one. Do not promise deep pagination or stable result snapshots across requests.
- Tolerate search update lag within a threshold chosen and measured by the lab team.
- Final prices, stock, and transaction permissions are always re-verified at the authoritative business source.

The limit of 20 is a lab product bound. Teams should set load and latency targets, state test assumptions clearly, and measure against appropriately skewed data.

### Vietnamese Search Requires an Explicit Contract

MongoDB text indexes do not automatically form a full Vietnamese search engine. Here, set the analyzer language to `none` and define normalization rules explicitly. Do not promise semantic Vietnamese tokenization, typo correction, fuzzy matching, autocomplete, or user intent inference.

Sample lab normalization rules:

1. Normalize Unicode to one agreed canonical form.
2. Lowercase deterministically.
3. If the contract requires accent-insensitive search, strip combining diacritics after decomposition and map `đ` to `d` explicitly.
4. Normalize whitespace; bound input length and total indexed text size.
5. Apply the exact same normalizer version to source text and query strings.

Stripping diacritics can collapse distinct words into collisions. This is a precision tradeoff that must be evaluated against sample queries, not an unconditionally beneficial optimization. Display names keep original source text; normalized text serves queries only.

If users are only allowed plain words, the adapter must validate or interpret input strictly per that contract. Never accidentally expose the storage engine's search syntax operators as unintended product features.

## 3. Source Data and Projection Structure

Assume product IDs are globally unique and immutable throughout product lifetimes. Even with unique IDs, every business query must enforce tenant and caller authorization.

A source document looks like:

```json
{
  "_id": "p-101",
  "tenantId": "shop-a",
  "locale": "vi",
  "name": "Bàn phím cơ K1",
  "description": "Bàn phím nhỏ gọn kết nối Bluetooth",
  "categoryId": "keyboard",
  "status": "ACTIVE",
  "currency": "VND",
  "priceMinor": 1250000,
  "version": 42,
  "deleted": false
}
```

The projection stores only fields needed for searching or verifying sync:

```json
{
  "_id": "p-101",
  "tenantId": "shop-a",
  "locale": "vi",
  "categoryId": "keyboard",
  "searchText": "ban phim co k1 ban phim nho gon ket noi bluetooth",
  "displayName": "Bàn phím cơ K1",
  "isDeleted": false,
  "sourceVersion": 42,
  "projectionSchemaVersion": 2,
  "sourceFingerprint": "fingerprint-of-canonical-source-snapshot"
}
```

`version` on the source increments on relevant product changes. `sourceVersion` records which source version has been applied to the projection. `projectionSchemaVersion` tracks the transformation specification version; never use it in place of `sourceVersion`.

Here, unpublished products project into a non-searchable state. Never copy personal data or unnecessary internal attributes into `searchText`. Fields omitted from the UI can still leak through search results, logs, or APIs if embedded in the projection.

### Projection Functions Must Be Deterministic

Think of the transformation as:

```text
projection = project(sourceSnapshot, projectionSpecification)
```

Identical snapshot and identical specification must yield identical business output. Never call external services or use current wall-clock time to alter searchable content inside this function.

If processing timestamps are needed for observability, store them in separate metadata excluded from content checksums. If a projection combines price, inventory, or popularity from multiple sources, track each dependency's version explicitly. A product's `sourceVersion` does not prove data from every other source is current.

## 4. Creating Scoped Indexes and Queries

Each index generation gets its own collection, such as `product_search_g1` and `product_search_g2`. The new collection is created with required indexes before switching read traffic.

```javascript
db.product_search_g2.createIndex(
  {
    tenantId: 1,
    locale: 1,
    searchText: "text"
  },
  {
    name: "tenant_locale_search_text",
    default_language: "none"
  }
)
```

With this compound text index, queries must supply equality conditions on all prefix fields before the text field. Thus tenant and locale are mandatory inputs to the query adapter.

```javascript
db.product_search_g2.find(
  {
    tenantId: "shop-a",
    locale: "vi",
    isDeleted: false,
    $text: {
      $search: "ban phim",
      $language: "none"
    }
  },
  {
    _id: 1,
    sourceVersion: 1,
    score: { $meta: "textScore" }
  }
)
.sort({ score: { $meta: "textScore" }, _id: 1 })
.limit(20)
```

This illustrative query returns candidate IDs. The service layer fetches display data from the source, re-verifies visibility and permissions, and then returns results to the user. If stale candidates are filtered out, bounded over-fetching is acceptable while capping total queries and inspected candidates.

Relevance scores are not a correctness guarantee. Normalization rules, description length, and corpus shifts alter rankings. Evaluate search quality with benchmark query sets and expected product lists.

MongoDB allows at most one text index per collection. Adding extra searchable fields or altering weights must fit within that constraint. Do not turn this example into a promise of arbitrary filters and ranking rules. When requirements evolve, inspect execution plans and re-evaluate the adapter.

## 5. Writing Source and Update Intent in the Same Transaction

The following pattern leaves a failure window:

```text
1. Save product to MongoDB.
2. Send update to search index.
```

If the process crashes between steps, the source changed yet the index never heard about it. Reordering fails too: the index may receive changes whose source transaction never committed.

In the outbox approach, the source transaction performs:

1. Verify expected version and edit permissions on the product.
2. Update the product and increment its version.
3. Insert an outbox event holding a complete snapshot sufficient for search projection.
4. Commit with matching durability settings.

A relay publishes outbox events onto a replayable stream. The relay marks events published only after broker acknowledgment. If acknowledgment is lost or the relay crashes before marking, events may be redelivered. Consumers must handle duplicates safely.

```json
{
  "eventId": "evt-p101-42",
  "eventType": "ProductSearchSourceChanged",
  "schemaVersion": 1,
  "aggregateId": "p-101",
  "aggregateVersion": 42,
  "tenantId": "shop-a",
  "payload": {
    "locale": "vi",
    "name": "Bàn phím cơ K1",
    "description": "Bàn phím nhỏ gọn kết nối Bluetooth",
    "categoryId": "keyboard",
    "status": "ACTIVE",
    "deleted": false
  }
}
```

Full snapshots allow projections to apply version 42 even if version 41 has not arrived. If events only carried deltas like "rename" or "add attribute", this rule would break: consumers would need strict ordering, gap detection, or source snapshot fallbacks.

`eventId` identifies an event emission; `aggregateVersion` orders versions within the same product. Timestamps cannot replace these two fields. Distinct products have independent counters, so never compare product A's version 42 with product B's version 9 as a global order.

Change data capture (CDC) can also supply change streams. When using CDC, still define event formats, how full snapshots are assembled, resume-token/oplog retention windows, and recovery if resume points expire. Having CDC does not mean infinite replay history.

## 6. Applying Events via Atomic Version Conditions

Per-product rule:

```text
incomingVersion > storedVersion  -> replace projection with new snapshot
incomingVersion = storedVersion  -> ignore identical duplicate
incomingVersion < storedVersion  -> ignore stale event
```

Read-then-write across two operations is unsafe when multiple consumers run concurrently. Two threads could both read version 40, and then version 42 writes before version 41. Use an atomic conditional update or equivalent crash-safe per-aggregate serialization.

In MongoDB, an aggregation-pipeline update keyed by `_id` can replace the entire document only if the incoming version is newer. Illustrative shell snippet:

```javascript
const incoming = {
  _id: "p-101",
  tenantId: "shop-a",
  locale: "vi",
  categoryId: "keyboard",
  searchText: "ban phim co k1 ban phim nho gon ket noi bluetooth",
  displayName: "Bàn phím cơ K1",
  isDeleted: false,
  sourceVersion: NumberLong("42"),
  projectionSchemaVersion: 2,
  sourceFingerprint: "fingerprint-42"
};

db.product_search_g2.updateOne(
  { _id: incoming._id },
  [
    {
      $replaceWith: {
        $cond: [
          {
            $gt: [
              { $literal: incoming.sourceVersion },
              { $ifNull: ["$sourceVersion", NumberLong("-1")] }
            ]
          },
          { $literal: incoming },
          "$$ROOT"
        ]
      }
    }
  ],
  { upsert: true }
);
```

`$literal` prevents input data from being evaluated as aggregation expressions. The replacement snapshot's `_id` must match the target key; validate tenant and identity contracts before calling the adapter. Source and projection must store versions in integer types wide enough to prevent precision loss across JSON or other languages.

If two concurrent upserts for a non-existent ID collide on unique `_id`, the adapter catches that specific error and retries the conditional update. Never treat every duplicate-key error as success without knowing which constraint failed.

Two snapshots with the same `sourceVersion` but different fingerprints signal a contract or data bug requiring alerting and investigation. Never silently pick the later arrival. Within each generation, projection rules and schemas stay fixed; to change normalizers, build a new generation rather than waiting for product versions to bump old documents.

## 7. Deleting Products Without Resurrecting Stale Data

Suppose consumer arrival order is:

```text
v42: active product
v44: deleted
v43: name edited, arrives late
```

If handling v44 physically deletes the search document, v43 can upsert the product back because no stored version remains to compare against. The deleted product reappears in search.

One solution keeps a minimal tombstone in the projection:

```json
{
  "_id": "p-101",
  "tenantId": "shop-a",
  "isDeleted": true,
  "sourceVersion": 44,
  "projectionSchemaVersion": 2,
  "sourceFingerprint": "fingerprint-44"
}
```

Full-document replacement strips old text fields while preserving version 44 and blocking v43. In this lab, the source also uses soft deletes with monotonically increasing versions; never reuse product IDs or purge tombstones during testing.

In production, tombstone retention must span supported replay, delay, and recovery windows. Purging tombstones while events older than them remain replayable reopens zombie resurrection risks. When full version history is not retained, build a clean new index generation rather than replaying arbitrary old events into the live generation.

Tombstones hold only minimal technical fields. Removing an item from search results does not delete copies in caches, event logs, backups, or PII metadata. When deletions span multiple stores, maintain an explicit inventory and completion proof across all copies.

## 8. Checkpoints Mark Applied Work, Not Merely Received Work

A minimal consumer follows:

```text
receive record
  -> validate schema and identity
  -> transform per generation specification
  -> write projection conditionally by version
  -> confirm applied or safely skipped
  -> advance checkpoint
```

Advancing the checkpoint before writing the projection lets crashes between them silently lose updates on restart. Writing the projection before saving checkpoints can cause replay on crash; atomic versioned updates make replay safe.

Checkpoints belong to each generation's consumer independently. Never use `g1`'s checkpoint to claim `g2` has caught up. In partitioned streams, sync progress is a per-partition offset vector, not necessarily a single global number.

When processing concurrently within one partition, advance only to the contiguous watermark where all preceding offsets finished. For example, if offset 103 succeeded while 102 failed, the checkpoint must not jump past 102 merely by taking the highest completed offset.

### Failed Events Must Never Masquerade as Complete

Malformed messages can be routed to a quarantine/dead-letter area for inspection. However, skipping them does not prove the projection is complete. Generation status must track unresolved errors and block traffic cutover if errors affect search completeness.

With batch writes, inspect per-item outcomes and handle partial failures. Partial success across some products does not allow advancing the whole batch checkpoint. Bound in-flight work so target store slowdowns do not exhaust Java memory or internal queues.

## 9. Rebuilding a New Generation While Source Data Mutates

Never wipe the active serving collection and rebuild in place. Users will observe incomplete results or mixed projection versions. Building an independent generation allows full verification before switching traffic.

```mermaid
flowchart LR
    S[(MongoDB: source products)] --> E[Outbox and replayable stream]
    E --> C1[Consumer g1]
    E --> C2[Consumer g2]
    S --> B[Baseline scan by immutable key]
    B --> I2[(product_search_g2)]
    C1 --> I1[(product_search_g1)]
    C2 --> I2
    R[Active route] --> I1
    V[Verify and catch up] --> R
```

### 9.1. Conditions for Correctness

- The source can be scanned completely along an immutable key like `_id`, with cursor pagination that cannot skip items modified in other fields.
- Source snapshots include matching `sourceVersion` and all fields required for projection.
- Every relevant change reliably produces an event.
- The stream retains changes from bootstrap start until `g2` catches up.
- Events and baseline scans share the exact same versioned apply rule.
- Deletion markers survive long enough to stop older events from resurrecting deleted items.

This lab scans soft-deleted products too rather than filtering baseline scans to `ACTIVE` only. Use an appropriate source read configuration, such as majority-committed reads on primary; document exact settings and supported scope. Scanning along a mutating field like `updatedAt` lets documents jump across cursors and be missed.

### 9.2. Bootstrap Sequence

1. Allocate generation ID, empty collection, indexes, and metadata for `g2`. Freeze its specification, normalizer version, and supported event schemas.
2. Record stream watermark `H0` before scanning starts. For partitioned streams, store the full offset vector and ensure retention covers it.
3. Start `g2`'s dedicated consumer from `H0`, or ensure retention preserves events from `H0` for replay post-scan. Never pick scan-end time as the stream start point.
4. Scan the entire source by immutable key, transforming each snapshot through the same projector and `applyIfNewer`.
5. Keep consuming the stream until `g2` passes a verification watermark and end-to-end lag sits within contract.
6. Reconcile data, evaluate query quality, and verify zero unresolved errors.
7. Only after passing checks, switch the route to `g2`.

Baseline items and stream events may interleave. If baseline v42 arrives after event v43, version checks keep v43. If baseline v44 arrives before an older v43 sitting in the relay backlog, v43 is safely skipped.

The scan reads different products at slightly different instants; it is not a single global snapshot. Convergence relies on combining a complete baseline scan with continuous stream updates. If those guarantees cannot be met, use a consistent point-in-time snapshot paired with matching log watermarks or a scheduled write-pause window.

### 9.3. Distinguishing Broker Catch-Up from Source Catch-Up

A consumer reaching the current end of the stream does not mean the source outbox is drained. Measure each stage separately:

```text
source commit -> relay publish -> consumer apply -> query visibility
```

When comparing two generations, pick a shared stream watermark `Hcheck` and verify both crossed it. Also inspect outbox unpublished backlog/age. The system may continue accepting new writes past `Hcheck`; the staleness contract must reflect that reality.

If stream retention expires before the new consumer catches up, never continue and mark it complete. Abort that bootstrap or restart from source with protected retention. Compare rebuild duration against retention windows during capacity planning.

## 10. Reconciliation and Read Route Switching

### 10.1. Document Counts Alone Are Not Enough

Two datasets can match in count while differing in IDs, versions, or deletion states. Reconciliation suites should check:

| Check | What it catches |
|---|---|
| Counts by tenant, locale, and status | Missing large segments or scope drift |
| Compare IDs and `sourceVersion` across key ranges | Missing products, lagging projections, or lost tombstones |
| Fingerprints of normalized projected content | Broken transform logic or search fields |
| Fixed business query suite | Degraded search relevance despite complete content |
| Cross-tenant and unpublished queries | Isolation leaks and visibility filter bugs |
| Unresolved errors, checkpoints, outbox age | Unaddressed sync gaps |

On live writable systems, source and projection can shift between two reconciliation reads. When versions differ, retry or mark as transient skew rather than immediately declaring corruption. Reconcile against a shared watermark snapshot, or re-check changed IDs by range.

Checksums must fix field order, string encoding, and normalization rules. Exclude `processedAt` from content checksums. Matching counts and checksums still do not replace evaluating search query relevance.

### 10.2. Routes Are Versioned Pointers

Example route metadata:

```json
{
  "_id": "catalog-search-vi",
  "activeGeneration": "g1",
  "querySchemaVersion": 2,
  "routeVersion": 17
}
```

Switch routes via conditional updates on expected generation and route version. If another operator already switched routes, the later update catches the conflict.

```javascript
db.search_routes.updateOne(
  {
    _id: "catalog-search-vi",
    activeGeneration: "g1",
    routeVersion: 17
  },
  {
    $set: { activeGeneration: "g2" },
    $inc: { routeVersion: 1 }
  }
)
```

Verify matched count equals 1. Generation names come from an application-controlled registry, never concatenated from user-supplied parameters.

Each request reads the route once and keeps that generation consistent across candidate lookup and result assembly. If applications cache routes, some requests keep hitting `g1` until cache expiry. Keep `g1` alive beyond that TTL and all in-flight requests.

Before switching routes, every serving instance must understand the target generation's `querySchemaVersion`. Swapping collection names does not fix incompatibilities between old query code and new data shapes.

### 10.3. Rollback Requires Keeping the Old Generation Fresh

During the rollback window, keep `g1`'s consumer running. Stopping it immediately upon cutover turns any rollback into serving stale data. Before rolling back, inspect `g1`'s health and lag, then perform a conditional route update.

Drop `g1` only after the rollback window closes, zero requests use it, and no route caches point to it. Cleanup is a separate verified step checking exact generation names; never run prefix-based drops on the request path.

## 11. Redis Caches Must Be Generation-Aware

A cache key can be built as:

```text
search:{generation}:{tenant}:{locale}:{queryFingerprint}
```

`queryFingerprint` hashes a canonical representation of query text, filters, result limits, ranking mode, and permission scope if results depend on permissions. Avoid embedding raw arbitrary search strings in key names and logs. Encode delimiters or tenant IDs consistently to prevent collisions.

Including `generation` ensures `g2` requests never receive cached `g1` results. Old generation entries expire naturally via TTL. You do not need blocking Redis key scans to switch routes.

Caches should hold candidate lists or contract-approved public data. The response layer still verifies status and permissions at the source. TTLs do not replace sensitive data deletion workflows or guarantee instant cache updates.

When Redis fails, bypass the cache and query the projection if load budgets permit. Cache must never be the sole store for active generation pointers or recovery checkpoints.

## 12. Organizing Java Components

Separate business logic, pure projections, and storage adapters. The interface sketch below illustrates boundaries; concrete types and error handling must be implemented in the lab:

```java
interface ProjectionMapper {
    SearchDocument project(ProductSnapshot source, ProjectionSpec spec);
}

interface SearchProjectionStore {
    ApplyResult applyIfNewer(GenerationId generation, SearchDocument incoming);
    CandidatePage search(GenerationId generation, SearchQuery query);
}

interface GenerationRegistry {
    SearchRoute currentRoute();
    boolean compareAndSwitch(SearchRoute expected, SearchRoute replacement);
}

interface ProjectionCheckpoint {
    void markApplied(GenerationId generation, PartitionOffset offset);
}
```

`markApplied` does not mean "write the max offset seen". Implementations must track contiguous completed watermarks per partition. `ApplyResult` should distinguish applied updates, duplicate events, stale events, and same-version content conflicts.

MongoDB Java Driver handles source, outbox, and projections in this design. Choose sync or Reactive Streams APIs to match application threading; reuse clients across app lifetime and scope sessions/transactions properly. Never share an active transaction across independent consumer tasks.

If adding Redis, evaluate Lettuce or Jedis for topology and concurrency fit. For Cassandra or Neo4j, choose drivers matching server and JDK versions. Pin versions from compatibility matrices at build time instead of copying untested library versions.

In consumers, set target timeouts, bound in-flight work, use bounded backoff, and retry selectively by error class. Versioned idempotent applies can safely retry after unknown timeouts. Never assume every other pipeline action shares that property.

Never send emails, charge payments, or trigger unrelated side effects from search consumers. This consumer's sole job is converging a projection to a predictable, rebuildable state.

## 13. When Projections Involve Cassandra or Neo4j

In the NoSQL access module, the same system might store order history in Cassandra or customer graphs in Neo4j. Pulling those facts into search adds dependencies requiring explicit design.

| Need | What must be clarified |
|---|---|
| Add "recently sold" from order events | Time windows, late-event compensation, and count rebuild rules |
| Search customers connected in graph | Graph version/snapshot watermark; authoritative permission checks |
| Read source data from Cassandra | Which partitions to read, manifest or change streams for full scans |
| Swap search adapter for another engine | Conditional update semantics, deletion handling, refresh/visibility, and checkpoints |

Never take a Cassandra table keyed for "customer orders by month" and assume you can efficiently scan all orders for a global search index. If full exports are required, design export paths, partition manifests, or event streams; never abuse `ALLOW FILTERING` as an unbounded shortcut.

If a projection combines product v42 with a graph score from Neo4j, `sourceVersion = 42` describes only the product portion. Track dependency versions explicitly or define an enrichment aggregate with its own version lifecycle. Never compare independent counters as if they shared one ordering.

Deleted edges, locked accounts, or permission changes may require invalidation and source checks. A derived search index does not become an authorization authority merely because it holds fields for preliminary filtering.

## 14. Hands-On Lab: From Source Data to Two Index Generations

### Step 1: Prepare Source Data and Test Queries

Create records covering these cases. Each row has a unique product ID; never reuse IDs to reset versions downward.

| Product ID | Tenant | Name | Initial status | Version |
|---|---|---|---|---|
| p-101 | shop-a | Bàn phím cơ K1 | ACTIVE | 10 |
| p-102 | shop-a | Chuột không dây M1 | ACTIVE | 5 |
| p-103 | shop-a | Bàn phím thử nghiệm | DRAFT | 3 |
| p-104 | shop-b | Bàn phím cơ K2 | ACTIVE | 7 |

Query suite includes `ban phim`, `bàn phím`, `chuot`, zero-match terms, and over-limit strings. Run the same queries across both tenants. Specify expected inclusions and exclusions upfront; never merely check HTTP 200.

Create `g1` using the first specification and point the route to it. Generation metadata must persist at least status, specification ID, target collection, checkpoint vector, bootstrap watermark, and unresolved error counts. Checkpoints and routes must live in durable storage, not only Java memory or Redis cache.

### Step 2: Verify Duplicate and Out-of-Order Handling

Emit or simulate a sequence of full snapshots for `p-101`:

```text
v10 ACTIVE
v11 ACTIVE with new name
v11 repeated identical content
v12 DELETED
v11 ACTIVE arriving late
```

Expected outcomes:

- Final projected version is 12.
- Search does not return `p-101`.
- Late v11 does not resurrect the product.
- Duplicate v11 creates no extra document.

Send an event with matching version but different content. The system must raise a contract conflict rather than treating it as a valid duplicate. Run two concurrent consumers writing different versions to verify the conditional update runs inside the database.

### Step 3: Build `g2` with a New Specification

Change projection rules meaningfully, such as indexing descriptions or adjusting an agreed normalizer rule. Keep `g1` serving traffic.

Create `g2`, lock `H0` before scanning, and protect replay log retention. Document offset convention explicitly: if `H0` is the next offset to read, the consumer must start at `H0` rather than incrementing by one and skipping the boundary record.

While the baseline scan runs:

1. Rename `p-102`, bump version from 5 to 6, and write outbox.
2. Publish `p-103` at version 4, then delete at version 5.
3. Insert a new product whose key sorts earlier than the active baseline cursor to verify the change stream fills gaps behind the scanner.
4. Throttle relay or consumer to observe per-stage lag.

Once `g2` catches up, `p-102` must reflect the new name; `p-103` must stay unsearchable; the new product must appear if publicly visible. Verify permissions and tenant isolation match `g1`.

### Step 4: Mid-Flight Crashes and Recovery

Kill the consumer after writing a document and before saving its checkpoint. Restart from the durable checkpoint. Re-applied events must become safe no-ops or yield identical outcomes.

Stop the baseline scanner mid-range. Metadata must identify specification and completed key ranges to resume cleanly for that generation. If resume metadata is insufficient, start a new generation rather than guessing offsets.

Simulate losing stream logs needed for `H0` in the test environment. That generation must be flagged ineligible for cutover rather than silently jumping to the latest offset and reporting completion.

### Step 5: Cutover and Rollback

Reconcile `g2`, check checkpoints, outbox age, end-to-end lag, and unresolved errors. Run the expected query suite. Execute conditional route switching and confirm new requests hit `g2`.

Keep `g1`'s consumer running through the lab rollback window. Edit a product post-cutover, verify both generations catch up, then roll back to `g1`. Result caches must stay scoped by generation without mixing results across generations.

These steps are lab exercises for learners to execute. Illustrative code in this document is not a pre-run or pre-verified system.

## 15. Failure and Recovery Matrix

| Failure point | Risk | Handling to demonstrate |
|---|---|---|
| Source commits, relay hasn't published | Index lags source | Outbox retains record; relay recovers and publishes |
| Relay publishes yet crashes before marking | Duplicate events | Consumer applies version safely |
| Projection written yet checkpoint unsaved | Replay on restart | No duplicates and no version regression |
| Stale snapshot arrives after tombstone | Deleted product reappears | Tombstone retains version and rejects old event |
| Partial batch failure | Checkpoint jumps past gap | Advance only to contiguous applied watermark |
| Baseline scan loses connection | New generation missing data | Resume from confirmed range or rebuild new generation |
| Retention loses required watermark | Cannot prove completeness | Block cutover, restart bootstrap |
| Two operators switch route concurrently | Overwriting newer decision | Compare-and-switch catches conflict |
| App still holds cached old route | Requests hit old generation | Keep old generation alive long enough and monitor traffic |
| Redis holds old generation results | Stale cross-generation results | Namespace cache keys by generation |
| Source changes public visibility | Stale results could leak data | Re-check status/permissions before returning sensitive data |

For target store failures, bound retries and shed load. Never retry endlessly inside user HTTP requests. For schema errors or same-version content mismatches, retrying identical data rarely fixes root causes; fix contracts or source data and replay through controlled procedures.

## 16. Measuring Rebuildability as an Operational Capability

Do not measure query latency alone. Metrics must also reflect recoverability:

| Metric | Meaning |
|---|---|
| Oldest unpublished outbox event age | Detects source commits stalled before hitting the stream |
| Lag and checkpoint per generation/partition | Detects slow projections and apply gaps |
| Baseline throughput and consumer throughput | Estimates rebuild duration and catch-up rate |
| Schema errors, fingerprint conflicts, quarantined events | Flags untrusted projections |
| Missing IDs, version skew, checksum mismatches | Measures actual drift from source |
| Search p50/p95/p99, error rate, filtered stale candidates | Evaluates search performance and staleness impact |
| Route switch, rollback, and old-generation cleanup duration | Evaluates cutover operations |
| Storage for two generations, logs, and caches during rebuilds | Ensures headroom for recovery |

If incremental consumer throughput does not exceed live write rates under realistic load, a new generation may never catch up. Scaling consumers helps only within partitioning, target store, and connection limits; it does not remove other bottlenecks.

Rebuild time must include collection/index creation, baseline scan, replay, catch-up, reconciliation, and cutover. Measure under live source write traffic. Rebuild jobs need resource throttling so they do not saturate I/O and degrade active services.

Every measurement must record dataset size, document sizes, tenant skew, update rates, connection counts, and durability settings. Never extrapolate from small uniform datasets to guarantee behavior for massive skewed tenants.

## 17. Deliverables

The lab is complete with the following evidence:

1. Search contract: normalization, tenant scope, public fields, result limits, and staleness bounds.
2. Projection specification alongside source/event schemas; distinguishing `sourceVersion`, `projectionSchemaVersion`, and `generationId`.
3. Atomic versioned projection updates handling duplicates, out-of-order events, and tombstones.
4. Bootstrap workflow detailing baseline scan, `H0`, retention, checkpoints, and catch-up criteria.
5. Data reconciliation results and business query suite results on the new generation.
6. Tests for stop/restart, partial failures, cutover, and rollback; noting any manual interventions needed.
7. Retention and cleanup plan for generations, caches, and tombstones matching supported recovery windows.

Rebuildability becomes dependable when a new generation can be built from source, catch up with live changes, prove completeness, and take read traffic through an observable switch. At that point, changing normalizers or recovering lost indexes becomes a known routine rather than an emergency based on guesswork.