# Aggregating Data for Reporting, Search, and Read Applications

## 1. One Source Dataset, Three Very Different Read Needs

Suppose an application managing product/service listings stores records in an operational NoSQL database. Users can create listings, change prices, update statuses, and delete listings. Operations needs daily revenue and listing-count reports. Buyers need full-text keyword search, region filtering, and sorting. Mobile screens want to render a card immediately showing title, photo, price, owner, and status.

All three needs share **the same business data**, yet read it very differently:

- **Operational transactions:** "Update the price of listing L42 only if the current version is still 17."
- **Reporting:** "Over the last 30 days, how many active listings and total transaction value exist per region?"
- **Search:** "Find listings matching 'apartment with balcony,' filter by price range, and sort by relevance."
- **Read application:** "Display 20 listing cards for one user, including owner name, avatar, and like count."

Forcing one collection or table with a single key scheme, index layout, and consistency model to serve every query can lead to:

1. Reporting queries scanning millions of documents and bottlenecking transactional writes.
2. Keyword search requiring inverted indexes, analyzers, and relevance ranking that primary NoSQL keys do not provide natively.
3. One screen issuing dozens of separate queries to assemble fields, driving up latency and query fan-out.
4. Stale caches and copies showing outdated prices or statuses.
5. Separate writes to two systems succeeding partially and leaving inconsistent state.

A standard design is **keeping one source of truth per business fact**, then building **derived data models (derived data, projections, materialized views)** tailored to each query class.

This lesson belongs to **Database No SQL — Integration and Architecture**, focusing on how to build, synchronize, operate, and recover read models for **reporting, search, and applications** without compromising source data correctness.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish source of truth, projection, materialized view, cache, search index, and analytical store.
- Choose among direct queries, API composition, batch ETL, CDC, application events, and transactional outbox.
- Design snapshot + CDC pipelines without dropping or duplicating effects.
- Define event envelopes, schema versions, identities, and per-aggregate update ordering.
- Build idempotent projectors resistant to duplicate and late-arriving updates.
- Model summary reports, late events, time windows, and historical data adjustments.
- Design search documents, inverted indexes, relevance/filters/facets, and reindexing procedures.
- Build screen-oriented read models with predictable query costs.
- Define freshness, read-your-writes, deletion, and authorization on derived copies.
- Measure projection lag, completeness, correctness, dead-letter backlogs, and recoverability.
- Plan backfills, rebuilds, migrations, and rollouts with reconciliation.
- Distinguish "committed to the source" from "visible across all projections."

## 2. Distinguishing Four Data Roles in Architecture

| Role | Function | Example | Reliability for business decisions |
|---|---|---|---|
| **Operational source of truth** | Stores authoritative state; enforces invariants | `listings` collection, transaction ledger | Decides writes, uniqueness, and quotas within chosen consistency |
| **Read projection** | Reshapes data for screens or APIs | `listing_cards_by_owner` | Can lag; only authoritative under an explicit contract |
| **Search index** | Full-text, filtering, relevance, autocomplete | Elasticsearch/OpenSearch index | Can lag and have independent indexing failures |
| **Analytical/reporting store** | Aggregations, group-bys, time series, history | Daily facts / warehouse / OLAP | Has lag/corrections; suits reporting, never transaction guards |

A system might use MongoDB/Cassandra/DynamoDB for operational data, OpenSearch or Elasticsearch for search, Redis for caching, and ClickHouse/BigQuery/warehouses for reporting. This is an **example multi-engine architecture**, not a mandatory rule.

### 2.1. The source of truth need not be one single database

In a large system:

- Listings Service owns listing title, description, and status.
- Pricing Service owns pricing rules.
- Identity Service owns user profiles.
- Payments Service owns payment records.

Each field/aggregate needs **an explicit designation of who may authorize changes**. A read projection can combine multiple sources, yet must never become an independent write authority for fields owned elsewhere.

### 2.2. Can derived data be deleted and rebuilt?

Ideally, projections are **rebuildable** from sources and change logs within available data and retention windows.

However, if a projector introduces data the source never stored (such as manual user tags written directly into the search index), the projection is no longer purely derived. Either assign separate ownership or move that action back to a source system.

### 2.3. Do not confuse projections with replicas

- A **replica** copies a dataset under the engine's replication model.
- A **projection** reshapes structure, keys, indexes, aggregations, or joined fields to serve a different query workload.

A replica may hold an exact copy of the source collection while still being poorly suited for full-text search or regional aggregations. A projection may retain only a transformed subset of data.

## 3. Three Workloads Require Three Optimization Styles

| Criterion | Reporting / OLAP | Search | Application reads / API |
|---|---|---|---|
| Queries | Group-bys, aggregations, time windows | Text relevance, filters, facets | Point lookups, owner lists, feeds |
| Result size | Few summary rows scanning large inputs | Top-K documents | 1–100 cards/details |
| Organization | Columnar / facts / rollups | Inverted indexes, analyzers | Denormalized documents, lookup keys |
| Typical acceptable freshness | Minutes/hours/days depending on report | Seconds/minutes depending on UX | May require immediate post-write on some screens |
| Historical changes | Backfills, corrections, late events | Reindexing, deletes | Upserts / recomputations |
| Efficiency metrics | Query time, freshness, cost | Recall, precision, p99, index lag | p99, fan-out, read-your-writes |
| Key risks | Mis-counts on duplicate or edited events | Stale results and leaked access | Out-of-sync price/status UI |

**There is no default SLA** shared by all three. A daily sales dashboard may accept 15-minute lag, whereas an "order just placed" screen needs immediate visibility. Freshness is a **product contract**, not an automatic property of a technology.

## 4. Overall Architecture Picture

```mermaid
flowchart TB
    W["Write app / Commands"] --> DB["Authoritative NoSQL source"]
    DB --> CDC["CDC or transactional outbox"]
    CDC --> BUS["Event log / Broker"]
    BUS --> P1["Report projector"]
    BUS --> P2["Search projector"]
    BUS --> P3["Read-model projector"]
    P1 --> OLAP["Warehouse / OLAP / rollups"]
    P2 --> SEARCH["Search index"]
    P3 --> READ["NoSQL read models / cache"]
    BI["BI & Reports"] --> OLAP
    SAPI["Search API"] --> SEARCH
    RAPI["Read API / Mobile"] --> READ
    RAPI -. "Authoritative fallback when needed" .-> DB
    SAPI -. "Authorization / source check" .-> DB
```

**The arrow from DB to CDC does not mean every database emits true "business events" automatically.** CDC usually represents storage-level mutations; producing business events like `ListingPublished` requires explicit mapping or controlled domain-event recording.

In another deployment, projectors may read CDC directly without an intermediate broker. Some systems use managed streaming services; others use batch jobs. The diagram illustrates **sources, synchronization paths, and derived targets**, without prescribing one stack.

### 4.1. Key questions before starting

1. Which fields are sources of truth? Who owns them?
2. Does data flow one-way or two-way?
3. Does the target need every intermediate change, or only final state?
4. How quickly must an update appear at the target?
5. Can targets rebuild from the source if an index corrupts?
6. During a rebuild, how do APIs serve traffic?
7. How long can deleted records linger in targets or caches?
8. Which access permissions and retention rules apply to each target?
9. If events duplicate or reorder, how do projectors handle them?
10. Which metrics prove projections are **accurate and complete**?

## 5. CQRS: Separating the Write Model from Read Models

**CQRS** (*Command Query Responsibility Segregation*) separates handling state changes (**commands**) from serving reads (**queries**).

Example:

```text
Write model:
  listings_by_id
  PK = listingId

Read model:
  listing_cards_by_owner
  PK = ownerId
  SK = updatedAt#listingId

Search model:
  listing_search_index
  fields = title, description, location, filters...

Analytics:
  daily_listing_fact
  keys = day, region, status...
```

### 5.1. CQRS does not require two databases

A small application can use:

- The same MongoDB with separate collections and indexes.
- The same DynamoDB with separate tables or GSIs.
- The same Cassandra cluster with query-specific tables.
- One source DB and one search service.
- One source DB plus a rebuildable cache.

Do not introduce Kafka, a search cluster, and a warehouse if current queries run smoothly on simple indexes and modest traffic.

### 5.2. CQRS is not synonymous with Event Sourcing

**Event Sourcing** treats event history as the primary source of truth to rebuild state. **CQRS** only separates command and query models. Possible combinations include:

- CQRS with a state database + CDC.
- CQRS with a transactional outbox.
- CQRS with event sourcing.
- Event sourcing without a separate read database when needs are simple.

Never assume CQRS requires replacing state snapshots with an event log.

### 5.3. Benefits and trade-offs

**Benefits:** each data model optimizes for its query shape, read load decouples from write load, and search/reporting throughput scales independently.

**Trade-offs:** extra pipelines, event schemas, lag, reconciliation, rebuilds, monitoring, and authorization governance. The system can present **different valid snapshots at different points in time**, which must be communicated to users.

## 6. Integration Options and When to Use Each

| Option | Mechanism | Pros | Cons |
|---|---|---|---|
| **Direct source queries** | API reads operational DB | Fewest systems; easy strong reads within engine bounds | Heavy scans/joins hurt OLTP; weak full-text search |
| **API composition** | Read API calls multiple services and joins | Avoids copying full datasets | N+1 calls, network fan-out, latency/availability tied to all services |
| **Batch ETL/ELT** | Scheduled snapshots/exports | Simple for non-real-time reporting | Periodic lag, correction/rebuild overhead |
| **CDC** | Tails DB change logs | No edits across every write path | Low-level format; complex ordering, retention, resume |
| **Transactional outbox** | Business state + event intent in one transaction | Decouples publish from commit; closes dual-write gap | Adds outbox, polling/CDC, duplicate handling |
| **Application events** | Service emits event after action | Rich business semantics | Separate publish from DB write risks loss or duplicates |
| **Cache-aside** | Read miss fetches source and caches | Offloads point reads; easy to add | Invalidation, stale entries, fill races |
| **Engine materialized views** | Engine maintains view within bounds | Less projector code | Query limits, consistency nuances, cost/view restrictions |

### 6.1. Batch is not obsolete

If users need last month's report, nightly snapshots and audited SQL/OLAP beat complex real-time CDC. Choose by SLA and cost, not the appeal of "real time."

### 6.2. Direct source queries still have their place

Query authoritative state directly for:

- Payments and access permissions.
- Reservation availability before confirming.
- Price-change commands using CAS.
- Post-update reads when APIs promise read-your-writes.

A search index can return candidate listings, yet deciding "still in stock?" often requires an atomic check at the source of truth.

## 7. The Dual-Write Problem: Two Systems Half-Succeeding

Suppose code executes:

```text
1. update MongoDB listing L42
2. index L42 into OpenSearch
3. return 200
```

A timeline:

```text
T0 MongoDB update succeeds
T1 Process crashes
T2 OpenSearch never receives update
T3 API/worker restarts
```

Search still displays the old price. Swapping the order:

```text
1. update search index
2. update MongoDB
```

still leaves a gap: search shows the new price while the source never committed.

### 7.1. Why simple retries are insufficient

Retries help when you know a step failed. After a timeout, however:

- OpenSearch may have indexed it while the ACK dropped.
- The DB may have committed while the response dropped.
- A retry may deliver an older version after a newer event.
- A delayed delete may erase newly recreated data.

You need operation IDs, versions, and idempotent projections—not just a `try/catch` loop.

### 7.2. No shared atomic transaction by default

A MongoDB transaction does not automatically commit into OpenSearch or a warehouse simultaneously. Two separate services do not share one commit point without an authentic distributed commit protocol.

