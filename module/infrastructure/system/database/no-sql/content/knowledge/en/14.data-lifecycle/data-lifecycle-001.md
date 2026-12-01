# Creation, Usage, Expiration, Long-Term Archival, and Deletion of Data

A NoSQL record does not merely have two states: "existing" and "non-existent." Throughout its lifecycle, data may be **created, validated, updated, frequently accessed, become infrequently used, expire by policy, move to long-term archive, be requested for deletion, and ultimately be reclaimed across multiple locations**. Those milestones can unfold differently across databases, replicas, caches, search indexes, analytics pipelines, and backups.

For example, an IoT event may only need to be displayed for 7 days, yet must remain available for reconciliation for 90 days. If you set a 7-day TTL and delete it outright from the sole source, the application can lose investigation capabilities. Conversely, keeping every event in a hot collection for 90 days can create large partitions, expensive indexes, and slower queries for the latest data. A reasonable design might keep 7 days in a **hot store**, move history to an **archive**, and delete the archive only once the appropriate retention period has elapsed. But when is data considered safely archived? What if the data transfer job fails halfway through? What if an early deletion request arrives, or the data still resides in old backups?

That is the scope of **data lifecycle management**. In NoSQL, the lifecycle should not be treated as a single TTL option. It is an **end-to-end contract from business requirements to storage and operations**, determining which data is created, who it serves, how long it is kept, which tier it resides in, and what must be proven upon deletion.

> **Scope:** Terms such as TTL, tombstone, compaction, retention policy, object storage, and lifecycle job are presented according to general principles. Different NoSQL products have vastly different mechanisms, limits, execution times, and guarantees. Examples involving document, key–value, wide-column, and search engines are illustrative and not literal syntax applicable verbatim to every system.

## 1. Lifecycle model: multiple stages, multiple policies

A simple model:

~~~mermaid
flowchart LR
    A["Creation"] --> B["Active Use"]
    B --> C["Infrequently Accessed"]
    C --> D["Long-Term Archive"]
    B --> E["Expired"]
    C --> E
    D --> F["Retention Expired"]
    E --> G["Deletion Evaluation"]
    F --> G
    G --> H["Logical Delete / Access Blocked"]
    H --> I["Reclaim Data Across Stores"]
    I --> J["Reconcile and Close Lifecycle"]
~~~

The diagram above illustrates **possibilities**; not all data follows the exact same path. Session data may be created, used for a few minutes, and expire via TTL without ever entering an archive. Financial records may transition to an infrequently accessed tier yet still be retained under a separate regulatory retention period. A valid deletion request may arrive **before** the normal retention date; a preservation requirement (*legal hold*) may require scheduled deletions to be paused when there is a valid basis and applicable policy.

### 1.1. Five questions to answer for each data category

1. **Why is it created?** Origin, business purpose, required fields, and owner.
2. **Who uses it?** Read/write paths, tenant, access permissions, processing purpose, and required freshness.
3. **When does it expire?** Calculated from which point in time, triggered by which event, and based on which clock?
4. **When is it archived long-term?** Which store, which copy is authoritative, and how can it be restored?
5. **When and how is it deleted?** Deleted across which systems, what are the intermediate states, and which actor or job confirms completion?

If a team merely says "data is kept for 30 days" without specifying whether the 30 days are counted from **creation time**, **ingestion time**, **transaction completion time**, or **contract termination time**, the policy is not yet clear enough to implement.

### 1.2. Distinguishing business state from storage state

An order may have a business state of `CONFIRMED`, `CANCELED`, or `COMPLETED`. In parallel, its lifecycle metadata may be `ACTIVE`, `ARCHIVED`, `DELETE_PENDING`, or `PURGED`.

These two axes are not synonymous:

| Axis | Question | Example |
|---|---|---|
| **Business state** | What business state is the order currently in? | `COMPLETED` |
| **Access/lifecycle state** | Is the record currently accessible, and where is it stored? | `ARCHIVED` |
| **Retention state** | Has it reached the eligibility date for deletion review? | `retentionUntil` has passed |
| **Deletion workflow state** | Has deletion completed across all related systems? | `DELETE_PENDING` |

You should not change an order's business state to `DELETED` just to avoid lifecycle handling; doing so can erase historical semantics that need to be preserved. Conversely, a record marked `ARCHIVED` does not automatically mean it is no longer present in the hot database.

## 2. Classifying data before deciding on TTL and archival

Each data category has a different purpose, size, rate of change, and retention obligation.

| Data category | Examples | Characteristics | Lifecycle approach |
|---|---|---|---|
| Session/ephemeral data | Session, OTP, temporary lock, cache | Short-lived value, can be regenerated or expires quickly | TTL and expiration checks on use |
| Current state data | Cart, profile, inventory | Read/written frequently, carries invariants | Managed by state and access control; do not arbitrarily apply TTL to the entire record |
| Event data | Device logs, activity events | Grows over time, usually append-only | Time buckets, retention, archival, aggregation |
| Transaction data | Order, Payment, Reservation | Has reconciliation value and business linkages | Retention driven by business state, policies, and applicable requirements |
| Derived data | Search index, recommendation, projection | Can be rebuilt from the source | Deleted/synchronized from source and equipped with rebuild mechanisms |
| Binary data | Images, files, recordings | Potentially large, uneven access patterns | NoSQL metadata + object storage, tiering, and reference cleanup |
| Audit/investigation logs | Change history, security events | Requires traceability and strict permissions | Dedicated retention policy, integrity protection, controlled deletion |
| Backup/snapshot | Recovery copies | Not meant for normal application queries | Retention, encryption, access control, and independent restore testing |

Within the same application, **15-minute sessions**, **30-day access events**, **2-year monthly summaries**, and **transaction records with distinct regulatory retention periods** should not default to being stored in the same table with the same TTL.

### 2.1. Creating a data inventory

A minimal inventory needs:

~~~text
Data category: device_event
Owner: telemetry service
Purpose: display and analyze device events
Authoritative source: device_events collection
Hot access window: 7 days
Archive window: up to 90 days from event time
Retention anchor: validated event_time
Personal data classification: by payload type
Replicas/derived stores: analytics, search, cache, backups
Deletion mechanism: policy job + cascade events + verification
Recovery objective: per agreed SLO
~~~

Do not just list the collection name. The lifecycle must account for **every copy created from that collection** and all systems that may store equivalent information.

## 3. Creation stage: data must be valid at the source

At the creation step itself, the system needs to establish **schema, identity, timestamps, origin, and lifecycle policy**. Without these attributes, accurately querying, archiving, or deleting data later becomes much harder.

Example of an event:

~~~json
{
  "eventId": "evt-1008",
  "tenantId": "T-10",
  "deviceId": "D-21",
  "eventType": "TEMPERATURE_READING",
  "eventTime": "2026-11-14T08:00:00Z",
  "ingestedAt": "2026-11-14T08:01:03Z",
  "schemaVersion": 2,
  "retentionPolicy": "telemetry-v3",
  "hotUntil": "2026-11-21T08:00:00Z",
  "retainUntil": "2027-02-12T08:00:00Z",
  "payload": {
    "temperatureC": 24.3
  }
}
~~~

