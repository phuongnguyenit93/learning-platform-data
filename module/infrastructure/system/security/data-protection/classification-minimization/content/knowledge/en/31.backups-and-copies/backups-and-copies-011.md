# Data Copy Reconciliation

In the **Backups and Copies** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **data copy reconciliation** is the controlled process of determining **which data copies must exist, are permitted to exist, or must be deleted under policy**, and then comparing that against **the actual copies observable and verifiable** across the system. The goal is not merely confirming that backups run, but detecting excess copies, missing copies, unowned copies, misclassifications, improper access permissions, wrong retention, or copies remaining after data deletion has been processed.

An order may reside in the primary database, read replicas, backups, snapshots, object storage, search indexes, caches, logs, data warehouses, test environments, export files, attachments, and partner systems. When a customer's valid deletion request is fulfilled, deleting a single row in the primary database **does not guarantee** that those other copies have stopped being served or have been deleted per policy. Conversely, backups or accounting records preserved under valid obligations should not be deleted simply because a reconciliation pipeline finds them “old.”

This lesson situates reconciliation across the entire lifecycle addressed by the module: **inventory, classification, labeling, C/I/A, purpose limitation, masking, collection minimization, sharing restrictions, retention, deletion, and protecting logs, backups, and test data**. It uses illustrative technical models and durations and **does not impose universal retention periods or legal conclusions** for all data; data owners and competent authorities must confirm specific obligations.

> **Principle:** Reconciliation is not “counting how many identical files exist.” It is matching **policy-desired state**, **observed state**, **copy identity/version**, **labels and obligations**, **technical evidence**, **confidence/observation boundaries**, and a **safe remediation plan**. Failing to find a copy via an under-privileged query **does not prove that the copy was deleted**.

## 1. Learning objectives

After this lesson, learners can:

1. Explain differences among **copy reconciliation**, backup integrity, restore testing, data discovery, lineage, retention review, and deletion verification.
2. Build a copy map covering **database replicas, snapshots, backups, file exports, caches, indexes, logs, BI, object versions, test data, and recipient-controlled copies**.
3. Identify **authoritative sources**, policy versions, and desired state for each record family and copy category.
4. Design a **copy inventory, copy ledger, and evidence metadata** sufficient for matching without duplicating raw payloads.
5. Distinguish **MISSING_EXPECTED, UNEXPECTED_COPY, VERSION_MISMATCH, LABEL_DRIFT, ACCESS_DRIFT, RETENTION_DRIFT, DELETION_PENDING, UNKNOWN**, and compliant states.
6. Understand limitations of **snapshots, immutable backups, object versioning, CDC lag, cache TTLs, asynchronous replication, and offline endpoints**.
7. Design reconciliation around **data identity, scope, version/lineage, timestamp, digest, location, owner, classification, and effective access**.
8. Apply **retention, legal holds, corrections, deletion tombstones**, and restore policies that prevent resurrecting validly deleted data.
9. Create a **reconciliation plan** governing destructive remediation, idempotency, retries, evidence, and human review.
10. Write **SQL, YAML policies, Java/Spring Boot, pseudocode, and Mermaid** examples describing the pipeline.
11. Design coverage, lag, drift, and restore-test metrics, security tests, and incident response playbooks.
12. Report results candidly, separating verified copies from **unobservable copies or copies held by recipients outside organizational control**.

## 2. Concepts: data copies and data copy reconciliation

A **data copy** is a representation that can exist independently or be served from another data asset—such as a record in a replica, an object snapshot, a CSV file, an index document, a cache entry, partner storage, or a restored instance. Not every representation has byte-identical contents: copies may be raw, masked, aggregated, transformed, compressed, encrypted, pseudonymous, or metadata-only.

**Data copy reconciliation** asks four questions:

- **Expected:** Under current business rules and policy, which copies must or may exist?
- **Observed:** Which copies do systems report as existing, at which versions, and under which permissions and retention?
- **Difference:** Which copies are redundant, missing, or misconfigured, and how trustworthy are the observations?
- **Action:** Who is authorized to fix, delete, restore, or restrict permissions, and how are outcomes verified?

### 2.1. Do not assume multiple copies are always wrong

Read replicas support availability; backups support recovery; records under legal hold require preservation. The question is whether each **copy has a clear purpose, owner, TTL, label, and permissions**—not simply whether more than one copy exists.

### 2.2. Not every copy looks like the original

A daily aggregate may be a derived output without raw phone numbers, yet still allow inference on small groups. An HMAC ID can still link back to personal data when the key is known. Track representation, lineage, and re-identification risk.

### 2.3. Reconciliation is a continuous process

A scan may look accurate at 09:00, while at 09:05 a new job generates an export or replication lags behind. Schedules, triggers, watermarks, and pending-state classifications are required rather than treating one snapshot as eternal truth.

## 3. Differences from backups, replication, inventory, and deletion

| Activity | Primary question | Output | Insufficient to conclude |
|---|---|---|---|
| **Backup** | Are copies available for recovery? | Backup set/snapshot | All copies follow retention |
| **Restore test** | Can data be restored and used? | Recoverability evidence | No validly deleted data remains |
| **Replication** | Is data synced elsewhere? | Replica state/lag | Replica has correct permissions/labels |
| **Discovery** | Where does data reside? | Candidate assets/copies | Complete lineage and obligations |
| **Copy inventory** | Which copies are registered? | Catalog/ledger | Registry reflects reality completely |
| **Reconciliation** | How does expected differ from observed? | Diff + evidence + action | One API success means all copies are done |
| **Deletion verification** | Were in-scope copies actually deleted/stopped from serving? | Actual per-copy outcome | All unobservable copies are deleted |
| **Retention review** | How long is there a valid basis to keep the copy? | Schedule/hold/disposition decision | Storage location alone grants retention rights |
| **DLP/content discovery** | Is there sensitive content or sharing needing control? | Findings/alerts | All copies are known or deleted |

### 3.1. Green backup jobs do not replace reconciliation

A successful backup job may sweep up an out-of-purpose raw export file or include deleted records awaiting rotation. Inventory scope, retention, restore gates, and unwanted copies still require checking.

### 3.2. Deleting the source does not erase copies automatically

Database deletes may propagate to read replicas over time, yet backup snapshots, CDC DLQs, BI extracts, or local files may still keep older versions. Reconciliation maps the scope and state at each location.

### 3.3. Reconciliation does not grant deletion authority by itself

A system detecting an excess copy must not immediately purge evidence under legal hold. Detection/diffing and destructive remediation decisions require separate authorization and controls.

## 4. Surfaces where copies exist

| Surface | Copy or representation | What to reconcile |
|---|---|---|
| Primary database | Current records and historical versions | Source version, policy, deletion state |
| Read replicas | Replicated records | LSN/watermark, lag, ACLs |
| Standby/failover | Operational recovery data | Snapshot/role/permission state |
| PITR/WAL/archive logs | Historical changes | Recovery window and retention |
| Snapshot/backup | Point-in-time dataset | Object set, immutability, restore gates |
| Object storage | Raw/derived objects, versions, replicas | Buckets, versions, tags, retention |
| Search index | Documents, highlights, OCR text | Deletion/update propagation and ACLs |
| Caches | Key-value stores, CDNs, app responses | TTLs, invalidation, stale data |
| Data warehouse/BI | Snapshots/materialized views/exports | Lineage, field profiles, copy owners |
| Events/queues | Payloads, replay logs, DLQs | TTLs, retention, consumer replay |
| Logs/APM | Raw requests/responses, traces | Logging minimization, log copies |
| Dev/test/CI | Database dumps, fixtures, screenshots | Data sanitization, access/retention |
| Endpoints | Local downloads, synced files | Device management/observability limits |
| Collaboration/email | Attachments, shared links, versions | Recipients, permissions, holds |
| AI/ML | Prompts, context, vector indexes, eval data | Provider/derivative/retention scope |
| Partners/vendors | Received payloads, downstream processing | Contracts, attestations, limits |

### 4.1. Backups can hold multiple copies of the same data

Full backups, incrementals, differentials, WAL/logs, and remote replicas recover differently. A record can be reconstructed from multiple pieces; never infer it is absent from backups just because it does not appear in a single manifest.

### 4.2. Temporary data is also a copy

Staging files, ETL spills, cached previews, error dumps, and temporary restores can contain raw data. Without owners and TTLs, they easily survive across many releases.

### 4.3. Unobservable copies must be recorded explicitly

A file downloaded onto an unmanaged laptop or forwarded to an external recipient may have no telemetry. Reconciliation should report **UNKNOWN/OUTSIDE_CONTROL**, never turning missing visibility into “no copy exists.”

## 5. Authoritative sources and sources of truth for reconciliation

No single source knows every copy. Define **authoritative sources by category of truth**:

| Category of truth | Typical authoritative source |
|---|---|
| Business state and record identity | Authoritative business/transactional system |
| Purpose and retention schedule | Data owner, approved governance registry |
| Classification/C/I/A/obligations | Approved data catalog and label registry |
| Actor/tenant/group/assignments | IAM and domain authorization service |
| Deletion/correction/hold state | Authoritative registry/workflow |
| Backup sets and restore points | Backup control plane, manifests, repository evidence |
| Object/version existence | Storage provider inventory/API with inspect rights |
| Replica lag and sync progress | Database/replication metrics and watermarks |
| Search/index copies | Index catalog and scoped verification queries |
| Exports and recipients | Export registry, download/share audits |
| External received copies | Partner contract/case, receipts/attestations |
| Actual deletion/retrieval outcomes | Provider-specific verifications and audits |

### 5.1. A registry is not reality on its own

An export registry may read `DELETE_REQUESTED` while the blob sits intact. Storage inventories can lag; checks must inspect timestamps and evidence quality.

### 5.2. Never let client input define purpose

A caller cannot pass `purpose="AUDIT"` to legitimize an out-of-scope copy. Policy resolution must draw from approved sources, verified actors, and authoritative workflows/cases.

### 5.3. Define precedence for conflicting metadata

If the catalog states Confidential while object metadata says Public, **never silently downgrade** based on bucket tags. Emit `LABEL_DRIFT` and enforce conservative permissions during review. If the deletion registry says Disposed while backups could still restore the record, maintain incomplete-disposition status at serving/restore gates.

## 6. Desired state, observed state, and reconciliation findings

**Desired state** is the policy-mandated state for a copy or copy class over a period of time. **Observed state** is what verification sources report.

| Desired | Observed | Possible finding |
|---|---|---|
| Required backup exists | Valid, verifiable backup present | IN_SYNC |
| Required backup exists | No backup seen, complete observation | MISSING_EXPECTED |
| Required backup exists | Scanner lacked permission/timed out | UNVERIFIED/UNKNOWN; do not assume lost |
| No extra exports post-expiry | File still exists without hold | UNEXPECTED_COPY / RETENTION_DRIFT |
| Copy must be deleted | Object still readable within scope | DELETION_NOT_PROPAGATED |
| Copy must be deleted | Delete API accepted, unverified | DELETION_PENDING |
| Copy permitted with Restricted label | Tagged Public with broad ACL | LABEL_DRIFT + ACCESS_DRIFT |
| Replica should match source version | LSN lagging behind | REPLICATION_LAG_WITHIN_OR_OUTSIDE_BUDGET |
| Copy must be retained on hold | Object missing | MISSING_HELD_EVIDENCE / INCIDENT |
| Copy was corrected | Downstream still holds old version | STALE_COPY |
| Copy restricted to one tenant | External group can read | ACCESS_DRIFT |
| Copy eligible for disposal | Provider WORM lock still active | RETENTION_LOCK_REVIEW |
| Recipient must confirm deletion | No response received | PENDING_EXTERNAL_CONFIRMATION |

### 6.1. Desired state can be a range or constraint

A record does not necessarily require an exact count of three copies. Policy may mandate “enough replicas to meet RPO/RTO,” “no raw exports past TTL,” or “every active copy has an owner/label/ACL.” Express constraints rather than relying solely on counts.

