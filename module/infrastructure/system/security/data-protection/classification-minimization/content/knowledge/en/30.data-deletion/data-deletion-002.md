# Soft delete

## 1. What Is Soft Delete, and Why Must It Be Understood Accurately?

**Soft delete** is a technique that **marks a record or asset as deleted at the logical level** without necessarily removing the physical data from storage immediately. Instead of executing a row deletion command right away, the application may record `deleted_at`, `deletion_state`, `deleted_by_safe_ref`, `deletion_reason_code`, or an equivalent status record. Subsequent normal operations no longer return that asset to users, while authorized processes can inspect its status, restore it, or perform physical deletion per policy.

For example, a customer requests deletion of an old shipping address. The system transitions the address to **SOFT_DELETED**, preventing ordinary accounts from viewing, editing, or selecting it. However, if the record still resides in the database, backups, search indexes, or caches, **the data has not physically disappeared**. Soft delete can serve a **stop-serving and deletion-orchestration** phase; it **does not by itself satisfy all personal data erasure requirements** or retention/disposition requirements.

The lesson **"Soft delete"** belongs to the **Data deletion** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module teaches how to design data classification and minimization policies—from inventory and sensitivity labeling to processing purposes and sharing scope. Learners apply **masking, collection minimization, retention, data deletion, and protection of logs, copies, and test data across the entire lifecycle**. Accordingly, this lesson examines soft delete from the perspectives of **data governance, authorization, privacy, distributed systems architecture, and end-of-lifecycle data disposition**, not just SQL syntax.

**Key message:** **"Not seeing data in the UI" does not mean "the data has been deleted."** Soft delete is a state with a purpose, owner, permissions, and time limit; physical deletion, derived copies, backups, legal holds, and completion notices must be governed separately.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **soft delete, hide/archive, logical deactivation, tombstone, hard delete, purge, anonymization, crypto-erasure, and right-to-erasure workflows**.
2. Determine whether soft delete fits a given **record class, purpose, retention, legal hold, and data type**.
3. Design a **state machine** with conditions, access controls, and state transition time limits.
4. Create accurate **schemas, indexes, unique constraints, and query filters** when soft-deleted records exist.
5. Enforce **subject/action/resource/tenant** checks for delete, read, restore, and permanent purge.
6. Ensure **idempotency, concurrency, transactional outbox, and anti-resurrection** across retries/replays.
7. Synchronize state with **caches, search, event streams, analytics, AI/RAG, file objects, exports, logs, and backups**.
8. Build deletion workflows with **retention anchors, holds, downstream acknowledgments, and evidence**.
9. Write **YAML policies, illustrative SQL, pseudocode**, API contracts, and test matrices.
10. Measure **time to stop serving, deletion backlog, downstream purge, and restore correctness** without overclaiming.

## 2. Comparing Soft Delete with Related Concepts

| Concept | What Happens | Can Original Data Remain? | Notes |
| --- | --- | --- | --- |
| **UI hide** | Hidden only from screen | Yes; API/search may still return it | Not a deletion control if backend does not enforce |
| **Deactivation** | Account/asset becomes inactive | Yes | May need to retain for another business purpose |
| **Archive** | Moved to less-accessed storage/permissions/lifecycle | Yes | Archiving is not deletion by default |
| **Soft delete** | Marks deleted state and restricts ordinary access | Yes | Must define recovery, TTL, permissions, and purge |
| **Tombstone** | Marker indicating asset was deleted/invalidated | Possibly only marker; other copies may remain | Commonly used to prevent replay/replication |
| **Hard delete** | Deletes row/object from a specific store | Logs, replicas, snapshots, files may remain | Deletion scope depends on the system |
| **Purge** | Cleans actual data per policy, potentially across systems | Valid copies under exceptions may remain | Requires clear evidence and scope |
| **Anonymization** | Transforms data so individuals are no longer identifiable in evaluation context | Not necessarily byte erasure; strict evaluation standards | Simple hashing/masking is rarely anonymous |
| **Pseudonymization** | Replaces direct identifiers, still linkable | Yes; usually still requires governance | Does not automatically mean erased |
| **Crypto-erasure** | Renders ciphertext undecryptable by removing essential keys when conditions hold | Ciphertext/plaintext copies may remain | Requires key granularity and dependency evidence |
| **Deletion request accepted** | Deletion request received | Yes | Does not mean already executed |
| **Verified disposition** | Proved in-scope actions succeeded | Disclosed residual lawful copies may remain | Must state limits/holds |

### 2.1. Soft Delete Is a State Transition, Not a Physical Deletion Method

An `UPDATE status = 'DELETED'` statement keeps the data bytes in rows, indexes, WAL/binlogs, and snapshots depending on the database engine. Query paths can continue reading them if they fail to check state. Organizations must decide **when to physically delete or execute other retention disposition**, rather than stopping at a boolean.

### 2.2. Soft Delete Can Be Useful, But Is Not Always Needed

In some use cases, soft delete enables **undoing accidental actions**, assists auditing, and coordinates distributed systems. However, for data that does not need to be retained, keeping soft-deleted records too long can **increase risk and conflict with data minimization or erasure obligations**. Do not create an indefinite default "trash bin" for every record.

### 2.3. Do Not Call Soft Delete "Permanently Deleted"

Notifications should distinguish **"hidden/no longer in use in the UI"**, **"scheduled for deletion after condition checks"**, **"deleted from source"**, and **"disposition completed within verified scope"**. Notification wording must match actual system behavior and applicable obligations.

## 3. When Should Soft Delete Be Chosen?

Soft delete is appropriate when there is a **specific need for a transitional phase** between active use and disposition.

| Situation | Can Soft Delete Be Useful? | Necessary Conditions |
| --- | --- | --- |
| User accidentally deletes a draft | Yes | Short policy-defined restore window; contains no overdue data |
| Deleting an old shipping address | Conditionally | Stop use immediately; timely purge and copy propagation |
| Account deletion | Can be one step | Distinguish service termination, retention obligations, and erasure |
| Unpublishing a public post | Yes | Unpublish/search/CDN invalidation; purge per policy |
| Revoking a signed document | Yes | Audit/legal obligations may require retaining original separately |
| Deleting an exposed token | Soft delete is usually **insufficient** | Actually revoke/disable the credential and inspect copies |
| Deleting sensitive identity documents | With caution | Restrict immediately, decide holds/retention, and purge promptly if required |
| Canceling an order with financial transactions | Possible for operational records, does not erase obligations | Separately scoped legal/records retention |
| Deleting test data | Often unnecessary | Synthetic fixtures and disposable environments; avoid indefinite retention |
| Deleting raw secret logs | Usually requires source suppression and disposition | UI soft delete does not block log readers |
| Cleaning up an archive object | Depends on model | Object versions, replicas, retention locks, and key dependencies |

### 3.1. Soft-Deleted Records Must Have a Purpose

If a row is kept after the application stops serving it, document the purpose: **approved recovery window, dispute handling, valid preservation, post-processing synchronization, or verifiable deletion**. Do not keep it with a vague excuse like "just in case."

### 3.2. Undo Windows Differ from Mandatory Retention

A draft may be restorable for a product-defined, policy-approved window; an accounting document may carry separate retention obligations; data subject to an individual erasure request may have different deadlines/conditions. **Do not assume "all soft-deleted records are kept for 30 days" as a universal legal rule.**

## 4. Placing Soft Delete in the Data Lifecycle and Data Minimization

Soft delete typically follows **Collect → Use/Process/Share → Store → Retention review**, though it may be triggered by users, owners, automation, or verified legal requests. Every operation must have a **record class, owner, purpose, classification, lineage, and disposition rule**.

~~~mermaid
flowchart TD
    COLLECT[Collect minimally with purpose] --> STORE[Approved storage + classification]
    STORE --> USE[Use/share per authorization]
    USE --> TRIGGER[User or lifecycle deletion trigger]
    TRIGGER --> VALIDATE[Validate actor, scope, hold, obligations]
    VALIDATE -->|Reject/invalid| ACTIVE[Remain ACTIVE with safe response]
    VALIDATE -->|Accept| MARK[SOFT_DELETED + stop ordinary access]
    MARK --> EVENT[Minimal idempotent state-change event]
    EVENT --> CACHE[Invalidate cache and read models]
    EVENT --> INDEX[Remove/restrict search, vector, AI context]
    EVENT --> EXPORT[Stop exports, notify authorized processors]
    MARK --> REVIEW[Restore eligibility and retention review]
    REVIEW -->|Authorized restore in window| RESTORE[Revalidate + restore]
    REVIEW -->|Disposition due, no hold| PURGE[Hard purge source and eligible copies]
    REVIEW -->|Hold/obligation| RESTRICT[Scoped preservation, no normal use]
    PURGE --> VERIFY[Reconcile evidence, backups, recipients, replay]
    VERIFY --> STATE[Verified disposition with disclosed residual scope]
~~~

### 4.1. The Lifecycle Does Not End at the Database

A soft-deleted row can still appear in **Redis, search indexes, data warehouses, event replays, email exports, mobile offline stores, logs, and backups**. All of these copies need **paths to stop serving, update state, or delete** according to purpose and practical capability.

### 4.2. Do Not Keep Deleted Records to "Train AI Better"

If a user deletes a profile from its original use case, soft-deleted profiles must not be automatically reused for a new purpose such as training, analytics, or marketing. **A new purpose requires an independent assessment** and cannot be justified merely because raw data "is still in the DB."

## 5. Data Classification, Categories, and Privacy

Soft-deleted assets **do not automatically decrease in sensitivity**. A RESTRICTED identity document image still needs commensurate protection while sitting in a trash bin, snapshot, cache, or log.

| Data Type | What Must Soft Delete Handle? | What to Avoid |
| --- | --- | --- |
| PUBLIC/published content | Unpublish, search/CDN cache, versions | Originals/drafts may have different labels |
| INTERNAL/operational record | Stop normal reads, restrict admin restore | Do not auto-open to all employees |
| CONFIDENTIAL/personal_contact | Stop-use state, contact ref/caches, purge | Soft-deleted contacts still receiving marketing |
| CONFIDENTIAL/financial_record | Retain exact mandatory records, limit user access | Deleting accounting obligations just because user clicked delete |
| RESTRICTED/identity_document | Restricted evidence store, object versions, OCR/previews | Original data still visible in search/screenshots |
| RESTRICTED/authentication_secret | Actually revoke/rotate/disable, inspect copies | Only changing `deleted_at` of a secret |
| AI/derived-sensitive | Propagate to vectors/chunks/prompt caches | Treating embeddings as anonymous |
| UNKNOWN/REVIEW_REQUIRED | Temporarily protect, investigate data/copies | Allowing restore/re-publishing without review |

### 5.1. Labels Do Not Determine Retention

A RESTRICTED record may need deletion earlier than an INTERNAL record subject to a valid retention obligation. **Record class, processing purpose, retention anchor, obligations, legal holds, and subject rights** determine retention timelines; classification primarily determines **protection levels**.

### 5.2. Relabeling While Soft-Deleted

If classification rises from CONFIDENTIAL to RESTRICTED while a record is already soft-deleted, you must still **review key domains, grants, backup/index/derived copies, and reviewer permissions**. Restoration must not rely on the old label simply because state differed at deletion time.

### 5.3. Do Not Put PII in Tombstone Metadata

A tombstone may only need **opaque asset ref, tenant scope, deletion version/event ID, policy reason code, and timestamp**; it does not need the phone number, address, or document being deleted. Deletion events are themselves data assets requiring dedicated retention and IAM.

## 6. State Machine: ACTIVE, SOFT_DELETED, HOLD, and PURGE