The timestamps in this example illustrate a hypothetical policy calculating deadlines from `eventTime`; in practice, you must verify whether `eventTime` is trustworthy and uses the correct business date/time definition.

### 3.1. Stable identity and idempotency

If a producer resends an event due to a timeout, the system should not create a new record on each retry if it represents **the same business event**.

A design can use:

~~~text
eventId = stable identifier from source or server
unique scope = (tenantId, eventId)

insertIfAbsent(eventId, payload, policy):
    if eventId already exists:
        return existing result
    else:
        create one record atomically
~~~

The "if not exists" condition must be protected by a unique constraint, conditional write, compare-and-set, or an equivalent mechanism. Querying first and inserting separately can create duplicates when two requests arrive concurrently.

### 3.2. Separating business time from ingestion time

A device might take a measurement at 08:00, lose connectivity, and only transmit it at 15:00. The two fields serve different roles:

- `eventTime`: the time the event occurred from a business perspective.
- `ingestedAt`: the time the system received/wrote the data.

If retention requires 7 days **from the time of occurrence**, setting a 7-day TTL at ingestion time may keep the event longer than intended. If the policy counts from ingestion time, using `eventTime` for cleanup may delete it too early.

Therefore, you must explicitly document the **retention anchor** and handle `eventTime` values with clock skew, late arrival, or timestamps in the future.

### 3.3. Schema version and policy version

Two application versions may interpret the same `expiresAt` field differently if there is no contract. For instance, the older version might calculate it from `createdAt`, while the newer version calculates it from `completedAt`.

When changing rules, you should specify:

- `schemaVersion`: which fields and types does the data shape contain?
- `retentionPolicyVersion`: which expiration formula is applied?
- `createdAt`/`eventTime`/`completedAt`: the base anchor timestamps.
- `hotUntil`/`retainUntil`: derived deadlines that can be recalculated and reconciled when policies change.

Versioning enables batch migrations without causing older records to be misinterpreted.

### 3.4. Avoid creating unnecessary data

The easiest lifecycle to manage is for data that **is never created if not needed**. Before placing phone numbers, addresses, tokens, or full payloads into event logs and read models, ask what the true purpose and duration are. Data replicated across many systems incurs higher deletion effort and increases the risk of unauthorized or out-of-purpose access.

## 4. Usage stage: data modeling by access path

**Hot** data is frequently read or updated, so key and index organization largely dictates performance.

Example queries:

~~~text
Fetch the latest 100 events for a device.
Fetch the current status of an order.
Fetch a customer's 20 most recent orders.
Find all events within a time range for investigation.
~~~

These queries require different access paths. In NoSQL, you often need to design **partition keys, clustering/sort keys, indexes, or separate read models**, rather than expecting a single structure to serve every query efficiently.

### 4.1. Active data versus historical data

An Order document may be modified multiple times while in `DRAFT` and `PENDING` states, but once `COMPLETED` it becomes nearly read-only. At that point, you can shift its access tier or storage policy, while still accounting for valid operations that may happen later such as refunds, invoice adjustments, or disputes.

Do not transition a record into an immutable mode merely because "it has not been modified in a long time." Use **meaningful business conditions** together with the required elapsed time.

### 4.2. Caches and read models have their own lifecycles

A single source record may be replicated across multiple stores:

~~~mermaid
flowchart TD
    SRC[("Authoritative NoSQL")]
    SRC --> IDX[("Search index")]
    SRC --> CACHE[("Distributed cache")]
    SRC --> ANALYTICS[("Analytics store")]
    SRC --> ARCHIVE[("Archive")]
~~~

When the authoritative source changes or access is revoked, the other copies need a synchronization mechanism. Cache TTLs can bound how long stale data survives, but they **do not replace an invalidation mechanism**, especially when access is revoked or an early deletion request occurs.

### 4.3. Protecting data during active use

Lifecycle management is not solely about deletion. During active use, you need to:

- Enforce tenant isolation and purpose-based authorization.
- Encrypt data in transit and at rest according to policy.
- Guard against accidental writes into projections or archives.
- Monitor data quality, versions, access, and mutations.
- Avoid writing sensitive data into application logs beyond the required duration.
- Be able to identify the **authoritative source** when temporary replicas diverge.

## 5. TTL and expiration: expiring does not mean immediate deletion

**TTL (Time To Live)** typically represents how long a piece of data is considered valid within a storage tier. Many NoSQL systems offer TTL mechanisms, though their implementations differ:

- Key–value caches may allow setting an expiration on keys and exclude them from queries once expired.
- Document databases may use a TTL index or background process to remove documents that reach a timestamp threshold.
- LSM-based wide-column databases may handle expired cells and tombstones, reclaiming space physically during compaction.
- Some managed services perform TTL background deletion **asynchronously**, meaning an expired record may remain readable for some period depending on the engine's mechanism.

Never conclude solely from the feature name "TTL" that "at the exact second of expiration, every physical copy has been erased."

### 5.1. TTL from write time differs from an absolute deadline

Suppose policy requires events to remain valid for only 7 days after **eventTime**:

~~~text
eventTime         = Nov 01 08:00
ingestedAt        = Nov 03 08:00
retentionDeadline = Nov 08 08:00

If writing TTL = 7 days on Nov 03:
  lifetime extends until roughly Nov 10 08:00
  -> 2 days longer than the eventTime-based policy.
~~~

An application-side calculation:

~~~text
remainingTTL = retentionDeadline - authoritativeNow

if remainingTTL <= 0:
    do not insert record into hot store as live
else:
    write with remainingTTL, according to DB limits and rounding rules
~~~

This is pseudocode. You must handle clock skew, untrusted device timestamps, time units, TTL limits, and product-specific behaviors. You can also retain `expiresAt` as metadata for querying and reconciliation.

### 5.2. Logical expiration versus physical deletion

~~~text
T0                    T1                       T2
|---------------------|------------------------|------------>
Record created         TTL expired              Physical reclamation
                      / deadline               when eligible
~~~

At T1, the system may:

- Immediately return "no longer valid" at the application logic layer.
- Automatically hide the record from queries per the database's TTL semantics.
- Mark the record for deletion while a background worker executes it later.

At T2, bytes are finally removed from one or more storage structures. Copies in backups or archives may follow separate schedules. Consequently, **read correctness and physical deletion completeness are two distinct properties**.

### 5.3. TTL does not automatically trigger business workflows

Consider a reservation with a 15-minute TTL. TTL expiration does not guarantee that a reliable workflow has executed:

~~~text
release inventory
update order status
refund payment
send compensation event
~~~

If releasing quota or issuing a refund is mandatory, you need business logic backed by **deadlines, durable state, schedulers/events, retries, idempotency, and reconciliation**. A TTL on auxiliary records can help clean up after the workflow outcome has stabilized, rather than deleting the audit trail needed to complete the workflow before a safe point.

### 5.4. Expiration checks at read time

