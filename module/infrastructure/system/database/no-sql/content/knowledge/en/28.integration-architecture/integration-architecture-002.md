# Polyglot Persistence and Responsibility Boundaries Across Storage Systems

A large application uses data in many ways: reservations require exact transactions; search requires filtering by text, location, and price; popular screens require fast reads; analytics requires scanning long histories; images and large files require cost-effective storage. A single database can cover many needs, yet **there is no reason to assume one technology is optimal for every workload**.

**Polyglot persistence** is the practice of using **multiple storage models or management systems** within the same product, chosen by access pattern and consistency requirements. The most important issue is **responsibility boundaries**: where authority resides to modify business state, where only derived data lives, how data synchronizes, and how the application behaves when one system slows down or fails.

Example architecture for a rental platform:

~~~text
Transactional DB → Booking, inventory, payment state
Document DB      → Listing profile if schema and queries fit
Search engine    → Full-text search, facets, relevance
Redis            → Cache and ephemeral data
Event bus        → Transporting domain events
Object storage   → Images, contracts, large files
Warehouse        → Event analytics and reporting
~~~

This is merely **one option**, not a mandate to deploy all seven systems. If one relational DB with JSON/indexes satisfies the requirements well, adding MongoDB, Redis, or a search engine may add more cost than value.

This lesson belongs to the **Integration and Architecture** chapter of the **Database No SQL** module. We will move from ownership and invariants to local transactions, outbox, CDC, event ordering, read models, caching, sagas, migrations, observability, security, and a Java example.

> **Overarching principle:** the fact that the same value appears in multiple storage engines **does not mean all of them are sources of truth**. You must know who has write authority, who has read-only access, how stale data may become, and how to recover when copies diverge.

## 1. What Problem Does Polyglot Persistence Solve?

Different workload groups have very different requirements:

| Need | Characteristics | Storage direction to consider |
| --- | --- | --- |
| Final reservation | Invariants, conditional writes, transactions | Suitable relational or transactional NoSQL |
| Listing profile | Document-shaped aggregate, evolving fields | Document DB or RDBMS with JSON |
| Heavy point lookups | Low latency, hot data | Key–value/cache |
| Search | Full-text, scoring, facets, autocomplete | Search engine |
| Multi-hop relationships | Edge traversal | Graph DB |
| Telemetry/events | Write-heavy, time retention | Time-series/wide-column/log |
| Reporting | High-volume scans/group-bys | Analytical DB/warehouse |
| Files/images | Blobs and CDN | Object storage |

**Do not pick a database by model name first and then go hunting for a use case.** Start with query patterns, data volume, QPS, latency SLOs, transaction boundaries, consistency, and operational team capacity.

A small system can keep listings and bookings in one relational database while still organizing code by domain. Polyglot does not equate to microservices, and microservices do not mandate a separate DBMS per service.

## 2. Distinguishing Source of Truth, Projections, Caches, and Backups

Suppose the value `remainingUnits=2` appears in four places:

~~~text
Booking DB: remainingUnits=2
Search:     availabilityHint=2
Redis:      cachedRemaining=2
Warehouse:  remainingAtSnapshot=2
~~~

They may temporarily differ. Roles to distinguish:

| Artifact | Authorized to decide booking? | Can be stale? | Can be rebuilt? |
| --- | --- | --- | --- |
| Authoritative booking state | Yes | Not on the commit path | Not by default |
| Search projection | No | Yes within SLO | Usually yes |
| Redis cache | No | Bounded | Yes |
| Analytics copy | No | Usually yes | Usually yes |
| Backup | Does not serve OLTP directly | Point-in-time state snapshot | Used for restore |

**Source of truth is a role of a state/aggregate**, not an inherent property of a product. Event-sourced systems may use an event log as the source of truth; in another architecture, Kafka is only an integration channel.

## 3. Responsibility Boundaries by Domain and Field

You should not simply say "PostgreSQL is the source of truth for the entire system." A product has multiple owners:

| Data | Owning service | Authoritative store | Read copies |
| --- | --- | --- | --- |
| Listing title, description | Listing Service | Listing DB | Search, cache |
| Inventory/booking status | Booking Service | Booking DB | Search, notifications |
| Payment intent/status | Payment Service | Payment DB/provider contract | Billing view |
| Identity/consent | Identity Service | Identity DB | Controlled claims/cache |
| Search ranking | Search domain | Search model/index | Not necessarily replicated |
| Analytics facts | Analytics domain | Event/warehouse per architecture | Dashboard |

Each **mutable business field** requires one write owner or a well-defined multi-writer protocol. Do not let Search Service modify authoritative inventory merely because it holds an availability field in its index.

### Division by business domain

~~~text
Listing Service  → manages listing metadata
Booking Service  → decides holds/reservations
Payment Service  → manages payments
Search Service   → builds search models
Analytics        → aggregates history
~~~

Other services communicate via **APIs or domain events**, rather than reaching into internal databases to mutate state directly.

## 4. Why Multiple Write Sources for the Same Field Are Dangerous

Suppose Listing Service updates `title` in MongoDB, while Search Service allows editing `title` directly in OpenSearch:

~~~text
T0: MongoDB.title = "Apartment A"
T1: Search.title = "Apartment A"
T2: Listing Service writes "Apartment B"
T3: Search operator writes "Apartment C"
T4: Event from T2 reaches Search
~~~