A single boolean `is_deleted` easily causes confusion when a record has multiple situations: hidden, under hold, awaiting downstream, restorable, or disposed. For complex domains, define explicit **lifecycle states**.

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> SOFT_DELETED: Authorized delete
    SOFT_DELETED --> RESTORE_REVIEW: Restore request during allowed window
    RESTORE_REVIEW --> ACTIVE: Approved restore and revalidation
    RESTORE_REVIEW --> SOFT_DELETED: Denied or expired
    SOFT_DELETED --> PRESERVATION_HOLD: Scoped legal/records hold
    PRESERVATION_HOLD --> SOFT_DELETED: Hold released, reevaluate
    SOFT_DELETED --> PURGE_PENDING: Retention/disposition due
    PURGE_PENDING --> SOURCE_PURGED: Primary removed
    SOURCE_PURGED --> DOWNSTREAM_PENDING: Copies still reconciling
    DOWNSTREAM_PENDING --> DISPOSED_VERIFIED: Evidence complete for defined scope
    DOWNSTREAM_PENDING --> DOWNSTREAM_PENDING: Retry/exception
    DISPOSED_VERIFIED --> [*]
~~~

### 6.1. States Must Separate "Recoverable" from "Normally Servable"

**SOFT_DELETED** typically means **ordinary users can no longer read/edit/sell/search it**, though it may or may not be restorable. Restore eligibility depends on **policy, time window, permissions, holds, and current risk**. If the user submitted a valid erasure request or retention expired, restoration may be prohibited.

### 6.2. States That Need Distinction

| State | Returned to Ordinary Users? | Operational Meaning |
| --- | --- | --- |
| ACTIVE | Per authorization | Valid active use |
| SOFT_DELETED | No | Stopped serving, not necessarily physically deleted |
| RESTORE_REVIEW | No | Restore requested, pending verification |
| PRESERVATION_HOLD | No, except authorized workflows | Scoped mandatory preservation, usage restricted |
| PURGE_PENDING | No | Eligible for disposition, awaiting job |
| SOURCE_PURGED | No | Source processed; downstream uncertain |
| DOWNSTREAM_PENDING | No | Insufficient evidence across all related copies |
| DISPOSED_VERIFIED | No | Verified disposition within reported scope |
| RESIDUAL_COPY_DECLARED | Not normally | Copy remains with specific basis/limitations |

### 6.3. Do Not Force Every Record Through the Same State Machine

An exposed token may require **immediate revocation** before data workflows, followed by purging secret references per policy. A record with a valid retention obligation may move straight to **restricted archive/hold** without an undo window. State machines must be **applied by record class and rule**, not treated as a rigid template.

## 7. Minimal Metadata for Soft Delete

A common schema uses `deleted_at`, but distributed systems need more information for verification and deduplication.

| Field/Metadata | Purpose | Security Note |
| --- | --- | --- |
| asset_safe_ref | Identifies record/copy | Opaque, do not encode PII |
| tenant_ref | Prevents cross-tenant access | Derived from identity and record scope |
| lifecycle_state | Logical state | Versioned enum/state machine |
| deleted_at | Timestamp of state transition | Not itself a retention deadline |
| deletion_request_ref | Links to request or trigger | Do not record full request/body |
| deleted_by_safe_ref | Authorized actor/service | Do not embed raw email |
| deletion_reason_code | Standardized reason | No raw free-text PII |
| state_version | Concurrency and event ordering | Monotonically increasing per asset |
| policy_version | Rule used at decision time | Needs review when policy changes |
| label_version | Effective classification | Revalidate at restore/purge |
| retention_anchor | Business event starting the clock | Not always `deleted_at` |
| restore_eligibility_ref | Undo window/subject rules | Not an automatic right |
| hold_ref | Scoped hold | Store only safe reference |
| purge_eligible_at | Candidate disposition timestamp | Do not bypass review/holds |
| downstream_state | Which copies remain pending | Supports evidence and retries |

### 7.1. Choosing NULL vs. Enum

A simple schema may use `deleted_at IS NULL` to represent ACTIVE; a more complex schema uses **state enum + timestamp**. Never leave `deleted_at` non-null while `state=ACTIVE` without clear semantics; enforce constraints and migration/tests. A timestamp column alone cannot express **holds, purges, restore reviews, or downstream statuses**.

### 7.2. Separating Lifecycle Metadata from Business Payloads

For sensitive data, a **deletion ledger** can retain safe refs and policy actions even after the payload is purged, but the ledger must have its own **purpose, authorization, and retention** to avoid creating a new "raw PII trash bin" inside audit tables.

## 8. Authorization: Who Can Soft Delete and Who Can View Deleted Records?

**Delete** is a distinct action from **read, update, restore, export, or purge**. Owning an account does not mean being permitted to delete an organization's financial records; being a DBA does not mean being permitted to restore RESTRICTED documents outside an authorized case.

| Action | Required Control |
| --- | --- |
| Soft delete own draft | Authenticated actor, ownership, purpose, policy |
| Delete shared workspace record | Scope, role, dependency/owner review |
| Delete customer record | Verified request, identity/authority, obligations, and conflicts |
| Restore soft-deleted record | Separate authorization, current need/purpose, and time window |
| Inspect deleted payload | Restricted operational/evidence role, audited |
| Force purge | Scoped lifecycle principal, hold check, separation where needed |
| Apply/release hold | Approved records/legal authority, traceability |
| Export deleted record | DENY normally; explicit authorized evidence use |
| Bulk delete | Purpose, scope, two-person review or risk-based limits |
| Rebuild/replay | Must respect latest deletion state and tombstone ledger |

### 8.1. Object-Level Authorization Before State Change

Do not let users delete another asset just by changing `record_id` in the URL. The backend must check **identity → tenant → record relationship → delete action → purpose/constraints**, not merely verify that a JWT is valid.

### 8.2. Deletion Endpoints Are Not "Arbitrary GET Then UPDATE"

An API accepting any ID to set `is_deleted` can enable **mass data destruction** without scope, rate limits, conflict checks, and audits. For sensitive operations, consider **step-up auth, owner approval, batch guards, and dry-run review** per policy.

### 8.3. Restore Is a Different Permission

The person who created a record may **no longer be assigned** or the purpose may have ended. Restoration must **use current authorization and classification**, not simply `UPDATE deleted_at=NULL` because the caller once had access.

## 9. Query Scoping: Soft-Deleted Rows Must Be Invisible Across All Read Paths

**The most common soft-delete vulnerability** is filtering `deleted_at` in some queries while forgetting others. Inventory **single-record GETs, lists, searches, counts, aggregations, joins, admin/reporting, GraphQL resolvers, background jobs, CDC consumers, BI, and AI tools**.

### 9.1. Normal Queries

~~~sql
-- Illustrative SQL.
SELECT shipment_ref, status
FROM shipments
WHERE tenant_ref = :authorized_tenant
  AND shipment_ref = :authorized_shipment
  AND deleted_at IS NULL;
~~~

Adding `deleted_at IS NULL` alone is insufficient without **tenant/record authorization**. Nor should the frontend filter `deleted_at` after the backend returns raw rows.

### 9.2. Commonly Missed SELECT Paths

| Path | Failure Scenario | Prevention |
| --- | --- | --- |
| GET /records/:id | Forgot `deleted_at` filter | Repository/query policy and negative tests |
| Search index | Index results not removed | Tombstone propagation/invalidation |
| Count/aggregate | Soft-deleted records still summed | Define metrics and query scope |
| JOIN tables | Child rows remain active and expose PII | Referential and lifecycle joins |
| GraphQL resolver | Direct lookup by ID | Field/object authorization and query scope |
| Export | Uses different SQL than UI | Export action and deleted-state filter |
| ORM raw SQL | Bypasses global filter | Repository conventions and code review |
| Admin panel | Overly broad admin rights | Separate restricted workflow |
| BI warehouse | Old snapshot unaware of delete | CDC/state propagation and rebuild guards |
| AI RAG | Vector retrieval ignores state | Delete/invalidate before model |
| Cache | Returns stale response after delete | Invalidate/TTL/state checks |
| Mobile offline | Cached copy keeps appearing | Revocation sync and limits |

### 9.3. ORM Global Filters Are Not Absolute Guarantees

An ORM may support **default scopes/soft-delete annotations**, but raw SQL, administrative queries, join tables, and reporting can bypass them. Enforce **tests on all read paths and defense in depth** in repositories, database policies where appropriate, and API authorization. Do not treat a global filter as a substitute for tenant/row-level security.

### 9.4. Physical Rows Still Exist, So Backups/Logs Still Contain Them

Even if every API filters properly, privileged DB readers and backup restores can still access the row. Therefore, soft delete must be paired with **storage encryption/IAM, log minimization, retention deadlines, and eventual disposition**.

## 10. Sample SQL: Schema and Soft-Delete Constraints

The PostgreSQL-like example below illustrates common concerns. Do not run directly in production without adapting schema, index migrations, RLS, transactions, query plans, and permissions.

~~~sql
CREATE TABLE saved_delivery_addresses (
    tenant_ref         TEXT NOT NULL,
    address_ref        TEXT NOT NULL,
    recipient_ref      TEXT NOT NULL,
    purpose_ref        TEXT NOT NULL,
    effective_label    TEXT NOT NULL,
    label_version      TEXT NOT NULL,
    lifecycle_state    TEXT NOT NULL DEFAULT 'ACTIVE',
    deleted_at         TIMESTAMPTZ NULL,
    deleted_by_ref     TEXT NULL,
    delete_reason_code TEXT NULL,
    state_version      BIGINT NOT NULL DEFAULT 1,
    retention_ref      TEXT NOT NULL,
    retention_anchor   TIMESTAMPTZ NULL,
    PRIMARY KEY (tenant_ref, address_ref),
    CONSTRAINT address_lifecycle_consistency CHECK (
      (lifecycle_state = 'ACTIVE' AND deleted_at IS NULL)
      OR
      (lifecycle_state <> 'ACTIVE' AND deleted_at IS NOT NULL)
    )
);

-- Only ACTIVE rows are considered currently valid display names.
-- This index does not replace tenant/object-level authorization.
CREATE UNIQUE INDEX uniq_active_recipient_address
ON saved_delivery_addresses (tenant_ref, recipient_ref, address_ref)
WHERE deleted_at IS NULL;

-- Atomic update: only soft-delete an ACTIVE asset within an authorized tenant.
UPDATE saved_delivery_addresses
SET lifecycle_state = 'SOFT_DELETED',
    deleted_at = CURRENT_TIMESTAMP,
    deleted_by_ref = :actor_safe_ref,
    delete_reason_code = :approved_reason_code,
    state_version = state_version + 1
WHERE tenant_ref = :authorized_tenant_ref
  AND address_ref = :authorized_address_ref
  AND lifecycle_state = 'ACTIVE'
  AND deleted_at IS NULL
  AND state_version = :expected_state_version
RETURNING address_ref, state_version, deleted_at;
~~~

### 10.1. Why Is `state_version` Needed?

If **updates, restores, and deletes** occur concurrently, **compare-and-swap or optimistic locking** prevents stale requests from overwriting newer states. If `UPDATE` returns 0 rows, distinguish **already idempotently deleted, wrong version, asset non-existent, or unauthorized**, while avoiding disclosing the existence of out-of-scope objects.

### 10.2. Unique Constraints and Key Reuse

A standard unique constraint on email/slug can block creating a new record when an old row is soft-deleted. A **partial unique index** on ACTIVE rows is an option when the business allows reusing values; however, **not every key should be reused**. Stable business identifiers, accounting documents, or audit references may need uniqueness across the entire lifecycle. When reuse is allowed, check for conflicts upon restoration.

### 10.3. Indexes and Foreign Keys Still Need Review

Soft-deleting a parent does not automatically cascade to children like a **physical DELETE**. If a parent is soft-deleted while children stay active, APIs may leak data or create logical orphans. Apply a **domain lifecycle policy** to parent–child relationships and derived copies; do not assume all children must be deleted if they have separate purposes/obligations.

### 10.4. Illustrative SQL Is Not Yet Sufficient for Holds

The schema above does not yet fully cover **hold scopes and purge workflows**. Soft-delete conditions may allow stopping ordinary serving during a hold, whereas **hard purge** must check holds against an authoritative source. Do not simply add `WHERE hold_id IS NULL` on a potentially stale column without a consistency model.

## 11. Partial Unique Indexes and Conflicting Restores

Restoring a soft-deleted row can **violate uniqueness** if, while the row was hidden, the user created another record with the same email, slug, display name, or business constraint.

### 11.1. Example