In systems with asynchronous background TTL deletion, the application may need to enforce expiration conditions on reads:

~~~text
session = read(sessionId)

if session == null:
    reject
else if session.expiresAt <= trustedNow:
    reject
else:
    allow according to other authorization checks
~~~

This example is a mental model; actual safety also depends on clock policy, consistency guarantees, and applying checks at the exact point of action enforcement. Do not rely on background deletion jobs as the sole control to revoke access to an expired token.

### 5.5. TTL and indexes

TTL can introduce extra work on indexes or storage. In document databases, background deletions can generate substantial delete write load; in LSM systems, expired cells and tombstones can degrade read paths and compaction. If millions of records share the exact same TTL expiration timestamp, cleanup load can spike abruptly.

Options to consider:

- Jitter/distribute expiration times where business rules allow, without arbitrarily extending security lifetimes.
- Use time buckets for time-series data.
- Select an appropriate partition and compaction strategy.
- Avoid creating excessive unnecessary indexes on collections with frequent expirations.
- Monitor backlog, p99 read/write latency, and physical disk usage.

## 6. Designing a retention policy

**Retention** is more than just a number of days. A complete policy should specify:

| Component | Example | Question |
|---|---|---|
| Data category | `telemetry_detail` | Which data category is this? |
| Owner | Telemetry Service | Who is accountable? |
| Start event | `eventTime` | Where does the clock start? |
| Hot window | 7 days | How long must it support fast reads? |
| Archive window | Up to 90 days | How long is it kept in cold storage? |
| Deletion deadline | Per approved policy | When must deletion be processed? |
| Exceptions | Investigation, hold, dispute | Which conditions pause or alter the deadline? |
| Copies | Search, cache, backup, export | Which locations must be affected? |
| Access rights | By tenant and purpose | Who may read each tier? |
| Verification | Manifest, checksum, deletion status | What is the proof of completion? |
| Policy version | `telemetry-v3` | Which rules govern older data? |

### 6.1. Retention anchor is a business decision

Different calculation anchors:

~~~text
Session:       from issuedAt or lastActivityAt per contract.
Event:         from eventTime or ingestedAt per policy.
Order:         from completedAt, canceledAt, or an appropriate regulatory milestone.
Contract:      from contract termination date.
Attachment:    per the owning entity's lifecycle and specific obligations.
Audit record:  per business milestone or applicable internal regulations.
~~~

Do not apply a single `createdAt` field universally across all policies.

### 6.2. Retention and legal hold

In certain situations, routine deletion may need to be suspended due to a valid preservation requirement—such as an investigation, dispute, or retention obligation. The system must know:

- Who is authorized to apply or lift a hold?
- Which records, tenants, or scopes are covered by the hold?
- Are an expiration/review date and reason recorded?
- When a hold is lifted, how should the deadline be recalculated?
- Must related archives or backups be notified?

Retention and deletion must adhere to actual applicable policies, contracts, and regulations; these examples should not be taken as legal advice or an assumption that every data type must always be kept longer upon any arbitrary request.

### 6.3. Do not let "hold" become an immortal flag

If a record is retained indefinitely because a hold flag was forgotten, storage footprint and exposure risk grow. You need auditing, an owner, a documented reason, periodic reviews, and an authorized hold-release process.

## 7. Long-term storage: hot, warm, cold, and archive

An architecture can tier data by access frequency and SLA:

| Tier | Goal | Typical characteristics |
|---|---|---|
| **Hot** | Low-latency reads/writes, frequent queries | Full indexing, fast access resources, higher cost |
| **Warm** | Less frequent historical reads | Reduced indexes/resources, slower queries |
| **Cold / archive** | Long-term retention, infrequent retrieval | Stored as objects/segments, requires restore jobs or batch queries |
| **Backup** | Recovery after failure or disaster | Not by default a queryable archive or business data source |

This categorization is relative. Costs, restore times, and queryability depend on the underlying technology; **cold storage is not always cheaper if it is retrieved frequently or incurs high restore fees**.

### 7.1. Tiering is not deletion

~~~text
Hot NoSQL
    |
    | Archive job copy/transform
    v
Object storage archive
    |
    | Verify durability and manifest
    v
Hot record eligible for deletion
~~~

If hot records are deleted before the archive write finishes and is verified, data can be permanently lost. If archival succeeds before hot deletion completes, two copies exist temporarily; this is usually an acceptable intermediate state provided it is controlled and governed by a deletion policy.

### 7.2. Archive formats must remain readable in the future

An archive should include:

- **Schema version** and decoding rules.
- A **Manifest** describing file groups, tenant, time range, record count, and checksums.
- Stable **Object IDs/keys** for retrieval and deduplication.
- **Retention metadata**, access permissions, encryption details, and storage location.
- The ability to perform test restores on the current software version.
- Rules for handling late events or records modified after archival.

If an archive only stores raw binary blobs without preserving the schema, keys, or restoration procedure, it may become unreadable two years later even if every byte remains intact.

### 7.3. The time-bucket model

For telemetry:

~~~text
Hot partition:
    (tenantId, deviceId, dayBucket)

Archive object path:
    tenant=T-10/type=telemetry/day=2026-11-14/segment-0001
~~~

Partitioning by day helps manage retention in groups and avoids scanning the entire collection. However, if a single device generates massive event volume, a daily bucket can still become hot; you may need to evaluate hourly granularity or sharding. Bucket sizing affects both query paths and deletion load.

### 7.4. Source compaction and archive lifecycle are separate mechanisms

Compaction in an LSM database reorganizes and reclaims SSTables. Object storage lifecycle policies transition objects across storage classes or expire objects by rule. Log compaction in a broker shortens history per key. These mechanisms do not replace one another.

A record that has "expired" in the source does not mean all archive copies have been deleted; conversely, an archive expired by an object lifecycle rule does not automatically purge copies in a search index.

## 8. Safe and resumable archival workflows

Consider a job moving events older than 7 days out of hot NoSQL into object storage. There is no global transaction spanning both the database and object storage.

A practical workflow might look like:

~~~mermaid
stateDiagram-v2
    [*] --> HOT
    HOT --> ARCHIVE_PENDING: Select eligible batch
    ARCHIVE_PENDING --> COPYING: Write archive
    COPYING --> VERIFYING: Write succeeded
    COPYING --> RETRY: Write failed
    RETRY --> COPYING: Retry
    VERIFYING --> ARCHIVED: Verify checksum/manifest
    VERIFYING --> RETRY: Mismatch
    ARCHIVED --> HOT_DELETE_PENDING: Eligible for hot deletion
    HOT_DELETE_PENDING --> ARCHIVE_ONLY: Delete hot copy + confirm
    ARCHIVE_ONLY --> [*]
~~~

### 8.1. Selecting a batch with stable boundaries

For example:

~~~text
tenantId = T-10
eventType = TEMPERATURE
eventTime in [2026-11-01, 2026-11-02)
sourceVersion/highWatermark = ...
batchId = archive-T10-20261101-v1
~~~