**Principle:** write business data to the authority, persist recoverable sync intent, and build projections asynchronously with reconciliation.

## 8. Transactional Outbox: Committing Data and Event Intent Together

A common pattern:

```text
BEGIN DB TRANSACTION
  Update Listing L42: price=2_400_000, version=18
  Insert Outbox E18: ListingUpdated(L42, version=18)
COMMIT
```

Then a worker or CDC publisher sends outbox events to the broker.

```mermaid
sequenceDiagram
    participant API as Write API
    participant DB as NoSQL authoritative DB
    participant PUB as Outbox publisher
    participant BUS as Event broker
    participant P as Projection worker

    API->>DB: Transaction(update listing + add outbox E18)
    DB-->>API: Commit
    PUB->>DB: Scan/CDC pending outbox
    DB-->>PUB: E18
    PUB->>BUS: Publish E18
    BUS-->>PUB: Ack
    PUB->>DB: Mark/advance checkpoint
    BUS->>P: Deliver E18
    P->>P: Apply idempotently with version
```

### 8.1. What failure does outbox fix?

Within the chosen transaction scope, it guarantees **no committed business update exists completely without a recorded publish intent**. If the process crashes after commit, another publisher picks it up.

### 8.2. Outbox does not guarantee single publication

A publisher can:

1. Publish `E18`.
2. Broker persists `E18`.
3. ACK back to publisher is lost.
4. Publisher retries `E18`.
5. Broker receives `E18` again.

Consumers must tolerate **at-least-once delivery**, unless a stronger scoped guarantee applies.

### 8.3. Preconditions for using an outbox

- Source DB supports writing business state and outbox atomically within the transaction/aggregate scope.
- Outbox stores event IDs and retry metadata.
- Publishers have checkpoints/ownership and backoff.
- Outbox retention covers incident recovery windows.
- DLQ / poison-event quarantine strategies exist.
- Consumers are idempotent.
- Outbox pruning runs only after replay policies are satisfied.

If the source DB lacks multi-document transactions, embed outbox markers inside the authoritative document/item, or adopt an event-log-as-authority model. Never assume two separate `PutItem` calls form a transaction merely because they live in the same service.

### 8.4. Business events differ from database mutations

An outbox may record:

```json
{
  "eventType": "ListingPublished",
  "listingId": "L42",
  "version": 18
}
```

while raw CDC of the update says `status` changed from `DRAFT` to `PUBLISHED`. Business events express intent rather than strictly mirroring single-row mutations. One transaction might modify multiple documents to fulfill one business intent.

## 9. CDC: Observing Committed Changes from the Source

**Change Data Capture (CDC)** reads storage-level changes and streams them to downstream systems.

Common implementations:

- Database change streams / log subscriptions.
- Connectors tailing transaction logs / oplogs / binlogs.
- Table-attached managed streams.
- Polling `updatedAt`/`version` columns—an alternative with significant limitations.
- Snapshots + incremental log tailing.

### 9.1. What does CDC give you?

- Pushes committed updates to search, read models, and OLAP.
- Reduces coupling between write APIs and targets.
- Supports rebuilds and materialization.
- Retains change history inside retention windows.
- Lets multiple consumers process independently.

### 9.2. CDC does not automatically know business intent

One transaction:

```text
update listing.price
insert audit row
increment owner.stats
```

may produce three mutation events. If a projector reports "number of seller price edits" by counting every mutation, the figure is wrong. Schemas and logic must understand operation types and relationships.

### 9.3. Which ordering can you observe?

CDC can preserve order within a stream, partition, or aggregate per documentation. **Never assume a global total order** across all shards, collections, or services.

When two services update the same read model, define per-field ownership/versions or a sequencing protocol.

### 9.4. Resume tokens and retention

A consumer may go offline for two days. If log retention is only one day, it can **no longer resume from its old checkpoint**. Detect the gap and run snapshot/rebuild—never silently jump to head and claim the projection is complete.

### 9.5. MongoDB and DynamoDB are examples, not identical protocols

- MongoDB Change Streams depend on deployment/oplog settings, resume tokens, and read permissions.
- DynamoDB Streams have distinct record types, stream views, and retention/ordering scopes.
- Cassandra CDC, Redis Streams, Kafka Connect/Debezium, and other services each have their own contracts.

Never infer identical commit, reordering, delete, and retention semantics just from the words "stream" or "CDC."

## 10. Initial Snapshot Plus CDC: Avoiding Missing Events

When building a search index for 20 million records, subscribing only from "now" misses the 20 million existing records. Snapshotting first and subscribing afterward without a handshake fails too.

### 10.1. Common race

```text
T0 Start exporting all listings.
T1 Export reaches listing L42 at version 17.
T2 Listing L42 updates to version 18.
T3 Export continues through remaining records.
T4 Export finishes.
T5 CDC starts only from T5.
```

Version 18 at T2 is absent from the snapshot and missed by CDC starting at T5. The search index keeps version 17 forever.

### 10.2. Align snapshot and log boundaries

A sound plan:

1. Establish a **change-log offset/watermark** \(W\) as the join point.
2. Take a consistent snapshot aligned with \(W\), **or** use a snapshot + buffered CDC protocol proven not to drop mutations during the scan.
3. Subscribe/read the log starting **no later than** that boundary.
4. Load the snapshot into the target with source versions/positions.
5. Replay overlapping changes idempotently.
6. Advance checkpoints only after records persist durably at the target.
7. Verify source/target completeness and lag.
8. Cut over traffic once the projection meets acceptance criteria.

### 10.3. Inconsistent snapshots can work with the right protocol

Some connectors scan partitions while concurrently tailing CDC. Records scanned later may carry newer versions than records scanned earlier, and CDC delivers those changes too.

If all source changes carry monotonic ordering/identity and projectors enforce version guards, the end state converges cleanly. Without a shared "snapshot timestamp," however, **never claim the snapshot represents the entire DB at one exact instant**.

### 10.4. Example load path

```text
Source listing L42 v17
Snapshot projector writes v17.
CDC delivers L42 v18 -> writes v18.
CDC duplicate L42 v18 -> ignored.
Late snapshot task tries L42 v17 -> rejected.
```

Precondition: the sink must enforce **atomic compare-by-version/conditional updates** or an equivalent protocol—never a separate client version check followed by an unconditional write.

### 10.5. Never treat wall-clock time as a log offset

`createdAt` or `updatedAt` is not a transaction log position. Clock skew, simultaneous updates sharing a timestamp, or backdated edits cause gaps. Use cursors, offsets, LSNs, resume tokens, and versions per the source contract.

## 11. Choosing Event Messages for Multiple Projections

An illustrative event envelope:

```json
{
  "eventId": "listings-L42-v18",
  "eventType": "ListingUpdated",
  "schemaVersion": 2,
  "aggregateType": "Listing",
  "aggregateId": "L42",
  "tenantId": "t17",
  "aggregateVersion": 18,
  "sourceCommitPosition": "opaque-source-token",
  "occurredAt": "2026-11-14T09:10:00Z",
  "committedAt": "2026-11-14T09:10:01Z",
  "correlationId": "req-8842",
  "payload": {
    "title": "Apartment with balcony",
    "priceMinor": 2400000,
    "currency": "VND",
    "regionCode": "HCM",
    "status": "PUBLISHED",
    "ownerId": "U71"
  }
}
```

**This is an illustrative schema**, not a message automatically emitted by every DB.

### 11.1. Minimum questions an event should answer

- **What:** event/change type.
- **Who owns:** source aggregate/service.
- **Which object:** tenant + aggregate ID.
- **Which version:** generation/revision to detect duplicates and stale updates.
- **Which schema:** event schema version.
- **When:** event time and commit/processing time where helpful.
- **Where from:** source stream/position or tracing context.
- **Which payload:** minimal fields for consumers, or a pointer to fetch state.
- **Deletion:** marker or event type to delete/update projections properly.

### 11.2. Event ID differs from aggregate version

- `eventId` identifies one event for deduplication and tracing.
- `aggregateVersion` expresses valid update order **within one aggregate** when the source issues monotonic versions.
- `sourceCommitPosition` supports stream/partition checkpoints and is not necessarily comparable across streams.
- Business `occurredAt` is not automatically commit order.

Never overload one field for every role merely because the values are numbers or timestamps.

### 11.3. Is the payload a snapshot or a delta?

**After-state event:**

```json
{ "listingId": "L42", "version": 18, "priceMinor": 2400000 }
```

With only price included, this is a *partial after-state*, insufficient to rebuild a full document on its own. Define the contract explicitly.

**Change event:**

```json
{
  "listingId": "L42",
  "version": 18,
  "changes": { "priceMinor": { "old": 2300000, "new": 2400000 } }
}
```

**Domain event:**

```json
{
  "eventType": "ListingPriceChanged",
  "listingId": "L42",
  "version": 18,
  "newPriceMinor": 2400000
}
```

Each style trades off payload size, privacy, rebuildability, ordering constraints, and schema coupling.

### 11.4. Avoid "events carrying all PII"

Search and reports rarely need home addresses, phone numbers, tokens, or detailed payment histories. Apply data minimization to event schemas; erasing sensitive data downstream once copied across systems and backups is far harder.

## 12. Event Ordering: Which Scope Matters?

An aggregate has:

```text
L42 v17 -> price=2_300_000
L42 v18 -> price=2_400_000
L42 v19 -> status=UNPUBLISHED
```

Suppose the search worker receives:

```text
v19, v17, v18
```

Overwriting in arrival order leaves the search index at `v18`, still displaying a listing unpublished at `v19`.

### 12.1. Per-aggregate version rule

Each target document stores `sourceVersion`. Apply an incoming event only if:

\[
incomingVersion>storedVersion
\]

when the event carries **complete after-state** or compatible replay/recompute semantics. For history-dependent deltas, checking only "greater than" while skipping intermediate versions drops changes.

### 12.2. When a version gap occurs

If target is at `v17` and receives `v19` without `v18`:

- If `v19` carries **full current state**, replacing with `v19` works if the contract permits.
- If `v19` carries only `status=UNPUBLISHED`, you may need to buffer/replay `v18` or fetch an authoritative snapshot for current price and title.
- If `v19` is "increment views +1," skipping `v18` loses an increment.

**Version guards cannot reconstruct missing deltas by themselves.**

### 12.3. Multi-aggregate joins

Order v12 and User v7 arrive at a read model across two streams with no shared total order. A card may temporarily combine newer order info with an older user profile. That can satisfy an eventual contract without being an atomic cross-service snapshot.

### 12.4. Broker partition keys

To preserve per-aggregate order, set the event partition key to `tenantId#aggregateId` paired with an appropriate **producer sequencing policy**. Matching keys route records to the same broker partition, though retries, producer failovers, and CDC connectors still dictate real guarantees.

## 13. At-Least-Once, Exactly-Once, and Idempotent Projections

Many pipelines deliberately use **at-least-once delivery** to avoid losing events:

```text
Consumer receives E18.
Consumer writes target successfully.
Consumer crashes before committing offset/ACK.
Broker delivers E18 again.
```

### 13.1. Target invariant

Two deliveries of **one logical event** must never produce two unintended side effects.

For after-state upserts:

```text
UPSERT listing L42 to sourceVersion=18
```

repeating leaves one document at version 18 when the target update is guarded.

For report increments:

```text
daily_count += 1
```

repeating doubles the count. You need deduplication/transactions or a recomputable reporting model.

### 13.2. Exactly-once has strict bounds

