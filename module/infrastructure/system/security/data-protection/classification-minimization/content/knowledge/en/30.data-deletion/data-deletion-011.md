# Deletion evidence: Verifiable proof of data deletion across the lifecycle

A customer requests deletion of contact data no longer needed in a booking platform. Support sees the API return **HTTP 200**, operations sees the job report **SUCCESS**, and the database reports 12 deleted rows. Yet the email still appears in the search index, an earlier CSV export remains in object storage, a notification retry queue has not expired, and older backups can still restore the data. Reporting to the customer that "all data has been completely deleted" lacks sufficient evidence.

**Deletion evidence** is a **collection of proof with clear provenance, scope, timing, policy, and verification outcomes** demonstrating **how far data processing actions have been executed** at each identified storage location or recipient. Evidence can include manifests, eligibility decisions, data-minimized execution logs, reconciled reference counts/identifiers, verification query results, vendor attestations, and recovery tests. It **is not a single SUCCESS flag**, nor a guarantee that zero bits survive anywhere in the universe.

This lesson belongs to the **Data deletion** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, where learners govern data classification and minimization: from inventorying, sensitivity labels, purpose and sharing scope, to masking, retention, deletion, and protecting logs, copies, and test data across the full lifecycle. There are no additional **SPECIAL_NOTE** items for this lesson.

After this lesson, learners can:

- Distinguish **deletion request, approval, execution, acknowledgment, verification, attestation, and closure**.
- Design a **scoped deletion claim** covering subject, record cohort, storage locations, copies, policy, timing, and deletion methods.
- Identify evidence across **primary databases, caches, queues/DLQs, object versions, logs, BI, search/AI/RAG, vendors, and backup/restore**.
- Enforce **retention, legal holds, purpose limitation, roles, and execution authority** prior to irreversible actions.
- Build **deletion manifests, evidence schemas, per-dependency statuses, audit trails, and independent verification**.
- Design retries/idempotency, race protections, TTL/compaction handling, tombstones, restore replay, and verification boundaries.
- Understand limits of **cryptographic erasure, logical deletion, overwrite, purge, hashing, digital signatures, and vendor attestations**.
- Write YAML policies, SQL, Spring Boot Java, JSON, pseudocode, Mermaid diagrams, runbooks, threat models, test suites, and checklists.
- Communicate deletion status accurately: **VERIFIED_FOR_SCOPE, PARTIAL, UNKNOWN, RETAINED_ON_HOLD**.

> **Limitation:** Each organization must define retention policies, preservation obligations, handling standards, and data subject rights under applicable laws, contracts, and real architectures. Timelines, identifiers, and criteria here are technical examples only; they do not establish statutory periods or guarantee instant erasure across all backups/processors.

## 1. Why isn't "ran the delete command" enough?

Consider a sequence of events:

~~~text
2026-11-30 09:00  Customer request accepted
2026-11-30 09:02  Retention/hold/scope review approved
2026-11-30 09:04  Primary DELETE executed, 12 rows affected
2026-11-30 09:05  Cache invalidation acknowledged
2026-11-30 09:05  Search delete event queued
2026-11-30 09:07  Search consumer failed
2026-11-30 09:10  Vendor deletion request sent
2026-11-30 09:15  Vendor acknowledged request
2026-11-30 09:20  Backup policy/restore safeguard verified
~~~

If overall status is stamped **COMPLETED** at 09:04, **primary execution** has been mistaken for **end-to-end verification**. An honest system records separate outcomes:

| Component | Event | Defensible conclusion |
|---|---|---|
| API | Request accepted | Accepted, not yet deleted |
| Retention reviewer | Scope eligible, no active hold | Eligible under current policy and known facts |
| Primary DB | Delete committed, reconciliation passed | Deleted across checked primary scope |
| Cache | Invalidation acknowledged; read negative | Absent along tested read path |
| Search | Consumer failed | **FAILED/PARTIAL** |
| Vendor | Received request | **ACKNOWLEDGED**, not deleted |
| Backup | Restore test not yet run | Cannot assert entire restore path is safe |

**Deletion evidence is a chain of conditional assertions backed by proof**, never a single Boolean flag.

### 1.1. Foundational questions

1. **What to delete?** Which asset, record, tenant, field, and source version?
2. **Why is deletion permitted?** Expired purpose, retention trigger, valid request, or other workflow?
3. **Who holds authority?** Owner, reviewer, executor, and auditor?
4. **How is it deleted?** Hard delete, field removal, sanitization, crypto-erasure?
5. **Where is it deleted?** Primary, replicas, caches, downstream, vendors, and backups?
6. **When?** Request, execution, verification, expiry?
7. **Based on what proof?** Transaction outcome, negative lookup, reconciliation, attestation, restore?
8. **What are the claim limits?** Unscannable copies, backups within retention, unresponsive recipients?

### 1.2. "Not found" also requires careful interpretation

An API returning **404** could stem from ACL denial, stale indexes, wrong request ID, service errors, or actual data removal. Thus, a **negative lookup** constitutes useful evidence only when:

- The query checks exact scope and source/version.
- The test identity has verification visibility rather than being masked by access denials.
- The checked target matches the actual backing store.
- No unresolved transaction/replica lag remains.
- Results reconcile against execution and manifest records.
- Findings are stored as safe metadata.

Never treat a UI HTTP 404 as proof of physical data absence.

## 2. Deletion evidence vs. easily confused concepts

| Concept | Actual meaning | What it does NOT prove |
|---|---|---|
| **Request receipt** | Request was accepted | Deletion occurred yet |
| **Eligibility decision** | Eligible per purpose/retention/hold | Deleted yet |
| **Job scheduled** | Placed onto queue | Worker actually ran |
| **Worker ACK** | Worker received message | Changes committed |
| **Database commit** | Changes committed on primary | Replicas, logs, backups, exports covered |
| **Logical deletion** | Flagged deleted/hidden in UI | Data gone from tables and storage |
| **Physical removal** | Removed from logical store via supported mechanisms | Storage blocks/copies purged |
| **Anonymization** | Transformed to lower/remove identifiability per review | Equivalent to deletion; criteria must hold |
| **Cryptographic erasure** | Key material disabled under matching design | No plaintext/other keys/copies exist |
| **Attestation** | Assertion by executor/vendor | Trust depends on scope and backing proof |
| **Integrity signature** | Proves artifact unchanged since signing | Action actually took place |
| **Verification** | Actual check within defined scope | Anything outside declared scope |
| **Closure** | Workflow ended per criteria | Exceptions may still be explicitly documented |

### 2.1. Evidence and absolute guarantees are two different things

In distributed environments, proving **every physical copy** was absolutely erased is rarely achievable. Sound evidence documents:

- Each system's method and guarantees.
- Inventoried asset scope.
- Consistency, vendor, cloud, or backup limitations.
- Reproducible verification mechanisms.
- Tracked **UNKNOWN** areas.
- Timestamp at which conclusions hold.

Policy may permit restricted backup retention due to legal/architectural constraints, yet must never claim **"instant physical erase of all copies"** without verification.

## 3. The "deletion claim" model: asserting what to whom?

A well-formed claim reads:

> "Under policy BOOKING_RETENTION_V3, the system processed cohort C records in primary database, cache, and search index. Operations in those three stores were verified as of 2026-11-30; the vendor copy remains awaiting confirmation, while backups follow separate policy and must replay the deletion ledger upon restore."

That differs sharply from:

> "All customer data has been completely wiped."

### 3.1. Claim fields

| Field | Question |
|---|---|
| Claim ID/version | Which evidence version is being inspected? |
| Asset/record scope | Which cohort, tenant, fields/records? |
| Data category/classification | Does it involve PII/secrets and what sensitivity? |
| Legal/purpose basis ref | Why is processing/deletion permitted or barred? |
| Source version | Which snapshot version anchored the decision? |
| Requested action | DELETE, ANONYMIZE, REDACT, RETAIN, etc. |
| Effective method | What mechanism ran at each sink? |
| Copy dependencies | Which stores/recipients fall in scope? |
| Verification method | Which query, checksum, attestation, or restore test ran? |
| Outcome and confidence | `VERIFIED_FOR_SCOPE`, `PARTIAL`, `UNKNOWN`, etc. |
| Exception/hold refs | Which parts cannot be deleted right now? |
| Evidence refs | Pointers to logs/manifests/approvals without embedding raw PII |
| Owner/reviewer | Who holds accountability and reviews? |
| Timestamp | Request, commit, verify, sign-off? |
| Limitations | What remains unverified or unverifiable? |

### 3.2. Evidence scope needs stable identifiers

Logging merely "deleted 12 rows" without binding to cohort/source version means the same count could belong to **12 completely different rows**. Use **scoped references**, manifest fingerprints, or protected equivalents without writing raw emails or personal IDs to broad audit logs.

### 3.3. States are point-in-time

A **VERIFIED_AT_T** verdict can be invalidated later if:

- CDC replays reintroduce records.
- Restoring an old snapshot reopens APIs.
- Vendor re-imports create fresh copies.
- A service runs outdated policy rules.
- Caches repopulate from stale sources.

Lifecycle oversight needs **recontamination monitoring** or re-checks triggered by restores, replays, and migrations.

## 4. Evidence tiers

An illustrative communication taxonomy, not a universal legal standard:

| Illustrative tier | Evidence | Accurate label |
|---|---|---|
| L0 | User/API accepted request | `REQUEST_ACCEPTED` |
| L1 | Policy decision + approval + manifest | `ELIGIBLE/APPROVED` |
| L2 | Executor log + transaction/job completed | `EXECUTED_FOR_SINK` |
| L3 | Reconciliation, negative reads, replica/consumer checks | `VERIFIED_FOR_SINK_SCOPE` |
| L4 | Scoped downstream/vendor/restore evidence | `VERIFIED_FOR_DECLARED_COPIES` |
| Exception | One or more dependencies missing/held | `PARTIAL/UNKNOWN/RETAINED_ON_HOLD` |

Higher tiers are not always attainable and never replace validating **deletion authority**. For instance, even urgent removal of a mis-scoped raw report must proceed under proper authority—never cite "L4 status" to excuse bypassing a legal hold.

### 4.1. Never score "deleted %" solely by responding systems

If 6 of 7 sinks report SUCCESS while the seventh retains an unencrypted backup holding the entire dataset, the state cannot be scored as **86% deleted**. Percentage across systems is only an operational indicator; closure depends on **risk, scope, and policy-defined completion criteria**.

## 5. Deletion scope: sources, copies, and derived data