Stable boundaries ensure retries do not produce different files depending on when they run. For datasets with late writes or `UPDATE` operations, you must establish a snapshot/high-water mark and a mechanism to catch up on changes arriving after batch selection.

### 8.2. Idempotent archive writes

A worker might finish writing an object and crash before updating metadata. On retry, it should recognize that the object already exists with the valid checksum rather than blindly creating a second unmanaged copy.

An example manifest:

~~~json
{
  "archiveBatchId": "archive-T10-20261101-v1",
  "tenantId": "T-10",
  "dataType": "TEMPERATURE",
  "fromInclusive": "2026-11-01T00:00:00Z",
  "toExclusive": "2026-11-02T00:00:00Z",
  "schemaVersion": 3,
  "recordCount": 86400,
  "objectKey": "telemetry/T-10/2026-11-01/segment-0001",
  "checksumAlgorithm": "SHA-256",
  "checksum": "<digest-from-uploaded-content>",
  "state": "VERIFIED"
}
~~~

The manifest must be generated and persisted using a consistent protocol; `VERIFIED` must only be recorded after the system actually verifies the content against the chosen criteria.

### 8.3. Verifying before deleting the source

At a minimum, check:

- Expected record count versus archived record count.
- Whether identifiers or coverage ranges have gaps or duplicates.
- Checksums to verify byte integrity or serialized payload integrity.
- Whether the schema can be decoded during restoration.
- Whether archive permissions, encryption, and retention rules are properly applied.
- How late events or post-snapshot mutations are handled.

A file hash proves byte consistency under the chosen check method; it **does not automatically prove all events were included** if the record selection query missed rows.

### 8.4. Deleting hot data after verification

Mark records or buckets eligible for deletion only once the archive is durable and business conditions allow. A hot-deletion job should:

~~~text
for each verified archive batch:
    verify batch still eligible and no active hold
    delete hot source within supported scope
    record deletion outcome / retry state
    reconcile source and archive coverage
~~~

If mutations can occur during the transfer window, delete by a pinned key/version set or run a delta synchronization mechanism, rather than blindly deleting everything by date range and losing newly written data.

### 8.5. Practical restore testing is part of archiving

A trustworthy archive must be validated via **restore drills**: fetch the manifest, read with the proper schema, reconstruct restored data or run historical queries, and verify both output and permissions. Without testing restores, a metric like `archive_bytes_written` is insufficient proof of recoverability.

## 9. Data deletion: at least four distinct layers

**Delete** is the most misleading word in the NoSQL lifecycle. You can separate it into:

1. **Revoke access / logical delete:** users and APIs can no longer view or use the data.
2. **Database delete:** the record is removed or marked deleted according to the data source's semantics.
3. **Physical reclamation:** files/segments/SSTables are physically reclaimed when conditions permit.
4. **Whole-system lifecycle completion:** copies in caches, indexes, archives, exports, and backups are handled according to appropriate policies.

| Action | Where does data still exist? | What must NOT be assumed |
|---|---|---|
| Set `isDeleted=true` | Usually fully intact in the database | Not physical deletion |
| TTL expires | Bytes may remain in storage | Backups are not necessarily cleared |
| `DELETE` document/row | May persist in replicas, logs, snapshots, backups for a period | Not guaranteed deleted from all copies |
| Delete archive object | Older versions or backup copies may remain | Not guaranteed all versions are reclaimed |
| Remove from search index | Source and analytics stores may still hold it | Not system-wide deletion |
| Key-based crypto-erasure | Ciphertext may remain | Only sufficient if keys are properly managed and no plaintext/other key copies exist |

### 9.1. Logical delete and soft delete

A document might look like:

~~~json
{
  "userId": "U-42",
  "lifecycleState": "DELETE_PENDING",
  "deletedAt": "2026-11-14T09:00:00Z",
  "deletionRequestId": "del-128",
  "version": 19
}
~~~

Logical deletes are useful for blocking access immediately and tracking deletion progress across multiple systems. However, when only a flag is added, the record and sensitive data still exist. The system must follow up with a physical reclamation workflow.

Soft deletes also carry risks: a query that forgets the `lifecycleState=ACTIVE` filter can return deleted data; a stale projection may miss the update. For data requiring immediate access revocation, enforce the check at an authorization boundary or authoritative source rather than relying on every query to remember the flag filter.

### 9.2. Tombstones in distributed systems

Some LSM-based wide-column databases use **tombstones** to represent deletions. When a replica is offline, retaining the tombstone prevents stale data on that replica from reappearing after synchronization.

~~~text
Replica A: tombstone @200
Replica B: tombstone @200
Replica C: data @100 (offline during DELETE)
~~~

If the deletion marker is retained long enough and repair/reconciliation runs properly, C learns that the `@100` record is obsolete. If the tombstone is purged too early before safe convergence, old data can **resurrect** (*zombie data*).

Therefore, deletion policies must account for how long replicas may remain offline, repair schedules, compaction behavior, and product guarantees. **Never lower tombstone retention windows just to free disk space faster** without understanding the consequences.

### 9.3. Backups and snapshots

A successful delete in the live database does not retroactively edit previously created backups. Backups typically follow separate retention schedules and procedures to preserve disaster recovery capabilities. You must determine:

- Which backups contain data within the scope of the deletion request?
- Are backups encrypted, access-restricted, and how long are they retained?
- Can backups be deleted or expired according to applicable policy?
- When restoring an older backup, how do you **avoid reintroducing validly deleted records**?
- Should a controlled deletion ledger be maintained, or should deletion events be replayed after a restore?

Never promise "erased from every byte immediately" when copies remain in unexpired backups. Accurately state the degree of completion, valid exceptions, and the process preventing deleted data from reappearing after recovery.

### 9.4. Crypto-erasure and its limits

In an architecture where data is encrypted with keys properly scoped to the unit of deletion, destroying the key can render the ciphertext undecipherable via normal mechanisms. However, this achieves its goal only if:

- No plaintext copies requiring processing remain elsewhere.
- The key does not persist in replicas, backups, caches, or key escrows outside policy boundaries.
- The key model does not share a single key across data that must still be retained.
- Key destruction, auditing, and recovery workflows are appropriately designed.

Thus, crypto-erasure is **a conditional technique**, not a single command that replaces an entire deletion workflow.

## 10. System-wide deletion: a data map matters more than a single DELETE statement

A user can leave traces across multiple systems:

~~~mermaid
flowchart TD
    USER["User / Data subject"]
    USER --> DB[("Primary NoSQL")]
    DB --> C[("Cache")]
    DB --> S[("Search index")]
    DB --> A[("Analytics")]
    DB --> O[("Object storage")]
    DB --> B[("Backup / snapshot")]
    DB --> L[("Logs / exports")]
~~~

When fulfilling an approved deletion request, you must clearly define **the scope of affected data** and which system owns execution. Not every record containing `userId` must necessarily be deleted in the same manner; some data may have to be retained under a valid basis. Still, the system inventory and disposition decisions must be explicit.

### 10.1. Deletion requests need identifiers and state