A broker may support transactional processing across its internal input and output topics. That **does not automatically make** writes to search indexes, warehouses, emails, or payment gateways happen once.

Achieving *effectively once* in business read projections typically requires:

- Stable event IDs.
- Idempotent/conditional target mutations.
- Suitable transactions or checkpoint protocols.
- Replay recovery.
- Reconciliation for remaining ambiguous outcomes.

### 13.3. ACK/checkpoint before or after target commit?

**ACK before target commit:**

```text
ACK event E18 -> process crashes -> target lacks E18
```

Risks losing effects.

**Target commit before ACK:**

```text
Target commits E18 -> process crashes -> E18 redelivered
```

Requires deduplication, yet preserves data.

Whenever offset and target mutation do not share one transaction, choose post-commit safe duplicate handling.

### 13.4. A separate inbox is not automatically atomic

```text
Write inbox(E18) -> crash -> search never updated
```

Redelivery sees the inbox marker and skips `E18` → lost update. If an inbox means "applied," the marker and target effect must commit atomically within the same consistency domain, or use a recoverable state machine to finish.

## 14. Java 17: Simulating a Projector Guarding Against Duplicates, Reordering, and Stale Deletes

The following simulates a **read projection** keyed by listing ID inside one JVM. Each event carries complete after-state and a monotonically increasing source version per listing. `compute` is atomic **only inside the local `ConcurrentHashMap`**; there is no durable storage, broker, or distributed transaction.

```java
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;

public final class ListingProjection {
    enum Kind { UPSERT, DELETE }

    record Key(String tenantId, String listingId) {
        Key {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(listingId);
        }
    }

    record Change(
        Key key,
        long sourceVersion,
        Kind kind,
        String title,
        long priceMinor
    ) {
        Change {
            Objects.requireNonNull(key);
            Objects.requireNonNull(kind);
            if (sourceVersion <= 0L) {
                throw new IllegalArgumentException("Invalid version");
            }
            if (kind == Kind.UPSERT && (title == null || priceMinor < 0L)) {
                throw new IllegalArgumentException("Invalid listing");
            }
        }
    }

    record Document(
        long sourceVersion,
        boolean deleted,
        String title,
        long priceMinor
    ) {}

    private final Map<Key, Document> documents =
        new ConcurrentHashMap<>();

    public void apply(Change incoming) {
        documents.compute(incoming.key(), (key, previous) -> {
            if (previous != null &&
                incoming.sourceVersion() < previous.sourceVersion()) {
                return previous; // Stale event arrived late.
            }

            if (previous != null &&
                incoming.sourceVersion() == previous.sourceVersion()) {
                // One version must have an immutable after-state.
                Document expected = from(incoming);
                if (!previous.equals(expected)) {
                    throw new IllegalStateException(
                        "SAME_VERSION_DIFFERENT_PAYLOAD"
                    );
                }
                return previous; // Duplicate delivery.
            }

            return from(incoming);
        });
    }

    private static Document from(Change change) {
        if (change.kind() == Kind.DELETE) {
            // Retain tombstone/version to block stale updates from resurrecting.
            return new Document(
                change.sourceVersion(), true, null, 0L
            );
        }

        return new Document(
            change.sourceVersion(),
            false,
            change.title(),
            change.priceMinor()
        );
    }

    public Document find(Key key) {
        return documents.get(key);
    }

    public static void main(String[] args) {
        ListingProjection projection = new ListingProjection();
        Key key = new Key("t17", "L42");

        Change oldPrice = new Change(
            key, 17, Kind.UPSERT, "Apartment", 2_300_000
        );

        Change newPrice = new Change(
            key, 18, Kind.UPSERT, "Apartment", 2_400_000
        );

        Change removed = new Change(
            key, 19, Kind.DELETE, null, 0L
        );

        projection.apply(newPrice);
        projection.apply(oldPrice);  // Ignore older version.
        projection.apply(newPrice);  // Duplicate, unchanged.
        projection.apply(removed);   // Tombstone v19.
        projection.apply(oldPrice);  // Never resurrects.

        System.out.println(projection.find(key));
        // Document[sourceVersion=19, deleted=true, ...]
    }
}
```

### 14.1. Lessons from the example

- A trustworthy source revision protects documents from stale events.
- Deletes must retain a version marker (tombstone/ledger or equivalent) whenever stale updates can arrive afterward.
- Two events sharing a version with differing payloads indicate a **source contract violation**—never silently treat them as duplicates.
- Keys must include tenant/namespace whenever IDs are not globally unique.
- This works when every `UPSERT` carries **all fields needed by the projection** and a single version reflects that state change.

### 14.2. What this code leaves unsolved

- Two app instances hold separate maps; `compute` is not atomic across processes.
- Restarts wipe all state.
- No event-log checkpoints.
- No transactions with warehouses or search.
- No multi-entity joins or owner-profile versions.
- No authorization validation.
- No UI ordering maintenance when `updatedAt` shifts.
- No detection of permanently lost source events.
- Tombstones require retention/GC protocols.
- If the source emits deltas instead of full after-state, different logic is needed.

Production systems require target-side atomic conditional upserts/version guards, unique event ledgers, or stream processor state stores with explicit durable recovery.

## 15. Report Projectors: Aggregates Cannot Blindly Add Every Event

Suppose a report tracks `published_listing_count_by_region`.

If the consumer receives:

```text
E1: Listing L42 published in region HCM.
E1: Redelivery of E1.
```

An algorithm:

```text
count[HCM] += 1
```

counts `L42` twice.

### 15.1. Count via each entity's latest contribution

A safer approach persists each entity's **last contribution** and adjusts the aggregate when state changes.

Example:

```text
Before:
  Listing L42: status=DRAFT, region=HCM
  Contribution: none

After publish:
  Listing L42: status=PUBLISHED, region=HCM
  Contribution: (HCM, +1)
```

When region changes from HCM to HN:

```text
Old contribution: HCM +1
New contribution: HN +1

Apply correction:
  HCM -= 1
  HN += 1
```

When unpublished:

```text
Remove contribution from current region.
```

### 15.2. Atomicity condition

To avoid re-adding or re-subtracting on retries:

1. Persist `sourceVersion` and the prior contribution.
2. Ignore events whose version is not newer.
3. Compute the delta between old and new contributions.
4. Persist the new contribution and update aggregates in **one transaction or recoverable protocol**.
5. Checkpoint the message after the effect persists durably.

If the contribution ledger and aggregate live in two systems that cannot share a transaction, you can:

- Write canonical per-entity facts and batch/recompute rollups.
- Use outbox/change logs for aggregate updates.
- Use a stream processor with sound state/checkpoint guarantees.
- Reconcile and repair aggregates from source facts.

**An addition/subtraction being mathematically invertible does not make it idempotent when an event delivers twice.**

### 15.3. Data model for reporting

A per-listing fact:

```json
{
  "tenantId": "t17",
  "listingId": "L42",
  "sourceVersion": 19,
  "regionCode": "HN",
  "status": "PUBLISHED",
  "publishedAt": "2026-11-14T09:15:00Z",
  "ownerId": "U71"
}
```

A daily rollup:

```json
{
  "tenantId": "t17",
  "reportDay": "2026-11-14",
  "regionCode": "HN",
  "publishedListings": 2481,
  "sourceWatermark": "opaque-position",
  "computedAt": "2026-11-14T09:16:00Z"
}
```

Reporting **events generated during a day** differs from **listings active at end of day**. Define the exact counting semantics before designing aggregates.

## 16. Metrics That Must Never Be Conflated

| Metric | Meaning | Suggested calculation |
|---|---|---|
| Listings created today | Create events by chosen event/commit time | Count distinct create operations |
| Currently active listings | State at read time | Sum contributions from current facts |
| End-of-day active listings | Snapshot/temporal state at cutoff | As-of snapshot or bitemporal model |
| Successful transactions | Distinct business commitments | Deduplicate by transaction/operation ID |
| Total transaction value | Sum of committed transaction amounts | Authoritative payment/ledger facts only |
| Average listed price | Mean across currently published listings | Compute over current facts, not sum of price edits |
| Search clicks | Valid user events | At-least-once ingestion + idempotent event IDs |
| Unique viewers | Distinct users/devices per policy | Exact sets, distinct aggregates, or approved sketches |

### 16.1. Using "event count" to infer state count fails

A listing is published 3 times and unpublished 2 times. There are 3 `Published` events, yet only 1 currently active listing. Reports must reflect the true business definition.

### 16.2. Monetary calculations

Store money in integer minor units or fixed-precision decimals alongside currency. Never use binary floating point and blindly sum monetary amounts; specify rounding, FX rates, timestamps, and corrections.

### 16.3. "Accurate" reports require an effective timestamp

An "end-of-day Nov 13" report must not casually query live Nov 14 source state. Use snapshots, time-travel/history, or event-time processing with corrections and cutoffs.

## 17. Event Time, Processing Time, and Watermarks

An event can occur at 23:58 yet reach the pipeline at 00:10 the next day because a device lost connectivity.

- **Event time:** when the action occurred per business semantics.
- **Ingestion time:** when the system received the event.
- **Processing time:** when the projector processed the event.
- **Commit time:** when the authoritative source committed.
- **Report cutoff:** timestamp/condition closing the report.

### 17.1. Daily window example

```text
Event E42:
  occurredAt  = 2026-11-13T23:58:00Z
  committedAt = 2026-11-14T00:07:00Z
  processedAt = 2026-11-14T00:10:00Z
```

If the KPI measures "events occurring on Nov 13," `E42` belongs to Nov 13 by event time. If the KPI measures "accepted by the system on Nov 14," `E42` belongs to Nov 14 by commit time.

Never mix definitions inside one dashboard.

### 17.2. What does a watermark tell you?

An **event-time watermark** represents the stream processor's estimate/guarantee of event-time progress under its strategy and assumptions.

Watermarks are neither `now()` nor proof that late events will never arrive afterward. Define allowed lateness and what happens when events arrive past cutoff.

### 17.3. Late events

An event arrives after a dashboard published its report:

- **Correct/retract:** update historical totals and stamp version/`correctedAt`.
- **Late bucket:** record under a "late adjustments" section.
- **Hold finalization:** wait an explicit grace window before closing.
- **Reject/quarantine:** only when business contracts permit.
- **Period close:** after books close, post a journal adjustment in the open period rather than mutating closed history if accounting rules demand it.

Choose according to report semantics, not mere technical convenience.

### 17.4. Backfills and corrections

If an ingestion bug dropped 1,000 transactions from yesterday, backfilling must use operation IDs and correction protocols to avoid double-counting amounts. Never blindly re-increment aggregates when part of the data is already present.

## 18. Dimension Joins and Point-in-Time Snapshots

Reports often join facts with dimensions such as region, product category, owner, or user segment.

### 18.1. Changing dimensions distort historical reports

Suppose a shop moves from Region A to Region B today. If last year's sales report joins against **current region**, Region A's historical sales appear to move to Region B.

Two distinct definitions exist:

- **As-of fact:** region at the time of the transaction.
- **Current attribution:** shop's current region, even for old transactions.

Choose explicitly before building the warehouse.

### 18.2. Slowly Changing Dimensions (SCD)

One method records versioned effective intervals for dimensions:

```text
shopId=U71, region=HCM, validFrom=2025-01-01, validTo=2026-06-01
shopId=U71, region=HN,  validFrom=2026-06-01, validTo=∞
```

For as-of reports, join by the designated event time or commit time. Handle overlapping intervals, corrections, and timezones carefully.

### 18.3. Snapshots and history are distinct datasets

