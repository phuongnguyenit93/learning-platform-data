# Evidence of Deletion Completion

Within the **Data Deletion and Disposal** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, a critical question is: **what evidence lets an organization assert that a personal data deletion activity executed accurately within scope?** A “Delete successful” banner, a single log line, or an acknowledgment email does not necessarily prove data was handled across databases, files, caches, backups, analytics systems, and relevant recipients.

Suppose a learner requests erasure of a profile set under applicable rights. The app changes account status to **deleted**, the API returns success, and the UI stops showing the data. However, submitted files may linger in object storage, progress may stay in search indexes, report tables may sit in the data warehouse, snapshots may remain under separate backup schedules, and a certificate-printing partner has not confirmed handling its received copies. Claiming **“all data has been completely deleted everywhere”** in that situation exceeds what the system proved.

Conversely, certain records may require limited retention due to **legal obligations, certification records, disputes, or valid exceptions**. Completing a deletion request in that context may combine **deleting what must go, restricting what stays, handling copies, informing the requester under law, and explicitly documenting exceptions**—never forcing systems to destroy mandatory evidence just to achieve a single “success” flag.

**Deletion completion evidence** is a governed, sourced, and reconcilable set of traces proving that **the deletion decision has valid grounds, scope was defined, actions executed, outcomes were verified, and exceptions and copies are handled or tracked under proper conditions**. The goal is **honesty and accountability detailed enough for audits, without turning the evidence store into a new copy of the deleted data itself**.

> **Central Principle:** “Requested,” “queued,” “command executed,” “service reported success,” “reconciled per destination,” and “case closed on valid grounds” are distinct states. Sound evidence states **what was verified, by what method, from which source, when, within what scope, and what remains unverifiable**.

This content connects across the entire **SECURITY_DATA_PROTECTION_PRIVACY** scope: purpose specification and storage limitation, data minimization, transparency, subject rights, **Privacy by Design**, sharing and recipients, retention/deletion, copy protection, and impact assessments.

**Legal Note:** Erasure rights, retention exceptions, evidentiary standards, response deadlines, audit retention, recipient obligations, and disposal techniques depend on **law, roles, contracts, sector, data, and context**. This lesson outlines reference governance and engineering models without establishing a universal statutory deadline or certification format.

## 1. Learning Objectives

After studying this lesson, learners will be able to:

1. Distinguish **deletion requests, scope decisions, delete commands, execution outcomes, verification, and case closure**.
2. Explain **logical delete, physical delete, secure disposal, cryptographic erasure, anonymization, de-indexing, and revocation**.
3. Identify required evidence across **databases, object storage, search, caches, queues, warehouses, exports, vendors, devices, and backups/restores**.
4. Design **deletion manifests, operation IDs, policy versions, coverage inventories, receipts, and reconciliation records**.
5. Evaluate **evidence reliability** without inferring too much from HTTP 200s, hidden rows, API logs, or partner assurances.
6. Build **idempotent workflows, retries, partial-failure handling, late-arriving data, race conditions, and tombstones/ledgers**.
7. Handle **legal holds, retention obligations, processing restrictions, and partial deletions** under valid decisions.
8. Record **minimal evidence**, avoiding copying raw data, ID docs, payloads, or live tokens into audits.
9. Design **automated tests and acceptance evidence** covering deletion states, backup restores, and recipients.
10. Communicate accurately with data subjects and auditors regarding **completion scope and limits**.

## 2. Data Deletion Is Not a Single Event

A deletion journey may begin from:

- A verified and assessed **data subject rights request**.
- **Retention expiry** for a data category.
- **End of purpose**, contract termination, or course completion.
- **Withdrawal of choice** where the underlying processing basis genuinely ends.
- **Vendor offboarding** requiring data return/deletion.
- **Incidents or out-of-scope sharing** needing copy cleanup.
- **Excess data removal** under data minimization.
- **Device/storage disposal** per asset lifecycles.

Each trigger carries its own **authority, scope, conditions, and exceptions**. Never build one `deleteUser` function wiping everything indiscriminately without assessment.

### 2.1. Retention-Based Deletion Differs from Rights-Based Erasure

Retention jobs execute on **approved schedules**. Subject requests may require assessment **ahead of routine expiry**, yet can also hit valid exceptions. Both workflows can share adapters and evidence pipelines where appropriate, while maintaining **separate reason codes and decisions**.

### 2.2. Revoking Access Is Not Data Destruction

Certificates disappearing from the UI may result from **revoked access** while underlying bytes persist in storage. Completion reporting must state clearly whether deletion, hiding/restriction, or access termination occurred.

### 2.3. One Profile May Serve Multiple Purposes

A learner's email used for login, newsletters, and transaction proof may carry different schedules and conditions. **Deleting marketing copies** does not automatically delete an active login account; **retaining a narrow receipt** does not justify keeping all logs and coursework.

## 3. Assertion Levels That Must Be Separated

| Status Level | Evidence Can Support | Must Not Infer |
| --- | --- | --- |
| **RequestReceived** | A request/deletion signal arrived. | Requester holds authority or right to erase all fields. |
| **Validated** | Identity, scope, and conditions checked per workflow. | Data copies were processed. |
| **DecisionApproved** | Deletion or narrow retention decision recorded with grounds. | Deletion executed. |
| **Planned** | Deletion manifest and target list exist. | All systems received commands. |
| **Queued/RequestedDownstream** | Adapter, queue, or vendor accepted request. | Target data was deleted. |
| **ExecutionReported** | Job/API reported completion. | All rows, replicas, files, indexes vanished. |
| **VerifiedAtSource** | Appropriate source-level verification/reconciliation passed. | Vendors, backups, and out-of-scope copies verified. |
| **VerifiedAcrossInScopeSystems** | In-scope locations passed checks and exceptions documented. | Zero copies remain in uncontrolled places globally. |
| **ExceptionDocumented** | Conditionally retained or pending items explicitly stated. | Entire request denied or all duties finished. |
| **CaseClosedWithBasis** | Closure decision matches scope, evidence, and exceptions. | Zero future risk, disputes, or recoverable copies exist. |

Organizations need not adopt these exact names, yet **each state's semantics must be explicit and backed by evidence sources**.

## 4. Logical, Physical, Archival Deletion, and Physical Destruction

### 4.1. Logical Delete / Soft Delete

Setting flags like `deleted_at`, altering status, or hiding rows from queries. Suits certain workflows, yet **payloads remain in storage**, often persisting in backups, logs, and admin queries. Never treat this as physical destruction proof.

### 4.2. Physical Delete

Removing records or objects from storage engines via APIs/DBMSs. Yet **MVCC, compaction, storage replicas, snapshots, backups, and physical media** follow independent lifecycles. Never equate an SQL `DELETE` with erasing every byte on disk.

### 4.3. De-Indexing

Removing documents from search indexes, autocomplete, or caches. Necessary to **prevent resurfacing information**, yet **does not replace deleting sources, exports, or consumer data**.

### 4.4. Archival and Restriction of Processing

Moving data to low-access stores or holding under narrow duties remains **data storage**. Evidence must record **restricted retention and for what purpose**, never calling it deleted.

### 4.5. Anonymization

Transforming data so individuals are no longer identifiable under applicable standards and context may be valid under certain policies. However, **dropping names or hashing emails is not automatically anonymous**; assess re-identification and auxiliary linkage.

### 4.6. Cryptographic Erasure

If data was properly encrypted and **decryption keys are destroyed under a verifiable design**, rendering ciphertext unreadable can support data disposal per appropriate technical standards. However, examine **plaintext copies, key copies, key rotation/backups, shared keys, key escrow, recreation paths, and external flows**. Never claim crypto-erasure completed merely by deleting a key alias.

### 4.7. Physical Destruction

For drives, devices, tapes, or paper records, apply **secure erase, media destruction, or media sanitization** matching asset type and approved standards/procedures. Destruction certificates and asset reconciliations may be needed, yet **a drive certificate never proves cloud copies are gone**.

## 5. What Must Evidence Prove?

An accountable record should answer:

1. **Why delete:** rights request, retention expiry, purpose end, incident, or other order?
2. **Who decided:** which competent organization/role/actor?
3. **Which subject and data:** references, datasets, purposes, field types, and scope?
4. **Under what conditions:** rights, policies, retention duties, or exceptions?
5. **From which systems:** sources, replicas, caches, BI, vendors, backups?
6. **What action:** revoke, logical delete, purge, anonymize, key destruction, destroy device?
7. **When:** requested, planned, executed, verified, exception review?
8. **What outcome:** item/object counts, successful scope, failures, and pending items?
9. **Who verified:** technical sources, recipient attestations, independent audits?
10. **Where evidence came from:** event IDs, manifests, config snapshots, logs, and receipts?
11. **What remains retained:** scope, purpose, authority, timelines/reviews?
12. **Which copies or transfer paths remain unverifiable?**
13. **When was closure authorized and by whom?**
14. **How can minimal proof be rechecked and recovered** without recreating deleted data?

### 5.1. Never Confuse “A's Data” with All Data in One Record

A's assignment file may contain B's info; a certificate may tie to transactions or credentialing duties. Deletion decisions must **evaluate overlapping scope and others' rights**, never blindly wiping everything sharing one ID.

### 5.2. Never Infer Scope Completion from Status Codes

“Database DELETE 1 row” may hold for one source row without addressing **files, events, indexes, vendors, or backups**. Evidence must present **the list of mandatory locations and per-location results**.

## 6. Classifying Evidence by Source

