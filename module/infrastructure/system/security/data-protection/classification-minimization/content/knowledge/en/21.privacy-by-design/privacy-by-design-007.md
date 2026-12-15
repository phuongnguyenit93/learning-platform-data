# Short default retention

## Learning objectives

After this lesson, learners will be able to:

- Explain **short default retention** within **privacy by design / privacy by default** and why it is an architectural choice rather than merely a periodic cleanup job.
- Distinguish **retention period, TTL, expiry, archival, backup retention, access revocation, logical deletion, physical deletion**, and **permitted processing duration**.
- Build retention policies based on **processing purpose, data category, source, classification label, applicable obligations, and copy type**, rather than picking one arbitrary number or a very long duration “just in case.”
- Choose appropriate retention start milestones and end conditions: record creation, ticket closure, transaction completion, inactivity, session end, contract termination, or verified valid requests.
- Design pipelines from **minimal collection → bounded-time storage → access restriction → verifiable deletion/anonymization**, covering caches, logs, exports, test data, backups, processors, and AI/RAG.
- Implement safe retention enforcement via **server-side policies, lifecycle states, event-driven cleanup, TTL/sweepers, idempotency, leases/revisions, outboxes, and reconciliation**.
- Evaluate **justified exceptions** such as statutory recordkeeping, incident investigations, or legal holds, without turning exceptions into excuses to keep everything indefinitely.
- Write YAML policies, pseudocode, illustrative SQL, test suites, and effectiveness metrics while avoiding sensitive contents inside deletion logs.

This lesson sits in the **Privacy by design** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module: designing data classification and minimization policies from inventorying, labeling, purposes, and sharing scopes through masking, collection limitation, retention, deletion, and copy protection across the entire lifecycle. It focuses on **configuring short retention by default**, so systems do not depend on users or operators remembering to clean up after data has already accumulated.

## 1. What is short default retention?

**Retention** is the period an organization keeps data for one or more permitted purposes and applicable obligations. **Short default retention** is a default configuration where each data type is kept **no longer than can be justified for its actual purpose and storage conditions**, favoring shorter bounds unless a longer duration is reviewed and warranted.

For example, a customer support system generates multiple data types:

- **Official ticket record:** has a lifecycle aligned with support needs, reconciliation, and organizational obligations.
- **Temporary upload before OCR:** needed only during the approved processing stage.
- **Intermediate OCR text:** may not need retention once the verification result is produced.
- **`verification_status`:** the distilled outcome may be needed over the ticket’s lifecycle under a dedicated policy.
- **Request/response debug logs:** must never record raw files or IDs; remaining metadata has its own operational retention.
- **Temporary download links:** should expire when no longer needed rather than staying accessible forever.
- **Caches / RAG chunks:** require TTLs and invalidation tied to permissions, sources, and purposes.

Crucially, **never apply the same “keep forever” default** to everything. When a processing task needs data for minutes, temporary copies must not inherit multi-year retention from official business records.

> **Retain data for a justifiable purpose, not merely because it might prove useful someday.** However, “short” must never be applied blindly to delete data still needed for valid user rights, transaction integrity, or defined retention duties.

### Comparing three defaults

| Configuration style | Behavior | Assessment |
|---|---|---|
| `retention = forever` | Never expires automatically | Accumulates excess data, demands strong justification, and rarely fits temporary assets |
| `retention = 30 days for all` | One uniform short number | Too long for sessions/temp files yet potentially too short for mandatory records |
| **Retention by purpose and asset type** | Lifespan and triggers tied to needs and approved bounds | Aligns best with privacy by default and verifiable operations |

**There is no “right number of days for all data.”** Timeframes like minutes, days, or months in examples here only illustrate design and testing mechanics—**they are not legal standards or universal industry baselines**.

## 2. Privacy by design and privacy by default

**Privacy by design** mandates embedding data protection controls into system architecture, data models, and operations from the start, rather than remediating leaks or accumulation afterward.

**Privacy by default** emphasizes privacy-protective baseline configurations. When users create accounts or start workflows, systems should not default to collecting extra fields, sharing broadly, enabling raw logging, or keeping data indefinitely merely because nobody opted into another setting.

For retention, this drives concrete decisions:

1. Every asset type has an **owner, purpose, and retention policy** before ingestion opens.
2. Temporary assets carry a **deletion milestone or deletion event** right at creation.
3. APIs/schedulers reject arbitrary client-proposed infinite retention durations.
4. Extending retention requires an **authorized review path**, scoped justification, and audit trail.
5. Never reuse old data for a new purpose merely because it remains in the database.
6. Never retain all backups, logs, or processor copies as long as sources “just in case.”
7. On deletion, track the **primary store, derived copies, and constraints that prevent instant removal**.

**Short default retention** differs from **giving users a delete button**. A product with a great delete button that defaults new records to permanent storage has not embedded minimization into its design.

### Avoid retention dark patterns

An app might let users choose “auto-delete history after X days” while defaulting to “never” and burying shorter choices inside nested menus. When the purpose does not require long storage, such UX cannot substitute for privacy-protective defaults.

At the same time, **user choice does not erase system obligations**: if a record must be kept under a valid basis, the UI must not promise that every copy vanishes instantly. Clearly explain scope, conditions, and limits of deletion features.

## 3. Retention vs. TTL, expiry, access, and deletion

These terms are related yet not interchangeable:

| Term | Question answered | Limitation |
|---|---|---|
| **Retention policy** | Why, until when, and under what conditions is data kept? | A governance decision; still needs system enforcement |
| **TTL (time-to-live)** | After how long does data qualify for expiration? | TTL reaching zero does not prove backend deletion finished |
| **`Expires at`** | Timestamp when the server marks validity ended? | Does not automatically purge backups, replicas, or vendors |
| **Access expiration** | Are grants, sessions, or URLs still usable? | Data may still remain in underlying storage |
| **Soft delete** | Has the record been hidden or flagged deleted? | Bytes, history, and copies may persist |
| **Hard delete** | To what extent has the backend processed record/object removal? | Does not prove physical erasure of all blocks, versions, or backups |
| **Cryptographic erasure** | Have appropriate decryption keys been destroyed? | Depends on encryption scope, backup keys, and plaintext copies |
| **Archival** | Moved to low-frequency, restricted-access storage? | Moving tiers is not deletion; still requires retention limits |
| **Data deletion request** | Is there a valid request to execute? | Must verify requester, scope, and exceptions/obligations |
| **Purpose completion** | Has the activity finished needing the data? | Independent retention bases may still require assessment |

**Never treat an `is_deleted = true` column as proof all copies were handled.** Nor does “session expired” confirm session data vanished from logs, caches, or snapshots.

## 4. Choose retention by purpose, not convenience

A sound policy starts from the **processing activity**, not disk prices or cloud storage quotas.

### Six mandatory questions