~~~json
{
  "deletionRequestId": "del-128",
  "subjectId": "U-42",
  "scope": ["profile", "attachments", "search"],
  "requestedAt": "2026-11-14T09:00:00Z",
  "policyVersion": "erase-v2",
  "status": "IN_PROGRESS",
  "targets": {
    "primary": "DONE",
    "cache": "DONE",
    "search": "PENDING",
    "objectStorage": "PENDING",
    "backupHandling": "POLICY_DEFINED"
  }
}
~~~

This is an internal structure example; unnecessary infrastructure details should not be exposed publicly to end users. The `DONE` status must map to a concrete verification condition, not merely that a worker sent a request.

### 10.2. Resumable deletion workflows

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VALIDATING
    VALIDATING --> BLOCKED: Invalid / active hold exists
    VALIDATING --> ACCESS_REVOKED: Eligible for processing
    ACCESS_REVOKED --> DELETING: Dispatch deletion tasks
    DELETING --> VERIFYING: Targets processed
    DELETING --> RETRY: Target failed
    RETRY --> DELETING: Idempotent retry
    VERIFYING --> COMPLETED: Reconciliation satisfied
    VERIFYING --> RETRY: Data remains or mismatch
    BLOCKED --> VALIDATING: Conditions changed
    COMPLETED --> [*]
~~~

States may be tailored to business needs. The core requirement is that the job is **durable, idempotent, retryable, and governed by clear completion criteria**.

### 10.3. Using deletion events without assuming exactly-once delivery

A typical flow:

~~~text
Primary service:
  commit deletion intent / logical state
  write outbox DeletionRequested

Publisher:
  publish event to subscribers

Subscribers:
  remove or invalidate owned copies
  report completion idempotently

Coordinator:
  reconcile target status and close request
~~~

If the outbox and primary source can be written within a supported transaction, this pattern reduces the risk of updating the source without recording the intent to emit an event. However, publishers can emit duplicates and consumers can process events multiple times; every target requires idempotency. **Never assume a message broker provides exactly-once deletion across external systems**.

### 10.4. Data reappearing from CDC, cache fills, or restores

A subtle failure mode:

~~~text
T1: User U-42 is deleted in primary.
T2: Search index receives DeletionRequested and deletes.
T3: A lagging CDC consumer replays an older UserUpdated from before T1.
T4: Search index recreates the U-42 document.
~~~

To prevent this, the system needs a mechanism to check **version ordering or authoritative deletion markers**. You can maintain a per-subject deletion ledger/tombstone/version, ensuring older events are never permitted to recreate a deleted record. Applying version checks in each target requires durable tracking aligned with event ordering.

Similarly, after restoring an old backup, you must reapply deletion decisions that took effect after the backup timestamp before reopening general read access.

### 10.5. Retain minimal proof of deletion

The system may need to retain metadata about deletion requests and outcomes for auditing or preventing data resurrection. However, this metadata can itself relate to individuals and requires its own **purpose, access restrictions, and retention policy**. Avoid retaining the entire payload slated for deletion purely "as proof."

## 11. Lifecycle and derived data: avoid deleting the source prematurely or corrupting reports

A single event can feed multiple downstream outputs:

~~~text
Raw event -> HourlySummary
          -> DailySummary
          -> SearchIndex
          -> AlertHistory
~~~

When the raw event's hot TTL expires, `DailySummary` may still need to be kept. Yet you must answer:

- Does the summary need traceability back to raw events?
- Will it need to be rebuilt if the aggregation algorithm is fixed?
- Could personal data remain inside summaries, or could small groups allow re-identification?
- When a subject is deleted, must aggregates be recalculated or linked records purged?
- How do you reconcile numbers once raw events have been purged?

### 11.1. Derived does not mean free of personal data

An aggregation table grouped by tenant, device, or very small cohorts can still reveal information about an individual subject. Never treat every aggregated metric as automatically anonymized. Evaluate identifiability in the actual operating context.

### 11.2. Keeping raw data too briefly destroys the ability to fix bugs

Suppose the `DailySummary` job fails silently for 10 days, while raw events are kept for only 7 days with no archive. Part of the source data may be gone and impossible to replay. Thus, **source retention** must account for backfill needs, bug detection latency, and downstream recovery requirements.

### 11.3. Keeping raw data too long also carries costs

Storing years of raw events in the hot store inflates indexes, storage, compaction overhead, operational costs, and the data access surface. Balance replay needs using archives, snapshots, verified reports, and well-justified retention policies.

## 12. Lifecycle-aware NoSQL data modeling

The data lifecycle directly shapes **partition keys, indexes, and storage schemas**.

### 12.1. Time-series data should have bounded document/partition sizes

Avoid embedding years of events inside a single document:

~~~json
{
  "deviceId": "D-21",
  "events": [
    {"time": "...", "value": 24.3}
  ]
}
~~~

The array grows unboundedly, complicates pagination, and creates hot documents. A candidate layout:

~~~text
partitionKey = (tenantId, deviceId, dayBucket)
sortKey = (eventTime, eventId)
~~~

The 24-hour read path reads one or two daily buckets; archival or retention can operate at the bucket level. Still, if a device is extremely busy, a daily bucket can grow too large; measure and consider hourly buckets or sharding.

### 12.2. Time-based deletion should not force full collection scans

If the database lacks suitable TTL or index support, a job doing:

~~~text
scan entire collection -> filter old createdAt -> delete row by row
~~~

can consume heavy resources and degrade production reads/writes. An index on `expiresAt` or a partition/time-bucket layout helps target eligible data efficiently. Verify that query conditions actually use the intended index and do not induce hot keys.

### 12.3. Multi-level TTLs can conflict

Consider a document:

~~~json
{
  "orderId": "O-1042",
  "status": "COMPLETED",
  "temporaryToken": "abc",
  "auditMetadata": {"confirmedBy": "system"}
}
~~~

`temporaryToken` has a short lifespan; the Order and audit metadata may need to be retained much longer. Applying a TTL to the **entire document** can delete fields that must not yet be removed. Some engines support field/cell-level TTL; others only support record-level TTL, requiring you to split the token into a separate collection or key.

### 12.4. Do not rely on TTL to update cross-entity relationships

When a token expires, associated permissions may need to be denied immediately, yet TTL will not clean up references in other documents. When a Cart expires, releasing inventory reservations or emitting a `CartExpired` event is a separate business action.

### 12.5. Deletion strategies affect read performance

In LSM-based wide-column engines, `DELETE`/TTL operations generate tombstones; queries must skip over those markers until compaction safely reclaims the space. Excessive tombstones within a wide partition cause read amplification. Document engines running background deletions can experience write bursts or index maintenance overhead.

A retention policy that is accurate on paper yet overloads the cluster must be redesigned at the **storage schema and job execution level**, rather than ignoring business requirements.

## 13. Case study: telemetry systems and historical data

Consider a device monitoring platform:

- 20,000 devices, each emitting an average of one event every 5 seconds.
- The UI typically displays the last 24 hours.
- Raw events stay hot for 7 days.
- Historical lookup and investigation are needed up to 90 days.
- Daily summaries are retained for 2 years.
- Devices can go offline for several days and catch up later.
- Some events relate to user data and have dedicated deletion policies.