| Source | Supports Concluding | Limitation |
| --- | --- | --- |
| **Deletion decision / retention policy** | Why and what scope was approved. | Does not prove execution ran. |
| **Job execution log** | System reported running a job. | May partially fail or mislog. |
| **DB verification query / result** | Records absent within checked query scope. | Does not prove physical media, snapshots, or vendors. |
| **Object storage delete/version audit** | Objects/versions handled per API and policy. | Delete markers may leave older versions. |
| **Cache/index purge result** | Caches/indexes handled per API/reconciliation. | Excludes other replicas or user downloads. |
| **Queue/consumer ACK** | Consumer accepted/reported processing command. | ACKs may reflect queue receipt, not completion. |
| **Vendor deletion attestation** | Recipient confirmed per signed/stated scope. | Check scope, source, independence, and exceptions. |
| **Media destruction certificate** | Disposal vendor reported destroying listed assets. | Proves nothing about cloud or other devices. |
| **Cryptographic key destruction event** | A key operation occurred. | Must verify key scope, replicas, and plaintext. |
| **Restore drill** | Restored copy reapplied deletions/restrictions in tests. | Does not cover every rare snapshot/scenario. |
| **Independent audit/reconciliation** | Reconciled multiple sources per audit scope. | Must state methodology and limits. |

### 6.1. Stronger Evidence via Cross-Verification

For high-risk operations, logs from the deleting service alone are insufficient. Combining **request/decision → deletion manifest → adapter results → verification → reconciliation/recipient acknowledgment** cuts false conclusions.

### 6.2. Immutable Logs Can Still Record Wrong Facts

Tamper-proof logs can still store inaccurate entries caused by producer bugs. **Tamper resistance** preserves history; it does not prove data vanished. Verify underlying logic and real sources.

## 7. Units of Measure: People, Records, Fields, and Copies

One request to delete Person A's profile may span:

- One **data subject**.
- Multiple accounts/aliases or historical learner IDs.
- Hundreds of records across classes and courses.
- Multiple fields serving distinct purposes.
- Large attachments.
- Events across search/queues/logs.
- Batches exported to vendors.
- Periodic backup snapshots.

Never equate **120 rows processed** with **all data of one person handled** without verifying mappings. Likewise, deleting a folder does not prove every **object version** inside was addressed.

### 7.1. Define Meaningful Counts

Distinguish **requested records, eligible records, matched records, deleted records, skipped-by-hold records, pending records, failed records, and distinct subjects**. Prior deletions can yield `matched=0`, which **must be interpreted against state and source**, never assumed universally as error or total success.

### 7.2. Before-and-After Reconciliation

Query using **identical scope, privileges, and consistency models** to avoid apples-to-oranges comparisons. For eventually consistent stores, **poll/verify post-convergence** of replicas/indexes.

### 7.3. Never Archive Full PII Lists for Reconciliation

Keeping lists of full names/emails inside audits recreates deletable data. Prefer **scoped references, protected manifests, counts, appropriate digests, and payload-free checks**.

## 8. Data Maps and Deletion Dependencies

Before claiming completion, ensure **data lineage/asset inventories** cover relevant locations:

| Potential Data Location | Questions to Ask |
| --- | --- |
| Primary database | Which rows/fields can be handled; are holds active? |
| Read replica | How far have delete commands replicated? |
| Object storage | Objects, versions, multipart/temp copies, metadata? |
| Search index | Do search results and indexed docs remain? |
| Cache/CDN | TTLs, invalidation, cache keys, edge/offline copies? |
| Event bus/queue/DLQ | Payloads, retries, replays, consumer retention? |
| Data warehouse/BI | Raw, transformed, views, notebooks, exports? |
| Logs/APM/SIEM | Raw PII present; separate retention/conditions? |
| AI/ML | Prompts, embeddings, features, eval sets, model artifacts? |
| Vendors/processors | Which recipients held data; confirmations received? |
| Client/offline | User downloads, managed vs. unmanaged devices? |
| Backups/archives/DR | Snapshots, keys, restore workflows, expiry schedules? |
| Paper records / hardware | Asset IDs, disposal vendors, custody, outcomes? |

### 8.1. “Not in Inventory” Differs from “Does Not Exist”

New services, shadow IT, ad-hoc notebooks, or unlisted vendors may still hold data. Where coverage is incomplete, report **unverified gaps** instead of `verified = true`.

### 8.2. Data Sharing and Deletion Evidence Are Tightly Coupled

Sharing registers help identify **recipients, delivered batches, data scopes, and contracts**. Yet sharing approval does not prove a recipient actually received data; base deletion tasks on **actual transfer evidence** and applicable duties.

### 8.3. Data Minimization Shrinks Deletion Burden

If raw coursework never goes to analytics, fewer copies need purging later. **Minimizing collection and sharing upfront** is the strongest defense against incomplete deletion.

## 9. Lifecycle of a Deletion Case

A workflow may track:

1. **Received:** request or retention trigger logged.
2. **Verified/Qualified:** identity, authority, and conditions checked.
3. **DecisionRecorded:** deletion, restriction/exception retention, scope, and grounds decided.
4. **ScopeDiscovered:** datasets, copies, recipients, and lineage mapped.
5. **ManifestPrepared:** scoped, per-system command list built.
6. **ExecutionQueued:** each adapter receives task/operation ID.
7. **ExecutionReported:** adapters report exact outcomes.
8. **VerificationPending:** awaiting consistency, reconciliation, or recipients.
9. **PartiallyVerified:** some targets verified, others pending/exception.
10. **ExceptionReviewed:** valid retentions or uncontrollable parts documented with reasons.
11. **EvidenceReconciled:** per-location outcomes aggregated by confidence level.
12. **ClosedWithBasis:** authorized owner closes per criteria and scope.

### 9.1. Terminal States Must Be Unambiguous

Use **CompletedWithinScope**, **CompletedWithDocumentedExceptions**, **PartiallyCompletedNeedsAction**, or equivalents instead of one global `deleted=true` flag.

### 9.2. Never Close Merely Because Retries Timed Out

A downstream unresponsive past SLA stays **pending/escalated**. Elapsed wait time never proves data disappeared.

### 9.3. Cases May Close Without Deleting Validly Retained Items

A rights case can resolve via **deleting eligible parts and restricting/explaining retained duties** per law—distinguishing **decision completion** from “deleted all.”

## 10. What Is a Deletion Manifest?

A **deletion manifest** specifies **targets and required handling** per policy/decision, system, data, purpose, and scope. It serves as protected metadata/inventory without storing full personal values.

### 10.1. Fields to Consider

- **case_id**: originating request/event.
- **operation_id**: idempotent execution identifier.
- **manifest_id/version**: versioned target list.
- **reason/type**: DSAR, retention, vendor exit, minimization, incident.
- **decision_ref**: authoritative decision.
- **policy_id/version**: retention/privacy rule and action.
- **scope**: data categories, purposes, subject reference, dataset/time window.
- **targets**: services, stores, indexes, queues, object/field sets.
- **hold exclusions**: validly preserved scope.
- **expected action**: purge, restrict, anonymize, revoke, crypto-erasure.
- **recipient requirements**: relevant vendors and request mechanisms.
- **verification method**: queries, digests, status checks, attestations, restore tests.
- **expiry/review**: handling/reconciliation schedule.
- **owner**: operator and closure authority.

### 10.2. Manifests Must Be Versioned

Mid-flight discovery of an extra warehouse or vendor requires **appending targets/corrections with audit trails**, never rewriting old manifest history to pretend everything was known upfront.

### 10.3. Never Use Public Filenames or Live Tokens as Sufficient Proof

Filenames holding names/emails or active download links must not be duplicated into audits. Use **access-controlled, scoped safe references**.

## 11. Sample YAML Schema for a Deletion Case

All data below is synthetic. Statuses illustrate **varying completion tiers**, not claims of real actions.

~~~yaml
deletion_case:
  case_id: DEL-DEMO-2026-007
  case_type: approved_subject_request
  status: partial_verification_pending
  data_subject:
    reference: scoped_subject_token_07
    identity_verification_ref: authorized_review_demo
  decision:
    decision_id: DECISION-DEMO-007
    approved_scope: learner_optional_activity_history
    policy_id: privacy_disposal_policy_v1
    legal_hold_review: completed
    exclusions:
      - category: certificate_record
        handling: retain_restricted_as_approved
        decision_ref: CERT-REVIEW-DEMO
  manifest:
    id: MANIFEST-DEL-DEMO-007
    version: 2
    field_set_ref: optional_activity_fields_v1
    target_count: 4
  operations:
    - target: primary_activity_db
      action: physical_delete
      operation_id: OP-DB-DEMO-007
      state: execution_reported
      verification: verified_absent_in_approved_scope
    - target: search_index
      action: deindex
      operation_id: OP-SEARCH-DEMO-007
      state: execution_reported
      verification: verified_absent_in_approved_scope
    - target: analytics_warehouse
      action: delete_scoped_rows
      operation_id: OP-WH-DEMO-007
      state: retry_pending
      verification: not_yet_verified
    - target: backup_lifecycle
      action: expire_under_approved_backup_schedule
      operation_id: OP-BACKUP-DEMO-007
      state: governed_by_backup_policy
      verification: restore_replay_test_required
  evidence:
    recorded_at_utc: "2026-11-30T03:00:00Z"
    evidence_refs:
      - EV-DB-DEMO-007
      - EV-SEARCH-DEMO-007
    raw_personal_data_logged: false
    reconciliation_status: pending_warehouse
  closure:
    eligible: false
    reason: downstream_verification_incomplete
~~~

**How to read:** Database and index show verified traces within scope, warehouse awaits retry, backups follow separate schedule/safeguards, and certificates are restricted under a hypothetical decision. Thus **“all data deleted” cannot be claimed**. Statuses evolve after reconciliation and authorized rulings.

## 12. Evidence in Databases and Replicas

### 12.1. Running Commands Differs from Confirming Outcomes

A successful SQL `DELETE` reflects rows affected per engine/transaction. Account for **commits, read replicas, materialized views, CDC, triggers, archives, WAL/snapshots, and backups** per architecture.

