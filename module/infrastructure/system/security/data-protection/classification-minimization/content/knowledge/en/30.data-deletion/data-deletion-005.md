# Delete replica: Deleting Data from Replicas and Decommissioning Unneeded Replicas

**Delete replica** in data protection means **handling the data lifecycle properly across copies created from a source**, encompassing two related yet distinct problems: **(1) ensuring a record/field decided for deletion or restriction at the source is no longer served via replicas** and **(2) decommissioning, deleting, or destroying a replica/copy dataset that no longer has a valid purpose**. Both require governing **permissions, topology, synchronization lag, derived copies, backups, retention, evidence, and recovery**.

This lesson belongs to the **Data deletion** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. The learning scope covers **designing data classification and minimization policies**, from inventory and sensitivity labeling to defining processing purposes and sharing boundaries, combined with **masking, collection minimization, retention, data deletion, and protecting logs, copies, and test data throughout the entire lifecycle**. Delete replica applies those principles wherever a record easily **multiplies across regions, services, and environments**, continuing to exist after the source has changed.

> **Core point:** **"Deleted on primary" does not automatically prove "unreadable from replicas"; "deleted read replica" does not automatically prove its backups, exports, logs, or copied snapshots vanished.** You must define deletion scope, enforcement points, anti-resurrection controls, and sufficient evidence to report outcomes.

**Learning objectives:** Distinguish replicas from backups, snapshots, caches, mirrors, and application copies; understand physical/logical/synchronous/asynchronous replication; design safe per-record/field deletion and replica-instance deletion; manage tombstones, outboxes, CDC, acknowledgments, lag, quorum/failover, legal holds, and restore reconciliation; protect data lineage and logs; implement policies, SQL models, Java/Spring Boot, and assumption-breaking tests; and establish verifiable closure criteria for deletion requests.

**Note:** Diagrams and SQL/Java/YAML examples are **architectural patterns**, not ready-to-run production deletion commands. Instance deletion features, topology, replication semantics, automatic copies, backups/PITR, permissions, and SLAs depend on the technology/provider in use. Do not infer legal deadlines or mandatory deletion rights from a technical example; apply approved regulations and policies in your real context.

## 1. Two Distinct Meanings of Delete Replica

| Task | True Target | Common Implementation | What Must Be Verified |
| --- | --- | --- | --- |
| **Propagate record deletion** | One person/record/field across active serving replicas. | Delete or restrict at the system of record; emit safe changes to replicas and consumers. | No remaining read path serves old data; events/lag handled. |
| **Delete a replica resource** | A read replica, materialized copy, dataset clone, mirror, or unused instance. | Drain traffic and replication, detach dependencies, execute authorized control-plane delete. | No running endpoints/copies remain; backups/snapshots have clear status. |
| **Delete a derived copy** | Warehouse table, search document, cache entry, export artifact. | Delete/invalidate per target system semantics based on lineage. | Not recreated by old jobs/queues; no old version still served. |
| **Backup disposition** | Snapshots/PITR/recovery images holding old data. | Govern retention, expiry, isolated restores, provider-aware cleanup. | Valid recoverability unbroken; reconciliation runs after restore. |

**A single replica instance can contain millions of profiles belonging to many people.** Never delete an entire instance just because one person requested deletion of one record; conversely, deleting one row is not how you retire a database replica whose mission has ended.

### Baseline Example

A retail system has a PostgreSQL primary, a read replica for reporting, CDC to a warehouse, and a search index. Customer A is approved for deletion of their delivery contact phone after purpose ends, while Customer A's invoices/transactions must still follow a separate retention schedule.

- **Primary:** modifies or removes exact fields/records per policy, without deleting invoices arbitrarily.
- **Read replica:** ensures the change/deletion replays and readers no longer see the old contact.
- **CDC/warehouse/search:** consumers must apply the same decision by identity/version, without keeping raw copies out of purpose.
- **Old backups:** may still hold pre-deletion state within the recovery window; must reapply deletion state on restore.
- **Unused reporting replica:** after review, the replica resource itself may be retired, though this does not count as deleting all backups/exports.

## 2. Distinguishing Replicas, Replication, Backups, Snapshots, Caches, and Exports

| Component | Purpose | Relationship to Source | Key Deletion Rules |
| --- | --- | --- | --- |
| **Physical read replica** | Availability, read scaling, DR. | Replays physical/log changes from primary per engine. | Writes/deletes on primary generally replay; do not assume standbys can be patched directly. |
| **Logical replica/subscriber** | Selective tables/change streams, data integration. | Applies insert/update/delete per publication/consumer config. | DELETE may be unpublished, fail to apply, or miss key matches. |
| **Synchronous replica** | Confirms per configured sync threshold. | Waits for one or more acknowledgment levels. | "Synchronous commit" does not automatically mean every downstream copy deleted and blocked reads. |
| **Asynchronous replica** | Performance and availability, remote regions. | Has lag and may disconnect. | Measure replay lag, apply read fences, or block stale reads on sensitive deletes. |
| **Read-only reporting copy** | Dashboards/analytics. | May rely on ETL/ELT rather than native replication. | May not auto-receive row deletes; needs data contracts and separate delete propagation. |
| **Cache** | Latency reduction. | TTL and version/key invalidation. | Long TTLs can keep serving stale data even after DB delete. |
| **Search index/OCR/vector store** | Search, retrieval, analytics. | Derived from source via pipelines. | Must delete documents/chunks/indexes and block replay; embeddings are not automatically anonymous. |
| **Backup/snapshot/PITR log** | Historical/point-in-time recovery. | Independent historical data per recovery policy. | Does not receive real-time DELETEs; cannot auto-prune individual records in immutable snapshots. |
| **Export artifact** | Sharing or task-specific processing. | Materialized data snapshot with recipients. | Link expiry differs from object deletion; downloaded files differ from stored copies. |
| **Development/test clone** | Testing/bug reproduction. | Often a one-time detached production copy. | Does not auto-receive changes/deletes; prefer synthetic data, or enforce TTL and cleanup on exceptions. |

**Replication is not a backup:** replicas can immediately propagate erroneous deletions or corruption; backups are built to restore past state. **Backups are not replicas:** a backup does not serve production reads unless restored/mounted into a serving environment. Proper classification dictates deletion methods, retention, and recoverability.

## 3. Threat Model and Data Protection Objectives

A delete replica plan should start with the risks:

- Readers on primary no longer see PII, yet the **BI replica still returns the old copy**.
- Prolonged **replica lag** after deletion opens a window serving restricted info.
- A CDC consumer ignores delete events because it only handles `INSERT`/`UPDATE`.
- Search index keeps snippets or embeddings even though the source record was removed.
- Recipients hold **CSV exports**, partner replica DBs, or offline files that never receive delete commands.
- A **DR failover** promotes a standby with stale state or broader permissions.
- Restoring a snapshot recreates deleted records and the app serves them immediately.
- A production-cloned test database lacks replication and never receives tombstones.
- An operator mistakenly deletes a **DR replica instance**, breaking RPO/RTO and corrupting topology.
- A service account holds account-wide cloud replica delete permissions, risking availability if automation misfires.

### Questions That Must Be Answered

1. **What data?** Which record types/fields/categories/labels—any personal data or secrets?
2. **Why is it stored?** Which purposes remain active, which retention triggers apply, are there holds?
3. **Which replicas?** Primary, physical standby, logical subscriber, read pool, analytics, caches, search, DR, test?
4. **Who actually has access?** DB roles, IAM, KMS, APIs, BI, partners, and service accounts?
5. **What is the deletion path?** CDC/WAL, tombstone events, deletion APIs, TTL/cache invalidation, resource deletion?
6. **What is the latency?** When does each copy stop returning stale data; what about failover/partitions?
7. **What about historical copies?** Until when are backups/snapshots/logs kept, and how must restores reconcile?
8. **What is the evidence?** Verification scope and unobservable items must be recorded truthfully.

**Safety boundary:** Never guarantee "instant deletion across all replicas" if the system includes async consumers, offline clients, or immutable backups. Designs must separate **source commit, propagation, enforcement, verification, and residual risk**.

## 4. Data Inventory and Map of Places Needing Deletion

A deletion request cannot reliably finish with `DELETE FROM customers WHERE id = ...` alone if data flows through multiple pipelines.

| Metadata | Why Needed |
| --- | --- |
| `source_asset_ref` / `record_type` | Identifies original record and retention policy; prevents deleting required documents by mistake. |
| `tenant_ref` / `stable_subject_ref` | Binds exact domain and subject/record; prevents cross-tenant deletion. |
| `field_id/data_category` | Deletes exact sensitive fields rather than defaulting to full-record deletion. |
| `purpose_ref` | Determines what may remain retained and usable. |
| `replica_asset_ref` / `replica_type` | Distinguishes physical, logical, warehouse, search, backup, and clone copies. |
| `owner_ref` / `processing_role` | Who decides, who executes, who can verify. |
| `lineage_edge` | Source → consumer relationships and derived copies. |
| `replication_cursor` / `schema_version` | Tracks changes, replays, keys, and consumer state. |
| `classification/label` | Access rights and priority when PII/secrets exist. |
| `retention_ref` / `hold_ref` | Bounds disposition and recovery. |
| `last_seen/accessibility` | Is the replica online, offline, stale, exposed, or retired? |
| `verification_method` | Appropriate synthetic/metadata/cursor/provider status checks. |

**References themselves can be personal data or sensitive metadata**, so data maps and deletion ledgers need dedicated ACLs/retention. Never store plaintext names/addresses/phones in deletion jobs merely to identify records.

## 5. Source-of-Truth Architecture and Deletion Propagation

```mermaid
flowchart TD
    REQ["Authenticated delete/restrict request"] --> GOV["Data owner + retention/hold policy"]
    GOV --> PLAN["Scoped deletion plan: tenant/record/field/version"]
    PLAN --> SRC["Primary / system of record"]
    SRC --> O[("Transactional outbox / CDC log")]
    SRC --> PHY[("Physical replica: WAL/replay")]
    O --> LOG["Logical replica / subscriber"]
    O --> DW[("Warehouse / feature copy")]
    O --> IDX[("Search index / OCR / vector")]
    O --> CACHE["Cache invalidation"]
    PLAN --> ART["Export / non-prod / partner workflow"]
    LOG --> ACK[("Ack and reconciliation ledger")]
    DW --> ACK
    IDX --> ACK
    CACHE --> ACK
    PHY --> ACK
    ART --> ACK
    ACK --> VERIFY["Check serving restrictions + scope"]
    VERIFY --> CLOSE["Verified / partial / pending evidence"]
    SRC --> BACKUP[("Backup + PITR retention / DR")]
    BACKUP --> RESTORE["Restore requires deletion/restriction replay"]
```