### 13.1. Estimating event volume

Per device:

~~~text
12 events/minute × 60 minutes × 24 hours
  = 17,280 events/day
~~~

System-wide:

~~~text
20,000 × 17,280
  = 345,600,000 events/day
~~~

Over 7 days, that yields roughly **2.4192 billion logical events** at average steady rate. This figure excludes payload size, replication, indexes, tombstones, compaction, peak traffic, and late-arriving data. Never multiply live event counts by average payload size as a final disk estimate without adding overhead and headroom.

### 13.2. A tiered architecture

~~~mermaid
flowchart TD
    DEV["Devices"] --> ING["Ingestion + validation"]
    ING --> HOT[("Hot NoSQL: 7 days")]
    ING --> AGG["Aggregation pipeline"]
    AGG --> SUM[("Daily summaries: 2 years")]
    HOT --> ARCHJOB["Archival job"]
    ARCHJOB --> COLD[("Archive: until day 90")]
    ARCHJOB --> VERIFY["Manifest + verification"]
    VERIFY --> DELHOT["Delete eligible hot data"]
    COLD --> REPLAY["History retrieval / controlled replay"]
~~~

This diagram illustrates one approach. If raw events must be durably archived right at ingestion time, you may write to a durable event log/archive upfront rather than waiting for a job running days later; each approach involves tradeoffs in commit semantics, cost, and recovery.

### 13.3. Document/record in the hot store

~~~json
{
  "tenantId": "T-10",
  "deviceId": "D-21",
  "dayBucket": "2026-11-14",
  "eventId": "evt-1008",
  "eventTime": "2026-11-14T08:00:00Z",
  "ingestedAt": "2026-11-14T08:01:03Z",
  "eventType": "TEMPERATURE",
  "value": 24.3,
  "hotUntil": "2026-11-21T08:00:00Z",
  "retainUntil": "2027-02-12T08:00:00Z",
  "policyVersion": "telemetry-v3"
}
~~~

The primary read path targets `(tenantId, deviceId, dayBucket)` ordered by `eventTime, eventId`. Additional indexes or projection tables can support tenant-only queries, subject to measurement and actual demand.

### 13.4. Handling late events

A device sends an event whose `eventTime` is 5 days old. If hot TTL is measured from **ingestedAt**, the event stays in the hot store for a full 7 days after arrival; if the policy counts from **eventTime**, it only has about 2 days left in the hot store.

If the event is already older than 7 days but within 90 days, you can:

- Route it directly to the archive/late-event ingestion path.
- Update summaries or emit an event so the aggregation job adjusts totals.
- Store metadata confirming the event was accepted and not lost.

If it is already older than 90 days, the application must enforce its defined rule: reject it, retain minimal metadata, or apply a justified exception. Do not automatically assign a fresh 90-day TTL from arrival time and silently violate the policy.

### 13.5. Archiving and cleaning up hot storage

The job selects eligible buckets, builds archive objects with manifests, verifies record counts and checksums, and marks hot records eligible for deletion. If the job crashes mid-run, the next attempt uses `archiveBatchId` to retry idempotently.

If ingestion can still write events into older buckets, you need a snapshot/high-water mark or delta handling; never treat "bucket already archived" as proof that it can no longer change.

### 13.6. Deleting a subject across multi-tiered data

When a valid deletion request arrives for an associated subject, the workflow must identify affected events and derived records across hot storage, archives, search, summaries, and backups per policy. Some summaries may require recalculation; aggregate statistics verified as non-identifying may follow different rules.

Never delete only the user profile while leaving a `userId` that links to the entire archive history without evaluating purpose and processing obligations.

## 14. Case study: completed orders and attachments

A transactional application has:

~~~text
Orders (current state)
OrderEvents (history)
Attachments (metadata)
ObjectStorage (invoice/document bytes)
OrdersByCustomer (read model)
SearchIndex (search)
Backups (recovery)
~~~

Once an Order completes, updates become rare, yet it must still support disputes or reconciliation. The archival decision needs to weigh:

- Counted from `completedAt` or another milestone?
- Can refunds or chargebacks happen after archival?
- If an archived Order requires an update, which authoritative source accepts the write?
- Do attached documents carry a separate retention period?
- How long does the customer-history read model need summary data?

A design might separate:

- **Hot Order:** detailed state of in-flight orders.
- **Archived Order:** infrequently accessed completed data, still fetchable by ID through a dedicated retrieval path.
- **OrdersByCustomer:** summary list for responsive UI rendering.
- **Attachment metadata + object bytes:** lifecycle and permissions may depend on the Order, while physical storage operations differ.

### 14.1. Avoid archiving before invariants stabilize

A `COMPLETED` order can still receive valid refunds or adjustments. If the archive is treated as strictly immutable, you must design supplemental events or delta updates in the appropriate source rather than silently mutating archive objects and breaking auditability.

### 14.2. Deleting an attachment is more than deleting metadata

If you only delete the `Attachments` metadata record while the object bytes remain accessible via an old URL, deletion has failed its goal. The workflow must revoke access permissions, delete or apply lifecycle expiration to the object, handle object versions, and reconcile orphaned references.

### 14.3. Do not confuse archives with backups

Archives serve business-level historical retrieval. Backups serve system disaster recovery. A full-collection backup does not inherently support querying individual Orders with proper authorization and SLAs; conversely, a monthly archive does not guarantee full system recovery after recent data loss.

## 15. Managing policies as rules change over time

Suppose from January telemetry is retained for 90 days; from June, the product changes retention to 60 days. You must decide:

1. Does the new policy apply to **new records**, existing records, or both?
2. Should older records already archived for 90 days be deleted early?
3. Are there tenant-specific or contractual exceptions?
4. If archives were created with an earlier lifecycle rule, who updates them?
5. How are records currently in transit between tiers handled?

### 15.1. Version policies instead of mutating silently

A structure:

~~~json
{
  "recordId": "evt-1008",
  "policyId": "telemetry",
  "policyVersion": 3,
  "retentionAnchor": "2026-11-14T08:00:00Z",
  "hotUntil": "2026-11-21T08:00:00Z",
  "retainUntil": "2027-02-12T08:00:00Z"
}
~~~

Not every record must embed every derived deadline, but the system needs a deterministic way to know which policy applies. If a rule change alters deadlines, run a migration or recalculate via a versioned policy registry so two services do not interpret the same record differently.

### 15.2. Policy dual-run and reconciliation

Before modifying a deletion job, run a **dry-run** or report-only mode:

~~~text
Policy v2: 120,000 eligible records
Policy v3: 151,000 eligible records
Difference: 31,000
Exceptions: 2,100
Pending archives: 900
~~~

The goal is to understand the blast radius, verify exception rules, and catch accidental deletions before enabling actual deletion. This is an operational rollout step and does not replace required organizational approvals.

### 15.3. Backfills and imports must not resurrect deleted data