If the source stores only current region without history, you cannot reliably reconstruct regions from a year ago from today's snapshot. Never promise exact historical rebuilds if event logs or temporal records were purged.

## 19. Search: Why Is a Specialized Index Necessary?

Query:

```text
"Apartment with balcony near school"
```

requires tokenization, language normalization, multi-term matching, filters, and relevance scoring. An operational database with primary-key indexes excels at point reads and ordered scans, yet does not natively match a search engine's full-text capabilities.

A search index typically provides:

- **Inverted index:** mapping tokens to matching document lists.
- **Analyzers:** tokenizing, normalizing, lowercasing, and language rules.
- **Relevance scoring:** ranking results by match quality.
- **Keyword fields:** exact filtering on `regionCode`, `status`, `tenantId`.
- **Numeric/date range filters:** price, area, dates.
- **Facets/aggregations:** counts per region, category, price bucket.
- **Autocomplete/suggest:** fast typeahead matches.
- **Highlighting:** matching spans inside text.
- **Pagination/sorting:** deterministic order with tie-breakers.
- **Geo filtering:** depending on product needs and engine support.

### 19.1. Query-optimized search documents

```json
{
  "id": "t17:L42",
  "tenantId": "t17",
  "listingId": "L42",
  "sourceVersion": 18,
  "title": "Apartment with balcony",
  "description": "Bright, near schools",
  "regionCode": "HCM",
  "category": "APARTMENT",
  "priceMinor": 2400000,
  "currency": "VND",
  "status": "PUBLISHED",
  "ownerPublicName": "Poster A",
  "photoUrls": ["/images/listing-L42-cover.webp"],
  "visibility": "PUBLIC"
}
```

This is a **read-optimized document**, not necessarily containing all operational fields. Every added field carries indexing, update, storage, security, and migration costs.

### 19.2. Denormalization has a cost

If an owner renames themselves, thousands of listing search documents may need reindexing. Conversely, looking up owner profiles via API for every search hit hurts search throughput.

Options:

- Store denormalized `ownerPublicName` and reindex on changes.
- Store only `ownerId` and batch-hydrate in the read API.
- Store minimal fields and live-fetch fields requiring ultra-high freshness.

Decide based on **change frequency, fan-out, SLAs, and freshness**.

### 19.3. Analyzers are part of product behavior

Diacritics vs. accent-insensitive Vietnamese search, hyphens, street numbers, brand names, and compound words are search-schema problems. Simply changing a field to `text` does not deliver good search; verify precision, recall, ranking, synonyms, and typo tolerance within supported features.

## 20. Correctness of Search Indexes

Search indexes are usually asynchronous. A listing unpublished at the source may still appear for a few seconds.

### 20.1. Read contracts for search

State explicitly:

- Search results **may lag up to the defined SLO**.
- Each hit can carry `sourceVersion`/`indexedAt` if useful.
- Critical actions (booking/checkout) always **revalidate** at the authority.
- Sensitive fields check permissions at serving time.

### 20.2. Permission filters must never rely solely on a stale index

If a document switches from `PUBLIC` to `PRIVATE`, an unrefreshed index could still return it to unauthorized users.

Mitigations:

- Index only public content and exclude secrets.
- Treat search hits as **candidate IDs** and verify authorization at the source or a strongly revocable authority.
- Maintain security filters/capabilities with strict cache and revocation policies.
- Fail closed whenever permissions on sensitive data cannot be verified.

Never rely on an eventually consistent search index as the sole gate for sensitive access control.

### 20.3. Hiding from results does not mean physically deleted

A delete/unpublish event requires:

- Removing or updating the search document.
- Deleting/expiring cache entries.
- Blocking stale upsert events from resurrecting the listing.
- Handling copies, snapshots, and backups per retention policy.
- Reconciling the index after failures or restarts.

A target `DELETE` timing out does not prove it wasn't deleted. Use event IDs/versions and idempotent deletes.

### 20.4. Search indexes can lag at refresh time

An acknowledged index write is not necessarily immediately searchable depending on refresh semantics. Never equate index ACK with immediate query visibility on near-real-time engines unless the contract guarantees it.

## 21. Reindexing and Search Schema Changes

Analyzer or mapping changes often require creating a new index and reloading data.

### 21.1. Versioned index workflow

```text
listings-search-v1   <-- alias listings-search
listings-search-v2   <-- backfilling
```

Steps:

1. Define v2 mappings and analyzers.
2. Create index v2 without serving live traffic yet.
3. Snapshot/backfill source data into v2.
4. Replay events from the aligned join point.
5. Enforce source version guards and tombstones.
6. Compare counts, field coverage, sample relevance, and permissions.
7. Verify v2 meets the lag SLO.
8. Switch the alias / read routing to v2 using supported engine mechanisms.
9. Monitor p99 latency, errors, and search results.
10. Keep v1 long enough for rollback, then retire per procedure.

### 21.2. Alias swaps do not atomically switch the whole system

An alias swap can be atomic inside the search cluster per engine API, yet clients pointing directly to the old index name, caches, and read services may hold old state. Plan end-to-end rollouts.

### 21.3. Search relevance needs dedicated acceptance tests

Equal document counts do not prove identical relevance. Keep a representative query suite checking:

- Expected top hits.
- Tenant/status filters.
- Price/date ranges.
- Synonyms and diacritics.
- Facet counts.
- Sort tie-breakers.
- Exclusion of revoked content.

### 21.4. Update v19 arriving before snapshot v17

If v19 is a tombstone and v17 arrives late, the new index must not resurrect the listing. Sinks must guard versions and tombstones during backfills rather than deleting documents and forgetting their versions.

## 22. A Projection for Application Listing Cards

A screen displays:

```text
[Avatar]
Listing title
Price
Region
Owner name
Status
Like count
```

Source data spans multiple owners:

```text
Listings: listingId, title, price, region, ownerId
Users: ownerId, publicName, avatar
Reactions: listingId, likeCount
Images: listingId, coverUrl
```

Synchronous API composition might:

1. Query 20 listings.
2. Query 20 owner profiles.
3. Query 20 images.
4. Query 20 like counts.

Executing 60+ sequential requests raises latency and cost. You can batch requests into fewer calls, or use a pre-joined read projection:

```json
{
  "PK": "OWNER#U71",
  "SK": "UPDATED#2026-11-14T09:10:01Z#LISTING#L42",
  "listingId": "L42",
  "title": "Apartment with balcony",
  "priceMinor": 2400000,
  "currency": "VND",
  "regionCode": "HCM",
  "coverUrl": "/images/L42.webp",
  "ownerPublicName": "Poster A",
  "likeCount": 85,
  "listingVersion": 18,
  "ownerVersion": 7,
  "reactionVersion": 28
}
```

### 22.1. Multi-source read models must track per-source versions

There is no single `version=18` spanning everything when each service keeps its own sequence. Store:

- `listingVersion`.
- `ownerVersion`.
- `reactionVersion`.
- `imageVersion`.

Targets must apply versions **per source entity/field owner** rather than comparing one latest timestamp to discard events from other sources.

### 22.2. Which fields need live lookups?

- Title/cover tolerate a few seconds of lag.
- Like count tolerates more lag.
- Price/availability at confirmation must be checked at the source.
- Sensitive permissions/private statuses need strict guards.

Do not force one uniform freshness SLO onto every field of a card.

### 22.3. Sorting by mutable fields

If the read key is `updatedAt#listingId`, updating a listing's price moves its position in the list. The projector must remove/move the old key entry rather than only inserting a new one—otherwise duplicate cards appear for the same listing.

Maintain a `listingId -> currentReadKey` mapping or an idempotent delete/insert protocol with matching atomicity and recovery.

## 23. Designing Keys and Indexes for Read Models

A projection only pays off when tailored to **real access patterns**.

Two example APIs:

```http
GET /v1/users/U71/listings?limit=20
GET /v1/listings/L42
```

They likely call for two distinct query layouts:

```text
ByListingId:
  PK = tenantId#listingId
  value = full listing card

ByOwner:
  PK = tenantId#ownerId
  SK = updatedAt#listingId
  value = compact listing card
```

### 23.1. One table need not serve every query

- Point lookups by listing ID fit a unique key.
- Owner lists need grouping/indexing by owner.
- Category/region feeds need secondary keys or another read model.
- Search relevance needs a search index.
- Time-series reporting needs facts/OLAP models.

Never force one shard/partition key into a "universal key" if it forces other queries into cluster-wide scans.

### 23.2. Denormalization costs

Changing `ownerPublicName` can trigger updates across hundreds of card documents. Weigh options:

- Store names directly on cards and accept update fan-out.
- Store only `ownerId` and batch-hydrate on reads.
- Snapshot owner name at posting time if business rules permit.
- Cache profiles separately with explicit TTL/freshness contracts.
- Materialize owner/card joins via stateful stream processors.

### 23.3. Cross-service events lack a single shared version

`ListingUpdated(L42,v18)` and `UserUpdated(U71,v7)` are two independent sequences. A read projector must never reject `UserUpdated(v7)` simply because `listingVersion=18` exceeds 7.

Store a per-source version map:

```json
{
  "listingId": "L42",
  "versions": {
    "Listing:L42": 18,
    "User:U71": 7,
    "Reaction:L42": 28
  }
}
```

Furthermore, when relationships change (listing transfers owner from `U71` to `U72`), the projector must resolve the new owner join/version and clean up data from the old owner—never compare numbers blindly while ignoring **membership changes**.

### 23.4. Materialized joins can lag asymmetrically

If an owner-change event arrives before the new owner's profile event, the card may briefly lack the new owner's name. A good read model defines:

- Whether placeholders are shown.
- When to fetch from the authority.
- Whether to delay publishing until joins complete.
- How long stale reads are tolerated.
- How missing dependencies are detected and retried.

**Eventual consistency is a UX state to design intentionally**, not merely a footnote in database docs.

## 24. Caching: Faster Reads, One More Async Layer

Caches like Redis, in-process caches, or CDNs accelerate reads, yet **cache correctness is also a synchronization problem**.

### 24.1. Cache-aside

```text
GET listing L42:
  1. Read cache.
  2. On miss, read source/read model.
  3. Set cache with TTL.
  4. Return data.
```

**Pros:** simple, minimal write coupling.

**Cons:** cache-miss stampedes, stale entries, races between read fills and invalidations.

### 24.2. Write-through

The write path updates both DB and cache under one protocol. Yet without a shared transaction across both stores, naive "write-through" still suffers dual-write gaps. Treat the cache as derived and always recoverable from the source.

### 24.3. Write-behind

The app ACKs after writing to a cache/queue and flushes asynchronously to the authoritative store. While valid for specific workloads, **never confuse a cache ACK with a durable DB commit** unless the failure model explicitly accepts it.

### 24.4. Race between cache fill and invalidation

```text
T0 Request R1 misses cache, reads source v17.
T1 Source updates to v18.
T2 Invalidation for L42 runs; cache is empty.
T3 Slow R1 finishes and SETs cache = L42 v17.
```

The cache was invalidated and immediately refilled with stale data.

Mitigations:

- Store `sourceVersion` in cache entries; accept only newer versions.
- Conditional cache fills / CAS where supported.
- Short TTLs and fallbacks per contract.
- Versioned cache keys (`listing:L42:v18`) with controlled pointers.
- Direct source reads or session watermarks for freshness-critical endpoints.

### 24.5. Cache TTL is not an automatic freshness SLO

A 60-second TTL does not cap staleness at 60 seconds if the source read filling the cache was already stale, invalidation queues lagged, or clients cached responses longer. Measure **end-to-end lag from commit until the API returns the new version**.