**Meaning of the branches:**

- **Primary** issues the source write decision with version/preconditions.
- **Physical replicas** typically replay changes from primary per DB mechanics; they do not necessarily consume outbox events via a message broker.
- **Logical/derived copies** have distinct consumers and mappings and must handle deletes/tombstones accurately.
- **Backups** hold history under separate retention, requiring safeguards against serving old state upon restore.
- **Verification** must check **servability via read paths**, not merely mark a queue consumed.

An event bus alone does not replace database consistency, encryption, entitlements, and retention governance.

## 6. Distinguishing Logical Deletion, Physical Deletion, Masking, and Crypto-Erasure

| Method | Result at Source | Value for Replicas | Limitations |
| --- | --- | --- | --- |
| **Logical/soft delete** | Marks `deleted_at`/`status`; raw data may remain. | Can block reads if all readers filter and state replicates. | Not physical erasure; bypassed queries/backups/copies can see data. |
| **Hard delete** | Removes row/logical entry from serving table. | Replication may transmit DELETE; historical storage/WAL/backups may remain. | Does not guarantee secure overwrite of all bytes or independent downstream purge. |
| **Field redaction/nulling** | Removes unneeded contact/PII only, keeping transaction record. | UPDATE/field tombstone must propagate and be applied by consumers. | Old columns in warehouse/exports may remain; nulling can alter business semantics. |
| **Masking/projection** | Restricts values returned to callers. | Protects access while deletion/restriction processes. | Does not remove ciphertext/plaintext in storage. |
| **Access restriction** | Blocks serving for purposes/actions no longer valid. | Prevents stale reads even before async cleanup completes. | Does not replace final retention/disposition. |
| **Crypto-erasure** | Destroys decryption capability via approved key destruction. | Can protect multiple ciphertexts sharing that key. | Must assess key copies, scope, backups/holds; destroying shared keys breaks valid data. |
| **Delete replica resource** | Retires/deletes a copy instance/dataset. | Scoped to whole replica, not a single record. | Does not prove old snapshots, exports, and physical media were cleaned. |

### Setting Precise Objectives

Instead of a vague demand to "delete customer everywhere," specify:

> For `SHIPPING_CONTACT` of verified `customer_ref` in tenant T, after the approved retention trigger and with no active holds: stop serving old values on primary/APIs/read replicas/search/warehouse/caches within controlled scope; handle derived artifacts per schedule and authority; backups follow controlled recovery retention and must replay the deletion ledger before serving on restore; retain minimal evidence of verified state.

**Do not apply that objective mechanically to invoices or payment records governed by different retention/obligations.**

## 7. Retention, Legal Holds, and Data Minimization Before Deleting

A multi-purpose profile typically spans multiple data categories:

| Illustrative Data Category | Purpose | Action When Purpose Ends |
| --- | --- | --- |
| `shipping_contact` | Delivery and delivery contact. | Minimize/delete contact fields and copies when approved. |
| `invoice_record` | Transaction documentation. | Retain per applicable policy/obligations; do not delete merely because contact expired. |
| `support_note` | Ticket resolution. | Review sensitive content; delete/redact or restrict per ticket lifecycle. |
| `debug_trace` | Operations, diagnostics. | Avoid raw PII upfront; use separate log retention and post-trigger cleanup. |
| `daily_sales_aggregate` | Revenue reporting. | May retain aggregates while purpose holds; evaluate small groups/re-identification. |
| `export_artifact` | Task-specific reporting/sharing. | Revoke access, clean up files once unneeded, separate from source retention. |
| `backup_recovery_point` | Disaster recovery / PITR. | Retain/delete per recovery policy; restore gate with deletion state. |

**Do not assume one fixed duration in days/months is valid everywhere.** Retention needs an owner, trigger, data category, record linkage, and applicable obligations/holds.

### Decision Order

1. Verify the disposition request/trigger and **exact subject/record/tenant**.
2. Cross-check purpose, record type, legal/contractual obligations, and holds.
3. Identify **parts eligible for deletion** vs. parts retained with restricted use.
4. Enumerate sources and replicas/copies/partners from the data map.
5. Choose suitable per-target deletion methods alongside recoverability checks.
6. Restrict read paths promptly when required, prior to async physical cleanup finishing.
7. Execute with version guards, verify, and report statuses/residual scope.

**A DLP finding or deletion request does not grant arbitrary deletion authority.** Separate decision verification from technical execution.

## 8. Physical Replication: Replay Mechanics and Implications for DELETE

In **physical streaming replication**, standbys typically apply physical log/block changes streamed from primary and **do not accept direct independent table writes**. A `DELETE` or `UPDATE` on primary appears on a physical standby once **replay reaches the corresponding log position**.

Key facts:

- A `COMMIT` on primary does not prove **every async standby** has replayed it and stopped serving old copies.
- Synchronous replication offers various acknowledgment modes and may wait on a subset of standbys, **not by default all replicas or downstream systems**.
- Lagging/offline standbys may **not yet have received the delete**, though disconnecting them per policy stops them from serving.
- Read routing / load balancers might direct requests to a standby that has not replayed yet.
- During failover, confirm whether the **new primary already contains the deletion transaction** and check other replicas' states.
- Replication lag is typically tracked via **WAL/log positions, replay timestamps, and apply cursors**; checking "green connection" alone is insufficient.

### Read-After-Delete Barriers

For sensitive data, a **read fence** may be required:

1. After committing deletion, capture a provider-supported **commit/replay marker**.
2. A read replica may serve scoped queries only once **replay passes that marker**.
3. If not yet caught up, **route to the updated source or deny/wait per approved SLA**, instead of returning stale sensitive fields.
4. Across failovers, re-evaluate membership/markers and lineage; never trust a stale session marker detached from current topology.
5. For consumers lacking read fences, apply **central access restrictions** so no path returns raw values while waiting.

**Do not treat `SELECT COUNT(*) = 0` on one replica as proof all backups and copies are gone**; it verifies only one view/state at one point in time.

## 9. Logical Replication: DELETE Can Be Dropped While UPDATE Keeps Running

**Logical replication** can select specific tables, operations, and column sets per publication/connector. A destination might process inserts/updates while **ignoring deletes**, or lack a matching key to identify rows on the subscriber.

Common causes:

- Publication/connector omits or filters out `DELETE`.
- Consumer code maps only `INSERT`/`UPDATE`, ignoring `DELETE`.
- Destination uses a different index key than source and fails to match the row to delete.
- Replication slot/consumer lag, network partitions, or offsets committed before applying.
- Messages carry tombstones, yet compaction/consumer semantics behave unexpectedly.
- Schema changes alter field IDs or tenant mappings.
- Permission/transaction failures get swallowed and reported as successes.
- An old backfill job **upserts a deleted row back** after the subscriber applied the tombstone.

### Replication Identity and Durable Keys

Destinations should have a **stable key** identifying records—often tenant + immutable record ID in multi-tenant systems. If the source lacks a suitable primary key, some engines require configuring **replica identity**; in PostgreSQL, using `REPLICA IDENTITY FULL` in applicable scenarios can emit extensive old-row data into logical replication streams, increasing exposure risk and volume. Never enable `FULL` as a quick default fix without reviewing data minimization and replication needs.

**Architectural recommendation:** Maintain durable primary keys, data contracts for `DELETE`/`RESTRICT`, decoder/consumer tests, and state reconciliation; never rely solely on a "replication enabled" flag.

## 10. Tombstones, Delete Events, and Anti-Resurrection

A **tombstone** is a state record indicating an entity/field must no longer be served, typically carrying **IDs, versions/sequences, and action types** instead of PII payloads. Tombstones let independent consumers **know what to delete/invalidate** even when they can no longer read the vanished source row.

Example message:

```json
{
  "event_type": "PERSONAL_FIELD_DELETION",
  "event_version": 2,
  "event_ref": "evt_demo_delete_042",
  "tenant_ref": "tenant_demo",
  "record_ref": "customer_demo_027",
  "field_ids": ["delivery_phone", "delivery_address"],
  "source_version": 153,
  "effective_action": "REMOVE_OR_RESTRICT",
  "purpose_ref": "FULFILLMENT_RETENTION_COMPLETE",
  "issued_at": "2026-11-30T11:00:00Z"
}
```

**This is an illustrative schema**; real implementations must distinguish which fields are `DELETE` vs. `RESTRICT`, retention/hold decisions, and schema validation. Record refs remain personally linkable, so events also require **encryption/ACLs/retention and consumer purposes**.

### Version-Aware Principles

- An upsert event at version 152 arriving **after** deletion version 153 **must not resurrect** old values.
- A duplicate tombstone at version 153 should be **idempotent**.
- Events whose tenant/record mismatches trusted sources are **rejected**, never deleting unrelated data.
- Consumers must persist a **high-water mark / last applied version** or equivalent per-record state.
- If prior restores/backfills must be supported, consult a **deletion ledger** or authoritative restriction service before serving.
- Tombstones may need to outlive any replay/backfill source still capable of emitting old data. **Overly short TTLs** permit data resurrection.
- Tombstone TTLs must not be picked arbitrarily by log cleanup; align them with **event retention/replay horizons, offline consumers, and policy**.

### Tombstones Do Not Replace Deleting Old Copies

If a consumer processes a `DELETE` while retaining raw payloads in `dead_letter_queue`, S3 staging, snapshots, or search caches, copy disposition is unfinished. Tombstones control state; **cleanup and verification** must follow for every downstream asset.

## 11. Transactional Outbox and Dual-Write Failures

If the primary deletes a record and separately sends a `DELETE` event to a message broker, the following can happen:

1. DB `DELETE` commits successfully.
2. Process crashes before publishing the event.
3. Primary lacks the record, while warehouse/search still hold old copies.

Conversely, publishing before DB commit followed by a transaction rollback can cause consumers to delete still-valid data.

### Transactional Outbox

Persist **the source change and outbound event** in the same database transaction (where supported), then have a worker/CDC read the outbox and publish **at least once** to **idempotent** consumers. This closes the "delete committed, event lost" gap, yet **does not guarantee consumers processed correctly**, since downstream failures, lag, or schema mismatches can still occur.

