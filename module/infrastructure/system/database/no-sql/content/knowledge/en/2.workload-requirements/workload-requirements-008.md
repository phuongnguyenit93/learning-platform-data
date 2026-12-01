# Data Lifecycle, Growth, Long-Term Storage, and Deletion Requirements

NoSQL database design does not end when the system successfully saves a document or reads a record quickly. Data continues to be updated, replicated, migrated across storage tiers, outlive its useful life, and ultimately require deletion under policy or valid user requests. Each stage shifts **data volume**, **access patterns**, **operational cost**, **consistency level**, and **risk if data persists unexpectedly**.

This lesson moves from business requirements to data-lifecycle decisions in NoSQL systems: classifying data; forecasting growth and load distribution; setting retention durations; choosing hot, cold, and long-term storage; designing expiration mechanisms; executing deletion requests; and verifying that data is genuinely no longer served wherever it must be removed.

Examples use MongoDB to illustrate documents and TTL indexes while comparing select characteristics of Redis, DynamoDB, and Cassandra. No single TTL or deletion mechanism applies identically across all NoSQL systems.

## 1. Understanding Data Lifecycle as a Business Requirement

A **data lifecycle** is the sequence of states a dataset passes through from creation until it is no longer permitted or needed to be retained. A typical lifecycle:

~~~mermaid
flowchart TD
    A["Create data"] --> B["Active use: read, write, update"]
    B --> C["Infrequently accessed: cold or long-term storage"]
    C --> D{"Retention period expired?"}
    D -->|No| C
    D -->|Yes| E{"Valid retention obligation?"}
    E -->|Yes| F["Keep within permitted scope, restrict access"]
    F --> G["Re-evaluate when obligation ends"]
    G --> E
    E -->|No| H["Delete from target stores"]
    H --> I["Verify outcome and handle replicas, backups"]
    B --> J["Valid deletion request from user"]
    J --> E
~~~

This is a conceptual model—not a claim that every data category must pass through a cold tier. Sessions can be deleted immediately upon expiration; invoices may require long retention; account profiles may be requested for deletion while still active.

Distinguish timestamps that are frequently conflated:

| Milestone | Question | Example |
|---|---|---|
| **createdAt / occurredAt** | When was the data created or when did the event actually happen? | A click occurred at 09:00 UTC |
| **updatedAt** | When was the record last modified? | Order status changed at 09:05 |
| **hotUntil** | Until when is low-latency online querying needed? | Activity logs need fast search for 30 days |
| **retentionUntil / deleteAfter** | After when is there no policy reason left to retain the data? | Event data must be deleted at 180 days old |
| **deletedAt** | In which scope did the system record deletion completion? | Record removed from primary store at 11:00 |
| **backupExpiry** | Until when do backups containing the record continue to exist? | Backups follow their own lifecycle policy |

**Expiration of utility, hiding from the UI, and physical deletion are three distinct states.** A record no longer returned by an API can still live in indexes, backups, logs, caches, or analytical warehouses. Conversely, expired data may linger until a background job sweeps it.

Therefore, stating “keep data for 180 days” is insufficient. Clarify **180 days from which timestamp**, during which stages the data remains queryable, what exceptions apply, and to what extent the system must purge it upon expiration.

## 2. Classify Data Before Sizing Capacity or Enabling TTL

Suppose a commerce platform stores order histories, login sessions, behavioral events, and revenue reports. These datasets have vastly different lifespans.

| Data Group | Primary Purpose | Access Pattern | Illustrative Hypothetical Policy |
|---|---|---|---|
| **Login sessions** | Maintain active valid sessions | Lookup by token/session ID, update last activity | Expire after 30 minutes of inactivity, max 24 hours from creation |
| **Activity events** | Behavioral analytics and troubleshooting | Filter by tenant, timestamp, event type | 30 days in hot store; cold archive up to 180 days total from event, then delete |
| **Orders and line items** | Transaction handling, lookup, dispute resolution | Lookup by customer, order ID, timestamp | 90 days fast access; retain onward per approved document-retention policy |
| **Account profiles** | Account management, contact | Lookup by user ID/email | Needed while active; dedicated workflow on deletion request |
| **Aggregated metrics** | Dashboards and planning | Query by day, product, region | Retained per purpose and personal identifiability |
| **Backups** | Disaster/incident recovery | Rarely read unless restoring | Separate lifecycle policy, e.g., 35 days |