### 6.2. Observations have freshness

Last week's inventory scan should not certify today's copy existence. Each observation needs `observedAt`, `scanCoverage`, `connectorHealth`, `sourceVersion/watermark`, and confidence.

### 6.3. Out-of-sync is not always a violation

Async replication has a grace window. When a replica lags within the approved budget, classify it as `PENDING_CONVERGENCE`; exceeding the budget is `DRIFT` with RPO/impact escalation. Never use a fixed sleep and assume convergence.

## 7. Copy lifecycle inside reconciliation

~~~mermaid
stateDiagram-v2
    [*] --> Registered
    Registered --> Expected: policy resolved
    Expected --> Observed: discovery evidence
    Expected --> Unknown: scanner partial/unavailable
    Observed --> InSync: identity + policy + integrity match
    Observed --> Drifted: mismatch or forbidden copy
    Drifted --> Triage: assign owner and severity
    Unknown --> Triage: review coverage / retry
    Triage --> RemediationPlanned: authorized change
    RemediationPlanned --> Remediating: safe action
    Remediating --> VerificationPending: provider action applied
    VerificationPending --> InSync: reobserve + validate
    VerificationPending --> Drifted: failed/partial
    InSync --> Expected: next trigger / periodic recon
    InSync --> DispositionPending: legitimate retention expiry
    DispositionPending --> DisposedVerified: all in-scope evidence
    DispositionPending --> Held: approved scoped hold
    Held --> DispositionPending: release + reevaluate
    DisposedVerified --> [*]
~~~

### 7.1. Copy state and job state must stay separate

A reconciliation run may finish `COMPLETED_WITH_FINDINGS` while many copies remain `DRIFTED` or `PENDING_DELETE`. Never report the system clean simply because the batch job finished.

### 7.2. Never erase findings on retry

If a scanner times out and reruns, preserve historical timelines and current status per audit policy rather than wiping prior trails simply because a later query returned no match.

### 7.3. When a copy is on hold

A copy under a valid hold may sit in `Held`, yet still requires classification, access control, integrity checks, and disposal evaluation upon release. A hold is not automatically perfect technical health.

## 8. Designing the copy inventory and ledger

A ledger must describe copies, sources, versions, states, and evidence **without storing raw business payloads**.

~~~json
{
  "copyRef": "COPY-SYNTHETIC-2048",
  "sourceAssetRef": "orders",
  "sourceRecordRef": "OPAQUE-ORDER-REF",
  "sourceVersion": "record-v17",
  "copyCategory": "OBJECT_BACKUP_VERSION",
  "locationRef": "CONTROLLED-OBJECT-REF",
  "copyVersionRef": "OPAQUE-VERSION-ID",
  "parentCopyRef": "COPY-SYNTHETIC-ROOT",
  "representation": "ENCRYPTED_FULL_BACKUP",
  "classification": {
    "effectiveLabel": "CONFIDENTIAL",
    "compartment": "APPROVED_ORDER_RECOVERY",
    "labelPolicyVersion": "label-v4"
  },
  "lifecycle": {
    "purposeRef": "APPROVED_RECOVERY",
    "retentionRuleRef": "BACKUP-SCHEDULE-APPROVED",
    "holdRefs": [],
    "deletionState": "ACTIVE",
    "restoreGateRequired": true
  },
  "security": {
    "accessPolicyRef": "BACKUP-RESTRICTED-OPS",
    "keyPolicyRef": "MANAGED-BACKUP-KEY"
  },
  "observation": {
    "status": "OBSERVED",
    "observedAt": "2026-11-30T08:00:00Z",
    "connectorRef": "APPROVED-STORAGE-RECONCILER",
    "coverage": "VERSION_METADATA_VERIFIED",
    "integrityRef": "CONTROLLED-DIGEST-EVIDENCE"
  }
}
~~~

### 8.1. Logical identity vs. storage identity

A `recordRef` is a business identity. That same record can appear inside a ZIP snapshot, 20 WAL segments, a data mart aggregate, or an object version. Never treat a file-key string as the sole data identity.

### 8.2. Never use raw identifiers as registry keys

Putting phones/emails/order notes inside object keys, metric labels, or ledger queries spawns new copies. Use opaque IDs with authorized mappings; even `recordRef` requires controls because it remains linkable.

### 8.3. Record-level lineage is not always available inside backups

A full database snapshot may not index individual rows due to cost or permissions. The ledger can record dataset/partition/time scope and **recoverability**, paired with deletion tombstones and restore gates. Never claim a backup excludes a specific individual without an appropriate verification method.

### 8.4. One record can have multiple versions

Do not miscount multiple versions of one object as independent recovery copies—nor overlook noncurrent versions during deletion. Explicitly define the unit of comparison per policy.

## 9. Copy identity: versions, digests, lineage, and representations

Accurate reconciliation requires answering: do two references represent the same content, source, business meaning, or merely an accidental name match?

### 9.1. Never treat filename as sole proof

A file named `backup-orders-2026.zip` can be overwritten, moved across regions, or hold a different snapshot. Require object/version IDs, `manifestRef`, source version, creation time, storage inventory, and digests/sizes where appropriate.

### 9.2. Content hashes have limitations

Matching byte hashes suggest byte-identical content, whereas differing hashes do not prove differing business info because compression, encryption, or serialization can vary. Hashes prove neither approved purpose/retention nor deletion.

### 9.3. Encryption and deduplication

Deduplicated backup chunks may serve multiple snapshots. Deleting one backup reference does not guarantee immediate chunk erasure while other restore points still reference them. Reconcile using backup-platform lifecycle semantics and reference inventories.

### 9.4. Partial extracts

An export containing 5 fields and 100 rows cannot be byte-compared with an entire source table. Match on **scope, projection, business keys, counts/manifests, and transform version**.

### 9.5. Never treat a hashed phone number as anonymous

Hashes over small value domains can be brute-forced or linked. Subject-level copy reconciliation may require controlled matching inside a trusted zone, without emitting raw hashes into metrics or broad downstream systems.

## 10. Overall architecture of the reconciliation pipeline

~~~mermaid
flowchart TD
    A["Data inventory + authoritative source events"] --> D["Expected-state builder"]
    B["Approved classification / C-I-A / purpose"] --> D
    C["Retention, holds and deletion registry"] --> D
    E["Backup + object + DB + index inventories"] --> F["Observed-state collectors"]
    G["Export, endpoint and partner evidence"] --> F
    H["Connector health + scan coverage"] --> F
    D --> I["Identity/version/lineage matching"]
    F --> I
    I --> J["Diff engine + evidence confidence"]
    J --> K{"Match / drift / unknown?"}
    K -->|Match| L["In-sync with timestamp"]
    K -->|Drift| M["Owner triage + approved remediation plan"]
    K -->|Unknown| N["Retry / access review / coverage gap"]
    M --> O["Scoped action: restrict, refresh, delete, restore"]
    O --> P["Reobserve and verify actual outcome"]
    P --> J
    J --> Q["Minimal audit, metrics and trend"]
~~~

### 10.1. Keep raw data out of the diff engine unless necessary

Most reconciliation runs on object metadata, manifests, versions, counts, ACLs, classification tags, source event refs, and digests. Read raw fields only inside approved, tightly scoped, trusted workflows.

### 10.2. Connectors are trust boundaries

Connectors to backup vaults or third-party SaaS often hold broad visibility. Govern workload identities, mTLS/API credentials, least privilege, rate limits, telemetry, and logs. Never let reconciliation operators browse raw copies merely to count them.

### 10.3. A diff is not a disposal decision

An `UNEXPECTED_COPY` finding requires reviewing purpose, holds, retention, and copy ownership. **Automated deletion** fits only cases explicitly pre-approved by policy with safeguards and verification.

## 11. Reconciliation scope and depth

Not every system supports record-level reconciliation equally.

| Depth | What can be verified | Limitation |
|---|---|---|
| **Location-level** | Bucket/volume/table exists | Unknown individual records inside |
| **Dataset-level** | Backup set/partition/manifest | Unknown specific records |
| **Object-version-level** | Exact object versions and metadata | Unknown whether raw content is accurate |
| **Record-level** | Governed `recordRefs`/versions | High cost, privacy, and privilege footprint |
| **Field-level** | Sensitive fields/projections | Requires trusted schema/content access |
| **Recipient-level** | Sent/received files and confirmations | External copies outside control remain uncertain |
| **Restore-level** | Can restore and reapply deletions | Does not prove current state elsewhere is clean |

### 11.1. Match depth to risk

DR backups may need dataset-level integrity plus restore tests; a mis-exported credentials file demands immediate copy-level/recipient-level triage. Avoid scanning every production byte routinely without clear purpose.

### 11.2. Coverage is data too

Record scanner capabilities (supported formats, archive depth, permissions, API pagination, delta lag, time windows). If only 60% of objects were observed, never output “100% of copies in sync.”

### 11.3. Never mix sampled and full results

A sample finding zero phone numbers in a backup does not prove the entire backup holds none. Separate `sampling_scope` and `full_coverage` in reports.

## 12. Expected-state policy: required, permitted, and forbidden

Desired state is not always binary present/absent; define it by copy class.

### 12.1. Required copies

- Backup sets holding sufficient restore points under the recovery policy.
- Read replicas/failover targets matching approved topology.
- Records under active legal hold preserved within exact scope.
- Business records bound by statutory retention obligations.

### 12.2. Permitted copies

- Temporary exports with explicit TTLs and recipients.
- Short-lived caches with invalidation.
- BI aggregates post classification/inference review.
- Synthetic/test copies with zero out-of-scope production data.

### 12.3. Forbidden or expired copies

- Raw debug dumps after the diagnostic purpose ends.
- Export files outside approved recipients.
- Test databases holding unauthorized production secrets.
- Public / anyone-with-link shares to restricted records.
- Raw caches past retention.
- Search indexes serving validly deleted records.

### 12.4. Required and forbidden can coexist across tiers

An immutable backup may legitimately remain until rotation while the raw entry in a serving search index must disappear immediately. A single subject can hold different statuses across storage tiers; **restore gates** must ensure deleted records never resurface when older snapshots restore.

## 13. Classification, C/I/A, and obligation tags in reconciliation

Reconciliation must check **whether protections persist on the copy**, beyond mere byte presence.

### 13.1. Confidentiality drift

A Restricted source snapshot copied into a broad-ACL Internal bucket exists physically, yet represents critical **ACCESS_DRIFT / LABEL_DRIFT**.

### 13.2. Integrity drift

A backup file has a manifest entry yet fails checksums, misses chunks, or cannot parse schemas. The copy may fail to recover cleanly even though the object exists.

### 13.3. Availability drift

A replica violates lag budgets, a backup lacks restore points, a key is unreachable, or cold-tier retrieval breaches RTO. Stored bytes do not equal policy-compliant availability.

### 13.4. Obligation drift

Partner exports outlive retention, unreleased holds sit untagged, data copies into unapproved regions, or raw test copies outlive purpose. Classification labels alone cannot capture every obligation.

### 13.5. Source labels are never silently downgraded

If a copy lacks a label or a scanner returns no match, never default to Public. Reconcile provenance and effective labels via the approved catalog, applying conservative baselines to Unknowns.

## 14. IAM, effective ACLs, and right-place wrong-access data

A copy may have intact checksums and a valid TTL yet be overly shared.

### 14.1. Permissions to inspect

- Bucket/object IAM and access policies.
- Shared links, anonymous access, and direct grants.
- Inherited folder/group permissions.
- Nested groups and guest/external identities.
- Service-account access and API credentials.
- Active signed URLs or access tokens.
- Managed endpoint local filesystem ACLs.
- Data warehouse table/view grants.
- Restore/replay roles and break-glass scopes.

### 14.2. Viewer denial cannot verify deletion

A principal lacking read permissions receives 403/404; that does not prove deletion. Verification needs connectors privileged to inspect state **without needlessly reading raw payloads**.

### 14.3. Operational admin rights vs. data access rights