~~~mermaid
flowchart TD
    A["Source asset: booking contact"] --> B["Primary database / replicas"]
    A --> C["Application caches"]
    A --> D["Events / message brokers / DLQ"]
    A --> E["BI / raw staging / reports"]
    A --> F["Attachments / object versions"]
    A --> G["Search / OCR / RAG chunks / embeddings"]
    A --> H["Logs / traces / analytics SDK"]
    A --> I["Notification or export vendor"]
    B --> J["Backup / snapshots / DR replicas"]
    C --> K["Local / edge caches"]
    E --> L["Downloaded exports / shared links"]
    I --> M["Vendor subprocessors / retention"]
    F --> N["CDN / preview / thumbnails"]
~~~

**Real data paths may differ from the diagram**, yet each known copy requires:

- Asset/source reference.
- Technical owner or processor/recipient.
- Purpose and classification.
- Retention/disposal method.
- Trigger used.
- Execution evidence interface.
- Verification method and limitations.
- Restore/replay behavior.
- Escalation when execution fails.

### 5.1. Source deletion does not auto-purge all derivatives

If a PDF spawned OCR text, search chunks, and vector embeddings, deleting the source PDF does not guarantee the index stopped returning old text. Dropping an email column in a new report schema does not delete old CSVs sitting at vendors or shared object storage.

### 5.2. "Unknown copies" is also a state requiring governance

If you do not know whether a new analytics SDK or service copied emails, you cannot record **NO_COPY_EXISTS**. Use **UNKNOWN_COPY_COVERAGE**, investigate data maps, egress logs, schemas, and contracts, and restrict further dispatch where warranted.

## 6. Decision chain and evidence lifecycle

~~~mermaid
flowchart TD
    A["Deletion request / approved retention event"] --> B["Authenticate + verify scope"]
    B --> C["Purpose, retention, hold / legal review"]
    C --> D{"Eligible and authorized?"}
    D -- "No / unclear" --> E["DENY / RETAIN_RESTRICTED / REVIEW"]
    D -- "Yes" --> F["Create signed/versioned manifest"]
    F --> G["Resolve known copy dependencies"]
    G --> H["Dispatch scoped idempotent tasks"]
    H --> I["Per-sink execution receipts"]
    I --> J["Per-sink verification and reconciliation"]
    J --> K{"All required evidence available?"}
    K -- "No" --> L["PARTIAL / UNKNOWN + retry/escalate"]
    L --> J
    K -- "Yes" --> M["Owner/reviewer sign-off for scope"]
    M --> N["Evidence artifact + closure"]
    N --> O["Restore/replay monitoring"]
~~~

### 6.1. Suggested state machine

~~~text
RECEIVED
  -> VALIDATING
  -> DENIED | RETAINED_ON_HOLD | ELIGIBLE
  -> APPROVED
  -> MANIFESTED
  -> DISPATCHED
  -> EXECUTING
  -> RECONCILING
  -> VERIFIED_FOR_SCOPE | PARTIAL | FAILED | UNKNOWN
  -> CLOSED_WITH_EXPLICIT_LIMITATIONS
~~~

**Never jump straight from RECEIVED to VERIFIED**. Decisions like holds can require keeping part of the data while deleting other parts; sufficient scope and state granularity are required.

### 6.2. Do not let retries invalidate decision timing

A queued job might wait for days. Before irreversible mutations, revalidate **source version, current holds, current purpose/retention rules, ownership/authorization, and approval expiry**. Approval granted for cohort A does not carry over automatically to cohort B after file or tenant changes.

## 7. Deletion manifest: the workflow's source document

A manifest is a **controlled specification** defining processing targets and required postconditions. It should not embed raw sensitive payloads merely to re-run tools.

Example:

~~~json
{
  "manifestRef": "delete-manifest-demo-042",
  "assetRef": "booking/contact",
  "recordScopeRef": "verified-cohort-demo-018",
  "sourceSnapshotVersion": 25,
  "requestedAction": "DELETE",
  "approvedPolicyRef": "CONTACT_RETENTION_V3",
  "policyVersion": 3,
  "approvalRef": "authorized-deletion-review-demo-10",
  "holdCheckRef": "hold-check-demo-11",
  "createdAt": "2026-11-30T08:00:00Z",
  "deadlinePolicyRef": "DELETION_EXECUTION_SLO_V2",
  "dependencies": [
    {
      "copyRef": "booking-primary",
      "executorRef": "booking-retention-worker",
      "methodRef": "APPROVED_RECORD_DELETE_V2"
    },
    {
      "copyRef": "booking-cache",
      "executorRef": "cache-purge-worker",
      "methodRef": "INVALIDATE_BY_SOURCE_REF"
    },
    {
      "copyRef": "booking-search",
      "executorRef": "search-index-worker",
      "methodRef": "REMOVE_CHUNKS_BY_LINEAGE"
    },
    {
      "copyRef": "notification-vendor",
      "executorRef": "vendor-contract-workflow",
      "methodRef": "REQUEST_AND_RECONCILE"
    },
    {
      "copyRef": "booking-backup",
      "executorRef": "backup-policy-workflow",
      "methodRef": "APPROVED_RETENTION_AND_RESTORE_CONTROLS"
    }
  ],
  "initialStatus": "APPROVED_PENDING_EXECUTION"
}
~~~

### 7.1. What must a manifest "freeze"?

- Request/asset/purpose/scope at approval time.
- Policy, approver, hold check, and version.
- List of known dependencies.
- Deletion method and executor per store.
- Idempotency keys and retry semantics.
- Verification methods.
- Time-bounded accepted exceptions.
- Conditions demanding halt and re-evaluation.

If a new dependency emerges mid-job, never silently mutate a signed manifest without history. Create a **version/amendment** with reviewer sign-off and re-evaluation, preserving provenance of prior versions.

### 7.2. Fingerprints do not prove content deletion

Manifest hashes help detect manifest tampering, but **document or record-list hashes are not deletion evidence**. For low-entropy domains like emails or phones, bare hashes also risk reversal. Maintain protected references, restricted permissions, and minimized evidentiary data.

## 8. Trust chain: where does evidence come from?

Actors:

- **Requester:** customer, retention scheduler, or authorized submitter.
- **Approver:** authority deciding scope, policy, and obligations.
- **Orchestrator:** builds manifests, dispatches, and reconciles.
- **Executor:** component holding technical permissions over a sink.
- **Verifier:** inspects outcomes via approved mechanisms.
- **Lifecycle/data owner:** signs off on scope and backlog.
- **Independent auditor:** evaluates completeness, controls, and exceptions.
- **Vendor contact:** supplies contractual attestations/status updates.

### 8.1. Separation of privileges

A service account granted delete privileges must not unilaterally:

- Alter retention periods.
- Lift legal holds.
- Expand tenant/record scope.
- Stamp verified while skipping output checks.
- Edit audit logs or historical evidence.

**Least privilege + separation of duties** prevents forging evidence to conceal failures.

### 8.2. Evidence sources must carry trusted identities

A client-supplied JSON saying **deleted=true** is untrusted input. Verify executor identity (service identity, workload auth), audit read access, log integrity, and bindings tying receipts to manifest/scope. For third parties, understand **contractual attestations** and remaining unverified bounds.

### 8.3. Digital signatures and tamper-evident logs

Evidence can be protected using digital signatures, append-only stores, hash chaining, timestamps, restricted access, and bounded retention. Still:

- Signatures prove which identity/key signed and that bytes stayed intact under the trust model—not that the underlying claim is true.
- Timestamps require trusted time sources, not client clocks.
- An "immutable" log can still record false assertions from the start.
- Read rights over evidence must be tight; avoid turning audits into undeletable PII lakes.

## 9. Eligibility: establish deletion authority before creating evidence

A deletion request does not automatically confer authority to destroy every record. Steps:

1. Verify request and subject/tenant/record scope.
2. Confirm whether **purpose** remains active.
3. Check approved retention rules and triggers.
4. Check legal holds, contractual duties, and preservation rules.
5. Partition erasable items from restricted retained items.
6. Choose method: delete, anonymize, restrict, archive, or deny.
7. Verify approver/owner per policy.
8. Record decision evidence without hoarding excess raw PII.

### 9.1. Mixed-state example

One request spans:

- Marketing emails with no remaining purpose → eligible for disposal.
- Transaction vouchers under recordkeeping duties → retained conditionally with restricted permissions.
- Diagnostic logs needing no raw email → handled per policy.
- Backups lacking per-record delete → governed by approved backup lifecycle/restore safeguards.

Outcome reports must **split by purpose and storage location** rather than applying a single "all deleted" label across the group.

### 9.2. Never convert a hold into permission for fresh processing

Retaining a record solely for hold/retention **does not authorize** continuing to use it for analytics, marketing, or RAG. Evidence must prove **processing and access restrictions**, not merely non-deletion.

## 10. Primary database: deletion evidence stronger than row counts

Suppose data sits in PostgreSQL with tenant isolation. A command showing 12 affected rows remains insufficient if:

- WHERE clause filtered the wrong tenant.
- Query relied on `created_at` instead of the approved retention trigger.
- Transaction rolled back after emitting a SUCCESS event.
- Another table holds data in a different field.
- Replicas lagged behind.
- CDC/jobs re-injected stale rows.
- Triggers/cascades swept beyond intended scope.
- Logical deletion flipped a flag while consumers kept reading raw rows.

### 10.1. Two-stage verification

**Execution evidence**: committed transaction proof, manifest version, verified cohort, and records matching scope.

**Verification evidence**: authorized queries/checks against the true backing store post-commit confirming manifested references vanished from treated locations, relationships cleaned up properly, and no reappearance occurred within approved observation windows/triggers.

### 10.2. Illustrative SQL metadata check

~~~sql
-- Example metadata table designed by the organization, not built-in.
SELECT
    copy_ref,
    execution_status,
    verification_status,
    verified_at
FROM deletion_dependency_outcomes
WHERE manifest_ref = :approved_manifest_ref
ORDER BY copy_ref;
~~~

A clean query does not itself prove backing storage deleted anything. It merely reads **reported statuses**; verifiers must probe actual backing stores with proper authority.

### 10.3. Avoid privilege-blind verification

If a test principal cannot read records due to **Row-Level Security**, a 0-row result may reflect denial rather than erasure. Verifiers need an identity authorized specifically for verification—still tightly scoped and avoiding plaintext fetches when existence checks suffice.

## 11. Caches, replicas, CDC, and data reappearance

Records deleted from primary can reappear via:

- Redis caches/near-caches.
- CDN/edge caches.
- Unsynced read replicas.
- Materialized views.
- Stale event replays or CDC snapshots.
- Retry queues and DLQs.
- Offline mobile clients syncing late.