```mermaid
sequenceDiagram
    participant API as Authorized deletion API
    participant DB as Primary + outbox transaction
    participant P as Outbox publisher
    participant BUS as Event transport
    participant C as Consumer/replica
    participant LED as Acknowledgement ledger

    API->>DB: Commit scoped removal + outbox event
    DB-->>API: Commit + source version
    P->>DB: Read unpublished outbox entries
    P->>BUS: Publish deletion event (retry possible)
    BUS->>C: Deliver event (duplicates/late possible)
    C->>C: Compare version; remove/invalidate
    C->>LED: Ack applied version + outcome
    LED-->>API: Reconciliation state
```

**Never equate `source committed` with `downstream verified`.** Run separate reconciliation jobs and collect per-replica-type evidence.

## 12. Multi-Replica Deletion Request State Machine

A deletion workflow should store minimal state while still distinguishing each phase:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VALIDATING
    VALIDATING --> REJECTED: invalid scope/authority
    VALIDATING --> ON_HOLD: retention/hold review
    VALIDATING --> APPROVED: permitted scoped disposition
    ON_HOLD --> VALIDATING: authorized release/review
    APPROVED --> SOURCE_APPLYING
    SOURCE_APPLYING --> SOURCE_APPLIED
    SOURCE_APPLIED --> PROPAGATING
    PROPAGATING --> PARTIAL: timeout/lag/failed consumer
    PARTIAL --> PROPAGATING: retry/reconcile
    PROPAGATING --> VERIFYING
    VERIFYING --> PARTIAL: stale read/copy found
    VERIFYING --> VERIFIED: all required checks pass
    VERIFIED --> CLOSED
    REJECTED --> [*]
    CLOSED --> [*]