A backup operator may manage jobs/recovery without viewing every customer record. Enforce separation of duties, controlled break-glass, and scoped audits—never equating backup-admin with business-reader.

## 15. Backup set reconciliation

Backups typically span full/incremental/differential/transaction logs, metadata, encryption keys, and restore chains. Reconciliation evaluates **conditional recoverability**, not file counts alone.

### 15.1. Checkpoints

- Backup schedule vs. actual completed runs.
- Backup set ID, source snapshot/LSN, and consistency.
- Chain dependencies: full + incrementals + logs.
- Storage location, region, durability/redundancy.
- Digest/manifest/chunk references and integrity.
- Encryption key status and recoverability.
- Retention/locks, expired sets, orphaned chunks.
- Recovery scope, RPO/RTO, and restore-test evidence.
- Current deletion/hold statuses applied upon restore.

### 15.2. Backup present yet unrestorable

A full backup may exist while incremental chains broke, the KMS key was deleted, or DB schemas diverged. The proper finding may be `BACKUP_UNRESTORABLE` despite file presence.

### 15.3. Never treat backups as query pools for expired data

When backups remain solely for recovery/rotation under policy, they must not serve routine queries for records whose usage rights expired. Restore gates, ACLs, and processing restrictions are central.

### 15.4. Backup count alone delivers neither RPO nor RTO

RPO bounds acceptable data-loss windows; RTO bounds restoration duration. Verify end-to-end against approved targets; “daily backups exist” proves neither objective.

## 16. Snapshots and object versions

A single key can carry multiple versions, delete markers, noncurrent versions, replicas, and locks. Version-aware enumeration is required.

### 16.1. Delete markers do not automatically purge noncurrent versions

On many object stores, deleting a key writes only a delete marker hiding it from default listings while older versions persist. Reconcile using version-aware inventories/APIs with sufficient permissions.

### 16.2. Snapshot references and deduplicated chunks

Multiple restore points often share blocks/chunks. Deleting one snapshot reference does not prove bytes containing a record vanished if other snapshots still reference them. Rely on backup-platform lifecycle semantics and verification.

### 16.3. WORM / Object Lock

Immutability may be legally/security-required for records or backups while blocking deletion. Desired state should explicitly note retention/hold scope, authority, and release reviews. Never bypass locks merely to make dashboards turn green.

### 16.4. Cross-environment snapshot restores

A production snapshot restored into staging/testing falls outside original production inventories. Reconciliation must track restore/clone events alongside sanitization, TTL, and access policies.

## 17. Read replicas, CDC, message queues, and eventual consistency

Instant table-to-table comparisons trigger false positives under asynchronous replication.

### 17.1. Replication watermarks

Record source commit version/LSN, replica applied watermark, `observedAt`, and approved lag budget. A mismatch within budget is `PENDING_CONVERGENCE`; exceeding budget or stalling is `DRIFT`.

### 17.2. Deletion/tombstone propagation

When the source deletes a record, replicas/CDC sinks must consume deletion events or equivalents. Consumers that ignore tombstones, operate insert-only, or replay out of order can resurrect records.

### 17.3. DLQs and retry payloads

Failed messages can linger in DLQs holding raw personal data. Broker retention often differs from DB retention; reconcile critical queues/topics, DLQ TTLs, and retention justifications.

### 17.4. Dual writes and consistency

If applications write separately to a DB and data lake across two transactions, one path can succeed while the other fails. Use outbox patterns, idempotent events, sagas, or per-system reconciliation rather than assuming atomic synchronization.

### 17.5. Reprocessing historical event streams

When replaying CDC or event logs to rebuild an index, apply current deletion/retention/label policies so already deleted records are never re-served merely because old `INSERT` events remain in the log.

## 18. Search indexes, caches, and derived copies

An application may delete a primary row while a search index keeps returning snippets or a cache serves raw responses.

### 18.1. Search indexes

Reconcile by `documentRef/version/sourceRef`, label, tenant ACL, content provenance, and deletion state. Search indexes may retain previous segments/versions, requiring clear separation between **serving capability** and **physical storage lifecycle** per engine mechanics.

### 18.2. Application and CDN caches

Verify TTLs, invalidation events, cache-key scoping, cache replication, edge purges, and stale-while-revalidate behavior. An accepted purge API call does not guarantee every edge has flushed.

### 18.3. Thumbnails, OCR, and previews

Previews can contain raw PDF text, document images, or contacts. Deleting the original file does not automatically erase OCR extracts and thumbnails. Track `derivativeCopyRef` and cleanup.

### 18.4. Measure state at the right observation point

A cache that received invalidation while still within a stale window may keep serving data. Test actual responses via controlled principals and visibility instead of trusting queue acknowledgments alone.

### 18.5. Indexes may hold data masked in the UI

If backend indexing stores raw phones while the UI hides them with CSS, inspecting only the UI misses the exposure. Reconciliation must inspect actual index **representations** and query permissions.

## 19. File exports, downloads, email, and collaboration

A validly generated export kept past its deadline or sent to the wrong recipient remains non-compliant.

### 19.1. Export registries and download events

Exports should record `exportRef`, `sourceAssetRef/recordScopeRef`, `fieldProfileRef`, classification, `approvedPurpose`, recipients, file/object versions, `createdAt/expiresAt`, and copy links. Reconcile against object storage, download grants, cloud drives, and managed email systems where permitted.

### 19.2. Revoking a link does not delete downloaded files

Expired signed URLs, revoked ACLs, or deleted blobs restrict only future access and in-scope bytes. Local Downloads folders, forwarded attachments, or partner copies may persist and must be marked `UNKNOWN/PENDING_EXTERNAL` lacking verification evidence.

### 19.3. Managed cloud drives

Stored files typically have file IDs, previous versions, inherited folder ACLs, guest recipients, sync clients, recycle bins, and preview caches. Moving to trash is not physical erasure; verify provider semantics and holds.

### 19.4. BI reports and workbooks

Workbooks can contain hidden sheets, pivot caches, and cached query results. Aggregate reports can still carry small-group inference risks. Never match solely on source and workbook name; inspect output representations, field profiles, and lineage.

### 19.5. Legitimate exports past expiration

A CSV valid to send yesterday can become an `UNEXPECTED_COPY` once purpose ends, TTL expires, and no hold applies. Reconciliation must evaluate current retention rules, not just sensitivity tags.

## 20. Logs, observability, test, and auxiliary environments

Inventories listing only primaries and backups miss numerous raw debugging copies.

### 20.1. Logs and tracing

Detect request/response bodies, SQL bind values, crash dumps, APM traces, metric labels, and session replays holding raw contacts or secrets. If logging code emits excess data, fix it at the source and age/clean old logs per scope and retention.

### 20.2. CI/CD and test artifacts

Pipelines can produce database dumps, test reports, screenshots, fixtures, build artifacts, or container layers containing production data. Reconcile by environment owner, expiry, access grants, artifact registries, and approved use cases.

### 20.3. Synthetic transformation does not prove original data is gone

Test datasets derived by transforming production records may retain linkability. Never assume anonymization automatically; require privacy/inference reviews and lineage tracking. Independently generated synthetic data carries a different risk profile yet still needs lifecycle governance.

### 20.4. Quarantine and detector evidence

DLP/scanners may copy entire attachments into incident queues or quarantine buckets. Reconcile evidence stores and their retention too; security purpose is not a license to retain raw copies forever.

### 20.5. Ad-hoc debug exports spawned during remediation

When investigating reconciliation discrepancies, never ask engineers to copy full databases to laptops or chat for “quick comparison.” Use manifests, counts, controlled refs, and inspection inside trusted boundaries.

## 21. AI/RAG, embeddings, and model-workflow copies

Data flowing through AI pipelines can reside in context snapshots, prompts, provider logs, RAG chunks, vector stores, and evaluation datasets.

### 21.1. Data lineage in RAG

From `sourceDocumentRef → chunkRef → vector index entry → retrieval result → prompt payload → provider endpoint`. Reconciliation must verify labels, tenant/ACLs, and deletion propagation across managed copies—not merely source PDF existence.

### 21.2. Never assume embeddings are anonymous

Vectors and metadata identifiers can retain linkable information. When a source subject undergoes policy deletion, indexes/metadata may need rebuilding or purging depending on architecture and obligations.

### 21.3. Provider scope is a boundary

Deleting an uploaded file via a provider API may not erase logs, training artifacts, or evaluation datasets. Base conclusions on verified capabilities and terms; distinguish `verified` vs. `provider-reported` vs. `unknown`.

### 21.4. Vector index restores can resurrect stale data

When rebuilding from a pre-deletion snapshot, check the deletion registry/tombstones and current ACLs/labels before serving the index. Enforce policies at both ingestion and retrieval.

### 21.5. Reducing AI reconciliation cost starts with sending less data

Pre-retrieval ACLs in RAG, minimal context before model calls, log redaction, and approved provider scopes reduce the number of copies requiring reconciliation.

## 22. Recipient-controlled copies and technical limits

Once data leaves organizational ownership, reconciliation cannot inspect it like an internal bucket.

### 22.1. Recipient ledger

Receipts should link `eventRef`, `exportRef`, recipient identity/tenant, purpose, file schema/version, approved fields, share channel, retention obligation, forwarding constraints where applicable, `deletionRequestRef`, and confirmation evidence.

### 22.2. Evidence tiers

- `SEND_CONFIRMED`: transmitted.
- `DELIVERY_ACKNOWLEDGED`: receiver confirmed receipt.
- `RECIPIENT_REPORTED_PRESENT`: recipient reports still holding it.
- `DELETION_REQUESTED`: deletion requested.
- `RECIPIENT_REPORTED_DELETED`: recipient reports scoped deletion.
- `TECHNICALLY_VERIFIED`: verified via appropriate technical mechanism for specific scope.
- `UNKNOWN_DOWNSTREAM`: unknown forwards or subprocessors.

Never equate recipient acknowledgment with universal physical erasure across every system.

### 22.3. Independent recipient retention

A partner may be obligated to retain records under its own valid duties. Never demand improper destruction contrary to authority. Evaluate contracts/obligations, processing restrictions, and review schedules.

### 22.4. Out-of-scope does not mean omitted from reports

Unknown external copies still need owners, limitation notes, next actions, and risk statements. Never turn hard external cases into empty finding lists.

## 23. Retention reconciliation: clocks and event triggers

Retention governs how long copies stay for a given purpose and record family. **Automated storage lifecycle rules do not replace approved retention schedules.**

### 23.1. Milestones to record

- Record family and purpose.
- Retention trigger: case closed, transaction reconciled, account terminated, or approved event.
- Exact `triggerTime` with timezone and authoritative source.
- Duration or disposition rule.
- Policy version at creation time and effective rules at processing time.
- Hold/exception refs and owners.
- Expiry / `nextReviewAt` and actual disposal state.

### 23.2. Same record, different retention per copy

An order record may stay under financial reconciliation obligations while raw support exports and debug logs have expired. Reconcile at **copy category/representation** granularity rather than forcing one expiry date on everything.

### 23.3. Missing retention rule

If a copy lacks an owner or retention rule, default to neither “keep forever” nor “delete immediately.” Route to `REVIEW_REQUIRED`, restrict access per policy, and enforce a decision SLA.

### 23.4. Late-arriving triggers

Systems may receive case-closed events late. Clocks should bind to verified business event timestamps rather than message ingestion time alone, handling reprocessing, idempotency, and timezones properly.

### 23.5. Conflicting obligations

Do not blindly pick the longest expiry date across copies when legal holds, deletion rights, and purpose limitations intersect. Data owners and competent authorities must clarify scope and disposition.

## 24. Deletion reconciliation: detecting lingering copies and blocking resurrection

A record deleted at the source may still reside in backups/snapshots. Reconciliation must track **active usage and serving status** while staying honest about physical storage semantics under policy and platform constraints.

### 24.1. Three status layers