### 11.1. Tombstones, versions, and deletion events

A **tombstone** or versioned deletion event tells downstream consumers that **older updates must never overwrite a newer deletion decision**. Design must handle:

- Event ordering and duplicate delivery.
- Tombstone retention/compaction.
- Replays from old offsets or stale snapshots.
- Source versions/sequences.
- Consumer lag.
- Conflict resolution.
- Purge idempotency.
- Reappearance checks.

### 11.2. Do not confuse message ACK with index purge

If a consumer acknowledges a message before the index commits, "event processed" evidence becomes false. Require post-commit acks per system guarantees, idempotency, and negative lookups on the exact collection/index version; eventually consistent stores need bounded polling/rechecks per policy.

### 11.3. TTL does not mean instant erasure

TTL defines expiration policy in many stores; actual physical purge, replication, snapshots, compaction, and visibility vary by backend. Evidence must reflect real storage methods, timing, and limits.

## 12. Object storage, versioning, exports, PDFs, and thumbnails

A document can span:

- Current object.
- Previous versions.
- Multipart/temp uploads.
- Replicas.
- Access-controlled shared links.
- CDN caches.
- PDF text layers, metadata, embedded files.
- OCR/previews/thumbnails.
- Downloaded exports on personal/vendor devices.

### 12.1. Delete markers do not erase all versions

In versioned object stores, deleting by key may only append a **delete marker**, keeping older versions per lifecycle rules. Verification must inspect **version IDs, retention/immutability, lifecycle policies, and backups** per authority and scope.

### 12.2. Link revoked does not equal file deleted

Revoking signed URLs, removing public links, or blocking endpoints constitutes **access restriction**. It does not prove object bytes were removed from storage or never downloaded. Record accurate states like **ACCESS_REVOKED** instead of **COPY_DELETED**.

### 12.3. Redacted outputs may still be insufficient

Black boxes drawn over an email in a PDF may leave the underlying text layer intact; true **redaction** and pre-share verification are needed. Furthermore, redaction does not delete the source file; existing raw versions/exports require separate tracking and disposal.

## 13. Logs, metrics, traces, and queues

Copies can arise even when applications never intentionally store emails:

- Exceptions echoing raw input.
- HTTP access logs recording raw query strings.
- SQL tracing capturing bind parameters.
- Event payloads parked in retry/DLQ topics.
- Support diagnostic bundles.
- Session replay and telemetry SDKs.
- External observability providers holding ingested traces.

### 13.1. Minimize before logging whenever possible

Deletion evidence is difficult to achieve when logs scatter raw PII across hundreds of untracked services. Enforce **structured logging allowlists, omit raw payloads, and apply field projection**. Legacy logs still require remediation/retention policies rather than just updating the logger for future events.

### 13.2. Never log before-and-after values to "prove" deletion

A job printing:

~~~text
Deleting contactEmail = actual-person-address
Deleted contactEmail = actual-person-address
~~~

creates **two fresh copies of the sensitive value**. Safe evidence uses manifest refs, operations, copy refs, bounded counts/verification statuses, and actor/workload refs.

## 14. AI/RAG and derived data

An AI stack can generate:

~~~mermaid
flowchart TD
    A["Source ticket / attachment"] --> B["OCR / parser"]
    B --> C["Chunks + metadata"]
    C --> D["Vector embeddings"]
    C --> E["Search index"]
    D --> F["Retriever + cache"]
    E --> F
    F --> G["Prompt/model context"]
    G --> H["Provider handling / logs / response cache"]
    I["Source deletion or purpose expiry"] --> J["Lineage-based purge workflow"]
    J --> B
    J --> C
    J --> D
    J --> E
    J --> F
    J --> H
    J --> K["Evidence and residual-risk review"]
~~~

### 14.1. When is evidence sufficient?

Handling workflows may need:

- Source asset/version and list of chunk IDs.
- Index/vector collection names and policy versions.
- Deletion API outcomes and index consistency checks.
- Cache invalidation results.
- Prompt history/log retention per agreement.
- Provider handling terms and verification limits.
- Index rebuild capability from sanitized sources.
- Negative retrieval tests run under an authorized scope identity.

**Deleting a vector ID does not prove the provider purged past prompts**, nor are embeddings anonymous by default. Unretrievable chunks may stem from ACL filtering rather than purge—verifiers must tell them apart.

### 14.2. Model weights and training

When data entered model training, **deleting sources or prompt logs does not automatically remove influence from model weights**. Remediation options require separate evaluation across architecture, contracts, and feasibility; never promise "complete unlearning" absent approved methods and proof.

## 15. Backups and disaster recovery: what tier of evidence is realistic?

Backups often lack immediate per-record deletion. That constraint never authorizes assuming every copy vanished.

### 15.1. Collectibles of backup evidence

| Evidence type | Conclusion supported |
|---|---|
| Approved backup retention policy | Prescribed retention window and handling |
| Backup inventory and owner | In-scope backup sets and locations known |
| Access controls | Access to retained backups restricted |
| Snapshot expiry/deletion receipts | Backup set traversed approved lifecycle |
| Key lifecycle evidence | Key material governed per design |
| Restore test + deletion ledger | Deleted data not re-served post-restore |
| Exceptions/holds | Held backup sets explicitly listed |
| Vendor backup attestation | Backup operator confirms contractual handling |

### 15.2. Example restore workflow

~~~mermaid
flowchart TD
    A["Restore from older snapshot"] --> B["Isolate recovery environment"]
    B --> C["Load current deletion/hold/policy ledger"]
    C --> D["Reapply authorized deletion, correction, revocations"]
    D --> E["Rebuild cache/index/BI if needed"]
    E --> F["Verify negative tests and allowed-purpose access"]
    F --> G{"Policy and evidence satisfied?"}
    G -- "No" --> H["Do not reopen / remediate"]
    G -- "Yes" --> I["Authorize service reopening"]
~~~

### 15.3. Backup deletion does not justify breaking lawful retention

Unauthorized snapshot or key destruction can destroy recoverability of **validly retained data**. Coordinate data owners, privacy/legal/records, backup owners, and security per specific duties. Document "no per-record delete" transparently with accepted safeguards rather than hiding behind **VERIFIED_ALL**.

## 16. Cryptographic erasure: key destruction proof alone may not suffice

**Cryptographic erasure** relies on encrypting data under dedicated keys such that remaining ciphertext cannot be decrypted once key material is processed per design. Evaluate:

- Key hierarchy: DEKs/KEKs and wrapped DEKs.
- Key backups, escrow copies, and replicas.
- Plaintext copies, exports, caches, and logs.
- Other data subjects sharing the same key.
- Hardware/security assurances and key lifecycle.
- Post-rotation/retirement recoverability.
- Mandatory retention and legal holds.
- KMS/HSM/vendor methods and evidence.

### 16.1. Rotation is not erasure

Rotating a key for future writes does not disable older keys still allowed to decrypt legacy data. Similarly, **disabling a key** may be reversible or leave copies behind—falling short of true destruction per threat model.

### 16.2. Shared keys risk collateral data loss

If multiple tenants or datasets share a DEK, destroying that key can make **retained required data** unreadable. Apply crypto-erasure only when isolation, dependencies, policy, and authority check out.

### 16.3. Claim to the exact proof level

A KMS receipt may prove a **key operation occurred**. Concluding data is unreadable further requires **proof of effective encryption, absence of plaintext copies, key isolation, key backup handling, and non-recoverability**. This is a system-level conclusion, not a single API response.

## 17. Vendors, processors, and external download recipients

When exporting to third parties, internal lifecycle owners cannot directly inspect all vendor storage. Require:

- Recipient/contractual data schedules.
- Transfer/copy IDs and purposes.
- Delete/return obligations.
- Subprocessor/backup terms.
- Response deadlines and contractual escalation.
- Appropriate attestations/evidence.
- Clear boundaries on independent verification.
- Incident handling for unresponsive vendors or unauthorized onward sharing.

### 17.1. State differentiation

| Vendor response | More accurate status |
|---|---|
| "We received your email" | `REQUEST_ACKNOWLEDGED` |
| "Deletion has been scheduled" | `SCHEDULED` |
| "Job completed for dataset X" | `EXECUTION_ATTESTED_FOR_SCOPE` |
| Report detailing method/coverage/exceptions | `ATTESTED_WITH_EVIDENCE` |
| Contractually agreed independent check | `VERIFIED_TO_DEFINED_ASSURANCE` |
| No reply | `UNKNOWN/PENDING_ESCALATION` |

Never assign every vendor the same evidence level when contracts and inspection rights differ. **Attestations may satisfy policy in specific scenarios**, yet never prove absolutely every physical copy disappeared.

### 17.2. Never confuse an expired signed URL with recipient deletion

Downloaded files may remain on laptops, email attachments, or vendor backups. Link expiration restricts **access via that link**, leaving already-downloaded copies intact.

## 18. YAML: Scoped and per-copy deletion evidence policy

The policy below is an **educational schema**, not native syntax for PostgreSQL, Kubernetes, KMS, Spring, or DLP products. It shows facts that real workflows must map to policy registries, system owners, verification APIs, and approvals.

~~~yaml
policy_id: BOOKING_DELETION_EVIDENCE_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
state: APPROVED_EXAMPLE
policy_version: 1

asset:
  ref: booking/contact
  classification_registry_ref: BOOKING_LABELS_V3
  data_categories:
    - PERSONAL_CONTACT_EMAIL
    - SUPPORT_FREE_TEXT
  purposes_ref: BOOKING_PURPOSES_V3
  source_registry_ref: BOOKING_ASSET_INVENTORY_V2

governance:
  lifecycle_owner_ref: team/data-governance
  data_owner_ref: team/booking-business
  retention_approver_ref: role/records-authority
  preservation_authority_ref: role/approved-hold-reviewer
  technical_executor_ref: service/scoped-delete-worker
  security_reviewer_ref: team/security
  vendor_owner_ref: team/vendor-management
  evidence_auditor_ref: role/lifecycle-auditor
  no_implicit_owner_delete_permission: true

eligibility:
  retention_policy_ref: CONTACT_RETENTION_APPROVED_V3
  require_verified_trigger: true
  require_scope_and_tenant_authorization: true
  require_current_purpose_review: true
  require_current_hold_and_other_obligation_check: true
  unknown_policy_or_hold: BLOCK_AND_ESCALATE
  stale_source_version: REEVALUATE
  no_arbitrary_date_cutoff: true