- Customer A soft-deletes an address labeled "Home."
- Later creates a new address also labeled "Home."
- An admin attempts to restore the old address.
- If uniqueness applies only to ACTIVE `(tenant, customer, label)`, restore must **detect the conflict and handle it explicitly**.

Do not automatically delete the new record or overwrite data just to make restore succeed. You can **DENY_CONFLICT, require renaming/merging via an authorized workflow**, or restore under a different identifier if the domain allows.

### 11.2. Identity Reuse Can Cause Security Issues

When emails/user handles are allowed to be reused, an old soft-deleted record may hold **tokens, relationships, ACLs, pending invitations, or credential references**. Restore or reuse must not automatically attach old privileges to a new person. Verify **account linking, session revocation, auth factors, and tenant identity lifecycles** independently of soft delete.

## 12. API Contract: "Successfully Deleted" Must State the True Status

APIs often use `DELETE /resource/{id}`, but the HTTP result only describes request handling—it does not prove the payload has been purged everywhere.

| Response/Progress | Appropriate Interpretation |
| --- | --- |
| 204 No Content | Delete operation at the API was processed per contract; must clarify soft vs. hard |
| 202 Accepted | Request accepted; downstream processing running |
| 404 Not Found | Does not exist or not visible per authorization, avoiding enumeration |
| 409 Conflict | Lifecycle/version/obligation conflict requiring resolution |
| 403 Forbidden | Insufficient permissions per policy, avoiding unnecessary data disclosure |
| 429 Too Many Requests | Bulk abuse/rate control per policy |
| Safe operation reference | Client can poll task progress without seeing raw PII |
| Restore request accepted | Restore not guaranteed to succeed; requires eligibility and state checks |

### 12.1. Idempotency and Repeated DELETE Requests

A **repeated DELETE** request should have stable semantics per contract: if already SOFT_DELETED, do not create multiple audit events, do not extend undo windows indefinitely, and do not trigger harmful duplicate downstream deletions. Require an **idempotency key/operation ref** and tenant scope, avoiding storing raw request bodies for deduplication.

### 12.2. Do Not Leak Existence Through Error Messages

An API can return the same safe message for **non-existent records and out-of-scope records**, preventing users from guessing resource IDs to discover others' records. Internally, accurate reason codes can be stored in **access-restricted audits**.

### 12.3. Operation Statuses Must Be Clear

Responses should use terms such as **SOFT_DELETED**, **DOWNSTREAM_PENDING**, **HOLD_REVIEW_REQUIRED**, and **PURGE_COMPLETED_IN_SCOPE**, with appropriate guidance. Do not use text like "permanently erased" when only `deleted_at` was set.

## 13. Transactional Integrity: Recording State and Emitting Events

In distributed systems, ensure **the row transitions state and the required event is generated consistently**. If the DB update succeeds but the event fails to emit, search/cache retain stale data; if the event emits before DB commit, consumers might delete a record that remains ACTIVE.

### 13.1. Transactional Outbox

~~~mermaid
sequenceDiagram
    participant U as User/API caller
    participant S as Deletion service
    participant DB as Primary DB
    participant O as Outbox
    participant B as Event broker
    participant C as Consumers
    U->>S: DELETE asset ref with authorized task
    S->>S: Authz + scope + policy/hold review
    S->>DB: BEGIN: CAS ACTIVE -> SOFT_DELETED
    S->>O: In same transaction: minimal state-change event
    DB-->>S: COMMIT
    O->>B: At-least-once publish
    B->>C: Delivery of deletion event/version
    C->>C: Idempotent invalidate/purge state
    C-->>S: Status/evidence by safe ref
    S-->>U: Soft-deleted; downstream status tracked
~~~

### 13.2. At-Least-Once Delivery Requires Idempotency

Brokers can deliver events multiple times, and consumers can retry or reorder. For an event like **AssetSoftDeleted**, include **asset_safe_ref, tenant_safe_ref, state_version, event_id, action, effective_at, and policy/version refs**; do not embed the record's raw payload. Consumers use **state_version or monotonic sequences** to prevent an old UPDATE event from resurrecting data after deletion.

### 13.3. Do Not Store Full Payloads in Outbox/DLQ

An outbox storing an entire customer record "for debugging deletion" creates a **new PII copy**. Use **safe identifiers and policy refs**, with consumers accessing authorized catalogs/lineage as needed. Retention for outbox, retries, DLQ, and event replay must be separate, protecting payloads/headers and avoiding accidentally copying data being deleted.

### 13.4. CQRS and Event Sourcing Have Specific Semantics

In an event-sourced system, soft delete may be a **closed aggregate state** or tombstone event, not an ability to immediately erase an immutable historical event. Require **data minimization in event contracts from the start, retention/erasure strategies for event logs, and projection rebuild guards**; do not use "append-only" as an excuse to ignore data disposition obligations.

## 14. Cache Invalidation and Read-After-Delete

**Caches can continue returning raw records** after the DB has soft-deleted them, especially when TTLs are long or invalidation events are delayed. This prevents soft delete from achieving immediate stop-serving.

### 14.1. Defensive Design

1. Delete action updates **authoritative state** within a transaction.
2. Sensitive read paths check **current version/state/authorization** or equivalent before serving when required by policy.
3. Emit **versioned invalidation events**, without raw payloads.
4. Cache keys scope accurately by **tenant, record, scope/purpose, and version**, avoiding cross-tenant reuse.
5. Define valid **staleness/SLOs** per data type rather than one TTL for everything.
6. Redis snapshots/persistent caches are also **copies** needing lifecycles.
7. Upon purge, delete/invalidate keys and reconcile evidence.
8. Include negative tests for **delayed, duplicate, and out-of-order events, and cache restores**.

### 14.2. TTL Does Not Guarantee Timely Stop-Serving

A cache with a 24-hour TTL can still serve data for 24 hours after deletion, violating a policy requiring immediate stop-serving. Where requirements are strict, use **state-aware reads or synchronous gates** instead of waiting on TTL alone.

### 14.3. Do Not Treat Soft Delete as Cache Data Minimization

If a cache holds a full customer profile while the UI hides deleted rows, risk persists if the cache is accessed. Cache only a **minimal field set** from the start, with encryption/IAM matching classification.

## 15. Search Indexes, CDNs, Browser Caches, and Display Data

A soft-deleted record usually must **disappear from search results, autocomplete, previews, recommendations, and CDN-served content**, not only from primary DB SELECTs.

| System | Points to Handle |
| --- | --- |
| Search index | Remove/restrict documents, snippets, and autocomplete |
| Vector index | Delete/invalidate chunk embeddings and metadata linked to asset |
| CDN | Invalidate caches/keys, limit signed URLs, review edge copies |
| Browser cache | Cache headers, session-scoped storage, offline TTL |
| Mobile local DB | Revocation sync, app policy, and offline copies |
| Analytics materialized view | Stop outputting out-of-purpose data; rebuild safeguards |
| API gateway response cache | Invalidation and tenant/authorization scoping |
| Recommendation store | Stop using deleted items for recommendations or inference |
| Object preview service | Thumbnails/OCR text/preview files have separate lifecycles |
| BI report export | Files issued to partners require scoped handling |

### 15.1. "Removed from Search" Is Not Yet "Removed from Storage"

An index may **hide documents at query time** while raw text/segments still exist and source objects/backups remain. Recording **search invisible** is a step in soft delete, not a data erasure certificate.

### 15.2. Browser Offline and External Copies Are Hard to Recall

If a user downloaded a file before soft delete, the server cannot guarantee erasing every byte on that device. Managed channels can receive revocations/syncs/purges; external partners require **requests, agreements, and evidence**, reporting what remains unverified.

## 16. File/Object Storage and Versioned Soft Delete

An application may soft-delete a **metadata row** referencing a PDF/image while the original object stays in the bucket. Object storage systems may also have **delete markers, object versions, and retention locks** with provider-specific semantics. Distinguish **the application hiding a file** from **storage handling all versions**.

### 16.1. Identity Document Image Example

- File metadata transitions to **SOFT_DELETED**.
- Preview/download APIs deny ordinary access.
- Previously valid signed URLs may remain accessible until expiry depending on actual enforcement; evaluate revocation and endpoint controls.
- OCR transcripts, thumbnails, CDN, search, and AI chunks must be restricted/signaled.
- Object versions/noncurrent versions may still be backed up.
- A disposition scheduler decides to **purge versions lacking retention grounds**, checking holds and key dependencies.

### 16.2. Object Delete Markers Do Not Necessarily Delete Versions

In a versioned bucket, a `DELETE` operation may **create a delete marker** without immediately deleting noncurrent versions. Never use an API name as proof of complete deletion. Always verify **object keys, version IDs, replicas, storage tiers, policies, and backups** per your platform's semantics.

### 16.3. Do Not Expose Objects via Direct URLs

A signed URL or public object link may continue working even after the metadata row is soft-deleted. Limit **TTL, method, object scope, IAM, and access paths**, and consider an authorization-checking gateway when immediate revocation is needed. **An expired URL does not mean the object's retention expired.**

## 17. Referential Integrity and Cascading Soft Delete

Parent/child relationships can become inconsistent when a parent is soft-deleted while children stay ACTIVE—especially in models like account → addresses → orders, or ticket → attachments → OCR transcripts.

### 17.1. Options

| Relationship | Rule to Consider |
| --- | --- |
| Account → saved address | Addresses may stop being used when account closes |
| Account → financial invoice | Invoices may need retention under separate obligations |
| Ticket → attachments | Files may need retention for disputes/holds |
| Evidence file → OCR/thumbnail | Derived data follows source and purpose |
| Product → active orders | Cannot delete order history just because a product was discontinued |
| User → comments | Anonymize/unlink or retain per moderation/legal obligations |
| Shipment → event log | Minimal historical status may be kept; raw contact unnecessary |
| Customer → analytics aggregate | Aggregates may stay valid if non-identifiable |

### 17.2. Cascading Does Not Always Mean Deleting Children

A database **ON DELETE CASCADE** only fires on a hard `DELETE` of the parent; soft delete is an `UPDATE` and does not trigger it automatically. Even if triggered manually, **mandatory invoices must not be deleted** just because the subject's account was soft-deleted. Determine **purpose/retention per record class**, then specify individual actions.

### 17.3. Risk of Zombie Children

Children remain served by direct ID even though the parent was deleted. For example, an account is soft-deleted but an attachment API still returns images. Negative tests must check **parent lifecycle state** or authorization conditions, not only the child's `deleted_at`.

## 18. Retention, Legal Holds, and Data Erasure Rights

**Soft delete is often the first step in a disposition lifecycle**, whereas physical deletion, valid retention, or stop-use must stem from **record class, purpose, retention trigger, legal hold, and applicable obligations**. Do not assign a fixed duration across all people or infer it from labels.

### 18.1. Elements of a Retention Rule

| Attribute | Meaning |
| --- | --- |
| record_class | Record type: draft, contact, invoice, identity evidence... |
| purpose | Why data is retained in soft-deleted state |
| anchor | Event such as ticket closed, delivery completed, or request accepted |
| restore_window | If applicable, window during which user can validly request restoration |
| purge_eligible_at | When purge is evaluated—not auto-delete bypassing holds |
| hold/obligation | Scoped retention obligation and decision-maker |
| disposition_action | Delete, justified archive, verified aggregate, or review |
| copy_scope | Source, replicas, caches, indexes, exports, backups, vendors |
| policy_version | Which rule applied at decision time |
| reviewer/owner | Who is accountable and verifies |

### 18.2. Legal Hold Does Not Grant Permission to Reuse Data

A soft-deleted record under a legal hold may need **scoped preservation** without being served in normal applications. A hold applies only to assets/fields/versions within its authority; it does not keep an entire tenant indefinitely. Upon hold release, **recalculate disposition from current policy** rather than automatically restoring to ACTIVE.

### 18.3. Right to Erasure Cannot Be Modeled by One UI Label

Depending on laws, contracts, and circumstances, deletion requests may carry exceptions/conditions. **Privacy/Legal/Records** determine handling per case; engineering must execute **the exact decision, halt improper processing, and report progress truthfully**. Do not reply "deleted" when the system only set `deleted_at` while retaining/continuing to process raw PII without basis.