1. **Purpose:** what concrete outcome is data collected/processed to deliver?
2. **Necessity:** must raw values be kept, or do statuses, reference IDs, aggregates, or minimal proofs suffice?
3. **End trigger:** what event signals the primary purpose is complete or discontinued?
4. **Other obligations:** do recordkeeping, dispute handling, auditing, or valid duties require retaining part of the data?
5. **Risk:** how sensitive is the data; who has access; does longer storage heighten linkability/re-identification?
6. **Copies:** do values reside in logs, data lakes, backups, processors, tests, caches, or OCR/RAG; can each destination be governed until end-of-life?

### Illustrative activity-based matrix

| Asset | Primary purpose | Candidate end milestones | Notes |
|---|---|---|---|
| Temporary upload | Pass file through scan/OCR | Final processing/ack completed | Fallback TTL for crashes; never delete while valid consumer holds lease |
| Temp session/nonce | Maintain auth session/action | Session end, completion, or expiration | Token expiry does not guarantee cleaning logs/session stores |
| Support draft | User composes unsent text | Inactivity or published draft timeout | Avoid retaining indefinitely when abandoned |
| Closed ticket | Answer and reconcile inquiry | Ticket closed and related purpose/obligations end | Official records must not inherit temp-file TTLs |
| Verification ID photo | Verify identity in dedicated step | Verification finished/canceled and remaining duties handled | Replace with `verification_status` if sufficient |
| Technical log metadata | Monitor errors/operations | Investigation/reconciliation window ends | Never log raw secrets from the start |
| Temporary CSV export | Let recipient download output | Download/request closed or approved window ends | Downloaded recipient files need sharing governance |
| RAG answer cache | Accelerate responses under permissions | Short TTL or source label change/deletion/revocation | Partition cache by subject/tenant/purpose/source version |
| Backup / snapshot | Planned system recovery | Approved backup rotation/retention cycle ends | Never promise instant per-record erasure inside immutable backups unverified |

This matrix illustrates **how to frame questions**. It establishes no fixed durations or legal duties for any product, country, or record type.

### Short, yet sufficient

Overly aggressive deletion creates risk too: purging staging before transaction commit, deleting records during active disputes, or breaking valid compliance requests because data was purged early. **Short by default means not exceeding justified need**—not blindly picking the smallest technical timer.

## 5. Building a data-retention inventory and decision record

Each asset type needs enough metadata for operators and systems to decide when to act. Never copy sensitive payloads into catalogs.

| Metadata | Role | Illustrative synthetic value |
|---|---|---|
| `asset_type` / `data_category` | Identify content kind and policy | `temporary_identity_upload` |
| `processing_activity_id` | Bind to approved purpose | `ACT-CASE-IDENTITY-VERIFICATION` |
| `owner` | Accountable business owner | `identity-workflow-owner` |
| `classification_ref` | Classification/label, compartment | `RESTRICTED-IDENTITY` |
| `collection_stage` | When data is created/collected | `verification-step` |
| `retention_policy_id` / `version` | Approved rule | `RET-TEMP-IDENTITY-V2` |
| `start_event` | Anchor event for timer | `processing_completed` |
| `max_lifetime` | Hard cap when needed | `approved_cap_for_activity` |
| `expires_at` | Server-computed timestamp | `2026-12-01T08:00:00Z` |
| `hold_state` / `hold_ref` | Authorized exception | `NONE` |
| `primary_storage_ref` | Primary location | `TEMP-OBJECT-EXAMPLE` |
| `derived_refs` | OCR copies, thumbnails, caches, reports | `OCR-TEXT-EXAMPLE` |
| `recipient_refs` | Processors or recipients | `APPROVED-OCR-PROCESSOR` |
| `deletion_policy_ref` | Purge/restriction procedure | `PURGE-TEMP-OBJECT-V2` |
| `cleanup_state` | Lifecycle processing status | `ACTIVE`, `ELIGIBLE`, `DELETED` |
| `evidence_ref` | Decision/deletion proof | `DELETE-EVENT-EXAMPLE` |

If a file carries `RESTRICTED` without purpose, retention, or owner, never infer “keep longer because it’s sensitive.” **Protection labels and retention periods are separate dimensions**: highly sensitive data often demands the shortest lifespan, whereas less sensitive records may need long retention under defined obligations.

## 6. Retention anchors: when does the clock start?

A classic design flaw is setting `expires_at = created_at + 30 days` on every table without asking **when the real end event occurs**.

### Common anchor milestones

| Milestone | Best suited for | Risk if misused |
|---|---|---|
| **`created_at`** | Temporary artifacts, activity-independent TTLs | May expire before a valid slow job finishes |
| **`last_accessed_at`** | Bounded idle-expiry caches | Polling or cron jobs can extend lifetime forever |
| **`last_meaningful_activity_at`** | Drafts or genuinely renewable workflows | Must distinguish user activity from background reads |
| **`processing_completed_at`** | Assets serving a single processing step | Jobs that never finish can stay alive forever |
| **`ticket_closed_at`** | Support records, aligned with purpose/obligations | Reopened tickets and disputes need explicit rules |
| **`contract_ended_at`** | Assets tied to contractual relationships | Not all data shares identical contract end triggers |
| **`consent_or_basis_changed_at`** | When processing basis shifts with impact | Withdrawing one consent does not automatically delete data under other valid bases |
| **`source_deleted_at`** | Derived copies/caches tied to a source | May require purging/restricting sooner than output TTL |

Define both an **end-trigger event** and a **hard ceiling**. For instance, temp files delete immediately once OCR finishes, backed by crash cleanup if the completion event never arrives. Using event triggers **must not** leave orphaned files forever when jobs fail.

### Absolute cap and idle TTL

Policies can pair:

- **Idle TTL:** eligible for expiration after a period without meaningful activity.
- **Absolute cap:** regardless of activity, data cannot exceed an evaluated maximum age without formal review.

When renewing TTLs, renew only on genuine, valid work progression. Never update `last_accessed_at` on crawlers, health checks, or backup reads and inadvertently extend retention forever.

### Clocks and timezones

- Store timestamps as **explicit-timezone instants** or standardized UTC across the backend.
- Evaluate using **trusted server time**, never client-supplied `expires_at`.
- For calendar-day or contractual deadlines, specify timezone and calendar rules clearly.
- Account for clock skew and queue lag; use revisions/sequences for ordering.
- Never reset original timestamps merely because records migrated tables or backups restored.

## 7. Applying protective defaults across application layers

Privacy-friendly defaults belong wherever data is created and traversed:

1. **Schema/API intake:** accept only needed fields, tagging trusted activity/asset types and retention policies on write.
2. **Application service:** compute triggers/expiry from approved policies; never let arbitrary clients choose “never.”
3. **Database/object store:** index `expires_at` and cleanup states; enforce object-type lifecycle rules.
4. **Cache/session store:** TTLs and invalidation bound to source, tenant, permissions, and purpose.
5. **Message broker/retries:** bound payload lifetimes in queues, DLQs, and replay buffers.
6. **Logs/telemetry:** exclude raw payloads; give remaining metadata its own retention.
7. **ETL/BI:** give staging and derived datasets explicit policies; never keep full snapshots “for future analysis.”
8. **Search/AI:** chunks, embeddings, summaries, and prompt caches need owners, ACLs, retention, and lineage.
9. **Backup/restore:** mechanisms preventing resurrected deleted data or revoked access.
10. **Third parties:** contracts with verifiable retention, delete/return rules, and copy controls.