**The figures in this table are illustrative assumptions**, not legal deadlines or universal defaults for every application. Actual retention periods must reflect processing purpose, contracts, applicable regulations, legal hold duties, and organizational policy.

Classification should answer at least:

1. **Who owns it and who may access it?** Does the data contain personal information, trade secrets, or sensitive attributes?
2. **Who creates and updates it?** Which service holds the primary source? What replicas or event pipelines exist?
3. **Which queries must run fast?** Single-key lookups, per-customer lists, time ranges, or aggregate scans?
4. **How does the data grow?** By user count, events/second, device count, tenant count, or per-document growth?
5. **How long is it needed?** Are there hot/warm/cold windows, final expiry dates, and retention exceptions?
6. **What does deletion mean?** Which workflow deletes primary records, derived views, replicas, caches, exports, and backups?
7. **How is it proven?** What signals demonstrate tier migration, deletion, and prevention of unintended resurrection?

Do not turn on blanket TTLs merely because data “looks like logs.” An audit log with mandatory retention differs from a cache; an invoice may require longer retention than a buyer’s contact profile.

## 3. Turn a Retention Policy into an Enforceable Contract

A **retention policy** must be concrete enough for services and background jobs to apply consistently:

~~~yaml
# Illustrative policy description, not an automatic MongoDB configuration
dataset: activity_events
timeBasis: occurredAt
hotRetentionDays: 30
totalRetentionDays: 180
archiveAfterDays: 30
archiveRequiredBeforeHotPurge: true
deletionMethod: purge
legalHold: supported
owner: analytics_platform
~~~

This contract explicitly states that events older than 30 days move to long-term storage; past **180 days from occurredAt**, they must be purged across in-scope stores unless a valid retention hold exists.

Additional decisions to finalize:

- **Timestamp anchor:** Event occurrence time or system ingestion time? An event sent 3 days late could already be closer to expiry if measured from `occurredAt`.
- **Precision:** “Delete at the exact second of expiry” and “delete within an acceptable operational lag window” are two different requirements.
- **Timezone:** Store technical timestamps in UTC; convert to business timezones only when local-day rules apply.
- **Policy updates:** Does changing a policy apply retroactively to old data? Who approves and backfills updated expiry values?
- **Exceptions:** If legal disputes or valid obligations require holding data, who defines the scope and who is authorized to lift the hold?
- **Subject-requested deletion:** An account deletion request can arrive prior to scheduled retention expiry; it must route through a dedicated workflow.

A **legal hold** does not justify unrestricted access. Held data should have restricted access, documented justification, and re-evaluation once the hold ends. Exact handling depends on applicable regulations and authorized decisions.

## 4. Calculating Growth from Write Rate, Size, and Retention

NoSQL storage grows with data generation rate. For append-only event data at a relatively steady rate, the baseline estimate is:

\[
\text{Raw bytes/day}
= \text{events/second} \times \text{average bytes/event} \times 86{,}400
\]

\[
\text{Raw bytes retained}
\approx \text{Raw bytes/day} \times \text{retention days}
\]

Suppose **2,000 events/second** arrive at an average of **900 bytes/event** before compression:

~~~text
2,000 event/s × 900 B/event  = 1,800,000 B/s
1,800,000 B/s × 86,400 s/day = 155,520,000,000 B/day
                             = 155.52 GB/day (decimal units)

7-day retention  ≈ 1.08864 TB raw data
30-day retention ≈ 4.6656  TB raw data
~~~

Assuming **3 full replicas** of that 30-day dataset, raw replicated data alone equals roughly **13.9968 TB** before counting indexes, metadata, write-ahead logs, free-space overhead, backups, compression, or how the DBMS physically lays out replicas. This is strictly an initial budgeting estimate; actual systems may use compression, erasure coding, or different replication setups.

A realistic capacity plan must add:

| Factor | Why “record count × size” Is Insufficient |
|---|---|
| **Indexes** | Adds storage footprint and update overhead per write |
| **Replication** | Stores extra copies for availability and read/write routing |
| **WAL / oplog / commit log** | Adds storage and I/O for recovery and synchronization |
| **Compression & storage format** | Can shrink physical bytes; ratio depends on data entropy |
| **Backups / snapshots** | Have separate lifecycles and destinations, potentially holding many versions |
| **Headroom** | Needed for traffic spikes, shard moves, compaction, and restores |
| **Tombstones & fragmentation** | Expired or logically deleted records may occupy space until background cleanup |
| **Growing records** | Updates, growing arrays, or added fields shift average record size over time |