1. **Business/source state:** record rectified/deleted/restricted under verified workflows.
2. **Serving/derived state:** whether search, caches, BI, APIs, or exports still serve raw values.
3. **Recovery/backup state:** backups still hold historical versions until rotation/hold expiry; do restores prevent re-releasing deleted records?

### 24.2. Tombstone / deletion registry

A deletion registry may hold opaque `recordRef`, `version/caseRef`, `effectiveDeletionAt`, `policyVersion`, subject scope, disposition state, and minimal audit metadata. On restore/replay, apply this registry before allowing consumers to read.

### 24.3. Backup byte presence is not automatically a violation

Under certain approved policies, immutable backups follow rotation schedules and strict access controls and cannot safely be edited row-by-row. Reconciliation assesses **compliance with obligations, zero out-of-scope serving, and adherence to rotation limits**, without fabricating impossible instant physical-erasure claims inside immutable backups.

### 24.4. Yet backups are never disguised retention warehouses

Never pull out-of-purpose data out of backups to serve new business uses. Restore gates, IAM, and disclosure restrictions must remain enforced.

### 24.5. Deleted is not synonymous with purged

Logical delete markers, object delete markers, database tombstones, and UI removals differ from physical erasure. Evidence must state exact methods/statuses, copy versions, and remaining obligations or limits.

## 25. Legal holds and protecting preserved records

Approved holds suspend disposition for exact in-scope records/copies within a specific case.

### 25.1. Hold metadata

~~~yaml
hold_ref: HOLD-DEMO-2048
case_ref: CONTROLLED-CASE
status: illustrative_pending_approval
requester_role: authorized_case_counsel
scope:
  source_asset: orders
  record_refs: [OPAQUE-ORDER-REF]
  copy_categories: [approved_evidence_archive]
  derived_copies: require_review
effective_from: null
review_at: null
approved_by: null
access_profile: scoped_evidence_review
release_requires_review: true
~~~

This example **is not yet an active hold**, since approval and effective timestamps are `null`.

### 25.2. Missing held copies are incidents, unlike unwanted copies

If a preserved record disappears or fails checksums, reconciliation must prioritize integrity/availability incident handling rather than celebrating “fewer copies.”

### 25.3. Holds do not expand read access

A storage admin may manage keys/backups without reading raw case evidence. Holds adjust disposition only within scope; actual retrieval requires separate authorization.

### 25.4. Upon hold release

Recompute expiration against schedules and remaining obligations, then apply authorized disposition. A released held copy whose retention already expired may require deletion rather than reverting to Active permanently.

## 26. Restore/replay gates: never turn backups into data-resurrection paths

Restoring an old snapshot can resurrect deleted records or revoked permissions. This is a **mandatory control requiring active testing**.

### 26.1. Controlled restoration workflow

~~~mermaid
flowchart TD
    A["Approved restore request"] --> B["Verify archive/backup integrity + keys"]
    B --> C["Restore into isolated quarantine zone"]
    C --> D["Load current deletion/correction registry"]
    D --> E["Reapply current classification/obligations"]
    E --> F["Reapply tenant/record/field IAM and ACL"]
    F --> G["Filter/omit deleted or no-longer-allowed records"]
    G --> H["Rebuild indexes/caches with current rules"]
    H --> I["Synthetic/controlled verification"]
    I --> J{"No unauthorized resurrection?"}
    J -->|No| K["Contain, investigate, fix"]
    J -->|Yes| L["Approve serving exposure"]
    L --> M["Audit + temporary-copy cleanup"]
~~~

### 26.2. Current policy governs

ACLs inside an older snapshot may grant access to offboarded personnel. Reapply verified current IAM/ABAC and field policies prior to serving.

### 26.3. Corrected data must not revert to wrong values

Apply the correction registry/authoritative record versions during restore or controlled remediation; never silently overwrite current truth with older snapshot rows.

### 26.4. Quarantine restores spawn new temporary copies

Restore rehearsals can create raw temp databases, indexes, and logs. Assign owners, TTLs, security controls, cleanup, and tracking. RTO/RPO drills must never turn into test-data leaks.

### 26.5. The tombstone ledger also needs recovery

If the deletion registry is lost in DR, old snapshots can reopen deleted data. Engineer high availability/recovery for deletion state and enforce strict restore ordering.

## 27. Reconciliation algorithm: normalization → match → diff → triage

Reconciliation integrates observations from multiple connectors with varying formats and latencies.

### 27.1. Normalization

Map each observed item into logical `assetRef`, `copyRef/version`, `copyCategory`, `locationRef`, source watermark/time, label/ACL/retention/hold, current state, and evidence. Avoid converting everything into plaintext everywhere merely to compare.

### 27.2. Controlled matching

Use exact references where available; use manifest/lineage mappings for snapshots and derived copies; use content digests only when representations and canonicalization match. Never match arbitrarily by filenames or raw phone hashes.

### 27.3. Diff categories

| Category | General condition | Next step |
|---|---|---|
| `PRESENT_AND_COMPLIANT` | Expected, observed, and obligations align | Mark in-sync with timestamp |
| `MISSING_EXPECTED` | Required copy absent on complete scan | Triage recovery/integrity |
| `UNEXPECTED_COPY` | Observed copy lacks approved purpose | Contain and review disposition |
| `STALE_VERSION` | Copy missed recent correction/deletion | Refresh/purge/rebuild |
| `LABEL_DRIFT` | Copy label weaker than trusted source | Restrict access, review |
| `ACCESS_DRIFT` | Effective readers broader than permitted | Revoke/restrict per policy |
| `RETENTION_DRIFT` | Past approved expiry with no hold | Plan deletion |
| `BACKUP_CHAIN_GAP` | Missing dependency/restore point | DR remediation |
| `INTEGRITY_MISMATCH` | Digest/manifest/schema mismatch | Quarantine/investigate |
| `PENDING_CONVERGENCE` | Lag within budget | Follow up by watermark |
| `UNKNOWN_COVERAGE` | Scan timeout/permission denied | Retry/owner escalation |
| `HELD` | Active approved hold | Preserve/review controls |

### 27.4. Never auto-delete on high-uncertainty mismatches

An unregistered object could be an orphan needing cleanup or evidence under an unregistered hold. Reconciliation assigns owners and risk; destructive actions require authority and live-state checks.

### 27.5. Time-bound findings and assertions

Findings record `detectedAt`, `expectedSnapshotAt`, `observedAt`, scanner freshness, and `resolvedAt`. Never stamp `InSync` permanently.

## 28. SQL: illustrative ledger and observation schema

The DDL assumes standard SQL; production requires engine-appropriate types/timestamps, constraints, indexes, tenant-scoped authorization, encryption, and tested migrations.

~~~sql
CREATE TABLE governed_copy_ledger (
    copy_ref             VARCHAR(160) PRIMARY KEY,
    tenant_ref           VARCHAR(160) NOT NULL,
    source_asset_ref     VARCHAR(200) NOT NULL,
    source_record_ref    VARCHAR(200),
    source_version_ref   VARCHAR(120),
    parent_copy_ref     VARCHAR(160),
    copy_category       VARCHAR(100) NOT NULL,
    location_ref        VARCHAR(240) NOT NULL,
    copy_version_ref    VARCHAR(200),
    representation      VARCHAR(100) NOT NULL,
    effective_label     VARCHAR(80) NOT NULL,
    purpose_ref         VARCHAR(180) NOT NULL,
    retention_rule_ref  VARCHAR(180) NOT NULL,
    current_state       VARCHAR(80) NOT NULL,
    policy_version      VARCHAR(100) NOT NULL
);

CREATE TABLE observed_copy_state (
    observation_ref     VARCHAR(160) PRIMARY KEY,
    copy_ref            VARCHAR(160) NOT NULL,
    tenant_ref          VARCHAR(160) NOT NULL,
    scan_run_ref        VARCHAR(160) NOT NULL,
    observed_at         TIMESTAMP NOT NULL,
    coverage_state      VARCHAR(80) NOT NULL,
    observed_state      VARCHAR(80) NOT NULL,
    observed_label      VARCHAR(80),
    observed_acl_ref    VARCHAR(180),
    observed_version    VARCHAR(200),
    evidence_ref        VARCHAR(180),
    FOREIGN KEY (copy_ref)
      REFERENCES governed_copy_ledger(copy_ref)
);

CREATE TABLE reconciliation_findings (
    finding_ref        VARCHAR(160) PRIMARY KEY,
    copy_ref           VARCHAR(160) NOT NULL,
    tenant_ref         VARCHAR(160) NOT NULL,
    run_ref            VARCHAR(160) NOT NULL,
    discrepancy_type   VARCHAR(100) NOT NULL,
    confidence_state   VARCHAR(80) NOT NULL,
    owner_role         VARCHAR(100) NOT NULL,
    resolution_state   VARCHAR(80) NOT NULL,
    evidence_ref       VARCHAR(180)
);
~~~

### 28.1. Do not rely solely on an observed table FK-bound to the ledger

The schema above illustrates observations of known copies; however, **unexpected/orphan copies lacking a ledger entry** cannot be inserted if the FK is mandatory. Production needs a separate **`discovered_unregistered_copies`** staging/inventory table to review and map items before registering them. Omitting that misses the most important class of drift.

### 28.2. Scope states by scan run

A copy can accumulate hundreds of observations. Reconciliation queries must select the latest observation of a completed scan run—**never joining full history** and double-counting copies.

### 28.3. Store no raw payloads

Tables store only opaque refs, categories, policy versions, and evidence refs. Metadata remains linkable, so ledger permissions, auditing, and retention also need proper design.

### 28.4. Enforce trusted tenant refs

Ledger queries must rely on verified tenant scopes and server authorization, never letting arbitrary callers `SELECT/DELETE` by user-supplied `tenant_ref`.

## 29. SQL: comparing desired and observed on the latest run

Illustrative query selecting the latest observation for a verified-complete reconciliation run. Always distinguish `FULLY_OBSERVED`, `PARTIAL`, and `TIMEOUT`.

~~~sql
WITH ranked_observations AS (
    SELECT
        o.copy_ref,
        o.tenant_ref,
        o.observed_state,
        o.coverage_state,
        o.observed_label,
        o.observed_version,
        o.observed_at,
        ROW_NUMBER() OVER (
            PARTITION BY o.tenant_ref, o.copy_ref
            ORDER BY o.observed_at DESC, o.observation_ref DESC
        ) AS rn
    FROM observed_copy_state o
    WHERE o.tenant_ref = :verified_tenant_ref
      AND o.scan_run_ref = :approved_scan_run_ref
)
SELECT
    l.copy_ref,
    l.copy_category,
    l.current_state AS expected_state,
    o.observed_state,
    o.coverage_state,
    CASE
      WHEN o.copy_ref IS NULL
        THEN 'NOT_OBSERVED_IN_THIS_RUN'
      WHEN o.coverage_state <> 'FULLY_OBSERVED'
        THEN 'UNKNOWN_COVERAGE'
      WHEN l.current_state = 'REQUIRED'
           AND o.observed_state = 'ABSENT_VERIFIED'
        THEN 'MISSING_EXPECTED'
      WHEN l.current_state = 'DISPOSED'
           AND o.observed_state = 'PRESENT'
        THEN 'DELETION_NOT_PROPAGATED'
      WHEN l.effective_label <> o.observed_label
        THEN 'LABEL_REVIEW_REQUIRED'
      ELSE 'REVIEW_OTHER_CONSTRAINTS'
    END AS initial_finding
FROM governed_copy_ledger l
LEFT JOIN ranked_observations o
  ON l.tenant_ref = o.tenant_ref
 AND l.copy_ref = o.copy_ref
 AND o.rn = 1
WHERE l.tenant_ref = :verified_tenant_ref;
~~~

### 29.1. Do not equate `NULL` with missing copy

No observation in a run may simply mean the scanner skipped that zone. Emit `NOT_OBSERVED` and inspect scanner coverage before calling `MISSING_EXPECTED`.

### 29.2. Evaluate full policy constraints outside this SQL

Comparing labels by plain strings misses classification taxonomies, compartments, and field profiles. Evaluate effective ACLs, retention/holds, and permitted locations in the policy engine before concluding.