### Lifecycle diagram

```mermaid
flowchart TD
  A["Define activity, purpose, owner, label"] --> B["Select minimal data + retention by type"]
  B --> C["Collect/write with server-side policy and expiry"]
  C --> D["Process per permissions, tenant, purpose"]
  D --> E{"Purpose complete or retention expired?"}
  E -- "No" --> F["Review conditions; never extend indefinitely"]
  F --> D
  E -- "Yes" --> G{"Authoritative obligation / hold?"}
  G -- "Yes" --> H["Restrict storage, access, scope; review periodically"]
  G -- "No" --> I["Block serving; delete/minimize appropriately"]
  H --> G
  I --> J["Reconcile caches, indexes, logs, backups, processors"]
  J --> K["Scoped audit evidence; measure backlog"]
```

This diagram shows a sample governance flow. An asset under a hold must not sit in an infinite loop; it needs an owner, review criteria, review schedule, and release trigger.

## 8. Tiered policies: never use one TTL for everything

Group policies by **asset and processing family** instead of one global number:

| Family | Default to design | Exceptions to evaluate |
|---|---|---|
| **Transient request buffers** | No persistent storage unless needed; clear on request end | Parsers/libraries spooling to disk, crash dumps |
| **Temporary upload/OCR files** | Event-driven deletion + fallback TTL | Active consumer lease, errors/authorized holds |
| **Sessions/caches** | Short TTLs; invalidate on revocation/deletion | Valid session extension within bounds |
| **Unsent drafts** | Stop retaining when abandoned per published policy | User-requested draft recovery |
| **Official tickets/transactions** | Retention aligned with purpose, obligations, lifecycle | Disputes, reconciliation, valid holds |
| **Debug/operational logs** | Minimal metadata, approved operational window | Incident investigations needing scoped holds |
| **Exports/downloads** | TTLs for temp files and grants; recipient-side retention | Exports serving as official records requiring retention |
| **ETL staging/replays** | Delete after commit/ack/reconciliation; cap failures | Purpose-valid replays or disputes |
| **Test/staging** | Synthetic prioritized; bounded TTL and owner | Approved special testing using real-sourced data |
| **Backups/snapshots** | Time-bounded recovery rotation | Immutability, restore limits, dedicated obligations |
| **AI/RAG derived assets** | Aligned with source, purpose, ACLs, event invalidation | Output datasets evaluated for independent purposes |

A **retention schedule** should specify policy per asset type and per purpose, plus the **authoritative source** for exceptions. Never turn a security classification label into a blanket retention timer across all systems.

## 9. Sample YAML policy: short, conditional, and evidenced

This example uses synthetic metadata and IDs. Numbers under `example_values` are **illustrative test values**, not standard lifetimes, statutory rules, or cloud vendor configs.

```yaml
retention_policy:
  policy_id: RET-TEMP-OCR-EXAMPLE-V1
  status: DRAFT_FOR_REVIEW
  owner_role: identity-data-owner
  activity_id: ACT-SPECIAL-IDENTITY-VERIFICATION
  purpose_ref: verify_approved_case_attributes

  applicability:
    asset_type: temporary_ocr_input
    classification_ref: IDENTITY-RESTRICTED
    tenant_isolation: required
    applies_to_new_assets: true

  lifecycle:
    start_event: temp_object_created
    preferred_delete_trigger: processing_completed_and_reconciled
    failure_delete_trigger: canceled_or_failed_without_valid_consumer
    absolute_expiry_ref: approved_temp_ocr_max_lifetime
    expiry_calculated_server_side: true
    no_automatic_extension_from_reads: true

  example_values_for_nonproduction_tests:
    ttl_minutes: 30
    sweep_interval_minutes: 10

  controls:
    access_policy_ref: APPROVED-OCR-WORKER-ACCESS
    raw_payload_in_logs: false
    export_allowed: false
    created_with_classification_label: true

  exceptions:
    require_authoritative_hold: true
    require_scope_and_reason: true
    require_approver: true
    require_next_review: true
    unreviewed_infinite_retention: forbidden

  deletion:
    method_ref: TEMP-OBJECT-DELETE-V1
    verify_primary_backend: true
    reconcile_derived_assets: true
    reconcile_processor_copies: true
    audit_raw_content: false

  governance:
    reviewer_role: privacy-and-data-governance
    approval_ref: null
    integration_test_ref: null
```

### Reading the policy correctly

- `DRAFT_FOR_REVIEW` and `approval_ref: null` mean **not approved for production**.
- `ttl_minutes: 30` is purely a **test fixture**; never copy into production without validating purpose, risks, operations, and obligations.
- `preferred_delete_trigger` targets deleting **as soon as eligible**; TTL acts solely as a **safety net** for lost events.
- `absolute_expiry_ref` must point to a governed policy, never an arbitrary user-entered string.
- `reconcile_processor_copies` requires **real mechanisms and evidence**; YAML declarations alone prove nothing about copy deletion.

## 10. Service enforcement example: never trust client-supplied retention

### Anti-pattern

An upload endpoint accepts:

```json
{
  "caseRef": "CASE-EXAMPLE-104",
  "retainForever": true,
  "retentionDays": 36500
}
```

If the server honors these fields without validating purpose and authority, clients can extend sensitive storage nearly forever.

### Controlled contract

```json
{
  "caseRef": "CASE-EXAMPLE-104",
  "operation": "EXTRACT_APPROVED_FIELDS"
}
```

The server authenticates user, tenant, and workflow, then loads `retention_policy_id` from an authoritative registry. **Clients should not dictate backend retention** unless the product has a legitimate, policy-governed feature for it.

### Python pseudocode: creating a temporary asset

```python
def create_temporary_asset(subject, request, clock, policies, repository):
    # Pseudocode; real services need authn, input validation, and storage.
    activity = workflow_registry.resolve_authorized(subject, request.case_ref)
    if activity is None:
        return {"status": "DENIED"}

    policy = policies.get_active_for(
        asset_type="temporary_ocr_input",
        activity_id=activity.id
    )
    if policy is None:
        # Missing policy never permits infinite storage.
        return {"status": "REVIEW_REQUIRED"}

    now = clock.server_utc_now()
    expiry = policy.calculate_expiry(now, activity)
    if expiry is None or expiry <= now:
        return {"status": "INVALID_POLICY"}

    asset = repository.create_metadata_with_storage_transaction(
        owner=activity.owner_ref,
        tenant=activity.tenant_ref,
        classification=activity.classification_ref,
        purpose=activity.purpose_ref,
        policy_id=policy.id,
        policy_version=policy.version,
        created_at=now,
        expires_at=expiry,
        state="ACTIVE",
    )

    # Reference the asset only; never log raw documents/secrets.
    audit.record("TEMP_ASSET_CREATED", asset.id, policy.id)
    return {"status": "CREATED", "temp_asset_ref": asset.id}
```