Never measure only **total bytes**. Growth also occurs in partition counts, index entry counts, bytes scanned per query, and write operations per second.

### Average Load Hides Peak Hours

2,000 events/second is an average; if a promotional campaign creates an 8× spike, the write path faces **16,000 events/second** at peak. If one tenant dominates traffic, a single partition or shard can overheat even when overall cluster capacity has plenty of room.

Track separately:

- **Throughput:** Writes/reads per second at average and high percentiles.
- **Access payload:** Actual bytes transferred, not just document counts.
- **Cardinality:** Customer count, device count, tenant count, partition key count.
- **Skew:** Whether a few keys absorb most traffic or data volume.
- **Growth curve:** Linear growth, per-user growth, or interaction growth across entities.
- **Temporal query span:** Do reads usually hit the last 24 hours or scan multiple years?

Estimates should be calibrated against post-deployment measurements: actual average size, bytes per document type, insert/delete rates, p95/p99 latency, index sizes, and per-tenant growth rates.

## 5. Designing NoSQL Models Around Data Age and Access Paths

For activity events, a document model might look like:

~~~javascript
{
  _id: "evt-1001",
  tenantId: "shop-a",
  userId: "user-71",
  eventType: "VIEW_PRODUCT",
  occurredAt: ISODate("2026-11-14T09:00:00Z"),
  ingestedAt: ISODate("2026-11-14T09:00:02Z"),
  payload: { productId: "p42" }
}
~~~

The two timestamps serve distinct roles: **occurredAt** fits analytics by when the event happened; **ingestedAt** monitors ingestion lag and late-arriving events. If retention is anchored on occurrence time, filtering cleanup only by ingestion time can retain data for the wrong duration.

Suppose a frequent query is “fetch the 100 latest events for a tenant within a time window”; a candidate MongoDB index is:

~~~javascript
db.activityEvents.createIndex({
  tenantId: 1,
  occurredAt: -1,
  _id: -1
});

db.activityEvents
  .find({
    tenantId: "shop-a",
    occurredAt: {
      $gte: ISODate("2026-11-13T00:00:00Z"),
      $lt: ISODate("2026-11-15T00:00:00Z")
    }
  })
  .sort({ occurredAt: -1, _id: -1 })
  .limit(100);
~~~

Indexes must stem from real queries. A standalone index on timestamp may help cleanup sweeps, yet not be optimal for tenant-filtered queries. Every extra index makes writes more expensive.

For continuously arriving data, ask further:

**Should data be partitioned/bucketed by time?** If queries mostly target recent days and old data is immutable, time buckets aid storage, migration, and cleanup. However, a bucket holding “all events of one day” can become huge. Evaluate tenant count, growth rate, and load distribution.

**Do documents grow unboundedly?** Avoid stuffing all events of a user into an ever-growing array; oversized documents hurt updates, complicate pagination, and risk hitting database size limits.

**Is historical data queried frequently?** If users must open multi-year history within a few hundred milliseconds, cold storage with multi-hour restore latency will violate that contract. Hot/cold tiering is a product-experience decision, not just a disk-cost decision.

**Can data be deleted per user?** If events include **userId**, the architecture needs a way to locate one person’s records across hot stores, cold stores, and derived copies. Time partitioning speeds age-based purging but is not enough on its own for per-user erasure.

## 6. Three Storage Tier Groups by Temperature

| Tier | Characteristics & Goals | Typically Fits |
|---|---|---|
| **Hot / online** | Frequent queries, low latency, product-facing indexes | Active sessions, recent orders, last 30 days of events |
| **Warm** | Less frequent access while remaining reasonably queryable | History requiring occasional lookups |
| **Cold / archive** | Optimized for long-term storage cost; slower reads or restore workflows | Old events, retained records, historical analytics exports |

A NoSQL platform may offer multiple storage tiers internally, or pair an online database for hot data with object storage for cold data. Not every architecture needs all three tiers.

In the events example, tier migration needs a safe sequence:

~~~mermaid
flowchart TD
    A["Events in hot store"] --> B["Reached 30 days: select time batch"]
    B --> C["Export data to archive"]
    C --> D["Verify manifest, record count, checksum"]
    D -->|Error| E["Retain source data, retry safely"]
    E --> C
    D -->|Valid| F["Record archive checkpoint"]
    F --> G["Delete source records from hot store"]
    G --> H["Archive retains until day 180"]
    H --> I["Expired and no hold: purge archive"]
~~~

**Never delete hot records before confirming the long-term archive copy is written and recoverable/readable under contract.** “File uploaded” is only partial verification; verify record counts, integrity, format, metadata, read permissions, and query/restore paths.

Batch exports should include:

- **Batch ID and time window:** Pinpoint exactly which data is processed, avoiding day-boundary gaps or uncontrolled duplicate exports.
- **Durable checkpoints:** If a job crashes mid-run, the next run can resume safely.
- **Idempotency:** Re-exporting the same batch must not create unmanageable duplicates or skew aggregates.
- **Manifest verification:** Record counts, checksums, schema versions, time boundaries, and written locations.
- **Late-arriving data rules:** Events arriving after a batch closes must route to a backfill path or supplemental batch.
- **Hot-deletion rules:** Delete only verified ranges while accounting for changes occurring during export.
- **Restore cost and latency visibility:** Cheap storage does not guarantee fast querying.

For object storage, define lifecycle policies per storage class/version, access control, encryption, queryability, restore SLAs, and handling of copies created by analytical jobs.

## 7. TTL: An Automatic Expiration Tool, Not a Complete Deletion Policy

**Time To Live (TTL)** declares when data becomes eligible for expiration. Depending on the database, TTL applies at the key, item, document, column, or row level; physical cleanup typically runs in background sweeps.

Sessions typically suit TTL well since archiving is unnecessary. Model a session with both an absolute cap and an inactivity cap:

~~~javascript
{
  _id: "session-8f3",
  userId: "user-71",
  createdAt: ISODate("2026-11-14T09:00:00Z"),
  lastActivityAt: ISODate("2026-11-14T09:10:00Z"),
  absoluteExpiresAt: ISODate("2026-11-15T09:00:00Z"),
  expiresAt: ISODate("2026-11-14T09:40:00Z")
}
~~~

In this example, **expiresAt = min(lastActivityAt + 30 minutes, absoluteExpiresAt)**. Upon valid activity, the application updates **lastActivityAt** and recomputes **expiresAt**, never extending past the 24-hour absolute deadline.

In MongoDB, an illustrative TTL index:

~~~javascript
db.sessions.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);
~~~

Here **expiresAt** is a date field; the TTL index lets MongoDB treat documents past that timestamp as candidates for removal. TTL runs asynchronously, so **it does not guarantee a document disappears at the exact second of `expiresAt`**. Therefore, the application must reject an expired session at read/auth time even if TTL has not swept it yet:

~~~javascript
const now = new Date();

db.sessions.findOne({
  _id: "session-8f3",
  expiresAt: { $gt: now }
});
~~~

This snippet illustrates only the time check; real authentication must also verify tokens, permissions, account status, and session revocation. Queries must be designed to avoid race conditions outside the auth contract.

**Never enable 30-day TTL deletion on hot events that must be archived until day 180 without a verified archiving step.** Automatic TTL cannot tell whether exporting to another store succeeded. When requirements state “archive before deleting hot data,” use a verified, checkpointed workflow or an architecture enforcing an equivalent guarantee.

### TTL Across Different NoSQL Systems

| System | Illustrative Mechanism | Limitations to Understand |
|---|---|---|
| **MongoDB** | TTL index on a document date field | Background sweep; no exact-second guarantee; read path must still check expiry |
| **Redis** | Expiration attached to keys via commands like **EXPIRE** | Great for caches/sessions; does not automatically clean source DBs or backups |
| **DynamoDB** | TTL attribute storing Unix epoch **seconds**; items swept asynchronously | Expired items can persist and remain readable briefly; app must filter if strict expiry applies |
| **Cassandra** | TTL attached per write, using tombstones/compaction | Logical expiration does not free physical bytes immediately; tombstone buildup can degrade reads |

Common takeaway: TTL helps enforce part of a retention policy, yet **never replaces access controls, subject deletion workflows, backup governance, and completion observability**.

## 8. Soft Delete, Hard Delete, Tombstones, and Physical Data

A “delete” operation can carry very different semantics:

| Mechanism | Meaning | Risk if Misunderstood |
|---|---|---|
| **Soft delete** | Marks record deleted, hides it from normal queries | Sensitive data stays in the store until purged |
| **Hard delete at API/DB layer** | Instructs DB to remove record from active query results | Replicas, snapshots, logs, or physical disk bytes may linger |
| **Tombstone** | Deletion marker allowing distributed nodes to reconcile/sync state | Markers and prior bytes may persist until internal compaction |
| **Source & derived purge** | Removes records across the full enumerated storage scope | Missing a single derived store leaves data actively served |
| **Cryptographic erasure** | Renders data unreadable by destroying the corresponding encryption key | Effective only if key scope is isolated and no copy uses another key |

MongoDB soft-delete example:

~~~javascript
db.userProfiles.updateOne(
  { _id: "user-71", deletedAt: { $exists: false } },
  { $set: { deletedAt: new Date(), status: "DELETION_PENDING" } }
);
~~~

This command **does not erase personal data**; it merely sets a status flag. If a single API query forgets the status filter, the profile can still be exposed. When the goal is erasing personal data, process the primary source and every in-scope derived store—never treat a **deletedAt** flag as proof of completion.

In distributed systems, distinguish **logical visibility removal** from **storage reclamation**. Databases may reclaim physical files during compaction, garbage collection, checkpoints, or maintenance jobs. Disk usage not dropping instantly does not prove logical deletion failed; equally, a `200 OK` delete API response does not prove every copy across the ecosystem is gone.

## 9. User Deletion Requests Are Cross-System Workflows

Suppose a user requests deletion of account **user-71**. Their data may exist in multiple places:

~~~text
                       user-71
                          |
          +---------------+----------------+
          |               |                |
          v               v                v
    userProfiles       sessions       activityEvents
          |               |                |
          v               v                v
     search index      Redis cache     analytics warehouse
          |                                |
          +-----------+--------------------+
                      |
                      v
                 archive/exports
                      |
                      v
                backups/snapshots
~~~

Deleting the document in **userProfiles** does not automatically delete sessions, search indexes, analytics warehouse rows, archive objects, or generated export files. Before designing deletion, engineers must map **everywhere the data flows**.

A deletion workflow may involve:

1. **Receive and authenticate request.** Verify requester, authorization, and data scope; assign a request ID to prevent duplicate processing.
2. **Evaluate policy.** Separate data to erase, data legally required to retain under valid grounds, and data convertible into truly anonymized statistics. Retentions must be approved under applicable policy.
3. **Block new data generation.** Revoke sessions, disable the account, or set a deletion-pending state. Services must check this state before recreating profiles or emitting new identifiable events.
4. **Erase or disable online data.** Clean profiles, sessions, direct API stores, and search indexes.
5. **Propagate to derived stores.** Process caches, analytics, archives, event-derived views, synced downstream systems, and managed exports.
6. **Handle backups and restores.** Record immutable backup scopes and safeguards ensuring deleted data does not resurrect on restore.
7. **Reconcile and close.** Mark complete only once every mandatory target confirms; surface exceptions or pending tasks explicitly.

Across multi-service systems, this workflow is usually asynchronous and requires **idempotency**: if a step retries, it must never recreate data, trigger cascading failures, or silently skip an unprocessed store.

### Classify Data Before Deletion

Not all account-related data follows the same rule:

| Category | Decision Question | Illustrative Handling |
|---|---|---|
| Profile name, email, phone | Is there a valid purpose to retain after account closure? | Erase once retention grounds end |
| Sessions / tokens | May login still be permitted? | Revoke immediately for auth; purge stored session records |
| Clickstream with `userId` | Can all records for this user be located and erased? | Erase across hot, archive, and derived stores |
| Orders / invoices | Are there legal recordkeeping duties or active disputes? | Isolate minimal required fields, restrict access, apply valid expiry |
| Aggregated metrics | Could individuals be re-identified or inferred? | Assess identifiability risk before deciding to retain |
| Deletion request logs | What proves execution without retaining excess personal data? | Keep minimal metadata, separate retention, strict access control |

**Pseudonymization is not automatically anonymization.** Replacing **userId** with a pseudonym can still identify an individual if a mapping table exists or other fields allow reverse inference. Never claim “personal data was erased” merely because a key field was hashed.