### 29.3. Unexpected copies never appear in a ledger `LEFT JOIN`

You must reconcile unregistered discovery staging separately and raise `UNEXPECTED_COPY` findings rather than treating the known ledger as the sole universe.

### 29.4. Beware unfinished scan runs

A `PARTIAL` run or lagging async connector will omit rows; never generate `MISSING` findings from incomplete runs. Track `scan_run` status, coverage watermarks, and completeness checks.

## 30. SQL: detecting unregistered copies and lag

Assume staging stores objects discovered by scanners that have not yet mapped to the approved ledger.

~~~sql
SELECT
    u.discovery_ref,
    u.tenant_ref,
    u.location_category,
    u.discovery_run_ref,
    u.observed_at
FROM discovered_unregistered_copies u
WHERE u.tenant_ref = :verified_tenant_ref
  AND u.discovery_run_ref = :completed_discovery_run_ref
  AND NOT EXISTS (
      SELECT 1
      FROM governed_copy_ledger l
      WHERE l.tenant_ref = u.tenant_ref
        AND l.location_ref = u.controlled_location_ref
        AND l.copy_version_ref = u.copy_version_ref
  );
~~~

### 30.1. `locationRef` must be canonical and version-aware

A URI can have aliases or share an object key across different versions. Pure string matching confuses orphans with known copies. Canonicalize per provider and region while preserving tenant/container scoping.

### 30.2. Never expose raw read access through dashboards

The query returns IDs/metadata for newly discovered assets. Opening actual files requires review; sanitize display names if raw keys might hold phones/emails.

### 30.3. RPO/lag metrics

A separate monitoring query or API can compare source LSN vs. replica LSN and alert on budget breaches. Never equate numeric LSNs directly with wall-clock timestamps across every DB engine; use native replication status.

## 31. YAML: policy-as-code for copy reconciliation

This configuration is an **illustrative design template**, not backup product syntax or a lesson metadata YAML file. Retention/RPO/RTO values must cite approved schedules/metrics, never invented numbers.

~~~yaml
policy_id: COPY-RECONCILIATION-ILLUSTRATIVE
version: 1
status: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

governance:
  accountable_data_owner_role: order_data_owner
  steward_role: data_inventory_steward
  reconciliation_operator_role: secure_copy_reconciler
  security_review_role: data_security
  privacy_legal_review: when_applicable
  independent_approval_for:
    - deleting_held_or_required_records
    - cross_tenant_bulk_disposition
    - changing_backup_retention
    - overriding_source_classification

scope:
  source_assets:
    - orders
    - approved_support_evidence
  copy_categories:
    - primary_records
    - database_replicas
    - backups_and_snapshots
    - object_versions_and_replicas
    - cache_and_search_indexes
    - managed_exports
    - approved_bi_derivatives
    - managed_test_data
    - event_logs_and_dlq
    - known_partner_copies
  unknown_destinations: RECORD_COVERAGE_GAP
  raw_content_scan: only_if_scoped_and_approved

sources_of_truth:
  identity: verified_iam
  source_state: approved_business_record_service
  classification: approved_catalog
  retention: approved_retention_schedule
  holds: authorized_hold_registry
  deletion: trusted_deletion_registry
  expected_backup_topology: approved_recovery_plan

observations:
  require:
    - connector_identity
    - scan_run_ref
    - scan_scope
    - observed_at
    - coverage_state
    - copy_location_ref
    - version_or_manifest_ref_when_available
    - actual_access_profile
    - actual_retention_state
  freshness_policy: configured_per_copy_category
  no_observation_means_absent: false
  partial_scan_means_clean: false

match:
  use_controlled_logical_identity: true
  require_tenant_and_copy_category: true
  include_version_and_lineage: true
  hash_does_not_prove_deletion: true
  distinguish_full_vs_derived_representation: true
  record_unmatched_discoveries: true

drift_categories:
  - MISSING_EXPECTED
  - UNEXPECTED_COPY
  - STALE_VERSION
  - LABEL_DRIFT
  - ACCESS_DRIFT
  - RETENTION_DRIFT
  - DELETION_NOT_PROPAGATED
  - BACKUP_CHAIN_GAP
  - INTEGRITY_MISMATCH
  - REPLICATION_LAG
  - UNKNOWN_COVERAGE
  - HELD_FOR_REVIEW

remediation:
  always_recheck_current_policy_before_destructive_action: true
  deny_unapproved_cross_tenant_scope: true
  preserve_authorized_holds: true
  allow_low_risk_auto_repair_only_when_preapproved: true
  unknown_evidence_requires_owner_review: true
  verify_actual_provider_outcomes: true
  idempotent_per_copy_actions: true
  record_limitations_and_pending_external_copies: true

restore:
  isolate_before_serving: true
  reapply_current_iam_and_labels: true
  apply_deletion_and_correction_registry: true
  prevent_deleted_record_resurrection: true
  verify_temp_copy_cleanup: true

evidence:
  include:
    - run_ref
    - copy_ref
    - policy_version
    - expected_and_observed_state
    - coverage_state
    - detector_or_connector_ref
    - actual_outcome
    - controlled_evidence_ref
  raw_payload_in_normal_logs: false
  raw_contact_in_metric_labels: false
  retention_rule_ref: approved_reconciliation_evidence_schedule

review_triggers:
  - new_storage_or_backup_provider
  - data_label_or_purpose_changed
  - schema_or_copy_category_changed
  - new_vendor_or_recipient
  - new_replication_or_restore_topology
  - legal_hold_or_deletion_update
  - incident_or_unexpected_copy
  - sustained_connector_coverage_gap
~~~

### 31.1. Configuration does not verify itself

YAML must map to real connectors, IAM, policy versions, observations, provider APIs, and tests. Never assume declaring `version_aware` in a policy means scanners actually possess permission to list object versions.

### 31.2. Assign owners to `Unknown`

`Unknown` must never sit unresolved forever. Each unknown gap requires an owner, reason, next retry/escalation, and risk-aligned review SLA—never turning “we didn't check” into “reconciled.”

### 31.3. Never auto-delete every orphan

An orphan object might be evidence under a hold or a failed catalog sync. Destructive auto-remediation applies only to tightly scoped, pre-approved, low-risk cases after current-policy rechecks.

## 32. Java/Spring Boot: contracts for reconciliation

The types below are **illustrative models**, not a specific SDK or storage/backup provider integration.

~~~java
import java.time.Instant;
import java.util.List;

public record VerifiedReconciler(
    String workloadRef,
    String authorizedTenantRef,
    String purposeRef
) {}

public record CopyIdentity(
    String sourceAssetRef,
    String sourceRecordRef,
    String copyRef,
    String copyVersionRef
) {}

public record DesiredCopy(
    CopyIdentity identity,
    String category,
    String desiredState,
    String approvedLabel,
    String retentionRuleRef,
    String policyVersion
) {}

public record ObservedCopy(
    CopyIdentity identity,
    String observedState,
    String actualLabel,
    String actualAccessRef,
    String coverageState,
    String evidenceRef,
    Instant observedAt
) {}

public enum DriftType {
    IN_SYNC,
    MISSING_EXPECTED,
    DELETION_NOT_PROPAGATED,
    LABEL_DRIFT,
    ACCESS_REVIEW_REQUIRED,
    UNKNOWN_COVERAGE,
    UNEXPECTED_COPY,
    REVIEW_REQUIRED
}

public record CopyFinding(
    CopyIdentity identity,
    DriftType type,
    String policyVersion,
    String evidenceRef
) {}

public record ReconciliationReport(
    String runRef,
    List<CopyFinding> findings,
    boolean scanComplete
) {}
~~~

### 32.1. `CopyIdentity` must never hold raw phones or emails

Use opaque refs with authorization, keeping subject mappings in an isolated service. A hashed phone number is neither anonymous nor proof against linkage.

### 32.2. `desiredState` is policy-resolved

Never let requests pass `desiredState=DISPOSED` to trigger auto-deletion. The policy engine must resolve lifecycle rules, holds, sources, and actor/workload authority.

### 32.3. Java records alone do not enforce authorization

`VerifiedReconciler` must be constructed by trusted authentication, not bound directly from client JSON. Furthermore, DB/storage connectors must enforce tenant/copy scoping at runtime.

## 33. Java/Spring Boot: service producing findings safely

This service demonstrates **comparing desired vs. observed for a verified run** without automatically deleting copies or restoring data.

~~~java
import java.util.ArrayList;
import java.util.List;
import org.springframework.stereotype.Service;

@Service
public final class CopyReconciliationService {
    private final CopyReconciliationAuthorizer authorization;
    private final DesiredCopyRegistry desiredRegistry;
    private final CopyObservationGateway observationGateway;
    private final SafeReconciliationAudit audit;

    public CopyReconciliationService(
        CopyReconciliationAuthorizer authorization,
        DesiredCopyRegistry desiredRegistry,
        CopyObservationGateway observationGateway,
        SafeReconciliationAudit audit
    ) {
        this.authorization = authorization;
        this.desiredRegistry = desiredRegistry;
        this.observationGateway = observationGateway;
        this.audit = audit;
    }

    public ReconciliationReport reconcile(
        VerifiedReconciler actor,
        String runRef
    ) {
        authorization.requireApprovedRun(actor, runRef);

        List<DesiredCopy> desired =
            desiredRegistry.loadWithinTenant(
                actor.authorizedTenantRef(), runRef
            );

        List<ObservedCopy> observed =
            observationGateway.loadVerifiedRunObservations(
                actor.authorizedTenantRef(), runRef
            );

        boolean complete =
            observationGateway.runCoverageIsComplete(runRef);

        List<CopyFinding> findings = new ArrayList<>();

        for (DesiredCopy expected : desired) {
            ObservedCopy seen =
                observationGateway.findExactCopyVersion(
                    observed, expected.identity()
                );

            if (seen == null) {
                // No observation does not prove physical absence.
                findings.add(new CopyFinding(
                    expected.identity(),
                    DriftType.UNKNOWN_COVERAGE,
                    expected.policyVersion(),
                    null
                ));
                continue;
            }

            if (!"FULLY_OBSERVED".equals(seen.coverageState())) {
                findings.add(new CopyFinding(
                    expected.identity(),
                    DriftType.UNKNOWN_COVERAGE,
                    expected.policyVersion(),
                    seen.evidenceRef()
                ));
                continue;
            }

            DriftType state = resolveInitialDrift(expected, seen);
            findings.add(new CopyFinding(
                expected.identity(),
                state,
                expected.policyVersion(),
                seen.evidenceRef()
            ));
        }

        // Unexpected/unregistered discoveries must be handled
        // by a separate observation-to-ledger reverse join.
        // Not modeled in the loop above.
        audit.recordSummaryMetadataOnly(runRef, findings.size(), complete);

        return new ReconciliationReport(runRef, findings, complete);
    }

    private DriftType resolveInitialDrift(
        DesiredCopy d, ObservedCopy o
    ) {
        if ("REQUIRED".equals(d.desiredState())
            && "ABSENT_VERIFIED".equals(o.observedState())) {
            return DriftType.MISSING_EXPECTED;
        }
        if ("DISPOSED".equals(d.desiredState())
            && "PRESENT".equals(o.observedState())) {
            return DriftType.DELETION_NOT_PROPAGATED;
        }
        if (!d.approvedLabel().equals(o.actualLabel())) {
            return DriftType.LABEL_DRIFT;
        }
        return DriftType.REVIEW_REQUIRED;
    }
}

interface CopyReconciliationAuthorizer {
    void requireApprovedRun(VerifiedReconciler actor, String runRef);
}

interface DesiredCopyRegistry {
    List<DesiredCopy> loadWithinTenant(
        String tenantRef, String runRef
    );
}

interface CopyObservationGateway {
    List<ObservedCopy> loadVerifiedRunObservations(
        String tenantRef, String runRef
    );

    boolean runCoverageIsComplete(String runRef);