During migrations or re-importing older snapshots, you must know which data was validly deleted. One technique is checking against a deletion ledger or latest event sequence at the authoritative source and blocking older writes.

In practice, ledger storage, ordering, and locking must be designed to avoid races between imports and incoming deletion requests; querying a ledger and writing independently can still leave a race window.

## 16. Capacity planning and costs at each stage

Physical storage footprint does not equal **live record count × payload size**.

A mental formula:

~~~text
Total storage footprint
  ≈ hot live data
   + expired-but-not-reclaimed data
   + replica/index/metadata overhead
   + compaction or deletion temporary space
   + warm/cold archive
   + backups/snapshots
   + derived copies
~~~

Each component may be billed differently depending on the service. Object storage also involves retrieval fees, request charges, egress, and minimum retention or storage-class transition fees depending on the provider.

### 16.1. Estimating from ingestion rate

Suppose a pipeline writes an average of **50 GB of logical data/day**:

~~~text
Hot 7 days       ≈ 50 × 7  = 350 GB logical
Archive 90 days  ≈ 50 × 90 = 4,500 GB logical
~~~

If hot and archive overlap for 7 days, avoid double-counting when calculating **total unique logical data**, but when sizing **actual physical storage**, each copy may need to be counted separately. Replication, compression, indexes, and compaction alter the final number substantially.

Do not treat 350 GB as a safe hard quota for the hot store if TTLs have expired before compaction/cleanup reclaims disk space. Maintain headroom for backlogs, peak ingestion, and node recovery.

### 16.2. Retention affects query cost

A collection holding too much history bloats indexes and slows historical queries. An overly cold archive makes multi-day investigations costly and slow. Tiering decisions should be grounded in:

- Access frequency by data age.
- Required P95/P99 retrieval latency.
- Replay/backfill frequency.
- Storage, retrieval, and operational costs.
- Hot-tenant scale and custom policies.

## 17. Observability: how do you know the lifecycle is working?

Never look solely at a single metric like "records deleted" or "job succeeded." A system needs visibility by **data age, state, store, and job type**.

| Category | Metrics to monitor |
|---|---|
| **Creation/ingest** | Records/sec, duplicates, schema errors, late events |
| **Age distribution** | p50/p95/max data age in hot tier, records past `hotUntil` |
| **TTL/deletion** | Expired records still present, delete backlog, retries, errors |
| **Archive** | Pending batches, duration, bytes, record counts, checksum mismatches |
| **Storage** | Hot/warm/cold size, index size, replication, compaction backlog |
| **Read quality** | P95/P99 by data age, tombstone scans, cache misses |
| **Derived stores** | Search/index lag, mismatch count, replay/catch-up progress |
| **Deletion requests** | Requests by status/age, incomplete targets, hold exceptions |
| **Backup/restore** | Backup age, restore success, RPO/RTO, deletion reapplication |
| **Access/security** | Unauthorized/cross-region access, archive permission errors |

### 17.1. SLOs should distinguish milestones

A system can define separate targets:

~~~text
From expiration:
  data must be rejected by APIs within defined bounds.

From valid deletion request:
  access must be revoked within time X.

From archive job start:
  data must be verified and tiered within time Y.

From deletion eligibility:
  in-scope target copies must complete per policy/SLO.
~~~

`X` and `Y` must be set by business, operations, and compliance requirements rather than an arbitrary generic technical number. SLOs **should not claim instant physical deletion** when databases, replicas, or backups provide no such guarantee.

### 17.2. Alert on backlog and oldest pending item

If a job processes 100,000 records/hour while expired data arrives at 200,000 records/hour, the backlog grows even if dashboards show "high deletion throughput." Measure:

- Number of unprocessed expired items.
- Maximum age of pending items.
- Arrival rate versus completion rate.
- Error rate per target.
- Number of jobs requiring manual intervention.

A system with high throughput but a growing **oldest pending deletion** age may still be violating policy.

## 18. Testing the lifecycle under failures and concurrency

Failures rarely occur in the happy path of "create one record and delete it cleanly."

### 18.1. Clock skew and time boundaries

Test:

- Events arriving hours or days late.
- Future `eventTime` values caused by skewed device clocks.
- UTC offsets and local timezone shifts across daylight saving transitions.
- Exact boundary around `expiresAt`.
- TTL values that are negative or exceed engine limits.

Always explicitly define `now >= deadline` comparisons, the authoritative clock source, and time units.

### 18.2. Concurrent updates and deletions

While a worker deletes an old Order, a valid refund workflow updates that Order. If deletion runs by age query without checking version or state, recent changes can be lost.

Use proper conditional deletion, locking, or versioning:

~~~text
deleteIfEligible(recordId, expectedVersion, retentionPolicy):
    verify still eligible
    verify no active hold
    conditionally mark/delete
~~~

This pseudocode is unsafe unless the condition check and write are atomic; use the database engine's corresponding atomic mechanism.

### 18.3. Archive write succeeds, ACK is lost

The worker finishes uploading the object, misses the response, and retries. Verify idempotency via `batchId`/`objectKey`/checksum so it does not spawn unbounded unmanaged copies.

### 18.4. Source mutates after archival

Test late-arriving events or record modifications occurring after the high-water mark. Verify explicit delta/compensation handling or rejection policies; never discard new data when deleting an old bucket.

### 18.5. Consumer misses a deletion event

The search index or analytics service goes offline temporarily. Test retries, replays, DLQs/quarantine, and reconciliation tooling. Never mark a request `COMPLETED` while a required target remains `PENDING`.

### 18.6. Restoring an old backup

Restore data from a point prior to a deletion request, then run the deletion ledger replay; verify deleted records are never exposed back to users.

### 18.7. Holds and policy migrations

Place a hold on a record queued for purge, then release the hold. Verify the workflow transitions states and enforces permissions properly—neither deleting prematurely nor retaining indefinitely due to a stuck flag.

## 19. Common pitfalls

### "Setting a TTL covers the entire retention policy"

TTL is only one mechanism in a single tier. It does not handle archival, search indexes, backups, legal holds, business compensation workflows, or early deletion requests.

### "TTL expiration means every byte is erased on the dot"

Some engines delete in the background; LSM engines leave expired cells and tombstones waiting for compaction. Distinguish logical expiration from physical reclamation.

### "Backup is an archive"

Backups exist for disaster recovery, whereas archives exist for business historical retention and lookup. They have different SLAs, schemas, indexing, and permissions.

### "Once copied to the archive, the source can be deleted immediately"

You must verify record completeness, checksums, schema readability, replication/permissions, and handle changes that happened during the copy.

### "Deleting from the primary database is enough"

Data can persist in caches, search, analytics, object storage, logs, exports, backups, and external devices. You need a data inventory and scoped workflows.

### "Soft delete is real deletion"

An `isDeleted` flag hides rows from standard UI views while leaving the data intact. Queries that omit the filter can leak data.

### "Deleted data can never come back"

Offline replicas, stale CDC events, cache refills, or backup restores can resurrect old data without proper versioning, tombstones, or deletion ledgers.