### 18.4. Do Not Use One Location's Retention to Infer All Others

Audit metadata, backups, event logs, partner exports, and source records can have different **purposes/anchors**. Each copy must define what happens when the source is soft-deleted and may restrict use before physical purge becomes due.

## 19. Purge Scheduler and Transitioning from Soft Delete to Hard Disposition

A **purge scheduler** should proactively locate due records, verify conditions, handle copies, and record evidence. Do not run a simple sweeping job `DELETE FROM table WHERE deleted_at < now() - N` for all data types, because **retention anchors, holds, dependencies, versions, and permissions** may differ.

### 19.1. Recommended Workflow

1. **Select candidates** from a registry by record class and disposition policy; not solely by `deleted_at`.
2. **Resolve current classification, retention, purpose, and holds** from authoritative sources.
3. **Verify authority and snapshot consistency**: do not delete records being validly restored or updated.
4. **Mark PURGE_PENDING**, halt data serving to normal readers, and block out-of-scope new copies.
5. **Purge primary payload** in appropriate transactions/batches; keep minimal lifecycle metadata if needed.
6. **Publish deletion event/tombstone** with safe refs and state version; ensure retries/idempotency.
7. **Purge or expire downstream**: caches, indexes, vectors, previews, exports, staging, and consumer stores.
8. **Handle backup/DR** per lifecycle/restore safeguards without pretending to instantly erase all immutable backups.
9. **Reconcile acks and readbacks** from authoritative systems.
10. **Report disposition state and residual copies** within scope, with owners for exceptions.
11. **Monitor backlogs, stale jobs, DLQs, and retries**; never leave records in PURGE_PENDING indefinitely.

### 19.2. Why Are `state_version` and Fencing Needed?

If a worker fetches purge candidates and stalls, a valid restore request in the meantime could return a record to ACTIVE. The stale worker **must not purge the newly restored version**. Check **expected `state_version` / lifecycle epoch** immediately before deletion; on mismatch, abort and re-evaluate.

### 19.3. Batch Purge Execution

Batches should have **bounded sizes, rate limits, checkpoints, idempotency, transaction isolation, and retry policies**. If large deletes cause lock contention or replication impact, schedule and throttle throughput, but **do not silently extend retention** without an owner/exception. Time-sensitive data should be prioritized by risk and obligation.

### 19.4. Do Not Delete the Safe Ledger Too Early

A minimized ledger/tombstone may need to survive long enough to prevent **backup restores, event replays, and ETL backfills** from resurrecting records. Ledger retention must have a **valid purpose/retention**, store no raw PII, and not be kept indefinitely merely for architectural convenience.

## 20. Hard Delete in Databases: What Is Actually Removed?

A `DELETE` statement removes rows from the database's logical dataset per DBMS semantics; removal of physical bytes from data files, WAL, replicas, snapshots, SSDs/volumes, and backups **does not necessarily happen immediately**. Separate two questions:

- **Access:** can the row still be retrieved via normal queries/APIs?
- **Physical disposition:** how, within what scope, and when were physical copies and traces handled?

### 20.1. MVCC and Old Data

Some databases use **Multi-Version Concurrency Control (MVCC)**: old versions may persist physically until vacuum/compaction/garbage collection processes them. Never interpret "SQL DELETE succeeded" as a forensic erasure guarantee across all media.

### 20.2. WAL, CDC, and Replication

Before/after deletion states may be recorded in **write-ahead logs, binlogs, change-data-capture, audits, or replication streams**; these have their own retention and IAM. If CDC previously emitted raw PII, deleting the row does not erase already-emitted events.

### 20.3. Object Storage and Physical Tombstones

In object/version stores, a DELETE operation might only create a marker or delete one specific version. **Never choose "delete bucket" or broad key deletion** as a solution if valid data, backups, or holds remain. Execute disposition per **object/version inventory, permissions, and policy**.

### 20.4. Valid Assurances Must Rest on the Right Layer

Storage encryption/crypto-erasure/secure deletion can mitigate physical risks under strict conditions. Reports should state specifically **primary record no longer queryable, object versions purged where feasible, backup aging schedule, key dependencies, and downstream status** rather than making a blanket statement "no bytes remain on disk."

## 21. Backups, Snapshots, and Restores After Soft Delete

Backups are **recovery copies**; they may contain rows from before soft-delete or before purge. Backups may be immutable, with different retention than primary and separate key versions.

| Situation | Risk | Control |
| --- | --- | --- |
| Restore snapshot predating delete | Deleted record resurrects | Reapply deletion ledger before opening service |
| Restore predating label upgrade | Access evaluated under old label | Reapply current labels and policies |
| Backup contains only primary DB | Caches/indexes may rebuild from old source | Rebuild guards and new deletion replay |
| Old key version destroyed | Unable to restore retained records | Key dependency mapping and restore drills |
| Backup still holds raw PII | Primary soft delete does not cover backup | Backup retention policy, encryption, IAM |
| Backup restored to staging | Raw sensitive dataset copied to weaker tier | DR environment controls and cleanup |
| Snapshot has `deleted_at` NULL | Record treated as ACTIVE despite prod purge | Restore reconciliation and serving gate |
| Retention lock/immutability | Cannot delete individual records immediately | Time-bound protection, expiry, residual declaration |

### 21.1. Safe Restore Sequence

1. Restore into an **isolated zone**, without connecting directly to serving traffic.
2. Verify **restore permissions and key versions** per the approved DR plan.
3. Sync the **current deletion/hold/correction/classification ledger** from an authoritative source.
4. Replay/update **soft-deleted and hard-purged states**, preventing restoration of disposed data.
5. Evaluate indexes, caches, object references, and materialized views.
6. Verify **current authorization**—do not re-grant old privileges just because the snapshot held them.
7. Only after **verification** allow traffic/workloads onto the restored instance.
8. Record **restore drill outcomes**, gaps, and residual copies.

### 21.2. Backups Do Not Justify Indefinite Retention

A backup legitimately kept for recovery must still have a **retention policy, owner, encryption, access limitations, and key lifecycle**. If erasure obligations apply, design fulfillment compliant with applicable rules, such as **restricting use, reapplying deletions upon restore, and expiring backups on schedule**. Never claim backups were deleted if not executed or verified.

### 21.3. RPO/RTO Differ from Retention

**Recovery Point Objective** and **Recovery Time Objective** define recovery targets, not durations for keeping raw personal data. Hourly backups do not imply keeping every backup long-term.

## 22. Crypto-Erasure: When Is It Part of Disposition?

**Cryptographic erasure** can render ciphertext undecryptable when the essential key is securely destroyed under the designed model. However, soft delete **does not automatically imply** crypto-erasure, and improper key destruction can destroy valid data.

### 22.1. Mandatory Questions

- Which **specific record/domain** uses the DEK/key, and is it mixed with data that must be retained?
- Do **plaintext** copies exist in logs, caches, exports, screenshots, or AI providers?
- What **wrapped DEK copies, old KEK versions, backup key material, or imported keys** exist?
- Does the key provider report **disabled, scheduled-for-deletion, or destroyed**? Are semantics verified?
- Are there active **holds, legal obligations, or recovery dependencies**?
- Will destroying the key cause **loss of another tenant's data**?
- Are there **approved destruction workflows, evidence, and documented rollback limitations**?

### 22.2. Counterexample

A shared KEK protects all 50,000 profiles; a user requests deletion of one record. Destroying the KEK renders **50,000 records undecryptable**, while a previously exported external CSV still holds the user's raw record. This is **not properly scoped erasure**.

### 22.3. Key Rotation Is Not Disposition

Rotation can generate new key material for new data; old copies still use prior versions. Rewrapping moves a DEK to another KEK without deleting raw payloads. **Never report "safely deleted because keys rotated"** unless the entire key/ciphertext/plaintext lineage has been verified against the real architecture.

## 23. Event Replay, Backfill, and Preventing Data "Resurrection"

A record soft-deleted and then hard-purged can be recreated via **consumer replay, ETL backfill, restored archives, delayed events, retry workers, or offline sync**. This is a core deletion risk in distributed systems.

### 23.1. Out-of-Order Example

1. Consumer receives `CustomerCreated v1` and saves the record.
2. Source emits `CustomerSoftDeleted v5`; consumer hides/deletes per policy.
3. An old import job replays `CustomerCreated v1`.
4. If the consumer accepts old events unconditionally, the record becomes **ACTIVE again**.

### 23.2. Version-Aware Tombstones

A tombstone metadata record may store **asset safe ref, tenant, latest deletion `state_version`, event timestamp, lifecycle epoch, and policy reference**. Consumers reject or ignore events with lower/invalid versions. In complex event-ordering architectures, **source authority lookups, fencing tokens, or per-aggregate monotonic sequences** may be required instead of trusting client timestamps.

### 23.3. Tombstone Retention Must Consider Replay Horizons

If the system allows replaying data from years back while tombstones are kept only for hours, resurrection risk rises. Tombstone/deletion ledger retention must **align with permitted replay/restore horizons, data minimization, and deletion obligations**, with alternative controls if long retention is infeasible.

### 23.4. Consumers Must Confirm Outcomes, Not Just Receipt

A broker ACK means the consumer **received/committed the message** per broker semantics; it does not prove **the search index purged, exports were revoked, or providers handled the request**. **Application-level outcomes/evidence** and reconciliation are needed, separating network success from data disposition.

## 24. AI/RAG, Search, Vector Stores, and Derived Data

A soft-deleted profile may still exist as **OCR text, embeddings, chunks, prompt context, generated summaries, meeting transcripts, model feedback, or evaluation sets**. AI-enabled applications must therefore maintain **source-to-derived lineage and accountable owners**.

### 24.1. Action Points

| Derived Asset | What Is Needed After Soft Delete? |
| --- | --- |
| OCR transcript | Restrict retrieval; purge/retention per policy and source |
| Vector chunks | Delete/invalidate per document/tenant version; check retrieval |
| Embedding metadata | Remove out-of-scope raw identifiers; purge/correction |
| AI prompt cache | Retention/recipient policy; stop reusing |
| Conversation memory | Stop use per scope; dispose when appropriate |
| Tool output | Keep raw soft-deleted payloads out of logs and tool traces |
| Search snippets | Delete/hide snippets, autocomplete, and cached results |
| Summarized report | Reassess identifiability, purpose, and retention |
| Training/evaluation dataset | Separate purpose and obligations; do not retain by default |
| Third-party AI provider | Contract, data use, deletion request, and evidence limitations |

### 24.2. Retrieval Must Filter Before the Model

Do not pass soft-deleted chunks into the model and ask it "not to display them." **Authorization, lifecycle state, and classification** must be enforced **before data enters context**. Model instructions do not replace retrieval ACLs or data deletion.

### 24.3. Residual Memory or Derived Artifacts Remain Possible

Do not claim you can "erase knowledge" from a trained model simply by deleting a chunk in a vector DB. Separately evaluate **provider/training use, fine-tune artifacts, and processing rights**, stating technical and contractual limitations truthfully.

## 25. Partners, SaaS, and External Copies

When data has been exported to **delivery partners, payment processors, analytics, support SaaS, AI providers, or external file shares**, soft-deleting in the primary DB cannot automatically recall those copies.

### 25.1. Action Sequence That May Be Needed

1. Identify **recipient, tenant/account, purpose, dataset/fields, and contract**.
2. Halt **new exports** of soft-deleted assets.
3. Issue **update/stop-processing/deletion requests** per contract and approved policy.
4. Distinguish **acknowledgment of receipt** from **confirmation of execution**.
5. Record statuses **SENT, ACKNOWLEDGED, CONFIRMED, REJECTED, UNKNOWN** with safe references.
6. For recipients with independent retention obligations, evaluate scope/retention per authority rather than demanding unlawful destruction.
7. Assess recipient **backups/derived copies** where contracts permit.
8. Escalate overdue or unverifiable requests, logging residual risk.
9. Do not re-export originals via retries during deletion handling.

### 25.2. Notification Does Not Prove Recipient Deletion

An HTTP 200 from a webhook or an email saying "received" **is not evidence that all copies were deleted**. Status reporting must rest on **specific acknowledgment types**, scope, and timestamps.