manifest:
  required: true
  require_policy_version: true
  require_source_version: true
  require_approval_ref: true
  require_copy_coverage: true
  require_executor_identity: true
  require_idempotency_ref: true
  require_verification_plan: true
  version_on_dependency_change: true

dependencies:
  PRIMARY_DATABASE:
    copy_ref: booking-db
    owner_ref: team/booking-platform
    method_ref: APPROVED_RECORD_DELETE
    evidence:
      - transaction_committed
      - scoped_reconciliation
      - negative_read_with_authorized_verifier

  CACHE_AND_SESSIONS:
    copy_ref: booking-cache
    owner_ref: team/platform
    method_ref: SCOPED_INVALIDATION
    evidence:
      - scoped_invalidation_ack
      - verified_post_invalidation_read

  EVENT_AND_DLQ:
    copy_ref: booking-events
    owner_ref: team/messaging
    method_ref: EVENT_LIFECYCLE_AND_REPLAY_GUARD
    evidence:
      - consumer_and_dlq_scope_reconciliation
      - tombstone_or_sequence_handling
      - replay_validation

  BI_AND_EXPORTS:
    copy_ref: booking-analytics
    owner_ref: team/analytics
    method_ref: SCOPED_RAW_COPY_DISPOSAL
    evidence:
      - raw_staging_reconciliation
      - approved_aggregate_review
      - export_copy_inventory

  SEARCH_AND_AI:
    copy_ref: booking-search-rag
    owner_ref: team/search-ai
    method_ref: LINEAGE_BASED_PURGE
    evidence:
      - chunks_and_index_ids_handled
      - authorized_negative_retrieval_test
      - cache_and_reindex_guard

  VENDOR:
    copy_ref: approved-notification-processor
    owner_ref: team/vendor-management
    method_ref: CONTRACTUAL_DELETE_OR_RETURN
    evidence:
      - scoped_vendor_request
      - attestation_or_approved_verification
      - exception_tracking
    ack_is_not_verified: true

  BACKUP:
    copy_ref: booking-dr-snapshots
    owner_ref: team/infrastructure
    method_ref: APPROVED_BACKUP_LIFECYCLE
    evidence:
      - retention_and_access_policy
      - restore_replay_safeguards
      - representative_restore_test
      - backup_set_expiry_as_applicable
    do_not_claim_instant_per_record_erase: true

defaults:
  unknown_copy: PARTIAL_AND_ESCALATE
  unknown_executor: BLOCK_OR_REVIEW
  missing_verification: NOT_VERIFIED
  no_raw_payload_in_evidence: true
  no_raw_identifiers_in_general_logs: true
  no_auto_closure_from_http_200: true
  fail_safe_on_hold_registry_error: true

closure:
  require_per_copy_outcomes: true
  require_declared_scope: true
  require_explicit_limitations: true
  require_owner_signoff: true
  forbid_unverified_global_claim: true
  accepted_states:
    - VERIFIED_FOR_SCOPE
    - PARTIAL
    - FAILED
    - UNKNOWN
    - RETAINED_ON_HOLD

evidence:
  integrity_policy_ref: AUDIT_CHAIN_POLICY_V2
  read_permission_ref: DELETE_EVIDENCE_VIEW_V2
  retention_policy_ref: DELETION_EVIDENCE_RETENTION_V2
  access_review_required: true
  collect_only_necessary_metadata: true
  prohibit_embedded_plaintext_contacts: true

review_triggers:
  - new_storage_or_cdc_pipeline
  - new_sensitive_field
  - new_derived_ai_artifact
  - source_schema_changed
  - legal_hold_or_retention_change
  - new_vendor_or_subprocessor
  - restore_or_backup_configuration_changed
  - deletion_failure_or_reappearance
~~~

**APPROVED_EXAMPLE** does not denote an accepted production decision. Likewise, labeling a file `VERIFIED_FOR_SCOPE` means nothing without actual verification mechanisms and real evidence.

### 18.1. One policy cannot apply the same method to every sink

- PostgreSQL supports transactions and queries.
- Redis manages keys/TTLs and eviction.
- Object storage manages versioning and retention locks.
- Kafka-like brokers manage log retention/compaction and consumers.
- Search handles index refreshes and deleted documents.
- Vendors involve contracts/attestations.
- Backups rely on restore/lifecycle design.
- AI providers follow dedicated retention/non-retention agreements.

A **deletion manifest** may share a common schema, while **verification methods** must fit each sink. `"SELECT 0 rows"` cannot verify vendors or SSD physical blocks.

## 19. Evidence bundle: reconcilable JSON data model

An **evidence bundle** aggregates per-dependency claims with provenance, timing, methods, and limitations. Never store raw emails merely for illustration.

~~~json
{
  "bundleRef": "evidence-bundle-demo-042",
  "bundleVersion": 2,
  "manifestRef": "delete-manifest-demo-042",
  "assetRef": "booking/contact",
  "scopeRef": "verified-cohort-demo-018",
  "approvedPolicyRef": "CONTACT_RETENTION_V3",
  "approvedPolicyVersion": 3,
  "sourceVersion": 25,
  "ownerRef": "team/data-governance",
  "requestReceivedAt": "2026-11-30T08:00:00Z",
  "lastEvaluatedAt": "2026-11-30T10:45:00Z",
  "dependencies": [
    {
      "copyRef": "booking-primary",
      "methodRef": "APPROVED_RECORD_DELETE_V2",
      "executorRef": "booking-retention-worker",
      "executionState": "COMMITTED",
      "verificationState": "VERIFIED_FOR_SINK_SCOPE",
      "verificationMethod": "SCOPED_RECONCILIATION",
      "evidenceRef": "primary-reconcile-demo-88"
    },
    {
      "copyRef": "booking-search",
      "methodRef": "REMOVE_CHUNKS_BY_LINEAGE",
      "executorRef": "search-index-worker",
      "executionState": "FAILED",
      "verificationState": "NOT_VERIFIED",
      "evidenceRef": "search-failure-demo-99"
    },
    {
      "copyRef": "approved-notification-vendor",
      "methodRef": "CONTRACTUAL_DELETE_OR_RETURN",
      "executorRef": "vendor-contract-workflow",
      "executionState": "REQUEST_ACKNOWLEDGED",
      "verificationState": "PENDING_VENDOR_ATTESTATION",
      "evidenceRef": "vendor-ticket-demo-33"
    }
  ],
  "coverage": {
    "expectedCopyCount": 3,
    "verifiedCopyCount": 1,
    "pendingCopyCount": 1,
    "failedCopyCount": 1
  },
  "overallOutcome": "PARTIAL",
  "limitations": [
    "Search index purge has not succeeded",
    "Vendor has acknowledged but not attested deletion"
  ],
  "nextReviewRef": "owner-review-demo-14"
}
~~~

### 19.1. Do not derive overall state from counts while missing critical sinks

Even if `verifiedCopyCount == expectedCopyCount`, check the full registry alongside backup/unknown dependencies. If a manifest omits an old export, every listed dependency can PASS while the system-wide claim remains false.

### 19.2. Every evidenceRef requires provenance

A reference may link to:

- Event emitter and workload identity.
- Manifest/asset/source version.
- Method implementation version.
- Protected transaction/operation ID.
- Timestamp and clock source.
- Verification method, test principal, and sink.
- Outcomes, exceptions, and reviewer.
- Integrity/signature metadata.

An orphan ref or bare text saying `"deleted"` is insufficient for re-verification.

## 20. SQL: storing manifests and per-copy evidence

The PostgreSQL example below only creates **metadata tables**. Production systems require authorization, constraint checks, encryption, partitioning, retention, auditing, and proper foreign keys. Never mistake an example schema for a production deletion tool.