The final value depends on arrival order with no clear business rule. Users reading from the two systems may see two different titles.

A cleaner design:

1. `title` is edited only through Listing Service.
2. Source DB commits `title` together with a source version.
3. A `ListingUpdated` event is emitted.
4. Search projector upserts the derived copy guarded by version.
5. Search exposes no public write API for the authoritative `title`.

If multi-writer is unavoidable, define an explicit conflict-resolution protocol rather than "whichever write arrives last wins."

## 5. Reservation and Search Architecture Example

~~~text
                          Web / Mobile
                              |
                           API layer
                              |
          +-------------------+-------------------+
          |                   |                   |
          v                   v                   v
      Listing             Booking              Search
      Service             Service              Service
          |                   |                   |
      Listing DB          Booking DB         Search Index
          |                   |                   ^
          +----- events ------+---> Event Bus -----+
                              |        |
                              |        +--> Analytics
                              |
                              +--> Cache invalidator --> Redis

          Listing images --> Object storage / CDN
~~~

### Search path

Search queries its index to return listing IDs, ranking, filters, and an availability hint. Results can lag because projection updates happen asynchronously.

### Booking path

Booking Service reads authoritative state and executes a conditional transaction. It does not trust an availability hint from search or cache for the final confirmation.

### After commit

Booking emits reliable events so Search, cache, notifications, and analytics catch up. Pipelines can run independently and retry on errors.

## 6. Where Should Business Invariants Live?

A simple invariant:

\[
\forall listing:\ remainingUnits(listing)\ge0
\]

When renting a specific unit over dates, you also need an invariant that **no two CONFIRMED bookings have overlapping date ranges within the prohibited scope**. A simple counter cannot express that.

A commit path:

~~~text
Client POST /reservations
          |
          v
Booking Service
  - Check request idempotency
  - Validate current authoritative state
  - Conditional write / transaction
  - Commit reservation
          |
          v
     Confirm or reject
~~~

**The search path only supports discovery.** If search shows an apartment available but Booking Service checks and sees none left, the system must reject the booking instead of double-booking.

## 7. A System Can Choose Different Consistency Per API

| API | Contract worth considering |
| --- | --- |
| Search listings | Eventual with freshness SLO |
| Listing detail | Cached, with explicitly stated update lag |
| Confirm booking | Authoritative conditional transaction |
| Get newly created booking | Read-your-writes or authoritative read |
| Payment status | Idempotent state machine, handling unknown outcomes |
| Analytics dashboard | Eventual aggregation |

Not every read has to be strongly consistent. Conversely, never label an eventually consistent projection as authoritative simply because it responds quickly.

## 8. Direct Dual-Write Is Not a Transaction

Common mistake:

~~~text
1. INSERT reservation into PostgreSQL → COMMIT
2. UPDATE search index             → TIMEOUT
3. API fails, client retries
~~~

The booking may have been created while search remains unchanged. If the client retries with a new request ID, a duplicate booking can be created. Reversing the order still leaves partial updates:

~~~text
1. Search updated
2. Booking DB commit failed
~~~

**Two local DB commits do not become an atomic commit simply because they are called sequentially in Java.**

The solution depends on roles:

- If both changes require atomic invariants: place them in the same authoritative transaction boundary or use an appropriate distributed protocol.
- If search is a derived view: commit source state and event intent, then update search eventually.
- If a workflow spans multiple domains with side effects: consider sagas/compensation and idempotency.

## 9. Transactional Outbox

The outbox pattern coordinates **a local transaction** with subsequent event publication.

~~~text
Booking command
      |
      v
Local DB transaction:
  - Update inventory/reservation
  - Insert outbox event
      |
     COMMIT
      |
      v
Outbox relay / CDC
      |
      v
Event broker
   /     |       \
Search  Cache   Analytics
~~~

Source state and the outbox row commit together. If the service crashes after commit, the outbox remains for the relay to publish.

### Outbox does not guarantee exactly-once delivery

~~~text
T0: Relay reads event E.
T1: Broker accepts E.
T2: Relay crashes before marking E published.
T3: Relay restarts, publishes E again.
~~~

Consumers may receive E twice. Outbox ensures **event intent is not forgotten after source commit**, while downstream still must handle **at-least-once delivery**, duplicates, ordering, and replays.

## 10. SQL Illustrating Transaction and Outbox

The PostgreSQL example below assumes inventory is modeled as a count. It **does not replace calendar/date-overlap booking design**.