Deletion requests may carry varying legal obligations and exceptions by jurisdiction. This lesson covers technical thinking only; response deadlines, exception scopes, and retention duties must follow applicable regulations and policies.

## 10. Prevent Deleted Data from Reappearing

Deleting from the primary store today is rarely enough. Data can “resurrect” from:

- **Caches:** An entry cached before deletion may still be served unless invalidated or blocked at read time.
- **Search indexes:** A slower indexing pipeline or stale batch job may re-index the document after source deletion.
- **Event replay:** Replaying historical events can rebuild profiles or materialized views.
- **Backup restores:** Restoring an older snapshot brings back previously deleted records.
- **Offline exports:** CSV/Parquet files or partner copies left outside cleanup workflows.
- **Multi-region sync:** Lagging replicas or consumers may apply operations in an unexpected order.

A design can maintain a **deletion ledger** or durable deletion state to block data recreation during sync/restore flows. The ledger itself should hold only minimal identifiers and proof needed for suppression, be strictly protected, have its own retention policy, and be evaluated for personal-data rules.

Conceptual minimal tracking record:

~~~json
{
  "requestId": "delete-2026-001",
  "subjectKey": "internal-subject-reference",
  "requestedAt": "2026-11-14T09:00:00Z",
  "status": "IN_PROGRESS",
  "steps": {
    "primaryStore": "DONE",
    "sessions": "DONE",
    "searchIndex": "DONE",
    "analytics": "PENDING",
    "archive": "PENDING",
    "backupPolicy": "RECORDED"
  }
}
~~~

This illustrates status tracking; **DONE** must represent verified confirmation, not merely “message sent.” Stalled requests, partial failures, and retries must be surfaced to operators.

For immutable backups where individual records cannot be edited, one management pattern is defining each snapshot’s expiry and **mandating re-application of relevant deletion requests before opening a restored environment to traffic**. Active backups must stay isolated with tight access controls. Ensure this policy satisfies actual erasure obligations; merely waiting for backups to expire may not meet every requirement.

Where per-scope encryption keys are used, destroying the key supports cryptographic erasure. Even then, declare data unreadable only after verifying no plaintext copies, alternative-key copies, or key-recovery paths remain.

## 11. Time-Based Deletion vs. Subject-Based Deletion

This distinction matters heavily when choosing partition keys and long-term storage layouts.

**Time-based deletion:** “Delete all events older than date X.” If data is organized into time buckets, cleanup jobs can drop eligible buckets cleanly. Watch for late-arriving events, boundary timestamps, co-located data still under retention, and legal holds.

**Subject-based deletion:** “Delete all events belonging to `user-71`, regardless of date.” If data is partitioned solely by date with no efficient per-user lookup, erasure may have to scan vast numbers of files or partitions. Conversely, partitioning solely by **userId** makes date-based purging and global analytics harder.

Therefore, when per-user deletion is anticipated, consider:

- Indexes or catalogs to locate records by **userId**.
- Archive metadata sufficient to identify affected files/buckets.
- Rewriting archive files when only a subset of records must be deleted; never blindly delete an entire file holding other users’ data.
- Updating derived tables/collections and precomputed aggregates.
- Verifying erased data no longer returns in either time-based queries or subject-based queries.

Physical design usually balances **daily queries**, **time-based retention**, and **per-user erasure**. No single partition key optimizes every access path at once.

## 12. Observing and Verifying Retention Policies

A system executing data lifecycles properly must expose evidence across layers:

| Area to Observe | Suggested Metrics / Evidence | Hasty Conclusions to Avoid |
|---|---|---|
| Growth | Bytes/day, documents/day, index bytes, per-tenant distribution | Low total volume does not mean no hot partition exists |
| Archival | Exported batches, checksums, record counts, checkpoints, retry errors | File upload success does not prove data is restorable |
| Cold-tier reads | Retrieval/restore time, request success rate, cost | Long retention does not mean real-time queryability |
| TTL cleanup | Expired records still present, sweep lag, task queues | Configured TTL does not prove timely removal |
| User erasure | Per-store status, unconfirmed tasks, completion duration | An API returning 200 does not prove all copies were handled |
| Non-resurrection | Post-delete read checks, restore/replay tests, reconciliation trails | One empty search result does not prove every store is clean |
| Backups | Oldest backup age, expiry dates, restore tests applying deletion ledger | Deleting primary store does not purge old snapshots |