### 12.2. Verify with Scoped Queries

Verification queries must use **approved identifiers/scoping** matching tenant, purpose, and permissions. Never query a locally colliding user ID and assume all of that person's data vanished.

### 12.3. Eventual Consistency

Replicas lag. Divergence between primary and replicas at an instant forbids claiming replica deletion. Verify **beyond justified consistency windows**, tracking lag and errors.

### 12.4. Foreign Keys / Cascades

Cascade deletes clear child rows yet risk **wiping others' data or mandatory evidence**. Test both positive and negative scopes rather than trusting affected row counts.

### 12.5. Records in Historical Tables

Temporal tables, change histories, or audit tables keep old values. Govern **historical and audit data separately** rather than treating current-table deletes as wiping all traces.

## 13. Evidence in Object Storage and Files

A submitted file may exist as **current object, versions, thumbnails, previews, transcoded formats, multipart uploads, exports, and recipient files**.

### 13.1. Delete Markers Rarely Destroy Versions

Versioned buckets create delete markers returning 404 on unversioned reads while **prior versions remain**. Evidence must cover **versioning configs, retention/locks, lifecycles, and version scopes**.

### 13.2. Multipart and Temp Files

Processed files spawn **upload parts, thumbnails, transcodes, OCR/search text, and preview caches**. Manifests must track derived copies, not just initial keys.

### 13.3. Limited Role of File Hashes

Hashes confirm **which exact object or version was handled** against trusted records, yet never prove universal deletion everywhere. Never store **direct hashes of low-entropy identifiers** where freely probeable.

### 13.4. Files on User Devices

Copies downloaded to unmanaged devices sit beyond direct technical deletion. **State realistic bounds, recipient duties, and controls** without claiming full device control.

## 14. Caches, CDNs, and Search Indexes

### 14.1. UI Hiding Is Insufficient

Hidden accounts can still surface via **APIs, search, caches, autocomplete, or CDNs**. Evidence must probe **actual data-serving points**, not just UI screens.

### 14.2. Cache Keys and User Isolation

Caches shared across users/tenants can leak stale data post-source deletion. Tests must check **per-user/tenant keys, TTLs, invalidation, and shared-device login/logout**.

### 14.3. CDN Edges and Purges

Accepted CDN purges propagate eventually. Separate **purge requested, provider accepted, observed invalidation, and expiry** with matching caveats.

### 14.4. Search May Store Data Absent from Sources

Search indexes retain **snippets, embeddings, suggestions/autocomplete, and field copies**. Deleting main docs does not guarantee derived forms vanished.

### 14.5. When Only Restricting Processing

If records stay for another purpose, **de-index from search/analytics or drop permissions** without wiping source rows. Evidence must state **restriction/de-index**, never physical deletion.

## 15. Queues, Streams, Dead-Letters, and Late-Arriving Data

Distributed systems may delete sources only to have **replayed old events** recreate records in warehouses or indexes.

### 15.1. Data Resurrection Paths

- Lagging consumers processing old events.
- Queues retrying pre-deletion messages.
- Dead-letter queues replayed during bug fixes.
- CDC/ETL backfilling from old snapshots.
- Bulk imports re-introducing legacy rows.
- Late-synced AI inferences or caches.
- Vendors returning old reconciliation files auto-ingested by consumers.

### 15.2. Tombstones and Deletion Ledgers

**Bounded tombstones or ledgers** block re-ingestion from late events. Evaluate **purpose, minimal data, retention, permissions, and versioning** of markers to avoid creating indefinite tracking lists.

### 15.3. Event Ordering

When updates and deletes arrive out of order, resolve using **versions/sequences, trusted timestamps, event IDs, and policies**—never collector ingestion order alone.

### 15.4. Consumer Evidence Goes Beyond ACKs

Broker acceptance or consumer ACKs do not confirm index/warehouse updates. **Reconcile downstream state** against requested scope.

### 15.5. Retries Must Not Delete Newly Created Data

An old operation retrying after a user creates a fresh account must not delete **new out-of-scope records**. Idempotency must bind **resource generation, tenant, scope/version, and timestamps**, not just generic IDs.

## 16. Backups, Snapshots, and Post-Deletion Recovery

Backups demand **especially precise evidence wording**. Many backup tools disallow per-record edits or enforce retention/immutability by design. This does not waive personal data duties, though workflows differ from **live databases**.

### 16.1. Distinguishing Scopes

| Component | Verifiable Evidence | Must Not Claim |
| --- | --- | --- |
| Production primary | In-scope records/fields handled at live source. | All snapshots erased. |
| Read replica | Sync status and verification query outcomes. | Historical backups match. |
| Periodic snapshot | Snapshot IDs, retention schedule, access, expected expiry. | Instant per-record removal inside every snapshot. |
| Object archive / DR | Copies, locations, lifecycles, restore holders. | Zero plaintext exists elsewhere. |
| Encrypted backup | Encrypted under governed keys. | Crypto-erasure complete merely by rotating current keys. |
| Restore workflow | Reapplies deletion/hold state prior to serving. | All future restores guaranteed without ongoing controls. |

### 16.2. Expressing “Deleted at Primary, Snapshots on Schedule” Properly

When backups persist temporarily under valid schedules/safeguards, records should document:

- Which backups/snapshots are in scope.
- What data types may exist inside.
- Retention grounds and governing decisions.
- Who holds restore or read permissions.
- Expiry cycles and disposal mechanics.
- How deleted data is **blocked from re-serving or downstream sync** post-restore.
- Test evidence, outcomes, and guarantees lacking.
- Owners and review schedules.

Never abbreviate to **“completely deleted from all backups”** without matching proof.

### 16.3. Restore Gates

When recovering snapshots holding old data:

1. Identify snapshot/version and potential deleted-data scope.
2. Restore into controlled environments isolated from consumers.
3. Read current **deletion ledger/restriction state** reliably.
4. Reapply relevant deletions/restrictions or approved equivalents.
5. Verify states, permissions, indexes, and downstream systems.
6. Open serving only after mandatory checks pass or approved exceptions apply.

### 16.4. Disaster Recovery Can Expand Regions

Off-region backups/replicas introduce **cross-border transfers, vendors, and subprocessors**. Deletion evidence must map exact copies and scopes, not one bucket label.

### 16.5. Test Restores with Synthetic Data

Seed synthetic subjects mixing deleted records and held records, run controlled restores, and verify **users never regain handled data**. Never use real profiles where synthetic data suffices.

## 17. Vendors, Processors, and Onward Sharing

Recipients may hold **files, events, logs, caches, backups, and subprocessors**. Post-source deletion, determine **duties over shared data** per law, contracts, and actual roles.

### 17.1. Steps for Instructing Recipients

1. Identify **recipient and contract version**.
2. Check sharing registers for exact data types/batches sent.
3. Define requested **deletion/restriction/return scope**.
4. Send via authenticated channels with request ID and agreed timelines/terms.
5. Track **request received** separately from **executed**.
6. Obtain attestations/receipts stating scope, sources, timestamps, and exceptions.
7. Reconcile missing outcomes, wrong data, missed subprocessors, or extra copies.
8. Log verified scope and unverifiable boundaries, escalating to owners when needed.

### 17.2. Sharing Approval Does Not Prove Recipient Holds Data

An authorized vendor that never pulled batches differs from one that downloaded files. Rely on **transfer events, access logs, receipts, and real evidence**, not contract lists alone.

### 17.3. Never Apply One “Deleted” Result Across All Vendors

One vendor may confirm **active data purged while scheduled backups remain**; another only **queued the request**. Record **exact evidence tiers and unknowns**.

### 17.4. Independent Recipients

Depending on legal roles, command rights vary toward independent controllers. Never assume blanket power to compel deletion everywhere; review **legal bases, agreements, notice duties, and subject rights**.

### 17.5. Uncooperative Vendors

Log **overdues, follow-up attempts, scope, liability, risk, and escalation paths**. Never mark `completed` simply because retries exhausted.

## 18. Certificates of Destruction and Deletion Attestations

Terms like **certificate of destruction**, **certificate of data deletion**, **attestation**, **completion report**, or **sanitization record** vary by vendor and asset. Titles alone carry no uniform legal weight or scope.

### 18.1. What Confirmations Should Clarify

- Issuing organization and certifying mechanism/person.
- Contract/request ID and timestamps.
- Data types, datasets, files/batches, or asset IDs.
- In-scope systems, regions, media, and recipients.
- Action: physical wipe, purge, crypto-erase, archive expiry, shred.
- Standards/procedures applied if any.
- Execution results and verification methods.
- Items **excluded**, especially backups/copies/other devices.
- Valid retention exceptions or pending items.
- Sources, versions, and reconciliation references if available.

### 18.2. Destroying One Drive Proves Nothing About All Data

A drive-shredding certificate reconciles **one hardware asset**, never proving cloud syncs, backups, other laptops, or vendors erased copies.

### 18.3. Issuers and Independence

Self-attestations by operators suit low-risk needs; high-risk scopes require **technical checks, audits, chain of custody, or independent verification**. Signatures alone are not full audit proof.

### 18.4. Avoid Demanding Formal Certificates per Micro-Record

Required certificate formats and standards depend on **systems, contracts, law, policies, and risk**. Routine clickstream purges rarely warrant per-event destruction certificates.

## 19. Hardware Disposal and Paper Records

Although focused on digital data, completion evidence spans **hard drives, laptops, mobile devices, backup tapes, and paper files**.

### 19.1. Chain of Custody

For assets handed to disposal vendors, track **asset IDs, serials/batches, conditions, handoff personnel, seals, processing sites, timestamps, and outcomes** commensurate with risk. Avoid listing every individual whose data sat on a drive when asset IDs suffice.

### 19.2. Match Methods to Media