### 25.3. Do Not Create New Copies to Prove Deletion

Evidence records should use **safe asset refs, policy refs, recipient statuses, and audit metadata**, without emailing raw PII to ask a partner "do you still have this data?" unless necessary.

## 26. Observability, Audit Logs, and Deletion Data Minimization

Deletion workflows need sufficient evidence to coordinate retries, incidents, and data rights, but must not become a **second raw PII repository**.

| Event | What to Record | What to Avoid by Default |
| --- | --- | --- |
| Deletion request | Request safe ref, actor role/ref, time, scope | Full user document, address |
| Policy decision | Rule/version, record class, status, reason code | Raw body or matched text |
| Soft delete commit | Asset safe ref, new state version, timestamp | Full before/after record |
| Outbox delivery | Event ID, subscriber, transport status | Customer payload |
| Downstream purge | Copy ref, action, observed outcome | PII copy in logs |
| Hold applied/released | Hold ref, authority, scope, dates | Case details in general telemetry |
| Restore request | Actor/purpose/ref, decision, version | Raw restored content |
| Backup reconciliation | Snapshot ref, policy version, verification | Production PII screenshots |
| Partner deletion | Recipient ref and justified status | Raw personal data sent in alerts |
| Deletion verified | Scope, evidence refs, residual declaration | 100% claim when copies are unknown |

### 26.1. The Deletion Ledger Also Has Retention

Tombstones, operation logs, and audit metadata containing **linkages to an individual** must still have appropriate purpose, access, and retention limits. **Opaque references or minimized data** can be used, but never assume hashes/opaque IDs make them fully anonymous.

### 26.2. Do Not Delete Mandatory Audits Just for Simplicity

In some use cases, **minimal evidence of receiving/processing requests or transaction records** must be kept for valid periods. Distinguish **deletion target payloads** from **audit metadata with its own purpose**, rather than keeping full raw payloads just because it is labeled "audit."

## 27. Policy-as-Code: Soft Delete Rules by Record Class

The YAML below is a **hypothetical internal sample**, not official syntax for any database, cloud/KMS, or specific law. References named "approved/reviewed" must be genuinely verified prior to operation.

~~~yaml
policy_id: classification-soft-delete-policy-v3
version: 3
state: APPROVED_POLICY
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Data deletion
topic: Soft delete

registries:
  asset_inventory_ref: trusted-data-catalog
  classification_ref: verified-effective-labels
  purpose_ref: approved-processing-purposes
  record_retention_ref: reviewed-record-class-retention
  legal_hold_ref: authorized-scoped-holds
  recipient_ref: approved-processor-and-copy-registry

defaults:
  no_verified_label: RESTRICT_AND_REVIEW
  no_approved_purpose: DENY_RESTORE_AND_NORMAL_USE
  no_record_relationship: DENY
  client_claimed_deleted_state: IGNORE
  unresolved_hold: NO_PURGE_UNTIL_REVIEW
  policy_engine_unavailable: FAIL_SAFE_NO_UNAUTHORIZED_RESTORE
  unknown_downstream_copy: REPORT_PENDING_NOT_COMPLETE

states:
  - ACTIVE
  - SOFT_DELETED
  - RESTORE_REVIEW
  - PRESERVATION_HOLD
  - PURGE_PENDING
  - SOURCE_PURGED
  - DOWNSTREAM_PENDING
  - DISPOSED_VERIFIED
  - RESIDUAL_COPY_DECLARED

controls:
  - id: DEFAULT_READ_EXCLUSION
    for_states:
      - SOFT_DELETED
      - RESTORE_REVIEW
      - PRESERVATION_HOLD
      - PURGE_PENDING
    require:
      - backend_record_state_filter
      - object_and_tenant_authorization
      - cache_index_invalidation
      - derived_retrieval_scope

  - id: DELETION_AUTHORIZATION
    action: soft_delete
    require:
      - authenticated_actor
      - authorized_tenant_and_record_relationship
      - approved_action_purpose
      - expected_state_version
      - safe_audit_reference

  - id: RESTORE_AUTHORIZATION
    action: restore
    require:
      - independent_restore_permission
      - current_purpose_and_relationship
      - restore_window_eligibility
      - effective_label_and_access_policy
      - uniqueness_and_dependency_checks
      - no_incompatible_erasure_or_hold

  - id: PURGE_ELIGIBILITY
    action: hard_purge
    require:
      - authoritative_record_class_retention
      - business_event_anchor
      - legal_hold_resolution
      - expected_state_version
      - downstream_disposition_plan

record_classes:
  - id: user.saved_address
    label_categories:
      - CONFIDENTIAL
      - personal_contact
      - delivery_address
    soft_delete:
      stop_normal_reads_immediately: true
      prohibit_new_business_use: true
      restore_rule_ref: approved-user-address-recovery-window
      purge_rule_ref: address-disposition-after-business-need
    downstream:
      - recipient_contact_cache
      - address_search_index
      - shipping_reference_views
      - backups_and_restore_ledger

  - id: support.identity_evidence
    label_categories:
      - RESTRICTED
      - identity_document
    soft_delete:
      stop_normal_reads_immediately: true
      key_domain_ref: approved-restricted-evidence-domain
      restore_requires_review: true
      purge_rule_ref: restricted-evidence-record-rule
    downstream:
      - document_object_versions
      - ocr_and_thumbnails
      - case_search
      - vector_retrieval
      - approved_backup_copies

  - id: financial.invoice
    label_categories:
      - CONFIDENTIAL
      - financial_record
    soft_delete:
      allow_user_hide: true
      preserve_required_accounting_record_by_separate_rule: true
      do_not_infer_erasure_from_ui_state: true
      purge_rule_ref: finance-records-authoritative-retention

  - id: service.credential
    label_categories:
      - RESTRICTED
      - authentication_secret
    soft_delete:
      require_immediate_credential_revocation_when_compromised: true
      secret_manager_workflow_required: true
      raw_secret_in_log: prohibited
      ordinary_restore: prohibited

events:
  type: AssetLifecycleChanged
  minimal_fields:
    - asset_safe_ref
    - tenant_safe_ref
    - state_version
    - lifecycle_epoch
    - operation_ref
    - action
    - effective_at
    - policy_version
  raw_payload_in_event: prohibited
  idempotency_required: true
  reject_stale_state_version: true
  deletion_guard_applies_to_replay_and_backfill: true

downstream:
  require_inventory_and_owner: true
  destinations:
    - cache_and_materialized_view
    - search_index
    - vector_index_and_ai_memory
    - object_versions_and_previews
    - broker_dlq_and_cdc
    - analytic_exports
    - processors_and_partners
    - backup_and_dr
  acknowledgment_not_equal_disposition_verified: true
  reconciliation_required: true

evidence:
  allowed:
    - safe_asset_and_operation_refs
    - state_and_version
    - effective_label_version
    - policy_and_retention_rule_refs
    - downstream_status
    - verification_method_and_time
    - scoped_residual_copy_reason
  prohibited:
    - raw_personal_contact
    - plaintext_credential
    - full_document
    - raw_ai_prompt
    - unredacted_deleted_payload

review_triggers:
  - changed_record_class_or_data_category
  - classification_or_purpose_update
  - retention_or_hold_change
  - added_cache_index_ai_or_export_copy
  - changed_restore_window_or_access_policy
  - new_provider_or_backup_region
  - deletion_incident_or_replay_resurrection
  - policy_or_evidence_expiry
~~~

### 27.1. Policy YAML Alone Does Not Guarantee Deletion

A rule `stop_normal_reads_immediately: true` only expresses intent. **Application PEPs, database/query filters, event outboxes, index/cache consumers, backup safeguards, and verification** are required. If a `GET` still returns soft-deleted rows in practice, the policy is unenforced.

### 27.2. Do Not Use Labels to Set Arbitrary Deletion Days

Fields like `restore_rule_ref`/`purge_rule_ref` must resolve to an authoritatively approved retention registry. Never invent fixed day counts for RESTRICTED or CONFIDENTIAL without basis in record class and obligations.

## 28. Additional Schema: Audit Metadata and Partial Uniqueness

The PostgreSQL-like example below illustrates **uniqueness on ACTIVE records** and a minimal operation status table. Do not use as an unreviewed production migration.

~~~sql
-- Example table with tenant, business handle, and lifecycle.
CREATE TABLE document_drafts (
  tenant_ref         TEXT NOT NULL,
  draft_ref          TEXT NOT NULL,
  owner_ref          TEXT NOT NULL,
  public_slug        TEXT NOT NULL,
  state              TEXT NOT NULL DEFAULT 'ACTIVE',
  state_version      BIGINT NOT NULL DEFAULT 1,
  deleted_at         TIMESTAMPTZ NULL,
  retention_rule_ref TEXT NOT NULL,
  label_version      TEXT NOT NULL,
  PRIMARY KEY (tenant_ref, draft_ref),
  CHECK ((state = 'ACTIVE' AND deleted_at IS NULL)
      OR (state <> 'ACTIVE' AND deleted_at IS NOT NULL))
);

-- Allows reusing slug after soft delete if business rules PERMIT.
CREATE UNIQUE INDEX uniq_active_draft_slug
ON document_drafts (tenant_ref, public_slug)
WHERE deleted_at IS NULL;

-- Soft delete with optimistic locking, tenant scope, and state.
UPDATE document_drafts
SET state = 'SOFT_DELETED',
    deleted_at = CURRENT_TIMESTAMP,
    state_version = state_version + 1
WHERE tenant_ref = :authorized_tenant_ref
  AND draft_ref = :authorized_draft_ref
  AND state = 'ACTIVE'
  AND state_version = :expected_version
RETURNING draft_ref, state_version, deleted_at;

-- Rule-based restore: must still run app authorization,
-- restore eligibility, hold, and conflict checks before transaction.
UPDATE document_drafts
SET state = 'ACTIVE',
    deleted_at = NULL,
    state_version = state_version + 1
WHERE tenant_ref = :authorized_tenant_ref
  AND draft_ref = :authorized_draft_ref
  AND state = 'SOFT_DELETED'
  AND state_version = :expected_version
RETURNING draft_ref, state_version;

-- Ledger contains no raw document copies.
CREATE TABLE lifecycle_operations (
  operation_ref    TEXT PRIMARY KEY,
  tenant_ref       TEXT NOT NULL,
  asset_safe_ref   TEXT NOT NULL,
  lifecycle_epoch  BIGINT NOT NULL,
  operation_type   TEXT NOT NULL,
  policy_version   TEXT NOT NULL,
  status           TEXT NOT NULL,
  requested_at     TIMESTAMPTZ NOT NULL,
  updated_at       TIMESTAMPTZ NOT NULL
);
~~~

### 28.1. Restore UPDATE Can Fail on Unique Constraint

If a new draft claims the freed slug while the old draft is SOFT_DELETED, the restore statement is blocked by the **partial unique index**. The application must return **RESTORE_CONFLICT/REVIEW** and an approved resolution path; do not delete the ACTIVE draft or drop the unique constraint unconditionally.

### 28.2. Do Not Let Application Raw SQL Bypass Filters

Even if default repositories always filter state, direct SQL, admin reports, and other ORM scopes may not. Enforce **tenant scope and lifecycle filters in every data path or verified policy**, plus negative tests. On supporting DBMSs, row-level security can supplement, though not replace, purpose checks.

### 28.3. Why Do Retention Rules Have No Hardcoded Duration?

To avoid embedding wrong legal timeframes into code. Rule IDs resolve from a **record-class retention registry** and must check **anchors/holds** at disposition time. Durations may change by jurisdiction/contract/record type in practice.

## 29. Pseudocode: Soft Delete Request with Authorization and Idempotency

The following is **illustrative Python-like pseudocode** with abstract services performing no real data access. Production requires transaction isolation, input validation, rate controls, event versioning, retry semantics, and clear audit privacy.