~~~sql
CREATE TABLE listing_inventory (
    listing_id TEXT PRIMARY KEY,
    remaining INTEGER NOT NULL CHECK (remaining >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE reservation (
    reservation_id UUID PRIMARY KEY,
    request_id TEXT NOT NULL UNIQUE,
    listing_id TEXT NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    aggregate_id TEXT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    published_at TIMESTAMPTZ
);
~~~

One logical transaction:

~~~sql
BEGIN;

UPDATE listing_inventory
SET remaining = remaining - 1,
    version = version + 1
WHERE listing_id = 'L42'
  AND remaining > 0
RETURNING remaining, version;

-- Application checks affected rows = 1.
-- Retrieve actual remaining and version from RETURNING.

INSERT INTO reservation (
    reservation_id, request_id, listing_id, status
) VALUES (
    '11111111-1111-4111-8111-111111111111',
    'request-801', 'L42', 'CONFIRMED'
);

INSERT INTO outbox_event (
    event_id, aggregate_id, aggregate_version,
    event_type, payload
) VALUES (
    '22222222-2222-4222-8222-222222222222',
    'L42', 7, 'InventoryChanged',
    '{"listingId":"L42","version":7,"remaining":0}'::jsonb
);

COMMIT;
~~~

### Details to get right in production code

1. `version=7` and `remaining=0` in the example are illustrative only; use the actual values returned by `UPDATE ... RETURNING`.
2. If `UPDATE` affects 0 rows, roll back and do not create the reservation.
3. `request_id` must remain stable across retries; on a duplicate unique violation, roll back and look up the prior outcome while verifying matching payload.
4. Date-based booking requires date-range invariants rather than a counter if the model demands it.
5. Clients can time out **after COMMIT**; never infer from a timeout that the transaction did not occur.

## 11. Combining CDC and Outbox

**Change Data Capture (CDC)** observes committed changes, typically via the transaction log or a DBMS-supported change stream:

~~~text
Business transaction
   |
   v
Outbox row committed
   |
   v
CDC connector reads log
   |
   v
Broker publishes domain event
~~~

The outbox defines the **business event** to emit; CDC is **a transport mechanism** for that event.

### Raw CDC is not automatically a domain event

A column change `reservation.status=PENDING→CONFIRMED` does not necessarily carry business context, schema version, request correlation, or idempotency metadata. When consumers need long-term contracts, a service should publish **stable domain events** rather than coupling every consumer directly to internal table schemas.

## 12. Event Bus Differs from Event Sourcing

**Integration events:**

~~~text
Booking DB is source of truth.
Broker carries ReservationConfirmed events downstream.
~~~

**Event sourcing:**

~~~text
Canonical event history is authoritative.
Current state is derived from ordered events.
~~~

Event sourcing requires append/version semantics, complete history, replay, snapshots, schema evolution, and fitting invariants. Using Kafka or CDC to ship events **does not automatically make a system event-sourced**.

## 13. Event Contracts Need Clear Definitions

~~~json
{
  "eventId": "evt-801",
  "eventType": "ListingAvailabilityChanged",
  "schemaVersion": 2,
  "aggregateId": "L42",
  "aggregateVersion": 7,
  "occurredAt": "2026-11-14T09:30:00Z",
  "source": "booking-service",
  "correlationId": "request-801",
  "data": {
    "listingId": "L42",
    "remaining": 0
  }
}
~~~

| Field | Purpose |
| --- | --- |
| `eventId` | Dedupe/replay |
| `eventType` | Business semantics |
| `schemaVersion` | Managed payload evolution |
| `aggregateId` | Entity identity, aiding routing/partitioning |
| `aggregateVersion` | Duplicate checks or event ordering |
| `occurredAt` | Audit; not automatically a total order |
| `correlationId` | Workflow tracing |
| `data` | Minimal payload per contract |

Do not push unnecessary personal data into events. Broker retention, consumer access, and privacy deletion may differ from the source DB.

## 14. Ordering and Duplicate Events

A read model receives:

~~~text
Source version 5: remaining=2
Source version 6: remaining=1
Source version 7: remaining=0

Consumer receive order:
  v7, v5, v6, v7(duplicate)
~~~

If applied by arrival time, the projection can regress from 0 back to 1.

### Snapshot events

`SetRemaining(0,version=7)` carries full state. Consumers can allow upserts when the version is newer and ignore stale state snapshots.

### Delta events

`DecrementRemainingBy(1,version=7)` is a relative change. Consumers may require contiguous versions or `eventId` deduplication paired with a state transaction; missing a delta produces wrong results.

**Snapshots and deltas demand two different ordering strategies.** No single "just take the highest version" rule fits all cases.

## 15. Consumer Idempotency

A common failure sequence:

~~~text
Consumer receives E.
Consumer commits search projection.
Consumer crashes before broker ACK.
Broker redelivers E.
~~~

If E is a delta and the consumer adds/subtracts again, the data is applied twice.

Mitigations:

- Conditional upsert by `aggregateVersion` for state snapshots.
- For deltas, record the `eventId` dedup marker and the state mutation **within the same atomic boundary** when storage permits.
- ACK the broker only after the relevant effect commits, accepting redelivery.
- Events can arrive late or out of order, requiring version guards.
- For external APIs, use provider idempotency keys or explicit workflow state.

**Exactly-once semantics only holds within its proven boundary**; it does not automatically extend to a payment gateway or another search service.

## 16. Java: Simulating Replay and Version Gaps

This single-JVM example uses `Map`s to simulate a source and a search read model. It is **not** a durable production implementation.

Create `PolyglotProjectionDemo.java`:

~~~java
import java.util.HashMap;
import java.util.Map;

public final class PolyglotProjectionDemo {
    static final class Event {
        final String id;
        final String listingId;
        final long version;
        final int remaining;

        Event(String id, String listingId,
              long version, int remaining) {
            this.id = id;
            this.listingId = listingId;
            this.version = version;
            this.remaining = remaining;
        }
    }

    static final class Source {
        int remaining = 3;
        long version = 0;

        synchronized Event reserve(String listingId) {
            if (remaining <= 0) {
                throw new IllegalStateException("Sold out");
            }
            remaining--;
            version++;
            return new Event(
                    "evt-" + version, listingId,
                    version, remaining);
        }
    }

    static final class SearchProjection {
        final Map<String, Long> versions = new HashMap<>();
        final Map<String, Integer> values = new HashMap<>();

        synchronized void apply(Event event) {
            long current = versions.getOrDefault(
                    event.listingId, 0L);
            if (event.version <= current) {
                System.out.println("Ignore duplicate/stale "
                        + event.id);
                return;
            }
            if (event.version != current + 1) {
                throw new IllegalStateException(
                        "Gap: expected " + (current + 1)
                        + ", received " + event.version);
            }
            values.put(event.listingId, event.remaining);
            versions.put(event.listingId, event.version);
        }

        synchronized String get(String listingId) {
            Integer value = values.get(listingId);
            return value == null
                    ? "NOT_INDEXED"
                    : "remaining=" + value;
        }
    }

    public static void main(String[] args) {
        Source source = new Source();
        SearchProjection search = new SearchProjection();

        Event e1 = source.reserve("L42");
        Event e2 = source.reserve("L42");

        System.out.println("Source=" + source.remaining);
        System.out.println("Search before="
                + search.get("L42"));

        try {
            search.apply(e2);
        } catch (IllegalStateException expected) {
            System.out.println(expected.getMessage());
        }
        search.apply(e1);
        search.apply(e2);
        search.apply(e1);

        System.out.println("Search after="
                + search.get("L42"));
    }
}
~~~

Run:

~~~bash
javac PolyglotProjectionDemo.java
java PolyglotProjectionDemo
~~~

Expected output:

~~~text
Source=1
Search before=NOT_INDEXED
Gap: expected 1, received 2
Ignore duplicate/stale evt-1
Search after=remaining=1
~~~

### Simulation limitations

- State lives in RAM, with no real broker, source DB, or outbox.
- `synchronized` protects only a single JVM, not distributed consensus.
- The code chooses strict sequential version processing to illustrate gap detection; a projector consuming full-state snapshot events might choose to apply only the highest version.
- It does not simulate consumer checkpoints, crashes, index refresh, or schema evolution.

Takeaway: **the source may already be committed while search is still behind**, and consumers need explicit policies for duplicates and out-of-order delivery.

## 17. Search Index Is a Projection, Not Booking Authority

A search document might look like:

~~~json
{
  "listingId": "L42",
  "city": "Da Nang",
  "title": "Beachfront apartment",
  "priceMinor": 1750000,
  "amenities": ["wifi", "kitchen"],
  "availabilityHint": 1,
  "listingVersion": 11,
  "inventoryVersion": 7
}
~~~

`title` comes from Listing Service; availability comes from Booking Service. The two fields carry **separate per-owner versions**.

~~~text
ListingUpdated(v11) --------\
                             → Search document
InventoryChanged(v7) -------/
~~~

Do not apply a single global version that lets a newer inventory event overwrite `title`, or vice versa.

Search is great for discovery, yet when the user clicks **Book**, Booking Service must read/write the authoritative store and confirm the outcome.

## 18. Redis Cache-Aside and Invalidation Races

~~~text
READ:
  Redis GET key
  HIT  → return cached data if freshness acceptable
  MISS → read source → SET cache with TTL

WRITE:
  Commit source
  Invalidate cache using agreed policy
~~~

A race condition:

~~~text
T0: Reader misses cache, reads source version 6.
T1: Writer commits source version 7.
T2: Writer deletes Redis key.
T3: Reader SETs cache version 6.
~~~

Stale data reappears **after invalidation**.

Mitigations:

- Store `sourceVersion` in the cached payload; conditional fill/compare.
- Carry version/watermark in invalidation events.
- TTLs and bounded staleness windows.
- Never use cache for authoritative booking decisions.
- Coalesce requests / apply backpressure during mass cache misses.

**Simply deleting a cache key after a write does not prove the cache stays fresh**, because a concurrent reader can write back an older copy.

## 19. CQRS Does Not Require Multiple Databases

**CQRS** separates the command side from the query side:

~~~text
Command: reserve booking → authoritative state transition.
Query:   search listing  → read-optimized projection.
~~~

It can accompany polyglot persistence, yet:

- CQRS can use **the same database**.
- Polyglot persistence might simply be one DB plus a Redis cache without full CQRS.
- A query projection selecting columns does not automatically create a derived database.
- Materialized views may refresh synchronously or asynchronously depending on the DBMS.

Do not add CQRS just to add architectural layers when query and write workloads do not yet need separation.

## 20. Sagas for Multi-Owner Workflows

Booking and Payment are two separate domains:

~~~text
PENDING
   |
   v
INVENTORY_HELD
   |
   +--- Payment authorized ---> CONFIRMED
   |
   +--- Payment failed -------> RELEASING_HOLD
                                    |
                                    v
                                 CANCELLED
~~~

A **Saga** coordinates multiple local transactions and compensating actions (*compensation*).

### Requirements

1. Workflow state is persisted durably across crashes.
2. Each step has an idempotency key / correlation ID.
3. Status transitions use expected version / CAS.
4. Hold expiry and release are managed.
5. Payment timeouts can mean unknown outcomes and must be queried before retrying.
6. Compensation itself must not produce duplicate side effects.

**Compensation is not an atomic rollback in the SQL sense.** Once money is captured, a refund is required; once an email is sent, you cannot erase the recipient's memory.

## 21. 2PC and Alternatives

**Two-phase commit (2PC)** can coordinate commits when all participants support the protocol and conditions fit, yet not every DBMS or payment API can participate.

Costs can include the coordinator, recovery state, blocking/latency, and resource holding during the prepare phase.

Consequently, polyglot workflows often consider:

- Keeping atomic invariants inside a single authoritative DB.
- Using an outbox to publish async events after local commit.
- Using sagas and idempotency for cross-service business steps.
- Running reconciliation for derived copies.

Do not conclude 2PC is always wrong or sagas are always enough. The goal is **preserving invariants within what the real systems support**.

## 22. Where Should Synchronous vs. Asynchronous Boundaries Sit?

A booking path:

~~~text
Client → Booking Service → Booking DB → Confirm/Reject
~~~

This step must be **synchronous** to decide success.

After commit:

~~~text
Outbox event
   ├── Search projection
   ├── Cache invalidation
   ├── Notification workflow
   └── Analytics
~~~

These steps can be **asynchronous** if the product accepts delayed updates and supports retries/replays.

Do not let search downtime break booking transactions when search is only a read model; conversely, do not confirm a booking before the authority processes it on the assumption that an event "will arrive eventually."

## 23. Freshness SLOs Must Be Measured End-to-End

~~~text
t0 = 10:00:00.000 Booking DB COMMIT
t1 = 10:00:00.100 Event published
t2 = 10:00:01.400 Search projector applied
t3 = 10:00:01.700 Search query sees new version
~~~

Thus:

- Publish lag: 100 ms.
- Apply lag from commit: 1.4 seconds.
- **Visible lag from commit: 1.7 seconds.**

If the UI promises "search reflects changes under 2 seconds," measure up to `t3`, not merely up to broker ACK.

Metrics:

| Metric | Purpose |
| --- | --- |
| Oldest pending outbox age | Detect stuck relays |
| Consumer lag | Event processing backlog |
| Applied aggregate version | Know which version the read model reached |
| Search-visible version | Measure actual visible freshness |
| DLQ age/count | Poison events |
| Reconciliation mismatch | Silent drift between stores |

## 24. Read-Your-Writes When Source and Query Store Differ

A user edits `title`:

~~~text
T0: Listing DB commits title v12.
T1: API returns OK.
T2: Search still has title v11.
~~~

Options depending on contract:

- Read from the authoritative source immediately after an edit.
- Optimistic UI with transparent sync status.
- Wait until the search projection reaches `version >= 12` before reporting indexed.
- Session tokens / version watermarks if supported.

Do not claim an eventually consistent search index is linearizable merely because the source database just committed.

## 25. Degraded Mode When One Storage Engine Fails

| Incident | Likely appropriate behavior |
| --- | --- |
| Search down | Bookings still commit if source is healthy; search temporarily degraded |
| Redis down | Bounded fallback to source, preventing cache stampedes |
| Broker down | Outbox accumulates with monitoring/capacity; source commits per policy |
| Search consumer lagging | Show availability as unverified or restrict dependent features |
| Booking DB down | Never confirm from search or cache |
| Payment provider timeout | Return pending/unknown; query status/idempotency |

**Graceful degradation does not mean confirming invalid data.** Each endpoint must distinguish where staleness is permitted versus where authority is mandatory.

## 26. Rebuilding Search from Source and CDC

If an index is lost or mappings change:

~~~text
Source snapshot at watermark W
               |
               v
Backfill new search index
               |
               +--- Apply CDC/events after W
               |
               v
Verify version, counts, queries
               |
               v
Switch search alias
~~~

A race condition:

~~~text
T0: Snapshot includes L42 version 10.
T1: Source commits L42 version 11.
T2: Event v11 updates target.
T3: Snapshot row v10 arrives late.
~~~

A blind upsert of v10 moves search backward. Watermarks/version guards are required, and you must not cut over before completeness and lag criteria are met.

### Rebuildable does not mean free

Account for the time to index millions of documents, network/disk costs, load on the source DB, and accurate replay of deletes/tombstones.

## 27. Reconciliation When Data Drifts

Events can be missed due to relay/consumer bugs, broker retention expiry, DLQs, schema mismatches, or manual source edits.

~~~text
Source L42: remaining=0, version=7
Search L42: remaining=1, version=6
                 |
                 v
Mismatch → targeted repair/replay
~~~

Approaches:

- Sample-compare records.
- Compare per-aggregate versions/watermarks.
- Partition/range checksums.
- Scheduled full reconciliation when feasible.
- Repair/reindex divergent items.

**Do not trust `consumer lag = 0` alone** as proof the index is accurate; an event might never have been emitted or a consumer might have silently skipped it.

## 28. Schema Evolution Across Multiple Systems

Example of changing money representation:

~~~text
Old: price = 17.5 as floating point.
New: priceMinor = 1750, currency = "USD".
~~~

Impacts:

- Source schema.
- API DTOs.
- Event schema/version.
- Search mappings.
- Redis serialization.
- Analytics tables.
- Backfill/rebuild code.

**Expand–migrate–contract** strategy:

1. Expand: readers understand both old and new.
2. Migrate: writers emit new, backfill historical data, switch consumers.
3. Contract: remove old only when compatibility and retention allow.

Schema registries and contract tests help, yet **successful deserialization does not prove monetary values or units remain semantically correct**.

## 29. Data Lineage and Pipeline Ownership

Map the data flow:

~~~text
Booking DB
   |
   +--> Outbox/CDC → Event bus
                        |
                        +--> Search
                        +--> Cache invalidator
                        +--> Analytics
                        +--> Notifications
~~~

Each edge needs:

- Producer and consumer owners.
- Schema/event versions.
- Deduplication/ordering policies.
- Retention and replay plans.
- Freshness SLOs.
- ACLs/PII classification.
- Monitoring, runbooks, and on-call contacts.

Without lineage, it is hard to tell where a field still exists after a user requests deletion.

## 30. Security, Tenant Isolation, and Least Privilege

More stores mean more credentials, API keys, network rules, backups, and logs.

A sensible policy:

- Booking Service holds authoritative write privileges.
- Search projector can modify only its search index.
- Analytics has no permission to update Booking DB.
- Event consumers subscribe only to granted topics.
- Cache keys isolate tenant and permission contexts properly.
- Search filtering never blindly trusts a client-supplied `tenantId`.

**A blazing-fast search index that leaks another tenant's documents is a critical vulnerability**, not an acceptable performance trade-off.

## 31. Retention and PII Deletion

A privacy deletion request can impact:

~~~text
Source DB
Search index
Redis cache
Event logs / CDC streams
Warehouse
Object storage
Backups / snapshots
~~~

Identify which copies hold PII, where retention applies, how delete/tombstone events propagate, how rebuilds from old snapshots avoid resurrecting erased data, backup policies, and applicable data-residency rules.

Do not promise instant deletion across all systems if event/backup retention has not been designed and verified.

## 32. Backup and DR by Role

| Storage | Recovery approach |
| --- | --- |
| Source of truth | Backups/PITR/DR with tight RPO/RTO |
| Search projection | Rebuild from source + CDC if sufficient history exists |
| Redis cache | Warm up again if purely a cache |
| Analytics | Snapshot/backfill/replay per SLA |
| Object storage | Versioning/backup/replication per policy |

Do not cite "search is rebuildable" as proof of a short RTO without rehearsing backfill speed, preserving tombstones, cutover, and source load impact.

## 33. Operational Costs Must Be Counted

Every added system increases:

- Infrastructure and storage duplication.
- Client libraries and connection pools.
- Secrets/IAM and backups.
- Patching, upgrades, and schema migrations.
- Events, CDC, replays, and reconciliation.
- Network egress.
- Monitoring and on-call expertise.
- Compliance/security surface area.

One database with well-tuned indexes often outperforms five systems when it satisfies every SLO. Add another engine only for a **missing capability or measurable benefit**.

## 34. Decision-Making Process

1. List **access patterns** per endpoint.
2. Document **business invariants** and consistency requirements.
3. Identify the **owner of each aggregate/field**.
4. Define freshness SLOs for read models.
5. Measure baseline p95/p99, QPS, data size, and cost.
6. Evaluate current DB capabilities: indexing, query tuning, partitioning.
7. Add another engine only when benefits justify it.
8. Design outbox/CDC, event IDs, versions, and retries before launch.
9. Design rebuilds, reconciliation, DLQs, and degraded modes.
10. Test faults, privacy deletion, backups, and on-call runbooks.

## 35. Fault Matrix for Polyglot Architecture

| Failure | What to observe |
| --- | --- |
| Cache down | Fallback does not overload the source |
| Search down | Booking correctness remains unaffected |
| Broker down | Outbox stays durable with bounded backlog |
| Relay crashes after publish | Consumers handle duplicates |
| Out-of-order events | Projections do not move backward |
| CDC checkpoint lost | Replays do not corrupt data |
| Search lag exceeds SLO | UI degrades per contract |
| Booking source down | Never confirm from stale cache |
| Payment timeout after capture | Idempotency / unknown outcome handling |
| Search index lost | Verified rebuild/cutover |
| Event schema mismatch | DLQ and compatibility recovery |
| Hot tenant | Isolation / rate limiting |

A test checking only HTTP 200 is insufficient; verify business state, versions, and recovery.

## 36. Anti-Patterns

| Anti-pattern | Problem | Fix |
| --- | --- | --- |
| Two databases mutating the same field | Conflicts | Single authority or explicit protocol |
| Search deciding bookings | Double-booking | Commit at the source |
| Non-atomic dual writes | Partial updates | Outbox/CDC, appropriate workflows |
| Assuming broker delivers exactly once | Duplicate effects | Idempotent consumers |
| Exposing raw CDC schemas only | Tight coupling | Domain event contracts |
| Applying by arrival time | Projection moves backward | Version/ordering guards |
| No event ID | Cannot deduplicate | Stable identity |
| Cache invalidation ignoring races | Stale cache revives | Conditional/version-aware fill |
| Rebuilding without watermarks | Drops new writes | Snapshot + catch-up |
| ACKing broker before view commits | Lost updates | Safe ACK/replay |
| Treating a Saga as try/catch | Crashes lose workflow | Durable state/compensation |
| No reconciliation | Silent drift | Scheduled compare/repair |
| No data lineage | Incomplete privacy deletion | Audit copies/retention |
| No on-call ownership | Prolonged incidents | Runbooks and clear accountability |

## 37. Runbook When Search Projector Lags

1. Identify affected listings/tenants and lag magnitude.
2. Check whether the source DB is still committing and writing outbox entries.
3. Check relay pending age and publish failures.
4. Check broker consumer lag, retention, and DLQ.
5. Check search indexing throughput, disk, and refresh visibility.
6. Enable degraded mode; do not advertise unverified availability.
7. Replay with event ID/version guards under rate limits.
8. Reconcile against the source.
9. Verify lag and query latency return within SLO.
10. Write a postmortem and update alerts.

Never manually patch search documents and declare the incident fixed while the producer or consumer continues corrupting data.

## 38. Step-by-Step Migration from a Monolith

Suppose initially one PostgreSQL database stores listings/bookings and serves SQL search.

1. Profile search queries and test indexing/query tuning first.
2. Define search documents and event contracts.
3. Add outbox/CDC and backfill the search index.
4. Catch up changes from the snapshot watermark.
5. Shadow-read to compare latency and coverage; relevance differences may be intentional.
6. Canary search traffic behind a feature flag.
7. Keep booking commits on the authoritative DB.
8. Prepare route rollback, rebuilds, and privacy deletion.

**Separating the read path does not mean moving write authority.** Phased rollouts reduce blast radius.

## 39. Architecture Decision Record Template

~~~yaml
decision: "Add search projection for listing discovery"
businessGoals:
  - "Full-text search, facets and ranking"
  - "No double-confirmed booking"
authoritativeOwners:
  listing:
    service: "Listing Service"
    store: "Document or relational DB"
  booking:
    service: "Booking Service"
    store: "Transactional DB"
derivedStores:
  search:
    role: "Eventually consistent read model"
    sourceEvents:
      - "ListingUpdated"
      - "InventoryChanged"
    freshnessSlo: "Explicit and measurable"
    rebuild: "Snapshot plus CDC/events"
  cache:
    role: "Replaceable"
    policy: "TTL and version-aware invalidation"
eventDelivery:
  pattern: "Transactional outbox with relay/CDC"
  semantics: "At least once; dedupe required"
  ordering: "Per aggregate/source version"
invariants:
  - "Booking authority decides confirmation"
  - "Retry cannot duplicate booking effect"
failureBehavior:
  searchDown: "Degrade discovery"
  sourceDown: "Do not confirm from stale view"
security:
  - "Least privilege"
  - "Tenant isolation"
  - "PII retention and deletion"
operations:
  - "Lag monitoring"
  - "DLQ and reconciliation"
  - "Rebuild and restore drills"
tradeoffs:
  benefit: "Rich search and isolated query workload"
  cost: "Eventual freshness and pipeline complexity"
~~~

This is an **architecture document template**, not a deployment config. Replace generic placeholders with your system's concrete choices and criteria.

## 40. Practical Exercises

### Exercise 1 — Source of truth

A system has PostgreSQL for bookings, OpenSearch for listing search, and a Redis cache. Who is authorized to commit inventory changes? What representations do search and cache hold?

**Hint:** Booking authority; the others are read copies.

### Exercise 2 — Two writers

Listing Service and Search Service both edit `title` across two DBs. Construct a conflicting schedule and redesign ownership.

**Hint:** authoritative writer and domain events.

### Exercise 3 — Dual-write

Booking commits successfully, search update times out, and the client retries with a new booking ID. What failures can happen and how do you fix them?

**Hint:** unknown outcome, idempotency, outbox.

### Exercise 4 — Outbox

Describe a local transaction writing both a reservation and an outbox event. How do crashes before and after COMMIT differ?

**Hint:** commit together or roll back together.

### Exercise 5 — Relay duplicates

The relay publishes an event and crashes before updating its state. The consumer receives the event twice. How do you prevent applying a delta twice?

**Hint:** `eventId` deduplication inside an atomic boundary.

### Exercise 6 — Snapshots and deltas

Compare `SetRemaining(0,v7)` against `Decrement(1,v7)` when v7 arrives before v6. Why might they require different ordering rules?

**Hint:** state snapshots are self-contained; deltas require full sequence.

### Exercise 7 — Multi-owner search

`title` comes from Listing Service v11 and availability comes from Booking Service v7. Design version guards to prevent cross-overwriting.

**Hint:** per-source versions.

### Exercise 8 — Cache race

A reader reads source v6, a writer commits v7 and invalidates, and the slow reader writes v6 to cache afterward. Name two ways to reduce this risk.

**Hint:** version-aware cache fill, TTL, authoritative path.

### Exercise 9 — Stale search

Search reports availability, while Booking DB reports sold out. What should the UI and Booking API do?

**Hint:** search hints are not transactional commitments.

### Exercise 10 — Read-your-writes

A user edits `title` and sees the old title in search. Propose two ways to meet expectations without turning search into a transaction authority.

**Hint:** read the source or wait for a version watermark.

### Exercise 11 — CDC

Why is a raw row change from CDC not automatically a domain event with a stable contract?

**Hint:** internal schema differs from business semantics.

### Exercise 12 — Event sourcing

Distinguish integration events from a canonical event log. What else is needed to replay all state?

**Hint:** complete history, ordering, retention, schemas.

### Exercise 13 — Reconciliation

Source `L42` is at version 10 while Search is at version 8. Design detection and repair with version guards.

**Hint:** compare watermarks, replay/reindex.

### Exercise 14 — Saga

Inventory hold succeeds, payment authorization fails. Design the states and compensation.

**Hint:** durable state and idempotent release.

### Exercise 15 — Unknown payment outcome

The provider already captured payment, yet the client timed out. Why is retrying with a new payment intent dangerous?

**Hint:** idempotency key, query status.

### Exercise 16 — Privacy deletion

A user requests PII deletion. List all stores, streams, and backups that may still retain data and design propagation.

**Hint:** source, cache, search, warehouse, events, object storage, snapshots.

### Exercise 17 — Java demo

Run `PolyglotProjectionDemo`. Why does v2 before v1 report a gap, and why does redelivering v1 not move the projection backward?

**Hint:** strict `aggregateVersion` ordering.

### Exercise 18 — Rebuild

Snapshot v10 arrives after CDC event v11. How do you prevent the snapshot from overwriting newer state?

**Hint:** version guards and watermarks.

### Exercise 19 — Freshness

Commit at 10:00:00, event published at 10:00:01, consumer applied at 10:00:04, search visible at 10:00:07. What is the actual user-visible lag?

**Hint:** 7 seconds.

### Exercise 20 — Is polyglot needed?

An MVP has 20,000 listings and simple search. The team wants PostgreSQL, MongoDB, Redis, Kafka, Cassandra, and OpenSearch immediately. Evaluate the benefits and total costs.

**Hint:** benchmark and favor simplicity.

### Exercise 21 — Failure matrix

Propose behavior when Redis, the broker, search, or Booking DB goes down one at a time. When is fail-closed mandatory?

**Hint:** never confirm bookings from stale projections.

### Exercise 22 — Least privilege

Search Service holds credentials to update Booking DB for fast syncing. What risks arise and how should permissions be replaced?

**Hint:** owner APIs/events, least privilege.

### Exercise 23 — Schema migration

Migrate `price: double` to `priceMinor: long` and `currency`. Write an expand–migrate–contract plan across source, events, search, Redis, and analytics.

**Hint:** compatibility, backfill, and versioned events.

### Exercise 24 — Designing a rental system

Given requirements: text/price search, no double-booking, safe payment retries, SLO-compliant search freshness, index rebuildability, and compliant PII deletion. Diagram storage ownership, outbox/CDC, API consistency, sagas, monitoring, and recovery.

**Hint:** start from invariants and authority, not database names.

## 41. Checklist for Adopting Polyglot Persistence

1. Which workload requires a new storage engine?
2. Can the existing DB satisfy it with indexing/query tuning?
3. Which fields are replicated?
4. Who is the authoritative writer?
5. How stale may read models be?
6. Which invariants must be checked at the commit boundary?
7. Are business state and event intent committed atomically?
8. Can events be duplicated or reordered?
9. Do consumers have `eventId`/version guards?
10. Does cache invalidation have race conditions?
11. Do multi-source search documents track per-owner versions?
12. Do client retries use stable idempotency keys?
13. Are there contract tests for event schema evolution?
14. Are DLQs and replays in place?
15. Are snapshot watermarks used during rebuilds?
16. Does reconciliation detect silent drift?
17. Is freshness measured up to query visibility?
18. How is read-your-writes satisfied?
19. Are saga state and compensation durable and idempotent?
20. When source, search, cache, or broker fails, which features degrade?
21. Do tenant isolation and ACLs align with ownership?
22. Are PII retention, data residency, deletion, and backups covered?
23. Has the rebuild RTO been rehearsed?
24. Is there an on-call owner/runbook for each pipeline?
25. Do benefits outweigh operational costs?

**If you cannot pinpoint who is authorized to edit a field and what happens when an event is delayed or lost, your polyglot architecture does not yet have clear enough responsibility boundaries.**

## 42. Summary

1. **Polyglot persistence** uses multiple storage systems based on access patterns, yet never forces multiple databases if one suffices.
2. **Source of truth must be defined by domain/aggregate/field**, not by technology label.
3. **Search, caches, and analytics usually hold derived copies** that may lag within SLOs; they must never confirm bookings or payments on their own.
4. **Direct dual writes are not atomic.** An outbox in the same local transaction paired with a relay/CDC publishes events reliably.
5. **Event delivery can repeat and reorder.** Event IDs, versions, idempotent consumers, and snapshot/delta semantics are essential.
6. **CQRS and polyglot are related but not equivalent.** CQRS separates commands and queries; polyglot chooses storage by workload.
7. **Sagas coordinate workflows across multiple owners**, requiring durable state, compensation, and idempotency rather than magic cross-API atomic rollbacks.
8. **Cache invalidation and search rebuilds have races.** Version guards, CDC watermarks, and reconciliation keep data from moving backward.
9. **Data lineage, privacy, security, backups, and on-call coverage** must span every copy.
10. **Adding a storage engine adds integration contracts and operational cost**, so always measure benefits first.

**Practical rule:** before introducing MongoDB, Redis, Cassandra, or a search engine into your architecture, build a table mapping **"which data → which owner → which authoritative store → which projections → how it syncs → how it recovers on failure"**. Only when boundaries are clearly designed and tested does polyglot persistence deliver lasting value.