### 24.6. Caches must never retain revoked access indefinitely

Cached responses holding personal data or private listings must be scoped by tenant, user, and permissions, bounded by TTLs, and revocable/fail-closed when sensitive.

## 25. Freshness: From Source Commit to Query Visibility

A write commits at \(T_c\), and the projection finishes at \(T_p\):

\[
PropagationLag=T_p-T_c
\]

This measures processing lag for **one specific change** assuming reliable, synchronized clocks. In practice, measuring lag by stream position or commit watermark is often more accurate than subtracting wall-clock timestamps across hosts with skew.

### 25.1. APIs should publish a consistency contract

| Contract | Meaning | Typical implementation |
|---|---|---|
| **Authoritative point read** | Reads at DB's committed consistency level | Query source |
| **Read-your-writes** | User who just wrote sees that version | Source fallback, session tokens, wait-for-projection |
| **Bounded staleness** | Lag stays within a defined ceiling | Lag monitoring, fallback/reject if exceeded |
| **Eventually consistent search** | Results may lag, converge eventually | Search index, async projectors |
| **As-of report** | Accurate at a specified cutoff | Snapshot/fact history + watermark |
| **Best-effort cache** | No real-time freshness promise | Cache-aside/TTL, warnings if needed |

### 25.2. Read-your-writes via source version

After an update:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "listingId": "L42",
  "sourceVersion": 18,
  "status": "PUBLISHED",
  "searchVisibility": "PENDING_INDEX"
}
```

When the user opens the page:

```http
GET /v1/listings/L42?minVersion=18
```

The read API can:

1. Query the projection.
2. If `projection.sourceVersion >= 18`, return the projection.
3. If older, wait briefly (bounded) for catch-up.
4. On deadline expiry, query the authoritative source or return a clear `PENDING_SYNCHRONIZATION` status per contract.
5. Never return v17 masquerading as v18 without disclosure.

**Never confuse `minVersion` with a universal version across all sources** when views join multiple services; use structured session tokens or watermarks instead.

### 25.3. Search may not immediately find a newly published listing

Right after `POST /listings/L42/publish` commits, searching may not show `L42` yet. The UX can display:

> "Your listing has been saved and is updating into search results."

Never tell the user "publish failed" when the authoritative update succeeded.

### 25.4. Hard invariants never read from stale projections

Checkout/booking must never decide availability solely from search or read caches. Execute a conditional mutation at the authoritative source:

```text
RESERVE listing L42
WHERE currentStatus=PUBLISHED
  AND availableSlots>=1
  AND sourceVersion matches business precondition
```

Read projections support discovery, while **write decisions** follow rules at the authority.

## 26. Difference Between "Fast" and "Accurate" Reports

One dashboard returns in 100 ms with 3-day-old data. Another takes 20 seconds while guaranteeing exactness through yesterday's watermark.

Distinguish at least three dimensions:

1. **Query latency:** how fast numbers return.
2. **Freshness:** up to which point changes are included.
3. **Correctness/completeness:** calculated accurately, completely, free of duplicates, and matching KPI definitions.

### 26.1. Reports need accompanying metadata

```json
{
  "report": "dailyPublishedListings",
  "reportDay": "2026-11-13",
  "generatedAt": "2026-11-14T01:10:00Z",
  "sourceCutoff": "2026-11-14T00:00:00Z",
  "sourceWatermark": "opaque-stream-position",
  "isFinal": false,
  "correctionsPending": 3,
  "data": [
    {"regionCode": "HCM", "count": 2481},
    {"regionCode": "HN", "count": 1202}
  ]
}
```

### 26.2. Never mark a report final while data is still arriving

An event-time window may still be within its late-arrival allowance, or batch reconciliation may still be running. Label the report `PROVISIONAL` instead of `FINAL`.

### 26.3. Business facts can change retroactively

A refund arriving after monthly revenue closed may require:

- Adjustment in the original month.
- Adjustment in the current open period.
- Separate gross/refund/net columns.
- Revision/cutoff annotations.

Never "delete" refunds to keep past numbers pretty, and never silently mutate closed reports if accounting requires audit trails.

## 27. Never Let Failing Projectors Break the Transactional Write Path

If the search engine slows down, write APIs must not block transaction commits waiting for search indexing unless explicitly contracted.

### 27.1. Isolate failures by boundary

```text
Operational DB: healthy.
Event broker: 30-minute backlog.
Search index: throttling.
Report warehouse: offline.
Read model: caught up with source.
```

In this state:

- Core writes proceed while outbox/logs have capacity.
- Search degrades gracefully per API policy.
- Reports temporarily pause updates.
- UI read models continue serving.
- Backlogs must be bounded so the source never runs out of disk.

### 27.2. Retries and backoff

Projectors need:

- Exponential backoff with jitter.
- Retry budgets and deadlines.
- Adaptive batching and concurrency.
- Circuit breakers / admission control when sinks throttle.
- Idempotent application on retries.
- Checkpointing only after durable commits.
- Alerts when lag or retention gaps breach SLOs.

### 27.3. Poison events

An event with an unknown schema or malformed payload can crash consumers in an endless loop, stalling the entire partition.

Strategy:

1. Separate transient errors from schema/data errors.
2. Quarantine the event with rich debugging metadata.
3. Depending on ordering contracts, pause the partition or skip while recording the gap.
4. Route to a DLQ if appropriate; **a DLQ alone is not a complete solution**.
5. Maintain runbooks to fix schemas, replay, or backfill.
6. Never mark the stream "complete" while business changes remain missing.

### 27.4. Never skip critical events and advance the offset blindly

Skipping `ListingDeleted(v19)` while leaving `v18` visible leaves deleted items searchable. For privacy/security events, fail closed on the document or halt serving the affected partition.

## 28. Reconciliation: Proving Projections Reflect the Source

Asynchrony means data **may** lag; it does not permit permanent divergence.

Run periodic or alert-triggered *reconciliation*.

### 28.1. Compare at the same logical cutoff

If the source is at \(W_2\) while the target is at \(W_1\), direct count comparisons differ due to lag rather than corruption.

You need:

- A consistent snapshot/as-of watermark at the source.
- A target holding all relevant changes up to that watermark.
- Identical filters, tenants, deletion rules, timezones, and KPI definitions.
- Comparison logic resilient to benign schema/serialization differences.

### 28.2. Levels of reconciliation

**Level 1 — Counts:** active records per tenant/category. Cheap to measure, yet masks simultaneous missing and duplicate records.

**Level 2 — Sampling:** random/weighted checks of records, fields, and `sourceVersion`.

**Level 3 — Partition checksums:** canonical hashes/digests per bucket at a cutoff. Define canonicalization strictly so identical semantics never produce mismatched bytes.

**Level 4 — Full scan/rebuild:** when high assurance is needed or broad skew is detected.

### 28.3. Reconciliation algorithm pattern

```text
for each tenant and data range:
    source = snapshotOfAuthoritativeState(cutoff)
    target = queryProjectionAtEquivalentWatermark(cutoff)

    missing = source.keys - target.keys
    unexpected = target.keys - source.keys
    mismatched = compareFieldsAndVersions(source, target)

    enqueueRepair(missing, unexpected, mismatched)
```

If the target lacks as-of queries, pause apply briefly per partition, compare against a shadow index, or compare against an exported snapshot stamped with exact source revisions.

### 28.4. Repairs must also be idempotent

A repair job can race with live CDC events. Enforce `sourceVersion` guards or read-from-current-source policies—never let a v17 repair snapshot overwrite a live v19 update.

### 28.5. Data quality KPIs

- Missing-record rate.
- Field-mismatch rate.
- Unexpected/orphan record count.
- Unapplied delete count.
- Stale-version record count.
- Repaired events and mean time to repair.
- Out-of-tolerance report aggregate rate.
- Reconciliation backlog size and oldest age.

## 29. Pipeline Failure and Recovery Matrix

| Incident | Symptom | Mitigation |
|---|---|---|
| API committed, publish not yet sent | Outbox backlog | Publisher replay |
| Broker received event, publisher lost ACK | Duplicate events | Idempotent consumers |
| Projector crashed before target commit | Checkpoint did not advance | Redelivery/retry |
| Projector committed target, broker ACK lost | Duplicate events | Dedup / version guard |
| Reordered events | Stale overwrite risk | Per-aggregate version/CAS |
| Snapshot arrived after CDC | Regression v18 → v17 | Version-aware backfill |
| CDC log retention expired | Resume failed / gap | Full rebuild + catch-up protocol |
| Search mapping changed | Incompatible index | Build versioned index, alias cutover |
| Warehouse slowed down | Report freshness lag grows | Scale / batch / backpressure |
| Cache invalidated then stale-filled | Stale value returns | Version-aware cache fill |
| Delete event lost | Deleted record still visible | Delete reconciliation; fail closed if needed |
| Unknown event schema | Consumer poisoned | Quarantine, schema migration, replay |
| Owner/profile updated | Stale cards | Reprojection fan-out or live hydration |
| Duplicate report increment | Inflated counts | Atomic fact ledger / recompute |
| Client retried same command | Multiple business writes | Source-level idempotency |
| Multi-region write conflicts | Two owners update same field | Ownership / consistency / conflict policy |
| Restored old index snapshot | Lost or resurrected data | Snapshot + CDC/cutoff, tombstones |
| Ignored DLQ backlog | Persistent projection gaps | Alerts, runbooks, repairs |

### 29.1. Separate two meanings of "done"

A broker-ACKed message does not guarantee business projections succeeded if a consumer ACKed prematurely. And a projection holding the latest item does not guarantee complete historical coverage.

Track *lag*, *completeness*, and *semantic correctness* separately.

## 30. Event Schema Evolution and Backward Compatibility

When the source evolves from:

```json
{
  "eventType": "ListingUpdated",
  "schemaVersion": 1,
  "price": 2400000
}
```

to:

```json
{
  "eventType": "ListingUpdated",
  "schemaVersion": 2,
  "priceMinor": 2400000,
  "currency": "VND"
}
```

older consumers may not understand `priceMinor`.

### 30.1. Define schema compatibility

Strategies:

- Consumers support multiple event versions.
- Producers dual-publish during transition if designed safely.
- Upcasters convert v1 events deterministically into internal canonical v2 events.
- Schema registries / contract tests validate field types and required vs. optional fields.
- Shadow consumers populate a new read model before cutover.

### 30.2. Even "adding an optional field" can break things

A new optional field can cause consumers to:

- Overwrite defaults incorrectly.
- Drop fields on full-document replacements.
- Accidentally index PII.
- Auto-map fields with the wrong data type.
- Alter reporting dimensions.

Verify **semantics and privacy**, not just JSON parsing.

### 30.3. Old events outlive old code

To replay last year's history, last year's schemas must still decode or upcast cleanly. Never strip all v1 decoders the moment producers move to v2 while logs and backups still hold v1.

### 30.4. Event IDs and revisions across migrations

If a rebuilt producer re-emits already-processed events under different IDs, projections can double-count. Preserve stable business identity and replay rules so schema upgrades never accidentally mint duplicate logical events.

## 31. Deleting Data from Every Derived System

A deletion at the source may need to propagate to:

- Search indexes.
- Read projections.
- Redis / in-process / CDN caches.
- Warehouses / BI.
- Object storage and exports.
- Offline mobile clients.
- Reprocessing logs.
- Backups per retention policy.
- External analytics vendors that received data.

### 31.1. Source deletion does not delete projections automatically

```text
Source: Listing L42 deleted v19.
Search: still holds L42 v18.
Read model: still holds L42 v18.
Cache: L42 v17.
Report: still counts L42 in daily metrics.
```

You need **deletion propagation** plus explicit rules for anonymized aggregates/history (erasing PII does not always mean deleting anonymized statistical counts, depending on legal and business rules).

### 31.2. Tombstones and versions prevent resurrection

If delete v19 processes before stale update v18, the sink must reject v18 afterward. Retain tombstones or deletion ledgers at least across the replay window of stale updates, or verify current authority versions.

### 31.3. Tombstone TTL is a correctness decision

Purging tombstones while old CDC events or snapshots can still replay lets deleted records reappear.

### 31.4. Right to erasure and backups

Personal data erasure must guard against resurrection after backup restores. Maintain deletion ledgers, suppression lists, or restore-time re-erasure workflows per policy and regulation.

**A published `Deleted` event** does not prove every external sink erased the record. Per-sink acknowledgments, audits, and reconciliation may be required.

### 31.5. Search snippets can still leak deleted data

Cached highlights, autocomplete suggestions, and facet terms may retain sensitive keywords after documents disappear. Audit all query surfaces, not just point lookups.

## 32. Multi-Tenant Isolation, Authorization, and Security

A shared multi-tenant projection is fast yet risks severe leaks if queries omit `tenantId`.

### 32.1. Every record needs explicit scoping

A key:

```text
listingId = L42
```

is insufficient if IDs are not globally unique or reads are user/tenant-scoped. Use:

```text
(tenantId, listingId)
```

across sources, events, projections, and index filters per contract. Never concatenate tenants with ambiguous delimiters prone to collisions.

### 32.2. Query-time authorization

A Search API may add:

```text
tenantId=t17 AND visibility=PUBLIC
```

yet that is insufficient when visibility depends on group memberships or immediate revocations. Revalidate permissions against an authoritative source rather than trusting stale indexed ACLs blindly.

### 32.3. Data minimization

If search needs only public titles and prices, never index phone numbers, government IDs, or bank accounts. Strip sensitive fields as early in the pipeline as possible.

### 32.4. Copies have their own compliance lifecycle

- Encryption at rest and in transit.
- RBAC/ABAC and access logs.
- Backup retention.
- Data residency and region constraints.
- Deletion compliance.
- Secret management.
- Schema audits.
- Lineage and third-party export controls.

**Derived data is still real data**, even though it is technically rebuildable.

## 33. Multi-Region: Replication and Projections Across Regions

A source may run in one region while read projections run in multiple regions to cut latency.

```text
Source region A
  -> event stream
    -> Search region A
    -> Search region B
    -> Read model region C