~~~python
def request_soft_delete(actor, asset_ref, task_ref, request_ref, services):
    identity = services.identity.require_authenticated(actor)
    record = services.catalog.current_record(asset_ref)

    # Do not disclose existence of records outside authorization.
    if record is None or not services.authz.can_delete(
        identity, record, task_ref
    ):
        return {"status": "NOT_AVAILABLE"}

    policy = services.lifecycle.active_rule(
        record.record_class,
        services.classification.verified_label(record),
        action="soft_delete",
    )
    if policy is None:
        return {"status": "REVIEW_REQUIRED", "reason": "missing_policy"}

    # Current purpose/hold/obligations are decision inputs.
    decision = services.lifecycle.evaluate_delete(
        record, identity, policy, current_hold_registry=True
    )
    if not decision.may_mark_deleted:
        services.audit.metadata_only("delete_denied", record.safe_ref)
        return {"status": "REVIEW_REQUIRED", "reason": decision.safe_code}

    # Deduplicate by tenant + asset + action + operation ref.
    existing = services.operations.find_idempotent(
        tenant=record.tenant_ref,
        asset=record.safe_ref,
        action="soft_delete",
        operation_ref=request_ref,
    )
    if existing is not None:
        return services.responses.safe_operation_status(existing)

    # Keep row state + minimal outbox event in the same transaction.
    with services.db.transaction() as tx:
        updated = services.repository.compare_and_set_state(
            tx=tx,
            asset=record.safe_ref,
            expected_version=record.state_version,
            from_state="ACTIVE",
            to_state="SOFT_DELETED",
            actor_ref=identity.safe_ref,
            policy_version=policy.version,
        )
        if not updated:
            return {"status": "CONFLICT_OR_ALREADY_DELETED"}

        operation = services.operations.record_metadata_only(
            tx=tx,
            asset_ref=record.safe_ref,
            request_ref=request_ref,
            new_state_version=record.state_version + 1,
            status="SOFT_DELETED",
        )
        services.outbox.append_minimal_lifecycle_event(
            tx=tx,
            event_type="AssetLifecycleChanged",
            asset_safe_ref=record.safe_ref,
            tenant_ref=record.tenant_ref,
            state_version=record.state_version + 1,
            lifecycle_epoch=record.lifecycle_epoch,
            operation_ref=operation.safe_ref,
        )

    # Consumers will invalidate copies; do not auto-mark purge complete.
    services.audit.metadata_only("soft_delete_committed", operation.safe_ref)
    return {
        "status": "SOFT_DELETED",
        "operation_ref": operation.safe_ref,
        "downstream_state": "PENDING",
    }
~~~

### 29.1. What the Pseudocode Does Not Solve Automatically

- Database transactions/operation IDs can race; require **unique constraints, isolation, idempotent receivers**.
- If outbox/operations and source live in **different databases**, use consistent architecture or reconciliation.
- Soft delete may be allowed under a hold while **physical purge is prohibited**; rules vary by record class.
- On repeated DELETE requests, do not extend undo windows or emit duplicate events.
- Audits must avoid serializing entire records/decisions that could contain raw PII.
- `SOFT_DELETED` status does not prove **caches/indexes/recipients** stopped serving.
- Must handle **concurrent updates and restores**, stale operations, and external recipients.

## 30. Pseudocode: Restore Checking Purpose, Rights, and Conflicts

~~~python
def restore_soft_deleted(actor, asset_ref, task_ref, services):
    identity = services.identity.require_authenticated(actor)
    record = services.catalog.load_restricted_lifecycle_view(asset_ref)

    if record is None or record.state != "SOFT_DELETED":
        return {"status": "NOT_RESTORABLE"}

    policy = services.lifecycle.active_rule(
        record.record_class,
        services.classification.verified_label(record),
        action="restore",
    )
    if policy is None or not services.authz.can_restore(
        identity, record, task_ref, current_relationship=True
    ):
        return {"status": "NOT_RESTORABLE"}

    if not services.lifecycle.within_approved_restore_window(record, policy):
        return {"status": "NOT_RESTORABLE"}
    if services.holds.prohibits_restore_or_new_use(record):
        return {"status": "REVIEW_REQUIRED", "reason": "preservation"}
    if services.erasure.already_requires_irreversible_disposition(record):
        return {"status": "NOT_RESTORABLE"}

    if not services.uniqueness.no_conflict_on_restore(record):
        return {"status": "RESTORE_CONFLICT"}

    with services.db.transaction() as tx:
        updated = services.repository.compare_and_set_state(
            tx=tx,
            asset=record.safe_ref,
            expected_version=record.state_version,
            from_state="SOFT_DELETED",
            to_state="ACTIVE",
            clear_deleted_marker=True,
        )
        if not updated:
            return {"status": "CONFLICT"}

        services.outbox.append_minimal_lifecycle_event(
            tx=tx,
            event_type="AssetLifecycleChanged",
            asset_safe_ref=record.safe_ref,
            tenant_ref=record.tenant_ref,
            state_version=record.state_version + 1,
            lifecycle_epoch=record.lifecycle_epoch + 1,
            action="RESTORED",
        )

    # Re-index under current permissions/labels, not stale copies.
    services.reconciliation.schedule_approved_rebuild(record.safe_ref)
    return {"status": "RESTORED_PENDING_RECONCILIATION"}
~~~

### 30.1. Do Not Restore by Editing `deleted_at` from Admin Console

Running `UPDATE deleted_at=NULL` ignores **current purpose, retention/erasure, uniqueness, grants, record ownership, child dependencies, and downstream**. Restoration requires a workflow and audit, returning content only after current protective obligations are applied.

### 30.2. Restore Does Not Mean Re-Publishing Old Public Content

If a once-public post was deleted, restore may place it into **draft/restricted review**, not automatically publish it to the web. If customer data was deleted under a valid request, restore may be prohibited even if a physical copy remains.

## 31. Pseudocode: Purge with Holds, Fencing, and Reconciliation

~~~python
def process_purge_candidate(candidate_ref, worker, services):
    candidate = services.lifecycle.load_current_candidate(candidate_ref)
    if candidate is None or candidate.state != "SOFT_DELETED":
        return "SKIP_NOT_ELIGIBLE"

    retention = services.retention.current_rule_and_anchor(candidate)
    hold = services.holds.current_scoped_hold(candidate)
    if retention is None or hold.is_active_or_unknown:
        return "REVIEW_HOLD_OR_POLICY"

    if not services.retention.disposition_due(candidate, retention):
        return "SKIP_NOT_DUE"

    expected_version = candidate.state_version
    if not services.authz.lifecycle_worker_can_purge(worker, candidate):
        return "DENY"

    with services.db.transaction() as tx:
        locked = services.repository.acquire_versioned_purge_fence(
            tx=tx,
            asset=candidate.safe_ref,
            expected_state="SOFT_DELETED",
            expected_version=expected_version,
        )
        if not locked:
            return "RETRY_REEVALUATE"

        # A recheck avoids deleting an asset just placed on hold or restored.
        if services.holds.current_scoped_hold(candidate).is_active_or_unknown:
            return "REVIEW_HOLD"

        services.repository.purge_payload_or_apply_approved_disposition(
            tx=tx, candidate=candidate, rule=retention
        )
        op = services.ledger.record_minimal_purge_event(
            tx=tx,
            asset_ref=candidate.safe_ref,
            last_state_version=expected_version,
            lifecycle_epoch=candidate.lifecycle_epoch,
            outcome="SOURCE_PURGED",
        )
        services.outbox.append_minimal_lifecycle_event(
            tx=tx,
            event_type="AssetLifecycleChanged",
            asset_safe_ref=candidate.safe_ref,
            tenant_ref=candidate.tenant_ref,
            action="PURGED",
            lifecycle_epoch=candidate.lifecycle_epoch + 1,
            operation_ref=op.safe_ref,
        )

    services.downstream.schedule_purge_from_lineage(op.safe_ref)
    services.audit.metadata_only("source_purge_completed", op.safe_ref)
    return "DOWNSTREAM_PENDING"


def reconcile_purge(operation_ref, services):
    op = services.ledger.load(operation_ref)
    copies = services.lineage.required_copies_at_operation(op)
    outcomes = services.downstream.verified_outcomes(copies, operation_ref)

    if services.verification.all_required_completed(outcomes):
        services.ledger.mark_verified_in_defined_scope(operation_ref)
        return "DISPOSED_VERIFIED"

    services.ledger.record_residual_or_pending(outcomes)
    services.alerts.notify_owner_if_overdue(op, outcomes)
    return "DOWNSTREAM_PENDING"
~~~

### 31.1. Atomicity and External Work

External cloud/vendor deletions cannot be wrapped inside an internal database transaction. Therefore use **transactional state transitions + outbox + idempotent consumers + retries + reconciliation**, accepting **monitored eventual completion** rather than pretending atomic all-or-nothing across the entire internet.

### 31.2. Ledgers and Tombstones Must Live Long Enough

After hard purge, source data is gone to check old events against. Consumers need a governed **safe deletion guard/ledger** to reject improper rebuilds. The ledger must be small, hold no raw PII, and have retention aligned with the **maximum replay/restore horizon**.

### 31.3. Do Not Destroy Data Under Hold

Hold status can change close to purge time; use policy/locking/decision authority to prevent races. If hold status cannot be verified, **do not purge via irreversible destructive means**; report REVIEW instead of guessing "no hold."

## 32. Negative and Positive Tests for Soft Delete

| Test | Scenario | Expected Result |
| --- | --- | --- |
| Wrong-tenant soft delete | Swaps `asset_ref` of tenant B | DENY/not-available, no state change |
| User has view but not delete permission | Read-only role | DENY |
| Client spoofs PUBLIC label | Source is RESTRICTED | Effective label wins |
| Invalid record relationship | Ticket no longer assigned | DENY |
| Repeated DELETE request | Sends same operation ID twice | Idempotent, does not bump version/TTL arbitrarily |
| Concurrent update and DELETE | Stale `state_version` | One action wins, the other conflicts/retries |
| Restore past window | Long soft-deleted record | NOT_RESTORABLE |
| Restore with wrong purpose | Caller no longer has assignment | DENY |
| Restore with hold/erasure conflict | Hold forbids use or erasure irreversible | REVIEW/DENY |
| Restore collides on unique slug | Slug used by new record | RESTORE_CONFLICT |
| Restore brings back old admin grants | Previously revoked permissions | Do not re-grant out-of-policy permissions |
| GET detail omits filter | Non-null `deleted_at` | API returns no raw data |
| List filters, GraphQL does not | Queried via resolver | Negative test FAILS if data returned |
| Stale search index | Document still searchable | Remove/restrict before serving |
| Stale Redis cache | Cache holds raw after delete | Invalidate or state gate blocks |
| Live CDN signed URL | Asset row soft-deleted | Declare exact limits; block/revoke if policy requires |
| Child attachment stays active | Parent soft-deleted | Parent lifecycle guard and domain rule |
| Delayed outbox event | Consumer has not processed | DOWNSTREAM_PENDING, monitor |
| Duplicate delete event | At-least-once broker | Idempotent consumer |
| Old event after delete | Version below tombstone | Do not recreate record |
| ETL replay after purge | Old snapshot rebuilds warehouse | Ledger/replay guard blocks resurrection |
| Stale purge worker | Record restored before batch | Fencing/version check blocks purge |
| Soft-delete row under hold | Hidden from UI but preserved validly | Stop normal use, do not purge against hold |
| Missing hold registry | Cannot verify obligations | REVIEW, no irreversible purge |
| Source purged, index unremoved | Worker reports success | Do not mark DISPOSED_VERIFIED |
| Pre-delete backup restored | Snapshot has ACTIVE row | Reapply deletion ledger |
| Old key destroyed early | Backup still needs old version | Dependency check blocks |
| Versioned object delete marker | Noncurrent version remains | Report residual, do not claim all erased |
| Signed URL expired | Physical object remains | Lifecycle test detects |
| Log raw before/after PII | ORM audit logs | Negative privacy test FAILS |
| DLQ holds full deleted payload | Consumer failure | Data minimization test FAILS |
| AI RAG retrieval after soft delete | Chunk remains in vector DB | Do not pass into model context |
| Partner only ACKs request | Deletion not yet confirmed | Status acknowledged, not verified |
| Stale mobile offline | Device did not sync | Limits/owner, do not claim bytes recalled |
| Soft-delete credential | Token still valid | Test fails; must revoke in right system |
| Soft-delete invoice | Accounting hold still needed | Stop user view, do not delete obligation |
| Unbounded bulk delete | Thousands of out-of-task records | DENY/approval, rate controls |
| Wrong retention anchor | Uses `deleted_at` instead of closing event | Purge rule test FAILS |
| Policy changed after delete | New record-class rule | Re-evaluate disposition and versions |
| Scanner API error | Cannot verify copy | UNKNOWN/PENDING, not PASS |
| Orphan tombstone | Marker kept forever without owner | Retention/audit review |
| Anonymous aggregate after delete | Group too small | Re-identification risk review |