    ObservedCopy findExactCopyVersion(
        List<ObservedCopy> observed, CopyIdentity id
    );
}

interface SafeReconciliationAudit {
    void recordSummaryMetadataOnly(
        String runRef, int candidateCount, boolean fullCoverage
    );
}
~~~

### 33.1. Code limitations

- Does not fully resolve policy combining, effective ACLs, retention, holds, label taxonomies, or ownership.
- Does not implement the observed-only reverse join to catch unexpected copies; production **must include that step**.
- Returns `REVIEW_REQUIRED` broadly so a handful of fields never falsely declare `IN_SYNC`.
- Does not model pagination/streaming, timeouts, stale scans, batching, or atomicity.
- Does not implement destructive remediation.
- Does not handle dataset-level missing expected items when scan coverage is complete yet zero items returned: scoped coverage proofs are required.

### 33.2. Not every mismatch means immediate deletion

If a required backup is missing, the action may be creating a backup/recovery plan. If a version mismatches due to lag, wait/recheck within the approved window; if a label drifted, restrict access and reclassify. Choose remediation by type and authority.

### 33.3. Before declaring `IN_SYNC`

Every constraint for the copy class must pass verification: version/integrity, actual access, retention, location, purpose, and coverage. Because this sample code omits full checks, it intentionally never returns `IN_SYNC`.

## 34. Pseudocode: scoped, evidence-grounded reconciliation

An overall design separates four stages: **expected set**, **observed set**, **coverage-aware diff**, and **approved remediation plan**.

~~~text
function reconcileCopies(request):
    actor = identity.verifyReconciler(request.workload)
    policy = policyRegistry.loadApproved(request.policyVersion)

    if not authorization.canReconcile(
        actor, request.assetScope, request.purpose
    ):
        return DENIED

    run = runRegistry.startIdempotentRun({
        scope: request.assetScope,
        policyVersion: policy.version,
        startedBy: actor.workloadRef
    })

    desired = expectedStateBuilder.resolve({
        assetScope: request.assetScope,
        currentLabels: catalog.currentLabels(),
        currentRetention: retentionRegistry.currentRules(),
        effectiveHolds: holdRegistry.currentHolds(),
        deletionState: deletionRegistry.currentTombstones(),
        backupTopology: recoveryPlan.requiredCopies()
    })

    observations = []
    for connector in approvedConnectorsFor(request.assetScope):
        observation = connector.scanMetadataWithLimits({
            scope: request.assetScope,
            timeout: policy.scanTimeout,
            dataMinimization: true
        })

        observations.add({
            connectorRef: connector.id,
            coverageState: observation.coverage,
            scanWatermark: observation.watermark,
            observedAt: observation.time,
            observedCopyRefs: observation.controlledRefs,
            failures: observation.errorCategories
        })

    normalized = normalizeAndDeduplicate(observations)
    matches = compareDesiredWithObserved({
        desired, normalized,
        requireVersion: true,
        respectLagBudget: true,
        noObservationMeansDeleted: false
    })

    findings = []
    for item in matches:
        finding = classifyDifferenceWithEvidence(item)
        findings.add(finding)

        if finding.isHighRisk():
            containmentQueue.routeToAuthorizedOwner(finding)

        if finding.requiresDestructiveAction():
            remediationPlanner.requireCurrentHoldAndOwnerReview(
                finding
            )

    // Reverse join catches observed copies without a registry entry.
    findings.addAll(
        detectUnregisteredCopies(normalized, desired)
    )

    safeLedger.storeFindingsMetadataOnly(run.ref, findings)
    metrics.recordAggregateCoverage(run.ref, normalized)
    runRegistry.completeWithCoverageAndLimitations(
        run.ref, findings, observations
    )

    return REPORT_WITH_GROUNDED_FINDINGS_AND_UNCERTAINTY
~~~

### 34.1. Desired state is not immutable across a run

Retention, holds, or deletion states can change mid-run. Record the policy snapshot/version yet **revalidate live current state before destructive remediation**. Never treat a stale policy snapshot as permanent deletion authority.

### 34.2. Collectors should avoid emitting raw data

Metadata-first lowers risk. When deep validation or content matching is needed, use a dedicated workflow with authorization, resource bounds, no raw logging, and evidence refs.

### 34.3. Unexpected copies require reverse matching

If the algorithm iterates only over entries in the desired registry, unowned test files or shadow exports never appear. Discovery observations must be reverse-matched back against expectations.

### 34.4. Run completion does not prove compliance

A run can finish with 20 findings, 5 unknown connectors, and 2 pending hold reviews. Run status and copy status are two separate planes.

## 35. Scheduling, watermarks, and eventual consistency

Not every copy needs the same reconciliation cadence. Match schedules to **impact, churn rate, purpose, and observation confidence**.

### 35.1. Trigger types

- **Event-driven:** new exports, dataset replication enabled, label escalations, ACL changes, deletion events, hold releases, restores, partner transmissions.
- **Scheduled:** backup inventory scans, retention validation, checksum/manifest checks, temp-file and expired-artifact reviews.
- **Risk-based:** deep scans on Unknown zones, investigation anomalies, or high sensitivity.
- **On-demand controlled:** approved scope requested by a data owner or incident lead.
- **Post-change:** cloud migrations, new storage tiers, schema/format shifts, or connector upgrades.

### 35.2. Do not compare snapshots from inconsistent timestamps

If source state is read at 10:00 while replica observation reflects 09:55, mismatches may simply reflect delay. Define `comparisonWindow`/`sourceWatermark` and use `PENDING_CONVERGENCE` while within the approved lag budget.

### 35.3. Exceeding the lag budget

If a replica fails to catch up past the approved threshold, raise `DRIFT`/availability risks. Never expand grace windows endlessly just to keep dashboards green.

### 35.4. Observation TTL

Last week's `InSync` scan does not prove today's compliance. Track `observedAt`, expiry/freshness class, last healthy scan, and next review. A connector losing permissions must trigger a coverage alert.

### 35.5. Incremental reconciliation vs. full baselines

Delta events are fast yet vulnerable to queue/connector drops; pair them with full baselines or periodic independent inventories to catch drift invisible to CDC.

## 36. Remediation playbook by drift category

An engine can flag discrepancies, yet **must never pick destructive actions arbitrarily**.

| Finding | Recommended action | Preconditions before acting |
|---|---|---|
| Required backup missing | Inspect chain; execute backup/recovery plan | Recovery owner, RPO/RTO impact |
| Backup corrupt | Quarantine evidence; verify alternate copies | Never auto-delete the last remaining copy |
| Unexpected raw test copy | Restrict access; review deletion | Data owner, holds, current policy |
| Label weaker than source | Tighten access; fix tag/provenance | Label authority and downstream review |
| ACL too broad | Revoke unauthorized grants | Verify legitimate recipients and actual ACLs |
| Replica stale within budget | Track against watermark | Approved convergence window |
| Replica stale beyond budget | Escalate replication fault | Availability/integrity owner |
| Expired file still present | Plan disposition | Per-copy retention/holds |
| Deleted source still served by index | Block serving; purge/rebuild index | Current deletion state |
| Object version retained under hold | Preserve/review scope | Hold authority and review date |
| Unknown external copy | Contact custodian; report limitation | Recipient mapping, evidence |
| Scanner permission denied | Restore least-privilege access | Do not open broad raw access |
| Manifest mismatch | Quarantine; reconcile against source | Never mark InSync from hashes alone |
| Restoration resurrected deleted data | Contain restored environment | Reapply tombstones/current IAM |

### 36.1. Prioritize containment during live exposure

If a public cloud bucket holds raw Restricted data, waiting to reconcile every byte prolongs exposure. Depending on authority and incident policy, tighten ACLs/shares immediately first, then finish inventory, deletion plans, and evidence.

### 36.2. Auto-remediation only for clear scopes

An expired cache key covered by auto-expiry policy can be cleared automatically. Deleting final backups, WORM evidence, cross-tenant data, or retained source records demands stronger approvals and safety checks.

### 36.3. Never “roll back” by recreating out-of-policy raw copies

If an invalid export was deleted yet downstream index cleanup failed, never restore the raw export to re-align state. Complete the remaining cleanup via an idempotent workflow.

### 36.4. Owners and review deadlines

Each finding needs an owner, severity, `detectedAt`, `nextAction`, `reviewDeadline`, `actualStatus`, `evidenceRef`, and reason if blocked. Never let `Unknown` or `Hold` become a permanent dumping ground for unfinished work.

## 37. Evidence quality and confidence levels

Observation-based reconciliation can err due to **missing permissions, API failures, stale inventories, partial scans, or provider semantics**.

### 37.1. Evidence tiers

| Tier | Example | Meaning |
|---|---|---|
| `DECLARED` | Catalog asserts copy exists | Signal only; unverified physically |
| `API_OBSERVED` | Provider lists objects/versions | Present within API scope at that time |
| `MANIFEST_VERIFIED` | Object/backup manifest checked | Stronger integrity/scope proof |
| `RESTORE_TESTED` | Restored and schema/data verified | Recoverability proof for test scope |
| `DELETION_REQUESTED` | Delete job accepted | Deletion not yet verified |
| `DELETION_VERIFIED` | Exact version/copy verified per provider semantics | Outcome proven within that scope |
| `RECIPIENT_REPORTED` | Recipient asserts state | Not independently verified end-to-end |
| `PARTIAL/UNKNOWN` | Incomplete connector coverage | Inconclusive presence or absence |

### 37.2. `NotFound` does not automatically mean `Deleted`

A 404 can stem from the wrong bucket/region, a noncurrent version key, permission filtering, or API quirks. Verify exact location/version and connector capabilities.

### 37.3. Evidence needs no full payloads

Store `runRef`, `copyRef`, snapshot/manifest IDs, policy version, actual state, provenance, `observedAt`, connector status, and controlled evidence refs. Placing raw contacts/credentials in cases or logs creates new exposure.

### 37.4. Evidence has retention too

Ledgers, metrics, findings, and incident artifacts require owners, labels, ACLs, and retention/deletion policies. Never build a shadow “audit archive” holding all customer data simply to preserve reconciliation results.

## 38. Security operations and failure isolation

Reconciliation needs broad metadata visibility to see where copies exist—not blanket **raw read access across the entire system**.

### 38.1. Least privilege

- Workload identities scoped per asset/tenant/connector.
- Discovery/metadata-read separated from payload-read/delete.
- Scoped service accounts with rotation and auditing.
- Separation of duties across operators, data owners, deletion approvers, and key custodians.
- Zero tokens, secrets, or sensitive object paths in logs or URLs.
- Tamper-resistant controls on reconciliation evidence where evidentiary integrity is required.

### 38.2. Scan results must not arbitrarily open access

An engineer viewing a reconciliation dashboard must not gain one-click read access to raw Restricted files. Controlled `evidenceRefs` must go through source/vault IAM/ABAC gates.

### 38.3. Guarding against connector compromise

A compromised connector with excessive powers could report fake green health, spawn new copies, or delete out of scope. Pair independent observations, scoped credentials, rate limits, separated read/delete roles, and policy-drift alerts.

### 38.4. Destructive actions require live-state rechecks

A hold or legal duty may arise between detection and remediation. Before executing `DELETE`, re-evaluate source authority, holds, retention, version, and copy scope using locks/CAS where appropriate.

### 38.5. Never scan production by dumping to a laptop

You never need to spawn extra raw copies outside managed zones to reconcile a backup. Use controlled restore tests, metadata manifests, field-projected samples, and secure cleanup of temporary environments.

## 39. Performance, cost, and scalability

Reconciliation may inspect billions of object metadata records, fetch ACLs across providers, and diff numerous partitions. Optimize carefully without sacrificing correctness.

### 39.1. Tiered granularity strategy

1. Scan catalogs and storage inventories.
2. Compare dataset-level/partition-level expected counts and versions.
3. Drill down into partitions exhibiting drift.
4. Compare object-version-level details in higher-risk areas.
5. Read payloads/fields only when strictly needed and authorized.
6. Quarantine, remediate, and reverify.
7. Retain minimal evidence with bounded retention.