### "Using TTL to release inventory or issue refunds"

TTL is not a reliable business workflow engine. You need explicit timeouts, orchestration, idempotency, and reconciliation.

### "Derived data doesn't matter when deleting a subject"

Search indexes, analytics, or summaries may contain direct or indirect identifying information. Evaluate processing scope by purpose and policy.

### "Moving to cold storage is always cheaper"

Cold storage lowers base storage fees for some workloads while raising retrieval, egress, restore, and operational costs. Measure actual access patterns.

### "Changing a 90-day policy to 60 days is just changing a constant"

Existing records, archives, indexes, and jobs may still follow the prior policy; you need versioning, migrations, intermediate-state handling, and dry-runs.

### "Deleting many records at once has no performance impact"

Bulk deletions can stress indexes, replicas, compaction, or networks. Design batching, rate limiting, and backlog monitoring.

### "A successful job means deletion completed everywhere"

A job may have only enqueued messages or flipped metadata flags. Completion status must rest on verified outcomes from all required targets.

## 20. Decision checklist for a new collection

Before introducing a new data category into NoSQL:

1. **Name the data category and owner:** who is accountable for retention and deletion?
2. **Describe the purpose:** who creates it, who reads it, primary queries, required freshness.
3. **Define the anchor:** `createdAt`, `eventTime`, `completedAt`, or another milestone.
4. **Choose the hot window:** how long must it allow fast access, and under what SLO?
5. **Choose the archive window:** how long is it retained, why, and is replay/restore needed?
6. **Define deletion eligibility:** state conditions, permissions, holds, exceptions.
7. **Choose the storage layout:** keys, partitions, time buckets, indexes, TTL, compaction.
8. **Map all copies:** search, cache, analytics, object storage, backups.
9. **Design resilient jobs:** batch IDs, state machines, idempotency, retries, reconciliation.
10. **Protect against concurrency:** mutations during archival/deletion, versioning, authoritative source.
11. **Establish metrics/SLOs:** backlog, pending age, verification results, read/write latency.
12. **Test restore and deletion:** could deleted data reappear?
13. **Version policies:** deadline changes require migrations and impact validation.

A sample decision record:

~~~text
Data category: telemetry_detail
Owner: Telemetry Service
Source of truth: device_events hot store until archived
Identity: (tenantId, deviceId, eventId)
Primary query: device + time range
Partition: (tenantId, deviceId, dayBucket)

Retention:
  anchor = validated eventTime
  hotUntil = anchor + 7 days
  retainUntil = anchor + 90 days
  policyVersion = telemetry-v3
  lateEventRule = store in proper tier or reject by deadline

Archive:
  object partitioned by tenant and day
  manifest with schema, count, checksum, source boundary
  retry by deterministic archiveBatchId
  remove hot only after verification and policy check

Deletion:
  revoke access when required
  coordinate primary, cache, index, archive and copies
  hold/exception reviewed according to policy
  restore pipeline reapplies valid deletion decisions

Monitoring:
  oldest expired hot record
  pending archive and delete jobs
  checksum mismatches, target failures
  compaction and disk headroom
~~~

This template represents just one architectural option. For transactional data, business events, or other retention obligations, retention and deletion operations must be derived anew from actual requirements.

## 21. Practice exercises

### Exercise 1 — TTL and late events

A device generates an event at 08:00 on day 1, but only sends it at 08:00 on day 4. Policy requires 7 days hot and archival up to day 90, measured from **eventTime**.

Tasks:

1. Calculate the hot deadline and archive deadline.
2. Explain why setting a 7-day TTL starting on day 4 violates the policy.
3. Propose how to handle an event past its hot deadline but before its archive deadline.
4. Describe how to validate `eventTime` from an untrusted device.

### Exercise 2 — Choosing a hot and archive model

A system receives 100 million events per day; the UI only needs the most recent 24 hours, while operations requires investigation access up to 180 days.

Propose a partition/time bucket layout, hot window, archive format, manifest, historical retrieval path, and a method to compare costs against keeping everything in hot NoSQL.

### Exercise 3 — Failure mid-archival

A worker finishes writing an archive file but crashes before marking it `VERIFIED`. Upon restart, it picks up the same batch.

Design the `batchId`, `objectKey`, checksum, state machine, and idempotent retry mechanism. When is hot data permitted to be deleted?

### Exercise 4 — Deleting an account

A user has a profile in a document DB, an avatar in object storage, a search record, cache entries, analytics data, and backups.

Map out the targets, propose a deletion request state machine, define completion criteria, and describe how to prevent backup restores from resurrecting the old profile.

### Exercise 5 — Soft delete and security

A user's access is revoked, but background deletion takes several hours. One API reads directly from the collection while another queries the search index.

Explain why merely setting `isDeleted=true` in the primary database may be insufficient, and propose an authoritative access-blocking, invalidation, and reconciliation design.

### Exercise 6 — Expiring reservations

A system reserves 3 units of inventory for an order for 15 minutes. The reservation record has a 900-second TTL, yet timeout jobs occasionally run twice or lose connectivity.

Design an idempotent release flow, state persistence, a guard against double-restocking inventory, and explain why you cannot rely solely on TTL.

### Exercise 7 — Changing retention policy

The old policy kept telemetry for 120 days; the new policy keeps it for 60 days. The system stores monthly archive objects and tenants have differing contracts.

Define the migration scope, deadline calculation by policy version, dry-run diff reporting, and how to avoid accidentally deleting data covered by valid exceptions.

### Exercise 8 — Restores and the deletion ledger

On day 10, a user is validly deleted. On day 12, the system must restore a backup from day 8. A CDC worker still holds a `UserUpdated` event from day 9.

Explain all paths that could cause the user to reappear and propose versioning/ledger/reconciliation controls to stop old event replays from resurrecting data.

### Exercise 9 — Capacity and TTL

A pipeline ingests 50 GB of logical data/day, kept hot for 7 days and archived up to 90 days. The hot tier uses replication factor 3; the archive uses compression and incurs retrieval fees.

Estimate logical hot and archive volumes before overhead, identify omitted physical storage components, and explain why hot disk usage does not necessarily drop immediately upon TTL expiration.

### Exercise 10 — Derived data

Raw events are kept for 7 days, while `DailySummary` is kept for 2 years. The aggregation job breaks for 10 days with no archive in place.

Analyze backfill feasibility, how bug-detection delay affects the outcome, and propose revised raw-data retention or an archive/replay architecture.

---

**Conclusion:** Data lifecycle management in NoSQL is the discipline of **designing from the very first write until data is no longer accessed or is reclaimed across the proper scope**. TTL expresses an expiration limit within a single tier, yet it does not replace retention policies, archives, business transactions, multi-copy deletion, or restore testing. A reliable design must clearly specify **time anchors, authoritative sources, replication targets, tier-transition criteria, and deletion verification criteria**. By combining time-bounded data layouts, idempotent workflows, policy versioning, access controls, and operational reconciliation, a system can serve live queries efficiently while preserving recoverability and purpose-bound data deletion.