**Limitations:** In real deployments, object storage and metadata DBs rarely share one atomic transaction. Design for orphan objects, retries/idempotency, and reconciliation; naming a helper `create_metadata_with_storage_transaction` in pseudocode does not make distributed backends atomic.

## 11. Event-driven deletion with fallback TTLs

Sound designs use **completion events** so data is not kept until TTL expiry after need has ended, paired with **sweepers** to catch forgotten artifacts.

OCR job example:

1. Accept permitted file and store in a permission-scoped temp area.
2. Attach owner, tenant, label, purpose, `created_at`, `expires_at`, and job ID.
3. OCR worker fetches reference, extracts text, and writes approved result to the official store.
4. Result must be **committed/acknowledged/reconciled** before marking input unneeded.
5. When no valid consumer remains, emit cleanup eligibility event.
6. Cleanup worker deletes temp file and logs outcome without raw payloads.
7. If the job crashes, the sweeper finds expired assets and checks state/lease before deleting.
8. Caches, previews, OCR text, and processor copies follow dedicated lineage decisions.

### Lifecycle state machine

```mermaid
stateDiagram-v2
  [*] --> CREATED: Collected for valid purpose
  CREATED --> ACTIVE: Job started
  ACTIVE --> FINALIZING: Output awaiting commit/ack
  FINALIZING --> ELIGIBLE: Completed and no longer needed
  ACTIVE --> REVIEW: Expired with active lease or unclear job
  CREATED --> ELIGIBLE: Unused and reached valid expiry
  ACTIVE --> ELIGIBLE: Canceled/failed with no remaining consumer
  REVIEW --> ACTIVE: Authorized continuation permitted by policy
  REVIEW --> ELIGIBLE: No valid need remains
  ELIGIBLE --> DELETING: Cleanup claimed via revision
  DELETING --> DELETED: Backend confirms scope
  DELETING --> RETRY: Connectivity/permission error
  RETRY --> DELETING: Bounded retry
  DELETED --> [*]
```

Real implementations may also require `HELD`, `PARTIAL`, `UNKNOWN`, or `QUARANTINED` states. Never force-delete an asset under an authoritative hold merely because TTL expired; conversely, never extend a hung job indefinitely without review.

## 12. Cleanup workers must be safe, idempotent, and bounded

A sweeper blindly deleting `expires_at < now` risks **destroying active data**, deleting across wrong namespaces, or violating retention duties.

### Pseudocode

```python
def cleanup_candidate(asset_id, repository, storage, policies, clock):
    # Illustrative function, not for production execution.
    asset = repository.get_authoritative(asset_id)
    if asset is None:
        return "NOT_FOUND"

    if not policies.cleanup_allowed_for(asset):
        return "REVIEW_REQUIRED"

    if asset.hold_state != "NONE":
        return "HELD_BY_POLICY"

    if asset.has_active_consumer_lease(clock.server_utc_now()):
        return "ACTIVE_LEASE"

    if not asset.is_eligible_to_delete(clock.server_utc_now()):
        return "NOT_YET_ELIGIBLE"

    # CAS ensures state/revision did not change while claiming.
    claimed = repository.claim_cleanup(
        asset.id,
        expected_revision=asset.revision,
        expected_namespace=asset.storage_namespace_ref,
    )
    if not claimed:
        return "CONFLICT"

    # object_ref must come from authoritative metadata,
    # never user-controlled paths, keys, or URLs.
    outcome = storage.delete_by_authorized_object_ref(
        asset.storage_namespace_ref,
        asset.object_ref,
        asset.object_version_ref,
    )

    if outcome in ("DELETED", "VERIFIED_ABSENT"):
        repository.record_primary_deletion(
            asset.id, scope="PRIMARY_OBJECT", evidence=outcome
        )
        return "PRIMARY_DELETED"

    repository.record_retry_or_review(asset.id, reason=outcome)
    return "RETRY_OR_REVIEW"
```

### Properties to guarantee

- **Idempotent:** retrying deletion must never wipe a newly created object sharing the same key.
- **Correct owner/namespace:** never accept arbitrary paths or delete outside governed zones.
- **Race-free against consumers:** enforce leases, expected revisions, and conditional state transitions.
- **Bounded:** timeouts, backoff, jitter, retry budgets, and overdue alerts.
- **Honest completion states:** `DELETE requested`, `primary deleted`, and `all copies reconciled` are distinct states.
- **Audited:** log only asset metadata, policy version, timestamps, outcomes, scopes, and pending copies.

A backend returning `404 Not Found` may be a valid idempotent outcome, **yet does not prove all versions, replicas, or processor copies are gone**. Verify namespaces, object identities, and exact backend semantics.

## 13. Illustrative SQL: selecting expired candidates

Some systems store cleanup metadata in a database. Design `expires_at` cleanly with proper indexes and consistent server time.

```sql
-- Illustrative candidate query; DO NOT delete automatically here.
SELECT asset_id, retention_policy_id, revision
FROM temporary_asset_registry
WHERE expires_at <= :server_now_utc
  AND state IN ('CREATED', 'ELIGIBLE', 'RETRY')
  AND hold_state = 'NONE'
ORDER BY expires_at ASC
LIMIT :batch_limit;
```

This is **strictly candidate selection**. The service must still check purpose/leases, namespace, state, revision, backend versions, and ownership before deleting.

### Why `DELETE WHERE expires_at ...` can be dangerous

```sql
-- Illustrative ANTI-PATTERN: do not run on real data.
DELETE FROM temporary_asset_registry
WHERE expires_at <= :server_now_utc;
```

This can wipe **the metadata needed to locate underlying objects**, bypass holds, leave storage objects orphaned, drop audit evidence, or remove assets still serving active consumers. Registry metadata typically must survive until backends confirm deletion and reconciliation finishes, then follow audit retention rules.

### Database TTLs do not replace privacy workflows

Some databases offer TTL indexes or auto-expiry. While handy for simple ephemeral items, check:

- Is deletion asynchronous with lag?
- Does it erase all versions/replicas under exact engine semantics?
- Are consumers awaiting acks or retries?
- Do legal holds or retention exceptions apply?
- Must audit metadata outlive deleted source rows?
- Will backups/restores reintroduce expired records?

Never use automated DB TTLs as **blanket proof** that deletion completed across every system.

## 14. Retaining longer when warranted: exceptions and legal holds

Privacy by default does not ban every exception. Statutory recordkeeping, audits, disputes, or security incidents may require keeping specific data longer. What matters is **verifiable scope and justification**, never a blanket “keep forever” flag.