### 32.1. Positive Tests

- Authorized user soft-deletes a draft and **no longer sees it in UI/API/search** under policy conditions.
- Authorized user restores within the allowed window; data returns with exact version, label, and tenant without overwriting new records.
- Financial records with retention obligations **stop appearing normally** while remaining accessible to valid audits.
- Purge completes across source, caches, indexes, and partners in scope; evidence updates properly.
- Backup restore preserves validly retained data and **does not resurrect disposed records**.
- Duplicate/reordered events create no new copies; worker failures retry under control.
- Deletion ledger metadata remains sufficient for proof without exposing raw PII.
- Legitimate business operations are not disrupted beyond approved thresholds.

### 32.2. Synthetic Fixtures

Deletion testing should use **synthetic data**, never copying raw production profiles into test logs/CI artifacts. Create fake records with diverse labels/categories and tenancy, without real credentials. Investigations in production require separate scope/approval and minimal evidence.

## 33. Metrics and Dashboards for Soft Delete

| KPI | How Measured | Notes |
| --- | --- | --- |
| **Time to stop serving** | From delete commit until read paths stop returning record | Differs from physical purge |
| **Soft-delete policy coverage** | Record classes with delete/restore/purge rules / classes needing them | Declared rules do not prove enforcement |
| **Normal-read exclusion** | API/search paths passing tests / inventoried paths | Watch for missing shadow paths |
| **Downstream invalidation latency** | From soft-delete event until caches/indexes pass | Separate receipt from actual effect |
| **Restore eligibility accuracy** | Restore decisions matching policy/holds/current rights | Not just count of successful restores |
| **Purge backlog** | Eligible assets not yet purged, by age/risk | Report valid holds separately |
| **Source disposition coverage** | Source assets verified purged / due assets | Do not include downstream |
| **End-to-end deletion verification** | Operations verified across all required copies / due operations | Report residual/unknown separately |
| **Tombstone replay protection** | Backfill/replay tests do not resurrect data | Test max replay horizon |
| **Backup restore safety** | Restore drills reapply current erasure/ACLs/labels | Encrypted backups can still leak |
| **Data copy amplification** | Physical copies per logical asset/record class | Not every replica is redundant |
| **Partner deletion latency** | Request to confirmed status per contract | ACK does not equal confirmed |
| **Legal hold scope accuracy** | Reviewed holds match exact assets/policy | Holds do not auto-retain forever |
| **PII in lifecycle logs** | Detection tests for raw PII/secrets | Absence of pattern match doesn't prove absence |
| **Soft-delete orphan age** | Soft-deleted rows lacking owner/disposition plan | Do not keep a permanent "trash bin" |
| **Unauthorized restore attempts** | Access decisions and investigations | Do not assume every attempt is an attack |
| **Version conflict rate** | Restore/delete concurrency conflicts | Distinguish bugs from valid protection |
| **User task completion** | Valid delete/undo/outcome flows per use case | Deny-all is not success |
| **Evidence freshness** | Verifications still valid | Stale snapshots do not prove current state |

### 33.1. Example Outcome Measurement

A batch has 1,000 soft-delete requests: all 1,000 are marked `SOFT_DELETED` and absent from the API; 700 completed purge/copy verification in scope, 150 remain in backups under approved retention with restore safeguards applied, 100 await partner confirmation, and 50 are pending due to consumer errors.

**Do not report "100% completely deleted."** Report: **1,000/1,000 stopped serving within tested scope; 700 verified disposition, 150 justified backup residuals, 100 partner pending, 50 downstream issues**. If the 150 group is defined and reported separately as a valid exception, do not roll it into deleted bytes.

### 33.2. Denominators Must Be Explicit

Verified percentages must state **scope, population, snapshot/time, unit, and evidence requirement**. Never drop `UNKNOWN`/`EXCEPTION` from the required denominator to make KPIs look better. Separate **logical assets, physical copies, and deletion operations**; otherwise, one asset with 10 copies easily skews counts.

## 34. Governance, Ownership, and Change Management

| Role | Responsibility |
| --- | --- |
| **Business/Product owner** | Defines undo needs, UI/API behavior, and purpose |
| **Data owner** | Record classes, delete/restore rights, data requiring retention |
| **Data steward** | Inventory, verified labels, lineage, and quality |
| **Privacy/Legal/Records** | Erasure requests/exceptions, holds, retention, preservation |
| **Security architect** | Threat model, access controls, and disposition assurance |
| **Application/API team** | Query scoping, idempotency, state machine, restore |
| **DBA/Storage team** | Schemas, indexes, compaction, and physical purge |
| **Messaging/platform team** | Outbox, retries, broker, DLQ, replay guards |
| **Cache/search/AI teams** | Invalidation, vector/search purge, derived copies |
| **KMS/crypto owner** | Key grants, rotation, crypto-erasure dependencies |
| **SRE/DR** | Scheduler, incidents, monitoring, and backup restore drills |
| **Partner/processor owner** | Deletion contracts, acknowledgments, and evidence |
| **Audit/control assessor** | Verifies operation scope, limitations, and evidence |

### 34.1. Changes Requiring Review

- Changing **record class, purpose, classification label/category, or retention/hold rules**.
- Adding **APIs, GraphQL resolvers, search queries, caches, analytics exports, AI/RAG indexes, or new consumers**.
- Allowing **email/slug/user handle recycling** or changing unique constraints.
- Changing **object storage versioning, CDN, signed URLs, backup/DR, key domains, or event retention**.
- Adding **SaaS partners, regions, tenant models, or processors**, or modifying data deletion contracts.
- Changing **soft-delete UI semantics, restore windows, purge schedulers, idempotency keys, or event schemas**.
- Incidents involving **resurrection, stale caches, unauthorized restores, data leakage, or hold conflicts**.
- Expired evidence or discovery of shadow copies.

### 34.2. Exceptions Must Be Time-Bound and Transparent

Legacy systems may not support per-record purges in immutable snapshots. Exceptions must specify **asset/copy scope, owner, risk acceptance authority, rationale, compensating controls, expiry/review, migration plan, and deletion request status**. Never use an exception to **claim complete deletion** or override mandatory obligations.

### 34.3. Governance Metrics Do Not Replace Field Verification

An approved policy YAML, framework soft-delete annotation, or green dashboard does not guarantee **every route, backup, object version, vector chunk, and recipient** complied. **Runtime evidence, negative tests, and reconciliation** within declared scope are required.

## 35. Case Study: Deleting a Shipping Address While Data Still Appears

**Context:** An e-commerce platform has CustomerService, ShipmentService, Support, Billing, Redis cache, PostgreSQL, Search, Kafka, data warehouse, AI assistant, and backups. A customer requests deletion of an old address. CustomerService API runs:

~~~sql
UPDATE customer_addresses
SET deleted_at = CURRENT_TIMESTAMP
WHERE address_ref = :address_ref;
~~~

The frontend then removes the address from the list. The product team shows the message "Address permanently deleted." Two weeks later, the customer still sees the address in delivery suggestions; Support AI returns the exact old address in chat; and a CSV export still contains that record.

### 35.1. Actual Data Map

~~~mermaid
flowchart TD
    UI[Delete address request] --> API[CustomerService]
    API --> DB[(PostgreSQL: deleted_at set)]
    DB --> CACHE[(Redis cached address profile)]
    DB --> SEARCH[(Address search/autocomplete index)]
    DB --> KAFKA[(Kafka change stream + DLQ)]
    KAFKA --> SHIP[(ShipmentService saved delivery view)]
    KAFKA --> WH[(Warehouse + CSV exports)]
    SEARCH --> RAG[(Support vector chunks/context)]
    DB --> BACKUP[(Snapshot/DR backups)]
    WH --> PARTNER[Partner copy if approved]
    CACHE --> RECOVERY[Outdated normal read]
    SEARCH --> RECOVERY
    RAG --> RECOVERY
~~~

### 35.2. Gaps to Identify

| Component | Current State | Gap |
| --- | --- | --- |
| API DELETE | `UPDATE deleted_at` without tenant/ownership check | IDOR / bulk modification risk |
| Database | Row still exists | Soft delete, not yet hard-purged |
| API response | "Permanently deleted" | Untruthful about disposition |
| Redis | Long-TTL cache, uninvalidated | Data continues being served |
| Search | Autocomplete unaware of `deleted_at` | Stale index |
| Kafka | Full customer profile in events/DLQ | Data minimization and retention gap |
| ShipmentService | Copies raw address after delivery | Purpose/retention gap |
| Support AI | Old chunks enter model context | Retrieval/deletion propagation gap |
| Warehouse/CSV | Exports still include soft-deleted rows | Oversharing and derived-copy gap |
| Backup/DR | Pre-delete snapshots | Resurrection risk |
| Partner | Unclear which copies issued and deleted | Recipient evidence gap |
| Logs | Raw address in error traces | Secondary copy gap |
| Restore | Can set `deleted_at=NULL` directly | Bypasses current authorization/holds |

### 35.3. Redesign

1. **Define asset scope:** which tenant/user owns the specific address, whether incomplete shipments or separate retention obligations exist.
2. **Data classification:** CONFIDENTIAL/`personal_contact` and `delivery_address` in the illustrative taxonomy; verified label in registry.
3. **Server-side authorization:** only exact authorized subject/workflow may delete; use request ref and state version.
4. **Soft-delete commit:** transition ACTIVE → SOFT_DELETED atomically, write minimal outbox event.
5. **Stop use immediately:** read APIs/search/checkout stop serving the address; cache invalidation + state gate.
6. **Prevent new copies:** exports, BI, RAG, and event consumers use only purpose-qualified data.
7. **Send downstream events:** version-aware tombstone to search, Redis, ShipmentService, AI index, and in-scope copies.
8. **Review obligations:** the address may still be needed for an in-flight transaction or another document, but usage rights must follow that purpose rather than restoring it to the address book.
9. **Retention/purge:** use authoritative anchors and hold registries; when due, purge source and derived copies per scope.
10. **Restore:** if the product offers a valid undo window, check current actor/purpose/uniqueness/label and state before restoring.
11. **Backup safeguards:** DR restores into quarantine, applying deletion ledger before serving.
12. **Evidence:** distinguish `SOFT_DELETED`, `DOWNSTREAM_PENDING`, and `DISPOSED_VERIFIED`; do not report permanent deletion prematurely.
13. **Incident assessment:** if raw data left authorized bounds, Security/Privacy investigate and coordinate applicable obligations.
14. **Regression tests:** check all routes, caches, exports, AI retrieval, and replay/backfills.

### 35.4. Two Cases Requiring Different Handling

**Case A – address saved in address book for future orders:** can stop being used and be purged per policy when no retention grounds remain. **Case B – address on a transaction document under a valid retention obligation:** can limit visibility and preserve the document record separately, rather than deleting it via personal address removal if that violates obligations. One address string appearing in two record classes can have **different purposes and retention**; do not apply an unscoped global DELETE.

### 35.5. Sample Outcome Report

A responsible report might state: "The address has stopped appearing in APIs and caches within the tested scope. Search and RAG were updated per the deletion event. Source data is in restricted retention per the retention rule; backups remain until the approved expiry date, and any restore will apply the deletion ledger. Partner export confirmation is pending." Do not write **"all bytes deleted everywhere"** without verification.

## 36. Hands-On Exercise with Guided Answers

### 36.1. Problem Statement

A membership management system holds:
- **A:** Saved address, CONFIDENTIAL/`personal_contact`, soft-deletable.
- **B:** Payment record, CONFIDENTIAL/`financial_record`, separate retention obligation.
- **C:** Identity photo for disputes, RESTRICTED/`identity_document`.
- **D:** API token for webhooks, RESTRICTED/`authentication_secret`.
- **E:** Aggregate linkable back to a member, `derived_sensitive`.
- **F:** Public post removed by a user from a forum.