Storage technologies differ across overwriting, secure erase, crypto-erase, and physical shredding. Base choices on **media, threat risk, and organizationally accepted standards/procedures**, never one command across SSDs, HDDs, tapes, and paper.

### 19.3. Reconcile Missing or Duplicate Assets

Disposal records must match **requested lists, received assets, processed assets, and exceptions**. If one drive is missing, never sign “100% assets destroyed” from an invoice total.

### 19.4. Off-Media Data

Shredding a laptop leaves cloud sync, email, support tools, and secondary devices untouched. Inspect **dataflows and access permissions** alongside hardware disposal.

### 19.5. Restrict Access to Disposal Records

Certificates contain staff info, contracts, addresses, and asset tags. Enforce **purpose, permissions, and retention**, avoiding broad exposure.

## 20. Retention Exceptions, Legal Holds, and Partial Deletion

Accurate completion evidence may state: **“erased fields within permitted scope; data Y retained restricted under duty Z; copy W pending verification.”** That is far more accurate than baseless all-or-nothing flags.

### 20.1. Components of a Valid Hold

- Hold ID and triggering event/basis.
- Authorized approver.
- Scope across **subjects, timeframes, fields, data, and systems**.
- Retention-only purpose and usage bans.
- Start date, owner, and review schedule.
- Release conditions and retention recalculation rules.
- Evidence of pre-deletion hold checks.
- Subject rights handling and communication under law.

### 20.2. Holds Must Not Expand Indefinitely

A complaint about Learner A's certificate never justifies holding **Class A's entire clickstream**, all corporate logs, or Learner B's records. Enforce **minimum scope**, never platform-wide `hold=true` flags without grounds.

### 20.3. Retention Never Grants Unrestricted Reuse

Records held for accountability may need **access limits and bans on ads, analytics, or AI**. Evidence should log restriction state, not solely retention dates.

### 20.4. Hold Release

Once holds end, **re-evaluate against original triggers and active approved policies**; never restart full retention clocks just because items sat under hold.

### 20.5. Request Resolution Differs from Running Every Delete Command

Rights requests may conclude by **erasing eligible parts and explaining valid retentions** under law. This is **case resolution**, never reported as “all copies permanently deleted.”

## 21. Deletion Evidence for AI and Inferred Data

AI apps generate **prompts, transcripts, embeddings, vector indexes, feature stores, caches, evaluation sets, traces, and models** linked to users.

### 21.1. Never Delete Conversations Only in the UI

If chats reached model providers, APMs, or vector DBs, identify **in-scope copies and recipient duties**. Frontend chat deletion proves nothing about downstream stores.

### 21.2. Embeddings Are Not Automatically Anonymous

Vectors can link back to documents/people, infer attributes, or match queries. Maintain classifications, index lineage, and scoped actions.

### 21.3. Practical Limits of Model Training

Deleting records from training sets does not strip their influence from checkpoints. Assess **model types, unlearning/retraining feasibility, legal/contract duties, and evaluated mitigations**. Never make absolute model-erasure promises without proof.

### 21.4. Inferred Outputs Are Also In Scope When Linkable

A predicted learning-outcome score may constitute personal data in context. Locate **feature tables, prediction outputs, dashboards, consumers, and logs**, not just inputs.

### 21.5. AI Partners

Vendors carry specific terms on **prompt retention, safety logs, model improvement, regions, subprocessors, and deletion APIs**. Bind evidence to exact **products, endpoints, versions, and terms**.

## 22. Cryptographic Erasure: Conditions and Verification

**Crypto-erasure** merits consideration where encrypted copies proliferate, yet only works if **threat models and key governance** support it.

### 22.1. Technical Conditions to Assess

1. In-scope data was **encrypted before storage** via suitable mechanisms.
2. Target keys/material are **genuinely required** to decrypt surviving copies.
3. Zero **plaintext copies** linger in caches, logs, exports, apps, or external vendors.
4. Zero **key backups, escrow, replicas, or derived keys** allow unintended decryption.
5. Keys are not shared across validly retained records, or key-isolation architecture applies.
6. Evidence confirms key material destruction and **unrecoverability** per accepted methods.
7. Compatibility with **legal duties, retention, and rights** is verified.
8. Scoped checks confirm outcomes at commensurate confidence.

### 22.2. Deleting a Key Alias Is Insufficient

Aliases or mappings may disappear while key material remains in backups/HSM replicas or plaintext survives. Evidence must come from **actual key services and data architectures**.

### 22.3. Protect Readable Access to Retained Data

If multiple users/records share one key, wiping it for User A destroys User B's mandatory records. Evaluate **key granularity** upfront.

### 22.4. Never Equate Crypto-Erasure with Physical Media Disposal

Crypto-erasure prevents ciphertext decryption under fitting threat models, yet does not destroy media or recall plaintext copies. Record **method, scope, and limits**.

## 23. Evidence and Protecting Personal Data Inside Audits

Evidence stores may capture **subject references, account IDs, IPs, rights data, staff names, and vendor info**, requiring their own privacy governance.

### 23.1. Log Only Enough for Accountability

Prefer:

- Case/operation IDs.
- Policy versions and decision references.
- Controlled datasets/categories, purposes, and scopes.
- Target system/recipient references.
- Outcomes, counts, statuses, and verification methods.
- Timestamps and source systems.
- Exception IDs, holds, and review schedules.
- Role- or ID-based owners/approvers.

### 23.2. Never Store Values Being Deleted

Avoid **emails, phone numbers, profiles, full files, prompts, raw bodies, or ID document photos** inside evidence unless separately justified and vetted.

### 23.3. Limit Ubiquitous Persistent Pseudonymous IDs

A token reused identically everywhere enables cross-system tracking. Use **case-scoped references, access-controlled keyed digests, or isolated mapping tables**, while still assessing identifiability and retention.

### 23.4. Hashes Do Not Self-Prove Safety

Hashed emails or phones fall to guessing over small value spaces. Never publish hash lists claiming anonymity.

### 23.5. Separate Retention for Evidence

Evidence requires **purpose, retention basis, timelines, owners, access controls, and end actions**—never immutable perpetuity merely because it is labeled audit.

### 23.6. Immutable Logs and Erasure Rights

Where audits require preservation, **minimize data at creation, enforce permissions, and restrict reuse** instead of trying to edit append-only histories later. Exact design follows real law and duties.

## 24. Provenance, Integrity, and Authenticity of Evidence

### 24.1. Provenance

Every event should record **originating system, version, actor/service, timestamp, operation ID, and asserted data**. Never let clients submit `verified=true` as truth.

### 24.2. Append-Only / Correction Events

Instead of silently flipping a `"failed"` log to `"success"`, emit **supplemental/correction events citing cause and source** where permitted, tracking who amended what and when.

### 24.3. Tamper Protection

Based on risk, combine **RBAC, write/delete separation, append-only/WORM stores, signatures/MACs, hash chains, independent audits, and retention-change alerts**.

### 24.4. Accurate Logs Still Miss Uncovered Systems

An intact audit store might **omit a vendor or secondary index**. Reconcile evidence against **target inventories**, not solely verifying integrity of recorded rows.

### 24.5. Clocks and Ordering

Event time differs from audit ingest time. Over queues, ACKs may arrive ahead of collector attempt logs. Rely on **correlation IDs, source timestamps, sequences, and versions**, not naive time sorting.

## 25. Confidence Levels and Assertion Boundaries

| Reference Tier | Potential Sources | Accurate Conclusion |
| --- | --- | --- |
| **Decision only** | Approval ticket or retention rule. | “Decided to process scope X.” |
| **Request accepted** | Gateway/queue accepted command. | “Received processing request.” |
| **Execution reported** | Adapter/job reported completion. | “Service X reported executing action Y.” |
| **Verified at target** | Query/scan/status check or fitting method. | “Verified at target X within tested scope and time.” |
| **Reconciled across scope** | Target list holds evidence/exceptions. | “Reconciled in-scope locations per approval.” |
| **Independent corroboration** | Independent test/audit or verified vendor proof. | “Additionally corroborated within scope Y.” |

This is an **interpretation ladder**, not legal certification. No single tier fits all data; high-risk systems demand stronger corroboration.

### 25.1. Field Names Do Not Create Confidence

Changing `verification_level` to `audited` lacking real audits adds zero assurance. Cite **methods, executors, limits, and outcomes**.

### 25.2. Never Equate “Not Found” with Deleted

Queries returning 0 due to missing privileges, bad filters, uninitialized indexes, or wrong-tenant targeting prove nothing. Validate **coverage, query logic, and permissions** with positive/negative controls.

### 25.3. Negative Verification Requires Positive Controls

Query a synthetic record **expected to persist** to verify the probe actually sees data. If both deleted and retained fixtures vanish, the query is broken—not the deletion successful.

## 26. End-to-End Deletion Reconciliation Architecture

Systems may employ:

- **Deletion intake:** receives triggers/rights requests.
- **Decision service:** determines scope, bases, holds, and exceptions.
- **Data catalog/lineage:** locates sources and copies.
- **Manifest builder:** builds versioned target/action lists.
- **Orchestrator:** dispatches jobs with operation IDs.
- **System adapters:** DB, object, cache, search, warehouse, vendor.
- **Verification layer:** checks per-adapter outcomes and consistency.
- **Evidence store:** source metadata, results, errors, exceptions.
- **Reconciliation engine:** aggregates cross-system statuses.
- **Backup restore gate:** stops post-restore resurrection.
- **Incident/escalation workflow:** handles pending, drift, and failures.
- **DSAR/Privacy interface:** issues compliant conclusions per rights.
- **Monitoring:** spots backlogs, orphan targets, and config drift.

### 26.1. Reference Flow Diagram