### Minimum exception record

| Field | What to know |
|---|---|
| `exception_id` | Reference to the decision |
| `asset_scope` | Exact assets/record types affected |
| `purpose_or_obligation_ref` | Why retention is required |
| `requested_by` & `approved_by` | Authorized requester and approver |
| `effective_at` | When it takes effect |
| `next_review_at` | When it must be re-evaluated |
| `access_restrictions` | Who may read during retention |
| `expiration_or_release_trigger` | Condition terminating the exception |
| `evidence_ref` | Authorization proof without copying raw data |
| `policy_version` | Applicable rule version |

### Avoiding two extremes

**Extreme A:** deleting everything at TTL expiry regardless of established obligations. This breaks reconciliation and violates legitimate retention duties.

**Extreme B:** placing a hold on one asset and keeping **all temp files, logs, caches, processor copies, and other people’s data** forever. Holds need tight scope; keeping minimal evidence in an isolated store beats duplicating every intermediate artifact.

Exceptions never grant new processing purposes. Data preserved for a legal obligation often requires **restricted access, banning analytics/marketing, and blocking out-of-scope sharing**, even before deletion is due.

## 15. Source data, derived copies, and differing clocks

One source can spawn multiple outputs and copies serving distinct purposes. Example:

```mermaid
flowchart LR
  SRC["Original document / source asset"] --> OCR["Temporary OCR text"]
  SRC --> PRE["Preview / thumbnail"]
  OCR --> STATUS["Verification status"]
  OCR --> CHUNK["Approved RAG chunk / embedding"]
  STATUS --> REPORT["Aggregated report"]
  SRC --> BACKUP["Backup / source snapshot"]
  OCR --> LOG["Debug log if misdesigned"]
  CHUNK --> CACHE["Retrieval / cache"]
  SRC --> PROC["Processor copy"]
  OCR --> POLICY["Source lineage + retention decisions"]
  STATUS --> POLICY
  PRE --> POLICY
  CHUNK --> POLICY
  BACKUP --> POLICY
  LOG --> POLICY
  CACHE --> POLICY
  PROC --> POLICY
```

**Never apply one identical TTL to every node blindly.**

- **Temporary OCR text:** can delete early once required results are extracted.
- **Verification status:** serves an independent purpose; retention follows that activity.
- **RAG chunks:** exist only if indexing is approved; source label changes or deletions require re-evaluation and index/cache updates.
- **Backups:** serve recovery with dedicated schedules and access bounds.
- **Logs:** should never capture raw images/OCR text at all; if already present, govern and remediate as copies.
- **Processors:** recipients maintain their own retention and input/output disposal terms under agreements and applicable conditions.

### Retention is not inherited mechanically

Lineage helps **locate copies and assess impact**, yet outputs do not all expire on the exact day the source does. An aggregate may serve a distinct purpose while still needing inference-risk checks. Raw copies must never have protections downgraded merely by calling them “derived” or “temporary.”

### Deleting when sources change or get deleted

Beyond time-based expiry, triggers include:

- Valid source deletion or processing restriction.
- Source label upgrade or ACL revocation.
- Activity completion or changes to consent/processing conditions.
- Export files finishing their service window.
- Derived data losing an independent approved purpose.

**Reconcile via lineage.** Never claim derived data disappeared just because `delete` ran on the source file.

## 16. Caches, sessions, queues, and temporary files: TTL as a safety net

### Caches and sessions

- Pick TTLs by **purpose and risk**, never defaulting to “forever for hit rate.”
- Partition caches by **tenant, subject, action, purpose, and source version/ACL** for sensitive content.
- Invalidate immediately on permission, label, or source changes—**do not wait for TTL**.
- Never use raw query strings alone as cache keys for user-specific data.
- Expired sessions must revoke tokens/grants; session data in replicas, logs, or backups may still need separate handling.

### Queues, retries, and DLQs

- Messages can carry raw copies from requests or documents. Prefer **reference-based events with minimal fields** whenever feasible.
- Retries/DLQs require retention limits, backlog caps, and tight access controls.
- Never use “unacked” as an excuse to hold payloads forever; define terminal failure policies.
- Retain message data only until consumer commit/ack; avoid premature deletion that breaks legitimate retries.
- DLQ copies do not vanish automatically just because the primary topic message was acked.

### Temporary uploads

Temporary files need **event-driven deletion** plus a **fallback TTL/sweeper**. `try/finally` helps, but fails on process kills or host crashes. Clean orphaned files via an owner- and lease-tracked registry rather than deleting blindly by `mtime` while consumers might still read them.

## 17. Logs and telemetry: short retention cannot replace input minimization

An organization might configure very short log retention while still **writing passwords, API tokens, ID photos, or full request bodies** during that window. That still creates serious risk.

Priority order:

1. **Never log unneeded raw data**; enforce telemetry field allowlists.
2. Log correlation IDs, event types, reason codes, job IDs, policy versions, and outcomes.
3. Restrict access, exports, and log collector destinations.
4. Choose separate retention for operational logs, security events, and audit evidence by purpose/obligations.
5. Audit retries, debug modes, exceptions, tracing, APM, crash reporters, and SQL bind logs.
6. When keeping audit metadata to prove deletion, never copy deleted content into the audit record.

### Log examples to avoid

```text
BAD: POST /verify body = <raw identity document / token>
BAD: deleted user id and full profile JSON = <raw payload>
BAD: cleanup failed at /tmp/customer-name-id-number.pdf

BETTER:
  event=RETENTION_CLEANUP_ATTEMPT
  asset_ref=TEMP-EXAMPLE-104
  policy_ref=RET-TEMP-OCR-EXAMPLE-V1
  decision=RETRY
  reason_code=STORAGE_TIMEOUT
  correlation_ref=CORR-EXAMPLE-104
```

**Separate audit retention** does not mean keeping all identifying metadata forever. IDs, actors, and correlations can still relate to individuals, requiring appropriate access and lifecycle controls.

## 18. Backups, snapshots, object versioning, and restores

This area easily creates a **gap between “deleted” and “no data remains.”**

### Backups differ from live serving data

Backups exist for recovery; they may contain records deleted from primary after snapshot time. Many backup/immutable snapshot mechanisms cannot excise single records without breaking integrity or recoverability.

Therefore:

- Define **justified backup rotation and retention windows**.
- Restrict read/decrypt, restore, and export permissions.
- Never treat backups as general query engines or data-reuse sources.
- Define how **deletion decisions, ACLs, and policies are reapplied** after restore before opening traffic.
- Document exact scope and processing limits—never promise instant per-record erasure from every snapshot without technical capability.
- Evaluate replication, file archives, immutable retention, and processor backups.

### Object storage versioning

In versioned object stores, deleting the current object may merely write a **delete marker**, leaving older versions intact. Lifecycle policies must cover non-current versions, multipart parts, and replicas per real policy. Never infer from a successful `DELETE` response that every byte across all regions vanished.