An example acceptance criterion:

> For any session past **expiresAt**, all authentication attempts must be rejected immediately based on current time, even if the TTL cleanup job has not run yet. Background cleanup must then physically remove the record within the defined operational lag SLO, with metrics tracking overdue sessions.

Another acceptance criterion:

> For any event batch migrated to archive, the system deletes the corresponding batch from the hot store only after manifest verification succeeds; test reads from archive must meet contract expectations, and retries must not produce out-of-policy duplicates.

Both examples verify **observable behavior**, rather than merely checking whether a TTL or export job ran.

### Failure Scenarios Worth Simulating

1. **Archive job halts** halfway through exporting: does rerunning finish cleanly, and were hot records kept intact until verification?
2. **A user requests deletion** while a batch export is running: does the batch accidentally archive records already marked for deletion?
3. **A lagging consumer** receives a profile-creation event after deletion: is resurrection prevented?
4. **Old snapshot restore:** are previously deleted records re-erased before traffic hits the restored environment?
5. **Late-arriving events:** an event from months ago arrives today; which timestamp triggers retention?
6. **A bursty tenant:** does a bucket or partition overheat, slowing queries and backing up cleanup queues?

These scenarios link data policy to workload engineering: as traffic scales, TTL, archiving, and purging pipelines must keep pace with ingestion rates to uphold target lifetimes.

## 13. From Requirements to Operations: A Compact Design

Summarizing the **activity_events** case averaging 2,000 events/second:

| Decision | Illustrative Approach | Rationale |
|---|---|---|
| Primary read path | Filter by `tenantId` and `occurredAt`, fetch newest events | Matches troubleshooting and recent activity lookup |
| Hot tier | 30 days | Window queried frequently online |
| Long-term tier | After export & verification, retain to 180 days from `occurredAt` | Serves infrequent historical queries |
| Hot-deletion condition | Archive written, verified, and checkpointed | Prevents data loss if tier migration fails |
| Archive-deletion condition | Total expiry reached and no active hold | Respects retention and legal holds |
| Per-user deletion | Locate across hot, archive, replicas, and derived data | Avoids missing copied or transformed records |
| Load & growth | Forecast by write rate, size, and tenant skew | Sizes storage, partitions, and background job capacity |
| Verifiable outcomes | Batch consistency metrics, purge acks, latency, backlog | Proves policies are genuinely enforced |

A reusable decision flow for NoSQL systems:

~~~text
Purpose and obligations for the data
              |
              v
Data groups + timestamps + exceptions
              |
              v
Read/write paths + growth rate + load distribution
              |
              v
Choose storage structure, key/partition, indexes
              |
              v
Choose hot/warm/cold + archive method + final expiry
              |
              v
Design TTL/purge + subject deletion + backup/restore
              |
              v
Measure performance, reconcile outcomes, observe deletion lag
              |
              +------> Adjust when data or requirements change
~~~

## 14. Practice Exercises

**Exercise 1 — Calculate growth rate.** A system writes an average of 750 events/second at 1,200 bytes/event. Estimate raw data size for 1 day, 14 days, and 90 days in decimal units. Then list additional factors needed before sizing cluster capacity.

**Exercise 2 — Handle late-arriving events.** Retention policy keeps events for 30 days from **occurredAt**, yet an offline device uploads events 20 days late. Explain why anchoring automated cleanup on **ingestedAt** violates the contract, and what should happen if an event arrives past the 30-day mark.

**Exercise 3 — TTL and access control.** A session’s **expiresAt** passed 5 seconds ago, yet the document remains because the TTL sweep hasn’t run. Describe the correct read condition, expected user experience, and operational metric to track background cleanup.

**Exercise 4 — Account deletion.** A user requests data deletion after 6 months of history have already been exported to object storage and rolled up into summary reports. List all sources and derived stores to check, how to prevent a replay job from resurrecting data, and what evidence is required before reporting completion.

**Exercise 5 — Failed archive.** A job exported 80% of a previous day’s data before losing connectivity. Propose checkpointing, export verification, retry logic, and the safe condition to delete hot records without losing data.

When answering, always link decisions along the chain: **purpose of storing data → time policy → growth rate and access patterns → storage/migration/deletion design → observable verification**. That treats data lifecycle as a core part of NoSQL design rather than an afterthought once the application is already live.
