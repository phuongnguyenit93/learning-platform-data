# Business Retention Limits and Per-System Enforcement Scope

In a NoSQL application, data does not live forever merely because the database still has free disk space. A login session may expire after 30 minutes; an abandoned cart may stay for a few days; sensor telemetry may be needed in raw detail briefly yet aggregated for longer-term analytics; orders and receipts may be retained under separate obligations. Beyond the primary database, that same information also appears across **caches, search indexes, read replicas, queues, logs, export files, analytics warehouses, and backups**.

Therefore, designing the **data lifecycle** must answer two groups of questions:

1. **Business retention limits:** which data category is kept for how long, counted from which event, whether exceptions exist, and what the application must do upon expiration?
2. **Per-system enforcement scope:** how is that policy enforced across MongoDB, Cassandra, DynamoDB, Redis, search engines, object storage, event streams, backups, and other data copies?

You cannot solve the whole problem by adding a `ttl` field to every record. **Business invalidity, invisibility, logical deletion, index removal, and physical reclamation** are distinct states; each storage engine has different capabilities and execution timing.

This lesson uses a multi-tenant commerce platform to design retention policies, time models, deletion workflows, anti-resurrection controls on replay or backup restore, and verification that policies are genuinely enforced.

> **Scope note:** Durations such as 30 minutes, 7 days, 90 days, and 5 years in these examples are **hypothetical design assumptions for learning**, not legally mandated retention periods. Real retention must be determined from business requirements, contracts, applicable obligations, and organizational policies. Syntax, TTLs, replication, and deletion mechanics vary by NoSQL version and product.

## 1. Why is data lifecycle part of schema design?

Suppose a system generates 300,000 operational records per day. If each record averages 1 KiB of logical data, raw bytes grow roughly as:

~~~text
One day   = 300,000 × 1 KiB ≈ 293 MiB
90 days   = 27,000,000 × 1 KiB ≈ 25.75 GiB
365 days  = 109,500,000 × 1 KiB ≈ 104.43 GiB
~~~

That is purely logical data—**excluding replicas, indexes, tombstones, metadata, logs, backups, and analytics copies**. Ignoring retention lets storage footprint and query times grow endlessly while much of the data no longer brings product value.

Conversely, deleting too early is also dangerous:

- Customers cannot view orders they just placed.
- Support teams lose records needed to resolve complaints.
- Reports miss source figures required by policy.
- The system cannot explain why a payment or state transition occurred.
- Sync pipelines still hold older events without authoritative data to validate against.

Retention is not merely storage optimization. It simultaneously touches **correctness, cost, recoverability, security, privacy, and auditability**.

### 1.1. Distinct lifecycle milestones

~~~mermaid
flowchart LR
    A["Data created"] --> B["Active & valid"]
    B --> C["Business validity ended"]
    C --> D["Stop serving / hide data"]
    D --> E["Delete or tier-move per policy"]
    E --> F["Clean up replicas and derived data"]
    F --> G["Confirm completion within scope"]
~~~

Some data does not follow this exact sequence: invoices may move to an **archive** accessible only to certain roles; a valid erasure request may shorten a lifecycle; or an approved **legal hold** may pause deletion within a defined scope. Thus, lifecycles must be defined **by data category and processing purpose**, not as one global setting.

## 2. Distinguishing concepts often conflated

| Concept | Question it answers | Example |
| --- | --- | --- |
| **Business validity** | Is the data/operation still valid for business use? | Token loses usability after 30 minutes |
| **Retention period** | How long must data be kept from a defined anchor? | Keep raw events 90 days from occurrence |
| **Visibility** | Who may still view or search the data? | Closed orders appear only in history |
| **Logical deletion** | Does the app treat the record as deleted? | `deletedAt` or `DELETED` status |
| **Physical deletion** | Has data been removed from physical storage? | Compaction reclaims tombstones, deletes objects |
| **TTL** | How does the engine expire/clean up records? | MongoDB TTL index, Cassandra `USING TTL` |
| **Archive** | Has data moved to a longer-term/infrequent tier? | Historical data stored in object storage |
| **Backup retention** | How long do backups/snapshots persist? | Snapshots expire after N days |
| **Deletion propagation** | Have derived stores and copies received the delete? | Search indexes, caches, read models |
| **Legal hold / preservation hold** | Is there an exception requiring retention? | Records preserved for an approved matter |

These concepts relate to each other yet are **not synonymous**.

For example, when a token expires at 10:30:00, APIs must reject it from that instant onward. Redis may sweep the key very quickly or with operational lag, yet **access authorization must never depend solely on when physical bytes vanish**.

### 2.1. "Deleted" is a scoped contract

When an API reports "deleted," clarify:

- No longer visible to ordinary users?
- No longer returned by direct APIs?
- Gone from read models and search engines?
- No longer authorized via caches, tokens, or shared links?
- Deletion requests dispatched to downstream systems?
- Deleted from primary storage?
- Still present in backups under published retention cycles or not?

A `DELETE_REQUESTED` status is not `DELETION_COMPLETED`. When workflows span multiple systems, completion status needs **clear measurable criteria**.

## 3. Example: data categories in a commerce platform

Suppose the system manages these categories:

| Data category | Purpose | Retention anchor | Illustrative policy |
| --- | --- | --- | --- |
| **Login sessions** | Permit access during session | `issuedAt` or `lastActivityAt` per contract | Access expires after 30 min inactivity |
| **Abandoned carts** | Let shoppers resume checkout | `lastUpdatedAt` | Clean up after 7 days without updates |
| **Raw interaction events** | Behavioral analytics | Validated, normalized `occurredAt` | Retain 90 days |
| **Orders** | Transaction history and support | `completedAt` or policy milestone | E.g., 5 years if policy approved |
| **Technical system logs** | Operational debugging | `ingestedAt` or log creation date | E.g., 14 days in hot lookup tier |
| **Daily statistical metrics** | Trend reporting | `reportDate` | E.g., 18 months if free of unnecessary sensitive data |
| **Catalog cache copies** | Reduce catalog read load | Cache refresh time | Short TTL matching freshness needs |
| **Support tickets** | Handling support cases | `caseClosedAt` | Per support policy and applicable obligations |

Columns like "retain 90 days" or "retain 5 years" are **exercise proposals only** and must not ship to production without approval from business owners and policy stakeholders.

### 3.1. Never apply one global TTL across all tables

Applying a blanket 90-day TTL to every record causes failures:

- Sessions outlive their 30-minute access lifetime.
- Orders vanish before support or retention obligations end.
- Technical logs linger far longer than needed.
- Summary tables get wiped off-schedule relative to reporting cycles.

The solution is a **data classification and retention catalog** tied to purpose, owners, time anchors, and all systems holding copies.

### 3.2. One fact appears across many systems

Order `O900`'s status may exist in:

~~~text
Orders (authoritative source)
  ├── Customer order history (read model)
  ├── Shop dashboard (read model)
  ├── Search index
  ├── Redis cache
  ├── Event stream / CDC
  ├── Analytics warehouse
  ├── Logs/traces containing orderId
  └── Backups/snapshots of all systems above
~~~

**Deleting a record in `Orders` does not make the other copies disappear automatically.** Every fan-out path needs matching retention or deletion propagation rules.

## 4. Defining the exact retention anchor

A policy saying "keep 90 days" is incomplete without stating **90 days from when**.

Distributed systems contain multiple timestamps:

| Field | Recorded by whom? | What retention can it anchor? |
| --- | --- | --- |
| `occurredAt` | Event source / client / device | Retain from observed event time, with clock checks |
| `receivedAt` | API or ingress server | Retain from system ingestion time |
| `createdAt` | Record-owning service or DB | Retain from record creation |
| `lastActivityAt` | Auth / cart service | Sliding expiration from valid activity |
| `completedAt` | Workflow confirming order completion | Begin post-completion retention |
| `closedAt` | Support service closing case | Post-closure retention |
| `issuedAt` | Document/token issuer | Lifetime from issuance |
| `expiresAt` | Calculated per policy | Absolute deadline for checks or cleanup |
| `deletedAt` | Authorized deletion actor/service | Deletion audit trail; never substitutes for expiry date |

### 4.1. Event time versus ingest time

A device sends an event:

~~~text
occurredAt = 2026-08-01T09:00:00Z
receivedAt = 2026-08-20T10:00:00Z
~~~

If retention is "90 days from `occurredAt`," the deadline counts from **Aug 01**, not **Aug 20**. Setting a 90-day TTL at insertion on Aug 20 retains data physically ~19 days longer than business policy defines.

Conversely, if policy states "90 days from when the system received the event," `receivedAt` is the right anchor. Both approaches can be valid, yet **must never be swapped accidentally**.

### 4.2. Client clocks can be wrong

Device clocks can run fast or slow; untrusted actors could send `occurredAt` decades in the past to force immediate deletion, or far in the future to prolong storage.

A defensive strategy can:

1. Preserve source timestamps within allowed bounds for history.
2. Record `receivedAt` from a trusted server clock.
3. Validate skew between the two timestamps per event type.
4. Flag events with anomalous clocks.
5. Explicitly specify **which retention anchor is authoritative** for anomalies.

Never blindly trust arbitrary client-sent `occurredAt` values as the deletion trigger for critical data without validation.

### 4.3. Absolute retention versus sliding expiration

**Absolute deadline:**

~~~text
issuedAt   = 10:00
expiresAt  = 10:30
Activity at 10:20 does not alter expiresAt.
~~~

**Activity-based sliding deadline:**

~~~text
lastActivityAt = 10:00 -> expiresAt = 10:30
Valid activity at 10:20 -> expiresAt = 10:50
~~~

With sliding expiration, update deadlines in both the policy source and TTL/cache engines. You can also cap it with an **absolute maximum lifetime**, preventing sessions from living forever through continuous activity.

A contract might specify:

\[
\text{expiresAt} =
\min(\text{lastActivityAt} + 30\ \text{minutes},
     \text{issuedAt} + 12\ \text{hours})
\]

This is a business example, not a universal auth default.

## 5. Durations, calendar days, and timezones

"Keep 30 days" has two interpretations:

1. **30 × 24 hours** from an instant.
2. **Through the end of the 30th calendar day** in a specified timezone.

These differ, especially in regions observing **daylight saving time (DST)**.

### 5.1. Duration in seconds

For a session valid exactly 30 minutes:

\[
\text{expiresAt} = \text{issuedAt} + 1800\ \text{seconds}
\]

For absolute elapsed-duration rules, UTC instants and `Duration` fit cleanly.

### 5.2. Calendar-based retention

Example: "retain through end of Dec 31 in the business unit's local time." You must know the **IANA time zone**, compute the start of the following day in that zone, and convert to an instant:

~~~text
retentionEndLocalDate = 2027-12-31
zone = Asia/Ho_Chi_Minh

deadline = start of 2028-01-01 in Asia/Ho_Chi_Minh
           converted to UTC instant
~~~

Never default to UTC midnight when business rules refer to a store's local calendar day in another timezone.

### 5.3. Half-open intervals [from, to)

To query or identify expired data, use intervals **inclusive of start and exclusive of end**:

~~~text
createdAt >= from
AND createdAt < to
~~~

This avoids guessing "the last millisecond of the day" across engines with differing timestamp precisions. An event falling exactly at `to` belongs to the next interval.

## 6. Codifying retention policies as contracts

A policy needs enough detail to implement and audit, rather than vague prose like "keep for a reasonable period."

**Illustrative** YAML example (not a default config for any database):

~~~yaml
policyId: raw-events-v1
dataClass: EVENT_RAW
businessOwner: analytics-team
systemOwner: data-platform-team
retention:
  anchorField: occurredAt
  duration: P90D
  timezone: UTC
  policyVersion: 1
access:
  visibleAfterExpiry: false
  allowedPurposes:
    - operational-analytics
deletion:
  source: events_primary
  derived:
    - events_search
    - events_data_lake_raw
    - events_cache
  streamHandling: replay-with-expiry-gate
  backupHandling: expiry-and-restore-reconciliation
exceptions:
  allowed: true
  approvalRequired: true
  auditRequired: true
observability:
  measureExpiredReadableRecords: true
  measureDeletionLag: true
~~~

`P90D` is ISO-8601 duration notation in days illustrating policy structure. Implementation must clarify whether that means **90 calendar days** or **90 × 24 hours**, especially when days follow a DST-observing timezone.

### 6.1. Minimum required fields

| Attribute | Meaning |
| --- | --- |
| `policyId/version` | Identifies the applied policy version |
| `dataClass` | Data or record class governed by the policy |
| `businessOwner` | Who authorizes purpose and duration |
| `systemOwner` | Who implements, operates, and verifies |
| `anchor` | Timestamp starting the retention clock |
| `duration/deadline` | Retention span or exact cutoff |
| `scope` | Databases, indexes, caches, files, logs, backups, downstream stores |
| `action` | Hide, revoke, delete, archive, aggregate, or anonymize |
| `exception/hold` | Who may suspend deletion, and within what scope |
| `evidence` | How each system proves policy enforcement |

### 6.2. Not all derived data remains identifiable

A summary table storing daily transaction counts may follow different policies from individual order records. Yet **aggregating data does not automatically make it fully anonymous**: tiny cohorts, joinable keys, or rare attributes can still allow re-identification.

Before permitting longer retention on aggregated data, evaluate whether it still contains protected details or can be linked back to individuals.

## 7. Classifying systems and enforcement scope

A retention policy must trace the **data propagation paths** from the source to every target.

~~~mermaid
flowchart TD
    A["Authoritative source / Primary DB"] --> B["Read model / Projection"]
    A --> C["Search index"]
    A --> D["Redis cache"]
    A --> E["CDC / Event stream"]
    E --> F["Analytics / Data lake"]
    E --> G["DLQ / Replay store"]
    A --> H["Backups / Snapshots"]
    B --> I["Projection backups"]
    C --> J["Search snapshots"]
    F --> K["Exports / Reports"]
~~~

A scope inventory can be structured as:

| System / location | Role | Action required upon expiration |
| --- | --- | --- |
| Primary DB | Authoritative store | Stop serving per rules; delete/archive when eligible |
| Replicas | Read scaling / fault tolerance | Ensure mutations or TTLs replicate per engine mechanics |
| Read models | Query-optimized tables | Delete/update projections; block stale events from recreating |
| Caches | Latency reduction | TTL/invalidation; never treat cache miss as source delete |
| Search/vector indexes | Search | Remove content and metadata; verify queries leak nothing |
| Event streams / CDC | Change distribution | Log retention, access control, replay gates |
| DLQ / retry storage | Stores failed events for retry | Bounded lifetime; validate policy before replay |
| Data lake / analytics | Aggregation and analysis | Expiration, partition/object deletion, derived-table handling |
| Logs/traces/APM | Diagnostics | Avoid logging sensitive payloads; dedicated retention |
| Object storage | Files, images, exports, archives | Lifecycle rules, delete markers/versioning, cross-region copies |
| Backups/snapshots | Disaster recovery | Retention cycles, permissions, restore-safe deletion |
| Offline devices | Synced later | Client storage policies, remote wipe/sync where supported |