~~~sql
CREATE TABLE deletion_manifests (
    manifest_ref TEXT PRIMARY KEY,
    asset_ref TEXT NOT NULL,
    scope_ref TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    policy_ref TEXT NOT NULL,
    policy_version INTEGER NOT NULL,
    approval_ref TEXT NOT NULL,
    hold_check_ref TEXT NOT NULL,
    manifest_version INTEGER NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE deletion_dependency_outcomes (
    manifest_ref TEXT NOT NULL
        REFERENCES deletion_manifests(manifest_ref),
    copy_ref TEXT NOT NULL,
    owner_ref TEXT NOT NULL,
    method_ref TEXT NOT NULL,
    executor_ref TEXT NOT NULL,
    execution_status TEXT NOT NULL,
    verification_status TEXT NOT NULL,
    verification_method_ref TEXT,
    evidence_ref TEXT,
    last_attempt_at TIMESTAMPTZ,
    verified_at TIMESTAMPTZ,
    PRIMARY KEY (manifest_ref, copy_ref)
);

CREATE TABLE deletion_evidence_events (
    event_ref TEXT PRIMARY KEY,
    manifest_ref TEXT NOT NULL
        REFERENCES deletion_manifests(manifest_ref),
    copy_ref TEXT,
    event_kind TEXT NOT NULL,
    actor_or_workload_ref TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    policy_version INTEGER NOT NULL,
    evidence_ref TEXT,
    recorded_at TIMESTAMPTZ NOT NULL
);
~~~

### 20.1. Querying unverified copies

~~~sql
SELECT
    manifest_ref,
    copy_ref,
    owner_ref,
    execution_status,
    verification_status,
    last_attempt_at
FROM deletion_dependency_outcomes
WHERE verification_status <> 'VERIFIED_FOR_SINK_SCOPE'
ORDER BY manifest_ref, copy_ref;
~~~

**This condition only covers registered dependencies.** Absence of a row for an uninventoried copy **does not prove that copy is non-existent**.

### 20.2. Reconciliation summary by manifest

~~~sql
SELECT
    manifest_ref,
    COUNT(*) AS known_copy_count,
    SUM(CASE
          WHEN verification_status = 'VERIFIED_FOR_SINK_SCOPE'
          THEN 1 ELSE 0 END) AS verified_copy_count,
    SUM(CASE
          WHEN verification_status IN ('UNKNOWN', 'NOT_VERIFIED', 'PARTIAL')
          THEN 1 ELSE 0 END) AS unresolved_copy_count
FROM deletion_dependency_outcomes
GROUP BY manifest_ref
ORDER BY manifest_ref;
~~~

Compare against catalog/lineage snapshots to measure **expected copies** vs. **known copies**; this query only aggregates the outcomes table and does not guarantee coverage.

### 20.3. Do not treat row count as policy

~~~sql
-- ANTI-PATTERN: never delete production data using only this condition.
DELETE FROM appointments
WHERE created_at < :arbitrary_date;
~~~

It omits tenant/cohort scoping, verified retention triggers, purpose/holds, approvals, versions, and dependency evidence. It illustrates a design flaw, **never an executable script**.

### 20.4. Why avoid raw source identifiers?

A list of emails in manifests/evidence becomes a **new copy needing deletion**. Use protected references, scoped stable surrogate IDs, token vaults where authorized, and protected record selection mechanisms. Never store bare email hashes and claim PII was eliminated.

## 21. Pseudocode: building evidence via orchestrator

~~~text
evaluateDeletionRequest(request):
    actor = authenticateTrustedRequester(request)
    asset = catalog.requireVerifiedAsset(request.assetRef)
    scope = scopeResolver.resolveAuthorizedRecords(
        actor, asset, request.requestedScope
    )

    if scope.isUnknown or scope.isEmpty:
        return BLOCK_OR_REVIEW("UNVERIFIED_SCOPE")

    owner = ownershipRegistry.requireCurrent(asset.ref)
    policy = retentionRegistry.requireApprovedCurrent(asset.retentionRef)
    trigger = sourceRegistry.requireVerifiedTrigger(asset, scope)
    holds = holdRegistry.checkCurrentScope(asset, scope)
    purposes = purposeRegistry.checkCurrentPurposes(asset, scope)

    if owner.missing or policy.missing or trigger.unknown:
        return REVIEW("UNKNOWN_OWNER_POLICY_OR_TRIGGER")

    if holds.active or holds.unknown:
        return RETAIN_RESTRICTED_OR_REVIEW("HOLD_OR_OBLIGATION")

    eligibility = policyEvaluator.evaluate(
        asset, scope, trigger, purposes, policy
    )

    if eligibility != APPROVED_ELIGIBLE:
        return eligibility

    dependencies = lineageRegistry.resolveKnownCopies(asset, scope)
    if dependencies.incomplete:
        return PARTIAL_OR_REVIEW("UNKNOWN_COPY_COVERAGE")

    approval = approvalRegistry.requireValidScope(
        actor, asset, scope, dependencies, policy.version
    )

    manifest = manifestStore.createImmutableVersioned(
        assetRef = asset.ref,
        scopeRef = scope.safeRef,
        sourceVersion = sourceRegistry.currentVersion(asset, scope),
        policyRef = policy.ref,
        policyVersion = policy.version,
        approvedBy = approval.safeRef,
        holdCheckRef = holds.safeRef,
        dependencyRefs = dependencies.refs,
        idempotencySeed = trustedRandomScopedIdentifier()
    )

    return manifest.ref
~~~

### 21.1. Binding requests to prevent scope drift

A user must never reuse approval from tenant A, dataset A, or recipient A for tenant B/record B. Bind **asset, verified tenant, record scope, policy version, and source version**, not just a continuation token.

## 22. Pseudocode: execution, reconciliation, and sign-off

~~~text
executeAndVerify(manifestRef):
    manifest = manifestStore.requireApproved(manifestRef)
    executor = authenticateScopedWorkload()

    if manifest.isClosed:
        return manifest.currentOutcome

    if not executor.isAuthorizedFor(manifest):
        return DENY("INVALID_EXECUTOR")

    current = sourceRegistry.getCurrentVersionAndEligibility(manifest)
    holds = holdRegistry.checkCurrentScope(manifest.asset, manifest.scope)
    approval = approvalRegistry.checkCurrent(manifest.approvalRef)

    if current.version != manifest.sourceVersion:
        return BLOCK_AND_REEVALUATE("STALE_SOURCE_VERSION")

    if holds.active or holds.unknown or not approval.valid:
        return BLOCK_OR_REVIEW("AUTHORITY_CHANGED")

    outcomes = []
    for copy in manifest.dependencies:
        if not copy.ownerAndMethodVerified:
            outcomes.add(copy.ref, "UNKNOWN")
            continue

        response = dispatchIdempotentScopedAction(
            executor = copy.approvedExecutor,
            action = copy.approvedMethod,
            scope = manifest.scope,
            version = manifest.sourceVersion,
            idempotencyKey = manifest.keyFor(copy.ref)
        )

        outcome = verifyWithSinkSpecificMethod(
            copy.ref, response, manifest.scope
        )

        outcomes.add(copy.ref, outcome)

    recordMetadataOnly(manifest.ref, outcomes)

    if not lineageRegistry.isCoverageComplete(manifest):
        return PARTIAL("UNKNOWN_COPIES")

    if outcomes.anyFailedOrUnknown:
        scheduleBoundedRetryOrEscalation(manifest, outcomes)
        return PARTIAL

    ownerSignoff = authorizedOwner.reviewEvidenceAndLimitations(
        manifest, outcomes
    )

    if ownerSignoff.approved:
        evidenceBundleStore.sealVersionedEvidence(
            manifest, outcomes, ownerSignoff
        )
        return VERIFIED_FOR_DECLARED_SCOPE

    return REVIEW("SIGNOFF_NOT_GRANTED")
~~~

### 22.1. Idempotent does not mean "fire commands forever"

- Bound retries and handle deletion command dead-letters.
- Every retry must preserve scope/version and exact system owner.
- If source/holds/approvals change, block and review instead of repeating old commands.
- A repeated DELETE returning 0 rows after the first run need not fail fatally, provided reconciliation confirms the **right cohort** was handled.
- Cross-system execution typically lacks **global transactions**; govern eventual outcomes, authorized compensation/correction, and `PARTIAL` statuses.

## 23. Spring Boot/Java: separating receipt, execution, and verification

The following example is an **architectural skeleton** using unimplemented interfaces/records. It does not delete from DBs, integrate with cloud APIs, or replace legal review. Its central point: **never return VERIFIED merely because a task was enqueued**.

~~~java
@Service
public class DeletionEvidenceService {

    private final ManifestRepository manifests;
    private final ApprovalRegistry approvals;
    private final HoldRegistry holds;
    private final CopyEvidenceRepository evidence;
    private final DeletionDispatcher dispatcher;

    public DeletionEvidenceService(
            ManifestRepository manifests,
            ApprovalRegistry approvals,
            HoldRegistry holds,
            CopyEvidenceRepository evidence,
            DeletionDispatcher dispatcher) {
        this.manifests = manifests;
        this.approvals = approvals;
        this.holds = holds;
        this.evidence = evidence;
        this.dispatcher = dispatcher;
    }

    @PreAuthorize("hasAuthority('deletion:manifest:execute')")
    public SubmissionReceipt submit(
            Authentication principal,
            String manifestRef) {

        VerifiedWorkload executor =
                VerifiedWorkload.fromAuthentication(principal);

        ApprovedManifest manifest =
                manifests.requireApprovedForExecutor(
                    manifestRef, executor
                );

        if (!approvals.isStillValid(manifest.approvalRef())) {
            throw new AccessDeniedException("APPROVAL_NOT_VALID");
        }

        HoldCheck hold = holds.checkCurrent(
                manifest.assetRef(), manifest.scopeRef()
        );

        if (!hold.isVerified() || hold.isActive()) {
            throw new AccessDeniedException("HOLD_REVIEW_REQUIRED");
        }

        // Dispatcher must recheck source version/current eligibility
        // and guarantee idempotency per manifest+copy.
        dispatcher.enqueueScopedCommands(manifest);

        // This is only a submission receipt, NOT verified deletion.
        return new SubmissionReceipt(
                manifest.ref(), "DISPATCHED_PENDING_VERIFICATION"
        );
    }

    @PreAuthorize("hasAuthority('deletion:evidence:read')")
    public EvidenceSummary getEvidence(
            Authentication principal,
            String manifestRef) {

        // Repository must enforce asset/tenant/case access control.
        ApprovedManifest manifest =
                manifests.requireVisibleTo(principal, manifestRef);

        return evidence.readScopedSummary(
                manifest.ref(), manifest.scopeRef()
        );
    }
}
~~~

### 23.1. What production needs beyond the skeleton

- Authentication and authorization by tenant/asset/case, not role alone.
- Transaction boundaries and transactional outboxes where suitable.
- Secure workload identities, bounded retries, and DLQs.
- Schema validation and mass-assignment prevention.
- Concurrency/TOCTOU rechecks in workers prior to destructive actions.
- Versioned manifests and signed/append-only evidence where applicable.
- Sink-specific verification and status transition invariants.
- Redaction logging, evidence access controls, and retention.
- Restore/replay monitoring.
- Negative integration tests against representative test stores.

### 23.2. Never use APIs to mask real status

A safer response:

~~~json
{
  "manifestRef": "delete-manifest-demo-042",
  "requestStatus": "ACCEPTED",
  "executionStatus": "IN_PROGRESS",
  "verificationStatus": "PARTIAL",
  "verifiedCopyCount": 3,
  "unresolvedCopyCount": 2,
  "message": "Deletion processing has not been fully verified."
}
~~~

If a user-facing API needs simpler wording, summarize safely—never tell users **all data is deleted** while dependencies remain unverified.

## 24. Designing verifiers per sink

| Sink | Execution evidence | Appropriate verification | Limitations to state |
|---|---|---|---|
| PostgreSQL primary | Commit/transaction + scope | Authorized scoped negative reads, FK/related checks | WAL/backups/replicas not auto-handled |
| Read replicas | Platform replication/LSN checkpoints | Consistent read post-apply | Lag/failover/retention |
| Redis/cache | Invalidation/delete receipt | Read matching key/source scope | TTL/eviction/replicas/snapshots |
| Kafka-like event store | Tombstone/retention/purge action | Compaction/consumer checks per topic/version | Event history and DLQs |
| Object storage | Object/version delete receipts | Version inventory and retrieval checks | Lifecycle, locks, CDN, downloaded copies |
| Search index | Delete/purge + refresh | Query/index ID checks per lineage | Index lag, caches, rebuild/replay |
| Vector/RAG | Chunk/vector deletion receipts | Scoped retrieval check, pipeline lineage | Prompt logs/model providers |
| BI staging | Data product cleanup job | Scoped queries and export inventory | Snapshots/downloads/aggregates |
| Vendor | Request/attestation | Contractual verification/assurance | Subprocessors/offline copies |
| Backup | Expiry/key/lifecycle and restore proof | Restore tests + policy replay | Per-record physical erase uncertain |
| Printed paper | Destruction/handoff records per procedure | Physical custody/destruction proof | Uncontrolled photos/copies |
| Mobile/offline device | MDM sync/retire acknowledgment | Device state/allowed scope checks | Offline devices and shared copies |

### 24.1. Never verify using only an HTTP status

Codes **200, 202, or 204** carry specific API meanings and do not certify physical purge or that all consumers stopped accessing data. Know **each API/vendor's semantics** and perform follow-up verification wherever feasible.

### 24.2. Eventual consistency

Indexes or replicas may not converge instantaneously. Verification documents must specify:

- Maximum time per approved SLO.
- Read methods and convergence criteria.
- Retry counts and schedule.
- Escalation triggers.
- Final outcome codes (`VERIFIED`, `PARTIAL`, `FAILED`, or `UNKNOWN`).
- Never turning "absent after 1 second" into **gone from every copy**.

### 24.3. Independent checks may use sampling

On some backends, exhaustive physical verification is impractical. Combine **method assurance, sampling, platform guarantees, attestations, and representative restores** per risk/contract—and report the **method scope** without claiming every storage block was read.

## 25. Protecting evidence itself: minimization, access, and retention

Evidence may include user identifiers, tenant references, asset IDs, timestamps, vendor names, and hold or incident details. A poorly designed evidence store becomes a **second PII repository**.

### 25.1. Data minimization in evidence

Retain:

- Safe manifest/asset/scope references.
- Policy/approval versions.
- Actor/workload identity references.
- Method/verification versions.
- Per-copy statuses and limitations.
- Required counts/metrics.
- Evidence integrity metadata.
- Reviewer decisions and timestamps.

Do not retain by default:

- Full emails/phones/identity documents.
- Full record bodies.
- Old/new field values.
- API secrets, auth tokens, DEKs/KEKs.
- Raw SQL queries with bound parameter values.
- Full PDF/ticket bodies.
- Verbatim data subject requests in general logs.
- Raw stack traces carrying PII.

### 25.2. Evidence retention is an independent policy

Source data may be deleted while **proof metadata** remains retained for approved purposes/duties. Conversely, never retain all events/identifiers indefinitely solely under "audit." Define:

- Why evidence is kept.
- Which minimal fields suffice.
- Who may read it.
- Evidence retention trigger.
- Archiving/holds and cleanup.
- Which review process assesses subject requests touching evidence.
- How proof remains retrievable without restoring erased source data.

### 25.3. Signatures and chain of custody

Systems may sign with workload keys or append to append-only stores, governing:

- Key rotation/verification for long-lived proof.
- Access controls to keys and evidence.
- Clock/time synchronization.
- Roots of trust/service identities.
- Signer revocation/compromise handling.
- Tradeoffs between immutable audits and lawful retention/deletion.
- Scope of independent review.

Never place sensitive data on a **public blockchain** under the guise of tamper resistance; public immutability can violate minimization goals.

## 26. KPIs and assurance tiers for Deletion evidence

| Metric | What it measures | Do not infer |
|---|---|---|
| Manifest coverage | Share of requests with manifests/versions | Actions executed |
| Per-copy owner coverage | Copies with assigned executor/recipient owners | Uninventoried copies are known |
| Verified-for-scope rate | Workflows evidenced within declared scope | Absolute physical eradication |
| Unknown/partial backlog | Unverified dependencies | Never hide from reports |
| Hold-related review accuracy | Non-deletion of held records | Holds grant reuse rights |
| Reconciliation mismatch rate | Gap between execution and verified cohorts | Intent from mismatch |
| Search/index residue | Data still searchable post-source delete | Conflate ACLs with deletion |
| Restore recontamination count | Erased records resurrected on restore | Effectiveness without controls |
| Vendor attestation completeness | Replies matching requested scope | Physical proof from attestation alone |
| Evidence integrity failures | Tampering/invalid signatures | Integrity PASS means claim factual |
| Accidental over-deletion | Purges beyond approved scope | Policy/authorization health |
| Stale approvals blocked | Reqs blocked on recheck | User maliciousness |
| Deletion processing time | Approval to verification duration | Blend pending holds with eligible sets |
| Evidence read access review | Who viewed metadata | Need for plaintext read rights |
| Schema drift detection | New fields/copies reviewed | Guaranteed future coverage |
| DLP audit data minimization | Raw PII appearing in evidence/logs | Judge solely by file size |

### 26.1. SLOs need clear entry criteria

Deletion SLOs must specify:

- Start clock: request received vs. eligible/approved?
- Stop clock: primary commit vs. all declared copies verified?
- How holds/exceptions pause clocks or exclude denominators.
- Separate reporting for vendor/backup duties.
- Risk/priority tiers.
- Who gets notified, remediates, and decides on breaches.
- Trusted metrics sources that avoid leaking PII.

Never let latency targets **override legal holds**, delete unapproved data, or fabricate SUCCESS.

### 26.2. Do not make "records deleted" the sole KPI

Deleting 1 million out-of-scope rows is worse than cleanly handling 100 eligible ones. **Proof quality, proper authorization, and copy completeness outweigh raw deletion counts.**

## 27. Threat model: how can deletion evidence fail?

An evidence system risks more than **incomplete deletion**—it risks **wrongful deletion, forged outcomes, log leaks, and overstated assurances**.

| Risk | Root cause | Primary control |
|---|---|---|
| Request accepted treated as deleted | Collapsed states | Separate receipt/execution/verification |
| DB row count fakes scope coverage | Bad query or rollback | Transaction + cohort/version reconciliation |
| Access denial mistaken for deleted | Under-privileged probe | Independent scoped verification identity |
| Stale caches survive | Only DB deleted | Cache invalidation + readback |
| Unsynced replicas | Lag/failover | Consistency checkpoints/replica checks |
| CDC replay resurrects data | Missing tombstone/version guards | Replay tests and deletion ledger |
| Kafka DLQ holds raw payloads | Uninventoried store | Consumer/DLQ retention owner |
| Object versions endure | Delete marker only | Version-aware lifecycle evidence |
| Link revocation called deleted | Confusing access with erasure | Distinct status states |
| PDF thumbnails/OCR retain PII | Unmapped derivatives | Purge/rebuild per source |
| Search/vectors retain chunks | Index missed event | Per-index negative checks |
| AI provider retains prompt logs | Local vector purge only | Provider terms/status/limitations |
| Vendor ACK treated as verified | Confusing request receipt | Assurance tiers and attestations |
| Backup restores stale data | Deletion ledger skipped | Isolated restore + replay |
| Disabled key called destroyed | Misread key lifecycle | Key hierarchy/copy evidence |
| Shared key wrongly wiped | Weak tenant isolation | Key dependency/hold checks |
| Expired policies used | Outdated rules | Version and live-eligibility rechecks |
| Legal holds bypassed | SLO pressure | Fail-safe hold registry |
| Tampered manifests | Unversioned/unprotected storage | Immutable/versioned manifests |
| Forged evidence | Client sends `deleted=true` | Trusted workload identities/signatures |
| Replayed old evidence | Weak scope binding | Bind manifest/version/timestamps |
| Logs capture raw PII | Before/after dumps | Metadata-only auditing |
| Altered/deleted audit logs | Excess privileges | Separation of duties, integrity controls |
| Unknown copies ignored | Inventory gaps | Copy coverage policies + `PARTIAL` |
| Test environment PASS cited for prod | Over-broad scope wording | Explicit environment/scope stamps |
| Retry loops forever on timeout | Missing idempotency | Scoped commands, bounded retries |
| Wrong tenant wiped | Client-supplied tenant | Verified record authorization |
| Revoked approval still runs | TOCTOU | Pre-execution rechecks |
| Same asset name across versions | Unversioned manifests | Record/source version binding |
| Unqualified claims published | Marketing/legal overreach | Evidence review and wording gate |

### 27.1. Claim inaccuracies can stem from bugs or malice

Misreporting often reflects **state misunderstandings** rather than deliberate fraud. Still, unrestricted rights to edit evidence or force overrides pose severe risks—test both integration bugs and over-privileged actors.

### 27.2. "Found no PII" does not prove every trace is gone

A full-text query returning no emails might reflect index permissions, tokenization differences, or malformed queries. Failing regex matches never prove Unicode variants, images, or metadata lack emails. Verification methods must fit content types and stated scope.

## 28. Incident runbook: handling deletion evidence mismatches

### 28.1. Incident A — Primary VERIFIED yet search index keeps email

**Scenario:** Support ticket deleted from DB, yet the RAG chatbot retrieves it via an old chunk.

**Containment:**

1. Block/restrict out-of-scope retrieval or outputs per authority.
2. Halt ingestion/reindexing risks from stale snapshots.
3. Keep raw prompt/chunk emails out of public issue trackers.
4. Preserve manifest, source version, index refs, and investigative metadata.

**Investigation:**

1. Reconcile source asset, chunk lineage, index version, and policy.
2. Inspect deletion events, consumer offsets, DLQs, retries, and index refreshes.
3. Separate cache hits from raw index persistence.
4. Locate sibling copies across OCR storage, vector indexes, and prompt caches.
5. Assess actual access/recipients and security/privacy incident duties.

**Remediation/verification:**

1. Search owner purges/rebuilds under authorized manifest.
2. Authorized test principal probes chunk IDs and retrieval.
3. Run scoped replay/restore negative tests.
4. Record `VERIFIED_FOR_INDEX_SCOPE` after valid proof.
5. Keep manifest `PARTIAL` if vendor/backup proof remains incomplete.
6. Add integration regression test.

### 28.2. Incident B — Vendor acknowledged request yet provides no proof

1. Transition dependency to `ACKNOWLEDGED_PENDING_ATTESTATION`.
2. Identify file/transfer IDs, data schedules, processors, and subprocessors.
3. Vendor owner requests scoped outcome through contractual channels.
4. Avoid re-sending raw files to "help the vendor search" unless necessary.
5. Restrict ongoing transfers if risky and permitted.
6. Privacy/legal/security assess duties and contextual impact.
7. Record explicit limitations, reviewer, follow-up date, and `UNKNOWN/PARTIAL`.
8. Review contract/evidence interfaces to prevent recurrence.

### 28.3. Incident C — Backup restore resurrects deleted accounts

1. Isolate restored environment; block user API traffic.
2. Load authoritative deletion/correction/hold ledger.
3. Reapply inside approved scope using authorized executors.
4. Update related caches/search/BI/events.
5. Execute negative retrieval and auth tests.
6. Do not destroy backups arbitrarily if lawful retention applies.
7. Record restore evidence, approval, and unverified areas.
8. Reopen only after policy, owner, and operational checks pass.

### 28.4. Incident D — Wrong retention trigger caused over-deletion

1. Stop offending executors, schedulers, retries, and manifest/methods.
2. Preserve exact metadata and scope without dumping raw data into logs.
3. Pinpoint trigger mix-ups (`created_at` vs. `verified closed_at`, etc.).
4. Consult data owner, legal/privacy, and incident lead on obligations and recovery options.
5. Restore safely per workflow where authorized and backed by valid data.
6. Reapply current ACLs, holds, and deletion ledgers before serving.
7. Fix rules/versions; add tests for ACTIVE/REOPENED/HOLD/UNKNOWN.
8. Conduct post-incident review measuring **over-deletion impact**, not merely "re-ran job."

### 28.5. Incident E — Evidence bundle tampered or signed by wrong workload

1. Restrict write/sealing privileges on evidence.
2. Secure artifacts, signature logs, workload identities, and event timestamps.
3. Compare manifest versions against append-only audits and executor receipts.
4. Identify affected claim scopes.
5. Stop trusting/distributing unverified deletion certificates.
6. Revoke/manage compromised keys or workload identities per procedure.
7. Reconstruct evidence from trusted sources if feasible.
8. Disclose which claims lost integrity and remaining assurance levels.

### 28.6. Never close an incident with a vague statement

Strong conclusion:

> **Primary, cache, and search are verified within scope S. Vendor attestation is pending, backups follow policy B, and restore test R passed in the defined environment. Conditional closure is logged under manifest M.**

Weak conclusion:

> **All deleted, incident closed.**

## 29. Deletion evidence test suite: policy, execution, and proof

All scenarios below run on synthetic datasets without production PII in CI.

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | Deletion request received | Status `RECEIVED`, not yet `VERIFIED` |
| T02 | Request names nonexistent `asset_ref` | Reject/review, never auto-delete |
| T03 | Wrong-tenant actor requests deletion | Deny before creating manifest |
| T04 | Actor lacks approve role | Cannot self-approve |
| T05 | Owner has review privilege but no execute privilege | Cannot invoke destructive actions |
| T06 | Retention policy unapproved | Block/review |
| T07 | Trigger lacks trusted source | `UNKNOWN`; do not compute expiry |
| T08 | Ticket still `ACTIVE` | Ineligible for disposal under rule |
| T09 | Ticket closed before condition matures | Do not delete |
| T10 | Another purpose stays valid | Retain eligible subsets/conditions |
| T11 | Active legal hold | `BLOCK/RETAIN_RESTRICTED` |
| T12 | Hold registry timeout | Fail safe, never auto-delete |
| T13 | Hold lifted while another obligation endures | Do not auto-delete |
| T14 | Manifest missing policy version | Block dispatch |
| T15 | Manifest missing source version | Block dispatch |
| T16 | Manifest modified post-approval | Integrity/version check fails |
| T17 | Approved cohort A swaps to cohort B | Reject stale approval |
| T18 | Approval expired/revoked | Block |
| T19 | Record modified after manifest signed | Recheck source version |
| T20 | Spoofed executor identity | Deny |
| T21 | Executor attempts out-of-manifest deletion | Deny/alert |
| T22 | `DELETE` transaction rolled back | Do not log committed |
| T23 | Job returns HTTP 202 Accepted | Do not log `VERIFIED` |
| T24 | Retry `DELETE` affects 0 rows | Reconcile idempotently without misstating |
| T25 | Primary deletes exact cohort | Execution evidence scope-bound |
| T26 | Read verifier denied by RLS | Never stamp negative-delete verified |
| T27 | Primary purged while replica lags | Pending consistency/recheck |
| T28 | Cache still holds key | `PARTIAL` |
| T29 | Cache expired yet disk snapshot remains | Record method/limitations |
| T30 | CDC replays pre-deletion version | Tombstone/version guard stops resurrection |
| T31 | DLQ retains raw events | Dependency unverified |
| T32 | Consumer ACKs prior to index commit | Test catches faulty evidence |
| T33 | Search index still holds document | `PARTIAL/FAIL` |
| T34 | Search negative probe hits wrong collection | Test rejected |
| T35 | Source ticket erased yet OCR text persists | Mandatory derived cleanup |
| T36 | Chunk index purged while prompt cache lingers | Never claim full AI lifecycle cleared |
| T37 | Embeddings persist | Assess risk and method accurately |
| T38 | Model provider trained on data | Never promise untrain via local delete |
| T39 | Object delete marker placed | Do not count versions as wiped |
| T40 | Older object versions remain | Lifecycle/version purge per policy |
| T41 | Signed URL revoked | Only `ACCESS_REVOKED` |
| T42 | External party downloaded file | Do not claim file recall |
| T43 | PDF redacted while raw copies persist | Track raw versions independently |
| T44 | CDN thumbnail persists | `PARTIAL` and purge/verify |
| T45 | BI raw staging unpurged | Handle via source lineage |
| T46 | BI aggregate allows inference | Classification/retention review |
| T47 | Telemetry SDK logged emails | Handle log/vendor copies separately |
| T48 | Backups follow approved retention | Record proper methods and limits |
| T49 | Backups lack restore verification | Do not claim restore-safe verified |
| T50 | Restored old snapshot resurrects data | Test FAILS |
| T51 | Restore replays deletion ledger | Negative retrieval verified pre-open |
| T52 | Key disabled yet reversible | Never call crypto-erasure complete |
| T53 | DEK shared with unrelated records | Block over-broad key destruction |
| T54 | Plaintext exports endure despite key destruction | Never claim universal unreadability |
| T55 | Vendor ACKs deletion request | Status `ACKNOWLEDGED` |
| T56 | Vendor attestation states "done" sans scope | Assess assurance/limitations |
| T57 | Vendor has undeclared subprocessor | `UNKNOWN_COPY_COVERAGE` |
| T58 | Recipient offline/unsynced | `UNKNOWN/PENDING` per policy |
| T59 | Physical paper unshredded | Never claim paper copies wiped |
| T60 | Proof artifact embeds raw emails | Privacy test FAILS |
| T61 | Unsalted email hash saved in audit | Review re-identification risk |
| T62 | Valid signature over un-deleted data | Integrity PASS does not make claim true |
| T63 | Signer workload revoked | Review/reseal per policy, log provenance |
| T64 | Evidence reflects clock skew | Fix time source and scope claim |
| T65 | `VERIFIED` status omits a dependency | Coverage check FAILS |
| T66 | New sensitive field added to events | Trigger data map/schema review |
| T67 | Unregistered new storage sink | Never mark global `VERIFIED` |
| T68 | Manifest listed 5 copies, registry shows 6 | Review/amend manifest |
| T69 | One copy `FAILED`, four `VERIFIED` | Overall `PARTIAL` |
| T70 | Timed-out job retries late | Never wipe newer records |
| T71 | Dual executors target one manifest | Concurrency guard/idempotency |
| T72 | Mid-job owner handoff | Valid owner/version/sign-off |
| T73 | Owner leaves org | Escalate, do not auto-close |
| T74 | Unassessed anonymization | Never mark anonymous verified |
| T75 | DLP artifact stored encrypted | Still govern lifecycle/keys |
| T76 | Vendor contract expires | Check return/delete/outstanding copies |
| T77 | Monitoring catches post-VERIFIED resurrection | Reopen/incident and issue new claim version |
| T78 | UI API returns 200 while proof `PARTIAL` | UI must not display "all wiped" |
| T79 | SLO breaches due to legal hold | Classify cleanly without lifting hold |
| T80 | Evidence retention expires under policy | Dispose evidence with authority |
| T81 | Sandbox index passes tests | Never label `VERIFIED_PRODUCTION_ALL` |
| T82 | Unauthorized auditor queries evidence | Deny per scope |
| T83 | Incident log tries dumping before/after rows | Block/redact raw PII |
| T84 | Archive still answers marketing queries | Enforce retention-only purpose lock |
| T85 | Tenant deletion perturbs shared aggregate | Review output policy/lineage |
| T86 | Event bus drops tombstones before replay window | Replay resilience test fails |
| T87 | Vendor retains synthetic record IDs only | Verify zero raw source then review linkability |
| T88 | User asked to rectify rather than delete | Do not run misplaced delete commands |
| T89 | Backup key destroyed under active hold | Block destructive action |
| T90 | Policy engine fails and worker fails open | Test FAILS |
| T91 | `deleted` flag true yet DB row internal-readable | Logical delete ≠ physical deletion |
| T92 | Unscannable encrypted ZIP in export bucket | `UNKNOWN_COPY_CONTENT`, never default-safe |
| T93 | Primary delete cascades out of scope | Preflight/guard detects over-delete |
| T94 | Test principal sees 0 via RLS despite live rows | Verifier must hold proper identity |
| T95 | Object version inventory vs. current key mismatch | Inspect surviving noncurrent versions |
| T96 | Deletion manifest key/path embeds email | Minimization audit fails |
| T97 | Vendor holds hidden contractual backup | Review scope and attestations |
| T98 | Job canceled mid-way across sinks | `PARTIAL`, no fake rollback |
| T99 | Index rebuilt from stale raw staging | Recontamination guard catches |
| T100 | Team adds undeclared AI pipeline | Lineage review and regression check |

### 29.1. Four test layers

**Unit tests:** policy precedence, state transitions, versioning, holds, manifest validation, claim phrasing.

**Integration tests:** primary/cache/search/queue/BI executors, retries, transactions, identities, current-state rechecks.

**End-to-end tests:** request → scoped manifest → execution → recipient/sink verification → evidence bundle → sign-off; environment-appropriate restore/replay tests.

**Governance tests:** ownership, vendor contracts, approver separation, audit retention, exceptions, and external claim phrasing.

### 29.2. Test output must support re-auditing

~~~text
TEST_ID: T33
ENVIRONMENT: isolated-search-fixture
ASSET: booking/support-demo
MANIFEST: delete-manifest-test-033
SOURCE_VERSION: 4
POLICY_VERSION: 3
ACTION: remove document and derived chunks
EXPECTED: no matching documents in verified test index
OBSERVED: zero scoped hits after refresh and lineage reconciliation
RESULT: PASS_FOR_SEARCH_TEST_SCOPE
LIMITATIONS: vendor, backups and production not covered
~~~

Keep real customer data out of test reports and never elevate test-scope PASS into production truth.

## 30. Case study: multi-tenant booking system data deletion

**Assumed architecture:** Spring Boot, PostgreSQL, Redis, Kafka, data warehouse, object storage, email vendor, search/AI/RAG, and backup/DR. Fields carry internal labels **PERSONAL_CONTACT_EMAIL** and **CONFIDENTIAL**.

The platform receives a customer data request. Data owner and privacy/records authorities determine eligible fields whose purpose expired can be deleted, while certain transaction documents must remain under restricted retention obligations. That requires **multiple distinct claims**, not a single Boolean.

### 30.1. Scope and handling plan

| Component | Decided action | Evidence required |
|---|---|---|
| Booking primary | Delete/minimize eligible fields | Scoped commit and reconciliation |
| Support tickets | Inspect open cases/holds | Policy decision or retained restriction |
| Redis | Purge linked keys | Invalidation + scoped read |
| Kafka/DLQ | Manage event retention, tombstones, replay | Consumer/replay evidence |
| BI raw staging | Wipe fields/rows lacking purpose | Queries + export inventory |
| Generated reports | Process in-scope files/versions | Object/version evidence |
| Search/RAG | Purge chunks/embeddings/caches | Index and authorized retrieval proof |
| Notification vendor | Contractual request/delete/attest | DPA-aligned evidence |
| Backup | Lifecycle restriction and restore guards | Approved backup controls + restore test |
| Audit evidence | Store permitted metadata only | Access/retention validation |

### 30.2. Sequential execution trace

1. **RECEIVED** — API confirms request receipt.
2. **ELIGIBILITY REVIEW** — Verify identity, purpose, retention, holds, and record scope.
3. **APPROVED MANIFEST** — Freeze snapshot/version and dependencies.
4. **DISPATCH** — Send scoped commands to authorized executors.
5. **PRIMARY COMMITTED** — DB transaction completed.
6. **CACHE VERIFIED** — Cache keys cleared within test scope.
7. **SEARCH FAILED** — Index consumer timed out; retain `PARTIAL`.
8. **VENDOR ACKNOWLEDGED** — Lacks attestation yet; hold pending.
9. **BACKUP METHOD DOCUMENTED** — Policy specifies restore safeguards, representative test not yet run.
10. **REMEDIATION** — Clear search index, obtain vendor evidence, run restore test.
11. **EVIDENCE SIGNOFF** — Only once all criteria within declared scope are met.
12. **RECONTAMINATION MONITOR** — Watch inbound imports/replays/restores.

### 30.3. Comparing two reports

**Flawed report:**

> All contact information deleted. All jobs succeeded.

**Accurate report:**

> Primary database and cache verified within approved scope. Search index is reprocessing; vendor acknowledged the request and awaits deletion attestation; backups follow separate retention and await restore verification. Current state: **PARTIAL**, with manifest, owner, and tracking plan.

### 30.4. Handling holds covering part of a cohort

Manifests must split exact record/field scopes. Records with retention duties move into **RETAINED_ON_HOLD/RETENTION_ONLY**, never erased alongside eligible records. Meanwhile, retained items remain restricted to their **approved preservation purpose**, never reused for marketing or training.

### 30.5. Mid-flight policy changes

If retention rules change or ownership transfers, store the new policy version and decision. Never reuse old approvals solely by manifest name. Older issued evidence may remain as history, while **new claims must reflect live state and updated verification limits**.

## 31. Practical exercise: designing a Deletion evidence system

**Prompt:** A booking platform runs primary DB, Redis, Kafka/DLQ, object storage, search, RAG, BI, backups, and a vendor. Currently it writes **deleted=true** straight after SQL reports affected rows and tells users "all data deleted." Redesign the architecture without inventing statutory retention terms or legal obligations.

### Task 1 — Claim taxonomy

Define `RECEIVED`, `ELIGIBLE`, `APPROVED`, `EXECUTED`, `VERIFIED_FOR_SCOPE`, `PARTIAL`, `UNKNOWN`, and `RETAINED_ON_HOLD`. Give examples prohibiting upward status inflation.

### Task 2 — Scope map

List source assets, fields, tenant/cohorts, owners, purposes, and downstream dependencies. Draw a Mermaid diagram covering at least primary, caches, events, BI, search/RAG, vendor, and backups.

### Task 3 — Eligibility review

Design checks for identity, role, tenant, live purpose, approved retention trigger, holds/obligations, and source version. Specify fail-safe behavior if the hold registry goes down.

### Task 4 — Manifest JSON

Design a manifest schema covering asset, record scope, policy/approval, source version, dependencies, owners, methods, verifiers, and idempotency refs without raw contact emails.

### Task 5 — SQL metadata

Create tables for manifests, copy outcomes, and audit events. Write queries surfacing unverified dependencies and per-owner backlogs.

### Task 6 — Primary evidence

Contrast independent **transaction committed** checks vs. **authorized negative queries**. Explain why a 404 or 0 rows triggered by RLS does not prove deletion.

### Task 7 — CDC and replay

Design tombstones/version guards stopping stale Kafka or CDC events; exercise restoring an older snapshot plus offset replay.

### Task 8 — Object versions

A PDF was deleted by key yet older versions and thumbnails endure. Detail inventory, lifecycle, verification, and accurate states.

### Task 9 — AI/RAG

Trace lineage from source ticket → OCR → chunks → embeddings → search → prompt caches. State limits when a model provider processed raw content.

### Task 10 — Backup/DR

Design tests proving snapshot restores predating deletion never resurrect erased records, without recklessly destroying held backups.

### Task 11 — Cryptographic erasure

Build a checklist covering key hierarchies, DEK/KEK, backups/escrow, plaintext copies, tenant isolation, holds, and KMS logs. Contrast rotation, disablement, and destruction.

### Task 12 — Vendor attestations

Construct states for request acknowledged, scheduled, execution attested, verified-to-defined-assurance, and unknown. Address subprocessors.

### Task 13 — PII-free evidence

Design an event schema storing safe refs, statuses, policy/method versions, timestamps, and evidence refs. Explain why bare email hashes are unsafe by default.

### Task 14 — Failure runbook

Simulate verified primary deletion while search still returns emails; write a runbook spanning containment, source/version mapping, reprocessing, tests, and closure.

### Task 15 — Test suite

Author at least **25 tests** from the 100-scenario matrix covering cross-tenant attempts, active holds, transaction rollbacks, index lag, object versions, vendor ACKs, restores, and signer compromise.

### Task 16 — Communicating outcomes

Draft an internal update for **PARTIAL** and another for **VERIFIED_FOR_DECLARED_SCOPE**, explicitly naming limitations without promising absolute erasure.

### Task 17 — KPIs and ownership

Propose metrics for verified copy coverage, unknown dependencies, source reappearance, over-deletion, pending vendors, evidence integrity, and audit minimization. Map owners, approvers, executors, verifiers, and auditors.

### Solution hints

- Every assertion demands **scope, timestamp, method, actor, source version, and evidence**.
- **Request accepted** ≠ **executed**.
- **Primary committed** ≠ **all copies verified**.
- **Vendor acknowledged** ≠ **vendor deleted**.
- **Digital signatures** establish integrity, not factual truth.
- **Backup restores** must replay deletion ledgers/live ACLs.
- Reporting **UNKNOWN/PARTIAL** under evidence gaps is more accurate and responsible than assuming total erasure.
- **Evidence** requires its own privacy protections and retention policy.

## 32. Deletion evidence acceptance checklist

- [ ] Owner and valid purpose established for in-scope data.
- [ ] Deletion request verified on identity, tenant, and record scope.
- [ ] Retention triggers/policies/holds checked before action.
- [ ] No auto-deletion triggered purely by `created_at` or client flags.
- [ ] Manifest specifies asset, scope, source version, policy version, and approval.
- [ ] Copies and derivatives inventoried with explicit owners.
- [ ] New sinks, fields, AI pipelines, or vendors trigger inventory reviews.
- [ ] Each dependency uses a tailored disposal method rather than a flawed uniform one.
- [ ] Executors hold narrow manifest-bound rights preventing cross-tenant deletion.
- [ ] Workers recheck source version, holds, and approvals right before deletion.
- [ ] Retries and duplicate commands execute idempotently.
- [ ] Clear separation among `REQUESTED/ACKNOWLEDGED/EXECUTED/VERIFIED`.
- [ ] Primary DB carries transaction evidence and scoped reconciliation.
- [ ] Read verifiers hold valid visibility, never trusting lone 403/404 responses as deleted.
- [ ] Replica lag and consistency semantics factored into checks.
- [ ] Caches/CDC/replays guarded with tombstones or anti-resurrection controls.
- [ ] Queues and DLQs inventoried across the data lifecycle.
- [ ] Object storage verifies versions, CDNs, previews, and exports.
- [ ] Search/OCR/RAG/vector/indexes/caches maintain lineage and purge checks.
- [ ] Embeddings and hashed IDs never assumed anonymous automatically.
- [ ] AI/model provider handling reviewed against contracts and limits.
- [ ] Logs/traces/SDK telemetry stripped of unnecessary raw PII.
- [ ] External/vendor exports tracked via transfer IDs and evidence requests.
- [ ] Vendor acknowledgments never blindly stamped `VERIFIED`.
- [ ] Backups assigned owners, lifecycle rules, and restore safeguards.
- [ ] Restore tests apply active deletions/corrections/ACLs before opening APIs.
- [ ] Cryptographic erasure checks key copies/plaintext/shared keys/holds.
- [ ] Never equate key rotation, key disablement, and destroyed keys.
- [ ] Evidence maintains provenance, trusted executor identities, and timestamps.
- [ ] Signatures/append-only logs guard integrity without replacing live verification.
- [ ] Audits omit raw emails, PII, tokens, or DEKs.
- [ ] Evidence retention, read privileges, and archiving approved.
- [ ] Per-copy outcomes reconciled against expected dependency inventory.
- [ ] `UNKNOWN/PARTIAL` carry owners, root causes, plans, and reviews.
- [ ] Closure blocked when critical sinks fail or remain unknown.
- [ ] User-facing statuses specify scope and limitations without absolute promises.
- [ ] Incident runbooks cover data reappearance and over-deletion.
- [ ] Restores/migrations/CDC events trigger post-closure re-checks.
- [ ] Tests cover negative, authorization, E2E, and governance cases.
- [ ] Test-environment PASS never mislabeled as full production PASS.
- [ ] SLOs measure true statuses and never push bypassing legal holds.
- [ ] Subject-matter QA and concrete legal/contractual conditions handled in dedicated reviews.

**Key takeaway:** *Deletion evidence* is not merely a DELETE query, cron SUCCESS, HTTP 200, or signed certificate. It is a **traceable chain of proof with explicit scope and limitations**, running from eligibility decisions, approvals, and manifests through execution outcomes, per-source/copy/recipient verification, and monitoring against restore/replay reappearance. Distinguish **logical deletion, store purge, derivative disposal, access restriction, cryptographic erasure, vendor attestations, and backup lifecycles**. Reporting **PARTIAL/UNKNOWN** when proof gaps exist is far better than making unverifiable promises of "all data deleted." Every evidence artifact must itself uphold **data minimization, access control, integrity, retention, and monitoring governance**.