~~~mermaid
flowchart TD
    A["Rights request / retention expiry / incident"] --> B["Verify conditions + decide"]
    B --> C["Data catalog + subject/data lineage"]
    C --> D["Purpose- and scope-bound deletion manifest"]
    D --> E{"Holds/exceptions in scope?"}
    E -- "Yes" --> F["Restricted retention of valid subset + review"]
    E -- "No, or eligible subset" --> G["Orchestrator mints operation IDs"]
    G --> H["Databases / object storage"]
    G --> I["Indexes / caches / warehouses / queues"]
    G --> J["Vendors / recipients where applicable"]
    G --> K["Backup lifecycle + restore gate"]
    H --> L["Execution events + verification"]
    I --> L
    J --> L
    K --> L
    F --> M["Exception/retention evidence"]
    L --> N["Reconciliation engine"]
    M --> N
    N --> O{"All closure conditions satisfied?"}
    O -- "No" --> P["Partial / retry / escalate / review"]
    P --> G
    O -- "Yes" --> Q["Closure record with scope, sources, and limits"]
~~~

This diagram does not imply personal data **flows through the evidence store**. Adapters act inside managed data planes; evidence stores hold mainly **permissioned metadata and references**.

### 26.2. Never Let Orchestration Become Unlimited Authorization

Orchestrators must obey **authorized decision scopes**, preventing service accounts from wiping arbitrary tenants/sources merely via API access.

### 26.3. Multi-Step Execution Is Valid

Systems may need to **cut access immediately and purge on schedule**. That works under design/law when tracked with **explicit intermediate states**, never mislabeled complete physical deletion.

## 27. Pseudocode: Processing Deletion Commands and Evidence

~~~text
function processDeletionCase(caseId):
    request = loadCase(caseId)
    decision = loadApprovedScopedDecision(request)

    if decision is missing:
        return HOLD_FOR_AUTHORIZED_REVIEW

    if not identityAndScopeValid(request, decision):
        return BLOCK_UNAUTHORIZED_ACTION

    manifest = buildVersionedManifest(
        approvedDataCategories = decision.dataCategories,
        approvedPurposes = decision.purposes,
        subjectScope = decision.subjectScope,
        affectedSystems = discoverCurrentLineage(decision)
    )

    holds = findActiveScopedHolds(manifest)
    plan = splitIntoEligibleAndRestrictedScopes(manifest, holds)

    for target in plan.eligibleTargets:
        operation = upsertIdempotentOperation(
            caseId, manifest.version, target.identityAndGeneration
        )

        if operation.isAlreadyVerified:
            continue

        outcome = invokeTargetAdapter(operation, target)

        appendMinimalEvidenceEvent({
            case_ref: caseId,
            manifest_ref: manifest.id,
            operation_ref: operation.id,
            target_ref: target.safeReference,
            action: target.action,
            execution_state: outcome.exactState,
            source: outcome.sourceId,
            timestamp: outcome.eventTime
        })

        if outcome.requiresVerification:
            scheduleTargetVerification(operation, outcome)

    reconciliation = reconcileTargetResults(
        manifest = manifest,
        holdScopes = plan.restrictedScopes,
        adapterEvidence = readAuthorizedEvidence(caseId),
        backupRestoreRules = loadApprovedRestoreSafeguards()
    )

    if reconciliation.hasUnknownOrFailedRequiredTargets:
        return PARTIAL_OR_PENDING_WITH_DETAILS

    if not closureConditionsSatisfied(decision, reconciliation):
        return HOLD_FOR_CLOSURE_REVIEW

    recordClosureWithEvidenceAndLimitations(caseId, reconciliation)
    return CLOSED_WITH_GROUNDED_SCOPE
~~~

### 27.1. Pseudocode Cannot Deploy Verbatim to Production

Implement real authentication, transactions, concurrency, resource generation, tenant authorization, integrity, retention, queue delivery, DPAs, and legal reviews. This is a **framework translating privacy rules into testable controls**, never an auto-delete script for live data.

### 27.2. Idempotency Goes Beyond Safe Retries

Retrying the same operation ID must lock onto **dataset, record generation, version, and scope**, avoiding deleting newer records created post-deletion.

### 27.3. Never Flip Unknown to Success

Disconnected adapters may or may not have run. Mark **unknown/pending reconciliation**, verify target states, and retry safely.

### 27.4. ClosedWithBasis Does Not Mean NoDataAnywhere

Cases close when **mandatory steps finish and valid exceptions/limits are documented per policy**, without guaranteeing absence on uncontrolled personal devices.

## 28. Race Conditions and New Data Created Mid-Deletion

### 28.1. Objects Updated During Deletion

Purging a profile while another API logs fresh activity creates inconsistent outcomes. Use **write freezes, scope snapshots, generation IDs, transactions, event versions, or gates** per system.

### 28.2. Late Imports

Previously exported partner CSVs may be re-imported post-erasure request. Where re-ingestion is disallowed, enforce **anti-resurrection checks at import**, not just past deletion runs.

### 28.3. Policy Changes Mid-Job

Decisions approved under policy v1 may become invalid if laws/holds shift pre-deletion. Define **recheck points, decision states, and change-handling logic**.

### 28.4. Concurrent Retention Jobs and DSARs

Both may target one record. Use **idempotency, scope compatibility, and reason tracking** to prevent false errors or accidental erasure of held docs.

### 28.5. Never Run Disruptive Tests on Production

Race testing requires **synthetic data/tenants, isolated environments, mocked clocks, and barriers**—never unauthorized bulk-delete traffic on live systems.

## 29. Cases of Insufficient Evidence

When gaps exist, **state them accurately and open remediation**, never filling blanks by wishful thinking.

| Situation | Appropriate Conclusion | Action |
| --- | --- | --- |
| Delete API times out | Target execution unclear. | Reconcile, safely retry, and verify. |
| Audit store lacks events | Missing observability evidence. | Check logging coverage and target state. |
| Search returns 0 yet misses test record | Verification inconclusive. | Fix query/permissions and positive control. |
| Vendor replies “we will delete” | Only commitment/intake confirmed. | Request scoped results/attestation. |
| Backups have retention yet untested restore | Anti-resurrection unverified. | Test restore gates in authorized env. |
| One of ten systems unresponsive | Partial scope completion. | Log pending, owner, and escalation. |
| Legal hold lacks documentation | Basis/scope unclear. | Route to authorized review; avoid reckless delete. |
| Recipient missing from catalog | Inventory likely incomplete. | Data discovery and vendor mapping. |
| Crypto key alias deleted | Insufficient for crypto-erasure. | Inspect key material, replicas, and plaintext. |
| File deleted in UI yet versions remain | Only hid/removed current version. | Check versioning/lifecycles and disposal proof. |

### 29.1. Low Confidence Is Not a Reporting Sin

Recording **“unverifiable”** honestly protects the organization from false disclosures and spawns follow-up work. Real risk lies in **absolute claims lacking basis**.

### 29.2. Observations Are Time-Bounded

Tests at time T verify only tested scope at T—never proving **absence elsewhere or zero future re-ingestion**.

## 30. Minimal Per-Target Evidence Records

Adapter evidence omits raw payloads yet suffices to **bind exact operations and outcomes**.

### 30.1. Sample JSON Event

~~~json
{
  "evidence_id": "EVT-DELETE-DEMO-002",
  "case_ref": "DEL-DEMO-2026-007",
  "operation_ref": "OP-WH-DEMO-007",
  "manifest_ref": "MANIFEST-DEL-DEMO-007",
  "manifest_version": 2,
  "target": {
    "system_ref": "analytics_warehouse",
    "data_category": "optional_activity_history",
    "scope_ref": "approved_scope_07"
  },
  "action": "delete_scoped_rows",
  "event_type": "verification_report",
  "execution_state": "executed",
  "verification_state": "verified_absent_in_scope",
  "verification_method": "authorized_scoped_query_with_positive_control",
  "event_time_utc": "2026-11-30T03:30:00Z",
  "observed_at_utc": "2026-11-30T03:30:04Z",
  "actor_service": "retention_reconciler",
  "source_evidence_ref": "QUERY-VERIFY-DEMO-007",
  "raw_personal_data_logged": false,
  "limitations": [
    "backup_copies_governed_separately",
    "vendor_attestation_not_covered_by_this_event"
  ]
}
~~~

### 30.2. Never Claim Beyond Scope

This event verifies **warehouse under approved queries at that timestamp**, excluding backups and vendors. Preserve **limitations** when aggregating dashboards or answering users.

### 30.3. Personal-Data-Scoped Fields Still Need Governance

Even `scope_ref` may link to an individual. Audit stores need **permissions, purposes, retention, and reconciliation**, never serving as an all-staff learner lookup tool.

### 30.4. Event Schemas Evolve

Adding `verification_method` or `target_generation` requires **event versioning, contract tests, and consumer updates** so new dashboards do not misread legacy records.

## 31. Responsibility Allocation for Deletion Evidence

Across multi-component systems, **no single API owner can prove all data vanished**. Allocate duties by purpose, system, and verification capability.

| Role | Reference Responsibility |
| --- | --- |
| **Business / Product Owner** | Identifies ended purposes and target data; approves feature impacts per workflow. |
| **Data Owner** | Classifies data; confirms scope, datasets, and related copies. |
| **Privacy / Legal / DPO per org** | Determines rights, conditions, exceptions, response copy, and legal duties. |
| **Security** | Enforces execution rights, protects audits, vets disposal methods, investigates violations. |
| **Engineering** | Builds adapters, permissions, idempotency, manifests, and automated tests. |
| **Data / Analytics / AI Owner** | Handles warehouses, feature stores, embeddings, exports, and derivatives. |
| **SRE / Infrastructure** | Manages backups, restore gates, replicas, lifecycles, queues, monitoring, and ops errors. |
| **Vendor Management** | Maps recipients, contracts, subprocessors, and collects/verifies attestations. |
| **DSAR / Customer Support** | Intakes requests, runs proportionate verification, replies accurately, stores minimal proof. |
| **Authorized Approver** | Decides scope, holds, exceptions, and closure criteria. |
| **Independent Reviewer / Audit where needed** | Independently inspects methods and outcomes within assigned scope. |