### 7.1. Core point: one logical source does not mean one physical copy

An Order may have a **single business authority** in the Orders service, yet exist across multiple replicas in Cassandra or MongoDB. Replicas **are not independent business sources**, yet physical copies still belong within retention enforcement scope.

If a Customer History projection caches select Order fields, it also needs retention and deletion controls; never dismiss user-facing data as "just a cache."

### 7.2. Deleting in one system does not guarantee deletion in others

Example:

~~~text
Order O900 is marked DELETED in source.
Search index still holds O900 for 20 minutes.
Redis cache still holds O900's title and total.
Event stream still holds older events.
A worker replays an older event and rewrites O900 into search.
~~~

If direct source queries block it while search still returns details, the policy is not fully enforced. **Enforcement scope must cover indirect access paths and resurrection vectors.**

## 8. NoSQL TTL is only one enforcement mechanism

TTL (*time to live*) lets a storage engine mark or delete records once they reach a certain age. TTL works well for simple lifecycles, yet has clear limits:

- Some engines measure TTL from **write time**, not business `occurredAt`.
- Some require an **absolute deadline** field.
- Cleanup often runs **asynchronously**.
- Copies persist in backups and snapshots.
- TTL does not clear exports, separate caches, or logs.
- TTL interacts with updates: new writes may alter or strip expirations.
- Policies with **exceptions or legal holds** rarely work safely using rigid per-row TTLs alone.

| Requirement | Does TTL solve it alone? |
| --- | --- |
| Delete test records 7 days after write | Often a great fit |
| Block session use at exact deadline | **Insufficient**; API must enforce deadline |
| Retain 5 years from order completion | Must set right anchor; may need dedicated workflow |
| Keep orders under legal hold | Needs exception mechanism and access controls |
| Delete the same entity across 7 downstream stores | No; needs orchestration/propagation |
| Stop old event replays from recreating deleted data | No; needs versions/tombstones and expiry gates |
| Ensure data is gone from old backups | No; needs retention/restore policies |

The following sections illustrate how different TTL mechanisms behave.

## 9. MongoDB: deadline-based TTL indexes

MongoDB supports BSON `Date` (milliseconds since Unix epoch) and **TTL indexes** to remove documents once expired per index policy. The TTL monitor runs in the background; deletions can lag past the exact deadline.

### 9.1. Sessions with absolute deadlines

Example `sessions` collection:

~~~javascript
db.sessions.insertOne({
  _id: "sess-123",
  tenantId: "merchant-a",
  userId: "U42",
  issuedAt: ISODate("2026-11-14T09:00:00Z"),
  expiresAt: ISODate("2026-11-14T09:30:00Z")
});

db.sessions.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);
~~~

`expireAfterSeconds: 0` takes the deadline directly from **each document's `expiresAt` field**. This straightforwardly handles sessions with varying lifetimes.

Because background cleanup does not guarantee exact-millisecond deletion, auth logic still must enforce:

~~~text
IF session does not exist OR now >= session.expiresAt:
    reject session
ELSE:
    proceed with remaining authorization checks
~~~

Never treat a `findOne` returning a document as proof the session is still valid.

### 9.2. TTL from creation time

If all technical logs stay for **14 × 24 hours from write time**, index `createdAt` with a seconds offset:

~~~javascript
db.technicalLogs.createIndex(
  { createdAt: 1 },
  { expireAfterSeconds: 1209600 }
);
~~~

`1209600 = 14 × 24 × 3600`. If a log carries a past `createdAt`, its expiration counts from that field's value rather than index creation time.

When requirements specify **calendar days in a business timezone**, compute exact `expiresAt` in the policy-owning layer and use a deadline TTL index rather than passing fixed seconds that drift across calendar boundaries.

### 9.3. What TTL indexes do NOT handle

- Never delete documents already exported to object storage.
- Never clean application-managed caches or search indexes.
- Never check legal holds unless TTL design excludes held records.
- Never scrub prior backups containing the document.
- Never guarantee "document vanishes physically at the exact instant of `expiresAt`."

If records can receive preservation exceptions, build **hold-aware storage or deletion workflows** instead of applying blanket TTLs and hoping holds are respected.

## 10. Cassandra: TTL, tombstones, and compaction

In Cassandra, TTL can be attached on CQL writes. That suits event data with uniform lifecycles, yet **TTL inherently anchors to write time**, unaware of business timestamps in an `occurred_at` column.

### 10.1. Daily event table