```

**Do not collapse every system onto a boolean `is_deleted` flag.** For instance, `SOURCE_APPLIED` means primary was processed; `PARTIAL` reflects unapplied consumers; `VERIFIED` is accurate only when all **in-scope checkpoints have passed required checks**, with full disclosure of historical or external copies that cannot be erased/observed immediately.

Cases requiring only **use restriction** without physical deletion need a distinct state (`RESTRICTED`), rather than mixing with `HARD_DELETED` or reporting "deleted."

## 13. Deletion Ledger: Minimal Trace for Reconciliation and Anti-Resurrection

A **deletion ledger** records **disposition decisions and applied states**, not a mirror of user profiles. It is essential when dealing with multiple consumers, old backups, and asynchronous events.

| Logical Field | Purpose | Control |
| --- | --- | --- |
| `deletion_ref` | Immutable workflow and idempotency ID. | Opaque, embeds no PII. |
| `tenant_ref`, `subject_ref`/`record_ref` | Identifies target; prevents cross-tenant action. | Trusted identity, access controls on ledger itself. |
| `field_ids`/`disposition_scope` | Which fields vs. whole record, or restriction? | Allowlist and data classification. |
| `record_type`/`purpose_ref` | Disposition basis; separates invoices from contacts. | Never taken from self-declared request values. |
| `decision_ref`/`policy_version` | Proves approval/holds were evaluated. | Separate retention, appropriate immutable audit. |
| `source_version`/`commit_marker` | Source mutation point. | Used to block replays and verify. |
| `replica_target_ref` | Which targets must receive disposition. | Inventory with owner, source type, and state. |
| `ack_version`/`ack_outcome` | Which version consumer applied, and whether verified. | Do not trust `ACK_SENT` as `ACK_VERIFIED`. |
| `restore_reconcile_state` | Backup/DR must reapply disposition on restore. | Separated from raw backup metadata. |
| `created_at`/`last_verified_at` | SLA and evidence freshness. | Explicit UTC/timezone. |
| `residual_risk`/`exception_ref` | Copies within retention or outside control. | Accountable owner and valid reason. |

**Ledgers are personally linkable processing data.** Do not store raw PII, full-record JSON, full export paths with customer details, or secrets. Separate read/write access on the ledger; metadata retention needs its own purpose and basis, never indefinite by default.

### Two Distinct Truths to Keep Separate

- **Authoritative decision:** which records/fields must be deleted or restricted, and at which version.
- **Observed state:** which replicas/consumers reported applying it, and which points have evidence that old data cannot be served.

A consumer returning `ACK_APPLIED` is insufficient while **another query path** still shows the data, search caches keep snippets, or replicas serve old snapshots.

## 14. PostgreSQL Model: Deletion Requests, Targets, and Outbox

Conceptual schema storing deletion state without sensitive payloads:

```sql
-- PostgreSQL: educational sample; requires real migrations, permissions, RLS, and audit.
CREATE TABLE deletion_requests (
    deletion_ref UUID PRIMARY KEY,
    tenant_ref TEXT NOT NULL,
    subject_ref TEXT NOT NULL,
    record_ref TEXT NOT NULL,
    record_type TEXT NOT NULL,
    scope_ref TEXT NOT NULL,
    decision_ref TEXT NOT NULL,
    decision_policy_version BIGINT NOT NULL,
    expected_source_version BIGINT NOT NULL,
    disposition TEXT NOT NULL CHECK (
        disposition IN ('FIELD_REMOVE','RECORD_DELETE','RESTRICT_USE')
    ),
    state TEXT NOT NULL CHECK (
        state IN ('REQUESTED','VALIDATING','ON_HOLD','APPROVED',
                  'SOURCE_APPLYING','SOURCE_APPLIED','PROPAGATING',
                  'PARTIAL','VERIFYING','VERIFIED','CLOSED','REJECTED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE deletion_targets (
    deletion_ref UUID NOT NULL REFERENCES deletion_requests(deletion_ref),
    target_ref TEXT NOT NULL,
    target_type TEXT NOT NULL,
    required_for_serving BOOLEAN NOT NULL DEFAULT TRUE,
    apply_status TEXT NOT NULL CHECK (
        apply_status IN ('PENDING','APPLYING','APPLIED','FAILED',
                         'NOT_APPLICABLE','RESTRICTED','UNOBSERVABLE')
    ),
    source_version_seen BIGINT,
    last_ack_at TIMESTAMPTZ,
    verified_at TIMESTAMPTZ,
    PRIMARY KEY (deletion_ref, target_ref)
);

CREATE TABLE deletion_outbox (
    event_ref UUID PRIMARY KEY,
    deletion_ref UUID NOT NULL REFERENCES deletion_requests(deletion_ref),
    source_version BIGINT NOT NULL,
    event_kind TEXT NOT NULL,
    published_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX deletion_targets_pending_idx
    ON deletion_targets (apply_status, last_ack_at);
```

**Schema limitations:**

1. `scope_ref` must point to a **frozen field/tenant/action structure per decision version**, not mutable scope editable by clients post-approval.
2. `expected_source_version` must be enforced via **optimistic concurrency / transaction predicates** to prevent deleting modified records.
3. `deletion_targets` does not yet carry a direct tenant key; real designs need constraints/authorization blocking cross-tenant joins.
4. `deletion_outbox` must be written **in the same transaction as the source mutation** to avoid dual-write issues; requires unique operation/version guards and policy-driven outbox cleanup.
5. Does not yet cover hold releases, provider actions, audit integrity, notifications, error taxonomy, or backup/DR ledgers.
6. Database metadata cannot represent **every file downloaded at partners**; `UNOBSERVABLE` must be reported truthfully.
7. Because state changes frequently, **transition validation** is needed so no worker directly sets `VERIFIED` without checks.

This schema only clarifies required information. **Do not copy verbatim into a production database** lacking tenancy, roles, encryption, retries/acks, and reconciliation.

## 15. Source Deletion Transaction: Exact Scope and Avoiding Races

For transactional sources, deletion operations should enforce:

- **Verified subject/tenant/record identity**, never relying solely on email or user-supplied IDs.
- **Decision ref + policy version** approved by the data owner/authority.
- **Expected row version** to prevent stale jobs from overwriting newer updates.
- **Record type and field allowlist** so invoices are not deleted when only contacts expire.
- **Atomic source change + outbox write** when sharing a DB transaction.
- **Minimal audit** and classified errors without logging raw fields.
- **Retry/idempotency rules** when workers recover from timeouts.
- **Delete fences** or immediate API restrictions while downstream cleanup is still running.

### Illustrative SQL Pseudocode

```sql
-- Assumes deletion request was validated at the business layer.
-- Bind :verified_tenant, :record_ref, :expected_version, :event_ref,
-- :deletion_ref, :next_version from trusted sources.
BEGIN;

UPDATE shipment_contacts
SET
    delivery_phone = NULL,
    delivery_address = NULL,
    record_version = :next_version,
    updated_at = now()
WHERE tenant_ref = :verified_tenant
  AND record_ref = :record_ref
  AND record_version = :expected_version;

-- Application MUST verify exactly one row was modified above
-- before writing outbox and COMMIT; if 0 rows, ROLLBACK/re-evaluate.

INSERT INTO deletion_outbox (
    event_ref, deletion_ref, source_version, event_kind
) VALUES (
    :event_ref, :deletion_ref, :next_version, 'FIELD_REMOVED'
);

COMMIT;
```

**Do not run illustrations as automated scripts:** affected-row checks, rollbacks/commits, and concurrency must be properly implemented with your driver/framework; on 0 rows or schema mismatch, never commit a fake event.

### Delete vs. Null Semantics

`NULL` can mean "unknown," "not provided," or "deleted." If the application must distinguish them, use a **restricted status/tombstone** in metadata rather than keeping raw PII as proof. If the source data model forbids nulls, run a domain model migration with the data owner rather than forcing deletion via fake sentinel values consumers might misinterpret.

## 16. Managing Acknowledgments: Receiving an Event Differs from Successful Application

A consumer can send acks at multiple stages:

| Ack Level | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| `RECEIVED` | Broker/consumer received event. | Storage mutation not yet applied. |
| `VALIDATED` | Schema, source, version, and scope valid. | Document/row not yet deleted. |
| `APPLIED` | Target system reports mutation succeeded. | Caches/alternate read paths may be stale. |
| `QUERY_VERIFIED` | Read paths checked per policy and snapshot/version. | Backups/partners/offline copies may remain. |
| `CONTINUOUS_GUARD_ACTIVE` | Fence/permissions block stale data serving. | Not equivalent to physical erasure. |
| `IRRELEVANT_WITH_REASON` | Target held no matching data per lineage/decision. | Requires evidence and owner; never silently skip errors. |
| `UNOBSERVABLE` | Cannot verify recipient or system lacks telemetry. | Must not be marked clean. |

**Never set `VERIFIED` simply when a broker offset commits.** Offsets may commit before the database sink finishes writing; design acknowledgment order and retries per consumer.

### Quorum and Scope

A replication quorum confirms enough replicas for commit or availability. However, **quorums for database operations are not quorums for declaring deletion across all required copies**. If a deletion plan requires 5 target systems, acks from 3 do not permit saying all 5 deleted. Separate two metrics:

- **Operational consistency target:** nodes/acks needed for system availability per SLA.
- **Deletion coverage target:** set of targets in the data map that must process or hold approved exceptions.

## 17. Lag, Unavailable Consumers, and Fail-Secure Strategies

Suppose a contact is deleted on primary at T0, while a read replica in another region lags by 90 seconds. Meanwhile, an API routes `GET /customer/contact` to that replica.

### Protection Options

| Strategy | Pros | Trade-Offs |
| --- | --- | --- |
| **Read routing to updated primary** | Serves fresh results immediately if primary updated. | Adds load; must ensure no stale caches. |
| **Replica replay fence** | Permits reads only after replica replays past commit marker. | May add latency or cause waits/timeouts. |
| **Central restriction/deny** | Blocks disclosure while deletion is unverified. | Can temporarily reduce availability of features needing that data. |
| **Force session/cache invalidation** | Reduces stale data in intermediate layers. | Must cover all caches and TTLs; cannot recall downloaded files. |
| **Quarantine unavailable replica** | Stops lagging/partitioned replicas from serving sensitive reads. | Reduces capacity and affects routing. |
| **Eventual cleanup with explicit pending** | Allows async processing with full tracking. | Appropriate only if read paths are protected during the wait. |

**Never return old data in a response and think logging `deletion pending` in audit suffices.** If policy demands stopping field disclosure, enforcement must block stale serving. Conversely, avoid locking down the entire system unnecessarily when **omitting the field or routing to the right endpoint** works.

### Long-Offline Consumers

When a subscriber reconnects, it may receive a burst of old events. If tombstones were compacted/expired or backfills bypass the ledger, data can resurrect. Therefore, on-reconnect must **reconcile authoritative deletion state** against local records rather than assuming replaying event logs suffices.

## 18. Reordered, Duplicate, and Late Events in CDC/Streaming

Asynchronous systems can deliver events as:

- **Duplicate:** same `DELETE` twice.
- **Out of order:** `UPSERT v150` arrives after `DELETE v153`.
- **Partition out of order:** events for one record cross different topics/shards.
- **Delayed:** pre-deletion event arrives very late.
- **Replay:** consumer restarts from an older offset.
- **Backfill:** snapshot job reloads a full dataset from historical sources.
- **Schema drift:** v2 event alters field paths and consumer fails to parse tombstones.
- **Reparent/failover:** new primary emits different sequences or cursors.

### Design Rules

1. Use **per-record monotonic versions/sequences** or a trusted ordering mechanism from the source system.
2. Compare **tenant + record + field/domain + version**, not raw event timestamps subject to clock skew.
3. On applying `DELETE`, retain a **minimum deletion version** or equivalent sufficient to block old `UPSERT`s.
4. Duplicate events must be **idempotent**; never cause side effects like deleting newer data.
5. Events missing metadata or mismatched in scope go to **quarantine/review**, never guessed and deleted by matching keys.
6. Clearly define when a **legitimate new record version can recreate data** after a new decision/record; never assume all future upserts are banned forever.
7. Upon recovering from backups, **reconcile the ledger** before enabling consumers/serving.
8. Where versioning cannot establish causality, fix the protocol/source-of-truth rather than patching with unreliable `last_updated_at` timestamps.

**Never rely solely on wall-clock event times** when multiple producers may have unsynchronized clocks. Real systems require domain-consistent ordering/key semantics.

## 19. Java/Spring Boot: Consumer Applying Tombstones with Version Checks

The example below is **architectural pseudocode**, not a ready-to-run Spring component. It illustrates a sink/consumer deleting only older tenant-matched copies and recording acknowledgments after storage transactions succeed.

```java
DeletionAck applyDeletionEvent(
        VerifiedDeletionEvent event, ScopedConsumerIdentity identity) {

    if (!event.signatureAndSchemaValid()
            || !identity.canConsume(event.tenantRef(), event.targetRef())) {
        return DeletionAck.rejected("INVALID_EVENT_OR_SCOPE");
    }

    // Reference the trusted deletion authority; do not trust raw client events.
    DeletionDecision decision = deletionAuthority.loadDecision(
        event.deletionRef(), event.tenantRef(), event.recordRef()
    );

    if (decision == null || !decision.isApprovedFor(
            event.fieldIds(), event.sourceVersion())) {
        return DeletionAck.needsReview("MISSING_TRUSTED_DECISION");
    }

    // This operation must be transactionally atomic in the sink's state model.
    return sinkTransaction.execute(() -> {
        ConsumerRecordState state = sinkRepository.loadForUpdate(
            event.tenantRef(), event.recordRef()
        );

        // A newer unrelated field update must NOT suppress this deletion.
        // This watermark is scoped to the fields/record being removed.
        if (state != null
                && state.deletedScopeWatermark(decision.dispositionScope())
                        >= event.sourceVersion()) {
            return DeletionAck.idempotent(
                event.sourceVersion(), "ALREADY_APPLIED_OR_NEWER"
            );
        }

        // Remove only the approved fields or record; keep valid retained data.
        sinkRepository.applyScopedDisposition(
            event.tenantRef(),
            event.recordRef(),
            decision.dispositionScope(),
            event.sourceVersion()
        );

        sinkRepository.recordDeletedScopeWatermark(
            event.tenantRef(), event.recordRef(),
            decision.dispositionScope(), event.sourceVersion()
        );

        // Persist ack/outbox within the sink transaction where possible.
        sinkAckOutbox.recordApplied(
            event.deletionRef(), event.targetRef(), event.sourceVersion()
        );
        return DeletionAck.applied(event.sourceVersion());
    });
}
```

**Do not overlook these constraints:**

- `VerifiedDeletionEvent` must be authenticated from the broker/connector with consumer ACLs, source authenticity, and anti-replay/scope-mixing guards.
- `deletionAuthority` must not return raw PII; only decisions, versions, allowed field IDs, and purpose/hold statuses.
- `deletedScopeWatermark` state must be **persisted durably even after row deletion**; otherwise old `UPSERT`s could recreate the record once state disappears. This watermark applies strictly to the deleted scope, not as a shared `lastAppliedVersion` for all fields.
- For field-level deletions, **record and field versions** must be designed consistently; a new update to an unrelated field **must not cause the system to skip an active deletion decision**. If a sensitive field is validly recreated on new grounds, it needs a new policy/version and authority rather than resurrecting from old events.
- `sinkTransaction` must genuinely wrap both the mutation and checkpoint/ack outbox within the same atomic boundary where possible, not a fake transaction.
- Broker offsets advance only per delivery/ack guarantees, not whenever a method returns `APPLIED`.
- `APPLIED` does not guarantee caches, index replicas, or exports are clear; read-path verification is needed.
- If source version is below current state alongside purpose/record ID conflicts, triage rather than deleting via an unauthenticated "latest wins" rule.
- Never serialize raw customer entities in logs, DLQs, or exceptions.

## 20. Deletion API and Source Request Idempotency

A deletion-request API may accept **references**, yet should never let callers override policy with `force=true`.

```http
POST /v1/data-deletion-requests
Authorization: Bearer <scoped-token>
Content-Type: application/json

{
  "subject_ref": "subject_demo_91",
  "record_type": "SHIPPING_CONTACT",
  "requested_action": "REMOVE_AFTER_RETENTION_REVIEW",
  "purpose_ref": "FULFILLMENT_COMPLETE",
  "idempotency_ref": "request_demo_58"
}
```

**The example illustrates data contracts only**, not a production endpoint. The server must:

- Verify identity, valid subject/representative, tenant, and request type.
- Check **record ownership**, authority, purpose, retention/holds; never trust client-asserted `purpose_ref` as approved.
- Route requests through review when required rather than promising immediate erasure on HTTP 202.
- Generate `deletion_ref` and server-determined scope/version; never accept raw SQL/table paths from clients.
- Enforce idempotency scoped by requester/tenant/request so two similar requests do not cross-delete.
- Return truthful statuses: `ACCEPTED`/`VALIDATING` does not mean `SOURCE_APPLIED` or `VERIFIED`.
- Provide an authorized status-polling endpoint that does not disclose others' records merely from knowing `deletion_ref`.

### Difference Between Retrying a Request and a Valid Re-Request

A retry with the same idempotency key and a different payload must be **rejected or reviewed**, never silently changing scope. A new request after the record changed must be re-evaluated and receive a new version/decision, never using old approvals to delete newer out-of-scope data.

## 21. Search Indexes, Caches, Materialized Views, and Vector Stores

Derived copies generally **do not vanish automatically** just because the primary DB ran a SQL `DELETE`.

| Target | What Must Be Handled | Residual Risk |
| --- | --- | --- |
| **Redis/application cache** | Invalidate keys by tenant/record/field; block refill from stale reads. | Long TTLs, key aliases, object serialization. |
| **CDN/object cache** | Invalidate/purge per provider and check URLs/versions. | Edge TTLs, offline clients, bearer URLs. |
| **Full-text search** | Delete doc/token index and snippets; reindex exact version. | Search result caches and index refresh lag. |
| **OCR/preview** | Remove derived text/thumbnails/previews per document lineage. | Source deleted while previews stay public. |
| **Vector/embedding store** | Delete vectors/chunks and association refs; review backups. | Embeddings can reveal content; not automatically anonymous. |
| **Materialized view** | Refresh/incremental update with proper DELETE semantics. | View serves stale results when refresh fails. |
| **Data warehouse** | Row/field delete or transform/aggregate rebuild. | Raw landing zones, historical partitions, and exports. |
| **Feature store** | Delete entity features keyed by exact identity/version. | Offline training datasets and model artifacts need separate review. |

**Maintain source-to-derived lineage** sufficient to pinpoint which records/fields generated which documents/chunks/index entries; knowing only a filename or generic hash leads to over- or under-deletion. After deletion, verify **query paths**, read permissions, and tenant filters.

### Preventing "Cache Refill from Old Replicas"

Dangerous sequence:

1. Primary deletes contact.
2. Cache entry is invalidated.
3. API reads from a lagging read replica.
4. API writes the old contact back into cache with a fresh TTL.

The solution is a **read fence/restriction during propagation**, or routing to an updated marker source; one-shot cache invalidation does not break this loop.

## 22. Replicas in Analytics, CDC, DLQ, and Non-Production

An analytics consumer may retain **more data than originally intended** because it subscribed to full rows. After deletion:

- Warehouse sinks must apply `DELETE` or rebuild projections within scope.
- Raw landing zones/ETL staging must be managed separately, not just the final table.
- CDC retention and DLQs may retain old payloads; minimize raw content at source and manage per policy.
- Newly registered consumers must receive **current deletion state** before running historical backfills.
- Offline training/test artifacts may require dedicated workflows: restrict, recreate synthetically, owner-governed cleanup.
- BI dashboards have separate caches/extracts and different export rights than sources.
- Data contracts should declare **field allowlists**, purposes, retention, and delete propagation capability.
- If source is deleted while warehouse aggregates stay, assess re-identifiability and purpose; never assume every aggregate must be deleted or every aggregate is harmless.

### Backfills Are a Deletion Boundary

Do not let a `snapshot_to_warehouse` job read from an old snapshot and upsert pre-deletion data. Before publishing, it must:

1. Identify source snapshot/version and processing purpose.
2. Read the authoritative deletion/restriction state.
3. Filter/tombstone records/fields no longer servable.
4. Ensure write versions do not override newer deletions via wrong timestamps.
5. Check output allowlists and synthetic markers before opening to consumers.

## 23. Deleting an Entire Replica Resource: Preconditions

**Retiring an unneeded read replica or database copy** is an infrastructure decommissioning task, distinct from deleting a row.

### Pre-Deletion Checklist

1. **Owner and purpose:** Who created the replica, why, and does it still serve reporting/DR/availability?
2. **Topology:** Which primary does it follow; are there child replicas, replication slots, listeners, DNS, or load balancers?
3. **Traffic:** Which apps, BI tools, or connectors read from it? Are alternate routes or approved cutovers ready?
4. **Failover/DR:** Is the replica part of HA strategy, RPO/RTO, or mandatory DR placement?
5. **Dependencies:** Backup agents, monitoring, alerting, read pools, CDC subscriptions, jobs, and pipelines.
6. **Data classification:** Does it hold Restricted/PII data; what keys/IAM/access logging exist?
7. **Retention/holds:** Must the replica resource or its snapshots be kept for obligations or investigations?
8. **Recovery:** Which recovery points must remain per policy, and how did restore drills perform?
9. **Permissions:** Who holds `DELETE_REPLICA`? Are JIT, separation of duties, and change approvals enforced?
10. **Identity/version guard:** Exact cluster, environment, region, and resource ID/version—never an ambiguous name like `prod-replica`.
11. **Cost:** Realistic savings estimates, accounting for remaining billed backups/snapshots/egress.
12. **Verification:** Post-delete, verify provider inventory, DNS/routes, snapshot artifacts, grants, and billing.

### Biggest Risk: Deleting a DR Standby by Mistake

A runbook saying "no queries in 7 days → delete read replica" can wipe out a **cold standby used only during disasters**. Review **recovery roles, RPO/RTO, and failover tests** before judging a copy redundant. Never assume "zero traffic" equals "zero purpose."

## 24. Control-Plane Replica Instance Deletion Workflow

```mermaid
flowchart TD
    A["Inventory: replica resource + owner"] --> B["Dependency and DR impact review"]
    B --> C{"Still needed / hold / recovery obligation?"}
    C -- "Yes" --> KEEP["Keep with scoped access + review date"]
    C -- "Unknown" --> REVIEW["Escalate; do not delete"]
    C -- "No" --> D["Approve exact resource/region/version"]
    D --> E["Drain clients / move traffic / stop writers"]
    E --> F["Detach replication/child dependencies per provider"]
    F --> G["Revoke access + check snapshots/key dependencies"]
    G --> H["Delete via authorized control plane"]
    H --> I["Verify no active replica/endpoints/child copies"]
    I --> J["Track retained backups, residual data and costs"]
    J --> K["Close change with evidence and owner"]
```

**Execution order varies by engine/provider:** some require no detach, some forbid deletion while children/replication slots remain, and some retain automated backups or final snapshots. Always use a **staging-tested runbook**, read provider-specific API semantics for your actual deployment, enforce preconditions/idempotency, and never assume "delete API 200" means immediate physical data erasure.

### Deleting a Replica Does Not Delete the Primary

A primary's read replica can be terminated while the primary keeps serving, yet you must verify **replication topology and failover settings**; never issue `DROP DATABASE` or `DELETE PRIMARY` when only a follower instance is targeted.

## 25. Differences Between Replica Drop, Failover, Switchover, and Scale-In

| Action | Purpose | What Must Be Checked |
| --- | --- | --- |
| **Drop/delete follower** | Remove an unneeded replica. | Ownership, traffic, children, backups, DR capacity. |
| **Planned switchover** | Controlled primary swap. | Replication state, application endpoints, transaction continuity. |
| **Unplanned failover** | Promote standby when primary fails. | Last applied deletion marker, possible lag/loss, access/retention controls. |
| **Scale-in read pool** | Reduce replica count to save cost. | Read latency, SLAs, load balancers, and HA impact. |
| **Regional evacuation** | Move/destroy copies in retired region. | Residency, keys, replication, retained snapshots, routing. |
| **Delete data on all replicas** | Ensure a data scope stops being served. | Transactions/propagation/consumers; does not necessarily drop instances. |

**Failover does not guarantee deletion.** When a standby is promoted, it may lack recent transactions from the old primary depending on architecture and failure mode. Run **read gates/deletion ledger reconciliation** before returning sensitive data.

## 26. Backups and PITR: Historical Copies Persist Conditionally

**Point-in-time recovery (PITR)** can restore state from prior to a deletion request. Backups/snapshots carry separate retention and typically **do not apply real-time deletes** to immutable images.

### Task Classification

| Task | Principle |
| --- | --- |
| **Source delete** | Process record/field at serving source per decision. |
| **Replica catch-up** | Replay/cursors/consumers apply source changes and read restrictions. |
| **Backup retention** | Keep/delete per DR, policy, and obligations without arbitrarily breaking chains. |
| **Snapshot lifecycle cleanup** | Prune per dependencies and provider policy; verify remaining copies. |
| **Restore to isolation** | Recover into a boundary closed to public serving. |
| **Restore reconciliation** | Apply deletions/restrictions/permission changes post-recovery-point. |
| **Historical data access** | Only principals/workloads with purpose, review, and rights may read restored copies. |

### When Can Deletion Be Declared?

You cannot claim "no bytes remain anywhere" simply because the source `DELETE` committed. You can make a scoped statement:

> Verified that the record/field is no longer served on primary, two read replicas, and the in-scope search index; warehouse is reconciling; recovery snapshots remain retained under controlled recovery policy and require deletion reconciliation prior to serving.

This phrasing is **truthful, verifiable**, and operationally sound.

## 27. Restore Reconciliation: Preventing Deleted Records from Resurrecting

Suppose at **D0** a snapshot is captured, at **D1** a contact is validly deleted on primary and read replicas, and at **D2** an incident forces DR to restore snapshot D0. If APIs open immediately once the DB reports `healthy`, the contact from D0 can **be served again**, even though the D1 request had been confirmed complete.

### Restore Protection Runbook

1. **Restore into an isolated environment:** keep public/client paths closed, with restricted credentials and key scopes.
2. **Verify the recovery point:** snapshot/backup ID, timezone, log position, region, schema, data classification.
3. **Load the authoritative deletion/restriction ledger**—protected, versioned, and trusted independently of the old snapshot.
4. **Reconcile all post-recovery-point decisions:** deletions, processing restrictions, label changes, role revocations, and relevant purpose changes.
5. **Apply dispositions** across restored primary/replicas/consumer targets matching exact records/fields and holds.
6. **Block old replays** from upserting raw data via CDC/ETL/queues or offline clients.
7. **Invalidate search/caches/indexes** and derived copies restored from old state.
8. **Test with synthetic deleted records** and verify authorized/unauthorized read paths.
9. **Open serving conditionally** after deletion/permission gates pass, with owner approval.
10. **Record verification and residual risks**; do not promise out-of-policy erasure of backup history.

### Recovery Diagram

```mermaid
flowchart TD
    S["Old snapshot / PITR point"] --> ISO["Restore isolated, serving disabled"]
    LED[("Authoritative deletion/restriction ledger")] --> GATE["Replay decisions after recovery point"]
    ISO --> GATE
    GATE --> CDC["Reconcile CDC / downstream versions"]
    CDC --> IDX["Rebuild or invalidate index/cache"]
    IDX --> CHECK["Synthetic tests + permission/field verification"]
    CHECK --> DEC{"Serving controls verified?"}
    DEC -- "No" --> HOLD["Keep access blocked; investigate"]
    HOLD --> GATE
    DEC -- "Yes" --> READY["Authorized controlled cutover"]
```

**Critical weakness:** If the deletion ledger itself gets restored back to D0, D1's decisions disappear. Ensure durability, backups, IAM, and traceability of **authoritative deletion state** independently or via full recovery mechanics—never keep it solely inside a table that gets rolled back without a plan.

## 28. Encryption Keys and Crypto-Erasure for Replicas

If replica data is encrypted, keys may be scoped per **tenant, record, field, data domain, or entire system**. Deleting ciphertext and destroying keys are two distinct actions.

| Action | Meaning | Risk |
| --- | --- | --- |
| Delete ciphertext field at source | Source serving path loses value. | Old snapshots, backups, and search exports may still keep copies. |
| Propagate ciphertext deletion | Related targets update or delete the same field. | Consumer/replica lag or lack of DELETE support. |
| Revoke decrypt permission | Principal loses key/service access. | Key still exists; other principals may still decrypt. |
| Disable KEK/key | Blocks certain operations per provider semantics. | May be reversible; not equivalent to destruction. |
| Destroy per-record DEK | Can support crypto-erasure if all key copies/material are handled. | Must verify wrapped DEK copies, escrow, DR, and legal holds. |
| Destroy shared KEK | Impacts every record encrypted under that key domain. | Can destroy invoices and valid data; never destroy arbitrarily for one person. |
| Delete database replica instance | Removes storage/access resource for a copy via control plane. | Does not guarantee snapshots/key backups vanished. |

**Do not claim "deleting a key always deletes one exact profile"** if multiple records share the DEK/KEK or key copies remain. Key lifecycles require review with data owners, encryption/key owners, DR, and retention authorities.

### Field-Level Encryption Does Not Replace Delete Propagation

An encrypted `delivery_phone` still needs **retention, purpose, and revocation/deletion semantics**. If a warehouse holds decrypt permissions or stored plaintext prior to source encryption, destroying ciphertext in a replica DB does not resolve the warehouse copy.

## 29. Separating Replica Deletion Permissions from Personal Data Deletion Permissions

Two permission sets must not be merged:

| Permission | Target | Who Should Hold It in Principle |
| --- | --- | --- |
| `REQUEST_PERSONAL_DATA_DELETION` | Requests for authorized data subjects. | Authenticated subject/representative or retention scheduler. |
| `APPROVE_DISPOSITION` | Scope and legal/hold/purpose review. | Authorized data owner/authority. |
| `APPLY_SCOPED_SOURCE_DELETE` | Specific fields/records. | Deletion-processing workload following decision. |
| `PUBLISH_DELETE_EVENT` | Outbox/CDC. | Trusted connector/publisher; no bulk raw data access needed. |
| `APPLY_REPLICA_TOMBSTONE` | Targets by tenant/record/version. | Consumer identity strictly within scope. |
| `VERIFY_DELETION` | Read/path metadata/synthetic tests. | Reviewer with sufficient rights; no default full DB export. |
| `DELETE_REPLICA_RESOURCE` | Entire DB replica/storage copy. | Cloud/DB operator with JIT + change approval/SoD. |
| `DELETE_SNAPSHOT_OR_KEY` | Recovery assets and key material. | Separate authority and guards; never granted automatically from DSAR workflows. |

**A customer data deletion request does not grant `DROP REPLICA INSTANCE`.** Conversely, a cloud operator authorized to delete a read replica does not decide whether a customer profile must be hard-deleted or retained.

### Mandatory Guards

- Verified tenant/resource/region/environment.
- Owner-approved scope and version, never taken from client input.
- Separation of Duties for high-impact or irrecoverable actions.
- Short-TTL JIT for admin actions.
- Conditional checks preventing deletion of primaries or required DR standbys.
- Provider action refs, audit metadata, and post-checks on effective resource state.
- Never hardcode key admin or DB root credentials in automation.

## 30. Monitoring Replica Lag and Signs of Deletion Drift

A dashboard showing only `replica_status=green` is insufficient to prove delete propagation succeeded. Measure:

- **Replay/apply lag** by replica, operation, and criticality.
- **Oldest pending deletion** where targets remain `PENDING`/`FAILED`.
- **Deletion version gap** between source and consumers per record/partition where telemetry allows.
- **Tombstone processing errors** and retry/DLQ backlogs.
- **Resurrection detections** after backfills, restores, or failovers.
- **Unowned replicas** and consumers missing from the current data inventory.
- **Dangling replication slots/streams** left after removing replicas.
- **Stale reads** from APIs/search/caches despite source deletion.
- **Snapshot/backup retention mismatches** against approved plans.
- **Non-production copies** outliving exception windows.
- **Cross-region IAM drift** exposing replicas more broadly than sources.
- **Deletion ledger accessibility** and checksum/integrity after recovery.

### Observing PostgreSQL Replication (Example Only)

```sql
-- Run on primary with appropriate monitoring permissions.
-- Metrics reflect state at query time and actual topology.
SELECT
    application_name,
    client_addr,
    state,
    sync_state,
    sent_lsn,
    write_lsn,
    flush_lsn,
    replay_lsn,
    replay_lag
FROM pg_stat_replication;
```

**Important:** Supported columns/stats and their interpretation depend on version/configuration; `replay_lag` or LSN positions **do not automatically prove a specific deletion transaction applied to every target**, especially with logical replication or other downstream systems. Proving a delete replayed requires a reliable **commit marker**, mapping to the target, and checks on the corresponding read paths.

### Measuring Quality Accurately

If a scan job sees no records due to permission denied or a temporarily offline replica, status must be **UNKNOWN/UNVERIFIED**, never concluding data was deleted. Avoid queries reading raw PII solely for KPIs when metadata, synthetic counts, versions, or role-scoped tests suffice.

## 31. Reconciliation Jobs: Periodic Verification Instead of Blindly Trusting Acks

Event-driven deletion offers good speed, yet never replaces reconciliation. A periodic job can:

1. Read **active deletion decisions** from the authorized ledger.
2. List required targets per the **current data map/lineage version**.
3. Compare `source_version` with `target_ack_version` or equivalent proof.
4. Check whether APIs/DBs/search/caches still have **any path serving restricted data**.
5. Detect new consumers/copies missing from older deletion target lists.
6. Mark `STALE_ACK`, `PARTIAL`, `UNOBSERVABLE`, or `VERIFIED` per target.
7. Run idempotent retries or open incidents when SLOs breach.
8. Reconcile **backfill/replay windows** and tombstone retention.
9. Record minimal audit metadata without building a raw PII table for checking.
10. After failover/restore, run reconciliation **before opening consumers** when protection goals require it.

### Reconciliation Using Synthetic Data

Rather than placing a real person into tests, create `customer_demo_027` with a fake contact marker in an authorized environment and verify the timeline:

- Primary commits deletion version 153.
- Read replica A replayed past the marker.
- Search document and cache keys for the synthetic record are deleted.
- Warehouse does not serve the field after upserts/backfills.
- Restoring an old snapshot does not bring the record back after reconciliation.

**Do not treat synthetic pass results as proof every production record was deleted**, though they verify **mechanisms and serving channels**. Production verification can combine target acknowledgments, metadata, and risk-based authorized spot checks.

## 32. Policy-as-Code for Delete Replica

This YAML example is a **design policy**, not self-executing on PostgreSQL, clouds, or queues:

```yaml
replica_deletion_policy:
  id: commerce_contact_deletion_v4
  status: APPROVED
  owner: data_governance_team
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  trigger:
    record_type: SHIPPING_CONTACT
    purpose: FULFILLMENT_RETIRED
    require:
      - verified_subject_scope
      - approved_retention_decision
      - no_applicable_hold_for_field
      - source_version_check

  disposition:
    type: FIELD_REMOVE
    fields:
      - delivery_phone
      - delivery_address
    preserve_record_types:
      - INVOICE_RECORD
    source_commit:
      require_atomic_outbox: true

  replication:
    targets_from: approved_data_lineage_registry
    physical_read_replicas:
      require_replay_fence_for_sensitive_reads: true
    logical_subscribers:
      require_versioned_tombstone: true
      require_applied_ack: true
    derived_copies:
      - search_index
      - approved_warehouse
      - application_cache
      - export_artifacts
    allow_stale_sensitive_read: false
    unobserved_target: MARK_PARTIAL_AND_ESCALATE
    late_event_strategy: RECONCILE_WITH_DELETION_LEDGER

  backup_and_restore:
    retention_policy_ref: approved_dr_schedule
    do_not_prune_chain_without_dr_review: true
    restore_isolation: REQUIRED
    reconcile_before_serving: true

  resource_decommission:
    delete_replica_instance_as_part_of_record_delete: false
    required_review:
      - infrastructure_owner
      - dr_owner
      - data_owner
    require_exact_resource_and_region: true
    verify_snapshots_and_child_replicas: true

  audit:
    store_raw_pii: false
    evidence_ref_only: true
    retention_ref: deletion_audit_schedule
```

**Do not accept client-sent YAML as authority.** Every `tenant_ref`, record ID, field set, target, and exception must come from trusted sources and approved policies. `preserve_record_types` is only a review reminder: a single field can belong to multiple obligations and requires real-system mapping analysis.

### Separating Data Deletion Policy from Replica Infrastructure Deletion

Never apply the same automated rule:

```text
WHEN data_subject_requests_delete(customer)
    => DELETE_REPLICA_INSTANCE
```

Because an instance holds many subjects' data and serves availability. Better:

```text
DATA_DELETE:
  verify scope + retention/hold
  change primary + publish/delete fence
  reconcile all required replicas/copies

REPLICA_DECOMMISSION:
  verify no remaining purpose/dependency/DR obligation
  drain traffic + approved control-plane delete
  verify resource, endpoints, backups and residual copies
```

## 33. SLOs and KPIs: Measure Real Deletion, Not Just DELETE Counts

| Metric | Purpose | Pitfall to Avoid |
| --- | --- | --- |
| `source_disposition_latency` | Time from valid decision to source mutation. | Do not measure from `REQUESTED` if unapproved. |
| `read_replica_replay_lag` | Replay/catch-up delay. | Does not mean all consumers deleted. |
| `target_ack_coverage` | Targets applied/verified over total required. | Do not drop offline targets from denominator silently. |
| `oldest_pending_delete_age` | Longest-waiting request. | Do not hide `PARTIAL` behind retry statuses. |
| `stale_sensitive_read_attempts` | Reads hitting replicas before passing fence. | Blocked reads still need root-cause routing review. |
| `resurrection_events` | Deleted records reappearing via backfill/restore. | Distinguish valid upserts creating new records. |
| `tombstone_replay_conflicts` | Out-of-order/duplicate/missing keys. | Do not auto-delete new data on conflict. |
| `unknown_replica_count` | Copies lacking owner/purpose/lineage. | Count dropping because connector lost access is not improvement. |
| `undecommissioned_copy_age` | Copies past purpose still running. | Verify DR/cold standbys before deleting. |
| `derived_copy_cleanup_coverage` | Indexes/caches/warehouse/exports handled. | Source zero rows does not prove copies. |
| `restore_gate_failures` | Deleted data appearing prior to serving gate. | All tests must use synthetic data, never serve real PII to test. |
| `replica_delete_change_success` | Decommissions matching exact scope/version. | API success does not mean backups/snapshots gone. |
| `backup_retention_exceptions` | Copies kept outside normal schedule/holds. | Do not break recovery chains arbitrarily. |
| `deletion_audit_privacy_findings` | Logs/ledgers free of new PII copies. | Never log raw values just to compute KPIs. |
| `overprivileged_replication_accounts` | Overly broad service identities. | "Read-only" can still dump entire datasets. |

### Interpreting Charts Accurately

More delete requests on a given day does not necessarily mean a bad system; it could be a planned retention sweep. A dashboard showing `100% ACK` remains suspect if consumers only ack `RECEIVED`, skip search caches, or ignore backups. Display **scope, ack semantics, freshness, and unverified counts**.

## 34. Incident Handling: When Deletes Fail to Propagate or Data Reappears

An incident may be detected via:

- API returning old contacts after primary removed them.
- CDC consumer ignoring tombstones, leaving records in the warehouse.
- Replica failover promoting a standby missing the deletion commit.
- An old snapshot restored straight into production.
- Nightly exports regenerating raw rows.
- An operator accidentally deleting a DR replica.
- Deletion ledger mismatching tenant/key and deleting another tenant's data.
- Scanner lacking permissions reporting clean on unreadable replicas.

### Two-Track Incident Response

| Incident | Containment | Investigation / Root Cause |
| --- | --- | --- |
| **Stale read with PII** | Block route/field, route reads to updated source, invalidate caches. | Replay lag, pool routing, TTL, and ack semantics. |
| **Warehouse resurrection** | Pause consumer/exports, apply authoritative delete fence. | Out-of-order events, backfills, tombstone expiry. |
| **Wrong-tenant delete** | Pause automation, preserve minimal audit, assess impact. | Identity mapping, tenant predicates, permission/version guards. |
| **DR replica accidentally deleted** | Activate availability/DR incident runbook. | Resource ID, approvals, topology, recoverability. |
| **Backup restore resurrection** | Keep serving closed, isolate environment. | Recovery-point marker, ledger durability, reconciliation. |
| **Partner copy still held** | Revoke shared grants, use contractual/communication channels. | Recipient evidence, deletion limits, and follow-up. |
| **Crypto key destroyed wrongly** | Isolate change, initiate authorized key/DR recovery. | Shared key scope, approvals, and recoverability. |

**Distinguish data-protection incidents from availability incidents:** deleting the wrong read replica primarily hurts availability; recovering from an old replica can cause **both availability and privacy/data-deletion regressions**. Never try to "fix" it by restoring real data into unauthorized staging.

## 35. Negative Tests: Verifying Deletion Along Every Path

Use **synthetic data** and fake principals/tenants with clear permissions. Real customers are never needed to prove vulnerabilities.

| Test Case | Scenario | Mandatory Outcome |
| --- | --- | --- |
| Primary delete, async replica lag | Post-delete read hits lagging standby. | Does not return old field; read fence/route/restrict applies. |
| Synchronous quorum partial | Only some replicas ack replay. | Does not conclude all downstream deleted. |
| Physical replica offline | Replica missed replay, later reconnects. | Catches up/verifies before serving; never assumes clean. |
| Logical publisher ignores DELETE | Upserts flow while deletes are dropped. | Reconciliation detects and remediates. |
| Missing replica identity | Consumer cannot match exact row. | Fails/reviews; does not ack applied. |
| Duplicate tombstone | Same delete event sent repeatedly. | Idempotent; never deletes newer versions. |
| Old upsert after delete | `v152` arrives after `delete v153`. | Does not resurrect contact. |
| Cross-tenant tombstone | Tenant A event targets Tenant B row. | Denied, safely audited. |
| CDC key/schema changed | Consumer fails to parse key version. | Quarantined/upgraded, never silently skipped. |
| Consumer ack before write | Offset commits before DB sink updates. | Reconciliation detects stale data. |
| DLQ raw payload | Failed message carries synthetic phone marker. | No out-of-policy raw PII in DLQ. |
| Tombstone expired too early | Old snapshot replays after expiry. | Authoritative ledger blocks resurrection. |
| Backfill from old snapshot | Full reload writes deleted records back. | Filtered/guarded by deletion state. |
| Search snippet survives | Index doc deleted while cached snippet remains. | Query/cache paths checked. |
| Redis refill from stale replica | Cache invalidated then repopulated with old data. | Read fence blocks refill. |
| Warehouse raw landing | Final table clean, staging keeps fields. | `PARTIAL` status; cleanup scoped. |
| Vector chunks | Source doc deleted, embeddings stay in store. | Derived entries deleted/restricted; refs verified. |
| Backup old record | D0 backup holds record deleted at D1. | Not served prior to restore reconciliation. |
| Failover behind deletion | Promoted standby lacks last transaction. | Restrict reads and reconcile ledger. |
| Same tenant wrong record | Requester deletes unowned record. | Denied/reviewed; no data leaked. |
| Hold active | Contact under scoped hold. | No hard delete prior to review. |
| Mixed record types | Invoice and contact share order. | Only in-scope fields/copies deleted. |
| Stale approval | Deletion scope changed post-approval. | Version mismatch blocks. |
| Lost outbox publish | DB commits but event unemitted. | Outbox retries; event not lost. |
| Two concurrent requests | Duplicate delete retry and record update. | Idempotency / optimistic version guards. |
| Decommission wrong region | Identical resource name in other region. | Exact resource/region guard. |
| Decommission DR standby | Zero-traffic replica provides HA. | DR impact review blocks deletion. |
| Child replication dependency | Replica has cascading children. | Dependent assets preserved; safe teardown. |
| Automated final snapshot | Provider keeps snapshot upon instance delete. | Report backup residual; do not claim gone everywhere. |
| IAM privilege drift | Deletion worker holds `DELETE_ALL_DB`. | Caught by least-privilege/JIT review. |
| Shared KMS key | Destroying key breaks retained invoices. | High-impact destruction rejected. |
| Unknown external copy | Recipient downloaded file without telemetry. | `UNKNOWN`/`OUT_OF_CONTROL`, owner follow-up. |
| Scanner access denied | Scanner cannot read replica. | `UNVERIFIED`, not `ZERO_MATCH_CLEAN`. |
| Audit payload leak | Ledger/log holds raw synthetic PII. | Test fails; metadata-only logging enforced. |
| Retry status false success | DELETE API returns 200 while target active. | Not `VERIFIED` until effective state checked. |

### Invariants

```text
A. Deletion decisions are authoritative, scoped and versioned.
B. Primary commit does not imply every replica has applied deletion.
C. No stale replica may disclose restricted field after enforcement gate.
D. Out-of-order or duplicate events never resurrect older sensitive data.
E. Consumer acknowledgement is not equivalent to read-path verification.
F. Record deletion never implies deleting the whole replica resource.
G. Dropping a replica cannot be mistaken for removing all retained copies.
H. Backup/PITR requirements and holds govern historical copy disposition.
I. Restored systems reconcile post-snapshot deletions before serving.
J. Deletion metadata, events and evidence avoid unnecessary raw PII.
K. A pending/unknown target is not reported as verified clean.
L. Shared encryption keys are not destroyed to delete one record without review.
M. Every residual replica/copy has owner, purpose, retention and next action.
```

## 36. Testability and DR Drills

**Unit tests** verify state machines, scope/tenant validation, version comparisons, and field allowlists.

**Integration tests** run primary + simulated replicas/consumers, injecting lag, duplicate/out-of-order messages, dropped connections, and backfills. Use synthetic markers and verify read paths, not just event handler return values.

**End-to-end tests** cover APIs, read routing, warehouses, indexes, caches, exports, logging, and IAM permissions.

**Restore drills** recover snapshots containing synthetic records deleted after the snapshot, verifying barriers and ledger reapplication prior to serving.

**Chaos tests** simulate failovers, AZ/region loss, KMS/provider unavailability, offline consumers, replication slot backlogs, and CDC schema changes. Never run destructive experiments in production without proper runbooks, environments, and approvals.

### Examples of Verifiable Test Criteria

- Source applied decision version 153.
- All required online replicas hold the corresponding applied marker or are quarantined from sensitive reads.
- API cannot return the contact marker to summary-role callers even under replica lag.
- Search/warehouse/cache return no old data on in-scope queries.
- Recovery snapshot predating version 153 is restored to sandbox, ledger applied, and tests pass **before** opening serving.
- Under network partition, workflow status is `PARTIAL` with owner/escalation rather than auto-`VERIFIED`.
- Deleting one customer does not corrupt another customer's invoices or break DR capability.

## 37. Case Study: Deleting Delivery Info in a Multi-Region Retail System

**Hypothetical scenario:** A multi-tenant e-commerce platform operates a PostgreSQL primary in region A, two read replicas in regions A/B, CDC to a warehouse, a Support search index, Redis caches, and DR backups. An old reporting replica cloned from a production snapshot is being considered for removal.

The data catalog separates records: `ORDER_TRANSACTION`, `INVOICE_RECORD`, `SHIPPING_CONTACT` (phone/address), `SUPPORT_NOTE`, and `EXPORT_ARTIFACT`. Delivery contact info reached end of purpose per an approved decision, while invoices still carry separate obligations.

**Timeline on 2026-11-30 (hypothetical):**

- 08:00 UTC: contact deletion decision for `customer_demo_027` approved; no holds on those fields.
- 08:02 UTC: primary nulls exact phone/address, commits source version 153, and writes outbox.
- 08:03 UTC: read replica B disconnects and hasn't replayed; an API cache miss reads B and **refills old contact** into Redis.
- 08:04 UTC: warehouse CDC consumer ignores `DELETE` because it handles only `UPSERT`.
- 08:05 UTC: search document deleted, yet preview cache still holds a snippet.
- 08:07 UTC: a backfill job from an old snapshot **upserts the row back** in the warehouse.
- 08:10 UTC: ops considers deleting replica B to cut costs due to no observed traffic.
- 08:20 UTC: DR owner confirms B is part of the recovery topology that must be kept or replaced safely.
- Next day: restore drill mounts snapshot D0 containing phone; the system has not yet applied deletion ledger D1.

### Tasks

1. Distinguish **deleting fields across all serving replicas** from **decommissioning resource B**.
2. Identify source-of-truth, verified tenant/record keys, decision/field scope, and versions.
3. Draw the data map from primary → physical replicas, outbox/CDC → warehouse, caches/search, and backups.
4. Identify every path still able to **return the old contact** after source commit.
5. Propose read fences/routing and invalidation to stop Redis refills from B.
6. Fix consumers to handle `DELETE` and late `UPSERT`s; persist tombstones/versions.
7. Define `ACK_APPLIED`, `QUERY_VERIFIED`, and `PARTIAL` per target.
8. Analyze when B could safely be deleted without degrading RPO/RTO/HA.
9. Handle raw landing zones, previews/snippets, export artifacts, and Analytics data contracts.
10. Design a restore gate ensuring D1 deletions apply before serving snapshot D0.
11. Specify which invoice data stays vs. contact data that deletes; avoid mixing retention.
12. Define at least 10 negative tests and 5 KPIs.
13. Assign owners for external/offline copies that cannot be verified.
14. Propose how to prove producers will not regenerate raw PII in the next release.

### Guided Reference Solution

| Component | Issue | Mitigation |
| --- | --- | --- |
| Primary | Contact removed, invoice remains. | Keep decision/source version, atomic outbox, and audit metadata. |
| Replica A | May have replayed sufficiently. | Verify replay marker and read paths, not just health checks. |
| Replica B | Offline/lagging; risk of serving old contacts. | Quarantine from sensitive reads; catch up/verify before routing. |
| Redis | API refilled stale data from B after invalidation. | Delete fence, cache version, and re-invalidate after catch-up. |
| Warehouse | `DELETE` skipped; old snapshot backfilled. | Versioned tombstones + authoritative ledger; clean up raw copies. |
| Search/preview | Index deleted while snippet cache remained. | Delete/expire derived artifacts; query verification. |
| DR/backup | Old snapshot holds data per policy. | Isolated restore; reconcile post-snapshot decisions before serving. |
| Replica B decommission | B serves a DR role despite zero traffic. | Do not delete before dependency/DR review and replacement plan. |
| Audit/logs | May hold raw phones in DLQs/traces. | Metadata-only events, policy cleanup, and restricted access. |
| Analytics | Needs aggregates only, not phone/address. | Fix producer projections/data contracts to stop creating new copies. |

**Acceptance criteria:** Every serving path in scope stops returning out-of-purpose contacts even under replica lag, cache refills, backfills, or restores; invoices and DR capabilities remain protected per obligations. Unverifiable items carry explicit owners and true statuses rather than claiming "deleted everywhere."

## 38. Hands-On Exercises and Self-Check Questions

### Exercise A — Deletion Across Physical and Logical Replicas

Primary deletes a record and the physical read replica caught up with WAL, yet a logical subscriber still holds the row. Give five reasons and how to verify. **Hint:** publication/connector omits `DELETE`, keys/replica identity, consumer drops events, lag, wrong tenant mapping, backfill, and prematurely acked offsets.

### Exercise B — Retention by Record Type

`orders` contains invoice refs, shipping contacts, and support notes. Contact purpose ended, invoices carry retention obligations, and tickets are on hold. Determine disposition per field/source/copy and state which commands **must not** run.

### Exercise C — Deleting Low-Traffic Replicas

A read replica has had zero queries for 30 days. What must you check before deleting the instance? **Hint:** DR/cold standby, failover topology, cascading children, routing, backups, keys, regions, approvals, rollback, and recoverability.

### Exercise D — Replay and Idempotency

A consumer receives `UPSERT v17`, `DELETE v19`, `UPSERT v18`, and `DELETE v19` again. Which final state is valid? **Hint:** `v18` must not resurrect; duplicate `v19` is idempotent; retain deletion watermark long enough across replays/backfills.

### Exercise E — Long-Offline Consumer

A consumer loses network for 20 days while event retention is only 7 days, and a deletion occurred on day 10. Can you wait for the broker to replay all events? **Hint:** no; requires an authoritative ledger/rebaseline, blocking stale serving until reconciled.

### Exercise F — Restoring a Pre-Deletion Backup

DR restores from a snapshot predating deletion while the original source is gone. Write the sequence to retrieve the deletion ledger, apply restrictions, test, and open serving without skipping recovery obligations.

### Self-Check Questions

1. Why doesn't source commit prove async replicas applied `DELETE`?
2. Should you run `DELETE` directly on a physical standby to "fix" lag?
3. When might a logical subscriber miss a `DELETE`?
4. How do tombstones differ from soft deletes?
5. Why require source versions instead of relying solely on event timestamps?
6. Is an availability quorum proof that all copies deleted?
7. How does `ACK_RECEIVED` differ from `QUERY_VERIFIED`?
8. Why can Redis restore stale data after invalidation?
9. How do backfills from old snapshots cause resurrection?
10. How does deleting a replica instance differ from deleting a record?
11. Why can a zero-traffic cold standby still have a purpose?
12. How do backups/PITR differ from serving replicas regarding retention and deletion?
13. Should you destroy a shared KEK to delete one customer?
14. What gate does restoring D0 after deleting D1 require?
15. Why must a deletion ledger also have ACLs and retention?
16. How must an external partner file beyond direct control be reported?
17. What roles do read fences and source-of-truth play during lag?
18. How does data lineage enable accurate deletion across OCR/search/warehouses?

**Core answer:** Replica deletion means **synchronizing deletion/restriction decisions across exact records/fields**, while blocking stale reads and replays. Deleting an entire replica resource is an **approved decommissioning**, requiring topology/DR/backup reviews. Both require per-target evidence and truthful reporting of unverifiable items.

## 39. Anti-Patterns: Wrong Conclusions in Delete Replica

**"Primary deleted means deleted everywhere."** Replicas may lag, be offline, or drop deletes; derived copies and backups have separate lifecycles.

**"Tombstone sent means done."** Consumers may not have applied it, may have failed, or caches still serve old copies.

**"Broker ack means record is unreadable."** Received/offset acks differ from sink commits and read-path verification.

**"Event timestamps suffice against all replays."** Clock skew/reordering requires trusted versions/ordering.

**"We can run manual DELETEs on physical standbys."** Standbys follow primary logs; fix at the source or via replication protocol.

**"Deleting a replica instance completes the DSAR."** Many other systems hold raw data, and the replica holds many other people's data.

**"Low-traffic read replicas can just be deleted."** They may be DR standbys or upstream of child replicas.

**"Read-only replicas cannot leak."** Broad `SELECT` access can still dump data.

**"A 24-hour tombstone TTL is enough."** Replays, offline consumers, and backups have longer horizons.

**"Warehouses only store history so they're exempt from deletion."** Purposes, retention, and permissions still need review.

**"Deleting search documents also deletes previews/embeddings."** Derived copies can exist independently.

**"Cache invalidation guarantees no stale data."** Readers can refill from lagging replicas.

**"Deleting snapshots doesn't hurt backup chains."** It can break recovery dependencies or retention obligations.

**"Destroy shared keys to delete one field."** Can lose valid records and leave key copies intact.

**"Ledgers can roll back alongside the database safely."** Decisions after the snapshot can be lost.

**"Healthy replica means replay passed the delete marker."** Health does not prove a specific transaction applied.

**"If a replica can't be scanned, count it clean."** Must report unknown/unverified.

**"Logging entire rows before deletion is good auditing."** Creates a new PII store; retain only needed metadata/evidence.

**"Delete API returned 200 so mark VERIFIED."** Verify providers/read paths/downstream within scope.

**"One-time cleanup suffices even if ETL keeps running `SELECT *`."** Producers will recreate the data daily.

## 40. Delete Replica Implementation Checklist

- [ ] Distinguished **per-record/field deletion across replicas** from **decommissioning a replica resource**.
- [ ] Maintained data inventory/lineage for primary, physical/logical replicas, caches, indexes, warehouses, exports, backups, and clones.
- [ ] Verified source-of-truth, tenant/subject/record/field identities, and source versions.
- [ ] Decisions evaluate record type, purpose, retention triggers, holds, and obligations; never delete invoices because contacts expired.
- [ ] Separated request, approve, execute, verify, and infrastructure-delete permissions; JIT/SoD for admins where needed.
- [ ] Source mutation + outbox atomic or backed by equivalent recovery protocols.
- [ ] Delete/tombstone schemas include source version, stable key, scope, and consumer authentication.
- [ ] No raw PII/secrets/rows written to ledgers, outboxes, DLQs, audits, or monitoring.
- [ ] Logical replication supports/tests `DELETE`, replica identity, and row-key mappings.
- [ ] Physical replicas track replay markers/lag without assuming all standbys caught up at commit.
- [ ] Read fences/denies or routing block stale sensitive data during lag.
- [ ] Caches cannot refill from insufficiently fresh replicas.
- [ ] Offline consumers have recovery/reconciliation; tombstones do not expire before replay horizons without fallback ledgers.
- [ ] Old upserts/duplicate events neither resurrect data nor delete newer versions.
- [ ] Acks distinguish `RECEIVED`, `APPLIED`, `VERIFIED`, and `UNOBSERVABLE`.
- [ ] Target lists come from trusted data maps, not solely currently online connectors.
- [ ] Search/OCR/previews/embeddings, caches, warehouse/raw landing, exports, and test clones have proper disposition.
- [ ] CDC/DLQs/ETL do not retain out-of-purpose payloads; backfills from old snapshots apply deletion ledgers.
- [ ] APIs enforce subject/tenant/record/field/action checks without raw bypass endpoints.
- [ ] Non-prod uses synthetic data; production clones are exceptions with owners, scope, expiry, and cleanup.
- [ ] Backups/snapshots/PITR have approved recovery/retention/key dependencies.
- [ ] Restores are isolated and apply post-snapshot deletions/restrictions before serving.
- [ ] Deletion ledgers have independent durability/recovery so rollbacks do not lose decisions.
- [ ] Shared KEKs/DEKs are never destroyed for one record without blast-radius and obligation reviews.
- [ ] Before deleting replica instances, reviewed traffic, topology, children, DR/HA, cutovers, and backups.
- [ ] Control-plane deletes enforce exact resource/region/version, owner approvals, and least privilege.
- [ ] Post-decommission verified provider inventory, endpoints, replication slots, and backup/snapshot copies.
- [ ] Never report "deleted everywhere" if unverifiable external/immutable copies remain.
- [ ] Minimal audits capture decision, target, source version, status, owner, timestamp, and verification method.
- [ ] KPIs separate source commits, applied acks, read verification, and residual coverage.
- [ ] Negative tests cover lag, failover, replay, duplicates, wrong tenants, holds, backfills, and stale approvals.
- [ ] Restore drills confirm deletions do not resurrect and security contexts do not widen after failover.
- [ ] Scheduled and event-driven reconciliation runs with escalation for `PARTIAL`/`UNKNOWN`.
- [ ] Closure criteria list scope, backup limits, retained copies, owners, residual risks, and follow-up.
- [ ] Fixed root causes at collection/CDC/ETL/exports rather than merely cleaning one copy.
- [ ] Technical results do not presume specialized QA completion or legal approvals.

## 41. Summary

**Delete replica** is the problem of **preserving accurate data-handling decisions across copies and read paths**, not merely executing a `DELETE` statement or deleting a cloud instance. Even after primary removes data, read replicas can lag; logical consumers may drop tombstones; and caches, search, analytics, exports, and backups can retain stale data or recreate it from historical events/backfills/snapshots. **Blocking stale serving must be decoupled from asynchronous cleanup progress.**

A reliable design combines **classification, purpose, retention, holds, source-of-truth, data lineage, transactional outboxes, versioned deletion events, read fences, acknowledgments, reconciliation, controlled resource decommissioning, backup lifecycles, and restore gates**. Every replica/derived copy has its own owner, permissions, verification method, and status; an offline consumer or external copy can never become `VERIFIED` automatically.

**The final criterion is not "all delete commands returned success,"** but rather that **the right data was handled per authoritative decisions; read paths no longer serve out-of-purpose values; required retained data and DR capabilities remain protected; unneeded copies are verifiably removed; and unverifiable parts are truthfully recorded with an accountable owner for follow-up**.