### 31.1. Approvers Cannot Substitute for Technical Outcomes

A manager signing closure cannot turn a **pending** target verified. Technical evidence and governance decisions **link yet belong to distinct roles**.

### 31.2. Segregation of Duties for High-Risk Deletions

Service accounts with bulk-delete privileges risk wiping valid records. Enforce **approvals, dry-runs/previews, scoped grants, bulk safeguards, audits, and independent verification** by risk.

### 31.3. Hold Approvers Must Be Identifiable

Never let developers toggle `hold=true` to dodge cleanup. Holds need **legal basis, owners, review dates, scope, and authorized approval**.

## 32. System and Evidence Test Matrix

| Component | Test Scenario | Outcome / Evidence to Verify |
| --- | --- | --- |
| **Decision service** | Invalid or unauthorized request. | Zero out-of-scope runs; accurate decision/audit. |
| **Retention trigger** | One data class expires while another remains active. | Only eligible class handled. |
| **Multi-purpose record** | One field stays needed; another needs deletion. | Scoped split; neither over-retained nor over-deleted. |
| **Legal hold** | Valid hold covers one record. | Only held scope preserved and restricted. |
| **Hold release** | Hold ends past retention expiry. | Rules re-evaluated; deadlines not arbitrarily reset. |
| **Primary database** | `DELETE` succeeds then transaction rolls back. | Never marked verified while data persists. |
| **Read replica** | Replica lags and serves old rows. | Await/reconcile consistency; no premature closure. |
| **Object storage** | Delete marker leaves old versions. | Versioning configs and scope verified. |
| **Search / index** | Queries still return snippets/embeddings. | Zero out-of-purpose exposure post-handling. |
| **Cache / CDN** | Caches retain pre-purge copies. | Invalidation/TTLs and verification limits recorded. |
| **Queue / DLQ** | Stale events replay post-deletion. | Zero out-of-policy recreation. |
| **Warehouse** | Transformed table missed. | Data lineage, target verification, counts. |
| **AI** | Prompts deleted yet embeddings linger. | Scoped targets and recorded model limits. |
| **Vendor** | Only ACKs deletion request. | ACK ≠ execution; await attestation. |
| **Backup** | Restores snapshot predating deletion. | Deletion ledger reapplied prior to reopening. |
| **Crypto-erasure** | Key alias gone while key copies remain. | Refuses claiming erasure while preconditions fail. |
| **Media disposal** | One drive missing from batch. | Chain of custody and exception logged. |
| **Audit** | Logger writes full deleted payload. | Minimal evidence; zero PII duplication. |
| **Timeout / retry** | API times out yet target may have acted. | `Unknown` → reconciliation / idempotent retry. |
| **Concurrency** | New record created under same logical ID. | Generation/scope blocks deleting new record. |
| **Closure** | Mandatory target stays pending. | Refuses `all verified`. |
| **DSAR response** | Out-of-scope copies unverifiable. | States limits; avoids absolute promises. |

### 32.1. Positive and Negative Controls

To prove data X disappeared, verify synthetic data Y **still resolves when permitted**. If every query returns empty, permissions, indexes, or tests are broken.

### 32.2. Never Use Real Data Outside Authorized Scope

Use **fake tenants, synthetic datasets, canaries, and isolated environments**; never scan arbitrary user IDs or run unauthorized deletes in production.

### 32.3. Test Outcomes, Not Just Status Codes

HTTP 200 is insufficient. Inspect **records/fields, files/versions, indexes, caches, queues, adapter receipts, audits, and final states** per policy.

### 32.4. “Retained” Tests Must Also Pass

If held records get deleted, clearing other targets still fails the run. Tests must verify **zero out-of-scope deletion**.

## 33. Gherkin: Representative Scenarios

~~~gherkin
Feature: Scoped Evidence of Personal Data Deletion Completion

  Scenario: Request received but not yet approved
    Given user A submits a request to process profile A
    And scope and exception decisions do not yet exist
    When the system creates the case
    Then status is Received or UnderReview
    And data is not claimed deleted
    And bulk deletion without valid decisions is not executed

  Scenario: Primary deleted while index holds stale copy
    Given synthetic record A exists in primary and search index
    And deletion scope for A is approved
    When the primary adapter reports and verifies processing
    And the index has not confirmed document removal
    Then case status stays partial or pending
    And evidence separates primary from search
    And no all-copies-deleted message is sent

  Scenario: Object versioning leaves old versions
    Given a synthetic file has multiple object versions
    When the service writes a delete marker for the current version
    Then historical versions are not automatically recorded destroyed
    And appropriate actions or lifecycles open per policy
    And evidence captures which versions were checked

  Scenario: Legal hold covers only a subset
    Given a ticket contains files A and B
    And only file A falls under an authorized hold
    When the retention job evaluates the ticket
    Then file A is preserved under restriction per hold
    And file B is processed if eligible
    And evidence states per-part scope and review dates

  Scenario: Post-timeout retry does not delete new record
    Given an operation for record generation 1 was created
    And record generation 2 is later created with the same logical ID
    When the generation 1 operation retries
    Then out-of-scope generation 2 is untouched
    And outcomes log under the same operation ID and target version

  Scenario: Restore does not resurrect deleted data
    Given a synthetic backup holds a record already processed at primary
    And the active deletion ledger holds a scoped marker
    When restored into an isolated test environment
    Then data stays unexposed to consumers prior to state replay
    And markers reapply and outcomes verify
    And disallowed re-ingestion events do not fire

  Scenario: Vendor only acknowledged request receipt
    Given the system sends a scoped deletion request to an authorized recipient
    When the vendor returns a ticket receipt ACK
    Then evidence records request_received_by_vendor
    And does not automatically record data_deleted_by_vendor
    And an owner and outcome reconciliation schedule exist

  Scenario: Crypto-erasure with out-of-scope plaintext copy
    Given a key destruction event was logged
    And a plaintext file with identical data remains in export storage
    When the system evaluates completion
    Then full data destruction is not announced
    And the plaintext file is handled or logged as an exception
    And crypto-erasure conditions are verified per threat model

  Scenario: Audit does not recreate deleted data
    Given a synthetic profile meets deletion conditions
    When the deletion adapter logs outcomes
    Then the audit keeps only necessary approved metadata
    And raw files or excess personal details are not copied
    And results remain traceable via case and operation references

  Scenario: DSAR includes valid retention
    Given a decision orders partial deletion of learner data
    And minimal credential info falls under separate retention conditions
    When systems finish permitted deletions
    Then records state exact deleted and restricted-retained items
    And the rights response avoids claiming all data vanished

  Scenario: One target fails to respond
    Given four mandatory systems are listed in the manifest
    And three verify successfully
    When the fourth yields no reliable outcome
    Then the case does not transition to all targets verified
    And retry or escalation tasks are created
    And conclusion limitations are recorded

  Scenario: Negative probe lacks positive control
    Given a verification query returns empty results
    And the same query also fails to find an existing synthetic record
    When evaluating evidence quality
    Then verification is flagged inconclusive
    And deletion is not certified successful
~~~

Scenarios must be concrete against **approved policies, data contracts, and duties**. They never replace lawful determinations of what must be deleted or retained.

## 34. End-to-End Scenario: Deleting Learner Activity History

**Hypothetical Context:** Learner A finishes a course and requests erasing optional activity history. The organization determines **raw activities and certain recommendation data** are handled; **minimal credential records** sit under separate restricted retention per decision.

### 34.1. Involved Systems

- Account and progress database.
- Raw event store tracking learning behavior.
- Search index aiding lesson lookup.
- Reporting warehouse.
- Caches/queues and sync jobs.
- Embedding-based recommender service.
- Scheduled backup snapshots under valid lifecycle.
- Partner that received certificate files.

### 34.2. Never Use One “Delete All Learner” Command

Decisions must pinpoint **activities and inferred data to process**, while **protecting valid certificates**, other learners' records, and transaction obligations.

### 34.3. Illustrative Manifest

| Target | Action | Required Evidence | Simulated Status |
| --- | --- | --- | --- |
| Activity database | Purge scoped rows | Tenant/subject-scoped queries and counts. | Verified |
| Search index | Remove related docs | Search probes with controls. | Verified |
| Warehouse raw | Scoped delete | Adapter receipts and check queries. | Pending |
| AI embeddings | Delete linked vectors | Scoped vector IDs and probes. | Verified |
| Cache/queue | Invalidate and block replay | TTL/policy/replay tests. | Verified |
| Certificate ledger | Retain restricted | Decision/exemption and access tests. | Documented exception |
| Backup snapshots | Per policy and restore gate | Lifecycle + restore control proof. | Governed separately |
| Printing vendor | Check scope via sharing records | Vendor decision/receipt if applicable. | Review required |

### 34.4. Accurate vs. Inaccurate Conclusions

**Wrong:** “Account A vanished completely from all systems and vendors.”

**Better grounded:** “Verified handling of activity data across database, search, and embeddings within approved scope; warehouse awaits reconciliation. Certificate records stay restricted per assessed decision; backups and recipients follow separate processes.”

### 34.5. Why This Example Matters

It demonstrates **case resolution** combining policies, scope, adapter proof, exceptions, and pending items. Honest reporting showing pending items **beats false completion certificates**.

## 35. Partner Scenario: Deletion Confirmation Upon Contract End

**Context:** A certificate-printing contract expires. The vendor received multiple learner-list batches across file stores, ops emails, backups, and delivery subprocessors.

### 35.1. Requirements Before Closure