~~~sql
CREATE TABLE raw_events_by_tenant_day (
    tenant_id text,
    day_utc date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY (
        (tenant_id, day_utc),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
~~~

`day_utc` is a bucket derived from `occurred_at` in UTC. Queries reading one day supply the full partition key. Queries spanning multiple days must read multiple partitions and merge.

### 10.2. 90-day TTL from write time

~~~sql
INSERT INTO raw_events_by_tenant_day (
    tenant_id, day_utc, occurred_at,
    event_id, event_type, payload
) VALUES (
    'merchant-a',
    '2026-11-14',
    '2026-11-14T09:00:00Z',
    85c1bdc5-9367-4648-a283-408cfc74e5db,
    'ORDER_VIEWED',
    '{"orderId":"O900"}'
) USING TTL 7776000;
~~~

`7776000 = 90 × 24 × 3600` seconds. Under TTL semantics, data expires relative to write time, **not automatically from `occurred_at`**.

If business policy requires retaining until:

\[
\text{deadline} = \text{occurredAt} + 90\ \text{days}
\]

the application can compute **remaining TTL at write time**, or run deadline-driven cleanup. Pay special attention to late events and TTLs already expired before ingestion.

Example:

~~~text
occurredAt   = 2026-08-01T09:00:00Z
receivedAt   = 2026-10-29T09:00:00Z
deadline     = 2026-10-30T09:00:00Z

Remaining TTL at write time ≈ 1 day,
not 90 days.
~~~

If the deadline already passed, policy may dictate **not writing the raw event to the hot store**, rather than inserting with TTL `0` (which carries engine-specific meaning). Whether to route it elsewhere for investigation must be specified separately.

### 10.3. Tombstones do not vanish immediately

When Cassandra data expires or is deleted, the engine creates/retains **tombstones** so replicas and reads know the data was removed. Physical reclamation waits for **compaction, safety checks, and repair schedules**.

Consequences:

- TTL does not erase physical bytes the instant it expires.
- Reading partitions with heavy expirations scans many tombstones.
- Even a `LIMIT 20` query can become expensive if it walks past thousands of tombstones to find 20 live rows.
- Bulk deletes inside a partition create I/O and compaction pressure.

**Never arbitrarily lower `gc_grace_seconds` just to clean up faster.** When replicas hold distributed copies, purging tombstones before offline replicas repair risks resurrecting stale data. Tune only alongside your repair strategy and actual deployment traits.

### 10.4. TTL on data updates

In Cassandra, TTL binds to written cell values; an `UPDATE` can alter TTLs on updated columns. Never assume a row keeps one immutable deadline across subsequent writes.

For "keep 90 days from event occurrence," ensure all write/update paths apply **a consistent deadline** so updating a payload never inadvertently extends the record's lifetime.

### 10.5. Time-window compaction and chronological data

Chronologically appended event tables with uniform TTLs can fit time-series compaction strategies such as **TimeWindowCompactionStrategy** in supporting Cassandra setups.

However, evaluate:

- Whether late events write into older time windows.
- Whether mixed TTLs coexist in one table.
- Whether older rows undergo frequent updates/deletes.
- Whether write windows create SSTables with uneven expiration times.

Having `occurredAt` and TTL does not make TWCS optimal automatically. Measure tombstones, SSTable counts, read latency, and compaction on realistic workloads.

## 11. DynamoDB: TTL via epoch seconds

DynamoDB supports TTL driven by a numeric attribute holding a **Unix epoch timestamp in seconds**, configured at the table level.

Example item:

~~~json
{
  "PK": "SESSION#sess-123",
  "SK": "META",
  "tenantId": "merchant-a",
  "userId": "U42",
  "expiresAtEpochSeconds": 1794648600
}
~~~

The epoch value above illustrates format only. Always compute from real instants and **never confuse seconds with milliseconds**.

In Java:

~~~java
long expiresAtEpochSeconds = expiresAtInstant.getEpochSecond();
~~~

### 11.1. Expired items remain readable until swept

DynamoDB deletes TTL items **asynchronously**, with no guarantee of disappearance at the exact deadline. Queries can still see overdue items until background deletion finishes.

For sessions:

~~~text
Read item by PK/SK
    -> if missing: reject
    -> if now >= expiresAtEpochSeconds: reject
    -> if valid: continue permission checks
~~~

If using a filter expression to exclude expired items, remember DynamoDB still reads and consumes capacity before filtering; filters do not make broad scans cheap.

### 11.2. TTL and secondary indexes

Items may also appear in Global Secondary Indexes. When TTL deletes a base-table item, indexes update per system mechanics, yet **unrun TTL sweeps** mean the item still exists and remains queryable.

Never rely solely on GSI presence/absence as your access control rule. Also account for index, cross-region replication, and stream propagation lags.

### 11.3. TTL does not span linked data stores

If a DynamoDB item streams to OpenSearch or an analytics warehouse, table TTL **does not apply directly** to copies written elsewhere. Consumers must process delete events, or a dedicated reconciliation/expiry job must clean downstream stores.

When replaying older events, consumers must check current retention policies before recreating documents in read models.

## 12. Redis: short lifecycles and relative TTLs

Redis commonly stores sessions, caches, rate-limit state, and ephemeral data. TTL is ubiquitous here, yet avoid treating Redis as the sole source of truth for everything.

### 12.1. Expiring after a duration

~~~text
SET session:sess-123 active EX 1800
TTL session:sess-123
PTTL session:sess-123
~~~

`EX 1800` sets a 1,800-second (30-minute) lifetime from command execution. `TTL` returns remaining seconds; `PTTL` returns milliseconds.

### 12.2. Absolute deadlines

Redis also supports absolute expiration timestamps via matching commands/options:

~~~text
SET session:sess-123 active EXAT 1794648600
~~~

`EXAT` takes **Unix epoch seconds** (with `PXAT` for milliseconds). For absolute deadlines, compute timestamps from trusted business clocks—never accept arbitrary client-supplied timestamps for security tokens.

### 12.3. Updates can alter TTL

Overwriting a value with `SET` without preserving TTL clears its existing expiration. If a service refreshes cached content while forgetting to reapply the deadline, the key lingers longer than policy permits.

For sliding sessions, actively recompute and update deadlines; for absolute sessions, never accidentally extend the maximum ceiling on every request.

### 12.4. Eviction is not expiration

Redis can be configured with **eviction** policies when memory fills. Cache keys can be evicted **before** their TTL expires. Conversely, a business-expired token must still be blocked in auth logic regardless of keyspace cleanup timing.

Therefore:

- A **cache miss** does not mean a business fact never existed.
- A **cache hit** does not prove access privileges remain valid.
- Never rely on Redis cache alone to store transaction evidence requiring long-term retention.

## 13. Search engines and vector indexes: projection retention

Platforms often feed order, product, or article descriptions into a **search index** for full-text or vector similarity search. Index data is **derived data**, yet can still contain sensitive information.

### 13.1. Source deletion does not auto-purge search results

Suppose the source deletes `doc-101`:

~~~text
Primary database: doc-101 = DELETED
Search index:      doc-101 still returned
Vector index:      doc-101 embeddings still present
Search cache:      stale results still cached
~~~

To complete policy enforcement, pipelines must **delete/upsert per new state**, then verify queries across authorized APIs stop returning the document.

With asynchronous refresh or segment merges, logical query invisibility and physical byte reclamation happen at different times.

### 13.2. Index/time-bucket retention

Search engines like Elasticsearch and OpenSearch offer index lifecycle policies for rolling over and deleting indexes by age, size, or operational rules.

Example:

~~~text
events-2026-11-12
events-2026-11-13
events-2026-11-14
~~~

When every document in an index shares one retention window and anchor, **dropping entire time-bucket indexes** is simpler than deleting individual documents. However:

- Index age does not always equal the age of every event inside.
- Late events may land in newer indexes with older `occurredAt` values.
- Indexes mixing multiple data classes with differing TTLs cannot be dropped wholesale.
- Index snapshots, replicas, and exports require separate retention.

**Index management rules do not automatically enforce per-document retention** unless buckets and timestamps are genuinely aligned.

### 13.3. Embeddings are also controlled data

Even after deleting raw text, embeddings, metadata, linked IDs, and ANN graphs can still reflect protected information. Never assume vector embeddings are automatically anonymous.

On source deletion, address:

- Source vectors.
- IDs and metadata in the vector store.
- Replicas and shards.
- Search result caches.
- Snapshots used for rebuilds.
- Reindex pipelines that might reintroduce deleted documents.

## 14. Object storage, data lakes, and exports

Many NoSQL systems export data into JSON/Parquet/CSV files in object storage for analytics. **Primary database TTLs never execute on exported files.**

### 14.1. File- or partition-based retention

A data lake layout:

~~~text
s3://example-analytics/events/day=2026-11-12/part-000.parquet
s3://example-analytics/events/day=2026-11-13/part-001.parquet
...
~~~

If every row in a file belongs to the same retention class and date, partition/object lifecycle rules stay simple. If files mix multiple days or multiple tenants with differing policies, deleting whole files either:

- Deletes data early that must be kept, or
- Retains expired rows too long.

In those cases, design **partitioning by retention class, file rewrites, or record-level deletes** supported by your table/lakehouse format.

### 14.2. Object versioning and delete markers

In versioned object storage, deleting an object often creates only a **delete marker** or updates the current pointer. Noncurrent versions persist and remain recoverable by principals with version-history access.

Policies must cover:

- Current versions.
- Noncurrent versions.
- Cross-region/cross-bucket replication.
- Snapshots and backups.
- Exports written to alternate paths.

Never claim "physically erased" solely because a delete on the current key succeeded.

### 14.3. Archiving changes access tiers, not retention exemptions

Moving an Order to an archive reduces hot query load, yet archived data still requires:

- A valid retention purpose.
- Defined retention length and expiration anchor.
- Tighter access permissions where needed.
- Scoped lookup capability.
- Policy-driven deletion or restore mechanisms.

Moving to archive after 1 year and purging after 5 years are **two separate milestones**, never "archived means kept forever."

## 15. Logs, metrics, tracing, queues, and dead-letter queues

Operational telemetry easily becomes an **unintended copy** of business data.

### 15.1. Logs should not carry full sensitive payloads

A log line like:

~~~text
INFO order_request tenant=merchant-a orderId=O900 status=PAID
~~~

is far safer than logging entire requests with phone numbers, addresses, tokens, or payment details. Still, even `orderId` and `tenantId` may require protection depending on context.

Logging policies should define:

- Allowed fields.
- Redaction/masking at the source.
- Retention for hot logs and log archives.
- Access and export permissions.
- Deletion traceability when valid requests apply.

### 15.2. Queue retention differs from business retention

An event stream may retain messages for 7 days for consumer replay. This **does not mean business data inside messages may remain 7 days beyond source retention**, nor may consumers resurrect expired data.

During replay:

~~~text
for each event:
    determine dataClass, sourceVersion, deletion marker
    check whether data is still allowed to build projections
    if expired/deleted per policy: skip or apply delete
    if still valid: apply event idempotently
~~~

### 15.3. DLQs and retry storage

Dead-letter queues hold failed events. Without bounded retention and access controls, DLQs can retain payloads longer than the primary database.

Require:

- Dedicated DLQ TTL/retention.
- Alerts before messages expire unresolved.
- Replay procedures checking permissions and current policies.
- Guards preventing stale failed messages from recreating deleted data.

## 16. Backups, snapshots, and restores must not resurrect old data

Backups are tricky because their very purpose is **preserving historical state** for incident recovery. A backup predating a delete naturally holds the deleted record.

### 16.1. Two timelines to manage

Suppose:

~~~text
Nov 01: Snapshot B1 taken, containing Order O900.
Nov 05: O900 deleted per policy.
Nov 10: Primary DB fails, restored from B1.
~~~

Restoring as-is and reopening APIs makes `O900` **reappear** despite the prior deletion.

You need a **restore-safe deletion strategy**:

1. Persist authoritative deletion markers or a durable ledger per policy.
2. After restore and before serving queries, reapply deletions occurring after the snapshot timestamp.
3. Run expiry/reconciliation for records now past retention at current time.
4. Rebuild or resync search, caches, and read models.
5. Verify access controls before reopening the system.

### 16.2. Retaining deletion proof without retaining payloads

A **deletion ledger** can store minimally:

~~~json
{
  "subjectType": "ORDER",
  "subjectKeyHash": "hash-or-pseudonymous-reference",
  "deletionVersion": 12,
  "deletedAt": "2026-11-05T10:00:00Z",
  "policyId": "orders-retention-v2"
}
~~~

This is a design example; pseudonymous hashes/IDs can still constitute protected data and do not guarantee strict anonymization. Keep ledgers strictly for necessary purposes with tight access controls and dedicated retention.

The ledger must identify **which records must stay suppressed on restore** without storing the sensitive payload requested to be erased.

### 16.3. Backup retention differs from primary retention

A system may specify a different lifecycle for backups than hot data, approved against obligations and technical constraints. Know:

- Where snapshots are stored and how they are encrypted.
- Who is permitted to restore.
- How long backups persist, including cross-region copies.
- Whether ad-hoc manual copies exist outside schedules.
- How the deletion ledger and latest policies are applied on restore.

**You cannot guarantee "immediately erased from all backups" via primary DB TTL alone.** Stronger requirements demand dedicated purge designs, key protections, or infrastructure-aligned backup lifecycles.

## 17. Safe multi-system deletion: states and sagas

Cross-system deletion requires orchestration and per-step tracking rather than firing one event and assuming everything finished.

~~~mermaid
sequenceDiagram
    participant API as Data Lifecycle API
    participant P as Primary DB
    participant L as Deletion Ledger
    participant S as Search/Projection
    participant C as Cache
    participant A as Analytics

    API->>P: Block access / mark deleted with version
    P-->>API: Confirm source state
    API->>L: Persist deletion decision durably
    API->>S: Request projection removal
    API->>C: Invalidate related keys
    API->>A: Delete or update derived data
    S-->>API: Acknowledgment
    C-->>API: Acknowledgment
    A-->>API: Acknowledgment
    API->>L: Record outcomes / exceptions
~~~

This diagram shows logical steps. Real execution ordering must ensure **crashes mid-flow can resume safely**. Without a shared transaction across systems, rely on retries, idempotency, and durable progress state.

### 17.1. Deletion workflow states

Example:

~~~text
REQUESTED
  -> VALIDATED
  -> ACCESS_BLOCKED
  -> PROPAGATING
  -> VERIFIED
  -> COMPLETED
~~~

Exception branch:

~~~text
REQUESTED
  -> HOLD_REVIEW
  -> HELD (if valid basis and approved)
  -> RESUMED (when hold expires/lifts)
  -> ...
~~~

Steps can fail; never jump to `COMPLETED` before required systems confirm or fall under approved retention/recovery rules.

### 17.2. Idempotent deletion

A worker may receive the delete request for `O900` twice. Desired outcome:

~~~text
DELETE O900 (attempt 1) -> deleted or access blocked
DELETE O900 (attempt 2) -> remains deleted
~~~

Never trigger new business side effects on duplicate events. Request IDs, versions, and progress state make retries safe.

### 17.3. Losing a downstream system

Suppose the search index is temporarily unreachable:

~~~text
Primary: ACCESS_BLOCKED
Cache:   INVALIDATED
Search:  PENDING_RETRY
Lake:    COMPLETED
~~~

The workflow retains `PENDING_RETRY`, schedules retries, and alerts if SLAs breach. Meanwhile, search APIs may need to **check authoritative deletion state** before returning results if policy requires immediate suppression.

## 18. Preventing "resurrection" from stale events or backfills

A common scenario:

~~~text
v1: create Order O900
v2: update Order O900
v3: delete Order O900

Projector already processed v3.
Later, broker replays v2.
~~~

If the projector blindly applies `UPSERT` at `v2`, `O900` reappears in the read model.

### 18.1. Do not rely only on TTL; enforce version/deletion gates

Conceptual algorithm:

~~~text
apply(event):
    policy = retentionPolicyFor(event.dataClass)
    currentState = authoritativeStateOrLedger(event.entityId)

    if event.version <= currentState.lastAppliedVersion:
        ignore or confirm already applied
        return

    if currentState.deleted:
        do not recreate from older event
        return

    if event.payload has expired under current policy:
        do not create readable projection
        record handling result
        return

    apply projection mutation idempotently
    persist progress safely
~~~

This pseudocode illustrates policy logic, **not a complete atomic transaction**. Updating projections and persisting `lastAppliedVersion` across two separate stores still allows crashes in between. Use proper atomic operations or retry/reconciliation so progress is never marked done before projection updates succeed.

### 18.2. Why deletion watermarks matter

If a secondary table deletes the row completely and loses its version history, a stale `UPSERT` has nothing to compare against and inserts the row back.

Mitigations:

- Keep a **business tombstone / deletion ledger** with version long enough to span replay and restore windows.
- Key streams by entity ID for sequential processing where supported.
- Validate deadlines and source state before creating read models from events.
- After backfills/restores, run reconciliation scans to purge expired or deleted rows.

### 18.3. Never treat event time as version

An event with a newer `occurredAt` is not necessarily a newer authoritative update. Client clocks drift, and events arrive late. For stateful business entities:

~~~text
sourceVersion / sequence
    governs order of confirmed changes

occurredAt
    describes when the event was observed

receivedAt
    describes when the system ingested it
~~~

Never swap these roles when applying deletes or replays.

## 19. Exceptions: legal holds, investigations, and preserved data

Automated retention may encounter records under **temporary preservation for valid, approved reasons**. Governance must be explicit:

1. Who is authorized to create or lift holds?
2. Which entities/datasets does a hold cover?
3. Under what conditions does a hold begin and end?
4. Which copies must be retained, and which still need restricted access?
5. Can TTL be disabled, or must data move to an isolated hold store?
6. Are hold changes audited and reviewed periodically?

Example metadata:

~~~json
{
  "entityType": "ORDER",
  "entityId": "O900",
  "holdId": "hold-2026-014",
  "state": "ACTIVE",
  "scope": ["orders_primary", "orders_archive"],
  "approvedByRole": "authorized-reviewer",
  "reviewAt": "2027-01-31T00:00:00Z"
}
~~~

`holdId` is an illustrative identifier. Never use an unowned, unscoped, review-less `held=true` flag that locks data forever.

### 19.1. Holds do not mean keeping every copy publicly visible

When records are preserved for dedicated review, you may retain **the authoritative copy in an access-restricted store** while still removing public views, caches, or search entries. Scope decisions follow policy and obligations rather than assuming broad access stays open.

### 19.2. Never let automatic TTL delete held data

A document under a hold-unaware TTL index will still be purged by the TTL monitor at deadline. When preservation exceptions exist, adapt **storage layout and deletion mechanics**:

- Isolate held records into a separate managed collection/bucket/store.
- Or use a cleanup service checking holds prior to deletion.
- Or safely adjust deadline models on holds where engine mechanics fit.

Ensure consistent rules cover backups, archives, read models, and downstream stores.

## 20. Changing retention policies on existing data

Suppose raw events previously stayed for 180 days, and the organization shortens retention to 90 days.

### 20.1. Do not update only ingestion code for new writes

If you only change ingest code:

~~~text
New events: 90-day TTL
Old events: already stamped with 180-day TTL
~~~

older data persists under the old policy. You need a controlled **migration/cleanup** for existing records, accounting for exceptions and downstream stores.

### 20.2. Phased policy rollout

A rollout process:

1. **Approve policy v2:** document rationale, anchor, scope, effective date, and exceptions.
2. **Inventory affected systems:** primary, replicas, search, caches, streams, lakes, backups, exports.
3. **Estimate volume:** how many rows/partitions/files expire immediately?
4. **Plan safe cleanup:** rate-limit to prevent I/O, tombstone, and index-merge spikes.
5. **Update new writes:** apply v2 deadlines and record policy version metadata where needed.
6. **Clean legacy data in batches:** checkpoint, retry, and verify rows stop serving.
7. **Reconcile downstream and snapshots:** ensure no stale copies linger out of scope.
8. **Monitor and close:** report completion rates, exceptions, and resource impact.

### 20.3. Extending retention also needs care

If older data was already physically purged with no valid recovery source, **raising retention from 90 to 180 days cannot recreate lost history**. Apply the new policy to remaining eligible data and state its effective date clearly without promising impossible recovery.

### 20.4. Never run blind bulk deletes

In Cassandra, deleting huge row counts creates massive tombstones; in MongoDB, background TTL sweeps and bulk deletes create load; in data lakes, some formats require rewriting files. Batch by time bucket, throttle rates, and maintain rollback paths for **policy state** without illegally restoring deleted data.

## 21. A consistent deadline service in Java

This class does not connect to a database directly; it demonstrates that **retention calculation can be standardized and unit-tested independently**.

### 21.1. Duration-based deadlines

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class RetentionDeadline {
    private RetentionDeadline() {}

    public static Instant fromEventTime(
            Instant occurredAt, Duration retention) {
        Objects.requireNonNull(occurredAt);
        Objects.requireNonNull(retention);
        if (retention.isNegative() || retention.isZero()) {
            throw new IllegalArgumentException(
                "retention must be strictly positive");
        }
        return occurredAt.plus(retention);
    }

    public static boolean isExpired(
            Instant deadline, Instant now) {
        Objects.requireNonNull(deadline);
        Objects.requireNonNull(now);
        return !now.isBefore(deadline);
    }
}
~~~

Example:

~~~java
Instant eventTime =
    Instant.parse("2026-11-14T09:00:00Z");
Instant deadline = RetentionDeadline.fromEventTime(
    eventTime, Duration.ofDays(90));

System.out.println(deadline);
// 2027-02-12T09:00:00Z

System.out.println(
    RetentionDeadline.isExpired(deadline, deadline)
);
// true: expired right at the deadline
~~~

Under this contract, `now >= deadline` means expired. When an API must grant access **through the end of a calendar day**, compute the deadline as **start of the next day in the target timezone** instead of a precision-fragile `23:59:59.999`.

### 21.2. Calendar-day deadlines

~~~java
import java.time.*;

public final class CalendarRetention {
    private CalendarRetention() {}

    public static Instant afterCalendarDays(
            LocalDate anchorDate, int days, ZoneId zone) {
        if (days < 0) {
            throw new IllegalArgumentException("days must be >= 0");
        }
        return anchorDate.plusDays(days)
            .atStartOfDay(zone)
            .toInstant();
    }
}
~~~

This rule computes **start of day after N days**, not necessarily "keep through end of day N." Business specs must state whether the anchor day counts and name APIs clearly.

Example of 30 calendar days ending at start of day 30 days later:

~~~java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant deadline = CalendarRetention.afterCalendarDays(
    LocalDate.parse("2026-11-14"), 30, zone);
~~~

In DST-observing zones, elapsed time between two local dates can differ from `30 × 24 hours`. That is why contracts must pick duration versus calendar periods explicitly.

### 21.3. Never treat client clocks as authoritative

An ingestion service receiving events may store:

~~~java
record RetainedEvent(
    String eventId,
    Instant occurredAt,
    Instant receivedAt,
    Instant expiresAt
) {}
~~~

At ingestion:

~~~text
1. Validate occurredAt and skew against server clock.
2. Select retention anchor per event class policy.
3. Compute expiresAt from validated anchor.
4. Store expiresAt in engine-compatible type.
5. On reads, check now < expiresAt if immediate blocking is required.
6. Clean up via TTL/sweeper while blocking expired reads.
~~~

When clients send implausible timestamps, apply defined policy—never compute `expiresAt` blindly from arbitrary client-declared values.

## 22. When TTL is insufficient: checkpointed cleanup workers

For multi-condition retention, such as:

~~~text
Delete only when:
    now >= retentionDeadline
AND legalHold = false
AND archiveStatus = COMPLETED (if policy requires archival)
AND no active business workflow requires retention
~~~

a **cleanup worker** suits better than bare TTL.

### 22.1. Pseudocode

~~~text
while worker is running:
    cutoff = trustedClock.now()
    page = findCandidates(
        expiresAt <= cutoff,
        cursor = lastCheckpoint,
        limit = 500
    )

    for record in page:
        current = recheckAuthoritativeState(record.id)

        if current already deleted:
            recordSuccess(record.id)
            continue

        if current.policyChanged or current.legalHoldActive:
            recordSkipReason(record.id)
            continue

        if trustedClock.now() < current.expiresAt:
            recordSkipReason(record.id)
            continue

        markAccessBlockedOrDeletionIntent(current)
        enqueueDependentDeletes(current.id, current.version)
        deleteOrArchiveCurrentVersion(current)
        recordProgressIdempotently(current.id, current.version)

    persistCheckpoint(page.nextCursor)
    throttleAccordingToClusterHealth()
~~~

This pseudocode shows **control flow**, not an atomic transaction. Be careful not to persist page checkpoints before all items succeed, or the worker may **permanently skip failed records**.

Sound designs typically need:

- Checkpoints advancing only across completed ranges.
- Retry queues for individual failed records.
- Idempotency by entity and version.
- Atomic conditional deletes or updates suited to the engine.
- Separation of `DELETE_REQUESTED` from `DELETE_COMPLETED`.
- Crash-safe restartability.

### 22.2. Indexes for finding expired candidates

With hundreds of millions of records, a query:

~~~text
SELECT * WHERE expiresAt <= now
~~~

is not automatically efficient across NoSQL engines. Design a **cleanup access path**:

- MongoDB: TTL index or dedicated range index.
- Cassandra: time buckets and worker index tables, or partition/time-window deletion designs.
- DynamoDB: native TTL or deadline-indexed queries when workflows need active control.
- Object storage: prefix/tag/age lifecycles or inventory + batch deletes.

**Deletion is also a query workload.** Design it around keys, indexes, and real data distributions rather than scanning the entire store every minute.

### 22.3. Bucket deletion versus row-by-row deletion

When all events in a bucket share **one retention anchor and have zero individual holds**, dropping the whole partition/index/object group once expired is simpler and cheaper than row-by-row deletion.

Never drop a whole bucket if:

- Late events inside have different deadlines.
- Multiple retention classes share the bucket.
- Any records sit under legal holds.
- Bucketing uses `receivedAt` while retention counts from `occurredAt` with large lag.

Picking the right bucketing upfront heavily determines retention complexity later.

## 23. Experiment: evaluating live versus expired records

Pure Python example demonstrating deadline semantics without connecting to a specific NoSQL store:

~~~python
from datetime import datetime, timedelta, timezone

UTC = timezone.utc
now = datetime(2026, 11, 14, 12, 0, tzinfo=UTC)
retention = timedelta(days=7)

events = [
    {"id": "E1",
     "occurred_at": datetime(2026, 11, 1, 10, 0, tzinfo=UTC)},
    {"id": "E2",
     "occurred_at": datetime(2026, 11, 10, 10, 0, tzinfo=UTC)},
    {"id": "E3",
     "occurred_at": datetime(2026, 11, 14, 11, 0, tzinfo=UTC)},
]

for event in events:
    deadline = event["occurred_at"] + retention
    expired = now >= deadline
    print(event["id"], deadline.isoformat(), expired)
~~~

Expected meaning:

~~~text
E1: expired under occurredAt + 7 days.
E2: still valid.
E3: still valid.
~~~

Switch retention to `receivedAt` or introduce a late-arriving event to observe how outcomes shift. Next, try modeling the same policy using:

1. MongoDB `expiresAt` + TTL index.
2. Cassandra `USING TTL` computed from remaining time to deadline.
3. DynamoDB `expiresAtEpochSeconds`.
4. Redis `EXAT` for a short-lived cache/session.

For each engine, pinpoint **where TTL alone falls short** and what the application layer must verify.

## 24. Verifying policy enforcement beyond deleted row counts

A system reporting "10,000 rows deleted" can still expose **expired documents** via search or cache. Verification must inspect both **read-time correctness** and **per-system deletion progress**.

| Metric / check | What to observe |
| --- | --- |
| `expired_readable_count` | Expired records still readable through APIs |
| `retention_delete_lag_seconds` | Time from deadline until deletion pipeline completes |
| `deletion_pending_by_system` | Pending requests across primary/search/cache/lake |
| `deletion_failure_total` | Deletion errors by type and system |
| `replayed_expired_events_total` | Expired events replayed and how they were handled |
| `resurrected_records_detected` | Deleted records reappearing after replay/restore |
| `legal_hold_exception_count` | Approved active holds currently open |
| `backup_retention_overdue` | Overdue snapshots still present |
| `orphan_projection_count` | Derived records missing sources or mismatched versions |
| `ttl_tombstones_scanned` | Impact of TTL/deletes on Cassandra reads |
| `retention_storage_bytes` | Physical storage footprint by data class and system |
| `cleanup_worker_backlog` | Unprocessed records awaiting cleanup |

### 24.1. Comparing against a consistent cutoff

If the source mutates continuously, reading the source at 10:00 and comparing search at 10:05 shows noise from ongoing updates. During retention reconciliation, establish:

- A shared logical timestamp or explainable cutoff.
- Acceptable sync lag bounds.
- The ID set expired per policy at that cutoff.
- Records under active holds/exceptions.
- Copies deleted versus not yet deleted.

An eventually consistent system has a **published sync lag**, yet eventual consistency never justifies leaving expired data **permanently uncleaned**.

### 24.2. End-to-end access-path testing

A strong test for Order `O900`:

~~~text
1. Create O900 and its projections/caches.
2. Verify O900 appears cleanly in source, lists, and search.
3. Advance O900 past deadline or issue valid deletion request.
4. Verify APIs stop returning data immediately upon blocking.
5. Run/wait for deletion pipeline and verify targets.
6. Replay stale UPDATE events; confirm O900 never resurrects.
7. Restore a test snapshot predating deletion.
8. Apply deletion ledger/reconciliation.
9. Open test APIs only after verifying O900 stays unservable.
~~~

This is an architectural test flow, never meant to run against live production data. It validates **creation, deletion, and recovery paths** together.

## 25. Example complete policy design across systems

Suppose a system processes raw interaction events and requires:

> "Retain detailed events for 90 days from occurrence; afterward stop serving raw events. Daily summary statistics may be retained longer if verified appropriate. Upon valid user erasure requests, handle all related projections within policy scope."

### 25.1. Responsibility matrix

| System | Stored data | Enforcement mechanism | Additional checks needed |
| --- | --- | --- | --- |
| Cassandra primary | Raw events by tenant/day | Remaining TTL or bucket cleanup | Late events, tombstones, repair/compaction |
| MongoDB document store | Lookup events or metadata | `expiresAt` + TTL index or cleanup worker | Block returning expired docs before TTL sweeps |
| DynamoDB workflow items | Ephemeral state | Epoch-seconds TTL | Filter/check deadline in API |
| Redis cache | Hot query results | `EX`/`EXAT` + invalidation | Never preserve access past deadline |
| Search/vector index | Derived content/embeddings | Delete events and expiry sweeps | Block query leaks; avoid reindex resurrection |
| Kafka-like stream | Events for replay | Platform log retention | Consumers run expiry gates before upserts |
| Data lake | Raw files, aggregates | Partition lifecycles or record-level deletes | Anchor/retention classes, versioned objects |
| Observability | Logs/traces | Dedicated retention, payload limits | Avoid over-copying sensitive payloads |
| Backups | Recovery snapshots | Backup lifecycle + restore policy | Never resurrect records post-restore |

System and technology names here are **illustrative options**; no single product needs all of them. The core principle is binding **explicit scope and enforcement mechanics** to every place data actually travels.

### 25.2. Recommended rollout order

~~~text
1. Define business policy and in-scope data.
2. Identify authoritative source and map every fan-out path.
3. Define anchors, durations/deadlines, exceptions, and access rules.
4. Pick native TTL where semantics align.
5. Pick cleanup workers/bucket drops where TTL falls short.
6. Design deletion events, idempotency, versions, and anti-resurrection.
7. Set retention for streams, logs, backups, and object versions.
8. Test with late events, holds, replays, and restores.
9. Roll out in phases with checkpoints and rate limits.
10. Monitor deletion lag, completion scope, and storage costs.
~~~

### 25.3. Aligning promises with engine capabilities

Never write a contract claiming:

~~~text
"Document completely erased from every system at 00:00:00 sharp"
~~~

when real mechanics involve TTL monitors, compaction, eventual consistency, and independent backup lifecycles. Instead, **separate the commitments**:

~~~text
From deadline:
    APIs stop serving expired data.

Within approved deletion budget:
    Derived systems and hot storage are cleaned.

Per backup policy:
    Snapshots age out and restores apply the deletion ledger.
~~~

Concrete budgets must be ratified by the organization and measured on real systems. Stating accurate commitment scopes beats making unverifiable physical-erasure claims.

## 26. Common design mistakes

| Mistake | Consequence | Proper approach |
| --- | --- | --- |
| Same TTL across all data classes | Deletes needed data early; hoards unneeded data | Retention per data class and purpose |
| Writing "90 days" without an anchor | Systems disagree between event time and ingest time | Explicit `anchorField` |
| Treating cache hit as valid session | Expired tokens stay accepted | Check deadline in auth layer |
| Treating TTL as instant physical erasure | Data lingers in TTL queues, compaction, backups | Separate logical expiry, cleanup, physical purge |
| Writing epoch milliseconds to DynamoDB TTL seconds | Deadlines drift wildly | Standardize units and test serialization |
| Setting ingest-time TTL on late events | Kept far longer than event-time policy | Compute remaining TTL or sweep by absolute deadline |
| Ignoring read models/search/caches | Data stays accessible via side paths | Data inventory and deletion propagation |
| Deleting only current version in versioned storage | Noncurrent versions persist | Manage noncurrent versions and replication |
| Rebuilding projections from streams without policy gates | Expired/deleted records resurrect | Deletion/version gates and reconciliation |
| Trusting client timestamps blindly | Skewed or forged client clocks | Authoritative server checks and versions |
| Mixing retention classes in one bucket | Cannot safely drop whole buckets | Partition by retention class and compatible anchor |
| Applying TTL to records under legal hold | Violates approved preservation orders | Hold-aware storage and cleanup |
| Lifting holds without resuming deletion | Data lingers indefinitely | Reviews, expiry, and workflow resumption |
| Opening APIs post-restore before reconciling deletes | Deleted records reappear | Restore gates + deletion ledgers |
| Logging full payloads "for debugging" | Creates unpolicy'd sensitive copies | Minimal logging, redaction, separate retention |
| Counting deleted rows without checking read paths | Expired records still served via APIs | Test `expired_readable_count` and downstream stores |
| Treating aggregated data as automatically anonymous | Risk of re-identification or linkage | Assess derived data and protection scope |

## 27. Practice exercises

### Exercise 1 — Choosing a retention anchor

A system receives three events:

~~~text
E1: occurredAt=Aug 01, receivedAt=Aug 01
E2: occurredAt=Aug 01, receivedAt=Aug 20
E3: occurredAt=Aug 20, receivedAt=Aug 20
~~~

Policy retains raw events **90 days from `occurredAt`**. Tasks:

1. Compute each event's UTC deadline (assume 00:00 UTC).
2. Explain why applying a uniform 90-day TTL at ingestion retains `E2` longer than policy permits.
3. Design remaining-TTL calculation for `E2` and handling when an event arrives past its deadline.
4. Add validation rules for untrusted client clocks.

### Exercise 2 — Sessions and access control

A session is issued at 10:00 and expires at 10:30. DynamoDB TTL has not swept the item by 10:31. Redis still holds a cached session key.

Explain:

- May the API accept the session at 10:31?
- What purpose does TTL serve in each store?
- Which events require immediate deletion/invalidation?
- For sliding sessions, which timestamps update and should an absolute cap exist?

### Exercise 3 — Designing deletion from a data map

A user profile exists across:

~~~text
MongoDB primary
Redis cache
Search index
CDC stream
Analytics dataset
Object storage exports
Backup snapshot
~~~

Diagram a compliant deletion workflow and specify handling for **each system**, including replays, noncurrent object versions, backup retention, and deletion progress tracking. State when `DELETION_COMPLETED` can be returned.

### Exercise 4 — Cassandra TTL and tombstones

A Cassandra table stores raw events with a 7-day TTL, hundreds of thousands of events per partition, and frequent updates/deletes on older rows.

Describe:

- Why can `LIMIT 20` still run slowly with many tombstones?
- Why shouldn't `gc_grace_seconds` be lowered arbitrarily?
- When do time-bucketed designs aid cleanup?
- When does time-window compaction stop being ideal?
- Which metrics must be checked before switching compaction strategies?

### Exercise 5 — Snapshot restores and deleted data

~~~text
Nov 01: Backup B1 contains User U42.
Nov 05: U42 is deleted under a valid request.
Nov 10: System restores from B1.
~~~

Design a **restore gate** preventing `U42` from reappearing via APIs, search, and caches. Propose minimal deletion-ledger metadata and how stale replayed events post-restore are handled.

### Exercise 6 — Policy v2 shortening retention

Raw events previously stayed 180 days, now shortened to 90 days across Cassandra, search, and a data lake.

Plan:

1. Inventory and approvals.
2. Estimating records/files to clean.
3. Updating new ingestion paths.
4. Batch-cleaning legacy data without overloading clusters.
5. Checking holds and exceptions.
6. Verifying data stops appearing in search/APIs.
7. Ensuring backups/restores never resurrect purged data.

### Exercise 7 — Local calendar-day retention

An organization must keep case documents "through the end of the 30th day after case closure" in `Europe/Paris`. Tasks:

- State explicitly whether the closure day itself counts.
- Compute the deadline using `LocalDate` and `ZoneId` in Java.
- Explain why simply adding `30 × 24` hours can err across DST.
- Show how to store the deadline as an instant in NoSQL.

### Exercise 8 — Cost-driven design evaluation

An app generates 200,000 events/day averaging 1 KiB/event, replication factor 3, retained for 90 days.

Calculate:

1. 90-day logical footprint.
2. Replicated logical footprint (3×).
3. Overheads omitted from that multiplication.
4. Raw storage difference between 90-day and 365-day retention.
5. Conditions making daily buckets and partition/index drops worthwhile.

### Exercise 9 — Picking execution engines

An app manages:

- Abandoned shopping carts.
- Login sessions.
- Sensor telemetry events.
- Issued invoices.
- Product search data.

Choose among native TTL, cleanup workers, archival, and deletion pipelines for each category. Explain **why you cannot choose purely from database product names** without considering business policies and real copies.

## Conclusion

Designing **business retention limits** is never just picking a number of days for TTL. A proper policy defines **which data, kept for what purpose, counted from which anchor, visible where, invalid when, which delete/archive actions must execute, and what proves completion**.

In NoSQL, keep these essentials in mind:

- **Business expiration does not mean instant physical deletion.** APIs must enforce deadlines to block access; TTL and cleanup workers manage storage lifecycles.
- **Every engine has distinct semantics:** MongoDB TTL indexes rely on `Date`, Cassandra TTLs tie to writes and tombstones, DynamoDB TTL uses epoch seconds and sweeps asynchronously, and Redis `TTL`/`EXAT` fit short-lived caches and sessions.
- **Scope spans the entire fan-out graph**, not just the primary table: read models, search/vector indexes, caches, event streams, DLQs, data lakes, logs, object versions, and backups.
- **Late arrivals, backfills, replays, and restores can break retention** without deadlines, versions, deletion ledgers, and reconciliation.
- **Exceptions such as holds need clear owners, scopes, and protections** so automatic TTL never destroys legally preserved records.
- **Policies must be operated and measured** via readable-expired counts, deletion lag, retries/backlogs, drift repair, and restore drills.

A resilient data-lifecycle system is one that **knows precisely until when data may exist, in which places, for what purposes, and can prove every copy followed policy**.