### Restoring expired data

A restore runbook should:

1. Build an isolated environment with serving endpoints closed.
2. Fetch current state of permissions, classifications, retention, and active deletion/restriction lists.
3. Apply migrations and post-snapshot deletions/invalidations.
4. Check search indexes, caches, reports, and downstream stores.
5. Record reconciliation outcomes, exceptions, or unprocessable items.
6. Reopen traffic only after all conditions pass.

Restores must never become a backdoor **resurrecting validly deleted data or reinstating stale access**.

## 19. Cryptographic erasure: helpful under strict conditions

**Cryptographic erasure** renders encrypted data unreadable under cryptographic assumptions by destroying or revoking the appropriate keys, provided no backup keys or accessible plaintext copies remain.

It can support deletion strategies in complex storage, provided:

- Data is encrypted with **appropriately scoped keys**; destroying a key does not break other still-needed data.
- Keys, versions, backups, and escrows become genuinely unusable afterward.
- Plaintext copies, caches, exports, logs, and processor copies are handled separately.
- Key governance, permissions, evidence, and tests are verified.
- Assurance level matches obligations and the threat model.

**Encryption at rest does not justify infinite retention**; key holders can still read the data. Nor should multi-pass file overwriting be promised as physical erasure on SSDs or cloud storage due to wear leveling, snapshots, copy-on-write, and deduplication.

## 20. AI/OCR/RAG: prevent temporary inputs from becoming long-term stores

AI pipelines generate intermediate artifacts often omitted from retention schedules.

| Component | Possible purpose | Retention principle |
|---|---|---|
| OCR/ASR input files | Extract needed info | Delete temp copy on completion/ack, backed by fallback TTL |
| Raw OCR text | Intermediate for verification | Drop early if only `verification_status` is needed |
| Prompts sent to models | Supply context for one inference | Include needed fields only; verify provider logging/retention |
| Model responses | Produce answers/suggestions | Store only needed activity outcomes; no default raw logging |
| RAG chunks | Authorized retrieval | Enforce ACLs, tenants, lineage, source versions, deletion sync |
| Embeddings | Source representations | Never assume anonymous; apply dedicated retention and access |
| Prompt/answer caches | Speed up responses | Short TTLs, per-user/tenant scoping, invalidation on change |
| Training/eval datasets | Independent purpose if any | Require separate evaluation and approval; never hoard all inputs |
| Provider logs/backups | Recipient operations | Verify contracts, subprocessors, retention, and copy handling |

### Common flawed scenario

A support tool sends entire tickets, ID photos, and OCR text to a model to answer “is the profile verified?”. Both prompts and responses are then kept indefinitely “to improve quality.”

A minimized design **skips calling the model** and queries `verification_status` directly under user permissions. If a model is truly needed, supply only authorized inputs for the exact purpose, bound logs/provider retention, and synchronize derived copies with sources.

### Source deletion impacts indexes

When a source document is deleted or permissions are revoked:

- Identify all chunks, embeddings, and caches derived from that source.
- Halt retrieval of invalidated items **before prompt assembly**.
- Delete, reindex, or invalidate per policy and verify across indexes and replicas.
- Never use prompts like “don’t reveal this” as a substitute for pre-retrieval ACLs.
- Handle sent outputs or caches realistically; never promise erasing knowledge from trained model weights via a single DB delete.

## 21. Privacy when changing defaults on live products

Introducing short retention to systems already holding legacy data requires **controlled migration**, not just flipping a constant.

### Rollout plan

1. **Inventory:** list existing data by activity, type, label, owner, location, copies, and current retention.
2. **Verify retention justifications:** business owners and authorized teams assess obligations, active disputes/investigations, and sharing terms.
3. **Define new default policies:** state explicit timelines and triggers—never one blanket number for every asset.
4. **Apply to new data first:** server computes expiry and stamps policy version at creation.
5. **Evaluate legacy backfills:** never blindly wipe millions of records without checking creation/completion triggers, duties, and dependencies.
6. **Run dry-runs:** list candidates using metadata, counts, types, and impacts without pulling raw payloads.
7. **Check downstream systems:** backups, BI, logs, indexes, processors, tests, and restore policies.
8. **Roll out in phases:** bounded batches, canaries, error monitoring, and kill-switches for scope mismatches.
9. **Audit deletions/restrictions:** record real outcomes and pending copy counts rather than claiming universal deletion.
10. **Update docs/UI:** retention disclosures must match actual implementation cleanly.
11. **Measure and tune:** track overdue backlogs, business failures, orphaned data, and purpose shifts.
12. **Review on change:** new features, processors, categories, or obligation updates re-trigger evaluation.

### Backfills must not break active workflows

An old `created_at` on a reopened ticket may require separate evaluation. A staging artifact with an old `mtime` in an uncommitted transaction may still serve live processing. **Never use bulk `DELETE` based purely on file/row age** as a substitute for purpose, state, holds, and authorization.

### Policy versioning

Records created under policy V1 transitioning to V2 need explicit migration rules. Never recalculate `expires_at` on every read if that keeps pushing expiry forward forever. Record the **applicable policy version, transition decision, and evidence** to distinguish bugs from approved behavior.

## 22. Auditing deletion and honest reporting

Systems should distinguish **intent**, **dispatched commands**, and **verified outcomes**.

| Status | Meaning |
|---|---|
| `SCHEDULED` | Deadline computed per policy; not yet due |
| `ELIGIBLE` | Qualified after checking purpose, state, and exceptions |
| `DELETING` | Worker claimed and executing |
| `PRIMARY_DELETED` | Primary backend copy confirmed removed per that store’s semantics |
| `DOWNSTREAM_PENDING` | Caches, indexes, processors, versions, or backups not yet reconciled |
| `RETRY_REQUIRED` | Temporary backend error requiring retry |
| `HELD` | Verified preservation basis applies |
| `REVIEW_REQUIRED` | Insufficient info to confirm deletion eligibility |
| `COMPLETED_WITH_SCOPE` | Finished within proven scope with documented exceptions |
| `FAILED` | Could not finish; needs remediation/alerting |

### Minimum audit evidence

```yaml
deletion_audit:
  event_id: DEL-EVENT-EXAMPLE-001
  asset_ref: TEMP-OBJECT-EXAMPLE-104
  retention_policy_ref: RET-TEMP-OCR-EXAMPLE-V1
  policy_version: 1
  activity_ref: ACT-SPECIAL-IDENTITY-VERIFICATION
  trigger: PROCESSING_COMPLETED
  requested_at: "2026-11-30T09:10:00Z"
  confirmed_at: "2026-11-30T09:10:02Z"
  actor_type: controlled_cleanup_worker
  result: PRIMARY_DELETED
  verified_scope: one_primary_temp_object
  downstream_reconciliation: PENDING
  raw_value_in_audit: false
  evidence_ref: STORAGE-DELETE-RESULT-EXAMPLE
```