```

### 33.1. Latency and freshness vary by region

WAN delays, broker availability, and partitions can leave Region B behind Region A. APIs must specify when stale reads are allowed vs. when to fall back to the authoritative region.

### 33.2. Multi-writer requires a conflict policy up front

If both Region A and Region B accept offline edits to Listing `L42`:

- Is there a global authoritative ordering?
- Is ownership partitioned by tenant/key?
- LWW or custom merge?
- Are any invariants non-mergeable?
- Can event versions from two regions even be compared?

A projection cannot invent global total order out of client timestamps when the source provides none. **Resolve conflicts at the source, or define an explicit merge protocol.**

### 33.3. Never fire side effects from tentative state

A listing marked "sold" in Region A may be tentative under multi-writer mode. Emitting a global confirmation email from a tentative event forces apologies and compensation if conflict resolution picks another winner. Separate authoritative committed events from tentative local events.

### 33.4. Data residency

Never replicate full PII into every search region just to shave 20 ms off latency when legal or business policy forbids it.

## 34. Capacity and Throughput Planning for Pipelines

Suppose the source emits:

- 4,000 change events/second during sustained peak.
- Average 1.5 KB payload/event (1 KB = 1,000 bytes, excluding metadata).
- Three consumers: search, reporting, read model.
- Broker retains raw events for 3 days under policy.

Daily raw event payload volume:

\[
4.000 \times 1.500 \times 86.400
=518.400.000.000\text{ bytes}
\]

That is roughly **518.4 GB/day** (decimal units), before compression, headers, replication, indexes, and overhead.

Three consumers reading the same stream generate nominal input payload of roughly:

\[
3\times518{,}4=1.555{,}2\text{ GB/day}
\]

This is not automatically raw network bytes: caching, compression, broker locality, and topology affect actual traffic.

### 34.1. Backlog after a 2-hour outage

With 4,000 incoming events/s and a sink down for two hours:

\[
Backlog=4.000\times7.200=28.800.000\text{ events}
\]

On recovery, the sink must process incoming traffic **plus** the backlog. If workers sustain only 4,000/s, the backlog **never shrinks** while input holds at 4,000/s.

If the sink sustains 10,000/s while input stays at 4,000/s, net drain is 6,000/s ignoring retries and other overhead:

\[
28.800.000/6.000=4.800\text{ s}=80\text{ minutes}
\]

You must provision **catch-up headroom** and sufficient log retention rather than sizing only for steady-state input rates.

### 34.2. Fan-out from dimension updates

One user changes their display name and owns 50,000 listings. If every search card embeds the owner's name, one profile event triggers **50,000 index updates**. Budget amplification for dimension changes, not just listing edits.

### 34.3. Power and pitfalls of batching

Writing 100 index documents via one bulk API beats 100 individual HTTP calls, yet each item in the bulk response can succeed or fail independently. Parse per-item outcomes, retry only failures, and preserve version/idempotency guards.

### 34.4. Avoid unbounded concurrency

When search returns `429`/throttles, adding unbounded threads only swells memory backlogs and p99 latency. Use bounded queues, rate limits, adaptive concurrency, and backpressure.

## 35. Technology-Specific Considerations

### 35.1. MongoDB

A topology might combine:

- Source collection with `version`/`updatedAt`.
- Change Streams for committed mutations.
- Transactional outbox for domain events.
- Denormalized read collections.
- External search/warehouse consumers.

**Watch out for:** read concern, write concern, Change Stream resume tokens, oplog retention, and deployment-scoped transactions. A MongoDB update and an OpenSearch write do not become atomic just by sharing an API handler.

Pseudocode outbox transaction:

```javascript
await session.withTransaction(async () => {
  const update = await listings.updateOne(
    {
      _id: "L42",
      tenantId: "t17",
      version: 17
    },
    {
      $set: { priceMinor: 2400000 },
      $inc: { version: 1 }
    },
    { session }
  );

  if (update.matchedCount !== 1) {
    throw new Error("VERSION_CONFLICT");
  }

  await outbox.insertOne({
    _id: "Listing-L42-v18",
    tenantId: "t17",
    aggregateId: "L42",
    aggregateVersion: 18,
    eventType: "ListingPriceChanged",
    priceMinor: 2400000
  }, { session });
});
```

This illustrates two changes inside one transaction; production also needs duplicate operation-ID handling, transient transaction retries, and unknown-commit resolution. **Never publish broker events or call external HTTP APIs inside a retryable transaction callback.**

### 35.2. DynamoDB

Options include:

- Base table with `PK/SK` matching command access patterns.
- `TransactWriteItems` to combine conditional writes within transaction scope.
- DynamoDB Streams to observe changes.
- GSIs or separate tables for read patterns.
- External consumers updating search/OLAP.

Streams have specific retention, ordering, and replay semantics; never assume an arbitrarily long offline consumer can resume from the stream. `ConditionExpression` and transactions do not extend to external search engines.

### 35.3. Cassandra

Multiple query-driven tables:

```text
listings_by_id
listings_by_owner
listings_by_region
```

Tables holding duplicated data require an explicit sync and reconciliation protocol. Cassandra partitioning and consistency levels do not give atomic multi-partition writes across all scenarios. Never misinterpret `BATCH` statements as general distributed ACID transactions.

Cassandra CDC depends on deployment, release, and consumer design. Distinguish CDC events, materialized views, and application-maintained read tables.

### 35.4. Redis

Redis fits caching, counters, and select read patterns within design limits. However:

- Cache-aside requires invalidation/versioning strategies.
- Redis Streams provide consumer groups and pending lists with persistence-dependent durability.
- Redis Pub/Sub is not a durable replay log like Kafka.
- Redis Cluster hash slots constrain multi-key atomic operations.
- Single large or hot keys still hit throughput ceilings.

Never treat a Redis cache as an authoritative payment/order ledger simply for low latency.

### 35.5. Kafka and stream processors

Kafka commonly provides event logs, consumer groups, and partition-based ordering. Note:

- Ordering holds per partition, not topic-wide by default.
- Consumer offsets do not prove external sinks committed.
- Broker transactions / exactly-once processing apply within defined bounds.
- Topic retention, compaction, and tombstones affect rebuilds.
- Schema compatibility and key partitioning matter during upgrades.
- Stream processor state stores also need checkpoints and recovery.

### 35.6. Elasticsearch/OpenSearch

Search indexes excel at inverted search, range filters, relevance, and faceting. However:

- Indexing is usually near-real-time, not instantaneously searchable.
- Bulk writes can partially fail.
- Stale and out-of-order updates must be guarded.
- Mapping/analyzer changes may require reindexing.
- Deep pagination / `search_after` and PIT have specific rules.
- Security trimming and delete propagation are mandatory when indexing access-controlled data.

### 35.7. Warehouses / OLAP

Targets like ClickHouse, BigQuery, or analytical warehouses optimize large scans and group-bys. Never use them as transactional sources of truth for bookings or inventory checks when they are not engineered for those invariants.

## 36. SQL Examples for Facts and Daily Reports

Even when operational data lives in NoSQL, reporting targets often use SQL/OLAP. Fact tables are built from authoritative events with deduplication and versioning.

A **simplified** canonical table:

```sql
CREATE TABLE listing_facts (
    tenant_id       VARCHAR(100) NOT NULL,
    listing_id      VARCHAR(100) NOT NULL,
    source_version  BIGINT NOT NULL,
    region_code     VARCHAR(20),
    status          VARCHAR(30),
    published_day   DATE,
    PRIMARY KEY (tenant_id, listing_id)
);
```

This table stores only **current state** of each listing, not full history. For daily as-of reports, store temporal history or dated snapshots.

Query current published counts:

```sql
SELECT
    tenant_id,
    region_code,
    COUNT(*) AS published_listing_count