Infrastructure includes PostgreSQL, Redis, object versioning, Kafka/DLQ, Elasticsearch, vector DB, warehouse, signed URLs for photos, immutable backups, and a partner AI service. Teams currently share one `is_deleted` boolean, normal queries skip tenant checks, RESTORE simply sets `is_deleted=false`, and a scheduler deletes rows where `is_deleted=true` after a fixed interval. Records B/C occasionally have legal holds; the partner lacks a deletion confirmation endpoint.

**Requirements:**

1. Classify which assets require **soft delete, immediate revoke, restricted preservation, hard purge, or separate retention**, explaining why.
2. Design a state machine for A/F and distinct branches for B/C/D.
3. Propose a schema with `deleted_at`, `state_version`, `retention_ref`, and safe operation refs, storing no raw PII in tombstones.
4. Identify **READ paths** requiring lifecycle-state filtering across primary, indexes, caches, exports, and AI tools.
5. Write tenant/record authorization logic for DELETE and RESTORE, distinguishing the two actions.
6. Resolve partial unique index conflicts when a user creates a new address while A is soft-deleted.
7. Design **transactional outbox + idempotent events** with `state_version` and replay guards.
8. Write a **purge batch** workflow checking retention anchors, holds, version fencing, and downtime.
9. Describe handling immutable backups and restoring snapshots predating deletion.
10. Distinguish **source purged, downstream pending, residual lawful copies, and verified disposition**.
11. List at least **15 negative tests**, including cross-tenant, GET missing filter, signed URLs, AI index, delayed events, holds, and partner ACKs.
12. Propose KPIs measuring **time to stop serving, purge backlog, resurrection rate, downstream completion, and user task completion**.

### 36.2. Guided Answers

**Questions 1–2:** A can be soft-deleted then purged per purpose/retention; F needs unpublish/index/CDN invalidation and may be restorable per rules; B has separate document retention; C follows a hold/restricted evidence workflow; D requires **revoking/rotating in the credential manager** when unused or exposed, not just `is_deleted`; E requires assessing linkability/purpose and handling via lineage.

**Questions 3–4:** Metadata needs owner/tenant, state + version, safe refs, label/policy/retention, holds, and downstream statuses. All **GET/list/search/GraphQL/export/AI RAG** paths must not return soft-deleted assets for normal use. Filter on the server, not only the UI.

**Questions 5–6:** DELETE checks current actor/action/resource/tenant/purpose; RESTORE independently checks current rights, window, holds, erasure, and uniqueness. If a new address claims the same unique business key, return **RESTORE_CONFLICT** and resolve authoritatively; never overwrite.

**Questions 7–8:** DB transaction writes state + minimal outbox event. Consumers are idempotent and reject stale versions. Purge selects candidates by authoritative retention trigger, checks holds, enforces version fences, processes source/derived copies, and reconciles; never treat event-sent as done.

**Question 9:** Restore must **enter an isolated zone**, reapply deletion/ACL/label/correction ledgers, then verify before serving. Old keys still needed for valid backups require dependency review rather than blind destruction. Immutable backups may remain per approved schedule, but confer no right to continue using raw data.

**Question 10:** Statuses must match scope. Soft-deleted means normal use halted; source purged has not yet deleted all physical copies; partner ACK is not confirmation; final verified applies only once required steps are proven or residual exceptions are declared.

**Questions 11–12:** Tests include client-spoofed tenant/label, unauthorized delete/restore, stale version, missing hold, unique conflict, parent–child, cache/index, signed URL, AI retrieval, replay, backup resurrection, raw logs, credential still valid, late partner ack, and scheduler outage. Measure KPIs with scope/time/denominator and separate valid holds/unknowns.

## 37. Common Misconceptions

| Misconception | Why Incorrect | Correction |
| --- | --- | --- |
| "Soft delete is physical data deletion." | Rows/objects typically remain | Lifecycle/purge and evidence |
| "Hidden from UI means data is gone." | APIs/caches/search may still return it | Server read-path enforcement |
| "`deleted_at` is enough." | Cannot express holds/restore/downstream | State/version and policy metadata |
| "All records share the same deletion TTL." | Purposes/retention differ | Distinct record classes and anchors |
| "RESTRICTED labels must be kept longer." | Labels only denote protection level | Separate retention/obligations |
| "Soft-deleted satisfies erasure." | Raw payload still exists and is usable | Validate requirements; purge/disposition |
| "With TDE, soft-deleted records can stay forever." | Encryption does not create purpose | Time-bound retention |
| "ORM global filters cover all queries." | Raw SQL/exports/GraphQL bypass | Path inventory and negative tests |
| "Deleting parent deletes children." | UPDATE does not trigger hard FK cascades | Domain lifecycle and lineage |
| "Cache TTL alone is enough." | Data may be mis-served within TTL | Invalidation/state-aware gates |
| "Removed from search means fully deleted." | Primary/backups/versions remain | Multi-copy state tracking |
| "DELETE object means all versions gone." | Versioned buckets use markers | Object/version evidence |
| "Expired signed URL means file vanished." | URL and storage lifecycles are independent | Expiry + object disposition |
| "Restore only needs setting `deleted_at` NULL." | Current rights/holds/uniqueness may have changed | Independent restore workflow |
| "Read access implies restore access." | Read and restore are distinct rights | Action-specific authorization |
| "At-least-once events always arrive in order." | Retries/reordering occur | State versions and idempotency |
| "Keep tombstones briefly since they hold no raw." | Old replays can resurrect records | Replay horizon and ledger policy |
| "Emitting delete event means downstream deleted." | ACK does not prove outcome | Application-level reconciliation |
| "Source purge means deleted everywhere." | Caches/AI/exports/partners/backups remain | Scoped disposition states |
| "Encrypted backups won't resurrect." | Old snapshots may hold ACTIVE state | Restore safeguards |
| "Key rotation is crypto-erasure." | Old keys/ciphertext/plaintext remain | Key dependency verification |
| "Deleting shared KEK deletes one person." | Can break many people's data | Granular key/purpose review |
| "A hold means no data ever gets deleted." | Holds have scope/time/authority | Scoped preservation |
| "Partner HTTP 200 means all copies deleted." | May only acknowledge receipt | Distinguish delivery/ACK/confirmed |
| "No one asked to restore so keep forever." | Retention/necessity still apply | Purge scheduling and monitoring |
| "Report 100% by excluding UNKNOWN." | Distorts denominator | Report pending and exceptions fully |
| "AI/embedding data needs no deletion." | Derived copies can remain sensitive | Source lineage and retrieval/purge |
| "Record deleted so full before/after can be logged." | Logs create a new PII copy | Metadata-only evidence |
| "Soft-deleting tokens is secure enough." | Tokens may still remain active | Revoke/rotate in secret manager |

## 38. Soft Delete Implementation Checklist

- [ ] Distinguished **soft delete, archive/hide, hard delete, purge, crypto-erasure, and verified disposition**.
- [ ] Every record class has an **owner, purpose, verified label/category, retention rule, and legal hold logic**.
- [ ] Clear decision on why a **soft-deleted stage is needed** prior to disposition.
- [ ] No indefinite retention of soft-deleted records without grounds.
- [ ] Metadata includes **tenant, safe asset ref, state, `state_version`, operation ref, timestamp, and policy/label version**.
- [ ] Tombstones/ledgers hold no raw PII or secrets.
- [ ] State machine includes appropriate **ACTIVE, SOFT_DELETED, RESTORE_REVIEW, HOLD, PURGE_PENDING, VERIFIED** paths.
- [ ] DELETE authorized by **subject/action/resource/tenant/record/purpose**, not role alone.
- [ ] RESTORE uses different permissions and conditions than DELETE.
- [ ] Ordinary users can no longer read/use soft-deleted records in business flows after commit.
- [ ] GET/list/search/count/GraphQL/export/BI/AI paths enforce lifecycle filters and tenant guards.
- [ ] Does not rely solely on ORM global filters or frontend CSS.
- [ ] Caches have invalidation/state gates aligned with stop-serving SLOs.
- [ ] Search/vector indexes and autocomplete handle deletion events.
- [ ] CDNs, browser/offline caches, and signed URLs evaluated as copies with limits.
- [ ] Child records, attachments, OCR, and previews have dedicated domain cascades/retention.
- [ ] DELETE API is idempotent; repeated requests do not extend undo windows indefinitely.
- [ ] State and minimal outbox events written in one transaction where possible.
- [ ] Consumers are idempotent, version-aware, and tolerate duplicate/reordered events.
- [ ] Replays/backfills/restores have deletion guards preventing zombie records.
- [ ] Partial unique indexes and restore conflicts tested against business identifiers.
- [ ] Restore rechecks current actor, purpose, label, holds, time window, and uniqueness.
- [ ] Restore does not automatically re-publish previously unpublished content.
- [ ] Purge scheduler selects candidates by **retention anchor and policy**, not `deleted_at` alone.
- [ ] Purge workers enforce expected versions/fencing so newly restored records are not deleted.
- [ ] Holds have authority, scope, review, and do not grant read/export permissions.
- [ ] On legal erasure requests, completion is never claimed solely from soft delete.
- [ ] Hard purge/compaction/storage semantics defined per provider.
- [ ] Object versions, noncurrent copies, replicas, and backups inventoried.
- [ ] Backup restores apply current deletion, ACL, label, and correction ledgers before serving.
- [ ] Key/DEK/KEK dependencies checked before rotation/destruction.
- [ ] Crypto-erasure applied only after scope/keys/material/copies are verified.
- [ ] Partner/SaaS copies have statuses and evidence, distinguishing ACK from confirmed.
- [ ] AI/RAG chunks, tool outputs, prompts, and indexes have lineage/deletion policies.
- [ ] Raw source payloads do not appear in outbox/DLQs/logs after deletion.
- [ ] Deletion evidence has separate retention, IAM, and metadata minimization.
- [ ] Positive tests cover valid delete/restore, availability, and DR.
- [ ] Negative tests cover cross-tenant, stale versions, orphan children, and read-path bypasses.
- [ ] Negative tests cover caches/indexes, signed URLs, partners, backups, keys, and AI retrieval.
- [ ] Reports distinguish **SOFT_DELETED, SOURCE_PURGED, DOWNSTREAM_PENDING, DISPOSED_VERIFIED, and residual copies**.
- [ ] KPIs include time-to-stop-serving, purge backlog, downstream verification, and replay protection.
- [ ] UNKNOWN/EXCEPTION reported explicitly rather than rolled into completed.
- [ ] Reviewed whenever adding APIs/tenants, schemas, storage copies, AI/partners, retention/holds, or restore flows.

## 39. Summary: Soft Delete Is the Starting Point of Controlled Disposition

Soft delete lets applications **stop a record from being used without immediately destroying physical data**, enabling **valid undo, state synchronization, and deletion orchestration**. Yet the more copies, events, caches, backups, derived data, and recipients exist, the more "marking deleted" creates an **illusion of safety** if read paths still serve stale data or restorations bring data back.

A responsible design combines:
- **Data minimization:** before storing, reduce unnecessary fields and copies.
- **Trusted classification and purpose:** know true protection levels and usage rights.
- **Action-based authorization:** DELETE, RESTORE, READ, EXPORT, and PURGE are distinct rights.
- **State/version and idempotency:** prevent races and duplicate/out-of-order events.
- **Downstream lineage:** caches, search, AI, exports, file versions, and partners.
- **Retention/holds:** determine deletion timing based on record classes and obligations.
- **Backup/restore safeguards:** never resurrect disposed data.
- **Evidence:** verify every step and state limitations/residual copies.

**Key takeaway:** **Soft delete does not mean data has been deleted.** It is **a lifecycle state that restricts usage**, which must be followed by **retention review, appropriate purge, propagation to all copies, and scoped verification** when conditions allow. Only report "deletion complete" when actual state and evidence support it; never treat a `deleted_at` column, an HTTP `204`, or an event `ACK` as proof that **all data has vanished**.