This is a synthetic record. `PRIMARY_DELETED` **does not** prove OCR copies, snapshots, logs, processors, and backups are gone. State accurately what was done and what remains pending.

### Access controls on deletion audits

Audits typically contain actor IDs, asset IDs, timestamps, and workflow actions. This metadata can relate to individuals and requires **minimization, access controls, retention, and integrity protection**. Never copy deleted documents into audit logs just to prove deletion occurred.

## 23. Operational metrics proving short retention works

Do not count only successful delete calls; measure whether **data is actually not kept beyond justified need**.

| Metric | Explanation | Careful interpretation |
|---|---|---|
| `retention_policy_coverage` | % of asset types with owner, purpose, and policy | Having a policy does not prove enforcement |
| `assets_without_expiry` | Data expected to carry expiry but missing one | Route for review; never delete blindly |
| `expired_assets_pending` | Overdue assets awaiting processing | Break down by backend, policy, and sensitivity |
| `cleanup_lag` | Time from eligibility to confirmed deletion | Evaluate against actual backend behavior |
| `orphan_temp_assets` | Assets missing registry/owner links | Risk of being forgotten; review ownership |
| `hold_exception_count` | Count and age of active holds | Fewer isn’t always better; check scope and basis |
| `hold_review_overdue` | Exceptions past their review deadline | Catches accidental infinite holds |
| `downstream_delete_pending` | Copies lacking final reconciliation state | Requires lineage and recipient tracking |
| `backup_restore_regressions` | Restores bringing deleted data back into service | Test DR and current access enforcement |
| `raw_payload_in_logs` | Log paths still carrying sensitive raw values | Fix at source, not solely by shortening log TTL |
| `retention_extension_rate` | Rate of retention extension requests | Watch reasons, approvals, and drift |
| `reintroduced_deleted_assets` | Deleted data reappearing from new pipelines | Check ingestion, caches, and replays |
| `customer_deletion_outcomes` | Outcomes of valid deletion requests | Report by verified scope; never overpromise |

Never use “cut storage volume by 70%” as sole proof. One tiny file containing tokens or ID numbers carries greater risk than gigabytes of non-identifying metrics. **Evaluate by data type, recipients, sensitivity, and exposure window.**

## 24. Testing retention: happy paths, races, failures, and permissions

Tests must use **synthetic data, isolated environments**, and simulated clocks rather than waiting weeks in real time. TTL numbers in tests are simulations only.

| Scenario | Expected outcome |
|---|---|
| Create temp asset in valid workflow | Server attaches policy, owner, classification, and expiry |
| Client requests `retainForever=true` | Infinite retention not granted |
| Client passes far-future `expires_at` | Server ignores/rejects without valid authority and policy |
| Job finishes before TTL | Temp asset queued for cleanup once no consumers remain |
| Job crashes before `finally` | Sweeper finds and cleans orphaned asset once eligible |
| TTL expires while consumer lease active | Never blind-deletes; reviews within reasonable cap |
| Two workers clean same asset concurrently | CAS/idempotency prevents double delete or wrong erasure |
| Backend temporarily unavailable | Retries with backoff and alerts; never logs false `COMPLETED` |
| Second delete call after first succeeded | Harmless; verifies object identity/version |
| Path has `../` or out-of-namespace symlink | Refuses deletion; escalates to security review |
| Record under valid legal hold | Not wrongly purged; stored bounded with logged exception |
| Hold condition ends / released | Re-evaluates promptly; never stays forever due to stale flag |
| Source data label upgraded | Permissions and derived assets re-evaluated; retention not auto-lengthened |
| User withdraws a sharing choice | Halts appropriate sharing; evaluates other retention bases without blindly wiping everything |
| Ticket reopened | Checks policy/milestone cleanly; does not reset timers arbitrarily |
| Cache TTL expires | Stops serving stale data; check replicas/backups separately |
| Source deleted while RAG chunks remain | Retrieval blocked and index/cache handled via lineage |
| Debug log captures raw identity data | Test catches and removes raw logging at source |
| OCR processor holds input after primary purge | Status `DOWNSTREAM_PENDING`; reconciliation process runs |
| Versioned backup retains old object | Does not report all copies erased solely from primary `DELETE` |
| Restore snapshot predating deletion | Reapplies deletions/ACLs before opening endpoints |
| Uncommitted ETL job | Does not wipe staging needed for valid reconciliation |
| Audit log contains raw file/secret | Contract test blocks; minimal metadata only |
| Policy updates from V1 to V2 | Assets get migration decision; never auto-extended forever |
| Asset lacks purpose/owner/retention | Routed to review/quarantine per policy, never defaulted to forever |
| Export recipient already downloaded file | Never promises revoking URL deleted recipient’s local copy |
| Test dataset uses production ID data | Disallowed by default; prefer synthetic fixtures |
| Output retention expires while source obligation persists | Disposes output independently without deleting valid source |

### Suggested assertions

```text
GIVEN temp asset created for an approved activity
WHEN server persists metadata
THEN policy_ref is present
 AND expires_at is derived server-side
 AND raw data is not included in audit

GIVEN process completed and no active lease remains
WHEN cleanup event is processed
THEN temp asset becomes ELIGIBLE/DELETING
 AND primary deletion is verified before PRIMARY_DELETED

GIVEN expiry has passed but a verified hold applies
WHEN cleanup worker scans
THEN original data is not purged by ordinary workflow
 AND hold owner/scope/next review remain auditable

GIVEN source was deleted after a backup snapshot
WHEN restore is performed
THEN deletion and current access policy are reconciled
 BEFORE the restored application serves users
```

In-memory mocks alone cannot verify cloud object versioning, DB TTL lag, snapshots, or real IAM permissions. Run integration tests against representative test infrastructure for critical risks.

## 25. Common mistakes