1. Identify which batches/files were actually handed over.
2. Check data categories, countries, recipients, and contract terms.
3. Determine return/delete duties and retention exceptions.
4. Send scoped, timestamped requests requiring replies.
5. Record **request receipt confirmation**.
6. Obtain **processed outcomes** naming data types, systems, copies, and timestamps.
7. Assess backup/subprocessor scope and exceptions.
8. Perform independent checks or method reconciliation where needed.
9. Record contract closure with limits and owners.

### 35.2. What Is Missing from “We Deleted It”?

It fails to name **which batches, systems, methods, backups, access, exceptions, or certifier**. Never guess those fields.

### 35.3. External Verification Limits

Organizations cannot always inspect vendor storage directly. Where deep verification is unavailable, state **evidence consists of scoped recipient attestation**, never pretending independent drive-level audits occurred.

### 35.4. When Vendors Are Unresponsive

Route into **vendor risk/escalation workflows**, assessing rights and legal impacts in context. Never mark `completed` merely because the contract ended.

## 36. Backup Scenario: Old Data Resurrects

**Context:** Source DB deleted Learner A's activity rows. Two weeks later an outage restores a pre-deletion snapshot. Consumers replay CDC events and push A into search.

### 36.1. Root Issues

- Backups kept historical state under valid retention.
- Restore workflows ignored the current deletion ledger.
- Consumers replayed data pre-verification.
- System held only stale primary-DB deletion evidence.
- Anti-**resurrection** controls were absent.

### 36.2. Improved Design

- Deletion ledgers with separately protected **scope and versions**.
- Initial **isolated/read-restricted** restores.
- Reapplication and reconciliation of deletion/restriction markers.
- Blocking consumers/backfills until required checks pass.
- Testing with synthetic deletable and retainable fixtures.
- Recording game-day outcomes and exceptions.
- Planning fallbacks if the ledger is temporarily unreachable.

### 36.3. Never Claim Snapshots Were Edited If They Weren't

Architectures may keep snapshots unedited across valid cycles alongside **post-restore controls stopping out-of-scope data from serving**. Evidence must describe that exact mechanism and its limits.

### 36.4. Value of Regression Tests

A test showing “restore succeeded and data reads” fails. Verify **deleted data stays unserved, retainable data stays intact, and consumers emit no out-of-scope replays**.

## 37. Physical Device Disposal Scenario

**Context:** An organization retires servers/laptops potentially holding learner and support files. An external vendor issues a destruction certificate.

### 37.1. Scope Checks Needed

- Actual handed-over asset ID inventory.
- Reconciling planned, handed-over, and destroyed asset counts.
- Tamper seals / chain of custody where needed.
- Methods matching media types.
- Certifier name and timestamps.
- Exceptions for lost or unprocessable media.
- Remaining cloud sync, email, backup, and off-device copies.

### 37.2. Testing Paperwork

A certificate listing 99/100 drives cannot support claiming 100/100 destroyed. Open **pending status and investigation** for the missing drive.

### 37.3. Omit Source Data from Certificates

Certificates can log **asset references** instead of lists of people whose data sat on drives, balancing permissions, retention, and audit needs.

### 37.4. Hardware Disposal Differs from Shared Data Erasure

Even after destroying every physical drive cleanly, data previously synced to SaaS or cloud **follows independent lifecycles**.

## 38. Responding When “Deleted” Data Is Still Present

### Step 1 — Validate Discovery Using Permitted Data

Check sources/consumers, data types, environments, timestamps, and observation paths. Never export real data to new devices/apps just to prove a bug without authority.

### Step 2 — Restrict Processing / Access

Under authority, halt further exports, sharing, analytics, or re-ingestion during investigation. Preserve required evidence with strict access control.

### Step 3 — Inspect the Original Decision

Review scope, rights, retention, exceptions, holds, lineage, and what **was actually ordered handled**. Remaining data isn't automatically an error if validly retained—yet never fabricate holds to excuse omissions.

### Step 4 — Classify Findings

Possibilities:

- **False completion claim:** evidence fails to back confirmation.
- **Partial deletion:** some targets incomplete.
- **Resurrection:** old data re-imported/restored/replayed.
- **Wrong scope:** flawed queries/identity mappings.
- **Unauthorized retention:** data kept past purpose/limits.
- **Legitimate restricted retention:** mandatory data miscommunicated.
- **Insufficient evidence:** outcomes remain unverified.

### Step 5 — Assess Impact and Obligations

Coordinate Privacy/Legal, Security, and owners to weigh **risks, rights, response duties, and notifications/reports if triggered**. Never assume every bug is a notifiable breach or trivial.

### Step 6 — Fix Both Data and Process

Fix adapters/jobs, add missing targets, correct status semantics, update tests and reconciliation; process lingering data per valid decisions. **Never merely flip dashboards from red to green.**

### Step 7 — Re-Verify and Harden

Use synthetic canaries, positive-controlled queries, audits/receipts, restore drills, and vendor follow-ups. Log post-fix state, open gaps, and owners.

### Step 8 — Correct Prior Notifications If Needed

If subjects or stakeholders were wrongly told deletion completed, issue updates/corrections **per procedures and applicable duties**. Never cover gaps by altering historical audits.

## 39. Metrics Evaluating Deletion Evidence Quality

| Metric | Reference Measure | Accurate Interpretation |
| --- | --- | --- |
| **Deletion case coverage** | Cases with valid scope/decision/owner and manifest. | Flawed manifests fail to prove completeness. |
| **Target inventory coverage** | Data locations mapped to policies. | SaaS, logs, and exports are easily missed. |
| **Verified outcomes** | Eligible targets verified via proper methods. | HTTP accepted ≠ verified. |
| **Pending target backlog** | Open targets lacking final results in scope. | Never drop from denominators to inflate KPIs. |
| **Partial failures** | Cases with incomplete systems. | Requires owners and reconciliation plans. |
| **Vendor attestation coverage** | Required recipients holding suitable confirmations. | Attestations differ from independent audits. |
| **Backup restore regression** | Restore drills reapplying deletions/restrictions. | Tests cannot cover every rare snapshot. |
| **False positive verification** | Probes returning “absent” while positive control fails. | Meaningful only when probes are trustworthy. |
| **Resurrection incidents** | Handled data reappearing via replay/restore. | Investigate sources and duties. |
| **Hold review health** | Holds carrying scope, owners, and active reviews. | Avoid indefinite unmanaged hold flags. |
| **Audit minimization** | Evidence free of unneeded raw PII/secrets. | Avoid turning audits into shadow stores. |
| **Correction frequency** | Conclusions/records needing factual correction. | Increases may indicate better detection. |
| **Time to reconciliation** | Lag from execution to verified/exception. | Never shrink by marking success early. |
| **DSAR communication accuracy** | User replies matching actual evidence. | Never measure by “all deleted” reply rate. |

### 39.1. Metrics Need Clear Denominators

“98% deleted” is meaningless without knowing **98% of which systems, which records, and verified by which methods**.

### 39.2. Never Incentivize Hiding Pending Work

An always-green dashboard auto-converting `unknown` to `success` is far more dangerous than transparent backlogs. Prioritize **evidence quality and coverage**.

## 40. Common Misconceptions

| Misconception | Why Insufficient? | Sound Approach |
| --- | --- | --- |
| “API returned 200 means deleted everywhere.” | May only mean accepted or primary. | Separate per-target execution and verification. |
| “Hidden from UI means data vanished.” | Storage/indexes/exports may persist. | Inspect actual data planes. |
| “Setting `deleted_at` destroys forever.” | Soft delete retains payloads. | State methods and purge lifecycles. |
| “SQL DELETE wipes all physical bytes.” | MVCC, snapshots, replicas behave differently. | Clear scope, verify, and backup policies. |
| “Delete marker erases all object versions.” | Previous versions persist. | Check versioning and lifecycles. |
| “CDN purge accepted means edges clean instantly.” | Propagation and caches vary. | Track state tiers and probe/reconcile. |
| “Consumer ACK means index deleted.” | ACK may only confirm receipt. | Verify destination state. |
| “Timeout means job never ran.” | Execution may have succeeded with lost reply. | Mark `Unknown` + reconcile. |
| “One person equals one row.” | Subjects span resources and copies. | Identity mappings and manifests. |
| “Absent from search means deleted.” | Query may fail or lack rights. | Positive controls and verification methods. |
| “Email hashes in audits are anonymous.” | Susceptible to guessing and linkage. | Minimize metadata; keyed digests if needed. |
| “Crypto key alias deleted makes data unreadable.” | Key material/copies/plaintext may stay. | Key threat models and checks. |
| “Destruction certificate clears all cloud data.” | Covers listed assets and methods only. | Reconcile sources/backups/vendors separately. |
| “Source delete deletes recipients.” | Vendors hold independent copies/duties. | Sharing registers and attestations. |
| “Legal hold for one matter keeps all data.” | Holds carry narrow scopes. | Scope, permissions, reviews, and releases. |
| “Backups sit outside data rights.” | Restores can resurrect data. | Restore safeguards and lifecycles. |
| “Immutable audit logs always tell truth.” | Producers can mislog or omit sources. | Cross-checks and correction events. |
| “Closed case means zero copies anywhere.” | Closure may reflect scoped exceptions. | Bounded conclusions with sources. |
| “Keep full original files to prove deletion.” | Creates new copies of deletable data. | Minimal evidence and minimization. |

## 41. Practice Scenarios

### Scenario A — Backend Reports Success, File Persists

Account deletion API returns success while assignment files remain in object storage.

**Hint:** Separate primary and object states. Manifests must track file versions, adapter results, and checks; never claim all targets verified.

### Scenario B — Soft Delete from Last Month

System has `deleted_at` yet the warehouse still feeds marketing reports from the data.

**Hint:** Soft delete is insufficient; enforce purpose limits, clean downstream, and audit usage rights.

### Scenario C — Vague Vendor Receipt

Partner emails “deleted data as requested” without citing batches or backups.