FROM listing_facts
WHERE status = 'PUBLISHED'
GROUP BY tenant_id, region_code;
```

### 36.1. Why `COUNT` over current facts differs from event counts

A listing published, unpublished, and published again is still **one currently published listing**. Counting three `ListingPublished` events gives the wrong answer.

### 36.2. As-of history

For "how many listings were published at the end of each day," use temporal records or point-in-time snapshots:

```text
listing_id, valid_from, valid_to, status, region_code
```

Define clear interval semantics for late source commits, event-time corrections, and retroactive edits.

### 36.3. SQL dialects vary

DDL and date functions differ across analytical engines; snippets illustrate logic only. In production, choose proper types, partitioning, and clustering keys—especially for high-rate ingestion, updates, and deduplication.

## 37. Pagination, Sorting, and Search in Read Projections

A listing feed:

```text
ORDER BY updatedAt DESC, listingId DESC
```

needs a **deterministic total order** via a unique `listingId` tie-breaker. Sorting only by `updatedAt` risks duplicates or skipped items whenever timestamps tie.

### 37.1. Offset vs. keyset pagination

- `skip 1000 limit 20` shifts positions during inserts and deletes.
- Keyset/seek cursors on `(updatedAt, listingId)` stay far steadier for feeds.
- If the sort field itself mutates between requests, items can still cross cursor boundaries.
- Explicitly define live-feed vs. snapshot-paginated contracts.

### 37.2. Search-specific pagination

Search engines support `search_after` and point-in-time (PIT) contexts to stabilize paging where supported. Never use deep raw offsets while assuming results stay static across index refreshes.

### 37.3. Query fan-out across sharded data

Queries lacking a shard/partition key fan out across nodes. Search relevance merges Top-K across shards; read models should align keys to avoid scatter-gather.

### 37.4. Cursors also carry versions and authorization

API cursors should bind:

- Tenant/principal scope.
- Query, filters, and sort order.
- Last returned key(s).
- Projection/index version or PIT reference if needed.
- Expiration.
- Signature / opaque encoding.

Never let clients tamper with a cursor to read another tenant or bypass authorization.

## 38. Complete Lifecycle: Creating, Updating, and Deleting a Listing

Consider listing `L42` in tenant `t17`.

### 38.1. Creating a listing

```text
1. Client POST /listings (operationId=create-L42).
2. Write service creates source record L42 v1 via transaction/condition.
3. Outbox stores ListingCreated(L42,v1).
4. API returns 201 with sourceVersion=1.
5. Publisher emits E1.
6. Search projector indexes L42.
7. Read projector creates card L42.
8. Reporting projector writes canonical fact L42.
```

If the API response drops, the client retries with the same `operationId`; `L43` is never created. If the broker redelivers `E1`, consumers neither create two cards nor double-count metrics.

### 38.2. Changing price

```text
1. Source moves v7 -> v8, price=2_400_000.
2. Event E8 emits to all three consumers.
3. Search index applies new price if version is newer.
4. Read projection updates card v8.
5. Report fact updates price at v8 if KPI requires it.
```

If a snapshot rebuild tries writing v7 after E8 applied, target version guards block regression.

### 38.3. Switching visibility to private

```text
1. Source v9: visibility=PRIVATE.
2. Search may briefly retain public v8.
3. Search API must protect sensitive content using source permissions.
4. Projectors remove/update index and caches.
5. Metrics measure revocation propagation lag.
```

### 38.4. Deleting

```text
1. Source commits delete v10, keeping deletion marker per policy.
2. Outbox/CDC emits delete v10.
3. Search deletes/tombstones, blocking late v9 from resurrecting.
4. Read model deletes card and updates owner listing index.
5. Report applies correction to current counts.
6. Cache invalidated or version-bounded.
7. Reconciliation sweeps remaining copies.
8. Backup/retention processes enforce policy.
```

### 38.5. Failover right at consumer commit

```text
Consumer A applies E10 -> search confirms delete.
Consumer A crashes before broker ACK.
Consumer B receives E10.
```

B must recognize `E10` already applied or perform an idempotent delete guarded by source version—never recreate the listing or corrupt counters.

## 39. Zero-Downtime Projection Rebuilds and Rollouts

Rebuilding projections is an **essential capability**, not just emergency firefighting.

### 39.1. Reasons to rebuild

- Index mappings or analyzers changed.
- Projector bug left missing fields.
- CDC gap exceeded retention.
- New historical fields need backfilling.
- KPI calculation logic changed.
- Denormalization strategy evolved.
- PII erased after retention changes.
- Search provider or warehouse migration.

### 39.2. Shadow rebuild lifecycle

1. Record new schema/projection version.
2. Provision new target `read-model-v2` or `search-v2`.
3. Capture CDC join offset/point per protocol.
4. Backfill from source snapshot.
5. Catch up live updates and deletes.
6. Enforce same-key source version guards.
7. Reconcile counts and field-level samples.
8. Verify query correctness, p99 latency, and security.
9. Run shadow reads / small canary traffic where appropriate.
10. Switch routing / search alias.
11. Keep rollback ready and monitor post-cutover.
12. Retire old model only once zero readers remain.

### 39.3. Backfills can overload the source

Scanning 100 million records simultaneously spikes CPU and I/O on the transactional DB. Throttle scans, checkpoint by ranges, schedule off-peak, or use supported snapshot/export mechanisms.

### 39.4. Replays must never trigger unintended side effects

If a projector both updates reports and emails "Listing published," replaying the full event log resends two-year-old emails.

**Rebuilding projections** and **dispatching business side effects** must be separate paths with explicit idempotency and feature guards.

### 39.5. KPI algorithm changes require versioning

Report v1 measures revenue on `OrderPaid`; v2 measures on `PaymentCaptured`. Numbers will differ. Document definitions, schemas, cutoffs, and when dashboards switched—never silently change numbers without explanation.

## 40. Metrics and SLOs for Derived Data Systems

| Metric | Question |
|---|---|
| `source_committed_events_per_sec` | How many changes is the source emitting? |
| `outbox_oldest_unpublished_age` | Which publish intent is stuck longest? |
| `consumer_lag_offsets` | How many positions behind is the consumer? |
| `projection_last_applied_source_position` | How far has the target caught up? |
| `projection_freshness_age` | Age of served version relative to source? |
| `projector_error_rate` | How many events fail processing? |
| `dlq_oldest_age` | How long has the oldest failed event sat in DLQ? |
| `events_replayed_or_duplicate` | How frequent are redeliveries/duplicates? |
| `stale_version_rejected` | How many stale updates did guards reject? |
| `missing_source_versions` | Are there gaps in streams needing completeness? |
| `source_target_count_delta` | Record count delta at identical cutoffs? |
| `source_target_field_mismatch` | Field mismatch rate in samples/scans? |
| `deletion_propagation_lag` | How long until deletes/revocations hit sinks? |
| `search_refresh_lag` | Delay from index write to searchable visibility? |
| `search_result_revalidation_fail` | How many search hits failed revalidation? |
| `read_projection_p99_ms` | Do read APIs meet latency SLOs? |
| `report_completion_lag` | Have reports reached expected watermarks? |
| `late_event_adjustments` | How many post-cutoff corrections arrived? |
| `backfill_remaining_bytes` | How much rebuild work remains? |
| `index_bulk_item_failure_rate` | Rate of bulk partial failures? |
| `materialization_write_amplification` | Sink writes triggered per source change? |
| `cache_stale_fill_rejections` | How many stale cache fills were blocked? |
| `privacy_delete_incomplete_count` | Deletions missing from required sinks? |

### 40.1. Do not measure lag only by "last event processed"

A quiet source for one hour inflates `now - lastEventTime` even when consumers are caught up. Conversely, a consumer processing one fresh event while another partition stays wedged looks healthy by timestamp alone.

Measure **per-partition/stream lag**, source high-water marks, and the age of the oldest unprocessed event.

### 40.2. Tie SLOs to use cases

Illustrative targets:

```text
Search visibility: 99% of published listings visible within 30 seconds.
Read cards:       99.9% of updates reflected within 5 seconds.
Daily reports:    Complete through cutoff by 02:00 UTC.
Sensitive delete: Never serve unauthorized records after revocation.
```

These are **illustrative SLOs** only. Privacy and security SLOs often demand synchronous guards rather than eventual targets.

### 40.3. Freshness must never hide correctness bugs

An index with 0-second lag that silently misses 5% of listings from a CDC gap is broken. Dashboards must display **latency, freshness, completeness, and business invariant violations** together.

## 41. Choosing Architecture Complexity to Match Real Needs

| Scale / requirement | Practical direction |
|---|---|
| Small app, few queries | Query source directly with proper indexes |
| Several screens needing joined data | API composition with batching and cache |
| Lists needing fast targeted reads | Denormalized read table/collection |
| Serious full-text/geo/faceted search | Search engine with async index projector |
| Daily dashboards | Batch ETL/ELT to OLAP/warehouse |
| Near-real-time, multiple sinks | Outbox/CDC + broker + projectors |
| Frequent backfills/rebuilds | Versioned projections + snapshot/log protocol |
| Exact historical reporting | Temporal facts/snapshots, event time, corrections |
| Multi-region offline conflicts | Ownership / conflict resolution / CRDT per invariant |
| Immediate permission revocation | Authoritative checks / fail closed, never stale index alone |

### 41.1. Never add technology just because you can

Estimate:

- Source writes/second.
- Number of query/read patterns.
- Dataset size and retention.
- Freshness SLAs.
- Tolerance for lost or reordered events.
- Operational cost of Kafka, search, and warehouses.
- Backup, recovery, and observability requirements.
- Whether the team can actually operate the stack.

A system with 10,000 listings and 5 daily reports likely does not need a dedicated distributed streaming platform.

## 42. Anti-Patterns and Fixes

| Anti-pattern | Risk | Better direction |
|---|---|---|
| One collection for OLTP, search, and BI | Scans/indexes degrade writes | Separate access patterns |
| Writing DB then search via two separate calls | Dual-write partial failures | Outbox/CDC + repair |
| Using Kafka without persisting business events atomically | Source commits without publishing | Transactional outbox |
| Using outbox and assuming broker never duplicates | Duplicate deliveries | Idempotent consumers |
| ACKing messages before sink commits | Lost projection updates | Checkpoint after durable apply |
| Counting `Published` events blindly | Duplicates/toggles corrupt KPIs | Canonical facts + corrections |
| Using client `updatedAt` as log position | Gaps and reordering | Source CDC offsets/versions |
| Subscribing CDC only after snapshot finishes | Drops writes during scan | No-gap snapshot + stream |
| Backfill v17 overwriting live event v19 | Stale regression / resurrection | Atomic version guards |
| Applying delta v19 while missing v18 | Dropped fields/updates | Buffer / replay / fetch snapshot |
| Sharing one version across multiple aggregate sources | Drops valid events | Per-source/aggregate versions |
| Embedding owner names without listening for owner updates | Permanently stale names | Join projectors / TTL / hydration |
| Changing sort keys without removing old entries | Duplicate cards per listing | Move/delete old key protocol |
| Checkout relying on stale search stock | Overselling | Conditional authoritative writes |
| Granting access via stale search ACLs | Data leaks | Serving-time auth / fail closed |
| Deleting at source and assuming all copies vanish | Stale copies linger | Deletion propagation + audits |
| Arbitrary tombstone TTLs | Old events resurrect records | Retention / causal recovery |
| Unmonitored DLQs | Permanent data gaps | Runbooks, replays, reconciliation |
| Restarting consumers from head on expired tokens | Missing history | Rebuild + catch-up |
| Comparing only current source/target counts | Lag noise hides field bugs | Same-cutoff checksums / sampling |
| Cache invalidation followed by stale fill | Old prices return | Version-aware cache fills |
| Index ACK assumed equal to instant search visibility | Near-real-time refresh lag | Explicit freshness contracts |
| Deep paging with unstable offsets | Duplicate/missing pages | Keyset / `search_after` / PIT |
| Reporting history with current dimensions | Misattributed past regions/groups | As-of dimensions / SCD |
| Projection rebuilds resending emails | Duplicate side effects | Separate replay from action dispatchers |
| Stuffing all PII into every event | Leak surface / retention pain | Data minimization |
| Monitoring only average consumer lag | One stuck partition hides | Per-partition oldest backlog |
| Scaling sink workers without key ordering | Out-of-order per aggregate | Partitioning / version guards |
| Excusing correctness bugs as "eventual" | Permanent projection drift | Reconciliation and SLOs |
| Unmanaged event schema versions | Old consumers break on deploy | Contracts, upcasters, compatibility |

## 43. Practical Exercises

### Exercise 1 — Choosing architecture

An app has 50,000 listings, 10 month-end reports, and 200 search queries/second.

**Task:** Propose the simplest source/read/search/report architecture that meets requirements. When is a separate broker unnecessary?

### Exercise 2 — Separating three workloads

Given `GET /listings/L42`, full-text query `balcony apartment`, and a monthly group-by dashboard.

**Task:** Specify suitable indexes/data models and explain why a single partition key cannot easily optimize all three.

### Exercise 3 — Dual-write

DB updates `L42` to v18 successfully; OpenSearch errors.

**Task:** Sketch the failure timeline, explain why swapping the two calls is insufficient, and design an outbox.

### Exercise 4 — Outbox idempotency

Publisher sends `E18`, broker receives it, ACK drops, `E18` is resent.

**Task:** How do consumers ensure they neither create two search docs nor double-increment report counts?

### Exercise 5 — Snapshot + CDC

Snapshot captures `L42` at v17, v18 commits during the scan, and the CDC consumer starts too late.

**Task:** Identify the gap and design a log/snapshot boundary that loses nothing.

### Exercise 6 — Out-of-order updates

Search receives `L42` v19, then v17, then v18.

**Task:** If each event carries full after-state, what is the apply rule? If deltas, what extra work is needed?

### Exercise 7 — Delete before update

Listing v19 is deleted, then a v17 backfill arrives.

**Task:** Why can deleting the document without retaining its version resurrect it? Design a tombstone guard.

### Exercise 8 — Report event counts

Listing `L42` is published three times and unpublished twice.

**Task:** Distinguish `publishEventCount` from `currentPublishedListings` and show how to compute both accurately.

### Exercise 9 — Region adjustment

`L42` is published in HCM, then moves to HN.

**Task:** If a report counts current listings per region, what aggregate deltas occur? How do you avoid applying them twice on redelivery?

### Exercise 10 — Late events

A transaction occurs at 23:58 yesterday and is ingested at 00:10 today.

**Task:** Define reporting periods under event time vs. commit time and specify a correction policy.

### Exercise 11 — Dimension history

Shop owner `U71` switches region HCM → HN. Should last year's report move historical sales to HN?

**Task:** Give both reporting definitions and a temporal dimension design.

### Exercise 12 — Search security

A listing switches `PUBLIC → PRIVATE` at the source while the search index is stale.

**Task:** Ensure unauthorized users cannot read content during the lag window, including snippets and caches.

### Exercise 13 — Index reversion

Search v2 backfills, CDC v20 applies, then snapshot task v18 arrives.

**Task:** Identify the stale-blocking mechanism and describe a safe alias cutover.

### Exercise 14 — Owner join fan-out

An owner with 100,000 listings changes `displayName`. Every search document embeds `displayName`.

**Task:** Compare reindex fan-out against read-time hydration, weighing freshness and p99 latency.

### Exercise 15 — Cache race

`R1` reads source v17, source advances to v18 and invalidates, `R1` writes v17 to cache.

**Task:** Give two mitigations and a scenario where neither suffices for strong reads.

### Exercise 16 — Read-your-writes

Updating `L42` returns `sourceVersion=18`, while the read projection is still at v17.

**Task:** Design `GET?minVersion=18` with bounded waiting, fallback, and response semantics.

### Exercise 17 — CDC retention

A consumer goes down for two days while the source keeps logs for one day.

**Task:** Explain why resuming from head is wrong and outline a snapshot/rebuild plan.

### Exercise 18 — Backlog sizing

Source emits 4,000 events/s; sink goes down for 2 hours; on recovery, sink processes at most 10,000/s while source continues at 4,000/s.

**Task:** Compute the backlog and ideal catch-up duration. Hint: 28.8 million events and 80 minutes before overhead.

### Exercise 19 — Reconciliation

Source has 100,000 active listings; target has 100,000 docs, yet one listing is missing and one deleted listing remains.

**Task:** Why is count matching insufficient? Specify sampling, checksums, and same-cutoff strategies.

### Exercise 20 — Multi-source cards

Card `L42` holds `listingVersion=18`, `ownerVersion=7`, `reactionVersion=28`.

**Task:** When `OwnerUpdated` version 8 arrives, why must the projector not compare version 8 against 18?

### Exercise 21 — Bulk partial failures

A bulk batch of 1,000 OpenSearch updates returns 900 successes and 100 errors.

**Task:** How do you retry only the 100 failed records without regressing versions or dropping the 900 if the client ACK is lost?

### Exercise 22 — Privacy erasure

A user requests personal data deletion; data exists in source, search, report exports, Redis, and backups.

**Task:** Build a matrix of affected targets, verification steps, and anti-resurrection controls during restores.

### Exercise 23 — SLOs

Search has 80 ms p99 latency, yet 5% of documents are missing due to a CDC gap.

**Task:** Specify which metrics and SLOs must be added to tell whether the system is truly working.

### Exercise 24 — Implementation plan

Design a pipeline from operational MongoDB via CDC/outbox to OpenSearch, NoSQL read tables, and a warehouse.

**Task:** Diagram the pipeline, define source owners, event schemas, target keys, failure recovery, reconciliation, privacy, rollout, rollback, and runbooks.

## 44. Checklist for Building Derived Data Systems

### Queries and ownership

- [ ] Query patterns, latency, and freshness SLOs listed?
- [ ] Every field/aggregate assigned to a clear source of truth?
- [ ] Decided which fields to denormalize vs. live-hydrate?
- [ ] Separated search, reporting, read cards, and transactional guards?
- [ ] Eventual projections never used for critical write decisions?
- [ ] Explicit ownership and transaction boundaries on update commands?

### Synchronization and ordering

- [ ] Eliminated unguarded dual writes or provided valid recovery?
- [ ] Outbox and business state commit atomically in suitable scope?
- [ ] Stable event IDs, tenant scopes, and aggregate versions defined?
- [ ] Gap-free snapshot + CDC protocol defined?
- [ ] Log retention and checkpoint/resume behaviors understood?
- [ ] Consumers tolerate duplicates, retries, and out-of-order arrivals?
- [ ] Full after-state distinguished from delta events?
- [ ] Sinks enforce target-side versions / conditional mutations where needed?
- [ ] Transactions or recoverable protocols guard aggregate increments?
- [ ] Unknown schemas and poison events handled safely?

### Reporting

- [ ] KPIs defined explicitly by event, state, or as-of semantics?
- [ ] Event time distinguished from commit time?
- [ ] Watermark, late-arrival, and correction policies defined?
- [ ] Per-entity facts, deduplication, and reconciliation implemented?
- [ ] As-of history/dimensions retained when needed?
- [ ] Reports expose cutoffs, versions, and provisional/final status?
- [ ] Monetary units, precision, and currencies enforced?

### Search and application reads

- [ ] Mappings, analyzers, filters, and facets fit the domain?
- [ ] Security/tenant filters and serving-time authorization enforced?
- [ ] Delete/unpublish propagation and tombstones implemented?
- [ ] Reindex plans use versioned targets and alias cutovers?
- [ ] Read-your-writes strategies cover flows needing immediate visibility?
- [ ] Version-aware cache fills and invalidation implemented?
- [ ] Targeted keys avoid heavy fan-out and N+1 queries?
- [ ] Pagination cursors are deterministic and permission-scoped?

### Operations and compliance

- [ ] Lag measured per partition alongside oldest unprocessed change?
- [ ] Source/target reconciliation runs at matching cutoffs?
- [ ] DLQ runbooks exist; missing events are never silently skipped?
- [ ] Backfill, rebuild, and catch-up capacity provisioned?
- [ ] Source/sink crashes, lost ACKs, and schema skew tested?
- [ ] Write amplification of joins and indexes accounted for?
- [ ] Deletion ledgers, retention, and backup-restore policies in place?
- [ ] Event payloads enforce data minimization?
- [ ] Metrics cover completeness, field mismatches, and privacy deletion lag?
- [ ] Rollouts, rollbacks, and verified source rebuilds prepared?

## 45. References

The following links are starting points; for production deployments, verify the **exact release, topology, retention, consistency mode, and transaction scope** of your chosen technologies:

- [MongoDB Change Streams](https://www.mongodb.com/docs/manual/changeStreams/) — committed changes, resume tokens, and change stream behavior.
- [MongoDB Transactions](https://www.mongodb.com/docs/manual/core/transactions/) — transaction scope and callback retries.
- [DynamoDB Streams](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Streams.html) — record types, stream consumers, and retention.
- [DynamoDB Transactions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html) — atomic multi-item operations within supported bounds.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — partitioning, query-driven tables, CDC, consistency, and batch semantics.
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/) — topics, partitions, log retention, consumers, and transactions.
- [Debezium Documentation](https://debezium.io/documentation/) — CDC connectors, snapshots, and source log synchronization.
- [Elasticsearch Documentation](https://www.elastic.co/guide/en/elasticsearch/reference/current/index.html) — indexing, analyzers, aliases, refresh, PIT, and `search_after`.
- [OpenSearch Documentation](https://docs.opensearch.org/latest/) — search/index APIs, mappings, bulk, and reindex.
- [Redis Documentation](https://redis.io/docs/latest/) — caching, key expiration, Redis Streams, and Cluster semantics.
- [ClickHouse Documentation](https://clickhouse.com/docs) — analytical storage/querying and materialized view patterns.
- [BigQuery Documentation](https://cloud.google.com/bigquery/docs) — warehousing, ingestion, querying, and data governance.
- [Microservices Patterns — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html) — persisting publish intent alongside source transactions.
- [Microservices Patterns — CQRS](https://microservices.io/patterns/data/cqrs.html) — separating write models from query/read models.
- [Microservices Patterns — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html) — handling duplicate deliveries.
- [Designing Data-Intensive Applications](https://dataintensive.net/) — derived data, batch/stream processing, transactions, and consistency.

There is no blanket guarantee that a connector labeled "CDC," a broker supporting "exactly once," or a search index labeled "near-real-time" creates **end-to-end strong consistency** between the source and every read destination.

## 46. Conclusion

**Aggregating data for reporting, search, and read applications is the discipline of building multiple derived representations from authoritative business sources, each optimized for a query workload with its own update contract.**

A sound distributed data architecture does not merely ship records from NoSQL to search, warehouses, and caches—it answers clearly:

1. **Who owns the source data?** Where are write decisions, uniqueness, and quotas enforced?
2. **Where do changes come from?** Direct queries, batch ETL, CDC, or transactional outbox?
3. **Can rebuilds miss data?** Where do snapshots join change logs, and how long is log retention?
4. **Do consumers survive faults?** Duplicates, out-of-order events, timeouts, partial bulk failures, and restarts.
5. **How fresh is the data?** Projection versions/watermarks, read-your-writes, report cutoffs, search refresh, and cache semantics.
6. **Is it accurate and complete?** Same-cutoff reconciliation, field-level checks, late-event corrections, and completeness metrics.
7. **How are deletes and revocations enforced?** Search, caches, read models, exports, backups, and offline clients must each comply.
8. **Can it rebuild when broken?** Versioned projections, backfills, CDC catch-up, shadow validation, and rollbacks.

Optimizing read APIs down to a few milliseconds while ignoring event gaps, stale overwrites, double-counted aggregates, authorization leaks, or deleted items lingering in indexes yields a system that **reads fast yet reads wrong**. Designing authoritative sources, recoverable sync pipelines, idempotent projectors, freshness telemetry, and reconciliation lets you harness each NoSQL engine's strengths while keeping data trustworthy.

The most important question when adding a new read store is not **"which tool should sync data here?"** but rather **"which state does this projection represent, up to what watermark is it fresh, how can it be incomplete or wrong, and how will we detect and repair it?"**