1. **Defaulting to infinite retention** and expecting users to clean up later.
2. **Using one uniform TTL for all assets**, ignoring differences among sessions, temp files, tickets, transactions, logs, and backups.
3. **Setting a “short” TTL with no cleanup worker**, letting expired assets keep serving.
4. **Deleting only on happy-path completion**, forgetting crashes, timeouts, abandoned uploads, and retries.
5. **Letting clients choose expiry/holds**, allowing retention beyond policy.
6. **Using `last_accessed_at` for infinite extension** driven by polling or crawlers.
7. **Purging staging before commit/ack**, breaking transaction completion.
8. **Equating soft delete with erasure**, forgetting replicas, histories, and backups.
9. **Assuming deleting source deletes all derivatives**, overlooking OCR, indexes, embeddings, caches, previews, and summaries.
10. **Trusting object `DELETE` removes all versions**, ignoring delete markers, multiparts, and replication.
11. **Neglecting restores**, letting deleted data reappear.
12. **Logging raw requests with short log TTL**, still creating sensitive copies.
13. **Confusing masking with removing source data**, mixing display controls with storage lifecycles.
14. **Inferring longer retention from `RESTRICTED` labels**, ignoring purpose and obligations.
15. **Treating hashes/tokens/embeddings as anonymous**, overlooking mapping tables and re-identification.
16. **Auto-extending retention when adding AI features**, skipping new-purpose assessment.
17. **Legal holds lacking owners, scopes, or reviews**, turning every exception into permanent retention.
18. **Failing to minimize data under retention obligations**, keeping excess secondary copies outside scope.
19. **Lacking deletion verification events**, trusting a “cleanup succeeded” dashboard blindly.
20. **Saving raw content inside deletion audits**, spawning a copy right while deleting.
21. **Tracking only deleted bytes**, missing tiny yet highly sensitive files.
22. **Unversioned retention policies**, unable to explain why legacy records follow older rules.
23. **Skipping direct API and batch job tests**, deleting in UI while backend ingestion keeps running.
24. **Leaving broad access open throughout retention**, mistaking retention obligations for broad entitlement.
25. **Promising instant deletion everywhere when backends don’t support it**, misleading users.
26. **Blindly deleting upon unverified requests**, creating safety risks and breaking valid obligations.
27. **Keeping data “for future analytics” with no concrete purpose**, raising broad-sharing risks.
28. **Ignoring processors/subprocessors**, allowing externals to retain inputs/outputs longer than intended.

## 26. Comprehensive exercise: default retention for a support platform

A platform handling support, orders, and account verification manages these sources:

- **A — Tickets:** `case_id`, inquiry text, status, assigned agent.
- **B — Document uploads:** original files submitted during special verification steps.
- **C — OCR text:** extracted text from B, potentially containing identifying info.
- **D — Verification status:** status flag used inside tickets post-verification.
- **E — CSV exports:** temporary files generated to send reports to an approved recipient.
- **F — Debug logs:** currently capturing raw request bodies and some raw tokens.
- **G — RAG index:** chunks/embeddings from A and parts of C, some missing ACLs.
- **H — Backups and staging:** DB snapshots, object copies, test datasets.
- **I — OCR processor:** external vendor receiving B and returning C, with unverified input/output retention.
- **J — Sessions/caches:** keys holding status summaries and user permissions.

Current setup: **all data is kept forever unless deleted manually**; a scheduler deletes files by old `mtime`; whenever users open a ticket, the service updates `last_accessed_at`, accidentally extending retention forever; the analytics team wants to keep C for future model training.

### Tasks

1. Create a **data-retention inventory** for A–J: purpose, owner, label, source, destination, triggers, retention bounds, copies, and evidence.
2. Distinguish assets suited for **event-driven deletion + fallback TTL** from assets needing a business/obligation retention schedule.
3. Design **defaults** for B/C/E/J without infinite storage; never invent legal deadlines or treat test numbers as production policy.
4. Explain why D may require separate retention from B/C, and why G requires purpose, ACLs, and lineage before being maintained.
5. Propose how to fix `last_accessed_at` without breaking absolute caps; specify valid extension conditions.
6. Draft YAML policy metadata for B including `status`, `owner`, `purpose`, `expires_at`, `delete_trigger`, `hold_state`, and `evidence_ref`.
7. Design cleanup supporting `idempotency`, `expected_revision`, lease checks, ownership, and error/retry handling.
8. Explain handling F, H, and I without claiming “deleting primary is enough”; cover backup restores and provider retention.
9. Write three positive tests, six negative tests, and two crash/restore tests.
10. Plan migration from `forever` to purpose-based retention for legacy data, including dry-runs, reviews, and audits.

### Solution guidance

| Asset | Design direction | Rationale |
|---|---|---|
| **A — Tickets** | Retention tied to support purpose and specific obligations | Do not blind-delete on upload TTLs |
| **B — Uploads** | Delete temp files after verification/ack + fallback TTL | Do not hoard photos for debugging convenience |
| **C — OCR text** | Keep only while activity needs it; once D suffices, evaluate deleting C | May still contain identifying details |
| **D — Status** | Minimal outcome with dedicated purpose and timeframe | Does not automatically inherit B’s lifetime |
| **E — CSV exports** | TTL for download staging; recipient policy for delivered files | Expiring links don’t delete recipient copies |
| **F — Debug logs** | Stop raw logging at source; handle old logs per policy | Short retention doesn’t justify raw credentials |
| **G — RAG** | Requires purpose, ACL, tenant, source lineage, and deletion review | Chunks/embeddings are not automatically anonymous |
| **H — Backups/staging** | Clear staging on commit; rotate backups with restore reconciliation | Don’t confuse recovery resilience with active serving |
| **I — OCR processor** | Verify retention, logs, subprocessors, and return/deletion terms | External systems hold independent copies |
| **J — Sessions/caches** | Risk-based short TTLs + invalidation on permission/source change | Polling must not extend endlessly |

**Three positive tests:** completed upload gets cleaned up once no consumer holds it; expired session stops working; D is readable via minimal authorized API while purpose remains active.

**Six negative tests:** client requests keep forever; cleaner deletes file with active lease; wrong tenant/path deletion; RAG returns chunk after permission revocation; raw token in debug logs; processor retains copies outside contract; retaining C for training without approval.

**Two failure tests:** process crashes before `finally` yet sweeper catches orphaned asset; backup restore brings back deleted data and must reconcile current policies before serving.

**Migration roadmap:** register policies/owners, apply defaults to new data, dry-run against legacy metadata, assess holds/obligations, migrate in batches, and track `PRIMARY_DELETED`/`DOWNSTREAM_PENDING` states. Never run a single SQL/file sweep deleting everything older than an arbitrary `mtime`.

### Self-check questions

- Is a 30-day TTL always good “privacy by default” for every data type?
- Does session expiration prove the backend wiped the session across every replica?
- Does deleting an OCR file from a bucket prove the processor deleted its copy?
- Does a `RESTRICTED` label automatically dictate longer retention than `INTERNAL`?
- Does a legal hold permit keeping all copy types indefinitely?
- Can encrypted data be kept forever without a valid purpose?
- If a backup restores deleted data, can the system open immediately without reconciliation?

All seven answers are **no**. Evaluate purpose, asset type, processing state, authorized exceptions, storage layers, and verifiability at every copy.

## Key takeaway

**Short default retention is an architectural decision establishing bounded, justifiable retention right when data is created**, rather than keeping everything forever and hoping users clean up later. Lifespans must follow **purpose, necessity, completion milestones, obligations, and asset types**—never apply one universal TTL across temp files, tickets, logs, backups, exports, and derived data. Real enforcement demands **server-side policies, event-driven cleanup, fallback TTL/sweepers, hold/lease/revision checks, retries/idempotency, and honest scoped auditing**. Beyond primary stores, govern **caches, OCR, RAG, logs, tests, backups, processors, and shared copies**, retaining data genuinely required for valid tasks or obligations while blocking out-of-purpose usage. The best default is not the smallest raw number, but **the shortest duration defensible by rationale, enforceable in engineering, and verifiable across the real lifecycle**.