**Hint:** Require batch IDs, scope, methods, timestamps, systems, and exceptions; record exact confirmation tier.

### Scenario D — Testing Deletion with Broken Query

Verification query returns 0 because tests connected to an empty database.

**Hint:** Positive controls, connections, tenants, and permissions must be verified; zero rows alone is insufficient.

### Scenario E — Replay Restores Old Activity

Post-deletion, DLQ replays and the record reappears in search.

**Hint:** Tombstones/versions, consumer gates, restore tests, and event replay tests.

### Scenario F — Holding Whole Person for One Record

System retains full learning history because one certificate needs verification.

**Hint:** Retain strictly needed certificate info under duty, handle ended-purpose activities, and restrict access.

### Scenario G — Crypto-Erasure with Shared Key

One key encrypts multiple accounts; destroying it deletes others' data.

**Hint:** Granularity, key architecture, and negative tests; avoid crypto-erasure where it wipes out-of-scope data.

### Scenario H — Stale Backup Copies

Deleted records sit in scheduled snapshots and remain recoverable.

**Hint:** Assess snapshot retention conditions and restore gates; never claim removed from all backups inaccurately.

### Scenario I — Disposal Certificate Missing One Drive

List holds 100 drives; certificate cites 99.

**Hint:** Chain of custody, pending status for missing asset, investigation, and capped completion claims.

### Scenario J — DSAR Export Deleted, Metadata Retained

After delivering a subject copy, temp files delete while case metadata stays under separate duty.

**Hint:** This may be right; state retained purpose and scope without forcing full case deletion.

### Scenario K — Admin Alters Evidence

An admin edits a log from `partial` to `completed` lacking new adapter results.

**Hint:** Tamper-resistant logs, correction events, separate access, and source verification.

### Scenario L — Model Still Retains Related Signals

Prompts and vectors deleted, yet a trained checkpoint persists.

**Hint:** Lineage, model lifecycles, machine unlearning limits, and practical duties; never make baseless model-erasure promises.

### Scenario M — User Creates New Account

Retried old email-keyed delete command wipes a fresh account sharing that address.

**Hint:** Generations/resource versions, operation scope, identity mappings, and idempotency.

### Scenario N — Certificate Retention Decision

Activity deletion mostly completes while valid certificates stay under restriction.

**Hint:** Separate case resolution from deletion completion, citing exceptions, decision sources, and scope.

### Scenario O — System Lacks Deletion API

A SaaS accepts only manual tickets, providing no certificates.

**Hint:** Assign owners, confirmation workflows, contractual SLAs if any, pending tracking, and risk/alternative mitigations.

### Scenario P — Third-Party Data in Submission

A's assignment embeds B's personal info; A requests deleting the work.

**Hint:** Assess scope, purposes, obligations, third parties, permissions, and fitting handling—not record ownership alone.

## 42. Self-Check Questions

**Question 1.** Why does HTTP 200 fail to prove all data was deleted?

*Hint:* May reflect request receipt or single-adapter action, excluding downstream and backups.

**Question 2.** Difference between soft delete and physical deletion?

*Hint:* Soft delete typically flags/hides; physical delete removes records/objects from storage yet still faces copy limits.

**Question 3.** Why do manifests need data categories, purposes, and target versions?

*Hint:* To enforce exact scope, distinguish data generations, and prevent wrong deletions.

**Question 4.** Why must absent-target checks include positive controls?

*Hint:* To prove the query/probe can actually see existing records.

**Question 5.** When an adapter times out, mark failed or unknown?

*Hint:* If execution status is uncertain, mark `unknown` and reconcile.

**Question 6.** Does deleting an object in versioned storage remove all old versions?

*Hint:* No; examine delete markers, versions, and lifecycles.

**Question 7.** Does source deletion guarantee vendor deletion?

*Hint:* No; verify recipients and scoped/contractual evidence.

**Question 8.** When is a deletion attestation insufficient?

*Hint:* When it omits datasets, systems, methods, timestamps, exceptions, or mismatches risk.

**Question 9.** What are the core preconditions for crypto-erasure?

*Hint:* Full encryption, zero lingering plaintext/key copies, scoped keys, and verification methods.

**Question 10.** Does a legal hold force retaining all of a learner's data?

*Hint:* Not by default; holds require scope, basis, and reviews.

**Question 11.** How do you prevent deleted data from reappearing after restores?

*Hint:* Restore gates and reapplying deletion/restriction state before serving.

**Question 12.** Why avoid logging raw deleted values?

*Hint:* Creates fresh personal data copies in audit stores.

**Question 13.** Does closing a case mean zero copies exist worldwide?

*Hint:* No; closure aligns with approved scope and justified exceptions/limits.

**Question 14.** What error can a retried old operation cause when a new account reuses an ID?

*Hint:* Out-of-scope deletion of the new generation.

**Question 15.** If one target stays pending, what response is truthful?

*Hint:* Describe verified parts and pending targets without claiming total copy deletion.

**Question 16.** Why must deletion evidence itself carry separate retention limits?

*Hint:* Evidence can contain personal data and must stay only for valid purposes.

## 43. Implementation and Acceptance Checklist

### 43.1. Decisions and Scope

- [ ] Trigger identified: DSAR, retention, end of purpose, vendor exit, or incident.
- [ ] Permissions and identity/authority verified where needed.
- [ ] Decisions document basis, approver, data categories, purposes, and scope.
- [ ] Avoid one blanket deletion rule across multi-purpose data.
- [ ] Scoped legal holds/valid exceptions checked.
- [ ] Choices span deletion, restriction, narrow archive, or conditional retention.
- [ ] Data inventory/lineage and coverage limits documented.
- [ ] Versioned deletion manifests have assigned owners.

### 43.2. Cross-System Execution

- [ ] Databases and replicas use adapters verifying transactions and consistency.
- [ ] Object storage checks versions, temp files, and previews.
- [ ] Caches, CDNs, and search/autocomplete execute fitting actions/verifications.
- [ ] Queues, DLQs, CDC, and backfills prevent unauthorized resurrection.
- [ ] Warehouses, notebooks, exports, and BI carry clear scope.
- [ ] AI prompts, embeddings, features, and model artifacts assessed separately.
- [ ] Vendors/subprocessors mapped with duties and scoped attestations.
- [ ] Backups/DR maintain lifecycles and testable restore gates.
- [ ] Hardware, drives, and paper maintain chains of custody where relevant.
- [ ] Never confuse revoked/soft-deleted with physical deletion.

### 43.3. Evidence and Reliability

- [ ] `Requested`, `Accepted`, `Executed`, `Verified`, `Partial`, and `Closed` separated.
- [ ] Events log source, time, action, policy/version, manifest, and operation ID.
- [ ] Verification methods fit targets and include positive controls where needed.
- [ ] Counts distinguish records, subjects, and files.
- [ ] Evidence excludes raw PII, tokens, or active signed URLs.
- [ ] Audits enforce permissions, integrity, versioning, and correction events.
- [ ] Timeouts/unknowns never auto-promote to success.
- [ ] Sync/late-event checks and retry tests exist.
- [ ] Vendor intake ACKs separated from execution confirmations.
- [ ] Disposal certificates state scope, method, source, and exceptions.
- [ ] Crypto-erasure verified across key material, plaintext, and scope.
- [ ] Every completion claim traces back to supporting sources.

### 43.4. Testing and Recovery

- [ ] Test data/tenants/subjects are authorized synthetic fixtures.
- [ ] Positive tests confirm retainable data stays intact.
- [ ] Negative tests confirm deletable data is gone in checked scope.
- [ ] Wrong scope, tenant, field, and generation tested.
- [ ] Adapter rollbacks, timeouts, partials, and replays tested.
- [ ] Object versioning and cache/index invalidation tested.
- [ ] Holds, hold releases, and multi-purpose data tested.
- [ ] Backup restores tested not to re-serve handled data.
- [ ] Tests verify failed jobs do not log payloads.
- [ ] Closure gates block `all-complete` while mandatory targets stay pending.
- [ ] Regression tests run on schema, vendor, or service changes.

### 43.5. Rights, Responses, and Operations

- [ ] DSAR replies separate deleted, retained, and pending-verification items.
- [ ] Pending/unknown targets carry owners and resolution schedules.
- [ ] Escalation paths exist for unresponsive vendors or inventory gaps.
- [ ] Runbooks handle data reappearing post-deletion.
- [ ] Workflows exist to correct inaccurate prior notices when needed.
- [ ] Never claim all copies deleted lacking evidence.
- [ ] Evidence stores maintain their own retention, access, and minimization.
- [ ] KPIs track coverage, verified, partial, restores, and resurrection.
- [ ] Boundaries between technical QA and legal/specialist decisions clearly set.

## 44. Summary

**Evidence of deletion completion** is neither a `deleted=true` flag, an HTTP code, nor a standalone certificate detached from data scope. It is a **reconcilable chain of evidence** starting from **purposes and decisions**, running through **deletion manifests, per-system execution, verification, evaluated exceptions, and final conclusions with explicit limits**.

A trustworthy mechanism covers **databases, files and versions, caches, search, queues, warehouses, AI, vendors, backups, restores, and hardware where relevant**. It handles **partial failures, timeouts, late events, resurrected data, and legal holds**, without erasing mandatory retained records or creating an audit warehouse duplicating everything handled.

Within the **SECURITY_DATA_PROTECTION_PRIVACY** module, completion evidence forms part of **Privacy by Design across the data lifecycle**: minimizing collection upfront, limiting purposes, maintaining transparency, governing sharing, bounding retention, fulfilling rights, and verifying impacts of change.

**Conclusion:** Systems demonstrate true accountability when stating clearly **which data was handled, in which locations, by what methods, verified to what extent, which copies/exceptions remain governed, and why conclusions are credible**—instead of promising “all data vanished forever” on insufficient proof.