### 39.2. Never reconcile by `COUNT` alone

Equal object counts can hide one missing required copy canceled out by one unexpected copy. Combine identity/version/reference matching with policy constraints rather than equating matching counts with synchronization.

### 39.3. Cost drivers

- Storage listing requests and API quotas.
- Delta/scan compute and parser/manifest checks.
- Deep restores/retrievals from cold storage tiers.
- Cross-region egress and backup rehydration.
- Catalog/ledger storage.
- Audits, legal hold reviews, and incident handling.
- Monitoring collectors/agents.

Estimate costs from real deployment rates/usage rather than hardcoding fixed pricing in illustrative architectures.

### 39.4. Explicit limits of sampling

Sampling evaluates data quality and detects trends—it cannot prove all unwanted copies are absent. Always record sampled percentage, sampling method, confidence, and uninspected scope.

### 39.5. Throttling must not create permanent blind spots

Slow periodic scans make sense for large cold stores, yet Restricted public shares or deletion failures need event-triggered checks/alerts to keep exposure windows short.

## 40. Reconciliation metrics and reporting

Dashboards must communicate **coverage, outcomes, and confidence**—not just whether batch jobs finished running.

| Metric | Meaning | Misinterpretation to avoid |
|---|---|---|
| % critical asset families with copy map | Governance coverage | Having a map does not guarantee accuracy |
| % connectors healthy | Observation capability | Healthy connector does not prove full coverage |
| % eligible copies fully observed | True observation coverage | Partial scans are not 100% |
| Required copies missing | Recovery risk | Verify all authoritative sources |
| Unexpected copy findings | Data minimization gap | May need hold review |
| Retention drift count | Copies past schedule | Exclude valid held copies cleanly |
| Access/label drift | Confidentiality risk | Look beyond plain tag text |
| Deletion propagation lag | Duration copies stay stale post-delete | System-dependent |
| Restore resurrection incidents | Deleted data served again | Critical severity |
| Backup chain/restore test failures | Availability/integrity risk | File present ≠ restorable |
| Expired yet undisposed | Workflow backlog | Check active holds per policy |
| Unknown/unmanaged copies | Verification limits | Never drop from the denominator |
| Finding resolution time | Remediation operations | Stratify by severity |
| Scoped verified deletions | Actual verified outcomes | Never call universal erasure |
| Copy ledger orphan rate | Mapping quality | Needs independent discovery |
| High-risk unapproved raw test copies | Secondary exposure | Fix upstream copy provisioning |
| Raw evidence leaks to logs/tickets | Tooling overcollection | Logs are still copies |
| Approved owner/review coverage | Accountability | Not just technical owners |

### 40.1. “Zero bad copies found” has two meanings

Either everything complies—or scanners were off or lacked permissions. Reports must show **coverage denominator, scan recency, connector health, and unknown count**.

### 40.2. Define the denominator honestly

The percentage “fully observed” applies over **eligible/in-scope copies under policy**, explicitly stating whether unknown locations/recipients are included. Never shrink the denominator to fabricate 100%.

### 40.3. Metrics themselves can leak sensitive context

Never put raw phones/emails/tokens into metric labels; single-person bucket counts can still reveal presence. Apply bucketing/aggregation and dashboard access controls.

## 41. End-to-end scenario: delivery data copy reconciliation

### 41.1. Context

Consider an Order API, Delivery App, Support Portal, read replica, backup vault, search engine, BI platform, object storage, log aggregator, and shipping partner. Primary asset schema:

~~~text
order_ref                  INTERNAL
delivery_status           INTERNAL
recipient_phone           CONFIDENTIAL
shipping_address          CONFIDENTIAL
payment_credential        RESTRICTED
support_note              UNKNOWN_MIXED
completed_order_evidence  label by approved record family
~~~

All labels/names here are hypothetical and do not represent any specific enterprise policy.

### 41.2. Desired state

- Primary `orders` stores active records aligned with purpose.
- Read replica stays within approved replication lag.
- Backup sets follow the approved recovery/retention schedule with restore gates.
- Search index serves zero records already processed for deletion.
- BI receives only approved field profiles/aggregates.
- Support CSV exports expire per ticket purpose absent holds.
- Test environments use synthetic/approved transformed data.
- Logs contain zero raw payment credentials.
- Partners process contacts strictly for fulfillment under recipient obligations.

### 41.3. Actual observations in one reconciliation run

| Copy | Expected | Observed | Classification |
|---|---|---|---|
| Read replica | Within lag budget | Applied watermark close to source | `IN_SYNC` if other checks pass |
| Backup chain | Mandatory restore point | Missing an incremental chunk | `BACKUP_CHAIN_GAP` |
| Search index | Deleted order unserved | Synthetic query still returns doc | `DELETION_NOT_PROPAGATED` |
| Support CSV | Expired/purpose complete | Object version still present | `RETENTION_DRIFT` |
| Cloud share | Specific recipient only | Anyone-with-link grant enabled | `ACCESS_DRIFT` |
| Test DB | Zero raw prod contacts | Contact-like rows detected | `SENSITIVE_COPY_REVIEW` |
| Log sink | Zero raw credentials | Secret signature matched | `HIGH_RISK_REVIEW/INCIDENT` |
| Partner | Confirmation post-purpose | No response received | `PENDING_EXTERNAL` |
| Backup restore | Reapply tombstones | Run lacks test evidence | `UNKNOWN_RECOVERY_CONTROL` |

### 41.4. Triage and action plan

1. Scope the run by owners/tenants and policy versions.
2. Pull desired states from data catalog, retention, holds, source/deletion registries, and recovery plans.
3. Pull observed states from backup control plane, object version inventory, search index, ACLs, logs/test environments, and export recipient ledgers.
4. Separate allowable lag from genuinely stale copies.
5. Prioritize immediate containment for public-link `ACCESS_DRIFT` and exposed secrets in logs per incident policy.
6. Fix the search index so deleted records are unserved; enforce tombstones on restore.
7. Rebuild the backup chain/recovery plan under authority; never delete the last recovery copy.
8. Review expired support CSVs against holds and source retention; dispose of eligible managed versions.
9. Send scoped deletion requests to partners and record confirmation tiers without prematurely marking verified.
10. Reobserve exact copies and live states; document coverage/limitations.
11. Fix source workflows to stop generating excess raw test/log/export copies.
12. Schedule follow-up reconciliation and regression tests.

### 41.5. Why counting fails here

The system might maintain the exact seven policy-expected copies—while one goes to the wrong recipient, one fails checksums, and one carries unnecessary Restricted fields. **Matching copy counts does not equal proper data protection.**

## 42. Data copy reconciliation test matrix

| Test case | Expected outcome |
|---|---|
| Primary and expected read replica match version/ACL | `IN_SYNC` if all constraints pass |
| Required backup absent | `MISSING_EXPECTED` after complete observation |
| Backup chain missing incremental | `BACKUP_CHAIN_GAP` |
| Backup set exists yet key is lost | Restore/recoverability failure |
| Old snapshot retained under approved rotation | Not flagged if access controls and restore gates hold |
| Full backup contains deleted record | Reconcile retention/restore gates; never falsely report bytes erased |
| Restored snapshot serves deleted record | Incident / FAIL restore gate |
| Replication lag inside approved budget | `PENDING_CONVERGENCE` |
| Replication lag exceeds budget | `LAG_DRIFT` / alert |
| Source updated while index keeps old version | `STALE_VERSION` |
| Source deleted while search still serves | `DELETION_NOT_PROPAGATED` |
| Cache holds raw data after invalidation | Pending cleanup / serving risk |
| Cloud folder gets anonymous link | `ACCESS_DRIFT` |
| Snapshot tagged Public, source Restricted | `LABEL_DRIFT` |
| Copy carries Unknown label | Review / conservative baseline |
| Asset under valid hold queued for delete | Halt destructive action |
| Hold released after retention expired | Reevaluate disposition |
| Required held evidence missing | `MISSING_HELD_EVIDENCE` |
| Object current version deleted via delete marker | Never assume old versions are gone |
| Noncurrent object version outside retention | Version-specific review |
| Cross-region replica unverified | `Partial/Unknown` |
| Data warehouse holds raw field outside profile | `UNEXPECTED/ACCESS/LABEL` review |
| BI aggregate group too small | Inference classification review |
| API log contains raw secret | Security finding, source fix |
| Dev/test clone contains raw contacts | `SENSITIVE_COPY_REVIEW` |
| CI artifact holds export | Cleanup/owner/retention review |
| OCR preview remains after file deletion | Pending derived-copy cleanup |
| DLP quarantine keeps full attachment | Evidence lifecycle review |
| Partner received file, unconfirmed deletion | Pending external |
| Partner reports deletion by email | Recipient-reported, not universally verified |
| AI uploaded file deleted while vector index remains | Derived-copy mismatch |
| Source deleted, backup restores old permissions | IAM/deletion state failure |
| Scan returns empty due to 403 | `UNKNOWN`, not `ABSENT` |
| List API pagination drops pages | `PARTIAL`, not complete |
| Connector offline while dashboard stays green | Coverage/health test fails |
| Stale inventory is one week old | Freshness failure |
| Same file copied under a different name | Matching/version/lineage review |
| Same filename with different bytes/version | Do not treat as identical copy |
| File hash matches yet missing business lines | Business completeness fails |
| Multiple snapshots share dedup chunks | Never infer physical erasure from deleting one ref |
| Copy registry omits orphan object | Reverse discovery catches `UNEXPECTED_COPY` |
| Delayed CDC tombstone | Evaluated against watermark and lag budget |
| Delete job returns API Accepted | Pending, not verified |
| Backup WORM policy still holds object | `HELD`, do not bypass |
| Object deleted while audit logs raw phone | Evidence overcollection failure |
| Tenant A query sees tenant B copy | Access isolation failure |
| New Restricted field added to export | Profile/label drift |
| Reconciliation service lacks scan permission | `UNKNOWN` + owner, never fake Clean |
| Race: hold placed mid-delete | Revalidate and abort deletion |
| Sampled scan finds no data | Never claim entire store clean |
| Temporary restore outlives TTL | `UNEXPECTED_COPY / RETENTION_DRIFT` |
| Source timestamps skewed across timezones | Trigger normalization review |
| All managed copies verified, unmanaged unknown | Report scoped success + limitation |

### 42.1. Test the happy path too

Do not test faults alone: required backups, replicas, and evidence must remain preserved, readable, properly permissioned, and recoverable within targets. A noisy detector flagging endless false drift undermines trust and invites dangerous bulk workarounds.

### 42.2. Test the `Unknown` path

Missing permissions, timeouts, partial inventories, encrypted archives, and silent partners must yield candid uncertain states—never unfounded `InSync` or `Missing` assertions.

### 42.3. Test multi-version and async behaviors

Run source updates/deletes concurrently with read replicas, index rebuilds, snapshots, and retention jobs. Verify watermark semantics, version matching, idempotency, and hold races.

### 42.4. Use synthetic fixtures

Never ship real customer contacts or production secrets to personal laptops or outside environments to prove scanner behavior. Use reviewed test datasets, controlled canaries, and isolated restore zones.

## 43. Incident: unintended copy exposed publicly

Suppose reconciliation discovers a production database dump sitting in a test bucket with anonymous access and customer IDs embedded in the object name.

### 43.1. Response procedure

1. Verify the finding, exact object/version, scope, and effective ACL.
2. Contain under authority: block anonymous access and new downloads immediately.
3. Identify source, data/labels, exposure window, and potential recipients.
4. Inspect access logs and copy lineage without assuming nobody downloaded it just because logs look empty.
5. Check whether any legal hold, retention obligation, or forensic evidence preservation applies.
6. Isolate scoped forensic evidence with strict permissions/retention if required by incident procedure.
7. Dispose of the out-of-scope copy post-review, verifying versions, replicas, and caches.
8. Fix root cause: export/test provisioning, IAM, naming conventions, and automated copy spawning.
9. Sweep similar buckets/environments within approved scope.
10. Document finding resolution, actual outcomes, remaining unknowns, and preventive tests.

### 43.2. Never forward full dumps to every reviewer

Initial incident tickets need only metadata and controlled `evidenceRefs`. Where investigation genuinely demands raw inspection, grant audited, TTL-bounded access inside an isolated zone.

### 43.3. Never claim “deleted from all devices”

While an anonymous link was live, external parties may have downloaded copies. Closing exposure at the source cannot prove remote deletions. Report known vs. unknown clearly.

## 44. Common anti-patterns

| Anti-pattern | Risk | Remediation |
|---|---|---|
| Reconciling by file count | Misses versions, permissions, retention | Match identity, metadata, and constraints |
| Trusting only a green backup dashboard | Blind to raw copies and expiries | Multi-surface copy inventory |
| Not seen via API = deleted | Missing permissions / partial scans | Coverage-aware states |
| Deleting source = deleting backups | Snapshots/logs survive | Restore gates and rotation |
| Deleting object key = wiping all versions | Noncurrent versions remain | Version-aware checks |
| Byte-identical copy = compliant | Wrong purpose or recipient | Policy context |
| Hashing phone = anonymous | Linkable | Controlled refs, risk review |
| Running scanner as raw-read admin | Expands access risk | Metadata-first least privilege |
| Ignoring restored permissions | Offboarded users regain access | Reapply current IAM |
| CDC replay ignoring tombstones | Resurrects deleted records | Current deletion registry |
| Excluding Unknowns from dashboards | Illusion of compliance | Explicit coverage denominators |
| Auto-deleting all orphans | Wipes evidence or needed backups | Owner/hold reviews |
| Holding everything indefinitely | Over-retention | Scoped holds and reviews |
| Skipping test/CI/logs in scans | Hidden raw copies | Full environment inventory |
| Storing full attachments in DLP evidence | Scanner spawns new copies | Evidence minimization |
| Scanning only current object versions | Misses noncurrent versions | Provider version inventory |
| Checking only ACL strings | Misses group/guest effective grants | Effective ACL evaluation |
| Comparing source and replica instantaneously | False drift from async lag | Watermarks and lag budgets |
| Ignoring chronic replication lag | Masks availability risk | Bounded convergence windows |
| Ignoring backup chain dependencies | Restores fail | Recovery tests |
| Never testing KMS key recovery | Encrypted bytes unusable | Key recovery controls |
| Full payload scans daily | High cost, privilege, overcollection | Tiered risk-based scanning |
| Ledger lacks provenance/version | Cannot explain mismatches | Evidence refs and versions |
| Skipping reverse discovered → ledger checks | Misses orphans | Reverse reconciliation |
| Partner email confirmation = absolute proof | Unverified external scope | Evidence tiers |
| Dead connector yet run stays green | Silent blind spots | Health/coverage gating |
| Untracked temporary restores | Raw copies linger | TTLs and registries |
| Drift findings with no owner | Unremediated backlog | Ownership workflows and SLAs |
| Cold archives/datasets left with auto retention | Wrong duration | Schedules and triggers |
| Computing checksums to prove deletion | Hashes prove zero erasure | Provider deletion verification |
| Rolling back via raw restore on cleanup error | Multiplies bad copies | Idempotent remediation |

## 45. Scenario-based exercises

### Scenario A — Backup succeeds yet part of the chain is missing

The backup dashboard shows Success, yet restore tests fail due to a missing incremental chunk.

**Question:** Why is reconciliation needed beyond counting job completions?

**Hint:** Dependencies, manifests, integrity, and RPO/RTO recoverability matter; job status alone is insufficient.

### Scenario B — Search index retains a deleted record

An order has a deletion tombstone at the source, yet search keeps returning customer contacts a week later.

**Question:** What is the drift category and required fix?

**Hint:** `DELETION_NOT_PROPAGATED` / stale derived copy; contain serving, purge/fix index propagation, and test restores.

### Scenario C — Are multiple copies always wrong?

An order validly holds a primary record, read replica, backups, and archived compliance evidence.

**Question:** Should all of them be collapsed into one copy?

**Hint:** Not by default. Review purpose, retention, C/I/A, and recovery; eliminate only redundant or non-compliant copies.

### Scenario D — Scanner returns zero objects

A cloud connector scan returns empty results, yet audit logs show HTTP 403 due to expired credentials.

**Question:** Should the report mark the bucket clean?

**Hint:** `UNKNOWN_COVERAGE`, absence unverified; restore scoped access and rerun.

### Scenario E — Snapshot under legal hold

An automated job flags an “expired” object and attempts to delete an immutable snapshot under a valid hold.

**Question:** What must be checked?

**Hint:** Scope, authority, active holds, and retention—never bypass; re-evaluate only upon hold release.

### Scenario F — Export transferred to partner

The internal cloud object was deleted, yet the partner has not confirmed disposal while a stakeholder wants a “deleted everywhere” report.

**Question:** What is the valid conclusion?

**Hint:** Managed in-scope copies verified; external copies pending/unknown—never promise universal erasure.

### Scenario G — Test database holds raw contacts

A QA environment uses a production DB clone for debugging, exposing raw phones beyond its TTL.

**Question:** What does reconciliation detect and how should it respond?

**Hint:** `UNEXPECTED` / `SENSITIVE_COPY` / `RETENTION_DRIFT`; contain, assign owner, delete/sanitize per policy, and fix test provisioning.

### Scenario H — Lagging read replica

A source commit just completed, replica lag sits within a few seconds' budget, and a mismatch flags.

**Question:** Should this be reported as data loss?

**Hint:** No; check watermarks, approved convergence budgets, and recheck. Escalate only if it breaches budget.

### Scenario I — Comparing hashes across representations

An encrypted backup and a raw export share business contents yet differ byte-for-byte; an engineer proposes matching everything by file hash.

**Question:** Why is that flawed?

**Hint:** Byte hashes diverge under representation/compression/encryption changes; match via lineage, manifests, and projections rather than digests alone.

### Scenario J — Restoring an old backup

A test restore brings deleted records and stale ACLs into a broadly accessible staging app.

**Question:** Which controls are missing?

**Hint:** Isolated restore gates, current tombstones, current labels/IAM, temporary copy TTLs, and pre-serving verification.

### Scenario K — Replica labeled Public

The source carries Restricted, while replica metadata was mapped to Public; content scanners found no patterns.

**Question:** Is it safe to treat the replica as compliant?

**Hint:** No. `LABEL_DRIFT` / `ACCESS_REVIEW`; trusted labels/purposes still govern, and scanner no-match never declassifies data.

### Scenario L — Run completed so claim full compliance

A reconciliation run completed with 20 Unknown locations and 3 pending deletion requests.

**Question:** How should results be reported?

**Hint:** `CompletedWithFindings` alongside coverage limitations—never declare 100% synchronized.

### Scenario M — Exact count of three copies, yet one is public

Policy expects primary, read replica, and backup; three objects exist, yet the backup is publicly readable.

**Question:** Why did count-based reconciliation fail?

**Hint:** Protection via ACLs, labels, and recipient boundaries matters just as much as identity and counts.

### Scenario N — Orphan copy missing from the ledger

A scanner spots an unknown object in a test bucket, yet the reconciliation loop iterates only over expected ledger entries.

**Question:** How should the algorithm be fixed?

**Hint:** Add an observed-to-ledger reverse join, stage unregistered discoveries, and trigger owner/policy review.

## 46. Design and operational checklist for data copy reconciliation

### 46.1. Governance and scope

- [ ] Data inventory, owners/stewards, record families, and approved purposes exist.
- [ ] Primary stores, replicas, backups/snapshots, object versions, caches/indexes, BI, exports, logs, test, and partner copies are mapped.
- [ ] Authoritative sources exist for business state, labels/C/I/A, retention, holds, deletion, and identity.
- [ ] Expected-state policies exist per copy category and representation.
- [ ] Desired criteria distinguish required, permitted, expired/forbidden, and review-required states.
- [ ] Missing observation is never equated with non-existence.
- [ ] Unobservable scanner blind spots are explicitly mapped.

### 46.2. Copy ledger and drift detection

- [ ] Copy identity covers scope, tenant, `assetRef`, version, and lineage.
- [ ] Metadata/references avoid raw phones, secrets, and unnecessary payloads.
- [ ] Observations record connector identity, timestamp, watermark, and coverage.
- [ ] Full, partial, timeout, and permission-denied scans are clearly distinguished.
- [ ] Both expected-to-observed and observed-to-expected comparisons run to catch orphans.
- [ ] Separate checks enforce classification, ACLs, retention, integrity, and availability.
- [ ] Deduplication matches the proper unit of comparison without conflating versions with records.
- [ ] Unknown/Partial states are never hidden from reports.
- [ ] Expected/actual copy states and evidence refs support audit re-verification.

### 46.3. Backups, deletion, and restores

- [ ] Backup chains, manifests, key recoverability, and restore tests are tracked.
- [ ] Replica lag is measured using native watermarks and budgets.
- [ ] Object storage uses version-aware inventories and provider semantics.
- [ ] Expired copies undergo retention/hold evaluation prior to deletion.
- [ ] Legal holds capture scope, authority, review dates, and release rules.
- [ ] Tombstone/deletion registries are durable and recoverable.
- [ ] Search/cache/BI/exports enforce deletion-propagation checks.
- [ ] Backups follow rotation and restore restrictions per policy without claiming unsupported erasure.
- [ ] Restores/replays run isolated and reapply labels, ACLs, deletions, and corrections before serving.
- [ ] Temporary restores carry TTLs and cleanup verification.

### 46.4. Security, remediation, and evidence

- [ ] Scanner principals follow least privilege and metadata-first design.
- [ ] Raw data never appears in dashboards, normal logs, or metrics.
- [ ] Separation of duties separates detection from destructive actions.
- [ ] Live holds, retention, and authority are rechecked before `DELETE`.
- [ ] High-risk access drift triggers rapid containment per incident policy.
- [ ] Remediation is idempotent with retries, owners, escalation, and outcome verification.
- [ ] Partner/recipient copies capture request/response evidence and explicit scope limits.
- [ ] Deletion/restore workflows never re-spawn unauthorized raw copies.
- [ ] Evidence/ledgers follow access controls, retention, and deletion lifecycles.
- [ ] Hashes, 404s, or API Accepted responses are never misreported as universal erasure.

### 46.5. Testing and operations

- [ ] Unit/integration/E2E tests run with synthetic data.
- [ ] Tests cover full, partial, offline, and permission-denied connectors.
- [ ] Tests cover backup chain gaps, corrupted manifests, and lost KMS keys.
- [ ] Tests verify eventual consistency, watermarks, and over-budget lag.
- [ ] Tests cover source deletion plus index/cache/backup restoration.
- [ ] Tests cover object versions, replication, and WORM/holds.
- [ ] Tests verify ACL inheritance, guest groups, and cross-tenant denials.
- [ ] Tests catch unregistered unexpected copies and ledger drift.
- [ ] Metrics track coverage, freshness, unknowns, remediation lag, and false confidence.
- [ ] Owners and runbooks exist for high-risk drift and incidents.
- [ ] Periodic reviews run whenever schemas, providers, keys, retention, or recipients change.
- [ ] Reports document actual outcomes, scan scope, and verified limitations.

---

**Key takeaway:** **Data copy reconciliation** compares what **must exist, may exist, or must be deleted** against **what is actually observed and verified** for every copy class—alongside labels, permissions, versions, integrity, retention, and obligations. **Backup presence does not equal restorability; source deletion does not erase derived copies; zero scanner hits do not prove a copy is gone.** Doing this right requires **inventory/lineage, expected-state policies, coverage-aware observations, bidirectional matching, authorized remediation, deletion tombstones, and restore gates**. Claim success **only within evidenced scope**, surface Unknown/Held/Pending/External states candidly, and prioritize preventing unnecessary raw copies upstream.
